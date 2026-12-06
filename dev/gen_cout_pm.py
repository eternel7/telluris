#!/usr/bin/env python
"""Coût en PM de TOUTES les capacités actives (compétences + sorts) par l'évaluateur commun.

    python dev/gen_cout_pm.py [--dump jsons/telluris-dump-….json]

Évaluateur : utils/cout_pm.py (barème de l'Auteur, 06/12/2026). Relit le dump le plus récent
(ou `--dump`) et réémet, `cout_pm` seul recalculé (PUT complet : le reste est recopié tel quel) :
  · toutes les compétences ACTIVES à PM — hors compétences de monstres (`competence:monstre_*`,
    à recharge) et actives à 0 PM voulu (Corruption…) ;
  · tous les sorts.
Un doc que l'évaluateur ne sait pas prix (`cout_pm.evaluer` → None) est réémis INCHANGÉ.

Sorties : jsons/cout_pm_competences_sorts_a_importer.json + docs/cout_pm_rapport.md (GÉNÉRÉ :
changements, coûts gardés et pourquoi, rapports bornés).
"""

import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from utils import cout_pm  # noqa: E402

DOSSIER_JSONS = os.path.join(RACINE, "jsons")
SORTIE = os.path.join(DOSSIER_JSONS, "cout_pm_competences_sorts_a_importer.json")
SORTIE_RAPPORT = os.path.join(RACINE, "docs", "cout_pm_rapport.md")


def famille_de(doc):
	"""`competence` / `sort` pour un doc du périmètre, None hors périmètre."""
	if doc.get("type") == "sort":
		return "sort"
	if (doc.get("type") == "competence" and doc.get("mode") == "active" and doc.get("cout_pm")
			and not str(doc.get("_id", "")).startswith("competence:monstre_")):
		return "competence"
	return None


def pourquoi_garde(doc):
	if doc.get("invocation"):
		return "invocation"
	if cout_pm.forme_de(doc) is None:
		return "forme non reconnue"
	if cout_pm.non_mesures(doc):
		return "non mesuré : " + ", ".join(cout_pm.non_mesures(doc))
	if doc.get("maintien"):
		return "maintenue (coût = entretien)"
	return "aucun effet mesuré"


def construire(docs):
	"""→ (docs réémis, lignes du rapport). `docs` : ceux du dump."""
	sortie, lignes = [], []
	for doc in sorted(docs, key=lambda d: (str(d.get("type")), d.get("niveau") or 0, str(d.get("_id")))):
		famille = famille_de(doc)
		if famille is None:
			continue
		neuf = {k: v for k, v in doc.items() if k != "_rev"}
		avant = doc.get("cout_pm") or 0
		apres = cout_pm.evaluer(doc, famille)
		if apres is not None:
			neuf["cout_pm"] = apres
		r = cout_pm.rapport(doc)
		lignes.append({"id": doc["_id"], "nom": doc.get("nom", ""), "famille": famille,
					   "niveau": doc.get("niveau") or 0, "forme": cout_pm.forme_de(doc) or "—",
					   "avant": avant, "apres": apres, "rapport": r,
					   "garde": pourquoi_garde(doc) if apres is None else ""})
		sortie.append(neuf)
	return sortie, lignes


def rapport_md(lignes, dump):
	change = [l for l in lignes if l["apres"] is not None and l["apres"] != l["avant"]]
	garde = [l for l in lignes if l["apres"] is None]
	borne = [l for l in lignes if l["rapport"] in (cout_pm.RAPPORT_MIN, cout_pm.RAPPORT_MAX)]
	out = ["# Coût en PM des capacités actives — rapport (GÉNÉRÉ par dev/gen_cout_pm.py)", "",
		   f"Dump : `{dump}`. Barème : `utils/cout_pm.py`.", "",
		   f"- {len(lignes)} capacités : {len(change)} changent, "
		   f"{len(lignes) - len(change) - len(garde)} identiques, {len(garde)} gardent leur coût.",
		   f"- Rapport borné à ×{cout_pm.RAPPORT_MIN} / ×{cout_pm.RAPPORT_MAX} : {len(borne)}.", "",
		   "## Changements", "", "| Famille | Niv. | Capacité | Forme | Avant | Après | Rapport |",
		   "|---|---|---|---|---|---|---|"]
	for l in sorted(change, key=lambda l: (l["famille"], l["niveau"], l["nom"])):
		borne_txt = " ⚠ borné" if l in borne else ""
		out.append(f"| {l['famille']} | {l['niveau']} | {l['nom']} | {l['forme']} | {l['avant']} | "
				   f"{l['apres']} | ×{l['rapport']:.2f}{borne_txt} |")
	# Gros écarts : la borne porte sur le rapport au STANDARD du niveau, pas sur l'ancien coût
	# (posé à la main) — Auteur, 06/12/2026 : le barème fait foi, la liste sert à relire.
	ecarts = [l for l in change if l["avant"] and not 0.5 <= l["apres"] / l["avant"] <= 2]
	out += ["", f"## Gros écarts avec l'ancien coût (hors ×0,5 / ×2) : {len(ecarts)}", "",
			"| Famille | Niv. | Capacité | Forme | Avant | Après | Écart |", "|---|---|---|---|---|---|---|"]
	for l in sorted(ecarts, key=lambda l: l["apres"] / l["avant"]):
		out.append(f"| {l['famille']} | {l['niveau']} | {l['nom']} | {l['forme']} | {l['avant']} | "
				   f"{l['apres']} | ×{l['apres'] / l['avant']:.2f} |")
	out += ["", "## Coûts gardés (non évaluables)", "", "| Famille | Niv. | Capacité | PM | Pourquoi |",
			"|---|---|---|---|---|"]
	for l in sorted(garde, key=lambda l: (l["famille"], l["niveau"], l["nom"])):
		out.append(f"| {l['famille']} | {l['niveau']} | {l['nom']} | {l['avant']} | {l['garde']} |")
	return "\n".join(out) + "\n"


def charger_dump(chemin=None):
	if not chemin:
		dumps = sorted(f for f in os.listdir(DOSSIER_JSONS)
					   if f.startswith("telluris-dump-") and f.endswith(".json"))
		if not dumps:
			raise SystemExit("ERREUR : aucun jsons/telluris-dump-*.json — exporter la base d'abord.")
		chemin = os.path.join(DOSSIER_JSONS, dumps[-1])
	return os.path.basename(chemin), json.load(open(chemin, encoding="utf-8"))["docs"]


def main():
	chemin = sys.argv[sys.argv.index("--dump") + 1] if "--dump" in sys.argv else None
	nom, docs = charger_dump(chemin)
	sortie, lignes = construire([d for d in docs if isinstance(d, dict)])
	ids = [d["_id"] for d in sortie]
	assert len(ids) == len(set(ids)), "`_id` en double"
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=1)
		f.write("\n")
	with open(SORTIE_RAPPORT, "w", encoding="utf-8", newline="\n") as f:
		f.write(rapport_md(lignes, nom))
	change = sum(1 for l in lignes if l["apres"] is not None and l["apres"] != l["avant"])
	garde = sum(1 for l in lignes if l["apres"] is None)
	print(f"Dump : {nom}")
	print(f"{len(sortie)} capacités ({change} changent, {garde} gardent leur coût)")
	print(f"écrit {os.path.relpath(SORTIE, RACINE)} et {os.path.relpath(SORTIE_RAPPORT, RACINE)}")


if __name__ == "__main__":
	main()
