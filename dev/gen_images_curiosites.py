#!/usr/bin/env python
# dev/gen_images_curiosites.py
# Images des Curiosités des Arches étoffées (dev/gen_curiosites_des_arches.py), en LOT Gemini (CLAUDE.md
# règle 22) : la salle des Curiosités et les portraits de ses quatre PNJ. Règles : docs/prompts_images.md
# (« Réalise l'image de… », style écrit en entier, foule de Telluris telle quelle, aucun nom propre).
#
#   python dev/gen_images_curiosites.py preparer   → dev/batch/curiosites/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_curiosites.py compter    → images restantes et coût estimé
#   python dev/gen_images_curiosites.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer
#
# Sortie : templates/resources/towns/<salle>.webp et templates/resources/pnj/<portrait>.webp, aux noms que
# cite le générateur. Une ancienne version est déplacée (jamais supprimée) dans dev/batch/curiosites/anciennes/.

import base64
import io
import json
import os
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402
import gen_curiosites_des_arches as cur  # noqa: E402

RACINE = magasins.RACINE
DOSSIER = os.path.join(RACINE, "dev", "batch", "curiosites")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")

STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
		 "peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse relevée de touches de "
		 "couleurs vives, proportions crédibles ; pas une photographie. Image entièrement dépourvue d'écriture : "
		 "aucun nom, aucune lettre, aucune signature, aucun monogramme, aucun filigrane, aucune enseigne lisible, "
		 "aucune étiquette lisible.")
FOULE = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation, et parmi eux "
		 "quelques Félins aux oreilles de chat et quelques Oni cornus. En proportions égales entre les cinq "
		 "premières Lignées, chacun différent par l'âge, la carrure, les cheveux et la tenue ; les ogres ont un teint "
		 "de peau humain, jamais vert.")
SALLE_DECOR = ("une longue salle voûtée de pierre claire, au fond de l'institut des Architectes d'une grande cité "
			   "médiévale, éclairée par de hautes fenêtres et des lampes à huile posées sur chaque table")


def _portrait(sujet: str, decor: str, f: bool = False) -> str:
	cadre = ("Elle se tient légèrement décalée du centre et regarde droit vers le spectateur." if f else
			 "Il se tient légèrement décalé du centre et regarde droit vers le spectateur.")
	return (f"Réalise l'image du portrait illustré d'un personnage de fantasy médiévale, format paysage large 16:9. "
			f"{sujet} {cadre} Décor : {decor}. {STYLE}")


IMAGES = {
	cur.IMAGE_SALLE: ("Salle des Curiosités", cur.TOWNS,
		f"Réalise l'image de la salle des Curiosités, format paysage large 16:9 : {SALLE_DECOR}, le jour d'une "
		"exposition. Des tables nappées de lin en longues rangées, chacune sous sa lampe ; sur les tables, des "
		"cloches de verre qui abritent des choses étranges rapportées des donjons : une fleur noire, un cristal "
		"d'une couleur indéfinissable, une main de pierre aux doigts trop longs, un bocal où flotte une forme "
		"sombre, une corne torse longue comme un bras. Aux murs, des vitrines de bois sombre pleines d'osselets, "
		"de coquillages et de plumes rangés dans des cases. Au fond, une cage de fer vide dont la porte est tordue "
		"vers l'extérieur, entourée d'un espace vide. Au milieu de la salle, une table vide sous sa lampe. Des "
		"visiteurs se penchent sur les cloches sans y toucher, les mains dans le dos ; un enfant colle son nez "
		"au verre. " + FOULE + " " + STYLE),
	cur.PORTRAITS[cur.KIRCHER]: ("Architecte savant (elfe)", cur.PNJ_DIR, _portrait(
		"Un elfe très grand et mince, aux longues oreilles pointues, d'apparence mûre, cheveux gris argent "
		"coupés court, en robe d'Architecte brun et or aux manches tachées d'encre, une loupe de cuivre à la "
		"main ; il a l'air de parler avec enthousiasme, la main levée comme pour expliquer quelque chose.",
		SALLE_DECOR + ", des cloches de verre sur les tables derrière lui, une fleur noire sous l'une d'elles, "
		"quelques visiteurs flous à l'arrière-plan")),
	cur.PORTRAITS[cur.WORM]: ("Savant collectionneur du Nord (ogre)", cur.PNJ_DIR, _portrait(
		"Un ogre bien plus grand et massif qu'un humain, au teint de peau humain hâlé, jamais vert, d'âge mûr, "
		"barbe blonde taillée court, en manteau de laine épaisse des pays du Nord ; il tient délicatement une "
		"petite pince entre ses énormes doigts, et devant lui, sous une cloche de verre, une longue corne torse "
		"blanc ivoire.",
		SALLE_DECOR + ", un meuble à tiroirs ouvert plein de minuscules osselets rangés dans des cases, quelques "
		"visiteurs flous à l'arrière-plan")),
	cur.PORTRAITS[cur.NAUDE]: ("Archiviste (hobbit)", cur.PNJ_DIR, _portrait(
		"Un hobbit, toute petite taille d'adulte, pieds nus, fluet et d'âge moyen, cheveux bruns bouclés, "
		"lunettes rondes, en robe grise d'archiviste ; il est assis derrière une petite table couverte de "
		"registres ouverts, une plume levée au-dessus de la page, et regarde le spectateur avec une politesse "
		"attentive.",
		SALLE_DECOR + ", une balance de cuivre et des boîtes numérotées sur la table, des cloches de verre "
		"derrière lui")),
	cur.PORTRAITS[cur.BERTILLE]: ("Enfant de la foule (Félin)", cur.PNJ_DIR, _portrait(
		"Une petite fille Félin de huit ou neuf ans, aux oreilles de chat dressées sur la tête et à la queue "
		"fine, cheveux roux ébouriffés, robe simple de laine et tablier taché de cire ; elle se tient tout près "
		"d'une cloche de verre posée sur une table, sous laquelle une fleur noire se tourne vers elle.",
		SALLE_DECOR + ", des adultes flous à l'arrière-plan", f=True)),
}


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump({b: {"titre": t, "prompt": p} for b, (t, _d, p) in IMAGES.items()}, f, ensure_ascii=False,
				  indent="\t")
	lignes = [f"# Curiosités des Arches — {len(IMAGES)} prompts (Gemini, lot)", ""]
	for b, (t, _d, p) in IMAGES.items():
		lignes += [f"**`{b}` — {t}**", "```", p, "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(IMAGES)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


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
	rest = [b for b in IMAGES if b not in _manifeste()["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(IMAGES)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


def _recuperer(man):
	os.makedirs(ANCIENNES, exist_ok=True)
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in IMAGES or cle in man["images"]:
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
		cible = os.path.join(IMAGES[cle][1], cle)
		if os.path.exists(cible):  # jamais d'écrasement : l'ancienne version est gardée
			n = 1
			while os.path.exists(os.path.join(ANCIENNES, f"{cle[:-5]}_v{n}.webp")):
				n += 1
			shutil.move(cible, os.path.join(ANCIENNES, f"{cle[:-5]}_v{n}.webp"))
		Image.open(io.BytesIO(octets)).convert("RGB").save(cible, "WEBP", quality=85)
		man["images"][cle] = cle
		ecrites += 1
		print("  ✓", cle)
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(IMAGES)} au total")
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
	rest = [b for b in IMAGES if b not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	os.makedirs(DOSSIER, exist_ok=True)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for b in rest:
			f.write(json.dumps({"key": b, "request": magasins.requete_gemini(IMAGES[b][2])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-curiosites-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) < 2 or sys.argv[1] not in actions:
		sys.exit("usage : python dev/gen_images_curiosites.py preparer|compter|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main()
