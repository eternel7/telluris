#!/usr/bin/env python
# dev/gen_musiques_enfer.py
# Musiques de l'Enfer (sous la forteresse de l'Hekla) : `musique` + `musique_volume` sur les
# docs `lieu:*` de l'Enfer (jouée par /play, `utils/musique.musique_de_page`) et sur les docs
# `donjon:combat_*` de ses gardiens (jouée en boucle par /combat, `donjon.musique_du_donjon`).
#
# Un morceau par CERCLE pour l'exploration, deux morceaux réservés aux combats (le passage au
# combat s'entend). Choisis sur leur nom et le thème du lieu : ⚠️ PAS écoutés, volumes NON
# mesurés (même défaut prudent pour tous) — à régler à l'oreille.
#
# Le doc part ENTIER depuis le dump (PUT complet de `admin_import_bulk`), seulement s'il change.
#
# Usage : python dev/gen_musiques_enfer.py
# Sortie (à coller dans /admin → Import en masse) : jsons/musiques_enfer_a_importer.json

import glob
import json
import os

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = "jsons/musiques_enfer_a_importer.json"
SONS = os.path.join(RACINE, "templates", "resources", "sounds")

# Volume commun : morceaux mastérisés, a priori plus forts que les ambiances de grotte (0,45).
VOLUME = 0.4

# Exploration — fichier → lieux (par cercle, du vestibule au Cocyte).
LIEUX = {
	# Vestibule et Achéron : l'entrée.
	"fato_shadow_-_welcome_to_the_hell.ogg": ["haut_enfer", "rive_de_l_acheron"],
	# Cercles de l'incontinence : vent, fange, festin, avarice, Styx.
	"Zander Noriega - Black Drought.mp3": [
		"corniches_du_vent", "fange_de_la_gourmandise", "salle_du_festin", "porte_du_festin",
		"arene_de_l_avarice", "passerelles_du_styx"],
	# Cité de Dité : remparts, Furies, tombeaux des hérétiques.
	"Chapel of Hate v0_8.mp3": [
		"portes_de_dite", "tour_des_furies", "champ_des_tombeaux", "porte_des_tombeaux"],
	# Violence et Malebolge : sang, forêt, désert de feu, fosses et ponts.
	"fato_shadow_-_blood_moon.ogg": [
		"rive_du_phlegethon", "foret_des_suicides", "desert_de_feu",
		"fosse_de_poix", "fosse_des_serpents", "ponts_des_flammes"],
	# Neuvième cercle : le puits des Géants et le Cocyte.
	"The 9th Circle V2.mp3": ["bord_du_puits_des_geants", "puits_des_geants", "coeur_du_cocyte"],
}

# Combats — fichier → donjons (cercles supérieurs / bas-enfer).
COMBATS = {
	"demonium.mp3": [
		"combat_de_charon", "combat_de_minos", "combat_de_ciacco", "combat_de_plutus",
		"combat_de_phlegyas"],
	"demon lord.mp3": [
		"combat_des_furies", "combat_de_geryon", "combat_de_malacoda", "combat_d_antee"],
}


def _dump_le_plus_recent() -> str:
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("ERREUR : aucun jsons/telluris-dump-*.json — exporter la base d'abord.")
	return dumps[-1]


def cibles() -> dict:
	"""_id → fichier, toutes tables confondues ; un _id cité deux fois est une erreur."""
	out = {}
	for prefixe, table in (("lieu:", LIEUX), ("donjon:", COMBATS)):
		for fichier, slugs in table.items():
			for slug in slugs:
				_id = prefixe + slug
				if _id in out:
					raise SystemExit(f"ERREUR : {_id} cité deux fois.")
				out[_id] = fichier
	return out


def generer(docs: list) -> list:
	par_id = {d["_id"]: d for d in docs}
	sortie = []
	for _id, fichier in cibles().items():
		if not os.path.isfile(os.path.join(SONS, fichier)):
			raise SystemExit(f"ERREUR : fichier absent de la sonothèque : {fichier}")
		doc = par_id.get(_id)
		if doc is None:
			raise SystemExit(f"ERREUR : {_id} absent du dump.")
		if doc.get("musique") == fichier and doc.get("musique_volume") == VOLUME:
			continue
		neuf = {k: v for k, v in doc.items() if k != "_rev"}
		neuf["musique"] = fichier
		neuf["musique_volume"] = VOLUME
		sortie.append(neuf)
	return sortie


def main():
	chemin = _dump_le_plus_recent()
	with open(chemin, encoding="utf-8") as f:
		data = json.load(f)
	docs = data["docs"] if isinstance(data, dict) else data
	sortie = generer(docs)
	with open(os.path.join(RACINE, SORTIE), "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent=1)
	print(f"{len(sortie)} docs -> {SORTIE} (dump : {os.path.basename(chemin)})")


if __name__ == "__main__":
	main()
