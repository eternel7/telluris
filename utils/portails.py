# utils/portails.py
# Portail de Notre-Dame : le TABLEAU DES SEUILS (pur, DB injectée, ne sauve jamais).
#
# Notre-Dame n'a AUCUN lien vers ses destinations. Les portails du monde sont des
# `connection` ordinaires (`metadata.type == "portail"`) qui relient un endroit X à un
# endroit Y ; l'ancrage de Notre-Dame COURT-CIRCUITE l'un d'eux et prend son POINT
# D'ARRIVÉE (le `pos` d'un de ses nœuds) le temps d'un passage — au prix d'un cristal de
# mana jaune (décision de l'Auteur, 25/10). D'où :
#   - les destinations sont DÉRIVÉES de tous les liens portail : un portail créé demain
#     entre au tableau sans une ligne de contenu ni de code ;
#   - on n'arrive presque jamais À Notre-Dame : un nœud posé sur l'ancrage n'est jamais
#     une destination (seul Mu y mène, par son propre lien) ;
#   - un lien portail qui TOUCHE l'ancrage est une porte de l'ancrage lui-même (Mu) : jamais
#     tiré au sort, il s'ajoute au tableau, toujours ouvert, pour qui en franchit la barrière
#     `acces` (routers/pnj._portes_de_l_ancrage) — comme le tableau fixe, et au même cristal.
#
# On ne propose que quelques seuils à la fois, ceux « qui vont être empruntés dans les
# prochains moments ». ⚠️ Aucune horloge ni tick (CLAUDE.md §5) : l'epoch réel est coupé
# en TRANCHES de `PORTAIL_FENETRE_MINUTES`, et chaque tranche tire ses seuils par un hasard
# DÉTERMINISTE (graine = ancrage + tranche) — même tableau pour tous les joueurs, et
# ressortir/rentrer ne re-tire rien.

import hashlib
import random

from models import character_stats
from utils import calendrier

TYPE_PORTAIL = "portail"


def fenetre_secondes() -> int:
	return max(60, int(character_stats.PORTAIL_FENETRE_MINUTES) * 60)


def tranche_de(now: int) -> int:
	return int(now) // fenetre_secondes()


def ferme_dans_s(now: int) -> int:
	"""Secondes avant que la tranche courante ne tourne."""
	return (tranche_de(now) + 1) * fenetre_secondes() - int(now)


def _vers(nodes: list, lieu: str) -> list:
	"""Où mène d'habitude la porte posée en `lieu` : les AUTRES bouts de son lien."""
	return [n["lieu"] for n in nodes if n.get("lieu") and n["lieu"] != lieu]


def arrivees_candidates(connexions: list, ancrage: str) -> list:
	"""Chaque nœud de chaque lien portail OUVERT est un point d'arrivée possible :
	`[{cle, lien, lieu, pos, vers}]` (`vers` = l'autre bout du lien), trié par `cle` (le tirage en dépend : un ordre stable est
	ce qui rend la graine reproductible). Les liens qui TOUCHENT l'ancrage sont écartés en
	entier : ce sont ses propres portes (Mu ↔ Notre-Dame), pas des portails du monde à
	court-circuiter — `arrivees_fixes` les sert, barrière `acces` comprise."""
	vues = {}
	for conn in connexions or []:
		meta = conn.get("metadata") or {}
		if meta.get("type") != TYPE_PORTAIL or meta.get("status", "ouvert") != "ouvert":
			continue
		nodes = conn.get("nodes") or []
		if any(n.get("lieu") == ancrage for n in nodes):
			continue
		for node in nodes:
			lieu = node.get("lieu")
			if not lieu or lieu == ancrage:
				continue
			pos = node.get("pos") or [0, 0]
			cle = f"{conn.get('_id')}|{lieu}"
			vues.setdefault(cle, {"cle": cle, "lien": conn.get("_id"), "lieu": lieu,
								  "pos": [int(pos[0]), int(pos[1])], "vers": _vers(nodes, lieu)})
	return [vues[c] for c in sorted(vues)]


def arrivees_fixes(connexions: list, ancrage: str) -> list:
	"""Tableau FIXE (`services.portail.fixe`, Chapelle Palatine d'Aix) : les portes de
	l'ancrage LUI-MÊME — l'autre bout de chaque lien portail OUVERT dont un nœud est posé sur
	l'ancrage. Aucune tranche, aucune expiration : toutes sont ouvertes, toujours. Même forme
	que `arrivees_candidates`, triée par `cle`."""
	vues = {}
	for conn in connexions or []:
		meta = conn.get("metadata") or {}
		if meta.get("type") != TYPE_PORTAIL or meta.get("status", "ouvert") != "ouvert":
			continue
		nodes = conn.get("nodes") or []
		if not any(n.get("lieu") == ancrage for n in nodes):
			continue
		for node in nodes:
			lieu = node.get("lieu")
			if not lieu or lieu == ancrage:
				continue
			pos = node.get("pos") or [0, 0]
			cle = f"{conn.get('_id')}|{lieu}"
			vues.setdefault(cle, {"cle": cle, "lien": conn.get("_id"), "lieu": lieu,
								  "pos": [int(pos[0]), int(pos[1])], "vers": _vers(nodes, lieu)})
	return [vues[c] for c in sorted(vues)]


def _tirage(arrivees: list, ancrage: str, tranche: int) -> list:
	nb = min(max(1, int(character_stats.PORTAIL_SEUILS_OUVERTS)), len(arrivees))
	graine = int(hashlib.sha256(f"{ancrage}:{tranche}".encode("utf-8")).hexdigest()[:16], 16)
	return random.Random(graine).sample(arrivees, nb) if nb else []


def seuils_ouverts(arrivees: list, ancrage: str, now: int) -> list:
	"""Les seuils de la tranche courante, chacun avec `ferme_dans_s` (secondes restantes)."""
	reste = ferme_dans_s(now)
	return [dict(a, ferme_dans_s=reste) for a in _tirage(arrivees, ancrage, tranche_de(now))]


def seuils_suivants(arrivees: list, ancrage: str, now: int) -> list:
	"""Les seuils de la tranche SUIVANTE — ceux que la commanderesse annonce."""
	return _tirage(arrivees, ancrage, tranche_de(now) + 1)


def seuil_franchissable(arrivees: list, ancrage: str, cle: str, now: int) -> dict | None:
	"""Le seuil `cle` s'il est ouvert dans la tranche courante OU LA PRÉCÉDENTE — une tranche
	de grâce couvre la lecture du tableau entre son affichage et le clic. None sinon."""
	tranche = tranche_de(now)
	for t in (tranche, tranche - 1):
		for a in _tirage(arrivees, ancrage, t):
			if a["cle"] == cle:
				return a
	return None


def texte_duree(secondes: int) -> str:
	"""« 1 min 40 », « 35 s » — la fenêtre est courte, on compte en secondes."""
	s = max(0, int(secondes))
	m, s = divmod(s, 60)
	if not m:
		return f"{s} s"
	return f"{m} min {s:02d}" if s else f"{m} min"


# Ce que DIT un PNJ ({fermeture}) : la durée RÉELLE de la tranche convertie en temps du MONDE
# (1 h de Telluris = 5 min réelles sur un jour de 2 h), dite sans chiffre — un PNJ ne donne
# jamais de durée réelle (CLAUDE.md § 5 bis). Le compte à rebours chiffré reste aux boutons
# (`texte_duree`, interface). Bornes hautes EXCLUES, en minutes de Telluris.
DUREES_DITES = ((2, "un instant à peine"), (8, "quelques minutes"), (15, "une dizaine de minutes"),
				(30, "une vingtaine de minutes"), (50, "une demi-heure"), (100, "une heure"))
DUREE_DITE_LONGUE = "quelques heures"


def texte_duree_monde(secondes_reelles) -> str:
	"""« une vingtaine de minutes » : `secondes_reelles` dites en temps de Telluris."""
	minutes = max(0.0, float(secondes_reelles)) * calendrier.MINUTES_PAR_JOUR / calendrier.secondes_par_jour()
	return next((texte for borne, texte in DUREES_DITES if minutes < borne), DUREE_DITE_LONGUE)


def libelles_distincts(bases: list, vers: list) -> list:
	"""Un libellé par seuil : `bases[i]` (le lieu d'arrivée), suivi de « · porte vers
	`vers[i]` » (là où mène d'habitude cette porte) quand un AUTRE seuil de la liste porte le
	même libellé — plusieurs portes d'un même lieu ne se confondent plus, les autres restent
	courts."""
	return [f"{b} · porte vers {v}" if v and bases.count(b) > 1 else b
			for b, v in zip(bases, vers)]
