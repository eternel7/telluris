"""Variantes d'équipement des monstres, FABRIQUÉES À LA VOLÉE selon le profil (pur ; Auteur,
09/12).

Une pièce tirée par `combat.roll_monster_equipment` peut devenir une VARIANTE sur mesure —
la même que fabrique un artisan (`utils/fabrication`, bloc `fabrication`, recette
`sur_commande`) — combinant la pièce de base et 1 à 3 matières :
  · toute matière qui APPORTE (`fabrication.apporte`) peut entrer — aucun tag dédié (Auteur,
    09/12) : le tri se fait par la famille de la pièce, comme chez un artisan ;
  · ACCEPTÉES par la pièce comme chez un artisan : bloc `fabrication` qui apporte, tag
    `fabrication_<famille de la pièce>` (`commande.tags_fabrication`), aucune combinaison
    interdite (un métal, une matière par famille, une partie par créature) ;
  · RARETÉ du PALIER = niveau du profil (`MONSTRE_VARIANTE_PALIER_NIVEAU`), repli vers les
    paliers inférieurs si aucune matière ne convient ; nombre de matières par palier
    (`MONSTRE_VARIANTE_MATIERES`) ;
  · tirage PONDÉRÉ : thème de l'espèce (tags partagés avec la matière ou la créature dont elle
    vient, × `MONSTRE_VARIANTE_POIDS_THEME`) et région (ressources et créatures des lieux où
    l'espèce vit, × `MONSTRE_VARIANTE_POIDS_REGION`).
UNE variante par (espèce, pièce, palier) : le tirage est semé par ce triplet, donc le même
spécimen porte toujours la même — la base ne grossit que d'un doc par combinaison.
Tombée au butin, la variante est un objet comme un autre (Auteur : « telle quelle »).
DB injectée (`get_doc_fn`, `find_docs_fn`, `save_doc_fn`) ; `save_doc_fn=None` ⇒ on ne
crée rien (simulateur, potentiel) : seule une variante déjà en base est portée, sinon la pièce
de base.
"""
from __future__ import annotations

import hashlib
import random
import time

from models import character_stats
from utils import fabrication

PALIERS = ("commun", "peu_commun", "rare", "tres_rare", "legendaire")
# Tags d'espèce qui ne disent rien de son THÈME (comportement, forme, gabarit).
PREFIXES_SANS_THEME = ("ia_", "magie_", "pieges_")
TAGS_SANS_THEME = {"humanoide", "unique", "chef", "nuee", "vol", "boss", "geant",
				   "insensible_furtivite", "solitaire", "furtif"}

# Index région par espèce, mémoïsé par PROCESS (contenu des lieux, qui bouge rarement).
INDEX_TTL = 3600
_INDEX: dict = {"t": 0.0, "par_espece": None}


# Matières qui apportent, mémoïsées par PROCESS (une lecture au plus par TTL, pas une par pièce).
_UNIVERS: dict = {"t": 0.0, "docs": None}


def reset_index() -> None:
	_INDEX["t"], _INDEX["par_espece"] = 0.0, None
	_UNIVERS["t"], _UNIVERS["docs"] = 0.0, None


def univers_matieres(find_docs_fn, now: float | None = None) -> list:
	"""Matières qui apportent quelque chose à une pièce (`fabrication.apporte`), variantes
	exclues (leur bloc `fabrication` porte `base_item`). Une lecture par TTL, pas une par pièce."""
	t = time.time() if now is None else now
	if _UNIVERS["docs"] is None or t - _UNIVERS["t"] > INDEX_TTL:
		docs = find_docs_fn({"type": "item"}) or []
		_UNIVERS["docs"] = [m for m in docs if fabrication.apporte(m)
							and not (m.get("fabrication") or {}).get("base_item")]
		_UNIVERS["t"] = t
	return _UNIVERS["docs"]


def palier_de(profil: dict | None) -> str | None:
	"""Rareté visée par ce profil (`MONSTRE_VARIANTE_PALIER_NIVEAU`, au-delà du plus haut
	niveau : le dernier). Profil absent ou barème vide ⇒ None (aucune variante)."""
	if not profil:
		return None
	bareme = {}
	for k, v in (character_stats.MONSTRE_VARIANTE_PALIER_NIVEAU or {}).items():
		try:
			if v in PALIERS:
				bareme[int(k)] = v
		except (TypeError, ValueError):
			continue
	if not bareme:
		return None
	try:
		niveau = max(1, int(profil.get("niveau") or 1))
	except (TypeError, ValueError):
		niveau = 1
	if niveau in bareme:
		return bareme[niveau]
	return bareme[max(bareme)] if niveau > max(bareme) else None


def nb_matieres(palier: str) -> int:
	try:
		return max(1, min(3, int((character_stats.MONSTRE_VARIANTE_MATIERES or {}).get(palier, 1))))
	except (TypeError, ValueError):
		return 1


def tags_theme(espece: dict) -> set:
	return {str(t) for t in (espece or {}).get("tags") or []
			if str(t) not in TAGS_SANS_THEME and not str(t).startswith(PREFIXES_SANS_THEME)}


def matiere_eligible(matiere: dict, base_doc: dict, tags_piece: set) -> bool:
	tags = set(matiere.get("tags") or [])
	return (fabrication.apporte(matiere) and not (matiere.get("fabrication") or {}).get("base_item")
			and bool(tags_piece & tags))


def construire_index(lieux: list, peupler_fn) -> dict:
	"""`{espece_id: {"ressources": set(item_id), "especes": set(espece_id)}}` : ce que
	produisent les lieux où chaque espèce vit, et qui y vit avec elle. `peupler_fn(lieu)` =
	contenu EFFECTIF du lieu (`zones.peupler_lieu`, seul lecteur des rencontres/ressources)."""
	par_espece: dict = {}
	for lieu in lieux or []:
		p = peupler_fn(lieu) or {}
		especes = {e.get("espece") for e in p.get("rencontres") or [] if e.get("espece")}
		ressources = {r.get("ressource") for r in p.get("ressources") or [] if r.get("ressource")}
		for e in especes:
			ent = par_espece.setdefault(e, {"ressources": set(), "especes": set()})
			ent["ressources"] |= ressources
			ent["especes"] |= especes
	return par_espece


def index_regions(find_docs_fn, get_doc_fn, now: float | None = None) -> dict:
	from utils import zones   # paresseux : zones tire des modules lourds
	t = time.time() if now is None else now
	if _INDEX["par_espece"] is None or t - _INDEX["t"] > INDEX_TTL:
		lieux = find_docs_fn({"type": "lieu"}) or []
		_INDEX["par_espece"] = construire_index(lieux, lambda l: zones.peupler_lieu(l, get_doc_fn))
		_INDEX["t"] = t
	return _INDEX["par_espece"]


def poids_matiere(matiere: dict, espece: dict, region: dict | None, theme: set,
				  get_doc_fn) -> float:
	"""1, + `POIDS_THEME` si la matière (ou la créature dont elle vient) partage un tag de
	thème avec l'espèce, + `POIDS_REGION` si elle vient d'un lieu où l'espèce vit."""
	poids = 1.0
	source = fabrication.creature_matiere(matiere)
	tags_source = set((get_doc_fn(source) or {}).get("tags") or []) if source else set()
	if theme & (set(matiere.get("tags") or []) | tags_source):
		poids += float(character_stats.MONSTRE_VARIANTE_POIDS_THEME)
	if region and (matiere.get("_id") in region["ressources"] or source in region["especes"]):
		poids += float(character_stats.MONSTRE_VARIANTE_POIDS_REGION)
	return poids


def graine(espece_id: str, base_id: str, palier: str) -> int:
	return int(hashlib.sha256(f"{espece_id}|{base_id}|{palier}".encode()).hexdigest()[:12], 16)


def _tirer_pondere(rng: random.Random, candidats: list) -> int:
	total = sum(p for _m, p in candidats)
	x = rng.random() * total
	for i, (_m, p) in enumerate(candidats):
		x -= p
		if x <= 0:
			return i
	return len(candidats) - 1


def choisir_matieres(base_doc: dict, espece: dict, palier: str, univers: list,
					 region: dict | None, get_doc_fn, tags_piece: set) -> list:
	"""`[(matiere_doc, 1), …]` — 1 à 3 matières (selon le palier) ACCEPTÉES par la pièce, de la
	rareté du palier ou, à défaut, du palier inférieur le plus proche ; [] si aucune. Tirage
	DÉTERMINISTE (semé par espèce, pièce, palier), sans combinaison interdite."""
	eligibles = [m for m in univers if matiere_eligible(m, base_doc, tags_piece)]
	idx = PALIERS.index(palier)
	for rang in range(idx, -1, -1):
		au_palier = [m for m in eligibles if fabrication.rarete_matiere(m) == PALIERS[rang]]
		if au_palier:
			break
	else:
		return []
	theme = tags_theme(espece)
	rng = random.Random(graine(espece.get("_id", ""), base_doc.get("_id", ""), palier))
	candidats = sorted(((m, poids_matiere(m, espece, region, theme, get_doc_fn)) for m in au_palier),
					   key=lambda c: c[0].get("_id", ""))
	choisies: list = []
	while candidats and len(choisies) < nb_matieres(palier):
		m, _p = candidats.pop(_tirer_pondere(rng, candidats))
		essai = choisies + [(m, 1)]
		if fabrication.conflits_combinaison(essai) or fabrication.metaux_combines(essai):
			continue
		choisies = essai
	return choisies


def variante_pour(base_id: str, espece: dict, profil: dict | None, get_doc_fn, find_docs_fn,
				  save_doc_fn=None, rand_fn=random.random) -> str:
	"""Id de la pièce que porte CE spécimen : la variante de son palier (créée en base au
	besoin si `save_doc_fn`), ou `base_id` (pas de profil, pas de chance, aucune matière,
	création interdite et variante absente, collision d'`_id`)."""
	palier = palier_de(profil)
	if palier is None or rand_fn() >= float(character_stats.MONSTRE_VARIANTE_PROBA):
		return base_id
	base_doc = get_doc_fn(base_id)
	if not base_doc or base_doc.get("fabrication"):
		return base_id   # pièce absente, ou déjà une variante : on ne refabrique pas
	from utils import commande, marche   # paresseux : commande tire marche (cycle à l'import)
	if marche.TAG_NON_PERSONNALISABLE in (base_doc.get("tags") or []):
		return base_id   # pièce unique : portée et ramassée telle quelle
	tags_piece = commande.tags_fabrication(base_doc)
	univers = univers_matieres(find_docs_fn)
	region = index_regions(find_docs_fn, get_doc_fn).get(espece.get("_id"))
	matieres = choisir_matieres(base_doc, espece, palier, univers, region, get_doc_fn, tags_piece)
	if not matieres:
		return base_id
	norm = fabrication.normaliser_matieres([{"item": d["_id"], "quantite": q} for d, q in matieres])
	vid = fabrication.variante_id(base_doc, norm)
	existant = get_doc_fn(vid)
	if existant is not None:
		ok = (existant.get("fabrication") or {}).get("base_item") == base_id
		return vid if ok else base_id
	if save_doc_fn is None:
		return base_id
	try:
		doc, _cree = fabrication.assurer_variante(
			base_doc, matieres, {"_id": "", "categorie": ""}, get_doc_fn, save_doc_fn,
			now=int(time.time()), **commande.prix_variante(base_doc, matieres))
	except ValueError:
		return base_id
	return doc["_id"]
