#!/usr/bin/env python
# dev/gen_images_ressorts.py
# Portraits des quatre personnages des ressorts émotionnels (Auteur, 25/12/2026), en LOT Gemini (CLAUDE.md règle 22) :
# Églantine à trois âges de son histoire, Pernelle, Marjolaine, Pasquino. Moteur : dev/gen_images_curiosites.py.
# Récit : docs/lore/personnages/20260925_creer_trois_revirements_emotionnels.md.
#
#   python dev/gen_images_ressorts.py preparer|compter|avancer   (avancer = PAYANT, accord de l'Auteur ; à rejouer jusqu'à « Terminé »)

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
	"soeur_de_milo_hobbit_f_lutecia01.webp": ("Pernelle, sœur de Milo (hobbit)", PNJ_DIR, P(
		"Une hobbit de toute petite taille d'adulte, la trentaine, pieds nus, visage rond aux joues roses et au nez retroussé, boucles brunes "
		"en désordre retenues par un fichu, chemise de lin aux manches retroussées et tablier de cuisine couvert de farine. Debout au bout d'une "
		"table faite pour des gens plus grands qu'elle, elle tient une louche sans servir.",
		"une petite cuisine de faubourg médiéval aux poutres basses, une marmite sur l'âtre ; sur la table de bois, trois bols fumants, et un "
		"quatrième, vide et propre, devant un tabouret où personne n'est assis", f=True)),
	"apprentie_herboriste_humaine_f_lutecia01.webp": ("Marjolaine, apprentie d'Élise (humaine)", PNJ_DIR, P(
		"Une jeune humaine de quinze ans, mince, la peau mate, les cheveux noirs en une longue tresse, un brin de marjolaine glissé derrière "
		"l'oreille. Elle porte un tablier d'herboriste de lin vert délavé, à poches et à fioles, bien trop long et trop large, replié deux fois à la "
		"taille, et serre contre elle un carnet de cuir ouvert dont la moitié des pages sont blanches, l'autre moitié couverte de simples croquis de plantes.",
		"le coin d'herboristerie d'une auberge médiévale, bottes d'herbes sèches pendues aux poutres, mortier, bocaux ; sur le comptoir, "
		"la place d'un panier absent dessinée par la poussière", f=True)),
	"guide_felin_m_rome01.webp": ("Pasquino, guide du pape (Félin)", PNJ_DIR, P(
		"Un Félin d'une cinquantaine d'années au corps et au visage humains, sans fourrure ni museau, deux oreilles de chat noires posées haut sur "
		"le crâne, une longue queue noire, des yeux dorés aux pupilles fendues ; cheveux noirs, tempes grises, fines rides de rire, courte barbe "
		"soignée. Tunique de lin crème bien coupée, manteau bordeaux, un lourd trousseau de clés à la ceinture. Il ouvre la main comme pour "
		"inviter à le suivre, avec un sourire charmant ; ses oreilles, elles, sont tournées vers l'arrière.",
		"une rue ocre d'une cité antique romaine, façades de brique, linge aux fenêtres, pins parasols, aucune maison à colombages ; tout au "
		"fond, flou, l'étage d'arcades d'un grand amphithéâtre intact")),
}

if __name__ == "__main__":
	lot.main()
