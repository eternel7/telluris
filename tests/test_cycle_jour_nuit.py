"""Cycle jour / nuit de Telluris (utils/calendrier.py) : heure, période, transitions, date,
condition `periode` (dialogues, barrières, présence de PNJ, linter, aperçu), banc 🧪, payload.
Aucune base, aucune horloge système : `now` est fixé par le test."""

import os
import time

import pytest

from models import character_stats
from utils import acces, apercu_dialogue, banc_test, calendrier, lint_dialogues, pnj

ORIGINE = 1_000_000          # origine quelconque : le cycle ne dépend que de l'écart
JOUR = 2 * 3600              # jour de Telluris par défaut (CALENDRIER_HEURES_PAR_JOUR = 2)


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", ORIGINE)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)
	monkeypatch.setattr(character_stats, "CYCLE_NUIT_FRACTION", 1 / 3)


def t(minutes: float, secondes: float = 0, jour: int = 10) -> float:
	"""Instant réel : `jour` jours de Telluris après l'origine, puis minutes:secondes réelles."""
	return ORIGINE + jour * JOUR + minutes * 60 + secondes


# ─── Heure et période (spec § 10.1) ─────────────────────────────────────────────────────

@pytest.mark.parametrize("m, s, heure, periode", [
	(0, 0, "00:00", "nuit"), (10, 0, "02:00", "nuit"), (19, 59, "03:59", "nuit"),
	(20, 0, "04:00", "jour"), (60, 0, "12:00", "jour"), (99, 59, "19:59", "jour"),
	(100, 0, "20:00", "nuit"), (110, 0, "22:00", "nuit"), (119, 59, "23:59", "nuit"),
	(120, 0, "00:00", "nuit"),
])
def test_heure_et_periode(m, s, heure, periode):
	assert calendrier.heure_telluris(t(m, s))["libelle"] == heure
	assert calendrier.periode_journee(t(m, s)) == periode


def test_durees_un_tiers_de_nuit():
	debut_jour, debut_nuit = calendrier.bornes_jour()
	assert debut_jour == pytest.approx(20 * 60) and debut_nuit == pytest.approx(100 * 60)
	assert JOUR - (debut_nuit - debut_jour) == pytest.approx(40 * 60)


# ─── Changement de date (§ 10.2) ────────────────────────────────────────────────────────

def test_la_date_change_a_minuit_et_la_nuit_continue():
	avant, apres = t(119, 59), t(120, 0)
	assert calendrier.date_telluris(apres)["jour_abs"] == calendrier.date_telluris(avant)["jour_abs"] + 1
	assert calendrier.periode_journee(avant) == calendrier.periode_journee(apres) == "nuit"
	assert calendrier.periode_journee(t(140, 0)) == "jour"     # 04:00 du jour suivant


def test_etat_journee_prochain_changement():
	soir = calendrier.etat_journee(t(90))                       # 18:00, jour
	assert soir["periode"] == "jour" and soir["periode_suivante"] == "nuit"
	assert soir["reste_s"] == pytest.approx(10 * 60)
	assert soir["changement_epoch"] == pytest.approx(t(100))
	tard = calendrier.etat_journee(t(110))                      # 22:00 : jusqu'à 04:00 du lendemain
	assert tard["changement_epoch"] == pytest.approx(t(140))
	tot = calendrier.etat_journee(t(5))                         # 01:00 : jusqu'à 04:00 du même jour
	assert tot["changement_epoch"] == pytest.approx(t(20))
	assert tot["date"]["jour_abs"] == 10 and tot["heure"] == "01:00"
	assert calendrier.periode_journee(tard["changement_epoch"]) == "jour"
	assert calendrier.periode_journee(soir["changement_epoch"]) == "nuit"


def test_avant_l_origine():
	assert calendrier.heure_telluris(ORIGINE - 60)["libelle"] == "23:48"
	assert calendrier.periode_journee(ORIGINE - 60) == "nuit"


# ─── Configuration (§ 10.3) ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("heures", [1.0, 2.0, 3.5, 24.0])
def test_la_nuit_suit_la_duree_du_jour(monkeypatch, heures):
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", heures)
	spj = heures * 3600
	debut_jour, debut_nuit = calendrier.bornes_jour()
	assert spj - (debut_nuit - debut_jour) == pytest.approx(spj / 3)
	base = ORIGINE + 7 * spj
	assert calendrier.heure_telluris(base + spj / 6)["libelle"] == "04:00"
	assert calendrier.periode_journee(base + spj / 6) == "jour"
	assert calendrier.periode_journee(base + spj * 5 / 6) == "nuit"
	assert calendrier.periode_journee(base + spj * 5 / 6 - 1) == "jour"


def test_fraction_reglable_et_bornee(monkeypatch):
	monkeypatch.setattr(character_stats, "CYCLE_NUIT_FRACTION", 0.5)
	assert calendrier.heure_telluris(t(30))["libelle"] == "06:00"
	assert calendrier.periode_journee(t(30)) == "jour" and calendrier.periode_journee(t(29, 59)) == "nuit"
	monkeypatch.setattr(character_stats, "CYCLE_NUIT_FRACTION", 0)
	assert calendrier.fraction_nuit() > 0
	monkeypatch.setattr(character_stats, "CYCLE_NUIT_FRACTION", 1)
	assert calendrier.fraction_nuit() < 1


def test_variable_de_monde_chargee_et_bornee():
	assert "CYCLE_NUIT_FRACTION" in character_stats.current_world_variables()


# ─── Cohérence (§ 10.4) ─────────────────────────────────────────────────────────────────

def test_independant_du_fuseau_local(monkeypatch):
	instant = t(57, 13)
	reference = calendrier.etat_journee(instant)
	if not hasattr(time, "tzset"):
		pytest.skip("tzset indisponible")
	for tz in ("Pacific/Auckland", "America/Los_Angeles", "UTC"):
		monkeypatch.setenv("TZ", tz)
		time.tzset()
		assert calendrier.etat_journee(instant) == reference
	monkeypatch.delenv("TZ", raising=False)
	time.tzset()


def test_meme_instant_meme_resultat_pour_tous():
	a = {"_id": "character:a"}
	b = {"_id": "character:b", "periode_forcee": "jour"}          # sans `test` : ignoré
	assert calendrier.periode_effective(a, t(110)) == calendrier.periode_effective(b, t(110)) == "nuit"


# ─── Moment dit par un PNJ ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("m, moment", [
	(25, "au petit matin"), (45, "dans la matinée"), (65, "dans l'après-midi"), (95, "en fin de journée"),
	(101, "à la nuit tombée"), (119, "au cœur de la nuit"), (15, "avant l'aube"),
])
def test_moment(m, moment):
	assert calendrier.etat_journee(t(m))["moment"] == moment


# ─── Condition `periode` : barrières et présence (vocabulaire `acces`) ─────────────────

def _a_l_instant(monkeypatch, instant):
	monkeypatch.setattr(acces, "now_epoch", lambda: int(instant))


def test_barriere_de_nuit(monkeypatch):
	ruelle = {"_id": "lieu:ruelle", "acces": {"refus": "Revenez à la nuit.",
											  "conditions": [{"periode": "nuit"}]}}
	_a_l_instant(monkeypatch, t(110))
	assert acces.acces_autorise({}, ruelle, {}.get)[0]
	_a_l_instant(monkeypatch, t(60))
	assert acces.acces_autorise({}, ruelle, {}.get) == (False, "Revenez à la nuit.")


@pytest.mark.parametrize("filtre", ["midi", "", None, {"id": "nuit"}, ["nuit"]])
def test_fail_closed_et_signale(monkeypatch, filtre):
	_a_l_instant(monkeypatch, t(110))
	assert not acces.clauses_remplies({}, [{"periode": filtre}], {}.get)
	assert "periode" in acces.conditions_invalides({"acces": {"conditions": [{"periode": filtre}]}})


def test_vocabulaire_et_disjonction(monkeypatch):
	assert acces.conditions_invalides({"acces": {"conditions": [{"periode": "jour"}]}}) == []
	assert "periode" in acces.vocabulaire_conditions()["cles"]
	_a_l_instant(monkeypatch, t(60))
	assert acces.clauses_remplies({}, [{"ou": [{"periode": "nuit"}, {"periode": "jour"}]}], {}.get)


def test_presence_d_un_garde_de_nuit(monkeypatch):
	lieu = {"_id": "lieu:porte", "pnj": [
		{"character": "pnj:garde_nuit", "probabilite": 1, "conditions": [{"periode": "nuit"}]},
		{"character": "pnj:marchand", "probabilite": 1, "conditions": [{"periode": "jour"}]}]}
	cond = lambda conds: acces.clauses_remplies({}, conds, {}.get)
	_a_l_instant(monkeypatch, t(110))
	assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, cond) == ["pnj:garde_nuit"]
	_a_l_instant(monkeypatch, t(60))
	assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, cond) == ["pnj:marchand"]


# ─── Dialogues ──────────────────────────────────────────────────────────────────────────

def test_choix_de_dialogue_et_combinaison_avec_un_evenement():
	nuit = pnj.contexte_dialogue({}, {}, lambda _l: 0, periode="nuit",
								 events_etat={"event:fete": {"jours": 0, "enigme": None}})
	assert pnj.condition_ok({"periode": "nuit"}, nuit)
	assert not pnj.condition_ok({"periode": "jour"}, nuit)
	assert pnj.condition_ok({"periode": "nuit", "event": {"id": "event:fete"}}, nuit)
	assert not pnj.condition_ok({"periode": "nuit", "event": {"id": "event:autre"}}, nuit)
	# Sans période injectée : jamais vraie (fail-closed).
	sans = pnj.contexte_dialogue({}, {}, lambda _l: 0)
	assert not pnj.condition_ok({"periode": "nuit"}, sans) and not pnj.condition_ok({"periode": "jour"}, sans)


def test_le_linter_connait_periode():
	assert lint_dialogues.CONDITIONS_STRUCTUREES == set(pnj.CONDITIONS_STRUCTUREES)

	def doc(cond):
		return {"_id": "pnj:garde", "type": "pnj", "dialogue": {"noeud_depart": "a", "noeuds": {
			"a": {"texte": "…", "choix": [{"id": "x", "label": "…", "next": "fin", "condition": cond}]}}}}

	assert lint_dialogues.analyser([doc({"periode": "nuit"})])["erreurs"] == 0
	assert lint_dialogues.analyser([doc({"periode": "soir"})])["erreurs"] == 1


def _doc_moment(texte, services=None, action=None):
	choix = {"id": "x", "label": "…", "next": "fin"}
	if action:
		choix["action"] = action
	return {"_id": "pnj:garde", "type": "pnj", "services": services or {}, "dialogue": {
		"noeud_depart": "a", "noeuds": {
			"a": {"texte": texte, "choix": [choix]},
			"fin": {"texte": "…", "choix": [{"id": "q", "label": "Au revoir", "next": "a"}]}}}}


def _alertes_moment(doc):
	return [t for t in lint_dialogues.analyser([doc])["trouvailles"] if "{moment}" in t["message"]]


def test_le_linter_connait_periode_et_moment():
	# Posés par routers/pnj.py : ni l'un ni l'autre n'est un placeholder inconnu.
	assert {"periode", "moment"} <= lint_dialogues.PLACEHOLDERS_CONNUS
	r = lint_dialogues.analyser([_doc_moment("Il fait {periode}, {moment}.")])
	assert r["erreurs"] == 0 and r["avertissements"] == 0


@pytest.mark.parametrize("services, action", [
	(None, {"service": "transport", "op": "accepter"}),     # un choix déclenche un service
	({"transport": {"noeuds": {"accepte": "a"}}}, None),     # le router y saute après l'action
])
def test_moment_dans_un_noeud_de_service_avertit(services, action):
	alertes = _alertes_moment(_doc_moment("Revenez {moment}.", services, action))
	assert [(a["niveau"], a["noeud"]) for a in alertes] == [("avertissement", "a")]


def test_periode_dans_un_noeud_de_service_ne_dit_rien():
	doc = _doc_moment("Il fait {periode}.", action={"service": "transport", "op": "accepter"})
	assert lint_dialogues.analyser([doc])["avertissements"] == 0


def test_apercu_des_dialogues():
	d = {"dialogue": {"noeuds": {"a": {"choix": [{"id": "x", "condition": {"periode": "nuit"}}]}}}}
	assert apercu_dialogue.inventaire_conditions(d)["periode"] == ["nuit"]
	assert pnj.condition_ok({"periode": "nuit"}, apercu_dialogue.contexte_apercu(d, {"periode": "nuit"}))
	assert not pnj.condition_ok({"periode": "nuit"}, apercu_dialogue.contexte_apercu(d, {}))
	assert not pnj.condition_ok({"periode": "nuit"}, apercu_dialogue.contexte_apercu(d, {"periode": "x"}))


# ─── Banc 🧪 (§ 10.5) ───────────────────────────────────────────────────────────────────

def test_le_banc_impose_la_periode_au_seul_personnage_de_test(monkeypatch):
	_a_l_instant(monkeypatch, t(60))                            # midi pour le monde
	test = {"test": True}
	banc_test.forcer_condition(test, "periode", {"id": "nuit"}, True, {}.get, 0)
	assert calendrier.periode_effective(test, t(60)) == "nuit"
	assert acces.clauses_remplies(test, [{"periode": "nuit"}], {}.get)
	assert calendrier.periode_journee(t(60)) == "jour"          # l'horloge commune n'a pas bougé
	assert calendrier.moment_effectif(test, t(60)) in calendrier.MOMENTS["nuit"]
	# Retirer une AUTRE période ne touche à rien ; retirer la bonne rend l'heure du monde.
	banc_test.forcer_condition(test, "periode", {"id": "jour"}, False, {}.get, 0)
	assert test["periode_forcee"] == "nuit"
	banc_test.forcer_condition(test, "periode", {"id": "nuit"}, False, {}.get, 0)
	assert "periode_forcee" not in test
	assert not acces.clauses_remplies(test, [{"periode": "nuit"}], {}.get)
	with pytest.raises(ValueError):
		banc_test.forcer_condition(test, "periode", {"id": "crepuscule"}, True, {}.get, 0)
	assert "periode" in banc_test.CONDITIONS_FORCABLES


def test_les_transitions_se_lisent_sans_toucher_l_horloge():
	# Le banc n'a pas besoin de bouger CALENDRIER_ORIGINE : les transitions se lisent sur `now`.
	assert [calendrier.periode_journee(t(m, s)) for m, s in ((99, 59), (100, 0), (19, 59), (20, 0))] \
		== ["jour", "nuit", "nuit", "jour"]
	assert character_stats.CALENDRIER_ORIGINE == ORIGINE


# ─── Lieux à ciel ouvert et payload client ──────────────────────────────────────────────

def test_lieu_exterieur():
	assert calendrier.lieu_exterieur({"categorie": "ville"})
	assert calendrier.lieu_exterieur({"categorie": "pays"})
	assert not calendrier.lieu_exterieur({"categorie": "boulangerie"})
	assert calendrier.lieu_exterieur({"categorie": "grotte", "tags": ["exterieur"]})
	assert not calendrier.lieu_exterieur({"categorie": "ville", "tags": ["interieur", "exterieur"]})
	assert not calendrier.lieu_exterieur(None)
	# Une colonie est à ciel ouvert (sa catégorie est celle du doc `implantation:*`).
	from utils import colonisation
	assert calendrier.lieu_exterieur({"categorie": colonisation.CATEGORIE})


def test_cycle_payload():
	p = calendrier.cycle_payload(t(110), {"categorie": "chemin"}, {"test": True, "periode_forcee": "jour"})
	assert p["periode"] == "nuit" and p["heure"] == "22:00" and p["forcee"] == "jour" and p["exterieur"]
	assert p["origine"] == ORIGINE and p["secondes_par_jour"] == JOUR
	assert p["serveur_s"] == t(110)        # horloge de référence du client (cycle.js)
	assert p["fraction_nuit"] == pytest.approx(1 / 3) and len(p["mois"]) == calendrier.MOIS_PAR_AN
	assert p["transition_heures"] == calendrier.CYCLE_TRANSITION_HEURES
	assert calendrier.cycle_payload(t(110))["forcee"] is None
	assert not p["sans_icone"]
	assert calendrier.cycle_payload(t(110), {"categorie": "chemin", "tags": ["enfer", "interieur"]})["sans_icone"]
	assert not calendrier.cycle_payload(t(110), {"categorie": "boulangerie"})["sans_icone"]
