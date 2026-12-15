"""dev/gen_bibliotheques_lutecia.py — bibliothèque et grande bibliothèque de Lutecia (Auteur, 15/12).

Partie pure (région de la ville injectée, sans Node). Verrouille : le lot n'est importable qu'une
fois portraits ET façades générés (jamais une image manquante en base), les provisoires portent
Lignée et sexe au motif que lit le lot d'images, les deux tenanciers sont de Lignées différentes,
et le gabarit d'image existe pour chaque catégorie (sinon le lot l'ignorerait en silence).
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dev import gen_bibliotheques_lutecia as gen  # noqa: E402
from dev.gen_images_magasins import METIERS, PORTRAIT_GENERIQUE, base_image, quartier_de  # noqa: E402

REPERTOIRE = {
	"PRENOMS": {"defaut": {"M": ["Jean", "Pierre"], "F": ["Anne", "Marie"]}},
	"NOMS": {"defaut": ["Lebrun", "Morel", "Garnier"]},
	"PRENOM_RACE_MUTUALISEE": "humain",
	"PRENOM_MUTUALISE_PROBA": 0.0,
}


def _docs():
	cite = {"_id": gen.CITE, "type": "lieu", "label": "Lutècia", "dimensions": {"x": 6, "y": 4},
			"cells": [[1] * 6 for _ in range(4)]}
	pnj = [{"_id": f"pnj:marchand_{cat}", "type": "pnj"} for cat, _ in gen.BIBLIOTHEQUES]
	porte = {"_id": "link:porte", "type": "connection",
			 "nodes": [{"lieu": gen.CITE, "pos": [0, 0]}, {"lieu": "lieu:dehors", "pos": [0, 0]}]}
	return [cite, porte] + pnj


def _region(cite_doc, portes):
	return {"cases": [[x, y] for y in range(4) for x in range(6)], "taille": 24, "raison": "test"}


def _construire(manifeste=None, pnj=(), towns=()):
	return gen.construire(_docs(), list(pnj), list(towns), REPERTOIRE, manifeste, _region)


def test_sans_images_generees_le_lot_n_est_pas_importable():
	docs, _rapport, complet = _construire()
	assert not complet
	lieux = [d for d in docs if d["type"] == "lieu"]
	assert [l["categorie"] for l in lieux] == [cat for cat, _ in gen.BIBLIOTHEQUES]
	for l in lieux:
		portrait = l["pnj"][0]["portrait"]
		assert PORTRAIT_GENERIQUE.match(portrait), portrait   # Lignée et sexe lus par le lot d'images
		assert base_image(l["image"], gen.CITE) == f"{l['categorie']}_europe_lutecia"
		assert "tags" not in l   # ni 🖋️ Écrire ni livres de contenu (choix de l'auteur)


def test_importable_seulement_quand_portraits_et_facades_sont_sur_le_disque():
	ids = [gen.lieu_id(label) for _, label in gen.BIBLIOTHEQUES]
	man = {"portraits": {i: f"p_{n}.jpg" for n, i in enumerate(ids)},
		   "images": {i: f"f_{n}.jpg" for n, i in enumerate(ids)}}
	pnj, towns = ["p_0.jpg", "p_1.jpg"], ["f_0.jpg", "f_1.jpg"]
	_docs_, _r, complet = _construire(man, pnj, towns[:1])   # une façade manque encore
	assert not complet
	docs, _r, complet = _construire(man, pnj, towns)
	assert complet
	images = {d["_id"]: (d["image"], d["pnj"][0]["portrait"]) for d in docs if d["type"] == "lieu"}
	assert images == {ids[0]: ("f_0.jpg", "p_0.jpg"), ids[1]: ("f_1.jpg", "p_1.jpg")}


def test_tenanciers_de_lignees_differentes_et_tirage_stable():
	a = gen.tirer_tenanciers(random.Random(gen.GRAINE))
	assert a == gen.tirer_tenanciers(random.Random(gen.GRAINE))
	assert len({r for r, _ in a}) == len(gen.BIBLIOTHEQUES)
	assert all(r in gen.LIGNEES and s in "MF" for r, s in a)


def test_cases_hors_portes_et_distinctes():
	docs, _r, _c = _construire()
	cases = [tuple(n["pos"]) for d in docs if d["type"] == "connection" for n in d["nodes"]
			 if n["lieu"] == gen.CITE]
	assert len(set(cases)) == len(gen.BIBLIOTHEQUES) and (0, 0) not in cases


def test_gabarit_et_quartier_de_chaque_bibliotheque():
	for cat, label in gen.BIBLIOTHEQUES:
		assert cat in METIERS, cat   # sans gabarit, `entrees_de_cite` l'ignorerait
		assert quartier_de(label, gen.CITE), label   # le toponyme situe la façade
