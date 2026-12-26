#!/usr/bin/env python
# dev/gen_archives_akashiques.py
# Archives akashiques (rang S+) : la cime d'Yggdrasil, les trois étages, leurs liaisons, la feuille pliée.
# Aucun texte de livre ici : ils se lisent dans docs/ à l'ouverture (utils/archives.py). Images :
# dev/gen_images_archives.py. Conception : docs/plan_archives_akashiques.md.
#
#   python dev/gen_archives_akashiques.py   → jsons/archives_akashiques_a_importer.json (delta contre le dernier dump)

import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from dev.dumps import dernier_dump  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "archives_akashiques_a_importer.json")
PIED, CIME = "lieu:pied_de_l_arbre", "lieu:cime_d_yggdrasil"
MONDE, LUI, BLANC = "lieu:archives_akashiques_1", "lieu:archives_akashiques_2", "lieu:archives_akashiques_3"

# ── Grilles (0 = plein, 1 = sol), écrites en dur : ces cartes ne viennent d'aucune image ─
L1, H1 = 20, 14
RAYONS_X = (3, 6, 9, 12, 15)                 # colonnes des rayonnages, dos au milieu
HAUT, BAS = range(1, 6), range(8, 13)        # rangs des rayonnages ; 6 et 7 = allée centrale
ENTREE_1, ESCALIER_1 = [1, 6], [18, 7]

L3, H3 = 40, 14
RAYONS_3 = (4, 8)
PUPITRE = (11, 5)
ENTREE_3 = [1, 6]
# Colonne où il cesse d'avancer : le dernier rayonnage (8) et le pupitre (11) sont sortis de l'écran, même
# large (la carte montre 15 cases sur son petit côté, donc jusqu'à 13 ou 14 de chaque côté en 16/9).
SEUIL_BLANC = 26

LC, HC = 15, 9
CIME_ARRIVEE, CIME_PORTAIL = [7, 8], [7, 1]


def grille_bibliotheque() -> list:
	g = [[1 if 0 < x < L1 - 1 and 0 < y < H1 - 1 else 0 for x in range(L1)] for y in range(H1)]
	for x in RAYONS_X:
		for y in (*HAUT, *BAS):
			g[y][x] = 0
	return g


def travees_bibliotheque() -> list:
	"""Quarante travées de deux cases, meuble après meuble, de l'entrée vers l'escalier."""
	out = []
	for x in RAYONS_X:
		for cote in (x - 1, x + 1):
			for a, b in ((4, 5), (1, 2), (8, 9), (11, 12)):
				out.append([[cote, a], [cote, b]])
	return out


def travees_de_lui() -> list:
	"""Mêmes travées, autre ordre : les livres forts d'abord, au bord de l'allée centrale ; la dernière au
	pied de l'escalier (le dernier livre y est toujours)."""
	t = travees_bibliotheque()
	bord = [v for v in t if v[0][1] in (4, 8)]
	fond = [v for v in t if v[0][1] not in (4, 8)]
	dernier = bord.pop()
	return bord + fond + [dernier]


def grille_blanc() -> list:
	g = [[1 if 0 < x < L3 - 1 and 0 < y < H3 - 1 else 0 for x in range(L3)] for y in range(H3)]
	for x in RAYONS_3:
		for y in (*HAUT, *BAS):
			g[y][x] = 0
	g[PUPITRE[1]][PUPITRE[0]] = 0
	return g


def travees_blanc() -> list:
	px, py = PUPITRE
	return [[[x, y] for x in (4 - 1, 4 + 1) for y in (4, 5, 8, 9)],
			[[x, y] for x in (8 - 1, 8 + 1) for y in (4, 5, 8, 9)],
			[[px, py + 1], [px - 1, py], [px + 1, py]]]


def grille_cime() -> list:
	"""Relevée sur l'image : on marche sur l'écorce des grosses branches, le portail est au cœur de la lueur."""
	return [[int(c == "#") for c in ligne] for ligne in (
		"...............",
		".......#.......",
		".......##...#..",
		".......##..#...",
		".....#######...",
		"..######..###..",
		"..##..##....#..",
		".......#.......",
		".....###.......")]


# ── Documents ───────────────────────────────────────────────────────────────────

def _cites_a_guilde(base) -> list:
	"""Cités dont un comptoir délivre le rang S+."""
	return sorted({d.get("lieu_parent") for d in base.values()
				   if d.get("type") == "lieu" and d.get("rang_max") == "S+" and d.get("lieu_parent")})


def _lien(a, pos_a, label_a, b, pos_b, label_b):
	"""⚠️ Le label d'un nœud est le bouton qui MÈNE à ce nœud (lu à l'autre bout)."""
	return {"_id": f"link:{b.split(':')[1]}_to_{a.split(':')[1]}", "type": "connection",
			"nodes": [{"lieu": a, "pos": pos_a, "label": label_a}, {"lieu": b, "pos": pos_b, "label": label_b}],
			"metadata": {"type": "chemin", "status": "ouvert"}}


def documents(base: dict) -> list:
	cites = _cites_a_guilde(base)
	fins = ("revenir", "transmettre", "garder", "chercher")
	return [
		{"_id": CIME, "type": "lieu", "label": "La cime", "image": "cime_d_yggdrasil01.webp", "categorie": "chemin",
		 "lieu_parent": PIED,
		 "texte": "Les dernières branches. Un aigle tient la plus haute, et ne répond pas à ce qu'un écureuil lui crie d'en bas. "
				  "Autour, du vent, et Telluris, sans une muraille. Entre deux rameaux, un portail blanc. Il ne fait pas d'ombre.",
		 "dimensions": {"x": LC, "y": HC}, "cells": grille_cime(), "nav": {}, "tags": ["yggdrasil", "exterieur"],
		 "acces": {"cycle": 1, "refus": "Les branches montent plus haut que vos bras. L'écorce est lisse : rien, encore, "
										"ne vous y porte.",
				   "conditions": [
					   {"lieu_visite": {"lieu": "lieu:puits_d_urd"}},
					   {"ou": [{"quete_reussie": {"id": "quete:graver_la_baguette"}},
							   {"quete_reussie": {"id": "quete:laisser_la_baguette_vierge"}}]},
					   {"ou": [{"rang_min": {"cite": c, "rang": "S+"}} for c in cites]}]}},
		{"_id": MONDE, "type": "lieu", "label": "Les Archives", "image": "archives_akashiques01.webp", "categorie": "chemin",
		 "lieu_parent": CIME,
		 "texte": "Des rayons de bois clair, droits, qui continuent là où les murs devraient être. Pas de poussière. Au fond "
				  "d'une allée, un livre se remet seul en place. Au bout, un escalier tourne sur lui-même.",
		 "dimensions": {"x": L1, "y": H1}, "cells": grille_bibliotheque(), "nav": {}, "tags": ["interieur"],
		 "archives": {"etage": 1, "travees": travees_bibliotheque()}},
		{"_id": LUI, "type": "lieu", "label": "Les Archives, à l'étage", "image": "archives_akashiques01.webp",
		 "categorie": "chemin", "lieu_parent": MONDE, "modele": MONDE,
		 "texte": "Les mêmes rayons, plus serrés. Les dos sont usés à hauteur de main. C'est toujours la même main.",
		 "tags": ["interieur"], "archives": {"etage": 2, "travees": travees_de_lui()}},
		{"_id": BLANC, "type": "lieu", "label": "Les derniers rayonnages", "image": "archives_akashiques_blanc01.webp",
		 "categorie": "chemin", "lieu_parent": LUI,
		 "texte": "Deux meubles, un pupitre, et du marbre. Les joints des dalles pâlissent en s'éloignant. Plus loin, on ne "
				  "les voit plus.",
		 "dimensions": {"x": L3, "y": H3}, "cells": grille_blanc(), "nav": {}, "tags": ["interieur"],
		 "acces": {"cycle": 1, "refus": "En haut de l'escalier, un mur. Blanc, lisse, sans porte. Il est tiède.",
				   "conditions": [{"quete_reussie": {"id": f"quete:apres_le_blanc_{f}", "attendu": False}} for f in fins]},
		 "archives": {"etage": 3, "travees": travees_blanc(), "blanc": SEUIL_BLANC,
					  "sortie": {"lieu": CIME, "position": {"x": CIME_PORTAIL[0], "y": CIME_PORTAIL[1] + 1}}}},
		_lien(PIED, [0, 0], "Redescendre au pied de l'arbre", CIME, CIME_ARRIVEE, "Monter jusqu'à la cime"),
		_lien(CIME, CIME_PORTAIL, "Ressortir par le portail blanc", MONDE, ENTREE_1, "Passer le portail blanc"),
		_lien(MONDE, ESCALIER_1, "Redescendre l'escalier en colimaçon", LUI, ENTREE_1, "Monter l'escalier en colimaçon"),
		_lien(LUI, ESCALIER_1, "Redescendre l'escalier", BLANC, ENTREE_3, "Monter encore"),
		{"_id": "item:une_phrase_pliee", "type": "item", "nom": "Une phrase pliée", "icon": "📄", "categorie": "livre",
		 "sous_categorie": "livre_ecrit", "rarete": "unique", "slots": [], "poids": 0,
		 "description": "Une feuille pliée en quatre. Il n'y a rien d'écrit dessus."},
	]


def delta(docs, base) -> list:
	def nu(d):
		return {k: v for k, v in (d or {}).items() if k != "_rev"}
	return [d for d in docs if nu(d) != nu(base.get(d["_id"]))]


def generer(base: dict) -> list:
	"""Docs neufs ou à compléter : un doc déjà en base garde ses retouches (image, texte, tags…), seuls ses
	champs absents sont ajoutés."""
	return delta([{**d, **{k: v for k, v in (base.get(d["_id"]) or {}).items() if k != "_rev"}} for d in documents(base)], base)


def controler(docs, base) -> list:
	from utils import acces, archives
	monde = {**base, **{d["_id"]: d for d in docs}}
	fautes = list(archives.fautes())
	for d in docs:
		if d["_id"] in base and base[d["_id"]].get("type") != d["type"]:
			fautes.append(f"collision d'_id : {d['_id']}")
		if d.get("type") == "connection":
			for n in d["nodes"]:
				l = monde.get(n["lieu"])
				grille = (monde.get((l or {}).get("modele")) or l or {}).get("cells")
				if not l or (grille and grille[n["pos"][1]][n["pos"][0]] != 1):
					fautes.append(f"{d['_id']} : nœud {n['lieu']} {n['pos']} impraticable")
		if d.get("acces"):
			fautes += [f"{d['_id']} : {x}" for x in acces.conditions_invalides(d)]
	if not _cites_a_guilde(base):
		fautes.append("aucun comptoir ne délivre le rang S+ : la cime serait fermée à tous")
	return fautes


def main():
	base = {d["_id"]: d for d in json.load(open(dernier_dump(), encoding="utf-8"))["docs"]}
	fautes = controler(documents(base), base)
	if fautes:
		print("\n".join(fautes))
		sys.exit(1)
	docs = generer(base)
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump({"docs": docs}, f, ensure_ascii=False, indent=1)
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main()
