# tests/test_arene.py
# Arène rejouable (utils/arene.py) et combats du Colisée (dev/gen_combats_du_colisee.py) sur le dump le PLUS RÉCENT
# (glob, CLAUDE.md §20) : rang, un combat par jour de Telluris, affiches, grands jeux dans l'ordre, gains une seule
# fois, aucune dépouille, et la fosse de l'arc du Paradis jamais touchée.

import asyncio
import collections
import copy
import glob
import json
import os
import sys

import pytest
from fastapi import HTTPException

from models import character_stats
from utils import arene, calendrier, evenements_admin, journal, lint_dialogues

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	sys.path.insert(0, os.path.join(RACINE, "dev"))
	import gen_combats_du_colisee as G
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE)
	MONDE = dict(BASE, **{d["_id"]: d for d in LOT})
	ARENE = MONDE[G.ARENE]


@pytest.fixture(autouse=True)
def _horloge(monkeypatch):
	monkeypatch.setattr(character_stats, "CALENDRIER_ORIGINE", 0)
	monkeypatch.setattr(character_stats, "CALENDRIER_HEURES_PAR_JOUR", 2.0)


def instant(mois, jour, annee=3):
	return int(((annee - 1) * 360 + (mois - 1) * 30 + (jour - 1)) * 2 * 3600 + 3600)


def _de(rang, cite=None):
	return {"rangs_guilde": {cite or G.ROME: rang}}


# ─── Règles pures ───────────────────────────────────────────────────────────────────────

def test_son_rang_et_tous_ceux_d_en_dessous():
	rangs = lambda c: [a["rang"] for a in arene.affiches_ouvertes(c, ARENE, 5)]
	assert rangs(_de("C")) == ["C", "D", "E", "F"]
	assert rangs(_de("A", G.LUTECIA)) == ["A", "B", "C", "D", "E", "F"]
	assert rangs({"rangs_guilde": {G.ROME: "E", G.LUTECIA: "B"}})[0] == "B"
	assert rangs(_de("S+"))[0] == "A"                       # les combats ordinaires s'arrêtent à A
	assert rangs({}) == rangs(_de("A", "lieu:auxerre")) == []  # inconnu ici : jamais le F de repli


def test_l_affiche_est_la_meme_toute_la_journee_et_tourne():
	assert arene.affiches_du_jour(ARENE, 5) == arene.affiches_du_jour(ARENE, 5)
	for rang in "FEDCBA":
		vues = {a["id"] for j in range(200) for a in arene.affiches_du_jour(ARENE, j) if a["rang"] == rang}
		assert vues == {a["id"] for a in ARENE["affiches"] if a["rang"] == rang}, rang


def test_un_combat_par_jour_de_telluris():
	c = _de("F")
	arene.noter_combat(c, G.ARENE, 5)
	assert arene.deja_combattu(c, G.ARENE, 5) and not arene.deja_combattu(c, G.ARENE, 6)


def test_les_renforts_suivent_le_groupe():
	a = arene.affiches_du_jour(ARENE, 5)[-1]
	total = lambda n: sum(arene.salle_de(a, n)["battle_maps"][0]["composition"].values())
	assert total(0) == total(1) == sum(a["composition"].values())
	assert total(2) == total(0) + 1 and total(4) == total(0) + 2


def test_grands_jeux_du_4_au_19_septembre_et_au_rang_minimum():
	events = [MONDE[G.E_JEUX]]
	edition = lambda *q, forces=frozenset(): arene.edition_des_jeux(ARENE, events, instant(*q), forces)
	assert edition(9, 3) is None and edition(9, 20) is None
	assert edition(9, 4) == edition(9, 19) == f"{G.E_JEUX}@3"
	assert edition(1, 1, forces={G.E_JEUX}) == f"{G.E_JEUX}@3"   # banc 🧪
	assert arene.etape_des_jeux(_de("C"), ARENE, edition(9, 4)) is None
	assert arene.etape_des_jeux(_de("B"), ARENE, edition(9, 4)) == 0


def test_les_etapes_dans_l_ordre_puis_la_bete_de_l_annee():
	c, ed = _de("B"), f"{G.E_JEUX}@3"
	etapes = ARENE["jeux"]["etapes"]
	assert [e[0]["rang"] for e in etapes] == ["B", "A", "S", "S+"]
	for i in range(len(etapes)):
		assert arene.etape_des_jeux(c, ARENE, ed) == i
		gain = arene.noter_victoire(c, {"id": G.ARENE, "bourse": 1, "jeux": {"edition": ed, "etape": i}})
		assert gain["premiere"] is (i == 0)
	assert arene.etape_des_jeux(c, ARENE, ed) is None and arene.etapes_gagnees(c, ARENE, ed) == len(etapes)
	assert arene.etape_des_jeux(c, ARENE, f"{G.E_JEUX}@4") == 0   # l'édition suivante repart du début
	betes = {arene.affiche_des_jeux(ARENE, f"{G.E_JEUX}@{a}", 3)["id"] for a in range(1, 1 + len(etapes[3]))}
	assert betes == {a["id"] for a in etapes[3]}


# ─── Contenu ────────────────────────────────────────────────────────────────────────────

def test_le_contenu_est_jouable():
	assert arene.fautes(ARENE, MONDE.get) == [] and calendrier.fautes_event(MONDE[G.E_JEUX]) == []
	assert evenements_admin.manques(MONDE[G.E_JEUX], MONDE.get, lambda f: os.path.isfile(
		os.path.join(G.RES, "towns", f)), set()) == []
	assert {a["rang"] for a in ARENE["affiches"]} == set("FEDCBA")
	bilan = lint_dialogues.analyser([MONDE[G.SPICULUS]])
	assert not bilan["erreurs"] and not bilan["avertissements"]


def test_la_carte_d_eau_est_d_un_seul_tenant():
	d = MONDE[G.EAU]
	assert (d["dimensions"]["y"], d["dimensions"]["x"]) == (len(d["cells"]), len(d["cells"][0]))
	assert len({len(r) for r in d["cells"]}) == 1
	sec = {(x, y) for y, r in enumerate(d["cells"]) for x, v in enumerate(r) if v == 1}
	vu, pile = set(), [next(iter(sec))]
	while pile:
		x, y = pile.pop()
		if (x, y) in sec and (x, y) not in vu:
			vu.add((x, y))
			pile += [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
	assert vu == sec                                       # barques et île comprises, sans se mouiller


def test_la_quete_du_pape_reste_intacte():
	avant, apres = BASE[G.SPICULUS], MONDE[G.SPICULUS]
	assert apres["services"]["acces"] == avant["services"]["acces"] and apres["services"]["don"] == avant["services"]["don"]
	for nid, n in avant["dialogue"]["noeuds"].items():
		if nid != "accueil":
			assert apres["dialogue"]["noeuds"][nid] == n
	ids = [c["id"] for c in apres["dialogue"]["noeuds"]["accueil"]["choix"]]
	assert [c["id"] for c in avant["dialogue"]["noeuds"]["accueil"]["choix"]] == [
		i for i in ids if i in {c["id"] for c in avant["dialogue"]["noeuds"]["accueil"]["choix"]}]
	assert len(ids) == len(set(ids))
	assert not any(d["_id"].startswith("donjon:") for d in LOT)   # sinon la fosse servirait de repaire de secours


def test_rejouer_apres_import_ne_sort_rien():
	assert G.delta(G.generer(MONDE), MONDE) == []


# ─── Parcours réel : dialogue → combat → fin ────────────────────────────────────────────

@pytest.fixture
def jeu(monkeypatch):
	"""Le vrai routeur et le vrai moteur sur une base en mémoire."""
	import routers.pnj as rp
	from utils import combat
	base = dict(MONDE)
	perso = {"_id": "character:x", "type": "character", "user_id": "u", "nom": "Test", "lieu": G.COLISEE, "level": 30, "xp": 0,
			 "race": "humain", "voc": "guerrier", "sex": "m", "rangs_guilde": {G.ROME: "B"}, "inventaire": [], "slots": {},
			 "caracteristiques_standard": {}, "caracteristiques_current": {k: 60 for k in (
				 "For", "End", "Vit", "Dex", "Int", "Vol", "Cha", "Per", "F", "E", "V", "D", "I", "C", "P")},
			 "currentPV": 900, "currentPM": 10, "or": 0, "argent": 0, "cuivre": 0,
			 "pnj_present": {"lieu": G.COLISEE, "characters": [G.SPICULUS]}}
	base[perso["_id"]] = perso

	def get(i):
		return copy.deepcopy(base.get(i))

	def save(d):
		base[d["_id"]] = copy.deepcopy(d)
		return d

	def find(q=None, *a, **k):
		return [copy.deepcopy(d) for d in base.values()
				if all(d.get(c) == v for c, v in (q or {}).items() if not isinstance(v, dict) and not c.startswith("$"))]

	for m in list(sys.modules.values()):
		if getattr(m, "__name__", "").split(".")[0] in ("utils", "routers", "db"):
			for nom, f in (("get_doc", get), ("save_doc", save), ("find_docs", find)):
				if hasattr(m, nom):
					monkeypatch.setattr(m, nom, f)
	monkeypatch.setattr(rp, "get_selected_character", lambda u: get("character:x"))
	monkeypatch.setattr(rp, "resolve_first_turns", lambda c: None)
	monkeypatch.setattr(rp.quetes, "now_epoch", lambda: horloge.t)
	horloge = collections.namedtuple("H", "")
	horloge.t = instant(5, 1)

	class Jeu:
		pass
	j = Jeu()
	j.base, j.horloge, j.combat = base, horloge, combat
	j.parler = lambda noeud, choix, **k: asyncio.run(rp.pnj_dialogue_choix(
		{"_id": "u"}, {"noeud": noeud, "choix_id": choix, "pnj_id": G.SPICULUS, **k}))
	j.perso = lambda: base["character:x"]

	def gagner(cid, status="victoire"):
		c = get(cid)
		c["status"], c["xp_gagnee"] = status, 10
		for m in c["monstres"]:
			m["vivant"] = False
		assert combat.finalize_combat(c) is True
		save(c)
		assert combat.finalize_combat(get(cid)) is False    # rejouée par /play : rien de plus
		return c
	j.gagner = gagner
	return j


def _labels(reponse):
	return [c["label"] for c in reponse["noeud"]["choix"] if c.get("rejouer")]


def test_parcours_d_un_combat_ordinaire(jeu):
	r = jeu.parler("accueil", "combattre")
	assert [l.split()[2] for l in _labels(r)] == ["B", "C", "D", "E", "F"]
	rejoue = next(c for c in r["noeud"]["choix"] if c.get("rejouer"))["rejouer"]
	r = jeu.parler("affiches", "combat", saisie=rejoue["saisie"])
	c = jeu.base[r["combat_id"]]
	assert "salle_gardee" not in c and c["arene"]["affiche"] == rejoue["saisie"]
	assert c["arene"]["bourse"] == round(sum(m["xp_reward"] for m in c["monstres"]) * character_stats.ARENE_CUIVRE_PAR_XP) > 0
	with pytest.raises(HTTPException):
		jeu.parler("affiches", "combat", saisie=rejoue["saisie"])   # le jour est pris : le choix n'est plus offert
	fini = jeu.gagner(r["combat_id"])
	assert fini["butin_disponible"] == [] and fini["arene"]["gain"]["souvenir"] is None
	from utils.characters import money_to_cuivre
	assert money_to_cuivre(jeu.perso()) == c["arene"]["bourse"]
	from utils.characters import victoire_acquise
	assert not victoire_acquise(jeu.perso(), G.SABLE)      # la fosse du pape reste à faire
	jeu.horloge.t += 2 * 3600
	assert _labels(jeu.parler("accueil", "combattre"))


def test_une_affiche_au_dessus_de_son_rang_est_refusee(jeu):
	haut = next(a["id"] for a in ARENE["affiches"] if a["rang"] == "A")
	r = jeu.parler("affiches", "combat", saisie=haut)
	assert "combat_id" not in r and r["noeud"]["id"] == "arene_refus" and "arenes" not in jeu.perso()


def test_defaite_les_nettoyeurs_et_rien_au_sac(jeu):
	saisie = next(c for c in jeu.parler("accueil", "combattre")["noeud"]["choix"] if c.get("rejouer"))["rejouer"]["saisie"]
	fini = jeu.gagner(jeu.parler("affiches", "combat", saisie=saisie)["combat_id"], "defaite")
	assert "nettoyeurs" in fini["arene"]["texte_defaite"] and "gain" not in fini["arene"]
	assert jeu.perso()["currentPV"] == 1 and jeu.perso()["cuivre"] == 0


def test_parcours_des_grands_jeux(jeu):
	jeu.horloge.t = instant(9, 4)
	assert "petit dragon" in jeu.parler("accueil", "grands_jeux")["noeud"]["texte"]
	fini = jeu.gagner(jeu.parler("grands_jeux", "entrer_jeux")["combat_id"])
	assert fini["arene"]["gain"]["souvenir"] == MONDE[G.SOUVENIR]["nom"]
	assert [r["item"] for r in jeu.perso()["inventaire"]] == [G.SOUVENIR]
	assert ["grands jeux" in e["texte"] for e in journal.entrees_de(jeu.perso())] == [True]
	rel = [d for d in jeu.base.values() if d.get("type") == "relation" and d.get("_id") not in MONDE]
	assert len(rel) == 1 and "rome" in rel[0]["_id"]
	# Le lendemain : l'étape suivante, sans second souvenir.
	jeu.horloge.t = instant(9, 5)
	fini = jeu.gagner(jeu.parler("grands_jeux", "entrer_jeux")["combat_id"])
	assert fini["arene"]["jeux"]["etape"] == 1 and fini["arene"]["gain"]["souvenir"] is None
	assert len(jeu.perso()["inventaire"]) == 1


def test_toutes_les_affiches_ont_leurs_betes_et_les_placent(jeu):
	profils = [d for d in MONDE.values() if d.get("type") == "profil"]
	toutes = ARENE["affiches"] + [a for e in ARENE["jeux"]["etapes"] for a in e]
	for a in toutes:
		for nb in (0, 4):
			m = arene.monstres_de(a, profils, nb, MONDE.get, jeu.combat.instantiate_monsters)
			attendu = arene.salle_de(a, nb)["battle_maps"][0]["composition"]
			assert collections.Counter(x["espece_id"] for x in m) == attendu, a["id"]
			assert all(jeu.combat._butin_du_monstre(dict(x, vivant=False)) == [] for x in m)
		c = jeu.combat.create_combat_doc(copy.deepcopy(jeu.perso()), m, [], "", battle_map=copy.deepcopy(MONDE[a["lieu"]]),
										 compagnons=[], montures=[], proteges=[])
		assert all(MONDE[a["lieu"]]["cells"][x["pos"]["y"]][x["pos"]["x"]] >= 1 for x in c["monstres"] + c["joueurs"]), a["id"]
