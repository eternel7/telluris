"""Équipement d'un monstre humanoïde SELON SON PROFIL (pur ; Auteur, 09/12).

Une seule règle, lue par le tirage (`combat.roll_monster_equipment`) ET par l'espérance du
potentiel (`potentiel.potentiel_espece`) — sinon le banc mesurerait un autre monstre que celui
qu'on affronte :
  · chance de base = `MONSTRE_EQUIPEMENT_PROBA_NIVEAU[niveau du profil]` (profil absent ⇒
    `MONSTRE_EQUIPEMENT_PROBA`, la règle d'avant) ;
  · RARETÉ : sous le niveau `MONSTRE_EQUIPEMENT_RARETE_NIVEAU[rarete]`, × `_RARETE_DECOTE` par
    niveau manquant (les grands portent le rare, les novices le commun) ;
  · RÔLE du profil (`restriction_tags` : `distance`, `magique`, sinon `melee`) : les armes du
    rôle sont tirées EN PREMIER (elles prennent la main), une arme hors rôle × `_HORS_ROLE`
    quand l'espèce en a une du rôle ; armure de métal d'un tireur / d'un mage × `_METAL_DECOTE`,
    celle d'un combattant tirée avant ses autres armures (il la préfère).
Les valeurs sont lues via le module `character_stats` (variables de monde réglables à chaud).
"""
from __future__ import annotations

import random

from models import character_stats

ROLE_DISTANCE = "distance"
ROLE_MAGIQUE = "magique"
ROLE_MELEE = "melee"

TAG_METAL = "armure_metal"
# Une arme de MAGE n'a aucun tag dédié dans le contenu (bâtons, baguette, sceptre sont `cac`) :
# un tag explicite, un effet de focus, sinon la famille de son nom.
TAGS_FOCUS = {"focus", "magique"}
MOTS_FOCUS = ("baton", "baguette", "sceptre", "grimoire", "orbe")


def role_profil(profil: dict | None) -> str:
	tags = set((profil or {}).get("restriction_tags") or [])
	if ROLE_MAGIQUE in tags:
		return ROLE_MAGIQUE
	if ROLE_DISTANCE in tags:
		return ROLE_DISTANCE
	return ROLE_MELEE


def niveau_profil(profil: dict | None) -> int | None:
	if not profil:
		return None
	try:
		return max(1, int(profil.get("niveau") or 1))
	except (TypeError, ValueError):
		return 1


def est_focus(item_id: str, item: dict) -> bool:
	if TAGS_FOCUS & set(item.get("tags") or []):
		return True
	effets = item.get("effets") or {}
	if any(isinstance(effets.get(k), (int, float)) and effets.get(k) > 0
		   for k in ("regen_pm", "canalisation")):
		return True
	nom = str(item_id).split(":", 1)[-1].lower()
	return nom.startswith(MOTS_FOCUS) or (item.get("sous_categorie") or "") in MOTS_FOCUS


def arme_du_role(item_id: str, item: dict, role: str) -> bool:
	"""Cette ARME sert-elle ce rôle ? Distance = `tir`/`jet` ; magique = focus ; mêlée = ni
	l'un ni l'autre."""
	if item.get("categorie") != "arme":
		return False
	tags = set(item.get("tags") or [])
	distance = bool(tags & {"tir", "jet"})
	if role == ROLE_DISTANCE:
		return distance
	if role == ROLE_MAGIQUE:
		return est_focus(item_id, item)
	return not distance and not est_focus(item_id, item)


def proba_niveau(niveau: int | None) -> float:
	bareme = character_stats.MONSTRE_EQUIPEMENT_PROBA_NIVEAU or {}
	defaut = float(character_stats.MONSTRE_EQUIPEMENT_PROBA)
	if niveau is None or not bareme:
		return defaut
	cles = {}
	for k, v in bareme.items():
		try:
			cles[int(k)] = float(v)
		except (TypeError, ValueError):
			continue
	if not cles:
		return defaut
	if niveau in cles:
		return cles[niveau]
	if niveau > max(cles):
		return cles[max(cles)]
	return defaut


def facteur_rarete(item: dict, niveau: int | None) -> float:
	if niveau is None:
		return 1.0
	seuils = character_stats.MONSTRE_EQUIPEMENT_RARETE_NIVEAU or {}
	seuil = seuils.get(str(item.get("rarete") or "commun"), seuils.get("commun", 1))
	try:
		manque = max(0, int(seuil) - niveau)
	except (TypeError, ValueError):
		return 1.0
	return float(character_stats.MONSTRE_EQUIPEMENT_RARETE_DECOTE) ** manque


def probas_pieces(pool: list, profil: dict | None) -> list:
	"""`[(item_id, item, proba, prioritaire)]` dans l'ordre du pool. `prioritaire` = tirée
	avant les autres (arme du rôle ; métal d'un combattant). Profil absent ⇒ règle d'avant :
	`MONSTRE_EQUIPEMENT_PROBA` partout, aucune priorité."""
	if not profil:
		p = float(character_stats.MONSTRE_EQUIPEMENT_PROBA)
		return [(i, it, p, False) for i, it in pool]
	niveau = niveau_profil(profil)
	role = role_profil(profil)
	base = proba_niveau(niveau)
	a_arme_du_role = any(arme_du_role(i, it, role) for i, it in pool)
	out = []
	for item_id, item in pool:
		p = base * facteur_rarete(item, niveau)
		prioritaire = False
		if item.get("categorie") == "arme":
			if arme_du_role(item_id, item, role):
				prioritaire = True
			elif a_arme_du_role:
				p *= float(character_stats.MONSTRE_EQUIPEMENT_HORS_ROLE)
		elif TAG_METAL in (item.get("tags") or []):
			if role in (ROLE_DISTANCE, ROLE_MAGIQUE):
				p *= float(character_stats.MONSTRE_EQUIPEMENT_METAL_DECOTE)
			else:
				prioritaire = True
		out.append((item_id, item, max(0.0, min(1.0, p)), prioritaire))
	return out


def ordre_de_tirage(pieces: list, rand_fn=random.random) -> list:
	"""Prioritaires d'abord, chaque bloc mélangé (tri sur une clé tirée)."""
	cles = [(0 if prio else 1, rand_fn()) for _, _, _, prio in pieces]
	return [p for _, p in sorted(zip(cles, pieces), key=lambda c: c[0])]
