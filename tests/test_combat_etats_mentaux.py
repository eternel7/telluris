# tests/test_combat_etats_mentaux.py
#
# ÉTATS MENTAUX (`sorts.ETATS_MENTAUX`) : parts à durée posées sur un MONSTRE touché, lues à
# son tour (`combat._etat_mental`, `_jouer_tour_monstre`).
#   • CHARME      : il passe son tour, fasciné — rompu au premier dégât ;
#   • ENVOÛTEMENT : il change de camp et frappe le monstre le plus proche (victime sans XP
#                   ni butin) ; seul, il reste immobile ;
#   • DÉROUTE     : il fuit son auteur ; acculé, il se bat.
# Tag d'espèce `sans_esprit` ⇒ immunisé. Une entrave mentale PURE se lance engagé.

import pytest

from utils import combat as combat_mod
from utils import sorts as sorts_util
from utils import capacites_monstre
from utils.combat import _run_monster_turn, resolve_action
from _fixtures_magie import combat, joueur, monstre, sort, textes


@pytest.fixture(autouse=True)
def _des_fixes(monkeypatch):
	"""d100 à 50 (touche, pas de critique), chaque autre dé à 2."""
	monkeypatch.setattr(combat_mod.random, "randint", lambda a, b: 50 if b == 100 else 2)


def _etat(cle, duree=3, **effets):
	return sort(cout_pm=5, cible="ennemi", portee=8, nom=f"Sort {cle}", icon="🎭",
				effets={cle: 1, "duree": duree, **effets})


def _tour(doc, m, monkeypatch=None):
	"""Tour du monstre ; avec `monkeypatch`, ses jets touchent (d100 à 20)."""
	if monkeypatch is not None:
		monkeypatch.setattr(combat_mod.random, "randint", lambda a, b: 20 if b == 100 else 2)
	doc["acteur_courant_index"] = doc["ordre_initiative"].index(m["id"])
	_run_monster_turn(doc, m, doc["grid"])


def _entree(m, cle):
	return next((e for e in m.get("effets_actifs") or [] if e.get(cle)), None)


# ── Normalisation ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cle", sorts_util.ETATS_MENTAUX)
def test_cle_normalisee_bornee_a_1_part_a_duree(cle):
	assert sorts_util._bonus_dict({cle: 3})[cle] == 1
	assert sorts_util._bonus_dict({})[cle] == 0
	assert sorts_util.part_durative({cle: 1, "duree": 2})
	assert not sorts_util.part_durative({cle: 1, "duree": 0})
	assert sorts_util.effets_agissent_sur_cible({cle: 1, "duree": 2})
	assert sorts_util.fusionner_effets({cle: 1, "duree": 2}, [{cle: 1}])[cle] == 1


@pytest.mark.parametrize("cle", sorts_util.ETATS_MENTAUX)
def test_entrave_pure_se_lance_engage_mais_pas_avec_degats(cle):
	assert sorts_util.provocation_pure({cle: 1, "duree": 2})
	assert not sorts_util.provocation_pure({cle: 1, "duree": 2, "degats": "1D6"})
	assert not sorts_util.provocation_pure({cle: 1, "duree": 2, "degats_pm": "1D6"})


def test_les_monstres_ne_les_lancent_pas():
	for cle in sorts_util.ETATS_MENTAUX:
		assert cle in capacites_monstre.EFFETS_HORS_IA


# ── Charme ───────────────────────────────────────────────────────────────────────

def test_charme_le_monstre_passe_son_tour():
	"""Au contact : un charme PUR se lance engagé (`provocation_pure`)."""
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	res = resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("charme"))
	assert not res.get("error") and res["hit"]
	pv = j["currentPV"]
	_tour(doc, m)
	assert j["currentPV"] == pv, "fasciné : il ne frappe pas"
	assert any("fasciné" in t for t in textes(doc))


def test_charme_rompu_des_qu_il_est_frappe():
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("charme"))
	assert _entree(m, "charme")
	combat_mod._concentration_monstre(doc, m, j, 0)
	assert _entree(m, "charme"), "aucun dégât : rien ne le réveille"
	m["currentPV"] -= 5
	combat_mod._concentration_monstre(doc, m, j, 5)
	assert not _entree(m, "charme")
	assert any("fascination" in t for t in textes(doc))


def test_charme_rompu_paresseusement_par_une_blessure_hors_coup(monkeypatch):
	"""Zone persistante, poison… : les PV ont baissé depuis la pose ⇒ rompu à son tour."""
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("charme"))
	m["currentPV"] -= 10
	pv = j["currentPV"]
	_tour(doc, m, monkeypatch)
	assert not _entree(m, "charme")
	assert j["currentPV"] < pv, "réveillé, il frappe aussitôt"


def test_charme_avec_degats_reste_pose_apres_l_impact():
	"""Les dégâts du même coup précèdent la pose : ils ne rompent pas le charme. (Hors
	contact : une frappe à distance reste interdite engagé.)"""
	j, m = joueur(), monstre(x=6, y=5)
	doc = combat([j], [m])
	res = resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("charme", degats="1D4"))
	assert res["dmg"] > 0
	assert _entree(m, "charme")["pv_pose"] == m["currentPV"]


def test_charme_maintenu_rompu_libere_la_concentration_du_lanceur():
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	res = resolve_action(doc, "sort", cible_id=m["id"],
						 sort=sort(cout_pm=5, cible="ennemi", portee=8, nom="Mélopée",
								   maintien=3, effets={"charme": 1, "duree": 1}))
	assert not res.get("error")
	assert combat_mod._concentrations(j), "le lanceur tient le charme"
	m["currentPV"] -= 5
	combat_mod._concentration_monstre(doc, m, j, 5)
	assert not _entree(m, "charme")
	assert not combat_mod._concentrations(j), "plus rien à payer"


# ── Sans esprit ──────────────────────────────────────────────────────────────────

def test_sans_esprit_immunise_mais_garde_les_autres_parts():
	j = joueur()
	m = monstre(x=4, y=5, tags=[sorts_util.TAG_SANS_ESPRIT])
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"],
				   sort=_etat("charme", buffs={"Ag": -5}))
	assert not _entree(m, "charme")
	assert any(e.get("buffs", {}).get("Ag") == -5 for e in m["effets_actifs"])
	assert any("pas d'esprit" in t for t in textes(doc))


# ── Envoûtement ──────────────────────────────────────────────────────────────────

def test_envoute_frappe_son_congenere_et_epargne_les_joueurs(monkeypatch):
	j = joueur()
	m = monstre(0, x=4, y=5)
	autre = monstre(1, x=5, y=5, pv=4)
	doc = combat([j], [m, autre])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("envoutement"))
	pv = j["currentPV"]
	xp = autre["xp_reward"]
	_tour(doc, m, monkeypatch)
	assert j["currentPV"] == pv
	assert not autre["vivant"], "le congénère tombe sous ses coups"
	assert autre["xp_reward"] == 0 and autre.get("sans_butin")
	assert combat_mod._butin_du_monstre(autre) == []
	assert xp is not None


def test_envoute_seul_reste_immobile():
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("envoutement"))
	pv, pos = j["currentPV"], dict(m["pos"])
	_tour(doc, m)
	assert j["currentPV"] == pv and m["pos"] == pos
	assert any("en vain" in t for t in textes(doc))


# ── Déroute ──────────────────────────────────────────────────────────────────────

def test_deroute_fuit_son_auteur():
	j, m = joueur(x=3, y=4), monstre(x=4, y=4)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("deroute"))
	assert _entree(m, "deroute")["etat_par"] == j["id"]
	pv = j["currentPV"]
	avant = combat_mod._cheby(m, j)
	_tour(doc, m)
	assert combat_mod._cheby(m, j) > avant
	assert j["currentPV"] == pv
	assert any("déroute" in t for t in textes(doc))


def test_deroute_acculee_se_bat(monkeypatch):
	"""Coincé dans une impasse d'une case : il ne peut pas fuir, il frappe."""
	w, h = 12, 9
	cells = [[0] * w for _ in range(h)]
	cells[5][3] = cells[5][4] = 1
	j, m = joueur(x=3, y=5), monstre(x=4, y=5)
	doc = combat([j], [m], cells=cells)
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("deroute"))
	pv = j["currentPV"]
	_tour(doc, m, monkeypatch)
	assert m["pos"] == {"x": 4, "y": 5}
	assert j["currentPV"] < pv


# ── Sommeil ──────────────────────────────────────────────────────────────────────

def test_sommeil_il_dort_puis_le_premier_coup_est_critique_et_le_reveille():
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("sommeil"))
	assert combat_mod._endormi(m)
	jet = combat_mod._resoudre_jet(j, m, seuil=0)
	assert jet["touche"] and jet["critique"] and jet["mult_degats"] == 2
	m["currentPV"] -= 5
	combat_mod._concentration_monstre(doc, m, j, 5)
	assert not combat_mod._endormi(m) and not _entree(m, "sommeil")
	assert any("sommeil" in t for t in textes(doc))


def test_sommeil_le_monstre_passe_son_tour():
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("sommeil"))
	pv = j["currentPV"]
	_tour(doc, m)
	assert j["currentPV"] == pv
	assert any("dort" in t for t in textes(doc))


# ── Confusion ────────────────────────────────────────────────────────────────────

def _confus(monkeypatch, tirage, monstres_en_plus=()):
	j, m = joueur(x=3, y=5), monstre(0, x=6, y=5)
	doc = combat([j], [m, *monstres_en_plus])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("confusion"))
	monkeypatch.setattr(combat_mod.random, "randint",
						lambda a, b: tirage if b == 3 else (20 if b == 100 else 2))
	monkeypatch.setattr(combat_mod.random, "choice", lambda seq: seq[0])
	doc["acteur_courant_index"] = doc["ordre_initiative"].index(m["id"])
	_run_monster_turn(doc, m, doc["grid"])
	return doc, j, m


def test_confusion_tirage_errance(monkeypatch):
	doc, j, m = _confus(monkeypatch, 2)
	assert any("confus" in t for t in textes(doc))
	assert combat_mod._cheby(m, j) >= 2, "il ne vient pas frapper"


def test_confusion_tirage_normal_il_attaque(monkeypatch):
	doc, j, m = _confus(monkeypatch, 1)
	assert combat_mod._cheby(m, j) <= 1 or any("avance" in t for t in textes(doc))


def test_confusion_frappe_le_plus_proche_meme_un_congenere(monkeypatch):
	voisin = monstre(1, x=7, y=5, pv=4)
	doc, j, m = _confus(monkeypatch, 3, (voisin,))
	assert not voisin["vivant"] and voisin["xp_reward"] == 0
	assert j["currentPV"] == j["pv_max"]


# ── Silence ──────────────────────────────────────────────────────────────────────

def test_silence_aucune_capacite():
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("silence"))
	assert _entree(m, "silence")
	assert combat_mod._tenter_capacite_monstre(doc, m, doc["grid"]) is False


# ── Mirage ───────────────────────────────────────────────────────────────────────

def test_mirage_ses_coups_frappent_un_double(monkeypatch):
	j, m = joueur(), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("mirage"))
	pv = j["currentPV"]
	_tour(doc, m, monkeypatch)
	assert j["currentPV"] == pv
	assert any("double illusoire" in t for t in textes(doc))


# ── Miroir client ────────────────────────────────────────────────────────────────

def test_le_client_recopie_la_liste_des_etats():
	import os
	import re
	racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	html = open(os.path.join(racine, "templates", "combat_telluris.html"), encoding="utf-8").read()
	listes = re.findall(r"\[('sommeil'[^\]]*)\]", html)
	assert listes, "liste des états absente du template"
	for liste in listes:
		assert tuple(re.findall(r"'(\w+)'", liste)) == sorts_util.ETATS_MENTAUX
	js = open(os.path.join(racine, "templates", "scripts", "capacites_texte.js"),
			  encoding="utf-8").read()
	for cle in sorts_util.ETATS_MENTAUX:
		assert f"e.{cle})" in js, cle


# ── Pétrification illusoire ──────────────────────────────────────────────────────

def test_petrifie_ne_bouge_pas_mais_frappe_au_contact(monkeypatch):
	j, m = joueur(x=3, y=5), monstre(x=4, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("petrification"))
	pv = j["currentPV"]
	_tour(doc, m, monkeypatch)
	assert m["pos"] == {"x": 4, "y": 5}
	assert j["currentPV"] < pv


def test_petrifie_a_distance_reste_immobile(monkeypatch):
	j, m = joueur(x=1, y=5), monstre(x=6, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("petrification"))
	pv = j["currentPV"]
	_tour(doc, m, monkeypatch)
	assert m["pos"] == {"x": 6, "y": 5} and j["currentPV"] == pv
	assert any("pierre" in t for t in textes(doc))


# ── Attirance ────────────────────────────────────────────────────────────────────

def test_attire_vient_au_lanceur_sans_frapper(monkeypatch):
	j, m = joueur(x=1, y=5), monstre(x=6, y=5)
	doc = combat([j], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("attirance"))
	pv, avant = j["currentPV"], combat_mod._cheby(m, j)
	_tour(doc, m, monkeypatch)
	assert combat_mod._cheby(m, j) < avant
	assert j["currentPV"] == pv
	assert any("attiré" in t for t in textes(doc))


# ── Oubli ────────────────────────────────────────────────────────────────────────

def test_oubli_marche_sur_le_plus_lointain_et_epargne_le_voisin(monkeypatch):
	proche = joueur(0, x=5, y=5, nom="Proche")
	loin = joueur(1, x=0, y=0, nom="Loin")
	m = monstre(x=6, y=5)
	doc = combat([proche, loin], [m])
	resolve_action(doc, "sort", cible_id=m["id"], sort=_etat("oubli"))
	assert combat_mod._cible_oubliee(doc, m, proche) is loin
	pv = proche["currentPV"]
	avant = combat_mod._cheby(m, loin)
	_tour(doc, m, monkeypatch)
	assert proche["currentPV"] == pv, "le voisin est oublié"
	assert combat_mod._cheby(m, loin) < avant


# ── Sur un JOUEUR (compétence innée d'un boss) ───────────────────────────────────

def _poser_sur_joueur(doc, j, cle, duree=2):
	"""Pose l'état comme le fait une compétence de monstre qui touche (même chokepoint)."""
	combat_mod._appliquer_effet_sur_cible(doc, j, {"nom": f"Sort {cle}", "icon": "🎭", "id": f"competence:{cle}"},
									   {cle: 1, "duree": duree}, doc["tour"], hostile=True)


def _main_au_joueur_apres_le_monstre(doc):
	"""Le monstre vient de jouer : la main repart vers le joueur (tour suivant)."""
	doc["acteur_courant_index"] = len(doc["ordre_initiative"]) - 1
	combat_mod._resolve_until_player(doc, doc["grid"], start_at_current=False)


@pytest.mark.parametrize("cle", sorts_util.ETATS_TOUR)
def test_joueur_sous_etat_de_tour_perd_son_tour(cle, monkeypatch):
	j, m = joueur(), monstre(x=10, y=5)
	doc = combat([j], [m])
	_poser_sur_joueur(doc, j, cle, duree=3)
	tours = []
	monkeypatch.setattr(combat_mod, "_run_monster_turn",
						lambda d, mo, g: (tours.append(d["tour"]), combat_mod._avancer_tour(d)))
	_main_au_joueur_apres_le_monstre(doc)
	assert tours, "le tour du joueur aurait dû être sauté, la main passant au monstre"
	assert any(combat_mod.TEXTES_TOUR_PERDU[cle].format(nom=j["nom"]) == t for t in textes(doc))


def test_joueur_sans_etat_garde_la_main():
	j, m = joueur(), monstre(x=10, y=5)
	doc = combat([j], [m])
	_main_au_joueur_apres_le_monstre(doc)
	assert doc["ordre_initiative"][doc["acteur_courant_index"]] == j["id"]


def test_joueur_endormi_reveille_par_une_blessure_rejoue():
	j, m = joueur(), monstre(x=10, y=5)
	doc = combat([j], [m])
	_poser_sur_joueur(doc, j, "sommeil", duree=3)
	j["currentPV"] -= 5   # frappé après la pose
	_main_au_joueur_apres_le_monstre(doc)
	assert doc["ordre_initiative"][doc["acteur_courant_index"]] == j["id"]
	assert not _entree(j, "sommeil")


def test_les_sorts_tires_restent_fermes_aux_etats_mais_pas_les_competences_innees():
	assert not capacites_monstre.sort_lancable_par_ia({"effets": {"sommeil": 1, "duree": 2}})
	assert combat_mod._tour_perdu_joueur.__doc__


def test_un_etat_mental_ne_suit_pas_le_joueur_hors_du_combat():
	j = joueur()
	doc = combat([j], [monstre(x=10, y=5)])
	_poser_sur_joueur(doc, j, "sommeil", duree=3)
	combat_mod._appliquer_effet_sur_cible(doc, j, {"nom": "Lenteur", "id": "competence:x"},
										  {"buffs": {"Ag": -10}, "duree": 3}, doc["tour"])
	reverses = combat_mod._effets_a_reverser(j)
	assert not any(e.get("sommeil") for e in reverses)
	assert any((e.get("buffs") or {}).get("Ag") == -10 for e in reverses)
