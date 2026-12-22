# tests/test_gen_nidaros.py
# Lot 2 des artisans de légende (dev/gen_nidaros.py) : contrôles du générateur, verdict exclusif et définitif,
# relation du perdant, rumeurs, cité. Docs rebâtis sur le dump le PLUS RÉCENT (glob), jamais sur le fichier à
# importer ; valable avant comme après l'import.

import glob
import importlib.util
import json
import os

import pytest

from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree
from utils import artisans_legende, commande, enseignes, horaires, lint_dialogues, marche, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("gen_nidaros", os.path.join(RACINE, "dev", "gen_nidaros.py"))
N = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(N)
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, N.generer(BASE))


def _visibles(pid, noeud="accueil", actives=(), reussies=(), **flags):
	ctx = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags}
	return {c["id"] for c in pnj._choix_visibles(DOCS[pid], noeud, ctx)}


def test_le_generateur_ne_produit_aucune_faute():
	docs = list(DOCS.values())
	assert N.V.controler(docs, BASE) == []
	assert N.controler_cases(docs, BASE) == []
	for d in docs:
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in DOCS.items()})
	assert all(DOCS[d["_id"]] == d for d in N.generer(relu))


def test_un_lieu_deja_en_base_garde_ses_stocks():
	lid = next(d["_id"] for d in DOCS.values() if d.get("categorie") == "fumoir")
	vecu = dict(DOCS[lid], _rev="3-x", stock_vente=[{"item": "item:sel", "quantite": 2}])
	regen = {d["_id"]: d for d in N.generer(dict(BASE, **{lid: vecu}))}
	assert regen[lid]["stock_vente"] == vecu["stock_vente"]


def test_chaque_bouton_mene_ou_il_le_dit():
	liens = [d for d in DOCS.values() if d.get("type") == "connection"]
	assert libelles_inverses(liens, {**BASE, **DOCS}) == []


def test_le_verdict_ne_s_ouvre_qu_apres_la_lance_et_exclut_l_autre():
	for pid, q, autre in ((N.CADET, N.Q_IVALDI, N.Q_FRERES), (N.PUINE, N.Q_FRERES, N.Q_IVALDI)):
		assert "offre" not in _visibles(pid, apport_offert=True)
		assert "offre" in _visibles(pid, reussies=[N.Q_LANCE], apport_offert=True)
		assert "offre" not in _visibles(pid, reussies=[N.Q_LANCE], actives=[autre], apport_offert=True)
		assert "offre" not in _visibles(pid, reussies=[N.Q_LANCE, autre], apport_offert=True)
		assert "remettre" in _visibles(pid, actives=[q], reussies=[N.Q_LANCE], apport_en_cours=True, apport_possible=True)


def test_le_perdant_et_lui_seul_perd_la_relation_une_fois():
	perdus = {}
	for pid in (N.CADET, N.PUINE):
		r = pnj.recompense_relation_de(DOCS[pid], "remis")
		perdus[pid] = (r["lieu"], r["delta"])
		assert r["cle"] == N.VERDICT
	assert perdus == {N.CADET: (N.L.FORGE, -45), N.PUINE: (N.COMPTOIR, -45)}   # −45 : décision de l'Auteur (22/12)


def test_l_un_ou_l_autre_verdict_ouvre_le_comptoir():
	lieu = DOCS[N.COMPTOIR]
	offres = {DOCS[p]["services"]["apport"]["offre"]["id"] for p in (N.CADET, N.PUINE)}
	assert set(artisans_legende.epreuves(lieu)) == offres
	for q in offres:
		assert artisans_legende.ouvert({"quetes_terminees": [{"id": q, "echec": False}]}, lieu)
	assert not artisans_legende.ouvert({"quetes_terminees": [{"id": N.Q_LANCE, "echec": False}]}, lieu)
	assert commande.lieu_fabrique_sur_mesure(lieu) and not horaires.comptoir_clos(lieu, "nuit")
	assert set(artisans_legende.bloc(lieu)["rumeurs"]) == set(artisans_legende.NIVEAUX_RUMEUR)


def test_les_deux_ateliers_se_disputent_armes_et_bijoux():
	freres, ivaldi = (set(artisans_legende.bloc(DOCS[i])["familles"]) for i in (N.L.FORGE, N.COMPTOIR))
	assert freres & ivaldi == {"arme", "bijou"} and "armure_metal" in freres - ivaldi


def test_les_freres_se_souviennent_du_verdict():
	assert "verdict_perdu" in _visibles(N.L.BROKKR, reussies=[N.Q_IVALDI])
	assert "verdict_gagne" in _visibles(N.L.BROKKR, reussies=[N.Q_FRERES])
	assert not _visibles(N.L.BROKKR) & {"verdict_perdu", "verdict_gagne"}


def test_les_rumeurs_ne_nomment_pas_les_fils_d_ivaldi():
	for pid in (N.RAGNFRIDR, N.HALLA, N.GROA):
		assert "Ivaldi" not in json.dumps(DOCS[pid]["dialogue"], ensure_ascii=False)
	livre, recette = DOCS[f"item:{N.LIVRE}"], DOCS[f"recette:{N.LIVRE}"]
	assert marche.matiere_item_id(recette["objet_final"]) == livre["_id"] and recette["lieu_portee"] == [N.PAYS]


def test_les_enseignes_ont_leurs_toponymes():
	assert enseignes.TOPONYMES_PAR_LIEU[N.CITE]
	assert set(enseignes.TOPONYMES_PAR_LIEU[N.CITE]) == set(N._charger("gen_images_magasins").QUARTIERS_EN[N.CITE])


def test_la_porte_de_bois_n_est_pas_un_portail():
	"""Notre-Dame tire ses seuils dans les liens `portail` : la porte de la nef n'en est pas un."""
	portes = [d for d in DOCS.values() if d.get("type") == "connection"
			  and {n["lieu"] for n in d["nodes"]} == {N.CITE, N.SANCTUAIRE}]
	assert portes and all((d.get("metadata") or {}).get("type") != "portail" for d in portes)
