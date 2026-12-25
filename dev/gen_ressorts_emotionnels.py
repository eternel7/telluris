#!/usr/bin/env python
# dev/gen_ressorts_emotionnels.py
# Cinq moments (docs/roadmap.md § 12 ter, arbitrages du 25/12/2026) : Églantine à Auxerre, Colombe et Marjolaine à Lutècia,
# Pasquino à Rome, Aélis au pied de l'arbre, Élise à la seconde visite des Limbes.
#   · tous les textes : dev/ressorts_emotionnels_textes.py
# ⚠️ Les docs en base sont RELUS du dump et seulement augmentés : ce que le lot y pose porte le préfixe `re_`, retiré puis
# reposé à chaque passage (rejeu sans effet). ⚠️ Colombe quitte le tenancier générique pour un doc à elle, RECOPIÉ de
# `pnj:marchand_maison_des_conserves` : une retouche du générique ne lui arrive qu'en rejouant ce script.
# Usage : python dev/gen_ressorts_emotionnels.py [jsons/telluris-dump-….json] → jsons/ressorts_emotionnels_a_importer.json

import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_quetes_du_paradis as G  # noqa: E402
import ressorts_emotionnels_textes as T  # noqa: E402
from utils import acces, enigmes, lint_dialogues  # noqa: E402

SORTIE = os.path.join(G.RACINE, "jsons", "ressorts_emotionnels_a_importer.json")
PREFIXE = "re_"

EGLANTINE, CHEFFE, GUET = "pnj:eglantine", "pnj:eglantine_des_moineaux", "pnj:eglantine_sous_le_porche"
COLOMBE, MARJOLAINE, PASQUINO = "pnj:colombe_mercier", "pnj:marjolaine_apprentie_d_elise", "pnj:pasquino_guide_du_pape"
HERSENDE = "pnj:hersende_de_courson"
OTHON, JUNIA, GREGOIRE = "pnj:othon_sergent_de_saint_ange", "pnj:junia_gardienne_des_oies", "pnj:pape_gregoire"
LIVILLA = "pnj:livilla_sept_affaires"
AELIS, ELISE = "pnj:aelis_de_montfaucon_pied_de_l_arbre", "pnj:ombre_d_elise"
CONSERVES_GENERIQUE = "pnj:marchand_maison_des_conserves"
PIED_DE_L_ARBRE = "lieu:pied_de_l_arbre"
P_ENFANT, P_CHEFFE, P_BORGNE = "enfant_elfe_f_auxerre01.webp", "cheffe_de_bande_elfe_f_auxerre01.webp", "cheffe_de_bande_elfe_f_auxerre_borgne01.webp"
P_GUIDE, P_APPRENTIE = "pasquino_felin_m_rome01.webp", "apprentie_herboriste_humaine_f_lutecia01.webp"
P_AELIS = "architecte_Aélis_de_Montfaucon_pied_de_l_arbre01.webp"
LIEN_COUR = "link:auxerre_to_la_cour_des_moineaux"

PORTE_COUR = (43, 35)      # ruelle au pied du rempart sud
# Rues entre la Guilde, le temple et la cathédrale : là où l'on croise Églantine.
RUES = [(x, y) for y, xs in {20: (32, 33, 38, 39, 40), 21: (31, 32, *range(34, 40)), 22: (27, 28, 36, 37, 38)}.items() for x in xs]
PRIS_S = 2400              # une nuit de Telluris (40 min réelles) : plus de tentative cette nuit-là
PERTE_AUXERRE, REFUS, DON = -5, -2, 1


def copie(x):
	return json.loads(json.dumps(x))


def _p(nom):
	return PREFIXE + nom


def _choix(id_, label, vers=None, si=None, **kw):
	return G.choix(_p(id_), label, vers, **({"condition": copie(si)} if si else {}), **kw)


# ─── Écrire dans un arbre du dump ─────────────────────────────────────────────────────────
def nettoyer(doc):
	"""Le doc sans rien de ce que le lot y pose, que le dump le contienne déjà ou non."""
	arbre = doc["dialogue"]["noeuds"]
	for n in [n for n in arbre if n.startswith(PREFIXE)]:
		del arbre[n]
	for n in arbre.values():
		n["choix"] = [c for c in n["choix"] if not c["id"].startswith(PREFIXE)]
	services = doc.get("services") or {}
	for s in [s for s, conf in services.items() if any(str(n).startswith(PREFIXE) for n in (conf.get("noeuds") or {}).values())]:
		del services[s]
	if "services" in doc and not services:
		del doc["services"]
	return doc


def inserer(arbre, nid, *choix):
	arbre[nid]["choix"][-1:-1] = choix


def poser(arbre, s, parent="accueil", vers="accueil"):
	inserer(arbre, parent, _choix(s["id"], s["label"], _p(s["id"]), s["si"]))
	noeuds_de(arbre, s, vers)


def noeuds_de(arbre, s, vers):
	nid = _p(s["id"])
	assert nid not in arbre, f"nœud posé deux fois : {nid}"
	arbre[nid] = G.noeud(s["texte"], *[_choix(x["id"], x["label"], _p(x["id"]), x["si"]) for x in s["suites"]], G.ok(vers))
	for x in s["suites"]:
		noeuds_de(arbre, x, vers)


def arbre_neuf(textes):
	return {nid: G.noeud(texte, *copie(choix)) for nid, (texte, choix) in textes.items()}


# ─── Auxerre ──────────────────────────────────────────────────────────────────────────────
def equiper_hersende(doc):
	arbre, propose, ou = doc["dialogue"]["noeuds"], _p("propose"), _p("ou")
	ratee = {"quete_echouee": {"id": T.Q_RECHERCHE}}
	accepter = lambda: _choix("accepter", "« J'y vais. »", None, {"escorte_offerte": True}, action={"service": "escorte", "op": "accepter"})  # noqa: E731
	refuser = lambda: _choix("refuser", "« Je ne peux pas. »", _p("refus"))  # noqa: E731
	inserer(arbre, "accueil",
			_choix("offre", "« Ces noms, sur la tuile ? »", propose, {"escorte_offerte": True, "quete_echouee": {"id": T.Q_RECHERCHE, "attendu": False}}),
			_choix("offre_encore", "« Encore ce nom, sur la tuile ? »", _p("repropose"), {"escorte_offerte": True, **ratee}),
			_choix("relance", "« Pour Églantine… »", _p("relance"), {"escorte_en_cours": True}),
			_choix("merci", "« Et la petite ? »", _p("merci"), {**T.APRES, "quete_retard": T.fait(T.Q_RECHERCHE, False)}),
			_choix("tard", "« Et la petite ? »", _p("tard"), {**T.APRES, "quete_retard": T.fait(T.Q_RECHERCHE)}))
	for nid, texte in ((propose, T.HERSENDE_PROPOSE), (_p("repropose"), T.HERSENDE_REPROPOSE)):
		arbre[nid] = G.noeud(texte, _choix("ou", "« Où, exactement ? »", ou), accepter(), refuser())
	arbre[ou] = G.noeud(T.HERSENDE_OU, accepter(), refuser())
	arbre[_p("refus")] = G.noeud(T.HERSENDE_REFUS, G.ok())
	arbre[_p("accepte")] = G.noeud(T.HERSENDE_ACCEPTE, G.choix("fin", "(Descendre les marches.)", "fin"))
	for nid, texte in (("relance", T.HERSENDE_RELANCE), ("merci", T.HERSENDE_MERCI), ("tard", T.HERSENDE_TARD)):
		arbre[_p(nid)] = G.noeud(texte, G.ok())
	offre = copie(T.RECHERCHE)
	offre["proteges"][0]["image"] = P_ENFANT
	doc.setdefault("services", {})["escorte"] = {"offre": offre, "noeuds": {"accepte": _p("accepte")}}


def cheffe():
	d = G.V.pnj_doc(CHEFFE, "Églantine", "elfe", "Cheffe des Moineaux, une bande d'enfants des rues d'Auxerre. Elle vient du village de l'aventurier.",
					P_CHEFFE, arbre_neuf(T.CHEFFE), vocation="voleur")
	n = d["dialogue"]["noeuds"]
	for nid, delta in (("donne", DON), ("refus", REFUS)):   # versé à chaque fois : le nœud se rouvre lui-même
		n[nid].update(relation={"delta": delta, "lieu": T.COUR}, relation_reinit=[nid])
	d["dialogue"]["departs"] = [
		{"condition": copie(T.CAISSE_RATEE), "noeud": "borgne"},
		{"condition": copie({**T.CAISSE_FAITE, **T.TIEDE}), "noeud": "demande"},
		{"condition": copie(T.CAISSE_FAITE), "noeud": "demande_froide"}]
	d["services"] = {
		"apport": {"offre": copie(T.CAISSE), "noeuds": {"accepte": "accepte", "partiel": "rappel", "remis": "remis"}},
		"rachat": {"articles": [{"item": T.CRISTAL, "cout_cuivre": 1}], "noeuds": {"fait": "donne", "sans_objet": "rien"}}}
	return d


def _jet(cle, stat, difficulte, succes, echec, label="(Continuer : entrer par effraction, pour voler.)"):
	return G.choix(cle, label, None, jet={"stat": stat, "difficulte": difficulte, "succes": succes, "echec": echec, "retenter_apres": PRIS_S})


def guet():
	"""Le vol : une confirmation avant chaque jet, la Chance épargne les deux derniers, une seule réussite par personnage."""
	renoncer = G.choix("renoncer", "(Renoncer, et ressortir.)", "fin")
	n = {"accueil": G.noeud(T.VOL_INTRO,
		G.choix("entrer", "(Entrer par effraction, pour voler les Paladins.)", None, condition={"don_recu": False},
				jet={"stat": "Ag", "difficulte": T.VOL_ENTRER, "succes": T.VOL[0][0], "echec": "pris", "retenter_apres": PRIS_S}),
		G.choix("deja", "« C'est fait. »", "dehors", condition={"don_recu": True}),
		G.choix("fin", "« Pas ce soir. »", "fin"))}
	suites = [c for c, *_ in T.VOL[1:]] + [T.VOL_CHANCE[0]]
	for (cle, texte, diff), vers in zip(T.VOL, suites):
		n[cle] = G.noeud(texte, _jet("continuer", "Ag", diff, vers, "pris"), renoncer)
	cle, texte, diff = T.VOL_CHANCE
	n[cle] = G.noeud(texte, _jet("continuer", "Ch", diff, "tas", T.VOL_REVEIL[0][0], "(Rester, une main dans la paille.)"), renoncer)
	for (cle, texte, diff), vers in zip(T.VOL_REVEIL, (T.VOL_REVEIL[1][0], "tas")):
		n[cle] = G.noeud(texte, _jet("continuer", "Ag", diff, vers, "pris"))
	n["tas"] = G.noeud(T.VOL_TAS, G.choix("prendre", "(Prendre vingt cristaux.)", None, action={"service": "don"}), G.choix("laisser", "(Reposer la paille, et ressortir.)", "fin"))
	n["fait"] = G.noeud(T.VOL_FAIT, G.choix("sortir", "(Quitter le parvis.)", "fin", deplacer=T.AUXERRE))
	n["charge"] = G.noeud(T.VOL_CHARGE, G.choix("fin", "(Ressortir.)", "fin"))
	n["pris"] = {**G.noeud(T.VOL_PRIS, G.choix("sortir", "(S'éloigner.)", "fin", deplacer=T.AUXERRE)),
				 "delai_min": PRIS_S, "relation": {"delta": PERTE_AUXERRE, "lieu": T.AUXERRE}, "relation_reinit": ["pris"]}
	n["attente"] = G.noeud(T.VOL_ATTENTE, G.choix("fin", "(Passer.)", "fin"))
	n["dehors"] = G.noeud(T.VOL_DEHORS, G.choix("fin", "(Filer.)", "fin"))
	d = G.V.pnj_doc(GUET, "Églantine", "elfe", "Églantine, le col remonté, qui se confond avec la pierre du porche.", P_CHEFFE, n, vocation="voleur")
	d["dialogue"]["noeud_attente"] = "attente"
	d["services"] = {"don": {"item": T.CRISTAL, "quantite": T.CRISTAUX, "cout_cuivre": 0, "une_fois": True,
							 "noeuds": {"fait": "fait", "sans_fonds": "fait", "trop_charge": "charge"}}}
	return d


def _caisse(attendu=True):
	return {"quete_active": {"types": ["collect"], "cible": T.CRISTAL, "giver_categorie": "cour_des_miracles", **({} if attendu else {"attendu": False})}}


NUIT_DE_CAISSE_NON = {"ou": [{"periode": "jour"}, _caisse(False)]}


def la_cour():
	recherche = {"quete_reussie": T.fait(T.Q_RECHERCHE)}
	entree = lambda portrait, desc, *si: G.H.entree_pnj(CHEFFE, "Églantine", portrait, desc, list(si))  # noqa: E731
	return G.lieu(T.COUR, "La cour des Moineaux",
		"Une cour sans toit au pied du rempart. Des enfants y dorment contre le mur de la forge voisine, qui reste tiède jusqu'au matin.",
		"cour_des_miracles", parent=T.AUXERRE, image="cour_des_moineaux_auxerre01.webp", images_nuit=["cour_des_moineaux_auxerre01_nuit01.webp"],
		acces=G.barriere("Une planche en travers, et derrière, des chuchotements. Personne ne vous ouvre.", recherche,
						 {"ou": [{"rang_min": {"cite": c, "rang": "C"}} for c in (T.AUXERRE, "lieu:lutecia")]}),
		pnj=[entree(P_CHEFFE, "Une elfe rousse assise sur un tonneau, une fleur sèche au col.", {"quete_echouee": T.fait(T.Q_CAISSE, False)}, copie(NUIT_DE_CAISSE_NON)),
			 entree(P_BORGNE, "Une elfe rousse, debout, un bandeau sur l'œil.", {"quete_echouee": T.fait(T.Q_CAISSE)})])


# ─── Rome ─────────────────────────────────────────────────────────────────────────────────
def trois_affaires():
	"""« Au moins AFFAIRES_MIN des sept affaires » sans opérateur de compte : toute poignée de (7 − MIN + 1) affaires
	en contient une réussie. Un `ou` ne tient pas de ET ; les clauses, elles, s'additionnent."""
	taille = len(T.AFFAIRES) - T.AFFAIRES_MIN + 1
	return [{"ou": [{"quete_reussie": {"id": q}} for q in groupe]} for groupe in itertools.combinations(T.AFFAIRES, taille)]


def poser_issue(doc, spec):
	"""Une des trois issues, chez un PNJ qui n'avait pas d'apport : accepter puis remettre dans la foulée."""
	arbre, act = doc["dialogue"]["noeuds"], lambda op: {"service": "apport", "op": op}
	inserer(arbre, "accueil",
			_choix("page", spec["label"], _p("propose"), {**T.PAGE_LIBRE, "quete_active": _sans_promesse(spec["q"]), "apport_offert": True}),
			_choix("rappel", spec["rappel_label"], _p("rappel"), {"apport_en_cours": True, "apport_possible": False}),
			_choix("remettre", spec["remettre"], None, {"apport_possible": True}, action=act("remettre")),
			_choix("apres", spec["apres_label"], _p("apres"), {"quete_reussie": T.fait(spec["q"])}))
	arbre[_p("propose")] = G.noeud(spec["propose"], _choix("accepter", spec["accepter"], None, {"apport_offert": True}, action=act("accepter")),
								   _choix("refuser", spec["refuser"], "accueil"))
	arbre[_p("accepte")] = G.noeud(spec["accepte"], _choix("remettre", spec["remettre"], None, {"apport_possible": True}, action=act("remettre")),
								   G.choix("fin", "(Prendre congé.)", "fin"))
	for nid in ("rappel", "remis", "apres"):
		arbre[_p(nid)] = G.noeud(spec[nid], G.ok())
	doc.setdefault("services", {})["apport"] = {"offre": offre_page(spec), "noeuds": {x: _p(y) for x, y in
												(("accepte", "accepte"), ("partiel", "rappel"), ("remis", "remis"))}}


def _sans_promesse(q):
	"""Une promesse à la fois : aucune des deux autres issues n'est en cours."""
	return [T.fait(x, False) for x in T.ISSUES_GUIDE if x != q]


def offre_page(spec):
	return {"id": spec["q"], "titre": spec["titre"], "description": spec["description"], "item": T.PAGE, "quantite": 1, "unique": True,
			"rang": "S", "recompenses": dict(spec["recompenses"])}


def pasquino():
	d = G.V.pnj_doc(PASQUINO, "Pasquino", "felin", "Le guide que le pape donne aux étrangers. Il ouvre dans Rome des portes qu'on ne voit pas, et n'entre jamais au Colisée.",
					P_GUIDE, arbre_neuf(T.PASQUINO), vocation="voleur")
	n = d["dialogue"]["noeuds"]
	for c in n["registre"]["choix"]:
		if c["id"] == "rendre":
			c["condition"].update(copie(T.PAGE_LIBRE), quete_active=_sans_promesse(T.Q_COUVRIR))
	d["services"] = {"direction": copie(T.DIRECTION),
					 "apport": {"offre": offre_page(T.COUVRIR), "noeuds": {"accepte": "accepte", "partiel": "rappel", "remis": "remis"}}}
	return d


def poser_don_page(doc):
	arbre = doc["dialogue"]["noeuds"]
	inserer(arbre, "accueil", _choix("page", T.OTHON["label"], None, {**T.PAGE_LIBRE, "don_recu": False}, action={"service": "don"}))
	arbre[_p("donne")] = G.noeud(T.OTHON["fait"], G.ok())
	arbre[_p("trop")] = G.noeud(T.OTHON["trop"], G.ok())
	doc.setdefault("services", {})["don"] = G.don(T.PAGE, _p("donne"), _p("trop"))


# ─── Lieux relus ──────────────────────────────────────────────────────────────────────────
def presences():
	"""{lieu: [entrées ajoutées en FIN de liste]}."""
	recherche = {"quete_active": {"types": ["escorte"], "cible": T.TEMPLE, "attendu": False}}
	guide = [T.passage(T.AUDIENCE, min=1)] + [{"quete_reussie": T.fait(q, False)} for q in (T.Q_PORTE, T.Q_DENONCER, T.Q_ROMPRE)]
	entree = G.H.entree_pnj
	return {
		T.AUXERRE: [{**entree(EGLANTINE, "Églantine", P_ENFANT, "Une petite elfe rousse, pieds nus, dans un manteau trop grand.",
							  [recherche, T.passage(T.COUR, max=0)]), "cases": [list(c) for c in RUES]}],
		T.CATHEDRALE: [entree(GUET, "Églantine", P_CHEFFE, "Une forme contre le porche, le col remonté.", [{"periode": "nuit"}, _caisse()])],
		T.COQ: [entree(MARJOLAINE, "Marjolaine", P_APPRENTIE, "Une adolescente au tablier vert trop long, un carnet sur les genoux.", [T.passage(T.COQ, min=10)])],
		**{lid: [entree(PASQUINO, "Pasquino", P_GUIDE, "Un Félin en toge pourpre, qui fait tourner un trousseau.", copie(guide))] for lid in T.PASQUINO_LIEUX},
	}


def lieux_relus(par_id):
	ajouts = presences()
	for lid in [*ajouts, T.CONSERVES, PIED_DE_L_ARBRE]:
		d = G.sans_rev(par_id[lid])
		miennes = {e["character"] for e in ajouts.get(lid, [])}
		d["pnj"] = [e for e in copie(d.get("pnj") or []) if e["character"] not in miennes] + ajouts.get(lid, [])
		for e in d["pnj"]:
			if lid == T.CONSERVES and e["character"] in (CONSERVES_GENERIQUE, COLOMBE):
				e["character"] = COLOMBE
			elif lid == PIED_DE_L_ARBRE and e["character"] == AELIS:
				e["portrait"] = P_AELIS
		yield d


def pnj_relus(par_id):
	docs = {pid: nettoyer(copie(G.sans_rev(par_id[pid]))) for pid in (HERSENDE, OTHON, JUNIA, LIVILLA, GREGOIRE, AELIS, ELISE)}
	arbre = lambda pid: docs[pid]["dialogue"]["noeuds"]  # noqa: E731
	equiper_hersende(docs[HERSENDE])
	poser_don_page(docs[OTHON])
	poser_issue(docs[JUNIA], T.JUNIA)
	poser_issue(docs[LIVILLA], T.LIVILLA)
	for s in T.GREGOIRE:
		poser(arbre(GREGOIRE), s)
	for s in T.ELISE:
		poser(arbre(ELISE), s)
	poser(arbre(AELIS), T.AELIS_ARRET)
	inserer(arbre(AELIS), "neuf", _choix("remonter", T.AELIS_ARRET["label"], _p(T.AELIS_ARRET["id"])))
	docs[AELIS]["portrait"] = P_AELIS
	return list(docs.values())


def colombe(par_id):
	entree = next(e for e in par_id[T.CONSERVES]["pnj"] if e["character"] in (CONSERVES_GENERIQUE, COLOMBE))
	d = {**copie(G.sans_rev(par_id[CONSERVES_GENERIQUE])), "_id": COLOMBE, "nom": entree["nom"], "race": "hobbit", "portrait": entree["portrait"],
		 "description": "Marchande de conserves des faubourgs de Lutècia. Son frère Milo lisait les bornes des routes."}
	for s in T.COLOMBE:
		poser(d["dialogue"]["noeuds"], s)
	return d


def generer(par_id):
	enfant = G.V.pnj_doc(EGLANTINE, "Églantine", "elfe", "Une petite elfe du village de l'aventurier, arrivée à Auxerre avant sa fuite.", P_ENFANT, arbre_neuf(T.ENFANT))
	enfant["voix_protege"] = {"quete": T.Q_RECHERCHE, "prenom": "Églantine"}
	marjolaine = G.V.pnj_doc(MARJOLAINE, "Marjolaine", "humain", "L'apprentie d'Élise, l'herboriste du Coq de Lutèce. Elle a quinze ans et tient la table.", P_APPRENTIE,
							 arbre_neuf(T.MARJOLAINE))
	page = G.item(*T.PAGE_DOC)
	page["tags"] = ["quete"]
	return [enfant, cheffe(), guet(), marjolaine, colombe(par_id), pasquino(), page, la_cour(),
			G.H.lien(T.AUXERRE, PORTE_COUR, "Se glisser derrière la planche", T.COUR, "Ressortir au pied du rempart", slug=LIEN_COUR.split(":")[1]),
			{**copie(T.ENIGME), "conditions": [{"quete_reussie": T.fait(T.Q_PORTE, False)}, *trois_affaires()]},
			*pnj_relus(par_id), *lieux_relus(par_id)]


# ─── Contrôle ─────────────────────────────────────────────────────────────────────────────
def controler(docs, par_id):
	fautes, vus = [], set()
	for d in docs:
		if d["_id"] in vus:
			fautes.append(f"doc en double : {d['_id']}")
		vus.add(d["_id"])
		if d["_id"] in par_id and par_id[d["_id"]].get("type") != d["type"]:
			fautes.append(f"collision d'_id : {d['_id']}")
		if d["type"] == "enigme":
			fautes += [f"{d['_id']} : {x}" for x in enigmes.valider_enigme(d)]
		for bloc in [d.get("acces") or {}, d if d["type"] == "enigme" else {}, *(d.get("pnj") or [])]:
			fautes += [f"{d['_id']} : {x}" for x in acces.conditions_invalides({"acces": {"conditions": bloc.get("conditions") or []}})]
	bilan = lint_dialogues.analyser(docs)
	if bilan["erreurs"] or bilan["avertissements"]:
		fautes += [str(t) for t in bilan["trouvailles"]]
	grille = par_id[T.AUXERRE]["cells"]
	prises = {tuple(n["pos"]) for d in par_id.values() if d.get("type") == "connection" and d["_id"] != LIEN_COUR for n in d["nodes"] if n["lieu"] == T.AUXERRE}
	fautes += [f"Auxerre : case {c} infranchissable" for c in [PORTE_COUR, *RUES] if grille[c[1]][c[0]] != 1]
	if PORTE_COUR in prises:
		fautes.append(f"Auxerre : case {PORTE_COUR} déjà prise")
	return fautes + G.fautes_images(docs)


def main(argv):
	with open(G.V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or G.sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", len([d for d in docs if d["_id"] not in par_id]), "· retouchés :", ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, G.RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
