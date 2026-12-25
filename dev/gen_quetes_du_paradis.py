#!/usr/bin/env python
# dev/gen_quetes_du_paradis.py
# L'arc du Paradis (rang S), de Rome à Métatron et retour (Auteur, 22/12/2026).
# Conception : docs/plan_paradis.md ; récit canon : docs/lore/cites/20260820_decrire_rome_dans_telluris.md
# § La porte de Saint-Pierre.
#
#   L'appel (rang A) : Gizurr remet le cachet aux clés après la descente de l'Hekla ; Ísleifr, à la commanderie de
#     Reykjavik, montre la malédiction. Rome s'atteint par la route ou par trois portails (Saint-Ange ↔ Jérusalem,
#     Panthéon ↔ Athènes, Sainte-Sophie ↔ Rome) que Notre-Dame tire d'elle-même (utils/portails.py).
#   L'épreuve — deux apports exclusifs, 800 XP : les jeux du Colisée (Grégoire ; salle gardée de Spiculus) ou la
#     voix de Marozia (Hilaire ; énigme d'association chez Albéric, puis la tablette de Marozia).
#   Facultatives : la fin du récit, l'ange du mausolée, la grotte de la Louve ; la porte du Capitole reste close.
#   La porte (rang S à Rome OU à Lutècia) : nécropole, mur rouge (association), Pierre et son livre.
#   Le tribunal : quatre espaces chaînés comme l'Hekla (mêmes constructeurs), gardés par Gabriel, Raphaël, Uriel et
#     Michel ; au sommet Métatron, qui LIT et n'a pas écrit. Dialogue seul.
#   Le choix définitif : le sceau de l'issue, posé devant Métatron (sceller) ou rendu à Michel (refuser) — deux
#     apports exclusifs sans XP, lus partout par `quete_reussie`. Scellée : l'issue du Cocyte passe par un lieu
#     intermédiaire qui se ferme. Refusée : Michel barre la porte de la cité à CHAQUE montée.
#   Le retour : Aélis, à Saint-Ange (1 600 XP, sommet et récit en une quête) ; la malédiction serre la gorge.
#
#   Influence (moteur utils/influence.py) : Marozia (Albéric) contre Pétronille (Fabia). ⚠️ Aucune condition ne lit
#   l'étape d'influence : l'épreuve B est donc une quête, et `souvenirs` la transforme en opinion.
#   Hénoch : Métatron FUT Hénoch (Auteur, 22/12) — aucun texte du jeu ne le nomme ; rumeur chez Uriel, faille dans
#   le livre de Pierre (il n'y a pas de ligne).
#
# Constructeurs, gardes et contrôles : ceux de dev/gen_quetes_de_l_hekla.py, chargé en instance PRIVÉE dont les
# globales (GARDIENS, ESPACES, IMG…) sont remplacées. Bestiaire : dev/gen_monstres_paradis.py.
# Images : `IMAGES` = (définitive, provisoire) ; la définitive est prise dès qu'elle est au dépôt
# (dev/gen_images_paradis.py), la provisoire en base lui cède alors. Grilles : relevées sur les cartes définitives.
#
# ⚠️ UN SEUL FICHIER : jsons/quetes_du_paradis_a_importer.json, DELTA seul (CLAUDE.md § 18).
# Usage : python dev/gen_quetes_du_paradis.py [jsons/telluris-dump-….json]

import copy
import importlib.util
import json
import os
import sys
from collections import deque

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


H = _charger("gen_quetes_de_l_hekla")
IL = _charger("gen_influence_lutecia")
import gen_monstres_paradis as M  # noqa: E402
from utils import images_relais  # noqa: E402

V = H.V
choix, noeud, ajouter_choix, sans_rev = V.choix, V.noeud, V.ajouter_choix, V.sans_rev
pnj_doc, compagnon = V.pnj_doc, V.compagnon
avant, pendant, apres, lien, enigme = H.avant, H.pendant, H.apres, H.lien, H.enigme

SORTIE = os.path.join(RACINE, "jsons", "quetes_du_paradis_a_importer.json")
RESSOURCES = os.path.join(RACINE, "templates", "resources")

# ── Déjà en base ──
ROME, LUTECIA = "lieu:rome", "lieu:lutecia"
LEVANT, BALKANS, ANATOLIE = "lieu:levant", "lieu:balkans", "lieu:anatolie"
COMMANDERIE_REYKJAVIK, COCYTE, SEUIL_HEKLA = H.COMMANDERIE, H.COCYTE, H.SEUIL
GIZURR, LUCIFER = H.GIZURR, H.LUCIFER
LIEN_ISSUE = "link:coeur_du_cocyte_to_seuil_de_l_hekla_issue"
Q_CHASSE, Q_RUSE, Q_DESCENTE, Q_PAROLE = H.Q_CHASSE, H.Q_RUSE, H.Q_DESCENTE, H.Q_PAROLE
Q_VESTIGES = "quete:vestiges_du_premier_passage"           # la liasse de Maëlys
Q_JUMIEGES = "quete:escorte_aelis_abbaye_de_jumieges"      # la ligne autour du portail du chœur
CONVOI_LUTECIA, COQ_DE_LUTECE, ELISE_MORTE_APRES = H.CONVOI_LUTECIA, H.COQ_DE_LUTECE, H.ELISE_MORTE_APRES
PEAUX = "item:peaux"

# ── Rome ──
SAINT_ANGE = "lieu:chateau_saint_ange"
AUDIENCE = "lieu:salle_d_audience_de_saint_ange"
PANTHEON = "lieu:pantheon_de_rome"
COLISEE = "lieu:colisee"
ARENE = "lieu:combat_de_l_arene_du_colisee"
BIBLIOTHEQUE = "lieu:bibliotheque_du_senat"
GROTTE = "lieu:grotte_de_la_louve"
CAPITOLE = "lieu:porte_du_capitole"
ANTICHAMBRE = "lieu:antichambre_de_marozia"
CABINET = "lieu:cabinet_de_marozia"
BASILIQUE = "lieu:basilique_saint_pierre"
NECROPOLE = "lieu:necropole_de_saint_pierre"
JERUSALEM = "lieu:commanderie_du_temple_de_jerusalem"
ATHENES = "lieu:sanctuaire_portail_d_athenes"
SAINTE_SOPHIE = "lieu:sainte_sophie"

# ── La cité céleste ──
PORTE = "lieu:porte_de_la_cite_celeste"
PARVIS = "lieu:parvis_de_la_cite_celeste"
BALANCE = "lieu:salle_de_la_balance"
REGISTRES = "lieu:galerie_des_registres"
ENVOI = "lieu:marches_de_l_envoi"
TRONE = "lieu:salle_du_trone_celeste"
SALLE_CONTUMACE = "lieu:combat_de_la_contumace"
ISSUE = "lieu:issue_dans_la_glace"

# ── Quêtes ──
Q_JEUX = "quete:les_jeux_du_colisee"
Q_MAROZIA = "quete:la_voix_de_marozia"
Q_SOMMET = "quete:la_porte_de_saint_pierre"
Q_SCELLER = "quete:sceller_l_issue_du_cocyte"
Q_REFUSER = "quete:refuser_la_sentence"
Q_RECIT = "quete:la_fin_du_recit"
Q_ANGE = "quete:l_ange_du_mausolee"
Q_LOUVE = "quete:la_grotte_de_la_louve"
QUETES = (Q_JEUX, Q_MAROZIA, Q_SOMMET, Q_SCELLER, Q_REFUSER, Q_RECIT, Q_ANGE, Q_LOUVE)
QUETES_CITEES = (Q_CHASSE, Q_RUSE, Q_DESCENTE, Q_PAROLE, Q_VESTIGES, Q_JUMIEGES, CONVOI_LUTECIA)

# ── Objets ──
CACHET = "item:cachet_aux_cles"
PALME = "item:palme_du_colisee"
TABLETTE = "item:tablette_de_marozia"
FEUILLET_POETE = "item:dernier_feuillet_du_poete"
DEPOSITION = "item:deposition_de_la_gardienne_des_oies"
SCEAU = "item:sceau_de_l_issue"
PAGE_BLANCHE = "item:feuillet_blanc_du_livre_des_noms"

# ── Énigmes ──
E_FAMILLES = "enigme:les_quatre_familles"
E_MUR = "enigme:le_mur_rouge"

# ── PNJ ──
ISLEIFR = "pnj:isleifr_archiviste_de_reykjavik"
GREGOIRE = "pnj:pape_gregoire"
HILAIRE = "pnj:hilaire_greffier_de_saint_ange"
OTHON = "pnj:othon_sergent_de_saint_ange"
AELIS_ROME = "pnj:aelis_de_montfaucon_rome"
SPICULUS = "pnj:spiculus_maitre_des_jeux"
CASSIA = "pnj:cassia_bibliothecaire_du_senat"
FABIA = "pnj:fabia_gardienne_de_la_grotte"
JUNIA = "pnj:junia_gardienne_des_oies"
ALBERIC = "pnj:alberic_secretaire_de_marozia"
MAROZIA = "pnj:marozia"
PETRONILLE = "pnj:petronille_doyenne_de_la_porte"
ACCA = "pnj:acca_gardienne_de_la_necropole"
PIERRE = "pnj:saint_pierre"
GABRIEL, RAPHAEL, URIEL, MICHEL = "pnj:gabriel", "pnj:raphael", "pnj:uriel", "pnj:michel"
MICHEL_TRONE = "pnj:michel_au_trone"
MICHEL_CONTUMACE = "pnj:michel_a_la_porte"
METATRON = "pnj:metatron"

# ---------------------------------------------------------------------------------------------
# Images : (définitive, provisoire). Dossiers : towns (lieux), battle_maps (cartes), pnj (portraits).
# ---------------------------------------------------------------------------------------------
IMAGES = {
	SAINT_ANGE: ("chateau_saint_ange01.webp", "palais_comtal_d_auxerre01.webp"),
	AUDIENCE: ("salle_d_audience_de_saint_ange01.webp", "chapelle_palatine.webp"),
	PANTHEON: ("pantheon_de_rome01.webp", "temple_petra_corinthien.webp"),
	COLISEE: ("colisee_de_rome01.webp", "temple_petra_palais.webp"),
	BIBLIOTHEQUE: ("bibliotheque_du_senat01.webp", "grande_bibliotheque_europe_lutecia01.webp"),
	GROTTE: ("grotte_de_la_louve02.webp", "grottes_du_hraun_reykjavik01.webp"),
	CAPITOLE: ("porte_du_capitole01.webp", "porte_du_nord_de_reykjavik01.webp"),
	ANTICHAMBRE: ("antichambre_de_marozia01.webp", "demeure_europe01.webp"),
	CABINET: ("cabinet_de_marozia01.webp", "demeure_europe01.webp"),
	BASILIQUE: ("basilique_saint_pierre01.webp", "temple_europe01.webp"),
	NECROPOLE: ("necropole_de_saint_pierre01.webp", "crypte_de_chartres.webp"),
	JERUSALEM: ("commanderie_du_temple_de_jerusalem01.webp", "portail_de_temple_europe02.png"),
	ATHENES: ("sanctuaire_portail_d_athenes01.webp", "portail_de_temple_europe03.png"),
	SAINTE_SOPHIE: ("sainte_sophie01.webp", "portail_de_temple_europe04.png"),
	PORTE: ("porte_de_la_cite_celeste01.webp", "seuil_de_mu01.webp"),
	TRONE: ("salle_du_trone_celeste01.webp", "chapelle_palatine.webp"),
	ISSUE: ("issue_dans_la_glace01.webp", "coeur_du_cocyte02.webp"),
	# Cartes de combat, 30 × 17.
	PARVIS: ("parvis_de_la_cite_celeste01.webp", "orleans_donjon_ciel.webp"),
	BALANCE: ("salle_de_la_balance01.webp", "petra_donjon_tresor_2.webp"),
	REGISTRES: ("galerie_des_registres01.webp", "petra_donjon_tresor_1.webp"),
	ENVOI: ("marches_de_l_envoi01.webp", "mont_saint_michel_sommet.webp"),
	ARENE: ("arene_du_colisee01.webp", "arene_de_l_avarice01.webp"),
	SALLE_CONTUMACE: ("seuil_de_la_contumace01.webp", "orleans_donjon_ciel.webp"),
	# Portraits.
	ISLEIFR: ("archiviste_hobbit_m_reykjavik01.webp", "archiviste_hobbit_m_institut_de_mu01.webp"),
	GREGOIRE: ("pape_gregoire_elfe_m_rome01.webp", "commandeur_elfe_m_temple_portail_d_auxerre01.webp"),
	HILAIRE: ("greffier_hobbit_m_saint_ange01.webp", "full_personnel_lettre_m_hobbit01.webp"),
	OTHON: ("sergent_nain_m_saint_ange01.webp", "full_personnel_garde_m_nain01.webp"),
	AELIS_ROME: ("architecte_Aélis_de_Montfaucon_saint_ange.webp", H.PORTRAIT_AELIS),  # animé
	SPICULUS: ("maitre_des_jeux_ogre_m_colisee01.webp", "full_personnel_garde_m_ogre01.webp"),
	CASSIA: ("bibliothecaire_elfe_f_senat01.webp", "full_personnel_lettre_f_elfe01.webp"),
	FABIA: ("gardienne_hobbit_f_grotte_de_la_louve01.webp", "full_personnel_garde_f_hobbit01.webp"),
	JUNIA: ("gardienne_des_oies_humain_f_capitole01.webp", "full_personnel_domestique_f_humain01.webp"),
	ALBERIC: ("secretaire_ogre_m_antichambre_de_marozia01.webp", "full_personnel_lettre_m_ogre01.webp"),
	MAROZIA: ("marozia_senatrix_humain_f_rome01.webp", "full_personnel_lettre_f_humain01.webp"),
	PETRONILLE: ("doyenne_naine_f_saint_pierre01.webp", "full_personnel_garde_f_nain01.webp"),
	ACCA: ("gardienne_elfe_f_necropole01.webp", "full_personnel_garde_f_elfe01.webp"),
	PIERRE: ("saint_pierre01.webp", "vieillard_des_limbes01.webp"),
	GABRIEL: ("gabriel_paradis01.webp", "ange_de_la_connaissance_transparent.webp"),
	RAPHAEL: ("raphael_paradis01.webp", "archange_du_savoir_transparent.webp"),
	URIEL: ("uriel_paradis01.webp", "ange_de_la_justice_transparent.webp"),
	MICHEL: ("michel_paradis01.webp", "archange_de_l_ordre_transparent.webp"),
	METATRON: ("metatron_paradis01.webp", "seraphin_transparent.webp"),
}
IMAGES[MICHEL_TRONE] = IMAGES[MICHEL_CONTUMACE] = IMAGES[MICHEL]
# Portraits de dialogue tirés au sort par passage (utils/portraits_pnj.py) : l'animé et le fixe.
PORTRAITS_VARIANTES = {AELIS_ROME: ["architecte_Aélis_de_Montfaucon_saint_ange.webp",
									"architecte_Aélis_de_Montfaucon_saint_ange02.webp"]}
# Portraits provisoires tirés d'images de monstre : à copier sous `pnj/` (seul dossier que lit un portrait).
PORTRAITS_COPIES = tuple(p for _d, p in IMAGES.values() if p.endswith("_transparent.webp"))


def _au_depot(nom):
	return any(images_relais.existe(os.path.join(RESSOURCES, d, nom)) for d in ("towns", "battle_maps", "maps", "pnj"))


def image_de(cle):
	definitive, provisoire = IMAGES[cle]
	return definitive if _au_depot(definitive) else provisoire


# ---------------------------------------------------------------------------------------------
# Grilles (30 × 17) relevées sur les cartes définitives (22/12/2026). 0 = vide ou mur, 1 = sol (gravats, haies et
# marches compris : l'exploration n'admet que 1). ⚠️ 3 = FALAISE, franchie par les seuls volants : n'en pas mettre ici.
# ---------------------------------------------------------------------------------------------
_PARVIS = """
000000000000000000000000000000
000000110000000000011111111110
000001110000000000011111111110
000011110000000000001100000110
000001100000000000001100000110
000001100000000000011111000110
000001100000000000111111100110
000001100000000001111011100110
001111111110011111110011111110
011111111111111001111111100000
011111111111100000111111100000
011110111111000000011111000000
011110111111000000000000000000
011111111111000000000000000000
011111111110000000000000000000
001111111100000000000000000000
000001100000000000000000000000"""
_BALANCE = """
000000000000000000000000000000
000000000000001100000000000000
000000000000001100000000000000
000111111111111111111111111000
000111111111111111111111111000
001110110111011110111011011100
001110110111011110111011011100
001111111111111111111111111100
001111111111110011111111111100
001111111111111111111111111100
001110110111011110111011011100
001110110111011110111011011100
001111111111111111111111111100
001111111111111111111111111100
001111111111111111111111111100
000000000000001100000000000000
000000000000000000000000000000"""
_REGISTRES = """
000000000000001100000000000000
000000000000001100000000000000
000111111111111111111111111100
001100000000001100000000000100
001000000000001100000000000100
001000110000001100000001100100
001000110000001100000001100100
001000110000001100000011000100
111111111111111111111111111111
001000110000001100000011000100
001001100000001100000001100100
001001100000001100000001100100
001001100000001100000001000100
001100110000011111110011000100
001111111111111111111111111100
000000000000001100000000000000
000000000000001100000000000000"""
_ENVOI = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000001100000000
000000000000000000011000000000
000000000000000000110000000000
000000000000001111100000000000
000000000000111111000000000000
000000000000111111100000000000
000000000000111111000000000000
000000000000001000000000000000
000000000000001100000000000000
000000000000011100000000000000
000000000001111111100000000000
000000000001111111000000000000
000000000001111100000000000000
000000000001111100000000000000
000000000001111110000000000000"""
_ARENE = """
000000000000000000000000000000
000000000000000000000000000000
000000000111111111111000000000
000000011111111111111111000000
000000111111111111111111100000
000001111111111111111111110000
000011111111111111111111110000
000011111111111111111111110000
000011111111111111111111110000
000011111111111111111111110000
000011111111111111111111110000
000011111111111111111111110000
000001111111111111111111110000
000000111111111111111111100000
000000001111111111111100000000
000000000000000000000000000000
000000000000000000000000000000"""
_CONTUMACE = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000111111000000000000
000000000000111111100111111000
000000000000111111111111111000
000000010001111111111111111000
000000011111111111111000000000
100001111111111111110000000000
111111111111111111110000000000
111111100001111111110000000000
000000000000111111100000000000
000000000000111111100000000000
000000000000111111100000000000
000000000000111111100000000000
000000000000111111000000000000"""


def _grille(texte):
	return lambda: H._principale([[int(c) for c in rang] for rang in texte.strip().split("\n")])


# ---------------------------------------------------------------------------------------------
# Globales du moteur de l'Hekla, remplacées
# ---------------------------------------------------------------------------------------------
ESPACES = {
	PARVIS: (image_de(PARVIS), _grille(_PARVIS), None),
	BALANCE: (image_de(BALANCE), _grille(_BALANCE), None),
	REGISTRES: (image_de(REGISTRES), _grille(_REGISTRES), None),
	ENVOI: (image_de(ENVOI), _grille(_ENVOI), None),
}
# (salle gardée, espace, PNJ, composition, grade min, grade max, cases du gardien). Deux anges d'escorte, comme
# les gardiens de l'Hekla après leur durcissement (dev/gen_durcissement_hekla.py).
GARDIENS = {
	"gabriel": ("lieu:combat_de_gabriel", PARVIS, GABRIEL,
				{"espece:gabriel": 1, "espece:ange_de_la_connaissance": 2}, 5, 5, ((27, 3), (28, 3), (27, 2))),
	"raphael": ("lieu:combat_de_raphael", BALANCE, RAPHAEL,
				{"espece:raphael": 1, "espece:ange_de_la_connaissance": 2}, 5, 5, ((14, 3), (15, 3), (15, 4))),
	"uriel": ("lieu:combat_d_uriel", REGISTRES, URIEL,
			  {"espece:uriel": 1, "espece:ange_de_la_justice": 2}, 6, 6, ((14, 2), (15, 2), (14, 3))),
	"michel": ("lieu:combat_de_michel", ENVOI, MICHEL,
			   {"espece:michel": 1, "espece:ange_de_la_justice": 2}, 6, 6, ((18, 4), (18, 5), (17, 5))),
}
PORTES = {
	PARVIS: {"entree": (5, 15), "sortie": (28, 4)},
	BALANCE: {"entree": (14, 15), "sortie": (14, 1)},
	REGISTRES: {"entree": (14, 16), "sortie": (14, 0)},
	ENVOI: {"entree": (14, 16), "sortie": (20, 2)},
}

# Réplique du gardien revenu à son poste, qui se souvient ; puis sa façon d'expliquer son retour. Aucune ne
# s'accorde avec une autre (même règle que l'Hekla).
SOUVENIRS = {
	"gabriel": "Gabriel replie une aile. « Votre venue est annoncée. » Il laisse la marche libre. « On n'annonce pas "
			   "deux fois la même chose. On peut la contester. »",
	"raphael": "Raphaël tient un fil et une aiguille. L'entaille que vous lui avez faite est recousue, à points serrés. "
			   "« Passez. Elle ne me gêne pas. »",
	"uriel": "La flamme baisse dans la paume d'Uriel, assez pour vous laisser voir la porte derrière lui. « Vous avez "
			 "lu ce qu'il ne fallait pas lire. Ce qui est lu est lu. »",
	"michel": "Une seconde rayure traverse l'épaule de l'armure, à côté de la première. Michel ne la cache pas. « La "
			  "porte est ouverte. Je regarde seulement qui passe. »",
}
REVENUS = {
	"gabriel": "« Vous avez vaincu un messager. Le message, lui, était déjà parti. » Il incline la tête, comme si la phrase "
			   "vous concernait aussi.",
	"raphael": "« On m'a soigné. » Il coupe le fil avec ses dents. « Je ne demande pas qui. Vous demandez, vous, quand "
			   "on vous relève ? »",
	"uriel": "« Il est écrit que je garde cette galerie. Il n'est écrit nulle part que j'en tombe. » Il tourne une page, "
			 "s'arrête, revient en arrière. Il ne dit pas ce qu'il cherche.",
	"michel": "« Je ne sais pas. » Michel l'a dit sans détour. « Je suis tombé, puis j'étais à mon poste. Entre les deux, "
			  "il n'y a rien. Je n'aime pas ce rien. »",
}

for _nom, _val in (("ESPACES", ESPACES), ("GARDIENS", GARDIENS), ("SOUVENIRS", SOUVENIRS), ("REVENUS", REVENUS),
				   ("PORTES_CORRIGEES", {}), ("FORTERESSE", PORTE),
				   ("IMG", {k: image_de(k) for k in IMAGES if k.startswith("lieu:")}),
				   ("PORTRAITS", {k: image_de(k) for k in IMAGES if k.startswith("pnj:")})):
	setattr(H, _nom, _val)
PORTRAITS = H.PORTRAITS
poste, gagne, present, temoin = H.poste, H.gagne, H.present, H.temoin

# ---------------------------------------------------------------------------------------------
# Conditions
# ---------------------------------------------------------------------------------------------
EPREUVE_FAITE = {"ou": [apres(Q_JEUX), apres(Q_MAROZIA)]}
RANG_S = {"ou": [{"rang_min": {"cite": ROME, "rang": "S"}}, {"rang_min": {"cite": LUTECIA, "rang": "S"}}]}
NON_SCELLE = {"quete_reussie": {"id": Q_SCELLER, "attendu": False}}
NON_REFUSE = {"quete_reussie": {"id": Q_REFUSER, "attendu": False}}
# Dialogue : ni scellé ni refusé (liste = ET).
SANS_CHOIX = {"quete_reussie": [{"id": Q_SCELLER, "attendu": False}, {"id": Q_REFUSER, "attendu": False}]}
CONTUMACE = {"gardien_a_son_poste": {"lieu": SALLE_CONTUMACE}}
NOEUDS_APPORT = {"accepte": "accepte", "partiel": "partiel", "remis": "remis"}
RAISONS = ("pillage", "famine", "exil", "secret", None)


def lieu(id_, label, texte, categorie, parent=ROME, acces=None, pnj=None, **extra):
	return H.lieu(id_, label, texte, categorie=categorie, parent=parent, acces=acces, pnj=pnj, **extra)


def barriere(refus, *conditions):
	return {"cycle": 1, "refus": refus, "conditions": list(conditions)}


def item(id_, nom, description, icon="📜", poids=0.2, categorie="document"):
	d = H.item_quete(id_, nom, description, icon=icon, poids=poids, categorie=categorie)
	d["tags"] = ["quete", "paradis"]
	return d


def offre(q, titre, description, item_, xp, quantite=1):
	o = H.offre_apport(q, titre, description, item_, xp)
	o["quantite"] = quantite
	return o


def don(item_, fait, trop_charge):
	return {"item": item_, "quantite": 1, "cout_cuivre": 0, "unique": True, "unique_porteurs": True,
			"noeuds": {"fait": fait, "sans_fonds": fait, "trop_charge": trop_charge}}


def ok(vers="accueil"):
	return choix("ok", "Revenir.", vers)


def choix_apport(label_offre, label_rappel, label_remettre, condition=None):
	"""Les trois choix d'un donneur d'apport (avant, pendant, au rendu)."""
	return [choix("offre", label_offre, "propose", condition=dict(condition or {}, apport_offert=True)),
			choix("rappel", label_rappel, "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("remettre", label_remettre, condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"})]


def accepter(label):
	return choix("accepter", label, action={"service": "apport", "op": "accepter"})


# ---------------------------------------------------------------------------------------------
# L'appel : Gizurr, l'archiviste, Lucifer (docs relus, ajouts seuls)
# ---------------------------------------------------------------------------------------------

def _poser_noeuds(doc, noeuds):
	doc["dialogue"]["noeuds"].update(noeuds)


def gizurr(doc):
	doc = sans_rev(doc)
	ajouter_choix(doc, "accueil", [
		choix("convocation", "« Un officier me dit que vous me cherchiez. »", "convocation",
			  condition=dict(apres(Q_DESCENTE), don_recu=False)),
		choix("scelle", "« L'issue de la glace est fermée. »", "scelle", condition=apres(Q_SCELLER)),
		choix("refuse", "« On m'a demandé de fermer l'issue. »", "refuse", condition=apres(Q_REFUSER)),
	])
	_poser_noeuds(doc, {
		"convocation": noeud(
			"Il tourne vers vous un rapport encore humide. Trois lignes. « Une porte que nous ignorions, dans un lieu que "
			"je garde. J'en réponds devant le grand maître. Il siège à Rome. » Il pose un doigt sur la dernière ligne. "
			"« Il ne veut pas me voir, moi. Il veut le témoin. »",
			choix("prendre", "« Donnez. »", action={"service": "don"}),
			choix("qui", "« Le grand maître, c'est le pape ? »", "grand_maitre"),
			ok()),
		"grand_maitre": noeud(
			"« Grégoire. Je lui écris depuis trente ans. » Il referme l'encrier. « Il me répond toujours. Il ne répond "
			"jamais à ma question. »", ok("convocation")),
		"cachet_donne": noeud(
			"Un disque de plomb tombe dans votre main : deux clés croisées, un numéro. « Château Saint-Ange. "
			"Montrez-le au sergent, pas à la foule. » Il hésite. « À Rome, on vous parlera d'une autre porte. "
			"Regardez les mains de ceux qui en parlent. »",
			choix("fin", "(Ranger le cachet.)", "fin")),
		"cachet_lourd": noeud("« Videz ce sac d'abord. Je ne confie pas un cachet du Temple à un ballot. »", ok()),
		"scelle": noeud(
			"« Je sais. Mes hommes ont trouvé de la roche. Pas un mur : de la roche, comme si rien n'avait jamais été "
			"là. » Il signe la relève de la garde, puis la raye. « Une porte de moins. Je devrais dormir. » Il lève "
			"les yeux. « Qui d'autre peut fermer, chez moi, sans passer par la cour ? »", ok()),
		"refuse": noeud(
			"« Et vous ne l'avez pas fait. » Il ne demande pas qui a demandé. « Alors je garde six hommes devant un "
			"trou de glace. Je préfère une porte que je surveille à une porte qu'on me ferme. » Il baisse la voix. "
			"« N'écrivez cela nulle part. »", ok()),
	})
	doc.setdefault("services", {})["don"] = don(CACHET, "cachet_donne", "cachet_lourd")
	return doc


def commanderie(doc):
	doc = sans_rev(doc)
	entree = present(ISLEIFR, "Ísleifr", "Un hobbit aux doigts tachés d'encre, qui garde la main droite dans un linge "
					 "humide.", [apres(Q_DESCENTE)])
	doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") != ISLEIFR] + [entree]
	return doc


def isleifr():
	return pnj_doc(ISLEIFR, "Ísleifr", "hobbit", "Archiviste de la commanderie des Templiers de Reykjavik.",
		PORTRAITS[ISLEIFR], {
			"accueil": noeud(
				"Un hobbit classe des registres scellés, de la main gauche seulement. La droite trempe dans un bol "
				"d'eau de source. « Le rapport du commandeur est parti hier. Le vôtre, vous le ferez là-bas. »",
				choix("labas", "« Que fait-on, là-bas ? »", "labas", condition=avant(Q_SOMMET)),
				choix("labas_pendant", "« Que fait-on, à Rome, de cette porte ? »", "labas", condition=pendant(Q_SOMMET)),
				choix("retour", "« J'en reviens. »", "retour", condition=apres(Q_SOMMET)),
				choix("fin", "(Le laisser classer.)", "fin")),
			"labas": noeud(
				"« J'y ai copié des actes, deux hivers. On ouvre la porte pour… » Il s'arrête net. Sa paume rougit, d'un "
				"coup, comme posée sur une plaque de forge. L'eau du bol se met à fumer. Il serre les dents jusqu'à ce "
				"que ça passe. « Pas même ici. »",
				choix("main", "« Votre main… »", "main"), ok()),
			"main": noeud(
				"Il la remet dans l'eau. « Elle prévient. C'est la seule bonté qu'elle ait. » Il pousse vers vous un "
				"registre fermé. « Mon maître n'a pas écouté sa main. Il ne reste rien de lui, pas même la chaise. »",
				ok()),
			"retour": noeud(
				"Il regarde votre gorge, pas vos yeux. « Vous aussi, donc. » Il fait glisser le bol d'eau vers vous, sur "
				"la table, sans rien ajouter.", ok()),
		}, vocation="lettre")


def lucifer(doc):
	doc = sans_rev(doc)
	accueil = doc["dialogue"]["noeuds"]["accueil"]["choix"]
	for c in accueil:
		if c["id"] == "sortie":
			c["condition"] = copy.deepcopy(NON_SCELLE)
	ajouter_choix(doc, "accueil", [
		choix("sortie_scellee", "« Et l'issue, derrière vous ? »", "sortie_scellee", condition=apres(Q_SCELLER)),
		choix("scelle", "« J'ai vu la Voix. J'ai fermé votre porte. »", "scelle", condition=apres(Q_SCELLER)),
		choix("refuse", "« J'ai vu la Voix. J'ai refusé. »", "refuse", condition=apres(Q_REFUSER)),
	])
	_poser_noeuds(doc, {
		"sortie_scellee": noeud(
			"La glace est lisse derrière lui, d'un seul tenant. « On remonte à pied, désormais. Comme tout le monde. » Il "
			"ne se retourne pas pour la regarder.", ok()),
		"scelle": noeud(
			"« Tu as fait ce qui était gravé. » Il n'y a pas de reproche dans sa voix. « Elle t'a dit que c'était écrit. "
			"T'a-t-elle dit quand ? »", ok()),
		"refuse": noeud(
			"« Ils t'attendront donc à la porte, chaque fois. » Une chaîne grince. « Je connais. » Il souffle, et le givre "
			"tombe de ses ailes. « Et la Voix ? A-t-elle dit qu'elle savait, ou qu'elle lisait ? »", ok()),
	})
	return doc


def issue():
	"""L'issue du Cocyte passe par un lieu intermédiaire : lui seul peut se fermer pour CE personnage (le seuil
	de l'Hekla, où elle débouchait, reste ouvert par la forteresse). Toujours à sens unique."""
	l_issue = lieu(ISSUE, "L'issue dans la glace",
		"Un boyau de glace bleue qui monte droit. Le froid recule à chaque pas ; plus haut, une lueur rouge, et l'odeur "
		"de pierre chaude du seuil. Derrière vous, la glace a déjà repris son poli.",
		"chemin", parent=SEUIL_HEKLA,
		acces=barriere("La glace est lisse, d'un seul tenant. Il n'y a plus d'issue ici.", NON_SCELLE))
	return [l_issue,
			lien(ISSUE, (0, 0), "Redescendre dans la fosse", COCYTE, "Prendre l'issue dans la glace", bouton_a=False,
				 slug=LIEN_ISSUE.split(":", 1)[1]),
			lien(SEUIL_HEKLA, (0, 0), "Redescendre dans la glace", ISSUE, "Sortir au seuil de l'Hekla", bouton_a=False,
				 slug="issue_dans_la_glace_to_seuil_de_l_hekla")]


# ---------------------------------------------------------------------------------------------
# Rome : lieux
# ---------------------------------------------------------------------------------------------

def les_lieux_de_rome():
	return [
		lieu(SAINT_ANGE, "Le Château Saint-Ange",
			"Un tambour de pierre énorme au bord du Tibre, un tombeau dont on a fait une forteresse. Dans la salle basse, "
			"une arche de lumière sent la poussière chaude : Jérusalem. Au sommet, un ange de bronze rengaine son épée, "
			"ou la tire. D'en bas, on ne saurait dire.",
			"portail", tags=["interieur"],
			pnj=[present(OTHON, "Othon", "Un nain en cotte de mailles, le registre des entrées sous le bras."),
				 present(AELIS_ROME, "Aélis", "Aélis, assise sur une caisse d'instruments qu'elle n'a pas déballés.",
						 [apres(Q_DESCENTE)])]),
		lieu(AUDIENCE, "La salle d'audience",
			"Une salle ronde, haute, presque nue. Un siège, une table, deux clés de fer pendues au mur à la place d'un "
			"trophée. On y parle bas : la voûte rend tout ce qu'on lui confie.",
			"palais", parent=SAINT_ANGE, tags=["interieur"],
			acces=barriere("Le sergent Othon ne lève pas la barre. « On monte là-haut quand on y est attendu. Le cachet, "
						   "ou rien. »", {"ou": [{"item": {"item": CACHET}}, apres(Q_JEUX), apres(Q_MAROZIA)]}),
			pnj=[present(GREGOIRE, "Le pape Grégoire", "Un elfe âgé, debout près de la fenêtre, un manteau blanc sur une "
						 "armure de Templier."),
				 present(HILAIRE, "Hilaire", "Un hobbit perché sur un haut tabouret, qui note ce que la voûte répète.")]),
		lieu(PANTHEON, "Le Panthéon",
			"Une coupole percée d'un œil, et le ciel dedans. La lumière descend en colonne jusqu'au dallage et y dessine "
			"une arche : Athènes. Des questeurs du Sénat pèsent les bagages, une balance de chaque côté du seuil.",
			"portail", tags=["interieur"]),
		lieu(COLISEE, "Le Colisée",
			"Quatre étages d'arcades, et la clameur avant même qu'on entre. Sous les gradins, des cages de fer noir ; "
			"quelque chose de lourd s'y retourne. Les loges de marbre portent des noms de familles. Le sable a été "
			"ratissé, sauf un angle.",
			"arene", pnj=[present(SPICULUS, "Spiculus", "Un ogre au torse barré de cicatrices, un trousseau de clés de "
								  "cage à la ceinture.")]),
		lieu(BIBLIOTHEQUE, "La bibliothèque du Sénat",
			"Des armoires de cèdre aux armes des vieilles familles, chacune avec sa serrure. On lit ici ce que les familles "
			"veulent bien laisser lire. Une place est vide sur une étagère, juste assez large pour un cahier.",
			"bibliotheque", tags=["interieur"],
			pnj=[present(CASSIA, "Cassia", "Une elfe aux manches épinglées, qui compte les serrures en passant.")]),
		la_grotte(),
		lieu(CAPITOLE, "La porte du Capitole",
			"Sous la butte du Capitole, deux battants de bronze, hauts comme trois ogres, sans gond ni serrure. Un aigle y "
			"est gravé, la foudre dans les serres. L'air sent l'orage. On dit que derrière commence l'Olympe. Rien ne "
			"bouge, sauf les oies.",
			"porte", pnj=[present(JUNIA, "Junia", "Une femme au tablier plein de grain, assise au milieu de ses oies.")]),
		lieu(ANTICHAMBRE, "L'antichambre de Marozia",
			"Un palais de vieille famille, des fresques de banquet dont les visages ont été repeints. Des quémandeurs "
			"attendent sur des bancs de marbre, chacun faisant semblant de ne pas compter les autres.",
			"palais", tags=["interieur"],
			pnj=[present(ALBERIC, "Albéric", "Un ogre en robe de secrétaire, qui range des tablettes de cire par ordre de "
						 "patience.")]),
		lieu(CABINET, "Le cabinet de Marozia",
			"Une petite pièce sans fenêtre, une seule lampe, un seul siège. Au mur, le plan de Rome ; le Vatican y est "
			"laissé en blanc.",
			"palais", parent=ANTICHAMBRE, tags=["interieur"],
			acces=barriere("Albéric ne se lève pas. « Elle reçoit ceux qui lui apportent une réponse. Pas une question. »",
						   {"enigme_resolue": {"id": E_FAMILLES}}),
			pnj=[present(MAROZIA, "Marozia", "Une femme en robe sombre bordée de pourpre, qui n'a pas levé les yeux de sa "
						 "tablette.")]),
		lieu(BASILIQUE, "La basilique Saint-Pierre",
			"Un dôme démesuré au-dessus d'une nef où l'on ne prie pas : on y monte la garde. Des Templiers de toutes les "
			"Lignées s'y relèvent sans un mot. Au centre, sous un dais de bronze, un escalier descend.",
			"temple", tags=["interieur"],
			pnj=[present(PETRONILLE, "Pétronille", "Une naine aux cheveux blancs tressés court, assise en travers de "
						 "l'escalier.")]),
		lieu(NECROPOLE, "La nécropole et le mur rouge",
			"Sous la basilique, une rue de tombeaux enterrée tout entière. Au bout, un pan de mur enduit de rouge, couvert "
			"de traces : des mains, des signes, des vers, dans des langues qui ne se sont jamais croisées ailleurs. L'air "
			"y est tiède.",
			"crypte", parent=BASILIQUE, tags=["interieur", "sous-terrain"],
			acces=barriere("Deux Templiers croisent leurs lances devant l'escalier. « Pas sans l'accord des deux "
						   "maîtres. »", EPREUVE_FAITE),
			pnj=[present(ACCA, "Acca", "Une elfe en manteau de peau, une lampe à la main, qui n'éclaire jamais le mur "
						 "en entier.")]),
	]


def la_grotte():
	"""Sous Saint-Pierre, bâtie autour d'elle pour la cacher (Auteur, 25/12/2026) : on n'y descend que par la basilique,
	sous le contrôle des Templiers (même accord que la nécropole). Aucun lien direct avec Rome."""
	return lieu(GROTTE, "La grotte de la Louve",
		"Sous la nef, la grotte basse autour de laquelle on a bâti Saint-Pierre, le sol usé en creux par des siècles de "
		"veilles. Des manteaux de peau pendent à des chevilles. Sur la paroi, une louve au charbon, repassée tant de fois "
		"qu'elle a pris du relief.",
		"grotte", parent=BASILIQUE, tags=["interieur", "sous-terrain"],
		acces=barriere("Deux Templiers croisent leurs lances devant l'escalier. « En bas, c'est la Louve. Pas sans l'accord "
					   "des deux maîtres. »", EPREUVE_FAITE),
		pnj=[present(FABIA, "Fabia", "Une hobbite en manteau de peau, qui repasse au charbon les contours de la louve.")])


def lien_de_la_grotte():
	"""⚠️ `_id` d'origine gardé : un import ne supprime rien, l'ancien lien vers Rome serait resté ouvert."""
	return lien(BASILIQUE, (0, 0), "Descendre à la grotte de la Louve", GROTTE, "Remonter dans la basilique",
				slug="grotte_de_la_louve_to_rome")


def les_sanctuaires():
	return [
		lieu(JERUSALEM, "La commanderie du Temple, à Jérusalem",
			"Une salle voûtée de pierre blonde, brûlante même à l'ombre. Une arche de lumière donne sur Rome et sur "
			"l'odeur du Tibre. Les Templiers d'ici gardent les portes extérieures barrées : « La ville n'est pas pour "
			"les gens de passage. »", "portail", parent=LEVANT, tags=["interieur"]),
		lieu(ATHENES, "Le sanctuaire-portail d'Athènes",
			"Des colonnes de marbre serrées comme une forêt, une chouette peinte sur chaque linteau. L'arche de lumière "
			"mène au Panthéon de Rome. Les prêtresses qui tiennent le seuil ne laissent pas sortir dans la cité.",
			"portail", parent=BALKANS, tags=["interieur"]),
		lieu(SAINTE_SOPHIE, "Sainte-Sophie",
			"Une coupole si large qu'elle semble posée sur la lumière. Des arches s'y alignent, presque toutes éteintes ou "
			"gardées ; une seule vous est ouverte, celle de Rome. Dehors gronde Constantinople, mais les portes de bronze "
			"restent closes aux voyageurs du portail.", "portail", parent=ANATOLIE, tags=["interieur"]),
	]


# ---------------------------------------------------------------------------------------------
# Rome : l'audience, l'épreuve
# ---------------------------------------------------------------------------------------------

def gregoire():
	q = Q_JEUX
	libre = H.libre_de_l_autre(Q_MAROZIA)
	return pnj_doc(GREGOIRE, "Le pape Grégoire", "elfe",
		"Grand maître des Templiers. Il garde la porte de Saint-Pierre, et ne l'a jamais franchie.",
		PORTRAITS[GREGOIRE], {
			"accueil": noeud(
				"Un elfe âgé regarde le fleuve. Sous le manteau blanc, l'armure a l'usure de celles qu'on porte tous les "
				"jours. Il se retourne, et c'est votre visage qu'il étudie, longtemps, avant vos mains.",
				choix("rapport", "« Vous m'avez fait venir. »", "rapport", condition=avant(Q_SOMMET)),
				*choix_apport("« Que faut-il pour passer la porte ? »", "« Le Colisée… »",
							  "Poser la palme du Colisée sur la table.", libre),
				*[choix(f"porte_{s}", "« Le Sénat a parlé. »", "porte",
						condition={"quete_reussie": [{"id": qe}, {"id": Q_SOMMET, "attendu": False}]})
				  for s, qe in (("jeux", Q_JEUX), ("marozia", Q_MAROZIA))],
				choix("nom", "« Grégoire. Comme celui qui vit l'ange ? »", "nom"),
				choix("retour_scelle", "« Me revoici, par l'escalier. »", "retour_scelle", condition=apres(Q_SCELLER)),
				choix("retour_refuse", "« Me revoici, par l'escalier. »", "retour_refuse", condition=apres(Q_REFUSER)),
				choix("fin", "(S'incliner et sortir.)", "fin")),
			"rapport": noeud(
				"Il vous écoute parler de la glace, de l'issue, du seuil. À chaque détail, il attend un peu, comme s'il en "
				"manquait un. « Une porte qui ne s'ouvre que du dedans. Et celui qui est dedans vous a laissé passer. » Il "
				"reprend : « Vous a-t-il parlé de nous ? »",
				choix("voix", "« Il a parlé d'une Voix. »", "voix"),
				choix("rien", "« Il a parlé de ceux qui étaient avant. »", "voix"),
				choix("chasse", "« Le commandeur m'a d'abord fait chasser un démon. »", "ep_chasse", condition=apres(Q_CHASSE)),
				choix("ruse", "« J'ai d'abord dû faire avouer un menteur. »", "ep_ruse", condition=apres(Q_RUSE))),
			"ep_chasse": noeud("« Gizurr juge les gens à ce qu'ils rapportent. » Il a un geste vers le fleuve. « Le Sénat "
							   "aussi. Vous serez en pays connu. »", ok("rapport")),
			"ep_ruse": noeud("« Alors vous savez écouter ce qu'on évite de vous dire. » Il se détourne vers la fenêtre, un "
							 "peu vite. « C'est une habitude utile, ici. »", ok("rapport")),
			"voix": noeud(
				"Il ne bouge plus. « Il y a une porte sous la basilique. Je la garde. Mon prédécesseur la gardait, et le "
				"sien. » Il choisit chaque mot. « Je peux vous y conduire. Pas seul : ce qui touche aux portails se "
				"décide à deux, dans cette ville. »", ok()),
			"nom": noeud(
				"« Il vit un ange rengainer son épée, là-haut, et la peste cessa. » Il lève les yeux vers le plafond, et "
				"vers le bronze au-dessus. « On m'a donné son nom. On ne m'a pas donné l'ange. »", ok()),
			"propose": noeud(
				"« Le Sénat doit consentir. Il le fait de deux façons. » Il désigne la fenêtre, d'où monte une rumeur. "
				"« Par acclamation : le Colisée donne des jeux, la Guilde fournit les bêtes, et les familles lèvent la main "
				"pour qui sort debout. » Puis Hilaire, sur son tabouret. « Ou par écrit : une senatrix engage sa voix. "
				"Celle-là, on l'attend dans une antichambre. » Il hausse une épaule. « Une seule suffit. »",
				accepter("« J'irai sur le sable. »"),
				choix("plus_tard", "« Je préfère l'écrit. »", "ecrit")),
			"ecrit": noeud("« Alors voyez Hilaire. Il tient l'encre. »", choix("fin", "(Hocher la tête.)", "fin")),
			"accepte": noeud(
				"« Demandez Spiculus. Il a survécu à ses propres jeux, c'est assez rare pour qu'on le croie. » Il se "
				"rembrunit. « Rapportez-moi la palme. Je n'irai pas la chercher : je n'entre pas dans cet endroit. »",
				choix("fin", "(Prendre congé.)", "fin")),
			"rappel": noeud("« Spiculus, au Colisée. La palme, ici. Et vous, entre les deux, en un seul morceau. »", ok()),
			"partiel": noeud("« Ce n'est pas la palme. »", ok()),
			"remis": noeud(
				"Il ne touche pas la palme. Il y a du sable dessus, et autre chose que du sable. « Quarante mains levées, "
				"m'a-t-on dit. Et des rires. » Il la fait porter au Sénat. « Leur consentement est acquis. Le mien l'était "
				"depuis votre arrivée. »",
				choix("porte", "« Et la porte ? »", "porte"),
				choix("fin", "(Se retirer.)", "fin")),
			"porte": noeud(
				"« La nécropole vous est ouverte. Au fond, il y a un mur. Lisez-le avant de frapper. » Il compte sur "
				"l'accoudoir. « La porte elle-même ne s'ouvre qu'à ceux que la Guilde tient au rang S, ici ou à Lutècia. Ce "
				"n'est pas ma règle. Les autres… ne sont pas remontés. »",
				choix("vue", "« Que verrai-je derrière ? »", "vue"), ok()),
			"vue": noeud(
				"Il ouvre la bouche, et la referme. « On m'a transmis onze phrases. Mon prédécesseur en avait douze. » Il "
				"regarde les clés au mur. « Vous me direz. »", ok()),
			"retour_scelle": noeud(
				"Il a renvoyé tout le monde. « Alors ? » Vous parlez des marches, de la balance, d'un siège. Puis la chaleur "
				"vous monte à la gorge, et plus rien ne sort. Il attend, penché en avant. « La lumière, dit-il enfin. "
				"Est-ce qu'elle vient d'en haut ? » Il ne l'a jamais vue. Il garde la porte, et il ne l'a jamais vue.",
				choix("issue", "« On m'a fait fermer l'issue de l'Hekla. »", "issue_scelle"), ok()),
			"retour_refuse": noeud(
				"Il a renvoyé tout le monde. « Alors ? » Vous parlez des marches, de la balance, d'un siège. Puis la chaleur "
				"vous monte à la gorge, et plus rien ne sort. Il attend, penché en avant. « Est-ce qu'ils demandent de nos "
				"nouvelles ? » Il ne l'a jamais franchie. Il garde la porte, et il ne l'a jamais franchie.",
				choix("issue", "« Ils m'ont demandé quelque chose. J'ai refusé. »", "issue_refuse"), ok()),
			"issue_scelle": noeud(
				"Il s'assied. « Un ordre venu de là-haut, exécuté dans une forteresse du Temple, sans que le Temple le "
				"sache. » Il passe le pouce sur l'anneau à son doigt. « Hilaire, ne notez pas cela. »", ok()),
			"issue_refuse": noeud(
				"Il reste debout, très droit. « On peut refuser. » Il le répète plus bas, comme on essaie une clé. « Trente "
				"ans que je garde cette porte, et personne ne me l'avait dit. »", ok()),
		}, vocation="templier",
		services={"apport": {"offre": offre(Q_JEUX, "Les jeux du Colisée",
			"Le Sénat de Rome consent par acclamation. Présentez-vous à Spiculus, au Colisée, survivez aux bêtes que la "
			"Guilde a fournies pour les jeux, et rapportez la palme au pape Grégoire, au Château Saint-Ange.", PALME, 800),
			"noeuds": NOEUDS_APPORT}})


def hilaire():
	return pnj_doc(HILAIRE, "Hilaire", "hobbit", "Greffier du Château Saint-Ange. Il écrit ce qui se dit, et ce qui se tait.",
		PORTRAITS[HILAIRE], {
			"accueil": noeud(
				"Ses pieds ne touchent pas le barreau du tabouret. Il écrit sans regarder sa main. « Parlez normalement. "
				"C'est la voûte que j'écoute. »",
				*choix_apport("« Le Sénat peut consentir par écrit ? »", "« Pour la senatrix… »",
							  "Lui remettre la tablette de Marozia.", H.libre_de_l_autre(Q_JEUX)),
				choix("onze", "« Le pape parle de onze phrases. »", "onze"),
				choix("apres", "« La tablette a suffi ? »", "apres", condition=apres(Q_MAROZIA)),
				choix("fin", "(Laisser la plume courir.)", "fin")),
			"onze": noeud("« Je n'ai rien entendu. » La plume, elle, ne s'est pas arrêtée. Il souffle sur la page et la tourne "
						  "contre lui.", ok()),
			"propose": noeud(
				"« Marozia. Il n'y a qu'elle dont la voix en entraîne trois autres. » Il tamponne une ligne. « Elle voudra "
				"quelque chose en échange. Ils veulent tous quelque chose, et c'est rarement ce qu'ils disent. Voyez "
				"Albéric, son secrétaire. Soyez patient… enfin, ayez de la patience. »",
				accepter("« J'ai de la patience. »"),
				choix("plus_tard", "« Le sable ira plus vite. »", "fin")),
			"accepte": noeud(
				"« Une tablette, avec son anneau imprimé dans la cire. Pas une promesse, pas un sourire : l'anneau. » Il "
				"trempe sa plume. « Avant d'y aller, promenez-vous. Au Colisée, à la bibliothèque, au Capitole. Les grandes "
				"familles parlent peu, mais on parle beaucoup d'elles. »",
				choix("fin", "(Prendre congé.)", "fin")),
			"rappel": noeud("« L'anneau dans la cire. Albéric d'abord, dans l'antichambre. »", ok()),
			"partiel": noeud("« Il manque l'anneau. »", ok()),
			"remis": noeud(
				"Il approche la cire de la lampe et compte les griffures de l'anneau. « C'est bien elle. » Il se laisse "
				"glisser du tabouret, trotte jusqu'à Grégoire et lui montre. Le pape lit, et ferme les yeux un instant. "
				"« Les deux maîtres sont d'accord, dit Hilaire en remontant. J'écris la date. Cela n'arrive pas tous les "
				"ans. »", choix("fin", "(S'incliner.)", "fin")),
			"apres": noeud("« Elle est au coffre. Marozia en a fait une copie, évidemment. Moi aussi. »", ok()),
		}, vocation="lettre",
		services={"apport": {"offre": offre(Q_MAROZIA, "La voix de Marozia",
			"Une senatrix peut engager par écrit la voix du Sénat. Gagnez l'oreille de Marozia : son secrétaire Albéric "
			"cherche ce qui rallierait quatre familles. Écoutez ce que Rome dit d'elles, puis rapportez à Hilaire, au "
			"Château Saint-Ange, la tablette scellée de son anneau.", TABLETTE, 800),
			"noeuds": NOEUDS_APPORT}})


def spiculus():
	q = Q_JEUX
	return pnj_doc(SPICULUS, "Spiculus", "ogre", "Maître des jeux du Colisée, ancien gladiateur.", PORTRAITS[SPICULUS], {
		"accueil": noeud(
			"Un ogre vérifie le verrou d'une cage, puis celui d'à côté, puis revient au premier. « Les gradins, c'est "
			"l'escalier. Les cages, c'est moi. »",
			choix("jeux", "« Le pape m'envoie. Pour les jeux. »", "jeux", condition=dict(pendant(q), acces_ouvrable=True)),
			choix("palme", "« Je suis debout. »", condition=dict(pendant(q), acces_vaincu=True, don_recu=False),
				  action={"service": "don"}),
			choix("loges", "« À qui sont les loges ? »", "loges"),
			choix("metier", "« Vous avez combattu ici ? »", "metier"),
			choix("apres", "« On parle encore des jeux ? »", "apres", condition=apres(q)),
			# Échos du retour (docs/plan_paradis.md § 8) : ouverts aux deux voies, Colisée ou Marozia.
			*[choix(f"silence_{s}", "« Sous la basilique, il y a… »", "silence", condition=apres(qe))
			  for s, qe in (("scelle", Q_SCELLER), ("refuse", Q_REFUSER))],
			choix("muettes", "« On ne rit plus, là-haut. »", "muettes", condition=apres(Q_REFUSER)),
			choix("fin", "(Le laisser à ses verrous.)", "fin")),
		"loges": noeud(
			"« Celle du milieu, plein soleil, c'est les Frangipani. » Il ricane. « Trois ans qu'ils réclament l'ombre. Trois "
			"ans qu'ils voient rien, à cligner des yeux pendant que ça saigne. Donnez-leur une loge à l'ombre, ils vous "
			"signent n'importe quoi. »", ok()),
		"metier": noeud(
			"« Quarante-deux fois. » Il montre une cicatrice, puis une autre, sans les compter. « La foule criait mon nom. "
			"Puis elle criait celui d'en face. C'est le même cri. »", ok()),
		"jeux": noeud(
			"« Deux minotaures et une manticore. La Guilde les a livrés ce matin, ils ont pas mangé. » Il cherche la bonne "
			"clé. « Le sable est lourd près des murs. La queue de la manticore, c'est elle qu'il faut regarder. Pas la "
			"gueule. Tout le monde regarde la gueule. »",
			choix("entrer", "« Ouvrez. »", condition={"acces_ouvrable": True}, action={"service": "acces", "op": "passer"}),
			choix("attendre", "« Laissez-moi un moment. »", "fin")),
		"ouvre": noeud("La grille monte. Dehors, la clameur tombe d'un coup, puis revient, plus haute. Aux loges, on se "
					   "penche.", choix("arme", "Avancer sur le sable.", "fin")),
		"refus": noeud("« Pas de jeux aujourd'hui. »", ok()),
		"donne": noeud(
			"Il vous tend une palme tressée, et retient un instant votre poignet pour regarder votre bras. « Faites voir "
			"ça à quelqu'un. » Là-haut, on rit déjà d'autre chose. « Ils se souviendront de vous jusqu'au dîner. »",
			choix("fin", "(Quitter le sable.)", "fin")),
		"trop_lourd": noeud("« Vous tenez à peine sous ce sac. Posez quelque chose. »", ok()),
		"apres": noeud("« Non. » Il teste un verrou. « C'est mieux. Ceux dont on parle encore, on les fait revenir. »", ok()),
		"silence": noeud(
			"Une chaleur vous monte à la gorge, et la phrase s'arrête là. Spiculus a cessé de compter ses clés. Il pousse vers "
			"vous un seau et une louche. « Buvez. Ça l'éteint pas, mais ça occupe les mains. »\n\nIl attend que la louche soit "
			"vide. « Quarante-deux fois, je suis ressorti par cette grille, et tout un gradin demandait comment "
			"c'était. » Il raccroche la louche. « J'ai toujours dit : chaud. »", ok()),
		"muettes": noeud(
			"« Depuis que vous êtes sur l'escalier. » Dans la loge des Frangipani, un éventail s'est arrêté à mi-course. Personne "
			"ne se penche. « Il paraît que quelqu'un a dit non, et plus haut que leurs coussins. Où ça, je demande pas. » Il fait "
			"tourner une clé autour de son doigt. « Ici, on lève le pouce ou on le baisse. Moi, en quarante-deux fois, j'ai "
			"jamais pensé à leur répondre. »", ok()),
	}, vocation="guerrier",
		services={"acces": {"lieu": ARENE, "noeuds": {"ouvre": "ouvre", "refus": "refus"}},
				  "don": don(PALME, "donne", "trop_lourd")})


def arene():
	cells = _grille(_ARENE)()
	return [
		{"_id": ARENE, "type": "lieu", "label": "L'arène du Colisée", "image": image_de(ARENE), "categorie": "battle_map",
		 "dimensions": {"x": H.L_CARTE, "y": H.H_CARTE}, "cells": cells, "tags": ["donjon", "arene"],
		 "acces": {"gardien": SPICULUS, "cycle": 1, "refus": "La grille de l'arène est baissée.",
				   "conditions": [H.apport_actif(PALME), {"combat_gagne": {"lieu": ARENE, "attendu": False}}]}},
		{"_id": "donjon:combat_de_l_arene_du_colisee", "type": "donjon", "nom": "Les jeux du Colisée",
		 "description": "Le sable du Colisée, sous les loges des vieilles familles.", "portail": COLISEE,
		 "niveau_min": 4, "niveau_max": 5,
		 "battle_maps": [{"lieu": ARENE, "especes": ["espece:manticore", "espece:minotaure"],
						  "composition": {"espece:manticore": 1, "espece:minotaure": 2},
						  "niveau_min": 4, "niveau_max": 5}]},
	]


def alberic():
	q = Q_MAROZIA
	return pnj_doc(ALBERIC, "Albéric", "ogre", "Secrétaire de Marozia. Il range les quémandeurs par ordre de patience.",
		PORTRAITS[ALBERIC], {
			"accueil": noeud(
				"Un ogre aligne des tablettes sur un pupitre trop petit pour lui. « Votre nom ira sous celui-ci. » Il montre "
				"une tablette jaunie. « Lui attend depuis le printemps. »",
				choix("familles", "« Hilaire m'envoie. »", "familles",
					  condition={"quete_active": {"id": q}, "enigme_resolue": {"id": E_FAMILLES, "attendu": False}}),
				choix("recue", "« Elle me reçoit ? »", "recue",
					  condition={"quete_active": {"id": q}, "enigme_resolue": {"id": E_FAMILLES}}),
				choix("qui", "« Qui est Marozia ? »", "qui"),
				choix("visages", "« Qui a repeint ces visages ? »", "visages"),
				choix("fin", "(Prendre place sur le banc.)", "fin")),
			"qui": noeud(
				"« Une senatrix. » Il redresse une tablette d'un cheveu. « Il y en a douze. On dit “le Sénat” quand elle est "
				"d'accord, et “certains sénateurs” quand elle ne l'est pas. »", ok()),
			# Trace ambiguë (docs/plan_paradis.md § 13) : la fève explique la couronne, la goutte explique la jambe.
			"visages": noeud(
				"« La famille. On hérite, on fait effacer un cousin. » Au bout de la table peinte, la couleur s'écaille. "
				"Dessous, un autre convive : une couronne, une jambe emmaillotée, posée sur un tabouret. Albéric suit votre "
				"regard. « Un aïeul. La couronne, c'est la fève des Saturnales. La jambe, c'est la goutte. » Il souffle sur "
				"une tablette qui n'a pas de poussière. « Ils boivent bien, dans cette maison. »", ok()),
			"familles": noeud(
				"« Sa voix en vaut une. Il lui en faut quatre autres. » Il pousse devant vous quatre tablettes gravées et "
				"quatre blanches. « Elle sait qui convaincre. Elle ne sait pas avec quoi, et elle déteste demander. Vous "
				"avez des oreilles. Remplissez. »",
				choix("remplir", "(Prendre le stylet.)", "fin", enigme=E_FAMILLES),
				choix("plus_tard", "« Je vais écouter la ville. »", "fin")),
			"recue": noeud("Il se lève, ce qui prend un moment, et tient la porte. « Ne vous asseyez pas. Il n'y a qu'un "
						   "siège, et ce n'est pas un oubli. »", choix("fin", "(Entrer.)", "fin")),
		}, vocation="lettre")


def enigme_familles():
	return enigme(E_FAMILLES, "Les quatre familles", "association", ANTICHAMBRE,
		"Quatre tablettes portent un nom de famille. Les quatre autres attendent ce qui ferait lever sa main : pas ce que "
		"la famille demande au Sénat, mais ce que Rome dit d'elle.",
		{"gauche": [
			{"id": "frangipani", "texte": "Les Frangipani."},
			{"id": "crescentii", "texte": "Les Crescentii."},
			{"id": "pierleoni", "texte": "Les Pierleoni."},
			{"id": "colonna", "texte": "Les Colonna."},
		], "droite": [
			{"id": "ombre", "texte": "Une loge à l'ombre."},
			{"id": "pierre", "texte": "Leur nom, rendu à une pierre."},
			{"id": "pont", "texte": "Un cuivre par charrette, sur un pont."},
			{"id": "demande", "texte": "Rien. Qu'on vienne le leur demander."},
		]},
		{"paires": {"frangipani": "ombre", "crescentii": "pierre", "pierleoni": "pont", "colonna": "demande"}, "seuil": 4},
		"Albéric relit les quatre tablettes. Son gros doigt s'arrête sur la dernière, et il a un petit bruit de gorge, "
		"peut-être un rire. Il disparaît derrière la tenture. Quand il revient, il laisse la porte ouverte.",
		"Albéric efface la cire du plat du pouce. « Si je lui porte cela, elle me fera recommencer l'alphabet. Écoutez "
		"mieux. »",
		[compagnon("voleur", "echec", "« Le Colisée, le mausolée, le Capitole, la bibliothèque. À Rome, chaque famille a son "
				   "coin où l'on médit d'elle. »"),
		 compagnon("lettre", "echec", "« Ce qu'on a perdu compte plus que ce qu'on n'a jamais eu. L'une d'elles a perdu un "
				   "tombeau. »")],
		[H.apport_actif(TABLETTE)], bouton=False)


def marozia():
	q = Q_MAROZIA
	return pnj_doc(MAROZIA, "Marozia", "humain",
		"Senatrix d'une très vieille famille de Rome. Elle veut un témoin à elle de l'autre côté de la porte.",
		PORTRAITS[MAROZIA], {
			"accueil": noeud(
				"« Les Colonna. Rien, seulement qu'on demande. » Elle lève enfin les yeux. « Onze ans que je leur offre des "
				"terres. » Elle vous regarde comme on regarde un outil bien fait.",
				choix("tablette", "« Le pape attend votre voix. »", condition=dict(pendant(q), don_recu=False),
					  action={"service": "don"}),
				choix("pourquoi", "« Qu'y gagnez-vous ? »", "pourquoi"),
				choix("plan", "« Il manque un quartier, sur votre plan. »", "plan"),
				choix("fresques", "« Sur vos fresques, un convive ne pose pas le pied par terre. »", "fresques"),
				choix("parole", "« À Mu, j'ai parlé avec Échidna. »", "parole", condition=apres(Q_PAROLE)),
				choix("retour_scelle", "« J'ai franchi la porte. »", "retour_scelle", condition=apres(Q_SCELLER)),
				choix("retour_refuse", "« J'ai franchi la porte. »", "retour_refuse", condition=apres(Q_REFUSER)),
				choix("fin", "(Se retirer.)", "fin")),
			"pourquoi": noeud(
				"« Un témoin. » Elle le dit comme un prix. « Depuis que cette ville existe, tout ce que je sais de cette porte, "
				"je le tiens de ceux qui la gardent. Vous achèteriez un cheval, vous, sur la parole du vendeur ? »", ok()),
			"plan": noeud("« Je n'y mets que ce que j'ai vu. » Elle suit du doigt le bord du blanc. « J'ai quarante-six ans. "
						  "J'habite à mille pas. »", ok()),
			"fresques": noeud(
				"« Lequel ? » Elle n'attend pas la réponse. « Quatre banquets, quatre maîtres de maison, quatre peintres. Et "
				"quatre fois la jambe sur un tabouret. » Elle trace un trait net dans la cire. « Mon père l'avait aussi. La "
				"goutte est la seule chose que nous nous léguions sans testament. »", ok()),
			"parole": noeud(
				"Le stylet reste en l'air. « Parlé. Avec elle. » Elle repose l'outil bien droit. « Au Sénat, on m'explique "
				"qu'on ne parle pas à ces choses. Je leur dirai que cela dépend de qui parle. »", ok()),
			"donne": noeud(
				"Elle presse son anneau dans la cire, sans se presser. « Je ne vous demande pas de promettre. Les gens qui "
				"remontent de là ne tiennent pas ce qu'ils promettent. » Elle souffle sur l'empreinte. « Je vous demande "
				"de repasser. »", choix("fin", "(Prendre la tablette.)", "fin")),
			"trop_lourd": noeud("« Débarrassez-vous. Je n'aime pas répéter une signature. »", ok()),
			"retour_scelle": noeud(
				"Elle a fait sortir Albéric. Vous commencez. Les marches, la balance, une voix. Puis votre gorge brûle, et "
				"vous vous taisez. Elle ne s'en étonne pas : elle note l'endroit exact où vous avez cessé. « Merci, dit-elle. "
				"C'est là que je creuserai. »", ok()),
			"retour_refuse": noeud(
				"Elle a fait sortir Albéric. Vous commencez. Les marches, la balance, un refus. Au mot, elle relève la tête. "
				"« Vous leur avez dit non ? » Votre gorge brûle avant la suite. Elle note l'endroit où vous avez cessé, et "
				"pour la première fois, elle vous désigne le siège.", ok()),
		}, vocation="noble", services={"don": don(TABLETTE, "donne", "trop_lourd")})


# ---------------------------------------------------------------------------------------------
# Rome : facultatives et témoins
# ---------------------------------------------------------------------------------------------

def othon():
	return pnj_doc(OTHON, "Othon", "nain", "Sergent du Château Saint-Ange, au service de la porte du mausolée.",
		PORTRAITS[OTHON], {
			"accueil": noeud(
				"Un nain note votre arrivée, l'heure, et l'état de vos bottes. « Jérusalem, c'est l'arche. L'audience, c'est "
				"l'escalier. Le reste, c'est fermé. »",
				choix("cachet", "« J'ai un cachet aux clés. »", "cachet", condition=avant(Q_SOMMET)),
				choix("tombeau", "« C'était un tombeau, ici ? »", "tombeau"),
				*choix_apport("« Vous regardez souvent le toit. »", "« Pour l'ange… »",
							  "Lui tendre la déposition de Junia."),
				choix("apres", "« Vous montez encore, la nuit ? »", "apres", condition=apres(Q_ANGE)),
				choix("fin", "(Passer.)", "fin")),
			"cachet": noeud("Il vérifie les deux clés à la lumière, puis le numéro. « L'escalier. Ne parlez pas fort, là-haut, "
							"la voûte est bavarde. »", ok()),
			"tombeau": noeud(
				"« Le mausolée d'un ancien maître de Rome. Puis les Crescentii l'ont tenu, des générations. » Il montre, "
				"au-dessus de la porte, une pierre dont l'inscription a été martelée. « Leur nom était là. Ils envoient "
				"quelqu'un chaque année demander qu'on le regrave. Chaque année, on leur répond que la pierre est fragile. »",
				ok()),
			"propose": noeud(
				"Il baisse son registre. « On dit qu'un ange s'est posé là-haut, au temps de la peste, et qu'il a rengainé "
				"son épée. Tout le monde le dit. » Il se gratte la barbe. « Moi, j'y monte la garde, et j'ai vu une plume. "
				"Une. Il y a neuf nuits. » Il regarde autour de lui. « Junia, au Capitole. Ses oies ont crié la nuit où les "
				"voleurs ont escaladé la butte. Si quelque chose a volé au-dessus de Rome, elles le savent. »",
				accepter("« Je lui demanderai. »"),
				choix("plus_tard", "« Une plume de pigeon ? »", "fin")),
			"accepte": noeud("« Qu'elle le mette par écrit. Un sergent ne monte pas chez le pape avec un bruit d'oie. »",
							 choix("fin", "(Prendre congé.)", "fin")),
			"rappel": noeud("« Junia, au Capitole. Par écrit. »", ok()),
			"partiel": noeud("« Ça ne dit rien de l'ange. »", ok()),
			"remis": noeud(
				"Il lit lentement, un doigt sous chaque mot. « “Elles n'ont pas crié. Elles se sont couchées.” » Il relit. "
				"« Donc rien n'est passé. Ou quelque chose est passé, et elles… » Il sort de sa manche une longue plume grise, "
				"la tourne vers la fenêtre. Elle est blanche. « Je ne vais pas monter chez le pape avec ça. » Il range la "
				"feuille et la plume ensemble.", choix("fin", "(Le laisser à sa porte.)", "fin")),
			"apres": noeud("« Toutes. » Il note l'heure. « Le bronze n'a pas bougé. Enfin, l'épée est un peu plus basse que "
						   "dans mon souvenir. Mais c'est mon souvenir. »", ok()),
		}, vocation="garde",
		services={"apport": {"offre": offre(Q_ANGE, "L'ange du mausolée",
			"Le sergent Othon a ramassé une plume au sommet du Château Saint-Ange. Est-ce l'ange du vieux récit, est-il "
			"sorti de sous Saint-Pierre ? Demandez à Junia, la gardienne des oies du Capitole, ce que ses bêtes ont "
			"entendu cette nuit-là, et rapportez sa déposition.", DEPOSITION, 300), "noeuds": NOEUDS_APPORT}})


def junia():
	return pnj_doc(JUNIA, "Junia", "humain", "Gardienne des oies du Capitole.", PORTRAITS[JUNIA], {
		"accueil": noeud(
			"Une vingtaine d'oies vous barrent la route, le cou tendu. Une femme leur jette une poignée de grain, et elles "
			"vous oublient. « Elles savent que vous êtes là. C'est tout ce qu'on leur demande. »",
			choix("nuit", "« Il y a neuf nuits, qu'ont-elles entendu ? »",
				  condition=dict(pendant(Q_ANGE), don_recu=False), action={"service": "don"}),
			choix("porte", "« Qu'y a-t-il derrière ces battants ? »", "porte"),
			choix("voisins", "« Qui vit sur la butte ? »", "voisins"),
			choix("fin", "(Contourner les oies.)", "fin")),
		"porte": noeud(
			"« L'Olympe, à ce qu'on dit. » Elle pose la main à plat sur le bronze, et l'ôte. Les poils de son bras se sont "
			"dressés. « Mon arrière-grand-mère gardait déjà les oies ici. Personne n'a jamais frappé de l'autre côté. » Elle "
			"ramasse son grain. « Personne n'a jamais frappé de celui-ci non plus. »", ok()),
		"voisins": noeud(
			"« Les Colonna, là-haut. » Elle baisse la voix, comme si les oies pouvaient répéter. « L'hiver dernier, le toit de "
			"l'enclos a cédé. Ils l'ont vu de leur terrasse. Le vieux est descendu une semaine plus tard : “Vous auriez pu "
			"demander.” Il avait l'air vexé. Il a tout payé. »", ok()),
		"donne": noeud(
			"« Il y a neuf nuits ? » Elle ne cherche pas. « Elles n'ont pas crié. » Elle prend votre feuille et écrit en gros "
			"caractères appliqués. « Elles se sont couchées. Toutes ensemble, le cou par terre. Je ne les avais jamais vues "
			"faire ça. » Elle vous rend la feuille. « Pour les voleurs, elles crient. »",
			choix("fin", "(Ranger la feuille.)", "fin")),
		"trop_lourd": noeud("« Vous n'avez plus une main de libre. »", ok()),
	}, vocation="marchand", services={"don": don(DEPOSITION, "donne", "trop_lourd")})


def cassia():
	return pnj_doc(CASSIA, "Cassia", "elfe", "Bibliothécaire du Sénat de Rome.", PORTRAITS[CASSIA], {
		"accueil": noeud(
			"Une elfe passe le long des armoires en touchant chaque serrure du bout des doigts. « Dix-neuf. » Elle recommence. "
			"« Toujours dix-neuf. Il y a des jours où cela m'étonne. »",
			*choix_apport("« Je cherche la fin du récit du poète florentin. »", "« Le feuillet du poète… »",
						  "Lui rendre le dernier feuillet."),
			choix("registres", "« Ces registres de péage, à qui sont-ils ? »", "registres"),
			choix("apres", "« Le cahier est revenu à sa place ? »", "apres", condition=apres(Q_RECIT)),
			choix("fin", "(Lire en silence.)", "fin")),
		"registres": noeud(
			"« Aux Pierleoni. Quarante volumes, et rien que des charrettes. » Elle en ouvre un : des bâtons, par paquets de "
			"cinq. « Ils tenaient un pont sur le Tibre, un cuivre par essieu. On le leur a repris. Ils comptent encore les "
			"charrettes, de leur balcon. »", ok()),
		"propose": noeud(
			"Elle s'arrête devant la place vide. « À Reykjavik, on n'a que la descente. Ici, nous avions la montagne, et ce "
			"qui vient après. » Son doigt mesure le vide. « Le cahier est là, chez les Templiers. Je leur ai demandé. On m'a "
			"répondu qu'il était en restauration. Depuis quarante ans. Il ne m'en manque qu'un feuillet, le dernier. "
			"La doyenne Pétronille, à la basilique, saura où il est. Elle sait toujours où sont les choses qu'on a rangées. »",
			accepter("« Je lui demanderai. »"),
			choix("plus_tard", "« Pas aujourd'hui. »", "fin")),
		"accepte": noeud("« Ne lui dites pas que c'est pour moi. Elle le saura de toute façon, mais elle préfère deviner. »",
						 choix("fin", "(Prendre congé.)", "fin")),
		"rappel": noeud("« Pétronille, à la basilique. Un feuillet, un seul. »", ok()),
		"partiel": noeud("« Ce n'est pas sa main. »", ok()),
		"remis": noeud(
			"Elle lit debout. Le poète est au sommet, il voit la lumière, et il écrit qu'il a vu. Puis il écrit que les mots "
			"lui manquent. Puis plus rien. Elle retourne le feuillet : le dos est blanc. « Tout ce chemin. » Elle ne paraît "
			"pas déçue. « On nous a caché quarante ans une page où il dit qu'il ne peut pas le dire. » Elle passe l'ongle au "
			"bord de la dernière ligne, là où le papier a roussi.",
			choix("fin", "(La laisser ranger.)", "fin")),
		"apres": noeud("« Entre deux volumes de charrettes. Personne n'ira l'y chercher. » Elle touche la serrure en passant. "
					   "« Le bord roussi, vous l'avez vu ? Il n'y a pas de lampe, au sommet de sa montagne. »", ok()),
	}, vocation="lettre",
		services={"apport": {"offre": offre(Q_RECIT, "La fin du récit",
			"Le récit du poète florentin s'arrête à l'Enfer partout, sauf à Rome. Cassia, à la bibliothèque du Sénat, veut "
			"le dernier feuillet, celui du sommet. Les Templiers l'ont « rangé » : voyez la doyenne Pétronille, à la "
			"basilique Saint-Pierre.", FEUILLET_POETE, 300), "noeuds": NOEUDS_APPORT}})


def petronille():
	return pnj_doc(PETRONILLE, "Pétronille", "nain",
		"Doyenne de la garde de la porte. Elle a vu descendre onze personnes, et remonter quatre.",
		PORTRAITS[PETRONILLE], {
			"accueil": noeud(
				"Une naine aux cheveux blancs est assise en travers des marches, une hache sur les genoux, un tricot par-dessus "
				"la hache. « Enjambez. Tout le monde enjambe. »",
				choix("descendre", "« Vous ne voulez pas que je descende. »", "descendre", condition=avant(Q_SOMMET)),
				choix("descendre_pendant", "« Vous n'approuvez pas. »", "descendre", condition=pendant(Q_SOMMET)),
				choix("feuillet", "« Il manque un feuillet, à la bibliothèque du Sénat. »",
					  condition=dict(pendant(Q_RECIT), don_recu=False), action={"service": "don"}),
				choix("retour_scelle", "« Me revoici. »", "retour_scelle", condition=apres(Q_SCELLER)),
				choix("retour_refuse", "« Me revoici. »", "retour_refuse", condition=apres(Q_REFUSER)),
				choix("fin", "(Enjamber la hache.)", "fin")),
			"descendre": noeud(
				"« Descendre, si. J'ai rien contre. » Une maille, une autre. « C'est remonter que j'aime pas. Onze, que j'en ai "
				"vu descendre. Quatre sont remontés. Le premier a voulu raconter à sa femme. » Elle pose son tricot. « On a "
				"retrouvé la femme. »",
				choix("mieux", "« Vous voudriez que je reste en bas ? »", "mieux"), ok()),
			"mieux": noeud(
				"« Je voudrais que la curiosité vous passe, ou la parole. » Elle vous détaille, sans méchanceté. "
				"« Rémus a fondé la garde pour que la porte reste fermée. Pas pour qu'on la fasse visiter. Marozia, elle, veut "
				"des histoires. Elle les écoutera de loin, ses histoires. Vous, vous serez dedans. »", ok()),
			"donne": noeud(
				"« C'est Cassia qui vous envoie. » Elle n'attend pas la réponse et tire d'une poche de son tablier un feuillet "
				"plié en quatre. « Il est pas perdu, il est au chaud. » Elle le garde encore un peu. « Vous le lirez de toute "
				"façon. Regardez bien où il s'arrête. Il a senti la chaleur, lui. Il a posé la plume. C'est pour ça qu'il est "
				"mort vieux. »", choix("fin", "(Prendre le feuillet.)", "fin")),
			"trop_lourd": noeud("« Vous avez les bras pleins. Je le garde. J'ai l'habitude. »", ok()),
			"retour_scelle": noeud(
				"Elle compte sur ses doigts. « Cinq. » Elle vous fait asseoir à côté d'elle et vous met une gourde dans la main. "
				"« Buvez. Ça passe pas, mais ça occupe. » Elle ne demande rien. Au bout d'un moment, elle reprend son tricot. "
				"« Vous leur avez obéi. Ça se voit au dos. »", ok()),
			"retour_refuse": noeud(
				"Elle compte sur ses doigts. « Cinq. » Elle vous fait asseoir à côté d'elle et vous met une gourde dans la main. "
				"« Buvez. Ça passe pas, mais ça occupe. » Puis elle regarde l'escalier derrière vous, et rapproche sa hache. "
				"« Il y a quelque chose qui vous attend, en bas. Ça fait trente ans que je garde cette porte, elle a jamais "
				"respiré comme ça. »", ok()),
		}, vocation="templier", services={"don": don(FEUILLET_POETE, "donne", "trop_lourd")})


def fabia():
	return pnj_doc(FABIA, "Fabia", "hobbit", "Gardienne de la grotte de la Louve, héritière des Luperques.",
		PORTRAITS[FABIA], {
			"accueil": noeud(
				"Une hobbite repasse au charbon l'oreille de la louve. Elle recule, plisse les yeux, noircit encore un trait. « Le "
				"dessin est à Rémus. Le charbon est à moi. »",
				choix("louve", "« Elle gardait cette grotte ? »", "louve"),
				*choix_apport("« Ces manteaux ont vu trop d'hivers. »", "« Les peaux… »", "Déposer les peaux brutes."),
				choix("apres", "« Les manteaux tiennent ? »", "apres", condition=apres(Q_LOUVE)),
				choix("fin", "(Remonter vers la nef.)", "fin")),
			"louve": noeud("« Elle gardait. Personne sait quoi : la grotte était vide, ou la porte était déjà là. Elle, elle "
						   "savait, et elle est restée. Nous, on fait pareil. »", ok()),
			"propose": noeud(
				"Elle décroche un manteau ; la peau craque et s'ouvre le long du dos. « On court avec, à la fin de l'hiver, "
				"comme les premiers. Ou on courait. » Elle replie les morceaux. « Quatre peaux brutes. N'importe quelle bête, "
				"sauf du loup. Pour du loup, je vous mets dehors. »",
				accepter("« Pas de loup. Entendu. »"),
				choix("plus_tard", "« Une autre fois. »", "fin")),
			"accepte": noeud("« Et pas tannées ! Tannées, elles sentent la boutique. »", choix("fin", "(Prendre congé.)", "fin")),
			"rappel": noeud("« Quatre peaux brutes. Pas de loup. »", ok()),
			"partiel": noeud("« C'est un début. Il en faut quatre. »", ok()),
			"remis": noeud(
				"Elle étale les peaux sur la pierre et choisit la plus laide pour elle. « Ils étaient deux, vous savez. "
				"Romulus a pris le rempart, avec ses cavaliers. Rémus a pris la grotte, avec nous autres, les coureurs. Lui "
				"voulait que rien n'entre. Rémus, lui, voulait que rien ne sorte. » Elle taille, sans patron. « On raconte que "
				"Romulus l'a tué pour un mur qu'il avait sauté. Ici, on raconte qu'il l'a pas sauté. Il est revenu en courant "
				"d'en bas, et son frère a pas voulu entendre ce qu'il criait. »",
				choix("fin", "(La laisser coudre.)", "fin")),
			"apres": noeud("« On a couru, l'autre soir. » Elle montre la louve, dont l'oreille est toute fraîche. « Elle avait "
						   "l'air contente. C'est le charbon, je sais. »", ok()),
		}, vocation="templier",
		services={"apport": {"offre": offre(Q_LOUVE, "La grotte de la Louve",
			"Les gardiens de la grotte de la Louve, héritiers des Luperques de Rémus, n'ont plus de manteaux dignes de leur "
			"course. Rapportez quatre peaux brutes à Fabia. Pas de loup.", PEAUX, 300, quantite=4),
			"noeuds": NOEUDS_APPORT}})


# ---------------------------------------------------------------------------------------------
# Sous la basilique : la nécropole, Pierre
# ---------------------------------------------------------------------------------------------

def acca():
	mur = {"enigme_resolue": {"id": E_MUR}}
	return pnj_doc(ACCA, "Acca", "elfe", "Gardienne de la nécropole, sous Saint-Pierre.", PORTRAITS[ACCA], {
		"accueil": noeud(
			"Une elfe lève sa lampe vers votre visage, puis la rabaisse aussitôt vers le sol. « Ne touchez pas l'enduit. Il "
			"marque. »",
			choix("mur", "« Qui a laissé ces traces ? »", "mur"),
			choix("arbre", "« Et cet arbre, là, que personne ne lit ? »", "arbre", condition=mur),
			choix("maelys", "« Ces signes… Maëlys en garde une liasse. »", "maelys",
				  condition=dict(mur, quete_reussie={"id": Q_VESTIGES})),
			choix("jumieges", "« Il y avait la même écriture autour du portail de Jumièges. »", "jumieges",
				  condition=dict(mur, quete_reussie={"id": Q_JUMIEGES})),
			choix("porte", "« La porte est derrière ? »", "porte", condition=mur),
			choix("fin", "(Baisser la voix et reculer.)", "fin")),
		"mur": noeud("« Ceux qui sont passés. Ceux qui ont attendu. Ceux qui ont seulement voulu qu'on sache qu'ils étaient "
					 "venus jusque-là. » Elle déplace la lampe d'un pas. « Je sais lire deux de ces langues. Je ne vous dirai "
					 "pas ce qu'elles disent. »", ok()),
		"arbre": noeud(
			"Un arbre sans feuilles, gravé profond, et une ligne de signes au pied. L'enduit rouge s'arrête net autour, comme "
			"un cadre. « L'enduit est tombé là, on l'a repris. Le maçon n'avait plus la bonne terre, ça a foncé. » Elle a "
			"répondu vite. « C'est un mur, vous savez. Ça s'abîme. »", ok()),
		"maelys": noeud(
			"Une porte rouge, un arbre mort, un même lieu. Maëlys l'avait dit d'une voix lasse, en renouant son ruban. Ici, le "
			"rouge encadre l'arbre comme un chambranle. Acca suit votre regard. « C'est l'enduit », répète-t-elle. Sa lampe, "
			"elle, est restée dessus.", ok()),
		"jumieges": noeud("« Alors quelqu'un voyage beaucoup. » Elle passe la lampe dans l'autre main. « Ou écrit beaucoup. »",
						  ok()),
		"porte": noeud(
			"« Elle s'ouvre à ceux qui portent le rang S, à la Guilde d'ici ou à celle de Lutècia. Les autres frappent, et il ne "
			"se passe rien. C'est ce qui peut leur arriver de mieux. »", ok()),
	}, vocation="templier")


def enigme_mur():
	return enigme(E_MUR, "Le mur rouge", "association", NECROPOLE,
		"Cinq traces se détachent dans la lumière d'Acca. Quatre ont une main, une époque, une langue. Rattachez chacune à "
		"qui l'a laissée.",
		{"gauche": [
			{"id": "main", "texte": "Une main soufflée à l'ocre, le contour seul, à hauteur d'épaule."},
			{"id": "louve", "texte": "Une louve au charbon ; dessous, deux traits, dont un barré."},
			{"id": "lyre", "texte": "Trois vers en grec, une lyre à la fin. Le dernier vers regarde en arrière."},
			{"id": "tercet", "texte": "Deux lignes rimées en langue toscane. La troisième manque."},
		], "droite": [
			{"id": "ancien", "texte": "Quelqu'un d'avant les murs, qui n'avait pas d'écriture, ou n'en voulait pas."},
			{"id": "luperque", "texte": "Un Luperque, au temps où les jumeaux ne se parlaient plus."},
			{"id": "chanteur", "texte": "Un chanteur hellène, venu chercher quelqu'un."},
			{"id": "poete", "texte": "Un poète florentin, qui comptait tout par trois."},
		]},
		{"paires": {"main": "ancien", "louve": "luperque", "lyre": "chanteur", "tercet": "poete"}, "seuil": 4},
		"La pierre derrière l'enduit se met à tiédir. Sans un bruit, un pan du mur s'efface sur un escalier qui descend, et "
		"d'où vient pourtant la lumière. Reste la cinquième trace, que rien ne rattache : un arbre mort, et une ligne de "
		"signes. Acca a déjà détourné la lampe.",
		"Le mur reste froid. « Regardez la main avant de regarder le dessin », dit Acca.",
		[compagnon("lettre", "echec", "« Une rime sur trois lignes, et la dernière absente. Il n'y a qu'un poète pour laisser ça. »"),
		 compagnon("templier", "echec", "« Deux traits, un barré. Deux frères. On apprend ça le premier jour, chez nous. »"),
		 compagnon("menestrel", "echec", "« Un chanteur qui regarde en arrière… On en a fait vingt chansons. Il la perd toujours. »")],
		[EPREUVE_FAITE])


def pierre():
	livre = {
		"pillage": noeud(
			"Il trouve la ligne tout de suite. « “Départ : la veille du feu.” » Il fronce les sourcils. « La veille. » En bas, le "
			"juge vous faisait entrer le jour où vous avez quitté les vôtres, les braises encore chaudes. Pierre pose son "
			"doigt sous le mot, et ne le retire pas. « L'un de nous deux se trompe. Je ne vois pas lequel. »", ok()),
		"famine": noeud(
			"Il trouve la ligne tout de suite. « “Départ : après la moisson.” » Il lève un œil. « Il y a donc eu une moisson. » "
			"Vous vous souvenez d'une terre nue. Il incline le livre vers la lumière, comme si l'encre pouvait changer d'avis. "
			"« Le juge d'en bas ne dit pas cela, je suppose. »", ok()),
		"exil": noeud(
			"« Une sentence. Bannissement, avec la date et l'heure. » Il tourne le livre vers vous. Là où devrait figurer celui "
			"qui l'a prononcée, la page est blanche, et l'on voit la trace d'une plume qui s'est posée sans écrire. « On ne "
			"laisse jamais cette case vide », dit-il. Il le dit deux fois.", ok()),
		"secret": noeud(
			"Il lit, et cesse de lire. Puis il tourne le livre vers vous sans un mot. Ce que vous avez tu est là, de la même "
			"main que tout le reste.",
			choix("lire", "(Lire.)", "secret_lu"),
			choix("fermer", "(Refermer le livre.)", "secret_ferme")),
		"aucune": noeud(
			"Il remonte la colonne, la redescend, passe à la page d'avant. « Aucun jugement n'a jamais été rendu sur vous. » Il "
			"vous regarde autrement. « Ni en bas, ni ici. Vous êtes sur la route, et personne ne sait depuis quand. »", ok()),
	}
	return pnj_doc(PIERRE, "Saint Pierre", "inconnu",
		"Le portier de la cité céleste. Il tient les clés, et le livre des noms.", PORTRAITS[PIERRE], {
			"accueil": noeud(
				"Un vieil homme est assis devant une porte trop grande pour lui, un livre ouvert sur les genoux. Deux clés "
				"pendent à sa ceinture ; l'une brille d'usage, l'autre est neuve. « Vivant, dit-il. Approchez. Je n'entends "
				"plus très bien ceux qui restent loin. »",
				choix("interroger", "« Vous vouliez savoir quelque chose ? »", "interroger", condition=SANS_CHOIX),
				*[choix(f"livre_{r or 'aucune'}", "« Et moi, dans votre livre ? »", r or "aucune", condition={"intro_raison": r})
				  for r in RAISONS],
				choix("refus", "« Vous est-il arrivé de refuser ? »", "refus"),
				choix("ligne", "« Et la Voix, a-t-elle sa ligne ? »", "ligne", condition=apres(Q_SCELLER)),
				choix("ligne_refus", "« Et la Voix, a-t-elle sa ligne ? »", "ligne", condition=apres(Q_REFUSER)),
				*[choix(f"feuillet_{s}", "« On m'attend en haut. Il me faut une preuve. »",
						condition={"quete_active": {"id": Q_SOMMET}, "quete_reussie": {"id": qe}, "don_recu": False},
						action={"service": "don"}) for s, qe in (("scelle", Q_SCELLER), ("refuse", Q_REFUSER))],
				choix("fin", "(S'écarter de la porte.)", "fin")),
			"interroger": noeud(
				"« Qu'avez-vous vu, avant d'arriver ici ? Pas ce que vous croyez. Ce que vous avez vu. »",
				choix("parole", "« À Mu, un trône vide. Une mère a baissé la garde. »", "vu_parole", condition=apres(Q_PAROLE)),
				choix("combat", "« À Mu, une bête qui défendait ses petits. »", "vu_combat",
					  condition={"quete_reussie": {"id": Q_PAROLE, "attendu": False}}),
				choix("hekla", "« Sous l'Hekla, une prison bien tenue. »", "vu_hekla"),
				choix("taire", "(Ne rien dire.)", "vu_rien")),
			"vu_parole": noeud("« Vide. » Il écrit un mot, le relit. « On me dit toujours qu'ils sont partis. On ne me dit "
							   "jamais qui a éteint les lampes. »", ok("interroger")),
			"vu_combat": noeud("« Et vous avez frappé. » Il n'y a ni blâme ni louange. « J'aurais aimé savoir ce qu'elle voulait "
							   "dire. Je l'écrirai comme cela : “n'a pas été entendue”. »", ok("interroger")),
			"vu_hekla": noeud("« Bien tenue, oui. Ils reçoivent mes listes. » Il tapote la page. « Je n'ai jamais reçu les leurs. »",
							  choix("passer", "« La porte est ouverte ? »", "passer"), ok("interroger")),
			"vu_rien": noeud("Il attend, puis hoche la tête. « C'est aussi une réponse. Elle prend moins de place. »",
							 choix("ok", "« La porte est ouverte ? »", "passer")),
			"passer": noeud(
				"« Je tiens les clés. Je ne tiens pas ce qu'il y a derrière. » Il se pousse d'un côté du banc. « Là-haut, on "
				"reçoit, on pèse, on inscrit, on envoie. Vous n'êtes sur aucune liste d'aujourd'hui. Ils n'aiment pas "
				"cela. »", choix("fin", "(Regarder la porte.)", "fin")),
			"refus": noeud(
				"Il ferme le livre sur son doigt. « Trois fois. J'ai refusé trois fois d'ouvrir à quelqu'un qui n'était inscrit "
				"nulle part. La troisième, il est passé. »",
				choix("comment", "« Comment ? »", "refus_comment"), ok()),
			"refus_comment": noeud("Il montre la clé neuve à sa ceinture. « J'ai fait changer la serrure. » Il n'a pas l'air de "
								   "penser que cela ait servi.", ok()),
			"secret_lu": noeud("C'est exact, à un mot près. Le mot a été gratté, puis réécrit. Pierre a poliment détourné la "
							   "tête.", ok()),
			"secret_ferme": noeud("La couverture retombe. « C'est votre droit », dit Pierre. Il marque la page d'un ruban. « Elle "
								  "sera là. »", ok()),
			"ligne": noeud(
				"« Naturellement. » Il ouvre le livre au début. « Gabriel. Raphaël. Uriel, avec une rature. Michel. » Le doigt "
				"descend, tourne une page, puis dix. Il revient au début. Il recommence plus lentement. Derrière la porte, très "
				"loin, une voix égale lit quelque chose. Pierre referme le livre. « J'ai dû mal chercher », dit-il.",
				ok()),
			"donne": noeud(
				"Il détache du livre un feuillet, blanc des deux côtés, et l'arrachement ne fait aucun bruit. « Il ne s'y est "
				"encore inscrit personne. Montrez-le à qui vous attend. » Il ajoute, sans lever les yeux : « Pour le reste, "
				"vous essaierez de le raconter. Ils essaient tous. »",
				choix("fin", "(Prendre le feuillet.)", "fin")),
			"trop_lourd": noeud("« Vous ne porterez pas une plume de plus. »", ok()),
			**livre,
		}, vocation="garde", services={"don": don(PAGE_BLANCHE, "donne", "trop_lourd")})


# ---------------------------------------------------------------------------------------------
# Le tribunal : espaces, archanges
# ---------------------------------------------------------------------------------------------

def les_lieux_du_paradis():
	tags = ["paradis"]

	def g(cle, nom, desc, cond=None):
		return [H.present_gardien(cle, nom, desc, cond)]

	porte = lieu(PORTE, "La porte de la cité céleste",
		"L'escalier descendait, et vous êtes en haut. Une esplanade de pierre claire au-dessus des nuages, un mur sans fin, "
		"une porte trop grande. Devant, un banc de bois comme il y en a devant toutes les loges de portier.",
		"chemin", parent=NECROPOLE, tags=tags,
		acces=barriere("L'escalier est là, mais la porte, au bout, ne répond pas. Il faut le rang S de la Guilde, à Rome "
					   "ou à Lutècia, et avoir lu le mur rouge.", {"enigme_resolue": {"id": E_MUR}}, RANG_S),
		pnj=[present(PIERRE, "Saint Pierre", "Un vieil homme assis devant la porte, un livre ouvert sur les genoux."),
			 present(MICHEL_CONTUMACE, "Michel", "Michel, debout devant la porte, l'épée tirée.", [apres(Q_REFUSER), CONTUMACE])])
	parvis = H.espace(PARVIS, "Le parvis où l'on reçoit",
		"Des îles de roche claire suspendues dans les nuages, reliées par des arches étroites. Des files d'ombres y "
		"patientent sans se bousculer. On les appelle une à une. Votre nom ne vient pas.", tags + ["ciel"],
		acces=barriere("Michel tient la porte. Le jugement par contumace vous précède : on ne passera pas sans l'écarter.",
					   {"ou": [NON_REFUSE, {"gardien_a_son_poste": {"lieu": SALLE_CONTUMACE, "attendu": False}}]}),
		pnj=g("gabriel", "Gabriel", "Un archange aux ailes ouvertes, un rouleau à la main, au pied de la dernière marche."))
	balance = H.espace(BALANCE, "La salle où l'on pèse",
		"Une salle à colonnes autour d'un socle. La balance qu'il portait a été démontée ; ses plateaux sont rangés contre "
		"le mur, et l'un d'eux est recousu au fil d'or.", tags + ["salle", "interieur"],
		acces=barriere("Personne ne vous a encore ouvert la marche.", gagne("gabriel")),
		pnj=g("raphael", "Raphaël", "Un archange aux manches relevées, un fil et une aiguille entre les doigts."))
	registres = H.espace(REGISTRES, "La galerie où l'on inscrit",
		"Des couloirs de niches, et dans chaque niche des registres jusqu'au plafond. Certains sont d'une encre toute "
		"fraîche. D'autres recopient, mot pour mot, le volume d'à côté.", tags + ["salle", "interieur"],
		acces=barriere("On n'inscrit pas ce qui n'a pas été pesé.", gagne("raphael")),
		pnj=g("uriel", "Uriel", "Un archange qui lit à la flamme posée dans sa paume."))
	envoi = H.espace(ENVOI, "Les marches de l'envoi",
		"Un rocher nu au-dessus du vide, une ruine de guet, un escalier qui s'arrête en plein ciel. C'est d'ici qu'on "
		"envoie. Le bord est usé, comme un seuil.", tags + ["ciel", "falaise"],
		acces=barriere("La galerie est encore gardée.", gagne("uriel")),
		pnj=g("michel", "Michel", "Un archange en armure, immobile entre vous et la dernière porte.", [NON_REFUSE]))
	trone = lieu(TRONE, "La salle du trône",
		"Une salle ronde sans fenêtre, claire pourtant. Au centre, un trône. Rien n'y est posé, et la poussière qui danse "
		"partout ailleurs s'arrête à son bord. Au pied des marches, une voix égale lit. Elle ne s'est pas interrompue à "
		"votre entrée.",
		"chemin", parent=ENVOI, tags=tags + ["interieur"],
		acces=barriere("Michel n'a pas quitté la dernière porte.", gagne("michel")),
		pnj=[present(METATRON, "Métatron", "Une figure de lumière aux ailes sans nombre, tournée vers un trône vide."),
			 present(MICHEL_TRONE, "Michel", "Michel, debout à l'écart, la main sur la garde de son épée.", [NON_REFUSE])])
	return [porte, parvis, balance, registres, envoi, trone]


def _archange(cle, nom, description, accueil, combattre, ouvre, questions):
	"""Un gardien de l'Hekla (accueil, combat, retour) plus un nœud `questions` ouvert avant ET après sa défaite.
	`questions` = [(id, libellé, condition, texte)]."""
	doc = H.gardien(cle, nom, "ange", description, accueil, combattre, ouvre,
		extra_choix=(choix("questions", "« Répondez-moi d'abord. »", "questions"),),
		extra_noeuds={
			"questions": noeud(f"{nom} attend. L'épée reste au fourreau.",
				*[choix(i, lab, i, **({"condition": c} if c else {})) for i, lab, c, _t in questions],
				choix("assez", "« Assez parlé. »", "accueil", condition={"acces_vaincu": False}),
				choix("assez_retour", "« C'est tout. »", "retour", condition={"acces_vaincu": True})),
			**{i: noeud(t, ok("questions")) for i, _l, _c, t in questions},
		})
	doc["dialogue"]["noeuds"]["retour"]["choix"].insert(0, choix("questions", "« Une question. »", "questions"))
	return doc


def les_archanges():
	milo = {"quete_reussie": {"id": CONVOI_LUTECIA}}
	elise = {"passages": {"lieu": COQ_DE_LUTECE, "min": ELISE_MORTE_APRES}}
	loi = "« Qui a écrit la loi que suit la prison ? »"
	gabriel = _archange("gabriel", "Gabriel", "Le messager de la cité céleste, celui qui reçoit.",
		"Un archange déroule un rouleau, le parcourt jusqu'en bas, l'enroule. « Nul ne vous a annoncé. Je suis celui qui "
		"annonce. » Il réfléchit à ce que cela signifie. « Vous n'êtes donc pas là. »",
		"« Je suis là. Écartez-vous. »",
		"« Alors il faudra que je l'annonce. » Le rouleau devient une lame. Deux anges descendent sans un bruit.",
		[("servir", "« Qui servez-vous ? »", None,
		  "« Nous servons celui qui nous a donné notre existence. » Il laisse un silence. « Vous aussi, vous servez ceux qui "
		  "vous l'ont donnée. Vous les appelez comment ? »"),
		 ("monde", "« Vous connaissez notre monde ? »", None,
		  "« Votre monde n'est pas notre monde. » Il regarde les nuages, sous l'arche. « On me l'a dit d'en haut. Je l'ai "
		  "répété en bas. En bas, on m'a répondu la même chose. »"),
		 ("dieux", "« Et les dieux d'en bas ? »", None,
		  "« Vos dieux vous ont menti. » Il le dit avec une sorte de douceur. « Ils vous ont dit que nous étions les leurs. »"),
		 ("loi", loi, None,
		  "« Nous. » Il n'hésite pas. « J'étais là. J'ai annoncé qu'elle était écrite. » Il hésite, cette fois. « On m'a dit "
		  "de l'annoncer. »")])
	raphael = _archange("raphael", "Raphaël", "Celui qui guérit ; il pèse, et répare la balance.",
		"Un archange recoud un plateau de balance, à genoux. Il coupe le fil, éprouve la couture du pouce. « Il s'est fendu. "
		"Cela arrive quand on pose dessus quelque chose de vivant. » Il se relève. « Je ne peux pas vous peser. Je ne peux "
		"donc pas vous laisser passer. »",
		"« Alors ne me pesez pas. »",
		"« Je vous soignerai après », dit-il, et il le pense. Il prend sa masse. Deux anges se placent à ses côtés.",
		[("milo", "« Un jeune hobbit, Milo. Il avait une carte à finir. »", milo,
		  "Raphaël cherche, les yeux fermés. « Milo. Non. » Il cherche encore. « Sa cause n'a jamais été portée devant le "
		  "tribunal. » Vous demandez pourquoi. Il regarde l'aiguille dans sa main. « On ne me le dit pas. On m'apporte ce "
		  "qu'on m'apporte. »"),
		 ("elise", "« Une naine, Élise. Elle cueillait des herbes. »", elise,
		  "« Élise. » Il répète le nom avec soin. « Je me souviendrais de quelqu'un qui soigne. Non. Sa cause n'a jamais été "
		  "portée devant le tribunal. » Il ne vous propose rien. Il a l'air de le regretter, et de ne pas savoir à qui le "
		  "dire."),
		 ("limbes", "« Il y a des ombres, en bas, qui attendent un juge. »", None,
		  "« Je sais qu'il en manque. » Il montre les plateaux rangés contre le mur, trop nombreux. « On m'a donné une balance "
		  "pour bien plus d'âmes que je n'en vois passer. »"),
		 # Trace ambiguë (docs/plan_paradis.md § 13) : l'usure de la balance explique tout, et il s'en contente.
		 ("penche", "« Elle penche, votre balance. »", None,
		  "Il pose un poids à gauche, le même à droite. Les plateaux s'égalisent. « Vous voyez. » Il ne retire pas les poids. "
		  "« Une maison de Rome. L'aïeul, un grain de trop. Le fils, deux. La petite-fille, trois. Toujours du même côté, et ils "
		  "n'avaient pas vécu pareil. » Il passe le pouce sur le fléau, cherche l'entaille, ne la trouve pas. « Une balance "
		  "s'use. J'ai commandé un autre fléau. »"),
		 # Écho de l'épreuve d'accès : le sang (Colisée) ou l'encre (Marozia). Les deux quêtes s'excluent.
		 ("sang", "« À Rome, la porte s'est gagnée sur le sable. »", apres(Q_JEUX),
		  "« Faites voir. » Il prend votre bras, remonte la manche, et suit du pouce une marque pâle. « Trois bêtes. Personne ne "
		  "m'a demandé de les peser. » Il rabat le tissu avec soin. « En bas, on criait. D'ici, on n'a pas distingué si c'était "
		  "pour vous. »"),
		 ("encre", "« À Rome, la porte s'est gagnée avec des mots. »", apres(Q_MAROZIA),
		  "« Faites voir. » Il ne regarde pas votre bras, il retourne votre main. Un peu de cire est restée sous un ongle. « Quatre "
		  "noms, et ce qui les fait plier. » Il gratte de la pointe de l'aiguille ; la cire tient. « Le sang, je sais "
		  "l'ôter. »"),
		 ("loi", loi, None,
		  "« Je l'ai recopiée. Ma main tremblait, il y a une tache au septième article. » Il réfléchit. « En bas, ils ont "
		  "recopié la tache. »")])
	uriel = _archange("uriel", "Uriel", "Celui qui garde la lumière de la cité, et les registres.",
		"La flamme tient dans la paume d'un archange, et il lit à sa lueur sans vous regarder. « Vous montez voir la Voix. Ils "
		"montent tous voir la Voix. » Il tourne la page. « On dit ici qu'elle fut un homme. On le dit bas, et jamais dans "
		"cette galerie. » La flamme grandit. « Votre nom n'est inscrit nulle part. Reculez. »",
		"« Je ne recule pas. »",
		"« Ce qui n'est pas écrit brûle bien. » Le feu descend le long de son épée. Deux anges referment les registres "
		"et les posent à l'abri.",
		[("homme", "« Un homme ? La Voix ? »", None,
		  "« J'ai dit qu'on le dit. » Il baisse la flamme. « Un homme qui marchait, et qu'on ne vit plus. C'est tout ce qu'on "
		  "dit. Demandez-le-lui. Vous verrez bien ce qu'il ne répond pas. »"),
		 ("veilleurs", "« D'autres vivants sont venus regarder, avant moi ? »", None,
		  "« Regarder, oui. Des Veilleurs d'en bas. » Il a un mot pour eux, qu'il cherche : « Des regardants. Ils se sont tenus "
		  "au seuil, ils ont vu ce qu'on voit du seuil, et ils ne l'ont pas franchi. »\n\n« Qu'ont-ils vu ? » Il souffle sur sa "
		  "flamme, la rallume, et recommence à lire."),
		 ("scribes", "« Ces registres disent tous la même chose. »", None,
		  "« C'est à cela qu'on reconnaît une vérité. » Il compare deux lignes. « Ou une copie. »"),
		 ("loi", loi, None,
		  "« Je l'ai lue. Je suis celui qui l'a lue le plus. » Il se penche. « Elle commence au milieu d'une phrase. »")])
	michel = _archange("michel", "Michel", "Celui qui exécute ce que le tribunal prononce.",
		"Michel ne tire pas son épée. Il s'est seulement placé devant la porte, et il n'y a plus de porte. Une rayure barre "
		"l'épaule de son armure. « Au-delà, on ne monte pas. Personne ne me l'a jamais demandé. »",
		"« Je vous le demande. »",
		"« Bien. » Il a presque l'air soulagé. L'épée sort. Deux anges se posent au bord du vide, derrière vous.",
		[("jette", "« Qui jette ? »", None,
		  "« Lui, vous voulez dire. » Il touche la rayure, sans y penser. « Personne ne l'a jeté. Il est tombé. »"),
		 ("lucifer", "« Lucifer dit autre chose. »", None,
		  "« Il dit “ceux qui étaient avant”. » Michel regarde le bord usé du rocher. « Il était là avant moi. Je ne lui ai "
		  "jamais demandé qui il y avait avant lui. »"),
		 ("trone", "« Le siège est occupé ? »", None,
		  "« Oui. » Il a répondu comme on répond à l'appel. « Je n'entre pas. Je garde. »"),
		 ("loi", loi, None,
		  "« Je n'ai pas à le savoir. » Un temps. « On ne me l'avait jamais demandé non plus. »")])
	return [gabriel, raphael, uriel, michel]


def michel_contumace():
	doc = pnj_doc(MICHEL_CONTUMACE, "Michel", "ange", "Michel, devant la porte de la cité : le jugement par contumace.",
		PORTRAITS[MICHEL_CONTUMACE], {
			"accueil": noeud(
				"L'épée est déjà tirée. « Le tribunal a siégé sans vous. » Il récite, le regard un peu à côté du vôtre. "
				"« Jugement par contumace. À chaque montée, je serai là. » Plus bas : « Je l'avais dit. »",
				choix("combattre", "« Écartez-vous, Michel. »", condition={"acces_ouvrable": True},
					  action={"service": "acces", "op": "passer"}),
				choix("sens", "« Vous croyez encore à cette sentence ? »", "sens"),
				choix("fin", "(Reculer vers le banc de Pierre.)", "fin")),
			"sens": noeud("« Je n'ai pas à y croire. » Il change sa prise sur la garde. « Vous m'avez rendu un sceau. Il est "
						  "encore dans ma main. Personne n'est venu me le reprendre. »", ok()),
			"ouvre": noeud("Pierre a fermé son livre et tiré son banc contre le mur. Il a l'habitude, maintenant.",
						   choix("arme", "Lever votre arme.", "fin")),
			"refus": noeud("Il s'écarte d'un pas. « Passez. Cette fois. »", choix("fin", "(Passer.)", "fin")),
		}, vocation="monstre",
		services={"acces": {"lieu": SALLE_CONTUMACE, "noeuds": {"ouvre": "ouvre", "refus": "refus"}}})
	return doc


def les_salles():
	tags = ["donjon", "paradis"]
	salles = [H.salle("gabriel", "Gabriel, sur le parvis", tags + ["ciel"]),
			  H.salle("raphael", "Raphaël, devant la balance", tags),
			  H.salle("uriel", "Uriel, dans la galerie", tags + ["feu"]),
			  H.salle("michel", "Michel, au bord du vide", tags + ["ciel"])]
	donjons = [H.donjon("gabriel", "Le parvis de Gabriel", "Le tribunal céleste : là où l'on reçoit."),
			   H.donjon("raphael", "La balance de Raphaël", "Le tribunal céleste : là où l'on pèse."),
			   H.donjon("uriel", "Les registres d'Uriel", "Le tribunal céleste : là où l'on inscrit."),
			   H.donjon("michel", "L'envoi de Michel", "Le tribunal céleste : là où l'on envoie.")]
	for d in donjons:  # musique : celle de H.donjon est une cave
		d.pop("musique", None)
		d.pop("musique_volume", None)
	contumace = {"_id": SALLE_CONTUMACE, "type": "lieu", "label": "Michel, devant la porte", "image": image_de(SALLE_CONTUMACE),
				 "categorie": "battle_map", "dimensions": {"x": H.L_CARTE, "y": H.H_CARTE}, "cells": _grille(_CONTUMACE)(),
				 "tags": tags + ["ciel"],
				 "acces": {"gardien": MICHEL_CONTUMACE, "cycle": 1, "refus": "Michel s'est écarté.",
						   "conditions": [apres(Q_REFUSER), CONTUMACE]}}
	compo = {"espece:michel": 1, "espece:ange_de_la_justice": 2}
	d_contumace = {"_id": "donjon:combat_de_la_contumace", "type": "donjon", "nom": "Le jugement par contumace",
				   "description": "Michel barre la porte de la cité céleste à qui a refusé la sentence.", "portail": PORTE,
				   "niveau_min": 6, "niveau_max": 6,
				   "battle_maps": [{"lieu": SALLE_CONTUMACE, "especes": list(compo), "composition": compo,
									"niveau_min": 6, "niveau_max": 6}]}
	return salles + donjons + [contumace, d_contumace]


# ---------------------------------------------------------------------------------------------
# Le sommet : Métatron, le choix
# ---------------------------------------------------------------------------------------------

# Ce que Métatron lit, selon la raison du départ. ⚠️ Aucun ordre ne nomme l'aventurier (Auteur, 22/12).
ORDRES = {
	"pillage": "« “Que le feu prenne au sud de la rivière, à la saison des foins. Qu'on ne cherche pas la main.” » Vous "
			   "connaissez cette rivière. Vous attendez la suite, votre nom, celui des vôtres. Il n'y a pas de suite. L'ordre "
			   "dit une rive et une saison.",
	"famine": "« “Que la terre se taise, de la colline au gué, le temps de trois semailles.” » Vous connaissez ce gué. Vous "
			  "attendez la suite, votre nom, celui des vôtres. Il n'y a pas de suite. L'ordre dit une colline et un gué.",
	"exil": "« “Que l'un parte, pour que les autres restent.” » Vous attendez le nom. « L'un », répète-t-il, parce que vous "
			"n'avez rien dit. « C'est ainsi que c'est gravé. » L'un. N'importe lequel.",
	"secret": "« “Qu'une chose soit tue en ce lieu.” » Vous attendez laquelle. Vous attendez qu'il le dise, devant ce trône, à "
			  "voix haute. Il a fini. L'ordre ne dit ni la chose, ni le lieu, ni la bouche.",
	None: "« “Que la route soit prise.” » Vous attendez par qui, et pourquoi. « Ce n'est pas gravé », dit-il. Une route, et "
		  "quelqu'un dessus. C'est tout.",
}


def metatron():
	reconnu = [("vestiges", Q_VESTIGES, "« Ces sons… J'en ai vu les signes. Dans un ossuaire, sur une arche. »"),
			   ("jumieges", Q_JUMIEGES, "« Ces sons… J'en ai vu les signes, à Jumièges. »")]
	lire = "« Lisez ce qui me concerne. »"
	noeuds = {
		"accueil": noeud(
			"Il a le visage tourné vers le trône, et plus d'ailes que l'œil n'en compte. Sur chacune, des lignes gravées "
			"luisent et s'éteignent à mesure qu'il les lit. La voix ne s'arrête qu'au bout de la phrase. « Vous venez d'en "
			"bas. Vous venez me demander si c'est moi. »",
			*[choix(f"lire_{r or 'aucune'}", lire, f"ordre_{r or 'aucune'}", condition={"intro_raison": r}) for r in RAISONS],
			choix("trone", "« Il n'y a personne sur ce trône. »", "trone"),
			choix("homme", "« On dit que vous fûtes un homme. »", "homme"),
			choix("echidna", "« À Mu, une mère accuse les dieux. »", "echidna", condition=apres(Q_PAROLE)),
			choix("sentence", "« On dit que vous avez une sentence pour l'issue du Cocyte. »", "sentence",
				  condition=dict(SANS_CHOIX)),
			choix("remettre", "Poser le sceau sur la première marche.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("apres_scelle", "« L'issue est fermée. Et maintenant ? »", "apres_scelle", condition=apres(Q_SCELLER)),
			choix("apres_refuse", "« J'ai rendu le sceau. »", "apres_refuse", condition=apres(Q_REFUSER)),
			choix("fin", "(Le laisser lire.)", "fin")),
		"questions": noeud(
			"La lumière des lignes court sur ses ailes, puis revient au début.",
			choix("qui", "« Qui a formulé cet ordre ? »", "qui"),
			choix("a_qui", "« À qui fut-il donné ? »", "a_qui"),
			choix("vaut", "« Comment savez-vous qu'il vaut encore ? »", "vaut"),
			choix("cesser", "« Et si vous cessiez de lire ? »", "cesser"),
			choix("moi", "« Est-ce moi que cet ordre désigne ? »", "moi"),
			*[choix(f"signes_{s}", lab, "signes", condition=apres(q)) for s, q, lab in reconnu],
			choix("sentence", "« Et l'issue du Cocyte ? »", "sentence", condition=dict(SANS_CHOIX)),
			ok()),
		"qui": noeud("« Je ne l'ai pas écrit. Je le dis. »", choix("qui_sait", "« Alors qui ? »", "qui_sait"), ok("questions")),
		"qui_sait": noeud("Il se tourne vers le trône, longtemps. « La loi le permet », dit-il. Ce n'était pas la question.",
						  choix("couteau", "« Quelqu'un, ailleurs ? »", "couteau"), ok("questions")),
		# Vers Yggdrasil (Auteur, 22/12 ; docs/plan_yggdrasil.md § 2) : un ouï-dire, ni Nornes ni Odin nommés.
		"couteau": noeud("« Mes lignes ne changent pas. » Il écoute. « Ailleurs, peut-être, on entend encore le couteau. Je ne "
						 "l'entends pas d'ici. »", ok("questions")),
		"a_qui": noeud("« À moi. » Une ligne s'éteint sur l'aile la plus basse. « À celui qui se tenait ici. » Il ne reprend pas "
					   "la première réponse.", ok("questions")),
		"vaut": noeud("« Je sais ce qui est gravé. Je crois que cela vaut encore. »",
					  choix("depuis", "« Depuis quand n'avez-vous rien reçu ? »", "depuis"), ok("questions")),
		"depuis": noeud("La voix s'arrête. Dans toute la cité, le silence tombe d'un coup, et quelque part une plume cesse de "
						"gratter. Puis il reprend sa lecture, à la ligne où il en était. Il n'a pas répondu.", ok("questions")),
		"cesser": noeud("« Alors on ne les entendrait plus. » Il considère l'idée. « Ils seraient toujours gravés. » Il la "
						"considère encore. « Je ne sais pas si cela suffit. »", ok("questions")),
		"moi": noeud("« Voulez-vous que je dise oui ? » Il attend vraiment la réponse. « Beaucoup le veulent. Il est plus facile de "
					 "marcher avec un doigt pointé sur soi. »", ok("questions")),
		"signes": noeud("« On les a donc gravés aussi en bas. » Pour la première fois, il quitte le trône des yeux. « Je n'ai lu cela "
						"nulle part. » Vous attendez qu'il vous dise ce que signifient les autres. Il ne le demande pas ; il n'a "
						"peut-être pas compris que vous ne saviez pas lire.", ok("questions")),
		"trone": noeud(
			"« Il est là. Lui n'y est pas. » Il le dit sans baisser la voix, et dehors, dans l'escalier, une armure remue. « Eux vous "
			"diront le contraire. Je me tiens plus près. »",
			choix("vu", "« L'avez-vous vu ? »", "vu"), ok()),
		"vu": noeud("« Oui. » Les lignes pâlissent toutes ensemble. « C'est une chose que je sais. Quand, je ne le lis nulle part. »",
					ok()),
		"homme": noeud("« Ce n'est pas gravé. » Il l'a dit exactement comme le reste. Mais une de ses mains s'est refermée, le pouce "
					   "dans la paume, comme on tient un outil qui n'y est plus.", ok()),
		"echidna": noeud("« Elle a raison d'accuser. » Il cherche une ligne, ne la trouve pas. « Elle se trompe peut-être d'accusé. "
						 "Moi aussi, si j'accusais. »", ok()),
		"sentence": noeud(
			"« “Que nulle issue ne demeure où l'on a enfermé.” » La ligne brille plus que les autres. « Il en demeure une. Celui qui "
			"est en bas y fait passer les vivants. Elle doit être scellée. » Un disque de pierre pâle repose sur la marche, à "
			"vos pieds. Il n'y était pas. « Je lis. Je ne scelle pas. Il faut une main d'en bas. »",
			choix("prendre", "Ramasser le sceau.", condition=dict(SANS_CHOIX, don_recu=False), action={"service": "don"}),
			choix("sceller", "« Je scelle l'issue. »", "propose",
				  condition=dict(H.libre_de_l_autre(Q_REFUSER), apport_offert=True)),
			choix("refuser", "« Et si je refuse ? »", "refuser"),
			ok()),
		"donne": noeud(
			"Le sceau est froid, puis tiède, puis de la chaleur exacte de votre main. « Posez-le ici, et ce sera fait. Rendez-le à "
			"Michel, et ce ne le sera pas. » Il reprend sa lecture. « Ce que vous ferez sera gravé. Une fois. »",
			choix("suite", "(Peser le sceau dans sa main.)", "sentence"),
			choix("fin", "(S'éloigner pour réfléchir.)", "fin")),
		"trop_lourd": noeud("« Vous ne pouvez rien porter de plus. Le sceau attendra. »", ok()),
		"refuser": noeud("« Alors la sentence n'aura pas été exécutée. » Il ne menace pas. « Je lirai cela aussi. Michel est à côté "
						 "de vous : c'est à lui qu'on rend ce qu'on ne veut pas faire. »", ok("sentence")),
		"propose": noeud(
			"« Vous croyez donc que l'ordre vaut encore. » On jurerait une question. « Une fois le sceau posé, l'issue n'existera "
			"plus pour vous. Vous ne reviendrez pas là-dessus. »",
			accepter("« Je le crois. »"),
			choix("plus_tard", "« Laissez-moi réfléchir. »", "sentence")),
		"accepte": noeud(
			"Il a cessé de lire pour vous laisser faire. C'est un très grand silence.",
			choix("poser", "Poser le sceau sur la première marche.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("attendre", "(Garder encore le sceau.)", "fin")),
		"partiel": noeud("« Ce n'est pas le sceau. »", ok()),
		"remis": noeud(
			"La pierre touche la pierre. Très loin, très bas, vous entendez la glace se refermer, d'un seul coup de gorge. Sur "
			"l'aile de Métatron, la ligne s'éteint. Il la cherche un instant, comme on tâte une dent tombée. « C'est fait », "
			"dit-il. Puis, un peu plus bas que d'habitude : « Je croyais que j'entendrais quelque chose. »",
			choix("fin", "(Redescendre.)", "fin")),
		"apres_scelle": noeud("« Maintenant je lis la ligne suivante. » Il la lit. Elle parle d'une montagne que vous ne connaissez "
							  "pas. L'emplacement de la vôtre est lisse.", ok()),
		"apres_refuse": noeud("« J'ai lu votre refus. Il s'est gravé tout seul. » Il montre, au bord d'une aile, une ligne plus "
							  "claire que les autres. « C'est la première neuve depuis… » Il n'achève pas. Il a l'air de la "
							  "trouver belle.", ok()),
	}
	for r, texte in ORDRES.items():
		noeuds[f"ordre_{r or 'aucune'}"] = noeud(
			"Il lit d'abord dans une langue de pierre et de gorge, toute en angles. Puis il recommence dans la vôtre. " + texte,
			choix("vous", "« C'est vous qui l'avez écrit. »", "qui"),
			choix("questions", "« J'ai des questions. »", "questions"), ok())
	return pnj_doc(METATRON, "Métatron", "ange",
		"La Voix. Il lit les ordres gravés, au pied d'un trône où il n'a vu personne depuis des éons. On ne le combat pas.",
		PORTRAITS[METATRON], noeuds, vocation="lettre",
		services={"don": don(SCEAU, "donne", "trop_lourd"),
				  "apport": {"offre": offre(Q_SCELLER, "Sceller l'issue du Cocyte",
					  "Métatron a lu la sentence : l'issue du Cocyte doit être scellée, et il faut une main d'en bas. Posez le "
					  "sceau sur la marche du trône. Ce choix est définitif ; on peut encore rendre le sceau à Michel.",
					  SCEAU, 0), "noeuds": NOEUDS_APPORT}})


def michel_trone():
	return pnj_doc(MICHEL_TRONE, "Michel", "ange", "Michel, dans la salle du trône : il exécute, ou il attend.",
		PORTRAITS[MICHEL_TRONE], {
			"accueil": noeud(
				"Michel est entré derrière vous, à distance, et s'est arrêté au bord du dallage. Il regarde le mur, le sol, la voûte. Il ne "
				"regarde pas le trône.",
				choix("offre", "« Je ne scellerai pas cette issue. »", "propose",
					  condition=dict(H.libre_de_l_autre(Q_SCELLER), apport_offert=True)),
				choix("rappel", "« Le sceau… »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
				choix("remettre", "Lui rendre le sceau.", condition={"apport_possible": True, **pendant(Q_REFUSER)},
					  action={"service": "apport", "op": "remettre"}),
				choix("siege", "« Vous disiez que le siège était occupé. »", "siege"),
				choix("scelle", "« L'issue est fermée. »", "scelle", condition=apres(Q_SCELLER)),
				choix("fin", "(Le laisser à son mur.)", "fin")),
			"siege": noeud("« Il l'est. » Il ne tourne toujours pas la tête. « Je n'ai pas dit que j'avais regardé. »", ok()),
			"propose": noeud(
				"« C'est une sentence. On ne la refuse pas : on la subit. » Il tend pourtant la main, à demi. « Si vous me rendez "
				"ce sceau, elle retombera sur vous. Jugement par contumace. Je me tiendrai à la porte, à chacune de vos montées. »",
				accepter("« Tenez-vous-y. »"),
				choix("plus_tard", "« Pas encore. »", "accueil")),
			"accepte": noeud(
				"« Il me faut le sceau. » Sa main est restée ouverte.",
				choix("rendre", "Déposer le sceau dans sa main.", condition={"apport_possible": True},
					  action={"service": "apport", "op": "remettre"}),
				choix("attendre", "(Retirer votre main.)", "fin")),
			"rappel": noeud("« Le sceau est sur la marche. Demandez-le à la Voix. »", ok()),
			"partiel": noeud("« Ce n'est pas le sceau. »", ok()),
			"remis": noeud(
				"Ses doigts se referment. Rien ne tonne. La voix de Métatron n'a pas trébuché. « Alors je vous attendrai à la porte », "
				"dit Michel. Il salue, comme on salue quelqu'un de son rang. En sortant, il passe devant le trône, et cette fois il "
				"regarde.", choix("fin", "(Redescendre.)", "fin")),
			"scelle": noeud("« Je l'ai entendue. » Il frotte la rayure de son épaule. « Il n'avait que cela, vous savez. Une porte à "
							"ouvrir pour les autres. »", ok()),
		}, vocation="garde",
		services={"apport": {"offre": offre(Q_REFUSER, "Refuser la sentence",
			"Vous refusez de sceller l'issue du Cocyte. Rendez le sceau à Michel, dans la salle du trône. Ce choix est "
			"définitif : jugement par contumace, et Michel barrera la porte de la cité à chaque montée.", SCEAU, 0),
			"noeuds": NOEUDS_APPORT}})


# ---------------------------------------------------------------------------------------------
# Le retour : Aélis
# ---------------------------------------------------------------------------------------------

def aelis():
	q = Q_SOMMET
	return pnj_doc(AELIS_ROME, "Aélis de Montfaucon", "humain",
		"Aélis de Montfaucon, architecte, au Château Saint-Ange : elle attend un récit, et ne descendra pas.",
		PORTRAITS[AELIS_ROME], {
			"accueil": noeud(
				"Aélis est assise sur sa caisse d'instruments, fermée. « On m'interdit de mesurer. On m'interdit même de demander "
				"pourquoi. » Elle vous fait une place. « Vous arrivez bien. »",
				choix("avant", "« Vous ne descendrez pas ? »", "avant",
					  condition={"quete_reussie": [{"id": Q_JEUX, "attendu": False}, {"id": Q_MAROZIA, "attendu": False}]}),
				*[choix(f"offre_{s}", "« On m'ouvre la porte. »", "propose", condition=dict(apres(qe), apport_offert=True))
				  for s, qe in (("jeux", Q_JEUX), ("marozia", Q_MAROZIA))],
				choix("rappel", "« Vous m'attendez toujours ? »", "rappel",
					  condition={"apport_en_cours": True, "apport_possible": False}),
				choix("remettre", "Lui donner le feuillet blanc, et raconter.", condition={"apport_possible": True},
					  action={"service": "apport", "op": "remettre"}),
				choix("arbre", "« Il y avait un arbre mort, sur le mur rouge. »", "arbre", condition=apres(q)),
				choix("apres", "« Où irez-vous ? »", "apres", condition=apres(q)),
				choix("fin", "(La laisser à sa caisse.)", "fin")),
			"avant": noeud(
				"« Une porte que personne n'a bâtie, deux fois. L'une sous un volcan, l'autre sous une église. Je donnerais dix ans "
				"pour les comparer. » Elle tapote la caisse. « Mais non. Il faut que quelqu'un reste dehors, et sache ce qui manque "
				"au retour. »", ok()),
			"propose": noeud(
				"Elle vous regarde un moment. « À l'Hekla, je vous ai demandé un objet. Je voulais mesurer. » Elle secoue la tête. "
				"« Cette fois, rapportez ce que vous voulez. Ce que je veux, c'est le récit. Tout, jusqu'à celui qui parle en "
				"haut. » Puis, plus vite : « Et vous. Rapportez-vous, vous. »",
				accepter("« Je reviendrai vous le dire. »"),
				choix("plus_tard", "« Pas encore. »", "fin")),
			"accepte": noeud(
				"« Les gens qui remontent de là se taisent tous au même endroit. J'ai lu trois témoignages. » Elle trace un trait "
				"dans la poussière de la caisse. « J'écouterai les silences aussi. »", choix("fin", "(Se lever.)", "fin")),
			"rappel": noeud("« Je n'ai pas bougé. Le sergent Othon commence à me compter dans l'inventaire. »", ok()),
			"partiel": noeud("« Ce n'est pas de là-bas. »", ok()),
			"remis": noeud(
				"Elle prend le feuillet, le retourne, le lève vers l'arche. Rien. Vous racontez. Le banc du portier, le livre, les "
				"files d'ombres. Celui qui recoud, celui qui lit à sa main. La voix. Elle écrit vite. Vous en venez à la porte "
				"d'ici, à ce que l'ordre en fait, et la chaleur vous prend à la gorge, d'un coup, comme une main. Plus un mot ne "
				"passe.\n\nSa plume est restée levée. Elle regarde votre cou, la rougeur qui monte, qui redescend. Elle ne pose pas la "
				"question. Elle trace seulement un trait sur la page, et note l'endroit.",
				choix("scelle", "« J'ai fermé une porte. »", "dit_scelle", condition=apres(Q_SCELLER)),
				choix("refuse", "« J'ai refusé de fermer une porte. »", "dit_refuse", condition=apres(Q_REFUSER))),
			"dit_scelle": noeud(
				"« L'issue. Celle par laquelle s'ouvrait le retour. » Elle cherche ses mots. « Elle était à lui, ou à vous ? » Elle n'écrit pas votre réponse. « Et la voix, "
				"là-haut. C'était elle ? Celle qui… » Vous dites qu'elle lisait. Elle pose sa plume. « Seulement cela ? »",
				choix("lisait", "« Elle ne savait pas qui avait écrit. »", "lisait")),
			"dit_refuse": noeud(
				"« Refusé. » Un sourire lui échappe, vite rattrapé. « À eux. » Elle regarde la porte de la salle, comme si quelqu'un "
				"pouvait en sortir. « Et la voix, là-haut. C'était elle ? Celle qui… » Vous dites qu'elle lisait. Elle pose sa plume. "
				"« Seulement cela ? »",
				choix("lisait", "« Elle ne savait pas qui avait écrit. »", "lisait")),
			"lisait": noeud(
				"Elle reste longtemps sans rien dire. « Un registre en bas. Un livre à la porte. Des ordres gravés en haut. » Elle "
				"aligne trois cailloux sur la caisse. « On dit qu'à Babylone, il y avait une tablette. » Un quatrième, un peu à "
				"l'écart. « Ou c'est la même chose quatre fois, ou ce sont quatre personnes qui se copient. » Elle vous rend le "
				"feuillet blanc, puis se ravise, et le garde.",
				choix("nord", "« Et ailleurs ? Quelqu'un écrit ? »", "nord"),
				choix("fin", "(Rester près d'elle un moment.)", "fin")),
			"arbre": noeud(
				"Elle cherche dans son carnet, loin en arrière. « Le relevé de Mu. Quatre demeures. » Son doigt s'arrête. « “Un arbre du "
				"nord.” » Elle lève les yeux. « Mort, dites-vous. Le relevé ne dit pas mort. »", ok()),
			"apres": noeud(
				"« À Lutècia, mettre au propre. Puis vers le nord, dès que les cols le permettront. » Elle ouvre enfin sa caisse, et y "
				"couche le feuillet blanc entre deux compas. « Vous avez toussé, cette nuit ? » Elle n'attend pas la réponse. « Moi, "
				"à votre place, je n'en parlerais à personne. Même pas à moi. »",
				choix("nord", "« Pourquoi le nord ? »", "nord"), ok()),
			# Vers Yggdrasil (Auteur, 22/12 ; docs/plan_yggdrasil.md § 2) : la question rejoint la destination.
			"nord": noeud(
				"« Dans le Nord, on ne dit pas que c'est écrit. On dit que ça s'écrit. Trois femmes, au pied d'un arbre, avec un "
				"couteau. » Elle retrouve la quatrième ligne du relevé de Mu, et regarde le mot. « Demeure ». « Votre voix lit. Et si, "
				"là-haut, quelqu'un gravait encore ? » Elle note un nom de cité dans la marge, et vous le montre : Uppsala.",
				ok()),
		}, vocation="lettre",
		services={"apport": {"offre": offre(q, "La porte de Saint-Pierre",
			"Sous la basilique, une porte mène à la cité céleste, là où l'on prononce ce que la prison de l'Hekla applique. "
			"Montez jusqu'à la Voix, demandez-lui qui a écrit, et revenez le raconter à Aélis de Montfaucon, au Château "
			"Saint-Ange. Au retour, saint Pierre vous donnera de quoi prouver votre passage.", PAGE_BLANCHE, 1600),
			"noeuds": NOEUDS_APPORT}})


# ---------------------------------------------------------------------------------------------
# Objets
# ---------------------------------------------------------------------------------------------

def objets():
	return [
		item(CACHET, "Cachet aux clés", "Un disque de plomb frappé de deux clés croisées et d'un numéro. Le grand maître des "
			 "Templiers convoque qui le porte au Château Saint-Ange, à Rome.", icon="🗝️"),
		item(PALME, "Palme du Colisée", "Une palme tressée, encore pleine de sable. Le Sénat de Rome a levé la main pour qui "
			 "la porte.", icon="🌿"),
		item(TABLETTE, "Tablette de Marozia", "Une tablette de cire. Trois lignes, et l'empreinte d'un anneau : la voix d'une "
			 "senatrix engagée par écrit.", icon="📋"),
		item(FEUILLET_POETE, "Dernier feuillet du poète", "Le poète florentin au sommet de sa montagne. Il écrit qu'il a vu, "
			 "puis que les mots lui manquent. Le bord du papier est roussi."),
		item(DEPOSITION, "Déposition de la gardienne des oies", "« Elles n'ont pas crié. Elles se sont couchées. » De la main "
			 "appliquée de Junia, gardienne des oies du Capitole."),
		item(SCEAU, "Sceau de l'issue", "Un disque de pierre pâle, toujours à la chaleur exacte de la main qui le tient. Posé "
			 "sur la marche du trône, il ferme ; rendu à Michel, il accuse.", icon="⚪", poids=0.5, categorie="composant"),
		item(PAGE_BLANCHE, "Feuillet blanc du livre des noms", "Un feuillet détaché du livre de saint Pierre, blanc des deux "
			 "côtés. L'encre n'y prend pas."),
	]


# ---------------------------------------------------------------------------------------------
# Influence à Rome : Marozia (Albéric) et Pétronille (Fabia)
# ---------------------------------------------------------------------------------------------

def _perd(pid, impacts):
	return {"personnalite": pid, "impacts": impacts}


PERSONNALITES = (
	(MAROZIA, "Sénat de Rome", ANTICHAMBRE, ALBERIC,
	 "« La senatrix a-t-elle une affaire à confier ? »",
	 "Il ouvre un tiroir, le referme, en ouvre un autre. « Elle n'a jamais d'affaires. Elle a des curiosités. » Il choisit une "
	 "tablette. « Celles-ci ne figurent sur aucun registre du Sénat. »",
	 [IL.offre("compter_les_oies", "Compter les oies",
			   "Le Sénat paie le grain de quarante oies au Capitole. Marozia n'en a jamais compté autant depuis sa litière. Allez "
			   "voir, comptez, et revenez.", "inconnu", IL.visite(CAPITOLE), {"confiance": "+"}, {"xp": 160, "cuivre": 500}),
	  IL.offre("une_odeur_de_banquet", "Une odeur de banquet",
			   "Marozia reçoit trois familles qui se détestent. Elle les veut distraites. Trois huiles parfumées, et que "
			   "chacune ait un parfum à critiquer.", "inconnu", IL.collect("item:Huile_parfumee", 3), {"dette": "+"},
			   {"xp": 180, "cuivre": 700}),
	  IL.offre("qui_descend", "Qui descend",
			   "Combien de Templiers à la relève de midi, sous le dais de la basilique ? La senatrix ne demande pas pourquoi "
			   "ils sont là. Elle demande combien.", "connu", IL.visite(BASILIQUE), {"dependance": "++"},
			   {"xp": 320, "cuivre": 1000}, perdant=_perd(PETRONILLE, {"confiance": "-"}))],
	 None,
	 [([Q_MAROZIA], {"confiance": "+", "dette": "+"}), ([Q_JEUX], {"respect": "+"}), ([Q_PAROLE], {"interet": "+"}),
	  ([Q_RUSE], {"respect": "+"}), ([Q_CHASSE], {"crainte": "+"}), ([Q_REFUSER], {"interet": "+"})]),
	(PETRONILLE, "Garde de la porte de Saint-Pierre", GROTTE, FABIA,
	 "« La doyenne Pétronille a-t-elle besoin de quelqu'un ? »",
	 "Fabia essuie ses doigts noirs sur son manteau. « Elle dira que non. » Elle réfléchit. « Elle dira que non, et puis elle "
	 "dira quoi. Attendez que je me rappelle le quoi. »",
	 [IL.offre("lumieres_pour_la_veille", "Des lumières pour la veille",
			   "En bas, on veille à la bougie : l'huile fume, et la fumée noircit les traces. Il en faudrait quatre, de "
			   "veille, avant la fin de la semaine.", "inconnu", IL.collect("item:Bougie_de_veille", 4), {"confiance": "+"},
			   {"xp": 160, "cuivre": 500}),
	  IL.offre("ce_qui_tisse_hors_les_murs", "Ce qui tisse hors les murs",
			   "Des galeries de la nécropole débouchent dans le maquis, hors les murs. Des araignées s'y installent. Pétronille "
			   "n'aime pas qu'on lui bouche ses issues, ni qu'on les lui ouvre.", "inconnu", IL.kill("espece:araignee", 5),
			   {"respect": "+"}, {"xp": 200, "cuivre": 600}),
	  IL.offre("les_bancs_de_marbre", "Les bancs de marbre",
			   "Qui attend chez Marozia, ces jours-ci ? La doyenne voudrait savoir si l'un de ses gardes a appris à s'asseoir "
			   "sur du marbre.", "connu", IL.visite(ANTICHAMBRE), {"dependance": "++"}, {"xp": 320, "cuivre": 1000},
			   perdant=_perd(MAROZIA, {"interet": "-"}))],
	 {"confiance": "-"},
	 [([Q_LOUVE], {"confiance": "+"}), ([Q_SCELLER], {"confiance": "+"}), ([Q_REFUSER], {"interet": "-"})]),
)


def poser_influence(docs):
	par = {d["_id"]: d for d in docs}
	for pid, siege, antichambre, interm, replique, reponse, offres_, depart, souvenirs in PERSONNALITES:
		bloc = {"siege": siege, "cite": ROME, "antichambre": antichambre, "intermediaire": interm, "offres": list(offres_)}
		if depart:
			bloc["opinions_depart"] = dict(depart)
		bloc["souvenirs"] = [{"conditions": [{"quete_reussie": q} for q in qs], "impacts": dict(i)} for qs, i in souvenirs]
		par[pid]["influence"] = bloc
		avec = IL.pnj_avec_antichambre(par[interm], pid, replique, reponse)
		par[interm].clear()
		par[interm].update(avec)
	return docs


# ---------------------------------------------------------------------------------------------
# Liaisons
# ---------------------------------------------------------------------------------------------

# Repère de chaque monument sur la carte de Rome ; la porte se pose sur la case praticable la plus proche, reliée aux
# portes de la cité, à l'écart des portes déjà là. Première pose seulement (`garder_portes_de_la_base`).
REPERES_ROME = (
	(SAINT_ANGE, (23, 17)), (BASILIQUE, (17, 17)), (PANTHEON, (51, 22)), (COLISEE, (62, 26)),
	(CAPITOLE, (51, 31)), (BIBLIOTHEQUE, (57, 28)), (ANTICHAMBRE, (66, 36)), (SAINTE_SOPHIE, (17, 23)),
)
ENTREE_ROME = (32, 6)
BOUTONS_ROME = {
	SAINT_ANGE: ("Entrer au Château Saint-Ange", "Sortir dans Rome"),
	BASILIQUE: ("Entrer à la basilique Saint-Pierre", "Sortir dans Rome"),
	PANTHEON: ("Entrer au Panthéon", "Sortir dans Rome"),
	COLISEE: ("Entrer au Colisée", "Sortir dans Rome"),
	CAPITOLE: ("Descendre à la porte du Capitole", "Remonter dans Rome"),
	BIBLIOTHEQUE: ("Entrer à la bibliothèque du Sénat", "Sortir dans Rome"),
	ANTICHAMBRE: ("Entrer dans l'antichambre de Marozia", "Sortir dans Rome"),
	SAINTE_SOPHIE: ("L'arche vers Sainte-Sophie", "L'arche vers Rome"),
}


def cases_de_rome(par_id):
	"""{lieu: case} — chaque porte à deux cases au moins de toute autre, sur le sol relié aux portes de la cité."""
	cells = par_id[ROME]["cells"]
	haut, large = len(cells), len(cells[0])
	reliees, file_ = {ENTREE_ROME}, deque([ENTREE_ROME])
	while file_:
		x, y = file_.popleft()
		for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
			if 0 <= b < haut and 0 <= a < large and cells[b][a] == 1 and (a, b) not in reliees:
				reliees.add((a, b))
				file_.append((a, b))
	propres = {i for i, _r in REPERES_ROME}
	prises = [tuple(n["pos"]) for d in par_id.values() if d.get("type") == "connection"
			  and not propres & {n.get("lieu") for n in d.get("nodes") or []}
			  for n in d["nodes"] if n.get("lieu") == ROME and n.get("pos")]
	prises += [tuple(c) for e in par_id[ROME].get("pnj") or [] for c in e.get("cases") or []]
	sortie = {}
	for lid, (x0, y0) in REPERES_ROME:
		libres = sorted(((x - x0) ** 2 + (y - y0) ** 2, x, y) for x, y in reliees
						if all(max(abs(x - a), abs(y - b)) > 1 for a, b in prises))
		_d, x, y = libres[0]
		sortie[lid] = (x, y)
		prises.append((x, y))
	return sortie


def les_liens(par_id):
	pos, P = cases_de_rome(par_id), PORTES
	sortie = [lien(ROME, pos[i], *(BOUTONS_ROME[i][0], i, BOUTONS_ROME[i][1]),
				   type_="portail" if i == SAINTE_SOPHIE else "chemin") for i, _r in REPERES_ROME]
	return sortie + [
		lien(SAINT_ANGE, (0, 0), "L'arche vers Jérusalem", JERUSALEM, "L'arche vers Rome", type_="portail"),
		lien(PANTHEON, (0, 0), "L'arche vers Athènes", ATHENES, "L'arche vers Rome", type_="portail"),
		lien(SAINT_ANGE, (0, 0), "Monter à la salle d'audience", AUDIENCE, "Redescendre au mausolée"),
		lien(ANTICHAMBRE, (0, 0), "Entrer dans le cabinet de Marozia", CABINET, "Revenir à l'antichambre"),
		lien(BASILIQUE, (0, 0), "Descendre à la nécropole", NECROPOLE, "Remonter dans la basilique"),
		lien_de_la_grotte(),
		lien(NECROPOLE, (0, 0), "Passer le mur rouge", PORTE, "Remonter vers la nécropole"),
		lien(PORTE, (0, 0), "Franchir le seuil", PARVIS, "Revenir devant la porte", pos_b=P[PARVIS]["entree"]),
		lien(PARVIS, P[PARVIS]["sortie"], "Monter à la salle où l'on pèse", BALANCE, "Redescendre au parvis",
			 pos_b=P[BALANCE]["entree"]),
		lien(BALANCE, P[BALANCE]["sortie"], "Passer à la galerie des registres", REGISTRES, "Revenir à la balance",
			 pos_b=P[REGISTRES]["entree"]),
		lien(REGISTRES, P[REGISTRES]["sortie"], "Sortir vers les marches de l'envoi", ENVOI, "Revenir dans la galerie",
			 pos_b=P[ENVOI]["entree"]),
		lien(ENVOI, P[ENVOI]["sortie"], "Entrer dans la salle du trône", TRONE, "Ressortir au bord du vide"),
		# Raccourci du retour, à sens unique : l'escalier que prennent ceux qu'on renvoie.
		lien(PORTE, (0, 0), "Remonter l'escalier des renvoyés", TRONE, "Descendre l'escalier des renvoyés", bouton_a=False,
			 slug="salle_du_trone_celeste_to_porte_de_la_cite_celeste_retour"),
	] + issue()


# ---------------------------------------------------------------------------------------------
# Assemblage
# ---------------------------------------------------------------------------------------------

# Docs du dump relus et retouchés ; `LIEN_ISSUE` est reconstruit (il change de destination).
RELUS = (GIZURR, LUCIFER, COMMANDERIE_REYKJAVIK)
REQUIS = RELUS + (ROME, LUTECIA, LEVANT, BALKANS, ANATOLIE, COCYTE, SEUIL_HEKLA, LIEN_ISSUE, PEAUX, "item:Huile_parfumee",
				  "item:Bougie_de_veille", "espece:araignee", "espece:manticore", "espece:minotaure",
				  "espece:ange_de_la_justice", "espece:ange_de_la_connaissance")


def images_a_jour(docs):
	"""L'image provisoire que la base porte encore cède à la définitive dès qu'elle est au dépôt."""
	provisoires = {k: (p, d) for k, (d, p) in IMAGES.items() if d != p and _au_depot(d)}
	salles = {sid: eid for sid, eid, *_ in GARDIENS.values()}
	for doc in docs:
		p, d = provisoires.get(salles.get(doc["_id"], doc["_id"]), (None, None))
		for champ in ("image", "portrait"):
			if p and doc.get(champ) == p:
				doc[champ] = d
		if doc["_id"] in PORTRAITS_VARIANTES:
			doc["portraits"] = list(PORTRAITS_VARIANTES[doc["_id"]])
		for e in doc.get("pnj") or [] if doc.get("type") == "lieu" else []:
			p2, d2 = provisoires.get(e.get("character"), (None, None))
			if p2 and e.get("portrait") == p2:
				e["portrait"] = d2
	return docs


def generer(par_id, rangs_fn=None):
	manquants = [i for i in REQUIS if i not in par_id]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	# Gizurr : avant / après la descente jusqu'à Lucifer (source unique, dev/gen_dialogues_apres_lucifer.py).
	relus = [H.APRES_LUCIFER.adapter(gizurr(par_id[GIZURR])), lucifer(par_id[LUCIFER]), commanderie(par_id[COMMANDERIE_REYKJAVIK])]
	neufs = (les_lieux_de_rome() + les_sanctuaires() + les_lieux_du_paradis()
			 + [isleifr(), gregoire(), hilaire(), othon(), aelis(), spiculus(), cassia(), fabia(), junia(), alberic(),
				marozia(), petronille(), acca(), pierre(), metatron(), michel_trone(), michel_contumace()]
			 + les_archanges() + [enigme_familles(), enigme_mur()] + arene() + les_salles() + les_liens(par_id) + objets())
	poser_influence(neufs)
	# L'issue du Cocyte CHANGE de destination ici : la garde des portes ne la voit qu'une fois ce changement importé.
	redirigee = any(n["lieu"] == ISSUE for n in par_id[LIEN_ISSUE]["nodes"])
	portes = par_id if redirigee else {i: d for i, d in par_id.items() if i != LIEN_ISSUE}
	neufs = H.garder_grilles_de_la_base(
		H.garder_portes_de_la_base(H.garder_lieux_de_la_base(neufs, par_id), portes), par_id)
	return M.docs_monstres(par_id, rangs_fn) + _charger("gen_rome_credible").reporter(relus + images_a_jour(neufs), par_id)


def fautes_images(docs):
	"""Toute image citée est au dépôt, dans le dossier que le jeu lit. Un PNJ d'un AUTRE lot, posé dans un
	lieu relu ici, répond de son portrait devant son propre générateur."""
	fautes, propres = [], {d["_id"] for d in docs}
	for d in docs:
		attendus = []
		if d.get("type") == "lieu":
			attendus.append((d.get("image"), ("towns", "battle_maps", "maps")))
			attendus += [(e.get("portrait"), ("pnj",)) for e in d.get("pnj") or [] if e.get("character") in propres]
		elif d.get("type") == "pnj":
			attendus += [(p, ("pnj",)) for p in [d.get("portrait"), *(d.get("portraits") or [])]]
		elif d.get("type") == "espece":
			attendus.append((d.get("image"), ("monsters",)))
		for nom, dossiers in attendus:
			if not nom or not any(os.path.exists(os.path.join(RESSOURCES, x, nom)) for x in dossiers):
				fautes.append(f"{d['_id']} : image {nom} absente de {'/'.join(dossiers)}")
	return fautes


def controler(docs, par_id):
	monde = {**par_id, **{d["_id"]: d for d in docs}}
	return (V.controler(docs, par_id) + H.controler_portes(docs, par_id) + fautes_images(docs)
			+ IL.verifier(monde, [d for d in docs if d.get("influence")]))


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
	print(f"Images provisoires : {len(provisoires)} (dev/gen_images_paradis.py)")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
