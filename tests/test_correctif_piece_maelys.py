# tests/test_correctif_piece_maelys.py
# Amorces de « La pièce derrière le mur » (dev/gen_correctif_piece_maelys.py) : fermées une fois la pièce rendue.
# Dump le PLUS RÉCENT (glob, CLAUDE.md §20) ; vrai avant comme après l'import du lot (§14 bis) : on lit `generer`.
import copy
import glob
import importlib.util
import json
import os

import pytest

from utils import lint_dialogues, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_correctif_piece_maelys.py")
	spec = importlib.util.spec_from_file_location("gen_correctif_piece_maelys", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = {d["_id"]: d for d in G.generer(BASE)}


def _visibles(pid, actives=(), reussies=()):
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": {},
				"enigmes_resolues": set(), "passages": {}, "intro_raison": None}
	return {c["id"] for c in pnj._choix_visibles(DOCS[pid], "accueil", contexte)}


def _sans_condition(doc, cid):
	d = copy.deepcopy(doc)
	d.pop("_rev", None)
	for c in d["dialogue"]["noeuds"]["accueil"]["choix"]:
		if c.get("id") == cid:
			c.pop("condition", None)
	return d


def test_seule_la_condition_du_choix_change():
	for pid, _nid, cid in G.CIBLES:
		assert _sans_condition(DOCS[pid], cid) == _sans_condition(BASE[pid], cid)


@pytest.mark.parametrize("pid,cid", [(p, c) for p, _n, c in G.CIBLES])
def test_l_amorce_ne_s_ouvre_qu_entre_jumieges_et_la_piece(pid, cid):
	assert cid not in _visibles(pid)                                                   # avant Jumièges
	assert cid in _visibles(pid, reussies=[G.Q_JUMIEGES])                              # Jumièges rendue
	assert cid not in _visibles(pid, actives=[G.Q_PIECE], reussies=[G.Q_JUMIEGES])     # pièce en cours
	assert cid not in _visibles(pid, reussies=[G.Q_JUMIEGES, G.Q_PIECE])               # pièce rendue


def test_maelys_n_offre_plus_qu_une_replique_une_fois_la_piece_rendue():
	v = _visibles("pnj:maelys", reussies=[G.Q_JUMIEGES, G.Q_PIECE])
	assert "piece_porte" in v and "piece_villard" not in v


def test_regeneration_idempotente_et_lint_propre():
	assert {d["_id"]: d for d in G.generer({**BASE, **DOCS})} == DOCS
	res = lint_dialogues.analyser(list(DOCS.values()))
	assert [t for t in res["trouvailles"] if t["niveau"] == "erreur"] == []
