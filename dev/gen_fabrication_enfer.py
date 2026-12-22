"""Débouchés de fabrication des dépouilles de l'Enfer — Auteur, 22/12/2026.

    python dev/gen_fabrication_enfer.py [--dump chemin]

Sortie : jsons/fabrication_enfer_a_importer.json   (carte d'import de /admin)

UN SEUL lot, le DELTA seul, trois parts :
1. DÉPOUILLE des six variantes infernales qui n'en avaient pas (`enfer_table.VARIANTES`), sur le
   modèle de leur espèce d'origine ; une vraie dépouille déjà en base n'est jamais reconstruite ;
2. DÉCOUPE pré-calculée par le MOTEUR (`carcasse.assurer_decoupe`, en mémoire) : portions et morceaux
   qui ne naissaient qu'au premier coup de lame — nés en jeu, ils n'auraient aucun bloc ;
3. BLOC `fabrication`, tags `fabrication_*` et rareté de chaque pièce (`dev/enfer_table.py`, relue
   aussi par `gen_fabrication_matieres`).

Aucune recette touchée. Refus de TOUT le lot si une pièce découpée n'a pas de ligne, ou l'inverse.
Idempotent : relancé sur un dump qui contient le lot, il rend un lot vide."""

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import enfer_table  # noqa: E402
import gen_fabrication_matieres as gfm  # noqa: E402
from utils import carcasse  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "fabrication_enfer_a_importer.json")
SOUS_CATEGORIES_DEPOUILLE = ("carcasse", "ossements")


def entrees(table=enfer_table) -> dict:
	"""Les entrées d'une table de dépouilles telles que `gen_fabrication_matieres.MATIERES` les porte."""
	return {i: gfm.MATIERES[i] for i in table.entrees_fabrication(gfm._partie, gfm._matiere)}


def doc_depouille(slug: str, base: dict) -> dict:
	"""Dépouille d'une variante : forme et poids de celle de l'espèce d'origine."""
	modele = base["item:" + enfer_table.VARIANTES[slug]]
	nom_esp = base["espece:" + slug]["nom"]
	os_ = modele["sous_categorie"] == "ossements"
	complement = carcasse.de_ou_d(nom_esp) + nom_esp
	return {"_id": "item:" + slug, "type": "item",
			"nom": ("Ossements " if os_ else "Carcasse ") + complement,
			"sous_categorie": modele["sous_categorie"], "icon": modele["icon"],
			"rarete": enfer_table.RARETE_VARIANTE, "categorie": "composant", "slots": [],
			"poids": copy.deepcopy(modele["poids"]),
			"description": "Dépouille %s récupérée à l'issue du combat." % complement,
			"source_espece": "espece:" + slug, "loot_defaut": True}


def depouilles_des_variantes(base: dict) -> list:
	"""Dépouilles à créer : les variantes dont la base n'a que des « Restes », ou rien."""
	return [doc_depouille(slug, base) for slug in enfer_table.VARIANTES
			if (base.get("item:" + slug) or {}).get("sous_categorie") not in SOUS_CATEGORIES_DEPOUILLE]


def generer(docs: list, table=enfer_table, depouilles_fn=depouilles_des_variantes, a_venir=()) -> list:
	"""Docs à importer (delta). Lève ValueError sur toute incohérence, sans rien rendre.

	Cœur partagé avec `gen_fabrication_paradis` : `table` (`ESPECES` + `entrees_fabrication`),
	`depouilles_fn(base)` = dépouilles à créer, `a_venir` = espèces qu'un autre lot apporte."""
	base = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	manquantes = sorted(s for s in table.ESPECES if "espece:" + s not in base and s not in a_venir)
	if manquantes:
		raise ValueError("espèces absentes du dump : %s" % ", ".join(manquantes))
	monde = dict(base)

	def ecrire(doc):
		monde[doc["_id"]] = doc
		return doc

	for doc in depouilles_fn(base):
		ecrire(doc)

	# Découpe en base périmée (profil anatomique corrigé depuis : l'Ange déchu eut pattes et queue) :
	# une pièce sans ligne ⇒ toute la découpe de cette dépouille est refaite à neuf.
	lignes = entrees(table)
	for slug in table.ESPECES:
		racine = monde.get("item:" + slug) or {}
		if any(e["item"] not in lignes for e in carcasse.entrees_decoupe(racine)):
			for i in [i for i, d in monde.items() if d.get("portion_de") and d.get("source_espece") == "espece:" + slug]:
				del monde[i]
			ecrire({k: v for k, v in racine.items() if k != "decoupe"})

	# Découpe complète, par le moteur : dépouille → portions → morceaux.
	pieces, pile = set(), ["item:" + s for s in table.ESPECES]
	while pile:
		item_id = pile.pop()
		if item_id in pieces:
			continue
		if item_id not in monde:
			raise ValueError("dépouille ou pièce absente : %s" % item_id)
		pieces.add(item_id)
		doc = carcasse.assurer_decoupe(monde[item_id], monde.get, ecrire)
		pile += [e["item"] for e in carcasse.entrees_decoupe(doc)]

	if pieces != set(lignes):
		raise ValueError("table et découpe divergent — sans ligne : %s ; sans pièce : %s"
						 % (sorted(pieces - set(lignes)), sorted(set(lignes) - pieces)))
	for item_id, entree in lignes.items():
		doc = gfm.a_ecrire_depuis(entree, monde[item_id])
		if doc is not None:
			monde[item_id] = doc

	return [gfm._sans_rev(monde[i]) for i in sorted(pieces)
			if i not in base or gfm._sans_rev(monde[i]) != gfm._sans_rev(base[i])]


def lancer(sortie_json: str, table, generer_fn) -> None:
	"""Ligne de commande : contrôles de la table, dump (`--dump`, sinon le plus récent), écriture."""
	args = sys.argv[1:]
	dump = args[args.index("--dump") + 1] if "--dump" in args else sorted(
		glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	lignes = entrees(table)
	erreurs = gfm.erreurs_de_forme(lignes) + gfm.erreurs_de_budget(lignes) + gfm.effets_mal_diriges(lignes)
	if erreurs:
		sys.exit("ERREUR — rien n'est écrit :\n   " + "\n   ".join(erreurs))
	with open(dump, encoding="utf-8") as f:
		docs = json.load(f)["docs"]
	try:
		sortie = generer_fn(docs)
	except ValueError as err:
		sys.exit("ERREUR — rien n'est écrit : %s" % err)
	en_base = {d["_id"] for d in docs}
	neufs = [d["_id"] for d in sortie if d["_id"] not in en_base]
	print("source : %s\n%d doc(s) : %d neuf(s), %d complété(s)"
		  % (os.path.basename(dump), len(sortie), len(neufs), len(sortie) - len(neufs)))
	if not sortie:
		print("rien à importer : fichier non réécrit")
		return
	with open(sortie_json, "w", encoding="utf-8", newline="\n") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print("écrit " + os.path.relpath(sortie_json, RACINE))


if __name__ == "__main__":
	lancer(SORTIE, enfer_table, generer)
