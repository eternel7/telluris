#!/usr/bin/env python
# dev/gen_images_nuit_fetes.py
# Images de NUIT des lieux (`images_nuit`, utils/horaires.vue_nuit) et images des FÊTES (`event.images[lieu]`,
# utils/fetes.vue_image), en LOT Gemini (batch, −50 %) — roadmap § 10 bis et § 1.
#
# Principe : l'image du JOUR du lieu part en référence (« image 1 ») et le prompt demande LA MÊME SCÈNE, même
# cadrage, même point de vue (docs/prompts_images.md § 0.5 : une image jointe est recopiée — c'est voulu ici).
# Seuls changent la lumière, le ciel et les personnages ; ces derniers sont TIRÉS (graine propre à l'image) pour
# varier les scènes et les Lignées, Félins et Oni compris, en minorité (§ 0.2).
#
#   python dev/gen_images_nuit_fetes.py preparer   → dev/batch/nuit_fetes/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_nuit_fetes.py compter    → images restantes et coût estimé
#   python dev/gen_images_nuit_fetes.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_nuit_fetes.py appliquer  → UN fichier jsons/images_nuit_fetes_a_importer.json
#   python dev/gen_images_nuit_fetes.py refaire a.jpg,b.jpg → reprend ces images SOUS LEUR NOM (ancienne rangée dans
#                                                        dev/batch/nuit_fetes/anciennes/), puis `avancer`
#
# Sélection (relue dans le dump le plus récent, règles du moteur, jamais recopiées) :
#   · nuit FERMÉE : `horaires.ferme_la_nuit` (boutique close la nuit) → volets clos ;
#   · nuit OUVERTE : `horaires.ouvert_la_nuit` ET (boutique, taverne, étable ou catégorie de garde) → lieu éclairé ;
#   · une image du jour partagée par plusieurs lieux → UNE image de nuit pour tous ;
#   · un lieu qui a déjà des `images_nuit` est laissé ; fêtes : chaque `lieux` de chaque `event:*` sans image.
# Sortie : templates/resources/towns/<image du jour sans extension>_nuit01.jpg (fête : _<event>01.jpg), jamais
# d'écrasement (`nom_libre`), format rendu par le modèle (§ 0.6).
# Import : PUT complet ⇒ le doc de départ est le PLUS FRAIS entre le dump et un `jsons/*_a_importer.json` plus
# récent que lui (ex. musiques des fêtes pas encore exportées), seul le champ d'image est ajouté.

import base64
import glob
import json
import os
import random
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
sys.path.insert(0, RACINE)
from utils import images_relais  # noqa: E402
DOSSIER = os.path.join(RACINE, "dev", "batch", "nuit_fetes")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
TOWNS = magasins.DOSSIER_TOWNS
SORTIE = os.path.join(RACINE, "jsons", "images_nuit_fetes_a_importer.json")

# Rapports acceptés par `imageConfig.aspectRatio` : le plus proche de l'image du jour (même cadrage).
RATIOS = {"1:1": 1.0, "2:3": 2 / 3, "3:2": 1.5, "3:4": 0.75, "4:3": 4 / 3, "4:5": 0.8, "5:4": 1.25,
		  "9:16": 9 / 16, "16:9": 16 / 9, "21:9": 21 / 9}

# § 0.1, en entier.
STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
		 "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
		 "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
		 "aucun filigrane.")
# § 0.2 : phrase de l'auteur TELLE QUELLE, puis la répartition égale (10/10) et la minorité Félins / Oni (11/12).
FOULE = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation, et parmi eux "
		 "quelques Félins aux oreilles de chat et quelques Oni cornus. Les cinq premières Lignées sont en "
		 "proportions égales et bien mêlées : les humains ne sont pas plus nombreux que les autres. Chacun est "
		 "différent par l'âge, la carrure, les cheveux et la tenue, jamais deux fois le même costume ; les nains "
		 "et les hobbits gardent leur petite taille, les ogres dépassent tout le monde, avec un teint de peau "
		 "humain, jamais vert ni gris-vert — ce ne sont ni des orcs ni des trolls. Les Félins ont des oreilles et "
		 "une queue de chat sur un corps humain, et un VISAGE HUMAIN — nez, bouche, menton et peau humains, sans "
		 "fourrure sur le visage, jamais une tête de chat ni un museau ; les Oni sont des "
		 "personnes ordinaires à qui ne s'ajoutent que deux cornes sur le front : visage entièrement humain aux "
		 "traits ordinaires et avenants, expression naturelle, teint humain parfois à peine bleuté ou grisé, "
		 "jamais rouge — ce ne sont ni des diables, ni des démons, ni des imps, ni des faunes, ni des gobelins, et "
		 "ils ne grimacent pas. Félins et Oni sont bien moins nombreux que les autres.")
SANS_MODERNE = ("Aucun élément moderne, aucune lumière électrique : la nuit n'est éclairée que par la lune, les "
				"étoiles, les lanternes à huile, les chandelles, les torches, les braseros et les foyers.")
LISIBLE = ("La scène reste lisible malgré la nuit : bleus profonds et gris argentés, relevés des touches chaudes "
		   "et dorées des flammes ; ni image noire, ni nuit américaine bleutée uniforme.")


def _meme_scene(quoi):
	return (f"Réalise l'image de {quoi} : c'est EXACTEMENT le lieu de l'image 1, vu du même point de vue, avec le "
			"même cadrage, la même perspective, les mêmes bâtiments, les mêmes portes, fenêtres, toits, rues et "
			"objets, aux mêmes places et aux mêmes proportions — rien n'est déplacé, ajouté ni retiré du décor. "
			# 1er lot (19/12) : 3 nuits sur 338 peignaient une autre rue ; la superposition le dit sans détour.
			"Posée sur l'image 1, cette image s'y superpose exactement : chaque contour du décor tombe au même "
			"endroit ; ce n'est pas une autre rue ni un autre angle. "
			"Les personnages de l'image 1 ne sont PAS repris : ceux de cette image sont décrits ci-dessous. "
			# Revue du 19/12 : le diable rouge de l'image du jour était recopié tel quel dans la fête.
			"Aucune figure à peau rouge, à l'allure de diable, d'imp, de faune ou de bête n'est reprise de l'image 1.")


# ── Personnages tirés ───────────────────────────────────────────────────────────

# Lignée → poids ; Félins et Oni en minorité visible (§ 0.2, 11/12/2026).
POIDS_LIGNEES = [("humain", 10), ("elfe", 10), ("nain", 10), ("hobbit", 10), ("ogre", 10), ("felin", 3), ("oni", 3)]
LIGNEES = {
	"humain": ("un humain", "une humaine", ""),
	"elfe": ("un elfe", "une elfe", "aux longues oreilles pointues bien visibles"),
	"nain": ("un nain", "une naine", "qui arrive à la poitrine d'un humain, trapu{e}, aux grandes mains"),
	"hobbit": ("un hobbit", "une hobbit", "adulte au visage d'adulte mais qui n'arrive qu'à la taille d'un humain, "
										  "pieds nus"),
	"ogre": ("un ogre", "une ogresse", "qui dépasse un humain d'une tête et demie, massi{f}, au teint de peau humain, "
									   "jamais vert, de petits crocs pointant de la lèvre inférieure"),
	"felin": ("un Félin", "une Féline", "aux oreilles de chat pointues posées haut sur le crâne et à la longue queue "
										"de chat, aux yeux félins, au corps humain et au visage humain — nez, bouche et peau humains, sans "
										"fourrure, jamais une tête de chat ni un museau"),
	"oni": ("un Oni", "une Oni", "aux deux cornes nettes sortant du front, au visage entièrement humain aux traits "
								 "ordinaires et à l'expression naturelle, sans grimace, à la peau {teinte}, de carrure "
								 "humaine — ni ogre, ni diable, ni démon, ni imp, ni faune"),
}
# Revue du 19/12 (Auteur) : « légèrement rougeâtre » + cornes ⇒ diables rouges grimaçants ; aucun rouge.
TEINTES_ONI = ["d'un teint humain à peine bleuté", "d'un teint humain à peine grisé", "pâle comme la porcelaine",
			   "brune et sombre", "simplement hâlée"]
AGES = ["jeune", "dans la force de l'âge", "d'âge mûr", "d'âge mûr", "dans la force de l'âge", "âgé{e}"]
CHEVEUX = {
	"elfe": ["aux cheveux argentés", "aux cheveux noirs", "aux cheveux roux", "aux cheveux blonds", "aux cheveux bruns"],
	"nain": ["à la barbe rousse nattée", "à la barbe noire", "à la barbe grise", "à la barbe blanche"],
	"naine": ["aux tresses rousses, sans barbe", "aux tresses brunes, sans barbe", "aux tresses grises, sans barbe"],
	"autre": ["aux cheveux bruns", "aux cheveux noirs", "aux cheveux gris", "aux cheveux roux", "aux cheveux blonds",
			  "au crâne rasé", "aux cheveux bouclés"],
}


def _rng(cle):
	return random.Random(zlib.crc32(cle.encode("utf-8")))


def _accord(texte, f):
	return (texte.replace("{e}", "e" if f else "").replace("{f}", "ve" if f else "f"))


# Enfant : la Lignée se lit au seul trait visible (un enfant ogre n'est pas « plus grand qu'un humain »).
ENFANTS = {"humain": "un enfant humain", "elfe": "un enfant elfe aux oreilles pointues",
		   "nain": "un enfant nain, trapu", "hobbit": "un petit enfant hobbit aux pieds nus",
		   "ogre": "un enfant ogre déjà large d'épaules, au teint de peau humain, jamais vert",
		   "felin": "un enfant félin aux oreilles et à la queue de chat, au visage entièrement humain, sans museau",
		   "oni": "un enfant oni aux deux petites cornes sur le front, au visage d'enfant entièrement humain"}


def figure(rng, role, lignee=None, femme=None):
	"""PURE (rng injecté). « une naine d'âge mûr aux tresses grises, sans barbe, qui arrive…, {role} ».
	Préfixe du rôle : `f:` femme, `m:` homme, `e:` enfant ; sans préfixe, sexe tiré."""
	if lignee is None:
		lignee = rng.choices([l for l, _ in POIDS_LIGNEES], [p for _, p in POIDS_LIGNEES])[0]
	prefixe, _, reste = role.partition(":")
	if prefixe in ("f", "m", "e") and reste:
		role = reste
		if prefixe == "e":
			return f"{ENFANTS[lignee]}, {role}"
		femme = prefixe == "f"
	f = rng.random() < 0.5 if femme is None else femme
	h_nom, f_nom, repere = LIGNEES[lignee]
	cle_cheveux = ("naine" if f else "nain") if lignee == "nain" else ("elfe" if lignee == "elfe" else "autre")
	morceaux = [f_nom if f else h_nom, _accord(rng.choice(AGES), f), rng.choice(CHEVEUX[cle_cheveux])]
	if repere:
		morceaux.append(_accord(repere.replace("{teinte}", rng.choice(TEINTES_ONI)), f))
	return " ".join(morceaux[:3]) + (", " + morceaux[3] if len(morceaux) > 3 else "") + f", {role}"


def figures(rng, roles):
	"""PURE. Une figure par rôle, jamais deux fois la même Lignée dans la même scène (variété)."""
	vues, sortie = set(), []
	for role in roles:
		for _ in range(10):
			l = rng.choices([l for l, _ in POIDS_LIGNEES], [p for _, p in POIDS_LIGNEES])[0]
			if l not in vues:
				break
		vues.add(l)
		sortie.append(figure(rng, role, l))
	return sortie


# ── Ciels et ambiances de nuit, par cité ────────────────────────────────────────

CIELS = [
	"une nuit claire de pleine lune : lumière argentée et froide, ombres nettes, ciel bleu nuit semé d'étoiles",
	"une nuit de fin croissant de lune : ciel très sombre et constellé d'étoiles, la lumière vient surtout des flammes",
	"une nuit brumeuse : une brume légère flotte au ras du sol, de larges halos entourent chaque flamme",
	"une nuit après la pluie : sol mouillé et flaques qui reflètent les lanternes, nuages qui se déchirent sur la lune",
	"une nuit couverte : nuages bas éclairés par une lune cachée, lumière diffuse, douce et grise",
	"le début de la nuit : un dernier reste de bleu profond à l'horizon, les premières étoiles, les lanternes allumées",
]
CIELS_CITE = {
	"reykjavik": [
		"une nuit du Grand Nord sous des aurores boréales vertes et violettes qui ondulent dans le ciel étoilé",
		"une nuit du Grand Nord limpide et étoilée, un croissant de lune bas au-dessus des toits",
		"une nuit du Grand Nord claire et fraîche, pleine lune, lumière argentée sur les toits",
		"une nuit du Grand Nord brumeuse, la vapeur des sources chaudes monte et se mêle aux halos des lanternes",
	],
	"petra": [
		"une nuit claire du désert : ciel immense, Voie lactée bien visible, roche ocre bleuie par la lune",
		"une nuit du désert de pleine lune, la pierre rose pâlie d'argent, ombres profondes, air sec et limpide",
		"le début d'une nuit du désert : un reste d'orange à l'horizon, les premières étoiles, lampes à huile allumées",
	],
	"abou_simbel": [
		"une nuit claire du désert au bord du fleuve : ciel immense étoilé, Voie lactée, reflets de lune sur l'eau",
		"une nuit de pleine lune sur la pierre dorée, ombres profondes, air sec et limpide, flammes de lampes à huile",
	],
	"calais": ["une nuit de brume marine : la brume monte du port, halos autour des fanaux, mâts à peine visibles",
			   "une nuit de vent sur la côte, nuages rapides devant la lune, fanaux qui vacillent"],
	"douvres": ["une nuit de brume marine : la brume monte du port, halos autour des fanaux, falaises pâles sous la lune",
				"une nuit de vent sur la côte, nuages rapides devant la lune, fanaux qui vacillent"],
}
# Mu : jamais « la bulle », seulement l'apparence du ciel (cf. dev/gen_images_mu.py).
CIEL_MU = ("Le ciel lumineux d'un blanc doré qui éclaire la cité le jour s'est assombri en un bleu profond et doux ; "
		   "les animaux marins qui y flottent, bancs de poissons, raies, méduses, ne sont plus que de faibles "
		   "silhouettes, certaines légèrement luminescentes. Aucune vue sur l'océan sombre, aucune lune ni étoile.")


def ciel(rng, cite):
	"""PURE. La phrase de ciel : propre à la cité si elle en a, sinon le fonds européen (saison neutre : l'image vaut toute l'année)."""
	if cite == "mu":
		return CIEL_MU
	options = CIELS_CITE.get(cite) or CIELS
	if cite in CIELS_CITE and rng.random() < 0.25:   # un peu du fonds commun, (images valables en toute saison : ni neige ni givre)
		options = CIELS
	return "C'est " + rng.choice(options) + "."


# ── Scènes de nuit ───────────────────────────────────────────────────────────────

# Boutique CLOSE : (poids, rôles des personnages, phrase de scène). Rôles vides ⇒ personne.
SCENES_FERMEES = [
	(3, [], "Personne : la rue et le seuil sont entièrement déserts, seuls bougent la lumière et le ciel."),
	(2, [], "Personne, sinon un chat assis sur un rebord ou une marche, dont les yeux reflètent la lumière."),
	(2, ["guetteur de nuit en cape, une lanterne levée", "guetteur de nuit, la hallebarde à l'épaule"],
	 "Une patrouille du guet passe lentement devant la boutique close."),
	(1, ["tenancier attardé qui rabat le dernier volet, une lanterne posée à ses pieds"],
	 "La boutique ferme : un seul personnage sur le seuil."),
	(1, ["allumeur de lanternes perché sur un escabeau, une longue perche à la main"],
	 "Un allumeur rallume une lanterne près de la boutique close."),
	(1, ["passant qui rentre chez lui, une lanterne à la main", "son compagnon, bras dessus bras dessous"],
	 "Deux personnes rentrent tard, sans s'arrêter devant la boutique close."),
	(1, ["fêtard qui chante en titubant", "ami qui le soutient en riant"],
	 "Deux fêtards sortis d'une taverne passent devant la boutique close."),
	(1, ["messager pressé qui court, une torche à la main"], "Un messager traverse la scène sans s'arrêter."),
	(1, ["voisin assis sur une marche, qui fume la pipe dans le noir"], "Un voisin veille, seul, près de la boutique close."),
	(1, ["voyageur endormi sous un porche, roulé dans sa cape, son sac pour oreiller"],
	 "Un seul personnage, endormi dans un recoin."),
]
FERMEE = ("La boutique est CLOSE pour la nuit : volets de bois fermés, étal replié, porte close, aucune marchandise "
		  "dehors ; {fenetre} Si l'image 1 montre l'intérieur de la boutique, elle reste à l'intérieur : comptoir "
		  "désert, marchandises rangées, la nuit se voit aux fenêtres, une seule chandelle ou une braise éclaire la "
		  "pièce, et les personnages ci-dessous n'y sont pas.")
FENETRES = ["une faible lueur de chandelle filtre à une fenêtre de l'étage.", "toutes les fenêtres sont noires.",
			"une lanterne reste accrochée près de la porte et éclaire la façade.",
			"un rai de lumière passe sous la porte et entre les planches d'un volet."]

# Lieu OUVERT la nuit : catégorie → (rôles, phrase de scène, foule ?).
SCENES_OUVERTES = {
	"auberge": (["aubergiste qui sert à boire", "client attablé qui rit", "voyageur qui arrive, son sac à l'épaule"],
				"L'auberge vit encore : fenêtres dorées, porte ouverte sur une salle commune éclairée par l'âtre et "
				"les chandelles, des clients attablés, un ou deux qui prennent l'air sur le seuil.", True),
	"etable": (["palefrenier qui mène un cheval par la bride, une lanterne à la main"],
			   "L'étable veille : une lanterne pend à l'entrée, chevaux dans leurs stalles, paille dorée par la flamme.",
			   False),
	"temple": (["fidèle agenouillé", "desservant qui allume des cierges"],
			   "Le lieu de culte reste ouvert : portes entrouvertes sur un intérieur plein de cierges, lumière chaude qui "
			   "se répand au-dehors.", False),
	"apothicairerie": (["apothicaire qui tend un flacon par-dessus le comptoir", "client tardif, inquiet, emmitouflé"],
					   "L'apothicairerie est de garde : une seule fenêtre éclairée, une lampe sur le comptoir, une "
					   "cliente ou un client tardif.", False),
	"negociant": (["négociant qui compte sous une lampe", "client qui débat d'un prix"],
				  "Le comptoir du négociant reste ouvert : une lampe à huile, des registres, une affaire de nuit.",
				  False),
	"quai": (["docker qui décharge une caisse à la lueur d'une torche", "marin qui amarre une barque",
			  "maître de quai qui compte les ballots"],
			 "Le port travaille encore : fanaux aux mâts, torches sur le quai, reflets dansants sur l'eau noire.", False),
	"cour_des_miracles": (["bonimenteur qui harangue", "joueur de dés accroupi", "f:receleuse qui montre un bijou"],
						  "La cour s'éveille la nuit : braseros, feux de camp, une foule interlope et bruyante.", True),
}
SCENES_OUVERTES["grande_apothicairerie"] = SCENES_OUVERTES["apothicairerie"]
for _c in ("temple_portail", "temple_templier", "cathedral", "chapelle_palatine"):
	SCENES_OUVERTES[_c] = SCENES_OUVERTES["temple"]
OUVERTE_DEFAUT = (["tenancier qui sert un client sous une lampe", "client tardif"],
				  "La boutique reste ouverte la nuit : son comptoir est éclairé d'une lampe, un client tardif s'y "
				  "arrête.", False)


def prompt_nuit(cle, categorie, ouvert, cite):
	"""PURE. (titre de scène, prompt) de la nuit d'une image du jour ; graine = la clé (stable au rejeu)."""
	rng = _rng(cle)
	if ouvert:
		roles, scene, foule = SCENES_OUVERTES.get(categorie, OUVERTE_DEFAUT)
		titre = "ouvert"
	else:
		poids = [p for p, _, _ in SCENES_FERMEES]
		_, roles, scene = SCENES_FERMEES[rng.choices(range(len(SCENES_FERMEES)), poids)[0]]
		scene = FERMEE.replace("{fenetre}", rng.choice(FENETRES)) + " " + scene
		foule, titre = False, "fermé"
	persos = figures(rng, roles)
	texte = [_meme_scene("ce même lieu, la nuit"), ciel(rng, cite), scene]
	if persos:
		texte.append("Personnages, chacun à son occupation, jamais alignés ni présentés au spectateur : "
					 + " ; ".join(persos) + ". Leurs tailles sont cohérentes entre elles, et leurs tenues sont "
					 "celles des habitants de ce lieu, dans le style de l'image 1.")
	if foule:
		texte.append(FOULE)
	texte += [SANS_MODERNE, LISIBLE, STYLE]
	return f"nuit, {titre}, {len(persos)} perso(s)", " ".join(texte)


# ── Fêtes : une scène écrite à la main par lieu, figures tirées ─────────────────

# (event, lieu) → (moment, scène, rôles tirés). Écrit d'après les `ambiances` des docs `event:*` (16/12).
FETES = {
	("event:auxerre_premier_convoi", "lieu:temple_portail_de_saint_austrelin"): (
		"en plein jour, par un matin clair de printemps",
		"le jour du Premier convoi : devant le temple, des chariots bâchés chargés de caisses attendent le départ, "
		"leurs roues fraîchement peintes en bleu ; des Paladins en tabard vont de l'un à l'autre ; la foule borde le "
		"chemin, des enfants tendent des rubans bleus et blancs aux conducteurs, un ruban noué au harnais d'un cheval.",
		["Paladin qui tape sur chaque caisse en les comptant", "f:conductrice de chariot qui reçoit un ruban",
		 "e:qui court en agitant des rubans"]),
	("event:auxerre_vendanges", "lieu:auberge_de_la_tour_de_l_horloge"): (
		"en fin d'après-midi d'automne, lumière dorée",
		"les vendanges de l'Auxerrois : une grande cuve de bois déborde de raisin, deux vendangeuses y foulent la "
		"vendange, jupes relevées, en se tenant aux épaules ; des tonneaux alignés, des paniers de grappes, des "
		"pampres de vigne accrochés aux poutres et à la porte ; toute la salle chante, chopes levées.",
		["f:vendangeuse qui foule le raisin", "f:seconde vendangeuse qui rit", "vigneron qui porte une hotte de grappes",
		 "chanteur debout sur un banc"]),
	("event:chartres_assemblee", "lieu:aux_deux_fleches"): (
		"en journée d'automne, lumière douce",
		"l'Assemblée de Chartres : des bannières unies de couleurs inconnues, sans emblème lisible, pendent aux "
		"fenêtres de l'auberge ; des délégations de sages venus de cités lointaines, en robes de voyage, arrivent et "
		"discutent à voix basse ; un greffier écrit sans lever la tête, entouré de pots d'encre vides.",
		["sage qui tient un rouleau", "autre sage, la main posée sur le même rouleau", "greffier penché sur son écritoire",
		 "valet qui apporte un pot d'encre"]),
	("event:chartres_moissons_de_beauce", "lieu:au_grenier_de_beauce"): (
		"en plein jour d'été, lumière chaude",
		"les moissons de la Beauce : des sacs de grain s'empilent jusqu'aux poutres, des gerbes de blé dressées contre "
		"les murs, une couronne de trois épis tressés à la porte ; des moissonneurs au visage brûlé de soleil mangent "
		"en silence ; une boulangère aux avant-bras blancs de farine pétrit une pâte énorme.",
		["f:boulangère qui pétrit, les bras blancs de farine", "moissonneur qui mange, une faux posée à côté",
		 "f:moissonneuse qui porte une gerbe"]),
	("event:lutecia_curiosites_des_arches", "lieu:la_cour_des_arches"): (
		"en journée, lumière claire d'automne",
		"les Curiosités des Arches : des tables nappées de lin, chacune sous une lampe, exposent des objets étranges — "
		"un cristal d'une couleur indéfinissable, une fleur noire sous une cloche de verre, des mécanismes "
		"incompréhensibles, une pierre ailée — ; des Architectes se penchent dessus sans y toucher, mains dans le dos ; "
		"des visiteurs curieux circulent, un enfant colle son nez à une cloche de verre.",
		["Architecte qui se penche sur un cristal, mains dans le dos", "second Architecte, sceptique",
		 "e:qui colle son nez à une cloche de verre", "f:aventurière qui présente une trouvaille au jury"]),
	("event:lutecia_fete_du_portail", "lieu:notre_dame"): (
		"le soir, au crépuscule, lumière de cierges et de torches",
		"la Fête du portail : le parvis est ouvert et plein de monde ; des enfants font tourner des cailloux au bout "
		"d'une ficelle comme des bolas ; une ogresse assise sur une borne raconte, les mains ouvertes, et toutes les "
		"têtes se penchent vers elle ; des Templiers immobiles gardent l'entrée ; des cierges allumés partout. "
		"Personne ne franchit la porte : on la regarde.",
		["e:qui fait tourner un caillou au bout d'une ficelle", "Templier immobile qui ne bronche pas",
		 "f:auditrice qui tient un cierge"]),
	("event:lutecia_lendit", "lieu:lendit_plaine"): (
		"en plein jour d'été",
		"la foire du Lendit : des loges de planches à perte de vue, des cordes tendues, des bâches unies qui claquent "
		"au vent ; un maquignon fait trotter un cheval entre deux rangées ; un cortège de maîtres des écoles en robes "
		"sombres remonte l'allée centrale ; deux Paladins debout sur un tonneau comptent les chariots qui arrivent.",
		["maquignon qui fait trotter un cheval", "maître des écoles en robe sombre", "Paladin debout sur un tonneau",
		 "f:marchande qui soulève sa bâche"]),
	("event:lutecia_lendit", "lieu:lendit_etal_drapier_de_bruges"): (
		"en plein jour d'été",
		"la foire du Lendit bat son plein autour de l'étal du drapier : balles de laine et coupons de drap aux couleurs "
		"vives déroulés, acheteurs qui tâtent l'étoffe et marchandent, chariots de laine derrière l'étal.",
		["drapier qui déroule un coupon de drap", "f:acheteuse qui tâte l'étoffe", "porteur qui décharge une balle de laine"]),
	("event:lutecia_lendit", "lieu:lendit_etal_epicier_d_alexandrie"): (
		"en plein jour d'été",
		"la foire du Lendit bat son plein autour de l'étal de l'épicier venu d'Alexandrie : sacs ouverts d'épices "
		"rouges, ocre et noires, cônes de sucre, poivre vendu à la cuillère ; on se presse pour sentir.",
		["épicier qui tend une cuillère de poivre à sentir", "f:cliente qui hume les épices", "badaud qui marchande"]),
	("event:orleans_fete_de_jeanne", "lieu:orleans_temple_tourelles"): (
		"en plein jour de printemps",
		"la Fête de Jeanne : des tables courent sur le vieux pont jusqu'au fort des Tourelles, couvertes de pain et de "
		"pichets de vin ; un héraut debout sur un banc déroule un parchemin et la foule crie avant qu'il ait ouvert la "
		"bouche ; des bannières unies sans emblème, des fleurs ; un vieil homme pose une fleur sur le parapet.",
		["héraut debout sur un banc, un parchemin déroulé", "m:vieil homme qui pose une fleur sur le parapet",
		 "f:serveuse qui porte des pichets", "convive qui lève sa coupe"]),
	("event:rhemi_fete_de_l_ampoule", "lieu:porte_de_mars"): (
		"à la tombée du jour, ciel violet, lumière des flambeaux",
		"la Fête de l'Ampoule : une longue file de flambeaux descend la rue vers l'arche de pierre ; au milieu, sous "
		"un dais porté à quatre, un homme tient à deux mains une petite fiole qu'on voit à peine ; ses gardiens ne la "
		"quittent pas des yeux ; la foule silencieuse borde la rue. L'arche reste sombre, aucune lumière n'en sort.",
		["m:porteur de la fiole sous le dais", "gardien de l'Ampoule qui ne la quitte pas des yeux",
		 "f:porteuse de flambeau", "e:juché sur des épaules"]),
}


def prompt_fete(event_id, lieu_id, nom_event):
	"""PURE. (titre, prompt) de l'image d'un lieu en fête ; None si la scène n'est pas écrite."""
	if (event_id, lieu_id) not in FETES:
		return None
	moment, scene, roles = FETES[(event_id, lieu_id)]
	persos = figures(_rng(f"{event_id}|{lieu_id}"), roles)
	texte = [_meme_scene(f"ce même lieu un jour de fête, {moment}"),
			 f"On y célèbre {scene}",
			 "Au premier plan et au milieu de la foule, parmi d'autres : " + " ; ".join(persos)
			 + ". Chacun à son occupation, jamais alignés ni présentés au spectateur, aux tailles cohérentes entre "
			   "eux, vêtus comme les habitants de ce lieu.",
			 "Foule de fête, nombreuse mais où le décor de l'image 1 reste bien reconnaissable.", FOULE,
			 # 1er lot (19/12) : « aucun portail allumé » effaçait le portail de Notre-Dame et de Saint-Austrelin.
			 "Un portail visible dans l'image 1 reste exactement tel qu'il y est, à sa place et sous le même aspect ; "
			 "aucun autre élément magique n'est ajouté, aucun élément moderne.", STYLE]
	return f"fête : {nom_event}", " ".join(texte)


# ── Sélection ─────────────────────────────────────────────────────────────────

def cite_de(lieu, docs):
	"""PURE. Slug de la première cité (catégorie ville/cite/capitale) parmi les ancêtres, sinon de la racine."""
	l, dernier = lieu, None
	for _ in range(12):
		parent = docs.get((l or {}).get("lieu_parent"))
		if not parent:
			break
		if parent.get("categorie") in ("ville", "cite", "capitale"):
			return parent["_id"].split(":", 1)[-1]
		l, dernier = parent, parent
	return (dernier or lieu)["_id"].split(":", 1)[-1]


def selection(docs_liste, existe_fn):
	"""PURE (DB injectée). {clé: entrée} — `nuit|<image>` et `fete|<event>|<lieu>`."""
	from utils import capacites, horaires, transport
	docs = {d["_id"]: d for d in docs_liste}
	entrees = {}
	for l in sorted(docs_liste, key=lambda d: d["_id"]):
		if not l["_id"].startswith("lieu:") or l.get(horaires.CHAMP_IMAGES_NUIT):
			continue
		image = l.get("image") or ((l.get("images") or [None])[0])
		if not image or not existe_fn(image):
			continue
		ferme = horaires.ferme_la_nuit(l)
		caps = capacites.capacites_de(l)
		ouvert = (not ferme and horaires.ouvert_la_nuit(l)
				  and (transport.tient_boutique(l) or caps.get("taverne") or caps.get("montures")
					   or l.get("categorie") in horaires.CATEGORIES_OUVERTES_NUIT))
		if not (ferme or ouvert):
			continue
		cle = f"nuit|{image}"
		if cle in entrees:                       # image du jour partagée : une nuit pour tous
			entrees[cle]["lieux"].append(l["_id"])
			continue
		categorie = "auberge" if caps.get("taverne") else "etable" if caps.get("montures") else l.get("categorie")
		titre, prompt = prompt_nuit(cle, categorie, ouvert, cite_de(l, docs))
		entrees[cle] = {"genre": "nuit", "reference": image, "lieux": [l["_id"]], "label": l.get("label"),
						"base": os.path.splitext(image)[0] + "_nuit", "titre": titre, "prompt": prompt}
	for e in sorted((d for d in docs_liste if d["_id"].startswith("event:")), key=lambda d: d["_id"]):
		for lid in e.get("lieux") or []:
			if (e.get("images") or {}).get(lid):
				continue
			l = docs.get(lid) or {}
			image = l.get("image") or ((l.get("images") or [None])[0])
			fete = prompt_fete(e["_id"], lid, e.get("nom"))
			if not image or not existe_fn(image) or not fete:
				print(f"  ⚠ {e['_id']} / {lid} : sans image du jour ou sans scène écrite, ignoré")
				continue
			entrees[f"fete|{e['_id']}|{lid}"] = {
				"genre": "fete", "reference": image, "event": e["_id"], "lieux": [lid], "label": l.get("label"),
				"base": os.path.splitext(image)[0] + "_" + e["_id"].split(":", 1)[-1], "titre": fete[0],
				"prompt": fete[1]}
	return entrees


def ratio_de(largeur, hauteur):
	"""PURE. Le rapport accepté par Gemini le plus proche de largeur/hauteur."""
	r = largeur / hauteur
	return min(RATIOS, key=lambda k: abs(RATIOS[k] - r))


# ── E/S ─────────────────────────────────────────────────────────────────────────

def _existe(image):
	return images_relais.existe(os.path.join(TOWNS, image))


def _docs_dump():
	return magasins._docs(magasins._dump_le_plus_recent())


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


def _entrees():
	if not os.path.exists(PROMPTS):
		raise SystemExit("ERREUR : lancer d'abord `preparer`.")
	with open(PROMPTS, encoding="utf-8") as f:
		return json.load(f)


def preparer():
	entrees = selection(_docs_dump(), _existe)
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump(entrees, f, ensure_ascii=False, indent="\t")
	nuits = [e for e in entrees.values() if e["genre"] == "nuit"]
	lignes = [f"# Nuits et fêtes — {len(entrees)} prompts (Gemini, lot ; image du jour jointe en image 1)", "",
			  f"- nuits : {len(nuits)} images ({sum(len(e['lieux']) for e in nuits)} lieux), "
			  f"dont {sum(1 for e in nuits if 'ouvert' in e['titre'])} ouvertes",
			  f"- fêtes : {len(entrees) - len(nuits)} images", ""]
	for cle, e in entrees.items():
		lignes += [f"**`{cle}`** — {e['label']} ({e['titre']}) ← `{e['reference']}`", "```", e["prompt"], "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(entrees)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")
	compter()


def compter():
	entrees, man = _entrees(), _manifeste()
	rest = [c for c in entrees if c not in man["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(entrees)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


def _requete(e):
	from PIL import Image
	chemin = images_relais.chemin(os.path.join(TOWNS, e["reference"]))
	with Image.open(chemin) as im:
		ratio = ratio_de(*im.size)
	r = magasins.requete_gemini(e["prompt"], magasins._portrait_b64(chemin), "image/jpeg")
	r["generationConfig"]["imageConfig"]["aspectRatio"] = ratio
	return r


def _recuperer(man, entrees):
	ecrites, erreurs = 0, []
	pris = list(man["images"].values())
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in entrees or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		force = (man.get("noms_forces") or {}).get(cle)     # `refaire` : même nom ⇒ rien à réimporter
		nom, motif = magasins._ecrire_image(TOWNS, entrees[cle]["base"], part, pris, nom_force=force)
		if not nom:
			erreurs.append(f"{cle} : {motif}")
			man["echecs"].append({"cle": cle, "motif": motif, "lot": man["batch"]})
			continue
		pris.append(nom)
		man["images"][cle] = nom
		(man.get("noms_forces") or {}).pop(cle, None)
		ecrites += 1
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(entrees)} au total")
	for e in erreurs:
		print("  ✗", e)


def avancer():
	entrees, man = _entrees(), _manifeste()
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
		_recuperer(man, entrees)
		return
	rest = [c for c in entrees if c not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for c in rest:
			f.write(json.dumps({"key": c, "request": _requete(entrees[c])}, ensure_ascii=False) + "\n")
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"Soumission de {len(rest)} requête(s), ≈ {len(rest) * unit:.2f} € "
		  f"({os.path.getsize(REQUETES) / 1e6:.0f} Mo)…")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-nuit-fetes-{len(man['lots']) + 1}")
	_manifeste(man)
	print("Lot soumis :", man["batch"])


def _docs_les_plus_frais(ids):
	"""{_id: doc} : le dump, remplacé par tout `jsons/*_a_importer.json` PLUS RÉCENT qui porte le même `_id`
	(l'import est un PUT complet : partir d'un doc périmé effacerait un lot pas encore exporté)."""
	dump = magasins._dump_le_plus_recent()
	docs = {d["_id"]: d for d in magasins._docs(dump) if d["_id"] in ids}
	t_dump = os.path.getmtime(dump)
	for chemin in sorted(glob.glob(os.path.join(RACINE, "jsons", "*_a_importer.json")), key=os.path.getmtime):
		if os.path.getmtime(chemin) <= t_dump or os.path.abspath(chemin) == os.path.abspath(SORTIE):
			continue
		for d in magasins._docs(chemin):
			if isinstance(d, dict) and d.get("_id") in ids:
				print(f"  · {d['_id']} relu dans {os.path.basename(chemin)} (plus récent que le dump)")
				docs[d["_id"]] = d
	return docs


def appliquer():
	entrees, man = _entrees(), _manifeste()
	faites = {c: n for c, n in man["images"].items() if c in entrees and _existe(n)}
	ids = {lid for c in faites for lid in entrees[c]["lieux"] if entrees[c]["genre"] == "nuit"}
	ids |= {entrees[c]["event"] for c in faites if entrees[c]["genre"] == "fete"}
	docs = _docs_les_plus_frais(ids)
	maj = {}
	for c, nom in sorted(faites.items()):
		e = entrees[c]
		if e["genre"] == "nuit":
			for lid in e["lieux"]:
				doc = maj.get(lid) or json.loads(json.dumps(docs[lid]))
				doc["images_nuit"] = [nom]
				maj[lid] = doc
		else:
			doc = maj.get(e["event"]) or json.loads(json.dumps(docs[e["event"]]))
			doc.setdefault("images", {})[e["lieux"][0]] = [nom]
			maj[e["event"]] = doc
	sortie = []
	for d in maj.values():
		d.pop("_rev", None)
		sortie.append(d)
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(sortie, f, ensure_ascii=False, indent="\t")
	print(f"{len(sortie)} doc(s) → {os.path.relpath(SORTIE, RACINE)} "
		  f"({sum(1 for d in sortie if d['_id'].startswith('lieu:'))} lieux, "
		  f"{sum(1 for d in sortie if d['_id'].startswith('event:'))} événements) ; "
		  f"{len(entrees) - len(faites)} image(s) manquante(s)")


def refaire(fichiers):
	"""Remet au lot des images DÉJÀ générées, sous leur NOM ACTUEL (aucun réimport) : l'ancienne version est
	renommée et rangée dans dev/batch/nuit_fetes/anciennes/ (jamais supprimée), puis `avancer`."""
	man = _manifeste()
	par_nom = {n: c for c, n in man["images"].items()}
	inconnus = [f for f in fichiers if f not in par_nom]
	if inconnus:
		raise SystemExit("ERREUR : pas dans le manifeste : " + ", ".join(inconnus))
	anciennes = os.path.join(DOSSIER, "anciennes")
	os.makedirs(anciennes, exist_ok=True)
	for f in fichiers:
		tige, ext = os.path.splitext(f)
		n = 1
		while os.path.exists(os.path.join(anciennes, f"{tige}_v{n}{ext}")):
			n += 1
		os.replace(os.path.join(TOWNS, f), os.path.join(anciennes, f"{tige}_v{n}{ext}"))
		cle = par_nom[f]
		del man["images"][cle]
		man.setdefault("noms_forces", {})[cle] = f
		print(f"  {f} → anciennes/{tige}_v{n}{ext}")
	_manifeste(man)
	print(f"{len(fichiers)} image(s) à refaire sous leur nom : lancer `avancer`.")


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return refaire([f.strip() for f in sys.argv[2].split(",") if f.strip()])
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer, "appliquer": appliquer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_nuit_fetes.py preparer|compter|avancer|appliquer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
