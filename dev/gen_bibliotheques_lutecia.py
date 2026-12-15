#!/usr/bin/env python
# dev/gen_bibliotheques_lutecia.py
# Bibliothèques de Lutecia (Auteur, 15/12/2026) : une `bibliotheque` « Le Lutrin des Écoles » et une
# `grande_bibliotheque` « La Grande Bibliothèque du Palais ». Lecture et vente seules : PAS de tag
# `scriptorium` (ni 🖋️ Écrire ni livres de contenu ; recettes par fusion, plafond de récits).
# Tenanciers génériques `pnj:marchand_bibliotheque` / `…_grande_bibliotheque`, Lignées tirées à
# chances égales (deux différentes), noms du répertoire du recrutement.
#
# DEUX temps, sans jamais importer une image manquante :
#   1. python dev/gen_bibliotheques_lutecia.py
#        → dev/batch/lutecia/images/bibliotheques_lot.json (portrait et façade PROVISOIRES : noms
#          au motif générique, fichiers absents — c'est l'entrée du lot d'images, pas un import)
#      python dev/gen_images_magasins.py preparer --cite lieu:lutecia --lot dev/batch/lutecia/images/bibliotheques_lot.json
#      python dev/gen_images_magasins.py avancer --cite lieu:lutecia   (PAYANT, batch ; à rejouer jusqu'à « Terminé »)
#   2. python dev/gen_bibliotheques_lutecia.py
#        → les portraits et façades du manifeste sont là : jsons/bibliotheques_lutecia_a_importer.json
#          (2 lieux + 2 connexions), UN SEUL fichier à importer (CLAUDE.md §18).
#
# ⚠️ Cases : région de la VILLE (`dev/region_ville.js`, comme 📍), étalées loin des portes ET des
# boutiques déjà posées (les toponymes d'enseigne de Lutecia ne suivent pas la géographie).
# ⚠️ Validation et forme des docs : `gen_magasins.construire` (refus sur `_id` pris, case ≠ 1…).
# Tirages seedés : relancer sur le même dump redonne les mêmes lieux.

import json
import os
import random
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gen_magasins  # noqa: E402
import gen_spec_rhemi as spec_outils  # noqa: E402

CITE = "lieu:lutecia"
GRAINE = 20261215
SORTIE = os.path.join("jsons", "bibliotheques_lutecia_a_importer.json")
DOSSIER_BATCH = os.path.join(RACINE, "dev", "batch", "lutecia", "images")
LOT = os.path.join(DOSSIER_BATCH, "bibliotheques_lot.json")
MANIFESTE = os.path.join(DOSSIER_BATCH, "manifeste.json")
DOSSIER_PNJ = os.path.join(RACINE, "templates", "resources", "pnj")
DOSSIER_TOWNS = os.path.join(RACINE, "templates", "resources", "towns")

# (catégorie, enseigne) — validé par l'auteur le 15/12/2026. Le toponyme final est un quartier connu
# de `gen_images_magasins.QUARTIERS_EN` : il situe la façade.
BIBLIOTHEQUES = [
	("bibliotheque", "Le Lutrin des Écoles"),
	("grande_bibliotheque", "La Grande Bibliothèque du Palais"),
]
# Mêmes Lignées que `gen_images_magasins.LIGNEES_TIRAGE` (chances égales, consigne du 10/10).
LIGNEES = ["humain", "elfe", "nain", "hobbit", "ogre"]


def lieu_id(label):
	return "lieu:" + gen_magasins.slug_lieu(label)


def tirer_tenanciers(rng):
	"""PURE. [(race, sexe)] pour chaque bibliothèque : Lignées DIFFÉRENTES, sexe au hasard."""
	races = rng.sample(LIGNEES, len(BIBLIOTHEQUES))
	return [(r, rng.choice("MF")) for r in races]


def provisoires(cat, race, sexe):
	"""PURE. (portrait, image) provisoires : le motif générique porte Lignée et sexe jusqu'au lot
	d'images (`gen_images_magasins.entrees_de_cite`), la tige de l'image nomme la façade générée
	(`base_image` → `<cat>_europe_lutecia`)."""
	r = "humaine" if race == "humain" and sexe == "F" else race
	return f"marchand_{r}_{sexe.lower()}_{cat}00.jpg", f"{cat}_europe00.webp"


def images_generees(manifeste, lid, fichiers_pnj, fichiers_towns):
	"""PURE. (portrait, façade) générés pour `lid` d'après le manifeste du lot d'images, seulement
	si les DEUX fichiers sont sur le disque ; sinon None."""
	portrait = ((manifeste or {}).get("portraits") or {}).get(lid)
	image = ((manifeste or {}).get("images") or {}).get(lid)
	if portrait in fichiers_pnj and image in fichiers_towns:
		return portrait, image
	return None


def cases_libres(docs, cite_doc, region_fn):
	"""Deux cases de la ville, loin des portes et des boutiques posées (`region_fn` injectée)."""
	occupees = []
	for c in docs:
		if isinstance(c, dict) and c.get("type") == "connection":
			for n in c.get("nodes") or []:
				if n.get("lieu") == CITE and isinstance(n.get("pos"), list):
					occupees.append(tuple(n["pos"]))
	portes = [list(p) for p in occupees]
	region = region_fn(cite_doc, portes)
	prises = set(occupees)
	candidats = sorted((tuple(c) for c in region["cases"] if tuple(c) not in prises),
					   key=lambda c: (c[1], c[0]))
	return spec_outils.etaler(candidats, len(BIBLIOTHEQUES), deja=sorted(prises)), region


def construire(docs, fichiers_pnj, fichiers_towns, repertoire, manifeste, region_fn):
	"""PURE (région injectée). Rend (docs, rapport, complet) : `complet` = portraits et façades
	générés pour les deux lieux, le lot est alors importable."""
	par_id = {d.get("_id"): d for d in docs if isinstance(d, dict) and d.get("_id")}
	cite = par_id.get(CITE)
	if not cite:
		raise SystemExit(f"ERREUR : {CITE} absent du dump.")
	for cat, _ in BIBLIOTHEQUES:
		if f"pnj:marchand_{cat}" not in par_id:
			raise SystemExit(f"ERREUR : pnj:marchand_{cat} absent du dump.")
	rng = random.Random(GRAINE)
	tenanciers = tirer_tenanciers(rng)
	cases, region = cases_libres(docs, cite, region_fn)
	noms_pris = {e.get("nom") for d in docs if isinstance(d, dict) and isinstance(d.get("pnj"), list)
				 for e in d["pnj"] if isinstance(e, dict) and e.get("nom")}
	magasins, rapport, complet = [], [], True
	for (cat, label), (race, sexe), (x, y) in zip(BIBLIOTHEQUES, tenanciers, cases):
		lid = lieu_id(label)
		nom = spec_outils.tirer_nom(race, sexe, rng, repertoire, noms_pris)
		faites = images_generees(manifeste, lid, set(fichiers_pnj), set(fichiers_towns))
		portrait, image = faites or provisoires(cat, race, sexe)
		complet = complet and bool(faites)
		magasins.append({"categorie": cat, "label": label, "image": image, "pos": [x, y],
						 "nom": nom, "portrait": portrait})
		rapport.append(f"  {cat:20} {label:34} [{x:2},{y:2}]  {nom} ({race} {sexe})  "
					   f"{'images générées' if faites else 'images À GÉNÉRER'}")
	res = gen_magasins.construire(docs, {"cite": CITE, "magasins": magasins},
								  set(fichiers_towns) | {m["image"] for m in magasins})
	if res["erreurs"]:
		raise SystemExit("ERREUR :\n  " + "\n  ".join(res["erreurs"]))
	entete = f"région de la ville : {region['taille']} cases ({region['raison']})"
	return res["docs"], [entete] + rapport + ["  ⚠ " + a for a in res["avertissements"]], complet


def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	import gen_orleans_magasins  # Node (`region_ville.js`) : import tardif, la logique pure s'en passe
	source = spec_outils._dump_le_plus_recent()
	repertoire = spec_outils.constantes_source(
		os.path.join(RACINE, "utils", "recrutement.py"),
		{"PRENOMS", "NOMS", "PRENOM_RACE_MUTUALISEE", "PRENOM_MUTUALISE_PROBA"})
	manifeste = None
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			manifeste = json.load(f)
	docs, rapport, complet = construire(spec_outils.charger(source), os.listdir(DOSSIER_PNJ),
										os.listdir(DOSSIER_TOWNS), repertoire, manifeste,
										gen_orleans_magasins.region_ville)
	print(f"relu {os.path.relpath(source, RACINE)}")
	for ligne in rapport:
		print(ligne)
	if complet:
		chemin = os.path.join(RACINE, SORTIE)
	else:
		os.makedirs(DOSSIER_BATCH, exist_ok=True)
		chemin = LOT
	with open(chemin, "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print(f"{len(docs)} docs → {os.path.relpath(chemin, RACINE).replace(os.sep, '/')}")
	if not complet:
		lot = os.path.relpath(LOT, RACINE).replace(os.sep, "/")
		print("Images à générer, PAS d'import pour l'instant :\n"
			  f"  python dev/gen_images_magasins.py preparer --cite {CITE} --lot {lot}\n"
			  f"  python dev/gen_images_magasins.py avancer --cite {CITE}   (rejouer jusqu'à « Terminé »)\n"
			  "  puis relancer ce script.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
