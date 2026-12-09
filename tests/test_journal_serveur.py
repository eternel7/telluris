"""utils/journal_serveur.py — tampon du 📜 Journal du serveur (/admin, menu ⋮)."""

import io
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import journal_serveur as js


def test_lignes_coupees_et_horodatees():
	t = js.Tampon(horloge=lambda: 0)
	t.ecrire("un\ndeu")
	assert len(t.dernieres(10)) == 1
	t.ecrire("x\r\n\n  \ntrois\n")
	lignes = t.dernieres(10)
	assert [l.split(" ", 1)[1] for l in lignes] == ["un", "deux", "trois"]


def test_tampon_circulaire():
	t = js.Tampon(maxlen=3)
	for i in range(5):
		t.ligne(f"l{i}")
	assert [l.split(" ", 1)[1] for l in t.dernieres(10)] == ["l2", "l3", "l4"]
	assert t.total == 5 and len(t.dernieres(1)) == 1


def test_ligne_geante_bornee():
	t = js.Tampon()
	t.ecrire("x" * (js.LONGUEUR_MAX * 2))
	assert len(t.dernieres(1)[0]) <= js.LONGUEUR_MAX + 9


def test_tee_ecrit_partout():
	t, flux = js.Tampon(), io.StringIO()
	tee = js._Tee(flux, t)
	tee.write("bonjour\n")
	assert flux.getvalue() == "bonjour\n" and t.dernieres(1)[0].endswith("bonjour")
	assert tee.getvalue() == "bonjour\n"            # le reste est délégué


def test_handler_logging():
	t = js.Tampon()
	log = logging.getLogger("test.journal_serveur")
	log.propagate = False
	h = js._Handler(t)
	log.addHandler(h)
	try:
		log.warning("attention %s", "ici")
	finally:
		log.removeHandler(h)
	assert t.dernieres(1)[0].endswith("[WARNING] test.journal_serveur: attention ici")


def test_dernieres_bornees():
	t = js.Tampon()
	t.ligne("a")
	assert len(js.dernieres(0, t)["lignes"]) == 1           # n ramené à 1 au moins
	assert js.dernieres(10 ** 9, t)["max"] == js.LIGNES_MAX
