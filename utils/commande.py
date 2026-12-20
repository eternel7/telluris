"""Commandes auprès d'un artisan (pur) : faire fabriquer ce qui n'est pas en rayon.

DEUX capacités distinctes, et c'est la distinction qui porte tout le système :

1. **Prendre une commande** — `lieu_prend_commandes`, entièrement DÉRIVÉ : tout atelier sait
   refaire ce que ses recettes produisent déjà, même si sa vitrine est vide. Aucun tag, aucun
   contenu à écrire, aucune migration. Une échoppe sans recettes ne prend aucune commande —
   ni une boucherie, dont les seize recettes ne rendent que des matières.
2. **Fabriquer sur mesure** — `lieu_fabrique_sur_mesure` : assembler une VARIANTE inédite à
   partir de matières. Réservé aux grandes maisons (`LIEU_CATEGORIES_FUSION`) ou à un artisan
   promu par le tag `sur_mesure`. ⚠️ C'est la SEULE porte de `fabrication.assurer_variante` :
   hors d'un grand magasin, aucun doc `item:`/`recette:` n'est jamais créé.

⚠️ **Une MATIÈRE ou un DEMI-PRODUIT ne se commande pas** (`marche.item_commandable`) : l'Arsenal
de Lutèce proposait « Hampe », « Cuir » et « Acier plissé » à côté de ses 133 armes et armures.
Le tag `commandable` sur un doc item déroge à cette règle, **mais jamais au sur-mesure** : on ne
façonne pas un lingot à la demande, fût-il remis au catalogue (`marche.est_intermediaire`).
Plus largement, le sur-mesure ne vaut que pour une pièce `marche.est_personnalisable` : un
livre, un document, une munition, un piège ou une miche se commandent tels quels.

⚠️ **La commande passe AVANT le flux de la cité.** Ce que l'artisan n'a ni en réserve ni en
rayon, il le prend dans le pool `flux_marchand` de sa ville — en entier, sans la part
`FLUX_PART_MAX` que subissent les ateliers au tick, et même s'il produit lui-même la matière.

⚠️ **L'étable prend commande sans rien produire** (`lieu_commande_revente`) : son catalogue est
le harnachement que les boutiques de SA cité fabriquent, et la pièce vient du pool de la cité
puis du rayon de l'une d'elles (`sourcer_revente`) — jamais de son propre rayon, où le joueur
l'achèterait directement.

Ce qui donne la trichotomie voulue sans authorer un seul doc : petit magasin (rayon seul) /
artisan (son catalogue) / grand magasin (+ le sur-mesure), la fusion de catégories élargissant
déjà mécaniquement le catalogue ET les matières acceptées d'une grande maison.

Logique pure : accès DB injectés (`get_doc_fn`), on MUTE le personnage sans jamais le sauver —
l'appelant persiste. Tunables lus VIA le module `character_stats` (réglables à chaud).

⚠️ **Le statut d'une commande est DÉRIVÉ de l'horloge, jamais avancé par un tick** : aucun tick
de fond n'existe dans ce jeu (CLAUDE.md §5). `statut()` lit `pret_at` ; seuls les gestes du
joueur (passer, retirer, annuler, passer la nuit à l'auberge) écrivent.

⚠️ **La commande vit sur le doc PERSONNAGE.** Prélever les matières et inscrire la commande se
font dans la même mutation, donc dans le même `save_doc` : la double consommation et la double
fabrication sont impossibles par construction, sans transaction inter-documents (§8/§18 du
cahier des charges).
"""

import random
import time
import uuid

from models import character_stats
from utils import fabrication, marche, montures
from utils.characters import (
	item_ref_id, item_sous_categorie, poids_bounds, tirer_poids, resolve_item_ref,
)

TAG_SUR_MESURE = "sur_mesure"

# Préfixe des tags qui ouvrent une matière à une FAMILLE de pièces : `fabrication_arme`,
# `fabrication_armure`, `fabrication_bijou`… La donnée dit elle-même ce à quoi elle sert.
TAG_FABRICATION_PREFIXE = "fabrication_"
# Matériau d'une armure, posé par `dev/gen_trophees_legendaires.py`.
TAGS_MATERIAU_ARMURE = ("armure_tissu", "armure_cuir", "armure_metal")
# Forme d'une arme qui ouvre une famille à elle seule (Auteur, 20/12/2026) : le bois entre dans
# une arme d'HAST (`fabrication_hast`), jamais dans une épée — `fabrication_arme` les ouvrirait toutes.
TAGS_FORME_ARME = ("hast",)

# États persistés sur la commande. Les états de DÉROULEMENT (`en_fabrication`, `terminee`,
# `expiree`) ne sont jamais écrits : ils se lisent sur l'horloge.
ETAT_ATTENTE_MATERIAUX = "en_attente_materiaux"
ETAT_PAYEE = "payee"
ETAT_LIVREE = "livree"
ETAT_ANNULEE = "annulee"
ETAT_IMPOSSIBLE = "impossible"

ETAT_EN_FABRICATION = "en_fabrication"
ETAT_TERMINEE = "terminee"
ETAT_EXPIREE = "expiree"

# Ce qui ne bouge plus tout seul : rendu tel quel par `statut()`.
ETATS_FIGES = frozenset({ETAT_ATTENTE_MATERIAUX, ETAT_LIVREE, ETAT_ANNULEE, ETAT_IMPOSSIBLE})
# Ce que `purger_commandes` balaie. ⚠️ `expiree` n'en est PAS : une commande perdue doit rester
# visible au joueur qui revient trop tard, sinon elle s'évapore sans qu'il sache pourquoi. Il
# l'écarte lui-même (`oublier`).
ETATS_PURGEABLES = frozenset({ETAT_LIVREE, ETAT_ANNULEE, ETAT_IMPOSSIBLE})


def now_epoch() -> int:
	"""Epoch entier — miroir de `scriptorium.now_epoch`. Local pour ne pas tirer `utils.quetes`
	derrière ce module."""
	return int(time.time())


# ── Les deux capacités ──────────────────────────────────────────────────────────

def lieu_prend_commandes(lieu_doc: dict, get_doc_fn=None, voisins=None) -> bool:
	"""Cet atelier accepte-t-il une commande ? DÉRIVÉ : son catalogue ÉPURÉ n'est pas vide.

	⚠️ Pas de prédicat « categorie OU tag » ici, contrairement aux six capacités de
	`utils/capacites.py` : savoir refaire ce qu'on fabrique déjà n'est pas une capacité qu'on
	accorde, c'est une conséquence. Un comptoir sans recettes (façade de guilde, échoppe de
	revente) rend naturellement False.

	⚠️ « Son catalogue n'est pas vide » et non « il a des recettes » : une boucherie en a
	seize et ne produit que des matières (viande, foie, os, tendons). Quinze boutiques du
	dump sont dans ce cas — onze boucheries et quatre tanneries — et leur section Commande
	n'aurait rien à montrer.

	`voisins` : les boutiques de la cité, pour une étable seulement (`catalogue_commandable`)."""
	return bool(catalogue_commandable(lieu_doc, get_doc_fn, voisins))


def lieu_commande_revente(lieu_doc: dict | None) -> bool:
	"""Ce lieu prend-il commande de ce qu'il REVEND sans le produire ? L'étable, pour le
	harnachement (même prédicat que `marche.puiser_revente`)."""
	return montures.lieu_vend_montures(lieu_doc)


def voisins_cite(lieu_doc: dict | None, find_docs_fn) -> list:
	"""Les boutiques de la cité de ce lieu (lui exclu) — à n'appeler QUE pour un revendeur :
	`lieu:` est hors du cache de requête, un `find_docs` par rendu de chaque boutique serait
	payé pour rien. Même requête que la nuit d'auberge."""
	parent = (lieu_doc or {}).get("lieu_parent")
	if not parent or not find_docs_fn:
		return []
	soi = (lieu_doc or {}).get("_id")
	return [v for v in (find_docs_fn({"type": "lieu", "lieu_parent": parent}) or [])
			if v.get("_id") != soi]


def lieu_fabrique_sur_mesure(lieu_doc: dict) -> bool:
	"""Ce lieu sait-il inventer une variante ? Même idiome que les cinq prédicats historiques
	(`auberge.lieu_est_taverne`…) : `categorie` accordante **OU** tag — le OU évite toute
	migration et ouvre la capacité à n'importe quel lieu par la donnée seule.

	⚠️ Les catégories accordantes sont relues depuis `LIEU_CATEGORIES_FUSION` et non recopiées :
	ouvrir une grande maison de plus ne doit pas obliger à penser à deux endroits (même
	dérivation que `CHA_MARCHAND_PAR_CATEGORIE`)."""
	if not lieu_doc:
		return False
	return (lieu_doc.get("categorie") in character_stats.LIEU_CATEGORIES_FUSION
			or TAG_SUR_MESURE in (lieu_doc.get("tags") or []))


# ── Ce que l'atelier sait faire ─────────────────────────────────────────────────

def catalogue_commandable(lieu_doc: dict, get_doc_fn=None, voisins=None) -> list:
	"""Item_ids que ce lieu sait produire **et qu'on peut lui commander**, triés. Fusion de
	catégories et portée de terroir comprises (`marche.produits_lieu` prend le doc).

	⚠️ Les MATIÈRES et DEMI-PRODUITS sont écartés (`marche.item_commandable`) : l'Arsenal de
	Lutèce proposait « Hampe », « Cuir » et « Acier plissé » à côté de ses 133 armes et
	armures. Un demi-produit s'achète au rayon, il ne se commande pas à façon — sauf
	dérogation explicite par le tag `commandable` sur son doc item.

	`get_doc_fn` optionnel : sans lui, `marche.item_commandable` lit la base lui-même
	(mémoïsé). Les appelants qui tiennent déjà `get_doc` le passent.

	**Étable** (`lieu_commande_revente`) : le harnachement (`marche.item_revendable`) que
	produit au moins une des `voisins` — sans eux, catalogue vide (comportement d'avant). Les
	autres revendeurs sont écartés : une étable ne commande pas chez sa voisine."""
	if not lieu_doc:
		return []
	if lieu_commande_revente(lieu_doc):
		produits = set().union(*(marche.produits_lieu(v) for v in (voisins or [])
								 if not lieu_commande_revente(v)))
		def garde(i):
			doc = get_doc_fn(i) if get_doc_fn else resolve_item_ref(i)
			return marche.item_revendable(doc) and marche.item_commandable(i, doc)
		return sorted(i for i in produits if garde(i))
	produits = marche.produits_lieu(lieu_doc)
	return sorted(i for i in produits
				  if marche.item_commandable(i, get_doc_fn(i) if get_doc_fn else None))


def recette_pour(lieu_doc: dict, item_id: str):
	"""La recette de CE lieu qui produit `item_id`, ou None. La première trouvée fait foi :
	`recettes_lieu` sert la catégorie propre en tête, donc la recette maison prime sur celle
	d'un métier réuni. Puis les recettes à TROPHÉE (`marche.recettes_trophee_lieu`), absentes
	du tick mais commandables : leur trophée, seul le client l'apporte (`sourcer`)."""
	if not item_id:
		return None
	for r in marche.recettes_lieu(lieu_doc) + marche.recettes_trophee_lieu(lieu_doc):
		if marche.objet_final_item_id(r.get("objet_final", "")) == item_id:
			return r
	return None


def fabrication_valide(item_doc: dict) -> bool:
	"""Le bloc `fabrication` de ce doc apporte-t-il quelque chose ? Délégué à
	`fabrication.apporte`, source unique de ce qu'est un bloc bien formé : un bloc absent, mal
	formé ou vide ne fait pas une matière de sur-mesure. Une matière sans apport ne ferait que
	renchérir la pièce sans rien y changer."""
	return fabrication.apporte(item_doc)


def tags_fabrication(base_doc: dict) -> set:
	"""Les tags qui ouvrent une matière à CETTE pièce : `fabrication_<categorie>` et
	`fabrication_<sous_categorie>` de l'objet à façonner (`arme`, `armure`, `bijou`…)."""
	if not base_doc:
		return set()
	cles = [base_doc.get("categorie"), item_sous_categorie(base_doc)]
	# Matériau d'une armure (`armure_tissu` / `armure_cuir` / `armure_metal`) : une matière
	# `fabrication_armure_metal` n'entre que dans le métal ; `fabrication_armure` reste
	# ouverte à toutes les armures.
	cles += [t for t in (base_doc.get("tags") or []) if str(t) in TAGS_MATERIAU_ARMURE]
	# Forme d'une arme (`hast`) : une matière `fabrication_hast` n'entre que dans les armes d'hast.
	if base_doc.get("categorie") == "arme":
		cles += [t for t in (base_doc.get("tags") or []) if str(t) in TAGS_FORME_ARME]
	return {TAG_FABRICATION_PREFIXE + str(c) for c in cles if c}


def matiere_acceptee(lieu_doc: dict, item_doc: dict, base_doc: dict | None = None) -> bool:
	"""Cette matière peut-elle entrer dans la pièce ? DEUX portes, et il suffit d'une :

	- le **tour de main de la maison** — même critère que ce qu'elle achète au joueur
	  (`besoins_lieu` : id d'item ou sous-catégorie). Un cirier refuse donc le métal, un
	  armurier refuse la cire — §10 du cahier des charges ;
	- le **tag de la matière** — `fabrication_<categorie>` / `fabrication_<sous_categorie>`
	  de la PIÈCE à façonner : la matière désigne elle-même la famille d'objets où elle
	  s'emploie, sans passer par les recettes du lieu (une maison qui ne travaille pas la
	  gemme peut la sertir sur une épée si la gemme porte `fabrication_arme`).

	⚠️ Sans `base_doc`, cette seconde porte reste FERMÉE : on ne sait pas ce qu'on façonne,
	donc aucune famille ne s'applique. Les appelants du sur-mesure passent la pièce.

	Dans les deux cas le bloc `fabrication` doit être renseigné (`fabrication_valide`)."""
	if not fabrication_valide(item_doc):
		return False
	item_id = item_doc.get("item") or item_doc.get("_id")
	if any(correspond(item_id, item_doc, cle) for cle in marche.besoins_lieu(lieu_doc)):
		return True
	return bool(tags_fabrication(base_doc) & set(item_doc.get("tags") or []))


def matieres_disponibles(lieu_doc: dict, base_doc: dict, porteurs, get_doc_fn) -> list:
	"""Ce qu'on peut mettre dans CETTE pièce ICI : `[{"item_id", "qty", "qty_sac"}, …]` trié
	par id. TROIS provenances, une seule règle d'admission (`matiere_acceptee`) :

	- le **rayon** de l'artisan (`stock_vente`), que le joueur paiera au comptoir ;
	- les **sacs de l'expédition**, que `sourcer` prélève EN PREMIER, donc sans rien facturer ;
	- le **catalogue du monde** (`marche.matieres_fabrication`), pour tout ce que la maison
	  accepterait sans l'avoir : `qty == qty_sac == 0` dit « ni ici ni sur vous ».

	Les deux dernières ne sont pas du confort. Sans les sacs, le tag `fabrication_<famille>` ne
	servirait qu'à filtrer la vitrine : une gemme achetée au joaillier d'en face ne pourrait
	jamais être sertie, puisque l'armurier n'en vend pas. Sans le catalogue, le joueur ne
	saurait même pas que la pièce peut la recevoir — il ne peut pas deviner ce qu'aucune des
	deux listes ne montre. Choisie sans être là, la matière part en `manquantes` : la commande
	naît `en_attente_materiaux`, rien n'est prélevé ni débité, et « Relancer » la reprend au
	retour du joueur (§7 cas C).

	⚠️ Les sacs sont balayés exactement comme `emplacements_fournis` les balaie (les
	références de `inventaire`, porteurs compris) : proposer ce que la dépense ne saurait pas
	prendre afficherait une matière aussitôt portée `manquantes`.

	⚠️ Une matière vue plusieurs fois ne fait qu'UNE ligne — c'est le même objet, et le sac
	passe d'abord. Le rayon reste compté à part pour que le client sache s'il la fournit.

	`get_doc_fn` n'est appelé qu'une fois par id : `matiere_acceptee` relit les besoins du
	lieu, et un sac de trente objets ne doit pas le faire trente fois."""
	lignes: dict[str, dict] = {}
	admises: dict[str, bool] = {}

	def _admise(item_id: str) -> bool:
		if item_id not in admises:
			doc = get_doc_fn(item_id)
			# Proposée seulement si elle donne à la pièce un bonus ou un malus.
			admises[item_id] = (bool(doc) and matiere_acceptee(lieu_doc, doc, base_doc)
								and fabrication.change_la_piece(base_doc, doc))
		return admises[item_id]

	def _ligne(item_id: str) -> dict:
		return lignes.setdefault(item_id, {"item_id": item_id, "qty": 0, "qty_sac": 0})

	for entree in (lieu_doc or {}).get("stock_vente", []) or []:
		item_id = entree.get("item_id")
		qty = int(entree.get("qty", 0) or 0)
		if item_id and qty > 0 and _admise(item_id):
			_ligne(item_id)["qty"] += qty

	for porteur in (porteurs or []):
		for ref in (porteur or {}).get("inventaire", []) or []:
			item_id = item_ref_id(ref)
			if item_id and _admise(item_id):
				_ligne(item_id)["qty_sac"] += 1

	# Le catalogue en dernier : il n'apporte aucune quantité, seulement l'existence de la
	# ligne. Les deux passes précédentes ont déjà posé leurs compteurs, `_ligne` ne les
	# écrase pas.
	for item_id in marche.matieres_fabrication():
		if _admise(item_id):
			_ligne(item_id)

	return [lignes[cle] for cle in sorted(lignes)]


# ── Approvisionnement des matières (§7 : les trois cas) ─────────────────────────

def correspond(item_id: str, item_doc: dict, cle: str) -> bool:
	"""Cet objet répond-il à une clé de recette ? SOURCE UNIQUE des trois appariements du
	module (sac du joueur, rayon de l'artisan, matière acceptée).

	Une clé de recette est polymorphe (`marche.recette_matieres`) : un id d'item OU une
	sous-catégorie. Les deux premiers tests couvrent ces cas.

	⚠️ Le TROISIÈME n'est pas du zèle. Le marché résout une clé sous-catégorie en
	`item:<clé>` (`marche.matiere_item_id`, overrides compris) sans jamais relire la
	`sous_categorie` du doc obtenu — et les deux divergent en base : `item:argent` porte
	`sous_categorie: "metaux_precieux"` alors que les 17 recettes d'armurerie le désignent
	par la clé `argent`. Sans cette ligne, un joueur portant un lingot d'argent ne pourrait
	pas le fournir, et aucun artisan n'accepterait l'argent en sur-mesure."""
	if not item_id:
		return False
	return (item_id == cle
			or item_sous_categorie(item_doc or {}) == cle
			or marche.matiere_item_id(cle) == item_id)


def _ref_satisfait(ref, cle: str, get_doc_fn) -> bool:
	"""Une référence d'inventaire répond-elle à une clé de recette ?"""
	item_id = item_ref_id(ref)
	if not item_id:
		return False
	if item_id == cle or marche.matiere_item_id(cle) == item_id:
		return True   # sans lecture DB quand l'id suffit
	return correspond(item_id, get_doc_fn(item_id), cle)


def emplacements_fournis(besoins, porteurs, get_doc_fn, retenus=None) -> tuple:
	"""`(trouves, manquants)` où `trouves` = `[{"cle", "porteur", "index", "item_id"}, …]`.

	Balaie les sacs de TOUTE l'expédition (`recrutement.porteurs_effectifs` côté appelant) :
	une bête de somme qui porte le lingot doit pouvoir le fournir sans transfert préalable,
	exactement comme elle peut le vendre.

	⚠️ Repérage SEUL, aucun retrait : c'est le contrôle, `retirer_fournitures` est la dépense.
	Les deux doivent voir la même chose, sinon la commande serait acceptée puis rien ne serait
	prélevé (même précédent qu'`auberge._emplacement_fourniture`).

	⚠️ Un emplacement déjà retenu ne peut pas l'être deux fois : sans ce suivi, une recette
	demandant deux lingots serait satisfaite par un seul, compté deux fois.

	⚠️ `retenus` est PARTAGEABLE entre deux passes (matières de la recette, puis matières sur
	mesure) : sans ce partage, le même lingot satisferait les deux, et le joueur se le verrait
	créditer d'un côté pendant qu'il le fournit gratuitement de l'autre."""
	retenus = retenus if retenus is not None else set()   # (id du porteur, index)
	trouves, manquants = [], []
	for cle, quantite in besoins:
		reste = int(quantite or 1)
		for porteur in porteurs:
			pid = (porteur or {}).get("_id") or ""
			for index, ref in enumerate((porteur or {}).get("inventaire", []) or []):
				if reste <= 0:
					break
				if (pid, index) in retenus or not _ref_satisfait(ref, cle, get_doc_fn):
					continue
				retenus.add((pid, index))
				trouves.append({"cle": cle, "porteur": porteur, "index": index,
								"item_id": item_ref_id(ref)})
				reste -= 1
			if reste <= 0:
				break
		if reste > 0:
			manquants.append({"cle": cle, "quantite": reste})
	return trouves, manquants


# ── La pièce de base apportée (sur-mesure seulement) ────────────────────────────
# Le client confie SA pièce à façonner au lieu d'en faire fabriquer une neuve : les
# ingrédients de la recette ne sont plus demandés (trophée compris) et la pièce entière est
# remise sur le prix. Son nom propre (`nom_perso`) passe à la variante livrée.
#
# Admis : l'objet de base EXACT (`item_ref_id(ref) == item_id`) OU une VARIANTE de cet objet
# (`fabrication.base_item == item_id`, avec `get_doc_fn`) — la RETOUCHE : on ajoute une
# matière à une pièce déjà façonnée. ⚠️ La retouche ne façonne JAMAIS la variante elle-même :
# la pièce livrée est refaite depuis le BASE avec ses matières déjà incorporées PLUS les
# nouvelles (`matieres_incorporees`), donc exactement la variante qu'une commande unique
# aurait donnée — rien ne s'empile d'un passage à l'autre, et toutes les limites de
# fabrication portent sur la pièce FINALE (cf. `routers/commande._resoudre`).
# L'item commandé, lui, reste toujours un produit du catalogue (`sur_commande` sort les
# variantes de `produits`).

def matieres_incorporees(ref_id: str, item_id: str, get_doc_fn=None) -> list | None:
	"""Matières déjà façonnées dans la pièce `ref_id` vue comme exemplaire de `item_id` :
	`[]` pour le base exact, la liste normalisée `fabrication.matieres` pour une variante de
	ce base, `None` si ce n'est ni l'un ni l'autre (ou sans `get_doc_fn` pour le vérifier).

	Pré-filtre par le PRÉFIXE de `fabrication.variante_id` (`item:<base>_<signature>`) : un sac
	ne déclenche aucune lecture pour ce qui ne peut pas être une variante du base."""
	if not item_id or not ref_id:
		return None
	if ref_id == item_id:
		return []
	if get_doc_fn is None or not ref_id.startswith("item:%s_" % fabrication._slug(item_id)):
		return None
	bloc = (get_doc_fn(ref_id) or {}).get("fabrication") or {}
	if bloc.get("base_item") != item_id:
		return None
	matieres = fabrication.normaliser_matieres(bloc.get("matieres"))
	return matieres or None


def exemplaires_base(porteurs, item_id: str, get_doc_fn=None) -> list:
	"""Les exemplaires de `item_id` dans les sacs de l'expédition, dans l'ordre des porteurs
	(principal en tête) : `[{"porteur": id, "index": i, "nom_perso": "…"}]`, plus
	`variante` (son id) et `matieres` (déjà incorporées) pour une variante du base — admise
	seulement avec `get_doc_fn`. Les pièces ÉQUIPÉES n'y sont pas — il faut les ôter d'abord."""
	out = []
	for porteur in porteurs or ():
		pid = (porteur or {}).get("_id") or ""
		for index, ref in enumerate((porteur or {}).get("inventaire", []) or []):
			rid = item_ref_id(ref)
			incorporees = matieres_incorporees(rid, item_id, get_doc_fn)
			if incorporees is None:
				continue
			e = {"porteur": pid, "index": index,
				 "nom_perso": (ref.get("nom_perso") or "") if isinstance(ref, dict) else ""}
			if incorporees:
				e.update(variante=rid, matieres=incorporees)
			out.append(e)
	return out


def exemplaire_base(porteurs, item_id: str, choix, get_doc_fn=None) -> dict | None:
	"""L'exemplaire désigné par `choix` (`{"porteur": id, "index": i}`), sous la forme d'une
	entrée d'`emplacements_fournis` (donc retirable par `retirer_fournitures`) plus son
	`nom_perso` et ses `incorporees` (`[]` pour le base) — ou None si la position ne porte plus
	`item_id` ni une variante de lui (le sac a bougé entre l'affichage et l'envoi : on ne prend
	pas une autre pièce à la place)."""
	if not isinstance(choix, dict) or not item_id:
		return None
	try:
		index = int(choix.get("index"))
	except (TypeError, ValueError):
		return None
	for porteur in porteurs or ():
		if ((porteur or {}).get("_id") or "") != (choix.get("porteur") or ""):
			continue
		inventaire = porteur.get("inventaire", []) or []
		if not 0 <= index < len(inventaire):
			return None
		ref = inventaire[index]
		rid = item_ref_id(ref)
		incorporees = matieres_incorporees(rid, item_id, get_doc_fn)
		if incorporees is None:
			return None
		return {"cle": rid, "porteur": porteur, "index": index, "item_id": rid,
				"nom_perso": (ref.get("nom_perso") or "") if isinstance(ref, dict) else "",
				"incorporees": incorporees}
	return None


def retirer_fournitures(trouves) -> list:
	"""Retire de leur porteur les emplacements repérés — rend les références retirées.

	⚠️ TOUT OU RIEN par construction : on ne l'appelle qu'après `emplacements_fournis` sans
	manquant. ⚠️ Les index SE DÉCALENT à chaque retrait : on supprime du plus grand au plus
	petit, par porteur (même piège qu'`auberge.retirer_fournitures`)."""
	par_porteur: dict[int, list] = {}
	for t in trouves:
		par_porteur.setdefault(id(t["porteur"]), []).append(t)
	retirees = []
	for entrees in par_porteur.values():
		porteur = entrees[0]["porteur"]
		inventaire = list(porteur.get("inventaire", []) or [])
		for t in sorted(entrees, key=lambda e: e["index"], reverse=True):
			retirees.append(inventaire.pop(t["index"]))
		porteur["inventaire"] = inventaire
	return retirees


def achetable_sur_place(lieu_doc: dict, cle: str, get_doc_fn):
	"""`(item_id, qty_en_rayon)` de la matière que l'artisan peut VENDRE pour cette clé, ou
	`(None, 0)`.

	⚠️ On ne lit QUE `stock_vente`, jamais `stock_matieres`. Vendre depuis la réserve de
	l'atelier ferait passer une matière de la réserve au comptoir — ce que rien ne fait jamais
	dans le jeu — et casserait l'invariante « la vitrine est regarnie jusqu'au `stock_cible`
	et jamais au-dessus » (épinglée par `tests/test_appro_comptoir.py`)."""
	for entree in (lieu_doc or {}).get("stock_vente", []) or []:
		item_id = entree.get("item_id")
		qty = int(entree.get("qty", 0) or 0)
		if not item_id or qty <= 0:
			continue
		if item_id == cle or marche.matiere_item_id(cle) == item_id:
			return item_id, qty   # sans lecture DB quand l'id suffit
		if correspond(item_id, get_doc_fn(item_id), cle):
			return item_id, qty
	return None, 0


def dispo_atelier(lieu_doc: dict, cle: str, get_doc_fn) -> tuple:
	"""`(qty_reserve, item_id_en_rayon, qty_en_rayon)` — ce que l'artisan a sous la main pour
	honorer une commande de son CATALOGUE.

	⚠️ Ici, et seulement ici, on lit `stock_matieres` : la réserve de l'atelier est exactement
	ce dans quoi `marche._executer_production_batch` puise pour cuire une recette. L'artisan ne
	VEND pas sa réserve (ce serait l'interdit ci-dessus), il la CONSOMME pour fabriquer la
	pièce que le client paie au prix de détail — le geste même de son métier.

	Sans cette lecture, 65 % du catalogue du monde naîtrait `en_attente_materiaux` : les
	intermédiaires (cuir, tendons, os, graisse…) vivent dans la réserve, pas en vitrine.

	⚠️ La clé d'une recette EST la clé de bucket de `stock_matieres` (`cle_matiere_lieu` rend
	l'id d'item quand une recette du lieu le nomme, sinon la sous-catégorie) : on indexe donc
	directement, sans re-dériver."""
	reserve = int(((lieu_doc or {}).get("stock_matieres") or {}).get(cle, 0) or 0)
	item_id, en_rayon = achetable_sur_place(lieu_doc, cle, get_doc_fn)
	return reserve, item_id, en_rayon


def dispo_flux(flux: dict | None, cle: str, get_doc_fn, deja=None) -> list:
	"""`[(item_id, qty), …]` — les lignes du pool de la cité qui répondent à cette clé
	(`correspond`), moins ce que `deja` (`{item_id: qty}`) en a déjà réservé dans la même
	résolution. Lecture seule ; `flux=None` (hors d'une ville) ⇒ `[]`."""
	lignes = []
	for item_id, qty in ((flux or {}).get("pool") or {}).items():
		qty = int(qty or 0) - int((deja or {}).get(item_id, 0))
		if qty <= 0:
			continue
		if (item_id == cle or marche.matiere_item_id(cle) == item_id
				or correspond(item_id, get_doc_fn(item_id), cle)):
			lignes.append((item_id, qty))
	return lignes


def _prendre(lignes, reste: int, deja: dict) -> list:
	"""Réserve `reste` unités sur `lignes` dans l'ordre ; rend `[{"item_id", "quantite"}]`."""
	pris = []
	for item_id, qty in lignes:
		if reste <= 0:
			break
		q = min(qty, reste)
		pris.append({"item_id": item_id, "quantite": q})
		deja[item_id] = deja.get(item_id, 0) + q
		reste -= q
	return pris


# Profondeur de fabrication d'une commande : la pièce, ses intermédiaires, les leurs. Bât →
# bourrelet → crins en demande deux ; la troisième couvre Bride → courroie poissée → fil
# poissé, et borne la recherche (chaque niveau balaie les recettes du lieu).
COMMANDE_PROFONDEUR = 3


def _registre() -> dict:
	"""Ce qu'une même résolution a déjà promis — réserve par `(lieu, clé)`, rayon par
	`(lieu, item_id)`, pool par id — pour qu'une matière ne serve pas deux fois : les sangles
	d'un bât et celles de ses courroies puisent dans la même réserve de peaux. Indexé PAR LIEU
	depuis que la fabrication passe d'une boutique à l'autre (le fil poissé chez le cirier) :
	sans quoi les crins du cirier et ceux du bourrelier se décompteraient l'un l'autre."""
	return {"reserve": {}, "rayon": {}, "flux": {}}


def _copie(registre: dict) -> dict:
	return {k: dict(v) for k, v in registre.items()}


def _restaurer(registre: dict, copie: dict) -> None:
	"""Annule les promesses d'une branche qui a échoué."""
	for k, v in copie.items():
		registre[k] = v


def _dans_les_rayons(voisins, soi, cle, reste, get_doc_fn, registre) -> list:
	"""Réserve `reste` unités de `cle` au RAYON des boutiques sœurs (`voisins`, `soi` et les
	revendeurs exclus) — ce que le joueur pourrait y acheter lui-même. Rend
	`[{"lieu", "item_id", "quantite"}]` ; le registre (`rayon`) est mis à jour."""
	pris = []
	for v in voisins or ():
		if reste <= 0:
			break
		lid = v.get("_id")
		if not lid or lid == soi or lieu_commande_revente(v):
			continue
		for entree in v.get("stock_vente") or []:
			if reste <= 0:
				break
			item_id = entree.get("item_id")
			qty = int(entree.get("qty", 0) or 0) - registre["rayon"].get((lid, item_id), 0)
			if not item_id or qty <= 0:
				continue
			if not (item_id == cle or marche.matiere_item_id(cle) == item_id
					or correspond(item_id, get_doc_fn(item_id), cle)):
				continue
			q = min(qty, reste)
			pris.append({"lieu": lid, "item_id": item_id, "quantite": q})
			registre["rayon"][(lid, item_id)] = registre["rayon"].get((lid, item_id), 0) + q
			reste -= q
	return pris


def _source_atelier(lieu_doc, cle, reste, get_doc_fn, flux, registre, chemin, profondeur,
					voisins=()):
	"""Une clé de recette, `reste` unités, aux frais de l'artisan : réserve, rayon, pool de la
	cité, rayon des boutiques sœurs (`voisins`), fabrication chez lui (`_fabriquer`), puis chez
	la sœur qui en a la recette (`fabrique_chez`). Rend l'entrée d'`atelier`, ou None — le
	registre étant alors restauré tel qu'à l'entrée."""
	copie = _copie(registre)
	soi = (lieu_doc or {}).get("_id")
	reserve, item_id, en_rayon = dispo_atelier(lieu_doc, cle, get_doc_fn)
	reserve = max(0, reserve - registre["reserve"].get((soi, cle), 0))
	en_rayon = max(0, en_rayon - registre["rayon"].get((soi, item_id), 0)) if item_id else 0
	pris_reserve = min(reserve, reste)
	pris_rayon = min(en_rayon, reste - pris_reserve)
	if pris_reserve:
		registre["reserve"][(soi, cle)] = registre["reserve"].get((soi, cle), 0) + pris_reserve
	if pris_rayon:
		registre["rayon"][(soi, item_id)] = registre["rayon"].get((soi, item_id), 0) + pris_rayon
	du_flux = _prendre(dispo_flux(flux, cle, get_doc_fn, registre["flux"]),
					   reste - pris_reserve - pris_rayon, registre["flux"])
	manque = reste - pris_reserve - pris_rayon - sum(p["quantite"] for p in du_flux)
	boutiques = _dans_les_rayons(voisins, soi, cle, manque,
								 get_doc_fn, registre) if manque > 0 else []
	manque -= sum(b["quantite"] for b in boutiques)
	fabrique, chez = None, None
	if manque > 0:
		fabrique = _fabriquer(lieu_doc, cle, manque, get_doc_fn, flux, registre, chemin,
							  profondeur, voisins)
		# Pas sa recette : la sœur qui l'a la fabrique (le fil poissé d'une bride, chez le
		# cirier). Filtre par `produits_lieu` (mémoïsé) avant de balayer ses recettes.
		for v in (voisins or ()) if fabrique is None else ():
			if v.get("_id") == soi or lieu_commande_revente(v):
				continue
			produits = marche.produits_lieu(v)
			if cle not in produits and marche.matiere_item_id(cle) not in produits:
				continue
			fabrique = _fabriquer(v, cle, manque, get_doc_fn, flux, registre, chemin,
								  profondeur, voisins)
			if fabrique is not None:
				chez = v.get("_id")
				break
		if fabrique is None:
			_restaurer(registre, copie)
			return None
	item_id = (item_id or (du_flux[0]["item_id"] if du_flux else None)
			   or (boutiques[0]["item_id"] if boutiques else None)
			   or (fabrique or {}).get("produit"))
	doc = get_doc_fn(item_id) if item_id else None
	part = {"cle": cle, "item_id": item_id, "quantite": reste,
			"reserve": pris_reserve, "rayon": pris_rayon, "flux": du_flux,
			"nom": (doc or {}).get("nom") or item_id or cle}
	if boutiques:
		part["boutiques"] = boutiques
	if fabrique:
		part["fabrique"] = fabrique
	if chez:
		part["fabrique_chez"] = chez
	return part


def _fabriquer(lieu_doc, cle, manque, get_doc_fn, flux, registre, chemin, profondeur,
			   voisins=()):
	"""L'artisan cuit `manque` unités de `cle` pour la commande, avec une recette À LUI
	(`marche.recettes_lieu` — ni `sur_commande`, ni celles d'un autre métier) dont TOUS les
	intrants se trouvent (`_source_atelier`, récursif). La première recette qui aboutit tranche.
	Rend `{recette, produit, fois, surplus, intrants}` — le surplus d'un lot (`quantite_produite`
	> besoin) ira en rayon —, ou None.

	`chemin` : produits déjà en cours au-dessus — une recette qui se mord la queue est sautée."""
	if profondeur <= 0:
		return None
	for recette in marche.recettes_lieu(lieu_doc):
		produit = marche.objet_final_item_id(recette.get("objet_final", ""))
		if not produit or produit in chemin:
			continue
		if not (produit == cle or correspond(produit, get_doc_fn(produit), cle)):
			continue
		intrants = marche.recette_matieres(recette)
		if not intrants:
			continue
		qp = max(1, int(recette.get("quantite_produite", 1) or 1))
		fois = -(-int(manque) // qp)
		copie = _copie(registre)
		parts = []
		for sc, qm in intrants:
			part = _source_atelier(lieu_doc, sc, int(qm) * fois, get_doc_fn, flux, registre,
								   chemin | {produit}, profondeur - 1, voisins)
			if part is None:
				break
			parts.append(part)
		else:
			return {"recette": recette.get("_id"), "produit": produit, "fois": fois,
					"surplus": qp * fois - int(manque), "intrants": parts}
		_restaurer(registre, copie)
	return None


def sourcer(besoins, porteurs, lieu_doc, get_doc_fn, prix_fn=None, retenus=None,
			atelier=False, flux=None, voisins=(), trophees=()) -> dict:
	"""Les trois cas du §7 : ce que le joueur fournit, ce que l'artisan met, ce qui manque.

	DEUX modes, parce que les deux familles de matières ne se facturent pas pareil :

	- **`atelier=True`** (ingrédients de la RECETTE) : ce que le joueur n'apporte pas,
	  l'artisan le prend dans sa réserve puis dans son rayon, **sans rien facturer** — leur
	  coût est déjà compris dans le prix de la pièce (`commande.devis`). Rendu dans `atelier`.
	- **`atelier=False`** (matières SUR MESURE) : ce que le joueur n'apporte pas, il l'achète
	  au comptoir au prix du marché. Rendu dans `achetees`, avec son coût.

	`prix_fn(item_id, item_doc, qty_en_rayon)` rend le prix unitaire en cuivre — injecté pour
	que ce module reste pur et que le prix reste celui du marché (`marche.prix_marche`, sens
	achat), jamais une deuxième formule parallèle.

	Une clé manquante ne fait pas échouer : la commande naîtra `en_attente_materiaux`.

	`retenus` : voir `emplacements_fournis` — à passer d'une passe à l'autre.

	`flux` (mode atelier) : contexte de flux de la cité (`marche.flux_cite`). Après réserve et
	rayon, l'artisan prend ce qui manque dans le pool — **la commande a priorité sur le flux** :
	la ligne entière si besoin (pas de `FLUX_PART_MAX`), et sans la garde `lieu_produit` du
	tick (elle empêche un manège de PNJ, pas un client d'être servi). Rendu dans `flux` de
	l'entrée ; rien n'est retiré ici (`consommer_atelier`).

	**Ce qui manque encore, l'artisan le FABRIQUE** pour la commande (`_fabriquer`), si une de
	ses recettes le produit : les bourrelets d'un bât, faits de crins et de lin. Le tick, lui,
	n'entame un intermédiaire qu'au-dessus de sa cible de rayon — un bât y exigeait 27
	bourrelets avant la première pièce.

	`voisins` : les boutiques de la cité. Ce que ni la réserve, ni le rayon, ni le pool ne
	fournissent, l'artisan le prend au RAYON de l'une d'elles, avant de fabriquer — les crins du
	boucher, que le joueur pourrait y acheter lui-même.

	`trophees` (`marche.cles_trophee` de la recette) : ces clés-là ne viennent QUE des sacs de
	l'expédition — ni réserve, ni rayon, ni pool, ni voisine, ni fabrication. Le crâne du
	Minotaure se gagne contre le Minotaure ; l'artisan n'en a pas en stock."""
	trouves, manquants = emplacements_fournis(besoins, porteurs, get_doc_fn, retenus)
	achetees, fournies_atelier, introuvables = [], [], []
	registre = _registre()
	for manque in manquants:
		cle, reste = manque["cle"], int(manque["quantite"])
		if cle in trophees:
			doc = get_doc_fn(marche.matiere_item_id(cle)) or {}
			introuvables.append({"cle": cle, "quantite": reste, "trophee": True,
								 "nom": doc.get("nom") or cle})
			continue
		if atelier:
			part = _source_atelier(lieu_doc, cle, reste, get_doc_fn, flux, registre,
								   frozenset(), COMMANDE_PROFONDEUR, voisins)
			if part is None:
				introuvables.append({"cle": cle, "quantite": reste})
			else:
				fournies_atelier.append(part)
			continue
		item_id, en_rayon = achetable_sur_place(lieu_doc, cle, get_doc_fn)
		if not item_id or en_rayon < reste:
			introuvables.append({"cle": cle, "quantite": reste})
			continue
		doc = get_doc_fn(item_id) or {}
		unitaire = int(prix_fn(item_id, doc, en_rayon)) if prix_fn else 0
		achetees.append({"cle": cle, "item_id": item_id, "quantite": reste,
						 "prix_unitaire": unitaire, "prix": unitaire * reste,
						 "nom": doc.get("nom") or item_id})
	return {
		"fournies": trouves,
		"atelier": fournies_atelier,
		"achetees": achetees,
		"manquantes": introuvables,
		"cout_matieres": sum(a["prix"] for a in achetees),
	}


def sourcer_revente(item_id: str, flux, voisins, get_doc_fn) -> dict:
	"""Sourçage d'une commande à l'ÉTABLE : la pièce elle-même, une unité — d'abord le pool de
	la cité, puis le rayon des boutiques sœurs qui la PRODUISENT (`marche.lieu_produit`, les
	revendeurs écartés). Même forme que `sourcer`, l'entrée unique dans `atelier` portant
	`flux` et `boutiques` (`[{"lieu", "quantite"}]`, ids seulement : le devis part au client).

	⚠️ Ni le sac du joueur (on ne lui commande pas ce qu'il porte), ni le rayon de l'étable
	(il l'y achèterait directement). Rien n'est retiré ici (`consommer_atelier`).

	En dernier recours, une boutique productrice la FABRIQUE (`_fabriquer` sur son doc : sa
	réserve, son rayon, le pool) — entrée portant `fabrique_chez` (id) et `fabrique`."""
	doc = get_doc_fn(item_id) or {}
	reste = 1
	registre = _registre()
	du_flux = _prendre(dispo_flux(flux, item_id, get_doc_fn), reste, registre["flux"])
	reste -= sum(p["quantite"] for p in du_flux)
	producteurs = [v for v in voisins or []
				   if not lieu_commande_revente(v) and marche.lieu_produit(v, dict(doc, item=item_id))]
	boutiques = []
	for v in producteurs:
		if reste <= 0:
			break
		qty = next((int(e.get("qty", 0) or 0) for e in v.get("stock_vente") or []
					if e.get("item_id") == item_id), 0)
		if qty > 0:
			q = min(qty, reste)
			boutiques.append({"lieu": v.get("_id"), "quantite": q})
			reste -= q
	part = {"cle": item_id, "item_id": item_id, "quantite": 1, "reserve": 0, "rayon": 0,
			"flux": du_flux, "boutiques": boutiques, "nom": doc.get("nom") or item_id}
	for v in producteurs if reste > 0 else ():
		fabrique = _fabriquer(v, item_id, reste, get_doc_fn, flux, registre,
							  frozenset(), COMMANDE_PROFONDEUR, voisins)
		if fabrique:
			part.update(fabrique_chez=v.get("_id"), fabrique=fabrique)
			reste = 0
			break
	if reste > 0:
		return {"fournies": [], "atelier": [], "achetees": [], "cout_matieres": 0,
				"manquantes": [{"cle": item_id, "quantite": reste}]}
	return {"fournies": [], "achetees": [], "manquantes": [], "cout_matieres": 0,
			"atelier": [part]}


def retirer_du_rayon(lieu_doc: dict, achetees) -> None:
	"""Décrémente `stock_vente` des matières achetées à l'artisan — même geste que `buy_item`,
	lignes vidées purgées. Mute `lieu_doc` sans le sauver (commodité monde, best-effort)."""
	stock = (lieu_doc or {}).get("stock_vente", []) or []
	for achat in achetees:
		reste = int(achat["quantite"])
		for entree in stock:
			if entree.get("item_id") == achat["item_id"]:
				entree["qty"] = int(entree.get("qty", 0) or 0) - reste
				break
	lieu_doc["stock_vente"] = [e for e in stock if int(e.get("qty", 0) or 0) > 0]


def consommer_atelier(lieu_doc: dict, fournies_atelier, flux=None, voisins=None) -> list:
	"""L'artisan consomme ce qu'il a mis de lui-même : réserve d'abord, rayon ensuite —
	exactement l'ordre de `marche._executer_production_batch._consommer` —, puis le pool de la
	cité (`flux`, marqué `change` : l'appelant referme par `persister_flux`) et le rayon des
	boutiques sœurs (étable). Mute sans sauver (commodité monde, best-effort comme le reste du
	stock) ; rend les `voisins` dont le rayon a bougé, à sauver par l'appelant.

	Une entrée `fabrique` consomme ses intrants (récursivement) et pose le surplus du lot en
	rayon — sur le lieu, ou sur la voisine de `fabrique_chez` (étable)."""
	par_id = {v.get("_id"): v for v in voisins or []}
	mutes = {}
	_consommer_parts(lieu_doc, fournies_atelier, flux, par_id, mutes)
	return list(mutes.values())


def _consommer_fabrique(lieu_doc: dict, fabrique: dict, flux, par_id: dict, mutes: dict) -> None:
	_consommer_parts(lieu_doc, fabrique.get("intrants") or [], flux, par_id, mutes)
	if int(fabrique.get("surplus", 0) or 0) > 0:
		marche._stock_vente_add(lieu_doc.setdefault("stock_vente", []),
								fabrique["produit"], int(fabrique["surplus"]))


def _consommer_parts(lieu_doc: dict, fournies_atelier, flux, par_id: dict, mutes: dict) -> None:
	pool = (flux or {}).get("pool")
	for part in fournies_atelier:
		if part.get("fabrique"):
			chez = part.get("fabrique_chez")
			cible = par_id.get(chez) if chez else lieu_doc
			if cible is not None:
				_consommer_fabrique(cible, part["fabrique"], flux, par_id, mutes)
				if chez:
					mutes[chez] = cible
		for p in part.get("flux") or []:
			if pool is None:
				continue
			restant = int(pool.get(p["item_id"], 0)) - int(p["quantite"])
			if restant > 0:
				pool[p["item_id"]] = restant
			else:
				pool.pop(p["item_id"], None)
			flux["change"] = True
		for b in part.get("boutiques") or []:
			voisin = par_id.get(b["lieu"])
			if voisin is not None:
				retirer_du_rayon(voisin, [{"item_id": b.get("item_id") or part["item_id"],
											"quantite": b["quantite"]}])
				mutes[b["lieu"]] = voisin
		if part.get("reserve"):
			reserve = lieu_doc.setdefault("stock_matieres", {})
			restant = int(reserve.get(part["cle"], 0) or 0) - int(part["reserve"])
			if restant > 0:
				reserve[part["cle"]] = restant
			else:
				reserve.pop(part["cle"], None)
		if part.get("rayon") and part.get("item_id"):
			retirer_du_rayon(lieu_doc, [{"item_id": part["item_id"], "quantite": part["rayon"]}])


# ── Prix (§9 : le détail est conservé) ──────────────────────────────────────────

def devis(prix_base: int, cout_matieres: int = 0, credit_matieres: int = 0,
		  matieres_distinctes: int = 0) -> dict:
	"""Détail du prix d'une commande, conservé tel quel sur la commande.

	    total = prix de base − matières apportées + matières sur mesure achetées
	            + façon + supplément de complexité

	`prix_base` est calculé par l'appelant avec `marche.prix_marche(…, "achat", stock=0, …)` :
	le prix du marché pour un objet dont il ne reste rien en rayon, relation et marchandage
	compris. `stock=0` n'est pas un raccourci — c'est la situation même : l'objet n'est pas
	en vitrine, c'est pour cela qu'on le commande.

	⚠️ **Les ingrédients de la recette sont DÉJÀ dans `prix_base`** — `cout_production_cuivre`
	les propage (× `MARGE_TRANSFO` par étape). Les refacturer rendrait la commande plus chère
	que le même objet pris en rayon, et personne ne commanderait jamais rien. D'où les deux
	traitements distincts :
	- **matière de la recette apportée par le joueur** → `credit_matieres`, une REMISE : il
	  fournit ce que l'artisan aurait payé ;
	- **matière SUR MESURE** → `cout_matieres`, un SUPPLÉMENT : elle n'est dans le prix
	  d'aucun objet de base, puisque aucune recette ne la cite.

	⚠️ La remise est plafonnée à `prix_base` : sans ce plafond, apporter plus de matière que
	la pièce n'en vaut ferait tomber le total au plancher — acheter du fer au comptoir puis le
	rapporter comme « matière sur mesure » suffirait à obtenir l'épée pour une pièce de cuivre.

	La façon est ce que l'artisan vend en propre : elle se paie même quand le client apporte
	tout. Le supplément ne court qu'à partir de la DEUXIÈME matière — une pièce simple n'a pas
	à payer un surcoût de complexité."""
	prix_base = max(0, int(prix_base or 0))
	cout_matieres = max(0, int(cout_matieres or 0))
	credit = min(prix_base, max(0, int(credit_matieres or 0)))
	facon, sup = fabrication.facon_et_complexite(prix_base, matieres_distinctes)
	return {
		"prix_base": prix_base,
		"credit_matieres": credit,
		"cout_matieres": cout_matieres,
		"cout_fabrication": facon,
		"supplement_complexite": sup,
		"total": max(1, prix_base - credit + cout_matieres + facon + sup),
	}


def prix_variante(base_doc: dict, matieres_docs, prix_range_fn=None) -> dict:
	"""Arguments de prix de `fabrication.valeur_variante` (et donc de `assurer_variante`) :
	`plancher_cuivre`, `haut_base_cuivre`, `haut_matieres_cuivre`, `matieres_distinctes`.
	SOURCE UNIQUE — l'endpoint de commande, la relance, `dev/gen_prix_variantes.py` et
	`dev/gen_trophees.py` passent tous par ici.

	Lus dans les FOURCHETTES (`prix_range_fn`, défaut `marche.prix_range_cuivre`) du base et
	de TOUTES les matières, apportées ou achetées — la valeur ne dépend ni du client, ni de sa
	relation, ni du stock du jour (même combinaison ⇒ même variante ⇒ même valeur) :
	- **plancher** = `devis` nourri des bas de fourchette : le moins qu'un client puisse payer
	  la pièce (`_prix_piece` est clampé dans `[pmin, pmax]` du base, une matière achetée coûte
	  au moins son pmin). C'est le BAS de la variante ;
	- **hauts** du base et des matières : le HAUT de la variante est le même devis à ces
	  bornes (`fabrication.valeur_variante`).

	`matieres_docs` = `[(item_doc, quantite), …]`."""
	if prix_range_fn is None:
		def prix_range_fn(item_id, doc):
			return marche.prix_range_cuivre(doc, item_id)

	def _id(doc):
		return (doc or {}).get("_id") or (doc or {}).get("item") or ""

	def _bornes(doc):
		bas, haut = prix_range_fn(_id(doc), doc)
		bas = max(0, int(bas or 0))
		return bas, max(bas, int(haut or 0))

	bas_matieres = haut_matieres = 0
	for doc, quantite in matieres_docs or []:
		qte = max(1, int(quantite or 1))
		bas, haut = _bornes(doc)
		bas_matieres += bas * qte
		haut_matieres += haut * qte
	distinctes = len(fabrication.normaliser_matieres(
		[{"item": _id(d), "quantite": q} for d, q in matieres_docs or []]))
	bas_base, haut_base = _bornes(base_doc)
	return {
		"plancher_cuivre": devis(bas_base, bas_matieres, 0, distinctes)["total"],
		"haut_base_cuivre": haut_base,
		"haut_matieres_cuivre": haut_matieres,
		"matieres_distinctes": distinctes,
	}


# ── Cycle de vie ────────────────────────────────────────────────────────────────

def nouvelle_commande(lieu_doc: dict, item_id: str, detail: dict, now: int | None = None,
					  base_item: str = "", matieres=None, fournies=None,
					  achetees=None, manquantes=None, poids: float = 0.0,
					  nom_perso: str = "", chasse: dict | None = None) -> dict:
	"""Enregistrement d'une commande, prêt à être poussé dans `character["commandes"]`.

	Naît `payee` si tout est réuni, `en_attente_materiaux` sinon — jamais en échec (§7 cas C).
	`pret_at` n'a de sens que pour une commande payée ; il est posé dès maintenant pour que le
	statut reste purement dérivable de l'horloge, sans second champ à tenir à jour.

	`nom_perso` : celui de la pièce APPORTÉE (`exemplaire_base`), rendu à la livraison."""
	instant = now_epoch() if now is None else int(now)
	complet = not (manquantes or [])
	extra = {"nom_perso": nom_perso} if nom_perso else {}
	# Signature du trophée fourni (`utils/chasse_signee`) : elle passe sur la pièce livrée.
	if isinstance(chasse, dict):
		extra["chasse"] = dict(chasse)
	return extra | {
		"id": uuid.uuid4().hex,
		"lieu": (lieu_doc or {}).get("_id", ""),
		"lieu_categorie": (lieu_doc or {}).get("categorie", ""),
		"item": item_id,
		"base_item": base_item or "",
		"matieres": list(matieres or []),
		"statut": ETAT_PAYEE if complet else ETAT_ATTENTE_MATERIAUX,
		"fournies": list(fournies or []),
		"achetees": list(achetees or []),
		"manquantes": list(manquantes or []),
		"devis": dict(detail or {}),
		"paye": int((detail or {}).get("total", 0)) if complet else 0,
		"poids": round(float(poids or 0), 2),
		"cree_at": instant,
		"pret_at": instant + int(character_stats.COMMANDE_DELAI_SECONDES),
	}


def statut(commande: dict, now: int | None = None) -> str:
	"""Statut EFFECTIF d'une commande — dérivé, jamais stocké.

	Un état figé (attente de matériaux, livrée, annulée, impossible) est rendu tel quel. Une
	commande payée traverse `en_fabrication` → `terminee` → `expiree` à la seule horloge :
	c'est ce qui permet de n'avoir aucun tick de fond, et de ne rien écrire tant que le joueur
	n'agit pas."""
	brut = (commande or {}).get("statut") or ETAT_ATTENTE_MATERIAUX
	if brut in ETATS_FIGES:
		return brut
	instant = now_epoch() if now is None else int(now)
	pret = int((commande or {}).get("pret_at", 0) or 0)
	if instant < pret:
		return ETAT_EN_FABRICATION
	if instant >= pret + int(character_stats.COMMANDE_PEREMPTION_SECONDES):
		return ETAT_EXPIREE
	return ETAT_TERMINEE


def retirable(commande: dict, lieu_id: str, now: int | None = None) -> bool:
	"""Prête ET on est bien chez l'artisan qui l'a fabriquée."""
	return (statut(commande, now) == ETAT_TERMINEE
			and (commande or {}).get("lieu") == lieu_id)


def trouver(character: dict, commande_id: str):
	"""La commande d'id donné, ou None. Adressage par id et non par index : la liste est
	purgée entre deux gestes du joueur."""
	if not commande_id:
		return None
	return next((c for c in (character or {}).get("commandes", []) or []
				 if c.get("id") == commande_id), None)


def ref_livree(commande: dict) -> dict:
	"""Référence d'inventaire de l'exemplaire retiré — l'exemplaire est une RÉFÉRENCE enrichie,
	pas un document (même idiome que `item_ref_lieu` pour la carte de guilde et que le
	manuscrit du scriptorium). `resolve_item_ref` sait déjà l'afficher sans toucher au doc.

	⚠️ Le poids tiré à la commande voyage avec : la définition d'une variante peut porter un
	poids `[min, max]` comme n'importe quel item."""
	ref = {
		"item": commande.get("item"),
		"fabrique_par": commande.get("lieu"),
		"commande_at": int(commande.get("cree_at", 0) or 0),
	}
	poids = float(commande.get("poids", 0) or 0)
	if poids > 0:
		ref["poids"] = poids
	# Le nom propre de la pièce apportée suit la pièce façonnée (`nouvelle_commande`).
	if commande.get("nom_perso"):
		ref["nom_perso"] = commande["nom_perso"]
	if isinstance(commande.get("chasse"), dict):
		ref["chasse"] = dict(commande["chasse"])
	return ref


def marquer(commande: dict, etat: str) -> None:
	"""Passe une commande dans un état figé. Mute sans sauver."""
	commande["statut"] = etat


def purger_commandes(character: dict, now: int | None = None) -> int:
	"""Balaie les commandes soldées — rend le nombre retiré. Péremption PARESSEUSE : appelée
	au prochain geste du joueur, jamais par un tick.

	⚠️ Une commande `expiree` n'est PAS balayée : le joueur qui revient trop tard doit voir ce
	qu'il a perdu, pas trouver une liste vide. Il l'écarte lui-même."""
	commandes = (character or {}).get("commandes") or []
	restantes = [c for c in commandes if statut(c, now) not in ETATS_PURGEABLES]
	retirees = len(commandes) - len(restantes)
	if retirees:
		character["commandes"] = restantes
	return retirees


def achever_pendant_la_nuit(character: dict, now: int | None = None) -> int:
	"""Une nuit à l'auberge : toute commande EN FABRICATION est prête au réveil — rend le
	nombre de commandes achevées. Mute sans sauver ; l'appelant (`/auberge/nuit`) persiste.

	⚠️ On AVANCE `pret_at` à l'instant de la nuit, on n'écrit pas `terminee` : le statut reste
	dérivé de l'horloge. La péremption court donc depuis le réveil — une nuit ne doit pas faire
	expirer ce qu'elle vient d'achever.

	⚠️ Seules les commandes `en_fabrication` bougent : une commande en attente de matériaux n'a
	rien sur l'établi, une commande déjà terminée garde son échéance."""
	instant = now_epoch() if now is None else int(now)
	achevees = 0
	for c in (character or {}).get("commandes") or []:
		if statut(c, instant) == ETAT_EN_FABRICATION:
			c["pret_at"] = instant
			achevees += 1
	return achevees


# ── Vue client ──────────────────────────────────────────────────────────────────

def vue(commande: dict, get_doc_fn, now: int | None = None) -> dict:
	"""Une ligne de la liste des commandes, prête pour le client. Le nom et l'icône sont
	résolus ici : le client ne reconstruit jamais un état (CLAUDE.md §10)."""
	instant = now_epoch() if now is None else int(now)
	item = resolve_item_ref(commande.get("item")) if commande.get("item") else None
	etat = statut(commande, instant)
	return {
		"id": commande.get("id"),
		"lieu": commande.get("lieu"),
		"item_id": commande.get("item"),
		"nom": (item or {}).get("nom") or commande.get("item"),
		"icon": (item or {}).get("icon") or "🛠️",
		"statut": etat,
		"sur_mesure": bool(commande.get("base_item")),
		"manquantes": list(commande.get("manquantes") or []),
		"devis": dict(commande.get("devis") or {}),
		"paye": int(commande.get("paye", 0) or 0),
		"poids": round(float(commande.get("poids", 0) or 0), 2),
		"pret_dans": max(0, int(commande.get("pret_at", 0) or 0) - instant),
		"expire_dans": max(0, int(commande.get("pret_at", 0) or 0)
						   + int(character_stats.COMMANDE_PEREMPTION_SECONDES) - instant),
		"retirable": etat == ETAT_TERMINEE,
	}


def poids_attendu(item_doc: dict, rand_fn=random.random) -> float:
	"""Poids de l'exemplaire à livrer — TIRÉ dans les bornes du doc (`tirer_poids`, fixe ⇒
	sans tirage) au moment où la commande est passée (ou relancée), puis stocké sur la commande :
	`ref_livree` le porte jusqu'au sac."""
	return tirer_poids(item_doc or {}, rand_fn)


def poids_catalogue(item_doc: dict) -> dict:
	"""Poids d'une ligne de catalogue : `poids` = le min (un NOMBRE, que le client formate),
	plus `poids_max` seulement pour un doc à fourchette `[min, max]`."""
	pmin, pmax = poids_bounds(item_doc or {})
	champs = {"poids": round(pmin, 2)}
	if pmax > pmin:
		champs["poids_max"] = round(pmax, 2)
	return champs
