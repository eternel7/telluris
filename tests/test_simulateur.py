# tests/test_simulateur.py
# Simulateur de duel 1D (utils/simulateur) + règles de potentiel (utils/potentiel).
# Tests purs : docs en dicts, get_doc_fn = lambda, jets monkeypatchés dans utils.combat
# (le simulateur appelle combat._resoudre_jet / combat.roll_dice à l'exécution).

import math
import random

import pytest

from utils import combat, potentiel, simulateur


# ── Fixtures ─────────────────────────────────────────────────────────────────────────

def _attrs(**kwargs):
	"""base_attributes déterministes (min == max)."""
	defauts = {"V": 1, "F": 0, "R": 0, "Ag": 0, "Vol": 0, "Int": 0, "Cha": 0, "Ch": 0}
	defauts.update(kwargs)
	return {k: {"min": v, "max": v} for k, v in defauts.items()}


ESPECE_FORTE = {
	"_id": "espece:ours_test", "type": "espece", "nom": "Ours", "image": "ours.png",
	# pv_max 160, cc 40, pa 2, actions_max 3, deplacement 4, initiative 40, degats 1D6+2
	"base_attributes": _attrs(V=4, F=40, R=40, Ag=40),
	"tags": ["monstre"],
}

ESPECE_FAIBLE = {
	"_id": "espece:rat_test", "type": "espece", "nom": "Rat",
	# pv_max 40, cc 17, pa 0, actions_max 2, deplacement 2, initiative 20
	"base_attributes": _attrs(V=2, F=10, R=10, Ag=20),
	"tags": ["monstre"],
}

PROFIL_VARIABLE = {
	"_id": "profil:test", "type": "profil", "nom": "Vétéran", "niveau": 3,
	"attributs_modifier": {"F": {"min": 0, "max": 20}, "Ag": {"min": 2, "max": 8}},
}

ESPECE_VARIABLE = {
	"_id": "espece:loup_test", "type": "espece", "nom": "Loup",
	"base_attributes": {k: {"min": v, "max": v + 20} for k, v in
						{"F": 20, "R": 20, "Ag": 30, "Vol": 10, "Int": 5, "Cha": 0, "Ch": 0}.items()}
	| {"V": {"min": 3, "max": 5}},
	"tags": ["monstre"],
}

SORT_SOIN = {
	"_id": "sort:soin_test", "type": "sort", "nom": "Soin léger", "vocation": "clerc",
	"niveau": 0, "cout_pm": 5, "cible": "soi", "portee": 0, "effets": {"pv": 20},
}

# Miroir de competence:furtivite_sylvestre — LA raison d'être du choix de terrain.
COMP_FURTIVE = {
	"_id": "competence:furtivite_test", "type": "competence", "nom": "Furtivité sylvestre",
	"vocation": "forestier", "mode": "passive", "niveau": 0,
	"condition": {"battle_map_tags": ["foret", "bois"]}, "effets": {"furtivite": 1},
}

SORT_RACINES = {
	"_id": "sort:racines_test", "type": "sort", "nom": "Racines gardiennes",
	"vocation": "forestier", "niveau": 0, "cout_pm": 5, "cible": "soi", "portee": 0,
	"condition": {"battle_map_tags": ["foret", "bois"]},
	"effets": {"buffs": {"F": 10}, "duree": 3},
}

POTION = {
	"_id": "item:potion_test", "type": "item", "nom": "Potion", "categorie": "consommable",
	"poids": 0.5, "effets": {"pv": 15},
}

CHARACTER = {
	"_id": "character:user:test_abc", "type": "character",
	"prenom": "Aria", "nom": "Duval", "voc": "clerc", "race": "humain",
	"xp_total": 516,
	"vocations_niveaux": {"clerc": 2},
	"caracteristiques_current": {"V": 3, "F": 30, "R": 30, "Ag": 30,
								 "Vol": 40, "Int": 30, "Cha": 20, "Ch": 20},
	"currentPV": 5, "currentPM": 5,     # état de jeu bas → le banc force la pleine forme
	"slots": {},
	"inventaire": [{"item": "item:potion_test", "poids": 0.5},
				   {"item": "item:potion_test", "poids": 0.5}],
	"sorts_connus": ["sort:soin_test", "sort:racines_test"],
	"competences_connues": ["competence:furtivite_test"],
	"slots_actions": [
		{"type": "attaque", "ref": "cac"}, {"type": "ramasser"}, {"type": "fuir"},
		{"type": "sort", "ref": "sort:soin_test", "composants": True},
		{"type": "sort", "ref": "sort:soin_test", "composants": False},   # doublon → 1 option
		{"type": "sort", "ref": "sort:racines_test", "composants": True},  # conditionné forêt
		{"type": "consommable", "ref": "item:potion_test"},
	],
}

DOCS = {d["_id"]: d for d in (ESPECE_FORTE, ESPECE_FAIBLE, PROFIL_VARIABLE,
							  ESPECE_VARIABLE, SORT_SOIN, COMP_FURTIVE, SORT_RACINES,
							  POTION, CHARACTER)}


def get_doc(doc_id):
	return DOCS.get(doc_id)


@pytest.fixture
def jets_surs(monkeypatch):
	"""Toujours touché, jamais critique, dés figés à 10 → duel entièrement déterministe."""
	monkeypatch.setattr(combat, "_resoudre_jet", lambda a, d, s, furtif=False, arme=None: {
		"roll": 50, "seuil": s, "touche": True, "critique": False,
		"fumble": False, "mult_degats": 1})
	monkeypatch.setattr(combat, "roll_dice", lambda notation: 10)


# ── moyenne_de_des ───────────────────────────────────────────────────────────────────

def test_moyenne_de_des():
	assert simulateur.moyenne_de_des("2D8+1D4+3") == 14.5
	assert simulateur.moyenne_de_des("1D6-1") == 2.5
	assert simulateur.moyenne_de_des("D4") == 2.5
	assert simulateur.moyenne_de_des("") == 1.0
	assert simulateur.moyenne_de_des("1D6+1D6") == 7.0


# ── Construction des belligérants ────────────────────────────────────────────────────

def test_belligerant_espece_normalise_le_snapshot():
	bel = simulateur.construire_belligerant({"type": "espece", "id": "espece:ours_test"}, get_doc)
	snap = bel["fabrique"]()
	# Champs absents du snapshot monstre, comblés à la lecture :
	assert snap["cd"] == 0 and snap["currentPM"] == 0 and snap["pm_max"] == 0
	assert snap["toucher_magique"] == 0 and snap["esquive"] == 0
	profils = snap["attaque_profils"]
	assert len(profils) == 1 and profils[0]["mode"] == "cac" and profils[0]["portee"] == 1
	assert bel["label"] == "Ours"
	assert bel["arsenal"]["soutiens"] == []


def test_belligerant_espece_refuse_id_et_doc_invalides():
	with pytest.raises(ValueError):
		simulateur.construire_belligerant({"type": "espece", "id": "item:potion_test"}, get_doc)
	with pytest.raises(LookupError):
		simulateur.construire_belligerant({"type": "espece", "id": "espece:absent"}, get_doc)
	with pytest.raises(ValueError):
		simulateur.construire_belligerant({"type": "autre", "id": "espece:ours_test"}, get_doc)


def test_belligerant_character_pleine_forme_et_arsenal_de_barre():
	bel = simulateur.construire_belligerant({"type": "character", "id": CHARACTER["_id"]}, get_doc)
	snap = bel["fabrique"]()
	# Pleine forme forcée, malgré currentPV/PM bas sur le doc :
	assert snap["currentPV"] == snap["pv_max"] > 5
	assert snap["currentPM"] == snap["pm_max"] > 5
	# Le sort de soin (2 cases → 1 option) et la potion (stock 2) sont des soutiens :
	soutiens = bel["arsenal"]["soutiens"]
	assert [s["kind"] for s in soutiens].count("sort") == 1
	potion = next(s for s in soutiens if s["kind"] == "consommable")
	assert potion["stock"] == 2
	assert snap["_sim_stocks"] == {"item:potion_test": 2}
	assert bel["label"] == "Aria Duval"
	# Niveaux affichés par l'écran : race + niveau global (dérivé de l'XP) + vocations.
	from models.character_stats import compute_character_level
	assert bel["niveaux"] == {"niveau": compute_character_level(516), "race": "humain",
							  "vocations": {"clerc": 2}}
	# Une espèce n'a pas de niveaux.
	bel_espece = simulateur.construire_belligerant({"type": "espece", "id": "espece:ours_test"}, get_doc)
	assert "niveaux" not in bel_espece


# ── Duel déterministe ────────────────────────────────────────────────────────────────

def test_duel_joue_d_avance(jets_surs):
	"""Ours (160 PV, 3 att. × 10 dégâts) vs Rat (40 PV, 2 att. × (10−2)=8) à distance 1 :
	le Rat tombe à la 1re attaque du round 2, l'Ours garde 160 − 16 = 144 PV."""
	res = simulateur.simuler_duel(
		{"type": "espece", "id": "espece:ours_test"},
		{"type": "espece", "id": "espece:rat_test"},
		distance=1, passes=5, get_doc_fn=get_doc)
	assert res["a"]["taux"] == 1.0 and res["b"]["victoires"] == 0 and res["nuls"] == 0
	assert res["rounds"]["min"] == res["rounds"]["max"] == 2
	assert res["a"]["pv_restants_moyens"] == 144
	assert res["b"]["pv_restants_moyens"] is None
	assert res["journal"]           # la passe 1 est journalisée
	# Le profil affiché par l'écran = caracts + dérivées du snapshot de référence :
	assert res["a"]["profil"]["pv_max"] == 160
	assert res["a"]["profil"]["caracts"]["F"] == 40
	assert res["a"]["profil"]["actions_max"] == 3
	assert res["b"]["profil"]["pv_max"] == 40
	# L'image est une route SERVEUR (mount /monsters) ; espèce sans image → vide.
	assert res["a"]["image_route"] == "/monsters/ours.png"
	assert res["b"]["image_route"] == ""


@pytest.mark.parametrize("spec", [
	{"type": "espece", "id": "espece:ours_test"},    # branche monstre : `_check_victory`
	{"type": "character", "id": CHARACTER["_id"]},   # branche joueur : `_traiter_ko`
])
def test_mort_du_poison_en_debut_de_tour_finit_le_duel(jets_surs, spec):
	"""Le poison tue au début du tour du porteur, hors de tout coup : le duel se termine
	sur le pseudo-doc (KeyError 'monstres' en prod), et le mort ne joue pas son tour."""
	empoisonne = simulateur.construire_belligerant(spec, get_doc)
	fabrique = empoisonne["fabrique"]
	def fabrique_empoisonnee():
		snap = fabrique()
		snap["regen_pv_base"] = -100000   # létal dès le premier tick, quels que soient les PV
		snap["initiative"] = 1000         # joue d'abord : il meurt avant tout coup adverse
		return snap
	empoisonne["fabrique"] = fabrique_empoisonnee
	adversaire = simulateur.construire_belligerant({"type": "espece", "id": "espece:rat_test"}, get_doc)
	journal = []
	res = simulateur._derouler_duel(empoisonne, adversaire, 1, journal)
	assert res["vainqueur"] == "b" and res["rounds"] == 1
	assert not any(l["kind"] == "hit" and l["acteur"].startswith("[A]") and "poison" not in l["texte"]
				   for l in journal)
	assert not any("Défaite" in l["texte"] or "Victoire" in l["texte"] for l in journal)


def test_approche_1d_coute_le_deplacement(jets_surs):
	"""À distance 5, l'Ours (dép. 4, 3 actions) brûle son round 1 à approcher (3 cases =
	3 AP) : son premier coup tombe au round 2. Le Rat, arrivé à 1 case à son tour du
	round 1, frappe dès le round 1."""
	res = simulateur.simuler_duel(
		{"type": "espece", "id": "espece:ours_test"},
		{"type": "espece", "id": "espece:rat_test"},
		distance=5, passes=1, get_doc_fn=get_doc)
	hits_a = [l for l in res["journal"] if l["kind"] == "hit" and l["acteur"].startswith("[A]")]
	hits_b = [l for l in res["journal"] if l["kind"] == "hit" and l["acteur"].startswith("[B]")]
	assert hits_a and hits_a[0]["tour"] == 2
	assert hits_b and hits_b[0]["tour"] == 1


def test_plafond_de_rounds_donne_un_nul(monkeypatch):
	monkeypatch.setattr(combat, "_resoudre_jet", lambda a, d, s, furtif=False, arme=None: {
		"roll": 50, "seuil": s, "touche": False, "critique": False,
		"fumble": False, "mult_degats": 1})
	res = simulateur.simuler_duel(
		{"type": "espece", "id": "espece:ours_test"},
		{"type": "espece", "id": "espece:rat_test"},
		distance=1, passes=3, get_doc_fn=get_doc, plafond_rounds=3)
	assert res["nuls"] == 3
	assert res["rounds"]["max"] == 3
	assert res["a"]["victoires"] == res["b"]["victoires"] == 0


def test_soin_part_avant_l_attaque(jets_surs):
	"""PV sous le seuil → le soin (PM débités) passe avant toute attaque du tour."""
	bel = simulateur.construire_belligerant({"type": "character", "id": CHARACTER["_id"]}, get_doc)
	actor = bel["fabrique"]()
	cible = simulateur._normaliser_snapshot({
		"id": "monstre_0", "nom": "Cible", "currentPV": 500, "pv_max": 500,
		"ag": 0, "pa": 0, "pm_def": 0, "ch": 0, "vivant": True,
		"initiative": 0, "deplacement": 1, "actions_max": 1, "actions_restantes": 1,
		"degats_cc": "1D4", "cc": 10, "effets_actifs": [], "caracts_base": {},
		"pos": {"x": 0, "y": 0},
	})
	# Juste sous le seuil de 40 % (pv_max 120 → seuil 48) : UN soin suffit à repasser
	# au-dessus, le reste du tour part en attaques.
	actor["currentPV"] = 45
	pm_avant = actor["currentPM"]
	pseudo = {"tour": 2, "log": []}
	etat = {"distance": 1, "pseudo": pseudo}
	simulateur._jouer_tour(actor, cible, bel["arsenal"], etat, round_no=2)
	sys_lines = [l for l in pseudo["log"] if l["kind"] == "sys" and "Soin léger" in l["texte"]]
	assert len(sys_lines) == 1
	assert actor["currentPM"] == pm_avant - SORT_SOIN["cout_pm"]
	assert actor["currentPV"] == 65
	# Les actions restantes sont bien parties en attaques après le soin :
	assert any(l["kind"] == "hit" for l in pseudo["log"])


# ── Stats forcées (overlay JSON de l'écran) ──────────────────────────────────────────

def test_les_cles_forcables_sont_celles_que_la_fiche_affiche():
	"""Les deux listes doivent vivre et mourir ensemble : offrir dans l'overlay une clé
	que le duel ne lit pas serait une promesse en l'air."""
	bel = simulateur.construire_belligerant({"type": "espece", "id": "espece:ours_test"}, get_doc)
	# La fiche affiche aussi des valeurs qu'on NE PEUT PAS forcer, et c'est délibéré :
	# `caracts` et `pa_zones` ne sont pas des scalaires, et `pa_global` est DÉRIVÉ
	# (`pa` − Σ zones) — l'offrir à la saisie serait promettre un réglage sans effet.
	non_forcables = {"caracts", "pa_zones", "pa_global"}
	affichees = set(simulateur.fiche_snapshot(bel["snapshot_reference"])) - non_forcables
	assert affichees == set(simulateur.STATS_FORCABLES)


def test_stats_forcees_validation():
	assert simulateur.normaliser_stats_forcees(None) == {}
	assert simulateur.normaliser_stats_forcees({"pv_max": "300"}) == {"pv_max": 300}
	assert simulateur.normaliser_stats_forcees({"degats_cc": " 2D6+8 "}) == {"degats_cc": "2D6+8"}
	# Planchers repris de _refresh_snapshot_stats.
	assert simulateur.normaliser_stats_forcees({"pv_max": 0})["pv_max"] == 1
	assert simulateur.normaliser_stats_forcees({"actions_max": -5})["actions_max"] == 1
	assert simulateur.normaliser_stats_forcees({"esquive": -3})["esquive"] == 0
	# ⚠️ Une faute de frappe doit se VOIR, pas être ignorée en silence.
	with pytest.raises(ValueError):
		simulateur.normaliser_stats_forcees({"pv": 300})
	with pytest.raises(ValueError):
		simulateur.normaliser_stats_forcees({"pv_max": "beaucoup"})
	with pytest.raises(ValueError):
		simulateur.normaliser_stats_forcees([1, 2])


def test_stats_forcees_ecrasent_le_snapshot_et_la_reference():
	bel = simulateur.construire_belligerant(
		{"type": "espece", "id": "espece:ours_test",
		 "stats": {"pv_max": 500, "pa": 12, "degats_cc": "2D6+8"}}, get_doc)
	snap = bel["fabrique"]()
	assert snap["pv_max"] == 500 and snap["pa"] == 12 and snap["degats_cc"] == "2D6+8"
	# Forcer pv_max remplit la barre de vie : le banc d'essai part à pleine forme.
	assert snap["currentPV"] == 500
	# La référence porte les mêmes valeurs → les potentiels décrivent ce qui est simulé.
	assert bel["snapshot_reference"]["pv_max"] == 500
	assert simulateur.fiche_snapshot(bel["snapshot_reference"])["pa"] == 12


def test_une_stat_forcee_survit_a_la_pose_d_un_effet():
	"""LE piège : `_refresh_snapshot_stats` recompose les dérivées depuis `caracts_base`
	dès qu'un effet est posé. Sans ré-application, la valeur saisie disparaîtrait au
	premier buff, en plein duel et sans un mot."""
	bel = simulateur.construire_belligerant(
		{"type": "espece", "id": "espece:ours_test", "stats": {"pv_max": 500, "cc": 99}}, get_doc)
	snap = bel["fabrique"]()
	# Un buff de Force : le moteur recalcule cc, pv_max, degats_cc…
	combat._empiler_effet_combat(snap, {"id": "sort:test", "nom": "Fureur"},
								 {"buffs": {"F": 20}, "duree": 3}, 1)
	assert snap["cc"] != 99          # le moteur a bien recalculé…
	simulateur._refiger(snap)         # …et le simulateur refige la valeur saisie
	assert snap["cc"] == 99 and snap["pv_max"] == 500
	# ⚠️ Refiger ne doit PAS resoigner : les PV courants sont re-clampés, pas remis au max.
	snap["currentPV"] = 42
	simulateur._refiger(snap)
	assert snap["currentPV"] == 42


def test_un_duel_avec_stats_forcees_se_joue_jusqu_au_bout(jets_surs):
	"""Bout en bout : un rat à 500 PV et 99 de CC bat l'ours, l'inverse du duel normal."""
	res = simulateur.simuler_duel(
		{"type": "espece", "id": "espece:ours_test"},
		{"type": "espece", "id": "espece:rat_test",
		 "stats": {"pv_max": 500, "degats_cc": "1D6+50"}},
		distance=1, passes=3, get_doc_fn=get_doc)
	assert res["b"]["taux"] == 1.0
	assert res["b"]["profil"]["pv_max"] == 500


# ── Objets autorisés ou non ──────────────────────────────────────────────────────────

def test_objets_interdits_retire_les_consommables_seulement():
	"""Décocher « objets » prive des potions, PAS des sorts, compétences ni armes."""
	avec = simulateur.construire_belligerant(
		{"type": "character", "id": CHARACTER["_id"]}, get_doc)
	sans = simulateur.construire_belligerant(
		{"type": "character", "id": CHARACTER["_id"]}, get_doc, objets=False)

	assert [c["id"] for c in avec["arsenal"]["consommables"]] == ["item:potion_test"]
	assert sans["arsenal"]["consommables"] == []
	# Le soin par SORT, lui, reste disponible dans les deux cas.
	assert [s["kind"] for s in avec["arsenal"]["soutiens"]].count("consommable") == 1
	assert [s["kind"] for s in sans["arsenal"]["soutiens"]].count("consommable") == 0
	assert [s["kind"] for s in sans["arsenal"]["soutiens"]].count("sort") == 1
	# Les armes viennent du snapshot, jamais de l'arsenal : intactes.
	assert sans["fabrique"]()["attaque_profils"] == avec["fabrique"]()["attaque_profils"]
	# Plus aucun stock à porter dans le snapshot.
	assert sans["fabrique"]()["_sim_stocks"] == {}


def test_une_espece_ignore_le_reglage_des_objets():
	"""Une espèce n'a pas de sac : le réglage ne peut rien lui retirer."""
	for objets in (True, False):
		bel = simulateur.construire_belligerant(
			{"type": "espece", "id": "espece:ours_test"}, get_doc, objets=objets)
		assert bel["arsenal"]["consommables"] == []


# ── Bornes de l'espèce (le pire / le meilleur spécimen) ──────────────────────────────

def test_bornes_donnent_les_extremes_de_la_fourchette():
	"""ESPECE_VARIABLE : chaque caract va de v à v+20 (V de 3 à 5). `min` doit rendre
	toutes les bornes basses, `max` toutes les hautes."""
	bas = simulateur.construire_belligerant(
		{"type": "espece", "id": "espece:loup_test", "borne": "min"}, get_doc)
	haut = simulateur.construire_belligerant(
		{"type": "espece", "id": "espece:loup_test", "borne": "max"}, get_doc)
	attrs = ESPECE_VARIABLE["base_attributes"]
	assert bas["fabrique"]()["caracts_base"] == {k: b["min"] for k, b in attrs.items()}
	assert haut["fabrique"]()["caracts_base"] == {k: b["max"] for k, b in attrs.items()}
	assert bas["label"] == "Loup (minimum)" and haut["label"] == "Loup (maximum)"
	# La référence des potentiels est le snapshot BORNÉ, pas le médian.
	assert haut["snapshot_reference"]["caracts_base"] == haut["fabrique"]()["caracts_base"]


def test_borne_est_deterministe_passe_apres_passe():
	bel = simulateur.construire_belligerant(
		{"type": "espece", "id": "espece:loup_test", "borne": "max"}, get_doc)
	assert bel["fabrique"]()["caracts_base"] == bel["fabrique"]()["caracts_base"]


def test_borne_illisible_ou_combinee_a_un_profil_refuse():
	with pytest.raises(ValueError):
		simulateur.construire_belligerant(
			{"type": "espece", "id": "espece:loup_test", "borne": "moyen"}, get_doc)
	with pytest.raises(ValueError):
		simulateur.construire_belligerant(
			{"type": "espece", "id": "espece:loup_test",
			 "borne": "max", "profil": "profil:test"}, get_doc)


# ── Terrain : furtivité d'entrée + filtre de condition ───────────────────────────────

def test_terrain_pose_la_furtivite_et_ouvre_l_arsenal_conditionne():
	# En forêt : la passive conditionnée rend furtif, le sort conditionné entre à l'arsenal.
	bel = simulateur.construire_belligerant(
		{"type": "character", "id": CHARACTER["_id"]}, get_doc, map_tags=("foret",))
	snap = bel["fabrique"]()
	assert snap["furtif"] is True and snap["furtivite_bonus"] == 1
	assert [s["kind"] for s in bel["arsenal"]["soutiens"]].count("sort") == 2

	# Terrain nu : pas de furtivité, sort conditionné écarté (le soin reste).
	bel_nu = simulateur.construire_belligerant(
		{"type": "character", "id": CHARACTER["_id"]}, get_doc)
	assert bel_nu["fabrique"]()["furtif"] is False
	assert [s["kind"] for s in bel_nu["arsenal"]["soutiens"]].count("sort") == 1


def test_adversaire_furtif_non_detecte_fait_errer(jets_surs, monkeypatch):
	"""Rat aveugle face au forestier furtif : il erre au lieu d'approcher, jusqu'à ce
	que le corps à corps du personnage brise la furtivité (comme au moteur)."""
	monkeypatch.setattr(combat, "_tenter_detection",
						lambda doc, m, j, echec_texte=None: False)
	res = simulateur.simuler_duel(
		{"type": "character", "id": CHARACTER["_id"]},
		{"type": "espece", "id": "espece:rat_test"},
		distance=5, passes=1, get_doc_fn=get_doc, map_tags=("foret",))
	journal = res["journal"]
	assert any("erre sans trouver" in l["texte"] and l["tour"] == 1 for l in journal)
	assert any("sort de l'ombre" in l["texte"] for l in journal)
	# Aveugle, le Rat n'a rien frappé au round 1.
	assert not any(l["kind"] in ("hit", "crit") and l["acteur"].startswith("[B]")
				   and l["tour"] == 1 for l in journal)


# ── Placement hit-and-run + retour dans les ombres ───────────────────────────────────

ESPECE_HIT_AND_RUN = dict(ESPECE_FORTE, _id="espece:ours_hr", tags=["monstre", "ia_hit_and_run"])
ESPECE_HR_2 = dict(ESPECE_FORTE, _id="espece:ours_hr_2", tags=["monstre", "ia_hit_and_run_2"])
ESPECE_HR_BERSERKER = dict(ESPECE_FORTE, _id="espece:ours_hr_berserker",
						   tags=["monstre", "ia_hit_and_run", "ia_berserker"])
# Miroir de competence:furtivite (assassin) : active, sur soi, pose la furtivité.
COMP_SE_CACHER = {
	"_id": "competence:se_cacher_test", "type": "competence", "nom": "Furtivité",
	"vocation": "assassin", "mode": "active", "niveau": 0, "cout_pm": 0,
	"cible": "soi", "portee": 1, "effets": {"furtivite": 1},
}
CHARACTER_OMBRE = dict(
	CHARACTER, _id="character:user:test_ombre",
	competences_connues=["competence:se_cacher_test"],
	slots_actions=[{"type": "attaque", "ref": "cac"}, {"type": "ramasser"}, {"type": "fuir"},
				   {"type": "competence", "ref": "competence:se_cacher_test"}])
DOCS_PLACEMENT = dict(DOCS, **{d["_id"]: d for d in (
	ESPECE_HIT_AND_RUN, ESPECE_HR_2, ESPECE_HR_BERSERKER, COMP_SE_CACHER, CHARACTER_OMBRE)})


def _frappes(journal, camp, tour=1):
	return [l for l in journal if l["kind"] in ("hit", "crit")
			and l["acteur"].startswith(f"[{camp}]") and l["tour"] == tour]


def test_hit_and_run_frappe_une_fois_puis_se_replie(jets_surs):
	bel = simulateur.construire_belligerant({"type": "espece", "id": "espece:ours_hr"},
											DOCS_PLACEMENT.get)
	dep = bel["snapshot_reference"]["deplacement"]
	res = simulateur.simuler_duel(
		{"type": "espece", "id": "espece:ours_hr"}, {"type": "espece", "id": "espece:rat_test"},
		distance=1, passes=1, get_doc_fn=DOCS_PLACEMENT.get, plafond_rounds=1)
	assert len(_frappes(res["journal"], "A")) == 1
	# Repli avec TOUTES ses cases (aucune dépensée pour approcher au contact).
	assert any(f"se replie hors d'atteinte ({dep} case(s), distance {1 + dep})" in l["texte"]
			   for l in res["journal"])
	assert res["a"]["arsenal"]["placement"] == "hit_and_run"


def test_hit_and_run_2_frappe_deux_fois_puis_repli_borne(jets_surs):
	from utils import ia_monstre
	bel = simulateur.construire_belligerant({"type": "espece", "id": "espece:ours_hr_2"},
											DOCS_PLACEMENT.get)
	snap = bel["snapshot_reference"]
	repli = ia_monstre.repli_hit_and_run(snap["ia"], snap["deplacement"])
	assert snap["actions_max"] >= 2 and repli < snap["deplacement"]
	res = simulateur.simuler_duel(
		{"type": "espece", "id": "espece:ours_hr_2"}, {"type": "espece", "id": "espece:rat_test"},
		distance=1, passes=1, get_doc_fn=DOCS_PLACEMENT.get, plafond_rounds=1)
	assert len(_frappes(res["journal"], "A")) == 2
	assert any(f"se replie hors d'atteinte ({repli} case(s), distance {1 + repli})" in l["texte"]
			   for l in res["journal"])
	assert (res["a"]["arsenal"]["placement_coups"], res["a"]["arsenal"]["placement_repli"]) == (2, repli)


def test_hit_and_run_berserker_ne_recule_pas(jets_surs):
	bel = simulateur.construire_belligerant({"type": "espece", "id": "espece:ours_hr_berserker"},
											DOCS_PLACEMENT.get)
	res = simulateur.simuler_duel(
		{"type": "espece", "id": "espece:ours_hr_berserker"}, {"type": "espece", "id": "espece:rat_test"},
		distance=1, passes=1, get_doc_fn=DOCS_PLACEMENT.get, plafond_rounds=1)
	assert len(_frappes(res["journal"], "A")) == bel["snapshot_reference"]["actions_max"]
	assert not any("se replie" in l["texte"] for l in res["journal"])
	assert res["a"]["arsenal"]["placement"] == ""


def test_sous_les_yeux_il_frappe_de_toutes_ses_actions(jets_surs, monkeypatch):
	# Duel en ligne droite : l'adversaire le regarde toujours — se cacher ne servirait à
	# rien (Auteur, 09/12 : on ne disparaît pas sous un regard), il frappe de tout.
	monkeypatch.setattr(combat, "_tenter_detection", lambda doc, m, j, echec_texte=None: False)
	bel = simulateur.construire_belligerant({"type": "character", "id": CHARACTER_OMBRE["_id"]},
											DOCS_PLACEMENT.get)
	res = simulateur.simuler_duel(
		{"type": "character", "id": CHARACTER_OMBRE["_id"]}, {"type": "espece", "id": "espece:rat_test"},
		distance=1, passes=1, get_doc_fn=DOCS_PLACEMENT.get, plafond_rounds=1)
	assert len(_frappes(res["journal"], "A")) == bel["snapshot_reference"]["actions_max"]
	assert not any("se fond dans les ombres" in l["texte"] for l in res["journal"])


def test_revele_il_garde_sa_derniere_action_pour_se_cacher(jets_surs, monkeypatch):
	# Hors du regard de l'adversaire (il lui tournerait le dos) : la dernière action sert à
	# se fondre dans les ombres.
	monkeypatch.setattr(combat, "_tenter_detection", lambda doc, m, j, echec_texte=None: False)
	monkeypatch.setattr(combat, "sous_le_regard", lambda *a, **k: False)
	bel = simulateur.construire_belligerant({"type": "character", "id": CHARACTER_OMBRE["_id"]},
											DOCS_PLACEMENT.get)
	assert [d["label"] for d in bel["arsenal"]["dissimulations"]] == ["Furtivité"]
	res = simulateur.simuler_duel(
		{"type": "character", "id": CHARACTER_OMBRE["_id"]}, {"type": "espece", "id": "espece:rat_test"},
		distance=1, passes=1, get_doc_fn=DOCS_PLACEMENT.get, plafond_rounds=1)
	journal = res["journal"]
	actions = bel["snapshot_reference"]["actions_max"]
	assert len(_frappes(journal, "A")) == actions - 1
	lignes_a = [l["texte"] for l in journal if l["acteur"].startswith("[A]") and l["tour"] == 1]
	assert "se fond dans les ombres" in lignes_a[-1]


# ── Sorts tirés par un monstre ───────────────────────────────────────────────────────

SORT_TRAIT_A = {"_id": "sort:trait_a_test", "type": "sort", "nom": "Trait de givre",
				"vocation": "mage", "niveau": 1, "cout_pm": 2, "cible": "ennemi", "portee": 6,
				"jet": "magique", "effets": {"degats": "2D6"}}
SORT_TRAIT_B = dict(SORT_TRAIT_A, _id="sort:trait_b_test", nom="Trait de feu")
ESPECE_MAGE = {"_id": "espece:ours_mage", "type": "espece", "nom": "Ours mage",
			   "base_attributes": _attrs(V=4, F=40, R=40, Ag=40, Vol=60, Int=60),
			   "tags": ["monstre"], "sorts": ["sort:trait_a_test", "sort:trait_b_test"]}
PROFIL_MAGE = {"_id": "profil:mage_test", "type": "profil", "nom": "Mage", "niveau": 2,
			   "attributs_modifier": {}}
DOCS_MAGIE = dict(DOCS, **{d["_id"]: d for d in (SORT_TRAIT_A, SORT_TRAIT_B, ESPECE_MAGE, PROFIL_MAGE)})


@pytest.fixture
def magie(monkeypatch):
	"""Le tirage des sorts (`combat.roll_monster_sorts`) lit la base globale du moteur."""
	monkeypatch.setattr(combat, "get_doc", DOCS_MAGIE.get)


def test_un_monstre_lance_ses_sorts_tires_une_capacite_par_tour(jets_surs, magie):
	spec = {"type": "espece", "id": "espece:ours_mage", "profil": "profil:mage_test"}
	bel = simulateur.construire_belligerant(spec, DOCS_MAGIE.get)
	snap = bel["fabrique"]()
	assert sorted(snap["sorts_connus"]) == ["sort:trait_a_test", "sort:trait_b_test"]
	assert len(snap["_sim_sorts"]) == 2 and snap["_sim_une_capacite"] is True
	res = simulateur.simuler_duel(spec, {"type": "espece", "id": "espece:rat_test"},
								  distance=5, passes=1, get_doc_fn=DOCS_MAGIE.get, plafond_rounds=1)
	# Round 1 : deux sorts, des PM et la cible à portée même après son approche (distance 3),
	# mais une seule capacité par tour. (Au contact ensuite, un sort à distance est interdit.)
	sorts = [l for l in _frappes(res["journal"], "A", 1) if "Trait de" in l["texte"]]
	assert len(sorts) == 1
	assert any("avance" in l["texte"] and "distance 3" in l["texte"] for l in res["journal"]
			   if l["acteur"].startswith("[A]") and l["tour"] == 1)
	# Le récap dit ce qu'un spécimen tire, et parmi quoi.
	assert res["a"]["arsenal"]["sorts_tires"] == 2
	assert sorted(res["a"]["arsenal"]["sorts_possibles"]) == ["Trait de feu", "Trait de givre"]


def test_un_monstre_lance_ses_sorts_au_contact(jets_surs, magie):
	"""Moteur : un monstre lance sur toute cible à portée et en vue, contact compris ; l'interdit
	« engagé » ne vaut que pour le joueur."""
	spec = {"type": "espece", "id": "espece:ours_mage", "profil": "profil:mage_test"}
	res = simulateur.simuler_duel(spec, {"type": "espece", "id": "espece:rat_test"},
								  distance=1, passes=1, get_doc_fn=DOCS_MAGIE.get, plafond_rounds=1)
	assert len([l for l in _frappes(res["journal"], "A") if "Trait de" in l["texte"]]) == 1


ESPECE_ARTILLEUR = dict(ESPECE_MAGE, _id="espece:ours_artilleur", tags=["monstre", "ia_artilleur"])
DOCS_MAGIE[ESPECE_ARTILLEUR["_id"]] = ESPECE_ARTILLEUR


def test_artilleur_lance_puis_recule_sans_frapper_au_contact(jets_surs, magie):
	spec = {"type": "espece", "id": "espece:ours_artilleur", "profil": "profil:mage_test"}
	snap = simulateur.construire_belligerant(spec, DOCS_MAGIE.get)["snapshot_reference"]
	dep, act = snap["deplacement"], snap["actions_max"]
	res = simulateur.simuler_duel(spec, {"type": "espece", "id": "espece:rat_test"},
								  distance=1, passes=1, get_doc_fn=DOCS_MAGIE.get, plafond_rounds=1)
	frappes = _frappes(res["journal"], "A")
	assert len(frappes) == 1 and "Trait de" in frappes[0]["texte"]     # le sort, pas le contact
	# Recul : un pas tant qu'il reste une action (1 dépensée par le sort, un pas coûte
	# actions_max / deplacement), une case et de la portée à gagner — `combat._deplacement_ia`.
	pas = 0
	while (pas < dep and 1 + pas < SORT_TRAIT_A["portee"]
		   and act - 1 - combat._move_ap_used_for(snap, pas) > 0):
		pas += 1
	assert pas >= 1
	assert any(f"recule prudemment ({pas} case(s), distance {1 + pas})" in l["texte"]
			   for l in res["journal"])
	assert res["a"]["arsenal"]["placement"] == "artilleur"


def test_artilleur_approche_jusqu_a_sa_portee_seulement(jets_surs, magie):
	spec = {"type": "espece", "id": "espece:ours_artilleur", "profil": "profil:mage_test"}
	res = simulateur.simuler_duel(spec, {"type": "espece", "id": "espece:rat_test"},
								  distance=9, passes=1, get_doc_fn=DOCS_MAGIE.get, plafond_rounds=1)
	# Il s'arrête à la portée de ses sorts (6) et lance, au lieu de foncer au contact.
	assert any(f"avance de 3 case(s) (distance {SORT_TRAIT_A['portee']})" in l["texte"]
			   for l in res["journal"] if l["acteur"].startswith("[A]"))
	assert all("Trait de" in l["texte"] for l in _frappes(res["journal"], "A"))


def test_artilleur_sans_capacite_payable_se_bat_au_contact(jets_surs, magie):
	spec = {"type": "espece", "id": "espece:ours_artilleur", "profil": "profil:mage_test",
			"stats": {"pm_max": 0}}
	res = simulateur.simuler_duel(spec, {"type": "espece", "id": "espece:rat_test"},
								  distance=1, passes=1, get_doc_fn=DOCS_MAGIE.get, plafond_rounds=1)
	assert not any("recule" in l["texte"] for l in res["journal"])
	assert any("Attaque naturelle" in l["texte"] for l in _frappes(res["journal"], "A"))


def test_un_joueur_n_a_pas_la_limite_d_une_capacite():
	assert simulateur._capacite_permise({"capacite_lancee": True})
	assert not simulateur._capacite_permise({"capacite_lancee": True, "_sim_une_capacite": True})


def test_portee_visee_ignore_une_capacite_en_recharge():
	comp = {"id": "competence:souffle_test", "cout_pm": 0, "portee": 7, "effets": {"degats": "1D6"}}
	acteur = {"attaque_profils": [{"portee": 1}], "currentPM": 0}
	arsenal = {"competences": [comp]}
	assert simulateur._portee_visee(acteur, arsenal) == 7
	acteur["recharges"] = {"competence:souffle_test": 2}
	assert simulateur._portee_visee(acteur, arsenal) == 1


# ── Potentiels ───────────────────────────────────────────────────────────────────────

REGLES_TEST = {
	"defense_reference": 50, "pm_def_reference": 50, "pa_reference": 0,
	"poids_offense": 1.0, "poids_survie": 1.0,
	"facteur_pa": 0.0, "facteur_esquive": 0.0, "bonus_portee": 0.0,
	"poids_soin": 1.0, "poids_pm_rendus": 0.0, "poids_regen": 0.0,
	"poids_buff": 0.0, "poids_esquive_octroyee": 0.0, "poids_furtivite": 0.0,
}


def _snapshot_simple():
	return {
		"actions_max": 2, "pm_max": 30, "pv_max": 100, "pa": 5, "ag": 40, "esquive": 0,
		"cc": 50, "cd": 0, "toucher_magique": 0, "degats_cc": "1D6+2",
		"attaque_profils": [{"mode": "cac", "portee": 1, "ranged": False,
							 "toucher": "cc", "degats": "degats_cc", "label": "Épée"}],
	}


def test_potentiel_combat_valeurs_a_la_main():
	res = potentiel.potentiel_combat(_snapshot_simple(), {"sorts": [], "competences": []},
									 regles=REGLES_TEST)
	# seuil = 50 + 50 − 50 = 50 → p 0.5 ; E("1D6+2") = 5.5 ; ×2 actions = 5.5/round.
	assert res["offense"] == 5.5
	assert res["survie"] == 100
	assert res["total"] == round(math.sqrt(5.5 * 100), 1)
	assert res["option_retenue"] == "Épée"


def test_potentiel_support_soin_et_espece_a_zero():
	soutien = {"kind": "sort", "id": "sort:soin_test", "label": "Soin léger", "icon": "",
			   "cout_pm": 5, "effets": {"pv": 20, "pm": 0, "regen_pv": 0, "regen_pm": 0,
										"buffs": {}, "duree": 0, "esquive": 0, "furtivite": 0},
			   "compteur": "sorts", "source": {}}
	res = potentiel.potentiel_support({"pm_max": 30}, {"soutiens": [soutien]}, regles=REGLES_TEST)
	assert res["total"] == 20.0
	assert res["detail"][0]["label"] == "Soin léger"

	bel = simulateur.construire_belligerant({"type": "espece", "id": "espece:ours_test"}, get_doc)
	res_espece = potentiel.potentiel_support(bel["snapshot_reference"], bel["arsenal"],
											 regles=REGLES_TEST)
	assert res_espece["total"] == 0.0


def test_snapshot_median_est_deterministe():
	a = simulateur._snapshot_median(ESPECE_VARIABLE, PROFIL_VARIABLE)
	b = simulateur._snapshot_median(ESPECE_VARIABLE, PROFIL_VARIABLE)
	assert a["caracts_base"] == b["caracts_base"]
	# Milieu du modificateur de F : min 20 + (0+20)//2 = 30, clampé dans [20, 40].
	assert a["caracts_base"]["F"] == 30


# ── Reproductibilité Monte Carlo ─────────────────────────────────────────────────────

def test_monte_carlo_reproductible_par_seed():
	def run():
		random.seed(42)
		return simulateur.simuler_duel(
			{"type": "espece", "id": "espece:loup_test", "profil": "profil:test"},
			{"type": "espece", "id": "espece:rat_test"},
			distance=3, passes=40, get_doc_fn=get_doc)
	r1, r2 = run(), run()
	assert r1["a"]["victoires"] == r2["a"]["victoires"]
	assert r1["rounds"] == r2["rounds"]
	assert r1["a"]["pv_restants_moyens"] == r2["a"]["pv_restants_moyens"]


# ── Pur affaiblissement (malus, PM, états de tour) ───────────────────────────────────

COMP_EFFROI = {"_id": "competence:monstre_effroi_test", "type": "competence", "nom": "Cri d'effroi",
			   "vocation": "monstre", "mode": "active", "niveau": 1, "cout_pm": 0, "cible": "ennemi",
			   "portee": 3, "jet": "magique", "recharge": 3, "effets": {"deroute": 1, "duree": 2}}
COMP_SIPHON = {"_id": "competence:monstre_siphon_test", "type": "competence", "nom": "Siphon",
			   "vocation": "monstre", "mode": "active", "niveau": 1, "cout_pm": 0, "cible": "ennemi",
			   "portee": 3, "jet": "magique", "effets": {"degats_pm": "2D6"}}
COMP_ENTRAVE = {"_id": "competence:monstre_entrave_test", "type": "competence", "nom": "Entrave",
				"vocation": "monstre", "mode": "active", "niveau": 1, "cout_pm": 0, "cible": "ennemi",
				"portee": 3, "jet": "magique", "effets": {"buffs": {"Ag": -30}, "duree": 3}}
ESPECE_SIRENE = {"_id": "espece:sirene_test", "type": "espece", "nom": "Sirène",
				 "base_attributes": _attrs(V=4, F=0, R=40, Ag=60, Vol=60, Int=60),
				 "tags": ["monstre"], "competences": [COMP_EFFROI["_id"]]}
DOCS_DEBUFF = dict(DOCS, **{d["_id"]: d for d in (COMP_EFFROI, COMP_SIPHON, COMP_ENTRAVE, ESPECE_SIRENE)})


def _snap(spec, docs=DOCS_DEBUFF):
	return simulateur.construire_belligerant(spec, docs.get)["fabrique"]()


def test_une_capacite_de_pur_affaiblissement_est_une_option_jouable():
	sirene = _snap({"type": "espece", "id": "espece:sirene_test"})
	arsenal = {"sorts": [], "competences": [simulateur._resoudre_capacite(
		simulateur.normaliser_competence(c), {}) for c in (COMP_EFFROI, COMP_SIPHON, COMP_ENTRAVE)]}
	noms = [o["label"] for o in simulateur._options_jouables(sirene, arsenal, 2)]
	assert {"Cri d'effroi", "Siphon", "Entrave"} <= set(noms)


def test_score_bonus_d_effet_seulement_s_il_est_neuf():
	sirene = _snap({"type": "espece", "id": "espece:sirene_test"})
	rat = _snap({"type": "espece", "id": "espece:rat_test"})
	comp = simulateur._resoudre_capacite(simulateur.normaliser_competence(COMP_ENTRAVE), {})
	option = next(o for o in simulateur._options_jouables(sirene, {"competences": [comp]}, 2)
				  if o["kind"] == "competence")
	p = simulateur._seuil_de(sirene, rat, option) / 100.0
	from utils import capacites_monstre
	assert simulateur._score_option(sirene, rat, option) == pytest.approx(p * capacites_monstre.BONUS_EFFET)
	rat["effets_actifs"] = [{"source_id": COMP_ENTRAVE["_id"], "duree": 2, "buffs": {"Ag": -30}}]
	assert simulateur._score_option(sirene, rat, option) == 0


def test_siphon_vide_les_pm_sans_toucher_aux_pv(jets_surs):
	sirene = _snap({"type": "espece", "id": "espece:sirene_test"})
	cible = _snap({"type": "espece", "id": "espece:sirene_test"})
	cible["currentPM"] = cible["pm_max"] = 30
	pv = cible["currentPV"]
	comp = simulateur._resoudre_capacite(simulateur.normaliser_competence(COMP_SIPHON), {})
	option = next(o for o in simulateur._options_jouables(sirene, {"competences": [comp]}, 2)
				  if o["kind"] == "competence")
	pseudo = {"tour": 1, "log": [], "etages": True, "joueurs": [], "status": "simulation"}
	simulateur._executer_attaque(sirene, cible, option, {"pseudo": pseudo, "distance": 2})
	assert cible["currentPM"] == 20 and cible["currentPV"] == pv   # roll_dice figé à 10


def test_un_etat_de_tour_fait_perdre_le_tour(jets_surs, monkeypatch):
	"""La Sirène (initiative 60) crie : le Rat, en déroute, passe son tour au round 1."""
	monkeypatch.setattr(combat, "get_doc", DOCS_DEBUFF.get)
	res = simulateur.simuler_duel({"type": "espece", "id": "espece:sirene_test"},
								  {"type": "espece", "id": "espece:rat_test"},
								  distance=2, passes=1, get_doc_fn=DOCS_DEBUFF.get, plafond_rounds=1)
	assert any("Cri d'effroi" in l["texte"] for l in _frappes(res["journal"], "A"))
	assert any(l["acteur"].startswith("[B]") and "effroi" in l["texte"] and "ne fait rien" in l["texte"]
			   for l in res["journal"])
	assert not _frappes(res["journal"], "B")
