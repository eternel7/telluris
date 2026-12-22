#!/usr/bin/env python
# dev/gen_monstres_grands_demons.py
# Bestiaire des grands démons de l'Enfer (Auteur, 22/12/2026) — docs/plan_enfer_grands_demons.md : dix êtres uniques,
# maîtres des zones facultatives (le onzième, Léviathan, EST `espece:leviathan`, déjà en base). Aucun placé en zone.
# Vaincus, ils ne meurent pas : la dépouille est une relique, sans découpe (`RELIQUES`, comme les plumes du Paradis).
#
# MÊME MOTEUR que dev/gen_monstres_paradis.py ; lignes ajoutées aux tables exhaustives (`gen_jetons_especes`,
# `gen_genres_especes`, `gen_capacites_monstres`, `gen_equipement_humanoides`), débouchés de fabrication dans
# dev/grands_demons_table.py. Ce module n'écrit RIEN : `gen_grands_demons.py` reprend ses docs dans LE fichier à
# importer (CLAUDE.md § 18). Images : dev/gen_images_grands_demons.py.

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_monstres_legendes as moteur  # noqa: E402
from gen_vampires import _attrs  # noqa: E402

SEIGNEUR = ["monstre", "demon", "infernal", "humanoide", "legendaire", "unique", "boss", "insensible_furtivite"]


def _spec(nom, description, attrs, poids, tags=()):
	return {"nom": nom, "description": description, "base_attributes": _attrs(*attrs), "tags": SEIGNEUR + list(tags),
			"butin": ("ossements", poids, "rare"), "son": None, "fond": "magenta", "visuel": ""}


# _attrs = V, F, R, Ag, Vol, Int, Cha, Ch. Repères : Géryon 86-111 de F, archanges 80-118, prince démon 85-130.
# Les cercles du haut sous les gardiens de Malebolge, le fond de l'Enfer au rang des archanges.
NOUVELLES = {
	"asmodee": _spec("Asmodée",
		"Le démon du désir et de la colère. Un vieux récit raconte qu'il servit le roi Salomon dans les fers, lui prit son "
		"anneau, et régna trois ans à sa place sans que personne ne s'en aperçoive. Il boite. Il porte encore la couronne.",
		((6, 7), (72, 92), (88, 108), (58, 72), (75, 95), (60, 78), (65, 85), (50, 65)), [1, 2]),
	"belzebuth": _spec("Belzébuth",
		"« Le seigneur des mouches ». Les gens d'Ekron, au Levant, l'appelaient autrement, et lui demandaient s'ils "
		"guériraient. Un voisin moqueur changea une lettre à son nom. Les mouches sont venues après.",
		((6, 7), (84, 106), (100, 124), (44, 56), (90, 110), (60, 80), (55, 75), (45, 60)), [0.2, 0.4], ["vol"]),
	"mammon": _spec("Mammon",
		"Le trésorier de l'Enfer. En araméen, son nom n'était qu'un mot : la richesse. On dit de lui que, même au ciel, il "
		"marchait la tête basse, à regarder l'or du pavement.",
		((5, 6), (74, 94), (94, 116), (46, 58), (70, 90), (75, 95), (30, 45), (60, 80)), [0.5, 1]),
	"astaroth": _spec("Astaroth",
		"À Sidon, à Tyr, à Chypre, on versait de l'huile à une reine des étoiles. Les démonologues en ont fait un duc de "
		"l'Enfer, monté sur un serpent, à l'haleine mauvaise. Astaroth répond aux deux, et ne corrige personne.",
		((6, 7), (74, 94), (90, 112), (56, 70), (90, 110), (75, 95), (75, 95), (50, 65)), [0.3, 0.6]),
	"mephistopheles": _spec("Méphistophélès",
		"L'esprit qui signe avec le docteur Faust. Les livrets de foire le montrent en serviteur complaisant, qui répond à "
		"toutes les questions sauf à une seule. Il tient les contrats, et taille lui-même ses plumes.",
		((6, 7), (74, 94), (86, 106), (62, 78), (85, 105), (80, 100), (75, 95), (55, 70)), [0.1, 0.2]),
	"abaddon": _spec("Abaddon",
		"« La destruction ». Le vieux texte en fait à la fois un lieu et celui qui le garde : l'ange du puits sans fond, roi "
		"des sauterelles à queue de scorpion, à qui l'on a donné la clé. Il ne s'en sert pas.",
		((6, 7), (94, 120), (102, 126), (48, 60), (90, 110), (50, 65), (30, 45), (45, 60)), [2, 4], ["terreur"]),
	"belial": _spec("Bélial",
		"« Sans valeur », dit son nom. Le plus beau de ceux qui tombèrent, et le plus vide. Un livre de juristes raconte "
		"qu'il plaida contre le ciel devant le roi Salomon, pièces en main, et qu'il danse mieux qu'il ne plaide.",
		((7, 8), (82, 104), (92, 114), (58, 72), (90, 110), (80, 100), (85, 105), (50, 65)), [0.1, 0.3]),
	"samael": _spec("Samaël",
		"« Le venin de Dieu ». Les légendes des sages en font l'ange qui accuse, l'ange qui tue, et un ange aveugle. Une "
		"goutte de fiel pend à la pointe de son épée. Il n'est pas tombé, dit-il ; on l'a posté ici.",
		((7, 8), (88, 112), (92, 114), (58, 72), (100, 120), (70, 90), (50, 70), (50, 65)), [0.2, 0.4],
		["vol", "froid"]),
	"paimon": _spec("Paimon",
		"L'un des quatre rois. Les grimoires le disent escorté de trompettes et de cymbales, monté sur un dromadaire ; il "
		"enseigne tous les arts, le nom des vents, et ce que sont les eaux. Le plus obéissant à Lucifer.",
		((6, 7), (76, 96), (92, 114), (54, 66), (95, 115), (85, 105), (65, 85), (50, 65)), [0.8, 1.5]),
	"lucifugus": _spec("Lucifugus",
		"« Celui qui fuit la lumière ». Lucifuge Rofocale, premier ministre de l'Enfer à en croire un grimoire de colporteur, "
		"qui lui donne la garde de tous les trésors et la signature du maître. Il travaille dans le noir.",
		((5, 6), (80, 102), (100, 122), (46, 58), (95, 115), (80, 100), (45, 60), (50, 65)), [0.5, 1]),
}

# La relique que laisse chacun : `item:<slug>`, la dépouille par défaut de l'espèce.
RELIQUES = {
	"asmodee": ("Ergot d'Asmodée", "🐓", "Un ergot de coq, long comme un doigt. C'est la jambe dont il boite."),
	"belzebuth": ("Aile de Belzébuth", "🪰", "Une aile de mouche grande comme une cape, qui bourdonne quand on parle trop bas."),
	"mammon": ("Œil de Mammon", "🪙", "Rond, plat et jaune. Pour un peu, on le dépenserait."),
	"astaroth": ("Tresse d'Astaroth", "🖤", "Une tresse noire qui garde l'odeur d'une huile que plus personne ne fabrique."),
	"mephistopheles": ("Ongle de Méphistophélès", "🖋️", "Taillé en biseau, fendu au milieu, taché jusqu'à la racine. Il écrit."),
	"abaddon": ("Dard d'Abaddon", "🦂", "La dernière pièce d'une queue de scorpion. Il faut deux mains pour la porter."),
	"belial": ("Masque de Bélial", "🎭", "Un visage parfait, mince comme une feuille. Il n'y a rien au dos."),
	"samael": ("Rémige de Samaël", "🪶", "Une plume gris de fer, givrée au bord. Elle pèse plus lourd quand on ment."),
	"paimon": ("Langue de cuivre de Paimon", "🎺", "L'anche d'une trompe, encore humide. Dans le vent, elle épelle."),
	"lucifugus": ("Paupière de Lucifugus", "🌑", "Un pli de cuir épais, sans cils. Posé sur une chandelle, il l'éteint."),
}


def habiller_relique(doc: dict) -> dict:
	"""Le butin générique du moteur devient la relique de son démon."""
	doc["nom"], doc["icon"], doc["description"] = RELIQUES[doc["_id"].split(":", 1)[1]]
	return doc


def installer(setattr_fn=setattr) -> None:
	setattr_fn(moteur, "NOUVELLES", NOUVELLES)
	setattr_fn(moteur, "ZONES", {})
	setattr_fn(moteur, "DONJONS", {})
	setattr_fn(moteur, "REGIONS_NEUVES", {})


def docs_monstres(base: dict, rangs_fn=None) -> list:
	"""Docs neufs (espèces, reliques) d'après le dump `base`. Branchement du moteur DÉFAIT après usage."""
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
		if d["_id"].startswith("item:") and slug in RELIQUES:
			habiller_relique(d)
	return docs
