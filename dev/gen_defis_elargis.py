#!/usr/bin/env python
"""Défis élargis : duelliste, guerrier, paladin, templier, et défi des chefs humanoïdes."""
# dev/gen_defis_elargis.py
#
# Décisions de l'Auteur (24/12/2026, questionnaire) :
#   • sept capacités provocantes de vocation deviennent RÉSISTIBLES (`RESISTANCES`) : jet de
#     Volonté contre la caractéristique de la vocation (duelliste Cha, guerrier et paladin Vol,
#     templier R), malus faible à généreux. Les SORTS qui attirent restent sans résistance ;
#   • les boss et chefs humanoïdes lancent un défi (`DEFI`) : le joueur qui cède garde son
#     choix, à −20 pour toucher un autre que le provocateur (`combat._malus_provoque`).
# Les hauts profils humanoïdes (héros, seigneur) le tirent aussi : `renfort_monstre.POOLS`.
#
# IDEMPOTENT : ne réémet que ce qui diffère du dump ; une compétence absente ou mal formée fait
# REFUSER tout le lot. À importer APRÈS gen_murs_defis (qui réécrit aussi `competence:defi`).
#
# Usage : python dev/gen_defis_elargis.py [--dump chemin] [--sortie chemin]
# Sortie : jsons/defis_elargis_a_importer.json (📥 Importer depuis /admin)

import argparse
import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "defis_elargis_a_importer.json")

import check_competences_doc as check  # noqa: E402
from gen_etats_mentaux import deja_importe, dernier_dump  # noqa: E402
from gen_murs_defis import NOUVEAU_NOM, RENOMMEE  # noqa: E402
from utils.competences import normaliser_competence  # noqa: E402

CARAC_VOCATION = {"duelliste": "Cha", "guerrier": "Vol", "paladin": "Vol", "templier": "R"}
# id → malus à la résistance (mêmes valeurs dans `dev/competences_1_10/*.py`).
RESISTANCES = {
	"competence:defi_d_honneur": 5,        # duelliste 2
	"competence:feinte_double": 20,        # duelliste 6, Humiliation
	"competence:defi": 25,                 # guerrier 6, Cri de défi
	"competence:jugement": 20,             # paladin 4
	"competence:colere_divine": 30,        # paladin 8, Défi sacré
	"competence:explosion_runique": 20,    # templier 5, Rune de défi
	"competence:dissipation": 30,          # templier 8, Défi de l'ordre
}

DEFI = {
	"_id": "competence:monstre_defi_du_chef", "type": "competence", "vocation": "monstre", "niveau": 0,
	"nom": "Défi du chef", "icon": "📢",
	"description": "Il pointe son arme vers un seul adversaire et le nomme lâche s'il se détourne.",
	"mode": "active", "cible": "ennemi", "portee": 5, "jet": "magique", "cout_pm": 0, "recharge": 5,
	"effets": {"provocation": 1, "provocation_resistible": 1, "provocation_carac": "Vol", "duree": 2},
	"animation": "animation:capa_rage",
}


def lance_le_defi(espece: dict) -> bool:
	"""Boss ou chef humanoïde qui se bat de front : attirer les coups n'aurait aucun sens pour
	une IA qui tire de loin, se replie, guette ou choisit les blessés (tags `ia_*`)."""
	tags = set(espece.get("tags") or [])
	return ("humanoide" in tags and bool(tags & {"boss", "chef"})
			and not any(t.startswith("ia_") and not t.startswith("ia_berserker") for t in tags))


def construire(base: dict) -> tuple:
	docs, erreurs = [], []

	def emettre(doc):
		ancien = {k: v for k, v in (base.get(doc["_id"]) or {}).items() if k != "_rev"}
		if ancien != doc:
			docs.append(doc)

	def relu(did):
		doc = copy.deepcopy(base[did])
		doc.pop("_rev", None)
		return doc

	for cid, malus in RESISTANCES.items():
		if cid not in base or not (base[cid].get("effets") or {}).get("provocation"):
			erreurs.append(f"{cid} : absente du dump, ou ne provoque plus")
			continue
		doc = relu(cid)
		doc["effets"].update(provocation_resistible=1, provocation_malus=malus,
							 provocation_carac=CARAC_VOCATION[doc["vocation"]])
		if cid == RENOMMEE:
			doc["nom"] = NOUVEAU_NOM
		erreurs += check.verifier_competence(doc, cid, niveaux=None)
		emettre(doc)
	if DEFI["_id"] in base and not deja_importe(DEFI, base[DEFI["_id"]]):
		erreurs.append(f"{DEFI['_id']} : `_id` déjà pris par un doc différent")
	elif DEFI["_id"] not in base:
		docs.append(DEFI)
	if not normaliser_competence(DEFI) or DEFI["animation"] not in base:
		erreurs.append(f"{DEFI['_id']} : illisible par le moteur, ou animation absente")
	for did in sorted(base):
		if did.startswith("espece:") and lance_le_defi(base[did]):
			doc = relu(did)
			comps = list(doc.get("competences") or [])
			if DEFI["_id"] not in comps:
				doc["competences"] = comps + [DEFI["_id"]]
			emettre(doc)
	return docs, erreurs


def main(argv=None) -> int:
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser(description=__doc__)
	ap.add_argument("--dump", default=None)
	ap.add_argument("--sortie", default=SORTIE)
	args = ap.parse_args(argv)
	base = {d["_id"]: d for d in json.load(open(args.dump or dernier_dump(), encoding="utf-8"))["docs"]
			if isinstance(d, dict) and d.get("_id")}
	docs, erreurs = construire(base)
	if erreurs:
		print(f"REFUS — {len(erreurs)} erreur(s), rien n'est écrit :")
		for e in erreurs:
			print("  · " + e)
		return 1
	with open(args.sortie, "w", encoding="utf-8", newline="\n") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
		f.write("\n")
	especes = [d["nom"] for d in docs if d["type"] == "espece"]
	print(f"{len(docs)} doc(s) écrits dans {os.path.relpath(args.sortie, RACINE)} — "
		  f"{len(docs) - len(especes)} compétence(s), {len(especes)} espèce(s) : {', '.join(especes)}")
	return 0


if __name__ == "__main__":
	sys.exit(main())
