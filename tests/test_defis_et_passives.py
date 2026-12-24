# tests/test_defis_et_passives.py
#
# Défis RÉSISTIBLES (`provocation_resistible` / `provocation_malus`), LUTTE, ÉCHO, et les trois
# passives de combat : lame venimeuse, vengeance, fureur du blessé.

import pytest

from utils import capacites_monstre, combat as combat_mod, competences, sorts as sorts_util
from utils.combat import _run_monster_turn, get_combat_grid, resolve_action
from _fixtures_magie import combat, joueur, monstre, sort, textes


def _d100(monkeypatch, *valeurs):
	"""Les d100 successifs (le dernier se répète) ; tout autre dé fait 2."""
	file = list(valeurs)
	monkeypatch.setattr(combat_mod.random, "randint", lambda a, b: (
		(file.pop(0) if len(file) > 1 else file[0]) if b == 100 else 2))


def _entree(m, cle):
	return next((e for e in m.get("effets_actifs") or [] if e.get(cle)), None)


def _defi(malus=0, **effets):
	return sort(cout_pm=5, cible="ennemi", portee=8, nom="Défi", effets={
		"provocation": 1, "provocation_resistible": 1, "provocation_malus": malus, "duree": 2, **effets})


# ── Défis ────────────────────────────────────────────────────────────────────────

def test_seuil_volonte_contre_charisme_et_malus():
	j, m = joueur(), monstre()
	cha = combat_mod.caracts_effectives(j)["Cha"]
	vol = combat_mod.caracts_effectives(m)["Vol"]
	base = combat_mod.seuil_resistance_provocation(j, m, 0)
	assert base == combat_mod.RESISTANCE_PROVOCATION_BASE + (vol - cha) // 2
	assert combat_mod.seuil_resistance_provocation(j, m, 15) == base - 15
	assert combat_mod.seuil_resistance_provocation(j, m, 500) == 5


def test_defi_pur_la_resistance_est_le_seul_jet(monkeypatch):
	m = monstre()
	doc = combat([joueur()], [m])
	_d100(monkeypatch, 99)   # échec critique au toucher s'il était jeté ; ici : résistance ratée
	resolve_action(doc, "sort", cible_id=m["id"], sort=_defi())
	assert _entree(m, "provocation")


def test_defi_resiste_ne_provoque_pas(monkeypatch):
	m = monstre()
	doc = combat([joueur()], [m])
	_d100(monkeypatch, 10)
	resolve_action(doc, "sort", cible_id=m["id"], sort=_defi())
	assert not _entree(m, "provocation")
	assert any("sang-froid" in t for t in textes(doc))


def test_le_malus_fait_ceder_au_meme_jet(monkeypatch):
	m = monstre()
	doc = combat([joueur()], [m])
	_d100(monkeypatch, combat_mod.seuil_resistance_provocation(doc["joueurs"][0], m, 0))
	resolve_action(doc, "sort", cible_id=m["id"], sort=_defi(malus=1))
	assert _entree(m, "provocation")


def test_resister_garde_les_degats_et_le_poison_mais_ni_etat_mental(monkeypatch):
	m = monstre()
	doc = combat([joueur()], [m])
	_d100(monkeypatch, 50, 1)   # touche, puis résiste
	resolve_action(doc, "sort", cible_id=m["id"],
				   sort=_defi(degats="1D6", regen_pv=-3, silence=1))
	assert any("2 dégâts" in t for t in textes(doc)) and _entree(m, "regen_pv")
	assert not _entree(m, "provocation") and not _entree(m, "silence")


def test_une_provocation_ordinaire_ne_se_resiste_pas(monkeypatch):
	m = monstre()
	doc = combat([joueur()], [m])
	_d100(monkeypatch, 50, 1)
	resolve_action(doc, "sort", cible_id=m["id"], sort=sort(
		cout_pm=5, cible="ennemi", portee=8, effets={"provocation": 1, "duree": 2}))
	assert _entree(m, "provocation")


# ── Journal d'un sort à dégâts (la ligne « prend » ne le remplace pas) ───────────

def test_un_sort_a_degats_annonce_ses_degats(monkeypatch):
	m = monstre()
	doc = combat([joueur()], [m])
	_d100(monkeypatch, 50)
	resolve_action(doc, "sort", cible_id=m["id"],
				   sort=sort(cout_pm=5, cible="ennemi", portee=8, effets={"degats": "2D6"}))
	perdus = m["pv_max"] - m["currentPV"]
	assert perdus and any(f"{perdus}" in t and "dégâts" in t for t in textes(doc))


# ── Lutte ────────────────────────────────────────────────────────────────────────

def _etreint(monkeypatch, **m_extra):
	j, m = joueur(x=3, y=5), monstre(x=4, y=5, **m_extra)
	doc = combat([j], [m])
	_d100(monkeypatch, 50)
	resolve_action(doc, "sort", cible_id=m["id"], sort=sort(
		cout_pm=5, cible="ennemi", portee=1, effets={"degats": "1D6", "lutte": 1, "duree": 3}))
	return doc, j, m


def test_lutte_immobilise_les_deux_corps(monkeypatch):
	doc, j, m = _etreint(monkeypatch)
	assert _entree(m, "lutte")["etreint_par"] == j["id"]
	assert "bras-le-corps" in resolve_action(doc, "deplacer", dx=0, dy=1)["error"]
	doc["acteur_courant_index"] = 1
	_run_monster_turn(doc, m, get_combat_grid(doc))
	assert (m["pos"]["x"], m["pos"]["y"]) == (4, 5)
	doc["acteur_courant_index"], m["actions_restantes"], j["furtif"] = 1, 0, False
	_run_monster_turn(doc, m, get_combat_grid(doc))
	assert (m["pos"]["x"], m["pos"]["y"]) == (4, 5)


def test_lutte_rompue_quand_ils_ne_se_touchent_plus_et_sans_prise_sur_un_grand(monkeypatch):
	doc, j, m = _etreint(monkeypatch)
	m["pos"]["x"] = 7
	assert combat_mod._etreinte(doc, j) is None
	_doc, _j, grand = _etreint(monkeypatch, jeton={"largeur": 2, "profondeur": 2, "forme": "ellipse"})
	assert not _entree(grand, "lutte")


# ── Écho ─────────────────────────────────────────────────────────────────────────

ECHO = {"effets": {"echo": 1}, "cible": "ennemi", "portee": 6, "nom": "Écho"}


def test_echo_sans_rien_de_subi_est_refuse():
	j = joueur()
	doc = combat([j], [monstre()])
	pm = j["currentPM"]
	assert resolve_action(doc, "sort", cible_id="monstre_0", sort=sort(cout_pm=7, **ECHO)).get("error")
	assert j["currentPM"] == pm


def test_echo_rejoue_la_capacite_subie_a_son_propre_prix(monkeypatch):
	subie = {"_id": "sort:souffle", "type": "sort", "nom": "Souffle", "magie": "Élémentaire",
			 "cout_pm": 40, "cible": "ennemi", "portee": 2, "jet": "magique",
			 "effets": {"degats": "1D6+{Int/10}", "saut": 3}}
	monkeypatch.setattr(combat_mod, "get_doc", lambda i: subie if i == subie["_id"] else None)
	_d100(monkeypatch, 50)
	j, m = joueur(derniere_capacite_subie="sort:souffle"), monstre()
	doc = combat([j], [m])
	pm = j["currentPM"]
	res = resolve_action(doc, "sort", cible_id=m["id"], sort=sort(cout_pm=7, **ECHO))
	assert not res.get("error"), res
	assert j["currentPM"] == pm - 7 and m["currentPV"] < m["pv_max"]
	assert any("Écho : Souffle" in t for t in textes(doc))


def test_lutte_et_echo_hors_de_portee_des_monstres():
	for cle in ("lutte", "echo"):
		assert cle in capacites_monstre.EFFETS_HORS_IA and cle in capacites_monstre.EFFETS_HORS_POUVOIR


# ── Passives ─────────────────────────────────────────────────────────────────────

def _passive(effets):
	return {"_id": "competence:p", "type": "competence", "vocation": "assassin", "niveau": 1,
			"mode": "passive", "nom": "P", "effets": effets}


@pytest.mark.parametrize("cle, valeur", [("venin_arme", 4), ("vengeance", 3), ("fureur", {"F": 8})])
def test_passive_agregee_seulement_si_acquise(cle, valeur):
	docs = {"competence:p": _passive({cle: valeur})}
	perso = {"voc": "assassin", "vocations_niveaux": {"assassin": 1}, "competences_connues": ["competence:p"]}
	assert competences.bonus_passifs(perso, docs.get)[cle] == valeur
	assert cle not in competences.bonus_passifs(dict(perso, competences_connues=[]), docs.get)


def test_lame_venimeuse_empoisonne_a_chaque_coup_sans_cumul(monkeypatch):
	j, m = joueur(x=3, y=5, venin_arme=4), monstre(x=4, y=5)
	doc = combat([j], [m])
	_d100(monkeypatch, 50)
	for _ in range(2):
		j["actions_restantes"] = 3
		resolve_action(doc, "attaquer", cible_id=m["id"], mode="cac")
	poisons = [e for e in m["effets_actifs"] if e.get("regen_pv")]
	assert [e["regen_pv"] for e in poisons] == [-4]


def test_vengeance_une_fois_par_round_sur_le_monstre_qui_abat():
	v, a, b = joueur(0, vengeance=3), joueur(1, nom="Ali"), joueur(2, nom="Bea")
	m = monstre()
	doc = combat([v, a, b], [m])
	for tombe in (a, b):
		combat_mod._venger(doc, tombe, m)
	perdus = m["pv_max"] - m["currentPV"]
	assert 3 <= perdus <= 18
	combat_mod._venger(doc, a, {"id": "poison"})
	doc["tour"] += 1
	combat_mod._venger(doc, v, m)
	assert m["pv_max"] - m["currentPV"] == perdus, "ni pour soi, ni contre un poison"


def test_fureur_sous_30_pour_cent_et_retiree_au_dessus():
	j = joueur(fureur={"F": 8})
	doc = combat([j])
	base = combat_mod.caracts_effectives(j)["F"]
	for pv, attendu in ((31, base), (30, base + 8), (60, base)):
		j["currentPV"] = pv
		combat_mod._recalculer_auras(doc)
		assert combat_mod.caracts_effectives(j)["F"] == attendu, pv


def test_cles_neuves_survivent_a_la_normalisation():
	eff = sorts_util._bonus_dict({"provocation_malus": 15, "lutte": 2, "echo": 1, "fureur": {"F": 0}})
	assert (eff["provocation_malus"], eff["lutte"], eff["echo"], eff["fureur"]) == (15, 1, 1, {})
