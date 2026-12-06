# tests/test_gen_localisation_armes.py — localisation des armes et armures (portée en LISTE) et
# armes neuves. Tests PURS sur les tables et sur `construire`, avec un mini-dump bâti ici :
# `main()` n'est pas exécuté (ses garde-fous sur le vrai dump tournent à la génération).

import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_localisation_armes as gen  # noqa: E402
from utils import marche  # noqa: E402


def _mini_dump() -> list:
	"""Tous les lieux de portée, les matières des recettes neuves, et chaque objet à localiser
	avec une recette mondiale."""
	lieux = set().union(*(set(p) for p in gen.EXOTIQUES.values()), gen.EUROPE, gen.JAPON_COREE,
						*(set(n[2]) for n in gen.NOUVELLES.values()))
	docs = [{"_id": l, "type": "lieu", "categorie": "pays"} for l in sorted(lieux)]
	cles = {c for n in gen.NOUVELLES.values() for c, _q in n[1]}
	docs += [{"_id": marche.matiere_item_id(c), "type": "item"} for c in sorted(cles)]
	for slug in gen.portees_voulues():
		docs.append({"_id": "item:" + slug, "type": "item"})
		docs.append({"_id": "recette:x_" + slug.lower(), "type": "recette",
					 "lieu_categorie": "armurerie", "objet_final": slug,
					 "matieres_premieres": [{"sous_categorie": "fer", "quantite": 1}]})
	return docs


def test_aucun_objet_classe_deux_fois_ni_deja_cree():
	assert not set(gen.EXOTIQUES) & set(gen.EUROPEENNES)
	assert [s for s, n in Counter(gen.EUROPEENNES).items() if n > 1] == []
	assert not set(gen.NOUVELLES) & set(gen.portees_voulues())


def test_echelle_des_espadons():
	# Auteur 06/12 : chaque cran plus lourd (F exigée) et plus destructeur que le précédent.
	base = {"restriction": {"F": 22}, "bonus_degats": 5, "bonus_degats_dice": 10, "poids": 3.5}  # Épée à deux mains
	zw, bi = gen.NOUVELLES["Zweihander"][0], gen.NOUVELLES["Bidenhander"][0]
	for petit, grand in ((base, zw), (zw, bi)):
		assert grand["restriction"]["F"] > petit["restriction"]["F"]
		assert grand["poids"] > petit["poids"]
		assert (grand["bonus_degats"], grand["bonus_degats_dice"]) > (petit["bonus_degats"], petit["bonus_degats_dice"])


def test_construire_pose_les_portees_puis_rejeu_vide():
	docs = _mini_dump()
	delta, erreurs, stats = gen.construire(docs, marche)
	assert erreurs == []
	assert stats["items"] == stats["recettes_neuves"] == len(gen.NOUVELLES)
	assert stats["recettes_portees"] == len(gen.portees_voulues())
	par_id = {d["_id"]: d for d in delta}
	assert par_id["recette:x_katana"]["lieu_portee"] == gen.JAPON
	assert par_id["recette:x_claymore"]["lieu_portee"] == gen.EUROPE
	assert marche.portees_recette(par_id["recette:armurerie_zhanmadao"]) == tuple(gen.CHINE)
	# Base à jour : plus rien à importer.
	vus = {d["_id"]: d for d in docs} | par_id
	delta2, erreurs2, _ = gen.construire(list(vus.values()), marche)
	assert erreurs2 == [] and delta2 == []


def test_une_recette_deja_portee_ailleurs_n_est_pas_ecrasee():
	docs = _mini_dump()
	for d in docs:
		if d["_id"] == "recette:x_katana":
			d["lieu_portee"] = "lieu:reykjavik"
	_delta, erreurs, _ = gen.construire(docs, marche)
	assert any("recette:x_katana" in e for e in erreurs)
