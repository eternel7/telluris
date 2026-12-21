#!/usr/bin/env python
# dev/gen_comptoir_d_aroha.py
# Mu-la-Centrale : Aroha Tāwhiri, la courtière du marché du Dôme, tient une VRAIE boutique (demande du 21/12/2026).
# Au marché, les étals sont des PNJ qui vendent par dialogue : le panneau marchand est porté par un LIEU (sa
# catégorie), et le marché est un seul lieu `marche` sans recette. Même modèle que la boucherie des Failles
# (dev/gen_boucherie_de_mu.py) : un sous-lieu, une porte (0, 0) ↔ (0, 0) depuis le marché.
#
#   lieu:comptoir_d_aroha_de_mu   catégorie `negociant` (CATEGORIES_NEGOCE : rachète tout contre commission,
#                                 rayon au-dessus du seuil, flux de Mu), parent lieu:mu ; Aroha y passe avec son
#                                 entrée `pnj` du marché, telle quelle (son dialogue enchères / rumeurs reste)
#   link:comptoir_d_aroha_de_mu_to_marche_du_dome
#   lieu:marche_du_dome           RELU du dump : l'entrée d'Aroha en est retirée (reporté dans
#                                 gen_mu_temples_marche.marche, qui ne la remet plus)
#   pnj:aroha_tawhiri             RELU du dump : choix « livraison » + service `transport` (un négociant peut être
#                                 destinataire d'une course ; seul `pnj:marchand_negociant` savait la recevoir)
#
#   Image provisoire : celle du marché, jusqu'au lot de dev/gen_images_mu.py (`comptoir_d_aroha_de_mu01`).
#   DELTA seul (CLAUDE.md §18) : un doc déjà au dump à l'identique n'est pas ressorti (régénération idempotente).
#   ⚠️ Fichier à importer : celui de dev/gen_boutiques_du_dome.py, qui enchaîne ce lot avec les autres (21/12).
#
# Usage : python dev/gen_comptoir_d_aroha.py [jsons/telluris-dump-….json]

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


M = _charger("gen_mu_temples_marche")
V = M.V

SORTIE = os.path.join(RACINE, "jsons", "comptoir_d_aroha_a_importer.json")

COMPTOIR = M.COMPTOIR_AROHA
AROHA = M.AROHA
_L, LABEL, PORTE, CATEGORIE, TEXTE, DESCRIPTION = M.BOUTIQUES_DU_MARCHE[AROHA]
IMAGE_PROVISOIRE = M.IMAGE_PROVISOIRE_ETAL
aroha_livreuse = M.aroha_livreuse   # source unique : gen_mu_temples_marche (rejouable)


def entree_aroha(marche):
	"""L'entrée `pnj` d'Aroha telle que le marché la porte (ou la portait) : déplacée sans retouche."""
	for e in marche.get("pnj") or []:
		if isinstance(e, dict) and e.get("character") == AROHA:
			return dict(e)
	return M.present(AROHA, M.nom_de(AROHA), DESCRIPTION)


def marche_sans_aroha(marche):
	doc = V.sans_rev(marche)
	doc["pnj"] = [e for e in doc.get("pnj") or [] if not (isinstance(e, dict) and e.get("character") == AROHA)]
	return doc


def docs_lot(par_id):
	"""Docs voulus (état final), avant filtrage du delta. L'entrée d'Aroha est lue au marché, sinon au comptoir
	déjà importé (le dump d'après l'import ne la porte plus au marché)."""
	marche = par_id[M.MARCHE]
	deja = par_id.get(COMPTOIR)
	entree = next((dict(e) for e in (deja or {}).get("pnj") or []
				   if isinstance(e, dict) and e.get("character") == AROHA), None) or entree_aroha(marche)
	comptoir = {"_id": COMPTOIR, "type": "lieu", "label": LABEL, "image": IMAGE_PROVISOIRE, "categorie": CATEGORIE,
				"lieu_parent": M.MU, "texte": TEXTE, "pnj": [entree]}
	if deja:
		# Rayon, réserve, image définitive… posés par le jeu ou l'éditeur : on ne les écrase pas.
		comptoir = {**comptoir, **V.sans_rev(deja), "categorie": "negociant", "lieu_parent": M.MU}
	lien = M.lien(M.MARCHE, (0, 0), "Revenir au marché du Dôme", COMPTOIR, PORTE)
	return [comptoir, lien, marche_sans_aroha(marche), aroha_livreuse(par_id[AROHA])]


def delta(docs, par_id):
	return [d for d in docs if d["_id"] not in par_id or V.sans_rev(par_id[d["_id"]]) != d]


def fautes_du_lot(docs, par_id):
	fautes = V.controler(docs, par_id)
	for d in docs:
		if d["type"] == "lieu" and d["_id"] != M.MARCHE and d["_id"] not in par_id:
			pris = [x["_id"] for x in par_id.values() if x.get("type") == "lieu" and x.get("label") == d["label"]]
			fautes += [f"libellé « {d['label']} » déjà porté par {i}" for i in pris]
	return fautes


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		dump = json.load(f)
	par_id = {d["_id"]: d for d in dump["docs"]}
	for requis in (M.MU, M.MARCHE, AROHA):
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	docs = docs_lot(par_id)
	fautes = fautes_du_lot(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = delta(docs, par_id)
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
