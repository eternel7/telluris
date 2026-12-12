#!/usr/bin/env python
# dev/gen_vallon_passages.py
# Vallon des Gelées (12/12/2026) : la grille du sous-bois a été redessinée en base, et ses deux cases de passage
# sont tombées sur des cases bloquées — (1, 9) depuis la prairie, (17, 0) vers le creux de la Mère-gelée : on y
# apparaissait dans un mur et le dernier étage ne s'empruntait plus. Chacune passe sur la case praticable voisine
# ((1, 8), (16, 0)), joignables l'une de l'autre. Contrôle : `gen_vallon_des_gelees.controler`
# (`tests/test_vallon_des_gelees.py::test_aucune_faute_de_generateur`).
#
# Delta seul : les deux `connection` du DUMP, seul le `pos` du nœud du sous-bois change. Le générateur du vallon
# garde ensuite les cases de la base (« une case déplacée dans l'éditeur fait foi »).
#
#   python dev/gen_vallon_passages.py [dump.json]   → jsons/vallon_passages_a_importer.json

import copy
import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


V = _charger("gen_vallon_des_gelees")
SORTIE = os.path.join(RACINE, "jsons", "vallon_passages_a_importer.json")
# (lien, ancienne case, nouvelle case) — nœud du sous-bois.
DEPLACEMENTS = (
	("link:vallon_des_gelees_prairie_to_sous_bois", [1, 9], [1, 8]),
	("link:vallon_des_gelees_sous_bois_to_creux", [17, 0], [16, 0]),
)


def generer(par_id: dict) -> list:
	docs = []
	for lid, avant, apres in DEPLACEMENTS:
		if lid not in par_id:
			sys.exit(f"ERREUR : {lid} absent du dump")
		doc = V.sans_rev(par_id[lid])
		noeud = next((n for n in doc["nodes"] if n.get("lieu") == V.SOUS_BOIS), None)
		if noeud is None:
			sys.exit(f"ERREUR : {lid} ne touche plus le sous-bois")
		if list(noeud.get("pos") or []) == apres:
			continue
		if list(noeud.get("pos") or []) != avant:
			sys.exit(f"ERREUR : {lid} est en {noeud.get('pos')}, retouché depuis : ne rien écraser")
		noeud["pos"] = list(apres)
		docs.append(doc)
	return docs


def main(argv):
	with open(V.dernier_dump(["", *argv]), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	apres = {**par_id, **{d["_id"]: d for d in docs}}
	fautes = V.controler(V.generer(apres), apres)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv[1:])
