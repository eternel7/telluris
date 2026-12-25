"""404 d'une navigation → page illustrée ; tout le reste garde sa réponse JSON."""
import os
import re

from fastapi.testclient import TestClient

os.environ.setdefault("SECRET_KEY", "test")
os.environ.setdefault("COUCHDB_PASSWORD", "test")

import main

CLIENT = TestClient(main.app)
HTML = {"accept": "text/html,application/xhtml+xml"}


def test_navigation_perdue_page_illustree():
	r = CLIENT.get("/chemin-inconnu", headers=HTML)
	assert r.status_code == 404
	assert r.headers["content-type"].startswith("text/html")
	assert "dragon_rugit.webp" in r.text
	assert "Not Found" not in r.text


def test_fetch_api_et_image_gardent_le_json():
	for url, entetes in (("/chemin-inconnu", {"accept": "*/*"}), ("/api/inconnu", HTML),
						 ("/icons/absente.png", {"accept": "image/webp,*/*"})):
		r = CLIENT.get(url, headers=entetes)
		assert r.status_code == 404
		assert r.json() == {"detail": "Not Found"}


def test_chaque_dragon_cite_existe_avec_sa_version_fixe():
	"""Noms cités par les gabarits (macro `dragon`, DRAGONS_FIN, menu) → fichiers présents."""
	noms = set()
	for racine, _, fichiers in os.walk("templates"):
		if "resources" in racine:
			continue
		for f in fichiers:
			if not f.endswith(".html"):
				continue
			with open(os.path.join(racine, f), encoding="utf-8") as fh:
				s = fh.read()
			noms |= set(re.findall(r'\bdragon\("(\w+)"', s))
			noms |= {n.removesuffix("_fixe") for n in re.findall(r"dragon_([a-z_]+)\.webp", s)}
			if (m := re.search(r"DRAGONS_FIN = \{(.*?)\}", s)):
				noms |= set(re.findall(r"'(\w+)'", m.group(1)))
	assert {"respire", "regard", "eveil", "rugit", "ailes", "feu"} <= noms
	for n in noms:
		for suffixe in ("", "_fixe"):
			assert os.path.exists(f"templates/resources/icons/logo/dragon_{n}{suffixe}.webp"), n
