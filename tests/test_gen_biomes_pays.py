# Pavage et table de dev/gen_biomes_pays.py — logique pure, sans image ni dump.
import importlib.util
import os

import pytest

# numpy : dépendance du seul générateur, absente de requirements.txt (image) et souvent du Python local.
np = pytest.importorskip("numpy")

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("gen_biomes_pays", os.path.join(RACINE, "dev", "gen_biomes_pays.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)


def _cases(rects):
	vues = {}
	for _v, x0, y0, w, h in rects:
		for y in range(y0, y0 + h):
			for x in range(x0, x0 + w):
				vues[(x, y)] = vues.get((x, y), 0) + 1
	return vues


def test_le_pavage_ne_superpose_rien_et_reste_dans_son_biome():
	rng = np.random.default_rng(3)
	grille = G.lisser(rng.integers(0, 4, (24, 40)), np.ones((24, 40), bool), tache_min=4)
	libres = np.ones_like(grille, bool)
	libres[5:9, 5:12] = False  # un placement déjà posé
	rects = G.paver(grille, libres)
	assert rects
	vues = _cases(rects)
	assert max(vues.values()) == 1
	for v, x0, y0, w, h in rects:
		assert (grille[y0:y0 + h, x0:x0 + w] == v).all() and v != 0
		assert libres[y0:y0 + h, x0:x0 + w].all()


def test_un_bloc_uniforme_tient_en_un_seul_rectangle():
	grille = np.zeros((10, 12), int)
	grille[2:8, 3:11] = 2
	assert G.paver(grille, np.ones_like(grille, bool)) == [(2, 3, 2, 8, 6)]


def test_la_coupure_en_latitude():
	assert G.biome_de("taiga|toundra@68", 70.0) == "zone:taiga"
	assert G.biome_de("taiga|toundra@68", 60.0) == "zone:toundra"
	assert G.biome_de("taiga|toundra@68", None) == "zone:taiga"
	assert G.biome_de("-", 10.0) is None


@pytest.mark.parametrize("cle", sorted(G.TABLE))
def test_chaque_carte_nomme_une_entree_lisible_par_grappe(cle):
	entrees = G.TABLE[cle]
	assert len(entrees) == G.K
	for e in entrees:
		assert e == "-" or e.replace("|", "").replace("@", "").replace(".", "").replace("-", "").replace("_", "").isalnum()
		if "@" in e:
			choix, borne = e.split("@")
			assert len(choix.split("|")) == 2 and float(borne) == float(borne)


def test_le_mont_hermon_reste_hors_de_tout_biome():
	"""Lore : l'Hermon des Grigori, « qu'aucun monstre n'approche » — aucune zone ne s'y pose."""
	reserve = G.cases_hors_biome("lieu:levant")
	assert (56, 2) in reserve
	grille = np.ones((48, 86), int)
	libres = np.ones_like(grille, bool)
	for x, y in reserve:
		libres[y, x] = False
	assert not reserve & set(_cases(G.paver(grille, libres)))
