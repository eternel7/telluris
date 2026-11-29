#!/usr/bin/env python
# dev/gen_cartes_monde.py
# Cartes de pays du reste du monde (55 cartes, docs/prompts_cartes_monde.md), en LOT Gemini (batch, -50 %).
# Les prompts sont RELUS dans le document (source unique) : ### <code> — `maps/<slug>.jpg` suivi d'un bloc ```.
# Deux tirages par carte (Auteur, 29/11/2026) : l'Auteur garde le meilleur.
#
#   python dev/gen_cartes_monde.py compter    → images restantes et coût estimé (gratuit)
#   python dev/gen_cartes_monde.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Sortie : templates/resources/maps/<slug>NN.jpg, au PROCHAIN NOM LIBRE (`nom_libre`) — jamais d'écrasement.
# État : dev/batch/cartes_monde/manifeste.json, sauvé après chaque récupération.

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
SOURCE = os.path.join(RACINE, "docs", "prompts_cartes_monde.md")
DOSSIER = os.path.join(RACINE, "dev", "batch", "cartes_monde")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
CIBLE = os.path.join(RACINE, "templates", "resources", "maps")
TIRAGES = 2

_ENTREE = re.compile(r"^### (\w+) — `maps/([a-z0-9_]+)\.jpg`\s*\n+```\n(.*?)\n```", re.M | re.S)


def prompts():
	"""{clé `<slug>__<n>`: (slug, prompt)} — TIRAGES clés par carte du document."""
	with open(SOURCE, encoding="utf-8") as f:
		texte = f.read()
	sortie = {}
	for _code, slug, prompt in _ENTREE.findall(texte):
		if not prompt.startswith("Réalise l'image de"):
			raise SystemExit(f"{slug} : le prompt ne commence pas par « Réalise l'image de »")
		for n in range(1, TIRAGES + 1):
			sortie[f"{slug}__{n}"] = (slug, prompt.strip())
	return sortie


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": magasins.MODELE_GEMINI, "batch": None, "lots": [], "images": {}, "echecs": []})


def compter():
	tout = prompts()
	rest = [k for k in tout if k not in _manifeste()["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len({s for s, _ in tout.values()})} cartes, {len(rest)}/{len(tout)} image(s) à générer ; "
		  f"en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


def _recuperer(man, tout):
	ecrites, erreurs = 0, []
	pris = []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in tout or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		nom, rejet = magasins._ecrire_image(CIBLE, tout[cle][0], part, pris)
		if rejet:
			erreurs.append(f"{cle} : {rejet}")
			man["echecs"].append({"cle": cle, "motif": rejet, "lot": man["batch"]})
			continue
		pris.append(nom)
		man["images"][cle] = nom
		ecrites += 1
		print("  ✓", nom)
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(tout)} au total")
	for e in erreurs:
		print("  ✗", e)


def avancer():
	tout = prompts()
	man = _manifeste()
	if man.get("batch"):
		statut = magasins.statut_lot(man["batch"])
		meta = statut.get("metadata") or statut
		etat = meta.get("state")
		print(man["batch"], "→", etat, "|", meta.get("batchStats"))
		if etat in magasins.ETATS_ECHOUES:
			print("⚠ Lot en échec : ses requêtes repartiront au prochain `avancer`.")
			man["lots"].append(man["batch"])
			man["batch"] = None
			_manifeste(man)
			return
		if etat not in magasins.ETATS_REUSSIS and not statut.get("done"):
			print("En cours : rejouer `avancer` plus tard.")
			return
		_recuperer(man, tout)
		return
	rest = [k for k in tout if k not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for k in rest:
			f.write(json.dumps({"key": k, "request": magasins.requete_gemini(tout[k][1])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"cartes-monde-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	actions = {"compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_cartes_monde.py compter|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
