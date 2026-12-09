"""Debuffs des monstres selon leur PROFIL (pur ; Auteur, 09/12).

Un HUMANOÏDE à profil reçoit au spawn, avec la chance `MONSTRE_DEBUFF_PROBA_NIVEAU` de son
niveau, un debuff tiré dans le pool de son RÔLE (`equipement_monstre.role_profil`) — deux au
niveau `NIVEAU_DOUBLE` et au-delà. Une capacité n'entre que si le profil atteint son niveau
minimal. Les ids vont aux clés que l'IA lit déjà (`capacites_monstre.actives_du_monstre`) :
`sorts_connus` pour un sort, `competences_monstre` pour une compétence ; un id absent de la
base y est simplement ignoré.

Pools : visés contre l'esquive (−Ag), la furtivité (MARQUE : `effets.marque`, plus de
dissimulation), la vitesse (−V) et les soins (ANTI-SOIN : `effets.anti_soin`, % des soins reçus
retirés) — cf. `combat._soin_recu`, `combat.est_marque`.
"""
from __future__ import annotations

import random

from models import character_stats
from utils import equipement_monstre

NIVEAU_DOUBLE = 6
MARQUE = "competence:monstre_marque_du_chasseur"
PLAIE = "competence:monstre_plaie_maudite"
ENTAILLE = "competence:monstre_entaille_infectee"
# rôle → [(niveau minimal du profil, id)]
POOLS = {
	equipement_monstre.ROLE_MAGIQUE: [
		(3, "sort:maladresse"), (3, "sort:eclat_de_givre"), (3, "sort:chaine_de_gleipnir"),
		(4, "sort:herse_de_force"), (4, PLAIE),
	],
	equipement_monstre.ROLE_DISTANCE: [
		(3, "competence:monstre_toile"), (3, MARQUE), (5, "sort:chaine_de_gleipnir"),
	],
	equipement_monstre.ROLE_MELEE: [
		(3, "competence:monstre_hurlement_terrifiant"), (3, ENTAILLE), (4, MARQUE),
	],
}


def proba(niveau: int) -> float:
	try:
		return float((character_stats.MONSTRE_DEBUFF_PROBA_NIVEAU or {}).get(str(int(niveau)), 0.0))
	except (TypeError, ValueError):
		return 0.0


def candidats(profil: dict | None) -> list:
	niveau = equipement_monstre.niveau_profil(profil)
	if niveau is None:
		return []
	return [cid for n, cid in POOLS.get(equipement_monstre.role_profil(profil), []) if niveau >= n]


def tirer(profil: dict | None, rand_fn=random.random) -> list:
	"""Ids des debuffs de CE spécimen ([] : pas de profil, pas de chance, pool vide)."""
	niveau = equipement_monstre.niveau_profil(profil)
	pool = candidats(profil)
	if not pool or rand_fn() >= proba(niveau):
		return []
	choisis = []
	for _ in range(2 if niveau >= NIVEAU_DOUBLE else 1):
		if not pool:
			break
		choisis.append(pool.pop(min(len(pool) - 1, int(rand_fn() * len(pool)))))
	return choisis


def poser(snap: dict, ids: list) -> None:
	"""Ajoute les debuffs aux clés lues par l'IA (sans doublon)."""
	for cid in ids:
		cle = "sorts_connus" if cid.startswith("sort:") else "competences_monstre"
		if cid not in (snap.get(cle) or []):
			snap.setdefault(cle, []).append(cid)
