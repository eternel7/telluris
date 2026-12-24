# tests/test_quetes_d_yggdrasil.py
# L'arc d'Yggdrasil (dev/gen_quetes_d_yggdrasil.py) : offrande au puits, trois branches libres et leurs gardiens, trois
# récits, trône où l'on ne se bat pas, choix exclusif au puits d'Urd, copeau jamais perdu, retour auprès d'Aélis.
# Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20) — jamais sur le fichier à importer.

import glob
import importlib.util
import copy
import json
import os
import re
from collections import deque

import pytest

from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree
from utils import acces, calendrier, enigmes, lint_dialogues, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen("gen_quetes_d_yggdrasil")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Rangs INJECTÉS (la mesure réelle remplace `db.config.get_doc` dans tout le process) : la valeur n'importe pas ici.
RANGS = {"espece:" + s: "B" for s in G.M.NOUVELLES}

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE, lambda docs: RANGS)
	DOCS = VueGeneree(BASE, LOT)
	MONDE = {**BASE, **{d["_id"]: d for d in LOT}}

BRANCHES = {"thrymr": (G.COL, G.HALLE), "garm": (G.RIVE, G.PONT), "heimdall": (G.BIFROST, G.COUR)}
CHOIX = (G.Q_GRAVER, G.Q_VIERGE)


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
	assert nommees <= set(G.QUETES) | set(G.QUETES_CITEES)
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


def test_rejouer_le_paradis_ne_defait_pas_celui_ci():
	"""Aélis (Rome) et Métatron sont écrits par le générateur du Paradis, Saint-Ange par les deux."""
	relu = _relu()
	paradis = _gen("gen_quetes_du_paradis")
	for d in paradis.generer(relu, lambda docs: {"espece:" + s: "B" for s in (*G.P.M.NOUVELLES, *G.H.M.NOUVELLES)}):
		if d["_id"] in G.RELUS:
			# Les images définitives peuvent n'être pas encore importées : posées des deux côtés.
			assert [d] == paradis.images_a_jour([copy.deepcopy(G.sans_rev(relu[d["_id"]]))]), d["_id"]


def test_aucun_texte_ne_livre_ce_qui_doit_rester_tu():
	"""Auteur, 22/12 : ni l'hénochien ni son auteur ne sont nommés ; les masques d'Odin ne se livrent pas entre eux."""
	for d in LOT:
		if d.get("type") == "pnj" or d["_id"].startswith(("enigme:", "item:", "lieu:")):
			assert not re.search(r"h[ée]noch", json.dumps(d, ensure_ascii=False), re.I), d["_id"]
	masques = {"Gangleri", "Gagnráðr", "Vegtam", "Grímnir", "Odin"}
	for pid, nom in ((G.GANGLERI, "Gangleri"), (G.GAGNRADR, "Gagnráðr"), (G.VEGTAM, "Vegtam"), (G.GRIMNIR, "Grímnir"), (G.ODIN, "Odin")):
		assert not [m for m in masques - {nom} for texte in _textes(MONDE[pid]) if m in texte], pid


def test_aucune_scene_coupee():
	assert lint_dialogues.scenes_coupees(LOT) == []


# ── Uppsala : l'offrande ────────────────────────────────────────────────────────

def test_l_eau_s_ouvre_a_une_offrande_puis_pour_toujours():
	assert not _ouvert(_perso(reussies=[G.Q_SOMMET]), G.PIED)
	for galet in G.GALETS.values():
		assert _ouvert(_perso(reussies=[G.Q_SOMMET], inventaire=[galet]), G.PIED)
		assert not _ouvert(_perso(inventaire=[galet]), G.PIED)
	assert _ouvert(dict(_perso(reussies=[G.Q_SOMMET], passages={G.PIED: 1}), lieux_visites=[G.PIED]), G.PIED)


def test_chaque_offrande_se_paie_de_l_objet_seul():
	for offert, galet in G.GALETS.items():
		article = pnj.article_en_vente(MONDE[G.THORA], galet)
		assert (article["trophee"], article["cout_cuivre"]) == (offert, 0)
		assert offert in MONDE


def test_la_gardienne_ne_parle_d_offrande_qu_apres_le_sommet_et_avant_le_passage():
	assert "offrande" not in _visibles(G.THORA)
	assert "offrande" in _visibles(G.THORA, reussies=[G.Q_SOMMET])
	apres = _visibles(G.THORA, reussies=[G.Q_SOMMET], passages={G.PIED: 1})
	assert "offrande" not in apres and "rendu" in apres
	assert "quatrieme" in _visibles(G.THORA, reussies=[G.Q_SOMMET, G.Q_ARBRE], passages={G.PIED: 1})


def test_le_grand_blot_est_un_evenement_lisible():
	assert calendrier.fautes_event(MONDE[G.BLOT]) == []


def test_une_seule_aelis_a_la_fois():
	lieux = {G.SAINT_ANGE: G.AELIS_ROME, G.ENCLOS: G.AELIS_UPPSALA}
	visites = ([], [G.ENCLOS], [G.ENCLOS, G.PIED])
	attendu = (G.SAINT_ANGE, G.ENCLOS, None)
	for v, ou in zip(visites, attendu):
		perso = dict(_perso(reussies=[G.Q_DESCENTE, G.Q_SOMMET], passages={i: 1 for i in v}), lieux_visites=list(v))
		ici = {lid for lid, pid in lieux.items() if pid in _presents(perso, lid)}
		# Avant la première visite de l'enclos, les deux entrées tiennent : l'enclos n'est pas encore vu.
		assert (ou in ici if ou else not ici), (v, ici)


# ── Les trois branches ──────────────────────────────────────────────────────────

def test_les_branches_sont_libres_et_gardees_a_la_meme_force():
	for cle, (espace, suivant) in BRANCHES.items():
		assert _ouvert(_perso(), espace)
		assert not _ouvert(_perso(), suivant)
		assert _ouvert(_perso(victoires=[_salle(cle)]), suivant)
		assert cle in G.M.NOUVELLES
	assert len({G.GARDIENS[c][4:6] for c in BRANCHES}) == 1


def test_les_etres_qui_parlent_ne_se_combattent_pas():
	especes = {e for g in G.GARDIENS.values() for e in g[3]}
	assert not especes & {"espece:odin", "espece:urd", "espece:verdandi", "espece:skuld", "espece:vafthrudnir"}
	assert not (MONDE[G.ODIN].get("services") or {})


def test_modgudr_laisse_passer_quel_que_soit_le_passe():
	"""Chaque passé possible trouve au moins une réponse qui ouvre le pont."""
	for paroles in ([], [G.Q_PAROLE]):
		for choix in ([G.Q_SCELLER], [G.Q_REFUSER]):
			vus = _visibles(G.MODGUD, "pourquoi", reussies=paroles + choix)
			assert vus & {"ecoute", "dette"} and vus & {"scelle", "refuse"}
	assert not _ouvert(_perso(victoires=[_salle("garm")]), G.TERTRE)
	assert _ouvert(_perso(inventaire=[G.CLOU]), G.TERTRE)


def test_le_clou_perdu_se_redemande():
	assert "passer" in _visibles(G.MODGUD, flags={"don_recu": False})
	assert "clou" in _visibles(G.MODGUD, flags={"don_recu": False}, passages={G.TERTRE: 1})


def test_les_enigmes_se_resolvent_par_leur_solution():
	for eid in (G.E_JOUTE, G.E_RECITS):
		assert enigmes.valider_enigme(MONDE[eid]) == []


def test_le_trone_demande_les_trois_recits():
	recits = MONDE[G.E_RECITS]["conditions"]
	assert not _ok(_perso(enigmes_=[G.E_JOUTE]), recits)
	assert _ok(dict(_perso(enigmes_=[G.E_JOUTE], passages={G.TERTRE: 1}), lieux_visites=[G.TERTRE]), recits)
	assert MONDE[G.E_RECITS]["lieux"] == [G.COUR]        # le troisième récit : il faut y être
	assert not _ouvert(_perso(), G.HLID)
	assert _ouvert(_perso(enigmes_=[G.E_RECITS]), G.HLID)


def test_le_vieil_homme_quitte_les_branches_une_fois_le_trone_vu():
	for lid, pid in ((G.HALLE, G.GAGNRADR), (G.PONT, G.VEGTAM), (G.COUR, G.GRIMNIR)):
		assert pid in _presents(_perso(), lid)
		assert pid not in _presents(dict(_perso(passages={G.HLID: 1}), lieux_visites=[G.HLID]), lid)


def test_odin_cite_les_reponses_donnees_mot_pour_mot():
	masques = {"mere": (G.GANGLERI, "question_mere"), "epreuve": (G.GAGNRADR, "question"), "issue": (G.VEGTAM, "question")}
	noeuds = MONDE[G.ODIN]["dialogue"]["noeuds"]
	for sujet, (pid, noeud) in masques.items():
		dits = {c["label"].strip("« »") for c in MONDE[pid]["dialogue"]["noeuds"][noeud]["choix"] if c["id"].startswith("rep_")}
		assert dits == {mots for _q, _oui, mots in G.REPONSES[sujet]}
		for i, (_q, _oui, mots) in enumerate(G.REPONSES[sujet]):
			assert mots in noeuds[f"{sujet}_{i}"]["texte"]


def test_chaque_espace_se_traverse_de_l_entree_a_la_sortie():
	for lid, portes in G.PORTES.items():
		if "sortie" not in portes:
			continue
		cells = G.H.grille_de(MONDE, lid)["cells"]
		vues, file_ = {portes["entree"]}, deque([portes["entree"]])
		while file_:
			x, y = file_.popleft()
			for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
				if 0 <= b < len(cells) and 0 <= a < len(cells[0]) and cells[b][a] == 1 and (a, b) not in vues:
					vues.add((a, b))
					file_.append((a, b))
		assert portes["sortie"] in vues, lid


def test_nidhoggr_et_ratatosk_restent_facultatifs():
	barrieres = json.dumps([MONDE[l].get("acces") for l in (G.HALLE, G.PONT, G.TERTRE, G.COUR, G.HLID, G.PUITS)])
	assert _salle("nidhoggr") not in barrieres and G.Q_TRONC not in barrieres


def test_le_message_se_livre_sans_combat():
	assert "message" in _visibles(G.NIDHOGGR, actives=[G.Q_TRONC], flags={"don_recu": False})
	assert "message" not in _visibles(G.NIDHOGGR, flags={"don_recu": False})


# ── Le puits d'Urd ──────────────────────────────────────────────────────────────

def test_le_puits_ne_s_ouvre_qu_apres_le_trone():
	assert not _ouvert(_perso(enigmes_=[G.E_RECITS]), G.PUITS)
	assert _ouvert(dict(_perso(passages={G.HLID: 1}), lieux_visites=[G.HLID]), G.PUITS)


def test_chaque_raison_de_partir_a_son_village_et_ses_lignes():
	for raison in G.RAISONS:
		nom = raison or "aucune"
		assert {c for c in _visibles(G.URD, raison=raison) if c.startswith("moi_")} == {f"moi_{nom}"}
		lignes = {c for c in _visibles(G.SKULD, "accepte", raison=raison, flags={"apport_possible": True}) if c.startswith("ligne_")}
		assert lignes == {f"ligne_{nom}_{i}" for i in range(len(G.LIGNES[raison]))}


def test_le_choix_est_exclusif_et_sans_xp():
	offert = {"apport_offert": True, "don_recu": True}
	for pid, choix, q, autre in ((G.SKULD, "graver", G.Q_GRAVER, G.Q_VIERGE), (G.URD, "laisser", G.Q_VIERGE, G.Q_GRAVER)):
		assert choix in _visibles(pid, flags=offert)
		assert choix not in _visibles(pid, flags=offert, reussies=[autre])
		assert not (MONDE[pid]["services"]["apport"]["offre"].get("recompenses") or {}).get("xp")


def test_accepter_l_un_n_enferme_pas():
	"""Une fois la ligne acceptée, on peut encore poser le couteau et revenir ; la remise passe par le bon PNJ."""
	possible = {"apport_possible": True, "don_recu": True}
	assert "ligne" in _visibles(G.SKULD, actives=[G.Q_GRAVER], flags=possible)
	assert "remettre" in _visibles(G.URD, actives=[G.Q_VIERGE], flags=possible)
	assert "remettre" not in _visibles(G.URD, actives=[G.Q_GRAVER], flags=possible)


def test_le_copeau_ne_se_donne_qu_apres_le_choix_et_se_redemande():
	vus = lambda **k: {c for c in _visibles(G.VERDANDI, **k) if c.startswith("copeau_")}  # noqa: E731
	assert vus(flags={"don_recu": False}) == set()
	for q in CHOIX:
		assert len(vus(reussies=[q], flags={"don_recu": False})) == 1
	assert MONDE[G.AELIS_ARBRE]["services"]["apport"]["offre"]["item"] == G.COPEAU
	assert not MONDE[G.VERDANDI]["services"]["don"].get("une_fois")


def test_ce_que_le_joueur_a_vu_se_reconnait_dans_les_signes():
	assert _visibles(G.URD, "main") & {"signes_vestiges", "signes_jumieges"} == set()
	assert "signes_vestiges" in _visibles(G.URD, "main", reussies=[G.Q_VESTIGES])


# ── Avant, pendant, après ───────────────────────────────────────────────────────

def test_le_monde_garde_la_trace_du_choix():
	for q, choix in ((G.Q_GRAVER, {G.URD: "apres_gravee", G.SKULD: "apres_gravee", G.ODIN: "gravee"}),
					 (G.Q_VIERGE, {G.URD: "apres_vierge", G.SKULD: "apres_vierge", G.ODIN: "vierge"})):
		for pid, c in choix.items():
			assert c not in _visibles(pid) and c in _visibles(pid, reussies=[q]), (pid, c)
	noeuds = {G.Q_GRAVER: "gravee", G.Q_VIERGE: "vierge"}
	for q, c in noeuds.items():
		assert _visibles(G.AELIS_ARBRE, "remis", reussies=[q]) == {c}


def test_aelis_avant_pendant_apres():
	assert "offre" in _visibles(G.AELIS_ARBRE, flags={"apport_offert": True})
	pendant = _visibles(G.AELIS_ARBRE, actives=[G.Q_ARBRE], flags={"apport_en_cours": True, "apport_possible": False})
	assert "rappel" in pendant and "remettre" not in pendant and "main" not in pendant
	assert {"main", "apres"} <= _visibles(G.AELIS_ARBRE, reussies=[G.Q_ARBRE])
	assert "grigori_bois" in _visibles(G.MAELYS, reussies=[G.Q_ARBRE]) and "grigori_bois" not in _visibles(G.MAELYS)


def test_la_quatrieme_ecriture_reste_sans_auteur():
	"""Trois théories (Aélis, Maëlys, Þóra), aucune ne nomme les mêmes gens ; les sœurs n'en donnent aucune."""
	n = lambda pid, k: MONDE[pid]["dialogue"]["noeuds"][k]["texte"]  # noqa: E731
	assert "Veilleurs" in n(G.AELIS_ARBRE, "main") and "recopie" in n(G.MAELYS, "grigori_bois") and "quatre" in n(G.THORA, "quatrieme")
	assert not any("Veilleur" in t for pid in (G.URD, G.VERDANDI, G.SKULD) for t in _textes(MONDE[pid]))


# ── Images et grilles ───────────────────────────────────────────────────────────

def test_chaque_image_a_son_repli_au_depot():
	assert G.P.fautes_images(LOT) == []


def test_les_grilles_font_la_taille_d_une_carte():
	for espace, (_image, grille, _x) in G.ESPACES.items():
		cells = grille()
		assert (len(cells), {len(r) for r in cells}) == (17, {30}), espace       # format des cartes de combat
