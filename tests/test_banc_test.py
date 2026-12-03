# tests/test_banc_test.py
# Banc de quête 🧪 (utils/banc_test.py). Logique pure : DB injectée par de faux get_doc /
# find_docs, aucun accès réseau.

import pytest

from utils import banc_test, journal, quetes
from utils.enigmes import est_resolue
from utils.recrutement import RANGS


ADMIN = {"_id": "user:admin", "admin": 1}
JOUEUR = {"_id": "user:joueur"}


def _perso(**extra):
	return {"_id": "character:user:admin_1", "type": "character", "user_id": "user:admin",
			"prenom": "Ada", "nom": "Lovelace", "lieu": "lieu:cite", "position": {"x": 1, "y": 1},
			"inventaire": [], "quetes_actives": [], "quetes_terminees": [], **extra}


def _quete(qid="quete:1", type_="kill", cible="espece:loup", quantite=3, giver="lieu:guilde", **extra):
	return {"id": qid, "titre": "Une quête", "giver": giver, "progress": 0,
			"objectif": {"type": type_, "cible": cible, "quantite": quantite},
			"recompenses": {"xp": 10, "cuivre": 5}, **extra}


# ── Garde ───────────────────────────────────────────────────────────────────

def test_garde_exige_admin_et_personnage_de_test_qui_lui_appartient():
	test = _perso(test=True)
	assert banc_test.actif(ADMIN, test)
	assert not banc_test.actif(ADMIN, _perso())                        # pas un personnage de test
	assert not banc_test.actif(JOUEUR, dict(test, user_id="user:joueur"))  # pas admin
	assert not banc_test.actif({"_id": "user:admin", "admin": 0}, test)
	assert not banc_test.actif(dict(ADMIN, _id="user:autre"), test)    # le test d'un autre admin
	assert not banc_test.actif(ADMIN, None)


# ── Personnage de test ──────────────────────────────────────────────────────

def test_clone_retire_les_liens_externes_et_les_escortes_sans_toucher_l_original():
	original = _perso(_rev="5-abc", groupe=["aventurier:a"], montures=["monture:m"],
					  proteges=["protege:p"], proprietes=["lieu:maison"], compagnie={"nom": "x"},
					  commandes=[{"id": "cmd:1", "statut": "en_cours"}],
					  quetes_actives=[_quete(), _quete("quete:esc", type_="escorte", cible="lieu:x", quantite=1)])
	clone = banc_test.cloner(original, "character:user:admin_2")
	assert clone["_id"] == "character:user:admin_2" and "_rev" not in clone
	assert clone[banc_test.CHAMP_TEST] is True
	assert clone[banc_test.CHAMP_SOURCE] == original["_id"]
	assert clone["nom"].endswith(banc_test.SUFFIXE_NOM)
	for champ in banc_test.CHAMPS_LIENS_EXTERNES:
		assert champ not in clone
	assert [q["id"] for q in clone["quetes_actives"]] == ["quete:1"]
	# L'original est intact (copie profonde).
	assert original["groupe"] == ["aventurier:a"] and len(original["quetes_actives"]) == 2
	assert banc_test.CHAMP_TEST not in original
	clone["quetes_actives"][0]["progress"] = 2
	assert original["quetes_actives"][0]["progress"] == 0


def test_cloner_un_clone_ne_double_pas_le_suffixe():
	clone = banc_test.cloner(_perso(), "character:x")
	assert banc_test.cloner(clone, "character:y")["nom"].count(banc_test.SUFFIXE_NOM.strip()) == 1


def test_restaurer_rend_l_etat_de_l_instantane_et_garde_l_identite():
	clone = banc_test.cloner(_perso(quetes_actives=[_quete()]), "character:user:admin_2")
	clone["_rev"] = "1-x"
	clone["quetes_actives"][0]["progress"] = 3
	clone["lieu"] = "lieu:ailleurs"
	clone["nouveau_champ"] = 1
	assert banc_test.restaurer(clone)
	assert clone["quetes_actives"][0]["progress"] == 0
	assert clone["lieu"] == "lieu:cite"
	assert "nouveau_champ" not in clone
	assert clone["_id"] == "character:user:admin_2" and clone["_rev"] == "1-x"
	assert clone[banc_test.CHAMP_TEST] is True
	# Restaurer deux fois ne partage aucune référence avec l'instantané.
	clone["quetes_actives"][0]["progress"] = 1
	assert clone[banc_test.CHAMP_INSTANTANE]["quetes_actives"][0]["progress"] == 0


def test_restaurer_refuse_sans_instantane_ou_hors_test():
	assert not banc_test.restaurer(_perso(test=True))
	assert not banc_test.restaurer(_perso(test_instantane={"lieu": "x"}))


def test_journaliser_ecrit_une_ligne_prefixee_au_carnet():
	c = _perso()
	banc_test.journaliser(c, "Téléporté", "La Cité", now=100)
	entree = journal.entrees_de(c)[-1]
	assert entree["texte"].startswith(banc_test.PREFIXE_JOURNAL)
	assert entree["lieu"] == "La Cité" and entree["cree_at"] == 100


# ── Avancer ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("type_,cible", [("kill", "espece:loup"), ("collect", "item:peau")])
def test_avancer_d_un_cran_puis_jusqu_au_bout(type_, cible):
	q = _quete(type_=type_, cible=cible, quantite=3)
	c = _perso(quetes_actives=[q])
	assert banc_test.avancable(q)
	assert banc_test.avancer(c, q) == 1
	assert banc_test.avancer(c, q, tout=True) == 3
	assert quetes.objectif_atteint(c, q)
	assert not banc_test.avancable(q)
	assert banc_test.avancer(c, q, tout=True) == 3        # plafonné


def test_avancer_chasse_et_visite_par_leurs_hooks():
	chasse = _quete("quete:ch", type_="chasse", quantite=1)
	visite = _quete("quete:vi", type_="visite", cible="lieu:tour", quantite=1)
	c = _perso(quetes_actives=[chasse, visite])
	banc_test.avancer(c, chasse)
	banc_test.avancer(c, visite)
	assert quetes.objectif_atteint(c, chasse) and quetes.objectif_atteint(c, visite)


def test_transport_et_escorte_ne_s_avancent_pas():
	for t in ("transport", "escorte"):
		assert not banc_test.avancable(_quete(type_=t, cible="lieu:x", quantite=1))


def test_avancer_ignore_une_quete_hors_du_personnage():
	c = _perso(quetes_actives=[_quete()])
	assert banc_test.avancer(c, _quete()) == 0          # égale, mais pas la même entrée
	assert c["quetes_actives"][0]["progress"] == 0


# ── Horloge ─────────────────────────────────────────────────────────────────

def test_vieillir_recule_les_dates_des_quetes_et_cumule():
	q = _quete(accepte_at=10_000, expire_at=20_000, livree_at=15_000, rang="F")
	c = _perso(quetes_actives=[q])
	assert banc_test.vieillir(c, 2) == 3
	assert (q["accepte_at"], q["expire_at"], q["livree_at"]) == (2_800, 12_800, 7_800)
	assert q["progress"] == 0 and q["rang"] == "F"       # le reste ne bouge pas
	banc_test.vieillir(c, 0.5)
	assert c[banc_test.CHAMP_HORLOGE] == 2.5
	assert banc_test.vieillir(c, 0) == 0 and banc_test.vieillir(c, -3) == 0


# ── Conditions ──────────────────────────────────────────────────────────────

LIEUX = {"lieu:mine": {"_id": "lieu:mine", "acces": {"cycle": 2, "conditions": [{"item": {"item": "item:clef"}}]}}}


def _forcer(c, cle, filtre, valeur=True):
	return banc_test.forcer_condition(c, cle, filtre, valeur, LIEUX.get, 500)


def test_forcer_rang_puis_le_retirer():
	c = _perso()
	_forcer(c, "rang_min", {"cite": "lieu:cite", "rang": RANGS[3]})
	assert c["rangs_guilde"] == {"lieu:cite": RANGS[3]}
	_forcer(c, "rang_min", {"cite": "lieu:cite", "rang": RANGS[3]}, valeur=False)
	assert c["rangs_guilde"] == {}
	with pytest.raises(ValueError):
		_forcer(c, "rang_min", {"cite": "lieu:cite", "rang": "Z"})


def test_forcer_quete_reussie_la_retire_des_actives_et_compte_pour_le_predicat():
	c = _perso(quetes_actives=[_quete("quete:a")])
	_forcer(c, "quete_reussie", {"id": "quete:a"})
	assert quetes.quete_reussie(c, "quete:a")
	assert quetes.quetes_actives_ids(c) == set()
	_forcer(c, "quete_reussie", {"id": "quete:a"})     # idempotent : une seule archive
	assert [t["id"] for t in c["quetes_terminees"]] == ["quete:a"]
	_forcer(c, "quete_reussie", {"id": "quete:a"}, valeur=False)
	assert not quetes.quete_reussie(c, "quete:a")


def test_forcer_enigme_lieu_visite_combat_gagne():
	c = _perso()
	_forcer(c, "enigme_resolue", {"id": "enigme:sphinx"})
	_forcer(c, "lieu_visite", {"lieu": "lieu:tour"})
	_forcer(c, "combat_gagne", {"lieu": "lieu:salle"})
	assert est_resolue(c, "enigme:sphinx")
	assert "lieu:tour" in c["lieux_visites"]
	assert "lieu:salle" in c["battle_maps_gagnees"]
	for cle, f in (("enigme_resolue", {"id": "enigme:sphinx"}), ("lieu_visite", {"lieu": "lieu:tour"}),
				   ("combat_gagne", {"lieu": "lieu:salle"})):
		_forcer(c, cle, f, valeur=False)
	assert not est_resolue(c, "enigme:sphinx")
	assert "lieu:tour" not in c["lieux_visites"] and "lieu:salle" not in c["battle_maps_gagnees"]


def test_forcer_laissez_passer_du_cycle_courant():
	from utils import acces
	c = _perso()
	_forcer(c, "laissez_passer", {"lieu": "lieu:mine"})
	assert acces.laissez_passer_valide(c, LIEUX["lieu:mine"])
	_forcer(c, "laissez_passer", {"lieu": "lieu:mine"}, valeur=False)
	assert not acces.laissez_passer_valide(c, LIEUX["lieu:mine"])
	with pytest.raises(ValueError):
		_forcer(c, "laissez_passer", {"lieu": "lieu:inconnu"})


def test_conditions_inconnues_ou_sans_identifiant_refusees():
	c = _perso()
	with pytest.raises(ValueError):
		_forcer(c, "item", {"item": "item:clef"})
	with pytest.raises(ValueError):
		_forcer(c, "quete_reussie", {})


# ── Destinations ────────────────────────────────────────────────────────────

def _monde():
	docs = {
		"lieu:guilde": {"_id": "lieu:guilde", "label": "La Guilde", "lieu_parent": "lieu:cite"},
		"lieu:cite": {
			"_id": "lieu:cite", "label": "La Cité", "dimensions": {"x": 20, "y": 10},
			"zone_influences": [{"zone": "zone:bois", "x": 4.4, "y": 6.6, "w": 3, "h": 3}],
			"rencontres": [{"espece": "espece:loup", "zones": ["zone:bois"]}],
			"ressources": [{"ressource": "item:herbe"}],
		},
		"lieu:tour": {"_id": "lieu:tour", "label": "La Tour"},
		"lieu:boutique": {"_id": "lieu:boutique", "label": "La Boutique"},
		"lieu:foret": {"_id": "lieu:foret", "label": "La Forêt"},
		# L'espèce source d'une carcasse doit exister (`espece_source` le vérifie).
		"espece:loup": {"_id": "espece:loup"},
	}
	return docs, docs.get, lambda sel: []


def test_destinations_kill_trouve_la_zone_de_la_cible_puis_le_donneur():
	docs, get_doc, find_docs = _monde()
	dests = banc_test.destinations(_perso(), _quete(), get_doc, find_docs)
	assert [d["cle"] for d in dests] == ["cible", "donneur"]
	assert dests[0]["lieu"] == "lieu:cite" and dests[0]["position"] == {"x": 4, "y": 7}
	assert "La Cité" in dests[0]["label"]
	assert dests[1]["lieu"] == "lieu:guilde" and dests[1]["position"] is None


def test_destinations_collect_de_carcasse_et_de_ressource():
	_, get_doc, find_docs = _monde()
	carcasse = banc_test.destinations(_perso(), _quete(type_="collect", cible="item:loup"), get_doc, find_docs)
	assert carcasse[0]["position"] == {"x": 4, "y": 7}
	herbe = banc_test.destinations(_perso(), _quete(type_="collect", cible="item:herbe"), get_doc, find_docs)
	assert herbe[0]["lieu"] == "lieu:cite" and herbe[0]["position"] is None   # tout le lieu


def test_destinations_cible_introuvable_ne_laisse_que_le_donneur():
	_, get_doc, find_docs = _monde()
	dests = banc_test.destinations(_perso(), _quete(cible="espece:dragon"), get_doc, find_docs)
	assert [d["cle"] for d in dests] == ["donneur"]


def test_destinations_par_type():
	_, get_doc, find_docs = _monde()
	d = lambda q: [(x["cle"], x["lieu"], x["position"]) for x in banc_test.destinations(_perso(), q, get_doc, find_docs)]
	assert d(_quete(type_="visite", cible="lieu:tour", quantite=1))[0] == ("cible", "lieu:tour", None)
	chasse = _quete(type_="chasse", quantite=1)
	chasse["objectif"].update(lieu="lieu:foret", position={"x": 2, "y": 3})
	assert d(chasse)[0] == ("cible", "lieu:foret", {"x": 2, "y": 3})
	transport = _quete(type_="transport", cible="lieu:boutique", quantite=1)
	assert d(transport)[0] == ("cible", "lieu:boutique", None)
	assert [x[0] for x in d(dict(transport, livree_at=5))] == ["donneur"]   # reste à rendre compte
	escorte = _quete(type_="escorte", cible="lieu:tour", quantite=1)
	escorte["objectif"]["rencontre"] = {"lieu": "lieu:foret", "position": {"x": 7, "y": 1}}
	assert d(escorte)[:2] == [("rencontre", "lieu:foret", {"x": 7, "y": 1}), ("cible", "lieu:tour", None)]
	assert [x[0] for x in d(dict(escorte, rencontre_at=9))] == ["cible", "donneur"]
	escorte["objectif"]["rencontre"]["donjon"] = "donjon:x"   # salle de donjon : jamais une destination
	assert [x[0] for x in d(escorte)] == ["cible", "donneur"]
	situee = _quete(type_="collect", cible="item:x", localisation={"lieu": "lieu:foret", "position": {"x": 1, "y": 2}})
	assert d(situee)[0] == ("cible", "lieu:foret", {"x": 1, "y": 2})


def test_position_d_entree_prefere_une_porte_puis_un_lien_interne_puis_le_centre():
	lieu = {"_id": "lieu:cite", "dimensions": {"x": 20, "y": 10}}
	interne = {"nodes": [{"lieu": "lieu:cite", "pos": [1, 1]}, {"lieu": "lieu:cite", "pos": [2, 2]}]}
	porte = {"nodes": [{"lieu": "lieu:cite", "pos": [5, 6]}, {"lieu": "lieu:dehors", "pos": [0, 0]}]}
	assert banc_test.position_d_entree(lieu, [interne, porte]) == {"x": 5, "y": 6}
	assert banc_test.position_d_entree(lieu, [interne]) == {"x": 1, "y": 1}
	assert banc_test.position_d_entree(lieu, []) == {"x": 10, "y": 5}


# ── Combat ──────────────────────────────────────────────────────────────────

def _combat(**extra):
	return {"_id": "combat:1", "status": "active", "tour": 3, "log": [],
			"monstres": [{"id": "m0", "vivant": True, "currentPV": 9, "xp_reward": 7},
						 {"id": "m1", "vivant": False, "currentPV": 0, "xp_reward": 5}], **extra}


def test_victoire_immediate_tue_tout_et_compte_l_xp_de_tous_les_monstres():
	c = _combat()
	assert banc_test.victoire_immediate(c)
	assert c["status"] == "victoire" and c["xp_gagnee"] == 12
	assert all(not m["vivant"] and m["currentPV"] == 0 for m in c["monstres"])
	assert c["log"][-1]["texte"].startswith(banc_test.PREFIXE_JOURNAL)
	assert not banc_test.victoire_immediate(c)       # déjà terminé


def test_victoire_immediate_en_donjon_a_etages_remonte_par_la_surface():
	surface = {"id": "p1", "surface": True, "vers_lieu": "lieu:dehors", "vers_pos": {"x": 3, "y": 4}}
	c = _combat(etages={"archives": [{"vivant": False, "xp_reward": 100}],
						"passages": [{"id": "p0", "surface": False}, surface]})
	assert banc_test.victoire_immediate(c)
	assert c["xp_gagnee"] == 112
	assert c["sortie"] == {"lieu": "lieu:dehors", "pos": {"x": 3, "y": 4}}


def test_victoire_immediate_sur_un_gardien_n_ecrit_rien_de_partage():
	"""Le gardien d'un lieu tombé se note dans `reapparition:*`, partagé par TOUS les joueurs :
	une victoire forcée retire la marque, la VRAIE finalisation n'écrit donc rien de global."""
	from utils import combat_arrivee
	c = _combat(**{combat_arrivee.CHAMP: {"lieu": "lieu:sommet"}})
	assert banc_test.victoire_immediate(c)
	assert combat_arrivee.CHAMP not in c


def test_personnage_de_test_refuse_au_monde_partage(monkeypatch):
	"""Ni vente aux boutiques, ni compagnon à louer : refus AVANT toute lecture du lieu."""
	import asyncio
	from fastapi import HTTPException
	from routers import auberge as auberge_routes, user as user_routes
	test = _perso(test=True)
	from routers import colonisation as colonisation_routes, proprietes as proprietes_routes
	monkeypatch.setattr(user_routes, "_acteur", lambda u, b: (test, test))
	monkeypatch.setattr(auberge_routes, "_acces_auberge", lambda u: (test, {"_id": "lieu:auberge"}))
	monkeypatch.setattr(proprietes_routes, "_personnage", lambda u: test)
	monkeypatch.setattr(colonisation_routes, "get_selected_character", lambda u: test)
	for appel in (lambda: user_routes.sell_item(ADMIN, {"item_id": "item:x", "index": 0}),
				  lambda: auberge_routes.proposer_services(ADMIN, {}),
				  lambda: auberge_routes.engager_services(ADMIN, {"offre_id": "service:x"}),
				  lambda: proprietes_routes.acheter(ADMIN, {"type": "maison"}),
				  lambda: proprietes_routes.louer(ADMIN)):
		with pytest.raises(HTTPException) as e:
			asyncio.run(appel())
		assert e.value.status_code == 403 and e.value.detail == banc_test.REFUS_MONDE_PARTAGE
	# Colonisation : toutes ses routes passent par `_personnage`.
	with pytest.raises(HTTPException) as e:
		colonisation_routes._personnage(ADMIN)
	assert e.value.status_code == 403
	# Un vrai personnage passe la garde de colonisation.
	monkeypatch.setattr(colonisation_routes, "get_selected_character", lambda u: _perso())
	assert colonisation_routes._personnage(ADMIN)["_id"] == _perso()["_id"]


def test_toutes_les_routes_de_colonisation_passent_par_la_garde():
	"""Une route ajoutée qui résoudrait son personnage autrement contournerait l'isolement."""
	import re
	from pathlib import Path
	src = (Path(__file__).resolve().parent.parent / "routers" / "colonisation.py").read_text(encoding="utf-8")
	gardes = ("_personnage(current_user)", "_ici(current_user)", "_ici_guilde(current_user)",
			  "_seance_negociant(current_user")
	routes = re.split(r"\n@colonisation_router\.", src)[1:]
	assert routes
	sans = [r.split("\n", 1)[0] for r in routes
			if not any(g in r.split("\n@", 1)[0] for g in gardes)]
	assert not sans, sans
	assert src.count("get_selected_character(") == 1      # le seul, dans `_personnage`


def test_victoire_forcee_refusee_sur_un_combat_d_implantation(monkeypatch):
	from fastapi import HTTPException
	from routers import banc_test as banc_routes
	test = _perso(test=True)
	combat = _combat(type="combat", user_id=ADMIN["_id"], character_id=test["_id"], colonie={"lieu": "implantation:x"})
	monkeypatch.setattr(banc_routes, "_test_courant", lambda u: test)
	monkeypatch.setattr(banc_routes, "get_doc", lambda i: combat if i == "combat:1" else None)
	with pytest.raises(HTTPException) as e:
		banc_routes.banc_victoire(ADMIN, {"combat_id": "combat:1"})
	assert e.value.status_code == 403
	assert combat["status"] == "active"                 # rien n'a été touché


def test_restaurer_garde_les_gardes_d_idempotence():
	"""Restaurées, elles laisseraient un combat fini encore en base se finaliser deux fois."""
	clone = banc_test.cloner(_perso(combats_recompenses=["combat:a"], butin_collectes={}), "character:x")
	clone["combats_recompenses"] = ["combat:a", "combat:b"]
	clone["butin_collectes"] = {"combat:b": ["m0"]}
	assert banc_test.restaurer(clone)
	assert clone["combats_recompenses"] == ["combat:a", "combat:b"]
	assert clone["butin_collectes"] == {"combat:b": ["m0"]}


def test_identifiants_de_condition_bornes_et_laissez_passer_reserve_aux_lieux():
	c = _perso()
	lus = []
	get_doc = lambda i: (lus.append(i), {"_id": i})[1]
	for filtre in ("x", ["quete:a"], {"id": "a b"}, {"id": "q" * (banc_test.IDENT_MAX + 1)}, {"id": "x\n"}):
		with pytest.raises(ValueError):
			banc_test.forcer_condition(c, "quete_reussie", filtre, True, get_doc, 1)
	with pytest.raises(ValueError):
		banc_test.forcer_condition(c, "rang_min", {"cite": "a b", "rang": "C"}, True, get_doc, 1)
	with pytest.raises(ValueError):
		banc_test.forcer_condition(c, "laissez_passer", {"lieu": "user:victime@x"}, True, get_doc, 1)
	assert lus == []                                    # aucun doc hors lieu n'a été lu
	banc_test.forcer_condition(c, "laissez_passer", {"lieu": "implantation:x"}, True, get_doc, 1)
	assert lus == ["implantation:x"]
	assert c.get("quetes_terminees") == [] and "rangs_guilde" not in c


def test_victoire_immediate_en_donjon_sans_sortie_a_cet_etage():
	c = _combat(etages={"archives": [], "passages": [{"id": "p0", "surface": False}]})
	assert banc_test.victoire_immediate(c)
	assert c["xp_gagnee"] == 12 and "sortie" not in c


# ── Vue ─────────────────────────────────────────────────────────────────────

def test_vue_quetes_expose_progression_actions_et_echeance():
	_, get_doc, find_docs = _monde()
	q = _quete(expire_at=999)
	c = _perso(quetes_actives=[q])
	vue = banc_test.vue_quetes(c, get_doc, find_docs)
	assert len(vue) == 1
	v = vue[0]
	assert v["id"] == "quete:1" and v["type"] == "kill" and v["avancable"] and not v["complete"]
	assert [d["cle"] for d in v["destinations"]] == ["cible", "donneur"]
	assert "lieu" not in v["destinations"][0]          # le client ne reçoit que clé + libellé
	assert v["expire_at"] == 999
