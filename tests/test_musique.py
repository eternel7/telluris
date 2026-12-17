# tests/test_musique.py
# Musique de la page /play (utils/musique.py) : une seule, intro > fête > taverne > lieu, fondus portés
# par le payload (le template ne choisit plus rien).

from utils import musique

INTRO = {"fichier": "intro.mp3", "volume": 0.5}
TAVERNE = {"fichiers": ["taverne/a.mp3", "taverne/b.mp3"], "volume": 0.35}
LIEU = {"fichier": "Iwan Gabovitch - Dark Ambience Loop.ogg", "volume": 0.45}


def test_rien_a_jouer():
	assert musique.musique_de_page(None, None, None) is None


def test_l_intro_garde_la_main_sans_fondu():
	m = musique.musique_de_page(INTRO, TAVERNE, LIEU)
	assert m["fichier"] == "intro.mp3" and m["intro"] is True
	assert m["fondu"] == 0 and m["fondu_sortie"] == 0


def test_la_taverne_passe_devant_le_lieu():
	m = musique.musique_de_page(None, TAVERNE, LIEU)
	assert m["fichiers"] == TAVERNE["fichiers"] and m["intro"] is False


def test_le_lieu_joue_avec_les_fondus_d_ambiance():
	m = musique.musique_de_page(None, None, LIEU)
	assert m["fichier"] == LIEU["fichier"] and m["volume"] == LIEU["volume"]
	assert m["fondu"] == musique.FONDU_ENTREE_AMBIANCE
	assert m["fondu_sortie"] == musique.FONDU_SORTIE_AMBIANCE


FETE = {"fichier": "harvest_season.mp3", "volume": 0.4}


def test_la_fete_passe_devant_la_taverne_et_le_lieu():
	m = musique.musique_de_page(None, TAVERNE, LIEU, FETE)
	assert m["fichier"] == FETE["fichier"] and m["intro"] is False
	assert m["fondu"] == musique.FONDU_ENTREE_AMBIANCE


def test_l_intro_passe_devant_la_fete():
	assert musique.musique_de_page(INTRO, None, None, FETE)["intro"] is True


def test_les_sources_ne_sont_pas_mutees():
	musique.musique_de_page(None, None, LIEU)
	assert set(LIEU) == {"fichier", "volume"}
