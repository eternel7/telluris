# tests/test_gen_events.py
# Premier lot des fêtes des cités (dev/gen_events.py), rebâti sur le dump le PLUS RÉCENT (glob,
# CLAUDE.md §20) : événements lisibles, énigmes solubles, linter propre, aucune scène coupée,
# libellés de liens à l'endroit, chaque épreuve proposée, PNJ de fête présents PENDANT leur fête
# seulement, et régénération idempotente (dump + lot ⇒ delta vide).

import glob
import importlib.util
import json
import os

import pytest

from models import character_stats
from utils import acces, calendrier, enigmes, lint_dialogues, pnj
from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_events.py")
	spec = importlib.util.spec_from_file_location("gen_events", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE)
	DOCS = VueGeneree(BASE, LOT)
	MONDE = dict(BASE, **{d["_id"]: d for d in LOT})


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)


def instant(mois, jour, annee=3):
	return ((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * 2 * 3600 + 60


def test_les_neuf_fetes_de_france_sont_lisibles_aux_dates_du_recit():
	assert len(G.EVENTS) == 9
	dates = {e["_id"]: (e["debut"]["mois"], e["debut"]["jour"], e["duree_jours"]) for e in G.EVENTS}
	# Dates tranchées par l'Auteur (15/12/2026), récit docs/lore/monde/20261215_calendrier_des_fetes.md.
	assert dates[G.E_LENDIT] == (6, 11, 14)
	assert dates[G.E_JEANNE] == (5, 8, 1)
	assert dates[G.E_ASSEMBLEE] == (10, 15, 11)
	for e in G.EVENTS:
		assert calendrier.fautes_event(e) == [], e["_id"]
		assert e["cite"] in BASE, e["_id"]
		for lid in e["lieux"]:
			assert lid in MONDE, (e["_id"], lid)


def test_chaque_fete_a_sa_musique_servable():
	from utils import donjon, fetes
	for e in G.EVENTS:
		ev = MONDE[e["_id"]]
		jouee = donjon.musique_du_donjon(fetes.musique([ev]))
		assert jouee and jouee["fichier"] == G.MUSIQUES[e["_id"]], e["_id"]
		assert os.path.isfile(os.path.join(G.SONS, jouee["fichier"])), e["_id"]


def test_enigmes_solubles_et_une_par_edition():
	for e in G.ENIGMES:
		assert enigmes.valider_enigme(e) == [], e["_id"]
	portail = next(e for e in G.EVENTS if e["_id"] == G.E_PORTAIL)
	tirees = {calendrier.enigme_de_l_edition(portail, instant(1, 1, annee=a)) for a in (1, 2, 3)}
	assert tirees == {G.ENIGME_BOLAS_1, G.ENIGME_BOLAS_2}


def test_linter_propre_et_aucune_scene_coupee():
	pnjs = [d for d in LOT if d.get("type") == "pnj"]
	rapport = lint_dialogues.analyser(pnjs)
	assert rapport["erreurs"] == 0, rapport["trouvailles"]
	assert lint_dialogues.fautes_scenes_coupees(MONDE, ids={d["_id"] for d in pnjs}) == []


def test_libelles_des_liens_a_l_endroit():
	liens = [d for d in LOT if d.get("type") == "connection"]
	assert liens
	assert libelles_inverses(liens, MONDE) == []


def test_chaque_epreuve_est_l_offre_d_un_pnj_et_chaque_objet_existe():
	offertes = set()
	for d in MONDE.values():
		if d.get("type") == "pnj":
			ap = (d.get("services") or {}).get("apport") or {}
			# Forme seule ou liste `offres` (le concours des Curiosités, dev/gen_curiosites_des_arches.py).
			offertes |= {(o.get("offre") or {}).get("id") for o in (ap.get("offres") or [ap])}
	for e in G.EVENTS:
		assert set(e["quetes"]) <= offertes, e["_id"]
		assert e["souvenir"] in MONDE
		assert MONDE[e["souvenir"]]["souvenir"]["cite"] == e["cite"]


def test_les_pnj_de_fete_ne_sont_la_que_pendant_leur_fete(monkeypatch):
	for pid, (lid, eid) in G.POSTES.items():
		lieu = MONDE[lid]
		event = MONDE[eid]
		debut = instant(event["debut"]["mois"], event["debut"]["jour"])
		cond = lambda conds: acces.clauses_remplies({}, conds, MONDE.get)
		monkeypatch.setattr(acces, "now_epoch", lambda: int(debut))
		assert pid in pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, cond), pid
		monkeypatch.setattr(acces, "now_epoch", lambda: int(debut + 200 * 2 * 3600))
		assert pid not in pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, cond), pid
		# L'entrée est ajoutée en FIN de liste, une seule fois : le tenancier en tête reste le même.
		# ⚠️ Comparé à la base PRIVÉE de cette entrée : le dump le plus récent peut déjà contenir le lot.
		assert lieu["pnj"][-1]["character"] == pid
		assert [e["character"] for e in lieu["pnj"]].count(pid) == 1, pid
		autres = [e for e in (BASE[lid].get("pnj") or []) if e.get("character") != pid]
		assert lieu["pnj"][:-1] == autres


def test_la_plaine_et_les_etals_sont_fermes_hors_foire(monkeypatch):
	lendit = MONDE[G.E_LENDIT]
	for lid in (G.PLAINE, G.ETAL_DRAPIER, G.ETAL_EPICES):
		monkeypatch.setattr(acces, "now_epoch", lambda: int(instant(6, 12)))
		assert acces.acces_autorise({}, MONDE[lid], MONDE.get)[0], lid
		monkeypatch.setattr(acces, "now_epoch", lambda: int(instant(8, 1)))
		assert not acces.acces_autorise({}, MONDE[lid], MONDE.get)[0], lid
	assert MONDE[G.ETAL_DRAPIER]["portee_origine"] in BASE


def test_ceux_qui_parlent_des_fetes_le_font_avant_et_pendant():
	for pid in G.QUI_PARLE:
		doc = DOCS[pid]
		assert "evenements" in doc["services"]
		depart = doc["dialogue"]["noeud_depart"]
		ctx = {"flags": {"evenements_a_venir": True}, "quetes_actives": set(), "quetes_reussies": set(),
			   "enigmes_resolues": set(), "passages": {}, "rangs_guilde": {}}
		assert "fetes" in {c["id"] for c in pnj._choix_visibles(doc, depart, ctx)}, pid
		ctx["flags"]["evenements_a_venir"] = False
		assert "fetes" not in {c["id"] for c in pnj._choix_visibles(doc, depart, ctx)}, pid
		# Tout ce que le PNJ savait faire avant est intact (base privée du choix `fetes` : le dump le
		# plus récent peut déjà contenir le lot).
		avant = [c for c in BASE[pid]["dialogue"]["noeuds"][depart]["choix"] if c["id"] != "fetes"]
		apres = [c for c in doc["dialogue"]["noeuds"][depart]["choix"] if c["id"] != "fetes"]
		assert apres == avant, pid


def test_regeneration_idempotente():
	importe = dict(BASE)
	for d in LOT:
		importe[d["_id"]] = d
	assert G.delta(G.generer(importe), importe) == []
