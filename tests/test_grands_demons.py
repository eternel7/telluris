# tests/test_grands_demons.py
# Les grands démons de l'Enfer (dev/gen_grands_demons.py) : onze zones facultatives, onze démons à qui l'on parle avant de
# les défier, à terre puis de retour, une pièce qui tombe s'ils la portent, les voix d'en bas pour Aélis, le passage de Jumièges.
# Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md § 20), vrais avant comme après l'import (§ 14 bis).

import glob
import importlib.util
import json
import os
import re

import pytest

from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree
from utils import acces, capacites_monstre, characters, combat, lint_dialogues, pnj, variantes_monstre

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen("gen_grands_demons")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Rangs INJECTÉS (la mesure réelle remplace `db.config.get_doc` dans tout le process) : la valeur n'importe pas ici.
RANGS = {"espece:" + s: "B" for s in (*G.M.NOUVELLES, *G.H.M.NOUVELLES)}

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE, lambda docs: RANGS)
	DOCS = VueGeneree(BASE, LOT)
	MONDE = {**BASE, **{d["_id"]: d for d in LOT}}

DEMONS = sorted(G.GARDIENS)


def _ok(perso, conditions):
	return acces.clauses_remplies(perso, conditions, MONDE.get)


def _perso(reussies=(), victoires=(), visites=(), passages=None, gardes=None):
	return {"quetes_actives": [], "quetes_terminees": [{"id": q, "echec": False} for q in reussies],
			"battle_maps_gagnees": list(victoires), "lieux_visites": list(visites), "passages": passages or {},
			"gardes_levees": gardes or {}, "inventaire": []}


def _choix(pid, noeud="accueil", **contexte):
	ctx = {"quetes_actives": set(), "quetes_reussies": set(), "flags": {}, "enigmes_resolues": set(), "passages": {},
		   "intro_raison": None}
	ctx.update(contexte)
	return {c["id"] for c in pnj._choix_visibles(MONDE[pid], noeud, ctx)}


# ── Contrôles du générateur ─────────────────────────────────────────────────────

def test_le_generateur_ne_produit_aucune_faute():
	assert G.controler(LOT, BASE) == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for d in LOT:
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_aucune_scene_coupee():
	monde = list({**BASE, **dict(DOCS)}.values())
	assert lint_dialogues.fautes_scenes_coupees(monde, ids=set(dict(DOCS))) == []


def test_les_libelles_des_connexions_sont_a_l_endroit():
	assert libelles_inverses([d for d in LOT if d.get("type") == "connection"], MONDE) == []


def test_toutes_les_clauses_sont_du_vocabulaire_des_barrieres():
	for d in LOT:
		for b in [(d.get("acces") or {}).get("conditions") or []] + [
				e.get("conditions") or [] for e in d.get("pnj") or [] if isinstance(e, dict)]:
			assert acces.conditions_invalides({"acces": {"conditions": b}}) == [], d["_id"]


def test_regeneration_idempotente():
	relu = dict(BASE, **{d["_id"]: dict(d, _rev="1-x") for d in LOT})
	regen = {d["_id"]: d for d in G.generer(relu, lambda docs: RANGS)}
	assert all(DOCS[i] == d for i, d in regen.items())


def _sans_ordre(doc):
	"""Chaque générateur repose SES choix en fin de liste : l'ordre du menu de Lucifer peut tourner, rien ne se perd."""
	doc = json.loads(json.dumps(doc))
	for n in ((doc.get("dialogue") or {}).get("noeuds") or {}).values():
		n["choix"] = sorted(n.get("choix") or [], key=lambda c: c["id"])
	return doc


def test_rejouer_l_hekla_et_le_paradis_ne_defait_rien_ici():
	relu = dict(BASE, **{d["_id"]: dict(d, _rev="1-x") for d in LOT})
	for nom in ("gen_quetes_de_l_hekla", "gen_quetes_du_paradis"):
		for d in _gen(nom).generer(relu, lambda docs: RANGS):
			if d["_id"] in {x["_id"] for x in LOT}:
				assert _sans_ordre(d) == _sans_ordre(G.sans_rev(relu[d["_id"]])), (nom, d["_id"])


def test_les_lieux_relus_ne_changent_que_par_leur_presence():
	for lid, pid, *_ in G.TEMOINS_EN_BASE:
		avant, apres = G.sans_rev(BASE[lid]), dict(DOCS[lid])
		assert {k: v for k, v in apres.items() if k != "pnj"} == {k: v for k, v in avant.items() if k != "pnj"}, lid
		assert [e for e in apres["pnj"] if e["character"] != pid] == [e for e in avant["pnj"] if e["character"] != pid], lid


# ── Les zones ───────────────────────────────────────────────────────────────────

def test_chaque_zone_est_facultative_et_peuplee_du_bestiaire():
	liens = [d for d in MONDE.values() if d.get("type") == "connection"]
	for zone, *_ in G.ZONES:
		doc = MONDE[zone]
		assert not doc.get("acces"), zone
		assert doc["rencontres"] and all(r["espece"] in MONDE for r in doc["rencontres"]), zone
		voisins = {n["lieu"] for d in liens for n in d["nodes"] if zone in {m["lieu"] for m in d["nodes"]}} - {zone}
		# Un cul-de-sac : la seule issue ramène à la carte d'où l'on vient — sauf l'église, qui a sa seconde porte.
		assert len(voisins) == (2 if zone == G.CHOEUR else 1), zone


def test_les_portes_ajoutees_s_atteignent_a_pied_sur_les_cartes_en_base():
	"""La case de la porte est sur le sol où débouche au moins une autre porte de la carte."""
	liens = [d for d in MONDE.values() if d.get("type") == "connection"]
	for zone, _i, _g, _e, source, case, *_ in G.ZONES:
		cells = G.H.grille_de(MONDE, source)["cells"]
		pied = G._atteignables(cells, case)
		autres = [tuple(n["pos"]) for d in liens for n in d["nodes"] if n["lieu"] == source and tuple(n["pos"]) != case]
		assert cells[case[1]][case[0]] == 1 and any(p in pied for p in autres), (zone, source)
		assert case not in autres, (zone, source)


def test_jumieges_ne_mene_en_bas_qu_a_qui_connait_deja_le_choeur():
	conditions = MONDE[G.PORTAIL]["acces"]["conditions"]
	assert not _ok(_perso(), conditions)
	assert _ok(_perso(visites=[G.CHOEUR]), conditions)
	voisins = {n["lieu"] for d in LOT if d.get("type") == "connection" for n in d["nodes"]
			   if G.PORTAIL in {m["lieu"] for m in d["nodes"]}}
	assert voisins == {G.PORTAIL, G.CHOEUR, G.ABBAYE}


# ── Les démons ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cle", DEMONS)
def test_un_demon_se_defie_tombe_puis_revient(cle):
	sid, zone, pid, compo, *_ = G.GARDIENS[cle]
	assert compo["espece:" + cle] == 1
	entrees = [e for e in MONDE[zone]["pnj"] if e["character"] == pid]
	debout, a_terre = entrees
	neuf = _perso(passages={zone: 1})
	assert _ok(neuf, debout["conditions"]) and not _ok(neuf, a_terre["conditions"])
	# Vaincu dans cette visite : la seconde entrée, et elle seule.
	vaincu = _perso(victoires=[sid], passages={zone: 1})
	assert characters.noter_garde_levee(vaincu, sid, zone)
	assert not _ok(vaincu, debout["conditions"]) and _ok(vaincu, a_terre["conditions"])
	assert not _ok(vaincu, MONDE[sid]["acces"]["conditions"])
	# Visite suivante : il a repris son poste, et se redéfie.
	revenu = dict(vaincu, passages={zone: 2})
	assert _ok(revenu, debout["conditions"]) and not _ok(revenu, a_terre["conditions"])
	assert _ok(revenu, MONDE[sid]["acces"]["conditions"])


@pytest.mark.parametrize("cle", DEMONS)
def test_la_revelation_d_un_demon(cle):
	pid = G.GARDIENS[cle][2]
	doc = MONDE[pid]
	depart = lambda **f: pnj.noeud_depart_effectif(doc, 0, {"flags": f})  # noqa: E731
	assert depart() == "accueil"
	assert depart(acces_vaincu=True, acces_a_terre=True) == "terre"
	assert depart(acces_vaincu=True, acces_a_terre=False) == "retour"
	# Une révélation, à un seul des deux moments, et jamais avant la victoire. L'objet, lui, ne se donne pas.
	assert len([n for n in ("terre", "retour") if "revelation" in _choix(pid, n)]) == 1
	assert "revelation" not in _choix(pid) | _choix(pid, "parler")
	assert "don" not in doc["services"]


@pytest.mark.parametrize("cle", DEMONS)
def test_la_piece_d_un_demon_est_tiree_contre_des_rivales_et_tombe_si_elle_est_portee(cle, monkeypatch):
	import random
	piece, espece = "item:" + G.PIECES[cle], MONDE["espece:" + cle]
	grade = G.GARDIENS[cle][4]
	profils = [d for d in MONDE.values() if d.get("type") == "profil" and d.get("niveau") == grade]
	monkeypatch.setattr(combat, "get_doc", MONDE.get)
	monkeypatch.setattr(variantes_monstre, "variante_pour", lambda base, *a, **k: base)
	random.seed(22)
	portes = [combat.roll_monster_equipment(espece, profils[i % len(profils)], False) for i in range(600)]
	avec = [s for s in portes if piece in s.values()]
	assert avec and len(avec) < len(portes)
	# Sans elle, une rivale tient parfois l'emplacement.
	slots = set(MONDE[piece]["slots"])
	assert any(slots & set(s) for s in portes if piece not in s.values())
	butin = lambda s: {l["item_id"] for l in combat._objets_payload({"id": "m", "slots": s})}  # noqa: E731
	assert piece in butin(avec[0])
	assert all(piece not in butin(s) for s in portes if piece not in s.values())


@pytest.mark.parametrize("cle", DEMONS)
def test_un_demon_se_sert_du_pouvoir_de_sa_piece(cle, monkeypatch):
	piece = "item:" + G.PIECES[cle]
	monkeypatch.setattr(combat, "get_doc", MONDE.get)
	monkeypatch.setattr(characters, "get_doc", MONDE.get)
	monkeypatch.setattr(combat, "find_docs", lambda *a, **k: [])
	monkeypatch.setattr(combat, "roll_monster_equipment", lambda *a, **k: {MONDE[piece]["slots"][0]: piece})
	for profil in (d for d in MONDE.values() if d.get("type") == "profil" and d.get("niveau") == G.GARDIENS[cle][4]):
		snap = combat.build_monster_snapshot(MONDE["espece:" + cle], profil, 0, calculer_xp=False)
		pouvoirs = [c for c in capacites_monstre.actives_du_monstre(snap, MONDE.get) if c.get("pouvoir_de")]
		assert [c["id"] for c in pouvoirs] == [MONDE[piece]["competences"][0]["id"]], profil["_id"]
		assert pouvoirs[0]["cout_pm"] <= snap["currentPM"], profil["_id"]


def test_les_pieces_sont_a_contrepartie_et_a_pouvoir_existant():
	pieces = [MONDE["item:" + G.PIECES[c]] for c in DEMONS]
	produits = {r.get("item_produit") for r in MONDE.values() if r.get("type") == "recette"}
	for o in pieces:
		assert o["_id"] not in produits, o["_id"]
		assert min(o["bonus"].values()) < 0 or o.get("bonus_pv", 0) < 0, o["_id"]
		assert o["competences"] and all(c["id"] in MONDE for c in o["competences"]), o["_id"]


def test_belial_a_un_feuillet_pour_chaque_raison_de_partir():
	pid = G.GARDIENS["belial"][2]
	communs = _choix(pid)
	raisons = {r["id"] for d in MONDE.values() if d.get("type") == "lieu" for r in (d.get("intro") or {}).get("raisons") or []}
	assert raisons
	for r in raisons:
		assert _choix(pid, intro_raison=r) - communs == {r}, r


# ── Les voix d'en bas ───────────────────────────────────────────────────────────

def test_les_temoins_suffisent_et_ne_parlent_que_pendant_la_quete():
	assert len(G.TEMOINS) > G.TEMOIGNAGES_DEMANDES
	postes = {e["character"] for d in LOT if d.get("type") == "lieu" for e in d.get("pnj") or []}
	for pid in G.TEMOINS:
		assert pid in postes
		assert MONDE[pid]["services"]["don"]["item"] == G.TEMOIGNAGE and MONDE[pid]["services"]["don"]["une_fois"]
		assert "acces" not in MONDE[pid]["services"]
		assert "temoigner" not in _choix(pid, flags={"don_recu": False})
		assert "temoigner" in _choix(pid, quetes_actives={G.Q_VOIX}, flags={"don_recu": False})
		assert "temoigner" not in _choix(pid, quetes_actives={G.Q_VOIX}, flags={"don_recu": True})


def test_une_seule_aelis_au_seuil():
	entrees = {e["character"]: e for e in MONDE[G.SEUIL]["pnj"]}
	avant, apres = _perso(), _perso(reussies=[G.Q_DESCENTE])
	assert _ok(avant, entrees[G.AELIS]["conditions"]) and not _ok(avant, entrees[G.AELIS_VOIX]["conditions"])
	assert not _ok(apres, entrees[G.AELIS]["conditions"]) and _ok(apres, entrees[G.AELIS_VOIX]["conditions"])


def test_lucifer_ne_parle_d_un_seigneur_qu_a_qui_l_a_approche():
	neufs = {"seigneur_" + p[0] for p in G.PAROLES_DE_LUCIFER}
	assert not neufs & _choix(G.LUCIFER)
	assert "seigneur_belial" in _choix(G.LUCIFER, passages={G.LOGE: 1})
	assert "seigneur_voix" in _choix(G.LUCIFER, quetes_reussies={G.Q_VOIX})


# ── Le ton ──────────────────────────────────────────────────────────────────────

def test_personne_ne_nomme_les_grigori_ni_n_accorde_le_personnage():
	"""Chacun donne sa version, aucune ne tranche ; l'aventurier reste au neutre."""
	accorde = re.compile(r"[Vv]ous êtes (?:trop |déjà |bien |si )*(?:\w+é|venu|seul|fou|perdu|mort)\b(?! dossier)")
	for d in LOT:
		if d.get("type") != "pnj" or d["_id"] in G.RELUS:
			continue
		for i, n in d["dialogue"]["noeuds"].items():
			assert not re.search(r"grigori|azaz|shemi|nephil|joueur", n["texte"], re.I), (d["_id"], i)
			assert not accorde.search(n["texte"]), (d["_id"], i)
