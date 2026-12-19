"""Grille d'une cité lue par MATIÈRES (pur, sans dépendance) — 0, 1 et 5 d'abord, nav ensuite.

POURQUOI : la lecture par couleur moyenne de case (`grille_image`) confond la pierre claire d'un
rempart avec une rue claire et terne. Son tracé des rues ouvre alors le chemin de ronde, la
moitié éclairée des tours, les flancs rocheux d'une colline — et l'enceinte n'est fermée que
par des murs nav. Ici, chaque SOUS-CASE (quelques pixels) reçoit une matière, et la case se
décide sur la part de chacune. Règle de l'Auteur (22/10/2026) :
  1. d'abord les cases : pierre, toits, roche → 0 ; herbe, terre → 1 ; eau → 5 ;
  2. une rivière coupée par une teinte proche de la sienne est une rivière : on la recoud ;
  3. les nav ne CORRIGENT qu'un rempart trop fin pour faire une case pleine, entre le dedans
     et le dehors — jamais un mur devant une case à 0, jamais au milieu d'un pré.
  Le chemin de ronde est pour les soldats : jamais un passage.

Matières (couleur Lab moyenne de la sous-case + écart-type de sa clarté, la « texture ») :
  vegetation · eau · pierre (claire et texturée : joints des moellons) · terre (claire, jaune,
  lisse : rue, terre battue) · roche (couleur de terre mais texturée : falaise, éboulis) ·
  sombre (toits, ombres, colombages, encre) · autre.
  ⚠️ L'ombre bleutée d'une tour ou d'un toit d'ardoise a la couleur de l'eau : une tache d'eau
  n'est gardée que si la VÉGÉTATION en borde la plus grande part (`eau_bord_vegetal`).

Seuils dans `REGLES_MATIERES`, calibrés sur towns/camelot_capital.webp (illustration peinte à
dominante chaude) ; la clarté L va de 0 à 100, a et b sont les axes vert-rouge et bleu-jaune.
"""

LAB_REF = (0.9505, 1.0, 1.089)
_LIN = [((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92
	for c in range(256)]

VEGETATION, EAU, PIERRE, TERRE, ROCHE, SOMBRE, AUTRE = (
	"vegetation", "eau", "pierre", "terre", "roche", "sombre", "autre")
MATIERES = (VEGETATION, EAU, PIERRE, TERRE, ROCHE, SOMBRE, AUTRE)
PRATICABLES = (VEGETATION, TERRE)
PLEINES = (PIERRE, ROCHE, SOMBRE)

REGLES_MATIERES = {
	"sous_case": 4,              # px par côté de sous-case
	"veg_a_max": -3.0,           # a* < : vert
	"veg_b_min": 12.0,           # b* > : pas un gris bleuté
	"eau_b_max": 12.0,           # b* < : bleu ou gris froid
	"eau_l_min": 35.0,           # plus clair que l'encre
	"sombre_l_max": 45.0,        # toits, ombres, colombages
	"pierre_l_min": 62.0,        # pierre éclairée…
	"texture_min": 4.5,          # …texturée (joints) ; en dessous, surface lisse
	"terre_l_min": 52.0,
	"terre_b_min": 22.0,
	"terre_a_min": -3.0,
	"eau_bord_vegetal": 0.55,    # part du pourtour d'une tache d'eau bordée de végétation
	"eau_taille_min": 6,         # sous-cases : en dessous, un reflet
	# Case : parts des matières parmi ses sous-cases.
	"case_eau": 0.40,
	"case_praticable": 0.55,
	"case_pleine_max": 0.30,
	# Corrections d'une grille proposée (`corriger`).
	"case_pierre": 0.30,         # part de pierre qui ferme une case (rempart, tour)
	"case_toit": 0.75,           # part de sombre…
	"toit_ecart_max": 7.0,       # …UNIE : un toit ; bigarrée (> ce seuil) : une foule
	"case_franche": 0.85,        # herbe + terre qui rouvre une case hors de l'enceinte…
	"case_franche_pleine_max": 0.05,  # …sans pierre, roche ni sombre
	# Cité à enceinte déclarée (`proposer_cite`).
	"dedans_uni_ecart": 7.0,     # au dedans, case UNIE (écart <)…
	"dedans_uni_sol": 0.5,       # …d'herbe, terre ou roche, hors rue tracée : talus, falaise
	"tour_part": 0.6,            # pierre + ombre + autre d'une case du dehors collée au rempart
	"marge_pierre": 6.0,         # coût de creuser une case de pierre (`relier_zones`)
	"marge_toit": 4.0,           # … un toit
	# Strate du cœur (`creuser_coeur`) : ressemblance au pavé d'une sous-case.
	"sol_l_bas": 35.0,           # clarté sous laquelle ce n'est plus du pavé…
	"sol_l_haut": 65.0,          # …et au-dessus de laquelle c'en est pleinement
	"sol_a_max": 9.0,            # plus rouge : une tuile
	"sol_b_min": 10.0,           # plus froid : une ardoise
	"sol_hors_teinte": 0.15,     # ce qu'il reste à une sous-case hors teinte
	"sol_clair": 0.6,            # sous-case de pavé franc
	"place_part": 0.45,          # part de pavé franc qui fait une place
	"place_cases_min": 2,        # tache de places reliée en tant que telle
	"sol_cout": 30.0,            # coût de creuser une sous-case qui n'a rien d'un pavé
	"percee_cases": 4,           # cases ouvertes de l'arche d'une porte vers le cœur
	# Traits (cel shading) et strate du dehors.
	"trait_gris": 45,            # gris < : pixel d'ENCRE (gros trait noir)
	"sol_px_l_min": 40.0,        # pixel de terre ou de pavé : assez clair…
	"toit_ardoise_l_max": 55.0,  # ardoise : froide et pas trop claire
	"toit_ombre_l_max": 25.0,    # ombre profonde (sous un toit)
	"dehors_sol_min": 0.45,      # part de pixels de sol qui ouvre une case du dehors…
	"dehors_toit_max": 0.25,     # …avec au plus cette part de toit
	"dehors_garder_min": 30,     # composante sans ancre gardée à partir de cette taille
	"encre_cout": 40.0,          # coût de creuser une sous-case faite d'encre
	"routes_max": 3,             # routes de porte à porte au plus…
	"route_allonge_max": 1.6,    # …chacune au plus ce facteur de la plus courte
	# Rivière : trou maximal recousu (cases) et écart de teinte toléré sur le trou.
	"riviere_trou_max": 4,
	"riviere_ecart_b": 10.0,
}


def lab(rgb):
	"""(L, a, b) d'un pixel sRGB."""
	r, g, b = (_LIN[int(v)] for v in rgb[:3])
	x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / LAB_REF[0]
	y = (0.2126 * r + 0.7152 * g + 0.0722 * b) / LAB_REF[1]
	z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / LAB_REF[2]

	def f(t):
		return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
	fx, fy, fz = f(x), f(y), f(z)
	return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def sous_cases(pixels, largeur, hauteur, k):
	"""Grille de sous-cases k×k px : [(L, a, b, texture)] par ligne. `pixels` = liste plate
	de (r, g, b) ligne à ligne (Pillow `getdata`). Le bord qui ne fait pas k px est ignoré."""
	sc_l, sc_h = largeur // k, hauteur // k
	cache = {}
	grille = []
	for sy in range(sc_h):
		ligne = []
		for sx in range(sc_l):
			sl = sa = sb = sl2 = 0.0
			for dy in range(k):
				base = (sy * k + dy) * largeur + sx * k
				for dx in range(k):
					px = pixels[base + dx]
					v = cache.get(px)
					if v is None:
						v = cache[px] = lab(px)
					sl += v[0]
					sa += v[1]
					sb += v[2]
					sl2 += v[0] * v[0]
			n = k * k
			moy = sl / n
			ligne.append((moy, sa / n, sb / n, max(0.0, sl2 / n - moy * moy) ** 0.5))
		grille.append(ligne)
	return grille


def classer(sc, regles=None) -> str:
	"""Matière d'une sous-case (L, a, b, texture)."""
	r = {**REGLES_MATIERES, **(regles or {})}
	L, a, b, tex = sc
	if a < r["veg_a_max"] and b > r["veg_b_min"]:
		return VEGETATION
	if b < r["eau_b_max"] and L > r["eau_l_min"]:
		return EAU
	if L < r["sombre_l_max"]:
		return SOMBRE
	terreuse = L >= r["terre_l_min"] and b >= r["terre_b_min"] and a > r["terre_a_min"]
	if terreuse:
		return ROCHE if tex > r["texture_min"] else TERRE
	if L >= r["pierre_l_min"] and tex > r["texture_min"]:
		return PIERRE
	return AUTRE


def _composantes(masque):
	"""Composantes 4-connexes des cellules vraies d'une matrice booléenne."""
	h, w = len(masque), len(masque[0])
	vues, sortie = set(), []
	for y in range(h):
		for x in range(w):
			if masque[y][x] and (x, y) not in vues:
				pile, comp = [(x, y)], []
				vues.add((x, y))
				while pile:
					cx, cy = pile.pop()
					comp.append((cx, cy))
					for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
						if 0 <= nx < w and 0 <= ny < h and masque[ny][nx] and (nx, ny) not in vues:
							vues.add((nx, ny))
							pile.append((nx, ny))
				sortie.append(comp)
	return sortie


def matieres(grille_sc, regles=None):
	"""Matrice des matières des sous-cases, eau VALIDÉE par son bord végétal."""
	r = {**REGLES_MATIERES, **(regles or {})}
	mat = [[classer(sc, r) for sc in ligne] for ligne in grille_sc]
	h, w = len(mat), len(mat[0])
	for comp in _composantes([[m == EAU for m in ligne] for ligne in mat]):
		dedans = set(comp)
		bord = [mat[ny][nx] for x, y in comp
			for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
			if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in dedans]
		vegetal = sum(1 for m in bord if m == VEGETATION) / max(1, len(bord))
		if len(comp) < r["eau_taille_min"] or vegetal < r["eau_bord_vegetal"]:
			for x, y in comp:
				mat[y][x] = SOMBRE
	return mat


def parts_par_case(mat, cols, rows):
	"""{matière: part} de chaque case : la grille de sous-cases est répartie sur cols×rows."""
	h, w = len(mat), len(mat[0])
	sortie = []
	for y in range(rows):
		ligne = []
		y0, y1 = y * h // rows, max(y * h // rows + 1, (y + 1) * h // rows)
		for x in range(cols):
			x0, x1 = x * w // cols, max(x * w // cols + 1, (x + 1) * w // cols)
			compte = {}
			for sy in range(y0, y1):
				for sx in range(x0, x1):
					m = mat[sy][sx]
					compte[m] = compte.get(m, 0) + 1
			n = sum(compte.values())
			ligne.append({m: c / n for m, c in compte.items()})
		sortie.append(ligne)
	return sortie


def lecture(grille_sc, cols, rows, regles=None):
	"""Ce que dit l'image de chaque case : `{parts, ecart, b}` — parts des matières, écart-type
	de la clarté ENTRE ses sous-cases (un toit est uni, une place noire de monde est bigarrée),
	teinte b* moyenne (pour juger un trou de rivière)."""
	mat = matieres(grille_sc, regles)
	parts = parts_par_case(mat, cols, rows)
	h, w = len(grille_sc), len(grille_sc[0])
	sortie = []
	for y in range(rows):
		ligne = []
		y0, y1 = y * h // rows, max(y * h // rows + 1, (y + 1) * h // rows)
		for x in range(cols):
			x0, x1 = x * w // cols, max(x * w // cols + 1, (x + 1) * w // cols)
			ls = [grille_sc[sy][sx][0] for sy in range(y0, y1) for sx in range(x0, x1)]
			bs = [grille_sc[sy][sx][2] for sy in range(y0, y1) for sx in range(x0, x1)]
			moy = sum(ls) / len(ls)
			ligne.append({"parts": parts[y][x], "b": sum(bs) / len(bs),
				"ecart": (sum((v - moy) ** 2 for v in ls) / len(ls)) ** 0.5})
		sortie.append(ligne)
	return sortie


def corriger(cells, lect, masque=None, regles=None) -> dict:
	"""Corrige une grille proposée (`grille_image.proposer`, après le tracé des rues et AVANT
	la fermeture de l'enceinte) par ce que disent les matières. Mute `cells` ; renvoie les
	comptes. Le tracé des rues reste la source des passages entre les maisons (une place noire
	de monde ne se lit pas à la couleur) ; les matières ne font que :
	- poser l'eau (5) là où elle est, et retirer le 5 là où il n'y en a pas ;
	- fermer (0) la PIERRE (rempart, tour, chemin de ronde : réservé aux soldats) ;
	- fermer (0) un TOIT : case sombre et UNIE (`toit_ecart_max`) ;
	- rouvrir (1) la terre franche et l'herbe pure, HORS de l'enceinte et de ses abords
	  (bourg, prés) — jamais au dedans, où le rempart doit tenir."""
	r = {**REGLES_MATIERES, **(regles or {})}
	rows, cols = len(cells), len(cells[0])

	def pres_enceinte(x, y):
		return masque and any(0 <= x + dx < cols and 0 <= y + dy < rows and masque[y + dy][x + dx]
			for dx in (-1, 0, 1) for dy in (-1, 0, 1))
	comptes = {"eau": 0, "pierre": 0, "toit": 0, "rouvertes": 0}
	for y in range(rows):
		for x in range(cols):
			c = lect[y][x]
			p = c["parts"]
			eau = p.get(EAU, 0)
			praticable = sum(p.get(m, 0) for m in PRATICABLES)
			if eau >= r["case_eau"]:
				comptes["eau"] += cells[y][x] != 5
				cells[y][x] = 5
				continue
			if cells[y][x] == 5:
				cells[y][x] = 1 if praticable >= r["case_praticable"] else 0
			if cells[y][x] == 1 and p.get(PIERRE, 0) >= r["case_pierre"]:
				cells[y][x] = 0
				comptes["pierre"] += 1
			elif cells[y][x] == 1 and p.get(SOMBRE, 0) >= r["case_toit"] and c["ecart"] <= r["toit_ecart_max"]:
				cells[y][x] = 0
				comptes["toit"] += 1
			elif (cells[y][x] == 0 and praticable >= r["case_franche"]
					and sum(p.get(m, 0) for m in PLEINES) <= r["case_franche_pleine_max"]
					and not pres_enceinte(x, y)):
				cells[y][x] = 1
				comptes["rouvertes"] += 1
	return comptes


def cases(parts, regles=None):
	"""0 / 1 / 5 de chaque case d'après la part de ses matières."""
	r = {**REGLES_MATIERES, **(regles or {})}
	sortie = []
	for ligne in parts:
		out = []
		for p in ligne:
			eau = p.get(EAU, 0)
			praticable = sum(p.get(m, 0) for m in PRATICABLES)
			pleine = sum(p.get(m, 0) for m in PLEINES)
			if eau >= r["case_eau"]:
				out.append(5)
			elif praticable >= r["case_praticable"] and pleine <= r["case_pleine_max"]:
				out.append(1)
			else:
				out.append(0)
		sortie.append(out)
	return sortie


def b_moyen_par_case(grille_sc, cols, rows):
	"""b* moyen de chaque case (teinte bleu-jaune), pour juger un trou de rivière."""
	h, w = len(grille_sc), len(grille_sc[0])
	sortie = []
	for y in range(rows):
		ligne = []
		y0, y1 = y * h // rows, max(y * h // rows + 1, (y + 1) * h // rows)
		for x in range(cols):
			x0, x1 = x * w // cols, max(x * w // cols + 1, (x + 1) * w // cols)
			vals = [grille_sc[sy][sx][2] for sy in range(y0, y1) for sx in range(x0, x1)]
			ligne.append(sum(vals) / len(vals))
		sortie.append(ligne)
	return sortie


def _ligne(a, b):
	"""Cases d'un segment (Bresenham), extrémités comprises."""
	(x0, y0), (x1, y1) = a, b
	dx, dy = abs(x1 - x0), -abs(y1 - y0)
	sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
	err, out = dx + dy, []
	while True:
		out.append((x0, y0))
		if (x0, y0) == (x1, y1):
			return out
		e2 = 2 * err
		if e2 >= dy:
			err += dy
			x0 += sx
		if e2 <= dx:
			err += dx
			y0 += sy


def recoudre_rivieres(cells, b_case, regles=None) -> list:
	"""Recoud deux étendues d'eau séparées par un trou court dont la teinte reste proche de
	celle de l'eau (Auteur : « les nuances de couleur sont faibles entre le point d'arrêt et le
	point de recommencement, c'est sûrement qu'en réalité il y a vraiment une rivière »).
	Mute `cells` ; renvoie les cases passées à 5."""
	r = {**REGLES_MATIERES, **(regles or {})}
	rows, cols = len(cells), len(cells[0])
	comps = _composantes([[v == 5 for v in ligne] for ligne in cells])
	if len(comps) < 2:
		return []
	b_eau = sum(b_case[y][x] for comp in comps for x, y in comp) / sum(len(c) for c in comps)
	trou_max = r["riviere_trou_max"]
	recousues = []
	for i in range(len(comps)):
		for j in range(i + 1, len(comps)):
			meilleur = None
			for a in comps[i]:
				for b in comps[j]:
					d = max(abs(a[0] - b[0]), abs(a[1] - b[1]))
					if d <= trou_max + 1 and (meilleur is None or d < meilleur[0]):
						meilleur = (d, a, b)
			if meilleur is None:
				continue
			trou = [c for c in _ligne(meilleur[1], meilleur[2]) if cells[c[1]][c[0]] != 5]
			if trou and all(abs(b_case[y][x] - b_eau) <= r["riviere_ecart_b"] for x, y in trou):
				for x, y in trou:
					cells[y][x] = 5
				recousues += trou
	return recousues


def poser_ponts(cells, parts) -> list:
	"""Un pont est une case non praticable, sans pierre, qui a de l'eau sur deux côtés opposés
	et de la terre ferme sur les deux autres : elle redevient praticable. Renvoie les cases."""
	rows, cols = len(cells), len(cells[0])

	def v(x, y):
		return cells[y][x] if 0 <= x < cols and 0 <= y < rows else None
	ponts = []
	for y in range(rows):
		for x in range(cols):
			if cells[y][x] != 0 or parts[y][x].get(PIERRE, 0) > 0.2:
				continue
			for (ax, ay), (bx, by) in (((0, -1), (0, 1)), ((-1, 0), (1, 0)),
					((-1, -1), (1, 1)), ((1, -1), (-1, 1))):
				eau = v(x + ax, y + ay) == 5 and v(x + bx, y + by) == 5
				# Terre ferme dans l'axe perpendiculaire.
				px, py = -ay, ax
				qx, qy = ay, -ax
				terre = v(x + px, y + py) == 1 or v(x + qx, y + qy) == 1
				if eau and terre:
					ponts.append((x, y))
					break
	for x, y in ponts:
		cells[y][x] = 1
	return ponts


# ── Cité à enceinte DÉCLARÉE ────────────────────────────────────────────────────
# Le polygone de l'enceinte (cases, sur la CRÊTE du mur, comme `grille_traits`) est la seule
# donnée qu'on ne devine pas : la fermeture du bâti (`grille_image.detecter_enceinte`) avale
# les faubourgs collés au mur. Tout le reste se calcule.

def polygone_cases(poly) -> set:
	"""Cases du contour fermé d'un polygone (segments de Bresenham)."""
	cases_ = set()
	for i, a in enumerate(poly):
		cases_.update(_ligne(tuple(a), tuple(poly[(i + 1) % len(poly)])))
	return cases_


def dedans_polygone(poly, cols, rows) -> list:
	"""[y][x] vrai si le CENTRE de la case est dans le polygone (règle pair-impair)."""
	pts = [(x + 0.5, y + 0.5) for x, y in poly]
	sortie = []
	for y in range(rows):
		ligne = []
		for x in range(cols):
			px, py, dedans = x + 0.5, y + 0.5, False
			for i, (x1, y1) in enumerate(pts):
				x2, y2 = pts[(i + 1) % len(pts)]
				if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
					dedans = not dedans
			ligne.append(dedans)
		sortie.append(ligne)
	return sortie


_VOISINS8 = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def _voisine_de(x, y, ensemble, cols, rows) -> bool:
	return any((x + dx, y + dy) in ensemble for dx, dy in _VOISINS8
		if 0 <= x + dx < cols and 0 <= y + dy < rows)


def marges(lect, regles=None) -> list:
	"""Coût de creuser chaque case pour `grille_image.relier_zones` : la pierre et les toits
	coûtent cher, une rue animée presque rien."""
	r = {**REGLES_MATIERES, **(regles or {})}
	sortie = []
	for ligne in lect:
		out = []
		for c in ligne:
			p = c["parts"]
			if p.get(PIERRE, 0) >= r["case_pierre"]:
				out.append(r["marge_pierre"])
			elif p.get(SOMBRE, 0) >= r["case_toit"] and c["ecart"] <= r["toit_ecart_max"]:
				out.append(r["marge_toit"])
			else:
				out.append(0.0)
		sortie.append(out)
	return sortie


def proposer_cite(cells, rues, lect, enceinte, pleins=(), cadre=None, regles=None,
		regles_grille=None, chemins=(), grille_sc=None, portes=(), masques=None,
		ancres_dehors=(), portes_imposees=()) -> dict:
	"""Grille d'une cité à enceinte déclarée, à partir de la proposition de `grille_image`
	(SANS enceinte devinée, sans nav, sans passages : `cells` et la liste `rues` du tracé).

	1. matières (`corriger`, avec l'enceinte comme garde) : eau, pierre, toits, terre franche
	   hors les murs ;
	2. au dedans, une étendue UNIE d'herbe, de terre ou de roche qui n'est pas une rue tracée
	   passe à 0 : talus, falaise, jardin (une rue est bigarrée, une place animée aussi) ;
	3. `pleins` (polygones déclarés : monuments qui sont des LIEUX, pas des toits où marcher ;
	   reliefs — une pente se lit comme une place, mi-herbe mi-ombre) → 0, puis `chemins`
	   (lignes brisées déclarées : la rampe qui monte au fort) → 1 ;
	4. le REMPART : la ligne du polygone, et une case vers l'intérieur — dans une vue
	   cavalière, c'est le chemin de ronde, réservé aux soldats ; une case du dehors collée au
	   rempart et faite de pierre ou d'ombre (la tour) aussi ;
	5. îlots reliés côté par côté (`grille_image.relier_zones`, coût des matières), jamais à
	   travers le rempart ni le cadre ;
	6. nav : SEULEMENT un pas qui enjambe la ligne du rempart entre deux cases praticables
	   (en diagonale, le mur est trop fin pour une case pleine) — un seul côté, celui du dedans ;
	7. rivière recousue, ponts rouverts.
	`grille_sc` (sous-cases de l'image) : STRATE DU CŒUR indépendante (Auteur) — le dedans
	repart de 0, sans rien garder du tracé commun, et ses rues sont CREUSÉES
	(`creuser_coeur`) entre les portes, les places et le pied des `chemins` déclarés ; l'étape 2
	ne sert plus. `portes` : centres des arches (x, y), ou (x, y, dx, dy) pour imposer la
	direction de la percée vers le dedans (défaut : le centre du polygone) ; chaque porte
	reçoit sa case dehors et sa case dedans au plus près, et le rapport dit si l'on va de chacune à chacune (`portes_reliees`) —
	contrôle AUTOMATIQUE de toute grille de cité.
	`masques` (`masques_pixels` : encre, sol, toit) : les TRAITS du cel shading. Le dehors est
	relu par `lire_dehors` (sol contre toit, au pixel) puis ÉLAGUÉ (`elaguer` : un morceau que
	de gros traits isolent, sans ancre — `ancres_dehors`, cases dehors des portes — et petit,
	mène nulle part) ; l'encre entre dans le coût du creusement du cœur, qui trace jusqu'à
	`routes_max` routes de porte à porte ; `relier_zones` n'est plus appelé (il creusait à
	travers les traits).
	`portes_imposees` : [(case dehors | None, case dedans | None)] alignées sur `portes` — les
	cases VALIDÉES par l'Auteur (« gravées dans le marbre ») : posées telles quelles, forcées
	praticables (même dans le chemin de ronde), ancres du creusement ; une porte dont la case
	dedans est imposée n'a pas de percée.
	Ne mute pas `cells`. Rend `{cells, nav, dedans, anneau, portes, rapport}`."""
	from utils import grille_image
	from utils.lieux import VALID_MOVES
	r = {**REGLES_MATIERES, **(regles or {})}
	rows, cols = len(cells), len(cells[0])
	cells = [list(ligne) for ligne in cells]
	rues = {tuple(c) for c in (rues or [])}
	dedans = dedans_polygone(enceinte, cols, rows)
	rapport = {"matieres": corriger(cells, lect, dedans, regles)}

	epures = 0
	for y in range(rows):
		for x in range(cols):
			if not dedans[y][x] or cells[y][x] != 1:
				continue
			if grille_sc is not None:
				cells[y][x] = 0      # strate du cœur : on repart de rien
				continue
			c = lect[y][x]
			p = c["parts"]
			sol_ = p.get(VEGETATION, 0) + p.get(TERRE, 0) + p.get(ROCHE, 0)
			if (x, y) not in rues and c["ecart"] < r["dedans_uni_ecart"] and sol_ >= r["dedans_uni_sol"]:
				cells[y][x] = 0
				epures += 1
	rapport["talus"] = epures
	monuments = set()

	pleines = 0
	for poly in pleins:
		masque = dedans_polygone(poly, cols, rows)
		for x, y in polygone_cases(poly):
			if 0 <= x < cols and 0 <= y < rows:
				masque[y][x] = True
		for y in range(rows):
			for x in range(cols):
				if masque[y][x]:
					monuments.add((x, y))
					if cells[y][x] != 0:
						cells[y][x] = 0
						pleines += 1
	rapport["monuments"] = pleines
	ouverts = set()
	for trace in chemins:
		for i in range(len(trace) - 1):
			ouverts.update(_ligne(tuple(trace[i]), tuple(trace[i + 1])))
	for x, y in ouverts:
		if 0 <= x < cols and 0 <= y < rows:
			cells[y][x] = 1
	rapport["chemins"] = len(ouverts)

	anneau = {(x, y) for x, y in polygone_cases(enceinte) if 0 <= x < cols and 0 <= y < rows}
	ronde = {(x, y) for y in range(rows) for x in range(cols)
		if dedans[y][x] and (x, y) not in anneau and _voisine_de(x, y, anneau, cols, rows)}
	tours = set()
	for y in range(rows):
		for x in range(cols):
			if dedans[y][x] or (x, y) in anneau or not _voisine_de(x, y, anneau, cols, rows):
				continue
			p = lect[y][x]["parts"]
			if p.get(PIERRE, 0) + p.get(SOMBRE, 0) + p.get(AUTRE, 0) >= r["tour_part"]:
				tours.add((x, y))
	for x, y in anneau | ronde | tours:
		cells[y][x] = 0
	rapport["rempart"] = {"anneau": len(anneau), "chemin_de_ronde": len(ronde), "tours": len(tours)}

	# Percée de chaque porte : de l'arche vers le cœur de la cité (centre du polygone), le
	# chemin de ronde et les tours s'ouvrent sur `percee_cases` — une porte est un passage à
	# travers le rempart, la rue qui en sort n'est pas un chemin de ronde. La LIGNE du mur
	# reste fermée : c'est la porte de rempart (connexion) qui la fait franchir.
	cx_ = sum(x for x, _y in enceinte) / len(enceinte) + 0.5
	cy_ = sum(y for _x, y in enceinte) / len(enceinte) + 0.5
	percees = []
	portes = [tuple(p) for p in portes]
	imposees = list(portes_imposees) + [(None, None)] * (len(portes) - len(portes_imposees))
	for porte, (_imp_dehors, imp_dedans) in zip(portes, imposees):
		if imp_dedans:
			c = tuple(imp_dedans)
			ronde.discard(c)
			tours.discard(c)
			cells[c[1]][c[0]] = 1
			percees.append([c])
			continue
		px, py = porte[0], porte[1]
		# Direction déclarée (dx, dy) en 3e et 4e place, sinon vers le centre de la cité.
		dx_, dy_ = (porte[2], porte[3]) if len(porte) >= 4 else (cx_ - px, cy_ - py)
		n_ = (dx_ * dx_ + dy_ * dy_) ** 0.5 or 1.0
		ouvre = []
		for k in range(1, r["percee_cases"] + 1):
			c = (int(px + dx_ / n_ * k), int(py + dy_ / n_ * k))
			if 0 <= c[0] < cols and 0 <= c[1] < rows and dedans[c[1]][c[0]] and c not in anneau:
				ouvre.append(c)
		for c in ouvre:
			ronde.discard(c)
			tours.discard(c)
			if c not in monuments:
				cells[c[1]][c[0]] = 1
		percees.append(ouvre)
	rapport["percees"] = percees

	ferme = anneau | ronde | (monuments - ouverts)

	def plus_proche(centre, dedans_voulu, admise):
		cand = [(x, y) for y in range(rows) for x in range(cols)
			if dedans[y][x] == dedans_voulu and (x, y) not in ferme and admise(x, y)]
		return min(cand, key=lambda c: ((c[0] + 0.5 - centre[0]) ** 2 + (c[1] + 0.5 - centre[1]) ** 2,
			c[1], c[0])) if cand else None

	if grille_sc is not None:
		interdites_coeur = [[(x, y) in ferme or bool(cadre and cadre[y][x]) for x in range(cols)]
			for y in range(rows)]
		ancres = [o[-1] if o else plus_proche(p[:2], True, lambda x, y: True)
			for o, p in zip(percees, portes)]
		ancres = [c for c in ancres if c]
		encre_sc = encre_par_sous_case(masques, r["sous_case"]) if masques else None
		n_portes = len(ancres)
		ancres += [tuple(t[0]) for t in chemins if t]
		coeur = creuser_coeur(grille_sc, cols, rows, dedans, interdites_coeur, ancres, regles,
			encre_sc=encre_sc, portes_ancres=n_portes)
		for x, y in coeur["cases"]:
			cells[y][x] = 1
		rapport["coeur"] = {"places": len(coeur["places"]), "rues_creusees": len(coeur["chemins"]),
			"cases": len(coeur["cases"]), "isolees": coeur["isolees"], "routes": coeur["routes"]}

	dehors_cases = [(x, y) for y in range(rows) for x in range(cols)
		if not dedans[y][x] and (x, y) not in anneau and (x, y) not in tours
		and not (cadre and cadre[y][x])]
	if masques:
		pixels_case = parts_pixels(masques, cols, rows)
		rapport["dehors"] = lire_dehors(cells, dehors_cases, pixels_case, lect, regles)

	interdites = [[(x, y) in anneau or (x, y) in ronde or bool(cadre and cadre[y][x])
		for x in range(cols)] for y in range(rows)]
	cotes = [[1 if dedans[y][x] else 0 for x in range(cols)] for y in range(rows)]
	if not masques:
		cells, _nav, relie = grille_image.relier_zones(cells, {}, marges(lect, regles), cotes,
			grille_image.regles_de("ville", regles_grille), murs_nav=False, interdites=interdites)
		rapport["passages"] = len(relie["passages"])
		rapport["poches_effacees"] = relie["poches_effacees"]
		rapport["zones_isolees"] = relie["zones_isolees"]

	nav = {}
	for y in range(rows):
		for x in range(cols):
			if not dedans[y][x] or cells[y][x] < 1:
				continue
			for bit, dx, dy, _op in VALID_MOVES:
				nx, ny = x + dx, y + dy
				if 0 <= nx < cols and 0 <= ny < rows and cells[ny][nx] >= 1 and not dedans[ny][nx]:
					nav[f"{x},{y}"] = nav.get(f"{x},{y}", 0) | bit
	rapport["nav"] = sum(bin(v).count("1") for v in nav.values())

	b_case = [[c["b"] for c in ligne] for ligne in lect]
	parts = [[c["parts"] for c in ligne] for ligne in lect]
	rapport["riviere_recousue"] = recoudre_rivieres(cells, b_case, regles)
	rapport["ponts"] = poser_ponts(cells, parts)
	if cadre:
		for y in range(rows):
			for x in range(cols):
				if cadre[y][x]:
					cells[y][x] = 0

	for imp_dehors, _imp_dedans in imposees:
		if imp_dehors:
			cells[imp_dehors[1]][imp_dehors[0]] = 1
	if masques:
		ancres_d = [tuple(a) for a in ancres_dehors] + [tuple(i[0]) for i in imposees if i[0]]
		ancres_d += [c for c in (plus_proche(p[:2], False, lambda x, y: cells[y][x] == 1)
			for p in portes) if c]
		elague = elaguer(cells, dehors_cases, masques, ancres_d, r["dehors_garder_min"])
		rapport["elagage"] = {"retirees": len(elague["retirees"]), "composantes": elague["composantes"]}
	# Raccord : une case imposée qui ne rejoint pas la plus grande zone de son côté y est
	# reliée par le plus court passage du même côté (jamais la ligne du mur ni un monument).
	raccords = []
	for imp in imposees:
		for cote, c in ((False, imp[0]), (True, imp[1])):
			if not c:
				continue
			c = tuple(c)
			zones_cote = {}
			for y in range(rows):
				for x in range(cols):
					if cells[y][x] == 1 and dedans[y][x] == cote and (x, y) not in zones_cote:
						z = zone(cells, nav, (x, y))
						for v in z:
							zones_cote[v] = len(z)
			taille = max(zones_cote.values(), default=0)
			if zones_cote.get(c) == taille:
				continue
			cibles = {v for v, t in zones_cote.items() if t == taille}
			parent, file_, fin = {c: None}, [c], None
			while file_ and fin is None:
				suivante = []
				for x, y in file_:
					for dx, dy in _VOISINS8:
						v = (x + dx, y + dy)
						if (0 <= v[0] < cols and 0 <= v[1] < rows and v not in parent
								and dedans[v[1]][v[0]] == cote and v not in anneau and v not in monuments):
							parent[v] = (x, y)
							if v in cibles:
								fin = v
								break
							suivante.append(v)
					if fin:
						break
				file_ = suivante
			v = fin
			while v is not None:
				if cells[v[1]][v[0]] != 1:
					cells[v[1]][v[0]] = 1
					raccords.append(v)
				v = parent[v]
	rapport["raccords"] = raccords
	cases_portes = [(tuple(imp[0]) if imp[0] else plus_proche(p[:2], False, lambda x, y: cells[y][x] == 1),
		next((c for c in reversed(o) if cells[c[1]][c[0]] == 1), None)
		or plus_proche(p[:2], True, lambda x, y: cells[y][x] == 1))
		for o, p, imp in zip(percees, portes, imposees)]
	rapport["portes_reliees"] = portes_reliees(cells, nav, [c for c in cases_portes])
	return {"cells": cells, "nav": nav, "dedans": dedans, "anneau": anneau | ronde,
		"portes": cases_portes, "rapport": rapport}


def zone(cells, nav, depart) -> set:
	"""Cases praticables (1) jointes à `depart` sous la règle des flèches (nav respectés)."""
	from utils.lieux import nav_allows
	rows, cols = len(cells), len(cells[0])
	if not depart or cells[depart[1]][depart[0]] != 1:
		return set()
	vues, pile = {tuple(depart)}, [tuple(depart)]
	while pile:
		x, y = pile.pop()
		for dx, dy in _VOISINS8:
			nx, ny = x + dx, y + dy
			if (0 <= nx < cols and 0 <= ny < rows and (nx, ny) not in vues
					and cells[ny][nx] == 1 and nav_allows(nav, x, y, dx, dy)):
				vues.add((nx, ny))
				pile.append((nx, ny))
	return vues


def portes_reliees(cells, nav, portes) -> dict:
	"""Contrôle de toute grille de cité : de chaque porte de rempart à chaque autre, côté
	dedans comme côté dehors, il existe un passage. `portes` = [(case dehors, case dedans)].
	Rend `{ok, manques: [(côté, i, j)]}` — indices dans `portes`."""
	manques = []
	for cote in (0, 1):
		cases_ = [p[cote] for p in portes]
		for i in range(len(cases_)):
			z = zone(cells, nav, cases_[i])
			for j in range(i + 1, len(cases_)):
				if cases_[j] is None or tuple(cases_[j]) not in z:
					manques.append(("dehors" if cote == 0 else "dedans", i, j))
	return {"ok": not manques, "manques": manques}


# ── Strate du CŒUR : rues creusées, sans rien reprendre du dehors ──────────────────
# Règle de l'Auteur (22/10/2026) : lire la cité PAR STRATES — isoler le cœur (dans le
# rempart), tracer le dehors, puis le cœur à part, à sa propre sensibilité. Dans le cœur,
# une ruelle fait une ou deux sous-cases de large et passe souvent dans l'ombre : en moyenne
# de case, elle a la couleur d'une façade. On la CREUSE : chemins de moindre coût, au niveau
# des sous-cases, entre des ancres (portes, places, pied d'une rampe), sur un coût faible
# pour le pavé clair et ocre, fort pour un toit, une façade, une ardoise.

def sol(sc, regles=None) -> float:
	"""Ressemblance d'une sous-case (L, a, b, texture) au pavé d'une rue : claire, ocre, ni
	rouge (tuile) ni froide (ardoise). 0 à 1."""
	r = {**REGLES_MATIERES, **(regles or {})}
	L, a, b, _tex = sc
	clarte = min(1.0, max(0.0, (L - r["sol_l_bas"]) / (r["sol_l_haut"] - r["sol_l_bas"])))
	if a > r["sol_a_max"] or b < r["sol_b_min"]:
		clarte *= r["sol_hors_teinte"]
	return clarte


def _places(grille_sc, cols, rows, dedans, interdites, regles):
	"""Cases du cœur riches en sous-cases de pavé (`sol` ≥ `sol_clair`) : places, parvis."""
	r = {**REGLES_MATIERES, **(regles or {})}
	h, w = len(grille_sc), len(grille_sc[0])
	sortie = set()
	for y in range(rows):
		y0, y1 = y * h // rows, max(y * h // rows + 1, (y + 1) * h // rows)
		for x in range(cols):
			if not dedans[y][x] or interdites[y][x]:
				continue
			x0, x1 = x * w // cols, max(x * w // cols + 1, (x + 1) * w // cols)
			n = (y1 - y0) * (x1 - x0)
			clairs = sum(1 for sy in range(y0, y1) for sx in range(x0, x1)
				if sol(grille_sc[sy][sx], r) >= r["sol_clair"])
			if clairs >= r["place_part"] * n:
				sortie.add((x, y))
	return sortie


def encre_par_sous_case(masques, k) -> list:
	"""Part d'encre de chaque sous-case k×k px (même découpe que `sous_cases`)."""
	w, h = masques["largeur"], masques["hauteur"]
	encre = masques["encre"]
	sortie = []
	for sy in range(h // k):
		ligne = []
		for sx in range(w // k):
			n = 0
			for dy in range(k):
				base = (sy * k + dy) * w + sx * k
				n += sum(encre[base:base + k])
			ligne.append(n / (k * k))
		sortie.append(ligne)
	return sortie


def _dijkstra_sc(sources, cibles, cout, libre_sc, penalite=None):
	"""Chemin de moindre coût de `sources` vers la première sous-case de `cibles` (pas de 8).
	Rend `(chemin de sous-cases, coût SANS pénalité)` ou `(None, None)`."""
	import heapq
	h, w = len(cout), len(cout[0])
	dist, vrai, parent, tas = {}, {}, {}, []
	for sc_ in sources:
		dist[sc_] = vrai[sc_] = 0.0
		heapq.heappush(tas, (0.0, sc_))
	while tas:
		d, (sx, sy) = heapq.heappop(tas)
		if d > dist.get((sx, sy), float("inf")):
			continue
		if (sx, sy) in cibles:
			chemin, c = [(sx, sy)], (sx, sy)
			while c in parent:
				c = parent[c]
				chemin.append(c)
			return chemin[::-1], vrai[(sx, sy)]
		for dx, dy in _VOISINS8:
			nx, ny = sx + dx, sy + dy
			if 0 <= nx < w and 0 <= ny < h and libre_sc(nx, ny):
				pas = cout[ny][nx] * (1.4142 if dx and dy else 1.0)
				nd = d + pas + (penalite.get((nx, ny), 0.0) if penalite else 0.0)
				if nd < dist.get((nx, ny), float("inf")):
					dist[(nx, ny)] = nd
					vrai[(nx, ny)] = vrai[(sx, sy)] + pas
					parent[(nx, ny)] = (sx, sy)
					heapq.heappush(tas, (nd, (nx, ny)))
	return None, None


def creuser_coeur(grille_sc, cols, rows, dedans, interdites, ancres, regles=None,
		encre_sc=None, portes_ancres=0) -> dict:
	"""Rues du cœur : places, puis chemins de moindre coût entre groupes d'ancres.

	`ancres` : cases (portes, pied de rampe…) qui DOIVENT être reliées ; s'y ajoutent les
	places. Partant du groupe de la première ancre, on creuse à chaque tour le chemin le moins
	cher vers le groupe le plus proche (Dijkstra multi-source sur les sous-cases du cœur, pas
	de 8, coût d'entrée `1 + sol_cout × (1 − sol)²`), puis il fusionne. `interdites` (rempart,
	monuments, reliefs) ne se traversent jamais. `encre_sc` (part d'encre par sous-case) :
	franchir un gros trait coûte `encre_cout` en plus — un chemin suit l'aplat d'une rue au
	lieu de couper à travers les contours des toits. Les `portes_ancres` premières ancres sont
	des portes : entre chaque paire, jusqu'à `routes_max` routes (variantes renchéries, au plus
	`route_allonge_max` × la plus courte). Rend `{cases, places, chemins, isolees, routes}`."""
	r = {**REGLES_MATIERES, **(regles or {})}
	h, w = len(grille_sc), len(grille_sc[0])

	def case_de(sx, sy):
		return sx * cols // w, sy * rows // h

	def libre_sc(sx, sy):
		cx, cy = case_de(sx, sy)
		return dedans[cy][cx] and not interdites[cy][cx]

	cout = [[1.0 + r["sol_cout"] * (1.0 - sol(grille_sc[sy][sx], r)) ** 2
		+ (r["encre_cout"] * encre_sc[sy][sx] if encre_sc else 0.0) for sx in range(w)]
		for sy in range(h)]
	places = _places(grille_sc, cols, rows, dedans, interdites, r)

	# Groupes à relier : chaque ancre seule, et chaque tache de places (8-connexes).
	groupes = [{tuple(a)} for a in ancres if dedans[a[1]][a[0]] and not interdites[a[1]][a[0]]]
	restantes = set(places)
	while restantes:
		depart = restantes.pop()
		tache, pile = {depart}, [depart]
		while pile:
			x, y = pile.pop()
			for dx, dy in _VOISINS8:
				n = (x + dx, y + dy)
				if n in restantes:
					restantes.discard(n)
					tache.add(n)
					pile.append(n)
		if len(tache) >= r["place_cases_min"]:
			groupes.append(tache)
	if not groupes:
		return {"cases": set(), "places": set(), "chemins": [], "isolees": [], "routes": []}

	def sous_cases_de(cases_):
		out = []
		for cx, cy in cases_:
			for sy in range(cy * h // rows, max(cy * h // rows + 1, (cy + 1) * h // rows)):
				for sx in range(cx * w // cols, max(cx * w // cols + 1, (cx + 1) * w // cols)):
					out.append((sx, sy))
		return out

	ouvertes = set(groupes[0])
	relies = {0}
	chemins, isolees = [], []
	while len(relies) < len(groupes):
		cible = {}
		for i, g in enumerate(groupes):
			if i not in relies:
				for sc_ in sous_cases_de(g):
					cible[sc_] = i
		chemin_sc, _cout = _dijkstra_sc(sous_cases_de(ouvertes), cible, cout, libre_sc)
		trouve = chemin_sc[-1] if chemin_sc else None
		if trouve is None:
			for i, g in enumerate(groupes):
				if i not in relies:
					isolees.append(sorted(g)[0])
					relies.add(i)
			break
		i = cible[trouve]
		chemin = []
		for c in (case_de(*sc_) for sc_ in chemin_sc):
			if not chemin or chemin[-1] != c:
				chemin.append(c)
		chemins.append(chemin)
		ouvertes |= set(chemin) | groupes[i]
		relies.add(i)

	# Routes de porte à porte : la plus courte, puis des variantes qui s'en écartent.
	routes = []
	n_portes = min(portes_ancres, len(groupes))
	for i in range(n_portes):
		for j in range(i + 1, n_portes):
			src, dst = sous_cases_de(groupes[i]), set(sous_cases_de(groupes[j]))
			penal, trouvees, base = {}, [], None
			for _essai in range(r["routes_max"] * 3):
				chemin_sc, c = _dijkstra_sc(src, dst, cout, libre_sc, penal)
				if not chemin_sc:
					break
				base = base if base is not None else c
				cases_ = {case_de(*sc_) for sc_ in chemin_sc}
				deja = set().union(*trouvees) if trouvees else set()
				if c <= base * r["route_allonge_max"] and len(cases_ - deja) >= 0.3 * len(cases_):
					trouvees.append(cases_)
					ouvertes |= cases_
				if len(trouvees) >= r["routes_max"]:
					break
				for sx, sy in chemin_sc:
					for dx in (-2, -1, 0, 1, 2):
						for dy in (-2, -1, 0, 1, 2):
							penal[(sx + dx, sy + dy)] = penal.get((sx + dx, sy + dy), 0.0) + r["sol_cout"]
			routes.append((i, j, len(trouvees)))
	return {"cases": ouvertes, "places": places, "chemins": chemins, "isolees": isolees,
		"routes": routes}


_COTE_PORTE = __import__("re").compile(r"_(exterieur|interieur)(\d*)$")


def portes_de_cite(docs, cite) -> dict:
	"""Portes de rempart d'une cité lues dans des docs (dump, fichier d'import) :
	`{id de la paire sans suffixe: [case dehors, case dedans]}` — nœuds posés sur la cité par les connexions vers les
	lieux `Porte de rempart` (`_exterieur` = dehors, `_interieur` = dedans)."""
	lieux = {d.get("_id"): d for d in docs if d.get("type") == "lieu"}
	portes = {}
	for d in docs:
		if d.get("type") != "connection":
			continue
		ici = [n for n in d.get("nodes") or [] if n.get("lieu") == cite]
		autres = [lieux.get(n.get("lieu")) for n in d.get("nodes") or [] if n.get("lieu") != cite]
		if not ici or not autres or not autres[0] or autres[0].get("categorie") != "Porte de rempart":
			continue
		autre = autres[0]
		# Paire = même `_id` sans son côté (`_exterieur` / `_interieur`, éventuellement suivi
		# d'un numéro : `auxerre_porte_douve_exterieur01`) ; les libellés varient trop.
		m = _COTE_PORTE.search(str(autre["_id"]))
		if not m:
			continue
		cle = str(autre["_id"])[:m.start()] + (f"#{m.group(2)}" if m.group(2) else "")
		portes.setdefault(cle, [None, None])[0 if m.group(1) == "exterieur" else 1] = tuple(ici[0]["pos"])
	return portes



# ── Les TRAITS : cel shading ─────────────────────────────────────────────────────────
# Règle de l'Auteur (22/10/2026) : la plupart des cartes sont en cel shading, un gros trait
# noir sépare le toit, le mur, la tour du reste. Se fonder sur la couleur seule ne suffit pas :
# on TRACE des voies, et une voie qui franchit un gros trait pour ne mener nulle part est
# retirée (retour en arrière). Pixels : « encre » (gris < `trait_gris`), « sol » (herbe,
# terre, pavé : on y marche), « toit » (tuile, ardoise, ombre profonde).

def masques_pixels(pixels, largeur, hauteur, regles=None) -> dict:
	"""Masques plats (bytearray, ligne à ligne) de l'image : encre, sol, toit."""
	r = {**REGLES_MATIERES, **(regles or {})}
	n = largeur * hauteur
	encre, sol_, toit = bytearray(n), bytearray(n), bytearray(n)
	cache = {}
	for i, px in enumerate(pixels):
		v = cache.get(px)
		if v is None:
			gris = 0.299 * px[0] + 0.587 * px[1] + 0.114 * px[2]
			if gris < r["trait_gris"]:
				v = 1
			else:
				L, a, b = lab(px)
				vert = a < r["veg_a_max"] and b > r["veg_b_min"]
				terreux = L >= r["sol_px_l_min"] and b >= r["sol_b_min"] and a < r["sol_a_max"]
				tuile = a >= r["sol_a_max"]
				ardoise = b < r["sol_b_min"] and L < r["toit_ardoise_l_max"]
				v = 2 if (vert or terreux) else (3 if (tuile or ardoise or L < r["toit_ombre_l_max"]) else 0)
			cache[px] = v
		if v == 1:
			encre[i] = 1
		elif v == 2:
			sol_[i] = 1
		elif v == 3:
			toit[i] = 1
	return {"encre": encre, "sol": sol_, "toit": toit, "largeur": largeur, "hauteur": hauteur}


def _bornes(pixels, cases):
	return [i * pixels // cases for i in range(cases + 1)]


def parts_pixels(masques, cols, rows) -> list:
	"""[y][x] → {encre, sol, toit} : part des pixels de chaque case."""
	w, h = masques["largeur"], masques["hauteur"]
	bx, by = _bornes(w, cols), _bornes(h, rows)
	sortie = []
	for y in range(rows):
		ligne = []
		for x in range(cols):
			c = {"encre": 0, "sol": 0, "toit": 0}
			n = 0
			for py in range(by[y], by[y + 1]):
				base = py * w
				for px in range(bx[x], bx[x + 1]):
					i = base + px
					n += 1
					c["encre"] += masques["encre"][i]
					c["sol"] += masques["sol"][i]
					c["toit"] += masques["toit"][i]
			ligne.append({k: v / max(1, n) for k, v in c.items()})
		sortie.append(ligne)
	return sortie


def relies_sans_trait(masques, cols, rows, a, b) -> bool:
	"""Les cases voisines `a` et `b` sont-elles jointes par des pixels SANS ENCRE, sans sortir
	de leur fenêtre ? Sinon un gros trait les sépare (même principe que `grille_traits.relies`)."""
	w, h = masques["largeur"], masques["hauteur"]
	encre = masques["encre"]
	bx, by = _bornes(w, cols), _bornes(h, rows)
	x0, x1 = bx[min(a[0], b[0])], bx[max(a[0], b[0]) + 1]
	y0, y1 = by[min(a[1], b[1])], by[max(a[1], b[1]) + 1]
	bx0, bx1, by0, by1 = bx[b[0]], bx[b[0] + 1], by[b[1]], by[b[1] + 1]
	pile = [(px, py) for py in range(by[a[1]], by[a[1] + 1])
		for px in range(bx[a[0]], bx[a[0] + 1]) if not encre[py * w + px]]
	vus = set(pile)
	while pile:
		px, py = pile.pop()
		if bx0 <= px < bx1 and by0 <= py < by1:
			return True
		for q in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
			if x0 <= q[0] < x1 and y0 <= q[1] < y1 and q not in vus and not encre[q[1] * w + q[0]]:
				vus.add(q)
				pile.append(q)
	return False


def elaguer(cells, cases, masques, ancres, garder_min) -> dict:
	"""Retour en arrière : parmi les cases praticables de `cases`, les composantes jointes SANS
	franchir de gros trait (`relies_sans_trait`) ; une composante qui ne contient aucune ancre
	et compte moins de `garder_min` cases mène nulle part : elle repasse à 0. Mute `cells`.
	Rend `{retirees, composantes}`."""
	rows, cols = len(cells), len(cells[0])
	praticables = {c for c in cases if cells[c[1]][c[0]] == 1}
	ancres = {tuple(a) for a in ancres}
	vues, retirees, nb = set(), [], 0
	for depart in sorted(praticables):
		if depart in vues:
			continue
		nb += 1
		comp, pile = {depart}, [depart]
		vues.add(depart)
		while pile:
			x, y = pile.pop()
			for dx, dy in _VOISINS8:
				v = (x + dx, y + dy)
				if v in praticables and v not in vues and relies_sans_trait(masques, cols, rows, (x, y), v):
					vues.add(v)
					comp.add(v)
					pile.append(v)
		if not comp & ancres and len(comp) < garder_min:
			for x, y in comp:
				cells[y][x] = 0
			retirees += sorted(comp)
	return {"retirees": retirees, "composantes": nb}


def lire_dehors(cells, cases, pixels_case, lect, regles=None) -> dict:
	"""Strate du DEHORS, sans rien du cœur : eau (matières) → 5 ; sinon praticable si la case
	est surtout faite de SOL (herbe, terre) et peu de toit ; sinon 0. Mute `cells`."""
	r = {**REGLES_MATIERES, **(regles or {})}
	comptes = {"eau": 0, "praticables": 0, "fermees": 0}
	for x, y in cases:
		p = pixels_case[y][x]
		if lect[y][x]["parts"].get(EAU, 0) >= r["case_eau"]:
			cells[y][x] = 5
			comptes["eau"] += 1
		elif p["sol"] >= r["dehors_sol_min"] and p["toit"] <= r["dehors_toit_max"]:
			cells[y][x] = 1
			comptes["praticables"] += 1
		else:
			cells[y][x] = 0
			comptes["fermees"] += 1
	return comptes
