# tests/test_quetes_de_l_hekla.py
# L'arc de l'Hekla (dev/gen_quetes_de_l_hekla.py) : contrôles du générateur, chemin depuis Mu et Notre-Dame,
# épreuves exclusives, trois états des donneurs, chaîne des gardiens (salles gardées, `combat_gagne`), registre
# des entrées (`intro_raison`), issue du Cocyte à sens unique, Furies en trois espèces. Docs rebâtis sur le
# dump le PLUS RÉCENT (glob, CLAUDE.md §20) — jamais sur le fichier à importer.

import copy
import glob
import importlib.util
import json
import os
import re

import pytest

from utils import acces, combat_arrivee, lieux, lint_dialogues, pnj, portails
from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_quetes_de_l_hekla.py")
	spec = importlib.util.spec_from_file_location("gen_quetes_de_l_hekla", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Rangs INJECTÉS (la mesure réelle remplace `db.config.get_doc` dans tout le process) : la valeur n'importe
# pas ici, seuls l'effectif et l'armure naturelle en dépendent.
RANGS = {"espece:" + s: "B" for s in G.M.NOUVELLES}

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, G.generer(BASE, lambda docs: RANGS))


def _get(i):
	return DOCS.get(i) or BASE.get(i)


def _ok(perso, conditions):
	return acces.clauses_remplies(perso, conditions, _get)


def _perso(actives=(), reussies=(), victoires=(), enigmes=(), inventaire=()):
	return {"quetes_actives": [{"id": q, "objectif": o} for q, o in actives],
			"quetes_terminees": [{"id": q, "echec": False} for q in reussies],
			"battle_maps_gagnees": list(victoires),
			"enigmes": {e: {"resolue": True} for e in enigmes},
			"inventaire": [{"item": i, "poids": 1} for i in inventaire]}


def _visibles(pnj_id, noeud="accueil", actives=(), reussies=(), flags=None, enigmes=(), raison=None):
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags or {},
				"enigmes_resolues": set(enigmes), "passages": {}, "intro_raison": raison}
	contexte.update(flags or {})
	return {c["id"] for c in pnj._choix_visibles(DOCS[pnj_id], noeud, contexte)}


def _salle(cle):
	return G.GARDIENS[cle][0]


# ── Contrôles du générateur ─────────────────────────────────────────────────────

def test_le_generateur_ne_produit_aucune_faute():
	docs = list(DOCS.values())
	assert G.V.controler(docs, BASE) == []
	assert G.controler_portes(docs, BASE) == []


def test_une_porte_deplacee_dans_l_editeur_garde_sa_case():
	"""La case d'une porte déjà en base fait foi : `POS_*` ne sert qu'à la première pose."""
	neuf = G.lien(G.REYKJAVIK, G.POS_HALLGRIM, "Entrer", G.HALLGRIM, "Sortir")
	base = {neuf["_id"]: {**neuf, "nodes": [{**neuf["nodes"][0], "pos": [12, 34]}, neuf["nodes"][1]]}}
	G.garder_portes_de_la_base([neuf], base)
	assert [n["pos"] for n in neuf["nodes"]] == [[12, 34], [0, 0]]
	inedit = G.lien(G.REYKJAVIK, (7, 8), "Entrer", "lieu:ailleurs", "Sortir")
	G.garder_portes_de_la_base([inedit], base)
	assert inedit["nodes"][0]["pos"] == [7, 8]


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for d in DOCS.values():
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_toute_quete_nommee_existe():
	"""Un id de quête mal recopié masquerait un choix en silence (fail-closed)."""
	# Tout le lot, relus compris, et non `not in BASE` : vide une fois le lot importé (CLAUDE.md § 14 bis).
	neufs = list(DOCS.values())
	assert set(G.RELUS) <= set(DOCS)
	nommees = set(re.findall(r'"(quete:[a-z0-9_]+)"', json.dumps(neufs, ensure_ascii=False)))
	# Quêtes d'autres arcs, citées exprès : la voie de la parole (Mu), le convoi d'Auxerre (ombre de Milo aux Limbes).
	# Et celles qu'un arc suivant a posées en base sur un PNJ partagé (le Paradis, sur Gizurr et Lucifer).
	ailleurs = json.dumps([BASE.get(i) for i in (G.AELIS_MU, *G.DIALOGUES_PARTAGES)])
	assert nommees <= set(G.QUETES) | {G.Q_PAROLE, G.CONVOI_LUTECIA} | {q for q in nommees if q in ailleurs}
	offres = {serv["offre"]["id"] for d in DOCS.values() for serv in (d.get("services") or {}).values()
			  if isinstance(serv, dict) and isinstance(serv.get("offre"), dict)}
	assert set(G.QUETES) <= offres


def test_toutes_les_clauses_d_acces_et_de_presence_sont_du_vocabulaire_des_barrieres():
	for d in DOCS.values():
		blocs = []
		if d.get("type") == "enigme":
			blocs.append(d.get("conditions") or [])
		if d.get("acces"):
			blocs.append(d["acces"].get("conditions") or [])
		blocs += [e.get("conditions") or [] for e in d.get("pnj") or [] if isinstance(e, dict)]
		for b in blocs:
			assert acces.conditions_invalides({"acces": {"conditions": b}}) == [], d["_id"]


def test_regeneration_idempotente():
	"""Rejouée sur un dump où l'import est fait, la sortie ne change rien (les espèces déjà en base ne sont
	plus réémises par le moteur du bestiaire)."""
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in DOCS.items()})
	regen = {d["_id"]: d for d in G.generer(relu, lambda docs: RANGS)}
	assert all(DOCS[i] == d for i, d in regen.items() if i in DOCS)
	assert set(DOCS) - set(regen) <= {i for i in DOCS if i.startswith(("espece:", "item:", "competence:"))}


# ── Le chemin : Mu, Notre-Dame, Nidaros, la forteresse ─────────────────────────

def test_aelis_de_mu_donne_rendez_vous_a_l_hekla_une_fois_le_sceau_compris():
	assert "hekla" not in _visibles(G.AELIS_MU)
	assert "hekla" in _visibles(G.AELIS_MU, enigmes=[G.E_SCELLEMENT])


def test_notre_dame_tire_reykjavik_nidaros_et_bruges():
	connexions = [d for d in {**BASE, **DOCS}.values() if d.get("type") == "connection"]
	lieux = {a["lieu"] for a in portails.arrivees_candidates(connexions, "lieu:notre_dame_portail")}
	assert {G.HALLGRIM, G.NIDAROS, G.BRUGES} <= lieux


def test_nidaros_n_est_pas_un_cul_de_sac():
	"""Deux arches à Nidaros : Reykjavik et Bruges — on rentre par Bruges, puis la route."""
	liens = [d for d in DOCS.values() if d.get("type") == "connection" and d["metadata"]["type"] == "portail"]
	bouts = {frozenset(n["lieu"] for n in d["nodes"]) for d in liens}
	assert frozenset({G.HALLGRIM, G.NIDAROS}) in bouts and frozenset({G.BRUGES, G.NIDAROS}) in bouts


def test_chaque_bouton_mene_ou_il_le_dit():
	"""Le label d'un nœud est le bouton lu à l'AUTRE bout : à Bruges, « L'arche vers Nidaros » (posée sur le
	nœud de Nidaros), jamais « L'arche vers Bruges »."""
	liens = [d for d in DOCS.values() if d.get("type") == "connection"]
	assert liens and libelles_inverses(liens, {**BASE, **DOCS}) == []
	arche = DOCS["link:nidaros_to_bruges"]
	lu_a_bruges = next(n for n in arche["nodes"] if n["lieu"] != G.BRUGES)["label"]
	assert "Nidaros" in lu_a_bruges


def test_le_controle_des_libelles_voit_une_arche_inversee():
	arche = dict(DOCS["link:nidaros_to_bruges"])
	arche["nodes"] = [dict(n, label=m["label"]) for n, m in zip(arche["nodes"], arche["nodes"][::-1])]
	assert libelles_inverses([arche], {**BASE, **DOCS})


def test_la_forteresse_s_ouvre_a_la_copie_ou_a_l_epreuve():
	cond = DOCS[G.FORTERESSE]["acces"]["conditions"]
	assert not _ok(_perso(), cond)
	assert _ok(_perso(inventaire=[G.COPIE]), cond)
	assert _ok(_perso(reussies=[G.Q_RUSE]), cond)


# ── L'épreuve : deux voies, une seule suffit ───────────────────────────────────

def test_les_deux_epreuves_s_excluent():
	offert = {"apport_offert": True}
	assert "offre" in _visibles(G.GIZURR, flags=offert)
	assert "offre" in _visibles(G.SAEMUNDR, flags=offert)
	assert "offre" not in _visibles(G.GIZURR, actives=[G.Q_RUSE], flags=offert)
	assert "offre" not in _visibles(G.SAEMUNDR, reussies=[G.Q_CHASSE], flags=offert)


def test_le_seuil_s_ouvre_apres_l_une_ou_l_autre_epreuve():
	cond = DOCS[G.SEUIL]["acces"]["conditions"]
	assert not _ok(_perso(), cond)
	assert _ok(_perso(reussies=[G.Q_CHASSE]), cond)
	assert _ok(_perso(reussies=[G.Q_RUSE]), cond)


def test_la_cavite_exige_la_chasse_en_cours_et_les_traces_lues():
	cond = DOCS[G.CAVITE]["acces"]["conditions"]
	chasse = [(G.Q_CHASSE, {"type": "collect", "cible": G.DEPOUILLE, "quantite": 1})]
	assert not _ok(_perso(actives=chasse), cond)
	assert _ok(_perso(actives=chasse, enigmes=[G.E_TRACES]), cond)
	assert not _ok(_perso(reussies=[G.Q_CHASSE], enigmes=[G.E_TRACES]), cond)


def test_le_malebranche_de_la_cavite_fuit_a_trente_pour_cent():
	spec = combat_arrivee.spec(DOCS[G.CAVITE])
	assert spec and spec["espece"] == "espece:malebranche"
	assert "ia_fuyard_30" in DOCS["espece:malebranche"]["tags"]
	assert DOCS[G.DEPOUILLE]["source_espece"] == "espece:malebranche"


def test_le_demon_ne_remet_son_aveu_qu_une_fois_demasque():
	pendant = [G.Q_RUSE]
	assert "examiner" in _visibles(G.DEMON, actives=pendant, flags={"don_recu": False})
	assert "aveu" not in _visibles(G.DEMON, actives=pendant, flags={"don_recu": False})
	assert "aveu" in _visibles(G.DEMON, actives=pendant, enigmes=[G.E_DEMON], flags={"don_recu": False})
	assert DOCS[G.E_DEMON]["solution"]["conclusion"] == "ment"


@pytest.mark.parametrize("pid,q", [("GIZURR", "Q_CHASSE"), ("SAEMUNDR", "Q_RUSE"), ("AELIS_HEKLA", "Q_DESCENTE")])
def test_donneurs_trois_etats(pid, q):
	pid, q = getattr(G, pid), getattr(G, q)
	assert "offre" in _visibles(pid, flags={"apport_offert": True})
	en_cours = _visibles(pid, actives=[q], flags={"apport_en_cours": True, "apport_possible": False})
	assert "offre" not in en_cours and "rappel" in en_cours
	assert "remettre" in _visibles(pid, actives=[q], flags={"apport_en_cours": True, "apport_possible": True})
	assert "offre" not in _visibles(pid, reussies=[q], flags={"apport_offert": False})


# ── L'Enfer : la chaîne des gardiens ───────────────────────────────────────────

CHAINE = [  # (espace ou seuil gardé, gardien dont la victoire l'ouvre)
	(G.CORNICHES, "charon"), (G.FANGE, "minos"), (G.PORTE_FESTIN, "ciacco"), (G.PASSERELLES, "plutus"),
	(G.PORTES_DITE, "phlegyas"), (G.PORTE_TOMBEAUX, "furies"), (G.POIX, "geryon"), (G.PUITS_GEANTS, "malacoda"),
	(G.COCYTE, "antee"),
]


@pytest.mark.parametrize("lieu_id,cle", CHAINE)
def test_chaque_passage_s_ouvre_pour_toujours_apres_son_gardien(lieu_id, cle):
	cond = DOCS[lieu_id]["acces"]["conditions"]
	assert not _ok(_perso(), cond)
	assert _ok(_perso(victoires=[_salle(cle)]), cond)


def _vaincu(salle_id, espace_id, passage_victoire, passage_courant):
	"""Personnage qui a vaincu le gardien au `passage_victoire`-ième passage dans son espace, et en est à son
	`passage_courant`-ième (Auteur, 11/12/2026 : il reprend son poste à la visite suivante)."""
	perso = _perso(victoires=[salle_id])
	perso["gardes_levees"] = {salle_id: {"lieu": espace_id, "passage": passage_victoire}}
	perso["passages"] = {espace_id: passage_courant}
	return perso


@pytest.mark.parametrize("cle", list(G.GARDIENS))
def test_un_gardien_vaincu_reprend_son_poste_a_la_visite_suivante(cle):
	sid, eid, pid, *_ = G.GARDIENS[cle]
	salle = DOCS[sid]
	assert salle["categorie"] == "battle_map"
	entree = next(e for e in DOCS[eid]["pnj"] if e["character"] == pid)
	assert entree["cases"]
	vient_de_perdre, revenu = _vaincu(sid, eid, 3, 3), _vaincu(sid, eid, 3, 4)
	# La revanche ne s'ouvre qu'à la visite suivante…
	assert not _ok(vient_de_perdre, salle["acces"]["conditions"])
	assert _ok(revenu, salle["acces"]["conditions"])
	if cle != "charon":  # Charon reste, et rame
		assert not _ok(vient_de_perdre, entree["conditions"])
		assert _ok(revenu, entree["conditions"])
	# … et le passage qu'il gardait reste ouvert, qu'il soit là ou non.
	for lieu_id, c in CHAINE:
		if c == cle:
			assert _ok(vient_de_perdre, DOCS[lieu_id]["acces"]["conditions"])
			assert _ok(revenu, DOCS[lieu_id]["acces"]["conditions"])


@pytest.mark.parametrize("cle", list(G.GARDIENS))
def test_le_gardien_revenu_se_souvient_et_propose_le_defi(cle):
	doc = DOCS[G.GARDIENS[cle][2]]
	assert pnj.noeud_depart_effectif(doc, 0, {"flags": {"acces_vaincu": True}}) == "retour"
	assert pnj.noeud_depart_effectif(doc, 0, {"flags": {"acces_vaincu": False}}) == "accueil"
	assert G.SOUVENIRS[cle] in doc["dialogue"]["noeuds"]["retour"]["texte"]
	assert _visibles(doc["_id"], "retour", flags={"acces_ouvrable": True}) == {"revenu", "defier", "passer"}
	assert _visibles(doc["_id"], "retour", flags={"acces_ouvrable": False}) == {"revenu", "passer"}
	defi = next(c for c in doc["dialogue"]["noeuds"]["retour"]["choix"] if c["id"] == "defier")
	assert defi["action"] == {"service": "acces", "op": "passer"}


@pytest.mark.parametrize("cle", list(G.GARDIENS))
def test_le_gardien_revenu_s_explique_et_ramene_au_retour(cle):
	"""Auteur, 20/12/2026 : on l'interroge sur son retour ; chacun s'explique à sa façon, sans mécanique."""
	noeuds = DOCS[G.GARDIENS[cle][2]]["dialogue"]["noeuds"]
	revenu = next(c for c in noeuds["retour"]["choix"] if c["id"] == "revenu")
	assert revenu["next"] == "revenu" and "action" not in revenu and "condition" not in revenu
	assert noeuds["revenu"]["texte"] == G.REVENUS[cle]
	assert [c["next"] for c in noeuds["revenu"]["choix"]] == ["retour"]


def test_chaque_gardien_s_explique_autrement():
	assert set(G.REVENUS) == set(G.GARDIENS)
	assert len(set(G.REVENUS.values())) == len(G.REVENUS)


def test_lucifer_renvoie_la_question_vers_la_voix_d_en_haut():
	noeuds = DOCS[G.LUCIFER]["dialogue"]["noeuds"]
	assert "moi" in {c["id"] for c in noeuds["jette"]["choix"]}
	assert _visibles(G.LUCIFER, "jette") >= {"moi", "ok"}
	assert {c["next"] for c in noeuds["voix"]["choix"]} == {"voix_ou", "accueil"}
	assert [c["next"] for c in noeuds["voix_ou"]["choix"]] == ["accueil"]


def test_un_gardien_de_la_base_reprend_la_presence_neuve():
	sid, eid, pid, *_ = G.GARDIENS["minos"]
	docs = [{"_id": eid, "type": "lieu", "pnj": [{"character": pid, "cases": [[1, 1]],
												 "conditions": [G.gagne("minos", attendu=False)]}]}]
	assert G.reposter_gardiens(docs)[0]["pnj"][0]["conditions"] == [G.poste("minos")]


@pytest.mark.parametrize("cle", list(G.GARDIENS))
def test_l_espace_lit_sa_grille_sur_la_salle_de_son_gardien(cle):
	"""Même image ⇒ même grille, par un LIEN `modele` (Auteur, 09/12) : l'espace ne porte aucune grille, la
	salle fait foi."""
	sid, eid, *_ = G.GARDIENS[cle]
	espace_ = DOCS.get(eid)
	assert espace_["modele"] == sid
	assert not set(G.CHAMPS_MODELE_LIEU) & set(espace_)
	assert DOCS.get(sid)["cells"] and G.grille_de(DOCS, eid) is DOCS.get(sid)


def test_une_grille_retouchee_de_l_espace_cede_a_la_salle():
	sid, eid, *_ = G.GARDIENS["malacoda"]
	salle_ = G.ESPACES[eid][1]()
	docs = [{"_id": sid, "type": "lieu", "cells": salle_},
			{"_id": eid, "type": "lieu", "cells": [[0]], "nav": {"0,0": 8}, "dimensions": {"x": 1, "y": 1}}]
	G.aligner_salles_sur_espaces(docs)
	assert docs[1] == {"_id": eid, "type": "lieu", "modele": sid} and docs[0]["cells"] == salle_


def test_les_champs_lus_sur_le_modele_sont_ceux_du_moteur():
	from db import config as db_config
	assert G.CHAMPS_MODELE_LIEU == db_config.CHAMPS_MODELE_LIEU


@pytest.mark.parametrize("cle", list(G.PORTES_CORRIGEES))
def test_porte_corrigee_seulement_si_la_base_garde_l_ancienne_case(cle):
	lid, lieu = cle
	ancienne, corrigee = G.PORTES_CORRIGEES[cle]
	def faire(pos_base):
		neuf = {"_id": lid, "type": "connection", "nodes": [{"lieu": lieu, "pos": [0, 0]}]}
		base = {lid: {**neuf, "nodes": [{"lieu": lieu, "pos": list(pos_base)}]}}
		return G.garder_portes_de_la_base([neuf], base)[0]["nodes"][0]["pos"]
	assert faire(ancienne) == corrigee
	assert faire([1, 1]) == [1, 1]   # déplacée depuis dans l'éditeur : elle fait foi


@pytest.mark.parametrize("cle", list(G.GARDIENS))
def test_chaque_gardien_ouvre_sa_salle(cle):
	sid, eid, pid, compo, *_ = G.GARDIENS[cle]
	assert DOCS[pid]["services"]["acces"]["lieu"] == sid
	donjon = DOCS["donjon:" + sid.split(":", 1)[1]]
	assert donjon["portail"] == eid
	# Le gardien (1re espèce de sa composition) mène le combat. `dev/gen_durcissement_hekla.py` change ensuite
	# l'escorte (comparses en plus, variantes infernales des espèces partagées), que la base garde
	# (`CHAMPS_DONJON_DE_LA_BASE`) : seul le gardien se vérifie, avant comme après le durcissement.
	gardien_espece = next(iter(compo))
	assert donjon["battle_maps"][0]["composition"].get(gardien_espece, 0) >= compo[gardien_espece]


def test_les_furies_sont_trois_especes_au_role_tenu_par_leur_kit():
	compo = G.GARDIENS["furies"][3]
	assert set(compo) == {"espece:furie_alecto", "espece:furie_megere", "espece:furie_tisiphone"}
	alecto, megere, tisiphone = (DOCS[e] for e in sorted(compo))
	assert "distance" in alecto["tags"] and "competence:monstre_crachat_de_feu" in alecto["competences"]
	assert "magie_demonologie_5" in megere["tags"]
	assert not {"distance", "magique"} & set(tisiphone["tags"]) and "competence:monstre_etreinte" in tisiphone["competences"]


def test_les_geoliers_secondaires_reprennent_leur_poste():
	for eid, (_img, _g, combat) in G.ESPACES.items():
		if combat:
			spec = combat_arrivee.spec(DOCS[eid])
			assert spec and spec["reapparition_min"] > 0 and DOCS[eid]["combat_arrivee"]["profil_weights"], eid


# ── Le registre des entrées, Lucifer, la sortie ────────────────────────────────

@pytest.mark.parametrize("pid,choix_id,raison", [
	("pnj:minos", "sentence", "exil"), ("pnj:minos", "aucune", None), ("pnj:ciacco", "famine", "famine"),
	("pnj:geryon", "pillage", "pillage"), (G.LUCIFER, "secret", "secret")])
def test_chaque_raison_du_depart_a_son_cercle(pid, choix_id, raison):
	assert choix_id in _visibles(pid, raison=raison)
	autre = "famine" if raison != "famine" else "exil"
	assert choix_id not in _visibles(pid, raison=autre)


@pytest.mark.parametrize("pid,parent,cid,seuils,_label,_reponse,en_plus", G.REPLIQUES_CARACTERISTIQUES)
def test_une_replique_de_caracteristique_ne_s_ouvre_qu_au_seuil(pid, parent, cid, seuils, _label, _reponse, en_plus):
	"""Demandes du 07/12 : `caract_min` sur la caract BRUTE (toutes les stats exigées à la fois), marque des
	seules stats exigées, retour à l'accueil, rien de mécanique. La condition en plus (`passages`) se teste
	satisfaite, puis absente."""
	passages = {en_plus["passages"]["lieu"]: en_plus["passages"]["min"]} if "passages" in en_plus else {}

	def vue(caracts, passages=passages):
		ctx = {"caracts_brutes": caracts, "flags": {}, "passages": passages}
		return {c["id"]: c for c in pnj.noeud_client(DOCS[pid], parent, ctx)["choix"]}
	for stat in seuils:
		assert cid not in vue(dict(seuils, **{stat: seuils[stat] - 1})), stat
	if passages:
		assert cid not in vue(dict(seuils), passages={})
	ouvert = vue(dict(seuils))
	assert sorted(ouvert[cid]["caract"]) == sorted(seuils)
	assert all(c["caract"] == [] for i, c in ouvert.items() if i != cid)
	suite = DOCS[pid]["dialogue"]["noeuds"][cid]["choix"]
	assert [(c["next"], c.get("action")) for c in suite] == [("accueil", None)]


def test_une_ou_deux_repliques_par_stat_et_un_seul_palier_combine():
	"""Dosage arbitré par l'Auteur (07/12) : Vol et Cha, une ou deux chacune ; un seul palier à deux stats."""
	seules = [next(iter(r[3])) for r in G.REPLIQUES_CARACTERISTIQUES if len(r[3]) == 1]
	assert all(1 <= seules.count(s) <= 2 for s in ("Vol", "Cha"))
	assert len([r for r in G.REPLIQUES_CARACTERISTIQUES if len(r[3]) > 1]) == 1


def test_le_registre_n_est_suppose_qu_apres_minos():
	"""Contrôle qualité du 07/12 (C2) : c'est Minos qui révèle le registre ; le vieillard des Limbes, au premier
	seuil, n'en parle qu'à qui est passé par son espace."""
	vieillard = next(r for r in G.REPLIQUES_CARACTERISTIQUES if r[2] == "int_nom")
	assert vieillard[6]["passages"]["lieu"] == G.GARDIENS["minos"][1]


def test_les_repliques_d_intelligence_ne_se_doublent_pas_au_rejeu():
	import copy
	for pid in {r[0] for r in G.REPLIQUES_CARACTERISTIQUES}:
		doc = copy.deepcopy(DOCS[pid])
		assert G.ajouter_repliques_caracteristiques(copy.deepcopy(doc)) == doc


def test_lucifer_remet_le_givre_pendant_la_descente_seulement():
	assert "givre" in _visibles(G.LUCIFER, actives=[G.Q_DESCENTE], flags={"don_recu": False})
	assert "givre" not in _visibles(G.LUCIFER, flags={"don_recu": False})
	assert DOCS[G.LUCIFER]["services"]["don"]["item"] == G.GIVRE == DOCS[G.AELIS_HEKLA]["services"]["apport"]["offre"]["item"]
	assert DOCS[G.AELIS_HEKLA]["services"]["apport"]["offre"]["recompenses"]["xp"] == 800  # 600 + 200, plan § 12


def test_l_issue_du_cocyte_est_a_sens_unique():
	# L'autre bout est le seuil, ou le lieu intermédiaire qu'y met l'arc du Paradis une fois importé.
	issue = DOCS["link:coeur_du_cocyte_to_seuil_de_l_hekla_issue"]
	dehors = next(n for n in issue["nodes"] if n["lieu"] != G.COCYTE)
	assert dehors.get("bouton") is False


def test_aelis_compare_selon_la_voie_suivie_a_mu():
	assert "comparer_parole" in _visibles(G.AELIS_HEKLA, "remis", reussies=[G.Q_PAROLE])
	assert "comparer_combat" in _visibles(G.AELIS_HEKLA, "remis")
	assert "comparer_parole" not in _visibles(G.AELIS_HEKLA, "remis")


# ── Images et grilles ──────────────────────────────────────────────────────────

RESSOURCES = os.path.join(RACINE, "templates", "resources")


def _presents_au_haut_enfer(perso):
	return {e["character"] for e in DOCS[G.HAUT_ENFER]["pnj"] if _ok(perso, e.get("conditions") or [])}


def test_milo_et_elise_ne_sont_aux_limbes_que_morts():
	"""Demande du 07/12 : Milo dès le convoi réussi (il n'est plus à l'auberge d'Auxerre), Élise dès que
	l'aubergiste du Coq a dit sa mort (le passage qui ouvre « Des nouvelles d'Élise ? »)."""
	ombres = {G.MILO_LIMBES, G.ELISE_LIMBES}
	vivants = _presents_au_haut_enfer(_perso())
	assert not ombres & vivants and G.VIEILLARD in vivants
	assert ombres & _presents_au_haut_enfer(_perso(reussies=[G.CONVOI_LUTECIA])) == {G.MILO_LIMBES}
	disparue = {**_perso(), "passages": {G.COQ_DE_LUTECE: G.ELISE_MORTE_APRES - 1}}
	morte = {**_perso(), "passages": {G.COQ_DE_LUTECE: G.ELISE_MORTE_APRES}}
	assert G.ELISE_LIMBES not in _presents_au_haut_enfer(disparue)
	assert G.ELISE_LIMBES in _presents_au_haut_enfer(morte)


def test_la_mort_d_elise_est_celle_que_dit_l_aubergiste():
	"""Le seuil se relit dans le dump : le choix « Des nouvelles d'Élise ? » de l'aubergiste du Coq."""
	aubergiste = BASE["pnj:aubergiste_du_coq_de_lutece"]["dialogue"]["noeuds"]["accueil"]["choix"]
	nouvelles = next(c for c in aubergiste if c["id"] == "retrouvee")
	assert nouvelles["condition"]["passages"] == {"lieu": G.COQ_DE_LUTECE, "min": G.ELISE_MORTE_APRES}


def test_les_ombres_ne_touchent_pas_aux_pnj_vivants():
	assert "pnj:milo_cartographe" not in DOCS and "pnj:elise_herboriste" not in DOCS
	for pid in (G.MILO_LIMBES, G.ELISE_LIMBES):
		noeuds = DOCS[pid]["dialogue"]["noeuds"]
		assert noeuds["partir"]["choix"] == [{"id": "fin", "label": "(S'éloigner.)", "next": "fin"}]


def test_toutes_les_images_sont_presentes():
	# Le lot privé de ses relus, et non `not in BASE` : vide une fois le lot importé (CLAUDE.md § 14 bis).
	ecrits = [d for i, d in DOCS.items() if i not in G.RELUS]
	assert any(d.get("type") == "lieu" for d in ecrits) and any(d.get("type") == "pnj" for d in ecrits)
	for d in ecrits:
		if d.get("type") == "lieu":
			dossier = "battle_maps" if G.grille_de(DOCS, d["_id"]).get("cells") else "towns"
			assert os.path.exists(os.path.join(RESSOURCES, dossier, d["image"])), d["_id"]
		if d.get("type") == "pnj":
			assert os.path.exists(os.path.join(RESSOURCES, "pnj", d["portrait"])), d["_id"]
		if d.get("type") == "espece":
			assert os.path.exists(os.path.join(RESSOURCES, "monsters", d["image"])), d["_id"]


@pytest.mark.parametrize("eid", list(G.ESPACES))
def test_la_grille_d_un_espace_est_d_un_seul_tenant(eid):
	cells = G.grille_de(DOCS, eid)["cells"]
	assert len(cells) == G.H_CARTE and all(len(r) == G.L_CARTE for r in cells)
	# La règle de marche (scripts/deplacement.js) : huit directions, seul le `nav` ferme un pas — les
	# grilles retouchées dans l'éditeur (base) relient parfois deux corniches par une diagonale.
	nav = G.grille_de(DOCS, eid).get("nav") or {}
	sol = {(x, y) for y, r in enumerate(cells) for x, v in enumerate(r) if v}
	vus, pile = {min(sol)}, [min(sol)]
	while pile:
		x, y = pile.pop()
		for dx, dy in lieux.MOVE_OFFSETS:
			q = (x + dx, y + dy)
			if q in sol and q not in vus and lieux.nav_allows(nav, x, y, dx, dy):
				vus.add(q)
				pile.append(q)
	assert vus == sol

def test_aucune_scene_coupee():
	"""Aucune action d'un dialogue de CE lot n'efface son PNJ en pleine scène, aucun choix « après la
	quête » chez un PNJ présent pendant seulement (`lint_dialogues.fautes_scenes_coupees`, cas réel de la
	porte scellée sous Mu). Lu sur le dump + la sortie du générateur, fautes du lot seules."""
	monde = list({**BASE, **dict(DOCS)}.values())
	assert lint_dialogues.fautes_scenes_coupees(monde, ids=set(dict(DOCS))) == []


def test_un_lieu_deja_en_base_garde_ses_pnj_et_ses_images():
	neuf = {"_id": G.HALLGRIM, "type": "lieu", "image": "provisoire.png", "nom": "Ici"}
	base = {G.HALLGRIM: {**neuf, "image": "livree.jpg", "images": ["livree.jpg"], "pnj": [{"character": "pnj:x"}]}}
	doc = G.garder_lieux_de_la_base([neuf], base)[0]
	assert {k: doc[k] for k in ("pnj", "image", "images")} == {k: base[G.HALLGRIM][k] for k in ("pnj", "image", "images")}
	assert doc["nom"] == "Ici"
	nouveau = {"_id": "lieu:nouveau_test", "type": "lieu", "image": "a.png"}
	assert G.garder_lieux_de_la_base([dict(nouveau)], base)[0] == nouveau


def test_un_lieu_de_l_enfer_garde_musique_gardien_de_zone_zones_et_tags_de_la_base():
	"""20/12/2026 : rejouer le générateur effaçait la musique (gen_musiques_enfer), le gardien de zone durci
	(gen_durcissement_hekla), les zones peintes et le tag `interieur` posés ensuite en base."""
	neuf = {"_id": "lieu:x_enfer", "type": "lieu", "tags": ["enfer", "boue"],
			"combat_arrivee": {"espece": "espece:goule", "nb_accompagnants": 3}}
	en_base = {"_id": neuf["_id"], "type": "lieu", "tags": ["enfer", "boue", "interieur"],
			   "musique": "m.mp3", "musique_volume": 0.4, "rencontres": [{"espece": "espece:y"}],
			   "profil_weights": {"profil:z": 1}, "zone_influences": [{"x": 1}],
			   "combat_arrivee": {"espece": "espece:goule_de_la_fange", "nb_accompagnants": 4}}
	doc = G.garder_lieux_de_la_base([copy.deepcopy(neuf)], {neuf["_id"]: en_base})[0]
	for cle in ("musique", "musique_volume", "rencontres", "profil_weights", "zone_influences", "combat_arrivee"):
		assert doc[cle] == en_base[cle]
	assert doc["tags"] == ["enfer", "boue", "interieur"]
	ajoute = G.garder_lieux_de_la_base([{**copy.deepcopy(neuf), "tags": ["enfer", "neuf"]}], {neuf["_id"]: en_base})[0]
	assert ajoute["tags"] == ["enfer", "boue", "interieur", "neuf"]


def test_un_donjon_de_gardien_garde_niveaux_escorte_et_musique_de_la_base():
	neuf = {"_id": "donjon:combat_x", "niveau_min": 4, "niveau_max": 4, "battle_maps": [{"especes": ["espece:a"]}],
			"musique": "Ambience_Cave_00.mp3", "musique_volume": 0.45, "nom": "Ici"}
	en_base = {**neuf, "niveau_min": 5, "niveau_max": 6, "battle_maps": [{"especes": ["espece:a", "espece:b"]}],
			   "musique": "demonium.mp3", "musique_volume": 0.4, "nom": "Là"}
	doc = G.garder_lieux_de_la_base([copy.deepcopy(neuf)], {neuf["_id"]: en_base})[0]
	assert {k: doc[k] for k in G.CHAMPS_DONJON_DE_LA_BASE} == {k: en_base[k] for k in G.CHAMPS_DONJON_DE_LA_BASE}
	assert doc["nom"] == "Ici"


def test_le_lot_ne_retouche_aucun_lieu_ni_donjon_sur_le_seul_travail_des_autres_generateurs():
	"""Sur le dump le plus récent, aucun lieu ni donjon de l'Enfer ne diffère de la base par un champ que la base
	fait foi : un écart ne peut venir que d'un vrai changement de ce générateur."""
	for d in G.generer(BASE, lambda docs: RANGS):
		base = BASE.get(d["_id"])
		if not base:
			continue
		if d.get("type") == "lieu":
			assert all(d.get(k) == base.get(k) for k in G.CHAMPS_LIEU_DE_LA_BASE if k in base), d["_id"]
			assert set(base.get("tags") or []) <= set(d.get("tags") or []), d["_id"]
		elif d["_id"].startswith("donjon:"):
			assert all(d.get(k) == base.get(k) for k in G.CHAMPS_DONJON_DE_LA_BASE if k in base), d["_id"]
