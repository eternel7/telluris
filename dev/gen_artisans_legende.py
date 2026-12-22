#!/usr/bin/env python
# dev/gen_artisans_legende.py
# Artisans de légende, lot 1 — LA FORGE DES DEUX FRÈRES (Islande, décidé par l'Auteur le 22/12/2026) :
# docs/lore/systemes/20261222_artisans_de_legende.md. Moteur : utils/artisans_legende.py.
#
#   - Dimmuborgir (carte à parcourir, près de Mývatn) et la forge sous le Krafla (bloc `artisan_legende`) ;
#   - Brokkr (épreuve « Tenir le soufflet ») et Sindri ;
#   - les rumeurs, un morceau chacune : une cliente de la Halte des Fumées, un client du Long Navire, une
#     compagnonne dans trois ateliers de Reykjavik, un livre (scriptoriums d'Islande), 🔎 Se renseigner.
#
# L'épreuve est un APPORT ordinaire (une salamandre de braise, donjon « Les braises de Muspell ») dont la remise
# est au bout d'une scène : la mouche se pose sur la main, le cou, la paupière. La chasser gâche la pièce et ramène
# à l'accueil sans rien coûter — l'action `remettre` n'est portée que par le dernier choix.
#
# Images : dev/gen_images_artisans_legende.py. Grille de Dimmuborgir relevée sur son image (`grille_dimmuborgir`).
#
#   python dev/gen_artisans_legende.py [dump.json]   → jsons/artisans_legende_a_importer.json (delta seul)

import copy
import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


V = _charger("gen_vestiges_premier_passage")
G = _charger("gen_quetes_de_l_hekla")
import gen_renseignement  # noqa: E402
from utils import artisans_legende  # noqa: E402

choix, noeud, sans_rev = V.choix, V.noeud, V.sans_rev
avant, pendant, apres = G.avant, G.pendant, G.apres

SORTIE = os.path.join(RACINE, "jsons", "artisans_legende_a_importer.json")

# ── Déjà en base ──
ISLANDE = "lieu:islande"
HALTE, LONG_NAVIRE = "lieu:la_halte_des_fumees", "lieu:au_long_navire_de_la_baie"
ARSENAL, ENCLUME = "lieu:l_arsenal_des_ulfhednar_d_arnarholl", "lieu:l_enclume_de_la_tour"
CUIR = "lieu:le_cuir_des_dragons_tombes_de_l_esja"
SALAMANDRE = "item:salamandre_de_braise"
RESERVE = ["item:fer", "item:acier"]
MATIERES_LIVRE = [{"item": "item:Papier", "quantite": 3}, {"item": "item:Encre", "quantite": 2},
				  {"item": "item:pigment", "quantite": 1}]
REQUIS = ([ISLANDE, HALTE, LONG_NAVIRE, ARSENAL, ENCLUME, CUIR, SALAMANDRE] + RESERVE
		  + [m["item"] for m in MATIERES_LIVRE])

# ── Neufs ──
Q_SOUFFLET = "quete:tenir_le_soufflet"
DIMMUBORGIR, FORGE = "lieu:dimmuborgir", "lieu:la_forge_des_deux_freres"
BROKKR, SINDRI = "pnj:brokkr", "pnj:sindri"
HRAFNHILDR, EYVINDR = "pnj:hrafnhildr_la_soufriere", "pnj:eyvindr_le_baleinier"
YRSA, DOLGR, SALGERDR = "pnj:yrsa_de_l_arsenal", "pnj:dolgr_de_l_enclume", "pnj:salgerdr_la_corroyeuse"
LIVRE = "ouvrage_le_manche_trop_court"
# Lot 2 (dev/gen_nidaros.py) : le pari rejugé chez les fils d'Ivaldi, l'un ou l'autre ; les frères s'en souviennent.
Q_POUR_IVALDI, Q_POUR_LES_FRERES = "quete:le_verdict_pour_ivaldi", "quete:le_verdict_pour_les_freres"

IMG = {DIMMUBORGIR: "dimmuborgir01.webp", FORGE: "la_forge_des_deux_freres01.webp"}
PORTRAITS = {
	BROKKR: "brokkr_nain_m_forge_des_deux_freres01.webp", SINDRI: "sindri_nain_m_forge_des_deux_freres01.webp",
	HRAFNHILDR: "soufriere_humaine_f_reykjavik01.webp", EYVINDR: "baleinier_ogre_m_reykjavik01.webp",
	YRSA: "armuriere_ogre_f_arsenal_reykjavik01.webp", DOLGR: "compagnon_nain_m_armurerie_reykjavik01.webp",
	SALGERDR: "corroyeuse_ogre_f_reykjavik01.webp",
}

# Cases relevées sur les cartes (contrôlées par `controler_cases`).
POS_DIMMUBORGIR = (52, 22)   # lieu:islande, au bord des buttes, au sud-est du petit lac (Mývatn)
ENTREE = (14, 16)            # Dimmuborgir, bas de la carte
PORTE_FORGE = (25, 4)        # Dimmuborgir, la bouche sombre au pied des grandes orgues de basalte


# ---------------------------------------------------------------------------------------------
# L'épreuve et les deux frères
# ---------------------------------------------------------------------------------------------

def offre_soufflet():
	return {"id": Q_SOUFFLET, "titre": "Tenir le soufflet",
			"description": "Sous le Krafla, le feu de Brokkr et Sindri baisse. Il leur faut une braise de Muspell, et "
						   "elle ne se transporte que dans le ventre d'une salamandre de braise. Il en vit derrière "
						   "la porte du Nord de Reykjavik. Rapportez la bête entière ; Brokkr dit qu'il vous "
						   "restera ensuite à tenir le soufflet.",
			"item": SALAMANDRE, "quantite": 1, "unique": True, "rang": "B",
			"recompenses": {"xp": 300, "cuivre": 0}}


def brokkr():
	q = Q_SOUFFLET
	rate = ("Le geste ne dure rien. Le souffle manque au feu le temps d'un battement, et Sindri a déjà vu : le métal "
			"vire au gris sous la pince. {}Il jette la pièce dans l'eau, qui crie. « On recommence », dit Brokkr. Il ne "
			"vous regarde pas ; il se frotte la paupière.")
	encore = choix("recommencer", "Reprendre le soufflet.", "main")
	partir = choix("fin", "(Lâcher le soufflet.)", "fin")
	n = {
		"accueil": noeud(
			"Un nain large comme une porte pompe un soufflet plus grand que lui, sans hâte et sans s'arrêter. Une "
			"vieille cicatrice blanche lui fend une paupière. « Fermez derrière vous. Le froid, ça s'entend dans "
			"l'acier. »",
			choix("demande", "« On dit que vous reprenez ce que personne ne sait refaire. »", "propose",
				  condition={**avant(q), "apport_offert": True}),
			choix("rappel", "« La braise… »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("braise", "Poser la salamandre de braise devant le foyer.", "braise",
				  condition={"apport_possible": True}),
			choix("travail", "« Comment travaillez-vous ? »", "travail", condition=apres(q)),
			choix("pari", "« Vous avez gagné un pari, autrefois. »", "pari"),
			choix("verdict_perdu", "« J'ai rejugé votre pari. »", "verdict_perdu", condition=apres(Q_POUR_IVALDI)),
			choix("verdict_gagne", "« J'ai rejugé votre pari. »", "verdict_gagne", condition=apres(Q_POUR_LES_FRERES)),
			choix("fin", "(Le laisser à son feu.)", "fin")),
		"propose": noeud(
			"« On les reprend. » Il pompe. « Une lame, un fouet, une cotte de mailles : ce qui a été fait peut être "
			"continué. Mais pas avec ce feu-là. » Le foyer est rouge sombre, presque noir au bord. « Il lui faut une "
			"braise de Muspell. Ça ne se ramasse pas à la pelle, ça se porte dans le ventre d'une salamandre. Les "
			"Templiers en ont tout un nid derrière la porte du Nord, à Reykjavik. Rapportez-m'en une entière. Après, "
			"vous tiendrez le soufflet. » (Récompense : {xp} XP.)",
			choix("accepter", "« Vous l'aurez. »", action={"service": "apport", "op": "accepter"}),
			choix("pourquoi", "« Pourquoi le soufflet ? »", "pourquoi"),
			choix("plus_tard", "« Pas maintenant. »", "fin")),
		"pourquoi": noeud(
			"« Parce que c'est moi qui le tiens, d'habitude. » Il ne dit rien de plus. Au fond de la salle, le marteau "
			"s'est arrêté ; il reprend.",
			choix("retour", "Revenir au feu.", "propose")),
		"accepte": noeud(
			"« Entière. Vidée, elle est morte pour rien. » Il change de main sans que le soufflet perde sa cadence. « Les "
			"Templiers ne laissent passer qu'avec un mandat. Débrouillez-vous avec eux. Moi, je garde le feu. »",
			choix("fin", "(Partir.)", "fin")),
		"rappel": noeud(
			"« Une salamandre de braise, entière. Derrière la porte du Nord de Reykjavik. » Il regarde le foyer. « Il "
			"tient encore. Pas des siècles. »",
			choix("retour", "Revenir.", "accueil")),
		"braise": noeud(
			"Brokkr ouvre la bête d'un seul trait et en sort, avec des pinces, quelque chose qu'on ne peut pas regarder en "
			"face. Le foyer l'avale. Toute la salle change de couleur. « Maintenant, venez là. Les deux mains. Le même "
			"souffle, du début à la fin, jusqu'à ce que mon frère pose le marteau. Quoi qu'il arrive. » Il vous laisse la "
			"place.",
			choix("prendre", "Prendre le soufflet.", "main"),
			choix("plus_tard", "« Pas tout de suite. »", "fin")),
		"main": noeud(
			"Le bois est lisse, creusé par d'autres mains. Vous pompez. Sindri frappe. Une mouche entre avec la chaleur, "
			"tourne au-dessus du foyer et se pose sur votre main. Elle pique. Une fois, puis une autre.",
			choix("chasser", "La chasser d'un revers.", "gachee_main"),
			choix("souffler", "Ralentir, et souffler dessus.", "gachee_main"),
			choix("tenir", "Pomper.", "cou")),
		"cou": noeud(
			"Elle s'envole. Vous n'avez pas le temps de respirer : elle est sur votre cou, et cette fois elle mord. "
			"Quelque chose coule dans votre col. Le métal est blanc. Sindri ne lève pas la tête.",
			choix("ecraser", "L'écraser contre l'épaule.", "gachee_cou"),
			choix("appeler", "« Quelqu'un peut-il… »", "gachee_cou"),
			choix("tenir", "Pomper.", "paupiere")),
		"paupiere": noeud(
			"Elle vient se poser sur votre paupière. Elle y prend son temps. Le sang vous ferme un œil, puis presque "
			"l'autre ; vous ne voyez plus le feu, vous l'entendez. À côté de vous, Brokkr a cessé de respirer.",
			choix("essuyer", "S'essuyer l'œil. Un geste.", "gachee_paupiere"),
			choix("tenir", "Pomper.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"})),
		"gachee_main": noeud(rate.format(""), encore, partir),
		"gachee_cou": noeud(rate.format("La mouche est déjà sous la voûte. "), encore, partir),
		"gachee_paupiere": noeud(
			"Un geste. Un seul. Quand vous rouvrez l'œil, Sindri tient la pièce devant lui : elle est belle, et trop courte "
			"d'un doigt. Il la jette dans l'eau. Brokkr a porté la main à sa paupière. « Oui, dit-il. C'est exactement "
			"comme ça. » Il vous rend le soufflet.", encore, partir),
		"remis": noeud(
			"Le marteau se pose. Le silence fait mal aux oreilles. Sindri lève la pièce à la lumière, la tourne, cherche le "
			"défaut, longtemps, et ne le trouve pas. C'est la première fois qu'il vous regarde. Brokkr vous reprend le "
			"soufflet des mains, doucement, comme on reprend un enfant. La mouche n'est plus là. « Apportez ce que vous "
			"voulez, dit-il. On s'en occupera. »",
			choix("fin", "(S'essuyer l'œil.)", "fin")),
		"travail": noeud(
			"« Vous posez la pièce. Une arme, n'importe laquelle, une armure de métal, un anneau, un collier ; le drap et la "
			"fourrure, ce n'est pas nous. Vous posez ce que vous voulez y voir entrer : nous avons du fer et de l'acier, le reste est à vous. "
			"Et vous posez une offrande. Une dépouille ou une matière au moins aussi rare que la pièce. » Il hausse les "
			"épaules. « Elle va au feu. Elle ne change rien à l'objet. Le feu mange, c'est tout. »",
			choix("lois", "« Et ce que les autres refusent de marier ? »", "lois"),
			choix("retour", "Revenir.", "accueil")),
		"lois": noeud(
			"« Deux métaux dans une lame ? Non. » Cette fois il rit. « On n'est pas plus forts que la matière. On est "
			"plus patients. »",
			choix("retour", "Revenir.", "accueil")),
		"pari": noeud(
			"« Gagné. » Il pompe trois fois avant de continuer. « Il y a un marteau, quelque part, dont le manche est trop "
			"court. Tout le monde le trouve très bien. » Le marteau de Sindri a sauté un temps. « Ne parlez pas de ça "
			"devant lui. »",
			choix("retour", "Revenir.", "accueil")),
		"verdict_perdu": noeud(
			"« On me l'a dit. » Le soufflet monte, descend. « Un corbeau, un marin, je ne sais plus. Ils ont dû le crier par la "
			"cascade. » Il compte trois souffles. « Vous avez regardé les deux pointes, au moins ? Longtemps ? » Il n'attend pas "
			"la réponse. « Posez votre pièce. Le feu, lui, n'a pas d'avis. »",
			choix("retour", "Revenir.", "accueil")),
		"verdict_gagne": noeud(
			"« Là-bas. Chez eux. À leur table. » Le soufflet reste en haut un instant de trop ; au fond, le marteau de Sindri "
			"s'arrête. « Et ils vous ont laissé repartir. » Il redescend les deux bras, lentement. « Alors ils ont changé. "
			"Mon frère ne dira rien. Il frappera plus droit, ce soir. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(BROKKR, "Brokkr", "nain",
		"L'un des deux frères de la forge sous le Krafla. Il tient le soufflet et parle pour deux.",
		PORTRAITS[BROKKR], n, vocation="artisan",
		services={"apport": {"offre": offre_soufflet(), "noeuds": {"accepte": "accepte", "remis": "remis",
																   "partiel": "rappel"}}})


def sindri():
	q = Q_SOUFFLET
	n = {
		"accueil": noeud(
			"Un nain noir de barbe et de suie frappe une lame, la retourne, frappe. Il ne lève pas les yeux. Chaque coup "
			"tombe où le précédent s'est arrêté.",
			choix("parler", "« Bonjour. »", "silence", condition={"quete_reussie": {"id": q, "attendu": False}}),
			choix("regarder", "Regarder la pièce.", "regarder", condition={"quete_reussie": {"id": q, "attendu": False}}),
			choix("fouet", "« Vous reprenez même les fouets ? »", "fouet", condition=apres(q)),
			choix("rivaux", "« Qui d'autre sait faire cela ? »", "rivaux", condition=apres(q)),
			choix("fin", "(Le laisser travailler.)", "fin")),
		"silence": noeud(
			"Le marteau répond à sa place. Du menton, sans s'interrompre, il montre le soufflet, et celui qui le tient.",
			choix("retour", "Reculer.", "accueil")),
		"regarder": noeud(
			"C'est un manche. Rien qu'un manche, court, gainé de fer. Il y en a une dizaine d'autres contre le mur, tous "
			"plus longs d'un doigt. Il travaille plus vite quand il voit que vous les comptez.",
			choix("retour", "Reculer.", "accueil")),
		"fouet": noeud(
			"« Un fouet, c'est une lame qui a oublié d'être raide. » Il passe le pouce sur une lanière invisible. « Ceux "
			"des trois sœurs d'en bas sont tressés à l'envers. On fera avec. »",
			choix("retour", "Revenir.", "accueil")),
		"rivaux": noeud(
			"« Les fils d'Ivaldi. » Le marteau tombe un peu plus fort. « De l'autre côté de l'eau, derrière une cascade "
			"gelée. Ils font de très belles choses. » Il plonge la lame dans l'eau. « Ils ont perdu. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(SINDRI, "Sindri", "nain",
		"L'un des deux frères de la forge sous le Krafla. Il ne lève pas les yeux du métal.",
		PORTRAITS[SINDRI], n, vocation="artisan")


# ---------------------------------------------------------------------------------------------
# Les rumeurs — chacune un morceau, aucune ne dit tout
# ---------------------------------------------------------------------------------------------

def hrafnhildr():
	n = {
		"accueil": noeud(
			"Une femme maigre boit debout, un sac de toile jaune entre les pieds. L'odeur d'œuf pourri a fait le vide "
			"autour d'elle ; elle semble y tenir.",
			choix("sac", "« Qu'y a-t-il dans ce sac ? »", "sac"),
			choix("bruit", "« Vous venez de loin ? »", "bruit"),
			choix("fin", "(S'éloigner de l'odeur.)", "fin")),
		"sac": noeud(
			"« Du soufre. Je le gratte au nord, près du lac aux mouches, là où la terre fume. » Elle pousse le sac du "
			"pied. « Personne ne me vole jamais rien. »",
			choix("retour", "Revenir.", "accueil")),
		"bruit": noeud(
			"« De Mývatn. Six jours. » Elle fait tourner sa chope. « Là-haut, les nuits sans vent, il y a un marteau. Pas "
			"dans les maisons. Dessous. On pose la main sur la lave et on le sent, trois coups, un silence, trois coups. "
			"Mon père laissait sa pelle cassée dehors, ces nuits-là. »",
			choix("pelle", "« Et la pelle ? »", "pelle"),
			choix("retour", "Revenir.", "accueil")),
		"pelle": noeud(
			"« Cassée, le matin. Comme la veille. » Elle rit, une seule fois. « C'était une pelle. Ils devaient "
			"trouver ça insultant. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(HRAFNHILDR, "Hrafnhildr", "humain",
		"Elle gratte le soufre près de Mývatn et descend le vendre à Reykjavik.", PORTRAITS[HRAFNHILDR], n)


def eyvindr():
	n = {
		"accueil": noeud(
			"Un ogre au crâne serré dans un foulard tient toute une table à lui seul. Un harpon est posé devant lui, sur un "
			"linge propre, comme un convive.",
			choix("harpon", "« Belle pièce. »", "harpon"),
			choix("fin", "(Le laisser à son convive.)", "fin")),
		"harpon": noeud(
			"« Mon grand-père l'a sorti d'une bête. Pas d'ici, pas d'une main que je connaisse. La pointe s'est fendue il y "
			"a trois hivers. » Il tourne le fer vers la lampe : il n'y a pas de fente. « J'ai fait tous les ateliers du "
			"port. Ils me l'ont rendu. Tous. »",
			choix("qui", "« Quelqu'un l'a repris, pourtant. »", "qui"),
			choix("retour", "Revenir.", "accueil")),
		"qui": noeud(
			"« Deux frères. Ils ne demandent pas qui l'a fait, ni comment. » Il replie un coin du linge. « Ils demandent ce "
			"que vous leur laissez. J'avais une dent de la même bête. Ils l'ont mise au feu devant moi, et elle n'a servi à "
			"rien. À rien. C'était le prix. »",
			choix("ou", "« Où sont-ils ? »", "ou"),
			choix("retour", "Revenir.", "accueil")),
		"ou": noeud(
			"Il vous regarde longtemps, puis regarde vos mains. « Dans le nord. Un endroit où la lave a fait des châteaux. » "
			"Il repose les siennes de chaque côté du harpon. « Je n'ai pas pu tenir leur soufflet, la première fois. Ni la "
			"deuxième. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(EYVINDR, "Eyvindr", "ogre",
		"Un vieux baleinier de la baie, qui ne se sépare pas de son harpon.", PORTRAITS[EYVINDR], n)


def yrsa():
	n = {
		"accueil": noeud(
			"Une ogresse aux avant-bras brûlés trie des fers sur l'établi du fond. Elle en rend un à un client sans un mot ; "
			"il le remballe, sans un mot non plus.",
			choix("rendu", "« Pourquoi le lui rendre ? »", "rendu"),
			choix("fin", "(La laisser trier.)", "fin")),
		"rendu": noeud(
			"« Parce que je ne sais pas comment c'est fait. Et ce que je ne saurais pas refaire, je ne l'ouvre pas. C'est la "
			"règle de la maison. » Elle baisse la voix. « Il y en a deux qui n'ont pas cette règle. Ils travaillent ce "
			"qu'on leur apporte. N'importe quelle arme. »",
			choix("deux", "« Deux ? »", "deux"),
			choix("retour", "Revenir.", "accueil")),
		"deux": noeud(
			"« Deux nains. L'un frappe, l'autre souffle. Mon maître les a cherchés tout un été autour d'Akureyri. » Elle "
			"reprend un fer. « Il cherchait trop à l'ouest, à ce qu'on dit. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(YRSA, "Yrsa", "ogre", "Compagnonne à l'Arsenal des Ulfheðnar d'Arnarhóll.", PORTRAITS[YRSA], n,
					 vocation="artisan")


def dolgr():
	n = {
		"accueil": noeud(
			"Un nain roux, des lorgnons remontés sur le front, attise un petit foyer en jurant à voix basse. « Trop froid. "
			"Toujours trop froid. »",
			choix("feu", "« Il a l'air chaud, ce feu. »", "feu"),
			choix("fin", "(Le laisser jurer.)", "fin")),
		"feu": noeud(
			"« Chaud pour du fer. » Il crache dedans. « Il y a des pièces qu'on ne rouvre qu'avec un autre feu. Celui de "
			"derrière la porte du Nord. Les Templiers le gardent, comme s'il pouvait s'enfuir. » Il réfléchit. « Il peut "
			"peut-être. »",
			choix("qui", "« Et qui s'en sert ? »", "qui"),
			choix("retour", "Revenir.", "accueil")),
		"qui": noeud(
			"« Des cousins. Enfin, tout le monde dit que ce sont des cousins. Sous le Krafla. Une seule braise leur dure cent "
			"ans, et c'est quand elle baisse qu'ils ouvrent aux gens. » Il regarde son foyer avec dégoût. « Moi, je suis "
			"ouvert tous les jours. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(DOLGR, "Dólgr", "nain", "Compagnon à l'Enclume de la Tour.", PORTRAITS[DOLGR], n, vocation="artisan")


def salgerdr():
	n = {
		"accueil": noeud(
			"Une ogresse rousse racle une peau d'écailles grande comme une voile. Elle s'arrête pour regarder vos armes, pas "
			"vous.",
			choix("fouet", "« Vous travaillez les lanières de fouet ? »", "fouet"),
			choix("fin", "(La laisser à sa peau.)", "fin")),
		"fouet": noeud(
			"« Celles des vaches. » Elle essuie son racloir. « On m'en a apporté un, l'an passé, qui remuait encore. Je l'ai "
			"rendu. J'ai envoyé la dame chez les deux frères. Un fouet, pour eux, c'est une arme ; ils prennent. »",
			choix("cuir", "« Et une cuirasse de cuir ? »", "cuir"),
			choix("retour", "Revenir.", "accueil")),
		"cuir": noeud(
			"« Ça, non. Des armes, des armures de métal, des anneaux à l'occasion. Le cuir, ils disent que c'est de la "
			"cuisine. » Elle se remet à racler, plus fort. « De la cuisine. »",
			choix("dame", "« La dame est revenue ? »", "dame"),
			choix("retour", "Revenir.", "accueil")),
		"dame": noeud(
			"« Une fois. Un œil gonflé, et contente. Elle m'a dit qu'il ne fallait surtout pas s'essuyer. » Elle hausse les "
			"épaules. « Je n'ai pas demandé quoi. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(SALGERDR, "Salgerðr", "ogre", "Corroyeuse au Cuir des Dragons Tombés de l'Esja.",
					 PORTRAITS[SALGERDR], n, vocation="artisan")


def livre():
	"""Hors des récits historiques (aucun tag `ouvrage_historique`) : il ne concourt pas pour leur place en rayon,
	il doit rester trouvable. Recette PORTÉE par l'Islande."""
	return [
		{"_id": f"item:{LIVRE}", "type": "item", "nom": "« Le Manche trop court »", "icon": "📕",
		 "description": "Loki avait parié sa tête que les deux frères ne feraient pas mieux que les fils d'Ivaldi. Sindri mit "
						"l'or au feu et sortit ; il dit à Brokkr de souffler, et de ne pas s'arrêter. Une mouche se posa "
						"sur la main de Brokkr et le piqua. Il souffla. Elle se posa sur son cou et piqua deux fois plus "
						"fort. Il souffla. La dernière fois, il y avait du fer au feu. Elle se posa entre ses yeux et "
						"mordit la paupière, et le sang lui prit la vue. Alors il leva la main, vite, le temps que le "
						"soufflet retombe. C'est tout ce qu'il fit. On dit que le marteau est la meilleure des choses "
						"qui sortirent ce jour-là, et que le manche en est trop court. On ne dit pas où est passée la "
						"mouche. — Copié à Reykjavik, d'après ce qui se chante au nord.",
		 "rarete": "peu_commun", "categorie": "livre", "sous_categorie": "ouvrage", "slots": [], "tags": [],
		 "poids": 0.6},
		{"_id": f"recette:{LIVRE}", "type": "recette", "lieu_categorie": "scriptorium", "objet_final": LIVRE,
		 "quantite_produite": 1, "matieres_premieres": copy.deepcopy(MATIERES_LIVRE), "lieu_portee": [ISLANDE]},
	]


# ---------------------------------------------------------------------------------------------
# Les lieux
# ---------------------------------------------------------------------------------------------

def present(pid, nom, description):
	return V.entree_pnj(pid, nom, PORTRAITS[pid], description, [])


def grille_dimmuborgir():
	"""Relevée sur l'image (30 × 17) : lave, tours, orgues et falaises à 0, bassins chauds à 5 ; on passe SOUS les
	deux arches. Les poches coupées du reste passent à 0 (`_principale`)."""
	murs = {
		0: [(0, 2), (5, 7), (9, 22), (25, 29)], 1: [(1, 3), (5, 7), (9, 22), (24, 29)],
		2: [(2, 4), (9, 11), (14, 18), (21, 21), (23, 29)], 3: [(1, 1), (3, 5), (9, 11), (17, 18), (20, 21), (23, 28)],
		4: [(1, 1), (4, 6), (12, 14), (17, 18), (20, 21), (23, 24), (26, 28)],
		5: [(0, 3), (5, 7), (12, 14), (17, 18), (20, 21), (27, 27), (29, 29)],
		6: [(0, 3), (6, 7), (12, 14), (17, 18), (20, 20), (29, 29)], 7: [(17, 17), (22, 22), (25, 27), (29, 29)],
		8: [(3, 5), (20, 29)], 9: [(3, 5), (19, 20), (22, 29)], 10: [(0, 5), (7, 7), (18, 20), (22, 23), (28, 29)],
		11: [(0, 5), (7, 8), (17, 20)], 12: [(7, 8), (12, 12), (17, 18)], 13: [(7, 10), (12, 12)],
		14: [(10, 12), (18, 19), (28, 28)], 15: [(1, 1), (11, 12), (18, 19), (25, 26)], 16: [(8, 9), (11, 11), (18, 19)],
	}
	g = G._spans({y: [(0, G.L_CARTE - 1)] for y in range(G.H_CARTE)})
	g = G._spans({11: [(23, 26)], 12: [(22, 28)], 13: [(22, 28)], 14: [(2, 4), (22, 28)], 15: [(2, 4), (23, 25)]}, 5, g)
	return G._principale(G._spans(murs, 0, g))


def dimmuborgir():
	return {"_id": DIMMUBORGIR, "type": "lieu", "label": "Dimmuborgir", "image": IMG[DIMMUBORGIR],
			"categorie": "chemin", "lieu_parent": ISLANDE,
			"texte": "Les châteaux noirs. La lave a figé ici des tours, des arches, des couloirs sans toit, et n'a rien fini. "
					 "La vapeur sort du sol par endroits. Quand le vent tombe, on entend trois coups, un silence, trois "
					 "coups. Ils viennent d'en bas.",
			"dimensions": {"x": G.L_CARTE, "y": G.H_CARTE}, "cells": grille_dimmuborgir(),
			"nav": {}, "tags": ["exterieur", "volcan", "lave", "roche"]}


def forge():
	return {"_id": FORGE, "type": "lieu", "label": "La Forge des Deux Frères", "image": IMG[FORGE],
			"categorie": "grotte", "lieu_parent": DIMMUBORGIR,
			"texte": "Une salle ronde sous le Krafla, où la roche est tiède. Un foyer, une enclume, un soufflet plus haut "
					 "qu'un homme. Contre le mur, une rangée de manches de marteau, tous de la même longueur, sauf un.",
			# `ouvert_nuit` : sous terre, ni jour ni volets. `sur_mesure` : capacité des grandes maisons.
			"tags": ["interieur", "souterrain", "volcan", "sur_mesure", "ouvert_nuit"],
			"artisan_legende": {
				"familles": ["arme", "armure_metal", "bijou"], "quete": Q_SOUFFLET, "metier": "grand_arsenal",
				"reserve": list(RESERVE),
				"sujet": "Ceux qui reprennent les pièces sans modèle",
				"rumeurs": {
					"rumeur": "Il y a deux nains, dans le nord de l'île, qui reprennent les armes que nul ne sait refaire.",
					"region": "Les deux frères sont près de Mývatn, le lac aux mouches, à l'est d'Akureyri. On les entend "
							  "les nuits sans vent.",
					"exact": "Dimmuborgir, les châteaux de lave au bord de Mývatn. Cherchez les grandes orgues de pierre : "
							 "l'entrée est au pied, et la forge dessous. N'y allez pas sans salamandre de braise."}},
			"pnj": [present(BROKKR, "Brokkr", "Un nain massif au soufflet, une paupière fendue d'une cicatrice blanche."),
					present(SINDRI, "Sindri", "Un nain noir de suie qui frappe sans lever les yeux.")]}


def avec_pnj(doc, entree):
	"""Lieu RELU : notre entrée EN TÊTE (à sa place si elle y est déjà), les autres intactes et dans leur ordre —
	les générateurs qui rejouent ces lieux (gen_quetes_islande) remettent les leurs en queue."""
	doc = sans_rev(doc)
	pnj = list(doc.get("pnj") or [])
	i = next((k for k, e in enumerate(pnj) if e.get("character") == entree["character"]), None)
	if i is None:
		pnj.insert(0, entree)
	else:
		pnj[i] = entree
	doc["pnj"] = pnj
	return doc


# Boutiques : le tenancier garde la tête (c'est lui qu'on vient voir), la compagnonne suit.
def avec_compagnon(doc, entree):
	doc = sans_rev(doc)
	doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") != entree["character"]] + [entree]
	return doc


def lieux_relus(par_id):
	return [
		avec_pnj(par_id[HALTE], present(HRAFNHILDR, "Hrafnhildr", "Une femme maigre qui boit debout, un sac jaune entre "
																   "les pieds.")),
		avec_pnj(par_id[LONG_NAVIRE], present(EYVINDR, "Eyvindr", "Un ogre attablé devant un harpon posé sur un linge.")),
		avec_compagnon(par_id[ARSENAL], present(YRSA, "Yrsa", "Une ogresse aux avant-bras brûlés, à l'établi du fond.")),
		avec_compagnon(par_id[ENCLUME], present(DOLGR, "Dólgr", "Un nain roux qui jure contre son foyer.")),
		avec_compagnon(par_id[CUIR], present(SALGERDR, "Salgerðr", "Une ogresse rousse qui racle une peau d'écailles.")),
	]


def liens():
	return [
		G.lien(ISLANDE, POS_DIMMUBORGIR, "S'approcher de Dimmuborgir", DIMMUBORGIR, "Regagner la lande",
			   pos_b=ENTREE),
		G.lien(DIMMUBORGIR, PORTE_FORGE, "Descendre vers le bruit du marteau", FORGE, "Remonter à l'air libre",
			   type_="passage"),
	]


def generer(par_id):
	for requis in REQUIS:
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	neufs = [brokkr(), sindri(), hrafnhildr(), eyvindr(), yrsa(), dolgr(), salgerdr(), dimmuborgir(), forge()] + liens()
	return (lieux_relus(par_id) + livre() + [gen_renseignement.docs()[0]]
			+ G.garder_grilles_de_la_base(G.garder_portes_de_la_base(neufs, par_id), par_id))


def joignables(doc, depart):
	"""Cases atteintes à pied depuis `depart`, murs nav compris (les 8 directions du jeu)."""
	from utils.lieux import VALID_MOVES
	cells, nav = doc["cells"], doc.get("nav") or {}

	def ouverte(x, y):
		return 0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x]
	vus, pile = {tuple(depart)}, [tuple(depart)]
	while pile:
		x, y = pile.pop()
		for bit, dx, dy, oppose in VALID_MOVES:
			p = (x + dx, y + dy)
			if (p in vus or not ouverte(*p) or int(nav.get(f"{x},{y}", 0)) & bit
					or int(nav.get(f"{p[0]},{p[1]}", 0)) & oppose):
				continue
			vus.add(p)
			pile.append(p)
	return vus


def controler_cases(docs, par_id):
	tous = {**par_id, **{d["_id"]: d for d in docs}}
	fautes = []
	carte = tous[DIMMUBORGIR]
	portes = [n["pos"] for d in docs if d.get("type") == "connection" for n in d["nodes"] if n["lieu"] == DIMMUBORGIR]
	atteintes = joignables(carte, portes[0])
	fautes += [f"Dimmuborgir : {p} hors d'atteinte de l'entrée {portes[0]}" for p in portes if tuple(p) not in atteintes]
	akureyri = next(n["pos"] for d in par_id.values() if d["_id"] == "link:islande_to_akureyri_est"
					for n in d["nodes"] if n["lieu"] == ISLANDE)
	pos = next(n["pos"] for d in docs if d.get("type") == "connection" for n in d["nodes"] if n["lieu"] == ISLANDE)
	if tuple(pos) not in joignables(tous[ISLANDE], akureyri):
		fautes.append(f"Islande : {pos} hors d'atteinte d'Akureyri")
	for lieu, image in ((tous[DIMMUBORGIR], "battle_maps"), (tous[FORGE], "towns")):
		if not os.path.exists(os.path.join(RACINE, "templates", "resources", image, lieu["image"])):
			fautes.append(f"{lieu['_id']} : image {lieu['image']} absente de {image}/")
	for d in docs:
		if d.get("type") == "pnj" and not os.path.exists(
				os.path.join(RACINE, "templates", "resources", "pnj", d["portrait"])):
			fautes.append(f"{d['_id']} : portrait absent")
	if not artisans_legende.bloc(tous[FORGE]):
		fautes.append("la forge n'a pas de bloc artisan_legende")
	return fautes


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = V.controler(docs, par_id) + controler_cases(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", len([d for d in docs if d["_id"] not in par_id]), "· retouchés :",
		  ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
