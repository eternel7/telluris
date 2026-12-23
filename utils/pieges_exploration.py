# utils/pieges_exploration.py
# Pièges HORS COMBAT (pur) : un lieu où l'on marche, tagué `pieges_<q>_<d>` (utils/pieges.py),
# est piégé sous les pas du groupe. Règles arrêtées par l'Auteur (23/12/2026) :
#   • tirés à l'ENTRÉE dans le lieu, gardés jusqu'à la sortie (sémantique de `pnj_present`) ;
#   • le MEILLEUR détecteur du groupe tente un jet à ≤ PIEGE_PORTEE_DETECTION cases, un seul
#     par piège ; un piège repéré se voit, et se déclenche quand même si l'on marche dessus ;
#   • un membre AU HASARD (principal ou compagnon, jamais une monture) le subit, plancher 1 PV ;
#   • désamorçage volontaire, au contact : une tentative par membre et par piège — hors combat
#     aucune action ne se paie, une tentative sans limite réussirait toujours ;
#   • combat SUR PLACE : ce sont les MÊMES pièges (`pour_combat` → `reprendre_du_combat`).
#
# character["pieges_lieu"] = {"lieu": <id>, "pieges": [forme de pieges.nouveau_piege]}
#
# ⚠️ `vue_client` est le SEUL filtre des pièges encore cachés : ne jamais servir le champ brut.
# Mute sans sauver : l'appelant persiste le personnage PUIS les compagnons touchés.

import copy
import random

from utils import pieges
from utils.consommables import caracts_avec_buffs, poser_effet
from utils.vol import sol_exploration

CHAMP = "pieges_lieu"


def _d100(rand_fn) -> int:
	return int(rand_fn() * 100) + 1


def _case(character: dict) -> tuple | None:
	pos = (character or {}).get("position") or {}
	return (int(pos["x"]), int(pos["y"])) if "x" in pos and "y" in pos else None


def pieges_ici(character: dict) -> list:
	"""Pièges du lieu où se trouve le personnage (liste VIVE, cachés compris)."""
	etat = (character or {}).get(CHAMP) or {}
	return (etat.get("pieges") or []) if etat.get("lieu") == (character or {}).get("lieu") else []


def poser(character: dict, lieu_doc: dict | None, connexions=(), rand_fn=None) -> bool:
	"""Tire les pièges du lieu si le personnage vient d'y entrer. Renvoie True si le champ a
	changé. Loin de la case d'arrivée, jamais sur un passage. Lieu sans tag ⇒ champ retiré."""
	lieu_doc = lieu_doc or {}
	lieu_id = lieu_doc.get("_id")
	if ((character.get(CHAMP) or {}).get("lieu")) == lieu_id and lieu_id:
		return False
	params = pieges.parametres_du_tag(lieu_doc.get("tags"))
	cells = lieu_doc.get("cells")
	depart = _case(character)
	if params is None or not cells or depart is None:
		return character.pop(CHAMP, None) is not None
	passages = {(int(n["pos"][0]), int(n["pos"][1]))
				for c in connexions or [] for n in c.get("nodes") or []
				if n.get("lieu") == lieu_id and len(n.get("pos") or []) == 2}
	dims = {"x": max(len(r or []) for r in cells), "y": len(cells)}
	character[CHAMP] = {"lieu": lieu_id, "pieges": pieges.placer_pieges(
		cells, dims, [depart], passages, params[0], params[1], rand_fn=rand_fn,
		types=pieges.types_du_tag(lieu_doc.get("tags")), au_sol_fn=sol_exploration)}
	return True


# ── Acteurs ──────────────────────────────────────────────────────────────────

def _nom(membre: dict) -> str:
	return (membre or {}).get("prenom") or (membre or {}).get("nom") or "?"


def _acteur(membre: dict, get_doc_fn=None) -> dict:
	"""Vue d'un membre au format lu par `pieges.seuil_*` (clés du snapshot de combat)."""
	caracts = caracts_avec_buffs(membre)
	bonus = membre.get("competences_bonus") or {}
	acteur = {"int": caracts.get("Int", 0), "ag": caracts.get("Ag", 0),
			  "detection_pieges": int(bonus.get("detection_pieges") or 0),
			  "desamorcage": int(bonus.get("desamorcage") or 0)}
	if acteur["desamorcage"] > 0 and get_doc_fn:
		acteur["outils_desamorcage"] = pieges.outils_desamorcage(membre.get("inventaire"), get_doc_fn)
	return acteur


# ── Le pas ───────────────────────────────────────────────────────────────────

def au_pas(character: dict, compagnons: list, vole: bool = False,
		   crediter_fn=None, rand_fn=None, des_fn=None) -> dict | None:
	"""Le groupe vient d'ARRIVER sur une case : détection, puis déclenchement. Un groupe dont le
	meneur VOLE repère mais ne déclenche rien. `crediter_fn(membre, xp)` crédite le détecteur.
	Renvoie {reperes: [...], declenche: {...} | None} pour les toasts, ou None si rien."""
	poses, case = pieges_ici(character), _case(character)
	if not poses or case is None:
		return None
	rand_fn = rand_fn or random.random
	membres = [character, *(compagnons or [])]
	reperes = _detecter(poses, case, membres, crediter_fn, rand_fn)
	declenche = None
	piege = next((p for p in poses if pieges.est_actif(p) and pieges.couvre(p, [case])), None)
	if piege is not None and not vole:
		declenche = _declencher(piege, membres, rand_fn, des_fn)
	return {"reperes": reperes, "declenche": declenche} if reperes or declenche else None


def _detecter(poses: list, case: tuple, membres: list, crediter_fn, rand_fn) -> list:
	a_portee = [p for p in poses if p.get("etat") == pieges.ETAT_CACHE and not p.get("tentes")
				and pieges.distance_piege(p, [case]) <= pieges.PIEGE_PORTEE_DETECTION]
	if not a_portee:
		return []
	detecteurs = [(m, a) for m in membres for a in [_acteur(m)] if a["detection_pieges"] > 0]
	reperes = []
	for p in a_portee if detecteurs else []:
		membre, acteur = max(detecteurs, key=lambda d: pieges.seuil_detection(d[1], p))
		p["tentes"] = [membre.get("_id") or ""]
		if _d100(rand_fn) > pieges.seuil_detection(acteur, p):
			continue
		p["etat"] = pieges.ETAT_DETECTE
		if crediter_fn:
			crediter_fn(membre, pieges.XP_DETECTION)
		reperes.append({"nom": p["nom"], "icon": p["icon"], "par": _nom(membre), "xp": pieges.XP_DETECTION})
	return reperes


def _declencher(piege: dict, membres: list, rand_fn, des_fn) -> dict:
	if des_fn is None:
		# Import PARESSEUX : `utils.combat` importe ce module.
		from utils.combat import roll_dice as des_fn
	piege["etat"] = pieges.ETAT_DECLENCHE
	victime = membres[min(int(rand_fn() * len(membres)), len(membres) - 1)]
	avant = int(victime.get("currentPV", 1) or 0)
	degats = max(0, int(des_fn(piege.get("degats") or pieges.degats_de(piege.get("danger", 1)))))
	victime["currentPV"] = max(min(avant, 1), avant - degats)   # hors combat, un piège ne tue pas
	eff = piege.get("effets") or {}
	if eff.get("duree"):
		source = pieges.source_de(piege)
		poser_effet(victime, {
			"source_id": source["id"], "nom": source["nom"], "icon": source["icon"],
			"buffs": dict(eff.get("buffs") or {}), "regen_pv": int(eff.get("regen_pv") or 0),
			"regen_pm": int(eff.get("regen_pm") or 0), "esquive": 0, "canalisation": 0,
			"restants": int(eff["duree"])})
	return {"nom": piege["nom"], "icon": piege["icon"], "victime": _nom(victime),
			"meneur": victime is membres[0], "degats": avant - victime["currentPV"],
			"duree": int(eff.get("duree") or 0)}


# ── Désamorçage ──────────────────────────────────────────────────────────────

def _meilleur_desamorceur(piege: dict, membres: list, get_doc_fn=None) -> tuple | None:
	"""(membre, vue) du meilleur seuil parmi ceux qui n'ont pas déjà échoué sur CE piège."""
	deja = piege.get("tentes_desamorcage") or []
	aptes = [(m, a) for m in membres for a in [_acteur(m, get_doc_fn)]
			 if a["desamorcage"] > 0 and (m.get("_id") or "") not in deja]
	return max(aptes, key=lambda d: pieges.seuil_desamorcage(d[1], piege)) if aptes else None


def _au_contact(piege: dict, case: tuple) -> bool:
	return piege.get("etat") == pieges.ETAT_DETECTE and pieges.distance_piege(piege, [case]) <= 1


def desamorcer(character: dict, compagnons: list, piege_id: str, get_doc_fn=None,
			   crediter_fn=None, rand_fn=None) -> tuple:
	"""(résultat, erreur). Le meilleur désamorceur qui n'a pas encore échoué tente un jet ;
	raté à ≥ OUTIL_CASSE_JET, son outil se brise et quitte son sac. `membre` du résultat = le doc
	à sauver s'il n'est pas le principal."""
	case = _case(character)
	piege = next((p for p in pieges_ici(character) if p.get("id") == piege_id), None)
	if piege is None or case is None or not _au_contact(piege, case):
		return None, "Aucun piège à désamorcer ici."
	choix = _meilleur_desamorceur(piege, [character, *(compagnons or [])], get_doc_fn)
	if choix is None:
		return None, "Personne dans le groupe ne peut désamorcer ce piège."
	membre, acteur = choix
	seuil = pieges.seuil_desamorcage(acteur, piege)
	jet = _d100(rand_fn or random.random)
	res = {"membre": membre, "par": _nom(membre), "nom": piege["nom"], "icon": piege["icon"],
		   "jet": jet, "seuil": seuil, "reussi": jet <= seuil, "outil_brise": None, "xp": 0}
	if res["reussi"]:
		piege["etat"] = pieges.ETAT_DESAMORCE
		res["xp"] = pieges.XP_DESAMORCAGE
		if crediter_fn:
			crediter_fn(membre, pieges.XP_DESAMORCAGE)
		return res, None
	piege.setdefault("tentes_desamorcage", []).append(membre.get("_id") or "")
	brise = pieges.briser_outil(acteur, jet)
	if brise:
		membre["inventaire"] = pieges.retirer_outils_brises(membre.get("inventaire"), [brise["item"]])
		res["outil_brise"] = brise["nom"]
	return res, None


# ── Client ───────────────────────────────────────────────────────────────────

def vue_client(character: dict, compagnons: list) -> dict:
	"""{visibles: [{id,x,y,nom,icon,etat}], desamorcables: [id]} — jamais un piège caché, ni ce
	qui le trahirait (dégâts, danger, jets)."""
	poses, case = pieges_ici(character), _case(character)
	membres = [character, *(compagnons or [])]
	return {
		"visibles": [{k: p[k] for k in ("id", "x", "y", "nom", "icon", "etat")}
					 for p in poses if p.get("etat") != pieges.ETAT_CACHE],
		"desamorcables": [p["id"] for p in poses if case and _au_contact(p, case)
						  and _meilleur_desamorceur(p, membres)],
	}


# ── Combat sur place ─────────────────────────────────────────────────────────

def pour_combat(character: dict, lieu_doc: dict | None, connexions=(), rand_fn=None) -> list | None:
	"""Pièges d'exploration à reprendre dans un combat livré sur la carte du lieu (copie), tirés
	s'ils ne l'étaient pas encore. None = lieu non piégé."""
	if pieges.parametres_du_tag((lieu_doc or {}).get("tags")) is None:
		return None
	poser(character, lieu_doc, connexions, rand_fn)
	return copy.deepcopy(pieges_ici(character))


def reprendre_du_combat(character: dict, combat_doc: dict) -> None:
	"""Fin d'un combat sur place : l'état des pièges du MONDE revient à l'exploration, si le
	personnage est toujours dans ce lieu. Les pièges posés par le joueur restent au combat."""
	lieu = (combat_doc or {}).get("pieges_lieu")
	if not lieu or character.get("lieu") != lieu:
		return
	character[CHAMP] = {"lieu": lieu, "pieges": [
		copy.deepcopy(p) for p in combat_doc.get("pieges") or [] if p.get("camp") == pieges.CAMP_MONDE]}
