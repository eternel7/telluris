"""Boutiques et cycle jour / nuit (utils/horaires.py) : qui tient comptoir la nuit, dérogations par
tag, image de nuit, marqueurs de carte, flag de dialogue. Aucune base."""

import pytest

from utils import auberge, horaires, lint_dialogues, lieux, montures


def _boutique(categorie="boulangerie", **kw):
	return dict({"_id": "lieu:b", "categorie": categorie}, **kw)


# ─── Qui ferme la nuit ──────────────────────────────────────────────────────────────────

def test_une_boutique_ordinaire_ferme_la_nuit_seulement():
	b = _boutique()
	assert horaires.comptoir_clos(b, "nuit")
	assert not horaires.comptoir_clos(b, "jour")
	assert not horaires.comptoir_clos(b, None)
	assert not horaires.comptoir_clos(None, "nuit") and not horaires.comptoir_clos({}, "nuit")


@pytest.mark.parametrize("categorie", sorted(horaires.CATEGORIES_OUVERTES_NUIT))
def test_les_commerces_de_garde_restent_ouverts(categorie):
	assert not horaires.comptoir_clos(_boutique(categorie), "nuit")


def test_tavernes_et_etables_par_leur_capacite():
	"""Catégorie OU tag, comme les VRAIS prédicats de capacité."""
	for doc in (_boutique("auberge"), _boutique("boulangerie", tags=["taverne"]),
				_boutique("etable"), _boutique("tannerie", tags=["montures"])):
		assert auberge.lieu_est_taverne(doc) or montures.lieu_vend_montures(doc)
		assert horaires.ouvert_la_nuit(doc)


def test_derogations_par_tag():
	assert horaires.ouvert_la_nuit(_boutique(tags=[horaires.TAG_OUVERT]))
	assert not horaires.ouvert_la_nuit(_boutique("auberge", tags=[horaires.TAG_FERME]))
	# `ferme_nuit` l'emporte sur `ouvert_nuit`.
	assert not horaires.ouvert_la_nuit(_boutique(tags=[horaires.TAG_OUVERT, horaires.TAG_FERME]))


def test_le_refus_se_distingue_d_une_erreur():
	assert horaires.REFUS.startswith("🌙")


# ─── Image de nuit ──────────────────────────────────────────────────────────────────────

def test_vue_nuit():
	b = _boutique(image="jour.jpg", images=["jour.jpg", "jour2.jpg"],
				  images_nuit=["nuit1.jpg", "absente.jpg", "nuit1.jpg", "nuit2.jpg"])
	existe = lambda f: f != "absente.jpg"
	vue = horaires.vue_nuit(b, "nuit", existe)
	assert vue["images"] == ["nuit1.jpg", "nuit2.jpg"] and vue["image"] == "nuit1.jpg"
	assert b["images"] == ["jour.jpg", "jour2.jpg"]           # le doc n'est jamais muté
	assert horaires.vue_nuit(b, "jour", existe) is None
	assert horaires.vue_nuit(_boutique(image="jour.jpg"), "nuit", existe) is None
	assert horaires.vue_nuit(_boutique(images_nuit=["absente.jpg"]), "nuit", existe) is None


# ─── Carte et dialogue ──────────────────────────────────────────────────────────────────

def test_marqueur_d_une_boutique_qui_ferme_la_nuit(monkeypatch):
	from utils import transport
	monkeypatch.setattr(transport, "tient_boutique", lambda d: d.get("categorie") != "ville")
	docs = {"lieu:cite": {"_id": "lieu:cite", "categorie": "ville", "label": "Cité"},
			"lieu:four": {"_id": "lieu:four", "categorie": "boulangerie", "label": "Four"},
			"lieu:auberge": {"_id": "lieu:auberge", "categorie": "auberge", "label": "Auberge"}}
	conns = [{"_id": f"link:{d}", "nodes": [{"lieu": "lieu:cite", "pos": [i, 1]}, {"lieu": f"lieu:{d}"}]}
			 for i, d in enumerate(("four", "auberge"))]
	marques = lieux.passages_carte(conns, "lieu:cite", lambda c: False, docs.get)
	par_lien = {m["link_id"]: m for m in marques}
	assert par_lien["link:four"].get("ferme_nuit") is True
	assert "ferme_nuit" not in par_lien["link:auberge"]


def test_le_flag_de_dialogue_est_connu_du_linter():
	assert "boutique_fermee" in lint_dialogues.FLAGS_CONNUS
