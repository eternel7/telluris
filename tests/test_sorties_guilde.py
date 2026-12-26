# tests/test_sorties_guilde.py
# Sorties directes des maisons de guilde (dev/gen_sorties_guilde.py), sur un monde minimal : jamais le dump,
# pour passer avant comme après l'import du lot (CLAUDE.md §14 bis).

import pytest

from dev import gen_sorties_guilde as gen
from tests.libelles_liens import libelles_inverses
from utils import colonisation, focalisation, proprietes, transport
from utils.lieux import depart_interdit

PIECES = {"facade": "guilde_aventurier_exterieur", "reception": "guilde_aventurier",
		  "comptoir": "guilde_aventurier_comptoir", "bureau": "bureau_maitre_guilde"}


def _lien(id_, a, pos_a, b):
	return {"_id": id_, "type": "connection", "metadata": {"type": "x", "status": "ouvert"},
			"nodes": [{"lieu": a, "pos": pos_a}, {"lieu": b, "pos": [0, 0]}]}


def _monde(facade=True):
	docs = [{"_id": "lieu:ville", "type": "lieu", "categorie": "ville", "label": "Ville"},
			{"_id": "lieu:forge", "type": "lieu", "categorie": "forge", "label": "Forge", "lieu_parent": "lieu:ville"}]
	docs += [{"_id": f"lieu:{p}", "type": "lieu", "categorie": c, "label": p, "lieu_parent": "lieu:ville"}
			 for p, c in PIECES.items() if facade or p != "facade"]
	# La forge en tête : le premier voisin de la ville n'est pas la guilde.
	docs.append(_lien("link:a_forge", "lieu:ville", [1, 1], "lieu:forge"))
	if facade:
		docs += [_lien("link:b", "lieu:ville", [7, 9], "lieu:facade"), _lien("link:c", "lieu:facade", [0, 0], "lieu:reception")]
	else:
		docs.append(_lien("link:b", "lieu:ville", [7, 9], "lieu:reception"))
	docs += [_lien("link:d", "lieu:reception", [0, 0], "lieu:comptoir"), _lien("link:e", "lieu:comptoir", [0, 0], "lieu:bureau")]
	return {d["_id"]: d for d in docs}


def _importe(monde):
	return {**monde, **{d["_id"]: {**d, "_rev": "1-a"} for d in gen.delta(monde)}}


def _graphe(monde):
	focalisation.reset_graphe_cache()
	g = focalisation.charger_graphe(lambda sel, **_k: [d for d in monde.values() if d["type"] == "connection"])
	focalisation.reset_graphe_cache()
	return g


def test_comptoir_et_bureau_ressortent_sur_la_case_de_la_porte():
	lot = gen.sorties(_monde())
	assert {d["nodes"][1]["lieu"] for d in lot} == {"lieu:comptoir", "lieu:bureau"}
	for d in lot:
		assert d["nodes"][0]["lieu"] == "lieu:ville" and d["nodes"][0]["pos"] == [7, 9]
	assert libelles_inverses(lot, _monde()) == []


def test_sens_unique_du_dedans():
	for d in gen.sorties(_monde()):
		assert depart_interdit(d, "lieu:ville", {"x": 7, "y": 9})
		assert not depart_interdit(d, d["nodes"][1]["lieu"], {"x": 0, "y": 0})


def test_une_maison_sans_facade_sort_par_sa_reception():
	lot = gen.sorties(_monde(facade=False))
	assert [d["nodes"][1]["lieu"] for d in lot] == ["lieu:bureau", "lieu:comptoir"]
	assert all(d["nodes"][0]["pos"] == [7, 9] for d in lot)


def test_une_sortie_de_reception_deja_en_base_est_retiree():
	vieux = "link:sortie_directe_reception_to_ville"
	monde = _importe(_monde())
	monde[vieux] = {**_lien(vieux, "lieu:ville", [7, 9], "lieu:reception"), "_rev": "1-a"}
	assert gen.delta(monde) == [{"_id": vieux, "_deleted": True}]


def test_rejouable_et_realigne_sur_une_porte_deplacee():
	monde = _importe(_monde())
	assert gen.delta(monde) == []
	monde["link:b"]["nodes"][0]["pos"] = [3, 4]
	assert [d["nodes"][0]["pos"] for d in gen.delta(monde)] == [[3, 4]] * 2


def test_maison_sans_porte_refusee():
	monde = _monde()
	del monde["link:b"]
	with pytest.raises(SystemExit):
		gen.sorties(monde)


def test_le_guidage_entre_par_la_facade_et_sort_au_plus_court():
	g = _graphe(_importe(_monde()))
	aller = focalisation.prochaine_etape(g, "lieu:ville", "lieu:bureau")
	assert (aller["suivant"], aller["link_id"], aller["distance"]) == ("lieu:facade", "link:b", 4)
	retour = focalisation.prochaine_etape(g, "lieu:bureau", "lieu:ville")
	assert (retour["suivant"], retour["distance"]) == ("lieu:ville", 1)


def test_porte_effective_ne_traverse_pas_la_ville():
	g = _graphe(_importe(_monde()))
	portes = transport.portes_du_parent(g, "lieu:ville")
	assert set(portes) == {"lieu:forge", "lieu:facade"}
	for piece in ("lieu:reception", "lieu:comptoir", "lieu:bureau"):
		assert transport.porte_effective(g, portes, piece, "lieu:ville") == (7, 9)


def test_le_quartier_ne_compte_la_guilde_qu_une_fois():
	def voisins(monde):
		liens = [d for d in monde.values() if d["type"] == "connection"]
		return proprietes.voisinage(liens, "lieu:ville", 7, 9, 2, monde.get)["voisins"]
	assert voisins(_importe(_monde())) == voisins(_monde())


def test_la_guilde_d_une_implantation_ressort_deja_droit_sur_la_carte():
	"""Une seule pièce : le lien né avec elle suffit, dans les deux sens."""
	imp = {"_id": "implantation:x", "label": "Sens"}
	b = {"id": "b1", "type": "maison_guilde", "categorie": "guilde_colonie", "pos": [3, 5]}
	lieu, lien = colonisation.creer_sous_lieu(imp, b, colonisation.regles(lambda _id: None), "x.webp")
	assert lieu["categorie"] == "guilde_colonie"
	assert [(n["lieu"], n["pos"]) for n in lien["nodes"]] == [("implantation:x", [3, 5]), (lieu["_id"], [0, 0])]
	assert not any(depart_interdit(lien, n["lieu"], {"x": n["pos"][0], "y": n["pos"][1]}) for n in lien["nodes"])
