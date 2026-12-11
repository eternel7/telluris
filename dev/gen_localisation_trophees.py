"""Localisation des recettes à TROPHÉE (Auteur, 11/12/2026, questionnaire).

Les recettes à trophée de dev/gen_trophees.py et dev/gen_trophees_legendaires.py étaient
MONDIALES : dès qu'une grande maison s'ouvre à Reykjavik, elle prenait commande d'une étole de
Gwyn ap Nudd ou d'une jaque de Twrch Trwyth. Décision : portée `gen_trophees.PORTEE_TROPHEES`
= Europe hors Islande (Reykjavik ne travaille que ses dragons tombés).

- Seules les recettes à trophée SANS portée sont touchées : une recette déjà portée la garde
  (Casque cornu, porté Europe par dev/gen_localisation_armes.py, laissé tel quel — Auteur ;
  pièces de Reykjavik, portées par la cité).
- Recettes `sur_commande` (variantes) jamais touchées.

    python dev/gen_localisation_trophees.py [--dump jsons/telluris-dump-*.json]

Sortie : jsons/localisation_trophees_a_importer.json — DELTA seul (recettes reprises du dump
avec `lieu_portee` : PUT complet, les autres clés survivent). Rejeu sur une base à jour ⇒
aucun fichier.

⚠️ Refus (rien n'est écrit) : une portée qui n'est pas un lieu du dump, ou une pièce qui ne se
commanderait plus dans AUCUNE maison de sa catégorie.
"""

import argparse
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from gen_recettes_orphelins import brancher_moteur, dernier_dump   # noqa: E402
from gen_trophees import PORTEE_TROPHEES                           # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "localisation_trophees_a_importer.json")


def construire(docs: list, marche) -> tuple:
	"""(delta, erreurs, stats) — recettes à trophée mondiales → portée `PORTEE_TROPHEES`."""
	index = {d["_id"]: d for d in docs}
	erreurs, delta = [], []
	stats = {"deja_portees": 0, "localisees": 0}
	for lid in PORTEE_TROPHEES:
		if lid not in index:
			erreurs.append("%s : portée qui n'est pas un lieu du dump" % lid)
	lieux = [d for d in docs if d["_id"].startswith("lieu:")]
	for r in sorted((d for d in docs if d["_id"].startswith("recette:")), key=lambda d: d["_id"]):
		if not marche.est_recette_trophee(r) or marche.est_sur_commande(r):
			continue
		if marche.portees_recette(r):
			stats["deja_portees"] += 1
			continue
		apres = {k: v for k, v in r.items() if k != "_rev"} | {"lieu_portee": list(PORTEE_TROPHEES)}
		cat = r.get("lieu_categorie") or ""
		if not any(cat in marche.categories_incluses(l.get("categorie") or "")
				   and marche.portee_recette_ok(apres, l) for l in lieux):
			erreurs.append("%s : plus aucune maison « %s » dans sa portée" % (r["_id"], cat))
			continue
		delta.append(apres)
		stats["localisees"] += 1
	return delta, erreurs, stats


def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser()
	ap.add_argument("--dump", default=None)
	args = ap.parse_args()
	chemin = args.dump or dernier_dump()
	print("source : %s" % os.path.relpath(chemin, RACINE))
	docs = [d for d in json.load(open(chemin, encoding="utf-8"))["docs"]
			if isinstance(d, dict) and d.get("_id")]
	marche = brancher_moteur(docs)
	delta, erreurs, stats = construire(docs, marche)
	if erreurs:
		print("\n%d ERREUR(S) — rien n'est écrit :" % len(erreurs))
		for e in erreurs:
			print("  ✗ " + e)
		sys.exit(1)
	print("%d recette(s) à trophée déjà portée(s) (laissées) ; %d localisée(s) Europe hors Islande"
		  % (stats["deja_portees"], stats["localisees"]))
	if not delta:
		print("Base à jour — aucun fichier écrit.")
		return
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(delta, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print("→ %s" % os.path.relpath(SORTIE, RACINE))


if __name__ == "__main__":
	main()
