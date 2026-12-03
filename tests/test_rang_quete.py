"""`utils/rang_quete.py` — rang d'une quête déduit de la menace de sa cible.

Potentiel et seuils injectés (monkeypatch) : on teste le CHOIX de l'espèce et du grade et la
règle d'affichage, pas la mesure de dangerosité (couverte par test_potentiel).
"""

import pytest

from models import character_stats
from utils import rang_quete, xp_monstre, potentiel

SEUILS = {"E": 10, "D": 50, "C": 100, "B": 200}  # constante de test : échelle réduite
POTENTIELS = {
	("espece:griffon", potentiel.RANG_PROFIL_REFERENCE): 210,
	("espece:griffon", "profil:novice"): 60,
	("espece:loup", potentiel.RANG_PROFIL_REFERENCE): 20,
}
DOCS = {
	"espece:griffon": {"_id": "espece:griffon"},
	"espece:loup": {"_id": "espece:loup"},
	"item:griffon_tete": {"_id": "item:griffon_tete", "source_espece": "espece:griffon"},
	"item:sève": {"_id": "item:sève"},
}


@pytest.fixture(autouse=True)
def _mesure(monkeypatch):
	monkeypatch.setattr(character_stats, "QUETE_RANG_POTENTIEL_MIN", SEUILS)
	monkeypatch.setattr(xp_monstre, "potentiel_specimen",
						lambda e, p, g: POTENTIELS.get((e, p)))


def test_kill_espece_au_grade_de_reference():
	assert rang_quete.rang_menace({"type": "kill", "cible": "espece:griffon"}, DOCS.get) == "B"
	assert rang_quete.rang_menace({"type": "kill", "cible": "espece:loup"}, DOCS.get) == "E"


def test_collect_partie_animale_par_source_espece():
	assert rang_quete.rang_menace({"type": "collect", "cible": "item:griffon_tete"}, DOCS.get) == "B"
	# Ressource sans espèce : aucune menace.
	assert rang_quete.rang_menace({"type": "collect", "cible": "item:sève"}, DOCS.get) is None


def test_chasse_au_grade_de_l_elite():
	obj = {"type": "chasse", "cible": "espece:griffon", "profil": "profil:novice"}
	assert rang_quete.rang_menace(obj, DOCS.get) == "D"


def test_types_sans_bete_et_cible_illisible():
	assert rang_quete.rang_menace({"type": "transport", "cible": "lieu:x"}, DOCS.get) is None
	assert rang_quete.rang_menace({"type": "kill", "cible": "espece:inconnue"}, DOCS.get) is None
	assert rang_quete.rang_menace(None, DOCS.get) is None


def test_rang_affiche_f_stocke_vaut_non_renseigne():
	q = {"rang": "F", "objectif": {"type": "collect", "cible": "item:griffon_tete"}}
	assert rang_quete.rang_affiche(q, DOCS.get) == "B"
	assert rang_quete.rang_affiche({"objectif": q["objectif"]}, DOCS.get) == "B"


def test_rang_affiche_rang_ecrit_au_dessus_de_f_gagne():
	q = {"rang": "C", "objectif": {"type": "kill", "cible": "espece:griffon"}}
	assert rang_quete.rang_affiche(q, DOCS.get) == "C"


def test_rang_affiche_replis():
	assert rang_quete.rang_affiche({"rang": "F", "objectif": {"type": "transport"}}, DOCS.get) == "F"
	assert rang_quete.rang_affiche({}, DOCS.get) == "F"
	# Rang hors échelle : ignoré.
	assert rang_quete.rang_affiche({"rang": "Z", "objectif": {"type": "kill", "cible": "espece:loup"}}, DOCS.get) == "E"
