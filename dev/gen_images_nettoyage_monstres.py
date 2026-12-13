#!/usr/bin/env python
# dev/gen_images_nettoyage_monstres.py
# Nettoyage, en LOT Gemini (batch, -50 %), des monstres détourés de templates/resources/monsters/ dont le détourage
# a laissé la couleur du fond de génération (magenta ou vert) : LISERÉ fluo tout le long du contour (le remplissage
# s'est arrêté avant le bord) et TROUS intérieurs (entre un bras et le corps, déchirures d'un vêtement, entre les
# jambes) restés pleins de magenta ou de vert, parfois aussi un souffle ou une aura teintés par le fond.
#
# Méthode (choix de l'auteur, 13/12/2026) : Nano Banana 3 (`gemini-nano-banana-3`), SEUL modèle à rendre un vrai
# PNG RGBA (`imageConfig.background = "TRANSPARENT"`), et qui garde l'alpha d'une image RGBA reçue en entrée. On lui
# envoie le monstre TEL QUEL (PNG transparent, complété en transparent au ratio le plus proche) ; il rend lui-même
# transparents les trous et le liseré. AUCUN re-détourage local : une réponse sans vraie transparence est REFUSÉE.
# Sortie : WebP sans perte, recadré au contenu, sous le MÊME nom → aucun doc `espece:*` à réimporter
# (utils/images_monstres.py lit le dossier par nom de base).
#
#   python dev/gen_images_nettoyage_monstres.py preparer [--seuil 10] [--tout] [--avec a,b] [--sans c,d]
#                                               → mesure, entrées dev/batch/nettoyage_monstres/entrees/ + prompts (gratuit)
#   python dev/gen_images_nettoyage_monstres.py compter       → images restantes et coût estimé
#   python dev/gen_images_nettoyage_monstres.py essai [cle]   → lot d'UNE image (PAYANT, ≈ 0,02 $) : la transparence
#                                               passe-t-elle par le batch ? Puis `avancer` pour le suivre / récupérer
#   python dev/gen_images_nettoyage_monstres.py avancer       → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_nettoyage_monstres.py refaire a,b   → remet ces clés au prochain lot (entrée = l'ORIGINE)
#
# L'ancienne version est déplacée (jamais supprimée) dans dev/batch/nettoyage_monstres/anciennes/, l'original gardé
# dans origines/ (entrée de tout `refaire`), la réponse brute dans brutes/.

import argparse
import base64
import io
import json
import os
import shutil
import sys

from PIL import Image, ImageChops, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

MONSTRES = os.path.join(magasins.RACINE, "templates", "resources", "monsters")
DOSSIER = os.path.join(magasins.RACINE, "dev", "batch", "nettoyage_monstres")
ENTREES = os.path.join(DOSSIER, "entrees")
ORIGINES = os.path.join(DOSSIER, "origines")
ANCIENNES = os.path.join(DOSSIER, "anciennes")
BRUTES = os.path.join(DOSSIER, "brutes")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MESURES = os.path.join(DOSSIER, "mesures.json")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")

# Dérogation à MODELE_GEMINI demandée par l'auteur pour CE lot : seul modèle à sortir de l'alpha.
MODELE = "gemini-nano-banana-3"
TAILLE = "1K"  # choix de l'auteur (13/12/2026)
# Grille Google (aistudio.google.com/docs/pricing, relue le 13/12/2026), en dollars, mode batch.
USD_SORTIE_BATCH = {"1K": 0.0168, "2K": 0.0252, "4K": 0.0567}
USD_ENTREE_BATCH_PAR_MJETON = 0.75
JETONS_ENTREE_ESTIMES = 2500  # image d'entrée + prompt : non publié par Google pour ce modèle → estimation haute
# Ratios acceptés par Nano Banana 3 (`imageConfig.aspectRatio`).
RATIOS = ["1:1", "1:4", "4:1", "1:8", "8:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]
MARGE = 0.04          # part du grand côté laissée transparente autour de la créature
COTE_MAX = 1536       # px : l'entrée est réduite au-delà
SEUIL_DEFAUT = 10.0   # % du liseré (bande de 3 px au contour) de teinte magenta ou verte
TROU_MIN = 10         # px (vignette 512) de couleur clé quasi pure À L'INTÉRIEUR : un trou resté plein
ALPHA_MIN = 0.05      # part minimale de pixels transparents d'une réponse : en dessous, pas de vraie transparence
ESSAI_DEFAUT = "nereide_transparent"  # liseré ET trous magenta, cheveux fins : le cas le plus parlant


def _pixels(img):
	lire = getattr(img, "get_flattened_data", None) or img.getdata
	return list(lire())


def mesurer(img):
	"""PURE. Contamination d'un monstre détouré (image ou chemin), sur une vignette 512 :
	`liseré_*` = % de la bande de contour (≈ 3 px) de teinte magenta / verte saturée,
	`trous_*` = pixels intérieurs de couleur clé quasi pure (un trou resté plein)."""
	im = (Image.open(img) if isinstance(img, str) else img).convert("RGBA")
	im.thumbnail((512, 512))
	a = im.getchannel("A").point(lambda v: 255 if v > 8 else 0)
	bande = ImageChops.subtract(a, a.filter(ImageFilter.MinFilter(7)))
	rgb = im.convert("RGB")
	c = {"liseré_magenta": 0, "liseré_vert": 0, "bande": 0, "trous_magenta": 0, "trous_vert": 0}
	for (h, s, v), (r, g, b), al, bd in zip(_pixels(rgb.convert("HSV")), _pixels(rgb), _pixels(a), _pixels(bande)):
		if not al:
			continue
		if bd:
			c["bande"] += 1
			c["liseré_magenta"] += 200 <= h <= 240 and s >= 80 and v >= 80
			c["liseré_vert"] += 60 <= h <= 110 and s >= 80 and v >= 80
		else:
			c["trous_magenta"] += r > 180 and b > 180 and g < 90
			c["trous_vert"] += g > 180 and r < 110 and b < 110
	n = max(1, c.pop("bande"))
	c["liseré_magenta"] = round(100 * c["liseré_magenta"] / n, 1)
	c["liseré_vert"] = round(100 * c["liseré_vert"] / n, 1)
	return c


def parasites(m, seuil):
	"""PURE. Couleurs parasites retenues (["magenta"], ["vert"], les deux, ou [] = image saine)."""
	return [k for k in ("magenta", "vert") if m[f"liseré_{k}"] >= seuil or m[f"trous_{k}"] >= TROU_MIN]


def ratio_proche(w, h):
	"""PURE. Le ratio accepté le plus proche de w/h (le cadre est complété en transparent, jamais rogné)."""
	def val(r):
		a, b = r.split(":")
		return int(a) / int(b)
	return min(RATIOS, key=lambda r: abs(val(r) - w / h) / (w / h))


def cadre_transparent(img, ratio):
	"""PURE. Créature centrée sur un cadre TRANSPARENT de `ratio`, avec MARGE ; réduite à COTE_MAX."""
	img = img.convert("RGBA")
	a, b = (int(x) for x in ratio.split(":"))
	w, h = img.size
	W, H = w * (1 + 2 * MARGE), h * (1 + 2 * MARGE)
	if W / H < a / b:
		W = H * a / b
	else:
		H = W * b / a
	W, H = round(W), round(H)
	toile = Image.new("RGBA", (W, H), (0, 0, 0, 0))
	toile.alpha_composite(img, ((W - w) // 2, (H - h) // 2))
	if max(W, H) > COTE_MAX:
		k = COTE_MAX / max(W, H)
		toile = toile.resize((round(W * k), round(H * k)), Image.LANCZOS)
	return toile


def transparence_reelle(img):
	"""PURE. Motif du refus d'une réponse sans vraie transparence, ou None : pas de canal alpha, trop peu de pixels
	transparents (damier peint, fond opaque), ou des coins opaques."""
	if img.mode not in ("RGBA", "LA") and "transparency" not in img.info:
		return "sans canal alpha"
	a = img.convert("RGBA").getchannel("A")
	px = _pixels(a)
	if sum(1 for v in px if v < 16) / len(px) < ALPHA_MIN:
		return "fond opaque (alpha quasi plein)"
	w, h = a.size
	if any(a.getpixel(p) > 128 for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))):
		return "coins opaques"
	return None


def nom_lisible(fichier):
	return fichier.split("_transparent")[0].replace("_", " ")


COULEURS = {"magenta": "magenta, rose fluo ou violet", "vert": "vert fluo ou vert vif"}


def prompt_nettoyage(nom, parasites_):
	"""PURE. Consigne de RETOUCHE de l'image 1 (aucune création). Ni « damier » ni « fond blanc » : la doc
	Google les déconseille avec une sortie transparente."""
	coul = " et ".join(COULEURS[p] for p in parasites_)
	return (
		f"Retouche l'image 1 : c'est l'illustration détourée d'une créature de fantasy médiévale ({nom}), dont le "
		f"fond est transparent. Elle a été peinte à l'origine sur un fond {coul}, puis ce fond a été mal retiré : il en "
		f"reste des traces que tu dois faire disparaître, et UNIQUEMENT elles.\n"
		f"1. Le liseré : un fin contour {coul} longe toute la silhouette (poils, plumes, cheveux, griffes, bords des "
		f"vêtements et des ailes). Supprime-le : le bord de la créature doit être net et dans les couleurs naturelles de "
		f"la partie qu'il borde, puis transparent juste au-delà, sans aucun halo coloré.\n"
		f"2. Les trous : toute zone {coul} plate et sans relief À L'INTÉRIEUR de la silhouette — entre un bras et le "
		f"corps, entre les jambes ou les pattes, sous une aile, entre des doigts, dans les déchirures, les mailles et les "
		f"jours d'un vêtement, d'une cape ou d'un drapé, entre des mèches ou des tentacules — est du fond qui se voit à "
		f"travers : rends-la entièrement transparente, comme le fond autour de la créature.\n"
		f"3. Les reflets : si la créature, son souffle, sa fumée, son aura ou un effet magique ont pris par endroits une "
		f"teinte {coul} venue du fond, rends-leur leur couleur naturelle (souffle froid blanc bleuté, fumée grise, feu "
		f"orange…).\n"
		f"Garde en revanche les couleurs qui appartiennent vraiment à la créature (écailles, peau, yeux, joyaux, magie "
		f"peints avec ombres et lumières) : ne retire que la couleur parasite, plate, du fond.\n"
		f"Ne change rien d'autre : même créature, même pose, même cadrage, mêmes proportions, mêmes détails, mêmes "
		f"couleurs, même style de peinture, même éclairage, même taille dans l'image. N'ajoute ni décor, ni sol, ni ombre "
		f"portée, ni halo, ni texte. Tout ce qui n'est pas la créature reste transparent, et la créature ne doit "
		f"contenir plus aucune touche de {coul}."
	)


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": MODELE, "taille": TAILLE, "batch": None, "batch_cles": None, "lots": [],
					   "images": {}, "echecs": []})


def _prompts():
	if not os.path.exists(PROMPTS):
		raise SystemExit("Lancer d'abord `preparer`.")
	with open(PROMPTS, encoding="utf-8") as f:
		return json.load(f)


def _source(fichier):
	"""L'image d'ORIGINE fait foi : une image déjà nettoyée se relit depuis origines/."""
	o = os.path.join(ORIGINES, fichier)
	return o if os.path.exists(o) else os.path.join(MONSTRES, fichier)


def preparer(seuil, tout, avec, sans):
	if os.path.isdir(ENTREES):
		shutil.rmtree(ENTREES)  # entrées régénérées (format changé : PNG transparent)
	os.makedirs(ENTREES)
	mesures, entrees = {}, {}
	fichiers = sorted(f for f in os.listdir(MONSTRES) if f.endswith(".webp"))
	for i, f in enumerate(fichiers, 1):
		cle = f[:-5]
		img = Image.open(_source(f))
		m = mesurer(img)
		mesures[cle] = m
		par = parasites(m, seuil)
		if cle in avec and not par:
			par = ["magenta"] if m["liseré_magenta"] >= m["liseré_vert"] else ["vert"]
		if (par or tout) and cle not in sans:
			par = par or ["magenta"]
			ratio = ratio_proche(*img.size)
			cadre_transparent(img, ratio).save(os.path.join(ENTREES, cle + ".png"), optimize=True)
			entrees[cle] = {"fichier": f, "parasites": par, "ratio": ratio, "mesure": m,
							"prompt": prompt_nettoyage(nom_lisible(f), par)}
		if i % 50 == 0:
			print(f"  {i}/{len(fichiers)}…")
	with open(MESURES, "w", encoding="utf-8") as fh:
		json.dump(mesures, fh, ensure_ascii=False, indent="\t")
	with open(PROMPTS, "w", encoding="utf-8") as fh:
		json.dump(entrees, fh, ensure_ascii=False, indent="\t")
	lignes = [f"# Nettoyage des monstres — {len(entrees)} image(s) / {len(fichiers)} ({MODELE}, {TAILLE}, sortie "
			  f"transparente ; seuil liseré {seuil} %, trous ≥ {TROU_MIN} px)", "",
			  "| image | parasite | liseré M % | liseré V % | trous M | trous V | ratio |", "|---|---|---|---|---|---|---|"]
	for cle, e in entrees.items():
		m = e["mesure"]
		lignes.append(f"| `{cle}` | {'+'.join(e['parasites'])} | {m['liseré_magenta']} | {m['liseré_vert']} | "
					  f"{m['trous_magenta']} | {m['trous_vert']} | {e['ratio']} |")
	vus = set()
	lignes += ["", "## Prompts (un par couleur parasite ; seul le nom de la créature change)", ""]
	for e in entrees.values():
		k = tuple(e["parasites"])
		if k not in vus:
			vus.add(k)
			lignes += [f"**{'+'.join(k)}** (ex. `{e['fichier']}`)", "```", e["prompt"], "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as fh:
		fh.write("\n".join(lignes))
	print(f"{len(entrees)} image(s) à nettoyer sur {len(fichiers)} → {os.path.relpath(PROMPTS_MD, magasins.RACINE)}")


def cout_usd(n, taille=TAILLE):
	"""PURE. Coût estimé de `n` images en batch (sortie publiée + entrée estimée)."""
	return n * (USD_SORTIE_BATCH[taille] + JETONS_ENTREE_ESTIMES * USD_ENTREE_BATCH_PAR_MJETON / 1e6)


def compter():
	prompts, man = _prompts(), _manifeste()
	rest = [c for c in prompts if c not in man["images"]]
	print(f"{len(rest)}/{len(prompts)} image(s) à nettoyer ({MODELE}, {TAILLE}) ; en lot ≈ {cout_usd(len(rest)):.2f} $ "
		  f"({cout_usd(1):.4f} $/image)")


def requete(e, cle):
	"""Corps `generateContent` : l'image d'entrée (PNG RGBA) AVANT le texte, sortie transparente."""
	with open(os.path.join(ENTREES, cle + ".png"), "rb") as f:
		b64 = base64.b64encode(f.read()).decode("ascii")
	return {"contents": [{"parts": [{"inlineData": {"mimeType": "image/png", "data": b64}}, {"text": e["prompt"]}]}],
			"generationConfig": {"responseModalities": ["IMAGE"],
								 "imageConfig": {"aspectRatio": e["ratio"], "imageSize": TAILLE,
												 "background": "TRANSPARENT"}}}


def _ecrire_webp(img, cible):
	img = img.convert("RGBA")
	bbox = img.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
	img = img.crop(bbox) if bbox else img
	img.save(cible, "WEBP", lossless=True, method=6, exact=False)
	return img.size


def _recuperer(man, prompts):
	for d in (ANCIENNES, BRUTES, ORIGINES):
		os.makedirs(d, exist_ok=True)
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in prompts or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		octets = base64.b64decode(part["inlineData"]["data"])
		mime = part["inlineData"].get("mimeType", "")
		brute = os.path.join(BRUTES, cle + (".jpg" if "jpeg" in mime else ".png"))
		with open(brute, "wb") as f:
			f.write(octets)
		img = Image.open(io.BytesIO(octets))
		img.load()
		refus = transparence_reelle(img)
		if refus:  # aucun re-détourage local : on note et on n'écrit rien
			erreurs.append(f"{cle} : {refus} ({mime}) — brute gardée : {os.path.relpath(brute, magasins.RACINE)}")
			man["echecs"].append({"cle": cle, "motif": refus, "lot": man["batch"]})
			continue
		e = prompts[cle]
		cible = os.path.join(MONSTRES, e["fichier"])
		origine = os.path.join(ORIGINES, e["fichier"])
		if not os.path.exists(origine):
			shutil.copy2(cible, origine)
		n = 1
		while os.path.exists(os.path.join(ANCIENNES, f"{cle}_v{n}.webp")):
			n += 1
		shutil.move(cible, os.path.join(ANCIENNES, f"{cle}_v{n}.webp"))
		taille = _ecrire_webp(img, cible)
		apres = mesurer(cible)
		man["images"][cle] = {"fichier": e["fichier"], "avant": e["mesure"], "apres": apres}
		ecrites += 1
		av = e["mesure"]
		print(f"  ✓ {e['fichier']} {taille[0]}x{taille[1]} ; liseré M {av['liseré_magenta']}→{apres['liseré_magenta']} % "
			  f"V {av['liseré_vert']}→{apres['liseré_vert']} % ; trous M {av['trous_magenta']}→{apres['trous_magenta']} "
			  f"V {av['trous_vert']}→{apres['trous_vert']}")
	man["lots"].append(man["batch"])
	man["batch"] = man["batch_cles"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) nettoyée(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(prompts)} au total")
	for err in erreurs:
		print("  ✗", err)
	print("Regarder le résultat sur fond sombre ET clair ; `refaire a,b` pour renvoyer une image ratée.")


def _soumettre(man, prompts, cles, nom):
	with open(REQUETES, "w", encoding="utf-8") as f:
		for c in cles:
			f.write(json.dumps({"key": c, "request": requete(prompts[c], c)}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, MODELE, nom)
	man["batch_cles"] = cles
	_manifeste(man)
	print(f"Lot soumis ({len(cles)} requête(s), ≈ {cout_usd(len(cles)):.2f} $) :", man["batch"])


def _suivre(man, prompts):
	"""True si un lot est encore en cours (rien d'autre à faire)."""
	if not man.get("batch"):
		return False
	statut = magasins.statut_lot(man["batch"])
	meta = statut.get("metadata") or statut
	etat = meta.get("state")
	print(man["batch"], "→", etat, "|", meta.get("batchStats"))
	if etat in magasins.ETATS_ECHOUES:
		print("⚠ Lot en échec :", json.dumps(statut.get("error") or meta, ensure_ascii=False)[:600])
		man["lots"].append(man["batch"])
		man["batch"] = man["batch_cles"] = None
		_manifeste(man)
		return True
	if etat not in magasins.ETATS_REUSSIS and not statut.get("done"):
		print("En cours : rejouer `avancer` plus tard.")
		return True
	_recuperer(man, prompts)
	return True


def essai(cle):
	prompts, man = _prompts(), _manifeste()
	if man.get("batch"):
		raise SystemExit("ERREUR : un lot est en cours ; `avancer` pour le suivre.")
	if cle not in prompts:
		raise SystemExit(f"ERREUR : {cle} hors du lot préparé.")
	_soumettre(man, prompts, [cle], "nettoyage-monstres-essai")


def avancer():
	prompts, man = _prompts(), _manifeste()
	if _suivre(man, prompts):
		return
	rest = [c for c in prompts if c not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont nettoyées.")
		return
	_soumettre(man, prompts, rest, f"nettoyage-monstres-{len(man['lots']) + 1}")


def refaire(cles):
	prompts, man = _prompts(), _manifeste()
	inconnues = [c for c in cles if c not in prompts]
	if inconnues:
		raise SystemExit(f"ERREUR : clé(s) hors du lot préparé : {', '.join(inconnues)}")
	if man.get("batch"):
		raise SystemExit("ERREUR : un lot est en cours ; le terminer d'abord (`avancer`).")
	for c in cles:
		man["images"].pop(c, None)
	_manifeste(man)
	print(f"{len(cles)} clé(s) à refaire : {', '.join(cles)}")


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	p = argparse.ArgumentParser(description="Nettoyage Gemini (lot) des monstres mal détourés.")
	p.add_argument("action", choices=["preparer", "compter", "essai", "avancer", "refaire"])
	p.add_argument("cles", nargs="?", default="", help="essai : une clé ; refaire : clés séparées par des virgules")
	p.add_argument("--seuil", type=float, default=SEUIL_DEFAUT, help="%% du liseré de teinte parasite pour retenir une image")
	p.add_argument("--tout", action="store_true", help="retenir toutes les images, même saines à la mesure")
	p.add_argument("--avec", default="", help="clés à retenir malgré la mesure")
	p.add_argument("--sans", default="", help="clés à écarter malgré la mesure")
	a = p.parse_args()
	liste = lambda s: {x.strip().removesuffix(".webp") for x in s.split(",") if x.strip()}  # noqa: E731
	if a.action == "preparer":
		preparer(a.seuil, a.tout, liste(a.avec), liste(a.sans))
	elif a.action == "compter":
		compter()
	elif a.action == "essai":
		essai(a.cles.removesuffix(".webp") or ESSAI_DEFAUT)
	elif a.action == "avancer":
		avancer()
	else:
		refaire(sorted(liste(a.cles)))


if __name__ == "__main__":
	main()
