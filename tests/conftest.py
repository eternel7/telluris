"""Fixtures partagées de la suite."""

import pytest


@pytest.fixture
def en_plein_jour(monkeypatch):
	"""Période de Telluris figée au JOUR : la nuit, le comptoir des boutiques est clos
	(utils/horaires.py), et un test d'endpoint marchand ne doit pas dépendre de l'heure."""
	from utils import calendrier
	monkeypatch.setattr(calendrier, "periode_effective", lambda character, now: "jour")
