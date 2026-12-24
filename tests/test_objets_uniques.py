# tests/test_objets_uniques.py
#
# Objets uniques aux bonus records (Auteur, 24/12/2026) : table `dev/objets_uniques_table.py`, lot
# `dev/gen_objets_uniques.py`, pouvoir gardé par une variante sur mesure, effets d'arme posés.

import glob
import json
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import butins_uniques_table  # noqa: E402
import gen_objets_uniques as gen  # noqa: E402
import objets_uniques_table as table  # noqa: E402
from utils import combat as combat_mod, fabrication, pouvoirs_objets  # noqa: E402
from utils.combat import resolve_action  # noqa: E402
from _fixtures_magie import combat, joueur, monstre  # noqa: E402


@pytest.fixture(scope="module")
def docs():
	chemins = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not chemins:
		pytest.skip("aucun dump")
	with open(chemins[-1], encoding="utf-8") as f:
		return json.load(f)["docs"]


def _lire(doc, chemin):
	for cle in chemin.split("."):
		doc = (doc or {}).get(cle)
	return doc


def test_retoucher_ne_touche_que_ses_chemins_sans_muter():
	doc = {"_id": "item:Sceptre_du_juge_des_ames", "nom": "S", "bonus": {"Vol": 5, "Int": 3},
		   "effets": {"buffs": {"Vol": -6, "Ag": -4}, "duree": 2}}
	avant = json.dumps(doc)
	assert table.retoucher(doc) == {"_id": doc["_id"], "nom": "S", "bonus": {"Vol": 8, "Int": 3},
									"effets": {"buffs": {"Ag": -4}, "duree": 2, "silence": 1}}
	assert json.dumps(doc) == avant
	autre = {"_id": "item:autre"}
	assert table.retoucher(autre) is autre


def test_etat_final_idempotent_et_reste_intact(docs):
	"""Vrai avant comme après l'import : on affirme l'état dump + lot."""
	avant = {d["_id"]: d for d in docs}
	apres = {**avant, **{d["_id"]: d for d in gen.generer(docs)}}
	assert gen.generer(list(apres.values())) == []
	assert table.RENAISSANCE in apres
	for item_id, chemins in table.RETOUCHES.items():
		for chemin, valeur in chemins.items():
			assert _lire(apres[item_id], chemin) == valeur, (item_id, chemin)
		racines = {c.split(".")[0] for c in chemins} | {"_rev"}
		assert {k: v for k, v in apres[item_id].items() if k not in racines} == \
			{k: v for k, v in avant[item_id].items() if k not in racines}


def test_objet_absent_refuse_le_lot(docs):
	with pytest.raises(ValueError, match="Rame_du_nocher"):
		gen.generer([d for d in docs if d["_id"] != "item:Rame_du_nocher"])


def test_les_generateurs_d_origine_rendent_les_memes_chiffres():
	"""Relancer le générateur qui a créé l'objet ne doit pas rendre l'ancien."""
	import gen_durcissement_hekla as hekla
	import gen_geants_mont_saint_michel as geants
	import gen_grands_demons as demons
	import gen_objets_islande as islande
	produits = {d["_id"]: d for d in demons.les_objets() + geants.EQUIPEMENT}
	produits.update({"item:" + s: d for s, d in islande.ITEMS.items()})
	for slug, (_base, champs) in hekla.OBJETS.items():
		produits["item:" + slug] = hekla.objet_doc(slug, {"bonus": {}}, champs)
	for item_id, chemins in table.RETOUCHES.items():
		assert item_id in produits, item_id
		for chemin, valeur in chemins.items():
			assert _lire(produits[item_id], chemin) == valeur, (item_id, chemin)


# ── Sur mesure : le pouvoir de l'objet d'origine reste ───────────────────────────

def _variante(mods):
	base = {"_id": "item:bracelets", "nom": "Bracelets", "categorie": "armure", "slots": ["mains"],
			"bonus_pa": 3, "competences": [table.RENAISSANCE]}
	matiere = {"_id": "item:m", "nom": "M", "fabrication": {"nom": "au M", "modificateurs": mods}}
	return fabrication.variante_doc(base, [(matiere, 1)])


def test_variante_garde_le_pouvoir_de_son_base():
	assert _variante({"bonus_pv": 4})["competences"] == [table.RENAISSANCE]
	assert _variante({"competences": ["competence:x"]})["competences"] == [table.RENAISSANCE, "competence:x"]


def test_renaissance_nommee_sur_la_fiche():
	pouvoirs = {d["_id"]: d for d in butins_uniques_table.docs_pouvoirs()}
	vus = pouvoirs_objets.pouvoirs_de({"competences": [table.RENAISSANCE]}, pouvoirs.get)
	assert [p["effets"]["renaissance"] > 0 for p in vus] == [True]


# ── Effets posés par l'arme ──────────────────────────────────────────────────────

@pytest.mark.parametrize("effets, cle", [
	({"silence": 1, "buffs": {"Ag": -4}, "duree": 2}, "silence"),
	({"anti_soin": 50, "buffs": {"Ag": -6}, "duree": 2}, "anti_soin")])
def test_silence_et_anti_soin_poses_au_coup(monkeypatch, effets, cle):
	monkeypatch.setattr(combat_mod.random, "randint", lambda a, b: 50 if b == 100 else 2)
	profil = {"mode": "cac", "toucher": "cc", "degats": "degats_cc", "portee": 1, "ranged": False, "label": "X"}
	combat_mod._poser_effets_arme(profil, {"_id": "item:x", "categorie": "arme", "effets": effets})
	j, m = joueur(x=5, y=5, attaque_profils=[profil]), monstre()
	assert not resolve_action(combat([j], [m]), "attaquer", cible_id=m["id"], mode="cac").get("error")
	assert [e.get(cle) for e in m["effets_actifs"]] == [effets[cle]]
