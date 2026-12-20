"""Tests purs des variantes fabriquées sur mesure (`utils/fabrication.py`).

Ce que ce fichier verrouille, et pourquoi :
- l'IDENTITÉ d'une combinaison ne dépend pas de l'ordre de saisie (§14 du cahier des charges) —
  sans quoi commander « épée + acier + cristal » puis « épée + cristal + acier » créerait deux
  définitions pour le même objet ;
- la LISTE BLANCHE : un doc de contenu ne peut pas injecter `slots`, `sorts` ni `type` ;
- la recette générée porte `sur_commande` et prend le base pour intrant ;
- `assurer_variante` est idempotent et refuse d'écraser un `_id` occupé par autre chose.
"""

import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import commande, fabrication  # noqa: E402
from models import character_stats  # noqa: E402


EPEE = {
	"_id": "item:Epee_longue", "type": "item", "nom": "Épée longue",
	"icon": "⚔️", "categorie": "arme", "sous_categorie": "", "slots": ["main_droite"],
	"tags": ["cac", "tranchant"], "poids": 2.0, "portee": 1,
	"bonus_degats": 3, "bonus_degats_dice": 6, "rarete": "commun",
	"restriction": {"F": 12},
}

ACIER = {
	"_id": "item:acier", "type": "item", "nom": "Lingot d'acier",
	"categorie": "metal", "sous_categorie": "acier", "poids": 2.5,
	"fabrication": {
		"nom": "en acier",
		"modificateurs": {
			"bonus_degats": 2,
			"poids": {"facteur": 1.1},
			"restriction": {"F": 14},
		},
	},
}

CRISTAL = {
	"_id": "item:Cristal_de_feu", "type": "item", "nom": "Cristal de feu",
	"categorie": "composant", "sous_categorie": "gemme", "poids": 0.2,
	"rarete": "rare",
	"fabrication": {
		"nom": "au cristal de feu",
		"modificateurs": {
			"bonus": {"Int": 2},
			"effets": {"degats_feu": 4},
			"valeur": {"facteur": 2.0},
			"rarete": "rare",
		},
	},
}

# Une matière SANS bloc `fabrication` — le cas des 1 324 items déjà en base.
BOIS = {
	"_id": "item:Branche_de_Chene", "type": "item", "nom": "Branche de Chêne",
	"categorie": "composant", "sous_categorie": "branche", "poids": [1, 3],
}

# Un CONSOMMABLE : ses effets portent un SOUS-BLOC (`buffs`), et pas seulement des nombres.
BOUGIE = {
	"_id": "item:Bougie_arcanique", "type": "item", "nom": "Bougie arcanique",
	"icon": "🕯️", "categorie": "consommable", "sous_categorie": "bougie", "poids": 0.15,
	"rarete": "peu_commun",
	"effets": {"duree": 8, "regen_pm": 3, "buffs": {"Int": 5}},
}

RITUEL = {
	"_id": "item:composant_rituel", "type": "item", "nom": "Composant rituel",
	"categorie": "composant", "poids": 0.1,
	"tags": ["fabrication_consommable"],
	"fabrication": {"nom": "de rituel",
					"modificateurs": {"bonus_pm": 1, "valeur": {"facteur": 1.1}}},
}

# La même, mais qui touche au SOUS-BLOC : elle doit s'y ajouter, pas le remplacer.
RITUEL_BUFF = {
	"_id": "item:composant_majeur", "type": "item", "nom": "Composant majeur",
	"categorie": "composant", "poids": 0.1,
	"fabrication": {"nom": "majeur",
					"modificateurs": {"effets": {"buffs": {"Int": 2, "Vol": 1}}}},
}


# ── Identité d'une combinaison ───────────────────────────────────────────────────

def test_ordre_des_matieres_sans_influence():
	a = fabrication.variante_id(EPEE, [{"item": "item:acier", "quantite": 2},
									   {"item": "item:Cristal_de_feu", "quantite": 1}])
	b = fabrication.variante_id(EPEE, [{"item": "item:Cristal_de_feu", "quantite": 1},
									   {"item": "item:acier", "quantite": 2}])
	assert a == b


def test_quantites_agregees_et_triees():
	# Deux lignes de la même matière valent une ligne de quantité cumulée.
	une_ligne = fabrication.normaliser_matieres([{"item": "item:acier", "quantite": 3}])
	deux_lignes = fabrication.normaliser_matieres([{"item": "item:acier", "quantite": 1},
												   {"item": "item:acier", "quantite": 2}])
	assert une_ligne == deux_lignes == [{"item": "item:acier", "quantite": 3}]


def test_forme_chaine_acceptee_et_entrees_vides_ecartees():
	assert fabrication.normaliser_matieres(["item:acier", {"item": None}, 42, {}]) == \
		[{"item": "item:acier", "quantite": 1}]


def test_quantite_differente_donne_une_variante_differente():
	un = fabrication.variante_id(EPEE, [{"item": "item:acier", "quantite": 1}])
	deux = fabrication.variante_id(EPEE, [{"item": "item:acier", "quantite": 2}])
	assert un != deux


def test_signature_stable_entre_deux_appels():
	# `hash()` natif est salé par processus : deux redémarrages donneraient deux ids.
	assert fabrication.signature("item:Epee_longue", [{"item": "item:acier", "quantite": 1}]) == \
		fabrication.signature("item:Epee_longue", [{"item": "item:acier", "quantite": 1}])


def test_id_de_variante_prefixe_par_le_slug_du_base():
	vid = fabrication.variante_id(EPEE, [{"item": "item:acier", "quantite": 1}])
	assert vid.startswith("item:Epee_longue_")
	assert len(vid.rsplit("_", 1)[-1]) == fabrication.SIGNATURE_LONGUEUR


# ── Ce qu'une matière apporte ────────────────────────────────────────────────────

def test_matiere_sans_bloc_fabrication_napporte_rien():
	props = fabrication.proprietes_matiere(BOIS)
	assert props == {"nom": "", "modificateurs": {}}


def test_liste_blanche_ignore_les_champs_interdits():
	piegee = {"_id": "item:piege", "fabrication": {"modificateurs": {
		"slots": ["tete"], "sorts": ["sort:boule_de_feu"], "type": "sort",
		"_id": "item:autre", "bonus_degats": 1,
	}}}
	assert fabrication.proprietes_matiere(piegee)["modificateurs"] == {"bonus_degats": 1}


def test_bonus_additifs_cumules_avec_la_quantite():
	mods = fabrication.appliquer_modificateurs(EPEE, [(ACIER, 2)])
	# base 3 + 2 lingots × le fixe du barème (acier sans rareté ⇒ `RARETE_PAR_DEFAUT`)
	_des, fixe = fabrication.BAREME_DEGATS[fabrication.RARETE_PAR_DEFAUT]
	assert mods["bonus_degats"] == 3 + 2 * fixe


def test_fusion_des_bonus_de_caracteristique_et_des_effets():
	mods = fabrication.appliquer_modificateurs(EPEE, [(CRISTAL, 1), (CRISTAL, 1)])
	assert mods["bonus"] == {"Int": 4}
	assert mods["effets"] == {"degats_feu": 8}


SANG = {"_id": "item:sang", "nom": "Sang", "categorie": "composant",
		"fabrication": {"nom": "Sanglante", "modificateurs": {"bonus_pv": 2, "bonus": {"V": 1}}}}
COEUR = {"_id": "item:coeur", "nom": "Cœur", "categorie": "composant",
		 "fabrication": {"nom": "du Courage", "modificateurs": {"bonus": {"V": 1, "F": 1}}}}
AILE = {"_id": "item:pegase_aile", "nom": "Aile de Pégase", "categorie": "composant",
		"fabrication": {"nom": "Ailé", "modificateurs": {"bonus": {"V": 3, "Ag": 1}}}}
LOURD = {"_id": "item:plomb", "nom": "Plomb", "categorie": "composant",
		 "fabrication": {"nom": "plombé", "modificateurs": {"bonus": {"V": -1}}}}
BOTTES = {"_id": "item:Bottes", "type": "item", "nom": "Bottes", "categorie": "armure",
		  "slots": ["pieds"], "bonus_pa": 1, "bonus": {"V": 1}}


def test_vitesse_composee_par_max_entre_matieres_et_base():
	# Sang + Cœur ne font pas +2 V, et le +1 V du base ne s'ajoute pas au +3 de l'aile.
	assert fabrication.appliquer_modificateurs(BOTTES, [(SANG, 1), (COEUR, 1)])["bonus"] == {"V": 1, "F": 1}
	assert fabrication.appliquer_modificateurs(BOTTES, [(AILE, 1), (SANG, 1)])["bonus"] == {"V": 3, "Ag": 1}
	# La quantité ne multiplie pas la Vitesse ; les autres bonus, si.
	assert fabrication.appliquer_modificateurs(BOTTES, [(COEUR, 3)])["bonus"] == {"V": 1, "F": 3}


def test_malus_de_vitesse_additif_contre_le_meilleur_bonus():
	assert fabrication.appliquer_modificateurs(BOTTES, [(AILE, 1), (LOURD, 1)])["bonus"] == {"V": 2, "Ag": 1}
	assert "bonus" not in fabrication.appliquer_modificateurs(CASQUE, [(SANG, 1), (LOURD, 1)])


# ── Les sous-blocs d'un consommable (`effets.buffs`) ────────────────────────────

def test_un_sous_bloc_du_base_survit_a_la_variante():
	"""⚠️ Constaté en jeu : « Bougie arcanique de rituel » avait perdu le +5 Int de sa base.
	Le nettoyage jugeait chaque valeur au nombre qu'elle vaut, et `{"Int": 5}` ne valant aucun
	nombre, le sous-bloc partait avec les zéros. 53 items du dump portent `effets.buffs`."""
	mods = fabrication.appliquer_modificateurs(BOUGIE, [(RITUEL, 1)])
	assert mods["effets"] == {"duree": 8, "regen_pm": 3, "buffs": {"Int": 5}}
	# Un consommable ne reçoit que des `effets` : le +1 PM du composant n'aurait servi à rien
	# (la bougie ne s'équipe pas) — cf. test_bonus_hors_famille_*.
	assert "bonus_pm" not in mods


def test_le_doc_de_base_nest_jamais_mute():
	"""⚠️ Il sort du cache de requête (`get_doc` mémorise les `item:`) : une copie de surface
	laisserait la fusion écrire dans le sous-bloc du base, pour toute la requête."""
	avant = json.loads(json.dumps(BOUGIE))
	fabrication.appliquer_modificateurs(BOUGIE, [(RITUEL_BUFF, 3)])
	assert BOUGIE == avant


def test_un_sous_bloc_se_fusionne_clé_a_clé():
	# Même règle qu'un cran plus haut : on ADDITIONNE, quantité comprise.
	mods = fabrication.appliquer_modificateurs(BOUGIE, [(RITUEL_BUFF, 3)])
	assert mods["effets"]["buffs"] == {"Int": 5 + 2 * 3, "Vol": 1 * 3}


def test_un_sous_bloc_neuf_sapporte_aussi():
	nu = {"_id": "item:Bougie_nue", "nom": "Bougie", "categorie": "consommable",
		  "effets": {"duree": 4}}
	mods = fabrication.appliquer_modificateurs(nu, [(RITUEL_BUFF, 1)])
	assert mods["effets"] == {"duree": 4, "buffs": {"Int": 2, "Vol": 1}}


def test_une_matiere_mal_redigee_neffface_pas_le_sous_bloc():
	"""Un nombre là où la pièce porte un sous-bloc : le base l'emporte. Une matière mal
	rédigée n'apporte rien, elle ne casse rien — surtout pas ce qui était déjà là."""
	casse = {"_id": "item:x", "fabrication": {"modificateurs": {"effets": {"buffs": 7}}}}
	mods = fabrication.appliquer_modificateurs(BOUGIE, [(casse, 1)])
	assert mods["effets"]["buffs"] == {"Int": 5}


def test_un_sous_bloc_vide_ne_sinvente_pas():
	# Le nettoyage reste vrai un cran plus bas : un buff qui retombe à zéro ne s'écrit pas.
	annule = {"_id": "item:x", "fabrication": {"modificateurs": {"effets": {"buffs": {"Int": -5}}}}}
	mods = fabrication.appliquer_modificateurs(BOUGIE, [(annule, 1)])
	assert "buffs" not in mods["effets"]
	assert mods["effets"] == {"duree": 8, "regen_pm": 3}


def test_restriction_prend_le_plus_exigeant():
	# Le base exige F 12, l'acier F 14 : alourdir ne peut pas rendre l'arme plus facile.
	mods = fabrication.appliquer_modificateurs(EPEE, [(ACIER, 1)])
	assert mods["restriction"] == {"F": 14}


def test_rarete_monte_jamais_ne_descend():
	mods = fabrication.appliquer_modificateurs(EPEE, [(CRISTAL, 1)])
	assert mods["rarete"] == "rare"
	# L'échelle est relue depuis MULT_RARETE, pas retapée ici.
	assert character_stats.MULT_RARETE["rare"] > character_stats.MULT_RARETE["commun"]


def test_composition_commutative():
	a = fabrication.appliquer_modificateurs(EPEE, [(ACIER, 1), (CRISTAL, 1)])
	b = fabrication.appliquer_modificateurs(EPEE, [(CRISTAL, 1), (ACIER, 1)])
	assert a == b


def test_de_de_degats_borne():
	# Le dé du BASE, sans dé de matière, reste un nombre de faces borné.
	enorme = dict(EPEE, bonus_degats_dice=999)
	mods = fabrication.appliquer_modificateurs(enorme, [(CRISTAL, 1)])
	assert mods["bonus_degats_dice"] == fabrication.DICE_MAX


def test_le_de_d_une_matiere_suit_le_bareme_pas_la_donnee():
	enorme = {"_id": "item:x", "rarete": "rare",
			  "fabrication": {"modificateurs": {"bonus_degats_dice": 999, "bonus_degats": 40}}}
	des, fixe = fabrication.BAREME_DEGATS["rare"]
	assert fabrication.proprietes_matiere(enorme)["modificateurs"] == \
		{"bonus_degats_dice": des, "bonus_degats": fixe}


def test_facteur_hors_bornes_clampe():
	fou = {"_id": "item:x", "fabrication": {"modificateurs": {"poids": {"facteur": 1000}}}}
	doc = fabrication.variante_doc(EPEE, [(fou, 1)])
	assert doc["poids"] == round(2.0 * fabrication.FACTEUR_MAX, 2)


def test_facteur_malforme_est_neutre():
	casse = {"_id": "item:x", "fabrication": {"modificateurs": {"poids": {"facteur": "lourd"}}}}
	doc = fabrication.variante_doc(EPEE, [(casse, 1)])
	assert doc["poids"] == 2.0


# ── Le doc de la variante ────────────────────────────────────────────────────────

def test_variante_herite_des_caracteristiques_intrinseques():
	doc = fabrication.variante_doc(EPEE, [(ACIER, 1)])
	assert doc["categorie"] == "arme"
	assert doc["slots"] == ["main_droite"]
	assert doc["tags"] == ["cac", "tranchant"]
	assert doc["portee"] == 1
	assert doc["type"] == "item"


def test_variante_ne_recopie_ni_rev_ni_fabrication_du_base():
	base_derive = dict(EPEE, _rev="7-abc", fabrication={"base_item": "item:autre_chose"})
	doc = fabrication.variante_doc(base_derive, [(ACIER, 1)])
	assert "_rev" not in doc
	assert doc["fabrication"]["base_item"] == "item:Epee_longue"


def test_description_garde_le_texte_initial_puis_nomme_les_matieres():
	base = dict(EPEE, description="Lame droite à une main.")
	doc = fabrication.variante_doc(base, [(CRISTAL, 1), (ACIER, 2)])
	# Matières dans l'ordre NORMALISÉ (par id), quantité affichée au-delà de 1.
	assert doc["description"] == \
		"Lame droite à une main. Façonné sur mesure : Cristal de feu, Lingot d'acier ×2."
	# Même combinaison saisie dans un autre ordre : même texte.
	assert fabrication.variante_doc(base, [(ACIER, 2), (CRISTAL, 1)])["description"] == doc["description"]


def test_description_sans_texte_initial_ni_matiere():
	assert fabrication.description_variante(EPEE, [(ACIER, 1)]) == "Façonné sur mesure : Lingot d'acier."
	assert "description" not in fabrication.variante_doc(EPEE, [])


def test_nom_compose_dans_lordre_normalise():
	# L'ordre d'affichage suit l'ordre des matières telles qu'on les passe : c'est l'appelant
	# qui normalise avant d'appeler. Les deux fragments doivent être présents.
	doc = fabrication.variante_doc(EPEE, [(ACIER, 1), (CRISTAL, 1)])
	assert doc["nom"].startswith("Épée longue")
	assert "en acier" in doc["nom"] and "au cristal de feu" in doc["nom"]


def test_nom_inchange_si_aucune_matiere_ne_porte_de_fragment():
	doc = fabrication.variante_doc(EPEE, [(BOIS, 1)])
	assert doc["nom"] == "Épée longue"


def test_poids_min_max_conserve_sa_forme():
	base = dict(EPEE, poids=[1.0, 3.0])
	doc = fabrication.variante_doc(base, [(ACIER, 1)])
	assert doc["poids"] == [round(1.0 * 1.1, 2), round(3.0 * 1.1, 2)]


def _maj(base, distinctes):
	"""Base + façon + complexité : la majoration d'un devis (`facon_et_complexite`)."""
	facon, sup = fabrication.facon_et_complexite(base, distinctes)
	return base + facon + sup


def test_valeur_explicite_figee_a_la_creation():
	# ACIER ne porte aucun facteur `valeur` : bas = plancher de commande, haut = le même devis
	# aux bornes hautes du base et des matières.
	doc = fabrication.variante_doc(EPEE, [(ACIER, 1)], plancher_cuivre=180,
								   haut_base_cuivre=300, haut_matieres_cuivre=150, matieres_distinctes=1)
	assert doc["valeur"][0] == {"cu": 180}
	assert doc["valeur"][1] == {"cu": _maj(300, 1) + 150}


def test_facteur_valeur_ne_multiplie_que_le_haut_du_base():
	# La matière est déjà comptée à son prix : la multiplier aussi la comptait deux fois
	# (adamantite à 200 000 cu × 3,5 → une calotte revendue 8 M). Le bas reste le plancher.
	facteur = CRISTAL["fabrication"]["modificateurs"]["valeur"]["facteur"]
	doc = fabrication.variante_doc(EPEE, [(CRISTAL, 1)], plancher_cuivre=10_200,
								   haut_base_cuivre=300, haut_matieres_cuivre=30_000, matieres_distinctes=1)
	assert doc["valeur"][0] == {"cu": 10_200}
	assert doc["valeur"][1] == {"cu": _maj(int(round(300 * facteur)), 1) + 30_000}


def test_produit_des_facteurs_plafonne():
	enorme = dict(CRISTAL, _id="item:Enorme", fabrication={
		"nom": "énorme", "modificateurs": {"valeur": {"facteur": fabrication.FACTEUR_MAX}}})
	doc = fabrication.variante_doc(EPEE, [(enorme, 1), (CRISTAL, 1)], plancher_cuivre=1,
								   haut_base_cuivre=100, matieres_distinctes=2)
	base = int(round(100 * character_stats.COMMANDE_FACTEUR_VALEUR_MAX))
	assert doc["valeur"][1] == {"cu": _maj(base, 2)}


def test_haut_jamais_sous_le_bas():
	assert fabrication.valeur_variante(500, 10, 0, 1) == [{"cu": 500}, {"cu": 500}]
	assert fabrication.valeur_variante(0, 0) == [{"cu": 1}, {"cu": 1}]


def test_devis_et_valeur_partagent_facon_et_complexite():
	# Le haut d'une variante est EXACTEMENT un devis aux bornes hautes (facteur 1).
	d = commande.devis(2400, 279, 0, 3)
	assert fabrication.valeur_variante(1, 2400, 279, 3)[1] == {"cu": d["total"]}


def test_valeur_independante_du_devis_du_client():
	# Mêmes fourchettes ⇒ même valeur : la relation, le stock et ce que le client apporte
	# n'entrent pas dans le prix d'une variante (ils faisaient varier trois anneaux de ×2,4).
	kw = dict(plancher_cuivre=200, haut_base_cuivre=300, haut_matieres_cuivre=240, matieres_distinctes=2)
	a = fabrication.variante_doc(EPEE, [(CRISTAL, 1), (ACIER, 1)], **kw)
	b = fabrication.variante_doc(EPEE, [(ACIER, 1), (CRISTAL, 1)], **kw)
	assert a["valeur"] == b["valeur"]


def test_bloc_de_tracabilite_complet():
	doc = fabrication.variante_doc(EPEE, [(ACIER, 2), (CRISTAL, 1)],
								   lieu_id="lieu:forge", now=1758300000)
	trace = doc["fabrication"]
	assert trace["base_item"] == "item:Epee_longue"
	assert trace["matieres"] == [{"item": "item:Cristal_de_feu", "quantite": 1},
								 {"item": "item:acier", "quantite": 2}]
	assert trace["lieu"] == "lieu:forge"
	assert trace["cree_at"] == 1758300000
	assert trace["recette"].startswith(fabrication.PREFIXE_RECETTE)


# ── La recette générée ───────────────────────────────────────────────────────────

def test_recette_porte_le_drapeau_sur_commande():
	rec = fabrication.recette_variante_doc(EPEE, [(ACIER, 1)], "armurerie")
	assert rec[fabrication.CLE_SUR_COMMANDE] is True
	assert rec["type"] == "recette"
	assert rec["lieu_categorie"] == "armurerie"


def test_le_base_est_un_intrant_de_la_recette():
	rec = fabrication.recette_variante_doc(EPEE, [(ACIER, 2)], "armurerie")
	assert rec["matieres_premieres"][0] == {"item": "item:Epee_longue", "quantite": 1}
	assert {"item": "item:acier", "quantite": 2} in rec["matieres_premieres"]


def test_objet_final_resout_vers_la_variante():
	from utils import marche
	rec = fabrication.recette_variante_doc(EPEE, [(ACIER, 1)], "armurerie")
	assert marche.objet_final_item_id(rec["objet_final"]) == fabrication.variante_id(EPEE, [{"item": "item:acier"}])


def test_recette_lisible_par_recette_matieres():
	from utils import marche
	rec = fabrication.recette_variante_doc(EPEE, [(ACIER, 2), (CRISTAL, 1)], "armurerie")
	entrees = dict(marche.recette_matieres(rec))
	assert entrees["item:Epee_longue"] == 1
	assert entrees["item:acier"] == 2
	assert entrees["item:Cristal_de_feu"] == 1


# ── assurer_variante : idempotence et collisions ─────────────────────────────────

def _fausse_db(seed=None):
	db = dict(seed or {})

	def get_doc(doc_id):
		return db.get(doc_id)

	def save_doc(doc):
		db[doc["_id"]] = doc
		return doc

	return db, get_doc, save_doc


def test_premiere_commande_cree_item_et_recette():
	db, get_doc, save_doc = _fausse_db()
	doc, cree = fabrication.assurer_variante(EPEE, [(ACIER, 1)], {"_id": "lieu:forge", "categorie": "armurerie"},
											 get_doc, save_doc)
	assert cree is True
	assert doc["_id"] in db
	assert doc["fabrication"]["recette"] in db


def test_seconde_commande_ne_recree_rien():
	db, get_doc, save_doc = _fausse_db()
	fabrication.assurer_variante(EPEE, [(ACIER, 1)], {"_id": "lieu:forge", "categorie": "armurerie"},
								 get_doc, save_doc)
	avant = dict(db)
	doc, cree = fabrication.assurer_variante(EPEE, [(ACIER, 1)], {"_id": "lieu:forge", "categorie": "armurerie"},
											 get_doc, save_doc)
	assert cree is False
	assert db == avant          # aucun doc ajouté
	assert doc is avant[doc["_id"]]  # le doc existant est rendu tel quel, jamais réécrit


def test_doc_existant_jamais_retouche():
	# Le contenu d'une variante déjà vendue ne doit pas bouger sous son acheteur.
	db, get_doc, save_doc = _fausse_db()
	doc, _ = fabrication.assurer_variante(EPEE, [(ACIER, 1)], {"_id": "lieu:forge", "categorie": "armurerie"},
										  get_doc, save_doc, haut_base_cuivre=100)
	doc["nom"] = "Nom gravé par le premier artisan"
	relu, cree = fabrication.assurer_variante(EPEE, [(ACIER, 1)], {"_id": "lieu:autre", "categorie": "grand_arsenal"},
											  get_doc, save_doc, haut_base_cuivre=99999)
	assert cree is False
	assert relu["nom"] == "Nom gravé par le premier artisan"


def test_id_occupe_par_autre_chose_leve():
	# Un PUT complet écraserait le doc en silence (CLAUDE.md §11) : on refuse d'écrire.
	vid = fabrication.variante_id(EPEE, [{"item": "item:acier", "quantite": 1}])
	db, get_doc, save_doc = _fausse_db({vid: {"_id": vid, "type": "item", "nom": "Autre chose"}})
	try:
		fabrication.assurer_variante(EPEE, [(ACIER, 1)], {"_id": "lieu:forge", "categorie": "armurerie"},
									 get_doc, save_doc)
	except ValueError:
		return
	raise AssertionError("une collision d'_id doit lever, pas écraser")


# ── Bonus selon la famille de la pièce (`borner_hors_famille`) ──────────────────

MITHRIL = {
	"_id": "item:mithril", "type": "item", "nom": "Lingot de mithril", "categorie": "metal",
	"tags": ["fabrication_arme", "fabrication_armure"],
	"fabrication": {"nom": "en mithril",
					"modificateurs": {"bonus_degats": 3, "bonus_pa": 3, "bonus_cc": 2,
									  "bonus_pm": 4, "bonus": {"Ag": 2}}},
}
CASQUE = {"_id": "item:Casque", "type": "item", "nom": "Casque", "categorie": "armure",
		  "slots": ["tete"], "bonus_pa": 2, "poids": 2.0}
FOUET = {"_id": "item:Fouet", "type": "item", "nom": "Fouet", "categorie": "arme",
		 "slots": ["main_droite", "main_gauche"], "bonus_degats": 1, "poids": 1.0}
DAGUE_PARADE = {"_id": "item:Dague_de_parade", "type": "item", "nom": "Dague de parade",
				"categorie": "arme", "slots": ["main_gauche"], "bonus_pa": 2, "bonus_degats": 1}
ANNEAU = {"_id": "item:Anneau", "type": "item", "nom": "Anneau", "categorie": "armure",
		  "slots": ["anneau_1", "anneau_2"], "bonus_pm": 2}


def test_famille_de_la_piece():
	assert fabrication.famille_piece(EPEE) == "arme"
	assert fabrication.famille_piece(CASQUE) == "armure"
	assert fabrication.famille_piece(ANNEAU) == "bijou"
	assert fabrication.famille_piece({"categorie": "armure", "slots": ["main_gauche"]}) == "armure"
	assert fabrication.famille_piece(BOUGIE) == "consommable"
	assert fabrication.famille_piece({"categorie": "outil"}) is None


def test_bonus_hors_famille_une_armure_ne_donne_pas_de_degats():
	mods = fabrication.appliquer_modificateurs(CASQUE, [(MITHRIL, 1)])
	assert "bonus_degats" not in mods and "bonus_cc" not in mods
	pa = fabrication.BAREME_PA[fabrication.RARETE_PAR_DEFAUT]   # mithril de fixture sans rareté
	assert mods["bonus_pa"] == 2 + pa and mods["bonus_pm"] == 4 and mods["bonus"] == {"Ag": 2}


def test_bonus_hors_famille_une_arme_ne_donne_pas_de_points_d_armure():
	mods = fabrication.appliquer_modificateurs(FOUET, [(MITHRIL, 1)])
	assert "bonus_pa" not in mods and "bonus_pm" not in mods
	_des, fixe = fabrication.BAREME_DEGATS[fabrication.RARETE_PAR_DEFAUT]
	assert mods["bonus_degats"] == 1 + fixe and mods["bonus_cc"] == 2 and mods["bonus"] == {"Ag": 2}


def test_bonus_hors_famille_renforce_ce_que_le_base_porte_deja_plafonne(monkeypatch):
	"""Dague de parade : ses PA de base sont renforcés, jusqu'à base × plafond."""
	plafond = character_stats.FABRICATION_PLAFOND_HORS_FAMILLE
	mods = fabrication.appliquer_modificateurs(DAGUE_PARADE, [(MITHRIL, 1)])
	pa = fabrication.BAREME_PA[fabrication.RARETE_PAR_DEFAUT]
	assert mods["bonus_pa"] == min(2 + pa, 2 * plafond)
	monkeypatch.setattr(character_stats, "FABRICATION_PLAFOND_HORS_FAMILLE", 1.0)
	mods = fabrication.appliquer_modificateurs(DAGUE_PARADE, [(MITHRIL, 1)])
	assert mods["bonus_pa"] == 2   # 2 × 1,0


def test_bonus_hors_famille_un_bijou_ne_protege_ni_ne_blesse():
	mods = fabrication.appliquer_modificateurs(ANNEAU, [(MITHRIL, 1)])
	assert "bonus_pa" not in mods and "bonus_degats" not in mods
	assert mods["bonus_pm"] == 6


def test_borner_une_variante_existante():
	"""Correction d'un doc déjà composé (générateur) : même règle, valeurs lues sur la variante."""
	variante = {"bonus_degats": 7, "bonus_pa": 8, "bonus": {"F": 3, "R": 3}}
	fabrication.borner_hors_famille(CASQUE, variante)
	assert variante == {"bonus_pa": 8, "bonus": {"F": 3, "R": 3}}


# ── Un seul métal par pièce ─────────────────────────────────────────────────────

LINGOT_FER = {"_id": "item:fer", "nom": "Lingot de fer", "categorie": "metal", "tags": ["metal"]}
LINGOT_ACIER = {"_id": "item:acier", "nom": "Lingot d'acier", "categorie": "metal", "tags": ["metal"]}
ACIER_PLISSE = {"_id": "item:acier_plisse", "nom": "Acier plissé", "categorie": "composant",
				"tags": ["metal"]}
GRENAILLE = {"_id": "item:metaux_precieux", "nom": "Grenaille précieuse", "categorie": "metal",
			 "tags": ["fabrication_arme"]}
GEMME = {"_id": "item:gemmes", "nom": "Gemme brute", "categorie": "composant",
		 "tags": ["fabrication_arme"]}


def test_le_metal_se_lit_sur_le_tag_seul():
	# La catégorie ne compte pas : la Grenaille (catégorie metal, sans tag) reste combinable,
	# l'acier plissé (catégorie composant, tag metal) est un métal.
	assert fabrication.est_metal(LINGOT_FER) and fabrication.est_metal(ACIER_PLISSE)
	assert not fabrication.est_metal(GRENAILLE)
	assert not fabrication.est_metal(GEMME) and not fabrication.est_metal(None)


def test_deux_metaux_ne_se_combinent_pas():
	assert fabrication.metaux_combines([(LINGOT_FER, 1), (ACIER_PLISSE, 1)]) == [LINGOT_FER, ACIER_PLISSE]
	assert fabrication.metaux_combines([(LINGOT_FER, 1), (LINGOT_ACIER, 1), (GEMME, 1)])


def test_un_metal_avec_d_autres_matieres_passe():
	assert fabrication.metaux_combines([(LINGOT_FER, 1), (GEMME, 1), (GRENAILLE, 1)]) == []
	assert fabrication.metaux_combines([(GEMME, 1)]) == []


def test_deux_exemplaires_du_meme_metal_comptent_deux():
	# Indépendant du plafond COMMANDE_QUANTITE_MAX : la règle porte sur le nombre de métaux.
	assert fabrication.metaux_combines([(LINGOT_FER, fabrication.MATIERES_METAL_MAX + 1)])


# ── Barème des dégâts et des PA (Auteur, 15/11) ─────────────────────────────────

def _matiere(rarete=None, conferee=None, **mods):
	doc = {"_id": "item:m_%s" % (rarete or conferee or "x"), "nom": "M",
		   "fabrication": {"nom": "m", "modificateurs": dict(mods, **({"rarete": conferee} if conferee else {}))}}
	if rarete:
		doc["rarete"] = rarete
	return doc


def test_bareme_par_rarete_degats_et_pa():
	for rarete, (des, fixe) in fabrication.BAREME_DEGATS.items():
		mods = fabrication.proprietes_matiere(_matiere(rarete, bonus_degats=10, bonus_pa=9))["modificateurs"]
		assert mods.get("bonus_degats_dice", "") == des
		assert mods.get("bonus_degats", 0) == fixe
		assert mods["bonus_pa"] == fabrication.BAREME_PA[rarete]


def test_bareme_une_matiere_ne_depasse_jamais_d20_plus_6():
	# Règle de l'Auteur : +6 fixe et 1D20 hors de portée d'UNE matière.
	for des, fixe in fabrication.BAREME_DEGATS.values():
		assert fixe < 6
		assert not des or int(des.split("D")[1]) < 20


def test_bareme_sans_rarete_propre_lit_la_rarete_conferee():
	doc = _matiere(conferee="legendaire", bonus_degats=10)
	des, fixe = fabrication.BAREME_DEGATS["legendaire"]
	assert fabrication.rarete_matiere(doc) == "legendaire"
	assert fabrication.proprietes_matiere(doc)["modificateurs"]["bonus_degats_dice"] == des
	assert fabrication.rarete_matiere({}) == fabrication.RARETE_PAR_DEFAUT


def test_bareme_ne_touche_ni_les_malus_ni_les_autres_bonus():
	mods = fabrication.proprietes_matiere(_matiere("rare", bonus_degats=-2, bonus_pa=-1, bonus_pv=10))["modificateurs"]
	assert mods["bonus_degats"] == -2 and mods["bonus_pa"] == -1 and mods["bonus_pv"] == 10
	assert "bonus_degats_dice" not in mods


def test_les_des_des_matieres_s_ajoutent_a_ceux_de_la_piece():
	rare, legende = _matiere("rare", bonus_degats=3), _matiere("legendaire", bonus_degats=10)
	a = fabrication.appliquer_modificateurs(EPEE, [(rare, 1), (legende, 1)])
	b = fabrication.appliquer_modificateurs(EPEE, [(legende, 1), (rare, 1)])
	assert a["bonus_degats_dice"] == b["bonus_degats_dice"] == "1D6+1D10+1D6"   # base, puis du plus gros au plus petit
	fixes = fabrication.BAREME_DEGATS["rare"][1] + fabrication.BAREME_DEGATS["legendaire"][1]
	assert a["bonus_degats"] == EPEE["bonus_degats"] + fixes


def test_des_d_une_matiere_hors_famille_ignores():
	mods = fabrication.appliquer_modificateurs(CASQUE, [(_matiere("legendaire", bonus_degats=10), 1)])
	assert "bonus_degats_dice" not in mods and "bonus_degats" not in mods


# ── Une matière par famille, une partie par créature ────────────────────────────

CUIR_A = {"_id": "item:cuir", "nom": "Cuir", "tags": ["cuir"]}
CUIR_B = {"_id": "item:Peau_chamoisee", "nom": "Peau chamoisée", "tags": ["cuir"]}
QUEUE = {"_id": "item:dragon_rouge_queue", "nom": "Queue", "sous_categorie": "carcasse",
		 "rarete": "tres_rare", "source_espece": "espece:dragon_rouge"}
ECAILLES = {"_id": "item:ecailles_dragon_rouge", "nom": "Écailles", "sous_categorie": "matiere_legendaire",
			"source_espece": "espece:dragon_rouge",
			"fabrication": {"nom": "x", "modificateurs": {"rarete": "rare"}}}
PATTE_LEGENDE = {"_id": "item:zmey_patte", "nom": "Patte", "sous_categorie": "carcasse",
				 "rarete": "legendaire", "source_espece": "espece:zmey"}
CENDRE_LEGENDE = {"_id": "item:cendre", "nom": "Cendre", "sous_categorie": "matiere_legendaire",
				  "fabrication": {"nom": "x", "modificateurs": {"rarete": "legendaire"}}}


def test_familles_lues_dans_la_donnee():
	assert fabrication.familles_matiere(LINGOT_FER) == ["metal"]
	assert fabrication.familles_matiere(CUIR_A) == ["cuir"]
	assert fabrication.familles_matiere(PATTE_LEGENDE) == ["monstre"]
	# Une carcasse sans créature d'origine reste une matière de monstre (sous-catégorie).
	assert fabrication.familles_matiere({"sous_categorie": "carcasse"}) == ["monstre"]
	# Un sous-produit générique (sang, os…) sans créature n'en est pas (Auteur 20/12).
	assert fabrication.familles_matiere({"_id": "item:sang", "nom": "Sang"}) == []
	assert fabrication.familles_matiere({"tags": ["bois"]}) == ["bois"]
	assert fabrication.familles_matiere(CENDRE_LEGENDE) == []      # légendaire sans créature : aucune place
	assert fabrication.familles_matiere(ECAILLES) == ["monstre"]
	assert fabrication.familles_matiere(GRENAILLE) == []
	assert set(fabrication.LIBELLES_FAMILLE) >= set(fabrication.TAGS_FAMILLE)


def test_une_seule_matiere_par_famille():
	(c,) = fabrication.conflits_combinaison([(CUIR_A, 1), (CUIR_B, 1), (GEMME, 1)])
	assert c["motif"] == "famille" and c["cle"] == "cuir" and c["docs"] == [CUIR_A, CUIR_B]
	assert fabrication.conflits_combinaison([(CUIR_A, 1), (LINGOT_FER, 1), (GEMME, 1)]) == []


def test_deux_exemplaires_d_une_famille_comptent_deux():
	assert fabrication.conflits_combinaison([(CUIR_A, fabrication.MATIERES_PAR_FAMILLE_MAX + 1)])


def test_la_rarete_n_est_pas_une_famille():
	# Auteur 20/12 : « une seule légendaire » retirée — une relique de monstre et un cristal
	# légendaire tiennent ensemble, chacun à sa place.
	assert fabrication.conflits_combinaison([(PATTE_LEGENDE, 1), (CENDRE_LEGENDE, 1)]) == []
	assert fabrication.conflits_combinaison([(PATTE_LEGENDE, 1), (CRISTAL_CONCORDE, 1)]) == []


def test_une_seule_matiere_de_monstre_quelle_que_soit_la_creature():
	peau = {"_id": "item:peau_kraken", "nom": "Peau", "rarete": "tres_rare",
			"source_espece": "espece:kraken"}
	(c,) = fabrication.conflits_combinaison([(ECAILLES, 1), (peau, 1)])
	assert c == {"motif": "famille", "cle": "monstre", "docs": [ECAILLES, peau]}


# Un seul cristal par objet (Auteur, 19/12/2026) : la sous-catégorie `cristal` est une famille.
CRISTAL_AURORE = {"_id": "item:cristal_compose_d_aurore", "nom": "Aurore", "sous_categorie": "cristal",
				  "rarete": "tres_rare"}
CRISTAL_CONCORDE = {"_id": "item:cristal_de_concorde", "nom": "Concorde", "sous_categorie": "cristal",
					"rarete": "legendaire"}


def test_un_seul_cristal_par_objet():
	assert fabrication.familles_matiere(CRISTAL_AURORE) == ["cristal"]
	assert fabrication.familles_matiere(CRISTAL_CONCORDE) == ["cristal"]
	(c,) = fabrication.conflits_combinaison([(CRISTAL_AURORE, 1), (CRISTAL_CONCORDE, 1)])
	assert c["motif"] == "famille" and c["cle"] == "cristal"
	assert fabrication.LIBELLES_FAMILLE["cristal"]
	assert fabrication.conflits_combinaison([(CRISTAL_AURORE, 1), (LINGOT_FER, 1), (QUEUE, 1)]) == []


def test_une_seule_partie_par_creature():
	(c,) = fabrication.conflits_combinaison([(QUEUE, 1), (ECAILLES, 1)])
	assert c["cle"] == "monstre" and c["docs"] == [QUEUE, ECAILLES]
	(c,) = fabrication.conflits_combinaison([(QUEUE, 1), (PATTE_LEGENDE, 1)])
	assert c["cle"] == "monstre"
	assert fabrication.creature_matiere(CUIR_A) == ""
