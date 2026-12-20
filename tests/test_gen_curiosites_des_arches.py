# tests/test_gen_curiosites_des_arches.py
# Les Curiosités des Arches étoffées (dev/gen_curiosites_des_arches.py), rebâties sur le dump le PLUS
# RÉCENT (glob, CLAUDE.md §20) : salle fermée hors fête, PNJ de la salle présents pendant la fête
# seulement, concours du jury (une trouvaille tirée parmi les `offres`, la première d'avant gardée),
# rachat des Archives au-dessus du jury, linter propre, aucune scène coupée, libellés à l'endroit,
# régénération idempotente — et le premier lot (dev/gen_events.py) qui tourne encore sur l'état d'après.

import copy
import glob
import importlib.util
import json
import os
import sys

import pytest

from models import character_stats
from utils import acces, lint_dialogues, offres, pnj
from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _module(nom):
	chemin = os.path.join(RACINE, "dev", nom + ".py")
	spec = importlib.util.spec_from_file_location(nom, chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	sys.path.insert(0, os.path.join(RACINE, "dev"))
	G = _module("gen_curiosites_des_arches")
	import db.config as _dbc
	# `charger` rebranche db.config sur le dump (prix de marché) : rétabli aussitôt le lot calculé,
	# sinon tout le reste de la session pytest lirait le dump (tests/test_doc_cache.py).
	_ORIG = {k: getattr(_dbc, k) for k in ("get_doc", "find_docs", "save_doc", "delete_doc", "server", "db")}
	try:
		BASE, MARCHE = G.charger(_DUMPS[-1])
		LOT = G.generer(BASE, MARCHE)
		REGENERE = G.generer(dict(BASE, **{d["_id"]: d for d in LOT}), MARCHE)
	finally:
		for _k, _v in _ORIG.items():
			setattr(_dbc, _k, _v)
		MARCHE.reset_prix_cache()
		character_stats.load_world_variables()
	DOCS = VueGeneree(BASE, LOT)
	MONDE = dict(BASE, **{d["_id"]: d for d in LOT})


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)


def instant(mois, jour, annee=3):
	return ((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * 2 * 3600 + 60


def _pendant_et_apres():
	e = MONDE[G.E_CURIOSITES]
	debut = instant(e["debut"]["mois"], e["debut"]["jour"])
	return debut, debut + (e["duree_jours"] + 5) * 2 * 3600


def test_linter_propre_et_aucune_scene_coupee():
	pnjs = [d for d in LOT if d.get("type") == "pnj"]
	rapport = lint_dialogues.analyser(pnjs)
	assert rapport["erreurs"] == 0, rapport["trouvailles"]
	assert lint_dialogues.fautes_scenes_coupees(MONDE, ids={d["_id"] for d in pnjs}) == []


def test_libelles_des_liens_a_l_endroit():
	liens = [d for d in LOT if d.get("type") == "connection"]
	assert liens
	assert libelles_inverses(liens, MONDE) == []


def test_la_salle_n_ouvre_et_ne_se_peuple_que_pendant_la_fete(monkeypatch):
	pendant, apres = _pendant_et_apres()
	salle = MONDE[G.SALLE]
	cond = lambda conds: acces.clauses_remplies({}, conds, MONDE.get)
	monkeypatch.setattr(acces, "now_epoch", lambda: int(pendant))
	assert acces.acces_autorise({}, salle, MONDE.get)[0]
	presents = pnj.tirer_pnjs_presents(salle, lambda: 0.0, None, cond)
	assert set(presents) == set(G.PORTRAITS)
	monkeypatch.setattr(acces, "now_epoch", lambda: int(apres))
	assert not acces.acces_autorise({}, salle, MONDE.get)[0]
	assert pnj.tirer_pnjs_presents(salle, lambda: 0.0, None, cond) == []
	assert G.SALLE in MONDE[G.E_CURIOSITES]["lieux"]


def test_chaque_trouvaille_est_une_offre_de_villard_et_une_epreuve_de_la_fete():
	villard = MONDE[G.VILLARD]
	liste = villard["services"]["apport"]["offres"]
	ids = [o["offre"]["id"] for o in liste]
	assert ids[0] == G.Q_GARGOUILLE                     # l'offre d'avant reste la première
	assert ids[1:] == [t["id"] for t in G.TROUVAILLES]
	assert set(ids) <= set(MONDE[G.E_CURIOSITES]["quetes"])
	for o in liste:
		assert o["offre"]["item"] in BASE, o["offre"]["id"]
		for n in o["noeuds"].values():
			assert n in villard["dialogue"]["noeuds"], (o["offre"]["id"], n)
	# Chaque trouvaille a SA réplique d'ouverture, départagée par la condition `offre`.
	cur = villard["dialogue"]["noeuds"]["curiosites"]["choix"]
	assert {c["condition"]["offre"] for c in cur if "offre" in (c.get("condition") or {})} == set(ids)
	# Le prix ne se gagne qu'une fois, et il est le seul à donner le ruban.
	prix = [o for o in liste if (o["offre"]["recompenses"].get("items") or [])]
	assert [o["offre"]["id"] for o in prix] == [G.Q_GEVAUDAN]
	assert prix[0]["offre"]["unique"] is True
	assert MONDE[G.PRIX]["souvenir"]["cite"] == MONDE[G.E_CURIOSITES]["cite"]


def test_la_trouvaille_tiree_choisit_la_replique_de_villard():
	villard = MONDE[G.VILLARD]
	for t in [G.Q_GARGOUILLE] + [x["id"] for x in G.TROUVAILLES]:
		c = {"offres_tirees": {"lieu": G.COUR, "tirages": {G.VILLARD: {"apport": t}}}}
		vue = offres.vue_pnj(villard, c, MONDE[G.COUR])
		assert vue["services"]["apport"]["offre"]["id"] == t


def test_les_archives_paient_mieux_que_le_jury():
	naude = MONDE[G.NAUDE]["services"]["rachat"]["articles"]
	assert [a["item"] for a in naude] == list(G.RACHAT)
	jury = G.jury_cuivre(MONDE[G.VILLARD])
	for a in naude:
		assert a["cout_cuivre"] > jury[a["item"]], a["item"]
	# La liste dite par l'archiviste nomme tout ce qu'il rachète.
	liste = MONDE[G.NAUDE]["dialogue"]["noeuds"]["liste"]["texte"]
	for phrase in G.RACHAT.values():
		assert phrase in liste


def test_l_evenement_garde_ce_qu_il_avait():
	# ⚠️ Comparé au dump PRIVÉ de ce que le lot ajoute : le dump le plus récent peut déjà le contenir.
	avant, apres = BASE[G.E_CURIOSITES], MONDE[G.E_CURIOSITES]
	assert [a for a in avant["ambiances"] if a not in G.AMBIANCES] == [a for a in apres["ambiances"]
																		if a not in G.AMBIANCES]
	assert set(G.AMBIANCES) <= set(apres["ambiances"])
	assert apres.get("images") == avant.get("images")
	assert apres["musique"] == avant["musique"]


def test_regeneration_idempotente_et_premier_lot_toujours_valide():
	assert G.delta(REGENERE, MONDE) == []
	# Le premier lot (dev/gen_events.py) tourne encore sur l'état d'après import, sans défaire le concours.
	E = _module("gen_events")
	villard = next(d for d in E.generer(MONDE) if d["_id"] == G.VILLARD)
	assert villard["services"]["apport"]["offres"] == MONDE[G.VILLARD]["services"]["apport"]["offres"]
	assert villard["dialogue"]["noeuds"]["curiosites"] == MONDE[G.VILLARD]["dialogue"]["noeuds"]["curiosites"]


def test_un_doc_deja_en_base_y_fait_foi():
	"""20/12/2026 : rejouer le générateur n'efface ni la porte recalée dans l'éditeur, ni une réplique ajoutée
	par un autre générateur (trace des Grigori de Villard) ; seul le rachat de Naudé suit le marché."""
	lien = "link:la_cour_des_arches_to_salle_des_curiosites"
	monde = copy.deepcopy(MONDE)
	monde[lien]["nodes"][0]["pos"] = [12, 7]
	monde[G.KIRCHER]["portrait"] = "retouche.webp"
	monde[G.VILLARD]["dialogue"]["noeuds"]["etabli"]["choix"].insert(0, {"id": "autre", "label": "x", "next": "autre"})
	monde[G.VILLARD]["dialogue"]["noeuds"]["autre"] = {"texte": "y", "choix": [{"id": "r", "label": "z", "next": "etabli"}]}
	monde[G.NAUDE]["services"]["rachat"]["articles"] = []
	lot = {d["_id"]: d for d in G.generer(monde, MARCHE)}
	assert lot[lien]["nodes"][0]["pos"] == [12, 7]
	assert lot[G.KIRCHER]["portrait"] == "retouche.webp"
	assert "autre" in lot[G.VILLARD]["dialogue"]["noeuds"]
	assert [a["item"] for a in lot[G.NAUDE]["services"]["rachat"]["articles"]] == list(G.RACHAT)


def test_de_la_base_rend_le_doc_neuf_quand_il_est_absent():
	neuf = {"_id": "lieu:absent_du_dump", "type": "lieu"}
	assert G.de_la_base(neuf, {}) is neuf
