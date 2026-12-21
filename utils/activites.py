"""Activité du moment — ⋮ du bouton « ⌛ Attendre un tour » de /play (pur).

Le personnage peut s'occuper À UNE activité dans le lieu courant (chasser, chercher du bois,
cueillir, prospecter, chercher des pierres), sans rapport obligé avec une quête. Champ
`character["activite"]` : `{"cle": <ACTIVITES[i].cle>, "lieu": <lieu_id>}`, à part de la
`focalisation` (🧭 continue de guider pendant qu'on cueille).

- Portée : le lieu où elle a été posée. Effacée à l'arrivée dans un autre lieu
  (`routers/user._effets_arrivee`), et INERTE si le lieu courant n'est plus le sien
  (défense en profondeur : débarquement, banc 🧪…).
- Offre : seules les activités que la CASE rend possibles, dans le lieu PEUPLÉ
  (`zones.peupler_lieu`) : une zone active à cette case dont la `table_evenements` porte le
  type visé (`combat` / `ressource`, poids > 0) ET du contenu de l'activité dans les zones
  actives (rencontres pour la chasse, ressource de la famille sinon). Au cœur d'une cité, hors
  des zones de nature, rien. Recalculée à chaque pas (le menu suit la case).
- Effet, à chaque tour (pas ET attente) : le poids des entrées `table_evenements` du type
  visé (`combat` / `ressource`) × `FOCUS_ACTIVITE_EVENEMENT_MULT` dans les zones où l'activité
  a de quoi s'exercer ; à la récolte, les ressources de la famille × `FOCUS_ACTIVITE_CIBLE_MULT`.
- Cumul avec 🎯 quête : un seul biais par type de tirage, celui de la quête d'abord
  (`zones.resolve_zone_event` reçoit les boosts dans cet ordre ; `resolve_recolte` préfère le
  favori de la quête quand il est au pool).

Famille d'une ressource : LUE dans la donnée (catégorie, sous-catégorie, tags de l'item)
contre les clés de `ACTIVITES[*].familles` — jamais d'id d'item en dur.
"""

import models.character_stats as character_stats
from utils.zones import cles_actives, compute_zone_intensity, load_zone_defs_for_lieu

# Ordre = ordre du menu. `evenement` = type d'entrée de `table_evenements` favorisé.
# `familles` : clés comparées (en minuscules) à la catégorie, la sous-catégorie et aux tags
# d'une ressource — relevées dans le dump du 21/12 (sous-catégories des ressources posées).
ACTIVITES = (
	{"cle": "chasse", "icone": "🏹", "label": "Chasser", "evenement": "combat"},
	{"cle": "bois", "icone": "🌲", "label": "Chercher du bois", "evenement": "ressource",
	 "familles": frozenset({"arbre", "bois", "seve"})},
	{"cle": "cueillette", "icone": "🌸", "label": "Cueillir", "evenement": "ressource",
	 "familles": frozenset({"herbe", "fleur", "plante", "racine", "champignon",
							"graines", "grain", "legume", "fruit"})},
	{"cle": "prospection", "icone": "⛏", "label": "Prospecter", "evenement": "ressource",
	 "familles": frozenset({"metal", "minerai", "fer", "metaux_precieux"})},
	{"cle": "pierre", "icone": "🪨", "label": "Chercher des pierres", "evenement": "ressource",
	 "familles": frozenset({"pierre", "sel_gemme"})},
)
_PAR_CLE = {a["cle"]: a for a in ACTIVITES}


def definition(cle) -> dict | None:
	return _PAR_CLE.get(cle) if isinstance(cle, str) else None


def _cles_item(item: dict | None) -> set:
	"""Catégorie, sous-catégorie et tags d'un item, en minuscules."""
	item = item or {}
	cles = {str(t).lower() for t in (item.get("tags") or []) if t}
	for champ in ("categorie", "sous_categorie"):
		if item.get(champ):
			cles.add(str(item[champ]).lower())
	return cles


def item_de_famille(item: dict | None, activite: dict) -> bool:
	return bool(_cles_item(item) & (activite.get("familles") or frozenset()))


def _zones_de(lieu_peuple: dict, activite: dict, get_doc_fn) -> tuple:
	"""(zones où l'activité a de quoi s'exercer, items de sa famille) dans le lieu PEUPLÉ."""
	zones: set = set()
	items: list = []
	if activite["evenement"] == "combat":
		for e in (lieu_peuple or {}).get("rencontres") or []:
			if e.get("espece"):
				zones.update(e.get("zones") or [])
		return zones, items
	for e in (lieu_peuple or {}).get("ressources") or []:
		iid = e.get("ressource")
		if iid and item_de_famille(get_doc_fn(iid), activite):
			zones.update(e.get("zones") or [])
			if iid not in items:
				items.append(iid)
	return zones, items


def _actifs_a(lieu_peuple: dict, position: dict | None, get_doc_fn) -> tuple:
	"""(clés de localisation actives, zone-defs actives) à la case `position`."""
	placements = (lieu_peuple or {}).get("zone_influences") or []
	if not placements:
		return set(), []
	pos = position or {}
	px, py = pos.get("x", 0), pos.get("y", 0)
	zone_defs = load_zone_defs_for_lieu(lieu_peuple, get_doc_fn)
	actifs = [p for p in placements
			  if zone_defs.get(p.get("zone"))
			  and compute_zone_intensity(px, py, p, zone_defs[p["zone"]]) > 0.0]
	return cles_actives(actifs), [zone_defs[p["zone"]] for p in actifs]


def _evenement_possible(zone_defs: list, type_evt: str) -> bool:
	return any(e.get("type") == type_evt and (e.get("poids", 1) or 0) > 0
			   for zd in zone_defs for e in (zd.get("table_evenements") or []))


def activites_du_lieu(lieu_peuple: dict | None, get_doc_fn, position: dict | None) -> list:
	"""Entrées du menu ⋮ à la case `position` : `[{cle, icone, label}]`, dans l'ordre de
	`ACTIVITES`. Vide hors de toute zone d'influence active (cœur de cité, lieu sans zone)."""
	cles, defs = _actifs_a(lieu_peuple, position, get_doc_fn)
	if not cles:
		return []
	return [{"cle": a["cle"], "icone": a["icone"], "label": a["label"]}
			for a in ACTIVITES
			if _evenement_possible(defs, a["evenement"])
			and _zones_de(lieu_peuple, a, get_doc_fn)[0] & cles]


# ── État ──────────────────────────────────────────────────────────────────────

def activite_de(character: dict) -> dict | None:
	"""Définition de l'activité en cours, ou None (absente, inconnue, ou posée ailleurs)."""
	a = (character or {}).get("activite")
	if not isinstance(a, dict) or a.get("lieu") != (character or {}).get("lieu"):
		return None
	return definition(a.get("cle"))


def poser(character: dict, cle: str | None) -> None:
	"""Pose l'activité `cle` dans le lieu courant ; None / vide l'efface. Mute sans sauver."""
	if not cle:
		character.pop("activite", None)
		return
	character["activite"] = {"cle": cle, "lieu": character.get("lieu")}


def effacer(character: dict) -> None:
	character.pop("activite", None)


def payload(character: dict) -> dict | None:
	"""`{cle, icone, label}` pour le client, ou None."""
	a = activite_de(character)
	return {"cle": a["cle"], "icone": a["icone"], "label": a["label"]} if a else None


# ── Biais des tirages ─────────────────────────────────────────────────────────

def boost_zone_event(character: dict, lieu_peuple: dict, get_doc_fn) -> dict | None:
	"""Boost à passer à `zones.resolve_zone_event` (même forme que celui de la focalisation),
	ou None si aucune activité ou rien à en faire ici."""
	a = activite_de(character)
	if not a:
		return None
	zones, _ = _zones_de(lieu_peuple, a, get_doc_fn)
	if not zones:
		return None
	return {"type": a["evenement"], "mult": character_stats.FOCUS_ACTIVITE_EVENEMENT_MULT,
			"zones": zones}


def favoris_recolte(character: dict, lieu_peuple: dict, get_doc_fn) -> dict | None:
	"""`{item_id: FOCUS_ACTIVITE_CIBLE_MULT}` des ressources de la famille, pour
	`zones.resolve_recolte(favoris=…)`, ou None."""
	a = activite_de(character)
	if not a or a["evenement"] != "ressource":
		return None
	_, items = _zones_de(lieu_peuple, a, get_doc_fn)
	return {i: character_stats.FOCUS_ACTIVITE_CIBLE_MULT for i in items} or None
