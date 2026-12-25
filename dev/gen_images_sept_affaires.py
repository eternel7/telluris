#!/usr/bin/env python
# dev/gen_images_sept_affaires.py
# Images des sept affaires de Rome (dev/gen_sept_affaires_de_rome.py), en LOT Gemini (CLAUDE.md règle 22) : 31 portraits,
# 7 lieux, 2 illustrations de réplique. Lot, suivi et conversion WebP : dev/gen_images_curiosites.py.
#
#   python dev/gen_images_sept_affaires.py preparer|compter|avancer   (avancer = PAYANT, accord de l'Auteur d'abord ; à rejouer)

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_curiosites as lot  # noqa: E402

TOWNS, PNJ_DIR = lot.cur.TOWNS, lot.cur.PNJ_DIR
P = lot._portrait
ROME = "une grande cité antique et médiévale de marbre clair et de brique, en parfait état, sous une lumière d'été"

# Décors, partagés par les portraits d'un même lieu
CHANTIER = ("un chantier de sculpture sur une colline de palais, un pied de marbre colossal sur un socle, des échafaudages de bois, "
			"des guirlandes de laurier, une tête de statue sous une bâche, flous à l'arrière-plan")
QUAI = "un entrepôt à grain au bord d'un fleuve, sacs de toile empilés jusqu'aux poutres, balance de bronze, chats endormis, flous à l'arrière-plan"
RUELLE = "une ruelle populaire en brique ocre, une fontaine de pierre à tête de lion dont la gueule est sèche, linge tendu, seaux alignés, flous à l'arrière-plan"
# Sans fontaine : le modèle y fait toujours couler l'eau, or elle est à sec (reprise du 25/12/2026).
RUELLE_SECHE = "une ruelle populaire en brique ocre, volets de bois, linge raide tendu d'un mur à l'autre, file de seaux de bois vides posés sur le pavé sec, sans fontaine ni eau, flous à l'arrière-plan"
BANQUET = "une salle de banquet somptueuse aux colonnes de marbre, lits de table, pétales au sol, plats d'argent, lampes nombreuses, flous à l'arrière-plan"
LAMPES = "une grande maison la nuit, couloir à plusieurs portes, chacune sous une lampe de verre d'une couleur différente, musiciens flous à l'arrière-plan"
CURIE = "une salle de conseil en marbre, trois rangées de sièges vides garnis de coussins, une table couverte de dossiers, rais de lumière poussiéreux"
GRAVEUR = "un atelier de graveur sur pierre, plaques de marbre appuyées au mur, vierges ou tournées de dos, échafaudage de bois couché, poussière blanche"
AUBERGE = "la salle d'une auberge ancienne à sept tables de bois sombre, tonneaux, cruches, lampes à huile, clients flous à l'arrière-plan"
AUBERGE_NUE = "la salle d'une auberge antique à sept tables de bois sombre, murs de pierre entièrement nus, sans enseigne, sans panneau ni plaque, amphores et cruches de terre, lampes à huile, clients flous à l'arrière-plan"
HUMAIN = "un visage entièrement humain (nez, bouche et peau humains, sans museau, sans moustaches de chat ni fourrure sur le visage)"
BIBLIO = "une bibliothèque antique aux hautes niches pleines de rouleaux, longue table de bois, lumière de fin de jour"
SOUS_SOL = "les souterrains de brique d'un immense amphithéâtre, grilles de fer, torches, paille au sol"

PORTRAITS = {
	"livilla_felin_f": ("Livilla, aubergiste (Féline)", "Une femme de cinquante ans au visage de femme ordinaire : peau claire et lisse au teint rosé, nez droit, lèvres roses, joues nues, quelques rides au coin des yeux, sourcils bruns. "
		"Cheveux bruns aux tempes grises, noués en chignon lâche, d'où sortent deux petites oreilles de chat brunes, seul trait animal de son visage ; yeux ambrés ; mains de femme à la peau nue ; "
		"une fine queue de chat brune dépasse derrière sa jupe. Robe de laine rouille et tablier ; elle essuie un gobelet de terre, l'air attentif.", AUBERGE_NUE),
	"caecilia_hobbit_f": ("Cæcilia, mère inquiète (hobbit)", "Une hobbit de toute petite taille d'adulte, la cinquantaine, digne, voile gris perle sur des cheveux argentés, robe fine et "
		"sobre, un seul bijou ; assise devant deux couverts, les mains posées de part et d'autre d'un bol de soupe intact.", AUBERGE_NUE),
	"anicius_humain_m": ("Anicius, aristocrate (humain)", "Un humain d'une cinquantaine d'années, menton levé, cheveux poivre et sel ramenés en avant, toge pourpre un peu élimée à l'ourlet, "
		"un doigt nu à la place d'une bague ; il se tient comme une statue sur un socle, un bras à demi levé.", CHANTIER),
	"decimus_ogre_m": ("Decimus, vétéran du rempart (ogre)", "Un vieil ogre bien plus grand et massif qu'un humain, au teint de peau humain hâlé, jamais vert, sans cornes, à qui il ne reste qu'un œil : "
		"l'œil gauche est ouvert, le droit est couvert d'un bandeau de cuir noir noué autour du crâne, une vieille cicatrice en dépasse, barbe blanche rase, vieux manteau de garde rapiécé ; assis contre un socle, un clou de fer à la main.", CHANTIER),
	"paccia_nain_f": ("Paccia, sculptrice (naine)", "Une naine trapue sans barbe, visage lisse et large, la quarantaine, bras puissants, cheveux noirs sous un foulard, entièrement poudrée de "
		"poussière de marbre blanc ; maillet dans une main, ciseau dans l'autre, sourcil levé.", CHANTIER),
	"mucia_hobbit_f": ("Mucia, intendante (hobbit)", "Une hobbit de toute petite taille d'adulte, la quarantaine, chignon très serré, robe brune impeccable, un trousseau de clés à la ceinture, un "
		"boulier de bois serré sous le bras, le regard qui compte.", CHANTIER),
	"eutrope_elfe_m": ("Eutrope, historien (elfe)", "Un elfe voûté aux longues oreilles pointues, cheveux blonds pâles mal attachés, manteau usé à doublure décousue, doigts tachés d'encre et de colle ; "
		"il couvre de sa manche un parchemin peint étalé devant lui.", BIBLIO),
	"rabirius_nain_m": ("Rabirius, négociant en grain (nain)", "Un nain corpulent, barbe noire huilée et tressée d'anneaux d'or, lourd manteau de fourrure malgré la chaleur, le front moite ; il laisse "
		"couler une poignée de grain entre ses doigts bagués.", QUAI),
	"fausta_ogre_f": ("Fausta, débardeuse (ogresse)", "Une ogresse bien plus grande et massive qu'une humaine, au teint de peau humain, jamais vert, sans cornes, la trentaine, bras nus et musclés blanchis de "
		"farine, cheveux roux noués, corsage de toile ; un sac sur l'épaule, une barre de fer passée dans la ceinture.", QUAI),
	"vibius_hobbit_m": ("Vibius, ancien comptable (hobbit)", "Un vieux hobbit de toute petite taille d'adulte, chauve sur le dessus, cernes profonds, tunique grise soigneusement reprisée ; il serre contre lui "
		"un gros cahier fermé et pointe un doigt vers des sacs, comme s'il comptait.", QUAI),
	"jordan_felin_m": ("Jordan Pierleoni, noble (Félin)", f"Un Félin d'une trentaine d'années : un homme au corps humain et à {HUMAIN}, avec seulement deux oreilles de chat noires dans des cheveux noirs, une queue de chat noire et des yeux verts aux pupilles fendues ; fine moustache d'homme bien taillée, pourpoint vert brodé, élégant et un peu "
		"voyant ; il tient une longue ficelle couverte de nœuds.", QUAI),
	"nonia_humain_f": ("Nonia, boulangère (humaine)", "Une humaine d'une quarantaine d'années, solide, peau mate, avant-bras blancs de farine, cheveux noirs sous un linge, robe simple ; un grand panier de miches "
		"rondes à chaque coude, l'air pressé et doux.", RUELLE),
	"matius_elfe_m": ("Matius, cuisinier renvoyé (elfe)", "Un elfe mince aux longues oreilles pointues, cheveux châtains sous un bonnet, tablier très taché, grande cuillère de bois passée à la ceinture ; il remplit un "
		"bol au-dessus d'un chaudron fumant posé dans la rue.", RUELLE_SECHE),
	"rufilla_oni_f": ("Rufilla, sergente des vigiles (Oni)", "Une Oni à la peau rouge brique, deux courtes cornes sombres au front, carrure athlétique d'humaine, visage calme et doux sans rien de démoniaque, la "
		"trentaine, cheveux noirs courts, cuir épais noirci de suie ; hache à crochet dans le dos, un seau de bois vide dans chaque main.", RUELLE_SECHE),
	"aurelia_ogre_f": ("Aurelia, porteuse d'eau (ogresse)", "Une ogresse bien plus grande et massive qu'une humaine, au teint de peau humain, jamais vert, sans cornes, la cinquantaine, larges épaules, tresse grise, "
		"robe bleue délavée ; un joug de bois sur la nuque et deux seaux vides, le regard direct.", RUELLE_SECHE),
	"cocceius_nain_m": ("Cocceius, maître maçon (nain)", "Un nain large et court, barbe grise pleine de poussière de mortier, mains énormes, tunique de travail ; accroupi, la paume à plat sur une grande dalle de rue, la "
		"tête penchée comme s'il l'écoutait.", RUELLE),
	"apicius_ogre_m": ("Apicius, amphitryon (ogre)", "Un ogre immense et opulent, au teint de peau humain, jamais vert, sans cornes, visage soigné, cheveux bouclés parfumés, robe de soie safran, bagues à chaque doigt ; il tient "
		"très délicatement une minuscule cuillère d'argent près de ses lèvres, les yeux mi-clos.", BANQUET),
	"chreste_nain_f": ("Chreste, goûteuse (naine)", "Une naine sans barbe, visage lisse et pâle, la trentaine, tunique blanche de service, une grosse clé de bronze pendue au cou ; assise contre un mur, une coupelle vide sur les "
		"genoux, les mains à plat, parfaitement immobile.", BANQUET),
	"volumnia_humain_f": ("Volumnia, édile (humaine)", "Une humaine d'une quarantaine d'années, peau brune, robe de fête bleu nuit, guirlande de fleurs qui cache à demi un insigne de bronze ; elle repousse une assiette du bout des "
		"doigts, le regard ailleurs.", BANQUET),
	"thais_elfe_f": ("Thaïs, hôtesse (elfe)", "Une elfe d'âge mûr aux longues oreilles pointues, cheveux noirs relevés, robe sombre, élégante et couvrante, à manches longues ; elle baisse la mèche d'une lampe de verre bleu, la moitié du "
		"visage dans l'ombre, l'air attentif.", LAMPES),
	"lucius_hobbit_m": ("Lucius, jeune aristocrate (hobbit)", "Un jeune hobbit adulte de vingt-six ans, de toute petite taille mais aux proportions d'adulte, peau brune et lisse, visage long et fin aux pommettes hautes, cheveux noirs très courts et lissés, "
		"sourcils droits, légères cernes, menton rasé ; visage original qui ne ressemble à aucun acteur ni personnage connu ; élégante tunique romaine de lin blanc à bande pourpre, froissée ; assis au bord d'un lit étroit, la main fermée sur un anneau.", "une petite chambre antique presque nue, murs d'enduit lisses et vides sans aucun objet moderne, éclairée par une lucarne et une lampe à huile de terre cuite, une porte entrouverte sur un couloir aux lampes colorées"),
	"syra_ogre_f": ("Syra, servante (ogresse)", "Une ogresse d'une trentaine d'années, bien plus grande et massive qu'une humaine, au teint de peau humain, jamais vert, sans cornes, tresse brune, robe de service simple et couvrante, à manches "
		"longues ; elle porte à bout de bras un plateau de verres pleins dont aucun ne penche, le visage fermé.", LAMPES),
	"prisca_humain_f": ("Prisca, apprentie graveuse (humaine)", "Une jeune humaine de vingt-deux ans, doigts gris de poussière, cheveux blonds coupés court, tablier de cuir trop grand pour elle ; assise par terre, un petit ciseau dans la main, "
		"les yeux secs et fatigués.", GRAVEUR),
	"vitalis_nain_m": ("Vitalis, marbrier (nain)", "Un nain bien mis, barbe rousse peignée avec soin, tunique propre, mains de marbrier ; il aligne des ciseaux par taille sur un établi qui n'est pas le sien, et ne regarde pas l'échafaudage couché.", GRAVEUR),
	"naso_hobbit_m": ("Naso, crieur public (hobbit)", "Un hobbit de toute petite taille d'adulte, torse de tonneau, joues rouges, moustache en croc, tunique jaune et chapeau à plume ; une cloche de bronze à la main, la bouche déjà ouverte.", CURIE),
	"sciarra_elfe_m": ("Sciarra Colonna, noble (elfe)", "Un elfe hautain aux longues oreilles pointues, cheveux noirs tirés en arrière, habit noir et argent ; debout à côté d'un siège de marbre, deux doigts sur le coussin, comme s'il en vérifiait la "
		"poussière.", CURIE),
	"frontin_elfe_m": ("Frontin, curateur des eaux (elfe)", "Un elfe âgé aux longues oreilles pointues, rides fines, cheveux blancs, robe de fonctionnaire bleu passé ; presque caché derrière deux piles de dossiers, il tient une plume et regarde un "
		"marteau encore emballé.", CURIE),
	"cethegus_humain_m": ("Cethegus, sénateur (humain)", "Un humain replet de soixante ans, toge blanche à bande pourpre, sandales ôtées, affalé sur un siège de marbre, les pieds sur le coussin d'à côté ; un œil ouvert, l'autre fermé.", CURIE),
	"galien_humain_m": ("Galien, médecin (humain)", "Un humain d'une quarantaine d'années, barbe brune courte, manches retroussées, tablier de lin propre, un peu de poussière de brique dans les cheveux ; il range des aiguilles par taille dans un étui, le "
		"regard précis.", "une infirmerie voûtée de brique sous un amphithéâtre, lits de bois, bassines de cuivre, un soupirail d'où tombe la lumière"),
	"crixus_elfe_m": ("Crixus, gladiateur (elfe)", "Un elfe grand et musclé aux longues oreilles pointues, la trentaine, cheveux roux coupés ras, bras droit couvert d'une manche de plaques de bronze, tunique courte, une moitié de miche de pain dans la "
		"main gauche ; mâchoire serrée, il barre un couloir.", SOUS_SOL),
	"batiatus_humain_m": ("Batiatus, maître de troupe (humain)", "Un humain d'une cinquantaine d'années, parfumé et souriant, dents très blanches, robe rouge à galons dorés, un éventail à demi ouvert dans la main, un registre rouge à fermoir de cuivre "
		"sous le coude.", "une loge d'amphithéâtre tendue de soie, coussins, balustrade de marbre, au loin le sable clair de l'arène et des gradins pleins"),
}


def _lieu(quoi, *phrases, foule=True):
	return (f"Réalise l'image {quoi}, format paysage large 16:9, dans {ROME}. " + " ".join(phrases) + " "
			+ ((lot.FOULE + " ") if foule else "") + "Pas de texte visible. Aucune croix, aucun symbole religieux. " + lot.STYLE)


LIEUX = {
	"chantier_du_triomphe01.webp": ("Le chantier du triomphe", _lieu("d'un chantier de statue colossale sur la colline des palais",
		"La statue n'existe pas encore : aucun corps, aucune silhouette debout. Un seul pied de marbre blanc, haut comme une porte et coupé net à la cheville, repose sur un immense socle, et au-dessus il n'y a que le ciel ; plus loin, au sol, "
		"une tête de statue attend sous une bâche. Les guirlandes de laurier et les tentures pourpres sont déjà accrochées à des échafaudages "
		"inachevés. Au bas du socle, des rangées de petits bâtons gravés au clou, comme un compte de jours. Des ouvriers taillent la pierre, un contremaître attend, un porteur s'assoit sur un bloc. À l'horizon, des toits et des "
		"collines vertes, sans mer. " "Les quelques Oni sont des personnes au corps et au visage humains ordinaires, calmes et habillées, à la peau à peine rougeâtre, avec deux petites cornes sur le front : jamais des démons.")),
	"quai_aux_grains_de_ripa01.webp": ("Le quai aux grains", _lieu("d'un quai et d'un entrepôt à grain au bord du fleuve",
		"Une grande halle ouverte sur l'eau, des sacs de toile empilés jusqu'aux poutres, une balance de bronze dont un plateau penche à vide, trois chats très gros couchés sur les sacs. Au sol, une trappe de fer barrée. Dehors, des "
		"barges et des charrettes lourdement chargées ; au loin, des gens font la queue, un panier vide au bras. Les elfes ont une peau humaine claire ou brune, jamais verte ; "
		"personne n'a la peau verte. " "Les quelques Oni sont des personnes au corps et au visage humains ordinaires, calmes et habillées, à la peau à peine rougeâtre, avec deux petites cornes sur le front : jamais des démons.")),
	"ruelle_des_porteuses_d_eau01.webp": ("La ruelle des Porteuses-d'Eau", _lieu("d'une ruelle populaire et pauvre, étroite et vivante",
		"Hautes maisons de brique ocre, volets de bois, linge raide tendu d'un mur à l'autre. Au centre, une fontaine de pierre à tête de lion, tarie : gueule vide, sans robinet ni tuyau, vasque sèche et fendue, pleine de poussière, pas une goutte d'eau. "
		"Devant elle, une longue file de seaux de bois cerclés et de cruches de terre cuite, tous vides, posés tout seuls, sans personne ; aucun récipient de plastique ni de métal moderne. "
		"Au fond, une grande dalle au milieu du pavé, un chaudron qui fume, des enfants avec des bols. " "Les quelques Oni sont des personnes au corps et au visage humains ordinaires, calmes et habillées, à la peau à peine rougeâtre, avec deux petites cornes sur le front : jamais des démons.")),
	"salle_du_grand_banquet01.webp": ("La salle du grand banquet", _lieu("d'un banquet d'une richesse excessive, la nuit, dans un palais",
		"Hautes colonnes de marbre, lits de table, montagnes de fruits et de viandes, un paon rôti dressé avec toutes ses plumes, pétales jusqu'aux chevilles, fontaine de vin. Des serviteurs emportent des plats à peine entamés. "
		"Contre un mur, à l'écart, quatre serviteurs en tunique blanche sont assis devant des coupelles et attendent. Les convives, élégamment et entièrement vêtus, rient.")),
	"maison_des_lampes_de_suburre01.webp": ("La maison des lampes", _lieu("de la grande salle d'une maison de réception, la nuit, dans un quartier populaire",
		"Pièce feutrée aux tentures sombres, petites tables où l'on cause à voix basse, joueurs de lyre et de flûte sur une estrade. Autour, un couloir et une galerie à l'étage, avec des portes fermées, chacune sous une lampe de verre d'une "
		"couleur différente : verte, bleue, rouge, blanche, jaune. À l'étage, une seule porte n'a pas de lampe. Tous sont des adultes entièrement et élégamment vêtus ; un homme écoute, un autre note dans un carnet.")),
	"curie_du_senat01.webp": ("La Curie", _lieu("d'une salle de conseil presque vide, vaste et silencieuse",
		"Murs de marbre, trois rangs de sièges garnis de coussins, une fine poussière partout sauf sur deux ou trois places. Au milieu, une table plie sous les piles de dossiers liés de cordons. Par la grande porte de bronze entrouverte, "
		"on voit la lumière du dehors et des silhouettes de toutes tailles qui attendent sur les marches. Dans la salle, un minuscule greffier hobbit écrit sur un tabouret trop haut.", foule=False)),
	"atelier_de_filocalus01.webp": ("L'atelier du graveur", _lieu("de l'atelier déserté d'un graveur sur pierre",
		"Plaques de marbre appuyées aux murs, vues de dos ou de biais, leurs faces gravées invisibles ; un établi, des ciseaux rangés, une lampe éteinte. Au centre, un échafaudage de bois couché et une corde. Dans la poussière blanche du sol, "
		"quelqu'un a balayé tout autour d'une forme allongée et l'a laissée intacte. Personne dans la pièce ; un rai de lumière tombe d'une haute fenêtre.", foule=False)),
	"tablette_de_l_arbre_mort01.webp": ("La tablette des fondations (illustration)", "Réalise l'image de deux mains posées sur une vieille tablette de pierre grise, format paysage large 16:9, vue de près sur le comptoir de bois d'une auberge, à "
		"la lueur d'une seule lampe à huile. Sur la pierre est gravé un arbre sans feuilles dont les racines sont exactement aussi longues que les branches. Sous l'arbre, une bande de pierre rongée, lisse et effacée, où l'on ne distingue "
		"plus aucun signe. De la terre sèche reste dans les creux. Une main est couverte d'un fin duvet, avec des griffes rétractées ; l'autre porte un gant de voyage. Pas de texte visible. Aucune croix. " + lot.STYLE),
	"incendie_du_trastevere01.webp": ("L'incendie vu du banquet (illustration)", _lieu("d'un incendie lointain vu depuis la terrasse d'un palais en fête, la nuit",
		"Au premier plan, dans la lumière dorée des lampes, une table de banquet, des coupes levées, des convives élégants et entièrement vêtus dont presque aucun ne se retourne. Entre les colonnes, au-delà du fleuve, le ciel est orange au-dessus "
		"d'un quartier de petites maisons, la fumée monte droit. Un jeune serviteur, de la suie sur la joue, vient d'entrer en courant et s'est arrêté net. Aucun blessé visible.")),
}

lot.DOSSIER = os.path.join(lot.RACINE, "dev", "batch", "sept_affaires")
lot.PROMPTS = os.path.join(lot.DOSSIER, "prompts.json")
lot.PROMPTS_MD = os.path.join(lot.DOSSIER, "prompts.md")
lot.MANIFESTE = os.path.join(lot.DOSSIER, "manifeste.json")
lot.REQUETES = os.path.join(lot.DOSSIER, "requetes.jsonl")
lot.ANCIENNES = os.path.join(lot.DOSSIER, "anciennes")
lot.IMAGES = {**{f: (t, TOWNS, p) for f, (t, p) in LIEUX.items()},
			  **{f"{c}_rome01.webp": (t, PNJ_DIR, P(s, d, f=c.endswith("_f"))) for c, (t, s, d) in PORTRAITS.items()}}

if __name__ == "__main__":
	lot.main()
