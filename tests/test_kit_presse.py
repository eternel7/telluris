"""Kit des logos : archive valide, complète, et lien de l'Espace Presse qui y mène."""
import io
import os
import zipfile

from fastapi.testclient import TestClient

os.environ.setdefault("SECRET_KEY", "test")
os.environ.setdefault("COUCHDB_PASSWORD", "test")

import main
from utils import kit_presse

CLIENT = TestClient(main.app)


def test_le_lien_de_la_page_telecharge_tous_les_logos():
	assert 'href="/presse/telluris_logos.zip"' in CLIENT.get("/presse").text
	r = CLIENT.get("/presse/telluris_logos.zip")
	assert r.status_code == 200
	assert r.headers["content-type"] == "application/zip"
	assert "telluris_logos.zip" in r.headers["content-disposition"]
	with zipfile.ZipFile(io.BytesIO(r.content)) as z:
		assert z.testzip() is None
		noms = z.namelist()
	assert noms == [n for _, n in kit_presse.fichiers()]
	assert "telluris_logos/telluris_logo.png" in noms
	assert "telluris_logos/animes/dragon_feu.webp" in noms
	assert "telluris_logos/images_fixes/dragon_feu_fixe.webp" in noms
