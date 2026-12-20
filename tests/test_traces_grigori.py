# tests/test_traces_grigori.py
# Traces des Grigori, rangs D à B (dev/gen_traces_grigori.py) : ajouts seuls aux PNJ du dump le PLUS RÉCENT
# (glob, CLAUDE.md §20). Vrai avant comme après l'import du lot (§14 bis) : on lit `generer`, jamais le delta.
import copy
import glob
import importlib.util
import json
import os

import pytest

from utils import lint_dialogues, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_traces_grigori.py")
	spec = importlib.util.spec_from_file_location("gen_traces_grigori", chemin)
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


def _visibles(pid, noeud, reussies=()):
	contexte = {"quetes_actives": set(), "quetes_reussies": set(reussies), "flags": {}, "enigmes_resolues": set(),
				"passages": {}, "intro_raison": None}
	return {c["id"] for c in pnj._choix_visibles(DOCS[pid], noeud, contexte)}


def _sans(doc, cle):
	d = copy.deepcopy(doc)
	d.pop("_rev", None)
	d.pop(cle, None)
	return d


def test_seul_le_dialogue_change():
	for pid, doc in DOCS.items():
		assert _sans(doc, "dialogue") == _sans(BASE[pid], "dialogue")


def test_rien_n_est_retire_du_dialogue_d_origine():
	ajoutes = {(pid, c["id"]) for pid, _ou, c, _n in G.TRACES}
	for pid, doc in DOCS.items():
		avant, apres = BASE[pid]["dialogue"]["noeuds"], doc["dialogue"]["noeuds"]
		for nid, n in avant.items():
			if nid in {ou for p, ou, _c, _n in G.TRACES if p == pid}:
				assert [c for c in apres[nid]["choix"] if (pid, c["id"]) not in ajoutes] == \
					[c for c in n["choix"] if (pid, c["id"]) not in ajoutes]
				assert apres[nid]["texte"] == n["texte"]
			else:
				noeuds_ajoutes = {k for p, _o, _c, ns in G.TRACES if p == pid for k in ns}
				assert nid in noeuds_ajoutes or apres[nid] == n


def test_chaque_trace_se_pose_avant_le_conge_et_ramene_d_ou_l_on_vient():
	for pid, ou, le_choix, noeuds in G.TRACES:
		ids = [c["id"] for c in DOCS[pid]["dialogue"]["noeuds"][ou]["choix"]]
		assert le_choix["id"] in ids
		conges = [i for i, x in enumerate(ids) if x in G.CONGES]
		assert not conges or ids.index(le_choix["id"]) < conges[0]
		for n in noeuds.values():
			assert all(c["next"] in noeuds or c["next"] == ou for c in n["choix"])


def test_les_traces_s_ouvrent_au_bon_rang_de_l_histoire():
	assert "grigori" in _visibles(G.PHILIBERT, "accueil")                   # D : sans condition
	assert "grigori_jumieges" not in _visibles(G.AELIS, "accueil")
	assert "grigori_jumieges" in _visibles(G.AELIS, "accueil", [G.Q_JUMIEGES])
	assert "grigori_plaque" not in _visibles(G.VILLARD, "etabli", [G.Q_JUMIEGES])
	assert "grigori_plaque" in _visibles(G.VILLARD, "etabli", [G.Q_PIECE])
	for pid, cid in ((G.AELIS, "grigori_deux"), (G.MAELYS, "grigori_copies")):
		assert cid not in _visibles(pid, "accueil", [G.Q_JUMIEGES, G.Q_PIECE])
		assert cid in _visibles(pid, "accueil", [G.Q_VESTIGES])


def test_aucune_trace_ne_donne_xp_objet_ni_service():
	for _pid, _ou, le_choix, noeuds in G.TRACES:
		assert "action" not in le_choix
		assert all("action" not in c for n in noeuds.values() for c in n["choix"])


def test_regeneration_idempotente():
	rejoue = {d["_id"]: d for d in G.generer({**BASE, **DOCS})}
	assert rejoue == DOCS


def test_aucune_faute_de_dialogue():
	"""Les fautes d'avant le lot (dump) ne sont pas les nôtres : aucune NOUVELLE faute."""
	for pid, doc in DOCS.items():
		avant = lint_dialogues.analyser_doc(_sans(BASE[pid], "_rev"))
		assert [f for f in lint_dialogues.analyser_doc(doc) if f not in avant] == [], pid
