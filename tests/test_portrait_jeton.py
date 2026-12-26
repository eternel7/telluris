"""Petit jeton à portrait : cadrage UNIQUE `.portrait-jeton` (`templates/part-jeton-css.html`), calé en
haut, présent dans chaque page par `part-defilement.html` ; aucun jeton ne porte le sien."""

import os
import re

RACINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

# Classes (ou id) des petits jetons à portrait, par fichier qui en écrit le markup.
JETONS = {
	"combat_telluris.html": ["ib-img", "at-portrait", "lb-portrait", "lcr-portrait", "pt-img"],
	"part-lieux-js.html": ["nlp-vignette", "lf-pnj-thumb"],
}


def _lire(nom):
	with open(os.path.join(RACINE, nom), encoding="utf-8") as f:
		return f.read()


def test_le_cadrage_commun_est_cale_en_haut_et_inclus_partout():
	css = _lire("part-jeton-css.html")
	for regle in ("background-size: cover", "background-position: 50% 0",
				  "object-fit: cover", "object-position: 50% 0", "border-radius: 50%"):
		assert regle in css
	assert '{% include "part-jeton-css.html" %}' in _lire("part-defilement.html")


def test_chaque_petit_jeton_porte_la_classe_commune():
	for fichier, classes in JETONS.items():
		texte = _lire(fichier)
		for classe in classes:
			# Markup (`class="x…`) et JS (`className = 'x…'`, ternaire compris).
			poses = re.findall(r"""(?:class=|className = |: )["'](%s(?: [\w-]+)*)["']""" % classe, texte)
			assert poses, f"{fichier} : {classe} introuvable"
			assert all("portrait-jeton" in p.split() for p in poses), (fichier, classe, poses)
	assert '<div id="bar-portrait" class="portrait-jeton">' in _lire("combat_telluris.html")
	assert '<img class="renc-img portrait-jeton"' in _lire("admin_map_editor.html")
	play = _lire("play_town_telluris.html")
	assert "img.className = 'portrait-jeton';" in play[play.index("function _formImg("):][:400]


def test_aucun_jeton_ne_redefinit_son_cadrage():
	"""Seule la figurine (`background-size: 0 0`, image peinte par `::before`) y déroge."""
	for fichier in ("combat_telluris.html", "part-lieux-css.html", "play_town_telluris.html", "admin_map_editor.html"):
		for selecteur, corps in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", _lire(fichier), flags=re.S)):
			if "::before" in selecteur or not re.search(
					r"\.(ib-img|at-portrait|lb-portrait|lcr-portrait|pt-img|nlp-vignette|lf-pnj-thumb|renc-img|grp-form-\w+ img)\b|#bar-portrait",
					selecteur):
				continue
			if "background-size: 0 0" in corps:
				continue
			assert not re.search(r"background-(size|position)|object-(fit|position)", corps), (fichier, selecteur.strip())
	assert "center/cover no-repeat`" not in _lire("combat_telluris.html")
