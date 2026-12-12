# tests/test_vallon_des_gelees.py
# Le vallon des Gelées, donjon naturel à étages à côté d'Auxerre (dev/gen_vallon_des_gelees.py). Valable AVANT comme
# APRÈS l'import : docs rebâtis par `generer` sur le dump le plus récent, vus à travers `VueGeneree` ; aucun contrôle
# ne suppose qu'un doc est absent de la base.

import glob
import importlib.util
import json
import os

import pytest

from tests.libelles_liens import libelles_inverses
from tests.retours_donjon import entrees_derobees
from tests.vue_generee import VueGeneree
from utils import donjon

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


V = _charger("gen_vallon_des_gelees")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, V.generer(BASE))
	MONDE = {**BASE, **dict(DOCS)}

ETAGES = [e["_id"] for e in V.ETAGES]


def _liens():
	return [d for d in DOCS.values() if d.get("type") == "connection"]


def test_aucune_faute_de_generateur():
	assert V.controler(list(DOCS.values()), BASE) == []


def test_libelles_des_liens_a_l_endroit():
	assert _liens() and libelles_inverses(_liens(), MONDE) == []


def test_aucune_entree_derobee_vers_les_etages_profonds():
	assert _liens() and entrees_derobees(_liens(), MONDE) == []


def test_l_entree_est_a_cote_d_auxerre_sans_se_superposer():
	auxerre = [n["pos"] for d in MONDE.values() if d.get("type") == "connection"
			   for n in d["nodes"] if n.get("lieu") == V.FRANCE
			   and any(m.get("lieu") == V.AUXERRE for m in d["nodes"])]
	assert auxerre and all(max(abs(a - b) for a, b in zip(p, V.ENTREE_FRANCE)) == 1 for p in auxerre)
	occupants = {d["_id"] for d in MONDE.values() if d.get("type") == "connection"
				 for n in d["nodes"] if n.get("lieu") == V.FRANCE and list(n["pos"]) == V.ENTREE_FRANCE}
	assert occupants == {d["_id"] for d in _liens() if any(n["lieu"] == V.FRANCE for n in d["nodes"])}


def test_seule_l_entree_offre_un_bouton_sur_la_france():
	depuis_france = [d["_id"] for d in _liens() for n in d["nodes"]
					 if n["lieu"] == V.FRANCE and n.get("bouton") is not False]
	assert depuis_france == ["link:france_to_vallon_des_gelees_prairie"]


def test_chaine_des_etages_france_prairie_sous_bois_creux_france():
	dj = DOCS[V.DONJON_ID]
	assert dj["mode"] == "etages" and [b["lieu"] for b in dj["battle_maps"]] == ETAGES
	for i, lid in enumerate(ETAGES):
		assert donjon.donjon_a_etages_de(MONDE[lid], lambda f: [dj]) is dj
		passages = donjon.passages_de_l_etage(_liens(), lid, dj, lambda x: x)
		vers = {p["vers_lieu"]: p["surface"] for p in passages}
		attendus = {ETAGES[i - 1] if i else V.FRANCE: not i}
		if i + 1 < len(ETAGES):
			attendus[ETAGES[i + 1]] = False
		else:
			attendus[V.FRANCE] = True
		assert vers == attendus, lid


def test_les_especes_des_etages():
	salles = {b["lieu"]: b for b in DOCS[V.DONJON_ID]["battle_maps"]}
	assert set(salles[V.PRAIRIE]["especes"]) == {V.LAPIN}
	assert set(salles[V.SOUS_BOIS]["especes"]) == {V.LAPIN, V.SLIME}
	assert all(e in BASE for s in salles.values() for e in s["especes"])


def test_la_composition_du_creux_garantit_la_mere_gelee():
	dj = DOCS[V.DONJON_ID]
	compo = dict(donjon.composition_de(dj, V.CREUX) or [])
	assert compo.get(V.MERE) == 1


def test_grade_debutant_en_cascade():
	dj = DOCS[V.DONJON_ID]
	assert (dj["niveau_min"], dj["niveau_max"]) == (V.NIVEAU_MIN, V.NIVEAU_MAX)
	assert all("niveau_min" not in b and "niveau_max" not in b for b in dj["battle_maps"])


def test_les_etages_sont_des_salles_de_donjon_hors_du_decor_ordinaire():
	for lid in ETAGES:
		d = MONDE[lid]
		assert d["categorie"] == "battle_map" and "donjon" in d["tags"] and "acces" not in d
		assert os.path.isfile(os.path.join(RACINE, "templates", "resources", "battle_maps", d["image"]))


def test_regeneration_idempotente_apres_import():
	relu = dict(BASE, **{d["_id"]: dict(d, _rev="1-x") for d in DOCS.values()})
	sortie = {d["_id"]: d for d in V.generer(relu)}
	assert all(V.sans_rev(relu[k]) == v for k, v in sortie.items())
