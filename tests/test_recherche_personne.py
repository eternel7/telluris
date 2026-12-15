# tests/test_recherche_personne.py
# D'où vient une quête (« Donnée par Þórir — La Halte des Fumées, Reykjavík ») et « Je cherche
# quelqu'un… » (utils/recherche_personne.py, demande du 13/12/2026) : un PNJ répond selon la distance
# — même lieu, même cité (croquis de la cité), même pays (croquis du pays), au-delà « Connais pas ».

from utils import recherche_personne as R

PAYS = "lieu:islande"
CITE = "lieu:reykjavik"
HALTE = "lieu:la_halte_des_fumees"
HOF = "lieu:le_hof_des_sources"
TERTRE = "lieu:tertre_de_karr"
AUTRE_PAYS = "lieu:gaule"
LUTECIA = "lieu:lutecia"
THORIR = "pnj:thorir_de_la_lande"
Q_TERTRE = "quete:les_feux_du_tertre"


def _monde():
	return {
		PAYS: {"_id": PAYS, "label": "Islande", "categorie": "pays", "image": "islande.webp",
			   "dimensions": {"x": 80, "y": 50}},
		CITE: {"_id": CITE, "label": "Reykjavík", "categorie": "ville", "lieu_parent": PAYS,
			   "image": "reykjavik.webp", "dimensions": {"x": 88, "y": 48}},
		HALTE: {"_id": HALTE, "label": "La Halte des Fumées", "categorie": "auberge", "lieu_parent": CITE,
				"pnj": [{"character": THORIR, "nom": "Þórir"}]},
		HOF: {"_id": HOF, "label": "Le Hof des Sources", "lieu_parent": CITE},
		TERTRE: {"_id": TERTRE, "label": "Le tertre de Kárr", "categorie": "chemin", "lieu_parent": PAYS},
		AUTRE_PAYS: {"_id": AUTRE_PAYS, "label": "Gaule", "categorie": "pays"},
		LUTECIA: {"_id": LUTECIA, "label": "Lutecia", "categorie": "ville", "lieu_parent": AUTRE_PAYS},
		THORIR: {"_id": THORIR, "nom": "Þórir le berger",
				 "services": {"apport": {"offre": {"id": Q_TERTRE}}}},
	}


GRAPHE = {
	PAYS: [{"voisin": CITE, "porte": (31, 35)}, {"voisin": TERTRE, "porte": (28, 38)}],
	CITE: [{"voisin": PAYS, "porte": (40, 47)}, {"voisin": HALTE, "porte": (44, 31)},
		   {"voisin": HOF, "porte": (52, 30)}],
}


def _route(doc):
	return (doc.get("image"), "towns") if doc.get("image") else (None, None)


def _quete(**extra):
	return dict({"id": Q_TERTRE, "titre": "Les feux du tertre", "giver": HALTE}, **extra)


def _perso(lieu, position=None, quetes=None):
	return {"lieu": lieu, "position": position, "quetes_actives": quetes if quetes is not None else [_quete()]}


# ── Hiérarchie ───────────────────────────────────────────────────────────────────

def test_cite_et_pays_d_une_auberge():
	ch = R.chaine(HALTE, _monde().get)
	assert R.cite_de(ch) == CITE and R.pays_de(ch) == PAYS


def test_un_lieu_pose_sur_le_pays_est_sa_propre_cite():
	assert R.cite_de(R.chaine(TERTRE, _monde().get)) == TERTRE


def test_un_pays_n_a_pas_de_cite():
	assert R.cite_de(R.chaine(PAYS, _monde().get)) is None


def test_chaine_bornee_contre_un_cycle():
	m = {"lieu:a": {"_id": "lieu:a", "lieu_parent": "lieu:b"}, "lieu:b": {"_id": "lieu:b", "lieu_parent": "lieu:a"}}
	assert [d["_id"] for d in R.chaine("lieu:a", m.get)] == ["lieu:a", "lieu:b"]


# ── Origine ──────────────────────────────────────────────────────────────────────

def test_origine_relue_depuis_l_offre_ecrite():
	"""Snapshot d'avant (sans `donneur`) : le PNJ dont l'offre porte l'id ; son nom LOCAL d'entrée."""
	assert R.origine(_quete(), _monde().get) == {"nom": "Þórir", "lieu": "La Halte des Fumées", "cite": "Reykjavík"}


def test_origine_donneur_pose_a_l_acceptation():
	m = _monde()
	m[THORIR]["services"] = {}
	assert R.origine(_quete(donneur=THORIR), m.get)["nom"] == "Þórir"


def test_origine_sans_donneur_identifiable_dit_le_lieu():
	q = {"id": "quete:x", "giver": HOF}
	assert R.origine(q, _monde().get) == {"nom": None, "lieu": "Le Hof des Sources", "cite": "Reykjavík"}


def test_origine_la_cite_n_est_pas_repetee():
	assert R.origine({"id": "quete:x", "giver": CITE}, _monde().get)["cite"] is None


def test_origine_d_une_quete_d_influence():
	q = {"id": "quete:i", "giver": THORIR, "influence": {"lieu": HALTE}}
	assert R.origine(q, _monde().get)["nom"] == "Þórir"


def test_personnes_citees_sans_l_interlocuteur_ni_doublon():
	m = _monde()
	perso = _perso(CITE, quetes=[_quete(), _quete(id="quete:autre", donneur=THORIR), {"id": "quete:g", "giver": HOF}])
	assert [p["pnj"] for p in R.personnes_citees(perso, m.get)] == [THORIR]
	assert R.personnes_citees(perso, m.get, exclure=THORIR) == []


# ── Réponses ─────────────────────────────────────────────────────────────────────

def _personne():
	return R.personnes_citees(_perso(CITE), _monde().get)[0]


def _rep(lieu, position=None, presents=()):
	return R.repondre(_perso(lieu, position), "pnj:karli", _personne(), _monde().get, GRAPHE,
					  list(presents), _route)


def test_meme_lieu_present():
	assert _rep(HALTE, presents=[THORIR]) == {"texte": "« Þórir ? Juste là. »"}


def test_meme_lieu_absent_aucune_carte():
	rep = _rep(HALTE)
	assert "Revenez plus tard" in rep["texte"] and "croquis" not in rep


def test_meme_cite_direction_depuis_une_autre_porte_et_croquis_de_la_cite():
	"""Du Hof (porte 52,30) vers la Halte (porte 44,31) : à l'ouest, un peu plus loin ; croquis de la cité."""
	rep = _rep(HOF)
	assert rep["texte"] == "« Þórir ? Allez voir à la Halte des Fumées : c'est tout près, vers le sud-ouest. »"
	c = rep["croquis"]
	assert c["lieu_nom"] == "Reykjavík" and c["rayon"] == R.RAYON_CROQUIS
	# Approximatif mais honnête : la vraie porte reste dans le cercle.
	assert max(abs(c["position"]["x"] - 44), abs(c["position"]["y"] - 31)) <= 1 < R.RAYON_CROQUIS


def test_meme_cite_depuis_la_carte_de_la_cite_part_de_la_case_du_joueur():
	rep = _rep(CITE, position={"x": 85, "y": 31})
	assert "à l'autre bout de la ville, vers l'ouest" in rep["texte"]


def test_meme_pays_nomme_la_cite_puis_le_lieu():
	rep = _rep(TERTRE)
	assert rep["texte"] == ("« Þórir ? Allez voir à Reykjavík, à la Halte des Fumées : "
							"ce n'est pas loin d'ici, vers le nord-est. »")
	assert rep["croquis"]["lieu_nom"] == "Islande"


def test_au_dela_du_pays_connais_pas():
	assert _rep(LUTECIA) == {"texte": "« Þórir ? Connais pas. »"}


def test_croquis_stable_d_une_demande_a_l_autre():
	assert _rep(HOF)["croquis"] == _rep(HOF)["croquis"]


def test_sans_image_pas_de_croquis_mais_une_reponse():
	m = _monde()
	del m[CITE]["image"]
	rep = R.repondre(_perso(HOF), "pnj:karli", _personne(), m.get, GRAPHE, [], _route)
	assert "Halte des Fumées" in rep["texte"] and "croquis" not in rep


def test_a_lieu_contracte_l_article():
	assert [R.a_lieu(n) for n in ("Le Coq", "Les Halles", "La Halte", "L'Athanor", "Reykjavík")] == [
		"au Coq", "aux Halles", "à la Halte", "à l'Athanor", "à Reykjavík"]


# ── Nœuds synthétiques ───────────────────────────────────────────────────────────

def test_choix_insere_avant_celui_qui_clot_et_une_seule_fois():
	noeud = {"id": "accueil", "choix": [{"id": "a"}, {"id": "bye", "ferme": True}]}
	R.ajouter_choix(noeud)
	R.ajouter_choix(noeud)
	assert [c["id"] for c in noeud["choix"]] == ["a", R.CHOIX_RECHERCHE, "bye"]


def test_noeud_liste_un_choix_par_personne_et_un_retour():
	n = R.noeud_liste([_personne()])
	assert n["choix"][0]["recherche"] == {"personne": THORIR}
	assert n["choix"][-1]["recherche"] == {"retour": True}


# ── Router : le donneur est posé à l'acceptation ─────────────────────────────────

def test_router_pose_le_donneur_sur_les_seules_quetes_neuves(monkeypatch):
	from routers import pnj as rp
	sauves = []
	monkeypatch.setattr(rp, "save_doc", lambda d: sauves.append(d) or d)
	monkeypatch.setattr(rp.quetes, "fiche_details", lambda c, *a, **k: (["resync"], []))
	perso = {"quetes_actives": [{"id": "quete:ancienne"}, {"id": "quete:neuve"}]}
	reponse = {"fiche_actives": []}
	rp._noter_donneur(perso, {"_id": THORIR}, {"quete:ancienne"}, reponse)
	assert [q.get("donneur") for q in perso["quetes_actives"]] == [None, THORIR]
	assert sauves == [perso] and reponse["fiche_actives"] == ["resync"]


def test_router_rien_de_neuf_rien_de_sauve(monkeypatch):
	from routers import pnj as rp
	sauves = []
	monkeypatch.setattr(rp, "save_doc", lambda d: sauves.append(d) or d)
	perso = {"quetes_actives": [{"id": "quete:ancienne"}]}
	rp._noter_donneur(perso, {"_id": THORIR}, {"quete:ancienne"}, {})
	assert sauves == [] and "donneur" not in perso["quetes_actives"][0]


# ── Qui renseigne : seul un PNJ qui sait indiquer un lieu (Auteur, 15/12/2026) ─────

def test_seul_un_pnj_a_service_direction_peut_indiquer():
	assert R.peut_indiquer({"services": {"direction": {"noeuds": {}}}})
	assert not R.peut_indiquer({"services": {"transport": {}}})
	assert not R.peut_indiquer(None)


def test_router_pas_de_recherche_chez_qui_n_indique_pas_de_lieu(monkeypatch):
	from routers import pnj as rp
	monkeypatch.setattr(rp.recherche_personne, "personnes_citees", lambda *a, **k: [{"pnj": THORIR}])
	muet, guide = {"id": "accueil", "choix": []}, {"id": "accueil", "choix": []}
	rp._ajouter_recherche({}, {"_id": "pnj:muet"}, muet, "accueil")
	rp._ajouter_recherche({}, {"_id": "pnj:guide", "services": {"direction": {"noeuds": {}}}}, guide, "accueil")
	assert muet["choix"] == [] and guide["choix"][0]["id"] == R.CHOIX_RECHERCHE
