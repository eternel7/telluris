"""Crédits audio de la page /mentions (pur) : le fichier `sounds/license.txt` rendu tel quel.

Texte ÉCHAPPÉ d'abord, puis seules les URL deviennent des liens (convention 9 : on échappe au rendu).
Fichier absent ⇒ None (la page s'affiche sans le bloc)."""
import html
import re
from pathlib import Path

# Une URL s'arrête au premier blanc, guillemet ou chevron — déjà échappés en entités ici.
_URL = re.compile(r"https?://[^\s<>\"]+?(?=[).,;]?(?:\s|$|&quot;|&lt;|&gt;))")


def credits_html(texte: str) -> str:
	"""Texte brut → HTML sûr à poser dans un <pre> : échappé, URL en liens externes."""
	sur = html.escape(texte, quote=True)
	return _URL.sub(
		lambda m: f'<a href="{m.group(0)}" target="_blank" rel="noopener noreferrer">{m.group(0)}</a>',
		sur)


def lire_credits(chemin: str | Path) -> str | None:
	try:
		texte = Path(chemin).read_text(encoding="utf-8")
	except OSError:
		return None
	return credits_html(texte)
