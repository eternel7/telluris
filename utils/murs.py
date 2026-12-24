"""Murs de combat (pur) : des cases bloquées par une capacité, avec leurs PV et leurs PA.

Bloc `mur` d'un doc `sort:*` ou `competence:*` :
	{forme "barre"|"anneau", cases, pv (formule), pa, duree (formule), ajoure, craint_feu,
	 passe_allies, riposte ("1D8"), contact ({buffs, duree})}

Un mur dressé = N SEGMENTS (`combat_doc["murs"]`), un par case, chacun avec ses PV : on y
ouvre une brèche case par case. Il dure `duree` rounds (bornés DUREE_MIN..DUREE_MAX), sans
entretien ni concentration ; un lanceur n'en tient qu'un (relancer remplace).

Le moteur (`utils/combat`) lit ces segments en trois points seulement :
	• `_occupied_set` : un segment arrête la marche, sauf un volant (`cases_bloquees`) ;
	• `_passable` via `GrilleMuree` : un segment PLEIN (`ajoure` faux) coupe vue, tirs et zones ;
	• `_avancer_tour` : le mur tombe à son terme (`expirer`).
Clé absente ⇒ aucun mur, comportement d'avant.
"""
from utils import murs_visuels

FORMES = ("barre", "anneau")
# Bornes voulues par l'Auteur (24/12/2026) : un mur tient de 12 à 24 rounds.
DUREE_MIN = 12
DUREE_MAX = 24
CASES_MAX = 9
# Mots d'un id d'animation qui disent le FEU : un mur qui le craint prend le double.
MOTS_FEU = frozenset(("feu", "brulure", "braise", "brasier", "flammes", "soufre", "infernal"))
FACTEUR_FEU = 2


def _entier(valeur) -> int:
	try:
		return max(0, int(valeur or 0))
	except (TypeError, ValueError):
		return 0


def _formule(valeur):
	"""Entier ≥ 0, ou formule à caractéristiques gardée telle quelle."""
	return valeur.strip() if isinstance(valeur, str) and "{" in valeur else _entier(valeur)


def normaliser_mur(brut) -> dict | None:
	"""Bloc `mur` normalisé, None s'il n'y en a pas (ou s'il n'a aucun PV)."""
	if not isinstance(brut, dict) or not _formule(brut.get("pv")):
		return None
	forme = str(brut.get("forme") or FORMES[0])
	contact = brut.get("contact") if isinstance(brut.get("contact"), dict) else {}
	buffs = {str(k): int(v) for k, v in (contact.get("buffs") or {}).items()}
	return {
		"forme": forme if forme in FORMES else FORMES[0],
		"cases": max(1, min(CASES_MAX, _entier(brut.get("cases")) or 1)),
		"pv": _formule(brut.get("pv")),
		"pa": _entier(brut.get("pa")),
		"duree": _formule(brut.get("duree")) or DUREE_MIN,
		"ajoure": bool(brut.get("ajoure")),
		"craint_feu": bool(brut.get("craint_feu")),
		"passe_allies": bool(brut.get("passe_allies")),
		"riposte": str(brut.get("riposte") or "").strip(),
		"contact": {"buffs": buffs, "duree": max(1, _entier(contact.get("duree")))} if buffs else None,
	}


def resoudre(mur: dict, evaluer) -> dict:
	"""Mur chiffré pour UN lanceur. `evaluer(formule) -> int`. Les renforts de composant
	(`pv_bonus`, `pv_pct`, `duree_bonus`, posés par `sorts.doc_effectif`) s'ajoutent ici."""
	pv = max(1, evaluer(mur["pv"]))
	pv += pv * _entier(mur.get("pv_pct")) // 100 + _entier(mur.get("pv_bonus"))
	duree = evaluer(mur["duree"]) + _entier(mur.get("duree_bonus"))
	return {**mur, "pv": pv, "duree": max(DUREE_MIN, min(DUREE_MAX, duree))}


# ── Géométrie ────────────────────────────────────────────────────────────────────

def cases_barre(lanceur: tuple, case: tuple, nombre: int, tient) -> list:
	"""Cases d'une barre centrée sur `case`, EN TRAVERS de la direction lanceur → case, ramenée
	à l'axe dominant : jamais de barre en diagonale, qui se traverserait par les coins.
	Le centre d'abord, puis de part et d'autre ; un côté s'arrête au premier obstacle de
	terrain (`tient(x, y)` faux)."""
	x, y = case
	dx, dy = x - lanceur[0], y - lanceur[1]
	pas = (0, 1) if abs(dx) >= abs(dy) else (1, 0)
	cases, ouverts = [(x, y)], {1: True, -1: True}
	for n in range(1, nombre + 1):
		for sens in (1, -1):
			if len(cases) >= nombre:
				return cases
			if not ouverts[sens]:
				continue
			c = (x + pas[0] * n * sens, y + pas[1] * n * sens)
			if tient(*c):
				cases.append(c)
			else:
				ouverts[sens] = False
	return cases


def cases_anneau(emprise, tient) -> list:
	"""Cases qui ceinturent une emprise (celle de l'occupant de la case visée)."""
	dedans = set(emprise)
	autour = {(x + i, y + j) for x, y in dedans for i in (-1, 0, 1) for j in (-1, 0, 1)}
	return sorted(c for c in autour - dedans if tient(*c))


# ── État de combat ───────────────────────────────────────────────────────────────

def segments(combat_doc: dict) -> list:
	return (combat_doc or {}).get("murs") or []


def segment(combat_doc: dict, segment_id) -> dict | None:
	return next((s for s in segments(combat_doc) if s["id"] == segment_id), None)


def case_de(seg: dict) -> tuple:
	return seg["pos"]["x"], seg["pos"]["y"]


def dresser(combat_doc: dict, lanceur: dict, source: dict, mur: dict, cases: list) -> list:
	"""Pose les segments d'un mur RÉSOLU. Le mur précédent du lanceur disparaît."""
	retirer_du_lanceur(combat_doc, lanceur.get("id"))
	# Cadre de la ceinture ENTIÈRE, figé à la pose : une brèche ne doit pas déplacer le dessin.
	xs, ys = [c[0] for c in cases], [c[1] for c in cases]
	cadre = {"cadre": [min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]} \
		if mur["forme"] == "anneau" else {}
	n = combat_doc["murs_poses"] = _entier(combat_doc.get("murs_poses")) + 1
	poses = [{
		"id": f"mur_{n}_{i}", "mur_id": f"mur_{n}",
		"nom": source.get("nom", "Mur"), "icon": source.get("icon", "🧱"),
		"visuel": murs_visuels.slug_de(source), **cadre,
		"pos": {"x": x, "y": y},
		"pv": mur["pv"], "pv_max": mur["pv"], "pa": mur["pa"],
		"lanceur_id": lanceur.get("id"),
		"jusqu_a": _entier(combat_doc.get("tour")) + mur["duree"],
		**{k: mur[k] for k in ("ajoure", "craint_feu", "passe_allies", "riposte", "contact")},
	} for i, (x, y) in enumerate(cases)]
	combat_doc["murs"] = segments(combat_doc) + poses
	return poses


def du_lanceur(combat_doc: dict, lanceur_id) -> list:
	return [s for s in segments(combat_doc) if s.get("lanceur_id") == lanceur_id]


def retirer_du_lanceur(combat_doc: dict, lanceur_id) -> list:
	"""Retire le mur de ce lanceur ; rend les segments ôtés."""
	otes = du_lanceur(combat_doc, lanceur_id)
	if otes:
		combat_doc["murs"] = [s for s in segments(combat_doc) if s not in otes]
	return otes


def expirer(combat_doc: dict) -> list:
	"""Murs arrivés à terme : retirés ; rend un segment par mur tombé (pour le journal)."""
	tour = _entier((combat_doc or {}).get("tour"))
	echus = [s for s in segments(combat_doc) if s["jusqu_a"] <= tour]
	if echus:
		combat_doc["murs"] = [s for s in segments(combat_doc) if s["jusqu_a"] > tour]
	return list({s["mur_id"]: s for s in echus}.values())


def cases_bloquees(combat_doc: dict, acteur: dict | None, vole: bool) -> set:
	"""Cases que les segments ferment à `acteur` (None = à tous). Un volant passe au-dessus ;
	`passe_allies` laisse passer le camp du joueur."""
	if vole:
		return set()
	ami = acteur is not None and not str(acteur.get("id", "")).startswith("monstre_")
	return {case_de(s) for s in segments(combat_doc) if not (ami and s.get("passe_allies"))}


def est_feu(animation) -> bool:
	"""L'animation d'une attaque dit-elle le feu ? (seul marqueur d'élément de la donnée)"""
	mots = str(animation or "").rpartition(":")[2].split("_")
	return not MOTS_FEU.isdisjoint(mots)


def entamer(combat_doc: dict, seg: dict, bruts: int, feu: bool = False) -> int:
	"""Dégâts BRUTS portés à un segment : le feu double, les PA se retranchent (physique ou
	magie, c'est de la matière), 1 au moins. À 0 PV il disparaît. Rend les PV perdus."""
	bruts = max(0, int(bruts)) * (FACTEUR_FEU if feu and seg.get("craint_feu") else 1)
	avant = seg["pv"]
	seg["pv"] = max(0, avant - max(1, bruts - seg["pa"]))
	if not seg["pv"]:
		combat_doc["murs"] = [s for s in segments(combat_doc) if s is not seg]
	return avant - seg["pv"]


class GrilleMuree(list):
	"""`cells` du lieu + référence VIVE au combat : un mur plein dressé ou abattu au milieu
	d'une action change la vue aussitôt. Reste une liste ordinaire pour tout autre lecteur."""
	combat = None

	def opaque(self, x: int, y: int) -> bool:
		murs = self.combat.get("murs") if self.combat else None
		return bool(murs) and any(
			s["pos"]["x"] == x and s["pos"]["y"] == y and not s.get("ajoure") for s in murs)


def murer(cells: list, combat_doc: dict) -> GrilleMuree:
	grille = GrilleMuree(cells)
	grille.combat = combat_doc
	return grille
