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
		assert types == (NOUVELLES - {"secours"} if cite in sans_secours else NOUVELLES), cite


def test_seules_les_offres_bougent_et_les_anciennes_restent():
	for doc in PERSOS:
		avant, doc = copy.deepcopy(BASE[doc["_id"]]), copy.deepcopy(doc)   # les docs du module restent entiers
		cles = {o["cle"] for o in G.OFFRES[doc["_id"]]}
		hors_lot = lambda d: [o for o in d["influence"]["offres"] if o["cle"] not in cles]
		assert hors_lot(doc) == hors_lot(avant)
		avant["influence"]["offres"] = doc["influence"]["offres"] = None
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
