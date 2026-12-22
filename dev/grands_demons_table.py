"""Reliques des grands démons de l'Enfer (pur, sans import de moteur) — Auteur, 22/12/2026.

Relu par dev/gen_fabrication_matieres.py (`MATIERES`) et dev/gen_grands_demons.py (le lot). Une relique
par démon, sans découpe, à l'image de sa charge ; même barème que les plumes des archanges
(`paradis_table.PLUMES`) : palier 5, légendaire. Table à part d'`enfer_table` : ces espèces naissent avec
le lot des grands démons, le générateur des dépouilles de l'Enfer n'a pas à les attendre au dump.
"""

import legendaires_table as lt

PALIER = 5
RELIQUES = {
	"asmodee": ("à l'Ergot d'Asmodée", {"bonus": {"Cha": 4, "Ag": 3}, "bonus_initiative": 3,
				"bonus_pv": 4, "effets": {"esquive": 2}}, [lt.TAG_ARMURE]),
	"belzebuth": ("à l'Aile de Belzébuth", {"bonus": {"R": 4, "Vol": 2}, "bonus_pv": 12,
				  "effets": {"esquive": 1, "regen_pv": 1}}, [lt.TAG_TISSU, lt.TAG_CATA]),
	"mammon": ("à l'Œil de Mammon", {"bonus": {"Int": 4, "Ch": 3}, "bonus_pm": 12,
			   "effets": {"canalisation": 2}}, [lt.TAG_ARMURE, lt.TAG_CATA]),
	"astaroth": ("à la Tresse d'Astaroth", {"bonus": {"Cha": 4, "Vol": 3}, "bonus_pm": 8,
				 "effets": {"canalisation": 1, "regen_pm": 1}}, [lt.TAG_TISSU, lt.TAG_CATA]),
	"mephistopheles": ("à l'Ongle de Méphistophélès", {"bonus": {"Int": 4, "Cha": 3}, "bonus_pm": 12,
					   "effets": {"canalisation": 2}}, [lt.TAG_TISSU, lt.TAG_CATA]),
	"abaddon": ("au Dard d'Abaddon", {"bonus": {"F": 4, "R": 3}, "bonus_pa": 5, "bonus_pv": 6}, [lt.TAG_ARMURE]),
	"belial": ("au Masque de Bélial", {"bonus": {"Cha": 4, "Int": 3}, "bonus_pm": 12,
			   "effets": {"esquive": 2}}, [lt.TAG_TISSU, lt.TAG_CATA]),
	"samael": ("à la Rémige de Samaël", {"bonus": {"Vol": 4, "Ag": 3}, "bonus_pm": 10,
			   "effets": {"esquive": 3}}, [lt.TAG_TISSU, lt.TAG_CATA]),
	"paimon": ("à la Langue de cuivre de Paimon", {"bonus": {"Int": 4, "Vol": 3}, "bonus_pm": 10,
			   "effets": {"canalisation": 2}}, [lt.TAG_ARMURE, lt.TAG_CATA]),
	"lucifugus": ("à la Paupière de Lucifugus", {"bonus": {"R": 4, "Int": 3}, "bonus_pa": 3, "bonus_pv": 8,
				  "effets": {"esquive": 1}}, [lt.TAG_ARMURE]),
}


def entrees_fabrication(_matiere) -> dict:
	"""Entrées au format de `gen_fabrication_matieres.MATIERES` (helper injecté)."""
	return {"item:" + slug: _matiere(nom, PALIER, mods, tags) for slug, (nom, mods, tags) in RELIQUES.items()}
