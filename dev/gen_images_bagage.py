#!/usr/bin/env python
# dev/gen_images_bagage.py
# Images du Bagage et de l'atelier de Lu Ban (dev/gen_bagage.py, 23/12/2026) : UN lot Gemini (API batch,
# CLAUDE.md §22) — le Bagage (1:1 détouré → monsters/), deux lieux (16:9 → towns/), cinq portraits (16:9 → pnj/).
# Règles : docs/prompts_images.md.
#
#   python dev/gen_images_bagage.py preparer   → dev/batch/bagage/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_bagage.py compter    → images restantes et coût estimé (gratuit)
#   python dev/gen_images_bagage.py avancer    → soumet / suit / récupère (PAYANT : accord de l'Auteur d'abord)
#   python dev/gen_images_bagage.py refaire bagage,lu_ban → remet ces clés au prochain lot
#
# MÊME MOTEUR que dev/gen_images_hekla.py, globales redirigées vers dev/batch/bagage/.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "bagage")
_monstre, _lieu, _portrait = H._monstre, H._lieu, H._portrait
_P = "d'un personnage de fantasy médiévale, format paysage large 16:9. "
_OGRE = "la peau au teint humain hâlé (ni verte, ni grise : ce n'est ni un orc ni un troll)"

ENTREES = [
	("bagage", "monstre", "bagage", "Le Bagage", _monstre(
		"d'un grand coffre de voyage vivant, en bois de poirier brun rosé, poli, cerclé de bandes et de coins de laiton. "
		"Il est porté par des centaines de petites jambes humaines nues, courtes et serrées, sur plusieurs rangs, toutes "
		"en mouvement. Le couvercle bombé est entrouvert : une rangée de larges dents pâles comme du bois de sycomore, et, "
		"dépassant d'un coin, un linge blanc parfaitement plié. Une serrure de laiton. Aucun œil, aucun visage : on devine "
		"pourtant qu'il est de mauvaise humeur. Vu de trois quarts, en entier.")),
	("verger", "lieu", "le_verger_du_pays_de_lu", "Le verger du pays de Lu", _lieu(
		"d'un vieux verger de poiriers en Chine ancienne, en format paysage large 16:9. Des poiriers noueux en rangs un peu "
		"de travers, chargés de poires dorées, au pied d'une haute montagne de granit prise dans la brume. Le plus vieux, au "
		"premier plan, a un tronc immense et creusé. Au fond, un mur blanc coiffé de tuiles grises, percé d'une porte ronde "
		"entrouverte. Lumière douce du matin. Aucun personnage, aucune inscription.")),
	("maison", "lieu", "la_maison_des_mille_mecanismes", "La Maison des Mille Mécanismes", _lieu(
		"de l'atelier d'un maître charpentier de la Chine ancienne, en format paysage large 16:9. Une haute charpente de bois "
		"à consoles emboîtées, sans un clou. Un long établi couvert de copeaux, d'équerres et de rabots ; des murs entiers de "
		"petits tiroirs, dont certains s'ouvrent seuls ; des roues, des maquettes, des articulations de bois. Un oiseau de "
		"bois vole sous le plafond. Dans un coin, des parapluies de papier huilé ouverts, rouges et ocre. Une cloison à porte "
		"coulissante fermée. Aucun personnage, aucune inscription.")),
	("lu_ban", "portrait", "lu_ban_humain_m_pays_de_lu", "Lu Ban, dont on salue l'équerre", _portrait(
		_P + "Un homme chinois d'une soixantaine d'années, sec et droit, les cheveux gris noués en chignon, une courte barbe, "
		"des copeaux dans les plis des manches. Il pose une équerre de bois sur une planche, légèrement décalé du centre, et "
		"regarde le bois, pas le spectateur. Tenue : une robe de travail de chanvre brun, les manches relevées par un cordon. "
		"Décor : un atelier de charpente, des murs de petits tiroirs, un oiseau de bois en vol derrière lui.")),
	("dame_yun", "portrait", "dame_yun_humaine_f_pays_de_lu", "Dame Yun, qui ferme", _portrait(
		_P + "Une femme chinoise d'une cinquantaine d'années, le visage fin et amusé, les cheveux noirs striés de gris relevés "
		"par une baguette, les doigts tachés de laque rouge. Elle tient à demi ouvert un parapluie de papier huilé dont elle "
		"examine les baleines, légèrement décalée du centre, et regarde le spectateur en coin. Tenue : une veste croisée "
		"indigo et un tablier de toile. Décor : un coin d'atelier plein de parapluies ocre et rouges.")),
	("rong", "portrait", "rong_enfant_humain_m_pays_de_lu", "Rong et ses poires", _portrait(
		_P + "Un petit garçon chinois très sérieux, les cheveux noirs en deux petits chignons, assis en tailleur au pied d'un "
		"vieux poirier, légèrement décalé du centre. Sur ses genoux, un plateau de bois où sept poires sont rangées de la plus "
		"grosse à la plus petite. Il regarde le spectateur et attend. Tenue : une veste et un pantalon de chanvre vert pâle, "
		"boutonnés jusqu'au col. Décor : un verger de poiriers au matin.")),
	("odile", "portrait", "servante_humaine_f_lion_d_or_lutecia", "Odile, servante au Lion d'Or", _portrait(
		_P + "Une femme humaine d'une cinquantaine d'années, solide, les cheveux blonds cendrés sous un bonnet de lin, "
		"l'air de ne plus s'étonner de rien. Elle porte six chopes d'étain, légèrement décalée du centre, et regarde le "
		"spectateur ; à son poignet, une ancienne cicatrice en demi-cercle régulier. Tenue : une robe de laine rouille, un "
		"tablier blanc. Décor : une grande taverne médiévale parisienne, poutres sombres, chandelles, clients flous.")),
	("halvard", "portrait", "calfat_ogre_m_nidaros", "Halvard, qui salue son équerre", _portrait(
		_P + f"Un ogre d'âge mûr, massif, {_OGRE}, la barbe brune tressée, les mains fendues par le sel. Il est assis devant un "
		"bol de soupe, légèrement décalé du centre, et touche du bout du doigt une équerre de bois posée à côté du bol, avec un "
		"grand respect. Tenue : une vareuse de laine grise tachée de goudron. Décor : une taverne nordique de bois sombre, un "
		"feu, des cordages pendus.")),
]


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images du Bagage et de l'atelier de Lu Ban — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_bagage.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for genre, titre in (("monstre", "Le Bagage (1:1, fond uni → détourage)"), ("lieu", "Lieux (16:9)"), ("portrait", "Portraits (16:9)")):
		lignes += [f"## {titre}", ""]
		for cle, v in e.items():
			if v["genre"] == genre:
				lignes += [f"**`{v['base']}` — {v['titre']}** (clé `{cle}`)", "```", v["prompt"], "```", ""]
	with open(H.PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(e)} prompts → {os.path.relpath(H.PROMPTS, H.RACINE)} (+ prompts.md)")


def _garder_echec(cle, octets, ext, motif, man):
	os.makedirs(H.ECHECS, exist_ok=True)
	n = sum(1 for e in man["echecs"] if e["cle"] == cle) + 1
	nom = f"{cle}_echec{n:02d}{ext}"
	with open(os.path.join(H.ECHECS, nom), "wb") as f:
		f.write(octets)
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/bagage/echecs/{nom}", "motif": motif,
						  "lot": man["batch"]})


def rediriger():
	"""Globales du moteur de l'Hekla → ce lot (dossier, entrées, échecs)."""
	H.DOSSIER = DOSSIER
	H.PROMPTS = os.path.join(DOSSIER, "prompts.json")
	H.PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
	H.MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
	H.REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
	H.BRUTES = os.path.join(DOSSIER, "brutes")
	H.ECHECS = os.path.join(DOSSIER, "echecs")
	H.ENTREES = ENTREES
	H.REFERENCES = {}
	H._garder_echec = _garder_echec
	H.preparer = preparer


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	rediriger()
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return H.refaire([c.strip() for c in sys.argv[2].split(",") if c.strip()])
	actions = {"preparer": preparer, "compter": H.compter, "avancer": H.avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_bagage.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
