"""Lot 2 de l'IA (Auteur, 09/12) : attaques d'opportunité, dos à dos, maillon faible."""
from models import character_stats
from utils import combat as combat_mod
from utils import ia_monstre


def _monstre(mid="monstre_0", x=3, y=3, **extra):
	m = {"id": mid, "nom": "Loup", "vivant": True, "currentPV": 30, "pv_max": 30,
		 "pos": {"x": x, "y": y}, "cap": "bas", "tags": [], "detecte": True,
		 "attaques": 0, "actions_max": 3, "actions_restantes": 3, "deplacement": 3,
		 "cells_moved": 0, "int": 10}
	m.update(extra)
	return m


def _joueur(jid="joueur_0", x=3, y=4, **extra):
	j = {"id": jid, "nom": "Zora", "currentPV": 50, "pv_max": 50, "pos": {"x": x, "y": y},
		 "facing": 0, "attaques": 0, "actions_max": 3, "actions_restantes": 3,
		 "deplacement": 4, "cells_moved": 0, "ag": 50}
	j.update(extra)
	return j


def _combat(monstres, joueurs, w=8, h=8):
	return {"tour": 1, "log": [], "status": "active", "joueurs": joueurs, "monstres": monstres,
			"grid": {"dims": {"x": w, "y": h}, "cells": [[1] * w for _ in range(h)], "nav": {}}}


CELLS = [[1] * 8 for _ in range(8)]


# ── Attaques d'opportunité ───────────────────────────────────────────────────────

def test_quitter_le_contact_d_un_monstre_qui_fait_face_donne_un_coup(monkeypatch):
	coups = []
	monkeypatch.setattr(combat_mod, "_do_attack_on",
						lambda c, a, d, p=None: (coups.append((a["id"], d["id"])),
												 a.__setitem__("attaques", a["attaques"] + 1)))
	m, j = _monstre(), _joueur()
	c = _combat([m], [j])
	avant = combat_mod._instantane_pas(j)
	j["pos"] = {"x": 3, "y": 6}                      # deux cases plus bas : hors contact
	combat_mod._opportunites_au_pas(c, j, avant, CELLS)
	assert coups == [("monstre_0", "joueur_0")]
	assert m["attaques"] == 0                        # coup GRATUIT : action rendue
	assert m["opportunite_tour"] == 1
	# Une fois par tour de combat.
	j["pos"] = {"x": 3, "y": 4}
	avant = combat_mod._instantane_pas(j)
	j["pos"] = {"x": 3, "y": 6}
	combat_mod._opportunites_au_pas(c, j, avant, CELLS)
	assert len(coups) == 1


def test_rester_au_contact_ne_donne_rien(monkeypatch):
	coups = []
	monkeypatch.setattr(combat_mod, "_do_attack_on", lambda *a, **k: coups.append(a))
	m, j = _monstre(), _joueur()
	c = _combat([m], [j])
	avant = combat_mod._instantane_pas(j)
	j["pos"] = {"x": 4, "y": 4}                      # glisse sur le côté, toujours au contact
	combat_mod._opportunites_au_pas(c, j, avant, CELLS)
	assert coups == []


def test_pas_d_ouverture_dans_son_dos_ni_hors_jeu():
	j = _joueur()
	avant = combat_mod._instantane_pas(j)
	c = _combat([], [j])
	assert combat_mod.profil_opportunite(c, _monstre(cap="haut"), avant, CELLS) is None  # dos
	assert combat_mod.profil_opportunite(c, _monstre(), avant, CELLS) is not None
	assert combat_mod.profil_opportunite(c, _monstre(incantation={"sort_id": "x"}), avant, CELLS) is None
	assert combat_mod.profil_opportunite(
		c, _monstre(effets_actifs=[{"source_id": "s", "sommeil": 1, "restants": 2}]), avant, CELLS) is None
	assert combat_mod.profil_opportunite(c, _monstre(opportunite_tour=1), avant, CELLS) is None
	assert combat_mod.profil_opportunite(c, _monstre(cache=True), avant, CELLS) is None
	furtif = combat_mod._instantane_pas(_joueur(furtif=True))
	assert combat_mod.profil_opportunite(c, _monstre(detecte=False), furtif, CELLS) is None


def test_une_arme_a_distance_ne_punit_pas():
	arc = {"mode": "tir", "toucher": "cd", "degats": "degats_cd", "portee": 6, "ranged": True}
	m = _monstre(attaque_profils=[arc], slots={"main_droite": "item:Arc"})
	c = _combat([m], [_joueur()])
	assert combat_mod.profil_opportunite(c, m, combat_mod._instantane_pas(_joueur()), CELLS) is None


def test_variable_de_monde_coupe_la_regle(monkeypatch):
	coups = []
	monkeypatch.setattr(combat_mod, "_do_attack_on", lambda *a, **k: coups.append(a))
	monkeypatch.setattr(character_stats, "ATTAQUE_OPPORTUNITE", 0)
	m, j = _monstre(), _joueur()
	c = _combat([m], [j])
	avant = combat_mod._instantane_pas(j)
	j["pos"] = {"x": 3, "y": 6}
	combat_mod._opportunites_au_pas(c, j, avant, CELLS)
	assert coups == []


def test_le_monstre_qui_rompt_est_puni_par_le_joueur(monkeypatch):
	frappes = []
	monkeypatch.setattr(combat_mod, "_frapper_monstre",
						lambda c, a, m, p: (frappes.append((a["id"], m["id"])), ({"hit": True}, {"fumble": False}))[1])
	j = _joueur(facing=0)                            # regarde vers le haut (Nord)
	m = _monstre(x=3, y=3)                           # juste devant lui
	c = _combat([m], [j])
	avant = combat_mod._instantane_pas(m)
	m["pos"] = {"x": 3, "y": 1}
	combat_mod._opportunites_au_pas(c, m, avant, CELLS)
	assert frappes == [("joueur_0", "monstre_0")]
	# Un joueur furtif ne se trahit pas pour un coup gratuit.
	frappes.clear()
	j2 = _joueur(furtif=True)
	m2 = _monstre(x=3, y=3)
	c2 = _combat([m2], [j2])
	avant = combat_mod._instantane_pas(m2)
	m2["pos"] = {"x": 3, "y": 1}
	combat_mod._opportunites_au_pas(c2, m2, avant, CELLS)
	assert frappes == []


# ── Dos à dos ────────────────────────────────────────────────────────────────

def test_frappe_de_l_ombre_met_le_groupe_en_herisson(monkeypatch):
	monkeypatch.setattr(character_stats, "HERISSON_TOURS", 2)
	a, b = _monstre("monstre_0"), _monstre("monstre_1", x=5, y=5)
	mort = _monstre("monstre_2", vivant=False)
	c = _combat([a, b, mort], [_joueur()])
	combat_mod._marquer_agression(a, _joueur(), c, furtif=True)
	assert a["herisson"] == b["herisson"] == 2 and "herisson" not in mort
	assert sum("dos à dos" in e["texte"] for e in c["log"]) == 1
	# Une frappe à découvert n'alerte personne.
	c2 = _combat([_monstre()], [_joueur()])
	combat_mod._marquer_agression(c2["monstres"][0], _joueur(), c2, furtif=False)
	assert "herisson" not in c2["monstres"][0]


def test_en_herisson_il_n_a_plus_de_dos():
	derriere = _joueur(x=3, y=1)                     # le loup regarde vers le bas
	m = _monstre(cap="bas")
	assert combat_mod._dans_le_dos(m, derriere) is True
	m["herisson"] = 1
	assert combat_mod._dans_le_dos(m, derriere) is False
	assert combat_mod.sous_le_regard(None, m, derriere) is True   # on ne disparaît plus derrière lui


def test_le_herisson_s_use_a_la_fin_de_ses_tours(monkeypatch):
	monkeypatch.setattr(combat_mod, "_jouer_tour_monstre", lambda c, m, g: None)
	m = _monstre(herisson=2)
	c = _combat([m], [_joueur()])
	combat_mod._run_monster_turn(c, m, c["grid"])
	assert m["herisson"] == 1
	combat_mod._run_monster_turn(c, m, c["grid"])
	assert "herisson" not in m


# ── Maillon faible ───────────────────────────────────────────────────────────────

def _cands():
	proche = _joueur("joueur_0", x=3, y=4)
	blesse = _joueur("joueur_1", x=4, y=4, currentPV=10)
	soigneur = _joueur("joueur_2", x=2, y=4, soigneur=True)
	mage = _joueur("joueur_3", x=2, y=2, incantation={"sort_id": "sort:x"})
	return proche, blesse, soigneur, mage


def test_maillon_faible_incantation_puis_soigneur_puis_blesse():
	m = _monstre()
	proche, blesse, soigneur, mage = _cands()
	dist = lambda j: combat_mod._cheby(m, j)
	tous = lambda j: True
	choix = lambda cands: ia_monstre.choisir_cible({}, m, cands, dist, tous, maillon_faible=True)
	assert choix([proche, blesse, soigneur, mage]) is mage
	assert choix([proche, blesse, soigneur]) is soigneur
	assert choix([proche, blesse]) is blesse
	# Hors d'atteinte ce tour : le plus proche.
	loin = ia_monstre.choisir_cible({}, m, [proche, mage], dist, lambda j: j is proche,
									maillon_faible=True)
	assert loin is proche


def test_seul_un_monstre_malin_a_l_ia_par_defaut_est_tacticien():
	assert ia_monstre.tacticien({"cible": "proche"}, {"int": 40}, 40)
	assert not ia_monstre.tacticien({"cible": "proche"}, {"int": 39}, 40)
	assert not ia_monstre.tacticien({"cible": "berserker"}, {"int": 90}, 40)
	assert not ia_monstre.tacticien({"cible": "proche"}, {"int": 90}, 0)


def test_cible_joueur_branche_le_maillon_faible(monkeypatch):
	monkeypatch.setattr(character_stats, "MAILLON_FAIBLE_INT", 40)
	proche, blesse, soigneur, mage = _cands()
	malin = _monstre(int=60)
	c = _combat([malin], [proche, blesse, soigneur, mage])
	assert combat_mod._cible_joueur(c, malin) is mage
	bete = _monstre(int=5)
	c2 = _combat([bete], [proche, blesse, soigneur, mage])
	assert combat_mod._cible_joueur(c2, bete) is proche


def test_soigneur_au_snapshot(monkeypatch):
	from utils import competences, sorts
	monkeypatch.setattr(sorts, "sorts_connus_docs", lambda ch, g: [{"effets": {"pv": 12}}])
	monkeypatch.setattr(competences, "competences_connues_docs", lambda ch, g: [])
	assert combat_mod._est_soigneur({}) is True
	monkeypatch.setattr(sorts, "sorts_connus_docs", lambda ch, g: [{"effets": {"degats": "1D6"}}])
	assert combat_mod._est_soigneur({}) is False
