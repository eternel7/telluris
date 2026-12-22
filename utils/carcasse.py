# utils/carcasse.py
# Découpe d'une carcasse en PORTIONS LOCALISÉES (tête, corps, pattes, queue, ailes), puis
# d'une portion en MORCEAUX.
#
# RÈGLE (Auteur 12/12) : TOUTE carcasse est découpable, TOUT LE TEMPS — aucun test de poids
# ni de charge. Chaîne : carcasse → portions anatomiques → morceaux ; un MORCEAU (tag
# `morceau`) est TERMINAL. C'est le seul arrêt, et il est nécessaire : le dépeçage plancher
# chaque matière à 1 par pièce (`max(1, round(base × poids / DEPECAGE_POIDS_REF))`), une
# découpe sans fin rendrait 1 crâne par miette.
#
# Miroir délibéré de `utils/bois.py` — même geste joueur (`POST /api/couper`), même mise en
# commun de l'outil dans le groupe (`expedition.porteur_avec_tag`), mais l'OUTIL est une lame
# (`CARCASSE_TRANCHANT_TAG`).
#
# ⚠️ DOCS CRÉÉS À LA VOLÉE (`assurer_decoupe`). Le champ `decoupe` d'un doc ([{item, quantite,
# fraction}]) prime quand il existe (carcasses et portions déjà en base, référencées par les
# recettes, PNJ, coffres). Sinon, au premier coup de lame, les docs portion / morceau sont
# construits ici, de façon DÉTERMINISTE (même `_id`, même contenu), écrits en base s'ils
# manquent — un doc existant n'est JAMAIS retouché — et le `decoupe` est posé sur la source.
# `dev/gen_carcasses_parties.py` n'est plus qu'un pré-calcul de ces mêmes fonctions.
#
# ⚠️ CONSERVATION DE LA MASSE. Les `fraction` somment à 1.0 et la dernière pièce reçoit le
# RELIQUAT : le total des pièces égale le poids de l'instance au centime près. Sans ce
# reliquat, découper créerait ou détruirait de la matière — et donc de la valeur.
#
# Logique pure (get_doc / save_doc injectés) ; seules les définitions de contenu créées à la
# volée sont écrites ici (comme `fabrication.assurer_variante`), l'endpoint persiste le reste.

import math

from models import character_stats
from utils.characters import item_ref_weight
from utils import expedition
from utils.espece_source import espece_source

SUFFIXE_MORCEAU = "_morceau"
TAG_MORCEAU = "morceau"
# Une portion se coupe en AU MOINS 2 morceaux, 3 dès qu'elle pèse la moitié de la taille cible
# (Auteur 12/12) ; au-delà, la taille cible (`CARCASSE_DECOUPE_POIDS_MIN`) dicte le nombre.
MORCEAUX_MIN = 2
MORCEAUX_MIN_LOURDE = 3

# ── Anatomie : ce que CHAQUE partie peut contenir ────────────────────────────────
# Filtre appliqué aux matières que l'espèce rend déjà. Une matière absente de TOUTES les
# parties d'un profil serait PERDUE à la découpe : `controler_profils` le refuse.
# ⚠️ Une matière peut figurer dans plusieurs parties (le cuir vient de partout) — sans effet
# de duplication : chaque portion n'en rend qu'au prorata de SON poids.
PARTIES: dict[str, dict] = {
	# Le poison (tag d'espèce `venin`) vient des glandes de la tête et du dard de la queue.
	"tete":   {"libelle": "Tête",  "icon": "💀", "genre": "f",
			   "matieres": ["crane", "yeux", "crocs", "cuir_brut", "os", "item:Poison_de_base"]},
	"corps":  {"libelle": "Corps", "icon": "🥩", "genre": "m",
			   "matieres": ["viande", "os", "sang", "graisse", "boyaux", "foie", "coeur",
							"cuir_brut", "poils", "crins", "plumes", "item:Sang_demon_seche"]},
	"patte":  {"libelle": "Patte", "icon": "🦴", "genre": "f",
			   "matieres": ["viande", "os", "tendons", "griffes", "cuir_brut", "poils"]},
	"bras":   {"libelle": "Bras",  "icon": "🦴", "genre": "m",
			   "matieres": ["viande", "os", "tendons", "griffes", "cuir_brut"]},
	"jambe":  {"libelle": "Jambe", "icon": "🦴", "genre": "f",
			   "matieres": ["viande", "os", "tendons", "griffes", "cuir_brut", "poils"]},
	"aile":   {"libelle": "Aile",  "icon": "🪶", "genre": "f",
			   "matieres": ["plumes", "cuir_brut", "os", "tendons"]},
	"queue":  {"libelle": "Queue", "icon": "🦴", "genre": "f",
			   "matieres": ["cuir_brut", "poils", "crins", "os", "tendons", "item:Poison_de_base"]},
}

# ── Profils anatomiques : (partie, quantité, fraction du poids total) ────────────
# ⚠️ Les fractions d'un profil somment à 1.0 (contrôlé). La fraction est celle de TOUTES les
# pièces de la partie réunies : `pattes ×4 à 0.28` = 7 % du poids par patte.
PROFILS: dict[str, list] = {
	"quadrupede":     [("tete", 1, 0.12), ("corps", 1, 0.52), ("patte", 4, 0.28),
					   ("queue", 1, 0.08)],
	"aile":           [("tete", 1, 0.10), ("corps", 1, 0.45), ("aile", 2, 0.20),
					   ("patte", 2, 0.14), ("queue", 1, 0.11)],
	"humanoide":      [("tete", 1, 0.08), ("corps", 1, 0.50), ("bras", 2, 0.12),
					   ("jambe", 2, 0.30)],
	"humanoide_aile": [("tete", 1, 0.08), ("corps", 1, 0.42), ("aile", 2, 0.16),
					   ("bras", 2, 0.11), ("jambe", 2, 0.23)],
	"arachnide":      [("tete", 1, 0.15), ("corps", 1, 0.45), ("patte", 8, 0.40)],
}

# Profil forcé pour les espèces que les tags décrivent mal. ⚠️ Les tags sont une taxonomie de
# COMBAT (`vol`, `predateur`, `legendaire`), pas d'anatomie : ils ne savent pas qu'une
# araignée a huit pattes ni qu'un homme-arbre n'a pas de queue.
PROFIL_PAR_ESPECE: dict[str, str] = {
	"araignee_geante": "arachnide",
	"homme_arbre":     "humanoide",
	# Oiseau coureur : ailes et deux pattes, mais pas le tag `vol`.
	"autruches":       "aile",
	# Bestiaire des légendes du monde (dev/gen_monstres_legendes.py, 17/11) : corps d'Anthrope ou
	# de bipède sans le tag `humanoide` (qui en ferait une bande de 3-6 armée).
	"teryel":          "humanoide",
	"wendigo":         "humanoide",
	"mapinguari":      "humanoide",
	"camazotz":        "humanoide_aile",
	"jorogumo":        "arachnide",
	# Passages scellés du portail d'Akureyri (dev/gen_portail_akureyri.py, 05/12) : géants sans kit.
	"hrimthurs":       "humanoide",
	"fils_de_muspell": "humanoide",
	# Enfant ailé : ni `vol` ni `humanoide` dans ses tags (sinon « Patte » et « Queue de Cupidon »).
	"cupidon":         "humanoide_aile",
	# Ange tombé, sans le tag `humanoide` (qui l'armerait d'un kit).
	"ange_dechu":      "humanoide_aile",
	# Diablotin debout, ailes de chauve-souris, sans queue (son illustration fait foi).
	"demon_servant":   "humanoide_aile",
}

# Tags d'espèce qui disent comment elle SE BAT (type d'IA, magie innée, flair) : aucun sens sur
# un morceau de carcasse (287 portions réécrites à chaque relance au dump du 15/11).
PREFIXES_TAGS_COMBAT = ("ia_", "magie_")
TAGS_COMBAT = {"insensible_furtivite"}


def tags_de_portion(tags_espece) -> set:
	"""Tags de l'espèce qu'une portion hérite : tout sauf les tags de comportement en combat."""
	return {t for t in (tags_espece or [])
			if t not in TAGS_COMBAT and not str(t).startswith(PREFIXES_TAGS_COMBAT)}


def poids_bornes(poids) -> tuple[float, float]:
	"""(min, max) d'un champ `poids` scalaire ou [min, max]."""
	if isinstance(poids, (list, tuple)) and poids:
		try:
			vals = [float(v) for v in poids]
		except (TypeError, ValueError):
			return 0.0, 0.0
		return min(vals), max(vals)
	try:
		v = float(poids or 0)
	except (TypeError, ValueError):
		v = 0.0
	return v, v


def _poids(pi: float, pa: float):
	return [pi, pa] if pa > pi else pi


def profil_de(espece: dict) -> str:
	"""Profil anatomique d'une espèce : override explicite, sinon dérivé des tags."""
	slug = (espece.get("_id") or "")[len("espece:"):]
	if slug in PROFIL_PAR_ESPECE:
		return PROFIL_PAR_ESPECE[slug]
	tags = set(espece.get("tags") or [])
	if "humanoide" in tags:
		return "humanoide_aile" if "vol" in tags else "humanoide"
	return "aile" if "vol" in tags else "quadrupede"


def de_ou_d(nom: str) -> str:
	"""« de Cerf » mais « d'Archange » — le libellé d'une portion se lit à voix haute."""
	return "d'" if nom and nom[0].lower() in "aeiouyàâäéèêëîïôöûüh" else "de "


def controler_profils() -> None:
	"""Lève ValueError si les fractions d'un profil ne somment pas à 1.0, ou si une matière
	connue n'est couverte par aucune partie (elle disparaîtrait à la découpe SANS SYMPTÔME)."""
	connues = {m for liste in character_stats.DEPECAGE_TAGS.values() for m in liste}
	for nom, parties in PROFILS.items():
		total = round(sum(f for (_p, _q, f) in parties), 6)
		if total != 1.0:
			raise ValueError(f"profil {nom} : les fractions somment a {total}, pas 1.0")
		couvertes = {m for (p, _q, _f) in parties for m in PARTIES[p]["matieres"]}
		perdues = sorted(connues - couvertes)
		if perdues:
			raise ValueError(f"profil {nom} : matieres perdues a la decoupe : {perdues}")


def _depecage_base(espece: dict) -> dict:
	"""Quantités de base du dépeçage de l'espèce, au poids de référence (facteur d'échelle 1)."""
	# Import paresseux : `utils.marche` est lourd, et seul le dépeçage en a besoin.
	from utils.marche import depecage_carcasse
	return dict(depecage_carcasse(espece, poids=character_stats.DEPECAGE_POIDS_REF))


def portions_de(espece: dict) -> list[dict]:
	"""[{partie, quantite, fraction, depecage}] pour une espèce — parties vides retirées et
	fractions RENORMALISÉES, pour que la masse reste conservée."""
	base = _depecage_base(espece)
	if not base:
		return []
	retenues = []
	for (partie, quantite, fraction) in PROFILS[profil_de(espece)]:
		matieres = [[m, q] for (m, q) in base.items() if m in PARTIES[partie]["matieres"]]
		if not matieres:
			continue
		retenues.append({"partie": partie, "quantite": quantite,
						 "fraction": fraction, "depecage": sorted(matieres)})
	if not retenues:
		return []
	total = sum(p["fraction"] for p in retenues)
	for p in retenues:
		p["fraction"] = round(p["fraction"] / total, 4)
	# Le reliquat d'arrondi va sur la plus grosse part (le corps, en pratique).
	plus_grosse = max(retenues, key=lambda p: p["fraction"])
	plus_grosse["fraction"] = round(
		plus_grosse["fraction"] + (1.0 - sum(p["fraction"] for p in retenues)), 4)
	return retenues


def decoupe_anatomique(carc: dict, espece: dict) -> tuple[list, list]:
	"""`(entrees decoupe, docs portion)` d'une carcasse entière ; `([], [])` si l'espèce ne se
	dépèce pas (esprit, construct). Déterministe : `item:<slug>_<partie>`."""
	portions = portions_de(espece or {})
	if not portions:
		return [], []
	slug = carc["_id"][len("item:"):]
	nom_esp = espece.get("nom") or slug
	liaison = de_ou_d(nom_esp)
	pmin, pmax = poids_bornes(carc.get("poids"))
	entrees, docs = [], []
	for p in portions:
		pid = f"item:{slug}_{p['partie']}"
		part = PARTIES[p["partie"]]
		unite = p["fraction"] / p["quantite"]
		pi = max(0.01, round(pmin * unite, 2))
		pa = max(pi, round(pmax * unite, 2))
		docs.append({
			"_id": pid,
			"type": "item",
			"nom": f"{part['libelle']} {liaison}{nom_esp}",
			"icon": part["icon"],
			"categorie": "composant",
			# ⚠️ `carcasse` et pas une sous-catégorie neuve : c'est elle qui fait acheter la
			# portion par la boucherie (`besoins_categorie`) ET qui aiguille
			# `_matieres_entrantes` vers le dépeçage.
			"sous_categorie": "carcasse",
			"rarete": carc.get("rarete", "commun"),
			"slots": [],
			"poids": _poids(pi, pa),
			"description": f"{part['libelle']} {liaison}{nom_esp}, "
						   f"débité{'e' if part['genre'] == 'f' else ''} sur place.",
			# Tags de l'ESPÈCE (une aile de dragon reste draconique) + un tag de partie.
			"tags": sorted(tags_de_portion(espece.get("tags")) | {"partie_" + p["partie"]}),
			"source_espece": espece["_id"],
			"portion_de": carc["_id"],
			"partie": p["partie"],
			"depecage": p["depecage"],
		})
		entrees.append({"item": pid, "quantite": p["quantite"], "fraction": p["fraction"]})
	return entrees, docs


def nb_morceaux(pmax: float) -> int:
	"""Nombre de morceaux d'une portion : `MORCEAUX_MIN` (2), `MORCEAUX_MIN_LOURDE` (3) dès que
	le poids max atteint la moitié de `CARCASSE_DECOUPE_POIDS_MIN`, et assez pour que chacun pèse
	STRICTEMENT moins que cette taille CIBLE à poids max (jamais une condition de découpe)."""
	cible = float(character_stats.CARCASSE_DECOUPE_POIDS_MIN)
	n = MORCEAUX_MIN
	if cible > 0 and pmax > 0:
		if pmax >= cible / 2:
			n = MORCEAUX_MIN_LOURDE
		n = max(n, int(math.floor(pmax / cible)) + 1)
		while round(pmax / n, 2) >= cible:
			n += 1
	return n


def morceau_doc(source: dict, n: int, depecage=None) -> dict:
	"""Doc morceau d'une portion (ou d'une carcasse sans anatomie) : poids / n, même dépeçage,
	tag `morceau` (terminal). `depecage` sert quand la source n'en porte pas."""
	pmin, pmax = poids_bornes(source.get("poids"))
	pi = max(0.01, round(pmin / n, 2))
	pa = max(pi, round(pmax / n, 2))
	nom_src = source.get("nom") or source["_id"][len("item:"):]
	nom = "Morceau de " + nom_src[:1].lower() + nom_src[1:]
	doc = {
		"_id": source["_id"] + SUFFIXE_MORCEAU,
		"type": "item",
		"nom": nom,
		"icon": "🥩",
		"categorie": source.get("categorie", "composant"),
		"sous_categorie": source.get("sous_categorie", "carcasse"),
		"rarete": source.get("rarete", "commun"),
		"slots": [],
		"poids": _poids(pi, pa),
		"description": f"{nom}, taillé pour être emporté.",
		"tags": sorted(tags_de_portion(source.get("tags")) | {TAG_MORCEAU}),
		"portion_de": source["_id"],
	}
	if source.get("source_espece"):
		doc["source_espece"] = source["source_espece"]
	if source.get("partie"):
		doc["partie"] = source["partie"]
	dep = source.get("depecage") or depecage
	if dep:
		doc["depecage"] = [list(e) for e in dep]
	return doc


def entrees_decoupe(item_doc) -> list:
	"""Entrées `decoupe` NORMALISÉES d'un doc → [{item, quantite, fraction}].

	Fail-soft entrée par entrée : une entrée sans `item`, de quantité nulle ou de fraction
	non strictement positive est écartée plutôt que de faire échouer toute la découpe."""
	out = []
	for e in ((item_doc or {}).get("decoupe") or []):
		if not isinstance(e, dict):
			continue
		cible = str(e.get("item") or "").strip()
		if not cible.startswith("item:"):
			continue
		try:
			# ⚠️ PAS de `or 1` : `0 or 1` vaut 1, un « zéro » explicite deviendrait une pièce.
			quantite = int(1 if e.get("quantite") is None else e["quantite"])
			fraction = float(e.get("fraction") or 0)
		except (TypeError, ValueError):
			continue
		if quantite <= 0 or fraction <= 0:
			continue
		out.append({"item": cible, "quantite": quantite, "fraction": fraction})
	return out


def est_morceau(item_doc) -> bool:
	return TAG_MORCEAU in ((item_doc or {}).get("tags") or [])


def item_est_decoupable(item_doc) -> bool:
	"""Débitable : un `decoupe` exploitable, OU une carcasse (sous-catégorie `carcasse`) qui
	n'est pas un morceau. Aucun test de poids (Auteur 12/12). Miroir client : `_estDecoupable`."""
	if not isinstance(item_doc, dict):
		return False
	if entrees_decoupe(item_doc):
		return True
	return item_doc.get("sous_categorie") == "carcasse" and not est_morceau(item_doc)


def _assurer_doc(doc: dict, source_id: str, get_doc_fn, save_doc_fn) -> None:
	"""Écrit `doc` s'il manque. Un doc déjà là n'est JAMAIS retouché ; un `_id` occupé par un
	doc qui n'est pas une pièce de `source_id` lève (un PUT l'écraserait, CLAUDE.md §11)."""
	existant = get_doc_fn(doc["_id"])
	if existant is None and save_doc_fn(dict(doc)) is not None:
		return
	if existant is None:
		existant = get_doc_fn(doc["_id"])   # écrit entre-temps par une découpe concurrente ?
	if (existant or {}).get("portion_de") != source_id:
		raise ValueError("%s existe déjà et n'est pas une pièce de %s" % (doc["_id"], source_id))


def assurer_decoupe(item_doc, get_doc_fn, save_doc_fn) -> dict | None:
	"""Doc découpable portant son `decoupe`, les pièces créées en base au besoin ; None si
	l'item ne se découpe pas.

	  · `decoupe` déjà là ⇒ rendu tel quel (rien n'est écrit) ;
	  · carcasse entière ⇒ portions anatomiques de son espèce (`espece_source`) ;
	  · portion, ou carcasse sans anatomie (esprit, construct, espèce inconnue) ⇒
		`nb_morceaux` morceaux identiques.
	Le `decoupe` posé sur la source est best-effort (déterministe : recalculé sinon).
	Lève ValueError si un `_id` de pièce est pris par un autre doc."""
	if not item_est_decoupable(item_doc):
		return None
	if entrees_decoupe(item_doc):
		return item_doc
	source_id = item_doc["_id"]
	entrees, neufs, base = [], [], None
	if not item_doc.get("portion_de"):
		esp_id = espece_source(source_id, get_doc_fn)
		espece = get_doc_fn(esp_id) if esp_id else None
		if espece:
			entrees, neufs = decoupe_anatomique(item_doc, espece)
			if not neufs:
				base = sorted([m, q] for m, q in _depecage_base(espece).items()) or None
	if not neufs:
		n = nb_morceaux(poids_bornes(item_doc.get("poids"))[1])
		m = morceau_doc(item_doc, n, base)
		entrees, neufs = [{"item": m["_id"], "quantite": n, "fraction": 1.0}], [m]
	for d in neufs:
		_assurer_doc(d, source_id, get_doc_fn, save_doc_fn)
	doc = dict(item_doc)
	doc["decoupe"] = entrees
	save_doc_fn(doc)
	return doc


def decouper_ref(source_ref, source_item_doc) -> list | None:
	"""Débite une réf → liste de réfs `{item, poids[, profil, chasse]}` (une par pièce), selon
	le `decoupe` du doc (cf. `assurer_decoupe`) ; None sans `decoupe` ou poids nul.

	Poids de chaque pièce = `fraction / quantite × poids de l'instance` ; la DERNIÈRE pièce
	emporte le reliquat (conservation de la masse)."""
	total = round(float(item_ref_weight(source_ref) or 0), 2)
	entrees = entrees_decoupe(source_item_doc)
	if not entrees or total <= 0:
		return None

	# Le GRADE du spécimen (`profil`, posé au butin) suit chaque portion : il fixe leur prix
	# (`xp_monstre.prix_depouille`), dont la somme retombe ainsi sur celui de la carcasse.
	profil = source_ref.get("profil") if isinstance(source_ref, dict) else None
	# La signature du chasseur (`utils/chasse_signee`) suit aussi chaque portion.
	chasse = source_ref.get("chasse") if isinstance(source_ref, dict) else None
	pieces = []
	for e in entrees:
		part = total * e["fraction"] / e["quantite"]
		for _ in range(e["quantite"]):
			piece = {"item": e["item"], "poids": round(part, 2)}
			if profil:
				piece["profil"] = profil
			if isinstance(chasse, dict):
				piece["chasse"] = dict(chasse)
			pieces.append(piece)
	if not pieces:
		return None
	# Reliquat sur la dernière pièce ; plancher 0.01 — une pièce de poids nul serait gratuite
	# ET invisible dans la fiche d'inventaire.
	ecart = round(total - sum(p["poids"] for p in pieces), 2)
	pieces[-1]["poids"] = max(0.01, round(pieces[-1]["poids"] + ecart, 2))
	return pieces


def a_arme_tranchante(character, get_doc_fn, compagnons=None) -> bool:
	"""True si un item du sac OU de l'équipement porte le tag d'arme tranchante.

	PARTAGÉ par l'expédition, comme la hache de `bois.a_outil_coupe` et par le même
	chokepoint (`expedition.porteur_avec_tag`) : il suffit qu'UN membre porte une lame.
	`compagnons` = `recrutement.groupe_effectif` (PAS de monture) ; `None` ne scanne que le
	personnage."""
	return expedition.porteur_avec_tag(
		get_doc_fn, [character, *(compagnons or [])], character_stats.CARCASSE_TRANCHANT_TAG)
