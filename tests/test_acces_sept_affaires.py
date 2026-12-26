# tests/test_acces_sept_affaires.py — accès aux sept affaires de Rome (dev/gen_acces_sept_affaires.py) : méfiance d'abord, puis renom
# OU guide du pape. Docs rebâtis sur le dump le plus récent (glob) — vrais avant comme après l'import (CLAUDE.md §14 bis).

import copy
import glob
import json
import os
import sys

import pytest

from models import character_stats
from utils import acces, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
import gen_acces_sept_affaires as G  # noqa: E402

_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")
if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = {d["_id"]: d for d in G.generer(BASE)}

AUDIENCE = "lieu:salle_d_audience_de_saint_ange"
DONNEURS = [G.pid(c) for c in G.TEXTES]


def _contexte(renom=0, passages=None, reussies=()):
	return {"flags": {"apport_offert": True}, "renoms": {G.ROME: renom}, "passages": passages or {},
			"quetes_reussies": set(reussies), "quetes_actives": set()}


def _vus(doc, noeud, **k):
	return {c["id"] for c in pnj._choix_visibles(doc, noeud, _contexte(**k))}


def test_les_sept_commanditaires_et_eux_seuls():
	assert set(LOT) == set(DONNEURS) and len(LOT) == 7
	assert all(d["services"]["apport"]["offre"]["id"].startswith("quete:") for d in LOT.values())


@pytest.mark.parametrize("p", DONNEURS)
def test_un_inconnu_entend_la_mefiance_et_rien_d_autre(p):
	doc = LOT[p]
	assert next(c for c in doc["dialogue"]["noeuds"]["accueil"]["choix"] if c["id"] == "offre")["next"] == "mefie"
	seuil = character_stats.RENOM_SEUIL_CONNU
	assert "offre" in _vus(doc, "accueil") and _vus(doc, "mefie", renom=seuil - 1) == {"plus_tard"}
	assert "accepter" not in _vus(doc, "propose") | _vus(doc, "propose_guide")      # requête forgée


@pytest.mark.parametrize("p", DONNEURS)
def test_chaque_voie_ouvre_la_sienne(p):
	doc = LOT[p]
	connu, guide = dict(renom=character_stats.RENOM_SEUIL_CONNU), dict(passages={AUDIENCE: 1})
	assert _vus(doc, "mefie", **connu) == {"connu", "plus_tard"} and "accepter" in _vus(doc, "propose", **connu)
	assert _vus(doc, "mefie", **guide) == {"guide", "plus_tard"} and "accepter" in _vus(doc, "propose_guide", **guide)
	n = doc["dialogue"]["noeuds"]
	for noeud in ("propose", "propose_guide"):
		a = next(c for c in n[noeud]["choix"] if c["id"] == "accepter")
		assert a["action"] == {"service": "apport", "op": "accepter"}


def test_le_guide_compte_tant_qu_il_est_a_son_poste():
	"""La voie du guide et la présence de Pasquino disent la même chose, dans leurs deux vocabulaires."""
	conds = next(e for e in BASE[G.LIEU_DU_GUIDE]["pnj"] if e["character"] == G.PASQUINO)["conditions"]
	fins = [c["quete_reussie"]["id"] for c in conds if "quete_reussie" in c]
	assert fins
	for reussies in [()] + [(q,) for q in fins] + [("quete:la_page_du_guide_couvrir",)]:
		for passages in ({}, {AUDIENCE: 1}):
			perso = {"passages": passages, "quetes_terminees": [{"id": q, "echec": False} for q in reussies]}
			present = acces.clauses_remplies(perso, conds, BASE.get)
			assert ("guide" in _vus(LOT[DONNEURS[0]], "mefie", passages=passages, reussies=reussies)) == present


def test_seul_l_acces_change_et_le_lot_se_rejoue():
	def prive(doc):
		d = {k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"}
		n = d["dialogue"]["noeuds"]
		n.pop("mefie", None), n.pop("propose_guide", None)
		next(c for c in n["accueil"]["choix"] if c["id"] == "offre").pop("next")
		next(c for c in n["propose"]["choix"] if c["id"] == "accepter").pop("condition", None)
		return d
	for i, d in LOT.items():
		assert prive(d) == prive(BASE[i])
	assert G.generer({**BASE, **LOT}) == list(LOT.values())
