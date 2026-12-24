#!/usr/bin/env python
# dev/gen_images_colonies.py
# Images de la voie de colonisation (lot Gemini, CLAUDE.md règle 22), 19/12/2026 :
#   1. ICÔNES transparentes des paliers qui n'en ont pas (bourgade → ville), posées sur la carte du
#      pays (`colonisation.icones_du_palier` : `towns/<palier>_icon_generique.webp`). Générées sur fond
#      MAGENTA uni, l'icône du hameau jointe en image 1 pour le style, puis détourées
#      (`dev/detourer_image.detourer`). La brute est gardée dans dev/batch/colonies/brutes/.
#   2. CARTES DE MILIEU des trois premiers paliers (forêt, montagne, désert, côte, neige) :
#      `towns/colonie_<palier>_<milieu>01.jpg`. La carte générique du palier est jointe en image 1 :
#      même plan, même cadrage, portes au même endroit. Le modèle neuf peut alors reprendre la grille
#      du générique comme point de départ (`modeles`).
#
# Usage : python dev/gen_images_colonies.py preparer|compter|avancer|modeles
#   modeles → jsons/modeles_colonie_milieux_a_importer.json (lieux modèles des cartes présentes).

import base64
import copy
import glob
import io
import json
import os
import re
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gen_images_magasins as magasins  # noqa: E402
from detourer_image import detourer  # noqa: E402
from utils import images_relais  # noqa: E402

RACINE = magasins.RACINE
TOWNS = magasins.DOSSIER_TOWNS
DOSSIER = os.path.join(RACINE, "dev", "batch", "colonies")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")
BRUTES = os.path.join(DOSSIER, "brutes")
SORTIE_MODELES = os.path.join(RACINE, "jsons", "modeles_colonie_milieux_a_importer.json")

# docs/prompts_images.md § 0.1 et § 6, mot pour mot.
STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
		 "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
		 "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
		 "aucun filigrane.")
BATTLEMAP = ("Vue parfaitement verticale, vue du dessus, sans perspective, pour qu'une grille de cases se pose sur la "
			 "carte : les zones où l'on marche (terre battue, herbe rase, pavés) se distinguent nettement des "
			 "bâtiments, des murs et des obstacles. De larges espaces dégagés restent libres entre les constructions. "
			 "Aucun lieu de culte : ni église, ni chapelle, ni clocher. Aucun portail magique. Le lieu et la campagne "
			 "autour sont entièrement vides de personnages, de cavaliers et d'animaux de trait.")
FIN_CARTE = "La vue est aérienne. C'est une battlemap."

# ── 1. Icônes ────────────────────────────────────────────────────────────────────────────
REF_ICONE = "hameau_icon.webp"
FOND_ICONE = (255, 0, 255)
ICONES = {
	"bourgade": "une bourgade de colons : une palissade de pieux doublée d'un fossé sec, des tours de guet en bois "
				"aux angles, quatre portes de bois flanquées de tours, deux rues de terre qui se croisent sur une "
				"petite place, une dizaine de maisons à colombages aux toits de chaume et de tuiles, une grange, "
				"des potagers",
	"village": "un village fortifié : une enceinte basse de pierre maçonnée, continue, percée de portes entre deux "
			   "tourelles, deux rues de galets qui se croisent sur une place à fontaine, des maisons de pierre et de "
			   "colombages aux toits de tuiles rousses et d'ardoise, des vergers",
	"bourg": "un bourg fortifié : des murailles de pierre crénelées rythmées de tours carrées, des portes à herse, une "
			 "place de marché avec une halle couverte au centre, des rues pavées en croix bordées de maisons serrées, "
			 "une grande auberge et une maison commune sur la place",
	"petite_ville": "une petite ville fortifiée : de hautes murailles de pierre à tours rondes, des portes "
					"monumentales, deux grandes rues pavées qui se croisent sur une place centrale, des quartiers "
					"denses de maisons à plusieurs étages, des halles et des entrepôts, quelques jardins",
	"ville": "une ville fortifiée : une double enceinte de pierre aux tours massives, des douves en eau au pied du mur "
			 "extérieur, de grandes portes fortifiées avec un pont sur les douves, une grande place centrale, des "
			 "quartiers denses aux toits variés, une grande bâtisse à plusieurs ailes autour d'une cour",
}


def prompt_icone(palier):
	return (f"Réalise l'image d'une petite icône de carte représentant {ICONES[palier]}. Même style que l'image 1 : "
			"vue isométrique en plongée, maquette compacte vue de trois-quarts, contours nets et lisibles en petit, "
			"couleurs franches, le lieu posé sur un socle de terre et d'herbe à sa forme, sans décor autour. "
			"Aucun lieu de culte : ni église, ni chapelle, ni clocher. Aucun personnage, aucun animal. Le lieu "
			"occupe environ 85 % de l'image, entier, sans rien coupé par le cadre. Fond parfaitement uni et plat, "
			"magenta vif pur, sans dégradé, sans sol autour du socle, sans ombre portée, sans halo, sans reflet ni "
			"lumière colorée du fond sur le lieu : il ne contient aucune touche de magenta ni de rose. " + STYLE)


# ── 2. Cartes de milieu ──────────────────────────────────────────────────────────────────
PALIERS_CARTE = ("campement", "hameau", "bourgade")
NOMS_PALIER = {"campement": "Campement", "hameau": "Hameau", "bourgade": "Bourgade"}
SUJET = {
	"campement": "d'un campement de colons",
	"hameau": "d'un jeune hameau de colons",
	"bourgade": "d'une bourgade de colons",
}
# milieu → (tags du modèle, libellé, description). Les tags sont des `terrain_tags` de zone
# (relus au dump : foret, montagne, desert/aride, cote, neige/froid), c'est eux que
# `colonisation.modeles_proposes` recoupe avec les tags du site.
MILIEUX = {
	"foret": (["foret", "bois"], "forêt", (
		"Le milieu est une forêt dense de grands feuillus : le lieu occupe une clairière défrichée, semée de souches "
		"fraîchement coupées, cernée de troncs serrés et de fougères. Les constructions sont en rondins et en "
		"planches, aux toits de bardeaux et de mousse ; des tas de bûches et un chantier de bûcheron. Les sentiers "
		"sont de terre sombre couverte d'aiguilles et de feuilles.")),
	"montagne": (["montagne", "pente", "roche"], "montagne", (
		"Le milieu est la haute montagne : le lieu occupe un large replat d'herbe rase parmi les rochers et les "
		"éboulis, bordé de pins et d'escarpements gris. Les constructions sont en pierre sèche aux toits de lauzes "
		"plates ; des murets de pierre, des enclos à chèvres vides. Les chemins sont de terre et de pierraille.")),
	"desert": (["desert", "aride", "sable"], "désert", (
		"Le milieu est le désert : le lieu entoure une oasis, un point d'eau bordé de palmiers-dattiers, au milieu "
		"du sable ocre et des dunes basses. Les constructions sont en terre crue aux toits plats en terrasse, "
		"ombragées de toiles tendues ; les palissades sont de troncs de palmier et de terre. Les chemins sont de "
		"sable tassé et de terre battue.")),
	"cote": (["cote", "mer"], "côte", (
		"Le milieu est une côte : la mer et une plage de sable occupent le coin supérieur droit de l'image, avec "
		"un petit ponton de bois, deux barques tirées sur le sable et des filets qui sèchent sur des perches ; "
		"aucune porte ni aucun chemin d'entrée ne donne sur l'eau. Le reste est une lande d'herbe rase battue par "
		"le vent. Les constructions sont en pierre et en bois blanchi par le sel, aux toits de chaume.")),
	"neige": (["neige", "froid", "conifere"], "neige", (
		"Le milieu est une contrée nordique sous la neige : sapins noirs, congères, ruisseau gelé. Les "
		"constructions sont de lourdes maisons de bois aux toits pentus chargés de neige et aux cheminées qui "
		"fument. Les chemins et les cours sont déblayés, en terre brune et en neige tassée, nettement plus "
		"sombres que la neige vierge qui couvre le reste.")),
}
ENTREES_TXT = {
	"campement": "le même sentier unique, au milieu du bord inférieur de l'image",
	"hameau": "les deux mêmes portes, au milieu du bord inférieur et au milieu du bord supérieur",
	"bourgade": "les quatre mêmes portes, au milieu de chacun des quatre bords de l'image",
}


def generique(palier):
	return f"colonie_{palier}_generique01.jpg"


# Revue du 19/12 : au campement, « Les constructions sont… » du milieu changeait les tentes en
# maisons (un hameau) ; en forêt, des arbres poussaient DANS l'enceinte et bouchaient les rues.
TENTES = ("Comme dans l'image 1, ce n'est qu'un campement : des tentes de toile, un abri de bâche, des caisses, "
		  "le tas de bois et le poste de guet ; aucune maison, aucune cabane, aucune palissade, aucune enceinte. "
		  "Le milieu ne change que le sol, la végétation autour et la teinte des toiles.")
DEGAGE = ("Aucun arbre, aucun bosquet ni aucun buisson à l'intérieur de l'enceinte : les rues et les cours y "
		  "restent de terre battue, larges et dégagées, comme dans l'image 1.")


def prompt_carte(palier, milieu):
	decor = MILIEUX[milieu][2]
	if palier == "campement":
		decor = re.sub(r" Les constructions [^.]*\.", "", decor) + " " + TENTES
	elif milieu == "foret":
		decor += " " + DEGAGE
	return (f"Réalise l'image {SUJET[palier]}, avec EXACTEMENT le plan de l'image 1 : même cadrage, même "
			f"enceinte, mêmes rues et mêmes cours dégagées au même endroit, {ENTREES_TXT[palier]}, et les "
			f"bâtiments aux mêmes emplacements. Seul le milieu change. {decor} {BATTLEMAP} {STYLE} "
			f"{FIN_CARTE}")


def toutes():
	"""{clé: {titre, prompt, ref, ratio, sortie, genre}} — clé = nom de fichier final sans extension."""
	out = {}
	for p in ICONES:
		out[f"{p}_icon_generique"] = {"titre": f"Icône — {p}", "prompt": prompt_icone(p), "ref": REF_ICONE,
									  "ratio": "3:2", "genre": "icone"}
	for p in PALIERS_CARTE:
		ref = generique(p)
		with Image.open(images_relais.chemin(os.path.join(TOWNS, ref))) as im:
			ratio = magasins_ratio(*im.size)
		for m in MILIEUX:
			out[f"colonie_{p}_{m}01"] = {"titre": f"{NOMS_PALIER[p]} — {MILIEUX[m][1]}", "prompt": prompt_carte(p, m),
										 "ref": ref, "ratio": ratio, "genre": "carte"}
	assert all(e["prompt"].startswith("Réalise l'image") for e in out.values())
	return out


RATIOS = {"1:1": 1.0, "2:3": 2 / 3, "3:2": 1.5, "3:4": 0.75, "4:3": 4 / 3, "4:5": 0.8, "5:4": 1.25,
		  "9:16": 9 / 16, "16:9": 16 / 9, "21:9": 21 / 9}


def magasins_ratio(w, h):
	return min(RATIOS, key=lambda k: abs(RATIOS[k] - w / h))


def _ref_b64(nom):
	"""Image de référence ~1 Mpx ; une icône RGBA est posée sur le magenta du fond demandé."""
	im = Image.open(images_relais.chemin(os.path.join(TOWNS, nom)))
	if im.mode in ("RGBA", "LA", "P"):
		im = im.convert("RGBA")
		fond = Image.new("RGBA", im.size, FOND_ICONE + (255,))
		fond.alpha_composite(im)
		im = fond
	im = im.convert("RGB")
	r = (1_000_000 / (im.width * im.height)) ** 0.5
	if r < 1:
		im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
	t = io.BytesIO()
	im.save(t, "JPEG", quality=88)
	return base64.b64encode(t.getvalue()).decode()


def sans_magenta(chemin, ecart=28):
	"""Retire le liseré du fond : un pixel visible nettement plus rouge ET plus bleu que vert
	(teinte magenta que le détourage laisse sur les bords et les ouvertures) est ramené au gris de
	sa luminance ; ceux qui touchent la transparence et en sont presque purs deviennent transparents."""
	im = Image.open(chemin).convert("RGBA")
	px = im.load()
	w, h = im.size
	n = 0
	for y in range(h):
		for x in range(w):
			r, g, b, a = px[x, y]
			if a and r - g > ecart and b - g > ecart:
				m = min(r - g, b - g)
				if m > 90 and a < 255:
					px[x, y] = (0, 0, 0, 0)
				else:
					v = (r + g + b) // 3
					px[x, y] = (v, v, max(0, v - 8), a)
				n += 1
	im.save(chemin, "WEBP", lossless=True)
	return n


LARGEUR_ICONE = 640   # px : l'icône s'affiche sur 1,5 à 2,6 cases ; brute, ~1,6 Mo pièce


def alleger_icone(chemin, largeur=LARGEUR_ICONE, qualite=90):
	"""Ramène une icône détourée à `largeur` px (ratio gardé), WebP avec transparence."""
	im = Image.open(chemin).convert("RGBA")
	if im.width > largeur:
		im = im.resize((largeur, round(im.height * largeur / im.width)), Image.LANCZOS)
	im.save(chemin, "WEBP", quality=qualite, alpha_quality=100, method=6)


def preparer():
	tout = toutes()
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump(tout, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images de colonisation — {len(tout)} prompts (Gemini, lot)", ""]
	for k, e in tout.items():
		lignes += [f"**`{k}` — {e['titre']}** (image 1 : `{e['ref']}`, {e['ratio']})", "```", e["prompt"], "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(tout)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": magasins.MODELE_GEMINI, "batch": None, "lots": [], "images": {}, "echecs": []})


def compter():
	tout = toutes()
	rest = [k for k in tout if k not in _manifeste()["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(tout)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


def _ranger_ancienne(cible):
	"""Jamais d'écrasement (§ 0.6) : un fichier déjà là part dans anciennes/ sous `_vN`."""
	if not os.path.exists(cible):
		return
	os.makedirs(ANCIENNES, exist_ok=True)
	base, ext = os.path.splitext(os.path.basename(cible))
	n = 1
	while os.path.exists(os.path.join(ANCIENNES, f"{base}_v{n}{ext}")):
		n += 1
	shutil.move(cible, os.path.join(ANCIENNES, f"{base}_v{n}{ext}"))


def _recuperer(man, tout):
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in tout or cle in man["images"]:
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
		jpeg = "jpeg" in part["inlineData"].get("mimeType", "")
		if tout[cle]["genre"] == "icone":
			os.makedirs(BRUTES, exist_ok=True)
			brute = os.path.join(BRUTES, cle + (".jpg" if jpeg else ".png"))
			_ranger_ancienne(brute)
			with open(brute, "wb") as f:
				f.write(octets)
			cible = os.path.join(TOWNS, cle + ".webp")
			_ranger_ancienne(cible)
			detourer(brute, cible)
			sans_magenta(cible)
			alleger_icone(cible)
		else:
			cible = os.path.join(TOWNS, cle + (".jpg" if jpeg else ".png"))
			_ranger_ancienne(cible)
			with open(cible, "wb") as f:  # format du modèle gardé (prompts_images § 0.6)
				f.write(octets)
		man["images"][cle] = os.path.basename(cible)
		ecrites += 1
		print("  ✓", os.path.basename(cible))
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(tout)} au total")
	for e in erreurs:
		print("  ✗", e)


def avancer():
	man = _manifeste()
	tout = toutes()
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
		_recuperer(man, tout)
		return
	rest = [k for k in tout if k not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for k in rest:
			e = tout[k]
			r = magasins.requete_gemini(e["prompt"], _ref_b64(e["ref"]), "image/jpeg")
			r["generationConfig"]["imageConfig"]["aspectRatio"] = e["ratio"]
			f.write(json.dumps({"key": k, "request": r}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-colonies-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def refaire(cles):
	"""Range la version actuelle (anciennes/, `_vN`) et la rend à générer au prochain `avancer`."""
	man = _manifeste()
	for k in cles:
		nom = man["images"].pop(k, None)
		if nom:
			_ranger_ancienne(os.path.join(TOWNS, nom))
			print("  ↺", nom)
	_manifeste(man)


# ── Lieux modèles des cartes de milieu ───────────────────────────────────────────────────

def _dump():
	f = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(f, encoding="utf-8") as fh:
		return {d["_id"]: d for d in json.load(fh)["docs"]}, os.path.basename(f)


def modele_de_milieu(gen: dict, palier: str, milieu: str, image: str) -> dict:
	"""PURE. Lieu modèle de milieu : la grille, les murs nav et les entrées du GÉNÉRIQUE du palier
	(la carte en reprend le plan, prompt `prompt_carte`), point de départ à reprendre dans /admin/lieux."""
	tags, libelle, _ = MILIEUX[milieu]
	doc = {k: copy.deepcopy(v) for k, v in gen.items() if k not in ("_rev",)}
	doc.update({
		"_id": f"lieu:modele_colonie_{palier}_{milieu}",
		"label": f"{NOMS_PALIER[palier]} ({libelle})",
		"image": image,
		"tags": ["modele_colonie", palier] + tags,
	})
	if palier == "campement":
		# Le campement n'a pas d'enceinte : sa disposition varie d'une image à l'autre et la grille du
		# générique n'y tomberait pas. Grille OUVERTE (comme les modèles provisoires, gen_colonisation).
		w, h = doc["dimensions"]["x"], doc["dimensions"]["y"]
		doc["cells"] = [[1] * w for _ in range(h)]
		doc["nav"] = {}
	return doc


def modeles():
	sys.path.insert(0, RACINE)
	from utils import colonisation
	par_id, nom_dump = _dump()
	man = _manifeste()
	docs = []
	for p in PALIERS_CARTE:
		gen = par_id[f"lieu:modele_colonie_{p}"]
		for m in MILIEUX:
			image = man["images"].get(f"colonie_{p}_{m}01")
			if not image or not images_relais.existe(os.path.join(TOWNS, image)):
				continue
			doc = modele_de_milieu(gen, p, m, image)
			ancien = par_id.get(doc["_id"])
			if ancien and {k: v for k, v in ancien.items() if k != "_rev"} == doc:
				continue
			assert ancien is None, f"{doc['_id']} existe déjà au dump : retouche manuelle à ne pas écraser"
			assert colonisation.modele_valide(doc), doc["_id"]
			docs.append(doc)
	ids = [d["_id"] for d in docs]
	assert len(set(ids)) == len(ids)
	with open(SORTIE_MODELES, "w", encoding="utf-8") as f:
		json.dump({"docs": docs}, f, ensure_ascii=False, indent=1)
		f.write("\n")
	print(f"{len(docs)} modèle(s) (contre {nom_dump}) → {os.path.relpath(SORTIE_MODELES, RACINE)}")


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return refaire(sys.argv[2].split(","))
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer, "modeles": modeles}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_colonies.py preparer|compter|avancer|modeles|refaire a,b")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
