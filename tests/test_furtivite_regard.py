"""Lot 1 de la furtivité (Auteur, 09/12) : méfiance cumulative et « pas d'oubli sous le
regard » — `combat.perdre_la_trace`, source unique du moteur et du simulateur."""
from models import character_stats
from utils import combat as combat_mod
from utils import simulateur


def _monstre(mid, x, y, **extra):
	m = {"id": mid, "nom": "Loup", "vivant": True, "pos": {"x": x, "y": y},
		 "vol": 50, "tags": [], "detecte": True}
	m.update(extra)
	return m


def _joueur(x, y, **extra):
	j = {"id": "joueur_0", "nom": "Zora", "vivant": True, "pos": {"x": x, "y": y},
		 "ag": 50, "furtivite_bonus": 0}
	j.update(extra)
	return j


def _combat(monstres, joueur, cells=None, w=7, h=7):
	return {"tour": 1, "log": [], "joueurs": [joueur], "monstres": monstres,
			"grid": {"dims": {"x": w, "y": h},
					 "cells": cells or [[1] * w for _ in range(h)], "nav": {}}}


# ── Sous le regard ───────────────────────────────────────────────────────────────

def test_un_monstre_qui_regarde_garde_la_trace():
	m = _monstre("monstre_0", 3, 2, cap="bas")           # regarde vers le bas
	j = _joueur(3, 5)
	c = _combat([m], j)
	combat_mod._activer_furtivite(c, j, 3)
	assert j["furtif"] is True
	assert m["detecte"] is True
	assert any("ne quitte pas" in e["texte"] for e in c["log"])


def test_dans_son_dos_la_trace_se_perd():
	m = _monstre("monstre_0", 3, 2, cap="haut")          # tourné vers le haut
	j = _joueur(3, 5)
	c = _combat([m], j)
	combat_mod._activer_furtivite(c, j, 3)
	assert m["detecte"] is False
	assert not any("ne quitte pas" in e["texte"] for e in c["log"])


def test_sur_le_cote_on_est_encore_vu():
	# Les cases directement à gauche/droite sont « devant » (même règle que la frappe).
	m = _monstre("monstre_0", 3, 3, cap="haut")
	j = _joueur(5, 3)
	assert combat_mod.sous_le_regard(None, m, j) is True


def test_un_mur_cache_aux_yeux():
	cells = [[1] * 7 for _ in range(7)]
	cells[4][3] = 0                                        # mur entre les deux
	m = _monstre("monstre_0", 3, 2, cap="bas")
	j = _joueur(3, 6)
	c = _combat([m], j, cells=cells)
	combat_mod._activer_furtivite(c, j, 3)
	assert m["detecte"] is False


def test_un_furtif_jamais_repere_n_a_pas_de_temoin():
	m = _monstre("monstre_0", 3, 2, cap="bas", detecte=False)
	j = _joueur(3, 5, furtif=True)
	assert combat_mod.sous_le_regard(None, m, j) is False
	assert combat_mod.perdre_la_trace(None, m, j) is True


def test_a_decouvert_le_monstre_voit_sans_jet():
	# Le joueur se bat à découvert : aucun jet de détection n'a jamais eu lieu (`detecte`
	# faux), mais le monstre qui le regarde le voit — il ne disparaît pas sous ses yeux.
	m = _monstre("monstre_0", 3, 2, cap="bas", detecte=False)
	j = _joueur(3, 5)
	c = _combat([m], j)
	combat_mod._activer_furtivite(c, j, 3)
	assert m["detecte"] is True
	assert any("ne quitte pas" in e["texte"] for e in c["log"])


def test_un_mort_ne_regarde_pas_et_n_apprend_rien():
	m = _monstre("monstre_0", 3, 2, cap="bas", vivant=False)
	j = _joueur(3, 5)
	combat_mod.perdre_la_trace(None, m, j)
	assert "ombres_vues" not in m


# ── Méfiance cumulative ──────────────────────────────────────────────────────────

def test_la_premiere_ombre_est_gratuite_puis_chaque_retour_coute(monkeypatch):
	monkeypatch.setattr(character_stats, "DETECTION_MEFIANCE_RETOUR", 10)
	monkeypatch.setattr(character_stats, "DETECTION_DISTANCE_FACTEUR", 0)
	m = _monstre("monstre_0", 3, 2, cap="haut", vol=60)
	j = _joueur(3, 5, ag=60)
	base = combat_mod._detection_threshold(m, j)          # 50 + 60 − 60
	assert base == 50
	for attendu in (50, 60, 70):
		combat_mod.perdre_la_trace(None, m, j)
		assert combat_mod._detection_threshold(m, j) == attendu
	assert m["ombres_vues"] == 3


def test_mefiance_bornee_a_95(monkeypatch):
	monkeypatch.setattr(character_stats, "DETECTION_MEFIANCE_RETOUR", 40)
	m = _monstre("monstre_0", 3, 2, ombres_vues=10, vol=60)
	assert combat_mod._detection_threshold(m, _joueur(3, 3, ag=60)) == 95


def test_mefiance_a_zero_rend_la_regle_d_avant(monkeypatch):
	monkeypatch.setattr(character_stats, "DETECTION_MEFIANCE_RETOUR", 0)
	m = _monstre("monstre_0", 3, 2, ombres_vues=5)
	assert combat_mod.mefiance_de(m) == 0


def test_entree_d_etage_compte_la_premiere_ombre():
	m = _monstre("monstre_0", 3, 2)
	c = _combat([m], _joueur(3, 5))
	combat_mod._entrer_en_furtivite(c)
	assert m["ombres_vues"] == 1 and combat_mod.mefiance_de(m) == 0


# ── Simulateur : même règle ──────────────────────────────────────────────────────

def _assassin():
	return {"nom": "Zora", "furtif": False, "actions_restantes": 1, "currentPM": 10,
			"pos": {"x": 0, "y": 0}, "ag": 50}


def _arsenal():
	return {"dissimulations": [{"source": {"cout_pm": 0}, "furtivite": 3,
								"compteur": "competences", "label": "Furtivité"}]}


def test_simulateur_ne_se_cache_pas_sous_les_yeux():
	adv = _monstre("m", 2, 0, detecte=True)                 # face à face en ligne droite
	assert simulateur._dissimulation_payable(_assassin(), _arsenal(), adv) is None


def test_simulateur_adversaire_de_dos_permet_la_dissimulation(monkeypatch):
	monkeypatch.setattr(combat_mod, "_refresh_actions", lambda a: None)
	monkeypatch.setattr(combat_mod, "_cout_pm_charge", lambda a, s: 0)
	adv = _monstre("m", 2, 0, detecte=True, cap="droite")   # l'assassin (x=0) est dans son dos
	acteur = _assassin()
	pseudo = {"tour": 1, "log": []}
	assert simulateur._se_dissimuler(acteur, adv, _arsenal(), pseudo) is True
	assert acteur["furtif"] is True and adv["ombres_vues"] == 1
