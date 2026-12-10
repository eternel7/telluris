"""Élites et boss (pur ; Auteur, 09/12) : AFFIXES d'élite tirés au spawn et PHASES des boss.

AFFIXES : un spécimen de profil au moins `ELITE_AFFIXE_NIVEAU_MIN` (hors invocation et espèce
`unique`) reçoit, avec la chance de son niveau (`ELITE_AFFIXE_PROBA_NIVEAU`, repli
`ELITE_AFFIXE_PROBA`), 1 à `ELITE_AFFIXE_MAX` traits, nommés
dans son titre (« Ogre vigilant et enragé », accordés au `genre` / `pluriel` de l'espèce) :
  · vigilant   : + `ELITE_VIGILANT_DETECTION` à son seuil de détection ;
  · vengeur    : explose à sa mort — `ELITE_VENGEUR_PCT` de ses PV max à chaque ennemi au contact ;
  · regenerant : + `ELITE_REGENERANT_PCT` de ses PV max régénérés à chacun de ses tours ;
  · enrage     : sous `ELITE_ENRAGE_SEUIL` de ses PV, une fois, + `ELITE_ENRAGE_BUFF` en F et Ag ;
  · jumeau     : lié à un congénère du combat, PV PARTAGÉS (ils tombent ensemble) ;
  · mimetique  : retient la dernière capacité qu'on lui a lancée et la relance à son tour.
Le moteur (`combat.preparer_monstres`, `combat._reactions_elites`) applique ; ce module décide.

PHASES : un monstre `boss` change de comportement en passant chaque seuil de
`BOSS_PHASES_SEUILS` (part de ses PV max). Action de la phase n : `phases[n-1]` du doc espèce
s'il l'écrit (`invoquer` · `sol_en_feu` · `envol` · `protection`), sinon le défaut
(`action_de_phase`).
"""
from __future__ import annotations

import random

from models import character_stats
from utils import renfort_monstre

AFFIXES = ("vigilant", "vengeur", "regenerant", "enrage", "jumeau", "mimetique")
# (masculin, féminin, masculin pluriel, féminin pluriel)
ADJECTIFS = {
	"vigilant": ("vigilant", "vigilante", "vigilants", "vigilantes"),
	"vengeur": ("vengeur", "vengeresse", "vengeurs", "vengeresses"),
	"regenerant": ("régénérant", "régénérante", "régénérants", "régénérantes"),
	"enrage": ("enragé", "enragée", "enragés", "enragées"),
	"jumeau": ("jumeau", "jumelle", "jumeaux", "jumelles"),
	"mimetique": ("mimétique", "mimétique", "mimétiques", "mimétiques"),
}
ACTIONS_PHASE = ("invoquer", "sol_en_feu", "envol", "protection")
TAG_BOSS = "boss"
# Phases par défaut : ENVOL (esquive en plus, tours en l'air) et PROTECTION (soin en part des
# PV max, R en plus, tours de carapace) — modestes : une phase relance le combat, elle ne
# l'annule pas.
ENVOL_ESQUIVE, ENVOL_TOURS = 20, 2
PROTECTION_SOIN_PCT, PROTECTION_BUFF_R, PROTECTION_TOURS = 0.15, 15, 3
TAG_UNIQUE = "unique"


# ── Affixes ──────────────────────────────────────────────────────────────────

def eligible(espece: dict, monstre: dict) -> bool:
	if monstre.get("est_invocation") or TAG_UNIQUE in ((espece or {}).get("tags") or []):
		return False
	try:
		niveau = int(monstre.get("niveau") or 1)
	except (TypeError, ValueError):
		niveau = 1
	return niveau >= int(character_stats.ELITE_AFFIXE_NIVEAU_MIN)


def nombre_affixes(rand_fn=random.random) -> int:
	"""1 (65 %), 2 (25 %) ou 3 (10 %), plafonné à `ELITE_AFFIXE_MAX`."""
	r = rand_fn()
	n = 3 if r < 0.10 else (2 if r < 0.35 else 1)
	return max(1, min(n, int(character_stats.ELITE_AFFIXE_MAX)))


def proba_affixe(niveau=None) -> float:
	"""Chance d'affixe au niveau de profil : `ELITE_AFFIXE_PROBA_NIVEAU`, repli `ELITE_AFFIXE_PROBA`."""
	defaut = float(character_stats.ELITE_AFFIXE_PROBA)
	try:
		return float(renfort_monstre.valeur_bareme(character_stats.ELITE_AFFIXE_PROBA_NIVEAU, niveau, defaut))
	except (TypeError, ValueError):
		return defaut


def tirer_affixes(rand_fn=random.random, jumeau_possible: bool = False, niveau=None) -> list:
	"""Traits d'un spécimen, ou [] (chance `proba_affixe(niveau)`). `jumeau` seulement si un
	congénère libre l'attend (`jumeau_possible`)."""
	if rand_fn() >= proba_affixe(niveau):
		return []
	pool = [a for a in AFFIXES if a != "jumeau" or jumeau_possible]
	out = []
	for _ in range(nombre_affixes(rand_fn)):
		if not pool:
			break
		out.append(pool.pop(min(len(pool) - 1, int(rand_fn() * len(pool)))))
	return [a for a in AFFIXES if a in out]   # ordre canonique : titres stables


def adjectif(affixe: str, espece: dict | None) -> str:
	e = espece or {}
	formes = ADJECTIFS[affixe]
	return formes[(1 if e.get("genre") == "f" else 0) + (2 if e.get("pluriel") else 0)]


def titre(nom: str, affixes: list, espece: dict | None) -> str:
	"""« Ogre vigilant », « Ogre vigilant et enragé », « Harpie vigilante, vengeresse et
	enragée »."""
	mots = [adjectif(a, espece) for a in affixes if a in ADJECTIFS]
	if not mots:
		return nom
	if len(mots) == 1:
		return f"{nom} {mots[0]}"
	return f"{nom} {', '.join(mots[:-1])} et {mots[-1]}"


def appliquer_affixes(monstre: dict, affixes: list, espece: dict | None) -> None:
	"""Pose les traits sur le snapshot : titre, régénération ; le reste joue en combat."""
	if not affixes:
		return
	monstre["affixes"] = list(affixes)
	monstre["nom"] = titre(monstre.get("nom", "Monstre"), affixes, espece)
	if "regenerant" in affixes:
		bonus = max(1, round(int(monstre.get("pv_max", 1)) * float(character_stats.ELITE_REGENERANT_PCT)))
		monstre["regen_pv_base"] = int(monstre.get("regen_pv_base", 0) or 0) + bonus


def a_affixe(monstre: dict, affixe: str) -> bool:
	return affixe in ((monstre or {}).get("affixes") or [])


def bonus_detection(monstre: dict) -> int:
	return int(character_stats.ELITE_VIGILANT_DETECTION) if a_affixe(monstre, "vigilant") else 0


def degats_vengeur(monstre: dict) -> int:
	return max(1, round(int(monstre.get("pv_max", 1)) * float(character_stats.ELITE_VENGEUR_PCT)))


def doit_enrager(monstre: dict) -> bool:
	if not a_affixe(monstre, "enrage") or monstre.get("enrage_actif") or not monstre.get("vivant", True):
		return False
	pv_max = max(1, int(monstre.get("pv_max", 1)))
	return int(monstre.get("currentPV", 0)) <= pv_max * float(character_stats.ELITE_ENRAGE_SEUIL)


def partager_pv(a: dict, b: dict) -> None:
	"""JUMEAUX : la perte de PV de chacun depuis le dernier partage (`pv_lien`) est répartie
	sur les deux au prorata de leurs PV max ; ils tombent — ou se relèvent — ensemble."""
	ref_a = int(a.get("pv_lien", a.get("pv_max", 0)))
	ref_b = int(b.get("pv_lien", b.get("pv_max", 0)))
	perte = (ref_a - max(0, int(a.get("currentPV", 0)))) + (ref_b - max(0, int(b.get("currentPV", 0))))
	total_max = max(1, int(a.get("pv_max", 1)) + int(b.get("pv_max", 1)))
	part_a = round(perte * int(a.get("pv_max", 1)) / total_max)
	for m, ref, part in ((a, ref_a, part_a), (b, ref_b, perte - part_a)):
		m["currentPV"] = max(0, min(int(m.get("pv_max", 0)), ref - part))
		m["pv_lien"] = m["currentPV"]


def retenir_capacite(monstre: dict, source: dict, combat_doc: dict | None = None) -> None:
	"""MIMÉTIQUE : la capacité (`source`, sort ou compétence) qu'on vient de lui lancer devient
	la sienne — elle remplace la copie précédente."""
	if not a_affixe(monstre, "mimetique"):
		return
	sid = str((source or {}).get("id") or (source or {}).get("_id") or "")
	if not sid.startswith(("sort:", "competence:")) or monstre.get("mimetique_copie") == sid:
		return
	ancienne = monstre.get("mimetique_copie")
	if ancienne and monstre.get("mimetique_ajoutee"):   # jamais une capacité innée
		for c in ("sorts_connus", "competences_monstre"):
			if ancienne in (monstre.get(c) or []):
				monstre[c] = [x for x in monstre[c] if x != ancienne]
	cle = "sorts_connus" if sid.startswith("sort:") else "competences_monstre"
	ajoutee = sid not in (monstre.get(cle) or [])
	if ajoutee:
		monstre.setdefault(cle, []).append(sid)
	monstre["mimetique_copie"] = sid
	monstre["mimetique_ajoutee"] = ajoutee
	if combat_doc is not None:
		combat_doc.setdefault("log", []).append({
			"tour": combat_doc.get("tour", 0), "acteur": monstre.get("nom", "?"), "kind": "sys",
			"texte": f"🪞 {monstre.get('nom', '?')} retient {source.get('nom', 'la capacité')} et s'apprête à l'imiter.",
		})


# ── Phases des boss ─────────────────────────────────────────────────────────

def est_boss(monstre: dict) -> bool:
	return TAG_BOSS in ((monstre or {}).get("tags") or []) and not monstre.get("est_invocation")


def seuils() -> list:
	return sorted((float(s) for s in character_stats.BOSS_PHASES_SEUILS or []), reverse=True)


def phase_atteinte(monstre: dict) -> int:
	"""Nombre de seuils de `BOSS_PHASES_SEUILS` franchis par ses PV (0 = intact)."""
	pv_max = max(1, int(monstre.get("pv_max", 1)))
	ratio = int(monstre.get("currentPV", 0)) / pv_max
	return sum(1 for s in seuils() if ratio <= s)


def action_de_phase(n: int, phases_espece, peut_invoquer: bool, vole: bool) -> str:
	"""Action de la phase `n` (1 = premier seuil) : `phases_espece[n-1]` si l'espèce l'écrit
	(action connue), sinon le défaut — 1ʳᵉ : il invoque s'il le peut, s'envole s'il vole, sinon
	embrase le sol ; 2ᵉ : il se protège et se soigne ; au-delà : le sol en feu."""
	if isinstance(phases_espece, list) and 0 < n <= len(phases_espece):
		ecrite = str(phases_espece[n - 1] or "")
		if ecrite in ACTIONS_PHASE:
			return ecrite
	if n == 1:
		return "invoquer" if peut_invoquer else ("envol" if vole else "sol_en_feu")
	if n == 2:
		return "protection"
	return "sol_en_feu"
