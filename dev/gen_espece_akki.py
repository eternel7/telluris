#!/usr/bin/env python
# dev/gen_espece_akki.py
# `espece:oni` devient l'AKKI (oni démon), race de monstres distincte de la Lignée jouable des Oni (Auteur, 13/12/2026 ;
# docs/lore/monde/20261122_lignee_feline.md § Les Oni) : `_id` et image inchangés (aucune référence à reprendre),
# seuls `nom` et `description` changent. Doc ENTIER relu dans le dump (admin_import_bulk = PUT complet). Idempotent.
#
#   python dev/gen_espece_akki.py [--dump jsons/telluris-dump-….json]  → jsons/espece_akki_a_importer.json

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

SORTIE = os.path.join(magasins.RACINE, "jsons", "espece_akki_a_importer.json")
NOM = "Akki (Oni démon)"
DESCRIPTION = (
	"Démon cornu des montagnes de l'archipel, plus haut et plus large qu'un homme, à la peau d'un rouge cru ou d'un "
	"noir de suie, à la crinière hirsute, noire ou blanche ; les femelles ne sont ni moins hautes ni moins fortes que "
	"les mâles. Son visage est celui des masques qu'on accroche aux portes à la fin de l'hiver : sourcils noués "
	"au-dessus d'yeux jaunes qui roulent, bouche fendue jusqu'aux oreilles sur des crocs, un rictus que rien ne fait "
	"bouger. Mains et pieds griffus, un pagne de peau de tigre pour tout vêtement, une massue de fer cloutée à "
	"l'épaule ; il ne dit pas un mot. Il pille, enlève et dévore. L'étranger le confond parfois avec un Oni, "
	"jamais les gens de l'archipel : l'Oni a un visage, l'akki un masque. Les uns le disent né de la colère des morts, "
	"les autres d'un portail de l'autre monde ; les haricots grillés qu'on lui jette, eux, n'ont jamais rien prouvé."
)


def akki(doc):
	"""PURE. Copie du doc `espece:oni` (sans `_rev`), nom et description réécrits."""
	c = {k: v for k, v in doc.items() if k != "_rev"}
	c["nom"] = NOM
	c["description"] = DESCRIPTION
	return c


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	p = argparse.ArgumentParser()
	p.add_argument("--dump", default=None)
	a = p.parse_args()
	dump = a.dump or magasins._dump_le_plus_recent()
	doc = next((d for d in magasins._docs(dump) if d.get("_id") == "espece:oni"), None)
	if not doc:
		raise SystemExit(f"ERREUR : espece:oni absent de {os.path.basename(dump)}")
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump([akki(doc)], f, ensure_ascii=False, indent="\t")
	print(f"espece:oni → « {NOM} » ({os.path.basename(dump)}) → {os.path.relpath(SORTIE, magasins.RACINE)}")


if __name__ == "__main__":
	main()
