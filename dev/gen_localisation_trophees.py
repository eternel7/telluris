"""Localisation des recettes à TROPHÉE (Auteur, 11/12/2026, deux questionnaires).

Les recettes à trophée de dev/gen_trophees.py et dev/gen_trophees_legendaires.py étaient
MONDIALES : dès qu'une grande maison s'ouvre à Reykjavik, elle prenait commande d'une étole de
Gwyn ap Nudd ou d'une jaque de Twrch Trwyth. Décision : une espèce dont la région légendaire est
ÉVIDENTE (`gen_trophees.REGIONS_TROPHEES`) donne à ses recettes la portée « sa région + la
France » ; toute autre reste mondiale (Islande comprise : loup géant, wyverne, mammouth, dragon
empereur, anges, démons, dragons sans terre…).

- Recettes TENUES par ce script : sans portée, à la portée Europe hors Islande d'un premier lot
  du même jour (`ANCIENNE`), ou déjà à leur portée cible. Toute autre portée est laissée (Casque
  cornu, porté Europe par dev/gen_localisation_armes.py — Auteur ; pièces de Reykjavik).
- Recettes `sur_commande` (variantes) jamais touchées.

    python dev/gen_localisation_trophees.py [--dump jsons/telluris-dump-*.json]

Sortie : jsons/localisation_trophees_a_importer.json — DELTA seul (recettes reprises du dump,
`lieu_portee` posé ou retiré : PUT complet, les autres clés survivent). Rejeu sur une base à
jour ⇒ aucun fichier.

⚠️ Refus (rien n'est écrit) : une portée qui n'est pas un lieu du dump, une espèce de la table
qui n'est pas la `source_espece` du trophée, ou une pièce qui ne se commanderait plus dans
AUCUNE maison de sa catégorie.
"""

import argparse
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from gen_localisation_armes import EUROPE                                       # noqa: E402
from gen_recettes_orphelins import brancher_moteur, dernier_dump                # noqa: E402
from gen_trophees import FRANCE, REGIONS_TROPHEES, espece_du_trophee, portee_trophee  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "localisation_trophees_a_importer.json")

# Portée du premier lot (11/12, Europe hors Islande), remplacée le même jour : reconnue comme la
# nôtre si elle a déjà été importée.
ANCIENNE = frozenset(l for l in EUROPE if l != "lieu:islande")


def construire(docs: list, marche) -> tuple:
	"""(delta, erreurs, stats) — portée de chaque recette à trophée tenue par ce script."""
	index = {d["_id"]: d for d in docs}
	erreurs, delta = [], []
	stats = {"laissees": 0, "regionales": 0, "mondiales": 0, "deja": 0}
	for lid in sorted({FRANCE}.union(*REGIONS_TROPHEES.values())):
		if lid not in index:
			erreurs.append("%s : portée qui n'est pas un lieu du dump" % lid)
	lieux = [d for d in docs if d["_id"].startswith("lieu:")]
	for r in sorted((d for d in docs if d["_id"].startswith("recette:")), key=lambda d: d["_id"]):
		if not marche.est_recette_trophee(r) or marche.est_sur_commande(r):
			continue
		trophee = sorted(marche.cles_trophee(r))[0]
		cible = portee_trophee(trophee)
		actuelle = set(marche.portees_recette(r))
		if actuelle and actuelle != ANCIENNE and actuelle != set(cible):
			stats["laissees"] += 1
			continue
		espece = espece_du_trophee(trophee)
		source = (index.get(trophee) or {}).get("source_espece")
		if espece and source != "espece:" + espece:
			erreurs.append("%s : trophée %s rattaché à « %s » par son id, à %s par le dump"
						   % (r["_id"], trophee, espece, source))
			continue
		apres = {k: v for k, v in r.items() if k not in ("_rev", "lieu_portee")}
		if cible:
			apres["lieu_portee"] = cible
		cat = r.get("lieu_categorie") or ""
		if not any(cat in marche.categories_incluses(l.get("categorie") or "")
				   and marche.portee_recette_ok(apres, l) for l in lieux):
			erreurs.append("%s : plus aucune maison « %s » dans sa portée" % (r["_id"], cat))
			continue
		if apres == {k: v for k, v in r.items() if k != "_rev"}:
			stats["deja"] += 1
			continue
		delta.append(apres)
		stats["regionales" if cible else "mondiales"] += 1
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
	for d in delta:
		print("  %-70s %s" % (d["_id"], ", ".join(d.get("lieu_portee") or ["— mondiale"])))
	print("%d recette(s) portée(s) ailleurs (laissées) ; %d déjà à jour ; à importer : %d "
		  "régionale(s), %d mondiale(s)" % (stats["laissees"], stats["deja"], stats["regionales"],
										   stats["mondiales"]))
	if not delta:
		print("Base à jour — aucun fichier écrit.")
		if os.path.exists(SORTIE):
			os.remove(SORTIE)
		return
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(delta, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print("→ %s" % os.path.relpath(SORTIE, RACINE))


if __name__ == "__main__":
	main()
