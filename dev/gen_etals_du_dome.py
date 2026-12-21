#!/usr/bin/env python
# dev/gen_etals_du_dome.py
# Mu-la-Centrale : trois marchands du marché du Dôme tiennent une VRAIE boutique (demande du 21/12/2026), sur le
# modèle du comptoir d'Aroha (dev/gen_comptoir_d_aroha.py) et de la boucherie des Failles : un sous-lieu de
# catégorie à recettes, une porte (0, 0) ↔ (0, 0) depuis le marché, le PNJ passe du marché à son étal.
#
#   Ngaio            → lieu:etal_de_ngaio_de_mu        `jardinier`
#   Mareikura Tūhoe  → lieu:flacons_de_mareikura_de_mu `apothicairerie` (l'hydromel, produit de la `cave`, quitte son étal)
#   Pania Whetū      → lieu:ecrin_de_pania_de_mu       `bijouterie`
#
#   PNJ RELUS : leur accueil et leurs sujets restent ; leurs ventes par dialogue partent (le rayon les remplace) ;
#   on leur GREFFE les choix, nœuds et services du tenancier générique `pnj:marchand_<catégorie>` relus du dump
#   (courses à confier et à recevoir, escortes, directions), sans quoi la boutique, tirée comme donneur ou
#   destinataire d'une course, ne saurait ni l'offrir ni la recevoir.
#   Marché RELU : leurs entrées en sortent, ainsi que celle d'Aroha (lot précédent : l'importer seul après celui-ci
#   la remettrait sinon). Retrait reporté dans gen_mu_temples_marche.marche.
#   Images provisoires : celle du marché, jusqu'au lot de dev/gen_images_mu.py.
#   DELTA seul (CLAUDE.md §18), régénération idempotente.
#
# Usage : python dev/gen_etals_du_dome.py [jsons/telluris-dump-….json]

import copy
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


A = _charger("gen_comptoir_d_aroha")
M, V = A.M, A.V

SORTIE = os.path.join(RACINE, "jsons", "etals_du_dome_a_importer.json")
IMAGE_PROVISOIRE = A.IMAGE_PROVISOIRE

# pnj → (lieu, label, libellé de la porte, catégorie, texte)
ETALS = {
	M.NGAIO: ("lieu:etal_de_ngaio_de_mu", "L'étal de Ngaio", "Entrer à l'étal de Ngaio", "jardinier",
			  "Un étal bas contre un pilier du marché, des bacs d'eau où trempent des algues, des fougères d'eau en "
			  "bottes et des légumes encore mouillés de l'aube. Des cadres de corail mort servent de claies ; une odeur "
			  "de vase propre et de feuille coupée."),
	M.MAREIKURA: ("lieu:flacons_de_mareikura_de_mu", "Les flacons de Mareikura", "Entrer chez Mareikura",
				  "apothicairerie",
				  "Une alcôve tendue de toile sombre, des rangées de flacons bouchés de cire, des bouquets d'herbes d'eau "
				  "qui sèchent à l'envers. Un tabouret, un mortier de pierre, et le silence d'une vieille femme qui "
				  "écoute avant de servir."),
	M.PANIA: ("lieu:ecrin_de_pania_de_mu", "L'écrin de Pania", "Entrer à l'écrin de Pania", "bijouterie",
			  "Un comptoir de nacre sous une lampe basse, des talismans de deuil et de mariage pendus à des fils de "
			  "soie, des coraux sertis sous verre. Un établi minuscule, des pinces fines, une loupe qui ne quitte "
			  "jamais l'œil de la bijoutière."),
}
QUITTENT_LE_MARCHE = (*ETALS, A.AROHA)
NOEUDS_VENTE = ("vendu", "sans_fonds", "trop_charge")


def _entree(par_id, pid, lieu_id):
	"""Entrée `pnj` du marchand : lue au marché, sinon à son étal déjà importé — déplacée sans retouche."""
	for doc in (par_id.get(lieu_id) or {}, par_id[M.MARCHE]):
		for e in doc.get("pnj") or []:
			if isinstance(e, dict) and e.get("character") == pid:
				return dict(e)
	raise SystemExit(f"ERREUR : aucune entrée `pnj` pour {pid}")


def etal(par_id, pid):
	lieu_id, label, _porte, categorie, texte = ETALS[pid]
	doc = {"_id": lieu_id, "type": "lieu", "label": label, "image": IMAGE_PROVISOIRE, "categorie": categorie,
		   "lieu_parent": M.MU, "texte": texte, "pnj": [_entree(par_id, pid, lieu_id)]}
	if lieu_id in par_id:
		# Rayon, réserve, image définitive… posés par le jeu ou l'éditeur : on ne les écrase pas.
		doc = {**doc, **V.sans_rev(par_id[lieu_id]), "categorie": categorie, "lieu_parent": M.MU}
	return doc


def tenancier(pnj_doc, generique):
	"""Le PNJ RELU : ventes par dialogue retirées, choix et nœuds du tenancier générique greffés (idempotent)."""
	doc = V.sans_rev(pnj_doc)
	gen = generique["dialogue"]
	noeuds = doc["dialogue"]["noeuds"]
	accueil = noeuds[doc["dialogue"].get("noeud_depart") or "accueil"]
	greffes = [copy.deepcopy(c) for c in gen["noeuds"][gen["noeud_depart"]]["choix"] if c.get("next") != "fin"]
	ids_greffes = {c["id"] for c in greffes}
	propres = [c for c in accueil.get("choix") or []
			   if c["id"] not in ids_greffes and (c.get("action") or {}).get("service") != "vente"]
	fin = [c for c in propres if c.get("next") == "fin"]
	accueil["choix"] = [c for c in propres if c.get("next") != "fin"] + greffes + fin
	for n in NOEUDS_VENTE:
		noeuds.pop(n, None)
	for nid, n in gen["noeuds"].items():
		if nid != gen["noeud_depart"]:
			noeuds[nid] = copy.deepcopy(n)
	services = {k: v for k, v in (doc.get("services") or {}).items() if k != "vente"}
	services.update(copy.deepcopy(generique.get("services") or {}))
	doc["services"] = services
	return doc


def marche_sans(marche):
	doc = V.sans_rev(marche)
	doc["pnj"] = [e for e in doc.get("pnj") or []
				  if not (isinstance(e, dict) and e.get("character") in QUITTENT_LE_MARCHE)]
	return doc


def docs_lot(par_id):
	docs = []
	for pid, (lieu_id, _label, porte, categorie, _texte) in ETALS.items():
		docs.append(etal(par_id, pid))
		docs.append(M.lien(M.MARCHE, (0, 0), "Revenir au marché du Dôme", lieu_id, porte))
		docs.append(tenancier(par_id[pid], par_id["pnj:marchand_" + categorie]))
	docs.append(marche_sans(par_id[M.MARCHE]))
	return docs


def delta(docs, par_id):
	return [d for d in docs if d["_id"] not in par_id or V.sans_rev(par_id[d["_id"]]) != d]


def fautes_du_lot(docs, par_id):
	fautes = V.controler(docs, par_id)
	labels = {}
	for x in par_id.values():
		if x.get("type") == "lieu":
			labels.setdefault(x.get("label"), []).append(x["_id"])
	for d in docs:
		if d["type"] == "lieu" and d["_id"] != M.MARCHE:
			fautes += [f"libellé « {d['label']} » déjà porté par {i}" for i in labels.get(d["label"], []) if i != d["_id"]]
	return fautes


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		dump = json.load(f)
	par_id = {d["_id"]: d for d in dump["docs"]}
	requis = [M.MU, M.MARCHE, *ETALS, *("pnj:marchand_" + e[3] for e in ETALS.values())]
	manquants = [r for r in requis if r not in par_id]
	if manquants:
		sys.exit(f"ERREUR : absents du dump : {manquants}")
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
