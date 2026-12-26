# utils/chasse.py
# Quêtes de « chasse » : traquer et tuer UN ennemi d'une espèce donnée, marqué d'un PROFIL
# ÉLEVÉ, dans un lieu précis. Deux canaux :
# - Le TABLEAU de la guilde (`categorie:"guilde_aventurier"`) — grade visé = `max−1`.
# - Le PNJ du COMPTOIR (`categorie:"guilde_aventurier_comptoir"`) — grade visé = `max`, et
#   seulement comme CONDITION de gain de rang de guilde (rang propre à la cité = lieu_parent).
#   Une narration pré-combat annonce l'élite « couverte du sang de ses victimes ».
#
# Le grade (profil) est RÉSOLU À LA GÉNÉRATION (pas au combat) : à partir du lieu cible, d'une
# position dans une zone d'influence qui contient l'espèce, et de la distribution de grades
# résolue à cette position (`resolve_profil_weights`), FILTRÉE par `restriction_tags ⊆ tags de
# l'espèce` (un loup sans tag « magie » ne devient jamais un profil « magie »). Le `profil_id`
# est stocké dans l'objectif ; au combat, un seul monstre de l'espèce, s'il est tiré
# naturellement, se voit forcer ce profil (cf. routers/combat.py).
#
# Rang de guilde v1 = prestige/affichage seul : stocké par cité dans
# `character["rangs_guilde"] = {"lieu:auxerre": "F"}` (échelle recrutement.RANGS), sans effet
# mécanique encore. L'offre de rang est tirée à l'entrée du comptoir et persistée en champ
# transitoire `character["rang_offert"]` — même sémantique que `transport_offert`/`pnj_present`.
#
# ⚠️ Chaque guilde a son PLAFOND (`rang_max` sur le doc du comptoir, défaut world-var
# `RANG_GUILDE_MAX_DEFAUT = "D"`) : elle ne promeut pas au-delà de ce que son bestiaire justifie.
# Sans lui, le comptoir d'Auxerre proposait de passer D → C pour des loups et des sangliers.
# Aller plus haut demande la guilde d'une AUTRE cité — c'est le plafond, et non le sommet de
# l'échelle, qui coupe les offres (`rang_plafond_atteint`) et arme le flag de dialogue `rang_max`.
#
# ⚠️ PLANCHER de puissance : la cible d'une épreuve de rang doit atteindre le potentiel
# (`potentiel.potentiel_menace` : combat × fuite interdite) minimum du rang VISÉ (world-var `QUETE_RANG_POTENTIEL_MIN`), sans quoi on montait de rang en
# abattant un écureuil. Aucune cible au niveau ⇒ pas d'épreuve (fail-closed, comme le plafond).
# PLAFOND préféré : sous le plancher du rang d'APRÈS (`potentiel_max_pour`) ; à défaut, la cible
# la plus faible au-dessus — une épreuve pour B n'exige plus une bête de rang S.
# ZONE préférée (avant le plafond) : la pire rencontre possible autour de la cible reste sous le
# plancher du rang visé + 2 (`menace_zone_max_pour`) — plus de nosferatu D au milieu des dragons S+.
# RENCONTRE GARANTIE : un combat lancé dans le 3×3 d'une épreuve de rang n'oppose que l'espèce
# traquée (`epreuve_rang_ici`, appliqué par `start_combat`) — plus de loterie dans un pool de 20.
#
# Logique pure (DB injectée : get_doc_fn / find_docs_fn), mute sans save — l'endpoint persiste.
# Pattern de utils/transport.py. World-vars lues via le module (jamais from-import).

import random
import uuid

from models import character_stats
from utils.zones import (
	load_zone_defs_for_lieu, compute_zone_intensity, resolve_profil_weights,
	profils_compatibles, peupler_lieu, placement_couvre,
)
from utils.characters import lieu_label, item_ref_id, item_ref_lieu
from utils.recrutement import RANGS, CARTE_AVENTURIER_ITEM_ID, porte_carte_valable, carte_valable_dans
from utils import accord_espece, atteignable, quetes


# Paramètres de génération du grade : « le plus haut possible » vs « juste en dessous ».
TIER_MAX = "max"
TIER_MAX_MOINS_1 = "max_moins_1"

# Marge de sécurité, en cases, entre la position d'une chasse et le bord de la carte : le joueur
# doit pouvoir tourner autour de la case cible (zone 3×3 de `dans_zone_chasse`) sans buter sur le
# vide, et l'overlay 🗺️ recadre une fenêtre CENTRÉE dessus — collée au bord, elle serait à moitié
# hors image.
MARGE_BORDS = 2


def est_comptoir(lieu_doc: dict) -> bool:
	"""Le lieu est-il un comptoir de guilde (donneur des quêtes de RANG) ?"""
	return (lieu_doc or {}).get("categorie") == "guilde_aventurier_comptoir"


# ── Lieux & position de chasse ───────────────────────────────────────────────────

def lieux_chasse_de(cite_id: str, get_doc_fn, find_docs_fn) -> list:
	"""Lieux où une quête de chasse de la cité peut se dérouler : la cité elle-même PLUS
	ses lieux rattachés (`lieu_parent == cité`) qui portent à la fois `rencontres` et
	`zone_influences` (sans quoi ni espèce à traquer, ni zone où résoudre le grade).
	Aujourd'hui seule la cité Auxerre remplit ça ; l'ouverture aux enfants est future-proof.

	⚠️ Requête PROJETÉE sur les seuls champs consommés en aval — sans quoi elle rapatrie les
	`cells` de chaque enfant de la cité (44 docs, ~30 Ko à Auxerre) pour n'en garder que des
	`_id`. Les champs listés sont exactement ceux que lisent `especes_du_parent`,
	`position_de_chasse`, `_profils_compatibles` et `_construire_quete_rang` (`label`), plus
	`image` (lieu de ville ⇒ grades plafonnés dans la menace de zone, `menace_zone`)."""
	out = []
	cite = peupler_lieu(get_doc_fn(cite_id), get_doc_fn) if cite_id else None
	if cite is not None:
		out.append(cite)
	enfants = (find_docs_fn(
		{"type": "lieu", "lieu_parent": cite_id},
		["_id", "type", "label", "nom", "rencontres", "zone_influences", "profil_weights", "dimensions",
		 "image", "tags", "lieu_parent", "exclusions"],
	) or []) if cite_id else []
	for l in enfants:
		if l.get("_id") == cite_id:
			continue
		# Contenu EFFECTIF (`zones.peupler_lieu`) : les défauts des zones font un gibier.
		l = peupler_lieu(l, get_doc_fn)
		if l.get("rencontres") and l.get("zone_influences"):
			# La grille, hors projection, pour les seuls enfants retenus : la case visée doit se rejoindre à pied.
			complet = get_doc_fn(l.get("_id")) or {}
			out.append({**l, **{k: complet[k] for k in ("cells", "nav", "_rev") if k in complet}})
	return out


def pays_de_chasse(cite_doc: dict, get_doc_fn, find_docs_fn) -> list:
	"""Pays relié à une CAPITALE par une route ouverte (`quetes.pays_relies`) qui porte à la fois
	`rencontres` et `zone_influences` — mêmes exigences que `lieux_chasse_de`. Vide hors capitale
	(aucune requête alors)."""
	cite_id = (cite_doc or {}).get("_id")
	if not cite_id or cite_doc.get("sous_categorie") != "capitale":
		return []
	connexions = find_docs_fn({"type": "connection", "nodes": {"$elemMatch": {"lieu": cite_id}}}) or []
	return [p for p in quetes.pays_relies(cite_doc, connexions, get_doc_fn)
			if p.get("rencontres") and p.get("zone_influences")]


def _zones_de_lespece(lieu_doc: dict, espece_id: str) -> set:
	"""Clés de localisation (`rencontres[].zones` d'un lieu PEUPLÉ : zones, ou `<zone>@<i>` d'un
	placement à contenu propre) où l'espèce peut apparaître."""
	return {
		z for r in (lieu_doc or {}).get("rencontres", [])
		if r.get("espece") == espece_id for z in (r.get("zones") or [])
	}


def _borner_axe(v: int, taille: int, marge: int) -> int:
	"""Coordonnée ramenée dans `[marge, taille−1−marge]`. ⚠️ Sur une carte trop étroite pour la
	marge (intervalle vide), on retombe sur le MILIEU de l'axe plutôt que de croiser les bornes :
	mieux vaut une case centrale qu'une case hors grille."""
	hi = taille - 1 - marge
	if hi < marge:
		return max(0, (taille - 1) // 2)
	return max(marge, min(hi, v))


def borner_position(pos: dict | None, dimensions: dict | None, marge: int = MARGE_BORDS) -> dict | None:
	"""Position `{x,y}` ramenée DANS la grille du lieu, à `marge` cases des bords.
	`dimensions` = comptes de cases (`{"x":86,"y":48}` ⇒ indices valides 0..85 / 0..47) — convention
	de `combat._iter_cells` et du client, pas la borne inclusive de `move_character`.
	`pos` à None (objectif sans position) ou `dimensions` absentes/nulles ⇒ renvoyé tel quel."""
	if not pos or not dimensions:
		return pos
	w, h = int(dimensions.get("x", 0) or 0), int(dimensions.get("y", 0) or 0)
	if w <= 0 or h <= 0:
		return pos
	return {
		"x": _borner_axe(int(pos.get("x", 0)), w, marge),
		"y": _borner_axe(int(pos.get("y", 0)), h, marge),
	}


def _anneau(x0: int, y0: int, r: int):
	"""Cases à distance de Chebyshev EXACTEMENT `r` de (x0, y0), sans doublon (`r=0` → le centre).
	Ne parcourt que le PÉRIMÈTRE de l'anneau : la recherche en spirale reste en O(rayon²) au total
	au lieu de l'O(rayon³) d'un balayage carré par rayon."""
	if r <= 0:
		yield (x0, y0)
		return
	for dx in range(-r, r + 1):
		yield (x0 + dx, y0 - r)
		yield (x0 + dx, y0 + r)
	for dy in range(-r + 1, r):
		yield (x0 - r, y0 + dy)
		yield (x0 + r, y0 + dy)


def case_praticable_proche(pos: dict | None, lieu_doc: dict, marge: int = MARGE_BORDS, placement: dict | None = None,
						   connexions_fn=None, hors_zone: bool = True) -> dict | None:
	"""Case ATTEIGNABLE À PIED la plus proche de `pos` (spirale de Chebyshev), depuis les entrées du
	lieu (`utils/atteignable.py` : sol marchable et murs `nav`, la règle des flèches de /play). L'eau et
	les îlots sans pont ne servent donc jamais de rendez-vous.

	Préférences, dans l'ordre : dans la forme de `placement` (s'il est donné) à `marge` cases des bords ;
	dans la forme, jusqu'au bord ; hors de la forme (`hors_zone`), à la marge puis jusqu'au bord. Avec
	`hors_zone=False`, None quand aucune case de la zone n'est atteignable : l'appelant renonce.

	⚠️ Repli d'avant pour un lieu sans `cells` ou sans aucune case atteignable : la case praticable
	au sens du combat (`combat._walkable`) la plus proche, sinon `pos` INCHANGÉE."""
	cells = (lieu_doc or {}).get("cells")
	if not pos or not cells or not cells[0]:
		return pos
	from utils.combat import _walkable  # import paresseux (cf. focalisation.direction_vers)
	# Fenêtre dérivée de la grille RÉELLE, la seule que `_walkable` sait indexer.
	w, h = len(cells[0]), len(cells)
	fenetre = (_borner_axe(0, w, marge), _borner_axe(w - 1, w, marge),
			   _borner_axe(0, h, marge), _borner_axe(h - 1, h, marge))
	grille = (0, w - 1, 0, h - 1)
	x0, y0 = int(pos.get("x", 0)), int(pos.get("y", 0))

	def _premiere(bornes, accepte):
		lo_x, hi_x, lo_y, hi_y = bornes
		# Coin le plus éloigné : la fenêtre est balayée ENTIÈREMENT avant de renoncer, même si
		# `dimensions` et `cells` se contredisent (départ hors de la grille réelle).
		rmax = max(abs(x0 - lo_x), abs(x0 - hi_x), abs(y0 - lo_y), abs(y0 - hi_y))
		for r in range(0, rmax + 1):
			for x, y in _anneau(x0, y0, r):
				if lo_x <= x <= hi_x and lo_y <= y <= hi_y and accepte(x, y):
					return {"x": x, "y": y}
		return None

	atteint = atteignable.du_lieu(lieu_doc, connexions_fn)
	if atteint:
		if placement and "w" in placement and "h" in placement:
			def _dans_la_zone(x, y):
				return (x, y) in atteint and compute_zone_intensity(x, y, placement) > 0.0
			trouve = _premiere(fenetre, _dans_la_zone) or _premiere(grille, _dans_la_zone)
			if trouve or not hors_zone:
				return trouve
		return _premiere(fenetre, lambda x, y: (x, y) in atteint) or _premiere(grille, lambda x, y: (x, y) in atteint)
	return _premiere(fenetre, lambda x, y: _walkable(cells, x, y)) or pos


def case_du_placement(placement: dict, lieu_doc: dict, connexions_fn=None, hors_zone: bool = True) -> dict | None:
	"""Case d'un placement de zone où envoyer le joueur : son centre BORNÉ à la grille (une zone peut
	déborder du bord de carte, `lieu:auxerre` en porte une centrée en x=86 sur 86 cases), puis ramené
	sur une case atteignable de la zone."""
	pos = borner_position({"x": placement.get("x", 0), "y": placement.get("y", 0)}, (lieu_doc or {}).get("dimensions"))
	return case_praticable_proche(pos, lieu_doc, placement=placement, connexions_fn=connexions_fn, hors_zone=hors_zone)


def tirer_case(placements: list, lieu_doc: dict, connexions_fn=None) -> dict | None:
	"""Case d'un placement tiré au hasard, parmi ceux qui ont une case atteignable à pied. None si aucun."""
	restants = list(placements or [])
	while restants:
		p = random.choice(restants)
		pos = case_du_placement(p, lieu_doc, connexions_fn, hors_zone=False)
		if pos is not None:
			return pos
		restants = [q for q in restants if q is not p]
	return None


def lieu_a_pied(lieu_doc: dict | None, connexions_fn=None) -> dict | None:
	"""Copie du lieu PEUPLÉ réduite aux placements qu'un marcheur peut rejoindre (contenu compris) : le
	tableau de guilde n'y demande plus une cible qui ne vit qu'au large. Rien à retirer, ou lieu sans grille : inchangé."""
	if not (lieu_doc or {}).get("cells"):
		return lieu_doc
	placements = lieu_doc.get("zone_influences") or []
	gardes = [p for p in placements if case_du_placement(p, lieu_doc, connexions_fn, hors_zone=False) is not None]
	if len(gardes) == len(placements):
		return lieu_doc
	return quetes.reduire_aux_placements(lieu_doc, gardes)


def position_de_chasse(lieu_doc: dict, espece_doc: dict, connexions_fn=None) -> dict | None:
	"""Case `{x,y}` d'un placement d'une zone qui CONTIENT l'espèce (tiré au hasard), atteignable à
	pied et dans la zone (`tirer_case`), pour stocker dans l'objectif et résoudre le grade. `None` si le
	lieu n'a pas de grille (`dimensions`), si aucune zone de l'espèce n'est placée, ou si aucune ne se
	rejoint à pied : hors de la zone, l'élite ne surgirait jamais."""
	if not lieu_doc or not lieu_doc.get("dimensions"):
		return None
	zones_cibles = _zones_de_lespece(lieu_doc, (espece_doc or {}).get("_id"))
	if not zones_cibles:
		return None
	placements = [
		p for p in lieu_doc.get("zone_influences", []) if placement_couvre(p, zones_cibles)
	]
	return tirer_case(placements, lieu_doc, connexions_fn)


def _profils_compatibles(lieu_doc: dict, espece_doc: dict, position: dict | None, get_doc_fn) -> list:
	"""Docs profil candidats au grade de l'élite : distribution résolue aux zones de l'espèce
	(placements actifs à la position si fournie, sinon tous), FILTRÉE par
	`restriction_tags ⊆ tags de l'espèce`. Liste vide si aucune distribution ou aucun compatible."""
	zones_cibles = _zones_de_lespece(lieu_doc, (espece_doc or {}).get("_id"))
	if not zones_cibles:
		return []
	placements = [
		p for p in (lieu_doc or {}).get("zone_influences", []) if placement_couvre(p, zones_cibles)
	]
	if position is not None:
		zone_defs = load_zone_defs_for_lieu(lieu_doc, get_doc_fn)
		px, py = position.get("x", 0), position.get("y", 0)
		actifs = [
			p for p in placements
			if compute_zone_intensity(px, py, p, zone_defs.get(p.get("zone"))) > 0.0
		]
		# Si aucun placement de la cible n'est actif au point tiré, on retombe sur tous
		# les placements de l'espèce (le point est le centre de l'un d'eux, mais un point
		# hors des autres formes ne doit pas rétrécir la distribution à vide). C'est aussi
		# ce repli qui absorbe le BORNAGE de `position_de_chasse` : un centre ramené dans la
		# grille peut sortir de sa propre forme (zone débordant du bord de carte), et le grade
		# doit rester celui des placements de l'espèce.
		placements = actifs or placements
	pw = resolve_profil_weights(placements, lieu_doc)
	if not pw:
		return []
	# Prédicat PARTAGÉ (`zones.profil_compatible`) — surtout pas une copie locale : la même
	# règle décide du grade d'une élite ici, de l'accompagnement dans `instantiate_monsters`
	# et de la cible d'une commission dans `utils/donjon.py`.
	return profils_compatibles([p for p in (get_doc_fn(pid) for pid in pw) if p], espece_doc)


def resoudre_profil_chasse(lieu_doc: dict, espece_doc: dict, tier: str,
                           position: dict | None, get_doc_fn) -> str | None:
	"""`profil_id` de l'élite à traquer, RÉSOLU À LA GÉNÉRATION. Grade le plus haut possible
	(`tier="max"`) ou juste en dessous (`"max_moins_1"`) parmi les profils compatibles avec
	l'espèce. Égalité de niveau → tirage au hasard. `None` si aucun profil compatible."""
	compat = _profils_compatibles(lieu_doc, espece_doc, position, get_doc_fn)
	if not compat:
		return None
	niveaux = sorted({int(p.get("niveau", 1)) for p in compat})
	niv_max = niveaux[-1]
	cible_niv = niv_max - 1 if tier == TIER_MAX_MOINS_1 else niv_max
	# Candidats de niveau exactement visé ; à défaut, le compatible de niveau le plus proche
	# PAR EN-DESSOUS (repli : le plus bas disponible, si la cible tombe sous le minimum).
	choix = [p for p in compat if int(p.get("niveau", 1)) == cible_niv]
	if not choix:
		en_dessous = [p for p in compat if int(p.get("niveau", 1)) <= cible_niv]
		if en_dessous:
			meilleur = max(int(p.get("niveau", 1)) for p in en_dessous)
			choix = [p for p in en_dessous if int(p.get("niveau", 1)) == meilleur]
		else:
			choix = [p for p in compat if int(p.get("niveau", 1)) == niveaux[0]]
	return random.choice(choix)["_id"]


# ── Quêtes de chasse actives ─────────────────────────────────────────────────────

def quetes_chasse_actives(character: dict, lieu_id: str) -> list:
	"""Quêtes actives de type `chasse` dont l'objectif se déroule dans `lieu_id`."""
	out = []
	for q in (character or {}).get("quetes_actives", []):
		obj = q.get("objectif", {})
		if obj.get("type") == "chasse" and obj.get("lieu") == lieu_id:
			out.append(q)
	return out


def direction_cardinale_simple(depuis_xy, vers_xy) -> str:
	"""Direction cardinale de `vers_xy` PAR RAPPORT À `depuis_xy`, règle par axe (`y` croît
	vers le BAS) : sud si `depuis.y < vers.y`, nord si `>`, rien si égal ; est si
	`depuis.x < vers.x`, ouest si `>`, rien si égal. Combinée → « sud-est », « nord »,
	« ouest »… ; chaîne vide si même case (aucun axe ne départage)."""
	dx0, dy0 = int(depuis_xy[0]), int(depuis_xy[1])
	dx1, dy1 = int(vers_xy[0]), int(vers_xy[1])
	ns = "sud" if dy0 < dy1 else ("nord" if dy0 > dy1 else "")
	ew = "est" if dx0 < dx1 else ("ouest" if dx0 > dx1 else "")
	return "-".join(p for p in (ns, ew) if p)


def dans_zone_chasse(objectif: dict, position_joueur: dict | None) -> bool:
	"""Le combat est-il déclenché dans la zone 3×3 centrée sur la position de la quête ?
	L'élite n'est marquée que là. Sans `position` (lieu sans grille) → True (contrainte de
	lieu seule, comportement historique). Position du joueur absente → False."""
	pq = (objectif or {}).get("position")
	if not pq:
		return True
	pos = position_joueur or {}
	jx, jy = pos.get("x"), pos.get("y")
	if jx is None or jy is None:
		return False
	return abs(int(jx) - int(pq.get("x", 0))) <= 1 and abs(int(jy) - int(pq.get("y", 0))) <= 1


def chasse_accomplie(q: dict) -> bool:
	"""L'élite de cette chasse est-elle déjà tombée ? Une quête accomplie RESTE dans
	`quetes_actives` jusqu'à ce que le joueur la rende à son donneur — il faut donc pouvoir la
	distinguer de celle qui est encore à faire.

	⚠️ `quantite` par défaut **1** et non 0 (contrairement à `quetes.objectif_atteint`, générique) :
	une chasse vise toujours une cible, et `0 >= 0` ferait passer pour accomplie une quête dont
	l'objectif ne porte pas le champ."""
	obj = (q or {}).get("objectif") or {}
	return int((q or {}).get("progress", 0) or 0) >= int(obj.get("quantite", 1) or 1)


def epreuve_rang_ici(character: dict, lieu_id: str) -> dict | None:
	"""Épreuve de RANG encore à faire dans ce lieu dont la zone 3×3 contient le joueur, ou None.
	`start_combat` y GARANTIT la rencontre : pool réduit à l'espèce traquée, opposition de base à
	un seul monstre (l'élite, que `marquer_elites` promeut ensuite) — sans quoi l'élite ne sortait
	qu'au gré du tirage, une fois sur vingt dans une zone peuplée, entre deux bêtes bien pires.
	Les chasses du TABLEAU gardent la rencontre naturelle. Première épreuve de la liste."""
	for q in quetes_chasse_actives(character, lieu_id):
		if q.get("source") != "rang" or chasse_accomplie(q):
			continue
		obj = q.get("objectif") or {}
		if obj.get("cible") and dans_zone_chasse(obj, (character or {}).get("position")):
			return q
	return None


def marquer_elites(character: dict, monstres: list, lieu_id: str, pool_especes: list,
                   get_doc_fn, snapshot_fn) -> str | None:
	"""Promeut en élite un monstre par chasse EN COURS dans ce lieu, dont la zone 3×3 contient
	le joueur : le grade a été résolu à la génération, on l'applique tel quel (`snapshot_fn` =
	`combat.build_monster_snapshot`, injecté pour garder ce module pur). Mute `monstres` en
	place ; renvoie la narration pré-combat de la variante « rang », s'il y en a une. On ne
	force JAMAIS l'apparition de l'espèce ICI : si elle n'est pas au pool, rien n'est marqué
	(c'est `start_combat` qui réduit le pool d'une épreuve de rang, cf. `epreuve_rang_ici`).

	⚠️ Une chasse ACCOMPLIE mais pas encore rendue reste dans `quetes_actives` : sans le filtre
	`chasse_accomplie`, elle réclamerait encore son élite et la VOLERAIT au contrat encore à
	faire visant la même espèce (le premier de la liste gagne, et `promus` interdit de servir
	deux fois le même monstre). Le joueur abattait bien la bête, mais le crédit retombait sur le
	contrat déjà rempli : deux chasses au même gibier devenaient inachevables l'une après
	l'autre — chaque kill semblait annuler le résultat de la précédente.

	⚠️ **UNE BÊTE, UN CONTRAT** : `promus` interdit de servir deux fois le même spécimen. Si le
	combat n'en offre pas un par contrat, le contrat non servi n'a simplement pas de cible ICI —
	il attend le combat suivant. Un monstre ne porte donc jamais qu'un seul `quete_chasse`."""
	especes = {e["_id"]: e for e in (pool_especes or []) if e.get("_id")}
	narration = None
	promus = set()          # ids des monstres déjà promus dans cette passe
	for q in quetes_chasse_actives(character, lieu_id):
		if chasse_accomplie(q):
			continue
		obj = q.get("objectif", {})
		espece_id, profil_id = obj.get("cible"), obj.get("profil")
		qid = q.get("id") or q.get("_id")
		if not espece_id or not profil_id or not qid:
			continue
		# L'élite ne surgit que si le combat se déclenche dans la zone 3×3 autour de la
		# position de la quête (la carte 🗺️ y mène le joueur). Sans position → lieu seul.
		if not dans_zone_chasse(obj, character.get("position")):
			continue
		idx = next(
			(i for i, m in enumerate(monstres)
			 if m.get("espece_id") == espece_id and m["id"] not in promus),
			None,
		)
		if idx is None:
			continue
		espece_doc = especes.get(espece_id)
		profil_doc = get_doc_fn(profil_id)
		if not espece_doc or not profil_doc:
			continue
		ancien = monstres[idx]
		elite = snapshot_fn(espece_doc, profil_doc, idx)
		elite["id"] = ancien["id"]
		elite["pos"] = ancien.get("pos", elite["pos"])
		elite["quete_chasse"] = qid
		monstres[idx] = elite
		promus.add(elite["id"])
		if q.get("source") == "rang" and q.get("narration"):
			narration = q["narration"]
	return narration


# ── Rang de guilde (par cité) ────────────────────────────────────────────────────

def rang_de(character: dict, cite_id: str) -> str:
	"""Rang courant du perso pour cette cité (repli `F` = débutant)."""
	return (character or {}).get("rangs_guilde", {}).get(cite_id, RANGS[0])


def meilleur_rang(rangs_guilde: dict) -> str:
	"""Le rang le plus élevé obtenu par le personnage, toutes cités confondues (RANGS =
	échelle croissante F→S+). 'aucun' si le personnage n'a encore aucun rang."""
	if not rangs_guilde:
		return "aucun"
	return max(rangs_guilde.values(), key=lambda r: RANGS.index(r) if r in RANGS else -1)


def rangs_guilde_title(rangs_guilde: dict, get_doc_fn) -> str:
	"""Détail par ville du rang affiché (infobulle du `meilleur_rang`) : une ligne
	'Ville : Rang' par cité, triées par id de lieu. `get_doc_fn` résout le nom de chaque
	cité (DB injectée, comme le reste du module)."""
	return "\n".join(
		f"{(get_doc_fn(lid) or {}).get('nom', lid)} : {r}"
		for lid, r in sorted((rangs_guilde or {}).items())
	)


def rang_suivant(rang: str) -> str:
	"""Rang immédiatement au-dessus (plafonné au sommet). Rang inconnu → premier de l'échelle."""
	try:
		i = RANGS.index(rang)
	except ValueError:
		return RANGS[0]
	return RANGS[min(i + 1, len(RANGS) - 1)]


def rang_max_atteint(rang: str) -> bool:
	"""Le SOMMET DU MONDE (`RANGS[-1]`) est-il atteint ? Repère de l'échelle, PAS le garde de
	production : ce qui décide si une guilde a encore quelque chose à offrir est
	`rang_plafond_atteint`, borné par le comptoir et non par l'échelle entière."""
	return rang == RANGS[-1]


def _index_rang(rang: str) -> int:
	"""Position d'un rang sur l'échelle ; rang inconnu → 0 (miroir de `rang_suivant`, qui retombe
	sur `RANGS[0]`) : un rang illisible n'est pas un rang élevé."""
	try:
		return RANGS.index(rang)
	except ValueError:
		return 0


def rang_max_de(comptoir_doc: dict) -> str:
	"""Rang le plus élevé que CE comptoir peut délivrer : champ `rang_max` de son doc lieu, repli
	sur la world-var `RANG_GUILDE_MAX_DEFAUT`. Une guilde ne promeut pas au-delà de ce que son
	bestiaire justifie — monter plus haut demande la guilde d'une autre cité.

	⚠️ Valeur hors échelle (côté donnée comme côté world-var) → `RANGS[0]`, donc plus aucune offre
	ici : un plafond qu'on ne sait pas lire ne doit pas devenir PERMISSIF. Le symptôme est bruyant
	(le comptoir ne propose plus rien), là où un repli sur le sommet passerait inaperçu."""
	brut = (comptoir_doc or {}).get("rang_max")
	if brut in RANGS:
		return brut
	defaut = character_stats.RANG_GUILDE_MAX_DEFAUT
	return defaut if defaut in RANGS else RANGS[0]


def rang_plafond_atteint(rang_courant: str, comptoir_doc: dict) -> bool:
	"""Ce comptoir n'a-t-il plus rien à offrir au personnage ? (rang courant ≥ son plafond).
	C'est ce prédicat — et non `rang_max_atteint` — qui coupe les offres d'épreuve et qui arme le
	flag de dialogue `rang_max` (« au sommet de ce que CETTE guilde peut t'offrir »)."""
	return _index_rang(rang_courant) >= _index_rang(rang_max_de(comptoir_doc))


def promouvoir(character: dict, cite_id: str) -> str:
	"""Monte d'un cran le rang du perso pour cette cité (mute, sans save). Renvoie le nouveau rang."""
	rangs = character.setdefault("rangs_guilde", {})
	rangs[cite_id] = rang_suivant(rangs.get(cite_id, RANGS[0]))
	return rangs[cite_id]


def crediter_rang(character: dict, spec) -> str | None:
	"""INSCRIT le personnage à un rang de guilde porté par la récompense d'une quête (mute,
	sans save). `spec` = `{"cite": "lieu:x", "rang": "F"}`, déjà RÉSOLU à la génération de
	l'offre — le module ne relit aucun doc.

	C'est le pendant de `promouvoir` pour l'ENTRÉE dans la guilde : l'épreuve de rang monte
	d'un cran, une première mission inscrit à un cran donné. Sans elle, un personnage qui
	vient de recevoir sa carte d'aventurier restait à `rangs_guilde == {}`, donc « aucun » à
	l'affichage — alors que tout le moteur le traitait déjà comme `RANGS[0]` (`rang_de`,
	`acces.rang_min_satisfait`) et que le comptoir lui proposait déjà l'épreuve suivante.

	⚠️ Ne RÉTROGRADE JAMAIS : on garde le plus élevé des deux crans. Une mission d'inscription
	rejouée (ou copiée dans une guilde où l'on est déjà mieux classé) ne peut rien retirer.
	⚠️ FAIL-CLOSED : cité manquante ou rang hors `RANGS` ⇒ rien n'est écrit (même refus qu'un
	seuil illisible dans `acces`) — on n'invente pas un cran sur une donnée qu'on ne sait pas
	lire. Renvoie le rang effectif si le doc a CHANGÉ, None sinon (rien à faire, ou déjà
	mieux classé : c'est ce qui rend la récompense inoffensive une seconde fois)."""
	if not isinstance(spec, dict):
		return None
	cite = spec.get("cite")
	rang = spec.get("rang")
	if not cite or rang not in RANGS:
		return None
	rangs = character.setdefault("rangs_guilde", {})
	courant = rangs.get(cite)
	if courant in RANGS and _index_rang(courant) >= _index_rang(rang):
		return None
	rangs[cite] = rang
	return rang


def reconnaitre_rang(character: dict, cite_source: str, cite_cible: str) -> str | None:
	"""Une guilde qui inscrit RECONNAÎT le rang déjà gagné ailleurs (Petra reconnaît celui de
	Lutecia — Auteur, 24/10) : le rang de `cite_source` est crédité à `cite_cible` (mute, sans
	save). Même règle que `crediter_rang` — jamais de rétrogradation, fail-closed —, dont il
	n'est qu'une source : aucun rang dans `cite_source` ⇒ rien. Renvoie le rang si le doc a
	CHANGÉ, None sinon."""
	if not cite_source or not cite_cible:
		return None
	rang = ((character or {}).get("rangs_guilde") or {}).get(cite_source)
	return crediter_rang(character, {"cite": cite_cible, "rang": rang})


def reconnaitre_rang_carte(character: dict, cite_id: str | None, get_doc_fn) -> str | None:
	"""La carte d'une CAPITALE reconnue ici (`recrutement.carte_valable_dans`) fait recopier son
	rang au registre de cette cité (`reconnaitre_rang` : jamais à la baisse, rien sans rang dans
	la capitale). Mute sans save. ⚠️ À l'INSCRIPTION seulement (`inscrire`), jamais au simple
	passage (Auteur, 11/11). Renvoie le rang si le doc a CHANGÉ, None sinon."""
	if not cite_id:
		return None
	promu = None
	for ref in (character or {}).get("inventaire") or []:
		source = item_ref_lieu(ref)
		if (item_ref_id(ref) == CARTE_AVENTURIER_ITEM_ID and source and source != cite_id
				and carte_valable_dans(source, cite_id, get_doc_fn)):
			promu = reconnaitre_rang(character, source, cite_id) or promu
	return promu


def inscrire(character: dict, spec, get_doc_fn) -> str | None:
	"""INSCRIPTION à une guilde (`{cite, rang}` d'un don de carte ou d'une première mission) :
	`crediter_rang`, puis le rang d'une carte de capitale reconnue au sac sert de MINIMUM
	(`reconnaitre_rang_carte`) — la carte de Lyon remise à qui porte celle de Lutecia au rang B
	est une carte de rang B. Mute sans save ; renvoie le rang si le doc a CHANGÉ."""
	if not isinstance(spec, dict) or not spec.get("cite") or spec.get("rang") not in RANGS:
		return None   # fail-closed, comme `crediter_rang` : aucune inscription, rien à recopier
	promu = crediter_rang(character, spec)
	return reconnaitre_rang_carte(character, spec["cite"], get_doc_fn) or promu


def inscrit_a_la_guilde(character: dict, cite_id: str) -> bool:
	"""Le personnage est-il INSCRIT à la guilde de cette cité ? Garde des services réservés
	aux membres : épreuve de rang, avis de recherche du registre, tableau de quêtes.

	⚠️ `rang_de` NE dit PAS l'inscription : son repli `F` vaut pour tout le monde, et c'est
	ce repli qui laissait Borin proposer une épreuve de rang à qui n'avait même pas sa carte.

	Inscrit = un rang posé DANS CETTE CITÉ (`rangs_guilde`, écrit par la première mission
	d'Auxerre et par l'inscription du Grand Relais), OU une quête réussie dont la récompense
	remettait la carte de cette cité ou un rang de guilde de cette cité. Le second cas sert les
	archives d'avant `crediter_rang` : la mission faite, `rangs_guilde` resté vide (aucune
	migration, Conventions §4). Fail-closed : cité absente ⇒ False."""
	if not cite_id:
		return False
	if cite_id in ((character or {}).get("rangs_guilde") or {}):
		return True
	for q in (character or {}).get("quetes_terminees") or []:
		if q.get("echec"):
			continue
		rec = q.get("recompenses") or {}
		rang = rec.get("rang_guilde")
		if isinstance(rang, dict) and rang.get("cite") == cite_id:
			return True
		for ref in rec.get("items") or []:
			if item_ref_id(ref) == CARTE_AVENTURIER_ITEM_ID and item_ref_lieu(ref) == cite_id:
				return True
	return False


def membre_de_la_guilde(character: dict, cite_id: str, get_doc_fn) -> bool:
	"""La guilde de cette cité REÇOIT-elle le personnage en membre ? Inscrit à son registre
	(`inscrit_a_la_guilde`), OU porteur d'une carte qu'elle reconnaît
	(`recrutement.porte_carte_valable` : la carte d'une capitale dans les cités de même
	`lieu_parent` — Lutecia dans toute la France). Garde du
	tableau de quêtes, du registre des disparitions et de l'épreuve de rang.
	⚠️ Pas de la carte PERDUE (`pnj.don_a_remplacer`) : elle suppose le registre de CETTE cité,
	sans quoi Lyon se moquerait d'une carte de Lyon jamais remise."""
	return inscrit_a_la_guilde(character, cite_id) or porte_carte_valable(character, cite_id, get_doc_fn)


# ── Offre de rang au comptoir (miroir simplifié du transport authoré) ─────────────

# Qualificatifs de l'élite traquée, INDEXÉS PAR NIVEAU DE PROFIL (1 → 6). Le `nom` du doc
# `profil:*` est taillé pour un aventurier (« Novice », « Seigneur mage ») : collé sur une bête,
# il sonne faux. On lui substitue ici, POUR LES QUÊTES DE CHASSE SEULEMENT, une échelle de
# bestiaire. Le doc profil n'est pas modifié (son `nom` sert partout ailleurs).
QUALIFICATIFS = ["Vicieux", "Sanguinaire", "Farouche", "Impitoyable", "Fléau", "Apocalypse"]


def qualificatif_de(profil: dict | None) -> str:
	"""Qualificatif d'élite d'un profil, d'après son `niveau` (borné aux deux extrémités : un
	profil de niveau 0 ou > 6 retombe sur le premier / le dernier de l'échelle)."""
	niv = int((profil or {}).get("niveau", 1) or 1)
	return QUALIFICATIFS[max(0, min(len(QUALIFICATIFS) - 1, niv - 1))]


def _narration_rang(nom: str, grade: str) -> str:
	"""Texte d'ambiance pré-combat quand l'élite recherchée est enfin débusquée (l'espèce
	varie → généré à la volée, pas figé dans un nœud de dialogue)."""
	return (
		f"Une odeur de charnier flotte dans l'air. La créature qui vous fait face — "
		f"{nom}, le spécimen « {grade} » que la guilde vous a chargé d'abattre — est encore "
		f"couverte du sang de ses victimes. Aucun doute : c'est elle. L'épreuve commence."
	)


def _lieu_nom(lieu_doc: dict) -> str:
	"""Délègue au chokepoint de nommage (`characters.lieu_label`) : la formule ne doit vivre
	qu'à un seul endroit — c'est de l'avoir recopiée qu'un type de quête a fini par afficher
	un `_id` au joueur."""
	return lieu_label(lieu_doc)


def xp_promotion(rang_vise: str) -> int:
	"""XP payant la PROMOTION d'une épreuve : `QUETE_RANG_PART_NIVEAU` du coût du niveau d'entrée
	du rang visé, 0 si ce rang n'a pas de niveau d'entrée. Lu via le module (world-var)."""
	niveau = (character_stats.QUETE_RANG_NIVEAU_ENTREE or {}).get(rang_vise)
	if niveau is None:
		return 0
	cout = character_stats.xp_seuil_niveau(niveau + 1) - character_stats.xp_seuil_niveau(niveau)
	return round(cout * character_stats.QUETE_RANG_PART_NIVEAU)


def _construire_quete_rang(comptoir_doc: dict, cite: str, lieu_doc: dict, espece_doc: dict,
                           position: dict | None, profil_id: str, rang_courant: str, get_doc_fn) -> dict:
	"""Doc `quete:*` d'une épreuve de rang (non persisté ; l'accept en fait un snapshot)."""
	profil = get_doc_fn(profil_id) or {}
	grade = qualificatif_de(profil)
	nom = espece_doc.get("nom", "créature")
	lieu_nom = _lieu_nom(lieu_doc)
	rang_vise = rang_suivant(rang_courant)
	xp_bete = max(1, round(quetes._xp_unitaire(espece_doc, profil_id, get_doc_fn) * character_stats.QUETE_CHASSE_XP_FACTEUR))
	xp = xp_bete + xp_promotion(rang_vise)
	cuivre = max(0, round(xp_bete * character_stats.QUETE_CUIVRE_PAR_XP))
	objectif = {
		"type": "chasse",
		"cible": espece_doc["_id"],
		"lieu": lieu_doc["_id"],
		"profil": profil_id,
		"quantite": 1,
	}
	if position is not None:
		objectif["position"] = position
	sub = (comptoir_doc.get("_id", "") or "").split(":", 1)[-1]
	return {
		"_id": f"quete:{sub}_rang_{uuid.uuid4().hex[:12]}",
		"type": "quete",
		"source": "rang",
		"giver": comptoir_doc.get("_id"),
		"lieu_parent": cite,
		"titre": f"Épreuve de rang : traquer {accord_espece.groupe(espece_doc, 'le')} « {grade} »",
		"description": (
			f"Le maître d'armes exige une preuve : traquez et abattez {accord_espece.groupe(espece_doc, 'ce')} « {grade} », "
			f"l'élite qui écume {lieu_nom}, pour prétendre au rang {rang_vise}."
		),
		"rang": rang_vise,
		"objectif": objectif,
		"recompenses": {"xp": xp, "cuivre": cuivre, "items": []},
		"rang_vise": rang_vise,
		"narration": _narration_rang(nom, grade),
		"statut": "offerte",
	}


def _rang_deja_actif(character: dict, cite: str) -> bool:
	"""Une épreuve de rang de cette cité est-elle déjà en cours ? (pas d'empilement)."""
	for q in (character or {}).get("quetes_actives", []):
		if q.get("source") == "rang" and q.get("cite") == cite:
			return True
	return False


def potentiel_min_pour(rang_vise: str) -> float | None:
	"""Plancher de `potentiel_combat` de la cible d'une épreuve visant `rang_vise`, ou None (aucun
	plancher pour ce rang). Lu via le module : la world-var est rechargeable."""
	seuil = (character_stats.QUETE_RANG_POTENTIEL_MIN or {}).get(rang_vise)
	return None if seuil is None else float(seuil)


def potentiel_max_pour(rang_vise: str) -> float | None:
	"""Plafond PRÉFÉRÉ de la cible d'une épreuve visant `rang_vise` : le plancher du rang D'APRÈS
	(`QUETE_RANG_POTENTIEL_MIN`, aucune table de plus). None au sommet de l'échelle ou si le rang
	d'après n'a pas de plancher. Cf. `offre_rang_pour` : préférence, jamais exclusion."""
	if rang_vise not in RANGS or rang_vise == RANGS[-1]:
		return None
	return potentiel_min_pour(rang_suivant(rang_vise))


def menace_zone_max_pour(rang_vise: str) -> float | None:
	"""Menace de ZONE tolérée autour de la cible d'une épreuve visant `rang_vise` : la pire
	rencontre possible à sa position (`traces.pire_menace`, la lecture 🐾 du joueur) doit rester
	sous le plancher du rang DEUX crans au-dessus — une épreuve pour D tolère une zone de rang C,
	pas le dragon S+ qui partageait la zone du nosferatu. None (aucune limite) si ce rang n'existe
	pas ou n'a pas de plancher."""
	if rang_vise not in RANGS:
		return None
	i = RANGS.index(rang_vise) + 2
	if i >= len(RANGS):
		return None
	return potentiel_min_pour(RANGS[i])


def menace_zone(lieu_doc: dict, position: dict | None, get_doc_fn, profils: list) -> float | None:
	"""Potentiel de la pire rencontre possible à `position` dans `lieu_doc` (`traces.menace_lieu`,
	grades plafonnés dans un lieu de ville comme au combat), ou None (rien de lisible). Import
	PARESSEUX : `traces → potentiel → simulateur → combat → quetes` (cf. `potentiel_cible`)."""
	if position is None:
		return None
	from utils import traces
	from utils.lieux import lieu_est_ville_image
	try:
		m = traces.menace_lieu(lieu_doc, position, get_doc_fn, profils, lieu_est_ville_image(lieu_doc))
	except Exception:
		return None
	return None if m is None else float(m["potentiel"])


def potentiel_cible(espece_doc: dict, profil_id: str, get_doc_fn) -> float | None:
	"""Dangerosité de l'espèce sous ce profil : potentiel de combat, ÉQUIPEMENT ESPÉRÉ et bonus
	humanoïde compris, × le facteur de FUITE INTERDITE (`potentiel.potentiel_menace`, la mesure
	du rang de /admin/table). Déterministe. None si le belligérant ne se construit pas.
	Import PARESSEUX : `potentiel → simulateur → combat → quetes`, et ce module tient à ne pas
	tirer le moteur de combat (cf. `case_praticable_proche`)."""
	from utils import potentiel
	eid = (espece_doc or {}).get("_id")
	if not eid or not profil_id:
		return None

	def _get(doc_id):
		return espece_doc if doc_id == eid else get_doc_fn(doc_id)
	try:
		return float(potentiel.potentiel_menace(eid, profil_id, _get)[0])
	except Exception:
		return None


def offre_rang_pour(character: dict, comptoir_doc: dict, get_doc_fn, find_docs_fn,
                    potentiel_fn=None, menace_zone_fn=None) -> dict | None:
	"""Construit une épreuve de rang au comptoir, ou `None` si : pas de `lieu_parent`, personnage
	non membre de la guilde de la cité (`membre_de_la_guilde`), PLAFOND DE
	CE COMPTOIR déjà atteint (`rang_max_de`, défaut `D` — pas le sommet du monde), épreuve de rang
	de cette cité déjà active, ou aucune cible résolvable au grade MAX dont la puissance atteint le
	PLANCHER du rang visé (`potentiel_min_pour` ; potentiel illisible ⇒ cible écartée). Ne tire PAS
	la probabilité (c'est `poser_rang_offert` qui la gère). `potentiel_fn(espece, profil_id,
	get_doc_fn)` injectable, défaut `potentiel_cible`.

	PLAFOND (`potentiel_max_pour`) : parmi les cibles au plancher, on préfère celles qui restent
	SOUS le plancher du rang d'après — une épreuve pour B ne doit pas exiger une bête de rang S
	(le griffon de Lutecia). S'il n'y en a aucune, on garde la ou les plus FAIBLES au-dessus : le
	plafond adoucit l'épreuve, il ne la supprime jamais.

	ZONE (`menace_zone_max_pour`) : AVANT le plafond, on préfère les cibles dont la pire rencontre
	possible à la position (`menace_zone`, la lecture des 🐾 traces) reste sous la limite du rang
	visé — un nosferatu de puissance D ne vaut rien s'il rôde parmi des dragons S+. Aucune ⇒ celles
	dont la zone est la MOINS dangereuse (préférence, jamais suppression). `menace_zone_fn(lieu,
	position, get_doc_fn, profils)` injectable, défaut `menace_zone` ; profils lus une fois."""
	cite = (comptoir_doc or {}).get("lieu_parent")
	if not cite:
		return None
	# Une épreuve de rang élève un MEMBRE : pas d'épreuve avant l'inscription (première
	# mission, inscription au Grand Relais), sinon on montait de « non inscrit » à E.
	if not membre_de_la_guilde(character, cite, get_doc_fn):
		return None
	rang_courant = rang_de(character, cite)
	if rang_plafond_atteint(rang_courant, comptoir_doc):
		return None
	if _rang_deja_actif(character, cite):
		return None
	rang_vise = rang_suivant(rang_courant)
	plancher = potentiel_min_pour(rang_vise)
	plafond = potentiel_max_pour(rang_vise)
	potentiel_fn = potentiel_fn or potentiel_cible
	candidats = []
	# Capitale : l'élite peut aussi écumer le pays où mènent ses routes (`pays_de_chasse`).
	lieux = lieux_chasse_de(cite, get_doc_fn, find_docs_fn)
	# ⚠️ La cité est déjà lue par `lieux_chasse_de` (en tête) : la relire coûterait un gros doc.
	cite_doc = next((L for L in lieux if L.get("_id") == cite), None)
	lieux += pays_de_chasse(cite_doc, get_doc_fn, find_docs_fn)
	for L in lieux:
		for eid in quetes.especes_du_parent(L):
			espece = get_doc_fn(eid)
			if not espece:
				continue
			position = position_de_chasse(L, espece)
			if position is None:
				continue
			profil_id = resoudre_profil_chasse(L, espece, TIER_MAX, position, get_doc_fn)
			if not profil_id:
				continue
			pot = None
			if plancher is not None or plafond is not None:
				pot = potentiel_fn(espece, profil_id, get_doc_fn)
				if pot is None or (plancher is not None and pot < plancher):
					continue
			candidats.append((L, espece, position, profil_id, pot))
	if not candidats:
		return None
	zone_max = menace_zone_max_pour(rang_vise)
	if zone_max is not None:
		menace_zone_fn = menace_zone_fn or menace_zone
		profils = find_docs_fn({"type": "profil"}) or []
		menaces = [menace_zone_fn(c[0], c[2], get_doc_fn, profils) for c in candidats]
		# Illisible ⇒ 0 : une zone qu'on ne sait pas mesurer n'est pas réputée dangereuse.
		menaces = [0.0 if m is None else m for m in menaces]
		sures = [c for c, m in zip(candidats, menaces) if m < zone_max]
		if sures:
			candidats = sures
		else:
			m_min = min(menaces)
			candidats = [c for c, m in zip(candidats, menaces) if m == m_min]
	if plafond is not None:
		sous = [c for c in candidats if c[4] < plafond]
		if sous:
			candidats = sous
		else:
			pot_min = min(c[4] for c in candidats)
			candidats = [c for c in candidats if c[4] == pot_min]
	L, espece, position, profil_id, _ = random.choice(candidats)
	return _construire_quete_rang(comptoir_doc, cite, L, espece, position, profil_id, rang_courant, get_doc_fn)


def poser_rang_offert(character: dict, comptoir_doc: dict, get_doc_fn, find_docs_fn,
                      pnj_present: bool = False) -> bool:
	"""Tire (une fois par entrée) une offre de rang au comptoir — même sémantique que
	`poser_transport_offert`. Persiste `character["rang_offert"] = {lieu, quete}` : un refresh
	ne re-tire pas, ressortir/rentrer re-tire. Aucune offre hors comptoir, sans PNJ présent, ou
	hors proba `QUETE_CHASSE_PROBA_RANG`. Renvoie True si le champ a changé."""
	lieu_id = (comptoir_doc or {}).get("_id")
	if not lieu_id or not est_comptoir(comptoir_doc):
		# Sortie d'un comptoir : purger un éventuel reliquat d'offre.
		if character.get("rang_offert") is not None:
			character.pop("rang_offert", None)
			return True
		return False
	deja = character.get("rang_offert")
	if isinstance(deja, dict) and deja.get("lieu") == lieu_id:
		return False
	quete = None
	if pnj_present and random.random() < float(character_stats.QUETE_CHASSE_PROBA_RANG):
		quete = offre_rang_pour(character, comptoir_doc, get_doc_fn, find_docs_fn)
	character["rang_offert"] = {"lieu": lieu_id, "quete": quete}
	return True


def offre_rang_courante(character: dict, comptoir_doc: dict) -> dict | None:
	"""L'offre de rang posée pour CE comptoir (sinon None). Lecture pure (pas de tirage)."""
	offert = character.get("rang_offert") or {}
	if offert.get("lieu") == (comptoir_doc or {}).get("_id"):
		return offert.get("quete")
	return None


def rang_a_rapporter(character: dict, cite: str) -> dict | None:
	"""Épreuve de rang de cette cité complétée (`progress >= quantite`) mais pas encore
	soldée — celle dont il faut « rendre compte » au comptoir. None sinon."""
	for q in (character or {}).get("quetes_actives", []):
		if q.get("source") == "rang" and q.get("cite") == cite and quetes.objectif_atteint(character, q):
			return q
	return None


def accepter_rang(character: dict) -> dict | None:
	"""Accepte l'offre de rang courante : pousse un snapshot actif (avec `source`/`rang_vise`/
	`cite`/`narration`, que le combat et le turn-in relisent) et vide l'offre. Mute sans save.
	Renvoie la quête active, ou None s'il n'y a pas d'offre à accepter."""
	offert = character.get("rang_offert") or {}
	offre = offert.get("quete")
	if not offre:
		return None
	snap = quetes.snapshot_quete(offre)
	snap["type"] = "quete"
	snap["source"] = "rang"
	snap["rang_vise"] = offre.get("rang_vise")
	snap["cite"] = offre.get("lieu_parent")
	snap["narration"] = offre.get("narration")
	character.setdefault("quetes_actives", []).append(snap)
	character["rang_offert"] = {"lieu": offert.get("lieu"), "quete": None}
	return snap


def solder_rang(character: dict, quete_id: str) -> dict | None:
	"""Rend compte au comptoir d'une épreuve de rang complétée : PROMEUT le perso pour la cité,
	applique XP/prime, archive la quête (mute sans save). Renvoie `{promu, recompenses}` ou
	None si la quête est introuvable / pas encore complétée."""
	actives = character.get("quetes_actives", [])
	q = next(
		(x for x in actives
		 if (x.get("id") or x.get("_id")) == quete_id and x.get("source") == "rang"),
		None,
	)
	if q is None or not quetes.objectif_atteint(character, q):
		return None
	cite = q.get("cite")
	nouveau = promouvoir(character, cite) if cite else rang_de(character, cite)
	recap = quetes.appliquer_recompenses(character, q)
	character["quetes_actives"] = [x for x in actives if x is not q]
	character.setdefault("quetes_terminees", []).append({
		"id": q.get("id") or q.get("_id"),
		"titre": q.get("titre", "—"),
		"rang": q.get("rang", nouveau),
		"giver": q.get("giver"),   # lu par acces.quete_reussie_cite
		"termine_at": quetes.now_epoch(),
	})
	return {"promu": nouveau, "recompenses": recap}


# ── Épreuve d'APPORT : un rang contre un objet remis ─────────────────────────────
# Épreuve de rang ÉCRITE, sans chasse générée : le PNJ exige qu'on lui REMETTE l'un des objets
# de sa liste (une carcasse, ou n'importe quelle portion débitée) pour inscrire au rang visé.
# `services.rang.apport` = {rang_vise, items:[item:…], id?, titre?, recompenses?{xp, cuivre}}.
# Rien n'est accepté ni suivi : l'épreuve est ouverte tant que le rang courant est le cran du
# dessous, et le rang atteint la referme — unique sans champ neuf sur le personnage (§4).
# ⚠️ Elle franchit le PLAFOND du comptoir (`rang_max_de`) : ce plafond borne ce que le bestiaire
# LOCAL justifie en chasses générées, alors qu'un apport écrit dit ce qu'il faut aller chercher
# ailleurs.

def apport_spec(pnj_doc: dict) -> dict | None:
	"""L'épreuve d'apport de ce PNJ, ou None. Fail-closed : `rang_vise` hors échelle (ou au pied
	de l'échelle, qu'aucune épreuve ne vise) ou liste d'objets vide ⇒ None."""
	spec = (((pnj_doc or {}).get("services") or {}).get("rang") or {}).get("apport")
	if not isinstance(spec, dict) or spec.get("rang_vise") not in RANGS[1:]:
		return None
	if not [i for i in (spec.get("items") or []) if isinstance(i, str) and i]:
		return None
	return spec


def apport_offert(character: dict, cite: str, spec: dict | None) -> bool:
	"""L'apport est-il ouvert ? Seulement au cran JUSTE en dessous du rang visé, dans CETTE cité :
	plus bas il reste des épreuves de chasse, au rang visé c'est déjà fait."""
	if not spec or not cite or spec.get("rang_vise") not in RANGS:
		return False
	return _index_rang(rang_de(character, cite)) == RANGS.index(spec["rang_vise"]) - 1


def sac_avec_apport(sacs: list, spec: dict) -> int | None:
	"""Index du premier sac qui contient l'un des objets de l'apport, ou None.
	`sacs` = le principal EN TÊTE puis ses porteurs (`recrutement.porteurs_effectifs` : compagnons
	et montures) : une portion de Tarasque pèse de 70 à 520 kg, elle voyage sur une monture ou sur
	le dos d'un compagnon — n'accepter que le sac du joueur rendrait l'épreuve impossible.
	⚠️ L'appelant repasse ces MÊMES dicts de compagnons au solde (XP partagée, fin de contrat) :
	sinon on tiendrait deux dicts du même doc `aventurier:*`."""
	voulus = set(spec.get("items") or [])
	for i, sac in enumerate(sacs or []):
		if any(item_ref_id(ref) in voulus for ref in (sac or {}).get("inventaire") or []):
			return i
	return None


def retirer_objet_apport(sac: dict, spec: dict) -> str | None:
	"""Retire UN objet de l'apport de ce sac (le premier trouvé) et renvoie son id ; None si rien.
	Mute sans save."""
	voulus = set(spec.get("items") or [])
	inv = (sac or {}).get("inventaire") or []
	for i, ref in enumerate(inv):
		if item_ref_id(ref) in voulus:
			sac["inventaire"] = inv[:i] + inv[i + 1:]
			return item_ref_id(ref)
	return None


def apport_quete_id(spec: dict, cite: str) -> str:
	"""Id STABLE sous lequel l'apport est archivé — celui qu'une condition `quete_reussie` nomme."""
	return spec.get("id") or f"quete:apport_{str(cite).split(':', 1)[-1]}_{spec.get('rang_vise')}"


def solder_apport(character: dict, cite: str, spec: dict,
				  compagnons: list | None = None) -> dict | None:
	"""Solde l'apport — l'objet est déjà RETIRÉ par l'appelant, qui seul sait de quel sac : inscrit
	au rang visé, applique XP/prime, archive. Mute sans save. `{promu, recompenses}`, ou None si
	l'apport n'est pas ouvert. `compagnons` = docs déjà chargés par l'appelant (cf.
	`quetes.appliquer_recompenses`) : jamais un second dict d'un compagnon dont le sac a servi."""
	if not apport_offert(character, cite, spec):
		return None
	promu = spec["rang_vise"]
	crediter_rang(character, {"cite": cite, "rang": promu})
	recap = quetes.appliquer_recompenses(character, {"recompenses": spec.get("recompenses") or {}},
										 compagnons=compagnons)
	character.setdefault("quetes_terminees", []).append({
		"id": apport_quete_id(spec, cite),
		"titre": spec.get("titre") or f"Épreuve de rang {promu}",
		"rang": promu,
		# Pas de quête active, donc pas de `giver` : la cité est connue, on l'archive telle
		# quelle (lue par acces.quete_reussie_cite).
		"cite": cite,
		"termine_at": quetes.now_epoch(),
	})
	return {"promu": promu, "recompenses": recap}
