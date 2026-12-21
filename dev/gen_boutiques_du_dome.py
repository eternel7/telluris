#!/usr/bin/env python
# dev/gen_boutiques_du_dome.py
# Mu-la-Centrale : UN SEUL fichier à importer (CLAUDE.md §18) pour les boutiques du marché du Dôme et la porte de
# l'atelier d'artefacts (demandes du 21/12/2026). Enchaîne, sur l'état dump + ce qui précède :
#   1. dev/gen_comptoir_d_aroha.py   Aroha → comptoir de négociant ;
#   2. dev/gen_etals_du_dome.py      Ngaio, Mareikura, Pania → étals (tenancier greffé dans leur voix) ;
#   3. la porte de l'atelier d'artefacts sur la place de Mu : (56, 31) était une case isolée par l'eau du canal,
#      injoignable à pied ; elle passe à `gen_mu_temples_marche.PORTES[ARTEFACTS]` (le lien RELU, seule la
#      position du nœud de Mu change).
# Sortie : l'ÉTAT FINAL des docs touchés, comparé au dump (delta seul, régénération idempotente).
#
# Usage : python dev/gen_boutiques_du_dome.py [jsons/telluris-dump-….json]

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


E = _charger("gen_etals_du_dome")
A, M, V = E.A, E.M, E.V

SORTIE = os.path.join(RACINE, "jsons", "boutiques_du_dome_a_importer.json")
LIEN_ARTEFACTS = M.lien_vers_mu(M.ARTEFACTS)


def porte_artefacts(doc):
	doc = V.sans_rev(doc)
	for nd in doc["nodes"]:
		if nd["lieu"] == M.MU:
			nd["pos"] = list(M.PORTES[M.ARTEFACTS])
	return doc


def etat_final(par_id):
	"""Dump + les trois étapes, dans l'ordre : chaque étape lit l'état laissé par la précédente."""
	etat = dict(par_id)
	for gen in (A, E):
		docs = gen.docs_lot(etat)
		fautes = gen.fautes_du_lot(docs, etat)
		if fautes:
			sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
		etat.update({d["_id"]: d for d in docs})
	etat[LIEN_ARTEFACTS] = porte_artefacts(etat[LIEN_ARTEFACTS])
	return etat


def docs_lot(par_id):
	etat = etat_final(par_id)
	return [V.sans_rev(etat[i]) for i in etat if i not in par_id or V.sans_rev(par_id[i]) != V.sans_rev(etat[i])]


def fautes_du_lot(docs, par_id):
	etat = dict(par_id, **{d["_id"]: d for d in docs})
	fautes = V.controler(docs, par_id)
	fautes += M._portes_praticables(etat)
	# La porte que CE lot déplace doit être joignable à pied (les autres injoignables restent un avertissement).
	fautes += [f for f in M.portes_injoignables(etat) if M.ARTEFACTS in f]
	return fautes


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		dump = json.load(f)
	par_id = {d["_id"]: d for d in dump["docs"]}
	for requis in (M.MU, M.MARCHE, LIEN_ARTEFACTS, *M.BOUTIQUES_DU_MARCHE):
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	docs = docs_lot(par_id)
	fautes = fautes_du_lot(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
