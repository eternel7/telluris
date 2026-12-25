#!/usr/bin/env python
# dev/gen_images_ressorts.py
# Portraits des ressorts émotionnels (lot accepté par l'Auteur le 25/12/2026), en LOT Gemini (CLAUDE.md règle 22) : Pasquino,
# et Églantine en TROIS lots successifs, chaque portrait joint en référence au suivant (`REFERENCES`) pour garder le même visage.
# Puis Marjolaine et Aélis au pied de l'arbre, d'après son portrait en jeu (accord du même jour). Moteur : dev/gen_images_curiosites.py.
# Enfin la cour des Moineaux (lieu, accord du même jour).
# Récit : docs/lore/personnages/20260925_creer_trois_revirements_emotionnels.md.
#
#   python dev/gen_images_ressorts.py preparer|compter|avancer   (avancer = PAYANT, accord de l'Auteur ; à rejouer jusqu'à « Terminé »)

import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_curiosites as lot  # noqa: E402

PNJ_DIR = lot.cur.PNJ_DIR
P = lot._portrait
# Traits communs aux trois portraits d'Églantine : le même visage, reconnaissable d'une image à l'autre
EGLANTINE = ("aux longues oreilles pointues, visage fin et anguleux couvert de taches de rousseur, yeux verts, cheveux roux coupés "
			 "au couteau, en mèches inégales, manteau de laine brune beaucoup trop grand aux manches roulées, une tige "
			 "d'églantier à fleur rose piquée au col")
RUELLE = "une ruelle pavée d'une ville médiévale de Bourgogne, maisons à colombages, pans de bois et toits de tuiles brunes"

lot.DOSSIER = os.path.join(lot.RACINE, "dev", "batch", "ressorts")
lot.PROMPTS = os.path.join(lot.DOSSIER, "prompts.json")
lot.PROMPTS_MD = os.path.join(lot.DOSSIER, "prompts.md")
lot.MANIFESTE = os.path.join(lot.DOSSIER, "manifeste.json")
lot.REQUETES = os.path.join(lot.DOSSIER, "requetes.jsonl")
lot.ANCIENNES = os.path.join(lot.DOSSIER, "anciennes")
lot.IMAGES = {
	"enfant_elfe_f_auxerre01.webp": ("Églantine, enfant (elfe)", PNJ_DIR, P(
		f"Une fillette elfe d'une dizaine d'années, {EGLANTINE} ; genoux écorchés, chausses rapiécées. Elle s'est arrêtée net au milieu "
		"d'un pas, la bouche entrouverte, comme devant un visage connu.",
		f"{RUELLE}, au matin ; derrière elle, deux ou trois enfants flous de Lignées différentes courent vers une place", f=True)),
	"cheffe_de_bande_elfe_f_auxerre01.webp": ("Églantine, à la tête de sa bande (elfe)", PNJ_DIR, P(
		f"Une adolescente elfe d'environ seize ans, {EGLANTINE} ; un foulard gris noué au poignet, une vieille cicatrice claire à l'avant-bras. "
		"Assise sur un tonneau, un coude sur le genou, elle sourit d'un seul côté, et sa main libre serre très fort le bord du bois.",
		f"une cour abandonnée donnant sur {RUELLE}, au crépuscule, un petit feu dans une marmite percée ; à l'arrière-plan, des enfants des rues flous, "
		"un foulard gris au poignet, et sous un porche la silhouette immobile d'un adulte en manteau sombre", f=True)),
	"cheffe_de_bande_elfe_f_auxerre_borgne01.webp": ("Églantine, un œil en moins (elfe)", PNJ_DIR, P(
		f"Une adolescente elfe d'environ seize ans, {EGLANTINE}, la fleur fanée ; un bandeau de toile grise propre couvre son œil gauche, "
		"sans blessure visible. Debout, les bras croisés, le menton haut, elle fixe sans sourire de son œil droit.",
		f"une cour abandonnée donnant sur {RUELLE}, sous une pluie fine, le feu éteint dans une marmite percée ; des enfants des rues flous se "
		"tiennent serrés derrière elle", f=True)),
	"pasquino_felin_m_rome01.webp": ("Pasquino, guide du pape (Félin)", PNJ_DIR, P(
		"Un Félin d'une cinquantaine d'années au corps et au visage humains, sans fourrure ni museau, deux oreilles de chat noires posées haut sur "
		"le crâne, une longue queue noire, des yeux dorés aux pupilles fendues ; cheveux noirs, tempes grises, fines rides de rire, courte barbe "
		"soignée. Tunique de lin crème bien coupée, manteau bordeaux, un lourd trousseau de clés à la ceinture. Il ouvre la main comme pour "
		"inviter à le suivre, avec un sourire charmant ; ses oreilles, elles, sont tournées vers l'arrière.",
		"une rue ocre d'une cité antique romaine, façades de brique, linge aux fenêtres, pins parasols, aucune maison à colombages ; tout au "
		"fond, flou, l'étage d'arcades d'un grand amphithéâtre intact")),
	"apprentie_herboriste_humaine_f_lutecia01.webp": ("Marjolaine, apprentie d'Élise (humaine)", PNJ_DIR, P(
		"Une jeune humaine de quinze ans, mince, la peau mate, les cheveux noirs en une longue tresse, un brin de marjolaine glissé derrière "
		"l'oreille. Elle porte un tablier d'herboriste de lin vert délavé, à poches et à fioles, bien trop long et trop large, replié deux fois à la "
		"taille, et serre contre elle un carnet de cuir ouvert dont la moitié des pages sont blanches, l'autre moitié couverte de simples croquis de plantes.",
		"le coin d'herboristerie d'une auberge médiévale, bottes d'herbes sèches pendues aux poutres, mortier, bocaux ; sur le comptoir, "
		"la place d'un panier absent dessinée par la poussière", f=True)),
	"architecte_Aélis_de_Montfaucon_pied_de_l_arbre01.webp": ("Aélis au pied de l'arbre (humaine)", PNJ_DIR, P(
		"L'image 1 montre cette Architecte humaine : garde exactement son visage, ses yeux, sa longue tresse brune, son manteau bleu-vert "
		"et sa sacoche de cuir à instruments. Elle est debout entre deux racines plus hautes qu'elle, une main posée à plat sur l'écorce ; de "
		"l'autre, elle tient contre elle un carnet fermé, un compas de laiton replié glissé dedans. Visage calme et grave, un demi-sourire, comme "
		"après une décision prise. Ne reprends pas la pose de l'image 1.",
		"le pied d'un arbre colossal : ses racines noueuses, hautes comme des maisons, forment une arche ouverte sur une vallée lointaine et "
		"une mer pâle ; dalles et marches de pierre moussues, fougères, lumière voilée d'un sous-bois brumeux", f=True)),
	"cour_des_moineaux_auxerre01.webp": ("La cour des Moineaux (Auxerre)", lot.cur.TOWNS,
		"Réalise l'image d'une petite cour abandonnée où vit une bande d'enfants, format paysage large 16:9, au pied d'un haut rempart de pierre blonde, "
		"dans une ville médiévale de Bourgogne. La cour n'a plus de toit : des poutres nues traversent le ciel, et des moineaux s'y sont posés en rang. À gauche, le "
		"mur noirci d'une forge voisine ; contre ses pierres tièdes, des paillasses, des couvertures dépareillées et des manteaux d'adultes servent de lits. "
		"Au centre, un brasero fait d'une marmite percée, et tout près un tonneau vide sur lequel personne n'est assis. À droite, une planche posée en travers d'un "
		"porche bas qui donne sur une ruelle pavée, maisons à colombages et toits de tuiles brunes. Une demi-douzaine d'enfants de cinq à treize ans, "
		"habillés et chaussés de vêtements rapiécés trop grands, vus de loin à l'échelle de la cour : un petit humain range des croûtons par taille sur une "
		"planche, une jeune naine sans barbe souffle sur les braises, un enfant ogre plus haut que les autres, au teint de peau humain, jamais vert, porte un seau, un "
		"hobbit et un elfe jouent aux osselets, un enfant félin aux oreilles de chat guette par-dessus la planche. Lumière dorée de fin d'après-midi, fumée "
		"fine, linge qui sèche sur une corde. " + lot.STYLE),
	"cour_des_moineaux_auxerre01_nuit01.webp": ("La cour des Moineaux, la nuit", lot.cur.TOWNS,
		"Réalise l'image de nuit de la cour montrée par l'image 1, format paysage large 16:9 : même cadrage, mêmes murs, mêmes poutres nues, même rempart, même porche, "
		"mêmes objets à la même place. Nuit claire, ciel bleu profond et étoiles entre les poutres, un croissant de lune au-dessus du rempart. La seule lumière chaude vient "
		"des braises du brasero et de la lueur rouge du mur de la forge ; la lanterne de la ruelle est éteinte. Les enfants dorment sur les paillasses contre le mur "
		"tiède, serrés sous les couvertures, tout habillés, seuls leurs cheveux dépassent ; un seul veille, assis près des braises, une couverture sur les épaules : un petit "
		"humain. Les moineaux dorment en boule sur les poutres. Plus personne debout ni attablé, le pain rangé. " + lot.STYLE),
}

ENFANT, CHEFFE, BORGNE = list(lot.IMAGES)[:3]
COUR, COUR_NUIT = list(lot.IMAGES)[-2:]
REFERENCES = {CHEFFE: [ENFANT], BORGNE: [ENFANT, CHEFFE], COUR_NUIT: [COUR]}
# Portraits déjà au dépôt joints en référence
MODELES = {"architecte_Aélis_de_Montfaucon_pied_de_l_arbre01.webp": ["architecte_Aélis_de_Montfaucon_transparent.webp"],
		   COUR: [COUR]}   # en place : la v1 (ogre gardé par l'Auteur) + le Félin de la v2, montés à la main ; v1 et v2 dans anciennes/
MEME = {
	CHEFFE: ("L'image 1 montre cette même personne six ans plus tôt, enfant. Garde exactement son visage, vieilli de six ans : mêmes "
			 "yeux, mêmes taches de rousseur, même nez, mêmes oreilles, même couleur de cheveux, même manteau, plus usé et mieux à "
			 "sa taille. Ne reprends ni sa pose, ni son décor. "),
	BORGNE: ("L'image 1 montre cette même personne enfant, l'image 2 la montre à l'âge voulu. Garde exactement le visage, les "
			 "cheveux, la carrure et la tenue de l'image 2. Ne reprends ni sa pose, ni son expression. "),
	COUR: ("L'image 1 montre déjà cette scène : reproduis-la à l'identique (cadrage, décor, lumière, objets, tous les autres enfants) et corrige seulement deux personnages. "
		   "1) À droite, l'enfant accoudé à la planche : un enfant au visage humain, à la peau humaine lisse, au nez humain, avec des cheveux bruns en bataille d'où dépassent deux "
		   "petites oreilles de chat, et une fine queue ; des mains humaines, des chausses et des souliers ; aucune fourrure, aucun museau, aucune moustache de chat. "
		   "2) Au fond, celui qui porte les seaux : un enfant ogre d'une dizaine d'années, au visage rond et enfantin, aux joues pleines, aux cheveux châtains ébouriffés, à la "
		   "peau claire et rosée, à peine plus grand et plus large que les autres enfants, dans des vêtements trop grands. "),
}


def requete(cle):
	"""Corps de la requête : les portraits de référence AVANT le texte (image 1, image 2…)."""
	req = lot.magasins.requete_gemini(lot.IMAGES[cle][2] + (" " + MEME[cle].strip() if cle in MEME else ""))
	refs = []
	for r in REFERENCES.get(cle, []) + MODELES.get(cle, []):
		with open(os.path.join(lot.IMAGES[r][1] if r in lot.IMAGES else PNJ_DIR, r), "rb") as f:
			refs.append({"inlineData": {"mimeType": "image/webp", "data": base64.b64encode(f.read()).decode()}})
	req["contents"][0]["parts"][:0] = refs
	return req


def avancer():
	"""Suit le lot en cours ; sinon soumet les images dont toutes les références sont déjà générées."""
	man = lot._manifeste()
	prets = [c for c in lot.IMAGES if c not in man["images"] and all(r in man["images"] for r in REFERENCES.get(c, []))]
	if man.get("batch") or not prets:
		return lot.avancer()
	with open(lot.REQUETES, "w", encoding="utf-8") as f:
		for c in prets:
			f.write(json.dumps({"key": c, "request": requete(c)}, ensure_ascii=False) + "\n")
	man["batch"] = lot.magasins.soumettre_lot(lot.REQUETES, man["modele"], f"images-ressorts-{len(man['lots']) + 1}")
	lot._manifeste(man)
	print("Lot soumis :", man["batch"], prets)


if __name__ == "__main__":
	if sys.argv[1:] == ["avancer"]:
		avancer()
	else:
		lot.main()
