#!/usr/bin/env python
# dev/gen_armes_legeres_deux_mains.py
# Trois armes LÉGÈRES à deux mains tirées d'armes réelles (demande du 19/12/2026) : jusqu'ici les
# seules légères à deux mains étaient des armes à chaîne (Chaîne de combat, Kusarigama).
#   · Miao dao — long sabre fin de Chine, tenu à deux mains : la seule LAME légère à deux mains ;
#   · Jō — bâton court du Japon ; la légende de Musō Gonnosuke, battu au sabre par Musashi,
#     qui l'aurait inventé pour lui rendre sa défaite ;
#   · Sanjiegun — bâton de Chine à trois sections reliées par des anneaux, entre fléau et bâton ;
#   · Épée longue à deux mains — la longsword des écoles allemande (Liechtenauer) et italienne
#     (Fiore dei Liberi), NOUVEAU doc : `item:Epee_longue` (une main) reste tel quel ;
#   · Bâton à deux bouts — le quarterstaff anglais (Robin des Bois et Petit Jean), nouveau doc à côté
#     du Bâton de combat générique. Recettes portées à toute l'EUROPE (aucune armurerie en Angleterre).
# Typologie `legere` (précision portée surtout par l'Agilité, `character_stats.TYPOLOGIE_CC`),
# `deux_mains`, une recette d'armurerie PORTÉE à sa région (`lieu_portee`, régions de
# dev/gen_localisation_armes.py : exotique strictement locale, Auteur 06/12/2026).
#
# Delta seul contre le dump le plus récent ; refuse un `_id` pris par un autre doc et tout intrant
# qui ne serait pas une matière déjà consommée par une recette d'armurerie (fausse feuille).
#
#   python dev/gen_armes_legeres_deux_mains.py [dump.json]   → jsons/armes_legeres_deux_mains_a_importer.json

import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from gen_recettes_orphelins import dernier_dump   # noqa: E402
from gen_localisation_armes import CHINE, EUROPE, JAPON   # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "armes_legeres_deux_mains_a_importer.json")
LIEU_CATEGORIE = "armurerie"


def _arme(slug, nom, icon, rarete, poids, tags, portee, restriction, degats, de, cc, description, **extra):
	doc = {"_id": f"item:{slug}", "type": "item", "nom": nom, "icon": icon, "rarete": rarete,
		   "categorie": "arme", "sous_categorie": "", "slots": ["main_droite", "main_gauche"],
		   "poids": poids, "tags": tags, "portee": portee, "restriction": restriction,
		   "bonus_degats": degats, "bonus_degats_dice": de, "bonus_cc": cc, "deux_mains": True,
		   "description": description}
	doc.update(extra)
	return doc


# Repères : Kusarigama (légère, 2 + 1D6, CC +3, Ag 20) et Nagamaki (équilibrée, 4 + 1D8, CC +2).
ARMES = [
	_arme("Miao_dao", "Miao dao", "🗡️", "peu_commun", 1.4, ["cac", "tranchant", "legere"], 1,
		  {"Ag": 18, "F": 12}, 2, 8, 3,
		  "Long sabre à la lame fine et légèrement courbe, dont la poignée prend les deux mains. Son "
		  "nom dit « jeune pousse » : on le manie comme une lance courte, en reculant d'un pas à "
		  "chaque coup."),
	_arme("Jo", "Jō", "🥢", "commun", 0.6, ["cac", "legere"], 1,
		  {"Ag": 16}, 1, 4, 4,
		  "Bâton de chêne blanc, à peine plus haut qu'une épaule, qu'on fait glisser entre les mains. "
		  "On raconte que Musō Gonnosuke, battu au sabre par Musashi, le tailla pour lui rendre sa "
		  "défaite ; ceux qui le racontent ne s'accordent pas sur l'issue.",
		  bonus_initiative=2),
	_arme("Sanjiegun", "Sanjiegun", "🥋", "peu_commun", 1.8, ["cac", "legere"], 2,
		  {"Ag": 20}, 2, 6, 2,
		  "Trois bâtons de bois dur reliés par des anneaux de fer. Replié entre les mains, il pare ; "
		  "lâché d'un bout, il passe par-dessus la garde et frappe à deux pas."),
	# Repère : Épée longue à une main (3 + 1D6, F 17) — plus de dé, moins de Force, plus d'Agilité.
	_arme("Epee_longue_a_deux_mains", "Épée longue à deux mains", "⚔️", "peu_commun", 1.4,
		  ["cac", "tranchant", "legere"], 1, {"Ag": 17, "F": 13}, 3, 8, 3,
		  "Lame droite dont la fusée laisse la place des deux poings. Les élèves de Liechtenauer en "
		  "apprennent les coups par des vers obscurs, que chaque maître d'armes explique autrement ; "
		  "ceux de Fiore les retiennent en images. Tous parlent de la feinte, du fer qui colle au fer, "
		  "du coup qui arrive là où la garde n'est plus."),
	_arme("Baton_a_deux_bouts", "Bâton à deux bouts", "🪵", "commun", 1.8, ["cac", "legere"], 2,
		  {"Ag": 17}, 1, 6, 3,
		  "Long bâton de frêne tenu à deux mains, qui frappe des deux bouts et pare du milieu. Sur un "
		  "tronc jeté en travers d'un ruisseau, Petit Jean en aurait envoyé Robin des Bois à l'eau ; "
		  "c'est depuis ce jour, dit la chanson, qu'ils marchent ensemble."),
]

RECETTES = [
	("Miao_dao", CHINE, [{"sous_categorie": "acier", "quantite": 2}, {"sous_categorie": "manche", "quantite": 1},
						 {"sous_categorie": "cuir", "quantite": 1}]),
	("Jo", JAPON, [{"sous_categorie": "manche", "quantite": 2}]),
	("Sanjiegun", CHINE, [{"sous_categorie": "manche", "quantite": 3}, {"sous_categorie": "fer", "quantite": 1}]),
	("Epee_longue_a_deux_mains", EUROPE, [{"sous_categorie": "fer", "quantite": 3}, {"sous_categorie": "cuir", "quantite": 1},
										  {"sous_categorie": "tendons", "quantite": 1}, {"sous_categorie": "manche", "quantite": 2}]),
	("Baton_a_deux_bouts", EUROPE, [{"sous_categorie": "manche", "quantite": 2}, {"sous_categorie": "fer", "quantite": 1}]),
]


def recettes() -> list:
	return [{"_id": f"recette:{LIEU_CATEGORIE}_{slug.lower()}", "type": "recette", "lieu_categorie": LIEU_CATEGORIE,
			 "lieu_portee": list(portee), "objet_final": slug, "quantite_produite": 1,
			 "matieres_premieres": copy.deepcopy(mp)} for slug, portee, mp in RECETTES]


def sans_rev(doc: dict) -> dict:
	d = copy.deepcopy(doc)
	d.pop("_rev", None)
	return d


def generer(par_id: dict) -> list:
	"""Le lot COMPLET (avant le filtre du delta) — refuse sur toute faute."""
	docs = [copy.deepcopy(a) for a in ARMES] + recettes()
	for d in docs:
		ancien = par_id.get(d["_id"])
		if ancien and ancien.get("type") != d["type"]:
			sys.exit(f"ERREUR : collision d'_id : {d['_id']}")
	# Intrants : déjà consommés par une recette d'armurerie du dump (feuille livrée, jamais une
	# matière neuve qui ouvrirait un point de vente ou créerait une fausse feuille).
	connus = {m.get("sous_categorie") for r in par_id.values()
			  if r.get("type") == "recette" and r.get("lieu_categorie") == LIEU_CATEGORIE
			  for m in r.get("matieres_premieres") or []}
	for r in docs:
		if r["type"] == "recette":
			for m in r["matieres_premieres"]:
				if m["sous_categorie"] not in connus:
					sys.exit(f"ERREUR : {r['_id']} : intrant inconnu de l'armurerie : {m['sous_categorie']}")
			for lieu in r["lieu_portee"]:
				if lieu not in par_id:
					sys.exit(f"ERREUR : {r['_id']} : portée absente du dump : {lieu}")
	return docs


def delta(docs: list, par_id: dict) -> list:
	return [d for d in docs if sans_rev(par_id.get(d["_id"]) or {}) != d]


def charger(chemin: str) -> dict:
	with open(chemin, encoding="utf-8") as f:
		return {d["_id"]: d for d in json.load(f)["docs"]}


def main(argv):
	par_id = charger(argv[0] if argv else dernier_dump())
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
