# tests/test_etats_mentaux_contenu.py
#
# Contenu des états mentaux (`dev/gen_etats_mentaux.py`) : 9 sorts Illusoire (3 par état),
# 3 chants de ménestrel à instrument, tag `sans_esprit` posé sans doublon. Les sorts passent
# par le moteur RÉEL (normalisation, éligibilité) : une clé mal écrite y disparaîtrait.

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_etats_mentaux as gen  # noqa: E402
from utils import competences, sorts  # noqa: E402


@pytest.mark.parametrize("doc", gen.SORTS, ids=lambda d: d["_id"])
def test_sort_illusoire_lancable_avec_sa_paire_de_composants(doc):
	assert doc["magie"] == "Illusoire"
	norm = sorts.normaliser_sort(doc)
	assert sorts.capacite_utilisable_combat(norm)
	assert sorts.effets_agissent_sur_cible(norm["effets"])
	assert sum(norm["effets"][c] for c in sorts.ETATS_MENTAUX) == 1, "un état par sort"
	compos = doc["composants"]
	assert [c["consomme"] for c in compos] == [False, True], "catalyseur AVANT le consommé"


def test_trois_sorts_par_etat_dont_un_maintenu_pour_charme_et_envoutement():
	for cle in sorts.ETATS_MENTAUX:
		lot = [d for d in gen.SORTS if d["effets"].get(cle)]
		assert len(lot) == 3, cle
	maintenus = {next(c for c in sorts.ETATS_MENTAUX if d["effets"].get(c))
				 for d in gen.SORTS if d.get("maintien")}
	assert maintenus == {"charme", "envoutement"}


@pytest.mark.parametrize("doc", gen.CHANTS, ids=lambda d: d["_id"])
def test_chant_de_menestrel_exige_un_instrument(doc):
	norm = competences.normaliser_competence(doc)
	assert doc["vocation"] == "menestrel" and competences.est_active(norm)
	assert norm["arme"]["tags"] == ["instrument"]
	assert sorts.capacite_utilisable_combat(norm)


def test_un_chant_par_etat():
	etats = [next(c for c in sorts.ETATS_MENTAUX if d["effets"].get(c)) for d in gen.CHANTS]
	assert sorted(etats) == sorted(sorts.ETATS_MENTAUX)


def test_ids_uniques():
	ids = [d["_id"] for d in gen.SORTS + gen.CHANTS]
	assert len(ids) == len(set(ids))


def test_tag_sans_esprit_ajoute_une_fois_sans_rev():
	base = {eid: {"_id": eid, "_rev": "1-x", "type": "espece", "tags": ["undead"]}
			for eid in gen.SANS_ESPRIT}
	base[gen.SANS_ESPRIT[0]]["tags"].append(sorts.TAG_SANS_ESPRIT)
	docs, erreurs = gen.especes_taguees(base)
	assert not erreurs
	assert len(docs) == len(gen.SANS_ESPRIT) - 1, "déjà tagué : non réémis"
	for d in docs:
		assert "_rev" not in d and d["tags"] == ["undead", sorts.TAG_SANS_ESPRIT]
	assert base[gen.SANS_ESPRIT[1]]["tags"] == ["undead"], "le dump n'est pas muté"
