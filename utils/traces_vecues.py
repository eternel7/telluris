"""Traces à garder pour les livres des Archives (pur) — docs/livres_des_archives.md § 4.4.

Deux champs du personnage, notés QUAND la chose a lieu ; absents (personnage d'avant) ⇒ le livre
en tient compte, rien d'autre ne change :
- `dialogues_vus` : `{"pnj:…": [nœuds]}`, les scènes facultatives ouvertes, pour les seuls PNJ
  dont un livre dépend ;
- `puits_sans_offrande` : epoch du passage du puits d'Uppsala pendant le grand blót, les mains pleines.
"""

# Premier nœud de chaque scène (et `s4_32`, la dernière phrase de Milo) : jamais tout l'arbre.
SCENES = {
	"pnj:milo_cartographe": ("s1_01", "s2_01", "s3_01", "s4_01", "s4_32"),
	"pnj:elise_herboriste": ("s1_01", "s2_01", "s3_01", "s4_01"),
}

PUITS = "lieu:pied_de_l_arbre"
BLOT = "event:uppsala_grand_blot"
GALETS = ("item:galet_du_puits_releve", "item:galet_du_puits_cachet", "item:galet_du_puits_carte")


def noter_dialogue(character: dict, pnj_id, noeud) -> bool:
	"""Note la scène ouverte ; vrai si le personnage a changé (à sauver)."""
	if noeud not in SCENES.get(pnj_id, ()) or dialogue_vu(character, pnj_id, noeud):
		return False
	character.setdefault("dialogues_vus", {}).setdefault(pnj_id, []).append(noeud)
	return True


def dialogue_vu(character: dict, pnj_id, noeud) -> bool:
	vus = (character or {}).get("dialogues_vus")
	return noeud in ((vus.get(pnj_id) if isinstance(vus, dict) else None) or [])


def noter_puits(character: dict, destination, clause_fn, maintenant: int) -> bool:
	"""À appeler AVANT que l'arrivée ne soit notée dans `lieux_visites`. `clause_fn(conditions)` =
	`acces.clauses_remplies` fermé sur le personnage. Premier passage, blót en cours, aucun galet."""
	if (destination != PUITS or character.get("puits_sans_offrande")
			or PUITS in (character.get("lieux_visites") or [])):
		return False
	sans_galet = [{"item": {"item": g, "attendu": False}} for g in GALETS]
	if not clause_fn([{"event": {"id": BLOT}}, *sans_galet]):
		return False
	character["puits_sans_offrande"] = int(maintenant)
	return True
