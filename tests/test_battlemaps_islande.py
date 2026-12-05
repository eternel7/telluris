# tests/test_battlemaps_islande.py
# Les quatre cartes de combat des sols d'Islande (dev/gen_battlemaps_islande.py). Valable AVANT comme APRÈS
# l'import : les docs sont rebâtis par `generer` (docs complets, jamais le delta) sur le dump le plus récent,
# et aucun contrôle ne suppose qu'une carte est absente de la base.

import glob
import importlib.util
import json
import os

import pytest

from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


S = _charger("gen_battlemaps_islande")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Zones de l'île (gen_zones_islande) que ces cartes doivent servir.
ZONES_ISLANDE = ("zone:lande", "zone:lande_arctique", "zone:glacier", "zone:volcan", "zone:fjord",
				 "zone:falaise_cotiere", "zone:source_thermale", "zone:tourbiere")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, S.generer(BASE))
	MONDE = {**BASE, **dict(DOCS)}

IDS = [s["id"] for s in S.SOLS.values()]


def _cartes_ordinaires():
	"""Le pool de `combat.select_battle_map` : battle maps à grille, hors donjon et hors pont de navire."""
	return [d for d in MONDE.values() if d.get("type") == "lieu" and d.get("categorie") == "battle_map"
			and d.get("cells") and not {"donjon", "en_mer"} & set(d.get("tags") or [])]


def test_le_generateur_ne_produit_aucune_faute():
	assert S.controler([DOCS[i] for i in IDS]) == []


def test_chaque_grille_est_d_un_seul_tenant():
	for i in IDS:
		cells = DOCS[i]["cells"]
		cases = {(x, y) for y, ligne in enumerate(cells) for x, c in enumerate(ligne) if c in (1, 3, 5)}
		depart = next(iter(cases))
		vus, pile = {depart}, [depart]
		while pile:
			x, y = pile.pop()
			for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
				if v in cases and v not in vus:
					vus.add(v)
					pile.append(v)
		assert vus == cases, i


@pytest.mark.parametrize("zone_id", ZONES_ISLANDE)
def test_chaque_zone_de_l_ile_tire_d_abord_une_carte_d_islande(zone_id):
	"""Sélection pondérée par tags communs : la carte la mieux placée pour la zone est islandaise."""
	zone = MONDE.get(zone_id)
	if not zone:
		pytest.skip(f"{zone_id} absente du dump")
	terrain = set(zone.get("terrain_tags") or [])
	poids = {d["_id"]: len(terrain & set(d.get("tags") or [])) for d in _cartes_ordinaires()}
	meilleur = max(poids.values())
	assert meilleur > 0 and any(poids[i] == meilleur for i in IDS), zone_id


def test_regeneration_idempotente_apres_import():
	relu = dict(BASE, **{i: dict(DOCS[i], _rev="1-x") for i in IDS})
	assert {d["_id"]: d for d in S.generer(relu)} == {i: DOCS[i] for i in IDS}


def test_une_grille_retouchee_en_base_fait_foi():
	retouchee = dict(DOCS[IDS[0]], cells=[[1] * S.L for _ in range(S.H)])
	sortie = {d["_id"]: d for d in S.generer(dict(BASE, **{IDS[0]: retouchee}))}
	assert sortie[IDS[0]]["cells"] == retouchee["cells"]


def test_chaque_sol_a_son_prompt_de_battlemap():
	I = _charger("gen_images_quetes_islande")
	entrees = {cle: (genre, base, prompt) for cle, genre, base, _t, prompt in I.ENTREES}
	for cle, sol in S.SOLS.items():
		genre, base, prompt = entrees[f"sol_{cle}"]
		assert genre == "battlemap" and sol["image"] == base + "01.webp"
		assert prompt.startswith("Réalise l'image") and prompt.endswith(I.H.BATTLEMAP)
		assert sol["scene"] in prompt
