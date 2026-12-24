"""Relais WebP (utils/images_relais.py) : un doc qui cite un PNG / JPG converti reste servi."""
import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from utils import images_relais, proprietes
from utils.statiques import PortraitsStatic, RelaisWebp


@pytest.fixture
def dossier(tmp_path):
	for nom, octets in (("converti.webp", b"WEBP"), ("garde.jpg", b"JPG"), ("garde.webp", b"AUTRE")):
		(tmp_path / nom).write_bytes(octets)
	return tmp_path


def test_chemin(dossier):
	p = lambda n: os.path.join(str(dossier), n)
	assert images_relais.chemin(p("converti.png")) == p("converti.webp")
	assert images_relais.chemin(p("converti.JPG")) == p("converti.webp")
	assert images_relais.chemin(p("garde.jpg")) == p("garde.jpg")   # l'original présent gagne
	assert not images_relais.existe(p("absent.png")) and not images_relais.existe(p("converti.gif"))
	assert not images_relais.existe(str(dossier))                    # nom vide ⇒ dossier, jamais une image


def test_nom_present():
	assert images_relais.nom_present("a.png", ["a.webp"]) == "a.webp"
	assert images_relais.nom_present("a.png", ["a.png", "a.webp"]) == "a.png"
	assert images_relais.nom_present("a.png", []) == "a.png"
	assert images_relais.nom_present(None, ["a.webp"]) is None


def test_mount(dossier):
	app = FastAPI()
	app.mount("/towns", RelaisWebp(directory=str(dossier)))
	app.mount("/characters", PortraitsStatic(directory=str(dossier), dossier_guides=str(dossier)))
	(dossier / "guide_x.webp").write_bytes(b"GUIDE")
	c = TestClient(app)
	r = c.get("/towns/converti.png")
	assert r.content == b"WEBP" and r.headers["content-type"] == "image/webp"
	assert c.get("/towns/garde.jpg").content == b"JPG"
	assert c.get("/characters/converti.jpg").content == b"WEBP"
	assert c.get("/characters/guide_x.jpg").content == b"GUIDE"
	assert c.get("/towns/absent.png").status_code == 404


def test_image_d_un_type_de_bien_convertie():
	choix = proprietes.images_du_type({"id": "maison", "image": "m.png"}, ["m.webp"], {})
	assert [c["fichier"] for c in choix] == ["m.webp"]
