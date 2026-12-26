# utils/commun.py — petites fonctions partagées par tout le moteur (stdlib seule : importable de partout, sans cycle).

import time


def now_epoch() -> int:
	"""L'instant présent, en secondes. Chaque module l'importe sous ce nom : un test y pose son horloge
	(`monkeypatch.setattr(module, "now_epoch", …)`) sans toucher aux autres."""
	return int(time.time())


def entier(valeur, defaut: int = 0) -> int:
	"""`valeur` en entier, `defaut` si elle est illisible (absente comprise)."""
	try:
		return int(valeur)
	except (TypeError, ValueError):
		return defaut
