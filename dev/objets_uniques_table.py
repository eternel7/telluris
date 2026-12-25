"""Retouches des objets uniques (sans recette) — bonus records, pouvoirs déjà connus. Auteur, 24/12/2026.

Pur. `RETOUCHES` : item → {chemin: valeur}, chemin pointé (`bonus.R`, `effets.buffs.Ag`), None = clé
retirée. SOURCE UNIQUE des chiffres : lue par dev/gen_objets_uniques.py (le lot) ET par les générateurs
qui créent ces objets (`retoucher`), pour qu'une relance ne rende jamais les anciens."""

import copy

RENAISSANCE = "competence:relique_renaissance"

RETOUCHES = {
	# Pouvoirs et effets d'arme déjà au moteur.
	"item:Bracelets_de_terre_d_Antee": {"bonus.R": 7, "effets.regen_pv": 4, "competences": [RENAISSANCE]},
	"item:Rame_du_nocher": {"bonus_degats": 12, "effets.perce_armure": 3,
							"bonus_cc": None, "bonus_crit_degats": 50},
	"item:Fleau_du_glouton": {"effets.regen_pv": -8, "effets.vol_vie": 15},
	"item:Sceptre_du_juge_des_ames": {"bonus.Vol": 8, "effets.silence": 1, "effets.buffs.Vol": None},
	"item:Trident_du_Styx": {"bonus_cc": 6, "bonus_crit": 2, "bonus_degats": 9, "effets.anti_soin": 50},
	# Bonus seuls.
	"item:Croc_des_Malebranche": {"bonus_cc": 5, "bonus_crit": 4, "effets.buffs.Ag": -8},
	"item:Fouet_d_Alecto": {"bonus_cc": 9, "effets.buffs.F": -8, "effets.buffs.Vol": -8},
	"item:Fouet_de_Megere": {"bonus_cc": 9, "effets.buffs.Vol": -12},
	"item:Fouet_aux_serpents_de_Tisiphone": {"bonus_cc": 9, "effets.regen_pv": -9},
	"item:Karsnautr": {"bonus.Vol": 7, "bonus_degats": 7},
	"item:Livre_de_saemundr": {"bonus.Int": 8, "bonus_pm": 10},
	"item:Seidstafr": {"bonus_pm": 18, "bonus.Vol": 5},
	"item:Ecaille_de_mue_imperiale": {"bonus_pv": 16, "bonus.R": 4},
	"item:massue_de_fer_du_geant": {"bonus_degats": 14, "bonus_cc": -3, "bonus_crit_degats": 50},
	"item:tunique_de_barbes_du_geant": {"bonus_pv": 20, "bonus.R": 6},
	# Pouvoir actuel gardé, un bonus record.
	"item:capuchon_de_lucifugus": {"bonus.R": 7},
	"item:chasse_mouches_d_ekron": {"effets.regen_pv": 3},
	"item:cle_de_l_abime": {"bonus.F": 8, "bonus_cc": -3, "bonus_crit_degats": 50},
	"item:denier_de_mammon": {"bonus.Ch": 8, "bonus_initiative": None},
	"item:epee_au_fiel": {"effets.regen_pv": -7},
	"item:maillon_de_raphael": {"bonus_pv": 18},
	"item:manteau_des_quatre_vents": {"effets.esquive": 4},
	"item:perle_de_lotan": {"effets.canalisation": 5},
	"item:plaidoyer_de_belial": {"bonus.Cha": 10},
	"item:plume_du_contrat": {"bonus_pm": 20},
	"item:voile_de_sidon": {"effets.regen_pm": 3},
}


def retoucher(doc: dict, item_id: str = "") -> dict:
	"""Copie de `doc` aux chiffres de la table ; `doc` lui-même si l'objet n'y est pas."""
	chemins = RETOUCHES.get(item_id or doc.get("_id") or "")
	if not chemins:
		return doc
	out = copy.deepcopy(doc)
	for chemin, valeur in chemins.items():
		*parents, cle = chemin.split(".")
		bloc = out
		for p in parents:
			bloc = bloc.setdefault(p, {})
		if valeur is None:
			bloc.pop(cle, None)
		else:
			bloc[cle] = copy.deepcopy(valeur)
	return out
