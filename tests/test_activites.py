# tests/test_activites.py
#
# Activité du moment (utils/activites.py) : menu ⋮ d'« Attendre un tour » — offre lue dans le
# lieu peuplé, état propre au lieu, biais des tirages (zones.resolve_zone_event /
# resolve_recolte) et cumul avec la focalisation 🎯 (un seul biais par type de tirage).

import random

import models.character_stats as cs
import utils.activites as act
from utils.zones import resolve_zone_event, resolve_recolte


_ITEMS = {
    "item:Hetre": {"categorie": "composant", "sous_categorie": "arbre"},
    "item:Fleur_de_souci": {"categorie": "composant", "sous_categorie": "fleur"},
    "item:fer": {"categorie": "metal", "sous_categorie": "fer"},
    "item:pierre": {"categorie": "composant", "sous_categorie": "pierre"},
    "item:plumes": {"categorie": "composant", "sous_categorie": "plumes"},
    # Famille portée par un TAG (aucune sous-catégorie reconnue).
    "item:Bolet": {"categorie": "composant", "sous_categorie": "", "tags": ["Champignon"]},
}
_get = _ITEMS.get


def _lieu(rencontres=None, ressources=None, zones=True):
    return {
        "_id": "lieu:foret",
        "zone_influences": [{"zone": "z1"}, {"zone": "z2"}] if zones else [],
        "rencontres": rencontres or [],
        "ressources": ressources or [],
    }


_FORET = _lieu(
    rencontres=[{"espece": "espece:loup", "zones": ["z1"]}],
    ressources=[
        {"ressource": "item:Hetre", "zones": ["z1"]},
        {"ressource": "item:Bolet", "zones": ["z2"]},
        {"ressource": "item:plumes", "zones": ["z2"]},
    ],
)


def _char(activite=None, lieu="lieu:foret"):
    c = {"_id": "character:t", "lieu": lieu}
    if activite:
        c["activite"] = activite
    return c


# ── Familles et offre ────────────────────────────────────────────────────────────

def test_famille_lue_dans_categorie_sous_categorie_et_tags():
    d = act.definition
    assert act.item_de_famille(_ITEMS["item:Hetre"], d("bois"))
    assert act.item_de_famille(_ITEMS["item:Fleur_de_souci"], d("cueillette"))
    assert act.item_de_famille(_ITEMS["item:Bolet"], d("cueillette"))       # tag, casse ignorée
    assert act.item_de_famille(_ITEMS["item:fer"], d("prospection"))
    assert act.item_de_famille(_ITEMS["item:pierre"], d("pierre"))
    assert not any(act.item_de_famille(_ITEMS["item:plumes"], a)
                   for a in act.ACTIVITES if a["evenement"] == "ressource")


def test_offre_du_lieu_dans_l_ordre_du_menu():
    cles = [a["cle"] for a in act.activites_du_lieu(_FORET, _get)]
    assert cles == ["chasse", "bois", "cueillette"]
    assert all({"cle", "icone", "label"} <= set(a) for a in act.activites_du_lieu(_FORET, _get))


def test_aucune_offre_sans_zone_d_influence():
    sans_zone = dict(_FORET, zone_influences=[])
    assert act.activites_du_lieu(sans_zone, _get) == []
    assert act.activites_du_lieu(None, _get) == []


# ── État ─────────────────────────────────────────────────────────────────────────

def test_poser_effacer_et_portee_du_lieu():
    c = _char()
    act.poser(c, "bois")
    assert c["activite"] == {"cle": "bois", "lieu": "lieu:foret"}
    assert act.payload(c) == {"cle": "bois", "icone": "🌲", "label": "Chercher du bois"}
    c["lieu"] = "lieu:ailleurs"                 # changé de lieu sans passer par l'arrivée
    assert act.activite_de(c) is None and act.payload(c) is None
    c["lieu"] = "lieu:foret"
    act.poser(c, None)
    assert "activite" not in c
    act.poser(c, "chasse")
    act.effacer(c)
    assert "activite" not in c


def test_activite_inconnue_inerte():
    assert act.activite_de(_char({"cle": "danse", "lieu": "lieu:foret"})) is None
    assert act.activite_de(_char("bois")) is None   # forme invalide


# ── Biais ────────────────────────────────────────────────────────────────────────

def test_boost_chasse_sur_les_zones_des_rencontres():
    b = act.boost_zone_event(_char({"cle": "chasse", "lieu": "lieu:foret"}), _FORET, _get)
    assert b == {"type": "combat", "mult": cs.FOCUS_ACTIVITE_EVENEMENT_MULT, "zones": {"z1"}}
    assert act.favoris_recolte(_char({"cle": "chasse", "lieu": "lieu:foret"}), _FORET, _get) is None


def test_boost_et_favoris_d_une_famille():
    c = _char({"cle": "cueillette", "lieu": "lieu:foret"})
    b = act.boost_zone_event(c, _FORET, _get)
    assert b["type"] == "ressource" and b["zones"] == {"z2"}
    assert act.favoris_recolte(c, _FORET, _get) == {"item:Bolet": cs.FOCUS_ACTIVITE_CIBLE_MULT}


def test_rien_sans_activite_ou_sans_matiere_ici():
    assert act.boost_zone_event(_char(), _FORET, _get) is None
    c = _char({"cle": "prospection", "lieu": "lieu:foret"})   # aucun minerai dans la forêt
    assert act.boost_zone_event(c, _FORET, _get) is None
    assert act.favoris_recolte(c, _FORET, _get) is None


def _capture_choices(monkeypatch):
    captured = {}
    orig = random.choices
    def fake(seq, weights=None, k=1):
        captured["weights"] = list(weights) if weights is not None else None
        return orig(seq, weights=weights, k=k)
    monkeypatch.setattr(random, "choices", fake)
    return captured


def test_un_seul_boost_par_type_quete_d_abord(monkeypatch):
    monkeypatch.setattr("utils.zones.compute_zone_intensity", lambda *a: 1.0)
    captured = _capture_choices(monkeypatch)
    zone_defs = {"z1": {"_id": "z1", "table_evenements": [
        {"type": "combat", "poids": 2}, {"type": "ressource", "poids": 2}]}}
    placements = [{"zone": "z1"}]
    quete = {"type": "combat", "mult": 3.0, "zones": {"z1"}}
    chasse = {"type": "combat", "mult": 2.0, "zones": {"z1"}}
    bois = {"type": "ressource", "mult": 2.0, "zones": {"z1"}}

    resolve_zone_event(0, 0, placements, zone_defs, boost=[quete, chasse], rand_fn=lambda: 0.0)
    assert captured["weights"] == [6.0, 2.0]      # la quête l'emporte, pas de ×6
    resolve_zone_event(0, 0, placements, zone_defs, boost=[quete, bois], rand_fn=lambda: 0.0)
    assert captured["weights"] == [6.0, 4.0]      # types différents : les deux jouent
    inactive = dict(quete, zones={"zX"})
    resolve_zone_event(0, 0, placements, zone_defs, boost=[inactive, chasse], rand_fn=lambda: 0.0)
    assert captured["weights"] == [4.0, 2.0]      # quête sans prise ici : l'activité joue
    resolve_zone_event(0, 0, placements, zone_defs, boost=[None, None], rand_fn=lambda: 0.0)
    assert captured["weights"] == [2.0, 2.0]


def test_recolte_favoris_seulement_sans_favori_de_quete(monkeypatch):
    captured = _capture_choices(monkeypatch)
    event = {"type": "ressource", "zones_actives_ids": ["z1"], "tags": []}
    lieu = {"ressources": [{"ressource": "item:a", "zones": ["z1"]},
                           {"ressource": "item:b", "zones": ["z1"]}]}
    resolve_recolte(event, lieu, lambda i: None, favoris={"item:a": 3.0})
    assert captured["weights"] == [3.0, 1.0]
    resolve_recolte(event, lieu, lambda i: None, favori="item:b", favori_mult=4.0,
                    favoris={"item:a": 3.0})
    assert captured["weights"] == [1.0, 4.0]      # le favori de la quête l'emporte
    resolve_recolte(event, lieu, lambda i: None, favori="item:absent", favori_mult=4.0,
                    favoris={"item:a": 3.0})
    assert captured["weights"] == [3.0, 1.0]      # favori hors pool : l'activité joue
