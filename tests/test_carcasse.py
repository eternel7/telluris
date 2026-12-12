# tests/test_carcasse.py
# Découpe d'une grosse carcasse en portions localisées (utils/carcasse.py) et dépeçage
# d'une portion au comptoir de la boucherie (utils/marche._matieres_entrantes).

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import character_stats
from utils import carcasse
from utils.marche import _matieres_entrantes, depecage_carcasse


def _cerf():
	"""Doc carcasse tel que le pose `dev/gen_carcasses_parties.py` (profil quadrupède)."""
	return {
		"_id": "item:cerf", "type": "item", "sous_categorie": "carcasse",
		"poids": [100, 250],
		"decoupe": [
			{"item": "item:cerf_tete",  "quantite": 1, "fraction": 0.12},
			{"item": "item:cerf_corps", "quantite": 1, "fraction": 0.52},
			{"item": "item:cerf_patte", "quantite": 4, "fraction": 0.28},
			{"item": "item:cerf_queue", "quantite": 1, "fraction": 0.08},
		],
	}


# ── Ce qui rend une carcasse découpable ─────────────────────────────────────────

def test_toute_carcasse_est_decoupable_sauf_un_morceau():
	assert carcasse.item_est_decoupable(_cerf())
	# Sans `decoupe` : une carcasse l'est quand même, légère ou lourde (Auteur 12/12).
	for poids in (0.3, 900):
		assert carcasse.item_est_decoupable(
			{"_id": "item:loup", "sous_categorie": "carcasse", "poids": poids})
	# Le morceau est TERMINAL ; ce qui n'est pas une carcasse ne se découpe pas ici.
	assert not carcasse.item_est_decoupable(
		{"_id": "item:loup_tete_morceau", "sous_categorie": "carcasse", "tags": ["morceau"]})
	assert not carcasse.item_est_decoupable({"_id": "item:epee", "sous_categorie": "epee"})
	assert not carcasse.item_est_decoupable(None)
	assert not carcasse.item_est_decoupable({"decoupe": []})


def test_entrees_illisibles_ecartees_une_a_une_pas_toute_la_decoupe():
	# Fail-soft : une entrée fautive coûte une portion, jamais la mécanique entière.
	doc = {"decoupe": [
		{"item": "item:x_tete", "quantite": 1, "fraction": 0.5},
		{"item": "pas_un_item", "quantite": 1, "fraction": 0.5},   # préfixe absent
		{"item": "item:x_bras", "quantite": 0, "fraction": 0.5},   # quantité nulle
		{"item": "item:x_pied", "quantite": 1, "fraction": 0},     # fraction nulle
		{"item": "item:x_aile", "quantite": 1, "fraction": "oui"}, # illisible
		"pas un dict",
	]}
	entrees = carcasse.entrees_decoupe(doc)
	assert [e["item"] for e in entrees] == ["item:x_tete"]


# ── Découpe : conservation de la masse ──────────────────────────────────────────

def test_decoupe_rend_une_piece_par_exemplaire_et_conserve_le_poids():
	pieces = carcasse.decouper_ref({"item": "item:cerf", "poids": 200.0}, _cerf())
	assert [p["item"] for p in pieces] == [
		"item:cerf_tete", "item:cerf_corps",
		"item:cerf_patte", "item:cerf_patte", "item:cerf_patte", "item:cerf_patte",
		"item:cerf_queue",
	]
	# 12 % / 52 % / 4 × 7 % / 8 % de 200 kg.
	assert pieces[0]["poids"] == 24.0
	assert pieces[1]["poids"] == 104.0
	assert all(p["poids"] == 14.0 for p in pieces[2:6])
	assert round(sum(p["poids"] for p in pieces), 2) == 200.0


def test_le_reliquat_d_arrondi_va_sur_la_derniere_piece():
	# Un poids qui ne tombe pas juste : sans reliquat, la découpe créerait ou détruirait de
	# la matière — donc de la valeur, le prix d'une carcasse dérivant de son poids.
	for poids in (137.77, 100.01, 999.99, 12345.67):
		pieces = carcasse.decouper_ref({"item": "item:cerf", "poids": poids}, _cerf())
		assert round(sum(p["poids"] for p in pieces), 2) == round(poids, 2), poids


def test_carcasse_sans_decoupe_ou_sans_poids_ne_rend_rien():
	assert carcasse.decouper_ref({"item": "item:loup", "poids": 500}, {"_id": "item:loup"}) is None
	assert carcasse.decouper_ref({"item": "item:cerf", "poids": 0}, _cerf()) is None


# ── L'outil : une LAME, pas la hache du bûcheron ────────────────────────────────

def _docs(table):
	return lambda i: table.get(i)


def test_arme_tranchante_partagee_par_le_groupe_et_lue_dans_les_slots():
	table = {
		"item:Epee_courte": {"_id": "item:Epee_courte", "tags": ["cac", "tranchant"]},
		"item:Masse":       {"_id": "item:Masse", "tags": ["cac"]},
	}
	nu = {"inventaire": [], "slots": {}}
	masse = {"inventaire": ["item:Masse"], "slots": {}}
	# Une lame AU FOURREAU (équipée) compte : on ne dégaine pas pour dépecer.
	lame_en_main = {"inventaire": [], "slots": {"main_droite": "item:Epee_courte"}}

	assert not carcasse.a_arme_tranchante(masse, _docs(table))
	assert carcasse.a_arme_tranchante(lame_en_main, _docs(table))
	# Mise en commun : il suffit qu'UN membre de l'expédition porte la lame.
	assert carcasse.a_arme_tranchante(nu, _docs(table), [masse, lame_en_main])
	assert not carcasse.a_arme_tranchante(nu, _docs(table), [masse])


def test_le_tag_est_une_variable_de_monde():
	table = {"item:Serpe": {"_id": "item:Serpe", "tags": ["lame_rituelle"]}}
	porteur = {"inventaire": ["item:Serpe"], "slots": {}}
	assert not carcasse.a_arme_tranchante(porteur, _docs(table))
	avant = character_stats.CARCASSE_TRANCHANT_TAG
	try:
		character_stats.CARCASSE_TRANCHANT_TAG = "lame_rituelle"
		assert carcasse.a_arme_tranchante(porteur, _docs(table))
	finally:
		character_stats.CARCASSE_TRANCHANT_TAG = avant


# ── Dépeçage d'une portion au comptoir ──────────────────────────────────────────

def _tete_de_cerf(poids):
	"""Portion telle que générée : sa table `depecage` est BAKÉE sur le doc item."""
	return {
		"_id": "item:cerf_tete", "item": "item:cerf_tete", "type": "item",
		"categorie": "composant", "sous_categorie": "carcasse", "poids": poids,
		"source_espece": "espece:cerf", "partie": "tete",
		"depecage": [["crane", 1], ["crocs", 1], ["cuir_brut", 1], ["os", 1]],
	}


def test_une_portion_se_depece_sur_SA_table_sans_lire_d_espece():
	# ⚠️ Le cœur du dispositif : `espece:cerf_tete` n'existe pas. Sans la branche `depecage`
	# de `_matieres_entrantes`, la portion se vendrait au boucher sans rien lui apporter —
	# en silence, et sans que rien ne le signale.
	out = dict(_matieres_entrantes(_tete_de_cerf(character_stats.DEPECAGE_POIDS_REF),
								   {}, "boucherie"))
	assert out == {"crane": 1, "crocs": 1, "cuir_brut": 1, "os": 1}
	# Aucune matière de corps : une tête ne rend ni viande ni boyaux.
	assert "viande" not in out and "boyaux" not in out


def test_la_portion_suit_l_echelle_de_poids_comme_une_carcasse_entiere():
	out = dict(_matieres_entrantes(_tete_de_cerf(3 * character_stats.DEPECAGE_POIDS_REF),
								   {}, "boucherie"))
	assert out["crane"] == 3 and out["os"] == 3


def test_une_carcasse_entiere_passe_toujours_par_son_espece():
	# Le chemin historique n'est pas touché : sans champ `depecage`, on lit l'espèce.
	espece = {"_id": "espece:cerf", "tags": ["animal"]}
	attendu = dict(depecage_carcasse(espece, {}, character_stats.DEPECAGE_POIDS_REF))
	appels = []

	import utils.marche as marche
	get_doc_reel = marche.get_doc
	try:
		marche.get_doc = lambda i: (appels.append(i), espece if i == "espece:cerf" else None)[1]
		out = dict(_matieres_entrantes(
			{"_id": "item:cerf", "item": "item:cerf", "sous_categorie": "carcasse",
			 "poids": character_stats.DEPECAGE_POIDS_REF}, {}, "boucherie"))
	finally:
		marche.get_doc = get_doc_reel
	assert appels == ["espece:cerf"]
	assert out == attendu


# ── Création à la volée (`assurer_decoupe`) ─────────────────────────────────────

ESPECE_LOUP = {"_id": "espece:loup", "type": "espece", "nom": "Loup", "tags": ["animal", "ia_meute"],
			   "depecage": [["viande", 2], ["os", 1], ["crane", 1], ["cuir_brut", 1]]}
LOUP = {"_id": "item:loup", "type": "item", "nom": "Carcasse de Loup", "categorie": "composant",
		"sous_categorie": "carcasse", "rarete": "commun", "poids": [20, 40],
		"source_espece": "espece:loup"}


class _Base(dict):
	"""Base en mémoire : `get` / `save` comme get_doc / save_doc (None = échec d'écriture)."""
	def __init__(self, *docs, refuse=()):
		super().__init__({d["_id"]: dict(d) for d in docs})
		self.refuse, self.ecrits = set(refuse), []

	def save(self, doc):
		if doc["_id"] in self.refuse:
			return None
		self[doc["_id"]] = dict(doc)
		self.ecrits.append(doc["_id"])
		return doc


def test_carcasse_sans_decoupe_cree_ses_portions_au_premier_coup_de_lame():
	base = _Base(ESPECE_LOUP, LOUP)
	doc = carcasse.assurer_decoupe(base["item:loup"], base.get, base.save)
	ids = [e["item"] for e in doc["decoupe"]]
	assert ids and all(i.startswith("item:loup_") for i in ids)
	assert set(ids) <= set(base) and base["item:loup"]["decoupe"] == doc["decoupe"]
	tete = base["item:loup_tete"]
	assert tete["portion_de"] == "item:loup" and tete["sous_categorie"] == "carcasse"
	assert "ia_meute" not in tete["tags"]                      # tags de combat écartés
	pieces = carcasse.decouper_ref({"item": "item:loup", "poids": 33.33}, doc)
	assert round(sum(p["poids"] for p in pieces), 2) == 33.33
	# Rejouer n'écrit plus rien : le `decoupe` est là.
	base.ecrits.clear()
	assert carcasse.assurer_decoupe(base["item:loup"], base.get, base.save) == base["item:loup"]
	assert base.ecrits == []


def test_une_portion_se_coupe_en_au_moins_deux_morceaux_terminaux():
	base = _Base(ESPECE_LOUP, LOUP)
	carcasse.assurer_decoupe(base["item:loup"], base.get, base.save)
	tete = carcasse.assurer_decoupe(base["item:loup_tete"], base.get, base.save)
	[entree] = tete["decoupe"]
	assert entree["quantite"] == carcasse.MORCEAUX_MIN and entree["fraction"] == 1.0
	morceau = base[entree["item"]]
	assert entree["item"] == "item:loup_tete" + carcasse.SUFFIXE_MORCEAU
	assert morceau["portion_de"] == "item:loup_tete" and morceau["depecage"] == tete["depecage"]
	assert not carcasse.item_est_decoupable(morceau)
	assert carcasse.assurer_decoupe(morceau, base.get, base.save) is None


def test_nb_morceaux_deux_ou_trois_selon_le_poids_puis_la_taille_cible():
	cible = float(character_stats.CARCASSE_DECOUPE_POIDS_MIN)
	assert carcasse.nb_morceaux(0.05) == carcasse.MORCEAUX_MIN
	assert carcasse.nb_morceaux(cible / 2 - 0.01) == carcasse.MORCEAUX_MIN
	assert carcasse.nb_morceaux(cible / 2) == carcasse.MORCEAUX_MIN_LOURDE
	assert carcasse.nb_morceaux(cible + 0.01) == carcasse.MORCEAUX_MIN_LOURDE
	for pmax in (cible * 3, cible * 3 - 0.004, cible * 62.4):
		n = carcasse.nb_morceaux(pmax)
		assert n > carcasse.MORCEAUX_MIN_LOURDE and round(pmax / n, 2) < cible
		assert round(pmax / (n - 1), 2) >= cible                         # le plus petit possible


def test_carcasse_sans_anatomie_se_coupe_en_morceaux():
	esprit = {"_id": "espece:spectre", "type": "espece", "nom": "Spectre", "tags": ["esprit"]}
	ecto = {"_id": "item:spectre", "type": "item", "nom": "Ectoplasme", "sous_categorie": "carcasse",
			"poids": 3, "source_espece": "espece:spectre"}
	base = _Base(esprit, ecto)
	doc = carcasse.assurer_decoupe(base["item:spectre"], base.get, base.save)
	[entree] = doc["decoupe"]
	assert entree["item"] == "item:spectre_morceau"
	assert carcasse.est_morceau(base["item:spectre_morceau"])
	# Espèce inconnue : même repli.
	base = _Base({**LOUP, "_id": "item:inconnu", "source_espece": "espece:absente"})
	doc = carcasse.assurer_decoupe(base["item:inconnu"], base.get, base.save)
	assert [e["item"] for e in doc["decoupe"]] == ["item:inconnu_morceau"]


def test_un_doc_existant_n_est_jamais_retouche_et_un_id_pris_leve():
	base = _Base(ESPECE_LOUP, LOUP)
	carcasse.assurer_decoupe(dict(LOUP), base.get, base.save)
	retouche = dict(base["item:loup_tete"], nom="Tête retouchée")
	base = _Base(ESPECE_LOUP, LOUP, retouche)
	carcasse.assurer_decoupe(base["item:loup"], base.get, base.save)
	assert base["item:loup_tete"]["nom"] == "Tête retouchée"
	assert "item:loup_tete" not in base.ecrits
	# Un item AUTHORÉ occupe l'id d'une pièce : refus, jamais d'écrasement.
	base = _Base(ESPECE_LOUP, LOUP, {"_id": "item:loup_tete", "nom": "Autre chose"})
	try:
		carcasse.assurer_decoupe(base["item:loup"], base.get, base.save)
		assert False, "ValueError attendue"
	except ValueError:
		pass
	assert base["item:loup_tete"]["nom"] == "Autre chose"


def test_ecriture_de_piece_impossible_leve():
	base = _Base(ESPECE_LOUP, LOUP, refuse={"item:loup_tete"})
	try:
		carcasse.assurer_decoupe(base["item:loup"], base.get, base.save)
		assert False, "ValueError attendue"
	except ValueError:
		pass
