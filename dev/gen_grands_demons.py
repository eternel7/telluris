#!/usr/bin/env python
# dev/gen_grands_demons.py
# Les grands démons de l'Enfer (Auteur, 22/12/2026) — conception : docs/plan_enfer_grands_demons.md.
#
#   Onze zones FACULTATIVES branchées sur les cartes de l'arc de l'Hekla (aucune ne barre la descente), chacune peuplée
#     de démons du bestiaire et tenue par un grand démon : on lui parle, on le défie si l'on veut.
#   Vaincu, il parle À TERRE (`acces_a_terre`), puis il est de retour à la visite suivante et s'en souvient.
#   Son objet (équipement de rang A) se donne UNE fois (`services.don.une_fois`) ; sa révélation vient à terre ou au
#     retour, selon le démon (`"quand"`).
#   Sept petits PNJ, dialogue seul ; six d'entre eux témoignent pour Aélis (« Les voix d'en bas », quatre sur six).
#   Le chœur renversé rejoint les ruines de Jumièges : le passage intermédiaire ne s'ouvre qu'à qui connaît déjà le
#     chœur — le secret de l'Hekla tient.
#
# Constructeurs, gardes et contrôles : ceux de dev/gen_quetes_de_l_hekla.py, chargé en instance PRIVÉE dont les globales
# sont remplacées (même montage que dev/gen_quetes_du_paradis.py). Bestiaire : dev/gen_monstres_grands_demons.py.
# Images : dev/gen_images_grands_demons.py. Grilles relevées sur les cartes définitives.
#
# ⚠️ UN SEUL FICHIER : jsons/grands_demons_a_importer.json, DELTA seul (CLAUDE.md § 18).
# Usage : python dev/gen_grands_demons.py [jsons/telluris-dump-….json]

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
import gen_images_grands_demons as IMAGES  # noqa: E402
import gen_monstres_grands_demons as M  # noqa: E402

V = H.V
choix, noeud, ajouter_choix, sans_rev, pnj_doc = V.choix, V.noeud, V.ajouter_choix, V.sans_rev, V.pnj_doc
apres, pendant, avant, lien = H.apres, H.pendant, H.avant, H.lien

SORTIE = os.path.join(RACINE, "jsons", "grands_demons_a_importer.json")
RESSOURCES = os.path.join(RACINE, "templates", "resources")

# ── Déjà en base ──
SEUIL, LUCIFER, AELIS = H.SEUIL, H.LUCIFER, H.AELIS_HEKLA
Q_DESCENTE = H.Q_DESCENTE
ABBAYE = "lieu:abbaye_de_jumieges"
ACHERON, CORNICHES, FANGE, ARENE, STYX = H.ACHERON, H.CORNICHES, H.FANGE, H.ARENE, H.PASSERELLES
PORTES_DITE, TOMBEAUX, FORET, DESERT = H.PORTES_DITE, H.TOMBEAUX, H.FORET, H.DESERT
POIX, PONTS, PUITS = H.POIX, H.PONTS, H.BORD_PUITS

# ── Zones neuves ──
CHAMBRES, CHARNIER = "lieu:chambres_du_vent", "lieu:charnier_aux_mouches"
COFFRES, EAUX = "lieu:salle_des_coffres", "lieu:basses_eaux_du_styx"
RUES, CHOEUR = "lieu:rues_de_dite", "lieu:choeur_renverse"
CAMP, LOGE = "lieu:camp_des_legions", "lieu:loge_des_destinees"
GALERIE, CLAIRIERE = "lieu:galerie_du_froid", "lieu:clairiere_des_musiciens"
CHANCELLERIE = "lieu:chancellerie_sans_lampes"
PORTAIL = "lieu:derriere_le_portail_de_jumieges"

# ── Quête et témoignage ──
Q_VOIX = "quete:les_voix_d_en_bas"
TEMOIGNAGE = "item:temoignage_d_en_bas"
TEMOIGNAGES_DEMANDES = 4                       # sur six témoins : deux de marge
AELIS_VOIX = "pnj:aelis_de_montfaucon_hekla_temoins"

# ── Petits PNJ ──
PAOLO, ULYSSE, FAUST = "pnj:paolo_et_francesca", "pnj:ulysse", "pnj:faust"
SISYPHE, ORPHEE, VERRINE = "pnj:sisyphe", "pnj:orphee", "pnj:verrine"
TEMOINS = (PAOLO, ULYSSE, FAUST, SISYPHE, ORPHEE, VERRINE)

# ---------------------------------------------------------------------------------------------
# Grilles (30 × 17) relevées sur les cartes. 0 = mur ou vide, 1 = sol (gravats compris), 5 = eau basse (combat seul).
# ---------------------------------------------------------------------------------------------
_CHAMBRES = """
000000000000000000000000000000
000000000000000000000000000000
000000000011100001110000000000
000000000111100001111000000000
000000000111111111111000000000
000111100111111111111001111000
001111110011111111111011111100
001111111111111111111111111000
001111111111111111111111111000
000111110011111111111011111100
000111100001111111110001111000
000000000001111111110000000000
000000000000111111100000000000
000000000000001100000000000000
000000000000001100000000000000
000000000000001100000000000000
000000000000001100000000000000"""
_CHARNIER = """
000000000000000000000000000000
000000000000000000000000000000
000001111111111111111110000000
000111111111111111111110000000
000111000000000000000000000000
000110000000000000000000000000
000110001101101101101101110000
000111111111111111111111111000
000111111111111111111111100000
000111111111111111111111111000
000110001101101101101101111000
000110000000000000000000000000
000110000000000000000000000000
000111111111111111111111000000
000001111111111111111110000000
000000000000000000000000000000
000000000000000000000000000000"""
_COFFRES = """
000000000000000000000000000000
000000000000000000000000000000
001111111111111111111111111100
001100000011000000111000001100
001111111111111111111111111100
001100000011000000111000001100
001100000011000000111000001100
001111111111111111111111111100
001111111111111111111111111100
001100000011000000111000001100
001100000011000000111000001100
001100000011000000111111111100
001111111111111111111100011100
001100000011000000111100000000
001111111111111111111111110000
000000000000000000000000000000
000000000000000000000000000000"""
_EAUX = """
011100000555555555500000000000
011110005555555555500000000000
011110055555555555500000000000
001111555555555555550005555500
000111555555555555555555555500
000111555115555555555555555500
000111555511155551155555555000
011111555551115555111555515000
011111555555551155555555155000
011111555555555555555551155000
011110000555555555555511555550
011110000555555555555555555550
011110000555555555555555555550
011111111111155555555555555500
011111111111111111115555555500
011111111111111111111555550000
011111000000111111111100000000"""
_RUES = """
000000100000001100000001000000
001100100000001100000001000000
001100111111111111111111000000
001100100000001100000001000000
001100100000001100000001000000
000100100000001100000001000000
000100100000101101100001000000
111111111111111111111111111111
111111111111110011111111111111
000000100000101101100001000000
000000100000111111000001000000
000000100000001100000001000000
000000100000001100000001000000
000000100000001100000001000000
000000100000001100000001000000
000000100000001100000001000000
000000100000001100000001000000"""
_CHOEUR = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000111000000001100000000111000
000111011100011111001110111000
000111011100111111001110111000
000111011100111111001110111000
000111011101111111101110111000
000111011100111111001110111000
000111011100111111001110111000
000111011100111111001110111000
000111011100111111001110111000
000111011111111111111110111000
000111111111111111111111111000
000000000000001100000000000000
000000000000001100000000000000"""
_CAMP = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
111100001101011011111111010000
111100000110111110000111100000
111100000111000010000111100000
111111111111111110000111111000
111100000111100010000111110000
111100000110011111111111100000
111100001100001111111011100000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000"""
_LOGE = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000100001000000000000
000000000000100001000000000000
000000000011100001110000000000
000000001111111111111100000000
000000011111111111111110000000
000000111111111111111111000000
000000001111111111111100000000
000000001111111111111100000000
000000000111111111111000000000
000000000011111111110000000000
000000000011011110110000000000
000000000000011110000000000000
000000000000011110000000000000
000000000000011110000000000000"""
_GALERIE = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000010010000000000000
000000000000011110000000000000
000001111110001100011111111000
011111111110111111001111111100
111111111111111111111111111111
111111111111111111111111111111
111111111111111111111111111111
000010111111111111111101111100
000001111111011110011111111100
000000000000001100000000000000
000000000000001100000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000"""
_CLAIRIERE = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000011110000000000000
000000000011111110000000000000
000000000011100011110000000000
000000000111100011111100000000
111111111111100011111110000000
111111111111111111100110000000
000000001111100011111110000000
000000000111100011111000000000
000000000111100011000000000000
000000000011111111100000000000
000000000000011111000000000000
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000"""
_CHANCELLERIE = """
000000000000000000000000000000
000000000000000000000000000000
000000000000000000000000000000
000111100000111111000111111000
000111111000110001000111111000
000000001000110111000101100000
000000001000111111000100100000
000011101111100011111100100000
000111111111100011111111111000
000000001100111111001100100000
000000001000111111000100000000
000000001100111111000110000000
000011111100111111000111111000
000011111000111111000111111000
000000000000001100000000000000
000000000000001100000000000000
000000000000001100000000000000"""


def _grille(texte):
	return lambda: H._principale([[int(c) for c in rang] for rang in texte.strip().split("\n")])


# ---------------------------------------------------------------------------------------------
# Les onze zones : carte, porte d'entrée, carte source (case), boutons, monstres, donjon
# ---------------------------------------------------------------------------------------------
# (zone, clé d'image, grille, entrée, carte source, case, bouton d'entrée, bouton de retour)
ZONES = (
	(CHAMBRES, "c_chambres", _CHAMBRES, (14, 16), CORNICHES, (21, 5), "Suivre les rires dans la roche",
	 "Ressortir dans le vent"),
	(CHARNIER, "c_charnier", _CHARNIER, (3, 8), FANGE, (18, 16), "Suivre les mouches", "Revenir dans la fange"),
	(COFFRES, "c_coffres", _COFFRES, (2, 8), ARENE, (22, 3), "Pousser la porte des coffres", "Revenir dans l'arène"),
	(EAUX, "c_basses_eaux", _EAUX, (2, 1), STYX, (28, 1), "Descendre vers les basses eaux", "Remonter aux passerelles"),
	(RUES, "c_rues", _RUES, (14, 16), PORTES_DITE, (28, 11), "S'enfoncer dans les rues", "Revenir aux portes de Dité"),
	(CHOEUR, "c_choeur", _CHOEUR, (14, 16), TOMBEAUX, (0, 8), "Descendre dans l'église renversée",
	 "Remonter au champ des tombeaux"),
	(CAMP, "c_camp", _CAMP, (0, 8), DESERT, (24, 0), "Marcher vers la palissade", "Revenir dans le désert"),
	(LOGE, "c_loge", _LOGE, (14, 16), PONTS, (9, 1), "Entrer dans la loge", "Revenir sur les ponts"),
	(GALERIE, "c_galerie", _GALERIE, (0, 8), PUITS, (29, 14), "Prendre la galerie du froid", "Revenir au bord du puits"),
	(CLAIRIERE, "c_clairiere", _CLAIRIERE, (0, 8), FORET, (27, 3), "Suivre la musique", "Revenir dans la forêt"),
	(CHANCELLERIE, "c_chancellerie", _CHANCELLERIE, (14, 16), POIX, (28, 4), "Descendre l'escalier sans lampes",
	 "Remonter à la fosse de poix"),
)


def _webp(nom):
	return nom.rsplit(".", 1)[0] + ".webp"


ESPACES = {z[0]: (_webp(IMAGES.CARTES[z[1]]), _grille(z[2]), None) for z in ZONES}

# (salle gardée, zone, PNJ, composition, grade min, grade max, cases du démon). Deux comparses, comme les gardiens de
# l'Hekla durcis ; grade 5 jusqu'à Dité, 6 au-delà. Léviathan (4x3) tient l'eau seul.
_E = "espece:"
GARDIENS = {
	"asmodee": ("lieu:combat_d_asmodee", CHAMBRES, "pnj:asmodee", {_E + "asmodee": 1, _E + "succube": 1, _E + "incube": 1},
				5, 5, [(13, 4), (14, 4), (15, 4), (16, 4), (14, 5), (15, 5)]),
	"belzebuth": ("lieu:combat_de_belzebuth", CHARNIER, "pnj:belzebuth", {_E + "belzebuth": 1, _E + "horreur": 2},
				  5, 5, [(22, 7), (22, 8), (22, 9), (23, 7), (23, 8), (23, 9)]),
	"mammon": ("lieu:combat_de_mammon", COFFRES, "pnj:mammon", {_E + "mammon": 1, _E + "mimique": 2}, 5, 5,
			   [(23, 11), (24, 11), (25, 11), (25, 12), (26, 12)]),
	"leviathan": ("lieu:combat_de_leviathan", EAUX, "pnj:leviathan", {_E + "leviathan": 1}, 5, 5,
				  [(5, 7), (5, 8), (5, 9), (10, 13), (11, 13), (12, 13)]),
	"astaroth": ("lieu:combat_d_astaroth", RUES, "pnj:astaroth", {_E + "astaroth": 1, _E + "demon_guerrier": 2}, 5, 5,
				 [(14, 7), (15, 7), (13, 8), (16, 8), (14, 9), (15, 9)]),
	"mephistopheles": ("lieu:combat_de_mephistopheles", CHOEUR, "pnj:mephistopheles",
					   {_E + "mephistopheles": 1, _E + "demon_mineur": 2}, 5, 5, [(14, 7), (15, 7), (14, 8), (15, 8)]),
	"abaddon": ("lieu:combat_d_abaddon", CAMP, "pnj:abaddon",
				{_E + "abaddon": 1, _E + "demon_majeur_de_la_destruction": 2}, 6, 6,
				[(21, 7), (21, 8), (21, 9), (22, 7), (22, 8), (22, 9)]),
	"belial": ("lieu:combat_de_belial", LOGE, "pnj:belial", {_E + "belial": 1, _E + "demon_majeur_de_la_destinee": 2},
			   6, 6, [(13, 6), (14, 6), (15, 6), (16, 6)]),
	"samael": ("lieu:combat_de_samael", GALERIE, "pnj:samael", {_E + "samael": 1, _E + "prince_demon": 1}, 6, 6,
			   [(13, 4), (14, 4), (15, 4), (16, 4), (14, 5), (15, 5)]),
	"paimon": ("lieu:combat_de_paimon", CLAIRIERE, "pnj:paimon", {_E + "paimon": 1, _E + "incube": 2}, 6, 6,
			   [(17, 7), (18, 7), (17, 8), (18, 8), (17, 9), (18, 9)]),
	"lucifugus": ("lieu:combat_de_lucifugus", CHANCELLERIE, "pnj:lucifugus", {_E + "lucifugus": 1, _E + "besien": 2},
				  6, 6, [(13, 6), (14, 6), (15, 6), (15, 5), (16, 5)]),
}
# Rencontres de chaque zone (événements de `zone:zone_danger_1`, comme au champ des tombeaux).
RENCONTRES = {
	CHAMBRES: ("succube", "incube"),
	CHARNIER: ("besien", "demon_servant", "horreur"),
	COFFRES: ("mimique", "demon_mineur"),
	EAUX: ("demon_guerrier", "phoque_demoniaque"),
	RUES: ("demon_guerrier", "rejeton_demoniaque"),
	CHOEUR: ("demon_mineur",),
	CAMP: ("monture_demoniaque", "demon_majeur_de_la_destruction"),
	LOGE: ("demon_majeur_de_la_destinee",),
	GALERIE: ("prince_demon",),
	CLAIRIERE: ("incube", "monture_demoniaque"),
	CHANCELLERIE: ("besien", "demon_servant"),
}
ZONE_DANGER = "zone:zone_danger_1"
PROFILS = {"profil:seigneur": 1, "profil:seigneur_archer": 1, "profil:seigneur_mage": 1}
MUSIQUES = {z: "Zander Noriega - Black Drought.mp3" for z in (CHAMBRES, CHARNIER, COFFRES, EAUX)}
MUSIQUES.update({z: "Chapel of Hate v0_8.mp3" for z in (RUES, CHOEUR)})
MUSIQUES.update({z: "fato_shadow_-_blood_moon.ogg" for z in (CAMP, CLAIRIERE, CHANCELLERIE, LOGE)})
MUSIQUES[GALERIE] = "The 9th Circle V2.mp3"
VOLUME_MUSIQUE = 0.4

PORTRAITS = {g[2]: _webp(IMAGES.nom_portrait(cle)) for cle, g in GARDIENS.items()}
PORTRAITS.update({PAOLO: _webp(IMAGES.nom_portrait("paolo_et_francesca")), ULYSSE: _webp(IMAGES.nom_portrait("ulysse")),
				  FAUST: _webp(IMAGES.nom_portrait("faust")), SISYPHE: _webp(IMAGES.nom_portrait("sisyphe")),
				  ORPHEE: _webp(IMAGES.nom_portrait("orphee")), VERRINE: _webp(IMAGES.nom_portrait("verrine")),
				  AELIS_VOIX: H.PORTRAIT_AELIS})

for _nom, _val in (("ESPACES", ESPACES), ("GARDIENS", GARDIENS), ("PORTES_CORRIGEES", {}), ("PORTRAITS", PORTRAITS)):
	setattr(H, _nom, _val)
poste, present = H.poste, H.present


def ok(vers="accueil"):
	return choix("ok", "Revenir.", vers)


# ---------------------------------------------------------------------------------------------
# Un grand démon
# ---------------------------------------------------------------------------------------------

DEFIER = {"service": "acces", "op": "passer"}
SANS_DON = {"don_recu": False}


def demon(cle, nom, description, accueil, questions, defi, ouvre, suite, a_terre, prendre, don, trop, objet, quand,
		  demande, revelation, souvenir, revenu, vocation="monstre"):
	"""`questions` : (id, libellé, réponse, condition). `quand` : « terre » (révélation dans la visite de sa défaite) ou
	« retour » (il a repris son poste). `suite` : ce qu'il dit quand on reprend la conversation."""
	sid, _zone, pid, *_ = GARDIENS[cle]
	assert quand in ("terre", "retour"), quand
	demandes = [choix(i, lab, i, **({"condition": c} if c else {})) for i, lab, _t, c in questions]
	combattre = choix("combattre", defi, condition={"acces_ouvrable": True}, action=DEFIER)
	c_don = choix("prendre", prendre, condition=dict(SANS_DON), action={"service": "don"})
	c_revele = [choix("revelation", demande, "revelation")]
	noeuds = {
		"accueil": noeud(accueil, *demandes, combattre, choix("fin", "(Reculer.)", "fin")),
		"parler": noeud(suite, *demandes, combattre, choix("fin", "(S'éloigner.)", "fin")),
		"ouvre": noeud(ouvre, choix("arme", "Lever votre arme.", "fin")),
		"refus": noeud("Le chemin est derrière vous.", ok("parler")),
		"terre": noeud(a_terre, c_don, *(c_revele if quand == "terre" else []), choix("fin", "(Le laisser là.)", "fin")),
		"donne": noeud(don, *(
			[choix("revelation", demande, "revelation", condition={"acces_a_terre": True})] if quand == "terre" else []),
			choix("fin", "(Prendre l'objet, et reculer.)", "fin")),
		"trop_lourd": noeud(trop, choix("fin", "(Reculer.)", "fin")),
		"retour": noeud(souvenir, choix("revenu", "« Je vous ai vaincu. Comment êtes-vous ici ? »", "revenu"),
						*(c_revele if quand == "retour" else []), c_don,
						choix("parler", "« J'ai encore des questions. »", "parler"),
						choix("defier", "Le défier de nouveau.", condition={"acces_ouvrable": True}, action=DEFIER),
						choix("passer", "(Passer sans combattre.)", "fin")),
		"revenu": noeud(revenu, ok("retour")),
		"revelation": noeud(revelation, choix("fin", "(Ne rien répondre.)", "fin")),
	}
	for i, _lab, texte, _c in questions:
		assert i not in noeuds, i
		noeuds[i] = noeud(texte, ok("parler"))
	doc = pnj_doc(pid, nom, "demon" if cle != "leviathan" else "monstre", description, PORTRAITS[pid], noeuds,
				  vocation=vocation,
				  services={"acces": {"lieu": sid, "noeuds": {"ouvre": "ouvre", "refus": "refus"}},
							"don": {"item": objet, "quantite": 1, "cout_cuivre": 0, "une_fois": True,
									"noeuds": {"fait": "donne", "sans_fonds": "donne", "trop_charge": "trop_lourd"}}})
	doc["dialogue"]["departs"] = [{"condition": {"acces_a_terre": True}, "noeud": "terre"},
								  {"condition": {"acces_vaincu": True}, "noeud": "retour"}]
	return doc


def raison(valeur):
	return {"intro_raison": valeur}


def les_demons():
	return [
		demon("asmodee", "Asmodée",
			"Asmodée, démon du désir et de la colère. Il a porté la couronne d'un roi, et ne l'a pas rendue.",
			"Un homme aux cornes de bélier est assis en travers d'un trône trop petit pour lui, une jambe par-dessus "
			"l'accoudoir. La jambe finit en patte de coq. Il ne cherche pas à la cacher. « Encore un amoureux du vent ? Non. "
			"Vous marchez droit. »",
			[("couronne", "« Quel roi êtes-vous ? »",
			  "« Celui de Jérusalem. Trois ans. » Il fait tourner la couronne autour d'un doigt. « Je lui avais pris son anneau. "
			  "Je m'asseyais, je jugeais, je signais. Ses femmes ont fini par remarquer que je gardais mes bas au lit. Ses "
			  "ministres, jamais. »", None),
			 ("chaine", "« Qui vous a enchaîné ? »",
			  "Il lève un poignet. Un fer rouillé, un bout de chaîne qui ne tient plus rien. « Raphaël. En haute Égypte. Pour une "
			  "histoire de mariage. » Il laisse retomber la main. « Sept maris. J'en ai tué sept, et c'est de l'odeur du poisson "
			  "qu'on se souvient. »", None),
			 ("trone", "« Ce trône est à vous ? »",
			  "« Celui-là, oui. Personne n'en veut. » Son sourire se retire. « Il y en a un autre, plus bas, dans le froid. Bélial "
			  "vous dira qu'il lui revient. Demandez-lui quand il s'est assis pour la dernière fois sur quelque chose qui "
			  "n'était pas un banc de tribunal. »", None),
			 ("vous", "« Vous savez qui je suis ? »",
			  "Il vous regarde des bottes au front, longtemps, avec gourmandise. « Quelqu'un que l'on a mis en route. Vous avez la "
			  "démarche. » Il bâille. « J'en ai vu passer d'aussi décidés. Le vent me les rapporte, parfois. Pas entiers. »",
			  None)],
			"Tendre la main vers la couronne.",
			"Il se lève. Il boite, et cela le rend plus rapide. « On ne me l'a prise qu'une fois. »",
			"Il pose le menton sur son poing. « Continuez. Ici, on n'a que des soupirs pour conversation. »",
			"Asmodée est assis par terre, le dos contre la première marche. La couronne a roulé jusqu'au mur. Il rit sans bruit, "
			"une main sur les côtes.",
			"« Cette chaîne, à votre poignet. »",
			"Il tire d'un coup sec. Le maillon cède comme s'il n'avait attendu que cela. « Il me serre depuis si longtemps que j'en "
			"oubliais le nom. Portez-le. Vous verrez comme on respire mal, au début. »",
			"« Vous portez déjà plus que moi. »", "item:maillon_de_raphael", "terre",
			"« Vous avez régné à Jérusalem. Qu'y avez-vous vu ? »",
			"Il ne rit plus. « J'ai fait creuser. Le vieux roi croyait avoir posé la première pierre. En dessous, il y en avait "
			"d'autres. Plus grandes. » Du bout du doigt, il trace un signe dans la poussière, puis un deuxième. « Ceux-là, partout, sur la "
			"tranche. J'ai fait venir des savants. J'ai fait venir des démons. Moi qui sais mentir en soixante-dix langues, je n'ai "
			"pas su lire un mot. » Il efface les signes de la paume, avec soin.",
			"Asmodée a remis la couronne, un peu de travers. « Tiens. On vient usurper l'usurpateur. » Il ramène sa patte sous le "
			"trône pour vous laisser la place de passer.",
			"« J'ai pris la place d'un roi, et personne n'a rien vu. » Il hausse une épaule. « Qui vous dit que c'est moi que vous "
			"avez abattu ? »"),
		demon("belzebuth", "Belzébuth",
			"Belzébuth, le seigneur des mouches. Autrefois, au Levant, on venait lui demander si l'on guérirait.",
			"Le bourdonnement cesse d'un seul coup. Au fond du temple, un géant barbu se tient à côté du socle, pas dessus. Les "
			"mouches se posent sur ses épaules, en ordre. « Vous toussez ? » demande-t-il. C'est une voix de médecin.",
			[("mouches", "« Pourquoi les mouches ? »",
			  "« On m'apportait des malades. Les mouches venaient avec. » Il en laisse une marcher sur son pouce. « Les malades ont "
			  "cessé de venir. Pas elles. J'ai trouvé cela honnête. »", None),
			 ("temple", "« C'était votre temple ? »",
			  "« Un temple comme celui-là. À Ekron. Il y avait des colonnes, de l'huile, une file d'attente. » Il regarde les ossements dans "
			  "les bas-côtés. « Je ne sais pas qui a reconstruit celui-ci. Il s'est trompé d'une colonne. »", None),
			 ("malade", "« Dites-moi si je guérirai. »",
			  "Il se penche. Les mouches se penchent aussi. Il vous examine vraiment, la langue, l'œil, la paume. « De quoi ? » "
			  "Il attend une réponse que vous n'avez pas. « On m'a déjà posé la question comme cela. Le même jour, dans la même file. "
			  "Tous les quatre avec ce regard-là. »", None),
			 ("famine", "(Regarder les offrandes pourries.)",
			  "« La faim. » Il l'a dit avant vous. « On m'en apportait, des affamés, avec leur dernier pain pour l'offrande. Je "
			  "disais au prêtre de le leur rendre. » Il réfléchit. « Je crois que je le disais. »", raison("famine"))],
			"Dégainer. Les mouches s'élèvent.",
			"« Bien. » Il ôte sa robe d'un geste de chirurgien. « Ne bougez pas trop. »",
			"« Asseyez-vous si vous tenez à rester. Les malades s'asseyaient. »",
			"Belzébuth a posé un genou sur les dalles. Les mouches lui couvrent le dos, serrées, comme un pansement.",
			"Désigner le chasse-mouches, à sa ceinture.",
			"« Un prêtre l'agitait au-dessus des lits. » Il en lisse les crins avant de vous le tendre. « Il soulage. Il ne les fait "
			"pas partir. »",
			"« Vous n'avez plus une main libre. »", "item:chasse_mouches_d_ekron", "terre",
			"« Comment vous appelait-on, à Ekron ? »",
			"Il ouvre la bouche. Rien ne vient. Les mouches forment presque une lettre dans l'air, puis une autre. « Baal Zébul », "
			"dit-il enfin. « Le seigneur de la haute maison. » Il le répète, plus bas. « Il suffit de changer un son. Un voisin "
			"l'a fait pour rire. Tout le monde a ri. Un matin, j'ai répondu à l'autre. »",
			"« Votre plaie s'est refermée ? » Belzébuth vous tâte l'épaule, là où son bâton a frappé. « Proprement. J'ai connu des "
			"prêtres qui recousaient plus mal. »",
			"« J'étais dieu de la guérison. » Il compte ses doigts, un par un. « Je ne vois pas pourquoi cela n'aurait marché que "
			"sur les autres. »", vocation="pretre"),
		demon("mammon", "Mammon",
			"Mammon, trésorier de l'Enfer. Il n'était qu'un mot, dans une langue du Levant : la richesse.",
			"Un dos courbé, des mains longues, une pièce que l'on repose sur un plateau. L'autre plateau descend. Mammon ne lève pas "
			"la tête. « Le sol est pavé d'or, au ciel. J'y ai vécu les yeux baissés. On m'a cru humble. »",
			[("coffres", "« Qu'y a-t-il dans ces coffres ? »",
			  "« Ce à quoi ils tenaient. » Il en ouvre un du bout du pied : une cuillère, un ruban, une dent de lait. « De l'or, il "
			  "n'y en a que dans trois. C'est toujours une déception. » Certains coffres respirent.", None),
			 ("mot", "« D'où venez-vous ? »",
			  "« J'étais un mot. » Il pose une pièce. « On le disait en comptant, le soir. On l'a dit de plus en plus fort. On m'a "
			  "tant prié que j'ai dû venir. » Il en pose une autre. « Je ne me souviens pas d'avoir choisi les mains. »", None),
			 ("prix", "« Combien vaut mon âme ? »",
			  "Il fait glisser un doigt sur la page, sans hésiter. « Quatre deniers, deux oboles. » Il attend. « Vous vouliez que "
			  "je discute ? »", None),
			 ("pillage", "« Et ceux qui prennent tout, et qui brûlent le reste ? »",
			  "« Les pillards ? » Il souffle sur le plateau. « Ils me rapportent leur part. Le reste part en fumée. » Il écrit un "
			  "chiffre. « Un village. On me demande souvent. C'est toujours moins que l'on ne croit. »", raison("pillage"))],
			"Renverser la balance.",
			"Pour la première fois, il se redresse. Ses os craquent. « Elle était juste », dit-il, et sa voix tremble.",
			"« Le temps se paie aussi. Mais allez-y. »",
			"Mammon est à quatre pattes entre les coffres. Il ne regarde pas ses blessures. Il cherche une pièce.",
			"« Un de ces deniers me revient. »",
			"Sa main reste ouverte, puis se referme sur rien. « Gardez-le. Il est à vous, de toute façon. » Il a l'air de ne pas "
			"aimer ce qu'il vient de dire.",
			"« Vous ne porterez pas une pièce de plus. Vous plieriez. »", "item:denier_de_mammon", "terre",
			"« Montrez-moi la page. Celle où je suis. »",
			"Il tourne le livre vers vous. Votre nom, votre prix. Au-dessus, un autre nom, le même prix. En dessous, encore. Toute "
			"la colonne. Il tourne la page : la même somme jusqu'en bas. « Le tarif de ceux qu'on a mis en route », "
			"explique-t-il. « Au début, je pesais. Puis on m'a donné le chiffre. »",
			"« Quatre deniers, deux oboles. » Mammon trempe sa plume. « La victoire ne change rien au total. J'ai vérifié deux "
			"fois. »",
			"« Une dette revient toujours. » Il montre la porte, les coffres, ses propres mains. « On me doit "
			"depuis longtemps. »"),
		demon("leviathan", "Léviathan",
			"Léviathan, le serpent des eaux d'avant. Il se laisse approcher quand il s'ennuie.",
			"Ce que vous preniez pour un banc de sable ouvre un œil. L'eau noire se soulève, retombe. La voix vient de sous vos pieds, "
			"et elle met longtemps à arriver. « Petite chose. »",
			[("nom", "« Comment vous nomme-t-on ? »",
			  "« Celui-là m'appelle Léviathan. Celui d'avant disait Lotan. Le serpent qui fuit, le serpent qui se tord. » L'eau frémit "
			  "sur toute la grotte. « Celui d'avant encore n'avait pas de bouche. »", None),
			 ("vaincu", "« On raconte qu'un dieu vous a vaincu. »",
			  "« Le seigneur de la haute maison. Avec deux massues, qu'on lui avait forgées. » Longtemps, rien. « Il raconte qu'il m'a "
			  "tué. Je raconte que je dormais. Ceux du Levant disent que c'était un autre dieu, et une autre mer. Il est à deux "
			  "cercles d'ici, dans ses mouches. Allez lui demander. »", None),
			 ("eaux", "« Que faites-vous dans le Styx ? »",
			  "« Je suis dans l'eau. » L'œil se ferme à demi. « On a donné un nom à cette eau. Puis un passeur. Puis un péage. »", None),
			 ("vous", "« Vous me voyez passer comme les autres ? »",
			  "« Je vois des barques. » Il semble chercher ce qui les distingue. « Elles vont toutes dans le même sens. »", None)],
			"Entrer dans l'eau, l'arme haute.",
			"L'eau recule d'un coup jusqu'aux parois. Tout ce qui était le fond était lui.",
			"L'œil est resté ouvert. Il n'a pas remarqué votre silence.",
			"Le corps immense s'est échoué en travers de la grotte. Il respire. Chaque souffle pousse une vague jusqu'à vos genoux.",
			"Ramasser ce qui brille entre deux écailles.",
			"Une perle noire, grosse comme un poing d'enfant. Une rumeur de marée tourne à l'intérieur. « Elle me gênait », dit la voix. « Depuis "
			"la première mer. »",
			"« Vous coulerez. »", "item:perle_de_lotan", "retour",
			"« Vous étiez là avant l'Enfer ? »",
			"« J'étais là. » L'eau monte d'un doigt. « Il y a eu du bruit. Des pierres sont tombées dans l'eau. On les alignait. J'ai "
			"cru qu'ils bâtissaient un quai. » L'œil fait lentement le tour des parois. « Puis je n'ai plus trouvé la sortie. » Il "
			"le dit sans colère. « Ils ne m'ont pas enfermé. Je ne crois pas qu'ils m'aient vu. »",
			"L'œil s'ouvre, vous reconnaît, met un moment à se souvenir de quoi. « La petite chose qui pique. »",
			"« On me tue de temps en temps. » Une vague, très lente. « Il reste toujours de l'eau. »"),
		demon("astaroth", "Astaroth",
			"Astaroth, duc de l'Enfer selon les livres, reine du ciel selon d'autres, plus vieux.",
			"Sur la place, au pied d'un piédestal sans statue, quelqu'un entretient une lampe à huile. De longs cheveux noirs, une "
			"peau de lion, un visage qui change avec la flamme. « J'ai été duc, ce matin. J'attendais une visite. Ce soir, "
			"je suis reine. Entrez dans la lumière, qu'elle vous voie. »",
			[("nom", "« Duc, ou reine ? »",
			  "« On écrivait mon nom avec les voyelles d'un autre mot. Honte. » Un haussement d'épaules, très droit. « À force, il a eu "
			  "de la barbe, un serpent, et l'haleine qui sent. Je le laisse sortir les jours où l'on vient me combattre. Elle a "
			  "horreur de cela. »", None),
			 ("statue", "« Qui était sur ce piédestal ? »",
			  "« Il a toujours été vide. Je l'ai trouvé ainsi. » La flamme penche. « Je m'y suis assise une fois. J'étais juste à la "
			  "taille. Je suis redescendue. »", None),
			 ("belzebuth", "« Vous connaissez Belzébuth ? »",
			  "« Nous étions voisins. Sa maison était haute, la mienne donnait sur la mer. » Un presque sourire. « Il vous a dit qu'on a "
			  "changé son nom pour rire ? Personne ne riait. Il y avait des soldats dans la rue. »", None),
			 ("exil", "« J'ai dû quitter mon pays. »",
			  "Sa main se referme autour de la flamme pour l'abriter. « Et vous avez marché, et ailleurs on vous a donné un autre "
			  "nom. » La main se rouvre. « Vous le portez bien. Moi aussi, au début, on me disait cela. »", raison("exil"))],
			"Moucher la lampe.",
			"L'obscurité dure un battement de cœur. Quand la lampe se rallume, c'est lui qui la tient, et il ne sourit pas.",
			"« Restez. Il y a assez d'huile pour deux. »",
			"Astaroth est au pied du piédestal, assise, ou assis. La lampe ne s'est pas renversée : une main la tient toujours droite.",
			"« Ce voile, sur vos épaules. »",
			"« Les filles de Sidon le tissaient la nuit, à la première étoile. » Il glisse dans vos mains, sans poids. « Elle vous "
			"le donne. Lui vous dit que vous le regretterez. »",
			"« Vous n'avez plus d'épaules, sous tout cela. »", "item:voile_de_sidon", "retour",
			"« Pour qui, cette lampe ? »",
			"« On me priait en versant de l'huile. Ici, je la verse moi-même. » La flamme baisse, puis remonte seule, d'un pouce. "
			"Astaroth la regarde sans bouger. « Voilà. Cela arrive. Cela fait trois fois cet hiver. » Très bas : « Quelqu'un, en "
			"haut, a dit mon nom. L'ancien. Il l'a bien prononcé. »",
			"« Elle avait parié que vous reviendriez. Il lui doit une nuit. » Astaroth vous fait une place, dos au piédestal.",
			"« Je descends sous terre, on me dépouille à sept portes, on me pend à un crochet, et je remonte. » La main balaie l'air. "
			"« C'est une très vieille histoire. Je n'ai plus besoin d'y penser. »", vocation="mage"),
		demon("mephistopheles", "Méphistophélès",
			"Méphistophélès, qui tient les contrats. Il répond à toutes les questions, sauf à une.",
			"Sous l'arche renversée, un homme mince taille une plume. La lumière bleue lui fait un second visage, plus gai que "
			"l'autre. « Ne signez rien », dit-il sans lever les yeux. « Je n'ai plus de papier. »",
			[("faust", "« Ce vieillard, là-bas, est à vous ? »",
			  "« Le docteur ? » Il incline sa plume dans la lumière. « Vingt-quatre ans de service. Je lui ai porté ses livres, son "
			  "vin, une impératrice morte. À la fin, il a demandé un délai. » Il soupire. « Ils demandent tous un délai. Le même : jusqu'au "
			  "matin. »", None),
			 ("contrat", "« Proposez-moi un contrat. »",
			  "« Vous en avez déjà un. » Il le dit gentiment, comme on signale une tache. « Quelqu'un arrive de nulle part, un matin, "
			  "avec une raison de partir toute prête. Je connais ma clause quand je la lis. Celle-là n'est pas de ma main. »", None),
			 ("eglise", "« Qui a retourné cette église ? »",
			  "« Mais personne. C'est l'autre qui est à l'envers. » Il a déjà dû la faire souvent.", None),
			 ("secret", "(Se taire, et le laisser regarder.)",
			  "Il s'arrête de tailler. « Oh. Vous n'avez pas voulu le dire. » Il range la plume, en sort une autre, plus fine. « Alors "
			  "la ligne est restée blanche. C'est très rare. J'en ai vu… » Il compte. « Beaucoup, en fait. »", raison("secret"))],
			"Lui prendre la plume des mains.",
			"Il salue, bas, le chapeau contre la cuisse. Quand il se relève, il a une lame à la place de la plume. « En duel, "
			"alors. C'est plus court qu'un contrat. »",
			"« Demandez. C'est ma seule manie : je réponds. »",
			"Méphistophélès est assis sur un banc brisé, le chapeau sur les genoux. Il en redresse la plume, qui est cassée. « J'aurais "
			"dû lire les petites lignes. »",
			"« Et la vôtre, de plume ? »",
			"« Elle a signé pour des rois et pour des ivrognes. » Il vous la tend par la barbe. « Elle écrit toute seule quand "
			"on a peur. Ne la laissez pas près d'une page blanche. »",
			"« Vous débordez. Posez quelque chose, je ne regarde pas. »", "item:plume_du_contrat", "retour",
			"« Votre porte donne sur la France. Pourquoi restez-vous ? »",
			"Il ne répond pas tout de suite, et c'est la première fois. « Je suis sorti. Un matin. Il pleuvait. » Il regarde "
			"l'arche. « L'herbe, les pierres, un corbeau. J'ai marché jusqu'à la route. J'ai proposé un marché à un charretier. Il "
			"m'a dit : je n'ai besoin de rien. » Il remet son chapeau. « J'ai dormi dans un fossé, et je suis rentré. Ne le dites pas "
			"au docteur. »",
			"« Ah. Ma contrepartie. » Méphistophélès écarte deux gravats du banc pour vous faire asseoir. « J'ai relu notre duel. Il "
			"n'y a rien à redire. »",
			"« Je suis tenu par contrat d'être ici quand on me cherche. » Il lève un doigt. « Celui qui l'a rédigé n'a prévu aucune "
			"clause de fin. Du travail d'amateur. Ou de maître. »", vocation="lettre"),
		demon("abaddon", "Abaddon",
			"Abaddon, gardien du puits sans fond. On lui a donné la clé.",
			"Un guerrier en écailles noires monte la garde devant une margelle. Dix rangs de tentes, pas une voix. Sa queue de scorpion bat "
			"la mesure dans le sable, une fois, une autre. « Le camp est interdit. » Il vous laisse approcher.",
			[("puits", "« Qu'y a-t-il au fond ? »",
			  "« On dit qu'ils y sont enchaînés. J'ai la clé. Je n'ai jamais regardé. » Il ne se retourne pas vers la grille.", None),
			 ("qui", "« Qui, “ils” ? »",
			  "« Ceux qui regardaient. » La queue s'immobilise. « On m'a donné le mot comme on donne un mot de passe. On ne m'a pas dit "
			  "ce qu'ils avaient regardé. »", None),
			 ("cle", "« Qui vous a donné la clé ? »",
			  "« Une étoile. C'est ce qui est écrit : une étoile tombée. » Il réfléchit. « Il faisait nuit. J'ai pris ce qu'on me "
			  "tendait. »", None),
			 ("legions", "« Où sont vos légions ? »",
			  "« Sous les tentes. » Un pan de toile bouge, sans vent. « Elles sortiront à l'heure dite. Cinq mois, puis c'est fini. On ne m'a pas donné "
			  "l'heure. Je les fais lever chaque matin. »", None)],
			"Marcher vers le puits.",
			"« Non », dit Abaddon. Il a l'air presque content que quelqu'un ait enfin essayé.",
			"« Parlez en montant la garde. Face au dehors. »",
			"Abaddon s'est assis contre la margelle, le dos à la grille. Dans les tentes, dix mille respirations se sont arrêtées.",
			"« La clé. »",
			"Il la détache de son cou. Elle est longue comme une masse d'armes, et aussi lourde. « Elle n'ouvre pas celui-ci. "
			"J'ai essayé, une fois. Juste pour savoir si elle tournait. »",
			"« Vous ne la tiendriez pas. »", "item:cle_de_l_abime", "terre",
			"« Vous n'avez jamais regardé. Et écouté ? »",
			"Il attend longtemps. « On n'entend pas de chaînes. » Il pose la paume sur la pierre, comme sur un flanc. « J'ai monté "
			"assez de gardes pour connaître ce silence. Ce ne sont pas des gens qui dorment. Ce ne sont pas des morts. » Il retire sa "
			"main. « On veille, là-dessous. Comme moi. De l'autre côté. »",
			"Abaddon vous fait le salut d'une sentinelle à une autre. « Rien à signaler. »",
			"« On m'a posté. On ne m'a pas relevé. » Cela lui paraît tout expliquer. « Tomber n'est pas être relevé. »"),
		demon("belial", "Bélial",
			"Bélial, le plaideur. Le plus beau de ceux qui tombèrent, et celui dont le nom veut dire : sans valeur.",
			"L'estrade d'un tribunal, un homme blond, une robe d'avocat, les pieds nus. Des milliers de rouleaux montent jusqu'à "
			"la voûte. Il vous accueille comme s'il vous avait convoqué. « Asseyez-vous. L'affaire est appelée. »",
			[("pillage", "« On a brûlé mon village. »",
			  "« Un village brûlé. Attendez… » Il tourne trois feuillets. « Le quatrième depuis ce matin. Celui d'avant pleurait "
			  "mieux. »", raison("pillage")),
			 ("famine", "« Je suis sur la route à cause de la faim. »",
			  "« La mauvaise récolte. Le dernier pain, le regard de la mère. » Il lit sans ralentir. « Il manque le chien. D'habitude, "
			  "il y a un chien. »", raison("famine")),
			 ("exil", "« Un jugement m'a mis sur la route. »",
			  "« Injustement, cela va de soi. » Il range la feuille dans une pile, et la pile est haute. « Je n'ai pas un seul exilé "
			  "coupable. Trois mille dossiers. C'est un chiffre qui devrait m'inquiéter. »", raison("exil")),
			 ("secret", "« Ma raison ne regarde que moi. »",
			  "« Voilà ! » Il applaudit, trois petits coups. « Le secret. C'est ma pile préférée. Ils croient tous qu'elle est vide "
			  "parce qu'ils sont seuls dedans. »", raison("secret")),
			 ("proces", "« Vous avez vraiment plaidé contre le ciel ? »",
			  "« Devant Salomon. J'ai demandé qu'on nous rende ce qu'on nous avait pris. » Il esquisse un pas de danse sur l'estrade. "
			  "« J'avais les pièces, les dates, les témoins. J'ai perdu sur un point de forme. » Il s'arrête net. « Je n'ai jamais "
			  "retrouvé lequel. »", None),
			 ("trone", "« On dit que vous réclamez un trône. »",
			  "« Un siège vacant, dans la galerie du froid. J'ai déposé une demande. Asmodée aussi. La sienne est pleine de taches. » Il "
			  "sourit au plafond. « Encore faudrait-il savoir à qui l'on doit l'adresser. »", None)],
			"« Je récuse le tribunal. »",
			"Les rouleaux se referment, tous ensemble. « Motif ? » demande Bélial, et l'épée qu'il tire de sa manche est en feu.",
			"« La parole est encore à vous. Profitez-en, on la reprend vite. »",
			"Bélial est tombé au milieu de ses feuillets. Même ainsi, il a trouvé la pose. « Je ferai appel. »",
			"Prendre le rouleau qu'il serre contre lui.",
			"« Mon plaidoyer. Le seul que je n'aie jamais prononcé. » Il le lâche doigt par doigt. « Il convaincrait n'importe qui. "
			"C'est pour cela que je ne l'ai jamais relu seul. »",
			"« Vous êtes déjà un dossier très épais. »", "item:plaidoyer_de_belial", "retour",
			"« Lisez-moi mon dossier. »",
			"Il le lit. Le matin du départ, la porte, ce que vous aviez dans les mains. Tout est exact. Le ton est celui d'un "
			"inventaire. Il tourne la page. Le matin du départ, la porte, ce qu'on avait dans les mains. Mot pour mot. En haut, "
			"ce n'est plus votre nom. Il tourne encore. « Je peux continuer », dit-il. « La pièce est grande. »",
			"« Partie adverse. » Bélial s'incline, une main sur le cœur, là où il n'y a rien. « J'ai relu le jugement. Vous avez gagné. "
			"C'est très mal rédigé. »",
			"« L'appel est suspensif. » Il lisse sa robe, sans un accroc. « Tant que l'on n'a pas tranché, je suis debout. Et ici, "
			"on ne tranche jamais. »", vocation="lettre"),
		demon("samael", "Samaël",
			"Samaël, le venin de Dieu. L'ange qui accuse. Il assure n'être jamais tombé.",
			"Un ange gris, les ailes prises de givre, un bandeau de glace sur les yeux. À la pointe de son épée, une goutte noire "
			"qui ne tombe pas. Derrière lui, un trône. Il se tient juste assez de côté pour que vous le voyiez vide. "
			"« Nommez-vous », dit-il. « Non. Inutile. »",
			[("tombe", "« Vous êtes un ange déchu ? »",
			  "« Je ne suis pas tombé. On m'a posté. » La goutte tremble. « J'accuse. Il faut bien que quelqu'un le fasse. On ne m'a "
			  "jamais dit que je pouvais cesser. »", None),
			 ("trone", "« À qui est ce trône ? »",
			  "« Bélial dit : à moi. Asmodée dit : à moi. » Il ne bouge pas la tête. « Ni l'un ni l'autre n'est venu s'asseoir. Ils "
			  "m'envoient des lettres. »", None),
			 ("goutte", "« Qu'y a-t-il au bout de cette épée ? »",
			  "« Du fiel. On ouvre la bouche en me voyant. C'est l'étonnement. » Il tourne un peu la lame, et la goutte tourne avec elle. « Une seule "
			  "suffit. C'est la même depuis le début. »", None),
			 ("accuse", "« De quoi m'accusez-vous ? »",
			  "Sa bouche s'ouvre, et ne trouve rien. « J'ai votre place dans la file. Je n'ai pas votre faute. » Le bandeau de glace "
			  "craque un peu. « Cela m'arrive avec ceux de votre sorte. De plus en plus. »", None)],
			"S'avancer vers le trône.",
			"Les ailes se déplient dans un bruit de glace rompue. « Enfin », dit l'ange aveugle. « Une faute. »",
			"« J'écoute. C'est le début de l'instruction. »",
			"Samaël est tombé sur les marches, les ailes en travers. La goutte est toujours à la pointe de l'épée. Il la cherche "
			"du bout des doigts, et se rassure.",
			"« Donnez-moi l'épée. »",
			"Il vous la présente à plat, sur les deux mains. « Une seule goutte. Elle revient toujours. Ne vous demandez pas d'où. » "
			"Il en a une autre au côté. Il en a toujours eu une autre.",
			"« Vous portez déjà trop de fautes. »", "item:epee_au_fiel", "retour",
			"« Vous gardez ce trône depuis longtemps ? »",
			"« Depuis qu'on m'a posté. On m'a dit : personne ne s'y est encore assis. » Il tend une main derrière lui, sans se "
			"tromper, et la pose sur l'accoudoir. « Je ne vois pas. Touchez. » Sous le givre, la pierre est creusée. Deux paumes, "
			"usées par une très longue attente. « Alors je garde », dit Samaël. « Je n'ai pas mis cela dans mon rapport. »",
			"« Récidive », dit Samaël, sans qu'on sache s'il parle de vous ou de lui.",
			"« Je suis l'ange de la mort. » Il semble écouter la phrase. « Je n'ai pas reçu l'ordre me concernant. »",
			vocation="paladin"),
		demon("paimon", "Paimon",
			"Paimon, roi et professeur. Il enseigne tout, et prévient qu'il manque une leçon.",
			"Cymbales, trompes, un accord faux, puis plus rien. Devant des bancs vides, un roi en robe safran se retourne, la "
			"règle à la main. « En retard. » Il désigne le premier rang. « Tout le monde l'est. J'ai commencé sans vous. Plusieurs "
			"fois. »",
			[("enseigne", "« Qu'enseignez-vous ? »",
			  "« Les vents, et comment on les appelle. Ce que sont les eaux. Où tient la terre. » Il frappe la mesure sur sa paume. "
			  "« Le programme est complet. À une leçon près. »", None),
			 ("maitre", "« Vous servez Lucifer ? »",
			  "« De tous, je suis le plus obéissant. C'est écrit dans tous les livres. » La trompe à sa hanche émet une note, seule. Il pose la main dessus. "
			  "« Il ne m'a rien demandé depuis longtemps. J'obéis à cela aussi. »", None),
			 ("eleves", "« Où sont vos élèves ? »",
			  "« Vous êtes le premier rang. » Les bancs de pierre portent des creux, à la même place, à chaque rangée. « Ils posent tous la même première "
			  "question. Celle-ci. »", None),
			 ("musique", "« Pourquoi cette musique ? »",
			  "« Pour couvrir. » Il se reprend. « Pour accompagner. Un roi se déplace avec des trompettes. » Les cloches, dans les "
			  "branches, continuent un peu trop longtemps.", None)],
			"Effacer sa leçon.",
			"Les bancs reculent d'eux-mêmes. « Travaux pratiques », annonce Paimon, et tous les instruments attaquent à la fois.",
			"« Levez la main avant de parler. » Il attend que vous la leviez.",
			"Les cymbales roulent dans la poussière et finissent par se taire. Paimon, à genoux, ramasse sa règle. Elle est en "
			"deux morceaux. Il les aligne.",
			"« Et mon prix d'excellence ? »",
			"« Il n'y en a jamais eu qu'un. » Il détache son manteau. Les quatre pans se soulèvent chacun de son côté. « Un nom par "
			"vent. Appelez-les bien : ils sont susceptibles. »",
			"« Les élèves chargés dorment en cours. »", "item:manteau_des_quatre_vents", "terre",
			"« Cette leçon qui manque. »",
			"Il ouvre son livre à une page qui n'existe plus. Il en reste le talon, coupé au ras de la couture, par une lame très "
			"droite. « J'enseigne tout ce qu'on m'a appris. Celle-là, on me l'a reprise. » Sur le talon, des débuts de lignes, "
			"une lettre chacun. « Le titre commence par : vu. Vu quoi ? Vu par qui ? » Il referme le livre. « J'ai demandé au puits, dans le "
			"désert. On n'a pas répondu. Mais on s'est tu autrement. »",
			"« Assis. » Paimon a recollé sa règle avec de la poix. « Nous reprenons où vous m'avez interrompu. »",
			"« La réponse est dans la leçon qui manque », dit-il très vite. Trop vite pour un professeur.", vocation="mage"),
		demon("lucifugus", "Lucifugus",
			"Lucifugus, celui qui fuit la lumière. Premier ministre de l'Enfer. Il travaille sans lampe.",
			"« Éteignez. » Une table croule sous les papiers ; derrière, une masse encapuchonnée lève un bras devant ses yeux. "
			"« Vous avez un sauf-conduit ? Non. Il faut un sauf-conduit pour en demander un. Bureau suivant. Le bureau suivant est "
			"ici. »",
			[("signature", "« De qui prenez-vous vos ordres ? »",
			  "« Du maître. » Il montre une pile, des sceaux, une signature au bas de chaque feuille. L'encre de la dernière est encore "
			  "humide.", None),
			 ("prison", "« Votre maître est enchaîné, en bas. »",
			  "« Notre maître règne. » Il tamponne. « Il ne sort pas. Il ne reçoit pas. Il n'écrit pas. » Le tampon reste en l'air. "
			  "« C'est un règne très stable. »", None),
			 ("cellules", "« Combien de cellules, ici ? »",
			  "« Toutes occupées. Sauf une. » Il ouvre un registre sans avoir à chercher. « Moloch. Sa cellule est prête depuis "
			  "toujours. Personne n'est venu. » Il referme. « Je la fais balayer. »", None),
			 ("grecs", "« Certains, là-haut, viennent d'une autre maison. »",
			  "« Les transférés. » Il soupire du nez. « Un matin, ils étaient dans la file, avec leurs peines. Le rocher aussi. Pas un "
			  "bordereau. J'ai écrit à l'expéditeur. La lettre est revenue. » Il la retrouve, vous la montre de loin. Aucune adresse n'a "
			  "été barrée. « Personne ne l'a ouverte. Il n'y avait personne pour refuser. »", None),
			 ("dossier", "« Vous avez un dossier sur moi ? »",
			  "« Un seul pour vous tous. Cela prend moins de place. »", None)],
			"Allumer une torche.",
			"Le hurlement éteint la flamme avant vous. Dans le noir, quelque chose de très lourd contourne la table.",
			"« Parlez dans l'ordre. Un seul sujet par ligne. »",
			"Lucifugus gît sous une avalanche de papiers. Il en repousse un, le lit de travers, le classe.",
			"« Votre capuchon. Pour la peine. »",
			"Il y a des sceaux cousus dans la doublure. « C'est pris sur l'inventaire. Je l'inscris comme perdu. » De la nuit "
			"reste au fond de l'étoffe, comme de l'eau dans une botte.",
			"« Dépassement de charge. Refusé. »", "item:capuchon_de_lucifugus", "retour",
			"« Cette signature. C'est la sienne ? »",
			"Il pose deux feuilles côte à côte. La plus vieille est brune, et l'écriture y est immense. « On m'apportait ses "
			"ordres. Un par jour. Puis un par an. Puis on ne m'en a plus apporté. » La seconde est d'hier. L'écriture y est "
			"immense aussi, et très appliquée. « Il fallait bien que la maison tourne. » Sa main cherche le tampon. « Le plus "
			"étrange, c'est la première. Je l'ai comparée. Elle non plus n'est pas de lui. »",
			"« Votre défaite est enregistrée. » Il se relit. « La mienne. Je corrige. »",
			"« Démission refusée. » Il vous montre le refus. C'est lui qui l'a signé."),
	]


# ---------------------------------------------------------------------------------------------
# Les petits PNJ : dialogue seul. Témoignage pour Aélis tant que sa quête est en cours, une fois par témoin.
# ---------------------------------------------------------------------------------------------

DEMANDER = "« Quelqu'un, là-haut, écrit ce qu'on lui raconte. Qui était ici avant ? »"


def petit(pid, nom, race, description, vocation, accueil, repliques, temoignage, trop="« Vous n'avez plus de place pour cela. »"):
	noeuds = {"accueil": noeud(
		accueil, *[choix(i, lab, i, **({"condition": c} if c else {})) for i, lab, _t, c in repliques],
		choix("temoigner", DEMANDER, condition=dict(pendant(Q_VOIX), don_recu=False), action={"service": "don"}),
		choix("fin", "(S'éloigner.)", "fin"))}
	for i, _lab, texte, _c in repliques:
		noeuds[i] = noeud(texte, ok())
	noeuds["temoigne"] = noeud(temoignage, choix("ok", "(Plier la feuille.)", "accueil"))
	noeuds["trop_lourd"] = noeud(trop, ok())
	return pnj_doc(pid, nom, race, description, PORTRAITS[pid], noeuds, vocation=vocation,
				   services={"don": {"item": TEMOIGNAGE, "quantite": 1, "cout_cuivre": 0, "une_fois": True,
									 "noeuds": {"fait": "temoigne", "sans_fonds": "temoigne", "trop_charge": "trop_lourd"}}})


def les_petits():
	return [
		petit(PAOLO, "Paolo et Francesca", "humain",
			"Deux ombres que le vent emporte et qui ne se lâchent pas la main.", "menestrel",
			"Le vent retombe un instant, le temps que deux ombres passent à votre hauteur. Elles se tiennent par la main. Un livre "
			"flotte entre elles, ouvert toujours à la même page. « Parlez vite », dit la femme. « Il va reprendre. »",
			[("livre", "« Que lisiez-vous ? »",
			  "« Un chevalier, une reine. Il allait l'embrasser. » L'homme pleure sans bruit. « Nous n'avons jamais lu la suite », "
			  "dit-elle. « C'est tout notre crime. Nous n'avons pas fini le chapitre. »", None),
			 ("vent", "« Peut-on arrêter ce vent ? »",
			  "« Asmodée dit que oui. Il dit cela en riant. » Leurs mains se resserrent. « S'il s'arrête, on tombe. »", None),
			 ("poete", "« Quelqu'un d'autre vous a déjà parlé ? »",
			  "« Un poète de Florence. Il s'est évanoui. » Elle réfléchit. « Depuis, il en vient d'autres. Ils savent déjà nos "
			  "noms. »", None)],
			"« Le vent ramène tout ce qui s'est dit », commence-t-elle. « Un soir, il a ramené un ordre. Un seul mot. “Fermez.” "
			"— C'était un homme, dit-il. — Ils étaient plusieurs, dit-elle. » Ils se regardent, étonnés. « C'est la seule "
			"chose sur laquelle nous n'ayons jamais été d'accord. »",
			trop="« Ce vent ne vous soulèverait pas. »"),
		petit(ULYSSE, "Ulysse", "humain",
			"Une flamme à deux pointes. Dans la plus haute, un visage de marin.", "guerrier",
			"Une flamme s'arrête au bord du pont. Elle a deux pointes ; la plus haute se tord, se creuse, et finit par avoir une "
			"bouche. « Quelqu'un qui respire. Quelle est la route ? » demande Ulysse. « Non. Ne me dites pas. Laissez-moi deviner. »",
			[("cheval", "« Pourquoi cette flamme ? »",
			  "« Le cheval. Diomède est dans l'autre pointe. Il ne me parle plus. » La petite flamme se détourne. « On m'a dit que "
			  "c'était un mensonge. J'appelais cela une idée. »", None),
			 ("maison", "« Vous étiez rentré chez vous. »",
			  "« Oui. » La flamme baisse. « Elle m'attendait, le chien aussi. J'avais tout. » Puis elle remonte. « Un matin, le "
			  "vent venait de l'ouest. »", None),
			 ("transfere", "« Vous êtes ici depuis toujours ? »",
			  "« J'étais dans une autre maison, avant. Il y faisait gris. On y avait soif, pas chaud. » Il hésite. « Personne n'a "
			  "annoncé le changement. J'ai cru à une ruse. J'en cherche encore l'auteur : j'aurais à lui parler métier. »", None)],
			"« Nous avions passé les colonnes, plein ouest, cinq lunes. Une montagne est sortie de l'eau, brune, trop haute. Il y "
			"avait quelqu'un, dessus. Assis. » La flamme se tient très droite. « Il nous regardait venir. Il n'a pas fait signe. Il "
			"a noté quelque chose. Alors la mer s'est ouverte. » Un temps. « J'ai menti sur tout, vous savez. Pas là-dessus. »"),
		petit(FAUST, "Faust", "humain",
			"Le docteur Faust. Il a signé pour vingt-quatre ans, et il relit toujours.", "lettre",
			"Un vieillard est assis au milieu de ses livres, un parchemin sur les genoux. Il suit les lignes d'un ongle sale. « Ne me "
			"dérangez pas. J'ai presque trouvé la faute. »",
			[("contrat", "« Quelle faute ? »",
			  "« Dans le contrat. Il y en a toujours une. » Il retourne la feuille, la lève vers la lumière bleue. « Vingt-quatre ans. "
			  "Mais des ans de quoi ? Il n'a pas précisé. Je le tiens. » Il le dit sans y croire, du ton de quelqu'un qui le "
			  "dit chaque matin.", None),
			 ("regret", "« Qu'avez-vous demandé, en échange ? »",
			  "« De tout savoir. » Il regarde ses livres. « Il a répondu à chaque question. J'en ai eu pour dix-sept ans. Les sept "
			  "dernières années, je lui faisais porter des raisins en hiver. »", None),
			 ("porte", "« La France est derrière cette arche. »",
			  "« Je sais. J'entends la pluie. » Il ne lève pas les yeux. « Il a dit : jusqu'au matin. Dehors, c'est peut-être le "
			  "matin. »", None)],
			"« Une fois. Une seule fois, il n'a pas répondu. » Faust baisse la voix, et l'homme à la plume, là-bas, cesse de tailler. "
			"« J'avais demandé qui a fait le monde. Il m'a dit : cela est contre notre royaume. J'ai demandé qui avait fait le royaume. » Il "
			"replie le contrat. « Il est devenu tout pâle. J'ai changé de sujet. J'étais poli, à l'époque. »"),
		petit(SISYPHE, "Sisyphe", "humain",
			"Sisyphe, ses mains, son rocher. Il a changé d'enfer sans changer de peine.", "guerrier",
			"Une dune, un rocher, un homme aux mains blanches de poussière. Il est assis, adossé à la pierre, et il profite de la pause. "
			"« Elle vient de redescendre », dit-il. « C'est le meilleur moment. »",
			[("rocher", "« Pourquoi recommencer ? »",
			  "« Vous avez une autre idée ? » Il tapote la pierre, presque avec tendresse. « On croit qu'elle me punit. À nous deux, "
			  "nous avons usé une montagne. »", None),
			 ("mort", "« On raconte que vous avez trompé la mort. »",
			  "« Deux fois. Je l'ai enchaînée. Plus personne ne mourait, les vieux râlaient. » Il plisse les yeux vers vous. « Vous, "
			  "on dirait qu'elle vous oublie. Vous l'avez enchaînée où ? »", None),
			 ("heureux", "« Vous avez l'air heureux. »",
			  "« On m'a dit qu'il fallait m'imaginer ainsi. » Il se lève, crache dans ses mains. « Cela tient chaud. »", None)],
			"« Avant, la pente était ailleurs. Il faisait frais, il y avait un fleuve. Un soir je m'endors au pied. Le matin : même "
			"rocher, autre pente. Du sable. » Il pose la main sur la pierre. « J'ai marché jusqu'à l'ancienne maison, en rêve ou "
			"non. Les portes étaient ouvertes. Pas forcées. On avait plié les draps. On n'est pas parti en courant, de là-bas. On est "
			"parti en rangeant. »", trop="« Vous en portez plus que moi. »"),
		petit(ORPHEE, "Orphée", "elfe",
			"Orphée, sur la rive, une lyre aux cordes rompues. Il parle sans jamais se retourner.", "menestrel",
			"Un homme est assis face à l'eau, une lyre brisée sur les genoux. Il vous a entendu. « Pardonnez-moi », dit-il. « Je ne me "
			"retourne plus. Venez devant, si vous voulez un visage. »",
			[("elle", "« Qui attendez-vous ? »",
			  "« Elle était à trois pas derrière moi. » Il pince une corde qui n'existe plus. « J'ai pensé : je ne l'entends "
			  "plus marcher. » Il ne dit rien pendant un moment. « Écoutez. Maintenant non plus. »", None),
			 ("chant", "« Chantez-vous encore ? »",
			  "« Le passeur dormait, le chien se couchait, la roue s'arrêtait. » Il passe la main sur le bois fendu. « Ici, ils applaudissent. Ce "
			  "n'est pas pareil. »", None),
			 ("barque", "« Pourquoi ne pas traverser ? »",
			  "« Pour aller où ? Ce n'est pas le même fleuve. » Il penche la tête. « Il porte le même nom. J'ai mis du temps à "
			  "entendre la différence. Il est d'un demi-ton trop bas. »", None)],
			"« Quand j'ai chanté, là-bas, il y avait un roi et une reine sur deux trônes. Elle a pleuré la première. Il m'a donné sa "
			"parole, et une règle. » Il parle à l'eau. « Je suis redescendu. Les trônes étaient vides, la poussière dessus. J'ai "
			"appelé. Puis j'ai voulu me retourner, et je n'ai pas pu. » Ses doigts s'arrêtent. « Le roi n'était plus là. La "
			"règle, si. Dites-moi, vous : qui la tenait ? »"),
		petit(VERRINE, "Verrine", "demon",
			"Verrine, qui dénonce. Il a déjà vendu tout l'Enfer à un exorciste d'Aix.", "voleur",
			"Une porte s'entrouvre sur un œil rond et une corne. « Pas ici. Si, ici. Vous avez de quoi écrire ? » Le petit démon regarde la rue "
			"dans les deux sens. « Je dis tout. C'est maladif. »",
			[("aix", "« À qui avez-vous parlé ? »",
			  "« À Aix. Une église, une fille qui hurlait, trois greffiers. J'ai donné les noms, les grades, les défauts. » Il compte "
			  "sur ses griffes. « Belzébuth, l'orgueil. Asmodée, vous devinez. Ils ont fait un livre de mes listes. Depuis, je loge "
			  "derrière cette porte. »", None),
			 ("astaroth", "« Qui tient cette ville ? »",
			  "« Astaroth. Ne dites pas “il”. Ne dites pas “elle”. Attendez de voir qui répond. » Il baisse encore la voix. « Il y a de "
			  "la lumière à sa lampe, certaines nuits, quand personne n'y met d'huile. Je n'ai rien dit. Si, je viens de le dire. »", None),
			 ("bas", "« Que me conseillez-vous, plus bas ? »",
			  "« Bélial ment bien. Lucifugus ment par écrit. Samaël ne ment pas, c'est pire. » Il réfléchit. « Et si le professeur "
			  "vous demande de lever la main, levez-la. »", None),
			 ("autres", "« Et moi, vous me dénoncerez ? »",
			  "« C'est fait. » Il a l'air sincèrement désolé. « Mais il y avait déjà la ligne. La même. J'ai cru que j'avais bu. »", None)],
			"« Ceux qui étaient là avant ? Je les ai donnés aussi, à Aix ! Les noms, tous ! » Il s'agrippe au battant. « Les greffiers "
			"trempaient leur plume, ils écrivaient, et la page restait sèche. Blanche. Ils n'ont rien remarqué. Ils ont tourné la "
			"feuille et m'ont dit : ensuite ? » Il cherche, la bouche ouverte. « Et maintenant, moi non plus, je ne… Ensuite ? »"),
	]


# ---------------------------------------------------------------------------------------------
# Aélis : la descente faite, elle recueille les voix. Entrée de présence à part, l'ancienne s'efface.
# ---------------------------------------------------------------------------------------------

def aelis_temoins(ancienne):
	"""Reprend « mesures » et « apres » de la fiche en base, telles qu'elles y sont."""
	q = Q_VOIX
	anciens = ancienne["dialogue"]["noeuds"]
	noeuds = {
		"accueil": noeud(
			"Aélis a repoussé ses instruments au bout de la table. À leur place, des feuilles blanches, une pierre sur chacune, à "
			"cause du souffle du gouffre. « Vous redescendez. » Ce n'est pas une question.",
			choix("offre", "« Qu'est-ce que ces feuilles ? »", "propose", condition=dict(avant(q), apport_offert=True)),
			choix("rappel", "« J'écoute encore. »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("remettre", "Poser quatre feuilles pliées sous les pierres.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("accord", "« Avez-vous trouvé ce qu'ils ont en commun ? »", "accord", condition=apres(q)),
			choix("mesures", "« Que mesurez-vous ? »", "mesures"),
			choix("apres", "« Et maintenant ? »", "apres"),
			choix("fin", "(La laisser à ses feuilles.)", "fin")),
		"mesures": noeud(anciens["mesures"]["texte"], ok()),
		"apres": noeud(anciens["apres"]["texte"], ok()),
		"propose": noeud(
			"« Vous m'avez raconté le fond. J'ai tout écrit, et je me suis aperçue que je n'avais que vous. » Elle déplace une "
			"pierre. « Il y a des gens, le long des cercles. Des vieux. Certains disent qu'ils n'ont pas toujours été là. "
			"Demandez-leur qui était là avant. Ne corrigez rien. Rapportez-moi ce qu'ils disent, pas ce que cela vaut. »",
			choix("accepter", "« Combien vous en faut-il ? »", action={"service": "apport", "op": "accepter"}),
			choix("plus_tard", "« Pas encore. »", "fin")),
		"accepte": noeud(
			"« Quatre. Avec trois, on trouve toujours une majorité. » Elle vous tend du papier. « N'écoutez pas que les "
			"morts. J'en sais au moins un, d'en bas, qui a parlé à Aix, et qui n'a pas pu s'arrêter. »",
			choix("route", "(Glisser le papier dans votre sac.)", "fin")),
		"rappel": noeud("Elle compte les pierres du regard. « Il m'en faut quatre. Prenez votre temps. Ils en ont. »", ok()),
		"partiel": noeud("Elle pose la pierre sur la feuille, et en garde le reste dans la main. « Quatre. »", ok()),
		"remis": noeud(
			"Elle lit les quatre feuilles debout, dans l'ordre, puis dans un autre ordre. Le gouffre soulève un coin du papier ; "
			"elle le rabat du doigt sans s'en rendre compte. « Rien ne concorde. Ni le nombre, ni le lieu, ni même qu'il y ait eu "
			"quelqu'un. »",
			choix("inutile", "« Alors cela ne sert à rien. »", "inutile"),
			choix("mentent", "« Ils mentent peut-être tous. »", "mentent")),
		"inutile": noeud(
			"« Quand tout le monde raconte la même chose, c'est une leçon apprise. » Elle glisse les feuilles dans son carnet, "
			"sans les ranger. « Quand personne ne s'accorde, il arrive qu'il se soit passé quelque chose. » Elle biffe sa propre "
			"phrase. « Ou rien. Je n'écris pas cela. »", choix("fin", "(Regarder le gouffre avec elle.)", "fin")),
		"mentent": noeud(
			"« J'y ai pensé. Mais un menteur se renseigne. Il arrange son histoire avec celle du voisin. » Elle montre les feuilles. "
			"« Ceux-là ne se sont pas parlé. » Un temps. « Ou alors c'est nous qui venons toujours poser la même question. »",
			choix("fin", "(Regarder le gouffre avec elle.)", "fin")),
		"accord": noeud(
			"« Une chose. Une seule, et ce n'est pas dans ce qu'ils disent. » Elle tourne le carnet vers vous. Dans la marge, à la "
			"même hauteur, elle a noté chaque fois où la voix s'arrête. « Ils se taisent au même endroit. »", ok()),
	}
	return pnj_doc(AELIS_VOIX, "Aélis de Montfaucon", "humain",
		"Aélis de Montfaucon, architecte, au seuil de l'Hekla. Elle ne mesure plus : elle recueille.", PORTRAITS[AELIS_VOIX], noeuds,
		vocation="lettre",
		services={"apport": {"offre": {
			"id": q, "titre": "Les voix d'en bas",
			"description": "Le long des cercles de l'Enfer, certains détenus disent venir d'ailleurs, et avoir connu ce qu'il y avait "
						   "avant. Aélis de Montfaucon, au seuil de l'Hekla, veut leurs paroles, sans correction. Cherchez-les à "
						   "l'écart du chemin : sur la rive, dans le vent, dans une église à l'envers, derrière une porte de Dité, dans "
						   "le désert, sur les ponts.",
			"item": TEMOIGNAGE, "quantite": TEMOIGNAGES_DEMANDES, "unique": True, "recompenses": {"xp": 1200, "cuivre": 0}},
			"noeuds": {"accepte": "accepte", "partiel": "partiel", "remis": "remis"}}})


def seuil(doc):
	"""L'ancienne Aélis finit sa visite, puis cède la place à celle des témoins ; rien d'autre ne bouge."""
	doc = sans_rev(doc)
	entrees = [dict(e) for e in doc.get("pnj") or [] if e.get("character") != AELIS_VOIX]
	for e in entrees:
		if e.get("character") == AELIS:
			e["conditions"] = [{"quete_reussie": {"id": Q_DESCENTE, "attendu": False}}]
			e["reste_la_visite"] = True
	entrees.append(present(AELIS_VOIX, "Aélis", "Aélis, debout devant une table couverte de feuilles blanches, une pierre sur "
						   "chacune.", [apres(Q_DESCENTE)]))
	doc["pnj"] = entrees
	return doc


# ---------------------------------------------------------------------------------------------
# Lucifer : ce qu'il dit de ses seigneurs (choix ajoutés au doc de la base)
# ---------------------------------------------------------------------------------------------

def rencontre(zone):
	return {"passages": {"lieu": zone, "min": 1}}


PAROLES_DE_LUCIFER = (
	("lucifugus", "« Votre premier ministre signe pour vous. »", rencontre(CHANCELLERIE),
	 "« Il signe de mon nom. » Il baisse les yeux vers ses bras, croisés, pris dans la glace. « Dis-moi. Depuis quand crois-tu que "
	 "j'aie tenu une plume ? »"),
	("trone_vide", "« Il y a un trône vide, au-dessus. »", rencontre(GALERIE),
	 "« Ils se le disputent ? » Quelque chose passe sur son visage, qui n'est pas de la colère. « Ils n'ont jamais demandé pour "
	 "qui on l'avait taillé. Toi non plus, tu n'as pas demandé. »"),
	("belial", "« Bélial prétend que mon histoire est celle de mille autres. »", rencontre(LOGE),
	 "« Il a les pages. Il a raison sur les mots. » Le givre crisse. « Demande-lui de te montrer qui a tourné la "
	 "première. »"),
	("paimon", "« Paimon vous reste fidèle. »", rencontre(CLAIRIERE),
	 "« Oui. » Le vent de ses ailes tombe un instant. « C'est lui que je plains. Il a compris qu'il manquait une page, et il "
	 "enseigne quand même. »"),
	("voix", "« J'ai écouté ceux d'en haut. Aucun ne dit la même chose. »", apres(Q_VOIX),
	 "« Et tu as cherché lequel mentait. » Il attend que cela descende. « Sur la route, tu m'as raconté ton départ. T'es-tu "
	 "demandé pourquoi je te l'avais demandé ? »"),
)


def lucifer(doc):
	doc = sans_rev(doc)
	ajouter_choix(doc, "accueil", [choix("seigneur_" + i, lab, "seigneur_" + i, condition=c)
								   for i, lab, c, _t in PAROLES_DE_LUCIFER])
	doc["dialogue"]["noeuds"].update({"seigneur_" + i: noeud(t, ok()) for i, _l, _c, t in PAROLES_DE_LUCIFER})
	return doc


# ---------------------------------------------------------------------------------------------
# Les objets : onze pièces de rang A, un pouvoir existant chacune, une contrepartie. Aucune recette.
# ---------------------------------------------------------------------------------------------

# Prix écrit (sans recette, rien ne le dérive) : sous le moins cher des trophées légendaires (34 656 au dump du 22/12),
# la pièce ne se fabrique pas mais ne coûte aucune matière.
VALEUR = [{"cu": 24000}, {"cu": 72000}]


def piece(slug, nom, icon, description, slots, poids, bonus, pouvoir, exigence, categorie="armure", tags=(), **extra):
	d = {"_id": "item:" + slug, "type": "item", "nom": nom, "icon": icon, "description": description, "rarete": "legendaire",
		 "categorie": categorie, "sous_categorie": "", "slots": list(slots), "poids": poids,
		 "tags": list(tags) + ["non_personnalisable"], "bonus": bonus,
		 "competences": [{"id": pouvoir, "restriction": exigence}], "valeur": [dict(v) for v in VALEUR]}
	d.update(extra)
	return d


def les_objets():
	return [
		piece("maillon_de_raphael", "Maillon de Raphaël", "⛓️",
			"Un maillon de fer, seul reste d'une chaîne forgée pour tenir un démon du désir. Il se porte au cou. Il est toujours un peu "
			"trop serré.", ["cou"], 0.6, {"Vol": 5, "R": 4, "Ag": -3}, "competence:chaines_de_lumiere", {"Vol": 35},
			bonus_pv=12, effets={"regen_pv": 1}),
		piece("chasse_mouches_d_ekron", "Chasse-mouches d'Ekron", "🪰",
			"Un manche d'ivoire, des crins noués. Un prêtre l'agitait au-dessus des malades, au Levant. Il soulage encore. Les mouches, "
			"elles, suivent.", ["main_gauche"], 0.4, {"Vol": 5, "R": 3, "Cha": -4}, "sort:soin_regenerant", {"Vol": 30},
			categorie="catalyseur", bonus_pm=12, effets={"canalisation": 2, "regen_pv": 1}),
		piece("denier_de_mammon", "Denier de Mammon", "🪙",
			"Une pièce percée, montée en anneau. D'un côté, une tête courbée ; de l'autre, un prix. C'est le vôtre.",
			["anneau_1", "anneau_2"], 0.05, {"Ch": 5, "Int": 4, "Vol": -3}, "competence:bouclier_de_fortune", {"Ch": 30},
			bonus_initiative=3, bonus_pm=8, effets={"canalisation": 1}),
		piece("perle_de_lotan", "Perle de Lotan", "🫧",
			"Noire, grosse comme un poing d'enfant, prise entre deux écailles depuis la première mer. On y entend une marée. "
			"Elle pèse plus que sa taille.", ["main_gauche"], 1.5, {"Int": 4, "R": 4, "Ag": -3}, "sort:vague_d_aegir", {"Int": 35},
			categorie="catalyseur", bonus_pm=12, effets={"canalisation": 3}),
		piece("voile_de_sidon", "Voile de Sidon", "🌠",
			"Tissé la nuit, à la première étoile, pour une reine du ciel dont on a changé le nom. Il garde une odeur d'huile de lampe. "
			"On se sent moins fort dessous, et plus écouté.", ["tete"], 0.2, {"Cha": 5, "Vol": 4, "F": -3},
			"competence:hymne_de_l_etoile", {"Cha": 35}, tags=["armure_tissu"], bonus_pm=8,
			effets={"esquive": 2, "regen_pm": 1}),
		piece("plume_du_contrat", "Plume du contrat", "🪶",
			"Une plume noire, tachée jusqu'à la barbe. Elle a signé pour des rois et pour des ivrognes. Elle puise l'encre où elle la "
			"trouve.", ["main_gauche"], 0.1, {"Int": 5, "Cha": 4}, "sort:pacte_de_sang_noir", {"Int": 35},
			categorie="catalyseur", bonus_pm=14, bonus_pv=-8, effets={"canalisation": 3}),
		piece("cle_de_l_abime", "Clé de l'abîme", "🗝️",
			"Longue et lourde comme une masse d'armes. L'anneau tient dans la main, le panneton fait le reste. Personne ne sait quelle porte "
			"elle ouvre. Celui qui l'a gardée a essayé une fois.", ["main_droite"], 4.0, {"F": 5, "Vol": 3, "Ag": -3},
			"competence:haleine_de_l_abime", {"F": 35}, categorie="arme", tags=["cac", "lourde"], portee=1, restriction={"F": 30},
			bonus_degats=6, bonus_degats_dice=8, bonus_pv=6),
		piece("plaidoyer_de_belial", "Plaidoyer de Bélial", "📜",
			"Un rouleau scellé, le seul que Bélial n'ait jamais prononcé. Il convaincrait n'importe qui, à commencer par qui le "
			"tient.", ["main_gauche"], 0.3, {"Cha": 5, "Int": 5, "R": -4}, "competence:paradoxe", {"Cha": 35},
			categorie="catalyseur", bonus_pm=14, effets={"canalisation": 3}),
		piece("epee_au_fiel", "Épée au fiel", "🗡️",
			"Une lame étroite, grise, givrée au talon. Une goutte noire pend à la pointe et ne tombe pas. C'est la même depuis le "
			"début.", ["main_droite"], 1.6, {"Ag": 4, "Vol": 4, "Cha": -4}, "competence:marque_de_mort", {"Vol": 35},
			categorie="arme", tags=["cac", "tranchant"], portee=1, restriction={"Ag": 30}, bonus_degats=5, bonus_degats_dice=8,
			effets={"regen_pv": -3, "duree": 3}),
		piece("manteau_des_quatre_vents", "Manteau des quatre vents", "🌬️",
			"Safran, à quatre pans, et chacun se soulève de son côté. Il faut les appeler par leur nom. Il protège du froid, à "
			"condition de ne vexer personne.", ["epaules"], 0.8, {"Int": 5, "Ag": 4, "R": -3}, "sort:ailes_du_roi_des_vents",
			{"Int": 35}, tags=["armure_tissu"], bonus_pm=10, effets={"canalisation": 2, "esquive": 1}),
		piece("capuchon_de_lucifugus", "Capuchon de Lucifugus", "🌑",
			"Un capuchon de bure épaisse, des sceaux cousus dans la doublure. Il reste de la nuit au fond. Personne ne vous "
			"regarde dans les yeux.", ["tete"], 0.7, {"R": 5, "Int": 4, "Cha": -4}, "competence:pas_de_l_ombre", {"R": 30},
			tags=["armure_tissu"], bonus_pa=2, bonus_pv=8, effets={"esquive": 2, "canalisation": 1}),
		{"_id": TEMOIGNAGE, "type": "item", "nom": "Témoignage d'en bas", "sous_categorie": "", "icon": "🗒️",
		 "description": "Une feuille pliée en quatre, écrite de votre main sous la dictée d'un détenu de l'Enfer. Rien n'y est corrigé. "
						"Aélis de Montfaucon les recueille, au seuil de l'Hekla.",
		 "rarete": "rare", "categorie": "document", "slots": [], "poids": 0.05, "tags": ["quete", "hekla"]},
	]


# ---------------------------------------------------------------------------------------------
# Lieux, salles, donjons, liens
# ---------------------------------------------------------------------------------------------

# zone → (label, texte, présence du démon, nom et description du donjon)
TEXTES = {
	"asmodee": ("Les chambres du vent",
		"Des salles rondes creusées dans la falaise, là où le vent n'entre pas. Des soieries passées, des coussins éventrés, un trône "
		"sur trois marches. On rit quelque part, toujours dans la salle d'à côté.",
		"Un roi cornu, assis en travers de son trône.", "La cour d'Asmodée",
		"À l'écart du deuxième cercle : des chambres où le vent n'entre pas."),
	"belzebuth": ("Le charnier aux mouches",
		"Un temple du Levant, bâti dans la fange. Les colonnes tiennent encore ; les bas-côtés débordent d'os. Au fond, "
		"un socle sans dieu. Le bourdonnement remplit tout, puis s'arrête quand vous avancez.",
		"Un géant barbu, debout à côté du socle.", "Le temple aux mouches",
		"À l'écart du troisième cercle : un temple dont le dieu est descendu du socle."),
	"mammon": ("La salle des coffres",
		"Des rangées de coffres, à perte de lampe. Une balance d'or, un registre ouvert. Il fait tiède, et certains couvercles se soulèvent un "
		"peu, régulièrement, comme on respire.",
		"Un vieillard doré, courbé sur une balance.", "Le trésor de Mammon",
		"À l'écart du quatrième cercle : ce à quoi ils tenaient."),
	"leviathan": ("Les basses eaux du Styx",
		"La grotte descend jusqu'à une nappe noire qui ne reflète rien. Une barque pourrit sur les galets. Au large, deux bancs de sable gris que "
		"l'on jurerait avoir vus ailleurs un instant plus tôt.",
		"L'eau noire, trop immobile.", "Les basses eaux", "À l'écart du cinquième cercle : l'eau d'avant les noms."),
	"astaroth": ("Les rues de Dité",
		"Derrière les portes de fer, une ville. Des toits rouges, des rues droites, des volets clos, et pas un cri. Au carrefour, quatre braseros "
		"entourent un piédestal vide. Une lampe est allumée au pied.",
		"Une silhouette vêtue d'une peau de lion, près d'une lampe à huile.", "La place sans statue",
		"À l'écart du sixième cercle : la ville derrière les portes de Dité."),
	"mephistopheles": ("Le chœur renversé",
		"Une église blanche, la tête en bas : on marche sous ses voûtes. Les colonnes couchées, les bancs en vrac. À la place de "
		"l'autel, une arche brisée d'où coule une lumière bleue. Il en vient une odeur d'herbe mouillée.",
		"Un homme mince, en noir, qui taille une plume.", "Le chœur renversé",
		"À l'écart du sixième cercle : une église à l'envers, et la porte par où l'on sent la pluie."),
	"abaddon": ("Le camp des légions",
		"Une palissade dans le sable brûlant, des tentes noires au cordeau, des râteliers pleins. Pas un soldat dehors. Au centre, un puits "
		"fermé d'une grille.",
		"Une sentinelle en écailles noires, dos au puits.", "Le camp d'Abaddon",
		"À l'écart du septième cercle : des légions qu'on fait lever chaque matin."),
	"belial": ("La loge des destinées",
		"Un amphithéâtre de rayonnages, des milliers de rouleaux jusqu'à la voûte, un sol rouge et lustré. Au fond, une estrade, un bureau, "
		"un fauteuil. On a préparé un siège en face. Il est à votre hauteur.",
		"Un avocat aux pieds nus, sur l'estrade.", "La loge des destinées",
		"À l'écart du huitième cercle : les dossiers de ceux qu'on a mis en route."),
	"samael": ("La galerie du froid",
		"Un couloir de glace, haut comme une nef. Des formes prises dans les parois, debout, qui attendent leur tour. Au milieu, trois marches "
		"et un trône blanc. Il n'y a personne dessus.",
		"Un ange gris, un bandeau de glace sur les yeux, devant un trône vide.", "Le trône de la galerie",
		"À l'écart du neuvième cercle : un trône que l'on se dispute par lettres."),
	"paimon": ("La clairière des musiciens",
		"Les arbres s'écartent. Des bancs de pierre, en rangs ; dans les branches, des cloches, des gongs, des trompes. Un orchestre joue, "
		"et il n'y a pas de musiciens.",
		"Un roi en robe safran, une règle à la main, devant des bancs vides.", "La leçon de Paimon",
		"À l'écart du septième cercle : une école où l'on arrive toujours en retard."),
	"lucifugus": ("La chancellerie sans lampes",
		"Des bureaux taillés dans la roche, des piles de papiers jusqu'au plafond. Aucune lampe. On entend des plumes, des tampons, une "
		"page que l'on tourne. Tout s'arrête à votre pas, puis reprend.",
		"Une masse encapuchonnée derrière une table, le bras devant les yeux.", "La chancellerie",
		"À l'écart du huitième cercle : l'administration de l'Enfer, qui n'a pas besoin d'y voir."),
}
# Postes des témoins postés dans les zones neuves.
CASES_FAUST = [(7, 9), (8, 9), (9, 9), (7, 10), (8, 10), (9, 10)]
CASES_VERRINE = [(2, 1), (3, 1), (2, 2), (3, 2), (2, 3), (3, 3)]


def presence_du_demon(cle, nom, description):
	"""Deux entrées du même PNJ : à son poste, puis à terre dans la visite même de sa défaite (`pnj_present` est tiré à
	l'ENTRÉE, l'affichage relit les conditions)."""
	sid, _z, pid, *_r, cases = GARDIENS[cle]
	debout = present(pid, nom, description, [poste(cle)], cases)
	a_terre = present(pid, nom, "À terre, et qui vous regarde.",
					  [{"combat_gagne": {"lieu": sid}},
					   {"gardien_a_son_poste": {"lieu": sid, "attendu": False}}], cases)
	return [debout, a_terre]


def les_lieux():
	sortie = []
	for cle, (_sid, zone, _pid, *_r) in GARDIENS.items():
		label, texte, qui, *_ = TEXTES[cle]
		nom = NOMS[cle]
		pnj = presence_du_demon(cle, nom, qui)
		if zone == CHOEUR:
			pnj.append(present(FAUST, "Faust", "Un vieillard au milieu de ses livres, un contrat sur les genoux.", None, CASES_FAUST))
		if zone == RUES:
			pnj.append(present(VERRINE, "Verrine", "Un œil, dans l'entrebâillement d'une porte.", None, CASES_VERRINE))
		d = H.espace(zone, label, texte, ["enfer", "interieur"], pnj=pnj)
		d["musique"], d["musique_volume"] = MUSIQUES[zone], VOLUME_MUSIQUE
		d["zone_influences"] = [{"x": 15, "y": 9, "w": 30, "h": 18, "rot": 0, "forme": "rectangle", "zone": ZONE_DANGER,
								 "bbox": {"x_min": 0.0, "x_max": 30.0, "y_min": 0.0, "y_max": 18.0}}]
		d["rencontres"] = [{"espece": _E + e, "zones": [ZONE_DANGER]} for e in RENCONTRES[zone]]
		d["profil_weights"] = dict(PROFILS)
		sortie.append(d)
	sortie.append(H.lieu(PORTAIL, "Derrière le portail de Jumièges",
		"Sous l'arche, un pas suffit. D'un côté, l'herbe, la pluie grise, des colonnes sans toit. De l'autre, les mêmes colonnes, "
		"la tête en bas. L'air tremble entre les deux, comme au-dessus d'un feu.",
		parent=ABBAYE, image=IMAGE_PORTAIL,
		acces={"cycle": 1, "refus": "Sous l'arche, l'herbe est chaude. Il n'y a rien derrière que le reste de l'abbaye. Vous en "
									"faites le tour deux fois.",
			   "conditions": [{"lieu_visite": {"lieu": CHOEUR}}]}))
	return sortie


NOMS = {"asmodee": "Asmodée", "belzebuth": "Belzébuth", "mammon": "Mammon", "leviathan": "Léviathan", "astaroth": "Astaroth",
		"mephistopheles": "Méphistophélès", "abaddon": "Abaddon", "belial": "Bélial", "samael": "Samaël", "paimon": "Paimon",
		"lucifugus": "Lucifugus"}
IMAGE_PORTAIL = "portail_du_choeur01.webp"

# Témoins postés sur des cartes déjà en base : (lieu, PNJ, nom, description, cases).
TEMOINS_EN_BASE = (
	(CORNICHES, PAOLO, "Paolo et Francesca", "Deux ombres enlacées, que le vent fait tourner.",
	 [(20, 5), (21, 5), (19, 6), (20, 6), (21, 6), (22, 6)]),
	(PONTS, ULYSSE, "Ulysse", "Une flamme à deux pointes, arrêtée au bord du pont.", [(8, 10), (9, 10), (10, 10), (11, 10)]),
	(DESERT, SISYPHE, "Sisyphe", "Un homme adossé à un rocher, qui souffle.", [(22, 1), (23, 1), (24, 1), (23, 2), (24, 2)]),
	(ACHERON, ORPHEE, "Orphée", "Un homme assis face à l'eau, une lyre brisée sur les genoux.",
	 [(10, 12), (11, 12), (10, 13), (11, 13), (12, 13)]),
)


def poster_temoins(par_id):
	"""Une entrée de présence ajoutée à chaque carte en base ; tout le reste du lieu est gardé tel quel."""
	sortie = []
	for lid, pid, nom, description, cases in TEMOINS_EN_BASE:
		doc = sans_rev(par_id[lid])
		cells = H.grille_de(par_id, lid).get("cells")
		libres = [c for c in cases if cells[c[1]][c[0]] == 1]
		assert libres, f"{pid} : aucune case libre sur {lid}"
		doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") != pid] + [present(pid, nom, description, None, libres)]
		sortie.append(doc)
	return sortie


def les_salles():
	tags = ["donjon", "enfer"]
	sortie = []
	for cle in GARDIENS:
		label, _t, _q, donjon, description = TEXTES[cle]
		sortie.append(H.salle(cle, f"{NOMS[cle]} — {label}", tags + (["eau"] if cle == "leviathan" else
																	  ["glace"] if cle == "samael" else [])))
		d = H.donjon(cle, donjon, description)
		d["musique"] = "demon lord.mp3" if d["niveau_min"] >= 6 else "demonium.mp3"
		sortie.append(d)
	return sortie


def les_liens():
	entrees = {z[0]: z[3] for z in ZONES}
	return [lien(source, case, bouton, zone, retour, pos_b=entrees[zone])
			for zone, _i, _g, _e, source, case, bouton, retour in ZONES] + [
		lien(CHOEUR, (14, 4), "Passer sous l'arche bleue", PORTAIL, "Redescendre sous l'arche", type_="portail"),
		lien(PORTAIL, (0, 0), "Sortir dans l'abbaye en ruine", ABBAYE, "Passer sous l'arche du chœur", type_="portail"),
	]


# ---------------------------------------------------------------------------------------------
# Assemblage
# ---------------------------------------------------------------------------------------------

RELUS = (SEUIL, LUCIFER) + tuple(t[0] for t in TEMOINS_EN_BASE)
REQUIS = RELUS + (AELIS, ABBAYE, ZONE_DANGER, _E + "leviathan") + tuple(z[4] for z in ZONES)


def generer(par_id, rangs_fn=None):
	manquants = [i for i in REQUIS if i not in par_id]
	manquants += sorted({_E + e for es in RENCONTRES.values() for e in es if _E + e not in par_id})
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	relus = [seuil(par_id[SEUIL]), lucifer(par_id[LUCIFER])] + poster_temoins(par_id)
	neufs = (les_lieux() + les_demons() + les_petits() + [aelis_temoins(par_id[AELIS])] + les_salles() + les_liens() + les_objets())
	neufs = H.garder_grilles_de_la_base(H.garder_portes_de_la_base(H.garder_lieux_de_la_base(neufs, par_id), par_id), par_id)
	return avec_debouches(M.docs_monstres(par_id, rangs_fn)) + relus + neufs


def avec_debouches(docs):
	"""Chaque relique porte déjà son bloc de fabrication (dev/grands_demons_table.py) : un seul fichier à importer."""
	import gen_fabrication_matieres as gfm
	return [(gfm.a_ecrire_depuis(gfm.MATIERES[d["_id"]], d) or d) if d["_id"].startswith("item:") else d for d in docs]


def _atteignables(cells, depart):
	vus, file_ = {depart}, [depart]
	while file_:
		x, y = file_.pop()
		for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
			if 0 <= b < len(cells) and 0 <= a < len(cells[b]) and cells[b][a] == 1 and (a, b) not in vus:
				vus.add((a, b))
				file_.append((a, b))
	return vus


def fautes_de_cartes(docs):
	"""Chaque PNJ et chaque porte d'une zone neuve s'atteignent À PIED depuis l'entrée (l'exploration n'admet que 1)."""
	fautes = []
	entrees = {z[0]: z[3] for z in ZONES}
	portes = [(n["lieu"], tuple(n["pos"])) for d in docs if d.get("type") == "connection" for n in d["nodes"]]
	par = {d["_id"]: d for d in docs}
	for d in docs:
		if d["_id"] not in entrees:
			continue
		cells = H.grille_de(par, d["_id"])["cells"]      # portée par la salle du démon (`modele`)
		pied = _atteignables(cells, entrees[d["_id"]])
		if cells[entrees[d["_id"]][1]][entrees[d["_id"]][0]] != 1:
			fautes.append(f"{d['_id']} : entrée hors du sol")
		for lid, pos in portes:
			if lid == d["_id"] and pos not in pied:
				fautes.append(f"{lid} : porte {pos} inaccessible")
		for e in d["pnj"]:
			hors = [c for c in e.get("cases") or [] if tuple(c) not in pied]
			if hors:
				fautes.append(f"{d['_id']} : {e['nom']} hors d'atteinte en {hors}")
	return fautes


def fautes_images(docs):
	fautes = []
	for d in docs:
		attendus = {"lieu": [(d.get("image"), ("towns", "battle_maps", "maps"))],
					"pnj": [(d.get("portrait"), ("pnj",))], "espece": [(d.get("image"), ("monsters",))]}.get(d.get("type"), [])
		attendus += [(e.get("portrait"), ("pnj",)) for e in d.get("pnj") or []] if d.get("type") == "lieu" else []
		for nom, dossiers in attendus:
			if not nom or not any(os.path.exists(os.path.join(RESSOURCES, x, nom)) for x in dossiers):
				fautes.append(f"{d['_id']} : image {nom} absente de {'/'.join(dossiers)}")
	return fautes


def fautes_objets(docs, par_id):
	"""Tout pouvoir accordé existe ; toute pièce tient dans le palier 5, contrepartie déduite, sans dépasser un trophée."""
	import gen_fabrication_matieres as gfm
	bas, _haut = gfm.PALIERS[5]["budget"]
	plafond = max(gfm.score_matiere(d) for d in par_id.values()
				  if d.get("type") == "item" and d.get("rarete") == "legendaire" and d.get("slots"))
	fautes = []
	for d in docs:
		if d.get("type") != "item" or not d.get("slots"):
			continue
		fautes += [f"{d['_id']} : {c['id']} absent" for c in d.get("competences") or [] if c["id"] not in par_id]
		score = gfm.score_matiere(d)
		if not bas <= score <= plafond:
			fautes.append(f"{d['_id']} : score {score:g} hors de {bas}-{plafond:g}")
	return fautes


def controler(docs, par_id):
	return (V.controler(docs, par_id) + H.controler_portes(docs, par_id) + fautes_de_cartes(docs) + fautes_images(docs)
			+ fautes_objets(docs, par_id))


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
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
