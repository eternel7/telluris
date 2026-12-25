# tests/test_gen_salles_du_colisee.py
# Les salles du Colisée (dev/gen_salles_du_colisee.py) sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20) : chacune
# reliée au Colisée dans les deux sens, boutons à l'endroit, images présentes, celle des machines tirée au sort.

import glob
import json
import os
import sys

import pytest

from tests.libelles_liens import libelles_inverses
from utils import images_lieu

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	sys.path.insert(0, os.path.join(RACINE, "dev"))
	import gen_salles_du_colisee as G
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE)
	MONDE = dict(BASE, **{d["_id"]: d for d in LOT})


def _existe(nom):
	return os.path.isfile(os.path.join(G.TOWNS, nom))


def test_chaque_salle_est_reliee_au_colisee():
	liens = [d for d in LOT if d["type"] == "connection"]
	assert {n["lieu"] for c in liens for n in c["nodes"]} == {G.COLISEE} | {f"lieu:colisee_{c}" for c in G.SALLES}
	assert all(n["label"] for c in liens for n in c["nodes"])
	assert libelles_inverses(liens, MONDE) == []
	assert G.COLISEE not in {d["_id"] for d in LOT}      # le Colisée appartient au Repas du sable


def test_images_presentes_et_machines_tirees_au_sort():
	for cle in G.SALLES:
		d = MONDE[f"lieu:colisee_{cle}"]
		assert _existe(d["image"]) and d["texte"], cle
	machines = MONDE["lieu:colisee_machines"]
	assert images_lieu.variantes(machines, _existe) == machines["images"] == G.SALLES["machines"][3]


def test_rejouer_apres_import_ne_sort_rien():
	assert G.delta(G.generer(MONDE), MONDE) == []
