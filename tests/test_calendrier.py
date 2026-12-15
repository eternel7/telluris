"""Calendrier de Telluris et événements des cités (utils/calendrier.py)."""

import pytest

from models import character_stats
from utils import calendrier as cal


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	# Origine à 0 et jour de 2 h : un instant se lit en jours sans arithmétique cachée.
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)
	monkeypatch.setattr(character_stats, "EVENT_HORIZON_JOURS", 10)


JOUR = 2 * 3600


def instant(annee: int, mois: int, jour: int, heure_reelle: float = 0.5) -> float:
	"""Instant réel au milieu d'un jour de Telluris donné."""
	j = (annee - 1) * cal.JOURS_PAR_AN + (mois - 1) * cal.JOURS_PAR_MOIS + (jour - 1)
	return j * JOUR + heure_reelle * 3600


def ev(**champs):
	base = {"_id": "event:test", "nom": "Test", "categorie": "foire", "cite": "lieu:lutecia",
			"debut": {"mois": 6, "jour": 11}, "duree_jours": 14, "recurrence": {"annees": 1}}
	base.update(champs)
	return base


# ─── Horloge ────────────────────────────────────────────────────────────────────────────

def test_une_annee_de_telluris_dure_un_mois_reel():
	assert cal.JOURS_PAR_AN * character_stats.CALENDRIER_HEURES_PAR_JOUR / 24 == 30


def test_date_au_debut_et_aux_bornes():
	assert cal.date_telluris(0)[ "annee"] == 1
	d = cal.date_telluris(instant(1, 1, 1))
	assert (d["annee"], d["mois"], d["jour"]) == (1, 1, 1)
	d = cal.date_telluris(instant(1, 12, 30))
	assert (d["annee"], d["mois"], d["jour"]) == (1, 12, 30)
	d = cal.date_telluris(instant(2, 1, 1))
	assert (d["annee"], d["mois"], d["jour"]) == (2, 1, 1)
	# Fin de jour : une seconde avant le jour suivant.
	d = cal.date_telluris(JOUR - 1)
	assert (d["mois"], d["jour"]) == (1, 1)
	assert cal.date_telluris(JOUR)["jour"] == 2


def test_jour_suivant_epoch_est_le_debut_du_jour_suivant():
	t = instant(1, 3, 4)
	d = cal.date_telluris(t)
	assert cal.date_telluris(d["jour_suivant_epoch"])["jour"] == 5
	assert cal.date_telluris(d["jour_suivant_epoch"] - 1)["jour"] == 4


def test_avant_l_origine_la_date_reste_lisible():
	d = cal.date_telluris(-1)
	assert (d["annee"], d["mois"], d["jour"]) == (0, 12, 30)


def test_libelles():
	assert cal.libelle_date({"mois": 6, "jour": 1}) == "1er juin"
	assert cal.libelle_date({"mois": 12, "jour": 24}) == "24 décembre"
	assert cal.libelle_ecart(0) == "aujourd'hui"
	assert cal.libelle_ecart(1) == "demain"
	assert cal.libelle_ecart(3) == "dans trois jours"


# ─── En cours, prochaine édition ────────────────────────────────────────────────────────

def test_en_cours_pendant_la_duree_seulement():
	e = ev()
	assert not cal.en_cours(e, instant(3, 6, 10))
	assert cal.en_cours(e, instant(3, 6, 11))
	assert cal.en_cours(e, instant(3, 6, 24))
	assert not cal.en_cours(e, instant(3, 6, 25))


def test_jours_avant():
	e = ev()
	assert cal.jours_avant(e, instant(3, 6, 1)) == 10
	assert cal.jours_avant(e, instant(3, 6, 15)) == 0
	# Juste après : l'édition suivante, un an plus tard.
	assert cal.jours_avant(e, instant(3, 6, 25)) == cal.JOURS_PAR_AN - 14


def test_edition_a_cheval_sur_deux_annees():
	# Makahiki : du 25 octobre au 25 février.
	e = ev(debut={"mois": 10, "jour": 25}, duree_jours=121)
	assert cal.en_cours(e, instant(4, 12, 30))
	assert cal.en_cours(e, instant(5, 1, 1))
	ed = cal.edition_en_cours(e, instant(5, 2, 20))
	assert ed and ed["annee"] == 4
	assert not cal.en_cours(e, instant(5, 2, 26))


def test_recurrence_tous_les_sept_ans():
	aix = ev(debut={"mois": 7, "jour": 10}, duree_jours=15, recurrence={"annees": 7, "decalage": 2})
	ouvertes = [a for a in range(1, 30) if cal.en_cours(aix, instant(a, 7, 12))]
	assert ouvertes == [3, 10, 17, 24]
	assert cal.prochaine_edition(aix, instant(4, 1, 1))["annee"] == 10


def test_recurrence_en_cycle_cinq_puis_six():
	atlantis = ev(debut={"mois": 6, "jour": 21}, duree_jours=3, recurrence={"cycle": [5, 6]})
	ouvertes = [a for a in range(1, 40) if cal.en_cours(atlantis, instant(a, 6, 22))]
	assert ouvertes == [1, 6, 12, 17, 23, 28, 34, 39]
	ecarts = {b - a for a, b in zip(ouvertes, ouvertes[1:])}
	assert ecarts == {5, 6}


def test_feu_nouveau_tous_les_cinquante_deux_ans():
	feu = ev(debut={"mois": 11, "jour": 15}, duree_jours=1, recurrence={"annees": 52})
	assert cal.prochaine_edition(feu, instant(2, 1, 1))["annee"] == 53


def test_evenement_ponctuel():
	e = ev(recurrence=None, debut={"mois": 3, "jour": 1, "annee": 7}, duree_jours=2)
	del e["recurrence"]
	assert cal.en_cours(e, instant(7, 3, 2))
	assert not cal.en_cours(e, instant(8, 3, 2))
	assert cal.jours_avant(e, instant(8, 1, 1)) is None


def test_recurrence_illisible_n_est_jamais_en_cours():
	for rec in ({"annees": 0}, {"cycle": []}, {"cycle": [0]}, "chaque année"):
		assert not cal.en_cours(ev(recurrence=rec), instant(3, 6, 12))


# ─── Lieux, horizon, énigme de l'édition ────────────────────────────────────────────────

def test_concerne_la_cite_et_ses_sous_lieux():
	e = ev(lieux=["lieu:lendit_plaine"])
	assert cal.concerne(e, "lieu:lutecia")
	assert cal.concerne(e, "lieu:lendit_plaine")
	assert cal.concerne(e, "lieu:une_boutique", ["lieu:lutecia", "lieu:france"])
	assert not cal.concerne(e, "lieu:auxerre", ["lieu:france"])


def test_ancetres_remonte_les_parents():
	docs = {"lieu:b": {"lieu_parent": "lieu:lutecia"}, "lieu:lutecia": {"lieu_parent": "lieu:france"},
			"lieu:france": {}}
	assert cal.ancetres({"lieu_parent": "lieu:b"}, docs.get) == ["lieu:b", "lieu:lutecia", "lieu:france"]


def test_prochains_events_dans_l_horizon():
	a, b, c = ev(_id="event:a"), ev(_id="event:b", debut={"mois": 6, "jour": 15}), \
		ev(_id="event:c", debut={"mois": 9, "jour": 1}, cite="lieu:auxerre")
	t = instant(3, 6, 8)
	assert [x["event"]["_id"] for x in cal.prochains_events([a, b, c], t)] == ["event:a", "event:b"]
	assert cal.prochains_events([a], instant(3, 6, 12))[0]["en_cours"]
	assert cal.prochains_events([a, b, c], t, cites={"lieu:auxerre"}) == []


def test_l_enigme_change_a_chaque_edition_et_reste_la_meme_pour_tous():
	e = ev(enigmes=["enigme:a", "enigme:b", "enigme:c"])
	tirees = [cal.enigme_de_l_edition(e, instant(a, 6, 12)) for a in range(1, 7)]
	assert tirees == ["enigme:a", "enigme:b", "enigme:c", "enigme:a", "enigme:b", "enigme:c"]
	assert cal.enigme_de_l_edition(e, instant(1, 6, 12, 0.1)) == cal.enigme_de_l_edition(e, instant(1, 6, 13))
	assert cal.enigme_de_l_edition(e, instant(1, 7, 1)) is None


def test_cle_d_edition():
	assert cal.cle_edition(ev(), instant(5, 6, 12)) == "event:test@5"
	assert cal.cle_edition(ev(), instant(5, 7, 12)) is None


def test_grandes_fetes():
	assert cal.est_grande_fete(ev(categorie="foire"))
	assert not cal.est_grande_fete(ev(categorie="commemoration"))


def test_fautes_event():
	assert cal.fautes_event(ev()) == []
	assert cal.fautes_event({"_id": "fete:x"})
	assert any("debut" in f for f in cal.fautes_event(ev(debut={"mois": 13, "jour": 1})))
	assert any("categorie" in f for f in cal.fautes_event(ev(categorie="banquet")))
	assert any("images" in f for f in cal.fautes_event(ev(images={"lutecia": ["x.png"]})))


# ─── Service `evenements` et affiches des auberges ──────────────────────────────────────

def test_texte_des_pnj_sans_heure_reelle_et_rumeur_stable():
	e = ev(rumeurs=["Les drapiers sont là.", "On dit qu'un ours danse."])
	t = instant(3, 6, 8)
	p = cal.prochains_events([e], t)
	texte = cal.texte_evenements(p, t)
	assert texte.startswith("Test, dans trois jours. ")
	assert texte == cal.texte_evenements(p, t + 3000), "un rafraîchissement ne change pas la rumeur"
	assert " h" not in texte and ":" not in texte
	en_cours = cal.texte_evenements(cal.prochains_events([e], instant(3, 6, 12)), instant(3, 6, 12))
	assert en_cours.startswith("Test, en ce moment.")
	assert cal.texte_evenements([], t) == ""


def test_affiches_des_fetes_du_meme_pays():
	docs = {"lieu:lutecia": {"_id": "lieu:lutecia", "label": "Lutècia", "lieu_parent": "lieu:france"},
			"lieu:france": {"_id": "lieu:france", "categorie": "pays"},
			"lieu:taverne": {"_id": "lieu:taverne", "lieu_parent": "lieu:auxerre"},
			"lieu:auxerre": {"_id": "lieu:auxerre", "lieu_parent": "lieu:france"},
			"lieu:rome": {"_id": "lieu:rome", "lieu_parent": "lieu:italie"},
			"lieu:italie": {"_id": "lieu:italie", "categorie": "pays"}}
	lendit = ev(_id="event:lendit", nom="Foire du Lendit")
	romaine = ev(_id="event:rome", nom="Jeux", cite="lieu:rome")
	t = instant(3, 6, 4)
	out = cal.affiches([lendit, romaine], t, docs["lieu:taverne"], docs.get)
	assert out == [{"texte": "🎉 Foire du Lendit — Lutècia, dans sept jours."}]
	assert cal.affiches([lendit], t, {"_id": "lieu:nulle_part"}, docs.get) == []
	assert cal.nom_de_cite({"label": "La capitale Lutècia"}) == "Lutècia"
	assert cal.nom_de_cite({"label": "Auxerre"}) == "Auxerre"
