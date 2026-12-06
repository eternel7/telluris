# tests/test_retours_donjon.py
# Le contrôle partagé des entrées dérobées d'un donjon à étages (tests/retours_donjon.py).

from tests.retours_donjon import entrees_derobees

DONJON = {"_id": "donjon:d", "type": "donjon", "mode": "etages",
		  "battle_maps": [{"lieu": "lieu:e1"}, {"lieu": "lieu:e2"}]}


def _docs(**extra):
	docs = {"donjon:d": DONJON, "lieu:e1": {"acces": {}}, "lieu:e2": {}, "lieu:porte": {}}
	docs.update(extra)
	return docs


def _lien(id_, a, b, bouton_a=None):
	na = {"lieu": a, "pos": [0, 0]}
	if bouton_a is not None:
		na["bouton"] = bouton_a
	return {"_id": id_, "type": "connection", "nodes": [na, {"lieu": b, "pos": [1, 1]}]}


def test_retour_du_dernier_etage_ouvert_depuis_la_surface_est_une_faute():
	liens = [_lien("link:retour", "lieu:porte", "lieu:e2")]
	assert entrees_derobees(liens, _docs()) == [("link:retour", "lieu:porte", "lieu:e2", 2)]


def test_retour_a_sens_unique_passe():
	assert entrees_derobees([_lien("link:retour", "lieu:porte", "lieu:e2", bouton_a=False)], _docs()) == []


def test_etage_profond_garde_par_son_propre_acces_passe():
	assert entrees_derobees([_lien("link:retour", "lieu:porte", "lieu:e2")], _docs(**{"lieu:e2": {"acces": {}}})) == []


def test_entree_par_l_etage_1_et_passage_entre_etages_passent():
	liens = [_lien("link:entree", "lieu:porte", "lieu:e1"), _lien("link:descente", "lieu:e1", "lieu:e2")]
	assert entrees_derobees(liens, _docs()) == []
