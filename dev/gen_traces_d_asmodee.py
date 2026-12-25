#!/usr/bin/env python
# dev/gen_traces_d_asmodee.py
# Trois traces ambiguës d'Asmodée à Rome (Auteur, 25/12/2026 ; docs/plan_paradis.md § 13) : dialogue seul, quatre PNJ.
#   · Albéric et Marozia : sur les fresques, un convive couronné, la jambe sur un tabouret ;
#   · Asmodée : des nouvelles de trois jardins, dont les roses du Palatin ;
#   · Raphaël : la balance penche pour une même maison de Rome, de plus en plus.
# ⚠️ Chaque trace garde son explication banale (la fève, la goutte, l'usure) ; aucun texte ne confirme ni ne relie.
# Textes : écrits dans dev/gen_quetes_du_paradis.py et dev/gen_grands_demons.py, à ne pas rejouer en entier. Raphaël part
# de son écho du Colisée (dev/gen_echos_du_colisee.py), qu'il soit importé ou non.
# Usage : python dev/gen_traces_d_asmodee.py [jsons/telluris-dump-….json]

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))
import gen_echos_du_colisee as E  # noqa: E402
import gen_grands_demons as D  # noqa: E402
from utils import lint_dialogues  # noqa: E402

G = E.G
SORTIE = os.path.join(G.RACINE, "jsons", "traces_d_asmodee_a_importer.json")
ASMODEE = "pnj:asmodee"
# PNJ → (nœuds qui reçoivent le choix, choix neuf, nœuds neufs)
TRACES = {G.ALBERIC: (("accueil",), "visages", ("visages",)),
		  G.MAROZIA: (("accueil",), "fresques", ("fresques",)),
		  G.RAPHAEL: (("questions",), "penche", ("penche",)),
		  ASMODEE: (("accueil", "parler"), "jardins", ("jardins", "roses"))}


def generer(par_id):
	"""Les quatre docs du dump, augmentés des seuls choix et nœuds des traces (rejeu sans effet)."""
	sources = {d["_id"]: d for d in [G.alberic(), G.marozia()] + G.les_archanges() + D.les_demons()}
	base = {**par_id, **{d["_id"]: d for d in E.generer(par_id) if d["_id"] == G.RAPHAEL}}
	docs = []
	for pid, (parents, cid, noeuds) in TRACES.items():
		doc = json.loads(json.dumps(G.sans_rev(base[pid])))
		arbre, neuf = doc["dialogue"]["noeuds"], sources[pid]["dialogue"]["noeuds"]
		for parent in parents:
			ordre = [c["id"] for c in neuf[parent]["choix"]]
			garde = [c for c in arbre[parent]["choix"] if c["id"] != cid]
			# Juste après la question qui la précède dans la source : même ordre qu'un rejeu de l'arc entier.
			i = 1 + [c["id"] for c in garde].index(ordre[ordre.index(cid) - 1])
			arbre[parent]["choix"] = garde[:i] + [neuf[parent]["choix"][ordre.index(cid)]] + garde[i:]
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
