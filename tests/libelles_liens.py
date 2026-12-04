# tests/libelles_liens.py
# Sens des libellés d'une connexion, pour les tests de générateurs qui posent des liens.
#
# Le jeu affiche, debout sur un nœud, le label de l'AUTRE nœud (`lieux.passages_carte`, la liste des sous-lieux
# de play_town) : le label d'un nœud est le bouton qui MÈNE à ce nœud. Erreur récurrente (Aix le 25/10, l'Hekla
# et les arches de Nidaros le 29/11) : écrire sur un nœud le bouton qu'on lit DEPUIS lui — « L'arche vers Bruges »
# posée sur le nœud de Bruges, donc lue à Bruges.
#
# `libelles_inverses(connexions, docs)` → `[(link_id, lieu du nœud, label, raison)]`, vide si tout est à l'endroit :
# - le label nomme le lieu d'où on le LIT (l'autre bout, ou sa cité) sans nommer le sien — sauf « Ressortir de X » ;
# - le label d'un nœud ENFANT de l'autre bout (`lieu_parent`) commence par un verbe de sortie, ou celui d'un
#   nœud PARENT par un verbe d'entrée.

import re
import unicodedata

SORTIE = re.compile(r"^(sortir|ressortir|quitter|redescendre du|s'eloigner)\b")
# « Ressortir de la salle des cartes », « Quitter le marché » : nommer le lieu qu'on QUITTE est juste.
QUITTE = re.compile(r"^((res)?sortir (de|du|des|d')|quitter|s'eloigner (de|du|des|d'))")
ENTREE = re.compile(r"^(entrer|penetrer|franchir|s'approcher|acceder|descendre dans|monter dans|monter a|"
					r"passer (a|au|aux|dans|la porte|le seuil))\b")
ARTICLE = re.compile(r"^(le |la |les |l')")


def _norm(s):
	s = unicodedata.normalize("NFD", s or "").lower().replace("’", "'")
	return "".join(c for c in s if unicodedata.category(c) != "Mn").strip()


def _ancetres(lieu_id, docs):
	out, cur = [], lieu_id
	for _ in range(10):
		p = (docs.get(cur) or {}).get("lieu_parent")
		if not p or p in out:
			break
		out.append(p)
		cur = p
	return out


def _noms(lieu_id, docs):
	"""Le nom affiché du lieu et celui de sa cité (premier parent), sans article : ≥ 4 lettres."""
	noms = set()
	for i in [lieu_id] + _ancetres(lieu_id, docs)[:1]:
		nom = ARTICLE.sub("", _norm((docs.get(i) or {}).get("label")))
		if len(nom) >= 4:
			noms.add(nom)
	return noms


def _nomme(label, noms):
	# « la Porte Montmartre » est le nom d'une porte, pas le lieu Montmartre.
	return any(re.search(r"(^|\W)(?<!porte )" + re.escape(n) + r"($|\W)", label) for n in noms)


def libelles_inverses(connexions, docs):
	fautes = []
	for conn in connexions:
		nodes = [n for n in conn.get("nodes") or [] if isinstance(n, dict)]
		if len(nodes) != 2 or nodes[0].get("lieu") == nodes[1].get("lieu"):
			continue  # connexion interne : chaque bout a déjà sa case, hors de ce contrôle
		if (conn.get("metadata") or {}).get("type") == "poste de garde":
			continue  # porte de rempart : convention propre (dev/test_portes_client.js)
		for k in (0, 1):
			dest, ici = nodes[k], nodes[1 - k]
			label = _norm(dest.get("label"))
			if not label:
				continue
			n_dest, n_ici = _noms(dest["lieu"], docs), _noms(ici["lieu"], docs)
			raison = None
			if not QUITTE.match(label) and _nomme(label, n_ici - n_dest) and not _nomme(label, n_dest - n_ici):
				raison = "nomme le lieu d'où on le lit"
			elif ici["lieu"] in _ancetres(dest["lieu"], docs) and SORTIE.match(label):
				raison = "verbe de sortie vers un sous-lieu"
			elif dest["lieu"] in _ancetres(ici["lieu"], docs) and ENTREE.match(label):
				raison = "verbe d'entrée vers le lieu parent"
			if raison:
				fautes.append((conn.get("_id"), dest["lieu"], dest.get("label"), raison))
	return fautes
