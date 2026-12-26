# utils/renom.py
# RENOM DE CITÉ (pur, DB injectée) : ce qu'une ville pense d'un personnage.
#
# ⚠️ ENTIÈREMENT DÉRIVÉ, rien n'est stocké : somme des écarts à la cote neutre de TOUS les docs
# `relation` du personnage dont le lieu appartient à la cité (Auteur, 26/12/2026 : « calcul
# depuis les cotes »). Une SOMME et non une moyenne : les cotes bougent d'un point à la fois, une
# moyenne restait collée à 50-53 pour tout le monde. Toute faute qui baisse une cote baisse donc
# le renom, sans second compteur à tenir.
#
# ⚠️ Le renom ne MODIFIE jamais une cote (`value`) : il se nourrirait de lui-même. Ses effets
# s'ajoutent au moment de lire un prix, une confiance, un seuil.
#
# Effets : tableau de guilde (offres verrouillées, place réservée, prime), confiance / fréquence /
# cargaison des courses et progénitures, condition `renom_min` (dialogues et accès), prix,
# renseignement, auberge, guides, contrats de mission, propriétés.

from db import config
from models import character_stats
from utils import marche

ETRANGER, CONNU, ESTIME, PROTEGE, FIGURE = range(5)
# Clés écrites dans la DONNÉE (`renom_min: {cite, palier}`) et libellés lus par le joueur.
CLES = ("etranger", "connu", "estime", "protege", "figure")
NOMS = ("Étranger", "Connu", "Estimé", "Protégé de la cité", "Figure de la cité")

# Palier exigé par le RANG d'une offre du tableau ; un rang absent d'ici est ouvert à tous.
PALIER_DU_RANG = {"C": CONNU, "B": ESTIME, "A": PROTEGE, "S": FIGURE, "S+": FIGURE}
PALIER_RESERVE = ESTIME

_PROFONDEUR_MAX = 8
_CHAMPS_LIEU = ["_id", "categorie", "lieu_parent"]

# {lieu_id: cité ou None}, par process ; vidé par `marche.reset_prix_cache`. N'est rempli que par
# la base réelle (jamais par un finder injecté).
_cites_memo: dict = {}


def reset() -> None:
	_cites_memo.clear()


# ── Paliers ──────────────────────────────────────────────────────────────────────

def seuils() -> tuple:
	return (int(character_stats.RENOM_SEUIL_CONNU), int(character_stats.RENOM_SEUIL_ESTIME),
			int(character_stats.RENOM_SEUIL_PROTEGE), int(character_stats.RENOM_SEUIL_FIGURE))


def palier_de(valeur) -> int:
	v = int(valeur or 0)
	return sum(1 for s in seuils() if v >= s)


def palier_de_cle(cle) -> int | None:
	return CLES.index(cle) if isinstance(cle, str) and cle in CLES else None


# ── Valeur ───────────────────────────────────────────────────────────────────────

def _lieux(ids: list, find_docs_fn) -> list:
	ids = sorted(ids)
	selector = {"type": "lieu", "_id": {"$in": ids}}
	try:
		docs = find_docs_fn(selector, fields=_CHAMPS_LIEU)
	except TypeError:      # finder injecté sans projection (tests purs)
		docs = find_docs_fn(selector)
	return [d for d in docs or [] if d.get("_id") in ids]


def cites_des_lieux(lieu_ids, find_docs_fn=None) -> dict:
	"""`{lieu_id: id de sa cité ou None}` : remontée des `lieu_parent` jusqu'à une cité
	(`marche.est_cite`), par NIVEAU — une requête par étage, jamais une par lieu. Une
	implantation, qui n'est pas un doc `lieu`, se reconnaît à son préfixe."""
	memo = _cites_memo if find_docs_fn is None else {}
	fn = find_docs_fn or config.find_docs
	depart = [i for i in dict.fromkeys(lieu_ids) if isinstance(i, str) and i and i not in memo]
	parents: dict = {}
	cites: set = set()
	a_lire = {i for i in depart if i.startswith("lieu:")}
	cites |= {i for i in depart if i.startswith("implantation:")}
	for _ in range(_PROFONDEUR_MAX):
		if not a_lire:
			break
		suivants = set()
		for d in _lieux(list(a_lire), fn):
			if marche.est_cite(d):
				cites.add(d["_id"])
				continue
			p = d.get("lieu_parent")
			parents[d["_id"]] = p
			if isinstance(p, str) and p.startswith("implantation:"):
				cites.add(p)
			elif isinstance(p, str) and p.startswith("lieu:") and p not in parents and p not in cites:
				suivants.add(p)
		a_lire = suivants
	for i in depart:
		cur, vus = i, set()
		while cur in parents and cur not in cites and cur not in vus:
			vus.add(cur)
			cur = parents[cur]
		if cur in cites:
			memo[i] = cur
		elif cur is None:      # chaîne lue jusqu'au bout, hors de toute cité (un maillon ILLISIBLE
			memo[i] = None     # n'est pas mémorisé : la base répondra peut-être la fois d'après)
	return {i: memo.get(i) for i in lieu_ids}


def _relations(character: dict, find_docs_fn=None) -> list:
	cid = (character or {}).get("_id")
	if not cid:
		return []
	selector = {"type": "relation", "character_id": cid}
	fn = find_docs_fn or config.find_docs
	try:
		docs = fn(selector, fields=["_id", "type", "character_id", "lieu_id", "value"])
	except TypeError:
		docs = fn(selector)
	return [d for d in docs or [] if d.get("type") == "relation" and d.get("character_id") == cid]


def renoms(character: dict, find_docs_fn=None, relations: list | None = None) -> dict:
	"""`{cité: valeur}` de toutes les cités où le personnage a une cote. `relations` : docs déjà
	lus par l'appelant. Les cotes portées par un employé de propriété n'ont pas de cité."""
	rels = _relations(character, find_docs_fn) if relations is None else relations
	cites = cites_des_lieux([r.get("lieu_id") for r in rels], find_docs_fn)
	neutre = int(character_stats.RELATION_INITIALE)
	out: dict = {}
	for r in rels:
		cite = cites.get(r.get("lieu_id"))
		if cite:
			out[cite] = out.get(cite, 0) + marche.relation_value(r) - neutre
	return out


def cite_du_lieu(lieu_doc: dict | None, get_doc_fn=None) -> str | None:
	"""Cité où se trouve ce lieu (lui-même s'il en est une)."""
	fn = get_doc_fn or config.get_doc
	doc, vus = lieu_doc, set()
	while doc and doc.get("_id") not in vus and len(vus) < _PROFONDEUR_MAX:
		if marche.est_cite(doc):
			return doc.get("_id")
		vus.add(doc.get("_id"))
		parent = doc.get("lieu_parent")
		doc = fn(parent) if parent else None
	return None


def valeur_ici(character: dict, lieu_doc: dict | None, get_doc_fn=None, find_docs_fn=None) -> int:
	cite = cite_du_lieu(lieu_doc, get_doc_fn)
	return renoms(character, find_docs_fn).get(cite, 0) if cite else 0


def palier_ici(character: dict, lieu_doc: dict | None, get_doc_fn=None, find_docs_fn=None) -> int:
	return palier_de(valeur_ici(character, lieu_doc, get_doc_fn, find_docs_fn))


# ── Condition `renom_min` ────────────────────────────────────────────────────────

def filtre_valide(filtre) -> bool:
	return (isinstance(filtre, dict) and set(filtre) == {"cite", "palier"}
			and isinstance(filtre["cite"], str) and filtre["cite"].startswith(("lieu:", "implantation:"))
			and palier_de_cle(filtre["palier"]) is not None)


def condition_ok(filtre, valeurs: dict | None) -> bool:
	"""Prédicat PARTAGÉ dialogues / accès : `{cite, palier}`. Fail-closed."""
	return filtre_valide(filtre) and palier_de((valeurs or {}).get(filtre["cite"], 0)) >= palier_de_cle(filtre["palier"])


# ── Vue client ───────────────────────────────────────────────────────────────────

def vue(valeur) -> dict:
	"""Palier, jauge vers le suivant et avantages du moment, pour l'onglet 🤝 et le tableau."""
	v, s = int(valeur or 0), seuils()
	p = palier_de(v)
	bas = 0 if p == ETRANGER else s[p - 1]
	haut = s[p] if p < FIGURE else None
	return {
		"valeur": v, "palier": p, "nom": NOMS[p],
		"suivant": {"nom": NOMS[p + 1], "manque": haut - v} if haut is not None else None,
		"jauge_pct": 100 if haut is None else max(0, min(100, round(100 * (v - bas) / max(1, haut - bas)))),
		"avantages": avantages(p),
	}


def avantages(palier: int) -> list:
	if palier <= ETRANGER:
		return []
	out = []
	rangs = [r for r, p in PALIER_DU_RANG.items() if p <= palier]
	out.append("quêtes de guilde jusqu'au rang " + rangs[-1])
	if palier >= PALIER_RESERVE:
		out.append("quête réservée au tableau")
	for pct, texte in ((character_stats.RENOM_PRIME_PCT * palier, "primes de guilde +{} %"),
					   (character_stats.RENOM_REMISE_PCT * palier, "auberge, guides, contrats et logement −{} %")):
		if pct > 0:
			out.append(texte.format(f"{pct:g}".replace(".", ",")))
	if character_stats.RENOM_PRIX_COTE > 0:
		out.append("meilleurs prix chez les marchands")
	return out


# ── Tableau de guilde ────────────────────────────────────────────────────────────

def verrous(offres: list, rang_fn) -> dict:
	"""`{id d'offre: palier exigé}`. Une quête ÉCRITE n'exige rien. QUETE_BOARD_OUVERTES_MIN offres
	générées restent ouvertes à TOUS (les plus basses), pour qu'un nouveau venu ne trouve jamais un
	tableau fermé ; la place réservée n'entre pas dans ce compte."""
	exige, normales = {}, []
	for o in offres:
		if o.get("source") != "genere":
			exige[o.get("_id")] = ETRANGER
			continue
		p = PALIER_DU_RANG.get(rang_fn(o), ETRANGER)
		if o.get("reservee"):
			exige[o.get("_id")] = max(p, PALIER_RESERVE)
		else:
			exige[o.get("_id")] = p
			normales.append(o.get("_id"))
	minimum = int(character_stats.QUETE_BOARD_OUVERTES_MIN)
	for oid in sorted(normales, key=lambda i: (exige[i], str(i)))[:max(0, minimum)]:
		exige[oid] = ETRANGER
	return exige


def prime(cuivre, palier: int) -> int:
	return max(0, int(round(int(cuivre or 0) * float(character_stats.RENOM_PRIME_PCT) * palier / 100)))


# ── Courses et progénitures ──────────────────────────────────────────────────────

def confiance_avec_renom(cote: int, seuil: int, character: dict, lieu_doc: dict, get_doc_fn=None,
						 find_docs_fn=None) -> bool:
	"""La cote, relevée par le renom, atteint-elle le seuil ? Le renom n'est LU que s'il peut faire
	la différence (ce test est rejoué à chaque nœud de dialogue)."""
	if cote >= seuil:
		return True
	pas = int(character_stats.RENOM_CONFIANCE)
	# Banni : aucun renom ne rouvre une porte que ce marchand a fermée.
	if cote <= 0 or cote + pas * FIGURE < seuil:
		return False
	return cote + pas * palier_ici(character, lieu_doc, get_doc_fn, find_docs_fn) >= seuil


def facteur_frequence(palier: int) -> float:
	return 1 + float(character_stats.RENOM_COURSE_PROBA_PCT) * palier / 100


def facteur_cargaison(palier: int) -> float:
	return 1 + float(character_stats.RENOM_CARGAISON_PCT) * palier / 100


# ── Commerce et vie en ville ─────────────────────────────────────────────────────

def avec_renom(relation_doc: dict, character: dict, lieu_doc: dict, get_doc_fn=None, find_docs_fn=None) -> dict:
	"""Pose `bonus_renom` (points de cote pour le PRIX seul) sur une relation qui va servir à
	afficher ou appliquer un prix. `marche.get_relation` le retire à chaque lecture : une valeur
	restée en base ne vaut rien."""
	bonus = int(character_stats.RENOM_PRIX_COTE) * palier_ici(character, lieu_doc, get_doc_fn, find_docs_fn)
	if bonus > 0:
		relation_doc["bonus_renom"] = bonus
	else:
		relation_doc.pop("bonus_renom", None)
	return relation_doc


def remise(character: dict, lieu_doc: dict | None, get_doc_fn=None, find_docs_fn=None) -> float:
	"""Part retirée d'un tarif de la cité (nuit, guide, contrat de mission, logement)."""
	pas = float(character_stats.RENOM_REMISE_PCT)
	return min(0.9, pas * palier_ici(character, lieu_doc, get_doc_fn, find_docs_fn) / 100) if pas > 0 else 0.0


def cote_renseignement(cote: int | None, character: dict, lieu_doc: dict, get_doc_fn=None, find_docs_fn=None) -> int | None:
	if cote is None:
		return None
	return min(100, cote + int(character_stats.RENOM_RENSEIGNEMENT_COTE)
			   * palier_ici(character, lieu_doc, get_doc_fn, find_docs_fn))
