# utils/origine.py
# Garde anti-CSRF : une écriture déclenchée par un AUTRE site est refusée. Seconde serrure
# derrière les cookies `SameSite=Lax` (qu'un sous-domaine voisin franchit, lui).
#
# Le navigateur dit lui-même d'où part la requête, une page ne peut pas falsifier ces en-têtes :
#   1. `Sec-Fetch-Site` s'il est là (HTTPS, localhost) : `same-origin` ou `none` seulement ;
#   2. sinon `Origin`, comparé à `Host` et à `APP_BASE_URL` (hôte seul : derrière un proxy TLS,
#      l'app se croit en `http`) ;
#   3. ni l'un ni l'autre : pas un navigateur récent (curl, script) → admis, il ne porte pas
#      les cookies d'un joueur à son insu.
# Les GET ne sont pas gardés : aucune action de jeu ne doit passer par un GET.

import json
import os
from urllib.parse import urlsplit

METHODES_LECTURE = frozenset({"GET", "HEAD", "OPTIONS"})

# Retour de connexion Apple : un POST venu d'appleid.apple.com, gardé par le `state` OAuth.
CHEMINS_EXEMPTES = frozenset({"/auth/apple"})

REFUS = "Requête refusée : elle ne vient pas d'une page de Telluris. Rechargez la page."


def _hote(url: str) -> str:
	try:
		return urlsplit(url).netloc.lower()
	except ValueError:
		return ""


def ecriture_admise(methode: str, chemin: str, entetes: dict, base_url: str = "") -> bool:
	"""Pur. `entetes` : noms en minuscules."""
	if methode.upper() in METHODES_LECTURE or chemin in CHEMINS_EXEMPTES:
		return True
	provenance = entetes.get("sec-fetch-site")
	if provenance:
		return provenance in ("same-origin", "none")
	origine = entetes.get("origin")
	if origine is None:
		return True
	hote = _hote(origine)      # « null » (page isolée) → vide → refusé
	return bool(hote) and hote in (entetes.get("host", "").lower(), _hote(base_url))


class OrigineMiddleware:
	"""ASGI PUR (cf. RequestDocCacheMiddleware). Le plus EXTÉRIEUR : une écriture refusée ne
	fait ni tourner la session, ni lire la base."""

	def __init__(self, app):
		self.app = app

	async def __call__(self, scope, receive, send):
		if scope.get("type") == "http":
			entetes = {n.decode("latin-1").lower(): v.decode("latin-1")
					   for n, v in scope.get("headers") or []}
			if not ecriture_admise(scope.get("method", "GET"), scope.get("path", ""), entetes,
								   os.getenv("APP_BASE_URL", "")):
				corps = json.dumps({"detail": REFUS}, ensure_ascii=False).encode()
				await send({"type": "http.response.start", "status": 403, "headers": [
					(b"content-type", b"application/json"),
					(b"content-length", str(len(corps)).encode())]})
				await send({"type": "http.response.body", "body": corps})
				return
		await self.app(scope, receive, send)
