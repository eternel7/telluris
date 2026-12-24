# tests/test_murs_defis_contenu.py
#
# Contenu de `dev/gen_murs_defis.py` : chaque doc passe par le moteur RÉEL. Vaut avant comme
# après l'import du lot (CLAUDE.md § 14 bis) : l'état final est `MONDE` = dump + lot.

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

import gen_competences_1_10  # noqa: E402
import gen_murs_defis as gen  # noqa: E402
from utils import combat as combat_mod, murs, murs_visuels, sorts  # noqa: E402
from utils.competences import normaliser_competence  # noqa: E402
from utils.combat import resolve_action  # noqa: E402
from _fixtures_magie import combat, joueur, monstre  # noqa: E402

BASE = {d["_id"]: d for d in json.load(open(gen.dernier_dump(), encoding="utf-8"))["docs"]
		if isinstance(d, dict) and d.get("_id")}
LOT, ERREURS = gen.construire(BASE)
MONDE = {**BASE, **{d["_id"]: d for d in LOT}}


def _ids(docs):
	return [d["_id"] for d in docs]


def test_lot_sans_erreur_et_idempotent():
	assert ERREURS == []
	assert gen.construire(MONDE) == ([], [])


def test_chaque_doc_est_au_monde_et_hors_du_compte_de_parite():
	for doc in gen.SORTS + gen.COMPETENCES:
		assert MONDE[doc["_id"]]["nom"] == doc["nom"]
	assert set(_ids(gen.COMPETENCES)) <= gen_competences_1_10.HORS_COMPTE
	ids = _ids(gen.SORTS + gen.COMPETENCES)
	assert len(ids) == len(set(ids))


def test_chaque_sort_a_grimoire_recette_et_sa_paire_de_composants():
	for doc in gen.SORTS:
		slug = doc["_id"].split(":", 1)[1]
		assert f"item:grimoire_{slug}" in MONDE and f"recette:grimoire_{slug}" in MONDE, slug
		assert [c["consomme"] for c in doc["composants"]] == [False, True]


def test_le_cri_du_guerrier_garde_son_id_et_change_de_nom():
	assert MONDE[gen.RENOMMEE]["nom"] == gen.NOUVEAU_NOM
	assert MONDE[gen.RENOMMEE]["vocation"] == "guerrier"
	noms = [d["nom"] for d in MONDE.values()
			if str(d["_id"]).startswith("competence:") and d.get("nom") == "Défi"]
	assert len(noms) == 1


def test_les_defis_du_duelliste():
	"""Niveau 0 sans malus, puis un malus qui ne décroît jamais ; tous résistibles."""
	niveaux = [d["niveau"] for d in gen.DEFIS]
	malus = [d["effets"].get("provocation_malus", 0) for d in gen.DEFIS]
	assert niveaux == sorted(set(niveaux)) and niveaux[0] == 0 and malus[0] == 0
	assert malus == sorted(malus) and all(malus[1:])
	assert all(d["effets"]["provocation_resistible"] and d["vocation"] == "duelliste" for d in gen.DEFIS)


def _norme(doc):
	norm = sorts.normaliser_sort(doc) if doc["type"] == "sort" else normaliser_competence(doc)
	return norm


@pytest.mark.parametrize("doc", gen.MURS + [d for d in gen.AUTRES if d.get("mur")], ids=lambda d: d["_id"])
@pytest.mark.parametrize("carac", [20, 80])
def test_chaque_mur_se_dresse_12_a_24_rounds(doc, carac, monkeypatch):
	norm = _norme(doc)
	norm["incantation"] = 1   # l'incantation longue a ses propres tests
	norm.pop("arme", None)
	j, m = joueur(x=2, y=4, pm=200), monstre(x=3, y=4)
	j["caracts_base"] = {}
	monkeypatch.setattr(combat_mod, "caracts_effectives", lambda _a: dict.fromkeys(
		("V", "F", "R", "Ag", "Vol", "Int", "Cha", "Ch"), carac))
	cd = combat([j], [m])
	x, y = (3, 4) if doc["mur"]["forme"] == "anneau" else (2, 3)
	kind = doc["type"]
	res = resolve_action(cd, kind, dx=x, dy=y,
						 **{kind: {"doc": norm, "effets": norm["effets"], "composants_engages": [],
								   "poids_consommes": 0} if kind == "sort" else norm})
	assert not res.get("error"), res
	segs = murs.segments(cd)
	attendu = doc["mur"]["cases"] - (1 if doc["mur"]["forme"] == "anneau" else 0)   # le lanceur en occupe une
	assert len(segs) == attendu or doc["mur"]["cases"] > 5, "la carte borne les longues barres"
	assert all(12 <= s["jusqu_a"] - cd["tour"] <= 24 and s["pv"] > 0 for s in segs)


def test_chaque_mur_a_sa_planche():
	slugs = {d["_id"].split(":", 1)[1] for d in gen.MURS + gen.AUTRES if d.get("mur")}
	assert slugs <= set(murs_visuels.VISUELS)
	assert all(bool(murs_visuels.VISUELS[d["_id"].split(":", 1)[1]].get("anneau"))
			   == (d["mur"]["forme"] == "anneau") for d in gen.MURS)
