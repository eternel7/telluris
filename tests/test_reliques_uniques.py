# tests/test_reliques_uniques.py
#
# Matières des créatures uniques (Auteur, 24/12/2026) : pouvoirs transmis à la pièce façonnée,
# dérogation au barème, et les passives de relique du moteur (épines, morsure, renaissance, dette de
# sang, veilleur) + effets d'ARME (vol de vie, perce-armure). Contenu : dev/gen_reliques_uniques.py.

import glob
import json
import os
import random
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import butins_uniques_table  # noqa: E402
import gen_fabrication_matieres as gfm  # noqa: E402
import gen_reliques_uniques as gen  # noqa: E402
from models.character_stats import BaseStats  # noqa: E402
from utils import combat as combat_mod, competences, fabrication, pouvoirs_objets  # noqa: E402
from utils import sorts as sorts_util  # noqa: E402
from utils.combat import _do_attack_on, resolve_action  # noqa: E402
from _fixtures_magie import character, combat, joueur, monstre, sort, textes  # noqa: E402

ARMURE = {"_id": "item:cotte", "type": "item", "nom": "Cotte", "categorie": "armure",
		  "slots": ["torse"], "bonus_pa": 3, "valeur": 100, "poids": 5}


def _des(monkeypatch, d100, autre=2):
	monkeypatch.setattr(combat_mod.random, "randint", lambda a, b: d100 if b == 100 else autre)


def _matiere(mods, **bloc):
	return {"_id": "item:relique", "type": "item", "nom": "Relique", "rarete": "rare",
			"fabrication": {"nom": "à la Relique", "modificateurs": mods, **bloc}}


def _mods(doc):
	return fabrication.proprietes_matiere(doc)["modificateurs"]


def _melee(**overrides):
	"""Un joueur au contact d'un monstre qui touche toujours."""
	j, m = joueur(x=5, y=5, furtif=False, **overrides), monstre(cc=200, degats_cc="1D6")
	return combat([j], [m]), j, m


# ── La matière transmet ──────────────────────────────────────────────────────────

def test_pouvoirs_reunis_sans_doublon_ni_quantite():
	a = _matiere({"competences": ["competence:b", "competence:a"]})
	b = _matiere({"competences": ["competence:a"]})
	sortie = fabrication.appliquer_modificateurs(ARMURE, [(a, 3), (b, 1)])
	assert sortie["competences"] == ["competence:a", "competence:b"]


def test_pouvoirs_du_base_gardes():
	base = dict(ARMURE, competences=[{"id": "competence:z", "restriction": {"F": 40}}])
	matiere = _matiere({"competences": ["competence:a", "competence:z"]})
	sortie = fabrication.appliquer_modificateurs(base, [(matiere, 1)])
	assert sortie["competences"] == [{"id": "competence:z", "restriction": {"F": 40}}, "competence:a"]


def test_sans_pouvoir_aucune_cle():
	matiere = _matiere({"bonus_pv": 4})
	assert "competences" not in fabrication.appliquer_modificateurs(ARMURE, [(matiere, 1)])


def test_hors_bareme_seule_la_cle_nommee_fait_foi():
	mods = {"bonus_pa": 40, "bonus_degats": 40}
	bareme = _mods(_matiere(mods))
	deroge = _mods(_matiere(mods, hors_bareme=["bonus_pa", "bonus_pv"]))
	assert bareme["bonus_pa"] != 40
	assert deroge["bonus_pa"] == 40 and deroge["bonus_degats"] == bareme["bonus_degats"]


def test_pouvoirs_de_nomme_et_tait_les_inconnus():
	docs = {"competence:a": {"nom": "Alpha", "icon": "🦔", "effets": {"epines": "1D6"}}}
	vus = pouvoirs_objets.pouvoirs_de({"competences": ["competence:a", "competence:perdue"]}, docs.get)
	assert [(p["nom"], p["effets"]["epines"]) for p in vus] == [("Alpha", "1D6")]


def test_passives_de_relique_du_porteur_au_snapshot():
	"""Pièce portée → `bonus_passifs` → snapshot ; sans elle, aucune clé."""
	docs = {d["_id"]: d for d in butins_uniques_table.docs_pouvoirs()}
	docs["item:cotte"] = dict(ARMURE, competences=sorted(docs))
	nu = competences.bonus_passifs(character(), docs.get)
	porte = competences.bonus_passifs(character(slots={"torse": "item:cotte"}), docs.get)
	for cle in ("epines", "morsure", "renaissance", "dette_sang", "veilleur"):
		assert cle not in nu and porte[cle], cle
	assert porte["riposte"] == 1
	snap = combat_mod.build_joueur_snapshot(character(competences_bonus=porte), 0)
	assert snap["epines"] == "1D6" and snap["renaissance"] == porte["renaissance"]


# ── Épines et morsure ────────────────────────────────────────────────────────────

MORSURE = {"buffs": {"Ag": -2}, "duree": 2}


def test_epines_et_morsure_sur_un_coup_de_melee_recu(monkeypatch):
	doc, j, m = _melee(epines="1D6", morsure=MORSURE)
	_des(monkeypatch, 50)
	m["currentPV"] = 50   # sous le max recalculé par le debuff
	_do_attack_on(doc, m, j)
	assert m["currentPV"] == 48
	assert any((e.get("buffs") or {}).get("Ag") == -2 for e in m["effets_actifs"])


def test_ni_epines_ni_morsure_sur_un_coup_rate_ou_a_distance(monkeypatch):
	doc, j, m = _melee(epines="1D6", morsure=MORSURE)
	_des(monkeypatch, 99)
	pv = m["currentPV"]
	_do_attack_on(doc, m, j)
	combat_mod._reaction_au_contact(doc, j, m, {"mode": "tir"})
	assert m["currentPV"] == pv and not m.get("effets_actifs")


def test_epines_mortelles_donnent_la_victoire(monkeypatch):
	doc, j, m = _melee(epines="1D6")
	m["currentPV"] = 1
	_des(monkeypatch, 50)
	_do_attack_on(doc, m, j)
	assert not m["vivant"] and doc["status"] == "victoire"


# ── Renaissance ──────────────────────────────────────────────────────────────────

def test_renaissance_une_seule_fois(monkeypatch):
	doc, j, m = _melee(renaissance=25)
	_des(monkeypatch, 50)
	j["currentPV"] = 1
	_do_attack_on(doc, m, j)
	assert j["currentPV"] == 25 and doc["status"] == "active"
	assert any("renaît" in t for t in textes(doc))
	j["currentPV"] = 1
	m["actions_restantes"] = 2
	_do_attack_on(doc, m, j)
	assert j["currentPV"] == 0 and doc["status"] != "active"


def test_renaissance_contre_le_poison_laisse_finir_le_tick():
	j = joueur(renaissance=25)
	j["effets_actifs"] = [{"id": "x", "nom": "Venin", "regen_pv": -50, "restants": 1, "pose_tour": 0}]
	j["currentPV"] = 3
	doc = combat([j], [monstre()])
	doc["tour"] = 3
	combat_mod._tick_effets_combat(doc, j)
	assert j["currentPV"] == 25 and doc["status"] == "active" and not j["effets_actifs"]


# ── Dette de sang ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("pm, pv, dette, cout_pv, attendu", [
	(10, 5, 0, 0, 0), (4, 50, 0, 0, None), (4, 50, 1, 0, 6), (4, 6, 1, 0, None), (4, 7, 1, 0, 6), (4, 9, 1, 3, None)])
def test_pv_de_la_dette(pm, pv, dette, cout_pv, attendu):
	assert sorts_util.pv_de_la_dette(10, pm, pv, dette, cout_pv) == attendu


SOIN = {"cible": "soi", "effets": {"buffs": {"F": 2}, "duree": 2}}


def test_sort_paye_de_sang():
	j = joueur(pm=60, pv=100, dette_sang=1)
	j["currentPM"] = 4
	doc = combat([j], [monstre()])
	res = resolve_action(doc, "sort", sort=sort(cout_pm=10, **SOIN))
	assert not res.get("error"), res
	assert (j["currentPM"], j["currentPV"]) == (0, 94)


def test_sans_dette_ou_au_dernier_pv_le_sort_est_refuse():
	for champs in ({}, {"dette_sang": 1, "currentPV": 6}):
		j = joueur(**champs)
		j["currentPM"] = 4
		pv = j["currentPV"]
		res = resolve_action(combat([j], [monstre()]), "sort", sort=sort(cout_pm=10, **SOIN))
		assert res.get("error") and (j["currentPM"], j["currentPV"]) == (4, pv)


def test_une_competence_ne_se_paie_jamais_de_sang():
	assert not combat_mod.pm_payables({"currentPM": 0, "currentPV": 90, "dette_sang": 1}, 5, "competence")


# ── Veilleur ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("graine", range(4))
def test_veilleur_garde_la_formation_en_embuscade(graine):
	from test_formation import _doc, _pos, joueur_snap, monstre_snap
	random.seed(graine)
	joueurs = [joueur_snap("joueur_0", "character:u_1"), joueur_snap("joueur_1", "aventurier:a", veilleur=1)]
	monstres = [monstre_snap("monstre_0", ia={"deplacement": "embuscade", "rayon": 3})]
	doc = _doc(joueurs, monstres, {"aventurier:a": {"dx": 0, "dy": -2}})
	grille = combat_mod._open_grid()
	combat_mod._place_actors(doc, grille)
	main = _pos(joueurs[0])
	cap = combat_mod.formation_util.cap_face(main, [combat_mod.jetons.centre(m) for m in monstres])
	dx, dy = combat_mod.formation_util.tourner(0, -2, cap)
	if 0 <= main[0] + dx < grille["dims"]["x"] and 0 <= main[1] + dy < grille["dims"]["y"]:
		assert _pos(joueurs[1]) == (main[0] + dx, main[1] + dy)


# ── Vol de vie, perce-armure ─────────────────────────────────────────────────────

def test_effets_du_coup_propres_a_la_main_qui_frappe(monkeypatch):
	"""Deux armes : le croc de la main gauche ne prête rien à l'épée de la main droite."""
	epee = {"_id": "item:epee", "nom": "Épée", "categorie": "arme", "bonus_degats": 2, "portee": 1}
	croc = {"_id": "item:croc", "nom": "Croc", "categorie": "arme", "bonus_degats": 2, "portee": 1,
			"effets": {"vol_vie": 20, "perce_armure": 3}}
	docs = {d["_id"]: d for d in (epee, croc)}
	from utils import characters
	for module in (combat_mod, characters):
		monkeypatch.setattr(module, "get_doc", docs.get)
	perso = character(slots={"main_droite": "item:epee", "main_gauche": "item:croc"})
	base = BaseStats(**{k: perso["caracteristiques_current"][k] for k in BaseStats.model_fields
						if k in perso["caracteristiques_current"]})
	profil = next(p for p in combat_mod._weapon_attacks(perso, base) if p["mode"] == "cac")
	coups = [s for s, _skill, _n in combat_mod.coups_du_profil(joueur(attaque_profils=[profil]), profil)]
	assert [(c.get("vol_vie"), c.get("perce_armure")) for c in coups] == [(None, None), (20, 3)]


def test_perce_armure_retranche_les_pa_sans_descendre_sous_zero():
	cible = {"pa": 5}
	coup = lambda n, jet="cc": combat_mod.calculer_degats(  # noqa: E731
		{}, cible, "10", 1, jet, des_fn=lambda *_a: 10, perce_armure=n)
	assert (coup(0), coup(3), coup(9)) == (5, 8, 10)
	assert coup(3, "magique") == 10


def test_vol_de_vie_sur_les_degats_infliges_et_borne():
	j, m = joueur(), monstre()
	doc = combat([j], [m])
	j["currentPV"] = 50
	combat_mod._vol_de_vie(doc, j, {"vol_vie": 20}, 30)
	assert j["currentPV"] == 56
	combat_mod._vol_de_vie(doc, j, {"vol_vie": 20}, 0)
	combat_mod._vol_de_vie(doc, j, {}, 30)
	assert j["currentPV"] == 56
	j["currentPV"] = 99
	combat_mod._vol_de_vie(doc, j, {"vol_vie": 20}, 30)
	assert j["currentPV"] == j["pv_max"]


def test_vol_de_vie_joue_par_l_attaque(monkeypatch):
	_des(monkeypatch, 50)
	profil = {"mode": "cac", "toucher": "cc", "degats": "degats_cc", "portee": 1, "ranged": False,
			  "label": "Croc", "vol_vie": 100}
	j, m = joueur(x=5, y=5, attaque_profils=[profil]), monstre()
	doc = combat([j], [m])
	j["currentPV"], pv = 10, m["currentPV"]
	res = resolve_action(doc, "attaquer", cible_id=m["id"], mode="cac")
	assert not res.get("error"), res
	assert pv > m["currentPV"] and j["currentPV"] == 10 + pv - m["currentPV"]


# ── Contenu ──────────────────────────────────────────────────────────────────────

def _dump():
	chemins = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not chemins:
		pytest.skip("aucun dump")
	with open(chemins[-1], encoding="utf-8") as f:
		return json.load(f)["docs"]


def test_lignes_conformes_et_dans_le_budget():
	lignes = {i: gfm.MATIERES[i] for i in gen.MATIERES}
	assert len(lignes) == len(gen.MATIERES)
	assert not gfm.erreurs_de_forme(lignes) + gfm.erreurs_de_budget(lignes) + gfm.effets_mal_diriges(lignes)


def test_effet_de_coup_refuse_hors_arme():
	ligne = {"item:x": {"modificateurs": {"effets": {"vol_vie": 5}}, "tags": ["fabrication_armure"]}}
	assert any("vol_vie" in e for e in gfm.effets_mal_diriges(ligne))


def test_etat_final_idempotent_et_docs_repris_entiers():
	"""Vrai avant comme après l'import : on affirme l'état dump + lot."""
	docs = _dump()
	avant = {d["_id"]: d for d in docs}
	lot = {d["_id"]: d for d in gen.generer(docs)}
	apres = {**avant, **lot}
	assert gen.generer(list(apres.values())) == []
	for item_id in gen.MATIERES:
		doc, neuf = avant[item_id], apres[item_id]
		assert neuf["fabrication"] == gfm.bloc_fabrication(gfm.MATIERES[item_id])
		assert {k: v for k, v in neuf.items() if k not in ("fabrication", "tags", "_rev")} == \
			{k: v for k, v in doc.items() if k not in ("fabrication", "tags", "_rev")}
		perdus = set(doc.get("tags") or []) - set(neuf.get("tags") or [])
		assert all(t.startswith("fabrication_") for t in perdus)
		for pouvoir in neuf["fabrication"]["modificateurs"].get("competences") or []:
			assert apres[pouvoir]["mode"] == "passive", pouvoir


def test_un_pouvoir_ou_une_matiere_absents_refusent_le_lot():
	docs = _dump()
	for absent in ("item:garm", "competence:lame_venimeuse"):
		with pytest.raises(ValueError, match=absent):
			gen.generer([d for d in docs if d["_id"] != absent])
