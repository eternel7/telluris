"""Recettes islandaises des grands ateliers (dev/gen_islande_grands_ateliers.py) — forme du lot, sans
base. Fausse feuille, croisement et collisions : contrôlés sur le dump au lancement (gen_bourrellerie.main)."""

import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

from dev import gen_bourrellerie as socle  # noqa: E402
from dev import gen_islande_grands_ateliers as gen  # noqa: E402
from models import character_stats  # noqa: E402
from utils import marche  # noqa: E402


def test_toutes_portees_par_l_islande():
	for slug in gen.RECETTES:
		assert marche.portees_recette(socle.recette_doc(slug, gen.RECETTES)) == (gen.ISLANDE,), slug


def test_seulement_des_grandes_maisons():
	assert all(cat in character_stats.LIEU_CATEGORIES_FUSION for cat, *_r in gen.RECETTES.values())


def test_chaque_produit_a_son_doc_et_inversement():
	assert set(gen.RECETTES) == set(gen.ITEMS)


def test_ids_distincts():
	ids = [socle.recette_doc(s, gen.RECETTES)["_id"] for s in gen.RECETTES]
	assert len(ids) == len(set(ids))


def test_un_seul_fichier_pour_la_commande():
	assert gen.SORTIE == gen.SOURCE_MAISONS
	maisons = [{"_id": "lieu:a"}, {"_id": "item:x", "v": 1}]
	lot = [{"_id": "item:x", "v": 2}, {"_id": "recette:y"}]
	assert gen.fusionner(maisons, lot) == [{"_id": "lieu:a"}, {"_id": "item:x", "v": 2}, {"_id": "recette:y"}]
