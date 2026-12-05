"""Zones d'influence de l'ISLANDE et de REYKJAVIK (Auteur, 05/12/2026, questionnaire).

    python dev/gen_zones_islande.py [--dump jsons/telluris-dump-*.json]

Sortie : jsons/zones_islande_a_importer.json (carte d'import de /admin) — `lieu:islande` et
`lieu:reykjavik` relus du dump (PUT complet : leurs autres clés survivent), avec :
  · les PLACEMENTS ajoutés à `zone_influences` (ceux déjà posés restent, un placement identique
    n'est pas reposé : régénération idempotente) ;
  · les EXCLUSIONS des espèces par défaut étrangères à l'Islande (`exclusions`, sans `zones` :
    toutes les zones du lieu) ;
  · les DRAGONS et grands volants (lore : « l'Islande regorge de dragons et de grands monstres
    volants ») en contenu PROPRE des placements de volcan, glacier et montagne.

Cases lues sur templates/resources/maps/islande.webp (79×53) et towns/reykjavík_capital.webp
(88×48), 16 px par case.

⚠️ Les terrains de Reykjavik se créent dans l'éditeur (Auteur, 05/12) : seuls `zone_influences` et
`exclusions` changent, le reste du doc (`cells`, `nav`…) est celui du dump — relancer sur le dump
le PLUS RÉCENT juste avant d'importer, sinon l'import (PUT complet) ramène la grille à l'état lu.

"""

import argparse
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "zones_islande_a_importer.json")
ISLANDE, REYKJAVIK = "lieu:islande", "lieu:reykjavik"

DRAGONS_VOLCAN = ["espece:petit_dragon", "espece:dragnard", "espece:wyvern", "espece:dragon"]
DRAGONS_HAUTS = ["espece:petit_dragon", "espece:wyvern", "espece:griffon"]


def rect(zone, x_min, y_min, x_max, y_max, rencontres=None):
	"""Placement rectangulaire couvrant les cases x_min..x_max-1, y_min..y_max-1 (même forme que
	l'éditeur : centre, taille, bbox)."""
	w, h = x_max - x_min, y_max - y_min
	p = {"x": x_min + w / 2, "y": y_min + h / 2, "w": w, "h": h, "rot": 0, "forme": "rectangle",
		 "zone": zone, "bbox": {"x_min": x_min, "x_max": x_max, "y_min": y_min, "y_max": y_max}}
	if rencontres:
		p["rencontres"] = list(rencontres)
	return p


def ellipse(zone, x_min, y_min, x_max, y_max):
	p = rect(zone, x_min, y_min, x_max, y_max)
	p["forme"] = "ellipse"
	return p


# ── Islande (79×53) : l'île s'étend de x 17 à 70, y 12 à 42 ; le Groenland en haut à gauche ──
ZONES_ISLANDE = [
	# Mer froide autour de l'île
	rect("zone:mer_froide", 0, 17, 16, 31),           # à l'ouest (le serpent de mer), Groenland exclu
	rect("zone:mer_froide", 26, 4, 48, 11),            # au nord, Groenland exclu
	rect("zone:mer_froide", 70, 12, 79, 40),           # à l'est (le serpent de mer)
	rect("zone:mer_froide", 30, 42, 66, 48),           # au sud
	# Fjords : nord-ouest, nord (Akureyri), est
	rect("zone:fjord", 18, 14, 25, 27),
	rect("zone:fjord", 34, 16, 40, 22),
	rect("zone:fjord", 63, 18, 69, 30),
	# Falaises des caps
	rect("zone:falaise_cotiere", 17, 26, 21, 30),
	rect("zone:falaise_cotiere", 44, 39, 52, 42),
	# Sources chaudes : à l'est de Reykjavik, et au pied des volcans
	rect("zone:source_thermale", 35, 36, 40, 40),
	rect("zone:source_thermale", 53, 35, 58, 38),
	# Eaux douces et tourbières
	rect("zone:riviere", 53, 18, 56, 28),              # le fleuve qui descend du glacier vers le nord
	rect("zone:riviere", 41, 33, 44, 40),              # vers la côte sud
	rect("zone:cascade", 52, 26, 55, 29),
	rect("zone:tourbiere", 37, 38, 43, 41),            # basses terres du sud
	rect("zone:tourbiere", 25, 30, 30, 33),            # basses terres de l'ouest
]
# Dragons : contenu propre des volcans et glaciers DÉJÀ posés (lus dans le dump, cf. `dragons`).
DRAGONS_PAR_ZONE_ISLANDE = {"zone:volcan": DRAGONS_VOLCAN, "zone:glacier": DRAGONS_HAUTS}

# ── Reykjavik (88×48) : la cité au centre, la baie au nord, l'Esja derrière, la péninsule de lave
# au sud-ouest, les prés et l'étang à l'est ──
ZONES_REYKJAVIK = [
	# Ville (jeu de capitale, comme Lutècia)
	ellipse("zone::coeur_capitale", 44, 21, 62, 31),
	ellipse("zone::quartier_marchand_ville", 30, 18, 46, 25),   # le port
	rect("zone::remparts_capitale", 42, 35, 62, 38),             # enceinte sud
	rect("zone::remparts_capitale", 60, 24, 64, 34),             # enceinte est, au bord de l'étang
	ellipse("zone::faubourg_ville", 66, 30, 76, 37),             # hors la porte de l'est, passé l'étang
	# Mer froide et grève
	rect("zone:mer_froide", 0, 0, 42, 13),
	rect("zone:mer_froide", 0, 13, 13, 33),
	rect("zone:mer_froide", 17, 38, 43, 43),                     # la baie du sud
	rect("zone:littoral", 13, 14, 30, 21),                       # la pointe d'Örfirisey
	rect("zone:littoral", 24, 25, 32, 31),                       # la côte rocheuse sous l'enceinte ouest
	# Sources chaudes : la péninsule fumante du sud-ouest, et les fumées sous les murs
	rect("zone:source_thermale", 5, 32, 30, 47),
	rect("zone:source_thermale", 46, 38, 60, 42),
	# Lande et tourbière, hors les murs
	rect("zone:lande", 48, 42, 88, 48),
	rect("zone:lande", 62, 37, 75, 42),
	rect("zone:lande", 17, 3, 44, 10),                           # la rive nord de la baie
	rect("zone:tourbiere", 66, 18, 78, 27),                      # autour du petit lac
	# L'Esja et ses pentes
	rect("zone:montagne", 43, 0, 88, 11, DRAGONS_HAUTS),
	rect("zone:contreforts", 74, 11, 88, 30),
]

# ── Exclusions : espèces par défaut étrangères à l'Islande (Auteur, 05/12) ──
EXCLUES = [
	"espece:serpent", "espece:mammouth", "espece:yacks", "espece:antilopes", "espece:wendigo",
	"espece:cu_sidhe", "espece:dullahan", "espece:barghest", "espece:kappa", "espece:ahuizotl",
	"espece:tortues_marines", "espece:kulullu", "espece:lalomena", "espece:fanany",
]


def dernier_dump():
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("ERREUR : aucun jsons/telluris-dump-*.json")
	return dumps[-1]


def _cle(p):
	return (p.get("zone"), p.get("forme"), json.dumps(p.get("bbox"), sort_keys=True))


def ajouter(lieu, placements, exclues, dragons_par_zone=None):
	"""PURE (mute `lieu`). Placements absents ajoutés ; dragons posés en contenu propre des placements
	des zones de `dragons_par_zone` ; exclusions sans `zones` ajoutées si absentes."""
	zi = lieu.setdefault("zone_influences", [])
	deja = {_cle(p) for p in zi}
	for p in placements:
		if _cle(p) not in deja:
			zi.append(dict(p))
	for p in zi:
		ajout = (dragons_par_zone or {}).get(p.get("zone"))
		if ajout:
			p["rencontres"] = list(dict.fromkeys((p.get("rencontres") or []) + ajout))
	excl = lieu.setdefault("exclusions", [])
	presentes = {e.get("espece") for e in excl if not e.get("zones")}
	excl += [{"espece": e} for e in exclues if e not in presentes]
	return lieu


def controler(lieu, par_id):
	"""Erreurs : zone inconnue, placement hors grille, espèce inconnue."""
	fautes = []
	w, h = lieu["dimensions"]["x"], lieu["dimensions"]["y"]
	for p in lieu.get("zone_influences") or []:
		if p["zone"] not in par_id:
			fautes.append(f"{lieu['_id']} : zone inconnue {p['zone']}")
		b = p["bbox"]
		if b["x_min"] < 0 or b["y_min"] < 0 or b["x_max"] > w or b["y_max"] > h:
			fautes.append(f"{lieu['_id']} : {p['zone']} {b} hors de la grille {w}×{h}")
		for e in p.get("rencontres") or []:
			if e not in par_id:
				fautes.append(f"{lieu['_id']} : espèce inconnue {e}")
	for e in lieu.get("exclusions") or []:
		if e.get("espece") and e["espece"] not in par_id:
			fautes.append(f"{lieu['_id']} : exclusion d'une espèce inconnue {e['espece']}")
	return fautes


def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser()
	ap.add_argument("--dump", default=None)
	args = ap.parse_args()
	chemin = args.dump or dernier_dump()
	par_id = {d["_id"]: d for d in json.load(open(chemin, encoding="utf-8"))["docs"] if d.get("_id")}
	print("source : %s" % os.path.relpath(chemin, RACINE))

	sortie, fautes = [], []
	for lid, placements, dragons in ((ISLANDE, ZONES_ISLANDE, DRAGONS_PAR_ZONE_ISLANDE),
									 (REYKJAVIK, ZONES_REYKJAVIK, None)):
		avant = {k: v for k, v in par_id[lid].items() if k != "_rev"}
		apres = ajouter(json.loads(json.dumps(avant)), placements, EXCLUES, dragons)
		fautes += controler(apres, par_id)
		n = len(apres["zone_influences"]) - len(avant.get("zone_influences") or [])
		print(f"  {lid} : +{n} placement(s), {len(apres['exclusions'])} exclusion(s)")
		if apres != avant:
			sortie.append(apres)
	if fautes:
		print("\nERREUR(S) — rien n'est écrit :")
		for f in fautes:
			print("  ✗ " + f)
		return 1
	if not sortie:
		print("Base à jour — aucun fichier écrit.")
		return 0
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print("%d doc(s) → %s" % (len(sortie), os.path.relpath(SORTIE, RACINE)))
	return 0


if __name__ == "__main__":
	sys.exit(main())
