#!/usr/bin/env python
"""Différencier l'assassin et le duelliste (décisions de l'Auteur, 14/12/2026) — UN fichier à importer.

    python dev/gen_differenciation_assassin_duelliste.py

Les changements vivent dans leurs SOURCES (rien n'est écrit en dur ici) :
  · dev/competences_1_10/{assassin,duelliste}.py — entrées `L(..., remplace=…)` :
      - duelliste : Défi d'honneur = provocation + buff du LANCEUR (`buffs_lanceur`) ;
        Humiliation provoque aussi ; Estafilade, Piqûres répétées (ex-Saignées multiples),
        Coup au jarret (ex-Saignée d'artère) = entraves Ag/F (le sang reste à l'assassin) ;
        frappes d'USURE (un dé plus petit, bonus de Cha) ; Coup de l'Exécuteur = lourd malus,
        dégâts moyens ; Œil de l'escrimeur porte la RIPOSTE (passive, combat._riposter) ;
      - assassin : frappes de BURST (+{Int/12}, l'anatomie) ; Silhouette effacée et
        Insaisissable = furtivité au lieu de l'esquive ;
  · dev/gen_competences_armes.py — `EXCEPTIONS` (Œil de l'escrimeur : arme de mêlée en main).

Ce script ENCHAÎNE les générateurs propriétaires de chaque champ, sur le dump le plus récent :
  1. dev/gen_competences_1_10.py — docs remplacés (coût en PM de l'évaluateur commun) ;
  2. dev/gen_competences_armes.py — exigence d'arme (`exigence_de`) ;
  3. dev/gen_equilibrage_competences.py — exigences des hors-norme, recalculées sur le dump
     où ces docs sont substitués (une médiane qui bouge peut toucher un voisin : il suit).
Il n'émet que le DELTA (docs qui diffèrent du dump), refuse tout doc d'une autre vocation
venu de l'étape 1, et régénère docs/competences_vocations_1_10.md.

Sortie : jsons/differenciation_assassin_duelliste_a_importer.json
"""

import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_competences_1_10 as lot_1_10  # noqa: E402
import gen_competences_armes as armes  # noqa: E402
import gen_equilibrage_competences as equilibrage  # noqa: E402
from gen_defis_elargis import RESISTANCES  # noqa: E402

VOCATIONS = ("assassin", "duelliste")
SORTIE = os.path.join(RACINE, "jsons", "differenciation_assassin_duelliste_a_importer.json")


def _sans_rev(doc):
	return {k: v for k, v in doc.items() if k != "_rev"}


def construire():
	"""→ (docs à importer, erreurs). Ne lit que le dump et les sources ; n'écrit rien."""
	ref = lot_1_10.charger_referentiel()
	lot, a_emettre, erreurs, compte = lot_1_10.construire(ref)
	if erreurs:
		return [], erreurs, None
	# Les défis résistibles (« Cri de défi » compris) sont livrés par gen_defis_elargis.
	a_emettre = [d for d in a_emettre if d["_id"] not in RESISTANCES]
	etrangers = sorted(d["_id"] for d in a_emettre if d.get("vocation") not in VOCATIONS)
	if etrangers:
		return [], [f"gen_competences_1_10 réémet hors de la demande : {etrangers}"], None

	# 2. exigence d'arme (propriétaire : gen_competences_armes)
	docs = {}
	for d in a_emettre:
		arme, _motif, _origine = armes.exigence_de(d)
		docs[d["_id"]] = armes.textes_reecrits(armes._avec_arme(d, arme))

	# 3. exigences des hors-norme, sur le dump où ces docs sont substitués
	dump = json.load(open(os.path.join(RACINE, "jsons", ref["dump"]), encoding="utf-8"))["docs"]
	simule = [copy.deepcopy(docs.get(x.get("_id"), x)) for x in dump]
	ecrits, _passives, _hors_norme = equilibrage.equilibrer(simule)
	for d in ecrits:
		docs[d["_id"]] = d

	base = {x["_id"]: x for x in dump if isinstance(x, dict) and x.get("_id")}
	sortie = [_sans_rev(d) for i, d in sorted(docs.items())
			  if _sans_rev(base.get(i, {})) != _sans_rev(d)]
	ids = [d["_id"] for d in sortie]
	if len(ids) != len(set(ids)):
		return [], ["collision d'_id dans la sortie"], None
	return sortie, [], (lot, compte, ref, a_emettre)


def main():
	sortie, erreurs, contexte = construire()
	if erreurs:
		print(f"{len(erreurs)} PROBLÈME(S) — rien n'est écrit :")
		for e in erreurs:
			print(f"  - {e}")
		return 1
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump(sortie, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	lot, compte, ref, a_emettre = contexte
	with open(lot_1_10.SORTIE_DOC, "w", encoding="utf-8", newline="\n") as f:
		f.write(lot_1_10.ecrire_doc(lot, compte, ref, a_emettre))
		f.write("\n")
	print(f"{len(sortie)} doc(s) → {os.path.relpath(SORTIE, RACINE)}")
	for d in sortie:
		print(f"  · {d['vocation']} niv {d['niveau']} {d['nom']} ({d['_id']})")
	return 0


if __name__ == "__main__":
	sys.exit(main())
