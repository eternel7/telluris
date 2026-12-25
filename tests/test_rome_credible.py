# tests/test_rome_credible.py
# Rome plus crédible (dev/gen_rome_credible.py, docs/plan_rome_credible.md) : décision suspendue, archanges sans combat,
# seconde voie, issues exclusives, mystères gardés. Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md § 20),
# vrais avant comme après l'import (§ 14 bis).

import glob
import json
import os
import re
import sys
from collections import deque

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
import gen_rome_credible as R  # noqa: E402
from tests.libelles_liens import libelles_inverses  # noqa: E402
from utils import acces, pnj, transport  # noqa: E402

G, T, Q = R.G, R.T, R.Q
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = {d["_id"]: d for d in R.generer(BASE)}
	MONDE = {**BASE, **DOCS}


def _visibles(pid, noeud="accueil", actives=(), reussies=(), resolues=(), passages=None, **flags):
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "enigmes_resolues": set(resolues),
				"passages": passages or {}, "intro_raison": None, "flags": flags, "events": {}, "relations": {}}
	return {c["id"] for c in pnj._choix_visibles(DOCS[pid], noeud, contexte)}


def _perso(reussies=(), actives=(), passages=None):
	return {"quetes_terminees": [{"id": i, "echec": False} for i in reussies], "enigmes": {}, "inventaire": [], "passages": passages or {},
			"quetes_actives": [{"id": q, "objectif": {"type": "collect", "cible": o}} for q, o in actives]}


def test_les_enigmes_s_ouvrent_au_bon_moment():
	"""Conditions lues par le VRAI prédicat du moteur."""
	for perso, eid in ((_perso(actives=[(T.Q_RAPPORTS, T.RAPPORT)]), T.E_RAPPORTS), (_perso(actives=[(T.Q_BARGES, T.CORDE)]), T.E_CORDE),
					   (_perso(passages=dict.fromkeys(T.SALLES, 1)), T.E_LOI)):
		assert acces.clauses_remplies(perso, DOCS[eid]["conditions"], MONDE.get)
		assert not acces.clauses_remplies(_perso(), DOCS[eid]["conditions"], MONDE.get)


def test_le_lot_se_rejoue_et_n_efface_rien():
	assert {d["_id"]: d for d in R.generer({**BASE, **DOCS})} == DOCS
	assert R.controler(list(DOCS.values()), BASE) == []
	for pid, doc in DOCS.items():
		if pid not in BASE or doc["type"] != "pnj" or pid in Q.PNJ or pid in T.ARCHANGES:
			continue
		avant, apres = (R.nettoyer(json.loads(json.dumps(G.sans_rev(d)))) for d in (BASE[pid], doc))
		if pid in (G.GREGOIRE, G.AELIS_ROME):   # `dedoubler` y resserre une condition
			R.dedoubler([avant if pid == p else json.loads(json.dumps(DOCS[p])) for p in (G.GREGOIRE, G.AELIS_ROME)])
		assert avant == apres, pid


def test_les_liens_sont_a_l_endroit():
	assert libelles_inverses([d for d in DOCS.values() if d["type"] == "connection"], MONDE) == []


@pytest.mark.parametrize("salle", sorted(T.SALLES))
def test_on_rencontre_l_archange_sans_combattre(salle):
	"""Salle sans barrière ni service de combat, atteinte depuis l'arrivée sans marcher sur le gardien."""
	_l, _i, _t, _g, voisin, case, *_r, pid = T.SALLES[salle]
	assert "acces" not in DOCS[salle] and "services" not in DOCS[pid]
	v = BASE[voisin]
	cells = v.get("cells") or BASE[v["modele"]]["cells"]
	noeuds = [tuple(n["pos"]) for d in BASE.values() if d.get("type") == "connection" and d["_id"] != R.LIENS[salle]
			  for n in d["nodes"] if n["lieu"] == voisin]
	arrivee = max(noeuds, key=lambda p: p[1])   # on arrive toujours par le bas de la carte
	gardien = {tuple(c) for e in v["pnj"] for c in e.get("cases") or []}
	vus, file = {arrivee}, deque([arrivee])
	while file:
		x, y = file.popleft()
		for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
			if 0 <= b < len(cells) and 0 <= a < len(cells[b]) and cells[b][a] == 1 and (a, b) not in vus | gardien:
				vus.add((a, b))
				file.append((a, b))
	assert tuple(case) in vus


def test_la_decision_suspendue_se_voit_et_reste_ouverte():
	vu = {G.TRONE: 1}
	for pid, cid in ((G.GREGOIRE, "rc_retour_ouvert"), (G.MAROZIA, "rc_retour_ouvert"), (G.GIZURR, "rc_ouvert"), (G.AELIS_ROME, "rc_pas_fini")):
		assert cid in _visibles(pid, passages=vu)
		assert cid not in _visibles(pid)
		for q in (G.Q_SCELLER, G.Q_REFUSER):
			assert cid not in _visibles(pid, passages=vu, reussies=[q])
	assert "rc_suspendre" in _visibles(G.METATRON, "sentence")
	assert {"sceller", "refuser"} <= {c["id"] for c in DOCS[G.METATRON]["dialogue"]["noeuds"]["sentence"]["choix"]}


@pytest.mark.parametrize("pid,scelle,refuse", [
	(G.GREGOIRE, "rc_heritier_scelle", "rc_heritier_refuse"), (G.OTHON, "rc_releve_moins", "rc_releve_plus"),
	(G.PETRONILLE, "rc_mur_froid", "rc_mur_tiede"), (G.ACCA, "rc_froid", "rc_tiede"),
	("pnj:vieillard_des_limbes", "rc_plus", "rc_remis"), (T.REMIEL, "rc_scelle", "rc_refuse")])
def test_chaque_choix_laisse_sa_trace(pid, scelle, refuse):
	vu = {G.TRONE: 1}
	assert {scelle, refuse} & _visibles(pid, passages=vu, reussies=[G.Q_SCELLER]) == {scelle}
	assert {scelle, refuse} & _visibles(pid, passages=vu, reussies=[G.Q_REFUSER]) == {refuse}
	assert not {scelle, refuse} & _visibles(pid, passages=vu)


@pytest.mark.parametrize("pid,q,autre,entree,but", [
	(T.CENCIO, G.Q_JEUX, G.Q_MAROZIA, "rc_probleme", "rc_debout"), (T.STEFANIA, G.Q_MAROZIA, G.Q_JEUX, "rc_grief", "rc_avis")])
def test_la_seconde_voie_se_gagne_chez_l_opposant(pid, q, autre, entree, but):
	assert entree in _visibles(pid, reussies=[autre], apport_offert=True)
	assert entree not in _visibles(pid, reussies=[autre, q], apport_offert=False)
	noeuds = DOCS[pid]["dialogue"]["noeuds"]
	offre = {n for n, v in noeuds.items() if any((c.get("action") or {}).get("op") == "accepter" for c in v["choix"])}
	assert offre == {but}, "la quête ne se prend qu'au bout de l'arbre hostile"
	# Deux étapes, une seule bonne réponse à chacune ; les autres renvoient à l'accueil (réessayable).
	parents = [n for n, v in noeuds.items() if any(c.get("next") == but for c in v["choix"])]
	assert len(parents) == 1 and parents[0] not in ("accueil", entree)
	assert any(c.get("next") == parents[0] for c in noeuds[entree]["choix"])
	assert DOCS[pid]["services"]["apport"]["offre"]["id"] == q
	presence = next(e for e in DOCS[Q.PNJ[pid]["lieu"]]["pnj"] if e["character"] == pid)["conditions"]
	assert presence == [{"quete_reussie": {"id": autre}}]
	for reussies, attendu in (((autre,), True), ((), False)):
		assert acces.clauses_remplies(_perso(reussies=reussies), presence, MONDE.get) is attendu


def test_les_deux_voies_faites_ne_dedoublent_rien():
	deux = [G.Q_JEUX, G.Q_MAROZIA]
	assert {"porte_jeux", "porte_marozia"} & _visibles(G.GREGOIRE, reussies=deux) == {"porte_jeux"}
	assert "porte_marozia" in _visibles(G.GREGOIRE, reussies=[G.Q_MAROZIA])
	assert {"offre_jeux", "offre_marozia"} & _visibles(G.AELIS_ROME, reussies=deux, apport_offert=True) == {"offre_jeux"}


@pytest.mark.parametrize("pid", sorted(Q.COURSES))
def test_une_issue_ferme_les_autres_et_trouve_son_destinataire(pid):
	spec = Q.COURSES[pid]
	assert "rc_course" not in _visibles(pid, transport_offert=True), "avant la quête mère, personne n'en parle"
	assert "rc_course" in _visibles(pid, reussies=[spec["q"]], transport_offert=True)
	for cle in T.ISSUES[spec["q"]]:
		assert "rc_course" not in _visibles(pid, reussies=[spec["q"], T.issue(spec["q"], cle)], transport_offert=True)
	offre = DOCS[pid]["services"]["transport"]["offre"]
	assert all(c["item"] in MONDE for c in offre["cargaison"])
	presents = [MONDE[e["character"]] for e in MONDE[offre["destination"]]["pnj"]]
	assert sum("livre" in ((d.get("services") or {}).get("transport") or {}).get("noeuds", {}) for d in presents) == 1


def test_un_seul_donneur_de_course_par_lieu():
	"""`transport.donneur_present` ne retient que le PREMIER PNJ qui porte une offre écrite."""
	lieux = [d for d in MONDE.values() if d.get("type") == "lieu" and {e["character"] for e in d.get("pnj") or []} & set(Q.COURSES)]
	assert lieux
	for lieu in lieux:
		donneurs = [e["character"] for e in lieu["pnj"] if e["character"] in MONDE and transport.offre_spec(MONDE[e["character"]])]
		assert len(donneurs) == 1, (lieu["_id"], donneurs)


@pytest.mark.parametrize("q,donneur,relais,enigme", [(T.Q_RAPPORTS, T.MARCIA, G.ACCA, T.E_RAPPORTS), (T.Q_BARGES, T.CARBO, T.NONIA, T.E_CORDE)])
def test_une_quete_facultative_se_mene_au_bout(q, donneur, relais, enigme):
	assert "rc_offre" in _visibles(donneur, apport_offert=True)
	assert "rc_don" not in _visibles(relais, actives=[q], don_recu=False), "l'objet attend l'énigme"
	assert "rc_don" in _visibles(relais, actives=[q], resolues=[enigme], don_recu=False)
	assert "rc_remettre" in _visibles(donneur, actives=[q], apport_possible=True)
	item = DOCS[donneur]["services"]["apport"]["offre"]["item"]
	assert DOCS[relais]["services"]["don"]["item"] == item and DOCS[enigme]["conditions"][0]["quete_active"]["cible"] == item


def test_l_enquete_du_paradis_ouvre_les_questions_a_metatron():
	neuves = {"rc_premiere", "rc_mot", "rc_juge"}
	assert not neuves & _visibles(G.METATRON)
	assert neuves <= _visibles(G.METATRON, resolues=[T.E_LOI])
	assert {c["passages"]["lieu"] for c in DOCS[T.E_LOI]["conditions"]} == set(T.SALLES)


def test_les_mysteres_restent_des_mysteres():
	"""Vérité pour l'Auteur seul : ce que fait le sceau, qui a muré l'arche, le contenu de la douzième phrase."""
	ajouts = [t for d in DOCS.values() if d["type"] == "pnj" for n, v in d["dialogue"]["noeuds"].items() if n.startswith(R.PREFIXE) or d["_id"] not in BASE
			  for t in [v["texte"], *(c["label"] for c in v["choix"])]]
	ajouts += [d[k] for d in DOCS.values() if d["type"] == "enigme" for k in ("texte", "reussite", "echec")]
	for texte in ajouts:
		assert not re.search(r"Asmod|Hénoch|Enoch|péché|luxure|Bible|chrétien|Carthage", texte, re.I), texte
		assert not re.search(r"soupape|dernier recours|le Sénat (l')?a muré", texte, re.I), texte
