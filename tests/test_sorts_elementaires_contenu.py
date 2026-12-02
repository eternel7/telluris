# tests/test_sorts_elementaires_contenu.py
#
# Contenu de `dev/gen_sorts_elementaires.py` : les sorts passent par le moteur RÉEL (normalisation,
# éligibilité, zone) — une clé mal écrite y disparaîtrait. Aucun dump lu : la base est fabriquée.

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_sorts_elementaires as gen  # noqa: E402
from utils import sorts  # noqa: E402

# Niveaux VIDES de l'école au dump du 02/12/2026 : la demande était de les remplir (≥ 3 chacun).
NIVEAUX_VIDES = (4, 5, 7, 9)
NIVEAUX_COMBLES_MIN = 3


def _moyenne(notation) -> float:
	"""Espérance d'une notation sans formule (`2D6`, `1D4`, `3`)."""
	total = 0.0
	for terme in str(notation).split("+"):
		m = re.fullmatch(r"(\d+)D(\d+)", terme.strip())
		total += int(m.group(1)) * (int(m.group(2)) + 1) / 2 if m else float(terme)
	return total


def _base_minimale(avec_invocation_ailleurs=False) -> dict:
	"""Le strict nécessaire aux gardes : vocation, composants employés, modèle de recette, espèce."""
	items = {c["item"] for s in gen.SORTS for c in s["composants"]}
	base = {i: {"_id": i, "type": "item"} for i in items}
	base["rules:vocations"] = {"_id": "rules:vocations", "value": [{"id": "elementaliste", "magie": gen.ECOLE}]}
	base["sort:ancien"] = {"_id": "sort:ancien", "type": "sort", "magie": gen.ECOLE, "niveau": 0,
						   "composants": [{"item": i} for i in items]}
	base["item:grimoire_ancien"] = {"_id": "item:grimoire_ancien", "type": "item",
									"sous_categorie": "grimoire", "sorts": ["sort:ancien"]}
	base["recette:grimoire_ancien"] = {"_id": "recette:grimoire_ancien", "type": "recette",
									   "objet_final": "grimoire_ancien",
									   "matieres_premieres": [{"item": "parchemin", "quantite": 1}]}
	base[gen.INVOCATION_ESPECE] = {
		"_id": gen.INVOCATION_ESPECE, "type": "espece", "nom": "Elementaux",
		"base_attributes": {"V": {"min": 4, "max": 7}, "F": {"min": 35, "max": 65},
							"R": {"min": 35, "max": 65}, "Ag": {"min": 20, "max": 40}}}
	base["sort:appel_ailleurs_3"] = {"_id": "sort:appel_ailleurs_3", "type": "sort", "magie": "Nature",
									 "niveau": gen.INVOCATION_NIVEAU, "cout_pm": 36,
									 "invocation": {"espece": "espece:loup"}}
	if avec_invocation_ailleurs:
		base["sort:appel_ailleurs_3"]["invocation"]["espece"] = gen.INVOCATION_ESPECE
	return base


def _tous():
	docs, _lignes, erreurs = gen.tous_les_sorts(_base_minimale())
	assert not erreurs
	return docs


@pytest.mark.parametrize("doc", gen.SORTS, ids=lambda d: d["_id"])
def test_sort_lancable_en_combat_sans_rien_perdre_a_la_normalisation(doc):
	assert doc["magie"] == gen.ECOLE
	norm = sorts.normaliser_sort(doc)
	assert norm is not None and sorts.capacite_utilisable_combat(norm)
	if doc["cible"] == "ennemi":
		assert sorts.effets_agissent_sur_cible(norm["effets"])
	if doc.get("zone"):
		assert norm["zone"], "zone écartée par la normalisation"
	assert "vol" not in doc["effets"], "l'Élémentaire n'a pas de sort de vol (Auteur)"


@pytest.mark.parametrize("doc", gen.SORTS, ids=lambda d: d["_id"])
def test_catalyseur_en_tete_et_plus_faible_que_le_consomme(doc):
	cata, conso = doc["composants"]
	assert (cata["consomme"], conso["consomme"]) == (False, True)
	if "degats" in cata["bonus"] and "degats" in conso["bonus"]:
		assert _moyenne(cata["bonus"]["degats"]) < _moyenne(conso["bonus"]["degats"])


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


def test_les_niveaux_vides_sont_combles():
	niveaux = [d["niveau"] for d in _tous()]
	for n in NIVEAUX_VIDES:
		assert niveaux.count(n) >= NIVEAUX_COMBLES_MIN, n
	assert set(range(1, 11)) <= set(niveaux)


def test_zones_persistantes_sont_offensives_et_maintenues():
	persistantes = [d for d in gen.SORTS if d.get("zone") and d.get("maintien")]
	assert persistantes
	for d in persistantes:
		assert d["cible"] == "ennemi" and sorts.est_maintenu(sorts.normaliser_sort(d))


def test_etreinte_de_la_roche_petrifie_seule_et_porte_la_famille():
	d = next(s for s in gen.SORTS if s["_id"] == "sort:etreinte_de_la_roche")
	assert sum(d["effets"].get(c, 0) for c in sorts.ETATS_MENTAUX) == 1
	assert d["effets"]["petrification"] == 1 and d["famille"] == sorts.FAMILLE_ENVOUTEMENT


def test_invocation_maintenue_calibree_par_le_generateur_partage():
	doc, _ligne, erreurs = gen.sort_invocation(_base_minimale())
	assert not erreurs
	norm = sorts.normaliser_sort(doc)
	assert sorts.est_invocation(norm) and sorts.est_maintenu(norm)
	espece = _base_minimale()[gen.INVOCATION_ESPECE]
	attendu = gen.inv_maint.entretien(gen.inv_maint.puissance(espece, None, 1), gen.ECOLE)
	assert doc["maintien"] == attendu
	assert doc["cout_pm"] == round(36 * gen.inv_maint.PART_LANCEMENT)


def test_invocation_refusee_si_l_espece_est_deja_invoquee():
	_doc, _ligne, erreurs = gen.sort_invocation(_base_minimale(avec_invocation_ailleurs=True))
	assert any("déjà invoquée" in e for e in erreurs)


def test_ids_uniques():
	ids = [d["_id"] for d in _tous()]
	assert len(ids) == len(set(ids))


def test_construire_emet_sorts_grimoires_recettes_puis_rien_une_fois_importe():
	base = _base_minimale()
	docs, _lignes, erreurs = gen.construire(base)
	assert not erreurs
	nb = len(_tous())
	assert [d["type"] for d in docs].count("sort") == nb
	assert [d["type"] for d in docs].count("item") == nb
	assert [d["type"] for d in docs].count("recette") == nb
	base.update({d["_id"]: d for d in docs})
	docs, _lignes, erreurs = gen.construire(base)
	assert (docs, erreurs) == ([], [])


def test_collision_d_id_refuse_le_lot():
	base = _base_minimale()
	base["sort:bourbier"] = {"_id": "sort:bourbier", "type": "sort", "nom": "Autre chose"}
	_docs, _lignes, erreurs = gen.construire(base)
	assert any("sort:bourbier" in e for e in erreurs)


def test_composant_jamais_employe_par_l_ecole_refuse():
	base = _base_minimale()
	base["sort:ancien"]["composants"] = []
	_docs, _lignes, erreurs = gen.construire(base)
	assert any("n'est le composant d'aucun sort" in e for e in erreurs)
