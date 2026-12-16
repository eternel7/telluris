"""Fichiers à importer proposés par le menu ⋮ de la carte d'import (utils/imports_dispo)."""
import json

from utils import imports_dispo


def _ecrire(dossier, nom, data):
	(dossier / nom).write_text(json.dumps(data), encoding="utf-8")


def test_statut_nouveau_different_identique():
	base = {"a:1": {"_id": "a:1", "_rev": "3-x", "v": 1}}
	get = base.get
	assert imports_dispo.statut_docs([{"_id": "a:1", "v": 1}], get)["statut"] == "identique"
	assert imports_dispo.statut_docs([{"_id": "a:1", "v": 2}], get)["statut"] == "different"
	etat = imports_dispo.statut_docs([{"_id": "a:1", "v": 2}, {"_id": "a:2"}], get)
	assert etat == {"statut": "nouveau", "absents": 1, "differents": 1}


def test_liste_non_importes_dabord_differents_en_fin_identiques_absents(tmp_path):
	base = {"a:1": {"_id": "a:1", "_rev": "1-x", "v": 1}}
	_ecrire(tmp_path, "a_diff_a_importer.json", [{"_id": "a:1", "v": 9}])
	_ecrire(tmp_path, "b_neuf_a_importer.json", {"docs": [{"_id": "a:2"}]})
	_ecrire(tmp_path, "c_fait_a_importer.json", [{"_id": "a:1", "v": 1}])
	_ecrire(tmp_path, "telluris-dump-x.json", [{"_id": "a:3"}])  # hors motif
	(tmp_path / "d_casse_a_importer.json").write_text("{", encoding="utf-8")
	noms = [e["fichier"] for e in imports_dispo.disponibles(str(tmp_path), base.get)]
	assert noms == ["b_neuf_a_importer.json", "a_diff_a_importer.json"]


def test_chemin_limite_a_la_liste(tmp_path):
	_ecrire(tmp_path, "x_a_importer.json", [])
	assert imports_dispo.chemin_sur(str(tmp_path), "x_a_importer.json")
	assert imports_dispo.chemin_sur(str(tmp_path), "../x_a_importer.json") is None
	assert imports_dispo.chemin_sur(str(tmp_path), "telluris-dump-x.json") is None
