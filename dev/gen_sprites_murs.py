#!/usr/bin/env python
"""Planches des murs dressés en combat, assemblées depuis des ressources CC0 d'OpenGameArt."""
# dev/gen_sprites_murs.py
#
# Sortie : templates/resources/icons/murs/<slug>.webp, au format décrit par
# `utils/murs_visuels.py` (dont les nombres d'images et de variantes sont RELUS ici).
# Ne produit aucun doc à importer. Aucun hasard non semé : deux passages, mêmes planches.
#
# Les archives se téléchargent dans --sources (rien n'est repris si le fichier y est déjà).
# Dépendances de génération seule : Pillow, numpy, py7zr (archive des auras, ~96 Mo).
#
# Usage : python dev/gen_sprites_murs.py --sources <dossier> [--seulement slug …]

import argparse
import io
import math
import os
import random
import sys
import urllib.request
import zipfile

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from utils.murs_visuels import CHUTE, MONTEE, VISUELS  # noqa: E402

SORTIE = os.path.join(RACINE, "templates", "resources", "icons", "murs")
OGA = "https://opengameart.org/sites/default/files/"
# Toutes CC0 (domaine public), relevées le 24/12/2026 — pages : icons/murs/license.txt.
SOURCES = {
	"springvfxpack.zip": "springvfxpack.zip",
	"barrier.png": "barrier000_0.png",
	"crystals.zip": "crystals-1.1.zip",
	"brique.png": "brick_gray0-tileset.png",
	"blocs.png": "desolation1-tileset.png",
	"grille.png": "%21%24Gate3_2.png",
	"props.zip": "props_tilesets.zip",
	"pavois.png": "a_shield_great_0.png",
	"crane.png": "skull_7.png",
	"auras.7z": "auras-003-004.7z",
}
L, H = 128, 160          # une case de large, une case un quart de haut
COTE_ANNEAU = 288        # frame d'anneau : la ceinture 3×3 entière
VIDE = (0, 0, 0, 0)


# ── Sources ──────────────────────────────────────────────────────────────────────

class Atelier:
	def __init__(self, dossier):
		self.dossier = dossier
		os.makedirs(dossier, exist_ok=True)

	def chemin(self, nom) -> str:
		p = os.path.join(self.dossier, nom)
		if not os.path.exists(p):
			req = urllib.request.Request(OGA + SOURCES[nom], headers={"User-Agent": "Mozilla/5.0"})
			with urllib.request.urlopen(req, timeout=600) as r, open(p + ".part", "wb") as f:
				while bloc := r.read(1 << 20):
					f.write(bloc)
			os.replace(p + ".part", p)
		return p

	def image(self, nom) -> Image.Image:
		return Image.open(self.chemin(nom)).convert("RGBA")

	def du_zip(self, archive, fin) -> Image.Image:
		with zipfile.ZipFile(self.chemin(archive)) as z:
			nom = next(n for n in z.namelist() if n.endswith(fin) and "MACOSX" not in n)
			return Image.open(io.BytesIO(z.read(nom))).convert("RGBA")


# ── Outils d'image ───────────────────────────────────────────────────────────────

def toile(l=L, h=H):
	return Image.new("RGBA", (l, h), VIDE)


def rogner(im):
	return im.crop(im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())


def taille(im, l, h, net=True):
	return im.resize((max(1, round(l)), max(1, round(h))),
					 Image.NEAREST if net else Image.LANCZOS)


def poser(fond, im, cx, bas):
	"""Pose `im` centrée sur `cx`, son pied sur la ligne `bas`."""
	calque = toile(*fond.size)
	calque.paste(im, (round(cx - im.width / 2), round(bas - im.height)))
	fond.alpha_composite(calque)


def opacite(im, k):
	im = im.copy()
	im.putalpha(im.getchannel("A").point(lambda a: round(a * max(0, min(1, k)))))
	return im


def lumiere(im, k):
	a = im.getchannel("A")
	im = ImageEnhance.Brightness(im.convert("RGB")).enhance(k).convert("RGBA")
	im.putalpha(a)
	return im


def teinter(im, sombre, clair):
	"""Recolorise d'après la luminance : `sombre` → `clair`. L'alpha est gardé."""
	g = np.asarray(im.convert("L"), dtype=float)[..., None] / 255
	rgb = np.array(sombre) * (1 - g) + np.array(clair) * g
	out = Image.fromarray(rgb.clip(0, 255).astype("uint8"), "RGB").convert("RGBA")
	out.putalpha(im.getchannel("A"))
	return out


def halo(im, couleur, rayon, force):
	a = im.getchannel("A").filter(ImageFilter.GaussianBlur(rayon)).point(lambda v: min(255, round(v * force)))
	fond = Image.new("RGBA", im.size, couleur + (255,))
	fond.putalpha(a)
	fond.alpha_composite(im)
	return fond


def surgir(im, n=MONTEE):
	"""Sort du sol : l'image monte, rognée au pied de la case."""
	images = []
	for i in range(n):
		k = 1 - (1 - (i + 1) / n) ** 2
		f = toile()
		f.paste(im, (0, round(H * (1 - k))))
		images.append(f)
	return images


def crouler(im, graine, n=CHUTE, bloc=16):
	"""S'effondre par morceaux : chacun lâche à son heure, le haut d'abord."""
	rng = random.Random(graine)
	morceaux = []
	for y in range(0, H, bloc):
		for x in range(0, L, bloc):
			m = im.crop((x, y, x + bloc, y + bloc))
			if m.getchannel("A").getbbox():
				morceaux.append((m, x, y, 0.3 * y / H + rng.random() * 0.25, rng.uniform(-14, 14)))
	images = []
	for i in range(n):
		t, f = (i + 1) / n, toile()
		for m, x, y, delai, derive in morceaux:
			u = max(0.0, (t - delai) / (1 - delai))
			ny = min(y + 190 * u * u, H - bloc * 0.6)
			calque = toile()
			calque.paste(m, (round(x + derive * u), round(ny)))
			f.alpha_composite(opacite(calque, 1 - u ** 2))
		images.append(f)
	return images


def statique(im, graine, tenue=None):
	"""Ligne de planche d'une matière qui se tient : montée, tenue, écroulement."""
	return surgir(im) + (tenue or [im]) + crouler(im, graine)


# ── Murs ─────────────────────────────────────────────────────────────────────────

def _lianes(at):
	planche = at.du_zip("springvfxpack.zip", "growingVine-Sheet.png")
	c = planche.width // 5
	return [planche.crop((i % 5 * c, i // 5 * c, i % 5 * c + c, i // 5 * c + c)) for i in range(22)]


# Images de la feuille d'origine : la pousse (éclairs blancs et silhouettes écartés), la
# plante en place, le flétrissement.
_POUSSE = [0, 1, 1, 2, 2, 3, 3, 8, 8, 9]
_TIENT = [10, 11, 12, 13, 12, 11]
_FANE = [15, 16, 17, 18, 19, 20, 21, 21]


def mur_de_lianes(at):
	src = _lianes(at)
	boite = src[12].getchannel("A").getbbox()

	def plante(i, miroir):
		im = src[i].crop((boite[0] - 6, boite[1] - 6, boite[2] + 6, boite[3]))
		im = taille(im, 104, 128)
		return im.transpose(Image.FLIP_LEFT_RIGHT) if miroir else im

	lignes = []
	for v in range(2):
		ligne = []
		for serie in (_POUSSE, _TIENT, _FANE):
			for n, i in enumerate(serie):
				f = toile()
				j = serie[max(0, n - 1)]
				poser(f, lumiere(plante(j, not v), 0.62), 82 if v else 46, H - 18)
				poser(f, plante(i, bool(v)), 48 if v else 80, H - 2)
				ligne.append(f)
		lignes.append(ligne)
	return lignes


def haie_d_aubepine(at):
	"""Même liane, en ronce serrée : bois brun-vert, trois pieds, fleurs blanches et cenelles."""
	src = _lianes(at)
	boite = src[12].getchannel("A").getbbox()
	lignes = []
	for v in range(2):
		rng = random.Random(40 + v)
		fleurs = [(rng.randrange(14, L - 14), rng.randrange(24, H - 26), rng.random() < 0.65)
				  for _ in range(15)]
		ligne = []
		for phase, serie in enumerate((_POUSSE, _TIENT, _FANE)):
			for n, i in enumerate(serie):
				f = toile()
				for cx, bas, lum, retard, mir in ((30, H - 26, 0.6, 2, v), (98, H - 22, 0.7, 1, not v),
												  (64, H - 2, 1.0, 0, v)):
					im = src[serie[max(0, n - retard)]].crop((boite[0] - 4, boite[1] - 4, boite[2] + 4, boite[3]))
					im = taille(teinter(im, (24, 30, 14), (150, 186, 92)), 92, 126)
					if mir:
						im = im.transpose(Image.FLIP_LEFT_RIGHT)
					poser(f, lumiere(im, lum), cx, bas)
				ouvertes = {0: max(0, n - 5) * 4, 1: 15, 2: max(0, 12 - n * 4)}[phase]
				for x, y, blanche in fleurs[:ouvertes]:
					_fleur(f, x, y, blanche)
				ligne.append(f)
		lignes.append(ligne)
	return lignes


def _fleur(f, x, y, blanche):
	px, couleur = f.load(), (246, 240, 236, 255) if blanche else (186, 30, 34, 255)
	coeur = (232, 170, 90, 255) if blanche else (236, 110, 96, 255)
	for dx in range(-5, 6):
		for dy in range(-5, 6):
			d = abs(dx) + abs(dy) if blanche else max(abs(dx), abs(dy)) + 1
			if d <= (6 if blanche else 4) and 0 <= x + dx < L and 0 <= y + dy < H:
				px[x + dx, y + dy] = coeur if d <= 2 else couleur


def _paroi(at, sombre, clair, force):
	"""Colonne de lumière de `barrier` élargie à la case. Feuille d'origine : 0-2 = rideau
	strié, 3-14 = il se tasse, 15-24 = nappe au sol qui s'éteint."""
	planche = at.image("barrier.png")
	c = planche.width // 5

	def frame(i, k=1.0):
		im = planche.crop((i % 5 * c, i // 5 * c, i % 5 * c + c, i // 5 * c + c))
		# Le rideau n'occupe que 110 px de large sur 256 : étiré, il joint celui d'à côté.
		im = im.crop((73, 0, 183, 215)) if i < 15 else im.crop((10, 20, 246, 215))
		im = teinter(taille(im, L + 6, H, net=False), sombre, clair).crop((3, 0, L + 3, H))
		if i >= 3:            # en se tassant, le rideau tombe au sol au lieu de flotter
			f = toile()
			poser(f, rogner(im), L / 2, H - 2)
			im = f
		return opacite(im, k * force)

	n = VISUELS["mur_de_force"]["tenue"]
	montee = [frame(i) for i in (24, 22, 20, 17, 14, 12, 9, 6, 2, 1)][:MONTEE]
	tenue = [Image.blend(frame(1), frame(2), 0.5 + 0.5 * math.sin(2 * math.pi * i / n)) for i in range(n)]
	chute = [frame(i) for i in (4, 7, 10, 13, 16, 19, 22, 24)][:CHUTE]
	return montee, tenue, chute


def mur_de_force(at):
	montee, tenue, chute = _paroi(at, (20, 50, 160), (150, 215, 255), 0.82)
	return [montee + tenue + chute]


def voile_du_temple(at):
	montee, tenue, chute = _paroi(at, (190, 120, 30), (255, 244, 200), 0.8)
	# Des plis qui ondulent : une tenture, pas une paroi.
	xs = np.arange(L)
	n = len(tenue)
	for i, im in enumerate(tenue):
		pli = 0.62 + 0.38 * np.sin(2 * np.pi * (xs / 32 + i / n))
		a = np.asarray(im.getchannel("A"), dtype=float) * pli[None, :]
		im.putalpha(Image.fromarray(a.clip(0, 255).astype("uint8")))
	return [montee + tenue + chute]


def mur_de_glace(at):
	src = at.du_zip("crystals.zip", "32x32/crystal-icy.png")
	grands = [rogner(src.crop((0, 0, 64, 128))), rogner(src.crop((64, 0, 128, 128)))]
	petits = [rogner(src.crop((128, 0, 160, 64))), rogner(src.crop((128, 64, 160, 128)))]
	poses = [((0, 1), (0, 1)), ((1, 0), (1, 0)), ((0, 0), (1, 1))]
	lignes, tenue_n = [], VISUELS["mur_de_glace"]["tenue"]
	for v, ((a, b), (c, d)) in enumerate(poses):
		im = toile()
		poser(im, lumiere(taille(grands[b], 76, 150), 0.8), 92 if v % 2 else 36, H - 14)
		poser(im, lumiere(taille(grands[a], 70, 132), 0.9), 34 if v % 2 else 94, H - 10)
		poser(im, taille(petits[c], 48, 84), 64, H - 2)
		poser(im, taille(petits[d], 38, 58), 20 if v % 2 else 108, H - 1)
		poser(im, taille(petits[c], 34, 50), 106 if v % 2 else 22, H)
		# Un reflet en biais parcourt la glace, un tiers de boucle plus loin par variante.
		tenue = []
		y, x = np.mgrid[0:H, 0:L]
		for i in range(tenue_n):
			pos = ((i / tenue_n + v / 3) % 1) * 420 - 60
			bande = np.exp(-(((x + y * 0.6) - pos) / 14) ** 2) * 105
			arr = np.asarray(im).astype(float)
			arr[..., :3] += bande[..., None]
			tenue.append(Image.fromarray(arr.clip(0, 255).astype("uint8"), "RGBA"))
		lignes.append(statique(im, 60 + v, tenue))
	return lignes


def _rempart(tuile, haut, graine, jeu, clarte):
	"""Pan de mur : dessus éclairé et face, repris de la tuile 32 px de chaque variante. La
	face d'origine, faite pour un souterrain, est éclaircie pour se lire sur nos cartes."""
	lignes = []
	for v in range(3):
		dessus = tuile.crop((56, 0, 72, 40)).rotate(90, expand=True)          # 40×16
		dessus = taille(dessus.crop((v * 4, 0, v * 4 + 32, 16)), L, haut)
		x = 8 + v * 24
		face = tuile.crop((x, 74, x + 32, 96)) if x + 32 <= 88 else tuile.crop((56, 74, 88, 96))
		face = lumiere(taille(face, L, H - haut - jeu), clarte)
		im = toile()
		im.paste(dessus, (0, jeu))
		im.paste(face, (0, haut + jeu))
		# Arête du dessus et pied dans l'ombre : le pan a une épaisseur.
		arr = np.asarray(im).astype(float)
		arr[haut + jeu:haut + jeu + 5, :, :3] *= 0.45
		arr[H - 14:, :, :3] *= np.linspace(0.95, 0.5, 14)[:, None, None]
		im = Image.fromarray(arr.clip(0, 255).astype("uint8"), "RGBA")
		lignes.append(statique(im, graine + v))
	return lignes


def mur_de_pierre(at):
	return _rempart(at.image("brique.png"), 46, 70, 18, 3.6)


def muraille_cyclopeenne(at):
	return _rempart(at.image("blocs.png"), 50, 80, 0, 2.4)


def _prop(at, col, lig):
	im = at.du_zip("props.zip", "props_1x1.png").crop(
		(col * 128, lig * 256, col * 128 + 128, lig * 256 + 256))
	# L'ombre portée d'origine (noire, translucide) déborderait sur la case voisine.
	a = im.getchannel("A").point(lambda v: v if v > 150 else 0)
	im.putalpha(a)
	return rogner(im)


def barricade(at):
	lignes = []
	for v, (col, avant) in enumerate(((5, 4), (3, 7), (1, 5))):
		im = toile()
		fond, devant = _prop(at, col, 1), _prop(at, avant, 1)
		for p, cx, bas, lum in ((fond, 64, H - 22, 0.8), (devant, 64, H - 2, 1.25)):
			k = 122 / p.width
			poser(im, lumiere(taille(p, 122, min(p.height * k, 132), net=False), lum), cx, bas)
		lignes.append(statique(im, 90 + v))
	return lignes


def pavois_plante(at):
	p = rogner(at.image("pavois.png"))
	im = toile()
	poser(im, lumiere(taille(p, 108, 156), 1.25), 64, H)
	return [statique(im, 100)]


def mur_d_ossements(at):
	crane = taille(rogner(at.image("crane.png")), 46, 56, net=False)
	os_ = [_prop_os(at, i) for i in range(6)]
	lignes = []
	for v in range(3):
		rng = random.Random(110 + v)
		im = toile()
		# Des rangs de crânes calés d'os longs, comme aux parois des catacombes.
		for r, bas in enumerate((58, 84, 110, 136, H)):
			for n in range(4):
				o = rng.choice(os_).rotate(rng.uniform(-70, 70), expand=True, resample=Image.BICUBIC)
				poser(im, lumiere(o, 0.7 + 0.07 * r), 12 + n * 35 + rng.randrange(-6, 7), bas - 4)
			if r % 2 == 0 or r == 3:
				for n in range(3):
					c = crane.rotate(rng.uniform(-14, 14), expand=True, resample=Image.BICUBIC)
					c = teinter(c, (38, 28, 20), (238, 224, 190))
					poser(im, lumiere(c, 0.72 + 0.08 * r), 22 + n * 42 + (r % 4) * 4 + rng.randrange(-4, 5), bas)
		lignes.append(statique(im, 120 + v))
	return lignes


def _prop_os(at, i):
	"""Os de la dernière rangée de la planche ; ramené à une même longueur."""
	im = rogner(at.du_zip("props.zip", "props_1x1.png").crop((i * 128, 8 * 256 - 256, i * 128 + 128, 8 * 256 + 256)))
	return teinter(taille(im, 52, max(12, 52 * im.height / im.width), net=False), (70, 52, 36), (250, 238, 208))


def grille_de_dite(at):
	src = at.image("grille.png")
	# Quatre pas, d'ouverte à fermée ; 96 px par rangée.
	pas = [src.crop((28, r * 96 + 14, 120, r * 96 + 84)) for r in range(4)]

	def fer(i, chaleur):
		im = taille(pas[i], L, H - 6)
		im.putalpha(im.getchannel("A").point(lambda a: 255 if a > 60 else 0))
		plein = Image.new("RGBA", im.size, (90, 40, 30, 255))
		plein.putalpha(im.getchannel("A"))
		plein.alpha_composite(im)
		chaud = teinter(plein, (110 + 50 * chaleur, 14, 6), (255, 120 + 90 * chaleur, 50 + 40 * chaleur))
		f = toile()
		f.paste(chaud, (0, 6))
		return halo(f, (255, 70, 10), 6, 0.55 + 0.5 * chaleur)

	n = VISUELS["grille_de_dite"]["tenue"]
	montee = [opacite(fer(i, 1), k) for i, k in ((0, .3), (0, .7), (0, 1), (1, 1), (1, 1), (2, 1), (2, 1), (3, 1), (3, 1), (3, 1))]
	tenue = [fer(3, 0.5 + 0.5 * math.sin(2 * math.pi * i / n)) for i in range(n)]
	chute = [opacite(fer(i, 0.2), k) for i, k in ((3, 1), (2, 1), (2, 1), (1, 1), (1, .9), (0, .8), (0, .5), (0, .2))]
	return [montee + tenue + chute]


def prison_de_viviane(at):
	import py7zr
	dossier = os.path.join(at.dossier, "auras")
	if not os.path.isdir(dossier):
		with py7zr.SevenZipFile(at.chemin("auras.7z")) as z:
			z.extractall(dossier)
	pngs = sorted(os.path.join(r, f) for r, _d, fs in os.walk(dossier) for f in fs if f.endswith(".png"))
	par_dossier = {}
	for p in pngs:
		par_dossier.setdefault(os.path.dirname(p), []).append(p)
	aura = par_dossier[sorted(par_dossier)[-1]]          # l'anneau violet (aura 004)
	n = VISUELS["prison_de_viviane"]["tenue"]

	def frame(i, k=1.0, alpha=1.0):
		im = Image.open(aura[i * len(aura) // n]).convert("RGBA")
		cote = COTE_ANNEAU * k
		f = toile(COTE_ANNEAU, COTE_ANNEAU)
		im = im.resize((round(cote), round(cote)), Image.LANCZOS)
		f.paste(im, ((COTE_ANNEAU - im.width) // 2,) * 2)
		return opacite(f, alpha)

	montee = [frame(i % n, 1.35 - 0.35 * (i + 1) / MONTEE, (i + 1) / MONTEE) for i in range(MONTEE)]
	chute = [frame(i % n, 1 - 0.5 * (i + 1) / CHUTE, 1 - (i + 1) / CHUTE) for i in range(CHUTE)]
	return [montee + [frame(i) for i in range(n)] + chute]


def assembler(slug, lignes) -> Image.Image:
	v = VISUELS[slug]
	attendu = MONTEE + v["tenue"] + CHUTE
	if len(lignes) != v["variantes"] or any(len(li) != attendu for li in lignes):
		raise SystemExit(f"{slug} : {[len(li) for li in lignes]} images, attendu {v['variantes']} × {attendu}")
	l, h = lignes[0][0].size
	planche = toile(l * attendu, h * len(lignes))
	for y, ligne in enumerate(lignes):
		for x, im in enumerate(ligne):
			planche.paste(im, (x * l, y * h))
	return planche


def main(argv=None) -> int:
	ap = argparse.ArgumentParser(description=__doc__)
	ap.add_argument("--sources", required=True, help="dossier des archives téléchargées")
	ap.add_argument("--seulement", nargs="*", choices=sorted(VISUELS))
	args = ap.parse_args(argv)
	os.makedirs(SORTIE, exist_ok=True)
	at = Atelier(args.sources)
	for slug in args.seulement or VISUELS:
		chemin = os.path.join(SORTIE, slug + ".webp")
		planche = assembler(slug, globals()[slug](at))
		planche.save(chemin, "WEBP", quality=82, method=5)
		print(f"{slug} : {planche.size[0]}×{planche.size[1]}, {os.path.getsize(chemin) // 1024} Ko")
	return 0


if __name__ == "__main__":
	sys.exit(main())
