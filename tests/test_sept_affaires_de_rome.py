# tests/test_sept_affaires_de_rome.py
# Les sept affaires de Rome (dev/gen_sept_affaires_de_rome.py) : contrôles du générateur, trois états de chaque quête, issue
# unique et définitive, preuve jamais perdue, salles gardées, tablette au bout des SEPT affaires racontées, aucun péché nommé.
# Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20) — vrais avant comme après l'import du lot (§14 bis).

import copy
import glob
import importlib.util
import json
import os
import re
from collections import deque

import pytest

from db.config import suivre_modele
from tests.libelles_liens import libelles_inverses
from utils import acces, enigmes, lint_dialogues, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

_spec = importlib.util.spec_from_file_location("gen_sept_affaires_de_rome", os.path.join(RACINE, "dev", "gen_sept_affaires_de_rome.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
T, P, A = G.T, G.P, G.A

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE)
	MONDE = {**BASE, **{d["_id"]: d for d in LOT}}

AFF = sorted(A)
ISSUES = [(a, i) for a in A for i in A[a]["issues"]]
FICHES = {**{G.pid(c): f for c, f in P.PNJ.items()}, **P.RELUS}
DONNEUR = {f["quete"]["affaire"]: G.pid(c) for c, f in P.PNJ.items() if f.get("quete")}
RECEVEUR = {f["issue"]: p for p, f in FICHES.items() if f.get("issue")}
PORTEUR = {}
for _p, _f in FICHES.items():
	if _f.get("don"):
		PORTEUR.setdefault(_f["don"]["objet"], []).append(_p)


def _perso(actives=(), reussies=(), resolues=(), victoires=()):
	return {"quetes_actives": [{"id": q, "objectif": {"type": "collect", "cible": o}} for q, o in actives],
			"quetes_terminees": [{"id": q, "echec": False} for q in reussies],
			"enigmes": {e: {"resolue": True} for e in resolues}, "battle_maps_gagnees": list(victoires), "inventaire": []}


def _ok(perso, conds):
	return acces.clauses_remplies(perso, conds, MONDE.get)


def _presents(lieu, perso):
	return {e["character"] for e in MONDE[lieu]["pnj"] if _ok(perso, e.get("conditions") or [])}


def _visibles(pid, actives=(), reussies=(), resolues=(), passages=None, noeud="accueil", **flags):
	"""Choix visibles ; `apport_offert` se déduit comme au moteur (offre écrite, ni active ni réussie)."""
	offre = ((MONDE[pid]["services"] or {}).get("apport") or {}).get("offre") or {}
	flags.setdefault("don_recu", False)
	flags["apport_offert"] = bool(offre) and offre["id"] not in set(actives) | set(reussies)
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags,
				"enigmes_resolues": set(resolues), "passages": passages or {}, "intro_raison": None}
	return {c["id"] for c in pnj._choix_visibles(MONDE[pid], noeud, contexte)}


def _avec(ids, *debuts):
	return {i for i in ids if i.startswith(debuts)}


def test_sept_affaires_et_une_issue_par_destinataire():
	assert len(A) == 7 and set(DONNEUR) == set(A)
	assert set(RECEVEUR) == set(ISSUES) and len(RECEVEUR) == len(set(RECEVEUR.values()))
	for a in A:
		assert len(A[a]["issues"]) >= 3
		assert PORTEUR[A[a]["objet"]] and PORTEUR[A[a]["piece"]]


def test_generation_idempotente_et_rien_d_efface():
	assert G.delta(G.generer(MONDE), MONDE) == []
	lot = {d["_id"] for d in LOT}
	for i in lot & set(BASE):
		if MONDE[i]["type"] == "lieu" and i not in T.LIEUX and i not in T.SALLES:
			avant = [e for e in BASE[i].get("pnj") or [] if e["character"] not in FICHES or e["character"] in P.RELUS]
			assert [e for e in MONDE[i]["pnj"] if e in avant] == avant
	for i in P.RELUS:
		def prive(doc):
			d = G.sans_rev(doc)
			n = d["dialogue"]["noeuds"]
			n["accueil"]["choix"] = [c for c in n["accueil"]["choix"] if not c["id"].startswith("affaire_issue_")]
			d["dialogue"]["noeuds"] = {k: v for k, v in n.items() if not k.startswith("affaire_issue_")}
			d["services"] = {k: v for k, v in (d.get("services") or {}).items() if k != "apport"}
			return d
		assert prive(MONDE[i]) == prive(BASE[i])


def test_dialogues_propres_et_scenes_entieres():
	r = lint_dialogues.analyser(LOT)
	assert (r["erreurs"], r["avertissements"]) == (0, 0), r["trouvailles"]
	assert lint_dialogues.fautes_scenes_coupees(MONDE.values(), ids=set(FICHES)) == []


def test_les_quetes_et_enigmes_nommees_existent():
	offres = {(s.get("offre") or {}).get("id") for d in MONDE.values() if d.get("type") == "pnj"
			  for s in (d.get("services") or {}).values() if isinstance(s, dict)}
	texte = json.dumps([d for d in LOT if d["_id"] in FICHES or d["type"] == "enigme" or d["_id"] in T.SALLES], ensure_ascii=False)
	for a in A:
		assert {G.q(a), *G.issues(a)} <= offres and G.eid(a) in MONDE
		assert enigmes.valider_enigme(MONDE[G.eid(a)]) == []
	nos = {G.q(a) for a in A} | {x for a in A for x in G.issues(a)}
	for i in set(re.findall(r'"(quete:[a-z_]+)"', texte)) - nos:
		assert i in offres, i


@pytest.mark.parametrize("a", AFF)
def test_avant_l_affaire_personne_n_en_parle(a):
	assert "offre" in _visibles(DONNEUR[a])
	for p, f in FICHES.items():
		vus = _visibles(p)
		assert not _avec(vus, "don", "enigme", "combat", "issue_", "affaire_issue_", "apres", "rappel", "remettre"), p


@pytest.mark.parametrize("a", AFF)
def test_l_affaire_se_mene_au_bout(a):
	"""Énigme ouverte, objet donné, quête rendue, pièce donnée : chaque étape est atteignable, jamais avant l'heure."""
	q, objet, piece = G.q(a), A[a]["objet"], A[a]["piece"]
	pendant = _perso([(q, objet)])
	resolveur = next(G.pid(c) for c, f in P.PNJ.items() if (f.get("enigme") or {}).get("affaire") == a)
	assert FICHES[resolveur]["lieu"] == T.ENIGMES[a]["lieu"]
	assert resolveur in _presents(FICHES[resolveur]["lieu"], pendant)
	assert "enigme" in _visibles(resolveur, [q]) and "enigme" not in _visibles(resolveur, [q], resolues=[G.eid(a)])
	assert _ok(pendant, MONDE[G.eid(a)]["conditions"]) and not _ok(_perso(), MONDE[G.eid(a)]["conditions"])
	# Sautée pendant l'affaire, l'énigme reste ouverte ensuite : la pièce n'est jamais perdue.
	assert "enigme_apres" in _visibles(resolveur, reussies=[q]) and _ok(_perso(reussies=[q]), MONDE[G.eid(a)]["conditions"])
	apres_enigme = _perso([(q, objet)], resolues=[G.eid(a)])
	for p in PORTEUR[objet]:
		assert p in _presents(FICHES[p]["lieu"], apres_enigme)
		assert "don" in _visibles(p, [q], resolues=[G.eid(a)], acces_vaincu=True)
		assert "don" not in _visibles(p, [q])
	for lieu in [FICHES[DONNEUR[a]]["lieu"]]:
		assert DONNEUR[a] in _presents(lieu, pendant)
	for p in PORTEUR[piece]:
		assert "don_apres" in _visibles(p, reussies=[q], resolues=[G.eid(a)], acces_vaincu=True)
	rendue = _perso(reussies=[q], resolues=[G.eid(a)])
	assert any(p in _presents(FICHES[p]["lieu"], rendue) for p in PORTEUR[piece])


@pytest.mark.parametrize("a,i", ISSUES)
def test_une_issue_choisie_ferme_les_autres(a, i):
	q, choisie = G.q(a), G.qi(a, i)
	for (b, j), p in RECEVEUR.items():
		if b != a:
			continue
		pre = "affaire_" if p in P.RELUS else ""
		offre = pre + "issue_offre"
		assert offre not in _visibles(p, [q])                       # pas avant d'avoir rendu l'affaire
		assert offre in _visibles(p, reussies=[q])
		if j != i:
			assert offre not in _visibles(p, [choisie], [q])        # une promesse à la fois
			assert offre not in _visibles(p, reussies=[q, choisie])
			assert not _avec(_visibles(p, reussies=[q, choisie]), pre + "issue_apres")
			assert len(_avec(_visibles(p, reussies=[q, choisie]), pre + "issue_autre")) == (1 if FICHES[p].get("autre") else 0)
	# Promesse abandonnée : le choix se rouvre, la pièce aussi ; tenue : plus de pièce.
	for p in PORTEUR[A[a]["piece"]]:
		assert "don_apres" not in _visibles(p, reussies=[q, choisie], resolues=[G.eid(a)], acces_vaincu=True)


def test_donneur_et_destinataire_ne_se_croisent_jamais():
	for c, f in P.PNJ.items():
		if f.get("variante_de"):
			q = G.q(f["issue"][0])
			for perso in (_perso(), _perso(reussies=[q])):
				assert len({G.pid(c), G.pid(f["variante_de"])} & _presents(f["lieu"], perso)) == 1


@pytest.mark.parametrize("salle", sorted(T.SALLES))
def test_salles_gardees(salle):
	f = next(f for f in P.PNJ.values() if (f.get("combat") or {}).get("salle") == salle)
	a = f["don"]["affaire"]
	doc, conds = MONDE[salle], MONDE[salle]["acces"]["conditions"]
	etat = dict(reussies=[G.q(a)]) if a == "colisee" else dict(actives=[(G.q(a), A[a]["objet"])])
	assert not _ok(_perso(), conds)
	assert _ok(_perso(resolues=[G.eid(a)], **etat), conds)
	assert not _ok(_perso(resolues=[G.eid(a)], victoires=[salle], **etat), conds)
	grille = suivre_modele(copy.deepcopy(doc), MONDE.get)
	assert len(grille["cells"]) == grille["dimensions"]["y"] and any(1 in ligne for ligne in grille["cells"])
	bm = MONDE["donjon:" + salle.split(":")[1]]["battle_maps"][0]
	assert bm["lieu"] == salle and all(e in MONDE for e in bm["especes"])


def test_lieux_neufs_accessibles():
	liens = [d for d in LOT if d["type"] == "connection"]
	assert len(liens) == len(T.LIEUX) and libelles_inverses(liens, MONDE) == []
	cells = MONDE[G.ROME]["cells"]
	depart = next(n["pos"] for n in MONDE["link:antichambre_de_marozia_to_rome"]["nodes"] if n["lieu"] == G.ROME)
	vus, file = {tuple(depart)}, deque([tuple(depart)])
	while file:
		x, y = file.popleft()
		for dx in (-1, 0, 1):
			for dy in (-1, 0, 1):
				p = (x + dx, y + dy)
				if p not in vus and 0 <= p[1] < len(cells) and 0 <= p[0] < len(cells[0]) and cells[p[1]][p[0]] in (1, 3):
					vus.add(p)
					file.append(p)
	assert {tuple(v[3]) for v in T.LIEUX.values()} <= vus


def test_lucius_et_crixus_viennent_a_leur_heure():
	lucius, crixus = G.pid("lucius"), G.pid("crixus")
	assert lucius not in _presents(T.LAMPES, _perso()) and crixus not in _presents(T.GEOLES, _perso())
	assert crixus in _presents(T.GEOLES, _perso(reussies=[G.q("colisee")]))
	for i in G.issues("lampes"):
		assert lucius not in _presents(T.LAMPES, _perso(reussies=[G.q("lampes"), i], resolues=[G.eid("lampes")]))


def test_livilla_ne_rend_la_tablette_qu_au_bout_des_sept_recits():
	livilla = G.pid("livilla")
	quetes = [G.q(a) for a in A]
	assert "sept" not in _visibles(livilla, reussies=quetes[:-1]) and "sept" in _visibles(livilla, reussies=quetes)
	for k, a in enumerate(T.ORDRE):                                 # une affaire rendue mais sans issue arrête le récit
		noeud = "table_" + a
		assert _visibles(livilla, reussies=quetes, noeud=noeud) == {"muet"}
		for i in A[a]["issues"]:
			assert _visibles(livilla, reussies=quetes + [G.qi(a, i)], noeud=noeud) == {i, "muet"}
			c = next(c for c in MONDE[livilla]["dialogue"]["noeuds"][noeud]["choix"] if c["id"] == i)
			assert c["next"] == ("table_" + T.ORDRE[k + 1] if k + 1 < len(T.ORDRE) else "fond")
	assert "prendre" in _visibles(livilla, reussies=quetes, noeud="fond")
	assert "arbre" not in _visibles(livilla, noeud="tablette")
	assert "arbre" in _visibles(livilla, noeud="tablette", passages={G.NECROPOLE: 1})
	assert _avec(_visibles(livilla, noeud="salle"), "rumeur_") == {"rumeur_" + a for a in A}


def test_aucun_peche_nomme_ni_accord_force():
	"""Document de l'Auteur : les péchés ne sont jamais nommés dans les dialogues (le nom de l'auberge excepté)."""
	peches = re.compile(r"orgueil|avarice|luxure|\benvie|gourmandise|colère|paresse|asmodée|démon", re.I)
	for d in LOT:
		if d["_id"] in FICHES and d["_id"] not in P.RELUS or d["type"] in ("enigme", "item") or d["_id"] in T.LIEUX:
			assert not peches.search(json.dumps(d, ensure_ascii=False)), (d["_id"], peches.search(json.dumps(d, ensure_ascii=False)))
