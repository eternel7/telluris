#!/usr/bin/env python
# dev/gen_durcissement_hekla.py
# Durcit l'Enfer de l'Hekla (Auteur, 09/12) : il était trop facile pour un personnage de rang A.
#
# Mesure au simulateur de duel (`utils/simulateur`, Zora Scarmouche, assassin 8 : Ag 87 en combat,
# esquive 29, 7 actions, attaque sournoise ×2) : avant, 99 à 100 % de victoires contre chaque boss
# et chaque gardien, en 2 tours. Le seuil de toucher d'un monstre (`50 + CC − Ag − esquive`)
# restait au plancher de 5 % ; seuls l'Agilité (esquive face à elle) et la Résistance (PV) du
# monstre bougeaient le résultat — le grade, l'armure et les capacités, seuls, n'y faisaient rien.
#
# Ce que pose le lot (tables FIGÉES, calibrées au simulateur, jamais recalculées) :
#   • BOSS (onze espèces uniques des donjons `combat_*` de l'Hekla) : Ag/R/F relevés selon le
#     cercle, `armure_naturelle`, une compétence ACTIVE de plus, une compétence d'AFFAIBLISSEMENT
#     neuve tirée de son mythe (`COMPETENCES`), et pour ceux de forme anthrope un KIT (`items`, tag
#     `humanoide`) lu par `combat.roll_monster_equipment`, dont une pièce SIGNATURE très rare
#     (`OBJETS`, copiée d'un item de base) ; Plutus et Géryon, bêtes sans kit : +2 d'armure
#     (`gen_armure_naturelle.EXCEPTIONS`) ; niveau du donjon 5–6
#     (Héros/Seigneur) et ESCORTE dans la `composition` de la salle ;
#   • GARDIENS de zone (`combat_arrivee` des lieux de l'Hekla) : grades Héros ×2 / Seigneur ×1,
#     un comparse de plus ; les espèces PROPRES à l'Hekla sont relevées sur place, les espèces
#     partagées avec le reste du monde (goule, harpie…) sont remplacées par une VARIANTE
#     infernale neuve — le reste du monde ne change pas.
#
# Calibrage (duel seul, Zora à pleine forme, le banc jouant les affaiblissements) : boss de 43 à
# 60 % de victoires pour Zora, Furies 86 à 91 % chacune (elles viennent à trois) ; gardiens ~80 %
# (leurs comparses s'y ajoutent). L'escorte n'est pas mesurée : le simulateur ne joue que des duels.
#
# Idempotent : valeurs ABSOLUES, chaque doc relu au dump le plus récent, seuls les champs du lot
# réécrits ; un doc déjà conforme n'est pas réémis. Refuse TOUT le lot sur une anomalie (espèce
# ou lieu absent, kit invalide, `_id` de variante pris par une autre espèce).
# Les kits des boss et des variantes anthropes sont aussi déclarés à
# `dev/gen_equipement_humanoides.py` (table EXHAUSTIVE des humanoïdes), qui les importe d'ici.
#
# Usage : python dev/gen_durcissement_hekla.py [--dump chemin]
# Sortie : jsons/durcissement_hekla_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))
from objets_uniques_table import retoucher  # noqa: E402 — chiffres du 24/12/2026
SORTIE = "jsons/durcissement_hekla_a_importer.json"

TAG_HUMANOIDE = "humanoide"
GRADES_GARDIENS = {"profil:heros": 2, "profil:seigneur": 1}

# ⚠️ ADOUCI (Auteur, 09/12, au soir) : chaque Ag/R/F ramené À MI-CHEMIN entre la valeur
# d'avant (dump du 09/12 20:31 ; pour une variante, son espèce source) et le premier
# calibrage — « je n'arrive plus du tout à les toucher ». Banc de duel contre l'assassin de
# rang A : victoires 13 % au premier calibrage, ~67 % une fois adouci (gardiens 85-100 %,
# boss ~50-70 %).
# ── BOSS ──────────────────────────────────────────────────────────────────────────────────────
# slug → Ag/R/F ABSOLUS, compétences AJOUTÉES, kit (None = corps de bête,
# pas d'équipement), niveaux du donjon, escorte ajoutée à la composition de la salle.
BOSS = {
	# Le nocher : sa gaffe, une rame en guise de massue, la maille sous la robe sombre.
	"charon": {
		"attr": {"Ag": (62, 76), "R": (88, 108), "F": (66, 86)},
		"competences": ["competence:monstre_lamentation", "competence:monstre_yeux_de_braise"],
		"items": ["Fauchard_crochet", "Rame_du_nocher", "Cotte_de_mailles", "Camail_de_mailles",
				  "Capuche_noire", "Gants_peau_noire"],
		"niveau": (5, 5), "escorte": {"espece:demon_mineur": 2},
	},
	# Le juge : sceptre et masse, écailles comme sa queue, qui frappe aussi (dard caudal).
	"minos": {
		"attr": {"Ag": (58, 74), "R": (88, 108), "F": (70, 90)},
		"competences": ["competence:monstre_dard_caudal", "competence:monstre_sentence_de_minos"],
		"items": ["Sceptre_du_juge_des_ames", "Masse_cannelee_perse", "Armure_d_ecailles", "Grand_heaume",
				  "Gantelets_de_plates"],
		"niveau": (5, 5), "escorte": {"espece:demon_servant": 2},
	},
	# Le glouton : lent, épais, il mord pour se nourrir ; la masse de PV compense l'Agilité.
	"ciacco": {
		"attr": {"Ag": (44, 54), "R": (114, 138), "F": (74, 94)},
		"competences": ["competence:monstre_morsure_vampirique", "competence:monstre_pluie_maudite"],
		"items": ["Massue", "Fleau_du_glouton", "Cuirasse_cuir_noir", "Epaulieres_d_os", "Bracelets_os"],
		"niveau": (5, 5), "escorte": {"espece:goule_de_la_fange": 3},
	},
	# Le démon-loup : corps de bête, il ameute les louves de l'entrepôt.
	"plutus": {
		"attr": {"Ag": (58, 74), "R": (93, 113), "F": (79, 104)},
		"competences": ["competence:monstre_hurlement_de_meute", "competence:monstre_clameur_de_plutus"],
		"items": None,
		"niveau": (5, 6), "escorte": {"espece:louve_maigre": 2},
	},
	# Le passeur du Styx, « le brûlant » : trident et vouge de batelier, écailles et maille.
	"phlegyas": {
		"attr": {"Ag": (56, 72), "R": (95, 115), "F": (83, 108)},
		"competences": ["competence:monstre_embrasement", "competence:monstre_colere_du_styx"],
		"items": ["Trident_du_Styx", "Guisarme_vouge", "Armure_d_ecailles", "Heaume_de_fer",
				  "Mantelet_de_mailles", "Gantelets_de_plates"],
		"niveau": (5, 6), "escorte": {"espece:demon_guerrier_du_styx": 2},
	},
	# Les trois Furies viennent ensemble : le trio EST l'escorte. Fouets du poète latin ;
	# épaules laissées aux ailes.
	"furie_tisiphone": {
		"attr": {"Ag": (54, 68), "R": (85, 105), "F": (77, 97)},
		"competences": ["competence:monstre_lamentation", "competence:monstre_ceinture_d_hydres"],
		"items": ["Fouet_aux_serpents_de_Tisiphone", "Chaine_de_combat", "Cuirasse_cuir_noir", "Gants_fins_noirs", "Bottes_noires"],
		"niveau": (6, 6), "escorte": {},
	},
	"furie_megere": {
		"attr": {"Ag": (56, 71), "R": (77, 97), "F": (55, 70)},
		"competences": ["competence:monstre_toucher_spectral", "competence:monstre_appel_de_meduse"],
		"items": ["Sceptre_os", "Fouet_de_Megere", "Cuirasse_cuir_noir", "Capuche_noire", "Gants_peau_noire"],
		"niveau": (6, 6), "escorte": {},
	},
	"furie_alecto": {
		"attr": {"Ag": (69, 89), "R": (86, 106), "F": (67, 87)},
		"competences": ["competence:monstre_souffle_de_feu", "competence:monstre_fureur_sans_repos"],
		"items": ["Fouet_d_Alecto", "Kestros", "Cuirasse_cuir_noir", "Gants_fins_noirs", "Bottes_noires"],
		"niveau": (6, 6), "escorte": {},
	},
	# Le monstre de la fraude : hybride, aucun équipement ; il a déjà dard, venin et charme.
	"geryon": {
		"attr": {"Ag": (57, 72), "R": (93, 118), "F": (86, 111)},
		"competences": ["competence:monstre_visage_d_homme_juste"],
		"items": None,
		"niveau": (6, 6), "escorte": {"espece:centaure_du_phlegethon": 3},
	},
	# « Mauvaise queue » : le croc des Malebranche, et la queue qui pique.
	"malacoda": {
		"attr": {"Ag": (57, 72), "R": (83, 103), "F": (76, 96)},
		"competences": ["competence:monstre_dard_caudal", "competence:monstre_pont_rompu"],
		"items": ["Croc_des_Malebranche", "Glaive_guisarme", "Cuirasse_cuir_noir", "Heaume_de_fer",
				  "Gantelets_de_plates"],
		"niveau": (6, 6), "escorte": {"espece:malebranche_de_la_poix": 4},
	},
	# Le géant que les chaînes ne retiennent pas : gourdins de géant, fourrures et os.
	"antee": {
		"attr": {"Ag": (38, 52), "R": (104, 134), "F": (96, 126)},
		"competences": ["competence:monstre_hurlement_terrifiant", "competence:monstre_etreinte_d_antee"],
		"items": ["Kanabo", "Morgenstern", "Braies_fourrure", "Harnais_d_ossements", "Bracelets_de_terre_d_Antee"],
		"niveau": (6, 6), "escorte": {"espece:geant_ou_titan": 1},
	},
}

# ── GARDIENS PROPRES À L'HEKLA (relevés sur place) ───────────────────────────────────────────
# slug → Ag/R/F ABSOLUS, compétences AJOUTÉES.
GARDIENS_EN_PLACE = {
	"louve_maigre": {"attr": {"Ag": (66, 80), "R": (76, 91), "F": (60, 80)}, "competences": []},
	# Félin léger : trop peu de Force pour inquiéter, il lui faut la morsure.
	"lonza": {"attr": {"Ag": (74, 94), "R": (63, 78), "F": (58, 74)},
			  "competences": ["competence:monstre_morsure_vampirique"]},
	"lion_des_enfers": {"attr": {"Ag": (58, 72), "R": (86, 106), "F": (74, 94)}, "competences": []},
	"ange_dechu": {"attr": {"Ag": (54, 68), "R": (78, 98), "F": (59, 79)}, "competences": []},
	"chienne_noire": {"attr": {"Ag": (75, 90), "R": (68, 82), "F": (48, 62)}, "competences": []},
}

# ── VARIANTES INFERNALES (espèces partagées avec le reste du monde) ──────────────────────────
# Doc neuf copié de la source (tags, IA, compétences, image, kit), nom et description propres,
# accord de `gen_genres_especes`, Ag/R/F ABSOLUS, compétences AJOUTÉES à celles de la source. Sa dépouille est le « Restes de … » générique du combat (aucune carcasse).
VARIANTES = {
	"goule_de_la_fange": {
		"source": "goule", "attr": {"Ag": (55, 75), "R": (70, 85), "F": (55, 70)},
		"competences": ["competence:monstre_morsure_vampirique", "competence:monstre_toucher_petrifiant"],
		"nom": "Goule de la fange",
		"description": (
			"Elles rampent dans la boue froide du troisième cercle, sous une pluie qui ne cesse "
			"jamais, et se disputent ce qui tombe des tables de la salle du festin. La fange leur "
			"colle aux griffes jusqu'aux coudes. Le poète florentin ne vit là que des ombres "
			"couchées dans l'ordure, que la pluie battait ; il ne dit pas ce qui les mangeait."),
	},
	"harpie_des_suicides": {
		"source": "harpie", "attr": {"Ag": (54, 78), "R": (48, 63), "F": (29, 44)},
		"competences": [],
		"nom": "Harpie de la forêt des suicidés",
		"description": (
			"Elles nichent dans les arbres noirs du septième cercle et en arrachent les feuilles ; "
			"de chaque déchirure de l'écorce suinte un filet sombre, et monte une plainte. Le poète "
			"florentin les vit ainsi : larges ailes, cou et visage de femme, pieds griffus, ventre "
			"de plumes, perchées en criant sur les branches."),
	},
	"malebranche_de_la_poix": {
		"source": "malebranche", "attr": {"Ag": (68, 83), "R": (74, 90), "F": (56, 72)},
		"competences": [],
		"nom": "Malebranche de la poix",
		"description": (
			"Une Griffe mauvaise de la bande de Malacoda, la peau luisante de poix séchée. Au bord "
			"de la fosse bouillante, elle guette le dos qui affleure, harpon levé, et ricane avant "
			"de frapper. Ses compagnes répondent au même ricanement, d'une rive à l'autre."),
	},
	"serpent_de_la_fosse": {
		"source": "serpent_geant", "attr": {"Ag": (50, 70), "R": (82, 112), "F": (58, 88)},
		"competences": [],
		"nom": "Serpent de la fosse",
		"description": (
			"Un des serpents du septième fossé, où le poète florentin vit des voleurs mordus "
			"tomber en cendre puis se relever, entiers, pour être mordus encore. Ses écailles "
			"portent des marques pareilles à des lettres que personne ne sait lire."),
	},
	"demon_guerrier_du_styx": {
		"source": "demon_guerrier", "attr": {"Ag": (62, 82), "R": (71, 96), "F": (59, 84)},
		"competences": [],
		"nom": "Démon guerrier du Styx",
		"description": (
			"Un des gardes des passerelles jetées sur le marais du Styx, vers les murs de Dité. "
			"La vapeur du marais a piqué sa cuirasse d'une rouille noire. Il se tient au milieu "
			"des planches, et les planches ne bougent pas sous lui."),
	},
	"centaure_du_phlegethon": {
		"source": "centaure", "attr": {"Ag": (55, 75), "R": (80, 100), "F": (50, 75)},
		"competences": [],
		"nom": "Centaure du Phlégéthon",
		"description": (
			"Les centaures courent par milliers sur la rive du Phlégéthon, le fleuve de sang qui "
			"bout, et tirent sur qui s'en élève plus que sa faute ne le permet. Le poète florentin "
			"les vit sous la conduite de Chiron, qui écartait sa barbe du bout d'une flèche pour "
			"parler."),
	},
}

# ── COMPÉTENCES D'AFFAIBLISSEMENT DES BOSS (Auteur, 09/12 : « gros debuffs ») ────────────────
# Une par boss, tirée de son mythe. Quatre familles : malus d'Agilité au jet MAGIQUE, drain de PM
# (`degats_pm` + régén de PM négative), malus de Force / Volonté, ÉTAT DE TOUR (boss seuls : le
# joueur perd son tour, `combat._tour_perdu_joueur` ; `duree` ≥ 2, la pose du round étant épargnée).
# slug (sans `competence:monstre_`) → champs du doc ; vocation monstre, niveau 0, active, ennemi.
COMPETENCES = {
	"yeux_de_braise": {
		"nom": "Yeux de braise", "icon": "😱", "portee": 4, "jet": "magique", "cout_pm": 0,
		"recharge": 5, "effets": {"deroute": 1, "duree": 2}, "animation": "animation:capa_illusion",
		"description": (
			"Autour de ses yeux tournent des roues de flamme. Qui les croise recule d'un pas sans "
			"l'avoir voulu, et le temps de se reprendre, la gaffe est déjà levée."),
	},
	"sentence_de_minos": {
		"nom": "Sentence de Minos", "icon": "⚖️", "portee": 3, "jet": "magique", "cout_pm": 0,
		"recharge": 4, "effets": {"buffs": {"Ag": -30}, "duree": 3}, "animation": "animation:capa_lien",
		"description": (
			"Il ceint sa queue autour de lui autant de fois qu'il veut envoyer l'âme de cercles plus "
			"bas. À chaque tour qu'elle fait, les membres de qui l'écoute s'alourdissent."),
	},
	"pluie_maudite": {
		"nom": "Pluie maudite", "icon": "🌧️", "portee": 3, "jet": "magique", "cout_pm": 0,
		"recharge": 4, "effets": {"buffs": {"Ag": -25, "F": -10}, "regen_pv": -3, "duree": 3},
		"animation": "animation:capa_poison",
		"description": (
			"Grosse grêle, eau noire et neige tombent d'un coup sur qui s'approche, froides et "
			"lourdes, et la boue monte aux chevilles."),
	},
	"clameur_de_plutus": {
		"nom": "Clameur de Plutus", "icon": "🗣️", "portee": 3, "jet": "magique", "cout_pm": 0,
		"recharge": 4, "effets": {"degats_pm": "3D6", "regen_pm": -3, "buffs": {"Vol": -15}, "duree": 3},
		"animation": "animation:capa_drain",
		"description": (
			"Une voix rauque, des mots que personne n'a jamais su traduire. La magie de qui "
			"l'entend s'en va comme l'or d'une bourse percée."),
	},
	"colere_du_styx": {
		"nom": "Colère du Styx", "icon": "💢", "portee": 3, "jet": "magique", "cout_pm": 0,
		"recharge": 4, "effets": {"buffs": {"F": -20, "Vol": -15}, "duree": 3},
		"animation": "animation:capa_rage",
		"description": (
			"Il hurle comme un homme qu'on aurait trompé. Sa rage pèse sur les bras de qui "
			"l'affronte, et l'arme paraît soudain bien lourde."),
	},
	"ceinture_d_hydres": {
		"nom": "Ceinture d'hydres", "icon": "🐍", "portee": 2, "jet": "magique", "cout_pm": 0,
		"recharge": 4, "effets": {"buffs": {"Ag": -30}, "regen_pv": -4, "duree": 3},
		"animation": "animation:capa_poison",
		"description": (
			"Les hydres vertes qui lui ceignent la taille se détachent, s'enroulent aux jambes et "
			"mordent."),
	},
	"appel_de_meduse": {
		"nom": "Appel de Méduse", "icon": "🗿", "portee": 4, "jet": "magique", "cout_pm": 0,
		"recharge": 6, "effets": {"petrification": 1, "duree": 2}, "animation": "animation:capa_roc",
		"description": (
			"« Que vienne Méduse ! » crie-t-elle du haut de la tour. Qui lève les yeux vers ce cri "
			"sent sa chair se changer en pierre."),
	},
	"fureur_sans_repos": {
		"nom": "Fureur sans repos", "icon": "🔥", "portee": 3, "jet": "magique", "cout_pm": 0,
		"recharge": 4, "effets": {"degats_pm": "2D6", "buffs": {"F": -15, "Vol": -15}, "duree": 3},
		"animation": "animation:capa_rage",
		"description": (
			"Sa colère ne s'arrête jamais. Rien qu'à la regarder, la volonté s'use, et le souffle "
			"magique avec elle."),
	},
	"visage_d_homme_juste": {
		"nom": "Visage d'homme juste", "icon": "😇", "portee": 3, "jet": "magique", "cout_pm": 0,
		"recharge": 5, "effets": {"attirance": 1, "duree": 2}, "animation": "animation:capa_illusion",
		"description": (
			"Il a la face d'un homme juste, bienveillante au-dehors. On s'en approche sans voir la "
			"queue qui attend dans l'ombre."),
	},
	"pont_rompu": {
		"nom": "Le pont rompu", "icon": "🌉", "portee": 4, "jet": "magique", "cout_pm": 0,
		"recharge": 5, "effets": {"confusion": 1, "duree": 2}, "animation": "animation:capa_illusion",
		"description": (
			"D'une voix aimable, il indique un pont qui n'existe plus. Qui le croit se perd un "
			"moment, et les Griffes ricanent."),
	},
	"etreinte_d_antee": {
		"nom": "Étreinte d'Antée", "icon": "🤼", "portee": 1, "jet": "cc", "cout_pm": 0,
		"recharge": 4, "effets": {"buffs": {"Ag": -35, "F": -10}, "duree": 2},
		"animation": "animation:capa_lien",
		"description": (
			"Il soulève son adversaire comme il le fit jadis de deux voyageurs, et le repose meurtri, "
			"sans appui sous les pieds."),
	},
}

# ── OBJETS MAGIQUES DES KITS (très rares) ─────────────────────────────────────────────────────
# slug → (item de BASE copié, champs posés par-dessus). Pièce signature d'un boss armé : elle
# REMPLACE sa base dans le kit de BOSS. Une arme frappe avec sa part durative (`effets`).
OBJETS = {
	"Rame_du_nocher": ("Massue", {
		"nom": "Rame du nocher", "icon": "🛶",
		"description": (
			"Une rame de bois noir, ferrée au bout. Le nocher en battait les âmes qui traînaient à "
			"monter dans sa barque ; le bois a gardé quelque chose de cette lenteur, et qui en "
			"reçoit un coup se meut plus mal."),
		"bonus_degats": 6, "bonus_cc": 2, "effets": {"buffs": {"Ag": -6}, "duree": 2},
		"valeur": [{"cu": 7200}, {"cu": 23800}]}),
	"Sceptre_du_juge_des_ames": ("Sceptre_os", {
		"nom": "Sceptre du juge des âmes", "icon": "⚖️",
		"description": (
			"Un sceptre d'os jauni, tenu à l'entrée du deuxième cercle. On dit que celui qu'il "
			"touche avoue sa faute avant d'avoir parlé ; il ne trouve plus ses mots pour se "
			"défendre."),
		"bonus_degats": 3, "bonus_degats_dice": 4, "bonus_pm": 10, "bonus": {"Vol": 5, "Int": 3},
		"effets": {"buffs": {"Vol": -6, "Ag": -4}, "duree": 2},
		"valeur": [{"cu": 6900}, {"cu": 22800}]}),
	"Fleau_du_glouton": ("Fleau_monte", {
		"nom": "Fléau du glouton", "icon": "⛓️",
		"description": (
			"Des chaînes alourdies de boue séchée au bout d'un long manche. Ce qu'elles déchirent "
			"saigne longtemps, comme une faim qui ne passe pas."),
		"bonus_degats": 6, "bonus_cc": 2, "effets": {"regen_pv": -4, "duree": 3},
		"valeur": [{"cu": 7400}, {"cu": 24400}]}),
	"Trident_du_Styx": ("Trident_barbele", {
		"nom": "Trident du Styx", "icon": "🔱",
		"description": (
			"Le trident du passeur des marais. Ses pointes ont trempé si longtemps dans l'eau "
			"boueuse que la plaie qu'elles ouvrent engourdit la jambe."),
		"rarete": "tres_rare", "bonus_degats": 6, "bonus_cc": 4, "effets": {"buffs": {"Ag": -6}, "duree": 2},
		"valeur": [{"cu": 7600}, {"cu": 25100}]}),
	"Fouet_aux_serpents_de_Tisiphone": ("Fouet", {
		"nom": "Fouet aux serpents de Tisiphone", "icon": "🐍",
		"description": (
			"Une lanière tressée de petits serpents vivants, qui mordent à chaque claquement. Le "
			"venin chauffe la plaie pendant des heures."),
		"bonus_degats": 3, "bonus_degats_dice": 4, "bonus_cc": 6, "effets": {"regen_pv": -5, "duree": 3},
		"valeur": [{"cu": 6900}, {"cu": 22900}]}),
	"Fouet_de_Megere": ("Fouet", {
		"nom": "Fouet de Mégère", "icon": "➰",
		"description": (
			"Le fouet de la Furie jalouse. Il ne laisse presque pas de marque, mais qui l'a reçu "
			"doute longtemps de ce qu'il voulait faire."),
		"bonus_degats": 3, "bonus_degats_dice": 4, "bonus_cc": 6, "effets": {"buffs": {"Vol": -8}, "duree": 3},
		"valeur": [{"cu": 6700}, {"cu": 22200}]}),
	"Fouet_d_Alecto": ("Fouet", {
		"nom": "Fouet d'Alecto", "icon": "🔥",
		"description": (
			"Le fouet de la Furie qui ne se repose jamais. La lanière brûle sans flamme, et le bras "
			"qu'elle cingle retombe."),
		"bonus_degats": 3, "bonus_degats_dice": 4, "bonus_cc": 6,
		"effets": {"buffs": {"F": -5, "Vol": -5}, "duree": 2},
		"valeur": [{"cu": 6800}, {"cu": 22500}]}),
	"Croc_des_Malebranche": ("Fauchard_crochet", {
		"nom": "Croc des Malebranche", "icon": "🪝",
		"description": (
			"Le harpon à crochets dont les Griffes mauvaises renfoncent dans la poix les damnés qui "
			"affleurent. Le crochet tient, et l'on s'en dégage mal."),
		"bonus_degats": 6, "bonus_cc": 5, "effets": {"buffs": {"Ag": -6}, "duree": 2},
		"valeur": [{"cu": 7500}, {"cu": 24800}]}),
	"Bracelets_de_terre_d_Antee": ("Bracelets_os", {
		"nom": "Bracelets de terre d'Antée", "icon": "🪨",
		"description": (
			"Deux anneaux de terre cuite fendillés, toujours tièdes. Le fils de la Terre reprenait "
			"force chaque fois qu'il la touchait ; un peu de cette force est restée dans l'argile."),
		"bonus_pa": 3, "bonus": {"R": 4, "F": 2}, "bonus_pv": 8, "effets": {"regen_pv": 2},
		"valeur": [{"cu": 7100}, {"cu": 23500}]}),
}

# ── LIEUX À GARDIEN ──────────────────────────────────────────────────────────────────────────
# lieu → (gardien, comparses, nombre de comparses) ; grades GRADES_GARDIENS partout.
LIEUX = {
	"arene_de_l_avarice": ("louve_maigre", ["louve_maigre"], 1),
	"corniches_du_vent": ("lonza", ["lonza"], 2),
	"desert_de_feu": ("lion_des_enfers", ["lion_des_enfers"], 1),
	"fange_de_la_gourmandise": ("goule_de_la_fange", ["goule_de_la_fange"], 4),
	"foret_des_suicides": ("harpie_des_suicides", ["chienne_noire"], 3),
	"fosse_de_poix": ("malebranche_de_la_poix", ["malebranche_de_la_poix"], 4),
	"fosse_des_serpents": ("serpent_de_la_fosse", ["serpent_de_la_fosse"], 2),
	"passerelles_du_styx": ("demon_guerrier_du_styx", ["demon_guerrier_du_styx"], 3),
	"portes_de_dite": ("ange_dechu", ["ange_dechu"], 3),
	"rive_du_phlegethon": ("centaure_du_phlegethon", ["centaure_du_phlegethon"], 3),
}

# Slots que le corps n'a pas (même règle que gen_equipement_humanoides.SLOTS_INTERDITS).
SLOTS_INTERDITS = {
	"centaure_du_phlegethon": {"jambes", "pieds"},
}


def kits_humanoides() -> dict:
	"""slug → kit (sans préfixe) des boss que ce lot arme, pour la table EXHAUSTIVE de
	`gen_equipement_humanoides` (qui y ajoute elle-même les variantes, au kit de leur source)."""
	return {slug: list(spec["items"]) for slug, spec in BOSS.items() if spec["items"]}


def _dump_le_plus_recent() -> str:
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("ERREUR : aucun jsons/telluris-dump-*.json — exporter la base d'abord.")
	return dumps[-1]


def charger(chemin: str) -> list:
	with open(chemin, encoding="utf-8") as f:
		data = json.load(f)
	return data["docs"] if isinstance(data, dict) and "docs" in data else data


def _sans_rev(doc: dict) -> dict:
	return {k: v for k, v in doc.items() if k != "_rev"}


def _poser_attr(doc: dict, attr: dict | None) -> None:
	if not attr:
		return
	base = doc.setdefault("base_attributes", {})
	for caract, (mini, maxi) in attr.items():
		base[caract] = {"min": mini, "max": maxi}


def _avec_apres(doc: dict, cle_apres: str, cle: str, valeur) -> dict:
	"""Copie de `doc` avec `cle` posée juste après `cle_apres` (ordre lisible à l'import)."""
	out = {}
	for k, v in doc.items():
		if k == cle:
			continue
		out[k] = v
		if k == cle_apres:
			out[cle] = valeur
	if cle not in out:
		out[cle] = valeur
	return out


def _ajouter_competences(doc: dict, competences: list) -> None:
	if competences:
		doc["competences"] = list(dict.fromkeys((doc.get("competences") or []) + competences))


def competence_doc(slug: str, spec: dict) -> dict:
	"""Compétence innée ACTIVE d'un boss (contrat de `capacites_monstre.competences_espece`)."""
	return {"_id": f"competence:monstre_{slug}", "type": "competence", "vocation": "monstre",
			"niveau": 0, "nom": spec["nom"], "icon": spec["icon"], "description": spec["description"],
			"mode": "active", "cible": "ennemi", "portee": spec["portee"], "jet": spec["jet"],
			"cout_pm": spec["cout_pm"], "recharge": spec["recharge"],
			"effets": copy.deepcopy(spec["effets"]), "animation": spec["animation"]}


def objet_doc(slug: str, base: dict, champs: dict) -> dict:
	"""Objet magique très rare copié de son item de BASE (forme, slots, tags, restriction),
	champs du lot posés par-dessus — sans `fabrication` : un kit n'admet que des objets de base."""
	doc = {"_id": f"item:{slug}"}
	for k, v in base.items():
		if k not in ("_id", "_rev", "fabrication", "panoplie"):
			doc[k] = copy.deepcopy(v)
	doc["rarete"] = "tres_rare"
	for k, v in champs.items():
		doc[k] = copy.deepcopy(v)
	return retoucher(doc)


def boss_doc(source: dict, spec: dict) -> dict:
	doc = copy.deepcopy(source)
	_poser_attr(doc, spec["attr"])
	_ajouter_competences(doc, spec["competences"])
	if spec["items"]:
		if TAG_HUMANOIDE not in doc["tags"]:
			doc["tags"] = list(doc["tags"]) + [TAG_HUMANOIDE]
		doc = _avec_apres(doc, "tags", "items", [f"item:{i}" for i in spec["items"]])
	return doc


def variante_doc(slug: str, source: dict, spec: dict, accord: dict) -> dict:
	doc = {"_id": f"espece:{slug}", "type": "espece", "nom": spec["nom"], **accord}
	for k, v in source.items():
		if k in ("_id", "_rev", "type", "nom", "description", "source_espece",
				 "genre", "pluriel", "nom_propre", "h_aspire", "armure_naturelle"):
			continue
		doc[k] = copy.deepcopy(v)
	doc["description"] = spec["description"]
	if "infernal" not in doc.get("tags", []):
		doc["tags"] = list(doc.get("tags", [])) + ["infernal"]
	_poser_attr(doc, spec["attr"])
	_ajouter_competences(doc, spec["competences"])
	return doc


def poser_armures(especes_lot: dict, docs_dump: list) -> list:
	"""Armure naturelle des espèces du lot par la règle de `gen_armure_naturelle` (rang MESURÉ
	sur le doc relevé, sans le champ) : sa relance après l'import ne la changera pas. Mute
	`especes_lot` ; rend les erreurs de mesure."""
	import gen_armure_naturelle as gan
	docs = [especes_lot.get(d.get("_id"), d) for d in docs_dump if isinstance(d, dict)]
	docs += [d for i, d in especes_lot.items() if i not in {x.get("_id") for x in docs_dump}]
	rangs, erreurs = gan.rangs_du_dump(docs)
	for i, doc in list(especes_lot.items()):
		rang = rangs.get(i)
		if rang is None:
			erreurs.append(f"{i} : rang illisible")
			continue
		especes_lot[i] = gan.avec_armure(doc, gan.armure_voulue(doc, rang))
	return [e for e in erreurs if any(e.startswith(i) for i in especes_lot)]


def donjon_doc(source: dict, slug_boss: str, spec: dict) -> dict:
	doc = copy.deepcopy(source)
	nmin, nmax = spec["niveau"]
	doc["niveau_min"], doc["niveau_max"] = nmin, nmax
	for salle in doc.get("battle_maps") or []:
		compo = dict(salle.get("composition") or {})
		# Les comparses d'origine partagés avec le monde passent à leur variante.
		for slug_v, v in VARIANTES.items():
			src = f"espece:{v['source']}"
			if src in compo and f"espece:{slug_v}" in spec["escorte"]:
				compo.pop(src)
		for esp, n in spec["escorte"].items():
			compo[esp] = n
		salle["composition"] = compo
		salle["especes"] = list(compo)
		salle["niveau_min"], salle["niveau_max"] = nmin, nmax
	return doc


def lieu_doc(source: dict, gardien: str, comparses: list, nb: int) -> dict:
	doc = copy.deepcopy(source)
	ca = dict(doc.get("combat_arrivee") or {})
	ca["espece"] = f"espece:{gardien}"
	ca["profil_weights"] = dict(GRADES_GARDIENS)
	ca["accompagnants"] = [f"espece:{c}" for c in comparses]
	ca["nb_accompagnants"] = nb
	doc["combat_arrivee"] = ca
	return doc


def construire(docs_dump: list) -> tuple[list, list]:
	"""(docs à importer, erreurs). Aucune erreur ⇒ lot complet ; sinon rien ne doit s'écrire."""
	parid = {d["_id"]: d for d in docs_dump if isinstance(d, dict) and d.get("_id")}
	items = {i: d for i, d in parid.items() if i.startswith("item:")}
	erreurs, sortie = [], []

	sys.path.insert(0, os.path.join(RACINE, "dev"))
	import gen_equipement_humanoides as geh  # différé : il importe ce module à son tour
	import gen_genres_especes as gge

	def ajouter(doc: dict) -> None:
		ancien = parid.get(doc["_id"])
		if ancien is None or _sans_rev(ancien) != _sans_rev(doc):
			sortie.append(doc)

	# Compétences d'affaiblissement et objets magiques : neufs, ou déjà importés à l'identique.
	for slug, spec in COMPETENCES.items():
		doc = competence_doc(slug, spec)
		pris = parid.get(doc["_id"])
		if pris and pris.get("nom") != doc["nom"]:
			erreurs.append(f"_id pris par une autre compétence : {doc['_id']} ({pris.get('nom')})")
		if spec["animation"] not in parid:
			erreurs.append(f"{doc['_id']} : {spec['animation']} absente")
		ajouter(doc)
		parid.setdefault(doc["_id"], doc)
	for slug, (base_slug, champs) in OBJETS.items():
		base = items.get(f"item:{base_slug}")
		if not base:
			erreurs.append(f"item de base absent : item:{base_slug}")
			continue
		doc = objet_doc(slug, base, champs)
		pris = parid.get(doc["_id"])
		if pris and pris.get("nom") != doc["nom"]:
			erreurs.append(f"_id pris par un autre objet : {doc['_id']} ({pris.get('nom')})")
		items[doc["_id"]] = doc
		ajouter(doc)
	for slug, spec in BOSS.items():
		for cid in spec["competences"]:
			if cid not in parid and cid.replace("competence:monstre_", "", 1) not in COMPETENCES:
				erreurs.append(f"compétence de {slug} inconnue : {cid}")

	especes_lot = {}
	for slug, spec in BOSS.items():
		src = parid.get(f"espece:{slug}")
		if not src:
			erreurs.append(f"espèce de boss absente : espece:{slug}")
			continue
		doc = boss_doc(src, spec)
		if spec["items"]:
			for e in geh.erreurs_kit(slug, doc, spec["items"], items):
				erreurs.append(f"kit de {slug} : {e}")
		especes_lot[doc["_id"]] = doc

	for slug, spec in GARDIENS_EN_PLACE.items():
		src = parid.get(f"espece:{slug}")
		if not src:
			erreurs.append(f"gardien absent : espece:{slug}")
			continue
		doc = copy.deepcopy(src)
		_poser_attr(doc, spec["attr"])
		_ajouter_competences(doc, spec["competences"])
		especes_lot[doc["_id"]] = doc

	for slug, spec in VARIANTES.items():
		src = parid.get(f"espece:{spec['source']}")
		if not src:
			erreurs.append(f"source de variante absente : espece:{spec['source']}")
			continue
		pris = parid.get(f"espece:{slug}")
		if pris and pris.get("nom") != spec["nom"]:
			erreurs.append(f"_id pris par une autre espèce : espece:{slug} ({pris.get('nom')})")
			continue
		doc = variante_doc(slug, src, spec, gge.accord_de(slug))
		kit = [i.split(":", 1)[1] for i in doc.get("items") or []]
		if kit:
			geh.SLOTS_INTERDITS.update(SLOTS_INTERDITS)
			for e in geh.erreurs_kit(slug, doc, kit, items):
				erreurs.append(f"kit de {slug} : {e}")
		especes_lot[doc["_id"]] = doc

	if not erreurs:
		erreurs += poser_armures(especes_lot, docs_dump)
	for doc in especes_lot.values():
		ajouter(doc)

	donjons: dict = {}
	connues = set(especes_lot) | {i for i, d in parid.items() if d.get("type") == "espece"}
	for slug, spec in BOSS.items():
		for esp in spec["escorte"]:
			if esp not in connues:
				erreurs.append(f"escorte de {slug} : {esp} inconnue")
		djs = [d for d in parid.values() if d.get("type") == "donjon"
			   and any(f"espece:{slug}" in (s.get("composition") or {}) for s in d.get("battle_maps") or [])]
		if len(djs) != 1:
			erreurs.append(f"donjon de {slug} : {len(djs)} trouvé(s), 1 attendu")
			continue
		# Une salle peut tenir plusieurs boss (les trois Furies) : retouches cumulées.
		dj_id = djs[0]["_id"]
		donjons[dj_id] = donjon_doc(donjons.get(dj_id, djs[0]), slug, spec)
	for doc in donjons.values():
		ajouter(doc)

	for slug, (gardien, comparses, nb) in LIEUX.items():
		src = parid.get(f"lieu:{slug}")
		if not src or not src.get("combat_arrivee"):
			erreurs.append(f"lieu à gardien absent : lieu:{slug}")
			continue
		for esp in [gardien, *comparses]:
			if f"espece:{esp}" not in connues:
				erreurs.append(f"lieu:{slug} : espece:{esp} inconnue")
		ajouter(lieu_doc(src, gardien, comparses, nb))

	ids = [d["_id"] for d in sortie]
	if len(set(ids)) != len(ids):
		erreurs.append("_id en double dans la sortie")
	return sortie, erreurs


def main() -> None:
	args = sys.argv[1:]
	source = args[args.index("--dump") + 1] if "--dump" in args else _dump_le_plus_recent()
	docs, erreurs = construire(charger(source))
	if erreurs:
		print("ERREUR — rien n'est écrit :")
		for e in erreurs:
			print(f"   {e}")
		sys.exit(1)
	chemin = os.path.join(RACINE, SORTIE)
	with open(chemin, "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print(f"relu {os.path.relpath(source, RACINE)}")
	print(f"écrit {SORTIE} : {len(docs)} doc(s)")
	for d in docs:
		print(f"   {d['_id']}")


if __name__ == "__main__":
	main()
