#!/usr/bin/env python
# dev/gen_images_archives.py
# Cartes des Archives akashiques, en LOT Gemini (batch, -50 %) : la cime et son portail, la bibliothèque (étages 1 et 2),
# le blanc. Chaque requête joint la carte dessinée par Pillow depuis les grilles de dev/gen_archives_akashiques.py : le
# modèle la REPEINT, meubles et passages restent sur leurs cases. Du blanc, seule la moitié gauche se peint (rayonnages,
# pupitre) ; le fondu et les vingt colonnes vides sont posés ici.
#
#   python dev/gen_images_archives.py provisoires → les trois cartes dessinées seules (gratuit)
#   python dev/gen_images_archives.py compter     → images restantes et coût estimé
#   python dev/gen_images_archives.py avancer     → soumet le lot / suit / récupère (PAYANT), jusqu'à « Terminé »
#   python dev/gen_images_archives.py refaire <clé>…

import base64
import io
import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dev import gen_archives_akashiques as G  # noqa: E402
from dev import gen_images_magasins as magasins  # noqa: E402

DOSSIER = os.path.join(G.RACINE, "templates", "resources", "battle_maps")
LOT = os.path.join(G.RACINE, "dev", "batch", "archives")
MANIFESTE, BRUTES = os.path.join(LOT, "manifeste.json"), os.path.join(LOT, "brutes")
C = 64  # pixels par case
RELIURES = [(120, 74, 48), (92, 58, 44), (142, 104, 62), (70, 82, 78), (110, 48, 46), (160, 134, 92), (62, 66, 92)]


def marbre(l, h, fondu=None, graine=3):
	"""Dalles de marbre blanc de deux cases ; `fondu(x)` = 0 (net) → 1 (blanc pur)."""
	r = random.Random(graine)
	im = Image.new("RGB", (l * C, h * C), (246, 244, 239))
	d = ImageDraw.Draw(im)
	for gx in range(0, l, 2):
		for gy in range(0, h, 2):
			t = r.randint(-5, 4)
			d.rectangle([gx * C, gy * C, (gx + 2) * C, (gy + 2) * C], fill=(243 + t, 241 + t, 235 + t))
			for _ in range(2):
				x, y = r.randint(gx * C, (gx + 2) * C), r.randint(gy * C, (gy + 2) * C)
				pts = [(x, y)]
				for _ in range(4):
					x, y = x + r.randint(-34, 34), y + r.randint(6, 30)
					pts.append((min(max(x, gx * C), (gx + 2) * C), min(y, (gy + 2) * C)))
				d.line(pts, fill=(226, 223, 216), width=2)
	im = im.filter(ImageFilter.GaussianBlur(1.2))
	d = ImageDraw.Draw(im)
	for gx in range(0, l + 1, 2):
		d.line([gx * C, 0, gx * C, h * C], fill=(208, 203, 193), width=2)
	for gy in range(0, h + 1, 2):
		d.line([0, gy * C, l * C, gy * C], fill=(208, 203, 193), width=2)
	return im


def rayonnage(im, x, rangs, garni=1.0, graine=0):
	"""Un meuble vu de dessus, dos au milieu, une rangée de tranches de chaque côté."""
	r = random.Random(graine * 97 + x)
	y0, y1 = rangs[0] * C, (rangs[-1] + 1) * C
	ombre = Image.new("L", im.size, 0)
	ImageDraw.Draw(ombre).rectangle([x * C - 2, y0 + 6, (x + 1) * C + 16, y1 + 14], fill=90)
	im.paste((120, 112, 98), mask=ombre.filter(ImageFilter.GaussianBlur(9)))
	d = ImageDraw.Draw(im)
	d.rectangle([x * C + 2, y0, (x + 1) * C - 2, y1], fill=(176, 142, 96), outline=(116, 88, 54), width=3)
	d.rectangle([x * C + C // 2 - 4, y0 + 4, x * C + C // 2 + 4, y1 - 4], fill=(136, 104, 66))
	for cote in (x * C + 7, x * C + C // 2 + 6):
		y = y0 + 6
		while y < y1 - 14:
			e = r.randint(6, 12)
			if r.random() < garni:
				d.rectangle([cote, y, cote + 18, y + e - 1], fill=r.choice(RELIURES), outline=(48, 36, 26))
			y += e
	for y in range(rangs[0], rangs[-1] + 2):
		d.line([x * C + 2, y * C, (x + 1) * C - 2, y * C], fill=(116, 88, 54), width=3)


def bibliotheque():
	im = marbre(G.L1, G.H1)
	for x in G.RAYONS_X:
		rayonnage(im, x, list(G.HAUT))
		rayonnage(im, x, list(G.BAS))
	# Au bord du cadre, les rayons continuent.
	for x in range(0, G.L1, 3):
		rayonnage(im, x, [-1, 0], graine=5)
		rayonnage(im, x, [G.H1 - 1, G.H1], graine=6)
	d = ImageDraw.Draw(im)
	d.rectangle([0, 0, C - 14, G.H1 * C], fill=(206, 196, 176))
	d.rectangle([(G.L1 - 1) * C + 14, 0, G.L1 * C, G.H1 * C], fill=(206, 196, 176))
	# Escalier en colimaçon : marches en éventail autour d'un noyau.
	cx, cy, ray = (G.ESCALIER_1[0] + .5) * C, 7 * C, C * .95
	for i in range(14):
		t = 232 - i * 8
		d.pieslice([cx - ray, cy - ray, cx + ray, cy + ray], i * 360 / 14, (i + 1) * 360 / 14, fill=(t, t - 5, t - 16), outline=(150, 140, 122))
	d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=(150, 116, 74), outline=(96, 72, 44), width=2)
	# Seuil du portail blanc.
	ex, ey = (G.ENTREE_1[0] + .5) * C, 7 * C
	lueur = Image.new("L", im.size, 0)
	ImageDraw.Draw(lueur).ellipse([ex - 1.3 * C, ey - 1.2 * C, ex + .5 * C, ey + 1.2 * C], fill=255)
	im.paste((255, 255, 255), mask=lueur.filter(ImageFilter.GaussianBlur(24)))
	return im


def blanc_gauche():
	"""Les vingt premières colonnes, sans le fondu."""
	im = marbre(G.L3 // 2, G.H3, graine=8)
	rayonnage(im, 4, list(G.HAUT), .7, 1)
	rayonnage(im, 4, list(G.BAS), .55, 2)
	rayonnage(im, 8, list(G.HAUT), .16, 3)
	rayonnage(im, 8, list(G.BAS), .06, 4)
	d = ImageDraw.Draw(im)
	px, py = G.PUPITRE[0] * C, G.PUPITRE[1] * C
	d.rectangle([px + 8, py + 12, px + C - 8, py + C - 10], fill=(150, 116, 74), outline=(96, 72, 44), width=3)
	d.rectangle([px + 18, py + 20, px + C - 18, py + C - 22], fill=(240, 232, 210))
	return im


def fondre(gauche):
	"""La carte du blanc entière : le marbre se fond, de la neuvième à la vingtième colonne, puis plus rien."""
	im = Image.new("RGB", (G.L3 * C, G.H3 * C), (255, 255, 255))
	im.paste(gauche.convert("RGB").resize((G.L3 // 2 * C, G.H3 * C), Image.LANCZOS), (0, 0))
	voile = Image.new("L", im.size, 0)
	dv = ImageDraw.Draw(voile)
	for x in range(im.width):
		dv.line([x, 0, x, im.height], fill=int(255 * min(1, max(0, (x / C - 9) / 11)) ** .8))
	im.paste((255, 255, 255), mask=voile)
	return im


def cime():
	r = random.Random(12)
	l, h = G.LC * C, G.HC * C
	im = Image.new("RGB", (l, h))
	d = ImageDraw.Draw(im)
	for y in range(h):
		t = y / h
		d.line([0, y, l, y], fill=(int(150 + 50 * t), int(178 + 36 * t), int(200 + 22 * t)))
	nuages = Image.new("L", (l, h), 0)
	dn = ImageDraw.Draw(nuages)
	for _ in range(46):
		x, y, w = r.randint(-60, l), r.randint(0, h), r.randint(60, 190)
		dn.ellipse([x, y, x + w, y + w // 4], fill=r.randint(70, 170))
	im.paste((245, 247, 248), mask=nuages.filter(ImageFilter.GaussianBlur(16)))
	d = ImageDraw.Draw(im)
	g = G.grille_cime()
	masque = Image.new("L", (l, h), 0)
	dm = ImageDraw.Draw(masque)
	for y, rang in enumerate(g):
		for x, v in enumerate(rang):
			if v:
				dm.rectangle([x * C - 8, y * C - 8, (x + 1) * C + 8, (y + 1) * C + 8], fill=255)
	masque = masque.filter(ImageFilter.GaussianBlur(14)).point(lambda v: 255 if v > 120 else 0)
	ecorce = Image.new("RGB", (l, h), (122, 104, 80))
	de = ImageDraw.Draw(ecorce)
	for k in range(60):
		rx, ry = l * (.012 * k + .02), h * (.012 * k + .02)
		de.ellipse([l / 2 - rx, h / 2 - ry, l / 2 + rx, h / 2 + ry], outline=(104 + (k % 3) * 9, 88 + (k % 3) * 8, 66 + (k % 3) * 6), width=2)
	ombre = Image.new("L", (l, h), 0)
	ombre.paste(110, (10, 16), masque)
	im.paste((60, 78, 92), mask=ombre.filter(ImageFilter.GaussianBlur(12)))
	im.paste(ecorce, mask=masque)
	d = ImageDraw.Draw(im)
	for _ in range(520):
		x, y = r.randint(0, l), r.randint(0, h)
		if not masque.getpixel((min(x, l - 1), min(y, h - 1))):
			if min(x, y, l - x, h - y) < 90:
				d.ellipse([x, y, x + 26, y + 13], fill=(r.randint(70, 110), r.randint(108, 140), r.randint(70, 92)))
	px, py = (G.CIME_PORTAIL[0] + .5) * C, (G.CIME_PORTAIL[1] + .2) * C
	halo = Image.new("L", (l, h), 0)
	ImageDraw.Draw(halo).ellipse([px - 70, py - 88, px + 70, py + 64], fill=210)
	im.paste((255, 255, 255), mask=halo.filter(ImageFilter.GaussianBlur(20)))
	ImageDraw.Draw(im).ellipse([px - 34, py - 58, px + 34, py + 36], fill=(255, 255, 255))
	return im


# ── Le lot ──────────────────────────────────────────────────────────────────────

STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : peinture "
		 "numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. Aucun texte, aucune "
		 "lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, aucun filigrane.")
PLAN = ("L'image jointe est le plan de cette carte, dessiné à plat. Repeins-la entièrement en peinture détaillée, mais garde "
		"EXACTEMENT la place, la taille, le nombre et l'alignement de chaque élément du plan, vus à la verticale, sans "
		"perspective ni inclinaison, jusqu'aux quatre bords de l'image. Aucun personnage, aucun animal, aucune grille dessinée, "
		"aucune bordure, aucun cadre.")
FIN = "La vue est aérienne. C'est une battlemap."
CARTES = {
	"cime_d_yggdrasil01": (cime, "16:9", (
		"Réalise l'image de la cime d'un arbre immense, plus haut que les nuages, vue à la verticale. Au centre, une large "
		"plate-forme naturelle d'écorce brune, usée et plane, faite des dernières branches soudées entre elles, aux cernes et "
		"aux nervures profondes, avec un peu de mousse et de givre dans les creux. Tout autour, des feuilles de frêne vertes et "
		"argentées et de fins rameaux, puis le vide : très loin en dessous, une mer de nuages pâles, trouée par endroits sur des "
		"terres sauvages, sans aucune construction. En haut au centre de la plate-forme, entre deux rameaux qui se courbent l'un "
		"vers l'autre, un portail ovale de lumière blanche, parfaitement lisse, sans cadre de pierre et sans ombre. Lumière "
		"d'altitude, claire et froide.")),
	"archives_akashiques01": (bibliotheque, "3:2", (
		"Réalise l'image de l'intérieur d'une bibliothèque immense et silencieuse, vue à la verticale, comme si le plafond "
		"n'existait pas. Sol de grandes dalles de marbre blanc aux veines gris pâle, propres, sans poussière. De longs meubles de "
		"bibliothèque en bois clair ciré, droits et parallèles, serrés de livres anciens aux reliures de cuir brun, rouge sombre, "
		"vert et bleu éteints, dont on voit le dessus et les tranches des deux côtés. Entre les deux rangées de meubles, une large "
		"allée centrale de marbre, vide d'un bout à l'autre. Au bout droit de l'allée, le départ d'un escalier en colimaçon de "
		"pierre claire à rampe de bois. Au bout gauche, un seuil de lumière blanche. Lumière douce et égale, sans fenêtre ni "
		"lampe, ombres légères au pied des meubles.")),
	"archives_akashiques_blanc01": (blanc_gauche, "3:2", (
		"Réalise l'image des derniers rayonnages d'une bibliothèque immense, vus à la verticale, comme si le plafond n'existait "
		"pas. Sol de grandes dalles de marbre blanc aux veines gris très pâle, presque entièrement nu. À gauche, une première "
		"rangée de deux longs meubles en bois clair ciré, à moitié garnis de livres anciens ; ensuite une deuxième rangée de deux "
		"meubles identiques, presque vides, quelques livres couchés, des étagères nues. Plus loin, seul, un petit pupitre de bois "
		"où repose un livre ouvert aux pages blanches. À droite du pupitre, plus rien : le marbre nu, de plus en plus blanc. "
		"Lumière blanche, douce, sans fenêtre ni lampe, ombres très légères.")),
}


def prompt(cle) -> str:
	return f"{CARTES[cle][2]} {PLAN} {STYLE} {FIN}"


def _manifeste(nouveau=None):
	return magasins.manifeste_lot(MANIFESTE, nouveau)


def _ecrire(cle, im):
	im.save(os.path.join(DOSSIER, cle + ".webp"), "WEBP", quality=86, method=6)


def finir(cle, im):
	"""Image du modèle → carte du jeu, aux proportions exactes de la grille."""
	if cle == "archives_akashiques_blanc01":
		return fondre(im)
	l, h = (G.LC, G.HC) if cle.startswith("cime") else (G.L1, G.H1)
	return im.convert("RGB").resize((l * 80, h * 80), Image.LANCZOS)


def provisoires():
	for cle, (dessin, _, _) in CARTES.items():
		im = dessin()
		_ecrire(cle, fondre(im) if dessin is blanc_gauche else im)


def compter():
	magasins.annoncer_cout(len([c for c in CARTES if c not in _manifeste()["images"]]), len(CARTES))


def avancer():
	man = _manifeste()
	if man.get("batch"):
		if not magasins.lot_a_recuperer(man, _manifeste):
			return
		os.makedirs(BRUTES, exist_ok=True)
		for cle, part, r in magasins.reponses_lot(man["batch"]):
			if not part:
				print("  ✗", cle, json.dumps(r.get("error") or r, ensure_ascii=False)[:300])
				man["echecs"].append({"cle": cle, "lot": man["batch"]})
				continue
			im = Image.open(io.BytesIO(base64.b64decode(part["inlineData"]["data"])))
			im.convert("RGB").save(os.path.join(BRUTES, f"{cle}_{len(man['lots']) + 1}.webp"), "WEBP", quality=90)
			_ecrire(cle, finir(cle, im))
			man["images"][cle] = cle + ".webp"
			print("  ✓", cle, im.size)
		magasins.solder_lot(man, _manifeste)
		return
	rest = [c for c in CARTES if c not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	magasins.annoncer_cout(len(rest), len(CARTES))
	chemin = os.path.join(LOT, "requetes.jsonl")
	with open(chemin, "w", encoding="utf-8") as f:
		for cle in rest:
			dessin, ratio, _ = CARTES[cle]
			tampon = io.BytesIO()
			dessin().resize((1376, 774) if ratio == "16:9" else (1296, 864)).save(tampon, "JPEG", quality=90)
			r = magasins.requete_gemini(prompt(cle), base64.b64encode(tampon.getvalue()).decode())
			r["generationConfig"]["imageConfig"]["aspectRatio"] = ratio
			f.write(json.dumps({"key": cle, "request": r}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(chemin, man["modele"], f"images-archives-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	actions = {"provisoires": provisoires, "compter": compter, "avancer": avancer}
	if len(sys.argv) > 2 and sys.argv[1] == "refaire":
		return magasins.refaire_cles(_manifeste(), sys.argv[2:], CARTES, _manifeste)
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_archives.py provisoires | compter | avancer | refaire <clé>…")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
