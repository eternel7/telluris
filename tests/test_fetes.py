"""Habillage d'un lieu pendant les événements des cités (utils/fetes.py)."""

import pytest

from models import character_stats
from utils import fetes, images_lieu

JOUR = 2 * 3600
LENDIT = {"_id": "event:lutecia_lendit", "nom": "Foire du Lendit", "categorie": "foire",
		  "cite": "lieu:lutecia", "lieux": ["lieu:lendit_plaine"],
		  "debut": {"mois": 6, "jour": 11}, "duree_jours": 14, "recurrence": {"annees": 1},
		  "annonce": "Le Lendit est ouvert.", "ambiances": ["Des loges.", "Des cris."],
		  "musique": "foire.mp3",
		  "images": {"lieu:lutecia": ["lutecia_lendit.webp", "absente.webp"]}}
PORTAIL = {"_id": "event:lutecia_portail", "nom": "Fête du portail", "categorie": "commemoration",
		   "cite": "lieu:lutecia", "debut": {"mois": 1, "jour": 1}, "duree_jours": 1,
		   "recurrence": {"annees": 1}, "annonce": "Le parvis est ouvert."}
EXISTE = {"lutecia.png", "lutecia_lendit.webp"}.__contains__


def instant(mois, jour, annee=3):
	return ((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * JOUR + 60


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)


def test_events_ici_couvre_la_cite_ses_sous_lieux_et_le_forcage():
	t = instant(6, 12)
	assert fetes.events_ici([LENDIT, PORTAIL], t, "lieu:boutique", ["lieu:lutecia"]) == [LENDIT]
	assert fetes.events_ici([LENDIT], t, "lieu:lendit_plaine", []) == [LENDIT]
	assert fetes.events_ici([LENDIT], t, "lieu:auxerre", ["lieu:france"]) == []
	assert fetes.events_ici([PORTAIL], t, "lieu:lutecia", [], {PORTAIL["_id"]}) == [PORTAIL]


def test_ambiance_et_musique_dans_les_seuls_lieux_de_l_evenement():
	# L'annonce vaut pour la cité (`events_ici`) ; ambiance et musique pour les `lieux` écrits
	# seulement : ni la cité, ni ses autres sous-lieux (le Seuil de la boîte, une boutique).
	t = instant(6, 12)
	for ailleurs, ancetres in (("lieu:boutique", ["lieu:lutecia"]), ("lieu:lutecia", [])):
		ici = fetes.events_ici([LENDIT, PORTAIL], t, ailleurs, ancetres)
		assert ici and fetes.dans_ses_lieux(ici, ailleurs) == []
		perso = {}
		assert not fetes.poser_ambiance(perso, ailleurs, fetes.dans_ses_lieux(ici, ailleurs), True)
		assert fetes.musique(fetes.dans_ses_lieux(ici, ailleurs)) is None
		assert fetes.annonces_a_montrer({}, ici, t)[0]
	plaine = fetes.events_ici([LENDIT, PORTAIL], t, "lieu:lendit_plaine", ["lieu:lutecia"])
	assert fetes.dans_ses_lieux(plaine, "lieu:lendit_plaine") == [LENDIT]
	assert fetes.musique(fetes.dans_ses_lieux(plaine, "lieu:lendit_plaine")) == {"musique": "foire.mp3"}


def test_image_propre_a_l_evenement_sur_une_vue_du_lieu():
	lieu = {"_id": "lieu:lutecia", "image": "lutecia.png"}
	vue = fetes.vue_image(lieu, [LENDIT], EXISTE)
	assert vue["image"] == "lutecia_lendit.webp" and vue["images"] == ["lutecia_lendit.webp"]
	assert "images" not in lieu, "le doc du lieu n'est jamais touché"
	perso = {}
	images_lieu.poser_image_tiree(perso, vue, EXISTE, True)
	assert images_lieu.image_effective(perso, vue, EXISTE) == "lutecia_lendit.webp"
	# Hors fête : l'image ordinaire du lieu.
	assert fetes.vue_image(lieu, [], EXISTE) is None
	assert images_lieu.image_effective(perso, lieu, EXISTE) == "lutecia.png"


def test_image_absente_du_disque_garde_l_image_ordinaire():
	e = dict(LENDIT, images={"lieu:lutecia": ["absente.webp"]})
	assert fetes.vue_image({"_id": "lieu:lutecia"}, [e], EXISTE) is None


def test_musique_de_l_evenement():
	assert fetes.musique([PORTAIL, LENDIT]) == {"musique": "foire.mp3"}
	assert fetes.musique([PORTAIL]) is None


def test_ambiance_tiree_a_l_entree_et_gardee():
	perso = {}
	premier = lambda xs: xs[0]
	assert fetes.poser_ambiance(perso, "lieu:lutecia", [LENDIT], True, premier)
	assert fetes.ambiance(perso, "lieu:lutecia") == "Des loges."
	# Un rafraîchissement ne re-tire pas.
	assert not fetes.poser_ambiance(perso, "lieu:lutecia", [LENDIT], False, lambda xs: xs[-1])
	assert fetes.ambiance(perso, "lieu:ailleurs") is None
	# Fin de la fête : le champ disparaît.
	assert fetes.poser_ambiance(perso, "lieu:lutecia", [], False)
	assert "ambiance_event" not in perso


def test_annonce_une_fois_par_edition_et_purge(monkeypatch):
	perso = {}
	t = instant(6, 12)
	textes, change = fetes.annonces_a_montrer(perso, [LENDIT], t, [LENDIT, PORTAIL])
	assert textes == ["🎉 Le Lendit est ouvert."] and change
	assert fetes.annonces_a_montrer(perso, [LENDIT], instant(6, 20), [LENDIT, PORTAIL]) == ([], False)
	# L'année suivante : nouvelle édition, nouvelle annonce ; l'ancienne clé est purgée.
	textes, _ = fetes.annonces_a_montrer(perso, [LENDIT], instant(6, 12, annee=4), [LENDIT, PORTAIL])
	assert textes and perso["events_vus"] == ["event:lutecia_lendit@4"]
	# Hors de la fête, la clé finie disparaît, rien ne grandit.
	fetes.annonces_a_montrer(perso, [], instant(9, 1, annee=4), [LENDIT, PORTAIL])
	assert perso["events_vus"] == []


def test_date_payload():
	d = fetes.date_payload(instant(6, 1))
	assert d["libelle"] == "1er juin"
	assert d["jour_suivant_epoch"] == instant(6, 2) - 60
