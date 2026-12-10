# utils/formation.py
# Formation de combat du groupe (pur) : chaque membre (compagnon, monture, guide) reçoit une
# case RELATIVE au principal sur une grille carrée centrée sur lui, réglée dans le panneau 👥.
#
# - Le HAUT de la grille est l'AVANT : au combat, la formation est tournée par quart de tour
#   vers le barycentre des monstres (`cap_face`, `tourner`).
# - Combat d'EMBUSCADE (le chef de la rencontre a l'IA de déplacement `embuscade`) : la
#   formation est ignorée, placement d'avant (`combat_embuscade`).
# - Grille de côté IMPAIR, 3 au moins, qui grandit avec le groupe (`cote_grille`).
# - Les personnes escortées et les gardes n'ont pas de case : placées au plus près, comme avant.
# - Aucune migration : `character["formation"]` absent ⇒ placement d'avant. La forme stockée
#   est NORMALISÉE à la lecture (membre parti, case hors grille, case prise ⇒ ignorés).
# Verrouillé par tests/test_formation.py.

from utils import ia_monstre

COTE_MIN = 3
# La grille offre au moins deux cases par personne (principal compris) : de quoi CHOISIR une
# disposition, pas seulement caser tout le monde. 1 à 3 membres → 3×3, 4 à 11 → 5×5…
CASES_PAR_PERSONNE = 2

CAP_AVANT = "haut"


def cote_grille(nb_membres: int) -> int:
	"""Côté (impair) de la grille de formation pour `nb_membres` membres hors principal."""
	personnes = 1 + max(0, int(nb_membres or 0))
	cote = COTE_MIN
	while cote * cote < CASES_PAR_PERSONNE * personnes:
		cote += 2
	return cote


def normaliser(brute, ids: list, cote: int) -> dict:
	"""{id: {dx, dy}} propre : membres de `ids` seuls, décalages entiers dans la grille, jamais
	la case du principal, une case par membre — à case disputée, le premier de `ids` gagne."""
	rayon = cote // 2
	brute = brute if isinstance(brute, dict) else {}
	prises = {(0, 0)}
	out = {}
	for mid in ids:
		p = brute.get(mid)
		if not isinstance(p, dict):
			continue
		try:
			dx, dy = int(p.get("dx")), int(p.get("dy"))
		except (TypeError, ValueError):
			continue
		if max(abs(dx), abs(dy)) > rayon or (dx, dy) in prises:
			continue
		prises.add((dx, dy))
		out[mid] = {"dx": dx, "dy": dy}
	return out


def formation_de(character: dict, ids: list) -> dict:
	"""Positions effectives du personnage pour les membres `ids` présents."""
	return normaliser((character or {}).get("formation"), ids, cote_grille(len(ids)))


def vue(character: dict, ids: list) -> dict:
	"""Bloc `formation` du panneau 👥 (les identités des membres sont déjà dans le payload)."""
	return {"cote": cote_grille(len(ids)), "positions": formation_de(character, ids),
			"avant": CAP_AVANT}


# ── Combat ───────────────────────────────────────────────────────────────────────

def chef_de_rencontre(monstres: list) -> dict | None:
	"""Le monstre le plus menaçant : `xp_reward` (paliers sur la menace du spécimen,
	`utils/xp_monstre`), puis le niveau du profil ; ex æquo, le premier listé."""
	meilleur, cle = None, None
	for m in monstres or []:
		k = (float(m.get("xp_reward") or 0), int(m.get("niveau") or 0))
		if cle is None or k > cle:
			meilleur, cle = m, k
	return meilleur


def combat_embuscade(monstres: list) -> bool:
	"""Combat d'embuscade : l'IA de déplacement du chef de la rencontre est `embuscade`."""
	chef = chef_de_rencontre(monstres)
	return chef is not None and ia_monstre.ia_de(chef)["deplacement"] == "embuscade"


def cap_face(origine: tuple, cibles: list) -> str:
	"""Cap (haut/bas/gauche/droite) de `origine` vers le barycentre de `cibles` ((x, y)) :
	axe dominant, horizontal à égalité ; aucune cible ou aucun écart ⇒ l'avant de la grille."""
	if not cibles:
		return CAP_AVANT
	bx = sum(c[0] for c in cibles) / len(cibles) - origine[0]
	by = sum(c[1] for c in cibles) / len(cibles) - origine[1]
	if bx == 0 and by == 0:
		return CAP_AVANT
	if abs(bx) >= abs(by):
		return "droite" if bx > 0 else "gauche"
	return "bas" if by > 0 else "haut"


def tourner(dx: int, dy: int, cap: str) -> tuple:
	"""Décalage de la grille (haut = avant) tourné pour faire face à `cap` (y vers le bas)."""
	if cap == "bas":
		return (-dx, -dy)
	if cap == "droite":
		return (-dy, dx)
	if cap == "gauche":
		return (dy, -dx)
	return (dx, dy)
