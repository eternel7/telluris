# tests/test_intermediaires_lutecia.py
# Intermédiaires d'influence de Lutècia (dev/gen_intermediaires_lutecia.py) : aucune faute, les répliques qui
# supposent un acte passé restent cachées sans lui, les quêtes citées existent, le tenancier reste pnj[0] des
# lieux relus, idempotence. Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20).

import glob
import importlib.util
import json
import os

import pytest

from utils import lint_dialogues, pnj
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_intermediaires_lutecia.py")
	spec = importlib.util.spec_from_file_location("gen_intermediaires_lutecia", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, G.generer(BASE))

NOUVEAUX = (G.BOILEAU, G.MARCEL, G.CLICHY, G.MONTREUIL, G.RAGOT)
# Choix de l'accueil qui supposent un acte passé (quête réussie ou rang de guilde à Lutècia).
MEMOIRE = {G.BOILEAU: "connu", G.MARCEL: "bateliers", G.CLICHY: "saint_denis", G.MONTREUIL: "mu", G.RAGOT: "broche"}


def _visibles(pnj_id, reussies=(), rangs=None):
	contexte = {"quetes_actives": set(), "quetes_reussies": set(reussies), "enigmes_resolues": set(),
				"passages": {}, "flags": {}, "rangs_guilde": rangs or {}}
	return {c["id"] for c in pnj._choix_visibles(DOCS[pnj_id], "accueil", contexte)}


def test_le_generateur_ne_produit_aucune_faute():
	assert G.controler(list(dict(DOCS).values()), BASE) == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for pid in NOUVEAUX:
		assert not lint_dialogues.analyser_doc(DOCS[pid]), pid


def test_aucune_scene_coupee():
	monde = dict(BASE, **dict(DOCS))
	assert lint_dialogues.fautes_scenes_coupees(monde, ids=set(dict(DOCS))) == []


def test_un_inconnu_ne_voit_aucune_reponse_qui_suppose_un_passe():
	for pid, choix_id in MEMOIRE.items():
		assert choix_id not in _visibles(pid), pid


def test_les_actes_du_joueur_ouvrent_la_memoire_des_intermediaires():
	toutes = set(G.QUETES_CITEES)
	rang_a = {G.LUTECIA: "A"}
	for pid, choix_id in MEMOIRE.items():
		assert choix_id in _visibles(pid, reussies=toutes, rangs=rang_a), pid


def test_les_quetes_citees_sont_des_offres_du_dump():
	assert set(G.QUETES_CITEES) <= G.offres_ecrites(BASE)


def test_chaque_intermediaire_est_present_dans_son_lieu():
	lieux = {G.BOILEAU: G.MAISON, G.MARCEL: G.GREVE, G.CLICHY: G.MONTMARTRE, G.MONTREUIL: G.ARCHES, G.RAGOT: G.COUR}
	for pid, lieu in lieux.items():
		assert pid in [p["character"] for p in DOCS[lieu]["pnj"]], (pid, lieu)


def test_le_tenancier_reste_en_tete_des_lieux_relus():
	for lieu in G.RELUS:
		avant = BASE[lieu].get("pnj") or []
		if avant:
			assert DOCS[lieu]["pnj"][0] == avant[0], lieu


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in dict(DOCS).items()})
	assert [G.sans_rev(d) for d in G.generer(relu)] == [G.sans_rev(d) for d in dict(DOCS).values()]
