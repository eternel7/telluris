"""Grands ateliers de Reykjavik et pièces du cuir de dragon (dev/gen_reykjavik_grands_ateliers.py)
— forme du lot, sans base. Budget, feuilles, catalogue et prix : contrôlés sur le dump au lancement."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

from dev import gen_reykjavik_grands_ateliers as gen  # noqa: E402
from dev import gen_trophees  # noqa: E402
from utils import marche  # noqa: E402


def test_chaque_recette_est_portee_par_reykjavik_et_porte_son_trophee():
	for slug, p in gen.PIECES.items():
		r = gen.recette_doc(slug)
		assert marche.portees_recette(r) == (gen.CITE,), slug
		assert marche.cles_trophee(r) == {p["trophee"]}, slug
		assert r["objet_final"] == slug and r["lieu_categorie"] == gen.MANUFACTURE


def test_ids_neufs_distincts_de_ceux_de_gen_trophees():
	ids = [gen.recette_doc(s)["_id"] for s in gen.PIECES]
	assert len(ids) == len(set(ids))
	assert not set(gen.PIECES) & set(gen_trophees.PIECES)
	assert not set(ids) & {gen_trophees.recette_doc(s)["_id"] for s in gen_trophees.PIECES}


def test_la_table_de_gen_trophees_est_rendue_apres_usage():
	avant = gen_trophees.PIECES
	gen.recette_doc(next(iter(gen.PIECES)))
	assert gen_trophees.PIECES is avant


def test_seule_la_manufacture_du_cuir_recoit_des_pieces():
	assert {p["categorie"] for p in gen.PIECES.values()} == {gen.MANUFACTURE}
	assert gen.MANUFACTURE in {c for c, _l in gen.MAISONS}
