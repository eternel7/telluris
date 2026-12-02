#!/usr/bin/env python
"""États mentaux — 22 sorts Illusoire, 3 chants de ménestrel, tag `sans_esprit` sur 10 espèces."""
# dev/gen_etats_mentaux.py
#
# Mécanique : `sorts.ETATS_MENTAUX`, famille OUVERTE (cf. telluris-magie § États mentaux) :
#   • SOMMEIL     : il dort, les coups subis sont critiques — rompu au premier dégât ;
#   • CHARME      : il passe son tour, fasciné — rompu au premier dégât ;
#   • ENVOÛTEMENT : il change de camp et frappe le monstre le plus proche ;
#   • CONFUSION   : au hasard, il agit, erre ou frappe le plus proche, quel que soit son camp ;
#   • DÉROUTE     : il fuit le lanceur ; acculé, il se bat ;
#   • SILENCE     : il ne lance aucune capacité ;
#   • MIRAGE      : ses coups frappent un double illusoire ;
#   • PÉTRIFICATION (illusoire) : immobile, il frappe ce qui est au contact ;
#   • ATTIRANCE   : il marche vers le lanceur sans frapper ;
#   • OUBLI       : il perd sa cible et marche sur le joueur le plus lointain.
# Décisions de l'Auteur (02/12/2026, trois questionnaires) : un TYPE de sort plutôt qu'une
# liste fermée, dans l'école Illusoire (commune à l'illusionniste et au ménestrel) ; 3 chants
# de ménestrel exigeant un instrument, HORS du compte de parité de gen_competences_1_10 ;
# famille `envoutement` sur chaque doc (excluable par une vocation) ; tag d'espèce
# `sans_esprit` (seule immunité) sur golems, slime, nuée et morts sans conscience.
#
# Règle de contenu (telluris-magie) : un composant consommé ET un catalyseur, le catalyseur
# plus faible ; ici consommé `duree +1` (ou `maintien_reduction`), catalyseur un petit malus
# de caractéristique (clés différentes) ou une réduction moindre. Composants = ceux que
# l'école Illusoire emploie déjà en base.
#
# Chaque sort sort avec son GRIMOIRE UNIQUE et sa RECETTE de scriptorium (`utils/grimoires.py`).
# Espèces : doc du dump RECOPIÉ (sans `_rev`), tag ajouté — l'import est un PUT complet.
#
# IDEMPOTENT : un doc déjà en base à l'identique n'est pas réémis ; un `_id` de sort ou de
# compétence pris par un doc différent fait REFUSER tout le lot.
#
# Usage : python dev/gen_etats_mentaux.py [--dump chemin] [--sortie chemin]
# Sortie : jsons/etats_mentaux_a_importer.json (📥 Importer depuis /admin)

import argparse
import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
DOSSIER_JSONS = os.path.join(RACINE, "jsons")
SORTIE = os.path.join(DOSSIER_JSONS, "etats_mentaux_a_importer.json")

from utils import grimoires  # noqa: E402
from utils.sorts import FAMILLE_ENVOUTEMENT, TAG_SANS_ESPRIT  # noqa: E402

POUDRE = "item:Poudre_de_miroir"
PLUME = "item:Plume_d_oie"
MIROIR = "item:Miroir_de_poche"
CRISTAL = "item:Cristal_canalisation"


def _sort(slug, nom, icon, animation, niveau, cout_pm, portee, effets, consomme, catalyseur,
		  description, **champs) -> dict:
	"""Doc `sort:*` Illusoire offensif à jet magique. Catalyseur AVANT le consommé."""
	return {
		"_id": "sort:" + slug, "type": "sort", "nom": nom, "icon": icon,
		"animation": animation, "description": description,
		"magie": "Illusoire", "niveau": niveau, "cout_pm": cout_pm,
		"cible": "ennemi", "jet": "magique", "portee": portee,
		"famille": FAMILLE_ENVOUTEMENT,
		**champs,
		"effets": effets,
		"composants": [
			{"item": catalyseur[0], "consomme": False, "bonus": catalyseur[1]},
			{"item": consomme[0], "consomme": True, "bonus": consomme[1]},
		],
	}


def _chant(slug, nom, icon, niveau, cout_pm, portee, effets, description, **champs) -> dict:
	"""Compétence ACTIVE de ménestrel : jet magique, instrument en main exigé."""
	return {
		"_id": "competence:" + slug, "type": "competence", "nom": nom, "icon": icon,
		"animation": "animation:capa_chant", "description": description,
		"vocation": "menestrel", "niveau": niveau, "mode": "active",
		"cout_pm": cout_pm, "cible": "ennemi", "jet": "magique",
		"arme": {"mode": "cac", "tags": ["instrument"]}, "famille": FAMILLE_ENVOUTEMENT,
		"portee": portee, **champs, "effets": effets,
	}


DUREE = {"duree": 1}

SORTS = [
	# ── Charme ───────────────────────────────────────────────────────────────────
	_sort("regard_fascinant", "Regard fascinant", "👁️", "animation:capa_illusion", 1, 12, 5,
		  {"charme": 1, "duree": "1+{Int/40}"},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Vol": -3}}),
		  "Un reflet qui danse au fond des yeux, et la bête oublie pourquoi elle est venue. "
		  "Elle reste là, fascinée — jusqu'à ce qu'une lame la rappelle à la douleur."),
	_sort("berceuse_d_hypnos", "Berceuse d'Hypnos", "😴", "animation:capa_illusion_zone", 3, 26, 6,
		  {"charme": 1, "duree": 2},
		  (POUDRE, DUREE), (PLUME, {"buffs": {"Ag": -4}}),
		  "On disait du dieu du sommeil qu'il effleurait les paupières d'une branche trempée "
		  "dans le Léthé. Le mage n'a que des mirages, mais ceux qu'ils touchent autour de la "
		  "cible s'immobilisent — le premier coup les réveille.",
		  zone={"forme": "cercle", "rayon": 1}),
	_sort("melopee_de_morphee", "Mélopée de Morphée", "🌙", "animation:capa_illusion", 6, 30, 6,
		  {"charme": 1, "duree": 1},
		  (POUDRE, {"maintien_reduction": 2}), (PLUME, {"maintien_reduction": 1}),
		  "Morphée, fils du Sommeil, prenait le visage que le dormeur désirait voir. Le mage "
		  "tisse ce rêve et le tient tant qu'il le paie ; qu'on frappe le rêveur, et le rêve "
		  "se déchire.",
		  maintien=6),
	# ── Envoûtement ──────────────────────────────────────────────────────────────
	_sort("murmure_de_discorde", "Murmure de discorde", "🍎", "animation:capa_illusion", 2, 16, 5,
		  {"envoutement": 1, "duree": 1},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Int": -3}}),
		  "Une seule pomme d'or jetée au milieu d'un festin suffit, raconte-t-on, à dresser les "
		  "invités les uns contre les autres. Le murmure fait de même : un instant, la cible "
		  "ne voit plus que des ennemis parmi les siens."),
	_sort("sortilege_de_circe", "Sortilège de Circé", "🐖", "animation:capa_spectre", 5, 38, 6,
		  {"envoutement": 1, "duree": "1+{Int/40}"},
		  (POUDRE, DUREE), (CRISTAL, {"buffs": {"Int": -5}}),
		  "La magicienne de l'île d'Aiaié changeait les marins en bêtes dociles. L'illusionniste "
		  "ne change rien au corps : il retourne l'esprit, et la créature se jette sur ses "
		  "congénères."),
	_sort("lyre_d_orphee", "Lyre d'Orphée", "🎼", "animation:capa_illusion", 9, 60, 6,
		  {"envoutement": 1, "duree": 1},
		  (POUDRE, {"maintien_reduction": 2}), (PLUME, {"maintien_reduction": 1}),
		  "Orphée, dit-on, fit pleurer les gardiens des Enfers et suivre les fauves. Tant que "
		  "le mage tient la mélodie, la bête combat pour lui ; qu'il se taise, et elle se "
		  "souvient de qui elle est.",
		  maintien=9),
	# ── Déroute ──────────────────────────────────────────────────────────────────
	_sort("masque_d_effroi", "Masque d'effroi", "😱", "animation:capa_spectre", 1, 12, 5,
		  {"deroute": 1, "duree": "1+{Int/40}"},
		  (POUDRE, DUREE), (PLUME, {"buffs": {"Vol": -3}}),
		  "Les boucliers d'autrefois portaient la face de la Gorgone pour glacer qui les "
		  "regardait. Le mage en pose l'illusion sur son propre visage : la cible recule, et "
		  "ne se retourne que si on l'accule."),
	_sort("panique_de_pan", "Panique de Pan", "🐐", "animation:capa_illusion_zone", 4, 34, 3,
		  {"deroute": 1, "duree": 2},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Vol": -4}}),
		  "Le cri du dieu des bergers semait, disait-on, une terreur sans cause dans les "
		  "troupeaux comme dans les armées de bêtes. Il éclate devant le mage, et tout ce qui "
		  "l'entend détale.",
		  zone={"forme": "cone", "longueur": 3, "angle": 90, "origine": "lanceur",
				"orientation": "cible", "decalage": 1}),
	_sort("cor_de_la_chasse_sauvage", "Cor de la Chasse sauvage", "📯", "animation:capa_spectre",
		  8, 70, 6,
		  {"deroute": 1, "duree": "2+{Int/40}"},
		  (POUDRE, DUREE), (CRISTAL, {"buffs": {"Vol": -6}}),
		  "Les nuits de tempête, les gens du Nord entendent passer au-dessus des forêts une "
		  "meute fantôme menée au son du cor. Le mage en fait sonner l'écho : autour de la "
		  "cible, les monstres fuient comme du gibier.",
		  zone={"forme": "cercle", "rayon": 2}),
	# ── Sommeil ──────────────────────────────────────────────────────────────────
	_sort("sommeil_d_endymion", "Sommeil d'Endymion", "💤", "animation:capa_illusion", 5, 40, 6,
		  {"sommeil": 1, "duree": 2},
		  (POUDRE, DUREE), (PLUME, {"buffs": {"Ag": -5}}),
		  "Le berger que la Lune aimait fut plongé, dit-on, dans un sommeil sans fin pour garder "
		  "sa jeunesse. Celui-ci ne dure que quelques instants : assez pour que la première lame "
		  "trouve le défaut — et réveille le dormeur."),
	_sort("brume_du_lethe", "Brume du Léthé", "🌫️", "animation:capa_illusion_zone", 10, 90, 6,
		  {"sommeil": 1, "duree": 2},
		  (POUDRE, DUREE), (CRISTAL, {"buffs": {"Ag": -6}}),
		  "Une brume montée du fleuve de l'oubli, que les âmes boivent pour ne plus se souvenir. "
		  "Autour de la cible, les monstres s'affaissent, endormis ; chaque coup en réveille un.",
		  zone={"forme": "cercle", "rayon": 1}),
	# ── Confusion ────────────────────────────────────────────────────────────────
	_sort("voile_de_maya", "Voile de Maya", "❓", "animation:capa_illusion", 3, 24, 6,
		  {"confusion": 1, "duree": 2},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Int": -4}}),
		  "Les sages du Gange enseignent que le monde visible n'est qu'un voile tendu devant le "
		  "vrai. Le mage en épaissit les plis : la cible ne sait plus qui est l'ennemi, ni où "
		  "elle va."),
	_sort("labyrinthe_de_dedale", "Labyrinthe de Dédale", "🌀", "animation:capa_illusion_zone", 7,
		  48, 6, {"confusion": 1, "duree": "2+{Int/40}"},
		  (POUDRE, DUREE), (CRISTAL, {"buffs": {"Int": -5}}),
		  "Le bâtisseur du labyrinthe s'y perdit presque lui-même. Le mage en dresse les murs "
		  "invisibles autour de la cible : les monstres qui s'y trouvent errent, ou frappent le "
		  "premier venu.",
		  zone={"forme": "cercle", "rayon": 1}),
	# ── Silence ──────────────────────────────────────────────────────────────────
	_sort("sceau_d_harpocrate", "Sceau d'Harpocrate", "🤐", "animation:capa_arcane", 2, 14, 6,
		  {"silence": 1, "duree": 2},
		  (POUDRE, DUREE), (PLUME, {"buffs": {"Vol": -3}}),
		  "Le dieu enfant d'Alexandrie, un doigt sur les lèvres, imposait le secret. Le sceau "
		  "ferme la gorge et l'esprit de la cible : ni souffle, ni regard, ni sortilège tant "
		  "qu'il tient."),
	_sort("mutisme_de_philomele", "Mutisme de Philomèle", "🕊️", "animation:capa_illusion_zone", 6,
		  36, 6, {"silence": 1, "duree": 2},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Vol": -5}}),
		  "On avait ôté la parole à Philomèle ; elle tissa son récit au lieu de le dire. Autour "
		  "de la cible, les monstres perdent la leur : ils frappent encore, mais ne lancent plus "
		  "rien.",
		  zone={"forme": "cercle", "rayon": 1}),
	# ── Mirage ───────────────────────────────────────────────────────────────────
	_sort("reflet_de_narcisse", "Reflet de Narcisse", "🪞", "animation:capa_double", 4, 30, 6,
		  {"mirage": 1, "duree": 2},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Ag": -4}}),
		  "Narcisse ne put jamais se détacher de son reflet. La cible, elle, s'acharne sur celui "
		  "de ses adversaires : chacun de ses coups traverse un double qui n'existe pas."),
	# ── Pétrification illusoire ──────────────────────────────────────────────────
	_sort("regard_de_meduse", "Regard de Méduse", "🗿", "animation:capa_spectre", 5, 36, 5,
		  {"petrification": 1, "duree": 2},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Ag": -5}}),
		  "Le mage emprunte un instant les yeux de la Gorgone. Sa chair ne change pas, mais la "
		  "cible se croit de pierre : elle ne fait plus un pas, et ne frappe que ce qui vient à "
		  "elle."),
	_sort("jardin_de_la_gorgone", "Jardin de la Gorgone", "🏛️", "animation:capa_illusion_zone", 8,
		  62, 6, {"petrification": 1, "duree": "2+{Int/40}"},
		  (POUDRE, DUREE), (CRISTAL, {"buffs": {"Ag": -6}}),
		  "On raconte que l'antre de la Gorgone était peuplé de statues qui avaient été des "
		  "voyageurs. Autour de la cible, les monstres se figent dans la même illusion.",
		  zone={"forme": "cercle", "rayon": 1}),
	# ── Attirance ────────────────────────────────────────────────────────────────
	_sort("feu_follet", "Feu follet", "✨", "animation:capa_illusion", 3, 22, 7,
		  {"attirance": 1, "duree": 2},
		  (POUDRE, DUREE), (PLUME, {"buffs": {"Vol": -4}}),
		  "La petite flamme des marais qui égare les voyageurs danse devant les yeux de la "
		  "cible. Elle la suit jusqu'au mage, sans songer à frapper."),
	_sort("ronde_des_fees", "Ronde des fées", "🍄", "animation:capa_illusion_zone", 7, 46, 6,
		  {"attirance": 1, "duree": 2},
		  (POUDRE, DUREE), (CRISTAL, {"buffs": {"Vol": -5}}),
		  "Qui entre dans un cercle de champignons, disent les campagnes, danse jusqu'à l'aube "
		  "sans pouvoir en sortir. Autour de la cible, les monstres entrent dans la ronde et "
		  "viennent au mage.",
		  zone={"forme": "cercle", "rayon": 1}),
	# ── Oubli ────────────────────────────────────────────────────────────────────
	_sort("lotus_des_lotophages", "Lotus des Lotophages", "🪷", "animation:capa_illusion", 2, 14, 6,
		  {"oubli": 1, "duree": 2},
		  (POUDRE, DUREE), (MIROIR, {"buffs": {"Int": -3}}),
		  "Les marins qui goûtaient au lotus oubliaient jusqu'au chemin du retour. La cible "
		  "oublie l'adversaire qui la presse, et s'en va chercher le plus lointain."),
	_sort("prairie_d_asphodeles", "Prairie d'asphodèles", "🌼", "animation:capa_illusion_zone", 6,
		  38, 6, {"oubli": 1, "duree": 2},
		  (POUDRE, DUREE), (PLUME, {"buffs": {"Int": -5}}),
		  "Dans la prairie des ombres, les âmes errent sans plus savoir qui elles furent. Autour "
		  "de la cible, les monstres perdent le fil du combat et se détournent de leurs "
		  "adversaires proches.",
		  zone={"forme": "cercle", "rayon": 1}),
]

CHANTS = [
	_chant("chant_de_la_lorelei", "Chant de la Lorelei", "🧜", 3, 15, 5,
		   {"charme": 1, "duree": "1+{Cha/40}"},
		   "Sur un rocher du Rhin, une voix suffisait à faire oublier aux bateliers les "
		   "écueils. Le ménestrel en reprend l'air ; la bête qui l'écoute se fige — jusqu'au "
		   "premier coup."),
	_chant("charivari", "Charivari", "🥁", 5, 21, 1,
		   {"deroute": 1, "duree": 2},
		   "Casseroles, crécelles et cris : le vacarme des villages chasse ce qui rôde. Autour "
		   "du ménestrel, les monstres au contact s'enfuient.",
		   zone={"forme": "carre", "rayon": 1, "origine": "lanceur"}),
	_chant("air_du_joueur_de_flute", "Air du joueur de flûte", "🪈", 7, 29, 6,
		   {"envoutement": 1, "duree": "1+{Cha/40}"},
		   "À Hamelin, raconte-t-on, un musicien fit sortir les rats de la ville au son de sa "
		   "flûte. L'air du ménestrel mène la bête où il veut : contre les siens."),
]

# Espèces SANS ESPRIT (immunisées) — liste arrêtée par l'Auteur.
SANS_ESPRIT = [
	"espece:golem_de_chair", "espece:golem_de_fer", "espece:golem_de_pierre",
	"espece:slime", "espece:nuee_de_scarabees", "espece:zombie", "espece:squelette",
	"espece:dragon_zombie", "espece:monture_squelette", "espece:gashadokuro",
]


def dernier_dump() -> str:
	dumps = sorted(glob.glob(os.path.join(DOSSIER_JSONS, "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("Aucun telluris-dump-*.json dans jsons/ — passez --dump.")
	return dumps[-1]


def deja_importe(genere: dict, existant: dict) -> bool:
	"""Chaque champ produit se retrouve à l'identique (la base peut ENRICHIR un doc importé)."""
	return all((existant or {}).get(k) == v for k, v in (genere or {}).items())


def especes_taguees(base: dict) -> tuple:
	"""`(docs, erreurs)` : espèces du dump à qui manque le tag, recopiées tag ajouté."""
	docs, erreurs = [], []
	for eid in SANS_ESPRIT:
		esp = base.get(eid)
		if esp is None:
			erreurs.append(f"{eid} : absente du dump")
			continue
		if TAG_SANS_ESPRIT in (esp.get("tags") or []):
			continue
		neuf = copy.deepcopy(esp)
		neuf.pop("_rev", None)
		neuf["tags"] = list(neuf.get("tags") or []) + [TAG_SANS_ESPRIT]
		docs.append(neuf)
	return docs, erreurs


def construire(base: dict) -> tuple:
	"""`(docs, erreurs)` : sorts et chants neufs, grimoires + recettes des sorts, espèces."""
	neufs, erreurs = [], []
	for doc in SORTS + CHANTS:
		existant = base.get(doc["_id"])
		if existant is None:
			neufs.append(doc)
		elif not deja_importe(doc, existant):
			erreurs.append(f"{doc['_id']} : `_id` déjà pris par un doc différent")
	sorts_neufs = [d for d in neufs if d["type"] == "sort"]
	nos_slugs = {s["_id"][len("sort:"):] for s in SORTS}
	grim_docs, _lignes, grim_erreurs = grimoires.grimoires_manquants(base, sorts_neufs)
	grim_docs = [d for d in grim_docs if d["_id"].split(":", 1)[1][len("grimoire_"):] in nos_slugs]
	erreurs += [e for e in grim_erreurs if any(f"grimoire_{s}" in e for s in nos_slugs)
				or "aucune recette" in e]
	esp_docs, esp_erreurs = especes_taguees(base)
	return neufs + grim_docs + esp_docs, erreurs + esp_erreurs


def _affiche(chemin) -> str:
	try:
		return os.path.relpath(chemin, RACINE)
	except ValueError:
		return os.path.abspath(chemin)


def main(argv=None) -> int:
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	ap.add_argument("--dump", default=None)
	ap.add_argument("--sortie", default=SORTIE)
	args = ap.parse_args(argv)
	chemin = args.dump or dernier_dump()
	base = {d["_id"]: d for d in json.load(open(chemin, encoding="utf-8"))["docs"]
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
	compte = lambda t: sum(1 for d in docs if d["type"] == t)  # noqa: E731
	print(f"{len(docs)} doc(s) écrits dans {_affiche(args.sortie)} — {compte('sort')} sort(s), "
		  f"{compte('competence')} compétence(s), {compte('item')} grimoire(s), "
		  f"{compte('recette')} recette(s), {compte('espece')} espèce(s).")
	return 0


if __name__ == "__main__":
	sys.exit(main())
