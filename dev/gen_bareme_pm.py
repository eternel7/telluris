#!/usr/bin/env python
"""Barème des PM des actives (Auteur, 06/12/2026) appliqué aux compétences DÉJÀ EN BASE.

    python dev/gen_bareme_pm.py [--dump jsons/telluris-dump-….json]

`dev/gen_competences_1_10.py` porte le barème (`COEF_PM`, `COEF_PM_ZONE`) mais ne réémet
jamais une compétence déjà importée. Ce script relit le dump le plus récent et, pour chaque
active ARCHÉTYPÉE de ce lot (ni `libre`, ni `posture`) dont le coût change :
  · `cout_pm` en base == ancien coût (ECHELLE, rituel ×1,3) ⇒ doc du dump réémis, `cout_pm` seul
    changé (PUT complet : tout le reste est recopié tel quel) ;
  · `cout_pm` en base == nouveau coût ⇒ déjà importé, rien (idempotent) ;
  · autre valeur ⇒ retouchée en base, laissée telle quelle et SIGNALÉE.

Sortie : jsons/bareme_pm_competences_a_importer.json (rien n'est écrit si le delta est vide).
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_competences_1_10 as gen  # noqa: E402

SORTIE = os.path.join(gen.check.DOSSIER_JSONS, "bareme_pm_competences_a_importer.json")


def ancien_cout(entree, voc):
	"""Coût d'avant le barème : ECHELLE du niveau, rituel ×1,3 (seule exception d'alors)."""
	brut = gen._champs_effets(entree, voc)["cout_pm"]
	return round(brut * 1.3) if entree["archetype"] == "rituel" else brut


def construire(ref=None):
	"""→ (docs à réémettre, lignes du rapport, retouchés)."""
	ref = ref or gen.charger_referentiel()
	delta, rapport, retouches = [], [], []
	for voc in sorted(gen.PROFILS):
		for e in gen.charger_entrees(voc):
			if e["mode"] != "active" or e["archetype"] in ("libre", "posture"):
				continue
			doc = gen.construire_doc(e, voc)
			base = ref["competences"].get(doc["_id"])
			if base is None or "_rev" not in base:   # pas en base (à importer par le générateur)
				continue
			avant, apres, en_base = ancien_cout(e, voc), doc["cout_pm"], base.get("cout_pm")
			if avant == apres or en_base == apres:
				continue
			if en_base != avant:
				retouches.append(f"{doc['_id']} : {en_base} PM en base (attendu {avant}, barème {apres})")
				continue
			neuf = {k: v for k, v in base.items() if k != "_rev"}
			neuf["cout_pm"] = apres
			delta.append(neuf)
			rapport.append(f"{voc:14} niv {e['niveau']:2} {e['archetype']:12} {avant:3} → {apres:3}  {doc['nom']}")
	return delta, rapport, retouches


def main():
	ref = gen.charger_referentiel()
	# `--dump <fichier>` (lanceur /admin/dev-tools, dump régénéré au lancement) : ses
	# compétences font foi — le doc réémis est le doc RELU (PUT complet).
	if "--dump" in sys.argv:
		chemin = sys.argv[sys.argv.index("--dump") + 1]
		docs = json.load(open(chemin, encoding="utf-8"))["docs"]
		ref["competences"].update({d["_id"]: d for d in docs
								   if isinstance(d, dict) and d.get("type") == "competence"})
		ref["dump"] = os.path.basename(chemin)
	delta, rapport, retouches = construire(ref)
	print(f"Dump : {ref['dump']}")
	print("\n".join(rapport))
	if retouches:
		print(f"\n{len(retouches)} retouchée(s) en base, laissée(s) telle(s) quelle(s) :")
		print("\n".join("  " + r for r in retouches))
	ids = [d["_id"] for d in delta]
	assert len(ids) == len(set(ids)), "`_id` en double dans le delta"
	if not delta:
		print("\nRien à réémettre.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump(delta, f, ensure_ascii=False, indent=1)
		f.write("\n")
	print(f"\n{len(delta)} compétence(s) → {os.path.relpath(SORTIE, gen.RACINE)}")


if __name__ == "__main__":
	main()
