"""Tests de la lecture audio du lore (`utils/lore_audio.py`) : validation, plan en tronçons,
assemblage (instants des blocs), cache par contenu, travaux. Piper et ffmpeg sont SIMULÉS
(`synth_fn`, `encoder_fn`) ; les fils sont remplacés par un appel direct (`demarrer_fn`)."""

import io
import os
import sys
import wave

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import lore_audio  # noqa: E402

RATE = 1000  # échantillons/s de la fausse voix : 1 caractère = 10 ms, durées faciles à vérifier


def _synth(voix, texte):
	return b"\x01\x00" * (len(texte) * RATE // 100), RATE


def _encoder(wav, destination):
	sortie = destination.with_suffix(".wav")
	sortie.write_bytes(wav)
	return sortie


def _gen(tmp_path, synth=_synth, demarrer=None):
	appels = []

	def synth_compte(voix, texte):
		appels.append(texte)
		return synth(voix, texte)
	g = lore_audio.Generateur(dossier=tmp_path, synth_fn=synth_compte, encoder_fn=_encoder,
							  demarrer_fn=demarrer or (lambda f: f()))
	return g, appels


# ── Pur ─────────────────────────────────────────────────────────────────────────

def test_normaliser_refuse_voix_inconnue_bloc_vide_et_exces():
	with pytest.raises(ValueError):
		lore_audio.normaliser(["a"], "inconnue")
	with pytest.raises(ValueError):
		lore_audio.normaliser([], lore_audio.VOIX_DEFAUT)
	with pytest.raises(ValueError):
		lore_audio.normaliser(["a", "  "], lore_audio.VOIX_DEFAUT)
	with pytest.raises(ValueError):
		lore_audio.normaliser(["x" * (lore_audio.MAX_CARACTERES_BLOC + 1)], lore_audio.VOIX_DEFAUT)
	with pytest.raises(ValueError):
		lore_audio.normaliser(["a"] * (lore_audio.MAX_BLOCS + 1), lore_audio.VOIX_DEFAUT)


def test_normaliser_resserre_les_espaces():
	assert lore_audio.normaliser([" Lutecia \n  et  Mu "], "tom") == (["Lutecia et Mu"], "tom")


def test_plan_premier_court_puis_longs_blocs_entiers_et_couvrants():
	textes = ["x" * 100] * 30
	tranches = lore_audio.plan(textes, premier=250, suite=1000)
	assert tranches[0] == (0, 2)  # 200 ≤ 250 < 300
	assert all(b - a == 10 for a, b in tranches[1:-1])
	# consécutifs, couvrants
	assert tranches[0][0] == 0 and tranches[-1][1] == len(textes)
	assert all(tranches[i][1] == tranches[i + 1][0] for i in range(len(tranches) - 1))


def test_plan_bloc_plus_long_que_la_cible_reste_seul():
	assert lore_audio.plan(["x" * 900, "y"], premier=100, suite=100) == [(0, 1), (1, 2)]
	assert lore_audio.plan(["court"]) == [(0, 1)]


def test_cle_depend_de_la_voix_et_du_texte():
	assert lore_audio.cle("siwis", ["a"]) == lore_audio.cle("siwis", ["a"])
	assert lore_audio.cle("siwis", ["a"]) != lore_audio.cle("tom", ["a"])
	assert lore_audio.cle("siwis", ["a", "b"]) != lore_audio.cle("siwis", ["ab"])


def test_assembler_debuts_et_duree_avec_silences():
	wav, debuts, duree = lore_audio.assembler([b"\x00\x00" * 1000, b"\x00\x00" * 500], 1000, silence=0.5)
	assert debuts == [0.0, 1.5]
	assert duree == 2.0
	with wave.open(io.BytesIO(wav)) as w:
		assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (1, 1000, 2000)


def test_nom_valide_ne_laisse_sortir_que_des_empreintes():
	ok = "0123456789abcdef" * 2
	assert lore_audio.nom_valide(ok + ".mp3") and lore_audio.nom_valide(ok + ".wav")
	for nom in (ok + ".json", "../" + ok[3:] + ".mp3", ok.upper() + ".mp3", ok[:-1] + ".mp3", ok + ".mp3.part"):
		assert not lore_audio.nom_valide(nom)


def test_options_client():
	o = lore_audio.options_client(False)
	assert o["disponible"] is False and o["defaut"] == lore_audio.VOIX_DEFAUT
	assert [v["cle"] for v in o["voix"]] == list(lore_audio.VOIX)


# ── Travaux ─────────────────────────────────────────────────────────────────────

def test_generation_complete_et_instants(tmp_path, monkeypatch):
	monkeypatch.setattr(lore_audio, "PREMIER_TRONCON", 15)
	monkeypatch.setattr(lore_audio, "TRONCON", 30)
	g, appels = _gen(tmp_path)
	textes = ["a" * 10, "b" * 10, "c" * 20, "d" * 5]
	e = g.demander(textes, "siwis")
	assert e["etat"] == "pret"
	assert e["plan"] == [[0, 1], [1, 3], [3, 4]]
	assert all(e["troncons"])
	# 2ᵉ tronçon : « b » (10 car. = 100 ms), un silence, puis « c »
	tr = e["troncons"][1]
	assert tr["debuts"] == [0.0, pytest.approx(0.1 + lore_audio.SILENCE_ENTRE_BLOCS, abs=0.002)]
	assert tr["duree"] == pytest.approx(0.3 + lore_audio.SILENCE_ENTRE_BLOCS, abs=0.002)
	assert g.chemin(tr["url"]) is not None
	assert appels == textes


def test_cache_disque_un_texte_inchange_nest_jamais_resynthetise(tmp_path):
	g, appels = _gen(tmp_path)
	g.demander(["un", "deux"], "siwis")
	# Nouveau process : état relu sur disque (manifeste)
	g2, appels2 = _gen(tmp_path)
	e = g2.etat(lore_audio.cle("siwis", ["un", "deux"]))
	assert e and e["etat"] == "pret"
	assert g2.demander(["un", "deux"], "siwis")["etat"] == "pret"
	assert appels2 == []
	# Autre voix : resynthèse
	g2.demander(["un", "deux"], "tom")
	assert appels2 == ["un", "deux"]


def test_tronçons_partages_entre_plans(tmp_path, monkeypatch):
	monkeypatch.setattr(lore_audio, "PREMIER_TRONCON", 1)
	monkeypatch.setattr(lore_audio, "TRONCON", 1)
	g, appels = _gen(tmp_path)
	g.demander(["aa", "bb"], "siwis")
	appels.clear()
	g.demander(["aa", "bb", "cc"], "siwis")
	assert appels == ["cc"]


def test_un_nouveau_plan_abandonne_le_travail_en_cours(tmp_path, monkeypatch):
	monkeypatch.setattr(lore_audio, "PREMIER_TRONCON", 1)
	monkeypatch.setattr(lore_audio, "TRONCON", 1)
	en_attente = []
	g, appels = _gen(tmp_path, demarrer=en_attente.append)
	a = g.demander(["a1", "a2", "a3"], "siwis")
	assert a["etat"] == "en_cours" and a["troncons"] == [None, None, None]
	g.demander(["b1"], "siwis")
	en_attente[0]()  # le travail A tourne après coup : il voit l'abandon dès son premier tronçon
	assert g.etat(a["cle"])["etat"] == "abandonne"
	assert appels == []
	# Une préparation (prefetch) n'abandonne rien
	en_attente.clear()
	c = g.demander(["c1"], "siwis")
	g.demander(["d1"], "siwis", prefetch=True)
	en_attente[0]()
	assert g.etat(c["cle"])["etat"] == "pret"


def test_redemander_relance_un_plan_abandonne(tmp_path):
	en_attente = []
	g, _ = _gen(tmp_path, demarrer=en_attente.append)
	a = g.demander(["x"], "siwis")
	g.demander(["y"], "siwis")
	en_attente.pop(0)()
	assert g.etat(a["cle"])["etat"] == "abandonne"
	g.demander(["x"], "siwis")
	en_attente.pop()()
	assert g.etat(a["cle"])["etat"] == "pret"


def test_erreur_de_synthese_signalee(tmp_path):
	def casse(voix, texte):
		raise RuntimeError("voix introuvable")
	g, _ = _gen(tmp_path, synth=casse)
	e = g.demander(["x"], "siwis")
	assert e["etat"] == "erreur" and "voix introuvable" in e["erreur"]


def test_etat_inconnu_et_chemin_hors_dossier(tmp_path):
	g, _ = _gen(tmp_path)
	assert g.etat("0" * 32) is None
	assert g.chemin("../../etc/passwd") is None
	assert g.chemin("0" * 32 + ".mp3") is None
