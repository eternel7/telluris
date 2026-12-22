# utils/carte_quete.py
# OÙ se joue une quête dont le snapshot ne le dit pas — de quoi poser le bouton 🗺️ de l'onglet 📜
# (`quetes.quete_detail`, qui dessine avec `_carte_chasse`). Logique PURE : `get_doc_fn` et le
# graphe des lieux (`focalisation.charger_graphe`) sont injectés, rien n'est sauvé ni muté.
#
# Trois sources, dans cet ordre (Auteur, 12/12/2026) :
#   1. l'offre ÉCRITE RELUE (`localisation_relue`) : le snapshot d'une quête acceptée avant que son
#      offre ne porte une `localisation` n'en a pas — on la relit à l'affichage, sans migration
#      (apport d'un PNJ : « Les feux du tertre » ; offre d'une personnalité) ;
#   2. la zone DÉRIVÉE d'une quête d'influence kill / collect (`localisation_derivee`) : la zone la
#      plus proche de la cité où l'espèce — ou la ressource, sinon l'espèce source de la matière —
#      peut apparaître, lue sur les lieux PEUPLÉS (`zones.peupler_lieu`) : la cité, puis les lieux
#      qu'une connexion y relie. Carte seule : aucune rencontre garantie ;
#   3. la PORTE d'une visite (`localisation_visite`) : la case, sur la carte qui l'entoure, de la
#      connexion qui mène au lieu à visiter (« Ce que rêve le gouverneur » → la Halle d'Ingólfur).
#
# Rendu commun : `{lieu, position:{x, y}, depart}` — `depart` = le lieu d'où l'on part (BFS de la
# ligne d'orientation de `_carte_chasse`) ; None ⇒ le `giver`. Aucune localisation ⇒ None.

from utils import zones as zones_util


def _xy(pos) -> tuple | None:
	if isinstance(pos, dict):
		x, y = pos.get("x"), pos.get("y")
	elif isinstance(pos, (list, tuple)) and len(pos) >= 2:
		x, y = pos[0], pos[1]
	else:
		return None
	try:
		return int(x), int(y)
	except (TypeError, ValueError):
		return None


def _sans_rencontre(loc: dict | None) -> dict | None:
	"""Copie d'une localisation sans `rencontre` : une carte relue ne garantit rien."""
	if not loc:
		return None
	return {"lieu": loc["lieu"], "position": dict(loc["position"])}


# ── 1. Offre écrite relue ────────────────────────────────────────────────────────

def _offres_apport(pnj_doc: dict) -> list:
	"""Offres d'apport écrites d'un PNJ : forme seule ET liste `offres` (utils/offres.py)."""
	conf = ((pnj_doc or {}).get("services") or {}).get("apport") or {}
	out = [conf.get("offre")] if isinstance(conf.get("offre"), dict) else []
	out += [e.get("offre") for e in conf.get("offres") or [] if isinstance(e, dict) and isinstance(e.get("offre"), dict)]
	return out


def localisation_relue(q: dict, get_doc_fn) -> dict | None:
	"""La `localisation` que l'offre écrite porte AUJOURD'HUI, pour un snapshot qui n'en a pas.
	Quête d'influence : l'offre de même `cle` chez la personnalité (`giver`). Apport : l'offre de
	même id chez un PNJ posté dans le lieu donneur (`giver` = lieu, `apport.accepter`)."""
	from utils.apport import localisation_spec  # paresseux : apport tire quetes, qui nous importe
	giver = (q or {}).get("giver")
	if not giver:
		return None
	bloc = q.get("influence") or {}
	if bloc.get("sorte"):
		perso = get_doc_fn(giver) or {}
		for tpl in ((perso.get("influence") or {}).get("offres") or []):
			if isinstance(tpl, dict) and tpl.get("cle") == bloc["sorte"]:
				return _sans_rencontre(localisation_spec(tpl.get("localisation")))
		return None
	if not str(giver).startswith("lieu:"):
		return None
	lieu = get_doc_fn(giver) or {}
	for entree in lieu.get("pnj") or []:
		pid = (entree or {}).get("character")
		if not pid:
			continue
		for offre in _offres_apport(get_doc_fn(pid)):
			if offre.get("id") == q.get("id"):
				return localisation_spec(offre.get("localisation"))
	return None


# ── 2. Zone dérivée (influence kill / collect) ───────────────────────────────────

def _cles_de_la_cible(lieu_peuple: dict, cible: str, source: str | None) -> set:
	"""Clés de localisation (zones, `<zone>@<i>`) où la cible peut apparaître dans ce lieu peuplé.
	Une matière : ses `ressources`, sinon les `rencontres` de son espèce source (carcasse)."""
	def _cles(champ, cle, ident):
		return {z for e in lieu_peuple.get(champ) or [] if e.get(cle) == ident for z in (e.get("zones") or [])}
	if cible.startswith("espece:"):
		return _cles("rencontres", "espece", cible)
	cles = _cles("ressources", "ressource", cible)
	if not cles and source:
		cles = _cles("rencontres", "espece", source)
	return cles


def _meilleur_placement(lieu_peuple: dict, cles: set, portes: list) -> tuple | None:
	"""(distance, (x, y)) du placement couvrant `cles` le plus proche d'une porte ; sans porte
	mesurable, le premier placement. None si aucun placement ne couvre la cible."""
	meilleur = None
	for p in lieu_peuple.get("zone_influences") or []:
		if not zones_util.placement_couvre(p, cles):
			continue
		c = _xy(p)
		if c is None:
			continue
		d = min((max(abs(c[0] - px), abs(c[1] - py)) for px, py in portes), default=0)
		if meilleur is None or d < meilleur[0]:
			meilleur = (d, c)
	return meilleur


def _case(lieu_doc: dict, xy: tuple) -> dict:
	"""Centre de zone borné à la grille puis ramené sur une case praticable — la règle des chasses
	(`chasse.position_de_chasse`), pour que la carte ne vise ni le vide ni un mur."""
	from utils import chasse  # paresseux : chasse importe quetes
	pos = chasse.borner_position({"x": xy[0], "y": xy[1]}, lieu_doc.get("dimensions"))
	return chasse.case_praticable_proche(pos, lieu_doc) or pos


def localisation_derivee(cite_id: str, cible: str, depart: str | None, get_doc_fn, graphe: dict) -> dict | None:
	"""Zone la plus proche de la cité où `cible` (espece:… ou item:…) peut apparaître. La cité d'abord
	(distance à ses portes), puis les lieux qu'une connexion relie à la cité (distance aux cases
	d'arrivée depuis la cité) ; le premier niveau qui trouve l'emporte."""
	if not cite_id or not cible or not str(cible).startswith(("espece:", "item:")):
		return None
	source = None
	if cible.startswith("item:"):
		from utils.espece_source import espece_source
		source = espece_source(cible, get_doc_fn)
	niveaux = [[(cite_id, [a["porte"] for a in graphe.get(cite_id, [])])]]
	voisins: dict = {}
	for a in graphe.get(cite_id, []):
		v = a["voisin"]
		if v != cite_id:
			voisins.setdefault(v, [])
	for v in voisins:
		voisins[v] = [b["porte"] for b in graphe.get(v, []) if b["voisin"] == cite_id]
	niveaux.append(list(voisins.items()))
	for niveau in niveaux:
		trouve = None
		for lid, portes in niveau:
			brut = get_doc_fn(lid)
			if not brut or not brut.get("dimensions"):
				continue
			lieu = zones_util.peupler_lieu(brut, get_doc_fn)
			cles = _cles_de_la_cible(lieu, cible, source)
			m = _meilleur_placement(lieu, cles, portes) if cles else None
			if m and (trouve is None or m[0] < trouve[0]):
				trouve = (m[0], lid, lieu, m[1])
		if trouve:
			_, lid, lieu, xy = trouve
			return {"lieu": lid, "position": _case(lieu, xy), "depart": depart or cite_id}
	return None


# ── 3. Porte d'une visite ────────────────────────────────────────────────────────

def localisation_visite(cible: str, get_doc_fn, graphe: dict) -> dict | None:
	"""Case de la porte qui mène à `cible`, sur la carte de son `lieu_parent` de préférence, sinon
	sur la première carte qui y mène."""
	if not cible or not str(cible).startswith("lieu:"):
		return None
	cible_doc = get_doc_fn(cible) or {}
	parent = cible_doc.get("lieu_parent")
	entrees = [(b["voisin"], a) for b in graphe.get(cible, []) for a in graphe.get(b["voisin"], [])
			   if a["voisin"] == cible]
	entrees.sort(key=lambda e: 0 if e[0] == parent else 1)
	for lid, arete in entrees:
		lieu = get_doc_fn(lid)
		if lieu and lieu.get("dimensions"):
			x, y = arete["porte"]
			return {"lieu": lid, "position": {"x": x, "y": y}, "depart": None}
	return None


# ── Point d'entrée ───────────────────────────────────────────────────────────────

def localiser(q: dict, get_doc_fn, graphe_fn) -> dict | None:
	"""La localisation de carte d'une quête active sans `localisation` propre, ou None.
	Kill / collect / visite / enigme seulement (chasse, escorte, transport ont leur propre carte).
	`graphe_fn()` rend le graphe des lieux, lu seulement quand il sert (visite, zone dérivée)."""
	obj = (q or {}).get("objectif") or {}
	type_ = obj.get("type")
	if type_ not in ("kill", "collect", "visite", "enigme"):
		return None
	bloc = q.get("influence") or {}
	loc = localisation_relue(q, get_doc_fn)
	if loc:
		return dict(loc, depart=bloc.get("lieu"))
	if type_ in ("visite", "enigme"):
		cible = obj.get("cible")
		if type_ == "enigme":   # la porte du lieu où l'énigme s'ouvre
			cible = next(iter((get_doc_fn(cible) or {}).get("lieux") or []), None)
		loc = localisation_visite(cible, get_doc_fn, graphe_fn())
		return dict(loc, depart=bloc.get("lieu")) if loc else None
	if bloc.get("cite"):
		return localisation_derivee(bloc["cite"], obj.get("cible"), bloc.get("lieu"), get_doc_fn, graphe_fn())
	return None
