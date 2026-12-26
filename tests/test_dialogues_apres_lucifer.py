# tests/test_dialogues_apres_lucifer.py
# L'Enfer avant / après Lucifer (dev/gen_dialogues_apres_lucifer.py) : les questions que la descente rend caduques
# s'effacent, chaque PNJ de l'Enfer réagit à qui en revient.
# Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md § 20), vrais avant comme après l'import (§ 14 bis).

import copy
import glob
import importlib.util
import json
import os
import re

import pytest

from utils import lint_dialogues, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen("gen_dialogues_apres_lucifer")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	LOT = G.generer(BASE)
	MONDE = {**BASE, **{d["_id"]: d for d in LOT}}

# Retouchés ensuite par dev/gen_ressorts_emotionnels.py (préfixe `re_`).
RESSORTS = {"pnj:ombre_d_elise"}
# Sæmundr reste chez lui (Akureyri) : adapté, mais hors de la forteresse.
FORTERESSE = "lieu:forteresse_de_l_hekla"
# Hors sujet : Lucifer lui-même, l'Aélis des témoins (présente seulement APRÈS la descente), le Paradis (au-delà).
SANS_REPLIQUE = {"pnj:lucifer", "pnj:aelis_de_montfaucon_hekla_temoins", "pnj:gabriel", "pnj:raphael", "pnj:uriel",
				 "pnj:michel"}


def _choix(pid, noeud, descendu, flags=None, reussies=(), actives=()):
	ctx = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags or {}, "enigmes_resolues": set(),
		   "passages": {G.COCYTE: 1} if descendu else {}, "intro_raison": None}
	return {c["id"]: c for c in pnj._choix_visibles(MONDE[pid], noeud, ctx)}


def test_lucifer_est_toujours_la_ou_l_on_compte_les_passages():
	entrees = [e for e in BASE[G.COCYTE]["pnj"] if e["character"] == "pnj:lucifer"]
	assert [(e["probabilite"], e.get("conditions") or []) for e in entrees] == [(1, [])]


def test_qu_y_a_t_il_derriere_la_porte_ne_se_demande_plus_apres():
	"""L'exemple de l'Auteur (23/12), par l'une et l'autre épreuve."""
	for q in ("quete:chasse_au_malebranche", "quete:le_demon_qui_ment"):
		avant = {c["label"] for c in _choix("pnj:saemundr_hekla", "accueil", False, reussies={q}).values()}
		apres = {c["label"] for c in _choix("pnj:saemundr_hekla", "accueil", True, reussies={q}).values()}
		assert "« Qu'y a-t-il derrière la porte ? »" in avant
		assert "« Qu'y a-t-il derrière la porte ? »" not in apres
		assert "« J'ai vu pour qui les geôliers travaillent. »" in apres - avant


@pytest.mark.parametrize("pid,nid,cid", G.CADUQUES)
def test_une_question_caduque_se_ferme_sans_perdre_sa_condition(pid, nid, cid):
	c = next(c for c in MONDE[pid]["dialogue"]["noeuds"][nid]["choix"] if c["id"] == cid)
	assert c["condition"]["passages"] == G.AVANT
	origine = next(c for c in BASE[pid]["dialogue"]["noeuds"][nid]["choix"] if c["id"] == cid).get("condition") or {}
	assert {k: v for k, v in origine.items() if k != "passages"} == {k: v for k, v in c["condition"].items() if k != "passages"}


@pytest.mark.parametrize("pid,parents,cid,options", [(r[0], r[1], r[2], r[6]) for r in G.REPLIQUES])
def test_une_replique_d_apres_ne_s_ouvre_qu_apres(pid, parents, cid, options):
	cond = options.get("condition") or {}
	flags = {k: v for k, v in cond.items() if isinstance(v, bool)}
	for nid in parents:
		assert cid not in _choix(pid, nid, False, flags)
		assert cid in _choix(pid, nid, True, flags), (pid, nid)


def test_chaque_pnj_de_l_enfer_reagit():
	postes = {e["character"] for d in BASE.values() if d.get("type") == "lieu"
			  and FORTERESSE in (d["_id"], d.get("lieu_parent")) for e in d.get("pnj") or []}
	assert "pnj:charon" in postes
	assert postes - SANS_REPLIQUE - {r[0] for r in G.REPLIQUES} == set()


def test_aelis_propose_toujours_la_descente_une_seule_fois():
	"""Descendre sans avoir pris sa quête ne la ferme pas : une seule des deux offres à la fois."""
	for descendu, attendu in ((False, "offre"), (True, "offre_fond")):
		vus = _choix("pnj:aelis_de_montfaucon_hekla", "accueil", descendu, {"apport_offert": True})
		assert {"offre", "offre_fond"} & set(vus) == {attendu}
	accepter = MONDE["pnj:aelis_de_montfaucon_hekla"]["dialogue"]["noeuds"]["offre_fond"]["choix"][0]
	assert accepter["action"] == {"service": "apport", "op": "accepter"}


def test_les_ailes_du_gardien_enchaine_se_montrent_encore():
	"""La réplique de Charisme vivait sous la question devenue caduque."""
	ids = [c["id"] for c in MONDE["pnj:gardien_enchaine"]["dialogue"]["noeuds"]["vu_lucifer"]["choix"]]
	assert ids == ["cha_montrer", "ok"]


def test_aucune_faute_de_dialogue():
	rapport = lint_dialogues.analyser([MONDE[p] for p in G.PNJ])
	assert (rapport["erreurs"], rapport["avertissements"]) == (0, 0), rapport["trouvailles"]


def test_regeneration_idempotente():
	assert G.generer(MONDE) == []
	for pid in G.PNJ:
		assert G.adapter(copy.deepcopy(MONDE[pid])) == MONDE[pid]


def test_rejouer_l_hekla_le_paradis_et_les_grands_demons_garde_l_adaptation():
	# Les traces d'Asmodée vivent dans la source des grands démons : le monde comparé les porte, importées ou non.
	monde = {**MONDE, **{d["_id"]: d for d in _gen("gen_traces_d_asmodee").generer(MONDE)}}
	for nom in ("gen_quetes_de_l_hekla", "gen_quetes_du_paradis", "gen_grands_demons"):
		mod = _gen(nom)
		vus = [d for d in mod.generer(monde, lambda docs: {d["_id"]: "B" for d in docs}) if d["_id"] in G.PNJ]
		assert vus
		for d in vus:
			attendu = copy.deepcopy({k: v for k, v in monde[d["_id"]].items() if k != "_rev"})
			if d["_id"] in RESSORTS:   # une fois ce lot importé, ses scènes s'ajoutent à l'arbre rejoué
				_gen("gen_ressorts_emotionnels").nettoyer(attendu)
			_gen("gen_orientation_gizurr").nettoyer(attendu)   # posé après ces lots, à rejouer après eux
			assert d == attendu, (nom, d["_id"])


def test_le_joueur_reste_au_neutre():
	accorde = re.compile(r"[Vv]ous (?:êtes|n'êtes pas) (?:trop |déjà |bien |si )*(?:\w+é|venu|sûr|seul|descendu|revenu)\b"
						 r"|êtes-vous \w+é\b|[Jj]e suis (?:\w+é|venu|descendu|revenu)\b")
	for r in G.REPLIQUES:
		assert not accorde.search(r[3] + " " + (r[4] or "")), r[:3]
