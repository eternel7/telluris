#!/usr/bin/env python
# dev/gen_reykjavik_chambres.py
# Reykjavík : chaque placement `zone:habitable_maison` du lieu est DOUBLÉ par un placement
# `zone:habitable_chambre` de même géométrie — là où l'on peut acheter une Maison, on peut
# aussi acheter une Chambre (`proprietes.types_achetables_ici` lit les deux zones).
#
# Relit le dump le plus récent, n'ajoute que les placements manquants (CLAUDE.md §11, §18) →
# jsons/reykjavik_chambres_a_importer.json. Rejouable : un second passage ne change plus rien.
#
# Usage : python dev/gen_reykjavik_chambres.py

import copy
import json
import os
import sys
from dumps import docs_du_dernier_dump as dernier_dump  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "reykjavik_chambres_a_importer.json")

LIEU = "lieu:reykjavik"
SOURCE = "zone:habitable_maison"
CIBLE = "zone:habitable_chambre"
GEOMETRIE = ("x", "y", "w", "h", "rot", "forme")


def _geo(p):
	return tuple(p.get(k) for k in GEOMETRIE)


def appliquer(lieu: dict) -> dict:
	"""Ajoute, juste après chaque placement SOURCE, un placement CIBLE de même géométrie
	s'il n'existe pas déjà. Mute et rend `lieu`."""
	placements = lieu.get("zone_influences") or []
	deja = {_geo(p) for p in placements if p.get("zone") == CIBLE}
	out = []
	for p in placements:
		out.append(p)
		if p.get("zone") == SOURCE and _geo(p) not in deja:
			double = copy.deepcopy(p)
			double["zone"] = CIBLE
			out.append(double)
			deja.add(_geo(p))
	lieu["zone_influences"] = out
	return lieu


def main():
	docs, nom_dump = dernier_dump()
	if LIEU not in docs:
		sys.exit(f"ERREUR : {LIEU} absent du dump")
	for z in (SOURCE, CIBLE):
		if z not in docs:
			sys.exit(f"ERREUR : {z} absent du dump")
	avant = docs[LIEU]
	apres = appliquer(copy.deepcopy(avant))
	sortie = []
	if apres != avant:
		apres.pop("_rev", None)
		sortie.append(apres)
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print(f"{len(sortie)} lieu modifié (dump {nom_dump}) → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main()
