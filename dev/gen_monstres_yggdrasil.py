#!/usr/bin/env python
# dev/gen_monstres_yggdrasil.py
# Bestiaire de l'arc d'Yggdrasil (Auteur, 22/12/2026) — docs/plan_yggdrasil.md § 7 et 12 : les gardiens des trois
# branches (Þrymr, Garm, Heimdall) et le serpent des racines (Níðhöggr, facultatif). Êtres uniques, nom propre,
# aucun placé en zone. Vaincus, ils ne meurent pas : la dépouille est ce qu'ils laissent derrière eux (`BUTINS`).
#
# MÊME MOTEUR que dev/gen_monstres_paradis.py ; lignes ajoutées aux tables exhaustives (`gen_jetons_especes`,
# `gen_genres_especes`, `gen_capacites_monstres`, `gen_equipement_humanoides`). Ce module n'écrit RIEN :
# `gen_quetes_d_yggdrasil.py` reprend ses docs dans LE fichier à importer (CLAUDE.md § 18).
# Images : dev/gen_images_yggdrasil.py (`<slug>_transparent.webp`) ; tant qu'elles manquent, `IMAGES_PROVISOIRES`.

import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_monstres_legendes as moteur  # noqa: E402
from gen_vampires import _attrs  # noqa: E402

UNIQUE = ["legendaire", "unique", "boss", "insensible_furtivite"]

# _attrs = V, F, R, Ag, Vol, Int, Cha, Ch. Repères : Michel 90-118 de F, 92-122 de R (rang S). Les trois branches
# se prennent dans n'importe quel ordre : trois gardiens de même force, trois manières différentes.
NOUVELLES = {
	"thrymr": {
		"nom": "Þrymr",
		"description": "Un géant de givre qui tient le col de Jötunheim. Il eut un jour un marteau qui n'était pas à "
					   "lui, et voulut l'échanger contre une fiancée ; la fiancée mangea un bœuf entier. Il n'aime pas "
					   "qu'on rie en passant.",
		"base_attributes": _attrs((5, 6), (98, 125), (98, 125), (30, 45), (75, 95), (35, 50), (15, 25), (35, 50)),
		"tags": ["geant", "froid", "humanoide"] + UNIQUE,
		"butin": ("ossements", [2, 4], "rare"),
		"son": None,
	},
	"garm": {
		"nom": "Garm",
		"description": "Le chien du seuil de Hel. Son poitrail est taché jusqu'aux pattes, et la tache ne sèche pas. Il "
					   "laisse entrer ceux qui n'ont plus rien dans les mains.",
		"base_attributes": _attrs((8, 9), (90, 118), (88, 112), (60, 78), (85, 105), (15, 25), (0, 0), (40, 55)),
		"tags": ["monstre", "predateur", "gardien", "magique"] + UNIQUE,
		"butin": ("ossements", [0.5, 1], "rare"),
		"son": "loup",
	},
	"heimdall": {
		"nom": "Heimdall",
		"description": "Le veilleur du pont. Il dort moins qu'un oiseau, et entend l'herbe pousser. Ses dents sont d'or. "
					   "Un cor pend à son côté, et il n'y a jamais posé les lèvres devant un passant.",
		"base_attributes": _attrs((7, 8), (88, 115), (92, 120), (55, 70), (95, 115), (60, 78), (55, 75), (45, 60)),
		"tags": ["divin", "humanoide", "gardien"] + UNIQUE,
		"butin": ("ossements", [0.1, 0.2], "rare"),
		"son": None,
	},
	"nidhoggr": {
		"nom": "Níðhöggr",
		"description": "Le serpent qui ronge la plus basse racine. Il porte des ailes qu'il n'ouvre pas, faute de place. "
					   "On n'a jamais vu où il commence. Il s'interrompt pour écouter ce qu'on raconte de lui.",
		"base_attributes": _attrs((5, 6), (102, 130), (105, 132), (30, 45), (85, 105), (40, 55), (0, 0), (40, 55)),
		"tags": ["monstre", "draconique", "serpent", "venimeux", "souterrain"] + UNIQUE,
		"butin": ("ossements", [1, 2], "rare"),
		"son": None,
	},
}
for _spec in NOUVELLES.values():
	_spec.setdefault("fond", "magenta")
	_spec.setdefault("visuel", "")  # prompts : dev/gen_images_yggdrasil.py

IMAGES_PROVISOIRES = {
	"thrymr": "geant_transparent.webp",
	"garm": "chienne_noire_transparent.webp",
	"heimdall": "avatar_transparent.webp",
	"nidhoggr": "serpent_geant_transparent.webp",
}

# Aucun ne laisse d'os : la dépouille par défaut (`item:<slug>`) est un reste qu'on ramasse.
BUTINS = {
	"thrymr": ("Glaçon de la barbe de Þrymr", "Un glaçon long comme l'avant-bras. Il ne fond pas dans la main. Il ne "
			   "fond pas non plus près du feu.", "🧊"),
	"garm": ("Croc de Garm", "Un croc jaune, fendu dans la longueur, rouge à la racine. Aucun chien ne s'en approche.", "🦷"),
	"heimdall": ("Dent d'or de Heimdall", "Une dent d'or, petite, tiède. Portée à l'oreille, elle rend un son très "
				 "lointain, comme de l'herbe.", "🦷"),
	"nidhoggr": ("Croc de Níðhöggr", "Un croc noir où des fibres de bois sont restées prises. Elles sont encore vertes.", "🦷"),
}


def habiller_reste(doc: dict) -> dict:
	"""Le butin générique du moteur devient le reste de son gardien."""
	doc["nom"], doc["description"], doc["icon"] = BUTINS[doc["_id"].split(":", 1)[1]]
	return doc


def image_de(slug: str) -> str:
	"""L'image définitive dès qu'elle est au dépôt, sinon la provisoire."""
	definitive = f"{slug}_transparent.webp"
	if os.path.exists(os.path.join(RACINE, "templates", "resources", "monsters", definitive)):
		return definitive
	return IMAGES_PROVISOIRES[slug]


def installer(setattr_fn=setattr) -> None:
	setattr_fn(moteur, "NOUVELLES", NOUVELLES)
	setattr_fn(moteur, "ZONES", {})
	setattr_fn(moteur, "DONJONS", {})
	setattr_fn(moteur, "REGIONS_NEUVES", {})


def docs_monstres(base: dict, rangs_fn=None) -> list:
	"""Docs neufs (espèces, butins) d'après le dump `base`. Branchement du moteur DÉFAIT après usage. Une espèce
	déjà en base ne ressort que pour passer de l'image provisoire à la définitive."""
	globales = ("NOUVELLES", "ZONES", "DONJONS", "REGIONS_NEUVES")
	avant = {g: getattr(moteur, g) for g in globales}
	installer()
	try:
		docs, _deja = moteur.docs_monstres(base, rangs_fn)
	finally:
		for g, v in avant.items():
			setattr(moteur, g, v)
	docs = [d for d in docs if d.get("_id") != "rules:regions"]
	for d in docs:
		slug = d["_id"].split(":", 1)[1]
		if d["_id"].startswith("espece:") and slug in NOUVELLES:
			d["image"] = image_de(slug)
		elif d["_id"].startswith("item:") and slug in BUTINS:
			habiller_reste(d)
	for slug in NOUVELLES:
		en_base = base.get("espece:" + slug)
		if en_base and en_base.get("image") == IMAGES_PROVISOIRES[slug] != image_de(slug):
			docs.append({**{k: v for k, v in en_base.items() if k != "_rev"}, "image": image_de(slug)})
	return docs
