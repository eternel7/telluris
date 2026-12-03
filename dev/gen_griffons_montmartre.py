#!/usr/bin/env python
# dev/gen_griffons_montmartre.py
# Les griffons de la Butte : ils volent autour de Montmartre, au nord de Lutecia.
#
# La quête d'épreuve « Les griffons de la Butte » (`quete:epreuve_lance_montmartre`,
# dev/gen_lumiere_paladine.py) réclame trois têtes de griffon chassant « au-dessus des
# faubourgs nord de Lutecia » ; au dump du 02/12, le griffon n'avait en France que la zone très
# dangereuse (Héros / Seigneurs, la plus proche à ~11 cases de là).
#
# On ajoute le griffon au CONTENU PROPRE du placement de `zone:zone_danger_1` posé juste au nord
# des connexions de Lutecia — l'ellipse 4×2 centrée en (45,11) — et à lui seul : les autres
# placements de la zone de danger 1, ailleurs en France, n'en reçoivent pas (clé de
# localisation `zone:zone_danger_1@<i>`, `zones.cle_placement`). Grades : ceux du lieu par défaut
# (le placement n'en pose pas), adaptés à une épreuve de rang F.
#
# On RELIT `lieu:france` dans le dump et on n'y touche que `rencontres` de CE placement — PUT
# complet à l'import (CLAUDE.md §11). Placement retrouvé par sa géométrie. Idempotent.
#
# Usage : python dev/gen_griffons_montmartre.py [jsons/telluris-dump-….json]
#         (sans argument : le dump le plus récent)
# Sortie (UN seul fichier, CLAUDE.md §18) : jsons/griffons_montmartre_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

LIEU_ID = "lieu:france"
SORTIE = "jsons/griffons_montmartre_a_importer.json"

GRIFFON = "espece:griffon"
ZONE = "zone:zone_danger_1"
# Le placement au nord des connexions de Lutecia (portes France en (44,12) et (45,12)).
GEOMETRIE = {"x": 45, "y": 11, "w": 4, "h": 2, "zone": ZONE}


def dernier_dump(argv):
	if len(argv) > 1:
		return argv[1]
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("Aucun dump jsons/telluris-dump-*.json")
	return dumps[-1]


def charger(chemin: str) -> dict:
	with open(chemin, encoding="utf-8") as f:
		data = json.load(f)
	docs = data["docs"] if isinstance(data, dict) and "docs" in data else data
	return {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}


def index_placement(lieu: dict) -> int:
	"""Index du placement visé ; arrête tout s'il n'y en a pas exactement un."""
	trouves = [i for i, p in enumerate(lieu.get("zone_influences") or [])
			   if all(p.get(k) == v for k, v in GEOMETRIE.items())]
	if len(trouves) != 1:
		sys.exit(f"ERREUR : {len(trouves)} placement(s) {GEOMETRIE} dans {LIEU_ID} (1 attendu)")
	return trouves[0]


def appliquer_france(lieu: dict) -> dict:
	"""Copie de `lieu` avec le griffon au contenu propre du placement. Pur, idempotent."""
	lieu = copy.deepcopy(lieu)
	lieu.pop("_rev", None)
	p = lieu["zone_influences"][index_placement(lieu)]
	rencontres = p.setdefault("rencontres", [])
	if GRIFFON not in rencontres:
		rencontres.append(GRIFFON)
	return lieu


def valider(base: dict) -> None:
	manquants = [i for i in (LIEU_ID, GRIFFON, ZONE) if i not in base]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))


def generer(base: dict) -> list:
	valider(base)
	return [appliquer_france(base[LIEU_ID])]


def main(argv):
	chemin = dernier_dump(argv)
	docs = generer(charger(chemin))
	print(f"Source : {os.path.basename(chemin)}")
	with open(os.path.join(RACINE, SORTIE), "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{SORTIE} : {', '.join(d['_id'] for d in docs)}")


if __name__ == "__main__":
	main(sys.argv)
