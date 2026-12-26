# utils/atteignable.py
# Cases d'un lieu où un MARCHEUR peut se rendre depuis ses entrées (pur, connexions injectées).
#
# Un rendez-vous d'escorte ou une élite de chasse posé sur l'eau, ou sur un îlot sans pont, rend la
# quête infaisable : le secours de Nidaros attendait au milieu du fjord (Auteur, 26/12/2026).
# `combat._walkable` ne suffit pas : l'eau (5) y est praticable. La règle ici est celle des flèches
# de /play (`scripts/deplacement.js` : case === 1 et murs `nav`), prolongée de proche en proche
# depuis chaque connexion venue d'un AUTRE lieu ; une connexion interne relie ses deux bouts.
# Barrières d'accès, vol magique et traversées sont ignorés.

import time
from collections import deque

SOL_MARCHABLE = 1      # miroir de `caseType1` (scripts/deplacement.js)

# Le tableau de guilde interroge le même lieu une fois par espèce : une inondation suffit.
# Clé (lieu, _rev), courte durée car une connexion ajoutée ne change pas le `_rev` du lieu.
MEMO_TTL_S = 120
MEMO_MAX = 32
_memo: dict = {}


def _noeuds(conn: dict, lieu_id: str) -> tuple:
	"""(cases de ce lieu, la connexion vient-elle d'un autre lieu ?)"""
	ici, ailleurs = [], False
	for n in (conn or {}).get("nodes") or []:
		if not isinstance(n, dict):
			continue
		if n.get("lieu") != lieu_id:
			ailleurs = True
			continue
		pos = n.get("pos")
		if isinstance(pos, (list, tuple)) and len(pos) >= 2:
			ici.append((int(pos[0]), int(pos[1])))
	return ici, ailleurs


def _inonder(cells: list, nav: dict, departs, vus: set) -> set:
	"""Ajoute à `vus` les cases gagnées à pied depuis `departs` ; rend les cases neuves. La case de
	départ compte même hors sol marchable : une porte peut être posée sur un seuil."""
	from utils.lieux import MOVE_OFFSETS, nav_allows  # paresseux : utils.lieux tire la base
	neuves = {c for c in departs if c not in vus and 0 <= c[1] < len(cells) and 0 <= c[0] < len(cells[c[1]])}
	vus |= neuves
	file = deque(neuves)
	while file:
		x, y = file.popleft()
		for dx, dy in MOVE_OFFSETS:
			nx, ny = x + dx, y + dy
			if (nx, ny) in vus or not (0 <= ny < len(cells) and 0 <= nx < len(cells[ny])):
				continue
			if cells[ny][nx] != SOL_MARCHABLE or not nav_allows(nav, x, y, dx, dy):
				continue
			vus.add((nx, ny))
			neuves.add((nx, ny))
			file.append((nx, ny))
	return neuves


def cases_atteignables(lieu_doc: dict, connexions: list | None) -> set:
	"""Cases `(x, y)` de sol marchable joignables à pied. Aucune entrée connue ⇒ la plus grande
	région d'un seul tenant (un lieu sans porte mesurable garde une cible sur la terre ferme)."""
	cells = (lieu_doc or {}).get("cells") or []
	if not cells:
		return set()
	nav = lieu_doc.get("nav") or {}
	vus: set = set()
	internes, entrees = [], []
	for conn in connexions or []:
		ici, ailleurs = _noeuds(conn, lieu_doc.get("_id"))
		if ailleurs:
			entrees.extend(ici)
		elif len(ici) >= 2:
			internes.append(ici)
	if entrees:
		_inonder(cells, nav, entrees, vus)
		avance = True
		while avance:
			avance = False
			for bouts in internes:
				if any(b in vus for b in bouts) and _inonder(cells, nav, bouts, vus):
					avance = True
	else:
		explorees: set = set()
		for y, ligne in enumerate(cells):
			for x, v in enumerate(ligne):
				if v == SOL_MARCHABLE and (x, y) not in explorees:
					region = _inonder(cells, nav, [(x, y)], explorees)
					if len(region) > len(vus):
						vus = region
	return {(x, y) for x, y in vus if cells[y][x] == SOL_MARCHABLE}


def du_lieu(lieu_doc: dict, connexions_fn=None) -> set:
	"""`cases_atteignables` avec les connexions lues par `connexions_fn(lieu_id)` (défaut : la base).
	Connexions illisibles ⇒ la plus grande région. Mémorisé par (lieu, `_rev`) sur la voie par défaut."""
	lid, rev = (lieu_doc or {}).get("_id"), (lieu_doc or {}).get("_rev")
	if not (lieu_doc or {}).get("cells"):
		return set()
	cle = (lid, rev) if connexions_fn is None and rev else None
	now = time.monotonic()
	if cle and cle in _memo and now - _memo[cle][0] < MEMO_TTL_S:
		return _memo[cle][1]
	if connexions_fn is None:
		from utils.lieux import connexions_du_lieu as connexions_fn
	try:
		connexions = connexions_fn(lid)
	except Exception:
		connexions, cle = None, None
	cases = cases_atteignables(lieu_doc, connexions)
	if cle:
		if len(_memo) >= MEMO_MAX:
			_memo.clear()
		_memo[cle] = (now, cases)
	return cases
