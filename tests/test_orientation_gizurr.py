# tests/test_orientation_gizurr.py — qui envoie chez Gizurr, le donneur du cachet aux clés (dev/gen_orientation_gizurr.py).
# Docs rebâtis sur le dump le plus récent (glob) — vrais avant comme après l'import (CLAUDE.md §14 bis).

import copy
import glob
import json
import os
import sys

import pytest

from utils import acces, lint_dialogues, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
import gen_orientation_gizurr as G  # noqa: E402

_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")
if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = {d["_id"]: d for d in G.generer(BASE)}

ENTREES = [(i, noeud) for i, (_, entrees) in G.VOIX.items() for noeud, _ in entrees]


def _vus(doc, noeud, reussies=(), passages=None, sac=()):
	return {c["id"] for c in pnj._choix_visibles(doc, noeud, {
		"flags": {}, "passages": passages or {}, "quetes_reussies": set(reussies), "quetes_actives": set(),
		"clause_fn": lambda c: acces.clauses_remplies({"inventaire": list(sac)}, [c], lambda _i: None)})}


@pytest.mark.parametrize("i,noeud", ENTREES)
def test_l_orientation_vit_de_la_descente_a_l_audience(i, noeud):
	doc = LOT[i]
	assert G.NOEUD not in _vus(doc, noeud)
	assert G.NOEUD in _vus(doc, noeud, {G.DESCENTE})
	assert G.NOEUD not in _vus(doc, noeud, {G.DESCENTE}, {G.AUDIENCE: 1})
	assert G.NOEUD not in _vus(doc, noeud, {G.DESCENTE}, sac=[{"item": G.CACHET}])
	for q in ("quete:les_jeux_du_colisee", "quete:la_voix_de_marozia"):      # l'escalier s'ouvre alors sans cachet
		assert G.NOEUD not in _vus(doc, noeud, {G.DESCENTE, q})


def test_chacun_nomme_gizurr_et_gizurr_attend_au_meme_moment():
	assert all("Gizurr" in d["dialogue"]["noeuds"][G.NOEUD]["texte"] for d in LOT.values())
	choix = next(c for c in BASE[G.GIZURR]["dialogue"]["noeuds"]["accueil"]["choix"] if c.get("next") == "convocation")
	assert choix["condition"]["quete_reussie"]["id"] == G.DESCENTE
	assert BASE[G.GIZURR]["services"]["don"]["item"] == G.CACHET


def test_aucune_scene_coupee():
	monde = {**BASE, **LOT}
	fautes = lint_dialogues.scenes_coupees([d for d in monde.values() if d.get("type") in ("lieu", "pnj")])
	assert not [f for f in fautes if any(i in str(f) for i in LOT)]


def test_rien_d_autre_ne_change_et_le_lot_se_rejoue():
	def prive(doc):
		return G.nettoyer({k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"})
	assert all(prive(d) == prive(BASE[i]) for i, d in LOT.items())
	assert G.generer({**BASE, **LOT}) == list(LOT.values())
