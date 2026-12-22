#!/usr/bin/env python
# dev/gen_images_grands_demons.py
# Images des grands démons de l'Enfer (dev/gen_grands_demons.py, 22/12/2026) : UN lot Gemini (API batch, CLAUDE.md
# §22) — dix démons (1:1, fond uni → détourage → monsters/ ; Léviathan garde l'image de `espece:leviathan`), onze
# cartes (16:9 → battle_maps/), un lieu (16:9 → towns/), dix-sept portraits (16:9 → pnj/). Règles : docs/prompts_images.md.
#
#   python dev/gen_images_grands_demons.py preparer   → dev/batch/grands_demons/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_grands_demons.py compter    → images restantes et coût estimé
#   python dev/gen_images_grands_demons.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_grands_demons.py refaire asmodee,fange → remet ces clés au prochain lot
#
# MÊME MOTEUR que dev/gen_images_hekla.py. ⚠️ Une carte refaite change de dessin : relever sa grille dans
# `gen_grands_demons` AVANT de la livrer, sinon on marche sur l'ancien tracé.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "grands_demons")
_monstre, _carte, _portrait = H._monstre, H._carte, H._portrait

CARTE = ", en format paysage large 16:9, vue de dessus. "
QUI = "d'un personnage de fantasy médiévale, format paysage large 16:9. "
FOND = " Décor flou d'Enfer souterrain derrière, lueur basse."
# Traits communs d'un démon, du monstre au portrait.
TRAITS = {
	"asmodee": "un démon de haute stature au beau visage moqueur, deux petites cornes de bélier, la peau cuivrée, une "
			   "couronne d'or posée de travers et trop grande pour lui, un riche manteau royal pourpre usé ; un maillon de "
			   "chaîne brisée serre encore son poignet gauche",
	"belzebuth": "un ancien roi colossal, la peau gris sombre, barbe noire bouclée et tressée à la mode du Levant antique, "
				 "un haut diadème d'or terni, deux paires d'ailes de mouche translucides et veinées, une longue robe "
				 "royale à franges couverte de poussière",
	"mammon": "un démon voûté et très maigre, la nuque pliée à force de regarder le sol, la peau jaune comme un vieil or, "
			  "des yeux ronds et plats comme deux pièces, une robe de changeur brodée, un trousseau de petites balances à "
			  "la ceinture",
	"astaroth": "un être couronné au visage androgyne d'une grande beauté froide, un diadème à étoile d'argent, de longs "
				"cheveux noirs, une robe de Phénicie bleu nuit drapée et couvrante, une peau de lion sur les épaules, un "
				"serpent pâle enroulé autour de l'avant-bras",
	"mephistopheles": "un démon mince et élégant au visage aigu, barbiche noire, sourcils obliques, un pourpoint noir et un "
					  "court manteau sombre, une plume rouge à la toque, les doigts tachés d'encre jusqu'à la paume",
	"abaddon": "un géant en armure d'écailles noires articulées comme la carapace d'une sauterelle, le visage pâle et "
			   "calme sous un heaume à antennes recourbées, de longs cheveux gris, une longue queue de scorpion, une "
			   "grande clé de fer pendue au cou",
	"belial": "un démon d'une beauté parfaite et sans chaleur, le visage lisse, les cheveux blonds soigneusement coiffés, "
			  "une robe d'avocat noire doublée de rouge feu, une épaisse liasse de feuillets sous le bras, l'ombre de "
			  "ses cornes plus visible que ses cornes",
	"samael": "un ange sombre et très grand, aveugle, un bandeau de givre sur les yeux, la peau bleutée, douze ailes gris "
			  "de fer serrées comme un manteau, une armure mate couverte de gel, une épée mince à la pointe de laquelle "
			  "perle une goutte noire",
	"paimon": "un roi savant au visage doux et imberbe, la peau brune, une couronne ciselée de caravanier du désert, un "
			  "long manteau safran brodé, une trompe de cuivre en bandoulière et une planchette d'écolier à la main",
	"lucifugus": "un démon trapu au crâne chauve et cornu, la peau terreuse, qui se protège les yeux de la lumière d'une "
				 "main levée, une robe de ministre brune à large col, des sabots de bouc, une besace gonflée de sceaux de "
				 "cire",
}
POSES = {
	"asmodee": ("Il s'avance en boitant, un pied de coq dépassant du manteau, un sceptre lourd levé comme une masse.", "vert vif"),
	"belzebuth": ("Il se dresse, les quatre ailes ouvertes, un long sceptre à deux mains, des mouches noires serrées contre sa robe.", "magenta"),
	"mammon": ("Il griffe le vide de ses longs doigts et fait tourner un fléau dont la masse est un lingot.", "magenta"),
	"astaroth": ("Un bras tendu lance le serpent en avant, l'autre tient une lance courte à pointe d'étoile.", "magenta"),
	"mephistopheles": ("Il s'incline avec politesse, une rapière à la garde ouvragée tenue bas, une longue plume dans l'autre main.", "vert vif"),
	"abaddon": ("Il avance sans hâte, une hache noire à long manche dans les mains, la queue de scorpion dressée.", "magenta"),
	"belial": ("Il plaide d'une main ouverte ; l'autre tient une épée dont la lame est un trait de feu.", "vert vif"),
	"samael": ("Il penche la tête pour écouter, l'épée tendue vers le spectateur, la goutte noire sur le point de tomber.", "magenta"),
	"paimon": ("Il brandit une longue badine de maître d'école ferrée, son manteau soulevé par un vent de sable.", "magenta"),
	"lucifugus": ("Il se recroqueville derrière son bras levé et brandit une lourde crosse de fer noir.", "vert vif"),
}
PORTRAITS = {
	"asmodee": "Il est assis de biais dans un siège bas, comme si c'était un trône.",
	"belzebuth": "Il regarde au loin, une mouche posée sur le diadème qu'il ne chasse pas.",
	"mammon": "Il pèse une pièce sur une petite balance, sans lever la tête.",
	"astaroth": "Une lampe à huile éclaire le côté de son visage ; dans sa main, un petit pain d'offrande.",
	"mephistopheles": "Il taille une plume avec soin, un sourire au coin des lèvres, devant une voûte d'église en ruine posée à l'envers.",
	"abaddon": "Il tient la clé entre deux doigts et ne la regarde pas.",
	"belial": "Il a ouvert sa liasse à une page et lève les yeux vers le spectateur avec une compassion parfaite.",
	"samael": "Du givre pend au bandeau ; il tourne l'oreille plutôt que le visage.",
	"paimon": "Il écrit à la craie sur sa planchette, et s'interrompt pour écouter.",
	"lucifugus": "Il est assis dans la pénombre d'un bureau sans lampe, à demi caché derrière une pile de dossiers scellés.",
}
TITRES = {
	"asmodee": "Asmodée, le trône volé", "belzebuth": "Belzébuth, dieu rebaptisé", "mammon": "Mammon, le trésorier",
	"astaroth": "Astaroth, la reine des étoiles", "mephistopheles": "Méphistophélès, le greffier des contrats",
	"abaddon": "Abaddon, le gardien du puits", "belial": "Bélial, le plaideur", "samael": "Samaël, venin de Dieu",
	"paimon": "Paimon, le maître d'école", "lucifugus": "Lucifugus, le premier ministre",
}


def nom_monstre(cle):
	return f"{cle}_transparent.webp"


def nom_portrait(cle):
	return f"{cle}_enfer01.webp"


# (clé, genre, base de fichier, titre, prompt)
ENTREES = [(f"m_{c}", "monstre", c, TITRES[c], _monstre(
	f"d'un être unique, isolé : {TRAITS[c]}. {POSES[c][0]}", POSES[c][1])) for c in TRAITS]
ENTREES += [(f"p_{c}", "portrait", f"{c}_enfer", TITRES[c], _portrait(QUI + f"C'est {TRAITS[c]}. {PORTRAITS[c]}" + FOND))
			for c in TRAITS]
ENTREES += [
	("p_leviathan", "portrait", "leviathan_enfer", "Léviathan, d'avant les murs", _portrait(
		"d'une créature de fantasy médiévale, format paysage large 16:9. La tête immense d'un serpent de mer sans âge "
		"émerge d'une eau noire et immobile : écailles couvertes de limon, un œil pâle grand comme une porte, très calme. "
		"Une barque vide, minuscule, donne l'échelle." + FOND)),
	("p_verrine", "portrait", "verrine_enfer", "Verrine, celui qui dénonce", _portrait(
		QUI + "C'est un petit démon maigre à la peau grenat, cornes courtes, oreilles longues, un œil trop grand, vêtu d'une "
		"robe de clerc rapiécée, qui se cache derrière un volet entrouvert, un doigt sur les lèvres." + FOND)),
	("p_paolo_francesca", "portrait", "paolo_et_francesca_enfer", "Paolo et Francesca", _portrait(
		QUI + "Deux ombres pâles, un jeune homme et une jeune femme en habits de cour italiens, translucides comme de la "
		"fumée, se tiennent par la main dans un vent violent qui tire leurs vêtements ; un petit livre fermé flotte entre "
		"eux." + FOND)),
	("p_ulysse", "portrait", "ulysse_enfer", "Ulysse, dans la flamme", _portrait(
		QUI + "Au cœur d'une haute flamme à deux pointes, on devine le visage d'un marin grec barbu aux yeux rusés, un bonnet "
		"de feutre sur la tête, qui regarde vers un horizon absent." + FOND)),
	("p_faust", "portrait", "faust_enfer", "Faust, le docteur", _portrait(
		QUI + "Un vieux savant ogre à la peau au teint humain hâlé (ni verte, ni grise : ce n'est ni un orc ni un troll), "
		"barbe grise, bonnet de docteur, toge usée, la manche gauche retroussée sur une petite cicatrice au bras, est assis "
		"parmi des livres empilés à l'envers." + FOND)),
	("p_sisyphe", "portrait", "sisyphe_enfer", "Sisyphe, à la pause", _portrait(
		QUI + "Un homme trapu et musculeux, crâne rasé, tunique grecque en loques, les paumes blanchies de poussière, est "
		"adossé à un énorme rocher rond en équilibre dans le sable, l'air presque content." + FOND)),
	("p_orphee", "portrait", "orphee_enfer", "Orphée, qui tourne le dos", _portrait(
		QUI + "Un jeune musicien grec aux cheveux bouclés, couronne de laurier sec, une lyre à la corde rompue contre "
		"l'épaule, assis au bord d'un fleuve noir, vu de trois-quarts, qui évite soigneusement de regarder derrière lui."
		+ FOND)),
	("l_portail", "lieu", "portail_du_choeur", "Derrière le portail de Jumièges", H._lieu(
		"d'un passage de fantasy médiévale, en format paysage large 16:9. L'intérieur d'une arche romane en calcaire blanc, "
		"dont les deux côtés ne montrent pas le même monde : à gauche, sous la pluie grise, l'herbe et les colonnes d'une "
		"abbaye en ruine ; à droite, la même abbaye, tête en bas, dans une pénombre rougeoyante. Entre les deux, l'air "
		"tremble comme de l'eau. Aucun personnage, aucune croix, aucun symbole religieux.")),
	# ── Cartes (30 × 17 cases) : une forme simple par carte, le sol franchement plus clair que le reste ──
	("c_chambres", "battlemap", "chambres_du_vent", "Les chambres du vent", _carte(
		"d'une enfilade de chambres souterraines creusées par le vent" + CARTE + "Une grande salle ovale au centre, au sol de "
		"pierre rose pâle parfaitement dégagé ; à gauche et à droite, deux chambres rondes plus petites ouvertes sur elle par "
		"de larges passages ; roche noire tout autour. Au centre, contre le mur du haut, un siège de pierre sur trois "
		"marches ; quelques voiles déchirés et coussins contre les parois. Une ouverture en bas au milieu.")),
	("c_charnier", "battlemap", "charnier_aux_mouches", "Le charnier aux mouches", _carte(
		"d'un temple en ruine envahi par la fange" + CARTE + "Une longue nef de dalles beiges, large, traverse l'image de "
		"gauche à droite ; deux rangées de colonnes épaisses et espacées ; au-dessus et au-dessous, des fosses de boue sombre "
		"et des amas d'os infranchissables ; à droite, un socle d'idole vide. Entrée à gauche, au milieu du bord.")),
	("c_coffres", "battlemap", "salle_des_coffres", "La salle des coffres", _carte(
		"d'une chambre forte souterraine" + CARTE + "Une grande salle rectangulaire au dallage ocre dégagé, murs épais de "
		"blocs noirs ; des alignements de coffres de fer formant six îlots nets séparés par de larges allées ; au fond à "
		"droite, un comptoir de changeur avec une grande balance. Une porte de fer au milieu du mur de gauche.")),
	("c_basses_eaux", "battlemap", "basses_eaux_du_styx", "Les basses eaux", _carte(
		"d'un lac souterrain d'eau noire" + CARTE + "Une vaste étendue d'eau sombre et peu profonde occupe le centre et la "
		"droite ; une large berge de galets gris clair longe tout le bord gauche et le bord inférieur ; trois bancs de sable "
		"gris émergent de l'eau ; roche noire dans les angles et le long du bord supérieur ; une barque échouée sur la berge.")),
	("c_rues", "battlemap", "rues_de_dite", "Les rues de Dité", _carte(
		"d'un quartier de la cité de fer rouge de Dité" + CARTE + "Des toits plats de fer rouge sombre en huit pâtés de "
		"maisons nets, séparés par de larges rues de pavés gris clair qui se croisent à angle droit ; au centre, une place "
		"carrée pavée avec un petit autel étoilé éteint ; braseros aux coins. Une rue atteint le milieu du bord gauche.")),
	("c_choeur", "battlemap", "choeur_renverse", "Le chœur renversé", _carte(
		"du chœur d'une grande église romane en ruine, dont tout le mobilier est sens dessus dessous" + CARTE + "Une nef de "
		"dalles de calcaire blanc, large et dégagée, monte du bas vers le haut de l'image et finit en abside arrondie ; "
		"deux rangées de grosses colonnes rondes ; des bas-côtés étroits ; murs épais et ruines sombres autour ; dans "
		"l'abside, une arche de pierre posée au sol, d'où sort une lueur bleue. Entrée en bas au milieu.")),
	("c_camp", "battlemap", "camp_des_legions", "Le camp des légions", _carte(
		"d'un camp militaire vide posé sur un sable brûlant" + CARTE + "Un sol de sable orange clair très dégagé, entouré "
		"d'une palissade de pieux noirs ; des tentes noires alignées le long des bords du haut et du bas ; au centre droit, "
		"un grand puits rond bordé de pierre, fermé d'une grille de fer ; à gauche, la porte ouverte du camp.")),
	("c_loge", "battlemap", "loge_des_destinees", "La loge des destinées", _carte(
		"d'une bibliothèque souterraine en demi-cercle, comme un tribunal" + CARTE + "Un parquet central de dalles rouge clair "
		"parfaitement dégagé en forme de demi-lune ; tout autour, des rayonnages noirs de liasses identiques en arcs de "
		"cercle, percés de trois passages ; en haut au milieu, une chaire de pierre ; en bas, une large entrée au milieu.")),
	("c_galerie", "battlemap", "galerie_du_froid", "La galerie du froid", _carte(
		"d'une longue galerie de glace souterraine" + CARTE + "Un couloir très large de glace bleu pâle va du bord gauche au "
		"bord droit, dégagé, avec quelques blocs de glace épars ; murs de glace bleu sombre en haut et en bas où l'on devine "
		"des formes prises ; au centre en haut, dans une niche profonde, un grand trône vide couvert de givre.")),
	("c_clairiere", "battlemap", "clairiere_des_musiciens", "La clairière des musiciens", _carte(
		"d'une clairière dans une forêt morte aux arbres noirs et noueux" + CARTE + "Une grande clairière ovale de terre brun "
		"clair, dégagée, au centre ; forêt dense et infranchissable de troncs noirs tout autour ; un sentier large arrive de "
		"la gauche ; des bancs d'écoliers en pierre en deux rangées courtes ; des instruments de cuivre suspendus aux "
		"branches du bord.")),
	("c_chancellerie", "battlemap", "chancellerie_sans_lampes", "La chancellerie sans lampes", _carte(
		"d'une chancellerie souterraine sans aucune lampe allumée" + CARTE + "Cinq grandes pièces rectangulaires au sol de "
		"dalles gris clair, séparées par des murs noirs épais percés de larges ouvertures : une grande salle centrale et deux "
		"pièces de chaque côté ; bureaux de pierre et piles de dossiers scellés contre les murs ; lueur de braise très faible "
		"mais sol bien lisible. Entrée en bas au milieu de la salle centrale.")),
]
CARTES = {cle: base + "01.webp" for cle, genre, base, _t, _p in ENTREES if genre == "battlemap"}


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(H.BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images des grands démons de l'Enfer — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_grands_demons.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for genre, titre in (("monstre", "Monstres (1:1, fond uni à détourer)"), ("battlemap", "Cartes (16:9)"),
						 ("lieu", "Lieux (16:9)"), ("portrait", "Portraits (16:9)")):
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
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/grands_demons/echecs/{nom}", "motif": motif, "lot": man["batch"]})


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
		raise SystemExit("Usage : gen_images_grands_demons.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
