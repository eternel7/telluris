# tests/test_bagage.py
# LE BAGAGE (utils/montures.py § Le Bagage) : compagnon unique, capacité fixe, refus des contenants, et
# surtout : à 0 PV il se FERME un temps réel au lieu de mourir ; fermé, il suit mais n'est plus un porteur.

import copy

import pytest

from models import character_stats
from tests.test_combat_groupe import character, combat_doc, joueur_snap, monstre_snap
from tests.test_combat_montures import monture, monture_snap
from utils import characters as characters_util
from utils import combat as combat_util
from utils import montures, proprietes, recrutement

CAPACITE = 2500   # `charge_fixe_kg` de l'espèce de test : sans rapport avec sa Force
BAGAGE = {
	"_id": montures.ESPECE_BAGAGE, "type": "espece", "nom": "Le Bagage", "image": "bagage.webp",
	"base_attributes": {k: {"min": 20, "max": 20} for k in ("V", "F", "R", "Ag", "Vol", "Int", "Cha", "Ch")},
	"tags": ["compagnon"], "proprietes": {"charge_fixe_kg": CAPACITE},
}
ENCLUME = {"_id": "item:enclume", "type": "item", "nom": "Enclume", "categorie": "outil", "poids": 90}
BESACE = {"_id": "item:besace", "type": "item", "nom": "Besace", "categorie": "outil", "poids": 1,
		  "contenant": {"capacite_kg": 50}}
MID = "monture:bagage_1"


@pytest.fixture
def db(monkeypatch):
	docs = {d["_id"]: copy.deepcopy(d) for d in (BAGAGE, ENCLUME, BESACE)}
	for module in (combat_util, characters_util, montures, recrutement):
		monkeypatch.setattr(module, "get_doc", docs.get)
	monkeypatch.setattr(combat_util, "save_doc", lambda d: docs.__setitem__(d["_id"], d) or d)
	return docs


def bagage(**champs):
	return monture(MID, **{"espece": montures.ESPECE_BAGAGE, "nom": "Le Bagage", **champs})


def _duo(db, **champs):
	perso, coffre = character(montures=[MID]), bagage(**champs)
	db[perso["_id"]], db[MID] = perso, coffre
	return perso, coffre


def test_capacite_fixe_sans_rapport_avec_sa_force(db):
	assert montures.charge_max_porteur(bagage()) == CAPACITE
	faible = bagage()
	faible["caracteristiques_current"]["F"] = 1
	assert montures.charge_max_porteur(faible) == CAPACITE


def test_un_seul_par_personnage(db):
	perso = character(montures=[])
	recu = montures.recevoir_compagnon(perso, db[montures.ESPECE_BAGAGE])
	assert montures.est_bagage(recu) and perso["montures"] == [recu["_id"]] and recu["statut"] == "acquise"
	db[recu["_id"]] = recu
	assert montures.recevoir_compagnon(perso, db[montures.ESPECE_BAGAGE]) is None
	assert montures.recevoir_compagnon(character(montures=[]), None) is None
	assert len(perso["montures"]) == 1


def test_il_ne_prend_pas_une_place_du_troupeau(db, monkeypatch):
	monkeypatch.setattr(character_stats, "MONTURE_GROUPE_MAX", 1)
	perso, _ = _duo(db)
	ane = {"_id": "espece:ane", "proprietes": {"prix_cuivre": 0}}
	assert montures.peut_acquerir(perso, ane, db.get)[0]
	db["monture:ane_1"] = monture()
	perso["montures"].append("monture:ane_1")
	assert not montures.peut_acquerir(perso, ane, db.get)[0]   # le plafond, lui, tient toujours


def test_ni_harnais_ni_relache_ni_ecurie(db):
	perso, coffre = _duo(db)
	assert not any(montures.slot_admis(coffre, s) for s in montures.SLOTS_MONTURE)
	assert not montures.relacher(perso, coffre)[0] and perso["montures"] == [MID]
	prop = {"_id": "propriete:x", "proprietaire": perso["_id"]}
	ok, raison = proprietes.loger_monture(perso, prop, {}, coffre)
	assert not ok and raison and not coffre.get("loge_a")


def test_il_refuse_tout_contenant_meme_leger(db):
	coffre = bagage()
	assert recrutement.peut_porter(coffre, {"item": "item:enclume", "poids": 90})
	assert not recrutement.peut_porter(coffre, {"item": "item:besace", "poids": 1})
	donneur = character(inventaire=[{"item": "item:besace", "poids": 1}])
	ok, raison, _ = recrutement.transferer_ref(donneur, coffre, 0, "item:besace")
	assert not ok and "contenant" in raison and len(donneur["inventaire"]) == 1 and coffre["inventaire"] == []


def test_a_zero_pv_il_se_ferme_et_ne_perd_rien(db):
	perso, coffre = _duo(db, inventaire=[{"item": "item:enclume", "poids": 90}])
	doc = combat_doc([joueur_snap("joueur_0", perso["_id"], pv=0), monture_snap(cid=MID, pv=0, morte=True)],
					 [monstre_snap()], status="defaite", xp_gagnee=0)
	combat_util.finalize_combat(doc)
	assert coffre["statut"] == "acquise" and perso["montures"] == [MID]
	assert coffre["inventaire"] == [{"item": "item:enclume", "poids": 90}] and not perso.get("objets_au_sol")
	assert montures.est_ferme(coffre) and coffre["currentPV"] > 0
	assert montures.ferme_encore_s(coffre) <= character_stats.BAGAGE_FERMETURE_H * 3600


def test_ferme_il_suit_mais_ne_porte_plus_puis_se_rouvre_seul(db):
	perso, coffre = _duo(db)
	assert MID in [p["_id"] for p in recrutement.porteurs_effectifs(perso, db.get)]
	montures.fermer(coffre)
	fin = coffre["ferme_jusqu_a"]
	assert [m["_id"] for m in montures.montures_effectives(perso, db.get)] == [MID]
	assert MID not in [p["_id"] for p in recrutement.porteurs_effectifs(perso, db.get)]
	assert not recrutement.peut_porter(coffre, {"item": "item:enclume", "poids": 90})
	assert montures.est_ferme(coffre, fin - 1) and not montures.est_ferme(coffre, fin)
	assert [m["_id"] for m in montures.montures_porteuses(perso, db.get, now=fin)] == [MID]


def test_ferme_il_reste_hors_du_combat(db):
	coffre = bagage()
	ids = lambda: [j["character_id"] for j in combat_util.create_combat_doc(  # noqa: E731
		character(), [monstre_snap()], [], "", montures=[coffre])["joueurs"]]
	assert MID in ids()
	montures.fermer(coffre)
	assert MID not in ids()


def test_le_journal_dit_le_couvercle_pas_la_cargaison(db):
	doc = combat_util.create_combat_doc(character(), [monstre_snap()], [], "", montures=[bagage()])
	snap = next(j for j in doc["joueurs"] if j["character_id"] == MID)
	snap["currentPV"] = 0
	combat_util._traiter_ko(doc, snap, doc["monstres"][0])
	textes = " ".join(str(e.get("texte") or e.get("message") or e) for e in doc["log"])
	assert "couvercle" in textes and "se répand" not in textes


def test_une_monture_ordinaire_ne_se_ferme_jamais(db):
	assert not montures.est_ferme(monture(ferme_jusqu_a=montures.now_epoch() + 999))
	assert montures.refus_du_porteur(monture(), {"item": "item:besace", "poids": 1}) == ""


def test_la_recompense_compagnon_sauve_le_coffre_avant_le_personnage(db, monkeypatch):
	"""Un orphelin est ignoré, un index vers le vide ne l'est pas ; et une seconde remise n'en crée pas d'autre."""
	from routers import pnj as rp
	sauves = []
	quete = {"id": "quete:x", "titre": "X", "giver": "lieu:x",
			 "recompenses": {"xp": 0, "compagnon": montures.ESPECE_BAGAGE}}
	for nom, valeur in {
		"get_doc": db.get, "save_doc": lambda d: sauves.append(d["_id"]) or d,
		"_sacs_remise": lambda c, p: [c], "_reporter_remise": lambda c, s, t: [], "_sauver_porteurs": lambda t: None,
		"_inventory_payload": lambda c: {}, "_vitals_payload": lambda c: {}}.items():
		monkeypatch.setattr(rp, nom, valeur)
	monkeypatch.setattr(rp.apport, "remettre", lambda *a: (quete, 1, True, []))
	monkeypatch.setattr(rp.apport, "placeholders", lambda *a: {})
	monkeypatch.setattr(rp.apport, "archiver", lambda *a: None)
	monkeypatch.setattr(rp.quetes, "appliquer_recompenses", lambda *a, **k: {"xp": {}, "compagnie": []})
	monkeypatch.setattr(rp.quetes, "fiche_details", lambda c: ([], []))
	monkeypatch.setattr(rp.quetes, "recompenser_donneur", lambda *a, **k: None)
	perso, reponse = character(montures=[]), {}
	noeud, _ = rp._resoudre_apport(perso, {"_id": "pnj:x", "services": {"apport": {"noeuds": {"remis": "remis"}}}},
								   {"_id": "lieu:x"}, "remettre", reponse)
	creees = [i for i in sauves if i.startswith("monture:")]
	assert noeud == "remis"
	assert len(creees) == 1 and sauves.index(creees[0]) < sauves.index(perso["_id"])
	assert reponse["apport"]["compagnon"] == "Le Bagage" and reponse["groupe_visible"]
