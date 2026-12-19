#!/usr/bin/env python
# dev/gen_images_provisoires.py
# Images PROVISOIRES de docs/roadmap.md § 10, en LOT Gemini (batch, -50 %). Règles : docs/prompts_images.md.
#   - Combat devant la porte scellée (Mu) : la carte emprunte encore `antre_d_echidna.webp`
#     (`IMAGE_COMBAT_PORTE` de dev/gen_quetes_de_mu.py) → battle_maps/devant_la_porte_scellee01.webp.
#   - Sanctuaire-portail de Nidaros : portail générique `portail_de_temple_europe02.png`
#     (`IMG[NIDAROS]` de dev/gen_quetes_de_l_hekla.py) → towns/sanctuaire_portail_de_nidaros01.webp.
# Hors lot : le puits de Chartres (image propre, seule la GRILLE est provisoire) ; les types de propriété
# (images `chambre.jpg`…`domaine.jpg` + 30 régionales, plus d'emprunt d'auberge ni de chemin).
#
#   python dev/gen_images_provisoires.py preparer   → dev/batch/provisoires/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_provisoires.py compter    → images restantes et coût estimé
#   python dev/gen_images_provisoires.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_provisoires.py refaire porte_scellee  → remet ces clés au prochain lot (l'ancien fichier reste)
#   python dev/gen_images_provisoires.py appliquer  → jsons/images_provisoires_a_importer.json (lieux relus du dump)
#
# État : dev/batch/provisoires/manifeste.json. Jamais d'écrasement (nom libre suivant), image enregistrée
# en WebP (qualité 85, comme dev/gen_images_mu.py ; jpg d'origine des deux premières convertis le 16/12). Images branchées dans leur générateur (16/12) : `IMAGE_COMBAT_PORTE` + `grille_porte`
# (gen_quetes_de_mu), `IMG[NIDAROS]` (gen_quetes_de_l_hekla) ; `appliquer` vérifie l'accord manifeste ↔ générateur.
# La Hallgrímskirkja n'en a pas besoin : `portail_hallgrimskirkja01/02.webp` en base depuis le 11/12.
# Lot 2 (16/12, demandé par l'Auteur) : le Lendit (plaine, deux étals et leurs deux marchands), le comptoir du Caravansérail des Seuils
# (Petra), huit Templiers d'Orléans et de Petra. `CIBLES_IMPORT` : champs posés à l'import.

import base64
import copy
import io
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
DOSSIER = os.path.join(RACINE, "dev", "batch", "provisoires")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ECHECS = os.path.join(DOSSIER, "echecs")
RES = os.path.join(RACINE, "templates", "resources")
CIBLES = {"battlemap": os.path.join(RES, "battle_maps"), "lieu": os.path.join(RES, "towns")}

# ── Blocs communs (docs/prompts_images.md § 0.1, 0.5 quater), écrits EN ENTIER ──
STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
		 "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
		 "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
		 "aucun filigrane.")
BATTLEMAP = "La vue est aérienne. C'est une battlemap."


def _carte(sujet):
	"""Même cadrage que les cartes de l'Hekla (dev/gen_images_hekla._carte) : plan vertical lisible pour la grille."""
	return (f"Réalise l'image {sujet} Vue strictement verticale, prise de dessus comme un plan de table de jeu : "
			f"aucun horizon, aucun ciel, aucune paroi du fond vue en perspective ; tout le cadre est occupé par le sol "
			f"de la scène. Sol lisible, murs et obstacles nettement marqués, zones infranchissables bien distinctes du "
			f"sol praticable, sans personnage ni créature. {STYLE} {BATTLEMAP}")


# (clé, genre, base du fichier, titre, prompt)
ENTREES = [
	# Salle de combat de `donjon:devant_la_porte_scellee` (2 Naga + 1 murène géante, grade 4-5) : la chambre du
	# sceau de Mu tenue pendant que les Architectes gardent le passage de Cerbère. Même scène que le prompt du
	# lieu (docs/archives/lore/cites/20261126_prompts_quetes_de_mu.md, `chambre_du_sceau01`), vue de dessus.
	# Grille visée : 30 × 17 cases comme les autres cartes de Mu — sol de dalles (1), canaux peu profonds (5),
	# bassin profond et socle de la porte (0).
	("porte_scellee", "battlemap", "devant_la_porte_scellee", "Combat devant la porte scellée (Mu)", _carte(
		"d'une immense chambre souterraine sous une cité engloutie, où l'on se bat devant une porte colossale scellée, "
		"en format paysage large 16:9. Tout le long du bord supérieur de la carte, vu de dessus, le seuil massif "
		"d'une porte de pierre colossale, fermée, barrée d'un grand dispositif de pierre et de métal verdi où "
		"plusieurs logements ronds sont vides, comme si l'on en avait retiré des pièces avec soin. Le reste de la "
		"carte est un vaste sol de grandes dalles de pierre veinée d'or, fissurées, couvertes par endroits d'une "
		"vase séchée où s'impriment des empreintes géantes. Deux canaux d'eau peu profonde, larges et clairs, "
		"traversent la salle de part en part en serpentant, enjambés par des dalles plus hautes ; à gauche, ils se "
		"jettent dans un bassin d'eau noire et profonde aux bords nets, d'où quelque chose peut surgir. Quelques "
		"piliers carrés épais et des blocs de pierre effondrés font obstacle ; au milieu du bord inférieur, un "
		"passage dallé d'entrée. Des lanternes posées sur la pierre le long des murs, des reflets d'eau tremblants. "
		"Des symboles gravés seulement, aucune lettre.")),
	# `lieu:sanctuaire_portail_de_nidaros` (categorie portail) : relu sur sa description en base — nef de pierre
	# grise au bord d'un fjord, deux arches de lumière face à face (vapeur et soufre / hareng et cire), aucune
	# porte de bois. Aucun nom propre dans le prompt (§ 1 bis : texte peint), aucune croix (ordres sans foi).
	("nidaros", "lieu", "sanctuaire_portail_de_nidaros", "Le sanctuaire-portail de Nidaros", (
		"Réalise l'image de l'intérieur d'un sanctuaire de pierre grise au bord d'un fjord du Nord, en format "
		"paysage large 16:9. Une haute nef sobre de pierre gris-vert aux voûtes en arc brisé, aux piliers massifs, "
		"aux dalles usées et luisantes d'humidité ; de hautes fenêtres étroites aux petits carreaux sertis de plomb, "
		"ruisselantes de pluie, laissent deviner un fjord gris, des montagnes sombres couvertes de sapins et un ciel "
		"bas. Au milieu de la nef, deux grandes arches de pierre isolées se font face, chacune emplie d'un voile de "
		"lumière mouvante, comme une eau lumineuse dressée debout : dans l'arche de gauche, la lumière est blanche "
		"et tremblante, et une vapeur jaunâtre de soufre s'en échappe au ras des dalles ; dans l'arche de droite, la "
		"lumière est dorée et chaude comme celle de la cire, et à son pied attendent quelques tonneaux de harengs "
		"cerclés de fer et des caisses de marchand. Aucune porte de bois dans la nef : on n'en sort que par les "
		"arches. Lampes à huile sur des consoles de pierre, lumière grise de la pluie mêlée à l'éclat des arches. "
		"Aucun autel, aucune croix ni aucun symbole religieux. Aucun personnage. " + STYLE)),
]

# ── Lot 2 (16/12) : images génériques ou empruntées relevées au § 10 de la roadmap, portes de rempart exceptées ──
STYLE_PORTRAIT = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
				  "peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse relevée de touches "
				  "de couleurs vives, proportions crédibles ; pas une photographie. Image entièrement dépourvue "
				  "d'écriture : aucun nom, aucune lettre, aucune signature, aucun monogramme, aucun filigrane, aucune "
				  "enseigne lisible.")
# § 0.2, phrase de l'Auteur telle quelle, puis l'égalité des Lignées et le teint des ogres (§ 1 bis, § 7).
FOULE = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation, et parmi eux quelques "
		 "Félins aux oreilles de chat et quelques Oni cornus. Ils sont en proportions égales : aucune Lignée n'est plus "
		 "nombreuse que les autres ; les ogres ont des teints humains, jamais verts ni gris. Aucun élément moderne : "
		 "chacun porte une tenue médiévale fantastique.")
CAD = "Il se tient légèrement décalé du centre et regarde droit vers le spectateur."
# Templiers de Telluris : ordre sans foi (aucune croix) — surcot blanc sans emblème, comme les commandeurs
# d'Auxerre et de Reykjavik (dev/gen_images_influence_*.py).
TEMPLIER = "Il porte le surcot blanc des Templiers, sans aucun emblème ni croix, sur une cotte de mailles"
OGRE = ("bien plus grand et massif qu'un humain, à la peau épaisse d'un teint humain, jamais verte ni grise, de petits "
		"crocs pointant de la lèvre inférieure ; ni orc ni troll")
NAIN = "nettement plus petit qu'un humain, aux proportions de nain, tête et mains grandes pour sa taille"
ORLEANS = "dans une cité-État de pierre claire au bord d'un large fleuve, aux quais et aux levées de terre"
PETRA = ("dans une cité taillée dans le grès rose d'une gorge du désert, aux façades sculptées à même la falaise, "
		 "aux citernes et aux canaux d'eau")
LEVANT = "aux traits du Levant, la peau hâlée"
# Félins et Oni : rares, au moins un de chaque dans le lot (Auteur, 16/12) — Ptolémée l'épicier (Félin) et le
# Templier Abd-Obodas (Oni, fiche `race` changée à l'import). Anatomie arbitrée le 11/12 (gen_images_lignees_archipel._sujet).
def _felin(qui, pelage, animal):
	return (f"{qui}, d'une Lignée d'anthropes au corps entièrement humain — visage, mains, silhouette — à trois détails "
			f"près : des oreilles de chat posées haut sur le crâne, couvertes d'un léger duvet {pelage} ; des yeux de chat "
			f"aux pupilles fendues ; une longue queue de chat. Le VISAGE est entièrement HUMAIN : nez humain (pas de truffe, "
			f"pas de nez de chat rose ou triangulaire), bouche et lèvres humaines, aucune moustache de chat, peau du visage "
			f"humaine et nue, SANS pelage, rayures, taches ni marques de fourrure sur les joues, le front ou le nez. Ce n'est "
			f"pas {animal} ni un animal, c'est une personne")


FELIN = _felin("un Félin", "noir", "un homme-chat")
ONI = ("un Oni, au corps entièrement humain et de carrure ordinaire, qui porte deux cornes naturelles couleur os "
	   "au-dessus du front et dont la peau mate est relevée d'une nette nuance rougeâtre ; ni démon ni ogre géant, un "
	   "visage humain sans expression menaçante")


def _portrait(sujet, decor, ville):
	return (f"Réalise l'image du portrait illustré d'un personnage de fantasy médiévale, format paysage large 16:9, "
			f"{ville}. {sujet} {CAD} Décor : {decor} {STYLE_PORTRAIT}")


def _lieu(sujet, peuple=True):
	return f"Réalise l'image {sujet} {FOULE + ' ' if peuple else ''}Aucun portail magique. {STYLE}"


ZAYDU_PORTRAIT = "pnj/guilde_hobbit_m_petra01.webp"

# (clé, genre, base du fichier, titre, prompt) — même forme que le lot 1.
ENTREES += [
	# ── Lutècia : la foire du Lendit (docs/lore/monde/20261215_calendrier_des_fetes.md) ──
	("lendit_plaine", "lieu", "lendit_plaine", "La plaine du Lendit", _lieu(
		"de la grande foire d'une plaine aux portes d'une cité-État médiévale, en format paysage large 16:9, en vue "
		"d'ensemble légèrement plongeante. La plaine se couvre de longues rangées de loges de planches et de toiles "
		"tendues : des drapiers déroulent des pièces de laine écarlate, bleue et verte, des cristalliers exposent des "
		"cristaux bleus sur des draps noirs, des épiciers ouvrent des sacs d'épices colorées, des maquignons font "
		"trotter des chevaux, des bateleurs jonglent et font des tours au milieu d'un cercle de badauds. Un cortège de "
		"maîtres d'école en longues robes sombres traverse la foire vers des étals où s'empilent des peaux de "
		"parchemin blanc. Une route large, bordée de chariots bâchés à la file, mène à la foire, gardée par des "
		"chevaliers en armure sur leurs montures. À l'horizon, les remparts et les toits d'une grande cité. Bannières "
		"et toiles unies ou rayées, sans motif ni écriture. Aucune croix ni aucun symbole religieux.")),
	("lendit_drapier", "lieu", "lendit_etal_drapier_de_bruges", "L'étal du drapier de Bruges (Lendit)", _lieu(
		"de la loge d'un riche drapier venu d'une cité marchande des Flandres, dressée pour une grande foire de plaine, "
		"en format paysage large 16:9, vue de face depuis l'allée. Une loge de planches couverte d'une toile bleue et "
		"blanche rayée, au comptoir de bois : des pièces de drap de laine fine, écarlate, bleu de guède, vert et brun, "
		"pliées en piles et déroulées sur le comptoir, une aune de bois pour mesurer, de grands ciseaux, une balance, "
		"un coffre ferré ouvert sur des rouleaux de soie. Derrière la loge, d'autres loges de la foire et la foule de "
		"l'allée. Le marchand n'est pas au premier plan : deux clientes palpent une étoffe.")),
	("lendit_epicier", "lieu", "lendit_etal_epicier_d_alexandrie", "L'étal de l'épicier d'Alexandrie (Lendit)", _lieu(
		"de la loge d'un épicier venu d'un grand port d'Égypte, dressée pour une grande foire de plaine d'Europe, en "
		"format paysage large 16:9, vue de face depuis l'allée. Une loge de planches sous un auvent de toile ocre et "
		"blanche : des jarres de terre scellées, des sacs ouverts de poivre noir, de cannelle, de safran et de cumin "
		"aux couleurs vives, des pains de sucre, des grappes de dattes, des boîtes de bois d'encens, une balance de "
		"cuivre aux plateaux brillants, des tapis du Levant jetés sur le comptoir. Derrière la loge, d'autres loges de "
		"planches de la foire et la foule de l'allée. Le marchand n'est pas au premier plan : un client hume une "
		"poignée d'épices.")),
	# Leurs marchands (entrée `pnj` de l'étal) : portraits d'une naine et d'une elfe pour deux hommes ; Ptolémée devient
	# Félin (Auteur, 16/12) — l'entrée d'étal ne porte pas de Lignée, la fiche générique `marchand_apothicairerie` reste.
	("lendit_drapier_portrait", "portrait", "marchand_nain_m_lendit_drapier", "Maître Wouter van den Berghe (drapier)",
	 _portrait(f"Un nain, {NAIN}, d'une cinquantaine d'années, à la barbe blonde taillée court en marchand cossu, aux "
			   "joues rouges, au chaperon de laine bleue, à la houppelande de drap fin doublée de fourrure. Il présente au "
			   "spectateur une pièce de drap écarlate dépliée sur son avant-bras.",
			   "sa loge de planches à la foire, des piles de draps colorés derrière lui, une toile rayée bleue et blanche "
			   "au-dessus, la foule floue de l'allée.", "dans la grande foire d'une plaine aux portes d'une cité-État")),
	("lendit_epicier_portrait", "portrait", "marchand_felin_m_lendit_epicier", "Ptolémée l'épicier",
	 _portrait(f"{FELIN[0].upper() + FELIN[1:]}. D'apparence mûre, au teint hâlé et aux cheveux noirs bouclés "
			   "retenus par un bandeau de lin, il porte une tunique de lin blanc et un manteau de soie safran, des bagues de "
			   "cuivre aux doigts. Il présente au spectateur une petite coupe de cuivre pleine de safran.",
			   "sa loge de planches à la foire, des sacs d'épices ouverts et des jarres derrière lui, un auvent de toile "
			   "ocre, la foule floue de l'allée.", "dans la grande foire d'une plaine aux portes d'une cité-État")),
	# ── Petra : le comptoir de la Guilde (Zaydu, portrait joint en image 1), sur l'image des coursives ──
	("caravanserail_comptoir", "facade", "guilde_petra_comptoir", "Le Caravansérail des Seuils — comptoir (Petra)", (
		"Réalise l'image du comptoir de la maison de la Guilde des Aventuriers d'une cité taillée dans le grès rose d'une "
		"gorge du désert, en format paysage large 16:9. La personne de l'image 1 est le réceptionniste : garde "
		"exactement son visage, ses cheveux, son corps, sa peau et ses vêtements, mais pas sa pose ; ne reprends pas "
		"le décor de l'image 1. C'est un hobbit, une toute petite taille d'adulte aux pieds nus, à hauteur d'un enfant "
		"de huit ans à côté des autres. Il se tient derrière un long comptoir de pierre rose, debout sur une marche "
		"pour atteindre le plateau, et verse de l'eau d'une cruche de terre dans un gobelet pour un voyageur poussiéreux "
		"qui vient d'arriver ; à sa ceinture pend une seule clé de bronze. La salle est l'ancienne salle d'accueil d'un "
		"caravansérail à cour intérieure : arcades de grès, jarres d'eau fraîche alignées contre le mur, un grand panneau "
		"de bois couvert de feuillets épinglés sans écriture lisible, des selles et des bâts de chameau posés au sol ; "
		"par les arcades, la cour baignée de soleil, un puits au milieu, des coursives à l'étage. Quelques aventuriers "
		"attendent ou discutent. " + FOULE + " Aucun portail magique. " + STYLE)),
	# ── Templiers des temples-portails : huit gardes sur quatre portraits partagés (Orléans, Petra, Notre-Dame).
	# Notre-Dame garde le sien ; chaque garde d'Orléans et de Petra reçoit le sien, d'après sa fiche `pnj:*`.
	("templier_archambaud", "portrait", "templier_ogre_m_orleans_saint_jean_le_blanc", "Archambaud de Villars",
	 _portrait(f"Un ogre, {OGRE}, d'une cinquantaine d'années, au crâne rasé et à la mâchoire carrée, l'air patient. "
			   f"{TEMPLIER}, une lourde hache d'armes appuyée au sol.",
			   "l'intérieur d'un temple de pierre claire : derrière lui, une grande arche de pierre où bat une lumière "
			   "pâle ; plus haut, une galerie ouverte sur le ciel où des guetteurs en manteau bleu, flous, scrutent les "
			   "nuages.", ORLEANS)),
	("templier_florent", "portrait", "templier_nain_m_orleans_saint_loup", "Florent d'Illiers",
	 _portrait(f"Un nain, {NAIN}, d'une quarantaine d'années, à la barbe rousse tressée, au visage tanné de forestier, "
			   f"à l'œil vif et méfiant. {TEMPLIER}, un cor de chasse en bandoulière et une courte lance à la main.",
			   "le porche d'un temple de pierre au bord d'un fleuve, à la lisière d'une forêt ; derrière lui, une arche "
			   "de pierre où bat une lumière pâle.", ORLEANS)),
	("templier_jamet", "portrait", "templier_ogre_m_orleans_sainte_croix", "Jamet du Tillay",
	 _portrait(f"Un ogre, {OGRE}, d'une trentaine d'années, aux cheveux noirs noués en queue, au regard fixe et "
			   f"soucieux. {TEMPLIER}, une épée à deux mains posée pointe en bas devant lui.",
			   "le parvis dallé d'une grande cathédrale gothique de pierre claire aux portails sculptés, sans croix ni "
			   "symbole religieux ; près de lui, une borne de pierre ronde et usée au milieu du parvis.", ORLEANS)),
	("templier_raoul", "portrait", "templier_humain_m_orleans_tourelles", "Raoul de Gaucourt",
	 _portrait(f"Un humain d'une soixantaine d'années, maigre et droit, aux cheveux gris coupés court et à la barbe "
			   f"grise soignée, au regard posé. {TEMPLIER}, une hallebarde à la main.",
			   "la tête d'un long pont de pierre sur un large fleuve, gardée par un châtelet à deux tours rondes ; "
			   "derrière lui, sous les voûtes du châtelet, une grande arche de pierre murée de blocs neufs.", ORLEANS)),
	("templier_wailu", "portrait", "templier_ogre_m_petra_corinthien", "Wa'ilu",
	 _portrait(f"Un ogre, {OGRE}, {LEVANT}, d'une cinquantaine d'années, à la barbe noire grisonnante, l'air las et "
			   f"tranquille. {TEMPLIER}, un keffieh de toile claire sur les épaules, une longue lance à la main.",
			   "la base d'une façade de tombeau royal taillée dans la falaise de grès rose, à colonnes corinthiennes "
			   "sculptées, sous un soleil dur ; à côté de lui, une haute porte sombre taillée dans la roche.", PETRA)),
	("templier_aslah", "portrait", "templier_ogre_m_petra_palais", "Aslah",
	 _portrait(f"Un ogre, {OGRE}, {LEVANT}, d'une quarantaine d'années, imposant, au visage fermé et silencieux, une "
			   f"cicatrice pâle sur la joue. {TEMPLIER}, un cimeterre au côté.",
			   "le pied d'une immense façade de tombeau royal à plusieurs étages de colonnes taillée dans la falaise de "
			   "grès rose, la plus haute de la gorge ; derrière lui, une porte sombre taillée dans la roche.", PETRA)),
	("templier_abd_obodas", "portrait", "templier_oni_m_petra_soie", "Abd-Obodas",
	 _portrait(f"{ONI[0].upper() + ONI[1:]}. Aux traits du Levant, d'une trentaine d'années, élégant, à la barbe noire taillée, aux yeux sombres "
			   f"attentifs, fils d'une vieille famille. {TEMPLIER}, une épée droite au côté.",
			   "la façade d'un tombeau taillé dans une roche veinée de bandes rouges, ocre, blanches et violettes comme "
			   "une soie moirée ; derrière lui, une porte sombre et un sol de dalles inégales.", PETRA)),
	("templier_natiru", "portrait", "templier_nain_m_petra_urne", "Natiru",
	 _portrait(f"Un nain, {NAIN}, {LEVANT}, d'une soixantaine d'années, à la barbe blanche tressée, aux mains noueuses "
			   f"croisées sur le manche d'une masse. {TEMPLIER}, une tablette de cire pendue à la ceinture.",
			   "une terrasse sur arches devant la façade d'un tombeau royal couronné d'une urne de pierre, taillé dans "
			   "la falaise de grès rose ; en contrebas, une gorge étroite où court un filet d'eau.", PETRA)),
]
# Image jointe en « image 1 » (§ 0.5) : le portrait existant du tenancier / réceptionniste.
REFERENCES = {"caravanserail_comptoir": ZAYDU_PORTRAIT}
# Où va l'image à l'import (`appliquer`) : ("image", lieu) · ("pnj_lieu", lieu, character) · ("portrait", pnj).
_TEMPLIERS = {"templier_archambaud": ("orleans_temple_saint_jean_le_blanc", "archambaud_de_villars_orleans"),
			  "templier_florent": ("orleans_temple_saint_loup", "florent_d_illiers_orleans"),
			  "templier_jamet": ("orleans_temple_sainte_croix", "jamet_du_tillay_orleans"),
			  "templier_raoul": ("orleans_temple_tourelles", "raoul_de_gaucourt_orleans"),
			  "templier_wailu": ("petra_temple_corinthien", "wailu_petra"),
			  "templier_aslah": ("petra_temple_palais", "aslah_petra"),
			  "templier_abd_obodas": ("petra_temple_soie", "abd_obodas_petra"),
			  "templier_natiru": ("petra_temple_urne", "natiru_petra")}
CIBLES_IMPORT = {
	"lendit_plaine": [("image", "lieu:lendit_plaine")],
	"lendit_drapier": [("image", "lieu:lendit_etal_drapier_de_bruges")],
	"lendit_epicier": [("image", "lieu:lendit_etal_epicier_d_alexandrie")],
	"lendit_drapier_portrait": [("pnj_lieu", "lieu:lendit_etal_drapier_de_bruges", "pnj:marchand_tissage")],
	"lendit_epicier_portrait": [("pnj_lieu", "lieu:lendit_etal_epicier_d_alexandrie", "pnj:marchand_apothicairerie")],
	"caravanserail_comptoir": [("image", "lieu:le_caravanserail_des_seuils_comptoir")],
	**{c: [("pnj_lieu", f"lieu:{lieu}", f"pnj:templier_{p}"), ("portrait", f"pnj:templier_{p}")]
	   for c, (lieu, p) in _TEMPLIERS.items()},
}
# Lignée changée avec le portrait (Auteur, 16/12) : champ `race` de la fiche.
RACES = {"templier_abd_obodas": ("pnj:templier_abd_obodas_petra", "oni")}
CIBLES["portrait"] = os.path.join(RES, "pnj")
CIBLES["facade"] = CIBLES["lieu"]


def entrees():
	return {cle: {"genre": g, "base": b, "titre": t, "prompt": p,
				  **({"reference": REFERENCES[cle]} if cle in REFERENCES else {})}
			for cle, g, b, t, p in ENTREES}


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images provisoires de la roadmap (§ 10) — {len(e)} prompts (Gemini, lot)", "",
			  "Généré par `dev/gen_images_provisoires.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for cle, v in e.items():
		lignes += [f"**`{v['base']}` — {v['titre']}** ({v['genre']}, clé `{cle}`)", "```", v["prompt"], "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(e)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


def _prompts():
	if not os.path.exists(PROMPTS):
		raise SystemExit("ERREUR : lancer d'abord `preparer`.")
	with open(PROMPTS, encoding="utf-8") as f:
		return json.load(f)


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


def _restantes(man, prompts):
	return {c: v for c, v in prompts.items() if c not in man["images"]}


def compter():
	rest = _restantes(_manifeste(), _prompts())
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(ENTREES)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


def _garder_echec(cle, octets, ext, motif, man):
	os.makedirs(ECHECS, exist_ok=True)
	n = sum(1 for e in man["echecs"] if e["cle"] == cle) + 1
	nom = f"{cle}_echec{n:02d}{ext}"
	with open(os.path.join(ECHECS, nom), "wb") as f:
		f.write(octets)
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/provisoires/echecs/{nom}", "motif": motif,
						  "lot": man["batch"]})


def _recuperer(man):
	prompts = _prompts()
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in prompts or cle in man["images"]:
			continue
		v = prompts[cle]
		if not part:
			motif = json.dumps(r.get("error") or r, ensure_ascii=False)[:300]
			man["echecs"].append({"cle": cle, "fichier": None, "motif": motif, "lot": man["batch"]})
			erreurs.append(f"{cle} : {motif}")
			continue
		octets = base64.b64decode(part["inlineData"]["data"])
		ext = ".jpg" if "jpeg" in part["inlineData"].get("mimeType", "") else ".png"
		rejet = magasins.image_degeneree(*magasins._mesures(octets))
		if rejet:
			_garder_echec(cle, octets, ext, f"image {rejet}", man)
			erreurs.append(f"{cle} : image {rejet} (gardée dans echecs/)")
			continue
		dossier = CIBLES[v["genre"]]
		nom = magasins.nom_libre(dossier, v["base"], ".webp")
		Image.open(io.BytesIO(octets)).convert("RGB").save(os.path.join(dossier, nom), "WEBP", quality=85, method=6)
		print(f"  ✓ {v['genre']} → {nom}")
		man["images"][cle] = nom
		ecrites += 1
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(prompts)} au total")
	for err in erreurs:
		print("  ✗", err)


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
	restantes = _restantes(man, _prompts())
	if not restantes:
		print("Terminé : toutes les images sont générées.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for cle, v in restantes.items():
			ref = v.get("reference")
			image = magasins._portrait_b64(os.path.join(RES, ref)) if ref else None
			f.write(json.dumps({"key": cle, "request": magasins.requete_gemini(v["prompt"], image)},
							   ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-provisoires-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(restantes)} requête(s)) :", man["batch"])


def refaire(cles):
	man, prompts = _manifeste(), _prompts()
	inconnues = [c for c in cles if c not in prompts]
	if inconnues:
		raise SystemExit(f"ERREUR : clé(s) inconnue(s) : {', '.join(inconnues)}")
	if man.get("batch"):
		raise SystemExit("ERREUR : un lot est en cours ; le terminer d'abord (`avancer`).")
	for c in cles:
		ancien = man["images"].pop(c, None)
		if ancien:
			man.setdefault("remplacees", []).append({"cle": c, "fichier": ancien})
	_manifeste(man)
	print(f"{len(cles)} clé(s) à refaire : {', '.join(cles)}")


SORTIE = os.path.join(RACINE, "jsons", "images_provisoires_a_importer.json")


def docs_a_importer(par_id, images):
	"""PURE. Les lieux du dump `par_id` qui changent, COMPLETS (import = PUT complet, `_rev` réattaché par
	l'import) : image retenue au manifeste `images` ; la carte de combat reçoit aussi sa grille. L'image doit être
	celle que nomme le générateur du lieu (sinon son rejeu la défairait)."""
	import gen_quetes_de_l_hekla as hekla
	import gen_quetes_de_mu as mu
	cibles = {"porte_scellee": (mu.COMBAT_PORTE, mu.IMAGE_COMBAT_PORTE), "nidaros": (hekla.NIDAROS, hekla.IMG[hekla.NIDAROS])}
	sortie = []
	for cle, (id_, attendue) in cibles.items():
		if images.get(cle) != attendue:
			raise SystemExit(f"ERREUR : {cle} → {images.get(cle)} au manifeste, {attendue} dans le générateur du lieu.")
		if id_ not in par_id:
			raise SystemExit(f"ERREUR : {id_} absent du dump.")
		doc = {k: v for k, v in par_id[id_].items() if k != "_rev"}
		doc["image"] = attendue
		if id_ == mu.COMBAT_PORTE:
			doc["dimensions"] = {"x": mu.L_CARTE, "y": mu.H_CARTE}
			doc["cells"] = mu.grille_porte()
		if doc != {k: v for k, v in par_id[id_].items() if k != "_rev"}:
			sortie.append(doc)
	# Lot 2 : chaque image générée va là où `CIBLES_IMPORT` le dit ; une clé pas encore générée est sautée.
	modifies = {}
	for cle, cibles_cle in CIBLES_IMPORT.items():
		fichier = images.get(cle)
		if not fichier:
			continue
		for cible in cibles_cle:
			id_ = cible[1]
			if id_ not in par_id:
				raise SystemExit(f"ERREUR : {id_} absent du dump.")
			doc = modifies.setdefault(id_, {k: v for k, v in copy.deepcopy(par_id[id_]).items() if k != "_rev"})
			if cible[0] == "image":
				doc["image"] = fichier
			elif cible[0] == "portrait":
				doc["portrait"] = fichier
			else:
				entree = next((e for e in doc.get("pnj") or [] if e.get("character") == cible[2]), None)
				if entree is None:
					raise SystemExit(f"ERREUR : {id_} n'a pas d'entrée pnj {cible[2]}.")
				entree["portrait"] = fichier
	for cle, (id_, race) in RACES.items():
		if images.get(cle):
			modifies.setdefault(id_, {k: v for k, v in copy.deepcopy(par_id[id_]).items() if k != "_rev"})["race"] = race
	sortie += [d for i, d in modifies.items() if d != {k: v for k, v in par_id[i].items() if k != "_rev"}]
	return sortie


def appliquer():
	dump = magasins._dump_le_plus_recent()
	par_id = {d["_id"]: d for d in magasins._docs(dump)}
	docs = docs_a_importer(par_id, _manifeste()["images"])
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
	print(f"{len(docs)} doc(s) (dump {os.path.basename(dump)}) → {os.path.relpath(SORTIE, RACINE)} :",
		  ", ".join(d["_id"] for d in docs) or "rien à changer")


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return refaire([c.strip() for c in sys.argv[2].split(",") if c.strip()])
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer, "appliquer": appliquer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_provisoires.py preparer|compter|avancer|appliquer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
