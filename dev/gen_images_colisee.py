#!/usr/bin/env python
# dev/gen_images_colisee.py
# Lieux du Colisée, en LOT Gemini (CLAUDE.md règle 22). Les prompts sont LUS dans docs/prompts_colisee.md
# (seule source : fichier cible entre accents graves, puis le prompt) ; le lot, son suivi et la conversion
# WebP sont ceux de dev/gen_images_curiosites.py.
#
#   python dev/gen_images_colisee.py preparer|compter|avancer   (avancer = PAYANT, à rejouer)

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_curiosites as lot  # noqa: E402

SOURCE = os.path.join(lot.RACINE, "docs", "prompts_colisee.md")
RESSOURCES = os.path.join(lot.RACINE, "templates", "resources")


def lire_prompts() -> dict:
	with open(SOURCE, encoding="utf-8") as f:
		blocs = re.findall(r"^## \d+\. (.+?)\n\n`(\w+)/([\w.]+)`\n\n```\n(.+?)\n```", f.read(), re.M | re.S)
	return {nom: (titre, os.path.join(RESSOURCES, dossier), prompt) for titre, dossier, nom, prompt in blocs}


lot.DOSSIER = os.path.join(lot.RACINE, "dev", "batch", "colisee")
lot.PROMPTS = os.path.join(lot.DOSSIER, "prompts.json")
lot.PROMPTS_MD = os.path.join(lot.DOSSIER, "prompts.md")
lot.MANIFESTE = os.path.join(lot.DOSSIER, "manifeste.json")
lot.REQUETES = os.path.join(lot.DOSSIER, "requetes.jsonl")
lot.ANCIENNES = os.path.join(lot.DOSSIER, "anciennes")
lot.IMAGES = lire_prompts()

if __name__ == "__main__":
	lot.main()
