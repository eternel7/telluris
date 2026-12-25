# tests/test_critique_arme.py
#
# Critique PROPRE d'une arme (Auteur, 25/12/2026) : `bonus_crit` élargit la fenêtre de réussite
# critique, `bonus_crit_degats` relève le multiplicateur ; seule l'arme qui frappe en profite. Puis
# le générateur d'échange toucher → critique (dev/critiques_table.py, dev/gen_critiques_armes.py).

import os
import sys

import pytest

from models import character_stats
from utils import combat, fabrication, simulateur

from tests.test_combat_groupe import joueur_snap, monstre_snap, combat_doc, db   # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))
import critiques_table as table  # noqa: E402
import gen_critiques_armes as gen  # noqa: E402
import gen_fabrication_matieres as gfm  # noqa: E402

BASE = character_stats.CRIT_REUSSITE_MAX


def _force_roll(monkeypatch, valeur):
	monkeypatch.setattr(combat.random, "randint", lambda a, b: valeur if b == 100 else b)


def _profil(**crit):
	return {"mode": "cac", "portee": 1, "ranged": False, "toucher": "cc", "degats": "degats_cc",
			"label": "Arme", **crit}


# ── Moteur ───────────────────────────────────────────────────────────────────────

def test_la_fenetre_de_l_arme_s_ajoute_a_celle_de_la_chance(monkeypatch):
	monkeypatch.setattr(character_stats, "CRIT_CHANCE_DIVISEUR", 10)
	arme = {"bonus_crit": 3}
	assert combat._seuils_critiques({}, {}, arme) == (BASE + 3, character_stats.CRIT_ECHEC_MIN)
	assert combat._seuils_critiques({"ch": 40}, {"ch": 20}, arme)[0] == BASE + 2 + 3
	_force_roll(monkeypatch, BASE + 3)
	assert combat._resoudre_jet({}, {}, 50, arme=arme)["critique"]
	assert not combat._resoudre_jet({}, {}, 50)["critique"]


def test_la_fenetre_ne_mord_jamais_sur_l_echec_critique():
	ok, ko = combat._seuils_critiques({}, {}, {"bonus_crit": 500})
	assert ok == ko - 1


def test_la_puissance_ne_vaut_que_sur_une_vraie_reussite_critique(monkeypatch):
	arme = {"bonus_crit_degats": 50}
	_force_roll(monkeypatch, 1)
	assert combat._resoudre_jet({}, {}, 50, arme=arme)["mult_degats"] == 2.5
	sournois = combat._resoudre_jet({}, {}, 50, furtif=True, arme=arme)
	assert sournois["mult_degats"] == 4.5
	assert combat.libelle_sournois(sournois) == "ATTAQUE SOURNOISE CRITIQUE"
	_force_roll(monkeypatch, 40)   # touche furtive ordinaire : critique automatique, sans la puissance
	assert combat._resoudre_jet({}, {}, 50, furtif=True, arme=arme)["mult_degats"] == 2


def test_un_coup_joue_reste_entier(db, monkeypatch):   # noqa: F811
	"""1D5 max = 5, ×2,5 = 12,5 → 12, puis PA 3 → 9."""
	_force_roll(monkeypatch, 1)
	j = joueur_snap("joueur_0", "character:u_1", x=0, y=0, cc=50, degats_cc="1D5")
	j["attaque_profils"] = [_profil(bonus_crit_degats=50)]
	m = monstre_snap(x=1, y=0, pa=3, currentPV=100, pv_max=100)
	res = combat.resolve_action(combat_doc([j], [m]), "attaquer", cible_id="monstre_0")
	assert res["critique"] and res["dmg"] == 9 and isinstance(res["dmg"], int)


def test_deux_armes_chacune_son_critique():
	coup = {"toucher": "cc", "portee": 1, "bonus_cc": 0, "des": "1D4", "plat": 0, "typologie": "legere"}
	profil = _profil(bonus_crit_degats=50, coups=[
		dict(coup, slot="main_droite", label="Masse", bonus_crit_degats=50),
		dict(coup, slot="main_gauche", label="Dague", bonus_crit=3)])
	droite, gauche = [c[0] for c in combat.coups_du_profil({"cc": 50, "degats_cc": "1D6+1D4+1D4"}, profil)]
	assert droite.get("bonus_crit_degats") == 50 and "bonus_crit" not in droite
	assert gauche.get("bonus_crit") == 3 and "bonus_crit_degats" not in gauche


def test_une_competence_martiale_emprunte_le_critique_un_sort_non():
	j = {"cc": 50, "degats_cc": "1D6", "attaque_profils": [_profil(bonus_crit=3)]}
	effets = {"degats": "1D6"}
	assert combat.arme_de_capacite(j, {"jet": "cc"}, effets, "cc", "competence")["bonus_crit"] == 3
	assert combat.arme_de_capacite(j, {"jet": "cc"}, effets, "cc", "sort") is None
	assert combat.arme_de_capacite(j, {"jet": "magique"}, effets, "magique", "competence") is None
	assert combat.arme_de_capacite(j, {"jet": "cc"}, {}, "cc", "competence") is None


def test_l_item_pose_son_critique_sur_le_profil(monkeypatch):
	docs = {"item:d": {"_id": "item:d", "nom": "Dague", "categorie": "arme", "tags": ["cac", "legere"],
					   "bonus_crit": 3, "bonus_crit_degats": 20},
			"item:g": {"_id": "item:g", "categorie": "armure", "bonus_crit": 9}}
	monkeypatch.setattr(combat, "get_doc", docs.get)
	base = combat.BaseStats(v=4, f=40, r=40, ag=40, vol=30, int_=30, cha=30, ch=30)
	cac = combat._weapon_attacks({"slots": {"main_droite": "item:d", "mains": "item:g"}}, base)[0]
	assert (cac["bonus_crit"], cac["bonus_crit_degats"]) == (3, 20)
	nues = combat._weapon_attacks({"slots": {"mains": "item:g"}}, base)[0]
	assert not any(c in nues for c in combat.CLES_CRITIQUE)   # des gants n'en donnent pas


def test_le_score_du_simulateur_compte_le_critique_de_l_arme():
	att, cib = {"ch": 30}, {"ch": 30, "pa": 0}
	coup = {"notation": "1D9", "jet": "cc"}   # moyenne 5
	assert simulateur.gain_critique(att, cib, coup, 50) == 0
	# 2 points de fenêtre : 2 % des coups passent de ×1 à ×2.
	assert simulateur.gain_critique(att, cib, dict(coup, bonus_crit=2), 50) == pytest.approx(0.02 * 5)
	# +50 % sur la fenêtre de base.
	assert simulateur.gain_critique(att, cib, dict(coup, bonus_crit_degats=50), 50) == pytest.approx(
		BASE / 100 * 0.5 * 5)


# ── Sur-mesure ───────────────────────────────────────────────────────────────────

def test_une_matiere_donne_du_critique_a_une_arme_jamais_a_une_armure():
	croc = {"_id": "item:crocs", "fabrication": {"nom": "à crocs", "modificateurs": {"bonus_crit": 1}}}
	arme = {"_id": "item:a", "categorie": "arme", "bonus_crit": 3}
	assert fabrication.appliquer_modificateurs(arme, [(croc, 1)])["bonus_crit"] == 4
	armure = {"_id": "item:t", "categorie": "armure", "slots": ["torse"]}
	assert not fabrication.appliquer_modificateurs(armure, [(croc, 1)]).get("bonus_crit")
	assert not fabrication.change_la_piece(armure, croc)


# ── Échange toucher → critique ───────────────────────────────────────────────────

def _arme(slug, tags, **champs):
	return {"_id": "item:" + slug, "type": "item", "categorie": "arme", "tags": tags, **champs}


def test_la_fenetre_se_paie_avec_le_toucher_possede():
	cede, fenetre, _p = table.BAREME["lame_courte"]
	riche = table.convertir_arme(_arme("x", ["cac", "tranchant", "legere"], bonus_cc=cede + 1))
	assert riche["bonus_cc"] == 1 and riche["bonus_crit"] == fenetre
	pauvre = table.convertir_arme(_arme("x", ["cac", "tranchant", "legere"], bonus_cc=2))
	assert "bonus_cc" not in pauvre and 0 < pauvre["bonus_crit"] < fenetre
	sans = _arme("x", ["cac", "tranchant", "legere"])
	assert table.convertir_arme(sans) is sans


def test_la_puissance_rend_l_arme_lourde_imprecise():
	cede, _f, puissance = table.BAREME["masse_lourde"]
	neuf = table.convertir_arme(_arme("x", ["cac", "lourde"]))
	assert neuf["bonus_cc"] == -cede and neuf["bonus_crit_degats"] == puissance
	assert table.convertir_arme(neuf) is neuf   # jamais deux fois


def test_un_arc_paie_en_precision_a_distance():
	neuf = table.convertir_arme(_arme("x", ["tir"], sous_categorie="arc", bonus_cd=8))
	assert neuf["bonus_cd"] == 8 - table.BAREME["arc"][0] and "bonus_cc" not in neuf


def test_familles_et_exceptions_coherentes():
	assert set(table.FAMILLES.values()) <= set(table.BAREME)
	for cede, fenetre, puissance in list(table.BAREME.values()) + list(table.EXCEPTIONS.values()):
		assert bool(cede) == bool(fenetre or puissance)   # rien n'est gratuit


def test_griffes_poings_et_score_des_matieres_inchange():
	for item_id, mods in (("item:x_patte", {"bonus_cc": 2}), ("item:x_bras_morceau", {"bonus_cc": 2})):
		neuf = table.convertir_matiere(item_id, mods)
		assert neuf != mods and gfm.score_matiere(neuf) == pytest.approx(gfm.score_matiere(mods))
	assert "bonus_crit" in table.convertir_matiere("item:x_patte", {"bonus_cc": 1})
	assert "bonus_crit_degats" in table.convertir_matiere("item:x_bras", {"bonus_cc": 1})
	tete = {"bonus_cc": 1}
	assert table.convertir_matiere("item:x_tete", tete) is tete


def test_generateur_arme_matiere_variante_puis_relance_vide():
	docs = {d["_id"]: d for d in (
		_arme("x", ["cac", "tranchant", "legere"], bonus_cc=6),
		{"_id": "item:crocs", "type": "item", "categorie": "composant", "rarete": "commun",
		 "fabrication": {"nom": "à garde de crocs", "modificateurs": {"bonus_degats": 2, "bonus_cc": 1}}},
		# +2 de retouche à la main : l'écart survit.
		_arme("x_12345678", ["cac", "tranchant", "legere"], bonus_cc=9,
			  fabrication={"base_item": "item:x", "matieres": [{"item": "item:crocs", "quantite": 1}]}))}
	lot, avis = gen.generer(docs)
	assert set(lot) == set(docs) and not avis
	cede, fenetre, _p = table.BAREME["lame_courte"]
	variante = lot["item:x_12345678"]
	assert variante["bonus_cc"] == 9 - cede - 1 and variante["bonus_crit"] == fenetre + 1
	assert lot["item:crocs"]["fabrication"]["modificateurs"]["bonus_degats"] == 2
	assert gen.generer({**docs, **lot}) == ({}, [])


def test_variante_faconnee_entre_le_dump_et_l_import_rattrapee():
	base = table.convertir_arme(_arme("x", ["cac", "lourde"]))
	docs = {base["_id"]: base, "item:v": _arme("v", ["cac", "lourde"], fabrication={
		"base_item": "item:x", "matieres": []})}
	lot, _ = gen.generer(docs)
	assert lot["item:v"]["bonus_crit_degats"] == base["bonus_crit_degats"]


# ── Armes de tir et de jet : toucher sous CD (Auteur, 25/12/2026) ──────────────────────────

@pytest.mark.parametrize("tag", ["jet", "tir"])
def test_le_toucher_d_une_matiere_vaut_cd_a_distance(tag):
	mat = {"_id": "item:m", "fabrication": {"nom": "m", "modificateurs": {"bonus_cc": 2}}}
	jet = fabrication.appliquer_modificateurs(_arme("j", [tag], bonus_cd=1), [(mat, 1)])
	assert jet["bonus_cd"] == 3 and "bonus_cc" not in jet
	cac = fabrication.appliquer_modificateurs(_arme("c", ["cac", "legere"], bonus_cc=1), [(mat, 1)])
	assert cac["bonus_cc"] == 3 and "bonus_cd" not in cac


def test_le_cd_d_une_arme_de_melee_passe_en_cc_meme_deja_critique():
	cede, _f, _p = table.BAREME["lourde_tranchante"]
	tags = ["cac", "tranchant", "lourde"]
	neuf = table.convertir_arme(_arme("x", tags, bonus_cc=-1, bonus_cd=cede + 2))
	assert neuf["bonus_cc"] == 1 and "bonus_cd" not in neuf
	deja = table.convertir_arme(_arme("x", tags, bonus_cd=2, bonus_crit_degats=30))
	assert deja["bonus_cc"] == 2 and "bonus_cd" not in deja and deja["bonus_crit_degats"] == 30


@pytest.mark.parametrize("tag", ["jet", "tir"])
def test_variante_a_distance_en_base_son_toucher_passe_sous_cd(tag):
	docs = {d["_id"]: d for d in (
		_arme("j", [tag], sous_categorie="", bonus_cd=0),
		{"_id": "item:m", "type": "item", "categorie": "composant",
		 "fabrication": {"nom": "m", "modificateurs": {"bonus_cc": 2}}},
		_arme("v", [tag], bonus_cc=2, fabrication={
			"base_item": "item:j", "matieres": [{"item": "item:m", "quantite": 1}]}))}
	lot, _ = gen.generer(docs)
	assert lot["item:v"]["bonus_cd"] == 2 and "bonus_cc" not in lot["item:v"]
	assert gen.generer({**docs, **lot})[0] == {}
