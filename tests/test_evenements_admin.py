"""Page /admin/evenements (utils/evenements_admin.py)."""

import pytest

from models import character_stats
from utils import evenements_admin

JOUR = 2 * 3600
LENDIT = {"_id": "event:lutecia_lendit", "type": "event", "nom": "Foire du Lendit",
		  "categorie": "foire", "cite": "lieu:lutecia", "lieux": ["lieu:lendit_plaine"],
		  "debut": {"mois": 6, "jour": 11}, "duree_jours": 14, "recurrence": {"annees": 1},
		  "annonce": "…", "images": {"lieu:lutecia": ["a.webp"]}, "enigmes": ["enigme:x"],
		  "souvenir": "item:souvenir_lendit", "quetes": ["quete:curiosite"]}
AIX = dict(LENDIT, _id="event:aix", nom="Pèlerinage", cite="lieu:aix", lieux=[], images={},
		   enigmes=[], souvenir=None, quetes=[], debut={"mois": 7, "jour": 10},
		   recurrence={"annees": 7})
CASSE = {"_id": "event:casse", "type": "event", "nom": "Casse"}
DOCS = {"lieu:lutecia": {"label": "Lutècia"}, "lieu:aix": {"label": "Aix"}}


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)


def instant(mois, jour, annee=3):
	return ((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * JOUR + 60


def test_tableau_en_cours_a_venir_et_ordre_de_l_annee():
	t = evenements_admin.tableau([AIX, LENDIT, CASSE], instant(6, 12), DOCS.get, lambda f: False, set())
	assert t["date"] == "12 juin" and t["annee"] == 3
	assert [l["id"] for l in t["en_cours"]] == ["event:lutecia_lendit"]
	assert [l["id"] for l in t["lignes"]] == ["event:lutecia_lendit", "event:aix", "event:casse"]
	assert t["lignes"][1]["recurrence"] == "tous les 7 ans"
	assert t["a_venir"][0]["id"] == "event:aix"


def test_manques_listes():
	m = evenements_admin.manques(LENDIT, DOCS.get, lambda f: False, set())
	assert "lieu absent : lieu:lendit_plaine" in m
	assert "image absente du disque : a.webp" in m
	assert "énigme absente : enigme:x" in m
	assert "souvenir absent : item:souvenir_lendit" in m
	assert "épreuve que personne ne propose : quete:curiosite" in m
	assert evenements_admin.manques(CASSE, DOCS.get, lambda f: True, set())


def test_quetes_offertes_par_les_pnj():
	pnjs = [{"services": {"apport": {"offre": {"id": "quete:a"}}}},
			{"services": {"escorte": {"offres": [{"offre": {"id": "quete:b"}}]}, "soin": True}}]
	assert evenements_admin.quetes_offertes(pnjs) == {"quete:a", "quete:b"}
