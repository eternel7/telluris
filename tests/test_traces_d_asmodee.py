# tests/test_traces_d_asmodee.py
# Les trois traces d'Asmodée (dev/gen_traces_d_asmodee.py) : visibles, reliées au reste de l'arbre, jamais un aveu.
# Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md § 20), vrais avant comme après l'import (§ 14 bis).

import glob
import json
import os
import re
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
import gen_traces_d_asmodee as T  # noqa: E402
from utils import lint_dialogues, pnj  # noqa: E402

_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = {d["_id"]: d for d in T.generer(BASE)}

CONTEXTE = {"quetes_actives": set(), "quetes_reussies": set(), "flags": {}, "enigmes_resolues": set(), "passages": {},
			"intro_raison": None}


def _prive(doc, pid):
	"""Le doc sans ce que le lot (traces, et écho du Colisée de Raphaël) ajoute."""
	d = json.loads(json.dumps(T.G.sans_rev(doc)))
	noeuds = d["dialogue"]["noeuds"]
	retraits = [T.TRACES[pid]]
	if pid in T.E.ECHOS:
		parent, choix, neufs = T.E.ECHOS[pid]
		retraits += [((parent,), c, neufs) for c in choix]
	for parents, cid, neufs in retraits:
		for parent in parents:
			noeuds[parent]["choix"] = [c for c in noeuds[parent]["choix"] if c["id"] != cid]
		for n in neufs:
			noeuds.pop(n, None)
	return d


def test_les_traces_n_ajoutent_que_leurs_repliques_et_se_rejouent():
	assert set(DOCS) == set(T.TRACES)
	assert {d["_id"]: d for d in T.generer({**BASE, **DOCS})} == DOCS
	for pid, doc in DOCS.items():
		assert _prive(doc, pid) == _prive(BASE[pid], pid), pid


def test_les_dialogues_sont_sains():
	bilan = lint_dialogues.analyser(list(DOCS.values()))
	assert (bilan["erreurs"], bilan["avertissements"]) == (0, 0), bilan["trouvailles"]


@pytest.mark.parametrize("pid", sorted(T.TRACES))
def test_la_question_se_pose_sans_condition_avant_la_sortie(pid):
	parents, cid, _n = T.TRACES[pid]
	for parent in parents:
		ids = [c["id"] for c in pnj._choix_visibles(DOCS[pid], parent, CONTEXTE)]
		assert cid in ids and ids.index(cid) < len(ids) - 1, (pid, parent)


def test_la_relance_des_roses_ne_vient_qu_apres_les_jardins():
	noeuds = DOCS[T.ASMODEE]["dialogue"]["noeuds"]
	assert [n for n, v in noeuds.items() if any(c.get("next") == "roses" for c in v["choix"])] == ["jardins"]


def test_aucune_trace_n_avoue_ni_ne_nomme_le_demon():
	"""Vérité pour l'Auteur seul : ni nom, ni pacte, ni sang, ni malédiction dans les répliques ajoutées."""
	for pid, (_p, _c, neufs) in T.TRACES.items():
		for n in neufs:
			texte = DOCS[pid]["dialogue"]["noeuds"][n]["texte"]
			assert not re.search(r"asmod|démon|pacte|\bsang\b|maudi|malédiction|enfer|corromp", texte, re.I), (pid, n)
