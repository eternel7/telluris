# tests/test_cristaux_composes_commandables.py
# dev/gen_cristaux_composes_commandables.py : les cristaux composés de la Salle des Harmoniques se
# commandent (tag `commandable`), sans jamais se façonner sur mesure. Docs SYNTHÉTIQUES (aucun dump lu) :
# le test passe avant comme après l'import du lot (CLAUDE.md §14 bis).

import importlib.util
import os

import pytest

from utils import marche

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	spec = importlib.util.spec_from_file_location(
		"gen_cristaux_composes_commandables", os.path.join(RACINE, "dev", "gen_cristaux_composes_commandables.py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()


def _cristal(iid, tags=("fabrication_armure",)):
	return {"_id": iid, "_rev": "1-x", "type": "item", "nom": iid, "categorie": "composant",
			"sous_categorie": "cristal", "tags": list(tags), "valeur": [{"cu": 90000}]}


def _monde(deja=()):
	docs = {iid: _cristal(iid, ("fabrication_armure",) + ((G.TAG,) if iid in deja else ()))
			for iid in G.COMPOSES}
	docs["item:cristal_de_mana_dore"] = _cristal("item:cristal_de_mana_dore")
	return docs


def test_chaque_compose_recoit_le_tag_sans_perdre_le_reste():
	sortie = {d["_id"]: d for d in G.corrections(_monde())}
	assert set(sortie) == set(G.COMPOSES)
	for iid, d in sortie.items():
		assert d["tags"] == ["fabrication_armure", G.TAG]
		assert "_rev" not in d and d["valeur"] == [{"cu": 90000}] and d["categorie"] == "composant"


def test_le_dore_reste_ferme():
	assert "item:cristal_de_mana_dore" not in G.COMPOSES


def test_rejoue_apres_import_rien_a_changer():
	"""Dump qui contient déjà le lot (tout ou partie) : delta vide ou réduit au reste, sans erreur."""
	assert G.corrections(_monde(deja=G.COMPOSES)) == []
	reste = G.corrections(_monde(deja=G.COMPOSES[:2]))
	assert [d["_id"] for d in reste] == list(G.COMPOSES[2:])


def test_compose_absent_du_dump_arrete_le_generateur():
	docs = _monde()
	del docs[G.COMPOSES[0]]
	with pytest.raises(SystemExit):
		G.corrections(docs)


def test_le_tag_ouvre_la_commande_jamais_le_sur_mesure():
	assert G.TAG == marche.TAG_COMMANDABLE
	marche.reset_prix_cache()
	for d in G.corrections(_monde()):
		assert marche.item_commandable(d["_id"], d) is True
		assert marche.est_personnalisable(d) is False
	marche.reset_prix_cache()
