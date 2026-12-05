#!/usr/bin/env python
# dev/gen_monstres_islande.py
# Bestiaire des quêtes d'Islande (demande du 05/12/2026) : le phoque démoniaque de la légende de Sæmundr
# le Sage — rentrant de l'École noire, il traversa la mer sur le dos d'un phoque qui n'en était pas un, et
# l'assomma d'un coup de livre en vue de la côte. Le récit ne dit pas ce qu'était la bête ; ici, une bête
# de la mer qui en a pris la forme, et qui remonte.
#
# Aucune zone : on ne le croise que dans le 3×3 de la quête « Ce qui remonte » (dev/gen_quetes_islande.py,
# rencontre garantie d'un apport situé). Carcasse AU-DESSUS du seuil de découpe (100 kg) : elle est débitée
# en parties, et la preuve est la TÊTE (`item:phoque_demoniaque_tete`), comme celle du loup-garou du Morvan.
#
# MÊME MOTEUR que dev/gen_monstres_hekla.py (globales de gen_monstres_legendes remplacées le temps d'un
# appel), lignes ajoutées aux tables exhaustives (`gen_jetons_especes`, `gen_genres_especes`,
# `gen_capacites_monstres`). Ce module n'écrit RIEN : gen_quetes_islande.py reprend ses docs dans LE fichier
# à importer (CLAUDE.md §18). Image : dev/gen_images_quetes_islande.py.

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_monstres_legendes as moteur  # noqa: E402
from gen_vampires import _attrs  # noqa: E402

# _attrs = V, F, R, Ag, Vol, Int, Cha, Ch. Repère : Naga (rang B) 45-65 de F, Malebranche 45-60.
NOUVELLES = {
	"phoque_demoniaque": {
		"nom": "Phoque démoniaque",
		"description": "Une bête de la mer qui a pris la forme d'un grand phoque gris, et n'en a pas tout à fait "
					   "les manières : il regarde les barques comme un homme regarde, et ses yeux restent ouverts "
					   "sous l'eau noire. Les pêcheurs du nord racontent que Sæmundr le Sage en chevaucha un pour "
					   "rentrer de l'École noire, et l'assomma d'un coup de livre en vue de la côte. Ils ne "
					   "s'accordent pas sur ce qu'il était, ni sur ce qui l'a fait remonter.",
		"base_attributes": _attrs((5, 7), (50, 65), (50, 65), (35, 50), (50, 65), (30, 45), (10, 25), (30, 45)),
		"tags": ["monstre", "demon", "aquatique", "froid", "magique"],
		"butin": ("carcasse", [180, 240], "rare"),
		"son": None,
		"fond": "magenta",
		"visuel": "",  # prompt : dev/gen_images_quetes_islande.py
	},
}


def installer(setattr_fn=setattr) -> None:
	setattr_fn(moteur, "NOUVELLES", NOUVELLES)
	setattr_fn(moteur, "ZONES", {})
	setattr_fn(moteur, "DONJONS", {})
	setattr_fn(moteur, "REGIONS_NEUVES", {})


def docs_monstres(base: dict, rangs_fn=None) -> list:
	"""Docs neufs ou à jour (espèce, butin, compétences de monstre manquantes) d'après le dump `base`.
	Branchement du moteur DÉFAIT après usage (même raison que gen_monstres_hekla)."""
	globales = ("NOUVELLES", "ZONES", "DONJONS", "REGIONS_NEUVES")
	avant = {g: getattr(moteur, g) for g in globales}
	installer()
	try:
		docs, _deja = moteur.docs_monstres(base, rangs_fn)
	finally:
		for g, v in avant.items():
			setattr(moteur, g, v)
	return [d for d in docs if d.get("_id") != "rules:regions"]
