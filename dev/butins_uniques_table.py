"""Butins des créatures uniques ouverts au sur-mesure, et pouvoirs de relique — Auteur, 24/12/2026.

Pur, sans import de moteur. Relu par dev/gen_fabrication_matieres.py (`MATIERES`) et
dev/gen_reliques_uniques.py (le lot).

`BUTINS` : dépouilles laissées telles quelles, sans découpe, qui n'avaient aucun bloc
`fabrication`. Palier 5, comme les reliques des grands démons et les plumes des archanges.
`POUVOIRS` : passives neuves qu'une matière transmet à la pièce portée (`modificateurs.competences`).
Vocation `relique` : aucune vocation ne les apprend. Les autres pouvoirs transmis (Lame venimeuse,
Insaisissable, Vengeance, Fureur du blessé, Détection des pièges) existent déjà.
"""

import legendaires_table as lt

PALIER = 5
VOCATION = "relique"

BUTINS = {
	"garm": ("au Croc de Garm", {"bonus_degats": 5, "bonus_cc": 5, "bonus": {"F": 4},
								 "effets": {"vol_vie": 20}}, [lt.TAG_ARME]),
	"nidhoggr": ("au Croc de Níðhöggr", {"bonus_degats": 2, "bonus": {"F": 2},
										 "effets": {"regen_pv": -7, "duree": 3, "perce_armure": 3}}, [lt.TAG_ARME]),
	"heimdall": ("à la Dent de Heimdall", {"bonus": {"Int": 4, "Vol": 5}, "bonus_pm": 10,
										   "competences": ["competence:relique_veille"]},
				 ["fabrication_bijou", lt.TAG_CATA]),
	"thrymr": ("au Glaçon de Þrymr", {"bonus": {"R": 6, "Vol": 2}, "bonus_pa": 2, "bonus_pv": 8,
									  "competences": ["competence:relique_morsure_du_givre"]}, [lt.TAG_ARMURE]),
	"echidna": ("à la Mue d'Échidna", {"bonus": {"R": 4}, "bonus_pa": 2, "bonus_pv": 16},
				[lt.TAG_CUIR, lt.TAG_METAL]),
}

# slug → (nom, icône, description, effets)
POUVOIRS = {
	"relique_riposte": ("Ergot vif", "↩️",
		"Le coup manque, et l'ergot répond avant que la main n'y pense.", {"riposte": 1}),
	"relique_dette_de_sang": ("Dette de sang", "🩸",
		"Quand le mana manque, l'Ongle prend ailleurs. Il ne prend jamais tout.", {"dette_sang": 1}),
	"relique_epines": ("Écailles dressées", "🦔",
		"Qui frappe l'écaille du Grand Dragon y laisse un peu de sa main.", {"epines": "1D6"}),
	"relique_renaissance": ("Renaissance", "🔥",
		"Les plumes tiédissent, puis brûlent. Celui qui tombait se relève.", {"renaissance": 25}),
	"relique_veille": ("Veille de Heimdall", "👁️",
		"Il entendait pousser l'herbe. On ne surprend pas qui porte sa dent.", {"veilleur": 1}),
	"relique_morsure_du_givre": ("Morsure du givre", "❄️",
		"Le froid remonte la lame et engourdit le bras qui la tient.",
		{"morsure": {"buffs": {"Ag": -2}, "duree": 2}}),
}


def entrees_fabrication(_matiere) -> dict:
	"""Entrées au format de `gen_fabrication_matieres.MATIERES` (helper injecté)."""
	return {"item:" + slug: _matiere(nom, PALIER, mods, tags) for slug, (nom, mods, tags) in BUTINS.items()}


def docs_pouvoirs() -> list:
	"""Les docs `competence:*` des pouvoirs neufs."""
	return [{"_id": "competence:" + slug, "type": "competence", "nom": nom, "icon": icon,
			 "description": description, "vocation": VOCATION, "niveau": 0, "mode": "passive",
			 "effets": dict(effets)}
			for slug, (nom, icon, description, effets) in POUVOIRS.items()]
