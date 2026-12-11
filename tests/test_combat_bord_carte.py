"""Grands jetons au BORD de la carte (utils/jetons.py, Auteur 11/12) : une case d'emprise hors
carte ne bloque pas et ne compte pas, tant que les cases centrales restent dedans — au
placement, au saut, à la ligne de vue et au pas."""
from utils import combat as combat_util
from utils import jetons

JETON_DRAGON = {"largeur": 3, "profondeur": 2, "forme": "triangle"}


def _grille(w, h):
	cells = [[1] * w for _ in range(h)]
	return {"cells": cells, "dims": {"x": w, "y": h}, "nav": {}}


def test_pose_qui_deborde_faute_de_place():
	"""Carte d'une case de large : un 3x2 n'y tient dans aucun sens. Sans `dims`, pas de
	pose ; avec, il déborde des deux côtés, voie centrale dans la carte."""
	grid = _grille(1, 6)
	region = {(0, y) for y in range(6)}
	repere = {"pos": {"x": 0, "y": 5}}
	sonde = {"jeton": JETON_DRAGON}
	assert not combat_util._poser_emprise(sonde, sorted(region), region, set(), repere)
	assert combat_util._poser_emprise(sonde, sorted(region), region, set(), repere,
									  dims=grid["dims"])
	x0, y0, w, h = jetons.emprise(sonde)
	assert all(combat_util._dans_carte(grid)(*c) for c in jetons.cases_centrales((x0, y0, w, h)))
	assert any(not combat_util._dans_carte(grid)(*c) for c in jetons.cases_emprise(sonde))


def test_pose_entiere_toujours_preferee():
	grid = _grille(8, 8)
	region = {(x, y) for x in range(8) for y in range(8)}
	sonde = {"jeton": JETON_DRAGON}
	assert combat_util._poser_emprise(sonde, [(0, 0)], region, set(), {"pos": {"x": 0, "y": 7}},
									  dims=grid["dims"])
	assert all(combat_util._dans_carte(grid)(*c) for c in jetons.cases_emprise(sonde))


def test_saut_qui_deborde_du_bord():
	grid = _grille(6, 6)
	sauteur = {"id": "monstre_0", "pos": {"x": 2, "y": 2}, "cap": "bas", "jeton": JETON_DRAGON}
	doc = {"joueurs": [], "monstres": [sauteur], "grid": grid}
	effets = {"saut": 5}
	# Destination = coin haut-gauche, désigné DANS la carte ; le reste peut déborder.
	assert combat_util._verifier_saut(doc, sauteur, effets, 4, 0, grid) == {}, "une colonne hors carte"
	assert combat_util._verifier_saut(doc, sauteur, effets, 5, 0, grid)["error"] == "Hors de la zone."


def test_ligne_de_vue_ignore_les_cases_hors_carte():
	grid = _grille(5, 5)
	dragon = {"pos": {"x": -1, "y": 0}, "cap": "bas", "jeton": JETON_DRAGON}
	cible = {"pos": {"x": 4, "y": 4}}
	assert combat_util._vue_acteurs(grid["cells"], dragon, cible)
