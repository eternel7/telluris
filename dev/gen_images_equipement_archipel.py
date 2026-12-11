#!/usr/bin/env python
# dev/gen_images_equipement_archipel.py
# Silhouettes du paperdoll (fiche d'équipement de /play) des Félins et des Oni (Auteur, 12/12/2026) :
# icons/equipement_<felin|oni>_<f|m>.png, lu par `_refreshPaperdollImg` (play_town_telluris.html).
# Chaque requête JOINT en exemple les silhouettes existantes DU MÊME SEXE (style de la série), mises
# à plat sur le fond magenta demandé ; la réponse est détourée par dev/detourer_image.py.
#
#   python dev/gen_images_equipement_archipel.py compter    → prompts.md, coût
#   python dev/gen_images_equipement_archipel.py avancer    → soumet / suit / récupère (PAYANT), puis détoure
#   python dev/gen_images_equipement_archipel.py choisir felin_f 2   → copie la variante retenue dans icons/
#
# Brut et détouré dans dev/batch/equipement_archipel/ ; rien n'est posé dans icons/ sans `choisir`.

import argparse
import base64
import io
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

DOSSIER = os.path.join(magasins.RACINE, "dev", "batch", "equipement_archipel")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ICONES = os.path.join(magasins.RACINE, "templates", "resources", "icons")
RATIO = "9:16"
VARIANTES = 1
MAGENTA = (255, 0, 255)

# Exemples joints, par sexe : les silhouettes les plus proches d'une carrure humaine, détaillées.
EXEMPLES = {"f": ["humain", "elfe", "nain"], "m": ["elfe", "hobbit", "nain"]}

SUJETS = {
	("felin", "f"): ("d'une Féline",
		"Ses traits de Lignée doivent se lire DANS la silhouette : des oreilles de chat pointues posées haut sur "
		"le crâne, qui dépassent nettement de la chevelure, et une longue queue de chat qui part du bas du dos, "
		"descend derrière une jambe et dépasse clairement sur le côté. Corps entièrement humain, élancé et souple, "
		"de taille humaine ; tête humaine, sans museau."),
	("felin", "m"): ("d'un Félin",
		"Ses traits de Lignée doivent se lire DANS la silhouette : des oreilles de chat pointues posées haut sur "
		"le crâne, qui dépassent nettement des cheveux, et une longue queue de chat qui part du bas du dos, "
		"descend derrière une jambe et dépasse clairement sur le côté. Corps entièrement humain, sec et souple, "
		"de taille humaine ; tête humaine, sans museau."),
	("oni", "f"): ("d'une Oni",
		"Son trait de Lignée doit se lire DANS la silhouette : deux cornes nettes et bien visibles qui sortent du "
		"front et montent au-dessus de la chevelure. Carrure humaine ordinaire, solide sans être massive : ce "
		"n'est ni une ogresse ni une créature démoniaque, mais une personne de taille humaine."),
	("oni", "m"): ("d'un Oni",
		"Son trait de Lignée doit se lire DANS la silhouette : deux cornes nettes et bien visibles qui sortent du "
		"front et montent au-dessus des cheveux. Carrure humaine ordinaire, solide sans être massive : ce n'est "
		"ni un ogre ni une créature démoniaque, mais une personne de taille humaine."),
}


def prompt(race, sexe):
	"""PURE. Prompt d'une silhouette ; les images jointes sont les exemples du même sexe."""
	qui, traits = SUJETS[(race, sexe)]
	ex = ", ".join(f"{'une' if sexe == 'f' else 'un'} {n}" for n in
				   [{"humain": "humaine" if sexe == "f" else "humain", "elfe": "elfe",
					 "nain": "naine" if sexe == "f" else "nain", "hobbit": "hobbit"}[x] for x in EXEMPLES[sexe]])
	return (f"Réalise l'image de la silhouette d'équipement {qui}, pour la fiche d'équipement d'un jeu de rôle "
			f"médiéval fantastique. Les {len(EXEMPLES[sexe])} images jointes sont des exemples de la MÊME SÉRIE "
			f"({ex}) : reprends EXACTEMENT leur style, leur cadrage et leur pose. Silhouette pleine, en pied, vue "
			f"de face, debout bien droite et symétrique, bras légèrement écartés du corps, jambes légèrement "
			f"écartées, pieds au sol. Tout le corps est d'un gris anthracite presque noir, uniforme ; AUCUN visage : "
			f"la tête est une ombre pleine, sans yeux, sans bouche, sans trait. Les pièces d'équipement — "
			f"épaulières, plastron ou brigandine, brassards, ceinture, jupe d'armes ou pans de tunique, jambières, "
			f"bottes — sont seulement suggérées par de fins liserés dorés et bronze, comme sur les exemples ; "
			f"aucune autre couleur. {traits} Fond magenta pur (#FF00FF), uni et plein cadre, sans ombre portée, "
			f"sans sol, sans décor, pour un détourage : la silhouette ne touche aucun bord et tient tout entière dans "
			f"le cadre, des pointes des oreilles ou des cornes jusqu'aux pieds, avec une marge. Aucune arme tenue "
			f"en main. Pas de texte visible, aucune lettre, aucune signature.")


def _exemple_b64(lignee, sexe):
	"""Silhouette existante mise à plat sur magenta (Gemini ne lit pas la transparence), en JPEG."""
	im = Image.open(os.path.join(ICONES, f"equipement_{lignee}_{sexe}.png")).convert("RGBA")
	fond = Image.new("RGBA", (im.width + 80, im.height + 80), MAGENTA + (255,))
	fond.paste(im, (40, 40), im)
	tampon = io.BytesIO()
	fond.convert("RGB").save(tampon, "JPEG", quality=90)
	return base64.b64encode(tampon.getvalue()).decode()


def entrees():
	return [{"key": f"{race}_{sexe}#{n}", "race": race, "sexe": sexe, "n": n}
			for race in ("felin", "oni") for sexe in ("f", "m") for n in range(1, VARIANTES + 1)]


def _requete(e):
	parts = [{"inlineData": {"mimeType": "image/jpeg", "data": _exemple_b64(x, e["sexe"])}}
			 for x in EXEMPLES[e["sexe"]]] + [{"text": prompt(e["race"], e["sexe"])}]
	return {"contents": [{"parts": parts}],
			"generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": RATIO}}}


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": magasins.MODELE_GEMINI, "batch": None, "lots": [], "images": {}})


def compter():
	total = entrees()
	print(f"{len(total)} silhouettes ({VARIANTES} variantes × 4) ; en lot ≈ "
		  f"{len(total) * magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH:.2f} €")
	os.makedirs(DOSSIER, exist_ok=True)
	with open(os.path.join(DOSSIER, "prompts.md"), "w", encoding="utf-8") as f:
		for race in ("felin", "oni"):
			for sexe in ("f", "m"):
				f.write(f"## equipement_{race}_{sexe}\n\nExemples joints : "
						+ ", ".join(f"equipement_{x}_{sexe}.png" for x in EXEMPLES[sexe])
						+ f"\n\n{prompt(race, sexe)}\n\n")
	print("prompts → " + os.path.relpath(os.path.join(DOSSIER, "prompts.md"), magasins.RACINE))


def _detourer(brut, sortie):
	subprocess.run([sys.executable, os.path.join(magasins.RACINE, "dev", "detourer_image.py"), brut, sortie],
				   check=True)


def avancer():
	man = _manifeste()
	if man.get("batch"):
		statut = magasins.statut_lot(man["batch"])
		meta = statut.get("metadata") or statut
		etat = meta.get("state")
		print(man["batch"], "→", etat, "|", meta.get("batchStats"))
		if etat in magasins.ETATS_ECHOUES:
			man["lots"].append(man["batch"]); man["batch"] = None; _manifeste(man)
			print("⚠ Lot en échec : ses requêtes repartiront au prochain `avancer`.")
			return
		if etat not in magasins.ETATS_REUSSIS and not statut.get("done"):
			print("En cours : rejouer `avancer` plus tard.")
			return
		par_cle = {e["key"]: e for e in entrees()}
		for cle, part, r in magasins.reponses_lot(man["batch"]):
			e = par_cle.get(cle)
			if not e or cle in man["images"] or not part:
				if e and not part:
					print("  ✗", cle, json.dumps(r.get("error") or r)[:200])
				continue
			base = f"{e['race']}_{e['sexe']}_{e['n']}"
			nom, motif = magasins._ecrire_image(DOSSIER, base, part, set(), nom_force=None)
			if not nom:
				print("  ✗", cle, motif)
				continue
			_detourer(os.path.join(DOSSIER, nom), os.path.join(DOSSIER, f"equipement_{base}.png"))
			man["images"][cle] = f"equipement_{base}.png"
		man["lots"].append(man["batch"]); man["batch"] = None; _manifeste(man)
		print(f"{len(man['images'])}/{len(par_cle)} silhouettes détourées dans "
			  + os.path.relpath(DOSSIER, magasins.RACINE))
	restantes = [e for e in entrees() if e["key"] not in man["images"]]
	if not restantes:
		print("Terminé. Choisir : `choisir <felin|oni>_<f|m> <n>`.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for e in restantes:
			f.write(json.dumps({"key": e["key"], "request": _requete(e)}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"equipement-archipel-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(restantes)} requête(s)) :", man["batch"])


def choisir(qui, n):
	src = os.path.join(DOSSIER, f"equipement_{qui}_{n}.png")
	dst = os.path.join(ICONES, f"equipement_{qui}.png")
	shutil.copyfile(src, dst)
	print(os.path.relpath(src, magasins.RACINE), "→", os.path.relpath(dst, magasins.RACINE))


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	p = argparse.ArgumentParser()
	sous = p.add_subparsers(dest="commande", required=True)
	sous.add_parser("compter")
	sous.add_parser("avancer")
	c = sous.add_parser("choisir")
	c.add_argument("qui")
	c.add_argument("n", type=int)
	a = p.parse_args()
	if a.commande == "compter":
		compter()
	elif a.commande == "avancer":
		avancer()
	else:
		choisir(a.qui, a.n)


if __name__ == "__main__":
	main()
