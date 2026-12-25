# dev/grille_rome.py
# Grille de Rome (88 × 48, 16 px la case) relue sur `towns/rome_capital.webp` (Auteur, 25/12/2026). La grille
# d'origine laissait le rempart percé, le ciel et des toits praticables, et fermait des rues entières.
#
# Méthode (règle du dépôt : l'image d'abord, déclarer ce que la couleur ne sait pas lire) :
#   1. RUES au pixel : clair, et beige plutôt qu'orangé (`pixel_de_sol` : un toit et une pierre de mur sont plus
#      rouges que le pavé et l'herbe) ; un trait noir entre deux cases est un mur `nav` (`utils/grille_traits`).
#   2. EAU au pixel (le bleu du Tibre), ciel, cadre, monuments et remparts DÉCLARÉS ci-dessous, en cases.
#   3. PORTES et PONTS ouverts là où ils sont dessinés : seuls passages d'un côté à l'autre du rempart.
#   4. Rues isolées raccordées à la ville par le chemin le plus clair ; miettes effacées.
# `relire(doc)` rend le doc de la cité aux `cells` et `nav` neufs, le reste intact. Servi à dev/gen_rome_magasins.py.

import heapq
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from utils import grille_image, grille_traits  # noqa: E402

IMAGE = os.path.join(RACINE, "templates", "resources", "towns", "rome_capital.webp")
COLS, ROWS = 88, 48
EAU = grille_image.TERRAIN_EAU
HORIZON = 6             # rangées de ciel et de montagnes, hors du monde
MONTS_BLEUS = 44        # à l'est de cette colonne, le bleu est celui des montagnes
GRIS_SOL = 105
ROUGE_SOL = 0.155       # (r - g) / r : pavé 0,11-0,12, herbe 0,11, pierre de rempart 0,16-0,19, toits 0,19-0,38
AIRE_SOL = 120          # px : une facette de toit claire est plus petite
SOL_CASE = 45           # px de sol sur 256 pour une case praticable
EAU_CASE = 80          # px d'eau sur 256
ROUGE_TERRE = 0.185
PLACE_SAINT_PIERRE = (20, 17)
MIETTE = 5              # une zone isolée plus petite est effacée, une plus grande est raccordée

# (épaisseur, crête) de chaque rempart. Vu du sud, le parement est SOUS la crête, au dehors comme au dedans.
REMPARTS = {
	"nord": (1.1, [(32.7, 10.4), (33.4, 9.2), (36.5, 8.6), (40.6, 7.6), (42, 9.2), (43.4, 10), (45.7, 10.6), (48.9, 9.6),
				   (54.3, 8.5), (59.9, 8.6), (63.3, 9.4), (66.8, 10.5)]),
	"est": (0.6, [(66.8, 10.5), (69.2, 13), (72.8, 17.2), (74.4, 19.1), (76, 20.6), (78, 22.2), (80.2, 23.8), (81.5, 25.1),
				  (84.5, 26.5), (84.8, 27.6)]),
	"sud_est": (1.1, [(84.8, 27.6), (83.4, 28.8), (81, 29.3), (77.1, 30.7), (75.4, 31.3), (73, 32.8), (70.6, 34.6), (66.2, 36.8)]),
	"aventin": (1.1, [(66.2, 36.8), (66.8, 37.9), (68.7, 40), (71.6, 41.2), (72.7, 42.5), (74, 43.6), (72.2, 45), (65.7, 45.4),
					  (62, 45), (59.8, 45), (58, 43.7), (56, 42.5), (55.1, 42.05), (53.3, 42.1), (52, 42.9), (46.7, 42.9),
					  (43.2, 42.1), (41.3, 40.7), (40.1, 39.2), (39.9, 37)]),
	"vatican": (1.1, [(9.8, 13), (7.6, 14.8), (5.1, 16.6), (4.6, 19), (7, 20.05), (10, 20.3), (14, 20.4), (16, 20.2), (18.5, 19.1)]),
	"borgo_nord": (0.3, [(17.4, 12.9), (19, 12.6), (22, 12.05), (24, 11.6), (26, 11.1), (30.4, 11), (31.3, 12.1), (32.2, 13), (32.5, 14.4)]),
	"borgo_sud": (1.1, [(32.5, 14.6), (30.3, 15.3), (28.4, 15.8)]),
	"janicule": (1.1, [(14.1, 20.4), (15, 24), (16.8, 28), (18.3, 31), (18.5, 33), (19.1, 35.5), (22.2, 37.7), (23.7, 38.1), (27.5, 38.1),
					   (29.1, 37.8), (32.9, 36.8)]),
}
# Monuments, bastides et cadre : pleins. Leur porte est une case du pourtour.
PLEINS = {
	"basilique": [(9.6, 13), (11.4, 11.4), (12.6, 9.4), (14.2, 11.4), (15.5, 12.6), (18.8, 13.6), (18.8, 16), (16, 17.4), (9.6, 17.3)],
	"colonnade_nord": [(18.8, 15.2), (22.9, 16.1), (22.9, 17.4), (18.8, 16.3)],
	"colonnade_sud": [(14.3, 17.6), (18.5, 18.8), (18.5, 19.8), (17, 19.4), (14.3, 18.7)],
	"chateau": [(23.3, 15.6), (24, 14.6), (25.6, 13.4), (27, 14.6), (28.6, 16), (28.6, 17.2), (23.6, 17.4)],
	"pantheon": [(48, 20), (49, 17.8), (51, 17.1), (53, 18), (53.9, 20), (53.4, 22.6), (50.8, 24), (48, 22.4)],
	"colisee": [(57.8, 22), (59.4, 21), (62, 20.6), (64.6, 21.2), (65.9, 22.6), (65.7, 26.6), (63.6, 28), (60.4, 28), (58, 26.7)],
	"arc": [(56.2, 27), (59.2, 27), (59.2, 30), (56.2, 29.4)],
	"thermes": [(56, 12.6), (59, 10.2), (63.6, 12.6), (63.4, 15.6), (60.2, 17), (56.6, 15.6)],
	"palais": [(50.2, 14.4), (52.4, 12.8), (55.6, 14.6), (55.4, 15.6), (52.2, 17)],
	"basilique_nord": [(63.8, 16), (65.4, 14.8), (66.6, 16), (72.4, 18.6), (72.2, 20.4), (66, 17.6)],
	"cirque": [(46.6, 32), (47.4, 31.8), (53.8, 34.2), (53.6, 36), (52.6, 36), (46.4, 33.4)],
	"temple_sud": [(58.4, 40), (60, 38.8), (62.4, 40.2), (62.4, 41.8), (60.8, 42.8), (58.4, 41.4)],
	"villa": [(2, 25.4), (3.6, 22), (8.2, 22.6), (6.4, 25.6)],
	"fort": [(66.8, 10.6), (69.8, 9.8), (72.2, 13), (69.4, 13.6)],
	"saint_paul": [(36, 45), (37, 42.6), (38.4, 43.6), (39, 45.4), (37, 46.4)],
	"cartouche": [(53, 22.6), (57, 22.6), (57, 23.6), (53, 23.6)],
	"griffon_no": [(0, 0), (16, 0), (6.4, 4), (6, 6), (3.6, 7), (3.4, 12.6), (2, 13), (0, 13)],
	"griffon_ne": [(70, 0), (88, 0), (88, 14), (85.4, 13), (84, 8), (82, 6), (81.6, 4)],
	"griffon_so": [(0, 34), (2.2, 34), (3.4, 38.4), (5, 41), (6.4, 43), (11, 44.4), (14, 48), (0, 48)],
	"griffon_se": [(88, 33.6), (85.6, 35), (84.6, 38), (86, 39.6), (82, 41.4), (81, 43.6), (76, 45), (74, 48), (88, 48)],
	"cadre": [(0, 0), (88, 0), (88, 48), (0, 48), (0, 46), (86, 46), (86, 2), (2, 2), (2, 46), (0, 46)],
}
TIBRE_AMONT = [(22.6, 6.4), (29.5, 6.8), (31, 7.4)]      # filet trop mince pour `EAU_CASE`
# Seuls passages d'un rempart ou du Tibre : suites de cases voisines.
PORTES = {
	"porte_du_nord": [(36, 7), (36, 8), (36, 9), (36, 10)],
	"porte_de_l_est": [(76, 29), (76, 30), (76, 31), (76, 32), (77, 33)],
	"porte_du_sud": [(46, 41), (45, 41), (45, 42), (45, 43), (45, 44)],
	"porte_du_vatican": [(10, 19), (10, 20), (10, 21), (10, 22)],
	"porte_du_janicule": [(16, 33), (17, 33), (18, 33), (19, 33)],
	"porte_du_trastevere": [(28, 35), (28, 36), (28, 37), (28, 38), (28, 39)],
}
PONTS = {
	"pont_du_borgo": [(31, 14), (32, 14), (33, 14), (34, 14), (35, 14)],
	"pont_saint_ange": [(20, 18), (21, 19), (22, 19), (23, 19), (24, 20)],
	"pont_du_milieu": [(27, 29), (28, 28), (29, 27), (30, 26)],
	"grand_pont": [(34, 27), (34, 28), (34, 29), (34, 30), (34, 31)],
	"pont_de_l_est": [(38, 32), (39, 32), (40, 31), (41, 31), (42, 31), (43, 31)],
	"pont_du_sud": [(32, 36), (33, 37), (34, 37), (35, 38), (36, 38), (37, 39)],
}
# Rues et passages dessinés, trop étroits ou trop ombrés pour la lecture : suites de cases voisines.
RUES = {
	"passetto": [(22, 14), (23, 15), (23, 16), (23, 17), (22, 18)],            # entre la colonnade et le château
	"arc_des_cloches": [(15, 19), (15, 18), (16, 18), (16, 17), (17, 17)],     # de la place à la cour du Vatican
	"cour_du_vatican": [(10, 19), (11, 19), (12, 19), (13, 19), (14, 19), (15, 19), (16, 19)],
	"pied_de_la_basilique": [(11, 19), (11, 18), (10, 17), (9, 17), (8, 18)],
	"borgo": [(24, 14), (25, 13), (26, 13), (27, 14), (28, 14), (29, 14), (30, 14)],
	"borgo_ruelles": [(24, 14), (23, 13), (22, 12)], "borgo_ruelles_2": [(26, 13), (25, 12)],
	"borgo_ruelles_3": [(28, 14), (28, 13), (27, 12)], "borgo_ruelles_4": [(30, 14), (31, 13), (30, 12), (29, 12)],
	"nord": [(36, 10), (37, 10), (37, 11), (38, 12), (38, 13), (39, 14), (39, 15)],
	"nord_2": [(37, 10), (38, 10), (39, 10), (40, 11), (41, 11), (42, 12), (42, 13)],
	"chemin_du_vatican": [(3, 20), (4, 21), (5, 21), (6, 21), (7, 22), (8, 22)],     # hors les murs, au pied du rempart
	"nord_est": [(68, 14), (67, 14), (66, 14), (65, 15), (64, 15), (63, 15), (62, 16)],
	"nord_est_2": [(62, 11), (62, 12), (62, 13), (63, 13), (64, 12), (65, 12), (66, 12)],
	"nord_est_3": [(63, 13), (64, 14), (64, 15)], "nord_est_4": [(68, 14), (68, 15), (67, 16)],
	"orient": [(72, 23), (73, 23), (74, 23), (75, 24), (76, 24), (77, 24), (78, 24), (79, 25), (80, 25)],
	"orient_2": [(80, 25), (79, 26), (78, 27), (77, 28), (76, 29)],
	"orient_3": [(71, 23), (71, 24), (72, 25), (72, 26), (73, 27), (73, 28), (74, 29), (75, 30), (76, 30)],
	"orient_4": [(79, 26), (80, 26), (81, 27), (82, 27), (83, 27)], "orient_5": [(78, 27), (79, 28), (80, 28)],
	"orient_6": [(73, 23), (73, 22), (74, 21), (74, 20), (73, 20), (72, 20)],
	"capitole_ouest": [(47, 31), (48, 31)], "capitole_est": [(53, 32), (54, 32), (55, 32)],
	"palatin_ouest": [(55, 32), (56, 32), (57, 33)], "palatin_est": [(62, 33), (61, 33), (60, 32)],
	"palatin_sud": [(58, 37), (58, 36), (58, 35)],
	"aventin_rue": [(46, 41), (47, 40), (48, 39), (49, 39), (50, 38), (51, 37), (52, 36)],
	"aventin_rue_2": [(52, 37), (52, 38), (52, 39), (53, 40), (54, 41), (55, 41), (56, 41)],
	"aventin_rue_3": [(64, 40), (65, 40), (66, 41), (67, 41), (68, 42), (69, 43), (70, 44)],
	"arche_de_l_aventin": [(64, 38), (64, 39), (63, 40)],
}
# Terre nue et collines, plus rousses que le pavé : lues avec `ROUGE_TERRE`.
TERRES = {
	"capitole": [(47.6, 31), (49, 28.4), (54, 28.4), (54.8, 31), (54.4, 34), (50, 33)],
	"palatin": [(56, 31), (60, 31), (62.4, 33), (64, 36.4), (61, 37.6), (57, 36.4)],
	"plateau_du_nord": [(50, 10), (58, 9.4), (57, 12), (50, 11.6)],
	"trastevere": [(28.6, 34.6), (32.6, 34.6), (32.6, 36.6), (28.6, 37.2)],
	"cour": [(6, 17), (10, 16), (16, 19), (15, 20), (6, 19)],
	"campagne_ouest": [(2, 20), (14, 21), (14, 30), (2, 30)],
	"campagne_est": [(77, 14), (86, 14), (86, 40), (74, 40), (72, 36), (86, 29), (77, 20)],
	"campagne_sud": [(46, 44.4), (57, 44), (59, 46), (39, 46), (40, 44)],
}


def pixel_de_sol(r, g, b, rouge=ROUGE_SOL) -> bool:
	return (r * 299 + g * 587 + b * 114) // 1000 >= GRIS_SOL and (r - g) < rouge * r and not pixel_d_eau(r, g, b)


def pixel_d_eau(r, g, b) -> bool:
	return g > r and b > r - 25 and r > 60


def segment(points, pas=0.1):
	"""PURE. Points tous les `pas` le long de la ligne brisée."""
	for (ax, ay), (bx, by) in zip(points, points[1:]):
		n = max(1, int(max(abs(bx - ax), abs(by - ay)) / pas))
		for i in range(n + 1):
			yield ax + (bx - ax) * i / n, ay + (by - ay) * i / n


def cases_du_rempart(epaisseur, crete):
	"""PURE. Cases sous la crête, sur `epaisseur`."""
	return {(int(x), int(y + epaisseur * k / 4)) for x, y in segment(crete) for k in range(5)}


def relier(cells, nav, clarte, interdites):
	"""Mute : chaque zone d'au moins `MIETTE` cases rejoint une plus grande par le chemin orthogonal le moins
	sombre, hors `interdites` ; une miette est effacée. Appelé portes fermées : dehors et dedans ne se mêlent pas."""
	restees = []
	while True:
		zone, tailles = grille_image.zones(cells, nav)
		par = {}
		for y in range(ROWS):
			for x in range(COLS):
				if cells[y][x] == 1:
					par.setdefault(zone[y][x], []).append((x, y))
		ordre = sorted(par.values(), key=lambda z: (-len(z), z))
		fait = False
		for i, z in enumerate(ordre[1:], 1):
			if len(z) < MIETTE:
				for x, y in z:
					cells[y][x] = 0
				continue
			if min(z) in restees:
				continue
			cible = {c for g in ordre[:i] for c in g}
			dist, prec, tas = {c: 0 for c in z}, {}, [(0, c) for c in z]
			heapq.heapify(tas)
			bout = None
			while tas:
				d, c = heapq.heappop(tas)
				if d > dist[c]:
					continue
				if c in cible:
					bout = c
					break
				for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
					v = (c[0] + dx, c[1] + dy)
					if not (0 <= v[0] < COLS and 0 <= v[1] < ROWS) or v in interdites or cells[v[1]][v[0]] == EAU:
						continue
					nd = d + (1 if cells[v[1]][v[0]] == 1 else 3 + (255 - clarte[v[1]][v[0]]) / 25)
					if nd < dist.get(v, 1e9):
						dist[v], prec[v] = nd, c
						heapq.heappush(tas, (nd, v))
			if bout is None or dist[bout] > 45:
				restees.append(min(z))
				continue
			chemin = [bout]
			while chemin[-1] in prec:
				chemin.append(prec[chemin[-1]])
			grille_traits.ouvrir_passages(cells, nav, [chemin])
			fait = True
			break
		if not fait:
			return


def relire(doc, image=IMAGE):
	"""Doc de la cité, `cells` et `nav` relus. L'image est lue par Pillow, tout le reste est déclaré."""
	from PIL import Image
	with Image.open(image) as im:
		im = im.convert("RGB")
		larg, haut = im.size
		o = im.tobytes()
		clarte = list(im.convert("L").resize((COLS, ROWS), Image.BOX).tobytes())
	clarte = [clarte[y * COLS:(y + 1) * COLS] for y in range(ROWS)]
	pixels = [(o[i], o[i + 1], o[i + 2]) for i in range(0, len(o), 3)]
	eau = [pixel_d_eau(*p) for p in pixels]
	terres = {(x, y) for y in range(ROWS) for x in range(COLS)
			  if any(grille_traits.dans_polygone(p, x, y) for p in TERRES.values())}
	sol = grille_traits.masque_rues(
		[pixel_de_sol(*p, ROUGE_TERRE if (i % larg // 16, i // larg // 16) in terres else ROUGE_SOL) for i, p in enumerate(pixels)],
		larg, haut, AIRE_SOL)

	cells, nav = [[0] * COLS for _ in range(ROWS)], {}
	for y in range(HORIZON, ROWS):
		for x in range(COLS):
			if sum(eau[py * larg + px] for py in range(y * 16, y * 16 + 16) for px in range(x * 16, x * 16 + 16)) >= EAU_CASE:
				cells[y][x] = EAU if x < MONTS_BLEUS else 0
	cases = {(x, y) for y in range(HORIZON, ROWS) for x in range(COLS)}
	for x, y in segment(TIBRE_AMONT):
		cells[int(y)][int(x)] = EAU
	grille_traits.grille_traits(cells, nav, sol, larg, haut, cases, SOL_CASE)

	fermees = {(x, y) for y in range(ROWS) for x in range(COLS)
			   if any(grille_traits.dans_polygone(p, x, y) for p in PLEINS.values())}
	for epaisseur, crete in REMPARTS.values():
		fermees |= {(x, y) for x, y in cases_du_rempart(epaisseur, crete) if cells[y][x] != EAU}
	grille_traits.fermer_anneau(cells, nav, fermees)
	portes, gonds = [*PORTES.values(), PONTS["pont_du_sud"]], seuils()
	ouverts = [*(p for n, p in PONTS.items() if n != "pont_du_sud"), *RUES.values()]
	grille_traits.ouvrir_passages(cells, nav, ouverts)
	grille_image.fermer_coins(cells, nav)
	grille_traits.ouvrir_passages(cells, nav, ouverts)
	for x, y in gonds:
		cells[y][x] = 0
	relier(cells, nav, clarte, fermees | gonds | {(x, y) for x in range(COLS) for y in range(HORIZON)})
	grille_traits.ouvrir_passages(cells, nav, portes)
	return dict(doc, cells=cells, nav=nav)


def joignables(cells, nav, depart, fermees=()):
	"""PURE. Cases atteintes à pied depuis `depart`, sans passer par `fermees`."""
	vues, pile = {tuple(depart)}, [tuple(depart)]
	while pile:
		x, y = pile.pop()
		for dx, dy in grille_image.VOISINS:
			c = (x + dx, y + dy)
			if c not in vues and c not in fermees and grille_image.pas_praticable(cells, nav, x, y, dx, dy):
				vues.add(c)
				pile.append(c)
	return vues


def seuils():
	"""PURE. Cases des portes et du pont du sud : fermées, elles séparent la ville de la campagne."""
	return {c for p in [*PORTES.values(), PONTS["pont_du_sud"]] for c in p[1:-1]}


def intra_muros(cells, nav):
	"""PURE. Cases de la ville : jointes à la place Saint-Pierre sans franchir une porte."""
	return joignables(cells, nav, PLACE_SAINT_PIERRE, seuils())
