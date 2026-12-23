"""dev/gen_poids_pa_torse.py — tables (avant, après) figées : DIFF seul, relance sans effet,
retouche à la main respectée. Docs fabriqués ici : aucun dump lu, l'import ne peut rien casser."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dev import gen_poids_pa_torse as gen

PIECES = {"Base": {"poids": ([10, 14], [9, 12]), "bonus_pa": (13, 15)}, "Souple": {"bonus_pa": (5, 4)}}
VARIANTES = {"Base_1": (16, 18)}


def _doc(slug, **kw):
	return {"_id": "item:" + slug, "_rev": "1-a", "type": "item", "slots": ["torse"], **kw}


def _docs():
	return [_doc("Base", poids=[10, 14], bonus_pa=13, description="gardée"),
			_doc("Souple", poids=[2, 4], bonus_pa=5),
			_doc("Base_1", poids=[10, 14], bonus_pa=16, fabrication={"base_item": "item:Base"})]


def _gen(docs):
	return gen.generer(docs, PIECES, VARIANTES)


def test_diff_puis_relance_sans_effet():
	sortie, erreurs, avert = _gen(_docs())
	d = {x["_id"]: x for x in sortie}
	assert erreurs == [] and avert == []
	assert d["item:Base"] == {"_id": "item:Base", "type": "item", "slots": ["torse"], "poids": [9, 12],
							  "bonus_pa": 15, "description": "gardée"}
	assert d["item:Souple"]["bonus_pa"] == 4
	# La variante suit la hausse de PA, jamais le poids.
	assert d["item:Base_1"]["bonus_pa"] == 18 and d["item:Base_1"]["poids"] == [10, 14]
	assert _gen(sortie) == ([], [], [])


def test_retouche_a_la_main_laissee_et_signalee():
	docs = _docs()
	docs[1]["bonus_pa"] = 9
	sortie, erreurs, avert = _gen(docs)
	assert erreurs == [] and len(avert) == 1
	assert "item:Souple" not in {x["_id"] for x in sortie}


def test_base_absente_refuse_variante_absente_ou_inconnue_signalee():
	assert _gen(_docs()[1:])[1]
	docs = _docs()[:2] + [_doc("Base_2", bonus_pa=14, fabrication={"base_item": "item:Base"})]
	_, erreurs, avert = _gen(docs)
	assert erreurs == [] and len(avert) == 2


def test_tables_coherentes():
	hausses = {s for s, c in gen.PIECES.items() if c.get("bonus_pa", (0, 0))[1] > c.get("bonus_pa", (0, 0))[0]}
	for slug, (avant, apres) in gen.VARIANTES.items():
		base = slug.rsplit("_", 1)[0]
		assert base in hausses
		b0, b1 = gen.PIECES[base]["bonus_pa"]
		assert apres - avant == b1 - b0
	# Seuils du malus de vitesse (14 et 20 kg de poids minimal, décision du 10/10) : aucune pièce
	# n'en franchit un vers le HAUT (il lui faudrait alors un malus que ce lot ne pose pas).
	mini = lambda p: p[0] if isinstance(p, list) else p
	for c in gen.PIECES.values():
		if "poids" in c:
			a, b = map(mini, c["poids"])
			assert all(a >= s or b < s for s in (14, 20))
