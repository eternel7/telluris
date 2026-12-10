"""Renfort des hauts profils (Auteur, 10/12) : `utils/renfort_monstre.py` — armure et compétence de
famille selon le niveau du profil, chance d'affixe d'élite par niveau (`elites.proba_affixe`)."""
import pytest

from models import character_stats
from utils import combat as combat_mod
from utils import elites
from utils import renfort_monstre as rm


def _seq(*valeurs):
	it = iter(valeurs)
	return lambda: next(it)


def _profil(niveau):
	return {"_id": f"profil:p{niveau}", "niveau": niveau, "attributs_modifier": {}}


@pytest.fixture(autouse=True)
def _baremes(monkeypatch):
	monkeypatch.setattr(character_stats, "MONSTRE_ARMURE_PROFIL_NIVEAU", {"5": 1, "6": 2})
	monkeypatch.setattr(character_stats, "MONSTRE_COMPETENCE_PROBA_NIVEAU", {"5": 0.5, "6": 0.8})
	monkeypatch.setattr(character_stats, "ELITE_AFFIXE_PROBA", 0.35)
	monkeypatch.setattr(character_stats, "ELITE_AFFIXE_PROBA_NIVEAU", {"4": 0.35, "5": 0.5, "6": 0.65})


def test_bareme_cle_exacte_derniere_au_dela_defaut_en_deca():
	b = {"5": 1, "6": 2}
	assert rm.valeur_bareme(b, 5, 0) == 1
	assert rm.valeur_bareme(b, 6, 0) == 2
	assert rm.valeur_bareme(b, 9, 0) == 2          # au-delà : la dernière
	assert rm.valeur_bareme(b, 4, 0) == 0          # en deçà : le défaut
	assert rm.valeur_bareme({}, 6, 7) == 7
	assert rm.valeur_bareme(b, None, 0) == 0


def test_armure_par_niveau_jamais_unique_ni_sans_profil():
	assert rm.armure_profil({}, 4) == 0
	assert rm.armure_profil({}, 5) == 1
	assert rm.armure_profil({}, 6) == 2
	assert rm.armure_profil({"tags": [rm.TAG_UNIQUE]}, 6) == 0
	assert rm.armure_profil({}, None) == 0


def test_pool_par_famille_dans_l_ordre_de_priorite():
	vampire = {"tags": ["humanoide", "undead"]}
	assert rm.pool_de(vampire) == rm.POOLS[0][1]                 # les morts avant l'humanoïde
	assert rm.pool_de({"tags": ["animal"]}) == dict((m, p) for m, p in rm.POOLS)[("predateur", "animal")]
	assert rm.pool_de({"tags": ["inconnu"]}) == rm.POOL_DEFAUT


def test_competence_chance_du_niveau_sans_doublon():
	bete = {"tags": ["animal"]}
	assert rm.tirer_competence(bete, 4, rand_fn=_seq(0.0, 0.0)) is None      # hors barème
	assert rm.tirer_competence(bete, 5, rand_fn=_seq(0.6)) is None           # 0,6 ≥ 0,5
	assert rm.tirer_competence(bete, 6, rand_fn=_seq(0.6, 0.0)) == rm.HURLEMENT
	# Déjà connue ⇒ l'autre du pool.
	assert rm.tirer_competence(bete, 6, [rm.HURLEMENT], _seq(0.0, 0.0)) == "competence:monstre_hurlement_de_meute"
	pool = rm.pool_de(bete)
	assert rm.tirer_competence(bete, 6, list(pool), _seq(0.0, 0.0)) is None  # pool épuisé
	assert rm.tirer_competence({"tags": ["animal", rm.TAG_UNIQUE]}, 6, rand_fn=_seq(0.0, 0.0)) is None
	assert rm.tirer_competence(bete, None, rand_fn=_seq(0.0, 0.0)) is None


def test_chance_d_affixe_par_niveau():
	assert elites.proba_affixe(None) == 0.35
	assert elites.proba_affixe(5) == 0.5
	assert elites.proba_affixe(7) == 0.65
	assert elites.tirer_affixes(_seq(0.45), niveau=4) == []
	assert elites.tirer_affixes(_seq(0.45, 0.9, 0.0), niveau=5) != []


def test_snapshot_armure_toujours_competence_au_tirage(monkeypatch):
	from tests._fixtures_magie import espece
	monkeypatch.setattr(combat_mod, "roll_monster_equipment", lambda *a, **k: {})
	monkeypatch.setattr(rm, "tirer_competence", lambda e, n, deja=(), rand_fn=None: rm.HURLEMENT)
	bete = espece(tags=["animal"])
	ref_bas = combat_mod.build_monster_snapshot(bete, _profil(4), 0, equiper=False, calculer_xp=False)
	ref_haut = combat_mod.build_monster_snapshot(bete, _profil(6), 0, equiper=False, calculer_xp=False)
	assert ref_haut.get("armure_naturelle", 0) - ref_bas.get("armure_naturelle", 0) == 2
	assert rm.HURLEMENT not in (ref_haut.get("competences_monstre") or [])   # référence déterministe
	tire = combat_mod.build_monster_snapshot(bete, _profil(6), 0, calculer_xp=False)
	assert rm.HURLEMENT in tire["competences_monstre"]
	sans_profil = combat_mod.build_monster_snapshot(bete, None, 0, calculer_xp=False)
	assert rm.HURLEMENT not in (sans_profil.get("competences_monstre") or [])
