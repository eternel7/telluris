#!/usr/bin/env python
"""Biomes posés sur les cartes de pays qui n'en ont pas (demande du 29/11/2026).

Écrit UN fichier `jsons/biomes_pays_a_importer.json` (CLAUDE.md §18) : chaque `lieu:*` de catégorie
`pays` RELU du dump, seul `zone_influences` change (PUT complet, §11). Vues d'ensemble écartées
(`sous_categorie` continent / monde, comme `utils/superposition_monde`).

Méthode, carte par carte :
  1. GRAPPES : les cases jouables sont groupées en `K` familles de couleur (k-means graine fixe sur
     couleur moyenne, texture, froideur, densité de traits de l'image) — la mer, peu dessinée,
     forme ses propres grappes ;
  2. TABLE : chaque grappe reçoit un biome, LU À L'ŒIL sur la carte et la géographie réelle
     (`TABLE`, vues côte à côte du 29/11) ; « - » = mer ou décor, rien posé ; « a|b@L » = `a` au
     nord de la latitude L, `b` au sud (latitude d'une case par l'emprise de
     `dev/georeferencement_cartes`) ;
  3. LISSAGE : vote majoritaire sur les biomes, puis les taches de moins de `TACHE_MIN` cases
     rejoignent leur voisin le plus présent ;
  4. PAVAGE : chaque biome est pavé de RECTANGLES DISJOINTS (plus grand rectangle d'abord, côté
     ≥ `COTE_MIN`, aire ≥ `AIRE_MIN`) — aucune superposition entre les zones posées, ni avec un
     placement déjà présent sur la carte (gardé tel quel).

⚠️ La table dépend de l'ordre des grappes : changer `K`, les poids des traits ou la graine oblige à
la relire carte par carte.

Idempotent : une carte dont les placements couvrent déjà plus de `DEJA_COUVERTE` de ses cases de
biome est sautée (rejoué après import, plus rien ⇒ aucun fichier). Une carte de pays SANS table
n'est admise que déjà couverte (France, Afrique du Nord, Égypte) ; sinon refus : la lire d'abord.

    python dev/gen_biomes_pays.py [--dump jsons/telluris-dump-….json] [--sortie …] [--apercus DOSSIER]
"""

import argparse
import importlib.util
import json
import os
import sys

import numpy as np
from PIL import Image

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


SIMP = _charger("gen_simplification_zones")
GEO = _charger("georeferencement_cartes")
GGI = _charger("gen_grille_image")

SORTIE = os.path.join(RACINE, "jsons", "biomes_pays_a_importer.json")
ECARTEES = ("continent", "monde")
K = 8
GRAINE = 0
TACHE_MIN = 10
COTE_MIN = 2
AIRE_MIN = 6
AIRE_RESTE = 3
DEJA_COUVERTE = 0.5
CASE_PX = 16

# Lieux HORS DE TOUT BIOME : aucune zone, donc aucun événement ni monstre sur ces cases.
# (x0, y0, x1, y1) en cases INCLUSES.
HORS_BIOME = {
	# Le mont Hermon, montagne des Grigori, « hors de toute cité, qu'aucun monstre n'approche, sans
	# que l'on sache pourquoi » (docs/lore/redige/06_mysteres_et_cosmologie.md ; Auteur, 29/11).
	# Non dessiné : 33,4° N 35,9° E tombe au bord haut, à la source du Jourdain (case 56,0 par
	# `georeferencement_cartes.vers_case`) ; rangées 0-1 = cadre, le massif (~50 × 30 km) tient
	# les rangées 2-5. Absent de la Mésopotamie : il y tomberait dans la frise du bord, par une
	# projection extrapolée (aucun repère à l'ouest de Mossoul).
	"lieu:levant": [(53, 2, 59, 5)],
}

# ── 1. Grappes ───────────────────────────────────────────────────────────────────────────────


def traits_image(doc):
	W, H = doc["dimensions"]["x"], doc["dimensions"]["y"]
	chemin = GGI.trouver_image(doc["image"])
	im = np.asarray(Image.open(chemin).convert("RGB").resize((W * CASE_PX, H * CASE_PX), Image.BILINEAR),
					dtype=float) / 255
	a = im.reshape(H, CASE_PX, W, CASE_PX, 3).transpose(0, 2, 1, 3, 4).reshape(H, W, CASE_PX * CASE_PX, 3)
	moy = a.mean(2)
	tex = a.mean(3).std(2)
	g = im.mean(2)
	gx = np.abs(np.diff(g, axis=1))[:-1, :]
	gy = np.abs(np.diff(g, axis=0))[:, :-1]
	gr = np.pad(np.maximum(gx, gy), ((0, 1), (0, 1)))
	traits = (gr > 0.12).reshape(H, CASE_PX, W, CASE_PX).mean((1, 3))
	return np.concatenate([moy, tex[..., None] * 2.0, (moy[..., 2:3] - moy[..., 0:1]) * 1.5,
						   traits[..., None] * 1.5], axis=2)


def kmeans(X, k, iterations=40, graine=GRAINE):
	rng = np.random.default_rng(graine)
	C = X[rng.choice(len(X), 1)]
	for _ in range(1, k):
		d = ((X[:, None] - C[None]) ** 2).sum(2).min(1)
		C = np.vstack([C, X[rng.choice(len(X), p=d / d.sum())]])
	for _ in range(iterations):
		lab = ((X[:, None] - C[None]) ** 2).sum(2).argmin(1)
		C = np.array([X[lab == i].mean(0) if (lab == i).any() else C[i] for i in range(k)])
	return lab, C


def grappes(doc, k=K):
	"""[y][x] → n° de grappe (0 = la plus sombre), -1 hors des cases jouables."""
	f = traits_image(doc)
	H, W = f.shape[:2]
	jouable = np.array(doc["cells"]) > 0
	lab, C = kmeans(f[jouable], k)
	ordre = np.argsort(C[:, :3].sum(1))
	remap = np.empty(k, int)
	remap[ordre] = np.arange(k)
	out = -np.ones((H, W), int)
	out[jouable] = remap[lab]
	return _vote(out, garder=-1)


def _vote(grille, garder=None, r=1):
	"""Une passe de vote majoritaire (2r+1)² (majorité stricte), `garder` jamais touché ni compté."""
	H, W = grille.shape
	out = grille.copy()
	for y in range(H):
		for x in range(W):
			if grille[y, x] == garder:
				continue
			v = grille[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1].ravel()
			if garder is not None:
				v = v[v != garder]
			c = np.bincount(v)
			if c.max() > len(v) // 2:
				out[y, x] = c.argmax()
	return out


# ── 2. Table grappe → biome ──────────────────────────────────────────────────────────────────


def biome_de(entree, lat):
	"""« zone », « nord|sud@L » ou « - » → id de zone, ou None."""
	if entree == "-":
		return None
	if "@" in entree:
		choix, borne = entree.split("@")
		nord, sud = choix.split("|")
		entree = nord if lat is None or lat >= float(borne) else sud
	return "zone:" + entree


def latitudes(lid, H, W):
	"""Latitude du centre de chaque rangée, ou None sans repères."""
	if lid not in GEO.REPERES:
		return [None] * H
	_lo0, _lo1, la0, la1 = GEO.emprise(lid, W, H)
	return [la1 - (y + 0.5) / H * (la1 - la0) for y in range(H)]


def biomes(lid, doc, lab):
	"""[y][x] → index dans la liste des biomes de la carte (0 = rien), et cette liste."""
	H, W = lab.shape
	table = TABLE[lid.split(":", 1)[1]]
	lats = latitudes(lid, H, W)
	noms = [None]
	out = np.zeros((H, W), int)
	for y in range(H):
		for x in range(W):
			if lab[y, x] < 0:
				continue
			z = biome_de(table[lab[y, x]], lats[y])
			if z not in noms:
				noms.append(z)
			out[y, x] = noms.index(z)
	return out, noms


# ── 3. Lissage ───────────────────────────────────────────────────────────────────────────────


def taches(grille):
	"""Composantes 8-connexes d'une même valeur : liste de (valeur, [cases])."""
	H, W = grille.shape
	vu = np.zeros((H, W), bool)
	out = []
	for y in range(H):
		for x in range(W):
			if vu[y, x]:
				continue
			v = grille[y, x]
			pile, cases = [(x, y)], []
			vu[y, x] = True
			while pile:
				i, j = pile.pop()
				cases.append((i, j))
				for di in (-1, 0, 1):
					for dj in (-1, 0, 1):
						u, w = i + di, j + dj
						if 0 <= u < W and 0 <= w < H and not vu[w, u] and grille[w, u] == v:
							vu[w, u] = True
							pile.append((u, w))
			out.append((v, cases))
	return out


def lisser(grille, jouable, tache_min=TACHE_MIN):
	g = grille.copy()
	for r in (3, 2, 1):
		g = _vote(g, r=r)
	g[~jouable] = 0
	for v, cases in sorted(taches(g), key=lambda t: len(t[1])):
		if v == 0 or len(cases) >= tache_min:
			continue
		H, W = g.shape
		dedans = set(cases)
		voisins = [g[y + dy, x + dx] for x, y in cases for dx in (-1, 0, 1) for dy in (-1, 0, 1)
				   if 0 <= x + dx < W and 0 <= y + dy < H and (x + dx, y + dy) not in dedans]
		voisins = [n for n in voisins if n != v]
		nouveau = max(set(voisins), key=voisins.count) if voisins else 0
		for x, y in cases:
			g[y, x] = nouveau
	return g


# ── 4. Pavage en rectangles disjoints ────────────────────────────────────────────────────────


def plus_grand_rectangle(masque, cote_min=COTE_MIN):
	"""(aire, x0, y0, w, h) du plus grand rectangle de cases vraies (côtés ≥ `cote_min`)."""
	H, W = masque.shape
	hauteurs = [0] * W
	meilleur = (0, 0, 0, 0, 0)
	for y in range(H):
		for x in range(W):
			hauteurs[x] = hauteurs[x] + 1 if masque[y, x] else 0
		pile = []
		for x in range(W + 1):
			h = hauteurs[x] if x < W else 0
			debut = x
			while pile and pile[-1][1] >= h:
				debut, hp = pile.pop()
				w = x - debut
				hh = hp
				if w >= cote_min and hh >= cote_min and w * hh > meilleur[0]:
					meilleur = (w * hh, debut, y - hh + 1, w, hh)
				# un rectangle plus bas mais aussi large peut encore servir : géré par la suite de la pile
			pile.append((debut, h))
	return meilleur


def paver(grille, libres, aire_min=AIRE_MIN, cote_min=COTE_MIN):
	"""[(valeur, x0, y0, w, h)] : rectangles DISJOINTS, chacun d'une seule valeur ≠ 0, sur les
	cases `libres` ; le plus grand d'abord, jusqu'à ce qu'aucun n'atteigne `aire_min`."""
	reste = libres.copy()
	out = []
	for v in sorted(set(np.unique(grille)) - {0}):
		masque = (grille == v) & reste
		while True:
			aire, x0, y0, w, h = plus_grand_rectangle(masque, cote_min)
			if aire < aire_min:
				break
			masque[y0:y0 + h, x0:x0 + w] = False
			reste[y0:y0 + h, x0:x0 + w] = False
			out.append((int(v), x0, y0, w, h))
	# Restes : bandes d'une case, plus petites (`AIRE_RESTE`), toujours disjointes.
	for v in sorted(set(np.unique(grille)) - {0}):
		masque = (grille == v) & reste
		while True:
			aire, x0, y0, w, h = plus_grand_rectangle(masque, 1)
			if aire < AIRE_RESTE:
				break
			masque[y0:y0 + h, x0:x0 + w] = False
			reste[y0:y0 + h, x0:x0 + w] = False
			out.append((int(v), x0, y0, w, h))
	return sorted(out, key=lambda r: (-r[3] * r[4], r[2], r[1]))


# ── Carte entière ────────────────────────────────────────────────────────────────────────────


def cases_occupees(doc):
	W, H = doc["dimensions"]["x"], doc["dimensions"]["y"]
	return set().union(*[SIMP.cases_de(p, W, H) for p in doc.get("zone_influences") or []] or [set()])


def poser(lid, doc):
	"""(placements neufs, biome par case retenu) pour une carte."""
	W, H = doc["dimensions"]["x"], doc["dimensions"]["y"]
	jouable = np.array(doc["cells"]) > 0
	grille, noms = biomes(lid, doc, grappes(doc))
	grille = lisser(grille, jouable)
	libres = jouable.copy()
	for x, y in cases_occupees(doc):
		libres[y, x] = False
	for x, y in cases_hors_biome(lid):
		libres[y, x] = False
	neufs = [SIMP.rectangle_cases(noms[v], x0, y0, w, h) for v, x0, y0, w, h in paver(grille, libres)]
	return neufs, grille, noms


def cases_hors_biome(lid):
	return {(x, y) for x0, y0, x1, y1 in HORS_BIOME.get(lid, ()) for y in range(y0, y1 + 1)
			for x in range(x0, x1 + 1)}


def a_traiter(lid, doc, grille):
	"""Vrai tant que les placements déjà posés couvrent au plus `DEJA_COUVERTE` des cases de biome."""
	biome = {(x, y) for y, x in zip(*np.nonzero(grille > 0))}
	return len(cases_occupees(doc) & biome) <= DEJA_COUVERTE * max(1, len(biome))


def cibles(docs):
	"""Cartes de pays ; une carte sans table n'est admise que déjà couverte (France, Égypte…)."""
	out, sans_table = [], []
	for d in docs.values():
		if d.get("type") != "lieu" or d.get("categorie") != "pays" or d.get("sous_categorie") in ECARTEES:
			continue
		if d["_id"].split(":", 1)[1] in TABLE:
			out.append(d["_id"])
			continue
		W, H = d["dimensions"]["x"], d["dimensions"]["y"]
		jouables = {(x, y) for y in range(H) for x in range(W) if d["cells"][y][x] > 0}
		if len(cases_occupees(d) & jouables) <= DEJA_COUVERTE * len(jouables):
			sans_table.append(d["_id"])
	return sorted(out), sorted(sans_table)


def apercu(doc, neufs, chemin):
	from PIL import ImageDraw
	W, H = doc["dimensions"]["x"], doc["dimensions"]["y"]
	c = 12
	im = Image.open(GGI.trouver_image(doc["image"])).convert("RGB").resize((W * c, H * c))
	dr = ImageDraw.Draw(im)
	for p in neufs:
		b = p["bbox"]
		dr.rectangle([(b["x_min"] + 0.5) * c, (b["y_min"] + 0.5) * c, (b["x_max"] + 0.5) * c - 1,
					  (b["y_max"] + 0.5) * c - 1], outline=(200, 0, 0), width=2)
		dr.text(((b["x_min"] + 0.8) * c, (b["y_min"] + 0.7) * c), p["zone"][5:], fill=(0, 0, 0))
	im.save(chemin)


def main(argv=None) -> int:
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("--dump", default=None)
	ap.add_argument("--sortie", default=SORTIE)
	ap.add_argument("--lieux", default=None, help="ne traiter que ces lieux (ids séparés par des virgules)")
	ap.add_argument("--apercus", default=None, help="dossier où écrire une vue des rectangles par carte")
	args = ap.parse_args(argv)
	dump = args.dump or SIMP.dernier_dump()
	with open(dump, encoding="utf-8") as f:
		docs = {d["_id"]: d for d in json.load(f)["docs"]}
	print(f"Dump : {os.path.basename(dump)}")
	zones = {d["_id"] for d in docs.values() if d.get("type") == "zone_influence"}
	ids, sans_table = cibles(docs)
	if sans_table:
		sys.exit(f"ERREUR : cartes sans table (à lire et à ajouter à TABLE) : {sans_table}")
	sortie = []
	total = 0
	if args.lieux:
		ids = [i for i in ids if i in args.lieux.split(",")]
	for lid in ids:
		doc = docs[lid]
		W, H = doc["dimensions"]["x"], doc["dimensions"]["y"]
		neufs, grille, _noms = poser(lid, doc)
		if not a_traiter(lid, doc, grille):
			continue
		inconnues = {p["zone"] for p in neufs} - zones
		if inconnues:
			sys.exit(f"ERREUR : {lid} pose des zones absentes du dump : {sorted(inconnues)}")
		zi = list(doc.get("zone_influences") or []) + neufs
		# Contrôle : aucune case couverte deux fois par les placements posés ici.
		vues = {}
		for p in neufs:
			for c in SIMP.cases_de(p, W, H):
				vues[c] = vues.get(c, 0) + 1
		doubles = [c for c, n in vues.items() if n > 1] + [c for c in cases_occupees(doc) if c in vues]
		assert not doubles, f"{lid} : cases couvertes deux fois {doubles[:5]}"
		dans_reserve = cases_hors_biome(lid) & set(vues)
		assert not dans_reserve, f"{lid} : zone posée hors biome {sorted(dans_reserve)[:5]}"
		a_couvrir = int((grille > 0).sum())
		print(f"  {lid:36} {len(neufs):3} zones · {len(vues):4}/{a_couvrir} cases de biome couvertes "
			  f"({100 * len(vues) // max(1, a_couvrir)} %)")
		total += len(neufs)
		if args.apercus:
			os.makedirs(args.apercus, exist_ok=True)
			apercu(doc, neufs, os.path.join(args.apercus, lid.split(":", 1)[1] + ".png"))
		if not neufs:
			continue
		d = {k: v for k, v in doc.items() if k != "_rev"}
		d["zone_influences"] = zi
		sortie.append(d)
	if not sortie:
		print("Rien à émettre.")
		return 0
	with open(args.sortie, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(sortie, ensure_ascii=False, indent=1) + "\n")
	print(f"{total} zones posées sur {len(sortie)} cartes → {os.path.relpath(args.sortie, RACINE)}")
	return 0


# ── La table, lue carte par carte (grappes 0 → 7, de la plus sombre à la plus claire) ────────
TABLE = {
	"abyssinie": ["prairie_altitude_tropicale", "savane_arboree", "prairie_altitude_tropicale", "montagne", "savane", "desert", "desert_sel", "fourre_epineux"],
	"alaska_yukon": ["-", "-", "foret_coniferes", "taiga", "montagne", "-", "-", "toundra"],
	"amazonie": ["foret_equatoriale", "foret_equatoriale", "foret_galerie", "savane_arboree", "savane_arboree", "savane_arboree", "savane_arboree", "-"],
	"anahuac": ["foret_tropicale_seche", "foret_nuages", "-", "jungle", "contreforts_arides", "-", "-", "-"],
	"anatolie": ["foret_temperee_humide", "-", "maquis", "-", "contreforts", "contreforts_arides", "steppe_aride", "steppe_aride"],
	"angleterre": ["-", "-", "-", "lande", "collines", "bocage", "terres_cultivees", "-"],
	"angola": ["foret_claire_seche", "-", "savane", "fleuve_tropical", "contreforts", "savane_arboree", "-", "steppe_epineuse"],
	"antarctique": ["-", "-", "-", "-", "-", "-", "banquise", "glacier"],
	"aotearoa": ["foret_temperee_humide", "foret_temperee_humide", "plaine_ouverte", "-", "montagne", "haute_montagne", "-", "-"],
	"appalaches_floride": ["foret_feuillus", "foret_persistante", "-", "foret_mixte_montagne", "marais", "mangrove", "-", "-"],
	"arabie": ["contreforts_arides", "-", "steppe_aride", "-", "hamada", "contreforts_arides", "erg", "desert"],
	"arctique_canadien": ["-", "-", "toundra", "toundra|taiga@62", "lande_arctique", "-", "lande_arctique", "banquise"],
	"atacama_calchaqui": ["contreforts_arides", "-", "haut_plateau_froid", "-", "haut_plateau_froid", "haute_montagne", "desert", "desert_sel"],
	"australie": ["foret_claire_seche", "-", "foret_claire_seche", "-", "foret_claire_seche", "steppe_aride", "steppe_aride", "desert"],
	"baie_d_hudson_labrador": ["foret_coniferes", "-", "toundra|taiga@59", "taiga", "-", "prairie_hautes_herbes", "toundra", "lande_arctique"],
	"baikal": ["taiga", "lac", "steppe", "taiga", "montagne", "haut_plateau_froid", "toundra", "lande_arctique"],
	"balkans": ["-", "foret_feuillus", "maquis", "-", "montagne", "garrigue", "steppe", "haute_montagne"],
	"baltique_orientale": ["foret_coniferes", "foret_feuillus", "plaine_ouverte", "lac", "terres_cultivees", "tourbiere", "-", "-"],
	"basse_volga": ["delta", "vallee", "-", "riviere", "steppe", "contreforts_arides", "steppe_aride", "desert_sel"],
	"bassin_du_congo": ["foret_equatoriale", "foret_equatoriale", "savane_arboree", "fleuve_tropical", "savane_arboree", "-", "fleuve_tropical", "savane"],
	"bresil_atlantique": ["foret_equatoriale", "savane_arboree", "cote_tropicale", "savane_arboree", "-", "foret_nuages", "fourre_epineux", "plateau"],
	"californie_grand_bassin": ["foret_coniferes", "terres_cultivees", "-", "-", "canyon", "contreforts_arides", "steppe_aride", "desert_succulentes"],
	"caraibes": ["-", "-", "-", "jungle", "-", "-", "-", "foret_tropicale_seche"],
	"caucase": ["-", "foret_feuillus", "steppe", "lac", "contreforts", "montagne", "haute_montagne", "glacier"],
	"chine_du_nord": ["-", "foret_mixte_montagne", "-", "plateau", "terres_cultivees", "montagne", "-", "steppe_aride"],
	"chine_du_sud": ["-", "foret_persistante", "-", "riziere", "terres_cultivees", "haute_montagne", "plateau", "-"],
	"cote_de_guinee": ["foret_equatoriale", "-", "savane_arboree", "fleuve_tropical", "-", "savane", "lagune", "steppe_epineuse"],
	"cote_nord_ouest": ["foret_temperee_humide", "foret_coniferes", "-", "montagne", "contreforts", "haute_montagne", "prairie_hautes_herbes", "-"],
	"deccan_lanka": ["jungle", "-", "foret_tropicale_seche", "plateau", "fourre_epineux", "-", "-", "-"],
	"espagne": ["foret_feuillus|foret_chenes_lieges@41.5", "foret_feuillus", "plaine_ouverte|steppe_aride@40.5", "-", "garrigue", "-", "-", "-"],
	"gange_himalaya": ["jungle", "foret_tropicale_seche", "-", "haute_montagne", "mangrove", "contreforts", "terres_cultivees", "steppe_aride"],
	"grand_nord": ["taiga", "tourbiere", "toundra", "-", "-", "montagne", "-", "lande_arctique"],
	"grandes_plaines": ["-", "foret_feuillus", "collines", "riviere", "steppe", "haute_montagne", "prairie_hautes_herbes", "steppe_aride"],
	"grands_lacs": ["foret_equatoriale", "foret_galerie", "cote_tropicale", "-", "steppe_epineuse", "savane_arboree", "lac", "savane"],
	"grands_lacs_americains": ["foret_feuillus", "-", "foret_feuillus", "foret_mixte_montagne", "-", "foret_mixte_montagne", "prairie_hautes_herbes", "prairie_hautes_herbes"],
	"groenland": ["-", "lande_arctique", "toundra", "-", "toundra", "-", "banquise", "glacier"],
	"iakoutie": ["taiga", "taiga", "steppe", "-", "toundra", "montagne", "toundra", "-"],
	"ifriqiya": ["-", "-", "oliveraie", "-", "erg", "steppe_aride", "desert", "desert_sel"],
	"indochine": ["jungle", "foret_tropicale_seche", "-", "fleuve_tropical", "riziere", "-", "-", "-"],
	"indus_cachemire": ["-", "terres_cultivees", "-", "haute_montagne", "hamada", "erg", "glacier", "desert"],
	"insulinde": ["foret_equatoriale", "-", "-", "-", "-", "jungle", "-", "-"],
	"islande": ["-", "lande_arctique", "lande", "-", "-", "glacier", "-", "volcan"],
	"italie": ["foret_feuillus|maquis@42", "foret_mixte_montagne", "terres_cultivees|oliveraie@42", "haute_montagne", "collines", "-", "-", "-"],
	"japon": ["foret_feuillus", "foret_mixte_montagne", "-", "riziere", "foret_coniferes", "-", "-", "-"],
	"kamtchatka": ["taiga", "-", "toundra", "-", "toundra", "-", "-", "-"],
	"lac_tchad": ["foret_equatoriale", "foret_galerie", "savane_arboree", "-", "savane_arboree", "savane", "lac", "steppe_epineuse"],
	"laponie": ["-", "taiga", "-", "-", "-", "taiga|toundra@68", "-", "toundra"],
	"le_cap": ["contreforts", "-", "-", "-", "-", "maquis", "-", "steppe_aride|desert_succulentes@-31"],
	"levant": ["canyon", "oliveraie", "-", "contreforts_arides", "oliveraie", "erg", "desert", "desert_sel"],
	"madagascar": ["-", "foret_equatoriale", "savane", "riziere", "foret_tropicale_seche", "prairie_altitude_tropicale", "savane", "fourre_epineux"],
	"mandchourie_coree": ["foret_mixte_montagne", "foret_feuillus", "terres_cultivees", "lac", "steppe", "montagne", "-", "-"],
	"maroc": ["-", "-", "oliveraie", "montagne", "cedraie_altitude", "hamada", "steppe_aride", "desert"],
	"mesopotamie": ["-", "marais", "contreforts_arides", "-", "-", "montagne", "terres_cultivees", "steppe_aride|desert@34"],
	"mexique_du_nord": ["foret_mixte_montagne", "foret_mixte_montagne", "fourre_epineux", "-", "desert_succulentes", "contreforts_arides", "desert", "desert_succulentes"],
	"mongolie": ["foret_coniferes", "-", "steppe", "steppe", "canyon", "contreforts_arides", "haute_montagne", "desert"],
	"moscovie": ["foret_feuillus", "foret_coniferes", "terres_cultivees", "tourbiere", "-", "plaine_ouverte", "riviere", "-"],
	"namib_kalahari": ["-", "savane", "steppe_epineuse", "delta", "-", "contreforts_arides", "desert_brumeux", "steppe_aride"],
	"nouvelle_grenade": ["foret_equatoriale", "jungle", "savane", "haute_montagne", "-", "-", "-", "-"],
	"nouvelle_guinee_melanesie": ["-", "-", "foret_equatoriale", "-", "foret_nuages", "-", "-", "-"],
	"nubie": ["contreforts_arides", "-", "fleuve_tropical", "marecage_tropical", "contreforts_arides", "steppe_epineuse", "erg", "desert"],
	"pampa_parana": ["-", "foret_tropicale_seche", "-", "-", "marais", "contreforts_arides", "prairie_hautes_herbes", "foret_galerie"],
	"pannonie": ["foret_feuillus", "foret_mixte_montagne", "plaine_ouverte", "riviere", "haute_montagne", "terres_cultivees", "riviere", "collines"],
	"patagonie": ["-", "foret_temperee_humide", "-", "haute_montagne", "foret_temperee_humide", "steppe", "-", "steppe_aride"],
	"pays_maya": ["jungle", "foret_nuages", "-", "montagne", "foret_tropicale_seche", "-", "-", "foret_tropicale_seche"],
	"perou_andes": ["-", "foret_equatoriale", "desert_brumeux", "haute_montagne", "contreforts_arides", "haut_plateau_froid", "haute_montagne", "glacier"],
	"perse": ["foret_temperee_humide|contreforts_arides@33", "steppe", "-", "contreforts_arides", "haute_montagne", "hamada", "desert", "desert_sel"],
	"philippines_moluques": ["-", "-", "jungle", "jungle", "-", "-", "-", "-"],
	"plaine_europeenne": ["-", "foret_coniferes", "lande", "foret_feuillus", "bocage", "foret_coniferes", "plaine_ouverte", "terres_cultivees"],
	"pologne_ruthenie": ["foret_feuillus", "foret_coniferes", "tourbiere", "riviere", "terres_cultivees", "plaine_ouverte", "terres_cultivees", "marais"],
	"roumanie": ["-", "delta", "collines", "foret_mixte_montagne", "plaine_ouverte", "foret_feuillus", "plaine_ouverte", "montagne"],
	"scandinavie_meridionale": ["-", "taiga|foret_coniferes@60", "terres_cultivees", "lac", "bocage", "fjord", "plaine_ouverte", "haute_montagne"],
	"senegambie": ["savane_arboree", "mangrove", "savane", "-", "savane", "steppe_epineuse", "fleuve_tropical", "steppe_aride|desert@17"],
	"siberie_occidentale": ["taiga", "taiga", "tourbiere", "riviere", "foret_feuillus", "lande_arctique", "steppe", "toundra"],
	"steppe_kazakhe": ["foret_mixte_montagne", "-", "foret_feuillus", "montagne", "desert", "haute_montagne", "steppe", "steppe_aride"],
	"steppe_pontique": ["-", "-", "-", "-", "collines", "-", "-", "steppe"],
	"tibet_tarim": ["foret_mixte_montagne", "contreforts", "haut_plateau_froid", "haute_montagne", "contreforts_arides", "haute_montagne", "haut_plateau_froid", "erg"],
	"transoxiane": ["contreforts_arides", "-", "steppe", "-", "contreforts_arides", "desert", "haute_montagne", "desert"],
	"volga_oural": ["foret_coniferes", "foret_feuillus", "-", "-", "collines", "montagne", "plaine_ouverte", "steppe"],
	"zambeze": ["savane_arboree", "-", "savane", "foret_claire_seche", "contreforts", "cote_tropicale", "fleuve_tropical", "steppe_epineuse"],
}

if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	sys.exit(main())
