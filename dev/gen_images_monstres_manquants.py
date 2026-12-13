#!/usr/bin/env python
# dev/gen_images_monstres_manquants.py
# Illustrations des espèces dont le doc `espece:*` (dump le plus récent) nomme une image ABSENTE de
# templates/resources/monsters/ (32 au 13/12/2026 : bestiaire de Mésopotamie et du Japon), en LOT Gemini (batch, -50 %).
#
# Même modèle et même sortie que dev/gen_images_nettoyage_monstres.py (choix de l'auteur, 13/12/2026) :
# Nano Banana 3, `imageConfig.background = "TRANSPARENT"` → vrai PNG RGBA, AUCUN détourage local ; une réponse sans
# vraie transparence est refusée. Écrit sous le nom EXACT que porte déjà le doc (`espece.image`, en .webp sans perte,
# recadré au contenu) → aucun import : la base pointe déjà vers ces fichiers. Jamais d'écrasement d'un fichier présent.
# Gabarit : docs/prompts_images.md § 3 (fond transparent au lieu du fond uni à détourer) + bloc de style § 0.1 en entier.
#
#   python dev/gen_images_monstres_manquants.py preparer [--dump jsons/telluris-dump-….json] [--import jsons/x_a_importer.json]
#                                               → prompts (gratuit) ; `--import` : docs pas encore importés, qui priment sur le dump
#   python dev/gen_images_monstres_manquants.py compter
#   python dev/gen_images_monstres_manquants.py avancer      → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_monstres_manquants.py refaire a,b [--garder]  → remet ces clés au prochain lot ; l'image
#                                               actuelle est effacée, ou gardée en variante `…_transparent01.webp`

import argparse
import base64
import io
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gen_images_magasins as magasins  # noqa: E402
import gen_images_nettoyage_monstres as nettoyage  # noqa: E402
from utils import accord_espece  # noqa: E402

MONSTRES = nettoyage.MONSTRES
DOSSIER = os.path.join(magasins.RACINE, "dev", "batch", "monstres_manquants")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
RATIO = "1:1"  # docs/prompts_images.md § 0.3 : monstre carré

STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
		 "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
		 "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
		 "aucun filigrane.")
# docs/prompts_images.md § 3, traduction des tags en posture.
POSTURES = {
	"vol": "Elle est en vol, ailes déployées.",
	"predateur": "Attitude de chasse, griffes et crocs visibles, regard fixé sur sa proie.",
	"proie": "Attitude aux aguets, prête à fuir.",
	"aquatique": "Corps luisant, comme sortant de l'eau.",
	"mort_vivant": "Chair desséchée ou os apparents, lueur froide dans les orbites.",
}


def manquantes(docs, presents):
	"""PURE. {_id: doc} des espèces dont l'image `…_transparent…` n'est pas dans le dossier."""
	return {d["_id"]: d for d in docs
			if d.get("_id", "").startswith("espece:") and "_transparent" in (d.get("image") or "")
			and os.path.basename(d["image"]) not in presents}


def sujet_image(doc):
	"""PURE. « d'un Anzû », « d'une Lamashtu », « de Humbaba », « d'un des Sebitti »."""
	nom = accord_espece.nom_de(doc)
	if accord_espece.est_propre(doc):
		return accord_espece.groupe(doc, "du")
	if accord_espece.est_pluriel(doc):
		return ("d'une des " if accord_espece.est_feminin(doc) else "d'un des ") + nom
	return "d'" + accord_espece.groupe(doc, "un")


# Précisions d'ANATOMIE ajoutées au prompt d'une espèce, après une image ratée (relecture du 13/12/2026).
PRECISIONS = {
	"espece:oni": "Il a exactement deux bras, chacun terminé par une seule main griffue, et deux "
				  "jambes : aucun bras, aucune main, aucun doigt en trop.",
	"espece:kusarikku": "Il se tient debout sur DEUX jambes de taureau, comme un homme : ce n'est pas un centaure, il "
						"n'a ni corps de taureau à quatre pattes ni pattes avant.",
	"espece:kitsune": "Il n'a que deux ou trois queues, bien moins que les neuf queues d'un Kyūbi.",
}


def prompt_monstre(doc):
	"""PURE. Gabarit § 3, fond transparent ; ni « damier » ni « fond blanc » (déconseillés par Google)."""
	postures = " ".join(POSTURES[t] for t in POSTURES if t in (doc.get("tags") or []))
	precision = PRECISIONS.get(doc.get("_id"), "")
	return (f"Réalise l'image {sujet_image(doc)} (une seule créature, isolée), créature de fantasy médiévale : "
			f"{(doc.get('description') or '').strip()} {precision + ' ' if precision else ''}"
			f"{postures + ' ' if postures else ''}"
			f"La créature occupe environ 80 % de l'image, entière, sans membre coupé par le cadre, en vue de "
			f"trois-quarts. Fond transparent : rien d'autre que la créature, ni décor, ni sol, ni ombre portée, ni halo, "
			f"ni cadre. {STYLE}")


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": nettoyage.MODELE, "taille": nettoyage.TAILLE, "batch": None, "lots": [],
					   "images": {}, "echecs": []})


def _prompts():
	if not os.path.exists(PROMPTS):
		raise SystemExit("Lancer d'abord `preparer`.")
	with open(PROMPTS, encoding="utf-8") as f:
		return json.load(f)


def preparer(dump, imports=()):
	dump = dump or magasins._dump_le_plus_recent()
	docs = {d["_id"]: d for d in magasins._docs(dump) if d.get("_id")}
	for chemin in imports:  # docs à importer, pas encore dans le dump : ils priment
		docs.update({d["_id"]: d for d in magasins._docs(chemin) if d.get("_id")})
	# Les espèces déjà illustrées PAR CE LOT restent dans la liste : `refaire` doit pouvoir les renvoyer.
	faites = set(_manifeste()["images"].values())
	especes = manquantes(list(docs.values()), set(os.listdir(MONSTRES)) - faites)
	entrees = {d["_id"].split(":", 1)[1]: {"espece": eid, "fichier": os.path.basename(d["image"]),
										   "prompt": prompt_monstre(d)}
			   for eid, d in sorted(especes.items())}
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump(entrees, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Monstres sans image — {len(entrees)} prompts ({nettoyage.MODELE}, {nettoyage.TAILLE}, 1:1, sortie "
			  f"transparente) — dump `{os.path.basename(dump)}`", ""]
	for cle, e in entrees.items():
		lignes += [f"**`{e['espece']}`** → `{e['fichier']}`", "```", e["prompt"], "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(entrees)} espèce(s) sans image ({os.path.basename(dump)}) → {os.path.relpath(PROMPTS_MD, magasins.RACINE)}")


def compter():
	prompts, man = _prompts(), _manifeste()
	rest = [c for c in prompts if c not in man["images"]]
	print(f"{len(rest)}/{len(prompts)} image(s) à générer ({nettoyage.MODELE}, {nettoyage.TAILLE}) ; en lot ≈ "
		  f"{nettoyage.cout_usd(len(rest)):.2f} $ ({nettoyage.cout_usd(1):.4f} $/image)")


def requete(prompt):
	return {"contents": [{"parts": [{"text": prompt}]}],
			"generationConfig": {"responseModalities": ["IMAGE"],
								 "imageConfig": {"aspectRatio": RATIO, "imageSize": nettoyage.TAILLE,
												 "background": "TRANSPARENT"}}}


def _recuperer(man, prompts):
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in prompts or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		img = Image.open(io.BytesIO(base64.b64decode(part["inlineData"]["data"])))
		img.load()
		refus = nettoyage.transparence_reelle(img)
		if refus:  # aucun détourage local
			erreurs.append(f"{cle} : {refus} ({part['inlineData'].get('mimeType')})")
			man["echecs"].append({"cle": cle, "motif": refus, "lot": man["batch"]})
			continue
		cible = os.path.join(MONSTRES, prompts[cle]["fichier"])
		if os.path.exists(cible):
			erreurs.append(f"{cle} : {prompts[cle]['fichier']} existe déjà, rien d'écrasé")
			continue
		taille = nettoyage._ecrire_webp(img, cible)
		man["images"][cle] = prompts[cle]["fichier"]
		ecrites += 1
		print(f"  ✓ {prompts[cle]['fichier']} {taille[0]}x{taille[1]}")
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(prompts)} au total")
	for err in erreurs:
		print("  ✗", err)


def avancer():
	prompts, man = _prompts(), _manifeste()
	if man.get("batch"):
		statut = magasins.statut_lot(man["batch"])
		meta = statut.get("metadata") or statut
		etat = meta.get("state")
		print(man["batch"], "→", etat, "|", meta.get("batchStats"))
		if etat in magasins.ETATS_ECHOUES:
			print("⚠ Lot en échec :", json.dumps(statut.get("error") or meta, ensure_ascii=False)[:600])
			man["lots"].append(man["batch"])
			man["batch"] = None
			_manifeste(man)
		elif etat not in magasins.ETATS_REUSSIS and not statut.get("done"):
			print("En cours : rejouer `avancer` plus tard.")
		else:
			_recuperer(man, prompts)
		return
	rest = [c for c in prompts if c not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for c in rest:
			f.write(json.dumps({"key": c, "request": requete(prompts[c]["prompt"])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, nettoyage.MODELE, f"monstres-manquants-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s), ≈ {nettoyage.cout_usd(len(rest)):.2f} $) :", man["batch"])


def variante_libre(fichier, presents):
	"""PURE. `x_transparent.webp` → premier `x_transparent01.webp`, `…02`… libre (`.png` pris compte aussi)."""
	base = fichier.rsplit(".", 1)[0]
	n = 1
	while any(f"{base}{n:02d}{ext}" in presents for ext in (".webp", ".png")):
		n += 1
	return f"{base}{n:02d}.webp"


def refaire(cles, garder=False):
	"""Remet ces clés au prochain lot. `garder` : l'image actuelle devient une VARIANTE numérotée
	(tirée au sort en combat, utils/images_monstres.py) au lieu d'être effacée."""
	prompts, man = _prompts(), _manifeste()
	inconnues = [c for c in cles if c not in prompts]
	if inconnues:
		raise SystemExit(f"ERREUR : clé(s) inconnue(s) : {', '.join(inconnues)}")
	if man.get("batch"):
		raise SystemExit("ERREUR : un lot est en cours ; le terminer d'abord (`avancer`).")
	for c in cles:
		if man["images"].pop(c, None):
			actuel = os.path.join(MONSTRES, prompts[c]["fichier"])
			if garder:
				variante = variante_libre(prompts[c]["fichier"], set(os.listdir(MONSTRES)))
				os.rename(actuel, os.path.join(MONSTRES, variante))
				man.setdefault("variantes", {})[c] = variante
				print(f"  {prompts[c]['fichier']} → {variante}")
			else:
				os.remove(actuel)
	_manifeste(man)
	print(f"{len(cles)} clé(s) à refaire : {', '.join(cles)}")


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	p = argparse.ArgumentParser(description="Images des espèces sans fichier (lot Gemini, sortie transparente).")
	p.add_argument("action", choices=["preparer", "compter", "avancer", "refaire"])
	p.add_argument("cles", nargs="?", default="")
	p.add_argument("--dump", default=None)
	p.add_argument("--garder", action="store_true", help="refaire : l'image actuelle devient une variante numérotée")
	p.add_argument("--import", dest="imports", action="append", default=[])
	a = p.parse_args()
	if a.action == "preparer":
		preparer(a.dump, a.imports)
	elif a.action == "compter":
		compter()
	elif a.action == "avancer":
		avancer()
	else:
		refaire([c.strip() for c in a.cles.split(",") if c.strip()], a.garder)


if __name__ == "__main__":
	main()
