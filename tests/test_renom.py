"""Renom de cité (utils/renom.py) — logique pure, base en mémoire."""

import asyncio
import copy

import pytest

from models import character_stats
from utils import acces, escorte, lint_dialogues, marche, negoce, pnj, quetes, renom, secours, transport

VILLE = {"_id": "lieu:ville", "type": "lieu", "categorie": "ville", "label": "Ville"}
AUTRE = {"_id": "lieu:autre", "type": "lieu", "categorie": "ville", "label": "Autre"}
MARCHE = {"_id": "lieu:marche", "type": "lieu", "categorie": "marche", "lieu_parent": "lieu:ville"}
ETAL = {"_id": "lieu:etal", "type": "lieu", "categorie": "boucherie", "lieu_parent": "lieu:marche"}
COMPTOIR = {"_id": "lieu:comptoir", "type": "lieu", "categorie": "guilde_aventurier_comptoir",
			"sous_categorie": "guilde_aventurier", "lieu_parent": "lieu:ville"}
GUILDE = {"_id": "lieu:guilde", "type": "lieu", "categorie": "guilde_aventurier",
		  "sous_categorie": "guilde_aventurier", "lieu_parent": "lieu:ville"}
FORET = {"_id": "lieu:foret", "type": "lieu", "categorie": "foret", "lieu_parent": "country:x"}
PERSO = "character:u_1"


def rid(lieu_id):
	return marche.relation_doc_id({"_id": PERSO}, {"_id": lieu_id})


def cotes(total):
	"""Des cotes de la ville dont la somme des écarts vaut `total` (une seule cote plafonne à +50)."""
	docs, i = [], 0
	while total > 0:
		pas = min(50, total)
		docs += [rel(f"lieu:v{i}", 50 + pas), {"_id": f"lieu:v{i}", "type": "lieu", "lieu_parent": "lieu:ville"}]
		total, i = total - pas, i + 1
	return docs


def rel(lieu_id, value, **champs):
	return {"_id": rid(lieu_id), "type": "relation", "character_id": PERSO,
			"lieu_id": lieu_id, "value": value, **champs}


def _correspond(d, selector):
	return all(d.get(k) in v["$in"] if isinstance(v, dict) else d.get(k) == v for k, v in selector.items())


class Base:
	def __init__(self, *docs):
		self.docs = {d["_id"]: copy.deepcopy(d) for d in (VILLE, AUTRE, MARCHE, ETAL, COMPTOIR, GUILDE, FORET, *docs)}
		self.finds = 0

	def get(self, i):
		return copy.deepcopy(self.docs.get(i))

	def find(self, selector, fields=None):
		self.finds += 1
		return [copy.deepcopy(d) for d in self.docs.values() if _correspond(d, selector)]

	def save(self, d):
		self.docs[d["_id"]] = copy.deepcopy(d)
		return d


def perso(**champs):
	return {"_id": PERSO, "type": "character", "lieu": "lieu:comptoir", "quetes_actives": [],
			"quetes_terminees": [], **champs}


# ── Valeur et paliers ────────────────────────────────────────────────────────────

def test_somme_des_ecarts_de_toute_la_cite():
	"""Deux étages (étal → marché → ville) ; une cote sous 50 retire ; la forêt n'est d'aucune cité."""
	b = Base(rel("lieu:ville", 53), rel("lieu:etal", 60), rel("lieu:comptoir", 48),
			 rel("lieu:foret", 90), rel("lieu:autre", 51), rel("employe:x", 70))
	assert renom.renoms(perso(), b.find) == {"lieu:ville": 3 + 10 - 2, "lieu:autre": 1}


def test_les_cotes_d_un_autre_personnage_ne_comptent_pas():
	b = Base({**rel("lieu:ville", 90), "character_id": "character:autre"})
	assert renom.renoms(perso(), b.find) == {}


def test_une_implantation_est_une_cite():
	b = Base(rel("implantation:i", 55), rel("lieu:hutte", 52),
			 {"_id": "lieu:hutte", "type": "lieu", "categorie": "x", "lieu_parent": "implantation:i"})
	assert renom.renoms(perso(), b.find) == {"implantation:i": 7}


def test_un_cycle_de_parents_ne_boucle_pas():
	b = Base(rel("lieu:a", 60), {"_id": "lieu:a", "type": "lieu", "lieu_parent": "lieu:b"},
			 {"_id": "lieu:b", "type": "lieu", "lieu_parent": "lieu:a"})
	assert renom.renoms(perso(), b.find) == {}


def test_memo_un_maillon_illisible_n_est_pas_retenu(monkeypatch):
	b = Base(rel("lieu:etal", 60))
	ville = b.docs.pop("lieu:marche")
	monkeypatch.setattr(renom.config, "find_docs", b.find)
	renom.reset()
	try:
		assert renom.renoms(perso()) == {}
		b.docs["lieu:marche"] = ville
		assert renom.renoms(perso()) == {"lieu:ville": 10}
		avant = b.finds
		renom.renoms(perso())
		assert b.finds == avant + 1             # les cotes seules : les cités sont mémorisées
	finally:
		renom.reset()


def test_paliers_aux_seuils():
	assert [renom.palier_de(s) for s in renom.seuils()] == [1, 2, 3, 4]
	assert [renom.palier_de(s - 1) for s in renom.seuils()] == [0, 1, 2, 3]
	assert renom.palier_de(-40) == renom.ETRANGER


def test_vue_jauge_et_palier_suivant():
	s = renom.seuils()
	v = renom.vue(s[0])
	assert v["nom"] == "Connu" and v["jauge_pct"] == 0
	assert v["suivant"] == {"nom": "Estimé", "manque": s[1] - s[0]}
	assert renom.vue(s[-1])["suivant"] is None and renom.vue(s[-1])["jauge_pct"] == 100
	assert renom.vue(-5)["jauge_pct"] == 0 and renom.vue(0)["avantages"] == []


def test_payload_des_relations_porte_le_renom_de_la_cite(monkeypatch):
	b = Base(rel("lieu:comptoir", 70), rel("lieu:foret", 60))
	monkeypatch.setattr(marche, "find_docs", b.find)
	monkeypatch.setattr(marche, "get_doc", b.get)
	monkeypatch.setattr(renom.config, "find_docs", b.find)
	monkeypatch.setattr(renom.config, "get_doc", b.get)
	renom.reset()
	try:
		par = {r["lieu_id"]: r for r in marche.relations_lieux_payload(perso())}
	finally:
		renom.reset()
	assert par["lieu:comptoir"]["renom"]["valeur"] == 20
	assert par["lieu:foret"]["renom"] is None


# ── Tableau de guilde ────────────────────────────────────────────────────────────

def _offre(i, rang, **champs):
	return {"_id": f"quete:{i}", "source": "genere", "rang": rang, **champs}


def test_verrous_par_rang_et_minimum_ouvert(monkeypatch):
	monkeypatch.setattr(character_stats, "QUETE_BOARD_OUVERTES_MIN", 2)
	offres = [_offre(1, "F"), _offre(2, "D"), _offre(3, "C"), _offre(4, "A"),
			  _offre(5, "E", reservee=True), _offre(6, "S", source="authoree")]
	v = renom.verrous(offres, lambda o: o["rang"])
	assert v == {"quete:1": 0, "quete:2": 0, "quete:3": renom.CONNU, "quete:4": renom.PROTEGE,
				 "quete:5": renom.PALIER_RESERVE, "quete:6": 0}


def test_un_tableau_de_haut_rang_garde_des_offres_ouvertes(monkeypatch):
	monkeypatch.setattr(character_stats, "QUETE_BOARD_OUVERTES_MIN", 3)
	v = renom.verrous([_offre(i, r) for i, r in enumerate(["S", "A", "B", "C", "S"])], lambda o: o["rang"])
	assert sorted(v.values()) == [0, 0, 0, renom.FIGURE, renom.FIGURE]
	assert v["quete:2"] == v["quete:3"] == v["quete:1"] == 0      # les plus basses d'abord


@pytest.fixture
def tableau(monkeypatch):
	from routers import quetes as rq
	b = Base()
	for mod in (rq, quetes):
		for nom, fn in (("get_doc", b.get), ("save_doc", b.save), ("find_docs", b.find),
						("delete_doc", lambda d: b.docs.pop(d["_id"], None))):
			monkeypatch.setattr(mod, nom, fn, raising=False)
	monkeypatch.setattr(character_stats, "QUETE_BOARD_OUVERTES_MIN", 0)
	c = perso(lieu="lieu:guilde", rangs_guilde={"lieu:ville": "S"}, inventaire=[], groupe=[], cuivre=0)
	b.save(c)
	b.save(_offre("g", "B", type="quete", statut="offerte", giver="lieu:guilde", titre="G", expire_at=10**12,
				  objectif={"type": "kill", "cible": "espece:x", "quantite": 1},
				  recompenses={"xp": 10, "cuivre": 100}))
	monkeypatch.setattr(rq, "get_selected_character", lambda _u: c)
	return b, rq, c


def test_offre_verrouillee_visible_mais_refusee(tableau):
	from fastapi import HTTPException
	b, rq, c = tableau
	vue = rq._board_payload(c, GUILDE)
	assert [o["verrou"] for o in vue["offres"]] == ["Estimé"] and vue["renom"]["nom"] == "Étranger"
	with pytest.raises(HTTPException) as e:
		asyncio.run(rq.quetes_accepter(None, {"quete_id": "quete:g"}))
	assert e.value.status_code == 403 and "Estimé" in e.value.detail
	assert c["quetes_actives"] == [] and "quete:g" in b.docs


def test_prime_figee_a_l_acceptation_telle_qu_affichee(tableau, monkeypatch):
	b, rq, c = tableau
	monkeypatch.setattr(character_stats, "RENOM_PRIME_PCT", 5.0)
	for d in cotes(renom.seuils()[1]):
		b.save(d)
	vue = rq._board_payload(c, GUILDE)["offres"][0]
	assert vue["verrou"] is None and vue["prime_renom"] == 10
	asyncio.run(rq.quetes_accepter(None, {"quete_id": "quete:g"}))
	assert c["quetes_actives"][0]["recompenses"]["cuivre"] == 110


def test_l_abandon_coute_plus_qu_une_echeance(tableau, monkeypatch):
	b, rq, c = tableau
	c["quetes_actives"] = [{"id": "quete:z", "giver": "lieu:comptoir", "titre": "Z",
							"objectif": {"type": "kill"}, "recompenses": {}}]
	monkeypatch.setattr(character_stats, "QUETE_ABANDON_RELATION_DELTA", 3)
	asyncio.run(rq.quetes_abandonner(None, {"quete_id": "quete:z"}))
	assert b.docs[rid("lieu:comptoir")]["value"] == 47


# ── Confiance, fréquence, cargaison ──────────────────────────────────────────────

def test_le_renom_appuie_la_confiance_sans_effacer_un_bannissement(monkeypatch):
	monkeypatch.setattr(character_stats, "RENOM_CONFIANCE", 5)
	b = Base(*cotes(renom.seuils()[2]))          # Protégé : +15
	args = (perso(), ETAL, b.get, b.find)
	assert renom.confiance_avec_renom(45, 60, *args)
	assert not renom.confiance_avec_renom(44, 60, *args)
	assert not renom.confiance_avec_renom(0, 10, *args)


def test_le_renom_n_est_pas_lu_quand_il_ne_change_rien():
	b = Base()
	renom.confiance_avec_renom(60, 60, perso(), ETAL, b.get, b.find)
	renom.confiance_avec_renom(10, 60, perso(), ETAL, b.get, b.find)
	assert b.finds == 0


def test_cargaison_elargie(monkeypatch):
	monkeypatch.setattr(character_stats, "QUETE_TRANSPORT_POIDS_MAX", 10)
	monkeypatch.setattr(character_stats, "QUETE_TRANSPORT_NB_MAX", 10)
	items = [{"_id": "item:a", "poids": 1}]
	assert len(transport.choisir_cargaison(items, lambda: 0.0)) == 10
	assert len(transport.choisir_cargaison(items, lambda: 0.0, 1.4)) == 14


# ── Condition `renom_min` ────────────────────────────────────────────────────────

FILTRE = {"cite": "lieu:ville", "palier": "estime"}


def test_condition_partagee_et_fail_closed(monkeypatch):
	haut, bas = {"lieu:ville": renom.seuils()[1]}, {"lieu:ville": renom.seuils()[1] - 1}
	assert renom.condition_ok(FILTRE, haut) and not renom.condition_ok(FILTRE, bas)
	for mauvais in (None, {}, {"cite": "lieu:ville"}, {**FILTRE, "palier": "Estimé"},
					{**FILTRE, "attendu": False}, {"cite": 3, "palier": "connu"}):
		assert not renom.condition_ok(mauvais, {"lieu:ville": 999}), mauvais
		assert lint_dialogues.fautes_condition("renom_min", mauvais)
	assert lint_dialogues.fautes_condition("renom_min", FILTRE) == []
	ctx = pnj.contexte_dialogue({}, {}, lambda _l: 0, renoms=haut)
	assert pnj.condition_ok({"renom_min": FILTRE}, ctx)
	assert not pnj.condition_ok({"renom_min": FILTRE}, pnj.contexte_dialogue({}, {}, lambda _l: 0))
	monkeypatch.setattr(renom, "renoms", lambda _c: haut)
	assert acces.clauses_remplies({}, [{"renom_min": FILTRE}], lambda _i: None)


def test_le_router_ne_calcule_le_renom_que_si_l_arbre_en_teste_un():
	arbre = {"dialogue": {"noeuds": {"a": {"choix": [{"condition": {"renom_min": FILTRE}}]}}}}
	assert pnj.cite_un_renom(arbre) and not pnj.cite_un_renom({"dialogue": {"noeuds": {"a": {"choix": [{}]}}}})


def test_apercu_coche_un_palier():
	from utils import apercu_dialogue as ap
	doc = {"_id": "pnj:x", "dialogue": {"noeud_depart": "a", "noeuds": {"a": {
		"texte": "t", "choix": [{"id": "c", "label": "l", "next": "fin", "condition": {"renom_min": FILTRE}}]}}}}
	def visible(palier):
		return ap.apercu(doc, None, {"renoms": {"lieu:ville": palier}})["noeud"]["choix"][0]["visible"]
	assert visible("estime") and visible("figure") and not visible("connu") and not visible("n'importe")
	assert ap.apercu(doc, None, {})["inventaire"]["renom_min"] == ["lieu:ville"]


# ── Prix et vie en ville ─────────────────────────────────────────────────────────

def test_le_bonus_de_prix_ne_touche_pas_la_cote(monkeypatch):
	monkeypatch.setattr(character_stats, "RENOM_PRIX_COTE", 2)
	b = Base(*cotes(renom.seuils()[3]), rel("lieu:etal", 50))
	r = renom.avec_renom(b.get(rid("lieu:etal")), perso(), ETAL, b.get, b.find)
	assert r["value"] == 50 and marche.cote_de_prix(r) == 58
	assert negoce.commission(r) < negoce.commission({"value": 50})
	assert marche.prix_courant(r, "item:a", 100, 200, "achat") < marche.prix_courant({"value": 50}, "item:a", 100, 200, "achat")


def test_un_bonus_reste_en_base_ne_vaut_rien():
	b = Base(rel("lieu:etal", 50, bonus_renom=40))
	assert "bonus_renom" not in marche.get_relation(perso(), ETAL, b.get)


def test_remise_du_logement_jamais_rendue_a_la_revente(monkeypatch):
	from utils import proprietes
	monkeypatch.setattr(character_stats, "RENOM_REMISE_PCT", 3.0)
	b = Base(*cotes(renom.seuils()[3]))
	remise = renom.remise(perso(), ETAL, b.get, b.find)
	assert remise == pytest.approx(0.12)
	tdef = {"prix_cuivre": 1000, "revente_facteur": 1.0}
	prix = proprietes.prix_achat(tdef, {}, {}, remise)
	assert prix["prix"] == 880 and prix["renom_pct"] == 12
	assert proprietes.prix_revente(tdef, {"prix_paye": prix["prix"]}) <= prix["prix"]


# ── Refus de secourir ────────────────────────────────────────────────────────────

def _offert(**champs):
	return {"lieu": "lieu:comptoir", "quete": {"id": "quete:secours_x_1", "titre": "À l'aide",
			"type_secours": True, "giver": "lieu:comptoir", "objectif": {"type": "escorte"}}, **champs}


def test_partir_sans_avoir_entendu_ne_coute_rien():
	c = perso(escorte_offerte=_offert())
	assert secours.refus_au_depart(c, "lieu:ville") is None


def test_partir_apres_avoir_entendu_vaut_refus_une_seule_fois():
	c = perso(escorte_offerte=_offert())
	assert secours.entendre(c, "lieu:comptoir") and not secours.entendre(c, "lieu:comptoir")
	assert secours.refus_au_depart(c, "lieu:comptoir") is None          # toujours sur place
	q = secours.refus_au_depart(c, "lieu:ville")
	assert q["id"] == "quete:secours_x_1"
	assert secours.refus_au_depart(c, "lieu:ville") is None
	assert secours.deja_tire(c, q["id"])                                 # ne revient pas


def test_accepter_apres_avoir_entendu_n_est_pas_un_refus():
	c = perso(escorte_offerte=_offert(), proteges=[])
	secours.entendre(c, "lieu:comptoir")
	escorte.accepter_escorte(c, c["escorte_offerte"]["quete"], lambda _i: None, now=0)
	assert secours.refus_au_depart(c, "lieu:ville") is None


def test_une_escorte_ordinaire_ne_s_entend_ni_ne_se_refuse():
	o = _offert()
	o["quete"].pop("type_secours")
	c = perso(escorte_offerte=o)
	assert not secours.entendre(c, "lieu:comptoir") and secours.refuser(c) is None


def test_refuser_baisse_la_guilde_et_donc_la_cite():
	b = Base(rel("lieu:comptoir", 60))
	c = perso(escorte_offerte=_offert())
	avant = renom.renoms(c, b.find)["lieu:ville"]
	assert secours.sanctionner(c, secours.refuser(c), 2, b.get, b.save)
	assert b.docs[rid("lieu:comptoir")]["value"] == 58
	assert renom.renoms(c, b.find)["lieu:ville"] == avant - 2


def test_refus_au_dialogue_de_bout_en_bout(monkeypatch):
	from routers import pnj as rp
	b = Base()
	c = perso(escorte_offerte=_offert())
	for nom, fn in (("get_doc", b.get), ("save_doc", b.save), ("relations_lieux_payload", lambda _c: ["r"]),
					("_placeholders_escorte", lambda _o, _l: {"protege": "X"})):
		monkeypatch.setattr(rp, nom, fn)
	doc = {"services": {"escorte": {"secours": {}, "noeuds": {"secours_refuse": "secours_refusee"}}}}
	rep = {}
	assert rp._resoudre_escorte(c, doc, COMPTOIR, "refuser", rep) == ("secours_refusee", {"protege": "X"})
	assert rep["secours_refuse"]["perte"] == secours.perte_refus() and rep["relations_lieux"] == ["r"]
	assert c["escorte_offerte"]["quete"] is None
	from fastapi import HTTPException
	with pytest.raises(HTTPException):
		rp._resoudre_escorte(c, doc, COMPTOIR, "refuser", {})


def test_generateur_les_repliques_reecrites_a_la_main_sont_gardees():
	"""Rejouable : un comptoir déjà à jour ressort identique."""
	from dev import gen_secours as g
	doc = {"_id": "pnj:x", "dialogue": {"noeud_depart": "accueil", "noeuds": {
		"accueil": {"texte": "a", "choix": [{"id": "fin", "next": "fin"}]},
		"secours_propose": {"texte": "À ma façon.", "choix": [
			{"id": "secours_refuser", "label": "« Non. »", "next": "accueil"}]}}}}
	un = g.ouvrir_secours(doc, "lieu:ville")
	refus = un["dialogue"]["noeuds"]["secours_propose"]
	assert refus["texte"] == "À ma façon."
	assert refus["choix"] == [{"id": "secours_refuser", "label": "« Non. »",
							   "action": {"service": "escorte", "op": "refuser"}}]
	assert g.ouvrir_secours(un, "lieu:ville") == un
