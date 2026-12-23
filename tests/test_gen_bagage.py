# tests/test_gen_bagage.py
# Le Bagage et l'atelier de Lu Ban (dev/gen_bagage.py) : contrôles du générateur, trois états des PNJ, chaîne
# d'échanges, scène du retour. Docs rebâtis sur le dump le PLUS RÉCENT (glob) ; valable avant comme après l'import.

import glob
import importlib.util
import json
import os

import pytest

from models import character_stats
from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree
from utils import artisans_legende, commande, horaires, lint_dialogues, montures, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("gen_bagage", os.path.join(RACINE, "dev", "gen_bagage.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, G.generer(BASE))
	MONDE = {**BASE, **DOCS}


def _visibles(pid, noeud="accueil", actives=(), reussies=(), **flags):
	ctx = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags}
	return {c["id"] for c in pnj._choix_visibles(DOCS[pid], noeud, ctx)}


def test_le_generateur_ne_produit_aucune_faute():
	docs = list(DOCS.values())
	assert G.V.controler(docs, BASE) == [] and G.controler_lot(docs, BASE) == []
	for d in docs:
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_aucune_scene_coupee():
	assert not lint_dialogues.scenes_coupees(list(MONDE.values()))


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in DOCS.items()})
	regen = {d["_id"]: d for d in G.generer(relu)}
	assert all(DOCS[i] == d for i, d in regen.items())


def test_les_docs_relus_ne_perdent_rien():
	for i in (G.VILLARD, G.BROKKR, G.PUINE):
		avant, apres = BASE[i]["dialogue"]["noeuds"], DOCS[i]["dialogue"]["noeuds"]
		for nid, n in avant.items():
			assert {c["id"] for c in n.get("choix") or []} <= {c["id"] for c in apres[nid]["choix"]}, (i, nid)
		assert set(BASE[i].get("services") or {}) <= set(DOCS[i]["services"])
	for lieu in (G.LION, G.SOUPE):
		assert {e["character"] for e in BASE[lieu].get("pnj") or []} <= {e["character"] for e in DOCS[lieu]["pnj"]}


def test_chaque_bouton_mene_ou_il_le_dit():
	liens = [DOCS[d["_id"]] for d in G.liens()]
	assert libelles_inverses(liens, MONDE) == []


def test_pekin_se_rejoint_de_la_chine_du_nord_et_de_tokyo():
	voisins = {n["lieu"] for d in G.liens() for n in DOCS[d["_id"]]["nodes"]
			   if G.PEKIN in {m["lieu"] for m in DOCS[d["_id"]]["nodes"]}} - {G.PEKIN}
	assert voisins == {G.CHINE, G.TOKYO}


def test_l_atelier_travaille_le_bois_et_n_est_pas_un_magasin():
	maison = DOCS[G.MAISON]
	bloc = artisans_legende.bloc(maison)
	assert artisans_legende.epreuves(maison) == [G.Q_POIRE] and commande.lieu_fabrique_sur_mesure(maison)
	assert set(bloc["rumeurs"]) == set(artisans_legende.NIVEAUX_RUMEUR)
	assert maison["categorie"] not in character_stats.LIEU_CATEGORIES_FUSION and not horaires.comptoir_clos(maison, "nuit")
	for i in ("item:Arc", "item:Arbalete", "item:Ecu", "item:Pique", "item:Luth", "item:Baton_de_combat"):
		assert artisans_legende.travaille(bloc, BASE[i]), i
	for i in ("item:Dague", "item:Rapiere"):                  # du fer : c'est pour les deux frères
		assert i in BASE and not artisans_legende.travaille(bloc, BASE[i]), i


def test_rong_les_trois_etats_et_la_bonne_poire():
	q = G.Q_POIRE
	assert _visibles(G.RONG) == {"poires", "fin"}
	assert "plateau" in _visibles(G.RONG, actives=[q])
	assert "porte" in _visibles(G.RONG, actives=[q], don_recu=True)
	assert "plateau" not in _visibles(G.RONG, actives=[q], don_recu=True)
	assert "apres" in _visibles(G.RONG, reussies=[q])
	noeuds = DOCS[G.RONG]["dialogue"]["noeuds"]
	dons = [(n, c["id"]) for n, d in noeuds.items() for c in d["choix"] if (c.get("action") or {}).get("service") == "don"]
	assert dons == [("petite", "reste")]
	for rate in ("grosse", "belle", "faim", "piege"):          # on recommence sans rien perdre
		assert "plateau" in {c.get("next") for c in noeuds[rate]["choix"]}


def test_lu_ban_les_trois_etats():
	q = G.Q_POIRE
	assert "demande" in _visibles(G.LU_BAN, apport_offert=True)
	assert "rappel" in _visibles(G.LU_BAN, actives=[q], apport_en_cours=True)
	assert "branche" in _visibles(G.LU_BAN, actives=[q], apport_en_cours=True, apport_possible=True)
	fini = _visibles(G.LU_BAN, reussies=[q])
	assert "travail" in fini and not fini & {"demande", "rappel", "branche", "coffre"}
	assert "coffre" in _visibles(G.LU_BAN, reussies=[q, G.Q_SUIT])


def test_dame_yun_attend_la_poire_et_redonne_le_gabarit():
	q = G.Q_SUIT
	assert "marche" not in _visibles(G.YUN, apport_offert=True)
	assert "marche" in _visibles(G.YUN, reussies=[G.Q_POIRE], apport_offert=True)
	perdu = _visibles(G.YUN, actives=[q], reussies=[G.Q_POIRE], apport_en_cours=True)
	assert {"rappel", "gabarit"} <= perdu and "marche" not in perdu
	assert "gabarit" not in _visibles(G.YUN, actives=[q], reussies=[G.Q_POIRE], apport_en_cours=True, don_recu=True)
	assert "ferrures" in _visibles(G.YUN, actives=[q], reussies=[G.Q_POIRE], apport_en_cours=True, apport_possible=True)
	fini = _visibles(G.YUN, reussies=[G.Q_POIRE, q])
	assert "apres" in fini and not fini & {"marche", "rappel", "gabarit", "ferrures"}


def test_la_chaine_d_echanges_se_boucle():
	"""gabarit → ferrures → ferrures montées : chaque troc donne ce que le suivant demande, sans un cuivre."""
	don = DOCS[G.YUN]["services"]["don"]["item"]
	a = pnj.article_en_vente(DOCS[G.BROKKR], G.FERRURES)
	b = pnj.article_en_vente(DOCS[G.PUINE], G.MONTEES)
	assert (a["trophee"], b["trophee"]) == (don, G.FERRURES) and a["cout_cuivre"] == b["cout_cuivre"] == 0
	offre = DOCS[G.YUN]["services"]["apport"]["offre"]
	assert offre["item"] == G.MONTEES and offre["recompenses"]["compagnon"] == montures.ESPECE_BAGAGE
	assert montures.charge_fixe(DOCS[montures.ESPECE_BAGAGE]) == 2500   # Auteur, 23/12/2026


def test_brokkr_et_le_puine_exigent_leur_propre_epreuve():
	q = G.Q_SUIT
	assert not _visibles(G.BROKKR) & {"coffre", "coffre_non"} and not _visibles(G.PUINE) & {"charnieres_non"}
	assert "coffre_non" in _visibles(G.BROKKR, actives=[q])
	assert "coffre" in _visibles(G.BROKKR, actives=[q], reussies=[G.L.Q_SOUFFLET])
	assert "charnieres_non" in _visibles(G.PUINE, actives=[q])
	for verdict in (G.L.Q_POUR_IVALDI, G.L.Q_POUR_LES_FRERES):
		vus = _visibles(G.PUINE, actives=[q], reussies=[verdict])
		assert len([c for c in vus if c.startswith("charnieres_")]) == 1 and "charnieres_non" not in vus
		assert len([c for c in _visibles(G.PUINE, "charnieres", [q], [verdict]) if c.startswith("donner_")]) == 1


def test_villard_reve_puis_touche_une_seule_fois():
	q = G.Q_SUIT
	for noeud in ("legendes", "art_02"):
		assert "bagage" in _visibles(G.VILLARD, noeud) and "bagage" not in _visibles(G.VILLARD, noeud, reussies=[q])
	assert not _visibles(G.VILLARD, "etabli") & {"bagage_retour", "bagage_compas"}
	assert "bagage_retour" in _visibles(G.VILLARD, "etabli", reussies=[q])
	vue = _visibles(G.VILLARD, "etabli", reussies=[q], don_recu=True)
	assert "bagage_compas" in vue and "bagage_retour" not in vue
	assert DOCS[G.VILLARD]["services"]["don"]["une_fois"]


def test_aucun_personnage_de_pratchett_n_est_nomme():
	"""Allusions fortes, personnages jamais nommés (Auteur, 23/12/2026)."""
	texte = json.dumps(list(DOCS.values()), ensure_ascii=False).lower()
	assert not [n for n in ("rincevent", "deuxfleurs", "twoflower", "ankh", "ookk", "vimaire", "pratchett") if n in texte]
