# Quêtes politiques par donneur d'ordre (dev/gen_influence_quetes_politiques.py) et leur moteur :
# chasse, escorte, secours et énigme confiés par une personnalité (utils/influence.py, routers/influence.py).
# Le test joue CHAQUE offre du lot sur le dump, de l'acceptation à la récompense. Il tient avant comme après
# l'import (CLAUDE.md § 14 bis) : on affirme l'état final, l'intact se compare hors des offres du lot.

import asyncio
import copy
import glob
import importlib.util
import json
import os
import random

import pytest
from fastapi import HTTPException

from models import character_stats as cs
from tests.vue_generee import VueGeneree
from utils import acces, banc_test, carte_quete, enigmes, escorte, influence, quetes, recrutement, secours

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_influence_quetes_politiques")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

BASE, TOUS, PERSOS, MONDE = {}, [], [], {}
if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	TOUS, PERSOS = G.generer(BASE)
	DOCS = VueGeneree(BASE, G.delta(BASE, TOUS))
	MONDE = dict(BASE, **{d["_id"]: d for d in TOUS})

OFFRES = [(pid, o) for pid, liste in G.OFFRES.items() for o in liste]
IDS = [f"{pid[4:]}-{o['cle']}" for pid, o in OFFRES]
NOUVELLES = {"chasse", "escorte", "secours", "enigme"}


# ── Contenu du lot ───────────────────────────────────────────────────────────────

def test_le_generateur_ne_trouve_aucune_faute():
	assert G.verifier(BASE, TOUS, PERSOS) == []


def test_idempotent_une_fois_le_lot_importe():
	apres = dict(BASE, **{d["_id"]: d for d in TOUS})
	assert G.delta(apres, G.generer(apres)[0]) == []


def test_toute_personnalite_en_jeu_recoit_au_moins_une_affaire_nouvelle():
	en_jeu = {i for i, d in MONDE.items() if influence.est_personnalite(d)}
	assert set(G.OFFRES) <= en_jeu
	# Une cité ajoutée plus tard a son propre générateur : on ne juge que les quatre cités du lot.
	cites = {MONDE[p]["influence"]["cite"] for p in G.OFFRES}
	assert {i for i in en_jeu if MONDE[i]["influence"]["cite"] in cites} == set(G.OFFRES)


def test_chaque_cite_a_les_mecaniques_que_son_monde_permet():
	par_cite = {}
	for pid, o in OFFRES:
		par_cite.setdefault(MONDE[pid]["influence"]["cite"], set()).add(o["objectif"]["type"])
	# Secours : ni à Mu (aucune Guilde, docs/conception_influence_mu.md) ni à Auxerre (aucun lieu de péril ouvert).
	sans_secours = {G.MU, "lieu:auxerre"}
	for cite, types in par_cite.items():
		types &= NOUVELLES   # les visites à preuve de Lutècia sont un type déjà en jeu
		assert types == (NOUVELLES - {"secours"} if cite in sans_secours else NOUVELLES), cite


def test_seules_les_offres_bougent_et_les_anciennes_restent():
	for doc in PERSOS:
		avant, doc = copy.deepcopy(BASE[doc["_id"]]), copy.deepcopy(doc)   # les docs du module restent entiers
		cles = {o["cle"] for o in G.OFFRES[doc["_id"]]}
		# Une offre d'avant ne gagne que `rendus` (choix au rendu), retiré des deux côtés : le dump peut l'avoir.
		hors_lot = lambda d: [{k: v for k, v in o.items() if k != "rendus"}
							  for o in d["influence"]["offres"] if o["cle"] not in cles]
		assert hors_lot(doc) == hors_lot(avant)
		avant["influence"]["offres"] = doc["influence"]["offres"] = None
		avant["influence"]["faveurs"] = doc["influence"]["faveurs"] = None   # posées par le lot, absentes d'un vieux dump
		assert G.sans_rev(avant) == G.sans_rev(doc)


def test_les_enigmes_s_ouvrent_le_temps_de_l_affaire():
	for e in G.ENIGMES:
		actif = {"quetes_actives": [{"objectif": {"type": "enigme", "cible": e["_id"]}}]}
		autre = {"quetes_actives": [{"objectif": {"type": "enigme", "cible": "enigme:autre"}}]}
		assert acces.clauses_remplies(actif, e["conditions"], MONDE.get)
		assert not acces.clauses_remplies({}, e["conditions"], MONDE.get)
		assert not acces.clauses_remplies(autre, e["conditions"], MONDE.get)


# ── Moteur : chaque affaire jouée du début à la fin ──────────────────────────────

@pytest.fixture
def antichambre(monkeypatch):
	"""Les routes d'influence sur le monde du dump ; toutes les offres éligibles sont proposées."""
	from routers import influence as ri
	from utils import lieux

	docs = {}
	lire = lambda i: docs.get(i) or MONDE.get(i)
	par_type = {}
	for d in MONDE.values():
		par_type.setdefault(d.get("type"), []).append(d)

	def find(selector, fields=None):
		t = (selector or {}).get("type")
		source = par_type.get(t, []) if isinstance(t, str) else MONDE.values()
		return [d for d in source if all(d.get(k) == v for k, v in (selector or {}).items() if not isinstance(v, dict))]

	def connexions(lieu_id):
		return [c for c in par_type["connection"] if any(n.get("lieu") == lieu_id for n in c.get("nodes") or [])]

	for mod in (ri, quetes, escorte, secours, recrutement):
		monkeypatch.setattr(mod, "get_doc", lire, raising=False)
		monkeypatch.setattr(mod, "find_docs", find, raising=False)
	monkeypatch.setattr(ri, "connexions_du_lieu", connexions)
	monkeypatch.setattr(lieux, "connexions_du_lieu", connexions)
	monkeypatch.setattr(ri, "save_doc", lambda d: docs.__setitem__(d["_id"], d) or d)
	monkeypatch.setattr(ri, "get_selected_character", lambda _u: docs["character:u_1"])
	monkeypatch.setattr(ri, "_pnj_du_lieu", lambda _c, pid: lire(pid))
	monkeypatch.setattr(ri, "pnjs_presents_resync", lambda _c: {})
	monkeypatch.setattr(ri.fiche_util, "fiche_resync", lambda *a, **k: {})
	monkeypatch.setattr(ri.focalisation, "payload_client", lambda *a, **k: None)
	monkeypatch.setattr(ri.portraits_pnj, "portrait_effectif", lambda *a, **k: None)
	monkeypatch.setattr(cs, "INFLUENCE_OFFRES_MAX", 99)   # voulu : le tirage n'est pas l'objet du test

	def recevoir(pid, **opinions):
		b = MONDE[pid]["influence"]
		docs["character:u_1"] = {
			"_id": "character:u_1", "type": "character", "lieu": b["antichambre"],
			"passages": {b["antichambre"]: 1}, "xp": 0, "niveau": 1, "inventaire": [], "quetes_actives": [],
			"quetes_terminees": [{"id": c["quete_reussie"]} for o in b["offres"] for c in o.get("conditions") or []],
			"or": 0, "argent": 0, "cuivre": 0, "rangs_guilde": {b["cite"]: "D"}, "influence": {pid: {"opinions": opinions}}}
		return docs["character:u_1"]

	return ri, docs, lire, recevoir, find


def _accepter(ri, pid, cle):
	return asyncio.run(ri.influence_accepter({"id": "u_1"}, {"personnalite": pid, "cle": cle}))


@pytest.mark.parametrize("pid,tpl", OFFRES, ids=IDS)
def test_l_affaire_se_joue_de_l_acceptation_a_la_recompense(antichambre, pid, tpl):
	random.seed(7)   # noms et lieux de péril tirés : le même tirage à chaque passage
	ri, docs, lire, recevoir, find = antichambre
	type_ = tpl["objectif"]["type"]
	c = recevoir(pid, respect=cs.INFLUENCE_SEUIL_CONNU)
	rep = asyncio.run(ri.influence_antichambre({"id": "u_1"}, pid))
	assert tpl["cle"] in {o["cle"] for o in rep["offres"]}
	rep = _accepter(ri, pid, tpl["cle"])
	(q,) = c["quetes_actives"]
	assert q["giver"] == pid and q["influence"]["sorte"] == tpl["cle"]
	assert rep["en_cours"][0]["rendable_ici"] is (type_ in influence.RENDUES_ICI)

	if type_ in influence.RENDUES_ICI:
		if type_ == "chasse":
			assert q["objectif"]["position"] and q["objectif"]["profil"] == tpl["objectif"]["profil"]
		banc_test.avancer(c, q)
		assert quetes.objectif_atteint(c, q)
		rep = asyncio.run(ri.influence_rendre({"id": "u_1"}, {"personnalite": pid, "quete_id": q["id"]}))
		assert rep["termine"]
	else:
		rdv = q["objectif"].get("rencontre") or {}
		if type_ == "secours" or tpl["objectif"].get("rencontre"):
			assert not q.get("rencontre_at") and rdv.get("lieu")
			assert not c.get("proteges")
		if not q.get("rencontre_at"):
			for d in escorte.incarner(c, q, lire, 1):
				docs[d["_id"]] = d
		assert c["proteges"]
		arrivee = q["objectif"]["cible"]
		assert arrivee == (MONDE[pid]["influence"]["antichambre"] if type_ == "secours"
						   else tpl["objectif"]["destination"])
		bilan = escorte.traiter_deplacement(c, lire(arrivee), None, lire, lambda d: docs.__setitem__(d["_id"], d), find)
		assert bilan["depose"]["titre"] == tpl["titre"]

	assert not c["quetes_actives"] and not c.get("proteges")
	fin = c["quetes_terminees"][-1]
	assert not fin.get("echec") and fin["cite"] == MONDE[pid]["influence"]["cite"]
	assert c["cuivre"] + 100 * c["argent"] + 10000 * c["or"] == tpl["recompenses"]["cuivre"]
	for opinion, code in tpl["impacts"].items():
		avant = cs.INFLUENCE_SEUIL_CONNU if opinion == "respect" else 0
		assert influence.opinions(c, pid)[opinion] == avant + influence.montant(code), opinion
	if tpl.get("perdant"):
		assert influence.opinions(c, tpl["perdant"]["personnalite"])["interet"] < 0


def _offre_de(type_):
	return next((pid, o) for pid, o in OFFRES if o["objectif"]["type"] == type_ and o["etape_min"] == "inconnu")


@pytest.mark.parametrize("type_", influence.UNIQUES)
def test_un_etre_nomme_ne_revient_pas(type_):
	pid, tpl = _offre_de(type_)
	cles = lambda c: {o["cle"] for o in influence.offres_eligibles(MONDE[pid], c)}
	assert tpl["cle"] in cles({})
	assert tpl["cle"] not in cles({"influence": {pid: {"sortes": {tpl["cle"]: 1}}}})


def test_enigme_deja_resolue_ferme_l_offre():
	pid, tpl = _offre_de("enigme")
	c = {"enigmes": {tpl["objectif"]["cible"]: {"resolue": True}}}
	assert enigmes.est_resolue(c, tpl["objectif"]["cible"])
	assert tpl["cle"] not in {o["cle"] for o in influence.offres_eligibles(MONDE[pid], c)}


def test_une_seule_personne_a_la_fois():
	pid, tpl = _offre_de("escorte")
	c = {"quetes_actives": [{"objectif": {"type": "escorte"}}]}
	assert tpl["cle"] not in {o["cle"] for o in influence.offres_eligibles(MONDE[pid], c)}


def test_secours_sans_personne_a_ramener_n_est_pas_propose(antichambre, monkeypatch):
	ri, _, _, recevoir, _ = antichambre
	pid, tpl = _offre_de("secours")
	recevoir(pid)
	monkeypatch.setattr(secours, "candidats_ouverts", lambda *a, **k: [])
	rep = asyncio.run(ri.influence_antichambre({"id": "u_1"}, pid))
	assert tpl["cle"] not in {o["cle"] for o in rep["offres"]} and rep["offres"]


def test_bete_disparue_refuse_sans_rien_ecrire(antichambre, monkeypatch):
	ri, _, _, recevoir, _ = antichambre
	pid, tpl = _offre_de("chasse")
	c = recevoir(pid)
	asyncio.run(ri.influence_antichambre({"id": "u_1"}, pid))
	monkeypatch.setattr(influence, "construire_chasse", lambda *a, **k: None)
	with pytest.raises(HTTPException) as e:
		_accepter(ri, pid, tpl["cle"])
	assert e.value.status_code == 422 and c["quetes_actives"] == []


def test_la_chasse_d_un_pays_reste_aux_portes_de_la_cite(antichambre):
	ri, *_ = antichambre
	rayon = int(cs.QUETE_PAYS_RAYON)
	for pid, tpl in OFFRES:
		obj, cite = tpl["objectif"], MONDE[pid]["influence"]["cite"]
		if obj["type"] != "chasse" or MONDE[obj["lieu"]].get("categorie") != "pays":
			continue
		cx = ri.connexions_du_lieu(cite)
		portes = [n["pos"] for c in cx for n in c["nodes"] if n.get("lieu") == obj["lieu"] and n.get("pos")]
		q = influence.construire_chasse(MONDE[pid], tpl, MONDE.get, cx)
		pos = q["objectif"]["position"]
		# Marge d'une case : le centre de la zone est ramené sur une case où l'on marche.
		ecart = min(max(abs(pos["x"] - x), abs(pos["y"] - y)) for x, y in portes)
		assert ecart <= rayon + 1, (tpl["cle"], ecart)


@pytest.mark.parametrize("faute", [
	{"type": "chasse", "cible": "espece:loup", "lieu": "lieu:x"},                              # grade absent
	{"type": "chasse", "cible": "item:loup", "lieu": "lieu:x", "profil": "profil:veteran"},
	{"type": "enigme", "cible": "lieu:x"},
	{"type": "escorte", "destination": "lieu:x", "proteges": []},
	{"type": "escorte", "destination": "item:x", "proteges": [{"prenom": "A", "race": "elfe"}]},
])
def test_objectif_mal_ecrit_refuse(faute):
	assert influence.fautes_offre(dict(_offre_de("chasse")[1], objectif=faute))


# ── Autour de la quête ───────────────────────────────────────────────────────────

def test_l_enigme_a_sa_carte_et_sa_destination_de_banc():
	pid, tpl = _offre_de("enigme")
	q = influence.construire_quete(MONDE[pid], tpl, uid="t")
	q["influence"] = influence.bloc_influence(MONDE[pid], tpl)
	lieu = MONDE[tpl["objectif"]["cible"]]["lieux"][0]
	dests = {d["cle"]: d["lieu"] for d in banc_test.destinations({}, q, MONDE.get, lambda *a, **k: [])}
	assert dests == {"cible": lieu, "donneur": MONDE[pid]["influence"]["antichambre"]}
	vus = []
	carte_quete_visite = carte_quete.localisation_visite
	try:
		carte_quete.localisation_visite = lambda cible, *_a: vus.append(cible)
		carte_quete.localiser(q, MONDE.get, dict)
	finally:
		carte_quete.localisation_visite = carte_quete_visite
	assert vus == [lieu]


def test_seule_la_bonne_enigme_acheve_l_affaire():
	c = {"quetes_actives": [{"objectif": {"type": "enigme", "cible": "enigme:a", "quantite": 1}}]}
	quetes.maj_progress_enigme(c, "enigme:b")
	assert not c["quetes_actives"][0].get("progress")
	quetes.maj_progress_enigme(c, "enigme:a")
	assert c["quetes_actives"][0]["progress"] == 1


def test_vue_d_une_offre_nomme_la_bete_le_lieu_et_les_personnes():
	nom = {"espece:ours": "Ours", "lieu:france": "France"}.get
	v = influence.vue_offre({"cle": "a", "titre": "A", "impacts": {},
							 "objectif": G.chasse("espece:ours", "lieu:france")}, nom)
	assert (v["cible_nom"], v["lieu_nom"]) == ("Ours", "France")
	pid, tpl = _offre_de("escorte")
	assert influence.vue_offre(tpl)["qui"] == ", ".join(p["prenom"] for p in tpl["objectif"]["proteges"])


# ── Choix au rendu ───────────────────────────────────────────────────────────────

A_PREUVE = [(p["_id"], o) for p in PERSOS for o in p["influence"]["offres"] if o.get("rendus")]
ISSUES = [(pid, o, i) for pid, o in A_PREUVE for i in influence.IMPACTS_ISSUE
		  if {"autre": "autre", "vendre": "pegre"}.get(i, "preuve") in o["rendus"]]


def _cuivre(c):
	return c["cuivre"] + 100 * c["argent"] + 10000 * c["or"]


def _preuve_en_main(antichambre, pid, tpl):
	ri, docs, _lire, recevoir, _find = antichambre
	c = recevoir(pid, respect=cs.INFLUENCE_SEUIL_CONNU)
	asyncio.run(ri.influence_antichambre({"id": "u_1"}, pid))
	_accepter(ri, pid, tpl["cle"])
	(q,) = c["quetes_actives"]
	banc_test.avancer(c, q)
	return ri, c, q


def _aller(c, pid):
	c["lieu"] = MONDE[pid]["influence"]["antichambre"]


def _rendre(ri, pid, q, issue=None):
	return asyncio.run(ri.influence_rendre({"id": "u_1"}, {
		"personnalite": pid, "quete_id": q["id"], **({"issue": issue} if issue else {})}))


def test_les_sept_du_conseil_de_lutecia_ont_une_affaire_a_preuve():
	assert set(G.PREUVES) <= {pid for pid, _ in A_PREUVE}
	assert {(pid, o["cle"]) for pid, o in A_PREUVE} >= set(G.RENDUS)
	assert {MONDE[p]["influence"]["cite"] for p, _ in A_PREUVE} >= {"lieu:lutecia", "lieu:auxerre", "lieu:reykjavik", G.MU}


@pytest.mark.parametrize("pid,tpl,issue", ISSUES, ids=[f"{p[4:]}-{o['cle']}-{i}" for p, o, i in ISSUES])
def test_chaque_issue_paie_et_fache_qui_de_droit(antichambre, pid, tpl, issue):
	ri, c, q = _preuve_en_main(antichambre, pid, tpl)
	r = tpl["rendus"]
	chez = {"autre": r.get("autre"), "vendre": r.get("pegre")}.get(issue, pid)
	_aller(c, chez)
	vue = asyncio.run(ri.influence_antichambre({"id": "u_1"}, chez))
	assert issue in [i["issue"] for i in vue["en_cours"][0]["issues"]]
	avant = {p: influence.opinions(c, p) for p in {pid, *(r[k] for k in ("concerne", "autre", "pegre") if k in r)}}
	rep = _rendre(ri, chez, q, issue)
	assert not c["quetes_actives"] and rep["termine"]["xp"] == tpl["recompenses"]["xp"]
	assert _cuivre(c) == {"remettre": tpl["recompenses"]["cuivre"], "vendre": r["prix"]}.get(issue, 0)
	fin = c["quetes_terminees"][-1]
	assert fin["issue"] == rep["termine"]["issue"] == issue
	assert bool(fin.get("echec")) is (issue != "remettre")
	# Qui bouge, et de combien : lu dans la table (ou dans l'offre pour `remettre`), rien d'autre.
	attendu = {p: dict(o) for p, o in avant.items()}
	roles = dict(r, personnalite=pid)
	mouvements = [(roles[k], v) for k, v in influence.IMPACTS_ISSUE[issue]]
	if issue == "remettre":
		mouvements = [(pid, tpl["impacts"]), (tpl["perdant"]["personnalite"], tpl["perdant"]["impacts"])]
	for p, impacts in mouvements:
		for o, code in impacts.items():
			attendu.setdefault(p, {k: 0 for k in influence.OPINIONS})[o] += influence.montant(code)
	assert {p: influence.opinions(c, p) for p in attendu} == attendu
	assert bool(influence.preuves_contre(c, r["concerne"])) is (issue == "garder")
	# La preuve est unique : l'offre ne revient pas, quelle que soit l'issue.
	c["influence"][pid]["opinions"] = {"respect": cs.INFLUENCE_SEUIL_CONNU}
	assert tpl["cle"] not in [o["cle"] for o in influence.offres_eligibles(MONDE[pid], c)]


def test_le_silence_se_monnaie_une_seule_fois(antichambre):
	pid, tpl = A_PREUVE[0]
	ri, c, q = _preuve_en_main(antichambre, pid, tpl)
	_rendre(ri, pid, q, "garder")
	concerne, cle = tpl["rendus"]["concerne"], tpl["cle"]
	_aller(c, concerne)
	vue = asyncio.run(ri.influence_antichambre({"id": "u_1"}, concerne))
	assert vue["preuves"] == [{"cle": cle, "preuve": tpl["rendus"]["preuve"], "prix": tpl["rendus"]["prix"]}]
	corps = {"personnalite": concerne, "cle": cle}
	rep = asyncio.run(ri.influence_silence({"id": "u_1"}, corps))
	assert rep["preuves"] == [] and _cuivre(c) == tpl["rendus"]["prix"]
	op = influence.opinions(c, concerne)
	assert (op["crainte"], op["confiance"]) == (influence.montant("+"), influence.montant("--"))
	with pytest.raises(HTTPException) as e:
		asyncio.run(ri.influence_silence({"id": "u_1"}, corps))
	assert e.value.status_code == 404 and _cuivre(c) == tpl["rendus"]["prix"]


def test_un_choix_ne_se_fait_ni_ailleurs_ni_trop_tot(antichambre):
	pid, tpl = next((p, o) for p, o in A_PREUVE if len({*o["rendus"].values()}) == 5)
	r = tpl["rendus"]
	ri, c, q = _preuve_en_main(antichambre, pid, tpl)
	for chez, issue, code in ((pid, "vendre", 422), (r["autre"], "garder", 422), (r["autre"], None, 422),
							  (r["concerne"], "detruire", 404), (pid, "n_importe", 422)):
		_aller(c, chez)
		with pytest.raises(HTTPException) as e:
			_rendre(ri, chez, q, issue)
		assert e.value.status_code == code, (chez, issue)
	q["progress"] = 0
	_aller(c, r["pegre"])
	assert asyncio.run(ri.influence_antichambre({"id": "u_1"}, r["pegre"]))["en_cours"] == []
	with pytest.raises(HTTPException):
		_rendre(ri, r["pegre"], q, "vendre")
	assert c["quetes_actives"] == [q] and _cuivre(c) == 0


def test_une_affaire_prise_avant_le_choix_se_rend_comme_avant(antichambre):
	pid, tpl = A_PREUVE[0]
	ri, c, q = _preuve_en_main(antichambre, pid, tpl)
	del q["influence"]["rendus"]
	vue = asyncio.run(ri.influence_antichambre({"id": "u_1"}, pid))
	assert vue["en_cours"][0]["issues"] == []
	assert _rendre(ri, pid, q)["termine"]["issue"] is None
	assert _cuivre(c) == tpl["recompenses"]["cuivre"] and not c["quetes_terminees"][-1].get("echec")


def test_la_fiche_dit_qui_prendrait_la_preuve(antichambre):
	pid, tpl = next((p, o) for p, o in A_PREUVE if "pegre" in o["rendus"])
	_ri, c, q = _preuve_en_main(antichambre, pid, tpl)
	texte = quetes.quete_detail(c, q, MONDE.get)["progress_txt"]
	assert tpl["rendus"]["preuve"] in texte
	for p in (pid, tpl["rendus"]["autre"], tpl["rendus"]["pegre"]):
		assert MONDE[p]["nom"] in texte
	cles = {d["cle"] for d in banc_test.destinations(c, q, MONDE.get, lambda s: [])}
	assert {"autre", "pegre", "donneur"} <= cles


@pytest.mark.parametrize("change", [
	{"preuve": ""}, {"prix": 0}, {"prix": True}, {"concerne": "lieu:x"}, {"pegre": "pnj:hanse_de_l_eau"},
	{"autre": None}, {"surprise": 1}])
def test_rendus_mal_ecrits_refuses(change):
	bon = G.PREUVES[G.PREVOT]
	assert influence.fautes_offre(bon) == []
	assert influence.fautes_offre(dict(bon, rendus=dict(bon["rendus"], **change)))


def test_rendus_reserves_aux_offres_sensibles_qui_rapportent_une_preuve():
	bon = G.PREUVES[G.PREVOT]
	assert influence.fautes_offre(dict(bon, etape_min="inconnu"))
	assert influence.fautes_offre(dict(bon, objectif={"type": "collect", "cible": "item:Truffe", "quantite": 1}))
	assert influence.fautes_offre(dict(bon, rendus={k: bon["rendus"][k] for k in ("preuve", "concerne", "prix")}))
	soi = dict(bon, rendus=dict(bon["rendus"], concerne=G.PREVOT))
	doc = copy.deepcopy(MONDE[G.PREVOT])
	doc["influence"]["offres"] = [soi]
	assert influence.fautes_personnalite(doc)


def test_hors_remise_le_commanditaire_perd_toujours_confiance():
	"""Décision de l'Auteur (22/12) : mission non rendue = Confiance − ; trahison = Confiance −−."""
	perte = {i: dict(v).get("personnalite", {}).get("confiance") for i, v in influence.IMPACTS_ISSUE.items()}
	assert perte == {"remettre": None, "autre": "--", "vendre": "-", "garder": "-", "detruire": "-"}


# ── Faveurs débloquées par l'étape (conception § 5) ──────────────────────────────

FAVEURS = [(pid, f) for pid, liste in G.FAVEURS.items() for f in liste]
INTERLOCUTEUR = cs.INFLUENCE_SEUIL_INTERLOCUTEUR


def _demander(ri, pid, cle, **extra):
	return ri.influence_faveur({"id": "u_1"}, {"personnalite": pid, "cle": cle, **extra})


def _faveur_de(type_):
	return next((p, f) for p, f in FAVEURS if f["type"] == type_)


@pytest.fixture
def faveurs(antichambre, monkeypatch):
	"""L'antichambre, plus ce que lit une faveur : recherche du renseignement et liens du lieu."""
	from routers import renseignement as rr
	ri, docs, lire, recevoir, find = antichambre
	for nom, fn in (("get_doc", lire), ("find_docs", lambda sel, fields=None: find(sel))):
		monkeypatch.setattr(rr, nom, fn)
	monkeypatch.setattr(rr.focalisation, "_graphe_cache", {"graphe": None, "at": 0.0})   # cache de process : le monde d'un autre test
	monkeypatch.setattr(ri, "get_lieu_links", lambda _u: ["lien"])
	monkeypatch.setattr(ri.journal, "journal_payload", lambda *a, **k: {"entrees": []})
	return ri, docs, lire, recevoir


def test_chaque_personnalite_accorde_une_faveur_du_monde():
	assert set(G.FAVEURS) == set(G.OFFRES)
	for pid, liste in G.FAVEURS.items():
		assert MONDE[pid]["influence"]["faveurs"] == liste and liste
	assert {f["type"] for _, f in FAVEURS} == set(influence.FAVEURS)


def test_l_etape_qui_ouvre_les_faveurs_s_atteint_chez_chacune():
	"""Joué au moteur : en menant tour à tour ce qu'elle propose, on devient son interlocuteur (sans le plancher
	INFLUENCE_RENDEMENT_MIN, vingt et une personnalités plafonnaient avant)."""
	for pid in G.FAVEURS:
		doc = MONDE[pid]
		c = {"quetes_terminees": [{"id": x["quete_reussie"]} for o in doc["influence"]["offres"]
								  for x in o.get("conditions") or []]}
		for _ in range(40):   # tours : borne d'arrêt, large
			if influence.etape_atteinte(influence.etape_de(c, pid, doc), influence.ETAPE_FAVEUR):
				break
			for o in influence.offres_eligibles(doc, c):
				influence.appliquer_reussite(c, {"influence": influence.bloc_influence(doc, dict(o, rendus=None))}, MONDE.get)
		else:
			pytest.fail(f"{pid} : {influence.opinions(c, pid, doc)}")


def test_le_rendement_ne_descend_jamais_sous_son_plancher():
	c = {}
	assert influence.appliquer(c, "pnj:x", {"respect": "+"}, 50) == {
		"respect": round(cs.INFLUENCE_MONTANT_1 * cs.INFLUENCE_RENDEMENT_MIN, 2)}


@pytest.mark.parametrize("pid,f", FAVEURS, ids=[f"{p[4:]}-{f['cle']}" for p, f in FAVEURS])
def test_la_faveur_s_accorde_une_fois_puis_se_doit(faveurs, monkeypatch, pid, f):
	ri, docs, lire, recevoir = faveurs
	c = recevoir(pid, respect=INTERLOCUTEUR)
	c["rangs_guilde"] = {}
	c["quetes_actives"] = [{"id": "quete:k", "titre": "Bêtes", "objectif": {"type": "kill", "cible": "espece:loup", "quantite": 2}}]
	monkeypatch.setattr(ri, "piste_exacte", lambda ch, cible: {"texte": "Là-bas."})
	(vue,) = [v for v in ri._payload(c, lire(pid))["faveurs"] if v["cle"] == f["cle"]]
	assert vue["refus"] is None and bool(vue.get("quetes")) == (f["type"] == "renseignement")
	rep = _demander(ri, pid, f["cle"], quete_id="quete:k")
	assert rep["faveur"]["titre"] == f["titre"] and rep["faveur"]["texte"]
	assert influence.opinions(c, pid)["dette"] == influence.montant(influence.COUT_FAVEUR)
	assert "Vous lui devez un service." in rep["indices"]
	assert all("devez" in v["refus"] for v in rep["faveurs"]) and rep["faveurs"]
	with pytest.raises(HTTPException) as e:
		_demander(ri, pid, f["cle"], quete_id="quete:k")
	assert e.value.status_code == 409
	if f["type"] == "laissez_passer":
		assert acces.acces_autorise(c, lire(f["lieu"]), lire)[0] and rep["links"] == ["lien"]


@pytest.mark.parametrize("pid,f", FAVEURS, ids=[f"{p[4:]}-{f['cle']}" for p, f in FAVEURS])
def test_pas_de_faveur_avant_l_etape(faveurs, pid, f):
	ri, _, lire, recevoir = faveurs
	c = recevoir(pid)
	c["rangs_guilde"] = {}
	depart = influence.rapport(influence.opinions(c, pid, lire(pid)))
	c["influence"][pid]["opinions"] = {"respect": INTERLOCUTEUR - 1 - depart}
	assert influence.etape_de(c, pid, lire(pid)) == "connu"
	avant = copy.deepcopy(c)
	with pytest.raises(HTTPException) as e:
		_demander(ri, pid, f["cle"])
	assert e.value.status_code == 409 and c == avant
	assert all("Interlocuteur" in v["refus"] for v in ri._payload(c, lire(pid))["faveurs"])
	c["influence"][pid]["opinions"] = {"confiance": cs.INFLUENCE_SEUIL_RIVAL, "respect": 30}
	assert ri._payload(c, lire(pid))["faveurs"] == []


def test_ce_qu_on_vous_doit_paie_d_abord():
	c = {"influence": {"pnj:x": {"opinions": {"dette": 6}}}}
	perso = {"_id": "pnj:x", "influence": {"cite": "lieu:lutecia"}}
	influence.accorder_faveur(c, perso, {"type": "remise"}, 0, MONDE.get)
	assert influence.opinions(c, "pnj:x")["dette"] == 3


def test_chaque_affaire_menee_rembourse_sans_faire_credit():
	c = {"influence": {"pnj:x": {"opinions": {"dette": -1.5}, "sortes": {"a": 4}}}}
	q = {"influence": {"personnalite": "pnj:x", "sorte": "a", "impacts": {"respect": "+"}}}
	influence.appliquer_reussite(c, q)
	assert influence.opinions(c, "pnj:x")["dette"] == -0.5
	influence.appliquer_reussite(c, q)
	assert influence.opinions(c, "pnj:x")["dette"] == 0
	influence.appliquer_reussite(c, q)
	assert influence.opinions(c, "pnj:x")["dette"] == 0


def test_la_remise_baisse_les_prix_de_la_cite_et_d_elle_seule_puis_expire(monkeypatch):
	from utils import marche
	marche.reset_prix_cache()
	pid, _ = _faveur_de("remise")
	cite = MONDE[pid]["influence"]["cite"]
	boutique = lambda ou: next(d for _, d in sorted(MONDE.items()) if d.get("stock_vente") and d.get("lieu_parent") == ou)
	c = {"_id": "character:u_1"}
	prix = lambda l, sens: marche.prix_courant(marche.get_relation(c, l, MONDE.get), "item:x", 100, 200, sens)
	ici, ailleurs = boutique(cite), boutique("lieu:auxerre")
	neutre = prix(ici, "achat"), prix(ici, "vente")
	monkeypatch.setattr(marche.time, "time", lambda: 1000)
	influence.accorder_faveur(c, MONDE[pid], {"type": "remise"}, 1000, MONDE.get)
	assert prix(ici, "achat") < neutre[0] and prix(ici, "vente") > neutre[1]
	assert (prix(ailleurs, "achat"), prix(ailleurs, "vente")) == neutre
	rel = marche.get_relation(c, ici, MONDE.get)
	assert rel["value"] == cs.RELATION_INITIALE   # la relation ne bouge pas
	assert "encore" in influence.refus_faveur(
		{**c, "influence": {pid: {"opinions": {"respect": 20}}}}, MONDE[pid], {"type": "remise"}, 1000, MONDE.get)
	monkeypatch.setattr(marche.time, "time", lambda: 1000 + cs.INFLUENCE_FAVEUR_REMISE_H * 3600)
	assert (prix(ici, "achat"), prix(ici, "vente")) == neutre
	marche.reset_prix_cache()


def test_le_renseignement_nomme_l_endroit_exact_et_va_au_carnet(faveurs):
	ri, _, _, recevoir = faveurs
	pid, f = _faveur_de("renseignement")
	c = recevoir(pid, respect=INTERLOCUTEUR)
	c["quetes_actives"] = [
		{"id": "quete:k", "titre": "Loups", "objectif": {"type": "kill", "cible": "espece:loup", "quantite": 2}},
		{"id": "quete:n", "titre": "Rien", "objectif": {"type": "kill", "cible": "espece:nulle_part", "quantite": 1}}]
	for quete_id, code in (("quete:n", 409), ("quete:absente", 422), (None, 422)):
		with pytest.raises(HTTPException) as e:
			_demander(ri, pid, f["cle"], quete_id=quete_id)
		assert e.value.status_code == code and influence.opinions(c, pid)["dette"] == 0
	rep = _demander(ri, pid, f["cle"], quete_id="quete:k")
	assert "oup" in rep["faveur"]["texte"]
	assert any(e.get("texte") == rep["faveur"]["texte"] for e in ri.journal.entrees_de(c))
	assert "espece:loup" in c["bestiaire"] and "journal" in rep


def test_la_porte_deja_ouverte_ne_se_paie_pas(faveurs):
	ri, _, _, recevoir = faveurs
	pid, f = _faveur_de("laissez_passer")
	recevoir(pid, respect=INTERLOCUTEUR)   # rang D dans la cité : le bureau est déjà ouvert
	with pytest.raises(HTTPException) as e:
		_demander(ri, pid, f["cle"])
	assert "déjà ouverte" in e.value.detail


@pytest.mark.parametrize("faute", [
	None, {}, {"cle": "a", "titre": "A", "type": "vote"}, {"cle": "a", "type": "remise"},
	{"cle": "a", "titre": "A", "type": "laissez_passer"}, {"cle": "a", "titre": "A", "type": "remise", "lieu": "lieu:x"},
])
def test_faveur_mal_ecrite_refusee_et_jamais_montree(faute):
	assert influence.fautes_faveur(faute)
	assert influence.faveurs_de({"influence": {"faveurs": [faute]}}) == []
