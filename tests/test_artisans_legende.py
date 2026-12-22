# tests/test_artisans_legende.py
# ARTISANS DE LÉGENDE (utils/artisans_legende.py + routers/commande.py) :
# - comptoir fermé avant l'épreuve ; le catalogue est ce que le groupe PORTE de ses familles, sans recette ;
# - la pièce apportée ET l'offrande sont obligatoires ; l'offrande est une matière / dépouille au moins aussi rare
#   que la pièce PORTÉE, consommée, sans effet sur l'objet, et jamais comptée aussi comme matière ;
# - le lieu n'est jamais sauvé (copie de travail) ; mêmes limites de matières que partout ;
# - 🔎 mode `legendes` : la rumeur écrite du niveau obtenu, bornée au pays.

import copy

import pytest
from fastapi import HTTPException

from routers import commande as rc
from models import character_stats
from tests.test_commande_piece_apportee import _appel
from tests.test_renseignement_endpoints import _appel as _chercher, _perso, gen_renseignement, monde  # noqa: F401
from utils import artisans_legende as al, characters, commande as commande_util, marche

pytestmark = pytest.mark.usefixtures("en_plein_jour")

EPREUVE = "quete:epreuve_de_test"
RUMEURS = {"rumeur": "Deux frères, au nord.", "region": "Près du lac.", "exact": "Sous les orgues de pierre."}
FORGE = {"_id": "lieu:forge_de_test", "type": "lieu", "label": "La Forge", "categorie": "grotte",
		 "tags": ["sur_mesure"],
		 "artisan_legende": {"familles": ["arme", "armure_metal"], "quete": EPREUVE, "metier": "grand_arsenal",
							 "reserve": ["item:acier"], "sujet": "Les deux frères", "rumeurs": RUMEURS}}


def _matiere(iid, rarete, **champs):
	return {"_id": iid, "nom": iid, "categorie": "composant", "sous_categorie": "gemme", "slots": [], "poids": 0.1,
			"rarete": rarete, "tags": ["fabrication_arme", "fabrication_armure"],
			"fabrication": {"nom": "serti", "modificateurs": {"bonus_pv": 2}}, **champs}


DOCS = {d["_id"]: d for d in [
	FORGE,
	{"_id": "item:fouet", "nom": "Fouet de Mégère", "categorie": "arme", "sous_categorie": "fouet", "slots": ["main_droite"],
	 "poids": 1.0, "degats": "2D6", "rarete": "tres_rare"},
	{"_id": "item:dague", "nom": "Dague", "categorie": "arme", "slots": ["main_droite"], "poids": 1.0, "rarete": "commun"},
	{"_id": "item:cotte", "nom": "Cotte", "categorie": "armure", "tags": ["armure_metal"], "slots": ["torse"],
	 "poids": 9.0, "rarete": "commun"},
	{"_id": "item:cape", "nom": "Cape", "categorie": "armure", "tags": ["armure_tissu"], "slots": ["dos"],
	 "poids": 1.0, "rarete": "commun"},
	_matiere("item:gemme", "commun"),
	_matiere("item:perle_noire", "tres_rare"),
	{"_id": "item:depouille", "nom": "Dépouille", "categorie": "composant", "sous_categorie": "carcasse", "slots": [],
	 "poids": 5.0, "rarete": "tres_rare"},
	{"_id": "item:acier", "nom": "Acier", "categorie": "metal", "sous_categorie": "acier", "slots": [], "poids": 3.0,
	 "tags": ["fabrication_arme"], "fabrication": {"nom": "d'acier", "modificateurs": {"bonus_pa": 1}}},
]}


@pytest.fixture
def forge(monkeypatch):
	marche.reset_prix_cache()
	ecrits = {}

	def _get(i):
		d = ecrits.get(i) or DOCS.get(i)
		return copy.deepcopy(d) if d else None

	def _save(doc):
		ecrits[doc.get("_id")] = doc
		return doc
	monkeypatch.setattr(marche, "_recettes_all", [])          # AUCUNE recette : c'est tout le sujet
	monkeypatch.setattr(marche, "_matieres_fab_memo", ["item:gemme", "item:acier", "item:perle_noire"])
	for mod in (rc, characters, marche):
		monkeypatch.setattr(mod, "get_doc", _get)
	monkeypatch.setattr(rc, "_inventory_payload", lambda c: {"inventaire": []})
	monkeypatch.setattr(rc.recrutement, "porteurs_effectifs", lambda *a, **k: [])
	monkeypatch.setattr(rc, "find_docs", lambda *a, **k: [])
	monkeypatch.setattr(rc, "get_relation", lambda *a, **k: {"value": 50})
	monkeypatch.setattr(rc, "save_doc", _save)
	yield ecrits
	marche.reset_prix_cache()


def _joueur(*refs, epreuve=True):
	return {"_id": "character:j", "lieu": FORGE["_id"], "or": 50000, "commandes": [], "inventaire": list(refs),
			"quetes_terminees": [{"id": EPREUVE, "echec": False}] if epreuve else []}


def _body(offrande=None, matiere="item:gemme"):
	b = {"item_id": "item:fouet", "matieres": [{"item": matiere, "quantite": 1}],
		 "base": {"porteur": "character:j", "index": 0}}
	if offrande:
		b["offrande"] = {"porteur": "character:j", "index": offrande[0], "item_id": offrande[1]}
	return b


def _refus(monkeypatch, fn, joueur, body, code=422):
	avant = copy.deepcopy(joueur)
	with pytest.raises(HTTPException) as e:
		_appel(monkeypatch, fn, joueur, body)
	assert e.value.status_code == code
	assert joueur == avant                                     # rien pris, rien débité
	return e.value.detail


# ── Pur ─────────────────────────────────────────────────────────────────────────

def test_le_catalogue_est_ce_que_le_groupe_porte_de_ses_familles():
	porteurs = [_joueur("item:fouet", "item:cape", "item:gemme"), {"_id": "aventurier:a", "inventaire": ["item:cotte"]}]
	assert al.catalogue(FORGE, porteurs, DOCS.get) == ["item:cotte", "item:fouet"]
	assert al.catalogue({"_id": "lieu:x"}, porteurs, DOCS.get) == []


def test_l_offrande_vaut_au_moins_la_piece():
	fouet, dague = DOCS["item:fouet"], DOCS["item:dague"]
	assert al.offrande_admise(DOCS["item:depouille"], fouet)
	assert al.offrande_admise(DOCS["item:depouille"], dague)
	assert not al.offrande_admise(DOCS["item:gemme"], fouet)
	assert not al.offrande_admise(fouet, dague)                # une arme n'est ni matière ni dépouille
	assert not al.offrande_admise(None, dague)


def test_la_vue_d_atelier_est_une_copie():
	avant = copy.deepcopy(FORGE)
	vue = al.vue_atelier(FORGE)
	vue["stock_vente"][0]["qty"] = 0
	vue["tags"].append("x")
	assert FORGE == avant and vue["categorie"] == "grand_arsenal"


# ── Comptoir ────────────────────────────────────────────────────────────────────

def test_ferme_avant_l_epreuve(forge, monkeypatch):
	_refus(monkeypatch, rc.devis_commande, _joueur("item:fouet", "item:gemme", epreuve=False), _body(), 403)


def test_un_objet_sans_recette_est_repris(forge, monkeypatch):
	joueur = _joueur("item:fouet", "item:gemme", "item:depouille", "item:dague")
	rep = _appel(monkeypatch, rc.passer_commande, joueur, _body((2, "item:depouille")))
	assert joueur["inventaire"] == ["item:dague"]              # pièce, matière ET offrande
	cmd = joueur["commandes"][0]
	assert cmd["base_item"] == "item:fouet" and cmd["item"] != "item:fouet"
	assert forge[cmd["item"]]["fabrication"]["base_item"] == "item:fouet"
	assert FORGE["_id"] not in forge                           # le lieu n'est jamais écrit
	assert "achetables" not in rep and "vendables" not in rep


def test_l_offrande_ne_change_pas_la_piece(forge, monkeypatch):
	a, b = _joueur("item:fouet", "item:gemme", "item:depouille"), _joueur("item:fouet", "item:gemme", "item:perle_noire")
	_appel(monkeypatch, rc.passer_commande, a, _body((2, "item:depouille")))
	_appel(monkeypatch, rc.passer_commande, b, _body((2, "item:perle_noire")))
	assert a["commandes"][0]["item"] == b["commandes"][0]["item"]


def test_le_devis_annonce_l_offrande_et_passer_la_reclame(forge, monkeypatch):
	joueur = _joueur("item:fouet", "item:gemme")
	assert _appel(monkeypatch, rc.devis_commande, joueur, _body())["offrande_due"] is True
	assert "offrande" in _refus(monkeypatch, rc.passer_commande, joueur, _body())


def test_offrande_trop_commune_ou_deplacee(forge, monkeypatch):
	joueur = _joueur("item:fouet", "item:gemme", "item:gemme")
	assert "aussi rare" in _refus(monkeypatch, rc.passer_commande, joueur, _body((2, "item:gemme")))
	_refus(monkeypatch, rc.passer_commande, joueur, _body((2, "item:depouille")))


def test_la_meme_matiere_n_est_pas_offerte_et_faconnee(forge, monkeypatch):
	joueur = _joueur("item:fouet", "item:perle_noire")
	_refus(monkeypatch, rc.passer_commande, joueur, _body((1, "item:perle_noire"), "item:perle_noire"))


def test_rien_de_neuf_sans_piece_confiee(forge, monkeypatch):
	body = _body()
	del body["base"]
	_refus(monkeypatch, rc.devis_commande, _joueur("item:fouet", "item:gemme"), body)
	_refus(monkeypatch, rc.passer_commande, _joueur("item:fouet"), {"item_id": "item:fouet"})


def test_sa_reserve_fournit_le_reste_non(forge, monkeypatch):
	joueur = _joueur("item:fouet", "item:depouille")
	rep = _appel(monkeypatch, rc.devis_commande, joueur, _body((1, "item:depouille"), "item:acier"))
	assert rep["manquantes"] == [] and rep["offrande_due"] is False
	rep = _appel(monkeypatch, rc.devis_commande, joueur, _body((1, "item:depouille"), "item:gemme"))
	assert [m["cle"] for m in rep["manquantes"]] == ["item:gemme"]


def test_les_matieres_listent_les_offrandes_et_le_rang_des_pieces(forge, monkeypatch):
	rep = _appel(monkeypatch, rc.matieres_sur_mesure, _joueur("item:fouet", "item:gemme", "item:depouille"), "item:fouet")
	assert [o["item_id"] for o in rep["offrandes"]] == ["item:gemme", "item:depouille"]
	assert rep["exemplaires"][0]["rang"] == al.rang(DOCS["item:fouet"])


def test_comptoir_liste_la_piece_portee(forge, monkeypatch):
	monkeypatch.setattr(rc, "get_selected_character", lambda u: _joueur("item:fouet", "item:cape"))
	rep = rc.comptoir_commande({"_id": "user:j"})
	assert [c["item_id"] for c in rep["catalogue"]] == ["item:fouet"] and rep["sur_mesure"]


# ── 🔎 ──────────────────────────────────────────────────────────────────────────

def _planter(monde, parent="lieu:france"):  # noqa: F811
	monde["docs"][FORGE["_id"]] = dict(FORGE, lieu_parent=parent)
	monde["docs"]["link:forge"] = {"_id": "link:forge", "type": "connection", "nodes": [
		{"lieu": "lieu:france", "pos": [9, 9]}, {"lieu": FORGE["_id"], "pos": [0, 0]}]}
	# `find_docs` de la fixture ne connaît que l'égalité : sélecteur Mango `$exists` rejoué ici.
	brut = monde["rr"].find_docs
	monde["rr"].find_docs = lambda sel, fields=None: (
		[d for d in monde["docs"].values() if d.get("type") == "lieu" and al.CHAMP in d]
		if al.CHAMP in (sel or {}) else brut(sel, fields))


def test_le_sujet_est_propose_dans_son_pays_seulement(monde):  # noqa: F811
	_planter(monde)
	cibles = _chercher(monde, _perso("guerrier"), monde["rr"].offre)["methodes"][0]["cibles"]
	assert cibles["legendes"] == [{"id": FORGE["_id"], "nom": "Les deux frères", "bloque": None}]
	monde["docs"]["lieu:ailleurs"] = {"_id": "lieu:ailleurs", "type": "lieu", "categorie": "pays", "label": "Ailleurs"}
	monde["docs"][FORGE["_id"]]["lieu_parent"] = "lieu:ailleurs"
	cibles = _chercher(monde, _perso("guerrier"), monde["rr"].offre)["methodes"][0]["cibles"]
	assert cibles["legendes"] == []
	with pytest.raises(HTTPException) as e:
		_chercher(monde, _perso("guerrier"), monde["rr"].chercher,
				  {"methode": "veterans", "mode": "legendes", "cible": FORGE["_id"]})
	assert e.value.status_code == 404


@pytest.mark.parametrize("jet, niveau", [(1, "exact"), (100, "rumeur")])
def test_la_reponse_est_la_rumeur_ecrite_du_niveau_obtenu(monde, jet, niveau):  # noqa: F811
	_planter(monde)
	perso = _perso("guerrier")
	rep = _chercher(monde, perso, monde["rr"].chercher,
					{"methode": "veterans", "mode": "legendes", "cible": FORGE["_id"]}, jets=(jet,))
	texte = rep["resultat"]["texte"] if "resultat" in rep else str(rep)
	dites = [n for n, t in RUMEURS.items() if t in texte]
	assert dites == [niveau], texte
	assert "La Forge" not in texte                              # jamais le nom du lieu, ni une distance


def test_la_guilde_en_parle_aussi(monde):  # noqa: F811
	"""Les deux interlocuteurs de guilde proposent le sujet du pays et répondent par la rumeur écrite."""
	_planter(monde)
	rr = monde["rr"]
	monde["docs"]["lieu:reception"] = {"_id": "lieu:reception", "type": "lieu", "label": "La Halle", "lieu_parent":
									   "lieu:cite", "categorie": "guilde_aventurier"}
	monde["docs"]["link:halle"] = {"_id": "link:halle", "type": "connection", "nodes": [
		{"lieu": "lieu:cite", "pos": [7, 7]}, {"lieu": "lieu:reception", "pos": [0, 0]}]}
	index = {d["_id"]: d for d in monde["docs"].values() if d.get("type") == "lieu"}
	ctx = {"lieu": index["lieu:reception"], "index": index, "complet": True}
	sujets = rr._sujets_coin(ctx, {"pays": "lieu:france", "rang_joueur": "F"}, {"donjons": []})
	assert sujets["legendes"] == [FORGE["_id"]]
	assert rr._nom_sujet(FORGE["_id"], {"donjons": []}, index) == "Les deux frères"
	methodes = {m["id"]: m for m in gen_renseignement.METHODES}
	assert all("legendes" in methodes[m]["modes"] for m in ("recrues", "receptionniste", "veterans"))


def test_aucune_commande_ne_se_glisse_dans_la_table_des_capacites():
	"""Le lieu a le tag `sur_mesure`, jamais une catégorie de grande maison : il n'est pas un magasin du marché."""
	assert commande_util.lieu_fabrique_sur_mesure(FORGE)
	assert FORGE["categorie"] not in character_stats.LIEU_CATEGORIES_FUSION


# ── Bijoux et épreuve à deux issues (lot 2, les fils d'Ivaldi) ──────────────────────────────

def test_un_bijou_se_reconnait_a_son_emplacement_jamais_une_piece_d_armure():
	bloc = {"familles": ["bijou"]}
	anneau = {"_id": "item:anneau", "categorie": "armure", "slots": ["anneau_1"], "tags": []}
	gorgerin = {"_id": "item:gorgerin", "categorie": "armure", "slots": ["cou"], "tags": ["armure_tissu"]}
	assert al.travaille(bloc, anneau)
	assert not al.travaille(bloc, gorgerin) and al.travaille({"familles": ["armure_tissu"]}, gorgerin)
	assert not al.travaille({"familles": ["arme", "armure_metal"]}, anneau)


@pytest.mark.parametrize("reussie,attendu", [("quete:a", True), ("quete:b", True), ("quete:c", False), (None, False)])
def test_une_epreuve_a_deux_issues_s_ouvre_par_l_une_ou_l_autre(reussie, attendu):
	lieu = {"artisan_legende": {"familles": ["arme"], "quete": ["quete:a", "quete:b"]}}
	assert list(al.epreuves(lieu)) == ["quete:a", "quete:b"]
	perso = {"quetes_terminees": [{"id": reussie, "echec": False}] if reussie else []}
	assert bool(al.ouvert(perso, lieu)) is attendu
