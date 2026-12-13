from utils.credits_audio import credits_html, lire_credits


def test_texte_echappe_avant_les_liens():
	sortie = credits_html('Auteur : <script>alert(1)</script> "x"')
	assert "<script>" not in sortie
	assert "&lt;script&gt;" in sortie


def test_url_devient_un_lien_sans_la_ponctuation_finale():
	sortie = credits_html("Source : https://opengameart.org/content/soliloquy.\n")
	assert '<a href="https://opengameart.org/content/soliloquy" target="_blank"' in sortie
	assert "</a>.\n" in sortie


def test_url_entre_parentheses():
	sortie = credits_html("Matthew Pablo (http://www.matthewpablo.com)")
	assert '<a href="http://www.matthewpablo.com"' in sortie
	assert "</a>)" in sortie


def test_fichier_absent(tmp_path):
	assert lire_credits(tmp_path / "absent.txt") is None


def test_le_vrai_fichier_cite_opengameart():
	sortie = lire_credits("templates/resources/sounds/license.txt")
	assert sortie and 'href="https://opengameart.org"' in sortie
