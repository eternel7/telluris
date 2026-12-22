# tests/test_gen_combat_sur_place.py
# Les zones de l'Enfer à rencontres sont leur propre battle map (dev/gen_combat_sur_place.py). Dump le plus récent,
# vrai avant comme après l'import (CLAUDE.md § 14 bis).

import glob
import importlib.util
import json
import os

import pytest

from db.config import suivre_modele
from utils import combat

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("gen_combat_sur_place", os.path.join(RACINE, "dev", "gen_combat_sur_place.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)

_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")
BASE = {}
if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
LOT = {d["_id"]: d for d in G.generer(BASE)}


def test_le_tag_est_celui_du_moteur():
	assert G.TAG == combat.TAG_COMBAT_SUR_PLACE


def test_les_chambres_du_vent_et_leurs_soeurs_sont_leur_seule_carte():
	assert "lieu:chambres_du_vent" in LOT
	for d in LOT.values():
		lieu = suivre_modele(dict(d), BASE.get)
		assert combat.select_battle_map(["chemin", "foret"], lieu) is lieu, d["_id"]      # aucune lecture en base


def test_seul_le_tag_change_et_rejouer_ne_change_rien():
	for i, d in LOT.items():
		avant = {k: v for k, v in BASE[i].items() if k not in ("_rev", "tags")}
		assert {k: v for k, v in d.items() if k != "tags"} == avant, i
		assert set(d["tags"]) - {G.TAG} == set(BASE[i]["tags"]) - {G.TAG}, i
	assert {d["_id"]: d for d in G.generer({**BASE, **LOT})} == LOT
