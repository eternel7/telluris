# tests/test_apercu_dialogue.py
# Aperçu pas à pas des dialogues (utils/apercu_dialogue.py) : le verdict des choix est celui de
# `pnj.condition_ok`, sur un personnage FICTIF bâti à partir des cases cochées.

from utils import apercu_dialogue


def _doc():
	return {
		"_id": "pnj:test", "type": "pnj",
		"dialogue": {
			"noeud_depart": "accueil", "noeud_attente": "attente",
			"noeuds": {
				"accueil": {
					"texte": "Bonjour {prenom}, « voyageur ».",
					"choix": [
						{"id": "offre", "label": "Une mission ?", "condition": {"transport_offert": True}, "next": "mission"},
						{"id": "apres", "label": "C'est fait.", "condition": {"quete_reussie": {"id": "quete:a"}}, "next": "merci"},
						{"id": "avant", "label": "Pas encore.", "condition": {"quete_reussie": {"id": "quete:a", "attendu": False},
																			  "quete_active": {"id": "quete:a", "attendu": False}}, "next": "fin"},
						{"id": "rang", "label": "Maître.", "condition": {"rang_min": {"cite": "lieu:cite", "rang": "C"}}, "next": "merci"},
						{"id": "enigme", "label": "Le sphinx…", "condition": {"enigme_resolue": {"id": "enigme:s"}}, "next": "merci"},
						{"id": "ami", "label": "Mon ami.", "condition": {"relation_min": {"lieux": ["lieu:cite"], "seuil": 5}}, "next": "merci"},
						{"id": "bis", "label": "Encore ?", "condition": {"passages": {"lieu": "lieu:cite", "min": 2}}, "next": "merci"},
						{"id": "intro", "label": "Je fuis.", "condition": {"intro_raison": "fuite"}, "next": "merci"},
						{"id": "payer", "label": "Payer", "action": {"service": "soin", "op": "soigner"}},
						{"id": "partir", "label": "Au revoir.", "next": "fin"},
					],
				},
				"mission": {"texte": "Va.", "choix": [{"id": "ok", "label": "Oui.", "next": "fin", "deplacer": {"lieu": "lieu:x"}}]},
				"merci": {"texte": "Merci.", "choix": []},
				"attente": {"texte": "Reviens plus tard.", "choix": []},
			},
		},
	}


def _visibles(etat):
	r = apercu_dialogue.apercu(_doc(), None, etat)
	return {c["id"] for c in r["noeud"]["choix"] if c["visible"]}


def test_inventaire_releve_chaque_condition_de_l_arbre():
	inv = apercu_dialogue.inventaire_conditions(_doc())
	assert inv["flags"] == ["transport_offert"]
	assert inv["quete_reussie"] == ["quete:a"] and inv["quete_active"] == ["quete:a"]
	assert inv["enigme_resolue"] == ["enigme:s"]
	assert inv["rang_min"] == [{"cite": "lieu:cite", "rang": "C"}]
	assert inv["relation_min"] == ["lieu:cite"]
	assert inv["passages"] == ["lieu:cite"]
	assert inv["intro_raison"] == ["fuite"]


def test_sans_rien_cocher_seuls_les_choix_sans_condition_et_les_negations_sont_visibles():
	assert _visibles({}) == {"avant", "payer", "partir"}


def test_chaque_case_ouvre_son_choix():
	assert "offre" in _visibles({"flags": ["transport_offert"]})
	v = _visibles({"quetes_reussies": ["quete:a"]})
	assert "apres" in v and "avant" not in v
	assert "avant" not in _visibles({"quetes_actives": ["quete:a"]})
	assert "rang" in _visibles({"rangs_guilde": {"lieu:cite": "B"}})
	assert "rang" not in _visibles({"rangs_guilde": {"lieu:cite": "D"}})
	assert "enigme" in _visibles({"enigmes_resolues": ["enigme:s"]})
	assert "ami" in _visibles({"relations": {"lieu:cite": 5}})
	assert "ami" not in _visibles({"relations": {"lieu:cite": 4}})
	assert "bis" in _visibles({"passages": {"lieu:cite": 2}})
	assert "intro" in _visibles({"intro_raison": "fuite"})


def test_noeud_rendu_comme_le_client_et_choix_masques_decrits():
	r = apercu_dialogue.apercu(_doc(), None, {"prenom": "Ada"})
	n = r["noeud"]
	assert n["id"] == "accueil" and r["demande"] == "accueil"
	assert n["texte"].startswith("Bonjour Ada, « voyageur »")   # rendu de noeud_client
	offre = next(c for c in n["choix"] if c["id"] == "offre")
	assert offre["visible"] is False and offre["condition"] == {"transport_offert": True}
	assert offre["next"] == "mission" and offre["marque"] == "!"
	payer = next(c for c in n["choix"] if c["id"] == "payer")
	assert payer["action"] == {"service": "soin", "op": "soigner"} and payer["next"] is None
	mission = apercu_dialogue.apercu(_doc(), "mission", {})["noeud"]
	assert mission["choix"][0]["hooks"] == ["deplacer"]


def test_entrees_et_noeud_absent():
	r = apercu_dialogue.apercu(_doc(), "inconnu", {})
	assert r["noeud"] is None and r["demande"] == "inconnu"
	assert r["entrees"] == {"noeud_depart": "accueil", "noeud_attente": "attente"}
	assert apercu_dialogue.apercu(_doc(), "attente", {})["noeud"]["texte"] == "Reviens plus tard."


def test_etat_mal_forme_vaut_vide_sans_erreur():
	"""`etat` vient du client : une forme inattendue ne doit jamais lever (500)."""
	for etat in (None, "x", [1], {"flags": "transport_offert", "relations": ["lieu:cite"],
								  "passages": {"lieu:cite": "2"}, "rangs_guilde": ["C"],
								  "enigmes_resolues": {"a": 1}, "quetes_reussies": [1, None],
								  "intro_raison": ["fuite"], "prenom": 3,
								  "relations_bis": float("nan")}):
		assert _visibles(etat) == {"avant", "payer", "partir"}
	assert "ami" not in _visibles({"relations": {"lieu:cite": float("nan")}})


def test_route_refuse_un_non_admin_et_un_arbre_mal_forme():
	import pytest
	from fastapi import HTTPException
	from routers import banc_test as banc_routes
	admin = {"_id": "user:a", "admin": 1}
	for user, body, code in (
			(None, {"doc": _doc()}, 403),
			({"_id": "user:j"}, {"doc": _doc()}, 403),
			(admin, {"doc": {"dialogue": []}}, 422),
			(admin, {"doc": {"dialogue": {"noeud_depart": "a", "noeuds": {"a": "texte"}}}}, 422),
			(admin, {"doc": {"dialogue": {"noeud_depart": "a", "noeuds": {"a": {"choix": ["x"]}}}}}, 422)):
		with pytest.raises(HTTPException) as e:
			banc_routes.dialogues_apercu(user, body)
		assert e.value.status_code == code, (body, e.value.detail)
	assert banc_routes.dialogues_apercu(admin, {"doc": _doc(), "etat": "x"})["noeud"]["id"] == "accueil"


def test_l_apercu_ne_mute_pas_le_doc():
	doc = _doc()
	avant = repr(doc)
	apercu_dialogue.apercu(doc, None, {"offres_retenues": ["quete:x"]})
	assert repr(doc) == avant


def test_inventaire_releve_chaque_quete_d_une_liste_de_filtres():
	doc = _doc()
	doc["dialogue"]["noeuds"]["accueil"]["choix"].insert(0, {
		"id": "deux", "label": "Deux.", "next": "fin",
		"condition": {"quete_reussie": [{"id": "quete:b"}, {"id": "quete:c", "attendu": False}]}})
	inv = apercu_dialogue.inventaire_conditions(doc)
	assert inv["quete_reussie"] == ["quete:a", "quete:b", "quete:c"]
