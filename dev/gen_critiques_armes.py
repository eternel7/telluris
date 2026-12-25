#!/usr/bin/env python
"""Critique des armes : fenêtre (`bonus_crit`) et puissance (`bonus_crit_degats`) échangées contre du toucher.

Barème, exceptions et matières : dev/critiques_table.py (objets uniques : dev/objets_uniques_table.py).
UN SEUL lot, le DELTA seul, doc complet repris du dump (PUT complet à l'import) :
  1. armes de base ;
  2. matières de fabrication concernées (bloc de `gen_fabrication_matieres.MATIERES`) ;
  3. variantes sur mesure des deux, recalculées (`fabrication.appliquer_modificateurs`), seuls le toucher
     et le critique bougent ; sur une arme de TIR ou de JET (touche sous CD), leur `bonus_cc` devient `bonus_cd`.
Relance sur base à jour ⇒ aucun fichier. `--avec` : lot pas encore importé, joint à la sortie (un seul
fichier à importer).

Usage : python dev/gen_critiques_armes.py [--dump jsons/telluris-dump-….json] [--avec jsons/….json]
Sortie : jsons/critiques_armes_a_importer.json"""

import argparse
import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils import fabrication  # noqa: E402
import critiques_table as table  # noqa: E402
import gen_fabrication_matieres as gfm  # noqa: E402
import objets_uniques_table  # noqa: E402
from gen_bareme_fabrication import charger  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "critiques_armes_a_importer.json")
CLES_TOUCHEES = ("bonus_cc", "bonus_cd") + table.CLES


def _sans_rev(doc: dict) -> dict:
	return {k: v for k, v in doc.items() if k != "_rev"}


def _base_de(doc: dict):
	bloc = doc.get("fabrication")
	return bloc.get("base_item") if isinstance(bloc, dict) else None


def _reporter(doc: dict, valeurs: dict) -> dict:
	"""`doc` aux seules `CLES_TOUCHEES` de `valeurs` ; une valeur nulle ne s'écrit pas."""
	out = copy.deepcopy(doc)
	for cle in CLES_TOUCHEES:
		if valeurs.get(cle):
			out[cle] = valeurs[cle]
		elif out.get(cle):
			out.pop(cle)
	return out


def _arme(doc: dict) -> dict:
	if doc["_id"] in objets_uniques_table.RETOUCHES:
		neuf = _reporter(doc, objets_uniques_table.retoucher(doc))
		return doc if neuf == doc else neuf
	return table.convertir_arme(doc)


def _toucher_a_distance(doc: dict) -> dict:
	return fabrication.toucher_a_distance(doc, dict(doc)) if doc.get("bonus_cc") else doc


def _matiere(doc: dict) -> dict:
	"""Bloc de la matière aux clés touchées de la table ; le reste du bloc en base ne bouge pas."""
	entree = gfm.MATIERES.get(doc["_id"])
	mods = (doc.get("fabrication") or {}).get("modificateurs")
	if not entree or not mods or not any(entree["modificateurs"].get(c) for c in table.CLES):
		return doc
	out = copy.deepcopy(doc)
	out["fabrication"]["modificateurs"] = _reporter(mods, entree["modificateurs"])
	return doc if out == doc else out


def generer(docs: dict) -> tuple[dict, list]:
	"""Cœur PUR : `({_id: doc à écrire}, avertissements)` depuis `{_id: doc}`."""
	items = {i: _sans_rev(d) for i, d in docs.items() if i.startswith("item:")}
	neufs, avis = dict(items), []
	for item_id, doc in items.items():
		if doc.get("categorie") == "arme" and not _base_de(doc):
			neufs[item_id] = _arme(doc)
		elif item_id in gfm.MATIERES:
			neufs[item_id] = _matiere(doc)
	for item_id, doc in items.items():
		base_id = _base_de(doc)
		if not base_id or doc.get("categorie") != "arme":
			continue
		mats = [(m.get("item"), m.get("quantite", 1)) for m in doc["fabrication"].get("matieres") or []]
		if base_id not in items or any(m not in items for m, _q in mats):
			avis.append(f"{item_id} : base ou matière absente — ignorée")
			continue
		doc = _toucher_a_distance(doc)
		apres = fabrication.appliquer_modificateurs(neufs[base_id], [(neufs[m], q) for m, q in mats])
		if all(neufs[i] is items[i] for i in [base_id] + [m for m, _q in mats]):
			# Façonnée en jeu entre le dump et l'import : sa recette a le critique, pas elle.
			if any(apres.get(c) for c in table.CLES) and not any(doc.get(c) for c in table.CLES):
				doc = _reporter(doc, apres)
			neufs[item_id] = doc
			continue
		# DELTA de la recette : un toucher qui s'en écartait déjà garde son écart.
		avant = fabrication.appliquer_modificateurs(items[base_id], [(items[m], q) for m, q in mats])
		neufs[item_id] = _reporter(doc, {c: (doc.get(c) or 0) + (apres.get(c) or 0) - (avant.get(c) or 0)
										 for c in CLES_TOUCHEES})
	return {i: d for i, d in neufs.items() if d != items[i]}, avis


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("--dump")
	parser.add_argument("--avec", action="append", default=[], help="lot pas encore importé, relu en plus")
	args = parser.parse_args()
	docs, nom = charger(args.dump)
	joints = {}
	for chemin in args.avec:
		with open(chemin, encoding="utf-8") as f:
			joints.update({doc["_id"]: doc for doc in json.load(f)})
	joints = {i: d for i, d in joints.items() if _sans_rev(docs.get(i) or {}) != d}
	docs.update(joints)
	erreurs = gfm.erreurs_de_forme(gfm.MATIERES) + gfm.erreurs_de_budget(gfm.MATIERES)
	inconnus = [s for s in list(table.FAMILLES) + list(table.EXCEPTIONS) if "item:" + s not in docs]
	erreurs += ["%s : arme de la table absente du dump" % s for s in inconnus]
	if erreurs:
		sys.exit("ERREUR, rien n'est écrit :\n  " + "\n  ".join(erreurs))

	lot, avis = generer(docs)
	for item_id, doc in lot.items():
		def lire(d):
			d = d if d.get("categorie") == "arme" else d["fabrication"]["modificateurs"]
			return " ".join(f"{c[6:]}{d[c]:+g}" for c in CLES_TOUCHEES if d.get(c)) or "—"
		print(f"  {item_id:52} {lire(docs[item_id]):18} → {lire(doc)}")
	for a in avis:
		print("  ⚠ " + a)
	if not lot:
		print(f"{nom} : base à jour, aucun fichier écrit.")
		return
	rejeu, _ = generer({**docs, **lot})
	if rejeu:
		sys.exit("ERREUR : rejeu non idempotent : " + ", ".join(rejeu))
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(list({**joints, **lot}.values()), f, ensure_ascii=False, indent=2)
		f.write("\n")
	variantes = sum(1 for d in lot.values() if _base_de(d))
	matieres = sum(1 for d in lot.values() if d.get("categorie") != "arme")
	print(f"{nom} : {len(lot) - variantes - matieres} armes, {matieres} matières, {variantes} variantes, "
		  f"{len(set(joints) - set(lot))} docs joints "
		  f"→ {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main()
