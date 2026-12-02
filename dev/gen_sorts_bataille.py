#!/usr/bin/env python
"""Sorts de BATAILLE : combler les niveaux creux de l'école (2, 3, 5, 6, 9) et l'aligner sur l'Élémentaire."""
# dev/gen_sorts_bataille.py
#
# POURQUOI. Au dump du 02/12/2026 l'école de Bataille (mage, templier) avait 32 sorts, AUCUN au
# niveau 2, un seul aux niveaux 3 et 6, deux aux niveaux 5 et 9 — et presque que des projectiles
# et des explosions « arcaniques ». L'Élémentaire venait d'être portée à 42 (gen_sorts_elementaires).
# Les 10 sorts ci-dessous portent la Bataille à 42, trois sorts au moins par niveau de 1 à 10, et
# donnent à l'école ce que font les Templiers : garder une porte, tenir une muraille, couvrir un
# compagnon, faire taire ce qui sort d'un portail. Mythes adaptés (règles de telluris-lore) :
# Rome (Ancile), Lyon (Lug), Reykjavik (Gleipnir, Kvasir), la Grèce (Stentor, Dioscures).
#
# CALIBRAGE. PM, dés et formules repris des sorts de Bataille au même niveau (médiane des PM
# relue dans le dump au lancement, imprimée pour contrôle). La Bataille lit l'Int, comme ses
# sorts existants. Garde-fous de contenu (gen_sorts_caracteristiques) : un buff par formule
# ≤ {Car/3}, une durée ≤ 6 à 80, jamais de V par formule.
#
# MÉCANIQUES — toutes du moteur actuel, une par sort ou presque :
#   · état `silence` (Rune d'interdit) et `deroute` (Cri de Stentor) : l'état n'était porté que
#     par l'Illusoire ; `famille: "envoutement"` comme tout sort d'état, `sans_esprit` y échappe ;
#   · SAUT d'un ALLIÉ (Rappel à la muraille) : la Bataille n'avait que le saut sur soi ;
#   · zone PERSISTANTE (offensif + `zone` + `maintien`, dérivée) : Herse de force, un mur en
#     travers de l'axe (rectangle 1 × 5 ancré sur la cible) ;
#   · LIGNE (Salve des chaires, Lance de Lug) ;
#   · `drain_pm` + `drain_max` (Coupe de Kvasir) ;
#   · LIEN DE VIE MAINTENU sur un allié (Pacte des Dioscures), renforts `maintien_reduction` ;
#   · entrave (Chaîne de Gleipnir) et soutien (Ancile).
#
# Règle de contenu (telluris-magie) : un composant consommé ET un catalyseur, le catalyseur plus
# faible ; catalyseur placé AVANT le consommé. Composants = ceux que l'école emploie déjà.
#
# Chaque sort sort avec son GRIMOIRE UNIQUE et sa RECETTE de scriptorium (`utils/grimoires.py`).
#
# IDEMPOTENT : un doc déjà en base (ou dans un autre import) à l'identique n'est pas réémis ; un
# `_id` pris par un doc différent fait REFUSER tout le lot (l'import est un PUT complet).
#
# Usage : python dev/gen_sorts_bataille.py [--dump chemin] [--sortie chemin]
# Sortie : jsons/sorts_bataille_a_importer.json (📥 Importer depuis /admin)

import argparse
import glob
import json
import os
import statistics
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
DOSSIER_JSONS = os.path.join(RACINE, "jsons")
SORTIE = os.path.join(DOSSIER_JSONS, "sorts_bataille_a_importer.json")

from utils import grimoires  # noqa: E402
from utils.sorts import FAMILLE_ENVOUTEMENT  # noqa: E402

ECOLE = "Bataille"

# Composants — tous déjà employés par des sorts de Bataille en base (vérifié au lancement).
CRISTAL = "item:Cristal_canalisation"
POUDRE = "item:poudre_alchimique"
ENCENS = "item:encens"
PIERRE = "item:Pierre_a_aiguiser"
SEL = "item:Sel"
MIROIR = "item:Poudre_de_miroir"
PLUMES = "item:plumes"
PLUME_OIE = "item:Plume_d_oie"


def _sort(slug, nom, icon, animation, niveau, cout_pm, cible, portee, effets, catalyseur, consomme,
		  description, **champs) -> dict:
	"""Doc `sort:*` de l'école. `catalyseur` / `consomme` = (item, bonus) ; catalyseur EN TÊTE."""
	doc = {
		"_id": "sort:" + slug,
		"type": "sort",
		"nom": nom,
		"icon": icon,
		"animation": animation,
		"description": description,
		"magie": ECOLE,
		"niveau": niveau,
		"cout_pm": cout_pm,
		"cible": cible,
		"portee": portee,
	}
	if cible == "ennemi":
		doc["jet"] = "magique"
	doc.update(champs)
	doc["effets"] = effets
	doc["composants"] = [
		{"item": catalyseur[0], "consomme": False, "bonus": catalyseur[1]},
		{"item": consomme[0], "consomme": True, "bonus": consomme[1]},
	]
	return doc


SORTS = [
	# ── Niveau 1 ────────────────────────────────────────────────────────────────────────
	_sort("ancile", "Ancile", "🛡️", "animation:capa_bouclier", 1, 10, "allie", 4,
		  {"buffs": {"R": 8}, "esquive": 5, "duree": "2+{Int/20}"},
		  (CRISTAL, {"buffs": {"R": 3}}), (ENCENS, {"duree": 2}),
		  "À Rome, on raconte qu'un bouclier tomba du ciel aux pieds du roi Numa, et qu'il en fit "
		  "forger onze copies pour que nul voleur ne sache lequel était le vrai. Le mage en lève un "
		  "douzième, fait d'air dur, devant un compagnon."),
	# ── Niveau 2 ────────────────────────────────────────────────────────────────────────
	_sort("rune_d_interdit", "Rune d'interdit", "🚫", "animation:capa_marque", 2, 14, "ennemi", 5,
		  {"silence": 1, "degats_pm": "1D6", "duree": 2},
		  (CRISTAL, {"degats_pm": "1"}), (POUDRE, {"degats_pm": "1D6"}),
		  "Les Templiers gravent cette rune sur les chaires qui surplombent les portails : quand une "
		  "créature en sort en marmonnant, le mage la lui marque au front. Le mana se fige dans sa "
		  "gorge, et ce qu'il en reste s'écoule par la plaie.",
		  famille=FAMILLE_ENVOUTEMENT),
	_sort("chaine_de_gleipnir", "Chaîne de Gleipnir", "⛓️", "animation:capa_lien", 2, 12, "ennemi", 6,
		  {"buffs": {"V": -2, "Ag": -10}, "duree": 2},
		  (SEL, {"buffs": {"Ag": -3}}), (MIROIR, {"duree": 1}),
		  "Les skaldes de Reykjavik disent que les nains forgèrent un lien plus fin qu'un ruban, fait "
		  "du bruit des pas d'un chat et des racines des montagnes, et que le grand loup lui-même ne "
		  "put le rompre. Le mage en noue un brin autour des jambes de l'ennemi."),
	_sort("rappel_a_la_muraille", "Rappel à la muraille", "↩️", "animation:capa_saut", 2, 12, "allie", 5,
		  {"saut": 4},
		  (PLUME_OIE, {"saut": 1}), (PLUMES, {"saut": 2}),
		  "« À la muraille ! » Le vieux cri des Templiers de garde rappelait derrière le rempart "
		  "ceux qui s'étaient trop avancés. Le mage le lance, et le compagnon désigné se retrouve "
		  "arraché à la mêlée, quelques pas plus loin, là où on l'attend."),
	# ── Niveau 3 ────────────────────────────────────────────────────────────────────────
	_sort("herse_de_force", "Herse de force", "🚧", "animation:capa_arcane", 3, 22, "ennemi", 6,
		  {"degats": "1D8", "buffs": {"V": -1}, "duree": 1},
		  (PIERRE, {"degats": "1"}), (SEL, {"degats": "1D4"}),
		  "Une grille de lumière tombe en travers du passage, comme la herse d'une porte de temple. "
		  "Elle reste baissée tant que le mage la tient, et ce qui veut la franchir y laisse de sa "
		  "chair.",
		  zone={"forme": "rectangle", "origine": "cible", "orientation": "cible", "longueur": 1,
				"largeur": 5, "decalage": 0}, maintien=3),
	_sort("salve_des_chaires", "Salve des chaires", "🎯", "animation:capa_impact_etincelles", 3, 20, "ennemi", 7,
		  {"degats": "2D6+{Int/10}"},
		  (CRISTAL, {"degats": "1"}), (POUDRE, {"degats": "1D6"}),
		  "Du haut des chaires, les magiciens d'un temple tirent en file sur ce qui déborde du "
		  "portail. Le mage en a appris la cadence : une volée de traits arcaniques file droit "
		  "devant lui et transperce tout ce qui se tient sur la ligne.",
		  zone={"forme": "ligne", "longueur": 7}),
	# ── Niveau 5 ────────────────────────────────────────────────────────────────────────
	_sort("coupe_de_kvasir", "Coupe de Kvasir", "🍯", "animation:capa_drain", 5, 26, "ennemi", 6,
		  {"degats": "2D6+{Int/12}", "drain_pm": 50, "drain_max": 15},
		  (CRISTAL, {"degats": "1"}), (POUDRE, {"degats": "1D6"}),
		  "On dit dans le Nord qu'un sage nommé Kvasir fut saigné, et que de son sang mêlé de miel "
		  "naquit l'hydromel qui rend poète. Le mage frappe de même : ce que perd l'ennemi lui "
		  "revient en mana, comme une gorgée tirée de la coupe."),
	# ── Niveau 6 ────────────────────────────────────────────────────────────────────────
	_sort("cri_de_stentor", "Cri de Stentor", "📣", "animation:capa_cone_decharge", 6, 36, "ennemi", 4,
		  {"deroute": 1, "duree": 2},
		  (CRISTAL, {"buffs": {"Vol": -5}}), (ENCENS, {"duree": 1}),
		  "Les Grecs parlent d'un héraut nommé Stentor, dont la voix portait autant que celle de "
		  "cinquante hommes. Le mage gonfle la sienne de mana : devant lui, ce qui l'entend tourne "
		  "les talons et fuit.",
		  famille=FAMILLE_ENVOUTEMENT,
		  zone={"forme": "cone", "origine": "lanceur", "orientation": "cible", "longueur": 3,
				"decalage": 1, "angle": 90}),
	_sort("lance_de_lug", "Lance de Lug", "🔱", "animation:capa_foudre", 6, 34, "ennemi", 8,
		  {"degats": "3D8+{Int/12}"},
		  (CRISTAL, {"degats": "2"}), (POUDRE, {"degats": "1D8"}),
		  "Lyon porte encore le nom de Lug, et ses anciens disent que sa lance ne manquait jamais "
		  "sa cible et revenait seule à sa main. Le mage en jette l'image : un trait de feu blanc "
		  "qui ne s'arrête pas au premier corps.",
		  zone={"forme": "ligne", "longueur": 8}),
	# ── Niveau 9 ────────────────────────────────────────────────────────────────────────
	_sort("pacte_des_dioscures", "Pacte des Dioscures", "♊", "animation:capa_lien", 9, 55, "allie", 4,
		  {"lien_vie": {"part": 50, "reduction": 25}, "buffs": {"R": "{Int/4}"}},
		  (CRISTAL, {"maintien_reduction": 1}), (ENCENS, {"maintien_reduction": 2}),
		  "Des deux jumeaux, disent les Grecs, l'un était mortel et l'autre non ; quand le premier "
		  "tomba, le second partagea avec lui ce qu'il avait. Tant que le mage tient le pacte, il "
		  "prend sur lui la moitié de chaque coup porté à son compagnon, et la peau de celui-ci "
		  "se durcit.",
		  maintien=5),
]


def tous_les_sorts() -> list:
	return sorted(SORTS, key=lambda d: (d["niveau"], d["_id"]))


def dernier_dump() -> str:
	dumps = sorted(glob.glob(os.path.join(DOSSIER_JSONS, "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("Aucun telluris-dump-*.json dans jsons/ — passez --dump.")
	return dumps[-1]


def docs_des_autres_imports() -> dict:
	"""Docs des `jsons/*_a_importer.json`, par `_id` — HORS la sortie de ce script."""
	out = {}
	for chemin in sorted(glob.glob(os.path.join(DOSSIER_JSONS, "*_a_importer.json"))):
		if os.path.basename(chemin) == os.path.basename(SORTIE):
			continue
		try:
			contenu = json.load(open(chemin, encoding="utf-8"))
		except (json.JSONDecodeError, OSError):
			continue
		for doc in (contenu if isinstance(contenu, list) else [contenu]):
			if isinstance(doc, dict) and doc.get("_id"):
				out.setdefault(doc["_id"], doc)
	return out


def deja_importe(genere: dict, existant: dict) -> bool:
	"""Chaque champ produit se retrouve à l'identique (la base peut ENRICHIR un doc importé)."""
	return all((existant or {}).get(k) == v for k, v in (genere or {}).items())


def controles(base: dict, sorts: list) -> list:
	"""Gardes de contenu relues dans le dump : école pratiquée, composants déjà employés."""
	erreurs = []
	ecoles = {v.get("magie") for v in (base.get("rules:vocations") or {}).get("value") or []}
	if ECOLE not in ecoles:
		erreurs.append(f"école « {ECOLE} » pratiquée par aucune vocation")
	employes = {c.get("item") for d in base.values() if d.get("type") == "sort" and d.get("magie") == ECOLE
				for c in d.get("composants") or []}
	for s in sorts:
		for c in s["composants"]:
			if c["item"] not in base:
				erreurs.append(f"{s['_id']} : {c['item']} absent du dump")
			elif c["item"] not in employes:
				erreurs.append(f"{s['_id']} : {c['item']} n'est le composant d'aucun sort {ECOLE}")
		if s.get("animation") and s["animation"] not in base:
			erreurs.append(f"{s['_id']} : {s['animation']} absente du dump")
	return erreurs


def construire(base: dict, autres: dict | None = None) -> tuple:
	"""`(docs, lignes, erreurs)` : sorts neufs puis leurs grimoires + recettes."""
	autres = autres or {}
	sorts = tous_les_sorts()
	erreurs = controles(base, sorts)
	lignes = []
	neufs = []
	for doc in sorts:
		for source, existants in (("base", base), ("import", autres)):
			existant = existants.get(doc["_id"])
			if existant is None:
				continue
			if not deja_importe(doc, existant):
				erreurs.append(f"{doc['_id']} : `_id` déjà pris ({source}) par un doc différent")
			break
		else:
			neufs.append(doc)
	grim_docs, grim_lignes, grim_erreurs = grimoires.grimoires_manquants(base, neufs)
	nos_slugs = {d["_id"][len("sort:"):] for d in sorts}
	# Seulement les grimoires de NOS sorts : `grimoires_manquants` rend aussi ceux de tout
	# autre sort orphelin de la base.
	grim_docs = [d for d in grim_docs if d["_id"].split(":", 1)[1][len("grimoire_"):] in nos_slugs]
	erreurs += [e for e in grim_erreurs if any(f"grimoire_{s}" in e for s in nos_slugs)
				or "aucune recette" in e]
	for doc in grim_docs:
		existant = autres.get(doc["_id"])
		if existant is not None and not deja_importe(doc, existant):
			erreurs.append(f"{doc['_id']} : `_id` déjà pris (import) par un doc différent")
	lignes += [l for l in grim_lignes if any(f"grimoire_{s} " in l for s in nos_slugs)]
	return neufs + grim_docs, lignes, erreurs


def repartition(base: dict, sorts: list) -> dict:
	"""Nombre de sorts de l'école par niveau, base + sorts générés (sans doublon d'`_id`)."""
	ids = {d["_id"]: d["niveau"] for d in base.values() if d.get("type") == "sort" and d.get("magie") == ECOLE}
	ids.update({d["_id"]: d["niveau"] for d in sorts})
	out = {}
	for n in ids.values():
		out[n] = out.get(n, 0) + 1
	return dict(sorted(out.items()))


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
	docs, lignes, erreurs = construire(base, docs_des_autres_imports())
	print(f"Dump lu : {_affiche(chemin)}")
	for ligne in lignes:
		print("   " + ligne)
	sorts_gen = [d for d in docs if d["type"] == "sort"]
	print(f"Médiane des PM par niveau ({ECOLE}) / sorts générés :")
	for n in range(11):
		pm = [d["cout_pm"] for d in base.values() if d.get("type") == "sort" and d.get("niveau") == n
			  and d.get("magie") == ECOLE and isinstance(d.get("cout_pm"), int)]
		ici = [f"{d['nom']} {d['cout_pm']}" for d in sorts_gen if d["niveau"] == n]
		print(f"   niv {n:2}  médiane {statistics.median(pm) if pm else '-':>5}  " + " · ".join(ici))
	print("Répartition de l'école après import :", repartition(base, sorts_gen))
	if erreurs:
		print(f"REFUS — {len(erreurs)} erreur(s), rien n'est écrit :")
		for e in erreurs:
			print("  · " + e)
		return 1
	with open(args.sortie, "w", encoding="utf-8", newline="\n") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print(f"{len(docs)} doc(s) écrits dans {_affiche(args.sortie)} — "
		  f"{len(sorts_gen)} sort(s), "
		  f"{sum(1 for d in docs if d['type'] == 'item')} grimoire(s), "
		  f"{sum(1 for d in docs if d['type'] == 'recette')} recette(s).")
	return 0


if __name__ == "__main__":
	sys.exit(main())
