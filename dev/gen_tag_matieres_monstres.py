#!/usr/bin/env python
# dev/gen_tag_matieres_monstres.py
# Pose le tag `equipement_monstre` sur les MATIÈRES de fabrication qui peuvent entrer dans
# l'équipement d'un monstre (Auteur, 09/12).
#
# Lu par `utils/variantes_monstre.py` (TAG_MATIERE) : à la création d'un monstre humanoïde,
# une pièce portée peut devenir une variante sur mesure combinant 1 à 3 matières TAGUÉES,
# choisies selon le profil (rareté), le thème de l'espèce et sa région. Une matière sans le
# tag n'y entre jamais : retirer le tag à la main suffit à l'écarter.
#
# Sélection : toute matière (bloc `fabrication` qui apporte quelque chose, pas une variante)
# ouverte à une pièce d'ARME ou d'ARMURE par son tag `fabrication_<famille>` — les mêmes
# familles qu'un artisan accepte (`commande.tags_fabrication`). Consommables et catalyseurs
# seuls restent dehors.
#
# ⚠️ `admin_import_bulk` fait un PUT COMPLET : chaque matière est RELUE depuis le dump le plus
# récent et ne reçoit que le tag — régénération idempotente, une matière qui le porte déjà
# n'est pas réimportée.
#
# Usage : python dev/gen_tag_matieres_monstres.py [--dump chemin]
# Sortie : jsons/tag_matieres_monstres_a_importer.json

import argparse
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from utils import fabrication  # noqa: E402  (pur : models seulement)

SORTIE = "jsons/tag_matieres_monstres_a_importer.json"
TAG = "equipement_monstre"   # = utils.variantes_monstre.TAG_MATIERE
TAGS_PIECES = {
	"fabrication_arme", "fabrication_armure", "fabrication_armure_cuir",
	"fabrication_armure_metal", "fabrication_armure_tissu", "fabrication_bouclier",
	"fabrication_arc", "fabrication_arbalete",
}


def _dump_le_plus_recent() -> str:
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("ERREUR : aucun jsons/telluris-dump-*.json — exporter la base d'abord.")
	return dumps[-1]


def selection(docs: dict) -> list:
	"""Docs matière (sans `_rev`) à taguer, triés par `_id`."""
	sortie = []
	for _id in sorted(docs):
		doc = docs[_id]
		if doc.get("type") != "item" or not isinstance(doc.get("fabrication"), dict):
			continue
		if doc["fabrication"].get("base_item"):
			continue   # une variante, pas une matière
		tags = list(doc.get("tags") or [])
		if TAG in tags or not (TAGS_PIECES & set(tags)) or not fabrication.apporte(doc):
			continue
		copie = {k: v for k, v in doc.items() if k != "_rev"}
		copie["tags"] = tags + [TAG]
		sortie.append(copie)
	return sortie


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("--dump", default=None)
	args = ap.parse_args()
	dump = args.dump or _dump_le_plus_recent()
	with open(dump, encoding="utf-8") as f:
		docs = {d["_id"]: d for d in json.load(f)["docs"]}
	sortie = selection(docs)
	with open(os.path.join(RACINE, SORTIE), "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
	par_rarete: dict = {}
	for d in sortie:
		r = fabrication.rarete_matiere(d)
		par_rarete[r] = par_rarete.get(r, 0) + 1
	print(f"{len(sortie)} matière(s) → {SORTIE} (dump {os.path.basename(dump)})")
	print("  par rareté : " + ", ".join(f"{k} {v}" for k, v in sorted(par_rarete.items())))


if __name__ == "__main__":
	main()
