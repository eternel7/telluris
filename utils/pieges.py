# utils/pieges.py
# Pièges posés sur les cases d'une grille de COMBAT — la règle, et rien d'autre.
#
# Deux origines, une seule forme de piège :
#   • `camp: "monde"`  — tiré à l'ouverture d'un combat (et à chaque étage) depuis le tag
#     codifié `pieges_<quantite>_<danger>` du lieu `battle_map` (ex. `pieges_4_2`). Caché au
#     groupe tant qu'un porteur de « Détection des pièges » ne l'a pas repéré. Les monstres
#     ne le déclenchent jamais : c'est leur antre.
#   • `camp: "joueur"` — posé en combat par une compétence de pose (bloc `pose_piege`,
#     voleur/forestier niveaux 2 → 8, assassin 5 → 8), en consommant un item. Le groupe le voit et ne le
#     déclenche jamais ; un monstre peut le flairer (jet) et le contourner, sinon il marche
#     dessus.
#
#   {
#     "id": "piege_0", "camp": "monde", "x": 4, "y": 7, "cases": [[4, 7]],
#     "danger": 2, "degats": "2D6", "effets": {}, "nom": "Piège", "icon": "🪤",
#     "etat": "cache",          # cache → detecte → desamorce | declenche
#     "tentes": [],             # ids des acteurs qui ont DÉJÀ tenté de le repérer
#     "vu_par": [],             # ids des monstres qui l'ont flairé (camp joueur)
#     "poseur_id": "joueur_0",  # camp joueur seulement
#   }
#
# ⚠️ Un piège DÉTECTÉ reste ACTIF : marcher dessus le déclenche quand même. Seul le
# désamorçage le rend inerte ; un piège déclenché sert une fois puis est hors d'usage.
#
# ⚠️ La liste COMPLÈTE vit dans le doc de combat, mais le doc part tel quel au client :
# `pieges_publics` est le seul filtre qui l'empêche de lire les pièges cachés
# (cf. `combat.vue_client`).
#
# Module PUR : aucune base, aucune connaissance du moteur de combat — le hasard passe par
# un `rand_fn` injecté (CLAUDE.md §14), la grille est passée en argument.

import random
import re

# Tag codifié d'une salle : `pieges_<quantite>_<danger>`. Underscore, comme `essence_<x>`
# (utils/bois.py) : le `:` est réservé aux `_id`.
TAG_RE = re.compile(r"^pieges_(\d+)_(\d+)$")

# TYPES de pièges d'un lieu : tags `pieges_type_<cle>` (un ou plusieurs, chaque piège en tire
# un). Aucun tag de type ⇒ le « Piège » ordinaire, dégâts seuls. Le préfixe commun `pieges_`
# les tient hors des thèmes (`variantes_monstre.PREFIXES_SANS_THEME`).
# Effets PAR POINT de danger, bornes des effets de monstre et de pose déjà en jeu (V −5,
# Ag −20, poison −4) : au danger 4, une nappe de poix coûte 4 V et 4 PV par tour. Même bloc `effets`
# que les pièges posés ; durée en tours du porteur.
PREFIXE_TYPE = "pieges_type_"
TYPES = {
	"lame": {"nom": "Lame à balancier", "icon": "🗡️", "effets": {"regen_pv": -1}, "duree": 2},
	"pieux": {"nom": "Fosse à pieux", "icon": "🕳️", "effets": {"buffs": {"V": -1}}, "duree": 2},
	"dard": {"nom": "Dard empoisonné", "icon": "💉", "effets": {"regen_pv": -1}, "duree": 4},
	"eboulis": {"nom": "Voûte descellée", "icon": "🪨", "effets": {"buffs": {"Ag": -3}}, "duree": 2},
	"collet": {"nom": "Collet de chaînes", "icon": "⛓️", "effets": {"buffs": {"V": -1, "Ag": -5}}, "duree": 2},
	"ossements": {"nom": "Ossements agrippeurs", "icon": "🦴", "effets": {"buffs": {"V": -1}}, "duree": 3},
	"miasme": {"nom": "Poche de miasmes", "icon": "🤢", "effets": {"regen_pv": -1, "buffs": {"F": -4}}, "duree": 3},
	"poix": {"nom": "Nappe de poix brûlante", "icon": "🔥", "effets": {"regen_pv": -1, "buffs": {"V": -1}}, "duree": 2},
	"braise": {"nom": "Dalle ardente", "icon": "♨️", "effets": {"regen_pv": -1}, "duree": 3},
	"givre": {"nom": "Dalle de givre", "icon": "❄️", "effets": {"buffs": {"V": -1, "Ag": -4}}, "duree": 2},
	"congere": {"nom": "Congère creuse", "icon": "🏔️", "effets": {"buffs": {"V": -1, "F": -4}}, "duree": 2},
	"bois_ronge": {"nom": "Bois rongé qui cède", "icon": "🪵", "effets": {"buffs": {"Ag": -4}}, "duree": 2},
	"glyphe": {"nom": "Glyphe de torpeur", "icon": "🔯", "effets": {"regen_pm": -1, "buffs": {"Vol": -5}}, "duree": 3},
}

# Plafond de pièges d'une salle : borne de sûreté contre une faute de frappe
# (`pieges_400_2`), pas un réglage de jeu.
PIEGES_MAX = 30

# Échelle de danger 1-5 : elle règle les dégâts (`degats_de`) ET la difficulté des jets.
DANGER_MIN = 1
DANGER_MAX = 5

# Distance de Chebyshev minimale entre un piège et toute case de départ (point
# d'apparition d'un donjon/étage, ou spawn de chaque membre du groupe) — demande
# explicite : le groupe ne doit ni apparaître sur un piège ni le trouver à son premier pas.
PIEGES_DISTANCE_DEPART = 4

# Portée (Chebyshev, cases) de la détection à l'approche, de la fouille et du flair des
# monstres.
PIEGE_PORTEE_DETECTION = 2

# Points de seuil retirés par point de danger (détection, désamorçage, flair).
PIEGE_DIFFICULTE_PAR_DANGER = 15

# Bonus de la fouille volontaire (1 action) au seuil de détection, en plus du bonus de
# compétence.
PIEGE_BONUS_FOUILLE = 20

# Bonus de l'EXAMEN d'un coffre au trésor (1 action, au contact, réservé à « Détection des
# pièges ») : une inspection ciblée, mains sur le couvercle — le double de la fouille, qui
# balaie toute la portée de détection à distance.
PIEGE_BONUS_EXAMEN = 2 * PIEGE_BONUS_FOUILLE

# XP PERSONNELLE au détecteur / au désamorceur — valeurs demandées.
XP_DETECTION = 5
XP_DESAMORCAGE = 10

# Animations (sprite + son) jouées par le client à la révélation de la ligne de journal.
# Ids DIRECTS (premier étage de `animations.animation_pour`) et non des canaux de
# `COMBAT_ANIMATIONS_DEFAUT` : le chargement des variables de monde vide ce dict avant de
# le remplir depuis la base, un défaut de code pour un canal neuf y serait effacé en
# silence. Doc absent ou inactif ⇒ rien ne joue, rien ne casse.
ANIM_DECLENCHEMENT = "animation:piege_declenche"
ANIM_DESAMORCAGE_REUSSI = "animation:desamorcage_reussi"
ANIM_DESAMORCAGE_RATE = "animation:desamorcage_rate"

CAMP_MONDE = "monde"
CAMP_JOUEUR = "joueur"

ETAT_CACHE = "cache"
ETAT_DETECTE = "detecte"
ETAT_DESAMORCE = "desamorce"
ETAT_DECLENCHE = "declenche"
ETATS_ACTIFS = (ETAT_CACHE, ETAT_DETECTE)

# Valeur de terrain d'une falaise (même lecture que `combat.TERRAIN_FALAISE` — recopiée,
# importer le moteur ici créerait un cycle).
_TERRAIN_FALAISE = 3

# Bornes du bloc `pose_piege` d'une compétence.
POSE_ZONE_MAX = 3
POSE_PORTEE_MAX = 3


def _as_int(valeur, defaut: int = 0) -> int:
	try:
		return int(valeur)
	except (TypeError, ValueError):
		return defaut


def _borne(valeur: int, mini: int, maxi: int) -> int:
	return max(mini, min(maxi, valeur))


# ── Tag de salle ─────────────────────────────────────────────────────────────

def parametres_du_tag(tags) -> tuple | None:
	"""`(quantite, danger)` du premier tag `pieges_<q>_<d>` valide, ou None. Quantité
	bornée à [0, PIEGES_MAX], danger à [DANGER_MIN, DANGER_MAX]."""
	for tag in tags or []:
		m = TAG_RE.match(str(tag or "").strip())
		if not m:
			continue
		return (_borne(int(m.group(1)), 0, PIEGES_MAX),
				_borne(int(m.group(2)), DANGER_MIN, DANGER_MAX))
	return None


def types_du_tag(tags) -> list:
	"""Clés de TYPES portées par les tags `pieges_type_<cle>`, dans l'ordre ; inconnue ⇒ ignorée."""
	cles = [str(t or "").strip()[len(PREFIXE_TYPE):] for t in tags or []
			if str(t or "").strip().startswith(PREFIXE_TYPE)]
	return [c for c in cles if c in TYPES]


def effets_de_type(cle: str, danger: int) -> dict:
	"""Bloc `effets` d'un type au danger donné : chaque effet × danger, durée du type."""
	t = TYPES.get(cle)
	if not t:
		return {}
	d = _borne(_as_int(danger, 1), DANGER_MIN, DANGER_MAX)
	effets = {k: (v * d if not isinstance(v, dict) else {c: n * d for c, n in v.items()})
			  for k, v in t["effets"].items()}
	return dict(effets, duree=t["duree"])


def source_de(piege: dict) -> dict:
	"""Identité de l'effet qu'un piège laisse : par TYPE, jamais par piège — deux dards ne
	se cumulent pas (non-cumul par source, `consommables.poser_effet`)."""
	p = piege or {}
	return {"id": "piege:" + str(p.get("type") or p.get("id") or ""),
			"nom": p.get("nom") or "Piège", "icon": p.get("icon") or "🪤"}


def recit(piege: dict) -> str:
	"""« un piège », ou « un piège (Dard empoisonné) » quand le piège a un type."""
	return f"un piège ({piege['nom']})" if (piege or {}).get("type") else "un piège"


def degats_de(danger: int) -> str:
	"""Dégâts d'un piège de danger donné : `<danger>D6` (1D6 … 5D6)."""
	return f"{_borne(_as_int(danger, 1), DANGER_MIN, DANGER_MAX)}D6"


# ── Placement ────────────────────────────────────────────────────────────────

def case_au_sol(cells: list, x: int, y: int) -> bool:
	"""Case où l'on MARCHE (praticable, pas une falaise) : là seulement un piège a un sens."""
	if not cells or y < 0 or y >= len(cells):
		return False
	row = cells[y]
	if x < 0 or x >= len(row):
		return False
	return row[x] >= 1 and row[x] != _TERRAIN_FALAISE


def _cheby_cases(a: tuple, b: tuple) -> int:
	return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def nouveau_piege(pid: str, camp: str, x: int, y: int, danger: int, *, cases=None,
				  degats: str | None = None, effets: dict | None = None,
				  nom: str = "Piège", icon: str = "🪤", etat: str | None = None,
				  poseur_id: str | None = None) -> dict:
	"""Forme UNIQUE d'un piège (les deux camps)."""
	danger = _borne(_as_int(danger, 1), DANGER_MIN, DANGER_MAX)
	piege = {
		"id": pid, "camp": camp, "x": int(x), "y": int(y),
		"cases": [list(c) for c in (cases or [[x, y]])],
		"danger": danger,
		"degats": str(degats or degats_de(danger)),
		"effets": dict(effets or {}),
		"nom": nom, "icon": icon,
		"etat": etat or (ETAT_DETECTE if camp == CAMP_JOUEUR else ETAT_CACHE),
		"tentes": [], "vu_par": [],
	}
	if poseur_id:
		piege["poseur_id"] = poseur_id
	return piege


def placer_pieges(cells: list, dims: dict, departs, interdites, qte: int, danger: int,
				  rand_fn=None, prefixe: str = "piege_", types=(), au_sol_fn=None) -> list:
	"""Tire `qte` pièges `camp:"monde"` sur des cases au sol, hors `interdites` et à au
	moins PIEGES_DISTANCE_DEPART (Chebyshev) de chaque case de `departs`.

	Moins de cases éligibles que demandé ⇒ moins de pièges : on ne se replie JAMAIS sur une
	case proche du départ. `rand_fn` : flottant dans [0, 1) (défaut `random.random`).
	`types` : clés de TYPES, une tirée par piège. `au_sol_fn(cells, x, y)` : case admise
	(défaut `case_au_sol`, la marche en COMBAT)."""
	rand_fn = rand_fn or random.random
	au_sol_fn = au_sol_fn or case_au_sol
	departs = [(int(x), int(y)) for x, y in (departs or [])]
	interdites = {(int(x), int(y)) for x, y in (interdites or [])}
	w, h = int((dims or {}).get("x", 0) or 0), int((dims or {}).get("y", 0) or 0)
	candidates = []
	for y in range(h):
		for x in range(w):
			if (x, y) in interdites or not au_sol_fn(cells, x, y):
				continue
			if any(_cheby_cases((x, y), d) < PIEGES_DISTANCE_DEPART for d in departs):
				continue
			candidates.append((x, y))
	# Fisher-Yates partiel sur `rand_fn` : déterministe sous un hasard injecté.
	n = min(max(0, int(qte or 0)), len(candidates))
	for i in range(n):
		j = i + int(rand_fn() * (len(candidates) - i))
		j = min(j, len(candidates) - 1)
		candidates[i], candidates[j] = candidates[j], candidates[i]
	return [_piege_du_monde(f"{prefixe}{i}", x, y, danger, types, rand_fn)
			for i, (x, y) in enumerate(candidates[:n])]


def _piege_du_monde(pid: str, x: int, y: int, danger: int, types, rand_fn) -> dict:
	types = list(types or ())
	if not types:
		return nouveau_piege(pid, CAMP_MONDE, x, y, danger)
	cle = types[min(int(rand_fn() * len(types)), len(types) - 1)]
	return dict(nouveau_piege(pid, CAMP_MONDE, x, y, danger, effets=effets_de_type(cle, danger),
							  nom=TYPES[cle]["nom"], icon=TYPES[cle]["icon"]), type=cle)


def cases_carre(cx: int, cy: int, rayon: int, cells: list) -> list:
	"""Cases au sol d'un carré de Chebyshev de `rayon` centré sur (cx, cy) — l'emprise d'un
	piège posé. Rayon 0 = la case seule."""
	rayon = max(0, int(rayon or 0))
	return [[x, y]
			for y in range(cy - rayon, cy + rayon + 1)
			for x in range(cx - rayon, cx + rayon + 1)
			if case_au_sol(cells, x, y)]


# ── Jets ─────────────────────────────────────────────────────────────────────

def _difficulte(piege: dict) -> int:
	return _as_int((piege or {}).get("danger"), 1) * PIEGE_DIFFICULTE_PAR_DANGER


def seuil_detection(detecteur: dict, piege: dict, bonus: int = 0) -> int:
	"""Seuil d100 (jet ≤ seuil = repéré) : 50 + Int + bonus de compétence + `bonus` (fouille)
	− danger × PIEGE_DIFFICULTE_PAR_DANGER, borné à [5, 95] — idiome de
	`combat._detection_threshold`."""
	d = detecteur or {}
	return _borne(50 + _as_int(d.get("int")) + _as_int(d.get("detection_pieges"))
				  + _as_int(bonus) - _difficulte(piege), 5, 95)


def seuil_desamorcage(acteur: dict, piege: dict) -> int:
	"""Seuil d100 du désamorçage : 50 + Ag (les mains) + bonus de compétence + bonus du
	meilleur outil du sac (`outil_courant`) − difficulté."""
	a = acteur or {}
	outil = outil_courant(a)
	return _borne(50 + _as_int(a.get("ag")) + _as_int(a.get("desamorcage"))
				  + (outil["bonus"] if outil else 0) - _difficulte(piege), 5, 95)


# ── Outils de crochetage ─────────────────────────────────────────────────────
# Un item portant `bonus_desamorcage` > 0 (crochets, trousse, passe-partout) AUGMENTE le
# seuil de désamorçage de qui l'a dans son SAC — il ne donne jamais le droit d'essayer
# (`desamorcage` > 0, compétence seule). Seul le MEILLEUR compte : deux trousses ne
# s'additionnent pas. Un jet ≥ OUTIL_CASSE_JET sur un désamorçage raté brise l'outil
# employé ; le suivant prend le relais au geste d'après.

CLE_BONUS_OUTIL = "bonus_desamorcage"
OUTIL_CASSE_JET = 96


def _ref_item_id(ref) -> str | None:
	"""Id d'item d'une entrée d'inventaire (chaîne legacy ou `{item, poids}`)."""
	if isinstance(ref, str):
		return ref
	if isinstance(ref, dict) and isinstance(ref.get("item"), str):
		return ref["item"]
	return None


def outils_desamorcage(inventaire, get_doc_fn) -> list:
	"""Outils du sac, du meilleur au moins bon : `[{item, nom, bonus}]`, un par EXEMPLAIRE
	(ordre du sac à bonus égal — le premier gagne). Un doc relu une fois par id."""
	docs, out = {}, []
	for ref in inventaire or []:
		iid = _ref_item_id(ref)
		if not iid:
			continue
		if iid not in docs:
			docs[iid] = get_doc_fn(iid) or {}
		bonus = _as_int(docs[iid].get(CLE_BONUS_OUTIL))
		if bonus > 0:
			out.append({"item": iid, "nom": docs[iid].get("nom") or iid, "bonus": bonus})
	return sorted(out, key=lambda o: -o["bonus"])


def outil_courant(acteur: dict) -> dict | None:
	"""L'outil que l'acteur emploie : le meilleur de ceux qui ne sont pas encore brisés."""
	outils = (acteur or {}).get("outils_desamorcage") or []
	return outils[0] if outils else None


def briser_outil(acteur: dict, jet: int) -> dict | None:
	"""Désamorçage RATÉ : un jet ≥ OUTIL_CASSE_JET brise l'outil employé. Le retire de la
	liste vivante, l'inscrit dans `outils_brises` (retirés du sac à la clôture du combat) et
	le rend ; None si rien ne casse. Mute l'acteur."""
	outil = outil_courant(acteur)
	if outil is None or _as_int(jet) < OUTIL_CASSE_JET:
		return None
	acteur["outils_desamorcage"] = list(acteur["outils_desamorcage"][1:])
	acteur.setdefault("outils_brises", []).append(outil["item"])
	return outil


def retirer_outils_brises(inventaire, brises) -> list:
	"""Le sac sans UN exemplaire par outil brisé (le premier trouvé). Ne mute pas."""
	reste = list(inventaire or [])
	for iid in brises or []:
		for i, ref in enumerate(reste):
			if _ref_item_id(ref) == iid:
				del reste[i]
				break
	return reste


def seuil_detection_monstre(monstre: dict, piege: dict) -> int:
	"""Seuil d100 du flair d'un monstre : même compétence de détection que
	`combat._detection_threshold` (Vol, repli Int−10, repli Ag−30) − difficulté du piège."""
	m = monstre or {}
	vol, intel = _as_int(m.get("vol")), _as_int(m.get("int"))
	if vol > 0:
		skill = vol
	elif intel > 0:
		skill = intel - 10
	else:
		skill = _as_int(m.get("ag")) - 30
	return _borne(50 + skill - _difficulte(piege), 5, 95)


# ── Lectures ─────────────────────────────────────────────────────────────────

def est_actif(piege: dict) -> bool:
	return (piege or {}).get("etat") in ETATS_ACTIFS


def couvre(piege: dict, cases) -> bool:
	"""Le piège a-t-il une case dans `cases` (emprise d'un acteur) ?"""
	emprise = {tuple(c) for c in cases or []}
	return any(tuple(c) in emprise for c in (piege or {}).get("cases") or [])


def distance_piege(piege: dict, cases) -> int:
	"""Chebyshev entre les cases du piège et une emprise (la plus courte)."""
	pc = [tuple(c) for c in (piege or {}).get("cases") or []]
	ec = [tuple(c) for c in cases or []]
	if not pc or not ec:
		return 10 ** 6
	return min(_cheby_cases(a, b) for a in pc for b in ec)


def pieges_publics(pieges) -> list:
	"""Ce que le CLIENT peut voir : tout sauf les pièges encore cachés."""
	return [dict(p) for p in pieges or [] if (p or {}).get("etat") != ETAT_CACHE]


def pieges_desamorcables(pieges, acteur: dict, emprise) -> list:
	"""Pièges du MONDE détectés à Chebyshev ≤ 1 de l'emprise, si l'acteur sait désamorcer."""
	if _as_int((acteur or {}).get("desamorcage")) <= 0:
		return []
	return [p for p in pieges or []
			if p.get("camp") == CAMP_MONDE and p.get("etat") == ETAT_DETECTE
			and distance_piege(p, emprise) <= 1]


# ── Compétences de pose ──────────────────────────────────────────────────────

def normaliser_pose(raw) -> dict | None:
	"""Bloc `pose_piege` d'une compétence, normalisé, ou None s'il est absent/inexploitable
	(sans item à consommer, la compétence ne pose rien).

	{item, danger, degats, zone, portee, effets, nom, icon} — `degats` vide ⇒ `degats_de`,
	`zone` = rayon du carré couvert (0 = la case seule), `portee` ≥ 1."""
	if not isinstance(raw, dict):
		return None
	item = str(raw.get("item") or "").strip()
	if not item:
		return None
	danger = _borne(_as_int(raw.get("danger"), 1), DANGER_MIN, DANGER_MAX)
	# ⚠️ Seuls `buffs` (signés : une entrave est un buff négatif), `regen_pv`/`regen_pm`
	# (signées : négatif = POISON, perte au tour de la victime) et `duree` passent : c'est ce
	# que `combat._appliquer_effet_sur_cible` sait poser sur un monstre. Sans durée, rien.
	brut = raw.get("effets") if isinstance(raw.get("effets"), dict) else {}
	effets = {}
	duree = _as_int(brut.get("duree"))
	buffs = {str(k): _as_int(v) for k, v in (brut.get("buffs") or {}).items() if _as_int(v)}
	regen = {k: _as_int(brut.get(k)) for k in ("regen_pv", "regen_pm") if _as_int(brut.get(k))}
	if (buffs or regen) and duree > 0:
		effets = dict(regen, duree=duree)
		if buffs:
			effets["buffs"] = buffs
	return {
		"item": item,
		"danger": danger,
		"degats": str(raw.get("degats") or "").strip() or degats_de(danger),
		"zone": _borne(_as_int(raw.get("zone")), 0, POSE_ZONE_MAX),
		"portee": _borne(_as_int(raw.get("portee"), 1) or 1, 1, POSE_PORTEE_MAX),
		"effets": dict(effets),
		"nom": str(raw.get("nom") or "").strip(),
		"icon": str(raw.get("icon") or "").strip(),
	}
