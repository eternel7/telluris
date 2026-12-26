# tests/test_atteignable.py
# Aucune quête ne donne rendez-vous là où l'on ne peut pas aller à pied (secours de Nidaros posé au
# milieu du fjord, Auteur 26/12/2026) : utils/atteignable.py et ses appelants.

import random

import pytest

from dev import gen_rendez_vous_a_pied as reparation
from utils import atteignable, chasse, escorte, secours

# Fjord au nord (5 = eau), rive au sud, îlot de terre (2,1) entouré d'eau.
CARTE = [
	"55555555",
	"55155555",
	"55555555",
	"55555111",
	"11111111",
	"11111111",
]
FJORD = {"zone": "zone:fjord", "x": 2, "y": 1.5, "w": 16, "h": 5, "forme": "rectangle", "rot": 0}
LARGE = {"zone": "zone:large", "x": 2, "y": 1, "w": 4, "h": 2, "forme": "rectangle", "rot": 0}


def _lieu(*placements, **champs):
	return {"_id": "lieu:port", "type": "lieu", "dimensions": {"x": 8, "y": 6},
			"cells": [[int(c) for c in ligne] for ligne in CARTE], "nav": {},
			"zone_influences": list(placements), **champs}


def _lien(pos, autre="lieu:pays"):
	return {"nodes": [{"lieu": "lieu:port", "pos": pos}, {"lieu": autre, "pos": [0, 0]}]}


def _par_la_rive(_lieu_id):
	return [_lien([0, 5])]


def test_ni_l_eau_ni_l_ilot_ne_se_rejoignent():
	cases = atteignable.du_lieu(_lieu(), _par_la_rive)
	assert (7, 3) in cases and (0, 4) in cases
	assert (2, 1) not in cases
	assert all(CARTE[y][x] == "1" for x, y in cases)


def test_un_mur_nav_arrete_la_marche():
	# Case (0,5) : toutes ses directions interdites (255) — on n'en sort pas.
	assert atteignable.du_lieu(_lieu(nav={"0,5": 255}), _par_la_rive) == {(0, 5)}


def test_une_connexion_interne_relie_l_ilot():
	interne = {"nodes": [{"lieu": "lieu:port", "pos": [4, 4]}, {"lieu": "lieu:port", "pos": [2, 1]}]}
	assert (2, 1) in atteignable.du_lieu(_lieu(), lambda _l: [interne, _lien([0, 5])])


def test_sans_entree_connue_la_plus_grande_region():
	def _panne(_l):
		raise RuntimeError("base muette")
	for lire in (lambda _l: [], _panne):
		cases = atteignable.du_lieu(_lieu(), lire)
		assert (0, 4) in cases and (2, 1) not in cases


def test_rendez_vous_dans_la_zone_et_sur_la_terre_ferme():
	for graine in range(20):
		random.seed(graine)
		pos = escorte.position_de_rencontre(_lieu(FJORD, LARGE), ["zone:fjord", "zone:large"], _par_la_rive)
		assert CARTE[pos["y"]][pos["x"]] == "1" and pos != {"x": 2, "y": 1}
		assert pos["y"] <= 4   # dans la forme du fjord


def test_escorte_ecrite_au_large_gagne_la_rive():
	pos = escorte.position_de_rencontre(_lieu(LARGE), ["zone:large"], _par_la_rive)
	assert (pos["x"], pos["y"]) in atteignable.du_lieu(_lieu(), _par_la_rive)


def test_pas_de_chasse_dans_une_zone_injoignable():
	bete = {"_id": "espece:kraken"}
	au_large = _lieu(LARGE, rencontres=[{"espece": "espece:kraken", "zones": ["zone:large"]}])
	assert chasse.position_de_chasse(au_large, bete, _par_la_rive) is None
	au_fjord = _lieu(FJORD, rencontres=[{"espece": "espece:kraken", "zones": ["zone:fjord"]}])
	pos = chasse.position_de_chasse(au_fjord, bete, _par_la_rive)
	assert CARTE[pos["y"]][pos["x"]] == "1"


def test_le_tableau_ne_demande_plus_une_cible_du_large():
	lieu = _lieu(LARGE, FJORD, rencontres=[{"espece": "espece:kraken", "zones": ["zone:large"]},
										   {"espece": "espece:phoque", "zones": ["zone:fjord"]}])
	reste = chasse.lieu_a_pied(lieu, _par_la_rive)
	assert [r["espece"] for r in reste["rencontres"]] == ["espece:phoque"]
	assert len(lieu["rencontres"]) == 2   # le doc d'origine n'est pas touché
	sans_zone = _lieu(ressources=[{"ressource": "item:sauge"}])
	assert chasse.lieu_a_pied(sans_zone, _par_la_rive) is sans_zone


@pytest.mark.parametrize("placement, attendu", [(LARGE, 0), (FJORD, 1)])
def test_secours_ecarte_une_zone_injoignable(placement, attendu):
	zid = placement["zone"]
	docs = {
		"lieu:port": _lieu(placement, rencontres=[{"espece": "espece:loup", "zones": [zid]}]),
		zid: {"_id": zid, "modificateurs": {"danger": 2}, "table_evenements": [{"type": "combat", "poids": 1}]},
		"espece:loup": {"_id": "espece:loup"},
	}
	trouves = secours.candidats("lieu:port", docs.get, lambda *a, **k: [], _par_la_rive)
	assert len(trouves) == attendu


def test_reparation_d_un_snapshot_en_mer():
	perso = {"quetes_actives": [
		{"titre": "en mer", "objectif": {"type": "escorte", "rencontre": {"lieu": "lieu:port", "position": {"x": 2, "y": 1}}}},
		{"titre": "retrouvés", "rencontre_at": 1,
		 "objectif": {"type": "escorte", "rencontre": {"lieu": "lieu:port", "position": {"x": 2, "y": 1}}}},
		{"titre": "à terre", "objectif": {"type": "escorte", "rencontre": {"lieu": "lieu:port", "position": {"x": 3, "y": 4}}}},
	]}
	args = ({"lieu:port": _lieu(FJORD)}, {"lieu:port": _par_la_rive("lieu:port")})
	faits = reparation.corriger(perso, *args)
	assert [f[0] for f in faits] == ["en mer"]
	neuf = perso["quetes_actives"][0]["objectif"]["rencontre"]["position"]
	assert (neuf["x"], neuf["y"]) in atteignable.du_lieu(_lieu(), _par_la_rive)
	assert reparation.corriger(perso, *args) == []   # rejouée après import : plus rien à faire
