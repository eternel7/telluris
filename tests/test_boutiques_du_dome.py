# tests/test_boutiques_du_dome.py
# Lot unique des boutiques du marché du Dôme + porte de l'atelier d'artefacts (dev/gen_boutiques_du_dome.py).
# Règle 14 bis : chaque contrôle porte sur l'ÉTAT FINAL (dump + lot) et passe avant comme après l'import.

import copy
import glob
import importlib.util
import json
import os

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not DUMPS, reason="aucun dump")


def _gen():
	spec = importlib.util.spec_from_file_location("gen_boutiques_du_dome",
												  os.path.join(RACINE, "dev", "gen_boutiques_du_dome.py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen() if DUMPS else None


@pytest.fixture(scope="module")
def etats():
	with open(DUMPS[-1], encoding="utf-8") as f:
		base = {d["_id"]: d for d in json.load(f)["docs"]}
	lot = G.docs_lot(base)
	return base, lot, dict(base, **{d["_id"]: d for d in lot})


def _joignables(cells, depart):
	"""Cases à 1 reliées au départ en 4-voisinage : la règle d'exploration à pied (scripts/deplacement.js)."""
	vus, pile = {depart}, [depart]
	while pile:
		x, y = pile.pop()
		for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
			if 0 <= ny < len(cells) and 0 <= nx < len(cells[ny]) and cells[ny][nx] == 1 and (nx, ny) not in vus:
				vus.add((nx, ny))
				pile.append((nx, ny))
	return vus


def test_porte_de_l_atelier_joignable_a_pied(etats):
	_, _, final = etats
	M = G.M
	pos = [tuple(n["pos"]) for n in final[G.LIEN_ARTEFACTS]["nodes"] if n["lieu"] == M.MU]
	assert pos == [tuple(M.PORTES[M.ARTEFACTS])]
	assert pos[0] in _joignables(final[M.MU]["cells"], M.SEUIL_POS)
	assert M._portes_praticables(final) == []


def test_porte_de_l_atelier_seule_retouche_du_lien(etats):
	base, _, final = etats
	sans_pos = lambda d: [{k: v for k, v in n.items() if k != "pos"} for n in d["nodes"]]  # noqa: E731
	assert sans_pos(final[G.LIEN_ARTEFACTS]) == sans_pos(base[G.LIEN_ARTEFACTS])


def test_un_seul_lot_reunit_les_deux_precedents(etats):
	base, lot, final = etats
	ids = {d["_id"] for d in lot}
	assert len(ids) == len(lot)
	etape = dict(base)
	for gen in (G.A, G.E):
		etape.update({d["_id"]: d for d in gen.docs_lot(etape)})
	for i, d in etape.items():
		assert G.V.sans_rev(final[i]) == G.V.sans_rev(d) or i == G.LIEN_ARTEFACTS, i
	assert not {e["character"] for e in final[G.M.MARCHE]["pnj"]} & set(G.M.BOUTIQUES_DU_MARCHE)


def test_regeneration_idempotente(etats):
	_, _, final = etats
	importe = copy.deepcopy(final)
	assert G.docs_lot(importe) == []
	assert G.fautes_du_lot([], importe) == []


def test_gen_mu_temples_marche_aligne_sur_l_etat_final(etats):
	"""Rejoué sur dump + lot, le générateur complet de Mu redonne chaque doc à l'identique (alignement du 21/12) :
	portes de la base, champs du jeu et des images conservés, retouches de gen_siege_d_uanna et gen_influence_mu."""
	_, _, final = etats
	M = G.M
	# Les retouches de gen_influence_mu ont leur propre lot (ex. les nuits du Siège, 21/12) : l'état final les compte,
	# sinon le rejeu, qui les reprend, s'écarterait du dump tant que ce lot n'est pas importé.
	final = dict(final, **{d["_id"]: d for d in M._charger("gen_influence_mu").generer(copy.deepcopy(final))[0]})
	docs = M.generer(copy.deepcopy(final))
	ecarts = [d["_id"] for d in docs if d["_id"] in final and M.sans_rev(final[d["_id"]]) != d]
	assert ecarts == []
	assert [d["_id"] for d in docs if d["_id"] not in final] == []


def test_portes_injoignables_signalees_sans_bloquer(etats):
	_, _, final = etats
	M = G.M
	injoignables = M.portes_injoignables(final)
	assert not [f for f in injoignables if M.ARTEFACTS in f]   # celle que ce lot a corrigée
	assert M._portes_praticables(final) == []
