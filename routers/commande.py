# routers/commande.py
# Endpoints de la commande auprès d'un artisan : faire fabriquer ce qui n'est pas en rayon.
#
# TROIS gardes INDÉPENDANTES, et c'est toute l'affaire :
#   `commande.lieu_prend_commandes`      — son catalogue épuré n'est pas vide (tout atelier) ;
#   `commande.lieu_fabrique_sur_mesure`  — réservé aux grandes maisons, SEULE porte vers la
#                                          création d'un doc `item:`/`recette:` en base ;
#   `marche.est_personnalisable`         — porte sur l'OBJET et non sur le lieu : une matière
#                                          ou un demi-produit ne se façonne jamais sur mesure,
#                                          ni un livre, un document, un piège, une miche…
# Une commande de catalogue passe chez l'armurier du coin ; la même assortie de matières
# personnalisées ne passe qu'au Grand Arsenal ; et pas sur une hampe, même là-bas.
# Les deux dernières sont réunies dans `_garde_sur_mesure` — elles ne vont jamais l'une sans
# l'autre, et la liste des matières comme le devis doivent les voir pareil.
#
# Pattern calqué sur routers/scriptorium.py (lui-même sur routers/auberge.py) : accès au lieu
# par prédicat, contrôle AVANT dépense, retrait en MÉMOIRE puis un save autoritatif.
#
# ⚠️ Sens d'import : `routers/commande` → `routers/user`, jamais l'inverse.

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Body

from db.config import get_doc, save_doc, find_docs
from models import character_stats
from utils.auth import get_current_user
from utils.characters import (
	get_selected_character, carried_weight, charge_max_of, credit_character,
	cuivre_to_purse, money_to_cuivre, resolve_item_ref, lieu_label,
)
from utils import artisans_legende
from utils import chasse_signee
from utils import commande as commande_util
from utils import fabrication
from utils import filtres_boutique
from utils import marche
from utils import contenants
from utils import recrutement
from utils import pouvoirs_objets
from utils import proprietes
from utils import renom
from utils.marche import (
	debit_character, get_relation, relation_value, prix_range_cuivre,
	prix_marche, stock_cible_pour, resolve_stock_vente,
)
from routers.user import _inventory_payload, _marchand_vendables, _fiche_payload, _comptoir_ouvert

commande_router = APIRouter()


# ── Accès ───────────────────────────────────────────────────────────────────────

def _acces(current_user: dict, guichet: bool = False) -> tuple[dict, dict]:
	"""`(personnage, lieu)` pour toute opération de commande : personnage sélectionné (404),
	atelier capable d'en prendre une (403). Miroir de `_acces_scriptorium`.

	`guichet` : geste permis COMPTOIR CLOS (consulter ses commandes, retirer une pièce
	terminée — `horaires.GESTES_GUICHET`) ; tout autre geste reste refusé la nuit."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	lieu_doc = get_doc(character.get("lieu", ""))
	# Artisan de légende (utils/artisans_legende.py) : ouvert après son épreuve ; tout le circuit
	# travaille ensuite sur une COPIE du lieu (métier + réserve), jamais sauvée.
	if artisans_legende.bloc(lieu_doc):
		if not artisans_legende.ouvert(character, lieu_doc):
			raise HTTPException(status_code=403, detail="Il ne travaille pas pour vous. Pas encore.")
		if not guichet:
			_comptoir_ouvert(character, lieu_doc)
		return character, artisans_legende.vue_atelier(lieu_doc)
	# Dans une propriété, l'artisan est le PNJ marchand choisi (`atelier_courant`) : commande
	# simple pour tous, sur mesure pour une grande maison — ce que les deux prédicats
	# ci-dessous tranchent déjà sur le doc de l'employé.
	lieu_doc = proprietes.atelier_actif(character, lieu_doc, get_doc) or lieu_doc
	if not lieu_doc or not commande_util.lieu_prend_commandes(lieu_doc, get_doc, _voisins(lieu_doc)):
		raise HTTPException(status_code=403, detail="On ne prend pas de commande ici.")
	# La nuit, le comptoir est clos : ni devis, ni commande, ni relance, ni annulation
	# (`utils/horaires.py`). Le guichet, lui, reste ouvert.
	if not guichet:
		_comptoir_ouvert(character, lieu_doc)
	return character, lieu_doc


def _clos(character: dict, lieu_doc: dict) -> bool:
	"""Comptoir clos (nuit, boutique ordinaire) : la vue se réduit au guichet."""
	from utils import calendrier, horaires
	return horaires.comptoir_clos(lieu_doc, calendrier.periode_effective(character, commande_util.now_epoch()))


def _catalogue_ids(character: dict, lieu_doc: dict, voisins=None) -> list:
	"""Ce qu'on peut commander ICI : le catalogue de l'atelier, ou — chez un artisan de
	légende — les pièces de ses familles que le groupe porte."""
	if artisans_legende.bloc(lieu_doc):
		return artisans_legende.catalogue(lieu_doc, _porteurs(character), get_doc)
	return commande_util.catalogue_commandable(
		lieu_doc, get_doc, _voisins(lieu_doc) if voisins is None else voisins)


def _voisins(lieu_doc: dict) -> list | None:
	"""Les boutiques de la cité — pour une étable SEULEMENT (`find_docs` hors cache)."""
	if not commande_util.lieu_commande_revente(lieu_doc):
		return None
	return commande_util.voisins_cite(lieu_doc, find_docs)


def _flux(lieu_doc: dict):
	"""Le pool de la cité où la commande puise en priorité — jamais pour l'atelier d'une
	propriété, qui vit sur le flux de SON bien (`telluris-proprietes`), pas sur celui de la
	ville. `flux_cite` rend None hors d'une ville."""
	if proprietes.est_atelier(lieu_doc) or artisans_legende.bloc(lieu_doc):
		return None
	cite_id = (lieu_doc or {}).get("lieu_parent")
	return marche.flux_cite(get_doc(cite_id) if cite_id else None)


def _consommer(lieu_doc: dict, resolu: dict) -> None:
	"""Dépense de l'artisan (réserve, rayon, pool de la cité, rayon des voisines) PUIS les
	écritures monde, toutes best-effort : le personnage est déjà sauvé, c'est lui qui fait foi."""
	mutes = commande_util.consommer_atelier(lieu_doc, resolu["source"]["atelier"],
											resolu["flux"], resolu["voisins"])
	if artisans_legende.bloc(lieu_doc):
		return   # copie de travail (`vue_atelier`) : sa réserve est inépuisable, rien à écrire
	save_doc(lieu_doc)   # best-effort : le rayon du lieu est une commodité monde
	for voisin in mutes:
		save_doc(voisin)
	marche.persister_flux(resolu["flux"], save_doc)


def _prix_lot(prix: int) -> list:
	"""Coûts cumulés d'une commande groupée de 1 à `LOT_ACHAT_MAX` pièces : chacune est une
	commande à part, au prix du devis (le client n'en montre que ce que la bourse paie)."""
	return [int(prix) * k for k in range(1, marche.LOT_ACHAT_MAX + 1)]


def _relation_prix(character: dict, lieu_doc: dict) -> dict:
	"""Relation d'un écran de PRIX : cote inchangée, bonus du renom de cité posé (utils/renom.py)."""
	return renom.avec_renom(get_relation(character, lieu_doc), character, lieu_doc, get_doc, find_docs)


def _garde_relation(character: dict, lieu_doc: dict) -> dict:
	"""Même refus que les trois endpoints mutants du marché : un marchand banni ne traite pas."""
	relation = _relation_prix(character, lieu_doc)
	if relation_value(relation) <= 0:
		raise HTTPException(status_code=403, detail="Ce marchand refuse de traiter avec vous.")
	return relation


def _prix_achat(relation, lieu_doc):
	"""`prix_fn` pour `commande.sourcer` : le prix d'achat du marché, relation et marchandage
	compris. Injecté plutôt que recodé — il n'existe qu'UNE formule de prix dans le jeu, et
	c'est celle que le panneau d'achat affiche déjà pour la même matière."""
	def prix(item_id, item_doc, en_rayon):
		pmin, pmax = prix_range_cuivre(item_doc, item_id)
		cible = stock_cible_pour(lieu_doc, item_doc)
		return prix_marche(relation, item_id, pmin, pmax, "achat", en_rayon, cible)
	return prix


def _prix_piece(relation, lieu_doc, item_doc, item_id) -> int:
	"""Prix de base d'une pièce commandée : le prix du marché **à stock nul**.

	⚠️ `stock=0` n'est pas un raccourci : c'est exactement la situation — l'objet n'est pas en
	rayon, c'est pour cela qu'on le commande. Le facteur de rareté de `prix_marche` renchérit
	alors la pièce, ce qui est le comportement voulu et déjà éprouvé côté vitrine.

	Fourchette de `prix_achat_lieu` : celle du rayon, majorée chez un revendeur (étable)."""
	pmin, pmax = marche.prix_achat_lieu(lieu_doc, item_doc, item_id)
	cible = stock_cible_pour(lieu_doc, item_doc)
	return prix_marche(relation, item_id, pmin, pmax, "achat", 0, cible)


def _porteurs(character: dict) -> list:
	"""Les sacs que l'artisan peut puiser : le principal EN TÊTE, ses porteurs, puis leurs
	contenants ouverts — porteurs de plus, comme un compagnon (utils/contenants.py). ⚠️ Source
	UNIQUE de `_resoudre` et de la liste des matières : les deux doivent voir les mêmes sacs."""
	return contenants.avec_contenants([character] + recrutement.porteurs_effectifs(character, get_doc),
									  get_doc, commande_util.now_epoch())


def _save_porteurs(principal: dict, porteurs_mutes: list) -> None:
	"""Persiste le principal (AUTORITATIF : 409 s'il ne passe pas — c'est lui qui porte la
	commande et qui a payé) puis chaque porteur dont le sac a été allégé, en best-effort.

	Même compromis bi-doc que `_save_acteur`/`_save_cast`, faute d'écriture multi-documents
	atomique en CouchDB. L'ordre est celui qui perd le moins : si un compagnon ne passe pas,
	il garde sa matière alors que la commande est enregistrée — le joueur est servi. L'inverse
	lui prendrait sa matière sans rien lui promettre."""
	# Un sac VIRTUEL (contenant ouvert, porteur de plus — utils/contenants.py) réécrit son
	# contenu sur la référence du contenant AVANT le save : celui du principal voyage sur son doc.
	contenants.reporter(porteurs_mutes)
	porteurs_mutes = contenants.porteurs_reels(porteurs_mutes)
	if save_doc(principal) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	for porteur in porteurs_mutes:
		if porteur is principal:
			continue
		if save_doc(porteur) is None:
			print(f"commande: échec de sauvegarde de {porteur.get('_id')} (matière non prélevée)")


# ── Vue commune ─────────────────────────────────────────────────────────────────

def _vue_commandes(character: dict, now: int, lieu_id: str) -> list:
	"""Les commandes du joueur CHEZ CET ARTISAN, la plus proche d'être prête en tête.

	⚠️ Filtrées par lieu, et pas seulement pour la clarté : tout se joue SUR PLACE — on
	retire chez celui qui a fabriqué (`retirable`) et on relance là où l'on a commandé
	(« Cette commande a été passée ailleurs »). Une ligne venue d'un autre atelier n'offrirait
	donc ici que des boutons qui refusent.

	⚠️ Rien n'est perdu : une commande laissée ailleurs vit toujours sur le personnage et
	réapparaît dès qu'il repasse la porte de son artisan."""
	vues = [commande_util.vue(c, get_doc, now)
			for c in (character.get("commandes") or []) if c.get("lieu") == lieu_id]
	return sorted(vues, key=lambda v: (v["statut"] != commande_util.ETAT_TERMINEE, v["pret_dans"]))


def _catalogue_vue(lieu_doc: dict, relation, voisins=None, ids=None) -> list:
	"""Le catalogue commandable, résolu pour le client (nom, icône, prix indicatif).

	⚠️ Le prix annoncé est celui d'une commande où le joueur n'apporte RIEN : pièce + façon.
	C'est le plafond — apporter des ingrédients ne peut que le faire baisser. L'estimer
	autrement demanderait de sourcer les sacs du groupe pour chaque ligne du catalogue, soit
	un balayage complet de l'inventaire par objet fabricable. Le devis, lui, est exact."""
	lignes = []
	if voisins is None:
		voisins = _voisins(lieu_doc)
	# Trophées à apporter, par pièce — une passe sur les seules recettes à trophée du lieu.
	trophees = {}
	for r in marche.recettes_trophee_lieu(lieu_doc):
		produit = marche.objet_final_item_id(r.get("objet_final", ""))
		trophees.setdefault(produit, [
			(get_doc(marche.matiere_item_id(c)) or {}).get("nom") or c
			for c in sorted(marche.cles_trophee(r))])
	ingredients = None   # lu à la première pièce seulement
	if ids is None:
		ids = commande_util.catalogue_commandable(lieu_doc, get_doc, voisins)
	for item_id in ids:
		item = resolve_item_ref(item_id)
		if not item:
			continue
		prix = commande_util.devis(_prix_piece(relation, lieu_doc, item, item_id))["total"]
		lignes.append({
			"trophees": trophees.get(item_id, []),
			"item_id": item_id,
			"nom": item.get("nom") or item_id,
			"icon": item.get("icon") or "🛠️",
			**commande_util.poids_catalogue(item),
			"prix_cuivre": prix,
			"prix": cuivre_to_purse(prix),
			"prix_lot": _prix_lot(prix),   # ⋮ commande groupée
			# ⚠️ Drapeau calculé ICI, jamais redérivé côté client (Convention §10) : une pièce
			# remise au catalogue par le tag `commandable` reste une MATIÈRE, et ne doit pas
			# afficher le bouton « ✨ Sur mesure ».
			"sur_mesure": marche.est_personnalisable(item),
			**marche.fiche_item_fields(item),
		})
		if ingredients is None:
			ingredients = marche.ingredients_sorts_monde()
		lignes[-1]["filtres"] = filtres_boutique.filtres_item(item, ingredients, marche.items_issus_trophee())
	return sorted(lignes, key=lambda l: l["nom"] or "")


def _message_conflit(conflit: dict) -> str:
	"""Refus lisible d'une combinaison interdite (`fabrication.conflits_combinaison`)."""
	noms = ", ".join(dict.fromkeys(d.get("nom") or d.get("_id") or "?" for d in conflit["docs"]))
	if conflit["cle"] == fabrication.FAMILLE_MONSTRE:
		return "Une seule matière issue d'un monstre par pièce (%s)." % noms
	if conflit["cle"] == fabrication.TAG_METAL:
		return "Un seul métal par pièce (%s) : les métaux ne se combinent pas." % noms
	return "Une seule matière de la famille « %s » par pièce (%s)." % (
		fabrication.LIBELLES_FAMILLE.get(conflit["cle"], conflit["cle"]), noms)


def _matieres_vue(lieu_doc: dict, base_doc: dict, porteurs: list) -> list:
	"""Ce qui peut entrer dans CETTE pièce ici, résolu pour le client : le rayon de la maison,
	les sacs de l'expédition et le catalogue du monde (`commande.matieres_disponibles`, qui
	tient la règle). Le client n'a ainsi qu'à choisir dans une liste déjà filtrée, et rien ne
	dépend de sa bonne volonté — le serveur revérifie tout à `passer`.

	⚠️ La liste dépend de l'objet à façonner : elle ne peut pas être servie par le comptoir,
	qui ne sait pas encore ce que le joueur va commander.

	⚠️ `porteurs` est celui de `_resoudre` (principal + `porteurs_effectifs`) : les deux
	doivent voir le même sac, sinon l'overlay proposerait une matière que le devis ne
	trouverait pas.

	⚠️ Tri par DISPONIBILITÉ puis par nom — sac, rayon, puis ce qui reste à trouver : depuis
	que le catalogue alimente la liste, un tri alphabétique seul reléguerait sous une matière
	introuvable celle que le joueur a déjà sur lui. Trié ICI, jamais par le client (§10)."""
	lignes = []
	for entree in commande_util.matieres_disponibles(lieu_doc, base_doc, porteurs, get_doc):
		item = resolve_item_ref(entree["item_id"])
		apporte = fabrication.proprietes_matiere(item)
		lignes.append({
			"item_id": entree["item_id"],
			"nom": item.get("nom") or entree["item_id"],
			"icon": item.get("icon") or "🧱",
			"qty": entree["qty"],
			"qty_sac": entree["qty_sac"],
			"apporte": apporte["nom"],
			"modificateurs": apporte["modificateurs"],
			"pouvoirs": [p["nom"] for p in pouvoirs_objets.pouvoirs_de(apporte["modificateurs"], get_doc)],
			# Calculés ICI (§10) : le client refuse une seconde matière de la même famille
			# (`monstre` compris) sans redériver la règle (le serveur revérifie au devis).
			"metal": fabrication.est_metal(item),
			"familles": [{"cle": f, "libelle": fabrication.LIBELLES_FAMILLE[f]}
						 for f in fabrication.familles_matiere(item)],
			"creature": fabrication.creature_matiere(item),
		})
	return sorted(lignes, key=lambda l: (0 if l["qty_sac"] else (1 if l["qty"] else 2),
										 l["nom"] or ""))


# ── GET : l'état du comptoir de commande ────────────────────────────────────────

@commande_router.get("/commande")
def comptoir_commande(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Ce que cet artisan sait faire, et où en sont les commandes du joueur.

	⚠️ `def` et non `async def` : lecture PURE (comme `marchand_quotes`), donc FastAPI la
	bascule sur le threadpool et la boucle d'événements n'est pas bloquée pendant les
	lectures. Les endpoints qui écrivent restent `async def`."""
	character, lieu_doc = _acces(current_user, guichet=True)
	relation = _relation_prix(character, lieu_doc)
	sur_mesure = commande_util.lieu_fabrique_sur_mesure(lieu_doc)
	clos = _clos(character, lieu_doc)
	return {
		"lieu_label": lieu_label(lieu_doc),
		"sur_mesure": sur_mesure,
		# Guichet de nuit : ses commandes seules, aucun catalogue (rien ne se commande).
		"clos": clos,
		"catalogue": [] if clos else _catalogue_vue(lieu_doc, relation, ids=_catalogue_ids(character, lieu_doc)),
		# ⚠️ Pas de `matieres` ici : ce que la maison accepte dépend de la PIÈCE
		# (`fabrication_<categorie>`), que le comptoir ne connaît pas encore. L'overlay les
		# demande à l'ouverture (`/api/commande/matieres`).
		"matieres_max": int(character_stats.COMMANDE_MATIERES_MAX),
		"commandes": _vue_commandes(character, commande_util.now_epoch(),
									lieu_doc.get("_id", "")),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		"delai": int(character_stats.COMMANDE_DELAI_SECONDES),
		"now": commande_util.now_epoch(),
	}


def _garde_sur_mesure(lieu_doc: dict, base_doc: dict) -> None:
	"""Les DEUX gardes du sur-mesure, ensemble parce qu'elles ne vont jamais l'une sans
	l'autre — et elles ne disent pas la même chose :

	- la MAISON sait-elle inventer ? (`lieu_fabrique_sur_mesure`, SEULE porte vers la création
	  d'un doc `item:`/`recette:`) ;
	- cet OBJET se façonne-t-il ? (`est_personnalisable`, garde INDÉPENDANTE portant sur
	  l'objet) — on ne façonne pas une hampe ou un lingot sur mesure, fût-ce au Grand Arsenal,
	  et elle tient même quand le tag `commandable` a remis la pièce au catalogue : le tag
	  rouvre la commande, jamais la personnalisation. Un grimoire, une miche, un piège se
	  commandent, mais ne se personnalisent pas (sauf tag `personnalisable`)."""
	if not commande_util.lieu_fabrique_sur_mesure(lieu_doc):
		raise HTTPException(
			status_code=403,
			detail="Cet artisan ne travaille que sur ses propres modèles.")
	if marche.est_intermediaire(base_doc):
		raise HTTPException(
			status_code=422,
			detail="On ne façonne pas une matière première sur mesure.")
	if not marche.est_personnalisable(base_doc):
		raise HTTPException(
			status_code=422,
			detail="Cette pièce se commande telle quelle : elle ne se façonne pas sur mesure.")


@commande_router.get("/commande/matieres")
def matieres_sur_mesure(
	current_user: Annotated[dict, Depends(get_current_user)],
	item_id: str = "",
):
	"""Les matières admises POUR CETTE PIÈCE — la liste du ✨ sur-mesure : le rayon de la
	maison et les sacs de l'expédition.

	⚠️ Servie ici et non par le comptoir : une matière entre dans la pièce soit parce que la
	maison la travaille, soit parce que son tag `fabrication_<famille>` l'y destine — et la
	famille, c'est celle de l'objet que le joueur vient de choisir. Le comptoir ne la connaît
	pas encore.

	`def` et non `async def` : lecture PURE, comme le comptoir."""
	character, lieu_doc = _acces(current_user)
	if not item_id or item_id not in _catalogue_ids(character, lieu_doc):
		raise HTTPException(status_code=422, detail="Cet artisan ne sait pas fabriquer cet objet.")
	base_doc = get_doc(item_id)
	if not base_doc:
		raise HTTPException(status_code=422, detail="Objet introuvable")
	_garde_sur_mesure(lieu_doc, base_doc)
	porteurs = _porteurs(character)
	legende = bool(artisans_legende.bloc(lieu_doc))
	vue = {"item_id": item_id, "matieres": _matieres_vue(lieu_doc, base_doc, porteurs),
		   "exemplaires": _exemplaires_vue(character, base_doc, porteurs, legende)}
	if legende:
		vue["offrandes"] = _offrandes_vue(character, porteurs)
	return vue


def _offrandes_vue(character: dict, porteurs: list) -> list:
	"""Ce que le groupe peut OFFRIR à un artisan de légende, résolu pour le client :
	`{porteur, index, item_id}` à renvoyer tel quel dans `offrande`. `rang` se compare à celui
	de l'exemplaire confié (`_exemplaires_vue`) ; le serveur revérifie à l'envoi."""
	noms = {(p or {}).get("_id"): (p or {}).get("nom") or "" for p in porteurs}
	vue = []
	for o in artisans_legende.offrandes(porteurs, get_doc):
		doc = get_doc(o["item_id"]) or {}
		vue.append({**o, "nom": doc.get("nom") or o["item_id"], "icon": doc.get("icon") or "🎁",
					"rarete": artisans_legende.rarete_de(doc),
					"chez": "" if o["porteur"] == character.get("_id") else noms.get(o["porteur"], "")})
	return vue


def _exemplaires_vue(character: dict, base_doc: dict, porteurs: list, legende: bool = False) -> list:
	"""Les exemplaires de la pièce que l'expédition peut CONFIER à l'artisan, résolus pour le
	client : `{porteur, index}` à renvoyer tels quels dans `base`, et un libellé — nom propre
	s'il y en a un, porteur s'il n'est pas le principal. Le serveur revérifie à l'envoi.

	Une VARIANTE du base (retouche) porte en plus `incorporees` : ses matières déjà façonnées,
	résolues comme celles de `_matieres_vue` (familles, créature, métal) pour que le client
	refuse doublon, conflit et dépassement sans redériver la règle (§10). Une variante qui a
	déjà `COMMANDE_MATIERES_MAX` matières n'est pas proposée : elle ne se retouche plus."""
	noms = {(p or {}).get("_id"): (p or {}).get("nom") or "" for p in porteurs}
	maxi = int(character_stats.COMMANDE_MATIERES_MAX)
	vue = []
	for e in commande_util.exemplaires_base(porteurs, base_doc.get("_id"), get_doc):
		ligne = {"porteur": e["porteur"], "index": e["index"],
				 "nom": e["nom_perso"] or base_doc.get("nom") or base_doc.get("_id"),
				 "chez": "" if e["porteur"] == character.get("_id") else noms.get(e["porteur"], "")}
		if legende:   # rareté de la pièce PORTÉE : ce qu'il demande en offrande
			ligne["rang"] = artisans_legende.rang(get_doc(e["variante"]) if e.get("variante") else base_doc)
		if e.get("variante"):
			if len(e["matieres"]) >= maxi:
				continue
			if not e["nom_perso"]:
				ligne["nom"] = (get_doc(e["variante"]) or {}).get("nom") or ligne["nom"]
			ligne["incorporees"] = []
			for m in e["matieres"]:
				doc = get_doc(m["item"]) or {}
				ligne["incorporees"].append({
					"item_id": m["item"], "nom": doc.get("nom") or m["item"],
					"metal": fabrication.est_metal(doc),
					"familles": [{"cle": f, "libelle": fabrication.LIBELLES_FAMILLE[f]}
								 for f in fabrication.familles_matiere(doc)],
					"creature": fabrication.creature_matiere(doc),
				})
		vue.append(ligne)
	return vue


# ── Résolution commune devis / passer ───────────────────────────────────────────

def _resoudre(character: dict, lieu_doc: dict, relation, body: dict) -> dict:
	"""Tout ce qu'une commande demande de savoir, SANS rien écrire ni muter.

	Partagé par `devis` (qui s'arrête là) et `passer` (qui enchaîne sur la dépense) : les deux
	doivent voir exactement la même chose, sinon le prix affiché ne serait pas celui débité.
	Rend `{item_id, base_doc, matieres_docs, matieres, source, detail, porteurs, flux, voisins}`
	— `flux` et `voisins` LUS ici, consommés par `_consommer` : le pool qui a validé la
	commande est celui qu'on entame."""
	item_id = (body or {}).get("item_id")
	if not item_id:
		raise HTTPException(status_code=422, detail="Aucun objet demandé")
	voisins = _voisins(lieu_doc)
	if item_id not in _catalogue_ids(character, lieu_doc, voisins):
		raise HTTPException(status_code=422, detail="Cet artisan ne sait pas fabriquer cet objet.")

	base_doc = get_doc(item_id)
	if not base_doc:
		raise HTTPException(status_code=422, detail="Objet introuvable")

	flux = _flux(lieu_doc)
	matieres_demandees = fabrication.normaliser_matieres((body or {}).get("matieres"))
	if commande_util.lieu_commande_revente(lieu_doc):
		# Étable : elle ne fabrique rien, elle fait venir la pièce telle quelle — pool de la
		# cité, puis rayon d'une boutique qui la produit. Rien à apporter, rien à façonner.
		if matieres_demandees:
			raise HTTPException(status_code=403,
								detail="Ici, on fait venir la pièce telle quelle, sans la façonner.")
		source = commande_util.sourcer_revente(item_id, flux, voisins, get_doc)
		source["credit_matieres"] = 0
		detail = commande_util.devis(_prix_piece(relation, lieu_doc, base_doc, item_id))
		return {
			"item_id": item_id, "base_doc": base_doc, "matieres_docs": [], "matieres": [],
			"source": source, "detail": detail, "porteurs": [character],
			"flux": flux, "voisins": voisins, "exemplaire": None,
		}

	if matieres_demandees:
		_garde_sur_mesure(lieu_doc, base_doc)

	porteurs = _porteurs(character)
	retenus = set()
	# Artisan de légende : il ne fabrique rien de neuf, il reprend la pièce qu'on lui confie.
	legende = artisans_legende.bloc(lieu_doc)
	if legende and not (matieres_demandees and (body or {}).get("base")):
		raise HTTPException(status_code=422,
							detail="Il ne reprend que la pièce que vous lui confiez, avec de quoi la travailler.")

	# Pièce de base APPORTÉE (`body.base` = {porteur, index}) : sur mesure seulement. Elle
	# tient lieu de toute la recette — trophée compris —, et elle est retenue pour qu'aucune
	# passe ne la prenne une seconde fois. Une VARIANTE du base est admise (RETOUCHE) : ses
	# matières déjà incorporées rejoignent les nouvelles dans la pièce finale.
	exemplaire = None
	if (body or {}).get("base"):
		if not matieres_demandees:
			raise HTTPException(status_code=422,
								detail="On n'apporte sa pièce que pour la faire façonner sur mesure.")
		exemplaire = commande_util.exemplaire_base(porteurs, item_id, body["base"], get_doc)
		if exemplaire is None:
			raise HTTPException(status_code=422, detail="Cette pièce n'est plus dans vos sacs.")
		retenus.add((exemplaire["porteur"].get("_id") or "", exemplaire["index"]))
	incorporees = (exemplaire or {}).get("incorporees") or []

	# L'OFFRANDE d'un artisan de légende, retenue AVANT tout sourçage : le même lingot ne peut
	# pas être offert ET façonné. Absente, le devis se fait quand même ; `passer` la réclame.
	offrande = None
	if legende and (body or {}).get("offrande"):
		offrande = artisans_legende.offrande_choisie(porteurs, body["offrande"], get_doc)
		if offrande is None:
			raise HTTPException(status_code=422, detail="Cette offrande n'est plus dans vos sacs.")
		if not artisans_legende.offrande_admise(get_doc(offrande["item_id"]), get_doc(exemplaire["item_id"])):
			raise HTTPException(status_code=422,
								detail="Il veut une matière ou une dépouille au moins aussi rare que la pièce.")
		retenus.add((offrande["porteur"].get("_id") or "", offrande["index"]))

	# Retouche : on n'ajoute que du NOUVEAU — une matière déjà façonnée dans la pièce ne s'y
	# remet pas (sinon « acier ×2 », puis ×3, à chaque passage).
	deja = {e["item"] for e in incorporees}
	for entree in matieres_demandees:
		if entree["item"] in deja:
			raise HTTPException(
				status_code=422,
				detail="%s est déjà façonné dans cette pièce."
					   % ((get_doc(entree["item"]) or {}).get("nom") or entree["item"]))
	# ⚠️ TOUTES les limites de fabrication portent sur la pièce FINALE (matières incorporées
	# + nouvelles) : une retouche ne fait jamais ce qu'une commande unique interdit.
	matieres_finales = fabrication.normaliser_matieres(incorporees + matieres_demandees)
	if len(matieres_finales) > int(character_stats.COMMANDE_MATIERES_MAX):
		raise HTTPException(
			status_code=422,
			detail="Pas plus de %d matières dans une même pièce."
				   % int(character_stats.COMMANDE_MATIERES_MAX))
	# ⚠️ L'apport additif d'une matière est multiplié par sa quantité : sans ce plafond, une
	# requête forgée « acier ×20 » donnait +40 dégâts (le client envoie toujours 1).
	if any(int(e["quantite"]) > int(character_stats.COMMANDE_QUANTITE_MAX) for e in matieres_finales):
		raise HTTPException(
			status_code=422,
			detail="Pas plus de %d exemplaire(s) d'une même matière dans une pièce."
				   % int(character_stats.COMMANDE_QUANTITE_MAX))

	matieres_docs = []
	for entree in matieres_demandees:
		doc = get_doc(entree["item"])
		if not doc:
			raise HTTPException(status_code=422, detail="Matière introuvable")
		# ⚠️ La pièce est passée : une matière peut être admise par son tag
		# `fabrication_<famille de la pièce>` sans que la maison la travaille. Sans elle,
		# le serveur refuserait ce que l'overlay vient de proposer.
		if not commande_util.matiere_acceptee(lieu_doc, doc, base_doc):
			raise HTTPException(
				status_code=422,
				detail="%s n'entre pas dans le tour de main de cette maison."
					   % (doc.get("nom") or entree["item"]))
		matieres_docs.append((doc, entree["quantite"]))
	# Celles de la pièce retouchée : déjà façonnées, l'artisan n'a pas à les savoir travailler
	# (`matiere_acceptee` ne vaut que pour ce qu'il ajoute), mais elles comptent dans la pièce.
	for entree in incorporees:
		doc = get_doc(entree["item"])
		if not doc:
			raise HTTPException(status_code=422, detail="Matière introuvable")
		matieres_docs.append((doc, entree["quantite"]))

	# Une matière par famille, `monstre` compris (`fabrication.conflits_combinaison`) —
	# tenu ICI, donc pour `devis`, `passer` et « Relancer » : le client refuse déjà la seconde,
	# une requête forgée aussi. Sur la pièce FINALE (retouche comprise).
	conflits = fabrication.conflits_combinaison(matieres_docs)
	if conflits:
		raise HTTPException(status_code=422, detail=_message_conflit(conflits[0]))

	# ── DEUX passes, et elles ne se facturent pas pareil ────────────────────────────
	# Les ingrédients de la RECETTE sont déjà compris dans `prix_base` (le coût de revient se
	# propage par les recettes, × MARGE_TRANSFO) : les apporter vaut une REMISE, les laisser à
	# l'artisan ne coûte rien de plus. Les matières SUR MESURE ne sont dans le prix d'aucun
	# objet de base : elles se paient en supplément. Cf. `commande.devis`.
	#
	# ⚠️ Les deux passes PARTAGENT leurs emplacements retenus : sans quoi le même lingot
	# serait crédité comme ingrédient ET fourni gratuitement comme matière sur mesure.
	#
	# ⚠️ ORDRE des sacs : ce qui n'a AUCUN autre recours se sert en premier. 1) les trophées de
	# la recette (sacs seuls), 2) les matières sur mesure (sinon le comptoir, souvent vide),
	# 3) le reste de la recette (que l'artisan trouve aussi de son côté). Recette d'abord, un
	# seul croc en sac partait dans le Collier de crocs et le croc « sur mesure » manquait,
	# alors que l'artisan avait de quoi fournir ceux de la recette.
	recette = None if exemplaire else commande_util.recette_pour(lieu_doc, item_id)
	besoins_recette = list(marche.recette_matieres(recette)) if recette else []
	# `atelier=True` : ce que le joueur n'apporte pas, l'artisan le prend dans SA réserve, dans
	# son rayon, dans le pool de la cité (la commande passe AVANT le flux), au rayon d'une
	# boutique sœur, ou le fabrique — sans rien facturer : c'est déjà payé par le prix de la
	# pièce. Jamais les voisines pour l'atelier d'une propriété, qui vit sur SON bien.
	voisins = ([] if proprietes.est_atelier(lieu_doc)
			   else commande_util.voisins_cite(lieu_doc, find_docs))
	# Le trophée d'une recette à trophée ne vient que des sacs (`marche.est_recette_trophee`).
	trophees = marche.cles_trophee(recette)
	src_trophees = commande_util.sourcer([b for b in besoins_recette if b[0] in trophees],
										 porteurs, lieu_doc, get_doc, retenus=retenus,
										 atelier=True, flux=flux, voisins=voisins,
										 trophees=trophees)

	besoins_sur_mesure = [(e["item"], e["quantite"]) for e in matieres_demandees]
	src_sur_mesure = commande_util.sourcer(besoins_sur_mesure, porteurs, lieu_doc, get_doc,
										   _prix_achat(relation, lieu_doc), retenus)

	src_reste = commande_util.sourcer([b for b in besoins_recette if b[0] not in trophees],
									  porteurs, lieu_doc, get_doc, retenus=retenus,
									  atelier=True, flux=flux, voisins=voisins)
	src_recette = {k: src_trophees[k] + src_reste[k] for k in ("fournies", "atelier", "manquantes")}

	# Remise : ce que l'artisan n'aura pas à acheter parce que le client l'a apporté, au coût
	# de revient (pas au prix de vente — le joueur contribue, il ne revend pas).
	credit = sum(marche.cout_production_cuivre(f["item_id"]) for f in src_recette["fournies"])
	prix_base = _prix_piece(relation, lieu_doc, base_doc, item_id)
	if exemplaire:
		# La pièce entière est fournie : remise de tout `prix_base` — restent la façon, la
		# complexité et les matières sur mesure. `devis` plafonne de toute façon à `prix_base`.
		credit = prix_base

	source = {
		"fournies": ([exemplaire] if exemplaire else [])
					+ src_recette["fournies"] + src_sur_mesure["fournies"],
		"atelier": src_recette["atelier"],
		"achetees": src_sur_mesure["achetees"],
		"manquantes": src_recette["manquantes"] + src_sur_mesure["manquantes"],
		"cout_matieres": src_sur_mesure["cout_matieres"],
		"credit_matieres": credit,
	}

	# Façon et complexité : les seules matières AJOUTÉES — on paie ce que l'artisan fait, pas
	# ce qui était déjà fait (la pièce retouchée est remise en entier, comme un base apporté).
	detail = commande_util.devis(prix_base, source["cout_matieres"], credit,
								 len(matieres_demandees))
	return {
		"item_id": item_id, "base_doc": base_doc, "matieres_docs": matieres_docs,
		"matieres": matieres_finales, "source": source,
		"detail": detail, "porteurs": porteurs, "flux": flux, "voisins": voisins,
		"exemplaire": exemplaire, "offrande": offrande, "offrande_due": bool(legende) and not offrande,
	}


@commande_router.post("/commande/devis")
def devis_commande(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Simulation sans engagement : le prix et l'état des matières, **sans rien écrire**.

	⚠️ Aucun doc `item:`/`recette:` n'est créé ici, même pour une variante inédite — c'est ce
	qui permet au client de rafraîchir le devis à chaque matière ajoutée sans laisser derrière
	lui une traînée de définitions que personne n'a commandées. La variante ne naît qu'au
	moment où le joueur paie."""
	character, lieu_doc = _acces(current_user)
	relation = _garde_relation(character, lieu_doc)
	resolu = _resoudre(character, lieu_doc, relation, body)
	source = resolu["source"]

	apercu = None
	if resolu["matieres_docs"]:
		# Construit EN MÉMOIRE pour montrer ce que la pièce vaudra : mêmes règles que le doc
		# qui sera écrit, mais rien n'est persisté.
		apercu = fabrication.variante_doc(resolu["base_doc"], resolu["matieres_docs"])
	return {
		"item_id": resolu["item_id"],
		"nom": (apercu or resolu["base_doc"]).get("nom"),
		"devis": resolu["detail"],
		"total": cuivre_to_purse(resolu["detail"]["total"]),
		"fournies": [{"cle": f["cle"], "item_id": f["item_id"]} for f in source["fournies"]],
		"atelier": source["atelier"],
		"achetees": source["achetees"],
		"manquantes": source["manquantes"],
		"base_apportee": bool(resolu.get("exemplaire")),
		"offrande_due": bool(resolu.get("offrande_due")),
		# ⋮ commande groupée : aucune quand la pièce est apportée (il n'y en a qu'une).
		"prix_lot": [] if resolu.get("exemplaire") else _prix_lot(resolu["detail"]["total"]),
		"apercu": apercu,
		"purse": cuivre_to_purse(money_to_cuivre(character)),
	}


# ── POST : passer la commande ───────────────────────────────────────────────────

@commande_router.post("/commande/passer")
async def passer_commande(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Engage la commande : crée la variante s'il y a lieu, prélève les matières, débite la
	bourse et inscrit la commande sur le personnage.

	⚠️ Prélèvement et inscription tiennent dans la MÊME mutation, donc le même `save_doc` :
	la double consommation des matières et la double fabrication sont impossibles par
	construction, sans transaction inter-documents (§8/§18 du cahier des charges).

	⚠️ Une matière introuvable ne fait pas échouer (§7 cas C) : la commande naît
	`en_attente_materiaux`, rien n'est prélevé et rien n'est débité."""
	character, lieu_doc = _acces(current_user)
	relation = _garde_relation(character, lieu_doc)
	# Commande groupée (⋮ du bouton) : `quantite` pièces identiques, chacune sa commande.
	n = marche.quantite_lot((body or {}).get("quantite"))
	if n is None:
		raise HTTPException(status_code=422,
							detail="Pas plus de %d pièces d'un coup." % marche.LOT_ACHAT_MAX)
	if n > 1 and (body or {}).get("base"):
		raise HTTPException(status_code=422, detail="Vous n'apportez qu'une pièce à façonner.")
	resolu = _resoudre(character, lieu_doc, relation, body)
	now = commande_util.now_epoch()

	commande_util.purger_commandes(character, now)

	# Toutes payables d'avance, sinon rien (le prix d'une pièce suivante peut encore bouger
	# d'un rien — matières achetées au rayon — : la boucle s'arrête alors à la dernière payée).
	if n > 1 and not resolu["source"]["manquantes"] \
			and resolu["detail"]["total"] * n > money_to_cuivre(character):
		raise HTTPException(status_code=422, detail="Fonds insuffisants pour %d pièces." % n)

	faites, attente, nom = 0, 0, resolu["base_doc"].get("nom") or resolu["item_id"]
	for k in range(n):
		try:
			if k:
				resolu = _resoudre(character, lieu_doc, relation, body)
			nom, en_attente = _passer_une(character, lieu_doc, relation, resolu, now)
		except HTTPException:
			if not k:
				raise
			break   # une pièce suivante ne passe plus (fonds, matières) : les précédentes tiennent
		faites += 1
		attente += int(en_attente)
	if attente == faites:
		message = "Il manque de quoi la faire — l'artisan la garde en attente." if n == 1 else \
			"Il manque de quoi les faire — l'artisan garde %d commande(s) en attente." % faites
	elif n == 1:
		message = "Commande passée : %s." % nom
	else:
		message = "%s%d commandes passées : %s%s." % (
			"" if faites == n else "Seulement ", faites, nom,
			" (%d en attente de matières)" % attente if attente else "")
	return _payload_commande(character, lieu_doc, relation, now, message=message)


def _passer_une(character: dict, lieu_doc: dict, relation, resolu: dict, now: int) -> tuple:
	"""UNE pièce de `passer_commande`, personnage sauvé : `(nom de la pièce, en attente ?)`."""
	source = resolu["source"]

	# ⚠️ Pièce apportée : pas de mise en attente. L'intention devrait désigner UN exemplaire
	# par sa position dans un sac, qui aura bougé à la relance ; on refuse donc tant que les
	# matières ne sont pas réunies — rien n'est pris, rien n'est débité.
	exemplaire = resolu.get("exemplaire")
	if resolu.get("offrande_due"):
		raise HTTPException(status_code=422, detail="Il attend votre offrande avant de prendre la pièce.")
	if exemplaire and source["manquantes"]:
		raise HTTPException(
			status_code=422,
			detail="Il manque %s : réunissez les matières avant de confier votre pièce."
				   % ", ".join(m.get("nom") or (get_doc(marche.matiere_item_id(m["cle"])) or {}).get("nom")
							   or m["cle"] for m in source["manquantes"]))

	# Cas C : on enregistre l'intention, on ne touche ni au sac ni à la bourse.
	# ⚠️ L'intention, c'est la pièce ET ses matières. Sans `base_item`/`matieres`, une commande
	# sur mesure mise en attente ressortait NUE de « Relancer » (qui re-résout depuis
	# `base_item or item` et `matieres`) : le joueur retrouvait la pièce de catalogue, sans un
	# mot. `item` reste l'id du base — la variante n'est créée qu'au paiement, c'est voulu.
	if source["manquantes"]:
		enr = commande_util.nouvelle_commande(
			lieu_doc, resolu["item_id"], resolu["detail"], now=now,
			base_item=resolu["base_doc"]["_id"] if resolu["matieres_docs"] else "",
			matieres=resolu["matieres"],
			manquantes=source["manquantes"])
		character.setdefault("commandes", []).append(enr)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		return resolu["base_doc"].get("nom") or resolu["item_id"], True

	# La variante n'est créée QU'ICI, au moment où le joueur engage son argent.
	item_id, base_item = resolu["item_id"], ""
	item_doc = resolu["base_doc"]
	if resolu["matieres_docs"]:
		try:
			item_doc, _cree = fabrication.assurer_variante(
				resolu["base_doc"], resolu["matieres_docs"], lieu_doc, get_doc, save_doc,
				now=now, **commande_util.prix_variante(resolu["base_doc"], resolu["matieres_docs"]))
		except ValueError as err:
			raise HTTPException(status_code=409, detail=str(err))
		item_id = item_doc["_id"]
		base_item = resolu["base_doc"]["_id"]
	poids = commande_util.poids_attendu(item_doc)

	purse = debit_character(character, resolu["detail"]["total"])
	if purse is None:
		raise HTTPException(status_code=422, detail="Fonds insuffisants")
	if proprietes.est_atelier(lieu_doc):
		# Marchand employé : la commande se paie dans SA caisse (relevée par le propriétaire).
		proprietes.encaisser(lieu_doc, resolu["detail"]["total"])

	# ⚠️ Retrait en MÉMOIRE d'abord, sauvegarde ensuite (même séquence que le scriptorium) :
	# un échec de save laisse les sacs intacts en base.
	# L'offrande part avec — en UN retrait, les index se décalent —, mais elle ne laisse rien
	# sur la pièce : ni matière, ni signature de trophée.
	offrande = resolu.get("offrande")
	ref_offerte = offrande["porteur"]["inventaire"][offrande["index"]] if offrande else None
	pris = source["fournies"] + ([offrande] if offrande else [])
	retirees = [r for r in commande_util.retirer_fournitures(pris) if not offrande or r is not ref_offerte]
	commande_util.retirer_du_rayon(lieu_doc, source["achetees"])

	enr = commande_util.nouvelle_commande(
		lieu_doc, item_id, resolu["detail"], now=now, base_item=base_item,
		matieres=resolu["matieres"],
		fournies=[{"cle": f["cle"], "item_id": f["item_id"]} for f in source["fournies"]],
		achetees=source["achetees"], poids=poids,
		nom_perso=(exemplaire or {}).get("nom_perso", ""),
		chasse=chasse_signee.chasse_des_refs(retirees))
	character.setdefault("commandes", []).append(enr)

	mutes = {id(f["porteur"]): f["porteur"] for f in pris}
	_save_porteurs(character, list(mutes.values()))
	_consommer(lieu_doc, resolu)
	return item_doc.get("nom") or item_id, False


# ── POST : relancer une commande en attente de matériaux ────────────────────────

@commande_router.post("/commande/relancer")
async def relancer_commande(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Reprend une commande restée `en_attente_materiaux` (§7 cas C) — le joueur est revenu
	avec ce qui manquait, ou l'artisan s'est réapprovisionné.

	⚠️ Tout est RE-RÉSOLU depuis zéro (même `_resoudre` que `passer`), jamais rejoué depuis le
	devis figé : les prix, les stocks et les sacs ont bougé depuis. Sans cela, une commande
	posée quand le lingot valait 400 serait honorée à ce prix un mois plus tard.

	⚠️ Rien n'a été prélevé ni débité à la création — il n'y a donc rien à rembourser si elle
	manque encore, et aucun risque de double consommation : l'entrée est REMPLACÉE, pas
	dupliquée."""
	character, lieu_doc = _acces(current_user)
	relation = _garde_relation(character, lieu_doc)
	now = commande_util.now_epoch()

	cmd = commande_util.trouver(character, (body or {}).get("commande_id"))
	if cmd is None:
		raise HTTPException(status_code=422, detail="Commande introuvable")
	if commande_util.statut(cmd, now) != commande_util.ETAT_ATTENTE_MATERIAUX:
		raise HTTPException(status_code=422, detail="Cette commande n'attend pas de matériaux.")
	if cmd.get("lieu") != lieu_doc.get("_id"):
		raise HTTPException(status_code=422, detail="Cette commande a été passée ailleurs.")

	resolu = _resoudre(character, lieu_doc, relation,
					   {"item_id": cmd.get("base_item") or cmd.get("item"),
						"matieres": cmd.get("matieres")})
	source = resolu["source"]
	if source["manquantes"]:
		cmd["manquantes"] = source["manquantes"]
		cmd["devis"] = resolu["detail"]
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		return _payload_commande(character, lieu_doc, relation, now,
								 message="Il manque toujours de quoi la faire.")

	item_id, base_item = resolu["item_id"], ""
	item_doc = resolu["base_doc"]
	if resolu["matieres_docs"]:
		try:
			item_doc, _cree = fabrication.assurer_variante(
				resolu["base_doc"], resolu["matieres_docs"], lieu_doc, get_doc, save_doc,
				now=now, **commande_util.prix_variante(resolu["base_doc"], resolu["matieres_docs"]))
		except ValueError as err:
			raise HTTPException(status_code=409, detail=str(err))
		item_id = item_doc["_id"]
		base_item = resolu["base_doc"]["_id"]

	purse = debit_character(character, resolu["detail"]["total"])
	if purse is None:
		raise HTTPException(status_code=422, detail="Fonds insuffisants")
	if proprietes.est_atelier(lieu_doc):
		# Marchand employé : la commande se paie dans SA caisse (relevée par le propriétaire).
		proprietes.encaisser(lieu_doc, resolu["detail"]["total"])

	retirees = commande_util.retirer_fournitures(source["fournies"])
	commande_util.retirer_du_rayon(lieu_doc, source["achetees"])

	# L'entrée est REMPLACÉE à la même place : le délai de fabrication court à partir de
	# maintenant, puisque c'est maintenant que l'artisan s'y met.
	neuve = commande_util.nouvelle_commande(
		lieu_doc, item_id, resolu["detail"], now=now, base_item=base_item,
		matieres=resolu["matieres"],
		fournies=[{"cle": f["cle"], "item_id": f["item_id"]} for f in source["fournies"]],
		achetees=source["achetees"],
		poids=commande_util.poids_attendu(item_doc),
		chasse=cmd.get("chasse") or chasse_signee.chasse_des_refs(retirees))
	neuve["id"] = cmd["id"]
	neuve["cree_at"] = int(cmd.get("cree_at", now) or now)
	character["commandes"] = [neuve if c is cmd else c for c in character.get("commandes", [])]

	mutes = {id(f["porteur"]): f["porteur"] for f in source["fournies"]}
	_save_porteurs(character, list(mutes.values()))
	_consommer(lieu_doc, resolu)

	return _payload_commande(character, lieu_doc, relation, now, purse=purse,
							 message="L'artisan s'y met : %s." % (item_doc.get("nom") or item_id))


# ── POST : retirer ──────────────────────────────────────────────────────────────

@commande_router.post("/commande/retirer")
def retirer_commande(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Retire une pièce terminée. L'exemplaire est une RÉFÉRENCE d'inventaire enrichie
	(`fabrique_par`, `commande_at`), jamais un document : `resolve_item_ref` sait déjà
	l'afficher, et tout le jeu (sac, sol, combat, marché) le voit sans rien changer.

	Permis la nuit (guichet, `horaires.GESTES_GUICHET`) : la pièce est payée et terminée."""
	character, lieu_doc = _acces(current_user, guichet=True)
	now = commande_util.now_epoch()

	cmd = commande_util.trouver(character, (body or {}).get("commande_id"))
	if cmd is None:
		raise HTTPException(status_code=422, detail="Commande introuvable")
	etat = commande_util.statut(cmd, now)
	if etat == commande_util.ETAT_EXPIREE:
		raise HTTPException(status_code=422, detail="Trop tard : l'artisan a écoulé la pièce.")
	if not commande_util.retirable(cmd, lieu_doc.get("_id"), now):
		raise HTTPException(status_code=422, detail="Cette commande n'est pas prête ici.")

	item = resolve_item_ref(cmd.get("item"))
	if not item:
		# La définition a disparu sous la commande : on rembourse plutôt que de livrer du vide.
		commande_util.marquer(cmd, commande_util.ETAT_IMPOSSIBLE)
		purse = credit_character(character, int(cmd.get("paye", 0) or 0))
		# ⚠️ Purger AVANT le save : après, la liste nettoyée ne serait qu'en mémoire et la
		# commande soldée reviendrait au prochain chargement.
		commande_util.purger_commandes(character, now)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		relation = _relation_prix(character, lieu_doc)
		return _payload_commande(character, lieu_doc, relation, now, purse=purse,
								 message="L'artisan ne retrouve pas votre pièce — vous êtes remboursé.")

	ref = commande_util.ref_livree(cmd)
	poids = float(ref.get("poids") or item.get("poids", 0) or 0)
	if carried_weight(character) + poids > charge_max_of(character):
		raise HTTPException(status_code=422, detail="Trop chargé pour emporter cette pièce.")

	# ⚠️ Marquage et ajout dans la MÊME mutation : c'est ce qui rend le double retrait
	# impossible, sans verrou ni transaction.
	character.setdefault("inventaire", []).append(ref)
	commande_util.marquer(cmd, commande_util.ETAT_LIVREE)
	# ⚠️ Purger AVANT le save, pas après : une purge postérieure ne vivrait qu'en mémoire et
	# la commande livrée reviendrait au prochain chargement — un second retrait la trouverait
	# encore. C'est le marquage qui interdit le double retrait, mais la liste doit suivre.
	commande_util.purger_commandes(character, now)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	relation = _relation_prix(character, lieu_doc)
	payload = _payload_commande(character, lieu_doc, relation, now,
								message="Retiré : %s." % (item.get("nom") or cmd.get("item")))
	payload["retire"] = resolve_item_ref(ref)
	# La pièce entre au sac : charge magique, consommables de la barre… (Convention §10).
	payload["fiche"] = _fiche_payload(character)
	return payload


# ── POST : annuler / oublier ────────────────────────────────────────────────────

@commande_router.post("/commande/annuler")
def annuler_commande(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Annule une commande, ou écarte une commande perdue.

	- **en attente de matériaux** : rien n'a été prélevé ni débité, l'entrée disparaît ;
	- **en fabrication ou prête** : la pièce est entamée — les matières et le prix sont
	  perdus. C'est la contrepartie du délai, et le client l'annonce avant de confirmer ;
	- **expirée** : il n'y a plus rien à perdre, l'entrée est simplement écartée."""
	character, lieu_doc = _acces(current_user)
	now = commande_util.now_epoch()

	cmd = commande_util.trouver(character, (body or {}).get("commande_id"))
	if cmd is None:
		raise HTTPException(status_code=422, detail="Commande introuvable")

	commande_util.marquer(cmd, commande_util.ETAT_ANNULEE)
	commande_util.purger_commandes(character, now)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	relation = _relation_prix(character, lieu_doc)
	return _payload_commande(character, lieu_doc, relation, now, message="Commande annulée.")


# ── Payload de resynchronisation (CLAUDE.md §10) ────────────────────────────────

def _payload_commande(character: dict, lieu_doc: dict, relation, now: int,
					  purse=None, message: str = "") -> dict:
	"""Les blocs recalculés que le client ne doit JAMAIS reconstruire lui-même.

	Le rayon du lieu peut avoir bougé (matières achetées pour la commande) : `achetables` et
	`vendables` repartent donc avec, sans quoi le panneau du marchand resterait figé sur son
	dernier chargement — un symptôme difficile à relier à sa cause.

	⚠️ **Pas de `matieres` ici**, pour la même raison qu'au comptoir : la liste dépend de la
	PIÈCE (`fabrication_<famille>`), qu'une annulation ou un retrait ne connaissent pas.
	L'overlay la demande à son ouverture (`/api/commande/matieres`). La servir depuis ce
	payload-ci faisait lever `_matieres_vue` — donc **500 après l'écriture** : l'action
	passait en base, le client n'en voyait qu'une erreur et ne se redessinait jamais."""
	clos = _clos(character, lieu_doc)
	payload = {
		"commandes": _vue_commandes(character, now, lieu_doc.get("_id", "")),
		"clos": clos,
		"catalogue": [] if clos else _catalogue_vue(lieu_doc, relation, ids=_catalogue_ids(character, lieu_doc)),
		"inventaire_payload": _inventory_payload(character),
		"purse": purse if purse is not None else cuivre_to_purse(money_to_cuivre(character)),
		"now": now,
	}
	# Guichet de nuit : le rayon reste derrière les volets. Un artisan de légende n'en a pas.
	if not clos and not artisans_legende.bloc(lieu_doc):
		payload["achetables"] = resolve_stock_vente(lieu_doc, relation)
		payload["vendables"] = _marchand_vendables(character, lieu_doc, relation,
												   recrutement.porteurs_effectifs(character, get_doc))
	if message:
		payload["message"] = message
	return payload
