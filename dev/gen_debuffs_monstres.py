#!/usr/bin/env python
# dev/gen_debuffs_monstres.py
# Les trois compétences de monstre NEUVES des debuffs selon le profil (Auteur, 09/12) :
# marque du chasseur (plus de dissimulation), plaie maudite et entaille infectée (anti-soin).
# Toutes trois en jet MAGIQUE (contre la défense magique) : un jet physique échoue contre
# l'esquive qu'elles doivent justement contourner (Auteur, 09/12).
#
# Tirées au spawn par `utils/debuffs_monstre.py` (ids MARQUE / PLAIE / ENTAILLE), avec des sorts
# et compétences déjà en base. N'écrit que les docs ABSENTS du dump le plus récent : un doc déjà
# importé n'est jamais réécrit (PUT complet d'`admin_import_bulk`) — régénération idempotente.
#
# Usage : python dev/gen_debuffs_monstres.py
# Sortie (à charger dans /admin → Import en masse) : jsons/debuffs_monstres_a_importer.json

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
SORTIE = "jsons/debuffs_monstres_a_importer.json"

from utils import debuffs_monstre  # noqa: E402

DOCS = [
	{
		"_id": debuffs_monstre.MARQUE,
		"type": "competence", "vocation": "monstre", "niveau": 0,
		"nom": "Marque du chasseur", "icon": "🎯",
		"description": "Un signe jeté sur la proie — poix, craie ou sang : tant qu'il brille, "
					   "aucune ombre ne veut d'elle.",
		"mode": "active", "cible": "ennemi", "portee": 5, "jet": "magique",
		"cout_pm": 0, "recharge": 4,
		"effets": {"marque": 1, "duree": 3},
		"animation": "animation:capa_lien",
	},
	{
		"_id": debuffs_monstre.PLAIE,
		"type": "competence", "vocation": "monstre", "niveau": 0,
		"nom": "Plaie maudite", "icon": "🩸",
		"description": "Une malédiction qui rouvre les chairs : les soins n'y prennent qu'à moitié.",
		"mode": "active", "cible": "ennemi", "portee": 6, "jet": "magique",
		"cout_pm": 0, "recharge": 4,
		"effets": {"degats": "1D6", "anti_soin": 50, "duree": 3},
		"animation": "animation:capa_drain",
	},
	{
		"_id": debuffs_monstre.ENTAILLE,
		"type": "competence", "vocation": "monstre", "niveau": 0,
		"nom": "Entaille infectée", "icon": "🗡️",
		"description": "Une lame sale qui laisse une plaie lente à refermer.",
		"mode": "active", "cible": "ennemi", "portee": 1, "jet": "magique",
		"cout_pm": 0, "recharge": 3,
		"effets": {"degats": "1D6", "anti_soin": 50, "duree": 2},
		"animation": "animation:capa_griffe",
	},
]


def _dump_le_plus_recent() -> str:
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("ERREUR : aucun jsons/telluris-dump-*.json — exporter la base d'abord.")
	return dumps[-1]


def main() -> None:
	dump = _dump_le_plus_recent()
	with open(dump, encoding="utf-8") as f:
		existants = {d["_id"]: d for d in json.load(f)["docs"]}
	# Chaque capacité des pools doit exister : en base, ou parmi celles qu'on écrit ici.
	neufs = {d["_id"] for d in DOCS}
	manquants = sorted({cid for pool in debuffs_monstre.POOLS.values() for _n, cid in pool}
					   - set(existants) - neufs)
	if manquants:
		raise SystemExit(f"ERREUR : capacités des pools absentes du dump : {manquants}")
	for d in DOCS:
		anim = d.get("animation")
		if anim and anim not in existants:
			raise SystemExit(f"ERREUR : {anim} absente de {os.path.basename(dump)}.")
	sortie = [d for d in DOCS if d["_id"] not in existants]
	with open(os.path.join(RACINE, SORTIE), "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
	print(f"{len(sortie)} doc(s) → {SORTIE} (dump : {os.path.basename(dump)})")


if __name__ == "__main__":
	main()
