# utils/competences.py
# Compétences de vocation : un doc CouchDB `competence:*` porte une vocation, un niveau,
# un mode (`passive` / `active`) et des `effets` au format des sorts/consommables
# ({degats, pv, pm, regen_pv, regen_pm, buffs, duree}). Miroir de `utils/sorts.py`, à deux
# différences près : `cout_pm` peut valoir 0 (un sort exige > 0) et il n'y a pas de composants.
#
# PASSIVE = permanente. Ses buffs/régén sont dénormalisés dans character["competences_bonus"]
# (pattern d'equipment_bonus), recalculé à la création et à chaque apprentissage, puis replié
# par utils/consommables.caracts_avec_buffs / regen_bonus — le seul chokepoint des buffs, donc
# une passive est effective partout (fiche, exploration, snapshot de combat) sans autre code.
#
# ACTIVE = coûte 1 action (+ cout_pm PM). Une active `cible:"soi"` applique sa part
# instantanée ET empile ses buffs/régén — sur character["effets_actifs"] en EXPLORATION,
# sur le snapshot du porteur en COMBAT (décrémenté à son tour, reversé sur le personnage à
# la fin du combat). Même mécanique des deux côtés, comme pour les consommables et les sorts.
# Une active `cible:"ennemi"` porte son jet dans la donnée (`jet`: cc / cd / magique).
#
# Apprentissage : character["competences_connues"] (liste d'ids). Coût en points de
# caractéristique = (niveau + 1) × COMPETENCE_COUT_COEFF, dès que vocations_niveaux[vocation]
# ≥ niveau. Pas de grimoire (l'équivalent viendra avec l'arbre de compétences). Une
# compétence d'une FAMILLE exclue par la vocation (champ `famille` du doc contre
# `familles_exclues` de rules:vocations) reste inapprenable — même règle et même code que
# les sorts (utils/sorts.apprentissage_exclu).
#
# À la CRÉATION, les vocations HORS SORT_VOCATIONS_DEPART choisissent une compétence de
# niveau 0 (complément exact du choix de sort — on choisit l'un ou l'autre, jamais les deux).
#
# Logique pure (get_doc/find_docs injectés), ne sauvegarde jamais — les endpoints persistent.

from models import character_stats
from utils.consommables import _as_int, _as_signed_int, poser_effet
from utils.sorts import (
	CIBLE_DEFAUT, CIBLES, INCANTATION_PA_DEFAUT, INCANTATION_PA_MAX, JETS,
	MAINTIEN_PM_MAX, _bonus_dict, _portee_de_doc, _sensibilite_charge, _temps_de_doc,
	apercu_effets, capacite_utilisable_combat, concat_degats, portee_effective, resoudre_temps,
	mur_effectif, capacite_utilisable_exploration, famille_de, familles_exclues, part_durative,
)
from utils.zones_effet import normaliser_zone
from utils import pieges
from utils import exigence_arme
from utils import exigence_caract
from utils import murs

MODES = ("passive", "active")
# JETS vient de utils.sorts (source unique partagée avec les sorts) ; seul le DÉFAUT
# diffère : martial ici (`cc`), magique là-bas.


def normaliser_competence(doc) -> dict | None:
	"""Vue normalisée d'un doc `competence:*`, ou None si ce n'est pas une compétence
	valide (type ≠ "competence", vocation absente). Contrairement aux sorts, un coût en
	PM nul est légitime : une compétence martiale ne consomme pas de magie."""
	doc = doc or {}
	if doc.get("type") != "competence" or not doc.get("vocation"):
		return None
	mode = str(doc.get("mode") or "passive")
	if mode not in MODES:
		mode = "passive"
	cible = str(doc.get("cible") or CIBLE_DEFAUT)
	if cible not in CIBLES:
		cible = CIBLE_DEFAUT
	jet = str(doc.get("jet") or "cc")
	if jet not in JETS:
		jet = "cc"
	return {
		"id": doc.get("_id", ""),
		"nom": doc.get("nom", "Compétence"),
		"icon": doc.get("icon", "⚡"),
		"description": doc.get("description", ""),
		"vocation": doc.get("vocation"),
		# Type de la compétence, pour l'exclusion d'apprentissage par vocation — même
		# champ et même règle que les sorts (cf. utils/sorts.FAMILLE_*).
		"famille": famille_de(doc),
		"niveau": _as_int(doc.get("niveau")),
		"mode": mode,
		"cout_pm": _as_int(doc.get("cout_pm")),
		# RECHARGE en tours (capacité innée d'un MONSTRE, cf. utils/capacites_monstre) :
		# après usage, elle ne revient qu'au bout de N de ses tours. 0 = aucune.
		"recharge": _as_int(doc.get("recharge")),
		# ENTRETIEN en PM par round — une garde qu'on tient (cf. utils/sorts, § les trois
		# notions du temps magique). Même borne, même défaut neutre, et même piège de liste
		# blanche que `zone` et `animation` juste en dessous.
		"maintien": _temps_de_doc(doc, "maintien", MAINTIEN_PM_MAX, 0)[0],
		# Formulé (`"5-{Vol/25}"`) ⇒ résolu au lancement par `sorts.resoudre_temps`.
		"maintien_formule": _temps_de_doc(doc, "maintien", MAINTIEN_PM_MAX, 0)[1],
		# PA de LANCEMENT — une compétence peut elle aussi demander plusieurs tours à
		# s'armer (une visée longue, une posture qu'on prend). Longtemps absent ici
		# DÉLIBÉRÉMENT : la canalisation n'avait qu'un chemin de résolution, propre aux
		# sorts, et normaliser le champ sans le brancher aurait affiché « ⏱ 4 PA » sur une
		# compétence qui serait partie du premier coup. Le chokepoint de lancement est
		# désormais PARTAGÉ (`combat._lancer_capacite`), et le champ est branché des deux
		# côtés. Défaut neutre : 1 PA ⇒ aucune migration.
		"incantation": _temps_de_doc(doc, "incantation", INCANTATION_PA_MAX, INCANTATION_PA_DEFAUT)[0],
		"incantation_formule": _temps_de_doc(doc, "incantation", INCANTATION_PA_MAX,
											 INCANTATION_PA_DEFAUT)[1],
		# Sensibilité à la CHARGE PORTÉE — même champ et même lecture que les sorts
		# (`sorts._sensibilite_charge`, source unique) : le contrat est partagé, la
		# sensibilité ne doit pas en avoir deux interprétations.
		"sensibilite_charge": _sensibilite_charge(doc),
		"cible": cible,
		"jet": jet,
		"portee": max(1, _portee_de_doc(doc)[0] or 1),
		# Formule de portée (`"2+{Ag/20}"`) — même lecture que les sorts (`portee_effective`).
		"portee_formule": _portee_de_doc(doc)[1],
		# Zone d'effet (ou None) — même bloc et même règle que les sorts
		# (cf. utils/zones_effet.py). Absente ⇒ la seule case de la cible.
		"zone": normaliser_zone(doc.get("zone")),
		# Mur dressé (utils/murs.py), ou None — même bloc que les sorts.
		"mur": murs.normaliser_mur(doc.get("mur")),
		"effets": _bonus_dict(doc.get("effets")),
		# Condition d'activation optionnelle : {"battle_map_tags": [...]} — la
		# compétence n'agit en combat que si la carte porte l'un de ces tags
		# (condition_remplie). Absente = toujours active.
		"condition": dict(doc.get("condition") or {}),
		# EXIGENCE D'ARME (cf. utils/exigence_arme) : {modes, tags} ou None. Active ⇒ refusée
		# sans l'arme ; passive ⇒ sans effet sans l'arme (`bonus_passifs`).
		"arme": exigence_arme.normaliser_arme(doc.get("arme")),
		# EXIGENCES DE CARACTÉRISTIQUE (cf. utils/exigence_caract) : {stat: seuil} sur la caract
		# BRUTE, posées sur les seules compétences hors norme. Vide ⇒ aucune condition.
		"exigences": exigence_caract.normaliser(doc.get("exigences")),
		# Animation de combat (doc `animation:*`), optionnelle — même liste blanche, même
		# piège que pour les sorts : sans ce champ, la liaison n'atteint jamais le moteur.
		"animation": str(doc.get("animation") or ""),
		# Animation de ZONE, optionnelle — même contrat que pour les sorts.
		"animation_zone": str(doc.get("animation_zone") or ""),
		# POSE DE PIÈGE (bloc `pose_piege`, cf. utils/pieges.normaliser_pose) : la
		# compétence n'est pas lancée par `_lancer_capacite` mais par l'action de combat
		# `poser_piege`, qui consomme son item. None ⇒ compétence ordinaire.
		"pose_piege": pieges.normaliser_pose(doc.get("pose_piege")),
	}


def condition_remplie(comp: dict, map_tags) -> bool:
	"""Évalue la `condition` d'une compétence (ou d'un sort — champ partagé) contre les
	tags du terrain de combat (tags de la battle_map ∪ zone_tags). Condition absente ou
	vide = toujours vraie ; `battle_map_tags` = vrai si l'intersection est non vide."""
	cond = (comp or {}).get("condition") or {}
	requis = cond.get("battle_map_tags")
	if not requis:
		return True
	return bool(set(str(t) for t in requis) & set(str(t) for t in (map_tags or [])))


def est_passive(comp: dict) -> bool:
	return (comp or {}).get("mode") == "passive"


def est_active(comp: dict) -> bool:
	return (comp or {}).get("mode") == "active"


def est_aura(comp: dict) -> bool:
	"""Une AURA = une passive qui porte une `zone`. Ancrée TOUJOURS sur son porteur
	(`origine`/`cible` ignorés), elle ne vaut que pour ceux qu'elle couvre : positionnelle en
	combat (`combat._recalculer_auras`), tout le groupe — montures comprises — en exploration
	(`auras_recues`).
	Elle sort donc du repli inconditionnel de `bonus_passifs`."""
	return est_passive(comp) and bool((comp or {}).get("zone"))


def entree_aura(comp: dict) -> dict:
	"""Forme DÉNORMALISÉE d'une aura (clé `auras` de `competences_bonus`) : de quoi l'appliquer
	sans relire la base — le moteur de combat n'y a pas accès."""
	eff = (comp or {}).get("effets") or {}
	return {
		"id": comp.get("id", ""),
		"nom": comp.get("nom", "Aura"),
		"icon": comp.get("icon", "✨"),
		"zone": dict(comp.get("zone") or {}),
		"buffs": {str(k): int(v) for k, v in (eff.get("buffs") or {}).items()},
		"regen_pv": _as_signed_int(eff.get("regen_pv")),
		"regen_pm": _as_signed_int(eff.get("regen_pm")),
		"esquive": _as_int(eff.get("esquive")),
	}


def competence_utilisable_combat(comp: dict) -> bool:
	"""Éligibilité combat : active ET (part instantanée — dégâts, PV, PM, ou furtivité,
	état de combat posé instantanément — OU part à DURÉE). Miroir exact de
	sorts.sort_utilisable_combat : un buff pur est désormais utilisable en combat, le
	snapshot le portant et le décrémentant au tour de son porteur.

	⚠️ Miroir aussi des trois ajouts de `sort_utilisable_combat` : une compétence
	MAINTENUE, un saut ou un lien de vie n'ont rien à poser sur la cible et seraient
	refusés comme « sans effet ».

	⚠️ « Miroir » n'est plus une promesse tenue à la main : la règle vit dans
	`sorts.capacite_utilisable_combat`, partagée avec les sorts et avec les deux gardes du
	moteur. Il ne reste ici que ce qui est PROPRE aux compétences — une passive ne se lance
	pas."""
	return est_active(comp) and capacite_utilisable_combat(comp)


def competence_utilisable_exploration(comp: dict) -> bool:
	"""Éligibilité exploration : active, NON offensive (`soi` ou `allie`), et au moins un
	effet applicable hors combat (soin/PM instantanés, ou buffs/régén/esquive à durée).
	Refus des mécaniques de ROUND (incantation longue, entretien) et de GRILLE (saut, lien
	de vie) compris — la règle vit dans `sorts.capacite_utilisable_exploration`, partagée
	avec les sorts. Il ne reste ici que ce qui est PROPRE aux compétences : une passive ne
	se lance pas."""
	return est_active(comp) and capacite_utilisable_exploration(comp)


def empiler_effet_competence(character: dict, comp: dict) -> dict | None:
	"""Empile la part à durée (buffs/régén) d'une compétence active sur
	character["effets_actifs"] (mute en place, NE SAUVEGARDE PAS). Même forme d'entrée que
	les consommables/sorts → tick_effets/caracts_avec_buffs/regen_bonus/chips inchangés.
	⚠️ Réutiliser la MÊME compétence ne cumule pas : `poser_effet` remplace l'entrée
	précédente (durée relancée depuis le dernier usage)."""
	eff = (comp or {}).get("effets") or {}
	if not part_durative(eff):
		return None
	entry = {
		"competence_id": (comp or {}).get("id", ""),
		"nom": (comp or {}).get("nom", "Compétence"),
		"icon": (comp or {}).get("icon", "⚡"),
		"buffs": dict(eff.get("buffs") or {}),
		"regen_pv": _as_signed_int(eff.get("regen_pv")),
		"regen_pm": _as_signed_int(eff.get("regen_pm")),
		"esquive": _as_int(eff.get("esquive")),
		"restants": _as_int(eff.get("duree")),
	}
	if _as_int(eff.get("vol")):
		entry["vol"] = 1
	return poser_effet(character, entry)


# ── Passives : bonus permanent dénormalisé ───────────────────────────────────────

def competences_connues_docs(character: dict, get_doc) -> list:
	"""Docs normalisés des compétences connues du personnage (ids morts ignorés), puis celles
	qu'un objet PORTÉ accorde (`pouvoirs_objets`, marquées `accorde_par`)."""
	from utils import pouvoirs_objets
	out = []
	connues = list((character or {}).get("competences_connues") or [])
	for cid in connues:
		comp = normaliser_competence(get_doc(cid))
		if comp:
			out.append(comp)
	for cid, objet in pouvoirs_objets.accordes(character, get_doc, "competence:").items():
		if cid in connues:
			continue
		comp = normaliser_competence(get_doc(cid))
		if comp:
			out.append({**comp, "accorde_par": objet})
	return out


class _ArmesPortees:
	"""Armes portées lues UNE fois, et seulement si une compétence a une exigence : un
	personnage sans exigence ne relit aucun item de plus qu'avant."""

	def __init__(self, character: dict, get_doc):
		self._character, self._get_doc, self._liste = character, get_doc, None

	def liste(self) -> list:
		if self._liste is None:
			self._liste = exigence_arme.armes_portees(self._character, self._get_doc)
		return self._liste


def exigence_remplie(character: dict, comp: dict, apprise: bool = True) -> bool:
	"""Exigences de caractéristique de `comp` remplies par le porteur (caract BRUTE). Un
	pouvoir d'OBJET (`accorde_par`, ou toute compétence hors `competences_connues`) en est
	exempt : l'objet a sa propre `restriction`. Une compétence pas encore apprise (liste des
	apprenables) passe `apprise=False`."""
	if (comp or {}).get("accorde_par") or (
			apprise and (comp or {}).get("id") not in ((character or {}).get("competences_connues") or [])):
		return True
	return exigence_caract.satisfaite(comp, exigence_caract.brutes(character))


def competences_bloquees(character: dict, get_doc) -> list:
	"""Ids des compétences connues dont l'exigence n'est PAS remplie — figés au snapshot de
	combat (les caracts brutes ne bougent pas en combat), comme les armes portées."""
	return [c["id"] for c in competences_connues_docs(character, get_doc)
			if c.get("exigences") and not exigence_remplie(character, c)]


def bonus_passifs(character: dict, get_doc) -> dict:
	"""Somme des buffs/régén/esquive des compétences PASSIVES connues :
	{buffs, regen_pv, regen_pm, esquive, buffs_sources}. Les actives n'y contribuent jamais
	(leur effet passe par effets_actifs à l'usage). Les passives portant une `condition` sont
	EXCLUES de ce repli inconditionnel : elles ne valent que là où la condition s'évalue, au
	snapshot de combat (cf. furtivite_passive). `buffs_sources` = [{nom, icon, buffs}], le
	détail nommé du même agrégat (tooltip de la fiche), miroir d'EquipmentBonus.

	Les AURAS (passive + `zone`) sont exclues de la somme de la même façon et listées à
	part dans `auras` (cf. `est_aura`) : elles ne valent que pour ceux qu'elles couvrent.

	PASSIVES À FORMULE (`"buffs": {"R": "{Vol/10}"}`) : l'agrégat garde la FORMULE, jamais
	sa valeur — sous-bloc `formules` ({buffs, regen_pv, regen_pm, esquive}, formules
	concaténées) et `formules` par source nommée. Elle est résolue à la LECTURE par
	`consommables.competences_bonus_resolu`, sur la caract BRUTE : l'agrégat n'étant
	réécrit qu'à l'apprentissage, une valeur figée ici serait fausse dès la première montée
	de caractéristique."""
	buffs: dict = {}
	formules: dict = {}
	sources: list = []
	auras: list = []
	regen_pv = regen_pm = esquive = 0
	detection_pieges = desamorcage = ambidextre = pistage = riposte = 0
	venin_arme = vengeance = 0
	fureur: dict = {}
	reliques = {"epines": "", "morsure": {}, "renaissance": 0, "dette_sang": 0, "veilleur": 0}
	armes = _ArmesPortees(character, get_doc)
	for comp in competences_connues_docs(character, get_doc):
		if not est_passive(comp) or comp.get("condition"):
			continue
		# Passive à EXIGENCE D'ARME : elle ne compte que l'arme en main. Recalculée à chaque
		# équipement / retrait (`synchroniser_competences_bonus`, appelé par equip/unequip).
		if comp.get("arme") and not exigence_arme.satisfaite(comp["arme"], armes.liste()):
			continue
		# Passive à EXIGENCE DE CARACTÉRISTIQUE non remplie : inactive (recalée à chaque
		# chargement de /play et à chaque montée de carac, `synchroniser_competences_bonus`).
		if not exigence_remplie(character, comp):
			continue
		if est_aura(comp):
			auras.append(entree_aura(comp))
			continue
		eff = comp["effets"]
		propres = {}
		for k, delta in (eff.get("buffs") or {}).items():
			buffs[str(k)] = int(buffs.get(str(k), 0)) + int(delta)
			propres[str(k)] = int(propres.get(str(k), 0)) + int(delta)
		f = eff.get("formules") or {}
		f_buffs = {str(k): v for k, v in (f.get("buffs") or {}).items()}
		for k, texte in f_buffs.items():
			formules.setdefault("buffs", {})[k] = concat_degats(formules.get("buffs", {}).get(k, ""), texte)
		for k in ("regen_pv", "regen_pm", "esquive"):
			if f.get(k):
				formules[k] = concat_degats(formules.get(k, ""), f[k])
		if propres or f_buffs:
			source = {
				"nom":   comp.get("nom", "?"),
				"icon":  comp.get("icon", "✨"),
				"buffs": propres,
			}
			if f_buffs:
				source["formules"] = f_buffs
			sources.append(source)
		regen_pv += _as_signed_int(eff.get("regen_pv"))
		regen_pm += _as_signed_int(eff.get("regen_pm"))
		esquive += _as_int(eff.get("esquive"))
		detection_pieges += _as_int(eff.get("detection_pieges"))
		desamorcage += _as_int(eff.get("desamorcage"))
		ambidextre = max(ambidextre, min(1, _as_int(eff.get("ambidextre"))))
		pistage = max(pistage, min(1, _as_int(eff.get("pistage"))))
		riposte = max(riposte, min(1, _as_int(eff.get("riposte"))))
		venin_arme = max(venin_arme, _as_int(eff.get("venin_arme")))
		vengeance = max(vengeance, _as_int(eff.get("vengeance")))
		for k, v in (eff.get("fureur") or {}).items():
			fureur[k] = max(fureur.get(k, 0), _as_int(v))
		# Passives de relique : non cumulées. Dés et affaiblissement : la première source.
		for cle in ("epines", "morsure"):
			reliques[cle] = reliques[cle] or eff.get(cle)
		for cle in ("renaissance", "dette_sang", "veilleur"):
			reliques[cle] = max(reliques[cle], _as_int(eff.get(cle)))
	# Pièges, ambidextrie : clés lues `.get(…, 0)` partout (snapshot de combat) — un agrégat
	# d'avant ne les porte pas, et n'en a pas besoin : apprendre la compétence le recalcule.
	bonus = {"buffs": buffs, "regen_pv": regen_pv, "regen_pm": regen_pm, "esquive": esquive,
			 "detection_pieges": detection_pieges, "desamorcage": desamorcage,
			 "buffs_sources": sources, "auras": auras, "formules": formules}
	# Clé posée seulement si acquise : sinon chaque agrégat déjà en base différerait de son
	# recalcul et `synchroniser_competences_bonus` réécrirait tous les personnages.
	if ambidextre:
		bonus["ambidextre"] = ambidextre
	if pistage:
		bonus["pistage"] = pistage
	if riposte:
		bonus["riposte"] = riposte
	for cle, valeur in (("venin_arme", venin_arme), ("vengeance", vengeance), ("fureur", fureur),
						*reliques.items()):
		if valeur:
			bonus[cle] = valeur
	return bonus


def recompute_competences_bonus(character: dict, get_doc) -> dict:
	"""Recalcule character["competences_bonus"] depuis la source de vérité (les docs des
	compétences connues) — miroir de recompute_equipment_bonus. Mute, NE SAUVEGARDE PAS."""
	bonus = bonus_passifs(character, get_doc)
	character["competences_bonus"] = bonus
	return bonus


def _porte_un_pouvoir(character: dict, get_doc) -> bool:
	from utils import pouvoirs_objets
	return bool(pouvoirs_objets.accordes(character, get_doc, "competence:"))


def synchroniser_competences_bonus(character: dict, get_doc) -> bool:
	"""Recale `competences_bonus` sur les docs ACTUELS de ses compétences connues ; True si
	l'agrégat a changé (à persister par l'appelant). `competences_bonus` n'est réécrit qu'à
	la création et à l'apprentissage : sans cette relecture, une passive rééquilibrée en base
	(ou un agrégat d'avant `buffs_sources`/`auras`) resterait figé sur le personnage. Un perso
	sans compétence connue n'a rien à relire. Coût : une lecture par compétence connue, servie
	par le cache de requête (`competence:` est un préfixe de contenu)."""
	character = character or {}
	if not character.get("competences_connues") and not character.get("competences_bonus") \
			and not _porte_un_pouvoir(character, get_doc):
		return False
	frais = bonus_passifs(character, get_doc)
	if character.get("competences_bonus") == frais:
		return False
	character["competences_bonus"] = frais
	return True


def furtivite_passive(character: dict, get_doc, map_tags) -> int:
	"""Bonus de furtivité conféré par les PASSIVES à l'entrée d'un combat, conditions
	évaluées contre les tags du terrain (battle_map ∪ zone). 0 = pas furtif. En cas de
	sources multiples on prend le MAX (être caché ne se cumule pas, on garde la
	meilleure dissimulation)."""
	best = 0
	armes = _ArmesPortees(character, get_doc)
	for comp in competences_connues_docs(character, get_doc):
		if not est_passive(comp) or not condition_remplie(comp, map_tags):
			continue
		if comp.get("arme") and not exigence_arme.satisfaite(comp["arme"], armes.liste()):
			continue
		if not exigence_remplie(character, comp):
			continue
		best = max(best, _as_int(comp["effets"].get("furtivite")))
	return best


# ── Auras : l'EXPLORATION (tout le groupe) ───────────────────────────────────────

def auras_du_groupe(membres: list) -> list:
	"""Auras émises par le groupe, dans l'ordre des membres (principal EN TÊTE, cf.
	`expedition.membres`). Lues sur l'agrégat dénormalisé de chacun : aucune lecture base.
	Hors combat il n'y a pas de grille — le groupe marche ensemble, l'aura couvre tout le
	monde, porteur compris."""
	out = []
	for m in membres or []:
		out.extend(dict(a) for a in ((m or {}).get("competences_bonus") or {}).get("auras") or [])
	return out


def appliquer_auras_groupe(membres: list, montures: list | None = None) -> list:
	"""Pose `auras_recues` (origine « aura » de `consommables`) sur chaque membre du groupe
	ET sur ses `montures`. Mute SANS sauver ; renvoie les docs dont le champ a changé —
	l'appelant ne réécrit qu'eux. Champ absent ⇒ aucune aura reçue : un doc d'avant tourne
	comme avant.

	ÉMETTEURS = `membres` seuls (`expedition.membres`, CLAUDE.md §7 : une monture n'a pas de
	compétence). BÉNÉFICIAIRES = membres + montures : une aura se REÇOIT, elle ne demande
	aucune action — et en combat `beneficiaires_de_zone` sert déjà les montures."""
	auras = auras_du_groupe(membres)
	changes = []
	for m in [*(membres or []), *(montures or [])]:
		if m is None:
			continue
		if (m.get("auras_recues") or []) != auras:
			m["auras_recues"] = [dict(a) for a in auras]
			changes.append(m)
	return changes


def competences_epinglees_effectives(character: dict, get_doc) -> list:
	"""Compétences d'accès rapide (barre d'icônes en combat), ids ordonnés — miroir de
	sorts_epingles_effectifs.

	Champ `competences_epinglees` présent → liste filtrée aux compétences encore connues
	(ordre conservé, y compris vide = choix explicite du joueur). Champ absent →
	**auto-épinglage de la première ACTIVE connue** (une passive n'a pas d'usage en
	barre d'action), sans migration."""
	character = character or {}
	connues = character.get("competences_connues") or []
	if "competences_epinglees" in character:
		epingles = character.get("competences_epinglees") or []
		return [c for c in epingles if c in connues]
	for cid in connues:
		comp = normaliser_competence(get_doc(cid))
		if comp and est_active(comp):
			return [cid]
	return []


# ── Apprentissage ────────────────────────────────────────────────────────────────

def cout_apprentissage(comp: dict) -> int:
	"""Coût en points de caractéristique : (niveau + 1) × COMPETENCE_COUT_COEFF
	(lecture via le module — la world-var est réassignée à chaud)."""
	return (_as_int((comp or {}).get("niveau")) + 1) * character_stats.COMPETENCE_COUT_COEFF


def vocation_choisit_competence(voc) -> bool:
	"""Vrai si la vocation choisit une COMPÉTENCE de départ à la création — c'est-à-dire
	toute vocation qui ne choisit pas un SORT. Source unique de la règle (le client la
	re-dérive de la même liste)."""
	return bool(voc) and voc not in character_stats.SORT_VOCATIONS_DEPART


def competences_apprenables(character: dict, find_docs, rules_vocations=None) -> list:
	"""Compétences achetables par le personnage : celles de sa vocation, de niveau atteint,
	de famille non exclue, pas déjà connues. Chaque entrée est enrichie de `cout_points`.

	`rules_vocations` (doc rules:vocations, ou sa `value`) porte les `familles_exclues` de
	la vocation. Omis ⇒ aucune exclusion : un appelant qui ne le passe pas obtient
	exactement la liste d'avant."""
	character = character or {}
	voc = character.get("voc")
	niveau_voc = _as_int((character.get("vocations_niveaux") or {}).get(voc, 0))
	connues = set(character.get("competences_connues") or [])
	exclues = familles_exclues(voc, rules_vocations)
	from utils.consommables import caracts_avec_buffs
	caracts = caracts_avec_buffs(character)
	out = []
	for doc in find_docs({"type": "competence"}) or []:
		# Filtre AVANT la normalisation, sur les champs bruts qu'elle recopie tels quels
		# (`vocation`, `_id` → `id`) : normaliser le millier de compétences de toutes les
		# vocations à chaque payload de fiche était le gros du calcul d'un achat.
		if (doc or {}).get("vocation") != voc or (doc or {}).get("_id") in connues:
			continue
		comp = normaliser_competence(doc)
		if not comp or comp["id"] in connues or comp["vocation"] != voc:
			continue
		if niveau_voc < comp["niveau"]:
			continue
		# Famille interdite à cette vocation : la compétence n'apparaît pas dans la liste
		# (l'endpoint `apprendre_competence` refait le test — la liste n'est pas la garde).
		if comp["famille"] and comp["famille"] in exclues:
			continue
		# Formules à caractéristiques RÉSOLUES pour ce personnage (cf. `liste_competences_payload`) ;
		# une passive sur la caract BRUTE, comme le jeu l'appliquera.
		comp = resoudre_temps(comp, caracts)
		comp["effets"] = apercu_effets(comp["effets"], caracts if not est_passive(comp)
									   else (character.get("caracteristiques_current") or {}))
		comp["cout_points"] = cout_apprentissage(comp)
		# Exigence de caractéristique : listée quand même (l'objectif reste visible), mais
		# `exigence_ok` faux ⇒ bouton grisé ; `apprendre_competence` refait le test.
		comp["exigence_requise"] = exigence_caract.libelle(comp["exigences"])
		comp["exigence_ok"] = exigence_remplie(character, comp, apprise=False)
		# Arme exigée, ANNONCÉE seulement (pas d'`arme_ok`) : l'équipement porté au moment
		# de l'achat ne dit rien de celui du combat — l'apprentissage n'en dépend pas.
		comp["arme_requise"] = exigence_arme.libelle(comp.get("arme"))
		out.append(comp)
	out.sort(key=lambda c: (c["niveau"], c["nom"]))
	return out


def competences_depart_par_vocation(find_docs) -> dict:
	"""Compétences niveau 0 groupées par vocation — choix de la compétence de départ à la
	création : {vocation: [{id, nom, icon, description, mode}]}."""
	out: dict = {}
	for doc in find_docs({"type": "competence"}) or []:
		comp = normaliser_competence(doc)
		if not comp or comp["niveau"] != 0:
			continue
		out.setdefault(comp["vocation"], []).append({
			"id": comp["id"], "nom": comp["nom"], "icon": comp["icon"],
			"description": comp["description"], "mode": comp["mode"],
		})
	for lst in out.values():
		lst.sort(key=lambda c: (c["mode"], c["nom"]))
	return out


# ── Pièges : compétences qui OUVRENT une action de combat (cf. utils/pieges.py) ────
# Passives (jamais lancées par `_lancer_capacite`), mais elles ont une case dans la barre
# d'action : 🔎 fouiller (détection), 🛠 désamorcer, et une case par piège à poser.
# ⚠️ La case n'est QUE le bouton : la détection À L'APPROCHE vaut sans elle (elle lit
# `competences_bonus`, comme toute passive).

ACTIONS_PIEGES = ("fouiller", "desamorcer", "poser_piege")


def action_piege(comp: dict) -> str | None:
	"""Action de combat ouverte par cette compétence (normalisée), ou None. Une pose prime :
	son bloc dit tout ; sinon le bonus de désamorçage, puis celui de détection."""
	comp = comp or {}
	if comp.get("pose_piege"):
		return "poser_piege"
	eff = comp.get("effets") or {}
	if _as_int(eff.get("desamorcage")) > 0:
		return "desamorcer"
	if _as_int(eff.get("detection_pieges")) > 0:
		return "fouiller"
	return None


def actions_pieges_payload(character: dict, get_doc) -> list:
	"""Compétences de pièges connues, pour les cases de la barre de combat (et leur ⚙) :
	[{id, nom, icon, niveau, action}] — plus, pour une pose, {item, item_nom, stock, danger,
	zone, portee} (`stock` = exemplaires au sac ; 0 ⇒ case grisée, le router refuse de toute
	façon). Ordre : niveau puis nom."""
	from utils.characters import item_ref_id   # paresseux : même prudence que charge_magie
	sac = [item_ref_id(r) for r in (character or {}).get("inventaire") or []]
	out = []
	for comp in competences_connues_docs(character, get_doc):
		action = action_piege(comp)
		if not action:
			continue
		entree = {"id": comp["id"], "nom": comp["nom"], "icon": comp["icon"],
				  "niveau": comp["niveau"], "action": action}
		pose = comp.get("pose_piege")
		if pose:
			item_doc = get_doc(pose["item"]) or {}
			entree.update({
				"icon": pose.get("icon") or comp["icon"],
				"item": pose["item"], "item_nom": item_doc.get("nom", pose["item"]),
				"stock": sum(1 for i in sac if i == pose["item"]),
				"danger": pose["danger"], "zone": pose["zone"], "portee": pose["portee"],
			})
		out.append(entree)
	out.sort(key=lambda c: (c["niveau"], c["nom"]))
	return out


# ── Payload UI ───────────────────────────────────────────────────────────────────

def liste_competences_payload(character: dict, get_doc, contexte: str,
							  etat_charge: tuple | None = None, caracts: dict | None = None) -> list:
	"""Compétences connues pour l'UI (rendu initial ET resync après action). Contexte
	"combat" : seules les actives à part instantanée (sélecteur ⚡). Contexte "exploration" :
	TOUTES les compétences connues (l'onglet ⚡ est un catalogue), drapeau `utilisable` pour
	les seules actives lançables hors combat — une passive n'est jamais « utilisable »."""
	# Une SEULE mesure de la charge pour toute la liste : `penalite_porteur` résoudrait
	# l'inventaire à chaque compétence, soit autant de lectures base que d'entrées.
	# ⚠️ `etat_charge` : en COMBAT, la charge vraie est celle du SNAPSHOT (le butin
	# ramassé n'est pas encore dans l'inventaire du doc) — l'appelant la passe, sinon
	# l'étiquette d'une case resterait au tarif d'avant le ramassage.
	# ⚠️ Import PARESSEUX : `charge_magie` tire `consommables`, dont ce module dépend déjà —
	# le charger au niveau module ferait dépendre l'import des compétences de l'ordre.
	from utils import charge_magie
	_ratio, _canal = etat_charge or charge_magie.etat_porteur(character, get_doc)

	def _pen(capa):
		return charge_magie.penalite_finale(_ratio, capa, _canal)

	# Caracts du porteur pour les formules à caractéristiques (cf. `liste_sorts_payload`).
	if caracts is None:
		from utils.consommables import caracts_avec_buffs
		caracts = caracts_avec_buffs(character)

	armes = _ArmesPortees(character, get_doc)
	out = []
	for comp in competences_connues_docs(character, get_doc):
		if contexte == "combat" and not competence_utilisable_combat(comp):
			continue
		# Entretien et PA d'incantation FORMULÉS, résolus pour ce porteur (comme la portée).
		temps = resoudre_temps(comp, caracts)
		# EXIGENCE D'ARME : décidée ICI (le client ne connaît pas les tags des armes portées).
		# En combat, les slots du doc sont ceux du snapshot : on ne s'équipe pas en combat.
		arme_ok = not comp.get("arme") or exigence_arme.satisfaite(comp["arme"], armes.liste())
		# EXIGENCE DE CARACTÉRISTIQUE (caract BRUTE) : non remplie ⇒ inactive, partout.
		exigence_ok = exigence_remplie(character, comp)
		out.append({
			"utilisable": exigence_ok and (True if contexte == "combat"
						  else (competence_utilisable_exploration(comp) and arme_ok)),
			# « Ag 38 · F 29 » — vide sans exigence ; `exigence_ok` faux ⇒ ⛔ / « inactive ».
			"exigence_requise": exigence_caract.libelle(comp.get("exigences")),
			"exigence_ok": exigence_ok,
			# « une arme de tir (arc) » — vide sans exigence ; `arme_ok` faux ⇒ case grisée
			# (active) ou « inactive » (passive). `arme_profil` : mode d'attaque emprunté
			# (cac/jet/tir) quand l'exigence le désigne, miroir de `combat._profil_emprunte`.
			"arme_requise": exigence_arme.libelle(comp.get("arme")),
			"arme_ok": arme_ok,
			"arme_profil": (exigence_arme.mode_emprunte(comp["arme"], armes.liste())
							if comp.get("arme") else None),
			"competence_id": comp["id"],
			"nom": comp["nom"],
			"icon": comp["icon"],
			"description": comp["description"],
			"niveau": comp["niveau"],
			"mode": comp["mode"],
			# Passive de piège qui a sa case de barre (🔎 / 🛠 / pose) — cf. `action_piege`.
			"action_piege": action_piege(comp),
			"cout_pm": comp["cout_pm"],
			# L'entretien par round ET les PA de lancement, comme pour les sorts : sans eux
			# le client ne peut ni annoncer la facture, ni griser une case impayable, ni
			# prévenir qu'une compétence va absorber plusieurs tours.
			"maintien": temps["maintien"],
			"incantation": temps["incantation"],
			"cible": comp["cible"],
			"jet": comp["jet"],
			"portee": max(1, portee_effective(comp, caracts) or 1),
			# Étiquette de la case + aperçu des cases touchées, comme pour les sorts.
			"zone": comp["zone"],
			"mur": mur_effectif(comp, caracts),
			# Condition de terrain (`battle_map_tags`) : affichée sous la compétence.
			"condition": comp.get("condition") or {},
			# Une PASSIVE se résout sur la caract BRUTE (cf. `consommables.competences_bonus_resolu`) :
			# l'afficher sur les caracts buffées annoncerait une valeur que le jeu n'applique pas.
			"effets": apercu_effets(comp["effets"], caracts if not est_passive(comp)
									else (character.get("caracteristiques_current") or {})),
			# CHARGE PORTÉE : le coût et l'entretien RÉELLEMENT facturés ici et maintenant,
			# à côté de leur base. Le client affiche « 12 → 14 PM » et grise sur l'effectif :
			# sans ces clés il proposerait un sort au tarif à vide que le serveur refuserait.
			"sensibilite_charge": comp["sensibilite_charge"],
			"cout_pm_effectif": charge_magie.cout_pm_effectif(comp["cout_pm"], _pen(comp)),
			"maintien_effectif": charge_magie.maintien_effectif(temps["maintien"], _pen(comp)),
			# Pouvoir d'un objet porté (🏆) : nom de l'objet, sinon None (compétence apprise).
			"accorde_par": comp.get("accorde_par"),
		})
	return out
