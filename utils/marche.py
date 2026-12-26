# utils/marche.py
# Logique pure du marché : marchandage (Cha vs Cha), fourchette de prix, dépeçage des
# carcasses par espèce, et conversion de ce qu'un lieu achète en stock vendable via les
# recettes (`recette:*`). Les endpoints (routers/user.py) persistent ; ces helpers ne
# sauvegardent jamais (ils mutent les docs en place, comme grant_xp/credit_character).

import os
import random
import time
from collections import Counter

from db.config import get_doc, find_docs, save_doc
from models import character_stats
from utils import fabrication
from utils import filtres_boutique
from utils import images_relais
from utils import montures
from utils import recits
from utils.characters import (
	resolve_item_ref,
	money_to_cuivre, cuivre_to_purse,
	item_sous_categorie, item_sale_price_cuivre, valeur_entry_to_cuivre,
	lieu_label,
)


def _clamp(x, lo, hi):
	return max(lo, min(hi, x))


# Champs du doc item utiles à la fiche/comparaison côté client (mêmes clés que la fiche
# de l'inventaire perso). Attachés aux lignes vente/achat du marchand pour qu'un clic
# affiche la même fiche (`nom`/`icon`/`poids` sont déjà portés par la ligne, poids =
# instance pour la vente → on ne les réécrase pas ici).
_FICHE_ITEM_KEYS = (
	"categorie", "sous_categorie", "rarete", "tags", "portee", "restriction", "slots", "effets",
	# `deux_mains` : occupe les DEUX mains à l'équipement (cf. equip_item) — la fiche l'affiche.
	"deux_mains",
	# `magies` = écoles enseignées, posé sur les seuls grimoires par resolve_item_ref.
	"bonus", "magies",
	"bonus_pa", "bonus_pv", "bonus_pm", "bonus_cc", "bonus_cd", "bonus_crit", "bonus_crit_degats",
	"bonus_degats", "bonus_degats_dice", "bonus_initiative", "bonus_malus_depl",
	# `bonus_desamorcage` : outil de crochetage (utils/pieges.py) — la fiche dit son usage et son bonus.
	"bonus_desamorcage",
	# `description` : texte libre de l'objet (manuscrit, traité, recueil du scriptorium…) —
	# sans elle, la fiche marchand n'affichait AUCUN texte d'objet, même pour un livre qu'on
	# s'apprête à acheter. `carte` : bout de carte d'un livre_carte (mêmes clés que
	# `quetes._carte_chasse`), pour le bouton 🗺️ générique de la fiche.
	# ⚠️ Retirés des lignes d'ACHAT d'un livre de contenu (`resolve_stock_vente`) : c'est ce
	# qu'on paie, il ne se lit pas en vitrine.
	"description", "carte",
	# `images` : planche et illustrations d'un livre (`livres_images.images_de`, posées par
	# resolve_item_ref) — retirées elles aussi d'un livre de contenu scellé.
	"images",
)


def ingredients_sorts_monde() -> frozenset:
	"""Items cités par un sort (`filtres_boutique.ingredients_sorts`) : une lecture de contenu
	mémoïsée par process (`find_docs` sur un type de contenu), à faire UNE fois par liste."""
	return filtres_boutique.ingredients_sorts(find_docs({"type": "sort"}, fields=["_id", "composants"]) or [])


def items_issus_trophee() -> frozenset:
	"""`item:*` produits par au moins une recette à TROPHÉE (`est_recette_trophee`) : pastille
	« 🔨 Trophée » du panneau marchand. Lu sur `_get_recipe_map` (mémoïsée par process, vidée
	par `reset_prix_cache`)."""
	return frozenset(oid for oid, rs in _get_recipe_map().items()
					 if any(est_recette_trophee(r) for r in rs))


def fiche_item_fields(item: dict) -> dict:
	"""Sous-ensemble des champs d'un doc item nécessaires à la fiche/comparaison client."""
	return {k: item[k] for k in _FICHE_ITEM_KEYS if k in (item or {})}


# ── Monnaie ─────────────────────────────────────────────────────────────────────

def debit_character(character: dict, cuivre: int) -> dict | None:
	"""Retire `cuivre` de la bourse du personnage (mute en place, NE SAUVEGARDE PAS).
	Renvoie la bourse mise à jour, ou None si les fonds sont insuffisants."""
	cout = max(0, int(cuivre or 0))
	total = money_to_cuivre(character)
	if cout > total:
		return None
	purse = cuivre_to_purse(total - cout)
	character["or"]     = purse["or"]
	character["argent"] = purse["argent"]
	character["cuivre"] = purse["cuivre"]
	return purse


# ── Marchandage ─────────────────────────────────────────────────────────────────

def merchant_cha(lieu_doc: dict) -> int:
	"""Cha du marchand : champ `cha` du lieu s'il est posé, sinon le défaut par
	catégorie de lieu (`CHA_MARCHAND_PAR_CATEGORIE`), sinon le global `CHA_MARCHAND`."""
	lieu_doc = lieu_doc or {}
	if lieu_doc.get("cha") is not None:
		return int(lieu_doc.get("cha") or 0)
	cat = lieu_doc.get("categorie")
	return int(character_stats.CHA_MARCHAND_PAR_CATEGORIE.get(cat, character_stats.CHA_MARCHAND))


def prix_range_cuivre(item_doc: dict, ref=None) -> tuple[int, int]:
	"""(min, max) en cuivre. Si `valeur` porte ≥2 bornes → min/max de ces bornes ;
	sinon min = **coût de revient** (`cout_production_cuivre` : dérivé poids/rareté pour les
	matières brutes, propagé via les recettes × MARGE_TRANSFO pour les produits transformés)
	et max = min × PRIX_MAX_FACTEUR."""
	valeur = (item_doc or {}).get("valeur")
	if isinstance(valeur, (list, tuple)) and len(valeur) >= 2:
		bornes = [valeur_entry_to_cuivre(e) for e in valeur]
		bornes = [b for b in bornes if b > 0]
		if len(bornes) >= 2:
			return min(bornes), max(bornes)
	item_id = (item_doc or {}).get("item") or (item_doc or {}).get("_id")
	pmin = cout_production_cuivre(item_id, item_doc, ref)
	pmax = max(pmin, round(pmin * character_stats.PRIX_MAX_FACTEUR))
	return pmin, pmax


# ── Coût de revient propagé (chaînes de transformation) ───────────────────────────
# Le prix d'un produit reflète le coût de ses ingrédients (récursif via les recettes)
# × MARGE_TRANSFO par étape → les objets issus de transformations successives sont bien
# plus chers que les matières brutes. Caches process-lifetime, vidés par reset_prix_cache().
_recipe_map: dict | None = None   # objet_final_item_id → [recettes le produisant]
_cout_memo: dict[str, int] = {}
_marche_map: dict | None = None   # {"besoins": {cat: set}, "feuilles": set} dérivé des recettes
_recettes_all: list | None = None          # toutes les recettes (UNE lecture par process)
_recettes_par_lieu: dict | None = None     # lieu_categorie → [recettes]
# Fusion des catégories (magasins de niveau supérieur) : résolution et liste de recettes
# fusionnée, mémoïsées par catégorie. ⚠️ Vidées par reset_prix_cache() comme les autres —
# c'est ce qui rend `LIEU_CATEGORIES_FUSION` réglable à chaud depuis /admin.
_categories_incluses_memo: dict[str, tuple] = {}
_recettes_fusion_memo: dict[str, list] = {}
# Portée géographique des recettes (spécialités de terroir) : index PARALLÈLES aux précédents,
# peuplés par les seules recettes portant `lieu_portee`, et chaîne d'ancêtres d'un lieu.
# ⚠️ Le mémo d'ancêtres n'est pas un confort : `lieu:` n'est PAS dans `_CACHEABLE_PREFIXES`
# (db/config.py), donc chaque remontée serait un aller-retour HTTP — et la nuit d'auberge
# tique toutes les boutiques de la cité, plusieurs fois chacune.
_marche_map_portee: dict | None = None     # {lieu_portee: {"besoins"/"produits": {cat: set}}}
_recettes_par_portee: dict | None = None   # {lieu_portee: {lieu_categorie: [recettes]}}
_portees_memo: dict[str, tuple] = {}       # lieu_id → (lui-même, parent, grand-parent…)
_cite_memo: dict[str, dict | None] = {}  # lieu_id → doc de sa cité (`lieu_parent`), plafond des récits
_cles_consommees_memo: set | None = None   # toutes les clés matières consommées, portées comprises
# Matière/demi-produit vs pièce finie, dérogation comprise (cf. `item_commandable`).
_commandable_memo: dict[str, bool] = {}    # item_id → peut figurer au catalogue de commande
# Univers des matières de sur-mesure (cf. `matieres_fabrication`).
_matieres_fab_memo: list | None = None     # ids des items porteurs d'un bloc `fabrication`
# Recettes à TROPHÉE (cf. `est_recette_trophee`) : hors du tick, servies à la commande seule.
_recettes_trophee: dict | None = None      # lieu_categorie → [recettes à trophée]


def reset_prix_cache() -> None:
	"""Vide les caches de coût de revient (à appeler quand recettes/items/MARGE changent)."""
	global _recipe_map, _marche_map, _recettes_all, _recettes_par_lieu, _image_route_memo
	global _marche_map_portee, _recettes_par_portee, _cles_consommees_memo
	global _matieres_fab_memo, _recettes_trophee
	_cles_consommees_memo = None
	_recettes_trophee = None
	_recipe_map = None
	_marche_map = None
	_recettes_all = None
	_recettes_par_lieu = None
	_marche_map_portee = None
	_recettes_par_portee = None
	_image_route_memo = {}
	_cout_memo.clear()
	_categories_incluses_memo.clear()
	_recettes_fusion_memo.clear()
	_portees_memo.clear()
	_cite_memo.clear()
	from utils import renom    # paresseux : renom importe ce module
	renom.reset()
	# ⚠️ Sans cette ligne, poser le tag `commandable` sur un item depuis /admin resterait
	# sans effet jusqu'au redémarrage du process — le symptôme le plus coûteux à diagnostiquer
	# de toute la chaîne (même piège que l'import de recette avant l'ajout de `_recettes_all`).
	_commandable_memo.clear()
	# ⚠️ Même raison : sans elle, écrire un bloc `fabrication` depuis /admin/table n'ouvrirait
	# la matière au sur-mesure qu'au prochain redémarrage.
	_matieres_fab_memo = None


def _all_recettes() -> list:
	"""Toutes les recettes, lues UNE fois par process (vidé par reset_prix_cache).
	Source unique des trois index dérivés (`_recipe_map`, `_marche_map`, `lieu_recettes`) :
	ils étaient déjà des caches process, `lieu_recettes` était le seul à refaire un
	`find_docs` non indexé à chaque vente/achat."""
	global _recettes_all
	if _recettes_all is None:
		_recettes_all = find_docs({"type": "recette"}) or []
	return _recettes_all


# ── Matière / demi-produit vs pièce finie ───────────────────────────────────────
# Ces deux prédicats vivent ICI et non dans `utils/commande.py` pour une raison précise :
# le mémo doit être vidé par `reset_prix_cache()`, et `marche` ne peut pas importer
# `commande` (qui l'importe déjà). C'est aussi ce module qui porte le vocabulaire « matière
# vs produit » (`besoins` / `produits` / `feuilles`).

TAG_COMMANDABLE = "commandable"


def est_intermediaire(item_doc) -> bool:
	"""Cet objet est-il une MATIÈRE ou un DEMI-PRODUIT ? Pur, doc en main, **sans dérogation**.

	C'est le prédicat du SUR-MESURE : on ne façonne pas une hampe ou un lingot à la demande,
	même si une dérogation l'a remis au catalogue de commande. Le fait brut, pas la politique.

	⚠️ Ne pas confondre avec `item_commandable`, qui porte la dérogation. Les fusionner
	rouvrirait le sur-mesure sur les pièces dérogées."""
	return (item_doc or {}).get("categorie") in character_stats.CATEGORIES_INTERMEDIAIRES


TAG_PERSONNALISABLE = "personnalisable"
TAG_NON_PERSONNALISABLE = "non_personnalisable"
# Tags qui FERMENT le sur-mesure. `piege` : la compétence de pose consomme l'objet par son
# `_id` EXACT (`pose_piege.item`) — une variante sur mesure ne pourrait plus être posée.
TAGS_NON_PERSONNALISABLES = frozenset({TAG_NON_PERSONNALISABLE, "piege"})


def est_personnalisable(item_doc) -> bool:
	"""Cette pièce peut-elle être façonnée SUR MESURE ? Pur, doc en main. SOURCE UNIQUE du
	sur-mesure côté OBJET (drapeau du catalogue et garde de `routers/commande`).

	Dans l'ordre, le premier qui répond tranche :
	1. une MATIÈRE ou un DEMI-PRODUIT ne l'est jamais (`est_intermediaire`) — aucun tag n'y
	   déroge, pas plus que `commandable` ;
	2. tag `non_personnalisable` ou `piege` ⇒ non ;
	3. tag `personnalisable` ⇒ oui, dérogation aux listes ci-dessous (grimoire de pacte
	   enluminé, écrit renforcé d'encre magique) ;
	4. `categorie` dans `CATEGORIES_NON_PERSONNALISABLES` ou `sous_categorie` (écrite) dans
	   `SOUS_CATEGORIES_NON_PERSONNALISABLES` ⇒ non — réglables depuis /admin.

	⚠️ Indépendant de `item_commandable` : un grimoire reste au CATALOGUE de commande."""
	doc = item_doc or {}
	if est_intermediaire(doc):
		return False
	tags = set(doc.get("tags") or [])
	if tags & TAGS_NON_PERSONNALISABLES:
		return False
	if TAG_PERSONNALISABLE in tags:
		return True
	return not (doc.get("categorie") in character_stats.CATEGORIES_NON_PERSONNALISABLES
				or doc.get("sous_categorie") in character_stats.SOUS_CATEGORIES_NON_PERSONNALISABLES)


def item_commandable(item_id: str, item_doc: dict | None = None) -> bool:
	"""Cet objet peut-il figurer au CATALOGUE de commande d'un artisan ?

	Faux pour une matière ou un demi-produit — l'Arsenal de Lutèce proposait « Hampe »,
	« Cuir » et « Acier plissé » à côté de ses armes —, **sauf dérogation** par le tag
	`commandable` posé sur le doc item.

	Mémoïsé : `lieu_prend_commandes` interroge chaque produit du lieu à chaque rendu de
	`/play` (jusqu'à 144 au grand arsenal). Le mémo est vidé par `reset_prix_cache()`, que
	l'écriture d'un doc `item` déclenche déjà (`main._TYPES_PRIX`) — poser le tag depuis
	`/admin/table` prend donc effet sans redémarrage.

	⚠️ Un item introuvable rend **False** : `_catalogue_vue` le sauterait de toute façon
	(`resolve_item_ref` ne le résout pas), et le compter rendrait `lieu_prend_commandes` vrai
	pour une boutique dont le catalogue s'affiche ensuite vide."""
	if not item_id:
		return False
	if item_id not in _commandable_memo:
		doc = item_doc if (item_doc is not None and (item_doc.get("_id") == item_id
													 or item_doc.get("item") == item_id)) \
			else get_doc(item_id)
		_commandable_memo[item_id] = bool(doc) and (
			not est_intermediaire(doc) or TAG_COMMANDABLE in (doc.get("tags") or []))
	return _commandable_memo[item_id]


def matieres_fabrication() -> list:
	"""Tous les items du monde qui apportent quelque chose à une pièce sur mesure, triés.

	C'est l'UNIVERS des matières possibles, pas une liste par lieu : qui a le droit d'entrer
	dans quelle pièce reste la décision de `commande.matiere_acceptee` (métier de la maison OU
	tag `fabrication_<famille>`). Ici on ne retient que le fait brut — le doc porte un bloc
	`fabrication` qui apporte un nom ou des modificateurs (`fabrication.apporte`).

	C'est ce qui permet de proposer une matière que NI le rayon NI les sacs n'ont : le joueur
	la commande quand même, la commande naît `en_attente_materiaux`, et « Relancer » la reprend
	quand il revient avec (§7 cas C).

	⚠️ UNE lecture par process, projetée sur deux champs (même idiome que l'index des grimoires
	de `/admin`) : l'univers se compte en dizaines d'items sur plus de mille. Vidé par
	`reset_prix_cache()`, que l'écriture d'un doc `item` déclenche déjà (`main._TYPES_PRIX`)."""
	global _matieres_fab_memo
	if _matieres_fab_memo is None:
		docs = find_docs({"type": "item"}, fields=["_id", "fabrication"]) or []
		_matieres_fab_memo = sorted(d["_id"] for d in docs
									if d.get("_id") and fabrication.apporte(d))
	return _matieres_fab_memo


def est_sur_commande(recette: dict) -> bool:
	"""Recette générée par une commande sur mesure (`utils/fabrication.py`) plutôt qu'authorée.

	⚠️ Elle est une recette NORMALE pour le PRIX (`_get_recipe_map` la garde : le coût de la
	variante doit pouvoir dériver de ses intrants) et une non-recette pour la PRODUCTION
	(`_get_marche_map`, `lieu_recettes` la sautent). Sans cette coupure, chaque variante
	commandée par un joueur entrerait dans `besoins`/`produits`/`feuilles` de sa catégorie :
	toutes les forges du monde se mettraient à la fabriquer d'elles-mêmes au tick, et chacun
	de ses intrants deviendrait une feuille auto-approvisionnée, donc achetable au comptoir
	(cf. `appro_leaves_categorie`). Le recalcul global de `feuilles = inputs − outputs`
	risquerait en prime de transformer une matière en FAUSSE FEUILLE, ce qui gèle en silence
	toutes les recettes qui la citent."""
	return bool((recette or {}).get(fabrication.CLE_SUR_COMMANDE))


CLE_TROPHEE = "trophee"


def cles_trophee(recette: dict) -> set:
	"""Clés des intrants marqués `trophee: true` dans `matieres_premieres` — la pièce de
	monstre (`item:minotaure_tete`) que SEUL le client apporte. Vide pour une recette
	ordinaire, et pour la forme mono-entrée historique."""
	mp = (recette or {}).get("matieres_premieres")
	if not isinstance(mp, list):
		return set()
	return {e.get("item") or e.get("sous_categorie") for e in mp
			if isinstance(e, dict) and e.get(CLE_TROPHEE) and (e.get("item") or e.get("sous_categorie"))}


def est_recette_trophee(recette: dict) -> bool:
	"""Recette à TROPHÉE : un intrant au moins ne s'obtient qu'en abattant la bête.

	Elle est une recette normale pour le PRIX (`_get_recipe_map` la garde) et pour le
	CATALOGUE (son produit entre dans `produits` : la maison prend commande de la pièce et la
	rachète). Elle n'est PAS une recette de production :
	- hors de `besoins`/`feuilles` — sinon le trophée deviendrait une feuille LIVRÉE, donc
	  achetable au comptoir (`approvisionner`), et la maison l'achèterait au joueur ;
	- hors de `lieu_recettes` — sinon le tick cuirait la pièce de lui-même avec ce qu'il
	  aurait reçu. Servie à la commande par `recettes_trophee_lieu`, et le trophée n'y vient
	  que du sac de l'expédition (`commande.sourcer`, `trophees`)."""
	return bool(cles_trophee(recette))


def _get_recipe_map() -> dict:
	"""Construit (une fois) la table objet_final_item_id → liste de recettes le produisant.

	⚠️ Les recettes `sur_commande` y sont INCLUSES à dessein — c'est le seul des trois index
	qui les garde (cf. `est_sur_commande`)."""
	global _recipe_map
	if _recipe_map is None:
		m: dict[str, list] = {}
		for r in _all_recettes():
			oid = objet_final_item_id(r.get("objet_final", ""))
			if oid:
				m.setdefault(oid, []).append(r)
		_recipe_map = m
	return _recipe_map


# ── Besoins marchands & feuilles d'appro (dérivés des recettes) ───────────────────
# Les recettes (`recette:*`, champ `lieu_categorie` + matières d'entrée) sont la source
# unique de vérité : ce qu'un métier achète au joueur = ce que ses recettes consomment ;
# les matières « feuilles » à auto-approvisionner = les entrées qu'aucune recette ne
# produit (hors `carcasse`, qui est du loot joueur). Remplace les ex-world-vars
# ACHAT_SOUS_CAT_PAR_LIEU et APPRO_MATIERES_PAR_LIEU. Cache vidé par reset_prix_cache().

def _get_marche_map() -> dict:
	"""Construit (une fois) depuis toutes les recettes :
	{"besoins": {lieu_categorie: set(clés matières consommées — sous_cat ou item id)},
	 "produits": {lieu_categorie: set(item_id produits)},
	 "feuilles": set(clés matières sans recette productrice, hors carcasse)}.

	⚠️ Une recette PORTÉE (`lieu_portee` : spécialité de terroir) n'alimente PAS `besoins` ni
	`produits` — elle va dans l'index parallèle `_marche_map_portee`, sinon toute boulangerie
	du monde se mettrait à acheter du vin pour un coq au vin qu'elle ne peut pas cuire.
	`feuilles`, en revanche, RESTE GLOBAL et se calcule sur les entrées et sorties de TOUTES
	les recettes : c'est ce qui fait qu'une matière que seule une recette portée consomme est
	bien reconnue comme feuille (personne ne la produit), et qu'un plat de terroir n'en est
	pas une (une recette le produit, fût-elle portée)."""
	global _marche_map, _marche_map_portee
	if _marche_map is None:
		besoins: dict[str, set] = {}
		produits: dict[str, set] = {}
		portee: dict[str, dict] = {}
		outputs: set = set()
		inputs_all: set = set()
		for r in _all_recettes():
			# ⚠️ Une recette de commande sur mesure n'entre dans AUCUN des quatre ensembles :
			# ni `besoins` (le lieu n'achète pas les intrants d'une pièce unique), ni
			# `produits` (il ne la fabrique pas de lui-même), ni `feuilles` (le calcul global
			# inputs−outputs en serait faussé). Cf. `est_sur_commande`.
			if est_sur_commande(r):
				continue
			cat = r.get("lieu_categorie")
			scopes = portees_recette(r)
			cibles = ([portee.setdefault(s, {"besoins": {}, "produits": {}}) for s in scopes]
					  if scopes else [{"besoins": besoins, "produits": produits}])
			outputs.add(r.get("objet_final"))
			if cat:
				for cible in cibles:
					cible["produits"].setdefault(cat, set()).add(
						objet_final_item_id(r.get("objet_final", "")))
			# ⚠️ Recette à trophée : son produit seulement — aucun de ses intrants n'est un
			# besoin de la catégorie ni une feuille (cf. `est_recette_trophee`).
			if est_recette_trophee(r):
				continue
			for (cle, _qm) in recette_matieres(r):
				if not cle:
					continue
				inputs_all.add(cle)
				if cat:
					for cible in cibles:
						cible["besoins"].setdefault(cat, set()).add(cle)
		# Une clé item-ref est « produite » si une recette a cet item pour objet_final.
		outputs_ids = {objet_final_item_id(o) for o in outputs if o}
		feuilles = {k for k in inputs_all
					if k not in outputs and k not in outputs_ids} - {"carcasse"}
		# ⚠️ La SENTINELLE (`_marche_map`) se publie EN DERNIER : des endpoints tournent en
		# threadpool, un autre fil qui la voit posée doit trouver l'index des portées déjà là.
		_marche_map_portee = portee
		_marche_map = {"besoins": besoins, "produits": produits, "feuilles": feuilles}
	return _marche_map


def _get_marche_map_portee() -> dict:
	"""Index parallèle des recettes PORTÉES : {lieu_portee: {"besoins"/"produits": {cat: set}}}.
	Bâti dans la même passe que `_get_marche_map` (une seule lecture des recettes)."""
	if _marche_map_portee is None:
		_get_marche_map()
	return _marche_map_portee or {}


def categories_incluses(categorie: str) -> tuple:
	"""La catégorie elle-même PUIS celles qu'elle inclut (`LIEU_CATEGORIES_FUSION`) — le
	magasin de niveau supérieur, qui sait tout faire de ses métiers réunis.

	Résolution TRANSITIVE (une grande maison peut en inclure une autre), dédoublonnée, à
	l'ORDRE STABLE et la catégorie propre en tête : plusieurs appelants départagent les
	ex æquo par « le premier gagne », et c'est le métier du lieu qui doit gagner.

	⚠️ Parcours itératif avec `vus` : la table est éditable à chaud depuis /admin, une
	inclusion circulaire ne doit pas faire boucler le premier tick venu.

	⚠️ La fusion se résout ICI, À LA LECTURE — `_get_marche_map` et `_recettes_par_lieu`
	restent indexés sur la valeur LITTÉRALE de `recette.lieu_categorie`. Aucune recette
	n'est dupliquée en base et changer la table ne demande rien d'autre qu'un
	`reset_prix_cache()`."""
	if not categorie:
		return ()
	if categorie not in _categories_incluses_memo:
		table = character_stats.LIEU_CATEGORIES_FUSION
		ordre, vus, a_visiter = [], {categorie}, [categorie]
		while a_visiter:
			cat = a_visiter.pop(0)
			ordre.append(cat)
			for incluse in table.get(cat, ()):
				if incluse and incluse not in vus:
					vus.add(incluse)
					a_visiter.append(incluse)
		_categories_incluses_memo[categorie] = tuple(ordre)
	return _categories_incluses_memo[categorie]


def besoins_categorie(categorie: str) -> list[str]:
	"""Clés matières consommées par les recettes de cette catégorie de lieu (sous-catégories
	et/ou ids d'items référencés directement — ce que le marchand achète au joueur). Liste
	triée, vide si aucune recette. Union sur `categories_incluses` : un grand magasin achète
	tout ce qu'achètent les métiers qu'il réunit."""
	if not categorie:
		return []
	besoins = _get_marche_map()["besoins"]
	return sorted(set().union(*(besoins.get(c, set()) for c in categories_incluses(categorie)))
				  | appro_extra_categorie(categorie))


def appro_extra_categorie(categorie: str) -> set:
	"""Matières livrées à cette catégorie PAR DÉCLARATION (`APPRO_EXTRA`), sans recette qui les
	consomme — les lingots précieux du grand arsenal. Union sur `categories_incluses`, comme
	le reste. Relu à chaque appel (variable de monde réglable à chaud) : rien à vider."""
	if not categorie:
		return set()
	table = character_stats.APPRO_EXTRA or {}
	return set().union(set(), *(set(table.get(c) or ()) for c in categories_incluses(categorie)))


def appro_leaves_categorie(categorie: str) -> list[str]:
	"""Matières « feuilles » (sans recette productrice, hors carcasse) consommées par les
	recettes de cette catégorie → à auto-approvisionner (ex. métaux pour l'armurerie), PLUS
	celles que `APPRO_EXTRA` lui déclare."""
	if not categorie:
		return []
	mm = _get_marche_map()
	besoins = set().union(*(mm["besoins"].get(c, set()) for c in categories_incluses(categorie)))
	return sorted((besoins & mm["feuilles"]) | appro_extra_categorie(categorie))


def produits_categorie(categorie: str) -> set:
	"""Item_ids des biens produits par les recettes de cette catégorie de lieu (union des
	métiers réunis, cf. `categories_incluses`)."""
	if not categorie:
		return set()
	produits = _get_marche_map()["produits"]
	return set().union(*(produits.get(c, set()) for c in categories_incluses(categorie)))


def cles_consommees() -> set:
	"""Toutes les clés matières qu'une recette consomme, quelque part dans le monde — recettes
	PORTÉES comprises (une spécialité de terroir est un débouché comme un autre).

	C'est le seul index INVERSE du marché : tous les autres vont de la catégorie vers les clés,
	celui-ci répond à « quelqu'un, quelque part, sait-il quoi faire de ça ? » sans balayer les
	catégories ni toucher la base. Sert de filtre bon marché au pool de flux d'une cité, qui ne
	doit se remplir que de matières dont un atelier a l'usage. Mémo process, vidé par
	`reset_prix_cache()` comme ses voisins."""
	global _cles_consommees_memo
	if _cles_consommees_memo is None:
		cles = set().union(set(), *_get_marche_map()["besoins"].values())
		for table in _get_marche_map_portee().values():
			cles |= set().union(set(), *(table.get("besoins") or {}).values())
		_cles_consommees_memo = cles
	return _cles_consommees_memo


# ── Portée géographique des recettes (spécialités de terroir) ────────────────────
# Une recette peut porter `lieu_portee` : elle n'est alors cuisinable que par les boutiques
# dont la chaîne d'ancêtres `lieu_parent` remonte jusqu'à ce lieu. Champ ABSENT ⇒ portée
# mondiale, comportement d'avant, aucune migration.
#
# ⚠️ La portée dit OÙ L'ON FABRIQUE, jamais COMBIEN ÇA VAUT : `_get_recipe_map` et
# `_cout_memo` (indexé par item_id NU) restent délibérément globaux. Les scoper rendrait le
# prix d'un objet dépendant du premier lieu qui l'a demandé dans la vie du process, et un
# objet sans recette locale retomberait sur son prix poids/rareté au lieu du coût propagé —
# soit « acheter là où c'est produit, revendre là où ça ne l'est pas », exactement la machine
# à or que `tests/test_appro_comptoir.py::test_aucun_arbitrage_…` verrouille.

def portees_recette(recette: dict) -> tuple:
	"""Les portées d'une recette : `lieu_portee` est un id de lieu OU une LISTE d'ids (une
	arme du Japon : `["lieu:japon", "lieu:tokyo"]` — les pays n'ont pas de parent commun).
	La recette se cuit sous AU MOINS UNE d'elles. Absent / vide ⇒ `()` = portée mondiale."""
	brut = (recette or {}).get("lieu_portee")
	if not brut:
		return ()
	if isinstance(brut, str):
		return (brut,)
	return tuple(dict.fromkeys(s for s in brut if isinstance(s, str) and s))


def portee_recette_ok(recette: dict, lieu_doc: dict) -> bool:
	"""Vrai si la recette peut se cuire sous ce lieu : mondiale, ou l'une de ses portées est
	dans la chaîne d'ancêtres du lieu."""
	scopes = portees_recette(recette)
	return not scopes or bool(set(scopes) & set(portees_lieu(lieu_doc)))


def portees_lieu(lieu_doc: dict, get_doc_fn=None) -> tuple:
	"""Le lieu lui-même PUIS ses ancêtres `lieu_parent`, du plus proche au plus lointain —
	les portées sous lesquelles ce lieu se trouve (boutique → cité → pays).

	⚠️ Mémoïsé par `_id` et vidé par `reset_prix_cache()` : `lieu:` n'est pas mis en cache
	par requête (`db/config.py`), donc chaque remontée est un aller-retour HTTP réel, et la
	nuit d'auberge tique toutes les boutiques de la cité plusieurs fois chacune.

	⚠️ Garde `vus` contre un cycle de parenté (l'éditeur de carte peut en poser un), et
	FAIL-SOFT complet : un doc sans `_id` — les fixtures de tests en sont — rend une chaîne
	vide, donc aucune recette portée, donc le comportement d'avant."""
	lieu_id = (lieu_doc or {}).get("_id")
	if not lieu_id:
		return ()
	if lieu_id not in _portees_memo:
		get_doc_fn = get_doc_fn or get_doc
		ordre, vus = [], set()
		courant = lieu_doc
		# ÉTAL ÉTRANGER d'une foire (`portee_origine`, utils/calendrier.py) : le marchand vient
		# d'ailleurs, ses recettes sont celles de SA région — le lieu lui-même, puis la chaîne
		# de chaque origine (un id ou une liste), au lieu de celle de la cité qui l'accueille.
		origines = lieu_doc.get("portee_origine")
		if origines:
			ordre.append(lieu_id)
			vus.add(lieu_id)
			for oid in ([origines] if isinstance(origines, str) else list(origines)):
				courant = get_doc_fn(oid) if isinstance(oid, str) and oid not in vus else None
				while courant:
					cid = courant.get("_id")
					if not cid or cid in vus:
						break
					vus.add(cid)
					ordre.append(cid)
					parent_id = courant.get("lieu_parent")
					courant = get_doc_fn(parent_id) if parent_id and parent_id not in vus else None
			_portees_memo[lieu_id] = tuple(ordre)
			return _portees_memo[lieu_id]
		while courant:
			cid = courant.get("_id")
			if not cid or cid in vus:
				break
			vus.add(cid)
			ordre.append(cid)
			parent_id = courant.get("lieu_parent")
			courant = get_doc_fn(parent_id) if parent_id and parent_id not in vus else None
		_portees_memo[lieu_id] = tuple(ordre)
	return _portees_memo[lieu_id]


def _cite_du_lieu(lieu_doc: dict, get_doc_fn=None) -> dict | None:
	"""Doc de la cité du lieu (son `lieu_parent` direct), pour le plafond des récits (une
	capitale en expose plus). Mémoïsé par `_id`, vidé par `reset_prix_cache()` (même raison
	que `portees_lieu` : `lieu:` n'est pas en cache de requête). FAIL-SOFT : sans `_id` ni
	parent (fixtures), ou base injoignable, None."""
	lieu_id = (lieu_doc or {}).get("_id")
	parent_id = (lieu_doc or {}).get("lieu_parent")
	if not lieu_id or not parent_id:
		return None
	if lieu_id not in _cite_memo:
		try:
			_cite_memo[lieu_id] = (get_doc_fn or get_doc)(parent_id)
		except Exception:
			return None
	return _cite_memo[lieu_id]


def recit_refuse(lieu_doc: dict, item_doc: dict | None, resolve_fn=None) -> bool:
	"""Ce lieu refuse-t-il ce récit historique (plafond de titres atteint, ou titre déjà en
	rayon) ? False pour tout objet qui n'est pas un récit, et pour une catégorie sans plafond
	— sans lire la cité. Pour le flux entrant hors fabrication (`echanges_cite`)."""
	if not recits.est_recit(item_doc):
		return False
	cat = (lieu_doc or {}).get("categorie")
	if cat not in character_stats.RECITS_PLAFOND and cat not in character_stats.RECITS_PLAFOND_CAPITALE:
		return False
	item_id = (item_doc or {}).get("item") or (item_doc or {}).get("_id")
	plafond_lieu = recits.plafond(lieu_doc, _cite_du_lieu(lieu_doc))
	titres = recits.titres_en_rayon(lieu_doc, resolve_fn or resolve_item_ref)
	return not recits.admis(item_id, titres, plafond_lieu)


def _recettes_portees() -> dict:
	"""Index des recettes PORTÉES : {lieu_portee: {lieu_categorie: [recettes]}}. Bâti dans la
	même passe que l'index par catégorie de `lieu_recettes` (une seule lecture des recettes)."""
	if _recettes_par_portee is None:
		lieu_recettes("__amorce__")   # bâtit les deux index d'un coup
	return _recettes_par_portee or {}


def _cumul_portee(lieu_doc: dict, cle: str, categorie: str | None = None) -> set:
	"""Union, sur toutes les portées du lieu, de `besoins`/`produits` des recettes portées —
	pour la catégorie du lieu ET les métiers qu'elle réunit (la portée compose avec la fusion :
	le Grand Fournil de Lutèce cuit bien une recette `boulangerie` portée par Lutèce)."""
	scopes = portees_lieu(lieu_doc)
	if not scopes:
		return set()
	categorie = categorie if categorie is not None else (lieu_doc or {}).get("categorie")
	if not categorie:
		return set()
	table = _get_marche_map_portee()
	cats = categories_incluses(categorie)
	return set().union(set(), *(table.get(s, {}).get(cle, {}).get(c, set())
								for s in scopes for c in cats))


def besoins_lieu(lieu_doc: dict) -> list[str]:
	"""`besoins_categorie` du lieu, PLUS les intrants des recettes portées sous lesquelles il
	se trouve. C'est ce que CE marchand-ci achète au joueur."""
	lieu_doc = lieu_doc or {}
	base = set(besoins_categorie(lieu_doc.get("categorie")))
	return sorted(base | _cumul_portee(lieu_doc, "besoins"))


def produits_lieu(lieu_doc: dict) -> set:
	"""`produits_categorie` du lieu, PLUS les biens de ses recettes portées."""
	lieu_doc = lieu_doc or {}
	return produits_categorie(lieu_doc.get("categorie")) | _cumul_portee(lieu_doc, "produits")


def appro_leaves_lieu(lieu_doc: dict) -> list[str]:
	"""Feuilles à auto-approvisionner pour CE lieu — portée comprise. C'est par là qu'une
	matière propre à une spécialité de terroir (le vin d'un coq au vin) est livrée à la
	boutique dans la portée, et à elle seule."""
	lieu_doc = lieu_doc or {}
	besoins = set(besoins_categorie(lieu_doc.get("categorie"))) | _cumul_portee(lieu_doc, "besoins")
	return sorted((besoins & _get_marche_map()["feuilles"])
				  | appro_extra_categorie(lieu_doc.get("categorie")))


def recettes_lieu(lieu_doc: dict) -> list:
	"""Recettes que CE lieu peut cuire : celles de sa catégorie (fusion comprise) PUIS celles
	qui lui sont portées, dans l'ordre des portées (la plus proche d'abord)."""
	lieu_doc = lieu_doc or {}
	categorie = lieu_doc.get("categorie")
	base = lieu_recettes(categorie)
	scopes = portees_lieu(lieu_doc)
	if not scopes or not categorie:
		return base
	table = _recettes_portees()
	cats = categories_incluses(categorie)
	sup, vus = [], {r.get("_id") for r in base}
	for scope in scopes:
		for cat in cats:
			for r in table.get(scope, {}).get(cat, []):
				rid = r.get("_id")
				if rid is not None and rid in vus:
					continue
				if rid is not None:
					vus.add(rid)
				sup.append(r)
	return base + sup if sup else base


def recettes_trophee_lieu(lieu_doc: dict) -> list:
	"""Recettes à TROPHÉE que CE lieu honore à la COMMANDE (jamais au tick) : celles de sa
	catégorie et des métiers qu'elle réunit, la sienne en tête ; une recette portée seulement
	sous sa portée. Cf. `est_recette_trophee`."""
	lieu_doc = lieu_doc or {}
	categorie = lieu_doc.get("categorie")
	if not categorie:
		return []
	if _recettes_trophee is None:
		lieu_recettes("__amorce__")   # bâtit les index d'un coup
	scopes = None
	out = []
	for cat in categories_incluses(categorie):
		for r in (_recettes_trophee or {}).get(cat, []):
			if portees_recette(r):
				scopes = scopes if scopes is not None else set(portees_lieu(lieu_doc))
				if not scopes & set(portees_recette(r)):
					continue
			out.append(r)
	return out


def lieu_produit(lieu_doc: dict, item_doc: dict) -> bool:
	"""True si l'item est un bien que ce lieu **produit** (donc rachetable au joueur).

	⚠️ Une VARIANTE fabriquée sur mesure (`fabrication.base_item`, cf. `utils/fabrication.py`)
	compte comme son objet de BASE. Sa propre recette est `sur_commande`, donc absente de
	`produits_lieu` À DESSEIN — sans ce repli, une pièce commandée chez l'armurier ne pourrait
	être revendue à personne, pas même à l'atelier qui l'a forgée, alors que le modèle dont
	elle dérive s'y rachète. Champ absent ⇒ comportement d'avant à la lettre."""
	item_id = (item_doc or {}).get("item") or (item_doc or {}).get("_id")
	if not item_id:
		return False
	produits = produits_lieu(lieu_doc)
	if item_id in produits:
		return True
	base = ((item_doc or {}).get("fabrication") or {}).get("base_item")
	return bool(base) and base in produits


def est_negociant(lieu_doc: dict | None) -> bool:
	"""« Marchand pur » (utils/negoce.py) : il achète TOUT, sans recette. Catégorie relue dans
	`CATEGORIES_NEGOCE` (variable de monde). Vit ici et non dans `negoce` : `lieu_buys` en a
	besoin et `negoce` importe ce module."""
	cat = (lieu_doc or {}).get("categorie")
	return bool(cat) and cat in character_stats.CATEGORIES_NEGOCE


def est_variante(item_doc: dict | None) -> bool:
	"""Pièce façonnée sur mesure : son doc porte `fabrication.base_item`
	(`fabrication.variante_doc`). Pur, doc en main."""
	bloc = (item_doc or {}).get("fabrication")
	return isinstance(bloc, dict) and bool(bloc.get("base_item"))


# Objets qu'AUCUN marchand ne rachète, négociant compris : la carte d'aventurier atteste une
# inscription, elle ne se revend pas (Auteur, 11/11). La copie partielle du relevé des seuils de Mu
# non plus : c'est elle qui ouvre la route de l'Hekla (lore, « De Mu aux mondes divins »). Absents de
# tout panneau de vente.
SOUS_CATEGORIES_INVENDABLES = frozenset({"carte_aventurier", "releve_des_seuils"})


def item_invendable(item_doc: dict | None) -> bool:
	return (item_doc or {}).get("sous_categorie") in SOUS_CATEGORIES_INVENDABLES


def base_en_rayon(lieu_doc: dict | None, item_doc: dict | None) -> bool:
	"""Une VARIANTE sur mesure (`est_variante`) dont l'objet de BASE figure au rayon du lieu
	(`stock_vente`, quantité quelconque) — le marchand vend le modèle sans forcément le
	produire (recette portée ailleurs, stock hérité) : la pièce façonnée qui en dérive doit
	pouvoir lui être revendue (Auteur, 12/12). Sauf un REVENDEUR (`lieu_revend`) : l'étable
	ne rachète pas le harnachement qu'elle revend. Rachat en bande (`params_vente_lieu`)."""
	if not est_variante(item_doc) or lieu_revend(lieu_doc, item_doc):
		return False
	base = item_doc["fabrication"]["base_item"]
	return any(e.get("item_id") == base for e in (lieu_doc or {}).get("stock_vente") or [])


def lieu_buys(lieu_doc: dict, item_doc: dict) -> bool:
	"""True si le marchand du lieu achète cet item : son id OU sa sous-catégorie ∈ besoins
	(intrants des recettes, item-refs compris) **OU** c'est un bien que le lieu produit
	(rachat à moindre coût). Portée géographique comprise (`besoins_lieu`).
	Un NÉGOCIANT achète tout objet résolu (`est_negociant`) — sauf un `item_invendable`,
	refusé partout : c'est ce qui le retire de tous les panneaux de vente et de `sell_item`."""
	if item_invendable(item_doc):
		return False
	if est_negociant(lieu_doc):
		return bool(item_doc)
	if lieu_produit(lieu_doc, item_doc):
		return True
	if base_en_rayon(lieu_doc, item_doc):
		return True
	besoins = besoins_lieu(lieu_doc)
	item_id = (item_doc or {}).get("item") or (item_doc or {}).get("_id")
	if item_id and item_id in besoins:
		return True
	sc = item_sous_categorie(item_doc)
	return bool(sc) and sc in besoins


# ── Revendeur : l'étable et le harnachement ──────────────────────────────────────
# Une étable n'a aucune recette : elle REVEND le harnachement de monture fabriqué par les
# artisans de sa cité, puisé au flux (`puiser_revente`) et posé directement en RAYON — jamais
# en réserve, elle ne transforme rien. Elle le vend `REVENTE_MAJORATION` × la fourchette de
# l'artisan (`prix_achat_lieu`) : acheter à la source reste moins cher. Elle n'en rachète
# pas au joueur (`lieu_buys` inchangé : ni besoin, ni produit).

def item_revendable(item_doc: dict | None) -> bool:
	"""Objet qui s'équipe sur une monture (un de ses `slots` ∈ `montures.SLOTS_MONTURE`)."""
	return bool(set((item_doc or {}).get("slots") or ()) & set(montures.SLOTS_MONTURE))


def lieu_revend(lieu_doc: dict | None, item_doc: dict | None) -> bool:
	"""Ce lieu revend-il cet objet ? Une étable (`montures.lieu_vend_montures`) et du
	harnachement."""
	return montures.lieu_vend_montures(lieu_doc) and item_revendable(item_doc)


def prix_achat_lieu(lieu_doc: dict | None, item_doc: dict, item_id: str) -> tuple[int, int]:
	"""Fourchette du côté ACHAT (lieu→joueur) chez CE lieu : `prix_range_cuivre`, majorée de
	`REVENTE_MAJORATION` (plancher 1) quand le lieu revend l'objet. Source unique de
	`resolve_stock_vente`, `buy_item` et `marchander` (sens achat) : affiché = appliqué."""
	pmin, pmax = prix_range_cuivre(item_doc, item_id)
	if not lieu_revend(lieu_doc, item_doc):
		return pmin, pmax
	m = max(1.0, float(character_stats.REVENTE_MAJORATION))
	return max(1, int(round(pmin * m))), max(1, int(round(pmax * m)))


def cle_matiere_lieu(categorie: str, item_doc: dict, lieu_doc: dict | None = None) -> str:
	"""Clé sous laquelle cet item entre dans le `stock_matieres` du lieu : son **id** si une
	recette de la catégorie le référence directement (le plus précis gagne, comme
	`stock_cible_pour`), sinon sa sous-catégorie. Limitation assumée : si un même lieu a une
	recette item-ref ET une recette générique sur la même sous-catégorie, l'item référencé
	alimente le bucket spécifique (pas le générique).

	`lieu_doc` OPTIONNEL : fourni, les recettes portées du lieu comptent aussi — sans quoi un
	intrant nommé par une seule spécialité de terroir entrerait sous sa sous-catégorie
	générique et la recette ne le retrouverait jamais. Absent ⇒ comportement d'avant."""
	item_id = (item_doc or {}).get("item") or (item_doc or {}).get("_id")
	besoins = besoins_lieu(lieu_doc) if lieu_doc else besoins_categorie(categorie)
	if item_id and item_id in besoins:
		return item_id
	return item_sous_categorie(item_doc)


def params_vente_lieu(lieu_doc: dict, item_doc: dict, item_id: str, ref=None) -> tuple[int, int, int]:
	"""Paramètres du côté **vente** (joueur→lieu) : `(pmin, pmax, stock)` à passer à
	`prix_marche(..., "vente", stock, cible)`. Source unique pour `_marchand_vendables`,
	`sell_item` et `marchander` (sens vente) → prix affiché/appliqué/marchandé cohérents.
	- **Rachat de ce que le lieu VEND** — bien qu'il produit (`lieu_produit`) **ou** matière
	  qu'il a mise au comptoir (`approvisionner`) : bande plafonnée au coût de revient →
	  `(round(pmin × RACHAT_FACTEUR), pmin)`, stock = qty en rayon (`stock_vente`).
	  Garantit rachat ≤ pmin ≤ prix de vente (le prix d'achat joueur est toujours ≥ pmin).
	- **Intrant brut** (sinon) : fourchette normale `(pmin, pmax)`, stock = `stock_matieres[clé]`
	  (clé = item id si une recette du lieu référence cet item, sinon sous-catégorie).

	⚠️ **Le critère est « le lieu l'a-t-il en rayon », pas seulement « le produit-il »** — sans
	quoi une matière que le comptoir vend serait RACHETÉE sur la fourchette pleine, et l'aller
	-retour deviendrait une **machine à or** : à relation 60 le joueur achetait le lingot de fer
	80 cu et le revendait 98 dans la foulée (+55 à relation 70), indéfiniment. C'est exactement
	le trou que `RACHAT_FACTEUR` bouche depuis toujours pour les biens produits ; il ne s'ouvrait
	pas avant parce qu'aucune matière première n'était vendue nulle part. Épinglé par
	`tests/test_appro_comptoir.py::test_aucun_arbitrage_...`.

	⚠️ **Une variante sur mesure (`est_variante`) ne se rachète QU'EN BANDE**, où que ce soit :
	sa fourchette va du plancher de commande au devis le plus cher
	(`fabrication.valeur_variante`), seul son BAS est sous ce que coûte la commande — la
	racheter sur la fourchette pleine ferait de « commander puis revendre » une machine à or."""
	pmin, pmax = prix_range_cuivre(item_doc, ref if ref is not None else item_id)
	en_rayon = next((int(e.get("qty", 0)) for e in (lieu_doc or {}).get("stock_vente", [])
					 if e.get("item_id") == item_id), 0)
	if en_rayon > 0 or lieu_produit(lieu_doc, item_doc) or est_variante(item_doc):
		pmin_r = max(1, int(round(pmin * float(character_stats.RACHAT_FACTEUR))))
		return pmin_r, pmin, en_rayon
	cle = cle_matiere_lieu((lieu_doc or {}).get("categorie"), item_doc, lieu_doc)
	stock = int(((lieu_doc or {}).get("stock_matieres", {}) or {}).get(cle, 0))
	return pmin, pmax, stock


def cout_production_cuivre(item_id: str, item_doc: dict | None = None, ref=None, _seen=None) -> int:
	"""Coût de revient d'un objet (cuivre). Un `valeur` explicite est autoritaire (pas de
	propagation). Sinon : pour un objet produit par une/des recette(s), coût des ingrédients
	(récursif) × quantite_matiere / quantite_produite × MARGE_TRANSFO (max sur les recettes),
	borné au minimum par le coût intrinsèque (poids/rareté). Feuilles (matières brutes / sans
	recette) = `item_sale_price_cuivre`."""
	if not item_id:
		return item_sale_price_cuivre(item_doc or {}, ref)
	if item_id in _cout_memo:
		return _cout_memo[item_id]
	doc = item_doc if (item_doc is not None and (item_doc.get("_id") == item_id or item_doc.get("item") == item_id)) else (get_doc(item_id) or {})
	# `valeur` explicite → prix maîtrisé à la main, pas de propagation.
	if doc.get("valeur") is not None:
		v = item_sale_price_cuivre(doc, ref if ref is not None else item_id)
		_cout_memo[item_id] = v
		return v
	base = item_sale_price_cuivre(doc, ref if ref is not None else item_id)
	recs = _get_recipe_map().get(item_id)
	if not recs or (_seen and item_id in _seen):
		# Pas de recette (matière brute) : NE PAS mémoïser — le prix peut dépendre du poids
		# d'instance (items à poids [min,max] comme les carcasses).
		return base
	seen = (_seen or set()) | {item_id}
	best = base
	for r in recs:
		# Coût de revient = somme des ingrédients (multi-entrées) × quantité, / quantité produite.
		ci = 0
		for (cle, qm) in recette_matieres(r):
			ci += cout_production_cuivre(matiere_item_id(cle), None, None, seen) * qm
		qp = max(1, int(r.get("quantite_produite", 1) or 1))
		best = max(best, int(round(ci / qp * character_stats.MARGE_TRANSFO)))
	best = max(1, best)
	_cout_memo[item_id] = best
	return best


def marchander(pmin: int, pmax: int, cha_joueur: int, cha_marchand: int, sens: str,
			   seuil_bonus: int = 0) -> dict:
	"""Jet opposé Cha joueur vs Cha marchand, prix interpolé entre pmin et pmax.

	seuil = clamp(50 + Cha_j − Cha_m + seuil_bonus, 5, 95) ; roll d100 ; marge = seuil − roll ;
	t = clamp(0.5 + marge/100, 0, 1) (t haut = favorable au joueur). `seuil_bonus` porte le poids
	de la relation au lieu ((relation−50)·RELATION_SEUIL_COEFF).
	- sens "vente" (le joueur vend, veut le max) : prix = pmin + (pmax−pmin)·t
	- sens "achat" (le joueur achète, veut le min) : prix = pmin + (pmax−pmin)·(1−t)
	"""
	pmin, pmax = int(pmin), int(max(pmin, pmax))
	seuil = _clamp(50 + int(cha_joueur or 0) - int(cha_marchand or 0) + int(seuil_bonus or 0), 5, 95)
	roll = random.randint(1, 100)
	t = _clamp(0.5 + (seuil - roll) / 100.0, 0.0, 1.0)
	frac = t if sens == "vente" else (1.0 - t)
	prix = int(round(pmin + (pmax - pmin) * frac))
	return {
		"prix": max(1, prix),
		"frac": frac,   # position dans la fourchette → rejouée contre le poids de chaque instance
		"roll": roll,
		"seuil": seuil,
		"succes": roll <= seuil,
		"min": pmin,
		"max": pmax,
	}


# ── Relation marchand (prix de base pondéré + persistance) ───────────────────────
# La relation perso×lieu (0–100, neutre 50) pondère le prix de base SANS aléa, et le
# seuil du marchandage. Un seul coeff (RELATION_SEUIL_COEFF) règle les deux : écart au
# neutre d = relation−50 ; le prix de base utilise frac = clamp(0.5 + d·coeff/100, 0, 1)
# (50 → médian), le marchandage ajoute d·coeff au seuil.

def _relation_seuil_bonus(relation: int) -> int:
	"""Bonus de seuil de marchandage apporté par la relation ((relation−50)·coeff)."""
	d = int(relation or 0) - 50
	return int(round(d * character_stats.RELATION_SEUIL_COEFF))


def prix_base_cuivre(pmin: int, pmax: int, relation: int, sens: str) -> int:
	"""Prix de base (sans marchander) pondéré par la relation, sans aléa. À relation 50
	le prix est médian ; au-dessus il tend vers le favorable au joueur, en dessous vers
	le défavorable. `sens` ∈ "vente" (le joueur veut le max) / "achat" (veut le min)."""
	pmin, pmax = int(pmin), int(max(pmin, pmax))
	d = int(relation or 0) - 50
	frac = _clamp(0.5 + d * character_stats.RELATION_SEUIL_COEFF / 100.0, 0.0, 1.0)
	if sens == "vente":
		prix = pmin + (pmax - pmin) * frac
	else:  # achat
		prix = pmax - (pmax - pmin) * frac
	return max(1, int(round(prix)))


def prix_negocie(relation_doc: dict, item_id: str, sens: str, pmin: int, pmax: int):
	"""Prix négocié persistant pour (item, sens) résolu en cuivre contre la fourchette de
	CETTE instance, sinon None.

	Le marchandage persiste une **fraction** de la fourchette (`{"frac": t}`) et non un
	montant fixe : le prix est recalculé `pmin + (pmax−pmin)·frac` contre `pmin`/`pmax`,
	qui dépendent du poids de l'objet → deux exemplaires de même item_id mais de poids
	différents gardent des prix distincts après marchandage (le facteur poids reste
	appliqué). Rétro-compat : un montant scalaire stocké (ancien format) est renvoyé tel
	quel (montant absolu)."""
	pn = (relation_doc or {}).get("prix_negocies") or {}
	val = (pn.get(item_id) or {}).get(sens)
	if isinstance(val, dict):
		frac = val.get("frac")
		if isinstance(frac, (int, float)) and not isinstance(frac, bool):
			pmin, pmax = int(pmin), int(max(pmin, pmax))
			return max(1, int(round(pmin + (pmax - pmin) * float(frac))))
		return None
	if isinstance(val, (int, float)) and not isinstance(val, bool):
		return max(1, int(val))  # legacy : montant absolu persisté avant le passage en fraction
	return None


def prix_courant(relation_doc: dict, item_id: str, pmin: int, pmax: int, sens: str) -> int:
	"""Prix appliqué à une transaction : prix négocié stocké s'il existe, sinon prix de
	base pondéré relation. Source unique de vérité du prix (listes + vente/achat)."""
	neg = prix_negocie(relation_doc, item_id, sens, pmin, pmax)
	if neg is not None:
		return max(1, neg)
	return prix_base_cuivre(pmin, pmax, cote_de_prix(relation_doc), sens)


def cote_de_prix(relation_doc: dict | None) -> int:
	"""Cote qui sert aux PRIX : la cote, un souvenir de fête porté (`bonus_souvenir`), le renom de
	cité (`bonus_renom`, posé par `renom.avec_renom`), et au moins la `faveur`."""
	rel = relation_doc or {}
	valeur = relation_value(rel) + int(rel.get("bonus_souvenir") or 0) + int(rel.get("bonus_renom") or 0)
	return max(min(100, valeur), int(rel.get("faveur") or 0))


# ── Prix offre/demande (stock cible) ──────────────────────────────────────────────

def stock_cible_pour(lieu_doc: dict, item: dict) -> int:
	"""Stock cible d'un bien chez ce lieu, par spécificité décroissante :
	`stock_cible.item[item_id]` → `stock_cible.sous_categorie[sous_cat]` →
	`stock_cible.categorie[cat]` → world-var `STOCK_CIBLE_DEFAUT`. `item` = doc résolu."""
	cibles = (lieu_doc or {}).get("stock_cible") or {}
	item = item or {}
	item_id = item.get("item") or item.get("_id")
	niveaux = (
		("item", item_id),
		("sous_categorie", item_sous_categorie(item)),
		("categorie", item.get("categorie")),
	)
	for niveau, cle in niveaux:
		table = cibles.get(niveau) or {}
		if cle and cle in table:
			try:
				return max(1, int(table[cle]))
			except (TypeError, ValueError):
				pass
	return max(1, int(character_stats.STOCK_CIBLE_DEFAUT))


def facteur_stock(stock: int, cible: int) -> float:
	"""Facteur prix selon l'écart stock/cible, borné ±PRIX_AMPLITUDE_STOCK.
	Stock élevé → < 1 (moins cher / moins bien payé) ; stock bas → > 1. Même sens pour
	l'achat (le marchand brade son surplus) et la vente (il paie moins une matière dont il déborde)."""
	cible = max(1, int(cible or 0))
	ampl = float(character_stats.PRIX_AMPLITUDE_STOCK)
	return _clamp(1.0 - ampl * (int(stock or 0) - cible) / cible, 1.0 - ampl, 1.0 + ampl)


def prix_marche(relation_doc: dict, item_id: str, pmin: int, pmax: int, sens: str,
				stock: int, cible: int) -> int:
	"""Prix « marché » : `prix_courant` (relation + marchandage) modulé par le facteur de
	stock, re-clampé dans `[pmin, pmax]` (planchers/plafonds conservés). Source unique du
	prix appliqué (listes + transactions)."""
	base = prix_courant(relation_doc, item_id, pmin, pmax, sens)
	pmin_i, pmax_i = int(pmin), int(max(pmin, pmax))
	val = int(round(base * facteur_stock(stock, cible)))
	return max(pmin_i, min(pmax_i, max(1, val)))


# ── Doc relation (réputation perso × lieu) ───────────────────────────────────────

def now_epoch() -> int:
	"""Epoch UTC en secondes (isolé pour les tests / le monkeypatch)."""
	return int(time.time())


def lieu_de_relation(lieu_doc: dict) -> str:
	"""Id du lieu qui PORTE la réputation de `lieu_doc` — lui-même par défaut.

	Un champ optionnel **`relation_lieu`** délègue la relation à un autre lieu : les quatre
	lieux du Bastion (façade, réception, comptoir, bureau du maître) partagent ainsi UNE seule
	cote, consolidée par le comptoir. Champ absent ⇒ comportement d'avant, aucune migration.

	⚠️ **UN SEUL SAUT**, jamais de chaîne : un cycle A→B→A ferait boucler toute lecture de
	relation. Fail-soft — une valeur qui n'est pas un `lieu:…`, ou qui pointe sur le lieu
	lui-même, est ignorée. Aucune lecture DB : seul l'id est nécessaire, et l'appelant tient
	déjà le doc lieu."""
	lieu_id = (lieu_doc or {}).get("_id") or ""
	cible = str((lieu_doc or {}).get("relation_lieu") or "").strip()
	if not cible or not cible.startswith("lieu:") or cible == lieu_id:
		return lieu_id
	return cible


def relation_doc_id(character: dict, lieu_doc: dict) -> str:
	"""Id du doc `relation` d'un couple perso × lieu — CHOKEPOINT de la consolidation
	(`lieu_de_relation`) : tous les consommateurs de `get_relation` en profitent d'un coup
	(gain, sanction, `relation_min` des dialogues, confiance d'une course, `gratuit_si` d'un
	service, blocage de marchandage).

	⚠️ Conséquence assumée : `prix_negocies` et `marchandage_bloque_jusqu` vivent sur le même
	doc — deux lieux qui délèguent partagent donc leurs prix négociés. Sans effet pour une
	guilde, qui ne vend rien."""
	char_id = (character or {}).get("_id") or ""
	return "relation:" + char_id + "::" + lieu_de_relation(lieu_doc)


def get_relation(character: dict, lieu_doc: dict, get_doc_fn=None) -> dict:
	"""Doc relation perso×lieu : l'existant en base, sinon un dict frais neutre (non
	sauvegardé — l'endpoint persiste, comme credit_character/grant_xp). `get_doc_fn`
	permet d'injecter la lecture (modules purs / tests) ; défaut = la DB du module."""
	doc_id = relation_doc_id(character, lieu_doc)
	existing = (get_doc_fn or get_doc)(doc_id)
	if existing:
		return _avec_faveur(existing, character, lieu_doc, get_doc_fn)
	return _avec_faveur({
		"_id": doc_id,
		"type": "relation",
		"character_id": (character or {}).get("_id"),
		# ⚠️ Le lieu PORTEUR, pas celui où l'on parle : `relations_lieux_payload` indexe les
		# docs relation par cette clé, un doc frais qui nommerait le délégant y serait orphelin.
		"lieu_id": lieu_de_relation(lieu_doc),
		"value": int(character_stats.RELATION_INITIALE),
		"prix_negocies": {},
		"marchandage_bloque_jusqu": 0,
	}, character, lieu_doc, get_doc_fn)


def _avec_faveur(relation_doc: dict, character: dict, lieu_doc: dict, get_doc_fn=None) -> dict:
	"""Prix de FAVEUR : dans les boutiques d'une implantation, son fondateur et ses associés (voie de
	colonisation, § 10), dans celles d'une cité, qui en a obtenu la remise d'une personnalité
	(utils/influence.py), achètent et vendent comme avec la relation `faveur` au moins.
	RECALCULÉ à chaque lecture (posé ou retiré) : une valeur restée en base après une exclusion
	ne vaut rien. Seul `prix_courant` le lit — la relation elle-même (`value`) ne bouge pas."""
	_avec_souvenir(relation_doc, character, lieu_doc, get_doc_fn)
	relation_doc.pop("bonus_renom", None)    # posé par les seuls écrans de prix (`renom.avec_renom`)
	faveur = 0
	if (lieu_doc or {}).get("colonie"):
		from utils import colonisation
		faveur = colonisation.faveur(character, lieu_doc, get_doc_fn or get_doc)
	if (character or {}).get("influence_remises"):
		from utils import influence
		faveur = max(faveur or 0, influence.relation_de_faveur(
			character, portees_lieu(lieu_doc, get_doc_fn), int(time.time())))
	if faveur:
		relation_doc["faveur"] = faveur
	else:
		relation_doc.pop("faveur", None)
	return relation_doc


def _avec_souvenir(relation_doc: dict, character: dict, lieu_doc: dict, get_doc_fn=None) -> None:
	"""SOUVENIR d'une fête porté (utils/calendrier.py) : un cran de relation de plus chez les
	marchands de SA cité, non cumulatif. RECALCULÉ à chaque lecture (posé ou retiré), comme la
	faveur ; seul `prix_courant` le lit — la relation (`value`) ne bouge pas (convention 3 :
	aucun plafond, aucun tarif d'XP)."""
	from utils import calendrier
	refs = list((character or {}).get("inventaire") or []) + [
		v for v in ((character or {}).get("slots") or {}).values() if v]
	bonus = 0
	for cite in portees_lieu(lieu_doc, get_doc_fn):
		bonus = calendrier.bonus_relation_souvenir(refs, cite, get_doc_fn or get_doc)
		if bonus:
			break
	if bonus:
		relation_doc["bonus_souvenir"] = bonus
	else:
		relation_doc.pop("bonus_souvenir", None)


def relation_value(relation_doc: dict) -> int:
	"""Valeur de relation bornée 0–100."""
	return int(_clamp(int((relation_doc or {}).get("value", 0) or 0), 0, 100))


def ajuster_relation(relation_doc: dict, delta: int) -> int:
	"""Décale la valeur d'une relation de `delta`, bornée 0–100 (mute en place, NE
	SAUVEGARDE PAS — l'appelant persiste le doc relation). Source unique du bornage :
	tout ce qui fait bouger une relation (crit de marchandage, quête de transport…)
	passe par ici. Renvoie la nouvelle valeur."""
	val = int(_clamp(relation_value(relation_doc) + int(delta), 0, 100))
	relation_doc["value"] = val
	return val


def compter_transaction(relation_doc: dict) -> dict:
	"""Compte UNE transaction (vente OU achat) avec ce marchand. Tous les
	RELATION_FIDELITE_TRANSACTIONS échanges, la fidélité rend +1 de relation TANT QUE
	celle-ci est SOUS RELATION_FIDELITE_SEUIL — commercer répare une brouille, sans
	remplacer le marchandage. Mute en place, NE SAUVEGARDE PAS (l'appelant persiste).

	⚠️ Le compteur n'avance QUE sous le seuil et repart de zéro au-dessus : il faut 10
	échanges DEPUIS la brouille pour regagner un point (un client déjà bien vu ne capitalise
	pas d'avance). Renvoie {compteur, restant, gain, relation, modifie} — `modifie` dit à
	l'appelant s'il a quelque chose à sauver."""
	palier = int(character_stats.RELATION_FIDELITE_TRANSACTIONS or 0)
	seuil  = int(character_stats.RELATION_FIDELITE_SEUIL or 0)
	val = relation_value(relation_doc)
	compteur = int((relation_doc or {}).get("fidelite_transactions", 0) or 0)
	inerte = {"compteur": compteur, "restant": 0, "gain": False, "relation": val, "modifie": False}
	if palier <= 0:                 # kill-switch (miroir de CRIT_CHANCE_DIVISEUR = 0)
		return inerte
	# Au-dessus du seuil : rien à gagner, et le compteur repart de zéro. Un BANNI (0) est
	# exclu aussi : les endpoints lui refusent déjà toute transaction, la fidélité ne doit
	# pas devenir la porte de sortie d'un bannissement.
	if val >= seuil or val <= 0:
		if compteur:
			relation_doc["fidelite_transactions"] = 0
			return {**inerte, "compteur": 0, "modifie": True}
		return inerte
	compteur += 1
	if compteur < palier:
		relation_doc["fidelite_transactions"] = compteur
		return {"compteur": compteur, "restant": palier - compteur, "gain": False,
				"relation": val, "modifie": True}
	relation_doc["fidelite_transactions"] = 0
	return {"compteur": 0, "restant": palier, "gain": True,
			"relation": ajuster_relation(relation_doc, +1), "modifie": True}


def marchandage_bloque(relation_doc: dict, now: int) -> bool:
	"""Le marchand refuse-t-il de négocier (blocage après crit échec encore actif) ?"""
	return now < int((relation_doc or {}).get("marchandage_bloque_jusqu", 0) or 0)


def appliquer_marchandage(relation_doc: dict, item_id: str, sens: str, deal: dict,
						  now: int) -> dict:
	"""Applique l'issue d'un marchandage au doc relation (mute en place, NE SAUVEGARDE
	PAS). Crit réussite (roll ≤ MAX) → +1 relation ; crit échec (roll ≥ MIN) → −1 relation
	et blocage du marchandage ; réussite simple → persiste le prix négocié, SEULEMENT s'il
	est plus favorable au joueur que celui déjà négocié (une réussite de justesse ne doit
	jamais dégrader un prix déjà obtenu). Renvoie un résumé
	{crit, relation, prix_negocie, bloque_jusqu} — `prix_negocie` reflète toujours le prix
	réellement applicable après l'appel, gagnant compris."""
	roll = int(deal.get("roll", 50))
	val = relation_value(relation_doc)
	crit = None
	if roll <= int(character_stats.CRIT_REUSSITE_MAX):
		val = ajuster_relation(relation_doc, +1)
		crit = "reussite"
	elif roll >= int(character_stats.CRIT_ECHEC_MIN):
		val = ajuster_relation(relation_doc, -1)
		relation_doc["marchandage_bloque_jusqu"] = now + int(character_stats.MARCHANDAGE_BLOCAGE_SECONDES)
		crit = "echec"
	else:
		relation_doc["value"] = val

	neg = None
	if deal.get("succes"):
		nouveau_prix = int(deal["prix"])
		prix_actuel = prix_negocie(relation_doc, item_id, sens, deal["min"], deal["max"])
		meilleur = prix_actuel is None or (
			nouveau_prix < prix_actuel if sens == "achat" else nouveau_prix > prix_actuel
		)
		if meilleur:
			pn = relation_doc.setdefault("prix_negocies", {})
			# On persiste la FRACTION de la fourchette (rejouée contre le poids de chaque
			# instance), pas le montant fixe — sinon deux exemplaires de poids différents
			# auraient le même prix. Repli sur l'absolu si un deal n'expose pas de frac.
			frac = deal.get("frac")
			if isinstance(frac, (int, float)) and not isinstance(frac, bool):
				pn.setdefault(item_id, {})[sens] = {"frac": float(frac)}
			else:
				pn.setdefault(item_id, {})[sens] = nouveau_prix
			neg = nouveau_prix
		else:
			neg = prix_actuel

	return {
		"crit": crit,
		"relation": val,
		"prix_negocie": neg,
		"bloque_jusqu": int(relation_doc.get("marchandage_bloque_jusqu", 0) or 0),
	}


# Répertoires des images de lieu, dans l'ordre de résolution (mêmes chemins que les
# mounts statiques de main.py — garder synchro).
_IMAGE_ROUTES = (
	("towns", "templates/resources/towns"),
	("maps", "templates/resources/maps"),
	("battle_maps", "templates/resources/battle_maps"),
	("pnj", "templates/resources/pnj"),
)


# Mémo process PAR NOM DE FICHIER (la même image sert souvent plusieurs lieux) : jusqu'à
# 3 `os.path.exists` par lieu ET par parent à chaque `relations_lieux_payload`. Aucun
# endpoint d'upload n'existe — les images sont livrées avec le code (cf. les `app.mount`
# de main.py) —, donc le disque ne bouge pas à chaud. Vidé par `reset_prix_cache`.
_image_route_memo: dict[str, tuple[str | None, str | None]] = {}


def _lieu_image_route(lieu_doc: dict) -> tuple[str | None, str | None]:
	"""(image, route) servable pour un doc lieu : première route dont le fichier existe
	sur disque (towns → maps → battle_maps), sinon (None, None)."""
	img = (lieu_doc or {}).get("image")
	if not img:
		return None, None
	if img not in _image_route_memo:
		trouve = (None, None)
		for route, path in _IMAGE_ROUTES:
			if images_relais.existe(os.path.join(path, img)):
				trouve = (img, route)
				break
		_image_route_memo[img] = trouve
	return _image_route_memo[img]


# Champs d'un doc lieu que lit l'onglet 🤝 (`lieu_label`, `lieu_de_relation`,
# `_lieu_image_route`, `cells` pour masquer l'image d'une grille).
_CHAMPS_RELATION_LIEU = ["_id", "label", "nom", "categorie", "image", "lieu_parent",
						 "relation_lieu", "cells"]


def _lieux_par_id(ids: list, fields: list) -> dict:
	"""{_id: doc projeté} des lieux `ids`, en UNE requête. `type` dans le sélecteur : l'index
	`idx-tables` (["type"]) borne le parcours aux seuls lieux — un `$in` nu sur `_id` peut
	balayer toute la base. Un id absent de la base est simplement absent du résultat."""
	ids = [i for i in dict.fromkeys(ids) if i]
	if not ids:
		return {}
	docs = find_docs({"type": "lieu", "_id": {"$in": ids}}, fields=fields) or []
	return {d.get("_id"): d for d in docs if d.get("_id")}


def relations_lieux_payload(character: dict) -> list[dict]:
	"""Tous les lieux CONNUS du personnage (`lieux_visites`, complété des lieux ayant déjà
	un doc relation) pour l'onglet 🤝 de la fiche, sous forme de liste à plat. Le client
	regroupe par ville (`lieu_parent` → lieu `categorie:"ville"`) en accordéon. Sert au
	rendu initial de /play ET au resync client après marchandage (champ `relations_lieux`
	de quotes/marchander → renderFicheRelations).

	Chaque entrée porte de quoi construire l'en-tête de ville côté client, y compris quand
	la ville elle-même n'a pas été visitée (`parent_*`). Un lieu sans relation apparaît en
	valeur neutre (RELATION_INITIALE)."""
	character = character or {}
	now = now_epoch()

	# Docs relation indexés par lieu_id en une seule passe.
	rels_by_lieu: dict[str, dict] = {}
	for rel in (find_docs({"type": "relation", "character_id": character.get("_id")}) or []):
		lid = rel.get("lieu_id")
		if lid:
			rels_by_lieu[lid] = rel

	# Ensemble connu = lieux visités + lieux avec relation (dédup, ordre conservé).
	lieu_ids: list[str] = []
	seen: set[str] = set()
	for lid in list(character.get("lieux_visites") or []) + list(rels_by_lieu.keys()):
		if lid and lid not in seen:
			seen.add(lid)
			lieu_ids.append(lid)

	# Les lieux connus ET leurs parents en DEUX requêtes projetées, au lieu d'un `get_doc` par
	# lieu (104 allers-retours sur /play au relevé du 09/10, chacun rapatriant `nav`, stocks,
	# PNJ…). `cells` reste projeté : sa présence décide de l'image (une grille n'en montre pas).
	lieux = _lieux_par_id(lieu_ids, _CHAMPS_RELATION_LIEU)
	parent_ids = [p for p in dict.fromkeys(d.get("lieu_parent") for d in lieux.values())
				  if p and p not in lieux]
	parent_cache: dict[str, dict | None] = dict(lieux)
	parent_cache.update(_lieux_par_id(parent_ids, _CHAMPS_RELATION_LIEU))
	# Renom de chaque cité (utils/renom.py), DÉRIVÉ des docs relation déjà lus : porté par toute
	# entrée du groupe de la ville, dont l'en-tête existe même si la ville n'a pas été visitée.
	from utils import renom
	valeurs = renom.renoms(character, relations=list(rels_by_lieu.values()))
	vues_renom: dict = {}
	relations = []
	for lieu_id in lieu_ids:
		lieu_doc = lieux.get(lieu_id)
		if not lieu_doc:
			continue
		# ⚠️ Via le lieu PORTEUR : un lieu qui délègue (`relation_lieu`) afficherait sinon la
		# valeur neutre pendant que son consolidateur en montre une autre. Le doc lieu est déjà
		# lu — aucune lecture de plus.
		rel = rels_by_lieu.get(lieu_de_relation(lieu_doc))
		img, img_route = _lieu_image_route(lieu_doc)
		parent_id = lieu_doc.get("lieu_parent")
		parent_nom = parent_img = parent_route = None
		if parent_id:
			pdoc = parent_cache.get(parent_id)
			if pdoc:
				parent_nom = lieu_label(pdoc, parent_id)
				parent_img, parent_route = _lieu_image_route(pdoc)
				
		if lieu_doc.get("cells"):
			img = None
			img_route = None
		tete = lieu_id if est_cite(lieu_doc) else parent_id
		if tete and tete not in vues_renom:
			vues_renom[tete] = (renom.vue(valeurs.get(tete, 0))
								if tete in valeurs or est_cite(lieux.get(tete) or parent_cache.get(tete)) else None)
		relations.append({
			"lieu_id": lieu_id,
			"nom": lieu_label(lieu_doc, lieu_id),
			"categorie": lieu_doc.get("categorie", "") or "",
			"est_ville": lieu_doc.get("categorie") == "ville",
			"image": img,
			"image_route": img_route,
			"value": relation_value(rel) if rel else int(character_stats.RELATION_INITIALE),
			"bloque": marchandage_bloque(rel, now) if rel else False,
			"lieu_parent": parent_id,
			"parent_nom": parent_nom,
			"parent_image": parent_img,
			"parent_image_route": parent_route,
			"renom": vues_renom.get(tete),
		})
	relations.sort(key=lambda r: r["value"], reverse=True)
	return relations


# ── Résolution objet_final → item ───────────────────────────────────────────────
# Quelques produits de recette réutilisent un item legacy (cf. add_item.json) ; les
# autres résolvent vers `item:<objet_final>`.
#
# ⚠️ La table sert AUSSI aux clés MATIÈRE (via `matiere_item_id`) : une sous-catégorie
# consommée par une recette y est valorisée. Une clé qui ne trouve pas son doc est
# valorisée à **1 cu** en silence (doc absent ⇒ poids 0 ⇒ plancher) — aucune erreur,
# aucun symptôme, seulement un prix faux propagé à tout ce qui en dérive par la marge
# de transformation. D'où l'entrée à ajouter DÈS qu'un doc générique porte un autre id
# que `item:<sous_categorie>`.
_OBJET_FINAL_ITEM_ID: dict[str, str] = {
	"bougie": "item:Bougie",
	"encre": "item:Encre",
	"poudre_d_os": "item:Poudre_os",
	"viande_sechee": "item:Viande_sechee",
	"plume_a_ecrire": "item:Plume_d_oie",
	# Matières consommées dont le doc générique existe sous un id capitalisé.
	"chiffon": "item:Chiffon",
	"reactif_brut": "item:Reactif_brut",
}


def objet_final_item_id(slug: str) -> str:
	"""ID d'item produit pour un `objet_final` de recette (override legacy ou item:<slug>)."""
	return _OBJET_FINAL_ITEM_ID.get(slug, "item:" + slug)


def matiere_item_id(cle: str) -> str:
	"""ID d'item correspondant à une clé matière : une clé item-ref est déjà un id, une
	sous-catégorie passe par `objet_final_item_id` (évite `item:item:…`)."""
	return cle if str(cle).startswith("item:") else objet_final_item_id(cle)


def recette_matieres(r: dict) -> list:
	"""Matières premières d'une recette → liste de (cle, quantite). La **clé matière** est
	soit une sous-catégorie, soit un id d'item (préfixe `item:`) : une entrée de
	`matieres_premieres:[{sous_categorie|item, quantite}, …]` peut référencer un item
	précis (`item` prioritaire) — deux items de même sous-catégorie (ex. les herbes)
	peuvent ainsi avoir des recettes distinctes. Les clés item-ref circulent telles
	quelles dans `stock_matieres`/besoins/feuilles. Repli rétro-compatible sur le champ
	mono-entrée `matiere_premiere_sous_categorie`/`quantite_matiere`."""
	mp = r.get("matieres_premieres")
	if isinstance(mp, list) and mp:
		out = [
			(e.get("item") or e.get("sous_categorie"), max(1, int(e.get("quantite", 1) or 1)))
			for e in mp if isinstance(e, dict) and (e.get("item") or e.get("sous_categorie"))
		]
		if out:
			return out
	sc = r.get("matiere_premiere_sous_categorie")
	return [(sc, max(1, int(r.get("quantite_matiere", 1) or 1)))] if sc else []


# ── Dépeçage des carcasses (boucherie) ──────────────────────────────────────────

_INTANGIBLE = {"esprit", "incorporel"}
_CONSTRUCT = {"construct", "elementaire"}
_UNDEAD = {"undead", "non_mort"}


def _facteur_poids(poids) -> float:
	"""Facteur d'échelle du dépeçage = poids / DEPECAGE_POIDS_REF (1.0 si poids absent/invalide).

	Pilote la conservation de la masse : une carcasse plus lourde rend proportionnellement
	plus de matières (cf. depecage_carcasse)."""
	ref = character_stats.DEPECAGE_POIDS_REF
	if not isinstance(poids, (int, float)) or isinstance(poids, bool) or poids <= 0 or ref <= 0:
		return 1.0
	return float(poids) / float(ref)


def depecage_carcasse(espece_doc: dict, qmap: dict | None = None,
					  poids=None) -> list[tuple[str, int]]:
	"""Matières premières tirées d'une carcasse (modèle hybride espèce × recettes).

	La **membership** (quelles sous-catégories) est dérivée des `tags` de l'espèce ; la
	**quantité de base** de chaque sous-cat vient de `qmap` (table des recettes de
	boucherie `carcasse → <matiere>`) si fournie, sinon de la quantité dérivée des tags.
	Override : si l'espèce porte un champ `depecage` (liste de [sous_cat, qty]), on
	l'utilise tel quel. Règle par tags (table tunable `DEPECAGE_TAGS`) : esprit/construct
	→ rien ; mort-vivant → os ; sinon base charnue + apports par tag. On prend le MAX par
	sous-cat entre sources (pas la somme). **Conservation de la masse** : toute quantité de
	base est mise à l'échelle du poids de l'instance (`× poids / DEPECAGE_POIDS_REF`, min 1)
	— plus la carcasse est lourde, plus elle rend de matières (plus de bucket petite/geant).
	"""
	espece_doc = espece_doc or {}
	facteur = _facteur_poids(poids)
	override = espece_doc.get("depecage")
	if isinstance(override, list) and override:
		out = []
		for entry in override:
			if isinstance(entry, (list, tuple)) and len(entry) >= 2:
				out.append((str(entry[0]), max(1, int(round(int(entry[1]) * facteur)))))
			elif isinstance(entry, dict) and entry.get("sous_categorie"):
				out.append((entry["sous_categorie"], max(1, int(round(int(entry.get("quantite", 1)) * facteur)))))
		return out

	tags = set(espece_doc.get("tags") or [])
	table = character_stats.DEPECAGE_TAGS
	if tags & _INTANGIBLE or tags & _CONSTRUCT:
		return []

	sources: list[list[str]] = []
	if tags & _UNDEAD:
		sources = [table[t] for t in (tags & _UNDEAD) if t in table]
	else:
		if "_charnu_base" in table:
			sources.append(table["_charnu_base"])
		sources += [table[t] for t in tags if t in table and not t.startswith("_")]

	draconique = "draconique" in tags
	counts: dict[str, int] = {}
	for src in sources:
		local = Counter(src)
		if draconique:
			local.pop("plumes", None)
		for sc, q in local.items():
			counts[sc] = max(counts.get(sc, 0), q)

	qmap = qmap or {}
	out = []
	for sc, q in counts.items():
		if q <= 0:
			continue
		base = qmap.get(sc, q)  # quantité de recette si dispo, sinon dérivée des tags
		out.append((sc, max(1, int(round(base * facteur)))))  # facteur = échelle au poids
	return out


# ── Conversion : ce que le lieu achète → stock vendable ─────────────────────────

_CONVERSION_CAP = 100  # bornes le nombre de cuissons de recette par vente (anti-runaway)


def lieu_recettes(lieu_categorie: str) -> list:
	"""Recettes de transformation associées à une catégorie de lieu (atelier).

	Servi depuis l'index process bâti sur `_all_recettes` — sémantique inchangée :
	`_recipe_map`/`_marche_map` sont DÉJÀ des caches process, donc `lieu_buys`/
	`besoins_categorie` étaient déjà figés jusqu'à `reset_prix_cache()` ; on ne fait
	qu'aligner `lieu_recettes` sur eux. Effet de bord positif : renvoie `[]` et non `None`
	quand la lecture échoue (`_executer_production_batch` plantait dessus).

	Un magasin de niveau supérieur cuit AUSSI les recettes des métiers qu'il réunit
	(`categories_incluses`) : concaténation dans l'ordre — les siennes d'abord — dédoublonnée
	par `_id`, deux métiers réunis pouvant partager une recette. Le résultat est mémoïsé : ce
	chemin est celui des quatre sites de tick."""
	global _recettes_par_lieu, _recettes_par_portee, _recettes_trophee
	if not lieu_categorie:
		return []
	if _recettes_par_lieu is None:
		index: dict[str, list] = {}
		portees: dict[str, dict] = {}
		trophees: dict[str, list] = {}
		for r in _all_recettes():
			cat = r.get("lieu_categorie")
			if not cat:
				continue
			# ⚠️ Une recette de commande sur mesure n'est JAMAIS cuite par le tick : elle
			# décrit une pièce unique déjà commandée, pas le catalogue d'un atelier. Sans
			# cette ligne, la variante d'un joueur apparaîtrait d'elle-même en rayon dans
			# toutes les boutiques de la catégorie. Cf. `est_sur_commande`.
			if est_sur_commande(r):
				continue
			# ⚠️ Recette à trophée : index à part, lu par la commande seule
			# (`recettes_trophee_lieu`). Cf. `est_recette_trophee`.
			if est_recette_trophee(r):
				trophees.setdefault(cat, []).append(r)
				continue
			# ⚠️ Une recette PORTÉE sort de l'index par catégorie : sinon elle serait cuite
			# par toutes les boutiques du métier, ce que la portée sert précisément à éviter.
			# Elle n'est servie que par `recettes_lieu`, qui connaît le lieu.
			scopes = portees_recette(r)
			if scopes:
				for scope in scopes:
					portees.setdefault(scope, {}).setdefault(cat, []).append(r)
			else:
				index.setdefault(cat, []).append(r)
		# ⚠️ Sentinelle (`_recettes_par_lieu`) publiée EN DERNIER, cf. `_get_marche_map`.
		_recettes_par_portee = portees
		_recettes_trophee = trophees
		_recettes_par_lieu = index
	incluses = categories_incluses(lieu_categorie)
	if len(incluses) == 1:
		return _recettes_par_lieu.get(lieu_categorie, [])
	if lieu_categorie not in _recettes_fusion_memo:
		fusion, vus = [], set()
		for cat in incluses:
			for r in _recettes_par_lieu.get(cat, []):
				rid = r.get("_id")
				if rid is not None and rid in vus:
					continue
				if rid is not None:
					vus.add(rid)
				fusion.append(r)
		_recettes_fusion_memo[lieu_categorie] = fusion
	return _recettes_fusion_memo[lieu_categorie]


def _stock_vente_add(stock_vente: list, item_id: str, qty: int) -> None:
	"""Ajoute `qty` exemplaires de `item_id` au stock de vente (fusion par item_id)."""
	for entry in stock_vente:
		if entry.get("item_id") == item_id:
			entry["qty"] = int(entry.get("qty", 0)) + qty
			return
	stock_vente.append({"item_id": item_id, "qty": qty})


def _matieres_entrantes(item_doc: dict, qmap: dict | None = None,
						categorie: str | None = None,
						lieu_doc: dict | None = None) -> list[tuple[str, int]]:
	"""Matières apportées au lieu par l'objet acheté. Une carcasse est décomposée par
	espèce (quantités issues de `qmap`, table des recettes de boucherie) ; tout autre
	objet apporte 1 unité sous sa clé matière pour ce lieu (`cle_matiere_lieu` : id
	d'item si une recette de la catégorie le référence directement, sinon sous-catégorie)."""
	if item_sous_categorie(item_doc) == "carcasse":
		# PORTION LOCALISÉE (tête, patte, aile…) : le doc item porte SA PROPRE table
		# `depecage`, bakée espèce par espèce et partie par partie à la génération
		# (`dev/gen_carcasses_parties.py`). On la lit telle quelle — `depecage_carcasse`
		# traite déjà cet override — au lieu de chercher une `espece:<…>_tete` qui n'existe
		# pas : sans cette branche, une portion se vendrait au boucher sans rien lui
		# apporter, donc en silence et sans que rien ne le signale.
		if (item_doc or {}).get("depecage"):
			return depecage_carcasse(item_doc, qmap, (item_doc or {}).get("poids"))
		item_id = (item_doc or {}).get("item") or (item_doc or {}).get("_id") or ""
		sub = item_id[len("item:"):] if item_id.startswith("item:") else ""
		espece = get_doc("espece:" + sub) if sub else None
		return depecage_carcasse(espece, qmap, (item_doc or {}).get("poids")) if espece else []
	cle = cle_matiere_lieu(categorie, item_doc, lieu_doc)
	if cle:
		return [(cle, 1)]
	return []


def _executer_production_batch(lieu_doc: dict, recettes: list | None = None,
							   resolve_fn=resolve_item_ref) -> list[dict]:
	"""Passe de production : **draine le stock** du lieu en cuisant des recettes tant qu'il
	reste de la matière, en tirant chaque recette au hasard **pondéré par `quantite_matiere`**
	(les plus gourmandes favorisées), jusqu'au cap anti-runaway. Les matières qu'aucune recette
	du lieu ne consomme (produits finis de la boucherie : carcasse décomposée par espèce+poids
	en viande/os/…) sont **mises en rayon** (`stock_vente`). La matière transformable **sous le
	seuil** reste en stock pour le prochain batch. Mute `lieu_doc` en place ; renvoie [{item_id,qty}].

	**Pool unifié** : la production puise dans `stock_matieres` PUIS dans le **surplus du rayon**
	(`stock_vente` au-dessus du `stock_cible`) — un produit intermédiaire est donc à la fois en
	vente ET utilisable comme matière pour la recette de niveau supérieur (chaînage intra-tick),
	sans duplication (consommer = retirer du rayon ; une base au niveau de la cible reste en
	vente). `resolve_fn` (injectable pour les tests) résout `item_id → doc` pour reconnaître la
	clé-matière du rayon ; s'il renvoie None (DB absente), le rayon n'est pas traité comme matière.

	**Un LIVRE déjà en rayon se refait moins** : `_poids_tirage`, ci-dessous."""
	stock_mat = lieu_doc.setdefault("stock_matieres", {})
	stock_vente = lieu_doc.setdefault("stock_vente", [])
	categorie = lieu_doc.get("categorie")
	recettes = recettes if recettes is not None else recettes_lieu(lieu_doc)
	consommables = {sc for r in recettes for (sc, _q) in recette_matieres(r)}

	# Rayon-comme-matière : (clé-matière, cible de vente) d'une ligne de rayon, mémoïsé par
	# item_id sur la durée du batch. Seules les clés ∈ `consommables` (intrants de recettes)
	# alimentent la production ; les produits finis (clé hors intrants) restent purement en vente.
	_res_cache: dict[str, tuple] = {}
	def _cle_cible(item_id: str) -> tuple:
		if item_id not in _res_cache:
			item = resolve_fn(item_id) if item_id else None
			_res_cache[item_id] = (
				(cle_matiere_lieu(categorie, item, lieu_doc), stock_cible_pour(lieu_doc, item))
				if item else (None, 0)
			)
		return _res_cache[item_id]

	def _vente_surplus_entries(cle: str) -> list:
		"""Lignes de rayon alimentant `cle` avec leur surplus consommable (qty − cible ≥ 0)."""
		out = []
		if cle not in consommables:
			return out
		for e in stock_vente:
			c, cible = _cle_cible(e.get("item_id"))
			if c == cle:
				surplus = int(e.get("qty", 0)) - int(cible)
				if surplus > 0:
					out.append((e, surplus))
		return out

	def _dispo(cle: str) -> int:
		"""Matière disponible pour `cle` : stock_matieres + surplus du rayon."""
		return int(stock_mat.get(cle, 0)) + sum(s for (_e, s) in _vente_surplus_entries(cle))

	def _consommer(cle: str, qm: int) -> None:
		"""Prélève `qm` de `cle` : d'abord `stock_matieres`, puis le surplus du rayon."""
		dispo_mat = int(stock_mat.get(cle, 0))
		pris = min(dispo_mat, qm)
		if pris:
			stock_mat[cle] = dispo_mat - pris
		reste = qm - pris
		for (e, surplus) in _vente_surplus_entries(cle):
			if reste <= 0:
				break
			take = min(surplus, reste)
			e["qty"] = int(e.get("qty", 0)) - take
			reste -= take

	# ⚠️ **Un LIVRE déjà en rayon se refait moins.** Le poids de tirage d'une recette dont le
	# produit est un item `categorie == "livre"` (grimoire, traité, recueil, carte — les quatre
	# sous-catégories du scriptorium) est divisé par 2 × la quantité DÉJÀ exposée : 1 exemplaire
	# → /2, 2 → /4, 3 → /6. Un titre encore absent passe donc devant ceux qui sont là, sans
	# qu'aucun ne soit jamais exclu. Sans cela, 112 recettes de grimoire de poids identique
	# faisaient du rayon une loterie à 1/112 où le titre neuf attendait derrière les rééditions.
	# Le compte est REFAIT à chaque cuisson : le rayon bouge dans la passe, et le 2e exemplaire
	# d'un titre qu'on vient de cuire ne doit pas repartir au poids du 1er.
	# ⚠️ Livres SEULEMENT — un rayon de pain ou de fer doit continuer de se remplir — et
	# seulement si `resolve_fn` répond : sans DB (fixtures), poids inchangé, comportement d'avant.
	_livre_cache: dict[str, bool] = {}

	def _est_livre(item_id: str) -> bool:
		if item_id not in _livre_cache:
			item = resolve_fn(item_id) if item_id else None
			_livre_cache[item_id] = bool(item) and (item or {}).get("categorie") == "livre"
		return _livre_cache[item_id]

	def _poids_tirage(p: dict) -> float:
		poids = float(max(1, p["poids"]))
		if not _est_livre(p["item_id"]):
			return poids
		deja = sum(int(e.get("qty", 0)) for e in stock_vente if e.get("item_id") == p["item_id"])
		return poids / (2.0 * deja) if deja > 0 else poids

	prepared = [
		{
			"inputs": recette_matieres(r),                        # [(sous_cat, qm), …]
			"poids": sum(qm for (_sc, qm) in recette_matieres(r)),  # pour la pondération du tirage
			"qp": max(1, int(r.get("quantite_produite", 1) or 1)),
			"item_id": objet_final_item_id(r.get("objet_final", "")),
			# `max_par_passe` : nombre de fois où la recette peut cuire dans CETTE passe (absent
			# = sans limite, le drainage d'avant). Posé par les livres du scriptorium : sans lui,
			# le drainage rejouait le même sujet tant qu'il restait papier et encre.
			"max": r.get("max_par_passe"),
			"cuites": 0,
		}
		for r in recettes
		if recette_matieres(r)
	]
	# ⚠️ **Un intermédiaire que le lieu consomme lui-même est plafonné** à
	# `STOCK_INTERMEDIAIRE_MAX` en rayon : il ne part jamais au flux (garde `besoins_lieu` du
	# déversement), donc quand la recette aval manque d'un autre intrant, l'amont — seule recette
	# applicable — empilait sans fin (858 boucles de fer à Chartres). Recompté à chaque cuisson.
	plafond_inter = max(1, int(character_stats.STOCK_INTERMEDIAIRE_MAX))

	def _plafonne(p: dict) -> bool:
		if _cle_cible(p["item_id"])[0] not in consommables:
			return False
		deja = sum(int(e.get("qty", 0)) for e in stock_vente if e.get("item_id") == p["item_id"])
		return deja >= plafond_inter

	# ⚠️ **Récits historiques plafonnés** (`utils/recits.py`) : au plus N titres distincts en
	# rayon, un exemplaire de chacun, N selon la catégorie et la cité (capitale). La cité n'est
	# lue que pour une catégorie présente dans les tables — aucun accès base pour les autres.
	plafond_recits = None
	if categorie in character_stats.RECITS_PLAFOND or categorie in character_stats.RECITS_PLAFOND_CAPITALE:
		plafond_recits = recits.plafond(lieu_doc, _cite_du_lieu(lieu_doc))
	_recit_cache: dict[str, dict | None] = {}

	def _resoudre(item_id: str):
		if item_id not in _recit_cache:
			_recit_cache[item_id] = resolve_fn(item_id) if item_id else None
		return _recit_cache[item_id]

	def _recit_refuse(p: dict) -> bool:
		if plafond_recits is None or not recits.est_recit(_resoudre(p["item_id"])):
			return False
		titres = recits.titres_en_rayon({"stock_vente": stock_vente}, _resoudre)
		return not recits.admis(p["item_id"], titres, plafond_recits)

	produits: dict[str, int] = {}
	fired = 0
	while fired < _CONVERSION_CAP:
		# Une recette est applicable seulement si TOUTES ses matières sont disponibles (stock
		# matières + surplus du rayon), qu'elle n'a pas atteint son `max_par_passe` et que son
		# produit, s'il est un intermédiaire du lieu, n'est pas à son plafond.
		applicable = [p for p in prepared
					  if (p["max"] is None or p["cuites"] < int(p["max"]))
					  and all(_dispo(sc) >= qm for (sc, qm) in p["inputs"])
					  and not _plafonne(p)
					  and not _recit_refuse(p)]
		if not applicable:
			break
		chosen = random.choices(applicable, weights=[_poids_tirage(p) for p in applicable])[0]
		for (sc, qm) in chosen["inputs"]:
			_consommer(sc, qm)
		_stock_vente_add(stock_vente, chosen["item_id"], chosen["qp"])
		produits[chosen["item_id"]] = produits.get(chosen["item_id"], 0) + chosen["qp"]
		chosen["cuites"] += 1
		fired += 1

	# Produits finis : matières qu'aucune recette du lieu ne consomme (ex. viande/os
	# décomposés à la boucherie) → mises en rayon lors de la passe.
	for sc in list(stock_mat):
		q = int(stock_mat.get(sc, 0))
		if q > 0 and sc not in consommables:
			item_id = matiere_item_id(sc)
			_stock_vente_add(stock_vente, item_id, q)
			produits[item_id] = produits.get(item_id, 0) + q
			stock_mat[sc] = 0

	# Nettoyage des matières épuisées
	for sc in [k for k, v in stock_mat.items() if v <= 0]:
		del stock_mat[sc]
	# Purge des lignes de rayon vidées par la consommation (comme buy_item).
	lieu_doc["stock_vente"] = [e for e in stock_vente if int(e.get("qty", 0)) > 0]

	return [{"item_id": k, "qty": v} for k, v in produits.items()]


def tenter_production(lieu_doc: dict, recettes: list | None = None) -> list[dict]:
	"""Avec une probabilité `ATELIER_TRANSFO_PROBA`, lance une passe de production (batch) ;
	sinon ne fait rien (la matière reste stockée). Déclenché à chaque vente ET à chaque
	visite du lieu. Mute `lieu_doc` en place ; renvoie les produits ajoutés (vide si pas de
	déclenchement ou rien à produire)."""
	proba = max(0.0, min(1.0, character_stats.ATELIER_TRANSFO_PROBA))
	if random.random() >= proba:
		return []
	return _executer_production_batch(lieu_doc, recettes)


def ecouler_produits_pnj(lieu_doc: dict) -> list[dict]:
	"""Vente PNJ en parallèle : **objet par objet**, chaque produit en rayon (`stock_vente`)
	tire indépendamment sa demande avec proba `VENTE_PNJ_PROBA` — au même tick, certains
	produits s'écoulent, d'autres non (plus réaliste qu'une vente en bloc). Quand un produit
	est demandé, on écoule une fraction `VENTE_PNJ_FRACTION` de son **excédent** (au-dessus du
	stock cible). Les PNJ n'achètent que le surplus : `qty` ne descend jamais sous la cible
	(le joueur garde le stock de base). Mute `lieu_doc` ; renvoie [{item_id, qty}] écoulés
	(vide si rien de demandé/écoulé)."""
	proba = max(0.0, min(1.0, character_stats.VENTE_PNJ_PROBA))
	frac = max(0.0, min(1.0, character_stats.VENTE_PNJ_FRACTION))
	if proba <= 0 or frac <= 0:
		return []
	ecoules = []
	for entry in (lieu_doc or {}).get("stock_vente", []):
		# Chaque produit tire sa propre demande PNJ ce tick (indépendant des autres).
		if random.random() >= proba:
			continue
		item_id = entry.get("item_id")
		qty = int(entry.get("qty", 0))
		if not item_id or qty <= 0:
			continue
		item = resolve_item_ref(item_id)
		if not item:
			continue
		cible = stock_cible_pour(lieu_doc, item)
		excedent = qty - cible
		if excedent <= 0:
			continue
		vendu = int(round(excedent * frac))
		if vendu > 0:
			entry["qty"] = qty - vendu
			ecoules.append({"item_id": item_id, "qty": vendu})
	return ecoules


def _appro_debit_pour(cle: str) -> int:
	"""Débit d'appro d'une clé matière : `APPRO_DEBIT[cle]` si posé ; pour une clé item-ref
	sans entrée dédiée, repli sur la sous-catégorie du doc item (ex. les deux herbes héritent
	de `APPRO_DEBIT["herbe"]` = 0 → pas d'auto-appro, récolte joueur) ; sinon le défaut."""
	debit = character_stats.APPRO_DEBIT
	if cle in debit:
		return int(debit[cle] or 0)
	if str(cle).startswith("item:"):
		sc = item_sous_categorie(get_doc(cle) or {})
		if sc in debit:
			return int(debit[sc] or 0)
	return int(character_stats.APPRO_DEBIT_DEFAUT or 0)


def approvisionner(lieu_doc: dict) -> bool:
	"""Approvisionnement automatique du lieu : injecte les matières « feuilles » dérivées de
	ses recettes (`appro_leaves_categorie`, typiquement les métaux pour l'armurerie), au débit
	`_appro_debit_pour(cle)` (`APPRO_DEBIT`, repli item→sous-cat, sinon `APPRO_DEBIT_DEFAUT`).
	Mute `lieu_doc` ; True si quelque chose a été ajouté.

	**Deux destinations, l'ATELIER et le COMPTOIR.** Le fournisseur livre : une part passe en
	réserve (`stock_matieres`, ce que la production consomme) et une part monte en vitrine
	(`stock_vente`, ce que le joueur peut acheter). Sans la seconde, un intrant brut n'était
	achetable NULLE PART — les quatre payloads du marchand ne lisent que `resolve_stock_vente`,
	et rien ne fait jamais passer une matière de la réserve au rayon (la passe « produits
	finis » de `_executer_production_batch` ne prend que les matières qu'AUCUNE recette du lieu
	ne consomme, donc jamais une feuille). Aucun armurier ne vendait de fer.

	⚠️ **La vitrine est regarnie JUSQU'AU stock cible et JAMAIS au-dessus** — c'est cette
	invariante qui rend le comptoir neutre pour l'atelier, et il ne faut pas la rogner : à la
	cible exactement, le surplus est nul, donc ni la production (`_vente_surplus_entries`, qui
	ne puise que dans le surplus du rayon) ni l'écoulement PNJ ne peuvent y toucher. Un achat
	fait descendre la ligne d'un cran, l'appro suivante la remonte : auto-réparant. Épinglé
	par tests/test_appro_comptoir.py.

	⚠️ **Fail-soft sur un doc générique absent** : `matiere_item_id` peut rendre un id qui
	n'existe pas (`item:branche`, `item:rondin`…). On ne met alors rien en vitrine — la
	matière reste consommable en production, elle n'est simplement pas vendue. Une clé à débit
	nul (`APPRO_DEBIT["herbe"] = 0`, récolte joueur) n'y monte pas non plus, faute de livraison.
	"""
	feuilles = appro_leaves_lieu(lieu_doc)
	if not feuilles:
		return False
	stock = lieu_doc.setdefault("stock_matieres", {})
	rayon = lieu_doc.setdefault("stock_vente", [])
	changed = False
	for cle in feuilles:
		q = _appro_debit_pour(cle)
		if q <= 0:
			continue
		stock[cle] = int(stock.get(cle, 0)) + q
		changed = True
		item_id = matiere_item_id(cle)
		item = resolve_item_ref(item_id)
		if not item:
			continue
		actuel = next((int(e.get("qty", 0)) for e in rayon if e.get("item_id") == item_id), 0)
		manque = min(q, stock_cible_pour(lieu_doc, item) - actuel)
		if manque > 0:
			_stock_vente_add(rayon, item_id, manque)
	return changed


# ── Flux de marchandises entre boutiques d'une même cité ─────────────────────────
# Le POOL DE FLUX de la cité — un `flux_marchand: {item_id: qty}` sur le doc `lieu:*` de la
# ville — où les ateliers dont une recette réclame cette matière viennent puiser à leur propre
# tick. Ce que le boulanger vend aux habitants nourrit l'aubergiste ; le cuir écoulé chez le
# tanneur revient chez le bourrelier.
#
# DEUX ALIMENTATIONS, et il faut les deux :
#   · `_crediter_flux` — une part (`VENTE_PNJ_REDISTRIB`) de ce que les PNJ viennent d'acheter.
#     Aléatoire et menue, c'est la respiration du marché.
#   · `_deverser_surplus_flux` — tout ce qui dépasse le `stock_cible` du rayon, DÉTERMINISTE.
#     C'est ce qui fait réellement circuler une filière : sans lui, il fallait 55 exemplaires
#     en rayon avant qu'une seule unité franchisse les deux arrondis du crédit PNJ, et les
#     sous-produits du dépeçage (os, cuir, tendons) n'atteignaient jamais leur artisan.
#
# ⚠️ **Une seule matière ne se donne jamais toute seule** : `carcasse` reste hors du circuit
# (aucun doc `item:carcasse`, clé jamais écrite en stock — cf. `_matieres_entrantes`, qui
# décompose la bête À LA VENTE). C'est le seul point d'entrée de l'aventurier, et le seul
# verrou de toute l'économie : carcasse accordée, les 614 recettes du monde cuisent.
#
# ⚠️ **Un seul doc partagé, AUCUN scan de voisins**, et ce n'est pas un confort : `lieu:` n'est
# pas dans `_CACHEABLE_PREFIXES` (db/config.py), donc chercher les boutiques sœurs à chaque
# écoulement coûterait un `find_docs` par tick — et la nuit d'auberge tique toutes les
# boutiques de la cité, plusieurs fois chacune. L'appelant ouvre le contexte UNE fois
# (`flux_cite`), le passe à autant de `tick_atelier` qu'il veut, puis le referme
# (`persister_flux`) : une lecture, au plus une écriture.
#
# ⚠️ Champ absent ⇒ comportement d'avant, aucune migration (CLAUDE.md §4) — et `flux=None`
# rend les deux greffes de `tick_atelier` strictement inertes.

def flux_cite(cite_doc: dict | None) -> dict | None:
	"""Ouvre le contexte de flux d'une CITÉ : `{"doc", "pool": {item_id: qty}, "change"}`.
	Renvoie **None** si le doc n'est pas une cité — le tick se comporte alors exactement comme
	avant. Fail-soft sur une quantité illisible en base (ignorée, pas d'exception).

	⚠️ **Garde `categorie == "ville"`** : les cités portent `lieu_parent: "lieu:france"` depuis
	les spécialités de terroir. Sans elle, une cité qui tique elle-même verserait son flux sur
	le doc du PAYS, et les villes se fourniraient entre elles d'un bout à l'autre du royaume.
	Même garde, pour la même raison, que celle de `quetes.lieux_solidaires`."""
	if not est_cite(cite_doc):
		return None
	return ouvrir_flux(cite_doc)


def est_cite(doc: dict | None) -> bool:
	"""Ce lieu est-il une CITÉ — le doc qui porte le flux de ses boutiques et auquel s'arrête
	toute remontée d'ancêtres (`flux_cite`, `quetes.lieux_solidaires`, les échanges des biens
	`utils/echanges_cite`) ? Prédicat UNIQUE : une implantation de la voie de colonisation
	(`type:"implantation"`) l'est aussi — tous ces systèmes la traitent comme une ville
	(docs/lore/systemes/20261112_voie_de_colonisation.md) : ses boutiques partagent SON
	flux, ses PNJ vendent leur production à ses boutiques (`colonisation.echanger`)."""
	return (doc or {}).get("categorie") == "ville" or (doc or {}).get("type") == "implantation"


def ouvrir_flux(doc: dict) -> dict:
	"""Contexte de flux porté par N'IMPORTE QUEL doc (`flux_marchand`) — sans la garde de
	cité de `flux_cite`. Sert au flux PROPRE d'une propriété de joueur (utils/proprietes.py) :
	même pool, même fermeture par `persister_flux`, mais jamais celui de la ville."""
	brut = doc.get("flux_marchand")
	pool = {}
	for cle, q in (brut.items() if isinstance(brut, dict) else ()):
		try:
			q = int(q)
		except (TypeError, ValueError):
			continue
		if q > 0:
			pool[cle] = q
	return {"doc": doc, "pool": pool, "change": False}


def persister_flux(flux: dict | None, save_doc_fn) -> bool:
	"""Referme un contexte de flux : réécrit `flux_marchand` sur le doc de la cité et le sauve
	— UNE fois, et **seulement si le pool a bougé** (sans quoi chaque visite d'une boutique
	paierait une écriture pour rien). Un pool vidé retire le champ plutôt que d'y laisser un
	dict vide. Renvoie True si le doc a été sauvé."""
	if not flux or not flux.get("change"):
		return False
	doc = flux.get("doc")
	if doc is None:
		return False
	pool = {cle: q for cle, q in (flux.get("pool") or {}).items() if q > 0}
	if pool:
		doc["flux_marchand"] = pool
	else:
		doc.pop("flux_marchand", None)
	return save_doc_fn(doc) is not None


def _crediter_flux(flux: dict | None, ecoules: list) -> bool:
	"""Verse au pool de la cité la part `VENTE_PNJ_REDISTRIB` de ce que les PNJ viennent de
	consommer, et **seulement ce dont un atelier a l'usage** (`cles_consommees` : « ça existe
	et c'est nécessaire »). Mute le contexte ; True si le pool a bougé.

	⚠️ Plafonné par clé à `STOCK_CIBLE_DEFAUT` : une matière que personne ne vient chercher ne
	doit pas gonfler indéfiniment le doc de la ville — c'est le défaut de `stock_matieres`,
	seul réservoir non borné du système, qu'on ne reproduit pas ici."""
	if not flux or not ecoules:
		return False
	part = _clamp(float(character_stats.VENTE_PNJ_REDISTRIB), 0.0, 1.0)
	if part <= 0:
		return False
	consommees = cles_consommees()
	plafond = max(1, int(character_stats.STOCK_CIBLE_DEFAUT))
	pool = flux["pool"]
	change = False
	for ligne in ecoules:
		item_id = (ligne or {}).get("item_id")
		qty = int((ligne or {}).get("qty", 0))
		if not item_id or qty <= 0:
			continue
		item = resolve_item_ref(item_id)
		if not item:
			continue
		if (item_id not in consommees and item_sous_categorie(item) not in consommees
				and not item_revendable(item)):
			continue
		verse = int(round(qty * part))
		if verse <= 0:
			continue
		avant = int(pool.get(item_id, 0))
		apres = min(plafond, avant + verse)
		if apres != avant:
			pool[item_id] = apres
			change = True
	if change:
		flux["change"] = True
	return change


def _deverser_surplus_flux(lieu_doc: dict, flux: dict | None, reserve: bool = False) -> bool:
	"""Verse au pool de la cité le surplus de rayon de ce lieu — **ce qui dépasse le
	`stock_cible`**, sans tirage ni arrondi, à la part `FLUX_SURPLUS_PART`. Mute `lieu_doc` et
	le contexte ; True si le pool a bougé.

	C'est la marche qui manquait au flux : jusqu'ici le pool n'était alimenté que par
	`_crediter_flux`, c'est-à-dire par ce que les PNJ venaient d'acheter — quatre portes
	multiplicatives (`ATELIER_TRANSFO_PROBA`, `VENTE_PNJ_PROBA`, puis deux arrondis) avant
	qu'une unité circule. Avec les réglages de la base, il fallait **55 exemplaires en rayon**
	(cible 25) pour qu'une seule unité atteigne la ville, et rien en dessous : les
	sous-produits du dépeçage n'arrivaient jamais chez le tabletier. Le boucher déverse
	maintenant ce qui dépasse sa cible, et les ateliers qui en ont l'usage viennent y puiser.

	Trois gardes, dans l'ordre :
	- **`cles_consommees`**, comme `_crediter_flux` : seule circule une matière dont un atelier
	  a l'usage quelque part. Un produit fini que personne ne cuisine reste en vitrine et finit
	  chez les PNJ.
	- ⚠️ **On saute ce que le lieu CONSOMME lui-même** (`besoins_lieu`) — miroir exact de la
	  garde `lieu_produit` de `puiser_flux`. Le surplus de rayon EST la matière du prochain
	  batch (`_executer_production_batch`, pool unifié) : sans cette garde, un atelier
	  expédierait à la ville l'intermédiaire qu'il vient de cuire pour sa propre recette de
	  niveau supérieur, et ne pourrait pas le reprendre (`lieu_produit` le lui interdit).
	- **Plafond par clé à `STOCK_CIBLE_DEFAUT`**, comme le crédit PNJ : ce qui ne rentre pas
	  reste en rayon, où les PNJ le reprendront. Auto-régulé, aucun réservoir non borné.

	⚠️ Le rayon ne descend jamais sous sa cible : le joueur trouve toujours de quoi acheter.

	**`reserve=True` — la RÉSERVE MORTE part aussi** : une clé de `stock_matieres` qu'aucune
	recette du lieu ne consomme (les crins de la boucherie, issus du dépeçage) ne se mettait en
	rayon qu'au déclenchement d'une passe de production (`ATELIER_TRANSFO_PROBA`) ; elle va
	désormais au pool à chaque tick, mêmes gardes et même plafond. Réservé aux boutiques de
	ville (`tick_detaille`, `appro=True`) : la réserve d'un marchand de propriété est ce que son
	propriétaire lui a confié."""
	if not flux or not lieu_doc:
		return False
	part = _clamp(float(character_stats.FLUX_SURPLUS_PART), 0.0, 1.0)
	if part <= 0:
		return False
	rayon = (lieu_doc or {}).get("stock_vente") or []
	stock_mat = (lieu_doc or {}).get("stock_matieres") or {}
	if not rayon and not (reserve and stock_mat):
		return False
	consommees = cles_consommees()
	besoins = set(besoins_lieu(lieu_doc))
	plafond = max(1, int(character_stats.STOCK_CIBLE_DEFAUT))
	pool = flux["pool"]
	change = False
	for cle in (list(stock_mat) if reserve else ()):
		qty = int(stock_mat.get(cle, 0) or 0)
		if qty <= 0 or cle in besoins:
			continue
		item_id = cle if cle.startswith("item:") else matiere_item_id(cle)
		item = resolve_item_ref(item_id)
		if not item:
			continue   # `carcasse` et consorts : aucun doc, la clé ne circule jamais
		sous_cat = item_sous_categorie(item)
		if sous_cat in besoins or not ({cle, item_id, sous_cat} & consommees):
			continue
		avant = int(pool.get(item_id, 0))
		verse = min(int(qty * part), plafond - avant)
		if verse <= 0:
			continue
		if verse >= qty:
			del stock_mat[cle]
		else:
			stock_mat[cle] = qty - verse
		pool[item_id] = avant + verse
		change = True
	for entry in rayon:
		item_id = entry.get("item_id")
		qty = int(entry.get("qty", 0))
		if not item_id or qty <= 0:
			continue
		item = resolve_item_ref(item_id)
		if not item:
			continue
		sous_cat = item_sous_categorie(item)
		if item_id not in consommees and sous_cat not in consommees and not item_revendable(item):
			continue
		if item_id in besoins or sous_cat in besoins:
			continue
		# Miroir de la garde précédente : un revendeur ne renvoie pas à la ville ce qu'il y a pris.
		if lieu_revend(lieu_doc, item):
			continue
		excedent = qty - stock_cible_pour(lieu_doc, item)
		if excedent <= 0:
			continue
		avant = int(pool.get(item_id, 0))
		verse = min(int(excedent * part), plafond - avant)
		if verse <= 0:
			continue
		entry["qty"] = qty - verse
		pool[item_id] = avant + verse
		change = True
	if change:
		flux["change"] = True
	return change


def puiser_flux(lieu_doc: dict, flux: dict | None) -> bool:
	"""Ce lieu retire du pool de sa cité les matières que SES recettes réclament (`besoins_lieu`,
	portée géographique comprise) et les verse en **RÉSERVE** (`stock_matieres`), sous la clé de
	`cle_matiere_lieu` — exactement le chemin d'une vente au marchand. Mute `lieu_doc` et le
	contexte ; True si quelque chose a été pris.

	⚠️ **On saute ce que le lieu PRODUIT** : sans cette garde, un atelier dont un produit est
	aussi l'intrant d'une de ses propres recettes (corde → arc) reprendrait sans fin ce qu'il
	vient de vendre aux PNJ, et l'écoulement deviendrait un tour de manège.

	⚠️ **Une PART de la ligne, pas la ligne entière** (`FLUX_PART_MAX`, plancher d'une unité) :
	le pool est un bien commun et trois ateliers peuvent réclamer le même cuir. À 1 le premier
	qui tique rafle tout et ses sœurs trouvent zéro — c'est le comportement d'avant, et il
	rendait le flux illisible dès qu'une cité avait deux preneurs pour la même matière."""
	if not flux or not lieu_doc:
		return False
	pool = flux["pool"]
	if not pool:
		return False
	besoins = set(besoins_lieu(lieu_doc))
	if not besoins:
		return False
	part = _clamp(float(character_stats.FLUX_PART_MAX), 0.0, 1.0)
	if part <= 0:
		return False
	categorie = lieu_doc.get("categorie")
	stock = lieu_doc.setdefault("stock_matieres", {})
	pris = False
	for item_id in list(pool):
		qty = int(pool.get(item_id, 0))
		if qty <= 0:
			continue
		item = resolve_item_ref(item_id)
		if not item:
			continue
		if item_id not in besoins and item_sous_categorie(item) not in besoins:
			continue
		if lieu_produit(lieu_doc, item):
			continue
		cle = cle_matiere_lieu(categorie, item, lieu_doc)
		if not cle:
			continue
		prend = min(qty, max(1, int(qty * part)))
		if prend <= 0:
			continue
		stock[cle] = int(stock.get(cle, 0)) + prend
		if prend >= qty:
			del pool[item_id]
		else:
			pool[item_id] = qty - prend
		pris = True
	if pris:
		flux["change"] = True
	return pris


def puiser_revente(lieu_doc: dict, flux: dict | None) -> bool:
	"""Un revendeur (étable) prend au pool de sa cité le harnachement qu'il revend et le pose
	en RAYON (`stock_vente`). Mute `lieu_doc` et le contexte ; True si quelque chose a été pris.

	Même part que `puiser_flux` (`FLUX_PART_MAX`, plancher d'une unité : le pool est un bien
	commun), et le rayon n'est regarni **que jusqu'au `stock_cible`** — comme la vitrine
	d'`approvisionner` : au-delà, le surplus irait aux PNJ et l'étable viderait la ville."""
	if not flux or not lieu_doc or not montures.lieu_vend_montures(lieu_doc):
		return False
	pool = flux["pool"]
	part = _clamp(float(character_stats.FLUX_PART_MAX), 0.0, 1.0)
	if not pool or part <= 0:
		return False
	rayon = lieu_doc.setdefault("stock_vente", [])
	pris = False
	for item_id in list(pool):
		qty = int(pool.get(item_id, 0))
		if qty <= 0:
			continue
		item = resolve_item_ref(item_id)
		if not item or not item_revendable(item):
			continue
		actuel = next((int(e.get("qty", 0)) for e in rayon if e.get("item_id") == item_id), 0)
		prend = min(qty, max(1, int(qty * part)), stock_cible_pour(lieu_doc, item) - actuel)
		if prend <= 0:
			continue
		_stock_vente_add(rayon, item_id, prend)
		if prend >= qty:
			del pool[item_id]
		else:
			pool[item_id] = qty - prend
		pris = True
	if pris:
		flux["change"] = True
	return pris


def tick_atelier(lieu_doc: dict, recettes: list | None = None, flux: dict | None = None) -> bool:
	"""Tick marché à appeler à chaque vente/visite : puise au flux de la cité, approvisionne le
	lieu selon sa catégorie, tente une passe de production puis un écoulement PNJ des produits
	finis — dont une part repart au flux. Renvoie True si le **doc lieu** a changé (→ l'appelant
	save) ; le doc de la cité, lui, se referme par `persister_flux`.

	⚠️ **L'ordre n'est pas cosmétique** : on puise AVANT d'écouler, sinon une boutique
	reprendrait dans le même tick ce qu'elle vient de vendre aux habitants. Puiser en premier
	laisse aussi la matière reçue passer à la production du tick même.
	⚠️ Le **déversement du surplus vient en DERNIER**, après l'écoulement PNJ : les habitants
	servis les premiers gardent leur part (sans quoi le rayon serait toujours à la cible quand
	`ecouler_produits_pnj` passe, et la vente PNJ mourrait en silence) ; la ville récupère ce
	qu'ils n'ont pas pris.
	⚠️ `flux=None` (lieu sans cité, fixture de test) ⇒ les trois greffes sont inertes et le tick
	est **strictement** celui d'avant."""
	return tick_detaille(lieu_doc, recettes, flux)[0]


def tick_detaille(lieu_doc: dict, recettes: list | None = None, flux: dict | None = None,
				  appro: bool = True, ecouler=None) -> tuple[bool, list]:
	"""Cœur de `tick_atelier` : `(change, ecoules)`, les ventes PNJ en clair.

	`appro=False` saute l'approvisionnement GRATUIT de la catégorie : c'est le tick d'un
	marchand employé dans une propriété (utils/proprietes.produire), qui ne produit qu'à
	partir de ce qu'on lui a confié et du flux de SON lieu — et dont les ventes deviennent la
	caisse du propriétaire, d'où le besoin de les connaître. `ecouler` remplace la vente PNJ
	de boutique (qui n'écoule que l'EXCÉDENT au-dessus d'une cible de 25 : un marchand à
	domicile ne vendrait jamais rien) ; même contrat `lieu_doc -> [{item_id, qty}]`."""
	puise = puiser_flux(lieu_doc, flux)
	puise = puiser_revente(lieu_doc, flux) or puise
	approvisionne = approvisionner(lieu_doc) if appro else False
	produits = tenter_production(lieu_doc, recettes)
	# Famille du scriptorium : toujours une planche en rayon (`scriptorium.garnir_planche`),
	# hors production et hors de sa probabilité. Boutique de la cité seulement (`appro`) : le
	# marchand d'une propriété ne vend que ce qu'on lui confie. Import PARESSEUX (cycle).
	garni = False
	if appro:
		from utils import scriptorium
		garni = scriptorium.garnir_planche(lieu_doc, get_doc, save_doc)
	ecoules = (ecouler or ecouler_produits_pnj)(lieu_doc)
	_crediter_flux(flux, ecoules)
	deverse = _deverser_surplus_flux(lieu_doc, flux, reserve=appro)
	return bool(puise or approvisionne or produits or garni or ecoules or deverse), ecoules


def convertir_apres_achat(lieu_doc: dict, item_doc: dict, flux: dict | None = None) -> bool:
	"""Absorbe l'objet acheté en matières (`stock_matieres`) puis lance un `tick_atelier`
	(production + écoulement PNJ, probabilistes). Mute `lieu_doc` en place (l'appelant
	persiste). `flux` : contexte de flux de la cité, simplement relayé au tick. Renvoie True si
	quelque chose a changé."""
	# Import PARESSEUX : évite le cycle marche ⇄ scriptorium (utils/scriptorium.py importe
	# `utils.marche` au niveau module). Ce site (« vente »/rachat) est le 4ᵉ des sites qui
	# résolvent explicitement leurs recettes — un scriptorium y ajoute son petit lot de
	# recettes virtuelles (sort/recette/carte), scopées à SON lieu_parent.
	from utils import scriptorium
	recettes = scriptorium.recettes_effectives(lieu_doc, find_docs, get_doc, save_doc)
	absorber_achat(lieu_doc, item_doc, recettes)
	return tick_atelier(lieu_doc, recettes, flux)


def absorber_achat(lieu_doc: dict, item_doc: dict, recettes: list | None = None, qty: int = 1) -> None:
	"""Ce qu'une boutique fait d'un objet qu'elle vient d'acheter, SANS tick : un bien qu'elle
	produit repart en rayon (revendable), tout autre objet entre en réserve (`stock_matieres`),
	une carcasse décomposée par la table du dépeçage (recettes `carcasse → X` du lieu).
	Source unique de `convertir_apres_achat` (vente d'un joueur) et des ventes d'un bien de
	joueur à la cité (`utils/echanges_cite`). Mute `lieu_doc`."""
	qty = max(0, int(qty))
	if not qty:
		return
	# Rachat d'un bien que le lieu produit : il repart en rayon (re-vendable), pas en matières.
	if lieu_produit(lieu_doc, item_doc):
		item_id = (item_doc or {}).get("item") or (item_doc or {}).get("_id")
		if item_id:
			_stock_vente_add(lieu_doc.setdefault("stock_vente", []), item_id, qty)
		return
	recettes = recettes if recettes is not None else recettes_lieu(lieu_doc)
	stock_mat = lieu_doc.setdefault("stock_matieres", {})
	# Table de quantités du dépeçage : recettes `carcasse → <matiere>` du lieu (boucherie).
	qmap = {
		r.get("objet_final"): int(r.get("quantite_produite", 1) or 1)
		for r in recettes if r.get("matiere_premiere_sous_categorie") == "carcasse"
	}
	for _ in range(qty):
		for cle, q in _matieres_entrantes(item_doc, qmap, lieu_doc.get("categorie"), lieu_doc):
			stock_mat[cle] = int(stock_mat.get(cle, 0)) + q


# Achat groupé : jusqu'à LOT_ACHAT_MAX exemplaires en un geste (rayon ET commande).
LOT_ACHAT_MAX = 10


def quantite_lot(valeur) -> int | None:
	"""`quantite` d'une requête d'achat groupé : absente ⇒ 1 (comportement d'avant) ;
	hors de `1..LOT_ACHAT_MAX` ou illisible ⇒ None (l'appelant refuse)."""
	if valeur is None:
		return 1
	try:
		n = int(valeur)
	except (TypeError, ValueError):
		return None
	return n if 1 <= n <= LOT_ACHAT_MAX and not isinstance(valeur, bool) else None


def prix_lot_achat(relation_doc: dict | None, item_id: str, pmin: int, pmax: int,
				   qty: int, cible: int, n_max: int = LOT_ACHAT_MAX) -> list[int]:
	"""Coûts CUMULÉS en cuivre d'un achat groupé : `[prix de 1, de 2, …]`, au plus
	`min(n_max, qty)` entrées. Chaque exemplaire se paie au prix du rayon RESTANT (comme
	s'il était acheté seul, l'un après l'autre) : la même source sert la liste et `buy_item`."""
	out, total = [], 0
	for k in range(max(0, min(int(n_max), int(qty)))):
		total += prix_marche(relation_doc, item_id, pmin, pmax, "achat", int(qty) - k, cible)
		out.append(total)
	return out


def resolve_stock_vente(lieu_doc: dict, relation_doc: dict | None = None) -> list[dict]:
	"""Stock de vente du lieu résolu en lignes affichables : item résolu + qty + prix
	courant à l'achat (négocié ou base pondéré relation) + fourchette min–max.

	⚠️ Un traité, un recueil ou une carte du scriptorium (`scriptorium.contenu_scelle`) perd
	`description` et `carte` et porte `contenu_scelle: True` : leur contenu EST la marchandise.
	Import tardif : `scriptorium` importe ce module."""
	from utils import scriptorium
	out = []
	ingredients = None   # lu à la première ligne seulement : un rayon vide ne lit rien
	for entry in (lieu_doc or {}).get("stock_vente", []):
		item_id = entry.get("item_id")
		qty = int(entry.get("qty", 0))
		if not item_id or qty <= 0:
			continue
		item = resolve_item_ref(item_id)
		if not item:
			continue
		pmin, pmax = prix_achat_lieu(lieu_doc, item, item_id)
		cible = stock_cible_pour(lieu_doc, item)
		prix_cuivre = prix_marche(relation_doc, item_id, pmin, pmax, "achat", qty, cible)
		negocie = (relation_doc or {}).get("prix_negocies", {}).get(item_id, {}).get("achat") is not None
		ligne = {
			"item_id": item_id,
			"nom": item.get("nom"),
			"icon": item.get("icon"),
			"poids": round(float(item.get("poids", 0) or 0), 2),
			"qty": qty,
			"prix_cuivre": prix_cuivre,
			"prix": cuivre_to_purse(prix_cuivre),
			"prix_min": pmin,
			"prix_max": pmax,
			"prix_min_purse": cuivre_to_purse(pmin),
			"prix_max_purse": cuivre_to_purse(pmax),
			"negocie": negocie,
			# Achat groupé (⋮ de la ligne) : coût cumulé de 1, 2, … exemplaires.
			"prix_lot": prix_lot_achat(relation_doc, item_id, pmin, pmax, qty, cible),
			**fiche_item_fields(item),
		}
		if ingredients is None:
			ingredients = ingredients_sorts_monde()
		ligne["filtres"] = filtres_boutique.filtres_item(item, ingredients, items_issus_trophee())
		if scriptorium.contenu_scelle(item):
			ligne.pop("description", None)
			ligne.pop("carte", None)
			ligne.pop("images", None)
			ligne["contenu_scelle"] = True
		out.append(ligne)
	return out
