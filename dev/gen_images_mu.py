#!/usr/bin/env python
# dev/gen_images_mu.py
# Portraits des PNJ du marché et des temples de Mu (dev/gen_mu_temples_marche.py), en LOT Gemini (batch, -50 %).
# Reprise du 28/11/2026 : les 15 premiers portraits (essai interactif) avaient tous le même arrière-plan — une
# fenêtre sur la cité vue du dehors, donc hors de la bulle — parce qu'une image de référence était jointe.
# Ici : aucune référence, un décor DIFFÉRENT et intérieur à la bulle par portrait, aucune vue sur l'océan.
# Règles : docs/prompts_images.md (« Réalise l'image de… », style en entier, aucun nom propre).
#
#   python dev/gen_images_mu.py preparer   → dev/batch/mu/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_mu.py compter    → images restantes et coût estimé
#   python dev/gen_images_mu.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Sortie : templates/resources/pnj/<base>.webp (les noms référencés par mu_temples_marche_ateliers_a_importer.json).
# Les anciennes versions sont déplacées (jamais supprimées) dans dev/batch/mu/anciennes/.

import base64
import io
import json
import os
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402
from detourer_image import detourer, MONSTRES as DOSSIER_MONSTRES  # noqa: E402

RACINE = magasins.RACINE
DOSSIER = os.path.join(RACINE, "dev", "batch", "mu")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")
BRUTES = os.path.join(DOSSIER, "brutes")
CIBLE = magasins.DOSSIER_PNJ

STYLE_PORTRAIT = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
				  "peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse relevée de touches "
				  "de couleurs vives, proportions crédibles ; pas une photographie. Image entièrement dépourvue "
				  "d'écriture : aucun nom, aucune lettre, aucune signature, aucun monogramme, aucun filigrane, aucune "
				  "enseigne lisible.")
# Mu est une cité sous une bulle, mais JAMAIS la nommer dans un prompt (Auteur, 28/11 : « la bulle » place la scène
# hors de la bulle) : on ne décrit que l'apparence du ciel.
ABRI = ("Toute la scène se passe dans une cité claire de pierre et de corail, sous un ciel lumineux d'un blanc doré, "
		"lanternes, lumière chaude. Si le ciel est visible, des animaux marins y flottent, bancs de poissons, raies, "
		"méduses, une baleine lointaine, en silhouettes douces dans la lumière : on comprend que la cité est au fond de "
		"l'eau ; mais aucune vue sur l'océan sombre, aucune fenêtre ouverte sur l'extérieur, et rien de tout cela ne "
		"se trouve au niveau du sol ni dans les rues.")
STYLE_LIEU = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
			  "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
			  "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
			  "aucun filigrane.")
OGRE = "Un ogre au teint de peau humain, buriné et hâlé, jamais vert, avec de petits crocs pointant de la lèvre inférieure"
CAD = "Il se tient légèrement décalé du centre et regarde droit vers le spectateur."
CAD_F = "Elle se tient légèrement décalée du centre et regarde droit vers le spectateur."


def _p(sujet, decor, f=False):
	return (f"Réalise l'image du portrait illustré d'un personnage de fantasy médiévale, format paysage large 16:9. "
			f"{sujet} {CAD_F if f else CAD} Décor : {decor} {ABRI} {STYLE_PORTRAIT}")


# base de fichier : (titre, prompt)
ENTREES = {
	"jardiniere_nain_f_marche_du_dome01": ("Jardinière (étal de légumes)", _p(
		"Une naine maigre et nerveuse, d'une quarantaine d'années, les mains tachées de vert, les cheveux gris tressés "
		"sous un fichu, une robe de travail rapiécée et un tablier de toile, tenant un chou pommé.",
		"son étal de légumes sous une arche de pierre blanche : cageots de choux, de panais et de fèves, bacs de terre "
		"humide, un auvent de toile pâle, une allée pavée au fond.", f=True)),
	"poissonnier_humain_m_marche_du_dome01": ("Poissonnier (étal presque vide)", _p(
		"Un humain corpulent et jovial d'une cinquantaine d'années, au sourire un peu triste, les manches retroussées, "
		"un tablier de cuir taché, une pelle à glace à la main.",
		"un étal de pierre grise aux plateaux presque vides, quelques poissons posés sur de la glace pilée, des filets "
		"et des bouées de liège pendus au mur de pierre derrière lui, un seau de bois.")),
	"herboriste_humain_f_marche_du_dome01": ("Herboriste (une tisanière aveugle d'un œil)", _p(
		"Une vieille humaine à l'œil gauche laiteux, le regard malicieux de l'autre, les cheveux blancs en chignon, un "
		"châle brodé, des mains noueuses tenant un petit flacon.",
		"une arrière-boutique d'herboriste encombrée : bouquets d'herbes séchées pendus aux poutres, étagères de "
		"flacons et de pots, un mortier de pierre, une lampe à huile qui éclaire le tout.", f=True)),
	"bijoutiere_elfe_f_marche_du_dome01": ("Bijoutière (talismans de corail)", _p(
		"Une elfe élégante d'une trentaine d'années aux oreilles longues et pointues, des bagues à tous les doigts, les "
		"cheveux argentés relevés, une robe de soie sombre, polissant un talisman serti de corail et de perle.",
		"un petit étal-vitrine drapé de velours bordeaux, des bijoux de corail et de perle sur du tissu sombre, une "
		"balance de précision, une loupe, deux lanternes à verre doré.", f=True)),
	"changeur_humain_m_marche_du_dome01": ("Changeur du Conseil", _p(
		"Un humain sec et sévère d'une soixantaine d'années, le visage maigre et rasé, une robe grise stricte, des "
		"lunettes à fine monture, un registre ouvert devant lui.",
		"un comptoir de pierre à grille de bronze, des piles de pièces de cuivre, d'argent et d'or, une balance, un "
		"coffre de fer ouvert, un mur de pierre grise sobre au fond.")),
	"courtiere_hobbit_f_marche_du_dome01": ("Courtière (place de marché animée)", _p(
		"Une hobbit vive et ronde d'une trentaine d'années, de petite taille, les cheveux bouclés, un gilet rayé coloré, "
		"un carnet dans chaque main, les yeux brillants, penchée vers le spectateur comme pour conclure un marché.",
		"la place du marché, des bannières de tissu colorées sans motif, une foule floue et animée, un escalier de pierre "
		"claire qui monte vers de grandes façades à gradins.", f=True)),
	"cristalliere_elfe_f_marche_du_dome01": ("Cristallière (stand de la Guilde)", _p(
		"Une elfe d'une quarantaine d'années aux oreilles longues et pointues, les mains fines gantées, un monocle de "
		"cristal à l'œil, une tunique grise sobre, faisant tourner un éclat de cristal de mana bleu sous une loupe.",
		"un petit stand sous un dais de toile sombre : des cristaux bleus, verts et rouges disposés sur un drap noir, "
		"une lampe à abat-jour étroit, un mur de pierre noire derrière elle.", f=True)),
	"maitre_de_seance_humain_m_conseil_de_mu01": ("Maître de séance du Conseil", _p(
		"Un humain grave d'une cinquantaine d'années, les cheveux gris coupés court, une longue robe grise de "
		"magistrat, un bâton de bois clair, une expression calme et sévère.",
		"le haut d'un immense escalier de pierre claire d'un édifice à gradins, de lourdes colonnes, des gardes en "
		"tabard gris immobiles et flous, une lumière dorée tombant d'en haut.")),
	"maitre_cristallier_elfe_m_siege_enmebulugga01": ("Maître cristallier (très vieil elfe)", _p(
		"Un très vieil elfe aux oreilles longues et pointues, aux cheveux blancs et au regard doux, une robe or pâle, "
		"une loupe de cristal sur les genoux.",
		"une salle voûtée dorée, de hautes étagères de cristaux de toutes les couleurs, une table de taille en pierre "
		"au centre, des lampes de laiton.")),
	"fondeur_ogre_m_siege_enmebulugga01": ("Fondeur ogre", _p(
		f"{OGRE}, barbu, couvert de suie, un tablier de cuir taché de dix coulées de couleurs "
		"différentes, tenant des pinces où rougeoie un cristal.",
		"une salle de fours ronds de brique, des braises, des tuyaux de cuivre, des moules et des pinces accrochés au "
		"mur, une lueur orange.")),
	"accordeuse_humain_f_siege_enmebulugga01": ("Accordeuse (écoute les cristaux)", _p(
		"Une jeune humaine discrète d'une vingtaine d'années, les yeux mi-clos, les cheveux bruns noués, une tunique "
		"claire, un cristal tenu contre l'oreille comme pour l'écouter.",
		"un atelier calme aux murs de pierre claire, des rangées de petits cristaux suspendus à des fils fins devant "
		"elle, une lumière douce et diffuse.", f=True)),
	"gardienne_du_corail_humain_f_salle_des_harmoniques01": ("Gardienne du corail vivant", _p(
		"Une humaine mûre d'une cinquantaine d'années, le regard dur, les cheveux gris coupés court, une robe de lin "
		"sombre, une posture protectrice, une main posée sur le rebord d'un bassin.",
		"une salle ronde sans fenêtre, des bassins de pierre emplis d'une eau noire où luit un corail pâle jaune-blanc, "
		"des torches de laiton aux murs.", f=True)),
	"veilleuse_elfe_f_temple_de_tangaroa01": ("Veilleuse du temple de Tangaroa", _p(
		"Une elfe aux oreilles longues et pointues, aux cheveux ternes et secs comme des algues séchées, une robe "
		"bleu-gris, assise entre deux bassins de pierre, trempant ses doigts dans l'un d'eux.",
		"le parvis d'un petit temple de pierre sombre : deux bassins de pierre, un porche bas, de petites offrandes de "
		"sel, de coquillages et de corail posées sur les marches, des lanternes bleutées.", f=True)),
	"armurier_nain_m_forge_de_resonance01": ("Armurier nain de la Forge de résonance", _p(
		"Un nain large et solide d'une soixantaine d'années, la barbe grise nattée, un tablier de cuir roussi, les bras "
		"croisés, jaugeant le spectateur du regard.",
		"une forge de pierre : une enclume, des braises rougeoyantes, des épées et des armures sans couleur "
		"accrochées au mur en attente d'un cristal, un soufflet.")),
	"artificier_hobbit_m_atelier_d_artefacts01": ("Artificier hobbit des Architectes", _p(
		"Un hobbit de petite taille d'une quarantaine d'années, les cheveux en bataille, un tablier taché d'huile, des "
		"clés de laiton dans toutes les poches, levant les yeux d'un mécanisme ouvert.",
		"un atelier encombré : des anneaux d'ancrage, des engrenages, des lanternes éteintes, des étagères d'outils, "
		"une lampe bleue posée sur l'établi.")),
}
# Portrait supplémentaire (hors lot du marché) : Ngaio, jardinière hobbit des Jardins de Mu.
ENTREES["jardiniere_hobbit_f_jardins_de_mu01"] = ("Ngaio, jardinière hobbit des Jardins de Mu", _p(
	"Une hobbit, toute petite adulte aux pieds nus, d'âge mûr, fluette et calme, les mains noires de terre, "
	"agenouillée entre deux rangs de fougères d'eau, un doigt sur les lèvres comme pour demander le silence ; tunique "
	"de toile vert d'eau, foulard noué, panier tressé à côté d'elle.",
	"des rangs d'algues et de fougères d'eau sur des cadres de corail mort, une lumière douce qui devient verte entre "
	"les feuilles, au fond une allée de pierre claire et des façades de corail.", f=True))
# Boucher ogre de la boucherie des Failles (dev/gen_boucherie_de_mu.py).
ENTREES["boucher_ogre_m_boucherie_des_failles01"] = ("Boucher ogre de la boucherie des Failles", _p(
	f"{OGRE}, d'une quarantaine d'années, massif, le crâne rasé, un tablier de cuir raide de sel sur une tunique "
	"sombre, les avant-bras puissants, essuyant un couperet de pierre noire avec un chiffon.",
	"une échoppe de boucher en pierre claire : des quartiers de chair pâle et des peaux marbrées de murène pendus à "
	"des crochets de corail, un billot de bois noir, des seaux d'eau salée, des lanternes chaudes."))
# Lectrice du siège d'Uanna (dev/gen_siege_d_uanna.py).
ENTREES["lectrice_naine_f_siege_d_uanna01"] = ("Lectrice naine du siège d'Uanna", _p(
	"Une naine trapue d'une soixantaine d'années, le visage large et paisible, les cheveux blancs nattés très serré "
	"autour de la tête, une robe ample d'un blanc irisé, assise derrière une table basse, une main posée à plat sur "
	"un registre fermé d'un fermoir de corail rose.",
	"une antichambre haute et nue de pierre pâle, les murs couverts de grands cercles gravés qui se recoupent, "
	"certains barrés d'un trait ; une lumière blanche irisée comme l'intérieur d'un coquillage tombe d'une fente du "
	"plafond ; une lampe de laiton sur la table ; au fond, une haute porte de pierre close.", f=True))
# Monstre (1:1, fond uni → détourage) : le baku avait verdi au détourage sur fond magenta ; fond BLEU cette fois,
# et consigne explicite de ne pas teinter la créature avec la couleur du fond.
MONSTRES_GEN = {
	"baku_transparent": ("Baku (monstre à détourer)", (
		"Réalise l'image d'un Baku (une seule créature, isolée) : chimère trapue au corps d'ours au pelage brun sombre, "
		"trompe d'éléphant, défenses courtes, pattes rayées de tigre, petits yeux doux et somnolents. La créature occupe "
		"environ 80 % de l'image, entière, sans membre coupé par le cadre, en vue de trois-quarts. Fond parfaitement uni "
		"et plat, bleu vif pur, sans dégradé, sans décor, sans sol visible, sans ombre portée, sans halo, sans reflet "
		"ni lumière colorée du fond sur la créature : elle ne doit contenir aucune touche de cette couleur ni de vert, "
		"et son pelage, sa trompe et ses pattes gardent leurs couleurs naturelles, brunes, grises et orangées. "
		+ STYLE_LIEU)),
}
# Lieux (towns/) : même mécanique, même sauvegarde des anciennes versions.
LIEUX = {
	"conseil_et_templiers_de_mu01": ("Le Conseil et les Templiers de Mu", (
		"Réalise l'image du Conseil et des Templiers de Mu, vue de l'extérieur, en format paysage large 16:9. Un "
		"immense édifice de pierre claire à gradins, aux hautes marches, aux lourdes colonnes sobres, aux salles "
		"d'assemblée ouvertes sur de larges galeries ; un grand escalier central grave et nu ; au sommet, un emblème "
		"de soleil doré sculpté. Le ciel au-dessus est une voûte lumineuse d'un blanc doré, sans soleil visible ni "
		"nuage, qui baigne la place d'une lumière chaude et douce ; dans ce ciel flottent des animaux marins, un banc de "
		"poissons, une raie, des méduses, une baleine lointaine, en silhouettes douces, qui font comprendre que la cité "
		"est sous l'eau. Quelques gardes templiers en tabard gris se "
		"tiennent immobiles aux marches, des magistrats en robe grise montent et descendent : des ogres, des nains, "
		"des hobbits, des elfes et des humains vaquent à leur occupation, en proportions égales ; les ogres ont un "
		"teint de peau humain, jamais vert ni gris. Aucune croix ni symbole religieux : leurs tabards portent un "
		"emblème de tour et de flamme. " + ABRI + " " + STYLE_LIEU)),
	"temple_de_tangaroa_de_mu01": ("Le temple de Tangaroa", (
		"Réalise l'image du temple de Tangaroa de Mu, vue de l'extérieur, en format paysage large 16:9. Le plus petit "
		"des grands temples de la cité, à l'écart du centre, dans un coin calme : un sobre temple de pierre sombre aux "
		"gradins bas, aux murs gravés de spirales et de vagues, à la porte basse en arc. Devant la porte, sur un parvis "
		"dallé, deux bassins de pierre : l'un pour les morts, l'autre pour les offrandes à la mer ; sur leurs bords, de "
		"petites offrandes de sel, de coquillages et de corail. Le ciel au-dessus est une voûte lumineuse d'un blanc "
		"doré, sans soleil visible ni nuage ; dans ce ciel flottent des animaux marins, un banc de poissons, une raie, "
		"des méduses, une baleine lointaine, en silhouettes douces, qui font comprendre que la cité est sous l'eau. "
		"Aucun personnage. " + ABRI + " " + STYLE_LIEU)),
	"siege_d_enmebulugga_de_mu01": ("Le siège d'Enmebulugga et la Guilde des Cristalliers", (
		"Réalise l'image du siège d'Enmebulugga de Mu, vue de l'intérieur, en format paysage large 16:9. Un grand "
		"temple à coupole de pierre claire et d'or pâle, devenu l'atelier de la Guilde des Cristalliers : des fours "
		"ronds de brique où rougeoie le feu, des tables de taille en pierre, des vasques d'eau noire, des cristaux de "
		"mana bleus, verts, rouges et blancs luisant sous des loupes. Des cristalliers en tablier travaillent à leurs "
		"tables. Une longue arcade ouverte sur un côté donne sur une cour de pierre claire bordée de bassins de corail, "
		"sous un ciel lumineux d'un blanc doré, sans soleil visible ni nuage ; dans ce ciel flottent des animaux marins, "
		"un banc de poissons, une raie, des méduses, en silhouettes douces, qui font comprendre que la cité est sous "
		"l'eau. " + ABRI + " " + STYLE_LIEU)),
	"forge_de_resonance_de_mu01": ("La forge de résonance", (
		"Réalise l'image de la forge de résonance de Mu, vue de l'intérieur, en format paysage large 16:9. Une forge "
		"de pierre claire et de brique où l'on chauffe des armes et des armures sans couleur en attendant qu'un cristal "
		"leur donne leurs propriétés : une grande enclume au centre, un foyer rougeoyant à l'odeur de corail chauffé, "
		"un soufflet, des pinces et des marteaux, des épées, des boucliers et des armures grises accrochés aux murs. "
		"Un large portail en arc, ouvert au fond de l'atelier, donne sur une rue de la cité aux façades de pierre et de "
		"corail, sous un ciel lumineux d'un blanc doré, sans soleil visible ni nuage ; dans ce ciel flottent des "
		"animaux marins, un banc de poissons, une raie, des méduses, en silhouettes douces, qui font comprendre que la "
		"cité est sous l'eau. Un forgeron et un apprenti travaillent au foyer : un nain et un humain, sans autre foule. "
		+ ABRI + " " + STYLE_LIEU)),
	"boucherie_des_failles_de_mu01": ("La boucherie des Failles", (
		"Réalise l'image de la boucherie des Failles de Mu, vue de l'intérieur, en format paysage large 16:9. Une "
		"échoppe de boucher en pierre claire au fond d'un marché : des quartiers de chair pâle et des peaux marbrées de "
		"grandes murènes pendus à des crochets de corail, un épais billot de bois noir marqué de coups, des couperets "
		"et des crochets accrochés au mur, des seaux d'eau salée, des tonneaux de sel, des lanternes chaudes. Une large "
		"arcade ouverte au fond donne sur l'allée du marché, ses étals et ses auvents de toile pâle, sous un ciel "
		"lumineux d'un blanc doré, sans soleil visible ni nuage ; dans ce ciel flottent des animaux marins, un banc de "
		"poissons, une raie, des méduses, en silhouettes douces, qui font comprendre que la cité est sous l'eau. Un "
		"boucher et une cliente : un ogre au teint de peau humain, jamais vert, au billot, et une hobbit, sans autre "
		"foule. " + ABRI + " " + STYLE_LIEU)),
	# Comptoir de la courtière Aroha (dev/gen_comptoir_d_aroha.py) : image provisoire = celle du marché.
	"comptoir_d_aroha_de_mu01": ("Le comptoir d'Aroha", (
		"Réalise l'image du comptoir d'une courtière au marché du Dôme de Mu, vue de l'intérieur, en format paysage "
		"large 16:9. Un renfoncement de pierre claire sous un auvent de toile pâle, encombré de caisses ficelées et de "
		"paquets étiquetés, une balance de laiton sur un comptoir, deux carnets ouverts, une étagère où attendent "
		"quelques pièces rares : un outil de laiton, une plaque gravée, un éclat de cristal sous cloche. Une arcade "
		"ouverte au fond donne sur l'allée du marché, ses étals et ses auvents, sous un ciel lumineux d'un blanc doré, "
		"sans soleil visible ni nuage ; dans ce ciel flottent des animaux marins, un banc de poissons, une raie, des "
		"méduses, en silhouettes douces, qui font comprendre que la cité est sous l'eau. Une courtière hobbit, un "
		"carnet à chaque main, et un client nain, sans autre foule. " + ABRI + " " + STYLE_LIEU)),
	# Étals du marché du Dôme (dev/gen_etals_du_dome.py) : image provisoire = celle du marché.
	"etal_de_ngaio_de_mu01": ("L'étal de Ngaio", (
		"Réalise l'image de l'étal d'une jardinière au marché du Dôme de Mu, vue de l'intérieur, en format paysage large 16:9. "
		"Un étal bas contre un pilier de pierre claire, des bacs d'eau où trempent des algues, des fougères d'eau en "
		"bottes, des légumes encore mouillés posés sur des claies de corail mort. Une arcade "
		"ouverte au fond donne sur l'allée du marché, ses étals et ses auvents, sous un ciel lumineux d'un blanc doré, "
		"sans soleil visible ni nuage ; dans ce ciel flottent des animaux marins, un banc de poissons, une raie, des "
		"méduses, en silhouettes douces, qui font comprendre que la cité est sous l'eau. Une jardinière naine aux mains vertes et un client humain, sans autre foule. " + ABRI + " " + STYLE_LIEU)),
	"flacons_de_mareikura_de_mu01": ("Les flacons de Mareikura", (
		"Réalise l'image de l'alcôve d'une herboriste au marché du Dôme de Mu, vue de l'intérieur, en format paysage large 16:9. "
		"Une alcôve tendue de toile sombre, des rangées de flacons bouchés de cire, des bouquets d'herbes d'eau qui "
		"sèchent à l'envers, un mortier de pierre sur un tabouret. Une arcade "
		"ouverte au fond donne sur l'allée du marché, ses étals et ses auvents, sous un ciel lumineux d'un blanc doré, "
		"sans soleil visible ni nuage ; dans ce ciel flottent des animaux marins, un banc de poissons, une raie, des "
		"méduses, en silhouettes douces, qui font comprendre que la cité est sous l'eau. Une vieille herboriste humaine à l'œil laiteux et une cliente elfe, sans autre foule. " + ABRI + " " + STYLE_LIEU)),
	"ecrin_de_pania_de_mu01": ("L'écrin de Pania", (
		"Réalise l'image de l'écrin d'une bijoutière au marché du Dôme de Mu, vue de l'intérieur, en format paysage large 16:9. "
		"Un comptoir de nacre sous une lampe basse, des talismans pendus à des fils de soie, des coraux sertis sous "
		"verre, un établi minuscule, des pinces fines. Une arcade "
		"ouverte au fond donne sur l'allée du marché, ses étals et ses auvents, sous un ciel lumineux d'un blanc doré, "
		"sans soleil visible ni nuage ; dans ce ciel flottent des animaux marins, un banc de poissons, une raie, des "
		"méduses, en silhouettes douces, qui font comprendre que la cité est sous l'eau. Une bijoutière elfe, une loupe à l'œil, et un client hobbit, sans autre foule. " + ABRI + " " + STYLE_LIEU)),
}
TOUT = {**ENTREES, **LIEUX, **MONSTRES_GEN}
DOSSIER_DE = {b: (magasins.DOSSIER_TOWNS if b in LIEUX else DOSSIER_MONSTRES if b in MONSTRES_GEN else CIBLE) for b in TOUT}
assert all(p.startswith("Réalise l'image") for _, p in TOUT.values())


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump({b: {"titre": t, "prompt": p} for b, (t, p) in TOUT.items()}, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Portraits de Mu — {len(TOUT)} prompts (Gemini, lot)", ""]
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
	print(f"{len(rest)}/{len(TOUT)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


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
		brute = None
		if cle in MONSTRES_GEN:  # image brute gardée ; détourage après la sauvegarde de l'ancienne version
			os.makedirs(BRUTES, exist_ok=True)
			brute = os.path.join(BRUTES, cle + (".jpg" if "jpeg" in part["inlineData"].get("mimeType", "") else ".png"))
			with open(brute, "wb") as f:
				f.write(octets)
		if os.path.exists(cible):  # jamais d'écrasement : l'ancienne version est gardée
			n = 1
			while os.path.exists(os.path.join(ANCIENNES, f"{cle}_v{n}.webp")):
				n += 1
			shutil.move(cible, os.path.join(ANCIENNES, f"{cle}_v{n}.webp"))
		if brute:
			detourer(brute, cible)
		else:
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
			r = magasins.requete_gemini(TOUT[b][1])
			if b in MONSTRES_GEN:
				r["generationConfig"]["imageConfig"]["aspectRatio"] = "1:1"  # prompts_images § 0.3 : monstre carré
			f.write(json.dumps({"key": b, "request": r}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-mu-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_mu.py preparer|compter|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
