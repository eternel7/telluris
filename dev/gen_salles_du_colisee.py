#!/usr/bin/env python
# dev/gen_salles_du_colisee.py
# Les sept salles du Colisée (images de docs/prompts_colisee.md, n° 4 à 6 et 8 à 11), chacune reliée à `lieu:colisee` :
# geôles, machines (deux images, tirées à l'entrée), nettoyeurs, salle d'armes, infirmerie, deux portes, loge.
# Lieux à visiter, sans PNJ ni service. Le doc du Colisée n'est PAS réécrit : seules des connexions s'y ajoutent.
# Un `_id` déjà en base fait foi : les retouches de l'Auteur sont gardées.
# Usage : python dev/gen_salles_du_colisee.py [jsons/telluris-dump-….json]

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

SORTIE = os.path.join(RACINE, "jsons", "salles_du_colisee_a_importer.json")
TOWNS = os.path.join(RACINE, "templates", "resources", "towns")
ROME = "lieu:rome"
COLISEE = "lieu:colisee"

# clé → (nom du lieu, bouton lu AU Colisée, bouton lu DANS la salle, images, texte)
SALLES = {
	"geoles": ("Les geôles du Colisée", "Descendre aux geôles des bêtes", "Remonter dans les gradins", ["colisee_geoles01.webp"],
		"Un couloir de brique, bas et courbe. On y marche au milieu, exactement au milieu : la paille piétinée s'arrête à un bras "
		"des barreaux. Dans la dernière cage, deux yeux s'ouvrent, bien plus haut qu'on ne les cherchait."),
	"machines": ("Les machines du Colisée", "Descendre aux machines", "Remonter dans les gradins",
		["colisee_machines01.webp", "colisee_machines02.webp"],
		"Le bois craque, les câbles montent, une cage bâchée quitte le sol sans un cahot. Aux treuils, personne ne parle : tous ont "
		"la tête levée. Contre le mur, un rocher de toile attend son tour. Du sable tombe du plafond, un filet à la fois."),
	"salle_des_nettoyeurs": ("La salle des nettoyeurs", "Descendre chez les nettoyeurs", "Remonter dans les gradins",
		["colisee_salle_des_nettoyeurs01.webp"],
		"La porte de l'arène reste entrebâillée. On n'y voit que du blanc, mais tout le monde l'écoute. Les piques sont rangées par "
		"longueur, la chaîne lovée le crochet dehors. Le tablier pendu au dernier clou n'a pas servi depuis longtemps."),
	"salle_d_armes": ("La salle d'armes du Colisée", "Aller à la salle d'armes", "Retourner aux gradins",
		["colisee_salle_d_armes01.webp"],
		"Les armes sont en bois, les coups ne le sont pas tout à fait. Les poteaux du milieu sont entaillés à hauteur de poitrine, "
		"toujours au même endroit. Une baguette bat la mesure sur un banc ; quand elle s'arrête, tous s'arrêtent."),
	"infirmerie": ("L'infirmerie du Colisée", "Aller à l'infirmerie", "Retourner aux gradins", ["colisee_infirmerie01.webp"],
		"Ça sent le vinaigre et la chaux. Par le soupirail, on entend la foule, et la poussière tombe à chaque clameur. Les aiguilles "
		"sont rangées par taille. Au bout de la rangée, un lit est fait au carré, un casque posé sur l'oreiller."),
	"deux_portes": ("Les deux portes du Colisée", "Aller aux deux portes", "Retourner aux gradins", ["colisee_deux_portes01.webp"],
		"Une porte de bronze, grande ouverte, lustrée par les mains à hauteur d'épaule. En face, une porte basse, fermée, une lampe "
		"allumée à côté. Devant la première, le sable est plein de pas. Devant la seconde, quelqu'un l'a ratissé."),
	"loge": ("Une loge du Colisée", "Monter à une loge", "Redescendre dans les gradins", ["colisee_loge01.webp"],
		"Du marbre, de la pourpre, une volaille à peine entamée. On parle bas, on se serre la main sous un éventail, et l'on tourne le "
		"dos à l'arène. Près de la balustrade, une vieille servante est la seule à regarder."),
}


def lieu(cle: str) -> dict:
	label, _, _, images, texte = SALLES[cle]
	return {"_id": f"lieu:colisee_{cle}", "type": "lieu", "label": label, "categorie": "arene", "lieu_parent": ROME,
			"image": images[0], **({"images": images} if len(images) > 1 else {}), "texte": texte}


def lien(cle: str) -> dict:
	_, aller, retour, _, _ = SALLES[cle]
	sid = f"lieu:colisee_{cle}"
	return {"_id": f"link:colisee_{cle}_to_colisee", "type": "connection",
			# ⚠️ Le label d'un nœud est le bouton lu à l'AUTRE bout (CLAUDE.md, 11 bis).
			"nodes": [{"lieu": COLISEE, "pos": [0, 0], "label": retour}, {"lieu": sid, "pos": [0, 0], "label": aller}],
			"metadata": {"type": "chemin", "status": "ouvert"}}


NEUFS = [f(c) for c in SALLES for f in (lieu, lien)]


def sans_rev(doc: dict) -> dict:
	return {k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"}


def generer(par_id: dict) -> list:
	fautes = [f"{i} absent du dump" for i in (ROME, COLISEE) if i not in par_id]
	fautes += [f"{d['_id']} : collision d'_id" for d in NEUFS if par_id.get(d["_id"], d).get("type") != d["type"]]
	fautes += [f"image absente : {i}" for s in SALLES.values() for i in s[3] if not os.path.isfile(os.path.join(TOWNS, i))]
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	return [sans_rev(par_id.get(d["_id"]) or d) for d in NEUFS]


def delta(docs: list, par_id: dict) -> list:
	return [d for d in docs if sans_rev(par_id.get(d["_id"]) or {}) != d]


def main(argv):
	dumps = argv or sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1:]
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	with open(dumps[0], encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = delta(generer(par_id), par_id)
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv[1:])
