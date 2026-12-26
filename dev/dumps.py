# dev/dumps.py — le dernier dump de la base (`jsons/telluris-dump-*.json`), pour tous les générateurs de dev/.
# Une seule règle : l'horodatage du nom fait l'ordre, et sans dump on s'arrête en le disant.

import glob
import json
import os

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def dernier_dump() -> str:
	"""Chemin du dump le plus récent."""
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("ERREUR : aucun jsons/telluris-dump-*.json — exporter la base depuis /admin/exports.")
	return dumps[-1]


def dump_demande(argv) -> str:
	"""Le dump passé en ligne de commande (`argv[1]`), sinon le plus récent."""
	return argv[1] if len(argv) > 1 else dernier_dump()


def docs_du_dernier_dump() -> tuple:
	"""`({_id: doc}, nom du fichier)` du dump le plus récent."""
	chemin = dernier_dump()
	with open(chemin, encoding="utf-8") as f:
		return {d["_id"]: d for d in json.load(f)["docs"]}, os.path.basename(chemin)
