#!/usr/bin/env python
# dev/gen_cartes_sans_texte.py
# Cartes de pays (templates/resources/maps) débarrassées de leurs TEXTES, VILLES et FORTIFICATIONS, en LOT Gemini
# (batch, -50 %), modèle Nano Banana 3 — demandé explicitement par l'auteur le 12/12/2026 (CLAUDE.md règle 22).
# Prompt validé à la main par l'auteur sur france.webp, baltique_orientale.webp et plaine_europeenne.webp (déjà faites,
# hors liste). Liste tirée d'une revue visuelle des 108 fichiers (12/12) : globes, hameau_3D, fortifications.webp,
# atlantique_nord et islande (déjà propres) écartés.
#
#   python dev/gen_cartes_sans_texte.py compter    → cartes restantes et coût estimé (gratuit)
#   python dev/gen_cartes_sans_texte.py preparer   → dev/batch/cartes/requetes.jsonl (gratuit, rien n'est envoyé)
#   python dev/gen_cartes_sans_texte.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Sortie : le fichier d'origine est REMPLACÉ, même nom, même extension, mêmes dimensions (les repères de
# géoréférencement et les références des lieux restent valides) ; l'original est déplacé (jamais supprimé) dans
# dev/batch/cartes/anciennes/.

import base64
import io
import json
import os
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
CARTES = os.path.join(RACINE, "templates", "resources", "maps")
DOSSIER = os.path.join(RACINE, "dev", "batch", "cartes")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")

MODELE = "gemini-nano-banana-3"
TAILLE = "1K"
PROMPT = "Retire textes, villes et fortifications sur cette image"
# Tarif relevé le 12/12/2026 (sites tiers, page officielle à confirmer) : sortie 1K en lot 0,0168 $, entrée
# ~1 300 jetons à 0,75 $/M, réflexion (non désactivable) ~1 000 jetons à 3,75 $/M (estimation).
USD_PAR_IMAGE_LOT = 0.0168 + 1300 * 0.75e-6 + 1000 * 3.75e-6

# T = texte, V = villes, F = fortifications (revue du 12/12/2026) — documentaire, le prompt est le même pour toutes.
A_TRAITER = {
	# texte seulement
	**{f: "T" for f in (
		"afrique.webp", "alaska_yukon.webp", "amazonie.webp", "amerique_du_nord.webp", "amerique_du_sud.webp",
		"anahuac.webp", "anatolie.webp", "antarctique.webp", "aotearoa.webp", "appalaches_floride.webp",
		"arabie.webp", "arctique_canadien.webp", "asie.webp", "atacama_calchaqui.webp", "atlantique_sud.webp",
		"baie_d_hudson_labrador.webp", "baikal.webp", "bresil_atlantique.webp", "californie_grand_bassin.webp",
		"caraibes.webp", "chine_du_nord.webp", "chine_du_sud.webp", "cote_nord_ouest.webp", "deccan_lanka.webp",
		"detroit_de_bering.webp", "gange_himalaya.webp", "grandes_plaines.webp", "grands_lacs_americains.webp",
		"groenland.webp", "iakoutie.webp", "indochine.webp", "indus_cachemire.webp", "insulinde.webp",
		"japon.webp", "kamtchatka.webp", "madagascar.webp", "mandchourie_coree.webp", "mesopotamie.webp",
		"mexique_du_nord.webp", "mongolie.webp", "namib_kalahari.webp", "nouvelle_grenade.webp",
		"nouvelle_guinee_melanesie.webp", "ocean_indien.webp", "oceanie.webp", "pacifique_nord.webp",
		"pacifique_sud.webp", "pampa_parana.webp", "patagonie.webp", "pays_maya.webp", "perou_andes.webp",
		"perse.webp", "philippines_moluques.webp", "siberie_occidentale.webp", "steppe_kazakhe.webp",
		"tibet_tarim.webp", "transoxiane.webp", "world.webp")},
	# texte + villes
	**{f: "TV" for f in (
		"abyssinie.webp", "afrique_du_nord.webp", "basse_volga.webp", "europe.webp", "ifriqiya.webp", "italie.webp",
		"laponie.webp", "nubie.webp", "steppe_pontique.webp")},
	# texte + villes + fortifications
	**{f: "TVF" for f in (
		"angleterre.webp", "angola.webp", "australie.webp", "balkans.webp", "caucase.webp", "egypte.webp",
		"espagne.webp", "germanie_du_sud.webp", "grand_nord.webp", "grands_lacs.webp", "lac_tchad.webp", "le_cap.webp",
		"levant.webp", "manche.webp", "maroc.webp", "moscovie.webp", "pannonie.webp", "pologne_ruthenie.webp",
		"roumanie.webp", "scandinavie_meridionale.webp", "senegambie.webp", "volga_oural.webp", "zambeze.webp")},
	# villes + fortifications, sans texte
	**{f: "VF" for f in ("bassin_du_congo.webp", "cote_de_guinee.webp")},
}

# Rapports acceptés par `imageConfig.aspectRatio` : on prend le plus proche de l'original, puis on remet l'image
# reçue aux dimensions exactes de l'original.
RATIOS = ("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9")


def ratio_proche(largeur, hauteur):
	"""PURE. Le rapport accepté le plus proche de largeur/hauteur."""
	r = largeur / hauteur
	return min(RATIOS, key=lambda s: abs(int(s.split(":")[0]) / int(s.split(":")[1]) - r))


def _mime(nom):
	return "image/webp" if nom.lower().endswith(".webp") else "image/jpeg"


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": MODELE, "prompt": PROMPT, "batch": None, "lots": [], "images": {}, "echecs": []})


def _restantes(man):
	return [n for n in A_TRAITER if n not in man["images"]]


def compter():
	man = _manifeste()
	rest = _restantes(man)
	absentes = [n for n in A_TRAITER if not os.path.exists(os.path.join(CARTES, n))]
	print(f"{len(rest)}/{len(A_TRAITER)} carte(s) à traiter ; en lot ≈ {len(rest) * USD_PAR_IMAGE_LOT:.2f} $ "
		  f"({USD_PAR_IMAGE_LOT:.4f} $/image, {MODELE}, {TAILLE})")
	for n in absentes:
		print("  ⚠ absente :", n)


def preparer(rest=None):
	"""Écrit requetes.jsonl (une requête par carte restante) ; rend le nombre de requêtes. Gratuit."""
	man = _manifeste()
	rest = _restantes(man) if rest is None else rest
	os.makedirs(DOSSIER, exist_ok=True)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for n in rest:
			chemin = os.path.join(CARTES, n)
			with open(chemin, "rb") as img:
				octets = img.read()
			r = magasins.requete_gemini(PROMPT, base64.b64encode(octets).decode("ascii"), _mime(n))
			l, h = Image.open(io.BytesIO(octets)).size
			r["generationConfig"]["imageConfig"] = {"aspectRatio": ratio_proche(l, h), "imageSize": TAILLE}
			f.write(json.dumps({"key": n, "request": r}, ensure_ascii=False) + "\n")
	taille = os.path.getsize(REQUETES) / 1e6
	print(f"{len(rest)} requête(s) → {os.path.relpath(REQUETES, RACINE)} ({taille:.1f} Mo)")
	return len(rest)


def _recuperer(man):
	os.makedirs(ANCIENNES, exist_ok=True)
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in A_TRAITER or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		octets = base64.b64decode(part["inlineData"]["data"])
		rejet = magasins.image_degeneree(*magasins._mesures(octets))
		if rejet:
			erreurs.append(f"{cle} : image {rejet}")
			man["echecs"].append({"cle": cle, "motif": rejet, "lot": man["batch"]})
			continue
		cible = os.path.join(CARTES, cle)
		taille = Image.open(cible).size
		ancienne = os.path.join(ANCIENNES, cle)
		if not os.path.exists(ancienne):  # la toute première version est celle qu'on garde
			shutil.copy2(cible, ancienne)
		img = Image.open(io.BytesIO(octets)).convert("RGB")
		if img.size != taille:
			img = img.resize(taille, Image.LANCZOS)
		if cle.lower().endswith(".webp"):
			img.save(cible, "WEBP", quality=90)
		else:
			img.save(cible, "JPEG", quality=92)
		man["images"][cle] = cle
		ecrites += 1
		print("  ✓", cle)
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} carte(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(A_TRAITER)} au total")
	for e in erreurs:
		print("  ✗", e)


def avancer():
	man = _manifeste()
	if man.get("batch"):
		statut = magasins.statut_lot(man["batch"])
		meta = statut.get("metadata") or statut
		etat = meta.get("state")
		print(man["batch"], "→", etat, "|", meta.get("batchStats"))
		if etat in magasins.ETATS_ECHOUES:
			print("⚠ Lot en échec : ses requêtes repartiront au prochain `avancer`.")
			man["lots"].append(man["batch"])
			man["batch"] = None
			_manifeste(man)
			return
		if etat not in magasins.ETATS_REUSSIS and not statut.get("done"):
			print("En cours : rejouer `avancer` plus tard.")
			return
		_recuperer(man)
		return
	rest = _restantes(man)
	if not rest:
		print("Terminé : toutes les cartes sont traitées.")
		return
	preparer(rest)
	man["batch"] = magasins.soumettre_lot(REQUETES, MODELE, f"cartes-sans-texte-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s), ≈ {len(rest) * USD_PAR_IMAGE_LOT:.2f} $) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	actions = {"compter": compter, "preparer": preparer, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_cartes_sans_texte.py compter|preparer|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
