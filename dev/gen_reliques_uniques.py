"""Matières des créatures uniques : bonus au-delà du plafond commun et pouvoirs — Auteur, 24/12/2026.

    python dev/gen_reliques_uniques.py [--dump chemin]

Sortie : jsons/reliques_uniques_a_importer.json   (carte d'import de /admin)

UN SEUL lot, le DELTA seul : les pouvoirs neufs (`competence:relique_*`) et les 25 matières —
reliques des grands démons, plumes des quatre archanges, six matières légendaires singulières, cinq
butins uniques ouverts au sur-mesure. Les blocs viennent de `gen_fabrication_matieres.MATIERES`,
seule vérité ; doc complet repris du dump. Refus de TOUT le lot si une matière ou un pouvoir manque,
ou si un `_id` neuf est déjà pris par autre chose. Idempotent : dump + lot ⇒ lot vide.
Une pièce déjà façonnée garde ses chiffres (`fabrication.assurer_variante`)."""

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import butins_uniques_table  # noqa: E402
import gen_fabrication_matieres as gfm  # noqa: E402
import grands_demons_table  # noqa: E402
import legendaires_table  # noqa: E402
import paradis_table  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "reliques_uniques_a_importer.json")
MATIERES = ["item:" + slug for table in (grands_demons_table.RELIQUES, paradis_table.PLUMES,
										 legendaires_table.SINGULIERES, butins_uniques_table.BUTINS)
			for slug in table]


def generer(docs: list) -> list:
	"""Docs à importer (delta). Lève ValueError sur toute incohérence, sans rien rendre."""
	base = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	sortie = []
	for doc in butins_uniques_table.docs_pouvoirs():
		existant = base.get(doc["_id"])
		if existant and existant.get("vocation") != butins_uniques_table.VOCATION:
			raise ValueError("%s existe déjà et n'est pas un pouvoir de relique" % doc["_id"])
		if existant is None:
			sortie.append(doc)
		elif any(existant.get(k) != v for k, v in doc.items()):
			sortie.append(dict(gfm._sans_rev(existant), **doc))
	pouvoirs = {d["_id"] for d in butins_uniques_table.docs_pouvoirs()} | set(base)
	for item_id in MATIERES:
		if item_id not in base:
			raise ValueError("matière absente du dump : %s" % item_id)
		entree = gfm.MATIERES[item_id]
		inconnus = [p for p in entree["modificateurs"].get("competences") or [] if p not in pouvoirs]
		if inconnus:
			raise ValueError("%s : pouvoir absent du dump : %s" % (item_id, ", ".join(inconnus)))
		doc = gfm.a_ecrire_depuis(entree, base[item_id])
		if doc is not None:
			sortie.append(doc)
	return sortie


def main() -> None:
	args = sys.argv[1:]
	dump = args[args.index("--dump") + 1] if "--dump" in args else sorted(
		glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	lignes = {i: gfm.MATIERES[i] for i in MATIERES}
	erreurs = gfm.erreurs_de_forme(lignes) + gfm.erreurs_de_budget(lignes) + gfm.effets_mal_diriges(lignes)
	if erreurs:
		sys.exit("ERREUR — rien n'est écrit :\n   " + "\n   ".join(erreurs))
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
