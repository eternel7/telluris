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
		{"_id": "lieu:manche", "label": "Manche", "categorie": "mer", "image": "manche.jpg"},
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
