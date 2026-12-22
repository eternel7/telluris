# tests/test_gen_artisans_legende.py
# Lot 1 des artisans de légende (dev/gen_artisans_legende.py) : contrôles du générateur, trois états de Brokkr,
# la scène du soufflet, les rumeurs, la forge. Docs rebâtis sur le dump le PLUS RÉCENT (glob), jamais sur le
# fichier à importer ; valable avant comme après l'import.

import glob
import importlib.util
import json
import os

import pytest

from models import character_stats
from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree
from utils import artisans_legende, commande, horaires, lint_dialogues, marche, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("gen_artisans_legende",
											   os.path.join(RACINE, "dev", "gen_artisans_legende.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, G.generer(BASE))

RUMEURS = {G.HALTE: G.HRAFNHILDR, G.LONG_NAVIRE: G.EYVINDR, G.ARSENAL: G.YRSA, G.ENCLUME: G.DOLGR, G.CUIR: G.SALGERDR}


def _visibles(pid, noeud="accueil", actives=(), reussies=(), **flags):
	doc = DOCS[pid]
	ctx = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags}
	return {c["id"] for c in pnj._choix_visibles(doc, noeud, ctx)}


def test_le_generateur_ne_produit_aucune_faute():
	docs = list(DOCS.values())
	assert G.V.controler(docs, BASE) == []
	assert G.controler_cases(docs, BASE) == []
	for d in docs:
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in DOCS.items()})
	regen = {d["_id"]: d for d in G.generer(relu)}
	assert all(DOCS[i] == d for i, d in regen.items())


def test_chaque_bouton_mene_ou_il_le_dit():
	liens = [d for d in DOCS.values() if d.get("type") == "connection"]
	assert len(liens) == len(G.liens()) and libelles_inverses(liens, {**BASE, **DOCS}) == []


def test_les_lieux_relus_gardent_leurs_autres_pnj():
	for lieu, neuf in RUMEURS.items():
		avant = [e["character"] for e in BASE[lieu].get("pnj") or [] if e["character"] != neuf]
		apres = [e["character"] for e in DOCS[lieu]["pnj"]]
		assert neuf in apres and [c for c in apres if c != neuf] == avant


def test_les_trois_etats_de_brokkr():
	q = G.Q_SOUFFLET
	assert "demande" in _visibles(G.BROKKR, apport_offert=True)
	en_cours = _visibles(G.BROKKR, actives=[q], apport_en_cours=True)
	assert "rappel" in en_cours and not en_cours & {"demande", "braise", "travail"}
	pret = _visibles(G.BROKKR, actives=[q], apport_en_cours=True, apport_possible=True)
	assert "braise" in pret and "rappel" not in pret
	fini = _visibles(G.BROKKR, reussies=[q])
	assert "travail" in fini and not fini & {"demande", "braise", "rappel"}


def test_seul_le_dernier_souffle_remet_la_braise():
	"""Chasser la mouche ramène au premier souffle, sans rien coûter ; seul l'endurer jusqu'au bout réussit."""
	noeuds = DOCS[G.BROKKR]["dialogue"]["noeuds"]
	remises = [(n, c["id"]) for n, d in noeuds.items() for c in d.get("choix") or []
			   if (c.get("action") or {}).get("op") == "remettre"]
	assert remises == [("paupiere", "tenir")]
	for etape, suite in (("main", "cou"), ("cou", "paupiere")):
		par_id = {c["id"]: c for c in noeuds[etape]["choix"]}
		assert par_id["tenir"]["next"] == suite
	for etape in ("main", "cou", "paupiere"):
		for c in noeuds[etape]["choix"]:
			if c["id"] != "tenir":
				assert c["next"].startswith("gachee_") and "action" not in c
				assert {x["next"] for x in noeuds[c["next"]]["choix"]} == {"main", "fin"}


def test_la_forge_travaille_les_objets_sans_recette_et_n_est_pas_un_magasin():
	forge = DOCS[G.FORGE]
	bloc = artisans_legende.bloc(forge)
	assert bloc["quete"] == DOCS[G.BROKKR]["services"]["apport"]["offre"]["id"]
	assert set(bloc["rumeurs"]) == set(artisans_legende.NIVEAUX_RUMEUR)
	assert commande.lieu_fabrique_sur_mesure(forge)
	assert forge["categorie"] not in character_stats.LIEU_CATEGORIES_FUSION and not horaires.comptoir_clos(forge, "nuit")
	get = {**BASE, **DOCS}.get
	faites = {marche.matiere_item_id(r["objet_final"]) for r in BASE.values()
			  if r.get("type") == "recette" and r.get("objet_final")}
	orphelines = [d for d in BASE.values() if d.get("type") == "item" and d["_id"] not in faites
				  and artisans_legende.travaille(bloc, d) and not (d.get("fabrication") or {}).get("base_item")]
	assert orphelines                                          # c'est pour elles que la forge existe
	porteur = {"_id": "character:x", "inventaire": [d["_id"] for d in orphelines]}
	assert artisans_legende.catalogue(forge, [porteur], get) == sorted(d["_id"] for d in orphelines)


def test_chaque_rumeur_ne_dit_qu_un_morceau():
	"""Aucun client ni compagnon ne donne à la fois le lieu, le prix et l'épreuve ; aucun ne nomme les frères."""
	for pid in RUMEURS.values():
		texte = json.dumps(DOCS[pid]["dialogue"], ensure_ascii=False)
		assert "Brokkr" not in texte and "Sindri" not in texte and "Dimmuborgir" not in texte


def test_le_livre_porte_l_indice_et_se_copie_en_islande():
	livre, recette = DOCS[f"item:{G.LIVRE}"], DOCS[f"recette:{G.LIVRE}"]
	assert all(mot in livre["description"] for mot in ("main", "cou", "paupière"))
	assert marche.matiere_item_id(recette["objet_final"]) == livre["_id"] and recette["lieu_portee"] == [G.ISLANDE]
