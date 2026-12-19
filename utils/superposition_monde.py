"""Superposition des cartes de pays sur le monde (pur) — page /admin/cartes-monde.

But : CONSTATER que les cartes de pays, posées ensemble, refont le monde (recouvrements,
trous). Chaque image est placée en projection équirectangulaire par ses bornes (lon, lat) :

  · source `reperes` : ajustement aux moindres carrés des repères géographiques de la carte
    (nom → ((lon, lat), (x, y) en cases)), lon → x et lat → y séparément ; l'image couvre les
    cases [0, colonnes] × [0, rangées]. `rms` = écart moyen des repères à l'ajustement, en
    cases (déformation du dessin) ;
  · source `cadre` : à défaut, le cadre écrit dans les prompts des cartes
    (`docs/prompts_cartes_*.md`, colonne « Cadre », ex. « 10°S–8°N · 95–120°E »).

REPÈRES : doc `georef:<slug>` en base (`{type: "georef", reperes: [{nom, lon, lat, x, y}]}`),
écrit par le panneau d'édition de la page ; une carte SANS doc prend ceux de
`dev/georeferencement_cartes.REPERES` (amorce — les générateurs de grilles lisent toujours le
fichier, la base ne vaut que pour cette page). `fusionner_reperes`.

Écartées : vues d'ensemble (`sous_categorie` continent / monde), cartes sans image, sans
repères exploitables ni cadre lisible (l'Antarctique : « le pôle Sud au centre »).

FONDS (`FONDS`, `fonds_du_monde`) : continents, océans et monde, dessinés SOUS les cartes de
pays. Mêmes deux sources ; leur cadre écrit est ici (les prompts disent « tout le continent »).
Les océans n'ont pas de lieu : liste lue ici, image cherchée dans le dossier des cartes.

MASQUE : `masque_cells` — une chaîne par rangée, « 0 » là où la case vaut 0 (inaccessible),
« 1 » ailleurs ; sur une carte de pays, la mer est à 1 (fermée par les murs `nav`) et reste visible.

VOIES DU MONDE : `donnees_voies` — grilles des cartes de pays, connexions et traversées projetées
pour `templates/scripts/voies_monde.js` (outil 🛤️ de la page, `dev/verifier_voies_monde.py`).
"""

import math
import re

SOUS_CATEGORIES_ECARTEES = ("continent", "monde")
PREFIXE_GEOREF = "georef:"
NOM_MAX = 80


def _cadre(lon_min, lon_max, lat_min, lat_max):
	return {"lon_min": lon_min, "lon_max": lon_max, "lat_min": lat_min, "lat_max": lat_max}


# slug → (fichier, libellé, (colonnes, rangées) à 16 px la case, cadre écrit approximatif).
# Cadre lu à l'œil sur l'image (29/11/2026) ; au-delà de l'antiméridien la longitude continue.
FONDS = {
	"world": ("world.webp", "Monde", (88, 48), _cadre(-180, 180, -72, 85)),
	"afrique": ("afrique.webp", "Afrique", (86, 48), _cadre(-45, 85, -40, 42)),
	"europe": ("europe.webp", "Europe", (88, 48), _cadre(-30, 60, 34, 72)),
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


# ── Cadres écrits ───────────────────────────────────────────────────────────────────────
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


# ── Ajustement ──────────────────────────────────────────────────────────────────────────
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


# ── Repères en base ─────────────────────────────────────────────────────────────────────
def reperes_de_liste(liste):
	"""[{nom, lon, lat, x, y}] → {nom: ((lon, lat), (x, y))}."""
	return {r["nom"]: ((r["lon"], r["lat"]), (r["x"], r["y"])) for r in liste or []}


def liste_de_reperes(reperes):
	"""{nom: ((lon, lat), (x, y))} → [{nom, lon, lat, x, y}] (format du doc et du client)."""
	return [
		{"nom": nom, "lon": lon, "lat": lat, "x": round(x, 3), "y": round(y, 3)}
		for nom, ((lon, lat), (x, y)) in (reperes or {}).items()
	]


def fusionner_reperes(fichier, docs):
	"""Repères du fichier (`lieu:<slug>` → repères) recouverts carte par carte par les docs
	`georef:<slug>`. → (repères par `lieu:<slug>`, méta {origine: base|fichier, rev})."""
	reperes = {lid: dict(r) for lid, r in (fichier or {}).items()}
	meta = {lid: {"origine": "fichier", "rev": None} for lid in reperes}
	for doc in docs or []:
		did = doc.get("_id", "")
		if not did.startswith(PREFIXE_GEOREF):
			continue
		lid = "lieu:" + did[len(PREFIXE_GEOREF):]
		reperes[lid] = reperes_de_liste(doc.get("reperes"))
		meta[lid] = {"origine": "base", "rev": doc.get("_rev")}
	return reperes, meta


def _nombre(v):
	if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
		raise ValueError
	return float(v)


def valider_reperes(liste, cols, rows):
	"""Repères saisis → (liste normalisée, None) ou (None, message). Nom non vide et unique
	(borné à `NOM_MAX`), lon ∈ [−360, 360] (la longitude continue au-delà de l'antiméridien),
	lat ∈ [−90, 90], case dans l'image ; liste vide permise (la carte retombe sur son cadre)."""
	if not isinstance(liste, list):
		return None, "Liste de repères attendue."
	sortie, noms = [], set()
	for i, r in enumerate(liste, 1):
		if not isinstance(r, dict):
			return None, f"Repère {i} : objet attendu."
		nom = str(r.get("nom") or "").strip()[:NOM_MAX]
		if not nom:
			return None, f"Repère {i} : nom manquant."
		if nom in noms:
			return None, f"Repère « {nom} » en double."
		noms.add(nom)
		try:
			lon, lat, x, y = (_nombre(r.get(k)) for k in ("lon", "lat", "x", "y"))
		except ValueError:
			return None, f"Repère « {nom} » : lon, lat, x et y doivent être des nombres."
		if not -360 <= lon <= 360 or not -90 <= lat <= 90:
			return None, f"Repère « {nom} » : longitude ou latitude hors bornes."
		if not 0 <= x <= cols or not 0 <= y <= rows:
			return None, f"Repère « {nom} » : case hors de l'image ({cols}×{rows})."
		sortie.append({"nom": nom, "lon": lon, "lat": lat, "x": round(x, 3), "y": round(y, 3)})
	return sortie, None


# ── Masque ──────────────────────────────────────────────────────────────────────────────
def masque_cells(cells):
	"""Grille → une chaîne par rangée, « 0 » pour une case à 0, « 1 » sinon ; None sans grille
	ou sans aucune case à 0 (rien à masquer)."""
	if not isinstance(cells, list) or not cells:
		return None
	lignes = ["".join("0" if v in (0, "0") else "1" for v in rangee) for rangee in cells]
	return lignes if any("0" in l for l in lignes) else None


# ── Cartes et fonds ─────────────────────────────────────────────────────────────────────
def _entree(lid, label, image, cols, rows, reperes, cadre, meta):
	"""Entrée posée (bornes par repères, sinon cadre) ou None. Porte de quoi éditer ses repères."""
	bornes = ajuster_reperes(reperes, cols, rows) if cols and rows else None
	if bornes:
		entree = dict(bornes, source="reperes")
		if cadre:
			entree["cadre"] = dict(cadre)
	elif cadre:
		entree = dict(cadre, source="cadre")
	else:
		return None
	entree.update(
		id=lid, slug=lid.split(":", 1)[-1], label=label, image=image, cols=cols, rows=rows,
		reperes=liste_de_reperes(reperes),
		origine=(meta or {}).get("origine"), rev=(meta or {}).get("rev"),
	)
	return entree


def _par_aire(cartes):
	cartes.sort(key=lambda c: -(c["lon_max"] - c["lon_min"]) * (c["lat_max"] - c["lat_min"]))


def cartes_du_monde(lieux, reperes, cadres, image_existe, meta=None):
	"""Lieux de catégorie pays → (cartes posées, cartes écartées).

	Posées : {id, slug, label, image, source, lon_min, lon_max, lat_min, lat_max, rms?, cadre?,
	cols, rows, reperes, origine, rev, masque?}, de la plus GRANDE à la plus petite (les
	détaillées dessinées par-dessus). `cadre` = le cadre écrit quand la carte est calée sur
	ses repères (comparaison). Écartées : {id, label, raison}."""
	meta = meta or {}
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
		entree = _entree(lid, label, image, dims.get("x"), dims.get("y"),
			reperes.get(lid), cadres.get(slug), meta.get(lid))
		if not entree:
			ecartees.append({"id": lid, "label": label, "raison": "ni repères ni cadre lisible"})
			continue
		masque = masque_cells(lieu.get("cells"))
		if masque:
			entree["masque"] = masque
		entree["lieu"] = True
		posees.append(entree)
	_par_aire(posees)
	ecartees.sort(key=lambda c: c["label"])
	return posees, ecartees


def fonds_du_monde(reperes, image_existe, fonds=None, meta=None, lieux_existants=()):
	"""`FONDS` → entrées au format des cartes posées (repères, sinon cadre écrit), de la plus
	grande à la plus petite ; une image absente est omise. `lieu` : un doc `lieu:<slug>` existe
	(`lieux_existants`) — l'éditeur de cartes peut l'ouvrir (les océans n'en ont pas encore)."""
	meta = meta or {}
	sortie = []
	for slug, (image, label, (cols, rows), cadre) in (fonds or FONDS).items():
		if not image_existe(image):
			continue
		lid = "lieu:" + slug
		entree = _entree(lid, label, image, cols, rows, reperes.get(lid), cadre, meta.get(lid))
		entree["lieu"] = lid in lieux_existants
		sortie.append(entree)
	_par_aire(sortie)
	return sortie


def dimensions_editables(slug, lieu):
	"""(colonnes, rangées) d'une carte dont on peut éditer les repères : un fond, ou un lieu de
	catégorie pays avec dimensions ; None sinon."""
	if slug in FONDS:
		return FONDS[slug][2]
	if lieu and lieu.get("categorie") == "pays":
		dims = lieu.get("dimensions") or {}
		if dims.get("x") and dims.get("y"):
			return dims["x"], dims["y"]
	return None


# ── Voies du monde ──────────────────────────────────────────────────────────────────────
def _rangees(cells):
	"""Grille → une chaîne par rangée quand toutes les valeurs sont des chiffres (0-9), sinon
	la grille telle quelle (lue par `mondeCells`)."""
	if all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 9 for r in cells for v in r):
		return ["".join(str(v) for v in r) for r in cells]
	return cells


def eau_de_l_image(chemin, cols, rows):
	"""Masque d'eau d'une carte de pays lu sur son image (`grille_image.masque_eau`, profil pays :
	mer et lacs), une chaîne de « 0 »/« 1 » par rangée ; None si l'image est illisible. Pillow
	importé ici seulement : le reste du module reste pur."""
	from PIL import Image
	from utils import grille_image, image_bords
	try:
		with Image.open(chemin) as img:
			petite = img.convert("RGB").resize((int(cols), int(rows)), Image.BOX)
			couleurs = image_bords._a_plat(petite)   # repli Pillow 12 (getdata retiré en Pillow 14)
	except OSError:
		return None
	masque = grille_image.masque_eau(couleurs, cols, rows, profil="pays")
	return ["".join("1" if v else "0" for v in ligne) for ligne in masque]


def donnees_voies(lieux, connexions, traversees, eau_de=None):
	"""Entrée de `mondeConstruire` (voies_monde.js) : {cartes, liens, traversees, lieux}.

	`eau_de(lieu)` (optionnel) → masque d'eau de la carte (`eau_de_l_image`) : les régions en
	majorité d'eau sont des MERS, qui ne comptent pas comme des trous.

	cartes : lieux de catégorie pays, hors vues d'ensemble, avec `dimensions` et `cells`
	({id, label, dims, cells en chaînes, nav}) ; liens : toutes les connexions ({id, type,
	noeuds: [{lieu, pos, bouton?}]}) — un nœud ailleurs que sur une carte devient le bloc de son
	lieu ; traversees : {id, de, vers} ; lieux : libellé de chaque lieu (affichage)."""
	cartes = []
	for lieu in lieux or []:
		if lieu.get("categorie") != "pays" or lieu.get("sous_categorie") in SOUS_CATEGORIES_ECARTEES:
			continue
		dims, cells = lieu.get("dimensions") or {}, lieu.get("cells")
		if not dims.get("x") or not dims.get("y") or not isinstance(cells, list) or not cells:
			continue
		carte = {"id": lieu["_id"], "label": lieu.get("label") or lieu["_id"],
			"dims": {"x": dims["x"], "y": dims["y"]}, "cells": _rangees(cells), "nav": lieu.get("nav") or {}}
		eau = eau_de(lieu) if eau_de else None
		if eau:
			carte["eau"] = eau
		cartes.append(carte)
	cartes.sort(key=lambda c: c["id"])
	liens = []
	for conn in connexions or []:
		noeuds = []
		for n in conn.get("nodes") or []:
			if not isinstance(n, dict) or not n.get("lieu"):
				continue
			noeud = {"lieu": n["lieu"], "pos": list(n.get("pos") or [])[:2]}
			if n.get("bouton") is False:
				noeud["bouton"] = False
			noeuds.append(noeud)
		if len(noeuds) >= 2:
			liens.append({"id": conn.get("_id"), "type": (conn.get("metadata") or {}).get("type"), "noeuds": noeuds})
	liens.sort(key=lambda l: l["id"] or "")
	trav = [{"id": t.get("_id"), "de": (t.get("depart") or {}).get("lieu"), "vers": (t.get("arrivee") or {}).get("lieu")}
		for t in traversees or [] if (t.get("depart") or {}).get("lieu") and (t.get("arrivee") or {}).get("lieu")]
	trav.sort(key=lambda t: t["id"] or "")
	return {"cartes": cartes, "liens": liens, "traversees": trav,
		"lieux": {l["_id"]: l.get("label") or l["_id"] for l in lieux or [] if l.get("_id")}}
