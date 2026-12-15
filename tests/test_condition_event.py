"""Condition `event` (événements des cités) : barrières, présence des PNJ, dialogues, linter,
banc 🧪 — un seul prédicat, `calendrier.event_ok`."""

import pytest

from models import character_stats
from utils import acces, apercu_dialogue, banc_test, calendrier, lint_dialogues, pnj

JOUR = 2 * 3600
LENDIT = {"_id": "event:lutecia_lendit", "type": "event", "nom": "Foire du Lendit",
		  "categorie": "foire", "cite": "lieu:lutecia", "lieux": ["lieu:lendit_plaine"],
		  "debut": {"mois": 6, "jour": 11}, "duree_jours": 14, "recurrence": {"annees": 1},
		  "enigmes": ["enigme:a", "enigme:b"]}
DOCS = {LENDIT["_id"]: LENDIT}


def instant(mois: int, jour: int, annee: int = 3) -> float:
	return ((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * JOUR + 60


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)


def _a_l_instant(monkeypatch, t):
	monkeypatch.setattr(acces, "now_epoch", lambda: int(t))


# ─── Barrière et présence (vocabulaire `acces`) ─────────────────────────────────────────

def test_la_plaine_n_ouvre_que_pendant_la_foire(monkeypatch):
	plaine = {"_id": "lieu:lendit_plaine",
			  "acces": {"refus": "Les loges ne sont pas montées.",
						"conditions": [{"event": {"id": LENDIT["_id"]}}]}}
	_a_l_instant(monkeypatch, instant(6, 12))
	assert acces.acces_autorise({}, plaine, DOCS.get)[0]
	_a_l_instant(monkeypatch, instant(7, 2))
	ok, raison = acces.acces_autorise({}, plaine, DOCS.get)
	assert not ok and raison == "Les loges ne sont pas montées."


def test_attendu_faux_et_dans_jours(monkeypatch):
	avant = [{"event": {"id": LENDIT["_id"], "dans_jours": 5}}]
	hors = [{"event": {"id": LENDIT["_id"], "attendu": False}}]
	_a_l_instant(monkeypatch, instant(6, 7))
	assert acces.clauses_remplies({}, avant, DOCS.get)
	assert acces.clauses_remplies({}, hors, DOCS.get)
	_a_l_instant(monkeypatch, instant(6, 2))
	assert not acces.clauses_remplies({}, avant, DOCS.get)
	_a_l_instant(monkeypatch, instant(6, 20))
	assert not acces.clauses_remplies({}, hors, DOCS.get)


def test_l_enigme_de_l_edition(monkeypatch):
	_a_l_instant(monkeypatch, instant(6, 12, annee=1))
	assert acces.clauses_remplies({}, [{"event": {"id": LENDIT["_id"], "enigme": "enigme:a"}}], DOCS.get)
	assert not acces.clauses_remplies({}, [{"event": {"id": LENDIT["_id"], "enigme": "enigme:b"}}], DOCS.get)
	_a_l_instant(monkeypatch, instant(6, 12, annee=2))
	assert acces.clauses_remplies({}, [{"event": {"id": LENDIT["_id"], "enigme": "enigme:b"}}], DOCS.get)


@pytest.mark.parametrize("filtre", [
	{"id": "event:inconnu"}, {"id": "lieu:lutecia"}, {"id": LENDIT["_id"], "attendus": False},
	{"id": LENDIT["_id"], "dans_jours": -1}, {"id": LENDIT["_id"], "attendu": "non"}, "event:x"])
def test_fail_closed(monkeypatch, filtre):
	_a_l_instant(monkeypatch, instant(6, 12))
	assert not acces.clauses_remplies({}, [{"event": filtre}], DOCS.get)


def test_sous_filtre_fautif_signale_par_le_linter_des_lieux():
	lieu = {"acces": {"conditions": [{"event": {"id": LENDIT["_id"], "dans_jour": 3}}]}}
	assert "event.dans_jour" in acces.conditions_invalides(lieu)
	propre = {"acces": {"conditions": [{"event": {"id": LENDIT["_id"], "dans_jours": 3}}]}}
	assert acces.conditions_invalides(propre) == []
	assert "event" in acces.vocabulaire_conditions()["cles"]


def test_presence_d_un_pnj_de_fete(monkeypatch):
	lieu = {"_id": "lieu:lutecia", "pnj": [{"character": "pnj:crieur", "probabilite": 1,
										   "conditions": [{"event": {"id": LENDIT["_id"]}}]}]}
	cond = lambda c, conds: acces.clauses_remplies(c, conds, DOCS.get)
	_a_l_instant(monkeypatch, instant(6, 12))
	assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, lambda conds: cond({}, conds)) == ["pnj:crieur"]
	_a_l_instant(monkeypatch, instant(8, 1))
	assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, lambda conds: cond({}, conds)) == []


# ─── Dialogues ──────────────────────────────────────────────────────────────────────────

def _ctx(t, forces=()):
	return pnj.contexte_dialogue({}, {}, lambda _l: 0,
								 events_etat=calendrier.etats_events([LENDIT], t, set(forces)))


def test_choix_de_dialogue_avant_pendant_apres():
	avant = {"event": {"id": LENDIT["_id"], "dans_jours": 10, }}
	pendant = {"event": {"id": LENDIT["_id"]}}
	assert pnj.condition_ok(avant, _ctx(instant(6, 3)))
	assert not pnj.condition_ok(pendant, _ctx(instant(6, 3)))
	assert pnj.condition_ok(pendant, _ctx(instant(6, 20)))
	assert not pnj.condition_ok(avant, _ctx(instant(7, 20)))
	# Sans état injecté : jamais en cours (fail-closed).
	assert not pnj.condition_ok(pendant, pnj.contexte_dialogue({}, {}, lambda _l: 0))
	assert pnj.condition_ok({"event": {"id": LENDIT["_id"], "attendu": False}},
							pnj.contexte_dialogue({}, {}, lambda _l: 0))


def test_le_linter_connait_event_et_refuse_un_filtre_fautif():
	assert lint_dialogues.CONDITIONS_STRUCTUREES == set(pnj.CONDITIONS_STRUCTUREES)

	def doc(cond):
		return {"_id": "pnj:crieur", "type": "pnj", "dialogue": {"noeud_depart": "a", "noeuds": {
			"a": {"texte": "…", "choix": [{"id": "x", "label": "…", "next": "fin", "condition": cond}]}}}}

	ok = lint_dialogues.analyser([doc({"event": {"id": LENDIT["_id"], "dans_jours": 5}})])
	assert ok["erreurs"] == 0
	ko = lint_dialogues.analyser([doc({"event": {"id": LENDIT["_id"], "jours": 5}})])
	assert ko["erreurs"] == 1


def test_apercu_des_dialogues():
	d = {"dialogue": {"noeuds": {"a": {"choix": [{"id": "x", "condition": {"event": {"id": LENDIT["_id"]}}}]}}}}
	assert apercu_dialogue.inventaire_conditions(d)["event"] == [LENDIT["_id"]]
	ctx = apercu_dialogue.contexte_apercu(d, {"events_en_cours": [LENDIT["_id"]]})
	assert pnj.condition_ok({"event": {"id": LENDIT["_id"]}}, ctx)


# ─── Banc 🧪 ────────────────────────────────────────────────────────────────────────────

def test_le_banc_force_un_evenement_pour_le_seul_personnage_de_test(monkeypatch):
	_a_l_instant(monkeypatch, instant(8, 1))
	test = {"test": True}
	banc_test.forcer_condition(test, "event", {"id": LENDIT["_id"]}, True, DOCS.get, 0)
	assert test["events_forces"] == [LENDIT["_id"]]
	cond = [{"event": {"id": LENDIT["_id"]}}]
	assert acces.clauses_remplies(test, cond, DOCS.get)
	# Le même champ sur un vrai personnage ne force rien.
	assert not acces.clauses_remplies({"events_forces": [LENDIT["_id"]]}, cond, DOCS.get)
	banc_test.forcer_condition(test, "event", {"id": LENDIT["_id"]}, False, DOCS.get, 0)
	assert not acces.clauses_remplies(test, cond, DOCS.get)
	with pytest.raises(ValueError):
		banc_test.forcer_condition(test, "event", {"id": "event:inconnu"}, True, DOCS.get, 0)
