#!/usr/bin/env python
# dev/gen_cristaux_composes_commandables.py
# Salle des Harmoniques de Mu : les cristaux composés se COMMANDENT (demande du 20/12/2026), pour que le
# panneau achat/vente montre comment s'en fournir. Ce sont des `composant` (matières), écartés du catalogue
# de commande par `marche.item_commandable` : le tag `commandable` les y remet (dérogation existante, aucun
# code neuf). Le sur-mesure leur reste fermé (`marche.est_personnalisable`).
#
#   Prix : celui de la commande ordinaire (`commande.devis`) — la valeur du cristal, moins la REMISE des
#   composants de recette apportés (cristaux rouge, bleu, vert, blanc irisé) par le personnage, ses
#   compagnons, ses montures et leurs contenants (`routers/commande._porteurs`), plus la façon. Composant
#   introuvable ⇒ commande en attente de matériaux, que le devis nomme.
#
#   ⚠️ Le cristal DORÉ n'est pas ouvert : « les Sages ne l'ont jamais mis en vente » (lore), et la réserve
#   de la Salle (corail vivant + jaunes) le fabriquerait sans rien apporter.
#
# Seul le champ `tags` change ; le doc est ressorti ENTIER (import = PUT complet). Idempotent : un cristal
# déjà commandable n'est pas ressorti. DELTA seul (CLAUDE.md §18). Reporté dans gen_mu_temples_marche.
#
# Usage : python dev/gen_cristaux_composes_commandables.py [jsons/telluris-dump-….json]

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SORTIE = os.path.join(RACINE, "jsons", "cristaux_composes_commandables_a_importer.json")

TAG = "commandable"   # = utils.marche.TAG_COMMANDABLE (non importé : le module tire la base)

COMPOSES = (
	"item:cristal_compose_d_inertie",
	"item:cristal_compose_de_memoire",
	"item:cristal_compose_d_aurore",
	"item:cristal_compose_de_brume",
	"item:cristal_de_concorde",
)


def dernier_dump(argv):
	if len(argv) > 1:
		chemin = argv[1]
	else:
		dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
		if not dumps:
			sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
		chemin = dumps[-1]
	with open(chemin, encoding="utf-8") as f:
		return {d["_id"]: d for d in json.load(f)["docs"]}, os.path.basename(chemin)


def corrections(docs):
	"""Cristaux composés à qui manque le tag, ressortis entiers sans `_rev` (réattaché à l'import)."""
	sortie = []
	for iid in COMPOSES:
		doc = docs.get(iid)
		if doc is None:
			sys.exit(f"ERREUR : {iid} absent du dump")
		tags = list(doc.get("tags") or [])
		if TAG in tags:
			continue
		neuf = {k: v for k, v in doc.items() if k != "_rev"}
		neuf["tags"] = tags + [TAG]
		sortie.append(neuf)
	return sortie


def main(argv):
	docs, nom = dernier_dump(argv)
	print(f"Dump : {nom}")
	sortie = corrections(docs)
	if not sortie:
		print("Rien à changer : le dump est à jour.")
		return
	for d in sortie:
		print(f"  {d['_id']} : + {TAG}")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump(sortie, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print(f"{len(sortie)} items -> {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
