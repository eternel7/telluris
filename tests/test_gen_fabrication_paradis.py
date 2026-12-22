"""dev/gen_fabrication_paradis.py — débouchés des dépouilles du Paradis (Auteur, 22/12/2026).

Passe AVANT comme APRÈS l'import du lot (CLAUDE.md § 14 bis), que celui des quêtes du Paradis soit
en base ou non : on affirme l'état final (dump + lot) et l'idempotence.
"""

import glob
import json
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gen_fabrication_matieres as gfm  # noqa: E402
import gen_fabrication_paradis as gen  # noqa: E402
import gen_monstres_paradis as monstres  # noqa: E402
import gen_trophees  # noqa: E402
import paradis_table  # noqa: E402
from utils import carcasse, fabrication  # noqa: E402

DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not DUMPS, reason="aucun dump sous jsons/")


@pytest.fixture(scope="module")
def docs():
	with open(DUMPS[-1], encoding="utf-8") as f:
		return json.load(f)["docs"]


@pytest.fixture(scope="module")
def monde(docs):
	m = {d["_id"]: d for d in docs}
	m.update({d["_id"]: d for d in gen.generer(docs)})
	return m


def _pieces(item_id, monde):
	"""La dépouille et tout ce que le jeu en débite ; échoue si le moteur devait créer un doc."""
	def interdit(doc):
		raise AssertionError("%s serait créé en jeu, sans bloc" % doc["_id"])
	doc = carcasse.assurer_decoupe(monde[item_id], monde.get, interdit)
	yield monde[item_id]
	for e in carcasse.entrees_decoupe(doc):
		yield from _pieces(e["item"], monde)


def test_chaque_piece_de_chaque_depouille_apporte_et_entre_quelque_part(monde):
	for slug in paradis_table.ESPECES:
		for doc in _pieces("item:" + slug, monde):
			assert fabrication.apporte(doc), doc["_id"]
			assert [t for t in doc["tags"] if t.startswith(gfm.TAG_FABRICATION_PREFIXE)], doc["_id"]
			assert doc["source_espece"] == "espece:" + slug


def test_tout_ange_est_couvert_au_palier_de_sa_dangerosite(monde):
	especes = {i.split(":", 1)[1]: d for i, d in monde.items()
			   if i.startswith("espece:") and "ange" in (d.get("tags") or [])}
	especes.update({s: d for s, d in monstres.NOUVELLES.items() if s not in especes})
	assert set(especes) == set(paradis_table.ESPECES)
	for slug, d in especes.items():
		assert paradis_table.ESPECES[slug][0] == gen_trophees.palier_espece(d), slug


def test_le_morceau_dun_boss_porte_le_bloc_decide_de_sa_partie():
	for slug, ligne in paradis_table.ESPECES.items():
		if ligne[5]:
			for p in ligne[4]:
				partie = gfm.MATIERES["item:%s_%s" % (slug, p)]
				assert gfm.MATIERES["item:%s_%s_morceau" % (slug, p)] == partie


def test_cupidon_se_decoupe_en_enfant_aile(monde):
	parties = {e["item"] for e in monde["item:cupidon"]["decoupe"]}
	assert "item:cupidon_aile" in parties and "item:cupidon_queue" not in parties


def test_une_plume_deja_en_base_garde_ses_retouches(monde):
	retouche = dict(monde, **{"item:michel": dict(monde["item:michel"], description="Retouchée.")})
	assert gen.generer(list(retouche.values())) == []
	sans_bloc = {k: v for k, v in retouche["item:michel"].items() if k != "fabrication"}
	(doc,) = gen.generer(list(dict(monde, **{"item:michel": sans_bloc}).values()))
	assert doc["description"] == "Retouchée." and fabrication.apporte(doc)


def test_relance_apres_import_rend_un_lot_vide(monde):
	assert gen.generer(list(monde.values())) == []
