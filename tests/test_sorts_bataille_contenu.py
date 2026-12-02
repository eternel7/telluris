# tests/test_sorts_bataille_contenu.py
#
# Contenu de `dev/gen_sorts_bataille.py` : les sorts passent par le moteur RÉEL (normalisation,
# éligibilité, zone) — une clé mal écrite y disparaîtrait. Aucun dump lu : la base est fabriquée.

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_sorts_bataille as gen  # noqa: E402
from utils import sorts, zones_effet  # noqa: E402

# Niveaux CREUX de l'école au dump du 02/12/2026 (sorts en base) : la demande était de les
# porter à trois, comme l'Élémentaire.
EN_BASE = {1: 3, 2: 0, 3: 1, 5: 2, 6: 1, 9: 2}
NIVEAU_MIN_PAR_PALIER = 3


def _moyenne(notation) -> float:
	"""Espérance d'une notation sans formule (`2D6`, `1D4`, `3`)."""
	total = 0.0
	for terme in str(notation).split("+"):
		m = re.fullmatch(r"(\d+)D(\d+)", terme.strip())
		total += int(m.group(1)) * (int(m.group(2)) + 1) / 2 if m else float(terme)
	return total


def _base_minimale() -> dict:
	"""Le strict nécessaire aux gardes : vocation, composants employés, animations, modèle de recette."""
	items = {c["item"] for s in gen.SORTS for c in s["composants"]}
	base = {i: {"_id": i, "type": "item"} for i in items}
	base.update({s["animation"]: {"_id": s["animation"], "type": "animation"} for s in gen.SORTS})
	base["rules:vocations"] = {"_id": "rules:vocations", "value": [{"id": "mage", "magie": gen.ECOLE}]}
	base["sort:ancien"] = {"_id": "sort:ancien", "type": "sort", "magie": gen.ECOLE, "niveau": 0,
						   "composants": [{"item": i} for i in items]}
	base["item:grimoire_ancien"] = {"_id": "item:grimoire_ancien", "type": "item",
									"sous_categorie": "grimoire", "sorts": ["sort:ancien"]}
	base["recette:grimoire_ancien"] = {"_id": "recette:grimoire_ancien", "type": "recette",
									   "objet_final": "grimoire_ancien",
									   "matieres_premieres": [{"item": "parchemin", "quantite": 1}]}
	return base


def _sort(slug):
	return next(s for s in gen.SORTS if s["_id"] == "sort:" + slug)


@pytest.mark.parametrize("doc", gen.SORTS, ids=lambda d: d["_id"])
def test_sort_lancable_en_combat_sans_rien_perdre_a_la_normalisation(doc):
	assert doc["magie"] == gen.ECOLE
	norm = sorts.normaliser_sort(doc)
	assert norm is not None and sorts.capacite_utilisable_combat(norm)
	if doc["cible"] == "ennemi":
		assert sorts.effets_agissent_sur_cible(norm["effets"])
	if doc.get("zone"):
		assert norm["zone"], "zone écartée par la normalisation"
	for cle, valeur in doc["effets"].items():
		if cle not in ("duree", "buffs", "lien_vie"):
			assert norm["effets"].get(cle), f"{cle} perdu à la normalisation"


@pytest.mark.parametrize("doc", gen.SORTS, ids=lambda d: d["_id"])
def test_catalyseur_en_tete_et_plus_faible_que_le_consomme(doc):
	cata, conso = doc["composants"]
	assert (cata["consomme"], conso["consomme"]) == (False, True)
	for cle in ("degats", "degats_pm"):
		if cle in cata["bonus"] and cle in conso["bonus"]:
			assert _moyenne(cata["bonus"][cle]) < _moyenne(conso["bonus"][cle])
	for cle in ("saut", "maintien_reduction"):
		if cle in cata["bonus"] and cle in conso["bonus"]:
			assert cata["bonus"][cle] < conso["bonus"][cle]


@pytest.mark.parametrize("doc", gen.SORTS, ids=lambda d: d["_id"])
def test_garde_fous_des_formules(doc):
	buffs = doc["effets"].get("buffs") or {}
	assert not isinstance(buffs.get("V"), str), "jamais de V par formule"
	for valeur in buffs.values():
		if isinstance(valeur, str):
			assert int(re.search(r"/(\d+)\}", valeur).group(1)) >= 3, "buff ≤ {Car/3}"
	duree = doc["effets"].get("duree")
	if isinstance(duree, str):
		effets = sorts.normaliser_sort(doc)["effets"]
		assert sorts.resoudre_effets(effets, {"Int": 80}, lambda n: 1)["duree"] <= 6


def test_chaque_palier_de_1_a_10_a_au_moins_trois_sorts():
	ajoutes = {}
	for d in gen.SORTS:
		ajoutes[d["niveau"]] = ajoutes.get(d["niveau"], 0) + 1
	for niveau, deja in EN_BASE.items():
		assert deja + ajoutes.get(niveau, 0) >= NIVEAU_MIN_PAR_PALIER, niveau


def test_sorts_d_etat_portent_la_famille_et_un_seul_etat():
	etats = [d for d in gen.SORTS if any(d["effets"].get(c) for c in sorts.ETATS_MENTAUX)]
	assert {d["_id"] for d in etats} == {"sort:rune_d_interdit", "sort:cri_de_stentor"}
	for d in etats:
		assert sum(d["effets"].get(c, 0) for c in sorts.ETATS_MENTAUX) == 1
		assert d["famille"] == sorts.FAMILLE_ENVOUTEMENT


def test_cri_de_stentor_se_lance_engage():
	"""Déroute PURE : provoquer même engagé (aucun dégât)."""
	assert sorts.provocation_pure(_sort("cri_de_stentor")["effets"])


def test_herse_de_force_est_un_mur_persistant_en_travers_de_l_axe():
	d = _sort("herse_de_force")
	norm = sorts.normaliser_sort(d)
	assert d["cible"] == "ennemi" and sorts.est_maintenu(norm)
	cases = zones_effet.cases_zone(norm["zone"], lanceur=(0, 5), cible=(0, 0))
	assert sorted(cases) == [(x, 0) for x in range(-2, 3)]


def test_rappel_a_la_muraille_fait_sauter_un_allie():
	norm = sorts.normaliser_sort(_sort("rappel_a_la_muraille"))
	assert norm["cible"] == "allie" and norm["effets"]["saut"] == 4
	assert not sorts.capacite_utilisable_exploration(norm)


def test_pacte_des_dioscures_est_un_lien_de_vie_maintenu():
	norm = sorts.normaliser_sort(_sort("pacte_des_dioscures"))
	assert norm["cible"] == "allie" and sorts.est_maintenu(norm)
	assert norm["effets"]["lien_vie"]["part"] and norm["effets"]["lien_vie"]["reduction"]


def test_ids_uniques():
	ids = [d["_id"] for d in gen.tous_les_sorts()]
	assert len(ids) == len(set(ids))


def test_construire_emet_sorts_grimoires_recettes_puis_rien_une_fois_importe():
	base = _base_minimale()
	docs, _lignes, erreurs = gen.construire(base)
	assert not erreurs
	nb = len(gen.SORTS)
	assert [d["type"] for d in docs].count("sort") == nb
	assert [d["type"] for d in docs].count("item") == nb
	assert [d["type"] for d in docs].count("recette") == nb
	base.update({d["_id"]: d for d in docs})
	docs, _lignes, erreurs = gen.construire(base)
	assert (docs, erreurs) == ([], [])


def test_collision_d_id_refuse_le_lot():
	base = _base_minimale()
	base["sort:ancile"] = {"_id": "sort:ancile", "type": "sort", "nom": "Autre chose"}
	_docs, _lignes, erreurs = gen.construire(base)
	assert any("sort:ancile" in e for e in erreurs)


def test_composant_jamais_employe_par_l_ecole_refuse():
	base = _base_minimale()
	base["sort:ancien"]["composants"] = []
	_docs, _lignes, erreurs = gen.construire(base)
	assert any("n'est le composant d'aucun sort" in e for e in erreurs)
