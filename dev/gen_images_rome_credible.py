#!/usr/bin/env python
# dev/gen_images_rome_credible.py
# Images de dev/gen_rome_credible.py, en LOT Gemini (CLAUDE.md règle 22) : trois archanges et leurs trois lieux au Paradis,
# deux portraits de Rome. Lot accepté par l'Auteur le 25/12/2026 (8 images),
# puis Rémiel et Carbo refaits à sa demande ; leurs premières versions attendent un PNJ : pnj/archange_a_la_lanterne01.webp,
# pnj/batelier_humain_m01.webp. Moteur : dev/gen_images_curiosites.py.
#
#   python dev/gen_images_rome_credible.py preparer|compter|avancer   (avancer = PAYANT ; à rejouer jusqu'à « Terminé »)

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_curiosites as lot  # noqa: E402

TOWNS, PNJ_DIR = lot.cur.TOWNS, lot.cur.PNJ_DIR
P = lot._portrait
CITE = "une cité de pierre claire posée au-dessus d'une mer de nuages, sous une lumière égale, sans soleil visible"
SANS = "Aucune auréole, aucune croix, aucun symbole religieux."


def _lieu(quoi, *phrases):
	return f"Réalise l'image {quoi}, format paysage large 16:9, dans {CITE}. " + " ".join(phrases) + f" Aucun personnage. {SANS} " + lot.STYLE


lot.DOSSIER = os.path.join(lot.RACINE, "dev", "batch", "rome_credible")
lot.PROMPTS = os.path.join(lot.DOSSIER, "prompts.json")
lot.PROMPTS_MD = os.path.join(lot.DOSSIER, "prompts.md")
lot.MANIFESTE = os.path.join(lot.DOSSIER, "manifeste.json")
lot.REQUETES = os.path.join(lot.DOSSIER, "requetes.jsonl")
lot.ANCIENNES = os.path.join(lot.DOSSIER, "anciennes")
lot.IMAGES = {
	"salle_de_l_attente01.webp": ("La salle de l'attente", TOWNS, _lieu("d'une longue salle d'attente céleste, vide",
		"Des rangées de bancs de pierre claire, creusés par l'usage, qui se perdent dans la brume ; au sol, des traces de pas sans nombre qui vont toutes vers une même porte étroite, fermée, au "
		"fond. Au pied de cette porte, la pierre est polie par des mains, à hauteur d'épaule. Une seule lanterne allumée, posée sur le premier banc.")),
	"cabinet_des_copies01.webp": ("Le cabinet des copies", TOWNS, _lieu("d'un petit cabinet de copiste",
		"Deux pupitres identiques face à face, sur chacun une grande feuille aux lignes de simples traits gris illisibles ; entre les deux, un cordon tendu où sèchent d'autres feuilles. Une vitre d'eau "
		"immobile dans le mur sert de fenêtre et reflète les pupitres à l'envers. Une loupe de verre est posée sur l'une des deux feuilles, à la même place qu'une petite tache d'encre sur l'autre.")),
	"chemin_de_ronde_celeste01.webp": ("Le chemin de ronde", TOWNS, _lieu("d'un chemin de ronde au sommet d'une muraille sans fin",
		"Un parapet de pierre claire qui se courbe à perte de vue au-dessus des nuages, un sillon profond usé dans les dalles par une seule marche recommencée ; les créneaux regardent vers "
		"l'intérieur, vers les toits de la cité, et non vers le vide. Une guérite étroite, une lance appuyée au mur.")),
	"remiel_paradis01.webp": ("Rémiel (archange)", PNJ_DIR, P(
		"Un archange au visage las et bienveillant, d'âge mûr, la peau brune, les cheveux noirs bouclés mêlés de gris, deux grandes ailes gris de cendre repliées bas, une longue robe de laine "
		"couleur de terre ; il tient une lanterne allumée contre lui, une oreille tournée vers la paroi du fond.",
		f"une longue salle claire aux bancs de pierre creusés ; au fond, une haute dalle étroite de pierre polie, entièrement lisse et nue, close dans son encadrement : ni poignée, ni serrure, ni anneau, ni gonds, ni ferrure, dans {CITE}. {SANS}")),
	"sariel_paradis01.webp": ("Sariel (archange)", PNJ_DIR, P(
		"Une archange d'apparence jeune et sévère, le visage fin, la peau très pâle, les cheveux blancs coupés au menton, deux ailes d'un bleu nuit mat, une robe grise de copiste aux poignets "
		"tachés d'encre ; elle tient une feuille dans chaque main et son regard va de l'une à l'autre avant de se poser sur le spectateur.",
		f"un cabinet aux deux pupitres identiques, une vitre d'eau immobile dans le mur, dans {CITE}. {SANS}", f=True)),
	"raguel_paradis01.webp": ("Raguël (archange)", PNJ_DIR, P(
		"Un archange massif au visage carré et patient, la peau hâlée par le vent, le crâne rasé, deux ailes brunes de rapace serrées dans le dos, une cuirasse de cuir usée et un manteau de veilleur ; "
		"il marche, une lance à la main, et tourne la tête sans s'arrêter.",
		f"un chemin de ronde de pierre claire au-dessus des nuages, dont les créneaux regardent vers l'intérieur, dans {CITE}. {SANS}")),
	"scribe_oni_f_saint_ange01.webp": ("Marcia, scribe de Saint-Ange (Oni)", PNJ_DIR, P(
		"Une Oni à la peau rouge brique, deux petites cornes sombres au front, carrure fine d'humaine, visage calme et attentif sans rien de démoniaque, la trentaine, cheveux noirs tressés, robe brune de "
		"scribe aux manches usées ; elle serre contre elle une pile de rouleaux de parchemin tous encore fermés d'un cordon poussiéreux, et souffle la poussière du premier.",
		"une réserve voûtée de pierre ocre dans une vieille forteresse, des casiers de bois pleins de rouleaux fermés jusqu'au plafond, une lampe à huile. " + SANS, f=True)),
	"chef_des_haleurs_humain_m_ripa01.webp": ("Carbo, chef des haleurs (humain)", PNJ_DIR, P(
		"Un humain d'une cinquantaine d'années au visage humain ordinaire, trapu, la nuque épaisse, la peau brûlée de soleil, cheveux gris ras, torse et épaule droite nus hors d'une tunique "
		"courte romaine de toile écrue ; de l'épaule à la poitrine, bien visible en pleine lumière, une large bande de peau pâle et calleuse, la trace laissée par des années de corde ; assis sur une bitte d'amarrage, un énorme cordage de halage enroulé à ses pieds, les mains au repos.",
		"un quai de brique d'une cité antique romaine au bord d'un fleuve vert, longs entrepôts de brique ocre à arcades en plein cintre et toits bas de tuiles rondes, pins parasols, aucune maison à colombages, aucun toit pointu ; des barges basses chargées de sacs, amarrées en rang, quelques haleurs flous à l'arrière-plan")),
}

if __name__ == "__main__":
	lot.main()
