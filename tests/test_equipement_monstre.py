"""Équipement d'un monstre selon son profil (Auteur, 09/12) : `utils/equipement_monstre`."""
import pytest

from models import character_stats
from utils import equipement_monstre as em

BAREME = {"1": 0.35, "2": 0.55, "3": 0.65, "4": 0.75, "5": 0.85, "6": 0.95}
SEUILS = {"commun": 1, "peu_commun": 3, "rare": 5, "epique": 6, "legendaire": 6}


@pytest.fixture(autouse=True)
def _regles(monkeypatch):
	monkeypatch.setattr(character_stats, "MONSTRE_EQUIPEMENT_PROBA", 0.65)
	monkeypatch.setattr(character_stats, "MONSTRE_EQUIPEMENT_PROBA_NIVEAU", dict(BAREME))
	monkeypatch.setattr(character_stats, "MONSTRE_EQUIPEMENT_RARETE_NIVEAU", dict(SEUILS))
	monkeypatch.setattr(character_stats, "MONSTRE_EQUIPEMENT_RARETE_DECOTE", 0.5)
	monkeypatch.setattr(character_stats, "MONSTRE_EQUIPEMENT_HORS_ROLE", 0.3)
	monkeypatch.setattr(character_stats, "MONSTRE_EQUIPEMENT_METAL_DECOTE", 0.25)


EPEE = ("item:Epee", {"categorie": "arme", "tags": ["cac"], "rarete": "commun"})
ARC = ("item:Arc_long", {"categorie": "arme", "tags": ["tir"], "rarete": "commun"})
BATON = ("item:Baton_canalisateur", {"categorie": "arme", "tags": ["cac"], "rarete": "commun"})
MAILLES = ("item:Cotte", {"categorie": "armure", "tags": ["armure_metal"], "rarete": "commun"})
ROBE = ("item:Robe", {"categorie": "armure", "tags": ["armure_tissu"], "rarete": "commun"})
RARE = ("item:Lame_rare", {"categorie": "arme", "tags": ["cac"], "rarete": "rare"})


def _profil(niveau, *tags):
	return {"_id": "profil:x", "niveau": niveau, "restriction_tags": list(tags)}


def _probas(pool, profil):
	return {i: (round(p, 4), prio) for i, _, p, prio in em.probas_pieces(pool, profil)}


def test_sans_profil_la_regle_d_avant():
	assert _probas([EPEE, MAILLES], None) == {"item:Epee": (0.65, False), "item:Cotte": (0.65, False)}


def test_la_chance_monte_avec_le_niveau():
	ch = [_probas([EPEE], _profil(n))["item:Epee"][0] for n in range(1, 7)]
	assert ch == [BAREME[str(n)] for n in range(1, 7)]
	assert _probas([EPEE], _profil(9))["item:Epee"][0] == BAREME["6"]     # au-delà : la dernière


def test_le_rare_est_aux_grands():
	assert _probas([RARE], _profil(5))["item:Lame_rare"][0] == BAREME["5"]
	# Novice : 4 niveaux sous le seuil du rare ⇒ × 0,5⁴.
	assert _probas([RARE], _profil(1))["item:Lame_rare"][0] == round(BAREME["1"] * 0.5 ** 4, 4)


def test_archer_tire_son_arc_d_abord_et_delaisse_l_epee():
	p = _probas([EPEE, ARC], _profil(2, "distance"))
	assert p["item:Arc_long"] == (BAREME["2"], True)
	assert p["item:Epee"] == (round(BAREME["2"] * 0.3, 4), False)


def test_hors_role_sans_decote_si_l_espece_n_a_rien_du_role():
	assert _probas([EPEE], _profil(2, "distance"))["item:Epee"] == (BAREME["2"], False)


def test_mage_prend_le_baton_et_fuit_le_metal():
	p = _probas([EPEE, BATON, MAILLES, ROBE], _profil(4, "magique"))
	assert p["item:Baton_canalisateur"][1] is True
	assert p["item:Epee"][0] == round(BAREME["4"] * 0.3, 4)
	assert p["item:Cotte"][0] == round(BAREME["4"] * 0.25, 4)
	assert p["item:Robe"] == (BAREME["4"], False)


def test_combattant_prefere_le_metal_et_l_arme_de_melee():
	p = _probas([EPEE, ARC, BATON, MAILLES, ROBE], _profil(3))
	assert p["item:Epee"][1] is True and p["item:Cotte"][1] is True
	assert p["item:Arc_long"][0] == round(BAREME["3"] * 0.3, 4)
	assert p["item:Baton_canalisateur"][0] == round(BAREME["3"] * 0.3, 4)
	assert p["item:Robe"] == (BAREME["3"], False)


def test_prioritaires_tires_en_premier():
	pieces = em.probas_pieces([ROBE, EPEE, ARC], _profil(2, "distance"))
	ordre = [i for i, *_ in em.ordre_de_tirage(pieces, rand_fn=iter([0.9, 0.1, 0.5]).__next__)]
	assert ordre[0] == "item:Arc_long"


def test_focus_reconnu_par_effet_ou_tag():
	assert em.est_focus("item:Truc", {"effets": {"regen_pm": 2}})
	assert em.est_focus("item:Truc", {"tags": ["focus"]})
	assert not em.est_focus("item:Epee", {"tags": ["cac"]})
