# tests/test_formation.py
#
# Formation de combat du groupe (utils/formation.py) et son application au placement
# (`combat._place_actors`) : grille qui grandit avec le groupe, normalisation à la lecture,
# rotation vers les monstres, embuscade = placement d'avant.

import random

import pytest

from utils import combat as combat_util
from utils import formation
from tests.test_combat_groupe import character, aventurier, joueur_snap, monstre_snap, db  # noqa: F401


# ── Grille ───────────────────────────────────────────────────────────────────────

def _plus_petit_cote(nb):
	"""Côté impair attendu, recalculé depuis les constantes du module."""
	cote = formation.COTE_MIN
	while cote * cote < formation.CASES_PAR_PERSONNE * (nb + 1):
		cote += 2
	return cote


def test_grille_3x3_par_defaut_puis_croissante():
	assert formation.cote_grille(0) == formation.COTE_MIN == 3
	cotes = [formation.cote_grille(n) for n in range(30)]
	assert cotes == [_plus_petit_cote(n) for n in range(30)]
	assert cotes == sorted(cotes)                    # ne rétrécit jamais quand le groupe grandit
	assert all(c % 2 == 1 for c in cotes)            # toujours un centre
	assert all(c * c - 1 >= n for n, c in enumerate(cotes))   # tout le monde tient


def test_normaliser_filtre_et_premier_gagne():
	ids = ["a", "b", "c", "d", "e"]
	brute = {
		"a": {"dx": 1, "dy": -1},
		"b": {"dx": 1, "dy": -1},       # case déjà prise par « a »
		"c": {"dx": 0, "dy": 0},        # case du principal
		"d": {"dx": 2, "dy": 0},        # hors d'une grille 3×3
		"e": {"dx": "x", "dy": 1},      # illisible
		"inconnu": {"dx": -1, "dy": 0},
	}
	assert formation.normaliser(brute, ids, 3) == {"a": {"dx": 1, "dy": -1}}
	assert formation.normaliser(None, ids, 3) == {}
	assert formation.normaliser({"d": {"dx": 2, "dy": 0}}, ids, 5) == {"d": {"dx": 2, "dy": 0}}


def test_formation_de_lit_le_personnage_sans_migration():
	assert formation.formation_de({}, ["a"]) == {}
	perso = {"formation": {"a": {"dx": 0, "dy": -1}, "parti": {"dx": 1, "dy": 0}}}
	assert formation.formation_de(perso, ["a"]) == {"a": {"dx": 0, "dy": -1}}


# ── Rotation ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cap, avant, droite", [
	("haut", (0, -1), (1, 0)),
	("bas", (0, 1), (-1, 0)),
	("droite", (1, 0), (0, 1)),
	("gauche", (-1, 0), (0, -1)),
])
def test_tourner_garde_l_avant_devant(cap, avant, droite):
	assert formation.tourner(0, -1, cap) == avant
	assert formation.tourner(1, 0, cap) == droite


def test_cap_face_barycentre():
	assert formation.cap_face((5, 5), []) == formation.CAP_AVANT
	assert formation.cap_face((5, 5), [(5, 5)]) == formation.CAP_AVANT
	assert formation.cap_face((5, 5), [(9, 4), (8, 6)]) == "droite"
	assert formation.cap_face((5, 5), [(5, 9)]) == "bas"
	assert formation.cap_face((5, 5), [(1, 5)]) == "gauche"
	assert formation.cap_face((5, 5), [(4, 1)]) == "haut"
	assert formation.cap_face((5, 5), [(8, 8)]) == "droite"   # égalité : horizontal


# ── Embuscade ────────────────────────────────────────────────────────────────────

def test_embuscade_decidee_par_le_chef():
	sbire = monstre_snap("monstre_0", xp_reward=10, ia={"deplacement": "embuscade"})
	chef = monstre_snap("monstre_1", xp_reward=50)
	assert formation.chef_de_rencontre([sbire, chef]) is chef
	assert not formation.combat_embuscade([sbire, chef])
	chef["ia"] = {"deplacement": "embuscade", "rayon": 3}
	assert formation.combat_embuscade([sbire, chef])
	assert not formation.combat_embuscade([])
	# Ex æquo d'XP : le niveau, puis le premier listé.
	a = monstre_snap("monstre_a", xp_reward=10, niveau=2)
	b = monstre_snap("monstre_b", xp_reward=10, niveau=3)
	assert formation.chef_de_rencontre([a, b]) is b
	assert formation.chef_de_rencontre([b, dict(b, id="bis")]) is b


# ── Placement de combat ──────────────────────────────────────────────────────────

def _doc(joueurs, monstres, positions=None):
	doc = {"joueurs": joueurs, "monstres": monstres}
	if positions:
		doc["formation"] = positions
	return doc


def _pos(a):
	return (a["pos"]["x"], a["pos"]["y"])


@pytest.mark.parametrize("graine", range(8))
def test_membres_poses_sur_leur_case_tournee_vers_l_ennemi(graine):
	random.seed(graine)
	joueurs = [joueur_snap("joueur_0", "character:u_1"),
			   joueur_snap("joueur_1", "aventurier:a"),
			   joueur_snap("joueur_2", "monture:b")]
	monstres = [monstre_snap("monstre_0"), monstre_snap("monstre_1")]
	positions = {"aventurier:a": {"dx": 0, "dy": -1}, "monture:b": {"dx": 1, "dy": 1}}
	doc = _doc(joueurs, monstres, positions)
	grille = combat_util._open_grid()
	combat_util._place_actors(doc, grille)
	main = _pos(joueurs[0])
	cap = formation.cap_face(main, [combat_util.jetons.centre(m) for m in monstres])
	for j in joueurs[1:]:
		p = positions[j["character_id"]]
		dx, dy = formation.tourner(p["dx"], p["dy"], cap)
		cx, cy = main[0] + dx, main[1] + dy
		if 0 <= cx < grille["dims"]["x"] and 0 <= cy < grille["dims"]["y"]:
			assert _pos(j) == (cx, cy)
		else:   # case hors carte (principal au bord) : au plus près d'elle
			assert max(abs(_pos(j)[0] - cx), abs(_pos(j)[1] - cy)) <= 2
	# Aucun monstre dans le carré de la formation.
	for m in monstres:
		assert max(abs(_pos(m)[0] - main[0]), abs(_pos(m)[1] - main[1])) > 1


@pytest.mark.parametrize("graine", range(8))
def test_embuscade_garde_le_placement_d_avant(graine):
	random.seed(graine)
	joueurs = [joueur_snap("joueur_0", "character:u_1"),
			   joueur_snap("joueur_1", "aventurier:a")]
	monstres = [monstre_snap("monstre_0", ia={"deplacement": "embuscade", "rayon": 3})]
	doc = _doc(joueurs, monstres, {"aventurier:a": {"dx": 0, "dy": -2}})
	combat_util._place_actors(doc, combat_util._open_grid())
	main = _pos(joueurs[0])
	# Placement d'avant : au contact du principal, pas à deux cases.
	assert max(abs(_pos(joueurs[1])[0] - main[0]), abs(_pos(joueurs[1])[1] - main[1])) == 1


def test_sans_case_ou_escorte_au_plus_pres():
	random.seed(3)
	joueurs = [joueur_snap("joueur_0", "character:u_1"),
			   joueur_snap("joueur_1", "aventurier:a"),
			   joueur_snap("joueur_2", "aventurier:sans_case"),
			   joueur_snap("joueur_3", "escorte:p", est_protege=True)]
	positions = {"aventurier:a": {"dx": 0, "dy": -2}, "escorte:p": {"dx": 2, "dy": 2}}
	doc = _doc(joueurs, [monstre_snap()], positions)
	combat_util._place_actors(doc, combat_util._open_grid())
	main = _pos(joueurs[0])
	for j in joueurs[2:]:
		assert max(abs(_pos(j)[0] - main[0]), abs(_pos(j)[1] - main[1])) == 1


def test_create_combat_doc_fige_la_formation_des_presents(db):
	perso = character(formation={"aventurier:guilde_ami": {"dx": -1, "dy": 0},
								 "aventurier:parti": {"dx": 1, "dy": 0}})
	doc = combat_util.create_combat_doc(perso, [monstre_snap()], [], "",
										compagnons=[aventurier()])
	assert doc["formation"] == {"aventurier:guilde_ami": {"dx": -1, "dy": 0}}
	sans = combat_util.create_combat_doc(character(), [monstre_snap()], [], "",
										 compagnons=[aventurier()])
	assert "formation" not in sans
