"""Voie de colonisation (pur) : fonder une implantation hors des cités et la faire grandir.

Décisions de l'Auteur : docs/lore/systemes/20261112_voie_de_colonisation.md (les § cités
ci-dessous sont les siens). Compétence : `telluris-colonisation`.

- Doc `implantation:<hex12>` (état de partie, `type:"implantation"` : les balayages
  `find_docs({"type":"lieu"})` ne le voient pas), relié par un `link:*` à sa case du pays.
- LIEN PUR au lieu modèle (§ 12.3) : le doc ne porte que `modele` ; image, grille et entrées
  sont posées à la lecture par `db.config.get_doc` et retirées à l'écriture — ce module les
  lit donc sur le doc comme sur n'importe quel lieu, et ne les écrit jamais.
- Chiffres : `rules:colonisation` ; tout bloc absent du doc retombe sur `DEFAUTS` (relu par
  `dev/gen_colonisation.py`, qui le pose dans le doc — le point d'édition est le doc).
- AUCUN tick de fond : `rattraper` rejoue le temps écoulé, passe par passe, au passage du
  fondateur ou d'un associé (§ 1, § 10), plafonné à `reglages.rattrapage_max_s` (§ 6).
- Sécurité et moral : DÉRIVÉS à la lecture, jamais stockés (§ 5).

Module pur : DB injectée, il mute sans sauver (l'appelant persiste).

Pas encore en jeu (voir la compétence) : sous-lieux marchands (boutique, atelier, auberge,
étable) et leurs échanges, combat joué d'une attaque, tanière à vider, guilde du joueur,
colons escortés, coffre d'associé."""

import math
import random
import re
import time
import uuid

from utils import images_relais
from utils import proprietes
from utils.recrutement import RANGS

REGLES_ID = "rules:colonisation"
TYPE_DOC = "implantation"
CATEGORIE = "implantation"
CATEGORIE_PAYS = "pays"
CATEGORIE_CITE = "ville"
TAG_MODELE = "modele_colonie"
PREFIXE_TAG_PAYS = "pays_"

FONDATEUR = "fondateur"
ASSOCIE = "associe"
SOUTIEN = "soutien"
VISITEUR = "visiteur"

REPERE = "repere"
SOUS_LIEU = "sous_lieu"
# Natures de bâtiment que le moteur sait faire vivre : le REPÈRE (une fiche au contact) et le
# SOUS-LIEU (un `lieu:colonie_*` où l'on entre, né à la première pose, § 12.4).
NATURES_OUVERTES = (REPERE, SOUS_LIEU)
PREFIXE_SOUS_LIEU = "lieu:colonie_"

EMPLOYE_MORT = "mort"
EMPLOYE_PARTI = "parti"

JOURNAL_MAX = 100   # le carnet a son onglet, filtré par genre : on en garde davantage
# Genres des lignes du carnet (`noter`) — le client en tient les libellés (`COL_GENRES`).
GENRES_JOURNAL = ("association", "population", "batiment", "chantier", "personnel", "don", "feu",
				  "evenement", "caisse", "guilde", "attaque", "entrepot")
JOUR_S = 86400

# Teinte du halo des REPÈRES (§ 12.4) : une couleur qu'aucune famille de métier ne porte
# (`enseignes_icones.FAMILLES`, verrouillé par test) — elle dit qu'on n'y entre pas.
RGB_REPERE = "235, 235, 215"

# ── Valeurs de départ (posées dans `rules:colonisation` par le générateur) ───────────
OR = 10000

DEFAUTS = {
	"temps": {"passe_s": 3600},
	# Abandon (cahier des règles du monde, Auteur 26/11/2026) : sans visite du fondateur, d'un
	# associé ou d'un soutien depuis `apres_s`, l'implantation tombe en ruine et libère son site ;
	# passé `delaissee_part` de ce délai, un visiteur la voit délaissée.
	"ruine": {"apres_s": 60 * 86400, "delaissee_part": 0.5},
	# Icône de l'implantation sur la carte du pays : facultative avant ce palier, imposée ensuite.
	"icones": {"obligatoire_des": "bourg"},
	"stocks_depart": {"nourriture": 12, "bois": 12, "materiaux": 0, "medicaments": 0},
	"stocks_labels": {"nourriture": "Nourriture", "bois": "Bois", "materiaux": "Matériaux",
					  "medicaments": "Médicaments"},
	"stockage_base": 60,          # unités par stock sans entrepôt
	"logements_base": 2,          # la tente du fondateur
	"consommation": {
		"nourriture_par_habitant_jour": 1.0,
		"bois_feu_jour": {"grand": 6.0, "reduit": 2.0},
		"medicaments_par_soin": 1.0,
		"jours_reserve": 3,       # sous ce nombre de jours d'avance, le stock est « bas »
		"materiaux_seuil": 5, "medicaments_seuil": 2,
	},
	# Ce qu'un objet du sac devient une fois donné : premier stock dont une règle le reconnaît
	# (ordre de la liste). `filtres` = clés de `utils/filtres_boutique.filtres_item` ; `tags` = tags
	# du doc item (objets ouvrés sans sous-catégorie propre : cordes, poix, toiles…).
	"depots": [
		{"stock": "nourriture", "filtres": ["conso.nourriture", "conso.boisson"],
		 "sous_categories": ["carcasse", "viande", "volaille", "legume", "fruit", "fruit_sec", "grain", "farine",
							 "baie", "miel", "salaison", "truffe", "raisin", "boulangerie", "cuisine"],
		 "unites_par_kg": 1},
		{"stock": "medicaments", "filtres": ["conso.soin"], "sous_categories": ["herbe"], "unites_par_kg": 10},
		{"stock": "bois", "filtres": ["matiere.bois"], "sous_categories": [], "unites_par_kg": 0.5},
		{"stock": "materiaux", "filtres": ["matiere.metal"], "sous_categories": ["pierre", "sel_gemme"],
		 "tags": ["materiau_construction"], "unites_par_kg": 1},
	],
	"batiments_def": [
		{"id": "habitation", "label": "Habitation", "icone": "🏠", "nature": REPERE, "palier_min": "campement",
		 "prix_cuivre": 5000, "bois": 10, "materiaux": 2, "logements": 5, "postes": {"medecin": 1},
		 "description": "Cinq habitants y logent ; un soignant peut s'y installer."},
		{"id": "entrepot", "label": "Entrepôt", "icone": "📦", "nature": REPERE, "palier_min": "campement",
		 "prix_cuivre": 5000, "bois": 12, "materiaux": 2, "stockage": 100,
		 "postes": {"intendant": 1, "bucheron": 1, "carrier": 1, "batisseur": 1},
		 "description": "Agrandit les quatre réserves ; intendant, bûcheron, carrier et bâtisseur y ont leur poste."},
		{"id": "poste_de_garde", "label": "Poste de garde", "icone": "🛡️", "nature": REPERE, "palier_min": "campement",
		 "prix_cuivre": 8000, "bois": 15, "materiaux": 5, "postes": {"garde": 2, "chasseur": 1},
		 "description": "Deux gardes et un chasseur : la nuit est couverte, le territoire se lit."},
		{"id": "ferme", "label": "Ferme", "icone": "🌾", "nature": REPERE, "palier_min": "hameau",
		 "prix_cuivre": 10000, "bois": 20, "materiaux": 5, "postes": {"agriculteur": 2, "eleveur": 1, "pecheur": 1},
		 "description": "Cultures, élevage et pêche nourrissent le lieu."},
		# Boutiques (Auteur, 13/11) : achetées UNE PAR UNE, posées, et elles fonctionnent EXACTEMENT
		# comme en ville (`comme_en_ville`) : une boutique de cité, son tenancier générique, aucun
		# PNJ à engager, aucun bois ni matériau. `toutes_categories` : chaque métier de cité
		# (marchand générique et image présents) est un achat ; une grande maison coûte
		# `prix_grande_maison` et attend `palier_grande_maison`.
		{"id": "etable", "label": "Étable", "icone": "🐴", "nature": SOUS_LIEU, "palier_min": "bourgade",
		 "prix_cuivre": 20000, "bois": 0, "materiaux": 0, "categorie": "etable", "comme_en_ville": True,
		 "description": "Une étable comme en ville : montures et harnachement."},
		{"id": "auberge", "label": "Auberge", "icone": "🍺", "nature": SOUS_LIEU, "palier_min": "bourgade",
		 "prix_cuivre": 30000, "bois": 0, "materiaux": 0, "categorie": "auberge", "comme_en_ville": True,
		 "description": "Une auberge comme en ville : salle commune, tableau d'information, nuit."},
		{"id": "boutique", "label": "Boutique", "icone": "🧺", "nature": SOUS_LIEU, "palier_min": "bourgade",
		 "prix_cuivre": 20000, "bois": 0, "materiaux": 0, "comme_en_ville": True, "toutes_categories": True,
		 "prix_grande_maison": 200000, "palier_grande_maison": "bourg",
		 "description": "Une boutique comme en ville : elle vend, achète, fabrique et prend commande."},
		# Ancien atelier à métier choisi : fondu dans `boutique` (chaque atelier de cité y est un achat).
		{"id": "atelier", "label": "Atelier", "icone": "⚒️", "nature": SOUS_LIEU, "palier_min": "bourgade",
		 "prix_cuivre": 25000, "bois": 0, "materiaux": 0, "comme_en_ville": True, "catalogue": False,
		 "familles": ["armes", "soins", "artisanat"]},
		# La maison de la guilde du joueur (§ 9) : née avec la guilde (jamais au catalogue), posée
		# comme tout sous-lieu ; tenue par le fondateur lui-même, elle n'attend aucun tenancier.
		# Ses spécialistes ne servent qu'à partir de l'échelon qui les ouvre.
		{"id": "maison_guilde", "label": "Maison de la guilde", "icone": "🏰", "nature": SOUS_LIEU,
		 "palier_min": "village", "prix_cuivre": 0, "bois": 0, "materiaux": 0, "catalogue": False,
		 "categorie": "guilde_colonie", "image_prefixe": "guilde_aventuriers_interieur_europe", "sans_tenancier": True,
		 "postes": {"maitre_d_armes": 1, "archiviste": 1},
		 "description": "Le siège de votre guilde : tableau de recrues, missions, matériel commun."},
		# Le négoce (§ 8) : le négociant et son personnel vendent la production du lieu à ses boutiques.
		{"id": "comptoir", "label": "Comptoir de négoce", "icone": "⚖️", "nature": REPERE, "palier_min": "bourgade",
		 "prix_cuivre": 15000, "bois": 20, "materiaux": 10,
		 "postes": {"marchand": 1, "commis": 1, "charretier": 1, "teneur_livres": 1, "crieur": 1},
		 "activite": {"metier": "marchand", "categories": ["negociant"]},
		 "effets_metier": {"commis": {"prospection": 2}, "charretier": {"portage_kg": 200},
						   "teneur_livres": {"caisse_facteur": 2}, "crieur": {"crieur": 2}},
		 "description": "Le négociant vend aux boutiques du lieu la production des fermes, coupes et carrières ; "
						"commis, charretier, teneur de livres et crieur l'épaulent."},
	],
	# `requis_pour` : la fortification minimale du palier à ATTEINDRE (§ 4) ; sans ce champ,
	# une défense au-delà du minimum, lue dans le panneau seul (§ 12.1).
	"fortifications": [
		{"id": "palissade", "label": "Palissade complète et porte", "palier_min": "campement",
		 "requis_pour": "hameau", "prix_cuivre": 2 * OR, "bois": 40, "materiaux": 5, "defense": 4},
		{"id": "fosse_tours", "label": "Fossé et tours", "palier_min": "hameau",
		 "requis_pour": "bourgade", "prix_cuivre": 8 * OR, "bois": 80, "materiaux": 40, "defense": 3},
		{"id": "enceinte", "label": "Enceinte et portes fortifiées", "palier_min": "bourgade",
		 "requis_pour": "village", "prix_cuivre": 30 * OR, "bois": 100, "materiaux": 150, "defense": 3},
		{"id": "murailles", "label": "Murailles", "palier_min": "village",
		 "requis_pour": "bourg", "prix_cuivre": 100 * OR, "bois": 100, "materiaux": 400, "defense": 3},
		{"id": "systeme_defensif", "label": "Système défensif complet", "palier_min": "petite_ville",
		 "requis_pour": "ville", "prix_cuivre": 1000 * OR, "bois": 300, "materiaux": 1200, "defense": 3},
		{"id": "eclairage", "label": "Éclairage des abords", "palier_min": "campement",
		 "prix_cuivre": 5000, "bois": 10, "materiaux": 0, "defense": 1},
		{"id": "tour_de_guet", "label": "Tour de guet", "palier_min": "hameau",
		 "prix_cuivre": 3 * OR, "bois": 30, "materiaux": 20, "defense": 2},
	],
	# S'AJOUTENT aux métiers de `rules:proprietes` (jamais recopiés). `produit` : unités par
	# jour et par PNJ au poste, pondérées par l'axe `axe` de la fiche de site.
	"metiers_def": [
		{"id": "agriculteur", "label": "Agriculteur", "cout_embauche_cuivre": 400,
		 "produit": {"stock": "nourriture", "par_jour": 4, "axe": "nourriture",
					 "items": ["item:grain_de_froment", "item:grain_d_orge", "item:grain_de_seigle"]}},
		{"id": "eleveur", "label": "Éleveur", "cout_embauche_cuivre": 400,
		 "produit": {"stock": "nourriture", "par_jour": 3, "axe": "nourriture",
					 "items": ["item:oeufs_de_ferme", "item:motte_de_beurre"]}},
		{"id": "chasseur", "label": "Chasseur", "cout_embauche_cuivre": 600,
		 "produit": {"stock": "nourriture", "par_jour": 2, "axe": "nourriture", "items": ["item:viande"]}},
		{"id": "pecheur", "label": "Pêcheur", "cout_embauche_cuivre": 400,
		 "produit": {"stock": "nourriture", "par_jour": 3, "axe": "eau", "exige_axe": True}},
		{"id": "bucheron", "label": "Bûcheron", "cout_embauche_cuivre": 400,
		 "produit": {"stock": "bois", "par_jour": 5, "axe": "materiaux", "items": ["item:Rondin_de_Chene"]}},
		{"id": "carrier", "label": "Carrier", "cout_embauche_cuivre": 500,
		 "produit": {"stock": "materiaux", "par_jour": 3, "axe": "materiaux", "items": ["item:pierre"]}},
		{"id": "batisseur", "label": "Bâtisseur", "cout_embauche_cuivre": 800},
		{"id": "maitre_d_armes", "label": "Maître d'armes", "cout_embauche_cuivre": 3000},
		{"id": "archiviste", "label": "Archiviste", "cout_embauche_cuivre": 2000},
		{"id": "aubergiste", "label": "Aubergiste", "cout_embauche_cuivre": 800},
	],
	"metiers_roles": {"gardes": ["garde", "gardien"], "soignants": ["medecin", "apothicaire"],
					  "pisteurs": ["chasseur"], "intendants": ["intendant"], "batisseurs": ["batisseur"]},
	# Vente de la production (§ 8) : au-delà de `surplus_facteur` × le seuil « bas » d'un stock,
	# une unité d'objet part pour `unites_par_objet` unités du stock. Ateliers : 2 jours au plus.
	"echanges": {"passes_max": 48, "surplus_facteur": 2, "unites_par_objet": 1,
				 "prospection_base": 3, "portage_kg": 20, "decote_sans_negociant": 0.2,
				 "seuil_refus": 1, "caisse_max_par_rang": 5000, "journal_max": 20},
	"montures_etable": ["espece:ane", "espece:mulet", "espece:cheval"],
	# La guilde du joueur (§ 9) : ce que chaque échelon coûte et ouvre (CUMULATIF). Les échelons
	# eux-mêmes (id, libellé, palier) sont dans `guilde.echelons` (première livraison).
	"guilde_echelons": {
		"auberge_aventuriers": {"prix_cuivre": 100 * OR, "fonctions": ["recrutement", "expeditions"]},
		"maison_aventuriers": {"prix_cuivre": 300 * OR, "fonctions": ["missions"]},
		"demeure_aventuriers": {"prix_cuivre": 1000 * OR, "fonctions": ["specialistes", "coffre"]},
		"guilde_aventuriers": {"prix_cuivre": 3000 * OR, "fonctions": ["donjons", "defense"]},
		"grande_guilde_aventuriers": {"prix_cuivre": 8000 * OR, "fonctions": ["attraction"]},
	},
	"guilde_reglages": {"commission": 0.2, "coffre_kg": 500, "defense": 5, "attraction": 1.5,
						"bonus_maitre_d_armes": 0.1, "bonus_archiviste": 0.25},
	# Missions confiées aux compagnons d'un membre, résolues au passage (§ 9). `fonction` :
	# celle de l'échelon qui les ouvre.
	"missions": [
		{"id": "patrouille", "label": "Patrouille des environs", "fonction": "expeditions",
		 "duree_s": 4 * 3600, "difficulte": 6, "recompense_cuivre": 2000, "xp": 60},
		{"id": "escorte_marchande", "label": "Escorte d'un convoi marchand", "fonction": "missions",
		 "duree_s": 8 * 3600, "difficulte": 15, "recompense_cuivre": 6000, "xp": 150},
		{"id": "prime", "label": "Prime sur une bête", "fonction": "missions",
		 "duree_s": 12 * 3600, "difficulte": 25, "recompense_cuivre": 12000, "xp": 250},
		{"id": "donjon_proche", "label": "Exploration d'un donjon alentour", "fonction": "donjons",
		 "duree_s": 24 * 3600, "difficulte": 45, "recompense_cuivre": 40000, "xp": 600},
	],
	# Un garde nommé, quand il se bat aux côtés du fondateur (§ 6) : un combattant standard.
	"garde_combattant": {"voc": "guerrier", "niveau": 2,
						 "caracts": {"V": 6, "F": 30, "R": 30, "Ag": 25, "Vol": 20, "Int": 15, "Cha": 15, "Ch": 15},
						 "slots": {"main_droite": "item:Epee_courte", "torse": "item:Armure_matelassee"}},
	# Repos au feu : les lignes de la nuit (chacune autonome, joueur au « vous »).
	"nuit_feu": [
		"Les braises claquent ; quelqu'un remet une bûche sans un mot.",
		"Au-delà de la lueur, des yeux s'allument un instant, puis s'éteignent.",
		"Un garde fait le tour du camp, sa lanterne balançant au bout du bras.",
		"La fumée monte droit : demain sera clair.",
		"Une chouette s'interroge dans les arbres ; personne ne lui répond.",
		"Vous vous réveillez une fois, le dos froid, et vous rapprochez des braises.",
		"On chuchote près du feu : une histoire de loup qui parlait, que nul ne croit.",
		"Le vent tourne et rabat la fumée ; on tousse, on rit, on se rendort.",
		"Le ciel pâlit à l'est. Quelqu'un attise déjà le feu pour la soupe.",
		"Un enfant s'est endormi contre un sac de grain, une miche entamée à la main.",
	],
	# Ce que l'associé y gagne (§ 10) : prix de faveur (relation minimale dans les boutiques du
	# lieu, remise à l'auberge), entrepôt commun, petit coffre dans une habitation, colons.
	"associes_reglages": {"faveur_relation": 80, "remise_auberge": 0.5, "entrepot_kg_par_entrepot": 300,
						  "coffre_associe_kg": 30, "colons_max": 5, "colons_distance_max": 25,
						  "colons_duree_s": 2 * JOUR_S},
	"intendant_economie": 0.1,    # part de nourriture épargnée (non cumulatif)
	# Autonomie des approvisionnements : ce que les PNJ font SANS le joueur.
	# - `glanage` : unités par habitant COMPTÉ et par jour (× facteur de l'axe `glanage_axes`).
	# - `soignant` : médicaments par soignant au poste et par jour (× facteur de son axe).
	# - Achats de l'intendant (consignes par stock du fondateur, éteintes par défaut) : jusqu'au
	#   seuil « bas », sur la caisse du lieu, plafond de dépense par jour : boutiques du lieu
	#   d'abord, puis convoi du charretier vers la cité la plus proche (`prix_unite_cite` majoré
	#   de `majoration_par_case` par case, livré `duree_par_case_s` × distance plus tard),
	#   enfin troc d'un surplus (`troc_taux` unités données pour une reçue ; négociant : `troc_taux_negociant`).
	"approvisionnement": {
		"glanage": {"nourriture": 0.3, "bois": 0.2},
		"glanage_axes": {"nourriture": "nourriture", "bois": "materiaux"},
		"soignant": {"par_jour": 1.0, "axe": "nourriture"},
		"plafond_jour_defaut": 500,
		"prix_unite_cite": {"nourriture": 4, "bois": 6, "materiaux": 15, "medicaments": 40},
		"majoration_par_case": 0.02, "duree_par_case_s": 600, "livraisons_max": 4,
		"troc_taux": 2.0, "troc_taux_negociant": 1.5,
		"metiers_charretier": ["charretier"],
	},
	"reparation_materiaux": 5,
	"candidats_duree_s": JOUR_S,
	# Fiche de site (§ 3) : mots-clés cherchés dans les `terrain_tags` des zones qui couvrent
	# la case et dans les tags du pays. Note 0-3 par axe.
	"site": {
		"rayon_eau": 2, "rayon_donjon": 6,
		"facteur_axe": [0.5, 0.75, 1.0, 1.25],
		"mots": {
			"eau": ["source", "riviere", "lac", "cascade", "oasis", "delta", "marais", "cote", "fjord",
					"lagune", "berge", "eau"],
			"nourriture": ["plaine", "herbe", "champ", "culture", "vallee", "bocage", "verger", "ferme",
						   "foret", "bois", "savane", "alpage", "estive", "jardin", "vigne", "steppe"],
			"materiaux": ["foret", "bois", "conifere", "jungle", "bambou", "pierre", "roche", "rocher",
						  "carriere", "calcaire", "falaise", "montagne", "colline", "eboulis"],
			"commerce": ["riviere", "cote", "mer", "delta", "chemin", "plage", "lagune"],
			"defense": ["colline", "plateau", "falaise", "montagne", "rocher", "ile", "gorge", "pente"],
		},
		"categories_donjon": ["portail", "temple_portail", "grotte"],
		"mots_axe": {
			"eau": ["aucune eau proche", "un point d'eau", "de l'eau en suffisance", "de l'eau en abondance"],
			"nourriture": ["terre ingrate", "terre maigre", "terre généreuse", "terre d'abondance"],
			"materiaux": ["ni bois ni pierre", "peu de matériaux", "bois ou pierre à portée", "bois et pierre à foison"],
			"commerce": ["à l'écart de tout", "loin des routes", "bien relié", "au carrefour des échanges"],
			"defense": ["terrain ouvert", "peu d'abri", "bonne position", "position forte"],
			"danger": ["contrée paisible", "contrée surveillée", "contrée dangereuse", "contrée redoutable"],
		},
		# Ressources de zone comptées par NATURE : +1 par ressource distincte sur l'axe de sa
		# nature (plafond 3). Le premier axe dont la catégorie OU la sous-catégorie correspond gagne.
		"ressources_axes": {
			"materiaux": {"categories": ["metal"], "sous_categories": ["arbre", "pierre", "sel_gemme"]},
			"nourriture": {"categories": [], "sous_categories": ["herbe", "graines", "fleur", "racine", "seve", "plumes"]},
			"eau": {"categories": [], "sous_categories": ["eau"]},
		},
		# Danger = rang de la PIRE rencontre possible (mesure des traces) : aucune rencontre → 0,
		# F → 1 … S+ → 8 ; donjon proche ou zone dangereuse : +1 au total, s'il y a des rencontres.
		"danger_par_rang": {r: i + 1 for i, r in enumerate(RANGS)},
		"danger_max": len(RANGS),
		"mots_danger": ["contrée paisible", "vermine aux alentours", "bêtes dangereuses", "contrée hantée de monstres",
						"contrée infestée", "contrée redoutable", "contrée maudite", "terre de légendes",
						"terre d'apocalypse"],
		# Ventes tirées des ressources du site (axe du métier) ; `remplace` : seuls ceux du site
		# (repli sur `produit.items` à défaut), sinon ajoutés à la liste habituelle. `tier_bois` :
		# l'arbre se vend en pièce de ce tier, de la même essence.
		"ventes_du_site": {
			"bucheron": {"categories": [], "sous_categories": ["arbre"], "tier_bois": "rondin", "remplace": True},
			"carrier": {"categories": ["metal"], "sous_categories": ["pierre", "sel_gemme"], "remplace": False},
		},
	},
	"securite": {
		"plafond": 95,            # la sécurité n'atteint jamais le maximum (§ 5)
		"base_physique": 2, "feu_grand": 2,
		"habitants_par_garde": 8,
		"connaissance": {"1": 8, "2": 6, "3": 4, "4": 20, "aucune": 20}, "bonus_pisteur": 4,
		"mots": [[25, "à découvert"], [45, "précaire"], [65, "gardée"], [80, "sûre"], [101, "solide"]],
	},
	"moral": {
		"base": 50, "fenetre_s": 7 * JOUR_S,
		"nourriture_ok": 10, "nourriture_basse": -20, "nourriture_vide": -30,
		"loge": 5, "mal_loge": -10, "soignant": 5,
		"attaque": -5, "attaque_min": -20, "mort": -8, "mort_min": -30,
		"prosperite": 5, "reputation_par_rang": 2,
		"feu": {"grand": 5, "reduit": -5},
		"expedition": 2, "securite_diviseur": 5,
		"mots": [[25, "abattu"], [45, "inquiet"], [60, "stable"], [80, "confiant"], [101, "radieux"]],
	},
	"population": {
		"arrivee_proba": 0.04, "arrivee_moral_min": 50, "arrivee_securite_min": 35,
		"depart_moral": 25, "depart_proba": 0.05,
		"depart_nomme_moral": 15, "depart_nomme_proba": 0.02,
	},
	"sante": {
		"maladie_par_habitant": 0.002, "maladie_max": 0.2,
		"guerison_soignee": 0.25, "guerison_partielle": 0.1, "guerison_seule": 0.04,
		"mort_seule": 0.01,
	},
	"menace": {
		"remarque_proba": 0.01, "feu": {"grand": 1.5, "reduit": 0.7},
		"harcele_proba": 0.008, "pillage_proba": 0.05, "pillage_part": 0.05,
		"taniere_proba": 0.01, "taniere_par_pisteur": 0.03,
		# « plus rare et plus grave à mesure que le lieu grandit » (§ 4)
		"attaque_proba": {"campement": 0.03, "hameau": 0.015, "bourgade": 0.015, "village": 0.008,
						  "bourg": 0.003, "petite_ville": 0.003, "ville": 0.001},
		"nuit_sans_garde": 2.0,   # facteur d'attaque sans garde au poste (§ 5, Nuit)
		# Présence du fondateur ou d'un associé : l'attaque se JOUE (§ 6). Laissée sans réponse
		# `delai_defense_s`, elle se résout comme en son absence.
		"delai_defense_s": 900,
		"assaillants_base": 2,          # + rang du palier : « plus grave à mesure qu'il grandit »
		"taniere_meute": 3,             # bêtes dans la tanière (+ rang du palier)
		"repousse_s": 7 * JOUR_S,       # tanière vidée : une autre bête s'installe ensuite
		"mots": {"0": "aucune menace connue", "1": "une bête rôde dans les environs",
				 "2": "la bête a remarqué le lieu", "3": "elle s'en prend aux troupeaux et aux réserves",
				 "4": "sa tanière est localisée"},
	},
}


def now_epoch() -> int:
	return int(time.time())


def _int(v, defaut=0) -> int:
	try:
		return int(v)
	except (TypeError, ValueError):
		return defaut


def _num(v, defaut=0.0) -> float:
	try:
		return float(v)
	except (TypeError, ValueError):
		return defaut


def _par_id(liste, ident) -> dict | None:
	return next((x for x in liste or [] if isinstance(x, dict) and x.get("id") == ident), None)


def regles(get_doc_fn) -> dict:
	"""Valeur de `rules:colonisation`, chaque bloc de `DEFAUTS` absent du doc repris des
	défauts. Doc absent ⇒ aucun palier : rien ne se fonde, rien ne casse."""
	valeur = dict(((get_doc_fn(REGLES_ID) or {}).get("value")) or {})
	for cle, defaut in DEFAUTS.items():
		if cle not in valeur:
			valeur[cle] = defaut
		elif isinstance(defaut, dict) and isinstance(valeur[cle], dict):
			valeur[cle] = {**defaut, **valeur[cle]}
	return valeur


def est_implantation(doc: dict | None) -> bool:
	return (doc or {}).get("type") == TYPE_DOC


CHAMPS_PUBLICS = ("type", "categorie", "label", "image", "lieu_parent", "palier", "fondateur_nom")


def details_publics(doc: dict) -> dict:
	"""Ce qu'une LISTE de lieux (liens d'une case) peut montrer d'une implantation à
	n'importe qui ; tout autre doc est rendu tel quel."""
	if not est_implantation(doc):
		return doc
	return {k: doc[k] for k in CHAMPS_PUBLICS if k in doc}


# ── Paliers ──────────────────────────────────────────────────────────────────────────

def paliers(reg: dict) -> list:
	return list(reg.get("paliers") or [])


def palier_def(reg: dict, palier_id) -> dict | None:
	return _par_id(paliers(reg), palier_id)


def rang_palier(reg: dict, palier_id) -> int:
	"""Position du palier dans l'échelle (0 = Campement) ; inconnu ⇒ 0."""
	return next((i for i, p in enumerate(paliers(reg)) if p.get("id") == palier_id), 0)


def palier_suivant(reg: dict, palier_id) -> dict | None:
	liste = paliers(reg)
	i = rang_palier(reg, palier_id)
	return liste[i + 1] if i + 1 < len(liste) else None


def palier_atteint(reg: dict, palier_id, minimum) -> bool:
	return rang_palier(reg, palier_id) >= rang_palier(reg, minimum)


# ── Site (§ 2, § 3) ──────────────────────────────────────────────────────────────────

def distance(a, b) -> int:
	"""Cases entre deux positions `[x, y]` de la carte du pays (Chebyshev : un pas en
	diagonale vaut un pas, comme le déplacement)."""
	return max(abs(_int(a[0]) - _int(b[0])), abs(_int(a[1]) - _int(b[1])))


def _xy(position) -> list:
	if isinstance(position, dict):
		return [_int(position.get("x")), _int(position.get("y"))]
	return [_int(position[0]), _int(position[1])]


def lieux_relies(connexions: list, pays_id, get_doc_fn) -> list:
	"""`[{"id", "label", "categorie", "pos"}]` : chaque lieu relié à une case de la carte du
	pays (connexions du pays, nœud du pays porteur d'un `pos`). Dédoublonné par lieu et case."""
	out, vus = [], set()
	for conn in connexions or []:
		nodes = [n for n in conn.get("nodes") or [] if isinstance(n, dict)]
		ici = [n for n in nodes if n.get("lieu") == pays_id and len(n.get("pos") or []) >= 2]
		for autre in (n for n in nodes if n.get("lieu") != pays_id):
			doc = get_doc_fn(autre.get("lieu")) or {}
			for n in ici:
				cle = (autre.get("lieu"), n["pos"][0], n["pos"][1])
				if cle in vus:
					continue
				vus.add(cle)
				out.append({"id": autre.get("lieu"), "label": doc.get("label", ""),
							"categorie": doc.get("categorie"), "pos": [n["pos"][0], n["pos"][1]]})
	return out


def cites(relies: list) -> list:
	return [l for l in relies or [] if l.get("categorie") == CATEGORIE_CITE]


def cites_de_la_charte(relies: list, position) -> list:
	"""Les cités les plus proches de la case : à égale distance, toutes se valent (§ 2)."""
	pos = _xy(position)
	villes = cites(relies)
	if not villes:
		return []
	mini = min(distance(v["pos"], pos) for v in villes)
	out, vus = [], set()
	for v in villes:
		if distance(v["pos"], pos) == mini and v["id"] not in vus:
			vus.add(v["id"])
			out.append(v)
	return out


def case_marchable(lieu_doc: dict, x: int, y: int) -> bool:
	cells = (lieu_doc or {}).get("cells") or []
	return 0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x] == 1


def rang_suffisant(character: dict, reg: dict) -> bool:
	"""Rang de guilde minimal (§ 2) : le MEILLEUR rang du personnage, toutes cités confondues."""
	minimum = (reg.get("reglages") or {}).get("rang_min", RANGS[-1])
	if minimum not in RANGS:
		return False
	rangs = [r for r in ((character or {}).get("rangs_guilde") or {}).values() if r in RANGS]
	return bool(rangs) and max(RANGS.index(r) for r in rangs) >= RANGS.index(minimum)


def implantations_de(character: dict) -> list:
	return list((character or {}).get("implantations") or [])


def peut_fonder(character: dict, pays_doc: dict, position, relies: list, implantations: list,
				reg: dict, now: int | None = None) -> tuple[bool, str]:
	"""Les règles du § 2, dans l'ordre où on les dit au joueur. `implantations` = docs des
	implantations déjà posées sur CE pays (tous fondateurs). Une implantation EN RUINE ne
	compte plus : ni dans les distances, ni comme point de connexion, ni pour son fondateur."""
	ruines = {i.get("_id") for i in implantations or [] if en_ruine(i, reg, now)}
	if ruines:
		relies = [l for l in relies or [] if l.get("id") not in ruines]
		implantations = [i for i in implantations if i.get("_id") not in ruines]
	r = reg.get("reglages") or {}
	if not paliers(reg):
		return False, "La colonisation n'est pas ouverte."
	if (pays_doc or {}).get("categorie") != CATEGORIE_PAYS:
		return False, "Une implantation se fonde en pleine contrée, sur la carte d'un pays."
	if not rang_suffisant(character, reg):
		return False, f"La charte exige le rang {r.get('rang_min', '?')} de la Guilde."
	pos = _xy(position)
	if not case_marchable(pays_doc, pos[0], pos[1]):
		return False, "On ne s'établit pas sur cette case."
	# Aucun point de connexion (cité, capitale ou non, donjon, autre implantation…) : la carte
	# reste lisible, une case = un lieu. `distance_cite_min` (1 par défaut) n'ajoute rien au-delà.
	if any(l["pos"] == pos for l in relies or []):
		return False, "Cette case est déjà un point de connexion : choisissez une case libre."
	if any(distance(v["pos"], pos) < _int(r.get("distance_cite_min")) for v in cites(relies)):
		return False, f"Trop près d'une Cité-État : il faut au moins {_int(r.get('distance_cite_min'))} cases."
	miennes = sum(1 for i in implantations or [] if i.get("fondateur") == (character or {}).get("_id"))
	if miennes >= _int(r.get("implantations_par_pays"), 1):
		return False, "Vous avez déjà une implantation dans ce pays."
	if any(distance((i.get("origine") or {}).get("pos") or [0, 0], pos) < _int(r.get("distance_implantation_min"))
		   for i in implantations or []):
		return False, (f"Trop près d'une autre implantation : il faut au moins "
					   f"{_int(r.get('distance_implantation_min'))} cases.")
	return charte_valable(character, relies, pos)


def offre_fonder(character: dict, pays_doc: dict, position, get_doc_fn, find_docs_fn,
				 connexions_fn) -> bool:
	"""Le bouton « 🏕️ Fonder une implantation » n'apparaît que là où `peut_fonder` dit oui
	(rendu de `/play` ET réponse de chaque pas). Sans charte ou hors d'un pays : aucune lecture."""
	if (pays_doc or {}).get("categorie") != CATEGORIE_PAYS or not charte_de(character):
		return False
	pays_id = pays_doc.get("_id")
	relies = lieux_relies(connexions_fn(pays_id), pays_id, get_doc_fn)
	implantations = find_docs_fn({"type": TYPE_DOC, "lieu_parent": pays_id}) or []
	return peut_fonder(character, pays_doc, position, relies, implantations, regles(get_doc_fn))[0]


# ── La charte (§ 2) : achetée au bureau d'un maître de guilde ────────────────────────
CATEGORIE_BUREAU = "bureau_maitre_guilde"
CHAMP_CHARTE = "charte_colonie"


def est_bureau_de_guilde(lieu_doc: dict | None) -> bool:
	return (lieu_doc or {}).get("categorie") == CATEGORIE_BUREAU


def charte_de(character: dict) -> dict | None:
	c = (character or {}).get(CHAMP_CHARTE)
	return c if isinstance(c, dict) and c.get("cite") else None


def peut_acheter_charte(character: dict, bureau_doc: dict, reg: dict) -> tuple[bool, str]:
	"""Au bureau du maître de guilde d'une cité : le rang de la charte, une charte à la fois."""
	if not paliers(reg):
		return False, "La colonisation n'est pas ouverte."
	if not est_bureau_de_guilde(bureau_doc) or not bureau_doc.get("lieu_parent"):
		return False, "La charte s'achète au bureau d'un maître de guilde."
	if not rang_suffisant(character, reg):
		return False, f"La charte exige le rang {(reg.get('reglages') or {}).get('rang_min', '?')} de la Guilde."
	tenue = charte_de(character)
	if tenue:
		return False, f"Vous tenez déjà une charte de {tenue.get('label') or 'la Guilde'}."
	return True, ""


def delivrer_charte(character: dict, cite_doc: dict, prix: int, now: int | None = None) -> dict:
	"""La charte est attachée à la CITÉ du maître qui l'a signée (son bureau pend à elle)."""
	charte = {"cite": cite_doc.get("_id"), "label": cite_doc.get("label", ""), "prix": int(prix),
			  "at": now_epoch() if now is None else now}
	character[CHAMP_CHARTE] = charte
	return charte


def charte_valable(character: dict, relies: list, position) -> tuple[bool, str]:
	"""La charte ne vaut que là où sa cité est la plus proche (à égale distance, toutes se
	valent, § 2)."""
	charte = charte_de(character)
	plus_proches = cites_de_la_charte(relies, position)
	noms = " ou ".join(c.get("label") or c["id"] for c in plus_proches) or "aucune cité"
	if not charte:
		return False, f"Il vous faut une charte, achetée au bureau du maître de guilde de {noms}."
	if charte["cite"] not in {c["id"] for c in plus_proches}:
		return False, (f"Votre charte vient de {charte.get('label') or charte['cite']} : ici, elle "
					   f"doit être signée par le maître de guilde de {noms}.")
	return True, ""


def consommer_charte(character: dict) -> dict | None:
	return character.pop(CHAMP_CHARTE, None)


def placements_actifs(pays_doc: dict, position) -> list:
	"""Placements de zone d'influence qui couvrent la case (test géométrique de `zones`)."""
	from utils import zones
	pos = _xy(position)
	return [p for p in (pays_doc or {}).get("zone_influences") or []
			if p.get("zone") and zones.est_dans_zone(pos[0], pos[1], p["zone"], [p])]


def slug_pays(pays_id) -> str:
	return str(pays_id or "").split(":", 1)[-1]


def tags_site(pays_doc: dict, position, zone_defs: dict) -> list:
	"""Tags du site (§ 12.2) : ceux de la zone d'influence qui couvre la case, puis ceux du
	pays parent, puis `pays_<slug>`."""
	from utils import zones
	tags = list(zones.terrain_tags_actifs(placements_actifs(pays_doc, position), zone_defs))
	for t in list((pays_doc or {}).get("tags") or []) + [PREFIXE_TAG_PAYS + slug_pays((pays_doc or {}).get("_id"))]:
		if t and t not in tags:
			tags.append(t)
	return tags


def _correspond(doc: dict, filtre: dict) -> bool:
	"""L'objet entre dans un filtre `{categories, sous_categories}` (l'une OU l'autre)."""
	return bool(doc) and (doc.get("categorie") in ((filtre or {}).get("categories") or [])
						  or doc.get("sous_categorie") in ((filtre or {}).get("sous_categories") or []))


def axe_de_ressource(doc: dict, reg: dict) -> str | None:
	"""Axe que relève une ressource de zone, d'après sa nature (`site.ressources_axes`)."""
	for axe, filtre in ((reg.get("site") or {}).get("ressources_axes") or {}).items():
		if _correspond(doc, filtre):
			return axe
	return None


def ressources_du_site(pays_doc: dict, zones_ici: set) -> list:
	"""Ids DISTINCTS des ressources du pays rattachées à une zone qui couvre la case (ordre du doc)."""
	out = []
	for r in (pays_doc or {}).get("ressources") or []:
		i = r.get("ressource")
		if i and i not in out and set(zones_ici or ()) & set(r.get("zones") or []):
			out.append(i)
	return out


def danger_max(reg: dict) -> int:
	return max(1, _int((reg.get("site") or {}).get("danger_max"), len(RANGS)))


def danger_relatif(site: dict, reg: dict) -> float:
	"""Note de danger (0…`danger_max`) ramenée sur l'échelle 0-3 des formules de sécurité et de
	menace : mêmes effets aux extrêmes qu'avant le passage au rang."""
	return _int(((site or {}).get("danger") or {}).get("note")) * 3 / danger_max(reg)


def fiche_site(pays_doc: dict, position, zone_defs: dict, relies: list, reg: dict,
			   items: dict | None = None, menace: dict | None = None) -> dict:
	"""Les six axes du § 3, LUS sur la carte du pays autour de la case — rien n'est saisi par
	site, rien n'est stocké. `{axe: {"note", "max", "mots", "details": [str]}}` ; un axe relevé
	par des ressources porte aussi `ressources` (ids, lus par les ventes des métiers).
	`items` = {id: doc} des ressources du pays ; `menace` = `traces.menace_lieu` à la case
	(None : aucune rencontre possible ⇒ danger 0). `pays_doc` PEUPLÉ (`zones.peupler_lieu`)."""
	from utils import potentiel, zones
	conf = reg.get("site") or {}
	mots = conf.get("mots") or {}
	pos = _xy(position)
	actifs = placements_actifs(pays_doc, pos)
	tags = set(tags_site(pays_doc, pos, zone_defs))
	cells = (pays_doc or {}).get("cells") or []

	def note_tags(axe):
		trouves = [m for m in mots.get(axe) or [] if m in tags]
		return min(3, len(trouves)), trouves

	fiche = {}
	for axe in ("eau", "nourriture", "materiaux", "defense"):
		n, trouves = note_tags(axe)
		fiche[axe] = {"note": n, "details": trouves}
	# Eau : une case d'eau (terrain 5) à portée vaut un point d'eau, même sans zone peinte.
	rayon = _int(conf.get("rayon_eau"), 2)
	if any(0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x] == 5
		   for y in range(pos[1] - rayon, pos[1] + rayon + 1) for x in range(pos[0] - rayon, pos[0] + rayon + 1)):
		fiche["eau"]["note"] = min(3, fiche["eau"]["note"] + 1)
		fiche["eau"]["details"].append("eau à portée")
	# Ressources de la contrée : chacune relève l'axe de sa nature (+1 par ressource distincte).
	zones_ici = zones.cles_actives(actifs)
	for i in ressources_du_site(pays_doc, zones_ici):
		doc = (items or {}).get(i) or {}
		axe = axe_de_ressource(doc, reg)
		if axe not in fiche:
			continue
		fiche[axe]["note"] = min(3, fiche[axe]["note"] + 1)
		fiche[axe]["details"].append(doc.get("nom") or doc.get("label") or i.split(":", 1)[-1])
		fiche[axe].setdefault("ressources", []).append(i)
	# Commerce : cité proche, fleuve, mer.
	villes = cites(relies)
	n, trouves = note_tags("commerce")
	if villes:
		proche = min(villes, key=lambda v: distance(v["pos"], pos))
		d = distance(proche["pos"], pos)
		n += 2 if d <= 10 else 1 if d <= 20 else 0
		trouves.append(f"{proche.get('label') or 'une cité'} à {d} cases")
	fiche["commerce"] = {"note": min(3, n), "details": trouves}
	# Danger : rang de la pire rencontre possible ; aucune rencontre ⇒ 0, sans bonus.
	plafond = danger_max(reg)
	details = []
	n = 0
	rang = (menace or {}).get("rang")
	if rang:
		n = _int((conf.get("danger_par_rang") or {}).get(rang), RANGS.index(rang) + 1 if rang in RANGS else 1)
		details.append(f"{potentiel.RANG_LIBELLES.get(rang, '') or 'menace'} (rang {rang})")
		modif = sum(_num(((zone_defs or {}).get(p["zone"]) or {}).get("modificateurs", {}).get("danger")) for p in actifs)
		rayon_d = _int(conf.get("rayon_donjon"), 6)
		donjons = [l for l in relies or [] if l.get("categorie") in (conf.get("categories_donjon") or [])
				   and distance(l["pos"], pos) <= rayon_d]
		if donjons:
			details.append("un donjon proche")
		if donjons or modif > 0:
			n += 1
	fiche["danger"] = {"note": max(0, min(plafond, n)), "details": details}
	mots_axe = conf.get("mots_axe") or {}
	for axe, bloc in fiche.items():
		bloc["max"] = plafond if axe == "danger" else 3
		libelles = (conf.get("mots_danger") if axe == "danger" else None) or mots_axe.get(axe) or []
		bloc["mots"] = libelles[bloc["note"]] if bloc["note"] < len(libelles) else (libelles[-1] if libelles else "")
	return fiche


def objets_du_metier(metier_id, produit: dict, site: dict, reg: dict, resolve_item, find_docs_fn=None) -> list:
	"""Objets que vend un métier : ceux des ressources du site qui lui reviennent
	(`site.ventes_du_site`, lues sur l'axe de son produit), sinon sa liste habituelle."""
	from utils import bois
	habituels = list((produit or {}).get("items") or [])
	conf = ((reg.get("site") or {}).get("ventes_du_site") or {}).get(metier_id)
	if not conf:
		return habituels
	du_site = []
	for i in ((site or {}).get((produit or {}).get("axe")) or {}).get("ressources") or []:
		doc = resolve_item(i) or {}
		if not _correspond(doc, conf):
			continue
		if conf.get("tier_bois"):
			essence = bois.essence_de(doc)
			piece = bois.item_de_l_essence(find_docs_fn, essence, conf["tier_bois"]) if essence and find_docs_fn else None
			if not piece:
				continue
			i = piece.get("_id")
		if i and i not in du_site:
			du_site.append(i)
	if conf.get("remplace"):
		return du_site or habituels
	return habituels + [i for i in du_site if i not in habituels]


def facteur_axe(site: dict, axe, reg: dict) -> float:
	facteurs = (reg.get("site") or {}).get("facteur_axe") or [1.0]
	note = _int(((site or {}).get(axe) or {}).get("note"))
	return _num(facteurs[min(note, len(facteurs) - 1)], 1.0)


def especes_du_site(pays_doc: dict, position) -> list:
	from utils import zones
	zones_ici = zones.cles_actives(placements_actifs(pays_doc, position))
	return sorted(zones.especes_rencontrables(pays_doc, zones_ici)) if zones_ici else []


# ── Lieux modèles (§ 12.1, § 12.2, § 12.5) ───────────────────────────────────────────

def _tags_milieu(modele: dict, reg: dict) -> set:
	"""Tags d'un modèle qui disent son milieu ou son pays : tout sauf `modele_colonie` et
	les ids de palier. Aucun ⇒ modèle GÉNÉRIQUE."""
	hors = {TAG_MODELE} | {p.get("id") for p in paliers(reg)}
	return {t for t in (modele or {}).get("tags") or [] if t not in hors}


def modele_generique(modele: dict, reg: dict) -> bool:
	return not _tags_milieu(modele, reg)


def modeles_proposes(modeles: list, palier_id, tags_ref: list, pays_id, reg: dict) -> list:
	"""Modèles du palier, dans l'ordre de présentation : meilleur recouvrement de tags en
	tête, générique en dernier. S'il existe des modèles PROPRES au pays (`pays_<slug>`),
	seuls ceux-là sont proposés — le générique toujours en plus. Chaque entrée :
	`{"modele": doc, "partages": [tags], "generique": bool}`."""
	du_palier = [m for m in modeles or []
				 if TAG_MODELE in (m.get("tags") or []) and palier_id in (m.get("tags") or [])]
	tag_pays = PREFIXE_TAG_PAYS + slug_pays(pays_id)
	generiques = [m for m in du_palier if modele_generique(m, reg)]
	autres = [m for m in du_palier if not modele_generique(m, reg)]
	du_pays = [m for m in autres if tag_pays in (m.get("tags") or [])]
	if du_pays:
		autres = du_pays
	else:
		# un modèle réservé à d'AUTRES pays ne se propose pas ici
		autres = [m for m in autres if not any(t.startswith(PREFIXE_TAG_PAYS) for t in m.get("tags") or [])]
	ref = set(tags_ref or [])
	classes = sorted(autres, key=lambda m: (-len(_tags_milieu(m, reg) & ref), str(m.get("_id"))))
	return ([{"modele": m, "partages": sorted(_tags_milieu(m, reg) & ref), "generique": False} for m in classes]
			+ [{"modele": m, "partages": [], "generique": True}
			   for m in sorted(generiques, key=lambda m: str(m.get("_id")))])


def entrees_de(lieu_doc: dict) -> list:
	"""Cases d'entrée `[[x, y], …]` (une à quatre, § 12.6) du lieu — lues sur son modèle."""
	return [[_int(e[0]), _int(e[1])] for e in (lieu_doc or {}).get("entrees") or []
			if isinstance(e, (list, tuple)) and len(e) >= 2][:4]


def modele_valide(modele: dict) -> bool:
	"""Un modèle se joue : une grille, des dimensions, au moins une entrée marchable."""
	e = entrees_de(modele)
	return bool((modele or {}).get("cells") and (modele or {}).get("dimensions") and e
				and all(case_marchable(modele, x, y) for x, y in e))


def normaliser_entrees(lieu_doc: dict, brut) -> tuple[list, str]:
	"""Entrées saisies dans l'éditeur → `(entrees, erreur)`. Refuse ce qui rendrait le modèle
	injouable (`modele_valide`, qui l'écarterait en silence) : plus de 4, doublon, hors grille,
	case ≠ 1. Liste vide permise (l'appelant retire le champ)."""
	if not isinstance(brut, list):
		return [], "Liste d'entrées attendue."
	if len(brut) > 4:
		return [], "Quatre entrées au plus."
	out = []
	for e in brut:
		if not (isinstance(e, (list, tuple)) and len(e) == 2
				and all(isinstance(v, int) and not isinstance(v, bool) for v in e)):
			return [], f"Entrée illisible : {e!r}."
		x, y = e
		if [x, y] in out:
			return [], f"Entrée [{x}, {y}] en double."
		if not case_marchable(lieu_doc, x, y):
			return [], f"La case [{x}, {y}] n'est pas marchable (terrain ≠ 1) ou hors de la grille."
		out.append([x, y])
	return out, ""


# ── Icône sur la carte du pays ───────────────────────────────────────────────────────
# Fichiers de `towns/` nommés `<palier>_icon[_<variante>].<ext>` : sans variante ou `_generique[NN]`
# ⇒ GÉNÉRIQUE ; une variante qui commence par une région (`hameau_icon_europe01`) prend son
# nom, comme les images des logements. Un même nom en plusieurs formats compte une fois
# (webp, puis png, puis jpg). Le choix du fondateur (`imp.icone_carte`) : un fichier, `""` =
# « aucune », absent = jamais choisi ; RELU contre le palier courant à chaque lecture.

EXT_ICONES = (".webp", ".png", ".jpg", ".jpeg")
VARIANTE_GENERIQUE = "generique"


def icones_du_palier(palier_id, fichiers, regions: dict | None = None) -> list[dict]:
	"""`[{fichier, label, generique}]` des icônes offertes à ce palier, générique en tête."""
	if not palier_id:
		return []
	motif = re.compile(r"^" + re.escape(str(palier_id)) + r"_icon(?:_([a-z0-9_]+))?(\.[a-z]+)$")
	regions = regions or {}
	par_nom = {}
	for f in fichiers or []:
		m = motif.match(f)
		if not m or m.group(2) not in EXT_ICONES:
			continue
		variante = m.group(1) or ""
		rang = EXT_ICONES.index(m.group(2))
		if variante not in par_nom or rang < par_nom[variante][0]:
			par_nom[variante] = (rang, f)
	out = []
	for variante, (_r, f) in par_nom.items():
		generique = bool(re.fullmatch(r"(?:" + VARIANTE_GENERIQUE + r"\d*)?", variante))
		num = re.sub(r"\D", "", variante)
		out.append({"fichier": f, "label": (f"Générique {int(num)}" if num else "Générique") if generique
					else _label_variante(variante, regions), "generique": generique})
	# générique en tête (le premier, s'il y en a deux : `hameau_icon` et `hameau_icon_generique`)
	out.sort(key=lambda c: (not c["generique"], c["fichier"]))
	return out


def _label_variante(variante: str, regions: dict) -> str:
	"""`europe01` → « Europe 1 », `europe_rome02` → « Europe · Rome 2 », `feu` → « Feu »."""
	m = re.match(r"^(.*?)(\d*)$", variante)
	corps, num = m.group(1).strip("_"), m.group(2)
	rid = next((r for r in sorted(regions, key=len, reverse=True)
				if corps == r or corps.startswith(r + "_")), None)
	parts = [(regions.get(rid) or {}).get("nom") or rid] if rid else []
	reste = corps[len(rid):].strip("_") if rid else corps
	if reste:
		parts.append(reste.replace("_", " ").title() if rid else reste.replace("_", " ").capitalize())
	return " · ".join(parts) + (f" {int(num)}" if num else "")


def icone_obligatoire(imp: dict, reg: dict) -> bool:
	"""L'icône est imposée à partir du palier `icones.obligatoire_des` (inconnu ⇒ jamais)."""
	seuil = (reg.get("icones") or {}).get("obligatoire_des")
	if not seuil or palier_def(reg, seuil) is None:
		return False
	return rang_palier(reg, (imp or {}).get("palier")) >= rang_palier(reg, seuil)


def icone_affichee(imp: dict, reg: dict, fichiers, regions: dict | None = None) -> str | None:
	"""Fichier d'icône à montrer sur la carte du pays, ou None. Le choix du fondateur s'il vaut
	pour le palier courant ; sinon le générique (à défaut la première icône) dès que l'icône est
	imposée, ou que le fondateur en voulait une (choix d'un palier précédent)."""
	choix = (imp or {}).get("icone_carte")
	offertes = icones_du_palier((imp or {}).get("palier"), fichiers, regions)
	choix = choix and images_relais.nom_present(choix, [c["fichier"] for c in offertes])
	if choix and any(c["fichier"] == choix for c in offertes):
		return choix
	if not offertes or (not choix and not icone_obligatoire(imp, reg)):
		return None
	return offertes[0]["fichier"]


def choisir_icone(imp: dict, reg: dict, fichiers, fichier, regions: dict | None = None) -> tuple[bool, str]:
	"""Le fondateur choisit l'icône (`fichier`) ou n'en veut aucune (`None` / `""`), refusé
	quand elle est imposée. Mute sans sauver."""
	if not fichier:
		if icone_obligatoire(imp, reg):
			return False, "À ce palier, l'implantation doit montrer une icône sur la carte."
		imp["icone_carte"] = ""
		return True, ""
	if not any(c["fichier"] == fichier for c in icones_du_palier(imp.get("palier"), fichiers, regions)):
		return False, "Cette icône ne convient pas à ce palier."
	imp["icone_carte"] = fichier
	return True, ""


def icones_carte(implantations, reg: dict, fichiers, regions: dict | None = None,
				 now: int | None = None) -> list[dict]:
	"""Icônes à poser sur la carte d'un pays : `[{x, y, fichier, label}]`, une par implantation
	qui en montre une, à sa case d'origine. Vues de TOUS (le lien l'est déjà dès le Campement)."""
	out = []
	for imp in implantations or []:
		if en_ruine(imp, reg, now):
			continue
		pos = list(((imp or {}).get("origine") or {}).get("pos") or [])
		fichier = icone_affichee(imp, reg, fichiers, regions)
		if fichier and len(pos) >= 2:
			out.append({"x": _int(pos[0]), "y": _int(pos[1]), "fichier": fichier, "label": imp.get("label", "")})
	return out


def vue_icone(imp: dict, reg: dict, fichiers, regions: dict | None = None) -> dict:
	"""Bloc du sélecteur 🏷️ (fondateur) : `{courante, choix, obligatoire}`."""
	return {"courante": icone_affichee(imp, reg, fichiers, regions),
			"choix": icones_du_palier(imp.get("palier"), fichiers, regions),
			"obligatoire": icone_obligatoire(imp, reg)}


# ── Fonder (§ 2) ─────────────────────────────────────────────────────────────────────

def nettoyer_nom(nom) -> str:
	"""Borne le nom saisi (Convention § 9 : on borne ici, on échappe au rendu)."""
	return " ".join(str(nom or "").split())[:40]


def creer_implantation(character: dict, pays_doc: dict, position, modele: dict, reg: dict,
					   nom=None, espece=None, now: int | None = None) -> dict:
	"""Doc `implantation:*` neuf, au premier palier. Le nom du fondateur est DÉNORMALISÉ (un
	visiteur ne relit pas le `character:*` d'autrui)."""
	now = now_epoch() if now is None else now
	premier = (paliers(reg) or [{}])[0]
	qui = proprietes.nom_personnage(character)
	ident = uuid.uuid4().hex[:12]
	imp = {
		"_id": f"{TYPE_DOC}:{ident}",
		"type": TYPE_DOC,
		"categorie": CATEGORIE,
		"label": nettoyer_nom(nom) or f"{premier.get('label', 'Campement')} de {qui}",
		"lieu_parent": (pays_doc or {}).get("_id"),
		"origine": {"lieu": (pays_doc or {}).get("_id"), "pos": _xy(position)},
		"lien": f"link:{TYPE_DOC}_{ident}",
		"fondateur": character.get("_id"),
		"fondateur_nom": qui,
		"fondee_at": now,
		"palier": premier.get("id"),
		"modele": (modele or {}).get("_id"),
		"stocks": {s: _num((reg.get("stocks_depart") or {}).get(s)) for s in reg.get("stocks") or []},
		"population": 0,
		"feu": "grand",
		"batiments": [],
		"fortifications": [],
		"employes": [],
		"souffrants": 0,
		"menace": {"espece": espece, "etape": 1 if espece else 0},
		"attaques": [],
		"morts": [],
		"rattrape_at": now,
		"vu_at": now,
		"journal": [],
		"soutiens": {},
		"associes": [],
		"demandes": [],
	}
	noter_rang(imp, character)
	return imp


def creer_lien(imp: dict, entree) -> dict:
	"""Connexion case du pays ↔ implantation ; on y arrive par la PREMIÈRE entrée (§ 12.6)."""
	origine = imp.get("origine") or {}
	return {
		"_id": imp["lien"],
		"type": "connection",
		"nodes": [
			{"lieu": origine.get("lieu"), "pos": list(origine.get("pos") or [0, 0])},
			{"lieu": imp["_id"], "pos": _xy(entree)},
		],
		"metadata": {"type": CATEGORIE, "status": "ouvert"},
	}


def inscrire(character: dict, imp: dict) -> None:
	liste = character.setdefault("implantations", [])
	if imp["_id"] not in liste:
		liste.append(imp["_id"])


def noter_rang(imp: dict, fondateur: dict) -> None:
	"""Réputation du fondateur (§ 5, moral) : son meilleur rang, relevé à SON passage."""
	rangs = [RANGS.index(r) for r in ((fondateur or {}).get("rangs_guilde") or {}).values() if r in RANGS]
	imp["fondateur_rang"] = RANGS[max(rangs)] if rangs else None


# ── Rôles (§ 10) ─────────────────────────────────────────────────────────────────────

def role_de(character: dict, imp: dict) -> str:
	cid = (character or {}).get("_id")
	if cid and imp.get("fondateur") == cid:
		return FONDATEUR
	if any(a.get("id") == cid for a in imp.get("associes") or []):
		return ASSOCIE
	if cid in (imp.get("soutiens") or {}):
		return SOUTIEN
	return VISITEUR


# ── Abandon et ruine (cahier des règles du monde) ─────────────────────────────────────
# Rien n'est écrit : la ruine se DÉDUIT de la dernière présence, à chaque lecture.
ABANDON_DELAISSEE = "delaissee"
ABANDON_RUINE = "ruine"


def derniere_presence(imp: dict) -> int:
	"""Dernière visite du fondateur, d'un associé ou d'un soutien (`vu_at`). Absent ⇒ repli
	sur `rattrape_at` (posé à la fondation, avancé par la présence du fondateur ou d'un associé)."""
	return max(_int((imp or {}).get("vu_at")), _int((imp or {}).get("rattrape_at")))


def etat_abandon(imp: dict, reg: dict, now: int | None = None) -> str:
	"""`""` (habitée), `ABANDON_DELAISSEE` ou `ABANDON_RUINE`. Sans dernière présence connue :
	habitée (aucun doc ne tombe en ruine faute de date)."""
	conf = (reg or {}).get("ruine") or {}
	apres = _int(conf.get("apres_s"))
	vu = derniere_presence(imp)
	if apres <= 0 or not vu:
		return ""
	absence = (now_epoch() if now is None else now) - vu
	if absence >= apres:
		return ABANDON_RUINE
	if absence >= apres * _num(conf.get("delaissee_part"), 1):
		return ABANDON_DELAISSEE
	return ""


def en_ruine(imp: dict, reg: dict, now: int | None = None) -> bool:
	return est_implantation(imp) and etat_abandon(imp, reg, now) == ABANDON_RUINE


def marquer_presence(imp: dict, role: str, reg: dict, now: int | None = None) -> bool:
	"""Fondateur, associé ou soutien sur place : `vu_at` avance (au plus une écriture par
	passe, pour ne pas sauver le lieu à chaque `/play`). Une ruine ne se relève pas. True si
	le doc a changé (l'appelant le sauve)."""
	if role not in (FONDATEUR, ASSOCIE, SOUTIEN) or en_ruine(imp, reg, now):
		return False
	now = now_epoch() if now is None else now
	pas = max(60, _int((reg.get("temps") or {}).get("passe_s"), 3600))
	if now - _int(imp.get("vu_at")) < pas:
		return False
	imp["vu_at"] = now
	return True


def implantation_ouverte(imp: dict, reg: dict, now: int | None = None) -> tuple[bool, str]:
	"""Garde d'ENTRÉE (`move_character`) : on n'entre pas dans une ruine."""
	if en_ruine(imp, reg, now):
		return False, "Il ne reste qu'une ruine : le lieu a été abandonné."
	return True, ""


def vaut_presence(role: str) -> bool:
	"""Le fondateur et l'associé déclenchent le rattrapage du temps écoulé (§ 10)."""
	return role in (FONDATEUR, ASSOCIE)


def places_associes(imp: dict, reg: dict) -> int:
	return _int(((reg.get("autres_joueurs") or {}).get("associes_max") or {}).get(imp.get("palier")))


def peut_demander(character: dict, imp: dict, reg: dict) -> tuple[bool, str]:
	role = role_de(character, imp)
	if role == FONDATEUR:
		return False, "C'est votre implantation."
	if role == ASSOCIE:
		return False, "Vous êtes déjà associé à ce lieu."
	if character.get("association"):
		return False, "Vous êtes déjà associé à une autre implantation."
	if any(d.get("id") == character.get("_id") for d in imp.get("demandes") or []):
		return False, "Votre demande attend déjà la réponse du fondateur."
	if character.get("demande_association"):
		return False, "Vous avez déjà une demande en attente ailleurs."
	if len(imp.get("associes") or []) >= places_associes(imp, reg):
		return False, "Ce lieu n'a plus de place d'associé à ce palier."
	return True, ""


def demander(character: dict, imp: dict, texte, now: int | None = None) -> None:
	"""Demande ÉCRITE d'association : elle attend le fondateur (tout est asynchrone, § 10)."""
	now = now_epoch() if now is None else now
	qui = proprietes.nom_personnage(character)
	imp.setdefault("demandes", []).append(
		{"id": character.get("_id"), "nom": qui, "texte": " ".join(str(texte or "").split())[:300], "at": now})
	character["demande_association"] = imp.get("_id")
	noter(imp, f"{qui} demande à s'associer.", now, genre="association")


def repondre(imp: dict, reg: dict, demandeur_id, accepter: bool, now: int | None = None) -> tuple[bool, str, dict | None]:
	"""Le fondateur tranche une demande. (ok, raison, demande). L'acceptation n'écrit QUE le
	doc du lieu : le personnage de l'associé pose son `association` à son prochain passage
	(`synchroniser_association`) — on ne mute jamais le `character:*` d'autrui."""
	now = now_epoch() if now is None else now
	demande = next((d for d in imp.get("demandes") or [] if d.get("id") == demandeur_id), None)
	if demande is None:
		return False, "Cette demande n'existe plus.", None
	if accepter and len(imp.get("associes") or []) >= places_associes(imp, reg):
		return False, "Toutes les places d'associés de ce palier sont prises.", demande
	imp["demandes"] = [d for d in imp["demandes"] if d.get("id") != demandeur_id]
	if accepter:
		imp.setdefault("associes", []).append(
			{"id": demandeur_id, "nom": demande.get("nom", ""), "depuis": now, "apports": {}})
		noter(imp, f"{demande.get('nom', '')} devient associé.", now, genre="association")
	else:
		noter(imp, f"La demande de {demande.get('nom', '')} est refusée.", now, genre="association")
	return True, "", demande


def retirer_associe(imp: dict, associe_id, exclu: bool, now: int | None = None) -> bool:
	"""Départ volontaire ou exclusion : les apports restent au lieu (§ 10)."""
	associe = next((a for a in imp.get("associes") or [] if a.get("id") == associe_id), None)
	if associe is None:
		return False
	imp["associes"] = [a for a in imp["associes"] if a.get("id") != associe_id]
	noter(imp, f"{associe.get('nom', '')} {'est exclu' if exclu else 'quitte'} l'association.", now, genre="association")
	return True


def synchroniser_association(character: dict, get_doc_fn) -> bool:
	"""Les champs `association` / `demande_association` du personnage suivent le doc du LIEU,
	qui fait foi : demande acceptée ⇒ association posée ; refusée ⇒ demande effacée ; exclu
	⇒ association retirée. Paresseux (passage par `/play` ou le panneau). True si le
	personnage a changé."""
	change = False
	demande = character.get("demande_association")
	if demande:
		imp = get_doc_fn(demande) or {}
		if role_de(character, imp) == ASSOCIE:
			character["association"] = demande
		if role_de(character, imp) == ASSOCIE \
				or not any(d.get("id") == character.get("_id") for d in imp.get("demandes") or []):
			character.pop("demande_association", None)
			change = True
	actuelle = character.get("association")
	if actuelle and role_de(character, get_doc_fn(actuelle) or {}) != ASSOCIE:
		character.pop("association", None)
		change = True
	return change


# ── Ce que l'associé y gagne (§ 10) ─────────────────────────────────────────────────

def _conf_associes(reg: dict) -> dict:
	return reg.get("associes_reglages") or {}


def faveur(character: dict, lieu_doc: dict, get_doc_fn) -> int:
	"""Relation minimale du fondateur et des associés dans un sous-lieu de LEUR implantation."""
	imp = get_doc_fn((lieu_doc or {}).get("colonie") or "") or {}
	if role_de(character, imp) not in (FONDATEUR, ASSOCIE):
		return 0
	return _int(_conf_associes(regles(get_doc_fn)).get("faveur_relation"))


def remise_auberge(character: dict, lieu_doc: dict, get_doc_fn) -> float:
	imp = get_doc_fn((lieu_doc or {}).get("colonie") or "") or {}
	if role_de(character, imp) not in (FONDATEUR, ASSOCIE):
		return 0.0
	return _num(_conf_associes(regles(get_doc_fn)).get("remise_auberge"))


def entrepot_kg(imp: dict, reg: dict) -> float:
	"""L'entrepôt commun : sa capacité vient des entrepôts debout."""
	n = sum(1 for b in imp.get("batiments") or [] if b.get("type") == "entrepot" and not b.get("endommage"))
	return n * _num(_conf_associes(reg).get("entrepot_kg_par_entrepot"))


def peut_retirer_entrepot(character: dict, imp: dict) -> bool:
	"""Dépôt seulement pour l'associé ; le retrait, si le fondateur l'autorise, associé par associé."""
	role = role_de(character, imp)
	if role == FONDATEUR:
		return True
	a = next((x for x in imp.get("associes") or [] if x.get("id") == character.get("_id")), None)
	return bool(a and a.get("retrait"))


def autoriser_retrait(imp: dict, associe_id, autorise: bool) -> bool:
	a = next((x for x in imp.get("associes") or [] if x.get("id") == associe_id), None)
	if a is None:
		return False
	a["retrait"] = bool(autorise)
	return True


def coffre_associe_kg(imp: dict, reg: dict) -> float:
	"""Le petit coffre personnel d'un associé : il lui faut une habitation debout."""
	if not any(b.get("type") == "habitation" and not b.get("endommage") for b in imp.get("batiments") or []):
		return 0.0
	return _num(_conf_associes(reg).get("coffre_associe_kg"))


def cites_proches(imp: dict, relies: list, reg: dict) -> list:
	"""Les cités d'où l'on escorte des colons : à `colons_distance_max` cases au plus."""
	pos = (imp.get("origine") or {}).get("pos") or [0, 0]
	dmax = _int(_conf_associes(reg).get("colons_distance_max"), 25)
	return [c for c in cites(relies) if distance(c["pos"], pos) <= dmax]


def peut_recruter_colons(character: dict, imp: dict, cite_id, relies: list, reg: dict,
						 employes: list, now: int | None = None) -> tuple[bool, str, int]:
	"""« Amener des colons » : depuis une auberge d'une cité proche, autant que le lieu a de
	logements libres (au plus `colons_max`). Un convoi à la fois."""
	if role_de(character, imp) not in (FONDATEUR, ASSOCIE):
		return False, "Il faut être fondateur ou associé du lieu.", 0
	now = now_epoch() if now is None else now
	if character.get("colons") and now < _int(character["colons"].get("expire_at")):
		return False, "Vous escortez déjà des colons.", 0
	if cite_id not in {c["id"] for c in cites_proches(imp, relies, reg)}:
		return False, "Cette cité est trop loin du lieu.", 0
	n = min(_int(_conf_associes(reg).get("colons_max"), 5), logements(imp, reg) - habitants(imp, employes))
	if n <= 0:
		return False, "Le lieu n'a plus de logement libre.", 0
	return True, "", n


def recruter_colons(character: dict, imp: dict, cite_doc: dict, n: int, reg: dict, now: int | None = None) -> dict:
	now = now_epoch() if now is None else now
	convoi = {"implantation": imp["_id"], "label": imp.get("label", ""), "nombre": int(n),
			  "cite": cite_doc.get("_id"), "depuis": now,
			  "expire_at": now + _int(_conf_associes(reg).get("colons_duree_s"), 2 * JOUR_S)}
	character["colons"] = convoi
	return convoi


def deposer_colons(character: dict, imp: dict, reg: dict, employes: list, now: int | None = None) -> int:
	"""À l'arrivée dans le lieu : les colons s'y installent (dans la limite des logements) et
	comptent comme un apport de l'associé. Un convoi périmé s'est dispersé. Rend le nombre
	installé (0 si rien)."""
	now = now_epoch() if now is None else now
	convoi = character.get("colons")
	if not convoi:
		return 0
	if now >= _int(convoi.get("expire_at")):
		character.pop("colons", None)
		return 0
	if convoi.get("implantation") != imp.get("_id"):
		return 0
	n = max(0, min(_int(convoi.get("nombre")), logements(imp, reg) - habitants(imp, employes)))
	character.pop("colons", None)
	if n:
		imp["population"] = _int(imp.get("population")) + n
		_compter_apport(imp, character, "colons", n)
		noter(imp, f"{proprietes.nom_personnage(character)} amène {n} colon(s).", now, genre="population")
	return n


# ── Journal (le carnet du fondateur) ─────────────────────────────────────────────────

def noter(imp: dict, texte: str, now: int | None = None, genre: str | None = None) -> None:
	"""Une ligne au carnet. `genre` (clé de `GENRES_JOURNAL`) sert au filtre du carnet ; une
	ligne ancienne sans genre se lit « divers »."""
	now = now_epoch() if now is None else now
	journal = imp.setdefault("journal", [])
	journal.append({"at": now, "texte": texte, **({"genre": genre} if genre else {})})
	del journal[:-JOURNAL_MAX]


# ── Bâtiments (§ 8, § 12.4) ──────────────────────────────────────────────────────────

def batiment_def(reg: dict, type_id) -> dict | None:
	return _par_id(reg.get("batiments_def"), type_id)


def batiment(imp: dict, bid) -> dict | None:
	return _par_id(imp.get("batiments"), bid)


def logements(imp: dict, reg: dict) -> int:
	return _int(reg.get("logements_base")) + sum(
		_int((batiment_def(reg, b.get("type")) or {}).get("logements"))
		for b in imp.get("batiments") or [] if not b.get("endommage"))


def stockage(imp: dict, reg: dict) -> int:
	"""Capacité de CHAQUE stock : la base, plus les entrepôts — qui grandissent avec le palier."""
	rang = rang_palier(reg, imp.get("palier")) + 1
	return _int(reg.get("stockage_base")) + rang * sum(
		_int((batiment_def(reg, b.get("type")) or {}).get("stockage"))
		for b in imp.get("batiments") or [] if not b.get("endommage"))


def _payer_stocks(imp: dict, definition: dict) -> None:
	for s in ("bois", "materiaux"):
		imp["stocks"][s] = _num(imp["stocks"].get(s)) - _int(definition.get(s))


def _stocks_suffisants(imp: dict, definition: dict) -> str:
	for s in ("bois", "materiaux"):
		if _num((imp.get("stocks") or {}).get(s)) < _int(definition.get(s)):
			return f"Il manque du stock : {_int(definition.get(s))} de {s} requis."
	return ""


def categories_possibles(reg: dict, type_id, disponibles) -> list:
	"""Métiers qu'un sous-lieu peut tenir : sa `categorie` fixe, ou ceux de ses `familles`
	d'enseigne (`enseignes_icones.METIERS`, relu) parmi `disponibles` (catégories dont le
	marchand générique `pnj:marchand_<cat>` existe). Ni grande maison ni négociant."""
	from models import character_stats
	from utils import enseignes_icones
	bdef = batiment_def(reg, type_id) or {}
	if bdef.get("categorie"):
		return [bdef["categorie"]]
	if bdef.get("toutes_categories"):
		return sorted(c for c in set(disponibles or ()) if c not in ("auberge", "etable"))
	familles = set(bdef.get("familles") or [])
	grandes = set(character_stats.LIEU_CATEGORIES_FUSION or {})
	return sorted(c for c, (famille, _i, _l) in enseignes_icones.METIERS.items()
				  if famille in familles and c in set(disponibles or ()) and c not in grandes
				  and c not in ("auberge", "etable") and c not in character_stats.CATEGORIES_NEGOCE)


def _choisit_metier(bdef: dict) -> bool:
	return bool(bdef.get("familles") or bdef.get("toutes_categories"))


def est_grande_maison(categorie) -> bool:
	from models import character_stats
	return categorie in (character_stats.LIEU_CATEGORIES_FUSION or {})


def prix_batiment(bdef: dict, categorie=None) -> int:
	"""Prix d'achat : celui du bâtiment, ou de la grande maison pour une boutique qui en est une."""
	if categorie and bdef.get("toutes_categories") and est_grande_maison(categorie):
		return _int(bdef.get("prix_grande_maison"), _int(bdef.get("prix_cuivre")))
	return _int(bdef.get("prix_cuivre"))


def libelle_metier(categorie) -> str:
	"""« Boulangerie » pour `boulangerie` (libellé d'enseigne relu, article retiré)."""
	from utils import enseignes_icones
	brut = (enseignes_icones.METIERS.get(categorie) or (None, None, str(categorie or "").replace("_", " ")))[2]
	for article in ("une ", "un ", "des ", "l'"):
		if brut.startswith(article):
			brut = brut[len(article):]
	return brut[:1].upper() + brut[1:]


def peut_construire(imp: dict, reg: dict, type_id, categorie=None, disponibles=()) -> tuple[bool, str]:
	bdef = batiment_def(reg, type_id)
	if not bdef or bdef.get("catalogue") is False:
		return False, "Bâtiment inconnu."
	if bdef.get("nature") not in NATURES_OUVERTES:
		return False, "Ce bâtiment ne se construit pas encore."
	if not palier_atteint(reg, imp.get("palier"), bdef.get("palier_min")):
		p = palier_def(reg, bdef.get("palier_min")) or {}
		return False, f"Ce bâtiment s'ouvre au palier {p.get('label', bdef.get('palier_min'))}."
	if (bdef.get("familles") or bdef.get("toutes_categories")) and categorie is not None \
			and categorie not in categories_possibles(reg, type_id, disponibles):
		return False, "Ce métier ne peut pas s'y tenir."
	if categorie and bdef.get("toutes_categories") and est_grande_maison(categorie) \
			and not palier_atteint(reg, imp.get("palier"), bdef.get("palier_grande_maison")):
		p = palier_def(reg, bdef.get("palier_grande_maison")) or {}
		return False, f"Une grande maison s'ouvre au palier {p.get('label', bdef.get('palier_grande_maison'))}."
	manque = _stocks_suffisants(imp, bdef)
	return (False, manque) if manque else (True, "")


def construire(imp: dict, reg: dict, type_id, now: int | None = None, categorie=None) -> dict:
	"""Déclenche l'aménagement (réservé au fondateur, § 12.8) : le bâtiment naît SANS case,
	à poser ensuite par le geste « Poser ici » — du fondateur ou d'un associé. Un sous-lieu
	garde le métier choisi (`categorie`)."""
	bdef = batiment_def(reg, type_id) or {}
	_payer_stocks(imp, bdef)
	b = {"id": f"b_{uuid.uuid4().hex[:8]}", "type": type_id, "pos": None}
	if bdef.get("nature") == SOUS_LIEU:
		b["categorie"] = bdef.get("categorie") or categorie
	imp.setdefault("batiments", []).append(b)
	noter(imp, f"Construction : {bdef.get('label', type_id)}"
			   + (f" ({libelle_metier(b['categorie'])})" if b.get("categorie") and _choisit_metier(bdef) else "") + ".", now, genre="batiment")
	return b


def famille_metier(categorie) -> str | None:
	"""Famille d'enseigne d'un métier (`enseignes_icones.METIERS`, relue) : regroupe les boutiques
	dans l'accordéon de l'onglet Bâtiments ; inconnue ⇒ None."""
	from utils import enseignes_icones
	return (enseignes_icones.METIERS.get(categorie) or (None,))[0]


def catalogue_achats(imp: dict, reg: dict, disponibles=()) -> list:
	"""Ce qui s'achète, une ligne par achat : chaque bâtiment, et — pour la boutique — chaque
	métier de cité (Auteur, 13/11 : « on les achète un par un »), avec le pictogramme de son
	enseigne. `categorie` part dans le corps de `construire`. Ce que le palier COURANT
	n'ouvre pas encore n'est pas présenté (bâtiment sous son `palier_min`, grande maison
	sous `palier_grande_maison`)."""
	from utils import enseignes_icones
	out = []
	palier = imp.get("palier")
	for d in reg.get("batiments_def") or []:
		if d.get("nature") not in NATURES_OUVERTES or not d.get("catalogue", True):
			continue
		if not palier_atteint(reg, palier, d.get("palier_min")):
			continue
		base = {"id": d.get("id"), "nature": d.get("nature"), "description": d.get("description", ""),
				"bois": _int(d.get("bois")), "materiaux": _int(d.get("materiaux"))}
		if _choisit_metier(d):
			for c in categories_possibles(reg, d.get("id"), disponibles):
				if est_grande_maison(c) and not palier_atteint(reg, palier, d.get("palier_grande_maison")):
					continue
				out.append({**base, "categorie": c, "label": libelle_metier(c),
							"icone": (enseignes_icones.METIERS.get(c) or (None, d.get("icone")))[1] or d.get("icone"),
							"famille": famille_metier(c),
							"grande": est_grande_maison(c), "prix": prix_batiment(d, c),
							"refus": peut_construire(imp, reg, d.get("id"), c, disponibles)[1]})
		else:
			# Auberge, étable : le métier est celui du TYPE (`categorie` du bâtiment).
			out.append({**base, "categorie": None, "label": d.get("label"), "icone": d.get("icone"),
						"famille": famille_metier(d.get("categorie")) if d.get("nature") == SOUS_LIEU else None,
						"grande": False, "prix": prix_batiment(d), "refus": peut_construire(imp, reg, d.get("id"))[1]})
	return out


# ── Sous-lieux : où l'on entre (§ 12.4) ──────────────────────────────────────────────

def est_sous_lieu(lieu_doc: dict | None) -> bool:
	return bool((lieu_doc or {}).get("colonie")) and str((lieu_doc or {}).get("_id", "")).startswith(PREFIXE_SOUS_LIEU)


def creer_sous_lieu(imp: dict, b: dict, reg: dict, image: str) -> tuple[dict, dict]:
	"""À la PREMIÈRE pose d'un sous-lieu : son `lieu:colonie_*` (forme d'une boutique de cité :
	`categorie`, stocks, `lieu_parent` = l'implantation, qui EST sa cité) et la connexion qui
	part de sa case. Les poses suivantes ne déplacent que le nœud (`deplacer_sous_lieu`)."""
	bdef = batiment_def(reg, b.get("type")) or {}
	ident = uuid.uuid4().hex[:12]
	cat = b.get("categorie") or bdef.get("categorie")
	lieu = {"_id": f"{PREFIXE_SOUS_LIEU}{ident}", "type": "lieu",
			"label": f"{libelle_metier(cat) if _choisit_metier(bdef) else bdef.get('label', '')} de {imp.get('label', '')}",
			"image": image, "categorie": cat, "lieu_parent": imp["_id"], "colonie": imp["_id"],
			"batiment": b["id"], "pnj": [], "stock_matieres": {}, "stock_vente": []}
	if bdef.get("sans_tenancier"):
		# Maison de guilde : ni étal ni stock ; son tableau de recrues passe par le tag.
		lieu.pop("stock_matieres"), lieu.pop("stock_vente")
		lieu["tags"] = ["recrutement"]
	lien = {"_id": f"link:colonie_{ident}", "type": "connection",
			"nodes": [{"lieu": imp["_id"], "pos": list(b["pos"])}, {"lieu": lieu["_id"], "pos": [0, 0]}],
			"metadata": {"type": cat, "status": "ouvert"}}
	b["lieu"], b["lien"] = lieu["_id"], lien["_id"]
	return lieu, lien


def deplacer_sous_lieu(lien: dict, imp_id, pos) -> bool:
	"""Le nœud de la connexion suit le bâtiment (déplacement, changement de palier)."""
	for n in (lien or {}).get("nodes") or []:
		if n.get("lieu") == imp_id:
			if pos is None:
				return False
			n["pos"] = list(pos)
			return True
	return False


def tenancier(imp: dict, reg: dict, employes: list, bid) -> dict | None:
	"""Le PNJ nommé au poste du sous-lieu : sans lui, il est fermé (§ 8 : la fonction s'arrête)."""
	return next((e for e in au_poste(imp, reg, employes) if e.get("poste") == bid), None)


def pnj_comme_en_ville(lieu: dict, modele: dict | None, reg: dict) -> list:
	"""Le tenancier d'une boutique COMME EN VILLE : le marchand générique du métier
	(`pnj:marchand_<cat>`), sous son propre nom et son visage. L'auberge n'en porte pas (aucun
	aubergiste générique) ; l'étable vend ses montures."""
	cat = lieu.get("categorie")
	if cat == "auberge" or not modele:
		return []
	entree = {"character": modele.get("_id") or f"pnj:marchand_{cat}", "nom": modele.get("nom", ""),
			  "portrait": modele.get("portrait", "")}
	if cat == "etable":
		entree["montures"] = list(reg.get("montures_etable") or [])
	return [entree]


def pnj_du_sous_lieu(lieu: dict, e: dict | None, reg: dict) -> list:
	"""L'entrée `pnj` d'un sous-lieu tenu par un PNJ NOMMÉ : le marchand générique du métier, sous
	le nom et le visage de ce PNJ. L'auberge n'en porte pas ; l'étable vend ses montures."""
	cat = lieu.get("categorie")
	if not e or cat == "auberge":
		return []
	entree = {"character": f"pnj:marchand_{cat}", "nom": proprietes.nom_personnage(e), "portrait": e.get("portrait", "")}
	if cat == "etable":
		entree["montures"] = list(reg.get("montures_etable") or [])
	return [entree]


def synchroniser_tenanciers(imp: dict, reg: dict, employes: list, get_doc_fn) -> list:
	"""Remet l'entrée `pnj` de chaque sous-lieu d'accord avec son poste ; rend les docs changés
	(l'appelant sauve). Appelé après embauche, renvoi et rattrapage (morts, départs)."""
	out = []
	for b in imp.get("batiments") or []:
		if not b.get("lieu"):
			continue
		lieu = get_doc_fn(b["lieu"])
		if not lieu:
			continue
		bdef_b = batiment_def(reg, b.get("type")) or {}
		if bdef_b.get("sans_tenancier") or bdef_b.get("comme_en_ville"):
			continue
		voulu = pnj_du_sous_lieu(lieu, tenancier(imp, reg, employes, b["id"]), reg)
		if lieu.get("pnj") != voulu:
			lieu["pnj"] = voulu
			out.append(lieu)
	return out


def sous_lieu_ouvert(lieu_doc: dict, get_doc_fn) -> tuple[bool, str]:
	"""Garde d'ENTRÉE (`move_character`) : un sous-lieu sans PNJ au poste est fermé, comme un
	bâtiment endommagé."""
	if not est_sous_lieu(lieu_doc):
		return True, ""
	imp = get_doc_fn(lieu_doc["colonie"]) or {}
	reg = regles(get_doc_fn)
	b = batiment(imp, lieu_doc.get("batiment"))
	if not b:
		return False, "Ce bâtiment n'existe plus."
	if b.get("endommage"):
		return False, "Ce bâtiment est endommagé : il attend sa réparation."
	bdef_b = batiment_def(reg, b.get("type")) or {}
	if bdef_b.get("sans_tenancier") or bdef_b.get("comme_en_ville"):
		return True, ""
	if not tenancier(imp, reg, employes_effectifs(imp, get_doc_fn), b["id"]):
		return False, "Personne n'y tient le comptoir : c'est fermé."
	return True, ""


def peut_poser(imp: dict, bid, position) -> tuple[bool, str]:
	"""Pose libre (§ 12.4) : toute case marchable et libre, hors entrées ; un bâtiment par case."""
	b = batiment(imp, bid)
	if not b:
		return False, "Ce bâtiment n'existe pas."
	pos = _xy(position)
	if not case_marchable(imp, pos[0], pos[1]):
		return False, "On ne bâtit pas sur cette case."
	if pos in entrees_de(imp):
		return False, "Rien ne se pose sur une entrée."
	if any(o.get("pos") == pos and o.get("id") != bid for o in imp.get("batiments") or []):
		return False, "Cette case est déjà prise."
	return True, ""


def poser(imp: dict, bid, position) -> None:
	batiment(imp, bid)["pos"] = _xy(position)


def peut_agir_sur_carte(role: str) -> bool:
	"""Poser, déplacer : le fondateur, et l'associé une fois l'aménagement déclenché (§ 12.8)."""
	return role in (FONDATEUR, ASSOCIE)


def reparer(imp: dict, reg: dict, bid, now: int | None = None) -> tuple[bool, str]:
	b = batiment(imp, bid)
	if not b or not b.get("endommage"):
		return False, "Ce bâtiment n'a pas besoin de réparation."
	cout = _int(reg.get("reparation_materiaux"))
	if _num(imp["stocks"].get("materiaux")) < cout:
		return False, f"Il faut {cout} de matériaux pour réparer."
	imp["stocks"]["materiaux"] = _num(imp["stocks"].get("materiaux")) - cout
	b.pop("endommage", None)
	noter(imp, f"Réparation : {(batiment_def(reg, b.get('type')) or {}).get('label', '')}.", now, genre="batiment")
	return True, ""


def case_libre_proche(lieu_doc: dict, cible, prises: set) -> list | None:
	"""La case marchable, hors entrées et hors `prises`, la plus proche de `cible` (anneaux
	de Chebyshev, ordre de lecture dans l'anneau : déterministe)."""
	cells = (lieu_doc or {}).get("cells") or []
	if not cells:
		return None
	interdites = {tuple(e) for e in entrees_de(lieu_doc)} | set(prises)
	cx, cy = _xy(cible)
	for r in range(0, max(len(cells), len(cells[0]))):
		for y in range(cy - r, cy + r + 1):
			for x in range(cx - r, cx + r + 1):
				if max(abs(x - cx), abs(y - cy)) == r and (x, y) not in interdites \
						and case_marchable(lieu_doc, x, y):
					return [x, y]
	return None


def replacer_batiments(imp: dict, anciennes_dims: dict, nouveau_lieu: dict) -> None:
	"""Changement de palier (§ 12.5) : chaque bâtiment est replacé SEUL — même position
	relative sur la nouvelle grille, case libre la plus proche. Sans place, il redevient « à
	poser »."""
	cells = (nouveau_lieu or {}).get("cells") or [[]]
	aw, ah = max(1, _int((anciennes_dims or {}).get("x"), 1)), max(1, _int((anciennes_dims or {}).get("y"), 1))
	nw, nh = len(cells[0]), len(cells)
	prises = set()
	for b in imp.get("batiments") or []:
		if not b.get("pos"):
			continue
		cible = [round(b["pos"][0] * (nw - 1) / max(1, aw - 1)), round(b["pos"][1] * (nh - 1) / max(1, ah - 1))]
		pos = case_libre_proche(nouveau_lieu, cible, prises)
		b["pos"] = pos
		if pos:
			prises.add(tuple(pos))


def suivre_entrees(imp: dict, reg: dict, lien: dict | None, portes: dict, now: int | None = None) -> tuple[bool, bool, list]:
	"""Tout ce qui garde une POSITION tirée du lieu modèle suit sa grille ACTUELLE (le modèle se
	retouche dans l'éditeur après la fondation : entrées 🚪, grille) — lu à chaque passage :
	1. la sortie vers le pays (nœud de `lien` côté implantation) = la PREMIÈRE entrée ;
	2. un bâtiment dont la case n'est plus marchable, tombe sur une entrée ou est déjà prise va
	   à la case libre la plus proche (`case_libre_proche`) — sans place, il redevient « à poser » ;
	3. la porte de chaque sous-lieu (`portes` : {id du bâtiment: doc du lien}) = la case de son
	   bâtiment.
	Mute sans sauver. → (implantation changée, lien changé, portes changées)."""
	entrees = entrees_de(imp)
	lien_change = False
	if entrees and lien:
		for n in lien.get("nodes") or []:
			if n.get("lieu") == imp.get("_id") and _xy(n.get("pos") or [-1, -1]) != entrees[0]:
				n["pos"] = list(entrees[0])
				lien_change = True
	imp_change = False
	if (imp.get("cells") or []):
		prises = set()
		hors = {tuple(e) for e in entrees}
		for b in imp.get("batiments") or []:
			if not b.get("pos"):
				continue
			pos = _xy(b["pos"])
			if case_marchable(imp, pos[0], pos[1]) and tuple(pos) not in hors and tuple(pos) not in prises:
				prises.add(tuple(pos))
				continue
			nouvelle = case_libre_proche(imp, pos, prises)
			b["pos"] = nouvelle
			imp_change = True
			label = (batiment_def(reg, b.get("type")) or {}).get("label") or b.get("type") or ""
			if nouvelle:
				prises.add(tuple(nouvelle))
			else:
				noter(imp, f"Plus de place pour {label} sur la carte : il est à reposer.", now, genre="batiment")
	portes_changees = []
	for b in imp.get("batiments") or []:
		porte = (portes or {}).get(b.get("id"))
		if porte and b.get("pos"):
			for n in porte.get("nodes") or []:
				if n.get("lieu") == imp.get("_id") and _xy(n.get("pos") or [-1, -1]) != _xy(b["pos"]):
					n["pos"] = list(b["pos"])
					portes_changees.append(porte)
					break
	return imp_change, lien_change, portes_changees


def arrivee_implantation(imp: dict, link_id, pos):
	"""Case d'arrivée par une connexion : par la sortie vers le pays (`imp.lien`), la PREMIÈRE
	entrée ACTUELLE du modèle, même si le nœud enregistré n'a pas encore suivi ; autrement
	(porte d'un sous-lieu), `pos` inchangée."""
	entrees = entrees_de(imp)
	if entrees and link_id and link_id == (imp or {}).get("lien"):
		return {"x": entrees[0][0], "y": entrees[0][1]}
	return pos


def reperes_carte(imp: dict, reg: dict) -> list:
	"""Marqueurs des bâtiments POSÉS, au format des passages de `/play` (`lieux.passages_carte`) :
	pictogramme et halo des repères (§ 12.4). `link_id` absent : on n'y entre pas."""
	out = []
	for b in imp.get("batiments") or []:
		bdef = batiment_def(reg, b.get("type")) or {}
		if not b.get("pos") or bdef.get("nature") != REPERE:
			continue
		out.append({"x": b["pos"][0], "y": b["pos"][1], "link_id": None, "type": REPERE,
					"label": bdef.get("label", "") + (" (endommagé)" if b.get("endommage") else ""),
					"categorie": None, "famille": REPERE, "rgb": RGB_REPERE,
					"icone": bdef.get("icone"), "metier": None, "batiment": b["id"]})
	return out


# ── Fortifications et chantiers (§ 4, § 10 « Financer ») ─────────────────────────────

def fortification_def(reg: dict, fid) -> dict | None:
	return _par_id(reg.get("fortifications"), fid)


def fortification_requise(reg: dict, palier_id) -> dict | None:
	"""La fortification minimale qu'exige le palier À ATTEINDRE."""
	return next((f for f in reg.get("fortifications") or [] if f.get("requis_pour") == palier_id), None)


def conditions_palier(imp: dict, reg: dict, employes: list) -> dict | None:
	"""Seuils du palier suivant (§ 4) : `{palier, conditions: [{label, valeur, cible, ok}],
	pret, prix}` ; None au dernier palier."""
	suivant = palier_suivant(reg, imp.get("palier"))
	if not suivant:
		return None
	fortif = fortification_requise(reg, suivant.get("id"))
	conds = [
		{"label": "Population", "valeur": _int(imp.get("population")), "cible": _int(suivant.get("population_min"))},
		{"label": "Postes nommés tenus", "valeur": len(employes or []), "cible": _int(suivant.get("postes_min"))},
	]
	for c in conds:
		c["ok"] = c["valeur"] >= c["cible"]
	if fortif:
		conds.append({"label": fortif.get("label", ""), "valeur": None, "cible": None,
					  "ok": fortif.get("id") in (imp.get("fortifications") or [])})
	return {"palier": suivant, "conditions": conds, "pret": all(c["ok"] for c in conds),
			"prix": _int(suivant.get("prix_statut_cuivre"))}


CHANTIER_STATUT = "statut"
CHANTIER_FORTIFICATION = "fortification"


def peut_ouvrir_chantier(imp: dict, reg: dict, employes: list, genre, objet=None) -> tuple[bool, str, dict | None]:
	"""Un seul chantier à la fois. (ok, raison, chantier prêt à poser)."""
	if imp.get("chantier"):
		return False, "Un chantier est déjà ouvert.", None
	if genre == CHANTIER_STATUT:
		c = conditions_palier(imp, reg, employes)
		if not c:
			return False, "Le lieu a atteint son dernier palier.", None
		if not c["pret"]:
			return False, "Les seuils du palier suivant ne sont pas atteints.", None
		return True, "", {"genre": genre, "objet": c["palier"]["id"], "label": f"Statut de {c['palier'].get('label', '')}",
						  "cout": c["prix"], "verse": 0, "parts": {}}
	fdef = fortification_def(reg, objet)
	if genre != CHANTIER_FORTIFICATION or not fdef:
		return False, "Chantier inconnu.", None
	if objet in (imp.get("fortifications") or []):
		return False, "Cette défense est déjà en place.", None
	if not palier_atteint(reg, imp.get("palier"), fdef.get("palier_min")):
		return False, "Cette défense n'est pas à la portée de ce palier.", None
	manque = _stocks_suffisants(imp, fdef)
	if manque:
		return False, manque, None
	return True, "", {"genre": genre, "objet": objet, "label": fdef.get("label", ""),
					  "cout": _int(fdef.get("prix_cuivre")), "verse": 0, "parts": {}}


def ouvrir_chantier(imp: dict, reg: dict, chantier: dict, now: int | None = None) -> None:
	"""Le bois et les matériaux d'une fortification partent à l'OUVERTURE ; l'argent se
	verse ensuite, par le fondateur et ses associés."""
	if chantier["genre"] == CHANTIER_FORTIFICATION:
		_payer_stocks(imp, fortification_def(reg, chantier["objet"]) or {})
	imp["chantier"] = chantier
	noter(imp, f"Chantier ouvert : {chantier['label']}.", now, genre="chantier")


def reste_chantier(imp: dict) -> int:
	c = imp.get("chantier") or {}
	return max(0, _int(c.get("cout")) - _int(c.get("verse")))


def financer(imp: dict, payeur: dict, montant: int, now: int | None = None) -> int:
	"""Verse au chantier ouvert, au plus ce qu'il reste à payer. Renvoie le montant retenu
	(l'appelant débite). Les parts sont notées, sans droit sur la caisse (§ 10)."""
	c = imp.get("chantier") or {}
	retenu = max(0, min(_int(montant), reste_chantier(imp)))
	if not retenu:
		return 0
	c["verse"] = _int(c.get("verse")) + retenu
	parts = c.setdefault("parts", {})
	parts[payeur.get("_id")] = _int(parts.get(payeur.get("_id"))) + retenu
	_compter_apport(imp, payeur, "cuivre", retenu)
	noter(imp, f"{proprietes.nom_personnage(payeur)} verse {retenu} cu au chantier « {c.get('label', '')} ».", now, genre="chantier")
	return retenu


def chantier_pret(imp: dict) -> bool:
	return bool(imp.get("chantier")) and reste_chantier(imp) == 0


def achever_fortification(imp: dict, now: int | None = None) -> bool:
	"""Chantier de fortification entièrement financé : la défense est en place."""
	c = imp.get("chantier") or {}
	if c.get("genre") != CHANTIER_FORTIFICATION or not chantier_pret(imp):
		return False
	imp.setdefault("fortifications", []).append(c["objet"])
	imp.pop("chantier", None)
	noter(imp, f"Achevé : {c.get('label', '')}.", now, genre="chantier")
	return True


def changer_palier(imp: dict, reg: dict, modele: dict, anciennes_dims: dict, now: int | None = None) -> bool:
	"""Chantier de statut financé + modèle choisi (§ 12.5) : nouveau palier, nouveau modèle,
	bâtiments replacés. ⚠️ L'appelant met à jour le nœud du lien (`entrees_de(modele)[0]`)."""
	c = imp.get("chantier") or {}
	if c.get("genre") != CHANTIER_STATUT or not chantier_pret(imp):
		return False
	imp["palier"] = c["objet"]
	imp["modele"] = modele.get("_id")
	replacer_batiments(imp, anciennes_dims, modele)
	imp.pop("chantier", None)
	noter(imp, f"Le lieu devient {(palier_def(reg, imp['palier']) or {}).get('label', imp['palier'])}.", now, genre="chantier")
	return True


# ── Personnel nommé (§ 8) ────────────────────────────────────────────────────────────

def metiers(reg: dict, cat_proprietes: dict) -> list:
	"""Métiers des propriétés urbaines PLUS ceux de la colonisation (§ 8), sans doublon."""
	propres = list(reg.get("metiers_def") or [])
	ids = {m.get("id") for m in propres}
	return propres + [m for m in (cat_proprietes or {}).get("metiers") or [] if m.get("id") not in ids]


def metier_def(reg: dict, cat_proprietes: dict, metier_id) -> dict | None:
	return _par_id(metiers(reg, cat_proprietes), metier_id)


def employes_effectifs(imp: dict, get_doc_fn) -> list:
	return proprietes.employes_effectifs(imp, get_doc_fn)


# Les spécialistes de la maison de guilde ne servent qu'avec la fonction `specialistes` (§ 9) :
# leurs postes ne s'ouvrent qu'avec elle (un spécialiste déjà engagé reste en poste, `au_poste`).
METIERS_SPECIALISTES = ("maitre_d_armes", "archiviste")


def postes(imp: dict, reg: dict) -> list:
	"""`[(batiment_id, metier, places)]` des bâtiments posés ou non, hors endommagés — et hors
	postes de spécialistes tant que la guilde n'en a pas la fonction."""
	out = []
	specialistes = "specialistes" in fonctions(imp, reg)
	for b in imp.get("batiments") or []:
		if b.get("endommage"):
			continue
		for metier, n in ((batiment_def(reg, b.get("type")) or {}).get("postes") or {}).items():
			if metier in METIERS_SPECIALISTES and not specialistes:
				continue
			if _int(n) > 0:
				out.append((b["id"], metier, _int(n)))
	return out


def postes_libres(imp: dict, reg: dict, employes: list) -> list:
	out = []
	for bid, metier, places in postes(imp, reg):
		pris = sum(1 for e in employes or [] if e.get("poste") == bid and e.get("metier") == metier)
		if places - pris > 0:
			out.append({"amenagement": bid, "metier": metier, "libres": places - pris})
	return out


def au_poste(imp: dict, reg: dict, employes: list) -> list:
	"""Employés dont le poste est debout : un bâtiment endommagé arrête ses PNJ."""
	debout = {b["id"] for b in imp.get("batiments") or [] if not b.get("endommage")}
	return [e for e in employes or [] if e.get("poste") in debout]


def _du_role(imp: dict, reg: dict, employes: list, role: str) -> list:
	ids = (reg.get("metiers_roles") or {}).get(role) or []
	return [e for e in au_poste(imp, reg, employes) if e.get("metier") in ids]


def _cat_embauche(imp: dict, reg: dict, cat_proprietes: dict) -> dict:
	"""Catalogue à la forme qu'attend `proprietes._candidats_pour` : un « aménagement » par
	bâtiment de l'implantation."""
	return {"metiers": metiers(reg, cat_proprietes),
			"amenagements": [{"id": b["id"], "nom": (batiment_def(reg, b.get("type")) or {}).get("label", ""),
							  "activite": (batiment_def(reg, b.get("type")) or {}).get("activite")}
							 for b in imp.get("batiments") or []]}


def rafraichir_candidats(imp: dict, reg: dict, cat_proprietes: dict, employes: list, get_doc_fn,
						 portraits=None, portraits_personnel=(), now: int | None = None, rand=random) -> bool:
	"""Tableau d'embauche, péremption PARESSEUSE (même règle que celui d'une propriété) : un
	candidat par poste libre ; tableau encore valide ⇒ postes pourvus retirés, postes neufs
	complétés sans re-tirer les autres. True si le doc a changé."""
	now = now_epoch() if now is None else now
	cat = _cat_embauche(imp, reg, cat_proprietes)
	libres = postes_libres(imp, reg, employes)
	pris = {e.get("portrait") for e in employes or []}
	if imp.get("candidats") is not None and _int(imp.get("candidats_expire_at")) > now:
		cles = {(p["amenagement"], p["metier"]) for p in libres}
		gardes = [c for c in imp["candidats"] if (c.get("amenagement"), c.get("metier")) in cles]
		couverts = {(c.get("amenagement"), c.get("metier")) for c in gardes}
		gardes += proprietes._candidats_pour(
			[p for p in libres if (p["amenagement"], p["metier"]) not in couverts], cat, get_doc_fn,
			portraits, rand, 1, portraits_personnel, pris | {c.get("portrait") for c in gardes})
		if gardes == imp["candidats"]:
			return False
		imp["candidats"] = gardes
		return True
	imp["candidats"] = proprietes._candidats_pour(libres, cat, get_doc_fn, portraits, rand, 1,
												 portraits_personnel, pris)
	imp["candidats_expire_at"] = now + _int(reg.get("candidats_duree_s"), JOUR_S)
	return True


def peut_engager(imp: dict, reg: dict, employes: list, candidat: dict) -> tuple[bool, str]:
	if not any(p["amenagement"] == candidat.get("amenagement") and p["metier"] == candidat.get("metier")
			   for p in postes_libres(imp, reg, employes)):
		return False, "Ce poste n'est plus libre."
	return True, ""


def engager(imp: dict, candidat: dict, fondateur: dict, now: int | None = None) -> dict:
	"""Le PNJ NOMMÉ naît de ce geste (un `employe:*` attaché à ce lieu) ; il loge sur place."""
	employe = proprietes.creer_employe(imp, candidat, fondateur)
	proprietes.engager(imp, employe)
	proprietes.retirer_candidat(imp, candidat.get("id"))
	noter(imp, f"Engagé : {proprietes.nom_personnage(employe)}.", now, genre="personnel")
	return employe


def renvoyer(imp: dict, employe: dict, now: int | None = None) -> None:
	proprietes.renvoyer(imp, employe)
	noter(imp, f"Renvoyé : {proprietes.nom_personnage(employe)}.", now, genre="personnel")


# ── Stocks, dons, besoins (§ 7, § 10) ────────────────────────────────────────────────

def habitants(imp: dict, employes: list) -> int:
	"""Bouches à nourrir : la population comptée et les PNJ nommés."""
	return _int(imp.get("population")) + len(employes or [])


def stock_de_item(item: dict, filtres: list, reg: dict) -> dict | None:
	"""Règle de dépôt (`depots`) qui reconnaît cet objet, ou None : il ne se donne pas."""
	cles = set(filtres or [])
	tags = set((item or {}).get("tags") or [])
	for regle in reg.get("depots") or []:
		if (cles & set(regle.get("filtres") or [])
				or (item or {}).get("sous_categorie") in (regle.get("sous_categories") or [])
				or tags & set(regle.get("tags") or [])):
			return regle
	return None


def unites_de_item(item: dict, regle: dict) -> float:
	poids = (item or {}).get("poids")
	if isinstance(poids, (list, tuple)):
		poids = sum(_num(p) for p in poids) / max(1, len(poids))
	return max(0.1, round(_num(poids) * _num(regle.get("unites_par_kg"), 1.0), 1))


def _compter_apport(imp: dict, donateur: dict, cle: str, quantite) -> None:
	"""Apports d'un associé (comptés) ou dons d'un autre (un premier don fait un SOUTIEN, § 10).
	Le fondateur ne se compte pas."""
	cid = (donateur or {}).get("_id")
	if not cid or cid == imp.get("fondateur"):
		return
	associe = next((a for a in imp.get("associes") or [] if a.get("id") == cid), None)
	if associe is not None:
		registre = associe.setdefault("apports", {})
	else:
		registre = imp.setdefault("soutiens", {}).setdefault(
			cid, {"nom": proprietes.nom_personnage(donateur), "dons": {}})["dons"]
	registre[cle] = round(_num(registre.get(cle)) + _num(quantite), 1)


def deposer(imp: dict, reg: dict, donateur: dict, stock: str, unites: float, nom_objet: str = "",
			now: int | None = None) -> float:
	"""Verse `unites` au stock, dans la limite de sa capacité. Renvoie ce qui est entré (le
	reste est PERDU pour le donateur : l'appelant refuse en amont un stock plein). Noté au
	carnet du fondateur quand un autre que lui donne (§ 10)."""
	place = max(0.0, stockage(imp, reg) - _num(imp["stocks"].get(stock)))
	entre = round(min(_num(unites), place), 1)
	imp["stocks"][stock] = round(_num(imp["stocks"].get(stock)) + entre, 1)
	_compter_apport(imp, donateur, stock, entre)
	if (donateur or {}).get("_id") != imp.get("fondateur"):
		libelle = (reg.get("stocks_labels") or {}).get(stock, stock)
		noter(imp, f"{proprietes.nom_personnage(donateur)} donne {nom_objet or libelle} ({libelle} +{entre}).", now, genre="don")
	return entre


def seuils_stocks(imp: dict, reg: dict, employes: list) -> dict:
	"""Niveau sous lequel chaque stock est « bas » : `jours_reserve` jours d'avance."""
	c = reg.get("consommation") or {}
	jours = _num(c.get("jours_reserve"), 3)
	return {
		"nourriture": max(1.0, habitants(imp, employes) + 1) * _num(c.get("nourriture_par_habitant_jour"), 1) * jours,
		"bois": _num((c.get("bois_feu_jour") or {}).get(imp.get("feu"), 2)) * jours,
		"materiaux": _num(c.get("materiaux_seuil"), 5),
		"medicaments": _num(c.get("medicaments_seuil"), 2) + _int(imp.get("souffrants")),
	}


def besoins(imp: dict, reg: dict, employes: list) -> list:
	"""Tableau des besoins (§ 10) : DÉRIVÉ des stocks bas, sans récompense."""
	seuils = seuils_stocks(imp, reg, employes)
	labels = reg.get("stocks_labels") or {}
	return [{"stock": s, "label": labels.get(s, s)} for s in reg.get("stocks") or []
			if _num((imp.get("stocks") or {}).get(s)) < seuils.get(s, 0)]


def regler_feu(imp: dict, reg: dict, reglage, now: int | None = None) -> bool:
	if reglage not in (reg.get("feu") or []) or imp.get("feu") == reglage:
		return False
	imp["feu"] = reglage
	noter(imp, "Grand feu." if reglage == "grand" else "Feu réduit.", now, genre="feu")
	return True


# ── Sécurité et moral (§ 5) : dérivés, jamais stockés ────────────────────────────────

def _mot(echelle: list, valeur: float) -> str:
	return next((m for seuil, m in echelle or [] if valeur < seuil), "")


def securite(imp: dict, reg: dict, site: dict, employes: list) -> dict:
	"""`{valeur, mot, facteurs: [{id, valeur, max}]}` — cinq familles de 0 à 20 chacune,
	somme plafonnée sous le maximum."""
	conf = reg.get("securite") or {}
	physique = _num(conf.get("base_physique")) + sum(
		_num((fortification_def(reg, f) or {}).get("defense")) for f in imp.get("fortifications") or [])
	if imp.get("feu") == "grand":
		physique += _num(conf.get("feu_grand"))
	besoin = max(1, math.ceil(max(1, habitants(imp, employes)) / max(1, _int(conf.get("habitants_par_garde"), 8))))
	gardes = len(_du_role(imp, reg, employes, "gardes"))
	humaine = 20.0 * min(1.0, gardes / besoin) + bonus_defense_guilde(imp, reg)
	note = lambda axe: _int(((site or {}).get(axe) or {}).get("note"))
	environnement = 10 + (note("defense") - danger_relatif(site, reg)) * 10 / 3
	seuils = seuils_stocks(imp, reg, employes)
	ratios = [min(1.0, _num((imp.get("stocks") or {}).get(s)) / seuils[s]) if seuils.get(s) else 1.0
			  for s in reg.get("stocks") or []]
	logistique = 20.0 * (sum(ratios) / len(ratios) if ratios else 1.0)
	etape = _int((imp.get("menace") or {}).get("etape"))
	table = conf.get("connaissance") or {}
	connaissance = _num(table.get(str(etape) if etape else "aucune"), 10)
	if etape and _du_role(imp, reg, employes, "pisteurs"):
		connaissance += _num(conf.get("bonus_pisteur"))
	facteurs = [("defense_physique", physique), ("defense_humaine", humaine), ("environnement", environnement),
				("logistique", logistique), ("connaissance_territoire", connaissance)]
	facteurs = [{"id": i, "valeur": round(max(0.0, min(20.0, v)), 1), "max": 20} for i, v in facteurs]
	valeur = min(_num(conf.get("plafond"), 95), sum(f["valeur"] for f in facteurs))
	return {"valeur": round(valeur, 1), "mot": _mot(conf.get("mots"), valeur), "facteurs": facteurs}


def moral(imp: dict, reg: dict, site: dict, employes: list, now: int | None = None, secu: dict | None = None) -> dict:
	"""`{valeur, mot, facteurs: [{id, valeur}]}` — la base, plus les facteurs du § 5."""
	now = now_epoch() if now is None else now
	conf = reg.get("moral") or {}
	c = reg.get("consommation") or {}
	secu = secu or securite(imp, reg, site, employes)
	bouches = max(1, habitants(imp, employes) + 1)
	jours = _num((imp.get("stocks") or {}).get("nourriture")) / (bouches * max(0.01, _num(c.get("nourriture_par_habitant_jour"), 1)))
	if _num((imp.get("stocks") or {}).get("nourriture")) <= 0:
		nourriture = _num(conf.get("nourriture_vide"))
	elif jours < 1:
		nourriture = _num(conf.get("nourriture_basse"))
	elif jours >= _num(c.get("jours_reserve"), 3):
		nourriture = _num(conf.get("nourriture_ok"))
	else:
		nourriture = 0.0
	depuis = now - _int(conf.get("fenetre_s"), 7 * JOUR_S)
	attaques = [a for a in imp.get("attaques") or [] if _int(a.get("at")) >= depuis and not a.get("repoussee")]
	morts = [m for m in imp.get("morts") or [] if _int(m) >= depuis]
	rang = imp.get("fondateur_rang")
	facteurs = [
		("nourriture", nourriture),
		("logement", _num(conf.get("loge")) if habitants(imp, employes) <= logements(imp, reg) else _num(conf.get("mal_loge"))),
		("soignant", _num(conf.get("soignant")) if _du_role(imp, reg, employes, "soignants") else 0.0),
		("attaques", max(_num(conf.get("attaque_min")), _num(conf.get("attaque")) * len(attaques))),
		("morts", max(_num(conf.get("mort_min")), _num(conf.get("mort")) * len(morts))),
		("prosperite", _num(conf.get("prosperite")) if not besoins(imp, reg, employes) else 0.0),
		("expeditions", _num(conf.get("expedition")) * _int(imp.get("expeditions_reussies"))),
		("reputation", _num(conf.get("reputation_par_rang")) * (RANGS.index(rang) if rang in RANGS else 0)),
		("feu", _num((conf.get("feu") or {}).get(imp.get("feu")))),
		("securite", (secu["valeur"] - 50) / max(1.0, _num(conf.get("securite_diviseur"), 5))),
	]
	valeur = max(0.0, min(100.0, _num(conf.get("base"), 50) + sum(v for _, v in facteurs)))
	return {"valeur": round(valeur, 1), "mot": _mot(conf.get("mots"), valeur),
			"facteurs": [{"id": i, "valeur": round(v, 1)} for i, v in facteurs]}


# ── Le temps : rattrapage PARESSEUX (§ 1, § 6, § 7, § 8) ─────────────────────────────

def passes_dues(imp: dict, reg: dict, now: int) -> int:
	"""Passes entières écoulées depuis `rattrape_at`, plafonnées à l'absence maximale (§ 6 :
	au-delà de 3 jours réels, le lieu se fige)."""
	pas = max(60, _int((reg.get("temps") or {}).get("passe_s"), 3600))
	plafond = _int((reg.get("reglages") or {}).get("rattrapage_max_s"), 3 * JOUR_S)
	depuis = _int(imp.get("rattrape_at"), now)
	return max(0, min(now - depuis, plafond)) // pas


def rattraper(imp: dict, reg: dict, site: dict, employes: list, now: int | None = None, rand=random) -> dict:
	"""Rejoue le temps écoulé, passe par passe : production, consommation, santé, population,
	menace. Mute `imp` et les docs `employes` touchés (morts, départs). Renvoie
	`{"passes", "evenements": [str], "employes_touches": [docs]}` ; l'appelant sauve.
	⚠️ `employes` est mis à jour en place : les morts et les partis en sortent."""
	now = now_epoch() if now is None else now
	pas = max(60, _int((reg.get("temps") or {}).get("passe_s"), 3600))
	n = passes_dues(imp, reg, now)
	bilan = {"passes": n, "evenements": [], "employes_touches": []}
	if "rattrape_at" not in imp:
		imp["rattrape_at"] = now
		return bilan
	# Attaque restée sans réponse : elle se résout comme en l'absence du fondateur (§ 6).
	attente = imp.get("attaque_en_cours")
	if attente and now - _int(attente.get("at")) >= _int((reg.get("menace") or {}).get("delai_defense_s"), 900):
		imp.pop("attaque_en_cours", None)
		_attaque(imp, reg, employes, _int(attente.get("at")), rand, bilan, securite(imp, reg, site, employes))
		bilan["evenements_attente"] = True
	if not n:
		for texte in bilan["evenements"]:
			noter(imp, texte, now, genre="evenement")
		return bilan
	# Au-delà du plafond, le temps perdu l'est pour de bon : on ne rejoue que les dernières
	# passes. En deçà, le reliquat (moins d'une passe) reste dû au prochain passage.
	plafond = _int((reg.get("reglages") or {}).get("rattrapage_max_s"), 3 * JOUR_S)
	depuis = _int(imp.get("rattrape_at"))
	debut = depuis if now - depuis <= plafond else now - n * pas
	for i in range(n):
		_passe(imp, reg, site, employes, debut + (i + 1) * pas, pas, rand, bilan)
	imp["rattrape_at"] = debut + n * pas
	for texte in bilan["evenements"]:
		noter(imp, texte, now, genre="evenement")
	return bilan


def _perdre_un(imp: dict, employes: list, rand, statut: str, bilan: dict) -> str:
	"""Un habitant de moins : un compté d'abord, sinon un PNJ NOMMÉ (définitif, § 8). Renvoie
	le nom du PNJ nommé perdu, ou ''."""
	if _int(imp.get("population")) > 0:
		imp["population"] = _int(imp["population"]) - 1
		return ""
	if not employes:
		return ""
	e = employes.pop(rand.randrange(len(employes)))
	e["statut"] = statut
	imp["employes"] = [x for x in imp.get("employes") or [] if x != e.get("_id")]
	bilan["employes_touches"].append(e)
	return proprietes.nom_personnage(e)


def production_metiers_jour(imp: dict, reg: dict, site: dict, employes: list, actifs: list | None = None) -> dict:
	"""Production par jour des PNJ AU POSTE, par stock, pondérée par le site (§ 7). Lue par la
	passe ET par `bilan_jour` : une seule formule."""
	par_metier = {m.get("id"): m for m in reg.get("metiers_def") or []}
	out = {}
	for e in au_poste(imp, reg, employes) if actifs is None else actifs:
		produit = (par_metier.get(e.get("metier")) or {}).get("produit")
		if not produit:
			continue
		if produit.get("exige_axe") and not _int(((site or {}).get(produit.get("axe")) or {}).get("note")):
			continue
		s = produit.get("stock")
		out[s] = out.get(s, 0.0) + _num(produit.get("par_jour")) * facteur_axe(site, produit.get("axe"), reg)
	return out


def consommation_jour(imp: dict, reg: dict, employes: list) -> dict:
	"""Ce que le lieu consomme par jour, par stock : les bouches (nourriture, moins l'économie de
	l'intendant) et le feu (bois). Les remèdes des soins, tirés au hasard, n'y sont pas."""
	c = reg.get("consommation") or {}
	economie = _num(reg.get("intendant_economie")) if _du_role(imp, reg, employes, "intendants") else 0.0
	bouches = habitants(imp, employes) + 1
	return {"nourriture": bouches * _num(c.get("nourriture_par_habitant_jour"), 1) * (1 - economie),
			"bois": _num((c.get("bois_feu_jour") or {}).get(imp.get("feu"), 2))}


def bilan_jour(imp: dict, reg: dict, site: dict, employes: list) -> dict:
	"""Solde par jour de chaque stock : métiers + glanage/simples − bouches et feu. Une
	estimation (convois, achats, soins et attaques n'y sont pas)."""
	out = {s: 0.0 for s in reg.get("stocks") or []}
	for bloc, signe in ((production_metiers_jour(imp, reg, site, employes), 1),
						(production_autonome(imp, reg, site, employes), 1),
						(consommation_jour(imp, reg, employes), -1)):
		for s, v in bloc.items():
			out[s] = out.get(s, 0.0) + signe * v
	return out


def autonomie_jours(quantite: float, solde: float) -> float | None:
	"""Jours avant que le stock ne s'épuise au solde courant ; None s'il ne baisse pas."""
	return round(max(0.0, quantite) / -solde, 1) if solde < 0 else None


def _passe(imp: dict, reg: dict, site: dict, employes: list, instant: int, pas: int, rand, bilan: dict) -> None:
	part = pas / JOUR_S                     # fraction de jour que dure la passe
	stocks = imp.setdefault("stocks", {})
	capacite = stockage(imp, reg)
	actifs = au_poste(imp, reg, employes)
	c = reg.get("consommation") or {}

	# 1. Production des PNJ au poste, pondérée par le site.
	for s, gain in production_metiers_jour(imp, reg, site, employes, actifs).items():
		stocks[s] = min(float(capacite), _num(stocks.get(s)) + gain * part)
	# Glanage des comptés, simples des soignants, convois arrivés.
	for s, gain in production_autonome(imp, reg, site, employes).items():
		stocks[s] = min(float(capacite), _num(stocks.get(s)) + gain * part)
	livrer(imp, reg, instant, bilan)

	# 2. Consommation : bouches et feu.
	for s, perte in consommation_jour(imp, reg, employes).items():
		stocks[s] = max(0.0, _num(stocks.get(s)) - perte * part)
	bouches = habitants(imp, employes) + 1
	if _num(stocks.get("bois")) <= 0 and imp.get("feu") == "grand":
		imp["feu"] = "reduit"                       # plus de bois : le grand feu ne tient pas
		bilan["evenements"].append("Faute de bois, le grand feu est tombé.")

	# 3. Réparations : un bâtisseur relève un bâtiment endommagé par jour.
	if _du_role(imp, reg, employes, "batisseurs") and rand.random() < part:
		abime = next((b for b in imp.get("batiments") or [] if b.get("endommage")), None)
		if abime and _num(stocks.get("materiaux")) >= _int(reg.get("reparation_materiaux")):
			stocks["materiaux"] = _num(stocks.get("materiaux")) - _int(reg.get("reparation_materiaux"))
			abime.pop("endommage", None)

	# 4. Santé : maladies, soins, morts.
	sante = reg.get("sante") or {}
	if rand.random() < min(_num(sante.get("maladie_max")), _num(sante.get("maladie_par_habitant")) * bouches):
		imp["souffrants"] = min(bouches, _int(imp.get("souffrants")) + 1)
	soignant = bool(_du_role(imp, reg, employes, "soignants"))
	for _ in range(_int(imp.get("souffrants"))):
		remede = _num(stocks.get("medicaments")) >= _num(c.get("medicaments_par_soin"), 1)
		p = sante.get("guerison_soignee") if soignant and remede else \
			sante.get("guerison_partielle") if soignant or remede else sante.get("guerison_seule")
		tirage = rand.random()
		if tirage < _num(p):
			imp["souffrants"] -= 1
			if remede:
				stocks["medicaments"] = _num(stocks.get("medicaments")) - _num(c.get("medicaments_par_soin"), 1)
		elif not soignant and not remede and tirage > 1 - _num(sante.get("mort_seule")):
			imp["souffrants"] -= 1
			_mort(imp, employes, rand, instant, bilan, "de maladie")

	# 5. Sécurité et moral du moment, puis population.
	secu = securite(imp, reg, site, employes)
	mor = moral(imp, reg, site, employes, instant, secu)
	pop = reg.get("population") or {}
	libres = logements(imp, reg) - habitants(imp, employes)
	if libres > 0 and mor["valeur"] >= _num(pop.get("arrivee_moral_min")) \
			and secu["valeur"] >= _num(pop.get("arrivee_securite_min")) \
			and rand.random() < _num(pop.get("arrivee_proba")) * mor["valeur"] / 50 * facteur_attraction(imp, reg):
		imp["population"] = _int(imp.get("population")) + 1
	elif mor["valeur"] < _num(pop.get("depart_moral")):
		if _int(imp.get("population")) > 0:
			if rand.random() < _num(pop.get("depart_proba")):
				imp["population"] -= 1
				bilan["evenements"].append("Un habitant a quitté le lieu.")
		elif mor["valeur"] < _num(pop.get("depart_nomme_moral")) and rand.random() < _num(pop.get("depart_nomme_proba")):
			nom = _perdre_un(imp, employes, rand, EMPLOYE_PARTI, bilan)
			if nom:
				bilan["evenements"].append(f"{nom} a quitté le lieu.")

	# 6. La menace (§ 6).
	_menace(imp, reg, site, employes, instant, rand, bilan, secu)
	for s in list(stocks):
		stocks[s] = round(max(0.0, _num(stocks[s])), 4)     # 2 décimales perdraient 4 % par jour


def _mort(imp: dict, employes: list, rand, instant: int, bilan: dict, cause: str) -> None:
	nom = _perdre_un(imp, employes, rand, EMPLOYE_MORT, bilan)
	imp.setdefault("morts", []).append(instant)
	del imp["morts"][:-30]
	bilan["evenements"].append(f"{nom} est mort {cause}." if nom else f"Un habitant est mort {cause}.")


def _menace(imp: dict, reg: dict, site: dict, employes: list, instant: int, rand, bilan: dict, secu: dict) -> None:
	menace = imp.get("menace") or {}
	etape = _int(menace.get("etape"))
	conf = reg.get("menace") or {}
	# Tanière vidée : la contrée se tait un temps, puis une autre bête s'installe.
	if not etape and menace.get("espece") and menace.get("nettoyee_at") \
			and instant - _int(menace["nettoyee_at"]) >= _int(conf.get("repousse_s"), 7 * JOUR_S):
		menace["etape"] = 1
		menace.pop("nettoyee_at", None)
		imp["menace"] = menace
		bilan["evenements"].append("Une autre bête s'est installée dans les environs.")
		return
	if not etape or not menace.get("espece"):
		return
	danger = danger_relatif(site, reg)
	if etape == 1:
		if rand.random() < _num(conf.get("remarque_proba")) * (1 + danger) * _num((conf.get("feu") or {}).get(imp.get("feu")), 1):
			menace["etape"] = 2
			bilan["evenements"].append("La bête des environs a remarqué le lieu.")
		return
	# Étapes 2 et au-delà : le lieu peut être attaqué.
	proba = _num((conf.get("attaque_proba") or {}).get(imp.get("palier"))) * (1 + danger / 3)
	if not _du_role(imp, reg, employes, "gardes"):
		proba *= _num(conf.get("nuit_sans_garde"), 1)
	if rand.random() < proba:
		_attaque(imp, reg, employes, instant, rand, bilan, secu)
	if etape == 2:
		if rand.random() < _num(conf.get("harcele_proba")) * (1 + danger) * (1 - secu["valeur"] / 150):
			menace["etape"] = 3
			bilan["evenements"].append("La bête s'en prend aux troupeaux et aux réserves.")
	elif etape == 3:
		if rand.random() < _num(conf.get("pillage_proba")):
			perte = round(_num(imp["stocks"].get("nourriture")) * _num(conf.get("pillage_part")), 1)
			if perte > 0:
				imp["stocks"]["nourriture"] = _num(imp["stocks"].get("nourriture")) - perte
				bilan["evenements"].append(f"Troupeaux et réserves pillés : nourriture −{perte}.")
		pisteurs = len(_du_role(imp, reg, employes, "pisteurs"))
		if rand.random() < _num(conf.get("taniere_proba")) + pisteurs * _num(conf.get("taniere_par_pisteur")):
			menace["etape"] = 4
			bilan["evenements"].append("La tanière de la bête est localisée.")
	imp["menace"] = menace


def _attaque(imp: dict, reg: dict, employes: list, instant: int, rand, bilan: dict, secu: dict) -> None:
	"""Attaque en l'ABSENCE du fondateur : issue résolue d'après la sécurité (§ 6). Pertes
	possibles — blessés, morts, réserves, bâtiment endommagé, incendie — jamais le lieu."""
	repoussee = rand.random() * 100 < secu["valeur"]
	imp.setdefault("attaques", []).append({"at": instant, "repoussee": repoussee})
	del imp["attaques"][:-20]
	if repoussee:
		if rand.random() < 0.3:
			imp["souffrants"] = _int(imp.get("souffrants")) + 1
		bilan["evenements"].append("Une attaque a été repoussée.")
		return
	gravite = rang_palier(reg, imp.get("palier")) + 1     # plus rare et plus grave en grandissant
	pertes = []
	blesses = rand.randint(1, gravite)
	imp["souffrants"] = _int(imp.get("souffrants")) + blesses
	pertes.append(f"{blesses} blessé(s)")
	for _ in range(rand.randint(0, gravite // 2)):
		if habitants(imp, employes) > 0:
			_mort(imp, employes, rand, instant, bilan, "dans l'attaque")
	part = rand.uniform(0.1, 0.3)
	perdu = round(_num(imp["stocks"].get("nourriture")) * part, 1)
	if perdu > 0:
		imp["stocks"]["nourriture"] = _num(imp["stocks"].get("nourriture")) - perdu
		pertes.append(f"nourriture −{perdu}")
	debout = [b for b in imp.get("batiments") or [] if not b.get("endommage")]
	if debout and rand.random() < 0.4:
		b = rand.choice(debout)
		b["endommage"] = True
		pertes.append(f"{(batiment_def(reg, b.get('type')) or {}).get('label', 'un bâtiment')} endommagé")
	if rand.random() < 0.15:
		brule = round(_num(imp["stocks"].get("bois")) * 0.3, 1)
		imp["stocks"]["bois"] = _num(imp["stocks"].get("bois")) - brule
		pertes.append(f"incendie : bois −{brule}")
	bilan["evenements"].append("Le lieu a été attaqué : " + ", ".join(pertes) + ".")


# ── Vente de la production (§ 8) : la mécanique des biens urbains, l'implantation pour cité ──

def vente_autorisee(employe: dict) -> bool:
	"""Option par PNJ : sa production se vend-elle ? Absent ⇒ oui (comme `echanges_cite`)."""
	return (employe or {}).get("vente_cite") is not False


def effets_negoce(imp: dict, reg: dict, employes: list) -> dict:
	"""Effets du personnel du négoce AU POSTE (`effets_metier` des bâtiments) — le meilleur de
	chaque clé, jamais une somme (même règle que les aménagements urbains)."""
	out = {}
	for e in au_poste(imp, reg, employes):
		b = batiment(imp, e.get("poste")) or {}
		bloc = ((batiment_def(reg, b.get("type")) or {}).get("effets_metier") or {}).get(e.get("metier")) or {}
		for cle, v in bloc.items():
			out[cle] = max(_num(out.get(cle)), _num(v))
	return out


def negociant_de(imp: dict, reg: dict, employes: list) -> dict | None:
	from utils import echanges_cite
	return next((e for e in au_poste(imp, reg, employes) if echanges_cite.est_negociant(e)), None)


def caisse_max(imp: dict, reg: dict, employes: list) -> int:
	base = _int((reg.get("echanges") or {}).get("caisse_max_par_rang"), 5000) * (rang_palier(reg, imp.get("palier")) + 1)
	return int(base * max(1.0, _num(effets_negoce(imp, reg, employes).get("caisse_facteur"), 1)))


def echanger(imp: dict, reg: dict, employes: list, boutiques: list, get_doc_fn, resolve_item, passes: int,
			 rand=random, now: int | None = None, site: dict | None = None, find_docs_fn=None) -> dict:
	"""Les PNJ producteurs (fermes, coupes, carrières) vendent le SURPLUS de leur stock aux
	boutiques du lieu — prix du FONDATEUR chez chacune, refus à la cible, plus offrant d'abord,
	marchandise posée chez l'acheteur (`echanges_cite.prix_vente_boutique`, `marche.absorber_achat`).
	Sans négociant : décote ; le crieur vend aux habitants ce que nulle boutique ne prend. Au
	plus `echanges.passes_max` passes (2 jours, § 8). Recette → `imp.caisse_cuivre`. Rend
	`{"gain", "touchees": [boutiques], "journal"}` ; mute `imp`, les boutiques, le négociant.
	`site` (fiche) + `find_docs_fn` : objets tirés des ressources du site (`objets_du_metier`)."""
	from models import character_stats
	from utils import echanges_cite, marche
	now = now_epoch() if now is None else now
	conf = reg.get("echanges") or {}
	passes = max(0, min(int(passes), _int(conf.get("passes_max"), 48)))
	bilan = {"gain": 0, "touchees": [], "journal": []}
	if not passes:
		return bilan
	eff = effets_negoce(imp, reg, employes)
	negociant = negociant_de(imp, reg, employes)
	ctx = echanges_cite.Contexte.libre(
		imp.get("fondateur"), conf, None, negociant, get_doc_fn, rand, now,
		portage_kg=_num(conf.get("portage_kg"), 20) + _num(eff.get("portage_kg")),
		crieur=_int(eff.get("crieur")), caisse_max=caisse_max(imp, reg, employes))
	ctx.prospection = _int(ctx.prospection) + _int(eff.get("prospection"))
	par_metier = {m.get("id"): m for m in reg.get("metiers_def") or []}
	seuils = seuils_stocks(imp, reg, employes)
	unites_objet = max(0.1, _num(conf.get("unites_par_objet"), 1))
	stocks = imp.setdefault("stocks", {})
	docs = {}

	def item(i):
		if i not in docs:
			docs[i] = resolve_item(i) or {}
		return docs[i]

	for _ in range(passes):
		ctx.portage = ctx.portage_passe
		crieur = [ctx.crieur]
		for e in au_poste(imp, reg, employes):
			produit = (par_metier.get(e.get("metier")) or {}).get("produit") or {}
			objets = [i for i in objets_du_metier(e.get("metier"), produit, site, reg, item, find_docs_fn) if item(i)]
			s = produit.get("stock")
			if not objets or not vente_autorisee(e):
				continue
			plancher = _num(conf.get("surplus_facteur"), 2) * seuils.get(s, 0)
			tour = 0
			while _num(stocks.get(s)) - unites_objet >= plancher and _int(imp.get("caisse_cuivre")) < ctx.caisse_max:
				doc = item(objets[tour % len(objets)])
				tour += 1
				poids = _num(doc.get("poids") if not isinstance(doc.get("poids"), list) else sum(doc["poids"]) / 2, 1)
				if poids > ctx.portage:
					break
				offres = [(p, b) for b in rand.sample(boutiques, min(len(boutiques), max(1, ctx.prospection)))
						  if (p := echanges_cite.prix_vente_boutique(ctx, b, doc)) is not None]
				if offres:
					prix, acheteur = max(offres, key=lambda o: o[0])
					marche.absorber_achat(acheteur, doc)
					ctx.touchees[acheteur.get("_id")] = acheteur
					ctx.noter("vente", doc, acheteur, 1, prix)
				elif crieur[0] > 0:
					pmin, _pmax = marche.prix_range_cuivre(doc, doc.get("_id"))
					prix = max(1, int(round(pmin * float(character_stats.RACHAT_FACTEUR))))
					crieur[0] -= 1
					ctx.noter("crieur", doc, {"label": "les habitants"}, 1, prix)
				else:
					break
				stocks[s] = round(_num(stocks.get(s)) - unites_objet, 4)
				imp["caisse_cuivre"] = _int(imp.get("caisse_cuivre")) + prix
				ctx.portage -= poids
				ctx.gain += prix
				ctx.echange += prix
	if negociant and ctx.echange:
		negociant["negoce_xp"] = _int(negociant.get("negoce_xp")) \
			+ int(ctx.echange * float(ctx.regln["xp_par_cuivre"]))
	journal = [dict(v, t=now) for v in ctx.journal.values()]
	if journal:
		imp["echanges_journal"] = (journal + list(imp.get("echanges_journal") or []))[:_int(conf.get("journal_max"), 20)]
	bilan.update(gain=ctx.gain, touchees=list(ctx.touchees.values()), journal=journal)
	return bilan


def relever_caisse(imp: dict, fondateur: dict, now: int | None = None) -> int:
	"""La caisse du lieu revient au fondateur (réservé au fondateur, § 10)."""
	montant = _int(imp.get("caisse_cuivre"))
	imp["caisse_cuivre"] = 0
	if montant:
		noter(imp, f"Caisse relevée : {montant} cu.", now, genre="caisse")
	return montant


# ── Autonomie des approvisionnements ─────────────────────────────────────────────────

def production_autonome(imp: dict, reg: dict, site: dict, employes: list) -> dict:
	"""{stock: unités PAR JOUR} produites sans métier producteur : le glanage de la population
	COMPTÉE (nourriture, petit bois) et les simples des soignants au poste (médicaments).
	Pondérées par le site (`facteur_axe`) ; jamais au-delà de la capacité (l'appelant borne)."""
	appro = reg.get("approvisionnement") or {}
	axes = appro.get("glanage_axes") or {}
	out = {}
	pop = _int(imp.get("population"))
	if pop > 0:
		for s, par_tete in (appro.get("glanage") or {}).items():
			gain = pop * _num(par_tete) * facteur_axe(site, axes.get(s), reg)
			if gain > 0:
				out[s] = out.get(s, 0.0) + gain
	soin = appro.get("soignant") or {}
	n = len(_du_role(imp, reg, employes, "soignants"))
	if n and _num(soin.get("par_jour")) > 0:
		out["medicaments"] = out.get("medicaments", 0.0) \
			+ n * _num(soin.get("par_jour")) * facteur_axe(site, soin.get("axe"), reg)
	return out


def consigne(imp: dict, reg: dict, stock: str) -> dict:
	"""Consigne d'achat du fondateur pour ce stock : `{"acheter", "plafond_jour"}`. Absente ⇒
	l'intendant n'achète pas (aucune migration)."""
	c = (imp.get("consignes") or {}).get(stock) or {}
	defaut = _int((reg.get("approvisionnement") or {}).get("plafond_jour_defaut"), 500)
	return {"acheter": bool(c.get("acheter")),
			"plafond_jour": max(0, _int(c.get("plafond_jour"), defaut)) if "plafond_jour" in c else defaut}


PLAFOND_JOUR_MAX = 1000 * OR        # borne d'une saisie : au-delà, aucun sens en jeu


def regler_consigne(imp: dict, reg: dict, stock, acheter, plafond_jour) -> tuple[bool, str]:
	"""Le fondateur règle l'achat automatique d'un stock (interrupteur + plafond par jour)."""
	if stock not in (reg.get("stocks") or []):
		return False, "Réserve inconnue."
	try:
		plafond = int(plafond_jour)
	except (TypeError, ValueError):
		return False, "Plafond invalide."
	if not 0 <= plafond <= PLAFOND_JOUR_MAX:
		return False, "Plafond hors bornes."
	imp.setdefault("consignes", {})[stock] = {"acheter": bool(acheter), "plafond_jour": plafond}
	return True, ""


def en_route(imp: dict, stock: str) -> float:
	return sum(_num(l.get("unites")) for l in imp.get("livraisons") or [] if l.get("stock") == stock)


def livrer(imp: dict, reg: dict, instant: int, bilan: dict | None = None) -> None:
	"""Les convois du charretier arrivés à `instant` versent leur charge (dans la capacité ; le
	surplus est perdu, comme un don à un stock plein)."""
	restants, labels = [], reg.get("stocks_labels") or {}
	for l in imp.get("livraisons") or []:
		if _int(l.get("arrivee")) > instant:
			restants.append(l)
			continue
		s = l.get("stock")
		place = max(0.0, stockage(imp, reg) - _num(imp["stocks"].get(s)))
		entre = round(min(_num(l.get("unites")), place), 1)
		imp["stocks"][s] = _num(imp["stocks"].get(s)) + entre
		if bilan is not None:
			bilan["evenements"].append(f"Le convoi de {l.get('cite') or 'la cité'} est arrivé : {labels.get(s, s)} +{entre}.")
	if "livraisons" in imp:
		imp["livraisons"] = restants


def approvisionner(imp: dict, reg: dict, employes: list, boutiques: list, get_doc_fn, resolve_item,
				   stock_de_fn, passes: int, cite: dict | None = None, rand=random,
				   now: int | None = None) -> dict:
	"""L'intendant AU POSTE comble les stocks bas que le fondateur a mis en consigne, jusqu'au
	seuil « bas », sur la caisse du lieu et dans le plafond du jour (× temps écoulé) :
	1. boutiques du lieu (au-dessus de leur cible, moins cher d'abord, `prix_achat_boutique`) ;
	2. convoi du charretier vers `cite` (`{"label", "distance"}`), payé au départ, livré plus tard ;
	3. troc d'un SURPLUS d'un autre stock (au-delà de `surplus_facteur` × son seuil).
	`stock_de_fn(item_doc)` → règle de dépôt ou None. Rend `{"depense", "evenements", "touchees"}` ;
	mute `imp` et les boutiques touchées (l'appelant sauve)."""
	from utils import echanges_cite
	now = now_epoch() if now is None else now
	bilan = {"depense": 0, "evenements": [], "touchees": []}
	if passes <= 0 or not _du_role(imp, reg, employes, "intendants"):
		return bilan
	appro = reg.get("approvisionnement") or {}
	conf = reg.get("echanges") or {}
	labels = reg.get("stocks_labels") or {}
	jours = passes * max(60, _int((reg.get("temps") or {}).get("passe_s"), 3600)) / JOUR_S
	seuils = seuils_stocks(imp, reg, employes)
	capacite = float(stockage(imp, reg))
	stocks = imp.setdefault("stocks", {})
	negociant = negociant_de(imp, reg, employes)
	ctx = echanges_cite.Contexte.libre(imp.get("fondateur"), conf, None, negociant, get_doc_fn, rand, now)
	charretier = any(e.get("metier") in (appro.get("metiers_charretier") or []) for e in au_poste(imp, reg, employes))
	journal = []

	# Offres des boutiques du lieu, lues une fois : (boutique, item, règle de dépôt).
	offres = []
	for b in boutiques or []:
		for e in b.get("stock_vente") or []:
			doc = resolve_item(e.get("item_id")) or {}
			regle = stock_de_fn(doc) if doc else None
			if regle:
				offres.append((b, doc, regle))

	for s in reg.get("stocks") or []:
		c = consigne(imp, reg, s)
		if not c["acheter"]:
			continue
		budget = int(c["plafond_jour"] * jours)
		manque = min(seuils.get(s, 0), capacite) - _num(stocks.get(s)) - en_route(imp, s)
		recu, depense = 0.0, 0
		# 1. Les boutiques du lieu.
		while manque > 0:
			prix_offres = [(p, j) for j, (b, doc, regle) in enumerate(offres) if regle.get("stock") == s
						   and (p := echanges_cite.prix_achat_boutique(ctx, b, doc)) is not None]
			if not prix_offres:
				break
			prix, j = min(prix_offres)
			if prix > budget - depense or prix > _int(imp.get("caisse_cuivre")):
				break
			b, doc, regle = offres[j]
			echanges_cite._retirer_rayon(b, doc.get("_id"))
			entre = min(unites_de_item(doc, regle), capacite - _num(stocks.get(s)))
			stocks[s] = round(_num(stocks.get(s)) + entre, 4)
			imp["caisse_cuivre"] = _int(imp.get("caisse_cuivre")) - prix
			depense += prix
			recu += entre
			manque -= entre
			ctx.touchees[b.get("_id")] = b
			ctx.noter("achat", doc, b, 1, -prix)
		achats = depense
		# 2. Le convoi vers la cité (un par stock en route à la fois).
		if manque >= 1 and charretier and cite and en_route(imp, s) == 0 \
				and len(imp.get("livraisons") or []) < _int(appro.get("livraisons_max"), 4):
			d = _int(cite.get("distance"))
			prix_u = _num((appro.get("prix_unite_cite") or {}).get(s)) * (1 + _num(appro.get("majoration_par_case")) * d)
			if prix_u > 0:
				n = int(min(manque, (budget - depense) / prix_u, _int(imp.get("caisse_cuivre")) / prix_u))
				if n >= 1:
					cout = int(math.ceil(n * prix_u))
					imp["caisse_cuivre"] = _int(imp.get("caisse_cuivre")) - cout
					depense += cout
					manque -= n
					imp.setdefault("livraisons", []).append({
						"stock": s, "unites": n, "cout": cout, "cite": cite.get("label") or "",
						"arrivee": now + max(1, d) * _int(appro.get("duree_par_case_s"), 600)})
					journal.append({"sens": "convoi", "item": labels.get(s, s), "lieu": cite.get("label") or "",
									"qty": n, "cuivre": -cout, "t": now})
					bilan["evenements"].append(f"Le charretier part pour {cite.get('label') or 'la cité'} : {labels.get(s, s)} +{n} attendus.")
		# 3. Le troc d'un surplus.
		if manque > 0:
			taux = _num(appro.get("troc_taux_negociant" if negociant else "troc_taux"), 2) or 2
			for o in reg.get("stocks") or []:
				if o == s or manque <= 0:
					continue
				surplus = _num(stocks.get(o)) - _num(conf.get("surplus_facteur"), 2) * seuils.get(o, 0)
				n = round(min(manque, surplus / taux, capacite - _num(stocks.get(s))), 1)
				if n < 0.1:
					continue
				stocks[o] = round(_num(stocks.get(o)) - n * taux, 4)
				stocks[s] = round(_num(stocks.get(s)) + n, 4)
				recu += n
				manque -= n
				journal.append({"sens": "troc", "item": f"{labels.get(o, o)} → {labels.get(s, s)}", "lieu": "",
								"qty": n, "cuivre": 0, "t": now})
		if recu >= 0.1:
			bilan["evenements"].append(f"L'intendant a réapprovisionné : {labels.get(s, s)} +{round(recu, 1)}"
									   + (f" ({achats} cu)." if achats else "."))
		bilan["depense"] += depense
	journal = [dict(v, t=now) for v in ctx.journal.values()] + journal
	if journal:
		imp["echanges_journal"] = (journal + list(imp.get("echanges_journal") or []))[:_int(conf.get("journal_max"), 20)]
	bilan["touchees"] = list(ctx.touchees.values())
	return bilan


def lieu_de_nuit(lieu_doc: dict, get_doc_fn) -> dict:
	"""Pour le log de la nuit (`auberge.messages_nuit`) : une implantation raconte le repos au
	FEU (`nuit_feu`), jamais la salle commune. Copie de surface, jamais sauvée."""
	if not est_implantation(lieu_doc) or (lieu_doc or {}).get("nuit_messages"):
		return lieu_doc
	return {**lieu_doc, "nuit_messages": list(regles(get_doc_fn).get("nuit_feu") or [])}


# ── La guilde du joueur (§ 9) ────────────────────────────────────────────────────────
MAITRE, MEMBRE_FONDATEUR, MEMBRE = "maitre", "fondateur", "membre"
CHANTIER_GUILDE = "guilde"


def echelons(reg: dict) -> list:
	"""Les échelons, dans l'ordre, chacun complété de son prix et de ses fonctions."""
	extra = reg.get("guilde_echelons") or {}
	return [{**e, **(extra.get(e.get("id")) or {})} for e in ((reg.get("guilde") or {}).get("echelons") or [])]


def guilde_de(imp: dict) -> dict | None:
	g = (imp or {}).get("guilde")
	return g if isinstance(g, dict) and g.get("echelon") else None


def fonctions(imp: dict, reg: dict) -> set:
	"""Fonctions ouvertes : celles de chaque échelon jusqu'à l'actuel (cumulatif)."""
	g = guilde_de(imp)
	if not g:
		return set()
	out = set()
	for e in echelons(reg):
		out |= set(e.get("fonctions") or [])
		if e.get("id") == g["echelon"]:
			break
	return out


def echelon_suivant(imp: dict, reg: dict) -> dict | None:
	liste = echelons(reg)
	g = guilde_de(imp)
	if not g:
		return liste[0] if liste else None
	i = next((k for k, e in enumerate(liste) if e.get("id") == g["echelon"]), len(liste))
	return liste[i + 1] if i + 1 < len(liste) else None


def titre_de(character: dict, imp: dict) -> str | None:
	g = guilde_de(imp)
	return ((g or {}).get("membres") or {}).get((character or {}).get("_id"), {}).get("titre")


def peut_ouvrir_echelon(imp: dict, reg: dict) -> tuple[bool, str, dict | None]:
	suivant = echelon_suivant(imp, reg)
	if not suivant:
		return False, "La guilde a atteint son dernier échelon.", None
	if imp.get("chantier"):
		return False, "Un chantier est déjà ouvert.", None
	if not palier_atteint(reg, imp.get("palier"), suivant.get("palier")):
		p = palier_def(reg, suivant.get("palier")) or {}
		return False, f"Cet échelon s'ouvre au palier {p.get('label', suivant.get('palier'))}.", None
	return True, "", {"genre": CHANTIER_GUILDE, "objet": suivant["id"], "label": suivant.get("label", ""),
					  "cout": _int(suivant.get("prix_cuivre")), "verse": 0, "parts": {}}


def achever_guilde(imp: dict, reg: dict, nom=None, now: int | None = None) -> bool:
	"""Chantier d'échelon payé. Au PREMIER : la guilde naît, le fondateur en est le maître, les
	associés d'ALORS en sont membres fondateurs (rang d'office, § 10), et sa maison attend sa
	pose. Ensuite, l'échelon monte."""
	now = now_epoch() if now is None else now
	c = imp.get("chantier") or {}
	if c.get("genre") != CHANTIER_GUILDE or not chantier_pret(imp):
		return False
	g = guilde_de(imp)
	if not g:
		membres = {imp.get("fondateur"): {"nom": imp.get("fondateur_nom", ""), "titre": MAITRE, "depuis": now}}
		for a in imp.get("associes") or []:
			membres[a.get("id")] = {"nom": a.get("nom", ""), "titre": MEMBRE_FONDATEUR, "depuis": now}
		imp["guilde"] = g = {"echelon": c["objet"], "nom": nettoyer_nom(nom) or f"Guilde de {imp.get('label', '')}",
							 "ouverte_at": now, "membres": membres, "coffre": [], "expeditions": []}
		imp.setdefault("batiments", []).append(
			{"id": f"b_{uuid.uuid4().hex[:8]}", "type": "maison_guilde", "pos": None, "categorie": "guilde_colonie"})
	else:
		g["echelon"] = c["objet"]
	imp.pop("chantier", None)
	noter(imp, f"La guilde devient {c.get('label', '')}.", now, genre="guilde")
	return True


def rejoindre(character: dict, imp: dict) -> tuple[bool, str]:
	"""Rejoindre la guilde plus tard reste possible sans avoir été associé (§ 10)."""
	g = guilde_de(imp)
	if not g:
		return False, "Ce lieu n'a pas encore de guilde."
	if character.get("_id") in g["membres"]:
		return False, "Vous en êtes déjà."
	g["membres"][character["_id"]] = {"nom": proprietes.nom_personnage(character), "titre": MEMBRE,
									  "depuis": now_epoch()}
	noter(imp, f"{proprietes.nom_personnage(character)} rejoint la guilde.", genre="guilde")
	return True, ""


def quitter_guilde(character: dict, imp: dict) -> tuple[bool, str]:
	g = guilde_de(imp)
	titre = titre_de(character, imp)
	if not titre:
		return False, "Vous n'en êtes pas."
	if titre == MAITRE:
		return False, "Le maître ne quitte pas sa guilde."
	if any(e.get("par") == character.get("_id") for e in g.get("expeditions") or []):
		return False, "Vos compagnons sont encore en mission."
	g["membres"].pop(character["_id"], None)
	noter(imp, f"{proprietes.nom_personnage(character)} quitte la guilde.", genre="guilde")
	return True, ""


def acces_tableau_guilde(character: dict, lieu_doc: dict, get_doc_fn) -> tuple[bool, str]:
	"""Le tableau de recrues de la maison de guilde : réservé à ses membres (la carte
	d'aventurier d'une cité n'y vaut rien, et n'y est pas exigée)."""
	imp = get_doc_fn((lieu_doc or {}).get("colonie") or "") or {}
	if "recrutement" not in fonctions(imp, regles(get_doc_fn)):
		return False, "La guilde ne recrute pas encore."
	if not titre_de(character, imp):
		return False, "Le tableau est réservé aux membres de la guilde."
	return True, ""


def mission_def(reg: dict, mid) -> dict | None:
	return _par_id(reg.get("missions"), mid)


def missions_ouvertes(imp: dict, reg: dict) -> list:
	ouvertes = fonctions(imp, reg)
	return [m for m in reg.get("missions") or [] if m.get("fonction") in ouvertes]


def puissance(compagnons: list) -> int:
	"""Somme des niveaux (+1 chacun) des compagnons envoyés."""
	from models.character_stats import compute_character_level
	return sum(compute_character_level(_int(c.get("xp_total"))) + 1 for c in compagnons)


def chance_reussite(imp: dict, reg: dict, employes: list, mission: dict, compagnons: list) -> float:
	diff = max(1, _int(mission.get("difficulte"), 1))
	p = 0.5 + (puissance(compagnons) - diff) / (2 * diff)
	if "specialistes" in fonctions(imp, reg) and any(e.get("metier") == "maitre_d_armes" for e in au_poste(imp, reg, employes)):
		p += _num((reg.get("guilde_reglages") or {}).get("bonus_maitre_d_armes"))
	return round(max(0.1, min(0.95, p)), 3)


def peut_envoyer(character: dict, imp: dict, reg: dict, mission: dict | None, compagnons: list) -> tuple[bool, str]:
	from utils import mercenaires
	if not titre_de(character, imp):
		return False, "Seuls les membres de la guilde y prennent des missions."
	if not mission or mission not in missions_ouvertes(imp, reg):
		return False, "Cette mission n'est pas ouverte."
	if not compagnons:
		return False, "Choisissez au moins un compagnon."
	for c in compagnons:
		if c.get("statut") != "embauche" or c.get("embauche_par") != character.get("_id") \
				or c.get("_id") not in (character.get("groupe") or []):
			return False, "Ce compagnon n'est pas dans votre groupe."
		if mercenaires.est_clone(c):
			return False, "Un compagnon-joueur ne part pas en mission sans son joueur."
	return True, ""


def envoyer(character: dict, imp: dict, reg: dict, employes: list, mission: dict, compagnons: list,
			now: int | None = None) -> dict:
	"""Le groupe part : les compagnons quittent le groupe du membre (`en_mission`) et
	reviennent à `retour` ; l'issue est tirée à l'accueil (résolue au passage, § 9)."""
	now = now_epoch() if now is None else now
	exp = {"id": f"x_{uuid.uuid4().hex[:8]}", "par": character["_id"], "par_nom": proprietes.nom_personnage(character),
		   "mission": mission["id"], "compagnons": [c["_id"] for c in compagnons], "depart": now,
		   "retour": now + _int(mission.get("duree_s"), 3600),
		   "chance": chance_reussite(imp, reg, employes, mission, compagnons)}
	guilde_de(imp).setdefault("expeditions", []).append(exp)
	ids = set(exp["compagnons"])
	character["groupe"] = [g for g in character.get("groupe") or [] if g not in ids]
	for c in compagnons:
		c["en_mission"] = {"implantation": imp["_id"], "expedition": exp["id"]}
		c.pop("auras_recues", None)
	noter(imp, f"{exp['par_nom']} envoie {len(compagnons)} compagnon(s) : {mission.get('label', '')}.", now, genre="guilde")
	return exp


def accueillir(character: dict, imp: dict, reg: dict, employes: list, exp_id, compagnons: list,
			   now: int | None = None, rand=random, places_libres: int = 99) -> tuple[bool, str, dict]:
	"""Le groupe revenu rejoint son membre : issue tirée, récompense versée au membre moins la
	commission de la guilde (caisse du lieu), XP aux compagnons ; un échec les ramène blessés.
	`places_libres` : places du groupe (un compagnon de la compagnie n'en prend pas)."""
	from utils.characters import grant_xp
	now = now_epoch() if now is None else now
	g = guilde_de(imp) or {}
	exp = next((e for e in g.get("expeditions") or [] if e.get("id") == exp_id), None)
	if not exp or exp.get("par") != character.get("_id"):
		return False, "Cette expédition n'est pas la vôtre.", {}
	if now < _int(exp.get("retour")):
		return False, "Le groupe n'est pas encore revenu.", {}
	besoin = sum(1 for c in compagnons if not c.get("permanent"))
	if besoin > places_libres:
		return False, "Votre groupe est complet : faites-leur de la place.", {}
	mission = mission_def(reg, exp.get("mission")) or {}
	conf = reg.get("guilde_reglages") or {}
	reussie = rand.random() < _num(exp.get("chance"), 0.5)
	issue = {"reussie": reussie, "gain": 0, "commission": 0, "xp": 0, "mission": mission.get("label", "")}
	if reussie:
		brut = _int(mission.get("recompense_cuivre"))
		issue["commission"] = int(brut * _num(conf.get("commission")))
		issue["gain"] = brut - issue["commission"]
		imp["caisse_cuivre"] = _int(imp.get("caisse_cuivre")) + issue["commission"]
		xp = _int(mission.get("xp"))
		if "specialistes" in fonctions(imp, reg) and any(e.get("metier") == "archiviste" for e in au_poste(imp, reg, employes)):
			xp = int(xp * (1 + _num(conf.get("bonus_archiviste"))))
		issue["xp"] = xp
		for c in compagnons:
			grant_xp(c, xp)
		imp["expeditions_reussies"] = _int(imp.get("expeditions_reussies")) + 1
	else:
		for c in compagnons:
			c["currentPV"] = 1
	groupe = character.setdefault("groupe", [])
	for c in compagnons:
		c.pop("en_mission", None)
		if c["_id"] not in groupe:
			groupe.append(c["_id"])
	g["expeditions"] = [e for e in g["expeditions"] if e.get("id") != exp_id]
	noter(imp, f"Retour de mission ({issue['mission']}) : {'réussite' if reussie else 'échec'}.", now, genre="guilde")
	return True, "", issue


def coffre_guilde_kg(imp: dict, reg: dict) -> float:
	return _num((reg.get("guilde_reglages") or {}).get("coffre_kg"), 500)


def peut_retirer_coffre_guilde(character: dict, imp: dict) -> bool:
	"""Le matériel commun : chaque membre y dépose ; le maître et les membres fondateurs en retirent."""
	return titre_de(character, imp) in (MAITRE, MEMBRE_FONDATEUR)


def bonus_defense_guilde(imp: dict, reg: dict) -> float:
	return _num((reg.get("guilde_reglages") or {}).get("defense")) if "defense" in fonctions(imp, reg) else 0.0


def facteur_attraction(imp: dict, reg: dict) -> float:
	return _num((reg.get("guilde_reglages") or {}).get("attraction"), 1) if "attraction" in fonctions(imp, reg) else 1.0


def vue_guilde(character: dict, imp: dict, reg: dict, employes: list, compagnons_dispo: list,
			   now: int | None = None) -> dict:
	now = now_epoch() if now is None else now
	g = guilde_de(imp)
	suivant = echelon_suivant(imp, reg)
	# L'échelon suivant n'est présenté que si le palier COURANT l'ouvre (comme le catalogue).
	if suivant and not palier_atteint(reg, imp.get("palier"), suivant.get("palier")):
		suivant = None
	ok, refus, _c = peut_ouvrir_echelon(imp, reg)
	base = {"existe": bool(g), "suivant": ({"id": suivant["id"], "label": suivant.get("label"),
											"prix": _int(suivant.get("prix_cuivre")),
											"palier": (palier_def(reg, suivant.get("palier")) or {}).get("label"),
											"refus": refus} if suivant else None)}
	if not g:
		return base
	from utils.characters import resolve_item_ref
	titre = titre_de(character, imp)
	base.update({
		"nom": g.get("nom"), "echelon": next((e.get("label") for e in echelons(reg) if e.get("id") == g["echelon"]), ""),
		"fonctions": sorted(fonctions(imp, reg)), "titre": titre,
		"membres": [{"nom": m.get("nom"), "titre": m.get("titre")} for m in g.get("membres", {}).values()],
		"missions": [{"id": m["id"], "label": m.get("label"), "duree_s": _int(m.get("duree_s")),
					  "difficulte": _int(m.get("difficulte")), "recompense": _int(m.get("recompense_cuivre"))}
					 for m in missions_ouvertes(imp, reg)] if titre else [],
		"compagnons": [{"id": c["_id"], "nom": proprietes.nom_personnage(c),
						"niveau": puissance([c]) - 1} for c in compagnons_dispo] if titre else [],
		"expeditions": [{"id": e["id"], "mission": (mission_def(reg, e.get("mission")) or {}).get("label", ""),
						 "par": e.get("par_nom"), "retour": _int(e.get("retour")), "revenue": now >= _int(e.get("retour")),
						 "chance": e.get("chance"), "mienne": e.get("par") == character.get("_id")}
						for e in g.get("expeditions") or []],
		"coffre": ([{"index": i, "nom": (resolve_item_ref(r) or {}).get("nom", ""), "icon": (resolve_item_ref(r) or {}).get("icon", "")}
					for i, r in enumerate(g.get("coffre") or [])] if titre and "coffre" in fonctions(imp, reg) else None),
		"peut_retirer": peut_retirer_coffre_guilde(character, imp),
	})
	return base


# ── Combats joués : défense du lieu et tanière (§ 6) ─────────────────────────────────
DEFENSE = "defense"
TANIERE = "taniere"


def attaque_presente(imp: dict, reg: dict, site: dict, employes: list, now: int | None = None, rand=random) -> bool:
	"""Le fondateur ou un associé est là : au plus un tirage par passe écoulée depuis le
	précédent, à la probabilité d'attaque du palier. Une attaque tirée ATTEND sa réponse
	(`attaque_en_cours`) — combat joué — ou se résout seule après `delai_defense_s`. True si
	elle vient d'être tirée."""
	now = now_epoch() if now is None else now
	conf = reg.get("menace") or {}
	pas = max(60, _int((reg.get("temps") or {}).get("passe_s"), 3600))
	menace = imp.get("menace") or {}
	if imp.get("attaque_en_cours") or _int(menace.get("etape")) < 2 or not menace.get("espece"):
		return False
	if now - _int(imp.get("presence_at")) < pas:
		return False
	imp["presence_at"] = now
	danger = danger_relatif(site, reg)
	proba = _num((conf.get("attaque_proba") or {}).get(imp.get("palier"))) * (1 + danger / 3)
	if not _du_role(imp, reg, employes, "gardes"):
		proba *= _num(conf.get("nuit_sans_garde"), 1)
	if rand.random() >= proba:
		return False
	imp["attaque_en_cours"] = {"at": now, "espece": menace["espece"]}
	noter(imp, "Le lieu est attaqué !", now, genre="attaque")
	return True


def nb_adversaires(imp: dict, reg: dict, genre: str) -> int:
	conf = reg.get("menace") or {}
	base = _int(conf.get("assaillants_base" if genre == DEFENSE else "taniere_meute"), 2)
	return base + rang_palier(reg, imp.get("palier"))


def peut_vider_taniere(imp: dict, role: str) -> tuple[bool, str]:
	"""« Pacifier » (§ 10) : fondateur ou associé, une fois la tanière localisée (étape 4)."""
	if role not in (FONDATEUR, ASSOCIE):
		return False, "Il faut être fondateur ou associé."
	menace = imp.get("menace") or {}
	if _int(menace.get("etape")) < 4 or not menace.get("espece"):
		return False, "La tanière n'est pas encore localisée."
	return True, ""


def garde_combattant(employe: dict, reg: dict) -> dict:
	"""Un garde nommé sous la forme d'un personnage de combat (`build_joueur_snapshot`) :
	nom, visage et Lignée du PNJ, caractéristiques et équipement standards (`garde_combattant`)."""
	conf = reg.get("garde_combattant") or {}
	voc = conf.get("voc", "guerrier")
	return {"_id": employe.get("_id"), "type": "employe", "prenom": employe.get("prenom", ""),
			"nom": employe.get("nom", ""), "race": employe.get("race", ""), "sex": employe.get("sex", ""),
			"image": employe.get("portrait", ""), "voc": voc, "vocations_niveaux": {voc: _int(conf.get("niveau"), 1)},
			"caracteristiques_current": dict(conf.get("caracts") or {}), "currentPV": 10 ** 6, "currentPM": 0,
			"slots": dict(conf.get("slots") or {}), "inventaire": [], "effets_actifs": []}


def gardes_au_poste(imp: dict, reg: dict, employes: list) -> list:
	return _du_role(imp, reg, employes, "gardes")


def placer_assaillants(combat_doc: dict, lieu_doc: dict) -> None:
	"""Les attaquants partent des ENTRÉES (§ 12.6) : chaque monstre d'une case est reposé au
	plus près d'une entrée, en tournant de l'une à l'autre. Un grand jeton garde sa case."""
	entrees = entrees_de(lieu_doc)
	if not entrees:
		return
	prises = {(a["pos"]["x"], a["pos"]["y"]) for a in combat_doc.get("joueurs", []) + combat_doc.get("monstres", [])
			  if a.get("pos")}
	for i, m in enumerate(combat_doc.get("monstres") or []):
		if (m.get("jeton") or {}).get("largeur", 1) != 1 or (m.get("jeton") or {}).get("profondeur", 1) != 1:
			continue
		ancienne = (m["pos"]["x"], m["pos"]["y"]) if m.get("pos") else None
		case = case_libre_proche(lieu_doc, entrees[i % len(entrees)], prises - {ancienne})
		if case:
			prises.discard(ancienne)
			prises.add(tuple(case))
			m["pos"] = {"x": case[0], "y": case[1]}


def issue_combat(imp: dict, reg: dict, info: dict, status: str, gardes_morts: list, employes: list,
				 combat_id, now: int | None = None, rand=random) -> list | None:
	"""Applique l'issue d'un combat joué sur l'implantation. Idempotent (`combats_traites`) :
	None si déjà appliqué. Rend les docs PNJ touchés (gardes tombés, morts pour de bon).
	- défense gagnée : attaque repoussée ; perdue ou fuie : pertes comme en l'absence, sans
	  que la sécurité ne retienne rien ;
	- tanière vidée : la menace se tait (`nettoyee_at`), une expédition réussie de plus."""
	now = now_epoch() if now is None else now
	traites = imp.setdefault("combats_traites", [])
	if combat_id in traites:
		return None
	traites.append(combat_id)
	del traites[:-20]
	bilan = {"evenements": [], "employes_touches": []}
	for gid in gardes_morts or []:
		e = next((x for x in employes if x.get("_id") == gid), None)
		if e is None:
			continue
		employes.remove(e)
		e["statut"] = EMPLOYE_MORT
		imp["employes"] = [x for x in imp.get("employes") or [] if x != gid]
		imp.setdefault("morts", []).append(now)
		bilan["employes_touches"].append(e)
		bilan["evenements"].append(f"{proprietes.nom_personnage(e)} est tombé en défendant le lieu.")
	if info.get("genre") == DEFENSE:
		imp.pop("attaque_en_cours", None)
		if status == "victoire":
			imp.setdefault("attaques", []).append({"at": now, "repoussee": True})
			bilan["evenements"].append("L'attaque a été repoussée.")
		else:
			_attaque(imp, reg, employes, now, rand, bilan, {"valeur": -1})
	elif info.get("genre") == TANIERE and status == "victoire":
		menace = imp.setdefault("menace", {})
		menace.update(etape=0, nettoyee_at=now)
		imp["expeditions_reussies"] = _int(imp.get("expeditions_reussies")) + 1
		bilan["evenements"].append("La tanière est vidée : la contrée respire.")
	for texte in bilan["evenements"]:
		noter(imp, texte, now, genre="attaque")
	return bilan["employes_touches"]


# ── Vues (§ 10, § 12.7) ──────────────────────────────────────────────────────────────

def vue(imp: dict, reg: dict, role: str, site: dict, employes: list, cat_proprietes: dict | None = None,
		now: int | None = None, disponibles=()) -> dict:
	"""Ce que le panneau montre. Le VISITEUR (et le soutien) lit le site en MOTS, les besoins
	et les dons ; le détail chiffré est au fondateur — et à l'associé, qui contribue."""
	now = now_epoch() if now is None else now
	secu = securite(imp, reg, site, employes)
	mor = moral(imp, reg, site, employes, now, secu)
	pdef = palier_def(reg, imp.get("palier")) or {}
	menace_mots = (reg.get("menace") or {}).get("mots") or {}
	labels = reg.get("stocks_labels") or {}
	base = {
		"id": imp.get("_id"), "label": imp.get("label"), "role": role,
		"fondateur_nom": imp.get("fondateur_nom"),
		"palier": {"id": pdef.get("id"), "label": pdef.get("label"), "ouvre": pdef.get("ouvre") or [],
				   "menace": pdef.get("menace")},
		"securite": {"mot": secu["mot"]}, "moral": {"mot": mor["mot"]},
		"feu": imp.get("feu"),
		"site": {axe: {"mots": bloc.get("mots", "")} for axe, bloc in (site or {}).items()},
		"besoins": besoins(imp, reg, employes),
		"stocks_ouverts": [{"stock": s, "label": labels.get(s, s)} for s in reg.get("stocks") or []],
		"places_associes": max(0, places_associes(imp, reg) - len(imp.get("associes") or [])),
		"demande_en_attente": False,
		"attaque_en_cours": bool(imp.get("attaque_en_cours")),
		# Déclin visible avant la ruine (la présence d'un gérant ou d'un soutien le remet à zéro).
		"abandon": etat_abandon(imp, reg, now) == ABANDON_DELAISSEE,
		"sous_lieux": [{"label": (batiment_def(reg, b.get("type")) or {}).get("label", ""),
						"metier": libelle_metier(b.get("categorie")), "pos": b.get("pos"),
						"ouvert": not b.get("endommage") and (
							bool((batiment_def(reg, b.get("type")) or {}).get("comme_en_ville")
								 or (batiment_def(reg, b.get("type")) or {}).get("sans_tenancier"))
							or bool(tenancier(imp, reg, employes, b["id"])))}
					   for b in imp.get("batiments") or [] if b.get("lieu")],
	}
	if role not in (FONDATEUR, ASSOCIE):
		return base
	capacite = stockage(imp, reg)
	soldes = bilan_jour(imp, reg, site, employes)
	par_poste = {}
	for e in employes or []:
		par_poste.setdefault(e.get("poste"), []).append(e)
	base.update({
		"securite": secu, "moral": mor,
		"site": site,
		"stocks": [{"stock": s, "label": labels.get(s, s), "quantite": round(_num((imp.get("stocks") or {}).get(s)), 1),
					"capacite": capacite, "seuil": round(seuils_stocks(imp, reg, employes).get(s, 0), 1),
					"par_jour": round(soldes.get(s, 0.0), 1),
					"jours": autonomie_jours(_num((imp.get("stocks") or {}).get(s)), soldes.get(s, 0.0))}
				   for s in reg.get("stocks") or []],
		"population": _int(imp.get("population")), "nommes": len(employes or []),
		"logements": logements(imp, reg), "souffrants": _int(imp.get("souffrants")),
		"batiments": [{
			"id": b["id"], "type": b.get("type"), "pos": b.get("pos"), "endommage": bool(b.get("endommage")),
			"label": (batiment_def(reg, b.get("type")) or {}).get("label", "")
			+ (f" — {libelle_metier(b['categorie'])}" if b.get("categorie") and _choisit_metier(batiment_def(reg, b.get("type")) or {}) else ""),
			"nature": (batiment_def(reg, b.get("type")) or {}).get("nature"),
			# Regroupement de l'onglet Bâtiments (accordéon) : le type, et pour une boutique la famille du métier.
			"groupe": (batiment_def(reg, b.get("type")) or {}).get("label", ""),
			"famille": famille_metier(b.get("categorie") or (batiment_def(reg, b.get("type")) or {}).get("categorie"))
			if (batiment_def(reg, b.get("type")) or {}).get("nature") == SOUS_LIEU else None,
			"icone": (batiment_def(reg, b.get("type")) or {}).get("icone", ""),
			"postes": [{"metier": m, "label": (metier_def(reg, cat_proprietes, m) or {}).get("label", m), "places": n,
						"tenus": [{"id": e["_id"], "nom": proprietes.nom_personnage(e),
								   "vend": vente_autorisee(e) if ((next((m2 for m2 in reg.get("metiers_def") or [] if m2.get("id") == e.get("metier")), {}) .get("produit") or {}).get("items")) else None}
								  for e in par_poste.get(b["id"], []) if e.get("metier") == m]}
					   for bid, m, n in postes(imp, reg) if bid == b["id"]],
		} for b in imp.get("batiments") or []],
		"catalogue": catalogue_achats(imp, reg, disponibles),
		"fortifications": [{
			"id": f.get("id"), "label": f.get("label"), "prix": _int(f.get("prix_cuivre")),
			"bois": _int(f.get("bois")), "materiaux": _int(f.get("materiaux")), "defense": _num(f.get("defense")),
			"en_place": f.get("id") in (imp.get("fortifications") or []),
			"requis_pour": (palier_def(reg, f.get("requis_pour")) or {}).get("label"),
			"refus": "" if f.get("id") in (imp.get("fortifications") or [])
			else peut_ouvrir_chantier({**imp, "chantier": None}, reg, employes, CHANTIER_FORTIFICATION, f.get("id"))[1],
		} for f in reg.get("fortifications") or []
			# Seules les défenses que le palier COURANT ouvre (comme `catalogue_achats`) ;
			# une défense déjà en place reste listée.
			if f.get("id") in (imp.get("fortifications") or [])
			or palier_atteint(reg, imp.get("palier"), f.get("palier_min"))],
		"chantier":({**imp["chantier"], "reste": reste_chantier(imp)} if imp.get("chantier") else None),
		"palier_suivant": conditions_palier(imp, reg, employes),
		"menace": {"etape": _int((imp.get("menace") or {}).get("etape")),
				   "mot": menace_mots.get(str(_int((imp.get("menace") or {}).get("etape"))), ""),
				   "taniere": peut_vider_taniere(imp, role)[0]},
		"associes": [{"id": a.get("id"), "nom": a.get("nom"), "apports": a.get("apports") or {}}
					 for a in imp.get("associes") or []],
		"negoce": {"negociant": bool(negociant_de(imp, reg, employes)), "caisse": _int(imp.get("caisse_cuivre")),
				   "caisse_max": caisse_max(imp, reg, employes),
				   "journal": list(imp.get("echanges_journal") or [])[:10]},
		"approvisionnement": {
			"intendant": bool(_du_role(imp, reg, employes, "intendants")),
			"charretier": any(e.get("metier") in ((reg.get("approvisionnement") or {}).get("metiers_charretier") or [])
							  for e in au_poste(imp, reg, employes)),
			"metiers": {s: round(v, 1) for s, v in production_metiers_jour(imp, reg, site, employes).items()},
			"autonome": {s: round(v, 1) for s, v in production_autonome(imp, reg, site, employes).items()},
			"consignes": [{"stock": s, "label": labels.get(s, s), **consigne(imp, reg, s)} for s in reg.get("stocks") or []],
			"livraisons": [{"stock": l.get("stock"), "label": labels.get(l.get("stock"), l.get("stock")),
							"unites": l.get("unites"), "cite": l.get("cite"), "arrivee": _int(l.get("arrivee"))}
						   for l in imp.get("livraisons") or []],
		},
	})
	if role == FONDATEUR:
		base.update({
			"journal": list(reversed(imp.get("journal") or [])),
			"demandes": list(imp.get("demandes") or []),
			"soutiens": [{"nom": s.get("nom"), "dons": s.get("dons") or {}} for s in (imp.get("soutiens") or {}).values()],
		})
	return base
