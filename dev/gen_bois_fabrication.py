"""Bois de fabrication — `docs/plan_bois.md` (Auteur, 20/12/2026).

    python dev/gen_bois_fabrication.py [--dump chemin]

Sortie : jsons/bois_fabrication_a_importer.json   (carte d'import de /admin)

UN SEUL lot, trois parts, le DELTA seul (un doc déjà à jour n'est pas ressorti) :
1. RARETÉ `peu commun` (avec une espace) → `peu_commun` sur tout item qui la porte (81 bois au
   dump du 19/12 : la table de `gen_essences_bois.py`, corrigée depuis) ;
2. BLOC `fabrication` + tags `fabrication_*` sur le RONDIN des essences peu communes et rares
   (`bois_table.ESSENCES`) ;
3. BOIS DES LÉGENDES : pièces uniques créées (`bois_table.LEGENDES`). Un doc déjà en base n'est
   jamais reconstruit : seuls son bloc, ses tags `fabrication_*` et sa rareté sont reposés
   (`gen_fabrication_matieres.a_ecrire_depuis`), le reste (description retouchée…) survit.

Blocs, tags et budgets : la table `dev/bois_table.py`, relue aussi par
`gen_fabrication_matieres.py` (même vérité, contrôlée par ses `erreurs_de_*` avant toute écriture).
Idempotent : relancé sur un dump qui contient déjà le lot, il rend un lot vide."""

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import bois_table  # noqa: E402
import gen_fabrication_matieres as gfm  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "bois_fabrication_a_importer.json")
RARETE_FAUTIVE, RARETE_JUSTE = "peu commun", "peu_commun"


def entrees() -> dict:
	"""Les entrées bois telles que `gen_fabrication_matieres.MATIERES` les porte."""
	return {i: gfm.MATIERES[i] for i in list(bois_table.ESSENCES) + list(bois_table.LEGENDES)}


def doc_legende(item_id: str) -> dict:
	"""Doc complet d'un bois des légendes, bloc compris."""
	nom, icone, rarete, poids, valeur, _tags, _nv, _m, description = bois_table.LEGENDES[item_id]
	entree = gfm.MATIERES[item_id]
	return {"_id": item_id, "type": "item", "nom": nom, "description": description, "icon": icone,
			"rarete": rarete, "categorie": "composant", "sous_categorie": "", "slots": [],
			"tags": ["bois"] + sorted(set(entree["tags"])), "poids": poids, "valeur": valeur,
			"fabrication": gfm.bloc_fabrication(entree)}


def generer(docs: list) -> tuple[list, list]:
	"""`(sortie, absents)` : docs à importer (delta), rondins de la table absents du dump."""
	base = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	modifies: dict = {}

	def courant(item_id):
		return modifies.get(item_id) or gfm._sans_rev(base[item_id])

	for item_id, d in base.items():
		if d.get("type") == "item" and d.get("rarete") == RARETE_FAUTIVE:
			modifies[item_id] = dict(gfm._sans_rev(d), rarete=RARETE_JUSTE)

	absents = []
	for item_id, entree in entrees().items():
		if item_id not in base:
			if item_id in bois_table.LEGENDES:
				modifies[item_id] = doc_legende(item_id)
			else:
				absents.append(item_id)
			continue
		existant = courant(item_id)
		if item_id in bois_table.LEGENDES:
			entree = dict(entree, rarete_item=bois_table.LEGENDES[item_id][2])
		doc = gfm.a_ecrire_depuis(entree, existant)
		if doc is not None:
			modifies[item_id] = doc

	sortie = [d for i, d in sorted(modifies.items()) if i not in base or d != gfm._sans_rev(base[i])]
	return sortie, absents


def controler(sortie: list, docs: list) -> list:
	"""Erreurs bloquantes : collision d'`_id`, rareté du dump ≠ palier de la table, budget."""
	erreurs = gfm.erreurs_de_forme(entrees()) + gfm.erreurs_de_budget(entrees()) + gfm.effets_mal_diriges(entrees())
	ids = [d["_id"] for d in sortie]
	if len(ids) != len(set(ids)):
		erreurs.append("doublon d'_id dans la sortie")
	monde = {d["_id"]: d for d in docs}
	monde.update({d["_id"]: d for d in sortie})
	for item_id in bois_table.ESSENCES:
		doc = monde.get(item_id)
		if doc and doc.get("rarete") != bois_table.rarete_fixee(item_id):
			erreurs.append("%s : rareté `%s` au dump ≠ `%s` de la table" % (
				item_id, doc.get("rarete"), bois_table.rarete_fixee(item_id)))
	for item_id in bois_table.LEGENDES:
		doc = monde.get(item_id) or {}
		if "bois" not in (doc.get("tags") or []):
			erreurs.append("%s : sans tag `bois` (famille)" % item_id)
		if doc.get("source_espece") or any(str(t).startswith("essence_") for t in doc.get("tags") or []):
			erreurs.append("%s : un bois des légendes n'a ni créature ni essence" % item_id)
	return erreurs


def dernier_dump(chemin=None) -> list:
	chemin = chemin or sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(chemin, encoding="utf-8") as f:
		data = json.load(f)
	print("relu %s" % os.path.relpath(chemin, RACINE))
	return data.get("docs", []) if isinstance(data, dict) else data


def main(argv: list) -> None:
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	docs = dernier_dump(argv[argv.index("--dump") + 1] if "--dump" in argv else None)
	sortie, absents = generer(docs)
	erreurs = controler(sortie, docs)
	if absents:
		erreurs.append("rondins absents du dump : " + ", ".join(absents))
	if erreurs:
		print("⚠️ %d erreur(s) — RIEN n'est écrit :" % len(erreurs))
		for e in erreurs:
			print("   " + e)
		sys.exit(1)
	if not sortie:
		print("Base à jour : aucun doc à importer.")
		return
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump({"docs": sortie}, f, ensure_ascii=False, indent=1)
		f.write("\n")
	nouveaux = sum(1 for d in sortie if d["_id"] in bois_table.LEGENDES and "_rev" not in d
				   and d["_id"] not in {x["_id"] for x in docs})
	print("%d doc(s) → %s (dont %d bois des légendes créés)" % (
		len(sortie), os.path.relpath(SORTIE, RACINE), nouveaux))


if __name__ == "__main__":
	main(sys.argv[1:])
