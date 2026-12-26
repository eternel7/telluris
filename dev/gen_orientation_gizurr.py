#!/usr/bin/env python
# dev/gen_orientation_gizurr.py
# QUI ENVOIE CHEZ GIZURR (Auteur, 26/12/2026) : au retour de l'Hekla, c'est Gizurr Þórvaldsson qui remet le cachet aux clés, sans
# lequel on n'est pas reçu par le pape. Rien n'y menait : Aélis ne parlait que de Rome, et « Un officier me dit que vous me
# cherchiez » n'avait pas d'officier. Quatre voix le disent désormais, sur la route du joueur : Aélis au seuil, Sæmundr dans la cour,
# Þórdís à Reykjavik, Othon à Rome (pour qui est parti sans cachet). Gizurr ne change pas.
#
# Le choix vit après la descente, tant que le groupe n'a pas le cachet (condition `item`, commune aux lieux et aux dialogues) et
# jusqu'à l'audience du pape ; cachet perdu, il revient, comme chez Gizurr. Docs RELUS dans le dump, rejouable.
# ⚠️ `gen_quetes_de_l_hekla`, `gen_quetes_du_paradis` et `gen_grands_demons` réécrivent ces PNJ de zéro : rejouer celui-ci après eux.
#
#   python dev/gen_orientation_gizurr.py [dump.json]   → jsons/orientation_gizurr_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
SORTIE = os.path.join(RACINE, "jsons", "orientation_gizurr_a_importer.json")

GIZURR, NOEUD, CACHET = "pnj:gizurr_thorvaldsson", "vers_gizurr", "item:cachet_aux_cles"
AELIS, AELIS_TEMOINS = "pnj:aelis_de_montfaucon_hekla", "pnj:aelis_de_montfaucon_hekla_temoins"
SAEMUNDR, THORDIS, OTHON = "pnj:saemundr_hekla", "pnj:thordis_sursdottir", "pnj:othon_sergent_de_saint_ange"
DESCENTE, AUDIENCE = "quete:la_descente_de_l_hekla", "lieu:salle_d_audience_de_saint_ange"
# Les deux victoires romaines ouvrent l'escalier sans cachet (barrière `acces` de la salle d'audience).
CONDITION = {"quete_reussie": [{"id": DESCENTE}, {"id": "quete:les_jeux_du_colisee", "attendu": False},
							   {"id": "quete:la_voix_de_marozia", "attendu": False}],
			 "passages": {"lieu": AUDIENCE, "max": 0}, "item": {"item": CACHET, "attendu": False}}

DIT_AELIS = (
	"« Pas en frappant. » Elle désigne la porte de fer du bout de son crayon. « Un officier est passé pendant que vous étiez en bas. Il "
	"demandait si vous étiez de retour. Le commandeur veut vous voir, là-haut, à la forteresse. » Elle souffle sur sa page. « Il écrit à "
	"Rome, lui. Et Rome lui répond. Commencez par Gizurr. »")

# doc → (texte du nœud, [(nœud d'où l'on demande, réplique du joueur)])
VOIX = {
	AELIS: (DIT_AELIS, [
		("comparer_parole", "« Et à Saint-Pierre, comment entre-t-on ? »"),
		("comparer_combat", "« Saint-Pierre est sur la liste. Comment y entre-t-on ? »"),
		("apres", "« Et à Saint-Pierre, comment entre-t-on ? »")]),
	AELIS_TEMOINS: (DIT_AELIS, [("apres", "« Et à Saint-Pierre, comment entre-t-on ? »")]),
	SAEMUNDR: (
		"« Un officier s'est arrêté pour me parler. Ils ne s'arrêtent jamais. » Il sourit à la porte de fer. « Il cherchait le témoin. C'est "
		"vous, désormais. Gizurr écrit depuis l'aube, et il a déjà jeté deux plumes. Passez le voir avant la troisième. »",
		[("accueil", "« Du nouveau, à la forteresse ? »")]),
	THORDIS: (
		"« Avec la charrette de la forteresse. Elle monte pleine de morue, elle redescend vide. Cette fois, un billet. » Elle le tire "
		"d'entre deux pages et vous le lit, la plume suivant les mots. « “Que le témoin repasse me voir. Gizurr Þórvaldsson.” » Elle le "
		"range. « Je n'ai pas su dans quelle colonne le mettre. »",
		[("accueil", "« Rien pour moi, de l'Hekla ? »")]),
	OTHON: (
		"« Alors vous n'êtes pas là. » Il regarde quand même vos bottes, et la cendre prise dans les coutures. « L'Hekla. C'est le "
		"commandeur de là-bas qui le donne, votre cachet. Gizurr Þórvaldsson, à la forteresse. De la main à la main, jamais par "
		"courrier. » Il note quelque chose. « Vous avez pris la route par le mauvais bout. Ça arrive. »",
		[("accueil", "« Je n'ai pas de cachet. »")]),
}


def nettoyer(doc):
	"""Retire ce que ce générateur pose (sur place)."""
	n = doc["dialogue"]["noeuds"]
	n.pop(NOEUD, None)
	for noeud in n.values():
		noeud["choix"] = [c for c in noeud["choix"] if c["id"] != NOEUD]
	return doc


def poser(doc, texte, entrees):
	doc = nettoyer({k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"})
	n = doc["dialogue"]["noeuds"]
	n[NOEUD] = {"texte": texte, "choix": [{"id": "ok", "label": "Revenir.", "next": "accueil"}]}
	for noeud, label in entrees:
		choix = n[noeud]["choix"]
		neuf = {"id": NOEUD, "label": label, "next": NOEUD, "condition": copy.deepcopy(CONDITION)}
		n[noeud]["choix"] = choix[:-1] + [neuf, choix[-1]]      # le dernier choix reste celui qui clôt ou ramène
	return doc


def generer(par_id):
	from utils import lint_dialogues
	manquent = [i for i in (*VOIX, GIZURR, AUDIENCE) if i not in par_id]
	if manquent:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquent))
	if ((par_id[GIZURR].get("services") or {}).get("don") or {}).get("item") != "item:cachet_aux_cles":
		sys.exit("ERREUR : Gizurr ne remet plus le cachet aux clés")
	docs = [poser(par_id[i], *v) for i, v in VOIX.items()]
	lint = lint_dialogues.analyser(docs)
	if lint["erreurs"] or lint["avertissements"]:
		sys.exit("ERREUR :\n  " + "\n  ".join(str(t) for t in lint["trouvailles"]))
	return docs


def main(argv):
	dump = argv[0] if argv else sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = [d for d in generer(par_id) if {k: v for k, v in par_id[d["_id"]].items() if k != "_rev"} != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=1) + "\n")
	print(f"{len(docs)} docs ({os.path.basename(dump)}) → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv[1:])
