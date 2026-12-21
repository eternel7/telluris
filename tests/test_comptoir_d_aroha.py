# tests/test_comptoir_d_aroha.py
# Aroha Tāwhiri tient un comptoir de négociant au marché du Dôme (dev/gen_comptoir_d_aroha.py).
# Règle 14 bis : chaque contrôle porte sur l'ÉTAT FINAL (dump + lot) et passe avant comme après l'import.

import copy
import glob
import importlib.util
import json
import os

import pytest

from models import character_stats
from tests import libelles_liens

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not DUMPS, reason="aucun dump")


def _gen():
	spec = importlib.util.spec_from_file_location("gen_comptoir_d_aroha",
												  os.path.join(RACINE, "dev", "gen_comptoir_d_aroha.py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen() if DUMPS else None


@pytest.fixture(scope="module")
def etats():
	with open(DUMPS[-1], encoding="utf-8") as f:
		base = {d["_id"]: d for d in json.load(f)["docs"]}
	lot = G.delta(G.docs_lot(base), base)
	final = dict(base, **{d["_id"]: d for d in lot})
	return base, lot, final


def test_le_comptoir_est_un_negociant_de_mu(etats):
	_, _, final = etats
	c = final[G.COMPTOIR]
	assert c["categorie"] in character_stats.CATEGORIES_NEGOCE
	assert c["lieu_parent"] == "lieu:mu"
	assert [e["character"] for e in c["pnj"]] == [G.AROHA]


def test_aroha_quitte_le_marche_sans_toucher_aux_autres(etats):
	base, _, final = etats
	autres = lambda doc: [e for e in doc.get("pnj") or [] if e.get("character") != G.AROHA]  # noqa: E731
	assert G.AROHA not in [e.get("character") for e in final[G.M.MARCHE]["pnj"]]
	assert autres(final[G.M.MARCHE]) == autres(base[G.M.MARCHE])
	assert {k: v for k, v in final[G.M.MARCHE].items() if k not in ("pnj", "_rev")} == \
		{k: v for k, v in base[G.M.MARCHE].items() if k not in ("pnj", "_rev")}


def test_porte_depuis_le_marche_aux_libelles_inverses(etats):
	_, _, final = etats
	lien = final["link:comptoir_d_aroha_de_mu_to_marche_du_dome"]
	assert {n["lieu"] for n in lien["nodes"]} == {G.COMPTOIR, G.M.MARCHE}
	assert libelles_liens.libelles_inverses([lien], final) == []


def test_aroha_recoit_les_livraisons(etats):
	_, _, final = etats
	a = final[G.AROHA]
	accueil = a["dialogue"]["noeuds"][a["dialogue"]["noeud_depart"]]
	livraison = [c for c in accueil["choix"] if c["id"] == "livraison"]
	assert len(livraison) == 1 and livraison[0]["action"] == {"service": "transport", "op": "livrer"}
	for n in a["services"]["transport"]["noeuds"].values():
		assert n in a["dialogue"]["noeuds"]
	# Ses sujets d'origine restent.
	assert {"encheres", "rumeur"} <= {c["id"] for c in accueil["choix"]}


def test_regeneration_idempotente(etats):
	_, _, final = etats
	importe = copy.deepcopy(final)
	assert G.delta(G.docs_lot(importe), importe) == []
	assert G.fautes_du_lot(G.docs_lot(importe), importe) == []
