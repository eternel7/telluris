#!/usr/bin/env python
# dev/gen_images_influence_auxerre.py
# Images de l'influence à Auxerre (dev/gen_influence_auxerre.py, Auteur 10/12/2026) : portraits des trois
# personnalités neuves qu'on voit (le Maître de la vente n'est jamais vu : aucun portrait), des cinq intermédiaires
# neufs, et des deux lieux neufs (le palais comtal, la charbonnière des Bons Cousins). Lot Gemini (batch, −50 %).
# Règles : docs/prompts_images.md (« Réalise l'image de… », style en entier, aucun nom propre dans un prompt).
#
#   python dev/gen_images_influence_auxerre.py preparer   → dev/batch/influence_auxerre/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_influence_auxerre.py compter    → images restantes et coût estimé
#   python dev/gen_images_influence_auxerre.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Sortie : templates/resources/pnj/<base>.webp (portraits) et templates/resources/towns/<base>.webp (lieux).
# Une image déjà présente n'est jamais écrasée : elle part dans dev/batch/influence_auxerre/anciennes/.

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
DOSSIER = os.path.join(RACINE, "dev", "batch", "influence_auxerre")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")
PLAFOND = 13  # dix images, et de quoi en refaire trois sans redemander

# docs/prompts_images.md § 0.1 bis (portraits) et § 0.1 (lieux), écrits en entier.
STYLE_PORTRAIT = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
				  "peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse relevée de touches "
				  "de couleurs vives, proportions crédibles ; pas une photographie. Image entièrement dépourvue "
				  "d'écriture : aucun nom, aucune lettre, aucune signature, aucun monogramme, aucun filigrane, aucune "
				  "enseigne lisible.")
STYLE_LIEU = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
			  "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
			  "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
			  "aucun filigrane.")
# § 0.2 : phrase de l'Auteur telle quelle, puis la répartition égale (consigne du 10/10/2026).
FOULE = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation. Ils sont en "
		 "proportions égales, chacun différent par l'âge, la carrure, les cheveux et la tenue ; les ogres ont un teint "
		 "de peau humain, jamais vert, ni orcs ni trolls ; les nains et les hobbits sont à hauteur d'enfant.")
CAD = "Il se tient légèrement décalé du centre et regarde droit vers le spectateur."
CAD_F = "Elle se tient légèrement décalée du centre et regarde droit vers le spectateur."
VILLE = ("dans une cité fortifiée de taille moyenne d'un monde médiéval fantastique, bâtie sur une colline au bord "
		 "d'une rivière, entourée de forêts denses et de coteaux de vigne ; maisons à colombages et toits de tuiles brunes")
BOIS = ("dans une forêt dense de chênes et de hêtres d'un monde médiéval fantastique, loin des remparts d'une cité "
		"qu'on ne voit pas")
OGRE = "au teint de peau humain, jamais vert, ni orc ni troll"


def _portrait(sujet, decor, f=False, cadre=VILLE):
	return (f"Réalise l'image du portrait illustré d'un personnage de fantasy médiévale, format paysage large 16:9, "
			f"{cadre}. {sujet} {CAD_F if f else CAD} Décor : {decor} {STYLE_PORTRAIT}")


def _lieu(scene, foule=True):
	return f"Réalise l'image {scene} {FOULE if foule else ''} {STYLE_LIEU}".replace("  ", " ")


# base de fichier : (titre, prompt) — bases = dev/gen_influence_auxerre.PORTRAITS / IMAGES_LIEUX (verrouillé par
# tests/test_influence_auxerre.py).
PORTRAITS = {
	# ── Personnalités ──
	"comte_humain_m_palais_comtal_d_auxerre01": ("Le comte d'Auxerre", _portrait(
		"Un humain d'une cinquantaine d'années, aux oreilles rondes d'humain, large d'épaules mais un peu alourdi, "
		"les cheveux châtains grisonnants coupés court, une barbe taillée, le front barré d'une ride de souci, le "
		"regard las et attentif d'un homme qui écoute un conseil le contredire. Il porte un surcot de laine rouge "
		"sombre sur une cotte de mailles fine, un manteau bordé de fourrure, une chaîne d'or sobre, et tient entre "
		"deux doigts un petit jeton de compte rouge qu'il fait tourner.",
		"une grande salle aux poutres peintes, une haute cheminée de pierre, une longue table couverte de registres "
		"et de piles de jetons de compte ; par une fenêtre à meneaux, une tour d'horloge de pierre et des toits de "
		"tuiles brunes.")),
	"echevine_naine_f_palais_comtal_d_auxerre01": ("La première échevine", _portrait(
		"Une naine d'une soixantaine d'années, à hauteur d'un enfant de dix ans, robuste, le visage rond et tanné "
		"par le soleil des vignes, des yeux vifs et rieurs, les cheveux gris tressés en couronne sous une coiffe de "
		"lin. Robe de drap vert sombre de bourgeoise aisée, un tablier de cuir noué par-dessus comme si elle "
		"sortait d'un cellier, une bourse et un trousseau de clés à la ceinture. Elle tient un gobelet d'étain où "
		"brille un vin rouge.",
		"une table d'échevins couverte de registres ouverts, d'un pichet de terre et d'échantillons de marchandises : "
		"un fagot de sarments, un rouleau de cuir tanné, une miche de pain ; derrière elle, une porte de chêne "
		"fermée.", f=True)),
	"commandeur_elfe_m_temple_portail_d_auxerre01": ("Le commandeur des Templiers de la mine", _portrait(
		"Un elfe très âgé, grand et sec, aux oreilles pointues, au visage long et immobile, aux cheveux blancs "
		"coupés droit aux épaules, au regard gris qui pèse chaque chose. Il porte le manteau blanc des Templiers "
		"sans aucun emblème sur une armure de plates ternie, une épée longue au côté, et pose une main gantée sur un "
		"grand registre relié de fer, fermé.",
		"l'intérieur d'un temple-forteresse de pierre claire : une muraille ronde qui cerne un seuil où bat une "
		"lueur pâle et jaune, des chaires de pierre qui surplombent ce seuil, des gardes en manteau blanc flous au "
		"fond.")),
	# ── Intermédiaires ──
	"chambellan_hobbit_m_palais_comtal_d_auxerre01": ("Le chambellan du comte", _portrait(
		"Un hobbit d'une quarantaine d'années, à hauteur d'un enfant de huit ans, mince, les cheveux bruns bouclés "
		"coupés court et soigneusement peignés, le nez pointu, des lunettes rondes, la bouche pincée de qui vient "
		"de trouver une erreur. Pourpoint de drap gris boutonné jusqu'au cou, une plume derrière l'oreille. Assis "
		"devant un tapis vert, il aligne des jetons de compte par piles de dix, dont quelques-uns sont rouges.",
		"une antichambre lambrissée, un banc de bois contre le mur, une porte haute et fermée derrière lui, un "
		"registre épais comme deux briques posé sur la table.")),
	"clerc_humain_m_palais_comtal_d_auxerre01": ("Le clerc des échevins", _portrait(
		"Un jeune humain d'environ vingt-cinq ans, aux oreilles rondes d'humain, maigre, les cheveux noirs en "
		"désordre, un sourire de connivence, les doigts tachés d'encre et de vin. Tunique de laine brune, une "
		"écritoire de cuir en bandoulière. Il taille une plume d'oie avec un petit couteau de vendangeur à lame "
		"recourbée.",
		"le coin d'une grande salle près d'une fenêtre ouverte sur des coteaux de vigne ; une table encombrée de "
		"registres, de rouleaux et d'un pichet de vin.")),
	"garde_magasin_ogre_m_entrepot_d_auxerre01": ("Le garde-magasin de l'entrepôt des Paladins", _portrait(
		f"Un ogre d'une quarantaine d'années, colossal, {OGRE}, le crâne rasé, une barbe courte et rousse, un visage "
		"calme et patient aux petits yeux attentifs. Il porte un tablier de cuir épais par-dessus une cotte de "
		"mailles, une ardoise couverte de traits à la ceinture. Il tient dans ses bras, avec une douceur étonnante, "
		"une petite caisse de bois scellée de cire rouge, d'où filtre une lueur jaune.",
		"le fond de la nef d'une cathédrale gothique transformée en entrepôt : des piles de caisses scellées, toutes "
		"tournées dans le même sens, des bâts de mulets, un chariot à la roue démontée ; la lumière colorée des "
		"vitraux tombe sur les caisses.")),
	"sacristine_elfe_f_saint_eusebe_d_auxerre01": ("La sacristine du temple", _portrait(
		"Une elfe d'âge mûr, mince, aux oreilles pointues, au visage fin et grave marqué de quelques rides, les "
		"cheveux gris tirés sous un voile de lin écru. Robe de laine grise simple, un tablier taché de cire. Assise "
		"sur une marche de pierre, elle gratte du pouce la cire coulée d'un chandelier de laiton et en fait tomber "
		"les copeaux dans un pot de terre.",
		"les marches d'un temple de pierre claire au clocher élancé, des chandelles allumées dans une niche, un fagot "
		"de bois déposé au pied des marches.", f=True)),
	"charbonniere_hobbit_f_bons_cousins01": ("La charbonnière des Bons Cousins", _portrait(
		"Une hobbit d'une trentaine d'années, à hauteur d'un enfant de huit ans, sèche et nerveuse, couverte de suie "
		"jusqu'aux sourcils, les cheveux roux noués sous un foulard noirci, un sourire en coin et un regard qui "
		"jauge. Chemise de toile grossière aux manches roulées, tablier de cuir brûlé, sabots. Elle s'appuie sur "
		"une pelle, une main posée à plat sur une souche.",
		"une clairière enfumée où fument des meules de bois couvertes de terre, des huttes de branches, des sacs de "
		"charbon empilés sous une bâche ; la fumée bleue monte entre les troncs.", f=True, cadre=BOIS)),
}
LIEUX = {
	"palais_comtal_d_auxerre01": ("Le palais comtal (le comte et les échevins)", _lieu(
		"de l'intérieur de la grande salle d'un palais comtal médiéval, format paysage large 16:9 : poutres peintes "
		"de motifs rouges et ocre, haute cheminée de pierre, sol de tomettes. D'un côté, une haute porte de chêne "
		"fermée, gardée par deux soldats ; de l'autre, une longue table couverte de registres, de jetons de compte "
		"et d'un pichet de vin ; entre les deux, un banc de bois où des solliciteurs attendent. Par les fenêtres à "
		"meneaux, une tour d'horloge de pierre et des toits de tuiles brunes. Lumière chaude de fin d'après-midi.")),
	"charbonniere_des_bons_cousins01": ("La charbonnière des Bons Cousins (hors les murs)", _lieu(
		"d'une clairière de charbonniers au cœur d'une forêt dense de chênes et de hêtres, format paysage large "
		"16:9 : trois meules de bois rondes couvertes de terre fument lentement, une hutte conique de branches et "
		"de mottes, des sacs de charbon empilés sous une bâche, une souche fendue devant l'entrée de la clairière. "
		"Des charbonniers et des bûcherons noircis de suie travaillent, l'un veille une meule appuyé sur une pelle. "
		"Fumée bleue entre les troncs, lumière dorée qui tombe en rayons à travers les feuillages.")),
}
TOUT = {**PORTRAITS, **LIEUX}
DOSSIER_DE = {b: (magasins.DOSSIER_TOWNS if b in LIEUX else magasins.DOSSIER_PNJ) for b in TOUT}
assert all(p.startswith("Réalise l'image") for _, p in TOUT.values())
assert all(m not in p.lower() for _, p in TOUT.values() for m in ("auxerre", "yonne", "bons cousins", "lutèc"))
assert len(TOUT) <= PLAFOND, f"{len(TOUT)} images > plafond {PLAFOND}"


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump({b: {"titre": t, "prompt": p} for b, (t, p) in TOUT.items()}, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Influence à Auxerre — {len(TOUT)} prompts (Gemini, lot)", ""]
	for b, (t, p) in TOUT.items():
		lignes += [f"**`{b}` — {t}**", "```", p, "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(TOUT)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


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
	rest = [b for b in TOUT if b not in _manifeste()["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(TOUT)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image, "
		  f"modèle {magasins.MODELE_GEMINI})")


def _recuperer(man):
	os.makedirs(ANCIENNES, exist_ok=True)
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in TOUT or cle in man["images"]:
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
		cible = os.path.join(DOSSIER_DE[cle], cle + ".webp")
		if os.path.exists(cible):  # jamais d'écrasement : l'ancienne version est gardée
			n = 1
			while os.path.exists(os.path.join(ANCIENNES, f"{cle}_v{n}.webp")):
				n += 1
			shutil.move(cible, os.path.join(ANCIENNES, f"{cle}_v{n}.webp"))
		Image.open(io.BytesIO(octets)).convert("RGB").save(cible, "WEBP", quality=85)
		man["images"][cle] = cle + ".webp"
		ecrites += 1
		print("  ✓", cle + ".webp")
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(TOUT)} au total")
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
	rest = [b for b in TOUT if b not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	soumises = len(man["echecs"]) + len(man["images"])
	if soumises + len(rest) > PLAFOND:
		raise SystemExit(f"Plafond de {PLAFOND} images atteint ({soumises} déjà payées) : demander à l'Auteur.")
	os.makedirs(DOSSIER, exist_ok=True)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for b in rest:
			f.write(json.dumps({"key": b, "request": magasins.requete_gemini(TOUT[b][1])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-influence-auxerre-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_influence_auxerre.py preparer|compter|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
