#!/usr/bin/env python
# dev/gen_monstres_paradis.py
# Bestiaire de l'arc du Paradis (Auteur, 22/12/2026) — docs/plan_paradis.md § 6 : les quatre archanges SONT les
# gardiens des salles du tribunal (recevoir, peser, inscrire, envoyer). Êtres uniques, nom propre, aucun placé
# en zone. Vaincus, ils ne meurent pas : la dépouille est une plume (`BUTINS`).
#
# MÊME MOTEUR que dev/gen_monstres_hekla.py ; lignes ajoutées aux tables exhaustives (`gen_jetons_especes`,
# `gen_genres_especes`, `gen_capacites_monstres`, `gen_equipement_humanoides`). Ce module n'écrit RIEN :
# `gen_quetes_du_paradis.py` reprend ses docs dans LE fichier à importer (CLAUDE.md § 18).
# Images : dev/gen_images_paradis.py (`<slug>_transparent.webp`) ; tant qu'elles manquent, `IMAGES_PROVISOIRES`.

import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_monstres_legendes as moteur  # noqa: E402
from gen_vampires import _attrs  # noqa: E402

ARCHANGE = ["ange", "celeste", "divin", "vol", "humanoide", "legendaire", "unique", "boss", "insensible_furtivite"]

# _attrs = V, F, R, Ag, Vol, Int, Cha, Ch. Repères : Antée 90-126 de F, Échidna 85-115 (rang S).
NOUVELLES = {
	"gabriel": {
		"nom": "Gabriel",
		"description": "Le messager. Il reçoit ce qui arrive à la porte de la cité céleste, et annonce ce qu'on lui "
					   "a dit d'annoncer. Ses phrases se retournent quand on les relit. À qui n'est pas inscrit, il "
					   "oppose une lame droite et une voix égale.",
		"base_attributes": _attrs((7, 8), (82, 105), (86, 108), (50, 65), (90, 110), (60, 80), (60, 80), (40, 55)),
		"tags": ARCHANGE,
		"butin": ("ossements", [0.2, 0.4], "rare"),
		"son": None,
	},
	"raphael": {
		"nom": "Raphaël",
		"description": "Celui qui guérit. Il tient la grande balance de la cité céleste, et panse les plateaux quand "
					   "ils se fendent. Il soigne ses propres plaies pendant qu'on le frappe, sans colère, comme on "
					   "recoud un vêtement.",
		"base_attributes": _attrs((6, 7), (80, 102), (95, 122), (45, 60), (95, 115), (65, 85), (55, 75), (40, 55)),
		"tags": ARCHANGE,
		"butin": ("ossements", [0.2, 0.4], "rare"),
		"son": None,
	},
	"uriel": {
		"nom": "Uriel",
		"description": "Celui qui garde la lumière de la cité. Il lit les registres à la flamme qu'il porte dans sa "
					   "paume, et n'aime pas qu'on regarde par-dessus son épaule. Le feu lui obéit, et brûle ce qui "
					   "n'est pas écrit.",
		"base_attributes": _attrs((6, 7), (80, 105), (85, 110), (50, 65), (100, 120), (70, 90), (50, 70), (45, 60)),
		"tags": ARCHANGE,
		"butin": ("ossements", [0.2, 0.4], "rare"),
		"son": None,
	},
	"michel": {
		"nom": "Michel",
		"description": "Celui dont le nom est une question : qui est comme lui ? Il exécute ce que le tribunal a "
					   "prononcé. Son armure porte une seule rayure, à l'épaule, et il n'en parle pas. Il ne menace "
					   "jamais ; il se place devant la porte.",
		"base_attributes": _attrs((7, 8), (90, 118), (92, 122), (52, 66), (95, 115), (55, 75), (55, 75), (50, 65)),
		"tags": ARCHANGE,
		"butin": ("ossements", [0.2, 0.4], "rare"),
		"son": None,
	},
}
for _spec in NOUVELLES.values():
	_spec.setdefault("fond", "magenta")
	_spec.setdefault("visuel", "")  # prompts : dev/gen_images_paradis.py

IMAGES_PROVISOIRES = {
	"gabriel": "ange_de_la_connaissance_transparent.webp",
	"raphael": "archange_du_savoir_transparent.webp",
	"uriel": "ange_de_la_justice_transparent.webp",
	"michel": "archange_de_l_ordre_transparent.webp",
}

# Un archange ne laisse pas d'os : la dépouille par défaut (`item:<slug>`) est une plume.
BUTINS = {
	"gabriel": ("Plume de Gabriel", "Une longue plume blanche. Tournée vers la lumière, elle paraît grise."),
	"raphael": ("Plume de Raphaël", "Une plume dorée, tiède, dont la hampe brisée s'est ressoudée."),
	"uriel": ("Plume d'Uriel", "Une plume roussie au bord. Elle éclaire à peine, assez pour lire une ligne."),
	"michel": ("Plume de Michel", "Une plume d'un gris d'acier, plus lourde qu'elle ne devrait l'être."),
}


def habiller_plume(doc: dict) -> dict:
	"""Le butin générique du moteur devient la plume de son archange."""
	doc["nom"], doc["description"] = BUTINS[doc["_id"].split(":", 1)[1]]
	doc["icon"] = "🪶"
	return doc


def doc_plume(slug: str) -> dict:
	"""La plume d'un archange, telle que `docs_monstres` la crée (lue par gen_fabrication_paradis)."""
	return habiller_plume(moteur._butin("espece:" + slug, NOUVELLES[slug]))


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
			habiller_plume(d)
	for slug in NOUVELLES:
		en_base = base.get("espece:" + slug)
		if en_base and en_base.get("image") == IMAGES_PROVISOIRES[slug] != image_de(slug):
			docs.append({**{k: v for k, v in en_base.items() if k != "_rev"}, "image": image_de(slug)})
	return docs
