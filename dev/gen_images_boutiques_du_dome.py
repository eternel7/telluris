#!/usr/bin/env python
# dev/gen_images_boutiques_du_dome.py
# Mu-la-Centrale : l'image des quatre boutiques du marché du Dôme devient la scène du PORTRAIT de leur marchande, à
# son étal, au lieu de l'image du marché (demande du 21/12/2026). Le lot des boutiques (dev/gen_boutiques_du_dome.py)
# est DÉJÀ importé : ce lot ne change que le champ `image` des quatre lieux.
#
#   Images : les portraits eux-mêmes, SANS copie (gen_mu_temples_marche.IMAGES_LIEUX) : une image de lieu se cherche
#   aussi dans templates/resources/pnj/ (`utils/lieux.ORIGINES_IMAGE_LIEU`, servie par /pnj).
#   Doc de départ (PUT complet) : celui du DUMP quand il contient déjà la boutique (rayon et réserve conservés) ;
#   sinon l'état laissé par le lot importé (dump + gen_boutiques_du_dome) — ⚠️ un rayon accumulé depuis l'import
#   serait alors effacé : exporter un dump frais et relancer avant d'importer, pour le garder.
#   DELTA seul (CLAUDE.md §18), régénération idempotente.
#
# Usage : python dev/gen_images_boutiques_du_dome.py [jsons/telluris-dump-….json]

import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


B = _charger("gen_boutiques_du_dome")
M, V = B.M, B.V

SORTIE = os.path.join(RACINE, "jsons", "images_boutiques_du_dome_a_importer.json")
BOUTIQUES = tuple(v[0] for v in M.BOUTIQUES_DU_MARCHE.values())


def docs_lot(par_id):
	"""Les quatre lieux, image = portrait de la marchande ; partis du dump s'il les porte, sinon de l'état du lot."""
	etat = par_id if all(b in par_id for b in BOUTIQUES) else B.etat_final(par_id)
	docs = []
	for lid in BOUTIQUES:
		doc = V.sans_rev(etat[lid])
		doc["image"] = M.IMAGES_LIEUX[lid]
		if lid not in par_id or V.sans_rev(par_id[lid]) != doc:
			docs.append(doc)
	return docs


def fautes_du_lot(docs):
	from utils.lieux import ORIGINES_IMAGE_LIEU
	return [f"{d['_id']} : image introuvable ({d['image']})" for d in docs
			if not any(os.path.exists(os.path.join(RACINE, chemin, d["image"])) for _r, chemin in ORIGINES_IMAGE_LIEU)]


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = docs_lot(par_id)
	fautes = fautes_du_lot(docs)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	if not all(b in par_id for b in BOUTIQUES):
		print("⚠️ boutiques absentes du dump : docs partis du lot importé (rayon accumulé depuis non conservé)")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
