# utils/montures.py
# Montures de transport : une étable (`categorie:"etable"` ou tag "montures") vend des
# montures — docs `monture:*` MIROIRS du character, exactement comme `aventurier:*`
# (mêmes champs que consomment compute_derived_stats, carried_weight,
# build_joueur_snapshot, _apply_world_turn_regen) → tout le moteur marche dessus tel
# quel, sans code spécifique.
#
# Ce qu'une monture N'EST PAS : un compagnon. Elle n'a pas de tour en combat, ne s'y
# déplace pas, ne gagne pas d'XP, n'a ni affinité ni part de butin. Son seul rôle est
# de PORTER : capacité = charge_max_of (F*5) × `espece.proprietes.charge_mult`, ce qui
# en fait le premier moyen d'augmenter durablement l'emport d'une expédition. Elle
# reste néanmoins une cible valide pour les monstres (elle est sur la carte).
#
# Plafond SÉPARÉ de celui des compagnons (`character["montures"]` vs
# `character["groupe"]`) : mettre porteur et épée en concurrence forcerait un arbitrage
# absurde. L'appartenance se prouve comme pour un `aventurier:*` — un doc `monture:*`
# n'a pas de `user_id`, seul `acquise_par` + statut fait foi (cf. montures_effectives).
#
# LE BAGAGE (`est_bagage`, docs/conception_bagage.md) : coffre en poirier savant, compagnon
# UNIQUE par personnage, doc `monture:*` d'espèce `ESPECE_BAGAGE`. Il ne s'achète pas (récompense
# `compagnon` d'une quête d'apport), ne compte pas dans le plafond, ne se harnache, ne se relâche
# ni ne se loge, refuse les contenants, et à 0 PV se FERME un temps réel au lieu de mourir. Fermé,
# il suit toujours mais n'est plus un PORTEUR (`montures_porteuses`) : rien n'entre ni ne sort.
#
# Comme utils/recrutement.py : logique pure, ne sauvegarde JAMAIS (les helpers mutent
# les docs en place, l'endpoint persiste). World-vars lues via le module (jamais
# from-import) — elles sont réglables à chaud depuis /admin.

import random
import time
import uuid

from db.config import get_doc
from models import character_stats
from models.character_stats import BaseStats, compute_derived_stats
from utils.characters import (
	carried_weight, charge_max_of, item_ref_id, item_ref_weight, money_to_cuivre,
	sync_equipment_bonus,
)
from utils.consommables import caracts_avec_buffs

ESPECE_BAGAGE = "espece:bagage"

# Les 8 caractéristiques, dans l'ordre de `espece.base_attributes`.
CARACTS = ["V", "F", "R", "Ag", "Vol", "Int", "Cha", "Ch"]


def now_epoch() -> int:
	return int(time.time())


# ── Le lieu vendeur ──────────────────────────────────────────────────────────────

def lieu_vend_montures(lieu_doc: dict) -> bool:
	"""Une étable. Miroir exact de `recrutement.lieu_recrute` : le OU sur le tag évite
	une migration de données le jour où un autre type de lieu vendra des montures."""
	if not lieu_doc:
		return False
	return (lieu_doc.get("categorie") == "etable"
			or "montures" in (lieu_doc.get("tags") or []))


def especes_offertes(lieu_doc: dict) -> list:
	"""Ids d'espèces vendues ici, dans l'ordre, sans doublon : union des listes
	`montures` portées par les entrées `pnj` du lieu (c'est le tenancier qui tient
	l'écurie, pas le bâtiment — deux PNJ pourraient offrir des lots différents)."""
	vues, out = set(), []
	for entree in (lieu_doc or {}).get("pnj", []) or []:
		for espece_id in entree.get("montures", []) or []:
			if espece_id and espece_id not in vues:
				vues.add(espece_id)
				out.append(espece_id)
	return out


# ── Propriétés d'espèce ──────────────────────────────────────────────────────────

def charge_mult(espece_doc: dict) -> float:
	"""Multiplicateur de capacité de l'espèce. Plancher à 1.0 : une monture ne peut pas
	porter MOINS qu'un humain de même Force."""
	brut = (espece_doc or {}).get("proprietes", {}).get("charge_mult")
	if brut is None:
		return float(character_stats.MONTURE_CHARGE_MULT_DEFAUT)
	try:
		return max(1.0, float(brut))
	except (TypeError, ValueError):
		return float(character_stats.MONTURE_CHARGE_MULT_DEFAUT)


def charge_fixe(espece_doc: dict | None) -> int | None:
	"""Capacité FIXE en kg (`proprietes.charge_fixe_kg`), sans rapport avec la Force : le Bagage.
	None ⇒ la règle ordinaire (Force × multiplicateur)."""
	brut = (espece_doc or {}).get("proprietes", {}).get("charge_fixe_kg")
	try:
		return max(0, int(brut)) if brut is not None else None
	except (TypeError, ValueError):
		return None


def prix_de(espece_doc: dict) -> int:
	"""Prix d'achat en cuivre."""
	brut = (espece_doc or {}).get("proprietes", {}).get("prix_cuivre")
	if brut is None:
		return int(character_stats.MONTURE_PRIX_DEFAUT)
	try:
		return max(0, int(brut))
	except (TypeError, ValueError):
		return int(character_stats.MONTURE_PRIX_DEFAUT)


def charge_max_monture(monture: dict, get_doc_fn=None) -> int:
	"""Capacité d'emport d'une monture — SOURCE UNIQUE, à utiliser partout où l'on
	comparerait sinon à `charge_max_of`. Le multiplicateur est relu sur le doc espèce
	à chaque appel (jamais dénormalisé sur la monture) : régler `charge_mult` en base
	prend effet immédiatement, comme pour toute donnée d'équilibrage. Le HARNACHEMENT
	(`bonus_charge_pct`) s'y ajoute, relu de même sur les docs item."""
	if est_guide(monture):
		return charge_max_of(monture)   # un guide porte comme un homme, sans multiplicateur
	lire = get_doc_fn or get_doc
	espece = lire(monture.get("espece", "")) if monture.get("espece") else None
	fixe = charge_fixe(espece)
	if fixe is not None:
		return fixe
	pct = bonus_charge_pct(monture, lire)
	return int(charge_max_of(monture) * charge_mult(espece) * (1 + pct / 100))


# ── Harnachement ─────────────────────────────────────────────────────────────────
#
# Une monture équipe SES emplacements, jamais ceux d'un personnage, et inversement :
# `slot_admis` est le garde de /equip. Le dos porte la selle OU le bât (une bête n'a qu'un
# dos), d'où trois emplacements et non quatre.
#
# Un objet de harnachement agit par deux canaux :
#   · les champs d'équipement ordinaires (`bonus_pa`, `bonus_pv`, `bonus`…) — repliés par
#     `sync_equipment_bonus`, donc lus tels quels par le snapshot de combat (une barde
#     protège la bête comme une armure protège un personnage) ;
#   · le bloc `monture: {"charge_pct": n}` — PROPRE aux montures, il augmente la capacité
#     d'emport (`charge_max_monture`). Ce n'est pas un buff de caractéristique (CLAUDE.md §3
#     reste vrai : la Force brute seule fixe `charge_max_of`) mais l'outil du portage, comme
#     un sac l'est pour un homme. Lu SEULEMENT sur les emplacements de monture.

SLOTS_MONTURE = ("monture_dos", "monture_tete", "monture_poitrail")


def slot_admis(porteur: dict, slot: str) -> bool:
	"""Une monture n'équipe que `SLOTS_MONTURE`, un personnage jamais, un guide et le Bagage rien."""
	if est_guide(porteur) or est_bagage(porteur):
		return False
	return (slot in SLOTS_MONTURE) == est_monture(porteur)


def bonus_charge_pct(monture: dict, get_doc_fn=None) -> int:
	"""Somme des `monture.charge_pct` du harnachement porté (plancher 0 : un objet mal
	saisi n'ampute pas la bête)."""
	lire = get_doc_fn or get_doc
	total = 0
	slots = monture.get("slots") or {}
	for slot in SLOTS_MONTURE:
		ref = slots.get(slot)
		if not ref:
			continue
		item = lire(item_ref_id(ref)) or {}
		try:
			total += max(0, int((item.get("monture") or {}).get("charge_pct", 0) or 0))
		except (TypeError, ValueError):
			continue
	return total


def harnachement_tient(monture: dict, get_doc_fn=None) -> bool:
	"""Ce que porte la bête tient-il dans sa capacité ? Garde d'equip/unequip : ôter un bât
	ne change pas le POIDS porté (il passe du dos au sac) mais réduit la capacité — sans ce
	refus, la monture serait surchargée et bloquerait le groupe."""
	return carried_weight(monture) <= charge_max_monture(monture, get_doc_fn) + 1e-6


# ── Création ─────────────────────────────────────────────────────────────────────

def _derives_de(monture: dict):
	"""Stats dérivées (miroir de `recrutement._derives_de`, sans vocation : une monture
	n'en a pas, le niveau est donc toujours 0)."""
	equipment = sync_equipment_bonus(monture)
	stats = caracts_avec_buffs(monture)
	base = BaseStats(
		v=stats.get("V", 0), f=stats.get("F", 0), r=stats.get("R", 0),
		ag=stats.get("Ag", 0), vol=stats.get("Vol", 0), int_=stats.get("Int", 0),
		cha=stats.get("Cha", 0), ch=stats.get("Ch", 0),
	)
	return compute_derived_stats(base, niveau=0, equipment=equipment)


def vitaux_de(monture: dict) -> dict:
	"""État vital pour les payloads (miroir de `recrutement.vitaux_de`)."""
	derived = _derives_de(monture)
	return {
		"currentPV": monture.get("currentPV", derived.pv_max),
		"pv_max": derived.pv_max,
		"currentPM": monture.get("currentPM", derived.pm_max),
		"pm_max": derived.pm_max,
	}


def creer_monture(espece_doc: dict, lieu_doc: dict, acheteur: dict) -> dict | None:
	"""Doc `monture:*` neuf, stats tirées uniformément dans les fourchettes de l'espèce
	(deux chevaux ne se valent pas). None si l'espèce est introuvable.

	Le doc porte le SOUS-ENSEMBLE des champs d'un character qui rend opérants
	compute_derived_stats / carried_weight / build_joueur_snapshot /
	_apply_world_turn_regen. `slots` naît vide (le champ doit exister — `carried_weight`
	le somme) et ne reçoit que du harnachement (`SLOTS_MONTURE`).

	⚠️ Les `tags` de l'espèce ne sont PAS recopiés : plusieurs montures portent `proie`
	ou `predateur`, qui pilotent l'IA de prédation en furtivité. Celle-ci ne scanne que
	les monstres, mais recopier ces tags sur un acteur rangé dans `joueurs` créerait une
	interaction qu'aucun code n'attend.

	⚠️ L'`image` n'est PAS recopiée non plus : elle se relit sur l'espèce (`image_de`), comme
	le gabarit — sinon un renommage du fichier (conversion `.png` → `.webp`) laisse les bêtes
	déjà achetées pointer vers un fichier disparu."""
	if not espece_doc:
		return None

	attrs = espece_doc.get("base_attributes", {}) or {}
	caract = {}
	for code in CARACTS:
		borne = attrs.get(code) or {}
		lo = int(borne.get("min", 0) or 0)
		hi = int(borne.get("max", lo) or lo)
		caract[code] = random.randint(min(lo, hi), max(lo, hi))

	espece_id = espece_doc.get("_id", "")
	sub = espece_id.split(":", 1)[-1] if ":" in espece_id else espece_id
	monture = {
		"_id": f"monture:{sub}_{uuid.uuid4().hex[:12]}",
		"type": "monture",
		"espece": espece_id,
		"statut": "acquise",
		"acquise_par": acheteur.get("_id"),
		"acquise_at": now_epoch(),
		"giver": (lieu_doc or {}).get("_id"),
		"lieu_parent": (lieu_doc or {}).get("lieu_parent"),
		"nom": espece_doc.get("nom", "Monture"),
		"caracteristiques_current": caract,
		"currentPV": 0,   # posés au max dérivé ci-dessous
		"currentPM": 0,
		"inventaire": [],
		"slots": {},
		"equipment_bonus": {},
		"competences_bonus": {},
		"effets_actifs": [],
		"combats_recompenses": [],   # requis par la finalisation de combat
		"jouable": False,            # ← lu par le combat : ni tour, ni déplacement
	}
	derived = _derives_de(monture)
	monture["currentPV"] = derived.pv_max
	monture["currentPM"] = derived.pm_max
	return monture


# ── Le troupeau du joueur ────────────────────────────────────────────────────────

def plafond_montures() -> int:
	return int(character_stats.MONTURE_GROUPE_MAX)


def montures_effectives(character: dict, get_doc_fn=None) -> list:
	"""Docs des montures ACTIVES du joueur : ids de `character["montures"]` résolus,
	filtrés sur statut `acquise` + acquises PAR CE personnage. Miroir exact de
	`recrutement.groupe_effectif` — un doc `monture:*` n'ayant pas de `user_id`, c'est
	la SEULE preuve d'appartenance. Un id périmé (monture morte) est ignoré.
	⚠️ Une monture laissée à l'ÉCURIE d'une propriété (`loge_a`) n'en fait pas partie : elle
	ne suit pas le groupe (ni portage, ni combat, ni tour monde) — mais elle reste dans le
	plafond du troupeau (`montures_possedees`)."""
	return [m for m in montures_possedees(character, get_doc_fn) if not m.get("loge_a")]


def montures_porteuses(character: dict, get_doc_fn=None, now: int | None = None) -> list:
	"""Les montures dont le sac est OUVERT : toutes, sauf un Bagage fermé. Source des sacs du
	groupe (`recrutement.porteurs_effectifs`, remises de quête)."""
	return [m for m in montures_effectives(character, get_doc_fn) if not est_ferme(m, now)]


def montures_possedees(character: dict, get_doc_fn=None) -> list:
	"""Toutes les montures du joueur, laissées à l'écurie comprises : c'est ce que compte le
	plafond du troupeau."""
	lire = get_doc_fn or get_doc
	out = []
	for mid in character.get("montures", []) or []:
		m = lire(mid)
		if m and m.get("statut") == "acquise" and m.get("acquise_par") == character.get("_id"):
			out.append(m)
	return out


def peut_acquerir(character: dict, espece_doc: dict, get_doc_fn=None) -> tuple[bool, str]:
	"""(ok, raison) : plafond du troupeau (écurie comprise), puis fonds. L'ordre compte —
	annoncer « bourse insuffisante » à quelqu'un qui a déjà son quota serait trompeur."""
	betes = [m for m in montures_possedees(character, get_doc_fn)
			 if not est_guide(m) and not est_bagage(m)]
	if len(betes) >= plafond_montures():
		return False, "Vous ne pouvez pas mener davantage de montures."
	if money_to_cuivre(character) < prix_de(espece_doc):
		return False, "Vous n'avez pas de quoi payer cette monture."
	return True, ""


def acquerir(character: dict, monture: dict) -> tuple[bool, str]:
	"""Attache la monture au personnage. Mute les DEUX docs, sans sauvegarder — l'état
	vit sur le doc de la monture (`acquise_par`), la liste du character n'en est que
	l'index. Le débit de la bourse est fait par l'appelant (marche.debit_character)."""
	if monture.get("statut") == "morte":
		return False, "Cette monture est morte."
	monture["statut"] = "acquise"
	monture["acquise_par"] = character.get("_id")
	monture.setdefault("acquise_at", now_epoch())
	troupeau = character.setdefault("montures", [])
	if monture["_id"] not in troupeau:
		troupeau.append(monture["_id"])
	return True, ""


def relacher(character: dict, monture: dict) -> tuple[bool, str]:
	"""Rend sa liberté à une monture (miroir de `recrutement.congedier`, autorisé
	partout). REFUSE tant qu'elle porte quelque chose : la relâcher chargée ferait
	disparaître le butin sans que rien ne le signale — harnachement compris. Mute les deux
	docs, sans save. Un GUIDE ne se relâche pas : il se congédie à l'auberge (`guides.congedier`)."""
	if est_guide(monture):
		return False, "Un guide se congédie dans une auberge."
	if est_bagage(monture):
		return False, "Il ne vous quittera pas. Il revient toujours."
	if monture.get("inventaire"):
		return False, "Videz son sac avant de la relâcher."
	if any((monture.get("slots") or {}).values()):
		return False, "Ôtez son harnachement avant de la relâcher."
	monture["statut"] = "relachee"
	monture.pop("acquise_par", None)
	monture.pop("auras_recues", None)   # hors du troupeau, plus d'aura
	character["montures"] = [
		mid for mid in character.get("montures", []) or [] if mid != monture.get("_id")
	]
	return True, ""


def tuer(character: dict, monture: dict) -> list:
	"""Mort définitive : la monture quitte le troupeau et rend sa cargaison, qui sera
	déversée au sol par l'appelant (elle ne doit pas disparaître avec elle). Mute les
	deux docs, sans save. Renvoie les références d'items qu'elle portait, harnachement
	compris (sac d'abord, puis ce qu'elle avait sur le dos)."""
	slots = monture.get("slots") or {}
	cargaison = list(monture.get("inventaire") or []) + [r for r in slots.values() if r]
	monture["inventaire"] = []
	monture["slots"] = {s: None for s in slots}
	monture["statut"] = "morte"
	monture["currentPV"] = 0
	# Le cap qu'indiquait un guide meurt avec lui (lu ici sans importer `focalisation`, qui
	# tire `quetes` et tout le moteur derrière lui).
	focus = character.get("focalisation")
	if isinstance(focus, dict) and focus.get("guide") == monture.get("_id"):
		character["focalisation"] = None
	monture.pop("acquise_par", None)
	monture.pop("auras_recues", None)   # hors du troupeau, plus d'aura
	character["montures"] = [
		mid for mid in character.get("montures", []) or [] if mid != monture.get("_id")
	]
	return cargaison


# ── Le Bagage ────────────────────────────────────────────────────────────────────

def est_bagage(porteur: dict) -> bool:
	return est_monture(porteur) and (porteur or {}).get("espece") == ESPECE_BAGAGE


def est_ferme(porteur: dict, now: int | None = None) -> bool:
	"""Bagage refermé après une défaite. Vérification PARESSEUSE : l'heure passée, il est ouvert."""
	return est_bagage(porteur) and ferme_encore_s(porteur, now) > 0


def ferme_encore_s(porteur: dict, now: int | None = None) -> int:
	"""Secondes réelles avant réouverture (0 = ouvert)."""
	maintenant = now_epoch() if now is None else now
	return max(0, int((porteur or {}).get("ferme_jusqu_a") or 0) - int(maintenant))


def fermer(monture: dict, now: int | None = None) -> None:
	"""À 0 PV il claque son couvercle : rien n'est perdu, tout est inaccessible
	`BAGAGE_FERMETURE_H` heures réelles. Il se répare dedans. Mute, sans save."""
	maintenant = now_epoch() if now is None else now
	monture["ferme_jusqu_a"] = int(maintenant + character_stats.BAGAGE_FERMETURE_H * 3600)
	derived = _derives_de(monture)
	monture["currentPV"] = derived.pv_max
	monture["currentPM"] = derived.pm_max
	monture["effets_actifs"] = []


def recevoir_compagnon(character: dict, espece_doc: dict | None, get_doc_fn=None) -> dict | None:
	"""Récompense `compagnon` d'une quête : crée le doc et l'attache, UN SEUL par personnage.
	None s'il en a déjà un, ou si l'espèce est absente. Mute `character`, sans save."""
	if not espece_doc or any(m.get("espece") == espece_doc.get("_id")
							 for m in montures_possedees(character, get_doc_fn)):
		return None
	monture = creer_monture(espece_doc, {}, character)
	acquerir(character, monture)
	return monture


def refus_du_porteur(porteur: dict, ref, get_doc_fn=None) -> str:
	"""Raison pour laquelle ce porteur refuse CET objet, quel qu'en soit le poids (chaîne vide =
	accepté) : un Bagage fermé n'accepte rien, ouvert il ne veut d'aucun contenant."""
	if not est_bagage(porteur):
		return ""
	if est_ferme(porteur):
		return "Le couvercle ne s'ouvre pas."
	if ((get_doc_fn or get_doc)(item_ref_id(ref)) or {}).get("contenant"):
		return "Le Bagage recrache le contenant et claque le couvercle : jamais un de ces objets dans un autre."
	return ""


# ── Portage ──────────────────────────────────────────────────────────────────────

def est_monture(porteur: dict) -> bool:
	return (porteur or {}).get("type") == "monture"


def image_de(monture: dict, espece_doc: dict | None) -> str:
	"""Image d'une monture : celle de son ESPÈCE, relue à chaque vue (jamais recopiée à l'achat).
	Un GUIDE garde son propre portrait (une personne, pas une bête). Repli sur l'`image` du doc :
	monture achetée avant que l'image cesse d'être recopiée, dont l'espèce n'en aurait plus."""
	if est_guide(monture):
		return (monture or {}).get("image", "")
	return (espece_doc or {}).get("image") or (monture or {}).get("image", "")


def est_guide(porteur: dict) -> bool:
	"""Guide local (utils/guides.py) : un doc `monture:*` portant le bloc `guide`. Il a le
	statut d'une monture en combat, en portage et au tour de monde ; ce prédicat marque les
	seules exceptions (plafond, relâche, harnachement, écurie, capacité)."""
	return est_monture(porteur) and bool((porteur or {}).get("guide"))


def charge_max_porteur(porteur: dict, get_doc_fn=None) -> int:
	"""Plafond de charge de N'IMPORTE QUEL porteur du groupe — chokepoint qui aiguille
	entre la dérivée standard et la capacité démultipliée d'une monture. À utiliser
	partout où le porteur peut être l'un ou l'autre (transferts, payloads)."""
	if est_monture(porteur):
		return charge_max_monture(porteur, get_doc_fn)
	return charge_max_of(porteur)

# Le test « cette référence rentre-t-elle ? » reste `recrutement.peut_porter`, qui
# délègue ici pour le plafond : un seul endroit décide de la capacité, un seul autre
# décide de l'admission.
