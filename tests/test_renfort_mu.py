# tests/test_renfort_mu.py
# Renfort des monstres de Mu (dev/gen_renfort_mu.py) : trois espèces relevées aux valeurs de la table, la
# murène de bassin garde les caractéristiques d'AVANT, la cité et les offres d'influence d'entrée la visent,
# seules les offres de murène changent chez leurs personnalités, aucune collision d'_id, régénération
# idempotente. Docs rebâtis sur le dump le PLUS RÉCENT (glob, §20).

import glob
import importlib.util
import json
import os

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_renfort_mu")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	SORTIE, ERREURS = G.construire(BASE)
	MONDE = dict(BASE, **{d["_id"]: d for d in SORTIE})


def test_aucune_erreur():
	assert ERREURS == []


def test_les_especes_de_mu_portent_les_valeurs_de_la_table():
	for eid, r in G.RENFORT.items():
		doc = MONDE[eid]
		assert doc["armure_naturelle"] == r["armure_naturelle"]
		for k, (a, b) in r["attr"].items():
			assert doc["base_attributes"][k] == {"min": a, "max": b}, (eid, k)


def test_la_murene_de_bassin_garde_les_caracteristiques_d_avant():
	doc = MONDE[G.MURENE_BASSIN]
	assert doc["type"] == "espece"
	assert doc["base_attributes"] == G._attrs(G._ATTR_BASSIN)
	assert MONDE[G.I_MURENE_BASSIN]["source_espece"] == G.MURENE_BASSIN


def test_la_cite_ne_fait_plus_surgir_la_murene_geante():
	especes = [r.get("espece") for r in MONDE[G.MU].get("rencontres") or []]
	assert G.MURENE_BASSIN in especes and G.MURENE not in especes


def test_les_offres_d_entree_visent_la_murene_de_bassin():
	for cle, pid in G.OFFRES.items():
		tpl = next(t for t in MONDE[pid]["influence"]["offres"] if t["cle"] == cle)
		assert tpl["objectif"]["cible"] in (G.MURENE_BASSIN, G.I_MURENE_BASSIN), cle


def test_seules_les_offres_de_murene_changent_chez_leurs_personnalites():
	for pid in set(G.OFFRES.values()):
		avant, apres = BASE[pid], MONDE[pid]
		assert {k: v for k, v in avant.items() if k not in ("_rev", "influence")} == \
			{k: v for k, v in apres.items() if k not in ("_rev", "influence")}
		for a, b in zip(avant["influence"]["offres"], apres["influence"]["offres"]):
			assert a == b or a["cle"] in G.OFFRES
		assert {k: v for k, v in avant["influence"].items() if k != "offres"} == \
			{k: v for k, v in apres["influence"].items() if k != "offres"}


def test_regeneration_idempotente():
	relu = dict(BASE, **{d["_id"]: dict(d, _rev="1-x") for d in SORTIE})
	assert G.construire(relu) == ([], [])
