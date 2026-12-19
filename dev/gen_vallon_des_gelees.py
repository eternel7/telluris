#!/usr/bin/env python
# dev/gen_vallon_des_gelees.py
# Le vallon des Gelées (Auteur, 12/12/2026) : un donjon NATUREL à étages, juste à côté d'Auxerre, pour débutants.
#   · Entrée sur la carte de France en ENTREE_FRANCE (51,18), case libre au nord-est d'Auxerre (50,19) : aucun autre
#     lien n'y est posé (Escolives (50,20), Dun-les-Places (52,21) — contrôlé par `controler`).
#   · Trois étages, un seul combat (`mode: "etages"`), sans gardien ni mandat, grade novice → apprenti :
#       1. La prairie des Cornus      — lapins cornus
#       2. Le sous-bois suintant      — lapins cornus et slimes
#       3. Le creux de la Mère-gelée  — la Mère-gelée (boss 2×2) et trois slimes, composition fixe
#   · Le creux ressort droit sur la France : `"bouton": false` sur le nœud de la France (sinon la carte de France
#     afficherait un bouton vers l'étage 3, cf. tests/retours_donjon.py).
#   · Espèces existantes (`espece:lapin_cornu`, `espece:slime`, `espece:mere_gelee`) : rien de neuf au bestiaire.
#
# Images : cartes de combat déjà au dépôt, inutilisées par tout lieu, recopiées en .webp sous le nom des étages
# (map0024.webp → prairie, foret_riviere0001.png → sous-bois, map0001.webp réduite à 1260 px → creux).
# ⚠️ Grilles PROVISOIRES : prairie et sous-bois = première passe de `dev/gen_grille_image.py --profil=foret
# --connexite`, creux = clairière tracée à la main (ellipse). À recaler dans l'éditeur : une grille, une case de
# passage déjà en base y font foi, le générateur ne les écrase pas.
#
#   python dev/gen_vallon_des_gelees.py [dump.json]   → jsons/vallon_des_gelees_a_importer.json (delta seul)

import copy
import glob
import json
import os
import sys
from collections import deque

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from utils import grille_image  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "vallon_des_gelees_a_importer.json")

FRANCE, AUXERRE = "lieu:france", "lieu:auxerre"
LAPIN, SLIME, MERE = "espece:lapin_cornu", "espece:slime", "espece:mere_gelee"
REQUIS = (FRANCE, AUXERRE, LAPIN, SLIME, MERE)

DONJON_ID = "donjon:vallon_des_gelees"
PRAIRIE = "lieu:vallon_des_gelees_prairie"
SOUS_BOIS = "lieu:vallon_des_gelees_sous_bois"
CREUX = "lieu:vallon_des_gelees_creux"

ENTREE_FRANCE = [51, 18]

# Grade novice → apprenti (`profil.niveau`), en cascade sur toutes les salles.
NIVEAU_MIN, NIVEAU_MAX = 1, 2

# ── Grilles (0 inaccessible, 1 libre, 3 falaise / fourré) ───────────────────────────────────────
GRILLE_PRAIRIE = """
00001113330000030000
00311111113033333300
00311111111333333310
00001111111111333111
00001111111111331111
00011111111113311111
00111111111111111330
00111111111133113000
00111331111111103000
00010330111111113000
00000000111111311000
00000001111111331100
00000011111113331100
00000111111333311100
11111111113333111000
11111111133311111000
11111111133111131100
01100001133111000110
00000000033130000000
00000000003000000000
"""

GRILLE_SOUS_BOIS = """
111111011110300011111103303333
110001111011330011100001003333
300001130011003111111111131100
300111300111003311133331311133
300133301111111011330033111133
311133011111111111300001113113
310030111111111111100031100330
300011111111111111300331000033
000111111111111113003311000333
311111111111111110031111000003
310011111111111111111111130033
300001111111111011111111300333
100011111111111003311111000333
110111111111113033331111111133
311111111330133333301113111113
111111110333113311111103333113
111333330333113313331330330303
"""

GRILLE_CREUX = """
0000000000000000
0000000000000000
0000000110000000
0000011111100000
0000111111110000
0000111111110000
0001111111111000
0001111111111000
0011111111111100
0011111111111100
0011111111111100
0011111111111100
0011111111111100
0011111111111100
0011111111111100
0011111111111100
0001111111111000
0001111111111000
0000111111110000
0000111111110000
0000011111100000
0000000110000000
0000000000000000
0000000000000000
"""


def grille(texte):
	return [[int(c) for c in ligne] for ligne in texte.split()]


def nav_de(cells):
	"""Murs diagonaux seuls : on ne frôle pas l'angle d'un fourré (`grille_image.fermer_coins`)."""
	nav = {}
	grille_image.fermer_coins(cells, nav)
	return nav


# Étages, dans l'ordre de la descente. `cases` : passages de l'étage (première pose ; la base fait foi ensuite).
ETAGES = [
	{"_id": PRAIRIE, "label": "La prairie des Cornus", "image": "vallon_des_gelees_prairie.webp",
	 "grille": GRILLE_PRAIRIE, "tags": ["donjon", "prairie", "plaine", "riviere"],
	 "salle": {"especes": [LAPIN], "nb_monstres": 4}},
	{"_id": SOUS_BOIS, "label": "Le sous-bois suintant", "image": "vallon_des_gelees_sous_bois.webp",
	 "grille": GRILLE_SOUS_BOIS, "tags": ["donjon", "foret", "bois", "humide", "couvert"],
	 "salle": {"especes": [LAPIN, SLIME], "nb_monstres": 5}},
	{"_id": CREUX, "label": "Le creux de la Mère-gelée", "image": "vallon_des_gelees_creux.webp",
	 "grille": GRILLE_CREUX, "tags": ["donjon", "foret", "clairiere", "humide"],
	 "salle": {"especes": [MERE, SLIME], "composition": {MERE: 1, SLIME: 3}}},
]

# Liens : (id, nœud A, nœud B, type). Le label d'un nœud = le bouton lu à l'AUTRE bout (CLAUDE.md §11 bis).
LIENS = [
	("link:france_to_vallon_des_gelees_prairie",
	 {"lieu": FRANCE, "pos": ENTREE_FRANCE, "label": "Repasser le portail"},
	 {"lieu": PRAIRIE, "pos": [5, 1], "label": "Franchir le portail du vallon"}, "descente"),
	("link:vallon_des_gelees_prairie_to_sous_bois",
	 {"lieu": PRAIRIE, "pos": [0, 15], "label": "Revenir à la prairie"},
	 {"lieu": SOUS_BOIS, "pos": [1, 9], "label": "Gagner le sous-bois"}, "descente"),
	("link:vallon_des_gelees_sous_bois_to_creux",
	 {"lieu": SOUS_BOIS, "pos": [17, 0], "label": "Remonter vers le sous-bois"},
	 {"lieu": CREUX, "pos": [7, 21], "label": "Descendre dans le creux"}, "descente"),
	# Sortie du dernier étage : à sens unique (aucun bouton depuis la France).
	("link:vallon_des_gelees_creux_to_france",
	 {"lieu": CREUX, "pos": [8, 2]},
	 {"lieu": FRANCE, "pos": ENTREE_FRANCE, "label": "Ressortir du vallon", "bouton": False}, "passage"),
]

DESCRIPTION = (
	"Un portail naturel ouvert sous les feuillus, à un jet de pierre de la route d'Auxerre. Derrière, une prairie où "
	"paissent des lapins à corne, un sous-bois dont chaque feuille suinte, puis un creux où quelque chose de très gros "
	"se gonfle et se dégonfle dans le noir. Ce qui en sort ne dépasse guère la lisière : les aspirants d'Auxerre y "
	"font leurs premières armes.")


def sans_rev(doc):
	doc = copy.deepcopy(doc)
	doc.pop("_rev", None)
	return doc


def etage_doc(e, par_id):
	cells = grille(e["grille"])
	doc = {"_id": e["_id"], "type": "lieu", "label": e["label"], "image": e["image"], "categorie": "battle_map",
		   "dimensions": {"x": len(cells[0]), "y": len(cells)}, "tags": list(e["tags"]),
		   "cells": cells, "nav": nav_de(cells)}
	base = par_id.get(e["_id"])
	if base:
		# Retouches de l'éditeur : grille, dimensions, image et tags de la base font foi.
		for cle in ("cells", "nav", "dimensions", "image", "tags"):
			if cle in base:
				doc[cle] = copy.deepcopy(base[cle])
		for cle, val in base.items():
			if cle not in doc and cle != "_rev":
				doc[cle] = copy.deepcopy(val)
	return doc


def donjon_doc(par_id):
	doc = {"_id": DONJON_ID, "type": "donjon", "nom": "Le vallon des Gelées", "description": DESCRIPTION,
		   "portail": FRANCE, "mode": "etages", "niveau_min": NIVEAU_MIN, "niveau_max": NIVEAU_MAX,
		   "battle_maps": [dict({"lieu": e["_id"]}, **copy.deepcopy(e["salle"])) for e in ETAGES]}
	base = par_id.get(DONJON_ID)
	for cle, val in (base or {}).items():
		if cle not in doc and cle != "_rev":
			doc[cle] = copy.deepcopy(val)    # musique posée ensuite, etc.
	return doc


def liens(par_id):
	docs = []
	for lid, a, b, type_ in LIENS:
		doc = {"_id": lid, "type": "connection", "nodes": [dict(a), dict(b)],
			   "metadata": {"type": type_, "status": "ouvert"}}
		base = par_id.get(lid)
		if base:
			# Une case déplacée dans l'éditeur fait foi.
			pos_base = {n.get("lieu"): n.get("pos") for n in base.get("nodes") or [] if n.get("pos") is not None}
			for n in doc["nodes"]:
				if n["lieu"] in pos_base:
					n["pos"] = list(pos_base[n["lieu"]])
		docs.append(doc)
	return docs


def generer(par_id):
	manquants = [r for r in REQUIS if r not in par_id]
	if manquants:
		raise SystemExit(f"ERREUR : absent(s) du dump : {', '.join(manquants)}")
	return [donjon_doc(par_id)] + [etage_doc(e, par_id) for e in ETAGES] + liens(par_id)


# ── Contrôles (refus du générateur) ─────────────────────────────────────────────────────────────

def _praticable(cells, pos):
	x, y = pos
	return 0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x] == grille_image.TERRAIN_LIBRE


def atteignables(cells, nav, depart):
	"""Cases atteignables à pied depuis `depart` (règle d'exploration, `grille_image.pas_praticable`)."""
	vus, file = {tuple(depart)}, deque([tuple(depart)])
	while file:
		x, y = file.popleft()
		for dx, dy in grille_image.VOISINS:
			n = (x + dx, y + dy)
			if n not in vus and grille_image.pas_praticable(cells, nav, x, y, dx, dy):
				vus.add(n)
				file.append(n)
	return vus


def controler(docs, par_id):
	fautes = []
	tous = {**par_id, **{d["_id"]: d for d in docs}}
	ids = [d["_id"] for d in docs]
	fautes += [f"_id en double : {i}" for i in set(ids) if ids.count(i) > 1]
	# Aucun nouvel _id ne prend celui d'un doc d'une autre nature.
	for d in docs:
		b = par_id.get(d["_id"])
		if b and b.get("type") != d.get("type"):
			fautes.append(f"{d['_id']} : collision avec un doc de type {b.get('type')}")
	# Cases de passage praticables, et tous les passages d'un étage reliés entre eux.
	connexions = [d for d in docs if d.get("type") == "connection"]
	for e in ETAGES:
		lieu = tous[e["_id"]]
		cases = [n["pos"] for c in connexions for n in c["nodes"] if n["lieu"] == e["_id"]]
		for p in cases:
			if not _praticable(lieu["cells"], p):
				fautes.append(f"{e['_id']} : case de passage {p} non praticable")
		if cases and all(_praticable(lieu["cells"], p) for p in cases):
			zone = atteignables(lieu["cells"], lieu.get("nav") or {}, cases[0])
			fautes += [f"{e['_id']} : {p} injoignable depuis {cases[0]}" for p in cases if tuple(p) not in zone]
	# Sur la France, l'entrée ne se superpose à aucun autre lieu.
	nos_liens = {c["_id"] for c in connexions}
	for d in tous.values():
		if d.get("type") != "connection" or d["_id"] in nos_liens:
			continue
		for n in d.get("nodes") or []:
			if n.get("lieu") == FRANCE and list(n.get("pos") or []) == ENTREE_FRANCE:
				fautes.append(f"France {ENTREE_FRANCE} déjà prise par {d['_id']}")
	return fautes


def dernier_dump(argv):
	if len(argv) > 1:
		return argv[1]
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("Aucun dump jsons/telluris-dump-*.json")
	return dumps[-1]


def main(argv):
	with open(dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	sortie = [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]
	if not sortie:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(sortie, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(sortie)} docs → {os.path.relpath(SORTIE, RACINE)}")
	for d in sortie:
		print("  ", d["_id"])


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
