"""Effets des fêtes sur le monde : routes plus sûres, auberges pleines, étals étrangers,
souvenirs (utils/calendrier.py, utils/marche.py, utils/auberge.py, utils/quetes.py)."""

import pytest

from models import character_stats
from utils import auberge, calendrier, marche, quetes

JOUR = 2 * 3600
LENDIT = {"_id": "event:lutecia_lendit", "type": "event", "nom": "Foire du Lendit",
		  "categorie": "foire", "cite": "lieu:lutecia", "lieux": ["lieu:lendit_plaine"],
		  "debut": {"mois": 6, "jour": 11}, "duree_jours": 14, "recurrence": {"annees": 1},
		  "quetes": ["quete:curiosite_lendit"], "souvenir": "item:souvenir_lendit",
		  "carnet": "Vous avez couru la foire du Lendit."}
PORTAIL = dict(LENDIT, _id="event:lutecia_portail", categorie="commemoration", lieux=[],
			   debut={"mois": 1, "jour": 1}, duree_jours=1, quetes=[], souvenir=None)


def instant(mois, jour, annee=3):
	return ((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * JOUR + 60


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)
	monkeypatch.setattr(character_stats, "EVENT_ROUTES_FACTEUR", 0.7)
	monkeypatch.setattr(character_stats, "EVENT_ROUTES_PAS", 2)
	monkeypatch.setattr(character_stats, "EVENT_AUBERGE_FACTEUR", 1.5)
	marche.reset_prix_cache()
	yield
	marche.reset_prix_cache()


# ─── Routes plus sûres ──────────────────────────────────────────────────────────────────
# Réseau : lutecia — chemin_a — chemin_b — chemin_c ; france (pays) relié à tout.
DOCS = {
	"lieu:france": {"_id": "lieu:france", "categorie": "pays"},
	"lieu:lutecia": {"_id": "lieu:lutecia", "categorie": "ville", "lieu_parent": "lieu:france"},
	"lieu:faubourg": {"_id": "lieu:faubourg", "lieu_parent": "lieu:lutecia"},
	"lieu:chemin_a": {"_id": "lieu:chemin_a", "categorie": "chemin", "lieu_parent": "lieu:france"},
	"lieu:chemin_b": {"_id": "lieu:chemin_b", "categorie": "chemin", "lieu_parent": "lieu:france"},
	"lieu:chemin_c": {"_id": "lieu:chemin_c", "categorie": "chemin", "lieu_parent": "lieu:france"},
	"lieu:auxerre": {"_id": "lieu:auxerre", "categorie": "ville", "lieu_parent": "lieu:france"},
}
LIENS = [("lieu:lutecia", "lieu:chemin_a"), ("lieu:chemin_a", "lieu:chemin_b"),
		 ("lieu:chemin_b", "lieu:chemin_c"), ("lieu:france", "lieu:auxerre"),
		 ("lieu:france", "lieu:lutecia"), ("lieu:france", "lieu:chemin_c")]


def connexions(lid):
	return [{"nodes": [{"lieu": a}, {"lieu": b}]} for a, b in LIENS if lid in (a, b)]


@pytest.mark.parametrize("lieu,attendu", [
	("lieu:lutecia", 0.7), ("lieu:faubourg", 0.7), ("lieu:chemin_a", 0.7), ("lieu:chemin_b", 0.7),
	("lieu:chemin_c", 1.0), ("lieu:auxerre", 1.0), ("lieu:france", 1.0)])
def test_routes_plus_sures_jusqu_a_deux_connexions_sans_passer_par_le_pays(lieu, attendu):
	f = calendrier.facteur_routes(DOCS[lieu], [LENDIT], instant(6, 12), DOCS.get, connexions)
	assert f == attendu


def test_hors_fete_aucun_effet_et_aucune_lecture():
	lu = []
	f = calendrier.facteur_routes(DOCS["lieu:chemin_a"], [LENDIT], instant(8, 1), DOCS.get,
								  lambda lid: lu.append(lid) or [])
	assert f == 1.0 and lu == []


# ─── Auberges pleines ───────────────────────────────────────────────────────────────────

def test_auberges_pleines_pendant_une_grande_fete_seulement(monkeypatch):
	monkeypatch.setattr(character_stats, "AUBERGE_NUIT_COUT_CUIVRE", 40)
	taverne = {"_id": "lieu:coq", "lieu_parent": "lieu:lutecia"}
	f = calendrier.facteur_auberge(taverne, [LENDIT, PORTAIL], instant(6, 12), DOCS.get)
	assert f == 1.5 and auberge.cout_nuit(taverne, f) == 60
	assert calendrier.facteur_auberge(taverne, [LENDIT, PORTAIL], instant(1, 1), DOCS.get) == 1.0
	assert calendrier.facteur_auberge({"_id": "lieu:x", "lieu_parent": "lieu:auxerre"},
									  [LENDIT], instant(6, 12), DOCS.get) == 1.0
	assert auberge.cout_nuit(taverne) == 40


# ─── Étals étrangers ────────────────────────────────────────────────────────────────────

def test_etal_etranger_lit_les_portees_de_sa_region_d_origine():
	docs = dict(DOCS, **{"lieu:flandre": {"_id": "lieu:flandre", "categorie": "pays"},
						 "lieu:bruges": {"_id": "lieu:bruges", "lieu_parent": "lieu:flandre"}})
	etal = {"_id": "lieu:etal_drapier", "lieu_parent": "lieu:lendit_plaine", "portee_origine": "lieu:bruges"}
	assert marche.portees_lieu(etal, docs.get) == ("lieu:etal_drapier", "lieu:bruges", "lieu:flandre")
	local = {"_id": "lieu:echoppe", "lieu_parent": "lieu:lutecia"}
	assert marche.portees_lieu(local, docs.get) == ("lieu:echoppe", "lieu:lutecia", "lieu:france")


# ─── Souvenirs ──────────────────────────────────────────────────────────────────────────

def test_souvenir_au_premier_succes_et_carnet_a_chaque_fois(monkeypatch):
	monkeypatch.setattr(quetes, "find_docs", lambda sel, **kw: [LENDIT, PORTAIL])
	monkeypatch.setattr(quetes, "get_doc", lambda i: {"_id": i, "poids": 0.2})
	perso = {"inventaire": [], "journal": []}
	q = {"id": "quete:curiosite_lendit", "recompenses": {}}
	recap = quetes.appliquer_recompenses(perso, q)
	assert recap["fete"]["souvenir"] == "item:souvenir_lendit"
	assert perso["inventaire"] == [{"item": "item:souvenir_lendit", "poids": 0.2}]
	recap = quetes.appliquer_recompenses(perso, q)
	assert recap["fete"]["souvenir"] is None and len(perso["inventaire"]) == 1
	textes = [e["texte"] for e in perso.get("journal_entrees") or perso.get("journal") or []
			  if isinstance(e, dict)]
	assert textes.count("Vous avez couru la foire du Lendit.") == 2
	# Une quête ordinaire n'est pas une épreuve de fête.
	assert quetes.appliquer_recompenses(perso, {"id": "quete:autre", "recompenses": {}})["fete"] is None


def test_le_souvenir_porte_donne_un_cran_chez_les_marchands_de_sa_cite_sans_cumul():
	docs = dict(DOCS, **{
		"item:souvenir_lendit": {"_id": "item:souvenir_lendit", "souvenir": {"cite": "lieu:lutecia"}},
		"item:souvenir_portail": {"_id": "item:souvenir_portail", "souvenir": {"cite": "lieu:lutecia"}},
		"item:souvenir_vendanges": {"_id": "item:souvenir_vendanges", "souvenir": {"cite": "lieu:auxerre"}}})
	echoppe = {"_id": "lieu:echoppe", "lieu_parent": "lieu:lutecia"}
	perso = {"_id": "character:x", "inventaire": [{"item": "item:souvenir_lendit"}, "item:souvenir_portail"]}
	rel = marche.get_relation(perso, echoppe, docs.get)
	assert rel["bonus_souvenir"] == 1
	sans = marche.get_relation({"_id": "character:x", "inventaire": ["item:souvenir_vendanges"]}, echoppe, docs.get)
	assert "bonus_souvenir" not in sans
	# Le prix suit un cran de relation de plus, la relation elle-même ne bouge pas.
	rel["value"] = sans["value"] = 50
	assert marche.prix_courant(rel, "item:x", 100, 200, "achat") == marche.prix_base_cuivre(100, 200, 51, "achat")
	assert marche.prix_courant(sans, "item:x", 100, 200, "achat") == marche.prix_base_cuivre(100, 200, 50, "achat")
	assert rel["value"] == 50
