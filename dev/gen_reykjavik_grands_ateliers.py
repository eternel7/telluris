#!/usr/bin/env python
# dev/gen_reykjavik_grands_ateliers.py
"""Reykjavik : quatre grands ateliers de plus et les pièces du CUIR DE DRAGON (Auteur, 11/12/2026).

    python dev/gen_reykjavik_grands_ateliers.py [--dump jsons/telluris-dump-*.json]

UN SEUL fichier (CLAUDE.md §18) → jsons/reykjavik_grands_ateliers_a_importer.json :

  · 4 grandes maisons dans la cité (lieu + porte + tenancier), même méthode que
    dev/gen_reykjavik_magasins.py dont les outils sont repris (enceinte, ancres de quartier,
    écart entre seuils) : grande manufacture du cuir, grand arsenal, grande manufacture
    textile, cabinet des spécimens ;
  · 10 pièces à TROPHÉE de la grande manufacture du cuir, cuisables à Reykjavik SEULEMENT
    (`lieu_portee: "lieu:reykjavik"`) : dragon, wyverne et petit dragon, les trois bêtes ailées
    des volcans d'Islande (dev/gen_zones_islande.DRAGONS_VOLCAN).

Lore (docs/lore/cites/20260820_decrire_l_histoire_de_reykjavik.md) : la cité ne prétend jamais
posséder ce que les dragons ont précédé. On n'y tanne que les dragons TOMBÉS — morts au combat
ou de vieillesse — que les chasseurs rapportent : le trophée vient du sac du client, jamais d'un
rayon (`trophee: true`, `commande.sourcer`). Aucune mécanique neuve.

Pièce = SOCLE existant + APPORT du trophée, budget du palier de l'espèce, `valeur` explicite
d'une variante sur mesure : contrat et fonctions de dev/gen_trophees.py (sa table est
remplacée le temps d'un appel, `_table`). Garde-fous en plus des siens :
  · intrants ordinaires achetés OU produits par la manufacture de REYKJAVIK (`besoins_lieu` /
    `produits_lieu` : la portée compte — l'huile de phoque n'est livrée qu'ici) ;
  · la pièce est au catalogue de commande de la manufacture de Reykjavik et d'AUCUNE autre ;
  · lot ajouté : feuilles du monde inchangées, recette hors tick.

Idempotent : un doc identique en base est sauté ; base à jour ⇒ aucun fichier. Les maisons ne
sont émises que si leur catégorie manque encore dans la cité (une porte retouchée à l'éditeur
n'est jamais réécrite).

Images : façades génériques (`<catégorie>_europe01`) ; une façade islandaise se prépare ensuite
avec dev/gen_images_magasins.py preparer --cite lieu:reykjavik --lot <ce fichier>.
"""

import argparse
import contextlib
import json
import os
import random
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gen_trophees  # noqa: E402

CITE = "lieu:reykjavik"
GRAINE = 20261211
SORTIE = os.path.join(RACINE, "jsons", "reykjavik_grands_ateliers_a_importer.json")
MANUFACTURE = "grande_manufacture_du_cuir"

# (catégorie, enseigne) — l'enseigne finit par un toponyme de Reykjavik (`gen_reykjavik_magasins.ANCRES`).
MAISONS = [
	(MANUFACTURE, "Le Cuir des Dragons Tombés de l'Esja"),          # collines où dorment les dragons
	("grand_arsenal", "L'Arsenal des Ulfheðnar d'Arnarhóll"),
	("grande_manufacture_textile", "Le Vadmal et l'Eider des Laveuses"),
	("cabinet_des_specimens", "Le Cabinet des Grands Volants de l'Étang"),
]
# Portraits génériques nommés autrement que la catégorie (`marchand_<race>_<s>_cabinet_de_specimen01`).
ALIAS_PORTRAITS = {"cabinet_des_specimens": ["cabinet_de_specimen"]}


# ── Les pièces ───────────────────────────────────────────────────────────────────
# Même forme que `gen_trophees.PIECES`. Paliers lus sur l'espèce : dragon 5, wyverne 4, petit dragon 4.
_CUIR = "grande_manufacture_du_cuir"
PIECES = {
	# ── Dragon (palier 5, budget 14-18) ─────────────────────────────────────────
	"Cuirasse_en_cuir_de_dragon": {
		"nom": "Cuirasse en cuir de dragon", "icon": "🐉", "poids": [4, 6],
		"description": "Le cuir du ventre d'un dragon tombé, assoupli trois hivers à l'huile de "
					   "phoque avant d'être coupé. À Reykjavik, on ne tanne que les dragons que "
					   "la montagne a rendus ; celui-ci garde la chaleur de son souffle.",
		"socle": "item:Cuirasse_cuir_noir", "trophee": "item:dragon_corps_morceau",
		"categorie": _CUIR, "intrants": [("cuir", 2), ("item:Huile_de_phoque", 1)],
		"apport": {"bonus_pa": 8, "bonus_pv": 6, "bonus": {"R": 3, "Ag": 2}},
	},
	"Cape_d_aile_de_dragon": {
		"nom": "Cape d'aile de dragon", "icon": "🪽", "poids": 2.5,
		"description": "Un pan de membrane d'aile tendu sur des baleines de tendon. Elle claque "
					   "au moindre vent de la baie, et ceux qui la portent prennent l'habitude "
					   "de s'écarter d'un pas avant le coup.",
		"socle": "item:Pelerine_de_cuir", "trophee": "item:dragon_aile",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("tendons", 1)],
		"apport": {"bonus_pa": 4, "bonus_pv": 4, "bonus": {"Ag": 3, "Vol": 2},
				   "effets": {"esquive": 3}, "bonus_initiative": 2},
	},
	"Gantelets_de_patte_de_dragon": {
		"nom": "Gantelets de patte de dragon", "icon": "🧤", "poids": 0.9,
		"description": "La peau écailleuse d'une patte, retournée sur la main comme un gant, "
					   "les phalanges protégées par les écailles du dessus. On serre le poing "
					   "et l'on sent encore la bête agripper la roche.",
		"socle": "item:Gants_cuir_epais", "trophee": "item:dragon_patte",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("tendons", 1)],
		"apport": {"bonus_pa": 4, "bonus_pv": 6, "bonus": {"F": 4, "Ag": 3}, "bonus_initiative": 1},
	},
	"Bottes_en_cuir_de_dragon": {
		"nom": "Bottes en cuir de dragon", "icon": "👢", "poids": 1.4,
		"description": "Cuir de flanc de dragon cousu au tendon, semelle doublée pour la lave "
					   "froide du hraun. Elles ne glissent ni sur la glace ni sur le basalte, "
					   "et la neige fond sous le talon.",
		"socle": "item:Bottes_cuir_epais", "trophee": "item:dragon_corps_morceau",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("item:Huile_de_phoque", 1)],
		"apport": {"bonus_pa": 4, "bonus_pv": 4, "bonus": {"Ag": 3, "R": 3}, "bonus_initiative": 2},
	},
	# ── Wyverne (palier 4, budget 9-13) ────────────────────────────────────────
	"Jaque_en_cuir_de_wyverne": {
		"nom": "Jaque en cuir de wyverne", "icon": "🦺", "poids": [3, 5],
		"description": "Le cuir verdâtre d'une wyverne, piqué en losanges sur une bourre de "
					   "crin et graissé à l'huile de phoque. Les chasseurs de l'Hekla le "
					   "préfèrent à la maille : il ne sonne pas quand on approche.",
		"socle": "item:Jaque_de_crin", "trophee": "item:wyvern_corps_morceau",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("item:Huile_de_phoque", 1)],
		"apport": {"bonus_pa": 5, "bonus_pv": 4, "bonus": {"R": 2, "Ag": 1}},
	},
	"Jambieres_en_cuir_de_wyverne": {
		"nom": "Jambières en cuir de wyverne", "icon": "🦵", "poids": 1.3,
		"description": "Deux bandes de cuir de wyverne moulées sur la jambe et lacées au "
					   "tendon. Plus souples que le cuir bouilli, elles tiennent la morsure "
					   "d'un renard des glaces comme celle d'une ronce de lave.",
		"socle": "item:Jambières_cuir_renf", "trophee": "item:wyvern_corps_morceau",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("tendons", 1)],
		"apport": {"bonus_pa": 4, "bonus_pv": 4, "bonus": {"Ag": 2, "R": 2}},
	},
	"Fouet_en_queue_de_wyverne": {
		"nom": "Fouet en queue de wyverne", "icon": "🦂", "poids": 1.8,
		"description": "La queue d'une wyverne tressée de cuir jusqu'à l'aiguillon. Le venin "
					   "sèche dans le dard sans jamais tout à fait mourir ; la plaie qu'il "
					   "ouvre continue de saigner un moment.",
		"socle": "item:Fouet", "trophee": "item:wyvern_queue",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("tendons", 1)],
		"apport": {"bonus_degats": 2, "effets": {"regen_pv": -4, "duree": 4}},
	},
	# ── Petit dragon (palier 4, budget 9-13) ───────────────────────────────────
	"Pourpoint_en_cuir_de_petit_dragon": {
		"nom": "Pourpoint en cuir de petit dragon", "icon": "🧥", "poids": [2, 3.5],
		"description": "Une peau entière de petit dragon, écailles vers l'intérieur pour la "
					   "souplesse. Les apprentis de la manufacture se font la main sur ces "
					   "bêtes-là avant d'avoir le droit de toucher un grand dragon.",
		"socle": "item:Pourpoint_cuir_renf", "trophee": "item:petit_dragon_corps",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("tendons", 1)],
		"apport": {"bonus_pa": 4, "bonus_pv": 4, "bonus": {"Ag": 3, "R": 1}},
	},
	"Pelerine_d_aile_de_petit_dragon": {
		"nom": "Pèlerine d'aile de petit dragon", "icon": "🪽", "poids": 1.0,
		"description": "Les deux ailes d'un petit dragon cousues dos à dos sur les épaules. "
					   "Elles frémissent quand le vent tourne, et l'on apprend à bouger avec elles.",
		"socle": "item:Pelerine_de_cuir", "trophee": "item:petit_dragon_aile",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("tendons", 1)],
		"apport": {"bonus_pa": 2, "bonus_pv": 4, "bonus": {"Ag": 2},
				   "effets": {"esquive": 2}, "bonus_initiative": 2},
	},
	"Casque_a_crete_de_petit_dragon": {
		"nom": "Casque à crête de petit dragon", "icon": "⛑️", "poids": 1.0,
		"description": "Le crâne d'un petit dragon, crête comprise, évidé et doublé de cuir "
					   "bouilli. Les enfants de Reykjavik reconnaissent de loin ceux qui en "
					   "portent un : ce sont ceux qui sont revenus de l'Hekla.",
		"socle": "item:Casque_de_cuir_bouilli", "trophee": "item:petit_dragon_tete",
		"categorie": _CUIR, "intrants": [("cuir", 1), ("tendons", 1)],
		"apport": {"bonus_pa": 3, "bonus_pv": 4, "bonus": {"Vol": 2, "R": 2}, "bonus_initiative": 1},
	},
}


@contextlib.contextmanager
def _table():
	"""Les fonctions de dev/gen_trophees.py lisent SA table : la nôtre le temps d'un appel."""
	avant = gen_trophees.PIECES
	gen_trophees.PIECES = PIECES
	try:
		yield gen_trophees
	finally:
		gen_trophees.PIECES = avant


def recette_doc(slug: str) -> dict:
	with _table() as gt:
		r = gt.recette_doc(slug)
	r["_id"] = "recette:%s_reykjavik_%s" % (PIECES[slug]["categorie"], slug.lower())
	r["lieu_portee"] = CITE
	return r


def item_doc(slug: str, socle: dict, rarete_palier) -> dict:
	with _table() as gt:
		return gt.item_doc(slug, socle, rarete_palier)


def erreurs_de_budget(slug: str, socle: dict, doc: dict, palier: int) -> list:
	with _table() as gt:
		return gt.erreurs_de_budget(slug, socle, doc, palier)


# ── Maisons ──────────────────────────────────────────────────────────────────────

def maisons(docs: list) -> tuple:
	"""(docs à émettre, rapport) — les maisons dont la catégorie manque encore dans la cité."""
	import gen_magasins
	import gen_orleans_magasins as orleans
	import gen_reykjavik_magasins as rk
	import gen_spec_rhemi as spec_outils

	par_id = {d["_id"]: d for d in docs}
	presentes = {d.get("categorie") for d in docs
				 if d["_id"].startswith("lieu:") and d.get("lieu_parent") == CITE}
	a_poser = [(c, l) for c, l in MAISONS if c not in presentes]
	if not a_poser:
		return [], ["  maisons : toutes déjà dans la cité"]
	cite = par_id[CITE]
	portes = orleans.portes_de(docs, par_id, CITE)
	region = orleans.region_ville(cite, [list(p) for p in portes])
	candidats = [tuple(c) for c in region["cases"] if tuple(c) not in set(portes) and rk.dans(rk.ENCEINTE, *c)]
	cases = rk.placer([l for _, l in a_poser], sorted(candidats, key=lambda c: (c[1], c[0])), portes)

	fichiers_pnj = os.listdir(orleans.DOSSIER_PNJ)
	fichiers_towns = os.listdir(orleans.DOSSIER_TOWNS)
	portraits = spec_outils.portraits_par_metier(fichiers_pnj)
	repertoire = spec_outils.constantes_source(
		os.path.join(RACINE, "utils", "recrutement.py"),
		{"PRENOMS", "NOMS", "PRENOM_RACE_MUTUALISEE", "PRENOM_MUTUALISE_PROBA"})
	noms_pris = {e.get("nom") for d in docs if isinstance(d.get("pnj"), list)
				 for e in d["pnj"] if isinstance(e, dict) and e.get("nom")}
	rng, compte_races, magasins, rapport = random.Random(GRAINE), {}, [], []
	for cat, label in a_poser:
		images = spec_outils.images_de(cat, fichiers_towns)
		islandaises = [f for f in images if "_reykjavik" in f]
		dispo = list(portraits.get(cat, []))
		for alias in ALIAS_PORTRAITS.get(cat, []):
			dispo += portraits.get(alias, [])
		if not images or not dispo:
			raise SystemExit(f"ERREUR : {cat} sans image de lieu ou sans portrait générique.")
		fichier, race, sexe = orleans.choisir_portrait(dispo, compte_races, rng)
		nom = spec_outils.tirer_nom(race, sexe, rng, repertoire, noms_pris)
		noms_pris.add(nom)
		x, y = cases[label]
		magasins.append({"categorie": cat, "label": label, "image": (islandaises or images)[0],
						 "pos": [x, y], "nom": nom, "portrait": fichier})
		rapport.append(f"  {cat:28} {label:42} [{x:2},{y:2}]  {nom} ({race} {sexe})")
	res = gen_magasins.construire(docs, {"cite": CITE, "magasins": magasins}, set(fichiers_towns))
	if res["erreurs"]:
		raise SystemExit("ERREUR :\n  " + "\n  ".join(res["erreurs"]))
	# `slug_lieu` (règle de l'éditeur) ne translittère pas « ð » : « ulfhe_nar » → « ulfhednar »,
	# l'orthographe de `lieu:la_salle_des_ulfhednar`.
	sortie = json.loads(json.dumps(res["docs"], ensure_ascii=False).replace("_ulfhe_nar", "_ulfhednar"))
	ids = {d["_id"] for d in docs}
	if any(d["_id"] in ids for d in sortie):
		raise SystemExit("ERREUR : _id déjà pris après translittération.")
	return sortie, rapport + ["  ⚠ " + a for a in res["avertissements"]]


# ── Lancement ───────────────────────────────────────────────────────────────────

def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser()
	ap.add_argument("--dump", default=None)
	args = ap.parse_args()
	from gen_recettes_orphelins import brancher_moteur, dernier_dump
	chemin = args.dump or dernier_dump()
	print("source : %s" % os.path.relpath(chemin, RACINE))
	docs = [d for d in json.load(open(chemin, encoding="utf-8"))["docs"]
			if isinstance(d, dict) and d.get("_id")]
	index = {d["_id"]: d for d in docs}

	lot_maisons, rapport = maisons(docs)
	for ligne in rapport:
		print(ligne)

	marche = brancher_moteur(docs)
	import gen_fabrication_matieres as gfm
	from utils import commande, fabrication

	feuilles_avant = set(marche._get_marche_map()["feuilles"])
	# Les maisons d'abord : la manufacture de Reykjavik doit exister pour juger les intrants.
	docs.extend(d for d in lot_maisons if d["_id"] not in index)
	marche.reset_prix_cache()
	manufs = [d for d in docs if d["_id"].startswith("lieu:") and d.get("categorie") == MANUFACTURE]
	ici = [l for l in manufs if l.get("lieu_parent") == CITE]
	ailleurs = [l for l in manufs if l.get("lieu_parent") != CITE]
	erreurs = [] if ici else ["aucune %s à Reykjavik" % MANUFACTURE]
	connus = set()
	for l in ici:
		connus |= set(marche.besoins_lieu(l)) | set(marche.produits_lieu(l))

	lot = []
	for slug in sorted(PIECES):
		p = PIECES[slug]
		socle, trophee = index.get(p["socle"]), index.get(p["trophee"])
		if not socle:
			erreurs.append("%s : socle %s absent du dump" % (slug, p["socle"]))
			continue
		if not trophee or not trophee.get("portion_de") or not trophee.get("source_espece"):
			erreurs.append("%s : %s n'est pas une portion de créature du dump" % (slug, p["trophee"]))
			continue
		palier = gen_trophees.palier_espece(index.get(trophee["source_espece"]))
		doc = item_doc(slug, socle, gfm.PALIERS[palier]["rarete"])
		erreurs += erreurs_de_budget(slug, socle, doc, palier)
		matieres = [(trophee, 1)]
		for cle, q in p["intrants"]:
			if cle not in connus and marche.matiere_item_id(cle) not in connus:
				erreurs.append("%s : %s n'est ni acheté ni produit à Reykjavik" % (slug, cle))
			intrant = index.get(marche.matiere_item_id(cle))
			if not intrant:
				erreurs.append("%s : intrant %s sans doc" % (slug, cle))
				continue
			matieres.append((intrant, q))
		doc["valeur"] = gen_trophees.valeur_piece(marche, commande, fabrication, socle, matieres,
												  gfm.PALIERS[palier]["valeur"])
		lot.append((slug, palier, doc, recette_doc(slug)))

	nouveaux, deja = list(lot_maisons), 0
	for _slug, _palier, *paire in lot:
		for d in paire:
			existant = index.get(d["_id"])
			if existant is None:
				nouveaux.append(d)
			elif {k: v for k, v in existant.items() if k != "_rev"} == d:
				deja += 1
			else:
				erreurs.append("%s : _id déjà pris par un autre doc" % d["_id"])

	ids_lot = {d["_id"] for d in lot_maisons}
	docs.extend(d for d in nouveaux if d["_id"] not in index and d["_id"] not in ids_lot)
	marche.reset_prix_cache()
	mm = marche._get_marche_map()
	if mm["feuilles"] != feuilles_avant:
		erreurs.append("feuilles du monde modifiées : %s" % sorted(mm["feuilles"] ^ feuilles_avant))
	consommees = marche.cles_consommees()
	for slug, palier, doc, recette in lot:
		p = PIECES[slug]
		if p["trophee"] in consommees:
			erreurs.append("%s : %s consommé par une recette de production" % (slug, p["trophee"]))
		for l in ici:
			if any(r["_id"] == recette["_id"] for r in marche.recettes_lieu(l)):
				erreurs.append("%s : cuit par le tick de %s" % (slug, l["_id"]))
			if doc["_id"] not in commande.catalogue_commandable(l):
				erreurs.append("%s : absent du catalogue de commande de %s" % (slug, l["_id"]))
			if (commande.recette_pour(l, doc["_id"]) or {}).get("_id") != recette["_id"]:
				erreurs.append("%s : %s ne retrouve pas la recette" % (slug, l["_id"]))
		for l in ailleurs:
			if doc["_id"] in commande.catalogue_commandable(l):
				erreurs.append("%s : commandable hors de Reykjavik (%s)" % (slug, l["_id"]))
		print("  %-34s palier %d  %-10s trophée %-26s valeur %s" % (
			slug, palier, doc["rarete"], p["trophee"], doc["valeur"]))

	if erreurs:
		print("\n%d ERREUR(S) — rien n'est écrit :" % len(erreurs))
		for e in erreurs:
			print("  ✗ " + e)
		sys.exit(1)
	print("%d doc(s) déjà en base ; %d à importer (%d lieux, %d items, %d recettes)" % (
		deja, len(nouveaux), sum(1 for d in nouveaux if d.get("type") == "lieu"),
		sum(1 for d in nouveaux if d.get("type") == "item"),
		sum(1 for d in nouveaux if d.get("type") == "recette")))
	if not nouveaux:
		print("Base à jour — aucun fichier écrit.")
		return
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(nouveaux, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print("→ %s" % os.path.relpath(SORTIE, RACINE))


if __name__ == "__main__":
	main()
