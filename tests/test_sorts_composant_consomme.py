# tests/test_sorts_composant_consomme.py
# Renfort d'un composant CONSOMMÉ : bonus écrit + COMPOSANT_CONSOMME_RENFORT_PCT % des
# effets de base du sort (sorts.renfort_effets), résolu au lancement.

import pytest

from models import character_stats as cs
from utils import sorts

CARACTS = {"Vol": 48, "Int": 40}


@pytest.fixture(autouse=True)
def _pct(monkeypatch):
	monkeypatch.setattr(cs, "COMPOSANT_CONSOMME_RENFORT_PCT", 75)


def _sort(effets=None, composants=None, **champs):
	return sorts.normaliser_sort({
		"_id": "sort:x", "type": "sort", "nom": "X", "magie": "Nature", "cout_pm": 5,
		"effets": effets or {},
		"composants": composants if composants is not None else [
			{"item": "item:cata", "consomme": False, "bonus": {"degats": "3"}},
			{"item": "item:conso", "consomme": True, "bonus": {"degats": "2D6"}},
		], **champs})


def _lance(sort, *engages, des_fn=None):
	return sorts.resoudre_effets(sorts.effets_effectifs(sort, list(engages)), CARACTS, des_fn)


@pytest.mark.parametrize("notation, attendu", [
	("5D10+8", "3D10+10"),   # 3,75 dés : 3 gardés, 0,75 × 5,5 + 6 = 10,1
	("1D6", "3"),            # 0,75 × 3,5 = 2,6
	("4D6", "3D6"),
	("1", "1"),
	("", ""),
])
def test_part_d_une_notation(notation, attendu):
	assert sorts._part_notation(notation, 75) == attendu


def test_le_renfort_suit_le_sort_et_ses_formules():
	eff = _lance(_sort({"degats": "5D10+{Vol/6}"}), "item:conso")
	assert eff["degats"] == "5D10+8+2D6+3D10+10"
	assert "amplification" not in eff


def test_le_catalyseur_seul_ne_renforce_rien_et_n_est_pas_amplifie():
	s = _sort({"degats": "4D6"})
	assert _lance(s, "item:cata")["degats"] == "4D6+3"
	assert _lance(s, "item:cata", "item:conso")["degats"] == "4D6+3+2D6+3D6"


def test_soin_duree_buffs_et_malus():
	s = _sort({"soin": "4D6", "duree": 1, "buffs": {"R": 10, "Ag": -20, "V": -1}, "regen_pv": -4},
			  [{"item": "item:conso", "consomme": True, "bonus": {"duree": 1}}])
	tires = []
	eff = _lance(s, "item:conso", des_fn=lambda n: tires.append(n) or 7)
	assert tires == ["4D6+3D6"]
	assert eff["pv"] == 7
	assert eff["duree"] == 3          # 1 + 1 écrit + 1 (au moins 1)
	assert eff["buffs"] == {"R": 18, "Ag": -35, "V": -2}
	assert eff["regen_pv"] == -7


def test_ce_qui_n_est_jamais_amplifie():
	base = {"degats": "4D6", "saut": 3, "drain_pv": 40, "cout_pv": 10, "partage_soin": 20,
			"vol": 1, "duree": 2, "lien_vie": {"part": 50, "reduction": 10}}
	eff = _lance(_sort(base), "item:conso")
	for cle in ("saut", "drain_pv", "cout_pv", "partage_soin", "vol", "lien_vie"):
		assert eff[cle] == base[cle], cle


def test_deux_consommes_se_partagent_le_renfort():
	s = _sort({"pv": 40}, [{"item": f"item:{n}", "consomme": True, "bonus": {}} for n in "ab"])
	assert _lance(s, "item:a")["pv"] == 55
	assert _lance(s, "item:a", "item:b")["pv"] == 70


def test_invocation_et_entretien():
	inv = _sort(invocation={"espece": "espece:loup", "nombre": 2, "duree": 4})
	bloc = sorts.doc_effectif(inv, sorts.effets_effectifs(inv, ["item:conso"]))["invocation"]
	assert (bloc["duree"], bloc["nombre"]) == (7, 2)
	tenu = _sort({"buffs": {"R": 10}}, maintien=6)
	doc = sorts.doc_effectif(tenu, sorts.effets_effectifs(tenu, ["item:conso"]))
	assert doc["maintien"] == 6 - sorts.RENFORT_MAINTIEN


def test_a_zero_seul_le_bonus_ecrit_reste(monkeypatch):
	monkeypatch.setattr(cs, "COMPOSANT_CONSOMME_RENFORT_PCT", 0)
	s = _sort({"degats": "4D6"})
	assert _lance(s, "item:conso")["degats"] == "4D6+2D6"
	assert "amplification" not in sorts.effets_effectifs(s, ["item:conso"])


def test_le_payload_annonce_le_gain_reel():
	"""Ce que la pastille du composant annonce = ce que le lancement ajoute."""
	s = _sort({"degats": "5D10+{Vol/6}", "buffs": {"V": -2}, "duree": 2})
	cata, conso = sorts._composants_payload(s, {"inventaire": ["item:conso"]}, lambda _i: None, CARACTS)
	assert cata["bonus"]["degats"] == "3"
	assert conso["bonus"]["degats"] == "3D10+10+2D6"
	assert conso["bonus"]["duree"] == 2
	assert conso["bonus"]["buffs"] == {"V": -2}
