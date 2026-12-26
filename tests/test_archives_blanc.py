# tests/test_archives_blanc.py — l'échange du blanc (utils/archives_blanc.py) contre son texte (docs/dialogue_du_blanc.md).
import ast
import inspect
import itertools
import random
import re

import pytest

from utils import archives, archives_blanc as b, lore

MD = (lore.RACINE / "dialogue_du_blanc.md").read_text(encoding="utf-8")
FAITS = {"lus": 0, "emporte": None, "raison": "pillage", "milo": False, "elise": False, "caisse": None, "pasquino": None,
		 "baguette": "gravee", "connus": True, "milo_dernier_mot": False, "autre": None}
LENT = 20_000


def plat(t):
	return re.sub(r"\s+", " ", re.sub(r"\*\[.*?\]\*|^\s*>|[*]", " ", t, flags=re.M)).strip()


def jouer(faits=None, choisir=lambda etape: 0, ms=LENT, phrase=True, apres=0):
	"""(étapes traversées, réponses) jusqu'à la fin."""
	f, reponses, etapes = {**FAITS, **(faits or {})}, [], []
	while True:
		etape, n = b.rejouer(f, reponses)
		assert n == len(reponses)
		etapes.append(etape)
		if etape.get("fin"):
			return etapes, reponses
		reponses.append({"libre": phrase} if etape.get("libre") else {"c": choisir(etape), "ms": ms, "apres": apres})


def dites(etapes):
	return [x["t"] for e in etapes for x in e["dit"]]


# ── Le texte ────────────────────────────────────────────────────────────────────

def test_toute_phrase_du_module_est_dans_le_document():
	source = plat(MD)
	arbre = ast.parse(inspect.getsource(b))
	docs = {ast.get_docstring(n, clean=False) for n in ast.walk(arbre)
			if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))}
	vues = 0
	for n in ast.walk(arbre):
		if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value not in docs and re.search(r"[.?!»] ?$|[A-ZÀÉ].* ", n.value):
			t = plat(n.value)
			assert t in source, t
			vues += 1
	assert vues > 150


def _toutes_les_phrases():
	"""Union des répliques et réponses atteintes en jouant beaucoup de parties différentes."""
	alea, tout = random.Random(4), set()
	for raison, milo, elise, caisse, pasquino, baguette in itertools.product(
			["pillage", "famine", "exil", "secret", None], [0, 1], [0, 1], [None, "remise", "perdue"],
			[None, "denoncer", "couvrir", "rompre"], ["gravee", "vierge"]):
		f = dict(raison=raison, milo=bool(milo), elise=bool(elise), caisse=caisse, pasquino=pasquino, baguette=baguette,
				 milo_dernier_mot=bool(milo), lus=alea.choice([0, 3, 12]),
				 emporte=alea.choice([None, None, "eleonore", "milo", "elise", "depart", "eglantine"]),
				 autre=alea.choice([None, {"prenom": "{prenom_autre}", "lieu": "{lieu_autre}"}]))
		for _ in range(3):
			vite = alea.random() < .5
			etapes, _ = jouer(f, lambda e: alea.randrange(len(e["choix"])), 5 if vite else LENT, alea.random() < .7, alea.choice([0, 99_000]))
			tout |= set(dites(etapes)) | {c for e in etapes for c in e["choix"]}
	return tout


def test_toute_replique_du_document_est_jouable():
	phrases = {plat(p) for p in _toutes_les_phrases()} | {plat(x) for x in b.PREMIER_PAS.values()}
	for etat in ({"at": 0, "reponses": [1]},):
		for s in (100, 5000, 200_000):
			phrases |= {plat(x["t"]) for x in b.retour(etat, {"absence_dite": True}, s)}
	corps = MD.split("## 1. L'arrêt")[1].split("## Comment il décide")[0]
	attendues = []
	for bloc in re.split(r"\n\s*(?:>\s*)?\n", corps):
		lignes = [l for l in bloc.split("\n") if re.match(r"^\s*(>|\|)", l) or ">" in l]
		for l in lignes:
			for morceau in re.split(r"\*\[[^\]]*\]\*", l.split(">", 1)[1] if ">" in l else ""):
				morceau = plat(morceau.strip(" |"))
				if len(morceau) > 3:
					attendues.append(morceau)
	manquent = [m for m in attendues if not any(m in p for p in phrases) and not any(p and p in m and len(p) > 40 for p in phrases)]
	assert manquent == [] and len(attendues) > 120


# ── La scène ────────────────────────────────────────────────────────────────────

def test_l_echange_tient_sans_une_seule_lecture():
	etapes, _ = jouer(dict(raison=None, connus=False))
	assert any("sans en ouvrir un" in t for t in dites(etapes))
	assert all(e["dit"] and e["dit"][-1]["t"] for e in etapes)


def test_une_seule_question_n_a_qu_une_reponse():
	for f in ({}, {"milo": True, "autre": {"prenom": "Zoé", "lieu": "Auxerre"}}):
		etapes, _ = jouer(f)
		assert [e["choix"] for e in etapes if len(e["choix"]) == 1] == [["« Celles-ci aussi. »"]]


def test_il_ne_dit_jamais_jeu_avant_le_joueur():
	etapes, _ = jouer(choisir=lambda e: 2 if len(e["choix"]) == 5 and "jeu" in e["choix"][0] else 0)
	assert not any(re.search(r"\bjeu\b|\bjoueu", t, re.I) for t in dites(etapes))


def test_la_contradiction_se_releve():
	def choisir(e, nie=True):
		if "« C'est moi. J'ai choisi. »" in e["choix"]:
			return 2
		return 1 if nie and "« Ce n'est pas moi qui les écris. »" in e["choix"] else 0
	assert "Tout à l'heure, tu disais que c'était toi." in dites(jouer(choisir=choisir)[0])
	assert "Tout à l'heure, tu disais que c'était toi." not in dites(jouer(choisir=lambda e: choisir(e, False))[0])


@pytest.mark.parametrize("n,fin", [(0, "transmettre"), (1, "garder"), (2, "chercher"), (3, "revenir")])
def test_les_quatre_decisions_s_atteignent(n, fin):
	lettre = "TGCS"[n]

	def choisir(e):
		if "« Raconte-le. Il faut qu'on sache. »" in e["choix"]:
			return n
		return PREFERE.get(lettre, {}).get(tuple(e["choix"]), 0)
	PREFERE = {"T": {}, "G": {}, "C": {}, "S": {}}
	for e in jouer()[0] + jouer(dict(autre={"prenom": "Zoé", "lieu": "Rome"}))[0]:
		for l in "TGCS":
			for i, c in enumerate(e["choix"]):
				if _poids(e["choix"], i) == l:
					PREFERE[l].setdefault(tuple(e["choix"]), i)
	etapes, _ = jouer(dict(baguette="gravee" if lettre != "G" else "vierge"), choisir)
	assert etapes[-1]["fin"] == fin


def _poids(choix, i):
	"""Poids d'une réponse, relu dans le document (« → … `X` »)."""
	m = re.search(re.escape("→ " + choix[i]) + r"\s*`([STGC])", MD)
	return m.group(1) if m else ("G" if choix[i] == b.RIEN else None)


def test_egalite_la_plaidee_puis_la_baguette():
	egaux = dict.fromkeys("STGC", 2)
	assert b.decider(egaux, "C", "gravee")[0] == "C"
	assert b.decider(egaux, None, "gravee")[0] == "T" and b.decider(egaux, None, "vierge")[0] == "G"
	assert b.decider({"S": 5, "T": 1, "G": 0, "C": 0}, None, "vierge") == ("S", None)
	assert b.decider({"S": 5, "T": 4, "G": 0, "C": 0}, None, "vierge") == ("S", "T")


def test_la_phrase_vide_ne_passe_pas_pour_ecrite():
	assert "Je ne comprends pas tout." in dites(jouer()[0])
	vide = dites(jouer(phrase=False)[0])
	assert "Je ne comprends pas tout." not in vide and b._SECONDES["G"] not in vide


# ── La vitesse ──────────────────────────────────────────────────────────────────

def test_qui_lit_ou_debranche_n_entend_jamais_de_reproche():
	for ms in (LENT, None):
		t = dites(jouer(dict(milo=True), ms=ms)[0])
		assert not any(x.startswith(("Tu n'as pas lu", "Tu me réponds n'importe quoi", "Je m'assois")) for x in t)


def test_trois_alertes_puis_plus_rien():
	t = dites(jouer(dict(milo=True), choisir=lambda e: 1 if "« Non. Redis-le. »" in e["choix"] else 0, ms=1)[0])
	for x in ("Tu n'as pas lu.", "Tu me réponds n'importe quoi. Tu veux juste passer à la suite. La suite, c'est moi.",
			  "Je m'assois. Quand tu voudras."):
		assert t.count(x) == 1, x


def test_qui_repond_juste_garde_sa_reponse_et_n_est_plus_mesure():
	juste = b.RAPPELS["milo"][0]
	etapes, reponses = jouer(dict(milo=True), choisir=lambda e: e["choix"].index(juste) if juste in e["choix"] else 0, ms=1)
	t = dites(etapes)
	assert t.count("Tu n'as pas lu.") == 1 and "Pardon. C'est moi qui parle lentement." in t
	assert "Alors on est deux. C'est plus que je ne pensais." in t, "sa première réponse vaut"
	assert not any(x.startswith("Tu me réponds") for x in t)


def test_la_premiere_alerte_attend_une_replique_verifiable():
	etapes, _ = jouer(dict(caisse="remise", raison=None), ms=1)
	i = next(i for i, e in enumerate(etapes) if e["dit"][0]["t"] == "Tu n'as pas lu.")
	assert etapes[i - 1]["choix"][0] == "« Une page plus haut, on n'a pas froid. »"


# ── Rejeu, reprise ──────────────────────────────────────────────────────────────

def test_une_reponse_illisible_arrete_le_rejeu_sans_casser():
	bon = [{"c": 0, "ms": None}]
	for mauvais in ({"c": 9}, {"c": True}, {}, None, {"libre": True}):
		etape, n = b.rejouer(FAITS, bon + [mauvais] + bon)
		assert n == 1 and etape == b.rejouer(FAITS, bon)[0]
	blanc = {"faits": FAITS, "reponses": []}
	assert not b.repondre(blanc, {"c": 7}, 1) and b.repondre(blanc, {"c": 1, "ms": "x"}, 5)
	assert blanc["reponses"] == [{"c": 1, "ms": None, "apres": None}] and blanc["at"] == 5


def test_le_retour_ne_se_dit_qu_apres_une_vraie_absence():
	etape = b.rejouer(FAITS, [{"c": 0}])[0]
	blanc = {"at": 1000, "reponses": [{"c": 0}]}
	assert b.retour({}, etape, 9999) == [] and b.retour(blanc, etape, 1010) == []
	assert len(b.retour(blanc, etape, 1000 + 7200)) == 1
	apres = next(e for e in jouer()[0] if e.get("absence_dite"))
	assert len(b.retour(blanc, apres, 1000 + 7200)) == 2


def test_la_vue_ne_montre_ni_poids_ni_decision():
	for e in jouer()[0]:
		v = b.vue(e, 3)
		assert set(v) == {"n", "dit", "choix", "libre", "phrase_max", "fin"} and isinstance(v["fin"], bool)


def test_le_livre_tenu_est_celui_du_joueur_sinon_le_premier_vecu():
	assert b._livre_tenu({**FAITS, "emporte": "depart", "milo": True}) == "depart"
	assert b._livre_tenu({**FAITS, "pasquino": "rompre", "caisse": "remise"}) == "eglantine"
	assert b._livre_tenu(FAITS) == "depart"
	assert set(archives.EMPORTABLES.values()) >= {"milo", "elise", "eglantine", "pasquino", "eleonore", "depart"}
