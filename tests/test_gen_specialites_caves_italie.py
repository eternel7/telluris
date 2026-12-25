# tests/test_gen_specialites_caves_italie.py — les boissons des caves d'Italie (Rome).
# Tests PURS sur la table : ils valent avant comme après l'import du lot.

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_specialites_caves_auxerre_lutecia as lot_al  # noqa: E402
import gen_specialites_caves_italie as gen  # noqa: E402
import gen_specialites_chartres_rhemi as lot_cr  # noqa: E402

LOT = gen.construire_lot()
RECETTES = [d for d in LOT if d["type"] == "recette"]


def test_ids_uniques_et_distincts_des_autres_caves():
	ids = [d["_id"] for d in LOT]
	assert len(ids) == len(set(ids))
	assert not set(ids) & {d["_id"] for d in lot_al.construire_lot() + lot_cr.construire_lot()}


def test_chaque_boisson_a_sa_recette_de_cave_portee_italie():
	assert {r["objet_final"] for r in RECETTES} == set(gen.PRODUITS)
	for r in RECETTES:
		assert (r["lieu_categorie"], r["lieu_portee"]) == (gen.CAVE, gen.ITALIE)


def test_aucun_intermediaire_reserve_aux_caves_de_france():
	# L'eau-de-vie n'est cuite que sous la France : ici, la recette ne se ferait jamais.
	intrants = {m["item"] for r in RECETTES for m in r["matieres_premieres"]}
	assert "item:Eau_de_vie" not in intrants


def test_boissons_consommables_avec_un_effet():
	for d in LOT:
		if d["type"] == "item":
			assert (d["categorie"], d["sous_categorie"]) == ("consommable", "boisson")
			assert d["effets"]["buffs"] and d["effets"]["duree"] > 0
