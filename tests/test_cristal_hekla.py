# tests/test_cristal_hekla.py
# Cristaux jaunes de l'Hekla (dev/gen_cristal_hekla.py) : l'intendante de la commanderie de Reykjavik les vend au
# rang A de la cité. Valable AVANT comme APRÈS l'import : docs complets rebâtis par `generer` sur le dump le plus
# récent, aucun contrôle ne suppose qu'un doc est absent de la base.

import glob
import importlib.util
import json
import os

import pytest

from tests.vue_generee import VueGeneree
from utils import pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


C = _charger("gen_cristal_hekla")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, C.generer(BASE))


def _ids_visibles(noeud, rangs):
	return [c["id"] for c in pnj._choix_visibles(DOCS[C.THORDIS], noeud, {"rangs_guilde": rangs})]


def test_le_cristal_ne_se_montre_qu_au_rang_a_de_reykjavik():
	assert "ferree" not in _ids_visibles("caisses", {})
	assert "ferree" not in _ids_visibles("caisses", {C.REYKJAVIK: "B"})
	assert "ferree" not in _ids_visibles("caisses", {"lieu:lutecia": "A"})
	assert "ferree" in _ids_visibles("caisses", {C.REYKJAVIK: "A"})
	assert "ferree" in _ids_visibles("caisses", {C.REYKJAVIK: "S"})


def test_prix_et_article_vendu():
	assert pnj.article_en_vente(DOCS[C.THORDIS], C.CRISTAL) == {"item": C.CRISTAL, "cout_cuivre": C.PRIX, "trophee": None}


def test_noeuds_du_service_et_actions_existent():
	noeuds = DOCS[C.THORDIS]["dialogue"]["noeuds"]
	for cible in DOCS[C.THORDIS]["services"]["vente"]["noeuds"].values():
		assert cible in noeuds
	for n in noeuds.values():
		for c in n["choix"]:
			assert c.get("next") in (None, "fin") or c["next"] in noeuds
			if c.get("action"):
				assert c["action"]["item"] in BASE or c["action"]["item"] == C.CRISTAL


def test_la_commanderie_presente_l_intendante_une_seule_fois_et_garde_le_reste():
	relu = dict(BASE, **{C.COMMANDERIE: dict(DOCS[C.COMMANDERIE], _rev="1-x")})
	sortie = {d["_id"]: d for d in C.generer(relu)}
	entrees = sortie[C.COMMANDERIE].get("pnj") or []
	assert [e["character"] for e in entrees].count(C.THORDIS) == 1
	autres = [e for e in BASE[C.COMMANDERIE].get("pnj") or [] if e.get("character") != C.THORDIS]
	assert all(e in entrees for e in autres)


def test_description_du_cristal_unique_et_sans_provenance():
	desc = DOCS[C.CRISTAL]["description"]
	# Auteur, 05/12 : la description ne dit pas d'où vient le cristal (il y en aura en bien d'autres lieux).
	assert desc == C.T.CRISTAL["description"]
	assert not any(m in desc for m in ("catacombes", "Hekla", "ailleurs", "gouffre"))


def test_regeneration_idempotente_apres_import():
	relu = dict(BASE, **{d["_id"]: dict(d, _rev="1-x") for d in DOCS.values()})
	assert {d["_id"]: d for d in C.generer(relu)} == dict(DOCS)
