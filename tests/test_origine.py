"""Garde anti-CSRF (`utils/origine.py`) : une écriture venue d'un autre site est refusée AVANT
tout endpoint ; le jeu, les clients sans navigateur et le retour Apple passent."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from utils.origine import OrigineMiddleware, ecriture_admise

HOTE = {"host": "jeu.exemple.fr"}


@pytest.mark.parametrize("entetes, admis", [
	({"sec-fetch-site": "same-origin"}, True),
	({"sec-fetch-site": "none"}, True),
	({"sec-fetch-site": "cross-site"}, False),
	({"sec-fetch-site": "same-site"}, False),                    # sous-domaine voisin
	# `Sec-Fetch-Site` prime : un proxy a pu réécrire `Host`.
	({"sec-fetch-site": "same-origin", "origin": "https://autre.fr"}, True),
	({"origin": "https://jeu.exemple.fr"}, True),
	({"origin": "https://pirate.fr"}, False),
	({"origin": "https://jeu.exemple.fr.pirate.fr"}, False),
	({"origin": "null"}, False),
	({}, True),                                                  # curl, script
])
def test_provenance_d_une_ecriture(entetes, admis):
	for methode in ("POST", "PUT", "PATCH", "DELETE"):
		assert ecriture_admise(methode, "/api/x", {**HOTE, **entetes}) is admis


def test_origine_publique_admise_derriere_un_proxy_qui_reecrit_host():
	entetes = {"host": "fastapi:8000", "origin": "https://jeu.exemple.fr"}
	assert not ecriture_admise("POST", "/api/x", entetes)
	assert ecriture_admise("POST", "/api/x", entetes, "https://jeu.exemple.fr/")


def test_lectures_et_retour_apple_passent():
	ailleurs = {**HOTE, "sec-fetch-site": "cross-site", "origin": "https://appleid.apple.com"}
	assert ecriture_admise("GET", "/play", ailleurs)
	assert ecriture_admise("POST", "/auth/apple", ailleurs)
	assert not ecriture_admise("POST", "/auth/apple/x", ailleurs)


def test_le_middleware_coupe_avant_l_endpoint():
	app, joues = FastAPI(), []

	@app.post("/api/x")
	def ecrire():
		joues.append(1)
		return {"ok": True}

	app.add_middleware(OrigineMiddleware)
	client = TestClient(app)
	refus = client.post("/api/x", headers={"Origin": "https://pirate.fr"})
	assert refus.status_code == 403 and "Telluris" in refus.json()["detail"]
	assert joues == []
	assert client.post("/api/x", headers={"Origin": "http://testserver"}).status_code == 200


def test_l_exemption_apple_vise_la_vraie_route():
	from routers.oauth import router
	from utils.origine import CHEMINS_EXEMPTES
	assert CHEMINS_EXEMPTES <= {r.path for r in router.routes if "POST" in r.methods}
