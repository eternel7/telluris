"""Renfort des HAUTS profils de monstre (pur ; Auteur, 10/12).

Le profil ne relève les caractéristiques que jusqu'au max de l'espèce (`combat.roll_monster_stats`) :
un Héros ou un Seigneur n'y gagne guère plus qu'un Champion. On garde cette borne (choix de
l'Auteur) et on donne aux hauts profils ce que le reste du monde n'a pas encore reçu de l'Hekla :
  · ARMURE : `MONSTRE_ARMURE_PROFIL_NIVEAU[niveau]` PA naturels de plus (`armure_profil`) ;
  · COMPÉTENCE : avec la chance `MONSTRE_COMPETENCE_PROBA_NIVEAU[niveau]`, une compétence innée
    ACTIVE de plus, tirée dans le pool de sa FAMILLE (`POOLS`, premier tag reconnu de l'espèce)
    parmi celles qu'il n'a pas déjà (`tirer_competence`).
Les espèces `unique` (boss écrits à la main, l'Hekla comprise) n'y ont pas droit : leur calibrage
est fait. La chance d'affixe d'élite par niveau (`ELITE_AFFIXE_PROBA_NIVEAU`) vit dans `elites`
et passe par `valeur_bareme`.
"""
from __future__ import annotations

import random

from models import character_stats

TAG_UNIQUE = "unique"

HURLEMENT = "competence:monstre_hurlement_terrifiant"
# Familles : (tags qui la désignent, compétences génériques — jamais celles d'un mythe). Ordre =
# priorité : un vampire (`undead` + `humanoide`) prend le pool des morts.
POOLS = (
	(("undead", "non_mort"), ("competence:monstre_morsure_vampirique",
							  "competence:monstre_malediction_du_tombeau", "competence:monstre_lamentation")),
	(("esprit", "incorporel"), ("competence:monstre_toucher_spectral", "competence:monstre_lamentation",
								"competence:monstre_charme")),
	(("demon", "infernal"), ("competence:monstre_embrasement", "competence:monstre_crachat_de_feu",
							 HURLEMENT)),
	(("draconique",), (HURLEMENT, "competence:monstre_etreinte")),
	(("feerique", "magique", "elementaire"), ("competence:monstre_charme",
											  "competence:monstre_devoreur_de_reves")),
	(("reptile", "aquatique"), ("competence:monstre_etreinte", "competence:monstre_toucher_petrifiant")),
	(("nuee", "insecte"), ("competence:monstre_toile",)),
	(("geant",), (HURLEMENT, "competence:monstre_etreinte")),
	(("predateur", "animal"), (HURLEMENT, "competence:monstre_hurlement_de_meute")),
	(("humanoide",), (HURLEMENT, "competence:monstre_entaille_infectee",
					  "competence:monstre_defi_du_chef")),
)
POOL_DEFAUT = (HURLEMENT,)


def valeur_bareme(bareme: dict | None, niveau, defaut):
	"""Valeur d'un barème {niveau: valeur} : la clé exacte, au-delà de la plus haute la dernière,
	en deçà de la plus basse (ou barème vide, niveau illisible) `defaut`."""
	try:
		niveau = int(niveau)
	except (TypeError, ValueError):
		return defaut
	cles = {}
	for k, v in (bareme or {}).items():
		try:
			cles[int(k)] = v
		except (TypeError, ValueError):
			continue
	if not cles or niveau < min(cles):
		return defaut
	return cles[max(k for k in cles if k <= niveau)]


def eligible(espece: dict | None) -> bool:
	return TAG_UNIQUE not in ((espece or {}).get("tags") or [])


def armure_profil(espece: dict | None, niveau) -> int:
	"""PA naturels AJOUTÉS par le profil (0 : sans profil, espèce unique, niveau hors barème)."""
	if niveau is None or not eligible(espece):
		return 0
	try:
		return max(0, int(valeur_bareme(character_stats.MONSTRE_ARMURE_PROFIL_NIVEAU, niveau, 0)))
	except (TypeError, ValueError):
		return 0


def pool_de(espece: dict | None) -> tuple:
	tags = set((espece or {}).get("tags") or [])
	for marqueurs, pool in POOLS:
		if tags & set(marqueurs):
			return pool
	return POOL_DEFAUT


def tirer_competence(espece: dict | None, niveau, deja=(), rand_fn=random.random) -> str | None:
	"""Id de la compétence ajoutée à CE spécimen, ou None (sans profil, unique, pas de chance,
	pool épuisé)."""
	if niveau is None or not eligible(espece):
		return None
	try:
		chance = float(valeur_bareme(character_stats.MONSTRE_COMPETENCE_PROBA_NIVEAU, niveau, 0.0))
	except (TypeError, ValueError):
		return None
	pool = [c for c in pool_de(espece) if c not in set(deja or ())]
	if not pool or rand_fn() >= chance:
		return None
	return pool[min(len(pool) - 1, int(rand_fn() * len(pool)))]
