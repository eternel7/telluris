# tests/test_riposte_buff_lanceur.py
#
# Deux mécaniques du duelliste (décisions de l'Auteur, 14/12/2026) :
#   · RIPOSTE (passive `riposte`, combat._riposter) : un coup de MÊLÉE de monstre RATÉ ouvre
#     une contre-attaque à l'arme, jet de toucher NORMAL (aucune touche automatique), une fois
#     par round, sur un attaquant à l'allonge et pas dans le dos ;
#   · BUFF DU LANCEUR (`buffs_lanceur`, combat._buff_du_lanceur) : une capacité qui vise un
#     ennemi pose aussi un buff sur son lanceur (Défi d'honneur : provocation + Ag/Cha).
#
# Le hasard passe par `random.randint` du module combat, remplacé par une constante (50) :
# monstre à `cc` 0 ⇒ seuil plancher, il rate ; joueur à `cc` 200 ⇒ il touche (à 0, il rate).

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _fixtures_magie import combat, joueur, monstre, sort  # noqa: E402
from utils import combat as combat_mod  # noqa: E402
from utils.combat import _do_attack_on, resolve_action  # noqa: E402
from utils.competences import normaliser_competence  # noqa: E402


@pytest.fixture(autouse=True)
def des_fixes(monkeypatch):
	monkeypatch.setattr(combat_mod.random, "randint", lambda a, b: 50)


def _duel(riposte=1, cc_joueur=200, mx=5, my=4):
	"""Duelliste en (5, 5), tourné au Nord ; loup au contact devant lui (par défaut)."""
	j = joueur(0, x=5, y=5, nom="Bretteur", riposte=riposte, cc=cc_joueur)
	m = monstre(0, x=mx, y=my, cc=0)
	return combat([j], [m]), j, m


def _ripostes(doc):
	return [l for l in doc["log"] if "riposte" in l.get("texte", "")]


def test_un_coup_de_melee_rate_ouvre_une_riposte_qui_touche():
	doc, j, m = _duel()
	avant = m["currentPV"]
	_do_attack_on(doc, m, j)
	assert len(_ripostes(doc)) == 1
	assert m["currentPV"] < avant
	assert j.get("riposte_tour") == doc["tour"]


def test_la_riposte_fait_un_jet_normal_et_peut_rater():
	doc, j, m = _duel(cc_joueur=0)
	avant = m["currentPV"]
	_do_attack_on(doc, m, j)
	assert len(_ripostes(doc)) == 1
	assert m["currentPV"] == avant
	assert any("rate son attaque sur" in l.get("texte", "") for l in doc["log"])


def test_une_seule_riposte_par_round():
	doc, j, m = _duel()
	_do_attack_on(doc, m, j)
	_do_attack_on(doc, m, j)
	assert len(_ripostes(doc)) == 1
	doc["tour"] += 1
	_do_attack_on(doc, m, j)
	assert len(_ripostes(doc)) == 2


def test_sans_la_passive_aucune_riposte():
	doc, j, m = _duel(riposte=0)
	avant = m["currentPV"]
	_do_attack_on(doc, m, j)
	assert _ripostes(doc) == [] and m["currentPV"] == avant


def test_pas_de_riposte_a_un_tir():
	doc, j, m = _duel(mx=5, my=1)
	_do_attack_on(doc, m, j, {"mode": "tir", "toucher": "cc", "degats": "degats_cc", "portee": 6})
	assert _ripostes(doc) == []


def test_pas_de_riposte_dans_le_dos_ni_hors_allonge():
	doc, j, m = _duel(mx=5, my=6)          # derrière lui
	_do_attack_on(doc, m, j)
	assert _ripostes(doc) == []
	doc, j, m = _duel(mx=5, my=2)          # à trois cases : hors de son allonge
	_do_attack_on(doc, m, j, {"mode": "cac", "toucher": "cc", "degats": "degats_cc", "portee": 3})
	assert _ripostes(doc) == []


def test_la_riposte_ne_coute_aucune_action():
	doc, j, m = _duel()
	actions = j.get("actions_restantes")
	_do_attack_on(doc, m, j)
	assert j.get("actions_restantes") == actions


def test_riposte_normalisee_sur_une_passive():
	comp = normaliser_competence({"_id": "competence:x", "type": "competence", "vocation": "duelliste", "mode": "passive", "nom": "X",
								  "effets": {"esquive": 3, "riposte": 1}})
	assert comp["effets"]["riposte"] == 1
	assert comp["effets"]["esquive"] == 3


# ── Buff du lanceur ──────────────────────────────────────────────────────────────

DEFI = {"_id": "competence:defi_test", "type": "competence", "nom": "Défi", "icon": "🧤",
		"vocation": "duelliste", "niveau": 2, "mode": "active", "cout_pm": 12,
		"cible": "ennemi", "jet": "cc", "portee": 3,
		"effets": {"provocation": 1, "buffs_lanceur": {"Ag": "4+{Cha/10}", "Cha": 4}, "duree": 4}}


def test_buffs_lanceur_normalises_et_formule_resolue():
	from utils.sorts import resoudre_effets
	eff = normaliser_competence(DEFI)["effets"]
	assert eff["buffs_lanceur"] == {"Cha": 4}
	assert eff["formules"]["buffs_lanceur"] == {"Ag": "4+{Cha/10}"}
	assert resoudre_effets(eff, {"Cha": 30})["buffs_lanceur"] == {"Ag": 7, "Cha": 4}


def test_le_defi_provoque_la_cible_et_buffe_le_lanceur():
	doc, j, m = _duel(riposte=0)
	res = resolve_action(doc, "competence", cible_id=m["id"], competence=normaliser_competence(DEFI))
	assert "error" not in res, res
	entree_soi = next(e for e in j["effets_actifs"] if str(e.get("source_id", "")).endswith(":lanceur"))
	assert entree_soi["buffs"]["Cha"] == 4 and entree_soi["buffs"]["Ag"] >= 4
	assert entree_soi["restants"] == 4
	assert any(e.get("provocation") for e in m["effets_actifs"])
	# le lanceur ne se provoque pas lui-même, la cible n'est pas buffée
	assert not any(e.get("provocation") for e in j["effets_actifs"])
	assert not any((e.get("buffs") or {}).get("Cha", 0) > 0 for e in m["effets_actifs"])


def test_un_sort_sans_buffs_lanceur_ne_pose_rien_sur_soi():
	doc, j, m = _duel(riposte=0, my=3)     # à deux cases : pas engagé
	res = resolve_action(doc, "sort", cible_id=m["id"],
						 sort=sort(cout_pm=1, cible="ennemi", portee=3, effets={"degats": "1D4"}))
	assert "error" not in res, res
	assert not any(str(e.get("source_id", "")).endswith(":lanceur") for e in j.get("effets_actifs") or [])


def test_la_passive_apprise_pose_la_riposte_arme_de_melee_en_main():
	"""Agrégat des passives : `riposte` posée seulement avec l'arme exigée (`arme` cac)."""
	from utils import competences as competences_util
	oeil = {"_id": "competence:oeil", "type": "competence", "vocation": "duelliste", "nom": "Œil",
			"niveau": 2, "mode": "passive", "arme": {"mode": "cac"},
			"effets": {"esquive": 3, "riposte": 1}}
	docs = {oeil["_id"]: oeil}
	sans_arme = {"competences_connues": [oeil["_id"]]}
	assert "riposte" not in competences_util.bonus_passifs(sans_arme, docs.get)
	oeil_libre = dict(oeil, arme=None)
	assert competences_util.bonus_passifs(sans_arme, {oeil["_id"]: oeil_libre}.get)["riposte"] == 1
