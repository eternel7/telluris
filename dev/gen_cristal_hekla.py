#!/usr/bin/env python
# dev/gen_cristal_hekla.py
# Les cristaux jaunes de l'Hekla (Auteur, 05/12/2026) : un gisement au bord du gouffre de l'Hekla.
# Sur cette terre au mana violent, le cristal qui stabilise les portails pousse sur la roche qui borde la porte
# de l'Enfer. Les Templiers le font gratter chaque semaine (un seuil stabilisé est la dernière chose qu'ils
# veulent là-haut) ; une part paie l'entretien du portail viré d'Akureyri, le reste part par la Hallgrímskirkja.
# L'intendante de la commanderie de Reykjavik en cède à qui a le rang A de la cité, 12 000 cuivres l'éclat.
#
# Trois docs :
#   · pnj:thordis_sursdottir — neuf, service `vente`, choix d'achat sous `rang_min` A à Reykjavik ;
#   · lieu:commanderie_de_reykjavik — RELU, son entrée `pnj` ajoutée (les autres gardées) ;
#   · item:cristal_de_mana_jaune — RELU, description de dev/gen_tresor_catacombes.py, qui ne dit plus d'où vient
#     le cristal (Auteur, 05/12 : il y en aura en bien d'autres lieux, donjons ou non) ; une seule source.
# Portrait : dev/gen_images_quetes_islande.py (clé `thordis`), converti en .webp.
#
#   python dev/gen_cristal_hekla.py [dump.json]   → jsons/cristal_hekla_a_importer.json (delta seul)

import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


V = _charger("gen_vestiges_premier_passage")
T = _charger("gen_tresor_catacombes")

SORTIE = os.path.join(RACINE, "jsons", "cristal_hekla_a_importer.json")
REYKJAVIK = "lieu:reykjavik"
COMMANDERIE = "lieu:commanderie_de_reykjavik"
THORDIS = "pnj:thordis_sursdottir"
CRISTAL = T.CRISTAL_ID
PRIX = 12000
RANG_A = {"cite": REYKJAVIK, "rang": "A"}
PORTRAIT = "intendante_naine_f_reykjavik01.webp"
REQUIS = (REYKJAVIK, COMMANDERIE, CRISTAL)

noeud, choix = V.noeud, V.choix


def thordis():
	n = {
		"accueil": noeud(
			"Une naine aux manches retroussées compte des caisses le long du mur, un registre ouvert sur l'avant-bras. "
			"Elle trempe sa plume, inscrit un chiffre, passe à la caisse suivante. Une petite caisse ferrée, sans "
			"étiquette, attend à ses pieds.",
			choix("caisses", "« Où partent ces caisses ? »", "caisses"),
			choix("fin", "(La laisser compter.)", "fin")),
		"caisses": noeud(
			"« Morue pour la forteresse. Soufre pour la tour. » Elle pose le pied sur la petite caisse ferrée. "
			"« Celle-là ne vous regarde pas. »",
			choix("ferree", "« Et celle-là, justement ? »", "cristal", condition={"rang_min": dict(RANG_A)}),
			choix("retour", "Revenir.", "accueil")),
		"cristal": noeud(
			"Elle vous regarde un moment, puis soulève le couvercle du bout de sa plume. Dans la paille, des éclats "
			"couleur de miel. « Ça pousse sur la roche, au bord du gouffre. Le commandeur fait tout gratter, chaque "
			"semaine. Ce qu'on laisse là-haut finit par tenir quelque chose ouvert. » Elle referme. « Une part paie "
			"le portail d'Akureyri. Le reste part par la tour, à qui peut payer. Douze mille cuivres l'éclat, et "
			"votre nom au registre. »",
			choix("acheter", "Acheter un cristal de mana jaune.",
				  action={"service": "vente", "op": "acheter", "item": CRISTAL}),
			choix("registre", "« Pourquoi mon nom ? »", "registre"),
			choix("retour", "Revenir.", "accueil")),
		"registre": noeud(
			"« Pour savoir où ils vont. » Elle tourne une page pleine de noms. « Un éclat posé au mauvais endroit, "
			"c'est une porte qui ne se ferme plus. Le jour où ça arrive, le commandeur voudra savoir qui. »",
			choix("acheter", "Acheter un cristal de mana jaune.",
				  action={"service": "vente", "op": "acheter", "item": CRISTAL}),
			choix("retour", "Revenir.", "accueil")),
		"vendu": noeud(
			"Elle inscrit votre nom, la date, et pousse {objet} vers vous dans un carré de laine. « {prix}. » Elle "
			"souffle sur l'encre. « Ne le posez pas près d'une faille. »",
			choix("accueil", "Revenir.", "accueil"),
			choix("fin", "(Partir.)", "fin")),
		"sans_fonds": noeud(
			"Elle compte vos pièces, s'arrête avant la fin et les fait glisser vers vous. « Il en manque. Le registre "
			"attendra. »",
			choix("accueil", "Revenir.", "accueil")),
		"trop_charge": noeud(
			"Elle regarde votre sac, puis vous. « Pas même la place d'un caillou ? » Elle remet {objet} dans la "
			"paille. « Videz votre sac, et revenez. »",
			choix("accueil", "Revenir.", "accueil")),
	}
	return V.pnj_doc(THORDIS, "Þórdís Súrsdóttir", "nain",
		"Intendante de la commanderie des Templiers de Reykjavik : vivres et soufre de la forteresse de l'Hekla, "
		"et ce qui remonte du gouffre.", PORTRAIT, n, vocation="templier",
		services={"vente": {"articles": [{"item": CRISTAL, "cout_cuivre": PRIX}],
							"noeuds": {"fait": "vendu", "sans_fonds": "sans_fonds", "trop_charge": "trop_charge"}}})


def entree():
	return V.entree_pnj(THORDIS, "Þórdís", PORTRAIT,
						"Une naine au registre ouvert, qui compte les caisses le long du mur.", [])


def commanderie(doc):
	doc = V.sans_rev(doc)
	doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") != THORDIS] + [entree()]
	return doc


def cristal(doc):
	doc = V.sans_rev(doc)
	doc["description"] = T.CRISTAL["description"]
	return doc


def generer(par_id):
	for requis in REQUIS:
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	return [thordis(), commanderie(par_id[COMMANDERIE]), cristal(par_id[CRISTAL])]


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = V.controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	sortie = [d for d in docs if d["_id"] not in par_id or V.sans_rev(par_id[d["_id"]]) != d]
	if not sortie:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(sortie, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(sortie)} docs → {os.path.relpath(SORTIE, RACINE)} : " + ", ".join(d["_id"] for d in sortie))


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
