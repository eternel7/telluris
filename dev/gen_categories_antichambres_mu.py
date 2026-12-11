#!/usr/bin/env python
# dev/gen_categories_antichambres_mu.py
# Antichambres des personnalités de Mu : une vraie catégorie (demande du 12/12/2026). Elles étaient en
# `chemin`, donc sans pictogramme sur la carte de /play (`utils/enseignes_icones.METIERS`, résolu par
# catégorie). Seul le champ `categorie` change ; le doc est ressorti ENTIER (import = PUT complet).
#
#   lieu:conseil_et_templiers_de_mu   → commanderie               ✝️
#   lieu:ouvrages_de_la_peripherie    → institut_des_architectes  📐
#   lieu:reseau_ancien_de_mu          → bastion_paladin           🏰
#   lieu:temple_de_tangaroa_de_mu     → temple                    🛐  (Mu gagne le trait `donjon` des guides)
#   lieu:quai_des_pecheurs_de_mu      → quai                      ⚓  (Mu gagne le trait `port` des guides)
#
# Idempotent : un lieu déjà dans sa catégorie n'est pas ressorti. DELTA seul (CLAUDE.md §18).
#
# Usage : python dev/gen_categories_antichambres_mu.py

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

SORTIE = os.path.join(RACINE, "jsons", "categories_antichambres_mu_a_importer.json")

CATEGORIES = {
	"lieu:conseil_et_templiers_de_mu": "commanderie",
	"lieu:ouvrages_de_la_peripherie": "institut_des_architectes",
	"lieu:reseau_ancien_de_mu": "bastion_paladin",
	"lieu:temple_de_tangaroa_de_mu": "temple",
	"lieu:quai_des_pecheurs_de_mu": "quai",
}


def dernier_dump():
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	with open(dumps[-1], encoding="utf-8") as f:
		return {d["_id"]: d for d in json.load(f)["docs"]}, os.path.basename(dumps[-1])


def corrections(docs):
	"""Docs dont la catégorie change, ressortis entiers sans `_rev` (réattaché à l'import)."""
	from utils import enseignes_icones
	sortie = []
	for lid, cat in CATEGORIES.items():
		assert cat in enseignes_icones.METIERS, cat
		doc = docs.get(lid)
		if doc is None:
			sys.exit(f"ERREUR : {lid} absent du dump")
		if doc.get("categorie") == cat:
			continue
		neuf = {k: v for k, v in doc.items() if k != "_rev"}
		print(f"  {lid} : {doc.get('categorie')} -> {cat}")
		neuf["categorie"] = cat
		sortie.append(neuf)
	return sortie


def main():
	docs, nom = dernier_dump()
	print(f"Dump : {nom}")
	sortie = corrections(docs)
	if not sortie:
		print("Rien à changer.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump(sortie, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print(f"{len(sortie)} lieux -> {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main()
