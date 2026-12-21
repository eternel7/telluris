# tests/test_gen_reykjavik_chambres.py
# Doublage des zones habitables Maison → Chambre de Reykjavík (dev/gen_reykjavik_chambres.py).
# Données en constante (CLAUDE.md §20) : le test passe avant comme après l'import du lot (§14 bis).

import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gen_reykjavik_chambres as gen
from utils import proprietes

MAISON = {"x": 48, "y": 29, "w": 24, "h": 15, "rot": 0, "forme": "rectangle", "zone": gen.SOURCE}
CHAMBRE = {"x": 30, "y": 22, "w": 6, "h": 4, "rot": 0, "forme": "rectangle", "zone": gen.CIBLE}


def _lieu():
	return {"_id": gen.LIEU, "categorie": "ville", "zone_influences": [copy.deepcopy(CHAMBRE), copy.deepcopy(MAISON)]}


def _zones(zid):
	t = zid.split("_")[-1]
	return {"_id": zid, "type": "zone_influence", "type_propriete": t}


def test_chaque_zone_maison_ouvre_aussi_la_chambre():
	lieu = gen.appliquer(_lieu())
	types = proprietes.types_achetables_ici(lieu, {"x": 48, "y": 29}, get_doc_fn=_zones)
	assert set(types) == {"maison", "chambre"}
	doubles = [p for p in lieu["zone_influences"] if p["zone"] == gen.CIBLE and gen._geo(p) == gen._geo(MAISON)]
	assert len(doubles) == 1


def test_idempotent_apres_import():
	une = gen.appliquer(_lieu())
	deux = gen.appliquer(copy.deepcopy(une))
	assert deux == une


def test_les_autres_placements_restent_intacts():
	lieu = gen.appliquer(_lieu())
	sans_double = [p for p in lieu["zone_influences"]
				   if not (p["zone"] == gen.CIBLE and gen._geo(p) == gen._geo(MAISON))]
	assert sans_double == _lieu()["zone_influences"]
