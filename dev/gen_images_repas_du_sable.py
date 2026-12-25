#!/usr/bin/env python
# dev/gen_images_repas_du_sable.py
# Portraits des cinq PNJ du Repas du sable (dev/gen_repas_du_sable.py), en LOT Gemini (CLAUDE.md règle 22).
# Le lot, son suivi et la conversion WebP sont ceux de dev/gen_images_curiosites.py : seuls changent les
# prompts et le dossier de travail.
#
#   python dev/gen_images_repas_du_sable.py preparer|compter|avancer   (avancer = PAYANT, à rejouer)

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_curiosites as lot  # noqa: E402
import gen_repas_du_sable as repas  # noqa: E402

SABLE = ("le sable clair d'une immense arène ovale antique en parfait état, un soir de fête ; au loin, floues, de "
		 "longues tables de bois dressées sur le sable, des grilles de fer noir sous un haut mur de marbre, et plus "
		 "haut des gradins couverts d'un grand store de toile rouge")
P = lot._portrait

IMAGES = {
	repas.TULLIA: ("Marchande de jetons (hobbit)", P(
		"Une hobbit, toute petite taille d'adulte, pieds nus, la cinquantaine ronde et vive, visage imberbe, "
		"cheveux gris relevés sous un foulard rouge, robe de laine ocre ; elle tient une planche percée de petits "
		"clous où pendent des dizaines de jetons d'os ronds et lisses.",
		"une haute arcade de pierre claire d'un amphithéâtre antique en parfait état, un escalier qui monte dans "
		"l'ombre, une corde rouge tendue en travers d'un second passage, quelques visiteurs flous", f=True)),
	repas.CARPOPHORE: ("Nettoyeur de l'arène (nain)", P(
		"Un nain trapu aux épaules énormes, la quarantaine, barbe brune tressée court, crâne rasé, bras nus "
		"couverts de cicatrices de griffes, tablier de cuir épais ; une lourde chaîne de fer à gros maillons, "
		"gravée de fines rainures qui luisent d'une faible lueur bleutée, passe sur son épaule ; il tient droite "
		"une pique de bois trois fois plus haute que lui, à la pointe émoussée.", SABLE)),
	repas.ACHILLIA: ("Gladiatrice (elfe)", P(
		"Une elfe grande et musclée, aux longues oreilles pointues, d'âge mûr, peau hâlée, cheveux noirs tressés "
		"serré contre le crâne, une vieille cicatrice sur la pommette ; tunique de lin, large ceinture de cuir, "
		"une manche de protection matelassée au bras droit. Assise au bout d'une table, elle pose la main près "
		"d'une assiette pleine à laquelle elle n'a pas touché.", SABLE, f=True)),
	repas.VETTIUS: ("Parieur (humain)", P(
		"Un humain maigre d'une trentaine d'années, peau brune, courte barbe noire bien taillée, tunique verte "
		"brodée un peu usée, plusieurs bourses de tailles différentes à la ceinture ; il penche la tête et plisse "
		"un œil comme pour évaluer quelqu'un, une fiole de verre pleine de sable entre deux doigts.", SABLE)),
	repas.QUINTA: ("Enfant de la foule (hobbit)", P(
		"Une petite fille hobbit de huit ans, pieds nus dans le sable, joues rondes, cheveux châtains bouclés, "
		"gilet jaune sur une chemise trop grande ; elle tend un doigt vers un gros maillon de chaîne posé devant "
		"elle, sans le toucher, l'air très sérieux.", SABLE + ", des adultes flous à l'arrière-plan", f=True)),
}

lot.DOSSIER = os.path.join(lot.RACINE, "dev", "batch", "repas_du_sable")
lot.PROMPTS = os.path.join(lot.DOSSIER, "prompts.json")
lot.PROMPTS_MD = os.path.join(lot.DOSSIER, "prompts.md")
lot.MANIFESTE = os.path.join(lot.DOSSIER, "manifeste.json")
lot.REQUETES = os.path.join(lot.DOSSIER, "requetes.jsonl")
lot.ANCIENNES = os.path.join(lot.DOSSIER, "anciennes")
lot.IMAGES = {repas.PORTRAITS[pid]: (titre, repas.PNJ_DIR, prompt) for pid, (titre, prompt) in IMAGES.items()}

if __name__ == "__main__":
	lot.main()
