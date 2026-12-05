"""`dev/gen_griffons_montmartre.py` — les griffons de la Butte, sur le dernier dump.

1. **Griffon au nord des connexions de Lutecia** : sur les cases juste au nord des portes
   France ↔ Lutecia, le pool d'un combat de zone (`especes_rencontrables` du lieu PEUPLÉ)
   contient le griffon.
2. **Et seulement là** : aucune autre zone de danger 1 de France ne le reçoit ; le seul autre
   rattachement reste la zone très dangereuse d'avant.
3. **Le reste du lieu est intact** (seul le placement visé change).
4. **Idempotent.**
"""

import copy
import glob
import os

import pytest

from dev import gen_griffons_montmartre as g
from utils import zones as Z

DUMPS = sorted(glob.glob(os.path.join(g.RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not DUMPS, reason="aucun dump committé")


@pytest.fixture(scope="module")
def base():
	return g.charger(DUMPS[-1])


@pytest.fixture(scope="module")
def france(base):
	return g.generer(base)[0]


def _get(base, france):
	return lambda i: france if i == g.LIEU_ID else base.get(i)


def _pool(base, france, x, y):
	lp = Z.peupler_lieu(france, _get(base, france))
	zd = Z.load_zone_defs_for_lieu(lp, _get(base, france))
	actifs = [p for p in lp["zone_influences"]
			  if zd.get(p.get("zone")) and Z.compute_zone_intensity(x, y, p, zd[p["zone"]]) > 0]
	return Z.especes_rencontrables(lp, Z.cles_actives(actifs))


def _portes_lutecia(base):
	return [n["pos"] for d in base.values() if d.get("type") == "connection"
			for n in d.get("nodes", []) if n.get("lieu") == g.LIEU_ID
			and any(m.get("lieu") == "lieu:lutecia" for m in d["nodes"])]


def _sans_griffon(lieu):
	"""Le lieu SANS l'apport du générateur : le dump peut déjà le contenir (importé le 03/12)."""
	lieu = copy.deepcopy(lieu)
	p = lieu["zone_influences"][g.index_placement(lieu)]
	p["rencontres"] = [r for r in p.get("rencontres") or [] if r != g.GRIFFON]
	return lieu


def test_griffon_au_nord_des_connexions_de_lutecia(base, france):
	portes = _portes_lutecia(base)
	y_haut = min(y for _, y in portes)
	nord = {(x, y_haut - 1) for x, y in portes if y == y_haut}
	assert nord
	for x, y in nord:
		assert g.GRIFFON in _pool(base, france, x, y)
		assert g.GRIFFON not in _pool(base, _sans_griffon(base[g.LIEU_ID]), x, y)


def test_seul_ce_placement_recoit_le_griffon(base, france):
	avec = [i for i, p in enumerate(france["zone_influences"]) if g.GRIFFON in (p.get("rencontres") or [])]
	assert avec == [g.index_placement(france)]
	entree = [r for r in france.get("rencontres", []) if r.get("espece") == g.GRIFFON]
	assert entree == [r for r in base[g.LIEU_ID].get("rencontres", []) if r.get("espece") == g.GRIFFON]


def test_reste_du_lieu_intact(base, france):
	avant = copy.deepcopy(base[g.LIEU_ID])
	avant.pop("_rev", None)
	i = g.index_placement(france)
	apres = copy.deepcopy(france)
	apres["zone_influences"][i].pop("rencontres")
	avant["zone_influences"][i].pop("rencontres", None)
	assert apres == avant


def test_idempotent(base, france):
	assert g.appliquer_france(france) == france
