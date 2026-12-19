#!/usr/bin/env python
# dev/gen_events.py
# Premier lot des FÊTES DES CITÉS (demande du 15/12/2026) : la France entière — Lutècia (Fête du
# portail, foire du Lendit, Curiosités des Arches), Auxerre (premier convoi, vendanges de
# l'Auxerrois), Rhemi (fête de l'Ampoule), Chartres (moissons de la Beauce, Assemblée), Orléans
# (fête de Jeanne). Conception : docs/lore/systemes/20261215_fetes_en_jeu.md ; récit et dates :
# docs/lore/monde/20261215_calendrier_des_fetes.md ; moteur : utils/calendrier.py, utils/fetes.py.
#
# Ce que le lot pose :
#   · les docs `event:*` (dates du récit, épreuves `quetes`, souvenir, annonce, rumeurs, ambiances) ;
#   · la plaine du Lendit et deux ÉTALS ÉTRANGERS (`portee_origine`), fermés hors foire par une
#     barrière `event`, et leurs connexions (porte de la plaine au nord de Lutècia,
#     case (15, 6), recalée dans l'éditeur ; images et portraits relus au dump du 16/12/2026) ;
#   · un PNJ de fête par événement (présence conditionnée par `event`), qui propose son épreuve
#     (service `apport`, répétable), parle de la fête et reconnaît le souvenir (`souvenir_porte`) ;
#     Maître Villard de Honnecourt tient le jury des Curiosités des Arches ;
#   · le service `evenements` chez les cinq réceptionnistes de guilde de France, l'aubergiste du
#     Coq de Lutèce et le négociant générique (toutes les cités) : ils parlent des fêtes à venir ;
#   · deux énigmes de la Fête du portail (une par édition, `event.enigmes`) ;
#   · un SOUVENIR par fête (`item:souvenir_*`, champ `souvenir.cite`).
#
# Delta seul, contre le dump le plus récent : un doc existant (PNJ, lieu) est RELU au dump et
# reçoit son ajout ; un doc déjà à jour ne ressort pas. Le générateur REFUSE tout le lot sur une
# faute (doc d'événement illisible, énigme insoluble, erreur du linter, `_id` déjà pris par autre
# chose, PNJ ou lieu cité absent du dump, quête d'épreuve que personne ne propose).
#
#   python dev/gen_events.py [dump.json]   → jsons/events_a_importer.json
#
# ⚠️ Ne plus rejouer pour l'import (19/12/2026) : les `event:*` sont bâtis de zéro, sans leurs `images`
# (dev/gen_images_nuit_fetes.py) ni ce qu'ajoute dev/gen_curiosites_des_arches.py (salle, trouvailles,
# ambiances) — l'importer les effacerait. Le test du lot (tests/test_gen_events.py) reste valable.

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from utils import calendrier, enigmes, lint_dialogues  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "events_a_importer.json")

LUTECIA, AUXERRE, RHEMI, CHARTRES, ORLEANS = ("lieu:lutecia", "lieu:auxerre", "lieu:rhemi",
											  "lieu:chartres", "lieu:orleans")

# ─── Lieux de la foire du Lendit ────────────────────────────────────────────────────────

PLAINE = "lieu:lendit_plaine"
ETAL_DRAPIER = "lieu:lendit_etal_drapier_de_bruges"
ETAL_EPICES = "lieu:lendit_etal_epicier_d_alexandrie"
# Case de la porte de la plaine sur la carte de Lutècia : hors des murs, au nord, sur la route de
# Saint-Denis (rangée de terre ouverte au-dessus de la porte nord). PROVISOIRE.
PORTE_PLAINE = [15, 6]  # recalée dans l'éditeur (dump du 16/12/2026)

E_PORTAIL = "event:lutecia_fete_du_portail"
E_LENDIT = "event:lutecia_lendit"
E_CURIOSITES = "event:lutecia_curiosites_des_arches"
E_CONVOI = "event:auxerre_premier_convoi"
E_VENDANGES = "event:auxerre_vendanges"
E_AMPOULE = "event:rhemi_fete_de_l_ampoule"
E_MOISSONS = "event:chartres_moissons_de_beauce"
E_ASSEMBLEE = "event:chartres_assemblee"
E_JEANNE = "event:orleans_fete_de_jeanne"


def acces_event(event_id: str, refus: str) -> dict:
	return {"refus": refus, "cycle": 1, "conditions": [{"event": {"id": event_id}}]}


def lieux_lendit() -> list:
	refus = "Il n'y a ici qu'un champ piétiné et des piquets sans toile : la foire n'est pas ouverte."
	return [
		{"_id": PLAINE, "type": "lieu", "label": "La plaine du Lendit", "categorie": "foire",
		 "lieu_parent": LUTECIA, "image": "lendit_plaine01.webp",
		 "tags": ["fete"], "acces": acces_event(E_LENDIT, refus),
		 "pnj": [{"character": "pnj:crieur_du_lendit", "probabilite": 1,
				  "conditions": [{"event": {"id": E_LENDIT}}]}]},
		{"_id": ETAL_DRAPIER, "type": "lieu", "label": "L'étal du drapier de Bruges",
		 "categorie": "tissage", "lieu_parent": PLAINE, "portee_origine": "lieu:bruges",
		 "image": "lendit_etal_drapier_de_bruges01.webp", "tags": ["fete", "etal_etranger"],
		 "acces": acces_event(E_LENDIT, "L'étal est replié sous sa bâche, ficelé pour la route."),
		 "pnj": [{"character": "pnj:marchand_tissage", "nom": "Maître Wouter van den Berghe",
				  "portrait": "marchand_nain_m_lendit_drapier01.webp"}]},
		{"_id": ETAL_EPICES, "type": "lieu", "label": "L'étal de l'épicier d'Alexandrie",
		 "categorie": "apothicairerie", "lieu_parent": PLAINE, "portee_origine": "lieu:alexandrie",
		 "image": "lendit_etal_epicier_d_alexandrie01.webp", "tags": ["fete", "etal_etranger"],
		 "acces": acces_event(E_LENDIT, "Les jarres sont scellées et l'auvent est roulé."),
		 "pnj": [{"character": "pnj:marchand_apothicairerie", "nom": "Ptolémée l'épicier",
				  "portrait": "marchand_felin_m_lendit_epicier01.webp"}]},
	]


def connexions_lendit() -> list:
	return [
		{"_id": "link:lutecia_to_lendit_plaine", "type": "connection",
		 "nodes": [{"lieu": LUTECIA, "pos": PORTE_PLAINE, "label": "Revenir vers les portes de Lutècia"},
				   {"lieu": PLAINE, "pos": [0, 0], "label": "Gagner la plaine du Lendit"}],
		 "metadata": {"type": "foire", "status": "ouvert"}},
		{"_id": "link:lendit_plaine_to_etal_drapier", "type": "connection",
		 "nodes": [{"lieu": PLAINE, "pos": [0, 0], "label": "Revenir dans l'allée de la foire"},
				   {"lieu": ETAL_DRAPIER, "pos": [0, 0], "label": "L'étal du drapier de Bruges"}],
		 "metadata": {"type": "tissage", "status": "ouvert"}},
		{"_id": "link:lendit_plaine_to_etal_epicier", "type": "connection",
		 "nodes": [{"lieu": PLAINE, "pos": [0, 0], "label": "Revenir dans l'allée de la foire"},
				   {"lieu": ETAL_EPICES, "pos": [0, 0], "label": "L'étal de l'épicier d'Alexandrie"}],
		 "metadata": {"type": "apothicairerie", "status": "ouvert"}},
	]


# ─── Souvenirs ──────────────────────────────────────────────────────────────────────────

def souvenir(sid: str, nom: str, cite: str, icon: str, description: str) -> dict:
	return {"_id": sid, "type": "item", "nom": nom, "categorie": "document",
			"sous_categorie": "souvenir", "icon": icon, "rarete": "commun", "slots": [],
			"poids": 0.1, "tags": ["souvenir"], "souvenir": {"cite": cite},
			"description": description}


SOUVENIRS = [
	souvenir("item:souvenir_fete_du_portail", "Bolas d'enfant", LUTECIA, "🪢",
			 "Deux cailloux peints, l'un rouge, l'un ocre, noués aux bouts d'une ficelle. Sur le parvis, "
			 "les enfants les font tourner en criant le nom des cités qu'ils voudraient voir."),
	souvenir("item:souvenir_lendit", "Méreau du Lendit", LUTECIA, "🪙",
			 "Un jeton de plomb, frappé d'une loge de foire et d'une crosse de berger. On le montre "
			 "aux maîtres de la foire pour prouver qu'on a payé sa place."),
	souvenir("item:souvenir_curiosites_des_arches", "Étiquette des Curiosités", LUTECIA, "🏷️",
			 "Un carton à bords dorés, calligraphié de la main d'un Architecte : « Curiosité exposée à "
			 "la Cour des Arches ». Le nom de l'objet a été laissé en blanc."),
	souvenir("item:souvenir_premier_convoi", "Ruban du premier convoi", AUXERRE, "🎗️",
			 "Un ruban bleu et blanc, effiloché, arraché à la bâche du premier chariot de l'année. "
			 "À Auxerre, on le noue au poignet le jour où le convoi part pour Lutècia."),
	souvenir("item:souvenir_vendanges", "Grappillon séché", AUXERRE, "🍇",
			 "Une petite grappe oubliée par les vendangeurs, séchée et nouée d'un fil de laine rouge. "
			 "On la pend au-dessus des portes des maisons de l'Auxerrois jusqu'aux vendanges suivantes."),
	souvenir("item:souvenir_ampoule", "Goutte de la procession", RHEMI, "🕯️",
			 "Une goutte de cire tombée d'un flambeau de la procession de l'Ampoule, ramassée sur le "
			 "pavé et percée pour qu'on la porte au cou."),
	souvenir("item:souvenir_moissons", "Épi tressé", CHARTRES, "🌾",
			 "Trois épis de la dernière gerbe de la Beauce, tressés ensemble. Les gens de Chartres "
			 "disent qu'ils gardent le grenier plein jusqu'à l'été suivant."),
	souvenir("item:souvenir_assemblee", "Sceau de l'Assemblée", CHARTRES, "🔏",
			 "Une empreinte de cire verte, frappée du labyrinthe de Chartres. Le greffe de l'Assemblée "
			 "en remet une à qui a servi les sages."),
	souvenir("item:souvenir_jeanne", "Insigne des Tourelles", ORLEANS, "⚜️",
			 "Un insigne d'étain qui figure les deux tours du vieux pont d'Orléans. On le porte au "
			 "chapeau le 8 mai."),
]


# ─── Événements ─────────────────────────────────────────────────────────────────────────

def event(eid, nom, categorie, cite, lieux, mois, jour, duree, quete, souvenir_id, carnet,
		  annonce, rumeurs, ambiances, **autres):
	doc = {"_id": eid, "type": "event", "nom": nom, "categorie": categorie, "cite": cite,
		   "lieux": lieux, "debut": {"mois": mois, "jour": jour}, "duree_jours": duree,
		   "recurrence": {"annees": 1}, "quetes": [quete], "souvenir": souvenir_id,
		   "carnet": carnet, "annonce": annonce, "rumeurs": rumeurs, "ambiances": ambiances}
	doc.update(autres)
	return doc


Q_PORTAIL = "quete:fete_du_portail_cierges"
Q_LENDIT = "quete:lendit_parchemin_des_ecoles"
Q_CURIOSITES = "quete:curiosites_des_arches_gargouille"
Q_CONVOI = "quete:premier_convoi_sceaux"
Q_VENDANGES = "quete:vendanges_de_l_auxerrois"
Q_AMPOULE = "quete:ampoule_cire_des_flambeaux"
Q_MOISSONS = "quete:moissons_premier_pain"
Q_ASSEMBLEE = "quete:assemblee_encre_du_greffe"
Q_JEANNE = "quete:jeanne_vin_du_pont"

ENIGME_BOLAS_1 = "enigme:bolas_du_parvis_rome_aix_bruges"
ENIGME_BOLAS_2 = "enigme:bolas_du_parvis_orleans_rhemi_lutecia"

EVENTS = [
	event(E_PORTAIL, "Fête du portail", "commemoration", LUTECIA, ["lieu:notre_dame"], 1, 1, 1,
		  Q_PORTAIL, "item:souvenir_fete_du_portail",
		  "Vous avez entendu raconter, sur le parvis de Notre-Dame, le frère à la bolas.",
		  "Les Templiers ouvrent le parvis de Notre-Dame : ce soir, on y raconte le frère à la bolas.",
		  ["Les Templiers ouvrent le parvis pour la Fête du portail. Les gamins taillent déjà des ficelles.",
		   "Cette année, c'est une ogresse qui raconte le frère, sur le parvis. Quand elle chante, on entend "
		   "ronfler les vitraux.",
		   "Le jour de la Fête du portail, personne ne franchit la porte. On la regarde. C'est tout."],
		  ["Sur le parvis, des enfants font tourner des cailloux au bout d'une ficelle et crient des noms de "
		   "cités. L'un d'eux lâche la sienne ; elle file entre les jambes d'un Templier, qui ne bronche pas.",
		   "Une ogresse assise sur une borne raconte, les mains ouvertes. On n'entend d'elle que des fragments, "
		   "« … et l'arche s'alluma… », et toutes les têtes se penchent du même côté."],
		  enigmes=[ENIGME_BOLAS_1, ENIGME_BOLAS_2]),
	event(E_LENDIT, "Foire du Lendit", "foire", LUTECIA, [PLAINE, ETAL_DRAPIER, ETAL_EPICES], 6, 11, 14,
		  Q_LENDIT, "item:souvenir_lendit",
		  "Vous avez couru la foire du Lendit, dans la plaine de Saint-Denis.",
		  "La plaine de Saint-Denis se couvre de loges : la foire du Lendit est ouverte, au nord des murs.",
		  ["Les drapiers de Bruges ont passé la porte nord ce matin. Trois chariots, et pas une balle de laine "
		   "qui ne soit comptée.",
		   "Au Lendit, les maîtres des écoles passent avant tout le monde au marché du parchemin. Les marchands "
		   "les attendent pour soulever leurs bâches.",
		   "Il y a un épicier d'Alexandrie, cette année, qui vend le poivre à la cuillère. Cher. Mais il vous "
		   "laisse sentir."],
		  ["Des loges de planches à perte de vue, des cordes tendues, des bâches qui claquent. Un maquignon "
		   "fait trotter un cheval entre deux rangées ; on s'écarte sans cesser de marchander.",
		   "Un cortège de maîtres en robes sombres remonte l'allée centrale. Devant eux, les marchands de "
		   "parchemin soulèvent leurs bâches, un par un.",
		   "Deux Paladins de Montmartre, debout sur un tonneau, comptent les chariots qui arrivent par la route "
		   "du sud. L'un note, l'autre crie les numéros."]),
	event(E_CURIOSITES, "Curiosités des Arches", "curiosites", LUTECIA, ["lieu:la_cour_des_arches"], 10, 1, 10,
		  Q_CURIOSITES, "item:souvenir_curiosites_des_arches",
		  "Vous avez montré une trouvaille au jury des Curiosités des Arches.",
		  "La Cour des Arches ouvre ses salles : les Curiosités sont exposées, et le jury reçoit les trouvailles.",
		  ["Aux Arches, ils exposent un objet dont personne ne comprend l'usage. Ils l'ont mis sous verre, au "
		   "cas où.",
		   "Le vieux Villard préside le jury des Curiosités. Il paraît qu'il a déjà refusé un œuf de dragon : "
		   "« trop attendu ».",
		   "Si vous rapportez des catacombes quelque chose qui a des ailes de pierre, la Cour des Arches vous "
		   "écoutera."],
		  ["Des tables nappées de lin, chacune sous une lampe. Sur l'une, un cristal d'une couleur que personne "
		   "ne nomme ; deux Architectes se penchent dessus sans y toucher, les mains dans le dos.",
		   "Un enfant colle son nez à une cloche de verre. Dessous, une fleur noire tourne lentement vers lui."]),
	event(E_CONVOI, "Premier convoi", "commemoration", AUXERRE, ["lieu:temple_portail_de_saint_austrelin"],
		  4, 1, 1, Q_CONVOI, "item:souvenir_premier_convoi",
		  "Vous avez vu partir d'Auxerre le premier convoi de l'année.",
		  "La mine du temple a rouvert : le premier convoi de cristaux part aujourd'hui pour Lutècia.",
		  ["Le premier convoi part demain pour Lutècia. Toute la ville sera le long de la route, tu verras.",
		   "Les Paladins du convoi ont repeint les roues en bleu. Ça porte chance, à ce qu'ils disent.",
		   "On noue un ruban au poignet le jour du premier convoi. Pour que les caisses arrivent pleines."],
		  ["Devant le temple, des chariots bâchés attendent, les roues fraîchement peintes. Un Paladin "
		   "passe de l'un à l'autre en tapant sur chaque caisse, comme on compte des moutons.",
		   "Des enfants courent le long des chariots en tendant des rubans bleus et blancs aux conducteurs. "
		   "L'un d'eux en noue un au harnais d'un cheval qui secoue la tête."]),
	event(E_VENDANGES, "Vendanges de l'Auxerrois", "vendanges", AUXERRE,
		  ["lieu:auberge_de_la_tour_de_l_horloge"], 9, 25, 6, Q_VENDANGES, "item:souvenir_vendanges",
		  "Vous avez porté des raisins aux vendanges de l'Auxerrois.",
		  "Les coteaux d'Irancy et de Chablis se vident dans les cuves : ce sont les vendanges de l'Auxerrois.",
		  ["Les vendanges commencent. Si tu as des bras, les vignerons d'Irancy paient en vin.",
		   "Cette année, on foule à la Tour de l'Horloge. Les vignerons y ont posé une cuve grande comme une "
		   "barque.",
		   "Le dernier jour des vendanges, le cortège remonte jusqu'au temple. Même les Templiers sortent voir."],
		  ["Une cuve de bois occupe le milieu de la salle. Deux vendangeuses y foulent le raisin, jupes "
		   "relevées, en se tenant aux épaules ; le jus monte jusqu'à leurs genoux.",
		   "Une odeur de moût monte des tonneaux alignés le long du mur. Quelqu'un chante, faux, et toute la "
		   "salle reprend le refrain."]),
	event(E_AMPOULE, "Fête de l'Ampoule", "commemoration", RHEMI, ["lieu:porte_de_mars"], 6, 10, 1,
		  Q_AMPOULE, "item:souvenir_ampoule",
		  "Vous avez suivi la procession de l'Ampoule jusqu'à la Porte de Mars.",
		  "L'Ampoule sort de la cathédrale : la procession du premier Sacre traverse Rhemi jusqu'à la Porte de Mars.",
		  ["Pour la fête de l'Ampoule, on porte des flambeaux de la cathédrale jusqu'à la Porte de Mars. Il "
		   "faudra de la cire.",
		   "Chaque année, il y en a un pour jurer qu'il a vu la Porte de Mars s'allumer quand l'Ampoule est "
		   "passée devant.",
		   "Les gardiens de l'Ampoule ne la lâchent pas des yeux, même pour boire."],
		  ["Une file de flambeaux descend la rue vers l'arche de pierre. Au milieu, sous un dais, un homme "
		   "porte à deux mains une fiole qu'on ne voit presque pas.",
		   "La procession s'arrête devant la Porte de Mars. Le silence se fait. L'arche reste noire ; "
		   "quelqu'un tousse, et la foule se remet à respirer."]),
	event(E_MOISSONS, "Moissons de la Beauce", "moissons", CHARTRES, ["lieu:au_grenier_de_beauce"], 8, 1, 3,
		  Q_MOISSONS, "item:souvenir_moissons",
		  "Vous avez donné de la farine pour le premier pain de la Beauce.",
		  "La dernière gerbe de la Beauce monte au Tertre : ce sont les moissons de Chartres.",
		  ["Les moissonneurs sont rentrés. La dernière gerbe monte au Tertre demain, et le premier pain part "
		   "pour Lutècia.",
		   "Au Grenier de Beauce, ils pétrissent le premier pain de l'année. Ils manquent de farine, à ce qu'il "
		   "paraît.",
		   "On tresse trois épis de la dernière gerbe. Mon grand-père dit que ça garde le grenier plein."],
		  ["Des sacs de grain s'empilent jusqu'aux poutres. Une femme aux avant-bras blancs de farine pétrit "
		   "une pâte énorme sur la table du fond ; les clients s'écartent pour lui laisser la place.",
		   "Des moissonneurs, le visage brûlé de soleil, mangent en silence, une gerbe dressée contre le mur "
		   "derrière eux comme une invitée."]),
	event(E_ASSEMBLEE, "Assemblée de Chartres", "pelerinage", CHARTRES, ["lieu:aux_deux_fleches"], 10, 15, 11,
		  Q_ASSEMBLEE, "item:souvenir_assemblee",
		  "Vous avez servi le greffe de l'Assemblée de Chartres.",
		  "Les sages des cités arrivent à Chartres : l'Assemblée siège sous les voûtes.",
		  ["Les délégations arrivent pour l'Assemblée. Il n'y aura plus une chambre libre dans la Basse-Ville.",
		   "Le greffier de l'Assemblée loge aux Deux Flèches. Il use de l'encre comme d'autres usent du vin.",
		   "On dit que ce qui se décide sous les voûtes, cette année, concerne une cité dont personne ici n'a "
		   "jamais vu les murs."],
		  ["Des bannières de cités inconnues pendent aux fenêtres de l'auberge. Dans un coin, un sage nain et "
		   "un sage elfe discutent à voix basse, chacun la main posée sur le même rouleau.",
		   "Un greffier écrit sans lever la tête, entouré de pots d'encre vides. Quand l'un est fini, il le "
		   "pousse du coude sans regarder, et un valet le remplace."]),
	event(E_JEANNE, "Fête de Jeanne", "commemoration", ORLEANS, ["lieu:orleans_temple_tourelles"], 5, 8, 1,
		  Q_JEANNE, "item:souvenir_jeanne",
		  "Vous avez fêté Jeanne aux Tourelles, le 8 mai.",
		  "C'est le 8 mai : Orléans fête Jeanne et le jour des Tourelles.",
		  ["Le 8 mai, on dresse des tables sur le vieux pont, jusqu'aux Tourelles. Il faudra du vin.",
		   "La Pucelle est venue de nulle part et repartie de même. On la fête quand même, chaque 8 mai.",
		   "Le héraut des Tourelles crie les noms de Dunois, de La Hire et de Xaintrailles. Jamais celui du "
		   "quatrième."],
		  ["Des tables courent sur le vieux pont jusqu'au fort des Tourelles. Un héraut monte sur un banc, "
		   "déroule un parchemin, et la foule crie avant qu'il ait ouvert la bouche.",
		   "Un vieil homme pose une fleur sur le parapet, à l'endroit où, dit-on, la dernière vague de bêtes "
		   "s'est brisée. Personne ne la touche de la journée."]),
]

# Musique de chaque fête (demande du 17/12/2026) : morceaux CC0 d'OpenGameArt, à plat dans
# templates/resources/sounds (crédits : license.txt). Choisis sur leur ambiance, ⚠️ volume NON
# mesuré (défaut prudent des musiques de l'Enfer) — à régler à l'oreille.
MUSIQUE_VOLUME = 0.4
MUSIQUES = {
	E_PORTAIL: "the_bards_tale.mp3",          # on raconte le frère à la bolas
	E_LENDIT: "medieval_fair_loop.ogg",       # la foire
	E_CURIOSITES: "medieval_11.ogg",
	E_CONVOI: "medieval_exploration.mp3",     # le convoi prend la route
	E_VENDANGES: "harvest_season.mp3",
	E_AMPOULE: "medieval_theme.mp3",          # procession, percussions
	E_MOISSONS: "harvest_season.mp3",
	E_ASSEMBLEE: "greyarms.ogg",
	E_JEANNE: "crowded_pub.mp3",              # fête populaire sur le pont
}
SONS = os.path.join(RACINE, "templates", "resources", "sounds")
for _e in EVENTS:
	if _e["_id"] in MUSIQUES:
		_e["musique"] = MUSIQUES[_e["_id"]]
		_e["musique_volume"] = MUSIQUE_VOLUME


# ─── PNJ de fête ────────────────────────────────────────────────────────────────────────

def pnj_de_fete(pid, nom, race, vocation, portrait, description, event_id, offre, textes) -> dict:
	"""Un PNJ présent pendant sa fête : son épreuve (apport répétable), ce qu'il dit de la fête,
	et sa réplique de reconnaissance pour qui porte un souvenir de la cité."""
	t = textes
	return {
		"_id": pid, "type": "pnj", "nom": nom, "race": race, "vocation": vocation,
		"portrait": portrait, "description": description,
		"services": {"apport": {"offre": offre,
								"noeuds": {"accepte": "accepte", "partiel": "partiel", "remis": "remis"}}},
		"dialogue": {"noeud_depart": "accueil", "noeuds": {
			"accueil": {"texte": t["accueil"], "choix": [
				{"id": "souvenir", "label": t["label_souvenir"], "next": "souvenir",
				 "condition": {"souvenir_porte": True}},
				{"id": "fete", "label": t["label_fete"], "next": "fete"},
				{"id": "offre", "label": t["label_offre"], "next": "propose",
				 "condition": {"apport_offert": True}},
				{"id": "rappel", "label": "« Où en étions-nous ? »", "next": "rappel",
				 "condition": {"apport_en_cours": True, "apport_possible": False}},
				{"id": "remettre", "label": t["label_remettre"],
				 "condition": {"apport_possible": True}, "action": {"service": "apport", "op": "remettre"}},
				{"id": "fin", "label": "(Prendre congé.)", "next": "fin"},
			]},
			"fete": {"texte": t["fete"], "choix": [{"id": "retour", "label": "Revenir.", "next": "accueil"}]},
			"souvenir": {"texte": t["souvenir"], "choix": [{"id": "retour", "label": "Revenir.", "next": "accueil"}]},
			"propose": {"texte": t["propose"], "choix": [
				{"id": "accepter", "label": t["label_accepter"], "action": {"service": "apport", "op": "accepter"}},
				{"id": "plus_tard", "label": "« Pas maintenant. »", "next": "fin"}]},
			"accepte": {"texte": t["accepte"], "choix": [{"id": "route", "label": "« J'y vais. »", "next": "fin"}]},
			"rappel": {"texte": t["rappel"], "choix": [{"id": "ok", "label": "Revenir.", "next": "accueil"}]},
			"partiel": {"texte": t["partiel"], "choix": [{"id": "ok", "label": "Revenir.", "next": "accueil"}]},
			"remis": {"texte": t["remis"], "choix": [{"id": "fin", "label": "(Prendre congé.)", "next": "fin"}]},
		}},
	}


def offre(qid, titre, description, item, quantite, xp, cuivre) -> dict:
	return {"id": qid, "titre": titre, "description": description, "item": item, "quantite": quantite,
			"unique": False, "recompenses": {"xp": xp, "cuivre": cuivre}}


PNJ_FETE = [
	pnj_de_fete(
		"pnj:conteur_du_parvis", "Mahaut la Conteuse", "ogre", "menestrel", "full_personnel_lettre_f_ogre01.webp",
		"Conteuse de la Fête du portail, sur le parvis de Notre-Dame.", E_PORTAIL,
		offre(Q_PORTAIL, "Trois cierges pour le parvis",
			  "Mahaut la Conteuse raconte le frère à la bolas sur le parvis de Notre-Dame ; la nuit tombe et "
			  "elle n'y voit plus. Apportez-lui trois cierges.", "item:Cierge", 3, 30, 150),
		{"accueil": "Une ogresse aux tresses grises, assise sur une borne du parvis. Elle a les mains ouvertes "
					"sur les genoux, comme si l'histoire y était posée.",
		 "label_fete": "« Qu'est-ce que vous racontez ? »",
		 "fete": "« Le frère. Celui qui est venu du bout du monde avec sa bolas. » Elle fait tourner un poing "
				 "lent au-dessus de sa tête. « Il a tourné, tourné, et l'arche s'est allumée. Ensuite, il est "
				 "reparti. » Elle hausse les épaules. « Les petits veulent toujours savoir où. Moi aussi. »",
		 "label_souvenir": "Montrer le souvenir de Lutècia.",
		 "souvenir": "Elle se penche, plisse les yeux, et un rire lui secoue la poitrine. « Toi, je t'ai déjà "
					 "vu écouter. Assieds-toi plus près, cette fois. »",
		 "label_offre": "« Il fait sombre, pour raconter. »",
		 "propose": "« Il fait sombre et j'ai encore la moitié de l'histoire. » Elle montre la borne vide à côté "
					"d'elle. « Trois cierges. Là. Et je finis. »",
		 "label_accepter": "« Je vous les apporte. »",
		 "accepte": "« Le cirier de la rue d'en face en a. Ne traîne pas : l'arche n'attend pas, dans "
					"l'histoire. »",
		 "rappel": "« Trois cierges. La borne est toujours vide. »",
		 "partiel": "Elle pose les cierges sur la borne, les compte du doigt. « Il en manque. »",
		 "label_remettre": "Lui donner les cierges.",
		 "remis": "Elle allume les cierges un à un à la flamme du premier. Les enfants se rapprochent. « Où "
				  "j'en étais… Ah. Le frère tournait. » Elle ferme les yeux, et reprend."}),
	pnj_de_fete(
		"pnj:crieur_du_lendit", "Guillot le Crieur", "hobbit", "marchand", "full_personnel_service_m_hobbit01.webp",
		"Crieur de la foire du Lendit.", E_LENDIT,
		offre(Q_LENDIT, "Le parchemin des écoles",
			  "Au Lendit, les maîtres des écoles de Lutècia achètent le parchemin de l'année avant tout le "
			  "monde. Guillot le Crieur en manque pour le cortège : apportez-lui cinq feuilles de parchemin "
			  "vierge.", "item:Parchemin_blanc", 5, 40, 300),
		{"accueil": "Un hobbit debout sur une caisse, une cloche à la main. Il la secoue chaque fois qu'un "
					"chariot entre dans l'allée, et crie un nom de cité, jamais le même.",
		 "label_fete": "« Qui vient, cette année ? »",
		 "fete": "« Les drapiers de Bruges, les épiciers d'Alexandrie, la moitié des cristalliers d'Auxerre et "
				 "tous les voleurs de la Cour des Miracles. » Il agite la cloche. « Et les maîtres des écoles, "
				 "qui passent avant tout le monde. »",
		 "label_souvenir": "Montrer le souvenir de Lutècia.",
		 "souvenir": "Il tend le cou, voit le souvenir, et crie aussitôt : « Une habitude de la foire ! Place, "
					 "place ! » Puis, plus bas : « Ça ne vous fait rien gagner. Mais ça fait plaisir. »",
		 "label_offre": "« Vous avez l'air soucieux. »",
		 "propose": "« Le cortège des maîtres arrive, et le marchand de parchemin a vendu son stock à un "
					"Génois. » Il baisse la cloche. « Cinq feuilles vierges. Sinon les maîtres trouveront la "
					"bâche vide, et l'année commence mal. »",
		 "label_accepter": "« Je vous en trouve. »",
		 "accepte": "« Les scriptoriums de la ville en ont. Vite. »",
		 "rappel": "« Cinq feuilles vierges. Le cortège ne va pas attendre. »",
		 "partiel": "Il glisse les feuilles sous sa veste. « Pas assez. Il en faut cinq. »",
		 "label_remettre": "Lui donner le parchemin.",
		 "remis": "Il court jusqu'à la bâche du marchand, y glisse les feuilles, et revient en secouant la "
				  "cloche à toute volée. Au bout de l'allée, les robes sombres des maîtres apparaissent."}),
	pnj_de_fete(
		"pnj:capitaine_du_premier_convoi", "Aude de Venoy", "elfe", "paladin", "paladin_elfe_f01.webp",
		"Paladine, capitaine du premier convoi de l'année entre Auxerre et Lutècia.", E_CONVOI,
		offre(Q_CONVOI, "Les sceaux du premier convoi",
			  "Le premier convoi de cristaux part aujourd'hui d'Auxerre pour Lutècia. Aude de Venoy, sa "
			  "capitaine, n'a pas de quoi sceller les dernières caisses : apportez-lui deux bâtons de cire à "
			  "cacheter.", "item:Cire_a_cacheter", 2, 30, 200),
		{"accueil": "Une paladine en surcot bleu, une liste à la main, devant une file de chariots bâchés. "
					"Elle ne lève pas les yeux de la liste.",
		 "label_fete": "« Le convoi part aujourd'hui ? »",
		 "fete": "« Dès que la dernière caisse est scellée. » Elle tapote la liste. « La mine a rouvert, les "
				 "Templiers ont compté, maintenant c'est à nous. Jusqu'à Lutècia, personne ne touche à ces "
				 "caisses. »",
		 "label_souvenir": "Montrer le souvenir d'Auxerre.",
		 "souvenir": "Elle lève enfin les yeux, regarde le souvenir, et hoche la tête. « Vous étiez là, l'an "
					 "dernier. Alors vous savez qu'on ne part pas sans ruban. »",
		 "label_offre": "« Il vous manque quelque chose. »",
		 "propose": "« Deux caisses sans sceau. » Elle montre les chariots du fond. « Sans sceau, Lutècia "
					"refuse la caisse. Deux bâtons de cire à cacheter, et on part. »",
		 "label_accepter": "« J'en trouve. »",
		 "accepte": "« Le cirier, en ville. Le convoi part quand vous revenez. »",
		 "rappel": "« Deux bâtons de cire. Les chevaux s'impatientent. »",
		 "partiel": "Elle scelle une caisse, regarde l'autre. « Encore un. »",
		 "label_remettre": "Lui donner la cire.",
		 "remis": "Elle chauffe la cire à la flamme d'une lanterne et presse son anneau sur chaque caisse. "
				  "Puis elle lève le bras. Les fouets claquent, et la foule le long de la route se met à crier."}),
	pnj_de_fete(
		"pnj:vigneronne_d_irancy", "Perrette d'Irancy", "nain", "artisan", "full_personnel_atelier_f_nain01.webp",
		"Vigneronne d'Irancy, qui fait fouler la vendange à la Tour de l'Horloge.", E_VENDANGES,
		offre(Q_VENDANGES, "La cuve de la Tour de l'Horloge",
			  "Pendant les vendanges, Perrette d'Irancy fait fouler le raisin dans une cuve installée à "
			  "l'auberge de la Tour de l'Horloge. Les porteurs n'arrivent pas assez vite : apportez-lui cinq "
			  "grappes de raisin.", "item:Raisin", 5, 35, 250),
		{"accueil": "Une naine aux bras violets jusqu'aux coudes, au bord d'une cuve de bois. Elle surveille "
					"les fouleuses comme un capitaine surveille ses rameurs.",
		 "label_fete": "« Comment s'annonce l'année ? »",
		 "fete": "« Bien, si le raisin arrive. » Elle plonge un gobelet dans la cuve, goûte, fait la grimace. "
				 "« Encore jeune. Le dernier jour, on monte au temple en cortège, et là on saura. »",
		 "label_souvenir": "Montrer le souvenir d'Auxerre.",
		 "souvenir": "Elle regarde le souvenir et sourit enfin. « Un grappillon de l'an passé. Tu reviens aux "
					 "vendanges, toi. C'est bien : ici, on n'oublie pas les bras. »",
		 "label_offre": "« La cuve a l'air bien vide. »",
		 "propose": "« Les porteurs traînent sur les coteaux. » Elle tape sur le bord de la cuve. « Cinq "
					"grappes, tout de suite, ou mes fouleuses vont piétiner du vent. »",
		 "label_accepter": "« Je vous en rapporte. »",
		 "accepte": "« Les coteaux, ou le marché. Mais du raisin, pas des raisins secs. »",
		 "rappel": "« Cinq grappes. La cuve attend. »",
		 "partiel": "Elle jette les grappes dans la cuve. « Il en faut encore. »",
		 "label_remettre": "Lui donner le raisin.",
		 "remis": "Elle vide les grappes dans la cuve, et les fouleuses reprennent en chantant. Perrette vous "
				  "tend un gobelet de moût trouble. « Bois. Dans un an, ce sera du vin. »"}),
	pnj_de_fete(
		"pnj:porteur_de_l_ampoule", "Gaucher le Gardien", "elfe", "pretre", "full_personnel_lettre_m_elfe01.webp",
		"Gardien de l'Ampoule, qui conduit la procession jusqu'à la Porte de Mars.", E_AMPOULE,
		offre(Q_AMPOULE, "La cire des flambeaux",
			  "La procession de l'Ampoule va de la cathédrale de Rhemi à la Porte de Mars, à la lueur des "
			  "flambeaux. Gaucher le Gardien manque de cire : apportez-lui deux pains de cire d'abeille.",
			  "item:Cire_d_abeille", 2, 30, 200),
		{"accueil": "Un elfe en manteau blanc, debout sous l'arche morte de la Porte de Mars. Il garde les "
					"mains jointes devant lui, sans les desserrer.",
		 "label_fete": "« C'est ici que finit la procession ? »",
		 "fete": "« Ici. » Il lève les yeux vers l'arche. « L'Ampoule passe devant la porte, chaque année. "
				 "Chaque année, quelqu'un jure qu'elle s'est allumée. » Un temps. « Je n'ai rien vu. Je "
				 "regarde quand même. »",
		 "label_souvenir": "Montrer le souvenir de Rhemi.",
		 "souvenir": "Il voit le souvenir et ses mains se desserrent, une seconde. « Vous avez marché avec nous. "
					 "Alors vous savez qu'il ne se passe rien. Et vous voilà de retour. »",
		 "label_offre": "« Vos flambeaux sont bien courts. »",
		 "propose": "« Ils ne tiendront pas jusqu'ici. » Il désigne les torches liées contre le mur. « Deux "
					"pains de cire d'abeille, et nous ferons le chemin dans la lumière. »",
		 "label_accepter": "« Je vous en apporte. »",
		 "accepte": "« Le cirier de la ville. Revenez avant la nuit. »",
		 "rappel": "« Deux pains de cire. »",
		 "partiel": "Il prend la cire sans un mot et attend la suite.",
		 "label_remettre": "Lui donner la cire.",
		 "remis": "Il trempe les torches une à une dans la cire fondue. La procession s'allume au loin, au "
				  "bout de la rue, et descend lentement vers l'arche."}),
	pnj_de_fete(
		"pnj:glaneuse_de_beauce", "Ermengarde la Glaneuse", "humain", "artisan", "full_personnel_bouche_f_humain01.webp",
		"Boulangère de la Beauce, qui pétrit le premier pain des moissons au Grenier de Beauce.", E_MOISSONS,
		offre(Q_MOISSONS, "Le premier pain",
			  "Au Grenier de Beauce, Ermengarde pétrit le premier pain de la moisson, celui qui part pour "
			  "Lutècia avec le convoi du grain. Il lui manque de la farine : apportez-lui trois sacs de "
			  "farine de froment.", "item:farine_de_froment", 3, 30, 200),
		{"accueil": "Une femme aux avant-bras blancs de farine, penchée sur une pâte grande comme une table. "
					"Elle pétrit sans s'arrêter, et parle à la pâte plus qu'aux clients.",
		 "label_fete": "« C'est le pain des moissons ? »",
		 "fete": "« Le premier. » Elle retourne la pâte d'un coup de reins. « La dernière gerbe monte au "
				 "Tertre, le premier pain part pour Lutècia. Si le pain est raté, la capitale le saura avant "
				 "nous. »",
		 "label_souvenir": "Montrer le souvenir de Chartres.",
		 "souvenir": "Elle aperçoit l'épi tressé et vous tape l'épaule, laissant une main de farine sur votre "
					 "manche. « Tu reviens chaque année, toi. Le grenier ne s'en plaint pas. »",
		 "label_offre": "« Il y a assez de farine ? »",
		 "propose": "« Non. » Elle racle le fond du pétrin. « Trois sacs de farine de froment, et le pain sera "
					"assez grand pour que Lutècia en parle. »",
		 "label_accepter": "« Je vous en rapporte. »",
		 "accepte": "« Le meunier, le boulanger, n'importe qui. Mais du froment. »",
		 "rappel": "« Trois sacs de froment. La pâte n'attend pas. »",
		 "partiel": "Elle verse la farine, pétrit, secoue la tête. « Encore. »",
		 "label_remettre": "Lui donner la farine.",
		 "remis": "Elle verse les sacs, pétrit longtemps, puis pose les deux mains à plat sur la pâte. « Là. » "
				  "Toute l'auberge s'est tue pour la regarder faire."}),
	pnj_de_fete(
		"pnj:greffier_de_l_assemblee", "Maître Ancelin", "hobbit", "lettre", "full_personnel_lettre_m_hobbit01.webp",
		"Greffier de l'Assemblée de Chartres, qui loge aux Deux Flèches pendant les séances.", E_ASSEMBLEE,
		offre(Q_ASSEMBLEE, "L'encre du greffe",
			  "Pendant l'Assemblée de Chartres, Maître Ancelin, greffier des sages, consigne tout ce qui se "
			  "dit sous les voûtes. Ses pots sont vides : apportez-lui trois flacons d'encre noire.",
			  "item:Encre_noire", 3, 40, 300),
		{"accueil": "Un hobbit entouré de rouleaux, la plume levée, dans un coin de l'auberge. Il écrit même "
					"en vous regardant.",
		 "label_fete": "« Qu'est-ce qui se dit, à l'Assemblée ? »",
		 "fete": "« Tout. » Il trempe sa plume, l'égoutte. « Des différends de fontaines, de péages, de "
				 "bornes. Les sages parlent, je consigne. Personne n'y porte d'épée. » Il sourit sans lever les "
				 "yeux. « C'est l'endroit le plus calme du monde, et le plus fatigant. »",
		 "label_souvenir": "Montrer le souvenir de Chartres.",
		 "souvenir": "Il voit le sceau de l'Assemblée et pose enfin sa plume. « Vous avez déjà servi le greffe. "
					 "Alors vous savez qu'on ne vous remerciera pas. Je le fais quand même. Merci. »",
		 "label_offre": "« Vos pots sont vides. »",
		 "propose": "« Tous. » Il retourne un pot, rien ne coule. « Trois flacons d'encre noire, ou la séance de "
					"demain ne laissera aucune trace. »",
		 "label_accepter": "« Je vous en rapporte. »",
		 "accepte": "« Le scriptorium, à deux rues. Je continue à l'encre de mes doigts en attendant. »",
		 "rappel": "« Trois flacons. Je ne peux pas consigner dans ma mémoire. »",
		 "partiel": "Il débouche le flacon, le pose à sa droite. « Il en faut d'autres. »",
		 "label_remettre": "Lui donner l'encre.",
		 "remis": "Il aligne les flacons comme des soldats et se remet à écrire, plus vite. Sans lever la tête, "
				  "il pousse vers vous une empreinte de cire verte."}),
	pnj_de_fete(
		"pnj:heraut_des_tourelles", "Jacquette du Pont", "ogre", "guerrier", "full_personnel_garde_f_ogre01.webp",
		"Héraut de la fête de Jeanne, au fort des Tourelles.", E_JEANNE,
		offre(Q_JEANNE, "Le vin du pont",
			  "Le 8 mai, Orléans dresse des tables sur le vieux pont jusqu'aux Tourelles. Jacquette, le héraut "
			  "de la fête, n'a plus de quoi les servir : apportez-lui deux bouteilles de vin de pays.",
			  "item:Vin_de_pays", 2, 30, 200),
		{"accueil": "Une ogresse en tabard aux armes d'Orléans, debout sur un banc, un parchemin roulé sous le "
					"bras. Sa voix porte jusqu'à l'autre rive.",
		 "label_fete": "« Qu'est-ce qu'on fête, exactement ? »",
		 "fete": "« Le jour où Jeanne a tenu les Tourelles. » Elle tend le bras vers le fort. « La dernière "
				 "vague de bêtes s'est brisée là. Ensuite, elle est repartie, comme elle était venue. » Elle "
				 "hausse les épaules. « On ne sait pas où. On fête quand même. »",
		 "label_souvenir": "Montrer le souvenir d'Orléans.",
		 "souvenir": "Elle voit l'insigne et descend de son banc pour vous serrer l'avant-bras. « De retour pour "
					 "le 8 mai ! » Puis elle remonte, et crie votre arrivée à tout le pont.",
		 "label_offre": "« Les tables ont l'air sèches. »",
		 "propose": "« Sèches comme la Loire en août. » Elle montre les cruches vides. « Deux bouteilles de vin "
					"de pays, et je crie votre nom avec ceux de Dunois et de La Hire. »",
		 "label_accepter": "« Je vous en apporte. »",
		 "accepte": "« La cave du Châtelet, ou n'importe quelle taverne. Vite, avant qu'ils commencent à "
					"chanter à jeun. »",
		 "rappel": "« Deux bouteilles. Le pont a soif. »",
		 "partiel": "Elle verse la bouteille dans une cruche. « Encore une. »",
		 "label_remettre": "Lui donner le vin.",
		 "remis": "Elle remplit les cruches, remonte sur son banc et déroule le parchemin. « Dunois ! La Hire ! "
				  "Xaintrailles ! » Puis elle crie votre nom, et le pont tout entier lève son gobelet."}),
]

# Où se tient chaque PNJ de fête (entrée ajoutée en FIN de la liste `pnj` du lieu RELU au dump).
POSTES = {
	"pnj:conteur_du_parvis": ("lieu:notre_dame", E_PORTAIL),
	"pnj:capitaine_du_premier_convoi": ("lieu:temple_portail_de_saint_austrelin", E_CONVOI),
	"pnj:vigneronne_d_irancy": ("lieu:auberge_de_la_tour_de_l_horloge", E_VENDANGES),
	"pnj:porteur_de_l_ampoule": ("lieu:porte_de_mars", E_AMPOULE),
	"pnj:glaneuse_de_beauce": ("lieu:au_grenier_de_beauce", E_MOISSONS),
	"pnj:greffier_de_l_assemblee": ("lieu:aux_deux_fleches", E_ASSEMBLEE),
	"pnj:heraut_des_tourelles": ("lieu:orleans_temple_tourelles", E_JEANNE),
}
# Le crieur du Lendit est posé avec la plaine (lieu neuf), ci-dessus.


# ─── Villard de Honnecourt : jury des Curiosités des Arches ─────────────────────────────

VILLARD = "pnj:villard_de_honnecourt"
OFFRE_CURIOSITES = offre(
	Q_CURIOSITES, "Une curiosité pour les Arches",
	"Pendant les Curiosités des Arches, Maître Villard de Honnecourt préside le jury de la Cour des "
	"Arches. Il cherche, pour l'exposition, une tête de gargouille des catacombes de Lutècia, de celles "
	"qui ont des ailes de pierre.", "item:gargouille_tete", 1, 120, 800)
NOEUDS_VILLARD = {
	"curiosites": {"texte": "Villard pose son compas et désigne d'un geste les tables couvertes de cloches de "
							"verre. « Les Curiosités. Une fois l'an, la Cour montre ce que vous autres "
							"rapportez des donjons. » Il plisse les yeux. « Et une fois l'an, je dois choisir "
							"la plus étrange. C'est le pire jour de mon année. »",
				   "choix": [{"id": "offre", "label": "« Il vous manque une pièce ? »", "next": "curiosites_propose",
							  "condition": {"apport_offert": True}},
							 {"id": "retour", "label": "Revenir.", "next": "etabli"}]},
	"curiosites_propose": {"texte": "« Une tête de gargouille. » Il tapote une table vide. « De celles des "
									"catacombes, qui ont des ailes de pierre. Tout le monde en parle, personne "
									"n'en a jamais posé une sur cette table. »",
						   "choix": [{"id": "accepter", "label": "« Je vous en rapporte une. »",
									  "action": {"service": "apport", "op": "accepter"}},
									 {"id": "plus_tard", "label": "« Pas maintenant. »", "next": "etabli"}]},
	"curiosites_accepte": {"texte": "« Sous la ville. Philibert vous montrera la descente. Ramenez-la entière : "
									"le jury est sévère. »",
						   "choix": [{"id": "route", "label": "« J'y vais. »", "next": "fin"}]},
	"curiosites_partiel": {"texte": "« Il en faut une. Entière. »",
						   "choix": [{"id": "ok", "label": "Revenir.", "next": "etabli"}]},
	"curiosites_remis": {"texte": "Villard fait poser la tête sous une cloche, au milieu de la salle. Il "
								  "tourne autour trois fois, en silence. Puis il trempe sa plume et écrit, sur "
								  "une étiquette à bords dorés : « Curiosité exposée ». Le nom, il le laisse en "
								  "blanc.",
						 "choix": [{"id": "fin", "label": "(Prendre congé.)", "next": "fin"}]},
	"curiosites_souvenir": {"texte": "Villard reconnaît l'étiquette et grogne, presque satisfait. « Vous "
									 "revenez. Bien. Ceux qui reviennent finissent toujours par rapporter "
									 "quelque chose que je ne sais pas nommer. »",
							"choix": [{"id": "retour", "label": "Revenir.", "next": "etabli"}]},
}
CHOIX_VILLARD = [
	{"id": "curiosites", "label": "« Les Curiosités sont ouvertes ? »", "next": "curiosites",
	 "condition": {"event": {"id": E_CURIOSITES}}},
	{"id": "curiosites_remettre", "label": "Lui présenter la tête de gargouille.",
	 "condition": {"apport_possible": True}, "action": {"service": "apport", "op": "remettre"}},
	{"id": "curiosites_souvenir", "label": "Montrer l'étiquette des Curiosités.", "next": "curiosites_souvenir",
	 "condition": {"souvenir_porte": True, "event": {"id": E_CURIOSITES}}},
]


# ─── Service `evenements` : ceux qui parlent des fêtes à venir ──────────────────────────

LABEL_FETES = "« Il se prépare quelque chose, en ville ? »"
QUI_PARLE = {
	"pnj:eleonore_de_vaugirard": "Éléonore tourne les pages de son registre jusqu'à une page cornée, et "
								 "suit les lignes du doigt. « {evenements} »",
	"pnj:borin_barbe_de_jais": "Borin pose sa chope et compte sur ses gros doigts. « {evenements} »",
	"pnj:andecombe_coteaux": "Un calendrier de craie est griffonné au mur, derrière le comptoir. Il y "
							 "pose le doigt. « {evenements} »",
	"pnj:fulberte_du_tertre": "Fulberte lève les yeux de ses parchemins et compte sur ses doigts. « {evenements} »",
	"pnj:perrine_boucher": "Perrine se penche par-dessus le comptoir et baisse la voix, comme pour un secret "
						   "que toute la ville connaît. « {evenements} »",
	"pnj:aubergiste_du_coq_de_lutece": "L'aubergiste essuie un gobelet, le repose, en reprend un autre. "
									   "« {evenements} »",
	# Générique : jamais de nom en dur (règle des `pnj:marchand_*`).
	"pnj:marchand_negociant": "{pnj} tire un almanach de sous la balance et l'ouvre à la bonne page. « {evenements} »",
}
NOEUD_FETES = "fetes_a_venir"


# ─── Énigmes de la Fête du portail ──────────────────────────────────────────────────────

CITES_BOLAS = ["Lutècia", "Rome", "Aix", "Bruges", "Orléans", "Rhemi"]
TEXTE_ROUES = ("Sur une table du parvis, trois roues de bois peintes, chacune percée de six crans. Sur "
			   "chaque roue, les mêmes six noms de cités se suivent dans le même ordre, du premier cran au "
			   "sixième : " + ", ".join(CITES_BOLAS) + ". Mahaut la Conteuse frappe la table du plat de la "
			   "main et chante : ")


def enigme_bolas(eid, nom, chant, solution, departs) -> dict:
	return {"_id": eid, "type": "enigme", "nom": nom, "famille": "crans", "lieux": ["lieu:notre_dame"],
			"texte": TEXTE_ROUES + chant,
			"elements": {"pieces": [
				{"id": "premiere", "label": "Première pierre", "crans": 6, "depart": departs[0]},
				{"id": "deuxieme", "label": "Deuxième pierre", "crans": 6, "depart": departs[1]},
				{"id": "troisieme", "label": "Troisième pierre", "crans": 6, "depart": departs[2]}]},
			"solution": {"positions": {"premiere": solution[0], "deuxieme": solution[1], "troisieme": solution[2]}},
			"reussite": "Mahaut tape dans ses mains. « C'est ça ! » Les enfants font tourner leurs ficelles "
						"au-dessus de leurs têtes en criant les trois noms, de plus en plus vite.",
			"echec": "Mahaut secoue la tête et remet les roues à leur place d'un revers de main. « Écoute "
					 "mieux. »",
			"bouton": True,
			"conditions": [{"event": {"id": E_PORTAIL, "enigme": eid}}]}


ENIGMES = [
	enigme_bolas(ENIGME_BOLAS_1, "La bolas du conteur",
				 "« La première pierre vole vers la porte du pape. La deuxième, vers la chapelle aux cinq "
				 "portes. La troisième, chez les drapiers. »",
				 [CITES_BOLAS.index("Rome"), CITES_BOLAS.index("Aix"), CITES_BOLAS.index("Bruges")], [0, 0, 0]),
	enigme_bolas(ENIGME_BOLAS_2, "La bolas qui revient",
				 "« La première pierre vole vers la cité de la paladine venue de nulle part. La deuxième, vers "
				 "la cité qui sacre et n'a pas de portail. La troisième revient ici, d'où le frère l'a "
				 "lancée. »",
				 [CITES_BOLAS.index("Orléans"), CITES_BOLAS.index("Rhemi"), CITES_BOLAS.index("Lutècia")], [0, 0, 1]),
]


# ─── Assemblage ─────────────────────────────────────────────────────────────────────────

def sans_rev(doc: dict) -> dict:
	d = copy.deepcopy(doc)
	d.pop("_rev", None)
	return d


def _inserer_choix(noeud: dict, choix: dict) -> None:
	"""Ajoute un choix juste AVANT la première sortie du dialogue (`next: fin`, ou un choix sans
	suite ni action), à défaut en fin de liste — une seule fois."""
	liste = noeud.setdefault("choix", [])
	if any(c.get("id") == choix["id"] for c in liste):
		return
	sortie = next((i for i, c in enumerate(liste)
				   if c.get("next") == "fin" or (not c.get("next") and not c.get("action"))), len(liste))
	liste.insert(sortie, choix)


def avec_service_evenements(doc: dict, texte: str) -> dict:
	doc = sans_rev(doc)
	doc.setdefault("services", {})["evenements"] = {}
	dl = doc["dialogue"]
	depart = dl["noeuds"][dl["noeud_depart"]]
	_inserer_choix(depart, {"id": "fetes", "label": LABEL_FETES, "next": NOEUD_FETES,
							"condition": {"evenements_a_venir": True}})
	dl["noeuds"][NOEUD_FETES] = {"texte": texte,
								 "choix": [{"id": "retour", "label": "« Merci. »", "next": dl["noeud_depart"]}]}
	return doc


def avec_jury(doc: dict) -> dict:
	doc = sans_rev(doc)
	services = doc.setdefault("services", {})
	apport = services.get("apport") or {}
	premiere = (apport.get("offres") or [apport])[0] if apport else {}
	if apport and (premiere.get("offre") or {}).get("id") != Q_CURIOSITES:
		sys.exit(f"ERREUR : {VILLARD} porte déjà une autre offre d'apport")
	if not apport.get("offres"):  # le concours (dev/gen_curiosites_des_arches.py) garde sa liste
		services["apport"] = {"offre": copy.deepcopy(OFFRE_CURIOSITES),
							  "noeuds": {"accepte": "curiosites_accepte", "partiel": "curiosites_partiel",
										 "remis": "curiosites_remis"}}
	dl = doc["dialogue"]
	for nid, noeud in NOEUDS_VILLARD.items():  # nœuds relus gardés (le concours retouche `curiosites`)
		dl["noeuds"].setdefault(nid, copy.deepcopy(noeud))
	depart = dl["noeuds"][dl["noeud_depart"]]
	for c in CHOIX_VILLARD:
		_inserer_choix(depart, copy.deepcopy(c))
	return doc


def avec_poste(lieu: dict, pnj_id: str, event_id: str) -> dict:
	lieu = sans_rev(lieu)
	entrees = lieu.get("pnj") or []
	if not any((e or {}).get("character") == pnj_id for e in entrees):
		entrees.append({"character": pnj_id, "probabilite": 1,
						"conditions": [{"event": {"id": event_id}}]})
	lieu["pnj"] = entrees
	return lieu


def generer(par_id: dict) -> list:
	"""Le lot COMPLET (avant le filtre du delta) — refuse sur toute faute."""
	docs = []
	for e in EVENTS:
		fautes = calendrier.fautes_event(e)
		if fautes:
			sys.exit(f"ERREUR : {e['_id']} : {fautes}")
		if e.get("musique") and not os.path.isfile(os.path.join(SONS, e["musique"])):
			sys.exit(f"ERREUR : {e['_id']} : musique absente de la sonothèque : {e['musique']}")
	docs += copy.deepcopy(EVENTS)
	docs += copy.deepcopy(SOUVENIRS)
	for e in ENIGMES:
		fautes = enigmes.valider_enigme(e)
		if fautes:
			sys.exit(f"ERREUR : {e['_id']} : {fautes}")
	docs += copy.deepcopy(ENIGMES)
	docs += lieux_lendit() + connexions_lendit()
	docs += copy.deepcopy(PNJ_FETE)
	for pid, (lid, eid) in POSTES.items():
		if lid not in par_id:
			sys.exit(f"ERREUR : {lid} absent du dump")
		docs.append(avec_poste(par_id[lid], pid, eid))
	if VILLARD not in par_id:
		sys.exit(f"ERREUR : {VILLARD} absent du dump")
	docs.append(avec_jury(par_id[VILLARD]))
	for pid, texte in QUI_PARLE.items():
		if pid not in par_id:
			sys.exit(f"ERREUR : {pid} absent du dump")
		docs.append(avec_service_evenements(par_id[pid], texte))
	# Collisions : un doc NEUF ne doit écraser rien d'autre au dump.
	neufs = {d["_id"] for d in EVENTS + SOUVENIRS + ENIGMES + PNJ_FETE + lieux_lendit() + connexions_lendit()}
	for did in neufs:
		ancien = par_id.get(did)
		if ancien and ancien.get("type") not in (None, next(d for d in docs if d["_id"] == did).get("type")):
			sys.exit(f"ERREUR : collision d'_id : {did}")
	# Chaque épreuve de fête est proposée par quelqu'un (sinon le souvenir ne viendrait jamais).
	offertes = set()
	for d in docs:
		ap = (d.get("services") or {}).get("apport") or {}
		offertes |= {(o.get("offre") or {}).get("id") for o in (ap.get("offres") or [ap])}
	for e in EVENTS:
		for q in e["quetes"]:
			if q not in offertes:
				sys.exit(f"ERREUR : {e['_id']} : l'épreuve {q} n'est l'offre de personne")
	for it in [e["souvenir"] for e in EVENTS] + [d["services"]["apport"]["offre"]["item"]
												 for d in PNJ_FETE] + [OFFRE_CURIOSITES["item"]]:
		if it not in par_id and it not in {s["_id"] for s in SOUVENIRS}:
			sys.exit(f"ERREUR : objet absent du dump : {it}")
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


def main(argv):
	with open(dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	lint = lint_dialogues.analyser([d for d in docs if d.get("type") == "pnj"])
	if lint["erreurs"]:
		sys.exit("ERREUR (linter) :\n  " + "\n  ".join(str(t) for t in lint["trouvailles"]))
	docs = delta(docs, par_id)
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
