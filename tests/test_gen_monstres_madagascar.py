# tests/test_gen_monstres_madagascar.py
#
# Générateur `dev/gen_monstres_madagascar.py` (24/11/2026) : branché sur le moteur de
# gen_monstres_legendes le temps du test (monkeypatch), tables sources complètes, boss hors zone,
# aucun tag interdit en zone, contrôle sur le dump le plus récent (glob). Test du delta retiré
# une fois le lot importé.

import glob
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
sys.path.insert(0, RACINE)
import gen_monstres_madagascar as lot  # noqa: E402


@pytest.fixture
def gen(monkeypatch):
	lot.installer(monkeypatch.setattr)
	return lot.moteur


def _dernier_dump(gen):
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		pytest.skip("aucun dump")
	return {d["_id"]: d for d in gen.armure.charger(dumps[-1]) if isinstance(d, dict) and d.get("_id")}


def test_tables_sources_couvrent_chaque_espece(gen):
	for slug, spec in lot.NOUVELLES.items():
		assert slug in gen.JETONS, slug
		if "humanoide" in spec["tags"]:
			assert gen.KITS.get(slug), slug
		for c in gen.capacites.ATTRIBUTION.get(slug, []):
			assert c in gen.capacites.COMPETENCES, (slug, c)


def test_boss_hors_des_zones_les_autres_places_en_afrique():
	boss = {s for s, spec in lot.NOUVELLES.items() if "boss" in spec["tags"]}
	assert not (set(lot.ZONES) & boss)
	assert set(lot.ZONES) | boss == set(lot.NOUVELLES)
	for entrees in lot.ZONES.values():
		assert all(e.endswith("@A") for e in entrees), entrees


def test_aucun_tag_interdit_en_zone():
	import gen_defauts_zones_biomes as biomes
	for slug in lot.ZONES:
		assert not (set(lot.NOUVELLES[slug]["tags"]) & biomes.TAGS_INTERDITS), slug


def test_prompts_commencent_par_realise_l_image(gen):
	for slug in lot.NOUVELLES:
		assert gen.prompt_de(slug).startswith("Réalise l'image d"), slug


def test_controle_sur_le_dernier_dump(gen):
	base = _dernier_dump(gen)
	assert gen.controler(base) == []
