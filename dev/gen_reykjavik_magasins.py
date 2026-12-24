#!/usr/bin/env python
# dev/gen_reykjavik_magasins.py
# Peuplement de Reykjavik (05/12/2026) : 22 boutiques + 2 grands ateliers (soufre, morue séchée) +
# 2 auberges, enseignes AUTHORÉES (lore : docs/lore/cites/20260820_decrire_l_histoire_de_reykjavik.md ;
# toponymes de `utils/enseignes.TOPONYMES_PAR_LIEU["lieu:reykjavik"]`, lieux réels de Reykjavik).
# UN SEUL fichier (CLAUDE.md §18) :
#
#   python dev/gen_reykjavik_magasins.py   → jsons/reykjavik_magasins_a_importer.json
#
# puis les images (portrait + façade de chaque boutique, façade des auberges), façades islandaises
# (`gen_images_magasins.ARCHITECTURE_EN`) :
#   python dev/gen_images_magasins.py preparer --cite lieu:reykjavik --lot jsons/reykjavik_magasins_a_importer.json
#
# Même méthode que dev/gen_orleans_magasins.py (cases de la région de la ville, Lignée la moins
# présente parmi les portraits génériques du métier, nom du répertoire du recrutement), dont les
# outils sont réutilisés. Tirages seedés : relancer sur le même dump redonne le même fichier.

import json
import os
import random
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gen_magasins  # noqa: E402
import gen_orleans_magasins as orleans  # noqa: E402
import gen_spec_rhemi as spec_outils  # noqa: E402

CITE = "lieu:reykjavik"
GRAINE = 20261205
SORTIE = os.path.join("jsons", "reykjavik_magasins_a_importer.json")

# (catégorie, [enseignes]) — chaque enseigne finit par un toponyme de Reykjavik (quartier de la façade).
BOUTIQUES = [
	# Mer et port
	("fumoir", ["La Fumée de Tourbe du Port"]),
	("salaison", ["La Morue Sèche d'Örfirisey"]),
	("corderie", ["La Haussière de la Baie"]),
	("negociant", ["Le Comptoir de l'Esja"]),
	# Élevage
	("boucherie", ["La Panse de Mouton d'Arnarhóll"]),
	("tannerie", ["Les Peaux de Phoque du Port"]),
	("tissage", ["La Laine Brute des Laveuses"]),
	("plumasserie", ["Le Duvet d'Eider de l'Étang"]),
	("etable", ["Le Haras des Laveuses"]),
	# Sources chaudes
	("boulangerie", ["Le Pain des Sources"]),
	("savonnerie", ["Le Bain Fumant des Sources"]),
	("jardinier", ["La Serre Chaude des Fumées"]),
	# Soufre et lichen
	("laboratoire_d_alchimie", ["Le Creuset Jaune des Fumées"]),
	("apothicairerie", ["Le Lichen de la Tour"]),
	# Chasse des Ulfheðnar
	("armurerie", ["L'Enclume de la Tour"]),
	("fletcher", ["La Flèche d'Arnarhóll"]),
	("taxidermie", ["Le Trophée de Chasse de l'Esja"]),
	# Le reste
	("cave", ["La Corne à Hydromel du Port"]),
	("cuisine", ["La Marmite des Pêcheurs de la Baie"]),
	("bijouterie", ["La Pierre de Soleil de l'Étang"]),          # spath d'Islande, la « pierre de soleil »
	("tabletterie", ["L'Ivoire de Morse d'Örfirisey"]),
	("scriptorium", ["Le Vélin des Sagas de la Tour"]),
	# Grands ateliers (Auteur, 05/12 : soufre des solfatares, morue séchée qui nourrit l'Hekla)
	("grand_laboratoire_alchimique", ["La Grande Soufrière des Fumées"]),
	("maison_des_conserves", ["Les Séchoirs d'Örfirisey"]),
]
# Intra-muros, en cases, lu sur towns/reykjavík_capital.webp (16 px par case) : la grille n'a pas
# d'enceinte en `nav`, et la région des portes s'étend à toute la campagne (lots tombés en mer et
# en montagne au premier essai). Du quartier nord-ouest du port jusqu'à l'étang, enceinte sud comprise.
ENCEINTE = [(28, 20), (36, 19), (44, 20), (50, 19), (56, 17), (62, 20), (67, 24), (66, 30), (64, 35),
			(58, 38), (48, 38), (40, 37), (36, 33), (34, 30), (28, 30)]


def dans(poly, x, y):
	"""PURE. Centre de la case (x, y) dans le polygone (lancer de rayon)."""
	px, py, dedans = x + 0.5, y + 0.5, False
	for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
		if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
			dedans = not dedans
	return dedans


# Ancre de chaque quartier (toponyme final de l'enseigne), en cases, lue sur la même carte : la
# boutique prend la case libre la plus proche de son quartier (façade et carte disent le même lieu).
ANCRES = {
	"d'Örfirisey": (29, 21), "de la Baie": (33, 21), "du Port": (39, 21), "d'Arnarhóll": (45, 22),
	"de l'Esja": (50, 20), "de la Tour": (51, 26), "de l'Étang": (64, 27), "des Laveuses": (63, 31),
	"des Sources": (59, 34), "des Fumées": (49, 33),
}
ECART_MIN = 2   # distance minimale (Tchebychev) entre deux lieux posés, connexions existantes comprises


def toponyme_de(label):
	"""PURE. Le toponyme d'`ANCRES` qui termine `label` (le plus long gagne)."""
	for t in sorted(ANCRES, key=len, reverse=True):
		if label.endswith(" " + t):
			return t
	raise SystemExit(f"ERREUR : « {label} » ne finit par aucun toponyme de Reykjavik.")


def placer(labels, candidats, deja):
	"""PURE. {label: case} : case candidate la plus proche de l'ancre du quartier, à `ECART_MIN` au
	moins des cases déjà prises (ex æquo : ordre (y, x)) ; labels traités dans l'ordre donné."""
	prises, out = list(deja), {}
	for label in labels:
		ax, ay = ANCRES[toponyme_de(label)]
		libres = [c for c in candidats if all(max(abs(c[0] - p[0]), abs(c[1] - p[1])) >= ECART_MIN for p in prises)]
		if not libres:
			raise SystemExit(f"ERREUR : plus de case libre pour « {label} ».")
		c = min(libres, key=lambda c: ((c[0] - ax) ** 2 + (c[1] - ay) ** 2, c[1], c[0]))
		out[label] = c
		prises.append(c)
	return out


# Auberges : sans tenancier (aucun `pnj:marchand_auberge`) ; façade provisoire existante.
AUBERGES = [
	("La Halte des Fumées", "auberge_europe02.png"),
	("Au Long Navire de la Baie", "auberge_europe11.webp"),
]


def construire(docs, fichiers_pnj, fichiers_towns, repertoire):
	par_id = {d.get("_id"): d for d in docs if isinstance(d, dict) and d.get("_id")}
	cite = par_id[CITE]
	if not cite.get("cells"):
		raise SystemExit(f"ERREUR : {CITE} sans grille.")
	portes = orleans.portes_de(docs, par_id, CITE)
	region = orleans.region_ville(cite, [list(p) for p in portes])
	candidats = [tuple(c) for c in region["cases"] if tuple(c) not in set(portes) and dans(ENCEINTE, *c)]
	tous = [l for _, ls in BOUTIQUES for l in ls] + [l for l, _ in AUBERGES]
	cases = placer(tous, sorted(candidats, key=lambda c: (c[1], c[0])), portes)
	rng = random.Random(GRAINE)

	portraits = spec_outils.portraits_par_metier(fichiers_pnj)
	noms_pris = {e.get("nom") for d in docs if isinstance(d, dict) and isinstance(d.get("pnj"), list)
				 for e in d["pnj"] if isinstance(e, dict) and e.get("nom")}
	compte_races = {}
	magasins, rapport = [], []
	for cat, labels in BOUTIQUES:
		images = spec_outils.images_de(cat, fichiers_towns)
		dispo = portraits.get(cat)
		if not images or not dispo:
			raise SystemExit(f"ERREUR : {cat} sans image de lieu ou sans portrait générique.")
		for k, label in enumerate(labels):
			fichier, race, sexe = orleans.choisir_portrait(dispo, compte_races, rng)
			nom = spec_outils.tirer_nom(race, sexe, rng, repertoire, noms_pris)
			noms_pris.add(nom)
			x, y = cases[label]
			magasins.append({"categorie": cat, "label": label, "image": images[k % len(images)],
							 "pos": [x, y], "nom": nom, "portrait": fichier})
			rapport.append(f"  {cat:28} {label:38} [{x:2},{y:2}]  {nom} ({race} {sexe})")
	for label, image in AUBERGES:
		x, y = cases[label]
		magasins.append({"categorie": "auberge", "label": label, "image": image, "pos": [x, y]})
		rapport.append(f"  {'auberge':28} {label:38} [{x:2},{y:2}]")
	res = gen_magasins.construire(docs, {"cite": CITE, "magasins": magasins}, set(fichiers_towns))
	if res["erreurs"]:
		raise SystemExit("ERREUR :\n  " + "\n  ".join(res["erreurs"]))
	entete = (f"région de la ville : {region['taille']} cases ({region['raison']}), intra-muros : "
			  f"{len(candidats)} candidates, {len(magasins)} lieux ; Lignées : {compte_races}")
	return res["docs"], [entete] + rapport + ["  ⚠ " + a for a in res["avertissements"]]


def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	source = spec_outils._dump_le_plus_recent()
	repertoire = spec_outils.constantes_source(
		os.path.join(RACINE, "utils", "recrutement.py"),
		{"PRENOMS", "NOMS", "PRENOM_RACE_MUTUALISEE", "PRENOM_MUTUALISE_PROBA"})
	docs, rapport = construire(spec_outils.charger(source), os.listdir(orleans.DOSSIER_PNJ),
							   os.listdir(orleans.DOSSIER_TOWNS), repertoire)
	with open(os.path.join(RACINE, SORTIE), "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print(f"relu {os.path.relpath(source, RACINE)}")
	for ligne in rapport:
		print(ligne)
	print(f"{len(docs)} docs → {SORTIE.replace(os.sep, '/')}")
	return 0


if __name__ == "__main__":
	sys.exit(main())
