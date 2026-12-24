#!/usr/bin/env python
# dev/gen_quetes_d_yggdrasil.py
# L'arc d'Yggdrasil (rang S), du puits d'Uppsala à celles qui gravent, et retour (Auteur, 22/12/2026).
# Conception : docs/plan_yggdrasil.md ; canon : docs/lore/monde/20261205_les_dieux_souverains.md § Odin,
# docs/lore/cites/20261222_histoire_d_uppsala.md.
#
#   Au Paradis : deux nœuds de plus (Aélis, Métatron), écrits dans dev/gen_quetes_du_paradis.py et relus ici.
#   Uppsala : Aélis est arrivée la première ; Þóra reçoit UNE offrande parmi trois (service `vente`, prix nul, l'objet
#     offert est le `trophee`) et rend un galet ; le galet ouvre l'eau, le premier passage l'ouvre pour toujours
#     (`lieu_visite`). Pendant le grand blót (`event`), on passe sans rien donner.
#   Le pied de l'arbre, carrefour : trois branches libres, un gardien de grade 6 et un témoignage chacune.
#     Jötunheim : Þrymr, puis la joute de Vafþrúðnir (déduction). Hel : Garm, puis Móðguðr, puis la voyante.
#     Asgard : Heimdall, puis la cour des morts et Grímnir.
#   Les trois récits (association, à la cour d'Asgard) ouvrent Hliðskjálf : Odin répond, et ne tranche pas.
#   Le puits d'Urd : une baguette vierge, à graver (Skuld) ou à laisser vierge (Urd) — deux apports exclusifs sans
#     XP, lus partout par `quete_reussie`. La ligne choisie n'est PAS mémorisée. Le copeau de Verdandi, preuve du
#     passage, se redemande autant de fois qu'on le perd.
#   Le retour : Aélis, au pied de l'arbre (1 600 XP). Facultatives : Ratatosk, Níðhöggr, Huld, Baldr.
#
# ⚠️ Le vieil homme borgne porte cinq noms : aucun texte ne dit que c'est le même (Auteur, 22/12).
# Constructeurs, gardes et contrôles : ceux de dev/gen_quetes_de_l_hekla.py, chargé en instance PRIVÉE dont les
# globales sont remplacées. Bestiaire : dev/gen_monstres_yggdrasil.py. Images : `IMAGES` = (définitive, provisoire),
# la définitive prise dès qu'elle est au dépôt (dev/gen_images_yggdrasil.py). Grilles PROVISOIRES : celles des cartes
# prêtées, à relever sur les cartes définitives.
#
# ⚠️ UN SEUL FICHIER : jsons/quetes_d_yggdrasil_a_importer.json, DELTA seul (CLAUDE.md § 18).
# Usage : python dev/gen_quetes_d_yggdrasil.py [jsons/telluris-dump-….json]

import copy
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


H = _charger("gen_quetes_de_l_hekla")
P = _charger("gen_quetes_du_paradis")
import gen_monstres_yggdrasil as M  # noqa: E402
from utils import calendrier, images_relais, lint_dialogues  # noqa: E402

V = H.V
choix, noeud, ajouter_choix, sans_rev = V.choix, V.noeud, V.ajouter_choix, V.sans_rev
pnj_doc, compagnon = V.pnj_doc, V.compagnon
avant, pendant, apres, lien, enigme = H.avant, H.pendant, H.apres, H.lien, H.enigme
barriere, offre, don, ok, accepter = P.barriere, P.offre, P.don, P.ok, P.accepter
NOEUDS_APPORT, RAISONS = P.NOEUDS_APPORT, P.RAISONS

SORTIE = os.path.join(RACINE, "jsons", "quetes_d_yggdrasil_a_importer.json")
RESSOURCES = os.path.join(RACINE, "templates", "resources")

# ── Déjà en base ──
UPPSALA = "lieu:uppsala"
ENCLOS = "lieu:enclos_du_puits_d_uppsala"
AUBERGE = "lieu:au_banc_du_fond"
DISTING = "lieu:champ_du_disting_d_uppsala"
SAINT_ANGE = P.SAINT_ANGE
THORA = "pnj:thora_gardienne_du_puits"
GANGLERI = "pnj:gangleri_au_banc_du_fond"
MAELYS = "pnj:maelys"
AELIS_ROME, METATRON = P.AELIS_ROME, P.METATRON
Q_CHASSE, Q_RUSE, Q_DESCENTE, Q_PAROLE = P.Q_CHASSE, P.Q_RUSE, P.Q_DESCENTE, P.Q_PAROLE
Q_SOMMET, Q_SCELLER, Q_REFUSER = P.Q_SOMMET, P.Q_SCELLER, P.Q_REFUSER
Q_VESTIGES, Q_JUMIEGES, CONVOI_LUTECIA = P.Q_VESTIGES, P.Q_JUMIEGES, P.CONVOI_LUTECIA
RELEVE = "item:copie_partielle_du_releve_des_seuils"
CACHET = P.CACHET
CARTE = "item:carte_aventurier"
RAMEAU = "item:Rameau_du_Frene_d_Yggdrasil"

# ── Lieux ──
PIED = "lieu:pied_de_l_arbre"
COL = "lieu:col_de_jotunheim"
HALLE = "lieu:halle_de_vafthrudnir"
RIVE = "lieu:rive_de_gjoll"
PONT = "lieu:pont_de_gjoll"
TERTRE = "lieu:tertre_de_la_voyante"
BIFROST = "lieu:bout_du_pont_d_asgard"
COUR = "lieu:cour_des_morts_d_asgard"
HLID = "lieu:hlidskjalf"
PUITS = "lieu:puits_d_urd"
RACINE_BASSE = "lieu:racine_rongee"

# ── Quêtes ──
Q_ARBRE = "quete:celles_qui_gravent"
Q_GRAVER = "quete:graver_la_baguette"
Q_VIERGE = "quete:laisser_la_baguette_vierge"
Q_TRONC = "quete:le_messager_du_tronc"
QUETES = (Q_ARBRE, Q_GRAVER, Q_VIERGE, Q_TRONC)
QUETES_CITEES = (Q_CHASSE, Q_RUSE, Q_DESCENTE, Q_PAROLE, Q_SOMMET, Q_SCELLER, Q_REFUSER, Q_VESTIGES, Q_JUMIEGES, CONVOI_LUTECIA)

# ── Objets ──
GALETS = {RELEVE: "item:galet_du_puits_releve", CACHET: "item:galet_du_puits_cachet", CARTE: "item:galet_du_puits_carte"}
CLOU = "item:clou_du_pont_de_gjoll"
BAGUETTE = "item:baguette_vierge"
COPEAU = "item:copeau_du_puits_d_urd"
ECORCE = "item:ecorce_mordue"

# ── Énigmes, événement ──
E_JOUTE = "enigme:la_joute_de_vafthrudnir"
E_RECITS = "enigme:les_trois_recits"
BLOT = "event:uppsala_grand_blot"

# ── PNJ ──
AELIS_UPPSALA = "pnj:aelis_de_montfaucon_uppsala"
AELIS_ARBRE = "pnj:aelis_de_montfaucon_pied_de_l_arbre"
HULD = "pnj:huld_marchande_de_sorts"
RATATOSK = "pnj:ratatosk"
THRYMR, GARM, HEIMDALL, NIDHOGGR = "pnj:thrymr", "pnj:garm", "pnj:heimdall", "pnj:nidhoggr"
GAGNRADR = "pnj:gagnradr"
VAFTHRUDNIR = "pnj:vafthrudnir"
VEGTAM = "pnj:vegtam"
MODGUD = "pnj:modgudr"
VOYANTE = "pnj:voyante_du_tertre"
BALDR = "pnj:baldr"
GRIMNIR = "pnj:grimnir"
SINFJOTLI = "pnj:sinfjotli"
SIGMUNDR = "pnj:sigmundr"
ODIN = "pnj:odin"
URD, VERDANDI, SKULD = "pnj:urd", "pnj:verdandi", "pnj:skuld"

# ---------------------------------------------------------------------------------------------
# Images : (définitive, provisoire)
# ---------------------------------------------------------------------------------------------
_GANGLERI = "voyageur_gangleri_humain_m_uppsala01.webp"
IMAGES = {
	PIED: ("pied_de_l_arbre01.webp", "enclos_du_puits_uppsala01.webp"),
	HALLE: ("halle_de_vafthrudnir01.webp", "halle_du_roi_uppsala01.webp"),
	PONT: ("pont_de_gjoll01.webp", "issue_dans_la_glace01.webp"),
	TERTRE: ("tertre_de_la_voyante01.webp", "cairn_du_glacier01.webp"),
	COUR: ("cour_des_morts_d_asgard01.webp", "temple_d_or_uppsala01.webp"),
	HLID: ("hlidskjalf01.webp", "salle_du_trone_celeste01.webp"),
	PUITS: ("puits_d_urd01.webp", "puits_des_geants01.webp"),
	# Cartes de combat, 30 × 17.
	COL: ("col_de_jotunheim01.webp", "islande_front_du_glacier01.webp"),
	RIVE: ("rive_de_gjoll01.webp", "rive_de_l_acheron01.webp"),
	BIFROST: ("bout_du_pont_d_asgard01.webp", "parvis_de_la_cite_celeste01.webp"),
	RACINE_BASSE: ("racine_rongee01.webp", "niflheim_source01.webp"),
	# Portraits.
	AELIS_UPPSALA: (H.PORTRAIT_AELIS, H.PORTRAIT_AELIS),
	AELIS_ARBRE: (H.PORTRAIT_AELIS, H.PORTRAIT_AELIS),
	HULD: ("marchande_de_sorts_huld_uppsala01.webp", "full_personnel_service_f_humain01.webp"),
	RATATOSK: ("ratatosk01.webp", "ecureuil_transparent.webp"),
	THRYMR: ("thrymr_yggdrasil01.webp", "geant_transparent.webp"),
	GARM: ("garm_yggdrasil01.webp", "chienne_noire_transparent.webp"),
	HEIMDALL: ("heimdall_yggdrasil01.webp", "avatar_transparent.webp"),
	NIDHOGGR: ("nidhoggr_yggdrasil01.webp", "serpent_geant_transparent.webp"),
	GAGNRADR: ("gagnradr_yggdrasil01.webp", _GANGLERI),
	VEGTAM: ("vegtam_yggdrasil01.webp", _GANGLERI),
	GRIMNIR: ("grimnir_yggdrasil01.webp", _GANGLERI),
	ODIN: ("odin_yggdrasil01.webp", _GANGLERI),
	VAFTHRUDNIR: ("vafthrudnir_yggdrasil01.webp", "hrimthurs_transparent01.webp"),
	MODGUD: ("modgudr_yggdrasil01.webp", "full_personnel_garde_f_elfe01.webp"),
	VOYANTE: ("voyante_du_tertre01.webp", "full_personnel_lettre_f_nain01.webp"),
	BALDR: ("baldr_yggdrasil01.webp", "full_personnel_domestique_m_elfe01.webp"),
	SINFJOTLI: ("sinfjotli_yggdrasil01.webp", "full_personnel_garde_m_humain01.webp"),
	SIGMUNDR: ("sigmundr_yggdrasil01.webp", "vieillard_des_limbes01.webp"),
	URD: ("urd_yggdrasil01.webp", "full_personnel_atelier_f_nain01.webp"),
	VERDANDI: ("verdandi_yggdrasil01.webp", "full_personnel_atelier_f_humain01.webp"),
	SKULD: ("skuld_yggdrasil01.webp", "full_personnel_atelier_f_elfe01.webp"),
}
# Portraits provisoires tirés d'images de monstre : à copier sous `pnj/` (seul dossier que lit un portrait).
PORTRAITS_COPIES = tuple(p for _d, p in IMAGES.values() if p.endswith(("_transparent.webp", "_transparent01.webp"))
						 and p != H.PORTRAIT_AELIS)


def _au_depot(nom):
	return any(images_relais.existe(os.path.join(RESSOURCES, d, nom)) for d in ("towns", "battle_maps", "maps", "pnj"))


def image_de(cle):
	definitive, provisoire = IMAGES[cle]
	return definitive if _au_depot(definitive) else provisoire


# ---------------------------------------------------------------------------------------------
# Grilles (30 × 17), relevées case à case sur les images définitives du 22/12. 0 = vide ou mur, 1 = sol.
# ---------------------------------------------------------------------------------------------
_COL = """
000000000000000000000000000001
000000000000000000000000000011
000000000000000000000000000111
000000000000000000000000001111
000000000000000000000000111111
000000110000000000011111111100
000000110000100000111111111000
000001111111111111111111000000
000000011111111111111000000000
000000001111111111111100000000
000000001111110000011000000000
000000111110000000011100000000
000011111110000001110000000000
001111111100000011000000000000
011111110000011111000000000000
011110000000011100000000000000
011110000000011000000000000000"""
_RIVE = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000001110000000000000
000000000000001110000000000000
000000000000001110000000000000
000000000000001110000000000000
000000000000001110000000000000
000001100000001110000000000000
110111110000011110000001111111
111111111100111111001111111111
111111111111111111111111111111
111111111111111111111111111111
111111111111111111111111111111
111111111111111111111111111000
001111110001111111000000111000"""
_BIFROST = """
000000000000000000000000000000
000000000000000000011100000000
000000000000000000001111110000
000000000000000000001111111000
000000000000000000001111111100
000000000000000001111111111100
000000000000000011111111111100
000000000000001111111000111000
000000000000111111100000000000
000000000001111111000000000000
000011100111111100000000000000
000111111111110000000000000000
001111111111000000000000000000
001111111100000000000000000000
111111111000000000000000000000
111111110000000000000000000000
111101100000000000000000000000"""
_RACINE = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000111111111000000
000000011111111111111111110000
000000011111111111101111110000
000001111111111111111111110000
000001111111111111111111110000
000001111111111111111111110000
000001111101111111111111100000
000001111111111111111111100000
000011111111111111111111000000
000011111111111111111111110000
000011111111101110111011110000
000000001111001110111110000000
000000000011001110111110000000
000000000000001110000000000000
000000000000001110000000000000"""


def _grille(texte):
	return lambda: H._principale([[int(c) for c in rang] for rang in texte.strip().split("\n")])


# ---------------------------------------------------------------------------------------------
# Globales du moteur de l'Hekla, remplacées
# ---------------------------------------------------------------------------------------------
ESPACES = {
	COL: (image_de(COL), _grille(_COL), None),
	RIVE: (image_de(RIVE), _grille(_RIVE), None),
	BIFROST: (image_de(BIFROST), _grille(_BIFROST), None),
	RACINE_BASSE: (image_de(RACINE_BASSE), _grille(_RACINE), None),
}
# (salle gardée, espace, PNJ, composition, grade min, grade max, cases du gardien). Même grade partout : l'ordre des
# branches est libre.
GARDIENS = {
	"thrymr": ("lieu:combat_de_thrymr", COL, THRYMR, {"espece:thrymr": 1, "espece:hrimthurs": 2}, 6, 6,
			   ((28, 1), (28, 2), (27, 2))),
	"garm": ("lieu:combat_de_garm", RIVE, GARM, {"espece:garm": 1, "espece:loup_geant": 2}, 6, 6,
			 ((14, 10), (15, 10), (15, 11))),
	"heimdall": ("lieu:combat_de_heimdall", BIFROST, HEIMDALL,
				 {"espece:heimdall": 1, "espece:aigle_geant": 1, "espece:loup_geant": 1}, 6, 6,
				 ((26, 3), (26, 4), (25, 3))),
	"nidhoggr": ("lieu:combat_de_nidhoggr", RACINE_BASSE, NIDHOGGR,
				 {"espece:nidhoggr": 1, "espece:serpent_geant": 2}, 6, 6, ((14, 3), (15, 3), (14, 4))),
}
PORTES = {
	COL: {"entree": (3, 16), "sortie": (29, 0)},
	RIVE: {"entree": (14, 16), "sortie": (15, 4)},
	BIFROST: {"entree": (0, 15), "sortie": (27, 4)},
	RACINE_BASSE: {"entree": (15, 16)},
}

# Réplique du gardien revenu à son poste, puis sa façon d'expliquer son retour : aucune ne s'accorde avec une autre.
SOUVENIRS = {
	"thrymr": "Þrymr est assis en travers du col, un bloc de glace contre la tempe. « Passez. » Il regarde ailleurs. « Vous "
			  "n'avez pas ri. L'autre fois. J'ai remarqué. »",
	"garm": "Garm est couché, la tête sur les pattes. Une de ses oreilles pend, fendue. Il souffle par le nez, se lève, et va "
			"se recoucher un pas plus loin. Le passage est libre.",
	"heimdall": "« Je vous ai entendu poser le pied sur la première planche. » Heimdall a une manche recousue. « Le même pas. Un "
				"peu plus lourd à droite. Le pont vous connaît, maintenant. »",
	"nidhoggr": "Le bruit de mâchoire s'arrête, puis reprend plus haut sur la racine. Il y a une écaille de moins à sa gorge. « Une "
				"heure, dit la voix. Vous m'avez pris une heure. Je l'ai rattrapée. »",
}
REVENUS = {
	"thrymr": "« On m'a tué une fois avec mon propre marteau. Enfin, pas le mien. » Il compte sur ses doigts, s'embrouille. « On se "
			  "relève, chez nous. C'est la glace. Elle fond, et puis c'est l'hiver. »",
	"garm": "Il penche la tête d'un côté, puis de l'autre. Sa queue bat une fois le sol. Derrière lui, personne n'a l'air de "
			"trouver la question étonnante.",
	"heimdall": "« Le soir, chez nous, on se relève. » Il hausse une épaule, celle qui ne lui fait pas mal. « Je dors si peu que je "
				"ne fais guère la différence. »",
	"nidhoggr": "« D'autres que vous m'ont coupé en deux. » La mâchoire travaille. « Il y a eu un moment où nous étions deux à ronger. "
				"Cela allait plus vite. »",
}

for _nom, _val in (("ESPACES", ESPACES), ("GARDIENS", GARDIENS), ("SOUVENIRS", SOUVENIRS), ("REVENUS", REVENUS),
				   ("PORTES_CORRIGEES", {}), ("FORTERESSE", PIED),
				   ("IMG", {k: image_de(k) for k in IMAGES if k.startswith("lieu:")}),
				   ("PORTRAITS", {k: image_de(k) for k in IMAGES if k.startswith("pnj:")})):
	setattr(H, _nom, _val)
PORTRAITS = H.PORTRAITS
gagne, present = H.gagne, H.present

# ---------------------------------------------------------------------------------------------
# Conditions
# ---------------------------------------------------------------------------------------------
JAMAIS_PASSE = {"passages": {"lieu": PIED, "max": 0}}        # dialogue : l'eau ne s'est pas encore ouverte
DEJA_PASSE = {"passages": {"lieu": PIED, "min": 1}}
AVANT_TRONE = {"lieu_visite": {"lieu": HLID, "attendu": False}}   # présence du vieil homme, sous ses autres noms
SANS_CHOIX = {"quete_reussie": [{"id": Q_GRAVER, "attendu": False}, {"id": Q_VIERGE, "attendu": False}]}
NON = lambda q: {"quete_reussie": {"id": q, "attendu": False}}  # noqa: E731


def lieu(id_, label, texte, parent=PIED, acces=None, pnj=None, **extra):
	return H.lieu(id_, label, texte, categorie="chemin", parent=parent, acces=acces, pnj=pnj, **extra)


def espace(id_, label, texte, tags, acces=None, pnj=None):
	d = H.espace(id_, label, texte, tags, acces=acces, pnj=pnj)
	d["lieu_parent"] = PIED
	return d


def item(id_, nom, description, icon="📜", poids=0.1, categorie="composant"):
	d = H.item_quete(id_, nom, description, icon=icon, poids=poids, categorie=categorie)
	d["tags"] = ["quete", "yggdrasil"]
	return d


def _poser_noeuds(doc, noeuds):
	doc["dialogue"]["noeuds"].update(noeuds)


# ---------------------------------------------------------------------------------------------
# Uppsala : la gardienne et l'offrande, Gangleri, Aélis, Huld (docs relus : ajouts seuls)
# ---------------------------------------------------------------------------------------------

def thora(doc):
	doc = sans_rev(doc)
	ajouter_choix(doc, "accueil", [
		choix("offrande", "« Je viens m'asseoir. Avec quelque chose. »", "offrande", condition=dict(apres(Q_SOMMET), **JAMAIS_PASSE)),
		choix("blot", "« On passe, aujourd'hui ? »", "blot", condition=dict(apres(Q_SOMMET), event={"id": BLOT})),
		choix("rendu", "« Ce que le puits a pris… »", "rendu", condition=dict(DEJA_PASSE)),
		choix("caisse", "« Cette caisse, à côté de vous ? »", "caisse", condition=dict(apres(Q_SOMMET), **DEJA_PASSE)),
		choix("quatrieme", "« Il y a une écriture qui n'est pas d'elles. »", "quatrieme", condition=apres(Q_ARBRE)),
	])
	acheter = lambda offert, label: choix(  # noqa: E731
		"lacher", label, action={"service": "vente", "op": "acheter", "item": GALETS[offert]})
	garder = choix("garder", "(Refermer la main.)", "offrande")
	_poser_noeuds(doc, {
		"offrande": noeud(
			"Elle se pousse encore un peu. « Pas ce qui coûte. Ce qui manque. » Elle regarde l'eau, pas votre sac. « Une seule chose. Elle ne "
			"remonte pas. Je n'ai jamais vu l'eau rendre, même à des rois qui pleuraient. »",
			choix("releve", "Sortir la copie du relevé de Mu.", "tendre_releve"),
			choix("cachet", "Sortir le cachet aux clés de Rome.", "tendre_cachet"),
			choix("carte", "Sortir votre carte d'aventurier.", "tendre_carte"),
			choix("rien", "« Je n'ai rien de tel. »", "rien_a_offrir"),
			choix("ok", "Revenir.", "accueil")),
		"tendre_releve": noeud(
			"Elle suit les traits du doigt, sans toucher. « Une carte. C'est elle qui vous a mené jusqu'ici ? » Le doigt s'arrête sur la "
			"dernière ligne. « Alors après, vous marcherez sans. »",
			acheter(RELEVE, "Lâcher la copie du relevé."), garder),
		"tendre_cachet": noeud(
			"Elle soupèse le plomb. « Des clés. Combien de portes, avec ça ? » Elle vous le rend tout de suite. « Les gens lâchent plus facilement "
			"leur or. Demain, il faudra frapper, comme tout le monde. »",
			acheter(CACHET, "Lâcher le cachet aux clés."), garder),
		"tendre_carte": noeud(
			"Une carte aux coins mous, avec votre nom dessus. Elle la tient plus longtemps que le reste. « On vous en refera une. En ville, pour rien, "
			"et plus propre. » Elle passe le pouce sur un coin. « Ce ne sera pas celle-là. »",
			acheter(CARTE, "Lâcher la carte d'aventurier."), garder),
		"rien_a_offrir": noeud(
			"« Il y a toujours quelque chose. » Elle compte sur ses doigts rouges. « Un papier qui vous a mené loin. Un plomb qui ouvrait des portes. La "
			"première carte qu'on vous a donnée, avec votre nom. » Elle hausse les épaules. « Les guildes refont les cartes perdues. Revenez avec. »",
			ok("offrande")),
		"eau_ouverte": noeud(
			"Vos doigts s'ouvrent. {trophee} ne fait presque pas de bruit. Þóra plonge le bras jusqu'à l'épaule et remonte un galet noir, mouillé, qu'elle "
			"pose dans votre main vide. Dans le puits, l'eau descend. Une marche apparaît, puis une autre. « Ne courez pas. »",
			choix("descendre", "Descendre les marches.", "fin", deplacer=PIED),
			choix("fin", "(Attendre encore un peu.)", "fin")),
		"pas_sur_vous": noeud("« Vous l'avez laissé quelque part. » Elle regarde votre sac, puis vous. « On ne donne pas de loin. Allez le chercher. »",
							  ok("offrande")),
		"trop_charge": noeud("« Vous n'avez plus une main de libre. Posez quelque chose. L'eau attend. »", ok("offrande")),
		"blot": noeud(
			"« Aujourd'hui, c'est ouvert. La ville a donné pour neuf ans. » Derrière elle, on récite des noms, un par un. L'eau est basse, et des marches "
			"en sortent. « Vous, vous n'avez rien lâché. » Elle ne le dit pas méchamment. « Je m'en souviendrai. C'est ce que je fais. »",
			choix("descendre", "Descendre les marches.", "fin", deplacer=PIED), ok()),
		"rendu": noeud(
			"« Je me rappelle chaque chose. » Elle secoue l'eau de ses doigts. « Les mains, je les oublie. Peut-être que c'était la vôtre, peut-être que la "
			"vôtre était vide. Les marches sont là. Elles y resteront pour vous. »", ok()),
		"caisse": noeud(
			"Une caisse d'instruments, fermée, sous un coin de son manteau. « Une dame de Lutècia. Elle m'a laissé une adresse. “Si je ne remonte pas.” "
			"Une belle écriture. » Þóra tire le manteau pour mieux couvrir le bois. « Elle tremblait à la fin, l'écriture. »", ok()),
		"quatrieme": noeud(
			"Elle s'arrête d'essuyer ses mains. « Elles vous ont dit que ce n'était pas d'elles. » Un temps. « Ma mère disait qu'elles étaient quatre. Que la "
			"quatrième a un nom, et qu'on ne le dit pas au bord de l'eau. » Elle jette un œil dans le puits. « Elles mentent très bien, vous savez. "
			"Elles ont de l'ouvrage, ça aide. »", ok()),
	})
	services = doc.setdefault("services", {})
	services["vente"] = {
		"articles": [{"item": GALETS[o], "cout_cuivre": 0, "trophee": o} for o in (RELEVE, CACHET, CARTE)],
		"noeuds": {"fait": "eau_ouverte", "sans_fonds": "pas_sur_vous", "trop_charge": "trop_charge", "sans_trophee": "pas_sur_vous"}}
	return doc


# Réponses faites au vieil homme : les MÊMES mots reviennent sur le trône.
REPONSES = {
	"mere": ((Q_PAROLE, True, "Je l'ai écoutée."), (Q_PAROLE, False, "Je ne l'ai pas écoutée.")),
	"epreuve": ((Q_RUSE, True, "J'ai trompé un démon."), (Q_CHASSE, True, "J'ai tué un démon.")),
	"issue": ((Q_SCELLER, True, "J'ai fermé la porte."), (Q_REFUSER, True, "J'ai rendu le sceau.")),
}


def repondre(sujet, suites):
	"""Un choix par réponse possible à la question `sujet` ; `suites` = nœuds, dans l'ordre de REPONSES."""
	return [choix(f"rep_{i}", f"« {mots} »", suite, condition=apres(q) if oui else NON(q))
			for i, ((q, oui, mots), suite) in enumerate(zip(REPONSES[sujet], suites))]


def gangleri(doc):
	doc = sans_rev(doc)
	ajouter_choix(doc, "accueil", [
		choix("question", "« Posez votre question. »", "question_mere", condition=apres(Q_SOMMET)),
		choix("cite", "« On m'a cité une de mes réponses. »", "cite", condition=apres(Q_ARBRE)),
	])
	_poser_noeuds(doc, {
		"question_mere": noeud(
			"Il se penche, et deux corbeaux qu'on prenait pour une sculpture tournent la tête au-dessus de la porte. « Sous la mer, il y avait une mère. Tout le "
			"monde disait qu'elle était un monstre, et elle disait autre chose. Qu'avez-vous fait de ce qu'elle disait ? »",
			*repondre("mere", ("mere_oui", "mere_non")), ok()),
		"mere_oui": noeud("« Écoutée. » Il fait tourner sa corne. « Et cela a changé quelque chose pour elle, ou pour vous ? » Il lève la main avant que vous "
						  "parliez. « Non. Celle-là, gardez-la pour le froid. »", ok()),
		"mere_non": noeud("« Ah. » Aucun reproche. « Et depuis, quand vous croisez quelqu'un que tout le monde accuse, vous marchez plus vite, ou moins vite ? » Il "
						  "n'attend pas la réponse. Il a l'air de l'avoir.", ok()),
		"cite": noeud("L'œil s'allume. « Mot pour mot ? » Il rit sans bruit. « Alors quelqu'un écoutait. Qui était dans la salle, ce soir-là, à votre avis ? » "
					  "Au-dessus de la porte, il manque un corbeau.", ok()),
	})
	return doc


def aelis_uppsala():
	return pnj_doc(AELIS_UPPSALA, "Aélis de Montfaucon", "humain",
		"Aélis de Montfaucon, architecte, dans l'enclos d'Uppsala : elle a mesuré l'arbre, et n'est pas contente du résultat.",
		PORTRAITS[AELIS_UPPSALA], {
			"accueil": noeud(
				"Aélis a de la neige sur les genoux et un cordeau autour du poignet. Sa caisse est ouverte, tous ses instruments dehors. « Vous voilà. J'ai de "
				"l'avance sur vous, et je ne sais rien de plus. »",
				choix("mesures", "« Qu'avez-vous mesuré ? »", "mesures"),
				choix("puits", "« Et le puits ? »", "puits"),
				choix("passer", "« Vous passerez, cette fois ? »", "passer"),
				choix("fin", "(La laisser à ses cordeaux.)", "fin")),
			"mesures": noeud(
				"« Le temple. Le puits. L'arbre, trois fois. » Elle vous tend le carnet. Des colonnes propres, rien d'entouré. « Ce sont les chiffres d'un arbre. "
				"Un grand arbre, en bonne santé. » Elle le reprend un peu vite. « À Rome, le mur était tiède. Ici, rien. Du bois. »",
				choix("releve", "« Le relevé dit “demeure”. »", "releve"), ok()),
			"releve": noeud(
				"« Le relevé dit “un arbre du nord”. Il ne dit pas lequel, il ne dit pas mort, et il ne dit pas chez qui. » Elle enroule le cordeau. « J'aimerais "
				"qu'une fois, une seule, on m'écrive une phrase entière. »", ok("mesures")),
			"puits": noeud(
				"« J'ai descendu quarante brasses de corde. Elle est remontée sèche. » Elle vous laisse le temps. « La gardienne m'a regardée faire. Elle m'a dit : “Il "
				"faut lâcher, madame. Pas descendre.” »",
				choix("lacher", "« Lâcher quoi ? »", "lacher"), ok()),
			"lacher": noeud(
				"« Quelque chose qui vous manquera. Elle ne donne pas d'exemple. » Aélis regarde sa caisse, le couvercle usé, les initiales. Puis elle regarde "
				"franchement ailleurs.", ok("puits")),
			"passer": noeud(
				"« Il faut que quelqu'un reste dehors. » Elle a dit cela d'un trait, comme on récite. Elle range un compas, le ressort, le range. « Je l'ai dit à "
				"l'Hekla. Je l'ai dit à Rome. » Elle ferme la caisse. « Passez devant. Je verrai si je sais encore le dire. »", ok()),
		}, vocation="lettre")


def huld():
	return pnj_doc(HULD, "Huld", "humain", "Marchande de sorts au champ du Disting. Elle porte trois tabliers l'un sur l'autre, pour faire trois.",
		PORTRAITS[HULD], {
			"accueil": noeud(
				"Une femme a étalé des baguettes sur une peau de renne, chacune entaillée de trois signes. Elle porte trois tabliers l'un sur l'autre. « Passé, présent, "
				"avenir ! La première est gratuite, {prenom}. C'est la deuxième qui fait vivre. »",
				choix("tirer", "Tirer une baguette.",
					  jet={"stat": "Ch", "difficulte": 20, "succes": "juste", "echec": "faux"}),
				choix("trois", "« Vous êtes la Norne ? »", "trois"),
				choix("vraies", "« J'ai vu les vraies. »", "vraies", condition={"passages": {"lieu": PUITS, "min": 1}}),
				choix("fin", "(Reposer la baguette.)", "fin")),
			"juste": noeud(
				"Elle lit l'entaille en plissant les yeux. « Vous descendrez dans l'eau, et vous en sortirez les pieds secs. » Elle relit, fait la moue. « Je ne "
				"sais pas ce que ça veut dire. D'habitude, je mets un mariage. »", ok()),
			"faux": noeud(
				"« Un tonnelier vous demandera votre main, un jour de pluie, à Bruges. » Elle a lu cela sans regarder le bois. « Et vous direz oui. C'est une bonne "
				"baguette, les gens l'aiment bien. »", ok()),
			"trois": noeud(
				"« Les trois ! » Elle soulève le premier tablier, montre le deuxième. « Mes sœurs sont au lit, l'une a la toux. » Plus bas : « Une fois sur deux, je tombe "
				"juste. Vous en connaissez beaucoup, des métiers où on tombe juste une fois sur deux ? »", ok()),
			"vraies": noeud(
				"Ses mains s'arrêtent au milieu des baguettes. « Et elles sont comment ? » Vous dites qu'elles travaillent. Elle attend la suite, puis elle comprend qu'il "
				"n'y en a pas. « C'est tout ? » Elle dénoue un tablier, le plie, le pose. « Je croyais qu'elles vendaient. »", ok()),
		}, vocation="service")


def presences(par_id):
	"""Lieux relus : présences ajoutées en FIN de liste. Aélis quitte Rome quand Uppsala l'attend ; un voyageur déjà passé
	par l'enclos finit sa scène de Rome (`reste_la_visite`)."""
	def poser(lid, *entrees):
		d = sans_rev(par_id[lid])
		cles = [(e["character"], json.dumps(e["conditions"], sort_keys=True)) for e in entrees]
		d["pnj"] = [e for e in d.get("pnj") or []
					if (e["character"], json.dumps(e.get("conditions") or [], sort_keys=True)) not in cles] + list(entrees)
		return d

	enclos = poser(ENCLOS, present(AELIS_UPPSALA, "Aélis", "Aélis, un cordeau au poignet, qui tourne autour de l'arbre.",
								   [apres(Q_SOMMET), {"lieu_visite": {"lieu": PIED, "attendu": False}}]))
	tenancier = next(e for e in par_id[AUBERGE]["pnj"] if e["character"] == GANGLERI)
	auberge = poser(AUBERGE, {**copy.deepcopy(tenancier), "probabilite": 1, "conditions": [apres(Q_SOMMET)]})
	disting = poser(DISTING, present(HULD, "Huld", "Une femme en trois tabliers, assise devant une peau couverte de baguettes."))
	ange = sans_rev(par_id[SAINT_ANGE])
	partie = {"ou": [NON(Q_SOMMET), {"lieu_visite": {"lieu": ENCLOS, "attendu": False}}]}
	for e in ange["pnj"]:
		if e["character"] == AELIS_ROME:
			e["conditions"] = [c for c in e["conditions"] if c != partie] + [partie]
			e["reste_la_visite"] = True
	return [enclos, auberge, disting, ange]


def reprendre(doc, modele, noeuds):
	"""Les seuls `noeuds` ajoutés ou retouchés au Paradis, pris à son générateur."""
	doc = sans_rev(doc)
	for n in noeuds:
		doc["dialogue"]["noeuds"][n] = copy.deepcopy(modele["dialogue"]["noeuds"][n])
	return doc


def maelys(doc):
	doc = sans_rev(doc)
	ajouter_choix(doc, "accueil", [choix("grigori_bois", "« Au nord, il y en avait sous tout le reste. »", "grigori_bois", condition=apres(Q_ARBRE))])
	_poser_noeuds(doc, {"grigori_bois": noeud(
		"Elle dénoue le ruban de la liasse et vous laisse chercher. Vous posez le doigt : trois traits, une boucle, un point. « Sous les entailles des trois sœurs. Donc "
		"avant. » Elle ne referme pas la liasse. « Tout le monde dira qu'ils sont allés là-bas aussi. Et s'ils n'avaient rien inventé ? » Elle aligne deux copies, bord "
		"contre bord. « On recopie bien ce qu'on ne comprend pas. Regardez-moi. »",
		choix("ok", "Revenir.", "accueil"))})
	return doc


def grand_blot():
	return {"_id": BLOT, "type": "event", "nom": "Le grand blót d'Uppsala", "categorie": "commemoration", "cite": UPPSALA,
			"lieux": [ENCLOS], "debut": {"mois": 3, "jour": 21}, "duree_jours": 9, "recurrence": {"annees": 9}, "quetes": [],
			"carnet": "Vous avez entendu les noms des neuf fils d'Aun, au grand blót d'Uppsala.",
			"annonce": "On récite les neuf noms au bord du puits : c'est le grand blót, qui ne revient que tous les neuf ans.",
			"rumeurs": ["Tous les neuf ans, au printemps, on vient de toute la côte donner quelque chose au puits d'Uppsala.",
						"Au grand blót, on dit d'abord neuf noms. Personne ne boit avant le neuvième.",
						"Pendant le grand blót, l'eau du puits est basse. Les anciens disent qu'on pourrait y descendre à pied."],
			"ambiances": ["Des peaux et des branches vertes pendent à la chaîne d'or. Une file attend devant le puits, chacun une main fermée sur quelque chose de petit.",
						  "Une gardienne dit un nom, et la foule se tait le temps qu'il faut pour le perdre. Puis un autre nom.",
						  "Un enfant ouvre la main au-dessus de l'eau, la referme, la rouvre. Personne ne le presse."]}


# ---------------------------------------------------------------------------------------------
# Le pied de l'arbre : Aélis, Ratatosk
# ---------------------------------------------------------------------------------------------

RECONNU = [("vestiges", Q_VESTIGES, "« J'ai vu ces signes. Dans un ossuaire, sur une arche. »"),
		   ("jumieges", Q_JUMIEGES, "« J'ai vu ces signes. À Jumièges. »")]


def aelis_arbre():
	q = Q_ARBRE
	return pnj_doc(AELIS_ARBRE, "Aélis de Montfaucon", "humain", "Aélis de Montfaucon, architecte, au pied de l'arbre. Elle a passé le seuil.",
		PORTRAITS[AELIS_ARBRE], {
			"accueil": noeud(
				"Aélis est assise entre deux racines, un seul compas à la main. Elle a de l'eau jusqu'aux genoux de sa robe, et elle sourit au tronc. « Je suis dedans », dit-elle.",
				choix("offre", "« Vous venez ? »", "propose", condition={"apport_offert": True}),
				choix("rappel", "« Vous m'attendez toujours ? »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
				choix("remettre", "Lui donner le copeau, et raconter.", condition={"apport_possible": True},
					  action={"service": "apport", "op": "remettre"}),
				choix("mesures", "« Que disent vos mesures ? »", "mesures"),
				choix("trouee", "« Qu'est-ce qu'on voit, par la trouée ? »", "trouee"),
				choix("caisse", "« Votre caisse ? »", "caisse"),
				choix("main", "« Et cette quatrième écriture ? »", "main", condition=apres(q)),
				choix("apres", "« Et maintenant ? »", "apres", condition=apres(q)),
				choix("fin", "(La laisser au pied du tronc.)", "fin")),
			"propose": noeud(
				"« Non. » Elle montre la première racine, puis la suivante. « Jusqu'ici, je sais ce que je mesure. Là-bas, l'aiguille tourne et ne montre rien. » Elle tient "
				"son compas à deux mains. « On m'a dit trois femmes, et un couteau. Trouvez-les. Demandez-leur qui a écrit. Et rapportez-moi un morceau de leur bois. N'importe "
				"lequel. »",
				accepter("« Je vous le raconterai. »"), choix("plus_tard", "« Pas encore. »", "fin")),
			"accepte": noeud(
				"« Trois chemins, d'après l'écureuil. Il ment, mais il compte bien. » Elle retourne au tronc. « Prenez celui que vous voulez. À Rome, il n'y en avait qu'un. "
				"Je me demande si c'est bon signe. »", choix("fin", "(Se lever.)", "fin")),
			"rappel": noeud("« Je ne bouge pas. J'ai repris la mesure. » Elle hésite. « Plusieurs fois. »", ok()),
			"partiel": noeud("« Ce n'est pas de leur bois. »", ok()),
			"remis": noeud(
				"Elle ne prend pas de plume. Elle n'en a pas descendu. Alors elle écoute : le crâne, les arbres d'avant, les pierres. Le vieil homme assis qui ne décide rien. "
				"Les trois couteaux.\n\nElle tourne le copeau vers la lumière verte. D'un côté, une entaille fraîche. De l'autre, des signes serrés, tout en angles, usés "
				"presque lisses. « Ceux-là ne sont pas de la même main », dit-elle très bas.",
				choix("gravee", "« J'ai gravé une ligne. La mienne. »", "dit_gravee", condition=apres(Q_GRAVER)),
				choix("vierge", "« Il n'y avait rien sur la mienne. Je l'ai laissée ainsi. »", "dit_vierge", condition=apres(Q_VIERGE))),
			"dit_gravee": noeud(
				"« Au couteau ? » Elle regarde vos doigts, la coupure au bord du pouce. Elle ne demande pas ce que dit la ligne. « Quelqu'un la lira. » Elle a l'air d'y penser "
				"sérieusement. « J'espère que c'est quelqu'un de bien. »", choix("neuf", "« Et vos mesures ? »", "neuf")),
			"dit_vierge": noeud(
				"« Rien. » Elle ne dit pas qu'elle est désolée. Elle vous fait une place contre la racine. « Alors c'est vous qui l'avez, et personne d'autre. Il faudra me la "
				"raconter de temps en temps. Que je vérifie. »", choix("neuf", "« Et vos mesures ? »", "neuf")),
			"neuf": noeud(
				"« Neuf fois. Neuf fois le chiffre d'Uppsala. » Elle rit, une main devant la bouche. « Ma caisse est à trois pas d'ici, sous le manteau d'une naine. Nous n'avons pas "
				"bougé. J'ai cherché toute ma vie où étaient leurs maisons. » Elle cherche où noter cela, ne trouve pas de carnet, et vous regarde. « Bon. Je vous l'ai dit à "
				"vous. »", choix("fin", "(Rester un moment contre la racine.)", "fin")),
			"mesures": noeud(
				"« Les mêmes qu'à Uppsala. Au cheveu près. » Elle vous montre le compas comme s'il avait menti devant témoins. « L'arbre est rongé, là, vous voyez bien. En haut, il "
				"était vert. Et c'est le même chiffre. »", ok()),
			"trouee": noeud(
				"Entre deux racines, un trou de lumière. Des côtes, un fleuve, la tache sombre d'une forêt, et de très fins nuages. « Chez nous. » Elle plisse les yeux. « J'ai cherché "
				"Lutècia. J'ai cherché un mur, n'importe lequel. » Elle secoue la tête. « On ne voit aucun mur, d'ici. »", ok()),
			"caisse": noeud(
				"« Je l'ai laissée à la gardienne, avec une adresse. » Elle frotte sa paume, à l'endroit où pesait la poignée. « Elle m'a demandé ce qui me manquerait. J'ai "
				"commencé une phrase très intelligente. Et puis j'ai posé la caisse. »", ok()),
			"main": noeud(
				"« Je crois que des Veilleurs sont venus. Avant elles. Qu'ils ont regardé, comme toujours, et qu'ils ont laissé une marque. » Elle passe l'ongle sur les angles du "
				"copeau. « C'est ce que je crois ce matin. Hier, je croyais autre chose, et c'était très bien aussi. »", ok()),
			"apres": noeud(
				"« Je remonte bientôt. J'ai froid, et j'ai une adresse à récupérer. » Elle glisse le copeau dans sa manche. « On m'a parlé d'une tablette, à Babylone. Que tout le "
				"monde a volée au moins une fois. » Elle lève la tête vers la première branche. « Laissez-moi encore une mesure. »", ok()),
		}, vocation="lettre",
		services={"apport": {"offre": offre(q, "Celles qui gravent",
			"À Rome, la Voix lisait ce que d'autres ont écrit. Dans le Nord, trois femmes graveraient encore, au pied d'un arbre. Trois branches partent du tronc : entendez le "
			"témoignage de chacune, montez jusqu'au plus haut siège d'Asgard, puis descendez au puits le plus bas. Rapportez un copeau de leur bois à Aélis de Montfaucon, au "
			"pied de l'arbre.", COPEAU, 1600), "noeuds": NOEUDS_APPORT}})


def ratatosk():
	q = Q_TRONC
	o = offre(q, "Le messager du tronc",
		"Ratatosk porte à Níðhöggr, sous la plus basse racine, les insultes de l'aigle de la cime. Le serpent ne veut plus lui répondre. Descendez à la racine rongée, dites-lui la "
		"dernière, et rapportez sa réponse à l'écureuil. Il n'est pas nécessaire de se battre.", ECORCE, 300)
	o["recompenses"]["items"] = [{"item": RAMEAU, "poids": 1.5}]
	return pnj_doc(RATATOSK, "Ratatosk", "inconnu", "L'écureuil qui court de la cime à la racine. Il a une dent de travers et beaucoup de travail.", PORTRAITS[RATATOSK], {
		"accueil": noeud(
			"Un écureuil roux, gros comme un chien, descend le tronc la tête en bas et s'arrête à hauteur de votre nez. « Ne dites rien. Vous montez, vous descendez, ou vous cherchez "
			"votre chemin ? Tout le monde cherche son chemin. J'adore. »",
			choix("chemins", "« Où mènent ces racines ? »", "chemins"),
			choix("metier", "« Vous courez toujours comme cela ? »", "metier"),
			choix("offre", "« Il vous faut quelqu'un ? »", "propose", condition={"apport_offert": True}),
			choix("rappel", "« C'était quoi, déjà, l'insulte ? »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("remettre", "Lui tendre l'écorce mordue.", condition={"apport_possible": True}, action={"service": "apport", "op": "remettre"}),
			choix("apres", "« Ils se parlent, là-haut et là-bas ? »", "apres", condition=apres(q)),
			choix("fin", "(Le laisser filer.)", "fin")),
		"chemins": noeud(
			"Il compte sur une patte. « Par là, le froid, et un gros qui ne supporte pas les mariages. Par là, le noir, et un chien. Là-haut, un pont, et un monsieur avec des dents "
			"en or. » Il reprend la première griffe. « En bas, on ronge. Tout en bas, on arrose. Ne buvez pas. »", ok()),
		"metier": noeud(
			"« L'aigle dit une horreur sur le serpent. Je descends. Le serpent dit une horreur sur l'aigle. Je monte. » Il se gratte l'oreille à toute vitesse. « Ils ne se sont "
			"jamais vus. Si je m'arrête, ils n'ont plus personne. »", ok()),
		"propose": noeud(
			"« Le serpent boude. Il ne me répond plus. Moi, un professionnel ! » Il se penche. « Allez-y, vous. L'aigle dit, écoutez bien : “Tu ronges comme un vieillard mange sa "
			"soupe.” C'est tout frais. Je veux sa réponse. »",
			accepter("« Comme un vieillard, sa soupe. »"), choix("plus_tard", "« Plus tard. »", "accueil")),
		"accepte": noeud("« Prenez par la racine qui sent mauvais ! » Il est déjà deux branches plus haut. « Et gardez le ton ! Tout est dans le ton ! »", choix("fin", "(Descendre.)", "fin")),
		"rappel": noeud("« “Tu ronges comme un vieillard mange sa soupe.” » Il soupire de plaisir. « Il y a des jours où l'aigle est inspiré. »", ok()),
		"partiel": noeud("« Ça, c'est de l'écorce de n'importe où. »", ok()),
		"remis": noeud(
			"Il renifle les marques de dents, les suit du museau, et se met à trembler de la queue. « Oh. Oh, c'est très bien. L'aigle ne va pas dormir. » Il disparaît, revient, "
			"vous lâche un rameau dans les mains. « Il est tombé tout seul. Presque. Et vous, vous lui avez dit comment, au serpent ? »",
			choix("mot", "« Mot pour mot. »", "mot"), choix("adouci", "« J'ai arrondi les angles. »", "adouci")),
		"mot": noeud("« Une oreille ! Enfin une oreille ! » Il vous fait ce qui ressemble à une révérence, la tête en bas.", choix("fin", "(S'écarter du tronc.)", "fin")),
		"adouci": noeud("Il vous regarde comme on regarde quelqu'un qui a mis de l'eau dans la bière. « Vous savez ce qui arrive, quand on arrondit ? Ils commencent à "
						"s'attendre. » Il remonte de trois pas. « Personne ne vous dira merci. »", choix("fin", "(S'écarter du tronc.)", "fin")),
		"apres": noeud("« L'aigle a répondu. Le serpent a répondu. Ils n'ont pas dormi de la semaine. » Il se frotte les pattes. « Je crois qu'ils vont très bien. »", ok()),
	}, services={"apport": {"offre": o, "noeuds": NOEUDS_APPORT}})


# ---------------------------------------------------------------------------------------------
# Les quatre gardiens
# ---------------------------------------------------------------------------------------------

def _gardien(cle, nom, race, description, accueil, combattre, ouvre, questions, retour="« Encore une question. »"):
	"""Quelques réponses avant le combat, encore accessibles au gardien revenu à son poste (`retour`)."""
	doc = H.gardien(cle, nom, race, description, accueil, combattre, ouvre,
		extra_choix=(choix("questions", "« Répondez-moi d'abord. »", "questions"),),
		extra_noeuds={"questions": noeud(
			questions["texte"], *[choix(i, lab, i, **({"condition": c} if c else {})) for i, lab, c, _t in questions["liste"]],
			choix("assez", "« Assez parlé. »", "accueil", condition={"acces_vaincu": False}),
			choix("assez_retour", "« C'est tout. »", "retour", condition={"acces_vaincu": True})),
			**{i: noeud(t, ok("questions")) for i, _l, _c, t in questions["liste"]}})
	doc["dialogue"]["noeuds"]["retour"]["choix"].insert(0, choix("questions", retour, "questions"))
	return doc


def les_gardiens():
	thrymr = _gardien("thrymr", "Þrymr", "geant", "Géant de givre, au col de Jötunheim. Il garde la porte de plus savant que lui.",
		"Le tas de neige qui barre le col ouvre les yeux. Il se lève, et il n'en finit pas de se lever. « Personne ne passe. Le vieux réfléchit. » Il vous examine de haut en bas, "
		"longtemps, et s'arrête à votre visage. « Vous n'êtes pas une fiancée, au moins ? »",
		"« Je passe quand même. »",
		"« Bon. » Il a presque l'air soulagé. « Ça, je sais faire. » Deux autres congères se redressent derrière lui.",
		{"texte": "Il s'accroupit. Le sol se plaint. « Vite. Je n'aime pas les questions. Le vieux en pose, et après il y a toujours quelqu'un de mort. »", "liste": [
			("fiancee", "« Une fiancée ? »", None,
			 "Il rougit, autant que la glace le permet. « Elle avait un voile. Elle a mangé un bœuf. Huit saumons. J'ai trouvé ça… » Il cherche. « J'ai trouvé ça bien. On ne m'a pas laissé "
			 "finir le repas. »"),
			("vieux", "« Qui est ce vieux ? »", None,
			 "« Vafþrúðnir. Il était là quand il n'y avait que nous. Il dit. » Þrymr baisse la voix, et la neige tombe des rochers. « Il parle d'un berceau. Ne riez pas du berceau. »"),
			("loi", "« Qui vous a mis à ce col ? »", None,
			 "« Personne ne m'a mis. Je me suis assis. » Il réfléchit. « Et puis on a commencé à me demander si on pouvait passer. »")]})
	garm = _gardien("garm", "Garm", "monstre", "Le chien du seuil de Hel.",
		"Un chien est couché en travers du chemin, grand comme une barque retournée. Tout son poitrail est rouge, et le rouge goutte encore. Il ne grogne pas. Il renifle vos mains, l'une "
		"après l'autre, et il a l'air de chercher quelque chose qui n'y est pas.",
		"Avancer quand même.",
		"Il se lève sans hâte. Ses babines remontent sur des dents fendues. Derrière lui, sur la rive, deux autres paires d'yeux s'allument.",
		{"texte": "Ses oreilles se tournent vers vous. C'est tout, mais c'est beaucoup d'oreille.", "liste": [
			("sang", "« Ce sang, c'est le vôtre ? »", None,
			 "Il baisse la tête, lèche la tache, consciencieusement, d'un bout à l'autre. Elle revient derrière la langue. Il a l'habitude."),
			("vivant", "« Je ne suis pas d'ici. »", None,
			 "Il renifle votre souffle, tout près. Le poil se hérisse le long de son échine. Votre souffle fume dans le froid ; pas le sien."),
			("gateau", "Lui tendre un morceau de pain.", None,
			 "Il le prend du bout des dents, avec une délicatesse qu'on n'attendait pas, et le mange. Puis il se recouche exactement au même endroit.")]},
		retour="S'accroupir près de lui.")
	heimdall = _gardien("heimdall", "Heimdall", "inconnu", "Le veilleur du pont d'Asgard. Il dort moins qu'un oiseau.",
		"Au bout du pont, un homme se tient de profil, la tête un peu penchée. Un cor pend à sa hanche. « Vous avez une boucle de sac qui frotte. Depuis Uppsala. » Quand il parle, ses "
		"dents brillent, toutes en or. « Les vivants ne montent pas ici. »",
		"« Alors empêchez-moi. »",
		"« Volontiers. » Il ne touche pas à son cor. Il l'écarte même un peu, comme on écarte un enfant. Un aigle quitte le faîte du portail, et un loup sort de dessous.",
		{"texte": "« Parlez bas. J'entends très bien. »", "liste": [
			("herbe", "« On dit que vous entendez l'herbe pousser. »", None,
			 "« Et la laine, sur les moutons. » Il le dit sans vanité, plutôt comme un mal de dos. « Il y a une chose que je n'ai jamais entendue. » Il regarde l'arbre. « Personne ne l'a planté. Ou "
			 "alors c'était avant mes oreilles. »"),
			("cor", "« Et ce cor ? »", None,
			 "Sa main le couvre aussitôt. « On me demande toujours de jouer. » Il ne sourit plus. « Le jour où vous l'entendrez, vous ne me demanderez rien. »"),
			("souverain", "« Qui règne, là-haut ? »", None,
			 "« Quelqu'un est assis. » Il écoute, un instant. « Il est rentré ce matin. Il avait de la boue aux bottes. Je n'ai pas demandé. »")]})
	nidhoggr = _gardien("nidhoggr", "Níðhöggr", "serpent", "Le serpent qui ronge la plus basse racine.",
		"Le bruit vient d'abord : un raclement régulier, patient. Puis une tête longue comme un traîneau se détache de la racine, des fibres vertes entre les dents. « Un visiteur. "
		"L'écureuil a trouvé quelqu'un pour descendre à sa place ? »",
		"« Laissez cette racine. »",
		"« La laisser. » Il goûte l'idée. « Pour quoi faire ? » Les anneaux glissent tous en même temps, et deux serpents plus petits tombent de la voûte.",
		{"texte": "La mâchoire reprend, plus doucement. Il écoute en mangeant.", "liste": [
			("pourquoi", "« Pourquoi rongez-vous ? »", None,
			 "« Elles arrosent. Je ronge. » Un copeau tombe. « Si elles arrêtaient, il sécherait. Si j'arrêtais, il pousserait au-dessus de tout, et vous n'auriez plus de ciel. Personne ne "
			 "me l'a dit. Je le suppose. »"),
			("dessous", "« Qu'y a-t-il sous la racine ? »", None,
			 "« Du bois plus vieux. » Il ne ronge plus. « Il a un goût d'encoche. »"),
			("mort", "« L'arbre va mourir ? »", None,
			 "« Vous l'avez vu d'en bas. Tout a l'air mort, vu d'en bas. » Il recrache une fibre. « Demandez à l'aigle. Non. Ne demandez rien à l'aigle. »")]})
	# Le message de Ratatosk : par la parole seule, avant comme après la revanche.
	livrer = lambda: choix("message", "« J'ai un message de l'aigle. »", "message",  # noqa: E731
						   condition=dict(pendant(Q_TRONC), don_recu=False))
	noeuds = nidhoggr["dialogue"]["noeuds"]
	noeuds["accueil"]["choix"].insert(0, livrer())
	noeuds["retour"]["choix"].insert(0, livrer())
	noeuds["message"] = noeud("Plus un bruit sous la racine. Même les petits serpents se sont arrêtés. « Dites. »",
		choix("mot", "« Tu ronges comme un vieillard mange sa soupe. »", "dit_mot"),
		choix("adouci", "« Il demande si vous mangez à votre faim. »", "dit_adouci"))
	noeuds["dit_mot"] = noeud(
		"Un long silence. Puis la racine entière se met à vibrer : il rit. « La soupe. Elle est bonne. » Il arrache une plaque d'écorce et y mord, trois fois, avec application.",
		choix("prendre", "Prendre l'écorce.", action={"service": "don"}))
	noeuds["dit_adouci"] = noeud(
		"« À ma faim. » Il tourne la phrase dans sa gueule. « L'aigle n'a jamais dit cela. » Il n'a pourtant pas l'air fâché. Il arrache une plaque d'écorce, hésite, et y mord une seule "
		"fois.", choix("prendre", "Prendre l'écorce.", action={"service": "don"}))
	noeuds["ecorce_donnee"] = noeud("« L'écureuil comprendra. Qu'il court vite. Je n'ai que cela à attendre. » Le raclement reprend.", choix("fin", "(Remonter.)", "fin"))
	noeuds["ecorce_lourde"] = noeud("« Vous portez déjà trop. Même moi, je laisse des morceaux. »", choix("fin", "(Reculer.)", "fin"))
	nidhoggr["services"]["don"] = don(ECORCE, "ecorce_donnee", "ecorce_lourde")
	return [thrymr, garm, heimdall, nidhoggr]


# ---------------------------------------------------------------------------------------------
# Jötunheim : Gagnráðr, Vafþrúðnir, la joute
# ---------------------------------------------------------------------------------------------

def gagnradr():
	return pnj_doc(GAGNRADR, "Gagnráðr", "humain", "Un vieil homme assis sur le seuil du géant. Il a déjà joué.", PORTRAITS[GAGNRADR], {
		"accueil": noeud(
			"Un vieil homme est assis sur la marche, dehors, le large chapeau rabattu contre le vent. Deux corbeaux se partagent le linteau. « Entrez, entrez. Moi, j'ai fini. » Il se "
			"pousse sans se lever. « Il parie toujours sa tête, vous savez. C'est un grand joueur. »",
			choix("joute", "« Vous avez joué contre lui ? »", "joute"),
			choix("question", "« Vous attendez quelque chose ? »", "question"),
			choix("fin", "(Entrer sans répondre.)", "fin")),
		"joute": noeud(
			"« Toute une nuit. Il savait tout. » L'œil se plisse. « Alors je lui ai demandé ce qu'un père a dit à l'oreille de son fils, sur le bûcher. » Le vent passe. « Il a posé son "
			"verre. Il a compris à qui il parlait, je crois. »",
			choix("dit", "« Et qu'avait dit le père ? »", "dit"), ok()),
		"dit": noeud("« C'était une bonne question, n'est-ce pas ? » Il rabat son chapeau d'un doigt. Il n'y aura rien d'autre.", ok()),
		"question": noeud(
			"« Une réponse. J'en cherche une par jour. » Il tapote la marche. « Sous un volcan, on vous a demandé de faire vos preuves. Il y avait deux façons. Qu'avez-vous fait ? »",
			*repondre("epreuve", ("ruse", "chasse")), ok()),
		"ruse": noeud("« Trompé. » Il a l'air de reconnaître un outil de famille. « Et lui, croyez-vous qu'il vous en veuille plus que si vous l'aviez tué ? Pensez-y à l'intérieur. Il fait "
					  "chaud. »", ok()),
		"chasse": noeud("« Tué. » Il hoche la tête. « Et ce qu'il savait, qu'est-ce que vous en avez fait ? » Un des corbeaux ouvre le bec, et le referme.", ok()),
	})


def vafthrudnir():
	return pnj_doc(VAFTHRUDNIR, "Vafþrúðnir", "geant", "Le plus savant des géants. Son premier souvenir est un berceau de bois.", PORTRAITS[VAFTHRUDNIR], {
		"accueil": noeud(
			"La halle est basse pour lui ; il s'y tient courbé depuis si longtemps que son dos en a pris la forme. Au milieu, un petit berceau de bois, vide, ciré. « On s'assied, ou on "
			"joue ? Debout, c'est qu'on a peur de rester. »",
			choix("jouer", "« Je joue. »", "regles", condition={"enigme_resolue": {"id": E_JOUTE, "attendu": False}}),
			choix("temoignage", "« Qui était là d'abord ? »", "temoignage", condition={"enigme_resolue": {"id": E_JOUTE}}),
			choix("berceau", "« Ce berceau ? »", "berceau"),
			choix("vieil_homme", "« Il y avait quelqu'un sur votre seuil. »", "vieil_homme"),
			choix("fin", "(Ressortir.)", "fin")),
		"regles": noeud(
			"« On mise sa tête. » Il attend, puis souffle par le nez. « Je ne la prends plus. J'en ai une étagère. » Il désigne la voûte, la mare au milieu de la salle, les pierres, d'un geste "
			"qui fait bouger la fumée. « Une seule question. Dans quoi sommes-nous assis ? Regardez avant de parler. »",
			choix("ouvrir", "(Regarder autour de vous.)", "fin", enigme=E_JOUTE), ok()),
		"temoignage": noeud(
			"« Les géants d'abord. » Il ne s'en vante pas. « Votre ciel est un crâne ; demandez à qui. Il s'appelait Ymir. On a fait la mer avec ce qui coulait, et les rochers avec ce qui "
			"était dur. Ceux qui l'ont fait se sont assis dessus, et ils vous ont dit qu'ils avaient commencé. »",
			choix("preuve", "« Vous l'avez vu ? »", "preuve"),
			choix("lui", "« Et Ymir, d'où venait-il ? »", "avant_ymir"), ok()),
		"preuve": noeud(
			"Il pose un doigt, un seul, sur le bord du berceau. « Bergelmir. Quand le sang est monté, tout mon peuple s'est noyé, sauf ce qui tenait là-dedans. Je l'ai vu couché. C'est mon plus vieux "
			"souvenir. » Il retire le doigt. « Et je suis le plus vieux. Alors personne ne me contredit. Méfiez-vous de cela aussi. »", ok("temoignage")),
		"avant_ymir": noeud("« De la glace qui goutte. » Il fronce ses sourcils blancs. « Et la glace… » Il se tait assez longtemps pour que le feu baisse. « Vous auriez pu gagner », dit-il.",
							ok("temoignage")),
		"berceau": noeud(
			"« On ne le touche pas. » Il se radoucit. « On peut le regarder. Le bois est usé par l'eau, dehors. Dedans, il est usé par une main. »", ok()),
		"vieil_homme": noeud(
			"« Il est encore là ? » Il ne tourne pas la tête vers la porte. « Il gagne avec une question que lui seul peut poser. Ce n'est pas savoir, ça. » Son grand dos s'affaisse un peu. "
			"« Il reviendra. Il revient toujours demander la fin. »", ok()),
	})


def enigme_joute():
	return enigme(E_JOUTE, "La joute de Vafþrúðnir", "deduction", HALLE,
		"« Dans quoi sommes-nous assis ? » Le géant a croisé les mains. Il laisse le temps de regarder, et compte sans doute les battements de votre cœur.",
		{"indices": [
			{"id": "voute", "label": "La voûte", "fait": "Un dôme d'un seul tenant, blanc jauni. De fines lignes en dents de scie le traversent et se rejoignent au sommet, comme des coutures que personne n'aurait cousues."},
			{"id": "mare", "label": "La mare au milieu de la salle", "fait": "Une eau sombre et salée. Elle monte et redescend, lentement, avec un temps d'arrêt. Sur les lèvres, elle a un goût de fer."},
			{"id": "pierres", "label": "Les pierres du foyer", "fait": "Dures, blanches, racines comprises. Certaines ont un trou au milieu, comme en font les vers et le miel."},
			{"id": "berceau", "label": "Le berceau", "fait": "Un tronc creusé, usé par l'eau au-dehors. Il a flotté. Il ne dit rien de la halle, sinon qu'il y est entré."},
			{"id": "feu", "label": "Le feu", "fait": "De la tourbe ordinaire. Le géant en remet sans regarder."},
			{"id": "etagere", "label": "L'étagère aux têtes", "fait": "Des perdants, bien époussetés. L'une d'elles a encore l'air de chercher la réponse."},
		], "conclusions": [
			{"id": "bateau", "label": "« Dans un navire retourné. »"},
			{"id": "montagne", "label": "« Sous une montagne creusée. »"},
			{"id": "corps", "label": "« Dans quelqu'un. »"},
			{"id": "tombe", "label": "« Dans une tombe. »"},
		]},
		{"conclusion": "corps", "indices": ["voute", "mare", "pierres"], "seuil": 3},
		"Le géant décroise les mains. « Dans quelqu'un », répète-t-il. Il lève les yeux vers les coutures de la voûte. « Et dehors, vous étiez dans le même. Asseyez-vous. Maintenant, on peut parler. »",
		"« Non. » Il n'a même pas regardé l'étagère. « Vous parlez trop tôt. Regardez en haut, regardez en bas, regardez ce que le feu ne brûle pas. »",
		[compagnon("paladin", "examen:voute", "J'ai vu des coutures comme celles-là. Sur des têtes. Rasées, et ouvertes."),
		 compagnon("mage", "examen:mare", "Ce n'est pas une marée. Une marée n'hésite pas."),
		 compagnon("guerrier", "examen:pierres", "Moi, j'en ai perdu deux comme ça, à la même bagarre."),
		 compagnon("lettre", "echec", "Il a dit “dans quoi”. Il attend peut-être qu'on lui corrige la question.")],
		[gagne("thrymr")], bouton=False)


# ---------------------------------------------------------------------------------------------
# Hel : Vegtam, Móðguðr, la voyante, Baldr
# ---------------------------------------------------------------------------------------------

def vegtam():
	return pnj_doc(VEGTAM, "Vegtam", "humain", "Un vieux voyageur qui revient du tertre. La réponse ne lui a pas plu.", PORTRAITS[VEGTAM], {
		"accueil": noeud(
			"Un vieil homme redescend du pont, le chapeau à la main, et c'est la première chose qui étonne : il a la moitié du visage dans l'ombre, même sans chapeau. Un grand cheval gris l'attend, et l'on "
			"compte mal ses jambes. « Elle est réveillée », dit-il. « Ce n'est pas un service à lui rendre. »",
			choix("reponse", "« Elle vous a répondu ? »", "reponse"),
			choix("question", "« Vous vouliez me demander quelque chose ? »", "question"),
			choix("fin", "(Le laisser à son cheval.)", "fin")),
		"reponse": noeud(
			"« J'étais venu pour un rêve qu'on fait chez moi. » Il caresse l'encolure du cheval. « J'ai demandé pour qui on couvrait les bancs. Elle m'a dit le nom. » La main s'arrête. « J'ai demandé "
			"encore. On croit que la question d'après sera meilleure. »", ok()),
		"question": noeud(
			"Il vous regarde enfin. « Une porte, dans la glace, tout au fond d'une prison. On vous a dit de la fermer. » Il ne dit pas comment il le sait. « Qu'avez-vous fait ? »",
			*repondre("issue", ("ferme", "rendu")), ok()),
		"ferme": noeud("« Fermé. » Il remet son chapeau, très droit. « Et vous avez entendu quelqu'un de l'autre côté, ou vous avez décidé qu'il n'y avait personne ? »", ok()),
		"rendu": noeud("« Rendu. » Quelque chose bouge au coin de sa bouche. « J'ai connu quelqu'un qui n'a pas su dire non. On l'a mis très haut, et il y est encore. »", ok()),
	})


def modgudr():
	reponses = [
		("ecoute", "« Une mère que tout le monde accusait. Je l'ai écoutée. »", apres(Q_PAROLE), "entendue"),
		("dette", "« Une mère est encore accusée. Je n'ai pas su l'écouter. »", NON(Q_PAROLE), "dette"),
		("scelle", "« J'ai fermé une porte sur ordre. Je veux savoir l'ordre de qui. »", apres(Q_SCELLER), "ordre"),
		("refuse", "« On m'a donné un ordre sans auteur. Je l'ai rendu. »", apres(Q_REFUSER), "ordre"),
	]
	return pnj_doc(MODGUD, "Móðguðr", "inconnu", "Elle garde le pont de Hel, et compte les pas.", PORTRAITS[MODGUD], {
		"accueil": noeud(
			"Le pont est couvert d'or terni, et une grande fille maigre y est assise, les jambes dans le vide. « Hier, cinq compagnies de morts sont passées. Il faisait moins de bruit que toi. » Elle vous "
			"dévisage. « Tu n'as pas la couleur des morts. »",
			choix("passer", "« Je dois passer. »", "pourquoi", condition={"don_recu": False, "passages": {"lieu": TERTRE, "max": 0}}),
			choix("milo", "« Un hobbit, Milo. Il est passé par ici ? »", "milo", condition=apres(CONVOI_LUTECIA)),
			choix("cavalier", "« Le vieil homme au cheval gris ? »", "cavalier"),
			choix("clou", "« J'ai perdu le clou. »", "clou_encore", condition={"don_recu": False, "passages": {"lieu": TERTRE, "min": 1}}),
			choix("fin", "(Reculer du pont.)", "fin")),
		"pourquoi": noeud(
			"« Tout le monde doit passer. Les autres, au moins, ils ont fini. » Elle balance un pied. « Dis-moi pourquoi, toi, avec tes joues rouges. Pas ce que tu cherches. Pourquoi c'est toi. »",
			*[choix(i, lab, suite, condition=c) for i, lab, c, suite in reponses],
			choix("ecrit", "« Je cherche qui a écrit tout cela. »", "refusee"), ok()),
		"refusee": noeud("« Ça, c'est ce que tu cherches. Je t'ai demandé pourquoi c'est toi. » Elle ne bouge pas du milieu du pont. « Recommence. Je ne suis pas pressée. Ici, on n'est jamais pressé. »",
						 ok("pourquoi")),
		"entendue": noeud(
			"Elle ne balance plus le pied. « Écoutée. Jusqu'au bout ? » Elle hoche la tête, lentement. « Alors tu sauras quoi faire de la vieille, là-haut. Elle non plus, on ne l'écoute pas jusqu'au bout. "
			"On prend sa réponse, et on s'en va. »", choix("prendre", "« Laisse-moi passer. »", action={"service": "don"})),
		"dette": noeud(
			"« Tu viens pour une chose que tu n'as pas faite. » Elle vous regarde autrement. « Les morts font ça, d'habitude. Ils s'arrêtent là, au milieu, et ils se rappellent. Toi, tu peux encore redescendre. »", choix("prendre", "« Laisse-moi passer. »", action={"service": "don"})),
		"ordre": noeud(
			"« L'ordre de qui. » Elle répète cela comme une chanson. « Moi, on m'a dit de garder le pont. J'ai regardé derrière moi pour voir qui parlait. » Elle hausse ses épaules pointues. « Si tu trouves, "
			"tu repasseras me le dire ? »", choix("prendre", "« Je repasserai. »", action={"service": "don"})),
		"clou_donne": noeud(
			"Elle arrache un clou d'or à la rambarde, d'un coup de talon, et vous le lance. « Le pont te portera. Marche au milieu. Et fais attention, là-haut, il y en a un "
			"qui sourit. Ne lui propose pas de rentrer chez lui. »", choix("fin", "(Traverser.)", "fin")),
		"clou_lourd": noeud("« Pose quelque chose. Le pont compte ton sac aussi. »", ok()),
		"clou_encore": noeud("« Tout le monde perd tout, ici. » Elle vise une autre planche. « Tu n'en as plus besoin, le pont te connaît. Mais si tu y tiens. »",
							 choix("prendre", "« J'y tiens. »", action={"service": "don"}), ok()),
		"milo": noeud("« Un hobbit. Des petits pas, vite. » Elle ferme les yeux et compte. « Non. Je les ai tous, dans les pieds. Pas lui. » Elle rouvre un œil. « Il y a d'autres ponts, tu sais. »", ok()),
		"cavalier": noeud("« Lui ! Son cheval fait un vacarme. Huit fers. » Elle rit. « Il n'avait pas la couleur non plus. Il m'a dit un nom. Je n'ai pas dit que je ne le croyais pas. »", ok()),
	}, vocation="garde", services={"don": don(CLOU, "clou_donne", "clou_lourd")})


def voyante():
	return pnj_doc(VOYANTE, "La voyante", "inconnu", "Une morte qu'on réveille pour lui demander l'avenir. Elle préférerait qu'on cesse.", PORTRAITS[VOYANTE], {
		"accueil": noeud(
			"Le tertre est ouvert sur le côté, et une vieille femme y est assise, de la neige dans les plis de sa robe. Elle ne se tourne pas. « Encore. La pluie m'a battue, la rosée m'a trempée. J'étais morte "
			"depuis longtemps. J'étais bien. » Ses doigts trouvent votre manche. « Tiède. Au moins, c'est nouveau. »",
			choix("temoignage", "« Qui était là d'abord ? »", "temoignage"),
			choix("cavalier", "« Quelqu'un vous a réveillée avant moi. »", "cavalier"),
			choix("moi", "« Et moi ? »", "moi"),
			choix("fin", "« Rendormez-vous. »", "fin")),
		"temoignage": noeud(
			"« D'abord. » Elle rit, et cela fait un bruit de feuilles. « Neuf arbres. Je les compte pour m'endormir. Celui-ci est le dernier que j'ai vu en graine. J'en ai vu verdir d'autres. Les dieux "
			"changent. » Elle tapote votre manche. « Ils disent toujours qu'ils sont les premiers. En veux-tu savoir davantage ? »",
			choix("preuve", "« Comment vous croire ? »", "preuve"), choix("fin_arbre", "« Et celui-ci finira ? »", "finira"), ok()),
		"preuve": noeud(
			"« Frêne, orme, if. Un dont les feuilles étaient blanches. Un sous la mer. » Elle va jusqu'à neuf sans buter une fois. « Ne me crois pas. Je veux dormir. Quand on veut dormir, on dit aux gens ce qu'il "
			"faut pour qu'ils partent. »", ok("temoignage")),
		"finira": noeud(
			"« Il y a un loup. Il est déjà né. » Elle raconte cela comme on donne un chemin. « Après, il y a de l'herbe. On retrouve des pions d'or dedans, et des enfants se demandent à quoi l'on jouait. » "
			"Elle bâille. « En veux-tu savoir davantage ? »", ok("temoignage")),
		"cavalier": noeud(
			"« Il m'a donné un faux nom. Je lui ai donné une vraie réponse. » Elle tire sur sa robe pour en faire tomber la neige. « Il est resté. Il voulait que je me trompe. Je l'ai renvoyé chez lui. "
			"Personne ne viendra plus me voir ainsi, avant que le loup se détache. Et te voilà. »", ok()),
		"moi": noeud(
			"Elle tourne la tête, pour la première fois. Ses yeux sont pleins de neige. « Toi, il y a un trou. » Un doigt froid se pose au milieu de votre front. « Là. Le jour où tu as pris la route. Je vois avant, je "
			"vois après. » Le doigt appuie un peu. « Je n'ai jamais vu ça. Ne le dis pas aux trois autres, elles seraient vexées. »", ok()),
	}, vocation="lettre")


def baldr():
	return pnj_doc(BALDR, "Baldr", "inconnu", "Celui qu'on pleure. On lui a gardé la meilleure place, et il aimerait qu'on le laisse s'y habituer.", PORTRAITS[BALDR], {
		"accueil": noeud(
			"Près du tertre, devant une halle haute, un homme clair est assis sur un banc couvert d'anneaux. Il vous sourit, et la neige a l'air moins grise autour de lui. « Si vous venez pleurer, la file est de l'autre "
			"côté. »",
			choix("rentrer", "« On vous attend, là-haut. »", "rentrer"),
			choix("gui", "« Que s'est-il passé ? »", "gui"),
			choix("oreille", "« Votre père vous a parlé, sur le bûcher. »", "oreille", condition={"passages": {"lieu": HALLE, "min": 1}}),
			choix("fin", "(Lui laisser son banc.)", "fin")),
		"rentrer": noeud(
			"« Tout a pleuré pour moi. Les pierres. Le fer, quand on le rentre du gel. » Il compte les anneaux de sa manche. « Tout sauf une vieille, dans une grotte. Il fallait tout le monde. » Il lève la main avant "
			"que vous parliez. « S'il vous plaît. N'allez pas la trouver. J'ai mis longtemps à aimer ce banc. »",
			choix("insister", "« Je pourrais lui parler. »", "insister"), ok()),
		"insister": noeud("Il ne sourit plus. Sans le sourire, il est plus jeune. « Ils ont tous dit cela. Et chaque fois, j'ai attendu à la porte. »", ok()),
		"gui": noeud(
			"« Un jeu. Rien ne me blessait. Alors ils lançaient des choses, et l'on riait. » Il montre une petite marque, sous la clavicule. « Mon frère ne voyait pas. On lui a mis une branche dans la main, et on lui a "
			"dit de jouer aussi. » Il referme son col. « Il était si content. »", ok()),
		"oreille": noeud("« Oui. » Il attend, amusé. Il voit bien que vous attendez aussi. « Il a dit quelque chose de très bête. C'était mon père. »", ok()),
	})


# ---------------------------------------------------------------------------------------------
# Asgard : la cour des morts, Grímnir, le trône
# ---------------------------------------------------------------------------------------------

def sinfjotli():
	return pnj_doc(SINFJOTLI, "Sinfjötli", "humain", "Un mort de la cour d'Asgard. Il en est ravi.", PORTRAITS[SINFJOTLI], {
		"accueil": noeud(
			"Un jeune mort au pourpoint ouvert s'essuie les mains sur son voisin. « Un vivant ! Vous restez ? Il y a du sanglier. Il y a toujours du sanglier, et c'est toujours le même ! »",
			choix("jour", "« Vous êtes blessé. »", "jour", condition={"periode": "jour"}),
			choix("nuit", "« Vous n'étiez pas à terre, tout à l'heure ? »", "nuit", condition={"periode": "nuit"}),
			choix("lasse", "« Et cela ne vous lasse pas ? »", "lasse"),
			choix("pere", "« L'homme là-bas, tout seul ? »", "pere"),
			choix("fin", "(Le laisser à la mêlée.)", "fin")),
		"jour": noeud("Il regarde le trou dans son flanc, y passe un doigt. « Ça ? C'est Helgi. Il s'améliore. » Il baisse son pourpoint. « Au coucher, je me lève, je lui sers à boire, et demain c'est mon tour. »", ok()),
		"nuit": noeud("« J'étais mort ! Proprement, au milieu de la cour. » Il lève sa corne vers un homme qui la lui rend. « Et regardez-moi ça. Plus une marque. Dehors, on appelait ça une vie : on n'avait droit qu'à une. »", ok()),
		"lasse": noeud("« De quoi ? » Il a vraiment cherché. « On se bat, on tombe, on se relève, on mange. Vous faites quoi, vous, de vos journées ? »", ok()),
		"pere": noeud("« Sigmundr. Mon père. » La corne redescend. « Il est arrivé avant moi. Il jouait bien, au début. » Il baisse la voix. « Il ne tombe même plus vraiment. Il s'assied. »", ok()),
	}, vocation="guerrier")


def sigmundr():
	return pnj_doc(SIGMUNDR, "Sigmundr", "humain", "Un mort de la cour d'Asgard. Il a cessé de compter.", PORTRAITS[SIGMUNDR], {
		"accueil": noeud(
			"Un vieux guerrier est assis contre une charrette de pierres, les mains ouvertes sur les genoux. Une épée est plantée loin de lui. Il l'a peut-être oubliée. « Attention à vos pieds. On tombe beaucoup, par ici. »",
			choix("compte", "« Vous ne vous battez pas ? »", "compte"),
			choix("charrette", "« Cette charrette ? »", "charrette"),
			choix("hekla", "« Ailleurs, j'ai vu des gardiens se relever ainsi. »", "hekla", condition=apres(Q_DESCENTE)),
			choix("fin", "(S'asseoir un instant, puis partir.)", "fin")),
		"compte": noeud("« J'avais compté jusqu'à dix mille. Les soirs. » Il regarde ses paumes. « Ensuite j'ai perdu le fil, et j'ai recommencé. Et puis un soir, je me suis demandé à qui j'allais donner le chiffre. »", ok()),
		"charrette": noeud(
			"« Celle du maçon. Il a fait le mur en un hiver, avec son cheval. » Il tape du dos contre la roue. « Le mur, là. Celui qu'ils ont bâti tout seuls, quand on les écoute. On lui avait promis un prix. » Il se tait. « "
			"Personne n'est venu chercher la charrette. »", ok()),
		"hekla": noeud("« Ils savaient pourquoi ? » Vous dites que chacun avait son explication. Il hoche la tête longtemps. « Nous, on nous a dit que c'était un honneur. C'en était un. Le premier soir. »", ok()),
	}, vocation="guerrier")


def grimnir():
	return pnj_doc(GRIMNIR, "Grímnir", "humain", "Un vieil homme assis entre deux feux, dans la cour d'Asgard. Il connaît toutes les maisons.", PORTRAITS[GRIMNIR], {
		"accueil": noeud(
			"Entre deux grands feux, un vieil homme en manteau bleu est assis par terre. Les flammes lui roussissent la fourrure, et il ne recule pas. « Prenez garde, c'est chaud. J'ai passé huit nuits comme cela chez quelqu'un, une fois. "
			"On apprend beaucoup sur les gens qui vous laissent entre deux feux. »",
			choix("maisons", "« À qui sont toutes ces maisons ? »", "maisons"),
			choix("temoignage", "« Qui était là d'abord ? »", "temoignage"),
			choix("recits", "« J'ai entendu trois récits. »", "recits",
				  condition={"enigme_resolue": {"id": E_JOUTE}, "passages": {"lieu": TERTRE, "min": 1}}),
			choix("escalier", "« Où mène cet escalier ? »", "escalier", condition={"enigme_resolue": {"id": E_RECITS}}),
			choix("fin", "(S'éloigner des feux.)", "fin")),
		"maisons": noeud(
			"Il les montre du menton, l'une après l'autre. « Celle-là a cinq cent quarante portes. Celle-là, un pilier d'argent. Là, il y a une source, et quelqu'un y boit tous les jours en racontant sa journée. » Il décrit les "
			"poutres, les gonds, une marche qui grince. « On me les a décrites », ajoute-t-il.",
			choix("haute", "« Et la plus haute ? »", "haute"), ok()),
		"haute": noeud("« Celle-là, il y a un courant d'air. » Il tend ses mains au feu. « On y voit loin. Ce n'est pas le même mot que voir bien. »", ok("maisons")),
		"temoignage": noeud(
			"« Nous avons mis les pierres. » Il reprend, sans hâte : « Ils. Ils ont mis les pierres. Il n'y avait ni sable, ni mer, ni herbe. Ils ont soulevé la terre, ils ont dit au soleil où passer. » Il montre le mur, haut, sans une "
			"faille. « Regardez comme c'est ajusté. Cela ne ressemble pas à des gens qui arrivent après les autres. »",
			choix("mur", "« Ils ont bâti ce mur ? »", "mur"), ok()),
		"mur": noeud("L'œil va du mur à la charrette, contre laquelle un mort est assis. « On a payé pour. » Une bûche s'écroule. « On aurait dû payer. »", ok("temoignage")),
		"recits": noeud(
			"« Trois. Et ils ne tiennent pas ensemble, je suppose. » Il prend un tison et trace trois traits dans la cendre. « Chacun a une preuve. Chacun a une raison de mentir. Mettez-les en face. Si vous y arrivez, je connais un "
			"escalier. »", choix("tracer", "(Prendre le tison.)", "fin", enigme=E_RECITS, condition={"enigme_resolue": {"id": E_RECITS, "attendu": False}}), ok()),
		"escalier": noeud("« Au courant d'air. » Il écarte sa braise du pied pour vous laisser passer. « Il est peut-être assis, il est peut-être sorti. Allez voir. »", ok()),
	})


def enigme_recits():
	return enigme(E_RECITS, "Les trois récits", "association", COUR,
		"Trois traits dans la cendre, un par récit. Aucun ne tient avec les deux autres. En face de chacun, mettez ce qui le prouve, et ce qui le gâte.",
		{"gauche": [
			{"id": "geants", "texte": "Les géants d'abord : le monde est un corps."},
			{"id": "avant", "texte": "D'autres mondes d'abord : les dieux changent."},
			{"id": "dieux", "texte": "Les dieux d'abord : ils ont mis les pierres."},
		], "droite": [
			{"id": "oeil", "texte": "Un œil laissé dans une source, et personne à qui le reprocher."},
			{"id": "macon", "texte": "Un mur sans une faille, et une charrette que nul n'est venu chercher."},
			{"id": "berceau", "texte": "Un berceau qui a flotté, et l'âge que personne n'ose contredire."},
			{"id": "sommeil", "texte": "Neuf noms dits sans buter, et l'envie qu'on s'en aille."},
		]},
		{"paires": {"geants": "berceau", "avant": "sommeil", "dieux": "macon"}, "seuil": 3},
		"Les trois traits sont longs pareil. Aucun n'est plus noir que les autres. « Voilà », dit une voix derrière les flammes. « Moi aussi, j'en suis resté là. » Le feu de gauche a baissé. Derrière, un escalier de bois monte le long de "
		"la plus haute maison.",
		"La cendre retombe sur les traits. Ce n'est pas encore cela.",
		[compagnon("lettre", "echec", "Ne cherchez pas lequel est vrai. Cherchez ce que chacun vous a montré en parlant."),
		 compagnon("menestrel", "echec", "Trois chansons sur la même histoire. Écoutez qui se donne le beau rôle."),
		 compagnon("voleur", "echec", "Il y en a un qui doit de l'argent. Ça se voit toujours.")],
		[{"enigme_resolue": {"id": E_JOUTE}}, {"lieu_visite": {"lieu": TERTRE}}])


def odin():
	citations = {
		"mere": ("« La mère sous la mer… »", (
			"« “{mots}” » Il a pris votre voix, presque. « J'ai demandé si cela avait changé quelque chose. Je vous le redemande. » Il n'attend pas. « Moi, j'écoute tout le monde. Cela n'a jamais empêché rien. »",
			"« “{mots}” » Il a pris votre voix, presque. « C'est une réponse honnête. On m'en fait peu. Les gens me disent qu'ils ont manqué de temps. »")),
		"epreuve": ("« Le démon du volcan… »", (
			"« “{mots}” » Un corbeau ricane. « Nous avons cela en commun. J'ai trompé un géant pour une boisson, et une géante pour trois gorgées. Elle pleurait quand je suis parti. »",
			"« “{mots}” » Il fait craquer ses doigts. « Franchement, et de face. J'ai un fils comme cela. On l'aime beaucoup. On ne lui demande pas son avis. »")),
		"issue": ("« L'issue dans la glace… »", (
			"« “{mots}” » Il considère ses propres mains. « Moi, j'ai enchaîné un loup. On m'a dit que c'était sage. Il grandit quand même. »",
			"« “{mots}” » Le silence dure. « On m'en a tendu un, une fois. Pas un sceau, un siège. Je l'ai gardé. »")),
	}
	noeuds = {
		"accueil": noeud(
			"Tout en haut, un siège nu. Un vieil homme y est assis, un œil très clair, l'autre fermé sur rien. Un large chapeau est posé sur l'accoudoir, un manteau roussi sèche au dossier. Deux loups mangent dans sa main ; lui ne mange pas. « "
			"Vous avez mis moins de temps que moi », dit-il.",
			choix("recits", "« Qui était là d'abord ? »", "recits"),
			choix("ecrit", "« C'est vous qui avez écrit ? »", "ecrit"),
			choix("reponses", "« On m'a posé des questions, en chemin. »", "reponses"),
			choix("oeil", "« Que vous a montré cet œil ? »", "oeil"),
			choix("fin_monde", "« Vous savez comment cela finit ? »", "finit"),
			choix("aun", "« Avez-vous répondu à Aun ? »", "aun"),
			choix("gravee", "« J'ai gravé une ligne. »", "gravee", condition=apres(Q_GRAVER)),
			choix("vierge", "« Ma baguette est restée vierge. »", "vierge", condition=apres(Q_VIERGE)),
			choix("fin", "(Le laisser à ses loups.)", "fin")),
		"recits": noeud(
			"« J'ai posé la question avant vous. Plusieurs fois. Sous plusieurs chapeaux. » Il partage un os en deux, avec soin. « Le géant m'a dit : nous. La morte m'a dit : d'autres. Et chez moi, on m'a dit ce qui me ferait plaisir. » L'œil "
			"revient sur vous. « Je n'ai pas mieux. J'espérais que vous auriez mieux. »",
			choix("ou", "« À qui demander, alors ? »", "ou"), ok()),
		"ou": noeud(
			"« Il y a un puits, sous la racine la plus basse. Trois femmes y travaillent. » Il ne montre pas la direction ; un des corbeaux est déjà parti. « J'y suis allé une fois. Elles ne se sont pas levées. » Il a l'air de trouver cela "
			"juste.", choix("fin", "(Redescendre.)", "fin"), ok("recits")),
		"ecrit": noeud(
			"« J'ai donné un œil pour lire. Pas pour écrire. » Il touche l'orbite, comme on vérifie une poche. « Et je suis resté pendu neuf nuits à cet arbre pour connaître les signes. On me les a laissé voir. On ne m'a pas laissé le couteau. »",
			choix("alors", "« Alors que faites-vous ici ? »", "alors"), ok()),
		"alors": noeud(
			"« On s'assied ici. On nourrit les loups, on compte les morts, on attend. » Le plus gros des loups pose la tête sur son genou. « Un autre ferait pareil. » Il se cale contre le dossier, et le bois, sous lui, est creusé à une forme "
			"qui n'est pas tout à fait la sienne.", ok("ecrit")),
		"reponses": noeud(
			"« Et vous y avez répondu. C'est rare. » L'œil brille. « Je les ai retenues. Laquelle vous gêne ? »",
			*[choix(f"{s}_{i}", lab, f"{s}_{i}", condition=apres(q) if oui else NON(q))
			  for s, (lab, _t) in citations.items() for i, (q, oui, _m) in enumerate(REPONSES[s])], ok()),
		"oeil": noeud(
			"Pour la première fois, il est lent. « J'ai regardé dans l'eau, et j'ai vu… » Les loups ont levé la tête. Il pose la main sur l'orbite vide, à plat, et la laisse là. « Non. Je ne l'ai pas compris. Je ne vais pas vous donner une chose que "
			"je n'ai pas comprise. »", ok()),
		"finit": noeud(
			"« Très bien. Il y a un loup. » Ce n'est pas un de ceux-là ; ceux-là ont cessé de mâcher. « Il est né. Je lui ai donné à manger, quand il était petit. On me l'a raconté jusqu'au dernier jour, avec les noms. »",
			choix("mieux", "« Et il vaut mieux le savoir ? »", "mieux"), ok()),
		"mieux": noeud("« Oui. » C'est venu vite. Puis ses doigts retournent à l'orbite, tout seuls. « Oui », redit-il.", ok("finit")),
		"aun": noeud(
			"« Il demandait à vivre. Neuf fois. Il criait mon nom vers le ciel, et il avait déjà le couteau. » Il regarde très loin, par-dessus vous. « En bas, un livre dit que j'ai répondu. Les gardiennes disent que non. » Il attend si longtemps qu'un "
			"loup s'endort. « Je l'ai entendu. Voilà ce que je peux vous dire. Je l'ai entendu neuf fois, et je n'ai pas bougé d'ici. »", ok()),
		"gravee": noeud("« Au couteau. Vous-même. » Il se penche, et on dirait un voisin à une clôture. « On ne me l'a jamais proposé. Vous leur avez demandé, ou elles vous l'ont tendu ? » Il se rassied. « Ne me dites pas ce que dit la ligne. J'irais "
						"la lire. »", ok()),
		"vierge": noeud("« Vierge. » Il cherche dans ce qu'il voit de là-haut, l'œil à demi fermé. « Alors je ne vous verrai pas venir. » Un sourire, enfin, un vrai. « Ce sera bien la première fois qu'on me surprend. »", ok()),
	}
	for s, (_lab, textes) in citations.items():
		for i, ((_q, _oui, mots), texte) in enumerate(zip(REPONSES[s], textes)):
			noeuds[f"{s}_{i}"] = noeud(texte.replace("{mots}", mots), ok("reponses"))
	return pnj_doc(ODIN, "Odin", "inconnu", "Il est assis sur le plus haut siège. Il répond, et il ne décide pas. On ne le combat pas.", PORTRAITS[ODIN], noeuds)


# ---------------------------------------------------------------------------------------------
# Le puits d'Urd : les baguettes, le choix, la main de trop
# ---------------------------------------------------------------------------------------------

# Le village, tel qu'il est gravé, selon la raison du départ. Le jour du départ, lui, n'y est jamais.
VILLAGES = {
	"pillage": "Des foins, un gué, des toits. Puis une entaille plus large que les autres, noircie. Elle a gravé le feu.",
	"famine": "Des semailles, des semailles, des semailles. Les entailles rapetissent d'une année sur l'autre. Elle a gravé jusqu'au dernier grain.",
	"exil": "Des noces, une grange, un banc devant une porte. Puis une réunion, le soir, où tout le monde baisse les yeux. Elle a gravé les yeux.",
	"secret": "Des foires, des hivers, une lampe allumée tard. Elle a gravé la lampe. Elle n'a pas gravé qui la tenait.",
	None: "Des pluies, des marchés, un chien. Un matin comme les autres. Elle a gravé le matin.",
}
# Trois lignes par raison : vraies toutes les trois, et aucune ne change le fait.
LIGNES = {
	"pillage": ("Le feu est venu, et nous étions là.", "Quelqu'un a mis le feu.", "J'ai couru. J'ai entendu les autres courir."),
	"famine": ("Il restait un pain. Je l'ai laissé.", "La terre s'est tue, et j'ai pris la route.", "J'avais faim. Les autres aussi."),
	"exil": ("On m'a montré la route.", "Ils avaient tort.", "Ils avaient peut-être raison."),
	"secret": ("Je sais pourquoi.", "Quelqu'un d'autre le sait.", "Je n'ai rien dit."),
	None: ("Un matin, j'ai pris la route.", "Personne ne me l'a demandé.", "Je me rappelle le temps qu'il faisait."),
}


def urd():
	noeuds = {
		"accueil": noeud(
			"La première est assise au bord du puits, une baguette entre les genoux. Elle est vieille, ou bien c'est la lumière. Le couteau va, un copeau tombe dans l'eau blanche. « Un instant », dit-elle. Elle finit son entaille, souffle dessus, "
			"et la pose avec les autres. Il y en a jusqu'à la voûte. « Voilà. »",
			choix("ecrit", "« C'est vous qui écrivez ? »", "ecrit"),
			*[choix(f"moi_{r or 'aucune'}", "« Il y en a une pour moi ? »", f"village_{r or 'aucune'}", condition={"intro_raison": r}) for r in RAISONS],
			choix("reprendre", "« J'ai perdu la baguette vierge. »", "vierge", condition=dict(SANS_CHOIX, don_recu=False, **{"passages": {"lieu": PUITS, "min": 2}})),
			choix("laisser", "« Je la laisse comme elle est. »", "propose", condition=dict(H.libre_de_l_autre(Q_GRAVER), apport_offert=True, don_recu=True)),
			choix("remettre", "Lui rendre la baguette vierge.", condition={"apport_possible": True, **pendant(Q_VIERGE)},
				  action={"service": "apport", "op": "remettre"}),
			choix("main", "« Et ces signes-là, dessous ? »", "main"),
			choix("apres_vierge", "« Ma place est toujours vide ? »", "apres_vierge", condition=apres(Q_VIERGE)),
			choix("apres_gravee", "« Vous avez vu ma ligne ? »", "apres_gravee", condition=apres(Q_GRAVER)),
			choix("fin", "(La laisser à son couteau.)", "fin")),
		"ecrit": noeud(
			"« Je grave ce qui a eu lieu. » Elle prend une autre baguette. « Celle du milieu grave ce qui a lieu, elle n'a jamais le temps de parler. La petite grave ce qui doit suivre, et elle rature. » Le couteau reprend. « On ne décide pas. On "
			"ne se trompe pas non plus. C'est du bois. »",
			choix("ordres", "« À Rome, on m'a lu des ordres. »", "ordres"), ok()),
		"ordres": noeud("« Gravés ? » Elle s'intéresse, d'un coup, comme un tonnelier à qui l'on parle d'un autre tonnelier. « Dans quoi ? » Vous dites : des ailes. Elle fait la moue. « Ça ne tient pas, la plume. Il doit falloir relire "
						"tout le temps. »", ok("ecrit")),
		"route": noeud(
			"« Ici, la route. » Une baguette longue, noueuse, reprise dix fois. Des villes, des portes, une montagne qui fume, un escalier qui monte en descendant. Elle la fait tourner sous vos yeux sans la lâcher. « Vous usez du bois, vous. »",
			choix("milo", "« Et celle-ci, toute petite ? »", "milo", condition=apres(CONVOI_LUTECIA)),
			choix("depart", "« Il en manque une. Entre les deux. »", "depart")),
		"milo": noeud(
			"Une baguette fine, taillée d'un trait rapide. Un convoi, une carte, un hobbit qui parle trop. Les entailles s'arrêtent avant le bout du bois. Il reste trois doigts de lisse. « Milo », lit-elle. Elle ne dit rien d'autre, et elle ne la "
			"range pas tout de suite.", choix("depart", "« Il en manque une. Entre le village et la route. »", "depart")),
		"depart": noeud(
			"Elle cherche. Elle passe la main derrière le rang, sort une baguette, la tourne, la retourne. Lisse. Pas un trait. Ses sœurs se sont arrêtées d'arroser. « On ne l'a pas oubliée », dit Urd. Elle l'approche de ses yeux. « On n'a rien vu. »",
			choix("parti", "« Je suis pourtant là. »", "parti")),
		"parti": noeud(
			"« Oui. C'est arrivé. » Elle vous croit sans discuter. « Nous étions là, toutes les trois, ce jour-là comme les autres. Il y a le village. Il y a la route. Entre les deux, il y a vous, et nous n'avons rien vu. »",
			choix("vierge", "« Que fait-on d'une baguette vide ? »", "vierge")),
		"vierge": noeud(
			"« D'habitude ? Il n'y en a pas. » Elle échange un regard avec la plus jeune. « Vous pouvez la graver. C'est votre jour, après tout. Skuld vous prêtera son couteau, et elle se lira comme les autres. Ou vous me la rendez comme elle est. "
			"Dans les deux cas, on n'y revient pas. »",
			choix("prendre", "Prendre la baguette.", condition=dict(SANS_CHOIX, don_recu=False), action={"service": "don"}), ok()),
		"donnee": noeud("Elle ne pèse rien. Le bois est tiède d'un côté, froid de l'autre. « Prenez votre temps », dit Urd, et ses deux sœurs ont l'air de trouver la formule drôle.",
						choix("fin", "(La garder en main.)", "fin"), ok()),
		"trop_lourd": noeud("« Vous avez les bras pleins. Elle attendra. Elle a attendu jusqu'ici. »", ok()),
		"propose": noeud(
			"Le couteau s'arrête. « Personne ne l'écrira. Ni nous, ni vous. » Elle tend la main, mais pas tout à fait jusqu'à vous. « Si un jour quelqu'un dit que cela n'a pas eu lieu, vous n'aurez rien à lui montrer. Et l'on ne revient pas là-dessus. »",
			accepter("« Je sais ce qui a eu lieu. »"), choix("plus_tard", "« Laissez-moi réfléchir. »", "accueil")),
		"accepte": noeud(
			"« Bien. » La main est là, ouverte. Des copeaux collent à la paume.",
			choix("rendre", "Lui rendre la baguette vierge.", condition={"apport_possible": True}, action={"service": "apport", "op": "remettre"}),
			choix("attendre", "(La garder encore.)", "fin")),
		"partiel": noeud("« Celle-là, ce n'est pas la vôtre. »", ok()),
		"remis": noeud(
			"Elle la prend, la lisse du pouce, et la remet à sa place, entre le village et la route. On la voit très bien : elle est la seule à prendre la lumière. « Il faudra vous en souvenir vous-même », dit-elle.",
			choix("fin", "(Regarder la place vide.)", "fin")),
		"main": noeud(
			"Elle suit votre doigt. Sous le rang le plus bas, là où le bois est noir, d'autres signes : serrés, tout en angles, trois traits, une boucle, un point. Les entailles des sœurs passent par-dessus. « Ah. Ça. » Elle remet le rang en place. "
			"« Pas de nous. »",
			*[choix(f"signes_{s}", lab, "signes", condition=apres(q)) for s, q, lab in RECONNU],
			choix("de_qui", "« De qui, alors ? »", "de_qui"), ok()),
		"signes": noeud("« Ailleurs aussi ? » Les trois se regardent. Verdandi a cessé de graver, et c'est la première fois : une goutte reste suspendue au bord du puits. Puis le couteau reprend, un peu plus vite. « Alors ils ont beaucoup voyagé, dit Urd. Ou "
						"alors c'est nous. »", ok("main")),
		"de_qui": noeud("« Le bois en avait déjà quand nous nous sommes assises. » Elle essuie sa lame. « Vous demandez qui a commencé. Nous aussi, on a cherché. Une fois. Ensuite il y avait du travail. »", ok("main")),
		"apres_vierge": noeud("« Elle y est. » Elle la montre sans la toucher. « Je passe à côté tous les jours. C'est la seule que je regarde. »", ok()),
		"apres_gravee": noeud("« Vous appuyez trop fort. » Elle a pourtant mis la baguette bien droite, entre le village et la route. « Je ne l'aurais pas dit comme cela. Mais je n'y étais pas. »", ok()),
	}
	for r, texte in VILLAGES.items():
		noeuds[f"village_{r or 'aucune'}"] = noeud(
			"« Tout le monde en a. » Elle remonte le long du rang, sans hésiter, et vous met une baguette sous les yeux. Vous ne savez pas lire ces signes. Vous les comprenez quand même. " + texte + " « Le village », dit-elle.",
			choix("route", "« Et ensuite ? »", "route"))
	return pnj_doc(URD, "Urd", "inconnu", "Elle grave ce qui a eu lieu.", PORTRAITS[URD], noeuds, vocation="atelier",
		services={"don": don(BAGUETTE, "donnee", "trop_lourd"),
				  "apport": {"offre": offre(Q_VIERGE, "La place vide",
					  "Au puits d'Urd, le jour de votre départ n'est écrit nulle part. Rendez la baguette vierge à Urd, comme elle est : personne ne l'écrira. Ce choix est définitif ; on peut encore la porter à Skuld pour la graver.",
					  BAGUETTE, 0), "noeuds": NOEUDS_APPORT}})


def verdandi():
	return pnj_doc(VERDANDI, "Verdandi", "inconnu", "Elle grave ce qui a lieu, et n'a pas le temps.", PORTRAITS[VERDANDI], {
		"accueil": noeud(
			"La deuxième ne lève pas les yeux. Son couteau ne s'arrête jamais, et les copeaux font un tas autour de ses pieds. « Vous entrez. Vous regardez les copeaux. Vous ouvrez la bouche », dit-elle en gravant.",
			choix("arreter", "« Vous ne vous arrêtez jamais ? »", "arreter"),
			choix("arroser", "« À quoi sert cette eau ? »", "arroser"),
			*[choix(f"copeau_{s}", "« Je peux prendre un copeau ? »", "copeau", condition=dict(apres(q), don_recu=False))
			  for s, q in (("gravee", Q_GRAVER), ("vierge", Q_VIERGE))],
			choix("fin", "(Ne pas la déranger.)", "fin")),
		"arreter": noeud("« Si je m'arrête… » Le couteau ralentit. La goutte qui tombait de la racine ralentit aussi. Elle reprend. « Vous voyez. »", ok()),
		"arroser": noeud("« Il est rongé par en bas. Il est brouté par en haut. Nous arrosons. » Trois entailles, sèches. « Vous attendez que je dise pourquoi. Je ne le dis pas. Vous hochez la tête. »", ok()),
		"copeau": noeud("« Vous choisissez celui du dessous. » Elle l'a dit avant que votre main bouge. « Tout le monde prend celui du dessous. Il est plus vieux. »",
						choix("prendre", "Prendre le copeau.", action={"service": "don"}), ok()),
		"copeau_pris": noeud("Un éclat long comme le doigt. D'un côté, l'entaille fraîche. De l'autre, des signes en angles, presque effacés. « Vous le rangez. Vous vous levez. » Le couteau ne s'est pas arrêté. « Bonne route. »",
							 choix("fin", "(Se lever.)", "fin")),
		"copeau_lourd": noeud("« Vous cherchez une place dans votre sac. Vous n'en trouvez pas. »", ok()),
	}, vocation="atelier", services={"don": don(COPEAU, "copeau_pris", "copeau_lourd")})


def skuld():
	noeuds = {
		"accueil": noeud(
			"La troisième est la plus jeune. Elle grave vite, s'arrête, plisse le nez, gratte tout et recommence. « Ne regardez pas, ce n'est pas fini. » Elle cache la baguette contre elle. « Celle-là, ce n'est pas la vôtre, de toute façon. »",
			choix("rature", "« Vous raturez l'avenir ? »", "rature"),
			choix("graver", "« Prêtez-moi votre couteau. »", "propose", condition=dict(H.libre_de_l_autre(Q_VIERGE), apport_offert=True)),
			choix("ligne", "« Je grave ma ligne. »", "accepte", condition={"apport_possible": True, **pendant(Q_GRAVER)}),
			choix("rappel", "« Pour la baguette… »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("main", "« Ces signes, sous les autres ? »", "main"),
			choix("apres_gravee", "« Où est ma ligne ? »", "apres_gravee", condition=apres(Q_GRAVER)),
			choix("apres_vierge", "« Je l'ai rendue lisse. »", "apres_vierge", condition=apres(Q_VIERGE)),
			choix("fin", "(La laisser recommencer.)", "fin")),
		"rature": noeud("« “Ce qui doit suivre”, dit ma sœur. » Elle souffle sur la poussière de bois. « Il ne suit pas toujours. Alors je gratte. » Le bois est très mince, à force. « Ne lui dites pas. »", ok()),
		"propose": noeud(
			"« Vous savez tenir ça ? » Elle vous regarde les mains. « Une ligne. Pas deux. Après, je la range, et elle se lira. Par n'importe qui. Et on n'y revient pas. » Elle se penche. « Vous n'avez pas à écrire tout ce qui s'est passé. Personne ne le "
			"fait. »", accepter("« Donnez. »"), choix("plus_tard", "« Pas encore. »", "accueil")),
		"accepte": noeud(
			"Le couteau est petit, le manche usé par des doigts plus fins que les vôtres. La baguette attend. Les deux autres font semblant de travailler.",
			*[choix(f"ligne_{r or 'aucune'}_{i}", f"Graver : « {mots} »", f"ligne_{r or 'aucune'}_{i}", condition={"intro_raison": r, "apport_possible": True})
			  for r in RAISONS for i, mots in enumerate(LIGNES[r])],
			choix("attendre", "(Reposer le couteau.)", "fin")),
		"rappel": noeud("« Il faut la baguette, pour graver. » Elle montre sa sœur aînée du bout de la lame. « Demandez-lui. Elle ne perd rien. »", ok()),
		"partiel": noeud("« Ce n'est pas celle-là. »", ok()),
		"remis": noeud(
			"Elle lit. Ses lèvres bougent. Elle ne plisse pas le nez. Elle va la ranger elle-même, sur la pointe des pieds, entre le village et la route, et la pousse du doigt jusqu'à ce qu'elle soit au même niveau que les autres. « Voilà. Elle se "
			"lira. »", choix("fin", "(Rendre le couteau.)", "fin")),
		"main": noeud("Elle continue d'arroser, sans se retourner. « C'était là quand on a commencé. » L'eau blanche descend dans les angles, et les remplit. « Quand j'étais petite, je mettais mon doigt dedans. » Elle réfléchit. « Je n'ai jamais été petite. "
					  "C'est drôle, que je dise ça. »", ok()),
		"apres_gravee": noeud("« Avec les autres. » Elle montre le rang, vite, et remet sa main devant. « Je ne la lis pas à voix haute. Je ne sais pas qui écoute. »", ok()),
		"apres_vierge": noeud("« Je sais. » Elle fait tourner son couteau. « Je n'ai rien, moi, derrière une baguette vide. Je ne peux pas écrire la suite. » Elle a l'air de quelqu'un à qui l'on vient de dire que la moisson est rentrée. « Vous me direz ? »", ok()),
	}
	for r, lignes in LIGNES.items():
		for i, mots in enumerate(lignes):
			noeuds[f"ligne_{r or 'aucune'}_{i}"] = noeud(
				f"La lame accroche, puis file. « {mots} » Le copeau tombe dans l'eau blanche et ne fait pas de rond. Ce n'est pas tout. C'est une ligne.",
				choix("ranger", "Lui tendre la baguette gravée.", condition={"apport_possible": True}, action={"service": "apport", "op": "remettre"}),
				choix("gratter", "Gratter le bois, et recommencer.", "accepte"))
	return pnj_doc(SKULD, "Skuld", "inconnu", "Elle grave ce qui doit suivre, et rature.", PORTRAITS[SKULD], noeuds, vocation="atelier",
		services={"apport": {"offre": offre(Q_GRAVER, "Une ligne de votre main",
			"Au puits d'Urd, le jour de votre départ n'est écrit nulle part. Gravez-le vous-même sur la baguette vierge, avec le couteau de Skuld : elle se lira comme les autres. Ce choix est définitif ; on peut encore la rendre lisse à Urd.",
			BAGUETTE, 0), "noeuds": NOEUDS_APPORT}})


# ---------------------------------------------------------------------------------------------
# Objets
# ---------------------------------------------------------------------------------------------

def objets():
	galet = "Un galet noir, qui reste mouillé. Þóra l'a remonté du puits d'Uppsala contre "
	return [
		item(GALETS[RELEVE], "Galet du puits", galet + "la copie du relevé de Mu. En le tenant de biais, on y devine une ligne de côte.", icon="🪨"),
		item(GALETS[CACHET], "Galet du puits", galet + "le cachet aux clés de Rome. Il a exactement le poids du plomb.", icon="🪨"),
		item(GALETS[CARTE], "Galet du puits", galet + "une carte d'aventurier aux coins mous. Un des bords est usé comme par un pouce.", icon="🪨"),
		item(CLOU, "Clou du pont de Gjöll", "Un clou d'or terni, arraché à la rambarde. Le pont de Hel porte qui le tient.", icon="📌"),
		item(BAGUETTE, "Baguette vierge", "Une baguette de frêne lisse, sans un trait. Sa place est entre un village et une route. Skuld peut la graver, Urd peut la reprendre.", icon="🪵"),
		item(COPEAU, "Copeau du puits d'Urd", "Un éclat de bois long comme le doigt. D'un côté, une entaille fraîche. De l'autre, des signes en angles, usés presque lisses.", icon="🪵"),
		item(ECORCE, "Écorce mordue", "Une plaque d'écorce où un serpent a mis les dents, avec application. Un écureuil saurait la lire.", icon="🪵", poids=0.5),
	]


# ---------------------------------------------------------------------------------------------
# Lieux, salles, liaisons
# ---------------------------------------------------------------------------------------------

def les_lieux():
	tags = ["yggdrasil"]
	g = lambda cle, nom, desc: [H.present_gardien(cle, nom, desc)]  # noqa: E731
	eau = barriere("L'eau est noire et ne montre que le ciel. Þóra n'a pas bougé de la margelle : le puits attend quelque chose de vous.",
				   apres(Q_SOMMET),
				   {"ou": [{"item": {"item": i}} for i in GALETS.values()] + [{"lieu_visite": {"lieu": PIED}}, {"event": {"id": BLOT}}]})
	pied = lieu(PIED, "Le pied de l'arbre",
		"Les marches descendaient dans l'eau, et vous êtes au sec, entre des racines hautes comme des maisons. L'écorce est rongée, grise, par endroits à nu. Très loin au-dessus, quelque chose goutte. Entre deux racines, un trou de lumière.",
		parent=ENCLOS, acces=eau, tags=tags,
		pnj=[present(AELIS_ARBRE, "Aélis", "Aélis, assise entre deux racines, un compas à la main."),
			 present(RATATOSK, "Ratatosk", "Un écureuil roux, la tête en bas, qui vous a déjà remarqué.")])
	col = espace(COL, "Le col de Jötunheim", "Un col entre deux montagnes blanches. Les congères ont des épaules. Le vent s'arrête de temps en temps, comme pour écouter.", tags + ["neige"],
		pnj=g("thrymr", "Þrymr", "Un géant de givre assis en travers du passage."))
	halle = lieu(HALLE, "La halle de Vafþrúðnir",
		"Une halle blanche sans une poutre, d'un seul tenant. Au milieu, une mare sombre et un berceau vide. Il fait chaud. Les murs ont l'air de respirer, mais c'est sans doute la fumée.",
		acces=barriere("Þrymr tient toujours le col.", gagne("thrymr")), tags=tags + ["interieur"],
		pnj=[present(VAFTHRUDNIR, "Vafþrúðnir", "Un très vieux géant courbé sous sa propre voûte, un doigt sur le bord d'un berceau."),
			 present(GAGNRADR, "Gagnráðr", "Un vieil homme au large chapeau, assis dehors, sur la marche.", [AVANT_TRONE])])
	rive = espace(RIVE, "La rive de Gjöll", "Une rive de galets noirs, au bord d'une eau qui fait un bruit de lames. Des milliers de pas y sont marqués, tous dans le même sens.", tags + ["riviere"],
		pnj=g("garm", "Garm", "Un chien immense, couché, le poitrail rouge jusqu'aux pattes."))
	pont = lieu(PONT, "Le pont de Gjöll", "Un pont couvert, tout d'or terni. Il sonne sous vos semelles. Sous celles des ombres qui vous dépassent, il ne fait aucun bruit.",
		acces=barriere("Le chien est couché en travers du chemin.", gagne("garm")), tags=tags,
		pnj=[present(MODGUD, "Móðguðr", "Une grande fille maigre, assise au milieu du pont, les jambes dans le vide."),
			 present(VEGTAM, "Vegtam", "Un vieil homme qui redescend, le chapeau à la main, menant un cheval gris.", [AVANT_TRONE])])
	tertre = lieu(TERTRE, "Le tertre de l'est", "Un tertre ouvert sur le flanc, à l'est d'une halle haute dont les portes ne ferment pas. La neige tombe et ne fait pas de tas. À l'intérieur de la halle, on a couvert un banc d'anneaux.",
		acces=barriere("Móðguðr est assise au milieu du pont. « Dis-moi d'abord pourquoi. »",
					   {"ou": [{"item": {"item": CLOU}}, {"lieu_visite": {"lieu": TERTRE}}]}), tags=tags,
		pnj=[present(VOYANTE, "La voyante", "Une vieille femme assise dans son propre tertre, de la neige dans les plis de sa robe."),
			 present(BALDR, "Baldr", "Un homme clair, sur un banc, qui sourit à la neige.")])
	bifrost = espace(BIFROST, "Le bout du pont d'Asgard", "Le pont finit sur des îles de roche, au milieu du ciel. Il a trois couleurs, et la rouge est chaude. D'ici, l'arbre est vert jusqu'en bas.", tags + ["ciel"],
		pnj=g("heimdall", "Heimdall", "Un homme de profil, la tête penchée, un cor à la hanche."))
	cour = lieu(COUR, "La cour des morts", "Une cour immense devant des maisons au toit de boucliers. Le jour, on s'y bat, et ceux qui tombent rient encore. La nuit, on relève les bancs, et les mêmes se passent le sel. Un mur sans une faille ferme le tout.",
		acces=barriere("Le veilleur tient le bout du pont.", gagne("heimdall")), tags=tags,
		pnj=[present(SINFJOTLI, "Sinfjötli", "Un jeune mort au pourpoint ouvert, hilare."),
			 present(SIGMUNDR, "Sigmundr", "Un vieux guerrier assis contre une charrette de pierres."),
			 present(GRIMNIR, "Grímnir", "Un vieil homme en manteau bleu, assis par terre entre deux feux.", [AVANT_TRONE])])
	hlid = lieu(HLID, "Hliðskjálf", "Un escalier de bois, une porte basse, puis plus rien que du vent et un siège. D'ici on voit tout : le col blanc, la rive noire, des côtes, des forêts, et pas un seul mur.",
		acces=barriere("L'escalier monte derrière les feux. Un vieil homme vous regarde venir : il attend trois récits, et ce que valent les trois.",
					   {"ou": [{"enigme_resolue": {"id": E_RECITS}}, {"lieu_visite": {"lieu": HLID}}]}), tags=tags,
		pnj=[present(ODIN, "Odin", "Un vieil homme sur le plus haut siège, deux loups à ses pieds.")])
	puits = lieu(PUITS, "Le puits d'Urd", "Sous la plus basse racine, une salle ronde, un puits d'eau blanche. Des baguettes entaillées tapissent les murs jusqu'à la voûte, serrées comme des tuiles. Trois couteaux travaillent. On n'entend que cela.",
		acces=barriere("Une racine ferme le passage. Personne, ici, ne vous a encore dit où elles travaillent.", {"lieu_visite": {"lieu": HLID}}), tags=tags + ["interieur"],
		pnj=[present(URD, "Urd", "La première, une baguette entre les genoux."),
			 present(VERDANDI, "Verdandi", "La deuxième, qui n'arrête pas de graver."),
			 present(SKULD, "Skuld", "La troisième, la plus jeune, qui rature.")])
	racine = espace(RACINE_BASSE, "La racine rongée", "Le bois est à vif, humide, creusé de sillons larges comme un bras. Le bruit de mâchoire vient de partout à la fois.", tags + ["sous-terrain"],
		pnj=g("nidhoggr", "Níðhöggr", "Une tête longue comme un traîneau, des fibres vertes entre les dents."))
	return [pied, col, halle, rive, pont, tertre, bifrost, cour, hlid, puits, racine]


def les_salles():
	tags = ["donjon", "yggdrasil"]
	salles = [H.salle("thrymr", "Þrymr, au col", tags + ["neige"]), H.salle("garm", "Garm, sur la rive", tags),
			  H.salle("heimdall", "Heimdall, au bout du pont", tags + ["ciel"]), H.salle("nidhoggr", "Níðhöggr, sous la racine", tags)]
	donjons = [H.donjon("thrymr", "Le col de Þrymr", "Jötunheim : le passage vers la halle de Vafþrúðnir."),
			   H.donjon("garm", "Le seuil de Garm", "Hel : la rive, avant le pont."),
			   H.donjon("heimdall", "Le guet de Heimdall", "Asgard : le bout du pont."),
			   H.donjon("nidhoggr", "Le repas de Níðhöggr", "La plus basse racine. On peut le chasser une heure.")]
	for d in donjons:  # musique : celle de H.donjon est une cave
		if d["_id"] != "donjon:combat_de_nidhoggr":
			d.pop("musique", None)
			d.pop("musique_volume", None)
	return salles + donjons


def les_liens():
	p, z = PORTES, (0, 0)
	return [
		lien(ENCLOS, z, "Descendre les marches du puits", PIED, "Remonter par le puits d'Uppsala"),
		lien(PIED, z, "Suivre la racine du froid, vers Jötunheim", COL, "Revenir au pied de l'arbre", pos_b=p[COL]["entree"]),
		lien(COL, p[COL]["sortie"], "Entrer dans la halle du géant", HALLE, "Ressortir au col"),
		lien(PIED, z, "Suivre la racine du noir, vers Hel", RIVE, "Revenir au pied de l'arbre", pos_b=p[RIVE]["entree"]),
		lien(RIVE, p[RIVE]["sortie"], "Monter sur le pont d'or", PONT, "Redescendre sur la rive"),
		lien(PONT, z, "Traverser jusqu'au tertre", TERTRE, "Revenir sur le pont"),
		lien(PIED, z, "Grimper à la branche, vers Asgard", BIFROST, "Redescendre au pied de l'arbre", pos_b=p[BIFROST]["entree"]),
		lien(BIFROST, p[BIFROST]["sortie"], "Entrer dans la cour", COUR, "Ressortir sur le pont"),
		lien(COUR, z, "Monter l'escalier de la plus haute maison", HLID, "Redescendre dans la cour"),
		lien(PIED, z, "Descendre sous la plus basse racine", PUITS, "Remonter au pied de l'arbre"),
		lien(PIED, z, "Suivre le bruit de mâchoire", RACINE_BASSE, "Revenir au pied de l'arbre", pos_b=p[RACINE_BASSE]["entree"]),
	]


# ---------------------------------------------------------------------------------------------
# Assemblage
# ---------------------------------------------------------------------------------------------

RELUS = (THORA, GANGLERI, MAELYS, AELIS_ROME, METATRON, ENCLOS, AUBERGE, DISTING, SAINT_ANGE)
REQUIS = RELUS + (UPPSALA, RELEVE, CACHET, CARTE, RAMEAU, "espece:hrimthurs", "espece:loup_geant", "espece:aigle_geant", "espece:serpent_geant")


def images_a_jour(docs):
	"""L'image provisoire que la base porte encore cède à la définitive dès qu'elle est au dépôt."""
	provisoires = {k: (p, d) for k, (d, p) in IMAGES.items() if d != p and _au_depot(d)}
	salles = {sid: eid for sid, eid, *_ in GARDIENS.values()}
	for doc in docs:
		p, d = provisoires.get(salles.get(doc["_id"], doc["_id"]), (None, None))
		for champ in ("image", "portrait"):
			if p and doc.get(champ) == p:
				doc[champ] = d
		for e in doc.get("pnj") or [] if doc.get("type") == "lieu" else []:
			p2, d2 = provisoires.get(e.get("character"), (None, None))
			if p2 and e.get("portrait") == p2:
				e["portrait"] = d2
	return docs


def generer(par_id, rangs_fn=None):
	manquants = [i for i in REQUIS if i not in par_id]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	relus = [thora(par_id[THORA]), gangleri(par_id[GANGLERI]), maelys(par_id[MAELYS]),
			 reprendre(par_id[AELIS_ROME], P.aelis(), ("lisait", "apres", "nord")),
			 reprendre(par_id[METATRON], P.metatron(), ("qui_sait", "couteau"))] + images_a_jour(presences(par_id))
	neufs = (les_lieux() + [aelis_uppsala(), aelis_arbre(), huld(), ratatosk()] + les_gardiens()
			 + [gagnradr(), vafthrudnir(), vegtam(), modgudr(), voyante(), baldr(), sinfjotli(), sigmundr(), grimnir(), odin(), urd(), verdandi(), skuld(),
				enigme_joute(), enigme_recits(), grand_blot()] + les_salles() + les_liens() + objets())
	neufs = H.garder_grilles_de_la_base(H.garder_portes_de_la_base(H.garder_lieux_de_la_base(neufs, par_id), par_id), par_id)
	return M.docs_monstres(par_id, rangs_fn) + relus + images_a_jour(neufs)


def controler(docs, par_id):
	fautes = V.controler(docs, par_id) + H.controler_portes(docs, par_id) + P.fautes_images(docs)
	fautes += [f"{BLOT} : {f}" for f in calendrier.fautes_event(grand_blot())]
	fautes += [f"{m[1]} : {m[2]}" for m in lint_dialogues.scenes_coupees(docs)]
	return fautes


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", len([d for d in docs if d["_id"] not in par_id]), "· retouchés :",
		  ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	provisoires = [k for k, (d, p) in IMAGES.items() if d != p and image_de(k) == p]
	print(f"Images provisoires : {len(provisoires)} (dev/gen_images_yggdrasil.py)")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
