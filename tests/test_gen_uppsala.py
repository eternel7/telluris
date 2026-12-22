# tests/test_gen_uppsala.py
# Uppsala (dev/gen_uppsala.py) : ÉTAT FINAL (dump + lot), vrai avant comme après l'import (CLAUDE.md § 14 bis).

import glob
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RACINE, os.path.join(RACINE, "dev")]

if not glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")):
	pytest.skip("aucun dump dans jsons/", allow_module_level=True)

from dev import gen_grille_image as ggi  # noqa: E402
from dev import gen_uppsala as U  # noqa: E402
from dev import uppsala_grille as G  # noqa: E402
from tests.libelles_liens import libelles_inverses  # noqa: E402
from tests.retours_donjon import entrees_derobees  # noqa: E402
from utils.lint_dialogues import analyser  # noqa: E402

BASE = {d["_id"]: d for d in ggi.charger_dump(None)}
ERREURS = []
LOT = {d["_id"]: d for d in U.tous(BASE, ERREURS)}
MONDE = {**BASE, **LOT}
LIENS = [d for d in LOT.values() if d["_id"].startswith("link:")]


def zone_marchable(depart):
	"""Terrain 1 seul : la règle des flèches de /play."""
	cells = [[1 if v == 1 else 0 for v in ligne] for ligne in LOT[U.CITE]["cells"]]
	return U.zone_de(cells, depart)


def test_le_lot_est_sans_faute_et_ne_ressort_pas_une_fois_importe():
	assert ERREURS == []
	apres, erreurs = U.generer(MONDE)
	assert (apres, erreurs) == ([], [])


def test_la_palissade_ne_se_passe_qu_aux_portes():
	dedans, dehors = zone_marchable(G.REPERES["place"]), zone_marchable(G.ENTREES[0][2])
	assert dedans and dehors and not dedans & dehors
	for nom, hors, dans in G.PORTES:
		assert hors in dehors and dans in dedans, nom


def test_chaque_connexion_pose_ses_deux_bouts_sur_une_case_marchable():
	zones = zone_marchable(G.REPERES["place"]) | zone_marchable(G.ENTREES[0][2])
	for lien in LIENS:
		for noeud in lien["nodes"]:
			lieu, (x, y) = MONDE[noeud["lieu"]], noeud["pos"]
			if lieu.get("cells"):
				assert lieu["cells"][y][x] == 1, (lien["_id"], noeud)
			if noeud["lieu"] == U.CITE:
				assert (x, y) in zones, (lien["_id"], noeud)


def test_boutons_a_l_endroit_et_aucune_entree_derobee():
	assert libelles_inverses(LIENS, MONDE) == []
	assert [f for f in entrees_derobees(LIENS, MONDE) if "uppsala" in f[0]] == []


def test_la_cite_est_ouverte_et_seuls_les_tertres_demandent_le_rang_a():
	assert not LOT[U.CITE].get("acces")
	gardes = {i for i, d in LOT.items() if any("rang_min" in c and c["rang_min"]["rang"] == U.RANG_TERTRES
		for c in (d.get("acces") or {}).get("conditions", []))}
	assert gardes == {U.salle_id(salles[0][0]) for _n, _d, _g, salles, _b in U.TERTRES.values()}


def test_les_trois_tertres_sont_mandates_et_gardes_au_meme_fort():
	donjons = {d["_id"] for d in LOT.values() if d.get("type") == "donjon"}
	mandates = set(U.PNJ["ingigerdr"]["services"]["commission"]["donjons"])
	assert donjons == mandates == {f"donjon:uppsala_tertre_{t}" for t in U.TERTRES}
	assert {LOT[d]["portail"] for d in donjons} == {U.FORT}
	for d in donjons:
		for salle in LOT[d]["battle_maps"]:
			assert all(e in MONDE for e in salle["composition"]) and "donjon" in LOT[salle["lieu"]]["tags"]


def test_images_presentes_et_dialogues_propres():
	base = os.path.join(RACINE, "templates", "resources")
	existe = lambda f, *dossiers: any(os.path.exists(os.path.join(base, d, f)) for d in dossiers)  # noqa: E731
	for d in LOT.values():
		if d.get("type") in ("lieu", "espece"):
			assert existe(d["image"], "towns", "maps", "battle_maps", "monsters"), d["_id"]
		for entree in d.get("pnj", []):
			assert entree["character"] in MONDE and existe(entree["portrait"], "pnj"), entree
	bilan = analyser([d for d in LOT.values() if d.get("type") in ("pnj", "lieu")])
	assert not bilan["erreurs"], bilan["erreurs"]


def test_nidaros_a_une_porte_vers_l_est():
	sanctuaire = MONDE[U.NIDAROS]
	assert "On ne sort pas d'ici" not in sanctuaire["texte"]
	assert any({n["lieu"] for n in l["nodes"]} == {U.PAYS, U.NIDAROS} for l in LIENS)
	avant = {k: v for k, v in BASE[U.NIDAROS].items() if k not in ("_rev", "texte")}
	assert {k: v for k, v in LOT[U.NIDAROS].items() if k != "texte"} == avant


def test_gangleri_n_est_jamais_nomme_autrement():
	textes = str(LOT["pnj:gangleri_au_banc_du_fond"])
	assert "Odin" not in textes and "Óðinn" not in textes
