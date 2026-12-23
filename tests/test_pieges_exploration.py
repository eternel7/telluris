# tests/test_pieges_exploration.py
#
# PIÈGES HORS COMBAT (utils/pieges_exploration.py), TYPES de pièges (utils/pieges.py), leur reprise
# dans un combat sur place, et le lot de lieux piégés (dev/gen_pieges_lieux.py). Hasard et dés injectés.

import glob
import importlib.util
import json
import os

import pytest

from utils import combat as combat_mod
from utils import pieges
from utils import pieges_exploration as px
from _fixtures_magie import combat, joueur

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REUSSITE, ECHEC = lambda: 0.0, lambda: 0.999      # d100 → 1 / 100
CELLS = [[1] * 12 for _ in range(12)]
DEGATS = 9


def lieu(*tags, cells=CELLS, lid="lieu:x"):
	return {"_id": lid, "tags": list(tags), "cells": cells}


def perso(_id="character:a", x=0, y=0, bonus=None, pv=50, **kw):
	return {"_id": _id, "prenom": _id[-1].upper(), "lieu": "lieu:x", "position": {"x": x, "y": y},
			"caracteristiques_current": {"Int": 30, "Ag": 30}, "competences_bonus": bonus or {},
			"currentPV": pv, "inventaire": [], **kw}


VOLEUR = {"detection_pieges": 20, "desamorcage": 20}


def avec_piege(c, x, y, danger=2, etat=pieges.ETAT_CACHE, type_=None):
	p = pieges.nouveau_piege("piege_0", pieges.CAMP_MONDE, x, y, danger, etat=etat)
	if type_:
		p.update(type=type_, nom=pieges.TYPES[type_]["nom"], effets=pieges.effets_de_type(type_, danger))
	c[px.CHAMP] = {"lieu": "lieu:x", "pieges": [p]}
	return p


# ── Types ────────────────────────────────────────────────────────────────────

def test_les_types_se_lisent_dans_les_tags_et_un_inconnu_est_ignore():
	assert pieges.types_du_tag(["enfer", "pieges_3_2", "pieges_type_poix", "pieges_type_zzz"]) == ["poix"]
	assert pieges.parametres_du_tag(["pieges_type_poix"]) is None


def test_les_effets_d_un_type_suivent_le_danger():
	assert pieges.effets_de_type("poix", 1) == {"regen_pv": -1, "buffs": {"V": -1}, "duree": 2}
	assert pieges.effets_de_type("poix", 4) == {"regen_pv": -4, "buffs": {"V": -4}, "duree": 2}


def test_tout_type_laisse_un_effet_nefaste_que_le_moteur_sait_poser():
	for cle in pieges.TYPES:
		j = joueur()
		effets = pieges.effets_de_type(cle, 3)
		assert combat_mod._empiler_effet_combat(j, {"id": "piege:" + cle}, effets, 1), cle
		valeurs = list(effets.get("buffs", {}).values()) + [effets.get("regen_pv", 0), effets.get("regen_pm", 0)]
		assert min(valeurs) < 0 and max(valeurs) <= 0, cle


def test_en_combat_un_piege_a_type_blesse_puis_laisse_son_effet(monkeypatch):
	monkeypatch.setattr(combat_mod, "roll_dice", lambda n: 1)
	j = joueur(pos={"x": 1, "y": 1})
	doc = combat([j], [])
	p = pieges._piege_du_monde("p", 1, 1, 2, ["dard"], REUSSITE)
	combat_mod._declencher_sur_joueur(doc, p, j)
	pose = [e for e in j["effets_actifs"] if e.get("source_id") == "piege:dard"]
	assert len(pose) == 1 and pose[0]["regen_pv"] == -2
	assert any("Dard empoisonné" in l["texte"] for l in doc["log"])


# ── Tirage à l'entrée ────────────────────────────────────────────────────────

def test_poses_a_l_entree_loin_du_depart_et_jamais_sur_un_passage():
	c = perso()
	liens = [{"nodes": [{"lieu": "lieu:x", "pos": [11, 11]}, {"lieu": "lieu:y", "pos": [5, 5]}]}]
	assert px.poser(c, lieu("pieges_30_2", "pieges_type_givre"), liens)
	cases = {(p["x"], p["y"]) for p in c[px.CHAMP]["pieges"]}
	assert len(cases) == pieges.PIEGES_MAX
	assert (11, 11) not in cases
	assert min(max(x, y) for x, y in cases) >= pieges.PIEGES_DISTANCE_DEPART
	assert {p["type"] for p in c[px.CHAMP]["pieges"]} == {"givre"}


def test_un_refresh_garde_les_pieges_et_un_autre_lieu_les_retire():
	c = perso()
	px.poser(c, lieu("pieges_3_2"))
	avant = json.dumps(c[px.CHAMP])
	assert px.poser(c, lieu("pieges_3_2")) is False and json.dumps(c[px.CHAMP]) == avant
	assert px.poser(c, lieu(lid="lieu:y")) is True and px.CHAMP not in c
	assert px.poser(c, lieu(lid="lieu:y")) is False


def test_jamais_hors_du_sol_ou_l_on_marche():
	cells = [[1] * 12 if y < 6 else [2, 3, 5] * 4 for y in range(12)]
	c = perso()
	px.poser(c, lieu("pieges_30_2", cells=cells))
	assert c[px.CHAMP]["pieges"] and all(p["y"] < 6 for p in c[px.CHAMP]["pieges"])


# ── Le pas ───────────────────────────────────────────────────────────────────

def test_le_meilleur_detecteur_du_groupe_repere_et_gagne_l_xp():
	c, xp = perso(x=3, y=3), []
	p = avec_piege(c, 5, 3)
	voleur = perso("aventurier:v", bonus=VOLEUR)
	r = px.au_pas(c, [voleur], crediter_fn=lambda m, n: xp.append((m["_id"], n)), rand_fn=REUSSITE)
	assert p["etat"] == pieges.ETAT_DETECTE and r["declenche"] is None
	assert xp == [("aventurier:v", pieges.XP_DETECTION)] and r["reperes"][0]["par"] == "V"


def test_un_seul_jet_par_piege():
	c = perso(x=3, y=3, bonus=VOLEUR)
	p = avec_piege(c, 5, 3)
	assert px.au_pas(c, [], rand_fn=ECHEC) is None
	assert px.au_pas(c, [], rand_fn=REUSSITE) is None and p["etat"] == pieges.ETAT_CACHE


def test_sans_detecteur_ou_hors_de_portee_rien():
	for c, x in ((perso(x=3, y=3), 5), (perso(x=3, y=3, bonus=VOLEUR), 6)):
		p = avec_piege(c, x, 3)
		assert px.au_pas(c, [], rand_fn=REUSSITE) is None and p["etat"] == pieges.ETAT_CACHE


@pytest.mark.parametrize("etat", [pieges.ETAT_CACHE, pieges.ETAT_DETECTE])
def test_marcher_dessus_blesse_un_membre_au_hasard_et_laisse_son_effet(etat):
	c, ami = perso(x=3, y=3), perso("aventurier:b")
	p = avec_piege(c, 3, 3, etat=etat, type_="poix")
	r = px.au_pas(c, [ami], rand_fn=lambda: 0.6, des_fn=lambda n: DEGATS)
	assert (c["currentPV"], ami["currentPV"]) == (50, 50 - DEGATS)
	assert r["declenche"]["victime"] == "B" and r["declenche"]["meneur"] is False
	assert ami["effets_actifs"][0]["source_id"] == "piege:poix" and "effets_actifs" not in c
	assert p["etat"] == pieges.ETAT_DECLENCHE
	assert px.au_pas(c, [ami], rand_fn=REUSSITE, des_fn=lambda n: DEGATS) is None      # une seule fois


@pytest.mark.parametrize("pv", [5, 1, 0])
def test_hors_combat_un_piege_ne_tue_pas_et_ne_releve_personne(pv):
	c = perso(x=3, y=3, pv=pv)
	avec_piege(c, 3, 3)
	px.au_pas(c, [], rand_fn=ECHEC, des_fn=lambda n: 99)
	assert c["currentPV"] == min(pv, 1)


def test_en_vol_rien_ne_se_declenche_et_un_autre_lieu_n_a_pas_ces_pieges():
	c = perso(x=3, y=3)
	p = avec_piege(c, 3, 3)
	assert px.au_pas(c, [], vole=True, rand_fn=REUSSITE) is None and pieges.est_actif(p)
	c["lieu"] = "lieu:y"
	assert px.au_pas(c, [], rand_fn=REUSSITE) is None and pieges.est_actif(p)


# ── Désamorçage ──────────────────────────────────────────────────────────────

def test_desamorcer_au_contact_rend_inerte_et_rapporte():
	c, xp = perso(x=3, y=3, bonus=VOLEUR), []
	p = avec_piege(c, 4, 4, etat=pieges.ETAT_DETECTE)
	assert px.vue_client(c, [])["desamorcables"] == ["piege_0"]
	r, err = px.desamorcer(c, [], "piege_0", crediter_fn=lambda m, n: xp.append(n), rand_fn=REUSSITE)
	assert err is None and r["reussi"] and p["etat"] == pieges.ETAT_DESAMORCE and xp == [pieges.XP_DESAMORCAGE]
	assert px.desamorcer(c, [], "piege_0", rand_fn=REUSSITE)[1]


def test_une_tentative_par_membre_et_l_outil_peut_se_briser():
	docs = {"item:Crochets": {"_id": "item:Crochets", "nom": "Crochets", "bonus_desamorcage": 10}}
	c = perso(x=3, y=3, bonus=VOLEUR, inventaire=["item:Crochets", "item:Pain"])
	ami = perso("aventurier:b", bonus=VOLEUR)
	p = avec_piege(c, 4, 4, etat=pieges.ETAT_DETECTE)
	r, _ = px.desamorcer(c, [ami], "piege_0", docs.get, rand_fn=ECHEC)
	assert r["membre"] is c and r["outil_brise"] == "Crochets" and c["inventaire"] == ["item:Pain"]
	r, _ = px.desamorcer(c, [ami], "piege_0", docs.get, rand_fn=ECHEC)
	assert r["membre"] is ami and pieges.est_actif(p)
	assert px.vue_client(c, [ami])["desamorcables"] == []
	assert px.desamorcer(c, [ami], "piege_0", docs.get, rand_fn=REUSSITE)[1]


@pytest.mark.parametrize("x, etat, bonus", [
	(5, pieges.ETAT_DETECTE, VOLEUR), (4, pieges.ETAT_CACHE, VOLEUR), (4, pieges.ETAT_DETECTE, {})])
def test_desamorcage_refuse(x, etat, bonus):
	c = perso(x=3, y=3, bonus=bonus)
	avec_piege(c, x, 3, etat=etat)
	assert px.desamorcer(c, [], "piege_0", rand_fn=REUSSITE)[1]


# ── Client ───────────────────────────────────────────────────────────────────

def test_la_vue_client_ne_trahit_jamais_un_piege_cache():
	c = perso(x=3, y=3, bonus=VOLEUR)
	p = avec_piege(c, 4, 3)
	assert px.vue_client(c, []) == {"visibles": [], "desamorcables": []}
	p["etat"] = pieges.ETAT_DETECTE
	assert set(px.vue_client(c, [])["visibles"][0]) == {"id", "x", "y", "nom", "icon", "etat"}


# ── Combat sur place ─────────────────────────────────────────────────────────

def test_le_combat_sur_place_reprend_les_memes_pieges_et_les_rend():
	c = perso(x=3, y=3)
	p = avec_piege(c, 8, 8, etat=pieges.ETAT_DETECTE)
	repris = px.pour_combat(c, lieu("pieges_3_2"))
	assert repris == [p] and repris[0] is not p
	doc = combat([joueur(pos={"x": 0, "y": 0})], [])
	combat_mod._poser_pieges(doc, lieu("pieges_3_2"), {"cells": CELLS, "dims": {"x": 12, "y": 12}}, deja_poses=repris)
	assert doc["pieges"] == [p]
	doc["pieges"][0]["etat"] = pieges.ETAT_DESAMORCE
	doc["pieges"].append(pieges.nouveau_piege("j", pieges.CAMP_JOUEUR, 1, 1, 1))
	px.reprendre_du_combat(c, doc)
	assert [(q["id"], q["etat"]) for q in c[px.CHAMP]["pieges"]] == [("piege_0", pieges.ETAT_DESAMORCE)]


def test_combat_sans_reprise_ou_personnage_ailleurs_rien_ne_revient():
	assert px.pour_combat(perso(), lieu("enfer")) is None
	c = perso()
	px.reprendre_du_combat(c, {"pieges": []})
	assert px.CHAMP not in c
	c["lieu"] = "lieu:z"
	px.reprendre_du_combat(c, {"pieges": [], "pieges_lieu": "lieu:x"})
	assert px.CHAMP not in c


# ── Lot de lieux (dump le plus récent, vrai avant comme après l'import : CLAUDE.md § 14 bis) ──

_spec = importlib.util.spec_from_file_location("gen_pieges_lieux", os.path.join(RACINE, "dev", "gen_pieges_lieux.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))


@pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")
def test_le_lot_n_ajoute_que_des_tags_de_pieges_et_se_rejoue_a_l_identique():
	with open(_DUMPS[-1], encoding="utf-8") as f:
		base = {d["_id"]: d for d in json.load(f)["docs"]}
	lot = {d["_id"]: d for d in G.generer(base)}
	assert set(lot) == set(G.LIEUX)
	sans = lambda tags: [t for t in tags or [] if not t.startswith("pieges_")]
	for i, d in lot.items():
		assert {k: v for k, v in d.items() if k != "tags"} == {
			k: v for k, v in base[i].items() if k not in ("_rev", "tags")}, i
		assert sans(d["tags"]) == sans(base[i].get("tags")), i
		assert pieges.parametres_du_tag(d["tags"]), i
		assert pieges.types_du_tag(d["tags"]) == list(G.LIEUX[i][2]), i
	assert {d["_id"]: d for d in G.generer({**base, **lot})} == lot
