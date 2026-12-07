#!/usr/bin/env python
# dev/gen_hekla_caracteristiques.py
# Répliques de caractéristique de la descente de l'Hekla (demandes du 07/12/2026) : choix ouverts par la
# condition `caract_min` (caract BRUTE), marqués « [Int] » / « [Vol] » / « [Cha] » par le moteur —
# Intelligence (vieillard des Limbes, Malacoda, Lucifer), Volonté (Furies, Antée), Charisme (gardien enchaîné,
# prisonnier cornu), un palier combiné Int · Vol (Lucifer).
#
# DELTA seul (CLAUDE.md §11, §18) : relit les docs `pnj:*` du DUMP le plus récent et n'y pose que ces
# répliques (choix + nœud de réponse). Textes et seuils : `gen_quetes_de_l_hekla.REPLIQUES_CARACTERISTIQUES`,
# source unique, que `gen_quetes_de_l_hekla.generer` applique aussi — rejouer l'un ou l'autre ne les efface pas.
# Idempotent : un doc déjà à jour ne sort pas. Refuse toute erreur du linter de dialogues.
#
# Usage : python dev/gen_hekla_caracteristiques.py [jsons/telluris-dump-….json]
#   → jsons/hekla_caracteristiques_a_importer.json

import copy
import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

from utils import lint_dialogues  # noqa: E402


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


H = _charger("gen_quetes_de_l_hekla")

SORTIE = os.path.join(RACINE, "jsons", "hekla_caracteristiques_a_importer.json")


def generer(par_id):
	"""Docs `pnj:*` du dump retouchés (copies, sans `_rev`), dans l'ordre de `REPLIQUES_CARACTERISTIQUES` ;
	seulement ceux que les répliques changent."""
	sortie, vus = [], set()
	for pid, *_r in H.REPLIQUES_CARACTERISTIQUES:
		if pid in vus:
			continue
		vus.add(pid)
		if pid not in par_id:
			sys.exit(f"ERREUR : {pid} absent du dump")
		base = H.sans_rev(par_id[pid])
		doc = H.ajouter_repliques_caracteristiques(copy.deepcopy(base))
		if doc != base:
			sortie.append(doc)
	return sortie


def main(argv):
	with open(H.V.dernier_dump(argv), encoding="utf-8") as f:
		dump = json.load(f)
	docs = generer({d["_id"]: d for d in dump["docs"]})
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	rapport = lint_dialogues.analyser(docs)
	if rapport["erreurs"]:
		sys.exit("ERREUR (linter) :\n  " + "\n  ".join(
			str(t) for t in rapport["trouvailles"] if t.get("niveau") == "erreur"))
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs ({', '.join(d['_id'] for d in docs)}) → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
