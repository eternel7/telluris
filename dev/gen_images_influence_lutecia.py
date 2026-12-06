#!/usr/bin/env python
# dev/gen_images_influence_lutecia.py
# Images des interactions d'influence à Lutècia (docs/conception_interactions_influence.md § 8) : portraits des
# intermédiaires NEUFS (la Guilde et les Templiers reprennent Éléonore de Vaugirard et Florian Bouzereau, sans image)
# et images des deux lieux neufs, la Maison aux Piliers et la Cour des Miracles. Lot Gemini (batch, −50 %).
# Règles : docs/prompts_images.md (« Réalise l'image de… », style en entier, aucun nom propre dans un prompt).
#
#   python dev/gen_images_influence_lutecia.py preparer   → dev/batch/influence_lutecia/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_influence_lutecia.py compter    → images restantes et coût estimé
#   python dev/gen_images_influence_lutecia.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Sortie : templates/resources/pnj/<base>.webp (portraits) et templates/resources/towns/<base>.webp (lieux).
# Une image déjà présente n'est jamais écrasée : elle part dans dev/batch/influence_lutecia/anciennes/.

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
DOSSIER = os.path.join(RACINE, "dev", "batch", "influence_lutecia")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")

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
VILLE = "dans la capitale d'un monde médiéval fantastique, une grande cité fortifiée au bord d'un fleuve"


def _portrait(sujet, decor, f=False):
	return (f"Réalise l'image du portrait illustré d'un personnage de fantasy médiévale, format paysage large 16:9, "
			f"{VILLE}. {sujet} {CAD_F if f else CAD} Décor : {decor} {STYLE_PORTRAIT}")


def _lieu(scene):
	return f"Réalise l'image {scene} {FOULE} {STYLE_LIEU}"


# base de fichier : (titre, prompt)
PORTRAITS = {
	"clerc_hobbit_m_maison_aux_piliers01": ("Clerc de la prévôté (Maison aux Piliers)", _portrait(
		"Un hobbit fluet d'une soixantaine d'années, à hauteur d'un enfant de huit ans, le crâne dégarni bordé de "
		"cheveux blancs coupés court, des besicles de corne posées au bout du nez, l'index taché d'encre. Robe de "
		"clerc noire, propre et sans ornement, un col de lin blanc. Il serre contre lui un épais registre relié de "
		"cuir, une plume glissée dans la tranche ; son regard pèse le visiteur.",
		"une salle d'attente voûtée, portée par des piliers de pierre trapus ; des bancs de chêne usés où patientent "
		"des solliciteurs flous à l'arrière-plan, un haut pupitre, des coffres à registres cerclés de fer, une "
		"fenêtre à meneaux sur une place pavée baignée de soleil.")),
	"facteur_ogre_f_hanse_de_l_eau01": ("Facteur de la Hanse de l'eau (Maison de négoce de la Grève)", _portrait(
		"Une ogresse massive d'une cinquantaine d'années, au teint de peau humain, buriné et hâlé, jamais vert, avec "
		"de petits crocs pointant de la lèvre inférieure ; cheveux châtains grisonnants nattés serré sous un "
		"chaperon de drap. Robe de drap bleu sombre de belle facture, manches serrées, une petite broche d'argent "
		"en forme de nef à l'épaule, une bourse de cuir et un trousseau de clés à la ceinture. Elle tient une "
		"taille de bois entaillée, le compte d'une cargaison.",
		"un comptoir de négoce au bord du fleuve : ballots de toile, tonneaux marqués à la craie de simples traits, "
		"sacs de grain, une balance à fléau ; par la porte grande ouverte, des bateaux plats amarrés à une grève de "
		"sable et des débardeurs flous.", f=True)),
	"chancelier_nain_m_montmartre01": ("Chancelier du commandeur des Paladins (Montmartre)", _portrait(
		"Un nain trapu d'une soixantaine d'années, la barbe grise tressée en deux nattes serrées par des anneaux de "
		"fer, le visage tanné par les routes, une vieille cicatrice sur le nez. Paladin en tunique ivoire sur une "
		"cotte de mailles, un sceau de bronze pendu à une chaînette. Il tient une carte de routes roulée, le doigt "
		"posé sur le cordon, sans l'ouvrir.",
		"une salle de chapitre claire au sommet d'une butte : une grande table couverte de cartes de routes et de "
		"relais, des jetons de bois, un râtelier de lances, de hautes fenêtres ouvertes sur un ciel immense où "
		"tourne au loin un oiseau de proie ; sur le rempart, visible par la fenêtre, une baliste pointée vers le "
		"ciel.")),
	"greffier_elfe_m_cour_des_arches01": ("Greffier de la Cour des Arches (Architectes)", _portrait(
		"Un elfe élancé à l'âge indéfinissable, aux longs cheveux noirs noués sur la nuque, aux pommettes hautes, "
		"le regard las et attentif. Robe d'atelier gris ardoise tachée d'encre et de poussière de pierre, des "
		"manchettes de cuir. Il tient un compas de bronze ouvert et un rouleau de plans de voûtes à moitié déroulé.",
		"une galerie à arcades de pierre blonde : plans de voûtes et d'arcs épinglés aux piliers, maquettes de bois "
		"d'arches et de nervures sur une table, gabarits de taille pendus au mur, une lumière dorée tombant des "
		"arcades sur une cour intérieure.")),
	"archisuppot_humain_m_cour_des_miracles01": ("Archisuppôt de la Cour des Miracles", _portrait(
		"Un humain maigre d'une quarantaine d'années, aux oreilles rondes d'humain, ni pointues ni effilées, aux joues creuses et au sourire où manquent deux dents, des "
		"yeux vifs qui ne sourient pas. Ancienne robe d'écolier élimée et rapiécée de pièces de couleurs, un bonnet "
		"de laine. Il défait d'une main, sans hâte, un bandage taché qui ne cachait aucune plaie ; une béquille, "
		"dont il n'a pas besoin, est posée contre le tonneau où il est assis.",
		"une cour boueuse enclavée entre des masures de bois de travers, au crépuscule ; un feu de planches, du linge "
		"qui sèche sur une corde, des silhouettes floues de mendiants qui se redressent et rangent leurs béquilles. "
		"Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation, en proportions "
		"égales ; les ogres ont un teint de peau humain, jamais vert.")),
}
LIEUX = {
	"maison_aux_piliers_lutecia01": ("Maison aux Piliers (place de Grève)", _lieu(
		"de la façade d'un hôtel de ville médiéval, format paysage large 16:9, sur une grande place pavée qui descend "
		"en pente douce jusqu'à une grève de sable au bord d'un fleuve. Une haute maison de pierre de trois étages, "
		"au toit d'ardoise à pignon, repose sur une galerie couverte de gros piliers trapus où s'abritent des "
		"marchands et des clercs ; des fenêtres à meneaux, une porte cloutée sous la galerie, des bannières unies "
		"sans emblème. Au bord du fleuve, des bateaux plats déchargent des tonneaux et des ballots ; au loin, les "
		"tours d'une grande cathédrale de pierre. Lumière de fin de matinée.")),
	"cour_des_miracles_lutecia01": ("Cour des Miracles (le jour)", _lieu(
		"d'une cour des gueux, format paysage large 16:9, dans un quartier pauvre d'une grande cité médiévale : une "
		"place de terre battue et de boue, enclavée entre des masures de bois et de torchis penchées les unes sur "
		"les autres, qu'on atteint par une ruelle étroite et tortueuse en pente. Mendiants aux bandages crasseux, "
		"faux aveugles au bâton, estropiés sur des béquilles, enfants pieds nus, une vieille qui file sur un seuil, "
		"un chaudron sur un feu. Linge pendu entre les étages, auvents de toile rapiécée, flaques. Lumière grise "
		"de midi, sous un ciel couvert.")),
	"cour_des_miracles_lutecia02": ("Cour des Miracles (le soir, les « miracles »)", _lieu(
		"d'une cour des gueux à la tombée de la nuit, format paysage large 16:9, dans un quartier pauvre d'une grande cité médiévale, enclavée entre des masures de "
		"bois et de torchis penchées les unes sur les autres. De grands feux de planches éclairent la boue : les "
		"aveugles du jour ont ôté leur bandeau et comptent leurs pièces, les estropiés se lèvent et jettent leurs "
		"béquilles en tas, on défait de faux bandages, on rit, on boit au tonneau, un joueur de vielle se tient "
		"sur une charrette. Lumière orangée des feux, ombres longues, fumée.")),
}
TOUT = {**PORTRAITS, **LIEUX}
DOSSIER_DE = {b: (magasins.DOSSIER_TOWNS if b in LIEUX else magasins.DOSSIER_PNJ) for b in TOUT}
assert all(p.startswith("Réalise l'image") for _, p in TOUT.values())


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump({b: {"titre": t, "prompt": p} for b, (t, p) in TOUT.items()}, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Influence à Lutècia — {len(TOUT)} prompts (Gemini, lot)", ""]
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
	os.makedirs(DOSSIER, exist_ok=True)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for b in rest:
			f.write(json.dumps({"key": b, "request": magasins.requete_gemini(TOUT[b][1])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-influence-lutecia-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_influence_lutecia.py preparer|compter|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
