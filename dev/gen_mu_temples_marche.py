#!/usr/bin/env python
# dev/gen_mu_temples_marche.py
# Mu-la-Centrale : les cinq grands édifices, le marché du Dôme étoffé, la Guilde des Cristalliers, les
# cristaux de couleur et leurs ateliers (demande du 28/11/2026).
# Lore : docs/lore/cites/20261128_mu_temples_marche_et_ateliers.md (arbitrages de l'Auteur, 28/11).
#
#   Édifices (portes sur la carte 88 × 48, cases praticables reliées au seuil — vérifié)
#     Institut des Architectes (géant de gauche)  : lieu:institut_de_mu EXISTE, sa porte est DÉPLACÉE
#     Conseil et Templiers de Mu (géant de droite)
#     Siège d'Uanna (fond)                        : FERMÉ pendant tout le séjour (lore : « pas encore en jeu »)
#     Siège d'Enmebulugga (dôme de droite)        : cristallerie ; la Salle des Harmoniques s'y ouvre
#     Temple de Tangaroa (petit, deux bassins)
#   Ateliers : cristallerie_de_mu · salle_des_harmoniques (recettes propres, `lieu_categorie` littérale) ;
#     Forge de résonance = `armurerie` + tag `sur_mesure` ; Atelier d'artefacts = `laboratoire_d_alchimie` +
#     tag `sur_mesure` (les cristaux y entrent par leurs tags `fabrication_*`, sans recette ni code neufs).
#
#   ⚠️ NON FAIT, faute de matière en base : l'atelier de verre et de vasques (aucun item sable / verre ; la
#   vasque n'a aucun effet de jeu — c'est un récit). Les stands d'armurier, de bijoutier, de changeur et de
#   poissonnier ne vendent rien : aucune marchandise adaptée n'existe en base (pas de poisson, pas de bijou
#   de série à prix) ; ils renseignent et renvoient à la forge et aux Cristalliers.
#
#   ⚠️ GRILLE DE PRIX des cristaux (cuivre ; 1 or = 10 000 cu ; ancrages : argent 20 ag = 2 000, cristal jaune
#   1 or, mithril 4 or, orichalque 9 or, adamantite 20 or) :
#       jaune (existant, Kahu)        10 000   1 or     (inchangé)
#       bleu / vert / rouge           30 000   3 or     palier 3 — vendus au stand d'Aria, fabriqués au Siège
#       blanc irisé                   60 000   6 or     palier 4 — fabriqué au Siège seulement
#       composés (inertie, mémoire,   90 000   9 or     palier 4 — Salle des Harmoniques (= orichalque)
#         aurore, brume)
#       concorde (rouge+bleu+vert)   200 000  20 or     palier 5 — Salle des Harmoniques (= adamantite)
#       doré                         350 000  35 or     palier 5 — corail vivant + 2 jaunes ; au-dessus de l'adamantite
#       branche de corail vivant   150 000  15 or    vendue par Te Awhina aux seuls Maîtres (descente faite)
#   Un cristal simple coûte ≈ 1 jaune + du corail mort (≈ 10 100 cu) : ×3 à la revente, moins que la marge de
#   transformation du jeu (×5). Un composé vaut un peu plus que ses deux composantes (60 000 → 90 000).
#   Le facteur de `valeur` et la rareté PRODUITE suivent les paliers de dev/gen_fabrication_matieres.py,
#   contrôlés par `erreurs_de_budget` avant tout fichier.
#
#   ⚠️ UNE SEULE ENTRÉE POSÉE À LA MAIN : la porte de l'Institut (retouche), le marché (PNJ ajoutés). Tout le
#   reste est neuf. DELTA seul (CLAUDE.md §18), régénération idempotente.
#
#   Images à livrer (WebP, comme les quêtes de Mu) : voir IMAGES_LIEUX et PORTRAITS.
#
# Usage : python dev/gen_mu_temples_marche.py [jsons/telluris-dump-….json]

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


V = _charger("gen_vestiges_premier_passage")
F = _charger("gen_fabrication_matieres")
choix, noeud, sans_rev, entree_pnj, pnj_doc = V.choix, V.noeud, V.sans_rev, V.entree_pnj, V.pnj_doc

SORTIE = os.path.join(RACINE, "jsons", "mu_temples_marche_ateliers_a_importer.json")

MU = "lieu:mu"
SEUIL_POS = (45, 24)
MARCHE = "lieu:marche_du_dome"
INSTITUT = "lieu:institut_de_mu"
LIEN_INSTITUT = "link:institut_de_mu_to_mu"

Q_CONFIANCE = "quete:confiance_qui_se_merite"
Q_DESCENTE = "quete:la_descente_de_mu"
Q_UANNA = "quete:le_siege_d_uanna"   # écrite par dev/gen_siege_d_uanna.py, qui réécrit aussi la barrière du siège

# ── Lieux neufs ──
CONSEIL = "lieu:conseil_et_templiers_de_mu"
UANNA = "lieu:siege_d_uanna_de_mu"
ENMEBULUGGA = "lieu:siege_d_enmebulugga_de_mu"
HARMONIQUES = "lieu:salle_des_harmoniques_de_mu"
TANGAROA = "lieu:temple_de_tangaroa_de_mu"
FORGE = "lieu:forge_de_resonance_de_mu"
ARTEFACTS = "lieu:atelier_d_artefacts_de_mu"

# Portes sur la grille de Mu (16 px par case sur mu_capital.webp, 1408 × 768) : la case praticable
# reliée au seuil la plus proche du pied de chaque édifice sur l'image. Alignées le 21/12/2026 sur les positions
# retouchées en base depuis l'éditeur (entre parenthèses : celles d'origine de ce générateur).
PORTES = {
	INSTITUT: (37, 21),      # géant de gauche (34, 23) ; à l'origine (44, 20), au pied du temple du fond
	CONSEIL: (50, 20),       # géant de droite (55, 22)
	UANNA: (43, 16),         # temple du fond (44, 17)
	ENMEBULUGGA: (61, 25),   # dôme de droite, au bord de la bulle (60, 29)
	TANGAROA: (23, 27),      # petit temple aux deux bassins, au bord de la bulle (25, 31)
	FORGE: (28, 24),         # (50, 27), près du marché
	ARTEFACTS: (57, 30),     # (56, 31) d'avant : case isolée par l'eau du canal (21/12) ; quai du même édifice
}

IMAGES_LIEUX = {
	CONSEIL: "conseil_et_templiers_de_mu01.webp",
	UANNA: "siege_d_uanna_de_mu01.webp",
	ENMEBULUGGA: "siege_d_enmebulugga_de_mu01.webp",
	HARMONIQUES: "salle_des_harmoniques_de_mu01.webp",
	TANGAROA: "temple_de_tangaroa_de_mu01.webp",
	FORGE: "forge_de_resonance_de_mu01.webp",
	ARTEFACTS: "atelier_d_artefacts_de_mu01.webp",
}

# ── Cristaux ──
JAUNE = "item:cristal_de_mana_jaune"
BLEU, VERT, ROUGE = "item:cristal_de_mana_bleu", "item:cristal_de_mana_vert", "item:cristal_de_mana_rouge"
BLANC = "item:cristal_de_mana_blanc_irise"
INERTIE, MEMOIRE = "item:cristal_compose_d_inertie", "item:cristal_compose_de_memoire"
AURORE, BRUME = "item:cristal_compose_d_aurore", "item:cristal_compose_de_brume"
CONCORDE = "item:cristal_de_concorde"
DORE = "item:cristal_de_mana_dore"
VIVANT = "item:branche_de_corail_de_mana_vivant"

CAT_CRISTALLERIE = "cristallerie_de_mu"
CAT_HARMONIQUES = "salle_des_harmoniques"

# ── PNJ ──
NGAIO, RURU, MAREIKURA = "pnj:ngaio_au_marche", "pnj:ruru_aperahama", "pnj:mareikura_tuhoe"
PANIA, IHAKA, AROHA = "pnj:pania_whetu", "pnj:ihaka_pounamu", "pnj:aroha_tawhiri"
ARIA, RONGO, KERI = "pnj:aria_koputai", "pnj:rongo_matiu", "pnj:keri_wharepapa"
MARAMA, AWHINA = "pnj:marama_turei", "pnj:te_awhina"
TUTANEKAI, HOHEPA = "pnj:tutanekai_rakau", "pnj:hohepa_turanga"
TUWHARE, HINEMOANA = "pnj:tuwhare_ihimaera", "pnj:hinemoana_veilleuse"

PORTRAITS = {
	NGAIO: "jardiniere_nain_f_marche_du_dome01.webp",
	RURU: "poissonnier_humain_m_marche_du_dome01.webp",
	MAREIKURA: "herboriste_humain_f_marche_du_dome01.webp",
	PANIA: "bijoutiere_elfe_f_marche_du_dome01.webp",
	IHAKA: "changeur_humain_m_marche_du_dome01.webp",
	AROHA: "courtiere_hobbit_f_marche_du_dome01.webp",
	ARIA: "cristalliere_elfe_f_marche_du_dome01.webp",
	RONGO: "maitre_cristallier_elfe_m_siege_enmebulugga01.webp",
	KERI: "fondeur_ogre_m_siege_enmebulugga01.webp",
	MARAMA: "accordeuse_humain_f_siege_enmebulugga01.webp",
	AWHINA: "gardienne_du_corail_humain_f_salle_des_harmoniques01.webp",
	TUTANEKAI: "armurier_nain_m_forge_de_resonance01.webp",
	HOHEPA: "artificier_hobbit_m_atelier_d_artefacts01.webp",
	TUWHARE: "maitre_de_seance_humain_m_conseil_de_mu01.webp",
	HINEMOANA: "veilleuse_elfe_f_temple_de_tangaroa01.webp",
}

# ---------------------------------------------------------------------------------------------
# Cristaux : items, grille de prix, propriétés de fabrication
# ---------------------------------------------------------------------------------------------

AR, CA, CO = F.TAG_ARME, F.TAG_CATALYSEUR, F.TAG_CONSOMMABLE
ARMURE = F.TAG_ARMURE

# id → (nom court, icône, palier, modificateurs, tags, prix en cuivre, description)
CRISTAUX = {
	BLEU: ("bleu", "💙", 3, {"bonus_pm": 6, "bonus": {"Int": 2}, "effets": {"canalisation": 1}}, [ARMURE, CA], 30000,
		   "Éclat de mana bleu, froid comme une eau profonde. Les cristalliers de Mu y entendent le flux du mana, "
		   "celui qu'Enmedugga suit dans la bulle."),
	VERT: ("vert", "💚", 3, {"bonus_pv": 6, "bonus": {"R": 1, "Vol": 1}, "effets": {"regen_pv": 1, "pv": 5}},
		   [ARMURE, CA, CO], 30000,
		   "Éclat de mana vert, tiède, qui bat comme un pouls. On le dit fait de ce que la mer garde vivant ; "
		   "c'est le siège d'Enmegalamma qui l'a nommé."),
	ROUGE: ("rouge", "❤️", 3, {"bonus_degats": 3, "bonus_pa": 3, "bonus": {"F": 1}}, [AR, ARMURE], 30000,
			"Éclat de mana rouge, lourd dans la main. Ce que An-Enlilda protège, il le durcit ; les armuriers de Mu "
			"le sertissent sur le tranchant comme sur la cuirasse."),
	BLANC: ("blanc irisé", "🤍", 4, {"bonus_pm": 4, "bonus": {"Ag": 2, "Int": 2}, "effets": {"esquive": 2, "canalisation": 2}},
			[ARMURE, CA], 60000,
			"Éclat de mana blanc aux reflets de nacre, qui change de teinte selon l'heure du dôme. Uanna y lit les "
			"seuils, Utuabzu le temps ; aucun cristallier n'explique pourquoi il ne se fabrique qu'au Siège."),
	INERTIE: ("d'inertie", "🔶", 4, {"bonus_degats": 3, "bonus_pa": 3, "bonus_pm": 4, "bonus": {"Vol": 2}},
			  [AR, ARMURE, CA], 90000,
			  "Rouge et bleu fondus dans l'ordre : le cristal tient ce qu'on lui demande de tenir, et ne bouge plus "
			  "que lorsqu'on le décide. Composé de la Salle des Harmoniques."),
	MEMOIRE: ("de mémoire", "🔷", 4, {"bonus_pv": 8, "bonus": {"Int": 2, "Vol": 2}, "effets": {"regen_pm": 1, "canalisation": 1}},
			  [ARMURE, CA], 90000,
			  "Vert et blanc fondus dans l'ordre : le cristal se souvient de ce qu'on lui a fait, et le rend avec "
			  "intérêts. Composé de la Salle des Harmoniques."),
	AURORE: ("d'aurore", "🔸", 4, {"bonus_degats": 3, "bonus_cc": 2, "bonus_pv": 6, "bonus": {"F": 1, "V": 1}},
			 [AR, ARMURE], 90000,
			 "Rouge et vert fondus dans l'ordre : un éclat chaud, qui blesse et referme à la fois. Composé de la "
			 "Salle des Harmoniques."),
	BRUME: ("de brume", "🔹", 4, {"bonus_pm": 8, "bonus": {"Int": 2}, "effets": {"esquive": 2, "canalisation": 2}},
			[ARMURE, CA], 90000,
			"Bleu et blanc fondus dans l'ordre : le cristal laisse passer ce qu'on lui jette. Composé de la Salle des "
			"Harmoniques."),
	CONCORDE: ("de concorde", "🔮", 5, {"bonus_degats": 4, "bonus_pa": 3, "bonus_pm": 8, "bonus_pv": 6, "bonus": {"Vol": 2}},
			   [AR, ARMURE, CA], 200000,
			   "Rouge, bleu et vert accordés d'un seul souffle. Les Maîtres de la Salle des Harmoniques n'en font "
			   "qu'un par saison, et refusent de dire pourquoi."),
	DORE: ("doré", "🌟", 5, {"bonus_pm": 8, "bonus_pv": 8, "bonus": {"Int": 2, "Vol": 2},
							  "effets": {"regen_pm": 1, "regen_pv": 1}},
		   [ARMURE, CA], 350000,
		   "Un cristal d'or pâle né d'un corail vivant, que nul n'a vu se consumer. Enmebulugga le tient pour une "
		   "promesse faite à la bulle ; les Sages ne l'ont jamais mis en vente."),
}

# Tailles : les modificateurs des composés ne sont fabriqués qu'à la Salle des Harmoniques, en la présence de
# Te Awhina ; ils NE SONT PAS en vente.
EN_VENTE_ARIA = (BLEU, VERT, ROUGE)

# Composés ouverts à la COMMANDE de la Salle (tag `commandable`, 20/12/2026 : delta seul
# dev/gen_cristaux_composes_commandables.py) ; le doré reste fermé.
COMMANDABLES = (INERTIE, MEMOIRE, AURORE, BRUME, CONCORDE)

# Nom de l'item et fragment ajouté au nom d'une PIÈCE fabriquée (« Épée longue … au cristal rouge »).
NOMS_ITEM = {
	BLEU: ("Cristal de mana bleu", "au cristal bleu"),
	VERT: ("Cristal de mana vert", "au cristal vert"),
	ROUGE: ("Cristal de mana rouge", "au cristal rouge"),
	BLANC: ("Cristal de mana blanc irisé", "au cristal irisé"),
	INERTIE: ("Cristal composé d'inertie", "au cristal d'inertie"),
	MEMOIRE: ("Cristal composé de mémoire", "au cristal de mémoire"),
	AURORE: ("Cristal composé d'aurore", "au cristal d'aurore"),
	BRUME: ("Cristal composé de brume", "au cristal de brume"),
	CONCORDE: ("Cristal de concorde", "de concorde"),
	DORE: ("Cristal de mana doré", "doré"),
}


def matieres_table():
	"""La table de matières au format de dev/gen_fabrication_matieres.py (pour la contrôler et en tirer le bloc)."""
	return {iid: F._matiere(NOMS_ITEM[iid][1], palier, mods, tags)
			for iid, (_n, _i, palier, mods, tags, _p, _d) in CRISTAUX.items()}


def items_cristaux():
	table = matieres_table()
	docs = []
	for iid, (_n, icone, palier, _mods, _tags, prix, desc) in CRISTAUX.items():
		entree = table[iid]
		docs.append({
			"_id": iid, "type": "item", "nom": NOMS_ITEM[iid][0], "icon": icone, "description": desc,
			"categorie": "composant", "sous_categorie": "cristal", "rarete": F.PALIERS[palier]["rarete"],
			"slots": [], "poids": 0.1,
			"tags": list(entree["tags"]) + (["commandable"] if iid in COMMANDABLES else []), "valeur": [{"cu": prix}],
			"fabrication": F.bloc_fabrication(entree)})
	docs.append({
		"_id": VIVANT, "type": "item", "nom": "Branche de corail de mana vivant", "icon": "🪸",
		"description": "Une branche de corail de mana abyssal encore vivante, dans l'eau des abysses d'une vasque de "
					   "verre. Hors de la bulle, elle meurt en quelques heures ; à Mu, elle suffit à faire ce que le "
					   "cristal jaune ne sait pas faire.",
		"categorie": "composant", "sous_categorie": "corail", "rarete": "legendaire", "slots": [], "poids": 0.5,
		"tags": ["mu"], "valeur": [{"cu": 150000}]})
	return docs


def controler_cristaux():
	table = matieres_table()
	fautes = F.erreurs_de_budget(table) + F.effets_mal_diriges(table) + F.erreurs_de_forme(
		{k: F.bloc_fabrication(v) for k, v in table.items()})
	return fautes


# ---------------------------------------------------------------------------------------------
# Recettes (lieu_categorie littérale ; objet_final SANS préfixe item:)
# ---------------------------------------------------------------------------------------------

def _recette(cat, produit, *matieres):
	slug = produit.split(":", 1)[1]
	return {"_id": f"recette:{cat}_{slug}", "type": "recette", "lieu_categorie": cat, "objet_final": slug,
			"quantite_produite": 1, "matieres_premieres": [{"item": i, "quantite": q} for i, q in matieres]}


def recettes():
	nacre, corail, perles, sang, feves = "item:Nacre", "item:Corail", "item:perles", "item:sang", "item:Feves_de_carreau"
	return [
		# Siège d'Enmebulugga : fusion d'un cristal jaune et de corail mort (le corail vivant ne sert qu'au doré).
		_recette(CAT_CRISTALLERIE, BLEU, (JAUNE, 1), (nacre, 2)),
		_recette(CAT_CRISTALLERIE, VERT, (JAUNE, 1), (corail, 2), (feves, 1)),
		_recette(CAT_CRISTALLERIE, ROUGE, (JAUNE, 1), (corail, 2), (sang, 1)),
		_recette(CAT_CRISTALLERIE, BLANC, (JAUNE, 1), (perles, 2), (nacre, 1)),
		# Salle des Harmoniques : deux ou trois couleurs fondues dans l'ordre.
		_recette(CAT_HARMONIQUES, INERTIE, (ROUGE, 1), (BLEU, 1)),
		_recette(CAT_HARMONIQUES, MEMOIRE, (VERT, 1), (BLANC, 1)),
		_recette(CAT_HARMONIQUES, AURORE, (ROUGE, 1), (VERT, 1)),
		_recette(CAT_HARMONIQUES, BRUME, (BLEU, 1), (BLANC, 1)),
		_recette(CAT_HARMONIQUES, CONCORDE, (ROUGE, 1), (BLEU, 1), (VERT, 1)),
		_recette(CAT_HARMONIQUES, DORE, (VIVANT, 1), (JAUNE, 2)),
	]


# ---------------------------------------------------------------------------------------------
# Dialogues : un PNJ = accueil + sujets + éventuellement une vente
# ---------------------------------------------------------------------------------------------

def _vente_noeuds(vendu, sans_fonds, trop_charge):
	return {
		"vendu": noeud(vendu, choix("accueil", "Revenir.", "accueil"), choix("fin", "(Prendre congé.)", "fin")),
		"sans_fonds": noeud(sans_fonds, choix("accueil", "Revenir.", "accueil")),
		"trop_charge": noeud(trop_charge, choix("accueil", "Revenir.", "accueil")),
	}


def pnj(pid, nom, race, description, accueil, sujets, vocation=None, vente=None, textes_vente=None, conditions_achat=None):
	"""`sujets` : [(id, réplique du joueur, réponse du PNJ)] ; `vente` : [(item, cout_cuivre, label)]."""
	n = {}
	liste = [choix(i, rep, i) for i, rep, _ in sujets]
	for i, _, rep in sujets:
		n[i] = noeud(rep, choix("accueil", "Revenir.", "accueil"))
	services = None
	if vente:
		for item, cout, label in vente:
			kw = {}
			if conditions_achat and item in conditions_achat:
				kw["condition"] = conditions_achat[item]
			liste.append(choix("acheter_" + item.split(":", 1)[1], label, action={"service": "vente", "op": "acheter", "item": item}, **kw))
		n.update(_vente_noeuds(*textes_vente))
		services = {"vente": {"articles": [{"item": it, "cout_cuivre": c} for it, c, _ in vente],
							  "noeuds": {"fait": "vendu", "sans_fonds": "sans_fonds", "trop_charge": "trop_charge"}}}
	n["accueil"] = noeud(accueil, *liste, choix("fin", "(Prendre congé.)", "fin"))
	return pnj_doc(pid, nom, race, description, PORTRAITS[pid], n, vocation=vocation, services=services)


def pnj_neufs():
	return [
		# ── Marché : alimentation et herboristes ──
		pnj(NGAIO, "Ngaio", "nain",
			"Jardinière de la lisière : elle cultive les algues et les fougères d'eau contre la paroi de la bulle, "
			"et tient un étal le matin.",
			"Une naine sèche aux mains vertes tient un étal de légumes mouillés. Elle regarde l'eau d'un bac avant de "
			"vous regarder. « Ce que je vends est cueilli à l'aube, contre la paroi. Après, ça tourne. »",
			[("lisiere", "« La lisière, c'est loin ? »",
			  "« Au bout du quai, là où l'or du dôme tourne au vert. Ne frappez pas contre la pierre, si vous n'y "
			  "êtes pas obligé : mon équipe l'a fait toute une nuit, et ce sont des murènes qui ont répondu. »")]),
		# (21/12) Ngaio, Mareikura et Pania vendent au rayon de leur étal (ETALS, plus bas) : plus de vente par
		# dialogue ; `generer` leur greffe le tenancier de leur catégorie, dans leur voix (VOIX_TENANCIERS).
		pnj(RURU, "Rūrū Aperahama", "humain",
			"Poissonnier du marché du Dôme. Les prises sont rares, depuis que les eaux sont presque vides.",
			"Un gros homme jovial devant un étal presque vide, qui a l'air d'un deuil en train de plaisanter. « Du "
			"poisson, il y en a. Du bon marché, plus. »",
			[("vide", "« Pourquoi si peu de poisson ? »",
			  "« Une zone entière de la mer s'est vidée depuis le sacrifice du continent. Les pêcheurs l'évitent. On "
			  "dit que les instruments de mana s'y affolent, et que des silhouettes immenses passent au fond. Vous "
			  "voulez en savoir plus, voyez Tamatoa Paepae, au quai. »"),
			 ("etal", "« Rien à vendre, alors ? »",
			  "« Pas aujourd'hui. Revenez quand la mer se sera remise, ou quand quelqu'un l'aura remise pour elle. »")]),
		pnj(MAREIKURA, "Mareikura Tūhoe", "humain",
			"Herboriste du marché du Dôme, vieille, aveugle d'un œil.",
			"Une vieille femme au regard laiteux renifle l'air quand vous approchez. « Pas de mauvaise odeur. Bien. "
			"Asseyez-vous. »",
			[("corail", "« Vous broyez du corail ? »",
			  "« Du corail mort, jamais du vivant. Le vivant ne se broie pas, il s'écoute. L'Institut a des gens pour ça. »"),
			 ("pression", "« Un remède contre la pression des grands fonds ? »",
			  "« Les gens d'en haut ont la tête qui tourne les premiers jours. Du repos, de l'eau, une tisane. Rien de "
			  "plus. Ceux qui vendent autre chose vous mentent. »")]),
		# ── Marché : armuriers et bijoutiers ──
		pnj(PANIA, "Pania Whetū", "elfe",
			"Bijoutière du marché du Dôme : talismans de deuil et de mariage, bijoux sertis de corail.",
			"Une elfe élégante, des bagues à tous les doigts, ne lève pas les yeux d'un talisman qu'elle polit. « Un "
			"bijou, ça se commande. Ça ne se choisit pas dans un panier. »",
			[("couleurs", "« Vous sertissez les cristaux de couleur ? »",
			  "« Quand on me les apporte. Je sais ce que valent les couleurs : le bleu pour qui porte, le vert pour qui "
			  "soigne, le rouge pour qui frappe. Pour un cristal composé, voyez la forge : je ne fais pas les armes. »"),
			 ("rachat", "« Vous rachetez les cristaux de rebut ? »",
			  "« Un cristal de rebut n'existe pas, il existe des cristaux mal sertis. Venez me le montrer. »")]),
		pnj(TUTANEKAI, "Tūtānekai Rākau", "nain",
			"Maître de la forge de résonance de Mu : armes et armures durcies au corail mort.",
			"Un nain large, un tablier de cuir roussi, vous jauge de la tête aux pieds. « On ne forge pas ce qu'on ne "
			"sait pas porter. Qu'est-ce que vous voulez faire de vos mains ? »",
			[("resonance", "« La résonance, qu'est-ce que c'est ? »",
			  "« Un cristal qu'on sertit, c'est une couleur qui travaille avec la pièce. Le rouge durcit, le bleu "
			  "accorde, le vert referme. Je ne les fabrique pas : je les accueille. Apportez-les. »"),
			 ("envie", "« Vous aimeriez fabriquer les couleurs vous-même ? »",
			  "Il serre la mâchoire. « Je rêve de sertir autre chose que du jaune. Mais la guilde ne me prend pas, et je "
			  "ne mendie pas. Apportez-moi la couleur ; la forge fera le reste. »")]),
		# ── Marché : changeurs et courtiers ──
		pnj(IHAKA, "Ihaka Pounamu", "humain",
			"Changeur du Conseil au marché du Dôme : monnaies de la surface, quotas de corail mort.",
			"Un homme sec derrière un comptoir de pierre, un registre ouvert. « La surface a sa monnaie, Mu a la "
			"sienne : un or, ici, s'échange comme ailleurs. Mais le corail sort au compte-gouttes. »",
			[("quota", "« Les quotas de corail ? »",
			  "« Le Conseil n'aime pas qu'il en sorte trop. Un éclat de corail mort, un or, et pas plus que ce que j'ai "
			  "inscrit pour vous. Ne me demandez pas qui a acheté combien : je ne le dis qu'au Conseil. »"),
			 ("couleurs", "« Et les cristaux de couleur ? »",
			  "« Ils se vendent chez Aria Kōpūtai, au prix qu'elle fixe avec le Siège. Je ne les change pas : un cristal "
			  "est une promesse, pas une monnaie. »")]),
		pnj(AROHA, "Aroha Tāwhiri", "hobbit",
			"Courtière du marché du Dôme : elle vend et achète pour le compte des autres, met aux enchères les pièces rares.",
			"Une hobbit vive, un carnet à chaque main, vous attrape le coude. « Vous cherchez quelque chose ? Ou "
			"quelqu'un qui cherche ? Moi, je trouve les deux. »",
			[("encheres", "« Vous organisez des enchères ? »",
			  "« Pour les pièces rares : plaques d'accès, outils d'Architecte, cristaux composés quand il y en a. Je "
			  "prends ma part ; l'Institut prend la sienne. »"),
			 ("rumeur", "« Qu'est-ce qu'on dit, au marché ? »",
			  "« Que le corail vivant disparaît des bassins. Que le Siège d'Enmebulugga ne dit plus un mot depuis la "
			  "dernière lune. Que les Cristalliers ont un client dont ils ne disent pas le nom. Je vous le dis gratuitement : "
			  "la prochaine information, vous me la devrez. »")]),
		# ── Marché : le Cristallier ──
		pnj(ARIA, "Aria Kōpūtai", "elfe",
			"Tailleuse de la Guilde des Cristalliers, seul stand de la guilde au marché du Dôme : « Taille des couleurs ».",
			"Une elfe aux mains gantées et au monocle de cristal ne détourne pas les yeux d'un éclat qu'elle fait "
			"tourner sous une loupe. « Le jaune, vous le trouverez chez Kahu. Les couleurs, c'est ici. Mais une couleur, "
			"ça ne se vend pas : ça se mérite. »",
			[("guilde", "« La guilde, comment on y entre ? »",
			  "« On n'y entre pas. On vous y laisse entrer, après que vous avez rendu service à l'Institut sans qu'on "
			  "vous l'ait demandé. Au stand, je vends trois couleurs. Au Siège, il y en a d'autres. »"),
			 ("couleurs", "« À quoi servent les couleurs ? »",
			  "« Le bleu pour le flux, le vert pour le vivant, le rouge pour la force. Chaque couleur est le sceau "
			  "d'un siège des Sept. Ne me demandez pas lequel est le vôtre. »")],
			vente=[(BLEU, 30000, "Acheter un cristal de mana bleu (3 or)."),
				   (VERT, 30000, "Acheter un cristal de mana vert (3 or)."),
				   (ROUGE, 30000, "Acheter un cristal de mana rouge (3 or).")],
			textes_vente=("Elle enveloppe {objet} dans un linge noir. « {prix}. Portez-le à la forge, pas dans votre poche. »",
						  "« Pas assez. Une couleur coûte ce qu'elle coûte. »",
						  "« Vous n'en porterez pas plus. Un cristal que l'on laisse tomber ne se rattrape pas. »")),
		# ── Siège d'Enmebulugga ──
		pnj(RONGO, "Rongo Matiu", "elfe",
			"Maître cristallier, titulaire du siège d'Enmebulugga : la matière et la cristallisation.",
			"Un très vieil elfe à la voix douce, assis sous une coupole d'or pâle, une loupe de cristal sur les "
			"genoux. « Vous avez été invité par l'Institut. Cela me suffit. Entrez, et ne touchez à rien. »",
			[("couleurs", "« Que sont les couleurs, pour vous ? »",
			  "« Les voix des sept Sages qui tiennent la bulle. Un cristal bleu, c'est Enmedugga qui a accepté de vous "
			  "répondre. Un cristal rouge, An-Enlilda. » Il sourit. « Une couleur, c'est un Sage qui répond. »"),
			 ("dore", "« Et le doré ? »",
			  "« Une promesse faite à la bulle. On n'en fait pas pour les vivants. » Il se tait, puis : « Si un jour "
			  "vous êtes digne d'entrer à la Salle des Harmoniques, vous comprendrez pourquoi on n'en vend pas. »")]),
		pnj(KERI, "Keri Wharepapa", "ogre",
			"Fondeur du Siège d'Enmebulugga : il fait fondre le jaune et le corail mort en cristaux de couleur.",
			"Un ogre barbu et enfumé, un tablier de cuir aux couleurs de dix fournées, vous salue d'un grognement. "
			"« En retard. Toujours en retard. Qu'est-ce que vous voulez ? »",
			[("fusion", "« Comment fondez-vous les couleurs ? »",
			  "« Un jaune, du corail mort, ce qu'il faut pour teinter. Du nacre pour le bleu, du sang pour le rouge, de "
			  "la fève pour le vert. Pas de recette secrète : un bon feu, une bonne main, et la patience que vous n'avez "
			  "pas. »"),
			 ("dore", "« Vous fabriquez du doré ? »",
			  "Il lève les mains, noires de suie. « Pas moi. Moi, je suis en retard sur mes commandes, et je veux le "
			  "rester. Allez demander à la gardienne. »")]),
		pnj(MARAMA, "Marama Tūrei", "humain",
			"Accordeuse du Siège d'Enmebulugga : elle accorde les cristaux à un lieu ou à un porteur.",
			"Une jeune femme discrète, les yeux mi-clos, vous écoute avant de vous parler. « Vous portez quelque "
			"chose qui bourdonne. Pas un cristal. Autre chose. »",
			[("accord", "« Accorder un cristal, c'est quoi ? »",
			  "« L'écouter jusqu'à ce qu'il réponde. Chaque pièce a son bruit ; le cristal doit s'y tenir. Ceux qui "
			  "disent que c'est de la magie n'ont jamais attendu assez longtemps. »"),
			 ("instruments", "« Les instruments qui s'affolent, dans les eaux sans poissons ? »",
			  "« Je les ai entendus avant tout le monde. Une structure sous la mer résonne avec le mana de Mu. Elle "
			  "n'est pas hostile. Elle est… ancienne. »")]),
		pnj(AWHINA, "Te Awhina", "humain",
			"Gardienne du corail vivant à la Salle des Harmoniques.",
			"Une femme d'âge mûr au regard dur, devant une vasque où une branche de corail luit d'un jaune presque "
			"blanc. Elle ne tourne pas la tête. « Vous êtes Maître. Je le vois à vos mains. Ne touchez pas à la vasque. »",
			[("vivant", "« Le corail vivant, il vous appartient ? »",
			  "« Il ne se prête pas. Il se donne, et il se paie. Ce qui est vivant ne s'achète pas : on le laisse "
			  "partir. »"),
			 ("dore", "« Comment fait-on du doré ? »",
			  "« On ne le dit pas. On le fait. Et on ne le refait pas. » Elle ne dit rien d'autre."),
			 ("hemo", "« Le corail de l'Institut, celui qui a disparu… »",
			  "Elle serre la vasque contre elle. « Ce qui est vivant ne se prête pas. Si on vous l'a pris, cherchez "
			  "d'abord qui n'a pas pu s'en passer. »")],
			vente=[(VIVANT, 150000, "Acheter une branche de corail vivant (15 or).")],
			textes_vente=("Elle sort une vasque de l'eau noire et la dépose dans vos mains. « {prix}. Vous avez deux "
						  "jours avant qu'il vous quitte, hors de Mu. Ne tardez pas. »",
						  "« Vous n'avez pas ce qu'il faut. Ce qui est vivant ne se négocie pas. »",
						  "« Vous ne porterez rien de plus. Posez quelque chose. »"),
			conditions_achat={VIVANT: {"quete_reussie": {"id": Q_DESCENTE}}}),
		# ── Atelier d'artefacts ──
		pnj(HOHEPA, "Hōhepa Tūranga", "hobbit",
			"Artificier de l'Institut : composants de portails, entretien de la bulle, outils d'Architecte.",
			"Un hobbit en tablier tâché d'huile, une clé de laiton à chaque poche, lève les yeux d'un mécanisme "
			"ouvert. « On ne regarde pas dans la bulle, on l'entretient. Qu'est-ce qu'il vous faut ? »",
			[("bulle", "« Vous entretenez la bulle ? »",
			  "« Des anneaux, des clés, des ancrages. On remplace une pièce par saison. Les sept sièges de l'Institut "
			  "font le reste. » Il hésite. « Ne le répétez pas : nous n'en savons plus assez. »"),
			 ("cristaux", "« Les cristaux de couleur, vous les utilisez ? »",
			  "« Le bleu pour les instruments, le blanc pour les relevés. Le vert, parfois, pour un outil qui doit "
			  "guérir ce qu'il touche. Apportez-moi ce que vous voulez accorder. »")]),
		# ── Conseil ──
		pnj(TUWHARE, "Tūwhare Ihimaera", "humain",
			"Maître de séance du Conseil de Mu et des Templiers.",
			"Un homme grave en robe grise reçoit les visiteurs au pied d'un escalier de pierre. « Vous êtes l'invité "
			"de l'Institut. Le Conseil vous voit. Il ne vous juge pas. Pas encore. »",
			[("conseil", "« Qui siège au Conseil ? »",
			  "« Les lignées, les temples, les guildes, les maîtres Architectes. Celui qui tient l'équilibre entre "
			  "eux porte le titre de Ra-Mu. La surface en a fait un empereur. Ici, on n'en a jamais eu. »"),
			 ("sceau", "« Le sceau, le Conseil en décide ? »",
			  "« Les Templiers veulent le renforcer, quitte à détruire une partie du portail. L'Institut s'y oppose. "
			  "Le Conseil entend les deux. Il ne tranche pas vite. »"),
			 ("acces", "« Comment obtenir l'accès aux quartiers fermés ? »",
			  "« En rendant service. En gardant un secret. En n'étant indispensable à personne. Ici, c'est plus rare "
			  "qu'ailleurs. »")]),
		# ── Temple de Tangaroa ──
		pnj(HINEMOANA, "Hinemoana", "elfe",
			"Veilleuse des bassins du temple de Tangaroa.",
			"Une elfe aux cheveux d'algue sèche, assise entre deux bassins, laisse tremper ses doigts dans l'un puis "
			"dans l'autre. « Celui de gauche reçoit les morts. Celui de droite, ce qu'on doit à la mer. Choisissez. »",
			[("morts", "« Le bassin des morts, c'est quoi ? »",
			  "« On y dit leurs noms, on y laisse un peu de sel. Tangaroa les prend. Du moins, on l'a toujours cru. »"),
			 ("offrandes", "« Et les offrandes ? »",
			  "« Les premières prises, les premiers coraux, un peu de ce qu'on aime. Les pêcheurs y viennent avant de "
			  "partir. Depuis que les eaux sont vides, ils viennent plus souvent. »"),
			 ("silence", "« Tangaroa vous répond ? »",
			  "Elle ne répond pas tout de suite. « Il s'est tu pendant l'effondrement. On ne dit pas qu'il était "
			  "absent. On dit qu'il n'a pas entendu. C'est plus supportable. »")]),
	]


# ---------------------------------------------------------------------------------------------
# Lieux
# ---------------------------------------------------------------------------------------------

def present(pid, nom, description, conditions=None):
	return entree_pnj(pid, nom, PORTRAITS[pid], description, conditions or [])


def lieu(id_, label, texte, categorie="chemin", acces=None, pnj_=None, tags=None, parent=MU):
	d = {"_id": id_, "type": "lieu", "label": label, "image": IMAGES_LIEUX[id_], "categorie": categorie,
		 "lieu_parent": parent, "texte": texte}
	if tags:
		d["tags"] = list(tags)
	if acces:
		d["acces"] = acces
	if pnj_:
		d["pnj"] = pnj_
	return d


def lien(a, pos_a, label_a, b, label_b):
	slug = lambda x: x.split(":", 1)[1]  # noqa: E731
	return {"_id": f"link:{slug(b)}_to_{slug(a)}", "type": "connection",
			"nodes": [{"lieu": a, "pos": list(pos_a), "label": label_a}, {"lieu": b, "pos": [0, 0], "label": label_b}],
			"metadata": {"type": "chemin", "status": "ouvert"}}


def lieux():
	acces_siege = {"cycle": 1, "refus": "Le Siège d'Enmebulugga ne reçoit que ceux que l'Institut a pesés. Ana Hereheretue ne vous a pas encore confié ce que vous devez à sa confiance.",
				   "conditions": [{"quete_reussie": {"id": Q_CONFIANCE}}]}
	acces_harmoniques = {"cycle": 1, "refus": "La Salle des Harmoniques n'ouvre qu'aux Maîtres : il faut avoir descendu jusqu'au sceau et en être revenu.",
						 "conditions": [{"quete_reussie": {"id": Q_CONFIANCE}}, {"quete_reussie": {"id": Q_DESCENTE}}]}
	# Fermé pendant tout le séjour (lore : « Le siège d'Uanna lui-même n'est pas encore en jeu ») : la condition
	# porte sur une quête qui n'existe pas encore, donc jamais vraie. Quand le siège s'ouvrira, la quête naîtra.
	acces_ferme = {"cycle": 1, "refus": "Le siège d'Uanna est clos. Les Sages ne reçoivent personne, et nul ne dit depuis quand.",
				   "conditions": [{"quete_reussie": {"id": Q_UANNA}}]}
	docs = [
		lieu(CONSEIL, "Le Conseil et les Templiers de Mu",
			 "Une pyramide à degrés sous un soleil d'or, dont l'escalier monte à des salles où siègent des assemblées "
			 "qui n'ont jamais eu d'empereur. Des Templiers en gris montent la garde, sans regarder personne.",
			 categorie="commanderie",   # pictogramme ✝️ (dev/gen_categories_antichambres_mu.py)
			 pnj_=[present(TUWHARE, "Tūwhare Ihimaera", "Un homme grave en robe grise, au pied de l'escalier.")]),
		lieu(UANNA, "Le siège d'Uanna",
			 "Le plus en retrait des édifices de Mu, dont les portes de pierre sont closes. Le siège de la cosmologie "
			 "et des seuils naturels garde un relevé des entrées de ce monde que les Sages ne confient à personne.",
			 acces=acces_ferme),
		lieu(ENMEBULUGGA, "Le siège d'Enmebulugga",
			 "Un temple à dôme au bord de la bulle, près des bassins où pousse le corail de mana abyssal. Des fours "
			 "ronds, des tables de taille, des vasques d'eau noire, et partout des éclats de couleur sous des loupes.",
			 categorie=CAT_CRISTALLERIE, acces=acces_siege,
			 pnj_=[present(RONGO, "Rongo Matiu", "Un très vieil elfe sous une coupole d'or pâle, une loupe de cristal sur les genoux."),
				   present(KERI, "Keri Wharepapa", "Un ogre barbu et enfumé, penché sur un four."),
				   present(MARAMA, "Marama Tūrei", "Une jeune femme aux yeux mi-clos, qui écoute un cristal.")]),
		lieu(HARMONIQUES, "La Salle des Harmoniques",
			 "Une salle ronde sans fenêtre au cœur du Siège. Sur des vasques d'eau noire, du corail vivant luit d'un "
			 "jaune presque blanc. On y fond deux, parfois trois couleurs dans l'ordre, et le bruit qu'elles font en "
			 "s'accordant est le seul qu'on y entende.",
			 categorie=CAT_HARMONIQUES, acces=acces_harmoniques, parent=ENMEBULUGGA,
			 pnj_=[present(AWHINA, "Te Awhina", "Une femme au regard dur, devant une vasque de corail vivant.")]),
		lieu(TANGAROA, "Le temple de Tangaroa",
			 "Le plus petit des temples de Mu, à la limite de la bulle, avec deux bassins devant sa porte : l'un reçoit "
			 "les morts, l'autre ce qu'on doit à la mer. On y entend l'eau du dehors contre la paroi du dôme.",
			 categorie="temple",   # pictogramme 🛐 (dev/gen_categories_antichambres_mu.py)
			 pnj_=[present(HINEMOANA, "Hinemoana", "Une elfe aux cheveux d'algue sèche, entre les deux bassins.")]),
		lieu(FORGE, "La forge de résonance",
			 "Une forge de pierre qui sent le corail chauffé et la braise. Des armes et des armures encore sans "
			 "couleur pendent aux murs, en attente d'un cristal.",
			 categorie="armurerie", tags=["sur_mesure"],
			 pnj_=[present(TUTANEKAI, "Tūtānekai Rākau", "Un nain large au tablier roussi, devant son enclume.")]),
		lieu(ARTEFACTS, "L'atelier d'artefacts des Architectes",
			 "Un atelier de l'Institut, encombré de clés de laiton, d'anneaux d'ancrage et de mécanismes ouverts. "
			 "Des outils, des lanternes et des talismans y attendent un cristal pour s'allumer.",
			 categorie="laboratoire_d_alchimie", tags=["sur_mesure"],
			 pnj_=[present(HOHEPA, "Hōhepa Tūranga", "Un hobbit en tablier tâché d'huile, penché sur un mécanisme.")]),
	]
	liens = [
		lien(MU, PORTES[CONSEIL], "Ressortir sur la place", CONSEIL, "Monter au Conseil et aux Templiers"),
		lien(MU, PORTES[UANNA], "Ressortir devant le siège", UANNA, "Aller au siège d'Uanna"),
		lien(MU, PORTES[ENMEBULUGGA], "Ressortir sur les quais", ENMEBULUGGA, "Entrer au siège d'Enmebulugga"),
		lien(MU, PORTES[TANGAROA], "Ressortir au bord de la bulle", TANGAROA, "Entrer au temple de Tangaroa"),
		lien(MU, PORTES[FORGE], "Ressortir de la forge", FORGE, "Entrer à la forge de résonance"),
		lien(MU, PORTES[ARTEFACTS], "Ressortir de l'atelier", ARTEFACTS, "Entrer à l'atelier d'artefacts"),
		{"_id": "link:salle_des_harmoniques_de_mu_to_siege_d_enmebulugga_de_mu", "type": "connection",
		 "nodes": [{"lieu": ENMEBULUGGA, "pos": [0, 0], "label": "Retourner au Siège"},
				   {"lieu": HARMONIQUES, "pos": [0, 0], "label": "Descendre à la Salle des Harmoniques"}],
		 "metadata": {"type": "chemin", "status": "ouvert"}},
	]
	return docs + liens


def marche(doc):
	"""Étale le marché : sept stands de plus (Aria Kōpūtai est le seul stand de la guilde des Cristalliers)."""
	doc = sans_rev(doc)
	neufs = {
		RURU: "Un gros homme jovial, devant un étal presque vide.",
		IHAKA: "Un homme sec derrière un comptoir de pierre, un registre ouvert.",
		# Aroha, Ngaio, Mareikura et Pania tiennent leur boutique (BOUTIQUES_DU_MARCHE, 21/12) : plus d'entrée au marché.
		ARIA: "Une elfe au monocle de cristal, qui fait tourner un éclat sous une loupe.",
	}
	doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") not in (*neufs, *BOUTIQUES_DU_MARCHE)] + [
		present(pid, nom_de(pid), desc) for pid, desc in neufs.items()]
	return doc


# ---------------------------------------------------------------------------------------------
# Boutiques du marché (21/12/2026) : le panneau marchand est porté par un LIEU, le marché est un seul lieu `marche`
# sans recette. Les marchands qui vendent au rayon tiennent un sous-lieu ouvert depuis le marché, (0, 0) ↔ (0, 0),
# modèle de la boucherie des Failles. Deltas : dev/gen_comptoir_d_aroha.py (Aroha), dev/gen_etals_du_dome.py (les trois).
# ---------------------------------------------------------------------------------------------

COMPTOIR_AROHA = "lieu:comptoir_d_aroha_de_mu"
# Image d'une boutique = la scène du PORTRAIT de sa marchande, à son étal (demande du 21/12/2026 : plutôt que
# l'image du marché), SANS copie : une image de lieu se cherche aussi dans le dossier des portraits
# (`utils/lieux.ORIGINES_IMAGE_LIEU`, origine `pnj` en dernier recours).

# pnj → (lieu, libellé, porte vue du marché, catégorie, texte du lieu, description de l'entrée `pnj`)
BOUTIQUES_DU_MARCHE = {
	AROHA: (COMPTOIR_AROHA, "Le comptoir d'Aroha", "Entrer au comptoir d'Aroha", "negociant",
			"Un renfoncement du marché sous un auvent de toile pâle, encombré de caisses ficelées et de paquets "
			"étiquetés au nom d'autres. Une balance de laiton, deux carnets ouverts, et sur une étagère quelques pièces "
			"rares qui attendent la prochaine enchère.",
			"Une hobbit vive, un carnet à chaque main, qui vous attrape le coude."),
	NGAIO: ("lieu:etal_de_ngaio_de_mu", "L'étal de Ngaio", "Entrer à l'étal de Ngaio", "jardinier",
			"Un étal bas contre un pilier du marché, des bacs d'eau où trempent des algues, des fougères d'eau en "
			"bottes et des légumes encore mouillés de l'aube. Des cadres de corail mort servent de claies ; une odeur "
			"de vase propre et de feuille coupée.",
			"Une naine sèche aux mains vertes, derrière des bacs de légumes d'eau."),
	MAREIKURA: ("lieu:flacons_de_mareikura_de_mu", "Les flacons de Mareikura", "Entrer chez Mareikura", "apothicairerie",
				"Une alcôve tendue de toile sombre, des rangées de flacons bouchés de cire, des bouquets d'herbes d'eau "
				"qui sèchent à l'envers. Un tabouret, un mortier de pierre, et le silence d'une vieille femme qui "
				"écoute avant de servir.",
				"Une vieille femme à l'œil laiteux, parmi des flacons d'infusions."),
	PANIA: ("lieu:ecrin_de_pania_de_mu", "L'écrin de Pania", "Entrer à l'écrin de Pania", "bijouterie",
			"Un comptoir de nacre sous une lampe basse, des talismans de deuil et de mariage pendus à des fils de "
			"soie, des coraux sertis sous verre. Un établi minuscule, des pinces fines, une loupe qui ne quitte "
			"jamais l'œil de la bijoutière.",
			"Une elfe aux bagues à tous les doigts, qui polit un talisman."),
}
for _pid, (_lid, *_r) in BOUTIQUES_DU_MARCHE.items():
	IMAGES_LIEUX[_lid] = PORTRAITS[_pid]


def boutiques_du_marche():
	"""Les sous-lieux et leurs portes, de zéro (le PNJ y passe avec l'entrée qu'il avait au marché)."""
	docs = []
	for pid, (lid, label, porte, categorie, texte, desc) in BOUTIQUES_DU_MARCHE.items():
		docs.append(lieu(lid, label, texte, categorie=categorie, pnj_=[present(pid, nom_de(pid), desc)]))
		docs.append(lien(MARCHE, (0, 0), "Revenir au marché du Dôme", lid, porte))
	return docs


# Aroha, négociante : un négociant peut être DESTINATAIRE d'une course (`transport.tient_boutique`) ; elle reçoit
# la livraison dans sa voix (seul `pnj:marchand_negociant` le savait). Les mêmes placeholders.
CHOIX_LIVRAISON_AROHA = choix("livraison", "« Je vous apporte une livraison. »",
							  action={"service": "transport", "op": "livrer"}, condition={"transport_a_livrer": True})
NOEUDS_LIVRAISON_AROHA = {
	"transport_livre": noeud(
		"Elle pose chaque colis sur sa balance, coche un carnet, puis l'autre. « {colis} colis, le compte y est, "
		"{prenom}. » Elle glisse les pièces sur l'étagère, entre deux paquets. « {prime} pièces de cuivre. {expediteur} "
		"saura que c'est arrivé : je le lui fais dire, c'est mon métier. »",
		choix("ok", "« Ce fut un plaisir. »", "fin")),
	"transport_livre_retour": noeud(
		"« {colis} colis, pesés, notés. » Elle détache un feuillet de son carnet et le scelle d'un peu de cire. "
		"« Je ne vous dois rien : c'est {donneur} qui paie les siens. Rapportez-lui ça, il fait foi. »",
		choix("ok", "« J'y retourne. »", "fin")),
	"transport_incomplet": noeud(
		"Elle compte deux fois, et referme son carnet. « Le compte n'y est pas, {prenom}. Je paie ce qu'on me "
		"livre, pas ce qu'on me promet. Et le temps court. »",
		choix("ok", "« Je vais arranger ça. »", "fin")),
}
SERVICE_LIVRAISON_AROHA = {"noeuds": {"livre": "transport_livre", "livre_retour": "transport_livre_retour",
									  "incomplet": "transport_incomplet"}}


def aroha_livreuse(doc):
	"""Le doc d'Aroha (relu ou neuf) : choix de livraison en tête de l'accueil, service `transport` (idempotent)."""
	doc = sans_rev(doc)
	noeuds = doc["dialogue"]["noeuds"]
	accueil = noeuds[doc["dialogue"].get("noeud_depart") or "accueil"]
	accueil["choix"] = [CHOIX_LIVRAISON_AROHA] + [c for c in accueil.get("choix") or [] if c.get("id") != "livraison"]
	noeuds.update(copy.deepcopy(NOEUDS_LIVRAISON_AROHA))
	services = dict(doc.get("services") or {})
	services["transport"] = copy.deepcopy(SERVICE_LIVRAISON_AROHA)
	doc["services"] = services
	return doc


# Les trois boutiques À RECETTES confient et reçoivent des courses, des escortes, indiquent un chemin : on greffe
# au PNJ les choix, nœuds et services du tenancier générique `pnj:marchand_<catégorie>` (relu du dump), mais les
# RÉPLIQUES sont réécrites dans sa voix. Mêmes placeholders que le générique, nœud par nœud (verrouillé par
# tests/test_etals_du_dome.py) ; les libellés des choix restent ceux du générique.
VOIX_TENANCIERS = {
	NGAIO: {
		"transport_propose": "Elle essuie ses mains sur son tablier mouillé. « Justement. {colis} colis, {poids} kg, pour "
							 "{destination}. Dans les {delai} minutes : après, ça tourne, comme mes fougères. {xp} points "
							 "d'expérience et {prime} pièces de cuivre à votre retour. »",
		"transport_mefiance": "Elle ne lève pas les yeux du bac. « Une course ? Je ne confie pas ce que j'ai cueilli à "
							  "quelqu'un que je ne connais pas, {prenom}. Achetez, revenez, tenez parole. Après, on verra. »",
		"transport_infos": "« {destination} ? C'est {direction}. » Elle pointe du menton. « {delai} minutes, {prenom}. "
						   "Pas une de plus. »",
		"transport_accepte": "Elle pose les colis sur le bord de l'étal, encore humides. « {colis}, comptez-les. Pour "
							 "{destination}, dans les {delai} minutes. Ne les laissez pas sécher en route. »",
		"transport_trop_charge": "Elle vous regarde ployer, sans un mot, puis : « Vous portez déjà trop, {prenom}. Posez "
								 "quelque chose et revenez. Mes colis attendront. »",
		"transport_livre": "Elle compte d'un doigt mouillé. « {colis} colis. Le compte y est. » Les pièces tombent dans "
						   "votre main. « {prime} pièces de cuivre. Je ferai dire à {expediteur} que c'est arrivé frais. »",
		"transport_livre_retour": "« {colis} colis, le compte y est. » Elle griffonne un reçu sur une feuille d'algue "
								  "séchée. « Je ne vous dois rien : c'est {donneur} qui paie les siens. Donnez-lui ça. »",
		"transport_incomplet": "Elle recompte, une fois. « Il en manque, {prenom}. Je ne signe pas pour ce qui n'est "
							   "pas là. Et le temps court, comme la sève. »",
		"escorte_propose": "Ses mains s'arrêtent dans le bac. « Vous tombez mal, {prenom}. » Un temps. « {protege} n'est "
						   "pas rentré depuis hier matin. On a vu mon enfant partir par le chemin qui sort de "
						   "{lieu_rencontre}. Depuis, rien. »",
		"escorte_details": "Elle trace une ligne dans l'eau du bac, du bout du doigt. « {direction}. Ramenez-moi mon "
						   "enfant vivant, {prenom}. {xp} points d'expérience, {prime} pièces de cuivre, et ce qui pousse "
						   "contre la paroi sera à vous avant les autres. »",
		"escorte_acceptee": "Elle vous serre la main, une poigne de racine. « Que la mer vous laisse passer. {protege} "
							"n'a pas d'arme et ne sait pas courir : battez-vous à sa place. Ramenez-moi mon enfant ici, à : "
							"{destination}. »",
		"escorte_relance": "« Toujours rien ? » Elle arrache une feuille morte sans la regarder. « Cherchez {direction}. "
						   "Et si {protege} est déjà avec vous, ne restez pas là : ramenez-moi mon enfant. »",
		"escorte_attente": "« La guilde a fait dire que quelqu'un s'en chargeait. C'est vous ? » Elle hoche la tête. "
						   "« Alors allez, {prenom}. Cherchez {direction}, ramenez-moi {protege}. Je ne cueille plus rien "
						   "de bon depuis. »",
		"escorte_merci": "Elle lâche sa botte de fougères dans le bac. « Vous m'avez rendu mon enfant, {prenom}. » Un "
						 "silence, puis, plus bas : « Ce que je cueille à l'aube, gardez-en toujours une part. »",
		"escorte_mefiance": "« Ce qui me tracasse pousse chez moi, {prenom}. » Elle retourne à ses bacs. « Je ne le "
							"confie pas à un visage que je connais mal. Achetez, revenez, tenez parole. »",
		"direction_demande": "« Je connais Mu de la paroi au quai, {prenom}. Quel lieu ? Une enseigne, ou un genre "
							 "d'endroit : un temple, une auberge, une boutique ? »",
		"direction_trouve": "« {lieu} ? C'est {direction}. Vous ne pouvez pas le manquer. »",
		"direction_proche": "« “{recherche}” ? Connais pas. » Elle plisse les yeux. « Vous voulez dire {suggestions} ? »",
		"direction_inconnu": "« “{recherche}” ? » Elle secoue la tête. « Rien de ce nom-là, sous le dôme, {prenom}. »",
		"direction_type_propose": "« “{recherche}” ? » Elle réfléchit. « Vous cherchez : {type} ? »",
		"direction_type_inconnu": "« Alors il n'y a rien de ce genre sous le dôme, {prenom}. »",
	},
	MAREIKURA: {
		"transport_propose": "Elle renifle un paquet avant de vous le désigner. « Justement. {colis} colis, {poids} kg, "
							 "pour {destination}. Dans les {delai} minutes, ou les herbes perdent leur nez. {xp} points "
							 "d'expérience et {prime} pièces de cuivre à votre retour. Bien. »",
		"transport_mefiance": "Elle tourne vers vous son œil laiteux. « Une course ? Je ne sens pas encore qui vous "
							  "êtes, {prenom}. Achetez, revenez, tenez parole. Je finirai par vous sentir. »",
		"transport_infos": "« {destination} ? C'est {direction}. » Elle tend la main dans la bonne direction sans "
						   "regarder. « {delai} minutes, {prenom}. Pas une de plus. »",
		"transport_accepte": "Elle pose les colis un à un, du bout des doigts, en les comptant à voix basse. « {colis}. "
							 "Pour {destination}, dans les {delai} minutes. Ne les secouez pas. »",
		"transport_trop_charge": "« Vous soufflez déjà, {prenom}. Je l'entends. » Elle repose le paquet. « Allégez-vous, "
								 "puis revenez. »",
		"transport_livre": "Elle tâte chaque colis, le porte à son nez. « {colis}. Bien. » Les pièces glissent sur la "
						   "toile. « {prime} pièces de cuivre. {expediteur} saura que c'est arrivé sans s'éventer. »",
		"transport_livre_retour": "« {colis} colis. Bien. » Elle trempe un pouce dans la cire tiède et le presse sur un "
								  "reçu. « Je ne vous dois rien : c'est {donneur} qui paie les siens. Ceci fait foi. »",
		"transport_incomplet": "Elle compte du bout des doigts, puis s'arrête. « Il en manque, {prenom}. Je ne paie pas "
							   "ce que je ne touche pas. Et le temps court. »",
		"escorte_propose": "Elle s'immobilise, le pilon en l'air. « Vous tombez mal, {prenom}. » Un temps. « {protege} "
						   "n'est pas revenu depuis hier matin. On a vu mon enfant partir par le chemin qui sort de "
						   "{lieu_rencontre}. Depuis, plus rien. Pas même une odeur. »",
		"escorte_details": "Elle trace une ligne dans la poudre du mortier. « {direction}. Ramenez-moi mon enfant en vie, "
						   "{prenom}. {xp} points d'expérience, {prime} pièces de cuivre, et mes flacons vous seront "
						   "ouverts. »",
		"escorte_acceptee": "Sa main sèche trouve la vôtre et la serre trop fort. « Que Tangaroa vous garde. {protege} "
							"n'a pas d'arme et ne sait pas courir : battez-vous à sa place. Ramenez-moi mon enfant ici, à : "
							"{destination}. »",
		"escorte_relance": "« Toujours rien ? » Elle broie à vide. « Cherchez {direction}. Et si {protege} est déjà avec "
						   "vous, ne perdez pas votre temps ici : ramenez-moi mon enfant. »",
		"escorte_attente": "« La guilde m'a fait dire que quelqu'un s'en chargeait. C'est vous ? » Elle renifle. « Oui. "
						   "Alors allez, {prenom}. Cherchez {direction}, ramenez-moi {protege}. Je ne dors plus. »",
		"escorte_merci": "Elle pose la main sur votre bras et respire longuement. « Vous m'avez rendu mon enfant, "
						 "{prenom}. » Sa voix tremble à peine. « Ici, vous êtes chez vous. Ce que je n'ai pas, je le "
						 "trouverai. »",
		"escorte_mefiance": "« Ce qui me tracasse ne vous regarde pas, {prenom}. » Elle reprend son pilon. « Je ne vous "
							"sens pas encore. Achetez, revenez, tenez parole. »",
		"direction_demande": "« J'ai un œil de moins, {prenom}, pas la mémoire. Quel lieu ? Une enseigne, ou un genre "
							 "d'endroit : un temple, une auberge, une boutique ? »",
		"direction_trouve": "« {lieu} ? C'est {direction}. Bien. Vous trouverez. »",
		"direction_proche": "« “{recherche}” ? Connais pas. » Elle tourne la tête, comme pour écouter. « Vous voulez dire "
							"{suggestions} ? »",
		"direction_inconnu": "« “{recherche}” ? » Elle fronce le nez. « Rien de ce nom-là, ici, {prenom}. »",
		"direction_type_propose": "« “{recherche}” ? » Un silence. « Vous cherchez : {type} ? »",
		"direction_type_inconnu": "« Alors il n'y a rien de ce genre à Mu, {prenom}. »",
	},
	PANIA: {
		"transport_propose": "Elle ne lève pas les yeux du talisman. « Justement. {colis} colis, {poids} kg, pour "
							 "{destination}. Dans les {delai} minutes : un bijou en retard est un bijou qu'on refuse. "
							 "{xp} points d'expérience et {prime} pièces de cuivre à votre retour. »",
		"transport_mefiance": "Elle continue de polir. « Une course ? On ne me confie pas un écrin sans me connaître, "
							  "{prenom} ; je fais de même. Achetez, revenez, tenez parole. »",
		"transport_infos": "« {destination} ? C'est {direction}. » Une bague tinte contre le comptoir. « {delai} "
						   "minutes, {prenom}. Pas une de plus. »",
		"transport_accepte": "Elle aligne les colis, scellés d'un fil de soie. « {colis}, comptez-les. Pour "
							 "{destination}, dans les {delai} minutes. Et ne les ouvrez pas. »",
		"transport_trop_charge": "Elle vous jauge d'un regard par-dessus sa loupe. « Vous êtes déjà chargé comme une "
								 "mule, {prenom}. Déposez quelque chose et revenez. »",
		"transport_livre": "Elle vérifie chaque sceau à la loupe. « {colis} colis, intacts. » Les pièces sont posées sur "
						   "un carré de velours. « {prime} pièces de cuivre. {expediteur} saura qu'on peut vous confier "
						   "un écrin. »",
		"transport_livre_retour": "« {colis} colis, intacts. » Elle signe un reçu d'une plume fine et le plie en trois. "
								  "« Je ne vous dois rien : c'est {donneur} qui paie les siens. Ceci fait foi. »",
		"transport_incomplet": "Elle compte, et repose sa loupe. « Il en manque, {prenom}. Je ne signe rien d'incomplet. "
							   "Et le temps court. »",
		"escorte_propose": "Pour la première fois, elle lève les yeux. « Vous tombez mal, {prenom}. » Elle tourne une "
						   "bague autour de son doigt. « {protege} n'est pas rentré depuis hier matin. On a vu mon enfant "
						   "partir par le chemin qui sort de {lieu_rencontre}. Depuis, rien. »",
		"escorte_details": "Elle trace une ligne sur le comptoir de nacre, du bout d'un ongle. « {direction}. Ramenez-moi "
						   "mon enfant en vie, {prenom}. {xp} points d'expérience, {prime} pièces de cuivre, et je "
						   "sertirai pour vous ce que vous voudrez. »",
		"escorte_acceptee": "Elle vous prend la main, et ses bagues sont froides. « Que la mer vous laisse passer. "
							"{protege} n'a pas d'arme et ne sait pas courir : battez-vous à sa place. Ramenez-moi mon "
							"enfant ici, à : {destination}. »",
		"escorte_relance": "« Toujours rien ? » Le talisman reste immobile dans sa main. « Cherchez {direction}. Et si "
						   "{protege} est déjà avec vous, ne perdez pas votre temps ici : ramenez-moi mon enfant. »",
		"escorte_attente": "« La guilde m'a fait dire que quelqu'un s'en chargeait. C'est vous ? » Elle pose sa loupe. "
						   "« Alors allez, {prenom}. Cherchez {direction}, ramenez-moi {protege}. Je n'arrive plus à "
						   "sertir droit. »",
		"escorte_merci": "Elle repose le talisman, enfin. « Vous m'avez rendu mon enfant, {prenom}. » Elle sourit, pour "
						 "la première fois. « Ici, vous êtes chez vous. Et ce qui se commande, pour vous, se choisira. »",
		"escorte_mefiance": "« Ce qui me tracasse ne vous regarde pas, {prenom}. » Elle reprend son polissage. « On ne "
							"confie pas ces choses-là à un visage qu'on connaît mal. Achetez, revenez, tenez parole. »",
		"direction_demande": "« Je connais chaque porte de Mu, {prenom} : je livre à toutes. Quel lieu ? Une enseigne, ou "
							 "un genre d'endroit : un temple, une auberge, une boutique ? »",
		"direction_trouve": "« {lieu} ? C'est {direction}. » Elle repose sa loupe. « On y livre souvent. »",
		"direction_proche": "« “{recherche}” ? Connais pas. » Elle penche la tête. « Vous voulez dire {suggestions} ? »",
		"direction_inconnu": "« “{recherche}” ? » Un haussement de sourcil. « Rien de ce nom-là à Mu, {prenom}. »",
		"direction_type_propose": "« “{recherche}” ? » Elle réfléchit. « Vous cherchez : {type} ? »",
		"direction_type_inconnu": "« Alors il n'y a aucun endroit de ce genre à Mu, {prenom}. »",
	},
}


def greffer_tenancier(doc, generique):
	"""Le PNJ (relu ou neuf) : ventes par dialogue retirées, choix, nœuds et services du tenancier générique
	greffés, répliques dans SA voix (`VOIX_TENANCIERS`). Idempotent."""
	doc = sans_rev(doc)
	gen = generique["dialogue"]
	voix = VOIX_TENANCIERS[doc["_id"]]
	noeuds = doc["dialogue"]["noeuds"]
	accueil = noeuds[doc["dialogue"].get("noeud_depart") or "accueil"]
	greffes = [copy.deepcopy(c) for c in gen["noeuds"][gen["noeud_depart"]]["choix"] if c.get("next") != "fin"]
	ids_greffes = {c["id"] for c in greffes}
	propres = [c for c in accueil.get("choix") or []
			   if c["id"] not in ids_greffes and (c.get("action") or {}).get("service") != "vente"]
	accueil["choix"] = ([c for c in propres if c.get("next") != "fin"] + greffes
						+ [c for c in propres if c.get("next") == "fin"])
	for n in ("vendu", "sans_fonds", "trop_charge"):
		noeuds.pop(n, None)
	for nid, n in gen["noeuds"].items():
		if nid != gen["noeud_depart"]:
			noeuds[nid] = dict(copy.deepcopy(n), texte=voix[nid])
	services = {k: v for k, v in (doc.get("services") or {}).items() if k != "vente"}
	services.update(copy.deepcopy(generique.get("services") or {}))
	doc["services"] = services
	return doc


def pnj_relus_au_dump(docs, par_id):
	"""Ce qui, dans les PNJ de `pnj_neufs`, dépend du dump : la greffe des tenanciers, la livraison d'Aroha."""
	out = []
	for d in docs:
		if d["_id"] in VOIX_TENANCIERS:
			d = greffer_tenancier(d, par_id["pnj:marchand_" + BOUTIQUES_DU_MARCHE[d["_id"]][3]])
		elif d["_id"] == AROHA:
			d = aroha_livreuse(d)
		out.append(d)
	return out


NOMS = {NGAIO: "Ngaio", RURU: "Rūrū Aperahama", MAREIKURA: "Mareikura Tūhoe", PANIA: "Pania Whetū",
		IHAKA: "Ihaka Pounamu", AROHA: "Aroha Tāwhiri", ARIA: "Aria Kōpūtai"}


def nom_de(pid):
	return NOMS[pid]


def lien_vers_mu(lid):
	"""Id du lien d'un édifice vers la place, tel que `lien(MU, …, lid, …)` l'écrit."""
	return f"link:{lid.split(':', 1)[1]}_to_{MU.split(':', 1)[1]}"


def porte_institut(doc):
	"""Le géant de gauche de l'image est l'Institut : sa porte quitte le temple du fond (devenu le siège d'Uanna)."""
	doc = sans_rev(doc)
	for nd in doc["nodes"]:
		if nd["lieu"] == MU:
			nd["pos"] = list(PORTES[INSTITUT])
	return doc


# ---------------------------------------------------------------------------------------------
# Contrôles et écriture
# ---------------------------------------------------------------------------------------------

def portes_injoignables(par_id):
	"""Portes posées sur une case que la marche à pied (cases à 1, 4-voisinage) ne relie pas au seuil. AVERTISSEMENT
	seul (arbitrage du 21/12/2026) : Enmebulugga (61, 25) et Tangaroa (23, 27), retouchées en base sur la porte
	dessinée, sont dans une poche coupée du seuil ; le générateur s'aligne sur la base, le défaut reste signalé."""
	cells = par_id[MU].get("cells") or []
	vus, pile = {SEUIL_POS}, [SEUIL_POS]
	while pile:
		x, y = pile.pop()
		for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
			if 0 <= ny < len(cells) and 0 <= nx < len(cells[ny]) and cells[ny][nx] == 1 and (nx, ny) not in vus:
				vus.add((nx, ny))
				pile.append((nx, ny))
	return [f"porte de {lid} {pos} injoignable depuis le seuil" for lid, pos in PORTES.items() if tuple(pos) not in vus]


def _portes_praticables(par_id):
	"""Fautes BLOQUANTES des portes : case déjà prise par un autre lien, porte en double."""
	fautes = []
	# Les liens que CE générateur écrit ne comptent pas (rejeu après import : chaque porte retrouverait la sienne).
	siens = {LIEN_INSTITUT} | {lien_vers_mu(lid) for lid in PORTES}
	ailleurs = {tuple(n["pos"]) for k, v in par_id.items() if k.startswith("link:") and k not in siens
				for n in v.get("nodes", []) if n.get("lieu") == MU}
	fautes += [f"porte de {lid} {pos} déjà prise par un autre lien" for lid, pos in PORTES.items() if tuple(pos) in ailleurs]
	doubles = list(PORTES.values())
	fautes += [f"porte en double {p}" for p in set(doubles) if doubles.count(p) > 1]
	return fautes


REQUIS = (MU, MARCHE, INSTITUT, LIEN_INSTITUT, JAUNE, "item:Nacre", "item:Corail", "item:perles", "item:sang",
		  "item:Feves_de_carreau",
		  "pnj:marchand_jardinier", "pnj:marchand_apothicairerie", "pnj:marchand_bijouterie")


# Champs que d'AUTRES outils posent sur les lieux de ce générateur, repris du doc relu (PUT complet : les omettre les
# effacerait) : rayon et réserve écrits par le JEU (tick d'atelier), images de nuit du lot Gemini
# (dev/gen_images_nuit_fetes.py `appliquer`, qui ne se rejoue pas comme une fonction).
CHAMPS_CONSERVES = ("stock_matieres", "stock_vente", "images_nuit")

# Générateurs qui RETOUCHENT ensuite des docs écrits ici, rejoués dans l'ordre sur l'état (dump + docs de ce
# générateur) : le rejeu redonne le dump au lieu d'effacer leur travail (alignement du 21/12/2026).
#   gen_siege_d_uanna : Tūwhare (offre de la pierre de séance), le siège d'Uanna (texte, accès, lectrice) ;
#   gen_influence_mu  : personnalités et intermédiaires (Rongo, Tipene au Conseil, Kiri au temple, Aria au Siège),
#                       livraisons (Hōhepa).
RETOUCHES_APRES = ("gen_siege_d_uanna", "gen_influence_mu")


def conserver_champs(docs, par_id):
	for d in docs:
		relu = par_id.get(d["_id"])
		if d.get("type") == "lieu" and relu:
			for k in CHAMPS_CONSERVES:
				if k in relu and k not in d:
					d[k] = copy.deepcopy(relu[k])
	return docs


def appliquer_retouches(docs, par_id):
	"""Rejoue les générateurs de `RETOUCHES_APRES` sur l'état et reprend LEUR version des docs écrits ici (leurs
	propres docs neufs restent à leur fichier). Chargés ici, à l'appel : ils chargent ce module à leur import."""
	etat = dict(par_id, **{d["_id"]: d for d in docs})
	ids = {d["_id"] for d in docs}
	for nom in RETOUCHES_APRES:
		sortie = _charger(nom).generer(etat)
		sortie = sortie[0] if isinstance(sortie, tuple) else sortie   # gen_influence_mu : (docs, personnalités)
		etat.update({d["_id"]: d for d in sortie if d["_id"] in ids})
	return [sans_rev(etat[d["_id"]]) for d in docs]


def generer(par_id):
	for requis in REQUIS:
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	for avert in portes_injoignables(par_id):
		print("⚠️", avert)
	fautes = _portes_praticables(par_id) + controler_cristaux()
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	relus = [marche(par_id[MARCHE]), porte_institut(par_id[LIEN_INSTITUT])]
	docs = (relus + lieux() + boutiques_du_marche() + pnj_relus_au_dump(pnj_neufs(), par_id) + items_cristaux()
			+ recettes())
	return appliquer_retouches(conserver_champs(docs, par_id), par_id)


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		dump = json.load(f)
	par_id = {d["_id"]: d for d in dump["docs"]}
	docs = generer(par_id)
	fautes = V.controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	collisions = [d["_id"] for d in docs if d["_id"] in par_id and sans_rev(par_id[d["_id"]]) != d
				  and d["_id"] not in (MARCHE, LIEN_INSTITUT)]
	if collisions:
		print("⚠️ ids déjà au dump, écrasés par l'import :", ", ".join(collisions))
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
	main(sys.argv)
