# utils/artisans_legende.py
# ARTISANS DE LÉGENDE (pur) — docs/lore/systemes/20261222_artisans_de_legende.md.
#
# Un lieu à bloc `artisan_legende` abrite un artisan qui travaille TOUTE pièce APPORTÉE de ses
# familles, même sans recette (fouets des Furies, dons de personnages) :
#
#   artisan_legende = {
#     familles: ["arme", "armure_metal"],   # `categorie` ou `sous_categorie` de la pièce, tag, son id
#                                           # (`item:…`, pièce sans tag de matière), OU "bijou" (`est_bijou`)
#     quete: "quete:…",                     # l'épreuve : son comptoir n'ouvre qu'après (absent = ouvert) ;
#                                           # une LISTE = l'une OU l'autre suffit (épreuve à deux issues)
#     metier: "grand_arsenal",              # tour de main : matières acceptées sans tag `fabrication_*`
#     reserve: ["item:fer", …],             # matières qu'il fournit (vendues, inépuisables)
#     sujet, rumeurs: {rumeur, region, exact}   # 🔎 Se renseigner (mode `legendes`)
#   }
#
# Tout le reste est le SUR-MESURE ordinaire (utils/commande.py, routers/commande.py) : mêmes
# plafonds, familles, prix, délai, retouche. Trois différences :
# - le catalogue est ce que le groupe PORTE, jamais ce que l'artisan sait refaire ;
# - la pièce apportée est OBLIGATOIRE (il ne fabrique rien de neuf) ;
# - il demande une OFFRANDE : une matière ou une dépouille de rareté ≥ celle de la pièce confiée,
#   consommée, sans effet sur l'objet.
#
# Le doc `lieu:*` n'a ni recette, ni rayon, ni besoins : ce n'est pas un magasin du marché.
# `vue_atelier` en donne une COPIE de travail (métier + réserve), à ne JAMAIS sauver.

import copy

from models import character_stats
from utils import commande, marche, quetes
from utils.characters import item_ref_id

CHAMP = "artisan_legende"
NIVEAUX_RUMEUR = ("rumeur", "region", "exact")
# Une pièce de la réserve par matière suffirait (COMMANDE_QUANTITE_MAX) : large par sûreté.
QTE_RESERVE = 99
RARETE_PAR_DEFAUT = "commun"
FAMILLE_BIJOU = "bijou"
SLOTS_BIJOU = frozenset({"cou", "anneau_1", "anneau_2"})


def bloc(lieu_doc: dict | None) -> dict | None:
	"""Le bloc `artisan_legende` de ce lieu, ou None (lieu ordinaire, bloc sans famille)."""
	b = (lieu_doc or {}).get(CHAMP)
	return b if isinstance(b, dict) and b.get("familles") else None


def epreuves(lieu_doc: dict | None) -> list:
	"""Les quêtes qui ouvrent son comptoir : `quete` (chaîne, ou liste d'issues dont UNE suffit)."""
	q = (bloc(lieu_doc) or {}).get("quete")
	return [q] if isinstance(q, str) and q else [i for i in q or [] if i]


def ouvert(character: dict | None, lieu_doc: dict | None) -> bool:
	"""L'artisan travaille-t-il pour ce personnage ? Une de ses épreuves doit être réussie."""
	ids = epreuves(lieu_doc)
	return bool(bloc(lieu_doc)) and (not ids or any(quetes.quete_reussie(character, i) for i in ids))


def vue_atelier(lieu_doc: dict) -> dict:
	"""Copie de travail du lieu pour le circuit de commande : métier et réserve de l'artisan.
	⚠️ Jamais persistée — `routers/commande._consommer` ne sauve pas ce lieu."""
	b = bloc(lieu_doc) or {}
	vue = copy.deepcopy(lieu_doc)
	vue["categorie"] = b.get("metier") or lieu_doc.get("categorie")
	vue["stock_vente"] = [{"item_id": i, "qty": QTE_RESERVE} for i in b.get("reserve") or []]
	vue["stock_matieres"] = {}
	return vue


# ── Ce qu'on peut lui confier ───────────────────────────────────────────────────

def est_bijou(item_doc: dict | None) -> bool:
	"""Un bijou : `sous_categorie` écrite « bijou », sinon une pièce de cou ou de doigt SANS matériau d'armure
	(la plupart des bijoux en base n'ont que leur slot ; une écharpe est `armure_tissu`)."""
	doc = item_doc or {}
	if doc.get("sous_categorie") == FAMILLE_BIJOU:
		return True
	return (doc.get("categorie") == "armure" and bool(SLOTS_BIJOU & set(doc.get("slots") or []))
			and not set(commande.TAGS_MATERIAU_ARMURE) & set(doc.get("tags") or []))


def travaille(b: dict | None, item_doc: dict | None) -> bool:
	"""Cette pièce est-elle de ses familles, et se façonne-t-elle ?"""
	doc = item_doc or {}
	familles = set((b or {}).get("familles") or [])
	siennes = {doc.get("categorie"), doc.get("sous_categorie") or None, doc.get("_id")} | set(doc.get("tags") or []) | ({FAMILLE_BIJOU} if est_bijou(doc) else set())
	return (bool(familles & (siennes - {None}))
			and marche.est_personnalisable(doc))


def catalogue(lieu_doc: dict, porteurs, get_doc_fn) -> list:
	"""Item_ids (objets de BASE, triés) que le groupe porte et qu'il accepte de reprendre. Une
	variante compte pour son base : c'est la retouche ordinaire (`commande.exemplaire_base`)."""
	b = bloc(lieu_doc)
	if not b:
		return []
	vus, sortie = set(), set()
	for porteur in porteurs or ():
		for ref in (porteur or {}).get("inventaire") or []:
			rid = item_ref_id(ref)
			if not rid or rid in vus:
				continue
			vus.add(rid)
			doc = get_doc_fn(rid)
			if not doc:
				continue
			base_id = (doc.get("fabrication") or {}).get("base_item") or rid
			if travaille(b, doc if base_id == rid else get_doc_fn(base_id)):
				sortie.add(base_id)
	return sorted(sortie)


# ── L'offrande ──────────────────────────────────────────────────────────────────

def rarete_de(item_doc: dict | None) -> str:
	r = (item_doc or {}).get("rarete")
	return r if r in character_stats.MULT_RARETE else RARETE_PAR_DEFAUT


def rang(item_doc: dict | None) -> int:
	"""Position de la rareté dans l'échelle (`MULT_RARETE` EST l'échelle, aucun ordre recopié)."""
	echelle = sorted(character_stats.MULT_RARETE, key=lambda r: character_stats.MULT_RARETE[r])
	return echelle.index(rarete_de(item_doc))


def offrande_admise(offre_doc: dict | None, piece_doc: dict | None) -> bool:
	"""Une matière ou une dépouille, au moins aussi rare que la pièce CONFIÉE (la variante
	portée, pas son base : une pièce déjà anoblie demande davantage)."""
	return (bool(offre_doc) and marche.est_intermediaire(offre_doc)
			and rang(offre_doc) >= rang(piece_doc))


def offrandes(porteurs, get_doc_fn) -> list:
	"""Tout ce qui PEUT être offert, sacs du groupe : `[{porteur, index, item_id, rang}]`, de la
	moins rare à la plus rare — le client n'en montre que ce que la pièce choisie admet."""
	docs, sortie = {}, []
	for porteur in porteurs or ():
		for index, ref in enumerate((porteur or {}).get("inventaire") or []):
			rid = item_ref_id(ref)
			if not rid:
				continue
			if rid not in docs:
				docs[rid] = get_doc_fn(rid)
			if marche.est_intermediaire(docs[rid]):
				sortie.append({"porteur": porteur.get("_id") or "", "index": index,
							   "item_id": rid, "rang": rang(docs[rid])})
	return sorted(sortie, key=lambda o: (o["rang"], (docs[o["item_id"]] or {}).get("nom") or ""))


def offrande_choisie(porteurs, choix, get_doc_fn) -> dict | None:
	"""L'offrande désignée par `{porteur, index, item_id}`, en entrée d'`emplacements_fournis`
	(retirable par `commande.retirer_fournitures`), ou None si la position ne la porte plus."""
	if not isinstance(choix, dict) or not choix.get("item_id"):
		return None
	e = commande.exemplaire_base(porteurs, choix["item_id"], choix, None)
	return dict(e, cle="offrande") if e else None


# ── Rumeurs (🔎 Se renseigner) ──────────────────────────────────────────────────

def sujet(lieu_doc: dict | None) -> str:
	return (bloc(lieu_doc) or {}).get("sujet") or (lieu_doc or {}).get("label") or "Un artisan de légende"


def texte_rumeur(lieu_doc: dict | None, niveau: str) -> str | None:
	"""La rumeur écrite de ce niveau de précision, ou None."""
	return ((bloc(lieu_doc) or {}).get("rumeurs") or {}).get(niveau)
