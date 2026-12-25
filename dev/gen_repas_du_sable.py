#!/usr/bin/env python
# dev/gen_repas_du_sable.py
# Le REPAS DU SABLE (Rome, 3 septembre, veille des grands jeux) — questionnaire de l'Auteur du 25/12/2026.
# Le sable du Colisée est réservé aux combattants et aux nettoyeurs ; ce soir-là seulement, qui a payé son
# jeton y descend. Modèle : la *cena libera*, repas public des gladiateurs la veille des jeux.
# Récit : docs/lore/monde/20261215_calendrier_des_fetes.md § Le Repas du sable.
#
# Ce que le lot pose :
#   · `event:rome_repas_du_sable` (un jour), dont l'image est celle de la foule descendue sur le sable ;
#   · le SABLE (`lieu:sable_du_colisee`), sous-lieu du Colisée fermé hors fête ET sans jeton, et sa connexion ;
#   · Tullia, qui vend le jeton dans le Colisée dès trois jours avant, à prix fixe ;
#   · sur le sable : Carpophore (nettoyeur), Achillia (gladiatrice), Vettius (parieur), Quinta (enfant) ;
#   · trois énigmes de paris, une par édition (`event.enigmes`), proposées par Vettius ;
#   · la fiole de sable (souvenir : un cran de relation à Rome), donnée UNE fois à qui a vu juste.
#
# Delta seul, contre le dump le plus récent. Le Colisée est RELU : il ne reçoit que Tullia, le tag
# `ouvert_nuit` (elle vend aussi la nuit) et la vue des gradins, à la place de l'image réservée à la fête. Un doc du lot déjà en base y fait foi (rien n'est effacé).
#
#   python dev/gen_repas_du_sable.py [dump.json]   → jsons/repas_du_sable_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

SORTIE = os.path.join(RACINE, "jsons", "repas_du_sable_a_importer.json")
TOWNS = os.path.join(RACINE, "templates", "resources", "towns")
PNJ_DIR = os.path.join(RACINE, "templates", "resources", "pnj")

ROME = "lieu:rome"
COLISEE = "lieu:colisee"
SABLE = "lieu:sable_du_colisee"
LIEN = "link:colisee_to_sable_du_colisee"
E_REPAS = "event:rome_repas_du_sable"
JETON = "item:jeton_du_sable"
FIOLE = "item:souvenir_repas_du_sable"
PRIX_JETON = 100          # deux nuits d'auberge : il faut avoir pu se le payer
VENTE_JOURS_AVANT = 3     # Tullia s'installe trois jours de Telluris avant le repas

IMAGE_SABLE = "colisee_de_rome01.webp"
IMAGE_GRADINS = "colisee_gradins01.webp"    # image ORDINAIRE du Colisée (dev/gen_images_colisee.py)

TULLIA = "pnj:tullia_des_jetons"
CARPOPHORE = "pnj:carpophore_le_nettoyeur"
ACHILLIA = "pnj:achillia"
VETTIUS = "pnj:vettius_le_parieur"
QUINTA = "pnj:quinta_du_sable"
PORTRAITS = {
	TULLIA: "marchande_de_jetons_hobbit_f_colisee01.webp",
	CARPOPHORE: "nettoyeur_nain_m_colisee01.webp",
	ACHILLIA: "gladiatrice_elfe_f_colisee01.webp",
	VETTIUS: "parieur_humain_m_colisee01.webp",
	QUINTA: "enfant_hobbit_f_colisee01.webp",
}
SUR_LE_SABLE = (CARPOPHORE, ACHILLIA, VETTIUS, QUINTA)

EN_FETE = {"event": {"id": E_REPAS}}
VENTE_OUVERTE = {"event": {"id": E_REPAS, "dans_jours": VENTE_JOURS_AVANT}}


def choix(id_, label, suite=None, **autres):
	c = {"id": id_, "label": label}
	if suite:
		c["next"] = suite
	c.update(autres)
	return c


def noeud(texte, *les_choix):
	return {"texte": texte, "choix": list(les_choix)}


REVENIR = choix("retour", "Revenir.", "accueil")
PARTIR = choix("fin", "(S'éloigner.)", "fin")


def pnj(pid, nom, race, description, noeuds, **autres):
	d = {"_id": pid, "type": "pnj", "nom": nom, "race": race, "vocation": None, "portrait": PORTRAITS[pid],
		 "description": description, "dialogue": {"noeud_depart": "accueil", "noeuds": noeuds}}
	d.update(autres)
	return d


def entree(pid, condition):
	return {"character": pid, "portrait": PORTRAITS[pid], "probabilite": 1, "conditions": [condition]}


# ─── Lieu, connexion, objets ────────────────────────────────────────────────────────────

LIEU_SABLE = {
	"_id": SABLE, "type": "lieu", "label": "Le sable du Colisée", "categorie": "arene", "lieu_parent": ROME,
	"image": IMAGE_SABLE, "tags": ["fete"],
	"texte": "Le sable est plus profond qu'il n'en a l'air de là-haut. On y marche lentement, et tout le monde finit par "
			 "regarder ses pieds. Derrière les grilles, des formes vont et viennent. Contre le mur, un rang de piques "
			 "plus hautes qu'un ogre ; à côté, un tas de chaîne que personne n'enjambe.",
	"acces": {"gardien": TULLIA, "cycle": 1,
			  "refus": "Une corde rouge barre l'escalier qui descend. Le sable est aux combattants et aux nettoyeurs. On "
					   "ne l'ouvre qu'un soir l'an, et il faut un jeton.",
			  "conditions": [EN_FETE, {"item": {"item": JETON}}]},
	"pnj": [entree(p, EN_FETE) for p in SUR_LE_SABLE],
}

CONNEXION = {
	"_id": LIEN, "type": "connection",
	# ⚠️ Le label d'un nœud est le bouton lu à l'AUTRE bout (CLAUDE.md, 11 bis).
	"nodes": [{"lieu": COLISEE, "pos": [0, 0], "label": "Remonter dans les gradins"},
			  {"lieu": SABLE, "pos": [0, 0], "label": "Descendre sur le sable"}],
	"metadata": {"type": "chemin", "status": "ouvert"},
}

ITEM_JETON = {
	"_id": JETON, "type": "item", "nom": "Jeton du sable", "categorie": "document", "sous_categorie": "jeton",
	"icon": "🦴", "rarete": "commun", "slots": [], "poids": 0.1, "tags": ["quete", "fete"],
	"description": "Un disque d'os poli, un numéro gravé d'un côté, une vague de sable de l'autre. Il ouvre l'escalier de "
				   "l'arène le soir du Repas du sable, et vous garde la même place d'une année sur l'autre.",
}

ITEM_FIOLE = {
	"_id": FIOLE, "type": "item", "nom": "Fiole de sable de l'arène", "categorie": "document",
	"sous_categorie": "souvenir", "icon": "⏳", "rarete": "commun", "slots": [], "poids": 0.1, "tags": ["souvenir"],
	"souvenir": {"cite": ROME},
	"description": "Du sable du Colisée dans un verre épais, bouché à la cire. Il est presque blanc. Dans le fond, quelques "
				   "grains ne le sont pas. Un Romain qui la voit à votre ceinture sait où vous étiez la veille des jeux.",
}


# ─── Énigmes de paris : une par édition ─────────────────────────────────────────────────

ENIGME_BANC = "enigme:repas_du_sable_le_banc"
ENIGME_ARMES = "enigme:repas_du_sable_les_mains"
ENIGME_CAGE = "enigme:repas_du_sable_la_cage"
ENIGMES = (ENIGME_BANC, ENIGME_ARMES, ENIGME_CAGE)


def compagnon(quand, vocation, texte):
	return {"quand": quand, "qui": {"vocation": vocation}, "texte": texte}


def enigme(eid, nom, famille, texte, elements, solution, reussite, echec, commentaires):
	return {"_id": eid, "type": "enigme", "nom": nom, "famille": famille, "lieux": [SABLE], "texte": texte,
			"elements": elements, "solution": solution, "reussite": reussite, "echec": echec,
			"commentaires": commentaires, "conditions": [{"event": {"id": E_REPAS, "enigme": eid}}]}


DOCS_ENIGMES = [
	enigme(ENIGME_BANC, "Le banc des trois", "deduction",
		"Trois combattants mangent au bout de la même table. « L'un des trois n'a rien dit au médecin », souffle Vettius. "
		"« Je veux savoir lequel avant de poser ma bourse. »",
		{"indices": [
			{"id": "gauche", "label": "La main qui tient le pain", "fait": "L'homme au filet mange de la main gauche. Sa main droite reste sous la table."},
			{"id": "corne", "label": "Ses paumes, quand il se lève", "fait": "La corne est épaisse à droite, presque absente à gauche. C'est de la droite qu'il tient son trident."},
			{"id": "bandage", "label": "Le bandage de son voisin", "fait": "Une bande propre autour de la cuisse, un nœud de médecin. Il va chercher du pain à grands pas et revient sans y penser."},
			{"id": "coupe", "label": "La coupe pleine du troisième", "fait": "Il n'a pas bu une goutte. Le serviteur ne s'arrête même plus devant lui."},
			{"id": "gobelet", "label": "Le gobelet renversé", "fait": "L'homme au filet a voulu le prendre à droite. Les doigts ne se sont pas refermés."},
		], "conclusions": [
			{"id": "voisin", "label": "Celui au bandage : sa cuisse le lâchera."},
			{"id": "filet", "label": "L'homme au filet : sa main droite ne serre plus."},
			{"id": "sobre", "label": "Celui qui ne boit pas : il est malade."},
		]},
		{"conclusion": "filet", "indices": ["gauche", "corne", "gobelet"], "seuil": 2},
		"La main droite, donc. L'homme au filet suit votre regard, et la ramène lentement sur ses genoux. Il secoue la tête, "
		"à peine. Vettius a déjà refermé sa bourse. « Je ne parierai pas contre lui », dit-il. « Je ne parierai pas du tout. »",
		"Vettius fait la moue. « Non. Celui-là, le médecin l'a vu, ou il n'y a rien à voir. »",
		[compagnon("examen:bandage", "pretre", "Un nœud de médecin. Celui-là, on s'en est occupé."),
		 compagnon("examen:corne", "guerrier", "On ne change pas de main la veille.")]),
	enigme(ENIGME_ARMES, "Quatre paires de mains", "association",
		"Quatre combattants dînent sans leurs armes : elles restent au râtelier jusqu'au matin. « Dites-moi qui porte quoi », "
		"dit Vettius. « Les mains ne savent pas mentir. »",
		{"gauche": [
			{"id": "corde", "texte": "Des brûlures de corde en travers d'une paume, et l'épaule nue du même côté."},
			{"id": "deux", "texte": "Deux avant-bras aussi épais l'un que l'autre, la même corne dans les deux paumes."},
			{"id": "tibia", "texte": "Une épaule plus basse que l'autre, et un vieux bleu au tibia, droit comme une règle."},
			{"id": "genoux", "texte": "L'intérieur des genoux poli comme du cuir, et la démarche de quelqu'un qui préférerait ne pas marcher."},
		], "droite": [
			{"id": "bouclier", "texte": "Le grand bouclier et le glaive."},
			{"id": "monture", "texte": "La lance, et un cheval à l'écurie."},
			{"id": "filet", "texte": "Le filet et le trident."},
			{"id": "lames", "texte": "Deux lames courtes, rien pour se couvrir."},
		]},
		{"paires": {"corde": "filet", "deux": "lames", "tibia": "bouclier", "genoux": "monture"}, "seuil": 3},
		"Au bout de la table, quelqu'un a entendu et rit : « Montrez-moi les vôtres, maintenant. » Vettius les regarde aussi, "
		"vos mains. Un peu trop longtemps.",
		"« Regardez mieux », dit Vettius. « Où ça frotte, où ça pèse. »",
		[compagnon("ouverture", "guerrier", "Un bouclier, ça se porte du matin au soir. Ça finit par se voir."),
		 compagnon("echec", "voleur", "Une corde qui file brûle toujours la main qui retient.")]),
	enigme(ENIGME_CAGE, "La cage de demain", "deduction",
		"Trois cages occupées sous le mur. « L'ordre des bêtes est secret », dit Vettius. « Celle qui ouvre demain est là, "
		"derrière une de ces grilles. Les nettoyeurs le savent. Regardez leurs gestes. »",
		{"indices": [
			{"id": "os", "label": "Devant le lion", "fait": "Des os encore rouges. Il dort sur le flanc, le ventre plein."},
			{"id": "auge", "label": "Devant la manticore", "fait": "L'auge a été raclée. De l'eau fraîche, rien d'autre. Elle marche d'un mur à l'autre."},
			{"id": "chaine", "label": "La chaîne au sol", "fait": "On l'a graissée et lovée devant la grille de la manticore, le crochet vers la porte."},
			{"id": "ours", "label": "Devant l'ours", "fait": "Un nettoyeur, à genoux, lui retire quelque chose de la patte à travers les barreaux. L'ours se laisse faire."},
			{"id": "paille", "label": "La paille de l'ours", "fait": "Neuve, épaisse, pour plusieurs jours."},
		], "conclusions": [
			{"id": "lion", "label": "Le lion."},
			{"id": "manticore", "label": "La manticore."},
			{"id": "ours", "label": "L'ours."},
		]},
		{"conclusion": "manticore", "indices": ["auge", "chaine"], "seuil": 2},
		"On ne nourrit pas celle qui ouvre, et l'on prépare déjà de quoi la ramener. La manticore s'est arrêtée de marcher. "
		"Elle vous regarde, vous. Un nettoyeur tire un rideau devant la grille.",
		"« On ne fait pas ça à une bête qui ouvre », dit Vettius. « Cherchez encore. »",
		[compagnon("examen:os", "forestier", "Repu, il ne chassera pas avant deux jours."),
		 compagnon("examen:auge", "forestier", "La faim. C'est fait exprès.")]),
]


# ─── Personnages ────────────────────────────────────────────────────────────────────────

PNJ_TULLIA = pnj(TULLIA, "Tullia", "hobbit",
	"Une hobbit au foulard rouge, assise sous une arcade du Colisée, une planche de jetons d'os sur les genoux.",
	{
		"accueil": noeud(
			"Une hobbit au foulard rouge passe un jeton d'os sur sa manche, le regarde, le raccroche à sa planche. Derrière "
			"elle, une corde barre l'escalier qui descend.",
			choix("sable", "« Qu'est-ce qu'il y a derrière la corde ? »", "sable"),
			choix("prix", "« Combien, le jeton ? »", "prix"),
			choix("numero", "« Pourquoi des numéros ? »", "numero"), PARTIR),
		"sable": noeud(
			"« Le sable. Les combattants, les nettoyeurs, et personne d'autre. » Elle tapote la corde. « Sauf le soir du Repas, "
			"la veille des grands jeux. On dresse des tables, on ouvre l'escalier, et on descend voir de près ceux qu'on "
			"regardera de loin le lendemain. »",
			choix("prix", "« Combien, le jeton ? »", "prix"),
			choix("nettoyeurs", "« Les nettoyeurs ? »", "nettoyeurs"), REVENIR),
		"nettoyeurs": noeud(
			"« Quand la bête gagne, il faut bien que quelqu'un la rentre. » Elle souffle sur un jeton. « Mon frère faisait ça. "
			"Demandez-leur la chaîne, ils aiment bien la montrer. »", REVENIR),
		"prix": noeud(
			"« Cent cuivres. Ceux d'en haut trouvent que c'est donné. » Elle regarde vos bottes. « Ceux d'en bas se cotisent, et "
			"tirent au sort celui qui descend. »",
			choix("acheter", "Acheter un jeton du sable.",
				  action={"service": "vente", "op": "acheter", "item": JETON}), REVENIR),
		"numero": noeud(
			"« C'est votre place à table. La même tous les ans, alors ne le perdez pas. » Elle en montre un, jauni, percé, pendu à "
			"part. « Le quarante et un. Trois générations qu'il descend. »", REVENIR),
		"vendu": noeud(
			"Elle décroche un jeton sans choisir et vous le pose dans la paume. « Gardez-le au fond du sac. Le soir du Repas, "
			"l'escalier vous connaîtra. »", REVENIR, PARTIR),
		"sans_fonds": noeud("Elle compte des yeux, plus vite que vous. « Il en manque. Les gradins, eux, sont là toute l'année. »",
							REVENIR),
		"trop_charge": noeud("« Vous ne tiendriez pas un jeton de plus. Posez donc quelque chose. »", REVENIR),
	},
	services={"vente": {"articles": [{"item": JETON, "cout_cuivre": PRIX_JETON}],
						"noeuds": {"fait": "vendu", "sans_fonds": "sans_fonds", "trop_charge": "trop_charge"}}})

PNJ_CARPOPHORE = pnj(CARPOPHORE, "Carpophore", "nain",
	"Un nain aux bras couverts de griffures, gladiateur et chef des nettoyeurs du Colisée.",
	{
		"accueil": noeud(
			"Un nain au crâne rasé tient une pique trois fois haute comme lui. Il s'est placé entre les tables et les grilles, et "
			"il n'a pas l'air de s'en rendre compte.",
			choix("metier", "« C'est vous, les nettoyeurs ? »", "metier"),
			choix("chaine", "« À quoi sert la chaîne ? »", "chaine"),
			choix("piques", "« Pourquoi des piques si longues ? »", "piques"),
			choix("soir", "« Vous ne mangez pas ? »", "soir"), PARTIR),
		"metier": noeud(
			"« C'est les gradins qui disent ça. » Il gratte une croûte sur son avant-bras. « Quand un gladiateur gagne, on "
			"l'applaudit. Quand c'est la bête, on nous ouvre la porte. On est quatre, parfois six. On la rentre vivante. Elle a "
			"gagné, elle. »",
			choix("lui", "« Et celui qui a perdu ? »", "lui"), REVENIR),
		"lui": noeud(
			"« On passe devant. » Il change la pique de main. « On met les piques entre elle et lui, et on ne le regarde pas. "
			"Après, on y retourne. »", REVENIR),
		"chaine": noeud(
			"Il en soulève un maillon du bout du pied. Des rainures y courent, et luisent un instant. « Une bête lancée, ça "
			"casse le fer. Celle-là, il y a quelqu'un derrière la grille qui la tient aussi, sans la toucher. Une mage. Tant "
			"qu'elle parle, la chaîne tient. » Il la repose sans bruit. « Alors on ne lui parle pas. »", REVENIR),
		"piques": noeud(
			"« Les bouts sont ronds, touchez. On ne la blesse pas, on lui montre où est la porte. » Il mesure la pique du regard. "
			"« La longueur, c'est pour la manticore. Avant, elles étaient plus courtes. »", REVENIR),
		"soir": noeud(
			"« Ce soir, on leur donne ce qu'ils veulent, à ceux qui combattent. Du paon, du vin, n'importe quoi. Nous, on mange "
			"après la fermeture. » Un choc sourd contre une grille ; il a déjà tourné la tête. « Faut bien que quelqu'un "
			"écoute. »", REVENIR),
	})

PNJ_ACHILLIA = pnj(ACHILLIA, "Achillia", "elfe",
	"Une gladiatrice elfe, assise au bout de la longue table, qui combat demain.",
	{
		"accueil": noeud(
			"Une elfe aux tresses serrées est assise au bout de la table. Des inconnus défilent, lui touchent l'épaule pour la "
			"chance, repartent. Son assiette est pleine.",
			choix("assiette", "« Vous n'avez rien mangé. »", "assiette"),
			choix("toucher", "« Ça ne vous gêne pas, tous ces gens ? »", "toucher"),
			choix("demain", "« Vous combattez quoi, demain ? »", "demain"),
			choix("nettoyeurs", "« Vous connaissez les nettoyeurs ? »", "nettoyeurs"), PARTIR),
		"assiette": noeud(
			"« C'est pour les petits, après. » Elle désigne du menton trois enfants assis sous la table d'à côté. « Le ventre plein, "
			"on tombe plus lourd. »", REVENIR),
		"toucher": noeud(
			"Une femme lui effleure la manche, rougit, s'enfuit presque. « Ils ont payé cent cuivres. » Elle remet sa manche "
			"droite. « Demain, ils crieront mon nom. Ce soir, il y en a deux qui me l'ont demandé. »", REVENIR),
		"demain": noeud(
			"« On ne nous le dit pas. » Elle regarde les grilles, l'une après l'autre. « Ce matin, il y en a une qu'ils n'ont pas "
			"nourrie. »", REVENIR),
		"nettoyeurs": noeud(
			"« Carpophore m'a sortie d'ici, une fois. La bête avait gagné. » Elle passe un doigt sur la cicatrice de sa joue. « Il a "
			"mis sa pique entre nous. Il n'aurait pas dû passer si près. On n'en a jamais parlé. »", REVENIR),
	})


def _pari(eid, cle, label):
	"""L'énigme de CETTE édition : la proposer, puis en réclamer le prix (une fois, `une_fois`)."""
	edition = {"id": E_REPAS, "enigme": eid}
	return [
		choix(f"pari_{cle}", label, f"parole_{cle}", condition={"event": edition, "enigme_resolue": {"id": eid, "attendu": False}},
			  enigme=eid),
		choix(f"prix_{cle}", "« J'avais vu juste. »", condition={"event": edition, "enigme_resolue": {"id": eid}, "don_recu": False},
			  action={"service": "don"}),
	]


PNJ_VETTIUS = pnj(VETTIUS, "Vettius", "humain",
	"Un parieur de Rome, trois bourses à la ceinture, qui regarde les gens marcher.",
	{
		"accueil": noeud(
			"Un homme à la courte barbe noire regarde les combattants marcher. Pas leurs visages. Leurs genoux.",
			*_pari(ENIGME_BANC, "banc", "« Vous cherchez quelque chose ? »"),
			*_pari(ENIGME_ARMES, "armes", "« Vous cherchez quelque chose ? »"),
			*_pari(ENIGME_CAGE, "cage", "« Vous cherchez quelque chose ? »"),
			choix("paris", "« Vous pariez gros ? »", "paris"),
			choix("loges", "« Et ceux des loges ? »", "loges"),
			choix("fiole", "« J'ai toujours la fiole. »", "fiole", condition={"don_recu": True}), PARTIR),
		"parole_banc": noeud("« Je cherche celui qui ment à son médecin. Le banc, là-bas. Prenez votre temps, ils ne vont nulle "
							 "part. »", REVENIR),
		"parole_armes": noeud("« Je cherche qui porte quoi. Regardez leurs mains, et dites-moi. »", REVENIR),
		"parole_cage": noeud("« Je cherche qui ouvre, demain. Les cages, là-bas. Ne passez pas la main. »", REVENIR),
		"paris": noeud(
			"« Trois bourses. Celle que je peux perdre, celle que je ne dois pas perdre, et celle que ma femme croit perdue. » Il "
			"les touche dans l'ordre. « On ne se trompe jamais de bourse. On se trompe d'homme. »", REVENIR),
		"loges": noeud(
			"« Là-haut ? Ils parient des domaines, et ils ne descendent pas. » Il ramasse une pincée de sable, la laisse couler. "
			"« C'est pour ça qu'ils perdent. »", REVENIR),
		"remise": noeud(
			"Il vous tend une fiole de verre bouchée à la cire, pleine de sable. « Celui d'ici. Portez-la à la ceinture : à Rome, "
			"on vous fera un meilleur prix, et on vous demandera qui a gagné. » Il hésite. « Ne la secouez pas trop. »", REVENIR),
		"remise_pleine": noeud("« Avec tout ce que vous portez ? Faites de la place, je vous la garde. »",
							   REVENIR),
		"fiole": noeud("Il la regarde à contre-jour. « Le mien vient d'avant mon père. On ne sait plus qui c'est, au fond. »", REVENIR),
	},
	services={"don": {"item": FIOLE, "quantite": 1, "cout_cuivre": 0, "une_fois": True,
					  "noeuds": {"fait": "remise", "sans_fonds": "remise", "trop_charge": "remise_pleine"}}})

PNJ_QUINTA = pnj(QUINTA, "Quinta", "hobbit",
	"Une petite hobbit de huit ans, descendue sur le sable avec le jeton de toute sa rue.",
	{
		"accueil": noeud(
			"Une petite hobbit est accroupie devant le tas de chaîne, un doigt tendu. Le doigt ne bouge pas. Le maillon non plus.",
			choix("chaine", "« Tu peux la toucher, tu sais. »", "chaine"),
			choix("jeton", "« Qui t'a payé ton jeton ? »", "jeton"),
			choix("bete", "« Tu n'as pas peur des bêtes ? »", "bete"), PARTIR),
		"chaine": noeud(
			"« Le nain a dit oui. Ma sœur a dit que ça brûle. » Elle réfléchit. « Vous d'abord. »",
			choix("toucher", "(Poser la main sur le maillon.)", "toucher"), REVENIR),
		"toucher": noeud(
			"Le fer est tiède, et il bat, très lentement. La petite pose sa main à côté de la vôtre et compte tout bas. « C'est la "
			"dame qui parle dedans », dit-elle.", REVENIR),
		"jeton": noeud(
			"« Toute la rue. On a tiré une paille. » Elle ouvre le poing : le jeton y a laissé sa marque. « Je dois tout raconter. "
			"Même ce qui sent mauvais. »", REVENIR),
		"bete": noeud(
			"« Celle du fond, elle fait que marcher. » Elle fait marcher deux doigts dans le sable, aller, retour, aller. « Moi "
			"aussi, je fais ça, quand on m'enferme. »", REVENIR),
	})

EVENT = {
	"_id": E_REPAS, "type": "event", "nom": "Repas du sable", "categorie": "commemoration", "cite": ROME,
	"lieux": [COLISEE, SABLE], "debut": {"mois": 9, "jour": 3}, "duree_jours": 1, "recurrence": {"annees": 1},
	"quetes": [], "souvenir": FIOLE, "enigmes": list(ENIGMES),
	"carnet": "Vous avez marché sur le sable du Colisée, la veille des grands jeux.",
	"annonce": "Au Colisée, on a dressé des tables sur le sable : ce soir, qui a son jeton mange avec ceux qui combattront "
			   "demain.",
	"rumeurs": [
		"Le trois septembre, au Colisée, on ouvre l'escalier du sable. Cent cuivres. Ma rue s'est cotisée, et c'est la petite "
		"Quinta qui a tiré la bonne paille.",
		"On leur sert tout ce qu'ils demandent, la veille des jeux. L'an dernier, il y en a un qui a voulu des lentilles, "
		"comme chez sa mère.",
		"Quand c'est la bête qui gagne, les gradins se taisent, et les nettoyeurs entrent. J'aime mieux regarder ailleurs. On "
		"n'entend que la chaîne.",
	],
	"ambiances": [
		"De longues tables ont été dressées sur le sable. D'un côté mangent ceux qui combattront demain ; de l'autre, ceux qui "
		"ont payé pour les voir manger. On se passe le pain.",
		"Un nettoyeur ratisse derrière les visiteurs, pas à pas, et efface leurs traces. Il ne lève pas la tête.",
		"Trois petits hobbits courent les bras en l'air jusqu'au milieu de l'arène, saluent les gradins, et s'arrêtent net. "
		"Là-haut, quelqu'un a applaudi.",
		"Une bête souffle derrière une grille. Les conversations tombent d'un coup, puis reprennent, un ton plus haut.",
	],
	"images": {SABLE: [IMAGE_SABLE]},
}

NEUFS = [EVENT, LIEU_SABLE, CONNEXION, ITEM_JETON, ITEM_FIOLE, *DOCS_ENIGMES,
		 PNJ_TULLIA, PNJ_CARPOPHORE, PNJ_ACHILLIA, PNJ_VETTIUS, PNJ_QUINTA]


# ─── Assemblage ─────────────────────────────────────────────────────────────────────────

def sans_rev(doc: dict) -> dict:
	return {k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"}


def colisee(doc: dict) -> dict:
	"""Le Colisée RELU, avec Tullia en fin de présence son comptoir ouvert la nuit et la vue des gradins (une
	image choisie depuis par l'Auteur est gardée)."""
	d = sans_rev(doc)
	if d.get("image") == IMAGE_SABLE:
		d["image"] = IMAGE_GRADINS
	if all(e.get("character") != TULLIA for e in d.get("pnj") or []):
		d.setdefault("pnj", []).append(entree(TULLIA, VENTE_OUVERTE))
	if "ouvert_nuit" not in (d.get("tags") or []):
		d["tags"] = list(d.get("tags") or []) + ["ouvert_nuit"]
	return d


def images_manquantes() -> list:
	out = [i for i in (IMAGE_SABLE, IMAGE_GRADINS) if not os.path.isfile(os.path.join(TOWNS, i))]
	return out + [p for p in PORTRAITS.values() if not os.path.isfile(os.path.join(PNJ_DIR, p))]


def generer(par_id: dict) -> list:
	"""Le lot COMPLET (avant le filtre du delta) — refuse sur toute faute."""
	from utils import calendrier, enigmes, lint_dialogues
	for did in (ROME, COLISEE):
		if did not in par_id:
			sys.exit(f"ERREUR : {did} absent du dump")
	fautes = calendrier.fautes_event(EVENT)
	for e in DOCS_ENIGMES:
		fautes += [f"{e['_id']} : {x}" for x in enigmes.valider_enigme(e)]
	for d in NEUFS:
		if d["_id"] in par_id and par_id[d["_id"]].get("type") != d["type"]:
			fautes.append(f"collision d'_id : {d['_id']}")
	docs = [sans_rev(par_id.get(d["_id"]) or d) for d in NEUFS] + [colisee(par_id[COLISEE])]
	lint = lint_dialogues.analyser([d for d in docs if d["type"] == "pnj"])
	fautes += [str(t) for t in lint["trouvailles"]] if lint["erreurs"] else []
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	return docs


def delta(docs: list, par_id: dict) -> list:
	return [d for d in docs if sans_rev(par_id.get(d["_id"]) or {}) != d]


def main(argv):
	dumps = argv or sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1:]
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	with open(dumps[0], encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = delta(generer(par_id), par_id)
	manque = images_manquantes()
	if manque:
		sys.exit("ERREUR : images absentes (python dev/gen_images_repas_du_sable.py avancer) : " + ", ".join(manque))
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv[1:])
