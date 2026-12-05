"""Butin par défaut (carcasse, ossements, résidu spectral, mue) des espèces qui n'en ont pas : les
13 du bestiaire médiéval (`jsons/bestiaire_medieval_a_importer.json`, 05/12/2026) et 10 espèces
déjà en base restées sans doc `item:<slug>`. Sans lui, `combat._ensure_loot_item` crée au premier
butin des « Restes de … » au poids de REPLI (plafonné à 25 kg).

Les carcasses au-delà du seuil de découpe passent par `gen_carcasses_parties.generer`, FILTRÉ
sur ces seules espèces (CLAUDE.md §18 : delta de la demande seul) → UN fichier :
`jsons/carcasses_bestiaire_medieval_a_importer.json`. Un butin déjà en base n'est jamais recréé.

    python dev/gen_carcasses_bestiaire_medieval.py [--dump jsons/telluris-dump-….json] [--sortie …]
"""

import argparse
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gen_carcasses_parties as parties  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "carcasses_bestiaire_medieval_a_importer.json")
# Espèces neuves pas encore importées : lues ici tant qu'elles manquent au dump.
ESPECES_NEUVES = os.path.join(RACINE, "jsons", "bestiaire_medieval_a_importer.json")

# Formes de butin (mêmes libellés que `gen_monstres_legendes._butin`).
FORMES = {
	"carcasse": ("Carcasse", "carcasse", "🥩"),
	"ossements": ("Ossements", "ossements", "🦴"),
	"residu": ("Résidu spectral", "residu_spectral", "👻"),
	"mue": ("Mue", "mue", "🐍"),
}

# slug → (forme, poids [min, max] ou fixe en kg pour UN individu, rareté).
BUTINS = {
	# Bestiaire médiéval
	"bonnacon": ("carcasse", [400, 900], "commun"),
	"blemmye": ("carcasse", [60, 100], "commun"),
	"cynocephale": ("carcasse", [60, 100], "commun"),
	"hircocerf": ("carcasse", [60, 120], "commun"),
	# Serpent : sous le seuil, jamais découpé (le profil quadrupède lui donnerait des pattes).
	"hydrus": ("carcasse", [30, 70], "commun"),
	"ichneumon": ("carcasse", [2, 5], "commun"),
	"leucrocotta": ("carcasse", [150, 250], "peu_commun"),
	"monoceros": ("carcasse", [400, 700], "peu_commun"),
	"monopode": ("carcasse", [50, 90], "commun"),
	"parandrus": ("carcasse", [300, 600], "peu_commun"),
	"pard": ("carcasse", [50, 90], "commun"),
	"agneau_vegetal_de_tartarie": ("carcasse", [3, 6], "peu_commun"),
	"eale": ("carcasse", [400, 800], "commun"),
	# Espèces déjà en base sans butin
	"aicha_kandicha": ("residu", 3.0, "peu_commun"),
	"ammit": ("carcasse", [900, 1500], "rare"),
	"ane": ("carcasse", [150, 250], "commun"),
	"mulet": ("carcasse", [250, 400], "commun"),
	"sanglier_apprivoise": ("carcasse", [60, 130], "commun"),
	# Serpent du chaos, comme Échidna : il laisse sa mue, jamais son corps.
	"apep": ("mue", [40, 60], "rare"),
	"besien": ("carcasse", [5, 10], "peu_commun"),
	"boukhnoun": ("carcasse", [50, 90], "peu_commun"),
	"fils_de_sobek": ("carcasse", [500, 1000], "rare"),
	"serpopard": ("carcasse", [80, 150], "peu_commun"),
}


# Butins créés à la volée par `combat._build_loot_item` (« Restes de Ifrit ») : renommés selon
# leur `sous_categorie`, repris du dump (PUT complet : les autres clés restent).
A_RENOMMER = ("ghul_des_sables", "ifrit", "jann", "marid", "silat")
TITRE_PAR_SC = {"ossements": ("Ossements", "🦴"), "residu_spectral": ("Résidu spectral", "👻"),
				"debris_anime": ("Débris", "🪨")}


def renommes(par_id: dict) -> list:
	"""Docs `item:` d'`A_RENOMMER` au libellé de leur famille ; déjà à jour ⇒ écarté."""
	sortie = []
	for slug in A_RENOMMER:
		item, espece = par_id.get(f"item:{slug}"), par_id.get(f"espece:{slug}")
		if not item or not espece or item.get("sous_categorie") not in TITRE_PAR_SC:
			continue
		titre, icon = TITRE_PAR_SC[item["sous_categorie"]]
		nom = nom_court(espece, slug)
		de = parties.de_ou_d(nom)
		neuf = {k: v for k, v in item.items() if k != "_rev"}
		neuf.update({"nom": f"{titre} {de}{nom}", "icon": icon,
					 "description": f"Dépouille {de}{nom} récupérée à l'issue du combat."})
		if any(neuf[k] != item.get(k) for k in ("nom", "icon", "description")):
			sortie.append(neuf)
	return sortie


def nom_court(espece: dict, slug: str) -> str:
	"""« Ammit, la Dévoreuse » → « Ammit » : l'épithète ne se répète pas sur chaque morceau."""
	return (espece.get("nom") or slug).split(",")[0].strip()


def butin_doc(slug: str, espece: dict) -> dict:
	forme, poids, rarete = BUTINS[slug]
	titre, sc, icon = FORMES[forme]
	nom = nom_court(espece, slug)
	de = parties.de_ou_d(nom)
	return {"_id": f"item:{slug}", "type": "item", "nom": f"{titre} {de}{nom}", "sous_categorie": sc,
			"icon": icon, "rarete": rarete, "categorie": "composant", "slots": [],
			"poids": list(poids) if isinstance(poids, list) else poids,
			"description": f"Dépouille {de}{nom} récupérée à l'issue du combat.",
			"source_espece": f"espece:{slug}", "loot_defaut": True}


def construire(dump_docs: list, especes_neuves: list) -> tuple[list, list]:
	"""(docs à importer, avertissements)."""
	par_id = {d["_id"]: d for d in dump_docs if isinstance(d, dict) and d.get("_id")}
	for e in especes_neuves:
		par_id.setdefault(e["_id"], e)
	avert, neufs = [], []
	for slug in BUTINS:
		espece = par_id.get(f"espece:{slug}")
		if not espece:
			avert.append(f"espece:{slug} introuvable")
		elif f"item:{slug}" in par_id:
			avert.append(f"item:{slug} déjà en base : gardé")
		else:
			neufs.append(butin_doc(slug, espece))
			# Copie au nom court, pour les seuls libellés des portions (jamais écrite).
			par_id[espece["_id"]] = {**espece, "nom": nom_court(espece, slug)}
	slugs = [d["_id"][len("item:"):] for d in neufs]
	base = list(par_id.values()) + neufs
	sortie, _, ignorees, orphelins, _ = parties.generer(base, filtres=slugs)
	avert += [f"ignorée : {i}" for i in ignorees]
	avert += [f"orphelin : {o}" for o in orphelins]
	ids = {d["_id"] for d in sortie}
	sortie += [d for d in neufs if d["_id"] not in ids]
	collisions = [d["_id"] for d in sortie if d["_id"] in par_id and not d.get("portion_de")
				  and d["_id"] not in {n["_id"] for n in neufs}]
	avert += [f"collision : {c}" for c in collisions]
	sortie += renommes(par_id)
	return sorted(sortie, key=lambda d: d["_id"]), avert


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("--dump", default=None)
	ap.add_argument("--sortie", default=SORTIE)
	a = ap.parse_args()
	dump = a.dump or sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		docs = json.load(f)["docs"]
	neuves = []
	if os.path.exists(ESPECES_NEUVES):
		with open(ESPECES_NEUVES, encoding="utf-8") as f:
			neuves = [d for d in json.load(f) if d.get("type") == "espece"]
	sortie, avert = construire(docs, neuves)
	for m in avert:
		print("⚠️", m)
	if not sortie:
		print("Rien à importer.")
		return
	with open(a.sortie, "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=2)
	print(f"{len(sortie)} docs → {os.path.relpath(a.sortie, RACINE)}")


if __name__ == "__main__":
	main()
