# Indices vers « La descente » (Mu, rang A) — delta seul.
#
# Après « Une confiance qui se mérite », rien ne disait au joueur qu'Aélis, au fare des Marées, tient
# la suite. Ana, Moana, Rangi et Hemi reçoivent une réplique (`gen_quetes_de_mu.INDICES_DESCENTE`),
# visible de la confiance réussie jusqu'à la première entrée dans le réseau ancien.
#
# Les quatre PNJ sont RELUS du dump (ce qui a été retouché en base survit) et seul le choix
# `indice_descente` + son nœud y sont posés : rejouable, idempotent. `gen_quetes_de_mu.py` porte la
# même réplique, son rejeu ne l'efface donc pas.
#
#   python dev/gen_indices_descente_mu.py [dump]  →  jsons/indices_descente_mu_a_importer.json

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


G = _charger("gen_quetes_de_mu")
SORTIE = os.path.join(RACINE, "jsons", "indices_descente_mu_a_importer.json")


def generer(par_id):
	docs = []
	for pid in G.INDICES_DESCENTE:
		if pid not in par_id:
			sys.exit(f"ERREUR : {pid} absent du dump")
		docs.append(G.indice_descente(G.sans_rev(par_id[pid])))
	return docs


def main(argv):
	with open(G.V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	erreurs = [f"{d['_id']} [{t.get('noeud')}] : {t.get('message')}" for d in docs
			   for t in lint_dialogues.analyser_doc(d) if t.get("niveau") == "erreur"]
	if erreurs:
		sys.exit("ERREUR :\n  " + "\n  ".join(erreurs))
	docs = [d for d in docs if G.sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)} :", ", ".join(d["_id"] for d in docs))


if __name__ == "__main__":
	main(sys.argv)
