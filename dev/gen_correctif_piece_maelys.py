#!/usr/bin/env python
# dev/gen_correctif_piece_maelys.py
# Choix d'amorce de « La pièce derrière le mur » restés ouverts après la quête (Auteur, 20/12/2026).
#
# `dev/retires/gen_piece_derriere_le_mur.py` écrivait `dict(AVANT, quete_reussie={"id": JUMIEGES})` :
# la clé `quete_reussie` de AVANT (« la pièce PAS encore réussie ») était ÉCRASÉE par celle de Jumièges.
# Restait « pièce non active ET Jumièges réussie » ⇒ le choix revenait une fois la pièce rendue, à côté
# de sa réplique « après » (Maëlys : « Une affaire pour moi, maîtresse ? » + « Pas de porte rouge… »).
#
# Correctif : la condition nomme les DEUX quêtes sous `quete_reussie` en LISTE (ET, `pnj._quete_nommee_ok`) :
#   pièce ni active ni réussie ET Jumièges réussie.
#   · pnj:maelys              accueil › piece_villard   « Une affaire pour moi, maîtresse ? »
#   · pnj:eleonore_de_vaugirard accueil › piece_institut « Rien de l'Institut, pour moi ? »
#
# Seule la `condition` de ces deux choix change ; chaque PNJ est RELU au dump le plus récent (idempotent).
# ⚠️ UN SEUL FICHIER À IMPORTER (CLAUDE.md §18) : seuls les PNJ qui changent partent.
#
# Usage : python dev/gen_correctif_piece_maelys.py [jsons/telluris-dump-….json]
# Sortie : jsons/correctif_piece_maelys_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "correctif_piece_maelys_a_importer.json")

Q_PIECE = "quete:piece_derriere_le_mur"
Q_JUMIEGES = "quete:escorte_aelis_abbaye_de_jumieges"

CONDITION = {
	"quete_active": {"id": Q_PIECE, "attendu": False},
	"quete_reussie": [{"id": Q_JUMIEGES}, {"id": Q_PIECE, "attendu": False}],
}

# (PNJ, nœud, id du choix)
CIBLES = [
	("pnj:maelys", "accueil", "piece_villard"),
	("pnj:eleonore_de_vaugirard", "accueil", "piece_institut"),
]


def _sans_rev(doc):
	d = copy.deepcopy(doc)
	d.pop("_rev", None)
	return d


def generer(par_id):
	"""Les PNJ des CIBLES, RELUS au dump, condition du choix remplacée. Tous rendus (delta filtré dans `main`)."""
	docs = {}
	for pid, nid, cid in CIBLES:
		if pid not in par_id:
			sys.exit(f"ERREUR : {pid} absent du dump")
		doc = docs.setdefault(pid, _sans_rev(par_id[pid]))
		choix = [c for c in ((doc["dialogue"]["noeuds"].get(nid) or {}).get("choix") or []) if c.get("id") == cid]
		if len(choix) != 1:
			sys.exit(f"ERREUR : {pid} › {nid} : choix « {cid} » introuvable ou en double")
		choix[0]["condition"] = copy.deepcopy(CONDITION)
	return list(docs.values())


def dernier_dump(argv):
	if len(argv) > 1:
		return argv[1]
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	return dumps[-1]


def main(argv):
	with open(dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = [d for d in generer(par_id) if d != _sans_rev(par_id[d["_id"]])]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs ({', '.join(d['_id'] for d in docs)}) → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
