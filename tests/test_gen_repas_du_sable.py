# tests/test_gen_repas_du_sable.py
# Le Repas du sable (dev/gen_repas_du_sable.py), rebâti sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20) :
# le sable ne s'ouvre qu'à la fête ET avec un jeton, le jeton se vend trois jours avant et la nuit, un seul
# pari par édition, une fiole une seule fois, le Colisée garde ce qu'il avait.

import copy
import glob
import json
import os
import sys

import pytest

from models import character_stats
from utils import acces, calendrier, enigmes, evenements_admin, horaires, lint_dialogues, pnj
from tests.libelles_liens import libelles_inverses

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	sys.path.insert(0, os.path.join(RACINE, "dev"))
	import gen_repas_du_sable as G
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE)
	MONDE = dict(BASE, **{d["_id"]: d for d in LOT})


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)


def instant(mois, jour, annee=3):
	return int(((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * 2 * 3600 + 3600)


def _a(monkeypatch, *quand):
	monkeypatch.setattr(acces, "now_epoch", lambda: instant(*quand))


def _presents(lieu):
	return set(pnj.tirer_pnjs_presents(MONDE[lieu], lambda: 0.0, None,
									   lambda conds: acces.clauses_remplies({}, conds, MONDE.get)))


AVEC_JETON = {"inventaire": [{"item": "item:jeton_du_sable", "poids": 0.1}]}


def test_le_sable_exige_la_fete_et_le_jeton(monkeypatch):
	sable = MONDE[G.SABLE]
	_a(monkeypatch, 9, 3)
	assert acces.acces_autorise(copy.deepcopy(AVEC_JETON), sable, MONDE.get)[0]
	assert not acces.acces_autorise({}, sable, MONDE.get)[0]
	assert _presents(G.SABLE) == set(G.SUR_LE_SABLE)
	for jour in (2, 4):
		_a(monkeypatch, 9, jour)
		assert not acces.acces_autorise(copy.deepcopy(AVEC_JETON), sable, MONDE.get)[0]
		assert _presents(G.SABLE) == set()


def test_le_jeton_se_vend_trois_jours_avant_et_la_nuit(monkeypatch):
	attendu = {1 - 2: False, 1 - 1: True, 1: True, 3: True, 4: False}   # -1 = 29 août, 0 = 30 août
	for jour, present in attendu.items():
		_a(monkeypatch, *((9, jour) if jour > 0 else (8, 30 + jour)))
		assert (G.TULLIA in _presents(G.COLISEE)) is present, jour
	assert pnj.article_en_vente(MONDE[G.TULLIA], G.JETON)["cout_cuivre"] == G.PRIX_JETON
	assert horaires.ouvert_la_nuit(MONDE[G.COLISEE])
	assert "cent cuivres" in MONDE[G.TULLIA]["dialogue"]["noeuds"]["prix"]["texte"].lower() and G.PRIX_JETON == 100


def _visibles(annee, resolues=(), don_recu=False):
	contexte = {"flags": {"don_recu": don_recu}, "enigmes_resolues": set(resolues),
				"events": {G.E_REPAS: calendrier.etat_event(MONDE[G.E_REPAS], instant(9, 3, annee), frozenset())}}
	return [c["id"] for c in pnj._choix_visibles(MONDE[G.VETTIUS], "accueil", contexte)
			if c["id"].startswith(("pari_", "prix_", "fiole"))]


def test_un_seul_pari_par_edition_puis_la_fiole_une_fois():
	vus = set()
	for annee in range(1, len(G.ENIGMES) + 1):
		visibles = _visibles(annee)
		assert len(visibles) == 1 and visibles[0].startswith("pari_")
		eid = next(c["enigme"] for c in MONDE[G.VETTIUS]["dialogue"]["noeuds"]["accueil"]["choix"]
				   if c["id"] == visibles[0])
		vus.add(eid)
		assert _visibles(annee, [eid]) == [visibles[0].replace("pari_", "prix_")]
		assert _visibles(annee, [eid], don_recu=True) == ["fiole"]
	assert vus == set(G.ENIGMES)
	assert MONDE[G.VETTIUS]["services"]["don"]["une_fois"] is True
	assert MONDE[G.FIOLE]["souvenir"]["cite"] == G.ROME


def test_enigmes_solubles_et_evenement_complet():
	for eid in G.ENIGMES:
		assert enigmes.valider_enigme(MONDE[eid]) == []
	images = os.path.join(RACINE, "templates", "resources", "towns")
	assert evenements_admin.manques(MONDE[G.E_REPAS], MONDE.get,
									lambda f: os.path.isfile(os.path.join(images, f)), set()) == []
	assert MONDE[G.E_REPAS]["images"][G.SABLE] == [G.IMAGE_SABLE]


def test_dialogues_propres_liens_a_l_endroit():
	pnjs = [d for d in LOT if d["type"] == "pnj"]
	assert lint_dialogues.analyser(pnjs)["erreurs"] == 0
	assert lint_dialogues.fautes_scenes_coupees(MONDE, ids={d["_id"] for d in pnjs}) == []
	assert libelles_inverses([MONDE[G.LIEN]], MONDE) == []


def test_le_colisee_garde_ce_qu_il_avait():
	def prive(doc):
		d = G.sans_rev(doc)
		d["pnj"] = [e for e in d.get("pnj") or [] if e["character"] != G.TULLIA]
		d["tags"] = [t for t in d.get("tags") or [] if t != "ouvert_nuit"]
		if d["image"] == G.IMAGE_GRADINS:
			d["image"] = G.IMAGE_SABLE
		return d
	assert prive(MONDE[G.COLISEE]) == prive(BASE[G.COLISEE])
	# L'image de la foule sur le sable n'est plus celle du lieu ordinaire.
	assert MONDE[G.COLISEE]["image"] != G.IMAGE_SABLE == MONDE[G.SABLE]["image"]


def test_regeneration_idempotente():
	assert G.delta(G.generer(MONDE), MONDE) == []


def test_portraits_presents():
	assert G.images_manquantes() == []
