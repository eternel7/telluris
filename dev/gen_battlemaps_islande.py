#!/usr/bin/env python
# dev/gen_battlemaps_islande.py
# Quatre cartes de combat des sols d'Islande (demande du 05/12/2026). Avant elles, aucune battle map ne portait
# les `terrain_tags` des zones islandaises : `combat.select_battle_map` retombait sur un tirage uniforme, et une
# forêt d'Auxerre sortait en pleine lande. Chaque carte porte les tags des zones qu'elle sert :
#   lande de mousse   ← zone:lande, zone:tourbiere, zone:lande_arctique (lande)
#   champ de lave     ← zone:volcan, zone:source_thermale
#   front du glacier  ← zone:glacier, zone:lande_arctique, zone:mer_froide (froid)
#   grève du fjord    ← zone:fjord, zone:falaise_cotiere
#
# UNE SOURCE pour la grille et l'image : `SOLS[cle]["scene"]` décrit la disposition que la grille relève, et
# dev/gen_images_quetes_islande.py en tire son prompt. La grille est à retoucher dans l'éditeur une fois
# l'image générée ; retouchée, celle de la base fait foi (`garder_grilles_de_la_base`).
#
#   python dev/gen_battlemaps_islande.py [dump.json]   → jsons/battlemaps_islande_a_importer.json (delta seul)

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
G = _charger("gen_quetes_de_l_hekla")   # _spans, _poser, _rect, _principale (grille 30 × 17)

SORTIE = os.path.join(RACINE, "jsons", "battlemaps_islande_a_importer.json")
L, H = G.L_CARTE, G.H_CARTE


def _sol():
	return G._spans({y: [(0, L - 1)] for y in range(H)})


def _ligne(x0, y0, x1, y1, epaisseur=1):
	"""Cases d'un segment (pas de Bresenham simplifié), épaissi vers la droite."""
	n = max(abs(x1 - x0), abs(y1 - y0), 1)
	cases = set()
	for i in range(n + 1):
		x = round(x0 + (x1 - x0) * i / n)
		y = round(y0 + (y1 - y0) * i / n)
		for e in range(epaisseur):
			cases.add((x + e, y))
	return sorted(cases)


# 0 = infranchissable (roche, lave, crevasse, eau profonde) · 1 = sol · 3 = tourbière, boue · 5 = eau peu profonde.

def grille_lande():
	g = _sol()
	blocs = (G._rect(4, 6, 2, 4) + G._rect(20, 23, 2, 3) + G._rect(12, 13, 12, 14) + G._rect(24, 26, 10, 12)
			 + G._rect(1, 2, 12, 13))
	G._poser(g, blocs, 0)
	G._poser(g, G._rect(16, 17, 0, H - 1), 5)
	G._poser(g, G._rect(7, 11, 7, 9), 3)
	return G._principale(g)


def grille_lave():
	g = _sol()
	G._poser(g, _ligne(2, 1, 11, 9, epaisseur=2) + G._rect(19, 20, 0, 6), 0)
	G._poser(g, G._rect(13, 15, 3, 4) + G._rect(26, 28, 3, 5), 0)
	G._poser(g, G._rect(22, 25, 11, 13) + G._rect(7, 9, 13, 14), 5)
	return G._principale(g)


def grille_glacier():
	g = _sol()
	G._poser(g, G._rect(1, 6, 3, 3) + G._rect(2, 8, 8, 8) + G._rect(0, 5, 13, 13), 0)
	G._poser(g, G._rect(10, L - 1, 9, 10), 5)
	G._poser(g, G._rect(15, 16, 4, 5) + G._rect(22, 23, 2, 3) + G._rect(19, 20, 13, 14) + G._rect(26, 27, 12, 13), 0)
	return G._principale(g)


def grille_greve():
	g = _sol()
	G._poser(g, G._rect(0, L - 1, 0, 2), 0)
	G._poser(g, G._rect(0, 25, 3, 4), 5)
	G._poser(g, G._rect(26, L - 1, 0, H - 1), 0)
	G._poser(g, G._rect(6, 7, 7, 8) + G._rect(17, 18, 6, 7) + G._rect(12, 14, 12, 13) + G._rect(20, 22, 10, 11), 0)
	return G._principale(g)


SOLS = {
	"lande": {
		"id": "lieu:islande_lande_de_mousse", "image": "islande_lande_de_mousse01.webp",
		"label": "Une lande de mousse sur une vieille coulée de lave",
		"tags": ["lande", "bruyere", "brume", "toundra", "tourbiere", "marais", "boue"],
		"grille": grille_lande,
		"scene": "d'une lande d'Islande sur une très vieille coulée de lave, en format paysage large 16:9, vue de "
				 "dessus. Le sol est un tapis épais de mousse vert-gris et de bruyère basse, avec des touffes "
				 "d'herbe jaunie et quelques plaques de brume au ras du sol. Cinq groupes de gros blocs de lave "
				 "noire boursouflée, couverts de mousse : en haut à gauche, en haut à droite, au milieu du bas, à "
				 "droite du milieu, et dans le coin en bas à gauche. Un ruisseau clair et peu profond, au lit de "
				 "galets, traverse toute la carte de haut en bas, un peu à droite du centre. À gauche du centre, "
				 "une petite tourbière brune et spongieuse aux flaques sombres. Lumière grise et douce d'un ciel "
				 "couvert.",
	},
	"lave": {
		"id": "lieu:islande_champ_de_lave", "image": "islande_champ_de_lave01.webp",
		"label": "Un champ de lave fumant",
		"tags": ["volcan", "lave", "cendre", "roche", "vapeur", "source"],
		"grille": grille_lave,
		"scene": "d'un champ de lave récent sur les pentes d'un volcan d'Islande, en format paysage large 16:9, "
				 "vue de dessus. Le sol est une croûte de lave noire et de cendre, praticable, craquelée en "
				 "plaques. Une large fissure rougeoyante de lave en fusion descend en diagonale depuis le coin en "
				 "haut à gauche jusqu'au milieu de la moitié gauche ; une seconde fissure étroite et rougeoyante "
				 "descend verticalement du bord supérieur, juste à droite du centre, jusqu'au milieu de la "
				 "hauteur. Deux amas d'orgues de basalte en colonnes hexagonales : un petit au-dessus du centre, "
				 "un autre en haut à droite. Deux bassins d'eau chaude laiteuse et bleu clair, fumants, cerclés "
				 "de dépôts jaunes de soufre : un grand en bas à droite, un petit en bas à gauche. Des panaches de "
				 "vapeur légers, une lumière orangée qui monte des fissures.",
	},
	"glacier": {
		"id": "lieu:islande_front_du_glacier", "image": "islande_front_du_glacier01.webp",
		"label": "Au pied du front d'un glacier",
		"tags": ["glacier", "glace", "neige", "toundra", "froid", "montagne"],
		"grille": grille_glacier,
		"scene": "du pied d'un glacier d'Islande, en format paysage large 16:9, vue de dessus. Le tiers gauche de "
				 "la carte est la surface de glace bleue et blanche du glacier, striée de bandes de cendre, rayée "
				 "de trois crevasses profondes et sombres, étroites et horizontales, l'une en haut, l'une au "
				 "milieu, l'une en bas. Le reste de la carte est une moraine de gravier gris et de neige "
				 "tassée, parsemée de touffes d'herbe rase. Un torrent de fonte laiteux et peu profond sort du "
				 "glacier et traverse la moraine de gauche à droite, juste sous le milieu de la carte. Quatre "
				 "gros blocs erratiques de roche grise sur la moraine : au-dessus du centre, en haut à droite, en "
				 "bas au centre-droit et en bas à droite. Lumière froide et blanche.",
	},
	"greve": {
		"id": "lieu:islande_greve_du_fjord", "image": "islande_greve_du_fjord01.webp",
		"label": "Une grève de sable noir au fond d'un fjord",
		"tags": ["fjord", "cote", "falaise", "rocher", "mer"],
		"grille": grille_greve,
		"scene": "d'une grève au fond d'un fjord d'Islande, en format paysage large 16:9, vue de dessus. Tout le "
				 "bord supérieur de la carte est la mer profonde, sombre et froide ; juste en dessous, une bande "
				 "d'eau peu profonde où roule l'écume vient lécher la plage. Le reste est une plage de sable noir "
				 "et de galets ronds, avec du bois flotté blanchi et des laisses d'algues. Tout le bord droit de "
				 "la carte est une haute falaise de basalte noir infranchissable, du haut jusqu'en bas. Trois "
				 "groupes de rochers noirs sur la plage : à gauche, au-dessus du centre et en bas au centre ; une "
				 "barque de pêche échouée et retournée, à droite du centre, un peu en dessous du milieu. Ciel "
				 "gris, lumière froide.",
	},
}


def docs():
	return [{"_id": s["id"], "type": "lieu", "label": s["label"], "image": s["image"], "categorie": "battle_map",
			 "dimensions": {"x": L, "y": H}, "cells": s["grille"](), "nav": {}, "tags": list(s["tags"])}
			for s in SOLS.values()]


def generer(par_id):
	return G.garder_grilles_de_la_base(docs(), par_id)


def controler(sortie):
	fautes = []
	for d in sortie:
		cells = d["cells"]
		praticables = sum(1 for ligne in cells for c in ligne if c in (1, 3, 5))
		if praticables < L * H // 2:
			fautes.append(f"{d['_id']} : {praticables} cases praticables seulement")
		if len(cells) != H or any(len(ligne) != L for ligne in cells):
			fautes.append(f"{d['_id']} : grille hors de {L} × {H}")
	ids = [d["_id"] for d in sortie]
	fautes += [f"_id en double : {i}" for i in set(ids) if ids.count(i) > 1]
	return fautes


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	sortie = generer(par_id)
	fautes = controler(sortie)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	sortie = [d for d in sortie if d["_id"] not in par_id or V.sans_rev(par_id[d["_id"]]) != d]
	if not sortie:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(sortie, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(sortie)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
