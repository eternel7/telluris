#!/usr/bin/env python
# dev/gen_portail_akureyri.py
# Le portail des Templiers entre Reykjavik et Akureyri (cadrage de l'Auteur, 05/12/2026). Le lore le dit « toujours
# actif, mais altéré : certains passages, devenus instables, ont été scellés » ; en jeu, rien n'existait.
#   · Une forteresse-portail à chaque bout : `lieu:forteresse_portail_d_akureyri` (Akureyri) et
#     `lieu:porte_du_nord_de_reykjavik` (Reykjavik), reliées par un lien `portail` — le passage qui a tenu.
#   · Les passages qui ont viré sont devenus deux portails de DONJON, scellés, un dans chaque forteresse.
#     Glace et feu, mythes nordiques adaptés : côté Akureyri, la brume de Niflheim (draugar, loups, revenants, et
#     un hrímþurs à la source de givre) ; côté Reykjavik, les braises de Muspell (salamandres, ifrits, et un fils
#     de Muspell au brasier). Donjons à ÉTAGES (deux étages, un seul combat), rang B de Reykjavik.
#   · On y entre par une COMMISSION D'ÉRADICATION de Hallveig, maîtresse de la Halle des Fumées
#     (`services.commission.donjons`), que le Templier de la forteresse vérifie (bloc `acces` de l'étage 1).
#   · Trois espèces neuves (hrímþurs, fils de Muspell, salamandre de braise), moteur de gen_monstres_legendes,
#     lignes ajoutées à gen_jetons_especes / gen_genres_especes / gen_capacites_monstres.
#
# Hallveig est RELUE puis passée par gen_quetes_islande.hallveig (ses corrections de dialogue) avant d'y ajouter le
# mandat : ce fichier peut s'importer après comme avant celui des quêtes d'Islande.
# Images : dev/gen_images_quetes_islande.py (clés `hrimthurs`, `muspell`, `salamandre`, `fort_*`, `templier_*`,
# `salle_*`), converties en .webp. Grilles relevées sans image : retouchées dans l'éditeur, celles de la base font foi.
#
#   python dev/gen_portail_akureyri.py [dump.json]   → jsons/portail_akureyri_a_importer.json (delta seul)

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
G = _charger("gen_quetes_de_l_hekla")
Q = _charger("gen_quetes_islande")
import gen_monstres_legendes as moteur  # noqa: E402
from gen_vampires import _attrs  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "portail_akureyri_a_importer.json")
noeud, choix, sans_rev = V.noeud, V.choix, V.sans_rev
L, H = G.L_CARTE, G.H_CARTE

REYKJAVIK, AKUREYRI = "lieu:reykjavik", "lieu:akureyri"
HALLVEIG = "pnj:hallveig_frodadottir"
GIVER = "bureau_maitre_guilde"                      # catégorie du bureau de Hallveig
RANG = "B"
RANG_B = {"cite": REYKJAVIK, "rang": RANG}
REQUIS = (REYKJAVIK, AKUREYRI, HALLVEIG, "espece:draugr", "espece:loup", "espece:revenant", "espece:ifrit")

FORT_A = "lieu:forteresse_portail_d_akureyri"
FORT_R = "lieu:porte_du_nord_de_reykjavik"
ORMR = "pnj:ormr_storolfsson"
STEINUNN = "pnj:steinunn_refsdottir"
PORTRAITS = {ORMR: "templier_ogre_m_forteresse_d_akureyri01.webp",
			 STEINUNN: "templier_elfe_f_porte_du_nord01.webp"}
IMG = {FORT_A: "forteresse_portail_d_akureyri01.webp", FORT_R: "porte_du_nord_de_reykjavik01.webp"}

# Cases des portes dans les cités (praticables, contrôlées) : première pose seulement, la base fait foi ensuite.
POS_FORT_A = (35, 24)        # Akureyri 64×64, au cœur de la ville, à l'est du port
POS_FORT_R = (47, 26)        # Reykjavik 88×48, dans les murs, côté nord

HRIMTHURS, MUSPELL, SALAMANDRE = "espece:hrimthurs", "espece:fils_de_muspell", "espece:salamandre_de_braise"

# ── Espèces neuves ──────────────────────────────────────────────────────────────────────────────
# _attrs = V, F, R, Ag, Vol, Int, Cha, Ch. Repères au rang B : minotaure (puits de Chartres) 50-80 de F,
# ifrit 50-80, troll 55-85. Les deux géants sont des bêtes de leur monde, sans kit (pas `humanoide`).
NOUVELLES = {
	"hrimthurs": {
		"nom": "Hrímþurs",
		"description": "Un géant de givre, deux fois haut comme un homme, la peau bleu-gris couverte d'une croûte de "
					   "glace qui craque à chaque pas. Son souffle gèle l'herbe sur trois pas. Les sagas disent que "
					   "les premiers géants sont nés de la glace de Niflheim fondue par le feu de Muspell ; les "
					   "Architectes disent que ce qui sort du passage scellé d'Akureyri n'a lu aucune saga.",
		"base_attributes": _attrs((5, 7), (65, 85), (60, 85), (10, 25), (45, 65), (15, 30), (0, 0), (30, 45)),
		"tags": ["monstre", "geant", "froid", "magique"],
		"butin": ("carcasse", [500, 800], "rare"),
		"son": None,
		"fond": "magenta",
		"visuel": "",  # prompt : dev/gen_images_quetes_islande.py
	},
	"fils_de_muspell": {
		"nom": "Fils de Muspell",
		"description": "Un géant de braise, noir comme une coulée refroidie, que des fissures rouges parcourent du "
					   "crâne aux talons. Là où il marche, la cendre s'allume. Les sagas en font l'armée qui "
					   "brûlera le monde à la fin des temps ; les Templiers de Reykjavik en ont vu un passer le "
					   "sceau, une nuit, et n'ont jamais dit combien ils étaient à la porte au matin.",
		"base_attributes": _attrs((5, 7), (65, 85), (55, 80), (15, 30), (50, 70), (15, 30), (0, 0), (30, 45)),
		"tags": ["monstre", "geant", "feu", "magique"],
		"butin": ("carcasse", [450, 750], "rare"),
		"son": None,
		"fond": "vert vif",
		"visuel": "",
	},
	"salamandre_de_braise": {
		"nom": "Salamandre de braise",
		"description": "Un lézard long comme un chien, dont la peau noire luit de veines orangées, et qui vit dans le "
					   "feu comme une truite dans un torrent. Les alchimistes en font l'esprit même du feu ; les "
					   "forgerons, une vermine qui mange le charbon. Elles chassent en bandes, et la cendre où elles "
					   "ont dormi reste chaude un jour entier.",
		"base_attributes": _attrs((6, 7), (20, 30), (20, 30), (40, 55), (20, 30), (5, 15), (0, 0), (20, 35)),
		"tags": ["monstre", "feu", "reptile", "elementaire"],
		"butin": ("carcasse", [8, 15], "peu_commun"),
		"son": None,
		"fond": "vert vif",
		"visuel": "",
	},
}


# Images retenues (lot dev/batch/quetes_islande, 2e passe : fond changé, franges retouchées). La 1re passe reste sur
# le disque, inutilisée.
IMAGES = {"hrimthurs": "hrimthurs_transparent01.webp", "fils_de_muspell": "fils_de_muspell_transparent01.webp",
		  "salamandre_de_braise": "salamandre_de_braise_transparent01.webp"}


def docs_monstres(base: dict, rangs_fn=None) -> list:
	"""Docs neufs ou à jour (espèce, butin, découpe, compétences de monstre) d'après le dump. Branchement du moteur
	DÉFAIT après usage (même raison que gen_monstres_islande)."""
	globales = {"NOUVELLES": NOUVELLES, "ZONES": {}, "DONJONS": {}, "REGIONS_NEUVES": {},
				"image_de": lambda slug: IMAGES.get(slug) or f"{slug}_transparent.webp"}
	avant = {g: getattr(moteur, g) for g in globales}
	for g, v in globales.items():
		setattr(moteur, g, v)
	try:
		docs, _deja = moteur.docs_monstres(base, rangs_fn)
	finally:
		for g, v in avant.items():
			setattr(moteur, g, v)
	return [d for d in docs if d.get("_id") != "rules:regions"]


# ── Salles (grilles 30 × 17) ────────────────────────────────────────────────────────────────────
# 0 = infranchissable (glace vive, lave, roche) · 1 = sol · 3 = neige profonde, cendre épaisse · 5 = eau.

def _sol():
	return G._spans({y: [(0, L - 1)] for y in range(H)})


def _finir(g, passages):
	for x, y in passages:
		g[y][x] = 1
	return G._principale(g)


def grille_brume():
	"""Relevée sur niflheim_brume01 : quatre crevasses, trois amas de glace, deux neiges profondes, une mare."""
	g = _sol()
	G._poser(g, G._rect(1, 10, 2, 3) + G._rect(19, 29, 8, 8) + G._rect(5, 15, 11, 11) + G._rect(19, 28, 13, 14), 0)
	G._poser(g, G._rect(13, 17, 0, 2) + G._rect(23, 27, 5, 7) + G._rect(0, 2, 6, 10), 0)
	G._poser(g, G._rect(11, 17, 5, 9) + G._rect(1, 7, 12, 15), 3)
	G._poser(g, G._rect(5, 10, 7, 9), 5)
	return _finir(g, SALLES["brume"]["passages"])


def grille_source():
	"""Relevée sur niflheim_source01 : bassin et pilier de glace au centre, quatre colonnes, coins de caverne."""
	g = _sol()
	G._poser(g, G._rect(9, 20, 5, 12), 5)
	G._poser(g, G._rect(13, 16, 4, 9), 0)
	G._poser(g, G._rect(8, 10, 1, 5) + G._rect(19, 21, 1, 5) + G._rect(8, 10, 9, 13) + G._rect(19, 21, 9, 13), 0)
	G._poser(g, G._rect(0, 6, 0, 4) + G._rect(23, 29, 0, 4) + G._rect(0, 7, 11, 16) + G._rect(23, 29, 11, 16), 0)
	G._poser(g, G._rect(0, 29, 0, 0) + G._rect(0, 29, 16, 16) + G._rect(0, 0, 5, 10) + G._rect(29, 29, 5, 10), 0)
	return _finir(g, SALLES["source"]["passages"])


def grille_cendres():
	"""Relevée sur muspell_cendres01 : coulée sur toute la largeur (gué de basalte à gauche), ciel rouge en haut,
	trois amas de roche, deux cendres épaisses, éboulis de la descente en haut à droite."""
	g = _sol()
	G._poser(g, G._rect(0, 29, 0, 1), 0)
	G._poser(g, G._rect(0, 8, 5, 6) + G._rect(9, 21, 4, 5) + G._rect(22, 29, 5, 6), 0)
	G._poser(g, G._rect(8, 10, 4, 6), 1)                          # le gué de basalte
	G._poser(g, G._rect(17, 23, 1, 2) + G._rect(27, 29, 1, 4) + G._rect(0, 5, 10, 16) + G._rect(24, 29, 11, 16), 0)
	G._poser(g, G._rect(21, 29, 7, 10) + G._rect(9, 16, 12, 16), 3)
	return _finir(g, SALLES["cendres"]["passages"])


def grille_brasier():
	"""Relevée sur muspell_brasier01 : caldeira fermée, fosse de braise au centre, quatre orgues de basalte, deux
	bandes de cendre, fentes lumineuses au milieu des bords gauche et droit."""
	g = G._spans({y: [(3, 26)] for y in range(3, 14)})
	G._poser(g, G._rect(2, 3, 6, 9) + G._rect(26, 27, 6, 9), 1)
	G._poser(g, G._rect(6, 22, 3, 3) + G._rect(6, 22, 13, 13), 3)
	G._poser(g, G._rect(11, 18, 6, 10), 0)
	G._poser(g, G._rect(8, 10, 4, 7) + G._rect(19, 21, 4, 7) + G._rect(8, 10, 9, 12) + G._rect(19, 21, 9, 12), 0)
	return _finir(g, SALLES["brasier"]["passages"])


# Chaque salle : id, label, image, tags (+ `donjon`), grille, `scene` (source du prompt), passages (arrivée, sortie).
SALLES = {
	"brume": {"id": "lieu:niflheim_brume", "label": "La brume de Niflheim", "image": "niflheim_brume01.webp",
		"tags": ["donjon", "glace", "neige", "brume", "froid"], "grille": grille_brume,
		"passages": [(14, 15), (27, 2)],
		"scene": "d'une plaine de glace noire noyée dans une brume blanche et épaisse, en format paysage large 16:9, vue "
				 "de dessus. Le sol est de la glace sombre et rayée, saupoudrée de neige. Quatre longues crevasses "
				 "étroites, bleues et profondes, horizontales : en haut à gauche, au milieu à droite, en bas à gauche du "
				 "centre et en bas à droite. Trois amas de blocs de glace bleue : en haut au centre, à droite du milieu et "
				 "sur le bord gauche au milieu. Deux plaques de neige profonde, l'une au centre, l'autre en bas à gauche. "
				 "Une petite mare d'eau noire à demi gelée, à gauche du centre. En bas au milieu, un arc de pierre "
				 "givré où la lumière tremble ; en haut à droite, une pente de glace qui descend dans la brume. Lumière "
				 "froide, blafarde, sans soleil."},
	"source": {"id": "lieu:niflheim_source", "label": "La source de givre", "image": "niflheim_source01.webp",
		"tags": ["donjon", "glace", "eau", "froid"], "grille": grille_source,
		"passages": [(1, 8), (28, 8)],
		"scene": "d'une caverne de glace autour d'une source, en format paysage large 16:9, vue de dessus. Au centre, un "
				 "large bassin d'eau sombre et fumante de froid, bordé de glace, au milieu duquel se dresse un pilier de "
				 "glace bleue d'où l'eau sourd et ruisselle. Quatre colonnes de glace torsadée, symétriques, entre le "
				 "bassin et les coins. Les quatre coins de la carte sont fermés par des murs de glace épaisse. Le sol est "
				 "de la glace bleutée couverte de givre. Au bord gauche, au milieu, une fente lumineuse dans la glace ; "
				 "au bord droit, au milieu, une seconde fente. Lumière bleue venue de la glace elle-même."},
	"cendres": {"id": "lieu:muspell_cendres", "label": "Les cendres de Muspell", "image": "muspell_cendres01.webp",
		"tags": ["donjon", "lave", "cendre", "feu", "volcan"], "grille": grille_cendres,
		"passages": [(18, 13), (25, 2)],
		"scene": "d'une plaine de cendre noire sous un ciel rouge, en format paysage large 16:9, vue de dessus. Une "
				 "rivière de lave rougeoyante, sinueuse, traverse horizontalement les deux tiers gauche de la carte, "
				 "un peu au-dessus du milieu, franchie en un seul point, à gauche du centre, par un gué de dalles de "
				 "basalte. Trois amas de roche noire boursouflée : en haut à droite, en bas à gauche et en bas à droite. "
				 "Deux étendues de cendre épaisse et grise, l'une au centre du bas, l'autre à droite du milieu. En bas "
				 "au milieu, un arc de pierre noirci où la lumière tremble ; en haut à droite, une pente de scories qui "
				 "descend vers une lueur. Braises volantes, lumière orange."},
	"brasier": {"id": "lieu:muspell_brasier", "label": "Le brasier", "image": "muspell_brasier01.webp",
		"tags": ["donjon", "lave", "feu", "roche"], "grille": grille_brasier,
		"passages": [(2, 8), (27, 8)],
		"scene": "d'une caldeira fermée de parois noires, en format paysage large 16:9, vue de dessus. Au centre, une "
				 "fosse rectangulaire de braise et de lave en fusion, d'un rouge éclatant. Quatre piliers de basalte en "
				 "colonnes hexagonales, symétriques, entre la fosse et les coins. Les bords supérieur et inférieur de la "
				 "carte sont des parois de roche noire. Deux bandes de cendre épaisse au-dessus et au-dessous de la "
				 "fosse. Le sol est de la roche noire craquelée, chaude. Au bord gauche, au milieu, une fente "
				 "lumineuse dans la roche ; au bord droit, au milieu, une seconde fente. Lumière rouge montant de la "
				 "fosse, fumée légère."},
}

DONJONS = {
	"niflheim": {"_id": "donjon:niflheim_d_akureyri", "nom": "La brume de Niflheim", "portail": FORT_A,
		"description": "Derrière le passage scellé de la forteresse-portail d'Akureyri, une plaine de glace noire sous "
					   "une brume qui ne se lève jamais, puis une source d'où l'eau sort plus froide que la glace. Ce "
					   "qui vit là traverse parfois le sceau quand le portail tremble.",
		"salles": [{"lieu": SALLES["brume"]["id"], "especes": ["espece:draugr", "espece:loup", "espece:revenant"],
					"nb_monstres": 5},
				   {"lieu": SALLES["source"]["id"], "especes": [HRIMTHURS, "espece:loup"],
					"composition": {HRIMTHURS: 1, "espece:loup": 2}}]},
	"muspell": {"_id": "donjon:muspell_de_reykjavik", "nom": "Les braises de Muspell", "portail": FORT_R,
		"description": "Derrière le passage scellé de la porte du Nord de Reykjavik, une plaine de cendre sous un ciel "
					   "rouge, une rivière de lave, puis une caldeira où quelque chose de très grand dort dans la braise. "
					   "Les Templiers ne laissent passer qu'avec un mandat, et ne referment qu'après avoir compté.",
		"salles": [{"lieu": SALLES["cendres"]["id"], "especes": [SALAMANDRE, "espece:ifrit"],
					"composition": {SALAMANDRE: 4, "espece:ifrit": 1}},
				   {"lieu": SALLES["brasier"]["id"], "especes": [MUSPELL, SALAMANDRE],
					"composition": {MUSPELL: 1, SALAMANDRE: 2}}]},
}
SALLES_DE = {"niflheim": ("brume", "source"), "muspell": ("cendres", "brasier")}
FORT_DE = {"niflheim": FORT_A, "muspell": FORT_R}
TEMPLIER_DE = {"niflheim": ORMR, "muspell": STEINUNN}


def mandat(cle):
	"""La commission de Hallveig, ENCORE À FAIRE, visant l'une des salles de ce donjon."""
	return {"ou": [{"quete_active": {"lieu": SALLES[s]["id"], "types": ["chasse"], "giver_categorie": GIVER,
									 "objectif_atteint": False}} for s in SALLES_DE[cle]]}


def salle_doc(cle_donjon, i, s):
	spec = SALLES[s]
	cells = spec["grille"]()
	d = {"_id": spec["id"], "type": "lieu", "label": spec["label"], "image": spec["image"], "categorie": "battle_map",
		 "dimensions": {"x": L, "y": H}, "cells": cells, "nav": {}, "tags": list(spec["tags"])}
	if i == 0:
		tid = TEMPLIER_DE[cle_donjon]
		d["acces"] = {"gardien": tid, "cycle": 1, "conditions": [mandat(cle_donjon), {"rang_min": dict(RANG_B)}],
					  "refus": "Le sceau ne s'ouvre qu'avec un mandat de Hallveig, de la Halle des Fumées, et le "
							   "rang B de Reykjavik."}
	return d


def donjon_doc(cle):
	spec = DONJONS[cle]
	return {"_id": spec["_id"], "type": "donjon", "nom": spec["nom"], "description": spec["description"],
			"portail": spec["portail"], "mode": "etages", "niveau_min": 3, "niveau_max": 4,
			"battle_maps": [dict(e) for e in spec["salles"]]}


def lien(id_, a, pos_a, bouton_vers_a, b, pos_b, bouton_vers_b, type_):
	"""Le label d'un nœud est le bouton lu à l'AUTRE bout (CLAUDE.md §11 bis)."""
	na = {"lieu": a, "pos": list(pos_a)}
	nb = {"lieu": b, "pos": list(pos_b)}
	if bouton_vers_a:
		na["label"] = bouton_vers_a
	if bouton_vers_b:
		nb["label"] = bouton_vers_b
	return {"_id": id_, "type": "connection", "nodes": [na, nb], "metadata": {"type": type_, "status": "ouvert"}}


def liens():
	docs = [
		lien("link:akureyri_to_forteresse_portail", AKUREYRI, POS_FORT_A, "Ressortir dans la ville",
			 FORT_A, (0, 0), "Entrer à la forteresse-portail", "chemin"),
		lien("link:reykjavik_to_porte_du_nord", REYKJAVIK, POS_FORT_R, "Ressortir dans la ville",
			 FORT_R, (0, 0), "Entrer à la porte du Nord", "chemin"),
		lien("link:porte_du_nord_to_forteresse_portail", FORT_R, (0, 0), "L'arche vers Reykjavik",
			 FORT_A, (0, 0), "L'arche vers Akureyri", "portail"),
	]
	for cle, (s1, s2) in SALLES_DE.items():
		fort, a, b = FORT_DE[cle], SALLES[s1], SALLES[s2]
		docs += [
			lien(f"link:{fort.split(':')[1]}_to_{a['id'].split(':')[1]}", fort, (0, 0), "Repasser le sceau",
				 a["id"], a["passages"][0], "Franchir le passage scellé", "descente"),
			lien(f"link:{a['id'].split(':')[1]}_to_{b['id'].split(':')[1]}", a["id"], a["passages"][1], "Revenir sur vos pas",
				 b["id"], b["passages"][0], "S'enfoncer plus loin", "descente"),
			lien(f"link:{b['id'].split(':')[1]}_to_{fort.split(':')[1]}", b["id"], b["passages"][1], None,
				 fort, (0, 0), "Repasser le sceau", "passage"),
		]
		# Retour du dernier étage : à SENS UNIQUE (`bouton: false` côté forteresse). Sinon, vu de la forteresse,
		# ce lien mène tout droit à la salle 2 sans passer le sceau (tests/retours_donjon.py).
		docs[-1]["nodes"][1]["bouton"] = False
	return docs


# ── Forteresses et Templiers ────────────────────────────────────────────────────────────────────

def present(pid, nom, description):
	return V.entree_pnj(pid, nom, PORTRAITS[pid], description, [])


def forteresses():
	return [
		{"_id": FORT_A, "type": "lieu", "label": "La forteresse-portail", "image": IMG[FORT_A], "categorie": "portail",
		 "lieu_parent": AKUREYRI,
		 "texte": "Une tour trapue de pierre noire, sans fenêtre côté fjord. Dans la cour, une arche de lumière "
				  "bourdonne sous un toit de tourbe ; au fond, une seconde arche, murée de dalles scellées au plomb, "
				  "givre sur les joints même en été. Des Templiers en manteau gris montent la garde devant l'une comme "
				  "devant l'autre.",
		 "pnj": [present(ORMR, "Ormr", "Un ogre colossal en haubert, assis sur un banc trop petit pour lui, devant la "
									   "porte murée.")]},
		{"_id": FORT_R, "type": "lieu", "label": "La porte du Nord", "image": IMG[FORT_R], "categorie": "portail",
		 "lieu_parent": REYKJAVIK,
		 "texte": "Un fortin de basalte au bord de l'eau, au nord de la ville. Sous sa voûte, une arche de lumière "
				  "mène à Akureyri ; à côté, une autre arche a été murée, et la pierre de la maçonnerie est tiède sous "
				  "la main. Une odeur de soufre traîne dans la salle, que le vent de la baie n'emporte pas.",
		 "pnj": [present(STEINUNN, "Steinunn", "Une elfe en surcot de Templier, qui écrit à une écritoire appuyée "
											   "contre la porte murée.")]},
	]


def ormr():
	n = {
		"accueil": noeud(
			"L'ogre lève la tête quand vous entrez, sans se lever. Son banc grince. Derrière lui, du givre court sur "
			"les joints de la porte murée. « L'arche, c'est à gauche. Celle-ci, on ne la passe pas. »",
			choix("mandat", "« J'ai un mandat de Hallveig pour le sceau. »", "mandat",
				  condition={"commission_donjon": DONJONS["niflheim"]["_id"]}),
			choix("consignes", "« Que faut-il pour passer le sceau ? »", "consignes"),
			choix("derriere", "« Qu'y a-t-il derrière ? »", "derriere"),
			choix("arche", "« Et l'arche, elle tient ? »", "arche"),
			choix("fin", "(Le laisser à sa garde.)", "fin")),
		"consignes": noeud(
			"« Un mandat de la Halle des Fumées. C'est Hallveig qui les signe, à Reykjavik. Et le rang B, là-bas. » Il "
			"se gratte la joue. « Avec les deux, approchez du mur : le sceau vous laisse passer. Sans, il ne bouge pas, "
			"et moi non plus. »",
			choix("retour", "Revenir.", "accueil")),
		"mandat": noeud(
			"Il prend le mandat entre deux doigts, le lit en remuant les lèvres, et vous le rend. « Bon. » Il se lève, "
			"enfin, et la tête lui touche presque la voûte. « Là-dedans, on ne voit pas à dix pas. Ce qui vous voit, "
			"vous ne le voyez pas. Approchez du mur quand vous voulez. »",
			choix("fin", "(Aller au mur.)", "fin")),
		"derriere": noeud(
			"« De la brume. Du froid. Pas le froid d'ici, un froid qui n'a jamais vu de soleil. » Il hausse les "
			"épaules. « Les Architectes disent que le passage s'est égaré en route, la nuit de la Vague, et qu'il "
			"s'est arrêté ailleurs. La vieille Þorbjörg dit Niflheim, comme dans les chants. Moi, je dis que ça mord. »",
			choix("retour", "Revenir.", "accueil")),
		"arche": noeud(
			"« Elle tient. On la nourrit, elle tient. » Il montre du menton l'arche qui bourdonne dans la cour. "
			"« Reykjavik, de l'autre côté, à la porte du Nord. Il y avait quatre arches, avant. Il en reste une, et "
			"deux murs. La quatrième, personne ne sait. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(ORMR, "Ormr Stórólfsson", "ogre",
		"Templier de la forteresse-portail d'Akureyri. Un ogre dont on raconte qu'il porta un bœuf entier sur ses "
		"épaules, enfant ; il garde la porte murée du côté de la glace.", PORTRAITS[ORMR], n, vocation="templier")


def steinunn():
	n = {
		"accueil": noeud(
			"L'elfe trempe sa plume, écrit trois mots, attend que l'encre sèche. Son écritoire est appuyée contre la "
			"porte murée ; elle ne sent pas la chaleur, ou fait semblant. « Vous passez à Akureyri, ou vous venez voir "
			"le mur ? Tout le monde vient voir le mur. »",
			choix("mandat", "« J'ai un mandat de Hallveig pour le sceau. »", "mandat",
				  condition={"commission_donjon": DONJONS["muspell"]["_id"]}),
			choix("consignes", "« Que faut-il pour passer le sceau ? »", "consignes"),
			choix("derriere", "« Qu'y a-t-il derrière ? »", "derriere"),
			choix("ecrit", "« Qu'écrivez-vous ? »", "ecrit"),
			choix("fin", "(La laisser écrire.)", "fin")),
		"consignes": noeud(
			"« Un mandat de Hallveig, à la Halle des Fumées, et le rang B de la cité. » Elle ne lève pas les yeux. "
			"« Le sceau sait lire. Moi aussi. Sans les deux, ni lui ni moi ne vous laisserons passer. »",
			choix("retour", "Revenir.", "accueil")),
		"mandat": noeud(
			"Elle lit le mandat jusqu'au sceau de cire, le recopie dans son registre, et vous le rend. « Ce qui sort "
			"de là-dedans brûle. Ce qui y entre aussi, si on reste trop longtemps au même endroit. » Elle reprend sa "
			"plume. « Je compte ceux qui passent. Je compte ceux qui reviennent. »",
			choix("fin", "(Aller au mur.)", "fin")),
		"derriere": noeud(
			"« Des cendres, une rivière de feu, un ciel rouge. » Elle pose sa plume. « Les chants parlent de Muspell, "
			"le monde de feu qui était là avant tout. Les Architectes parlent d'un passage qui a viré trop près de "
			"l'Hekla. Le commandeur ne parle pas. » Elle reprend sa plume. « Les trois ont peut-être raison. »",
			choix("retour", "Revenir.", "accueil")),
		"ecrit": noeud(
			"« Ce qui frappe au mur, la nuit. » Elle tourne le registre vers vous : des dates, des traits, et parfois "
			"un mot, « chaud », « très chaud ». « Quand les traits se rapprochent, Hallveig signe des mandats. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(STEINUNN, "Steinunn Refsdóttir", "elfe",
		"Templière de la porte du Nord de Reykjavik, et skalde à ses heures. Elle tient le registre de la porte murée "
		"du côté du feu.", PORTRAITS[STEINUNN], n, vocation="templier")


# ── Hallveig : le mandat du sceau ───────────────────────────────────────────────────────────────

def hallveig(doc):
	doc = Q.hallveig(doc)                    # corrections et quête du cairn d'abord (relu, idempotent)
	nd = doc["dialogue"]["noeuds"]
	V.ajouter_choix(doc, "accueil", [
		choix("sceau_offre", "« Et les passages scellés du portail ? »", "sceau_propose",
			  condition={"commission_offerte": True}),
		choix("sceau_rapport", "« Ce qui tenait derrière le sceau est tombé. »",
			  condition={"commission_a_rapporter": True}, action={"service": "commission", "op": "rapporter"}),
		choix("sceau_relance", "« Mon mandat du sceau… »", "sceau_relance", condition={"commission_en_cours": True}),
	])
	nd.update({
		"sceau_propose": noeud(
			"Elle regarde le feu un long moment avant de répondre. « Cette nuit, j'ai rêvé d'une porte qui respirait. » "
			"Elle tire un mandat de sous le coffre, déjà scellé. « Les Templiers me disent qu'on frappe au mur, dans "
			"{lieu}. Ce qui frappe : {espece}, plus grand que les autres. Abattez-le, et venez me le dire. {xp} points "
			"d'expérience, {prime} pièces de cuivre. Ormr garde le sceau d'Akureyri, Steinunn celui d'ici. Ils lisent "
			"le mandat, pas votre visage. »",
			choix("accepter", "« Donnez-moi ce mandat. »", action={"service": "commission", "op": "accepter"}),
			choix("refuser", "« Pas maintenant. »", "accueil")),
		"sceau_accepte": noeud(
			"Elle vous tend le mandat sans le lâcher tout de suite. « {espece}, dans {lieu}. » Puis elle ouvre les "
			"doigts. « Revenez par le même mur. Il n'y en a pas d'autre. »",
			choix("ok", "« Ce sera fait. »", "fin")),
		"sceau_relance": noeud(
			"« {espece}, dans {lieu}. » Elle ne quitte pas les braises des yeux. « Je ne l'ai pas encore vu tomber, "
			"{prenom}. Je le verrai. »",
			choix("ok", "« J'y retourne. »", "fin")),
		"sceau_rapporte": noeud(
			"« Je sais. » Elle pousse vers vous {prime} pièces de cuivre ; {xp} points sont portés à votre nom. « Le "
			"mur s'est tu cette nuit. » Elle se rassied. « Il recommencera. Les murs recommencent toujours. »",
			choix("ok", "« Merci, maîtresse. »", "fin")),
	})
	services = doc.setdefault("services", {})
	services["commission"] = {"donjons": [DONJONS[c]["_id"] for c in DONJONS],
							  "noeuds": {"accepte": "sceau_accepte", "rapporte": "sceau_rapporte"}}
	return doc


# ── Assemblage ──────────────────────────────────────────────────────────────────────────────────

def generer(par_id, rangs_fn=None):
	for requis in REQUIS:
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	salles = [salle_doc(cle, i, s) for cle, ss in SALLES_DE.items() for i, s in enumerate(ss)]
	neufs = (forteresses() + [ormr(), steinunn()] + [donjon_doc(c) for c in DONJONS] + salles + liens())
	return (docs_monstres(par_id, rangs_fn) + [hallveig(par_id[HALLVEIG])]
			+ G.garder_grilles_de_la_base(G.garder_portes_de_la_base(neufs, par_id), par_id))


def _praticable(cells, pos):
	x, y = pos
	return 0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x] in (1, 3, 5)


def controler_cases(docs, par_id):
	"""Toute case de connexion posée sur une grille tombe sur une case praticable."""
	tous = {**par_id, **{d["_id"]: d for d in docs}}
	fautes = []
	for d in docs:
		if d.get("type") != "connection":
			continue
		for nd in d["nodes"]:
			cells = (tous.get(nd["lieu"]) or {}).get("cells")
			if cells and tuple(nd["pos"]) != (0, 0) and not _praticable(cells, nd["pos"]):
				fautes.append(f"{d['_id']} : {nd['lieu']} {nd['pos']} n'est pas praticable")
	return fautes


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	ids = [d["_id"] for d in docs]
	fautes = V.controler(docs, par_id) + controler_cases(docs, par_id)
	fautes += [f"_id en double : {i}" for i in set(ids) if ids.count(i) > 1]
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
