"""Boutiques et cycle jour / nuit (utils/horaires.py) : qui tient comptoir la nuit, dérogations par
tag, image de nuit, marqueurs de carte, flag de dialogue. Aucune base."""

import pytest

from utils import auberge, horaires, lint_dialogues, lieux, montures, pnj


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
	assert horaires.FLAG_DIALOGUE in lint_dialogues.FLAGS_CONNUS


# ─── Dialogue « à la porte » ────────────────────────────────────────────────────────────

def _pnj_marchand(**noeuds_extra):
	noeuds = {
		"debut": {"texte": "Bonjour.", "choix": [
			{"id": "acheter", "label": "Acheter",
			 "action": {"service": "vente", "op": "acheter", "item": "item:pain"}},
			{"id": "vendre", "label": "Vendre", "action": {"service": "rachat", "op": "vendre"}},
			{"id": "course", "label": "Une course ?", "condition": {"transport_offert": True},
			 "action": {"service": "transport", "op": "accepter"}},
			{"id": "bye", "label": "Au revoir", "next": "fin"},
		]},
	}
	noeuds.update(noeuds_extra)
	return {"_id": "pnj:m", "dialogue": {"noeud_depart": "debut", "noeuds": noeuds}}


def _ids_visibles(pnj_doc, flags):
	ctx = pnj.contexte_dialogue({}, pnj_doc, lambda _l: 0, flags)
	return [c["id"] for c in pnj.noeud_client(pnj_doc, "debut", ctx)["choix"]]


def test_la_nuit_le_commerce_disparait_mais_le_reste_du_dialogue_demeure():
	doc = _pnj_marchand()
	jour = {"transport_offert": True}
	nuit = dict(jour, boutique_fermee=True)
	assert _ids_visibles(doc, jour) == ["acheter", "vendre", "course", "bye"]
	# La course reste proposée la nuit (choix de l'Auteur) : seul le commerce s'efface.
	assert _ids_visibles(doc, nuit) == ["course", "bye"]


def test_choix_clos_seulement_le_commerce_et_seulement_boutique_fermee():
	vente = {"action": {"service": "vente"}}
	rachat = {"action": {"service": "rachat"}}
	transport = {"action": {"service": "transport"}}
	nuit = {horaires.FLAG_DIALOGUE: True}
	assert horaires.choix_clos(vente, nuit) and horaires.choix_clos(rachat, nuit)
	assert not horaires.choix_clos(transport, nuit) and not horaires.choix_clos({}, nuit)
	assert not horaires.choix_clos(vente, {}) and not horaires.choix_clos(vente, None)


def test_choix_valide_rend_le_choix_de_commerce_pour_que_le_router_refuse_en_clair():
	# `choix_valide` ne masque pas : le router renvoie le refus 🌙 (403) plutôt qu'un 422 muet.
	doc = _pnj_marchand()
	ctx = pnj.contexte_dialogue({}, doc, lambda _l: 0, {"boutique_fermee": True})
	choix = pnj.choix_valide(doc, "debut", "acheter", ctx)
	assert choix and horaires.choix_clos(choix, ctx["flags"])


def test_replique_generique_a_la_porte_sauf_dialogue_ecrit_pour_la_nuit():
	nuit = {horaires.FLAG_DIALOGUE: True}
	doc = _pnj_marchand()
	assert horaires.replique_porte("Bonjour.", nuit, doc) == horaires.REPLIQUE_PORTE + "\n\nBonjour."
	assert horaires.replique_porte("", nuit, doc) == horaires.REPLIQUE_PORTE
	assert horaires.replique_porte("Bonjour.", {}, doc) == "Bonjour."
	ecrit = _pnj_marchand(porte={"texte": "Qui frappe ?", "choix": []})
	ecrit["dialogue"]["noeuds"]["debut"]["choix"].append(
		{"id": "nuit", "label": "…", "condition": {"boutique_fermee": True}, "next": "porte"})
	assert horaires.ecrit_pour_la_nuit(ecrit) and not horaires.ecrit_pour_la_nuit(doc)
	assert horaires.replique_porte("Bonjour.", nuit, ecrit) == "Bonjour."


# ─── Négociants et service `vente` hors boutique (Auteur, 18/12/2026) ───────────────────

def test_le_negociant_reste_ouvert_la_nuit():
	"""On revend toujours son butin : le négociant est un commerce de garde."""
	neg = _boutique("negociant")
	assert horaires.ouvert_la_nuit(neg) and not horaires.comptoir_clos(neg, "nuit")
	assert not horaires.ferme_la_nuit(neg)
	assert horaires.comptoir_clos(_boutique("negociant", tags=[horaires.TAG_FERME]), "nuit")


def test_vente_close_ferme_vente_et_rachat():
	vente = {"action": {"service": "vente"}}
	rachat = {"action": {"service": "rachat"}}
	transport = {"action": {"service": "transport"}}
	close = {horaires.FLAG_VENTE_CLOSE: True}
	assert horaires.choix_clos(vente, close) and horaires.choix_clos(rachat, close)
	assert not horaires.choix_clos(transport, close) and not horaires.choix_clos({}, close)
	assert horaires.FLAG_VENTE_CLOSE in lint_dialogues.FLAGS_CONNUS


def test_vente_d_un_marche_suit_le_comptoir_du_lieu():
	"""Le marché du Dôme n'est pas une boutique (aucun « judas ») mais son comptoir ferme la nuit ;
	un lieu de garde ou tagué `ouvert_nuit` garde sa vente."""
	marche_ = _boutique("marche")
	assert not horaires.ferme_la_nuit(marche_)
	assert horaires.comptoir_clos(marche_, "nuit") and not horaires.comptoir_clos(marche_, "jour")
	assert not horaires.comptoir_clos(_boutique("marche", tags=[horaires.TAG_OUVERT]), "nuit")


def test_la_nuit_le_commerce_disparait_hors_boutique_sans_replique_a_la_porte():
	doc = _pnj_marchand()
	close = {horaires.FLAG_VENTE_CLOSE: True}
	ids = _ids_visibles(doc, close)
	assert "acheter" not in ids and "vendre" not in ids and "bye" in ids
	assert horaires.replique_porte("Bonjour.", close, doc) == "Bonjour."
