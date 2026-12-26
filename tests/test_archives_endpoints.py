# tests/test_archives_endpoints.py — routers/archives.py : livre sous la main, voix bornée, échange rejoué, sortie.
import copy

import pytest
from fastapi import HTTPException

import routers.archives as R
import routers.user as RU
from dev import gen_archives_akashiques as G
from tests.test_archives import MONDE, perso
from utils import archives as A, archives_blanc as B, lore_audio

MOI = {"_id": "user:u"}


@pytest.fixture
def jeu(monkeypatch):
	"""Le vrai monde (dump + lot), un personnage en mémoire ; `jeu.refus = True` : sauvegarde en conflit."""
	class Jeu:
		perso, refus = None, False

		def poser(self, lieu, x, y, **k):
			self.perso = {**perso([A.CONVOI], passages={A.AUBERGE_MILO: 1}, intro={"raison": "exil"}, voc="guerrier"),
						  "lieu": lieu, "position": {"x": x, "y": y}, **k}
			return self
	j = Jeu()

	def sauver(doc):
		if j.refus:
			return None
		j.perso = copy.deepcopy(doc)
		return doc
	monkeypatch.setattr(R, "get_selected_character", lambda u: copy.deepcopy(j.perso))
	monkeypatch.setattr(R, "save_doc", sauver)
	monkeypatch.setattr(R, "get_doc", lambda i: copy.deepcopy(MONDE.get(i)))
	monkeypatch.setattr(R, "find_docs", lambda *a, **k: [])
	return j


def refuse(code, fn, *a):
	with pytest.raises(HTTPException) as e:
		fn(*a)
	assert e.value.status_code == code


def test_un_livre_ne_s_ouvre_que_devant_son_rayon(jeu):
	jeu.poser(G.LUI, 2, 4)
	ici = R.archives_lire(MOI, {"livre": "p:Le départ"})
	assert ici["livre"]["blocs"] and jeu.perso["archives"]["lus"] == ["p:Le départ"]
	assert ici["archives"]["livres"][0]["lu"] and ici["livre"]["qui"]["prenom"] == "Ana"
	refuse(404, R.archives_lire, MOI, {"livre": A.DERNIER})
	jeu.poser(G.LUI, 1, 6)
	refuse(404, R.archives_lire, MOI, {"livre": "p:Le départ"})
	jeu.poser("lieu:auxerre", 2, 4)
	refuse(403, R.archives_lire, MOI, {"livre": "p:Le départ"})
	refuse(401, R.archives_lire, None, {})


def test_un_livre_ne_s_emporte_que_lu(jeu):
	jeu.poser(G.LUI, 2, 4)
	refuse(422, R.archives_emporter, MOI, {"livre": "p:Le départ"})
	R.archives_lire(MOI, {"livre": "p:Le départ"})
	assert R.archives_emporter(MOI, {"livre": "p:Le départ"}) == {"emporte": True}
	assert R.archives_emporter(MOI, {"livre": "p:Le départ"}) == {"emporte": False}


def test_un_conflit_de_sauvegarde_se_dit(jeu):
	jeu.poser(G.LUI, 2, 4).refus = True
	refuse(409, R.archives_lire, MOI, {"livre": "p:Le départ"})
	jeu.poser(G.BLANC, G.SEUIL_BLANC, 6).refus = True
	refuse(409, R.archives_blanc_repondre, MOI, {"n": 0, "c": 0})


def test_la_voix_ne_dit_que_ce_qui_est_sous_les_yeux(jeu, monkeypatch):
	dits = []
	monkeypatch.setattr(lore_audio, "piper_disponible", lambda: True)
	monkeypatch.setattr(lore_audio.GENERATEUR, "demander", lambda t, v, prefetch=False: dits.append((t, v)) or {"plan": []})
	jeu.poser(G.LUI, 2, 4)
	R.archives_voix(MOI, {"livre": "p:Le départ", "texte": "autre chose"})
	assert dits[0][0] and all("autre chose" not in t for t in dits[0][0])
	R.archives_voix(MOI, {"livre": "p:Le départ", "partie": "apres"})
	assert dits[1][0] == ["« Ce n'est pas mon doigt. »"] and dits[1][0][0] not in dits[0][0]
	refuse(404, R.archives_voix, MOI, {"livre": A.DERNIER})
	dits.clear()
	jeu.poser(G.BLANC, G.SEUIL_BLANC, 6, sex="M")
	R.archives_voix(MOI, {"blanc": True})
	assert len(dits) > 1, "les suites possibles se préparent"
	assert len({v for _, v in dits}) == 1 and dits[0][1] != A.voix_de({"sex": "F"})
	monkeypatch.setattr(lore_audio, "piper_disponible", lambda: False)
	refuse(503, R.archives_voix, MOI, {"blanc": True})


def test_l_echange_se_joue_reprend_et_se_referme(jeu, monkeypatch):
	arrivees = []
	monkeypatch.setattr(R, "_effets_arrivee", lambda c, l, p, d: arrivees.append((copy.deepcopy(c), l, p)) or {"ok": 1})
	jeu.poser(G.BLANC, 6, 6)
	refuse(403, R.archives_blanc_lire, MOI)
	jeu.poser(G.BLANC, G.SEUIL_BLANC, 6)
	refuse(422, R.archives_blanc_sortir, MOI)
	etape = R.archives_blanc_lire(MOI)["etape"]
	refuse(422, R.archives_blanc_repondre, MOI, {"n": 0, "c": 99})
	for _ in range(80):
		if etape["fin"]:
			break
		corps = {"n": etape["n"], **({"texte": "  Marche.  "} if etape["libre"] else {"c": 0})}
		suite = R.archives_blanc_repondre(MOI, corps)["etape"]
		assert suite["n"] == etape["n"] + 1
		assert R.archives_blanc_repondre(MOI, corps)["etape"]["n"] == suite["n"], "un double clic ne répond pas deux fois"
		etape = suite
	assert etape["fin"] and R.archives_blanc_lire(MOI)["etape"]["fin"], "une page fermée à la fin peut encore sortir"
	feuilles = [r for r in jeu.perso["inventaire"] if r["item"] == R.ITEM_PHRASE]
	assert [f["texte"] for f in feuilles] == ["Marche."]
	assert "Marche." not in str(jeu.perso["archives"]), "le texte ne vit que sur la feuille"
	R.archives_blanc_sortir(MOI)
	c, lieu, pos = arrivees[0]
	fin = c["archives"]["blanc"]["decision"]
	assert fin in A.FINS and c["quetes_terminees"][-1]["id"] == A.quete_de_fin(fin)
	assert lieu == G.CIME and MONDE[G.CIME]["cells"][pos["y"]][pos["x"]] == 1
	assert c["archives"]["premier_pas"] == fin and fin in B.PREMIER_PAS


def test_la_feuille_blanche_n_a_pas_de_texte(jeu):
	jeu.poser(G.BLANC, G.SEUIL_BLANC, 6)
	etape = R.archives_blanc_lire(MOI)["etape"]
	while not etape["libre"]:
		etape = R.archives_blanc_repondre(MOI, {"n": etape["n"], "c": 0})["etape"]
	R.archives_blanc_repondre(MOI, {"n": etape["n"], "texte": " \n "})
	assert "texte" not in jeu.perso["inventaire"][-1]


def test_la_sortie_passe_par_l_arrivee_ordinaire():
	assert R._effets_arrivee is RU._effets_arrivee
