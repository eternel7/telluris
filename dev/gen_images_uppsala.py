#!/usr/bin/env python
# dev/gen_images_uppsala.py
# Images de la cité d'Uppsala (dev/gen_uppsala.py, 22/12/2026) : UN lot Gemini (API batch, CLAUDE.md § 22) —
# trois cartes de cité au choix de l'Auteur, les lieux (16:9 → towns/), les quatre salles des tertres
# (16:9 → battle_maps/), le roi du tertre (1:1, détouré → monsters/) et les portraits (16:9 → pnj/).
# L'icône de la cité sur la carte du pays : `uppsala` dans dev/gen_images_cites.py (référence jointe, lot à part).
# Règles : docs/prompts_images.md. Lore : docs/lore/cites/20261222_histoire_d_uppsala.md.
#
#   python dev/gen_images_uppsala.py preparer   → dev/batch/uppsala/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_uppsala.py compter    → images restantes et coût estimé
#   python dev/gen_images_uppsala.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_uppsala.py refaire carte_1,p_thora → remet ces clés au prochain lot
#
# MÊME MOTEUR que dev/gen_images_hekla.py. ⚠️ Une carte (cité ou salle) refaite change de dessin : relever sa
# grille dans dev/gen_uppsala.py AVANT de la livrer.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "uppsala")
_monstre, _carte, _lieu, _portrait = H._monstre, H._carte, H._lieu, H._portrait

NORD = ("à Uppsala, cité du Grand Nord bâtie en bois sombre et en pierre grise dans une plaine froide, toits de bardeaux et "
		"de tourbe semés de neige, pignons sculptés de bêtes entrelacées")
QUI = "d'un personnage de fantasy médiévale, format paysage large 16:9. "
SANS = " Aucune croix, aucun symbole religieux."
VIDE = " La scène est entièrement vide de personnages."
OGRE = "à la peau au teint humain (ni verte, ni grise : ce n'est ni un orc ni un troll), "
VETUS = " Tous sont chaudement vêtus de laine et de fourrure, ogres compris, et ont le teint clair."
TERTRE = "dans un tertre funéraire du Grand Nord, en format paysage large 16:9, vue de dessus. "

# Style des cartes de cité du jeu (Lutècia, Rhemi, Aix, Tokyo…) : gravure ancienne sépia, dense. Auteur, 22/12/2026 :
# VUE DU DESSUS (déplacement), même style que les autres cités, or sur les seules façades du temple.
STYLE_CARTE = (
	"Style : carte ancienne de cité gravée à la plume sur un vieux parchemin chaud et jauni, façon atlas du XVIIe siècle : traits "
	"d'encre brune très fins, hachures serrées, teintes passées et sourdes (sépia, ocre, brun, vert olive, bleu gris pour l'eau). "
	"Des centaines de toutes petites maisons de bois serrées en îlots, aux toits bruns et gris brun, séparées par un réseau "
	"continu de rues et de places couleur crème, larges, claires et bien lisibles, sans aucun mur en travers. Fine bordure "
	"décorative de parchemin aux bords droits. Rues, places, eau et campagne entièrement vides de personnages, de cavaliers, "
	"d'animaux et de monstres. Aucune croix, aucun symbole religieux, aucun portail magique. Aucun texte, aucune lettre, aucune "
	"légende, aucun cartouche, aucune rose des vents, aucun filigrane.")


def _cite(vue, composition):
	return (
		f"Réalise l'image de la carte d'une cité médiévale du Grand Nord, Uppsala, en format paysage large 16:9, {vue} La cité, "
		"vaste et ronde, est ceinte d'un rempart de terre et de pieux de chêne à tours de bois, percé de quatre portes ouvertes. En "
		"son centre, sur une grande place claire, un temple de bois sombre à toits étagés de bardeaux bruns, dont seules les façades "
		"et les pignons portent des dorures discrètes ; rien d'autre n'est doré et rien ne brille. Juste à côté, un grand enclos "
		"d'herbe ouvert, sans mur ni haie, où se dresse un arbre très large au feuillage vert, et près de lui un petit puits rond de "
		"pierre. Hors les murs, au nord, trois tertres funéraires herbeux, ronds et alignés, l'un nettement plus grand, et contre eux "
		f"un petit fort carré de terre et de pieux. {composition} {STYLE_CARTE}")


HAUT = ("vue du dessus, presque à la verticale : l'œil plonge droit sur les toits, aucun horizon, aucun ciel, la même échelle du haut "
		"au bas de l'image, et aucun bâtiment n'en cache un autre ni ne cache une rue.")
PLAN = ("en vue strictement verticale, comme un plan : on ne voit que les toits et les cimes des arbres, sans aucune perspective, sans "
		"horizon ni ciel, la même échelle partout ; aucun bâtiment ne cache une rue.")

# (clé, genre, base du fichier, titre, prompt)
ENTREES = [
	("carte_1", "lieu", "uppsala_capital", "Carte de la cité, proposition 1", _cite(HAUT,
		"La cité occupe la moitié gauche ; une rivière coule du haut vers le bas à sa droite, franchie par un large pont de bois qui "
		"mène, sur l'autre rive, à un grand pré plat cerclé de pierres levées ; une longue halle royale borde la place du temple ; "
		"des chemins de terre partent des portes vers les bords gauche et bas ; prés, champs et bois de sapins, un peu de neige.")),
	("carte_2", "lieu", "uppsala_capital", "Carte de la cité, proposition 2", _cite(PLAN,
		"La cité occupe la moitié gauche ; une rivière coule du haut vers le bas à sa droite, franchie par un large pont de bois qui "
		"mène, sur l'autre rive, à un grand pré plat cerclé de pierres levées ; une longue halle royale borde la place du temple ; "
		"des chemins de terre partent des portes vers les bords gauche et bas ; prés, champs et bois de sapins, un peu de neige.")),
	("carte_3", "lieu", "uppsala_capital", "Carte de la cité, proposition 3", _cite(HAUT,
		"La cité occupe le centre ; une rivière longe son flanc sud d'un bord à l'autre de l'image, avec un quai de bois et un pont "
		"vers un pré plat cerclé de pierres levées, en bas à droite ; une longue halle royale fait face au temple ; des chemins de "
		"terre partent des portes vers les bords gauche, droit et haut ; prés, champs et bois de sapins, un peu de neige.")),

	# ── Lieux ──
	("temple", "lieu", "temple_d_or_uppsala", "Le temple d'or", _lieu(
		f"de l'intérieur d'un grand temple de bois {NORD}, format paysage large 16:9. De hauts piliers de chêne sculptés montent dans "
		"la pénombre, le revers du toit est couvert de feuilles d'or qui prennent la lumière des lampes à huile ; trois hauts sièges "
		"de bois vides se dressent côte à côte au fond ; par une porte latérale ouverte, on aperçoit un feuillage très vert et la "
		"neige." + VIDE + SANS)),
	("enclos", "lieu", "enclos_du_puits_uppsala", "L'enclos de l'arbre et du puits", _lieu(
		f"d'un enclos d'herbe {NORD}, format paysage large 16:9. Un arbre immense, au tronc plus large qu'une maison et au feuillage "
		"vert vif malgré la neige alentour, étend ses branches au-dessus d'un petit puits rond de pierre à la margelle très basse et "
		"usée. La neige a fondu en cercle autour du tronc. Aucune muraille : seulement une chaîne d'or qui court d'un pignon à "
		"l'autre d'un temple de bois sombre aux pignons dorés, au second plan. L'eau du puits est noire et immobile." + VIDE + SANS)),
	("halle_roi", "lieu", "halle_du_roi_uppsala", "La halle du roi", _lieu(
		f"de l'intérieur d'une longue halle royale {NORD}, format paysage large 16:9. Un long foyer brûle au milieu du sol de terre "
		"battue, des bancs de chêne courent le long des murs, des boucliers ronds et des fourrures pendent aux poteaux ; au fond, un "
		"haut-siège de bois sculpté de sangliers, et devant lui une table où s'alignent des bâtonnets entaillés." + VIDE + SANS)),
	("disting", "lieu", "champ_du_disting_uppsala", "Le champ du Disting", _lieu(
		f"d'un pré plat au bord d'une rivière gelée {NORD}, format paysage large 16:9. Deux hauts sièges de bois de même hauteur se "
		"font face, l'un paré d'une fourrure, l'autre nu et usé ; autour, un cercle de pierres levées et des pieux où des boucliers "
		"sont accrochés ; au loin, des étals fermés sur la glace, puis les remparts de bois de la cité et le haut toit de bardeaux sombres d'un temple." + VIDE)),
	("fort", "lieu", "fort_des_tertres_uppsala", "Le fort des tertres", _lieu(
		"d'un petit fort de terre et de chêne dans une plaine enneigée du Grand Nord, format paysage large 16:9. Une levée de terre "
		"plantée de pieux, une porte ouverte, une tour de guet en bois ; derrière, trois grands tertres funéraires ronds couverts "
		"d'herbe rase, dont l'un domine les deux autres ; au flanc de chacun, une entrée basse de pierre d'où monte une lueur bleu "
		"pâle. Deux Templiers montent la garde près d'un brasero. " + H.SANS_CROIX)),
	("g_ext", "lieu", "guilde_uppsala_exterieur", "Guilde, façade", _lieu(
		f"de la façade d'une maison de Guilde des Aventuriers {NORD}, format paysage large 16:9. Une longue halle de chêne au toit de "
		"tourbe herbeuse, un porche profond aux poteaux sculptés, des haches et des boucliers ronds accrochés, une enseigne de bois "
		"sans texte représentant neuf bancs alignés. " + H.FOULE + VETUS)),
	("g_rec", "lieu", "guilde_uppsala_reception", "Guilde, réception", _lieu(
		f"de l'intérieur de la grande salle d'une Guilde des Aventuriers {NORD}, format paysage large 16:9. Neuf longs bancs de chêne "
		"autour d'un foyer central ; huit sont occupés et usés, le neuvième, au bout, est vide, propre, et personne ne s'en approche. "
		"Un tableau couvert de feuilles sans texte lisible contre un mur. " + H.FOULE)),
	("g_cpt", "lieu", "guilde_uppsala_comptoir", "Guilde, comptoir", _lieu(
		f"du comptoir d'une Guilde des Aventuriers {NORD}, format paysage large 16:9. Un long comptoir taillé dans un seul tronc, un "
		"gros registre fermé, des casiers de bois pleins de rouleaux, une marmite qui fume, une lampe à huile, des raquettes à neige "
		"pendues au mur." + VIDE)),
	("g_bur", "lieu", "guilde_uppsala_bureau", "Guilde, bureau", _lieu(
		f"du bureau d'un maître de Guilde {NORD}, format paysage large 16:9. Une petite pièce de rondins chauffée par un poêle de "
		"pierre, une table où trois monticules de cailloux figurent trois tertres, un anneau d'or massif posé sur un linge, une carte "
		"de peau sans texte, une fenêtre d'où l'on voit la plaine blanche." + VIDE)),
	("auberge", "lieu", "auberge_europe_uppsala", "Auberge", _lieu(
		f"de la salle d'une auberge {NORD}, format paysage large 16:9. Plafond bas, foyer au milieu, tables épaisses, cornes à boire, "
		"poissons du lac qui fument sous les poutres ; au fond, un banc de coin dans l'ombre, inoccupé, avec un large chapeau "
		"accroché au-dessus. Vue entièrement intérieure. " + H.FOULE + VETUS)),
	("s_forge", "lieu", "armurerie_europe_uppsala", "Forge et armurerie", _lieu(
		f"de la façade d'une forge-armurerie {NORD}, format paysage large 16:9. Foyer rouge sous un auvent, lingots de fer des marais "
		"empilés, haches, casques à lunettes et cottes de mailles exposés, neige fondue devant le seuil. Un nain à la barbe noire "
		"tressée, aux bras puissants, se tient à l'enclume.")),
	("s_tan", "lieu", "tannerie_europe_uppsala", "Fourrures et tannerie", _lieu(
		f"de la façade d'une boutique de fourrures et de tannerie {NORD}, format paysage large 16:9. Peaux de renard, de martre, de "
		"loup et d'ours pendues à des perches, cuves de bois, cadres à tendre le cuir, manteaux fourrés. Une elfe aux cheveux bruns "
		"nattés, un couteau à écharner à la main, se tient sur le seuil.")),
	("s_bou", "lieu", "boucherie_europe_uppsala", "Boucherie", _lieu(
		f"de la façade d'une boucherie {NORD}, format paysage large 16:9. Quartiers de renne et de porc suspendus sous l'auvent, "
		"billot massif, saucisses et viandes fumées, seaux propres. Un ogre roux au tablier de cuir, " + OGRE + "aiguise une "
		"feuille de boucher.")),
	("s_apo", "lieu", "apothicairerie_europe_uppsala", "Apothicairerie", _lieu(
		f"de la façade d'une petite apothicairerie {NORD}, format paysage large 16:9. Bouquets de reine-des-prés, d'angélique et de "
		"lichens séchés, pots de graisse, écorces de bouleau roulées, fioles d'ambre à la fenêtre. Une vieille hobbite aux cheveux "
		"blancs, un mortier contre la hanche, se tient sur le seuil. Aucune enseigne, aucune inscription, aucune lettre.")),
	("s_neg", "lieu", "negoce_europe_uppsala", "Comptoir de négoce", _lieu(
		f"de la façade d'un comptoir de négoce {NORD}, format paysage large 16:9, au bord d'un quai de rivière. Ballots de fourrures, "
		"draps de couleur, tonneaux de cire et de miel, ambre, barres de fer, une grande balance, un bateau à fond plat amarré. Une "
		"humaine au manteau brodé rouge et à la coiffe de perles tient la porte.")),
	("s_eta", "lieu", "etable_europe_uppsala", "Étable", _lieu(
		f"de la façade d'une grande étable {NORD}, format paysage large 16:9. Petits chevaux du Nord au poil d'hiver, foin, harnais, "
		"un traîneau à patins contre le mur, neige piétinée devant les portes. Un humain blond au nez rougi par le froid tient un "
		"cheval par la longe.")),

	# ── Salles des tertres (cartes de combat) ──
	("bm_petit", "battlemap", "tertre_d_uppsala_petit", "Le petit tertre", _carte(
		"d'une chambre funéraire " + TERTRE + "Une grande salle ovale au sol de terre battue et de dalles plates, aux parois de pierres "
		"sèches ; trois ouvertures rondes au plafond laissent tomber trois disques de lumière, et sous elles trois tas de tribut : "
		"l'un d'or, l'un d'argent, l'un de cuivre ; des coffres de bois éventrés le long des murs ; un couloir d'entrée large en bas "
		"de la carte.")),
	("bm_milieu", "battlemap", "tertre_d_uppsala_milieu", "Le tertre du milieu", _carte(
		"d'une salle à navire " + TERTRE + "Au centre, un long navire de bois noir, enfoui jusqu'au bordage, entouré d'un large sol "
		"praticable de sable gris ; de grosses pierres dressées dessinent la forme d'un second navire autour du premier ; des "
		"boucliers ronds et des lances rouillées plantés dans le sable ; des parois de terre soutenues de pieux ; une entrée large en "
		"bas de la carte.")),
	("bm_galerie", "battlemap", "tertre_d_uppsala_grand_galerie", "Le grand tertre, la galerie", _carte(
		"d'une galerie souterraine " + TERTRE + "Une suite de trois salles rectangulaires reliées par de larges passages, au sol de "
		"dalles sombres, aux murs de gros blocs ; des bancs de pierre le long des parois, des vaisselles et des cornes à boire "
		"brisées, des plaques de glace sur le sol ; une entrée large au bord gauche de la carte et un escalier de pierre qui descend "
		"au bord droit.")),
	("bm_siege", "battlemap", "tertre_d_uppsala_grand_siege", "Le grand tertre, la salle du siège", _carte(
		"d'une grande salle ronde " + TERTRE + "Un sol de dalles concentriques, un haut-siège de bois noir vide sur une estrade basse au "
		"fond, et devant lui neuf petites pierres dressées en arc de cercle ; au pied du siège, une corne à boire renversée ; de l'or "
		"en tas dans l'ombre des parois ; un escalier de pierre qui arrive au bord gauche de la carte et un boyau étroit qui remonte "
		"en haut à droite.")),

	# ── Monstre ──
	("m_roi", "monstre", "roi_du_tertre", "Roi du tertre", _monstre(
		"d'un être isolé : un draugar, ancien roi du Grand Nord relevé de son tertre. Un grand corps desséché à la peau bleu noir, une "
		"longue barbe grise raidie de givre, des yeux d'un bleu pâle luisant, un cercle d'or terni sur le front, de lourds anneaux "
		"d'or le long des deux bras, une cotte de mailles rongée sous un manteau de fourrure en lambeaux, une large épée ancienne "
		"tenue basse. Il se tient très droit, avec la dignité de quelqu'un qu'on dérange chez lui.")),

	# ── Portraits ──
	("p_thora", "portrait", "gardienne_thora_naine_f_uppsala", "Þóra, gardienne du puits", _portrait(
		QUI + "Une naine d'âge mûr, trapue, les cheveux gris fer en une seule natte, le visage calme et attentif, une robe de laine "
		"blanche et un manteau vert sombre, une fine chaîne d'or en ceinture, les mains rougies par l'eau froide. Elle est assise de "
		"côté sur la margelle basse d'un puits et tourne la tête vers le spectateur. Décor : le pied d'un arbre immense au "
		"feuillage vert, de la neige au loin." + SANS)),
	("p_eirikr", "portrait", "roi_eirikr_elfe_m_uppsala", "Eiríkr, roi d'Uppsala", _portrait(
		QUI + "Un roi elfe au visage long et las, sans âge, les cheveux blond cendré retenus par un simple cercle d'or, un manteau bleu "
		"doublé de fourrure blanche, sans armure. Il entaille un bâtonnet de bois avec un petit couteau et lève les yeux vers le "
		"spectateur. Décor : une longue halle de chêne et son foyer." + SANS)),
	("p_thorgnyr", "portrait", "diseur_de_loi_thorgnyr_ogre_m_uppsala", "Þorgnýr, diseur de loi", _portrait(
		QUI + "Un ogre très vieux et immense, " + OGRE + "le visage creusé, une barbe blanche qui descend jusqu'aux genoux, une robe de "
		"laine brune toute simple, un bâton de frêne. Il est assis sur un haut siège de bois nu, penché en avant, et écoute. Décor : "
		"un pré enneigé, des pierres levées, des boucliers ronds de bois brut, unis et sans aucun motif, accrochés à des pieux." + SANS)),
	("p_finnr", "portrait", "guilde_hobbit_m_uppsala", "Finnr, comptoir de la Guilde", _portrait(
		QUI + "Un jeune hobbit roux au visage couvert de taches de rousseur, emmitouflé dans une écharpe trop longue, un gilet de "
		"mouton, une plume d'oie derrière l'oreille. Il se hisse sur un tabouret derrière un comptoir taillé dans un tronc, un gros "
		"registre fermé sous le coude.")),
	("p_ingigerdr", "portrait", "guilde_humain_f_uppsala", "Ingigerðr, maîtresse de la Guilde", _portrait(
		QUI + "Une humaine d'une cinquantaine d'années, sèche et droite, les cheveux noirs striés de blanc coupés aux épaules, une "
		"cicatrice de gelure sur la joue, deux doigts manquants à la main gauche, un manteau de loup sur une tunique de cuir. Elle "
		"fait tourner un anneau d'or sur une table. Décor : une pièce de rondins, une fenêtre sur la plaine blanche.")),
	("p_ulfr", "portrait", "templier_ogre_m_uppsala", "Úlfr, commandeur du fort des tertres", _portrait(
		QUI + "Un commandeur templier ogre d'âge mûr, " + OGRE + "le crâne rasé, une courte barbe blonde pleine de givre, un haubert "
		"sous un épais manteau gris, une lanterne à la main. Il se tient devant une porte basse de pierre au flanc d'un tertre et "
		"tend l'oreille. " + H.SANS_CROIX)),
	("p_gangleri", "portrait", "voyageur_gangleri_humain_m_uppsala", "Gangleri, le vieil homme du banc du fond", _portrait(
		QUI + "Un vieil homme grand et maigre, à la barbe grise, un large chapeau de feutre qui ombre le visage et cache un œil absent, "
		"l'autre œil très clair et amusé, un long manteau bleu gris usé par la route, un bâton de marche contre l'épaule. Il est "
		"assis au bout d'un banc d'auberge, dans l'ombre, une pièce de monnaie entre deux doigts. Aucun corbeau, aucune arme.")),
	("p_gudrun", "portrait", "aubergiste_ogre_f_uppsala", "Guðrún, aubergiste", _portrait(
		QUI + "Une aubergiste ogresse robuste et rieuse, " + OGRE + "les cheveux châtains noués dans un fichu rouge, les manches "
		"retroussées, trois cornes à boire dans chaque main. Décor : une salle basse, un foyer, des poissons qui fument.")),
	("p_kolbeinn", "portrait", "marchand_nain_m_armurerie_uppsala", "Kolbeinn, forgeron", _portrait(
		QUI + "Un nain forgeron à la barbe noire tressée en deux, les bras puissants marqués de petites brûlures, un tablier de cuir, "
		"une hache neuve qu'il regarde sur le tranchant. Décor : une forge, des lingots de fer.")),
	("p_asa", "portrait", "marchand_elfe_f_tannerie_uppsala", "Ása, fourrures", _portrait(
		QUI + "Une elfe aux cheveux bruns nattés, au regard vif, un col de martre, des gants de travail, une peau de renard blanc sur "
		"le bras. Décor : une boutique pleine de fourrures pendues.")),
	("p_hroi", "portrait", "marchand_ogre_m_boucherie_uppsala", "Hrói, boucher", _portrait(
		QUI + "Un boucher ogre roux, jovial, " + OGRE + "un tablier de cuir propre, une feuille de boucher sur l'épaule. Décor : une "
		"boucherie, des quartiers de renne suspendus.")),
	("p_alfhildr", "portrait", "marchand_hobbit_f_apothicairerie_uppsala", "Álfhildr, apothicaire", _portrait(
		QUI + "Une vieille hobbite aux cheveux blancs et aux joues rouges, de petites lunettes rondes, un châle vert, un mortier de "
		"pierre serré contre elle. Décor : des bouquets d'herbes séchées et des pots.")),
	("p_miroslava", "portrait", "marchand_humain_f_negociant_uppsala", "Miroslava de Novgorod, négociante", _portrait(
		QUI + "Une négociante humaine d'une trentaine d'années, un manteau rouge brodé de fil d'argent, une haute coiffe de perles, des "
		"bagues d'ambre, une petite balance à la main. Décor : un comptoir plein de ballots de fourrures et de draps." + SANS)),
	("p_ivarr", "portrait", "marchand_humain_m_etable_uppsala", "Ívarr, étable", _portrait(
		QUI + "Un humain blond d'une quarantaine d'années, le nez rougi par le froid, un bonnet de laine, une étrille à la main, la tête "
		"d'un petit cheval du Nord posée sur l'épaule. Décor : une étable et du foin.")),
]


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(H.BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images d'Uppsala — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_uppsala.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for genre, titre in (("monstre", "Monstre (1:1, fond uni à détourer)"), ("battlemap", "Cartes de combat (16:9)"),
						 ("lieu", "Cité et lieux (16:9)"), ("portrait", "Portraits (16:9)")):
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
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/uppsala/echecs/{nom}", "motif": motif, "lot": man["batch"]})


def rediriger():
	"""Globales du moteur de l'Hekla → ce lot (dossier, entrées, échecs)."""
	H.DOSSIER = DOSSIER
	for nom, fichier in (("PROMPTS", "prompts.json"), ("PROMPTS_MD", "prompts.md"), ("MANIFESTE", "manifeste.json"),
						 ("REQUETES", "requetes.jsonl"), ("BRUTES", "brutes"), ("ECHECS", "echecs")):
		setattr(H, nom, os.path.join(DOSSIER, fichier))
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
		raise SystemExit("Usage : gen_images_uppsala.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
