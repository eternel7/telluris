"""Rendez-vous de quêtes ACTIVES injoignables à pied (escorte, secours, chasse) : liste et réparation.

Une case tirée avant `utils/atteignable.py` a pu tomber sur l'eau ou un îlot, et le snapshot du
personnage la garde pour toujours. Relit le dump, ramène la case dans la même zone, au plus près.

Usage : python dev/gen_rendez_vous_a_pied.py [dump.json]                 → liste seule
        python dev/gen_rendez_vous_a_pied.py [dump.json] --nom Scarmouche → + jsons/rendez_vous_a_pied_a_importer.json

⚠️ Le doc `character:*` part ENTIER (PUT complet) : tout ce que le personnage a fait depuis le dump
serait perdu. Exporter la base, lancer le script sur CE dump, importer sans rejouer entre-temps.
"""

import argparse
import collections
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dev import dumps  # noqa: E402
from utils import atteignable, chasse, zones  # noqa: E402

SORTIE = os.path.join(dumps.RACINE, "jsons", "rendez_vous_a_pied_a_importer.json")


def _bloc(q: dict) -> dict:
	"""Le bloc de l'objectif qui porte `{lieu, position}`, ou {}."""
	obj = q.get("objectif") or {}
	if obj.get("type") == "chasse":
		return {} if chasse.chasse_accomplie(q) else obj
	if obj.get("type") == "escorte" and not q.get("rencontre_at"):
		return obj.get("rencontre") or {}
	return {}


def corriger(perso: dict, docs: dict, connexions: dict) -> list:
	"""Déplace les rendez-vous injoignables du personnage (MUTÉ). `[(titre, lieu, avant, après)]` ;
	`après` à None quand rien dans la zone ne se rejoint à pied (laissé en place)."""
	faits = []
	for q in perso.get("quetes_actives") or []:
		rdv = _bloc(q)
		pos, lieu = rdv.get("position"), docs.get(rdv.get("lieu"))
		if not pos or not (lieu or {}).get("cells"):
			continue
		lire = lambda lid: connexions.get(lid, [])  # noqa: E731
		# Le 3×3 suffit au jeu (`chasse.dans_zone_chasse`) : une case bouchée au bord du chemin se joue.
		atteint = atteignable.du_lieu(lieu, lire)
		if any((pos["x"] + dx, pos["y"] + dy) in atteint for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
			continue
		placements = lieu.get("zone_influences") or []
		if rdv.get("cible"):   # chasse : la zone de l'espèce, sinon l'élite ne surgirait pas
			lieu = zones.peupler_lieu(lieu, docs.get)
			cles = chasse._zones_de_lespece(lieu, rdv["cible"])
			placements = [p for p in lieu.get("zone_influences") or [] if zones.placement_couvre(p, cles)]
		ici = [p for p in placements if zones.compute_zone_intensity(pos["x"], pos["y"], p) > 0]
		cases = [c for c in (chasse.case_praticable_proche(pos, lieu, placement=p, connexions_fn=lire, hors_zone=False)
							 for p in ici) if c]
		neuf = min(cases, key=lambda c: max(abs(c["x"] - pos["x"]), abs(c["y"] - pos["y"])), default=None)
		faits.append((q.get("titre", "—"), rdv["lieu"], dict(pos), neuf))
		if neuf:
			rdv["position"] = neuf
	return faits


def main() -> int:
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("dump", nargs="?")
	ap.add_argument("--nom", help="nom du personnage à réparer")
	args = ap.parse_args()
	chemin = args.dump or dumps.dernier_dump()
	with open(chemin, encoding="utf-8") as f:
		docs = {d["_id"]: d for d in json.load(f)["docs"]}
	connexions = collections.defaultdict(list)
	for d in docs.values():
		if d.get("type") == "connection":
			for lid in {n.get("lieu") for n in d.get("nodes") or []}:
				connexions[lid].append(d)
	print(f"Dump : {os.path.basename(chemin)}")
	sortie = []
	for d in docs.values():
		if d.get("type") != "character":
			continue
		perso = copy.deepcopy(d)
		faits = corriger(perso, docs, connexions)
		for titre, lieu, avant, apres in faits:
			print(f"{perso.get('prenom')} {perso.get('nom')} · {titre} · {lieu} : {avant} → {apres or 'AUCUNE CASE'}")
		if args.nom and perso.get("nom") == args.nom and any(f[3] for f in faits):
			sortie.append(perso)
	if args.nom:
		if not sortie:
			print("Rien à réparer pour ce nom : aucun fichier écrit.")
			return 1
		with open(SORTIE, "w", encoding="utf-8") as f:
			json.dump(sortie, f, ensure_ascii=False, indent=1)
			f.write("\n")
		print(f"✎ {os.path.relpath(SORTIE, dumps.RACINE)} ({len(sortie)} doc)")
	return 0


if __name__ == "__main__":
	sys.exit(main())
