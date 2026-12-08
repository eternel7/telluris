# tests/test_influence_lutecia.py
# Personnalités d'influence de Lutècia (dev/gen_influence_lutecia.py) : aucune faute, linter propre, aucune
# scène coupée, chaque intermédiaire ouvre l'antichambre de SA personnalité depuis l'accueil, régénération
# idempotente (rien à ressortir une fois importé). Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20).

import glob
import importlib.util
import json
import os

import pytest

from utils import influence, lint_dialogues, pnj
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_influence_lutecia.py")
	spec = importlib.util.spec_from_file_location("gen_influence_lutecia", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, G.generer(BASE))

PIDS = [p[0] for p in G.PERSONNALITES]


def test_chaque_personnalite_est_jouable():
	for pid in PIDS:
		assert influence.fautes_personnalite(DOCS[pid]) == [], pid
	assert G.verifier(dict(BASE, **dict(DOCS)), [DOCS[p] for p in PIDS]) == []


def test_aucune_erreur_de_linter_ni_scene_coupee():
	interms = {DOCS[p]["intermediaire"] for p in PIDS}
	for i in interms:
		assert not [t for t in lint_dialogues.analyser_doc(DOCS[i]) if t["niveau"] == "erreur"], i
	monde = dict(BASE, **dict(DOCS))
	assert lint_dialogues.fautes_scenes_coupees(monde, ids=interms) == []


def test_l_intermediaire_ouvre_l_antichambre_de_sa_personnalite_des_l_accueil():
	contexte = {"quetes_actives": set(), "quetes_reussies": set(), "enigmes_resolues": set(),
				"passages": {}, "flags": {}, "rangs_guilde": {}}
	for pid in PIDS:
		doc = DOCS[DOCS[pid]["intermediaire"]]
		depart = doc["dialogue"]["noeud_depart"]
		visibles = {c["id"] for c in pnj._choix_visibles(doc, depart, contexte)}
		assert "antichambre" in visibles, pid
		choix = next(c for c in doc["dialogue"]["noeuds"][depart]["choix"] if c.get("id") == "antichambre")
		assert choix["influence"] == pid
		# Le départ reste le dernier choix de l'accueil.
		assert doc["dialogue"]["noeuds"][depart]["choix"][-1]["id"] != "antichambre"


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in dict(DOCS).items()})
	assert G.generer(relu) == []
