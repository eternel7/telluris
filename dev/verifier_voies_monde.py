"""Vérifie qu'il n'y a PAS DE TROU dans les déplacements du monde : sur chaque carte de pays et
d'une carte à l'autre.

Même code que l'outil 🛤️ de /admin/cartes-monde (`templates/scripts/voies_monde.js`, par
`dev/verifier_voies_monde.js`) : règle de pas `MONDE_REGLE` (cases à 1 et à 5 accessibles, 0
inaccessible, murs nav), connexions orientées (`bouton: false`), traversées maritimes ; un lieu
hors carte (ville, quai…) compte pour un bloc. Portails écartés (téléportation) sauf
`--avec-portails`.

Région classée : principale · piège (on y entre, on n'en sort pas) · sans entrée (on en sort,
on n'y entre pas) · isolée. Une région « isolée » est souvent une MER fermée par les murs nav
de la côte : à juger sur l'outil de la page.

Usage : python dev/verifier_voies_monde.py [dump.json] [--avec-portails] [--min 20] [--json]
Code 1 s'il reste une case de porte hors règle ou un piège.
"""

import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dev.gen_grille_image import charger_dump, trouver_image  # noqa: E402
from utils import superposition_monde  # noqa: E402

STATUTS = {"piege": "PIÈGE (on y entre sans pouvoir en sortir)", "sans_entree": "sans entrée (aller simple vers le monde)",
	"isolee": "isolée (ni entrée ni sortie)"}


def _eau(lieu):
	chemin = trouver_image(lieu.get("image") or "") if lieu.get("image") else None
	dims = lieu.get("dimensions") or {}
	return superposition_monde.eau_de_l_image(chemin, dims["x"], dims["y"]) if chemin else None


def analyser(docs, avec_portails=False):
	entree = superposition_monde.donnees_voies(
		[d for d in docs if d.get("type") == "lieu"],
		[d for d in docs if d.get("type") == "connection"],
		[d for d in docs if str(d.get("_id", "")).startswith("traversee:")],
		eau_de=_eau,
	)
	with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
		json.dump(entree, f)
	try:
		args = ["node", os.path.join(os.path.dirname(__file__), "verifier_voies_monde.js"), f.name]
		if avec_portails:
			args.append("--avec-portails")
		sortie = subprocess.run(args, capture_output=True, text=True, check=True).stdout
	finally:
		os.unlink(f.name)
	return json.loads(sortie), entree["lieux"]


def main() -> int:
	args = [a for a in sys.argv[1:] if not a.startswith("--")]
	mini = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 1
	if "--min" in sys.argv:
		args = [a for a in args if a != str(mini)]
	rapport, labels = analyser(charger_dump(args[0] if args else None), "--avec-portails" in sys.argv)
	if "--json" in sys.argv:
		print(json.dumps(rapport, ensure_ascii=False, indent=1))
		return 0
	part = rapport["principales"] / max(1, rapport["cases"])
	print(f"{rapport['cartes']} cartes · {rapport['liens']} liens · {rapport['composantes']} composantes")
	print(f"Cases praticables dans le réseau principal : {rapport['principales']} / {rapport['cases']} ({part:.0%}, mers comprises)")
	mers = [t for t in rapport["trous"] if t.get("nature") == "mer"]
	print(f"Mers et lacs fermés par la côte (hors réseau, attendu) : {len(mers)} région(s), "
		f"{sum(t['taille'] for t in mers)} cases")
	bords = [t for t in rapport["trous"] if t.get("nature") == "bord"]
	print(f"Bandes de bord (cadre décoratif laissé praticable) : {len(bords)} région(s), "
		f"{sum(t['taille'] for t in bords)} cases")
	par_carte = {}
	for t in rapport["trous"]:
		if t["taille"] >= mini and t.get("nature") == "terre":
			par_carte.setdefault(t["carte"], []).append(t)
	print(f"\nTerres hors du réseau principal (≥ {mini} case(s)) : {sum(len(v) for v in par_carte.values())}")
	for carte, trous in sorted(par_carte.items(), key=lambda kv: -sum(t["taille"] for t in kv[1])):
		print(f"  {labels.get(carte, carte)} ({carte}) — {sum(t['taille'] for t in trous)} cases")
		for t in trous:
			print(f"    · {t['taille']} cases autour de {t['centre']} — {STATUTS.get(t['statut'], t['statut'])}")
	anomalies = rapport["anomalies"]
	print(f"\nCases de porte hors règle : {len(anomalies)}")
	for a in anomalies:
		print(f"  ✗ {a['lien']} : {a['carte']} {a['pos']} — {a['genre']}" + (f" (terrain {a['valeur']})" if "valeur" in a else ""))
	hors = [l for l in rapport["lieux_hors"]]
	print(f"\nLieux hors réseau principal : {len(hors)}")
	for l in hors[:40]:
		print(f"  · {labels.get(l['lieu'], l['lieu'])} ({l['lieu']}) — {STATUTS.get(l['statut'], l['statut'])}")
	pieges = [t for t in rapport["trous"] if t["statut"] == "piege" and t.get("nature") == "terre"]
	return 1 if anomalies or pieges else 0


if __name__ == "__main__":
	sys.exit(main())
