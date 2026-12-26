#!/usr/bin/env python
# dev/gen_sept_affaires_de_rome.py
# LES SEPT AFFAIRES DE ROME — sept quêtes sans rang dans la Rome pécheresse (document de l'Auteur, 25/12/2026).
# Conception : docs/plan_sept_affaires_de_rome.md · textes : dev/sept_affaires_textes.py · personnages : dev/sept_affaires_pnj.py.
#
# Une affaire = une quête principale (apport) → une pièce à conviction UNIQUE (don) → trois ou quatre destinataires
# (apports EXCLUSIFS : dès que l'un est accepté ou réussi, les autres se taisent). Livilla, à La Table des Sept Péchés,
# lance les rumeurs, rapporte les suites, et remet la tablette une fois les sept affaires racontées.
#
# Aucun code moteur. Deux docs pour un donneur qui est AUSSI destinataire (`variante_de`) : un PNJ ne porte qu'une offre.
# Salles de combat : grilles d'autres salles (`modele`), aucune carte neuve.
# Delta seul, contre le dump le plus récent ; docs déjà en jeu RELUS, ajouts seuls (présence en FIN de liste).
# ⚠️ Donneurs réécrits de zéro : rejouer ENSUITE dev/gen_acces_sept_affaires.py (accès par le renom ou le guide du pape).
# ⚠️ Les images neuves (dev/gen_images_sept_affaires.py) sont citées par leur nom définitif : importer APRÈS les avoir déposées.
#
#   python dev/gen_sept_affaires_de_rome.py [dump.json]   → jsons/sept_affaires_de_rome_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import sept_affaires_pnj as P  # noqa: E402
import sept_affaires_textes as T  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "sept_affaires_de_rome_a_importer.json")
RESSOURCES = os.path.join(RACINE, "templates", "resources")
ROME, NECROPOLE = "lieu:rome", "lieu:necropole_de_saint_pierre"
TABLETTE = "item:tablette_des_fondations"
IMAGE_TABLETTE, IMAGE_INCENDIE = "tablette_de_l_arbre_mort01.webp", "incendie_du_trastevere01.webp"
A = T.AFFAIRES


# ─── Vocabulaire ────────────────────────────────────────────────────────────────────────
def pid(cle):
	return "pnj:" + (cle if cle in ("marozia_antichambre",) else f"{cle}_sept_affaires")


def q(aff):
	return A[aff]["quete"]


def qi(aff, issue):
	return f"{q(aff)}_{issue}"


def eid(aff):
	return q(aff).replace("quete:", "enigme:")


def non(*ids):
	return [{"id": i, "attendu": False} for i in ids]


def issues(aff, sauf=None):
	return [qi(aff, i) for i in A[aff]["issues"] if i != sauf]


def portrait(cle, f):
	if f.get("portrait"):
		return f["portrait"]
	base = f.get("variante_de") or cle
	if base == "hilaire_curie":
		return "greffier_hobbit_m_saint_ange01.webp"
	return f"{base}_{f['race']}_{SEXES[base]}_rome01.webp"


SEXES = dict(livilla="f", anicius="m", decimus="m", eutrope="m", paccia="f", mucia="f", rabirius="m", fausta="f", vibius="m",
			 nonia="f", jordan="m", apicius="m", chreste="f", matius="m", rufilla="f", volumnia="f", caecilia="f", thais="f",
			 lucius="m", syra="f", prisca="f", vitalis="m", naso="m", sciarra="m", galien="m", crixus="m", batiatus="m",
			 aurelia="f", frontin="m", cocceius="m", cethegus="m")

# Conditions de DIALOGUE
PENDANT = lambda a: {"quete_active": {"id": q(a)}}                                           # noqa: E731
OUVERTE = lambda a: {"quete_reussie": [{"id": q(a)}] + non(*issues(a))}                      # noqa: E731


def condition(texte):
	if not texte:
		return None
	mot, aff, *reste = texte.split(":")
	return {"avant": lambda: {"quete_active": non(q(aff)), "quete_reussie": non(q(aff))},
			"pendant": lambda: PENDANT(aff),
			"apres": lambda: {"quete_reussie": {"id": qi(aff, reste[0]) if reste else q(aff)}},
			"resolue": lambda: {"enigme_resolue": {"id": eid(aff)}}}[mot]()


# Conditions de PRÉSENCE et de BARRIÈRE (vocabulaire `acces` : jamais d'id dans `quete_active`)
def collecte(aff):
	return {"quete_active": {"types": ["collect"], "cible": A[aff]["objet"]}}


def apres(quete, attendu=True):
	return {"quete_reussie": {"id": quete}} if attendu else {"quete_reussie": {"id": quete, "attendu": False}}


def presence(cle, f):
	if f.get("presence") == "lucius":
		return [{"enigme_resolue": {"id": eid("lampes")}}] + [apres(i, False) for i in issues("lampes")]
	if f.get("presence") == "syra":      # Lucius ne lit le carnet qu'une fois Syra partie
		return [apres(qi("lampes", "liberer"), False)]
	if f.get("presence") == "crixus":
		return [apres(q("colisee"))] + [apres(i, False) for i in issues("colisee")]
	if f.get("presence") == "marozia":
		return [{"ou": [collecte("lampes"), apres(q("lampes"))]}]
	if f.get("quete") and any(g.get("variante_de") == cle for g in P.PNJ.values()):
		return [apres(q(f["quete"]["affaire"]), False)]
	if f.get("variante_de"):
		return [apres(q(f["issue"][0]))]
	return []


# ─── Dialogue ───────────────────────────────────────────────────────────────────────────
def choix(id_, label, suite=None, cond=None, **autres):
	c = {"id": id_, "label": label}
	if suite:
		c["next"] = suite
	if cond:
		c["condition"] = cond
	return dict(c, **autres)


RETOUR = choix("retour", "(Revenir à la conversation.)", "accueil")
FIN = choix("fin", "(Prendre congé.)", "fin")


def noeud(texte, *les_choix, **autres):
	return dict({"texte": texte, "choix": list(les_choix) or [RETOUR, FIN]}, **autres)


def bloc_apport(pre, f, quete, objet, titre, desc, xp, cuivre, cond):
	"""(choix d'accueil, nœuds, service) d'une offre d'apport ; `pre` évite toute collision dans un doc relu."""
	accueil = [choix(pre + "offre", f["offre"], pre + "propose", dict(cond, apport_offert=True)),
			   choix(pre + "rappel", f["rappel_l"], pre + "rappel", {"apport_en_cours": True, "apport_possible": False}),
			   choix(pre + "remettre", f"({f['remettre']})", None, {"apport_possible": True},
					 action={"service": "apport", "op": "remettre"})]
	noeuds = {pre + "propose": noeud(f["propose"], choix("accepter", f["oui"], action={"service": "apport", "op": "accepter"}),
									 choix("reflechir", "« Laissez-moi y réfléchir. »", "accueil")),
			  pre + "accepte": noeud(f["accepte"]), pre + "rappel": noeud(f["rappel"]), pre + "remis": noeud(f["remis"])}
	if f.get("image_remis") == "INCENDIE":
		noeuds[pre + "remis"]["image"] = IMAGE_INCENDIE
	offre = {"id": quete, "titre": titre, "description": desc, "item": objet, "quantite": 1, "unique": True,
			 "recompenses": {"xp": xp, "cuivre": cuivre}}
	return accueil, noeuds, {"offre": offre, "noeuds": {"accepte": pre + "accepte", "partiel": pre + "rappel",
														"remis": pre + "remis"}}


def suite(pre, label, texte, quetes):
	"""Une même réplique, un choix par quête réussie possible (pas de OU dans un choix ; une seule est réussie)."""
	return ([choix(f"{pre}_{i}" if i else pre, label, pre, {"quete_reussie": {"id": x}}) for i, x in enumerate(quetes)],
			{pre: noeud(texte)})


def bloc_issue(f, pre=""):
	aff, cle = f["issue"]
	autres = issues(aff, cle)
	cond = {"quete_reussie": [{"id": q(aff)}] + non(*autres), "quete_active": non(*autres)}
	c, n, s = bloc_apport(pre + "issue_", f, qi(aff, cle), A[aff]["piece"], f["titre"], f["q_desc"], f["xp"], f["cuivre"], cond)
	sauf = f.get("autre_sauf") or {}
	for i, texte in sauf.items():
		c2, n2 = suite(f"{pre}issue_autre_{i}", f["autre_l"], texte, [qi(aff, i)])
		c, n = c + c2, dict(n, **n2)
	for mot, quetes in (("apres", [qi(aff, cle)]), ("autre", [x for x in autres if x not in [qi(aff, i) for i in sauf]])):
		if f.get(mot):
			c2, n2 = suite(f"{pre}issue_{mot}", f[mot + "_l"], f[mot], quetes)
			c, n = c + c2, dict(n, **n2)
	return c, n, s


def bloc_quete(f):
	aff = f["affaire"]
	c, n, s = bloc_apport("", f, q(aff), A[aff]["objet"], f["titre"], f["desc"], f["xp"], f["cuivre"], {})
	sauf = f.get("apres_sauf") or {}
	quetes = [qi(aff, i) for i in A[aff]["issues"] if i not in sauf] if f.get("apres_issue") else [q(aff)]
	c2, n2 = suite("apres", f["apres_l"], f["apres"], quetes)
	c, n = c + c2, dict(n, **n2)
	for i, texte in sauf.items():
		c2, n2 = suite("apres_" + i, f["apres_l"], texte, [qi(aff, i)])
		c, n = c + c2, dict(n, **n2)
	return c, n, s


def bloc_don(d):
	aff, piece = d["affaire"], d["objet"] == A[d["affaire"]]["piece"]
	garde = {"don_recu": False}
	if d.get("quand") == "vaincu":
		garde["acces_vaincu"] = True
	elif d.get("quand") != "apres":
		garde["enigme_resolue"] = {"id": eid(aff)}
	action = {"service": "don"}
	c = []
	if not (piece and (d.get("quand"))):       # la pièce de Chreste et de Crixus ne sort qu'une fois l'affaire portée
		c.append(choix("don", d["l"], None, dict(garde, **PENDANT(aff)), action=action))
	if piece:
		c.append(choix("don_apres", d["l"], None, dict(garde, **OUVERTE(aff)), action=action))
	n = {"don_fait": noeud(d["fait"]),
		 "don_trop_lourd": noeud("« Vous n'avez plus de place. Videz vos poches, et revenez. »")}
	return c, n, {"item": d["objet"], "quantite": 1, "cout_cuivre": 0, "unique": True, "unique_porteurs": True,
				  "noeuds": {"fait": "don_fait", "sans_fonds": "don_fait", "trop_charge": "don_trop_lourd"}}


def bloc_combat(k):
	aff = next(d["don"]["affaire"] for d in P.PNJ.values() if (d.get("combat") or {}).get("salle") == k["salle"])
	c = [choix("combat", k["l"], "combat", {"acces_ouvrable": True}),
		 choix("combat_apres", k["apres_l"], "combat_apres", dict({"acces_vaincu": True}, **(
			 PENDANT(aff) if aff != "colisee" else OUVERTE(aff))))]
	n = {"combat": noeud(k["texte"], choix("entrer", k["oui"], cond={"acces_ouvrable": True},
										   action={"service": "acces", "op": "passer"}),
						 choix("attendre", "« Laissez-moi un moment. »", "accueil")),
		 "combat_ouvre": noeud(k["ouvre"], FIN), "combat_refus": noeud(k["refus"]), "combat_apres": noeud(k["apres"])}
	return c, n, {"lieu": k["salle"], "noeuds": {"ouvre": "combat_ouvre", "refus": "combat_refus"}}


def personnage(cle, f):
	accueil, noeuds, services = [], {}, {}

	def poser(bloc, service=None):
		accueil.extend(bloc[0])
		noeuds.update(bloc[1])
		if service:
			services[service] = bloc[2]

	if f.get("quete"):
		poser(bloc_quete(f["quete"]), "apport")
	if f.get("issue"):
		poser(bloc_issue(f), "apport")
	if f.get("combat"):
		poser(bloc_combat(f["combat"]), "acces")
	if f.get("don"):
		poser(bloc_don(f["don"]), "don")
	if f.get("enigme"):
		aff, e = f["enigme"]["affaire"], eid(f["enigme"]["affaire"])
		a_resoudre = {"enigme_resolue": {"id": e, "attendu": False}}
		poser(([choix("enigme", f["enigme"]["l"], "enigme", dict(a_resoudre, **PENDANT(aff))),
				choix("enigme_apres", f["enigme"]["l"], "enigme", dict(a_resoudre, **OUVERTE(aff)))],
			   {"enigme": noeud(f["enigme"]["parole"], choix("examiner", "(Examiner.)", "fin", enigme=e), RETOUR)}))
	for id_, label, cond, texte in f.get("dit") or []:
		poser(([choix(id_, label, "dit_" + id_, condition(cond))], {"dit_" + id_: noeud(texte)}))
	accueil.append(choix("fin", f["fin"], "fin"))
	return {"_id": pid(cle), "type": "pnj", "nom": f["nom"], "race": f["race"], "portrait": portrait(cle, f),
			"description": f["desc"], "dialogue": {"noeud_depart": "accueil", "noeuds": dict(accueil=noeud(f["accueil"], *accueil), **noeuds)},
			"services": services}


def livilla(doc):
	"""Rumeurs (avant), échos (après), et le récit des sept tables qui mène à la tablette."""
	n = doc["dialogue"]["noeuds"]
	salle = []
	for a, d in A.items():
		titre, label, texte = d["rumeur"]
		salle.append(choix("rumeur_" + a, label, "rumeur_" + a, condition("avant:" + a)))
		n["rumeur_" + a] = noeud(texte, choix("salle", "(Écouter encore la salle.)", "salle"), FIN)
		for i, (bref, echo) in d["issues"].items():
			salle.append(choix(f"echo_{a}_{i}", bref, f"echo_{a}_{i}", {"quete_reussie": {"id": qi(a, i)}}))
			n[f"echo_{a}_{i}"] = noeud(echo, choix("salle", "(Écouter encore la salle.)", "salle"), FIN)
	n["salle"] = noeud("Elle s'accoude. Derrière vous, on parle d'une statue, d'eau, de pain, de rien. « Choisissez votre table, dit "
					   "Livilla. Chacune a son histoire. »", *salle, RETOUR)
	for k, a in enumerate(T.ORDRE):
		suivant = "table_" + T.ORDRE[k + 1] if k + 1 < len(T.ORDRE) else "fond"
		n["table_" + a] = noeud(A[a]["table"], *[
			choix(i, bref, suivant, {"quete_reussie": {"id": qi(a, i)}}) for i, (bref, _e) in A[a]["issues"].items()],
			choix("muet", "(Ne rien dire de celle-là.)", "pas_finie"))
	n["pas_finie"] = noeud("Elle reprend le gobelet, l'assiette, la lampe, tout ce qu'elle avait posé. « Alors elle n'est pas finie. "
						   "Revenez quand elle le sera. »")
	n["fond"] = noeud("Elle ne dit rien. Elle va fermer le volet, revient, et s'accroupit derrière le comptoir. Une pierre plate y cale un "
					  "tonneau. « Un maçon m'a payée avec ça. Ça vient des fondations d'un vieux bâtiment du Capitole, il cassait tout. "
					  "J'ai demandé à Hilaire. Il n'a pas de cote pour ça. »",
					  choix("prendre", "« Je peux la voir ? »", cond={"don_recu": False}, action={"service": "don"}), RETOUR)
	n["tablette"] = noeud("Un arbre sans feuilles, des racines aussi longues que les branches. Dessous, une ligne, à demi mangée. Livilla la suit "
						  "de la griffe. « La cité ne tombe pas lorsqu'elle perd ses murs. Elle tombe lorsqu'elle ne sait plus pourquoi elle les a "
						  "bâtis. » Elle retire sa main. « Vous avez fait sept tables. Vous en savez peut-être plus long que moi. Emportez-la. Mon "
						  "tonneau attendra. »",
						  choix("arbre", "« J'ai déjà vu cet arbre. »", "arbre", {"passages": {"lieu": NECROPOLE, "min": 1}}),
						  choix("qui", "« Qui a gravé cela ? »", "qui"), RETOUR, image=IMAGE_TABLETTE)
	n["arbre"] = noeud("« Où ça ? » Ses oreilles se couchent, puis elle lève la main. « Non. Si c'est là où je pense, ne me dites rien. J'ai "
					   "des clients de ce côté-là aussi. »")
	n["qui"] = noeud("« Le maçon dit : les premiers rois. Eutrope, l'historien, dit : un faux, il en a trop vu. Ma grand-mère aurait dit que ça "
					 "dépend de qui le lit. » Elle cale le tonneau avec un pain rassis.")
	n["trop_lourd"] = noeud("« C'est de la pierre, pas un gâteau. Faites de la place dans ce sac. »")
	toutes = [{"id": q(a)} for a in T.ORDRE]
	n["accueil"]["choix"][:0] = [
		choix("sept", "« Vos sept tables. Je peux vous en raconter sept. »", "table_" + T.ORDRE[0], {"quete_reussie": toutes, "don_recu": False}),
		choix("revoir", "« Cette pierre, qui l'a gravée ? »", "qui", {"quete_reussie": toutes, "don_recu": True}),
		choix("salle", "« Qu'est-ce qui se dit, en ville ? »", "salle")]
	doc["services"]["don"] = {"item": TABLETTE, "quantite": 1, "cout_cuivre": 0, "unique": True, "unique_porteurs": True,
							  "noeuds": {"fait": "tablette", "sans_fonds": "tablette", "trop_charge": "trop_lourd"}}
	return doc


# ─── Lieux, liens, salles, objets, énigmes ──────────────────────────────────────────────
def presence_de(cle, f):
	conds = presence(cle, f)
	e = {"character": pid(cle), "nom": f["nom"], "portrait": portrait(cle, f), "probabilite": 1, "conditions": conds,
		 "description": f["vu"]}
	return dict(e, reste_la_visite=True) if conds else e


def slug(id_):
	return id_.split(":", 1)[1]


def lieux_neufs():
	docs = []
	for lid, (label, categorie, texte, pos, entrer) in T.LIEUX.items():
		docs.append({"_id": lid, "type": "lieu", "label": label, "image": slug(lid) + "01.webp", "categorie": categorie,
					 "lieu_parent": ROME, "texte": texte, "tags": [] if lid in (T.CHANTIER, T.QUAI, T.RUELLE) else ["interieur"]})
		docs.append({"_id": f"link:{slug(lid)}_to_rome", "type": "connection", "nodes": [
			{"lieu": ROME, "pos": list(pos), "label": "Sortir dans Rome"}, {"lieu": lid, "pos": [0, 0], "label": entrer}],
			"metadata": {"type": "chemin", "status": "ouvert"}})
	return docs


def salles():
	docs = []
	for lid, (label, modele, image, gardien, portail, betes, nmin, nmax, tags, refus, desc) in T.SALLES.items():
		aff = P.PNJ[gardien]["don"]["affaire"]
		conds = [apres(q(aff))] if gardien == "crixus" else [collecte(aff)]
		if P.PNJ[gardien]["combat"].get("resolue"):
			conds.append({"enigme_resolue": {"id": eid(aff)}})
		docs.append({"_id": lid, "type": "lieu", "label": label, "image": image, "categorie": "battle_map", "lieu_parent": ROME,
					 "modele": modele, "tags": tags, "acces": {"gardien": pid(gardien), "cycle": 1, "refus": refus, "conditions": conds + [
						 {"combat_gagne": {"lieu": lid, "attendu": False}}]}})
		docs.append({"_id": "donjon:" + slug(lid), "type": "donjon", "nom": label, "description": desc, "portail": portail,
					 "niveau_min": nmin, "niveau_max": nmax, "battle_maps": [{"lieu": lid, "especes": list(betes), "composition": betes,
																			  "niveau_min": nmin, "niveau_max": nmax}]})
	return docs


def objets():
	return [{"_id": i, "type": "item", "nom": nom, "sous_categorie": "", "icon": icone, "description": desc, "rarete": "rare",
			 "categorie": "document", "slots": [], "poids": poids, "tags": ["quete", "rome"]} for i, (nom, icone, poids, desc) in T.OBJETS.items()]


def enigmes_():
	docs = []
	for a, e in T.ENIGMES.items():
		docs.append({"_id": eid(a), "type": "enigme", "nom": e["nom"], "famille": e["famille"], "lieux": [e["lieu"]], "texte": e["texte"],
					 "elements": e["elements"], "solution": e["solution"], "reussite": e["reussite"], "echec": e["echec"],
					 "commentaires": [{"quand": quand, "qui": {"vocation": voc}, "texte": t} for quand, voc, t in e["commentaires"]],
					 "conditions": [{"ou": [collecte(a), apres(q(a))]}]})
	return docs


def sans_rev(doc):
	return {k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"}


def relu(doc, f):
	"""Un PNJ déjà en jeu reçoit UNE issue : choix avant sa sortie, nœuds et service d'apport. Rien d'autre ; rejouable."""
	doc = sans_rev(doc)
	c, n, s = bloc_issue(f, "affaire_")
	noeuds = doc["dialogue"]["noeuds"]
	garde = [x for x in noeuds["accueil"]["choix"] if not x["id"].startswith("affaire_issue_")]
	# Avant les répliques du retour du Paradis (`silence_*` : `gen_combats_du_colisee` les repose en queue), sinon avant `fin`.
	coupe = next((k for k, x in enumerate(garde) if x["id"] == "fin" or x["id"].startswith("silence_")), len(garde))
	noeuds["accueil"]["choix"] = garde[:coupe] + c + garde[coupe:]
	noeuds.update(n)
	deja = ((doc.get("services") or {}).get("apport") or {}).get("offre") or {}
	if deja and deja.get("id") != s["offre"]["id"]:
		sys.exit(f"ERREUR : {doc['_id']} porte déjà l'offre {deja.get('id')}")
	doc["services"] = dict(doc.get("services") or {}, apport=s)
	return doc


def generer(par_id):
	"""Le lot COMPLET (avant le filtre du delta) ; refuse sur toute faute."""
	requis = {ROME, T.AUBERGE} | {f["lieu"] for f in P.PNJ.values() if f["lieu"] not in T.LIEUX} | set(P.RELUS)
	requis |= {s[1] for s in T.SALLES.values()} | {e for s in T.SALLES.values() for e in s[5]}
	absents = sorted(i for i in requis if i not in par_id)
	if absents:
		sys.exit("ERREUR : absents du dump : " + ", ".join(absents))
	docs = lieux_neufs() + salles() + objets() + enigmes_()
	for cle, f in P.PNJ.items():
		doc = personnage(cle, f)
		docs.append(livilla(doc) if cle == "livilla" else doc)
	par_lieu = {}
	for cle, f in P.PNJ.items():
		par_lieu.setdefault(f["lieu"], []).append(presence_de(cle, f))
	neufs = {d["_id"]: d for d in docs}
	for lid, entrees in par_lieu.items():
		doc = neufs.get(lid)
		if doc is None:
			doc = sans_rev(par_id[lid])
			docs.append(doc)
		a_nous = {e["character"] for e in entrees}
		doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") not in a_nous] + entrees
	docs += [relu(par_id[i], f) for i, f in P.RELUS.items()]
	fautes = controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	return docs


def controler(docs, par_id):
	from utils import acces, enigmes, lint_dialogues
	fautes = []
	for d in docs:
		if d["_id"] in par_id and par_id[d["_id"]].get("type") != d["type"]:
			fautes.append(f"collision d'_id : {d['_id']}")
		if d["type"] == "enigme":
			fautes += [f"{d['_id']} : {x}" for x in enigmes.valider_enigme(d)]
		for bloc in [d.get("acces") or {}] + [e for e in d.get("pnj") or []]:
			fautes += [f"{d['_id']} : {x}" for x in acces.conditions_invalides({"acces": {"conditions": bloc.get("conditions") or []}})]
	lint = lint_dialogues.analyser(docs)
	if lint["erreurs"] or lint["avertissements"]:
		fautes += [str(t) for t in lint["trouvailles"]]
	rome, pris = par_id[ROME], set()
	for d in par_id.values():
		if d.get("type") == "connection" and d["_id"] not in {x["_id"] for x in docs}:
			pris |= {tuple(n["pos"]) for n in d["nodes"] if n.get("lieu") == ROME}
	for lid, (_l, _c, _t, (x, y), _e) in T.LIEUX.items():
		if rome["cells"][y][x] not in (1, 3) or (x, y) in pris:
			fautes.append(f"{lid} : case ({x}, {y}) de Rome prise ou infranchissable")
		pris.add((x, y))
	return fautes


def images(docs):
	"""{chemin relatif sous templates/resources} de toutes les images citées par le lot."""
	noms = set()
	for d in docs:
		if d["type"] == "pnj" and d.get("portrait"):
			noms.add("pnj/" + d["portrait"])
		if d["type"] == "lieu" and d["_id"] in T.LIEUX:
			noms.add("towns/" + d["image"])
		noms |= {"towns/" + n["image"] for n in ((d.get("dialogue") or {}).get("noeuds") or {}).values() if n.get("image")}
	return noms


def images_manquantes(docs):
	return sorted(n for n in images(docs) if not os.path.exists(os.path.join(RESSOURCES, n)))


def delta(docs, par_id):
	return [d for d in docs if sans_rev(par_id.get(d["_id"]) or {}) != d]


def main(argv):
	dumps = argv or sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1:]
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	with open(dumps[0], encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	complet = generer(par_id)
	manque = images_manquantes(complet)
	if manque:
		print(f"⚠ {len(manque)} image(s) pas encore au dépôt (dev/gen_images_sept_affaires.py) : importer APRÈS les avoir déposées.")
	docs = delta(complet, par_id)
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv[1:])
