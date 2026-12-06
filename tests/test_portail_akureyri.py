# tests/test_portail_akureyri.py
# Le portail Reykjavik ↔ Akureyri et ses deux passages scellés (dev/gen_portail_akureyri.py). Valable AVANT comme
# APRÈS l'import : docs complets rebâtis par `generer` sur le dump le plus récent, vus à travers `VueGeneree`, et
# aucun contrôle ne suppose qu'un doc est absent de la base.

import glob
import importlib.util
import json
import os
import random

import pytest

from models import character_stats
from tests.libelles_liens import libelles_inverses
from tests.retours_donjon import entrees_derobees
from tests.vue_generee import VueGeneree
from utils import acces, donjon, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


P = _charger("gen_portail_akureyri")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Rangs MESURÉS par le moteur (gen_armure_naturelle, dump du 05/12) : le vrai `rangs_fn` remplace `db.config.get_doc`
# dans tout le process (outil de ligne de commande) et pollue les tests suivants. Figés ici, comme dans
# test_quetes_islande.
RANGS = {P.HRIMTHURS: "D", P.MUSPELL: "D", P.SALAMANDRE: "D"}

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, P.generer(BASE, lambda docs: RANGS))
	MONDE = {**BASE, **dict(DOCS)}

DONJONS = [P.DONJONS[c]["_id"] for c in P.DONJONS]
BUREAU_ID = "lieu:la_halle_des_fumees_bureau_du_maitre"


def _find(filtre):
	return [d for d in MONDE.values() if all(d.get(k) == v for k, v in filtre.items())]


def _perso(rang=None, quetes=None):
	return {"rangs_guilde": {P.REYKJAVIK: rang} if rang else {}, "quetes_actives": quetes or []}


def test_aucune_faute_de_generateur():
	docs = list(DOCS.values())
	assert P.V.controler(docs, BASE) == [] and P.controler_cases(docs, BASE) == []


def test_libelles_des_liens_a_l_endroit():
	liens = [d for d in DOCS.values() if d.get("type") == "connection"]
	assert liens and libelles_inverses(liens, MONDE) == []


def test_aucune_entree_derobee_vers_la_salle_2():
	liens = [d for d in DOCS.values() if d.get("type") == "connection"]
	assert liens and entrees_derobees(liens, MONDE) == []


def test_les_deux_forteresses_sont_reliees_par_un_portail():
	lien = DOCS["link:porte_du_nord_to_forteresse_portail"]
	assert lien["metadata"]["type"] == "portail"
	assert {n["lieu"] for n in lien["nodes"]} == {P.FORT_A, P.FORT_R}


@pytest.mark.parametrize("cle", list(P.SALLES_DE))
def test_chaine_des_etages_fort_salle1_salle2_fort(cle):
	fort, (s1, s2) = P.FORT_DE[cle], (P.SALLES[s]["id"] for s in P.SALLES_DE[cle])
	paires = {tuple(n["lieu"] for n in d["nodes"]) for d in DOCS.values() if d.get("type") == "connection"}
	assert (fort, s1) in paires and (s1, s2) in paires and (s2, fort) in paires
	d = DOCS[P.DONJONS[cle]["_id"]]
	assert d["mode"] == "etages" and [e["lieu"] for e in d["battle_maps"]] == [s1, s2]


@pytest.mark.parametrize("cle", list(P.SALLES_DE))
def test_la_composition_du_dernier_etage_garantit_le_geant(cle):
	d = DOCS[P.DONJONS[cle]["_id"]]
	derniere = d["battle_maps"][-1]
	compo = donjon.composition_de(d, derniere["lieu"])
	assert compo and set(derniere["composition"]) <= set(derniere["especes"])
	geant = next(e for e in derniere["especes"] if "geant" in (MONDE[e].get("tags") or []))
	assert derniere["composition"][geant] == 1


def test_le_bureau_de_hallveig_ne_mandate_qu_au_rang_b():
	hallveig = DOCS[P.HALLVEIG]
	conf = hallveig["services"]["commission"]
	docs_donjons = donjon.donjons_du_service(conf, MONDE.get)
	assert [d["_id"] for d in docs_donjons] == DONJONS
	random.seed(0)
	assert donjon.offre_commission_parmi(_perso("C"), MONDE[BUREAU_ID], docs_donjons, MONDE.get, _find) is None
	offre = donjon.offre_commission_parmi(_perso("B"), MONDE[BUREAU_ID], docs_donjons, MONDE.get, _find)
	assert offre and offre["objectif"]["lieu"] in {P.SALLES[s]["id"] for s in P.SALLES}


@pytest.mark.parametrize("cle", list(P.SALLES_DE))
def test_le_sceau_ne_s_ouvre_qu_avec_le_mandat_et_le_rang(cle, monkeypatch):
	monkeypatch.setattr(character_stats, "ACCES_GARDIEN_ACTIF", True)
	s1, s2 = (P.SALLES[s]["id"] for s in P.SALLES_DE[cle])
	salle = DOCS[s1]
	assert acces.conditions_invalides(salle) == []
	ok = lambda perso: acces.acces_autorise(perso, salle, MONDE.get)[0]
	d = MONDE[P.DONJONS[cle]["_id"]]
	random.seed(1)
	offre = donjon.offre_commission_pour(_perso("B"), MONDE[BUREAU_ID], d, MONDE.get, _find)
	assert offre and offre["objectif"]["lieu"] in (s1, s2)
	avec_mandat = _perso("B")
	donjon.accepter_commission(avec_mandat, offre)
	assert ok(avec_mandat)
	assert not ok(_perso("B"))
	sous_le_rang = _perso("C", avec_mandat["quetes_actives"])
	assert not ok(sous_le_rang)


def test_le_templier_reconnait_le_mandat_de_son_seul_sceau():
	for cle, tid in P.TEMPLIER_DE.items():
		ctx = {"donjons_commission": {P.DONJONS[cle]["_id"]}}
		autre = {"donjons_commission": {d for d in DONJONS if d != P.DONJONS[cle]["_id"]}}
		ids = lambda c: [x["id"] for x in pnj._choix_visibles(DOCS[tid], "accueil", c)]
		assert "mandat" in ids(ctx) and "mandat" not in ids(autre) and "mandat" not in ids({})


def test_hallveig_garde_ses_quetes_d_islande():
	Q = P.Q
	nd = DOCS[P.HALLVEIG]["dialogue"]["noeuds"]
	attendu = Q.hallveig(BASE[P.HALLVEIG])["dialogue"]["noeuds"]
	assert all(nd[k] == v for k, v in attendu.items() if k != "accueil")
	ids = [c["id"] for c in nd["accueil"]["choix"]]
	assert {c["id"] for c in attendu["accueil"]["choix"]} <= set(ids)
	assert {"sceau_offre", "sceau_rapport", "sceau_relance"} <= set(ids)


def test_les_geants_sont_du_rang_b_au_grade_de_la_salle():
	from utils import chasse
	plancher, suivant = character_stats.QUETE_RANG_POTENTIEL_MIN["B"], character_stats.QUETE_RANG_POTENTIEL_MIN["A"]
	for e in (P.HRIMTHURS, P.MUSPELL):
		v = chasse.potentiel_cible(MONDE[e], "profil:champion", MONDE.get)   # grade 4 = plafond des salles
		assert plancher <= v < suivant, (e, v)


def test_regeneration_idempotente_apres_import():
	"""Rejoué sur une base qui contient déjà sa sortie : tout doc ressorti est identique, et un doc qui ne ressort
	pas (le moteur des monstres n'émet que le delta) est déjà en base à l'identique."""
	relu = dict(BASE, **{d["_id"]: dict(d, _rev="1-x") for d in DOCS.values()})
	sortie = {d["_id"]: d for d in P.generer(relu, lambda docs: RANGS)}
	assert all(DOCS[k] == v for k, v in sortie.items())
	assert all(P.sans_rev(relu[k]) == v for k, v in DOCS.items() if k not in sortie)
