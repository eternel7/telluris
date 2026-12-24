"""Dépouilles des monstres du PARADIS (pur, sans import de moteur) — Auteur, 22/12/2026.

Relu par dev/gen_fabrication_matieres.py (`MATIERES`) et dev/gen_fabrication_paradis.py (le lot).
Périmètre : toute espèce taguée `ange`. Même forme et mêmes règles que `enfer_table` (dépouille
entière, parties, morceaux ; boss = même bloc que la partie, autre = un palier de moins) ; paliers =
`gen_trophees.palier_espece`, figés. Les lignes déjà décidées (ailes, têtes, Séraphin…) sont gardées.
"""

import enfer_table as et
import legendaires_table as lt

HA = et.HUMANOIDE_AILE

# slug → (palier, thème, sorte, « du »-forme, parties, boss ?)
ESPECES = {
	"cupidon": (2, "fee", "plumes", "de Cupidon", HA, False),
	"monture_angelique": (3, "celeste", "plumes", "de la Monture angélique", et.AILE, False),
	"ange_de_la_connaissance": (4, "celeste", "plumes", "de l’Ange de la Connaissance", HA, False),
	"ange_de_la_justice": (4, "celeste", "plumes", "de l’Ange de la Justice", HA, False),
	"archange_de_l_ordre": (4, "celeste", "plumes", "de l'Archange de l'Ordre", HA, True),
	"archange_du_savoir": (4, "celeste", "plumes", "de l'Archange du Savoir", HA, True),
	"avatar": (5, "celeste", "cendre", "de l'Avatar", et.HUMANOIDE, True),
	"seraphin": (5, "celeste", "plumes", "du Séraphin", HA, True),
	# Les quatre gardiens du tribunal ne laissent qu'une plume : ligne écrite dans `PLUMES`.
	"gabriel": (5, "fee", "plumes", "de Gabriel", (), True),
	"raphael": (5, "celeste", "plumes", "de Raphaël", (), True),
	"uriel": (5, "feu", "plumes", "d’Uriel", (), True),
	"michel": (5, "celeste", "plumes", "de Michel", (), True),
}

# « Aux Crocs » et « à la Griffe » ne disent rien d'un ange.
NOMS = {
	("cupidon", "tete"): "aux Boucles",
	("monture_angelique", "tete"): "à la Crinière", ("monture_angelique", "patte"): "au Sabot",
	("monture_angelique", "queue"): "au Crin",
	("ange_de_la_connaissance", "tete"): "à l’Auréole", ("ange_de_la_justice", "tete"): "à l’Auréole",
}

# Une plume par archange, à l'image de sa charge : annoncer, guérir, éclairer, exécuter. Un bonus
# au-delà des autres matières, ou un pouvoir (`competences` ; Auteur, 24/12/2026).
PLUMES = {
	"gabriel": ({"bonus": {"Cha": 5, "Int": 3}, "bonus_pm": 8,
				 "effets": {"esquive": 1, "canalisation": 1, "regen_pm": 1}}, [lt.TAG_TISSU, lt.TAG_CATA]),
	"raphael": ({"bonus": {"Vol": 4, "R": 2}, "bonus_pv": 18,
				 "effets": {"esquive": 1, "regen_pv": 1}}, [lt.TAG_ARMURE, lt.TAG_CATA]),
	"uriel": ({"bonus": {"Int": 6, "Vol": 3}, "bonus_pm": 10,
			   "effets": {"canalisation": 3}, "competences": ["competence:detection_des_pieges_voleur"]}, [lt.TAG_TISSU, lt.TAG_CATA]),
	"michel": ({"bonus": {"F": 4, "Vol": 6}, "bonus_pa": 5,
				"effets": {"esquive": 1}, "competences": ["competence:vengeance_du_paladin"]}, [lt.TAG_ARMURE]),
}


def entrees_fabrication(_partie, _matiere, deja=None) -> dict:
	"""Entrées au format de `gen_fabrication_matieres.MATIERES` (helpers injectés)."""
	out = et.entrees_depuis(ESPECES, NOMS, _partie, _matiere, deja)
	for slug, (mods, tags) in PLUMES.items():
		out["item:" + slug] = _matiere("à la Plume " + ESPECES[slug][3], ESPECES[slug][0], mods, tags)
	return out
