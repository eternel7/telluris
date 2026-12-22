#!/usr/bin/env python3
# dev/gen_combat_sur_place.py
# Tag `combat_sur_place` (combat.TAG_COMBAT_SUR_PLACE) sur les zones de l'Enfer à rencontres (Auteur, 22/12/2026) :
# aucune battle map ordinaire n'a leur décor, un combat de zone y sortait donc sur un chemin de forêt ou une lande.
# Critère LU dans le dump (tag `enfer`, rencontres, grille propre ou par `modele`, hors salles de donjon) : une zone ajoutée
# plus tard est prise en rejouant. Les lieux à `combat_arrivee` seul se battent déjà sur leur carte.
# gen_grands_demons / gen_quetes_de_l_hekla UNISSENT les tags de la base : les rejouer garde celui-ci.
#   python dev/gen_combat_sur_place.py [dump]   → jsons/combat_sur_place_enfer_a_importer.json (delta seul)

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "combat_sur_place_enfer_a_importer.json")
TAG = "combat_sur_place"      # = combat.TAG_COMBAT_SUR_PLACE (verrouillé par tests/test_gen_combat_sur_place.py)


def concerne(doc, par_id):
	if doc.get("type") != "lieu" or doc.get("categorie") == "battle_map":
		return False
	grille = doc.get("cells") or (par_id.get(doc.get("modele")) or {}).get("cells")
	return bool("enfer" in (doc.get("tags") or []) and doc.get("rencontres") and grille)


def generer(par_id):
	"""Les lieux concernés, tag posé, tout le reste gardé (déjà tagués compris : idempotent)."""
	return [{**{k: v for k, v in d.items() if k != "_rev"}, "tags": [t for t in d["tags"] if t != TAG] + [TAG]}
			for _i, d in sorted(par_id.items()) if concerne(d, par_id)]


def main(argv):
	dump = argv[1] if len(argv) > 1 else sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = [d for d in generer(par_id) if TAG not in par_id[d["_id"]]["tags"]]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} lieux → {os.path.relpath(SORTIE, RACINE)} : " + ", ".join(d["_id"] for d in docs))


if __name__ == "__main__":
	main(sys.argv)
