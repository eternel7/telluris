# utils/recherche_personne.py
# D'où vient une quête, et « Je cherche quelqu'un… » (Auteur, 13/12/2026). Logique PURE :
# `get_doc_fn`, le graphe des lieux (`focalisation.charger_graphe`) et la route d'image sont
# injectés ; rien n'est sauvé ni muté.
#
# 1. ORIGINE d'une quête active (`origine`) → la ligne « Donnée par Þórir — La Halte des Fumées,
#    Reykjavik » de l'onglet 📜. Donneur, dans cet ordre :
#      a. `q["donneur"]`, posé à l'acceptation par le dialogue PNJ (routers/pnj) ;
#      b. le `giver` d'une quête d'influence (c'est la personnalité, `pnj:*`) ;
#      c. RELU pour un snapshot d'avant : le PNJ posté dans le lieu `giver` dont une offre écrite
#         (transport / escorte / apport, forme seule ou `offres`) porte l'id de la quête.
#    Sans donneur identifiable (tableau de guilde, course générée), seul le lieu est dit.
#
# 2. RECHERCHE d'une personne citée (`repondre`) : seul un PNJ qui sait INDIQUER UN LIEU (service
#    `direction`, `peut_indiquer` — Auteur, 15/12/2026) la propose ; il répond selon la DISTANCE
#    entre son lieu et l'endroit HABITUEL de la personne (le lieu où elle a donné la quête — sa
#    position du moment n'est jamais connue : elle peut être absente) :
#      ici   → même lieu ;
#      cite  → même cité (ancêtre juste sous le pays, ou sommet sans pays) : direction + croquis
#              de la carte de la cité ;
#      pays  → même pays (ancêtre `categorie == "pays"`) : la cité + croquis du pays ;
#      sinon → « Connais pas. »
#    Le croquis est APPROXIMATIF : cercle de `RAYON_CROQUIS` cases, centre décalé d'au plus une
#    case par axe — décalage tiré d'un hachage (interlocuteur, personne) : la réponse ne change
#    pas d'une demande à l'autre. Rien n'est conservé : il faut redemander.

import hashlib

RAYON_CROQUIS = 2           # cases : le décalage (≤ 1 par axe) reste dans le cercle
SERVICES_OFFRES = ("transport", "escorte", "apport")
# Seuils de distance, en fraction du plus grand côté de la carte (distance de Tchebychev).
SEUIL_PROCHE = 0.15
SEUIL_MOYEN = 0.4
DISTANCES = {
	"cite": ("c'est tout près", "c'est un peu plus loin", "c'est à l'autre bout de la ville"),
	"pays": ("ce n'est pas loin d'ici", "c'est à quelques jours de route", "c'est loin d'ici"),
}

CHOIX_RECHERCHE = "__recherche"


# ── Lieux ────────────────────────────────────────────────────────────────────────

def _label(doc: dict | None, lid: str = "") -> str:
	return (doc or {}).get("label") or (doc or {}).get("nom") or (lid.split(":", 1)[-1] if lid else "—")


def chaine(lieu_id: str | None, get_doc_fn, max_profondeur: int = 12) -> list:
	"""[lieu, parent, grand-parent…] (docs) en remontant `lieu_parent` ; borné contre un cycle."""
	out, vus = [], set()
	while lieu_id and lieu_id not in vus and len(out) < max_profondeur:
		vus.add(lieu_id)
		doc = get_doc_fn(lieu_id)
		if not doc:
			break
		out.append(doc)
		lieu_id = doc.get("lieu_parent")
	return out


def pays_de(ch: list) -> str | None:
	return next((d.get("_id") for d in ch if d.get("categorie") == "pays"), None)


def cite_de(ch: list) -> str | None:
	"""Ancêtre (ou soi) placé juste sous le pays ; sans pays, le sommet. Un pays n'a pas de cité."""
	if not ch or ch[0].get("categorie") == "pays":
		return None
	for i, d in enumerate(ch):
		if i + 1 < len(ch) and ch[i + 1].get("categorie") == "pays":
			return d.get("_id")
	return ch[-1].get("_id")


def _enfant_sous(ch: list, cadre: str) -> str | None:
	"""L'ancêtre (ou soi) dont le parent est `cadre` — la porte à viser sur la carte du cadre."""
	for i, d in enumerate(ch):
		if i + 1 < len(ch) and ch[i + 1].get("_id") == cadre:
			return d.get("_id")
	return None


# ── Donneur ──────────────────────────────────────────────────────────────────────

def peut_indiquer(pnj_doc: dict | None) -> bool:
	"""Ce PNJ sait-il indiquer un lieu (service `direction`) ? Seul lui renseigne sur une personne."""
	return bool(((pnj_doc or {}).get("services") or {}).get("direction"))


def _ids_offres(pnj_doc: dict | None) -> set:
	ids = set()
	for service in SERVICES_OFFRES:
		conf = ((pnj_doc or {}).get("services") or {}).get(service) or {}
		blocs = [conf.get("offre")] + [(e or {}).get("offre") for e in conf.get("offres") or [] if isinstance(e, dict)]
		ids |= {b.get("id") for b in blocs if isinstance(b, dict) and b.get("id")}
	return ids


def _entree_de(lieu_doc: dict | None, pnj_id: str) -> dict | None:
	return next((e for e in (lieu_doc or {}).get("pnj") or []
				 if isinstance(e, dict) and e.get("character") == pnj_id), None)


def lieu_de_la_quete(q: dict) -> str | None:
	"""Lieu où la quête a été donnée : le `giver` quand c'est un lieu, sinon le lieu de
	l'antichambre d'une quête d'influence."""
	giver = (q or {}).get("giver")
	if isinstance(giver, str) and giver.startswith("lieu:"):
		return giver
	return ((q or {}).get("influence") or {}).get("lieu")


def donneur_de(q: dict, get_doc_fn) -> str | None:
	"""Id `pnj:*` du donneur (cf. en-tête), ou None."""
	if (q or {}).get("donneur"):
		return q["donneur"]
	giver = (q or {}).get("giver")
	if isinstance(giver, str) and giver.startswith("pnj:"):
		return giver
	lieu = get_doc_fn(giver) if isinstance(giver, str) and giver.startswith("lieu:") else None
	for e in (lieu or {}).get("pnj") or []:
		pid = (e or {}).get("character") if isinstance(e, dict) else None
		if pid and q.get("id") in _ids_offres(get_doc_fn(pid)):
			return pid
	return None


def nom_du_pnj(pnj_id: str, lieu_doc: dict | None, get_doc_fn) -> str:
	"""Nom affiché : celui de l'entrée du lieu (surnom local), sinon celui du doc."""
	entree = _entree_de(lieu_doc, pnj_id) or {}
	return entree.get("nom") or (get_doc_fn(pnj_id) or {}).get("nom") or pnj_id.split(":", 1)[-1]


def origine(q: dict, get_doc_fn) -> dict | None:
	"""{nom, lieu, cite} affichables (nom/cite None si inconnus ou redondants), ou None."""
	lid = lieu_de_la_quete(q)
	if not lid:
		return None
	ch = chaine(lid, get_doc_fn)
	if not ch:
		return None
	pid = donneur_de(q, get_doc_fn)
	cite = cite_de(ch)
	cite_doc = next((d for d in ch if d.get("_id") == cite), None)
	return {
		"nom": nom_du_pnj(pid, ch[0], get_doc_fn) if pid else None,
		"lieu": _label(ch[0], lid),
		"cite": _label(cite_doc, cite) if cite and cite != lid else None,
	}


def personnes_citees(character: dict, get_doc_fn, exclure: str | None = None) -> list:
	"""[{pnj, nom, lieu, quete}] des donneurs identifiables des quêtes actives, un par PNJ,
	sans l'interlocuteur (`exclure`)."""
	out, vus = [], {exclure} if exclure else set()
	for q in (character or {}).get("quetes_actives") or []:
		pid, lid = donneur_de(q, get_doc_fn), lieu_de_la_quete(q)
		if not pid or not lid or pid in vus:
			continue
		vus.add(pid)
		out.append({"pnj": pid, "nom": nom_du_pnj(pid, get_doc_fn(lid), get_doc_fn),
					"lieu": lid, "quete": q.get("titre") or "—"})
	return out


# ── Réponse ──────────────────────────────────────────────────────────────────────

def _xy(pos) -> tuple | None:
	if isinstance(pos, dict):
		pos = (pos.get("x"), pos.get("y"))
	try:
		return int(pos[0]), int(pos[1])
	except (TypeError, ValueError, IndexError):
		return None


def _porte(graphe: dict, cadre: str, vers: str | None) -> tuple | None:
	"""Case, sur la carte du cadre, d'une connexion qui mène à `vers`."""
	return next((tuple(a["porte"]) for a in graphe.get(cadre, []) if a.get("voisin") == vers), None)


def niveau(lieu_courant: str, lieu_cible: str, get_doc_fn) -> tuple:
	"""(niveau, cadre, chaîne courante, chaîne cible) — niveau ∈ ici / cite / pays / inconnu ;
	`cadre` = la carte du croquis (cité ou pays)."""
	ch_l, ch_t = chaine(lieu_courant, get_doc_fn), chaine(lieu_cible, get_doc_fn)
	if lieu_courant and lieu_courant == lieu_cible:
		return "ici", None, ch_l, ch_t
	cite_l, cite_t = cite_de(ch_l), cite_de(ch_t)
	if cite_t and cite_l == cite_t:
		return "cite", cite_t, ch_l, ch_t
	pays_l, pays_t = pays_de(ch_l), pays_de(ch_t)
	if pays_t and pays_l == pays_t:
		return "pays", pays_t, ch_l, ch_t
	return "inconnu", None, ch_l, ch_t


def a_lieu(nom: str) -> str:
	"""« à » contracté devant un nom de lieu : « au Coq », « à la Halte », « à Reykjavik »."""
	for article, contraction in (("Le ", "au "), ("Les ", "aux "), ("La ", "à la "), ("L'", "à l'"), ("L’", "à l’")):
		if nom.startswith(article):
			return contraction + nom[len(article):]
	return f"à {nom}"


def _vers(direction: str) -> str:
	return f"vers l'{direction}" if direction[:1] in ("e", "o") else f"vers le {direction}"


def _distance(niv: str, de: tuple, a: tuple, dims: dict) -> str:
	cote = max(int((dims or {}).get("x") or 1), int((dims or {}).get("y") or 1), 1)
	r = max(abs(de[0] - a[0]), abs(de[1] - a[1])) / cote
	proche, moyen, loin = DISTANCES[niv]
	return proche if r < SEUIL_PROCHE else (moyen if r < SEUIL_MOYEN else loin)


def decalage(interlocuteur: str, cible: str) -> tuple:
	"""(dx, dy) ∈ {-1, 0, 1}² stable pour ce couple : le croquis ne bouge pas d'une demande à l'autre."""
	h = hashlib.sha1(f"{interlocuteur}|{cible}".encode("utf-8")).digest()
	return h[0] % 3 - 1, h[1] % 3 - 1


def _croquis(cadre_doc: dict, cible_xy: tuple, interlocuteur: str, cible: str, image_route_fn) -> dict | None:
	dims = cadre_doc.get("dimensions") or {}
	image, route = image_route_fn(cadre_doc)
	if not dims or not image or not route:
		return None
	dx, dy = decalage(interlocuteur, cible)
	x = min(max(cible_xy[0] + dx, 0), max(int(dims.get("x") or 1) - 1, 0))
	y = min(max(cible_xy[1] + dy, 0), max(int(dims.get("y") or 1) - 1, 0))
	return {
		"position": {"x": x, "y": y},
		"dimensions": dims,
		"image": image,
		"image_route": route,
		"lieu_nom": _label(cadre_doc),
		"direction_texte": "Croquis à main levée : quelque part dans le cercle.",
		"rayon": RAYON_CROQUIS,
	}


def repondre(character: dict, interlocuteur: str, personne: dict, get_doc_fn, graphe: dict,
			 presents: list, image_route_fn) -> dict:
	"""{texte, croquis?} : ce que dit `interlocuteur` de `personne` ({pnj, nom, lieu}).
	`presents` = ids des PNJ présents au lieu courant ; `image_route_fn(lieu_doc)` → (image, route)."""
	nom, cible = personne["nom"], personne["lieu"]
	lieu_courant = (character or {}).get("lieu")
	niv, cadre, ch_l, ch_t = niveau(lieu_courant, cible, get_doc_fn)
	if niv == "ici":
		if personne["pnj"] in (presents or []):
			return {"texte": f"« {nom} ? Juste là. »"}
		return {"texte": f"« {nom} ? C'est ici, d'habitude. Pas aujourd'hui, on dirait. Revenez plus tard. »"}
	if niv == "inconnu":
		return {"texte": f"« {nom} ? Connais pas. »"}
	cadre_doc = next((d for d in ch_t if d.get("_id") == cadre), None) or {}
	lieu_nom = _label(ch_t[0] if ch_t else None, cible)
	# Origine : la porte du lieu courant sur la carte du cadre, ou la case du joueur s'il s'y tient.
	de = (_xy(character.get("position")) if lieu_courant == cadre
		  else _porte(graphe, cadre, _enfant_sous(ch_l, cadre)))
	vers_id = cible if cible == cadre else _enfant_sous(ch_t, cadre)
	a = _porte(graphe, cadre, vers_id)
	if de and a:
		direction = _direction(de, a)
		ou = (f"{_distance(niv, de, a, cadre_doc.get('dimensions'))}, {_vers(direction)}"
			  if direction else "c'est juste à côté")
	else:
		ou = None
	if niv == "cite":
		dest = a_lieu(lieu_nom)
	else:
		cite_t = cite_de(ch_t)
		cite_nom = _label(next((d for d in ch_t if d.get("_id") == cite_t), None), cite_t or "")
		dest = a_lieu(cite_nom) if not cite_t or cite_t == cible else f"{a_lieu(cite_nom)}, {a_lieu(lieu_nom)}"
	texte = f"« {nom} ? Allez voir {dest}" + (f" : {ou}. »" if ou else ". »")
	rep = {"texte": texte}
	if a:
		croquis = _croquis(cadre_doc, a, interlocuteur, personne["pnj"], image_route_fn)
		if croquis:
			rep["croquis"] = croquis
	return rep


# ── Nœuds synthétiques (hors de l'arbre du PNJ, rendus par le client comme les autres) ──

def ajouter_choix(noeud: dict) -> None:
	"""Ajoute « Je cherche quelqu'un… » au nœud rendu, avant le premier choix qui clôt."""
	choix = noeud.setdefault("choix", [])
	if any(c.get("id") == CHOIX_RECHERCHE for c in choix):
		return
	entree = {"id": CHOIX_RECHERCHE, "label": "« Je cherche quelqu'un… »", "recherche": {}}
	i = next((k for k, c in enumerate(choix) if c.get("ferme")), len(choix))
	choix.insert(i, entree)


def _retour() -> dict:
	return {"id": "__recherche_retour", "label": "« Autre chose… »", "recherche": {"retour": True}}


def noeud_liste(personnes: list) -> dict:
	choix = [{"id": f"{CHOIX_RECHERCHE}:{p['pnj']}", "label": f"{p['nom']} ({p['quete']})",
			  "recherche": {"personne": p["pnj"]}} for p in personnes]
	return {"id": CHOIX_RECHERCHE, "texte": "« Qui cherchez-vous ? »", "choix": choix + [_retour()]}


def noeud_reponse(texte: str) -> dict:
	return {"id": f"{CHOIX_RECHERCHE}_reponse", "texte": texte,
			"choix": [{"id": CHOIX_RECHERCHE, "label": "« Et quelqu'un d'autre… »", "recherche": {}}, _retour()]}


def _direction(de: tuple, a: tuple) -> str:
	from utils.chasse import direction_cardinale_simple  # paresseux : chasse tire quetes
	return direction_cardinale_simple(de, a)
