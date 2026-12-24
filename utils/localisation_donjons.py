"""« Où se trouve ce donjon ? » — tavernes et salles de guilde (Auteur, 24/12/2026). Logique PURE :
lieux, connexions et donjons sont injectés, rien n'est muté ni sauvé.

PORTÉE : cases parcourues sur les cartes de pays (Tchebychev de porte à porte), portails
magiques exclus, le reste gratuit. Rayon = distance de la VILLE la plus proche, élargie aux villes
« à distance équivalente » (× RENS_DONJON_TOLERANCE), jamais sous RENS_DONJON_RAYON_MIN cases.

SECRETS : un donjon dont l'entrée — ou un de ses lieux parents — porte un bloc `acces` est tu
tant que le joueur n'a pas mis les pieds à l'entrée (`lieux_visites`) ; on ne traverse pas non plus
un tel lieu pour mesurer une route. La borne de RANG est celle de la Guilde (`renseignement.borne_rang`),
appliquée par le router. Hors portée, secret et inconnu reçoivent la MÊME réponse."""

import heapq
import re
import unicodedata

from utils import donjon as donjon_util
from utils.characters import lieu_label
from utils.recherche_personne import a_lieu
from utils.renseignement import chaine, cite_de, de, pays_de

CATEGORIES_GUILDE = ("guilde_aventurier", "guilde_aventurier_comptoir")
INCONNU = "« Connais pas. Ça ne doit pas être dans les environs. »"
LETTRES_MIN = 3

# Préposition devant une carte de pays, d'après son premier mot ; à défaut « en ».
_AU = {"baikal", "bresil", "caucase", "deccan", "groenland", "japon", "kamtchatka", "lac", "levant",
	   "maroc", "mexique", "perou", "tibet"}
_DANS_LA = {"baie", "baltique", "basse-volga", "plaine", "steppe", "volga", "pampa"}
_DANS_LE = {"bassin", "grand", "pays", "zambeze"}
_SUR_LA = {"cote"}


def lieu_renseigne(lieu_doc: dict | None) -> bool:
	"""Taverne, réception ou comptoir de guilde."""
	from utils import auberge
	return bool(lieu_doc) and (auberge.lieu_est_taverne(lieu_doc) or lieu_doc.get("categorie") in CATEGORIES_GUILDE)


# ── Routes ───────────────────────────────────────────────────────────────────────

def garde(lieu_id: str, index: dict) -> bool:
	"""Le lieu ou un de ses parents est-il gardé (bloc `acces`) ?"""
	return any(d.get("acces") for d in chaine(lieu_id, index))


def routes(connexions: list) -> dict:
	"""{lieu: [(voisin, case ici, case là-bas)]}, sans les portails magiques."""
	sortie: dict = {}
	for c in connexions or []:
		n = c.get("nodes") or []
		if len(n) != 2 or (c.get("metadata") or {}).get("type") == "portail":
			continue
		if not n[0].get("lieu") or not n[1].get("lieu"):
			continue
		cases = [tuple((x.get("pos") or [0, 0])[:2]) for x in n]
		for a, b in ((0, 1), (1, 0)):
			sortie.setdefault(n[a]["lieu"], []).append((n[b]["lieu"], cases[a], cases[b]))
	return sortie


def distances(depuis: str, graphe: dict, index: dict, visites=(), position=None, arret=None) -> dict:
	"""{lieu: cases de route}, des plus proches aux plus lointains. Seule une carte de pays coûte ; un lieu gardé jamais visité est
	atteint mais pas traversé. `position` : case du joueur s'il part d'une carte
	de pays. `arret(cout, lieu)` vrai ⇒ on s'arrête là, ce lieu non compris (le monde entier coûte cher)."""
	def est_pays(lid):
		return (index.get(lid) or {}).get("categorie") == "pays"

	file, vus, dist, n = [(0, 0, depuis, tuple(position) if position else None)], set(), {}, 0
	while file:
		cout, _, lid, case = heapq.heappop(file)
		cle = (lid, case if est_pays(lid) else None)
		if cle in vus:
			continue
		if arret and arret(cout, lid):
			break
		vus.add(cle)
		dist.setdefault(lid, cout)
		if lid != depuis and lid not in visites and (index.get(lid) or {}).get("acces"):
			continue
		for voisin, ici, la in graphe.get(lid, []):
			pas = max(abs(case[0] - ici[0]), abs(case[1] - ici[1])) if case and est_pays(lid) else 0
			n += 1
			heapq.heappush(file, (cout + pas, n, voisin, la))
	return dist


def alentours(depuis: str, graphe: dict, index: dict, visites=(), minimum: float = 0, tolerance: float = 1,
			  position=None) -> dict:
	"""Les lieux du RAYON : {lieu: cases}. La première ville rencontrée (hors la sienne) est la
	plus proche ; elle fixe le rayon. Aucune ville joignable ⇒ le minimum."""
	cite_id, limite = (cite_de(depuis, index) or {}).get("_id"), []

	def arret(cout, lid):
		if not limite and lid != cite_id and (index.get(lid) or {}).get("categorie") == "ville":
			limite.append(max(minimum, cout * tolerance))
		return bool(limite) and cout > limite[0]

	dist = distances(depuis, graphe, index, visites, position, arret)
	return dist if limite else {lid: d for lid, d in dist.items() if d <= minimum}


def ville_voisine(depuis: str, graphe: dict, index: dict) -> str | None:
	trouve = []

	def arret(cout, lid):
		if (index.get(lid) or {}).get("categorie") == "ville":
			trouve.append(lid)
		return bool(trouve)

	distances(depuis, graphe, index, arret=arret)
	return trouve[0] if trouve else None


# ── Donjons ──────────────────────────────────────────────────────────────────────

def salles(donjon: dict) -> list:
	return [e["lieu"] for e in donjon_util.battle_maps_de(donjon) if e.get("lieu")]


def entree(donjon: dict, graphe: dict) -> str | None:
	"""Lieu d'où l'on entre : `portail`, sinon le voisin de la première salle qui n'en est pas une."""
	if donjon.get("portail"):
		return donjon["portail"]
	dedans = salles(donjon)
	return next((v for s in dedans for v, _, _ in graphe.get(s, []) if v not in dedans), None)


def distance_donjon(donjon: dict, graphe: dict, dist: dict, index: dict) -> float | None:
	"""Route jusqu'à l'entrée ; ouverte sur une carte de PAYS, c'est la bouche du donjon (sa
	salle reliée) qui se mesure, pas la carte entière."""
	porte = entree(donjon, graphe)
	if not porte:
		return None
	if (index.get(porte) or {}).get("categorie") == "pays":
		return min((dist[s] for s in salles(donjon) if s in dist), default=None)
	return dist.get(porte)


def connus(lieu_id: str, index: dict, connexions: list, donjons: list, visites, minimum: float,
		   tolerance: float, position=None) -> list:
	"""[(distance, donjon)] dont on sait parler ici, du plus proche au plus lointain."""
	graphe, visites = routes(connexions), set(visites or [])
	en_pays = (index.get(lieu_id) or {}).get("categorie") == "pays"
	dist = alentours(lieu_id, graphe, index, visites, minimum, tolerance, position if en_pays else None)
	sortie = []
	for d in donjons or []:
		porte, loin = entree(d, graphe), distance_donjon(d, graphe, dist, index)
		if loin is None or (garde(porte, index) and porte not in visites):
			continue
		sortie.append((loin, d))
	return sorted(sortie, key=lambda x: (x[0], x[1].get("nom") or "", x[1]["_id"]))


# ── Recherche par nom ────────────────────────────────────────────────────────────

def normaliser(texte) -> str:
	"""Sans casse, accents, ponctuation ni article de tête."""
	t = unicodedata.normalize("NFKD", str(texte or "").lower().replace("œ", "oe"))
	t = "".join(c for c in t if not unicodedata.combining(c))
	t = " ".join(re.findall(r"[a-z0-9]+", t))
	return re.sub(r"^(le|la|les|l|un|une) (?=.)", "", t)


def chercher(texte: str, candidats: list, index: dict) -> tuple | None:
	"""(donjon, salle | None) nommé par `texte` : nom exact, puis nom contenu dans la question,
	puis fragment. À égalité le donjon passe avant sa salle, puis l'ordre reçu (le plus proche)."""
	q = normaliser(texte)
	if len(q) < LETTRES_MIN:
		return None
	noms = [(normaliser(d.get("nom")), d, None) for d in candidats]
	noms += [(normaliser(lieu_label(index.get(s) or {}, s)), d, s) for d in candidats for s in salles(d)]
	for test in (lambda n: n == q, lambda n: f" {n} " in f" {q} ", lambda n: q in n):
		trouve = next(((d, s) for n, d, s in noms if n and test(n)), None)
		if trouve:
			return trouve
	return None


# ── Phrase ───────────────────────────────────────────────────────────────────────

def dans_pays(label: str) -> str:
	"""« en Islande », « au Levant », « dans la Plaine européenne », « dans les Balkans »."""
	if label.startswith(("Le ", "Les ")):
		return a_lieu(label)
	brut = label.split()[0] if label.split() else ""
	mot = "".join(c for c in unicodedata.normalize("NFKD", brut.lower()) if not unicodedata.combining(c))
	if mot in _AU:
		return f"au {label}"
	if mot in _DANS_LA:
		return f"dans la {label}"
	if mot in _DANS_LE:
		return f"dans le {label}"
	if mot in _SUR_LA:
		return f"sur la {label}"
	if mot.endswith("s") and mot != "indus":
		return f"dans les {label}"
	return f"en {label}"


def _article_minuscule(label: str) -> str:
	return label[0].lower() + label[1:] if label.startswith(("Le ", "La ", "Les ", "L'", "L’")) else label


def situer(donjon: dict, index: dict, connexions: list) -> str:
	"""« sous la forteresse-portail d'Akureyri, en Islande » : « sous » quand on y DESCEND depuis
	un bâtiment, « à » sinon. Hors d'une ville, la ville la plus proche par la route sert de repère."""
	graphe, dedans = routes(connexions), set(salles(donjon))
	porte = entree(donjon, graphe)
	doc, cite, pays = index.get(porte) or {}, cite_de(porte, index), pays_de(porte, index)
	morceaux = []
	if doc.get("categorie") != "pays":
		nom = lieu_label(doc, porte)
		dehors = cite and cite.get("_id") != porte and normaliser(lieu_label(cite)) not in normaliser(nom)
		descend = any((c.get("metadata") or {}).get("type") == "descente"
					  and porte in (l := [n.get("lieu") for n in c.get("nodes") or []]) and dedans & set(l)
					  for c in connexions or [])
		if descend:
			morceaux.append(f"sous {_article_minuscule(nom)}" + (f" {de(lieu_label(cite))}" if dehors else ""))
		else:
			morceaux.append(a_lieu(nom))
			if dehors:
				morceaux.append(a_lieu(lieu_label(cite)))
	if not cite:
		depart = porte if doc.get("categorie") != "pays" else next((s for s in salles(donjon) if graphe.get(s)), porte)
		proche = ville_voisine(depart, graphe, index)
		if proche:
			morceaux.append(f"non loin {de(lieu_label(index[proche]))}")
	if pays:
		morceaux.append(dans_pays(lieu_label(pays)))
	return ", ".join(morceaux)


def phrase(donjon: dict, salle: str | None, index: dict, connexions: list) -> str:
	"""Réponse complète, pour un donjon ou l'une de ses salles."""
	nom, liste = donjon.get("nom") or donjon["_id"], salles(donjon)
	ou = situer(donjon, index, connexions)
	sujet = lieu_label(index.get(salle) or {}, salle) if salle else nom
	pluriel = sujet.startswith("Les ")
	est, trouve = ("sont", "se trouvent") if pluriel else ("est", "se trouve")
	etages = donjon_util.est_a_etages(donjon)
	if not salle:
		taille = f" de {len(liste)} étages" if etages and len(liste) > 1 else ""
		return f"{sujet} {est} un donjon{taille}, {ou}."
	if not etages:
		return f"{sujet} {trouve} dans le donjon {nom}, {ou}."
	rang = liste.index(salle) + 1
	if len(liste) == 1:
		place = "l'unique étage"
	else:
		place = f"le {'1ᵉʳ' if rang == 1 else f'{rang}ᵉ'}{' et dernier' if rang == len(liste) else ''} étage"
	return f"{sujet} {est} {place} du donjon {nom}, {ou}."
