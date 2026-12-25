"""Lot 3 (Auteur, 09/12) : affixes d'élite, chasseurs furtifs, boss à phases —
`utils/elites.py` (décisions) et leur application dans `utils/combat.py`."""
import pytest

from models import character_stats
from utils import combat as combat_mod
from utils import elites


def _seq(*valeurs):
	it = iter(valeurs)
	return lambda: next(it)


def _monstre(mid="monstre_0", x=3, y=3, **extra):
	m = {"id": mid, "nom": "Ogre", "espece_id": "espece:ogre", "vivant": True,
		 "currentPV": 100, "pv_max": 100, "pos": {"x": x, "y": y}, "cap": "bas",
		 "tags": [], "niveau": 5, "regen_pv_base": 0, "effets_actifs": []}
	m.update(extra)
	return m


def _joueur(jid="joueur_0", x=3, y=4, **extra):
	j = {"id": jid, "nom": "Zora", "currentPV": 50, "pv_max": 50, "pos": {"x": x, "y": y},
		 "facing": 0}
	j.update(extra)
	return j


def _combat(monstres, joueurs, w=8, h=8):
	return {"tour": 1, "log": [], "status": "active", "joueurs": joueurs, "monstres": monstres,
			"ordre_initiative": [*(j["id"] for j in joueurs), *(m["id"] for m in monstres)],
			"acteur_courant_index": 0,
			"grid": {"dims": {"x": w, "y": h}, "cells": [[1] * w for _ in range(h)], "nav": {}}}


@pytest.fixture(autouse=True)
def _reglages(monkeypatch):
	monkeypatch.setattr(character_stats, "ELITE_AFFIXE_NIVEAU_MIN", 4)
	monkeypatch.setattr(character_stats, "ELITE_AFFIXE_PROBA", 0.35)
	monkeypatch.setattr(character_stats, "ELITE_AFFIXE_MAX", 3)
	monkeypatch.setattr(character_stats, "BOSS_PHASES_SEUILS", [0.66, 0.33])


# ── Affixes (pur) ────────────────────────────────────────────────────────────────

def test_titre_accorde_au_genre_et_au_nombre():
	assert elites.titre("Ogre", ["vigilant"], {}) == "Ogre vigilant"
	assert elites.titre("Ogre", ["vigilant", "enrage"], {}) == "Ogre vigilant et enragé"
	assert (elites.titre("Harpie", ["vigilant", "vengeur", "enrage"], {"genre": "f"})
			== "Harpie vigilante, vengeresse et enragée")
	assert elites.titre("Sirènes", ["jumeau"], {"genre": "f", "pluriel": True}) == "Sirènes jumelles"
	assert elites.titre("Ogre", [], {}) == "Ogre"


def test_tirage_des_affixes():
	assert elites.tirer_affixes(_seq(0.9)) == []                  # au-dessus de la chance
	# Chance passée, 2 traits (0.2 < 0.35), puis deux indices dans le pool sans jumeau.
	tires = elites.tirer_affixes(_seq(0.1, 0.2, 0.0, 0.0))
	assert len(tires) == 2 and "jumeau" not in tires
	assert tires == [a for a in elites.AFFIXES if a in tires]     # ordre canonique
	pool = [a for a in elites.AFFIXES]
	# Avec un congénère libre, le jumeau peut sortir (indice du jumeau dans le pool complet).
	i = pool.index("jumeau")
	assert elites.tirer_affixes(_seq(0.1, 0.9, (i + 0.5) / len(pool)), jumeau_possible=True) == ["jumeau"]


def test_eligibilite():
	assert elites.eligible({}, {"niveau": 4})
	assert not elites.eligible({}, {"niveau": 3})
	assert not elites.eligible({"tags": ["unique"]}, {"niveau": 6})
	assert not elites.eligible({}, {"niveau": 6, "est_invocation": True})


def test_regenerant_et_vigilant(monkeypatch):
	monkeypatch.setattr(character_stats, "ELITE_REGENERANT_PCT", 0.05)
	monkeypatch.setattr(character_stats, "ELITE_VIGILANT_DETECTION", 25)
	m = _monstre()
	elites.appliquer_affixes(m, ["vigilant", "regenerant"], {})
	assert m["nom"] == "Ogre vigilant et régénérant"
	assert m["regen_pv_base"] == 5
	assert elites.bonus_detection(m) == 25 and elites.bonus_detection(_monstre()) == 0
	sans = combat_mod._detection_threshold(_monstre(vol=40, pos=None), {"ag": 50})
	avec = combat_mod._detection_threshold(dict(m, vol=40, pos=None), {"ag": 50})
	assert avec - sans == 25


def test_jumeaux_partagent_leurs_pv():
	a, b = _monstre("monstre_0", pv_lien=100), _monstre("monstre_1", pv_lien=100)
	a["currentPV"] = 60                               # 40 de perte sur l'un seul
	elites.partager_pv(a, b)
	assert (a["currentPV"], b["currentPV"]) == (80, 80)
	a["currentPV"] = 0                                # coup fatal sur l'un…
	elites.partager_pv(a, b)
	assert (a["currentPV"], b["currentPV"]) == (40, 40)   # …l'autre le porte


def test_mimetique_retient_la_derniere_capacite():
	m = _monstre(affixes=["mimetique"], sorts_connus=["sort:inne"])
	elites.retenir_capacite(m, {"id": "sort:boule", "nom": "Boule"})
	assert m["sorts_connus"] == ["sort:inne", "sort:boule"]
	elites.retenir_capacite(m, {"id": "competence:coup", "nom": "Coup"})
	assert m["sorts_connus"] == ["sort:inne"] and m["competences_monstre"] == ["competence:coup"]
	elites.retenir_capacite(m, {"id": "sort:inne", "nom": "Inné"})   # déjà la sienne
	elites.retenir_capacite(m, {"id": "sort:autre", "nom": "Autre"})
	assert "sort:inne" in m["sorts_connus"]            # une capacité innée ne s'oublie jamais
	sans = _monstre()
	elites.retenir_capacite(sans, {"id": "sort:boule"})
	assert "sorts_connus" not in sans


def test_phases():
	m = _monstre()
	assert elites.phase_atteinte(m) == 0
	m["currentPV"] = 60
	assert elites.phase_atteinte(m) == 1
	m["currentPV"] = 30
	assert elites.phase_atteinte(m) == 2
	assert elites.action_de_phase(1, None, True, True) == "invoquer"
	assert elites.action_de_phase(1, None, False, True) == "envol"
	assert elites.action_de_phase(1, None, False, False) == "sol_en_feu"
	assert elites.action_de_phase(2, None, True, True) == "protection"
	assert elites.action_de_phase(1, ["protection"], True, True) == "protection"
	assert elites.action_de_phase(1, ["inconnue"], False, False) == "sol_en_feu"


# ── Application au combat ────────────────────────────────────────────────────────

def test_preparer_monstres(monkeypatch):
	monkeypatch.setattr(combat_mod, "get_doc", lambda i: {"_id": i, "type": "espece"})
	pool = list(elites.AFFIXES)
	i = pool.index("jumeau")
	ogres = [_monstre("monstre_0"), _monstre("monstre_1"), _monstre("monstre_2", tags=["furtif", "boss"])]
	# Ogre 0 : chance passée, un trait, le jumeau ; l'ogre 1 devient son double ; l'ogre 2 rate.
	combat_mod.preparer_monstres(ogres, rand_fn=_seq(0.1, 0.9, (i + 0.5) / len(pool), 0.99))
	a, b, c = ogres
	assert a["nom"] == b["nom"] == "Ogre jumeau"
	assert a["jumeau_de"] == "monstre_1" and b["jumeau_de"] == "monstre_0"
	assert c.get("cache") is True and c.get("phase") == 0 and "affixes" not in c


def test_reaction_vengeur_et_rage(monkeypatch):
	monkeypatch.setattr(character_stats, "ELITE_VENGEUR_PCT", 0.15)
	monkeypatch.setattr(character_stats, "ELITE_ENRAGE_SEUIL", 0.5)
	monkeypatch.setattr(character_stats, "ELITE_ENRAGE_BUFF", 15)
	coups = []
	monkeypatch.setattr(combat_mod, "_blesser_allie",
						lambda c, a, v, dmg, ligne, intro: coups.append((v["id"], dmg)) or True)
	mort = _monstre("monstre_0", vivant=False, currentPV=0, affixes=["vengeur"])
	enrage = _monstre("monstre_1", x=6, y=6, currentPV=40, affixes=["enrage"])
	pres, loin = _joueur("joueur_0", x=3, y=4), _joueur("joueur_1", x=7, y=0)
	c = _combat([mort, enrage], [pres, loin])
	combat_mod._reactions_elites(c)
	assert coups == [("joueur_0", 15)]               # seul le voisin est pris dans l'explosion
	assert any(e.get("source_id") == "elite:rage" for e in enrage["effets_actifs"])
	combat_mod._reactions_elites(c)                    # ni seconde explosion, ni seconde rage
	assert len(coups) == 1
	assert sum(e.get("source_id") == "elite:rage" for e in enrage["effets_actifs"]) == 1


def test_reaction_jumeaux_tombent_ensemble(monkeypatch):
	monkeypatch.setattr(combat_mod, "_check_victory", lambda c: c.__setitem__("verif", True))
	a = _monstre("monstre_0", affixes=["jumeau"], jumeau_de="monstre_1", pv_lien=100, currentPV=0, vivant=False)
	b = _monstre("monstre_1", affixes=["jumeau"], jumeau_de="monstre_0", pv_lien=100)
	c = _combat([a, b], [_joueur()])
	combat_mod._reactions_elites(c)
	assert a["vivant"] and a["currentPV"] == b["currentPV"] == 50   # relevé par son double
	b["currentPV"] = 0                                # 50 de perte : partagée, 25 chacun
	combat_mod._reactions_elites(c)
	assert a["vivant"] and b["vivant"] and a["currentPV"] == b["currentPV"] == 25
	a["currentPV"] = b["currentPV"] = 0               # la réserve commune est vide
	combat_mod._reactions_elites(c)
	assert not a["vivant"] and not b["vivant"] and c.get("verif")


def test_boss_declenche_chaque_phase_une_fois(monkeypatch):
	phases = []
	monkeypatch.setattr(combat_mod, "_phase_boss", lambda c, b, n, g: phases.append(n))
	boss = _monstre(tags=["boss"], phase=0, currentPV=30)
	c = _combat([boss], [_joueur()])
	combat_mod._reactions_elites(c, c["grid"])
	assert phases == [1, 2]                             # deux seuils passés d'un coup
	combat_mod._reactions_elites(c, c["grid"])
	assert phases == [1, 2]


def test_phase_sol_en_feu_epargne_les_monstres(monkeypatch):
	monkeypatch.setattr(combat_mod, "get_doc", lambda i: {"_id": i, "phases": ["sol_en_feu"]})
	boss = _monstre(tags=["boss"], phase=1)
	j = _joueur(x=5, y=5)
	c = _combat([boss], [j])
	assert combat_mod._phase_boss(c, boss, 1, c["grid"]) == "sol_en_feu"
	zone = c["zones_persistantes"][0]
	assert zone["epargne_monstres"] and [5, 5] in zone["cases"] and [4, 4] in zone["cases"]
	brules = []
	monkeypatch.setattr(combat_mod, "_bruler", lambda c, z, l, v: brules.append(v["id"]))
	sbire = _monstre("monstre_1", x=4, y=4)
	c["monstres"].append(sbire)
	combat_mod._bruler_zones(c, sbire)
	combat_mod._bruler_zones(c, j)
	assert brules == ["joueur_0"]


def test_phase_protection_soigne(monkeypatch):
	monkeypatch.setattr(combat_mod, "get_doc", lambda i: {"_id": i, "phases": [None, "protection"]})
	boss = _monstre(tags=["boss"], currentPV=30)
	c = _combat([boss], [_joueur()])
	assert combat_mod._phase_boss(c, boss, 2, c["grid"]) == "protection"
	assert boss["currentPV"] == 30 + round(100 * elites.PROTECTION_SOIN_PCT)


# ── Chasseurs furtifs ────────────────────────────────────────────────────────────

def test_un_chasseur_cache_n_est_pas_envoye_au_client(monkeypatch):
	monkeypatch.setattr(combat_mod, "annoter_passages", lambda c: {})
	monkeypatch.setattr(combat_mod, "contenants_butin", lambda c: [])
	cache = _monstre("monstre_0", cache=True)
	vu = _monstre("monstre_1")
	c = _combat([cache, vu], [_joueur()])
	c["ordre_initiative"] = ["monstre_0", "joueur_0", "monstre_1"]
	c["acteur_courant_index"] = 1
	vue = combat_mod.vue_client(c)
	assert [m["id"] for m in vue["monstres"]] == ["monstre_1"]
	assert vue["ordre_initiative"] == ["joueur_0", "monstre_1"] and vue["acteur_courant_index"] == 0
	assert len(c["monstres"]) == 3 - 1 and c["acteur_courant_index"] == 1   # doc intact


def test_il_se_recache_hors_des_regards():
	tapi = _monstre(tags=["furtif"], x=3, y=6)          # derrière le joueur, qui regarde au Nord
	c = _combat([tapi], [_joueur(x=3, y=4, facing=0)])
	combat_mod._se_recacher(c, tapi, c["grid"])
	assert tapi.get("cache") is True
	vu = _monstre(tags=["furtif"], x=3, y=2)            # devant lui
	c2 = _combat([vu], [_joueur(x=3, y=4, facing=0)])
	combat_mod._se_recacher(c2, vu, c2["grid"])
	assert not vu.get("cache")


def test_le_frapper_le_debusque():
	m = _monstre(cache=True)
	c = _combat([m], [_joueur()])
	combat_mod._marquer_agression(m, _joueur(), c)
	assert "cache" not in m and any("débusqué" in e["texte"] for e in c["log"])


def test_il_surgit_d_un_coup_sournois(monkeypatch):
	vus = []
	monkeypatch.setattr(combat_mod, "_resoudre_jet",
						lambda a, d, s, furtif=False, arme=None: vus.append(furtif) or
						{"roll": 99, "seuil": s, "touche": False, "critique": False,
						 "fumble": False, "mult_degats": 1, "furtif": furtif})
	m = _monstre(cache=True, cc=50, ag=50, attaques=0, actions_max=3, actions_restantes=3,
				 cells_moved=0, deplacement=3)
	j = _joueur(x=3, y=4, ag=10)
	c = _combat([m], [j])
	combat_mod._tour_cache(c, m, c["grid"])
	assert "cache" not in m and vus[:1] == [True]
	assert "frappe_sournoise" not in m
	assert any("surgit de l'ombre" in e["texte"] for e in c["log"])
