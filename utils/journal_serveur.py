"""Journal du serveur pour la carte 🖥 Serveur de /admin (menu ⋮ → 📜 Journal du serveur).

Tampon CIRCULAIRE en mémoire du process : les dernières `LIGNES_MAX` lignes écrites sur
stdout / stderr (les `print`, le logger `telluris`) et par les loggers d'uvicorn (accès,
erreurs). Vidé à chaque redémarrage (re-exec) : c'est le journal DEPUIS le démarrage, pas
celui du conteneur (`docker compose logs`). Rien n'est écrit sur disque.

⚠️ Les handlers d'uvicorn ont capturé le VRAI stderr avant l'import de `main` : remplacer
`sys.stderr` ne les voit pas, d'où un handler logging ajouté aux loggers `uvicorn` et
`uvicorn.access`. `installer()` doit précéder la création du handler du logger `telluris`
(il écrit alors dans le tee) — sinon ses lignes manqueraient.
"""

import collections
import logging
import sys
import threading
import time

LIGNES_MAX = 2000
# Ligne isolée bornée (une trace de pile énorme ne doit pas vider le tampon à elle seule).
LONGUEUR_MAX = 4000


class Tampon:
	"""Lignes horodatées, une ligne entamée sans fin de ligne attend la suivante."""

	def __init__(self, maxlen=LIGNES_MAX, horloge=time.time):
		self._lignes = collections.deque(maxlen=maxlen)
		self._entamee = ""
		self._verrou = threading.Lock()
		self._horloge = horloge
		self.total = 0

	def _ajouter(self, ligne):
		stamp = time.strftime("%H:%M:%S", time.localtime(self._horloge()))
		self._lignes.append(f"{stamp} {ligne[:LONGUEUR_MAX]}")
		self.total += 1

	def ecrire(self, texte: str):
		with self._verrou:
			morceaux = (self._entamee + texte.replace("\r\n", "\n")).split("\n")
			self._entamee = morceaux.pop()
			if len(self._entamee) > LONGUEUR_MAX:
				self._ajouter(self._entamee)
				self._entamee = ""
			for m in morceaux:
				if m.strip():
					self._ajouter(m.rstrip())

	def ligne(self, texte: str):
		with self._verrou:
			for m in texte.splitlines() or [""]:
				if m.strip():
					self._ajouter(m.rstrip())

	def dernieres(self, n: int) -> list:
		with self._verrou:
			lignes = list(self._lignes)
		return lignes[-n:] if n > 0 else []


class _Tee:
	"""Flux qui écrit dans le flux d'origine ET dans le tampon ; tout le reste est délégué."""

	def __init__(self, flux, tampon):
		self._flux = flux
		self._tampon = tampon

	def write(self, s):
		n = self._flux.write(s)
		try:
			self._tampon.ecrire(s if isinstance(s, str) else s.decode("utf-8", "replace"))
		except Exception:
			pass
		return n

	def __getattr__(self, nom):
		return getattr(self._flux, nom)


class _Handler(logging.Handler):
	def __init__(self, tampon):
		super().__init__()
		self._tampon = tampon
		self.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))

	def emit(self, record):
		try:
			self._tampon.ligne(self.format(record))
		except Exception:
			self.handleError(record)


TAMPON = Tampon()
_installe = False


def installer(tampon=TAMPON):
	"""Idempotent : tee de stdout / stderr + handler sur les loggers d'uvicorn."""
	global _installe
	if _installe:
		return
	_installe = True
	sys.stdout = _Tee(sys.stdout, tampon)
	sys.stderr = _Tee(sys.stderr, tampon)
	h = _Handler(tampon)
	for nom in ("uvicorn", "uvicorn.access"):
		logging.getLogger(nom).addHandler(h)


def dernieres(n: int, tampon=TAMPON) -> dict:
	n = max(1, min(int(n), LIGNES_MAX))
	return {"lignes": tampon.dernieres(n), "total": tampon.total, "max": LIGNES_MAX}
