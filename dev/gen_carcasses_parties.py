#!/usr/bin/env python
# dev/gen_carcasses_parties.py
# PRÉ-CALCUL de la découpe des carcasses en portions anatomiques (tête, corps, pattes, queue,
# ailes), dans UN fichier d'import.
#
# ⚠️ FACULTATIF depuis le 12/12 : toute carcasse se découpe en jeu, et `utils/carcasse.
# assurer_decoupe` crée à la volée les portions et morceaux qui manquent. Ce script sert à
# (re)mettre en base les portions de TOUTES les carcasses d'un coup — par exemple après un
# changement de `DEPECAGE_TAGS`, que les portions déjà en base ne suivent pas toutes seules.
# Toute la logique (profils, parties, ids, dépeçage d'une portion) vit dans `utils/carcasse` :
# ce script n'en recopie rien.
#
# CE QU'IL ÉCRIT : les carcasses sources enrichies de **`decoupe`** = [{item, quantite,
# fraction}], et un doc `item:<espece>_<partie>` par portion, portant sa table **`depecage`**.
# Les MORCEAUX d'une portion ne sont plus pré-calculés : ils naissent au premier coup de lame
# (les `item:*_morceau` déjà en base, eux, restent valables et ne sont jamais orphelins).
#
# ⚠️ UNE DÉCOUPE N'EST JAMAIS ANATOMIQUE DEUX FOIS. Tout doc qui porte `portion_de` est EXCLU
# des sources : sans cette garde, une relance produisait `item:aigle_geant_corps_tete`.
#
# ⚠️ LA TABLE LUE EST LE DÉFAUT DE CODE (`models/character_stats.DEPECAGE_TAGS`), pas celle
# du dump : c'est là que l'auteur édite, et `dev/gen_depecage_tags.py` la pousse vers
# `rules:world_variables`.
#
# ⚠️ RELANÇABLE À VOLONTÉ, SUR UN DUMP FRAIS. `admin_import_bulk` fait un PUT COMPLET : relire
# un dump périmé écraserait les retouches faites depuis. Sans `--dump`, le script écrit donc
# lui-même un dump frais (`utils/dump.ecrire_dump_frais`), ce qui exige CouchDB.
#
# ⚠️ LE FICHIER NE PORTE QUE LE DIFF (docs nouveaux ou modifiés, repris du dump pour garder les
# clés ajoutées à la main) ; base à jour ⇒ aucun fichier écrit.
#
# ⚠️ ORPHELINS. Une portion du dump rattachée (`portion_de`) à une source traitée mais que ce
# run ne produit pas est LISTÉE, jamais écrite ni supprimée : à effacer dans /admin/table.
#
# Usage :
#   python dev/gen_carcasses_parties.py                          # dump frais, toutes les carcasses
#   python dev/gen_carcasses_parties.py --dump jsons/telluris-dump-….json
#   python dev/gen_carcasses_parties.py cerf mammouth            # seulement ces espèces (slug)
# Sortie (📥 Importer depuis /admin/dev-tools, ou /admin -> Import en masse) :
#   jsons/carcasses_parties_a_importer.json

import argparse
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from models import character_stats                      # noqa: E402
from utils.commande import TAG_FABRICATION_PREFIXE      # noqa: E402
from utils import dump as dump_util                     # noqa: E402
from utils import carcasse                              # noqa: E402
# Noms repris par les autres générateurs (gen_carcasses_biomes, gen_monstres_legendes…).
from utils.carcasse import (PARTIES, PROFILS, PROFIL_PAR_ESPECE, SUFFIXE_MORCEAU,  # noqa: E402,F401
							de_ou_d, poids_bornes, profil_de, portions_de, tags_de_portion)

SORTIE = "jsons/carcasses_parties_a_importer.json"


def seuil() -> float:
	"""Taille CIBLE d'un morceau (`CARCASSE_DECOUPE_POIDS_MIN`) — plus une condition de découpe ;
	gardée pour les générateurs qui ne pré-calculent que leurs grosses carcasses."""
	return float(character_stats.CARCASSE_DECOUPE_POIDS_MIN)


def controler_profils() -> None:
	"""`carcasse.controler_profils`, en sortie d'erreur pour la ligne de commande."""
	try:
		carcasse.controler_profils()
	except ValueError as err:
		sys.exit(f"ERREUR : {err}")


def est_source(doc: dict) -> bool:
	"""Une carcasse à débiter : `carcasse`, **pas un doc généré** (`portion_de` exclut portions
	ET morceaux : la garde contre la « tête d'un corps »). Aucune condition de poids."""
	return (isinstance(doc, dict) and doc.get("type") == "item"
			and doc.get("sous_categorie") == "carcasse"
			and not doc.get("portion_de"))


def generer(docs: list, filtres=()) -> tuple[list, list, list, list, list]:
	"""Cœur PUR du générateur : `(sortie, resume, ignorees, orphelins, inchanges)`.

	`sortie` = les SEULS docs à mettre en base : nouveaux, ou modifiés par rapport au dump ;
	`resume` = [(carcasse_id, profil, nb_parties, nb_pieces)] — la découpe complète ;
	`orphelins` = portions du dump rattachées à une source traitée que ce run ne produit pas
	(les morceaux, nés en jeu, n'en sont jamais) ;
	`inchanges` = ids générés déjà identiques en base, donc absents de `sortie`."""
	par_id = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	carcasses = [d for d in docs if est_source(d)]
	filtres = set(filtres or ())
	if filtres:
		carcasses = [c for c in carcasses if c["_id"][len("item:"):] in filtres]

	sortie, resume, ignorees = [], [], []
	sources_traitees: set[str] = set()
	for carc in sorted(carcasses, key=lambda c: c["_id"]):
		slug = carc["_id"][len("item:"):]
		espece = par_id.get(carc.get("source_espece") or ("espece:" + slug))
		if not espece:
			ignorees.append(f"{carc['_id']} : espece introuvable")
			continue
		entrees, portions = carcasse.decoupe_anatomique(carc, espece)
		if not portions:
			# Esprit, construct : pas d'anatomie — la découpe en jeu rendra des morceaux.
			ignorees.append(f"{carc['_id']} : ne se depece pas")
			continue
		sources_traitees.add(carc["_id"])
		sortie.extend(portions)
		doc = dict(carc)
		doc["decoupe"] = entrees
		sortie.append(doc)
		resume.append((carc["_id"], profil_de(espece), len(entrees),
					   sum(e["quantite"] for e in entrees)))

	produits = {d["_id"] for d in sortie}
	orphelins = sorted(d["_id"] for d in par_id.values()
					   if d.get("portion_de") in sources_traitees and d["_id"] not in produits
					   and not carcasse.est_morceau(d))

	# Seul ce qui CHANGE la base part à l'import : un doc absent du dump, ou dont un champ
	# généré diffère. Un doc déjà à jour est écarté (`inchanges`).
	a_ecrire, inchanges = [], []
	for genere in sortie:
		existant = par_id.get(genere["_id"])
		doc = a_ecrire_depuis(genere, existant)
		if doc is None:
			inchanges.append(genere["_id"])
		else:
			a_ecrire.append(doc)
	return a_ecrire, resume, ignorees, orphelins, inchanges


def _sans_rev(doc: dict) -> dict:
	return {k: v for k, v in doc.items() if k != "_rev"}


def a_ecrire_depuis(genere: dict, existant: dict | None):
	"""Le doc à importer pour `genere`, ou None s'il n'y a rien à changer en base.

	⚠️ Un doc DÉJÀ en base part du doc du dump, où l'on n'écrase que les champs générés :
	l'import est un PUT COMPLET (CLAUDE.md §11), et reconstruire le doc à neuf ferait disparaître
	toute clé ajoutée depuis à la main dans /admin/table. `_rev` est ignoré dans la comparaison
	(l'import le réattache depuis la base).

	⚠️ Deux champs générés appartiennent AUSSI à `dev/gen_fabrication_matieres.py`, qui les pose
	sur les parties après coup : les tags `fabrication_*` (qui ouvrent une partie aux armes et
	armures) et une `rarete` relevée selon la dangerosité de l'espèce. On les garde, sinon chaque
	relance de ce script défait l'autre en silence."""
	if not existant:
		return genere
	fusion = dict(existant)
	fusion.update(genere)
	if "tags" in genere:
		fab = [t for t in (existant.get("tags") or []) if str(t).startswith(TAG_FABRICATION_PREFIXE)]
		if fab:
			fusion["tags"] = [t for t in genere["tags"] if t not in fab] + sorted(set(fab))
	if "rarete" in genere and (character_stats.MULT_RARETE.get(existant.get("rarete"), 0)
							   > character_stats.MULT_RARETE.get(genere["rarete"], 0)):
		fusion["rarete"] = existant["rarete"]
	return None if _sans_rev(fusion) == _sans_rev(existant) else fusion


def main() -> None:
	parser = argparse.ArgumentParser(description="Pré-calcule la découpe des carcasses en "
									 "portions anatomiques.")
	parser.add_argument("--dump", help="dump à relire (défaut : un dump FRAIS écrit maintenant "
						"depuis CouchDB, dans jsons/)")
	parser.add_argument("especes", nargs="*", help="slugs de carcasse à traiter (défaut : toutes)")
	args = parser.parse_args()

	controler_profils()
	if args.dump:
		source = args.dump
	else:
		try:
			source = dump_util.ecrire_dump_frais(RACINE)
		except Exception as err:
			sys.exit(f"ERREUR : dump frais impossible ({err}). Lancer dans le conteneur, ou "
					 "passer --dump jsons/telluris-dump-….json")
		print(f"dump frais ecrit : {source}")
	chemin_source = source if os.path.isabs(source) else os.path.join(RACINE, source)
	docs = dump_util.charger_docs(chemin_source)
	print(f"source : {source} ({len(docs)} docs)")

	sortie, resume, ignorees, orphelins, inchanges = generer(docs, args.especes)
	if args.especes and not resume:
		sys.exit(f"ERREUR : aucune carcasse a debiter pour {sorted(args.especes)}")

	par_id = {d.get("_id"): d for d in docs if isinstance(d, dict)}
	nouveaux = [d["_id"] for d in sortie if d["_id"] not in par_id]
	modifies = [d["_id"] for d in sortie if d["_id"] in par_id]
	print(f"{len(sortie)} doc(s) a mettre en base : {len(nouveaux)} nouveau(x), "
		  f"{len(modifies)} modifie(s) ; {len(inchanges)} deja a jour, ecarte(s)")
	for oid in modifies:
		print(f"   modifie : {oid}")
	if sortie:
		with open(os.path.join(RACINE, SORTIE), "w", encoding="utf-8") as f:
			json.dump(sortie, f, ensure_ascii=False, indent=2)
			f.write("\n")
		print(f"ecrit {SORTIE}")
	else:
		# Aucun fichier : 📥 Importer (`sortie_fraiche`) refuse alors un fichier plus vieux que le
		# run, au lieu de réimporter un ancien lot.
		print(f"rien a mettre en base : {SORTIE} n'est PAS reecrit")

	print("\ndecoupe complete (en base ou a importer) :")
	for (cid, profil, nb_parties, nb_pieces) in resume:
		print(f"   {cid:30} {profil:16} {nb_parties} partie(s), {nb_pieces} piece(s)")
	for ligne in ignorees:
		print(f"   ignoree : {ligne}")
	if orphelins:
		print(f"\n⚠️ {len(orphelins)} doc(s) du dump rattaché(s) à ces carcasses mais plus produit(s) "
			  "— à supprimer à la main dans /admin/table :")
		for oid in orphelins:
			print(f"   {oid}")


if __name__ == "__main__":
	main()
