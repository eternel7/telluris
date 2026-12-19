# tests/test_gen_armes_legeres_deux_mains.py
# Générateur des trois armes légères à deux mains (Miao dao, Jō, Sanjiegun).
# Passe avant comme après l'import du lot (CLAUDE.md §14 bis) : on affirme le lot COMPLET et l'état final
# (dump + delta), jamais la taille du delta.

import glob
import importlib.util
import json
import os

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not DUMPS, reason="aucun dump")


def _module():
	chemin = os.path.join(RACINE, "dev", "gen_armes_legeres_deux_mains.py")
	spec = importlib.util.spec_from_file_location("gen_armes_legeres_deux_mains", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


GEN = _module() if DUMPS else None
PAR_ID = GEN.charger(DUMPS[-1]) if DUMPS else {}
LOT = GEN.generer(PAR_ID) if DUMPS else []


def test_trois_armes_legeres_a_deux_mains():
	armes = [d for d in LOT if d["type"] == "item"]
	assert {a["_id"] for a in armes} == {f"item:{a['_id'].split(':')[1]}" for a in GEN.ARMES}
	for a in armes:
		assert a["deux_mains"] is True and a["categorie"] == "arme"
		assert "legere" in a["tags"] and "cac" in a["tags"]
		assert set(a["slots"]) == {"main_droite", "main_gauche"}


def test_chaque_arme_a_sa_recette_portee():
	produits = {r["objet_final"]: r for r in LOT if r["type"] == "recette"}
	for a in (d for d in LOT if d["type"] == "item"):
		r = produits[a["_id"].split(":", 1)[1]]
		assert r["lieu_categorie"] == "armurerie" and r["lieu_portee"]
		assert all(lieu in PAR_ID for lieu in r["lieu_portee"])


def test_aucune_collision_d_id():
	for d in LOT:
		ancien = PAR_ID.get(d["_id"])
		assert ancien is None or ancien.get("type") == d["type"]


def test_regeneration_idempotente():
	apres = dict(PAR_ID)
	for d in GEN.delta(LOT, PAR_ID):
		apres[d["_id"]] = json.loads(json.dumps(d))
	assert GEN.delta(GEN.generer(apres), apres) == []
