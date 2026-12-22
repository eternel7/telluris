#!/usr/bin/env python
"""Uppsala en jeu : la cité, sa Guilde, ses lieux, six commerces, ses trois tertres-donjons, la route de
Nidaros — UN fichier à importer (CLAUDE.md §18).

Lore : docs/lore/cites/20261222_histoire_d_uppsala.md. Décisions de l'Auteur (22/12/2026) : cité OUVERTE À
TOUS, le rang A n'est demandé qu'aux tertres ; trois donjons séparés, grades 4, 5 et 6.
- Cité : `lieu:uppsala`, grille relevée À LA MAIN sur l'image (`uppsala_grille.py`) ; huit portes en
  connexions internes dehors ↔ dedans.
- Guilde La Halle des Neuf Bancs : quatre maillons, forme de la Halle des Fumées ; le comptoir reconnaît le
  rang de Lutècia ; Ingigerðr mandate les trois tertres.
- Tertres : un seul lieu-portail (le fort), un seul Templier. Donjons en mode `etages` : c'est la connexion
  qui porte la barrière (mandat + rang A), un gardien n'ouvre qu'une salle par `services.acces`.
- Le roi du tertre est une espèce ORDINAIRE, la même aux trois tertres : le lore ne tranche pas qui y repose.
- Route : `lieu:sanctuaire_portail_de_nidaros` ↔ Scandinavie (son texte, qui disait qu'on n'en sortait pas,
  est réécrit) ↔ Uppsala.
- Le puits ne s'ouvre pas ici : l'arc d'Yggdrasil (docs/plan_yggdrasil.md) le posera.

DELTA seul contre le dump (§11, §18) ; un `_id` pris par un doc étranger au lot ⇒ refus.

Usage : python dev/gen_uppsala.py [--dump jsons/telluris-dump-….json] [--apercu]
Sortie : jsons/uppsala_a_importer.json (+ aperçus des grilles dans jsons/ avec --apercu)
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dev import gen_grille_image as ggi  # noqa: E402
from dev import gen_ouvrages_historiques as ouvrages  # noqa: E402
from dev import uppsala_grille as G  # noqa: E402
from dev.gen_bestiaire_arthurien import docs_bestiaire_arthurien  # noqa: E402
from dev.gen_equipement_humanoides import TABLE as EQUIPEMENTS  # noqa: E402
from dev.gen_petra import connexion, plus_proche, zone_de  # noqa: E402
from dev.gen_vampires import _attrs  # noqa: E402
from dev.uppsala_pnj import PNJ  # noqa: E402

SORTIE = os.path.join(ggi.DOSSIER_JSONS, "uppsala_a_importer.json")
PAYS, CITE = "lieu:scandinavie_meridionale", "lieu:uppsala"
NIDAROS = "lieu:sanctuaire_portail_de_nidaros"
NIDAROS_PAYS = (36, 7)       # hameau dessiné au bord du fjord, sur l'image du pays (px ~575,108)
UPPSALA_PAYS = (56, 20)      # plaine boisée près de la côte est (px ~896,328)
GIVER = "bureau_maitre_guilde"
RANG_TERTRES = "A"

HALLE = "lieu:la_halle_des_neuf_bancs"
EXTERIEUR, INTERIEUR = f"{HALLE}_exterieur", f"{HALLE}_interieur"
COMPTOIR, BUREAU = f"{HALLE}_comptoir", f"{HALLE}_bureau_du_maitre"
FORT = "lieu:fort_des_tertres_d_uppsala"


def rang_min(rang):
	return {"rang_min": {"cite": CITE, "rang": rang}}


def presence(slug, probabilite=1, description=None):
	doc = PNJ[slug]
	return {"character": doc["_id"], "nom": doc["nom"], "portrait": doc["portrait"], "probabilite": probabilite,
		"conditions": [], "description": description}


# ── Lieux de la cité : (id, label, catégorie, image, repère de la grille, texte, présences, boutons) ──
LIEUX = [
	("temple_d_or_d_uppsala", "Le temple d'or", "temple", "temple_d_or_uppsala01.webp", "temple",
		"De hauts piliers de chêne montent dans la pénombre. Au fond, trois sièges vides, côte à côte. Les gardiennes "
		"y passent un linge chaque matin, et ne disent pas qui s'y assoit. Par la porte du flanc, on voit du vert, "
		"même quand il neige.", [], ("ressortir sur la place", "entrer dans le temple")),
	("enclos_du_puits_d_uppsala", "L'enclos de l'arbre et du puits", "monument", "enclos_du_puits_uppsala01.webp",
		"enclos",
		"L'arbre est plus haut que le temple, et vert. La neige fond en cercle à son pied. Dessous s'ouvre un puits à "
		"margelle basse, usée par les coudes. Une chaîne d'or court d'un pignon à l'autre du temple : c'est toute la "
		"clôture.",
		[("thora", 1, "Une naine en manteau vert, assise sur la margelle du puits.")],
		("ressortir de l'enclos", "passer sous la chaîne d'or")),
	("halle_du_roi_d_uppsala", "La halle du roi", "palais", "halle_du_roi_uppsala01.webp", "halle_du_roi",
		"Un long foyer brûle à même la terre battue. Le haut-siège est au fond, sculpté de sangliers. Sur la table, des "
		"bâtonnets s'alignent, une entaille par hiver.",
		[("eirikr", 1, "Un elfe sans armure, un cercle d'or au front, qui entaille un bâtonnet.")],
		("sortir de la halle", "entrer dans la halle du roi")),
	("champ_du_disting_d_uppsala", "Le champ du Disting", "monument", "champ_du_disting_uppsala01.webp", "disting",
		"Deux sièges de même hauteur se font face au milieu des pierres levées. L'un porte une fourrure. L'autre est nu, "
		"et bien plus usé. L'hiver, l'assemblée tient ici, et la foire s'installe sur la glace.",
		[("thorgnyr", 1, "Un très vieil ogre, la barbe aux genoux, assis sur le siège sans fourrure.")],
		("quitter le champ", "entrer dans le cercle de pierres")),
	("fort_des_tertres_d_uppsala", "Le fort des tertres", "forteresse", "fort_des_tertres_uppsala01.webp", "fort",
		"Une levée de terre, des pieux de chêne, un brasero. Derrière, trois collines trop rondes. Une entrée basse "
		"s'ouvre au flanc de chacune, et la lueur qui en sort n'est pas celle d'un feu. Les Templiers parlent peu, et "
		"jamais dos aux tertres.",
		[("ulfr", 1, "Un ogre au crâne rasé, une lanterne à la main, qui tend l'oreille vers le plus grand tertre.")],
		("ressortir dans la plaine", "entrer dans le fort")),
	("au_banc_du_fond", "Au Banc du fond", "auberge", "auberge_europe_uppsala01.webp", "auberge", None,
		[("gangleri", 0.12, "Un vieil homme au large chapeau, seul au bout du banc du fond."),
		 ("gudrun", 1, "Une ogresse au fichu rouge, trois cornes à boire dans chaque main.")], None),
]

# Commerces : (id, label, catégorie, image, portrait, tenancier) — PNJ générique, comme partout ailleurs.
COMMERCES = [
	("le_fer_de_la_tourbiere", "Le Fer de la Tourbière", "armurerie", "armurerie_europe_uppsala01.webp",
		"marchand_nain_m_armurerie_uppsala01.webp", "Kolbeinn"),
	("les_fourrures_de_la_plaine", "Les Fourrures de la Plaine", "tannerie", "tannerie_europe_uppsala01.webp",
		"marchand_elfe_f_tannerie_uppsala01.webp", "Ása"),
	("la_part_de_l_hiver", "La Part de l'Hiver", "boucherie", "boucherie_europe_uppsala01.webp",
		"marchand_ogre_m_boucherie_uppsala01.webp", "Hrói"),
	("l_angelique_de_fyri", "L'Angélique de Fýri", "apothicairerie", "apothicairerie_europe_uppsala01.webp",
		"marchand_hobbit_f_apothicairerie_uppsala01.webp", "Álfhildr"),
	("le_comptoir_de_novgorod", "Le Comptoir de Novgorod", "negociant", "negoce_europe_uppsala01.webp",
		"marchand_humain_f_negociant_uppsala01.webp", "Miroslava"),
	("l_ecurie_du_traineau", "L'Écurie du Traîneau", "etable", "etable_europe_uppsala01.webp",
		"marchand_humain_m_etable_uppsala01.webp", "Ívarr"),
]

MONTURES = ("espece:poney", "espece:cheval", "espece:cheval_de_trait", "espece:mulet")

# ── Les tertres ───────────────────────────────────────────────────────────────────────────
ESPECES = {
	"roi_du_tertre": {"nom": "Roi du tertre",
		"description": "Ancien roi relevé dans son propre tertre, un cercle d'or au front et ses anneaux au bras. Il compte "
			"son or et n'aime pas qu'on entre. La cité d'Uppsala leur donne des noms, les gardiennes du puits leur en "
			"donnent d'autres ; lui ne se présente pas.",
		"base_attributes": _attrs((5, 7), (70, 95), (70, 95), (25, 40), (60, 85), (30, 45), (0, 0), (40, 60)),
		"tags": ["undead", "non_mort", "guerrier", "nocturne", "humanoide", "froid"], "carcasse": ([15, 25], "rare")},
}
ROI, DRAUGR, REVENANT = "espece:roi_du_tertre", "espece:draugr", "espece:revenant"

# slug → (nom du donjon, description, grade, [(salle, label, image, tags, composition)], bouton du fort)
TERTRES = {
	"petit": ("Le petit tertre",
		"Trois ouvertures percent la voûte. La cité y versa longtemps l'or, l'argent et le cuivre, pour un roi dont elle "
		"taisait la mort. Quelqu'un, dessous, a tout rangé.", 4,
		[("tertre_petit", "La chambre du tribut", "tertre_d_uppsala_petit01.webp",
			["donjon", "tombeau", "sous-terrain", "couvert"], {ROI: 1, DRAUGR: 3})],
		"descendre dans le petit tertre"),
	"milieu": ("Le tertre du milieu",
		"Un navire dort dans le sable, loin de toute eau. Ses rameurs se sont levés, et attendent qu'on leur dise vers où.", 5,
		[("tertre_milieu", "La salle du navire", "tertre_d_uppsala_milieu01.webp",
			["donjon", "tombeau", "sous-terrain", "couvert"], {ROI: 1, DRAUGR: 3, REVENANT: 1})],
		"descendre dans le tertre du milieu"),
	"grand": ("Le grand tertre",
		"Une galerie, trois salles de banquet gelées, un escalier. Au fond, une voix compte, très bas. Elle s'arrête à neuf, "
		"et recommence.", 6,
		[("tertre_grand_galerie", "La galerie du banquet", "tertre_d_uppsala_grand_galerie01.webp",
			["donjon", "tombeau", "sous-terrain", "couvert", "froid"], {DRAUGR: 4, REVENANT: 1}),
		 ("tertre_grand_siege", "La salle du siège", "tertre_d_uppsala_grand_siege01.webp",
			["donjon", "tombeau", "sous-terrain", "couvert"], {ROI: 1, DRAUGR: 3})],
		"descendre dans le grand tertre"),
}


def salle_id(slug):
	return f"lieu:uppsala_{slug}"


def mandat(salles):
	"""La commission d'Ingigerðr, ENCORE À FAIRE, visant l'une de ces salles."""
	clauses = [{"quete_active": {"lieu": salle_id(s), "types": ["chasse"], "giver_categorie": GIVER,
		"objectif_atteint": False}} for s in salles]
	return clauses[0] if len(clauses) == 1 else {"ou": clauses}


def docs_tertres(erreurs):
	docs = []
	for slug, (nom, description, grade, salles, bouton) in TERTRES.items():
		docs.append({"_id": f"donjon:uppsala_tertre_{slug}", "type": "donjon", "nom": nom, "description": description,
			"portail": FORT, "mode": "etages", "niveau_min": grade, "niveau_max": grade,
			"battle_maps": [{"lieu": salle_id(s), "especes": list(compo), "composition": compo}
				for s, _l, _i, _t, compo in salles]})
		for rang, (s, label, image, tags, _compo) in enumerate(salles):
			cells = G.grille_salle(s)
			lieu = {"_id": salle_id(s), "type": "lieu", "label": label, "image": image, "categorie": "battle_map",
				"dimensions": {"x": len(cells[0]), "y": len(cells)}, "cells": cells, "nav": {}, "tags": tags}
			if rang == 0:
				lieu["acces"] = {"gardien": PNJ["ulfr"]["_id"], "cycle": 1,
					"refus": "Úlfr abaisse sa lanterne devant l'entrée : il faut un mandat d'Ingigerðr, de la Halle des "
						f"Neuf Bancs, et le rang {RANG_TERTRES} d'Uppsala.",
					"conditions": [mandat([x[0] for x in salles]), rang_min(RANG_TERTRES)]}
			docs.append(lieu)
			for nom_case, (x, y) in G.PASSAGES[s].items():
				if cells[y][x] != 1:
					erreurs.append(f"{salle_id(s)} : passage {nom_case} {(x, y)} sur une case {cells[y][x]}")
		s1 = salles[0][0]
		docs.append(connexion(f"link:fort_des_tertres_to_uppsala_{s1}", FORT, (0, 0), salle_id(s1),
			G.PASSAGES[s1]["entree"], "descente", "remonter au fort", bouton))
		if len(salles) > 1:
			s2 = salles[1][0]
			docs.append(connexion(f"link:uppsala_{s1}_to_uppsala_{s2}", salle_id(s1), G.PASSAGES[s1]["descente"],
				salle_id(s2), G.PASSAGES[s2]["entree"], "descente", "remonter vers la galerie", "descendre l'escalier"))
			# Sortie de l'étage profond : jamais un bouton depuis le fort (tests/retours_donjon.py).
			sortie = connexion(f"link:uppsala_{s2}_to_fort_des_tertres", salle_id(s2), G.PASSAGES[s2]["sortie"], FORT,
				(0, 0), "passage", None, "remonter à l'air libre")
			sortie["nodes"][1]["bouton"] = False
			docs.append(sortie)
	return docs


def docs_guilde(pos):
	cat = "guilde_aventurier"
	return [
		{"_id": EXTERIEUR, "type": "lieu", "label": "La Halle des Neuf Bancs", "image": "guilde_uppsala_exterieur01.webp",
		 "categorie": f"{cat}_exterieur", "lieu_parent": CITE, "relation_lieu": COMPTOIR},
		{"_id": INTERIEUR, "type": "lieu", "label": "La Halle des Neuf Bancs - réception",
		 "image": "guilde_uppsala_reception01.webp", "categorie": cat, "sous_categorie": cat, "lieu_parent": CITE,
		 "relation_lieu": COMPTOIR,
		 "texte": "Neuf bancs de chêne entourent le foyer. On se serre sur huit. Le neuvième est propre, et personne n'y pose "
			"même un gant."},
		{"_id": COMPTOIR, "type": "lieu", "label": "La Halle des Neuf Bancs - comptoir",
		 "image": "guilde_uppsala_comptoir01.webp", "categorie": f"{cat}_comptoir", "sous_categorie": cat,
		 "lieu_parent": CITE, "rang_max": "S+",
		 "pnj": [presence("finnr", 1, "Un jeune hobbit roux, debout sur un tabouret, noyé dans son écharpe.")]},
		{"_id": BUREAU, "type": "lieu", "label": "La Halle des Neuf Bancs - bureau de la maîtresse",
		 "image": "guilde_uppsala_bureau01.webp", "categorie": GIVER, "lieu_parent": CITE, "relation_lieu": COMPTOIR,
		 "acces": {"gardien": PNJ["finnr"]["_id"], "cycle": 1, "conditions": [rang_min("D")],
			"refus": "Finnr vous barre l'échelle de tout son petit corps : la maîtresse ne reçoit qu'à partir du rang D "
				"d'Uppsala."},
		 "pnj": [presence("ingigerdr", 1, "Une humaine sèche, deux doigts en moins, qui fait tourner un anneau d'or.")]},
		connexion("link:guilde_aventurier_exterieur01_to_uppsala", CITE, pos, EXTERIEUR, (0, 0), f"{cat}_exterieur"),
		connexion("link:la_halle_des_neuf_bancs_interieur_to_la_halle_des_neuf_bancs_exterieur", EXTERIEUR, (0, 0),
			INTERIEUR, (0, 0), cat, "sortir dans la rue", "entrer dans la guilde"),
		connexion("link:la_halle_des_neuf_bancs_comptoir_to_la_halle_des_neuf_bancs_interieur", INTERIEUR, (0, 0),
			COMPTOIR, (0, 0), cat, "s'éloigner du comptoir", "s'approcher du comptoir"),
		connexion("link:la_halle_des_neuf_bancs_bureau_du_maitre_to_la_halle_des_neuf_bancs_comptoir", COMPTOIR, (0, 0),
			BUREAU, (0, 0), cat, "redescendre au comptoir", "monter au bureau"),
	]


def docs_route(par_id, dehors, erreurs):
	"""Nidaros ↔ Scandinavie ↔ Uppsala, et le sanctuaire dont on sort désormais à pied."""
	pays = par_id[PAYS]
	zone = zone_de(pays["cells"], NIDAROS_PAYS, pays.get("nav"))
	if UPPSALA_PAYS not in zone:
		erreurs.append(f"Uppsala {UPPSALA_PAYS} injoignable depuis Nidaros {NIDAROS_PAYS} sur la carte du pays")
	sanctuaire = {k: v for k, v in par_id[NIDAROS].items() if k != "_rev"}
	sanctuaire["texte"] = (
		"Une nef de pierre grise au bord d'un fjord, battue de pluie, où deux arches de lumière se font face. L'une "
		"tremble d'un éclat de vapeur et de soufre : Reykjavik, au-delà des mers. L'autre sent le hareng et la cire : "
		"Bruges, où les marchands de la Hanse tiennent comptoir. Entre les deux, une porte de bois basse, que le vent "
		"pousse. Elle donne sur la route de l'est : les montagnes, les forêts, puis Uppsala.")
	docs = [sanctuaire, connexion("link:scandinavie_meridionale_to_sanctuaire_portail_de_nidaros", PAYS, NIDAROS_PAYS,
		NIDAROS, (0, 0), "chemin", "sortir sur la route de l'est", "Nidaros, le sanctuaire-portail")]
	entrees = {}
	for suffixe, label, case_cite, delta in G.ENTREES:
		case_pays = plus_proche(zone, (UPPSALA_PAYS[0] + delta[0], UPPSALA_PAYS[1] + delta[1]), set(entrees.values()))
		entrees[suffixe] = case_pays
		docs.append(connexion(f"link:scandinavie_meridionale_to_uppsala_{suffixe}", PAYS, case_pays, CITE,
			plus_proche(dehors, case_cite), "chemin", "la route de Scandinavie", label))
	return docs


def docs_uppsala(par_id, erreurs):
	cells, nav = G.grille_cite()
	dedans = zone_de(cells, G.REPERES["place"], nav)
	dehors = zone_de(cells, G.ENTREES[0][2], nav)
	if dedans & dehors:
		erreurs.append("la palissade fuit : le dedans et le dehors communiquent sans porte")
	cases, prises = {}, {c for porte in G.PORTES for c in porte[1:]}
	for nom, dehors_dit, dedans_dit in G.PORTES:
		if dehors_dit not in dehors or dedans_dit not in dedans:
			erreurs.append(f"porte {nom} : {dehors_dit} ou {dedans_dit} hors de sa zone")
	for zone, reperes in ((dedans, G.REPERES), (dehors, G.REPERES_DEHORS)):
		for nom, repere in reperes.items():
			cases[nom] = plus_proche(zone, repere, prises)
			prises.add(cases[nom])
			if max(abs(cases[nom][0] - repere[0]), abs(cases[nom][1] - repere[1])) > 2:
				erreurs.append(f"{nom} : repère {repere} loin de la première case joignable {cases[nom]}")

	docs = [{"_id": CITE, "type": "lieu", "label": "Uppsala", "image": G.IMAGE, "categorie": "ville",
		"sous_categorie": "capitale", "dimensions": {"x": G.COLS, "y": G.ROWS}, "cells": cells, "nav": nav, "tags": [],
		"lieu_parent": PAYS}]
	docs += docs_route(par_id, dehors, erreurs)
	docs += [connexion("link:uppsala_{}_{}_to_uppsala_{}_{}".format(*dans, *hors), CITE, hors, CITE, dans, "passage",
		"au-delà des remparts", "à l'abri des remparts") for _nom, hors, dans in G.PORTES]
	docs += docs_guilde(cases["guilde"])
	for lid, label, categorie, image, repere, texte, presences, boutons in LIEUX:
		doc = {"_id": f"lieu:{lid}", "type": "lieu", "label": label, "image": image, "categorie": categorie,
			"lieu_parent": CITE}
		if texte:
			doc["texte"] = texte
		if presences:
			doc["pnj"] = [presence(*p) for p in presences]
		docs += [doc, connexion(f"link:{lid}_to_uppsala", CITE, cases[repere], doc["_id"], (0, 0), categorie,
			*(boutons or (None, None)))]
	for lid, label, categorie, image, portrait, nom in COMMERCES:
		if f"pnj:marchand_{categorie}" not in par_id:
			erreurs.append(f"tenancier générique absent du dump : pnj:marchand_{categorie}")
		tenancier = {"character": f"pnj:marchand_{categorie}", "portrait": portrait, "nom": nom}
		if categorie == "etable":
			tenancier["montures"] = list(MONTURES)
		docs += [{"_id": f"lieu:{lid}", "type": "lieu", "label": label, "image": image, "categorie": categorie,
			"lieu_parent": CITE, "pnj": [tenancier]},
			connexion(f"link:{categorie}01_to_uppsala", CITE, cases[categorie], f"lieu:{lid}", (0, 0), categorie)]
	docs += docs_tertres(erreurs)
	docs += list(PNJ.values())
	return docs


def recette_du_poeme():
	"""L'Ynglingatal se copie aussi à Uppsala (portée posée dans gen_ouvrages_historiques.PARTICULIERS)."""
	return [d for d in ouvrages.docs_ouvrages() if d["_id"] in ("recette:ouvrage_ynglingatal",)]


def main() -> int:
	args = sys.argv[1:]
	chemin_dump = args[args.index("--dump") + 1] if "--dump" in args else None
	par_id = {d.get("_id"): d for d in ggi.charger_dump(chemin_dump)}
	manquants = [i for i in (PAYS, NIDAROS, DRAUGR, REVENANT) if i not in par_id]
	if manquants:
		print("✗ absents du dump : " + ", ".join(manquants))
		return 1
	sortie, erreurs = generer(par_id)
	if erreurs:
		print("✗ " + "\n✗ ".join(erreurs))
		return 1
	if "--apercu" in args:
		G.apercus(ggi, {d["_id"]: d for d in tous(par_id, [])})
	if not sortie:
		print("rien à importer : la base est à jour")
		return 0
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
		f.write("\n")
	compte = {}
	for d in sortie:
		t = d["_id"].split(":", 1)[0]
		compte[t] = compte.get(t, 0) + 1
	print(" · ".join(f"{n} {t}" for t, n in sorted(compte.items())) + f" → {os.path.relpath(SORTIE, ggi.RACINE)}")
	return 0


def tous(par_id, erreurs):
	"""Tous les docs du lot, qu'ils soient déjà en base ou non."""
	especes, _deja = docs_bestiaire_arthurien({}, ESPECES)
	roi = next(d for d in especes if d["_id"] == ROI)
	roi.update({"image": "roi_du_tertre_transparent.webp", "effectif": [1, 1],
		"items": [f"item:{i}" for i in EQUIPEMENTS["roi_du_tertre"]]})
	return docs_uppsala(par_id, erreurs) + especes + recette_du_poeme()


def generer(par_id):
	"""(delta contre le dump, erreurs). Un `_id` déjà pris par un doc d'un AUTRE lieu ⇒ erreur."""
	erreurs = []
	docs = tous(par_id, erreurs)
	ids = [d["_id"] for d in docs]
	erreurs += [f"_id en double : {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
	sortie = []
	for d in docs:
		base = {k: v for k, v in (par_id.get(d["_id"]) or {}).items() if k != "_rev"}
		if base and d.get("type") == "lieu" and base.get("lieu_parent") != d.get("lieu_parent"):
			erreurs.append(f"_id déjà pris : {d['_id']}")
		elif d["_id"] in par_id and d["_id"] not in REECRITS:
			continue            # déjà importé : ce qui a vécu en jeu (stocks, retouches) n'est jamais réécrit
		elif base != d:
			sortie.append(d)
	return sortie, erreurs


# Docs d'AVANT ce lot, que l'on modifie : relus au dump, réécrits s'ils diffèrent.
REECRITS = (NIDAROS, "recette:ouvrage_ynglingatal")

if __name__ == "__main__":
	sys.stdout.reconfigure(encoding="utf-8")
	sys.exit(main())
