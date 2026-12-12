#!/usr/bin/env python
# dev/gen_quetes_islande.py
# Les quêtes des quatre objets uniques d'Islande (dev/gen_objets_islande.py, demande du 05/12/2026) — cadrage
# validé par l'Auteur le 05/12 :
#
#   1. « Les feux du tertre » (Reykjavik, rang D) → Kársnautr. Þórir, berger nain de la lande, voit des flammes
#      sur le tertre du vieux Kárr et ses brebis meurent. Apport : les ossements du draugr (lieu explorable
#      `tertre_de_karr`, gardé par un draugr à l'arrivée). Il est de la lignée de Kárr et espérait le trésor ;
#      devant le sax, il recule et vous le laisse. Doute : Karli, au comptoir de la Halle.
#   2. « Guðríðr la chanteuse » (rang C) → Seiðstafr. La völva Þorbjörg est de passage au Refuge du Fjord
#      (Akureyri) ; personne ne sait chanter les varðlokur. Guðríðr, à la Halte des Fumées (Reykjavik), les a
#      apprises de sa mère adoptive ; elle refuse, puis cède. Escorte jusqu'au Refuge. Trace : Guðríðr reste à
#      Akureyri. Le bâton, la völva le donne « parce qu'elle n'en aura plus besoin », sans dire pourquoi.
#   3. « Ce qui remonte » (Akureyri, rang B) → Livre de Sæmundr. Bárðr, pêcheur d'Akureyri, voit un phoque qui
#      le regarde depuis le récif et déchire les filets. Apport SITUÉ à rencontre garantie (`espece:phoque_
#      demoniaque`, dev/gen_monstres_islande.py) : sa tête. Puis Sæmundr d'Akureyri donne le livre (service
#      `don` : l'apport de Sæmundr est déjà pris par l'épreuve de la Colère de l'Hekla).
#   4. « L'offrande du cairn » (rang C, après Kársnautr) → Écaille de mue impériale. Hallveig, maîtresse de la
#      Halle des Fumées, confie un ballot scellé à porter au cairn du glacier, où veille Ketill, un jeune
#      ulfheðinn. Course à RETOUR : elle remet l'écaille au rapport, sans dire d'où elle vient.
#
# Règles suivies : trois états AVANT / PENDANT / APRÈS par PNJ (telluris-quetes-pnj), montrer plutôt que dire,
# joueur au neutre et au « vous », aucune référence au christianisme (telluris-lore), doute après et trace
# visible (telluris-scenarios). Mythes adaptés : haugeldr (feux de tertre au-dessus d'un trésor, sagas), la
# petite völva et Guðríðr Þorbjarnardóttir (saga d'Érik le Rouge), Sæmundr et le phoque (légende islandaise).
#
# ⚠️ Les objets récompensés viennent de jsons/objets_islande_a_importer.json : l'importer AVANT celui-ci.
#
#   python dev/gen_quetes_islande.py [dump.json]   → jsons/quetes_islande_a_importer.json (delta seul)
#
# Images (portraits, carte du tertre, cairn, phoque démoniaque) : dev/gen_images_quetes_islande.py.

import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


V = _charger("gen_vestiges_premier_passage")
G = _charger("gen_quetes_de_l_hekla")  # grilles, liens, trois états
import gen_monstres_islande as M  # noqa: E402

choix, noeud, ajouter_choix, sans_rev = V.choix, V.noeud, V.ajouter_choix, V.sans_rev
avant, pendant, apres, apport_actif = G.avant, G.pendant, G.apres, G.apport_actif

SORTIE = os.path.join(RACINE, "jsons", "quetes_islande_a_importer.json")

# ── Déjà en base ──
REYKJAVIK, ISLANDE, AKUREYRI = "lieu:reykjavik", "lieu:islande", "lieu:akureyri"
HALTE = "lieu:la_halte_des_fumees"                          # auberge de Reykjavik
REFUGE = "lieu:le_refuge_du_fjord_interieur"                # réception de la guilde d'Akureyri
BUREAU = "lieu:la_halle_des_fumees_bureau_du_maitre"
HALLVEIG = "pnj:hallveig_frodadottir"
KARLI = "pnj:karli_de_la_baie"
SAEMUNDR = "pnj:saemundr_d_akureyri"
DRAUGR = "espece:draugr"
OS_DRAUGR = "item:draugr"                                   # « Ossements de Draugr », butin de l'espèce
RANG_C = {"cite": REYKJAVIK, "rang": "C"}

# ── Objets (jsons/objets_islande_a_importer.json) ──
KARSNAUTR, SEIDSTAFR = "item:Karsnautr", "item:Seidstafr"
LIVRE, ECAILLE = "item:Livre_de_saemundr", "item:Ecaille_de_mue_imperiale"
POIDS = {KARSNAUTR: 1.4, SEIDSTAFR: 1.4, LIVRE: 1.2, ECAILLE: 0.3}

# ── Neufs ──
Q_TERTRE = "quete:les_feux_du_tertre"
Q_CHANT = "quete:gudridr_la_chanteuse"
Q_PHOQUE = "quete:ce_qui_remonte"
Q_CAIRN = "quete:l_offrande_du_cairn"
QUETES = (Q_TERTRE, Q_CHANT, Q_PHOQUE, Q_CAIRN)

TERTRE = "lieu:tertre_de_karr"
CAIRN = "lieu:cairn_du_glacier"
BALLOT = "item:ballot_scelle_de_la_halle"
TETE = "item:phoque_demoniaque_tete"                        # partie de la carcasse (découpe, gen_monstres_islande)
PHOQUE = "espece:phoque_demoniaque"

THORIR = "pnj:thorir_de_la_lande"
VOLVA = "pnj:thorbjorg_la_volva"
GUDRIDR = "pnj:gudridr_thorbjarnardottir"
BARDR = "pnj:bardr_le_pecheur"
KETILL = "pnj:ketill_du_cairn"

# Fichiers attendus de dev/gen_images_quetes_islande.py (convertis en .webp comme ceux de l'Hekla).
PORTRAITS = {
	THORIR: "berger_nain_m_reykjavik01.webp",
	VOLVA: "volva_elfe_f_akureyri01.webp",
	GUDRIDR: "chanteuse_humaine_f_reykjavik01.webp",
	BARDR: "pecheur_hobbit_m_akureyri01.webp",
	KETILL: "ulfhedinn_ogre_m_cairn_du_glacier01.webp",
}
IMG = {TERTRE: "tertre_de_karr01.webp", CAIRN: "cairn_du_glacier01.webp"}

# Cases (relevées sur lieu:islande 79×53 et lieu:akureyri 64×64 du dump du 05/12 : praticables, joignables
# depuis les portes des cités, contrôlées par `controler_cases`).
POS_TERTRE = (28, 38)        # lande à l'ouest de Reykjavik (zone:lande 26.5, 38.5)
POS_CAIRN = (37, 33)         # lande arctique au pied du glacier (zone:glacier 36, 31)
POS_RECIF = (46, 16)         # côte au nord d'Akureyri (portes en 48-49, 20-21)
CASE_BARDR = (21, 53)        # Akureyri, au bord de l'eau
PORTE_TERTRE = (15, 16)      # entrée de la carte du tertre (30 × 17)

DUREE_COURSE = 30 * 24 * 3600   # sans `duree`, une course écrite expire en une heure


# ---------------------------------------------------------------------------------------------
# Constructeurs
# ---------------------------------------------------------------------------------------------

def present(pid, nom, description, conditions=None, cases=None):
	e = V.entree_pnj(pid, nom, PORTRAITS[pid], description, conditions or [])
	if cases:
		e["cases"] = [list(c) for c in cases]
	return e


def recompense(item):
	return [{"item": item, "poids": POIDS[item]}]


def lieu_avec_pnj(doc, entrees):
	"""Doc de lieu RELU : nos entrées remplacées à leur place (idempotent), les autres gardées."""
	doc = sans_rev(doc)
	ids = {e["character"] for e in entrees}
	doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") not in ids] + entrees
	return doc


def grille_tertre():
	"""Lande rase autour d'un tertre herbeux : le tertre se gravit (1), un cercle de pierres levées le ceint
	(0, avec des brèches), une tourbière en bas à gauche (3), une mare en haut à droite (5)."""
	g = G._spans({y: [(0, 29)] for y in range(17)})
	pierres = [(10, 3), (13, 2), (17, 2), (20, 3), (22, 6), (22, 9), (20, 12), (9, 12), (7, 9), (7, 6)]
	G._poser(g, pierres, 0)
	G._poser(g, G._rect(0, 1, 0, 3) + G._rect(28, 29, 13, 16) + [(0, 16), (29, 0)], 0)
	G._poser(g, G._rect(2, 6, 12, 15), 3)
	G._poser(g, G._rect(25, 27, 2, 4), 5)
	return G._principale(g)


# ---------------------------------------------------------------------------------------------
# 1. Les feux du tertre — Þórir, Karli, le tertre
# ---------------------------------------------------------------------------------------------

def offre_tertre():
	return {"id": Q_TERTRE, "titre": "Les feux du tertre",
			"description": "Þórir, berger de la lande à l'ouest de Reykjavik, perd ses brebis : on les trouve "
						   "raides dans l'herbe, sans une morsure. La nuit, des flammes bleues dansent sur le tertre "
						   "du vieux Kárr. Entrez dans le tertre et rapportez-lui ce qui reste de ce qui s'y lève.",
			"item": OS_DRAUGR, "quantite": 1, "unique": True,
			"recompenses": {"xp": 120, "cuivre": 300, "items": recompense(KARSNAUTR)},
			# Bouton 🗺️ de l'onglet 📜 (Auteur, 12/12) : la case de la lande où s'ouvre le tertre — carte
			# seule, le draugr garde le tertre par `combat_arrivee`.
			"localisation": {"lieu": ISLANDE, "position": {"x": POS_TERTRE[0], "y": POS_TERTRE[1]}}}


def thorir():
	q = Q_TERTRE
	n = {
		"accueil": noeud(
			"Un nain trapu mange sa soupe sans la regarder, les mains noires de suint. Il sent la brebis mouillée "
			"et la fumée de tourbe. Son bâton de berger est posé en travers de la table, à portée de main.",
			choix("saison", "« Mauvaise saison ? »", "propose", condition={**avant(q), "apport_offert": True}),
			choix("rappel", "« Le tertre de Kárr… »", "rappel",
				  condition={"apport_en_cours": True, "apport_possible": False}),
			choix("remettre", "Poser les ossements sur la table.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("brebis", "« Et vos brebis ? »", "souvenir", condition=apres(q)),
			choix("fin", "(Le laisser manger.)", "fin")),
		"propose": noeud(
			"« Trois. Le mois dernier. Raides dans l'herbe, les yeux ouverts, pas une morsure. » Il repousse son "
			"bol. « Et la nuit, sur le tertre du vieux Kárr, des flammes. Bleues. Elles ne brûlent pas l'herbe. "
			"Mon grand-père disait qu'un tertre qui brûle, c'est qu'il y a de l'or dessous, et quelqu'un pour le "
			"garder. » Il tourne son bâton entre ses doigts. « Ce qui est là-dedans s'est levé. Ramenez-moi ce "
			"qu'il en reste. Et s'il y a autre chose dans le tertre… rapportez-le aussi. Pour savoir. » "
			"(Récompense : {xp} XP, {prime}.)",
			choix("accepter", "« J'y vais. »", action={"service": "apport", "op": "accepter"}),
			choix("plus_tard", "« Pas encore. »", "fin")),
		"accepte": noeud(
			"« À l'ouest de la ville, dans la lande. Vous ne pouvez pas le manquer : c'est la seule bosse avec "
			"des pierres autour. » Il se remet à manger. « Les flammes, on les voit de loin. Lui aussi, il vous "
			"verra de loin. »",
			choix("fin", "(Partir.)", "fin")),
		"rappel": noeud(
			"« Le tertre à l'ouest, avec les pierres autour. » Il ne lève pas les yeux. « J'ai encore perdu une "
			"brebis cette nuit. »",
			choix("retour", "Revenir.", "accueil"),
			choix("fin", "(Partir.)", "fin")),
		"partiel": noeud("Il regarde ce que vous posez et secoue la tête. « Ce n'est pas lui. »",
						 choix("fin", "(Repartir.)", "fin")),
		"remis": noeud(
			"Il déplie la toile du bout de son bâton. Des os bruns, de la terre, un anneau de fer verdi. Puis vous "
			"posez le sax à côté, la poignée d'argent noirci vers lui. Þórir recule sa chaise. Il regarde la garde "
			"longtemps, comme on regarde un visage qu'on connaît. « Il a tué pour le garder. Vivant, et après. » "
			"Il ne touche pas la lame. « Gardez-le. Moi, je veux des brebis vivantes. » Il se lève, laisse sa "
			"soupe et quelques pièces sur la table, et sort sans fermer la porte.",
			choix("fin", "(Prendre le sax.)", "fin")),
		"souvenir": noeud(
			"« Plus une de morte. » Il hausse les épaules. « Je passe loin du tertre quand même. Les pierres "
			"sont toujours là. » Il regarde le sax à votre ceinture, puis son bol. « Il vous va mieux qu'à moi. »",
			choix("retour", "Revenir.", "accueil"),
			choix("fin", "(Le laisser manger.)", "fin")),
	}
	return V.pnj_doc(THORIR, "Þórir", "nain",
		"Berger de la lande à l'ouest de Reykjavik. Il descend en ville quand il a des brebis à vendre, ou des "
		"ennuis.", PORTRAITS[THORIR], n, vocation=None,
		services={"apport": {"offre": offre_tertre(),
							 "noeuds": {"accepte": "accepte", "partiel": "partiel", "remis": "remis"}}})


def karli(doc):
	doc = sans_rev(doc)
	ajouter_choix(doc, "accueil", [
		choix("tertre_karr", "« Le tertre de Kárr ne brûle plus. »", "tertre_karr", condition=apres(Q_TERTRE))])
	doc["dialogue"]["noeuds"]["tertre_karr"] = noeud(
		"Karli repose la corne sans la remplir. « Vous avez ouvert le tertre du vieux Kárr, {prenom} ? » Il "
		"frotte sur le comptoir une tache qui n'y est pas. « Mon grand-père disait qu'il tenait la lande. Contre "
		"pire que lui. Les flammes, c'était pour dire qu'il veillait encore. » Il hausse les épaules et vous sert. "
		"« Enfin. Les brebis de Þórir vivront. C'est déjà ça, non ? »",
		choix("retour", "Revenir.", "accueil"))
	return doc


def tertre():
	d = {"_id": TERTRE, "type": "lieu", "label": "Le tertre de Kárr", "image": IMG[TERTRE], "categorie": "chemin",
		 "lieu_parent": ISLANDE,
		 "texte": "Une bosse herbeuse au milieu de la lande, ceinte de pierres levées penchées comme des dents. "
				  "L'herbe est rase et grise sur le tertre, haute et verte partout ailleurs. Une odeur de terre "
				  "remuée, de fer mouillé. Aucun oiseau ne se pose sur les pierres.",
		 "dimensions": {"x": G.L_CARTE, "y": G.H_CARTE}, "cells": grille_tertre(), "nav": {},
		 "tags": ["exterieur", "lande", "nocturne"],
		 # Ouvert tant que les ossements restent à rapporter : une preuve tombée au sol se retrouve en revenant.
		 "acces": {"cycle": 1, "refus": "Les pierres du tertre ont été redressées et la terre tassée. Rien ne "
										"brûle plus ici.",
				   "conditions": [apport_actif(OS_DRAUGR, objectif_atteint=False)]},
		 "combat_arrivee": {"espece": DRAUGR, "reapparition_min": 30}}
	return d


# ---------------------------------------------------------------------------------------------
# 2. Guðríðr la chanteuse — Guðríðr, la völva
# ---------------------------------------------------------------------------------------------

def offre_chant():
	return {"id": Q_CHANT, "titre": "Guðríðr la chanteuse",
			"description": "Une völva de passage au Refuge du Fjord, à Akureyri, attend que quelqu'un chante les "
						   "varðlokur pour pouvoir dire aux fermes du nord quand finira l'hiver. Guðríðr les sait. "
						   "Accompagnez-la de Reykjavik jusqu'au Refuge du Fjord, et ramenez-la vivante.",
			"destination": REFUGE,
			"proteges": [{"prenom": "Guðríðr", "nom": "Þorbjarnardóttir", "race": "humain", "sex": "F",
						  "image": PORTRAITS[GUDRIDR],
						  "description": "Jeune femme de Reykjavik qui raccommode les filets à la Halte des "
										 "Fumées. Elle sait les chants que sa mère adoptive lui a appris. Elle ne "
										 "sait pas se battre."}],
			"unique": True, "proba": 1, "rang_min": RANG_C,
			"recompenses": {"xp": 250, "cuivre": 0, "items": recompense(SEIDSTAFR)}}


def gudridr():
	q = Q_CHANT
	vu_la_volva = {"passages": {"lieu": REFUGE, "min": 1}}
	n = {
		"accueil": noeud(
			"Une jeune femme raccommode un filet près du feu, l'aiguille de bois entre les dents. Elle fredonne "
			"sans s'en rendre compte, et se tait dès qu'elle sent qu'on la regarde.",
			choix("chant", "« Vous chantiez. »", "chant", condition=avant(q)),
			choix("volva", "« Une völva attend au Refuge du Fjord. Personne ne sait chanter pour elle. »", "refus",
				  condition={**avant(q), **vu_la_volva, "escorte_offerte": True}),
			choix("volva_rang", "« Une völva attend au Refuge du Fjord. Personne ne sait chanter pour elle. »",
				  "trop_tot", condition={**avant(q), **vu_la_volva, "escorte_rang_insuffisant": True}),
			choix("route", "« La route est encore longue. »", "route", condition=pendant(q)),
			choix("halldis", "« Qui vous a appris ces chants ? »", "halldis", condition=pendant(q)),
			choix("seance", "« Et la séance ? »", "seance", condition=apres(q)),
			choix("reste", "« Vous restez à Akureyri ? »", "reste", condition=apres(q)),
			choix("fin", "(La laisser à son ouvrage.)", "fin")),
		"chant": noeud(
			"« Je ne chantais pas. » Elle tire sur le fil d'un coup sec. « C'est le filet. Il siffle quand on "
			"serre trop. »",
			choix("retour", "Revenir.", "accueil")),
		"refus": noeud(
			"L'aiguille s'arrête. « Les varðlokur ? » Elle rit, trop vite. « Ce sont des chants de vieille femme. "
			"Ma mère adoptive me les chantait pour que je dorme, l'hiver, quand le vent passait sous la porte. On "
			"ne chante pas ça devant des gens. » Elle reprend son filet. Ses doigts se trompent de maille.",
			choix("faim", "« Les fermes du nord ont faim. Elles veulent savoir quand l'hiver finira. »", "cede"),
			choix("laisser", "« Je comprends. »", "accueil")),
		"cede": noeud(
			"Elle regarde le feu un long moment. « Halldís disait qu'un chant qu'on garde pour soi pourrit comme "
			"du poisson. » Elle roule le filet, le noue, le pose sur le banc. « Je ne sais pas me battre. Et la "
			"route du nord, en cette saison… Si je viens, vous marchez devant. »",
			choix("accepter", "« Je marche devant. »", action={"service": "escorte", "op": "accepter"}),
			choix("plus_tard", "« Pas aujourd'hui. »", "accueil")),
		"trop_tot": noeud(
			"Elle vous détaille des bottes au col. « Jusqu'à Akureyri ? Avec vous ? » Elle secoue la tête, sans "
			"méchanceté. « Karli, à la Halle, dit qui on peut suivre sur la route du nord. Il ne dit pas encore "
			"votre nom. »",
			choix("retour", "Revenir.", "accueil")),
		"accepte": noeud(
			"Elle prend un manteau trop grand pour elle, une gourde, et rien d'autre. Sur le seuil, elle se "
			"retourne vers la salle, comme pour compter ceux qui la regardent partir. Personne ne la regarde.",
			choix("fin", "(Prendre la route du nord.)", "fin")),
		"route": noeud(
			"Elle marche dans vos pas, les mains dans les manches. « Halldís disait qu'il faut chanter juste, ou "
			"ne pas chanter. Les esprits viennent pour un beau chant. Pour un faux, ils viennent aussi, mais ce "
			"ne sont pas les mêmes. » Elle se tait. Puis, plus bas : « Je chante juste. Je crois. »",
			choix("retour", "Revenir.", "accueil")),
		"halldis": noeud(
			"« Halldís. Elle m'a élevée, à l'ouest, après la mort de ma mère. Elle connaissait les vieilles "
			"choses, et elle n'en parlait jamais. » Guðríðr sourit sans vous regarder. « Elle disait que c'était "
			"de la sorcellerie, et qu'une bonne fille n'en voulait pas. Et puis elle me les chantait quand même. »",
			choix("retour", "Revenir.", "accueil")),
		"seance": noeud(
			"« J'ai chanté. Les gens de la ferme se sont tus, et la völva a fermé les yeux. » Elle frotte ses "
			"paumes l'une contre l'autre. « Elle a dit que l'hiver lâcherait au printemps, et que les phoques "
			"reviendraient dans le fjord. Les fermiers ont pleuré. » Un temps. « Elle a vu ce qu'ils voulaient "
			"voir, peut-être. On verra au printemps. »",
			choix("moi", "« Elle vous a dit quelque chose, à vous ? »", "prediction"),
			choix("retour", "Revenir.", "accueil")),
		"prediction": noeud(
			"Guðríðr rougit jusqu'aux oreilles. « Des bêtises. Que je ferais un long voyage, très loin à "
			"l'ouest, et qu'on parlerait de mes enfants longtemps après moi. » Elle hausse les épaules. « Elle dit ça à toutes les filles qui "
			"chantent pour elle, je suppose. »",
			choix("retour", "Revenir.", "accueil")),
		"reste": noeud(
			"« Un peu. On m'a demandé de chanter à une autre ferme, plus haut dans le fjord. » Elle a un filet "
			"neuf sur les genoux, d'une maille plus fine que ceux de Reykjavik. « Ici, ils ne trouvent pas que ce "
			"sont des chants de vieille femme. »",
			choix("retour", "Revenir.", "accueil")),
	}
	doc = V.pnj_doc(GUDRIDR, "Guðríðr", "humain",
		"Jeune femme de Reykjavik qui raccommode les filets à la Halte des Fumées. Elle sait les varðlokur, les "
		"chants qui appellent les esprits auprès d'une völva.", PORTRAITS[GUDRIDR], n,
		services={"escorte": {"offre": offre_chant(), "noeuds": {"accepte": "accepte"}}})
	# Sa VOIX tant qu'elle est sous votre protection : « 🗣 Parler à Guðríðr » sur la route.
	doc["voix_protege"] = {"quete": Q_CHANT, "prenom": "Guðríðr"}
	return doc


def volva():
	q = Q_CHANT
	n = {
		"accueil": noeud(
			"Une vieille elfe est assise près du feu sur un coussin bourré de plumes de poule. Son manteau bleu "
			"sombre est cousu de petites pierres jusqu'à l'ourlet ; ses gants sont de peau de chat blanc, le poil "
			"en dedans. Un bâton à pommeau de laiton repose en travers de ses genoux. Personne ne s'assoit à sa "
			"table.",
			choix("qui", "« Qui êtes-vous ? »", "qui", condition=avant(q)),
			choix("attend", "« Qu'attendez-vous ? »", "attend", condition=avant(q)),
			choix("vient", "« Guðríðr est en route. »", "vient", condition=pendant(q)),
			choix("vu", "« Qu'avez-vous vu ? »", "vu", condition=apres(q)),
			choix("baton", "« Votre bâton… »", "baton", condition=apres(q)),
			choix("fin", "(La laisser au feu.)", "fin")),
		"qui": noeud(
			"« Þorbjörg. Dans les fermes, on m'appelle la petite völva, parce que nous étions neuf sœurs et que "
			"je suis la seule qui reste. » Sa voix est sèche et douce à la fois. « Les fermes du nord m'ont fait "
			"venir. L'hiver a été long, le fjord a gelé deux fois. Elles veulent savoir quand il lâchera. »",
			choix("attend", "« Et vous ne pouvez pas le leur dire ? »", "attend"),
			choix("retour", "Revenir.", "accueil")),
		"attend": noeud(
			"« Pas seule. Il faut que quelqu'un chante les varðlokur, pour que les esprits viennent écouter. Sans "
			"chant, je ne vois que le feu. » Elle tend ses gants vers les flammes. « Personne ici ne les sait "
			"plus. On m'a parlé d'une jeune femme, à Reykjavik, à la Halte des Fumées, qui les a appris d'une "
			"vieille. » Un sourire mince. « Elle refusera. Elles refusent toujours, la première fois. »",
			choix("retour", "Revenir.", "accueil")),
		"vient": noeud(
			"« Je sais. » Elle ne dit pas comment. « On lui préparera l'estrade. Faites qu'elle arrive avec sa "
			"voix. Une fille qui a passé la route à regarder derrière elle chante faux. »",
			choix("retour", "Revenir.", "accueil")),
		"vu": noeud(
			"« Ce que j'ai vu, je l'ai dit à ceux qui l'avaient demandé. » Elle caresse le pommeau du bâton. « Pour "
			"vous, rien. Vous n'avez rien demandé. » Elle vous regarde enfin, et ses yeux sont très pâles. « C'est "
			"plus sage que la plupart. »",
			choix("retour", "Revenir.", "accueil")),
		"baton": noeud(
			"« Gardez-le. » Au matin de la séance, elle vous l'avait tendu sans un mot. Elle ne le reprend pas. "
			"« Je n'en aurai plus besoin. » Elle n'explique pas pourquoi, et ses mains nues, sans les gants de "
			"chat, ont l'air très vieilles au-dessus du feu.",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(VOLVA, "Þorbjörg", "elfe",
		"La petite völva, de passage au Refuge du Fjord : les fermes du nord l'ont fait venir pour savoir quand "
		"finira l'hiver.", PORTRAITS[VOLVA], n, vocation="chaman")


# ---------------------------------------------------------------------------------------------
# 3. Ce qui remonte — Bárðr, Sæmundr d'Akureyri
# ---------------------------------------------------------------------------------------------

def offre_phoque():
	return {"id": Q_PHOQUE, "titre": "Ce qui remonte",
			"description": "Bárðr, pêcheur d'Akureyri, retrouve ses filets déchirés, chaque déchirure large comme "
						   "un bras. Un phoque le regarde faire depuis le récif, au nord de la ville. Bárðr veut sa "
						   "tête.",
			"item": TETE, "quantite": 1, "unique": True,
			"localisation": {"lieu": ISLANDE, "position": {"x": POS_RECIF[0], "y": POS_RECIF[1]},
							 "rencontre": {"espece": PHOQUE}},
			"recompenses": {"xp": 400, "cuivre": 600}}


def bardr():
	q = Q_PHOQUE
	n = {
		"accueil": noeud(
			"Un hobbit aux mains crevassées par le sel recoud un filet étalé sur les galets. Trois déchirures, "
			"chacune large comme un bras. Il ne quitte pas son ouvrage des yeux, sauf quand une vague claque "
			"sur les galets : alors il regarde le large, le temps d'un souffle.",
			choix("filet", "« Un requin ? »", "propose", condition={**avant(q), "apport_offert": True}),
			choix("rappel", "« Le récif… »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("remettre", "Lui montrer la tête.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("recif", "« Et le récif ? »", "souvenir", condition=apres(q)),
			choix("fin", "(Le laisser à ses filets.)", "fin")),
		"propose": noeud(
			"« Un phoque. » Il tire le fil avec les dents. « Un phoque gris, sur le récif au nord des portes. Un "
			"phoque, quand on lève la rame, ça plonge. Lui, il attend. Il me regarde. Comme un homme regarde. » Il "
			"pose l'aiguille. « La nuit, il vient aux filets. Le matin, ça. » Il montre les déchirures. « Je veux "
			"sa tête. Pour la clouer sur ma porte, et pour dormir. » (Récompense : {xp} XP, {prime}.)",
			choix("accepter", "« Vous l'aurez. »", action={"service": "apport", "op": "accepter"}),
			choix("plus_tard", "« Pas encore. »", "fin")),
		"accepte": noeud(
			"« Au nord des portes, le récif noir où la mer blanchit. » Il reprend son aiguille. « Ne lui tournez "
			"pas le dos. Il attend toujours qu'on lui tourne le dos. »",
			choix("fin", "(Partir.)", "fin")),
		"rappel": noeud(
			"« Il était encore là ce matin. Il m'a regardé recoudre. » Bárðr crache dans l'eau. « Au nord des "
			"portes. »",
			choix("retour", "Revenir.", "accueil"),
			choix("fin", "(Partir.)", "fin")),
		"partiel": noeud("Il regarde, et secoue la tête. « Ce n'est pas lui. »", choix("fin", "(Repartir.)", "fin")),
		"remis": noeud(
			"Bárðr ne prend pas la tête. Il la regarde posée sur les galets, et les yeux sont encore ouverts, "
			"noirs, mouillés. Il recule d'un pas. « C'est bien lui. » Il ne parle plus de la clouer sur sa porte. "
			"« Je la porte à Sæmundr. Il saura, lui, ce qu'on fait de ça. »",
			choix("fin", "(Le laisser faire.)", "fin")),
		"souvenir": noeud(
			"« Des filets entiers, trois matins de suite. » Il sourit pour la première fois. « Sæmundr a gardé la "
			"tête deux jours sur sa table. Il a demandé votre nom. » Il hausse les épaules. « Les vieux disent "
			"qu'il en remonte un tous les cent hivers. Moi, je dis que c'était un phoque malade, et qu'il avait "
			"faim. »",
			choix("retour", "Revenir.", "accueil"),
			choix("fin", "(Le laisser à ses filets.)", "fin")),
	}
	return V.pnj_doc(BARDR, "Bárðr", "hobbit",
		"Pêcheur d'Akureyri. Il recoud ses filets sur les galets, au bord de l'eau, et surveille le large.",
		PORTRAITS[BARDR], n, vocation=None,
		services={"apport": {"offre": offre_phoque(),
							 "noeuds": {"accepte": "accepte", "partiel": "partiel", "remis": "remis"}}})


def saemundr(doc):
	doc = sans_rev(doc)
	q = Q_PHOQUE
	ajouter_choix(doc, "accueil", [
		choix("phoque_pendant", "« Un pêcheur parle d'un phoque qui le regarde. »", "phoque_pendant",
			  condition=pendant(q)),
		choix("phoque_livre", "« Bárðr dit que vous avez demandé mon nom. »", "phoque_livre",
			  condition={**apres(q), "don_recu": False}),
		choix("phoque_souvenir", "« Le livre… »", "phoque_souvenir", condition={**apres(q), "don_recu": True}),
	])
	nd = doc["dialogue"]["noeuds"]
	nd["phoque_pendant"] = noeud(
		"« Les phoques regardent. » Sæmundr cesse de secouer ses manches. « Lequel ? Le récif au nord des "
		"portes ? » Il ne dit rien pendant un moment. « Ne le laissez pas vous emmener vers le large. S'il vous "
		"propose son dos, refusez. » Il sourit, de travers. « C'est une vieille histoire. Ma famille la raconte "
		"mal. »",
		choix("retour", "Revenir.", "accueil"))
	nd["phoque_livre"] = noeud(
		"« Je l'ai demandé, oui. » Sur sa table, un carré de toile humide, et l'odeur de la mer. Il se tait "
		"longtemps. Puis il sort d'un coffre un gros livre à fermoir de fer, dont un coin est enfoncé, et le "
		"pose devant vous. « Il était à un autre Sæmundr, bien avant moi. Il a servi une fois. » Il ne dit pas à "
		"quoi.",
		choix("prendre", "Prendre le livre.", action={"service": "don"}),
		choix("retour", "« Gardez-le. »", "accueil"))
	nd["phoque_fait"] = noeud(
		"Il retire sa main du livre comme on la retire d'une pierre de foyer. « S'il remonte encore, vous saurez quoi "
		"faire. »",
		choix("retour", "Revenir.", "accueil"),
		choix("fin", "(Prendre congé.)", "fin"))
	nd["phoque_sans_fonds"] = noeud("« Il ne se vend pas. » Il garde la main dessus.", choix("retour", "Revenir.", "accueil"))
	nd["phoque_trop_charge"] = noeud(
		"Il regarde votre sac. « Pas comme ça. Un livre pareil ne se fourre pas entre deux pains. Videz-vous "
		"d'abord. »",
		choix("retour", "Revenir.", "accueil"))
	nd["phoque_souvenir"] = noeud(
		"« Gardez-le fermé, sauf besoin. » Il regarde vers le fjord. « Et le jour où vous en aurez besoin, ne "
		"réfléchissez pas trop. Mon aïeul n'a pas réfléchi. »",
		choix("retour", "Revenir.", "accueil"))
	doc["services"] = dict(doc.get("services") or {})
	doc["services"]["don"] = {"item": LIVRE, "quantite": 1, "unique": True,
							  "noeuds": {"fait": "phoque_fait", "sans_fonds": "phoque_sans_fonds",
										 "trop_charge": "phoque_trop_charge"}}
	return doc


# ---------------------------------------------------------------------------------------------
# 4. L'offrande du cairn — Hallveig, Ketill, le cairn
# ---------------------------------------------------------------------------------------------

def offre_cairn():
	return {"id": Q_CAIRN, "titre": "L'offrande du cairn",
			"description": "Hallveig, maîtresse de la Halle des Fumées, vous confie un ballot scellé à porter au "
						   "cairn du glacier, au nord-est de Reykjavik. Remettez-le à celui qui y veille, puis "
						   "revenez lui rendre compte.",
			"destination": CAIRN, "cargaison": [{"item": BALLOT, "quantite": 1, "poids": 2}],
			"duree": DUREE_COURSE, "proba": 1, "unique": True, "retour": True,
			"recompenses": {"xp": 250, "cuivre": 0, "items": recompense(ECAILLE)}}


def ballot():
	return {"_id": BALLOT, "type": "item", "nom": "Ballot scellé de la Halle", "sous_categorie": "", "icon": "📦",
			"description": "Un ballot de toile cirée, ficelé serré et scellé à la cire noire. Il pèse comme une "
						   "pièce de viande, et ne sent rien. Le sceau porte une volute de fumée.",
			"rarete": "rare", "categorie": "composant", "slots": [], "poids": 2, "tags": ["quete", "islande"]}


def hallveig(doc):
	doc = sans_rev(doc)
	q = Q_CAIRN
	nd = doc["dialogue"]["noeuds"]
	# Le mandat d'avant reste « Pas encore » jusqu'au tertre de Kárr ; ensuite, c'est elle qui en parle.
	for c in nd["accueil"]["choix"]:
		if c.get("id") == "mandat":
			c["condition"] = {"quete_reussie": {"id": Q_TERTRE, "attendu": False}}
	# Une condition ne porte qu'UNE `quete_reussie` (celle du tertre) : « cairn pas encore fait » passe par
	# `quete_active … attendu:false` et le flag `transport_accompli` (course écrite `unique` déjà réussie).
	conditions_offre = {**apres(Q_TERTRE), "quete_active": {"id": q, "attendu": False},
						"transport_accompli": False, "rang_min": dict(RANG_C)}
	ajouter_choix(doc, "accueil", [
		choix("tertre", "« Le tertre de Kárr ne brûle plus. »", "tertre", condition=apres(Q_TERTRE)),
		choix("cairn_offre", "« Vous avez un mandat pour moi ? »", "cairn_propose",
			  condition={**conditions_offre, "transport_offert": True}),
		choix("cairn_plus_tard", "« Vous avez un mandat pour moi ? »", "cairn_plus_tard",
			  condition={**conditions_offre, "transport_offert": False}),
		choix("cairn_pendant", "« Le ballot… »", "cairn_pendant", condition={**pendant(q), "transport_en_cours": True}),
		choix("cairn_rapporter", "« Il l'a pris. »", condition={"transport_a_rapporter": True},
			  action={"service": "transport", "op": "rapporter"}),
		choix("cairn_apres", "« Cette écaille… »", "cairn_apres", condition=apres(q)),
	], en_tete=True)
	nd["tertre"] = noeud(
		"« Je sais. Þórir est passé vendre ses agneaux, et il a payé sa tournée. Il ne paie jamais sa "
		"tournée. » Hallveig regarde le sax à votre ceinture, puis le feu. « Un mort qui garde son bien, "
		"on le laisse d'ordinaire. Vous ne l'avez pas laissé. » Elle ne dit pas si elle vous le reproche. Elle ajoute, sans vous regarder : « Quand Karli aura écrit un "
		"autre rang sous votre nom, montez me voir. »",
		choix("retour", "Une autre question…", "accueil"))
	nd["cairn_propose"] = noeud(
		"Elle se lève, ce qu'elle fait rarement, et tire de sous le coffre un ballot de toile cirée scellé de "
		"noir. « {prenom}. Au pied du glacier, au nord-est, il y a un cairn. Un garçon y veille. Vous lui donnez ceci, et "
		"à lui seul. » Elle pose le ballot sur la table entre vous deux, sans le lâcher. « Ne l'ouvrez pas. Ce "
		"n'est pas une question de confiance. C'est que ça ne vous regarde pas. Revenez me dire qu'il l'a pris. »",
		choix("accepter", "Prendre le ballot.", action={"service": "transport", "op": "accepter"}),
		choix("retour", "« Pas encore. »", "accueil"))
	nd["cairn_accepte"] = noeud(
		"Elle lâche le ballot. « Il pèse le même poids chaque année. » Elle se rassied. « Le garçon s'appelle "
		"Ketill. Il ne parle pas beaucoup. Ne lui en voulez pas, le vent là-haut emporte les mots. »",
		choix("fin", "(Partir.)", "fin"))
	nd["cairn_trop_charge"] = noeud(
		"Elle retient le ballot. « Vous portez déjà trop. Il faut avoir les épaules libres, là-haut. Videz "
		"votre sac, et revenez. Je ne suis pas pressée. »",
		choix("retour", "Une autre question…", "accueil"))
	nd["cairn_plus_tard"] = noeud(
		"« Pas aujourd'hui. » Elle regarde votre sac, puis la porte. « Finissez ce que vous portez déjà. Le "
		"glacier attendra. Il attend depuis plus longtemps que nous. »",
		choix("retour", "Une autre question…", "accueil"))
	nd["cairn_pendant"] = noeud(
		"« Au pied du glacier, au nord-est. Ketill. » Elle ne lève pas les yeux du feu. « Il gèle plus vite "
		"là-haut qu'ici. Ne traînez pas. »",
		choix("retour", "Une autre question…", "accueil"))
	nd["cairn_rapporte"] = noeud(
		"Hallveig hoche la tête, une fois, comme si elle le savait déjà. Elle ouvre une petite boîte de bois "
		"posée près du foyer et en sort une écaille large comme une paume, d'un bronze qui vire au vert, percée "
		"et passée sur un lacet. Sur le coffre, la grande écaille a la même couleur. « Portez-la sous vos "
		"vêtements. » Elle ne dit pas d'où elle vient. Elle n'a pas l'air d'attendre que vous le demandiez.",
		choix("fin", "(Passer le lacet à votre cou.)", "fin"))
	nd["cairn_apres"] = noeud(
		"« Elle tient chaud, n'est-ce pas ? » C'est tout ce qu'elle en dit. Ses yeux vont à la grande écaille "
		"sur le coffre, et reviennent au feu. « Il y a sur cette île des choses qui donnent quand on leur donne. "
		"Les autres, il vaut mieux ne pas les déranger. »",
		choix("retour", "Une autre question…", "accueil"))
	doc["services"] = dict(doc.get("services") or {})
	doc["services"]["transport"] = {"offre": offre_cairn(),
									"noeuds": {"accepte": "cairn_accepte", "trop_charge": "cairn_trop_charge",
											   "rapporte": "cairn_rapporte"}}
	return doc


def ketill():
	q = Q_CAIRN
	n = {
		"accueil": noeud(
			"Un jeune ogre est assis contre le cairn, une pelisse de loup sur les épaules, la gueule du loup "
			"rabattue sur son front comme un capuchon. Une hache repose en travers de ses genoux. Le vent du "
			"glacier lui couche les cheveux. Il ne se lève pas.",
			choix("remettre", "Lui tendre le ballot scellé.", condition={**pendant(q), "transport_a_livrer": True},
				  action={"service": "transport", "op": "livrer"}),
			choix("garde", "« Vous gardez quoi, ici ? »", "garde", condition=avant(q)),
			choix("dedans", "« Qu'y a-t-il dans le ballot ? »", "dedans", condition=pendant(q)),
			choix("ensuite", "« Le ballot ? »", "ensuite", condition=apres(q)),
			choix("fin", "(Le laisser au vent.)", "fin")),
		"garde": noeud(
			"« Le cairn. » Il le dit comme une évidence. Il tapote les pierres derrière lui sans se retourner. "
			"« On en ajoute une à chaque passage. On n'en retire jamais. »",
			choix("retour", "Revenir.", "accueil")),
		"dedans": noeud(
			"« Je ne l'ouvre pas. » Il regarde vers le glacier, là où la glace bleuit. « Mon père ne l'ouvrait "
			"pas. Personne ne l'ouvre. »",
			choix("retour", "Revenir.", "accueil")),
		"recu": noeud(
			"Ketill prend le ballot à deux mains, le soupèse, et le pose au creux des pierres, du côté du glacier. "
			"Il ajoute une pierre au cairn, une plate, qu'il a cherchée avant de choisir. « C'est bon. » Il se "
			"rassied. « Dites-le à Hallveig. Elle le sait déjà, mais dites-le-lui. »",
			choix("fin", "(Repartir.)", "fin")),
		"sans_ballot": noeud(
			"Il regarde vos mains vides. « Pas de ballot, pas de pierre. » Il reprend sa hache sur ses genoux.",
			choix("retour", "Revenir.", "accueil")),
		"ensuite": noeud(
			"« Vide, le lendemain. Comme toujours. » Il hausse les épaules. « Les vieux disent qu'il y a quelque "
			"chose sous la glace, qui vient le prendre. Moi, je n'ai jamais rien vu. Les renards ont faim, "
			"l'hiver. » Il ajoute, plus bas : « Les renards ne défont pas les nœuds. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(KETILL, "Ketill", "ogre",
		"Un jeune ulfheðinn qui veille sur le cairn au pied du glacier, comme son père avant lui.",
		PORTRAITS[KETILL], n, vocation="guerrier",
		services={"transport": {"noeuds": {"livre": "recu", "incomplet": "sans_ballot"}}})


def cairn():
	return {"_id": CAIRN, "type": "lieu", "label": "Le cairn du glacier", "image": IMG[CAIRN], "categorie": "chemin",
			"lieu_parent": ISLANDE,
			"texte": "Un tas de pierres plates plus haut qu'un homme, au pied d'une langue de glace bleue qui "
					 "descend de la montagne. Le vent ne s'arrête jamais. Des lichens orange sur les pierres du bas ; "
					 "celles du haut sont nues, posées il y a peu.",
			"pnj": [present(KETILL, "Ketill", "Un jeune ogre en pelisse de loup, assis contre le cairn, une hache "
											  "en travers des genoux.")]}


# ---------------------------------------------------------------------------------------------
# Lieux relus, liens, assemblage
# ---------------------------------------------------------------------------------------------

def lieux_relus(par_id):
	pas_partie = [{"quete_reussie": {"id": Q_CHANT, "attendu": False}},
				  {"quete_active": {"types": ["escorte"], "cible": REFUGE, "attendu": False}}]
	halte = lieu_avec_pnj(par_id[HALTE], [
		present(THORIR, "Þórir", "Un berger nain qui mange sa soupe, les mains noires de suint, son bâton en "
								 "travers de la table."),
		present(GUDRIDR, "Guðríðr", "Une jeune femme qui raccommode un filet près du feu.", conditions=pas_partie),
	])
	refuge = lieu_avec_pnj(par_id[REFUGE], [
		present(VOLVA, "Þorbjörg", "Une vieille elfe au manteau bleu cousu de pierres, assise près du feu, un bâton "
								   "en travers des genoux."),
		# Trace visible : Guðríðr est restée dans le nord.
		present(GUDRIDR, "Guðríðr", "Guðríðr, un filet neuf sur les genoux, près de la völva.",
				conditions=[{"quete_reussie": {"id": Q_CHANT}}]),
	])
	akureyri = lieu_avec_pnj(par_id[AKUREYRI], [
		present(BARDR, "Bárðr", "Un pêcheur hobbit qui recoud un filet déchiré sur les galets.", cases=[CASE_BARDR]),
	])
	return [halte, refuge, akureyri]


def liens():
	return [
		G.lien(ISLANDE, POS_TERTRE, "S'approcher du tertre de Kárr", TERTRE, "Redescendre dans la lande",
			   pos_b=PORTE_TERTRE),
		G.lien(ISLANDE, POS_CAIRN, "S'approcher du cairn", CAIRN, "Quitter le cairn"),
	]


REQUIS = (REYKJAVIK, ISLANDE, AKUREYRI, HALTE, REFUGE, BUREAU, HALLVEIG, KARLI, SAEMUNDR, DRAUGR, OS_DRAUGR)


def generer(par_id, rangs_fn=None):
	for requis in REQUIS:
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	relus = ([karli(par_id[KARLI]), saemundr(par_id[SAEMUNDR]), hallveig(par_id[HALLVEIG])]
			 + lieux_relus(par_id))
	neufs = [thorir(), gudridr(), volva(), bardr(), ketill(), tertre(), cairn(), ballot()] + liens()
	return M.docs_monstres(par_id, rangs_fn) + relus + G.garder_grilles_de_la_base(
		G.garder_portes_de_la_base(neufs, par_id), par_id)


def _praticable(cells, pos):
	x, y = pos
	return 0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x] in (1, 3, 5)


def controler_cases(docs, par_id):
	"""Portes, case du pêcheur et rencontre du récif tombent sur des cases praticables."""
	tous = {**par_id, **{d["_id"]: d for d in docs}}
	fautes = []
	for d in docs:
		if d.get("type") != "connection":
			continue
		for nd in d["nodes"]:
			cells = (tous.get(nd["lieu"]) or {}).get("cells")
			if cells and tuple(nd["pos"]) != (0, 0) and not _praticable(cells, nd["pos"]):
				fautes.append(f"{d['_id']} : {nd['lieu']} {nd['pos']} n'est pas praticable")
	for lieu_id, pos, quoi in ((AKUREYRI, CASE_BARDR, "case de Bárðr"), (ISLANDE, POS_RECIF, "récif du phoque")):
		if not _praticable(tous[lieu_id].get("cells") or [], pos):
			fautes.append(f"{quoi} {pos} n'est pas praticable sur {lieu_id}")
	return fautes


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		dump = json.load(f)
	par_id = {d["_id"]: d for d in dump["docs"]}
	docs = generer(par_id)
	fautes = V.controler(docs, par_id) + controler_cases(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", len([d for d in docs if d["_id"] not in par_id]), "· retouchés :",
		  ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
