# tests/test_etals_du_dome.py
# Ngaio, Mareikura et Pania tiennent une boutique au marché du Dôme (dev/gen_etals_du_dome.py).
# Règle 14 bis : chaque contrôle porte sur l'ÉTAT FINAL (dump + lot) et passe avant comme après l'import.

import copy
import glob
import importlib.util
import json
import os

import pytest

from tests import libelles_liens

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not DUMPS, reason="aucun dump")


def _gen():
	spec = importlib.util.spec_from_file_location("gen_etals_du_dome", os.path.join(RACINE, "dev", "gen_etals_du_dome.py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen() if DUMPS else None


@pytest.fixture(scope="module")
def etats():
	with open(DUMPS[-1], encoding="utf-8") as f:
		base = {d["_id"]: d for d in json.load(f)["docs"]}
	lot = G.delta(G.docs_lot(base), base)
	return base, dict(base, **{d["_id"]: d for d in lot})


def test_chaque_marchand_tient_sa_boutique_de_mu(etats):
	_, final = etats
	for pid, (lieu_id, _l, _p, categorie, _t) in G.ETALS.items():
		lieu = final[lieu_id]
		assert lieu["categorie"] == categorie and lieu["lieu_parent"] == "lieu:mu"
		assert [e["character"] for e in lieu["pnj"]] == [pid]


def test_le_marche_ne_garde_que_les_autres(etats):
	base, final = etats
	restants = [e["character"] for e in final[G.M.MARCHE]["pnj"]]
	assert not set(restants) & set(G.QUITTENT_LE_MARCHE)
	attendus = [e for e in base[G.M.MARCHE]["pnj"] if e["character"] not in G.QUITTENT_LE_MARCHE]
	assert final[G.M.MARCHE]["pnj"] == attendus


def test_portes_aux_libelles_inverses(etats):
	_, final = etats
	liens = [final[f"link:{lieu_id.split(':', 1)[1]}_to_marche_du_dome"] for lieu_id, *_ in G.ETALS.values()]
	assert libelles_liens.libelles_inverses(liens, final) == []


def test_le_rayon_remplace_la_vente_et_le_tenancier_est_greffe(etats):
	base, final = etats
	for pid, (_lieu, _l, _p, categorie, _t) in G.ETALS.items():
		doc, generique = final[pid], base["pnj:marchand_" + categorie]
		accueil = doc["dialogue"]["noeuds"][doc["dialogue"]["noeud_depart"]]
		assert not any((c.get("action") or {}).get("service") == "vente" for c in accueil["choix"])
		assert "vente" not in doc["services"]
		gen_accueil = generique["dialogue"]["noeuds"][generique["dialogue"]["noeud_depart"]]
		ids = [c["id"] for c in accueil["choix"]]
		for c in gen_accueil["choix"]:
			if c.get("next") != "fin":
				assert ids.count(c["id"]) == 1
		for service, bloc in generique["services"].items():
			assert doc["services"][service] == bloc
			for n in (bloc.get("noeuds") or {}).values():
				assert n in doc["dialogue"]["noeuds"]
		assert ids[-1] == "fin"


def test_les_sujets_propres_restent(etats):
	base, final = etats
	for pid in G.ETALS:
		propres = [c["id"] for c in base[pid]["dialogue"]["noeuds"]["accueil"]["choix"]
				   if (c.get("action") or {}).get("service") != "vente" and c.get("next") != "fin"]
		ids = [c["id"] for c in final[pid]["dialogue"]["noeuds"]["accueil"]["choix"]]
		assert ids[:len(propres)] == propres


def test_regeneration_idempotente(etats):
	_, final = etats
	importe = copy.deepcopy(final)
	assert G.delta(G.docs_lot(importe), importe) == []
	assert G.fautes_du_lot(G.docs_lot(importe), importe) == []
