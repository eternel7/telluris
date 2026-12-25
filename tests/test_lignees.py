# Les sept Lignées des générateurs (dev/lignees.py) : cinq égales, Félins et Oni minoritaires (Auteur, 25/12/2026).
import glob
import json
import os
import random
import sys
from collections import Counter

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gabarits_rome as rome  # noqa: E402
import gen_images_magasins as images  # noqa: E402
import gen_images_nuit_fetes as nuit  # noqa: E402
import gen_orleans_magasins as orleans  # noqa: E402
import lignees  # noqa: E402


def test_poids_du_jeu():
	dump = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		races = next(d for d in json.load(f)["docs"] if d["_id"] == "rules:races")["value"]
	assert lignees.POIDS == {r["id"]: r.get("frequence", 1.0) for r in races}


def test_chaque_table_connait_les_sept():
	for table in (images.LIGNEES, images.LIGNEES_EN, images.TAILLES, images.CLIENTS, images.PEUPLES_EN, nuit.LIGNEES):
		assert set(table) == set(lignees.POIDS)
	for r in lignees.POIDS:
		assert images.PORTRAIT_GENERIQUE.match(f"marchand_{r}_f_cave01.jpg").group(1) == r


def test_minoritaires_au_tirage_et_au_choix_de_portrait():
	rng = random.Random(1)
	tires = Counter(lignees.tirer(rng) for _ in range(5000))
	dispo = [(f"marchand_{r}_m_cave01.webp", r, "M") for r in lignees.POIDS]
	choisis = {}
	for _ in range(540):                        # 100 tours des poids (5 × 1 + 2 × 0,2 = 5,4)
		orleans.choisir_portrait(dispo, choisis, rng)
	for compte in (tires, choisis):
		assert 0 < max(compte[r] for r in lignees.MINORITAIRES) < min(
			compte[r] for r in lignees.POIDS if r not in lignees.MINORITAIRES) / 2


def test_rome_a_ses_felins_et_ses_oni_dans_chaque_visage():
	labels = {b[1] for b in rome.SAINTE + rome.IVRE + rome.PEUPLE}
	assert set(rome.TENANCIERS_ECRITS) <= labels
	for r in lignees.MINORITAIRES:
		assert {rome.visage(l) for l, (race, _) in rome.TENANCIERS_ECRITS.items() if race == r} == set(rome.VISAGES)
