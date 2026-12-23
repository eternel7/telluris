"""Carte des changements de vocation /admin/vocations (utils/carte_vocations)."""

from models import character_stats
from utils import carte_vocations as cv
from utils import vocations

REGLES = {"value": [{"id": "guerrier", "label": "Guerrier", "blurb": "Fort"},
					{"id": "inedite", "label": "Inédite"},
					{"id": "assassin", "label": "Assassin", "magie": "Ombre"}]}
PASSAGES = {"value": {"guerrier": ["assassin", "fantome", "guerrier"], "assassin": ["inedite"]}}


def _carte():
	return cv.carte(REGLES, PASSAGES, lambda i: f"/icons/{i}")


def test_ordre_de_la_roue_puis_vocations_inconnues_de_lordre():
	assert [v["id"] for v in _carte()["vocations"]] == ["assassin", "guerrier", "inedite"]


def test_passages_relus_sans_cible_inconnue_ni_boucle():
	vers = {v["id"]: v["vers"] for v in _carte()["vocations"]}
	assert vers == {"guerrier": ["assassin"], "assassin": ["inedite"], "inedite": []}


def test_docs_absents():
	assert cv.carte(None, None, lambda i: "")["vocations"] == []


def test_prix_est_celui_du_moteur_et_couvre_toute_saisie(monkeypatch):
	monkeypatch.setattr(character_stats, "VOC_CHANGEMENT_BASE", 7)
	monkeypatch.setattr(character_stats, "VOC_NIVEAU_MAX", 4)
	c = _carte()
	perso = {"voc": "guerrier", "vocations_niveaux": {"guerrier": 3, "assassin": 1, "inedite": 0}}
	assert c["prix"][3 + 2] == vocations.cout_nouvelle(perso)
	assert len(c["prix"]) > c["niveau_max"] + c["autres_max"]
	assert len(c["prix"]) >= c["autres_max"] + len(c["vocations"])
