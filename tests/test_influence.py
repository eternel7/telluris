# tests/test_influence.py
# Influence politique (utils/influence.py, routers/influence.py) : étapes et rivalité dérivées des opinions,
# indices, montants, rendement décroissant, Intérêt au seul premier succès, borne ; réussite (donneur +
# perdant) par le chokepoint `quetes.appliquer_recompenses` ; renoncement = Confiance − sans maison ;
# offres tirées par passage ; antichambre (accepter, rendre) sur une base en mémoire ; hook de dialogue.

import asyncio
import copy

import pytest
from fastapi import HTTPException

from models import character_stats as cs
from utils import acces, indicateurs, influence, lint_dialogues, pnj, quetes, transport

PID = "pnj:prevot_test"
RIVALE = "pnj:hanse_test"
ANTICHAMBRE = "lieu:antichambre_test"
INTERM = "pnj:huissier_test"


def _offre(cle, type_="kill", etape_min=None, impacts=None, perdant=None, **obj):
	objectif = {"kill": {"type": "kill", "cible": "espece:loup", "quantite": 2},
				"collect": {"type": "collect", "cible": "item:herbe", "quantite": 2},
				"visite": {"type": "visite", "cible": "lieu:halles_test"},
				"transport": {"type": "transport", "destination": "lieu:negoce_test",
							  "cargaison": [{"item": "item:lettre", "quantite": 1}]}}[type_]
	objectif.update(obj)
	tpl = {"cle": cle, "titre": f"Affaire {cle}", "objectif": objectif,
		   "impacts": impacts or {"confiance": "+"}, "recompenses": {"xp": 10, "cuivre": 5}}
	if etape_min:
		tpl["etape_min"] = etape_min
	if perdant:
		tpl["perdant"] = perdant
	return tpl


# Une personnalité = un doc PNJ à bloc `influence` (Auteur, 08/12/2026).
PERSO = {"_id": PID, "type": "pnj", "nom": "Le prévôt", "influence": {
		 "siege": "La maison", "cite": "lieu:cite_test", "antichambre": ANTICHAMBRE, "intermediaire": INTERM,
		 "offres": [_offre("loups"), _offre("herbes", "collect"), _offre("halles", "visite"),
					_offre("discret", etape_min="connu", impacts={"dette": "++"},
						   perdant={"personnalite": RIVALE, "impacts": {"interet": "-"}})]}}


def _perso_avec(**op):
	return {"influence": {PID: {"opinions": dict(op)}}}


# ── Étapes, indices, montants ────────────────────────────────────────────────────

def test_etapes_par_seuils_relus():
	assert influence.etape({}) == "inconnu"
	assert influence.etape({"respect": cs.INFLUENCE_SEUIL_CONNU}) == "connu"
	assert influence.etape({"respect": cs.INFLUENCE_SEUIL_INTERLOCUTEUR}) == "interlocuteur"
	assert influence.etape({"respect": cs.INFLUENCE_SEUIL_ALLIE}) == "allie"


def test_la_crainte_ne_rapproche_pas():
	assert influence.etape({"crainte": cs.INFLUENCE_SEUIL_ALLIE}) == "inconnu"


def test_une_trahison_suffit_a_faire_un_rival():
	op = {"respect": cs.INFLUENCE_SEUIL_ALLIE * 2, "confiance": cs.INFLUENCE_SEUIL_RIVAL}
	assert influence.etape(op) == influence.RIVAL
	assert not influence.etape_atteinte(influence.RIVAL, "inconnu")
	assert influence.etape_atteinte("connu", "inconnu") and not influence.etape_atteinte("connu", "allie")


def test_indices_deux_au_plus_les_plus_marques_dabord():
	s = cs.INFLUENCE_INDICE_SEUIL
	op = {"confiance": s, "respect": s + 2, "dette": s + 1, "crainte": s - 1}
	ind = influence.indices(op)
	assert len(ind) == 2
	assert ind[0] == influence._INDICES[("respect", 1)] and ind[1] == influence._INDICES[("dette", 1)]
	assert influence.indices({"crainte": s - 1}) == []


@pytest.mark.parametrize("code,attendu", [("+", "INFLUENCE_MONTANT_1"), ("++", "INFLUENCE_MONTANT_2"),
										 ("+++", "INFLUENCE_MONTANT_3"), ("--", "-INFLUENCE_MONTANT_2")])
def test_montants_relus(code, attendu):
	signe = -1 if attendu.startswith("-") else 1
	assert influence.montant(code) == signe * getattr(cs, attendu.lstrip("-"))


@pytest.mark.parametrize("code", ["", "++++", "+-", "x", 2, None])
def test_montant_illisible(code):
	assert influence.montant(code) is None


# ── Mouvement des opinions ───────────────────────────────────────────────────────

def test_rendement_decroissant_et_interet_au_premier_succes_seul():
	c = {}
	influence.appliquer(c, PID, {"respect": "+", "interet": "+"}, repetitions=0)
	d = influence.appliquer(c, PID, {"respect": "+", "interet": "+"}, repetitions=1)
	assert d == {"respect": round(cs.INFLUENCE_MONTANT_1 * cs.INFLUENCE_DECROISSANCE, 2)}
	assert influence.opinions(c, PID)["interet"] == cs.INFLUENCE_MONTANT_1


def test_les_baisses_ne_decroissent_pas_et_tout_est_borne():
	c = {}
	assert influence.appliquer(c, PID, {"confiance": "-"}, repetitions=5) == {"confiance": -cs.INFLUENCE_MONTANT_1}
	for _ in range(int(cs.INFLUENCE_BORNE) + 5):
		influence.appliquer(c, PID, {"respect": "+++"})
	assert influence.opinions(c, PID)["respect"] == cs.INFLUENCE_BORNE


def test_reussite_par_le_chokepoint_donneur_puis_perdant():
	tpl = PERSO["influence"]["offres"][3]
	q = {"id": "quete:x", "recompenses": {"xp": 0, "cuivre": 0},
		 "influence": influence.bloc_influence(PERSO, tpl)}
	c = {"xp": 0, "niveau": 1, "inventaire": []}
	recap = quetes.appliquer_recompenses(c, q, compagnons=[], get_doc_fn=lambda _i: None)
	inf = recap["influence"]
	assert inf["personnalite"] == PID and inf["perdant"]["personnalite"] == RIVALE
	assert influence.opinions(c, PID)["dette"] == cs.INFLUENCE_MONTANT_2
	assert influence.opinions(c, RIVALE)["interet"] == -cs.INFLUENCE_MONTANT_1
	assert influence.repetitions(c, PID, "discret") == 1
	# Une quête ordinaire ne touche à rien.
	assert quetes.appliquer_recompenses({"xp": 0}, {"recompenses": {}}, compagnons=[],
										get_doc_fn=lambda _i: None)["influence"] is None


def test_renoncer_coute_la_confiance_sans_maison_ni_relation():
	c = {}
	ecrits = []
	assert quetes.sanctionner_renoncement(c, PERSO, lambda _i: None, ecrits.append, lambda _s: []) == {}
	assert influence.opinions(c, PID)["confiance"] == -cs.INFLUENCE_MONTANT_1
	assert quetes.recompenser_donneur(c, PERSO, lambda _i: None, ecrits.append) is None
	assert ecrits == []


# ── Offres de l'antichambre ──────────────────────────────────────────────────────

def test_les_offres_du_fixture_sont_jouables_et_les_fautes_detectees():
	assert influence.fautes_personnalite(PERSO) == []
	assert influence.fautes_offre(_offre("x", cible="lieu:pas_une_espece"))
	assert influence.fautes_offre(_offre("x", impacts={"amour": "+"}))
	assert influence.fautes_offre(_offre("x", perdant={"personnalite": "lieu:x", "impacts": {"interet": "-"}}))
	soi = dict(PERSO, influence=dict(PERSO["influence"],
									 offres=[_offre("x", perdant={"personnalite": PID, "impacts": {"interet": "-"}})]))
	assert any("elle-même" in f for f in influence.fautes_personnalite(soi))
	assert influence.fautes_personnalite({"_id": PID, "type": "pnj", "nom": "x"}) == ["bloc `influence` absent"]
	# Un PNJ ordinaire n'est pas une personnalité : ses quêtes gardent le chemin des lieux.
	assert not influence.est_personnalite({"_id": "pnj:x", "type": "pnj"})


def test_tirage_stable_par_passage_et_retire_au_suivant(monkeypatch):
	monkeypatch.setattr(cs, "INFLUENCE_OFFRES_MAX", 2)
	c = {"passages": {ANTICHAMBRE: 1}}
	cles, tire = influence.offres_tirees(c, PERSO, rand_fn=lambda: 0.0)
	assert tire and cles == ["loups", "herbes"]
	assert influence.offres_tirees(c, PERSO, rand_fn=lambda: 0.99) == (cles, False)
	c["passages"][ANTICHAMBRE] = 2
	cles2, tire2 = influence.offres_tirees(c, PERSO, rand_fn=lambda: 0.99)
	assert tire2 and cles2 == ["halles", "herbes"]


def test_etape_requise_rival_et_quete_en_cours_filtrent():
	cles = lambda c: [t["cle"] for t in influence.offres_eligibles(PERSO, c)]
	assert "discret" not in cles({})
	assert "discret" in cles(_perso_avec(respect=cs.INFLUENCE_SEUIL_CONNU))
	assert cles(_perso_avec(confiance=cs.INFLUENCE_SEUIL_RIVAL)) == []
	c = {"quetes_actives": [{"influence": {"personnalite": PID, "sorte": "loups"}}]}
	assert "loups" not in cles(c)


# ── Départ, souvenirs, conditions (Mu, docs/conception_influence_mu.md § 1 et § 3) ─────

MARQUE = "test:issue_a"
Q_PREALABLE = "quete:prealable_test"
PERSO_MU = {"_id": PID, "type": "pnj", "nom": "Le prévôt", "influence": dict(
	PERSO["influence"],
	opinions_depart={"interet": "+", "crainte": "+"},
	souvenirs=[{"conditions": [{"marque_dialogue": MARQUE}], "impacts": {"confiance": "++"}},
			   {"conditions": [{"quete_reussie": Q_PREALABLE}], "impacts": {"respect": "+"}}],
	offres=PERSO["influence"]["offres"] + [dict(_offre("apres"), conditions=[{"quete_reussie": Q_PREALABLE}])])}


def test_depart_et_souvenirs_derives_jamais_stockes():
	assert influence.fautes_personnalite(PERSO_MU) == []
	c = {}
	op = influence.opinions(c, PID, PERSO_MU)
	assert op["interet"] == cs.INFLUENCE_MONTANT_1 and op["crainte"] == cs.INFLUENCE_MONTANT_1
	assert op["confiance"] == 0 and "influence" not in c   # rien d'écrit
	# Sans le doc : la part stockée seule (lecteurs d'avant inchangés).
	assert influence.opinions(c, PID)["interet"] == 0
	c = {"dialogues_relations": {MARQUE: 1}, "quetes_terminees": [{"id": Q_PREALABLE}]}
	op = influence.opinions(c, PID, PERSO_MU)
	assert op["confiance"] == cs.INFLUENCE_MONTANT_2 and op["respect"] == cs.INFLUENCE_MONTANT_1
	# Le souvenir compte une fois, quoi qu'il arrive ensuite : un acte stocké s'y ajoute sans le répéter.
	influence.appliquer(c, PID, {"confiance": "+"})
	assert influence.opinions(c, PID, PERSO_MU)["confiance"] == cs.INFLUENCE_MONTANT_2 + cs.INFLUENCE_MONTANT_1
	assert influence.opinions(c, PID)["confiance"] == cs.INFLUENCE_MONTANT_1
	# Une quête ratée n'ouvre pas le souvenir.
	assert influence.opinions({"quetes_terminees": [{"id": Q_PREALABLE, "echec": True}]},
							  PID, PERSO_MU)["respect"] == 0


def test_la_part_derivee_reste_dans_la_borne_et_compte_dans_l_etape():
	c = {"influence": {PID: {"opinions": {"interet": cs.INFLUENCE_BORNE}}}}
	assert influence.opinions(c, PID, PERSO_MU)["interet"] == cs.INFLUENCE_BORNE
	perso = dict(PERSO_MU, influence=dict(PERSO_MU["influence"], opinions_depart={"respect": "+++"}))
	assert cs.INFLUENCE_MONTANT_3 >= cs.INFLUENCE_SEUIL_CONNU   # constante voulue : un départ +++ suffit à « connu »
	assert influence.etape_de({}, PID, perso) == "connu" and influence.etape_de({}, PID) == "inconnu"


def test_conditions_d_offre_et_fautes():
	cles = lambda c: [t["cle"] for t in influence.offres_eligibles(PERSO_MU, c)]
	assert "apres" not in cles({})
	assert "apres" in cles({"quetes_terminees": [{"id": Q_PREALABLE}]})
	assert influence.vue_offre(PERSO_MU["influence"]["offres"][-1])["sensible"] is True
	for mauvaise in ([], [{"quete_reussie": "pas_une_quete"}], [{"inconnue": "x"}],
					 [{"quete_reussie": Q_PREALABLE, "marque_dialogue": MARQUE}], "x"):
		assert influence.fautes_offre(dict(_offre("x"), conditions=mauvaise)), mauvaise
		assert influence.conditions_ok({"quetes_terminees": [{"id": Q_PREALABLE}],
										"dialogues_relations": {MARQUE: 1}}, mauvaise) is False
	assert influence.conditions_ok({}, None) is True
	fautif = dict(PERSO_MU, influence=dict(PERSO_MU["influence"], opinions_depart={"amour": "+"},
										   souvenirs=[{"conditions": [], "impacts": {"confiance": "+"}}]))
	fautes = influence.fautes_personnalite(fautif)
	assert any("opinions_depart" in f for f in fautes) and any("souvenir" in f for f in fautes)


def test_conditions_d_offre_du_vocabulaire_commun():
	"""Une offre s'ouvre selon tout ce que lisent portes et dialogues ; un lieu se relit par `get_doc_fn`."""
	perso = {"inventaire": [{"item": "item:sceau"}], "rangs_guilde": {"lieu:v": "C"}, "relations": {}}
	assert influence.conditions_ok(perso, [{"item": {"item": "item:sceau"}}, {"rang_min": {"cite": "lieu:v", "rang": "D"}}])
	assert not influence.conditions_ok(perso, [{"item": {"item": "item:autre"}}])
	assert influence.fautes_conditions([{"item": {"item": "sceau"}}])
	fini = {"quetes_terminees": [{"id": "quete:q", "giver": "lieu:g"}]}
	docs = {"lieu:g": {"_id": "lieu:g", "lieu_parent": "lieu:v"}}
	conds = [{"quete_reussie_cite": {"cite": "lieu:v"}}]
	assert influence.conditions_ok(fini, conds, docs.get) and not influence.conditions_ok(fini, conds)


def test_reussite_compte_la_part_derivee_quand_le_doc_est_relu():
	tpl = PERSO_MU["influence"]["offres"][0]
	q = {"influence": influence.bloc_influence(PERSO_MU, tpl)}
	c = {"dialogues_relations": {MARQUE: 1}}   # souvenir (confiance ++) + départ (intérêt +, crainte +)
	attendu = influence.etape({"confiance": cs.INFLUENCE_MONTANT_2, "interet": cs.INFLUENCE_MONTANT_1,
							   "crainte": cs.INFLUENCE_MONTANT_1})
	out = influence.appliquer_reussite(c, q, get_doc_fn=lambda i: PERSO_MU if i == PID else None)
	assert out["etape_avant"] == attendu != influence.etape({})
	assert influence.opinions(c, PID)["confiance"] == cs.INFLUENCE_MONTANT_1   # seul l'acte est stocké


def test_vue_offre_ne_montre_ni_impacts_ni_perdant():
	v = influence.vue_offre(PERSO["influence"]["offres"][3])
	assert "impacts" not in v and "perdant" not in v and v["sensible"] is True


def test_quete_construite_au_format_du_moteur():
	q = influence.construire_quete(PERSO, PERSO["influence"]["offres"][2], uid="abc")
	assert q["_id"] == "quete:influence_prevot_test_halles_abc" and q["giver"] == PID
	assert q["objectif"] == {"type": "visite", "cible": "lieu:halles_test", "quantite": 1}


def test_marque_sur_l_antichambre_et_cite_comptee(monkeypatch):
	monkeypatch.setattr(cs, "INDICATEURS_ACTIFS", True)
	tpl = PERSO["influence"]["offres"][0]
	q = quetes.snapshot_quete(influence.construire_quete(PERSO, tpl, uid="m"))
	q["influence"] = influence.bloc_influence(PERSO, tpl)
	q["progress"] = 2
	c = {"quetes_actives": [q]}
	assert quetes.objectif_atteint(c, q)
	marques = indicateurs.marques_lieux(c)
	assert marques.get(ANTICHAMBRE) == "?" and PID not in marques
	# Un PNJ n'a pas de lieu à remonter : la cité est figée au bloc et archivée (antichambre ET course).
	assert q["influence"]["cite"] == "lieu:cite_test"
	c = {"quetes_actives": [dict(q, objectif={"type": "transport"})]}
	transport.archiver(c, c["quetes_actives"][0], False, 0)
	assert c["quetes_terminees"][-1]["cite"] == "lieu:cite_test"
	docs = {PID: PERSO}
	assert acces._condition_quete_reussie_cite(c, {"cite": "lieu:cite_test"}, docs.get)
	assert not acces._condition_quete_reussie_cite({"quetes_terminees": [{"id": "q", "giver": PID}]},
												   {"cite": "lieu:cite_test"}, docs.get)


# ── Hook de dialogue ─────────────────────────────────────────────────────────────

def _pnj_doc(influence_val):
	return {"_id": "pnj:t", "type": "pnj", "nom": "T", "dialogue": {"noeud_depart": "a", "noeuds": {
		"a": {"texte": "Bonjour.", "choix": [{"id": "x", "label": "« Antichambre. »", "next": "fin",
											  "influence": influence_val}]}}}}


def test_hook_influence_lint_et_choix_non_ferme():
	assert not [t for t in lint_dialogues.analyser_doc(_pnj_doc(PID)) if t["niveau"] == "erreur"
				and "influence" in t["message"]]
	assert [t for t in lint_dialogues.analyser_doc(_pnj_doc("personnalite:x")) if "influence" in t["message"]]
	assert not pnj.choix_ferme({"next": "fin", "influence": PID})


# ── Antichambre (base en mémoire) ────────────────────────────────────────────────

@pytest.fixture
def monde(monkeypatch):
	from routers import influence as ri

	perso = {"_id": "character:u_1", "type": "character", "lieu": ANTICHAMBRE, "passages": {ANTICHAMBRE: 1},
			 "xp": 0, "niveau": 1, "inventaire": [], "quetes_actives": [], "quetes_terminees": [],
			 "or": 0, "argent": 0, "cuivre": 0}
	docs = {d["_id"]: copy.deepcopy(d) for d in (PERSO, perso, {"_id": INTERM, "type": "pnj", "nom": "L'huissier"})}
	presents = {INTERM}

	def find_docs_fn(selector, fields=None):
		return [d for d in docs.values() if all(d.get(k) == v for k, v in (selector or {}).items())]

	def pnj_du_lieu(_c, pid):
		if pid not in presents:
			raise HTTPException(status_code=403, detail="absent")
		return docs[pid]

	for mod in (ri, quetes):
		monkeypatch.setattr(mod, "get_doc", lambda i: docs.get(i), raising=False)
		monkeypatch.setattr(mod, "find_docs", find_docs_fn, raising=False)
	monkeypatch.setattr(ri, "save_doc", lambda d: docs.__setitem__(d["_id"], d) or d)
	monkeypatch.setattr(ri, "get_selected_character", lambda _u: docs["character:u_1"])
	monkeypatch.setattr(ri, "_pnj_du_lieu", pnj_du_lieu)
	monkeypatch.setattr(ri.fiche_util, "fiche_resync", lambda *a, **k: {})
	monkeypatch.setattr(ri.focalisation, "payload_client", lambda *a, **k: None)
	monkeypatch.setattr(cs, "INFLUENCE_OFFRES_MAX", 4)
	return ri, docs, presents


def test_antichambre_refusee_hors_du_lieu_ou_sans_intermediaire(monde):
	ri, docs, presents = monde
	presents.clear()
	with pytest.raises(HTTPException) as e:
		asyncio.run(ri.influence_antichambre({"id": "u_1"}, PID))
	assert e.value.status_code == 403
	presents.add(INTERM)
	docs["character:u_1"]["lieu"] = "lieu:ailleurs"
	with pytest.raises(HTTPException) as e:
		asyncio.run(ri.influence_antichambre({"id": "u_1"}, PID))
	assert e.value.status_code == 403
	with pytest.raises(HTTPException) as e:
		asyncio.run(ri.influence_antichambre({"id": "u_1"}, "lieu:pas_une_personnalite"))
	assert e.value.status_code == 404


def test_antichambre_accepter_puis_rendre_une_visite(monde):
	ri, docs, _ = monde
	rep = asyncio.run(ri.influence_antichambre({"id": "u_1"}, PID))
	assert rep["etape"] == "inconnu" and not rep["fermee"]
	assert {o["cle"] for o in rep["offres"]} == {"loups", "herbes", "halles"}
	assert all("impacts" not in o for o in rep["offres"])

	rep = asyncio.run(ri.influence_accepter({"id": "u_1"}, {"personnalite": PID, "cle": "halles"}))
	c = docs["character:u_1"]
	q = next(q for q in c["quetes_actives"] if q.get("giver") == PID)
	assert q["influence"]["sorte"] == "halles" and "halles" not in {o["cle"] for o in rep["offres"]}
	assert [d["id"] for d in rep["en_cours"]] == [q["id"]] and rep["en_cours"][0]["rendable_ici"]

	with pytest.raises(HTTPException) as e:
		asyncio.run(ri.influence_rendre({"id": "u_1"}, {"personnalite": PID, "quete_id": q["id"]}))
	assert e.value.status_code == 422

	quetes.maj_progress_visite(c, "lieu:halles_test")   # le hook de déplacement
	assert quetes.objectif_atteint(c, q)
	rep = asyncio.run(ri.influence_rendre({"id": "u_1"}, {"personnalite": PID, "quete_id": q["id"]}))
	assert rep["termine"]["titre"] == q["titre"]
	assert influence.opinions(c, PID)["confiance"] == cs.INFLUENCE_MONTANT_1
	assert c["quetes_terminees"][-1]["giver"] == PID and c["quetes_terminees"][-1]["cite"] == "lieu:cite_test"
	assert not [a for a in c["quetes_actives"] if a.get("giver") == PID]


def test_accepter_une_offre_non_tiree_est_refuse(monde):
	ri, _, _ = monde
	with pytest.raises(HTTPException) as e:
		asyncio.run(ri.influence_accepter({"id": "u_1"}, {"personnalite": PID, "cle": "discret"}))
	assert e.value.status_code == 404
