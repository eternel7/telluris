"""Debuffs des monstres selon le profil (Auteur, 09/12) : `utils/debuffs_monstre.py`, effets
`marque` (plus de dissimulation) et `anti_soin` (soins reçus réduits) du moteur."""
import pytest

from models import character_stats
from utils import combat as combat_mod
from utils import debuffs_monstre as dm
from utils import equipement_monstre, simulateur, sorts


def _seq(*valeurs):
	it = iter(valeurs)
	return lambda: next(it)


def _profil(niveau, role=None):
	tags = {"magique": ["magique"], "distance": ["distance"]}.get(role, [])
	return {"_id": f"profil:p{niveau}", "niveau": niveau, "restriction_tags": tags}


@pytest.fixture(autouse=True)
def _bareme(monkeypatch):
	monkeypatch.setattr(character_stats, "MONSTRE_DEBUFF_PROBA_NIVEAU",
						{"3": 0.35, "4": 0.5, "5": 0.65, "6": 0.8})
	monkeypatch.setattr(character_stats, "ANTI_SOIN_PCT_MAX", 90)


# ── Tirage ───────────────────────────────────────────────────────────────────────

def test_pool_du_role_et_niveau_minimal():
	assert dm.candidats(None) == []
	assert dm.candidats(_profil(2)) == []                          # sous vétéran : rien
	melee3 = dm.candidats(_profil(3))
	assert melee3 == [cid for n, cid in dm.POOLS[equipement_monstre.ROLE_MELEE] if n <= 3]
	assert dm.MARQUE not in melee3 and dm.MARQUE in dm.candidats(_profil(4))
	assert dm.PLAIE in dm.candidats(_profil(4, "magique"))
	assert dm.MARQUE in dm.candidats(_profil(3, "distance"))


def test_chance_du_niveau_et_double_au_plus_haut():
	assert dm.tirer(_profil(3), rand_fn=_seq(0.5)) == []           # 0.5 ≥ 0.35
	un = dm.tirer(_profil(3), rand_fn=_seq(0.1, 0.0))
	assert un == [dm.candidats(_profil(3))[0]]
	deux = dm.tirer(_profil(dm.NIVEAU_DOUBLE, "magique"), rand_fn=_seq(0.1, 0.0, 0.0))
	assert len(deux) == 2 and len(set(deux)) == 2
	assert dm.tirer(_profil(1), rand_fn=_seq(0.0)) == []


def test_poser_range_sorts_et_competences_sans_doublon():
	snap = {"sorts_connus": ["sort:maladresse"]}
	dm.poser(snap, ["sort:maladresse", dm.MARQUE])
	assert snap == {"sorts_connus": ["sort:maladresse"], "competences_monstre": [dm.MARQUE]}


# ── Effets ───────────────────────────────────────────────────────────────────────

def test_normalisation_des_deux_effets():
	eff = sorts._bonus_dict({"marque": 3, "anti_soin": 150, "duree": 2})
	assert eff["marque"] == 1 and eff["anti_soin"] == 100
	assert sorts.part_durative(eff)
	assert not sorts.part_durative(sorts._bonus_dict({"marque": 1}))   # sans durée : rien


def test_entree_de_combat_et_anti_soin():
	j = {"id": "joueur_0", "nom": "Zora", "currentPV": 10, "pv_max": 100, "effets_actifs": []}
	combat_mod._empiler_effet_combat(j, {"id": "competence:x", "nom": "Plaie"},
									 {"anti_soin": 50, "duree": 2}, 1)
	assert combat_mod._soin_recu(j, 20) == 10
	combat_mod._empiler_effet_combat(j, {"id": "competence:y", "nom": "Pire"},
									 {"anti_soin": 100, "duree": 2}, 1)
	assert combat_mod._soin_recu(j, 20) == 2                         # le plus fort, plafonné à 90 %
	assert combat_mod._soin_recu({}, 20) == 20 and combat_mod._soin_recu(j, -5) == -5


def test_soutien_reduit_par_l_anti_soin():
	j = {"id": "joueur_0", "nom": "Zora", "currentPV": 10, "pv_max": 100, "currentPM": 0, "pm_max": 0,
		 "effets_actifs": [{"source_id": "x", "anti_soin": 50, "restants": 2}]}
	c = {"tour": 1, "log": [], "joueurs": [j], "monstres": []}
	combat_mod._appliquer_soutien(c, j, j, {"id": "sort:soin", "nom": "Soin"}, {"pv": 20})
	assert j["currentPV"] == 20


def test_marque_interdit_la_dissimulation():
	marque = [{"source_id": dm.MARQUE, "marque": 1, "restants": 2}]
	j = {"id": "joueur_0", "nom": "Zora", "ag": 50, "pos": {"x": 1, "y": 1}, "effets_actifs": marque}
	c = {"tour": 1, "log": [], "joueurs": [j], "monstres": []}
	combat_mod._activer_furtivite(c, j, 3)
	assert not j.get("furtif") and "marqué" in c["log"][-1]["texte"]
	assert simulateur._dissimulation_payable(
		dict(j, actions_restantes=3, currentPM=99),
		{"dissimulations": [{"source": {"cout_pm": 0}}]}) is None


def test_un_furtif_marque_est_revele(monkeypatch):
	reveles = []
	monkeypatch.setattr(combat_mod, "_briser_furtivite", lambda c, j: reveles.append(j["id"]))
	j = {"id": "joueur_0", "nom": "Zora", "currentPV": 50, "pv_max": 50, "furtif": True,
		 "effets_actifs": []}
	c = {"tour": 1, "log": [], "joueurs": [j], "monstres": []}
	combat_mod._appliquer_effet_sur_cible(c, j, {"id": dm.MARQUE, "nom": "Marque"},
										  {"marque": 1, "duree": 3}, 1)
	assert reveles == ["joueur_0"] and combat_mod.est_marque(j)


def test_snapshot_humanoide_seul_et_jamais_en_reference(monkeypatch):
	from tests._fixtures_magie import espece
	monkeypatch.setattr(combat_mod.debuffs_monstre, "tirer", lambda profil, rand_fn=None: [dm.MARQUE])
	monkeypatch.setattr(combat_mod, "roll_monster_equipment", lambda *a, **k: {})
	humanoide = espece(tags=[character_stats.TAG_HUMANOIDE])
	snap = combat_mod.build_monster_snapshot(humanoide, None, 0, calculer_xp=False)
	assert dm.MARQUE in snap["competences_monstre"]
	ref = combat_mod.build_monster_snapshot(humanoide, None, 0, equiper=False, calculer_xp=False)
	assert dm.MARQUE not in (ref.get("competences_monstre") or [])
	bete = combat_mod.build_monster_snapshot(espece(), None, 0, calculer_xp=False)
	assert dm.MARQUE not in (bete.get("competences_monstre") or [])
