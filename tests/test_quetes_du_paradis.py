# tests/test_quetes_du_paradis.py
# L'arc du Paradis (dev/gen_quetes_du_paradis.py) : contrôles du générateur, portails de Rome, épreuves exclusives,
# rang S à Rome OU à Lutècia, chaîne des quatre archanges, Métatron qui ne se combat pas, choix définitif (sceller :
# l'issue du Cocyte se ferme ; refuser : Michel barre la porte à chaque montée), retour auprès d'Aélis.
# Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20) — jamais sur le fichier à importer.

import glob
import importlib.util
import json
import os
import re
from collections import deque

import pytest

from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree
from utils import acces, characters, enigmes, influence, lint_dialogues, pnj, portails

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen("gen_quetes_du_paradis")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Rangs INJECTÉS (la mesure réelle remplace `db.config.get_doc` dans tout le process) : la valeur n'importe pas ici.
RANGS = {"espece:" + s: "B" for s in (*G.M.NOUVELLES, *G.H.M.NOUVELLES)}

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE, lambda docs: RANGS)
	DOCS = VueGeneree(BASE, LOT)
	MONDE = {**BASE, **{d["_id"]: d for d in LOT}}

EPREUVES = (G.Q_JEUX, G.Q_MAROZIA)
CHEMIN = (G.PARVIS, G.BALANCE, G.REGISTRES, G.ENVOI)


def _ok(perso, conditions):
	return acces.clauses_remplies(perso, conditions, MONDE.get)


def _ouvert(perso, lieu):
	return _ok(perso, (MONDE[lieu].get("acces") or {}).get("conditions") or [])


def _perso(actives=(), reussies=(), victoires=(), enigmes_=(), inventaire=(), rangs=None, passages=None):
	return {"quetes_actives": [{"id": q, "objectif": o} for q, o in actives],
			"quetes_terminees": [{"id": q, "echec": False} for q in reussies],
			"battle_maps_gagnees": list(victoires), "rangs_guilde": rangs or {}, "passages": passages or {},
			"enigmes": {e: {"resolue": True} for e in enigmes_},
			"inventaire": [{"item": i, "poids": 1} for i in inventaire]}


def _visibles(pid, noeud="accueil", actives=(), reussies=(), flags=None, resolues=(), raison=None, passages=None):
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags or {},
				"enigmes_resolues": set(resolues), "passages": passages or {}, "intro_raison": raison}
	return {c["id"] for c in pnj._choix_visibles(MONDE[pid], noeud, contexte)}


def _presents(perso, lieu):
	return {e["character"] for e in MONDE[lieu]["pnj"] if _ok(perso, e.get("conditions") or [])}


def _salle(cle):
	return G.GARDIENS[cle][0]


def _textes(doc):
	return [n["texte"] for n in doc["dialogue"]["noeuds"].values()]


# ── Contrôles du générateur ─────────────────────────────────────────────────────

def test_le_generateur_ne_produit_aucune_faute():
	assert G.controler(LOT, BASE) == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for d in LOT:
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_les_libelles_des_connexions_sont_a_l_endroit():
	assert libelles_inverses([d for d in LOT if d.get("type") == "connection"], MONDE) == []


def test_toute_quete_nommee_existe():
	"""Un id de quête mal recopié masquerait un choix en silence (fail-closed)."""
	propres = [d for d in LOT if d["_id"] not in G.RELUS]
	nommees = set(re.findall(r'"(quete:[a-z0-9_]+)"', json.dumps(propres, ensure_ascii=False)))
	# Un lieu relu porte aussi les présences d'autres lots (les sept affaires de Rome) : leurs quêtes sont des offres du monde.
	du_dump = {serv["offre"]["id"] for d in BASE.values() if d.get("type") == "pnj" for serv in (d.get("services") or {}).values()
			   if isinstance(serv, dict) and isinstance(serv.get("offre"), dict)}
	assert nommees <= set(G.QUETES) | set(G.QUETES_CITEES) | du_dump
	offres = {serv["offre"]["id"] for d in LOT for serv in (d.get("services") or {}).values()
			  if isinstance(serv, dict) and isinstance(serv.get("offre"), dict)}
	assert set(G.QUETES) <= offres
	du_monde = json.dumps([d for d in MONDE.values() if d.get("type") in ("pnj", "lieu")], ensure_ascii=False)
	assert all(f'"{q}"' in du_monde for q in G.QUETES_CITEES)


def test_toutes_les_clauses_sont_du_vocabulaire_des_barrieres():
	for d in LOT:
		blocs = [d.get("conditions") or []] if d.get("type") == "enigme" else []
		blocs += [(d.get("acces") or {}).get("conditions") or []]
		blocs += [e.get("conditions") or [] for e in d.get("pnj") or [] if isinstance(e, dict)]
		for b in blocs:
			assert acces.conditions_invalides({"acces": {"conditions": b}}) == [], d["_id"]


def _relu():
	return dict(BASE, **{d["_id"]: dict(d, _rev="1-x") for d in LOT})


def test_regeneration_idempotente():
	regen = {d["_id"]: d for d in G.generer(_relu(), lambda docs: RANGS)}
	assert all(DOCS[i] == d for i, d in regen.items())


def test_rejouer_l_arc_de_l_hekla_ne_defait_pas_celui_ci():
	"""Gizurr, Lucifer, la commanderie et l'issue du Cocyte sont écrits par les DEUX générateurs."""
	relu = _relu()
	hekla = _gen("gen_quetes_de_l_hekla")
	for d in hekla.generer(relu, lambda docs: RANGS):
		if d["_id"] in G.RELUS + (G.LIEN_ISSUE,):
			assert d == G.sans_rev(relu[d["_id"]]), d["_id"]


def test_aucun_texte_ne_livre_ce_qui_doit_rester_tu():
	"""Auteur, 22/12 : la Voix ne dit jamais qui elle fut, et personne ne la nomme ; l'hénochien n'est pas nommé."""
	for d in LOT:
		if d.get("type") == "pnj" or d["_id"].startswith(("enigme:", "item:", "lieu:")):
			assert not re.search(r"h[ée]noch", json.dumps(d, ensure_ascii=False), re.I), d["_id"]


# ── Rome : portails, épreuves, porte ────────────────────────────────────────────

def test_notre_dame_tire_les_trois_portails_de_rome():
	connexions = [d for d in MONDE.values() if d.get("type") == "connection"]
	arrivees = {a["lieu"] for a in portails.arrivees_candidates(connexions, "lieu:notre_dame_portail")}
	assert {G.SAINT_ANGE, G.PANTHEON, G.ROME} & arrivees >= {G.SAINT_ANGE, G.PANTHEON}
	assert {G.JERUSALEM, G.ATHENES, G.SAINTE_SOPHIE} <= arrivees


def test_les_sanctuaires_lointains_ne_menent_qu_a_rome():
	"""Contenu fermé : ni Jérusalem, ni Athènes, ni Constantinople n'est ouverte."""
	for lieu in (G.JERUSALEM, G.ATHENES, G.SAINTE_SOPHIE):
		bouts = {n["lieu"] for d in LOT if d.get("type") == "connection"
				 for n in d["nodes"] if lieu in {m["lieu"] for m in d["nodes"]}} - {lieu}
		assert bouts <= {G.SAINT_ANGE, G.PANTHEON, G.ROME} and len(bouts) == 1


def test_gizurr_remet_le_cachet_une_fois_la_descente_faite():
	assert "convocation" not in _visibles(G.GIZURR, flags={"don_recu": False})
	assert "convocation" in _visibles(G.GIZURR, reussies=[G.Q_DESCENTE], flags={"don_recu": False})
	assert "convocation" not in _visibles(G.GIZURR, reussies=[G.Q_DESCENTE], flags={"don_recu": True})


def test_l_audience_s_ouvre_au_cachet_ou_a_l_epreuve():
	assert not _ouvert(_perso(), G.AUDIENCE)
	assert _ouvert(_perso(inventaire=[G.CACHET]), G.AUDIENCE)
	for q in EPREUVES:
		assert _ouvert(_perso(reussies=[q]), G.AUDIENCE)


def test_les_deux_epreuves_s_excluent():
	offert = {"apport_offert": True}
	for pid, q, autre in ((G.GREGOIRE, G.Q_JEUX, G.Q_MAROZIA), (G.HILAIRE, G.Q_MAROZIA, G.Q_JEUX)):
		assert MONDE[pid]["services"]["apport"]["offre"]["id"] == q
		assert "offre" in _visibles(pid, flags=offert)
		assert "offre" not in _visibles(pid, flags=offert, actives=[autre])
		assert "offre" not in _visibles(pid, flags=offert, reussies=[autre])


def test_les_epreuves_paient_autant():
	xp = {MONDE[p]["services"]["apport"]["offre"]["recompenses"]["xp"] for p in (G.GREGOIRE, G.HILAIRE)}
	assert xp == {800}  # barème de l'arc, docs/plan_paradis.md


def test_les_enigmes_se_resolvent_par_leur_solution():
	for eid in (G.E_FAMILLES, G.E_MUR):
		doc = MONDE[eid]
		assert enigmes.valider_enigme(doc) == []
		gauche, droite = ({x["id"] for x in doc["elements"][c]} for c in ("gauche", "droite"))
		paires = doc["solution"]["paires"]
		assert set(paires) == gauche and set(paires.values()) == droite


def test_la_necropole_exige_une_epreuve_puis_la_porte_le_mur_et_le_rang_s():
	assert not _ouvert(_perso(), G.NECROPOLE)
	for q in EPREUVES:
		assert _ouvert(_perso(reussies=[q]), G.NECROPOLE)
	for cite in (G.ROME, G.LUTECIA):
		assert _ouvert(_perso(enigmes_=[G.E_MUR], rangs={cite: "S"}), G.PORTE), cite
		assert not _ouvert(_perso(enigmes_=[G.E_MUR], rangs={cite: "A"}), G.PORTE), cite
		assert not _ouvert(_perso(rangs={cite: "S"}), G.PORTE), cite


def test_l_arene_ne_s_ouvre_que_pendant_les_jeux():
	actif = _perso(actives=[(G.Q_JEUX, {"type": "collect", "cible": G.PALME, "quantite": 1, "actuel": 0})])
	assert _ouvert(actif, G.ARENE)
	assert not _ouvert(_perso(), G.ARENE)
	assert not _ouvert(dict(actif, battle_maps_gagnees=[G.ARENE]), G.ARENE)


# ── Le tribunal ─────────────────────────────────────────────────────────────────

def test_chaque_archange_vaincu_ouvre_l_espace_suivant():
	victoires = []
	assert _ouvert(_perso(), G.PARVIS)
	for cle, suivant in zip(("gabriel", "raphael", "uriel", "michel"), (G.BALANCE, G.REGISTRES, G.ENVOI, G.TRONE)):
		assert not _ouvert(_perso(victoires=victoires), suivant)
		victoires.append(_salle(cle))
		assert _ouvert(_perso(victoires=victoires), suivant)


def test_les_archanges_combattent_en_personne_et_metatron_jamais():
	for cle, (sid, _e, pid, compo, *_r) in G.GARDIENS.items():
		assert compo[f"espece:{cle}"] == 1
		assert MONDE[pid]["services"]["acces"]["lieu"] == sid
	assert "acces" not in MONDE[G.METATRON]["services"]
	assert not any(G.METATRON.split(":")[1] in i for i in MONDE if i.startswith("espece:"))


def test_les_questions_aux_archanges_restent_ouvertes_apres_le_combat():
	for _s, _e, pid, *_r in G.GARDIENS.values():
		assert "questions" in _visibles(pid, "accueil") and "questions" in _visibles(pid, "retour")
		assert "assez" in _visibles(pid, "questions", flags={"acces_vaincu": False})
		assert "assez_retour" in _visibles(pid, "questions", flags={"acces_vaincu": True})


def test_milo_et_elise_ne_se_demandent_que_morts():
	assert not {"milo", "elise"} & _visibles(G.RAPHAEL, "questions")
	assert "milo" in _visibles(G.RAPHAEL, "questions", reussies=[G.CONVOI_LUTECIA])
	assert "elise" in _visibles(G.RAPHAEL, "questions", passages={G.COQ_DE_LUTECE: G.ELISE_MORTE_APRES})


def test_chaque_espace_se_traverse_de_l_entree_a_la_sortie():
	for lieu in CHEMIN:
		cells = G.H.grille_de(MONDE, lieu)["cells"]
		portes = [tuple(n["pos"]) for d in LOT if d.get("type") == "connection" for n in d["nodes"] if n["lieu"] == lieu]
		assert len(portes) == 2
		vues, file_ = {portes[0]}, deque([portes[0]])
		while file_:
			x, y = file_.popleft()
			for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
				if 0 <= b < len(cells) and 0 <= a < len(cells[0]) and cells[b][a] == 1 and (a, b) not in vues:
					vues.add((a, b))
					file_.append((a, b))
		assert portes[1] in vues, lieu


# ── La Voix, le livre, le choix ─────────────────────────────────────────────────

def test_chaque_raison_de_partir_a_son_ordre_et_sa_page():
	for raison in G.RAISONS:
		nom = raison or "aucune"
		assert {c for c in _visibles(G.METATRON, raison=raison) if c.startswith("lire_")} == {f"lire_{nom}"}
		assert {c for c in _visibles(G.PIERRE, raison=raison) if c.startswith("livre_")} == {f"livre_{nom}"}
		assert f"ordre_{nom}" in MONDE[G.METATRON]["dialogue"]["noeuds"] and nom in MONDE[G.PIERRE]["dialogue"]["noeuds"]


def test_le_choix_est_exclusif_et_sans_xp():
	offert = {"apport_offert": True}
	for pid, noeud, choix, q, autre in ((G.METATRON, "sentence", "sceller", G.Q_SCELLER, G.Q_REFUSER),
										(G.MICHEL_TRONE, "accueil", "offre", G.Q_REFUSER, G.Q_SCELLER)):
		offre = MONDE[pid]["services"]["apport"]["offre"]
		assert (offre["id"], offre["item"], offre["recompenses"]["xp"]) == (q, G.SCEAU, 0)
		assert choix in _visibles(pid, noeud, flags=offert)
		assert choix not in _visibles(pid, noeud, flags=offert, actives=[autre])
		assert choix not in _visibles(pid, noeud, flags=offert, reussies=[autre])


def test_sceller_ferme_l_issue_du_cocyte_et_elle_seule():
	assert _ouvert(_perso(), G.ISSUE) and _ouvert(_perso(reussies=[G.Q_REFUSER]), G.ISSUE)
	assert not _ouvert(_perso(reussies=[G.Q_SCELLER]), G.ISSUE)
	assert "sortie" in _visibles(G.LUCIFER) and "sortie_scellee" not in _visibles(G.LUCIFER)
	assert "sortie" not in _visibles(G.LUCIFER, reussies=[G.Q_SCELLER])
	assert "sortie_scellee" in _visibles(G.LUCIFER, reussies=[G.Q_SCELLER])
	issue = MONDE[G.LIEN_ISSUE]
	assert {n["lieu"] for n in issue["nodes"]} == {G.COCYTE, G.ISSUE}


def test_l_issue_reste_a_sens_unique():
	"""Du seuil, aucun bouton n'y redescend ; de l'issue, aucun ne ramène à la fosse."""
	for lid, dehors in ((G.LIEN_ISSUE, G.ISSUE), ("link:issue_dans_la_glace_to_seuil_de_l_hekla", G.SEUIL_HEKLA)):
		assert next(n for n in MONDE[lid]["nodes"] if n["lieu"] == dehors).get("bouton") is False


def test_refuser_ramene_michel_a_la_porte_a_chaque_montee():
	refuse = _perso(reussies=[G.Q_REFUSER], victoires=[_salle(c) for c in G.GARDIENS])
	assert G.MICHEL_CONTUMACE in _presents(refuse, G.PORTE)
	assert not _ouvert(refuse, G.PARVIS) and _ouvert(refuse, G.SALLE_CONTUMACE)
	assert G.MICHEL not in _presents(refuse, G.ENVOI) and G.MICHEL_TRONE not in _presents(refuse, G.TRONE)
	# Vaincu, il s'écarte ; ressorti puis revenu, on le retrouve (passage relevé à sa défaite).
	vainqueur = dict(refuse, passages={G.PORTE: 3}, battle_maps_gagnees=[G.SALLE_CONTUMACE])
	characters.noter_garde_levee(vainqueur, G.SALLE_CONTUMACE, G.PORTE)
	assert _ouvert(vainqueur, G.PARVIS) and not _ouvert(vainqueur, G.SALLE_CONTUMACE)
	revenu = dict(vainqueur, passages={G.PORTE: 4})
	assert not _ouvert(revenu, G.PARVIS) and G.MICHEL_CONTUMACE in _presents(revenu, G.PORTE)


def test_personne_ne_barre_la_porte_a_qui_n_a_pas_refuse():
	for perso in (_perso(), _perso(reussies=[G.Q_SCELLER])):
		assert G.MICHEL_CONTUMACE not in _presents(perso, G.PORTE)
		assert _ouvert(perso, G.PARVIS)


def test_pierre_ne_donne_la_preuve_qu_une_fois_le_choix_fait():
	flags = {"don_recu": False}
	donne = {"feuillet_scelle", "feuillet_refuse"}
	assert not donne & _visibles(G.PIERRE, actives=[G.Q_SOMMET], flags=flags)
	for q in (G.Q_SCELLER, G.Q_REFUSER):
		assert len(donne & _visibles(G.PIERRE, actives=[G.Q_SOMMET], reussies=[q], flags=flags)) == 1


def test_le_livre_de_pierre_n_a_pas_de_ligne_pour_la_voix():
	assert not {"ligne", "ligne_refus"} & _visibles(G.PIERRE)
	assert "ligne" in _visibles(G.PIERRE, reussies=[G.Q_SCELLER])
	assert "ligne_refus" in _visibles(G.PIERRE, reussies=[G.Q_REFUSER])


def test_aelis_n_attend_le_recit_qu_apres_l_epreuve():
	offert = {"apport_offert": True}
	offres = {"offre_jeux", "offre_marozia"}
	assert not offres & _visibles(G.AELIS_ROME, flags=offert)
	for q in EPREUVES:
		assert len(offres & _visibles(G.AELIS_ROME, flags=offert, reussies=[q])) == 1
	offre = MONDE[G.AELIS_ROME]["services"]["apport"]["offre"]
	assert (offre["item"], offre["recompenses"]["xp"]) == (G.PAGE_BLANCHE, 1600)  # docs/plan_paradis.md


def test_l_aventurier_est_vouvoye_en_haut_et_aelis_vouvoie():
	for pid in (G.AELIS_ROME, G.METATRON, G.PIERRE, G.GABRIEL, G.RAPHAEL, G.URIEL, G.MICHEL, G.GREGOIRE, G.MAROZIA):
		for t in _textes(MONDE[pid]):
			assert not re.search(r"(?<!avez )\b(tu|toi|tes|ton|ta)\b", t), (pid, t)


# ── Influence ───────────────────────────────────────────────────────────────────

def test_marozia_et_petronille_s_opposent():
	for pid, autre in ((G.MAROZIA, G.PETRONILLE), (G.PETRONILLE, G.MAROZIA)):
		bloc = MONDE[pid]["influence"]
		assert influence.fautes_personnalite(MONDE[pid]) == []
		assert bloc["cite"] == G.ROME and bloc["intermediaire"] != pid
		assert autre in {(o.get("perdant") or {}).get("personnalite") for o in bloc["offres"]}
		depart = MONDE[bloc["intermediaire"]]["dialogue"]["noeuds"]["accueil"]["choix"]
		assert [c["influence"] for c in depart if c.get("influence")] == [pid]


# ── Images ──────────────────────────────────────────────────────────────────────

def test_chaque_image_a_son_repli_au_depot():
	assert G.fautes_images(LOT) == []


def test_les_grilles_font_la_taille_d_une_carte():
	for lieu in (*[s for s, *_r in G.GARDIENS.values()], G.ARENE, G.SALLE_CONTUMACE):
		cells = MONDE[lieu]["cells"]
		assert len(cells) == G.H.H_CARTE and {len(r) for r in cells} == {G.H.L_CARTE}, lieu


# ── Échos du Colisée (dev/gen_echos_du_colisee.py) ──────────────────────────────

def test_raphael_reconnait_la_voie_prise_a_rome():
	assert not {"sang", "encre"} & _visibles(G.RAPHAEL, "questions")
	assert {"sang", "encre"} & _visibles(G.RAPHAEL, "questions", reussies=[G.Q_JEUX]) == {"sang"}
	assert {"sang", "encre"} & _visibles(G.RAPHAEL, "questions", reussies=[G.Q_MAROZIA]) == {"encre"}


def test_spiculus_reconnait_le_silence_et_les_loges_ne_se_taisent_qu_au_refus():
	silences = {"silence_scelle", "silence_refuse"}
	for avant in ([], [G.Q_JEUX], [G.Q_MAROZIA]):  # pas encore monté : rien ne trahit la suite
		assert not (silences | {"muettes"}) & _visibles(G.SPICULUS, reussies=avant)
	for voie in EPREUVES:  # ouvert aux deux voies, une seule réplique à la fois
		assert (silences | {"muettes"}) & _visibles(G.SPICULUS, reussies=[voie, G.Q_SCELLER]) == {"silence_scelle"}
		assert (silences | {"muettes"}) & _visibles(G.SPICULUS, reussies=[voie, G.Q_REFUSER]) == {"silence_refuse", "muettes"}


def test_les_echos_ne_touchent_que_leurs_choix_et_se_rejouent():
	E = _gen("gen_echos_du_colisee")
	docs = {d["_id"]: d for d in E.generer(BASE)}
	assert {d["_id"]: d for d in E.generer({**BASE, **docs})} == docs
	for pid, (depart, choix, noeuds) in E.ECHOS.items():
		avant, apres = (json.loads(json.dumps(G.sans_rev(d))) for d in (BASE[pid], docs[pid]))
		for d in (avant, apres):
			arbre = d["dialogue"]["noeuds"]
			arbre[depart]["choix"] = [c for c in arbre[depart]["choix"] if c["id"] not in choix]
			for n in noeuds:
				arbre.pop(n, None)
		assert avant == apres
