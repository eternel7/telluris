"""Superposition des cartes de pays sur le monde (utils/superposition_monde)."""

import pytest

from utils import superposition_monde as sm


@pytest.mark.parametrize("texte, attendu", [
	("35,5–42,5°N · 26–45°E", (26, 45, 35.5, 42.5)),
	("10°S–8°N · 95–120°E", (95, 120, -10, 8)),
	("47–34°S · 165–179°E", (165, 179, -47, -34)),
	("8–19°N · 19°O–1°E", (-19, 1, 8, 19)),
	("27–36°N · 18°O–0°", (-18, 0, 27, 36)),
	("59–84°N · 73–11°O", (-73, -11, 59, 84)),
	("22°S–0 · 130–170°E", (130, 170, -22, 0)),
])
def test_lire_cadre(texte, attendu):
	b = sm.lire_cadre(texte)
	assert (b["lon_min"], b["lon_max"], b["lat_min"], b["lat_max"]) == attendu


@pytest.mark.parametrize("texte", ["tout le continent", "le pôle Sud au centre", "Tchoukotka ↔ Alaska"])
def test_cadre_illisible(texte):
	assert sm.lire_cadre(texte) is None


def test_lire_cadres_tableau_markdown():
	texte = (
		"| # | Fichier | Cadre | Voisines |\n"
		"|---|---|---|---|\n"
		"| W1 | `anatolie` | 35,5–42,5°N · 26–45°E | balkans |\n"
		"| V1 | `asie` | tout le continent | vue d'ensemble |\n"
	)
	assert set(sm.lire_cadres([texte])) == {"anatolie"}


def _reperes_lineaires():
	# x = 2·(lon − 10), y = 3·(50 − lat) : l'image 40×30 cases couvre lon 10..30, lat 40..50.
	return {
		n: ((lon, lat), (2 * (lon - 10), 3 * (50 - lat)))
		for n, (lon, lat) in {"a": (12, 48), "b": (25, 43), "c": (18, 46)}.items()
	}


def test_ajuster_reperes_retrouve_les_bornes():
	b = sm.ajuster_reperes(_reperes_lineaires(), 40, 30)
	assert b["lon_min"] == pytest.approx(10)
	assert b["lon_max"] == pytest.approx(30)
	assert b["lat_max"] == pytest.approx(50)
	assert b["lat_min"] == pytest.approx(40)
	assert b["rms"] == 0


def test_ajuster_reperes_refuse_trop_peu_ou_incoherent():
	assert sm.ajuster_reperes({"a": ((1, 1), (1, 1))}, 10, 10) is None
	# x décroît vers l'est : ajustement rejeté.
	inverse = {"a": ((0, 0), (10, 10)), "b": ((5, 5), (0, 0))}
	assert sm.ajuster_reperes(inverse, 10, 10) is None


def test_cartes_du_monde_sources_ecarts_et_ordre():
	lieux = [
		{"_id": "lieu:petite", "label": "Petite", "categorie": "pays", "image": "p.jpg",
		 "dimensions": {"x": 40, "y": 30}},
		{"_id": "lieu:grande", "label": "Grande", "categorie": "pays", "image": "g.jpg",
		 "dimensions": {"x": 40, "y": 30}},
		{"_id": "lieu:asie", "label": "Asie", "categorie": "pays", "sous_categorie": "continent", "image": "a.jpg"},
		{"_id": "lieu:hyperboree", "label": "Hyperborée", "categorie": "pays", "sous_categorie": "continent", "image": "h.jpg"},
		{"_id": "lieu:sans_image", "label": "Sans image", "categorie": "pays", "image": "absente.jpg"},
		{"_id": "lieu:muette", "label": "Muette", "categorie": "pays", "image": "m.jpg"},
		{"_id": "lieu:manche", "label": "Manche", "categorie": "mer", "image": "manche.webp"},
	]
	reperes = {"lieu:petite": _reperes_lineaires()}
	cadres = {
		"petite": {"lon_min": 11, "lon_max": 29, "lat_min": 41, "lat_max": 49},
		"grande": {"lon_min": 0, "lon_max": 60, "lat_min": 0, "lat_max": 40},
	}
	posees, ecartees = sm.cartes_du_monde(lieux, reperes, cadres, lambda i: i != "absente.jpg")
	assert [c["id"] for c in posees] == ["lieu:grande", "lieu:petite"]
	grande, petite = posees
	assert grande["source"] == "cadre" and "cadre" not in grande
	assert petite["source"] == "reperes" and petite["cadre"] == cadres["petite"]
	# « asie » est un fond (`FONDS`) : ni posée ni écartée ; une autre vue d'ensemble est écartée.
	assert "lieu:asie" in {"lieu:" + s for s in sm.FONDS}
	assert {c["id"]: c["raison"] for c in ecartees} == {
		"lieu:hyperboree": "vue d'ensemble",
		"lieu:sans_image": "image absente",
		"lieu:muette": "ni repères ni cadre lisible",
	}


def test_fonds_du_monde_reperes_sinon_cadre_ecrit():
	cadre = {"lon_min": 0, "lon_max": 50, "lat_min": 30, "lat_max": 60}
	fonds = {
		"cale": ("cale.webp", "Calé", (40, 30), dict(cadre)),
		"ecrit": ("ecrit.webp", "Écrit", (40, 30), {"lon_min": -100, "lon_max": 100, "lat_min": -50, "lat_max": 50}),
		"absent": ("absent.webp", "Absent", (40, 30), dict(cadre)),
	}
	sortie = sm.fonds_du_monde({"lieu:cale": _reperes_lineaires()}, lambda i: i != "absent.webp", fonds)
	assert [f["id"] for f in sortie] == ["lieu:ecrit", "lieu:cale"]   # le plus grand d'abord
	ecrit, cale = sortie
	assert ecrit["source"] == "cadre" and ecrit["lon_min"] == -100
	assert cale["source"] == "reperes" and cale["lon_min"] == pytest.approx(10) and cale["cadre"] == cadre


def test_fonds_declares_coherents():
	"""Chaque fond a un cadre écrit lisible et des dimensions en cases."""
	for slug, (image, label, (cols, rows), cadre) in sm.FONDS.items():
		assert image.startswith(slug + "."), slug
		assert label and cols > 0 and rows > 0
		assert cadre["lon_min"] < cadre["lon_max"] and cadre["lat_min"] < cadre["lat_max"], slug


def test_fusionner_reperes_la_base_recouvre_le_fichier_carte_par_carte():
	fichier = {"lieu:a": {"f": ((1, 2), (3, 4))}, "lieu:b": {"g": ((5, 6), (7, 8))}}
	docs = [
		{"_id": "georef:a", "_rev": "3-x", "reperes": [{"nom": "n", "lon": 10, "lat": 20, "x": 1, "y": 2}]},
		{"_id": "georef:ocean", "_rev": "1-y", "reperes": []},
		{"_id": "autre:z", "reperes": [{"nom": "ignoré", "lon": 0, "lat": 0, "x": 0, "y": 0}]},
	]
	reperes, meta = sm.fusionner_reperes(fichier, docs)
	assert reperes == {"lieu:a": {"n": ((10, 20), (1, 2))}, "lieu:b": {"g": ((5, 6), (7, 8))}, "lieu:ocean": {}}
	assert meta["lieu:a"] == {"origine": "base", "rev": "3-x"}
	assert meta["lieu:b"] == {"origine": "fichier", "rev": None}
	assert fichier["lieu:a"] == {"f": ((1, 2), (3, 4))}   # le fichier n'est pas muté


def test_liste_et_dict_de_reperes_aller_retour():
	r = {"cap": ((-5.5, 36.0), (12.25, 30.5))}
	assert sm.reperes_de_liste(sm.liste_de_reperes(r)) == r


@pytest.mark.parametrize("liste, erreur", [
	("pas une liste", "Liste"),
	([{"nom": "", "lon": 0, "lat": 0, "x": 1, "y": 1}], "nom manquant"),
	([{"nom": "a", "lon": 0, "lat": 0, "x": 1, "y": 1}, {"nom": "a", "lon": 1, "lat": 1, "x": 2, "y": 2}], "double"),
	([{"nom": "a", "lon": "3", "lat": 0, "x": 1, "y": 1}], "nombres"),
	([{"nom": "a", "lon": True, "lat": 0, "x": 1, "y": 1}], "nombres"),
	([{"nom": "a", "lon": 0, "lat": 95, "x": 1, "y": 1}], "hors bornes"),
	([{"nom": "a", "lon": 0, "lat": 0, "x": 41, "y": 1}], "hors de l'image"),
])
def test_valider_reperes_refus(liste, erreur):
	sortie, message = sm.valider_reperes(liste, 40, 30)
	assert sortie is None and erreur in message


def test_valider_reperes_normalise():
	sortie, message = sm.valider_reperes(
		[{"nom": "  Hawaï ", "lon": 204.5, "lat": 19.6, "x": 10.12345, "y": 0, "extra": 1}], 40, 30)
	assert message is None
	assert sortie == [{"nom": "Hawaï", "lon": 204.5, "lat": 19.6, "x": 10.123, "y": 0.0}]
	assert sm.valider_reperes([], 40, 30) == ([], None)


def test_masque_cells():
	assert sm.masque_cells([[1, 0, 3], [5, 1, 1]]) == ["101", "111"]
	assert sm.masque_cells([[1, 1], [1, 5]]) is None   # rien à masquer
	assert sm.masque_cells(None) is None


def test_cartes_du_monde_porte_masque_et_edition():
	lieu = {"_id": "lieu:petite", "label": "Petite", "categorie": "pays", "image": "p.jpg",
		"dimensions": {"x": 40, "y": 30}, "cells": [[0, 1], [1, 1]]}
	meta = {"lieu:petite": {"origine": "base", "rev": "2-a"}}
	(carte,), _ = sm.cartes_du_monde([lieu], {"lieu:petite": _reperes_lineaires()}, {}, lambda i: True, meta)
	assert carte["masque"] == ["01", "11"]
	assert (carte["slug"], carte["cols"], carte["rows"]) == ("petite", 40, 30)
	assert (carte["origine"], carte["rev"]) == ("base", "2-a")
	assert sm.reperes_de_liste(carte["reperes"]) == _reperes_lineaires()
	assert carte["lieu"] is True   # ouvrable dans l'éditeur de cartes


def test_fonds_lieu_seulement_si_le_doc_existe():
	sortie = sm.fonds_du_monde({}, lambda i: True, lieux_existants={"lieu:afrique"})
	par_id = {f["id"]: f["lieu"] for f in sortie}
	assert par_id["lieu:afrique"] is True
	assert par_id["lieu:atlantique_nord"] is False


def test_dimensions_editables():
	assert sm.dimensions_editables("atlantique_nord", None) == sm.FONDS["atlantique_nord"][2]
	assert sm.dimensions_editables("x", {"categorie": "pays", "dimensions": {"x": 86, "y": 48}}) == (86, 48)
	assert sm.dimensions_editables("x", {"categorie": "ville", "dimensions": {"x": 86, "y": 48}}) is None
	assert sm.dimensions_editables("x", None) is None


# ── Voies du monde ──────────────────────────────────────────────────────────────────────
def _pays(lid, **kw):
	return dict({"_id": lid, "type": "lieu", "categorie": "pays", "label": lid[5:].title(),
		"dimensions": {"x": 3, "y": 2}, "cells": [[1, 0, 5], [1, 1, 1]], "nav": {"0,0": 4}}, **kw)


def test_donnees_voies_cartes_liens_traversees():
	lieux = [
		_pays("lieu:b"), _pays("lieu:a"),
		_pays("lieu:europe", sous_categorie="continent"),         # vue d'ensemble : écartée
		_pays("lieu:sans_grille", cells=None),                    # rien à parcourir
		{"_id": "lieu:quai", "type": "lieu", "categorie": "quai", "label": "Le quai"},
	]
	connexions = [
		{"_id": "link:z", "nodes": [{"lieu": "lieu:a", "pos": [0, 1, 9], "label": "x"},
			{"lieu": "lieu:quai", "pos": [0, 0], "bouton": False}], "metadata": {"type": "quai"}},
		{"_id": "link:seul", "nodes": [{"lieu": "lieu:a", "pos": [0, 0]}], "metadata": {}},
	]
	traversees = [{"_id": "traversee:q", "depart": {"lieu": "lieu:quai"}, "arrivee": {"lieu": "lieu:b", "pos": [0, 0]}},
		{"_id": "traversee:incomplete", "depart": {"lieu": "lieu:quai"}, "arrivee": {}}]
	d = sm.donnees_voies(lieux, connexions, traversees, eau_de=lambda l: ["001", "000"] if l["_id"] == "lieu:a" else None)
	assert [c["id"] for c in d["cartes"]] == ["lieu:a", "lieu:b"]
	assert d["cartes"][0] == {"id": "lieu:a", "label": "A", "dims": {"x": 3, "y": 2},
		"cells": ["105", "111"], "nav": {"0,0": 4}, "eau": ["001", "000"]}
	assert "eau" not in d["cartes"][1]
	assert d["liens"] == [{"id": "link:z", "type": "quai", "noeuds": [
		{"lieu": "lieu:a", "pos": [0, 1]}, {"lieu": "lieu:quai", "pos": [0, 0], "bouton": False}]}]
	assert d["traversees"] == [{"id": "traversee:q", "de": "lieu:quai", "vers": "lieu:b"}]
	assert d["lieux"]["lieu:quai"] == "Le quai"


def test_donnees_voies_grille_hors_chiffres_gardee_telle_quelle():
	d = sm.donnees_voies([_pays("lieu:a", cells=[[1, 12], [-1, 1]])], [], [])
	assert d["cartes"][0]["cells"] == [[1, 12], [-1, 1]]


def test_eau_de_l_image(tmp_path):
	from PIL import Image
	img = Image.new("RGB", (40, 20), (200, 170, 110))               # parchemin
	for x in range(20, 40):
		for y in range(20):
			img.putpixel((x, y), (40, 90, 200))                     # mer à l'est
	chemin = tmp_path / "carte.png"
	img.save(chemin)
	# 8 × 4 cases : la mer (16 cases) passe le seuil de bruit `mer_min` du profil pays.
	masque = sm.eau_de_l_image(str(chemin), 8, 4)
	assert masque == ["00001111"] * 4
	assert sm.eau_de_l_image(str(tmp_path / "absente.png"), 4, 2) is None
