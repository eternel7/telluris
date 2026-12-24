"""Objets uniques : bonus records et pouvoirs déjà connus — Auteur, 24/12/2026.

    python dev/gen_objets_uniques.py [--dump chemin]

Sortie : jsons/objets_uniques_a_importer.json   (carte d'import de /admin)

UN SEUL lot, le DELTA seul : les objets de `objets_uniques_table.RETOUCHES`, doc complet repris du dump,
et la Renaissance (dev/butins_uniques_table.py) si la base ne l'a pas encore — le lot s'importe donc avant
ou après `reliques_uniques`. Refus de TOUT le lot si un objet manque. Idempotent : dump + lot ⇒ lot vide.
Les variantes sur mesure déjà façonnées gardent leurs chiffres."""

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import butins_uniques_table  # noqa: E402
import objets_uniques_table as table  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "objets_uniques_a_importer.json")


def generer(docs: list) -> list:
	"""Docs à importer (delta). Lève ValueError si un objet manque, sans rien rendre."""
	base = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	absents = [i for i in table.RETOUCHES if i not in base]
	if absents:
		raise ValueError("objet(s) absent(s) du dump : " + ", ".join(absents))
	sortie = []
	if table.RENAISSANCE not in base:
		sortie += [d for d in butins_uniques_table.docs_pouvoirs() if d["_id"] == table.RENAISSANCE]
	for item_id in table.RETOUCHES:
		doc = {k: v for k, v in base[item_id].items() if k != "_rev"}
		neuf = table.retoucher(doc)
		if neuf != doc:
			sortie.append(neuf)
	return sortie


def main() -> None:
	args = sys.argv[1:]
	dump = args[args.index("--dump") + 1] if "--dump" in args else sorted(
		glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		docs = json.load(f)["docs"]
	try:
		sortie = generer(docs)
	except ValueError as err:
		sys.exit("ERREUR — rien n'est écrit : %s" % err)
	print("source : %s\n%d doc(s) à importer" % (os.path.basename(dump), len(sortie)))
	if not sortie:
		print("rien à importer : fichier non réécrit")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print("écrit " + os.path.relpath(SORTIE, RACINE))


if __name__ == "__main__":
	main()
