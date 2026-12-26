"""Fixtures partagées de la suite."""

import os
import sys

import pytest

# Les générateurs de dev/ partagent `dumps.py` : importables comme lancés à la main (dossier en FIN de chemin).
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))


@pytest.fixture
def en_plein_jour(monkeypatch):
	"""Période de Telluris figée au JOUR : la nuit, le comptoir des boutiques est clos
	(utils/horaires.py), et un test d'endpoint marchand ne doit pas dépendre de l'heure."""
	from utils import calendrier
	monkeypatch.setattr(calendrier, "periode_effective", lambda character, now: "jour")
