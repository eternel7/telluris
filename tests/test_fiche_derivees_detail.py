# tests/test_fiche_derivees_detail.py
#
# Origine des dérivées de la fiche (`fiche.derivees_detail`, servi dans
# `derived_stats.detail`) : la formule chiffrée tombe sur la valeur affichée, chaque objet
# porté qui pèse sur une dérivée est nommé, un effet dominé est dit inactif, une
# caractéristique modifiée est rappelée. Objets servis par un dict (aucun accès DB).

import pytest

from utils import characters as characters_mod
from utils import combat as combat_mod
from utils import fiche


CASQUE = {"_id": "item:casque", "nom": "Casque de fer", "icon": "⛑", "categorie": "armure",
		  "bonus_pa": 3, "bonus_pv": 4, "bonus": {"R": 2}}
EPEE = {"_id": "item:epee", "nom": "Épée longue", "icon": "🗡", "categorie": "arme",
		"bonus_cc": 5, "bonus_degats": 1, "bonus_degats_dice": 6, "bonus_initiative": 2}
ANNEAU = {"_id": "item:anneau", "nom": "Anneau d'esquive", "icon": "💍", "categorie": "bijou",
		  "effets": {"esquive": 2, "regen_pv": 1}}
DOCS = {d["_id"]: d for d in (CASQUE, EPEE, ANNEAU)}


@pytest.fixture(autouse=True)
def _db(monkeypatch):
	monkeypatch.setattr(combat_mod, "get_doc", DOCS.get)
	monkeypatch.setattr(characters_mod, "get_doc", DOCS.get)


def _character(effets=None, slots=None):
	return {
		"_id": "character:test_1", "nom": "Zora", "voc": "guerrier", "race": "humain",
		"caracteristiques_current": {"V": 5, "F": 30, "R": 30, "Ag": 40,
									 "Vol": 30, "Int": 30, "Cha": 20, "Ch": 20},
		"vocations_niveaux": {"guerrier": 1},
		"currentPV": 100, "currentPM": 20, "inventaire": [],
		"slots": slots if slots is not None else
			{"tete": "item:casque", "main_droite": "item:epee", "anneau_1": "item:anneau"},
		"effets_actifs": list(effets or []),
	}


# Dérivées numériques dont la somme des termes DOIT redonner la valeur affichée.
NUMERIQUES = ("pv_max", "pm_max", "initiative", "deplacement", "cc", "cc_lourde",
			  "cc_equilibree", "cd", "pa", "defense_physique", "pm_def", "toucher_magique",
			  "actions_tour", "regen_pv_tour", "regen_pm_tour", "canalisation", "charge_max")


@pytest.mark.parametrize("effets", [
	[],
	[{"nom": "Potion de force", "icon": "🧪", "buffs": {"F": 7, "R": 4}, "esquive": 3,
	  "regen_pv": 2, "restants": 3},
	 {"nom": "Poison", "icon": "☠", "buffs": {"Ag": -6}, "regen_pv": -3, "restants": 3}],
])
def test_les_termes_retombent_sur_la_valeur_affichee(effets):
	derived = fiche.derived_de(_character(effets))
	detail = derived["detail"]
	for cle in NUMERIQUES:
		assert sum(t["val"] for t in detail[cle]["termes"]) == derived[cle], cle


def test_objets_portes_nommes_sur_les_derivees_qu_ils_touchent():
	detail = fiche.derived_de(_character())["detail"]
	noms = lambda cle: {s["nom"]: s["delta"] for s in detail[cle]["sources"]}
	assert noms("pa") == {"Casque de fer": 3}
	assert noms("pv_max") == {"Casque de fer": 4}
	assert noms("cc") == noms("cc_lourde") == {"Épée longue": 5}
	assert noms("initiative") == {"Épée longue": 2}
	assert noms("degats_cc") == {"Épée longue": "+1D6+1"}
	assert noms("defense_physique") == {"Anneau d'esquive": 2}
	assert noms("regen_pv_tour") == {"Anneau d'esquive": 1}
	assert noms("pm_def") == {}


def test_caracteristique_modifiee_rappelee():
	detail = fiche.derived_de(_character())["detail"]
	# Le casque donne +2 R : la ligne PV max le rappelle, la défense magique (Vol/Int) non.
	assert detail["pv_max"]["caracts"] == [{"code": "R", "base": 30, "total": 32}]
	assert detail["pm_def"]["caracts"] == []


def test_effet_domine_dit_inactif():
	effets = [{"nom": "Souplesse", "icon": "🧪", "esquive": 3, "restants": 2},
			  {"nom": "Agilité féline", "icon": "🐈", "esquive": 5, "restants": 2}]
	detail = fiche.derived_de(_character(effets, slots={}))["detail"]
	actifs = {s["nom"]: s["actif"] for s in detail["defense_physique"]["sources"]}
	assert actifs == {"Souplesse": False, "Agilité féline": True}


def test_charge_max_reste_brute_malgre_un_bonus_de_force():
	effets = [{"nom": "Potion de force", "icon": "🧪", "buffs": {"F": 10}, "restants": 3}]
	derived = fiche.derived_de(_character(effets, slots={}))
	assert derived["detail"]["charge_max"]["termes"][0]["lib"].startswith("F 30 ")
