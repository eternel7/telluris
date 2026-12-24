"""« Où se trouve ce donjon ? » (utils/localisation_donjons + /api/renseignement/localiser)."""

import pytest
from fastapi import HTTPException

from test_renseignement_endpoints import _appel, _perso, monde  # noqa: F401 (fixture)
from utils import localisation_donjons as L

TOLERANCE, MINIMUM = 1.25, 15       # défauts de RENS_DONJON_*, figés pour des distances écrites ici


def _lieu(slug, label, categorie, parent=None, **champs):
	return {"_id": f"lieu:{slug}", "type": "lieu", "label": label, "categorie": categorie,
			"lieu_parent": f"lieu:{parent}" if parent else None, **champs}


def _lien(a, b, type_="chemin"):
	return {"_id": f"link:{a[0]}_{b[0]}_{a[1]}", "type": "connection", "metadata": {"type": type_},
			"nodes": [{"lieu": f"lieu:{a[0]}", "pos": [a[1], 0]}, {"lieu": f"lieu:{b[0]}", "pos": [b[1], 0]}]}


GARDE = {"cycle": 1, "conditions": [{"rang_min": {"cite": "lieu:reyk", "rang": "S"}}]}
LIEUX = [
	_lieu("islande", "Islande", "pays"), _lieu("loin", "Levant", "pays"),
	_lieu("reyk", "Reykjavík", "ville", "islande"), _lieu("halte", "La Halte", "auberge", "reyk"),
	_lieu("aku", "Akureyri", "ville", "islande"), _lieu("fort", "La forteresse-portail", "portail", "aku"),
	_lieu("hus", "Húsavík", "ville", "islande"), _lieu("puits", "Le puits", "chemin", "hus"),
	_lieu("bout", "Egilsstaðir", "ville", "islande"), _lieu("trou", "Le trou", "chemin", "bout"),
	_lieu("hekla", "L'Hekla", "forteresse", "islande", acces=GARDE), _lieu("rive", "La rive", "chemin", "hekla"),
	_lieu("petra", "Petra", "ville", "loin"), _lieu("tombeau", "Le tombeau", "temple", "petra"),
	_lieu("brume", "La brume de Niflheim", "battle_map", acces=GARDE), _lieu("source", "La source de givre", "battle_map"),
	_lieu("fond", "Le fond du puits", "battle_map"),
]
LIENS = [
	_lien(("halte", 0), ("reyk", 0)), _lien(("reyk", 0), ("islande", 0)),
	_lien(("islande", 16), ("aku", 0)), _lien(("aku", 0), ("fort", 0)),
	_lien(("islande", 20), ("hus", 0)), _lien(("hus", 0), ("puits", 0)),
	_lien(("islande", 21), ("bout", 0)), _lien(("bout", 0), ("trou", 0)),
	_lien(("islande", 9), ("hekla", 0)), _lien(("hekla", 0), ("rive", 0)),
	_lien(("reyk", 5), ("petra", 0), "portail"), _lien(("petra", 0), ("tombeau", 0)),
	_lien(("fort", 0), ("brume", 0), "descente"), _lien(("brume", 0), ("source", 0), "descente"),
]


def _donjon(slug, nom, portail, *salles, **champs):
	return {"_id": f"donjon:{slug}", "type": "donjon", "nom": nom, "portail": f"lieu:{portail}",
			"battle_maps": [{"lieu": f"lieu:{s}", "especes": ["espece:loup"]} for s in salles], **champs}


NIFLHEIM = _donjon("niflheim", "La brume de Niflheim", "fort", "brume", "source", mode="etages")
DONJONS = [NIFLHEIM, _donjon("puits", "Le puits noir", "puits", "fond"), _donjon("trou", "Le trou noir", "trou", "fond"),
		   _donjon("enfer", "La barque", "rive", "fond"), _donjon("urne", "L'Urne", "tombeau", "fond")]
INDEX = {d["_id"]: d for d in LIEUX}


def _noms(lieu="lieu:halte", visites=(), minimum=MINIMUM, tolerance=TOLERANCE, liens=None):
	return [d["_id"].split(":")[1] for _, d in
			L.connus(lieu, INDEX, liens or LIENS, DONJONS, visites, minimum, tolerance)]


def test_rayon_ville_la_plus_proche_et_distance_equivalente():
	"""Akureyri à 16 ⇒ rayon 20 : Húsavík (20) équivalente, Egilsstaðir (21) non ; Petra n'est reliée que
	par un portail magique, l'Hekla est gardée."""
	assert _noms() == ["niflheim", "puits"]


def test_minimum_de_quinze_cases():
	proche = [c for c in LIENS if c["_id"] not in ("link:islande_hus_20", "link:islande_aku_16")] + [
		_lien(("islande", 2), ("aku", 0)), _lien(("islande", 14), ("hus", 0))]
	assert _noms(liens=proche) == ["niflheim", "puits"]
	assert _noms(liens=proche, minimum=0) == ["niflheim"]


def test_sans_ville_joignable_le_minimum_borne():
	liens = [c for c in LIENS if not any(n["lieu"] in ("lieu:hus", "lieu:bout") for n in c["nodes"])]
	liens = [c for c in liens if {n["lieu"] for n in c["nodes"]} != {"lieu:islande", "lieu:aku"}]
	assert _noms(liens=liens) == []


def test_entree_gardee_tue_jusqu_a_la_visite():
	assert "enfer" not in _noms(visites=["lieu:hekla"])
	assert "enfer" in _noms(visites=["lieu:hekla", "lieu:rive"])


@pytest.mark.parametrize("texte, salle", [
	("la source de givre", "lieu:source"), ("SOURCE de Givre", "lieu:source"), ("où est la source de givre ?", "lieu:source"),
	("givre", "lieu:source"), ("la brume de niflheim", None)])
def test_chercher_par_nom_de_donjon_ou_d_etage(texte, salle):
	assert L.chercher(texte, DONJONS, INDEX) == (NIFLHEIM, salle)


def test_chercher_inconnu_ou_trop_court():
	assert L.chercher("xyzzy", DONJONS, INDEX) is None and L.chercher("la", DONJONS, INDEX) is None


def test_phrases():
	assert L.phrase(NIFLHEIM, "lieu:source", INDEX, LIENS) == (
		"La source de givre est le 2ᵉ et dernier étage du donjon La brume de Niflheim, "
		"sous la forteresse-portail d'Akureyri, en Islande.")
	assert L.phrase(NIFLHEIM, None, INDEX, LIENS) == (
		"La brume de Niflheim est un donjon de 2 étages, sous la forteresse-portail d'Akureyri, en Islande.")
	assert L.phrase(DONJONS[4], "lieu:fond", INDEX, LIENS) == (
		"Le fond du puits se trouve dans le donjon L'Urne, au tombeau, à Petra, au Levant.")


def test_donjon_sans_portail_ou_ouvert_sur_un_pays():
	sans = {**NIFLHEIM, "portail": None}
	assert L.entree(sans, L.routes(LIENS)) == "lieu:fort"
	vallon = _donjon("vallon", "Le vallon", "islande", "fond")
	liens = LIENS + [_lien(("islande", 30), ("fond", 0), "descente")]
	assert L.phrase(vallon, None, INDEX, liens) == "Le vallon est un donjon, non loin d'Egilsstaðir, en Islande."
	# Mesuré à sa bouche (case 30), pas à la carte entière (0).
	assert L.connus("lieu:halte", INDEX, liens, [vallon], [], MINIMUM, TOLERANCE) == []


@pytest.mark.parametrize("label, attendu", [
	("Islande", "en Islande"), ("Égypte", "en Égypte"), ("Levant", "au Levant"), ("Le Cap", "au Cap"), ("Balkans", "dans les Balkans"),
	("Plaine européenne", "dans la Plaine européenne"), ("Pays maya", "dans le Pays maya")])
def test_preposition_du_pays(label, attendu):
	assert L.dans_pays(label) == attendu


# ── Endpoint ─────────────────────────────────────────────────────────────────────

@pytest.fixture
def islande(monde):  # noqa: F811
	monde["docs"].update({d["_id"]: d for d in LIEUX + LIENS + DONJONS})
	return monde


def _demander(monde, perso, **body):  # noqa: F811
	return _appel(monde, perso, monde["rr"].localiser, body)


def test_endpoint_gratuit_sans_delai_et_carnet_une_seule_fois(islande):
	c = _perso("lettre", lieu="lieu:halte", or_=0, argent=0)
	c["rangs_guilde"] = {"lieu:reyk": "E"}
	for _ in range(2):
		data = _demander(islande, c, texte="la source de givre")
		assert data["trouve"] and data["texte"].startswith("La source de givre est le 2ᵉ et dernier étage")
	assert len([e for e in c["journal"] if "source de givre" in e["texte"]]) == 1
	offre = _appel(islande, c, islande["rr"].offre)
	assert [d["id"] for d in offre["donjons_proches"]] == ["donjon:niflheim", "donjon:puits"]


def test_endpoint_hors_portee_secret_et_rang_repondent_pareil(islande, monkeypatch):
	c = _perso("lettre", lieu="lieu:halte")
	for texte in ("L'Urne", "La barque", "nulle part"):
		assert _demander(islande, c, texte=texte) == {"texte": L.INCONNU, "trouve": False}
	assert _demander(islande, c, donjon="donjon:enfer")["trouve"] is False
	monkeypatch.setattr(islande["rr"], "_rang", lambda _e: "S")
	assert _demander(islande, c, texte="la source de givre") == {"texte": L.INCONNU, "trouve": False}


def test_endpoint_seulement_en_taverne_ou_guilde(islande):
	with pytest.raises(HTTPException) as e:
		_demander(islande, _perso("lettre", lieu="lieu:reyk"), texte="la source de givre")
	assert e.value.status_code == 403
	with pytest.raises(HTTPException) as e:
		_demander(islande, _perso("lettre", lieu="lieu:halte"), texte="la")
	assert e.value.status_code == 422
	for cat in L.CATEGORIES_GUILDE:
		assert L.lieu_renseigne({"categorie": cat})
	assert _appel(islande, _perso("forestier", lieu="lieu:reyk"), islande["rr"].offre)["donjons_proches"] is None
