# utils/banc_test.py
# Banc de quête 🧪 (pur) : un ADMINISTRATEUR teste le déroulement d'une quête sans en subir la
# difficulté, sur un PERSONNAGE DE TEST jetable — jamais sur un vrai personnage.
#
#   · Personnage de test : clone d'un personnage de l'admin, marqué `test: true`, avec un
#     INSTANTANÉ (`test_instantane`) pris au clonage ; « Restaurer » le remet dans cet état.
#     Les liens vers des docs EXTERNES (compagnons, montures, protégés, propriétés,
#     implantation, table de taverne…) sont RETIRÉS du clone : ces docs appartiennent à
#     l'original, le clone les muterait (Convention §1 : leur appartenance se prouve par le
#     lien vers CE personnage).
#   · Raccourcis : aller à l'objectif (`destinations`), avancer l'objectif (`avancer`, par les
#     hooks `quetes.maj_progress_*` du vrai jeu), gagner le combat (`victoire_immediate`, puis
#     la VRAIE `finalize_combat`), avancer l'horloge (`vieillir`), forcer une condition
#     (`forcer_condition`, même vocabulaire que `utils/acces`).
#   · Chaque raccourci est écrit dans le carnet 📖 (`journaliser`, préfixe 🧪) : à la relecture
#     d'un déroulé, on sait ce qui a été joué et ce qui a été sauté.
#
# ⚠️ GARDE UNIQUE : `actif(user, character)` = admin ET personnage de test. Toutes les routes
# `/api/banc/*` qui mutent un personnage passent par elle (routers/banc_test.py) ; le panneau
# 🧪 de /play et le bouton 🏆 de /combat ne sont rendus que sous la même garde.
#
# ⚠️ L'HORLOGE n'est PAS une horloge globale : on VIEILLIT les dates du personnage de test
# (quêtes actives : `*_at` ← −N h). Une course échue l'est donc pour lui seul, au prochain
# passage paresseux (Convention §5) ; les offres des tableaux et les docs partagés ne bougent pas.
#
# Logique pure (Convention §2) : DB injectée, on MUTE sans sauver — l'appelant persiste.

import copy

from utils.espece_source import espece_source
from utils import influence
from utils import journal
from utils import quetes
from utils import zones as zones_util
from utils.acces import poser_laissez_passer, revoquer
from utils.characters import lieu_label, noter_victoire
from utils.enigmes import etat_de
from utils.recrutement import RANGS

CHAMP_TEST = "test"
CHAMP_INSTANTANE = "test_instantane"
CHAMP_SOURCE = "test_source"
CHAMP_HORLOGE = "test_horloge_h"   # cumul des heures « vieillies », affiché dans le panneau
SUFFIXE_NOM = " · test"
PREFIXE_JOURNAL = "🧪 "
PAR_BANC = "banc_test"            # auteur des laissez-passer posés par le banc

# Retirés du clone : les liens vers des docs EXTERNES qui appartiennent à l'original, et ses
# COMMANDES chez les artisans (déjà payées par l'original : copiées, la même pièce se
# retirerait deux fois).
CHAMPS_LIENS_EXTERNES = (
	"groupe", "montures", "proteges", "compagnie", "residence", "proprietes", "colons",
	"association", "demande_association", "implantations", "taverne_table", "atelier_courant",
	"encaisse_clones", "escorte_offerte", "commandes",
)

# Le personnage de test ne touche pas le monde des joueurs (refus 403, contrôlé par `est_test`) :
#   · ni vente aux boutiques (`routers/user.sell_item`) — son butin forcé n'entre pas en rayon ;
#   · ni compagnon à louer, ni embauche d'un compagnon-JOUEUR (`routers/auberge`) — l'XP et la
#     part des victoires forcées remonteraient à l'original d'un vrai joueur ;
#   · ni bien acheté ou loué (`routers/proprietes`) — une porte neuve sur la carte de tous ;
#   · ni colonisation (`routers/colonisation._personnage`) — implantation sur la carte d'un pays,
#     dons et défense chez l'implantation d'un autre.
REFUS_MONDE_PARTAGE = "Personnage de test 🧪 : réservé aux vrais personnages."
# Ce que la restauration ne touche jamais : l'identité du doc et du banc lui-même.
CHAMPS_HORS_INSTANTANE = ("_id", "_rev", "user_id", CHAMP_TEST, CHAMP_INSTANTANE, CHAMP_SOURCE)
# Gardes d'idempotence (« déjà versé / déjà collecté » par id de combat) : elles ne font que
# CROÎTRE. Restaurées, un combat fini encore en base se finaliserait une seconde fois (XP et
# butin en double) : la restauration garde leur valeur courante.
CHAMPS_GARDES = ("combats_recompenses", "butin_collectes")
# Borne des identifiants saisis dans le panneau (cité, quête, énigme, lieu).
IDENT_MAX = 200

# Types d'objectif à compteur, que « Avancer » fait progresser par les hooks du vrai jeu.
# Transport et escorte n'ont pas de compteur : ils se jouent en ALLANT à l'objectif (la
# rencontre et la dépose se résolvent à l'arrivée, `_effets_arrivee`).
TYPES_AVANCABLES = ("kill", "collect", "visite", "chasse", "enigme")

# Conditions forçables : la clé est celle de `utils/acces` / des dialogues.
CONDITIONS_FORCABLES = ("rang_min", "quete_reussie", "quete_echouee", "quete_retard",
						"enigme_resolue", "lieu_visite",
						"combat_gagne", "laissez_passer", "event", "periode")


# ── Garde ──────────────────────────────────────────────────────────────────────

def est_admin(user: dict | None) -> bool:
	return bool(user) and user.get("admin") == 1


def est_test(character: dict | None) -> bool:
	return bool((character or {}).get(CHAMP_TEST))


def actif(user: dict | None, character: dict | None) -> bool:
	"""LA garde du banc : un administrateur, sur SON personnage de test."""
	return (est_admin(user) and est_test(character)
			and (character or {}).get("user_id") == (user or {}).get("_id"))


# ── Personnage de test ─────────────────────────────────────────────────────────

def _etat(character: dict) -> dict:
	"""Copie profonde de l'état jouable (sans l'identité du doc ni le banc)."""
	return {k: copy.deepcopy(v) for k, v in character.items() if k not in CHAMPS_HORS_INSTANTANE}


def cloner(character: dict, nouvel_id: str) -> dict:
	"""Le personnage de test (non persisté) : copie de `character` sous `nouvel_id`, liens
	externes retirés, escortes en cours écartées (leurs protégés suivent l'original), instantané
	pris. L'original n'est pas touché."""
	clone = copy.deepcopy(character)
	clone.pop("_rev", None)
	clone["_id"] = nouvel_id
	for champ in CHAMPS_LIENS_EXTERNES:
		clone.pop(champ, None)
	clone["quetes_actives"] = [
		q for q in clone.get("quetes_actives") or []
		if (q.get("objectif") or {}).get("type") != "escorte"
	]
	nom = str(clone.get("nom") or "")
	if not nom.endswith(SUFFIXE_NOM):
		clone["nom"] = nom + SUFFIXE_NOM
	clone[CHAMP_TEST] = True
	clone[CHAMP_SOURCE] = character.get("_id")
	clone.pop(CHAMP_HORLOGE, None)
	prendre_instantane(clone)
	return clone


def prendre_instantane(character: dict) -> None:
	character[CHAMP_INSTANTANE] = _etat(character)


def restaurer(character: dict) -> bool:
	"""Remet le personnage de test dans l'état de son instantané. False sans instantané."""
	inst = character.get(CHAMP_INSTANTANE)
	if not est_test(character) or not isinstance(inst, dict):
		return False
	gardes = {k: character[k] for k in CHAMPS_GARDES if k in character}
	for k in [k for k in character if k not in CHAMPS_HORS_INSTANTANE]:
		del character[k]
	character.update(copy.deepcopy(inst))
	character.update(gardes)
	return True


def journaliser(character: dict, texte: str, lieu_label_txt: str = "", now: int | None = None) -> dict:
	"""Une ligne 🧪 au carnet du personnage (mute sans sauver)."""
	return journal.nouvelle_entree(character, PREFIXE_JOURNAL + texte, lieu_label_txt, now)


# ── Aller à l'objectif ─────────────────────────────────────────────────────────

def _pos(x, y) -> dict:
	return {"x": int(round(x)), "y": int(round(y))}


def position_d_entree(lieu_doc: dict, connexions: list) -> dict:
	"""Où l'on arrive dans un lieu sans connexion précise : la case d'une connexion qui mène
	AILLEURS (une porte), à défaut celle d'une connexion interne, à défaut le centre."""
	lid = (lieu_doc or {}).get("_id")
	internes = []
	for c in connexions or []:
		nodes = c.get("nodes") or []
		ici = [n for n in nodes if n.get("lieu") == lid and isinstance(n.get("pos"), (list, tuple))
			   and len(n["pos"]) >= 2]
		if not ici:
			continue
		if any(n.get("lieu") != lid for n in nodes):
			return _pos(ici[0]["pos"][0], ici[0]["pos"][1])
		internes.append(ici[0])
	if internes:
		return _pos(internes[0]["pos"][0], internes[0]["pos"][1])
	dims = (lieu_doc or {}).get("dimensions") or {}
	return _pos(int(dims.get("x", 0) or 0) // 2, int(dims.get("y", 0) or 0) // 2)


def _centre_de_zone(lieu_doc: dict, cles: list) -> dict | None:
	"""Centre du premier placement couvert par l'une de ces clés de localisation."""
	for p in (lieu_doc or {}).get("zone_influences") or []:
		if cles and zones_util.placement_couvre(p, set(cles)) and "x" in p and "y" in p:
			return _pos(p["x"], p["y"])
	return None


def _ou_vit_la_cible(obj: dict, giver_doc: dict, get_doc_fn, find_docs_fn) -> tuple:
	"""(lieu peuplé, position|None) où se trouve la cible d'un `kill` / `collect` : la cité de
	la guilde, puis — capitale — les pays où mènent ses routes (`quetes.pays_relies`). Même
	lecture que la génération du tableau (`peupler_lieu`). (None, None) si introuvable."""
	parent_id = (giver_doc or {}).get("lieu_parent")
	parent = zones_util.peupler_lieu(get_doc_fn(parent_id), get_doc_fn) if parent_id else None
	if not parent:
		return None, None
	candidats = [parent]
	if parent.get("sous_categorie") == "capitale":
		connexions = find_docs_fn({"type": "connection", "nodes": {"$elemMatch": {"lieu": parent_id}}}) or []
		candidats += quetes.pays_relies(parent, connexions, get_doc_fn)
	cible = obj.get("cible") or ""
	source = espece_source(cible, get_doc_fn) if obj.get("type") != "kill" else None
	especes = {cible} if obj.get("type") == "kill" else ({source} if source else set())
	for lieu in candidats:
		for r in lieu.get("rencontres") or []:
			if r.get("espece") in especes:
				return lieu, _centre_de_zone(lieu, r.get("zones") or [])
		if obj.get("type") == "collect":
			for r in lieu.get("ressources") or []:
				if r.get("ressource") == cible:
					return lieu, _centre_de_zone(lieu, r.get("zones") or [])
	return None, None


def destinations(character: dict, q: dict, get_doc_fn, find_docs_fn) -> list:
	"""Où « Aller » pour cette quête : `[{cle, label, lieu, position|None}]`, la plus utile
	d'abord. `position` None ⇒ l'appelant prend `position_d_entree` du lieu. Une salle de donjon
	n'est jamais une destination (on y entre par son portail, en combat)."""
	obj = q.get("objectif") or {}
	t = obj.get("type")
	giver_id = q.get("giver")
	giver_doc = get_doc_fn(giver_id) if giver_id else None
	out = []

	def ajouter(cle, label, lieu_id, position=None):
		if lieu_id and not any(d["cle"] == cle for d in out):
			doc = get_doc_fn(lieu_id)
			if doc:
				out.append({"cle": cle, "label": f"{label} : {lieu_label(doc, lieu_id)}",
							"lieu": lieu_id, "position": position})

	if t == "chasse" and obj.get("lieu"):
		pos = obj.get("position")
		ajouter("cible", "L'élite", obj["lieu"], _pos(pos["x"], pos["y"]) if pos else None)
	elif t == "visite":
		ajouter("cible", "Le lieu à visiter", obj.get("cible"))
	elif t == "enigme":
		ajouter("cible", "L'énigme", next(iter((get_doc_fn(obj.get("cible")) or {}).get("lieux") or []), None))
	elif t == "transport":
		if not q.get("livree_at"):
			ajouter("cible", "La livraison", obj.get("cible"))
	elif t == "escorte":
		rdv = obj.get("rencontre") or {}
		if not q.get("rencontre_at") and rdv.get("lieu") and not rdv.get("donjon"):
			pos = rdv.get("position")
			ajouter("rencontre", "Le rendez-vous", rdv["lieu"], _pos(pos["x"], pos["y"]) if pos else None)
		ajouter("cible", "La dépose", obj.get("cible"))
	elif t in ("kill", "collect"):
		loc = q.get("localisation") or {}
		if loc.get("lieu"):
			pos = loc.get("position")
			ajouter("cible", "La cible", loc["lieu"], _pos(pos["x"], pos["y"]) if pos else None)
		else:
			lieu, pos = _ou_vit_la_cible(obj, giver_doc, get_doc_fn, find_docs_fn)
			if lieu:
				ajouter("cible", "La cible", lieu.get("_id"), pos)
	# Choix au rendu : les antichambres de qui prendrait aussi la preuve.
	for role in ("autre", "pegre"):
		preneur = get_doc_fn(influence.rendus_de(q)[role]) if influence.rendus_de(q).get(role) else None
		ajouter(role, "Un autre preneur", influence.bloc_perso(preneur).get("antichambre"))
	ajouter("donneur", "Le donneur", (q.get("influence") or {}).get("lieu") or giver_id)
	return out


# ── Avancer l'objectif ─────────────────────────────────────────────────────────

def avancable(q: dict) -> bool:
	obj = q.get("objectif") or {}
	return obj.get("type") in TYPES_AVANCABLES and not quetes.objectif_atteint({}, q)


def avancer(character: dict, q: dict, tout: bool = False) -> int:
	"""Fait progresser l'objectif d'un cran (ou jusqu'au bout) par le hook du VRAI jeu : morts
	simulées pour `kill` / `chasse`, arrivée pour `visite`, dépôt pour `collect` (dont le seul
	chemin, `deposer_collect`, incrémente le même compteur). Renvoie la progression obtenue.
	Une quête qui n'est pas dans `quetes_actives` du personnage n'est pas touchée."""
	if not any(a is q for a in character.get("quetes_actives") or []):
		return 0
	obj = q.get("objectif") or {}
	t = obj.get("type")
	qte = int(obj.get("quantite", 0) or 0)
	reste = max(0, qte - quetes.progress_courant(character, q))
	n = reste if tout else min(1, reste)
	if n <= 0:
		return quetes.progress_courant(character, q)
	if t == "kill":
		quetes.maj_progress_kills(character, [{"espece_id": obj.get("cible"), "vivant": False}] * n)
	elif t == "chasse":
		quetes.maj_progress_chasse(character, [{"quete_chasse": q.get("id"), "vivant": False}])
	elif t == "visite":
		quetes.maj_progress_visite(character, obj.get("cible"))
	elif t == "enigme":
		quetes.maj_progress_enigme(character, obj.get("cible"))
	elif t == "collect":
		q["progress"] = quetes.progress_courant(character, q) + n
	return quetes.progress_courant(character, q)


# ── Horloge ────────────────────────────────────────────────────────────────────

def vieillir(character: dict, heures: float) -> int:
	"""Fait passer `heures` pour CE personnage : toute date `*_at` (entier) des quêtes actives
	recule d'autant — une échéance approche ou tombe, une acceptation s'éloigne. Renvoie le
	nombre de dates déplacées. Les expirations se traitent ensuite au passage (Convention §5)."""
	secondes = int(round(float(heures) * 3600))
	if secondes <= 0:
		return 0
	n = 0
	for q in character.get("quetes_actives") or []:
		for k, v in list(q.items()):
			if k.endswith("_at") and isinstance(v, int) and not isinstance(v, bool):
				q[k] = v - secondes
				n += 1
	character[CHAMP_HORLOGE] = round(float(character.get(CHAMP_HORLOGE) or 0) + float(heures), 2)
	return n


# ── Conditions ─────────────────────────────────────────────────────────────────

PREFIXES_LIEU = ("lieu:", "implantation:")


def _ident_valide(ident) -> bool:
	"""Identifiant saisi : texte non vide, borné, sans caractère de contrôle ni espace."""
	return (isinstance(ident, str) and 0 < len(ident) <= IDENT_MAX
			and not any(c.isspace() or ord(c) < 32 for c in ident))


def forcer_condition(character: dict, cle: str, filtre: dict, valeur: bool, get_doc_fn,
					 now: int) -> str:
	"""Pose (`valeur` True) ou retire (False) l'état qu'une condition teste. Renvoie le libellé
	de ce qui a été fait ; lève ValueError sur une clé ou un filtre inutilisable (422)."""
	if filtre is None:
		filtre = {}
	if not isinstance(filtre, dict):
		raise ValueError("Filtre illisible.")
	if cle not in CONDITIONS_FORCABLES:
		raise ValueError(f"Condition non forçable : {cle}")
	if cle == "rang_min":
		cite, rang = filtre.get("cite"), filtre.get("rang")
		if not _ident_valide(cite) or rang not in RANGS:
			raise ValueError("rang_min exige une cité et un rang de l'échelle.")
		rangs = character.setdefault("rangs_guilde", {})
		if valeur:
			rangs[cite] = rang
		else:
			rangs.pop(cite, None)
		return f"rang {rang if valeur else 'retiré'} — {cite}"
	ident = filtre.get("id") or filtre.get("lieu")
	if not _ident_valide(ident):
		raise ValueError(f"{cle} exige un identifiant.")
	if cle in ("quete_reussie", "quete_echouee", "quete_retard"):
		terminees = character.setdefault("quetes_terminees", [])
		terminees[:] = [t for t in terminees if t.get("id") != ident]
		if valeur:
			character["quetes_actives"] = [
				q for q in character.get("quetes_actives") or [] if q.get("id") != ident]
			terminees.append({"id": ident, "titre": "(banc de test)", "echec": cle == "quete_echouee",
							  **({"retard": True} if cle == "quete_retard" else {}),
							  "recompenses": {}, "termine_at": int(now), "banc_test": True})
	elif cle == "enigme_resolue":
		if valeur:
			e = etat_de(character, ident)
			e["resolue"], e["resolue_at"] = True, int(now)
		else:
			(character.get("enigmes") or {}).pop(ident, None)
	elif cle == "lieu_visite":
		vus = character.setdefault("lieux_visites", [])
		if valeur and ident not in vus:
			vus.append(ident)
		elif not valeur:
			vus[:] = [v for v in vus if v != ident]
	elif cle == "combat_gagne":
		if valeur:
			noter_victoire(character, ident)
		else:
			character["battle_maps_gagnees"] = [
				v for v in character.get("battle_maps_gagnees") or [] if v != ident]
	elif cle == "event":
		# Un événement des cités déclaré EN COURS pour ce seul personnage de test
		# (`calendrier.events_forces`, ignoré hors personnage de test) : rien ne change pour
		# les autres joueurs, l'horloge du monde ne bouge pas.
		if not ident.startswith("event:") or not get_doc_fn(ident):
			raise ValueError(f"Événement introuvable : {ident}")
		forces = character.setdefault("events_forces", [])
		if valeur and ident not in forces:
			forces.append(ident)
		elif not valeur:
			forces[:] = [f for f in forces if f != ident]
	elif cle == "periode":
		# Jour ou nuit IMPOSÉ à ce seul personnage de test (`calendrier.periode_effective`, ignoré
		# hors personnage de test) : l'horloge commune ne bouge pas. Une seule période à la fois.
		from utils import calendrier
		if ident not in calendrier.PERIODES:
			raise ValueError("periode exige « jour » ou « nuit ».")
		if valeur:
			character[calendrier.CHAMP_PERIODE_FORCEE] = ident
		elif character.get(calendrier.CHAMP_PERIODE_FORCEE) == ident:
			character.pop(calendrier.CHAMP_PERIODE_FORCEE, None)
	elif cle == "laissez_passer":
		# Lu en base : seulement un LIEU (jamais un doc `user:*` ou autre, même pour en tester
		# l'existence).
		lieu_doc = get_doc_fn(ident) if ident.startswith(PREFIXES_LIEU) else None
		if not lieu_doc:
			raise ValueError(f"Lieu introuvable : {ident}")
		if valeur:
			poser_laissez_passer(character, lieu_doc, PAR_BANC)
		else:
			revoquer(character, ident)
	return f"{cle} {'posé' if valeur else 'retiré'} — {ident}"


# ── Combat ─────────────────────────────────────────────────────────────────────

def victoire_immediate(combat_doc: dict) -> bool:
	"""Tous les ennemis de l'étage tombent et le combat est gagné (mute sans sauver ; l'appelant
	persiste puis appelle la VRAIE `finalize_combat` : XP, butin, quêtes `kill` / `chasse`).
	Donjon à étages : on remonte par un passage vers la surface s'il y en a un à cet étage,
	sinon on reste au lieu d'où l'on est descendu. False si le combat n'est plus actif."""
	from utils import combat as combat_util   # paresseux : 9 000 lignes, inutiles au reste du banc
	from utils import combat_arrivee
	if combat_doc.get("status") != "active":
		return False
	# ⚠️ Gardien d'un lieu : sa mort se note dans un doc PARTAGÉ (`reapparition:*`) qui le retire
	# à TOUS les joueurs pendant `reapparition_min`. Une victoire forcée n'a pas d'effet global.
	combat_doc.pop(combat_arrivee.CHAMP, None)
	for m in combat_doc.get("monstres") or []:
		if m.get("vivant", True):
			m["vivant"] = False
			m["currentPV"] = 0
	if combat_doc.get("etages"):
		surface = next((p for p in combat_doc["etages"].get("passages") or [] if p.get("surface")), None)
		if surface:
			combat_util._sortir_du_donjon(combat_doc, surface)
		else:
			xp = sum(int(m.get("xp_reward", 0) or 0)
					 for m in combat_util._monstres_de_l_expedition(combat_doc) if not m.get("vivant", True))
			combat_doc["xp_gagnee"] = xp
			combat_doc["status"] = "victoire"
	else:
		combat_util._check_victory(combat_doc)
	combat_doc.setdefault("log", []).append({
		"tour": combat_doc.get("tour", 0), "acteur": "Système", "kind": "sys",
		"texte": PREFIXE_JOURNAL + "Victoire forcée par le banc de test.",
	})
	return combat_doc.get("status") == "victoire"


# ── Vue du panneau ─────────────────────────────────────────────────────────────

def vue_quetes(character: dict, get_doc_fn, find_docs_fn) -> list:
	"""Les quêtes actives et ce que le banc sait faire pour chacune."""
	out = []
	for q in character.get("quetes_actives") or []:
		detail = quetes.quete_detail(character, q, get_doc_fn)
		out.append({
			"id": q.get("id"),
			"titre": q.get("titre", "—"),
			"type": (q.get("objectif") or {}).get("type"),
			"progress_txt": detail.get("progress_txt", ""),
			"complete": bool(detail.get("complete")),
			"avancable": avancable(q),
			"destinations": [{"cle": d["cle"], "label": d["label"]}
							 for d in destinations(character, q, get_doc_fn, find_docs_fn)],
			"expire_at": q.get("expire_at"),
		})
	return out
