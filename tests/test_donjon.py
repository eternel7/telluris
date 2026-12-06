"""Donjons et commissions d'éradication (utils/donjon.py) — logique pure, sans DB.

Les dépendances DB sont injectées (get_doc_fn / find_docs_fn). Le monde de test : un donjon
d'une salle (`lieu:mine`, une battle map avec `cells`) peuplé de deux espèces, et quatre
profils de grades croissants dont un réservé aux créatures « magie » — c'est lui qui doit
être écarté quand on résout le grade de l'élite d'un gobelin (filtre `restriction_tags ⊆
tags de l'espèce`, comme pour les quêtes de chasse).

Le point que ces tests verrouillent : une commission est une quête `chasse` ORDINAIRE
(`objectif.type == "chasse"`, progressée par `quetes.maj_progress_chasse`), distinguée d'une
épreuve de rang par son seul `source == "commission"`.
"""

import pytest

from models import character_stats
from utils import donjon, quetes


# ── Monde de test ────────────────────────────────────────────────────────────────

def _espece(eid, nom, tags):
	return {"_id": eid, "type": "espece", "nom": nom, "tags": list(tags),
			"base_attributes": {k: {"min": 4, "max": 8} for k in
								("V", "F", "R", "Ag", "Vol", "Int", "Cha", "Ch")}}


GOBELIN = _espece("espece:gobelin", "Gobelin", ["humanoide", "petite_taille"])
ARAIGNEE = _espece("espece:araignee_geante", "Araignee Geante", ["monstre", "venin"])
SORCIER = _espece("espece:sorcier", "Sorcier", ["humanoide", "magie"])


def _profil(pid, niveau, restr=None):
	return {"_id": pid, "type": "profil", "nom": pid.split(":")[-1].title(),
			"niveau": niveau, "restriction_tags": restr or []}


NOVICE = _profil("profil:novice", 1)
COMBATTANT = _profil("profil:combattant", 2)
SEIGNEUR = _profil("profil:seigneur", 6)
# Niveau 6 comme le seigneur, mais réservé à « magie » : jamais l'élite d'un gobelin.
SEIGNEUR_MAGE = _profil("profil:seigneur_mage", 6, ["magie"])
PROFILS = [NOVICE, COMBATTANT, SEIGNEUR, SEIGNEUR_MAGE]

MINE = {"_id": "lieu:mine", "type": "lieu", "label": "La mine aux cristaux",
		"categorie": "battle_map", "image": "map0021.png",
		"dimensions": {"x": 4, "y": 4}, "cells": [[1] * 4 for _ in range(4)]}
# Une salle SANS grille : elle ne doit jamais être tirée (le décor du donjon serait perdu).
SALLE_SANS_GRILLE = {"_id": "lieu:salle_vide", "type": "lieu", "categorie": "battle_map"}

BUREAU = {"_id": "lieu:bureau", "type": "lieu", "label": "Bureau du maître de guilde",
		  "categorie": "bureau_maitre_guilde", "lieu_parent": "lieu:auxerre"}

DONJON = {
	"_id": "donjon:mine", "type": "donjon", "nom": "Le donjon-mine",
	"portail": "lieu:portail",
	"battle_maps": [{"lieu": "lieu:mine",
					 "especes": ["espece:gobelin", "espece:araignee_geante"]}],
}

DOCS = {d["_id"]: d for d in
		(GOBELIN, ARAIGNEE, SORCIER, MINE, SALLE_SANS_GRILLE, BUREAU, DONJON, *PROFILS)}


def get_doc(doc_id):
	return DOCS.get(doc_id)


def find_docs(selector):
	t = (selector or {}).get("type")
	return [d for d in DOCS.values() if d.get("type") == t]


def _character(**extra):
	# ⚠️ La bourse vit en champs de PREMIER NIVEAU (`or`/`argent`/`cuivre`), pas dans un
	# sous-dict `money` : c'est ce que mutent `credit_character`/`money_to_cuivre`.
	return {"_id": "character:1", "user_id": "user:1", "inventaire": [],
			"quetes_actives": [], "quetes_terminees": [],
			"attribute_points": 0, "xp": 0, "niveau": 1,
			"or": 0, "argent": 0, "cuivre": 0, **extra}


@pytest.fixture(autouse=True)
def graine(monkeypatch):
	"""Tirages déterministes : `tirer_cible` et `_profil_max_compatible` font des choix."""
	import random
	monkeypatch.setattr(random, "choice", lambda seq: list(seq)[0])


# ---------------------------------------------------------------------------
# Lecture du doc donjon
# ---------------------------------------------------------------------------

def test_battle_map_entry_trouve_la_salle():
	assert donjon.battle_map_entry(DONJON, "lieu:mine")["lieu"] == "lieu:mine"
	assert donjon.battle_map_entry(DONJON, "lieu:ailleurs") is None


def test_battle_maps_de_ignore_les_entrees_mal_formees():
	doc = {"battle_maps": [{"especes": ["espece:gobelin"]}, "pas un dict",
						   {"lieu": "lieu:mine"}]}
	assert [e["lieu"] for e in donjon.battle_maps_de(doc)] == ["lieu:mine"]
	assert donjon.battle_maps_de({}) == []
	assert donjon.battle_maps_de(None) == []


def test_donjon_de_lieu_est_le_seul_lien_salle_vers_donjon():
	assert donjon.donjon_de_lieu("lieu:mine", find_docs)["_id"] == "donjon:mine"
	# Une battle map ordinaire (décor de combat tiré au hasard) n'appartient à aucun donjon.
	assert donjon.donjon_de_lieu("lieu:salle_vide", find_docs) is None
	assert donjon.donjon_de_lieu(None, find_docs) is None


def test_especes_de_salle_ne_renvoie_que_les_docs_existants():
	doc = {"battle_maps": [{"lieu": "lieu:mine",
							"especes": ["espece:gobelin", "espece:fantome"]}]}
	assert [e["_id"] for e in donjon.especes_de_salle(doc, "lieu:mine", get_doc)] \
		== ["espece:gobelin"]


# ---------------------------------------------------------------------------
# Grade de l'élite
# ---------------------------------------------------------------------------

def test_profil_max_compatible_prend_le_plus_haut_niveau():
	assert donjon._profil_max_compatible(GOBELIN, PROFILS)["_id"] == "profil:seigneur"


def test_profil_max_compatible_ecarte_les_profils_restreints():
	# `profil:seigneur_mage` est de même niveau que `profil:seigneur`, mais réservé à « magie ».
	for _ in range(10):
		assert donjon._profil_max_compatible(GOBELIN, PROFILS)["_id"] != "profil:seigneur_mage"
	# Une créature qui PORTE le tag y a droit (et il n'est alors pas écarté du pool).
	compat = [p["_id"] for p in PROFILS
			  if set(p["restriction_tags"]) <= set(SORCIER["tags"])]
	assert "profil:seigneur_mage" in compat


def test_profil_max_compatible_sans_profil_du_tout():
	assert donjon._profil_max_compatible(GOBELIN, []) is None
	assert donjon._profil_max_compatible(GOBELIN, None) is None


# ---------------------------------------------------------------------------
# niveau_max — le bouton de difficulté (un donjon n'a pas de zones pour le borner)
# ---------------------------------------------------------------------------

def test_niveau_max_de_salle_prime_sur_donjon():
	d = {"niveau_max": 2, "battle_maps": [{"lieu": "lieu:a", "niveau_max": 5},
										  {"lieu": "lieu:b"}]}
	assert donjon.niveau_max_de(d, "lieu:a") == 5   # la salle prime
	assert donjon.niveau_max_de(d, "lieu:b") == 2   # repli sur le donjon
	assert donjon.niveau_max_de(d) == 2


def test_niveau_max_de_absent_est_sans_borne():
	assert donjon.niveau_max_de(DONJON, "lieu:mine") is None
	assert donjon.niveau_max_de({}, "lieu:mine") is None


def test_niveau_max_de_valeur_illisible_passe_a_la_source_suivante():
	# On ne DEVINE pas un plafond : ni 0 (qui bloquerait tout), ni « sans borne » (qui
	# rendrait le donjon imbattable en silence).
	d = {"niveau_max": 3, "battle_maps": [{"lieu": "lieu:a", "niveau_max": "beaucoup"}]}
	assert donjon.niveau_max_de(d, "lieu:a") == 3


def test_profils_dans_fourchette_plafond_seul():
	assert {p["_id"] for p in donjon._profils_dans_fourchette(PROFILS, 2)} \
		== {"profil:novice", "profil:combattant"}
	# Sans plafond, tout passe.
	assert len(donjon._profils_dans_fourchette(PROFILS, None)) == len(PROFILS)


def test_profils_dans_fourchette_plafond_trop_bas_retombe_sur_le_plancher():
	# Mieux vaut un donjon trop facile qu'un donjon sans monstres : sans profil,
	# instantiate_monsters retomberait sur le point médian de l'espèce, tous grades confondus.
	assert [p["_id"] for p in donjon._profils_dans_fourchette(PROFILS, 0)] == ["profil:novice"]
	assert donjon._profils_dans_fourchette([], 3) == []


# ---------------------------------------------------------------------------
# nb_monstres — l'effectif que la FICTION impose au moteur
# ---------------------------------------------------------------------------

def test_nb_monstres_absent_laisse_la_regle_du_moteur():
	"""Champ absent ⇒ None, et l'appelant retombe sur `3 + compagnons // 2` — comportement
	d'avant à la lettre, aucune migration."""
	assert donjon.nb_monstres_de(DONJON, "lieu:mine") is None
	assert donjon.nb_monstres_de({}, "lieu:mine") is None


def test_nb_monstres_suit_la_meme_cascade_que_les_bornes_de_grade():
	d = {"nb_monstres": 5, "battle_maps": [{"lieu": "lieu:a", "nb_monstres": 3},
										   {"lieu": "lieu:b"}]}
	assert donjon.nb_monstres_de(d, "lieu:a") == 3   # la salle prime
	assert donjon.nb_monstres_de(d, "lieu:b") == 5   # repli sur le donjon
	assert donjon.nb_monstres_de(d) == 5


def test_nb_monstres_est_borne():
	"""⚠️ Planché à 1 : une salle gardée sans opposition rendrait `instantiate_monsters` vide,
	donc un 422 « Ce passage ne mène à aucun danger connu » — une porte morte au lieu d'un
	combat. Plafonné pour qu'un `30` tapé à la place de `3` ne produise pas un combat
	injouable."""
	assert donjon.nb_monstres_de({"battle_maps": [{"lieu": "lieu:a", "nb_monstres": 0}]},
								 "lieu:a") == 1
	assert donjon.nb_monstres_de({"battle_maps": [{"lieu": "lieu:a", "nb_monstres": -4}]},
								 "lieu:a") == 1
	assert donjon.nb_monstres_de({"battle_maps": [{"lieu": "lieu:a", "nb_monstres": 300}]},
								 "lieu:a") == donjon.NB_MONSTRES_MAX


def test_nb_monstres_illisible_passe_a_la_source_suivante():
	# Cascade PARTAGÉE `_borne_de` : on ne devine pas un effectif.
	d = {"nb_monstres": 3, "battle_maps": [{"lieu": "lieu:a", "nb_monstres": "trois"}]}
	assert donjon.nb_monstres_de(d, "lieu:a") == 3


# ---------------------------------------------------------------------------
# niveau_min — le symétrique du plafond (mais qui LUI CÈDE en cas de conflit)
# ---------------------------------------------------------------------------

def test_niveau_min_de_suit_la_meme_cascade_que_le_plafond():
	d = {"niveau_min": 2, "battle_maps": [{"lieu": "lieu:a", "niveau_min": 4},
										  {"lieu": "lieu:b"}]}
	assert donjon.niveau_min_de(d, "lieu:a") == 4   # la salle prime
	assert donjon.niveau_min_de(d, "lieu:b") == 2   # repli sur le donjon
	assert donjon.niveau_min_de(d) == 2


def test_niveau_min_absent_ne_change_RIEN():
	"""Champ absent ⇒ comportement d'avant à la lettre — aucune migration."""
	assert donjon.niveau_min_de(DONJON, "lieu:mine") is None
	assert donjon.niveau_min_de({}, "lieu:mine") is None
	assert donjon._profils_dans_fourchette(PROFILS, 2, None) \
		== donjon._profils_dans_fourchette(PROFILS, 2)


def test_niveau_min_de_valeur_illisible_passe_a_la_source_suivante():
	# Même règle que le plafond : on ne devine pas une borne (cascade PARTAGÉE `_borne_de`).
	d = {"niveau_min": 2, "battle_maps": [{"lieu": "lieu:a", "niveau_min": "beaucoup"}]}
	assert donjon.niveau_min_de(d, "lieu:a") == 2


def test_le_plancher_ecarte_les_bas_grades():
	assert [p["_id"] for p in donjon._profils_dans_fourchette(PROFILS, None, 3)] \
		== ["profil:seigneur", "profil:seigneur_mage"]
	# Fourchette fermée des deux côtés.
	assert [p["_id"] for p in donjon._profils_dans_fourchette(PROFILS, 2, 2)] \
		== ["profil:combattant"]


def test_un_plancher_qui_ne_laisse_rien_est_IGNORE_et_le_plafond_gagne():
	"""⚠️ Le plancher CÈDE au plafond : un `niveau_min` posé par erreur au-dessus du
	`niveau_max` ne doit pas vider la salle en silence — un donjon trop tendre est un défaut
	visible, un donjon sans opposition est un blocage."""
	assert [p["_id"] for p in donjon._profils_dans_fourchette(PROFILS, 2, 5)] \
		== ["profil:novice", "profil:combattant"]
	# Idem quand aucun profil n'atteint le plancher, même sans plafond.
	assert len(donjon._profils_dans_fourchette(PROFILS, None, 99)) == len(PROFILS)
	assert donjon._profils_dans_fourchette([], 3, 2) == []


def test_tirer_cible_respecte_le_plafond_de_grade():
	"""LE test d'équilibrage : sans plafond, l'élite prend le niveau 6 de la base — un mur
	imbattable pour un joueur qui vient de décrocher son rang D."""
	sans = dict(DONJON)
	assert donjon.tirer_cible(sans, get_doc, find_docs)["profil"]["niveau"] == 6
	avec = dict(DONJON, niveau_max=2)
	assert donjon.tirer_cible(avec, get_doc, find_docs)["profil"]["niveau"] == 2


def test_tirer_cible_plafond_par_salle():
	d = {"niveau_max": 6, "battle_maps": [
		{"lieu": "lieu:mine", "especes": ["espece:gobelin"], "niveau_max": 1}]}
	assert donjon.tirer_cible(d, get_doc, find_docs)["profil"]["niveau"] == 1


def test_tirer_cible_ne_requete_les_profils_qu_une_fois():
	"""`_contexte` (routers/pnj.py) appelle `tirer_cible` à CHAQUE rendu de nœud : une
	requête de profils par espèce du donjon serait gratuite."""
	appels = []

	def find_docs_compte(selector):
		appels.append((selector or {}).get("type"))
		return find_docs(selector)

	donjon.tirer_cible(DONJON, get_doc, find_docs_compte)
	assert appels.count("profil") == 1


# ---------------------------------------------------------------------------
# tirer_cible
# ---------------------------------------------------------------------------

def test_tirer_cible_nominal():
	cible = donjon.tirer_cible(DONJON, get_doc, find_docs)
	assert cible["lieu"] == "lieu:mine"
	assert cible["espece"]["_id"] in ("espece:gobelin", "espece:araignee_geante")
	assert cible["profil"]["_id"] == "profil:seigneur"
	assert cible["lieu_doc"]["_id"] == "lieu:mine"


def test_tirer_cible_donjon_vide():
	assert donjon.tirer_cible({"battle_maps": []}, get_doc, find_docs) is None
	assert donjon.tirer_cible(None, get_doc, find_docs) is None


def test_tirer_cible_ignore_une_salle_sans_grille():
	# Sans `cells`, create_combat_doc retomberait sur une grille ouverte → décor perdu.
	d = {"battle_maps": [{"lieu": "lieu:salle_vide", "especes": ["espece:gobelin"]}]}
	assert donjon.tirer_cible(d, get_doc, find_docs) is None


def test_tirer_cible_ignore_un_lieu_inexistant():
	d = {"battle_maps": [{"lieu": "lieu:nulle_part", "especes": ["espece:gobelin"]}]}
	assert donjon.tirer_cible(d, get_doc, find_docs) is None


def test_tirer_cible_sans_espece_compatible():
	assert donjon.tirer_cible(DONJON, get_doc, lambda s: []) is None


# ---------------------------------------------------------------------------
# construire_commission
# ---------------------------------------------------------------------------

def _offre(character=None):
	cible = donjon.tirer_cible(DONJON, get_doc, find_docs)
	return donjon.construire_commission(BUREAU, cible)


def test_construire_commission_forme_de_l_objectif():
	q = _offre()
	obj = q["objectif"]
	# C'est une quête de CHASSE ordinaire : c'est ce qui la rend progressable sans code neuf.
	assert obj["type"] == "chasse"
	assert obj["lieu"] == "lieu:mine"
	assert obj["cible"] == q["objectif"]["cible"]
	assert obj["profil"] == "profil:seigneur"
	assert obj["quantite"] == 1
	# ⚠️ PAS de `position` : on entre dans un donjon par son gardien, pas en marchant sur
	# une case. `dans_zone_chasse` lit alors la seule contrainte de lieu.
	assert "position" not in obj


def test_construire_commission_source_et_giver():
	q = _offre()
	assert q["source"] == "commission"
	assert q["giver"] == "lieu:bureau"
	assert q["type"] == "quete"
	assert q["_id"].startswith("quete:bureau_commission_")


def test_construire_commission_recompenses_positives():
	q = _offre()
	assert q["recompenses"]["xp"] > 0
	assert q["recompenses"]["cuivre"] > 0


def test_construire_commission_nomme_le_grade_et_le_lieu():
	q = _offre()
	from utils import chasse
	grade = chasse.qualificatif_de(SEIGNEUR)
	assert grade in q["titre"]
	assert grade in q["description"]
	assert "La mine aux cristaux" in q["description"]
	# La narration pré-combat est générée (l'espèce varie) : elle nomme la bête et le lieu.
	assert grade in q["narration"] and "La mine aux cristaux" in q["narration"]


# ── Rang de la commission = le rang qui commande son accès ──────────────────────

def _garde_rang(lieu, rang):
	"""Copie du lieu, gardée par une barrière `rang_min`."""
	return dict(lieu, acces={"gardien": "pnj:x", "cycle": 1,
							 "conditions": [{"rang_min": {"cite": "lieu:auxerre",
														  "rang": rang}}]})


def _garde_mandat(lieu):
	"""Copie du lieu gardée par un MANDAT (pas par un rang) — la barrière réelle de la mine."""
	return dict(lieu, acces={"gardien": "pnj:x", "cycle": 1,
							 "conditions": [{"quete_active": {"types": ["chasse"]}}]})


def test_rang_commission_defaut_sans_barriere():
	"""Rétro-compat : aucune barrière de rang ⇒ la valeur historique, rien ne bouge."""
	assert donjon.rang_commission(BUREAU, MINE) == donjon.RANG_COMMISSION_DEFAUT
	assert _offre()["rang"] == "D"


def test_rang_commission_suit_la_barriere_du_bureau():
	"""LE cas réel : la mine est gardée par un mandat, c'est le BUREAU qui porte le
	`rang_min` (la porte de Borin). Lire la seule salle rendrait la règle inerte."""
	assert donjon.rang_commission(_garde_rang(BUREAU, "E"), _garde_mandat(MINE)) == "E"


def test_rang_commission_suit_la_barriere_de_la_salle():
	assert donjon.rang_commission(BUREAU, _garde_rang(MINE, "C")) == "C"


def test_rang_commission_prend_le_plus_eleve_des_deux():
	"""Le prix d'entrée est la porte la PLUS stricte — un repli en cascade afficherait le
	plus faible des deux, donc un mensonge."""
	assert donjon.rang_commission(_garde_rang(BUREAU, "D"), _garde_rang(MINE, "B")) == "B"
	assert donjon.rang_commission(_garde_rang(BUREAU, "B"), _garde_rang(MINE, "D")) == "B"


def test_rang_commission_seuil_illisible_retombe_sur_le_defaut():
	"""Même bornage que le comparateur : un rang hors échelle ne devient pas un cran inventé."""
	assert donjon.rang_commission(_garde_rang(BUREAU, "Z"), MINE) == donjon.RANG_COMMISSION_DEFAUT


def test_construire_commission_porte_le_rang_de_la_barriere():
	cible = donjon.tirer_cible(DONJON, get_doc, find_docs)
	q = donjon.construire_commission(_garde_rang(BUREAU, "E"), cible)
	assert q["rang"] == "E"


def test_le_rang_survit_a_l_acceptation_et_a_l_archivage():
	"""Le snapshot et l'archive recopient le rang : E de bout en bout."""
	cible = donjon.tirer_cible(DONJON, get_doc, find_docs)
	offre = donjon.construire_commission(_garde_rang(BUREAU, "E"), cible)
	c = {"_id": "character:u", "quetes_actives": [], "quetes_terminees": [],
		 "xp_total": 0, "or": 0, "argent": 0, "cuivre": 0, "inventaire": []}
	snap = donjon.accepter_commission(c, offre)
	assert snap["rang"] == "E"
	snap["progress"] = 1
	donjon.solder_commission(c, snap["id"])
	assert c["quetes_terminees"][0]["rang"] == "E"


def test_construire_commission_cible_incomplete():
	assert donjon.construire_commission(BUREAU, None) is None
	assert donjon.construire_commission(BUREAU, {"lieu": "lieu:mine"}) is None


# ---------------------------------------------------------------------------
# offre / acceptation
# ---------------------------------------------------------------------------

def test_offre_commission_pour_nominal():
	assert donjon.offre_commission_pour(
		_character(), BUREAU, DONJON, get_doc, find_docs) is not None


def test_offre_commission_bloquee_si_une_est_deja_active():
	character = _character()
	donjon.accepter_commission(character, _offre())
	assert donjon.offre_commission_pour(
		character, BUREAU, DONJON, get_doc, find_docs) is None


def test_offre_commission_reoffrable_apres_soldement():
	# Pas de `unique` : une commission est un contrat de travail répétable.
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	assert donjon.solder_commission(character, q["id"]) is not None
	assert donjon.offre_commission_pour(
		character, BUREAU, DONJON, get_doc, find_docs) is not None


def test_offre_commission_sans_cible_jouable():
	assert donjon.offre_commission_pour(
		_character(), BUREAU, {"battle_maps": []}, get_doc, find_docs) is None


def test_accepter_commission_pousse_le_snapshot():
	character = _character()
	offre = _offre()
	q = donjon.accepter_commission(character, offre)
	assert character["quetes_actives"] == [q]
	assert q["id"] == offre["_id"]
	assert q["source"] == "commission"
	assert q["narration"] == offre["narration"]
	assert q["progress"] == 0
	assert q["objectif"] == offre["objectif"]


def test_accepter_commission_offre_vide():
	character = _character()
	assert donjon.accepter_commission(character, None) is None
	assert character["quetes_actives"] == []


# ---------------------------------------------------------------------------
# Progression & soldement
# ---------------------------------------------------------------------------

def test_commission_active_et_pour_lieu():
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	assert donjon.commission_active(character) is q
	assert donjon.commission_active_pour_lieu(character, "lieu:mine") is q
	assert donjon.commission_active_pour_lieu(character, "lieu:ailleurs") is None


def test_commission_active_ignore_une_epreuve_de_rang():
	# Les deux familles sont des quêtes `chasse` : seul `source` les sépare.
	character = _character(quetes_actives=[
		{"id": "quete:r1", "source": "rang", "objectif": {"type": "chasse", "quantite": 1},
		 "progress": 1},
	])
	assert donjon.commission_active(character) is None
	assert donjon.commission_a_rapporter(character) is None


def test_commission_a_rapporter_suit_maj_progress_chasse():
	"""La progression n'est PAS spécifique aux commissions : c'est le hook générique de
	`utils/quetes.py` (appelé par finalize_combat) qui la fait avancer."""
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	assert donjon.commission_a_rapporter(character) is None
	# Un monstre de la bonne espèce mais NON MARQUÉ ne compte pas.
	quetes.maj_progress_chasse(character, [
		{"vivant": False, "espece_id": q["objectif"]["cible"]}])
	assert donjon.commission_a_rapporter(character) is None
	# L'élite marquée, elle, complète la commission.
	quetes.maj_progress_chasse(character, [
		{"vivant": False, "espece_id": q["objectif"]["cible"], "quete_chasse": q["id"]}])
	assert donjon.commission_a_rapporter(character) is q


def test_solder_commission_archive_et_paie():
	from utils.characters import money_to_cuivre
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	resultat = donjon.solder_commission(character, q["id"])
	assert resultat is not None
	assert resultat["recompenses"]["xp"]["xp_gain"] == q["recompenses"]["xp"]
	# La prime atterrit bien dans la bourse (champs de 1er niveau, pas un sous-dict `money`).
	assert money_to_cuivre(character) == q["recompenses"]["cuivre"]
	assert character["quetes_actives"] == []
	assert [t["id"] for t in character["quetes_terminees"]] == [q["id"]]
	assert character["quetes_terminees"][0]["titre"] == q["titre"]


def test_solder_commission_refuse_si_non_accomplie():
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	assert donjon.solder_commission(character, q["id"]) is None
	assert character["quetes_actives"] == [q]


def test_solder_commission_archive_le_lieu_et_la_source():
	"""Sans `lieu`/`source` dans l'archive, plus rien ne dit QUEL donjon a été purgé — et le
	gardien reparlerait d'une mine infestée après le rapport (cf. `donjon_purge`)."""
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	donjon.solder_commission(character, q["id"])
	archive = character["quetes_terminees"][0]
	assert archive["source"] == "commission"
	assert archive["lieu"] == "lieu:mine"


# ---------------------------------------------------------------------------
# donjon_purge — l'état du LIEU, qui survit au rapport
# ---------------------------------------------------------------------------

def test_donjon_purge_faux_avant_et_pendant():
	character = _character()
	assert not donjon.donjon_purge(character, "lieu:mine")
	q = donjon.accepter_commission(character, _offre())
	# Commission prise mais élite encore debout.
	assert not donjon.donjon_purge(character, "lieu:mine")


def test_donjon_purge_vrai_des_l_objectif_atteint():
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	assert donjon.donjon_purge(character, "lieu:mine")


def test_donjon_purge_SURVIT_au_rapport():
	"""C'est toute la raison d'être de la fonction : `commission_a_rapporter` devient faux au
	turn-in, mais la mine reste purgée — le monde a changé pour de bon."""
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	donjon.solder_commission(character, q["id"])
	assert donjon.commission_a_rapporter(character) is None
	assert donjon.donjon_purge(character, "lieu:mine")


def test_donjon_purge_est_propre_au_lieu():
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	donjon.solder_commission(character, q["id"])
	assert not donjon.donjon_purge(character, "lieu:autre_mine")


def test_donjon_purge_ignore_une_archive_d_un_autre_type():
	# Une épreuve de rang archivée ne purge aucun donjon.
	character = _character(quetes_terminees=[
		{"id": "quete:r1", "titre": "Épreuve", "rang": "E", "lieu": "lieu:mine"},
	])
	assert not donjon.donjon_purge(character, "lieu:mine")


def test_donjon_purge_archive_ancienne_sans_lieu():
	# Dégradation gracieuse : une commission soldée avant l'ajout de `lieu` n'est pas
	# détectable — le gardien reparle d'une mine infestée, sans planter.
	character = _character(quetes_terminees=[
		{"id": "quete:c1", "titre": "Commission", "rang": "D", "source": "commission"},
	])
	assert not donjon.donjon_purge(character, "lieu:mine")


# ---------------------------------------------------------------------------
# Ré-infestation — `reinfestation: true` sur la salle : libérée jusqu'à la PROCHAINE commission
# ---------------------------------------------------------------------------

MINE_REINFESTEE = {"_id": "lieu:mine", "reinfestation": True}


def _purgee_puis_reprise(character):
	"""Une commission menée à bien et soldée, puis une nouvelle acceptée sur la même salle."""
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	donjon.solder_commission(character, q["id"])
	return donjon.accepter_commission(character, _offre())


def test_sans_le_champ_la_salle_reste_liberee_a_vie():
	# Comportement d'avant (la grotte aux loups) : une nouvelle commission n'y change rien.
	character = _character()
	_purgee_puis_reprise(character)
	assert donjon.donjon_purge(character, "lieu:mine", {"_id": "lieu:mine"})
	assert donjon.donjon_purge(character, "lieu:mine")
	assert not donjon.donjon_reinfeste(character, {"_id": "lieu:mine"})


def test_reinfestee_des_la_commission_suivante_acceptee():
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	q["progress"] = 1
	donjon.solder_commission(character, q["id"])
	assert donjon.donjon_purge(character, "lieu:mine", MINE_REINFESTEE)   # entre deux commissions
	assert not donjon.donjon_reinfeste(character, MINE_REINFESTEE)
	donjon.accepter_commission(character, _offre())
	assert not donjon.donjon_purge(character, "lieu:mine", MINE_REINFESTEE)
	assert donjon.donjon_reinfeste(character, MINE_REINFESTEE)


def test_de_nouveau_liberee_quand_l_elite_retombe():
	character = _character()
	q = _purgee_puis_reprise(character)
	q["progress"] = 1
	assert donjon.donjon_purge(character, "lieu:mine", MINE_REINFESTEE)
	assert not donjon.donjon_reinfeste(character, MINE_REINFESTEE)


def test_la_premiere_infestation_n_est_pas_une_reinfestation():
	# Jamais nettoyée : la menace est celle des premiers jours, pas « ça remonte ».
	character = _character()
	donjon.accepter_commission(character, _offre())
	assert not donjon.donjon_purge(character, "lieu:mine", MINE_REINFESTEE)
	assert not donjon.donjon_reinfeste(character, MINE_REINFESTEE)


def test_une_victoire_seule_compte_comme_nettoyage_passe():
	character = _character(battle_maps_gagnees=["lieu:mine"])
	assert donjon.donjon_purge(character, "lieu:mine", MINE_REINFESTEE)
	donjon.accepter_commission(character, _offre())
	assert donjon.donjon_reinfeste(character, MINE_REINFESTEE)
	assert not donjon.donjon_purge(character, "lieu:mine", MINE_REINFESTEE)


def test_solder_commission_quete_introuvable():
	assert donjon.solder_commission(_character(), "quete:inexistante") is None


def test_solder_commission_ne_touche_pas_une_epreuve_de_rang():
	# Même id, mais `source: "rang"` → ce n'est pas à ce module de la solder (pas de
	# promotion de rang ici, ce serait une promotion silencieusement perdue).
	character = _character(quetes_actives=[
		{"id": "quete:r1", "source": "rang", "objectif": {"type": "chasse", "quantite": 1},
		 "progress": 1, "recompenses": {"xp": 5, "cuivre": 5}},
	])
	assert donjon.solder_commission(character, "quete:r1") is None
	assert len(character["quetes_actives"]) == 1


# ---------------------------------------------------------------------------
# Intégration avec la fiche (rendu de quête)
# ---------------------------------------------------------------------------

def test_quete_detail_ne_propose_pas_de_carte_sans_position(monkeypatch):
	"""Une commission ne porte pas de case cible : le bouton 🗺️ doit rester masqué, sinon
	l'overlay recadrerait sur (0,0) et enverrait le joueur au mauvais endroit."""
	monkeypatch.setattr(quetes, "get_doc", get_doc)
	character = _character()
	q = donjon.accepter_commission(character, _offre())
	detail = quetes.quete_detail(character, q)
	assert "carte" not in detail
	assert detail["objectif"]["type"] == "chasse"


# ── Protégés laissés à la porte (`proteges_restent_dehors`) ──────────────────────────────

def test_proteges_admis_sauf_salle_qui_les_laisse_dehors():
	assert donjon.proteges_admis({"_id": "lieu:mine"})
	assert donjon.proteges_admis(None)
	assert not donjon.proteges_admis({"_id": "lieu:nef", "proteges_restent_dehors": True})


@pytest.mark.parametrize("dehors, attendu", [(False, ["protege:aelis"]), (True, [])])
def test_combat_de_salle_gardee_sans_les_proteges_si_la_salle_le_dit(monkeypatch, dehors, attendu):
	"""Le combat ouvert par le gardien n'embarque pas les personnes escortées quand la salle
	les laisse dehors ; sans le champ, elles entrent comme avant."""
	from routers import pnj as rp
	salle = {"_id": "lieu:nef", "categorie": "battle_map", "tags": [], "image": "nef.jpg"}
	if dehors:
		salle["proteges_restent_dehors"] = True
	captures = {}

	def faux_combat(character, monstres, tags, image, **kw):
		captures["proteges"] = kw.get("proteges")
		return {"_id": "combat:x", "status": "active"}

	monkeypatch.setattr(rp, "find_docs", lambda q: [])
	monkeypatch.setattr(rp.donjon, "donjon_de_lieu", lambda lid, f: {"_id": "donjon:x"})
	monkeypatch.setattr(rp.donjon, "especes_de_salle", lambda d, lid, g: [{"_id": "espece:x"}])
	monkeypatch.setattr(rp.donjon, "monstres_de_salle", lambda *a, **k: [{"id": "m1"}])
	monkeypatch.setattr(rp.donjon, "commission_active_pour_lieu", lambda c, lid: None)
	monkeypatch.setattr(rp.recrutement, "groupe_effectif", lambda c, g: [])
	monkeypatch.setattr(rp.montures, "montures_effectives", lambda c, g: [])
	monkeypatch.setattr(rp.escorte, "proteges_effectifs", lambda c, g: ["protege:aelis"])
	monkeypatch.setattr(rp, "create_combat_doc", faux_combat)
	monkeypatch.setattr(rp, "resolve_first_turns", lambda d: None)
	monkeypatch.setattr(rp, "save_doc", lambda d: d)

	character = {"_id": "character:x", "user_id": "user:x"}
	assert rp._declencher_combat_donjon(character, salle) == "combat:x"
	assert captures["proteges"] == attendu


# ── Mandat de plusieurs donjons (`services.commission.donjons`) ──────────────────

TOMBE = {"_id": "lieu:tombe", "type": "lieu", "categorie": "battle_map", "label": "La tombe",
		 "dimensions": {"x": 4, "y": 4}, "cells": [[1] * 4 for _ in range(4)],
		 "acces": {"gardien": "pnj:x", "cycle": 1,
				   "conditions": [{"rang_min": {"cite": "lieu:auxerre", "rang": "S"}}]}}
TOMBE_BAS = {"_id": "lieu:tombe_bas", "type": "lieu", "categorie": "battle_map",
			 "dimensions": {"x": 4, "y": 4}, "cells": [[1] * 4 for _ in range(4)]}
DONJON_S = {"_id": "donjon:tombe", "type": "donjon", "nom": "La tombe",
			"battle_maps": [{"lieu": "lieu:tombe", "especes": ["espece:gobelin"]},
							{"lieu": "lieu:tombe_bas", "especes": ["espece:araignee_geante"]}]}


def _get_multi(doc_id):
	return {**DOCS, **{d["_id"]: d for d in (TOMBE, TOMBE_BAS, DONJON_S)}}.get(doc_id)


def test_donjons_du_service_lit_la_liste_ou_le_donjon_seul():
	assert [d["_id"] for d in donjon.donjons_du_service({"donjon": "donjon:mine"}, _get_multi)] \
		== ["donjon:mine"]
	conf = {"donjons": ["donjon:mine", "donjon:tombe", "donjon:absent"]}
	assert [d["_id"] for d in donjon.donjons_du_service(conf, _get_multi)] == ["donjon:mine", "donjon:tombe"]
	assert donjon.donjons_du_service({}, _get_multi) == []


def test_le_bureau_ne_mandate_que_les_donjons_a_la_portee_du_rang():
	"""Sous le rang S, seule la mine (libre) est proposée ; au rang S, la tombe s'y ajoute."""
	sous = _character(rangs_guilde={"lieu:auxerre": "A"})
	assert donjon.rang_suffisant(sous, DONJON_S, _get_multi) is False
	offre = donjon.offre_commission_parmi(sous, BUREAU, [DONJON, DONJON_S], _get_multi, find_docs)
	assert offre["objectif"]["lieu"] == "lieu:mine"
	assert donjon.offre_commission_parmi(sous, BUREAU, [DONJON_S], _get_multi, find_docs) is None
	au_rang = _character(rangs_guilde={"lieu:auxerre": "S"})
	offre = donjon.offre_commission_parmi(au_rang, BUREAU, [DONJON_S], _get_multi, find_docs)
	assert offre["objectif"]["lieu"] == "lieu:tombe"


def test_le_rang_d_un_donjon_a_plusieurs_salles_est_celui_de_toutes_ses_salles(monkeypatch):
	"""L'élite peut être tirée dans une salle sans barrière (l'étage du bas) : la commission
	affiche pourtant le rang de l'étage d'entrée."""
	au_rang = _character(rangs_guilde={"lieu:auxerre": "S"})
	assert donjon.rang_du_donjon(BUREAU, DONJON_S, _get_multi) == "S"
	import random

	def vers_le_bas(seq):
		seq = list(seq)
		bas = [x for x in seq if isinstance(x, tuple) and x[1]["lieu"] == "lieu:tombe_bas"]
		return (bas or seq)[0]

	monkeypatch.setattr(random, "choice", vers_le_bas)
	offre = donjon.offre_commission_parmi(au_rang, BUREAU, [DONJON_S], _get_multi, find_docs)
	assert offre["objectif"]["lieu"] == "lieu:tombe_bas" and offre["rang"] == "S"


def test_un_seul_mandat_a_la_fois_meme_avec_plusieurs_donjons():
	c = _character(rangs_guilde={"lieu:auxerre": "S"})
	donjon.accepter_commission(c, donjon.offre_commission_parmi(c, BUREAU, [DONJON, DONJON_S],
		_get_multi, find_docs))
	assert donjon.offre_commission_parmi(c, BUREAU, [DONJON, DONJON_S], _get_multi, find_docs) is None


# ── Musique d'un donjon ──────────────────────────────────────────────────────────

_MUSICAL = {"_id": "donjon:puits", "type": "donjon", "musique": "dungeon_ambient_1.ogg",
			"musique_volume": 0.8, "battle_maps": [{"lieu": "lieu:labyrinthe"}]}


def _get_musical(i):
	return _MUSICAL if i == _MUSICAL["_id"] else None


def _find_musical(selector):
	return [_MUSICAL] if selector.get("type") == "donjon" else []


def test_le_combat_trouve_son_donjon_par_ses_deux_entrees_jamais_par_le_decor():
	assert donjon.donjon_du_combat({"etages": {"donjon": "donjon:puits"}},
		_get_musical, _find_musical) is _MUSICAL
	assert donjon.donjon_du_combat({"salle_gardee": "lieu:labyrinthe"},
		_get_musical, _find_musical) is _MUSICAL
	# La même salle tirée comme DÉCOR d'une rencontre ordinaire : aucun donjon, aucune musique.
	assert donjon.donjon_du_combat({"battle_map_id": "lieu:labyrinthe"},
		_get_musical, _find_musical) is None
	assert donjon.donjon_du_combat(None, _get_musical, _find_musical) is None


def test_musique_du_donjon_bornee_a_un_fichier_jouable():
	assert donjon.musique_du_donjon(_MUSICAL) == {"fichier": "dungeon_ambient_1.ogg", "volume": 0.8}
	assert donjon.musique_du_donjon({"musique": "a.mp3"}) == {
		"fichier": "a.mp3", "volume": donjon.MUSIQUE_VOLUME_DEFAUT}
	assert donjon.musique_du_donjon({"musique": "a.mp3", "musique_volume": 3})["volume"] == 1.0
	assert donjon.musique_du_donjon({"musique": "a.mp3", "musique_volume": "x"})["volume"] \
		== donjon.MUSIQUE_VOLUME_DEFAUT
	for refuse in ("", "../secret.mp3", "sous/dossier.mp3", "a\\b.mp3", ".cache.mp3", "notes.txt"):
		assert donjon.musique_du_donjon({"musique": refuse}) is None, refuse
	assert donjon.musique_du_donjon(None) is None
	assert donjon.musique_du_donjon({"nom": "sans musique"}) is None


# --- Composition fixe d'une salle (boss garanti accompagné) -------------------------------

def _instancier_factice(pool, dispo, nb, zone_tags):
	"""Fournée façon `combat.instantiate_monsters` : ids repartant de `monstre_0`, espèce tirée
	au hasard — ici toujours la première du pool, ce qui suffit à vérifier qui est appelé."""
	return [{"id": f"monstre_{i}", "espece_id": pool[0]["_id"]} for i in range(nb)]


def _salle_composee(composition):
	return {"_id": "donjon:maison", "battle_maps": [{
		"lieu": "lieu:chambre", "especes": ["espece:boss", "espece:sbire"],
		"nb_monstres": 9, "composition": composition}]}


def test_composition_fixe_garantit_chaque_espece_et_renumerote():
	docs = {"espece:boss": {"_id": "espece:boss"}, "espece:sbire": {"_id": "espece:sbire"}}
	m = donjon.monstres_de_salle(_salle_composee({"espece:boss": 1, "espece:sbire": 3}), "lieu:chambre",
								 [], 4, docs.get, _instancier_factice)
	assert [x["espece_id"] for x in m] == ["espece:boss"] + ["espece:sbire"] * 3
	assert [x["id"] for x in m] == [f"monstre_{i}" for i in range(4)]   # aucun id en double


def test_composition_ignore_une_espece_non_listee_et_borne_l_effectif():
	assert donjon.composition_de(_salle_composee({"espece:autre": 2, "espece:boss": 1}), "lieu:chambre") \
		== [("espece:boss", 1)]
	borne = donjon.composition_de(_salle_composee({"espece:boss": 1, "espece:sbire": 99}), "lieu:chambre")
	assert sum(n for _e, n in borne) == donjon.NB_MONSTRES_MAX
	assert donjon.composition_de(_salle_composee({"espece:boss": 0}), "lieu:chambre") is None
	sans = {"_id": "donjon:x", "battle_maps": [{"lieu": "lieu:chambre", "especes": ["espece:boss"]}]}
	assert donjon.composition_de(sans, "lieu:chambre") is None   # comportement d'avant


# --- Élite de la commission imposée (salle gardée ET chaque étage d'un donjon à étages) ---

def _snapshot_factice(espece_doc, profil_doc, idx):
	return {"id": f"neuf_{idx}", "espece_id": espece_doc["_id"], "profil": profil_doc["_id"],
			"pos": {"x": 0, "y": 0}}


def _commission(progress=0):
	return {"id": "quete:c1", "source": "commission", "type": "quete", "progress": progress,
			"narration": "Dans le noir…",
			"objectif": {"type": "chasse", "cible": "espece:araignee_geante",
						 "lieu": "lieu:mine", "profil": "profil:seigneur", "quantite": 1}}


def _fournee():
	return [{"id": "monstre_0", "espece_id": "espece:gobelin", "pos": {"x": 1, "y": 1}},
			{"id": "monstre_1", "espece_id": "espece:araignee_geante", "pos": {"x": 2, "y": 3}},
			{"id": "monstre_2", "espece_id": "espece:araignee_geante", "pos": {"x": 3, "y": 3}}]


def test_elite_commission_promeut_le_premier_monstre_de_l_espece():
	"""Régression : les étages (Les cendres de Muspell) n'imposaient jamais l'élite — on tuait
	les salamandres une à une sans que la commission ne bouge."""
	monstres = _fournee()
	q = donjon.imposer_elite_commission(
		_character(quetes_actives=[_commission()]), monstres, "lieu:mine",
		[GOBELIN, ARAIGNEE], get_doc, _snapshot_factice)
	assert q["id"] == "quete:c1"
	assert [m.get("quete_chasse") for m in monstres] == [None, "quete:c1", None]
	elite = monstres[1]
	assert elite["id"] == "monstre_1" and elite["pos"] == {"x": 2, "y": 3}
	assert elite["profil"] == "profil:seigneur"


def test_elite_commission_tombe_sur_le_premier_monstre_si_l_espece_manque():
	monstres = [m for m in _fournee() if m["espece_id"] == "espece:gobelin"]
	donjon.imposer_elite_commission(
		_character(quetes_actives=[_commission()]), monstres, "lieu:mine",
		[GOBELIN, ARAIGNEE], get_doc, _snapshot_factice)
	assert monstres[0]["quete_chasse"] == "quete:c1"


def test_elite_commission_rien_ailleurs_ni_une_fois_accomplie():
	for perso, lieu in ((_character(quetes_actives=[_commission()]), "lieu:autre"),
						(_character(quetes_actives=[_commission(progress=1)]), "lieu:mine"),
						(_character(), "lieu:mine")):
		monstres = _fournee()
		assert donjon.imposer_elite_commission(
			perso, monstres, lieu, [GOBELIN, ARAIGNEE], get_doc, _snapshot_factice) is None
		assert not any(m.get("quete_chasse") for m in monstres)
