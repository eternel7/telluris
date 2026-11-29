# tests/test_gen_monstres_legendes.py
#
# Générateur `dev/gen_monstres_legendes.py` (bestiaire des légendes du monde, 17/11/2026) : tables
# sources complètes, prompts conformes au gabarit. Le contrôle sur données réelles lit le dump le
# plus récent par glob (CLAUDE.md §20 : jamais de `*_a_importer.json`). Les tests du delta ont été
# retirés une fois le lot importé (ils ne pouvaient plus que s'ignorer).

import glob
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
sys.path.insert(0, RACINE)
import gen_monstres_legendes as gen  # noqa: E402

BOSS = {"nuckelavee", "inkanyamba", "gashadokuro", "mngwa", "mokele_mbembe", "roc"}
DONJON_SEUL = {"slime", "mere_gelee", "lapin_cornu"}  # créatures de donjon (Auteur, 17/11)


def _dernier_dump():
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		pytest.skip("aucun dump")
	return {d["_id"]: d for d in gen.armure.charger(dumps[-1]) if isinstance(d, dict) and d.get("_id")}


def test_tables_sources_couvrent_chaque_espece():
	for slug, spec in gen.NOUVELLES.items():
		assert slug in gen.JETONS, slug
		if "humanoide" in spec["tags"]:
			assert gen.KITS.get(slug), slug
		for c in gen.capacites.ATTRIBUTION.get(slug, []):
			assert c in gen.capacites.COMPETENCES, (slug, c)


def test_boss_et_creatures_de_donjon_hors_des_zones():
	assert not (set(gen.ZONES) & (BOSS | DONJON_SEUL))
	for slug in BOSS:
		assert "boss" in gen.NOUVELLES[slug]["tags"], slug
	assert set(gen.ZONES) | BOSS | DONJON_SEUL == set(gen.NOUVELLES)


def test_qilin_et_baku_fuient():
	for slug in ("qilin", "baku"):
		assert any(t.startswith("ia_fuyard") for t in gen.capacites.IA[slug]), slug


def test_prompt_conforme_au_gabarit():
	for slug in gen.NOUVELLES:
		p = gen.prompt_de(slug)
		assert p.startswith("Réalise l'image d"), slug
		assert p.endswith(gen.STYLE), slug  # bloc 0.1 EN ENTIER (Auteur, 13/10)
		assert "80 %" in p and "pur, sans dégradé" in p, slug


def test_controle_sur_le_dernier_dump():
	base = _dernier_dump()
	assert gen.controler(base) == []


