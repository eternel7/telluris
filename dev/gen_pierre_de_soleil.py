"""Pierre de soleil : tag `navigation` et description (Auteur, 05/12/2026) — la pierre portée par un
membre du groupe divise par deux la chance de rencontre des traversées maritimes
(`TRAVERSEE_NAVIGATION_TAG` / `_FACTEUR`, routers/traversee.py).

    python dev/gen_pierre_de_soleil.py [chemin/vers/telluris-dump-*.json]

Sortie : jsons/pierre_de_soleil_a_importer.json — `item:Pierre_de_soleil` relu du dump (PUT complet :
ses autres clés survivent), `tags` et `description` repris de dev/gen_specialites_reykjavik.ITEMS, la
source. Base à jour ⇒ aucun fichier.
"""

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_specialites_reykjavik import ITEMS  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "pierre_de_soleil_a_importer.json")
ID, SLUG = "item:Pierre_de_soleil", "Pierre_de_soleil"


def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	chemin = sys.argv[1] if len(sys.argv) > 1 else sorted(
		glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	par_id = {d["_id"]: d for d in json.load(open(chemin, encoding="utf-8"))["docs"] if d.get("_id")}
	print("source : %s" % os.path.relpath(chemin, RACINE))
	if ID not in par_id:
		sys.exit("ERREUR : %s absent du dump — importer d'abord jsons/specialites_reykjavik_a_importer.json" % ID)
	avant = {k: v for k, v in par_id[ID].items() if k != "_rev"}
	apres = avant | {"tags": list(ITEMS[SLUG]["tags"]), "description": ITEMS[SLUG]["description"]}
	if apres == avant:
		print("Base à jour — aucun fichier écrit.")
		return 0
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump([apres], f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print("1 doc (%s) → %s" % (", ".join(k for k in apres if apres[k] != avant.get(k)), os.path.relpath(SORTIE, RACINE)))
	return 0


if __name__ == "__main__":
	sys.exit(main())
