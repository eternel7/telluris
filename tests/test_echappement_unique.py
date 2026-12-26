"""Échappement HTML du client : `templates/scripts/echapper.js`, seule définition, chargée par chaque page qui s'en sert."""
import re
from pathlib import Path

TEMPLATES = Path(__file__).parent.parent / "templates"


def _lire(chemin):
	texte = re.sub(r"{#.*?#}", "", chemin.read_text(encoding="utf-8"), flags=re.S)
	return re.sub(r'{%-?\s*include\s+"([^"]+)"[^%]*%}', lambda m: _lire(TEMPLATES / m.group(1)), texte)


def _scripts(page):
	return re.findall(r"script_url\('([^']+)'\)", page)


def test_une_seule_definition():
	sources = [*TEMPLATES.glob("*.html"), *(TEMPLATES / "scripts").glob("*.js")]
	definies = [p.name for p in sources if re.search(r"function escapeHtml\b|escapeHtml\s*=[^=]", p.read_text(encoding="utf-8"))]
	assert definies == ["echapper.js"]


def test_chaque_page_qui_echappe_charge_le_script_avant_les_autres():
	utilisateurs = {p.name for p in (TEMPLATES / "scripts").glob("*.js")
					if "escapeHtml(" in p.read_text(encoding="utf-8")} - {"echapper.js"}
	assert utilisateurs
	vues = 0
	for chemin in TEMPLATES.glob("*.html"):
		if chemin.name.startswith("part-"):
			continue
		page = _lire(chemin)
		charges = _scripts(page)
		if "escapeHtml(" not in page and not utilisateurs & set(charges):
			continue
		vues += 1
		assert "echapper.js" in charges, chemin.name
		avant = charges[:charges.index("echapper.js")]
		assert not utilisateurs & set(avant), (chemin.name, avant)
	assert vues
