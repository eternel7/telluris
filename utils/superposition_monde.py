"""Superposition des cartes de pays sur le monde (pur) — page /admin/cartes-monde.

But : CONSTATER que les cartes de pays, posées ensemble, refont le monde (recouvrements,
trous). Chaque image est placée en projection équirectangulaire par ses bornes (lon, lat) :

  · source `reperes` : ajustement aux moindres carrés des repères géographiques de la carte
    (`dev/georeferencement_cartes.REPERES` : nom → ((lon, lat), (x, y) en cases)), lon → x et
    lat → y séparément ; l'image couvre les cases [0, dimensions.x] × [0, dimensions.y].
    `rms` = écart moyen des repères à l'ajustement, en cases (déformation du dessin) ;
  · source `cadre` : à défaut, le cadre écrit dans les prompts des cartes
    (`docs/prompts_cartes_*.md`, colonne « Cadre », ex. « 10°S–8°N · 95–120°E »).

Écartées : vues d'ensemble (`sous_categorie` continent / monde), cartes sans image, sans
repères exploitables ni cadre lisible (l'Antarctique : « le pôle Sud au centre »).

FONDS (`FONDS`, `fonds_du_monde`) : continents, océans et monde, dessinés SOUS les cartes de
pays. Mêmes deux sources ; leur cadre écrit est ici (les prompts disent « tout le continent »).
Les océans n'ont pas de lieu : liste lue ici, image cherchée dans le dossier des cartes.
"""

import math
import re

SOUS_CATEGORIES_ECARTEES = ("continent", "monde")


def _cadre(lon_min, lon_max, lat_min, lat_max):
	return {"lon_min": lon_min, "lon_max": lon_max, "lat_min": lat_min, "lat_max": lat_max}


# slug → (fichier, libellé, (colonnes, rangées) à 16 px la case, cadre écrit approximatif).
# Cadre lu à l'œil sur l'image (29/11/2026) ; au-delà de l'antiméridien la longitude continue.
FONDS = {
	"world": ("world.webp", "Monde", (88, 48), _cadre(-180, 180, -72, 85)),
	"afrique": ("afrique.jpg", "Afrique", (86, 48), _cadre(-45, 85, -40, 42)),
	"europe": ("europe.png", "Europe", (88, 48), _cadre(-30, 60, 34, 72)),
	"asie": ("asie.webp", "Asie", (86, 48), _cadre(25, 170, -5, 78)),
	"oceanie": ("oceanie.webp", "Océanie", (86, 48), _cadre(90, 250, -50, 25)),
	"amerique_du_nord": ("amerique_du_nord.webp", "Amérique du Nord", (86, 48), _cadre(-175, -15, 5, 83)),
	"amerique_du_sud": ("amerique_du_sud.webp", "Amérique du Sud", (86, 48), _cadre(-110, -20, -58, 15)),
	"atlantique_nord": ("atlantique_nord.webp", "Atlantique Nord", (86, 48), _cadre(-95, 5, 15, 70)),
	"atlantique_sud": ("atlantique_sud.webp", "Atlantique Sud", (86, 48), _cadre(-55, 25, -45, 10)),
	"ocean_indien": ("ocean_indien.webp", "Océan Indien", (86, 48), _cadre(30, 125, -45, 25)),
	"pacifique_nord": ("pacifique_nord.webp", "Pacifique Nord", (86, 48), _cadre(120, 250, 10, 62)),
	"pacifique_sud": ("pacifique_sud.webp", "Pacifique Sud", (86, 48), _cadre(110, 295, -55, 5)),
	"detroit_de_bering": ("detroit_de_bering.webp", "Détroit de Béring", (86, 48), _cadre(-178, -160, 62, 69)),
}

_LIGNE_CADRE = re.compile(r"^\|\s*\w+\s*\|\s*`(\w+)`\s*\|\s*([^|]*)\|", re.M)
_BORNE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:°\s*([NSEO]))?")


def _partie(texte, positif, negatif):
	"""« 47–34°S » → (-47, -34) trié ; l'hémisphère absent reprend le dernier écrit."""
	bornes = _BORNE.findall(texte)
	if len(bornes) != 2:
		return None
	defaut = next((h for _, h in reversed(bornes) if h), "")
	if defaut not in (positif, negatif, ""):
		return None
	valeurs = []
	for nombre, hemi in bornes:
		hemi = hemi or defaut
		if hemi not in (positif, negatif):
			if float(nombre.replace(",", ".")) != 0:
				return None
			hemi = positif
		v = float(nombre.replace(",", "."))
		valeurs.append(-v if hemi == negatif else v)
	return tuple(sorted(valeurs))


def lire_cadre(texte):
	"""« 35,5–42,5°N · 26–45°E » → {lon_min, lon_max, lat_min, lat_max} ; None si illisible."""
	if "·" not in texte:
		return None
	lat_txt, lon_txt = (p.strip() for p in texte.split("·", 1))
	lat = _partie(lat_txt, "N", "S")
	lon = _partie(lon_txt, "E", "O")
	if not lat or not lon or lat[0] == lat[1] or lon[0] == lon[1]:
		return None
	return {"lon_min": lon[0], "lon_max": lon[1], "lat_min": lat[0], "lat_max": lat[1]}


def lire_cadres(textes):
	"""Tableaux « | # | Fichier | Cadre | … » des docs de prompts → {slug: bornes}."""
	cadres = {}
	for texte in textes:
		for slug, cadre in _LIGNE_CADRE.findall(texte):
			bornes = lire_cadre(cadre.strip())
			if bornes:
				cadres[slug] = bornes
	return cadres


def _droite(points):
	"""Moindres carrés v = a + b·u ; None si les u ne varient pas."""
	n = len(points)
	mu = sum(u for u, _ in points) / n
	mv = sum(v for _, v in points) / n
	suu = sum((u - mu) ** 2 for u, _ in points)
	if suu <= 1e-9:
		return None
	b = sum((u - mu) * (v - mv) for u, v in points) / suu
	return mv - b * mu, b


def ajuster_reperes(reperes, largeur, hauteur):
	"""Repères {nom: ((lon, lat), (x, y))} → bornes de l'image + `rms` (cases) ; None si
	moins de deux repères, ou ajustement incohérent (x doit croître vers l'est, y vers le sud)."""
	valeurs = list((reperes or {}).values())
	if len(valeurs) < 2:
		return None
	fx = _droite([(lon, x) for (lon, _), (x, _) in valeurs])
	fy = _droite([(lat, y) for (_, lat), (_, y) in valeurs])
	if not fx or not fy or fx[1] <= 0 or fy[1] >= 0:
		return None
	(ax, bx), (ay, by) = fx, fy
	ecarts = [
		(ax + bx * lon - x) ** 2 + (ay + by * lat - y) ** 2
		for (lon, lat), (x, y) in valeurs
	]
	return {
		"lon_min": (0 - ax) / bx,
		"lon_max": (largeur - ax) / bx,
		"lat_max": (0 - ay) / by,
		"lat_min": (hauteur - ay) / by,
		"rms": round(math.sqrt(sum(ecarts) / len(ecarts)), 2),
	}


def cartes_du_monde(lieux, reperes, cadres, image_existe):
	"""Lieux de catégorie pays → (cartes posées, cartes écartées).

	Posées : {id, label, image, source, lon_min, lon_max, lat_min, lat_max, rms?, cadre?},
	de la plus GRANDE à la plus petite (les détaillées dessinées par-dessus). `cadre` = le
	cadre des prompts quand la carte est calée sur ses repères (comparaison).
	Écartées : {id, label, raison}."""
	posees, ecartees = [], []
	for lieu in lieux:
		if lieu.get("categorie") != "pays":
			continue
		lid = lieu.get("_id", "")
		slug = lid.split(":", 1)[-1]
		label = lieu.get("label") or slug
		if lieu.get("sous_categorie") in SOUS_CATEGORIES_ECARTEES:
			if slug not in FONDS:
				ecartees.append({"id": lid, "label": label, "raison": "vue d'ensemble"})
			continue
		image = lieu.get("image")
		if not image or not image_existe(image):
			ecartees.append({"id": lid, "label": label, "raison": "image absente"})
			continue
		dims = lieu.get("dimensions") or {}
		cadre = cadres.get(slug)
		bornes = None
		if dims.get("x") and dims.get("y"):
			bornes = ajuster_reperes(reperes.get(lid), dims["x"], dims["y"])
		if bornes:
			entree = dict(bornes, source="reperes")
			if cadre:
				entree["cadre"] = dict(cadre)
		elif cadre:
			entree = dict(cadre, source="cadre")
		else:
			ecartees.append({"id": lid, "label": label, "raison": "ni repères ni cadre lisible"})
			continue
		entree.update(id=lid, label=label, image=image)
		posees.append(entree)
	_par_aire(posees)
	ecartees.sort(key=lambda c: c["label"])
	return posees, ecartees


def _par_aire(cartes):
	cartes.sort(key=lambda c: -(c["lon_max"] - c["lon_min"]) * (c["lat_max"] - c["lat_min"]))


def fonds_du_monde(reperes, image_existe, fonds=None):
	"""`FONDS` → entrées au format des cartes posées (repères, sinon cadre écrit), de la plus
	grande à la plus petite ; une image absente est omise."""
	sortie = []
	for slug, (image, label, (cols, rows), cadre) in (fonds or FONDS).items():
		if not image_existe(image):
			continue
		bornes = ajuster_reperes(reperes.get("lieu:" + slug), cols, rows)
		if bornes:
			entree = dict(bornes, source="reperes", cadre=dict(cadre))
		else:
			entree = dict(cadre, source="cadre")
		entree.update(id="lieu:" + slug, label=label, image=image)
		sortie.append(entree)
	_par_aire(sortie)
	return sortie
