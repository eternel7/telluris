#!/usr/bin/env python
# dev/gen_images_nuit_rome.py
# Images de NUIT des 86 marchands de Rome (Auteur, 25/12/2026), en LOT Gemini (batch, −50 %, CLAUDE.md §22).
# Même moteur que dev/gen_images_nuit_fetes.py (image du jour jointe, même cadrage), dossier et manifeste propres ;
# seules les SCÈNES changent, une famille par visage (dev/gabarits_rome.py) : la Rome sainte est close et
# silencieuse, la Rome ivre ouverte et en fête triste, le peuple suit la règle ordinaire.
#
#   python dev/gen_images_nuit_rome.py preparer | compter | avancer | refaire a.jpg,b.jpg
#
# `preparer` exige les façades du jour (dev/batch/rome/images/manifeste.json) ; l'import est écrit par
# dev/gen_rome_magasins.py, pas ici.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gabarits_rome as rome  # noqa: E402
import gen_images_nuit_fetes as nuit  # noqa: E402
import gen_rome_magasins as lot  # noqa: E402

nuit.DOSSIER = os.path.join(nuit.RACINE, "dev", "batch", "rome", "nuit")
nuit.PROMPTS = os.path.join(nuit.DOSSIER, "prompts.json")
nuit.MANIFESTE = os.path.join(nuit.DOSSIER, "manifeste.json")
nuit.REQUETES = os.path.join(nuit.DOSSIER, "requetes.jsonl")

SAINTES = [
	(4, [], "Personne : la rue balayée et le seuil sont entièrement déserts, le silence est total."),
	(2, ["Templier en tabard blanc sans emblème, une lanterne à la main", "Templier, la lance à l'épaule"],
	 "Deux gardes font leur ronde sans un mot."),
	(1, ["veilleur en robe claire qui souffle une lanterne"], "Un veilleur éteint la dernière lumière de la rue."),
	(1, [], "Personne, sinon un chat blanc assis sur une marche propre."),
]
CLOS_SAINT = ("Le lieu est CLOS pour la nuit : porte fermée, volets clos, rien dehors, aucune table ni marchandise ; tout "
			  "est rangé, propre et paisible. {lumiere}")
LUMIERES_SAINTES = ["Une seule petite veilleuse brûle dans une niche.", "Toutes les fenêtres sont noires.",
					"Une lueur de chandelle, très faible, à une fenêtre haute."]
IVRES = [
	(["m:tenancier fardé qui sert un client", "patricien masqué qui tend une bourse"],
	 "Un client masqué achète sans regarder le prix."),
	(["f:patricienne en robe d'or froissée, un masque à la main", "porteur de litière épuisé, assis sur une marche"],
	 "Une litière attend devant la porte."),
	(["fêtard couronné de fleurs fanées, endormi contre une colonne", "f:tenancière qui l'ignore et compte son or"],
	 "Un fêtard s'est endormi sur le seuil et personne ne le réveille."),
	(["joueur de dés au regard fixe", "autre joueur, les poches retournées"], "On joue aux dés sur une caisse renversée."),
	(["gladiateur couvert de cicatrices, une coupe à la main", "admirateur richement vêtu"],
	 "Un vainqueur de l'arène boit seul au milieu des admirateurs."),
	(["musicien qui joue les yeux fermés", "f:danseuse masquée et entièrement vêtue de voiles épais, immobile"],
	 "Un musicien continue de jouer alors que la fête est finie."),
	(["valet qui éponge du vin sur le marbre", "noble titubant, sa couronne de laurier de travers"],
	 "Un valet nettoie pendant que la fête continue à l'intérieur."),
]
OUVERT_IVRE = ("Le lieu est OUVERT et brille au cœur de la nuit, plus vivant que le jour : portes et volets grands ouverts, "
			   "lampes dorées et colorées, braseros, marchandises étalées, fumée de brûle-parfums, vin renversé et "
			   "pétales fanés au sol. La beauté du lieu est malsaine : visages fardés et épuisés, or terni, ombres trop "
			   "profondes. Tout le monde est habillé, convives aperçus à l'intérieur compris : tuniques longues, robes et manteaux ; rien d'indécent, aucun sang.")


def prompt(cle, visage, categorie):
	"""PURE. (titre, prompt) ; graine = la clé."""
	if visage == "peuple":
		from utils import horaires
		return nuit.prompt_nuit(cle, categorie, horaires.ouvert_la_nuit({"categorie": categorie}), "rome")
	rng = nuit._rng(cle)
	if visage == "sainte":
		_, roles, scene = SAINTES[rng.choices(range(len(SAINTES)), [p for p, _, _ in SAINTES])[0]]
		etat, titre = CLOS_SAINT.replace("{lumiere}", rng.choice(LUMIERES_SAINTES)), "clos"
	else:
		roles, scene = rng.choice(IVRES)
		etat, titre = OUVERT_IVRE, "ouvert"
	persos = nuit.figures(rng, roles)
	texte = [nuit._meme_scene("ce même lieu, la nuit"), nuit.ciel(rng, "rome"), etat, scene]
	if persos:
		texte.append("Personnages, chacun à son occupation, jamais alignés ni présentés au spectateur : "
					 + " ; ".join(persos) + ". Leurs tailles sont cohérentes entre elles.")
	texte += [nuit.SANS_MODERNE, nuit.LISIBLE, nuit.STYLE]
	return f"nuit, {titre}, {len(persos)} perso(s)", " ".join(texte)


def entrees(docs, images):
	"""PURE. {lieu: entrée} au format de gen_images_nuit_fetes ; clé = le lieu, une image du jour par lieu."""
	sortie = {}
	for d in docs:
		if d.get("type") != "lieu" or d["_id"] not in images:
			continue
		titre, texte = prompt(d["_id"], rome.visage(d["label"]), d["categorie"])
		jour = images[d["_id"]]
		sortie[d["_id"]] = {"genre": "nuit", "reference": jour, "lieux": [d["_id"]], "label": d["label"],
							"base": os.path.splitext(jour)[0] + "_nuit", "titre": titre, "prompt": texte}
	return sortie


def preparer():
	docs, jour = lot._json(lot.LOT), lot._json(lot.MANIFESTE_JOUR)
	e = entrees(docs, jour.get("images") or {})
	os.makedirs(nuit.DOSSIER, exist_ok=True)
	with open(nuit.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	nuit.compter()


def main():
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return nuit.refaire([f.strip() for f in sys.argv[2].split(",") if f.strip()])
	actions = {"preparer": preparer, "compter": nuit.compter, "avancer": nuit.avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_nuit_rome.py preparer|compter|avancer|refaire a.jpg,b.jpg")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
