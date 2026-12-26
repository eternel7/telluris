# tests/test_traces_vecues.py — les deux traces gardées pour les livres des Archives.
import json

from dev.dumps import dernier_dump
from utils import acces, calendrier, traces_vecues as t


def _clauses(character, docs):
	return lambda conds: acces.clauses_remplies(character, conds, docs.get)


def test_seules_les_scenes_suivies_se_notent_une_fois():
	c = {}
	assert t.noter_dialogue(c, "pnj:milo_cartographe", "s1_01")
	assert not t.noter_dialogue(c, "pnj:milo_cartographe", "s1_01")
	assert not t.noter_dialogue(c, "pnj:milo_cartographe", "s1_02")
	assert not t.noter_dialogue(c, "pnj:borin", "s1_01") and not t.noter_dialogue(c, "pnj:borin", None)
	assert c == {"dialogues_vus": {"pnj:milo_cartographe": ["s1_01"]}}
	assert t.dialogue_vu(c, "pnj:milo_cartographe", "s1_01")
	assert not t.dialogue_vu({}, "pnj:milo_cartographe", "s1_01")


def test_les_scenes_suivies_existent_dans_les_arbres():
	base = {d["_id"]: d for d in json.load(open(dernier_dump(), encoding="utf-8"))["docs"]}
	for pid, noeuds in t.SCENES.items():
		assert set(noeuds) <= set(base[pid]["dialogue"]["noeuds"]), pid
	assert t.PUITS in base and t.BLOT in base and set(t.GALETS) <= set(base)


def test_le_puits_ne_se_note_que_les_mains_pleines_pendant_le_blot(monkeypatch):
	docs = {t.BLOT: {"_id": t.BLOT}}
	en_cours = {"jours": 0, "enigme": None}
	monkeypatch.setattr(calendrier, "etat_event", lambda e, now, forces=frozenset(): en_cours if e else None)
	c = {"_id": "character:x", "inventaire": []}
	assert not t.noter_puits(c, "lieu:uppsala", _clauses(c, docs), 7)
	assert t.noter_puits(c, t.PUITS, _clauses(c, docs), 7) and c["puits_sans_offrande"] == 7
	assert not t.noter_puits(c, t.PUITS, _clauses(c, docs), 9), "un seul passage se note"
	avec = {"_id": "character:y", "inventaire": [{"item": t.GALETS[0]}]}
	assert not t.noter_puits(avec, t.PUITS, _clauses(avec, docs), 7)
	deja = {"_id": "character:z", "inventaire": [], "lieux_visites": [t.PUITS]}
	assert not t.noter_puits(deja, t.PUITS, _clauses(deja, docs), 7)
	en_cours = {"jours": 12, "enigme": None}
	hors = {"_id": "character:w", "inventaire": []}
	assert not t.noter_puits(hors, t.PUITS, _clauses(hors, docs), 7) and "puits_sans_offrande" not in hors
