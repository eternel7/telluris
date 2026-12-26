"""Rotation du tableau de guilde (utils/quetes.py) — logique pure, sans DB.

Une offre GÉNÉRÉE a une durée de vie : passé son terme, elle est réputée prise par un autre
aventurier — son doc est supprimé et une nouvelle offre la remplace. Les accès DB de
`utils/quetes.py` sont des imports directs de `db.config` : on les monkeypatche sur le module.
"""

import pytest

from models import character_stats
from utils import quetes


# ── Monde de test ────────────────────────────────────────────────────────────────
# Une guilde et sa cité. Le parent porte assez d'espèces de rencontres pour que le générateur
# ait toujours des cibles distinctes sous la main (le tableau est borné par ce vivier).

GUILDE = {"_id": "lieu:guilde", "type": "lieu", "categorie": "guilde_aventurier",
          "lieu_parent": "lieu:ville"}
VILLE = {
	"_id": "lieu:ville", "type": "lieu", "categorie": "ville", "niveau": 1,
	"table_evenements": [
		{"type": "combat", "especes": [f"espece:bestiole{i}" for i in range(8)]},
	],
	"rencontres": [{"espece": f"espece:bestiole{i}"} for i in range(8)],
}
ESPECES = {
	f"espece:bestiole{i}": {
		"_id": f"espece:bestiole{i}", "type": "espece", "nom": f"Bestiole {i}",
		"caracteristiques": {"F": [20, 30], "R": [20, 30], "Ag": [20, 30], "V": [4, 5]},
	}
	for i in range(8)
}


@pytest.fixture
def board(monkeypatch):
	"""Base en mémoire branchée sur les accès DB du module `quetes`."""
	docs = dict(ESPECES)
	docs[VILLE["_id"]] = VILLE
	docs[GUILDE["_id"]] = GUILDE
	supprimes = []

	monkeypatch.setattr(quetes, "get_doc", lambda doc_id: docs.get(doc_id))
	monkeypatch.setattr(quetes, "find_docs", lambda selector, fields=None: [
		d for d in docs.values() if d.get("type") == selector.get("type")
	])

	def save_doc_fn(doc):
		docs[doc["_id"]] = doc
		return doc

	def delete_doc_fn(doc):
		docs.pop(doc["_id"], None)
		supprimes.append(doc)
		return None

	monkeypatch.setattr(quetes, "save_doc", save_doc_fn)
	monkeypatch.setattr(quetes, "delete_doc", delete_doc_fn)
	# Horloge figée : `remplir_tableau` lit l'heure lui-même, les `expire_at` des tests sont
	# donc à situer autour de 1000 (et non sur l'epoch réelle).
	monkeypatch.setattr(quetes, "now_epoch", lambda: 1000)
	monkeypatch.setattr(character_stats, "QUETE_BOARD_TAILLE", 6)
	# La place réservée au renom a son propre test (`test_la_place_reservee_…`).
	monkeypatch.setattr(character_stats, "QUETE_BOARD_RESERVEES", 0)
	monkeypatch.setattr(character_stats, "QUETE_BOARD_DUREE_SECONDES", 3600)
	monkeypatch.setattr(character_stats, "QUETE_BOARD_DUREE_JITTER", 0.5)
	return {"docs": docs, "supprimes": supprimes}


def offre(oid, source="genere", statut="offerte", **champs):
	"""Offre minimale au tableau de la guilde (les champs d'horodatage varient selon le test)."""
	return {
		"_id": oid, "type": "quete", "source": source, "statut": statut,
		"giver": "lieu:guilde", "titre": oid, "objectif": {"type": "kill", "cible": oid, "quantite": 3},
		"recompenses": {"xp": 10, "cuivre": 30},
		**champs,
	}


# ── Durée de vie tirée à la génération ───────────────────────────────────────────

def test_expire_at_dans_la_fenetre_jittee(board, monkeypatch):
	monkeypatch.setattr(quetes, "now_epoch", lambda: 1000)
	q = quetes.generer_quete(GUILDE, VILLE, "kill", "espece:bestiole0", 1)
	assert q["genere_at"] == 1000
	assert 1000 + 1800 <= q["expire_at"] <= 1000 + 5400  # [D×0.5, D×1.5]


def test_les_offres_dun_meme_lot_ne_periment_pas_ensemble(board):
	"""Tout l'intérêt du jitter : sans lui, les 6 offres du tableau basculeraient d'un bloc."""
	echeances = {
		quetes.generer_quete(GUILDE, VILLE, "kill", f"espece:bestiole{i}", 1)["expire_at"]
		for i in range(8)
	}
	assert len(echeances) > 1


def test_jitter_nul_donne_une_duree_fixe(board, monkeypatch):
	monkeypatch.setattr(character_stats, "QUETE_BOARD_DUREE_JITTER", 0.0)
	monkeypatch.setattr(quetes, "now_epoch", lambda: 1000)
	q = quetes.generer_quete(GUILDE, VILLE, "kill", "espece:bestiole0", 1)
	assert q["expire_at"] == 1000 + 3600


# ── offre_perimee ────────────────────────────────────────────────────────────────

def test_generee_echue_est_perimee(board):
	assert quetes.offre_perimee(offre("quete:a", expire_at=1000), 1000) is True


def test_generee_fraiche_ne_lest_pas(board):
	assert quetes.offre_perimee(offre("quete:a", expire_at=1001), 1000) is False


def test_authoree_ne_perime_jamais(board):
	"""Une mission écrite est un contenu de scénario, pas un contrat pris par un passant."""
	vieille = offre("quete:borin", source="authoree", expire_at=1)
	assert quetes.offre_perimee(vieille, 999_999) is False


def test_acceptee_nest_pas_concernee(board):
	"""Elle a quitté le tableau : c'est le snapshot du joueur qui compte désormais."""
	prise = offre("quete:a", statut="acceptee", expire_at=1)
	assert quetes.offre_perimee(prise, 999_999) is False


def test_repli_legacy_sur_genere_at(board):
	"""Offre d'avant la feature (pas d'`expire_at`) : l'échéance se dérive de `genere_at`."""
	legacy = offre("quete:a", genere_at=1000)
	assert quetes.offre_perimee(legacy, 1000 + 3599) is False
	assert quetes.offre_perimee(legacy, 1000 + 3600) is True


def test_offre_sans_aucun_horodatage_est_perimee(board):
	assert quetes.offre_perimee(offre("quete:a"), 1000) is True


# ── Purge + recomplétion du tableau ──────────────────────────────────────────────

def test_purge_supprime_les_docs_perimes_et_garde_les_autres(board):
	perimee = offre("quete:vieille", expire_at=500)
	fraiche = offre("quete:fraiche", expire_at=5000)

	restantes = quetes.purger_offres_perimees([perimee, fraiche], 1000)

	assert restantes == [fraiche]
	assert board["supprimes"] == [perimee]


def test_le_tableau_remplace_les_offres_perimees(board):
	"""2 périmées sur 6 → les 2 docs sont supprimés, les 4 autres survivent à l'identique,
	et le tableau est recomplété à QUETE_BOARD_TAILLE."""
	docs = board["docs"]
	survivantes = []
	for i in range(4):
		o = offre(f"quete:fraiche{i}", expire_at=5000)
		o["objectif"] = {"type": "kill", "cible": f"espece:bestiole{i}", "quantite": 3}
		docs[o["_id"]] = o
		survivantes.append(o["_id"])
	for i in range(2):
		o = offre(f"quete:vieille{i}", expire_at=1)
		o["objectif"] = {"type": "kill", "cible": f"espece:bestiole{4 + i}", "quantite": 3}
		docs[o["_id"]] = o

	offres = quetes.remplir_tableau(GUILDE)

	assert sorted(d["_id"] for d in board["supprimes"]) == ["quete:vieille0", "quete:vieille1"]
	ids = {o["_id"] for o in offres}
	assert set(survivantes) <= ids            # les fraîches sont restées telles quelles
	assert not (ids & {"quete:vieille0", "quete:vieille1"})
	assert len(offres) == 6                   # le tableau est plein à nouveau
	# Les remplaçantes sont bien de vraies nouvelles offres persistées.
	nouvelles = ids - set(survivantes)
	assert len(nouvelles) == 2
	assert all(docs[n]["source"] == "genere" and docs[n]["expire_at"] for n in nouvelles)


def test_une_quete_authoree_ancienne_reste_au_tableau(board):
	"""Elle occupe une place hors quota généré : le tableau se remplit AUTOUR d'elle."""
	docs = board["docs"]
	docs["quete:borin"] = offre("quete:borin", source="authoree", genere_at=1)

	offres = quetes.remplir_tableau(GUILDE)

	assert "quete:borin" in {o["_id"] for o in offres}
	assert board["supprimes"] == []
	assert len([o for o in offres if o.get("source") == "genere"]) == 6


def test_la_place_reservee_s_ajoute_et_ne_se_double_pas(board, monkeypatch):
	monkeypatch.setattr(character_stats, "QUETE_BOARD_RESERVEES", 1)
	for _ in range(2):                         # un second remplissage ne recrée rien
		offres = quetes.remplir_tableau(GUILDE)
		assert len(offres) == 7
		assert len([o for o in offres if o.get("reservee")]) == 1


def test_la_place_reservee_prend_la_meilleure_du_vivier(board, monkeypatch):
	monkeypatch.setattr(character_stats, "QUETE_BOARD_RESERVEES", 1)
	monkeypatch.setattr(character_stats, "QUETE_BOARD_TAILLE", 0)
	xp = iter(range(10, 10 + 10 * len(ESPECES), 10))
	vus = []

	def generer(guilde, parent, type_obj, cible, *_a, **_k):
		vus.append(next(xp))
		return offre(f"quete:{cible}", expire_at=5000, objectif={"type": type_obj, "cible": cible},
					 recompenses={"xp": vus[-1], "cuivre": 0})
	monkeypatch.setattr(quetes, "generer_quete", generer)
	offres = quetes.remplir_tableau(GUILDE)
	assert len(vus) == quetes.RESERVEE_ESSAIS
	assert [o["recompenses"]["xp"] for o in offres] == [max(vus)]


# ── Lister ≠ recompléter ─────────────────────────────────────────────────────────
# `terminer`/`déposer`/`abandonner` ne libèrent AUCUNE place (la quête a quitté le tableau à
# l'acceptation) : ils listent, ils ne génèrent pas.

def test_lister_offres_purge_mais_ne_genere_rien(board):
	docs = board["docs"]
	docs["quete:vieille"] = offre("quete:vieille", expire_at=1)
	docs["quete:fraiche"] = offre("quete:fraiche", expire_at=5000)
	saves = []
	vrai_save = quetes.save_doc
	quetes.save_doc = lambda d: saves.append(d) or vrai_save(d)
	try:
		offres = quetes.lister_offres(GUILDE)
	finally:
		quetes.save_doc = vrai_save

	assert [o["_id"] for o in offres] == ["quete:fraiche"]   # une seule, PAS recomplétée à 6
	assert [d["_id"] for d in board["supprimes"]] == ["quete:vieille"]  # la purge, elle, opère
	assert saves == []                                       # aucune génération persistée


def test_remplir_tableau_complete_la_ou_lister_se_tait(board):
	"""Même départ que le test précédent : c'est bien la COMPLÉTION qui les sépare."""
	board["docs"]["quete:fraiche"] = offre("quete:fraiche", expire_at=5000)
	assert len(quetes.remplir_tableau(GUILDE)) == 6


# ── Mémoïsation des find_docs (le poste le plus cher du remplissage) ─────────────

def _foret_de_chene() -> dict:
	"""Un item de chêne par tier de BOIS_A_COUPER. Seule la `branche` est transportable
	(≤ QUETE_COLLECT_POIDS_MAX) et terminale (pas de tag `a_couper`) — miroir d'Auxerre,
	dont les ressources comptent plusieurs tailles de bois coupables de la même essence."""
	out = {}
	for i, tier in enumerate(character_stats.BOIS_A_COUPER):
		tags = ["essence_chene"] + ([] if tier == "branche" else ["a_couper"])
		out[tier] = {
			"_id": f"item:chene_{tier}", "type": "item", "nom": f"Chêne ({tier})",
			"poids": 2 if tier == "branche" else 100 * (i + 1),
			"sous_categorie": tier, "tags": tags,
		}
	return out


def test_cibles_collect_memoise_les_requetes_de_bois(board):
	"""⚠️ Le mémo est indispensable, pas cosmétique : `bois.pieces_legeres` fait UNE requête
	PAR TIER de BOIS_A_COUPER, et `cibles_collect` l'appelle une fois par ressource coupable
	— cinq tailles de chêne redemandaient cinq fois les mêmes six listes."""
	docs = board["docs"]
	foret = _foret_de_chene()
	docs.update({d["_id"]: d for d in foret.values()})
	coupables = [d for d in foret.values() if "a_couper" in d["tags"]]
	parent = dict(VILLE, rencontres=[],
				  ressources=[{"ressource": d["_id"]} for d in coupables])

	appels = []
	def compte(selector, fields=None):
		appels.append(selector.get("sous_categorie"))
		return [d for d in docs.values()
				if d.get("type") == "item" and d.get("sous_categorie") == selector.get("sous_categorie")]

	nu = quetes.cibles_collect(parent, lambda i: docs.get(i), compte)
	nb_nu = len(appels)
	appels.clear()
	memo = quetes.cibles_collect(parent, lambda i: docs.get(i), quetes._cached_finder(compte))

	assert memo == nu                                          # même résultat, au doc près
	assert memo == [foret["branche"]["_id"]]                    # seule la pièce légère est visée
	assert len(appels) == len(character_stats.BOIS_A_COUPER)    # une requête par tier, pas plus
	assert nb_nu == len(appels) * len(coupables)                # sans le mémo : × le nb de ressources
	assert nb_nu > len(appels)                                  # …et c'était bien un gaspillage


def test_cached_finder_distingue_les_selectors(board):
	"""Le mémo est local à la passe et n'a pas le droit de confondre deux requêtes."""
	appels = []
	finder = quetes._cached_finder(lambda sel, fields=None: appels.append(sel) or [sel])
	finder({"type": "item", "sous_categorie": "a"})
	finder({"type": "item", "sous_categorie": "a"})
	finder({"type": "item", "sous_categorie": "b"})
	assert len(appels) == 2


# ── Capitale : le pays relié ouvre ses rencontres et ses ressources ──────────────
# Une capitale relie le pays par des connexions : ses monstres et ses ressources deviennent
# des cibles `kill`/`collect` du tableau, hors les murs. Une ville ordinaire reste locale.

def _monde_capitale(docs, sous_categorie="capitale", status="ouvert"):
	"""Cité (une espèce locale) + pays (cinq espèces dont la locale) reliés par une route."""
	cite = {"_id": "lieu:capitale", "type": "lieu", "categorie": "ville",
			"sous_categorie": sous_categorie, "rencontres": [{"espece": "espece:bestiole0"}]}
	pays = {"_id": "lieu:royaume", "type": "lieu", "categorie": "pays", "label": "Royaume",
			"rencontres": [{"espece": f"espece:bestiole{i}"} for i in range(5)],
			"ressources": [{"ressource": "item:herbe"}]}
	guilde = {"_id": "lieu:guilde_capitale", "type": "lieu", "categorie": "guilde_aventurier",
			  "lieu_parent": cite["_id"]}
	docs.update({d["_id"]: d for d in (cite, pays, guilde)})
	docs["item:herbe"] = {"_id": "item:herbe", "type": "item", "nom": "Herbe", "poids": 1}
	docs["link:capitale_royaume"] = {
		"_id": "link:capitale_royaume", "type": "connection",
		"nodes": [{"lieu": pays["_id"], "pos": [1, 1]}, {"lieu": cite["_id"], "pos": [0, 0]}],
		"metadata": {"type": "chemin", "status": status},
	}
	return cite, pays, guilde


def test_pays_relies_ne_vaut_que_pour_une_capitale_et_une_route_ouverte(board):
	docs = board["docs"]
	cite, pays, _ = _monde_capitale(docs)
	liens = [docs["link:capitale_royaume"]]
	assert [p["_id"] for p in quetes.pays_relies(cite, liens, docs.get)] == [pays["_id"]]
	assert quetes.pays_relies(dict(cite, sous_categorie="ville"), liens, docs.get) == []
	ferme = dict(liens[0], metadata={"status": "occupée"})
	assert quetes.pays_relies(cite, [ferme], docs.get) == []
	# Une connexion vers un lieu qui n'est pas un pays (quartier, porte…) n'ouvre rien.
	assert quetes.pays_relies(cite, liens, lambda i: dict(docs.get(i), categorie="ville")) == []


# ── Rayon de chasse d'une capitale dans son pays (QUETE_PAYS_RAYON) ──────────────
# Lutecia envoyait traquer un griffon au cœur des Alpes : seules les zones proches des portes de
# la capitale sur la carte du pays restent visées.

PAYS_ETENDU = {
	"_id": "lieu:royaume", "type": "lieu", "categorie": "pays", "label": "Royaume",
	"zone_influences": [{"zone": "zone:pres", "x": 3, "y": 4},
	                    {"zone": "zone:mixte", "x": 40, "y": 40},
	                    {"zone": "zone:mixte", "x": 5, "y": 1},
	                    {"zone": "zone:loin", "x": 60, "y": 30}],
	"rencontres": [{"espece": "espece:proche", "zones": ["zone:pres", "zone:loin"]},
	               {"espece": "espece:alpine", "zones": ["zone:loin"]},
	               {"espece": "espece:sans_zone"}],
	"ressources": [{"ressource": "item:edelweiss", "zones": ["zone:loin"]},
	               {"ressource": "item:herbe", "zones": ["zone:mixte"]}],
}


def test_pays_a_portee_ne_garde_que_les_zones_proches_des_portes():
	reduit = quetes.pays_a_portee(PAYS_ETENDU, [(1, 1)], 5)
	assert [(p["x"], p["y"]) for p in reduit["zone_influences"]] == [(3, 4), (5, 1)]
	assert reduit["rencontres"] == [{"espece": "espece:proche", "zones": ["zone:pres"]},
	                                {"espece": "espece:sans_zone"}]   # non localisable : gardée
	assert reduit["ressources"] == [{"ressource": "item:herbe", "zones": ["zone:mixte"]}]
	# Le doc d'origine (mis en cache par get_doc) n'est jamais muté.
	assert len(PAYS_ETENDU["zone_influences"]) == 4 and len(PAYS_ETENDU["rencontres"]) == 3
	# Distance de Chebyshev, borne incluse : (5,1) est à 4 de (1,1), (3,4) à 3.
	assert len(quetes.pays_a_portee(PAYS_ETENDU, [(1, 1)], 3)["zone_influences"]) == 1


def test_pays_a_portee_sans_rayon_ni_ancrage_rend_le_pays_entier():
	assert quetes.pays_a_portee(PAYS_ETENDU, [(1, 1)], 0) is PAYS_ETENDU
	assert quetes.pays_a_portee(PAYS_ETENDU, [], 5) is PAYS_ETENDU


def test_pays_relies_reduit_le_pays_autour_des_portes_de_la_capitale(board, monkeypatch):
	docs = board["docs"]
	cite, _, _ = _monde_capitale(docs)
	docs["lieu:royaume"] = PAYS_ETENDU
	liens = [docs["link:capitale_royaume"]]   # porte côté pays en (1,1)
	monkeypatch.setattr(character_stats, "QUETE_PAYS_RAYON", 5)
	(pays,) = quetes.pays_relies(cite, liens, docs.get)
	assert quetes.especes_du_parent(pays) == ["espece:proche", "espece:sans_zone"]
	# Rayon passé explicitement ou désactivé : le pays entier.
	(entier,) = quetes.pays_relies(cite, liens, docs.get, rayon=0)
	assert "espece:alpine" in quetes.especes_du_parent(entier)


def test_la_capitale_offre_les_cibles_du_pays_hors_les_murs(board):
	docs = board["docs"]
	cite, pays, guilde = _monde_capitale(docs)

	offres = quetes.remplir_tableau(guilde)

	cibles = {(o["objectif"]["type"], o["objectif"]["cible"]) for o in offres}
	attendues = ({("kill", f"espece:bestiole{i}") for i in range(5)} | {("collect", "item:herbe")})
	# La cité seule n'offre qu'UNE cible : le tableau plein vient du pays.
	assert len(offres) == min(character_stats.QUETE_BOARD_TAILLE, len(attendues))
	assert cibles <= attendues
	for o in offres:
		assert o["lieu_parent"] == cite["_id"]
		hors_murs = "hors les murs (Royaume)" in o["description"]
		# L'espèce que la cité porte elle-même reste une quête LOCALE, offerte une seule fois.
		assert hors_murs == (o["objectif"]["cible"] != "espece:bestiole0")


def test_une_ville_ordinaire_ignore_le_pays(board):
	docs = board["docs"]
	_, _, guilde = _monde_capitale(docs, sous_categorie="ville")
	offres = quetes.remplir_tableau(guilde)
	assert {o["objectif"]["cible"] for o in offres} == {"espece:bestiole0"}
