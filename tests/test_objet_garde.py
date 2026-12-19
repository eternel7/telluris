"""Objet GARDÉ 🔒 (⋮ de la ligne de vente) — `garde` vit sur la RÉFÉRENCE (utils/characters.py).

Verrouille : le drapeau suit l'exemplaire (sac, compagnon, contenant) sans toucher au doc
item ; un objet gardé est listé `garde: true`, et la vente comme le marchandage le refusent
au serveur (le bouton masqué n'est pas le verrou) ; le rendre vendable rouvre la vente.
"""

import asyncio

import pytest
from fastapi import HTTPException

from routers import user as ru
from utils import characters
from tests.test_contenants import _besace, _perso, boutique, db  # noqa: F401 (fixtures)


@pytest.fixture
def ecrits(boutique, monkeypatch):
	sauves = []
	monkeypatch.setattr(ru, "save_doc", lambda doc: sauves.append(doc["_id"]) or doc)
	monkeypatch.setattr(ru, "marchandage_bloque", lambda *a: False)
	return sauves


def _garder(monkeypatch, porteur, body, principal=None):
	monkeypatch.setattr(ru, "_acteur", lambda _u, _b: (porteur, principal or porteur))
	return ru.garder_objet({"_id": "user:a"}, body)


def test_garder_ref_pur():
	ref = characters.garder_ref("item:pomme", True, 0.3)
	assert ref == {"item": "item:pomme", "poids": 0.3, "garde": True}
	assert characters.ref_gardee(ref) and not characters.ref_gardee("item:pomme")
	assert characters.garder_ref(ref, False) == {"item": "item:pomme", "poids": 0.3}


def test_un_objet_garde_ne_se_vend_ni_ne_se_marchande(ecrits, monkeypatch):
	perso = _perso(["item:pierre", "item:pomme"])
	out = _garder(monkeypatch, perso, {"index": 1, "item_id": "item:pomme", "garde": True})
	assert characters.ref_gardee(perso["inventaire"][1])
	assert perso["inventaire"][0] == "item:pierre"          # l'autre exemplaire n'a pas bougé
	assert ecrits == ["character:a"]
	assert [(v["item_id"], v["garde"]) for v in out["vendables"]] == [("item:pierre", False), ("item:pomme", True)]
	garde = list(perso["inventaire"])
	for appel in (ru.sell_item, ru.marchander_item):
		# `sell_item` retire la ref avant de refuser, SANS sauver (même schéma que le contenant
		# plein) : chaque appel repart du sac tel qu'il est en base.
		perso["inventaire"] = [dict(r) if isinstance(r, dict) else r for r in garde]
		with pytest.raises(HTTPException) as e:
			asyncio.run(appel({"_id": "user:a"}, {"sens": "vente", "index": 1, "item_id": "item:pomme"}))
		assert e.value.status_code == 409 and e.value.detail == ru.REFUS_GARDE
	assert ecrits == ["character:a"]                         # aucun refus n'a rien écrit
	perso["inventaire"] = garde
	# Rendu vendable : la vente repasse.
	_garder(monkeypatch, perso, {"index": 1, "item_id": "item:pomme", "garde": False})
	assert not characters.ref_gardee(perso["inventaire"][1])
	assert asyncio.run(ru.sell_item({"_id": "user:a"}, {"index": 1, "item_id": "item:pomme"}))["vendu"]["nom"] == "Pomme"


def test_garder_un_objet_range_dans_un_contenant_ou_porte_par_un_compagnon(ecrits, monkeypatch):
	perso = _perso([_besace("item:pomme")])
	_garder(monkeypatch, perso, {"index": 0, "item_id": "item:pomme", "garde": True,
								 "index_contenant": 0, "item_id_contenant": "item:besace"})
	assert characters.ref_gardee(perso["inventaire"][0]["contenu"][0])
	assert not characters.ref_gardee(perso["inventaire"][0])
	compagnon = {"_id": "aventurier:b", "inventaire": ["item:pierre"]}
	_garder(monkeypatch, compagnon, {"index": 0, "item_id": "item:pierre", "garde": True}, perso)
	assert characters.ref_gardee(compagnon["inventaire"][0])
	assert ecrits[-1] == "aventurier:b"                     # seul le porteur est écrit
