# tests/test_gen_specialites_italie.py — mets et objets d'Italie (Rome).
# Tests PURS sur la table : ils valent avant comme après l'import du lot.

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_specialites_caves_italie as lot_caves  # noqa: E402
import gen_specialites_italie as gen  # noqa: E402

LOT = gen.construire_lot()
ITEMS = {d["_id"]: d for d in LOT if d["type"] == "item"}
RECETTES = [d for d in LOT if d["type"] == "recette"]


def test_ids_uniques_et_distincts_des_boissons():
	ids = [d["_id"] for d in LOT]
	assert len(ids) == len(set(ids))
	assert not set(ids) & {d["_id"] for d in lot_caves.construire_lot()}


def test_chaque_specialite_a_sa_recette_portee_italie():
	assert [r["objet_final"] for r in RECETTES] == list(gen.METS) + list(gen.OBJETS)
	assert {r["lieu_portee"] for r in RECETTES} == {gen.ITALIE}


def test_les_matieres_neuves_restent_des_feuilles_et_servent():
	# Produite par une recette, une matière ne serait plus livrée : tout ce qui la cite se figerait.
	intrants = {m.get("item") for r in RECETTES for m in r["matieres_premieres"]}
	for slug in gen.MATIERES:
		assert slug not in {r["objet_final"] for r in RECETTES}
		assert "item:" + slug in intrants


def test_aucune_specialite_n_en_attend_une_autre():
	intrants = {m.get("item") for r in RECETTES for m in r["matieres_premieres"]}
	assert not intrants & {"item:" + r["objet_final"] for r in RECETTES}


def test_pas_de_farine_du_boulanger_hors_du_four():
	for r in RECETTES:
		if r["lieu_categorie"] != "boulangerie":
			assert "item:farine_de_froment" not in {m.get("item") for m in r["matieres_premieres"]}


def test_les_mets_ont_un_effet_et_les_objets_portes_un_emplacement():
	for slug in gen.METS:
		d = ITEMS["item:" + slug]
		assert d["categorie"] == "consommable" and d["effets"]["duree"] > 0
	for slug in gen.OBJETS:
		d = ITEMS["item:" + slug]
		assert d["slots"] if d["categorie"] in ("arme", "armure") else d["effets"]
