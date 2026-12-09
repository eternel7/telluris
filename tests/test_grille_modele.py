"""Lieu qui lit sa grille sur un autre lieu (`modele`, db/config.py) — `PUT /api/update_cells`.

Espace de l'Enfer ↔ salle de combat de son gardien (Auteur, 09/12) : une retouche de grille faite
depuis le lieu qui renvoie part sur le MODÈLE, et seulement confirmée (`vers_modele`).
"""

import asyncio
import copy

import pytest
from fastapi import HTTPException

from db import config as db_config
import utils.lieux as lieux

ADMIN = {"admin": 1}
SALLE = {"_id": "lieu:salle", "type": "lieu", "image": "s.webp", "dimensions": {"x": 2, "y": 1},
		 "cells": [[1, 1]], "nav": {}}
ESPACE = {"_id": "lieu:espace", "type": "lieu", "image": "e.webp", "modele": "lieu:salle", "tags": ["enfer"]}


@pytest.fixture
def base(monkeypatch):
	"""Base en mémoire : `get_doc` suit le lien comme le vrai, `save_doc` écrit ce que le vrai écrirait."""
	docs = {d["_id"]: copy.deepcopy(d) for d in (SALLE, ESPACE)}
	ecrits = []

	def get_doc(i):
		d = copy.deepcopy(docs.get(i))
		return db_config.suivre_modele(d, lambda j: copy.deepcopy(docs.get(j))) if d else None

	def save_doc(d):
		docs[d["_id"]] = copy.deepcopy(db_config.sans_modele(d))
		ecrits.append(d["_id"])
		return d

	monkeypatch.setattr(lieux, "get_doc", get_doc)
	monkeypatch.setattr(lieux, "save_doc", save_doc)
	return docs, ecrits


def _put(corps):
	return asyncio.run(lieux.update_cells(None, ADMIN, corps))


def test_sans_confirmation_la_grille_d_un_lieu_lie_est_refusee(base):
	docs, ecrits = base
	with pytest.raises(HTTPException) as e:
		_put({"_id": "lieu:espace", "cells": [[0, 0]], "nav": {}})
	assert e.value.status_code == 428 and not ecrits


def test_confirmee_la_retouche_part_sur_le_modele(base):
	docs, ecrits = base
	rendu = _put({"_id": "lieu:espace", "cells": [[0, 1]], "nav": {"0,0": 8}, "vers_modele": True})
	assert ecrits == ["lieu:salle"]
	assert docs["lieu:salle"]["cells"] == [[0, 1]] and docs["lieu:salle"]["nav"] == {"0,0": 8}
	assert "cells" not in docs["lieu:espace"]
	assert rendu["_id"] == "lieu:espace" and rendu["cells"] == [[0, 1]]


def test_les_tags_restent_au_lieu_lie(base):
	docs, ecrits = base
	_put({"_id": "lieu:espace", "tags": ["enfer", "x"]})
	assert ecrits == ["lieu:espace"] and docs["lieu:espace"]["tags"] == ["enfer", "x"]
	assert "cells" not in docs["lieu:espace"] and docs["lieu:salle"]["cells"] == [[1, 1]]


def test_find_docs_suit_le_lien_et_respecte_la_projection(monkeypatch):
	docs = {d["_id"]: copy.deepcopy(d) for d in (SALLE, ESPACE)}
	vus = {}

	def db_find(selector, fields=None, limit=0):
		vus["fields"] = fields
		return [{k: v for k, v in copy.deepcopy(d).items() if not fields or k in fields} for d in docs.values()]

	monkeypatch.setattr(db_config, "_db_find", db_find)
	monkeypatch.setattr(db_config, "_get_doc_brut", lambda i: copy.deepcopy(docs.get(i)))
	monkeypatch.setattr(db_config, "_doc_cache", type("C", (), {"get": staticmethod(lambda: None)})())
	complet = {d["_id"]: d for d in db_config.find_docs({"type": "lieu"})}
	assert complet["lieu:espace"]["cells"] == [[1, 1]] and complet["lieu:espace"]["image"] == "e.webp"
	projete = {d["_id"]: d for d in db_config.find_docs({"type": "lieu"}, fields=["_id", "cells"])}
	assert "modele" in vus["fields"] and projete["lieu:espace"]["cells"] == [[1, 1]]
	assert "nav" not in projete["lieu:espace"] and "dimensions" not in projete["lieu:espace"]


def test_un_lieu_sans_modele_s_ecrit_comme_avant(base):
	docs, ecrits = base
	_put({"_id": "lieu:salle", "cells": [[0, 0]]})
	assert ecrits == ["lieu:salle"] and docs["lieu:salle"]["cells"] == [[0, 0]]
