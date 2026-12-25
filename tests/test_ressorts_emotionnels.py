# tests/test_ressorts_emotionnels.py
# Cinq moments (dev/gen_ressorts_emotionnels.py) : Églantine, Colombe et Marjolaine, Pasquino, Aélis, Élise.
# Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md § 20), vrais avant comme après l'import (§ 14 bis).

import glob
import itertools
import json
import os
import re
import sys
from collections import deque

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
import gen_ressorts_emotionnels as R  # noqa: E402
from tests.libelles_liens import libelles_inverses  # noqa: E402
from utils import acces, escorte, lint_dialogues, pnj  # noqa: E402

G, T = R.G, R.T
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = {d["_id"]: d for d in R.generer(BASE)}
	MONDE = {**BASE, **DOCS}
NEUFS = (R.EGLANTINE, R.CHEFFE, R.GUET, R.MARJOLAINE, R.PASQUINO)


def _contexte(actives=(), reussies=(), echouees=(), retard=(), resolues=(), passages=None, relations=None, **flags):
	return {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "quetes_echouees": set(echouees), "quetes_en_retard": set(retard),
			"enigmes_resolues": set(resolues), "passages": passages or {}, "intro_raison": None, "flags": flags, "events": {}, "relations": relations or {}}


def _visibles(pid, noeud="accueil", **contexte):
	return {c["id"] for c in pnj._choix_visibles(DOCS[pid], noeud, _contexte(**contexte))}


def _re(pid, **contexte):
	"""Ce que le LOT montre à l'accueil d'un PNJ déjà en base."""
	return {c for c in _visibles(pid, **contexte) if c.startswith(R.PREFIXE)}


def _perso(reussies=(), echouees=(), actives=(), passages=None, rang=None):
	return {"quetes_terminees": [{"id": i} for i in reussies] + [{"id": i, "echec": True} for i in echouees], "quetes_actives": list(actives),
			"enigmes": {}, "inventaire": [], "passages": passages or {}, "rangs_guilde": rang or {}}


def _presents(lid, perso, periode="jour"):
	"""Entrées dont les conditions tiennent, par le vrai prédicat du moteur."""
	return [(e["character"], e["portrait"]) for e in DOCS[lid]["pnj"]
			if acces.clauses_remplies({**perso, "periode_forcee": periode}, e.get("conditions") or [], MONDE.get)]


ESCORTE = {"id": T.Q_RECHERCHE, "objectif": {"type": "escorte", "cible": T.TEMPLE}}
CAISSE = {"id": T.Q_CAISSE, "objectif": {"type": "collect", "cible": T.CRISTAL}, "giver": T.COUR}


@pytest.fixture
def periode(monkeypatch):
	"""Jour ou nuit choisis : le hasard de l'heure ne juge pas un test."""
	from utils import calendrier
	etat = {"p": "jour"}
	monkeypatch.setattr(calendrier, "periode_ok", lambda attendu, *a, **k: attendu == etat["p"])
	return etat


# ─── Le lot ───────────────────────────────────────────────────────────────────────────────
def test_le_lot_se_rejoue_et_n_efface_rien():
	assert {d["_id"]: d for d in R.generer({**BASE, **DOCS})} == DOCS
	assert R.controler(list(DOCS.values()), BASE) == []
	for pid, doc in DOCS.items():
		if doc["type"] == "pnj" and pid in BASE and pid not in NEUFS and pid != R.COLOMBE:
			avant, apres = (R.nettoyer(R.copie(G.sans_rev(d))) for d in (BASE[pid], doc))
			avant.pop("portrait"), apres.pop("portrait")   # Aélis change de visage
			assert avant == apres, pid
		if doc["type"] == "lieu" and pid in BASE:
			avant = [e["character"] for e in BASE[pid].get("pnj") or [] if e["character"] not in (*NEUFS, R.COLOMBE, R.CONSERVES_GENERIQUE)]
			apres = [e["character"] for e in doc["pnj"]]
			assert apres[:len(avant)] == avant, f"{pid} : la présence s'ajoute en fin de liste"
			assert {k: v for k, v in doc.items() if k != "pnj"} == {k: v for k, v in G.sans_rev(BASE[pid]).items() if k != "pnj"}, pid


def test_toute_quete_nommee_est_une_offre():
	def offres(o):
		if isinstance(o, dict):
			if str(o.get("id", "")).startswith("quete:") and o.get("titre"):
				yield o["id"]
			o = o.values()
		if isinstance(o, (dict, list)) or hasattr(o, "__iter__") and not isinstance(o, str):
			for x in o:
				yield from offres(x)
	connues = {q for d in MONDE.values() if d.get("type") == "pnj" for q in offres(list((d.get("services") or {}).values()))}
	for pid in (*NEUFS, R.COLOMBE):
		assert set(re.findall(r"quete:[a-z_]+", json.dumps(DOCS[pid]))) <= connues, pid
	citees = set(re.findall(r"quete:[a-z_]+", open(T.__file__, encoding="utf-8").read())) - {"quete:la_page_du_guide_"}
	assert citees <= connues, citees - connues


def test_aucune_scene_coupee():
	assert [t for t in lint_dialogues.scenes_coupees(list(DOCS.values())) if t.get("niveau") == "erreur"] == []


def test_le_lien_est_a_l_endroit_et_mene_quelque_part():
	assert libelles_inverses([DOCS[R.LIEN_COUR]], MONDE) == []


def test_les_mysteres_restent_des_mysteres():
	textes = json.dumps([DOCS[p] for p in (*NEUFS, R.COLOMBE)] + [R.T.ENIGME], ensure_ascii=False)
	assert not re.search(r"Asmod|péché originel|christ|\bJésus|électri", textes, re.I)
	assert not re.search(r"\b(minutes?|heures? réelles?)\b", json.dumps([DOCS[p]["dialogue"] for p in NEUFS], ensure_ascii=False)), \
		"un PNJ parle en nuits et en chandelles"


# ─── Auxerre ──────────────────────────────────────────────────────────────────────────────
def test_eglantine_avant_pendant_apres():
	avant, pendant, apres = (_visibles(R.EGLANTINE, **c) for c in ({}, {"actives": [T.Q_RECHERCHE]}, {"reussies": [T.Q_RECHERCHE]}))
	assert avant == {"connait", "village", "petits", "fin"}
	assert pendant == {"fini", "noyer", "fin"}
	assert apres == {"dormir", "retour", "fin"}
	assert _visibles(R.EGLANTINE, reussies=[T.Q_RECHERCHE], retard=[T.Q_RECHERCHE]) == apres | {"bras"}


def test_eglantine_n_est_jamais_en_deux_endroits(periode):
	c, r = {T.COUR: 1}, [T.Q_RECHERCHE]
	for nuit in ("jour", "nuit"):
		periode["p"] = nuit
		for perso in (_perso(), _perso(actives=[ESCORTE]), _perso(r), _perso(r, passages=c), _perso(r, actives=[CAISSE], passages=c),
					  _perso([*r, T.Q_CAISSE], passages=c), _perso(r, [T.Q_CAISSE], passages=c)):
			ou = [p for lid in (T.AUXERRE, T.CATHEDRALE, T.COUR) for p, _ in _presents(lid, perso, nuit)
				  if p in (R.EGLANTINE, R.CHEFFE, R.GUET) and not (lid == T.COUR and not acces.clauses_remplies(
					  {**perso, "rangs_guilde": {T.AUXERRE: "C"}}, DOCS[T.COUR]["acces"]["conditions"], MONDE.get))]
			if perso["quetes_actives"] == [ESCORTE]:
				assert ou == [], "elle est dans les bois"
			elif perso["passages"] or not perso["quetes_terminees"]:
				assert len(ou) == 1, (nuit, perso, ou)


def test_la_recherche_est_celle_d_hersende_et_ne_vole_pas_aline():
	offre = escorte.offre_spec(DOCS[R.HERSENDE])
	assert offre["id"] == T.Q_RECHERCHE and offre["retard_min"] == 45 and offre["destination"] == T.TEMPLE
	assert DOCS[R.EGLANTINE]["voix_protege"] == {"quete": T.Q_RECHERCHE, "prenom": offre["proteges"][0]["prenom"]}
	assert BASE["pnj:reverend_malakor"]["services"]["escorte"]["offre"]["id"] != T.Q_RECHERCHE
	assert _re(R.HERSENDE) == set()
	assert _re(R.HERSENDE, escorte_offerte=True) == {"re_offre"}
	assert _re(R.HERSENDE, escorte_offerte=True, echouees=[T.Q_RECHERCHE]) == {"re_offre_encore"}
	assert _re(R.HERSENDE, reussies=[T.Q_RECHERCHE]) == {"re_merci"}
	assert _re(R.HERSENDE, reussies=[T.Q_RECHERCHE], retard=[T.Q_RECHERCHE]) == {"re_tard"}


@pytest.mark.parametrize("rang, ouverte", [("D", False), ("C", True), ("A", True)])
@pytest.mark.parametrize("cite", [T.AUXERRE, "lieu:lutecia"])
def test_la_cour_s_ouvre_au_rang_c(cite, rang, ouverte):
	conditions = DOCS[T.COUR]["acces"]["conditions"]
	assert acces.clauses_remplies(_perso([T.Q_RECHERCHE], rang={cite: rang}), conditions, MONDE.get) is ouverte
	assert not acces.clauses_remplies(_perso(rang={cite: rang}), conditions, MONDE.get), "sans l'avoir retrouvée, personne n'ouvre"


def _depart(**contexte):
	return pnj.noeud_depart_effectif(DOCS[R.CHEFFE], 0, _contexte(**contexte))


def test_la_caisse_reussie_ratee_et_le_froid():
	assert _depart(relations={T.COUR: 50}) == "accueil"
	assert _depart(echouees=[T.Q_CAISSE], relations={T.COUR: 90}) == "borgne"
	assert _depart(reussies=[T.Q_CAISSE], relations={T.COUR: 50}) == "demande"
	assert _depart(reussies=[T.Q_CAISSE], relations={T.COUR: 50 + 4 * R.REFUS}) == "demande_froide"
	for noeud in ("demande", "demande_froide"):
		assert {"donner", "refuser"} <= _visibles(R.CHEFFE, noeud, reussies=[T.Q_CAISSE], rachat_possible=True), "elle redemande toujours"
	assert T.COUR in pnj._lieux_cites(DOCS[R.CHEFFE]), "sans quoi la relation n'est jamais chargée"
	for nid in ("donne", "refus"):
		assert pnj.relations_a_reinitialiser(DOCS[R.CHEFFE], nid) == [pnj.recompense_relation_de(DOCS[R.CHEFFE], nid)["cle"]]


def test_l_oeil_ne_manque_qu_apres_l_echec(periode):
	assert _presents(T.COUR, _perso([T.Q_RECHERCHE])) == [(R.CHEFFE, R.P_CHEFFE)]
	assert _presents(T.COUR, _perso([T.Q_RECHERCHE], [T.Q_CAISSE])) == [(R.CHEFFE, R.P_BORGNE)]


def test_le_vol_se_tente_de_nuit_pendant_la_caisse(periode):
	for nuit, actives, attendu in (("nuit", [CAISSE], True), ("jour", [CAISSE], False), ("nuit", [], False)):
		periode["p"] = nuit
		la = {p for p, _ in _presents(T.CATHEDRALE, _perso(actives=actives), nuit)}
		assert (R.GUET in la) is attendu
		assert "pnj:gervais_d_appoigny" in la, "il tient l'antichambre de Dame Éléonore : jamais absent"


def _jouer(jets):
	"""Descend l'arbre du guet : `jets` = issue de chaque jet dans l'ordre. Rend (statistiques jetées, nœud final)."""
	noeuds, nid, tires = DOCS[R.GUET]["dialogue"]["noeuds"], "accueil", []
	for issue in jets:
		jet = next(pnj.jet_de(c) for c in noeuds[nid]["choix"] if c.get("jet"))
		tires.append(jet["stat"])
		nid = jet["succes"] if issue else jet["echec"]
	return tires, nid


def test_la_chance_epargne_deux_jets_plus_durs():
	agilite = len(T.VOL) + 1
	assert _jouer([1] * agilite) == (["Ag"] * agilite, T.VOL_CHANCE[0])
	assert _jouer([1] * (agilite + 1))[1] == "tas"
	assert _jouer([1] * agilite + [0, 1, 1]) == (["Ag"] * agilite + ["Ch", "Ag", "Ag"], "tas")
	for rate in range(agilite):
		assert _jouer([1] * rate + [0])[1] == "pris"
	for suite in ([0, 0], [0, 1, 0]):
		assert _jouer([1] * agilite + suite)[1] == "pris"
	assert min(d for *_, d in T.VOL_REVEIL) > max(T.VOL_ENTRER, *(d for *_, d in T.VOL))


def test_pris_on_sort_on_perd_et_on_attend_la_nuit_suivante():
	from utils import calendrier
	doc = DOCS[R.GUET]
	pris = doc["dialogue"]["noeuds"]["pris"]
	assert [c.get("deplacer") for c in pris["choix"]] == [T.AUXERRE]
	assert pnj.recompense_relation_de(doc, "pris")["lieu"] == T.AUXERRE and pnj.recompense_relation_de(doc, "pris")["delta"] < 0
	jour_s = calendrier.character_stats.CALENDRIER_HEURES_PAR_JOUR * 3600
	assert pris["delai_min"] >= jour_s * calendrier.character_stats.CYCLE_NUIT_FRACTION, "plus de tentative cette nuit-là"
	assert pris["delai_min"] < jour_s, "la nuit suivante, on peut revenir"
	for n in doc["dialogue"]["noeuds"].values():
		for c in n["choix"]:
			assert not c.get("jet") or c["jet"]["retenter_apres"] <= pris["delai_min"]
	assert doc["services"]["don"]["une_fois"] and doc["services"]["don"]["quantite"] == T.CRISTAUX
	assert "entrer" not in _visibles(R.GUET, don_recu=True)


# ─── Lutècia, Yggdrasil, Enfer ────────────────────────────────────────────────────────────
def test_les_proches_ne_parlent_que_de_leurs_morts():
	assert _re(R.COLOMBE) == set()
	assert _re(R.COLOMBE, reussies=[T.Q_CONVOI]) == {"re_milo"}
	generique = BASE[R.CONSERVES_GENERIQUE]
	assert R.nettoyer(R.copie(DOCS[R.COLOMBE]))["dialogue"] == generique["dialogue"] and DOCS[R.COLOMBE]["services"] == generique["services"]
	entrees = [e for e in DOCS[T.CONSERVES]["pnj"]]
	assert [e["character"] for e in entrees] == [R.COLOMBE]
	coq = lambda n: {p for p, _ in _presents(T.COQ, _perso(passages={T.COQ: n}))}  # noqa: E731
	assert R.MARJOLAINE not in coq(9) and R.MARJOLAINE in coq(10)


def test_aelis_s_arrete_et_garde_sa_suite():
	assert _re(R.AELIS) == set()
	assert _re(R.AELIS, reussies=[T.Q_GRAVURE]) == {"re_arret"}
	assert "apres" in _visibles(R.AELIS, reussies=[T.Q_GRAVURE])
	assert "re_remonter" in _visibles(R.AELIS, "neuf")
	assert {"re_vie", "re_verite", "re_babylone"} <= _visibles(R.AELIS, "re_arret")


@pytest.mark.parametrize("n, vu", [(1, set()), (2, {"re_asseoir"}), (5, {"re_asseoir"})])
def test_elise_ne_comprend_qu_a_la_seconde_visite(n, vu):
	assert _re(R.ELISE, passages={T.HAUT_ENFER: n}) == vu


# ─── Rome ─────────────────────────────────────────────────────────────────────────────────
def test_le_registre_se_lit_apres_trois_affaires():
	conditions = DOCS[T.E_REGISTRE]["conditions"]
	for n in range(len(T.AFFAIRES) + 1):
		for faites in itertools.combinations(T.AFFAIRES, n):
			assert acces.clauses_remplies(_perso(faites), conditions, MONDE.get) is (n >= T.AFFAIRES_MIN), faites
	assert not acces.clauses_remplies(_perso([*T.AFFAIRES, T.Q_PORTE]), conditions, MONDE.get)


def test_pasquino_est_partout_sauf_au_colisee_et_part_avant_saint_pierre():
	ici = lambda lid, *r: R.PASQUINO in {p for p, _ in _presents(lid, _perso(r, passages={T.AUDIENCE: 1}))}  # noqa: E731
	for lid in T.PASQUINO_LIEUX:
		assert ici(lid) and ici(lid, T.Q_COUVRIR)
		for q in (T.Q_PORTE, T.Q_DENONCER, T.Q_ROMPRE):
			assert not ici(lid, q)
		assert R.PASQUINO not in {p for p, _ in _presents(lid, _perso())}, "le pape le donne à la première audience"
	poses = {lid for lid, d in MONDE.items() if d.get("type") == "lieu" and any(e.get("character") == R.PASQUINO for e in d.get("pnj") or [])}
	assert poses == set(T.PASQUINO_LIEUX) and not [x for x in poses if "colisee" in x or "saint_pierre" in x]


OFFRE = {R.JUNIA: "re_page", R.LIVILLA: "re_page", R.PASQUINO: "rendre"}
QUETE = {R.JUNIA: T.Q_DENONCER, R.LIVILLA: T.Q_ROMPRE, R.PASQUINO: T.Q_COUVRIR}


def _propose(pid, **contexte):
	noeud = "registre" if pid == R.PASQUINO else "accueil"
	return OFFRE[pid] in _visibles(pid, noeud, apport_offert=True, **contexte)


@pytest.mark.parametrize("pid", list(OFFRE))
def test_une_voie_ferme_les_deux_autres(pid):
	lu = {"resolues": [T.E_REGISTRE]}
	if pid != R.PASQUINO:
		assert not _propose(pid)
	assert _propose(pid, **lu)
	for autre, q in QUETE.items():
		assert not _propose(pid, reussies=[q], **lu)
		if autre != pid:
			assert not _propose(pid, actives=[q], **lu), "une promesse à la fois"
	assert "registre" not in _visibles(R.PASQUINO, reussies=[T.Q_PORTE], **lu)


def test_la_page_se_redonne_tant_que_rien_n_est_joue():
	lu = {"resolues": [T.E_REGISTRE]}
	assert "re_page" not in _visibles(R.OTHON)
	assert "re_page" in _visibles(R.OTHON, **lu)
	assert "re_page" not in _visibles(R.OTHON, don_recu=True, **lu)
	for q in (*T.ISSUES_GUIDE, T.Q_PORTE):
		assert "re_page" not in _visibles(R.OTHON, reussies=[q], **lu)


def test_le_pape_savait():
	assert _re(R.GREGOIRE) == {"re_guide"}
	assert _re(R.GREGOIRE, reussies=[T.Q_PORTE]) == {"re_parti"}
	for q, scene in ((T.Q_DENONCER, "re_savait_crie"), (T.Q_COUVRIR, "re_savait_tu"), (T.Q_ROMPRE, "re_savait_rompu")):
		assert _re(R.GREGOIRE, reussies=[q]) == _re(R.GREGOIRE, reussies=[q, T.Q_PORTE]) == {scene}


@pytest.mark.parametrize("pid", NEUFS)
def test_tout_noeud_a_une_sortie(pid):
	"""Depuis chaque nœud, on rejoint `fin` ou une action du moteur."""
	noeuds = DOCS[pid]["dialogue"]["noeuds"]
	for depart in noeuds:
		vus, file = {depart}, deque([depart])
		while file:
			n = file.popleft()
			if n == "fin":
				break
			for c in noeuds[n]["choix"]:
				jet = c.get("jet") or {}
				for v in (c.get("next"), jet.get("succes"), jet.get("echec")):
					if v and v not in vus:
						vus.add(v)
						file.append(v)
		assert "fin" in vus, depart
