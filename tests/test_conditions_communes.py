# tests/test_conditions_communes.py — un seul vocabulaire de conditions pour les dialogues (utils/pnj) et les lieux
# (utils/acces) : mêmes clés, même verdict des deux côtés, même fail-closed.

import pytest

from utils import acces, apercu_dialogue, donjon, lint_dialogues, pnj, quetes

DOCS = {
	"donjon:mine": {"_id": "donjon:mine", "battle_maps": [{"lieu": "lieu:salle"}]},
	"lieu:ville": {"_id": "lieu:ville", "type": "lieu"},
	"lieu:guilde": {"_id": "lieu:guilde", "type": "lieu", "lieu_parent": "lieu:ville", "categorie": "guilde"},
}
PERSO = {
	"_id": "character:x", "inventaire": [{"item": "item:cle", "lieu_parent": "lieu:ville"}],
	"slots": {"main": "item:epee"}, "caracteristiques_current": {"Int": 40},
	"intro": {"raison": "exil"}, "passages": {"lieu:ville": 3}, "rangs_guilde": {"lieu:ville": "D"},
	"dialogues_relations": {"parole:hemo": 1}, "lieux_visites": ["lieu:ville"], "battle_maps_gagnees": ["lieu:salle"],
	"quetes_actives": [{"id": "quete:c", "source": "commission", "giver": "lieu:guilde",
						"objectif": {"type": "chasse", "lieu": "lieu:salle"}}],
	"quetes_terminees": [{"id": "quete:faite", "giver": "lieu:guilde"}],
}


def get_doc(i):
	return DOCS.get(i)


def _dialogue(cond, perso=PERSO):
	doc = {"dialogue": {"noeuds": {"a": {"choix": [{"condition": cond}]}}}}
	com = donjon.commission_active(perso)
	return pnj.condition_ok(cond, pnj.contexte_dialogue(
		perso, doc, lambda lid: acces_relation(perso, lid),
		quetes_reussies=quetes.quetes_reussies(perso), quetes_actives=quetes.quetes_actives_ids(perso),
		donjons_commission={"donjon:mine"} if com else None, periode="jour",
		clause_fn=lambda c: acces.clauses_remplies(perso, [c], get_doc)))


def acces_relation(perso, lid):
	from utils import marche
	return marche.relation_value(marche.get_relation(perso, get_doc(lid) or {"_id": lid}, get_doc))


def test_le_vocabulaire_est_le_meme_a_l_offre_pres():
	assert acces.CONDITIONS_CONNUES == set(pnj.CONDITIONS_STRUCTUREES) - pnj.CONDITIONS_DU_PNJ
	assert set(acces.SOUS_FILTRES_CONNUS) == acces.CONDITIONS_CONNUES
	assert pnj.CONDITIONS_PAR_CLAUSE <= acces.CONDITIONS_CONNUES
	assert pnj.CONDITIONS_PAR_CLAUSE <= set(acces._CIBLE_OBLIGATOIRE) | set(acces.CONDITIONS_TEXTE)
	assert set(acces.CONDITIONS_TEXTE) <= acces.CONDITIONS_CONNUES


NEUTRE = acces_relation(PERSO, "lieu:ville")       # cote d'un lieu sans relation enregistrée
VERDICTS = [
	({"item": {"item": "item:cle"}}, True),
	({"item": {"item": "item:epee"}}, True),                                        # portée
	({"item": {"item": "item:cle", "lieu_parent": "lieu:autre"}}, False),
	({"item": {"item": "item:cle", "attendu": False}}, False),
	({"item": {"item": "item:autre", "attendu": False}}, True),
	({"quete_active": {"id": "quete:c"}}, True),
	({"quete_active": {"id": "quete:autre"}}, False),
	({"quete_active": {"id": "quete:autre", "attendu": False}}, True),
	({"quete_active": {"types": ["chasse"], "lieu": "lieu:salle"}}, True),
	({"quete_active": {"types": ["kill"]}}, False),
	({"quete_active": {}}, True),
	({"quete_active": {"attendu": False}}, False),
	({"quete_active": [{"id": "quete:c"}, {"types": ["kill"]}]}, False),
	({"quete_active": [{"id": "quete:c"}, {"types": ["kill"], "attendu": False}]}, True),
	({"quete_reussie": {"id": "quete:faite"}}, True),
	({"quete_reussie": [{"id": "quete:faite"}, {"id": "quete:autre", "attendu": False}]}, True),
	({"quete_reussie": [{"id": "quete:faite"}, {"id": "quete:autre"}]}, False),
	({"quete_reussie_cite": {"cite": "lieu:ville"}}, True),
	({"combat_gagne": {"lieu": "lieu:salle"}}, True),
	({"lieu_visite": {"lieu": "lieu:ville", "attendu": False}}, False),
	({"passages": {"lieu": "lieu:ville", "min": 3}}, True),
	({"rang_min": {"cite": "lieu:ville", "rang": "C"}}, False),
	({"caract_min": {"Int": 40}}, True),
	({"caract_min": {"Int": 41}}, False),
	({"relation_min": {"lieux": ["lieu:ville"], "seuil": NEUTRE}}, True),
	({"relation_min": {"lieux": ["lieu:ville"], "seuil": NEUTRE + 1}}, False),
	({"intro_raison": "exil"}, True),
	({"intro_raison": "autre"}, False),
	({"marque_dialogue": "parole:hemo"}, True),
	({"marque_dialogue": "parole:autre"}, False),
	({"commission_donjon": "donjon:mine"}, True),
	({"commission_donjon": "donjon:autre"}, False),
	({"ou": [{"item": {"item": "item:autre"}}, {"caract_min": {"Int": 1}}]}, True),
	({"ou": [{"item": {"item": "item:autre"}}, {"ou": [{"lieu_visite": {"lieu": "lieu:x"}}]}]}, False),
]


@pytest.mark.parametrize("clause,attendu", VERDICTS)
def test_meme_verdict_dans_un_dialogue_et_sur_un_lieu(clause, attendu):
	assert acces.clauses_remplies(PERSO, [clause], get_doc) is attendu
	assert _dialogue(clause) is attendu
	assert acces.conditions_invalides({"acces": {"conditions": [clause]}}) == []


@pytest.mark.parametrize("clause", [
	{"item": {}}, {"item": {"attendu": False}}, {"item": {"item": "item:x", "attendu": "non"}}, {"item": "item:cle"}, {"lieu_visite": ["lieu:ville"]},
	{"quete_active": "quete:c"},
	{"quete_active": {"id": "", "attendu": False}}, {"quete_active": {"id": "quete:x", "attendu": 0}},
	{"quete_reussie": {"id": "quete:x", "attendu": 0}}, {"quete_reussie": []}, {"quete_active": []},
	{"caract_min": {}}, {"relation_min": {}}, {"relation_min": {"lieux": ["lieu:ville"], "seuil": "x"}},
	{"commission_donjon": 3}, {"marque_dialogue": ""}, {"marque_dialogue": {"id": "x"}}, {"ou": []}, {"ou": [{}]}, {"ou": [{"caract_min": {"Int": 1}, "intro_raison": "exil"}]},
])
def test_mal_forme_refuse_des_deux_cotes(clause):
	assert not _dialogue(clause)
	assert not acces.clauses_remplies(PERSO, [clause], get_doc)


def test_sans_evaluateur_injecte_la_clause_est_fausse_meme_niee():
	ctx = pnj.contexte_dialogue(PERSO, {}, lambda _l: 0)
	assert not pnj.condition_ok({"item": {"item": "item:autre", "attendu": False}}, ctx)


def test_un_ou_de_dialogue_accepte_un_flag():
	ctx = {"flags": {"don_recu": True}}
	assert pnj.condition_ok({"ou": [{"don_recu": True}, {"intro_raison": "x"}]}, ctx)
	assert not pnj.condition_ok({"ou": [{"don_recu": False}]}, ctx)


def test_departs_et_ou_comptent_dans_les_lieux_et_le_renom_a_calculer():
	"""Un départ conditionné par une relation (Églantine) lisait 0 : jamais pris."""
	doc = {"dialogue": {"noeuds": {}, "departs": [
		{"condition": {"relation_min": {"lieux": ["lieu:cour"], "seuil": 1}}, "noeud": "a"},
		{"condition": {"ou": [{"renom_min": {"cite": "lieu:v", "palier": "connu"}}]}, "noeud": "a"}]}}
	assert pnj.contexte_dialogue({}, doc, lambda _l: 7)["relations"] == {"lieu:cour": 7}
	assert pnj.cite_un_renom(doc)


def _doc(cond):
	return {"_id": "pnj:x", "dialogue": {"noeud_depart": "a", "noeuds": {"a": {
		"texte": "t", "choix": [{"id": "c", "label": "l", "next": "fin", "condition": cond}]}}}}


def _erreurs(cond):
	return [f for f in lint_dialogues.analyser_doc(_doc(cond)) if "choix `c`" in str(f)]


@pytest.mark.parametrize("cond,fautif", [
	({"item": {"item": "item:cle", "attendu": False}}, False),
	({"item": {"item": "cle"}}, True),
	({"item": {"item": "item:cle", "attendus": False}}, True),
	({"lieu_visite": {}}, True),
	({"quete_active": {"types": ["chasse"]}}, False),
	({"quete_active": {"types": ["chasse"], "cibl": "x"}}, True),
	({"ou": [{"don_recu": True}, {"item": {"item": "item:cle"}}]}, False),
	({"ou": [{"inconnu": True}]}, True),
	({"ou": [{"item": {}}]}, True),
	({"ou": []}, True),
])
def test_linter(cond, fautif):
	assert bool(_erreurs(cond)) is fautif


def test_apercu_coche_un_fait():
	cond = {"item": {"item": "item:cle", "attendu": False}}
	vue = apercu_dialogue.apercu(_doc(cond), None, {})
	(fait,) = vue["inventaire"]["clauses"]
	assert vue["noeud"]["choix"][0]["visible"]
	assert not apercu_dialogue.apercu(_doc(cond), None, {"clauses_vraies": [fait]})["noeud"]["choix"][0]["visible"]
	assert apercu_dialogue.apercu(_doc({"quete_active": {"types": ["kill"]}}), None, {})["inventaire"]["quete_active"] == []


@pytest.mark.parametrize("clause", [
	{"passages": {"lieu": "lieu:v"}}, {"rang_min": {"cite": "lieu:v", "rang": "Z"}}, {"item": {"item": "cle"}},
	{"event": {"id": "event:x", "dans_jours": -1}}, {"periode": "matin"}, {"caract_min": {"Int": 0}},
	{"relation_min": {"lieux": []}}, {"enigme_resolue": {"id": "x"}}, {"quete_reussie": {"id": "x"}},
	{"quete_active": {"types": ["kill"], "cibl": "x"}}, {"ou": [{"item": {"item": "item:x", "attendus": True}}]},
])
def test_meme_faute_signalee_dans_un_dialogue_et_sur_un_lieu(clause):
	(chemin, faute), = acces.fautes_acces({"acces": {"conditions": [clause]}})
	(dite,) = _erreurs(clause)
	assert f"`{chemin}` {faute}" in dite["message"]
	lieu = {"_id": "lieu:x", "pnj": [{"character": "pnj:a", "conditions": [clause]}]}
	assert any(faute in t["message"] for t in lint_dialogues.analyser_doc(lieu))


def _service(gratuit):
	return {"_id": "pnj:x", "services": {"soin": {"cout_cuivre": 9, "gratuit_si": gratuit},
										 "don": {"item": "item:x", "cout_cuivre": 9, "gratuit_si": gratuit}}}


@pytest.mark.parametrize("gratuit,attendu", [
	({"lieux": ["lieu:ville"], "seuil": 5}, True),
	({"lieux": ["lieu:ville"], "seuil": 6}, False),
	({"conditions": [{"quete_reussie": {"id": "quete:faite"}}]}, True),
	({"conditions": [{"rang_min": {"cite": "lieu:ville", "rang": "C"}}]}, False),
	({"lieux": ["lieu:ville"], "seuil": 6, "conditions": [{"item": {"item": "item:cle"}}]}, True),   # OU
	({"conditions": [{"item": {"item": "item:cle"}}, {"quete_reussie": {"id": "quete:x"}}]}, False),   # ET
	({"conditions": []}, False), ({"conditions": {"don_recu": True}}, False), ({}, False),
])
def test_gratuite_d_un_soin_ou_d_un_don(gratuit, attendu):
	doc = _service(gratuit)
	ctx = pnj.contexte_dialogue(PERSO, doc, lambda _l: 5, quetes_reussies={"quete:faite"},
								clause_fn=lambda c: acces.clauses_remplies(PERSO, [c], get_doc))
	assert pnj.soin_effectif(doc, ctx)["gratuit"] is attendu
	assert pnj.don_effectif(doc, ctx)["gratuit"] is attendu


def test_gratuite_cite_ses_lieux_et_se_controle():
	doc = _service({"conditions": [{"relation_min": {"lieux": ["lieu:cour"], "seuil": 1}}]})
	assert pnj.contexte_dialogue({}, doc, lambda _l: 3)["relations"] == {"lieu:cour": 3}
	assert lint_dialogues.analyser_doc(doc) == []
	assert lint_dialogues.analyser_doc(_service({"conditions": [{"item": {"item": "cle"}}]}))
	assert lint_dialogues.analyser_doc(_service({"lieu": ["lieu:v"]}))


def test_l_editeur_de_dialogues_recoit_le_vocabulaire_des_lieux_et_le_sien():
	import main
	servi, lieux = main._vocabulaire_dialogues()["conditions"], acces.vocabulaire_conditions()
	assert set(servi["cles"]) == set(lieux["cles"]) | pnj.CONDITIONS_DU_PNJ
	assert servi["sous_filtres"] == lieux["sous_filtres"]
	assert set(servi["textes"]) == set(acces.CONDITIONS_TEXTE) | {"offre"}
	assert set(servi["flags"]) == lint_dialogues.FLAGS_CONNUS
	# Toute clé servie a un champ : filtre à sous-clés, texte, période ou liste.
	assert all(lieux["sous_filtres"][c] or c in lieux["textes"] or c in ("ou", "periode") for c in lieux["cles"])
