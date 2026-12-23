#!/usr/bin/env python
# dev/gen_poids_pa_torse.py
"""Poids et points d'armure (PA) des pièces de TORSE — réévaluation décidée le 23/12/2026.

	python dev/gen_poids_pa_torse.py [--dump jsons/telluris-dump-….json] [--sortie …]

Sortie : jsons/poids_pa_torse_a_importer.json (carte d'import de /admin), DIFF seul.

Règles suivies :
  - PA cohérents avec le poids moyen dans une même famille, et aucune pièce battue par une
    autre sans contrepartie (agilité, Force requise, vitesse) ;
  - seuils du malus de vitesse (14 et 20 kg de poids minimal, 10/10) : aucun franchi vers
    le haut ; la Cuirasse du Dragon Empereur (14 → 12 kg) n'avait pas le malus que 14 kg appelait ;
  - VARIANTES sur mesure : seules les HAUSSES de PA de leur base sont reportées ; leur poids
    et les baisses restent tels quels (rien n'est retiré à une pièce commandée).

Tables FIGÉES `(avant, après)` : relancé sur une base à jour, le script n'écrit rien ; une
valeur qui n'est ni l'avant ni l'après (retouche à la main) est laissée et signalée. Chaque
doc est repris ENTIER du dump (l'import est un PUT complet), `_rev` retiré. Un `_id` de base
absent refuse tout le lot ; une variante absente est seulement signalée.
"""

import argparse
import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from dev.gen_corrections_armes_armures import _diff, dernier_dump  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "poids_pa_torse_a_importer.json")

# slug → {champ: (avant, après)}
PIECES = {
	"tunique_de_barbes_du_geant": {"bonus_pa": (15, 22)},
	"Armure_de_plates_en_bronze": {"poids": ([14, 20], [14, 18]), "bonus_pa": (19, 21)},
	"Armure_plates_surcoat": {"poids": ([10.5, 13], [13, 18.5])},
	"Armure_de_plates": {"poids": ([12, 16], [13, 18])},
	"Clibanion": {"poids": ([12, 17], [11, 16])},
	"Cuirasse_d_ecailles_du_dragon_empereur": {"poids": (14.0, 12.0), "bonus_pa": (21, 23)},
	"Cotte_mailles_benie": {"bonus_pa": (16, 17)},
	"Armure_d_ecailles": {"poids": ([10, 14], [9, 12]), "bonus_pa": (13, 15)},
	"Armure_annelee": {"poids": ([6, 9], [5, 8]), "bonus_pa": (9, 10)},
	"Jaque_de_twrch_trwyth": {"poids": (7.0, 5.5), "bonus_pa": (10, 12)},
	"Cuirasse_cuir_brut": {"poids": ([3, 5], [4, 6]), "bonus_pa": (6, 7)},
	"Cuirasse_cuir_noir": {"bonus_pa": (5, 6)},
	"Pelisse_d_ulfhedinn": {"bonus_pa": (2, 3)},
	"armure_de_cuir": {"poids": ([2.5, 5], [3, 5])},
	"Manteau_de_cour_double": {"bonus_pa": (5, 4)},
	"Armure_cuir_souple_N": {"bonus_pa": (5, 4)},
	"Pourpoint_cuir_renf": {"bonus_pa": (3, 5)},
	"Veste_cuir_souple": {"poids": ([1, 2], [1.5, 2.5])},
	"Tablier_de_tanneur": {"poids": (1.2, 2.0)},
	"Robe_noire_capuche": {"poids": (1, [1, 2])},
	"Pourpoint_colore": {"poids": (0.8, 1.2)},
}

# Variantes sur mesure : slug → PA (avant, après), hausse de leur base reportée.
VARIANTES = {
	"Armure_d_ecailles_955d37e2": (16, 18),
	"Cuirasse_cuir_brut_1e611788": (6, 7),
	"Cuirasse_cuir_brut_f8ce09c6": (6, 7),
	"Cuirasse_cuir_noir_06bba094": (11, 12),
	"Cuirasse_cuir_noir_0bf665b1": (5, 6),
	"Cuirasse_cuir_noir_20388c88": (7, 8),
	"Cuirasse_cuir_noir_5dee6e0e": (5, 6),
	"Cuirasse_cuir_noir_6ca40c05": (8, 9),
	"Cuirasse_cuir_noir_84ca364e": (7, 8),
	"Cuirasse_cuir_noir_86667c81": (5, 6),
	"Cuirasse_cuir_noir_98bd7132": (11, 12),
	"Cuirasse_cuir_noir_cee2b94c": (8, 9),
	"Cuirasse_cuir_noir_f1000436": (8, 9),
	"Pourpoint_cuir_renf_08224f49": (3, 5),
	"Pourpoint_cuir_renf_372ea990": (6, 8),
	"Pourpoint_cuir_renf_432d3d54": (6, 8),
	"Pourpoint_cuir_renf_ae8204cf": (3, 5),
	"Pourpoint_cuir_renf_df879ada": (3, 5),
}


def generer(docs: list, pieces=PIECES, variantes=VARIANTES):
	"""→ (sortie, erreurs, avertissements) ; `erreurs` non vide ⇒ rien ne doit être écrit."""
	index = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	sortie, erreurs, avert = [], [], []
	table = {**pieces, **{s: {"bonus_pa": v} for s, v in variantes.items()}}
	for slug, champs in table.items():
		i = "item:" + slug
		src = index.get(i)
		if src is None:
			(avert if slug in variantes else erreurs).append(f"{i} : absent du dump")
			continue
		if "torse" not in (src.get("slots") or []):
			erreurs.append(f"{i} : pas une pièce de torse")
			continue
		doc = {k: copy.deepcopy(v) for k, v in src.items() if k != "_rev"}
		change = False
		for champ, (avant, apres) in champs.items():
			if doc.get(champ) == avant:
				doc[champ] = copy.deepcopy(apres)
				change = True
			elif doc.get(champ) != apres:
				avert.append(f"{i} : {champ} {doc.get(champ)!r} (attendu {avant} ou {apres}) — retouché depuis, laissé")
		if change:
			sortie.append(doc)
	# Une variante façonnée depuis la décision, sur une base dont les PA montent, serait oubliée.
	hausses = {"item:" + s for s, c in pieces.items() if "bonus_pa" in c and c["bonus_pa"][1] > c["bonus_pa"][0]}
	for i, d in index.items():
		base = (d.get("fabrication") or {}).get("base_item") if isinstance(d.get("fabrication"), dict) else None
		if base in hausses and i[5:] not in variantes:
			avert.append(f"{i} : variante de {base} hors table, laissée telle quelle")
	return sortie, erreurs, avert


def main(argv: list) -> int:
	ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
	ap.add_argument("--dump")
	ap.add_argument("--sortie", default=SORTIE)
	a = ap.parse_args(argv[1:])
	chemin = a.dump or dernier_dump()
	with open(chemin, encoding="utf-8") as f:
		data = json.load(f)
	docs = data["docs"] if isinstance(data, dict) else data
	print(f"Dump : {chemin}")
	sortie, erreurs, avert = generer(docs)
	for t in avert:
		print("⚠ " + t)
	if erreurs:
		print("\nLOT REFUSÉ — rien n'est écrit :")
		for t in erreurs:
			print("   ✗ " + t)
		return 1
	index = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	for d in sortie:
		print(f"  {d['_id']:<48}{_diff(index[d['_id']], d)}")
	if not sortie:
		print("Base à jour : aucun fichier écrit.")
		return 0
	with open(a.sortie, "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
	print(f"\n{len(sortie)} docs → {a.sortie}")
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv))
