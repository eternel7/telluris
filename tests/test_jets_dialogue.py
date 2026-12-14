"""Jets de caractéristique d'un choix de dialogue (utils/pnj.py § Jets de caractéristique) :
seuil d100 sur la caract BRUTE, issue mémorisée (pas de nouveau tirage en rouvrant le dialogue),
`retenter_apres`, vue client sans difficulté ni nœuds, linter, éditeur (VOCAB), aperçu."""

from utils import apercu_dialogue, exigence_caract, lint_dialogues, pnj


def _doc(jet=None, next_=None):
	choix = {"id": "convaincre", "label": "Laissez-moi passer."}
	if jet is not None:
		choix["jet"] = jet
	if next_:
		choix["next"] = next_
	return {
		"_id": "pnj:garde_test",
		"type": "pnj",
		"nom": "Garde",
		"dialogue": {
			"noeud_depart": "accueil",
			"noeuds": {
				"accueil": {"texte": "Halte.", "choix": [choix, {"id": "partir", "label": "Adieu.", "next": "fin"}]},
				"passe": {"texte": "Bon, passez.", "choix": [{"id": "ok", "label": "Merci.", "next": "fin"}]},
				"refuse": {"texte": "Non.", "choix": [{"id": "ok", "label": "Tant pis.", "next": "fin"}]},
			},
		},
	}


JET = {"stat": "Cha", "difficulte": 20, "succes": "passe", "echec": "refuse"}


def _perso(cha=30):
	return {"prenom": "Aube", "caracteristiques_current": {"Cha": cha}}


def _choix(doc):
	return doc["dialogue"]["noeuds"]["accueil"]["choix"][0]


# ── Moteur ────────────────────────────────────────────────────────────────────────────
def test_seuil_50_plus_caract_moins_difficulte_borne():
	assert pnj.seuil_jet(JET, {"Cha": 30}) == 60
	assert pnj.seuil_jet(JET, {"Cha": 200}) == pnj.JET_SEUIL_MAX
	assert pnj.seuil_jet(dict(JET, difficulte=500), {"Cha": 10}) == pnj.JET_SEUIL_MIN
	assert pnj.seuil_jet(JET, {}) == 30, "caract absente = 0"


def test_jet_mal_forme_est_ignore():
	for faux in ({"stat": "Chance", "succes": "a", "echec": "b"},
				 {"stat": "Cha", "succes": "a"},
				 {"stat": "Cha", "succes": "a", "echec": "b", "difficulte": True},
				 {"stat": "Cha", "succes": "a", "echec": "b", "retenter_apres": -1},
				 "Cha"):
		assert pnj.jet_de({"jet": faux}) is None


def test_reussite_et_echec_menent_a_leur_noeud():
	doc, perso = _doc(JET), _perso(30)  # seuil 60
	r = pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1000, rand_fn=lambda a, b: 60)
	assert (r["reussi"], r["suivant"], r["tirage"], r["seuil"], r["deja"]) == (True, "passe", 60, 60, False)
	perso = _perso(30)
	r = pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1000, rand_fn=lambda a, b: 61)
	assert (r["reussi"], r["suivant"]) == (False, "refuse")


def test_issue_memorisee_aucun_nouveau_tirage():
	doc, perso = _doc(JET), _perso(30)
	pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1000, rand_fn=lambda a, b: 99)

	def interdit(a, b):
		raise AssertionError("aucun nouveau tirage")
	r = pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 999999, rand_fn=interdit)
	assert (r["reussi"], r["deja"], r["suivant"]) == (False, True, "refuse")


def test_retenter_apres_rouvre_un_tirage():
	doc, perso = _doc(dict(JET, retenter_apres=3600)), _perso(30)
	pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1000, rand_fn=lambda a, b: 99)
	r = pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1000 + 3599, rand_fn=lambda a, b: 1)
	assert r["deja"] and not r["reussi"]
	r = pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1000 + 3600, rand_fn=lambda a, b: 1)
	assert not r["deja"] and r["reussi"]


def test_caract_brute_jamais_buffee():
	"""Convention 3 : seul `caracteristiques_current` compte (un buff ne fait pas réussir)."""
	doc = _doc(JET)
	perso = dict(_perso(0), effets_actifs=[{"stat": "Cha", "bonus": 50}])
	r = pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1, rand_fn=lambda a, b: 31)
	assert r["seuil"] == 30 and not r["reussi"]


def test_vue_client_chance_et_issue_acquise_jamais_la_difficulte():
	doc, perso = _doc(JET), _perso(30)
	ctx = pnj.contexte_dialogue(perso, doc, lambda lid: 0)
	vue = pnj.noeud_client(doc, "accueil", ctx)["choix"][0]
	assert vue["jet"] == {"stat": "Cha", "chance": 60, "acquis": None}
	assert vue["ferme"] is False and vue["action"] is False
	assert pnj.noeud_client(doc, "accueil", ctx)["choix"][1]["jet"] is None
	pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1, rand_fn=lambda a, b: 1)
	ctx = pnj.contexte_dialogue(perso, doc, lambda lid: 0)
	assert pnj.noeud_client(doc, "accueil", ctx)["choix"][0]["jet"]["acquis"] is True


def test_un_autre_pnj_na_pas_lissue():
	doc, perso = _doc(JET), _perso(30)
	pnj.lancer_jet(perso, doc["_id"], "accueil", _choix(doc), 1, rand_fn=lambda a, b: 1)
	autre = dict(_doc(JET), _id="pnj:autre_garde")
	ctx = pnj.contexte_dialogue(perso, autre, lambda lid: 0)
	assert pnj.noeud_client(autre, "accueil", ctx)["choix"][0]["jet"]["acquis"] is None


# ── Linter ────────────────────────────────────────────────────────────────────────────
def _messages(doc, niveau="erreur"):
	return [a["message"] for a in lint_dialogues.analyser_doc(doc) if a["niveau"] == niveau]


def test_lint_jet_valide_rend_ses_issues_atteignables():
	assert _messages(_doc(JET)) == []
	assert not any("ni `next` ni `action`" in m for m in _messages(_doc(JET), "avertissement"))


def test_lint_jet_sans_jet_issues_mortes():
	erreurs = _messages(_doc())
	assert sum("inatteignable" in m for m in erreurs) == 2


def test_lint_jet_fautif():
	assert any("`stat`" in m for m in _messages(_doc(dict(JET, stat="Chance"))))
	assert any("`echec` manquant" in m for m in _messages(_doc({"stat": "Cha", "succes": "passe"})))
	assert any("sous-clé `seuil`" in m for m in _messages(_doc(dict(JET, seuil=40))))
	assert any("`jet.succes` mène à `nulle_part`" in m for m in _messages(_doc(dict(JET, succes="nulle_part"))))


def test_lint_jet_et_next_avertit():
	assert any("`next` est ignoré" in m for m in _messages(_doc(JET, next_="passe"), "avertissement"))


def test_lint_cles_miroir_du_moteur():
	"""Toute sous-clé que le moteur lit (`pnj.JET_CLES`) est acceptée par le linter."""
	complet = {"stat": "Cha", "difficulte": 0, "succes": "a", "echec": "b", "retenter_apres": 60}
	assert set(complet) == pnj.JET_CLES
	assert lint_dialogues.fautes_jet(complet) == []


def test_lint_choix_ferme_ignore_un_jet():
	assert pnj.choix_ferme({"id": "x", "jet": JET}) is False


# ── Aperçu de /admin/dialogues ─────────────────────────────────────────────────────────
def test_apercu_montre_le_jet_et_ses_issues():
	doc = _doc(JET)
	ctx = pnj.contexte_dialogue(_perso(30), doc, lambda lid: 0)
	c = apercu_dialogue.noeud_apercu(doc, "accueil", ctx)["choix"][0]
	assert c["jet"] == {"stat": "Cha", "chance": 60, "succes": "passe", "echec": "refuse"}


def test_vocabulaire_editeur_stats_du_moteur():
	import main
	assert main._vocabulaire_dialogues()["stats"] == list(exigence_caract.STATS)
