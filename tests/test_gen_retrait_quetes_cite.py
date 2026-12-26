# tests/test_gen_retrait_quetes_cite.py — remise à zéro des quêtes d'une cité (dev/gen_retrait_quetes_cite.py), docs synthétiques.

import copy
import importlib.util
import os

_spec = importlib.util.spec_from_file_location("gen_retrait_quetes_cite", os.path.join(
	os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev", "gen_retrait_quetes_cite.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)

PERSO = {"_id": "character:z", "_rev": "3-a", "type": "character", "xp_total": 900,
		 "quetes_actives": [{"id": "quete:a", "giver": "lieu:curie"}, {"id": "quete:b", "giver": "lieu:ailleurs"}],
		 "quetes_terminees": [{"id": "quete:c", "giver": "lieu:curie"}, {"id": "quete:d", "giver": "lieu:curie", "echec": True},
							  {"id": "quete:e", "giver": "pnj:m", "cite": "lieu:rome"}, {"id": "quete:f", "giver": "lieu:ailleurs"}],
		 "enigmes": {"enigme:r": {}, "enigme:x": {}}, "influence": {"pnj:m": {}, "pnj:n": {}},
		 "battle_maps_gagnees": ["lieu:cave", "lieu:ailleurs"], "gardes_levees": {"lieu:cave": {}}, "passages": {"lieu:curie": 4}}
MONDE = {d["_id"]: d for d in [
	PERSO, {"_id": "lieu:rome", "type": "lieu"}, {"_id": "lieu:curie", "type": "lieu", "lieu_parent": "lieu:rome"},
	{"_id": "lieu:cave", "type": "lieu", "lieu_parent": "lieu:curie"}, {"_id": "lieu:ailleurs", "type": "lieu"},
	{"_id": "enigme:r", "type": "enigme", "lieux": ["lieu:cave"]}, {"_id": "enigme:x", "type": "enigme", "lieux": ["lieu:ailleurs"]},
	{"_id": "pnj:m", "influence": {"cite": "lieu:rome"}}, {"_id": "pnj:n", "influence": {"cite": "lieu:mu"}},
	{"_id": "relation:1", "_rev": "1-b", "type": "relation", "character_id": "character:z", "lieu_id": "lieu:curie", "value": 53},
	{"_id": "relation:2", "type": "relation", "character_id": "character:autre", "lieu_id": "lieu:curie", "value": 60}]}


def test_seules_les_quetes_de_la_cite_partent():
	avant = copy.deepcopy(MONDE)
	c, relations, retirees = G.retirer(PERSO, "lieu:rome", MONDE)
	assert MONDE == avant and "_rev" not in c
	assert [q["id"] for q in retirees] == ["quete:c", "quete:d", "quete:e"]
	assert [q["id"] for q in c["quetes_actives"] + c["quetes_terminees"]] == ["quete:b", "quete:f"]
	assert set(c["enigmes"]) == {"enigme:x"} and set(c["influence"]) == {"pnj:n"}
	assert c["battle_maps_gagnees"] == ["lieu:ailleurs"] and c["gardes_levees"] == {}
	assert c["xp_total"] == 900 and c["passages"] == {"lieu:curie": 4}
	# Une seule réussite chez ce donneur (l'échec n'avait rien donné) ; la cote d'un autre personnage est intacte.
	assert [(r["_id"], r["value"], "_rev" in r) for r in relations] == [("relation:1", 52, False)]


def test_une_seconde_passe_ne_retire_plus_rien():
	c, relations, _ = G.retirer(PERSO, "lieu:rome", MONDE)
	encore, r2, retirees = G.retirer(c, "lieu:rome", {**MONDE, c["_id"]: c, **{r["_id"]: r for r in relations}})
	assert encore == c and r2 == [] and retirees == []
