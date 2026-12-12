#!/usr/bin/env python
# dev/gen_carte_tertre.py
# « Les feux du tertre » sur la carte (demande du 12/12/2026) : l'offre d'apport de Þórir reçoit la
# `localisation` du tertre — la case de la lande d'Islande où s'ouvre `lieu:tertre_de_karr` — et l'onglet 📜
# montre le bouton 🗺️ (`quetes.quete_detail` ; une quête déjà acceptée relit l'offre, utils/carte_quete.py).
#
# Delta seul : le doc `pnj:thorir_de_la_lande` du DUMP, où seule l'offre change ; la valeur vient de
# `gen_quetes_islande.offre_tertre` (source unique, déjà à jour pour un rejeu de ce générateur-là).
#
#   python dev/gen_carte_tertre.py [dump.json]   → jsons/carte_tertre_a_importer.json

import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

from utils import apport, lint_dialogues  # noqa: E402


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


Q = _charger("gen_quetes_islande")
SORTIE = os.path.join(RACINE, "jsons", "carte_tertre_a_importer.json")


def generer(par_id: dict) -> list:
	if Q.THORIR not in par_id:
		sys.exit(f"ERREUR : {Q.THORIR} absent du dump")
	doc = Q.sans_rev(par_id[Q.THORIR])
	offre = ((doc.get("services") or {}).get("apport") or {}).get("offre")
	if not isinstance(offre, dict) or offre.get("id") != Q.Q_TERTRE:
		sys.exit(f"ERREUR : l'offre de {Q.THORIR} n'est plus {Q.Q_TERTRE}")
	offre["localisation"] = Q.offre_tertre()["localisation"]
	if apport.localisation_spec(offre["localisation"]) is None:
		sys.exit("ERREUR : localisation illisible")
	return [doc]


def main(argv):
	with open(Q.V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	lint = lint_dialogues.analyser(docs)
	if lint["erreurs"]:
		sys.exit("ERREUR (linter) :\n  " + "\n  ".join(str(t) for t in lint["trouvailles"]))
	docs = [d for d in docs if Q.sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} doc → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv[1:])
