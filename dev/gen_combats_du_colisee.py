#!/usr/bin/env python
# dev/gen_combats_du_colisee.py
# Les combats rejouables du Colisée (docs/plan_colisee.md §§ 2-3, Auteur 25/12/2026) → UN fichier :
#   · `arene:colisee` : affiches ordinaires de F à A (sable, morts-vivants, arène inondée), une par rang et par jour de
#     Telluris, et les étapes des grands jeux (moteur : utils/arene.py) ;
#   · `lieu:arene_inondee_du_colisee` : la carte d'eau (grille relevée sur l'image, à retoucher dans l'éditeur) ;
#   · `event:rome_jeux_du_colisee` (4 – 19 septembre) et son souvenir ;
#   · Spiculus RELU : service `arene` et ses répliques, à côté de la quête du pape, intacte. Il embarque les échos de
#     l'arc du Paradis (dev/gen_echos_du_colisee.py) : l'ordre des deux imports n'a pas d'importance, sauf rejouer
#     l'ancien fichier des échos APRÈS celui-ci, qui effacerait les combats.
# Un `_id` déjà en base fait foi : les retouches de l'Auteur sont gardées.
# Usage : python dev/gen_combats_du_colisee.py [jsons/telluris-dump-….json]

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

SORTIE = os.path.join(RACINE, "jsons", "combats_du_colisee_a_importer.json")
RES = os.path.join(RACINE, "templates", "resources")

ROME = "lieu:rome"
LUTECIA = "lieu:lutecia"
COLISEE = "lieu:colisee"
SABLE = "lieu:combat_de_l_arene_du_colisee"     # l'arène de l'arc du Paradis, partagée (carte seule)
EAU = "lieu:arene_inondee_du_colisee"
ARENE = "arene:colisee"
E_JEUX = "event:rome_jeux_du_colisee"
SOUVENIR = "item:souvenir_jeux_du_colisee"
SPICULUS = "pnj:spiculus_maitre_des_jeux"
IMAGE_EAU = "arene_inondee_du_colisee01.webp"
IMAGE_JEUX = "colisee_grands_jeux01.webp"

# # mur et gradins (0) · . ponton, barque, île (1) · ~ eau (5)
PLAN_EAU = """
##############################
##############################
##########~~~~~~~~~~##########
#######~...~~~~...~~~~########
######~..~.~~.~....~~~~~######
#####~~~~~..........~~~~~#####
####~~~~~~.~~~.~~~~.~~~~~#####
####~~~~~~.~......~.~~~~~~####
####~~~....~......~...~~~~####
####~~~~~~.~......~.~~~~~~####
####~~~~~~.~~~~~~~~.~~~~~#####
#####~~~~~..........~~~~~#####
######~~~~~~~~~~~.~~..~~######
#######~~~~~~~~~~~...~~#######
##########~~~~~~~~~~##########
##############################
##############################
""".split()
CELLS_EAU = [[{"#": 0, ".": 1, "~": 5}[c] for c in ligne] for ligne in PLAN_EAU]


# ─── Affiches ───────────────────────────────────────────────────────────────────────────
# Grades : `niveau_min`/`niveau_max` des profils (1 novice … 4 champion). Le `renfort` s'ajoute par tranche de deux
# compagnons. Bêtes tirées des seules listes retenues par l'Auteur (plan, § 1) ; un rang sans bête d'eau ou sans
# mort-vivant à lui n'en a pas.

def affiche(aid, rang, titre, compo, grades, renfort=None, lieu=SABLE):
	return {"id": aid, "rang": rang, "titre": titre, "lieu": lieu,
			"composition": {f"espece:{e}": n for e, n in compo.items()},
			**({"renfort": f"espece:{renfort}"} if renfort else {}),
			"niveau_min": grades[0], "niveau_max": grades[1]}


AFFICHES = [
	affiche("f_serpents", "F", "un nœud de serpents", {"serpent": 3}, (1, 2), "serpent"),
	affiche("f_rats", "F", "les rats des égouts", {"rat_geant": 2}, (1, 2), "rat_geant"),
	affiche("f_zombies", "F", "les morts de la nécropole", {"zombie": 3}, (1, 2), "zombie"),
	affiche("e_loups", "E", "la meute de loups", {"loup": 2}, (1, 2), "loup"),
	affiche("e_taureau", "E", "le taureau et les sangliers", {"taureau": 1, "sanglier": 1}, (1, 2), "sanglier"),
	affiche("e_squelettes", "E", "la garde des squelettes", {"squelette": 3}, (1, 2), "squelette"),
	affiche("e_crocodiles", "E", "les crocodiles du bassin", {"crocodile": 2}, (1, 2), "crocodile", EAU),
	affiche("d_minotaure", "D", "le minotaure et son taureau", {"minotaure": 1, "taureau": 1}, (2, 2), "taureau"),
	affiche("d_manticore", "D", "la manticore et les hyènes", {"manticore": 1, "hyenes": 1}, (2, 2), "hyenes"),
	affiche("d_draugr", "D", "le draugr et ses squelettes", {"draugr": 1, "squelette": 1}, (2, 2), "squelette"),
	affiche("d_ahuizotl", "D", "l'ahuizotl et le crocodile", {"ahuizotl": 1, "crocodile": 1}, (2, 2), "crocodile", EAU),
	affiche("c_harpies", "C", "les harpies", {"harpie": 2}, (2, 2), "harpie"),
	affiche("c_scorpion", "C", "le scorpion géant", {"scorpion_geant": 1, "manticore": 1}, (2, 2), "hyenes"),
	affiche("c_strigoi", "C", "le strigoï et le Chevalier du Sang", {"strigoi": 1, "chevalier_du_sang": 1}, (2, 2), "squelette"),
	affiche("c_chevaux", "C", "les chevaux noyés", {"kelpie": 1, "each_uisge": 1}, (2, 2), "crocodile", EAU),
	affiche("b_griffon", "B", "le griffon et la harpie", {"griffon": 1, "harpie": 1}, (2, 2), "harpie"),
	affiche("b_gargouilles", "B", "les deux gargouilles", {"gargouille": 2}, (2, 2), "harpie"),
	affiche("b_mapinguari", "B", "le mapinguari et le loup géant", {"mapinguari": 1, "loup_geant": 1}, (2, 2), "loup_geant"),
	affiche("a_mngwa", "A", "le mngwa et les fauves", {"mngwa": 1, "fauves": 2}, (2, 3), "fauves"),
	affiche("a_wyverne", "A", "la wyverne et le griffon", {"wyvern": 1, "griffon": 1}, (2, 2), "harpie"),
	affiche("a_dragon_mort", "A", "le dragon mort", {"dragon_zombie": 1, "draugr": 1}, (2, 3), "draugr"),
	affiche("a_mokele", "A", "le mokele-mbembe", {"mokele_mbembe": 1, "murene_geante": 1}, (2, 3), "crocodile", EAU),
]
# Grands jeux : trois combats dans l'ordre, puis la bête de l'année (une par édition, à tour de rôle).
ETAPES = [
	[affiche("jeux_1", "B", "un petit dragon et son hippogriffe", {"petit_dragon": 1, "hippogriffe": 1}, (2, 3), "harpie")],
	[affiche("jeux_2", "A", "le balaur", {"balaur": 1, "gargouille": 1}, (3, 3), "gargouille")],
	[affiche("jeux_3", "S", "le roc", {"roc": 1}, (2, 3), "harpie")],
	[affiche("jeux_bete_rouge", "S+", "la bête de l'année, un dragon rouge", {"dragon_rouge": 1}, (3, 3), "gargouille"),
	 affiche("jeux_bete_blanche", "S+", "la bête de l'année, un dragon blanc", {"dragon_blanc": 1}, (3, 3), "gargouille"),
	 affiche("jeux_bete_empereur", "S+", "la bête de l'année, un Dragon Empereur", {"dragon_empereur": 1}, (2, 2), "gargouille")],
]

DOC_ARENE = {
	"_id": ARENE, "type": "arene", "nom": "Le Colisée", "cite": ROME, "cites": [ROME, LUTECIA],
	"texte_defaite": "Les gradins se taisent. Les nettoyeurs entrent par la petite grille, piques basses ; la chaîne chante, et la "
					 "bête recule jusqu'à sa cage. Quelqu'un vous prend sous les bras. Derrière vous, on ratisse déjà le sable.",
	"affiches": AFFICHES,
	"jeux": {"event": E_JEUX, "rang_min": "B", "etapes": ETAPES},
}

LIEU_EAU = {
	"_id": EAU, "type": "lieu", "label": "L'arène inondée du Colisée", "image": IMAGE_EAU, "categorie": "battle_map",
	"dimensions": {"x": len(CELLS_EAU[0]), "y": len(CELLS_EAU)}, "cells": CELLS_EAU, "nav": {},
	# `donjon` : réservée, jamais tirée comme décor d'un combat ordinaire.
	"tags": ["donjon", "arene", "eau"],
}

ITEM_SOUVENIR = {
	"_id": SOUVENIR, "type": "item", "nom": "Anneau du velum", "categorie": "document", "sous_categorie": "souvenir",
	"icon": "⭕", "rarete": "commun", "slots": [], "poids": 0.1, "tags": ["souvenir"], "souvenir": {"cite": ROME},
	"description": "Un anneau de bronze, creusé d'un sillon par la corde. Les marins qui tendent la grande toile rouge du "
				   "Colisée en jettent un sur le sable à qui tient encore debout.",
}

EVENT = {
	"_id": E_JEUX, "type": "event", "nom": "Jeux du Colisée", "categorie": "tournoi", "cite": ROME, "lieux": [COLISEE],
	"debut": {"mois": 9, "jour": 4}, "duree_jours": 16, "recurrence": {"annees": 1},
	"quetes": [], "souvenir": SOUVENIR,
	"carnet": "Vous avez combattu aux grands jeux du Colisée, et la foule s'est levée.",
	"annonce": "Au Colisée, ce sont les grands jeux : les gradins sont pleins, et Spiculus inscrit ceux qui veulent descendre.",
	"rumeurs": [
		"On a fait entrer la bête de l'année par la porte du nord, en pleine nuit, sous une bâche. Douze bœufs. Personne n'a dit "
		"ce que c'était, mais les chiens du quartier ne sortent plus.",
		"Aux grands jeux, on ne choisit pas. Spiculus dit un nom, on gagne, il en dit un autre.",
		"Mon cousin tire les cordes de la toile, là-haut. Il jette son anneau à ceux qui lui plaisent. Il ne lui en reste pas "
		"beaucoup, et sa femme se demande où passe le bronze.",
	],
	"ambiances": [
		"Une cage passe sous sa bâche, tirée par des bœufs. La foule s'écarte, puis se referme derrière pour toucher la toile.",
		"Dans les loges, on parie sans regarder l'arène. Une main se lève, un nom change de colonne.",
		"Une petite oni, perchée sur les épaules de son père, crie le nom d'un gladiateur. Il se retourne et la salue.",
	],
	"images": {COLISEE: [IMAGE_JEUX]},
}

NEUFS = [DOC_ARENE, LIEU_EAU, EVENT, ITEM_SOUVENIR]


# ─── Spiculus ───────────────────────────────────────────────────────────────────────────

def choix(id_, label, suite=None, **autres):
	c = {"id": id_, "label": label}
	if suite:
		c["next"] = suite
	c.update(autres)
	return c


def noeud(texte, *les_choix):
	return {"texte": texte, "choix": list(les_choix)}


REVENIR = choix("ok", "Revenir.", "accueil")
SERVICE = {"arene": ARENE, "choix": "combat",
		   "noeuds": {"entre": "arene_entre", "deja": "arene_deja", "refus": "arene_refus"}}
CHOIX_ACCUEIL = [
	choix("grands_jeux", "« Je viens pour les grands jeux. »", "grands_jeux", condition={"jeux_ouverts": True}),
	choix("jeux_gagnes", "« Et maintenant ? »", "jeux_gagnes", condition={"jeux_gagnes": True}),
	choix("combattre", "« Qu'est-ce que vous avez dans les cages ? »", "affiches", condition={"arene_ouverte": True}),
	choix("encore", "« Un autre combat. »", "arene_deja", condition={"arene_deja": True}),
	choix("sans_rang", "« Je veux descendre sur le sable. »", "arene_sans_rang", condition={"arene_sans_rang": True}),
]
NOEUDS = {
	"affiches": noeud(
		"Il lit votre carte de Guilde, puis fait sauter ses clés dans sa paume. « Votre rang, ou en dessous. Jamais au-dessus : c'est "
		"moi qui ramasse. » Il montre les grilles du pouce. « Un combat par jour. Et la bête reste à nous, même morte. »",
		choix("combat", "« Celui-là. »", condition={"arene_ouverte": True}, action={"service": "arene", "op": "combattre"}),
		REVENIR),
	"grands_jeux": noeud(
		"Il parle fort, à cause de la foule. « Pour vous, c'est {jeux_combat}. Vous gagnez, vous revenez demain, je vous donne la "
		"suivante. » Il compte sur ses doigts, s'arrête au quatrième, et ne dit rien de celle-là.",
		choix("entrer_jeux", "« Ouvrez. »", condition={"jeux_ouverts": True}, action={"service": "arene", "op": "jeux"}),
		REVENIR),
	"jeux_gagnes": noeud(
		"Il cherche une clé à son trousseau, et n'en trouve pas. « J'ai plus rien. Vous m'avez vidé les cages. » Il a l'air presque "
		"content. « L'année prochaine, j'irai les chercher plus loin. »", REVENIR),
	"arene_entre": noeud(
		"La grille monte. Contre le mur, trois nettoyeurs décrochent leurs piques et attendent. Aucun ne vous regarde.",
		choix("sable", "Avancer.", "fin")),
	"arene_deja": noeud(
		"« Demain. » Il montre deux ombres qui tirent un râteau. « Eux aussi, ils dorment. »", REVENIR),
	"arene_refus": noeud(
		"Il relit sa planche et gratte une ligne de l'ongle. « Trop tard, celle-là est rentrée. Regardez ce qu'il reste. »", REVENIR),
	"arene_sans_rang": noeud(
		"« Votre carte ? » Il attend, la main ouverte, puis la referme. « La Guilde d'ici, ou celle de Lutècia. Sans carte, je sais pas "
		"quel nom crier. Et après, je sais pas à qui l'écrire. »", REVENIR),
}


def sans_rev(doc: dict) -> dict:
	return {k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"}


def spiculus(par_id: dict) -> dict:
	"""Le doc du dump, ses échos du Paradis, puis ce qui lui manque des combats (rejeu sans effet)."""
	import gen_echos_du_colisee as E
	d = next(x for x in E.generer(par_id) if x["_id"] == SPICULUS)
	d["services"].setdefault("arene", copy.deepcopy(SERVICE))
	noeuds = d["dialogue"]["noeuds"]
	for nid, n in NOEUDS.items():
		noeuds.setdefault(nid, copy.deepcopy(n))
	accueil = noeuds["accueil"]["choix"]
	la = {c["id"] for c in accueil}
	i = next((i for i, c in enumerate(accueil) if c["id"] == "loges"), len(accueil))
	accueil[i:i] = [copy.deepcopy(c) for c in CHOIX_ACCUEIL if c["id"] not in la]
	return d


def generer(par_id: dict) -> list:
	"""Le lot COMPLET (avant le filtre du delta) — refuse sur toute faute."""
	from utils import arene, calendrier, lint_dialogues
	docs = [sans_rev(par_id.get(d["_id"]) or d) for d in NEUFS] + [spiculus(par_id)]
	monde = {**par_id, **{d["_id"]: d for d in docs}}
	fautes = calendrier.fautes_event(monde[E_JEUX]) + arene.fautes(monde[ARENE], monde.get)
	fautes += [f"{d['_id']} : collision d'_id" for d in NEUFS if monde[d["_id"]].get("type") != d["type"]]
	fautes += [f"{i} absent du dump" for i in (ROME, LUTECIA, COLISEE, SABLE) if i not in par_id]
	bilan = lint_dialogues.analyser([monde[SPICULUS]])
	fautes += [str(t) for t in bilan["trouvailles"]] if bilan["erreurs"] or bilan["avertissements"] else []
	fautes += [f"image absente : {f}" for f in (f"battle_maps/{IMAGE_EAU}", f"towns/{IMAGE_JEUX}")
			   if not os.path.isfile(os.path.join(RES, *f.split("/")))]
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	return docs


def delta(docs: list, par_id: dict) -> list:
	return [d for d in docs if sans_rev(par_id.get(d["_id"]) or {}) != d]


def main(argv):
	dumps = argv or sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1:]
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	with open(dumps[0], encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = delta(generer(par_id), par_id)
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
