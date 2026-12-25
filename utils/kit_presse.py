"""Kit des logos de l'Espace Presse (pur) : ZIP assemblé depuis les fichiers servis par le site,
jamais une copie à tenir à jour. Un seul assemblage par process (redémarrage après un ajout)."""
import io
import os
import zipfile
from functools import lru_cache

DOSSIER_ICONES = "templates/resources/icons"
LOGOS = ("telluris_logo.png", "telluris_logo.svg", "telluris_logo_no_dragon.png")


def fichiers(dossier=DOSSIER_ICONES):
	"""[(chemin sur disque, nom dans l'archive)] : logos fixes, puis dragons (animés et images fixes)."""
	liste = [(os.path.join(dossier, n), f"telluris_logos/{n}") for n in LOGOS]
	for n in sorted(os.listdir(os.path.join(dossier, "logo"))):
		if n.endswith(".webp"):
			sous = "images_fixes" if n.endswith("_fixe.webp") else "animes"
			liste.append((os.path.join(dossier, "logo", n), f"telluris_logos/{sous}/{n}"))
	return liste


@lru_cache(maxsize=1)
def archive():
	tampon = io.BytesIO()
	with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
		for chemin, nom in fichiers():
			z.write(chemin, nom)
	return tampon.getvalue()
