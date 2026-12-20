"""Sur-mesure avec la pièce de base APPORTÉE (`body.base`) : le client confie sa pièce au
lieu d'en faire fabriquer une neuve.

Contrats tenus ici :
- la pièce tient lieu de toute la recette — un trophée n'est pas redemandé — et elle est
  remise en entier sur le prix (restent façon, complexité, matières sur mesure) ;
- elle est retirée du sac au paiement, et son NOM PROPRE passe à la pièce livrée ;
- seul l'objet de base EXACT, ou une VARIANTE de lui (retouche), est admis, à la position
  désignée — jamais une autre pièce ;
- RETOUCHE : la pièce livrée est la variante « base + matières incorporées + nouvelles »,
  celle qu'une commande unique aurait donnée ; toutes les limites de fabrication portent sur
  cette pièce finale (plafond, quantité, familles), une matière déjà façonnée ne se remet pas,
  l'artisan n'a à savoir travailler que ce qu'il ajoute, et façon + complexité ne comptent que
  les matières ajoutées ;
- jamais de mise en attente avec une pièce confiée (sa position aura bougé à la relance) ;
- hors du sur-mesure, apporter sa pièce n'a pas de sens : 422.
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi import HTTPException  # noqa: E402

from routers import commande as rc  # noqa: E402
from utils import characters, commande as commande_util, fabrication, marche  # noqa: E402

# La nuit, le comptoir des boutiques est clos (utils/horaires.py) : ces endpoints se testent de jour.
pytestmark = pytest.mark.usefixtures("en_plein_jour")


MAISON = "grand_arsenal"   # une des `LIEU_CATEGORIES_FUSION` : elle fabrique sur mesure
TETE = "item:tete_de_test"

# La pièce exige un TROPHÉE : c'est le cas où apporter sa pièce change tout.
RECETTE = {
	"_id": "recette:apportee_casque", "type": "recette", "lieu_categorie": MAISON,
	"objet_final": "Casque_de_test", "quantite_produite": 1,
	"matieres_premieres": [{"item": TETE, "quantite": 1, "trophee": True},
						   {"item": "item:fer", "quantite": 2}],
}

_DB = {
	"item:Casque_de_test": {"_id": "item:Casque_de_test", "nom": "Casque cornu", "icon": "🐂",
							"categorie": "armure", "sous_categorie": "", "slots": ["tete"],
							"poids": 3.0, "bonus_pa": 2},
	TETE: {"_id": TETE, "nom": "Tête de test", "categorie": "composant",
		   "sous_categorie": "carcasse", "slots": [], "poids": 16.0},
	"item:fer": {"_id": "item:fer", "nom": "Lingot de fer", "categorie": "metal",
				 "sous_categorie": "fer", "slots": [], "poids": 3.0},
	"item:gemme": {"_id": "item:gemme", "nom": "Gemme", "categorie": "composant",
				   "sous_categorie": "gemme", "slots": [], "poids": 0.1,
				   "tags": ["fabrication_armure", "gemme"],
				   "fabrication": {"nom": "serti", "modificateurs": {"bonus_pv": 2}}},
	"item:perle": {"_id": "item:perle", "nom": "Perle", "categorie": "composant",
				   "sous_categorie": "gemme", "slots": [], "poids": 0.1,
				   "tags": ["fabrication_armure", "gemme"],
				   "fabrication": {"nom": "perlé", "modificateurs": {"bonus_pv": 1}}},
	"item:cuir": {"_id": "item:cuir", "nom": "Cuir tanné", "categorie": "composant",
				  "sous_categorie": "cuir", "slots": [], "poids": 1.0,
				  "tags": ["fabrication_armure", "cuir"],
				  "fabrication": {"nom": "doublé de cuir", "modificateurs": {"bonus_pv": 1}}},
	# Matière que l'Arsenal ne travaille pas (ni tag de famille de pièce, ni métier).
	"item:rune": {"_id": "item:rune", "nom": "Rune gravée", "categorie": "composant",
				  "sous_categorie": "rune", "slots": [], "poids": 0.1,
				  "fabrication": {"nom": "runique", "modificateurs": {"bonus_pv": 3}}},
}

LIEU = {"_id": "lieu:arsenal_de_test", "categorie": MAISON, "label": "L'Arsenal"}
_MONDE = dict(_DB, **{LIEU["_id"]: LIEU})
_ECRITS = {}


def _get(doc_id):
	return _ECRITS.get(doc_id) or _MONDE.get(doc_id)


def _save(doc):
	if doc.get("_id", "").startswith(("item:", "recette:")):
		_ECRITS[doc["_id"]] = doc
	return doc


@pytest.fixture
def atelier(monkeypatch):
	"""Même bordure que `test_commande_payload` : recette semée, base stubbée."""
	marche.reset_prix_cache()
	_ECRITS.clear()
	monkeypatch.setattr(marche, "_recettes_all", [RECETTE])
	monkeypatch.setattr(marche, "_matieres_fab_memo", ["item:gemme"])
	monkeypatch.setattr(rc, "get_doc", _get)
	monkeypatch.setattr(characters, "get_doc", _get)
	monkeypatch.setattr(marche, "get_doc", _get)
	monkeypatch.setattr(rc, "_inventory_payload", lambda c: {"inventaire": []})
	monkeypatch.setattr(rc, "_marchand_vendables", lambda *a, **k: [])
	monkeypatch.setattr(rc, "resolve_stock_vente", lambda *a, **k: [])
	monkeypatch.setattr(rc.recrutement, "porteurs_effectifs", lambda *a, **k: [])
	monkeypatch.setattr(rc, "find_docs", lambda *a, **k: [])
	monkeypatch.setattr(rc, "get_relation", lambda *a, **k: {"value": 50})
	monkeypatch.setattr(rc, "save_doc", _save)
	yield
	marche.reset_prix_cache()


def _joueur(*refs):
	return {"_id": "character:j", "lieu": LIEU["_id"], "or": 50, "commandes": [],
			"inventaire": list(refs)}


def _appel(monkeypatch, fn, character, body):
	monkeypatch.setattr(rc, "get_selected_character", lambda u: character)
	rep = fn({"_id": "user:j"}, body)
	return asyncio.run(rep) if asyncio.iscoroutine(rep) else rep


CASQUE_NOMME = {"item": "item:Casque_de_test", "poids": 3.0, "nom_perso": "Brise-Crâne"}
GEMME = {"item": "item:gemme", "poids": 0.1}
SUR_MESURE = {"item_id": "item:Casque_de_test", "matieres": [{"item": "item:gemme", "quantite": 1}]}


# ── Pur ─────────────────────────────────────────────────────────────────────────

def test_seul_l_objet_de_base_exact_est_un_exemplaire():
	porteur = _joueur("item:fer", CASQUE_NOMME, {"item": "item:Casque_de_test_ab12cd34"})
	assert commande_util.exemplaires_base([porteur], "item:Casque_de_test") == [
		{"porteur": "character:j", "index": 1, "nom_perso": "Brise-Crâne"}]


def test_une_position_qui_a_bouge_ne_designe_rien():
	porteur = _joueur("item:fer", CASQUE_NOMME)
	assert commande_util.exemplaire_base([porteur], "item:Casque_de_test",
										 {"porteur": "character:j", "index": 0}) is None
	assert commande_util.exemplaire_base([porteur], "item:Casque_de_test",
										 {"porteur": "character:j", "index": 9}) is None
	assert commande_util.exemplaire_base([porteur], "item:Casque_de_test",
										 {"porteur": "autre", "index": 1}) is None
	assert commande_util.exemplaire_base([porteur], "item:Casque_de_test",
										 {"porteur": "character:j", "index": "x"}) is None
	e = commande_util.exemplaire_base([porteur], "item:Casque_de_test",
									  {"porteur": "character:j", "index": 1})
	assert e["index"] == 1 and e["nom_perso"] == "Brise-Crâne" and e["porteur"] is porteur


def test_le_nom_propre_passe_a_la_piece_livree():
	cmd = commande_util.nouvelle_commande(LIEU, "item:X", {"total": 1}, now=1, nom_perso="Brise-Crâne")
	assert commande_util.ref_livree(cmd)["nom_perso"] == "Brise-Crâne"
	sans = commande_util.nouvelle_commande(LIEU, "item:X", {"total": 1}, now=1)
	assert "nom_perso" not in sans and "nom_perso" not in commande_util.ref_livree(sans)


# ── Endpoints ───────────────────────────────────────────────────────────────────

def test_sans_sa_piece_le_trophee_reste_exige(atelier, monkeypatch):
	rep = _appel(monkeypatch, rc.devis_commande, _joueur(GEMME), SUR_MESURE)
	assert TETE in [m["cle"] for m in rep["manquantes"]]
	assert rep["base_apportee"] is False


def test_la_piece_apportee_remplace_la_recette_et_se_remet_en_entier(atelier, monkeypatch):
	joueur = _joueur(CASQUE_NOMME, GEMME)
	body = dict(SUR_MESURE, base={"porteur": "character:j", "index": 0})
	rep = _appel(monkeypatch, rc.devis_commande, joueur, body)
	assert rep["manquantes"] == [] and rep["base_apportee"] is True
	d = rep["devis"]
	assert d["credit_matieres"] == d["prix_base"]                # la pièce entière est remise
	assert d["total"] == max(1, d["cout_fabrication"] + d["cout_matieres"] + d["supplement_complexite"])
	assert joueur["inventaire"] == [CASQUE_NOMME, GEMME]         # le devis n'écrit rien


def test_passer_prend_la_piece_et_garde_son_nom(atelier, monkeypatch):
	joueur = _joueur(CASQUE_NOMME, GEMME, "item:fer")
	_appel(monkeypatch, rc.passer_commande, joueur,
		   dict(SUR_MESURE, base={"porteur": "character:j", "index": 0}))
	assert joueur["inventaire"] == ["item:fer"]                  # pièce ET gemme prises, pas le fer
	cmd = joueur["commandes"][0]
	assert cmd["statut"] == commande_util.ETAT_PAYEE
	assert cmd["base_item"] == "item:Casque_de_test" and cmd["item"] != "item:Casque_de_test"
	ref = commande_util.ref_livree(cmd)
	assert ref["item"] == cmd["item"] and ref["nom_perso"] == "Brise-Crâne"


def test_une_matiere_manquante_refuse_au_lieu_de_mettre_en_attente(atelier, monkeypatch):
	joueur = _joueur(CASQUE_NOMME)                               # pas de gemme, ni en rayon
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, rc.passer_commande, joueur,
			   dict(SUR_MESURE, base={"porteur": "character:j", "index": 0}))
	assert e.value.status_code == 422 and "Gemme" in e.value.detail
	assert joueur["inventaire"] == [CASQUE_NOMME] and joueur["commandes"] == []


def test_apporter_sa_piece_hors_sur_mesure_est_refuse(atelier, monkeypatch):
	joueur = _joueur(CASQUE_NOMME)
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, rc.passer_commande, joueur,
			   {"item_id": "item:Casque_de_test", "base": {"porteur": "character:j", "index": 0}})
	assert e.value.status_code == 422
	assert joueur["inventaire"] == [CASQUE_NOMME]


def test_une_autre_piece_a_la_position_est_refusee(atelier, monkeypatch):
	joueur = _joueur(GEMME, CASQUE_NOMME)
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, rc.passer_commande, joueur,
			   dict(SUR_MESURE, base={"porteur": "character:j", "index": 0}))
	assert e.value.status_code == 422
	assert joueur["inventaire"] == [GEMME, CASQUE_NOMME]


def test_la_liste_des_matieres_offre_les_exemplaires(atelier, monkeypatch):
	joueur = _joueur(CASQUE_NOMME, "item:Casque_de_test")
	rep = _appel(monkeypatch, rc.matieres_sur_mesure, joueur, "item:Casque_de_test")
	assert rep["exemplaires"] == [
		{"porteur": "character:j", "index": 0, "nom": "Brise-Crâne", "chez": ""},
		{"porteur": "character:j", "index": 1, "nom": "Casque cornu", "chez": ""}]


# ── Retouche : une pièce déjà façonnée reçoit une matière de plus ───────────────

CASQUE = _DB["item:Casque_de_test"]
CUIR = {"item": "item:cuir", "poids": 1.0}
PERLE = {"item": "item:perle", "poids": 0.1}


def _variante(*matieres):
	"""Variante du casque déjà en base (comme après une première commande)."""
	doc = fabrication.variante_doc(CASQUE, [(_DB[m], 1) for m in matieres])
	_ECRITS[doc["_id"]] = doc
	return doc


def _retouche(*matieres):
	return {"item_id": "item:Casque_de_test", "base": {"porteur": "character:j", "index": 0},
			"matieres": [{"item": m, "quantite": 1} for m in matieres]}


def test_une_variante_du_base_est_un_exemplaire_avec_ses_matieres(atelier):
	v = _variante("item:gemme")
	porteur = _joueur({"item": v["_id"], "nom_perso": "Brise-Crâne"}, "item:fer")
	assert commande_util.exemplaires_base([porteur], "item:Casque_de_test", _get) == [
		{"porteur": "character:j", "index": 0, "nom_perso": "Brise-Crâne",
		 "variante": v["_id"], "matieres": [{"item": "item:gemme", "quantite": 1}]}]
	# Sans lecture de doc, rien ne prouve que c'est une variante de CE base : écartée.
	assert commande_util.exemplaires_base([porteur], "item:Casque_de_test") == []
	e = commande_util.exemplaire_base([porteur], "item:Casque_de_test",
									  {"porteur": "character:j", "index": 0}, _get)
	assert e["item_id"] == v["_id"] and e["incorporees"] == [{"item": "item:gemme", "quantite": 1}]


def test_une_variante_d_un_autre_base_n_est_pas_un_exemplaire(atelier):
	autre = dict(CASQUE, _id="item:Casque_de_test_bis")
	doc = fabrication.variante_doc(autre, [(_DB["item:gemme"], 1)])
	# Même préfixe d'id forcé : seul `fabrication.base_item` tranche.
	doc["_id"] = "item:Casque_de_test_" + doc["_id"].rsplit("_", 1)[1]
	_ECRITS[doc["_id"]] = doc
	assert commande_util.exemplaires_base([_joueur(doc["_id"])], "item:Casque_de_test", _get) == []


def test_la_retouche_livre_la_variante_d_une_commande_unique(atelier, monkeypatch):
	v = _variante("item:gemme")
	joueur = _joueur({"item": v["_id"], "nom_perso": "Brise-Crâne"}, CUIR, "item:fer")
	_appel(monkeypatch, rc.passer_commande, joueur, _retouche("item:cuir"))
	assert joueur["inventaire"] == ["item:fer"]                  # pièce ET cuir pris
	cmd = joueur["commandes"][0]
	attendu = fabrication.variante_id(CASQUE, [{"item": "item:gemme"}, {"item": "item:cuir"}])
	assert cmd["item"] == attendu and cmd["base_item"] == "item:Casque_de_test"
	assert cmd["matieres"] == fabrication.normaliser_matieres(["item:cuir", "item:gemme"])
	assert _ECRITS[attendu]["fabrication"]["base_item"] == "item:Casque_de_test"
	assert commande_util.ref_livree(cmd)["nom_perso"] == "Brise-Crâne"


def test_la_retouche_ne_facture_que_les_matieres_ajoutees(atelier, monkeypatch):
	v = _variante("item:gemme")
	joueur = _joueur({"item": v["_id"]}, CUIR)
	d = _appel(monkeypatch, rc.devis_commande, joueur, _retouche("item:cuir"))["devis"]
	neuve = commande_util.devis(d["prix_base"], 0, d["prix_base"], 1)
	assert d["credit_matieres"] == d["prix_base"]                # pièce remise en entier
	assert d["supplement_complexite"] == neuve["supplement_complexite"] == 0
	assert d["cout_fabrication"] == neuve["cout_fabrication"]


def test_une_matiere_deja_faconnee_ne_se_remet_pas(atelier, monkeypatch):
	v = _variante("item:gemme")
	joueur = _joueur({"item": v["_id"]}, GEMME)
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, rc.passer_commande, joueur, _retouche("item:gemme"))
	assert e.value.status_code == 422 and "déjà façonné" in e.value.detail
	assert joueur["inventaire"] == [{"item": v["_id"]}, GEMME] and joueur["commandes"] == []


def test_les_familles_comptent_les_matieres_incorporees(atelier, monkeypatch):
	v = _variante("item:gemme")
	joueur = _joueur({"item": v["_id"]}, PERLE)
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, rc.passer_commande, joueur, _retouche("item:perle"))
	assert e.value.status_code == 422 and "famille" in e.value.detail
	assert joueur["commandes"] == []


def test_le_plafond_porte_sur_la_piece_finale(atelier, monkeypatch):
	monkeypatch.setattr(rc.character_stats, "COMMANDE_MATIERES_MAX", 2)
	v = _variante("item:gemme", "item:cuir")
	joueur = _joueur({"item": v["_id"]}, {"item": "item:fer"})
	monkeypatch.setattr(marche, "_matieres_fab_memo", ["item:gemme", "item:cuir", "item:perle"])
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, rc.devis_commande, joueur, _retouche("item:perle"))
	assert e.value.status_code == 422 and "Pas plus de 2" in e.value.detail
	# Pleine, elle n'est même plus proposée à la retouche.
	rep = _appel(monkeypatch, rc.matieres_sur_mesure, joueur, "item:Casque_de_test")
	assert rep["exemplaires"] == []


def test_l_artisan_ne_doit_savoir_travailler_que_ce_qu_il_ajoute(atelier, monkeypatch):
	# La rune ne se commande pas ici…
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, rc.devis_commande, _joueur({"item": "item:rune"}),
			   {"item_id": "item:Casque_de_test", "matieres": [{"item": "item:rune", "quantite": 1}]})
	assert e.value.status_code == 422
	# … mais une pièce runique faite ailleurs se retouche, sa rune comprise.
	v = _variante("item:rune")
	joueur = _joueur({"item": v["_id"]}, CUIR)
	rep = _appel(monkeypatch, rc.devis_commande, joueur, _retouche("item:cuir"))
	assert rep["manquantes"] == [] and rep["base_apportee"] is True
	assert rep["apercu"]["_id"] == fabrication.variante_id(
		CASQUE, [{"item": "item:rune"}, {"item": "item:cuir"}])


def test_la_liste_des_matieres_offre_la_piece_a_retoucher(atelier, monkeypatch):
	v = _variante("item:gemme")
	joueur = _joueur({"item": v["_id"]})
	rep = _appel(monkeypatch, rc.matieres_sur_mesure, joueur, "item:Casque_de_test")
	assert rep["exemplaires"] == [{
		"porteur": "character:j", "index": 0, "nom": v["nom"], "chez": "",
		"incorporees": [{"item_id": "item:gemme", "nom": "Gemme", "metal": False,
						 "familles": [{"cle": "gemme", "libelle": fabrication.LIBELLES_FAMILLE["gemme"]}],
						 "creature": ""}]}]
