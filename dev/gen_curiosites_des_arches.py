#!/usr/bin/env python
# dev/gen_curiosites_des_arches.py
# Les Curiosités des Arches (Lutècia, 1er – 10 octobre) étoffées — demande du 19/12/2026 : la fête
# n'avait que son image, sa musique, deux ambiances et l'offre de Villard. Récit de la fête :
# docs/lore/monde/20261215_calendrier_des_fetes.md § Les Curiosités des Arches (le jury de Villard,
# les trouvailles des donjons montrées au peuple, l'institut qui RACHÈTE parfois une pièce pour les
# Archives des Seuils). Premier lot de la fête : dev/gen_events.py.
#
# Ce que le lot pose :
#   · la SALLE DES CURIOSITÉS (`lieu:salle_des_curiosites`), sous-lieu de la Cour des Arches fermé
#     hors fête par une barrière `event` (comme la plaine du Lendit), et sa connexion ;
#   · quatre PNJ présents PENDANT la fête seulement, dans la salle : Athanasius Kircher (Architecte,
#     une théorie sur tout, souvent fausse), Ole Worm (savant du Nord, qui expose une « corne de
#     licorne » qu'il dit être une dent), Gabriel Naudé (archiviste, RACHAT pour les Archives des
#     Seuils, au-dessus du marché) et Bertille (une enfant de la foule) — personnages réels adaptés ;
#   · le CONCOURS du jury : Villard tire une trouvaille parmi quatre à chaque passage (`offres`),
#     la tête de gargouille d'avant comprise ; la plus étrange (la tête du Gévaudan) vaut le PRIX,
#     un ruban (`item:souvenir_prix_des_curiosites`, une seule fois) ;
#   · six ambiances de plus, une rumeur, la salle parmi les `lieux` de la fête (musique, ambiance).
# Le choix du joueur : montrer sa trouvaille au jury (XP, souvenir, prix) ou la vendre aux Archives
# (plus de cuivre, et elle n'est jamais revue).
#
# Delta seul, contre le dump le plus récent : l'événement et Villard sont RELUS et reçoivent leur
# ajout ; la salle, sa connexion, le ruban et les quatre PNJ déjà en base y font foi (`de_la_base` :
# seul le rachat de Naudé suit le marché). Une fois le lot importé, son fichier se supprime : réimporté
# plus tard, il effacerait ce qu'on a ajouté depuis (la trace des Grigori de Villard, 20/12). ⚠️ dev/gen_events.py ne se rejoue plus sur les Curiosités : il réécrit l'événement de zéro
# (sans ses images ni ce lot) et remet l'offre unique de Villard.
#
#   python dev/gen_curiosites_des_arches.py [dump.json]   → jsons/curiosites_des_arches_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

SORTIE = os.path.join(RACINE, "jsons", "curiosites_des_arches_a_importer.json")
TOWNS = os.path.join(RACINE, "templates", "resources", "towns")
PNJ_DIR = os.path.join(RACINE, "templates", "resources", "pnj")

LUTECIA = "lieu:lutecia"
COUR = "lieu:la_cour_des_arches"
SALLE = "lieu:salle_des_curiosites"
E_CURIOSITES = "event:lutecia_curiosites_des_arches"
VILLARD = "pnj:villard_de_honnecourt"
KIRCHER = "pnj:athanasius_kircher"
WORM = "pnj:ole_worm"
NAUDE = "pnj:gabriel_naude"
BERTILLE = "pnj:bertille_des_curiosites"

IMAGE_SALLE = "salle_des_curiosites_lutecia01.webp"
PORTRAITS = {
	KIRCHER: "architecte_elfe_m_curiosites01.webp",
	WORM: "savant_ogre_m_curiosites01.webp",
	NAUDE: "archiviste_hobbit_m_curiosites01.webp",
	BERTILLE: "enfant_felin_f_curiosites01.webp",
}


def acces_event(refus: str) -> dict:
	return {"refus": refus, "cycle": 1, "conditions": [{"event": {"id": E_CURIOSITES}}]}


def present_pendant_la_fete(pid: str) -> dict:
	return {"character": pid, "portrait": PORTRAITS[pid], "probabilite": 1,
			"conditions": [{"event": {"id": E_CURIOSITES}}]}


# ─── La salle ───────────────────────────────────────────────────────────────────────────

def salle() -> dict:
	return {"_id": SALLE, "type": "lieu", "label": "La salle des Curiosités",
			"categorie": "institut_des_architectes", "lieu_parent": LUTECIA, "image": IMAGE_SALLE,
			"tags": ["fete", "interieur"],
			"acces": acces_event("La porte du fond de la cour est fermée au loquet. Par la fente, on devine "
								 "des tables nues et des cloches de verre retournées, rangées par taille."),
			"pnj": [present_pendant_la_fete(p) for p in (KIRCHER, WORM, NAUDE, BERTILLE)]}


def connexion() -> dict:
	# Label d'un nœud = le bouton lu à L'AUTRE bout (CLAUDE.md § 11 bis).
	return {"_id": "link:la_cour_des_arches_to_salle_des_curiosites", "type": "connection",
			"nodes": [{"lieu": COUR, "pos": [0, 0], "label": "Retourner dans la cour"},
					  {"lieu": SALLE, "pos": [0, 0], "label": "Entrer dans la salle des Curiosités"}],
			"metadata": {"type": "institut_des_architectes", "status": "ouvert"}}


# ─── L'événement ────────────────────────────────────────────────────────────────────────

AMBIANCES = [
	"Sous une cloche, une main de pierre aux doigts trop longs. L'étiquette posée à côté a été raturée "
	"trois fois ; sous les ratures, trois noms différents.",
	"Un aventurier en manteau de route défend sa trouvaille devant le jury, les deux mains à plat sur la "
	"table. Villard ne dit rien. Il compte les écailles, une à une, du bout de son compas.",
	"Une odeur de cire chaude et de poussière de cristal flotte entre les tables. Au fond, une cage vide, "
	"la porte tordue vers l'extérieur ; on a reculé les bancs d'un bon pas tout autour.",
	"Deux Architectes se disputent à voix basse devant un bocal. L'un dit « une graine », l'autre dit « un "
	"œuf ». Dans le bocal, la chose s'est retournée depuis qu'ils sont là.",
	"Un vieux nain soulève son petit-fils pour qu'il voie la vitrine du haut. L'enfant pose le doigt sur le "
	"verre ; derrière, quelque chose pose une patte au même endroit.",
	"Une table reste vide sous sa lampe, au milieu de la salle. Une étiquette à bords dorés y attend, le "
	"nom laissé en blanc.",
]
RUMEUR = ("À la Cour des Arches, un petit archiviste rachète ce que le jury expose. Il paie mieux, paraît-il ; "
		  "mais rien de ce qu'il achète n'a jamais été revu.")


# ─── Le concours du jury (Villard) ──────────────────────────────────────────────────────

Q_GARGOUILLE = "quete:curiosites_des_arches_gargouille"   # l'offre d'avant (dev/gen_events.py), gardée
Q_GEVAUDAN = "quete:curiosites_des_arches_gevaudan"
Q_MIMIQUE = "quete:curiosites_des_arches_mimique"
Q_CORNE = "quete:curiosites_des_arches_corne"
PRIX = "item:souvenir_prix_des_curiosites"

RUBAN = {"_id": PRIX, "type": "item", "nom": "Ruban du jury des Curiosités", "categorie": "document",
		 "sous_categorie": "souvenir", "icon": "🎀", "rarete": "rare", "slots": [], "poids": 0.1,
		 "tags": ["souvenir"], "souvenir": {"cite": LUTECIA},
		 "description": "Un ruban de soie rouge, court, noué d'un nœud d'Architecte. Maître Villard en noue un "
						"autour de la cloche de la trouvaille la plus étrange de l'année, et en donne un second "
						"à qui l'a rapportée."}

# Trouvailles. Cuivre du jury écrit à la main (le coût de marché d'une carcasse ne dit rien de sa
# rareté : 250 cu pour une mimique) ; le collectionneur du Cabinet rachète déjà la tête du Gévaudan
# 3 800 cu, le jury donne moins en cuivre mais le prix, l'XP et le souvenir.
TROUVAILLES = [
	{"id": Q_GEVAUDAN, "titre": "Le prix des Curiosités",
	 "description": "Pendant les Curiosités des Arches, Maître Villard de Honnecourt promet le prix du jury à "
					"qui rapportera, entière, la tête de la Bête du Gévaudan : loup pour les uns, autre chose "
					"pour les autres.",
	 "item": "item:bete_du_gevaudan_tete", "xp": 200, "cuivre": 2500, "unique": True, "prix": True,
	 "propose": "Villard ouvre son carnet sur un croquis : une bête au long corps, la gueule trop large, la "
				"queue en fouet. « Le Gévaudan. Les uns disent loup, les autres disent autre chose, et personne "
				"n'en a jamais posé la tête entière sur cette table. » Il referme le carnet. « Celle-là, je lui "
				"donnerais le prix. »",
	 "accepte": "« Elle ne se laisse pas prendre, et le Gévaudan n'est pas à côté. Ramenez-la entière. »",
	 "remis": "Le jury fait silence autour de la table. Villard tourne autour de la tête, mesure la mâchoire "
			  "au compas, puis noue un ruban rouge autour de la cloche. Il vous en tend un second, plus court. "
			  "« Le prix. On en discutera toute l'année, et c'est très bien. »"},
	{"id": Q_MIMIQUE, "titre": "Un coffre qui mord",
	 "description": "Pendant les Curiosités des Arches, Maître Villard de Honnecourt veut une carcasse de "
					"mimique pour l'exposition : les Architectes jurent qu'aucun seuil n'en laisse passer.",
	 "item": "item:mimique", "xp": 150, "cuivre": 900, "unique": False,
	 "propose": "« Un coffre qui mord. » Villard frotte une vieille cicatrice sur le dos de sa main. « Les "
				"Architectes jurent qu'aucun seuil n'en laisse passer. Les aventuriers jurent le contraire. "
				"Apportez-m'en une carcasse, qu'on regarde dedans. »",
	 "accepte": "« Au fond des catacombes, il paraît qu'il y en a. Ne vous penchez pas pour ouvrir. »",
	 "remis": "Il fait ouvrir la carcasse sur la table, avec deux crochets et beaucoup de prudence. Les dents "
			  "sont plantées dans du bois. Il en prend un croquis, longtemps, sans un mot. Puis il écrit "
			  "l'étiquette, et laisse le nom en blanc."},
	{"id": Q_CORNE, "titre": "Une corne pour le jury",
	 "description": "Pendant les Curiosités des Arches, un savant du Nord affirme que les cornes de licorne sont "
					"des dents de bête marine. Maître Villard de Honnecourt veut une corne qu'on dit de licorne, "
					"pour les poser côte à côte.",
	 "item": "item:Corne_de_licorne", "xp": 120, "cuivre": 1800, "unique": False,
	 "propose": "« Le savant du Nord prétend que nos licornes sont des poissons. » Villard renifle. « Apportez-"
				"moi une corne qu'on dit de licorne, et on les mettra côte à côte. Le jury tranchera. Ou pas. »",
	 "accepte": "« À Camelot, on en vend, dit-on, à ceux qu'on y estime. Ailleurs, demandez aux apothicaires. »",
	 "remis": "Villard pose la corne à côté de la dent du savant du Nord. Les deux spirales tournent dans le "
			  "même sens. Le jury se penche, se redresse, et se divise à voix basse. Villard écrit l'étiquette "
			  "avec un point d'interrogation, puis il le gratte."},
]


def offre_trouvaille(t: dict) -> dict:
	rec = {"xp": t["xp"], "cuivre": t["cuivre"]}
	if t.get("prix"):
		rec["items"] = [{"item": PRIX, "poids": RUBAN["poids"]}]
	slug = t["id"].split("curiosites_des_arches_", 1)[1]
	return {"offre": {"id": t["id"], "titre": t["titre"], "description": t["description"], "item": t["item"],
					  "quantite": 1, "unique": t["unique"], "recompenses": rec},
			"noeuds": {"accepte": f"curiosites_{slug}_accepte", "partiel": "curiosites_partiel",
					   "remis": f"curiosites_{slug}_remis"}}


VERS_LA_SALLE = ("Il pointe le compas vers une porte, au fond de la cour. « Le reste est là-dedans. N'y touchez "
				 "à rien. »")


def avec_concours(doc: dict) -> dict:
	"""Villard relu : son offre unique devient la première des `offres`, puis les trouvailles."""
	doc = sans_rev(doc)
	apport = doc["services"]["apport"]
	premiere = apport["offres"][0] if apport.get("offres") else {"offre": apport["offre"], "noeuds": apport["noeuds"]}
	if premiere["offre"]["id"] != Q_GARGOUILLE:
		sys.exit(f"ERREUR : {VILLARD} : l'offre d'apport n'est plus celle des Curiosités")
	doc["services"]["apport"] = {"offres": [premiere] + [offre_trouvaille(t) for t in TROUVAILLES]}
	noeuds = doc["dialogue"]["noeuds"]
	cur = noeuds["curiosites"]
	if VERS_LA_SALLE not in cur["texte"]:
		cur["texte"] += " " + VERS_LA_SALLE
	choix = [c for c in cur["choix"] if c["id"] not in {"offre"} | {f"offre_{t['id'].rsplit('_', 1)[1]}" for t in TROUVAILLES}]
	propres = [{"id": "offre", "label": "« Il vous manque une pièce ? »", "next": "curiosites_propose",
				"condition": {"apport_offert": True, "offre": Q_GARGOUILLE}}]
	for t in TROUVAILLES:
		slug = t["id"].split("curiosites_des_arches_", 1)[1]
		propres.append({"id": f"offre_{slug}", "label": "« Il vous manque une pièce ? »",
						"next": f"curiosites_{slug}_propose", "condition": {"apport_offert": True, "offre": t["id"]}})
		noeuds[f"curiosites_{slug}_propose"] = {"texte": t["propose"], "choix": [
			{"id": "accepter", "label": "« Je vous la rapporte. »", "action": {"service": "apport", "op": "accepter"}},
			{"id": "plus_tard", "label": "« Pas maintenant. »", "next": "etabli"}]}
		noeuds[f"curiosites_{slug}_accepte"] = {"texte": t["accepte"],
												"choix": [{"id": "route", "label": "« J'y vais. »", "next": "fin"}]}
		noeuds[f"curiosites_{slug}_remis"] = {"texte": t["remis"],
											  "choix": [{"id": "fin", "label": "(Prendre congé.)", "next": "fin"}]}
	cur["choix"] = propres + choix
	depart = noeuds[doc["dialogue"]["noeud_depart"]]
	for c in depart["choix"]:
		if c["id"] == "curiosites_remettre":
			c["label"] = "Lui présenter {objet}."
	return doc


# ─── Les gens de la salle ───────────────────────────────────────────────────────────────

def _retour(label="Revenir.", cible="accueil"):
	return {"id": "retour", "label": label, "next": cible}


FIN = {"id": "fin", "label": "(Prendre congé.)", "next": "fin"}

PNJ_KIRCHER = {
	"_id": KIRCHER, "type": "pnj", "nom": "Athanasius Kircher", "race": "elfe", "vocation": "lettre",
	"portrait": PORTRAITS[KIRCHER],
	"description": "Architecte de l'Institut, qui a écrit sur le monde souterrain, sur la Tour de Babel et sur "
				   "les feux qui dorment sous les montagnes. Il a une explication pour chaque pièce de la salle, "
				   "et n'en change jamais devant témoin.",
	"dialogue": {"noeud_depart": "accueil", "noeuds": {
		"accueil": {"texte": "Un elfe très grand, en robe d'Architecte, se penche sur une vitrine au point d'y "
							 "poser le nez. Il parle avant même que vous l'ayez rejoint, comme s'il reprenait une "
							 "phrase laissée en l'air.",
					"choix": [{"id": "fleur", "label": "« Cette fleur noire ? »", "next": "fleur"},
							  {"id": "cristal", "label": "« Et ce cristal sans nom ? »", "next": "cristal"},
							  {"id": "corne", "label": "« Le savant du Nord dit que cette corne est une dent. »",
							   "next": "corne"},
							  FIN]},
		"fleur": {"texte": "« Elle suit la chaleur du mana, comme d'autres suivent le soleil. Regardez. » Il tend "
						   "la main devant la cloche. La fleur se détourne de lui, lentement, et revient vers vous. "
						   "Kircher retire sa main sans un mot, puis reprend, plus fort : « Vers votre mana, donc. "
						   "Le vôtre est plus chaud. »",
				  "choix": [_retour()]},
		"cristal": {"texte": "« Une couleur qui n'existe pas de ce côté-ci. Il est venu par un seuil, et il garde la "
							 "lumière de là-bas. » Il baisse la voix. « Le jury dira qu'il est fêlé. Le jury n'a pas "
							 "d'yeux. »",
					"choix": [_retour()]},
		"corne": {"texte": "Kircher rit, un peu trop longtemps. « Une dent ! Il a ouvert une bête des mers du Nord, "
						   "il y a trouvé une dent torse, et le voilà certain que toutes les licornes sont des "
						   "poissons. » Il effleure la vitrine. « On vend des licornes à Camelot. Je ne l'ai pas vu y "
						   "aller voir. »",
				  "choix": [_retour()]},
	}}}

PNJ_WORM = {
	"_id": WORM, "type": "pnj", "nom": "Ole Worm", "race": "ogre", "vocation": "lettre",
	"portrait": PORTRAITS[WORM],
	"description": "Médecin et collectionneur venu du Nord, qui expose aux Arches une partie de son cabinet. Il "
				   "n'accepte une chose pour vraie qu'après l'avoir ouverte.",
	"dialogue": {"noeud_depart": "accueil", "noeuds": {
		"accueil": {"texte": "Un ogre aux mains énormes range de minuscules osselets dans les cases d'un tiroir, un "
							 "par un, avec une pince. Devant lui, sous une cloche, une corne torse longue comme un "
							 "bras.",
					"choix": [{"id": "corne", "label": "« Une corne de licorne ? »", "next": "corne"},
							  {"id": "osselets", "label": "« Qu'est-ce que vous rangez ? »", "next": "osselets"},
							  FIN]},
		"corne": {"texte": "« Une dent. » Il ne lève pas les yeux. « Une bête des mers du Nord en porte une, une "
						   "seule, qui lui sort de la lèvre. Les pêcheurs de chez moi en rapportent ; les marchands "
						   "les vendent pour des cornes, à dix fois le prix. » Il pose la pince. « Je ne dis pas que "
						   "les licornes n'existent pas. Je dis que celle-ci n'en est pas une. »",
				  "choix": [_retour()]},
		"osselets": {"texte": "« Ce qui tombe du ciel les jours d'orage, dans les vallées de chez moi. » Il soulève "
							  "un osselet entre deux doigts : une mâchoire minuscule, avec ses dents. « On dit que les "
							  "nuages les font. Moi, je les ouvre. Ils ont un estomac. Un nuage n'en a pas besoin. »",
					 "choix": [_retour()]},
	}}}

# Rachat des Archives : item → ce que dit la liste de Naudé (une seule source : articles ET texte).
RACHAT = {
	"item:gargouille_tete": "une tête de gargouille",
	"item:mimique": "une carcasse de mimique",
	"item:Corne_de_licorne": "une corne qu'on dit de licorne",
}
FACTEUR_ARCHIVES = 1.5   # « elles paient mieux » : 1,5 × le plus haut du coût de marché et du cuivre du jury


def texte_liste() -> str:
	noms = list(RACHAT.values())
	return ", ".join(noms[:-1]) + " et " + noms[-1]


def prix_archives(marche, item: str, jury: dict) -> int:
	base = max(marche.cout_production_cuivre(item) or 0, jury.get(item, 0))
	return max(100, int(round(base * FACTEUR_ARCHIVES, -1)))


def jury_cuivre(villard: dict) -> dict:
	"""Cuivre que le jury paie par objet : l'offre d'avant (relue) et les trouvailles."""
	out = {t["item"]: t["cuivre"] for t in TROUVAILLES}
	ap = villard["services"]["apport"]
	for o in (ap.get("offres") or [{"offre": ap.get("offre")}]):
		if (o.get("offre") or {}).get("item"):
			out.setdefault(o["offre"]["item"], (o["offre"].get("recompenses") or {}).get("cuivre", 0))
	return out


def pnj_naude(marche, jury: dict) -> dict:
	articles = [{"item": it, "cout_cuivre": prix_archives(marche, it, jury)} for it in RACHAT]
	return {
		"_id": NAUDE, "type": "pnj", "nom": "Gabriel Naudé", "race": "hobbit", "vocation": "lettre",
		"portrait": PORTRAITS[NAUDE],
		"description": "Archiviste des Archives des Seuils. Il tient que rien ne doit être choisi d'avance pour "
					   "être gardé : on garde tout, et le temps fera le tri.",
		"services": {"rachat": {"articles": articles, "noeuds": {"fait": "vendu", "sans_objet": "rien"}}},
		"dialogue": {"noeud_depart": "accueil", "noeuds": {
			"accueil": {"texte": "Un hobbit en robe grise, assis derrière une petite table couverte de registres, "
								 "tient sa plume au-dessus d'une page sans écrire. Il regarde vos sacs plus que vous.",
						"choix": [{"id": "achat", "label": "« Vous achetez ? »", "next": "liste"},
								  {"id": "archives", "label": "« Qu'est-ce que les Archives en font ? »",
								   "next": "archives"},
								  FIN]},
			"liste": {"texte": "« Pour les Archives des Seuils. » Il pousse vers vous une liste d'une écriture "
							   "minuscule : " + texte_liste() + ". « Le jury expose, puis il rend. Les Archives "
							   "gardent. Et elles paient mieux. » Il trempe sa plume. « Ce que vous ne montrez pas à "
							   "Maître Villard, apportez-le-moi. »",
					  "choix": [{"id": "vendre", "label": "Lui laisser ce qui est sur la liste.",
								 "condition": {"rachat_possible": True},
								 "action": {"service": "rachat", "op": "vendre"}},
								_retour("« Je vais réfléchir. »")]},
			"archives": {"texte": "« Elles les rangent. » Il attend, comme si c'était une réponse entière. Puis : « On "
								  "ne sait pas aujourd'hui ce qui servira demain. Un jour, quelqu'un ouvrira un tiroir et "
								  "comprendra. Ce ne sera ni vous ni moi. »",
						 "choix": [_retour()]},
			"vendu": {"texte": "Il pèse chaque pièce, l'inscrit, la numérote, et ne compte l'argent qu'après. "
							   "« {objet}. {prix}. » Il souffle sur l'encre. « Vous ne les reverrez pas. Ce n'est pas "
							   "une menace : c'est le métier. »",
					  "choix": [_retour("« Bien. »")]},
			"rien": {"texte": "Il parcourt vos sacs du regard et revient à sa page. « Rien de ce qui manque aux "
							  "Archives. Revenez avec ce qui est sur la liste. »",
					 "choix": [_retour("« Une autre fois. »")]},
		}}}


PNJ_BERTILLE = {
	"_id": BERTILLE, "type": "pnj", "nom": "Bertille", "race": "felin", "vocation": None,
	"portrait": PORTRAITS[BERTILLE],
	"description": "Une enfant de Lutècia, nièce de la marchande de chandelles qui tient l'étal devant la Cour "
				   "pendant les Curiosités.",
	"dialogue": {"noeud_depart": "accueil", "noeuds": {
		"accueil": {"texte": "Une petite Félin de huit ou neuf ans, le nez contre une cloche de verre. Ses oreilles "
							 "pivotent vers vous ; le reste ne bouge pas.",
					"choix": [{"id": "regarde", "label": "« Qu'est-ce que tu regardes ? »", "next": "fleur"},
							  {"id": "seule", "label": "« Tu es venue seule ? »", "next": "seule"},
							  {"id": "bizarre", "label": "« Tu as vu quelque chose de bizarre ? »", "next": "cage"},
							  FIN]},
		"fleur": {"texte": "« La fleur. Elle me suit. » Elle fait un pas à gauche ; sous la cloche, la fleur noire "
						   "tourne avec elle. Un pas à droite, la fleur revient. « Le grand monsieur dit que c'est le "
						   "mana. Moi je crois qu'elle a faim. »",
				  "choix": [_retour()]},
		"seule": {"texte": "« Ma tante vend des chandelles, devant la porte. » Elle montre l'entrée sans quitter la "
						   "cloche des yeux. « Elle a dit pas toucher. J'ai pas touché. » Une petite marque de doigt, "
						   "sur le verre, dit autre chose.",
				  "choix": [_retour()]},
		"cage": {"texte": "Elle réfléchit, très sérieuse. « La cage du fond. Hier, elle était fermée. » Elle baisse "
						  "la voix. « Personne a rien dit. Ils ont juste reculé les bancs. »",
				 "choix": [_retour()]},
	}}}


# ─── Assemblage ─────────────────────────────────────────────────────────────────────────

def sans_rev(doc: dict) -> dict:
	d = copy.deepcopy(doc)
	d.pop("_rev", None)
	return d


def avec_fete(event: dict) -> dict:
	e = sans_rev(event)
	if SALLE not in e["lieux"]:
		e["lieux"].append(SALLE)
	for q in [t["id"] for t in TROUVAILLES]:
		if q not in e["quetes"]:
			e["quetes"].append(q)
	for a in AMBIANCES:
		if a not in e["ambiances"]:
			e["ambiances"].append(a)
	if RUMEUR not in e["rumeurs"]:
		e["rumeurs"].append(RUMEUR)
	return e


def images_manquantes() -> list:
	out = [] if os.path.isfile(os.path.join(TOWNS, IMAGE_SALLE)) else [IMAGE_SALLE]
	return out + [p for p in PORTRAITS.values() if not os.path.isfile(os.path.join(PNJ_DIR, p))]


def de_la_base(doc: dict, par_id: dict) -> dict:
	"""Un doc de ce lot DÉJÀ EN BASE y fait foi tout entier (20/12/2026) : porte de la salle recalée dans
	l'éditeur, grille relevée, portraits, PNJ enrichis par d'autres générateurs — rejouer le générateur ne doit
	rien en effacer. Seule exception : le RACHAT de Naudé, dont les prix se recalculent sur le marché du dump
	(`prix_archives`). Pour changer un doc déjà importé, l'éditer dans /admin, ou le faire ici explicitement."""
	base = par_id.get(doc["_id"])
	if not base:
		return doc
	garde = sans_rev(base)
	if doc["_id"] == NAUDE:
		garde.setdefault("services", {})["rachat"] = copy.deepcopy(doc["services"]["rachat"])
	return garde


def generer(par_id: dict, marche) -> list:
	"""Le lot COMPLET (avant le filtre du delta) — refuse sur toute faute."""
	from utils import calendrier, lint_dialogues
	for did in (COUR, LUTECIA, E_CURIOSITES, VILLARD):
		if did not in par_id:
			sys.exit(f"ERREUR : {did} absent du dump")
	for it in [t["item"] for t in TROUVAILLES] + list(RACHAT):
		if it not in par_id:
			sys.exit(f"ERREUR : objet absent du dump : {it}")
	neufs = [salle(), connexion(), copy.deepcopy(RUBAN), copy.deepcopy(PNJ_KIRCHER), copy.deepcopy(PNJ_WORM),
			 pnj_naude(marche, jury_cuivre(par_id[VILLARD])), copy.deepcopy(PNJ_BERTILLE)]
	for d in neufs:
		ancien = par_id.get(d["_id"])
		if ancien and ancien.get("type") != d["type"]:
			sys.exit(f"ERREUR : collision d'_id : {d['_id']}")
	neufs = [de_la_base(d, par_id) for d in neufs]
	event = avec_fete(par_id[E_CURIOSITES])
	fautes = calendrier.fautes_event(event)
	if fautes:
		sys.exit(f"ERREUR : {E_CURIOSITES} : {fautes}")
	docs = neufs + [event, avec_concours(par_id[VILLARD])]
	lint = lint_dialogues.analyser([d for d in docs if d["type"] == "pnj"])
	if lint["erreurs"]:
		sys.exit("ERREUR (linter) :\n  " + "\n  ".join(str(t) for t in lint["trouvailles"]))
	return docs


def delta(docs: list, par_id: dict) -> list:
	return [d for d in docs if sans_rev(par_id.get(d["_id"]) or {}) != d]


def dernier_dump(argv) -> str:
	if argv:
		return argv[0]
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	return dumps[-1]


def charger(chemin: str):
	"""(docs du dump par id, module `marche` branché sur ce dump)."""
	from gen_recettes_orphelins import brancher_moteur
	with open(chemin, encoding="utf-8") as f:
		docs = json.load(f)["docs"]
	return {d["_id"]: d for d in docs}, brancher_moteur(docs)


def main(argv):
	par_id, marche = charger(dernier_dump(argv))
	docs = delta(generer(par_id, marche), par_id)
	manque = images_manquantes()
	if manque:
		sys.exit("ERREUR : images absentes (python dev/gen_images_curiosites.py avancer) : " + ", ".join(manque))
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
