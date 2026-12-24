#!/usr/bin/env python
"""Murs dressés, défis du duelliste, capacités reprises des monstres (24/12/2026)."""
# dev/gen_murs_defis.py
#
# Décisions de l'Auteur (24/12/2026, questionnaire) :
#   • MURS (`utils/murs.py`) : PV et PA par case, 12 à 24 rounds, sans entretien ;
#   • DÉFIS du duelliste : la cible résiste (Volonté contre Charisme) ; les défis supérieurs
#     portent un malus croissant à cette résistance (`provocation_malus`) ;
#   • capacités de monstre retournées contre eux (anti-soin, malus de Chance, corps embrasé…) et
#     cinq mécaniques neuves (lame venimeuse, lutte, vengeance, écho, fureur) ;
#   • tout s'ajoute HORS du compte de parité (`gen_competences_1_10.HORS_COMPTE`).
# `competence:defi` (guerrier 6) est renommée « Cri de défi » : le nom « Défi » passe au
# duelliste, son `_id` reste. `competence:defi_d_honneur` et « Humiliation » sont inchangées.
#
# Règle de contenu (telluris-magie) : un composant consommé ET un catalyseur, plus faible.
# Chaque sort sort avec son GRIMOIRE et sa RECETTE (`utils/grimoires.py`).
#
# IDEMPOTENT : un doc déjà en base à l'identique n'est pas réémis ; un `_id` pris par un doc
# différent, un composant absent ou une clé que le moteur perdrait font REFUSER tout le lot.
#
# Usage : python dev/gen_murs_defis.py [--dump chemin] [--sortie chemin]
# Sortie : jsons/murs_defis_a_importer.json (📥 Importer depuis /admin)

import argparse
import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "murs_defis_a_importer.json")

import check_competences_doc as check  # noqa: E402
from gen_etats_mentaux import deja_importe, dernier_dump  # noqa: E402
from utils import grimoires  # noqa: E402
from utils.sorts import _bonus_dict, capacite_utilisable_combat, normaliser_sort  # noqa: E402

# (catalyseur, consommé) de chaque école — ceux qu'elle emploie déjà en base.
COMPOSANTS = {
	"Nature": ("item:Seve_de_chene", "item:Herbes_a_bruler"),
	"Élémentaire": ("item:Cristal_canalisation", "item:Sel_gemme"),
	"Nécromancie": ("item:os", "item:Sel_des_sepultures"),
	"Bataille": ("item:Cristal_canalisation", "item:poudre_alchimique"),
	"Sainte": ("item:encens", "item:Eau_benite"),
	"Démonologie": ("item:Sel_noir", "item:Sang_demon_seche"),
	"Illusoire": ("item:Plume_d_oie", "item:Poudre_de_miroir"),
}
CERCLE_1 = {"forme": "cercle", "origine": "cible", "rayon": 1}


def _sort(slug, nom, icon, anim, magie, niveau, cout_pm, portee, description, cible="ennemi",
		  catalyseur=None, consomme=None, **champs) -> dict:
	cata, conso = COMPOSANTS[magie]
	return {
		"_id": "sort:" + slug, "type": "sort", "nom": nom, "icon": icon,
		"animation": "animation:" + anim, "description": description,
		"magie": magie, "niveau": niveau, "cout_pm": cout_pm,
		"cible": cible, "jet": "magique", "portee": portee, "effets": {}, **champs,
		"composants": [{"item": cata, "consomme": False, "bonus": catalyseur},
					   {"item": conso, "consomme": True, "bonus": consomme}],
	}


def _mur(slug, nom, icon, anim, magie, niveau, cout_pm, portee, mur, description, **champs) -> dict:
	"""Sort de mur : on vise le SOL. Consommé : +75 % de PV (renfort du moteur) et des
	rounds ; catalyseur : quelques PV."""
	return _sort(slug, nom, icon, anim, magie, niveau, cout_pm, portee, description, cible="soi",
				 catalyseur={"mur_pv": 3 + niveau}, consomme={"mur_duree": 3}, mur=mur, **champs)


def _comp(slug, nom, icon, anim, vocation, niveau, description, effets, **champs) -> dict:
	return {
		"_id": "competence:" + slug, "type": "competence", "nom": nom, "icon": icon,
		"animation": "animation:" + anim, "description": description,
		"vocation": vocation, "niveau": niveau, "mode": "active", **champs, "effets": effets,
	}


def _passive(slug, nom, icon, vocation, niveau, description, effets, **champs) -> dict:
	return {"_id": "competence:" + slug, "type": "competence", "nom": nom, "icon": icon,
			"description": description, "vocation": vocation, "niveau": niveau,
			"mode": "passive", **champs, "effets": effets}


def _defi(slug, nom, icon, anim, niveau, cout_pm, portee, malus, duree, description, effets=None,
		  **champs) -> dict:
	provoc = {"provocation": 1, "provocation_resistible": 1, "duree": duree}
	if malus:
		provoc["provocation_malus"] = malus
	return _comp(slug, nom, icon, anim, "duelliste", niveau, description, {**(effets or {}), **provoc},
				 cout_pm=cout_pm, sensibilite_charge=0, cible="ennemi", jet="cc", portee=portee,
				 **champs)


MURS = [
	_mur("mur_de_lianes", "Mur de lianes", "🌿", "capa_nature_buff", "Nature", 2, 18, 5,
		 {"forme": "barre", "cases": 3, "pv": "20+{Vol/4}", "pa": 1, "duree": "12+{Vol/25}",
		  "ajoure": True, "craint_feu": True},
		 "Le lierre monte d'un trait, comme il montait, dit-on, au thyrse de Dionysos. On voit "
		 "au travers, on n'y passe pas — mais une torche en vient vite à bout."),
	_mur("mur_de_pierre", "Mur de pierre", "🧱", "capa_roc", "Élémentaire", 3, 24, 5,
		 {"forme": "barre", "cases": 3, "pv": "30+{Int/3}", "pa": 6, "duree": "14+{Int/20}"},
		 "Amphion bâtit les murs de Thèbes en jouant de la lyre : les pierres venaient seules se "
		 "ranger. Celles du mage obéissent au geste et ferment le passage, au regard comme aux "
		 "griffes."),
	_mur("mur_d_ossements", "Mur d'ossements", "🦴", "capa_levee_morts", "Nécromancie", 4, 28, 5,
		 {"forme": "barre", "cases": 3, "pv": "25+{Vol/3}", "pa": 3, "duree": "12+{Vol/25}",
		  "ajoure": True, "riposte": "1D6"},
		 "Des os sans nom se dressent et s'imbriquent comme aux parois des catacombes. Entre les "
		 "côtes on aperçoit l'autre côté ; qui frappe l'ossuaire se fait griffer."),
	_mur("mur_de_force", "Mur de force", "🔷", "capa_bouclier", "Bataille", 5, 34, 6,
		 {"forme": "barre", "cases": 5, "pv": "30+{Int/3}", "pa": 4, "duree": "12+{Int/20}"},
		 "Une paroi d'air durci que les Chaires enseignent comme une figure de géométrie. La "
		 "lumière s'y brouille, les traits s'y brisent."),
	_mur("mur_de_glace", "Mur de glace", "🧊", "capa_givre", "Élémentaire", 6, 42, 6,
		 {"forme": "barre", "cases": 5, "pv": "30+{Int/3}", "pa": 3, "duree": "12+{Int/20}",
		  "craint_feu": True, "contact": {"buffs": {"Ag": -10}, "duree": 2}},
		 "Le souffle du Niflheim fige l'air en un rempart laiteux. Qui le frappe y laisse la "
		 "chaleur de ses membres ; le feu, lui, le ronge deux fois plus vite."),
	_mur("haie_d_aubepine", "Haie d'aubépine", "🌳", "capa_nature_buff", "Nature", 6, 40, 6,
		 {"forme": "barre", "cases": 5, "pv": "35+{Vol/3}", "pa": 2, "duree": "14+{Vol/25}",
		  "ajoure": True, "craint_feu": True, "riposte": "1D8"},
		 "Autour du château de la dormeuse, les épines ne s'ouvraient qu'à celui qu'elles "
		 "attendaient. Celle-ci n'attend personne, et se défend."),
	_mur("voile_du_temple", "Voile du Temple", "⛪", "capa_lumiere_zone", "Sainte", 6, 42, 5,
		 {"forme": "barre", "cases": 3, "pv": "30+{Vol/3}", "pa": 3, "duree": "12+{Vol/25}",
		  "ajoure": True, "passe_allies": True},
		 "Un voile de lumière tombe entre le sacré et le reste. Vos compagnons le franchissent "
		 "comme une tenture ; les bêtes s'y heurtent comme à la pierre."),
	_mur("grille_de_dite", "Grille de Dité", "🔥", "capa_portail_infernal", "Démonologie", 7, 50, 6,
		 {"forme": "barre", "cases": 5, "pv": "40+{Vol/3}", "pa": 6, "duree": "12+{Vol/20}",
		  "ajoure": True, "riposte": "1D10"},
		 "Dante vit les murailles de Dité rougies comme du fer au sortir du feu. Le démoniste n'en "
		 "appelle qu'une grille : on voit au travers, on se brûle à la secouer."),
	_mur("muraille_cyclopeenne", "Muraille cyclopéenne", "🏰", "capa_roc", "Élémentaire", 9, 65, 6,
		 {"forme": "barre", "cases": 7, "pv": "50+{Int/2}", "pa": 10, "duree": "18+{Int/20}"},
		 "On disait des remparts de Tirynthe que seuls les Cyclopes avaient pu en lever les blocs. "
		 "Le mage prend son temps ; ce qu'il pose, peu de choses le renversent.",
		 incantation=3),
	_mur("prison_de_viviane", "Prison de Viviane", "🌀", "capa_illusion_zone", "Illusoire", 9, 68, 6,
		 {"forme": "anneau", "cases": 8, "pv": "35+{Int/3}", "pa": 3, "duree": 12},
		 "Viviane enferma Merlin dans une tour d'air, en tournant neuf fois autour de lui. Le mur "
		 "se referme sur la case désignée : ce qui s'y trouve n'en sort qu'en le brisant."),
]

SORTS_MONSTRE = [
	_sort("mauvais_oeil", "Mauvais œil", "🧿", "capa_marque", "Démonologie", 3, 20, 6,
		  "Un regard de travers, et plus rien ne réussit : la griffe glisse, la mâchoire claque "
		  "dans le vide. Des amulettes de verre bleu en gardaient les marins.",
		  effets={"buffs": {"Ch": "-6-{Vol/8}", "Vol": -6}, "duree": 3},
		  catalyseur={"buffs": {"Ch": -2}}, consomme={"duree": 1}),
	_sort("malediction_du_tombeau", "Malédiction du tombeau", "⚱️", "capa_tombeau", "Nécromancie", 4,
		  24, 6,
		  "Au seuil des mastabas, des formules promettaient malheur à qui troublait le mort. Le "
		  "mage les lit à voix haute : la chance de la cible l'abandonne.",
		  effets={"buffs": {"Ch": "-8-{Vol/7}", "F": -5}, "duree": 4},
		  catalyseur={"buffs": {"Ch": -3}}, consomme={"duree": 1}),
	_sort("toile_d_arachne", "Toile d'Arachné", "🕸️", "capa_lien", "Nature", 4, 26, 6,
		  "La tisserande changée en araignée ne cessa jamais son ouvrage. Ses fils se tendent "
		  "autour de la cible et engluent tout ce qui s'y débat, sans blesser.",
		  zone=CERCLE_1, effets={"buffs": {"V": -3, "Ag": -6}, "duree": "2+{Vol/40}"},
		  catalyseur={"buffs": {"Ag": -3}}, consomme={"duree": 1}),
	_sort("corps_embrase", "Corps embrasé", "🔥", "capa_explosion_feu", "Élémentaire", 5, 34, 1,
		  "Le mage prend au feu ce que le feu prend au bois. Un instant torche vivante, il embrase "
		  "tout ce qui le serrait de trop près, et les braises restent.",
		  zone={"forme": "carre", "origine": "lanceur", "rayon": 1},
		  effets={"degats": "2D6+{Int/8}", "regen_pv": -4, "duree": 3},
		  catalyseur={"degats": "2"}, consomme={"degats": "1D6"}),
	_sort("interdit_de_guerison", "Interdit de guérison", "🚫", "capa_ombre", "Nécromancie", 6, 36, 6,
		  "Le mort n'a que faire des onguents. Autour de la cible, les chairs oublient comment se "
		  "refermer : soins et régénération n'y rendent plus qu'une part.",
		  zone=CERCLE_1, effets={"anti_soin": 60, "duree": "3+{Vol/30}"},
		  catalyseur={"buffs": {"R": -3}}, consomme={"duree": 1}),
	_sort("haleine_du_sepulcre", "Haleine du sépulcre", "💨", "capa_cone_decharge", "Nécromancie", 7,
		  46, 3,
		  "L'air d'un caveau resté clos mille ans, soufflé d'un coup. Il glace les os, et la magie "
		  "de ceux qui le respirent s'écoule avec leur souffle.",
		  zone={"forme": "cone", "origine": "lanceur", "orientation": "cible", "decalage": 1,
				"longueur": 3, "angle": 90},
		  effets={"degats": "2D8+{Vol/10}", "regen_pm": -6, "duree": 3},
		  catalyseur={"degats": "2"}, consomme={"degats": "1D6"}),
]

DEFIS = [
	_defi("defi_du_duelliste", "Défi", "🤺", "capa_rage", 0, 8, "2+{Cha/30}", 0, 2,
		  "Pointe levée, menton haut : un seul adversaire, ici, maintenant. Les plus placides "
		  "haussent l'échine et passent ; les autres viennent."),
	_defi("quolibet", "Quolibet", "😏", "capa_chant", 1, 10, "3+{Cha/30}", 5, 2,
		  "Un mot sur sa démarche, un autre sur sa mère. La bête n'entend pas les paroles, "
		  "mais le ton ne trompe personne."),
	_defi("soufflet", "Soufflet", "🧤", "capa_poing", 3, 15, 1, 10, 3,
		  "Le gant claque sur le museau. Ce n'est pas la douleur qui rend fou, c'est l'affront.",
		  {"degats": "1D6"}),
	_defi("regard_de_defi", "Regard de défi", "👁️", "capa_marque", 4, 18, "4+{Cha/25}", 15,
		  "2+{Cha/40}",
		  "Pas un mot, pas un geste : seulement ce regard qui ne se baisse pas. À vingt pas, "
		  "la bête comprend qu'on l'attend."),
	_defi("premier_sang", "Premier sang", "🩸", "capa_saignee", 5, 21, 1, 15, 3,
		  "Dans les duels d'honneur, la première goutte suffisait à vider la querelle. Ici, elle "
		  "l'ouvre : la plaie coule, et la bête veut la rendre.",
		  {"degats": "1D8", "regen_pv": -3}, arme={"mode": "cac"}),
	_defi("raillerie_cinglante", "Raillerie cinglante", "🎭", "capa_chant", 7, 33, "4+{Cha/30}", 20,
		  "2+{Cha/40}",
		  "Une seule réplique, assez large pour toute une meute. Chacun croit qu'on parle de lui.",
		  zone=CERCLE_1),
	_defi("descends_te_battre", "« Descends te battre ! »", "🪶", "capa_vent", 8, 33, "7+{Cha/30}", 25,
		  2,
		  "Fuir vers le ciel n'est pas une parade. L'insulte monte plus vite que les ailes, et "
		  "la bête redescend la faire ravaler.",
		  {"abattre": 1}),
	_defi("duel_judiciaire", "Duel judiciaire", "⚖️", "capa_garde", 9, 37, "4+{Cha/30}", 30, 3,
		  "Quand les témoins manquaient, on s'en remettait aux lames et l'on bannissait du champ "
		  "charmes et sortilèges. La cible se bat, et ne fait que cela.",
		  {"silence": 1}),
	_defi("duel_a_outrance", "Duel à outrance", "☠️", "capa_rage", 10, 46, "5+{Cha/30}", 40,
		  "3+{Cha/40}",
		  "Les bardes ont chanté les trois jours de Cúchulainn au gué. Le maître bretteur "
		  "trace la même ligne au sol : un seul la repassera.",
		  {"buffs_lanceur": {"Ag": "6+{Cha/10}", "Vol": 6}}),
]

AUTRES = [
	_comp("barricade", "Barricade", "🪵", "capa_coup_lourd", "forestier", 4,
		  "Deux troncs, des branches croisées, trois coups de talon : l'abri du coureur des bois "
		  "ne paie pas de mine, mais il faut le contourner ou le mettre en pièces.", {},
		  cout_pm=18, cible="soi", portee=1,
		  mur={"forme": "barre", "cases": 2, "pv": 25, "pa": 3, "duree": 14, "ajoure": True,
			   "craint_feu": True}),
	_comp("pavois_plante", "Pavois planté", "🛡️", "capa_garde", "guerrier", 5,
		  "Le grand bouclier fiché en terre, calé d'une béquille. Derrière, on souffle ; devant, "
		  "on s'use les griffes.", {},
		  cout_pm=21, cible="soi", portee=1, arme={"mode": "bouclier"},
		  mur={"forme": "barre", "cases": 1, "pv": "25+{R/3}", "pa": 8, "duree": 12}),
	_comp("plaie_ouverte", "Plaie ouverte", "🩹", "capa_saignee", "assassin", 4,
		  "La lame ressort en tournant. Ni salive de bête ni sortilège ne refermeront tout à fait "
		  "ce qu'elle a ouvert.",
		  {"degats": "1D8", "anti_soin": 50, "duree": 3},
		  cout_pm=18, cible="ennemi", jet="cc", portee=1, arme={"mode": "cac"}),
	_comp("fer_cauterisant", "Fer cautérisant", "🔥", "capa_impact_brulure", "repurgateur", 5,
		  "Le fer rouge scelle la chair au lieu de la guérir. Ce qui se régénérait ne se "
		  "régénère plus.",
		  {"degats": "1D8+2", "anti_soin": 50, "regen_pv": -4, "duree": 3},
		  cout_pm=23, cible="ennemi", jet="cc", portee=1, arme={"mode": "cac"}),
	_comp("etreinte_de_l_ours", "Étreinte de l'ours", "🐻", "capa_poing", "barbare", 5,
		  "Il jette ses bras autour de la bête et serre. Tant que l'un des deux tient, aucun ne "
		  "bouge.",
		  {"degats": "2D6+{F/10}", "lutte": 1, "duree": "2+{F/40}"},
		  cout_pm=21, cible="ennemi", jet="cc", portee=1),
	_comp("echo", "Écho", "🔁", "capa_chant", "menestrel", 8,
		  "Punie de n'avoir plus de voix que celle des autres, la nymphe rendait chaque mot. Le "
		  "ménestrel rend à la bête la dernière chose qu'elle lui a lancée.",
		  {"echo": 1},
		  cout_pm=33, cible="ennemi", jet="magique", portee=6,
		  arme={"mode": "cac", "tags": ["instrument"]}),
	_passive("fureur_du_blesse", "Fureur du blessé", "🩸", "barbare", 6,
			 "L'ours blessé est le plus dangereux. Quand la vie s'en va, ses coups redoublent.",
			 {"fureur": {"F": 10, "Ag": 6}}),
	_passive("lame_venimeuse", "Lame venimeuse", "🗡️", "assassin", 6,
			 "Un filet d'aconit au creux de la gouttière, renouvelé chaque soir. Chaque coup porté "
			 "laisse un peu de poison.",
			 {"venin_arme": 4}, arme={"mode": "cac"}),
	_passive("vengeance_du_paladin", "Vengeance", "⚖️", "paladin", 7,
			 "Qui met un des siens à terre répond aussitôt de son geste : la lumière frappe avant "
			 "même que le paladin ait levé son arme.",
			 {"vengeance": 3}),
]

SORTS = MURS + SORTS_MONSTRE
COMPETENCES = DEFIS + AUTRES
RENOMMEE, NOUVEAU_NOM = "competence:defi", "Cri de défi"


def _erreurs_contenu(base: dict) -> list:
	"""Chaque doc passe par le moteur RÉEL : une clé d'effet inventée y disparaîtrait."""
	erreurs = []
	for doc in SORTS:
		norm = normaliser_sort(doc)
		if not norm or not capacite_utilisable_combat(norm):
			erreurs.append(f"{doc['_id']} : le moteur ne saurait pas le lancer")
		for bloc in [doc["effets"]] + [c["bonus"] for c in doc["composants"]]:
			lu = _bonus_dict(bloc)
			erreurs += [f"{doc['_id']} : effet `{k}` perdu à la normalisation"
						for k in bloc if not lu.get(k) and k not in (lu.get("formules") or {})]
		erreurs += [f"{doc['_id']} : composant {c['item']} absent du dump"
					for c in doc["composants"] if c["item"] not in base]
	for doc in COMPETENCES:
		erreurs += check.verifier_competence(doc, doc["_id"], niveaux=None)
	erreurs += [f"{d['_id']} : animation {d['animation']} absente du dump"
				for d in SORTS + COMPETENCES if d.get("animation") and d["animation"] not in base]
	nos_ids = {d["_id"] for d in SORTS + COMPETENCES} | {RENOMMEE}
	for doc in COMPETENCES:
		erreurs += [f"{doc['_id']} : nom « {doc['nom']} » déjà porté par {autre['_id']}"
					for autre in base.values()
					if autre["_id"].startswith("competence:") and autre["_id"] not in nos_ids
					and autre.get("vocation") == doc["vocation"] and autre.get("nom") == doc["nom"]]
	return erreurs


def construire(base: dict) -> tuple:
	"""`(docs, erreurs)` : sorts et compétences neufs, grimoires + recettes, renommage."""
	neufs, erreurs = [], _erreurs_contenu(base)
	for doc in SORTS + COMPETENCES:
		existant = base.get(doc["_id"])
		if existant is None:
			neufs.append(doc)
		elif not deja_importe(doc, existant):
			erreurs.append(f"{doc['_id']} : `_id` déjà pris par un doc différent")
	nos_slugs = {s["_id"][len("sort:"):] for s in SORTS}
	grim_docs, _lignes, grim_erreurs = grimoires.grimoires_manquants(
		base, [d for d in neufs if d["type"] == "sort"])
	grim_docs = [d for d in grim_docs if d["_id"].split(":", 1)[1][len("grimoire_"):] in nos_slugs]
	erreurs += [e for e in grim_erreurs if any(f"grimoire_{s}" in e for s in nos_slugs)
				or "aucune recette" in e]
	defi = base.get(RENOMMEE)
	if defi and defi.get("nom") != NOUVEAU_NOM:
		defi = copy.deepcopy(defi)
		defi.pop("_rev", None)
		neufs.append(dict(defi, nom=NOUVEAU_NOM))
	return neufs + grim_docs, erreurs


def main(argv=None) -> int:
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser(description=__doc__)
	ap.add_argument("--dump", default=None)
	ap.add_argument("--sortie", default=SORTIE)
	args = ap.parse_args(argv)
	base = {d["_id"]: d for d in json.load(open(args.dump or dernier_dump(), encoding="utf-8"))["docs"]
			if isinstance(d, dict) and d.get("_id")}
	docs, erreurs = construire(base)
	if erreurs:
		print(f"REFUS — {len(erreurs)} erreur(s), rien n'est écrit :")
		for e in erreurs:
			print("  · " + e)
		return 1
	with open(args.sortie, "w", encoding="utf-8", newline="\n") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
		f.write("\n")
	compte = lambda t: sum(1 for d in docs if d.get("type") == t)  # noqa: E731
	print(f"{len(docs)} doc(s) écrits dans {os.path.relpath(args.sortie, RACINE)} — "
		  f"{compte('sort')} sort(s), {compte('competence')} compétence(s), "
		  f"{compte('item')} grimoire(s), {compte('recette')} recette(s).")
	return 0


if __name__ == "__main__":
	sys.exit(main())
