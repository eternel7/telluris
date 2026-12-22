# dev/grille_nidaros.py
# Grilles DESSINÉES de la carte de Nidaros (86 × 48, 16 px la case) et de la cascade gelée (30 × 17), relevées à
# l'œil sur leurs images : `towns/nidaros_city01.webp`, `battle_maps/cascade_gelee_de_norvege01.webp`.
# Points en PIXELS de l'image (1376 × 768). PUR. Servi à dev/gen_nidaros.py ; aperçu : dev/tracer_chemins.py.
#
# Nidaros : dans l'enceinte tout est bâti (0) sauf les rues, la place, le quai et les pelouses ; dehors on marche
# partout sauf l'eau (5), les montagnes, les fermes et la palissade de Hlaðir. Le mur de l'ouest ferme la
# presqu'île : on entre par sa porte et par les deux ponts.

L, H, PX = 86, 48, 16
ENCEINTE = [(385, 150), (300, 200), (235, 290), (205, 330), (205, 400), (225, 450), (300, 490), (420, 520),
			(500, 550), (590, 590), (680, 612), (780, 610), (880, 590), (925, 575), (985, 480), (1035, 370),
			(1050, 290), (1085, 225), (1040, 185), (950, 165), (930, 90), (900, 60), (760, 110), (640, 170), (450, 100)]
FJORD = [(0, 0), (1376, 0), (1376, 100), (1290, 125), (1240, 160), (1205, 120), (1130, 100), (1060, 100), (1000, 118),
		 (930, 148), (760, 178), (640, 190), (470, 150), (410, 160), (385, 125), (340, 140), (270, 152), (200, 152),
		 (110, 140), (14, 105), (0, 105)]
RIVIERE = [(0, 440), (100, 466), (200, 490), (300, 522), (420, 562), (540, 600), (650, 630), (760, 645), (860, 638),
		   (940, 603), (1010, 542), (1045, 470), (1055, 400), (1060, 340), (1080, 285), (1130, 232), (1200, 190),
		   (1245, 140), (1240, 100)]
MONTAGNES = [[(690, 768), (815, 680), (880, 705), (960, 685), (1060, 618), (1130, 672), (1230, 640), (1330, 522),
			  (1376, 540), (1376, 768)]]
RUES = [
	(24, [(683, 345), (668, 215)]),                                              # la grand-rue du port
	(30, [(425, 160), (520, 190), (600, 212), (680, 208), (760, 205), (850, 188), (925, 172)]),   # le quai
	(20, [(925, 172), (985, 180), (1065, 187), (1125, 187)]),                    # le chemin de la pointe d'Eyrar
	(24, [(610, 362), (420, 357), (235, 352), (190, 348)]),                      # la rue de la porte de terre
	(20, [(630, 330), (500, 278), (420, 248), (335, 212)]), (18, [(375, 355), (395, 300), (420, 250), (435, 170)]),
	(20, [(740, 320), (810, 275), (890, 225), (945, 180)]), (24, [(755, 362), (900, 370), (1010, 376)]),
	(20, [(735, 395), (830, 480), (920, 568)]), (18, [(940, 372), (945, 305), (1000, 240), (1040, 215)]),
	(24, [(640, 398), (565, 480), (510, 550), (480, 585)]),
	(16, [(240, 360), (252, 420), (285, 440), (370, 485)]), (16, [(555, 408), (500, 445), (440, 485)]),
	(20, [(690, 395), (705, 430)]), (20, [(610, 555), (650, 440), (720, 440), (790, 490), (835, 550)]),
]
PLACE = ((683, 360), 78, 46)
PONTS = [(20, [(1000, 376), (1100, 380)]), (24, [(505, 555), (430, 625)])]
CHEMINS = [(20, [(1100, 380), (1165, 400), (1180, 412)])]                         # hors les murs, tout est ouvert
PALISSADE = [(1120, 335), (1225, 275), (1340, 330), (1210, 425)]                 # la halle de Hlaðir
FERMES = [(72, 192), (158, 214), (85, 255), (142, 300), (70, 375), (148, 412), (430, 660)]
MUR = [(393, 135), (300, 190), (240, 280), (213, 325), (205, 400), (222, 455), (300, 490), (420, 518)]
PORTE_DE_TERRE = [(12, [(176, 348), (240, 352)])]

CASCADE_L, CASCADE_H = 30, 17
FENTE, SENTIER = (18, 5), (14, 15)                                          # derrière la glace ; l'arrivée du sud


def dans(poly, px, py):
	"""Le point est-il dans le polygone ? (lancer de rayon)"""
	r = False
	for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
		if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
			r = not r
	return r


def _dist(px, py, a, b):
	(x1, y1), (x2, y2) = a, b
	dx, dy = x2 - x1, y2 - y1
	t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / float(dx * dx + dy * dy)))
	return ((px - x1 - t * dx) ** 2 + (py - y1 - t * dy) ** 2) ** 0.5


def _peindre(g, trait, points, valeur):
	for y in range(H):
		for x in range(L):
			cx, cy = (x + .5) * PX, (y + .5) * PX
			if any(_dist(cx, cy, a, b) <= trait / 2.0 for a, b in zip(points, points[1:])):
				g[y][x] = valeur


def _remplir(g, poly, valeur):
	for y in range(H):
		for x in range(L):
			if dans(poly, (x + .5) * PX, (y + .5) * PX):
				g[y][x] = valeur


def nidaros():
	g = [[1] * L for _ in range(H)]
	for m in MONTAGNES:
		_remplir(g, m, 0)
	_peindre(g, 58, RIVIERE, 5)
	_remplir(g, FJORD, 5)
	_remplir(g, ENCEINTE, 0)
	_peindre(g, 26, MUR, 0)
	_remplir(g, PALISSADE, 0)
	for x, y in FERMES:
		_remplir(g, [(x - 24, y - 16), (x + 24, y - 16), (x + 24, y + 16), (x - 24, y + 16)], 0)
	for trait, pts in RUES + PONTS + CHEMINS:
		_peindre(g, trait, pts, 1)
	(cx, cy), rx, ry = PLACE
	for y in range(H):
		for x in range(L):
			if (((x + .5) * PX - cx) / rx) ** 2 + (((y + .5) * PX - cy) / ry) ** 2 <= 1:
				g[y][x] = 1
	for trait, pts in PORTE_DE_TERRE:
		_peindre(g, trait, pts, 1)
	for y in range(H):
		for x in range(L):
			if x in (0, L - 1) or y in (0, H - 1):                                 # le cadre du parchemin
				g[y][x] = 0
	return seule_region(g, (42, 22))


def seule_region(g, depart):
	"""Ne garde libre que ce qu'on atteint depuis `depart` (un trou au milieu d'un taillis n'est pas une clairière)."""
	vus, pile = {tuple(depart)}, [tuple(depart)]
	while pile:
		x, y = pile.pop()
		for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
			c = (x + dx, y + dy)
			if 0 <= c[1] < len(g) and 0 <= c[0] < len(g[0]) and g[c[1]][c[0]] == 1 and c not in vus:
				vus.add(c)
				pile.append(c)
	return [[v if v != 1 or (x, y) in vus else 0 for x, v in enumerate(l)] for y, l in enumerate(g)]


def cascade():
	"""Falaise, sapins et rochers à 0, le lac gelé à 5 ; on entre par le bas, la fente est au pied de la glace."""
	murs = {
		0: [(0, 29)], 1: [(0, 29)], 2: [(0, 29)], 3: [(0, 29)], 4: [(0, 17), (19, 29)],
		5: [(0, 17), (19, 29)], 6: [(0, 17), (19, 29)],
		7: [(0, 7), (16, 17), (20, 20), (22, 29)], 8: [(0, 1), (5, 7), (15, 17), (23, 25), (27, 29)],
		9: [(1, 4), (8, 9), (11, 13), (14, 14), (21, 22), (26, 29)],
		10: [(0, 4), (8, 9), (11, 13), (17, 18), (19, 20), (21, 21), (26, 29)],
		11: [(0, 8), (10, 13), (17, 20), (25, 26), (27, 29)], 12: [(0, 6), (7, 12), (16, 20), (23, 29)],
		13: [(0, 5), (8, 11), (17, 18), (22, 25), (26, 29)], 14: [(0, 6), (7, 11), (21, 25), (26, 29)],
		15: [(0, 6), (7, 12), (19, 25), (26, 29)], 16: [(0, 6), (7, 12), (19, 25), (27, 29)],
	}
	g = [[1] * CASCADE_L for _ in range(CASCADE_H)]
	for y, spans in {7: [(12, 16)], 8: [(12, 16)], 9: [(12, 14)]}.items():
		for a, b in spans:
			for x in range(a, b + 1):
				g[y][x] = 5
	for y, spans in murs.items():
		for a, b in spans:
			for x in range(a, b + 1):
				if g[y][x] != 5:
					g[y][x] = 0
	return seule_region(g, FENTE)
