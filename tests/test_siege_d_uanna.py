# tests/test_siege_d_uanna.py
# Le siège d'Uanna (dev/gen_siege_d_uanna.py) : Tūwhare dans les trois états, barrière du siège ouverte
# pendant et après, remise de la pierre à la lectrice, idempotence. Docs rebâtis sur le dump le PLUS
# RÉCENT (glob, CLAUDE.md §20).

import glob
import importlib.util
import json
import os

import pytest

from utils import acces, lint_dialogues, pnj
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_siege_d_uanna.py")
	spec = importlib.util.spec_from_file_location("gen_siege_d_uanna", chemin)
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


def _visibles(pnj_id, actives=(), reussies=(), enigmes=(), flags=None):
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies),
				"enigmes_resolues": set(enigmes), "passages": {}, "flags": flags or {}}
	contexte.update(flags or {})
	return {c["id"] for c in pnj._choix_visibles(DOCS[pnj_id], "accueil", contexte)}


def _perso(actives=(), reussies=()):
	return {"quetes_actives": [{"id": q, "objectif": o} for q, o in actives],
			"quetes_terminees": [{"id": q, "echec": False} for q in reussies],
			"battle_maps_gagnees": [], "enigmes": {}, "inventaire": []}


def test_le_generateur_ne_produit_aucune_faute():
	assert G.V.controler(list(DOCS.values()), BASE) == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for d in DOCS.values():
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in DOCS.items()})
	assert {d["_id"]: d for d in G.generer(relu)} == dict(DOCS)


def test_la_quete_nommee_par_la_barriere_est_l_offre_de_tuwhare():
	assert DOCS[G.TUWHARE]["services"]["transport"]["offre"]["id"] == G.Q
	assert DOCS[G.TUWHARE]["services"]["transport"]["offre"]["destination"] == G.UANNA
	assert G.Q in json.dumps(DOCS[G.UANNA]["acces"])


def test_tuwhare_trois_etats():
	sc = [G.E_SCELLEMENT]
	uanna = {"uanna_ferme", "uanna_offre", "uanna_plus_tard", "uanna_pendant", "uanna_apres"}
	assert _visibles(G.TUWHARE, flags={"transport_offert": True}) & uanna == {"uanna_ferme"}
	assert _visibles(G.TUWHARE, enigmes=sc, flags={"transport_offert": True}) & uanna == {"uanna_offre"}
	assert _visibles(G.TUWHARE, enigmes=sc, flags={"transport_offert": False}) & uanna == {"uanna_plus_tard"}
	assert _visibles(G.TUWHARE, actives=[G.Q], enigmes=sc) & uanna == {"uanna_pendant"}
	assert _visibles(G.TUWHARE, reussies=[G.Q], enigmes=sc) & uanna == {"uanna_apres"}


def test_tuwhare_garde_son_dialogue_d_avant():
	avant = set(BASE[G.TUWHARE]["dialogue"]["noeuds"])
	assert avant <= set(DOCS[G.TUWHARE]["dialogue"]["noeuds"])
	assert _visibles(G.TUWHARE) >= {"conseil", "sceau", "acces", "fin"}


def test_le_siege_s_ouvre_pendant_et_apres_seulement():
	conds = DOCS[G.UANNA]["acces"]["conditions"]
	get = lambda i: DOCS.get(i)
	assert not acces.clauses_remplies(_perso(), conds, get)
	transport = {"type": "transport", "cible": G.UANNA}
	assert acces.clauses_remplies(_perso(actives=[(G.Q, transport)]), conds, get)
	assert acces.clauses_remplies(_perso(reussies=[G.Q]), conds, get)
	ailleurs = {"type": "transport", "cible": "lieu:marche_du_dome"}
	assert not acces.clauses_remplies(_perso(actives=[("quete:autre", ailleurs)]), conds, get)


def test_la_lectrice_recoit_la_pierre_pendant_puis_parle_apres():
	apres = {"seuils", "murs", "demeure", "sage"}
	pendant = _visibles(G.LECTRICE, actives=[G.Q], flags={"transport_a_livrer": True})
	assert "remettre" in pendant and not pendant & apres
	assert "remettre" not in _visibles(G.LECTRICE, actives=[G.Q], flags={"transport_a_livrer": False})
	assert _visibles(G.LECTRICE, reussies=[G.Q]) >= apres
	assert "remettre" not in _visibles(G.LECTRICE, reussies=[G.Q])
	assert any(e["character"] == G.LECTRICE for e in DOCS[G.UANNA]["pnj"])


def test_le_portrait_de_la_lectrice_a_son_prompt():
	spec = importlib.util.spec_from_file_location("gen_images_mu", os.path.join(RACINE, "dev", "gen_images_mu.py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	assert G.PORTRAIT_LECTRICE.rsplit(".", 1)[0] in mod.ENTREES


def test_aucune_scene_coupee():
	monde = dict(BASE, **dict(DOCS))
	assert lint_dialogues.fautes_scenes_coupees(monde, ids=set(dict(DOCS))) == []
