"""Débouchés de fabrication des dépouilles du Paradis — Auteur, 22/12/2026.

    python dev/gen_fabrication_paradis.py [--dump chemin]

Sortie : jsons/fabrication_paradis_a_importer.json   (carte d'import de /admin)

MÊME CŒUR que dev/gen_fabrication_enfer.py (découpe pré-calculée par le moteur, delta seul, refus de
tout le lot si table et découpe divergent), table `dev/paradis_table.py`.
⚠️ Les plumes de Gabriel, Raphaël, Uriel et Michel naissent avec les quêtes du Paradis
(dev/gen_monstres_paradis.py ; lot jsons/influence_paradis_enfer_a_importer.json, qui les porte complètes). Absentes du dump, elles sont émises ici COMPLÈTES : importer CE lot
APRÈS celui des quêtes, qui écraserait sinon leur bloc (PUT complet)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_fabrication_enfer as coeur  # noqa: E402
import gen_monstres_paradis as monstres  # noqa: E402
import paradis_table  # noqa: E402

SORTIE = os.path.join(coeur.RACINE, "jsons", "fabrication_paradis_a_importer.json")


def plumes_absentes(base: dict) -> list:
	"""Les plumes que la base n'a pas encore, telles que le lot des quêtes les crée."""
	return [monstres.doc_plume(slug) for slug in monstres.BUTINS if "item:" + slug not in base]


def generer(docs: list) -> list:
	return coeur.generer(docs, paradis_table, plumes_absentes, a_venir=tuple(monstres.NOUVELLES))


if __name__ == "__main__":
	coeur.lancer(SORTIE, paradis_table, generer)
