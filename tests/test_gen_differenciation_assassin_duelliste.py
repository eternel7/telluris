# tests/test_gen_differenciation_assassin_duelliste.py
#
# dev/gen_differenciation_assassin_duelliste.py lancé contre le dump le plus récent : la sortie
# (le DELTA) prime, le dump en repli (`VueGeneree`) — les assertions tiennent avant comme après
# l'import du fichier.

import json
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_differenciation_assassin_duelliste as gen  # noqa: E402
from vue_generee import VueGeneree  # noqa: E402
from utils.competences import normaliser_competence  # noqa: E402


@pytest.fixture(scope="module")
def vue():
	sortie, erreurs, contexte = gen.construire()
	assert erreurs == []
	ref = contexte[2]
	dump = json.load(open(os.path.join(RACINE, "jsons", ref["dump"]), encoding="utf-8"))["docs"]
	base = {d["_id"]: d for d in dump if isinstance(d, dict) and d.get("_id")}
	return VueGeneree(base, sortie)


def _doc(vue, slug):
	return vue["competence:" + slug]


def test_le_delta_ne_touche_que_l_assassin_et_le_duelliste(vue):
	assert {d["vocation"] for d in vue.values()} <= set(gen.VOCATIONS)


def test_chaque_doc_se_normalise(vue):
	for d in vue.values():
		assert normaliser_competence(d) is not None, d["_id"]


def test_defi_d_honneur_provoque_et_buffe_le_lanceur(vue):
	d = _doc(vue, "defi_d_honneur")
	assert d["cible"] == "ennemi" and d["effets"]["provocation"] == 1
	assert set(d["effets"]["buffs_lanceur"]) == {"Ag", "Cha"}
	assert "buffs" not in d["effets"]


def test_humiliation_provoque_aussi(vue):
	d = _doc(vue, "feinte_double")
	assert d["effets"]["provocation"] == 1 and "Vol" in d["effets"]["buffs"]


def test_le_sang_reste_a_l_assassin(vue):
	for slug in ("estafilade", "saignees_multiples", "saignee_d_artere"):
		eff = _doc(vue, slug)["effets"]
		assert "regen_pv" not in eff and set(eff["buffs"]) == {"Ag", "F"}, slug


def test_riposte_sur_l_oeil_de_l_escrimeur_arme_en_main(vue):
	d = _doc(vue, "il_de_l_escrimeur")
	assert d["mode"] == "passive" and d["effets"]["riposte"] == 1
	assert d["arme"] == {"mode": "cac"}


def test_l_assassin_se_cache_au_lieu_d_esquiver(vue):
	for slug in ("silhouette_effacee", "insaisissable"):
		eff = _doc(vue, slug)["effets"]
		assert eff.get("furtivite", 0) > 0 and "esquive" not in eff, slug


def test_burst_contre_usure(vue):
	"""Même niveau : l'assassin lit l'Int en plus et coûte plus cher que le duelliste."""
	paires = [("coup_de_dague", "coup_droit"), ("assassinat", "botte_secrete"),
			  ("coup_du_cobra", "pointe_au_cur"), ("mort_certaine", "coup_parfait")]
	for a, b in paires:
		da, db = _doc(vue, a), _doc(vue, b)
		assert da["niveau"] == db["niveau"]
		assert "{Int/" in da["effets"]["degats"] and "{Cha/" in db["effets"]["degats"]
		assert da["cout_pm"] > db["cout_pm"], (a, b)


def test_l_executeur_n_est_plus_un_clone(vue):
	ex, exe = _doc(vue, "coup_de_l_executeur"), _doc(vue, "execution")
	assert ex["effets"] != exe["effets"]
	assert set(ex["effets"]["buffs"]) == {"Ag", "F", "Vol"}
