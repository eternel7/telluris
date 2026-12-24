# tests/test_fil_personnel_mu.py
# Le fil personnel à Mu (dev/gen_fil_personnel_mu.py) : une réponse et une seule par raison de départ,
# fissure et retour de l'Hekla aux bons moments, contradiction d'Aélis sur les deux voies. Les docs sont
# REBÂTIS sur le dump le plus récent : l'état final est le même avant et après l'import (CLAUDE.md § 14 bis).

import glob
import importlib.util
import json
import os

import pytest

from utils import lint_dialogues, pnj

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("gen_fil_personnel_mu", os.path.join(RACINE, "dev", "gen_fil_personnel_mu.py"))
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)
G = F.G
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = {d["_id"]: d for d in F.generer(BASE)}


def _visibles(pid, noeud="accueil", reussies=(), actives=(), raison=None):
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "enigmes_resolues": set(),
				"passages": {}, "intro_raison": raison}
	return {c["id"] for c in pnj._choix_visibles(DOCS[pid], noeud, contexte)}


def test_dialogues_sains_et_generation_idempotente():
	for d in DOCS.values():
		assert not lint_dialogues.analyser_doc(d), d["_id"]
	assert {d["_id"]: d for d in F.generer(DOCS)} == DOCS


def test_les_raisons_sont_celles_de_l_intro():
	raisons = {r["id"] for d in BASE.values() if d.get("type") == "lieu"
			   for r in (d.get("intro") or {}).get("raisons") or []}
	assert raisons and raisons == set(F.REPONSES) - {None}


@pytest.mark.parametrize("raison", list(F.REPONSES))
def test_une_seule_reponse_par_raison(raison):
	vus = {c for c in _visibles(G.ECHIDNA, "qui", raison=raison) if c.startswith("envoie_")}
	assert vus == {f"envoie_{raison or 'aucune'}"}


def test_fissure_apres_cerbere_et_retour_apres_l_hekla():
	assert not {"fissure", "hekla"} & _visibles(G.ECHIDNA)
	assert not {"fissure", "hekla"} & _visibles(G.ECHIDNA, actives=[G.Q_PAROLE])
	apres = _visibles(G.ECHIDNA, reussies=[G.Q_PAROLE])
	assert "fissure" in apres and "hekla" not in apres
	assert "hekla" in _visibles(G.ECHIDNA, reussies=[G.Q_PAROLE, F.Q_HEKLA])


def test_aelis_contredit_sur_les_deux_voies():
	assert "gravure" in _visibles(G.AELIS_ANTRE, "reliques")
	assert "contredit" in _visibles(G.AELIS_ANTRE, "gravure")
	assert "contredit" not in _visibles(G.AELIS_MU)
	assert "contredit" in _visibles(G.AELIS_MU, reussies=[G.Q_PAROLE])


def test_la_quete_de_l_hekla_existe():
	"""Un id mal recopié masquerait le retour en silence (fail-closed)."""
	assert any(F.Q_HEKLA in json.dumps(d.get("services") or {}) for i, d in BASE.items() if i.startswith("pnj:"))


def test_le_mot_de_lucifer_reste_a_lucifer():
	assert "jet" not in " ".join(DOCS[G.ECHIDNA]["dialogue"]["noeuds"][k]["texte"] for k in
								 ["regle", "fissure", "hekla_question"] + [f"envoie_{r or 'aucune'}" for r in F.REPONSES])
