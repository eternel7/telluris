#!/usr/bin/env python
# dev/gen_echos_du_colisee.py
# Trois échos du Colisée dans l'arc du Paradis (docs/plan_paradis.md § 11) : dialogue seul, sur deux PNJ.
#   · Raphaël : une question selon la voie prise à Rome, le sang (Colisée) ou l'encre (Marozia) ;
#   · Spiculus : au retour, il reconnaît la gorge qui brûle ; si la sentence a été refusée, les loges se taisent.
# Textes : écrits dans dev/gen_quetes_du_paradis.py (source de l'arc). Ce script n'en livre QUE ces deux docs : rejouer
# l'arc entier ressortirait Fabia, le château, la grotte, Lucifer et Aélis dans un état antérieur à leurs retouches.
# Usage : python dev/gen_echos_du_colisee.py [jsons/telluris-dump-….json]

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))
import gen_quetes_du_paradis as G  # noqa: E402
from utils import lint_dialogues  # noqa: E402

SORTIE = os.path.join(G.RACINE, "jsons", "echos_du_colisee_a_importer.json")
# PNJ → (nœud qui reçoit les choix, choix neufs, nœuds neufs)
ECHOS = {G.RAPHAEL: ("questions", ("sang", "encre"), ("sang", "encre")),
		 G.SPICULUS: ("accueil", ("silence_scelle", "silence_refuse", "muettes"), ("silence", "muettes"))}


def generer(par_id):
	"""Les deux docs du dump, augmentés des seuls choix et nœuds des échos (rejeu sans effet)."""
	source = {d["_id"]: d for d in G.les_archanges() + [G.spiculus()]}
	docs = []
	for pid, (depart, choix, noeuds) in ECHOS.items():
		doc = json.loads(json.dumps(G.sans_rev(par_id[pid])))
		arbre, neuf = doc["dialogue"]["noeuds"], source[pid]["dialogue"]["noeuds"]
		ordre = [c["id"] for c in neuf[depart]["choix"]]
		garde = [c for c in arbre[depart]["choix"] if c["id"] not in choix]
		ajout = [c for c in neuf[depart]["choix"] if c["id"] in choix]
		# Insérés devant le premier choix qui les suit dans la source (« la loi », la sortie).
		suivant = ordre[max(ordre.index(c) for c in choix) + 1]
		i = next((i for i, c in enumerate(garde) if c["id"] == suivant), len(garde))
		# Déjà posés : ils gardent leur place (d'autres lots ont pu écrire après eux).
		i = next((i for i, c in enumerate(arbre[depart]["choix"]) if c["id"] in choix), i)
		arbre[depart]["choix"] = garde[:i] + ajout + garde[i:]
		arbre.update({n: neuf[n] for n in noeuds})
		docs.append(doc)
	return docs


def main(argv):
	with open(G.V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	bilan = lint_dialogues.analyser(docs)
	if bilan["erreurs"] or bilan["avertissements"]:
		sys.exit("ERREUR : " + json.dumps(bilan["trouvailles"], ensure_ascii=False, indent=1))
	docs = [d for d in docs if G.sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, G.RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
