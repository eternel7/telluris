"""Catalogue d'administration des MATIÈRES DE FABRICATION (/admin/matieres).

Pur : les docs `item:*` sont INJECTÉS. Une matière = un item qui apporte quelque chose à une
pièce sur mesure (`fabrication.apporte`, SOURCE UNIQUE de la question). Ses chiffres sont ceux
que le façonnage LIT (`fabrication.proprietes_matiere` : liste blanche + barème de la rareté),
jamais le bloc brut — sinon la vue comparerait des dégâts que le moteur n'applique pas.

Chaque entrée porte `valeurs` {colonne: nombre} ; les colonnes sont DÉRIVÉES des données
(une caractéristique ou une clé d'effet n'existe que si une matière la porte). Les dés
comptent par leur MOYENNE (1D6 → 3,5), la notation restant affichée.

Familles de pièces : un tag `fabrication_<x>` ouvre la matière aux pièces dont
`commande.tags_fabrication` le contient ; la famille de ces pièces (`fabrication.famille_piece`)
dit quels bonus elles RETIENNENT (`fabrication.CLES_PAR_FAMILLE`) — rien n'est recopié.
"""

import re

from models import character_stats
from utils import commande
from utils import elites
from utils import exigence_caract
from utils import fabrication
from utils import marche

PREFIXE_TAG = commande.TAG_FABRICATION_PREFIXE

# Colonnes fixes : (clé, libellé court, groupe, clé de fabrication filtrée par famille).
# L'ordre est celui de l'affichage ; les colonnes que NULLE matière ne porte sont retirées.
COLONNES_FIXES = (
	("bonus_degats", "Dég.", "attaque", "bonus_degats"),
	("des", "Dés (moy.)", "attaque", fabrication.CLE_DES),
	("bonus_cc", "CC", "attaque", "bonus_cc"),
	("bonus_cd", "CD", "attaque", "bonus_cd"),
	("bonus_crit", "Crit. %", "attaque", "bonus_crit"),
	("bonus_crit_degats", "Dég. crit. %", "attaque", "bonus_crit_degats"),
	("portee", "Portée", "attaque", "portee"),
	("bonus_initiative", "Init.", "attaque", "bonus_initiative"),
	("bonus_pa", "PA", "defense", "bonus_pa"),
	("bonus_pv", "PV", "defense", "bonus_pv"),
	("bonus_pm", "PM", "defense", "bonus_pm"),
	("bonus_malus_depl", "Malus dépl.", "defense", "bonus_malus_depl"),
)
COLONNES_ECONOMIE = (
	("valeur", "× valeur", "economie", None),
	("poids", "× poids", "economie", None),
	("rarete_conferee", "Rareté conférée", "economie", None),
	("rarete", "Rareté", "economie", None),
)
GROUPES = (
	{"cle": "attaque", "label": "⚔️ Attaque"},
	{"cle": "defense", "label": "🛡️ Défense"},
	{"cle": "caracs", "label": "💪 Caractéristiques"},
	{"cle": "effets", "label": "✨ Effets"},
	{"cle": "economie", "label": "💰 Économie"},
)

# Provenance d'une matière, dans l'ordre des pastilles (cf. `provenance_matiere`).
PROVENANCES = (
	{"cle": "butin", "label": "🦴 Butin unique",
	 "aide": "Ne s'obtient qu'en dépouille d'un monstre vaincu, telle quelle (Dard d'Abaddon, carcasse de Géryon…)"},
	{"cle": "decoupe", "label": "🪓 Découpe",
	 "aide": "Portion ou morceau tiré d'une carcasse"},
	{"cle": "autre", "label": "Autre",
	 "aide": "Récolte, artisanat, commerce, don, dépeçage…"},
)

_TERME_DES = re.compile(r"([+-]?)(\d*)D(\d+)|([+-]?)(\d+)")


def moyenne_des(notation) -> float:
	"""Espérance d'une notation de dés (`1D6+1` → 4,5 ; `2D4-1D6` → 1,5). Vide ⇒ 0."""
	s = character_stats.normalize_dice(notation)
	total = 0.0
	for m in _TERME_DES.finditer(s):
		if m.group(3):
			signe = -1 if m.group(1) == "-" else 1
			total += signe * int(m.group(2) or 1) * (int(m.group(3)) + 1) / 2
		elif m.group(5):
			total += (-1 if m.group(4) == "-" else 1) * int(m.group(5))
	return total


def echelle_raretes() -> list:
	"""Raretés de la plus commune à la plus rare : `MULT_RARETE` EST l'échelle."""
	return sorted(character_stats.MULT_RARETE, key=lambda r: character_stats.MULT_RARETE[r])


def _rang(rarete, echelle) -> int | None:
	return echelle.index(rarete) + 1 if rarete in echelle else None


def _nombre(v):
	if isinstance(v, bool):
		return None
	if isinstance(v, (int, float)):
		return v
	try:
		return float(v)
	except (TypeError, ValueError):
		return None


def _aplatir_effets(effets, prefixe="effets") -> dict:
	"""`{"buffs": {"F": -2}, "duree": 3}` → `{"effets.buffs.F": -2, "effets.duree": 3}`."""
	out = {}
	for k, v in (effets or {}).items():
		cle = f"{prefixe}.{k}"
		if isinstance(v, dict):
			out.update(_aplatir_effets(v, cle))
		else:
			n = _nombre(v)
			if n is not None:
				out[cle] = n
	return out


def valeurs_matiere(doc: dict, echelle=None) -> dict:
	"""Chiffres comparables d'une matière, tels que le façonnage les applique."""
	echelle = echelle or echelle_raretes()
	mods = fabrication.proprietes_matiere(doc)["modificateurs"]
	vals = {}
	for cle, _l, _g, source in COLONNES_FIXES:
		if cle == "des":
			moy = moyenne_des(mods.get(fabrication.CLE_DES))
			if moy:
				vals["des"] = moy
			continue
		n = _nombre(mods.get(source))
		if n:
			vals[cle] = n
	for stat, v in (mods.get("bonus") or {}).items():
		n = _nombre(v)
		if n:
			vals[f"bonus.{stat}"] = n
	vals.update({k: v for k, v in _aplatir_effets(mods.get("effets")).items() if v})
	for cle in fabrication.CLES_FACTEUR:
		if cle in mods:
			vals[cle] = round(fabrication._facteur(mods[cle]), 3)
	for cle, rarete in (("rarete_conferee", mods.get("rarete")),
						("rarete", fabrication.rarete_matiere(doc))):
		r = _rang(rarete, echelle)
		if r:
			vals[cle] = r
	return vals


def tags_matiere(doc: dict) -> list:
	return sorted(t for t in (doc.get("tags") or []) if str(t).startswith(PREFIXE_TAG))


def provenance_matiere(doc: dict) -> str:
	"""`butin` = dépouille laissée telle quelle par une espèce (`loot_defaut` + `source_espece`,
	posés par `combat._build_loot_item` et les générateurs) ; `decoupe` = pièce d'une carcasse
	(`portion_de`) ; sinon `autre`. ⚠️ `source_espece` seul ne suffit pas : les matières
	légendaires le portent alors qu'elles sortent d'un atelier."""
	if doc.get("portion_de"):
		return "decoupe"
	return "butin" if doc.get("loot_defaut") and doc.get("source_espece") else "autre"


def especes_uniques(espece_docs) -> set:
	"""Ids des espèces taguées `unique` (boss nommés). Lu sur l'ESPÈCE : une dépouille ne
	recopie pas toujours ses tags (le Dard d'Abaddon n'en porte aucun)."""
	return {d.get("_id") for d in espece_docs or [] if elites.TAG_UNIQUE in (d.get("tags") or [])}


def entree_matiere(doc: dict, echelle=None, uniques=frozenset()) -> dict:
	mods = fabrication.proprietes_matiere(doc)["modificateurs"]
	return {
		"id": doc.get("_id", ""),
		"nom": doc.get("nom") or doc.get("_id", ""),
		"icon": doc.get("icon") or "",
		"nom_fabrication": fabrication.proprietes_matiere(doc)["nom"],
		"categorie": doc.get("categorie") or "",
		"sous_categorie": doc.get("sous_categorie") or "",
		"rarete": fabrication.rarete_matiere(doc),
		"rarete_conferee": mods.get("rarete") or "",
		"des": character_stats.normalize_dice(mods.get(fabrication.CLE_DES)),
		"tags": tags_matiere(doc),
		"familles_matiere": fabrication.familles_matiere(doc),
		"creature": fabrication.creature_matiere(doc),
		"provenance": provenance_matiere(doc),
		"creature_unique": doc.get("source_espece") in uniques,
		"valeurs": valeurs_matiere(doc, echelle),
		"pouvoirs": list(mods.get(fabrication.CLE_POUVOIRS) or []),
		"doc": doc,
	}


def _libelle_cle(cle: str) -> str:
	"""`bonus.F` → `F` ; `effets.buffs.Ag` → `Ag (cible)` ; `effets.regen_pv` → `regen pv`."""
	parties = cle.split(".")
	if parties[0] == "bonus":
		return parties[1]
	if parties[:2] == ["effets", "buffs"]:
		return f"{parties[2]} (cible)"
	return " ".join(parties[1:]).replace("_", " ")


def colonnes(entrees: list) -> list:
	"""Colonnes présentes dans les données, dans l'ordre des groupes."""
	presentes = set()
	for e in entrees:
		presentes.update(e["valeurs"])
	cols = [{"cle": c, "label": l, "groupe": g, "source": s}
			for c, l, g, s in COLONNES_FIXES if c in presentes]
	ordre_stats = list(exigence_caract.STATS)
	caracs = sorted((c for c in presentes if c.startswith("bonus.")),
					key=lambda c: (ordre_stats.index(c[6:]) if c[6:] in ordre_stats else 99, c))
	cols += [{"cle": c, "label": _libelle_cle(c), "groupe": "caracs", "source": "bonus"} for c in caracs]
	effets = sorted(c for c in presentes if c.startswith("effets."))
	cols += [{"cle": c, "label": _libelle_cle(c), "groupe": "effets", "source": "effets"} for c in effets]
	cols += [{"cle": c, "label": l, "groupe": g, "source": s}
			 for c, l, g, s in COLONNES_ECONOMIE if c in presentes]
	return cols


def familles_pieces(item_docs: list, tags: set) -> list:
	"""Pastilles de famille : un tag `fabrication_*` porté par au moins une matière, avec les
	familles des pièces qu'il ouvre (`famille_piece` des docs dont `tags_fabrication` le
	contient, variantes exclues) et leur nombre. Un tag qu'aucune pièce n'ouvre reste listé (`pieces` = 0) :
	c'est un diagnostic (cf. `⚒ arc` au graphe des recettes)."""
	familles = {t: set() for t in tags}
	nb = {t: 0 for t in tags}
	for doc in item_docs:
		# Une matière n'est pas une pièce ; une VARIANTE est la pièce d'un joueur, pas un modèle.
		if fabrication.apporte(doc) or marche.est_variante(doc):
			continue
		ouverts = commande.tags_fabrication(doc) & tags
		if not ouverts:
			continue
		fam = fabrication.famille_piece(doc)
		for t in ouverts:
			nb[t] += 1
			if fam:
				familles[t].add(fam)
	ordre = list(fabrication.CLES_PAR_FAMILLE)
	return [{"tag": t, "label": t[len(PREFIXE_TAG):].replace("_", " "), "pieces": nb[t],
			 "familles": sorted(familles[t], key=ordre.index)}
			for t in sorted(tags)]


def catalogue(item_docs: list, espece_docs: list | None = None) -> dict:
	"""Payload de /admin/matieres/data."""
	echelle = echelle_raretes()
	uniques = especes_uniques(espece_docs)
	entrees = sorted((entree_matiere(d, echelle, uniques) for d in item_docs or [] if fabrication.apporte(d)),
					 key=lambda e: (e["nom"].lower(), e["id"]))
	tags = {t for e in entrees for t in e["tags"]}
	return {
		"entrees": entrees,
		"colonnes": colonnes(entrees),
		"groupes": list(GROUPES),
		"familles": familles_pieces(item_docs or [], tags),
		"raretes": echelle,
		"provenances": list(PROVENANCES),
		"cles_par_famille": {f: sorted(c) for f, c in fabrication.CLES_PAR_FAMILLE.items()},
		"cles_filtrees": sorted(set(fabrication.CLES_FILTREES_FAMILLE)),
		"libelles_familles_matiere": dict(fabrication.LIBELLES_FAMILLE),
	}
