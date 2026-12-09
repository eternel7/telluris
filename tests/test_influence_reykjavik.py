# tests/test_influence_reykjavik.py
# Influence de Reykjavik (dev/gen_influence_reykjavik.py) : dix personnalités jouables, intermédiaires présents
# dans leur antichambre et qui l'ouvrent dès l'accueil, mémoire cachée sans l'acte, linter propre, aucune scène
# coupée, portes libres, tenancier en tête des lieux relus, Auðr commandeure, portraits partout sauf le chef de la
# pègre, images alignées sur le lot, régénération idempotente. Docs rebâtis sur le dump le PLUS RÉCENT (glob, §20).

import glob
import importlib.util
import json
import os

import pytest

from utils import influence, lint_dialogues, pnj
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_influence_reykjavik")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	TOUS = G.generer(BASE)
	DOCS = VueGeneree(BASE, G.delta(BASE, TOUS))
	MONDE = dict(BASE, **{d["_id"]: d for d in TOUS})

PIDS = [p[0] for p in G.PERSONNALITES]
INTERMS = [p[3] for p in G.PERSONNALITES]
NEUFS = [d["_id"] for d in G.intermediaires_neufs()]
# Choix de l'accueil qui supposent un acte passé (quête réussie).
MEMOIRE = {G.HALLGERDR: "cairn", G.ERPR: "lance", G.ODDI: "aelis", G.BJARNI: "remonte", G.STEINVOR: "chant",
		   G.ARINBJORN: "malebranche", G.GLAUMR: "demon"}


def _visibles(pnj_id, reussies=()):
	contexte = {"quetes_actives": set(), "quetes_reussies": set(reussies), "enigmes_resolues": set(),
				"passages": {}, "flags": {}, "rangs_guilde": {}}
	return {c["id"] for c in pnj._choix_visibles(MONDE[pnj_id], "accueil", contexte)}


def test_dix_sieges_une_personnalite_chacun():
	assert len(PIDS) == len(set(PIDS)) == 10
	assert len({p[1] for p in G.PERSONNALITES}) == 10


def test_chaque_personnalite_est_jouable():
	for pid in PIDS:
		assert influence.fautes_personnalite(MONDE[pid]) == [], pid
		assert MONDE[pid]["influence"]["cite"] == G.REYKJAVIK
	assert G.IL.verifier(MONDE, [MONDE[p] for p in PIDS]) == []


def test_aucune_faute_hors_images_attendues():
	fautes = [f for f in G.verifier(BASE, TOUS) if "portrait absent" not in f and "image de lieu absente" not in f]
	assert fautes == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for pid in set(INTERMS):
		assert not lint_dialogues.analyser_doc(MONDE[pid]), pid


def test_aucune_scene_coupee():
	assert lint_dialogues.fautes_scenes_coupees(MONDE, ids=set(INTERMS)) == []


def test_l_intermediaire_ouvre_l_antichambre_de_sa_personnalite_des_l_accueil():
	for pid, interm in zip(PIDS, INTERMS):
		noeuds = MONDE[interm]["dialogue"]["noeuds"]
		ouvrants = [c for c in noeuds["accueil"]["choix"] if c.get("influence") == pid]
		assert len(ouvrants) == 1 and ouvrants[0]["id"] == "antichambre", pid
		assert "antichambre" in _visibles(interm), pid
		assert noeuds["accueil"]["choix"][-1]["id"] != "antichambre"


def test_chaque_intermediaire_est_present_dans_son_antichambre():
	for pid, interm in zip(PIDS, INTERMS):
		lieu = MONDE[pid]["influence"]["antichambre"]
		assert interm in [p.get("character") for p in MONDE[lieu].get("pnj") or []], (pid, lieu)


def test_un_inconnu_ne_voit_aucune_reponse_qui_suppose_un_passe():
	for pid, choix_id in MEMOIRE.items():
		assert choix_id not in _visibles(pid), pid
		assert choix_id in _visibles(pid, reussies=set(G.QUETES_CITEES)), pid


def test_le_tenancier_reste_en_tete_des_lieux_relus():
	for lieu in G.RELUS:
		avant = BASE[lieu].get("pnj") or []
		if avant:
			assert MONDE[lieu]["pnj"][0] == avant[0], lieu


def test_les_docs_relus_ne_changent_que_ce_qui_est_voulu():
	# Hallveig : seul le bloc `influence` ; Auðr : le bloc et sa description de commandeure (Auteur, 08/12).
	# Le bloc est retiré des DEUX côtés : une fois importé, le dump le porte aussi.
	hors = lambda d, cles: {k: v for k, v in d.items() if k not in cles}
	assert hors(MONDE[G.GUILDE], ("influence",)) == hors(G.sans_rev(BASE[G.GUILDE]), ("influence",))
	audr = hors(MONDE[G.PALADINS], ("influence", "description"))
	assert audr == hors(G.sans_rev(BASE[G.PALADINS]), ("influence", "description"))
	assert MONDE[G.PALADINS]["description"].startswith("Commandeure des Paladins")


def test_portrait_pour_chaque_personnalite_sauf_le_chef_jamais_vu():
	for pid in PIDS:
		assert bool(MONDE[pid].get("portrait")) == (pid != G.PEGRE), pid
	presents = {p.get("character") for L in MONDE.values() if L.get("type") == "lieu" for p in L.get("pnj") or []}
	for pid in set(PIDS) - set(BASE):
		assert pid not in presents and "dialogue" not in MONDE[pid], pid


def test_les_images_attendues_sont_celles_du_lot():
	img = _charger("gen_images_influence_reykjavik")
	il = G.IL
	voulues = ({v.rsplit(".", 1)[0] for v in G.PORTRAITS.values()}
			   | {v.rsplit(".", 1)[0] for vs in G.IMAGES_LIEUX.values() for v in vs}
			   | {v[1].rsplit(".", 1)[0] for v in il.IDENTITES.values()})
	assert voulues == set(img.TOUT)
	assert len(img.TOUT) <= img.PLAFOND
	assert {d["portrait"] for d in il.personnalites_avec_portrait(BASE)} == {v[1] for v in il.IDENTITES.values()}


def test_les_quetes_citees_sont_des_offres_du_dump():
	assert set(G.QUETES_CITEES) <= G.IM.offres_ecrites(BASE)


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in MONDE.items() if i in {x["_id"] for x in TOUS}})
	assert G.delta(relu, G.generer(relu)) == []
