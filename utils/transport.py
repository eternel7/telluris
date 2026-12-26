# utils/transport.py
# Quêtes de transport de marchandise : un donneur X confie une cargaison à livrer à un
# magasin Y qui rachète ces biens, dans un délai RÉEL (QUETE_TRANSPORT_DUREE_SECONDES).
# Réussite → +1 relation avec X (+ XP + prime) ; échec (délai dépassé) ou abandon → −1
# relation avec X, la cargaison RESTE dans le sac (le joueur peut la revendre).
#
# DEUX SOURCES d'offre, aiguillées par `poser_transport_offert` :
# - GÉNÉRÉE — le donneur est un magasin (`est_magasin`) : destination, cargaison, délai et
#   XP sont TIRÉS AU HASARD (`generer_transport`), avec la probabilité QUETE_TRANSPORT_PROBA —
#   et seulement s'il a assez confiance (`confiance_suffisante` : relation ≥ QUETE_TRANSPORT_RELATION_MIN
#   ET marchandage non bloqué). Le refus est PARLÉ (`mefiance` → nœud de dialogue), jamais muet.
# - AUTHORÉE — le PNJ présent porte une course ÉCRITE dans `services.transport.offre`
#   (`generer_transport_authore`) : destination, cargaison et récompenses fixes, id stable.
#   N'IMPORTE QUEL PNJ peut ainsi donner une course — le donneur n'a pas à être un magasin
#   (ex. le réceptionniste de la guilde et sa mission d'initiation). Le DESTINATAIRE, lui,
#   reste un lieu marchand : c'est lui qui prend livraison (son tenancier a les nœuds `livre`).
#   Une course écrite peut demander un `retour` : le destinataire prend la marchandise mais ne
#   paie pas — la quête reste active (délai levé) jusqu'à ce que le joueur revienne RENDRE COMPTE
#   au donneur, qui solde alors tout (XP, prime, items — la carte d'aventurier de la guilde).
#   Ses `recompenses.items` sont des références d'INSTANCES : une entrée `lieu_parent: "auto"`
#   est résolue contre la cité du donneur (`items_recompense`) — la carte est un objet générique,
#   c'est l'exemplaire qui dit de quelle guilde on est membre.
#
# L'offre est tirée à l'ENTRÉE du lieu et persistée en champ transitoire
# `character["transport_offert"]` — même sémantique que `pnj_present` : un refresh ne
# re-tire pas, ressortir/rentrer re-tire.
#
# Toute l'interaction passe par le dialogue PNJ (utils/pnj.py) : les magasins n'ayant pas
# de champ `pnj`, `entree_marchand` fournit un tenancier GÉNÉRIQUE par catégorie
# (`pnj:marchand_<categorie>`), injecté dans la résolution de présence.
#
# Géographie : il n'y a aucune coordonnée monde sur les docs `lieu:*`, mais chaque doc
# `connection` boutique↔ville porte la position de la porte DANS la grille de la ville.
# `focalisation.charger_graphe` l'expose déjà → direction cardinale et « près du magasin
# Z » se calculent en comparant les portes dans la grille du parent commun.
#
# Logique pure (DB injectée : get_doc_fn / find_docs_fn / rand_fn / now), mute sans save —
# l'endpoint persiste. Pattern de utils/focalisation.py et utils/pnj.py.

import difflib
import random
import unicodedata
import uuid

from models import character_stats
from utils.characters import item_ref_id, poids_bounds, tirer_poids, lieu_label
from utils import capacites, enseignes_icones, focalisation, marche, quetes


# Sentinelle de `recompenses.items[].lieu_parent` dans une offre écrite : « le lieu parent du
# donneur » (cf. `items_recompense`) — la cité dont relève la guilde qui délivre l'objet.
LIEU_PARENT_AUTO = "auto"


# ---------------------------------------------------------------------------
# Magasins & tenancier générique
# ---------------------------------------------------------------------------

def est_magasin(lieu_doc: dict) -> bool:
	"""Le lieu est-il marchand ? Un lieu l'est de fait dès que sa catégorie a des recettes,
	donc des matières à racheter au joueur — c'est déjà le prédicat du bouton 🏷️ Achat-Vente."""
	return bool(marche.besoins_lieu(lieu_doc))


def tient_boutique(lieu_doc: dict) -> bool:
	"""Magasin AUX YEUX DU JOUEUR : `est_magasin`, plus le négociant (`marche.est_negociant`),
	qui n'a pas de recette mais tient boutique comme les autres. Sert à s'orienter (repère,
	demande de chemin par type) et à RECEVOIR une course (`magasins_candidats` : il achète
	tout, son tenancier a les nœuds de livraison). ⚠️ `est_magasin` reste le prédicat du
	DONNEUR : sans recette ni rayon produit, le négociant ne confie aucune course tirée."""
	return est_magasin(lieu_doc) or marche.est_negociant(lieu_doc)


def entree_marchand(lieu_doc: dict) -> dict | None:
	"""Entrée `pnj` implicite d'un lieu marchand : son tenancier générique de catégorie.
	Aucun doc `lieu:*` ne porte de `pnj` marchand — on le dérive de la catégorie. Présence
	certaine (une boutique a toujours quelqu'un derrière le comptoir : sans lui, aucune
	livraison ne serait possible). None si le lieu n'est pas un magasin."""
	if not est_magasin(lieu_doc):
		return None
	return {
		"character": "pnj:marchand_" + str((lieu_doc or {}).get("categorie")),
		"probabilite": 1.0,
	}


# ---------------------------------------------------------------------------
# Géographie : portes, direction cardinale, repère
# ---------------------------------------------------------------------------

# Octants, dans l'ordre des angles croissants à partir de l'est (y croît vers le BAS
# dans la grille → le nord est en dy négatif).
_OCTANTS = [
	(1, 0, "est"), (1, 1, "sud-est"), (0, 1, "sud"), (-1, 1, "sud-ouest"),
	(-1, 0, "ouest"), (-1, -1, "nord-ouest"), (0, -1, "nord"), (1, -1, "nord-est"),
]


def portes_du_parent(graphe: dict, parent_id: str) -> dict:
	"""{lieu_id: (x, y)} — la porte de chaque lieu enfant DANS la grille du parent.
	Extrait tel quel de `focalisation.charger_graphe` (les arêtes du parent portent la
	position côté parent)."""
	return {a["voisin"]: a["porte"] for a in (graphe or {}).get(parent_id, [])}


def porte_effective(graphe: dict, portes: dict, lieu_id: str, parent_id: str | None = None) -> tuple | None:
	"""Porte par laquelle ce lieu débouche sur la grille du parent. Un lieu IMBRIQUÉ n'a pas
	de porte à lui (le comptoir de la guilde ouvre sur la réception, qui ouvre sur la façade,
	qui seule ouvre sur la ville) : on remonte alors le graphe jusqu'au premier lieu qui, lui,
	en a une — c'est bien par là que le joueur sortira. None si aucun ancêtre n'en a.
	`parent_id` : la carte elle-même, jamais traversée (le bureau du maître de guilde ressort droit
	sur la ville : on y prendrait la porte du premier lieu venu)."""
	if lieu_id in (portes or {}):
		return portes[lieu_id]
	vus = {lieu_id, parent_id}
	file = [lieu_id]
	while file:
		courant = file.pop(0)
		for arete in (graphe or {}).get(courant, []):
			voisin = arete.get("voisin")
			if not voisin or voisin in vus:
				continue
			if voisin in (portes or {}):
				return portes[voisin]
			vus.add(voisin)
			file.append(voisin)
	return None


def direction_cardinale(depuis: tuple, vers: tuple) -> str | None:
	"""Direction cardinale (8 octants) de `depuis` vers `vers`, en coordonnées de grille
	(y croît vers le BAS → nord = dy < 0). None si les deux portes coïncident."""
	dx = int(vers[0]) - int(depuis[0])
	dy = int(vers[1]) - int(depuis[1])
	if dx == 0 and dy == 0:
		return None
	# Octant de plus grande projection : évite la trigonométrie et reste exact sur les axes.
	meilleur, meilleur_score = None, None
	norme = (dx * dx + dy * dy) ** 0.5
	for ox, oy, nom in _OCTANTS:
		on = (ox * ox + oy * oy) ** 0.5
		score = (dx * ox + dy * oy) / (norme * on)
		if meilleur_score is None or score > meilleur_score:
			meilleur, meilleur_score = nom, score
	return meilleur


def repere_proche(cible_id: str, portes: dict, get_doc_fn, exclure: set | None = None) -> str | None:
	"""Label du lieu dont la porte est la plus proche de celle de `cible_id` dans la grille
	du parent (« tout près de … »). `exclure` = lieux à ignorer (la cible, le donneur).
	None si la cible n'a pas de porte connue ou qu'il n'y a aucun voisin."""
	cible_porte = (portes or {}).get(cible_id)
	if not cible_porte:
		return None
	exclure = set(exclure or ()) | {cible_id}
	meilleur, meilleure_d = None, None
	for lieu_id, porte in portes.items():
		if lieu_id in exclure:
			continue
		doc = get_doc_fn(lieu_id) or {}
		if not tient_boutique(doc):
			continue
		d = (porte[0] - cible_porte[0]) ** 2 + (porte[1] - cible_porte[1]) ** 2
		if meilleure_d is None or d < meilleure_d:
			meilleur, meilleure_d = lieu_label(doc, lieu_id), d
	return meilleur


def indice_destination(giver_doc: dict, dest_id: str, find_docs_fn, get_doc_fn) -> dict:
	"""Indices donnés par le marchand quand on l'interroge sur la destination :
	{nom, direction, repere, meme_ville, ville_nom, distance}. `direction`/`repere` ne
	sont renseignés que si les deux magasins partagent la même ville (donc la même grille,
	seule échelle où une direction cardinale a un sens) ; sinon on nomme la ville et on
	donne la distance en nombre d'étapes."""
	dest_doc = get_doc_fn(dest_id) or {}
	nom = lieu_label(dest_doc, dest_id)
	parent_x = (giver_doc or {}).get("lieu_parent")
	parent_y = dest_doc.get("lieu_parent")
	graphe = focalisation.charger_graphe(find_docs_fn)
	etape = focalisation.prochaine_etape(graphe, (giver_doc or {}).get("_id"), dest_id)
	distance = (etape or {}).get("distance", 0)

	meme_ville = bool(parent_x) and parent_x == parent_y
	direction = repere = None
	ville_nom = None
	if meme_ville:
		portes = portes_du_parent(graphe, parent_x)
		# `porte_effective` et non `portes.get` : un donneur imbriqué (comptoir → réception →
		# façade) n'ouvre pas lui-même sur la ville, mais la direction se mesure depuis la
		# porte par laquelle on en sort.
		porte_x = porte_effective(graphe, portes, (giver_doc or {}).get("_id"), parent_x)
		porte_y = porte_effective(graphe, portes, dest_id, parent_x)
		if porte_x and porte_y:
			direction = direction_cardinale(porte_x, porte_y)
		repere = repere_proche(dest_id, portes, get_doc_fn, exclure={(giver_doc or {}).get("_id")})
	else:
		ville_doc = get_doc_fn(parent_y) if parent_y else None
		ville_nom = lieu_label(ville_doc) if ville_doc else None

	return {
		"nom": nom,
		"direction": direction,
		"repere": repere,
		"meme_ville": meme_ville,
		"ville_nom": ville_nom,
		"distance": distance,
	}


def groupe_direction(direction: str) -> str:
	"""Direction cardinale précédée de sa préposition : « à l'est », « à l'ouest » (élision
	devant une voyelle), « au nord », « au sud-est »… (`quetes._phrase_direction` fait de
	même, en capitale initiale)."""
	return f"à l'{direction}" if direction[0] in "eo" else f"au {direction}"


def texte_indice(indice: dict) -> str:
	"""Phrase d'orientation prête à insérer dans un dialogue ({direction} du gabarit)."""
	if indice.get("meme_ville"):
		bout = f"{groupe_direction(indice['direction'])} d'ici" if indice.get("direction") else "à deux pas d'ici"
		if indice.get("repere"):
			bout += f", tout près de {indice['repere']}"
		return bout
	if indice.get("ville_nom"):
		return f"à {indice['ville_nom']}, à {indice.get('distance', 0)} étapes de route"
	return "loin d'ici"


# ---------------------------------------------------------------------------
# Demander son chemin à un marchand (service PNJ `direction`)
# ---------------------------------------------------------------------------

# Borne du nom saisi : généreuse — un nom d'enseigne long ne doit jamais être tronqué. Le
# `maxlength` du champ de saisie (play_town_telluris) la recopie.
RECHERCHE_LIEU_MAX = 80
# Nombre de noms proposés quand la saisie n'est qu'approchante.
SUGGESTIONS_MAX = 3


def nettoyer_recherche_lieu(brut) -> str:
	"""Nom de lieu saisi par le joueur, assaini : caractères de contrôle retirés, blancs
	écrasés, borné à RECHERCHE_LIEU_MAX. Même traitement que `recrutement.nettoyer_nom_compagnie`
	— on BORNE au serveur, on n'échappe pas (le texte n'est rendu qu'en `textContent`)."""
	texte = "" if brut is None else str(brut)
	texte = "".join(" " if c in "\t\n\r\f\v" else c
					for c in texte if c.isprintable() or c in "\t\n\r\f\v")
	return " ".join(texte.split())[:RECHERCHE_LIEU_MAX]


_ARTICLES_TETE = ("les ", "le ", "la ", "l'")


def _sans_article(cle: str) -> str:
	"""Clé casefoldée privée de son article de tête : le joueur dit « Relais de l'Eure »
	pour l'enseigne « Le Relais de l'Eure »."""
	cle = cle.replace("’", "'")
	for art in _ARTICLES_TETE:
		if cle.startswith(art) and len(cle) > len(art):
			return cle[len(art):].lstrip()
	return cle


def chercher_lieu_nomme(nom: str, giver_doc: dict, find_docs_fn) -> dict:
	"""Cherche `nom` parmi les lieux du même `lieu_parent` que `giver_doc` — un marchand ne
	connaît que sa ville, seule échelle où `indice_destination` donne une direction.
	`giver_doc` lui-même est exclu. Renvoie {"exact": (id, nom)} (casse ignorée ; article de
	tête ignoré si un SEUL lieu correspond), {"suggestions": [nom, …]} (au plus
	SUGGESTIONS_MAX, les plus ressemblants d'abord), ou {} si rien n'approche."""
	if not nom:
		return {}
	return chercher_parmi(nom, lieux_nommes(giver_doc, find_docs_fn))


def lieux_nommes(giver_doc: dict, find_docs_fn) -> list:
	"""[(lieu_id, libellé)] des lieux de la ville de `giver_doc`, lui exclu. [] sans ville."""
	parent_id = (giver_doc or {}).get("lieu_parent")
	if not parent_id:
		return []
	giver_id = (giver_doc or {}).get("_id")
	return [(d["_id"], lieu_label(d, d["_id"]))
			for d in find_docs_fn({"type": "lieu", "lieu_parent": parent_id}) or []
			if d.get("_id") and d["_id"] != giver_id]


def chercher_parmi(nom: str, candidats: list) -> dict:
	"""Le cœur de `chercher_lieu_nomme` sur une liste `[(lieu_id, libellé)]` déjà établie —
	partagé avec le guide local, qui connaît plus large qu'une seule ville."""
	if not nom:
		return {}
	cle = nom.casefold()
	for lieu_id, label in candidats:
		if label.casefold() == cle:
			return {"exact": (lieu_id, label)}
	# Article de tête omis ou différent : exact seulement s'il est sans ambiguïté.
	nu = _sans_article(cle)
	sans_art = [(lieu_id, label) for lieu_id, label in candidats
				if _sans_article(label.casefold()) == nu]
	if len(sans_art) == 1:
		return {"exact": sans_art[0]}
	# Comparaison sans casse, puis on rend les libellés tels qu'écrits sur l'enseigne.
	par_cle = {}
	for _, label in candidats:
		par_cle.setdefault(label.casefold(), label)
	proches = difflib.get_close_matches(cle, list(par_cle), n=SUGGESTIONS_MAX)
	return {"suggestions": [par_cle[p] for p in proches]} if proches else {}


def article_minuscule(nom: str) -> str:
	"""Nom dit au fil d'une phrase : article de tête en minuscule (« la forteresse de
	l'Hekla », « l'Étal ») ; un nom sans article reste tel quel (« Reykjavík »)."""
	for art in ("Les ", "Le ", "La ", "L'", "L’"):
		if nom.startswith(art) and len(nom) > len(art):
			return art.lower() + nom[len(art):]
	return nom


def choix_suggestions(noms: list, noeud_id: str, choix_id: str) -> list:
	"""Une réplique cliquable du joueur par nom suggéré, au format des choix de
	`pnj.noeud_client`. `rejouer` = le choix de saisie qui a mené ici (`noeud_id`/`choix_id`)
	et le nom EXACT de l'enseigne : le client le renvoie tel quel, le serveur revalide ce
	choix et la recherche aboutit sur `trouve`. Aucun contenu à écrire dans les dialogues."""
	return [{
		"id": choix_id,
		"label": f"Oui, {article_minuscule(nom)}.",
		"action": False,
		"marque": None,
		"saisie": False,
		"rejouer": {"noeud": noeud_id, "saisie": nom},
	} for nom in noms]


# ---------------------------------------------------------------------------
# Demander son chemin PAR TYPE de lieu (même service `direction`)
# ---------------------------------------------------------------------------
# Le « type » d'un lieu est sa `categorie` (aucun libellé en base : l'identifiant fait foi,
# underscores lus comme des espaces — cf. routers/proprietes.categorie_label). Le PNJ
# connaît les types de TOUS les lieux de sa ville (`lieux_par_type` : magasins, négociant,
# mais aussi temples, auberges, guilde, portes), hors sa propre boutique. La réponse a la
# forme de la demande par nom (nœud `trouve`).

# Distance de Levenshtein maximale pour proposer « Vous cherchez … ? » sur une saisie qui
# n'est le nom d'aucun type connu (règle de l'Auteur : 3 au plus).
TYPE_LEVENSHTEIN_MAX = 3

_ARTICLES_TYPE = ("de la ", "les ", "le ", "la ", "un ", "une ", "des ", "du ", "l'", "d'")


def libelle_type(categorie) -> str:
	"""« atelier_de_cirier » → « atelier de cirier »."""
	return str(categorie or "").replace("_", " ").strip()


# Mots-outils ignorés DANS un type (« guilde d'aventuriers » = « guilde des aventuriers » =
# « guilde_aventurier ») ; le pluriel final d'un mot l'est aussi (`cle_type`).
_MOTS_OUTILS_TYPE = {"de", "des", "du", "d", "la", "le", "les", "l"}

# Capacités (`utils/capacites`) dont le TAG et le LIBELLÉ servent d'alias de type :
# « taverne » mène à l'auberge, « guilde » à la maison de guilde. Pas `sur_mesure` : « fabrication
# sur mesure » n'est pas un genre d'endroit que l'on demande dans la rue.
CAPACITES_ALIAS_TYPE = tuple(enseignes_icones.CAPACITE_METIER)

# Capacités dont TOUTES les catégories accordantes forment UN SEUL type de recherche : la maison
# de guilde est éclatée en quatre lieux (façade, réception, comptoir, bureau du maître), le joueur
# demande « la guilde ». Le type canonique est la catégorie de `enseignes_icones.CAPACITE_METIER`.
CAPACITES_TYPE_UNIQUE = ("guilde",)


def type_canonique(categorie) -> str:
	"""Type de recherche d'une catégorie : elle-même, sauf les catégories d'une capacité de
	`CAPACITES_TYPE_UNIQUE` (relues dans `capacites`), regroupées sous un seul type."""
	for cap_id in CAPACITES_TYPE_UNIQUE:
		if categorie in capacites.categories_de(capacites.PAR_ID.get(cap_id)):
			return enseignes_icones.CAPACITE_METIER[cap_id]
	return categorie


def _categories_du_type(type_id) -> list:
	"""Les catégories regroupées sous `type_id` (lui-même compris)."""
	for cap_id in CAPACITES_TYPE_UNIQUE:
		if enseignes_icones.CAPACITE_METIER.get(cap_id) == type_id:
			return capacites.categories_de(capacites.PAR_ID.get(cap_id)) or [type_id]
	return [type_id]


def libelle_type_joueur(type_id) -> str:
	"""Nom d'un type tel qu'un passant le dit, SANS article : celui du marqueur de carte
	(`enseignes_icones.METIERS` — « fletcher » → « archerie », « guilde_aventurier » → « guilde
	des aventuriers »), sinon la catégorie en clair."""
	metier = enseignes_icones.METIERS.get(type_id)
	if not metier:
		return libelle_type(type_id)
	texte = metier[2]
	for art in ("une ", "un ", "des ", "la ", "le ", "les ", "l'"):
		if texte.startswith(art):
			return texte[len(art):]
	return texte


def alias_type(type_id) -> set:
	"""Clés (`cle_type`) sous lesquelles on reconnaît un type : chacune de ses catégories en
	clair et par son métier, plus le tag et le libellé des capacités qu'elles accordent
	(`CAPACITES_ALIAS_TYPE`)."""
	textes = {libelle_type_joueur(type_id)}
	for cat in _categories_du_type(type_id):
		textes.add(libelle_type(cat))
		textes.add(libelle_type_joueur(cat))
		caps = capacites.capacites_de({"categorie": cat})
		for cap_id in CAPACITES_ALIAS_TYPE:
			if caps.get(cap_id):
				textes.add(capacites.PAR_ID[cap_id]["tag"])
				textes.add(capacites.PAR_ID[cap_id]["label"])
	return {k for k in (cle_type(t) for t in textes) if k}


def cle_type(texte) -> str:
	"""Clé de comparaison d'un type : casse et accents ignorés, underscores = espaces, blancs
	écrasés, article de tête retiré (« une Boulangerie » = « boulangerie »)."""
	t = unicodedata.normalize("NFD", str(texte or "").casefold().replace("’", "'").replace("_", " "))
	t = " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())
	for art in _ARTICLES_TYPE:
		if t.startswith(art) and len(t) > len(art):
			t = t[len(art):]
			break
	# « laboratoire d'alchimie » = « laboratoire_d_alchimie » ; « guilde d'aventuriers » =
	# « guilde des aventuriers » = « guilde_aventurier » : mots-outils et pluriel ignorés.
	mots = [m for m in t.replace("'", " ").split() if m not in _MOTS_OUTILS_TYPE]
	return " ".join(m[:-1] if len(m) > 3 and m.endswith("s") else m for m in mots)


def levenshtein(a: str, b: str) -> int:
	"""Distance d'édition (insertion, suppression, substitution) entre deux chaînes."""
	if len(a) < len(b):
		a, b = b, a
	precedente = list(range(len(b) + 1))
	for i, ca in enumerate(a, 1):
		courante = [i]
		for j, cb in enumerate(b, 1):
			courante.append(min(precedente[j] + 1, courante[j - 1] + 1,
								precedente[j - 1] + (ca != cb)))
		precedente = courante
	return precedente[-1]


def magasins_par_type(giver_doc: dict, find_docs_fn, est_magasin_fn=None) -> dict:
	"""{type: [(lieu_id, libellé), …]} — les magasins de la ville de `giver_doc`, lui
	exclu, groupés par type (`type_canonique` de leur catégorie). {} sans ville."""
	est_magasin_fn = est_magasin_fn or tient_boutique
	parent_id = (giver_doc or {}).get("lieu_parent")
	if not parent_id:
		return {}
	giver_id = (giver_doc or {}).get("_id")
	par_type = {}
	for d in find_docs_fn({"type": "lieu", "lieu_parent": parent_id}) or []:
		if not d.get("_id") or d["_id"] == giver_id or not d.get("categorie") or not est_magasin_fn(d):
			continue
		par_type.setdefault(type_canonique(d["categorie"]), []).append((d["_id"], lieu_label(d, d["_id"])))
	return par_type


def lieux_par_type(giver_doc: dict, find_docs_fn) -> dict:
	"""{categorie: [(lieu_id, libellé), …]} — TOUS les lieux de la ville de `giver_doc` (lui
	exclu), groupés par type : temple, auberge, guilde, porte de rempart… et pas seulement les
	magasins. C'est le vivier du service `direction` (Auteur, 05/11) ; un marchand indique
	tout lieu de sa ville, comme la recherche par nom (`chercher_lieu_nomme`)."""
	return magasins_par_type(giver_doc, find_docs_fn, lambda _d: True)


def chercher_type(nom: str, categories) -> dict:
	"""La saisie désigne-t-elle un type connu (l'un de ses `alias_type`) ? {"exact": type} ;
	sinon le type le plus proche à TYPE_LEVENSHTEIN_MAX au plus → {"proche": categorie} (ex æquo : ordre
	alphabétique, pour un résultat stable) ; sinon {}."""
	cle = cle_type(nom)
	if not cle:
		return {}
	cles = {c: alias_type(c) for c in sorted(categories or ())}
	for cat, alias in cles.items():
		if cle in alias:
			return {"exact": cat}
	meilleur, meilleure_d = None, None
	for cat, alias in cles.items():
		d = min(levenshtein(cle, k) for k in alias)
		if d <= TYPE_LEVENSHTEIN_MAX and (meilleure_d is None or d < meilleure_d):
			meilleur, meilleure_d = cat, d
	return {"proche": meilleur} if meilleur else {}


def plus_proche(giver_doc: dict, candidats: list, find_docs_fn) -> tuple:
	"""Le (lieu_id, libellé) de `candidats` (même ville que le donneur) dont la porte est la
	plus proche de celle du donneur. Une porte inconnue passe en dernier ; ex æquo
	départagés par le libellé (résultat stable)."""
	graphe = focalisation.charger_graphe(find_docs_fn)
	parent = (giver_doc or {}).get("lieu_parent")
	portes = portes_du_parent(graphe, parent)
	porte_x = porte_effective(graphe, portes, (giver_doc or {}).get("_id"), parent)

	# À porte égale, le lieu qui DONNE sur la ville passe devant ceux qu'il abrite : demander
	# « la guilde » mène à sa façade, pas à son comptoir (même porte effective).
	def eloignement(c):
		porte = porte_effective(graphe, portes, c[0], parent)
		imbrique = 0 if c[0] in portes else 1
		if not (porte and porte_x):
			return (1, 0, imbrique, c[1])
		return (0, (porte[0] - porte_x[0]) ** 2 + (porte[1] - porte_x[1]) ** 2, imbrique, c[1])

	return min(candidats, key=eloignement)


def choix_confirmation_type(categorie: str, noeud_id: str, choix_id: str) -> list:
	"""La réplique « Oui » du nœud `type_propose` : comme `choix_suggestions`, elle rejoue le
	choix de saisie d'origine, avec le libellé EXACT du type — la recherche aboutit alors sur
	`trouve`. Le « Non » est un choix ordinaire du contenu (→ `type_inconnu`)."""
	return [{
		"id": choix_id,
		"label": "Oui, c'est cela.",
		"action": False,
		"marque": None,
		"saisie": False,
		"rejouer": {"noeud": noeud_id, "saisie": libelle_type_joueur(categorie)},
	}]


def aide_saisie_direction(giver_doc: dict, find_docs_fn) -> list:
	"""Aide à la saisie du service `direction` (`<datalist>` du champ) : les types de lieux de
	la ville (`libelle_type_joueur`), puis les noms des lieux — exactement ce que
	`_resoudre_direction` sait trouver. Triée, dédoublonnée, sans casse ni accent distincts."""
	types = sorted({libelle_type_joueur(t) for t in lieux_par_type(giver_doc, find_docs_fn)},
				   key=cle_type)
	noms = sorted({label for _, label in lieux_nommes(giver_doc, find_docs_fn)}, key=str.casefold)
	return types + [n for n in noms if n not in types]


# ── Un lieu HORS de la ville (service `direction`, saisie NON assistée) ──────────
# Aucun `<datalist>` ni suggestion : le joueur doit connaître le nom. Trouvé seulement sur
# nom EXACT (`cle_type` : casse, accents, article ignorés) ou sur l'id du lieu sans son
# préfixe (« lutecia »). Le marchand ne donne pas de direction cardinale à cette échelle :
# la porte à prendre pour quitter la ville, le nombre d'étapes et la région.

CHAMPS_LIEU_LOINTAIN = ["_id", "label", "nom", "lieu_parent", "categorie"]
# Jamais une destination qu'on indique : une carte de combat n'est qu'une arène.
CATEGORIES_NON_INDIQUEES = ("battle_map",)


def _ancetres(lieu_id: str, index: dict) -> list:
	"""Le lieu puis ses ancêtres présents dans l'index (borné contre un cycle de données)."""
	sortie, vus = [], set()
	while lieu_id and lieu_id not in vus and lieu_id in index:
		vus.add(lieu_id)
		sortie.append(index[lieu_id])
		lieu_id = index[lieu_id].get("lieu_parent")
	return sortie


def _cite_id(lieu_id: str, index: dict) -> str | None:
	return next((d["_id"] for d in _ancetres(lieu_id, index) if d.get("categorie") == "ville"), None)


def index_lieux_lointains(find_docs_fn) -> dict:
	"""{lieu_id: doc réduit} — les docs `lieu:*` complets portent leurs grilles."""
	docs = find_docs_fn({"type": "lieu"}, fields=CHAMPS_LIEU_LOINTAIN) or []
	return {d["_id"]: d for d in docs if d.get("_id")}


def chercher_lieu_lointain(nom: str, giver_doc: dict, index: dict, graphe: dict) -> tuple | None:
	"""(lieu_id, libellé) du lieu HORS de la ville du donneur nommé EXACTEMENT `nom`, sinon
	None. Hors de la ville = d'une autre cité (ancêtre `ville`) ; donneur sans cité : hors de
	son `lieu_parent` (le vivier de `lieux_nommes`). Plusieurs homonymes : le plus proche
	par le graphe, injoignable en dernier, puis l'ordre d'id (réponse stable)."""
	cle = cle_type(nom)
	if not cle:
		return None
	giver_id = (giver_doc or {}).get("_id")
	cite = _cite_id(giver_id, index)
	parent = (giver_doc or {}).get("lieu_parent")
	exacts = []
	for lid, d in index.items():
		if lid == giver_id or d.get("categorie") in CATEGORIES_NON_INDIQUEES:
			continue
		if (_cite_id(lid, index) == cite) if cite else (d.get("lieu_parent") == parent):
			continue
		if cle in (cle_type(lieu_label(d, lid)), cle_type(lid.split(":", 1)[-1])):
			exacts.append(lid)
	if not exacts:
		return None
	distances = focalisation.distances_depuis(graphe, giver_id)
	lid = min(exacts, key=lambda i: (i not in distances, distances.get(i, 0), i))
	return lid, lieu_label(index[lid], lid)


def _mots_proches(mot: str, cible: str) -> bool:
	"""Un mot saisi désigne-t-il ce mot du nom ? Égal, ou à une faute de frappe près dès 4
	lettres (deux dès 8) : « hecla » = « hekla », « ekla » = « hekla »."""
	if mot == cible:
		return True
	if len(mot) < 4:
		return False
	return levenshtein(mot, cible) <= (2 if len(mot) >= 8 else 1)


def approcher_lieu_lointain(nom: str, giver_doc: dict, index: dict, graphe: dict) -> list:
	"""Libellés (au plus SUGGESTIONS_MAX) des lieux HORS de la ville que `nom` désigne sans les
	nommer exactement — « Vous ne voulez pas plutôt dire … ? ». Vivier de
	`chercher_lieu_lointain`. Un lieu approche si CHAQUE mot saisi est un mot de son nom (ou de
	son id), à une faute de frappe près (`_mots_proches`) — jamais sur le nom entier : « Hekla »
	n'est pas « Petra ». Seul le lieu le plus HAUT est proposé : « Hekla » donne la
	forteresse, pas ses cellules ni sa cour. Mots exacts d'abord, puis le plus proche par le
	graphe (injoignable en dernier), puis le libellé."""
	cle = cle_type(nom)
	if len(cle) < 3:
		return []
	mots = cle.split()
	giver_id = (giver_doc or {}).get("_id")
	cite = _cite_id(giver_id, index)
	parent = (giver_doc or {}).get("lieu_parent")
	scores = {}
	for lid, d in index.items():
		if lid == giver_id or d.get("categorie") in CATEGORIES_NON_INDIQUEES:
			continue
		if (_cite_id(lid, index) == cite) if cite else (d.get("lieu_parent") == parent):
			continue
		meilleur = None
		for cle_lieu in (cle_type(lieu_label(d, lid)), cle_type(lid.split(":", 1)[-1])):
			mots_lieu = cle_lieu.split()
			if all(m in mots_lieu for m in mots):
				score = 0
			elif all(any(_mots_proches(m, c) for c in mots_lieu) for m in mots):
				score = 1
			else:
				continue
			meilleur = score if meilleur is None else min(meilleur, score)
		if meilleur is not None:
			scores[lid] = meilleur
	# Le plus haut seulement : un lieu dont un ancêtre approche aussi s'efface derrière lui.
	hauts = [lid for lid in scores
			 if not any(a["_id"] in scores for a in _ancetres(lid, index)[1:])]
	distances = focalisation.distances_depuis(graphe, giver_id)
	hauts.sort(key=lambda i: (scores[i], i not in distances, distances.get(i, 0),
							  lieu_label(index[i], i).casefold()))
	noms = []
	for lid in hauts:
		label = lieu_label(index[lid], lid)
		if label not in noms:
			noms.append(label)
	return noms[:SUGGESTIONS_MAX]


# Distance dite par le marchand, selon le nombre de liens du plus court chemin (pièces et
# rues comprises : un chiffre n'aurait pas de sens pour le joueur). Au-delà du dernier
# palier : `DISTANCE_AU_DELA`.
DISTANCE_PALIERS = [(3, "pas très loin d'ici"), (6, "loin d'ici")]
DISTANCE_AU_DELA = "très loin d'ici"


def distance_qualitative(etapes: int) -> str:
	for plafond, texte in DISTANCE_PALIERS:
		if etapes <= plafond:
			return texte
	return DISTANCE_AU_DELA


def _de(nom: str) -> str:
	"""« de Reykjavík », « d'Auxerre » (élision devant voyelle ou h)."""
	initiale = unicodedata.normalize("NFD", nom[:1].casefold())[:1]
	return f"d'{nom}" if initiale in "aeiouyh" else f"de {nom}"


def _le(direction: str) -> str:
	"""« l'est », « le nord-ouest »."""
	return f"l'{direction}" if direction[0] in "eo" else f"le {direction}"


def vers_direction(direction: str) -> str:
	"""« vers l'est », « vers le nord-ouest »."""
	return f"vers {_le(direction)}"


def _pays_id(lieu_id: str, index: dict) -> str | None:
	return next((d["_id"] for d in _ancetres(lieu_id, index) if d.get("categorie") == "pays"), None)


def _porte_arete(graphe: dict, de: str, vers: str, link_id: str | None = None) -> tuple | None:
	"""Case, dans la grille de `de`, du lien qui mène à `vers` (ce lien-là si `link_id`)."""
	return next((a["porte"] for a in (graphe or {}).get(de, [])
				 if a.get("voisin") == vers and (link_id is None or a.get("link_id") == link_id)), None)


def _d2(a: tuple, b: tuple) -> int:
	return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _sortie_de_cite(graphe: dict, cite: str, depuis: tuple | None, trajet: list, j: int) -> str | None:
	"""Lien par lequel quitter la cité (`trajet[j]`) vers `trajet[j + 1]` quand il y en a
	plusieurs (Reykjavík a trois sorties sur l'Islande) : celui qui débouche, sur la carte
	suivante, au plus près de la case d'où l'on repart vers la destination ; puis le plus
	proche de la porte du donneur."""
	suivant = trajet[j + 1]
	aretes = [a for a in (graphe or {}).get(cite, []) if a.get("voisin") == suivant]
	if not aretes:
		return None
	repart = _porte_arete(graphe, suivant, trajet[j + 2]) if j + 2 < len(trajet) else None

	def cle(a):
		arrivee = _porte_arete(graphe, suivant, cite, a.get("link_id"))
		return (_d2(arrivee, repart) if (arrivee and repart) else 0,
				_d2(a["porte"], depuis) if depuis else 0, str(a.get("link_id")))
	return min(aretes, key=cle).get("link_id")


def texte_lointain(giver_doc: dict, dest_id: str, index: dict, graphe: dict) -> str:
	"""Phrase d'orientation ({direction}) vers un lieu hors de la ville : « pas très loin
	d'ici, à l'est de Reykjavík : sortez de la ville par le sud-ouest, puis tirez vers l'est ».
	- distance : `distance_qualitative` du plus court chemin ;
	- région (« du côté de … », cité de la destination sinon son pays) : seulement si la
	  destination n'est pas dans le pays du donneur ;
	- cap : sur la PREMIÈRE carte ouverte traversée après la cité (un pays de préférence), de
	  la case par laquelle on y entre à celle par laquelle on en sort vers la destination ;
	- sortie : dans la grille de la cité, de la porte du donneur à la case par laquelle le
	  chemin quitte la cité (« prenez la porte … » si c'est une porte, enfant de la cité).
	Sans cité, ni sortie ni nom de cité (« à l'est d'ici »)."""
	giver_id = (giver_doc or {}).get("_id")
	region = ""
	pays_dest = _pays_id(dest_id, index)
	if pays_dest != _pays_id(giver_id, index):
		ville = next((d for d in _ancetres(dest_id, index)[1:] if d.get("categorie") == "ville"), None)
		pays = index.get(pays_dest) if pays_dest else None
		# « au pays de » : aucun article à choisir (« en Islande », « au Danemark »).
		if ville:
			region = f", du côté {_de(lieu_label(ville, ville['_id']))}"
		elif pays:
			region = f", au pays {_de(lieu_label(pays, pays['_id']))}"
	trajet = focalisation.chemin(graphe, giver_id, dest_id)
	if not trajet:
		return f"loin d'ici{region}, mais je ne saurais pas vous dire par où passer"
	texte = f"{distance_qualitative(len(trajet) - 1)}{region}"

	cite = _cite_id(giver_id, index)
	dans_cite = lambda i: i == cite or (index.get(i) or {}).get("lieu_parent") == cite
	# Dernier lieu du chemin encore dans la cité (la cité elle-même ou l'un de ses enfants).
	j = max((k for k, i in enumerate(trajet) if cite and dans_cite(i)), default=None)
	sortie = lien_sortie = None
	if cite and j is not None and j + 1 < len(trajet):
		portes = portes_du_parent(graphe, cite)
		depuis = porte_effective(graphe, portes, giver_id, cite)
		est_porte = trajet[j] != cite
		if est_porte:
			case = portes.get(trajet[j])
		else:
			lien_sortie = _sortie_de_cite(graphe, cite, depuis, trajet, j)
			case = _porte_arete(graphe, cite, trajet[j + 1], lien_sortie)
		cap_sortie = direction_cardinale(depuis, case) if (depuis and case) else None
		if est_porte:
			sortie = f"prenez la porte {groupe_direction(cap_sortie)} d'ici" if cap_sortie \
				else "prenez la porte toute proche"
		elif cap_sortie:
			sortie = f"sortez de la ville par {_le(cap_sortie)}"

	# Cap sur la première carte traversée hors de la cité (un pays de préférence).
	debut = (j + 1) if j is not None else 1
	cartes = [k for k in range(max(debut, 1), len(trajet) - 1)]
	cartes.sort(key=lambda k: (0 if (index.get(trajet[k]) or {}).get("categorie") == "pays" else 1, k))
	cap = None
	for k in cartes:
		# Entrée sur cette carte par le lien de sortie retenu, s'il y débouche.
		entree = _porte_arete(graphe, trajet[k], trajet[k - 1], lien_sortie if k == j + 1 else None) \
			or _porte_arete(graphe, trajet[k], trajet[k - 1])
		vers = _porte_arete(graphe, trajet[k], trajet[k + 1])
		cap = direction_cardinale(entree, vers) if (entree and vers) else None
		if cap:
			break
	if cap:
		origine = _de(lieu_label(index[cite], cite)) if cite in index else "d'ici"
		texte += f", {groupe_direction(cap)} {origine}"
	if sortie:
		texte += f" : {sortie}" + (f", puis tirez {vers_direction(cap)}" if cap else "")
	return texte


# ---------------------------------------------------------------------------
# Génération de l'offre
# ---------------------------------------------------------------------------

def magasins_candidats(giver_doc: dict, find_docs_fn) -> list:
	"""Magasins livrables depuis X : d'abord ceux de sa ville (le cas nominal — tout le
	réseau de boutiques vit dans une ville), puis, à défaut, tous les magasins du monde."""
	giver_id = (giver_doc or {}).get("_id")
	parent = (giver_doc or {}).get("lieu_parent")
	pools = []
	if parent:
		pools.append(find_docs_fn({"type": "lieu", "lieu_parent": parent}) or [])
	pools.append(find_docs_fn({"type": "lieu"}) or [])
	for pool in pools:
		candidats = [d for d in pool if d.get("_id") != giver_id and tient_boutique(d)]
		if candidats:
			return candidats
	return []


def items_fournis(giver_doc: dict) -> list:
	"""Item_ids que le magasin X peut sortir de ses réserves : ce qu'il a en rayon
	(`stock_vente`) plus ce que ses recettes produisent."""
	out = []
	for ligne in (giver_doc or {}).get("stock_vente") or []:
		iid = ligne.get("item_id")
		if iid and iid not in out:
			out.append(iid)
	for iid in sorted(marche.produits_lieu(giver_doc)):
		if iid not in out:
			out.append(iid)
	return out


def items_livrables(giver_doc: dict, dest_doc: dict, get_doc_fn) -> list:
	"""Docs des items que X peut fournir ET que Y rachète — la contrainte « pouvant être
	vendu à un magasin Y »."""
	out = []
	for iid in items_fournis(giver_doc):
		doc = get_doc_fn(iid)
		if doc and marche.lieu_buys(dest_doc, doc):
			out.append(doc)
	return out


def choisir_cargaison(items: list, rand_fn=random.random, facteur: float = 1.0) -> list:
	"""Empile des instances tirées au hasard parmi `items` (docs) tant que ni le poids
	cumulé (QUETE_TRANSPORT_POIDS_MAX) ni le nombre d'objets (QUETE_TRANSPORT_NB_MAX) ne
	seraient franchis : on s'arrête AVANT l'instance qui dépasserait l'une des deux bornes
	et on garde l'état précédent. Renvoie des références `{item, poids}` (liste vide si
	même un objet seul est trop lourd → pas d'offre). `facteur` élargit les deux bornes (renom)."""
	if not items:
		return []
	poids_max = float(character_stats.QUETE_TRANSPORT_POIDS_MAX) * facteur
	nb_max = int(round(int(character_stats.QUETE_TRANSPORT_NB_MAX) * facteur))
	cargaison: list = []
	total = 0.0
	while len(cargaison) < nb_max:
		doc = items[min(int(rand_fn() * len(items)), len(items) - 1)]
		pmin, pmax = poids_bounds(doc)
		poids = round(pmin + (pmax - pmin) * rand_fn(), 2)
		if total + poids > poids_max:
			break
		cargaison.append({"item": doc.get("_id") or doc.get("item"), "poids": poids})
		total += poids
	return cargaison


def _xp_transport(indice: dict) -> int:
	"""XP de la course : la base pour une livraison dans la même ville, multipliée par la
	distance quand il faut prendre la route."""
	base = int(character_stats.QUETE_TRANSPORT_XP)
	if indice.get("meme_ville"):
		return base
	return max(base, base * (1 + int(indice.get("distance", 0) or 0)))


def poids_cargaison(cargaison: list) -> float:
	return round(sum(float(r.get("poids", 0) or 0) for r in cargaison or []), 2)


def confiance_suffisante(character: dict, lieu_doc: dict, get_doc_fn,
						 now: int | None = None, find_docs_fn=None) -> bool:
	"""Le tenancier a-t-il assez confiance pour remettre sa marchandise ? DEUX refus, une seule
	porte fermée :
	- **relation < QUETE_TRANSPORT_RELATION_MIN** (50 = la relation neutre ; 0 = garde-fou
	  désactivé) — on ne confie pas un colis à quelqu'un qu'on voit d'un mauvais œil ;
	- **marchandage bloqué** (`marche.marchandage_bloque` : crit d'échec récent) — celui qui vient
	  de se fâcher avec le joueur ne lui confierait pas davantage sa marchandise qu'un prix. Ce
	  blocage est une brouille datée, indépendante de la cote : il vaut même à relation ≥ seuil, et
	  même si le garde-fou de relation est désactivé (sa durée a sa propre world-var,
	  MARCHANDAGE_BLOCAGE_SECONDES).

	Ne vaut que pour les courses GÉNÉRÉES : une course ÉCRITE est confiée par son scénario."""
	relation = marche.get_relation(character, lieu_doc, get_doc_fn)
	now = int(quetes.now_epoch() if now is None else now)
	if marche.marchandage_bloque(relation, now):
		return False
	seuil = int(character_stats.QUETE_TRANSPORT_RELATION_MIN)
	if seuil <= 0:
		return True
	from utils import renom    # le renom de la cité appuie la cote (utils/renom.py)
	return renom.confiance_avec_renom(marche.relation_value(relation), seuil, character, lieu_doc,
									  get_doc_fn, find_docs_fn)


def mefiance(character: dict, lieu_doc: dict, pnj_doc: dict | None, get_doc_fn,
			 now: int | None = None) -> bool:
	"""Le tenancier refuse-t-il de confier une course, faute de confiance ? C'est le pendant
	PARLANT de `confiance_suffisante` : sans lui, le refus serait muet (le choix « une course
	pour moi ? » disparaîtrait, indiscernable d'un simple tirage négatif) et la sanction de
	réputation — comme la brouille d'un marchandage raté — n'existerait pas en jeu.

	Vrai pour un MAGASIN seul (les courses générées) : une course ÉCRITE est confiée par son
	scénario, pas par la cote du joueur. Faux tant qu'une course est en cours — le refus ne
	parle que de confiance, jamais de « pas de course aujourd'hui »."""
	if not est_magasin(lieu_doc) or offre_spec(pnj_doc):
		return False
	if offre_courante(character, lieu_doc) or transports_actifs(character):
		return False
	return not confiance_suffisante(character, lieu_doc, get_doc_fn, now)


def generer_transport(giver_doc: dict, find_docs_fn, get_doc_fn,
					  rand_fn=random.random, facteur: float = 1.0) -> dict | None:
	"""Construit une offre de transport depuis le magasin X (non persistée, pas encore
	acceptée). None si aucun magasin destinataire ne rachète ce que X peut fournir, ou si
	la cargaison tirée est vide (objet unique trop lourd). `facteur` (renom de cité) élargit la
	cargaison ET sa prime."""
	candidats = magasins_candidats(giver_doc, find_docs_fn)
	rand_fn_ = rand_fn
	# On essaie les destinations dans un ordre aléatoire jusqu'à en trouver une qui rachète.
	ordre = sorted(candidats, key=lambda _d: rand_fn_())
	for dest_doc in ordre:
		items = items_livrables(giver_doc, dest_doc, get_doc_fn)
		if not items:
			continue
		cargaison = choisir_cargaison(items, rand_fn, facteur)
		if not cargaison:
			continue
		dest_id = dest_doc.get("_id")
		indice = indice_destination(giver_doc, dest_id, find_docs_fn, get_doc_fn)
		xp = _xp_transport(indice)
		cuivre = max(0, round(xp * float(character_stats.QUETE_CUIVRE_PAR_XP) * facteur))
		nb = len(cargaison)
		giver_nom = (giver_doc or {}).get("label") or (giver_doc or {}).get("nom") or "Le marchand"
		return {
			"id": "quete:transport_" + uuid.uuid4().hex[:12],
			"type_quete": "transport",
			"titre": f"Livraison : {indice['nom']}",
			# Les enseignes portent déjà leur article (« Le Saloir ») : on les introduit par un
			# deux-points plutôt que par une préposition, qui donnerait « à porter à Le Saloir ».
			"description": (
				f"{giver_nom} vous confie {nb} colis "
				f"({poids_cargaison(cargaison)} kg). Destination : {indice['nom']}, "
				f"{texte_indice(indice)}."
			),
			"rang": "F",
			"giver": (giver_doc or {}).get("_id"),
			"objectif": {"type": "transport", "cible": dest_id, "quantite": 1},
			"cargaison": cargaison,
			"duree": int(character_stats.QUETE_TRANSPORT_DUREE_SECONDES),
			"recompenses": {"xp": xp, "cuivre": cuivre, "items": []},
			"progress": 0,
		}
	return None


# ---------------------------------------------------------------------------
# Offre AUTHORÉE portée par un PNJ (services.transport.offre)
# ---------------------------------------------------------------------------

def offre_spec(pnj_doc: dict) -> dict | None:
	"""La course ÉCRITE que ce PNJ confie, ou None (cas des marchands : leur course est
	tirée au hasard). Miroir de `services.soin` / `services.don` (utils/pnj.py) :
	`services.transport.offre` = {id, destination, cargaison:[{item, quantite, poids?}],
	duree?, proba?, unique?, titre?, description?, recompenses?{xp, cuivre}}."""
	service = (((pnj_doc or {}).get("services") or {}).get("transport") or {})
	spec = service.get("offre")
	if not spec or not spec.get("destination") or not spec.get("cargaison"):
		return None
	return spec


def donneur_present(pnj_docs: list) -> dict | None:
	"""Le premier des PNJ présents qui porte une course ÉCRITE, ou None (personne ici ne
	tient de course écrite — la branche « magasin » de `poser_transport_offert` prend alors
	le relais, comme elle le faisait déjà pour un PNJ sans offre).

	⚠️ Existe pour le CUMUL des présences : plusieurs PNJ peuvent tenir le lieu ensemble, et
	prendre bêtement le premier ferait taire en silence l'offre écrite de son voisin."""
	return next((doc for doc in pnj_docs if offre_spec(doc)), None)


def deja_reussie(character: dict, quete_id: str) -> bool:
	"""Cette quête a-t-elle déjà été MENÉE À BIEN par le personnage ? (Un échec ne compte
	pas : le donneur repropose sa course — on ne condamne pas un joueur pour un retard.)
	Gate des offres `unique`, d'où la nécessité d'un id STABLE sur la spec.

	⚠️ DÉLÉGUÉ à `quetes.quete_reussie`, la source unique (cf. `escorte.deja_reussie`)."""
	return quetes.quete_reussie(character, quete_id)


def cargaison_authoree(spec: dict, get_doc_fn, rand_fn=random.random) -> list:
	"""Développe la cargaison écrite en références d'instances `{item, poids}` (une par
	exemplaire). Poids = celui de la spec s'il est donné, sinon tiré dans les bornes de l'item
	POUR CHAQUE exemplaire (`tirer_poids`).
	Les bornes QUETE_TRANSPORT_POIDS_MAX / _NB_MAX ne s'appliquent PAS : une cargaison
	authorée dit exactement ce qu'elle pèse (le contrôle de charge à l'acceptation, lui,
	joue toujours → nœud « trop chargé »)."""
	cargaison = []
	for ligne in (spec or {}).get("cargaison") or []:
		iid = ligne.get("item")
		if not iid:
			continue
		doc = get_doc_fn(iid)
		if not doc:
			continue
		ecrit = ligne.get("poids")
		for _ in range(max(1, int(ligne.get("quantite", 1) or 1))):
			poids = float(ecrit) if ecrit is not None else tirer_poids(doc, rand_fn)
			cargaison.append({"item": iid, "poids": poids})
	return cargaison


def items_recompense(spec_items: list, giver_doc: dict) -> list:
	"""Références d'INSTANCES des items de récompense. Une entrée peut demander
	`lieu_parent: "auto"` → l'exemplaire remis portera le lieu PARENT du donneur (la cité dont
	relève sa guilde) : une carte d'aventurier est un objet GÉNÉRIQUE, c'est l'instance qui dit
	de quelle guilde on est membre. La même mission copiée dans une autre guilde délivrera donc
	la carte de SA cité. Un id littéral est recopié tel quel ; sans clé, rien n'est ajouté."""
	parent = (giver_doc or {}).get("lieu_parent") or (giver_doc or {}).get("_id")
	sortie = []
	for ligne in spec_items or []:
		ref = dict(ligne)
		if ref.get("lieu_parent") == LIEU_PARENT_AUTO:
			if parent:
				ref["lieu_parent"] = parent
			else:
				ref.pop("lieu_parent")
		sortie.append(ref)
	return sortie


def rang_guilde_recompense(spec_rang, giver_doc: dict) -> dict:
	"""Récompense de RANG DE GUILDE d'une offre écrite, résolue en `{"cite", "rang"}`.

	Miroir exact d'`items_recompense` et pour la même raison : la spec écrit un simple
	`"rang_guilde": "F"` et la CITÉ est dérivée du `lieu_parent` du donneur — la même mission
	copiée dans la guilde d'une autre cité inscrit donc à SA cité. Un `{"cite", "rang"}`
	explicite est recopié tel quel (inscrire ailleurs que chez soi reste possible).
	Renvoie `{}` — donc rien à fusionner — si la spec est vide ou si aucune cité ne se résout."""
	if not spec_rang:
		return {}
	if isinstance(spec_rang, dict):
		return {"rang_guilde": dict(spec_rang)} if spec_rang.get("cite") else {}
	parent = (giver_doc or {}).get("lieu_parent") or (giver_doc or {}).get("_id")
	if not parent:
		return {}
	return {"rang_guilde": {"cite": parent, "rang": spec_rang}}


def generer_transport_authore(spec: dict, giver_doc: dict, find_docs_fn, get_doc_fn,
							  rand_fn=random.random) -> dict | None:
	"""Construit l'offre décrite par la spec du PNJ — même structure que `generer_transport`,
	mais destination, cargaison, délai et récompenses sont écrits ; seul le poids d'un colis
	sans poids écrit est tiré (`cargaison_authoree`).
	Titre/description/récompenses absents de la spec sont dérivés comme pour une course
	générée. None si la cargaison ne se résout pas (items introuvables)."""
	cargaison = cargaison_authoree(spec, get_doc_fn, rand_fn)
	if not cargaison:
		return None
	dest_id = spec.get("destination")
	indice = indice_destination(giver_doc, dest_id, find_docs_fn, get_doc_fn)
	rec = dict(spec.get("recompenses") or {})
	xp = int(rec.get("xp", _xp_transport(indice)))
	cuivre = int(rec.get("cuivre", max(0, round(xp * float(character_stats.QUETE_CUIVRE_PAR_XP)))))
	nb = len(cargaison)
	giver_nom = (giver_doc or {}).get("label") or (giver_doc or {}).get("nom") or "Le donneur"
	return {
		"id": spec.get("id") or ("quete:transport_" + uuid.uuid4().hex[:12]),
		"type_quete": "transport",
		"titre": spec.get("titre") or f"Livraison : {indice['nom']}",
		"description": spec.get("description") or (
			f"{giver_nom} vous confie {nb} colis "
			f"({poids_cargaison(cargaison)} kg). Destination : {indice['nom']}, "
			f"{texte_indice(indice)}."
		),
		"rang": spec.get("rang", "F"),
		"giver": (giver_doc or {}).get("_id"),
		"objectif": {"type": "transport", "cible": dest_id, "quantite": 1},
		"cargaison": cargaison,
		"duree": int(spec.get("duree", character_stats.QUETE_TRANSPORT_DUREE_SECONDES)),
		"recompenses": {
			"xp": xp, "cuivre": cuivre,
			"items": items_recompense(rec.get("items"), giver_doc),
			**rang_guilde_recompense(rec.get("rang_guilde"), giver_doc),
		},
		# `retour` : la course ne se solde PAS chez le destinataire — il faut revenir en rendre
		# compte au donneur, qui paie (et remet ses items de récompense : la carte d'aventurier).
		"retour": bool(spec.get("retour")),
		"progress": 0,
	}


# ---------------------------------------------------------------------------
# Offre du lieu (champ transitoire, miroir de pnj_present)
# ---------------------------------------------------------------------------

def transports_actifs(character: dict) -> list:
	return [
		q for q in (character or {}).get("quetes_actives", [])
		if (q.get("objectif") or {}).get("type") == "transport"
	]


def poser_transport_offert(character: dict, lieu_doc: dict, find_docs_fn, get_doc_fn,
						   rand_fn=random.random, pnj_doc: dict | None = None) -> bool:
	"""Tire (une seule fois par entrée) l'offre de transport du lieu courant et la pose dans
	le champ transitoire `transport_offert` (mute sans save). No-op si le tirage a déjà été
	fait pour ce lieu → un refresh ne re-tire pas ; ressortir/rentrer re-tire. Aucune offre
	si le personnage a déjà une course en cours (pas d'empilement de cargaisons). Renvoie
	True si le champ a changé (l'appelant décide de sauvegarder).

	Deux donneurs possibles : le PNJ présent porte une course ÉCRITE (`services.transport.offre`
	— elle prime, et le lieu n'a pas à être un magasin), sinon le lieu est un magasin et sa
	course est TIRÉE AU HASARD. `pnj_doc` = le PNJ déjà arrêté pour cette entrée (le tirage de
	présence, `pnj.poser_pnj_present`, a lieu juste avant côté appelant)."""
	lieu_id = (lieu_doc or {}).get("_id")
	spec = offre_spec(pnj_doc)
	if not lieu_id or not (spec or est_magasin(lieu_doc)):
		# Lieu sans donneur : on nettoie l'offre restée sur l'ancien lieu.
		if (character.get("transport_offert") or {}).get("lieu"):
			character["transport_offert"] = None
			return True
		return False
	offert = character.get("transport_offert") or {}
	if offert.get("lieu") == lieu_id:
		return False
	quete = None
	if not transports_actifs(character):
		if spec:
			deja = bool(spec.get("unique")) and deja_reussie(character, spec.get("id"))
			if not deja and rand_fn() < float(spec.get("proba", 1.0)):
				quete = generer_transport_authore(spec, lieu_doc, find_docs_fn, get_doc_fn, rand_fn)
		elif confiance_suffisante(character, lieu_doc, get_doc_fn, find_docs_fn=find_docs_fn):
			from utils import renom
			palier = renom.palier_ici(character, lieu_doc, get_doc_fn, find_docs_fn)
			if rand_fn() < float(character_stats.QUETE_TRANSPORT_PROBA) * renom.facteur_frequence(palier):
				quete = generer_transport(lieu_doc, find_docs_fn, get_doc_fn, rand_fn,
										  renom.facteur_cargaison(palier))
	character["transport_offert"] = {"lieu": lieu_id, "quete": quete}
	return True


def offre_courante(character: dict, lieu_doc: dict) -> dict | None:
	"""L'offre tirée pour le lieu courant, ou None (tirage périmé / pas d'offre)."""
	offert = (character or {}).get("transport_offert") or {}
	lieu_id = (lieu_doc or {}).get("_id")
	if not lieu_id or offert.get("lieu") != lieu_id:
		return None
	return offert.get("quete") or None


def course_du_donneur(character: dict, lieu_id: str) -> dict | None:
	"""La course active CONFIÉE par ce lieu, ou None — de quoi laisser le donneur relancer le
	joueur tant qu'il n'a pas livré (« la viande n'attend pas »)."""
	for q in transports_actifs(character):
		if q.get("giver") == lieu_id:
			return q
	return None


def transport_a_livrer(character: dict, lieu_id: str) -> dict | None:
	"""La course active dont la destination est ce lieu et dont la cargaison n'a pas ENCORE été
	remise (donc livrable ici), ou None. Une course `retour` reste active après la livraison —
	le temps d'aller en rendre compte au donneur — mais elle n'est plus à livrer."""
	for q in transports_actifs(character):
		if (q.get("objectif") or {}).get("cible") == lieu_id and not q.get("livree_at"):
			return q
	return None


def retour_attendu(character: dict, lieu_id: str) -> dict | None:
	"""La course livrée dont il reste à rendre compte AU DONNEUR, si ce lieu est le sien."""
	for q in transports_actifs(character):
		if q.get("livree_at") and q.get("giver") == lieu_id:
			return q
	return None


# ---------------------------------------------------------------------------
# Acceptation / livraison / expiration
# ---------------------------------------------------------------------------

def accepter_transport(character: dict, offre: dict, now: int | None = None) -> dict:
	"""Remet la cargaison au joueur et pose la quête dans `quetes_actives` (mute sans save).
	Le contrôle de charge est fait par l'appelant AVANT (nœud « trop chargé »). Vide l'offre
	du lieu pour qu'elle ne soit pas reprise. Renvoie le snapshot posé."""
	now = int(quetes.now_epoch() if now is None else now)
	snapshot = {
		"id": offre.get("id"),
		"titre": offre.get("titre", "—"),
		"description": offre.get("description", ""),
		"rang": offre.get("rang", "F"),
		"giver": offre.get("giver"),
		"objectif": dict(offre.get("objectif", {})),
		"recompenses": dict(offre.get("recompenses", {})),
		"cargaison": [dict(r) for r in offre.get("cargaison", [])],
		"retour": bool(offre.get("retour")),
		"progress": 0,
		"accepte_at": now,
		"expire_at": now + int(offre.get("duree", character_stats.QUETE_TRANSPORT_DUREE_SECONDES)),
	}
	inv = character.setdefault("inventaire", [])
	for ref in snapshot["cargaison"]:
		inv.append(dict(ref))
	character.setdefault("quetes_actives", []).append(snapshot)
	character["transport_offert"] = None
	return snapshot


def cargaison_manquante(character: dict, q: dict, porteurs: list | None = None) -> dict:
	"""{item_id: nb manquant} — ce que le joueur ne porte plus de la cargaison confiée
	(vendu, jeté, perdu), son sac et ceux de ses `porteurs` (compagnons, montures) confondus.
	Vide = livraison possible."""
	requis: dict = {}
	for ref in q.get("cargaison") or []:
		iid = item_ref_id(ref)
		if iid:
			requis[iid] = requis.get(iid, 0) + 1
	porte: dict = {}
	for sac in [character] + list(porteurs or []):
		for ref in (sac or {}).get("inventaire", []):
			iid = item_ref_id(ref)
			if iid in requis:
				porte[iid] = porte.get(iid, 0) + 1
	return {
		iid: n - porte.get(iid, 0)
		for iid, n in requis.items() if n > porte.get(iid, 0)
	}


def livrer_transport(character: dict, q: dict, porteurs: list | None = None,
					 touches: list | None = None) -> bool:
	"""Retire la cargaison des sacs — le principal EN TÊTE, puis ses `porteurs` (compagnons,
	montures) — et marque l'objectif atteint (mute sans save). False si le groupe ne porte plus
	tout (l'appelant route vers le nœud « incomplet »). Les porteurs dont le sac a été vidé
	sont ajoutés à `touches`, à persister par l'appelant APRÈS son save autoritatif."""
	if cargaison_manquante(character, q, porteurs):
		return False
	touches = touches if touches is not None else []
	requis: dict = {}
	for ref in q.get("cargaison") or []:
		iid = item_ref_id(ref)
		if iid:
			requis[iid] = requis.get(iid, 0) + 1
	sacs = [character] + list(porteurs or [])
	for iid, n in requis.items():
		for sac in quetes.retirer_items_sacs(sacs, iid, n)[1]:
			if not any(sac is t for t in touches):
				touches.append(sac)
	q["progress"] = int((q.get("objectif") or {}).get("quantite", 1) or 1)
	return True


def deposer_en_rayon(dest_doc: dict, cargaison: list, get_doc_fn,
					 rand_fn=random.random) -> dict:
	"""Range la cargaison livrée dans le magasin destinataire : chaque objet a
	`QUETE_TRANSPORT_STOCK_PROBA` de finir en **rayon** (`stock_vente`), à condition que le
	magasin **vende** ce produit (`lieu_produit` — ses recettes le produisent, donc il l'étale).
	Le reste disparaît en arrière-boutique (atelier, consommation) : la livraison garnit
	l'étal sans le remplir d'un coup.

	Mute `dest_doc` en place, NE SAUVEGARDE PAS (l'appelant persiste le doc lieu).
	Renvoie {item_id: nb mis en rayon} — vide si rien n'a été rangé.
	"""
	proba = float(character_stats.QUETE_TRANSPORT_STOCK_PROBA)
	ajouts: dict = {}
	vendable: dict = {}  # cache par item_id : ce magasin l'étale-t-il ?
	for ref in cargaison or []:
		iid = item_ref_id(ref)
		if not iid:
			continue
		if iid not in vendable:
			doc = get_doc_fn(iid)
			vendable[iid] = bool(doc) and marche.lieu_produit(dest_doc, doc)
		if not vendable[iid]:
			continue
		if rand_fn() >= proba:
			continue
		ajouts[iid] = ajouts.get(iid, 0) + 1

	if not ajouts:
		return {}
	rayon = dest_doc.setdefault("stock_vente", [])
	for iid, n in ajouts.items():
		ligne = next((l for l in rayon if l.get("item_id") == iid), None)
		if ligne:
			ligne["qty"] = int(ligne.get("qty", 0) or 0) + n
		else:
			rayon.append({"item_id": iid, "qty": n})
	return ajouts


def archiver(character: dict, q: dict, echec: bool, now: int) -> None:
	"""Sort la quête des actives et l'archive dans `quetes_terminees` (mute sans save)."""
	character["quetes_actives"] = [
		a for a in character.get("quetes_actives", []) if a.get("id") != q.get("id")
	]
	character.setdefault("quetes_terminees", []).append({
		"id": q.get("id"),
		"titre": q.get("titre", "—"),
		"rang": q.get("rang", "F"),
		"echec": bool(echec),
		"recompenses": {} if echec else dict(q.get("recompenses", {})),
		"giver": q.get("giver"),   # lu par acces.quete_reussie_cite
		# Course d'INFLUENCE : le donneur est un PNJ (aucun lieu à remonter), la cité est figée au bloc.
		**({"cite": q["influence"]["cite"]} if (q.get("influence") or {}).get("cite") else {}),
		"termine_at": now,
	})


def expirer_transports(character: dict, now: int) -> list:
	"""Sort des actives toutes les courses dont le délai est écoulé et les archive en échec
	(mute sans save). La cargaison RESTE dans le sac — le joueur garde la marchandise, seule
	sa réputation en pâtit. Renvoie les quêtes échues (l'appelant applique le −1 relation)."""
	echues = [
		q for q in transports_actifs(character)
		if int(q.get("expire_at", 0) or 0) and now >= int(q["expire_at"])
	]
	for q in echues:
		archiver(character, q, echec=True, now=now)
	return echues


def traiter_expirations(character: dict, now: int, get_doc_fn, save_doc_fn, find_docs_fn=None) -> list:
	"""Expire les courses échues ET applique la sanction de réputation (−1 chez le donneur ET
	chez tous les lieux de sa maison — même sanction qu'un abandon, cf. `quetes.sanctionner_renoncement`),
	en persistant chaque doc `relation` (doc annexe : il n'est pas dans le character).
	`find_docs_fn` est optionnel (repli sur celui de db.config) : il n'est là que pour l'injection.
	Le personnage est muté SANS save — l'appelant le sauvegarde s'il reçoit une liste non
	vide. Renvoie les quêtes échues (pour le toast client), apports à échéance compris
	(`apport.expirer`, sans sanction : `sans_sanction` sur la copie renvoyée)."""
	from utils import apport   # paresseux : apport tire quetes, comme ce module
	apports = [{**q, "sans_sanction": True} for q in apport.expirer(character, now)]
	echues = expirer_transports(character, now)
	for q in echues:
		lieu_doc = get_doc_fn(q.get("giver")) if q.get("giver") else None
		if not lieu_doc:
			continue
		quetes.sanctionner_renoncement(character, lieu_doc, get_doc_fn, save_doc_fn, find_docs_fn)
	return echues + apports


def _solder(character: dict, q: dict, get_doc_fn, save_doc_fn, now: int,
			compagnons: list | None = None) -> dict:
	"""Solde la course : récompenses (XP + prime + items), archivage, +1 relation avec le DONNEUR
	(jamais le destinataire). Le doc `relation` est ANNEXE (hors character) : il est persisté ici ;
	le character est muté sans save — l'endpoint le sauvegarde.

	⚠️ `compagnie` remonte tel quel : ce sont des docs `aventurier:*` mutés (la compagnie a
	gagné la même XP), et ils sont ANNEXES comme la relation — mais persistés par l'ENDPOINT,
	APRÈS son save du personnage, jamais ici (un 409 rejoué les paierait deux fois)."""
	recap = quetes.appliquer_recompenses(character, q, compagnons=compagnons)
	archiver(character, q, echec=False, now=now)
	giver_doc = get_doc_fn(q.get("giver")) if q.get("giver") else None
	relation_val = quetes.recompenser_donneur(character, giver_doc, get_doc_fn, save_doc_fn)
	# ⚠️ On PROPAGE le récap du chokepoint (`**recap`) au lieu de le recopier clé par clé :
	# une clé ajoutée en amont — l'inscription au rang de guilde (`rang`) — serait sinon
	# perdue ICI, en silence. Le personnage porterait bien son rang neuf, mais l'endpoint ne
	# l'apprendrait jamais, donc aucun payload de resynchronisation : l'affichage resterait
	# figé sur l'ancien rang jusqu'au prochain rechargement de /play (cf. Conventions §10).
	return {**recap, "relation": relation_val}


def _ranger_chez_le_destinataire(q: dict, lieu_doc: dict, get_doc_fn, save_doc_fn, rand_fn) -> dict:
	"""La marchandise entre chez le destinataire : ce qu'il vend a une chance de rejoindre son
	étal (le joueur voit donc l'effet de sa course sur le stock du magasin). Le doc `lieu` est
	ANNEXE → persisté ici."""
	rayon = deposer_en_rayon(lieu_doc, q.get("cargaison") or [], get_doc_fn, rand_fn)
	if rayon:
		save_doc_fn(lieu_doc)
	return rayon


def reussir_transport(character: dict, q: dict, lieu_doc: dict, get_doc_fn, save_doc_fn,
					  now: int | None = None, rand_fn=random.random,
					  compagnons: list | None = None) -> dict:
	"""Livraison réussie chez le destinataire, qui SOLDE la course (cas nominal des marchands :
	c'est lui qui paie). Renvoie {xp, purse, relation, rayon}.
	⚠️ `compagnons` = docs déjà chargés par l'appelant (ceux dont la cargaison a vidé le sac) :
	l'XP partagée doit muter les MÊMES dicts, jamais un second du même document."""
	now = int(quetes.now_epoch() if now is None else now)
	rayon = _ranger_chez_le_destinataire(q, lieu_doc, get_doc_fn, save_doc_fn, rand_fn)
	recap = _solder(character, q, get_doc_fn, save_doc_fn, now, compagnons)
	recap["rayon"] = rayon
	return recap


def livrer_en_attente_de_retour(character: dict, q: dict, lieu_doc: dict, get_doc_fn,
								save_doc_fn, now: int | None = None,
								rand_fn=random.random) -> dict:
	"""Livraison d'une course `retour` : la marchandise est remise, mais RIEN n'est payé ici —
	la quête reste active, le temps d'aller rendre compte au donneur (`rapporter_transport`).
	Le délai, lui, portait sur la livraison : il est levé, le chemin du retour n'est pas couru
	d'avance. Mute sans save (les docs annexes sont persistés). Renvoie {rayon}."""
	now = int(quetes.now_epoch() if now is None else now)
	rayon = _ranger_chez_le_destinataire(q, lieu_doc, get_doc_fn, save_doc_fn, rand_fn)
	q["livree_at"] = now
	q.pop("expire_at", None)
	return {"rayon": rayon}


def rapporter_transport(character: dict, q: dict, get_doc_fn, save_doc_fn,
						now: int | None = None) -> dict:
	"""Le joueur rend compte au donneur d'une course `retour` déjà livrée : c'est LUI qui solde
	(XP, prime, items de récompense — la carte d'aventurier) et dont la relation monte."""
	now = int(quetes.now_epoch() if now is None else now)
	return _solder(character, q, get_doc_fn, save_doc_fn, now)
