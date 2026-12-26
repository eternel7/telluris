# routers/auberge.py
# Endpoints de la taverne : la salle commune (tables + tableau d'information) et la nuit.
# Le moteur (utils/auberge.py) borne, périme et nettoie ; ici on gère l'interaction joueur,
# l'argent et la persistance. Pattern calqué sur routers/montures.py : prélude d'accès
# commun, `_payload` qui RECALCULE tout le bloc (Convention §10), doc principal AUTORITATIF
# sauvé en premier, `save_doc(...) is None ⇒ 409`.
#
# ⚠️ C'est le premier endroit du jeu où un joueur écrit pour d'AUTRES joueurs. Le texte est
# BORNÉ ici et ÉCHAPPÉ au rendu (Convention §9) ; le nom de l'auteur est dénormalisé dans le
# message parce qu'on n'a pas le droit de relire le `character:*` d'autrui.
#
# ⚠️ `GET /auberge/salle` est en `def` (lecture ⇒ threadpool, la boucle d'événements n'est
# pas bloquée — c'est la cible du sondage). Les endpoints d'ÉCRITURE restent `async def`,
# donc SÉRIALISÉS : la nuit écrit une soixantaine de docs lieu, et deux nuits en parallèle
# ouvriraient une fenêtre où deux joueurs approvisionnent le même étal.

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Body

from db.config import get_doc, save_doc, save_docs, delete_doc, find_docs
from models import character_stats
from utils.auth import get_current_user
from utils.characters import get_selected_character, cuivre_to_purse, money_to_cuivre
from utils.marche import debit_character, tick_atelier, appro_leaves_lieu, flux_cite, persister_flux
from utils import auberge
from utils import cadence
from utils import calendrier
from utils import recrutement
from utils import mercenaires
from utils import banc_test
from utils import montures
from utils import scriptorium
from utils import commande as commande_util
from utils import proprietes
from utils import colonisation
from utils import renom
from utils import echanges_cite
from utils import fiche as fiche_util
# ⚠️ Sens d'import : `routers/auberge` → `routers/user`, jamais l'inverse (précédent :
# `routers/recrutement`). `routers/user` importe `utils/auberge`, pas ce module.
from routers.user import _inventory_payload

auberge_router = APIRouter()


def _acces_auberge(current_user: dict) -> tuple[dict, dict]:
	"""(personnage, lieu) pour toute opération de taverne : personnage sélectionné (404),
	lieu qui EST une taverne (403). Miroir exact de `_acces_etable` — la seule garde est
	d'être physiquement dans l'auberge, y compris pour retirer une annonce."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	lieu_doc = get_doc(character.get("lieu", ""))
	if not lieu_doc or not auberge.lieu_est_taverne(lieu_doc):
		raise HTTPException(status_code=403, detail="Il n'y a pas de salle commune ici.")
	return character, lieu_doc


def _acces_nuit(current_user: dict) -> tuple[dict, dict, int]:
	"""(personnage, lieu, coût) pour « Passer la nuit ». Une taverne au prix de la chambre ;
	OU chez soi — propriété possédée ou chambre louée non expirée — GRATUITEMENT. Le flux de
	la nuit (soins, étals de la cité, commandes) est le même : on ne le duplique pas."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	lieu_doc = get_doc(character.get("lieu", ""))
	if lieu_doc and proprietes.est_propriete(lieu_doc):
		proprietes.traiter_expiration_location(lieu_doc)
		if not proprietes.peut_dormir(character, lieu_doc):
			raise HTTPException(status_code=403, detail="Vous ne pouvez pas dormir ici.")
		return character, lieu_doc, 0
	# Implantation (voie de colonisation) : repos au feu, ouvert à tout visiteur, gratuit ; la
	# nuit d'un associé dans une habitation l'est aussi (§ 10).
	if lieu_doc and colonisation.est_implantation(lieu_doc):
		return character, lieu_doc, 0
	if not lieu_doc or not auberge.lieu_est_taverne(lieu_doc):
		raise HTTPException(status_code=403, detail="Il n'y a pas de salle commune ici.")
	return character, lieu_doc, _cout_nuit(character, lieu_doc)


def _cout_nuit(character: dict, lieu_doc: dict) -> int:
	"""Prix de la nuit, le MÊME affiché et débité. La meilleure de deux remises, jamais leur somme :
	prix de faveur de l'auberge d'une implantation pour son fondateur et ses associés (§ 10), renom
	de cité (utils/renom.py)."""
	colonie = colonisation.remise_auberge(character, lieu_doc, get_doc) if lieu_doc.get("colonie") else 0.0
	remise = max(colonie, renom.remise(character, lieu_doc, get_doc, find_docs))
	return int(round(auberge.cout_nuit(lieu_doc, _facteur_fete(character, lieu_doc)) * (1 - remise)))


def _ecrivain(character: dict, body: dict) -> tuple[dict, list]:
	"""Qui tient la plume — `(ecrivain, membres)`. Sans `ecrivain_id`, le personnage
	sélectionné : comportement d'avant, aucune migration, aucun changement de client requis.

	⚠️ Le nom du champ est `ecrivain_id` et NON `compagnon_id` (Convention §1) : `_actionBody`
	injecte automatiquement le second avec le porteur ACTIF de la fiche, qui n'a aucune raison
	d'être celui à qui l'on tend la plume. Deux choix distincts, deux champs distincts.

	⚠️ La preuve d'appartenance est `auberge.ecrivains` (→ `expedition.membres`) et jamais
	`porteurs_effectifs` : une monture porte le papier, elle ne l'écrit pas. Un doc
	`aventurier:*` n'ayant pas de `user_id`, c'est la seule attestation du lien avec CE
	personnage — 403 sinon.

	⚠️ On renvoie AUSSI la liste des membres — ou `None` quand on n'a pas eu à la charger —,
	pour que l'appelant la repasse au payload plutôt que de la relire : relire rendrait un
	SECOND dict de l'écrivain qu'on vient de muter, donc un relevé de fournitures pris AVANT
	la dépense (et, si l'on sauvait, une écriture perdue sur le même `_rev`). ⚠️ `None` et
	surtout pas `[character]` : le payload doit continuer d'offrir TOUS les écrivains au
	choix, sinon écrire une fois ferait disparaître les compagnons du sélecteur."""
	ecrivain_id = (body or {}).get("ecrivain_id") or ""
	if not ecrivain_id or ecrivain_id == character.get("_id"):
		# Le principal : le dict est DÉJÀ en main, inutile de payer un `groupe_effectif` pour
		# le retrouver. Même précaution que `_cible_alliee`, qui teste le lanceur en premier.
		# Le payload chargera la liste lui-même — `expedition.membres` remet CE dict en tête,
		# jamais une relecture, donc la dépense qu'on vient de faire y est bien visible.
		return character, None
	membres = auberge.ecrivains(character, get_doc)
	membre = next((m for m in membres if m.get("_id") == ecrivain_id), None)
	if membre is None:
		raise HTTPException(status_code=403,
							detail="Ce compagnon n'écrit pas pour vous.")
	return membre, membres


def _facteur_fete(character: dict, lieu_doc: dict | None) -> float:
	"""Auberges pleines pendant une grande fête de la cité (utils/calendrier.py)."""
	return calendrier.facteur_auberge(lieu_doc, calendrier.events_du_monde(find_docs),
									  auberge.now_epoch(), get_doc, calendrier.events_forces(character))


def _message_view(m: dict, character_id: str) -> dict:
	"""Vue client d'un message. ⚠️ `texte` et `auteur_nom` partent BRUTS (bornés à
	l'écriture) : c'est `escapeHtml` qui les neutralise au rendu, échapper ici produirait un
	double échappement. `mien` évite au client de comparer des ids."""
	return {
		"id": m.get("_id", ""),
		"auteur_nom": m.get("auteur_nom", ""),
		# Portrait DÉNORMALISÉ à l'écriture : aucune lecture de `character:*` ici, ni pour
		# soi ni pour autrui. Clés absentes sur un message hérité ⇒ silhouette générique.
		"auteur_image": m.get("auteur_image", ""),
		"auteur_zoom": m.get("auteur_zoom"),
		"auteur_translate": m.get("auteur_translate"),
		"texte": m.get("texte", ""),
		"cree_at": int(m.get("cree_at", 0) or 0),
		"expire_at": m.get("expire_at"),
		"mien": m.get("auteur") == character_id,
	}


def _table_view(t: dict, messages: list, character_id: str) -> dict:
	"""Vue client d'une table. Les messages y sont INCLUS : la salle est publique en lecture,
	et les inclure évite une requête par table à chaque sondage.

	⚠️ On publie les NOMS des attablés, JAMAIS `participants` : un `_id` de personnage s'écrit
	`character:user:<email>_<uuid>`, l'exposer livrerait l'adresse e-mail de chaque joueur à
	toute la salle (même règle que `mien`, calculé serveur dans `_message_view`).

	⚠️ `occupants` RESTE publié à côté : il est le repli du client quand `noms` est plus court —
	une table déjà en base, où l'on s'est assis avant que le nom n'y soit dénormalisé."""
	miens = auberge.de_support(messages, auberge.SUPPORT_TABLE, t.get("_id"))
	return {
		"id": t.get("_id", ""),
		"numero": int(t.get("numero", 0) or 0),
		"occupants": len(t.get("participants") or []),
		"noms": auberge.noms_attables(t),
		"assis": character_id in (t.get("participants") or []),
		"messages": [_message_view(m, character_id) for m in miens],
	}


def _payload(character: dict, lieu_doc: dict, tables=None, messages=None,
			 membres=None) -> dict:
	"""TOUT le bloc « salle commune », recalculé (Convention §10) : sans lui, le panneau
	resterait figé sur l'état du dernier chargement.

	⚠️ `now` part avec le payload — le client dérive ses horodatages de l'horloge SERVEUR et
	jamais de la sienne, qui dérive (même précaution que les chronos de quêtes).

	⚠️ `membres` = les docs DÉJÀ chargés par la requête, à repasser quand l'appelant en a muté
	un : les relire rendrait un second dict du même document, donc un relevé de fournitures
	pris AVANT la dépense — le joueur verrait son papier encore là."""
	lieu_id = lieu_doc.get("_id", "")
	char_id = character.get("_id", "")
	if tables is None or messages is None:
		tables, messages = _salle(lieu_id)
	# ⚠️ Une table où ce personnage a DORMI ne lui est plus montrée du tout — c'est le sens
	# d'`anciens`. Elle existe toujours pour les convives restés attablés.
	visibles = [t for t in tables if not auberge.table_fermee_pour(t, char_id)]
	ecrivains = membres if membres is not None else auberge.ecrivains(character, get_doc)
	return {
		"now": auberge.now_epoch(),
		"tables": [_table_view(t, messages, char_id) for t in visibles],
		"tables_max": int(character_stats.AUBERGE_TABLES_MAX),
		# ⚠️ Le compte porte sur TOUTES les tables, y compris celles qu'on ne lui montre pas :
		# elles occupent la salle. Sinon le client offrirait d'en ouvrir une de plus et le
		# serveur refuserait, sans que le joueur comprenne pourquoi.
		"tables_total": len(tables),
		"ma_table": (auberge.table_du_personnage(tables, char_id) or {}).get("_id"),
		"tableau": [_message_view(m, char_id)
					for m in auberge.de_support(messages, auberge.SUPPORT_TABLEAU)],
		# Affiches des fêtes du pays (utils/calendrier.py) : DÉRIVÉES à chaque lecture, jamais
		# écrites en base, au-dessus des avis des joueurs ; ni auteur ni bouton pour les décrocher.
		"affiches": calendrier.affiches(calendrier.events_du_monde(find_docs), auberge.now_epoch(),
										lieu_doc, get_doc),
		"annonce_max": int(character_stats.AUBERGE_ANNONCE_LONGUEUR_MAX),
		"messages_max": int(character_stats.AUBERGE_TABLE_MESSAGES_MAX),
		# Qui peut prendre la plume — le principal puis ses compagnons, chacun avec SON
		# relevé de fournitures. ⚠️ Chacun écrit avec SA propre plume : on ne met pas les
		# fournitures en commun comme la hache de `bois.a_outil_coupe`, sinon le compagnon
		# signerait un avis payé par le sac du joueur.
		# ⚠️ Coût sur le chemin du SONDAGE : une lecture par compagnon (les `aventurier:*`
		# sont hors du cache de requête) toutes les 4 s. C'est le prix d'un bloc toujours
		# présent (Convention §10) ; les items relus, eux, tombent dans le cache.
		"ecrivains": [auberge.ecrivain_view(get_doc, m, character) for m in ecrivains],
		# Conservé à côté : le relevé du PRINCIPAL, tel qu'avant l'arrivée du choix d'écrivain.
		"fournitures": auberge.fournitures_presentes(get_doc, [character]),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		"cout_nuit": _cout_nuit(character, lieu_doc),
		# ⚠️ Le log part AVEC la salle, et pas seulement dans la réponse de la nuit : le
		# client doit l'avoir EN MAIN au moment du clic pour l'égrener PENDANT que le POST
		# est en vol. Le recevoir après coup ne couvrirait plus rien — or c'est justement
		# l'attente des dizaines d'étals qu'il est là pour habiller.
		"nuit_log": auberge.messages_nuit(lieu_doc, auberge.NUIT_LOG_LIGNES),
		# Secondes réelles avant la prochaine nuit permise (0 = permise) : bouton grisé côté client.
		"nuit_attente_s": auberge.nuit_attente_s(character, auberge.now_epoch()),
		# Compagnons-JOUEURS : offres libres de CE tableau (hors celles de mon compte, que je
		# ne peux pas engager) + l'état de la mienne.
		**_services_payload(character, lieu_id),
	}


def _offre_view(offre: dict) -> dict:
	"""Vue d'une offre de services : identité DÉNORMALISÉE (`mercenaires.identite_de`) +
	conditions saisies par son joueur. Même forme qu'une recrue (`id`, `exigences_effectives`),
	pour que le client en fasse la même carte de personnage."""
	return {
		"id": offre.get("_id"),
		**(offre.get("identite") or {}),
		"exigences_effectives": {**(offre.get("exigences") or {}), "mode": ""},
		"joueur": True,
	}


def _mon_offre_view(character: dict, lieu_id: str) -> dict | None:
	offre = get_doc(mercenaires.id_offre(character.get("_id", "")))
	if not offre or offre.get("statut") != "affiche":
		return None
	vue = {"exigences": offre.get("exigences") or {}, "ici": offre.get("lieu") == lieu_id,
		   "engage_par": None}
	clone = mercenaires.clone_courant(offre, get_doc)
	if clone:
		recruteur = get_doc(clone.get("embauche_par") or "") or {}
		vue["engage_par"] = auberge.nom_affichable(recruteur)
	return vue


def _services_payload(character: dict, lieu_id: str) -> dict:
	"""⚠️ Sur le chemin du SONDAGE : une lecture de recherche + une lecture par offre occupée
	(le clone courant) — l'identité, elle, est sur l'offre."""
	offres = find_docs({"type": mercenaires.TYPE_OFFRE, "lieu": lieu_id}) or []
	user_id = character.get("user_id")
	libres = [o for o in offres
			  if o.get("user_id") != user_id and mercenaires.offre_disponible(o, get_doc)]
	libres.sort(key=lambda o: o.get("maj_at", 0), reverse=True)
	return {
		"services": [_offre_view(o) for o in libres],
		"mon_offre": _mon_offre_view(character, lieu_id),
		"clauses_max": int(character_stats.MERCENAIRE_CLAUSES_MAX),
		"clause_longueur_max": int(character_stats.MERCENAIRE_CLAUSE_LONGUEUR_MAX),
		"part_butin_max": int(character_stats.RECRUTEMENT_PART_BUTIN_MAX),
	}


def _salle(lieu_id: str) -> tuple[list, list]:
	"""Tables + messages VIVANTS d'une auberge, les échus supprimés au passage.

	⚠️ Une écriture dans un chemin de lecture est assumée : c'est déjà ce que fait
	`tick_atelier` au rendu de `/play`. La péremption est PARESSEUSE — aucun tick de fond
	dans le jeu —, donc elle ne peut se faire qu'ici, au moment où quelqu'un regarde."""
	now = auberge.now_epoch()
	tables = auberge.tables_du_lieu(lieu_id, find_docs)
	messages = auberge.purger_messages_perimes(
		auberge.messages_du_lieu(lieu_id, find_docs), now, delete_doc)
	return _purger_tables_vides(tables, messages)


def _purger_tables_vides(tables: list, messages: list) -> tuple[list, list]:
	"""Supprime les tables où PLUS PERSONNE n'est assis — AVEC tout ce qu'elles portent
	encore. Rend `(tables_restantes, messages_restants)`.

	⚠️ Des propos flottant dans une salle déserte n'ont aucun sens : une table se vide, elle
	disparaît, et sa conversation avec elle. C'est aussi ce qui empêche `anciens` de grossir
	sans borne — la mémoire de la soirée part avec la table."""
	restantes, efface = [], set()
	for t in tables or []:
		if not auberge.table_vide(t):
			restantes.append(t)
			continue
		for m in auberge.de_support(messages, auberge.SUPPORT_TABLE, t.get("_id")):
			delete_doc(m)
			efface.add(m.get("_id"))
		delete_doc(t)
	return restantes, [m for m in messages or [] if m.get("_id") not in efface]


@auberge_router.get("/auberge/salle")
def salle(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Cible du SONDAGE (~4 s tant que le panneau est ouvert). En `def` : lecture pure côté
	jeu, donc threadpool. Deux `find_docs` indexés par `(type, lieu)`.

	⚠️ Une écriture PARESSEUSE s'y greffe — comme la purge des messages échus de `_salle` :
	le personnage courant y (re)pose son nom sur les tables où il est assis. Sans elle, un
	convive attablé AVANT que le champ `noms` n'existe ne serait jamais rattrapé et sa table
	resterait à moitié muette. Best-effort et **une seule fois** : `rafraichir_mon_nom` ne rend
	que ce qui a vraiment changé, donc les sondages suivants n'écrivent plus rien."""
	character, lieu_doc = _acces_auberge(current_user)
	tables, messages = _salle(lieu_doc.get("_id", ""))
	for table in auberge.rafraichir_mon_nom(tables, character):
		save_doc(table)      # annexe : un conflit se rejouera au sondage suivant
	return _payload(character, lieu_doc, tables, messages)


@auberge_router.post("/auberge/table")
async def prendre_table(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""S'asseoir à une table existante (`table_id`) ou en ouvrir une neuve. Un personnage
	n'occupe QU'UNE table à la fois — il quitte donc la précédente, ⚠️ **en y laissant
	mourir ses messages** : une conversation appartient à ceux qui sont attablés."""
	character, lieu_doc = _acces_auberge(current_user)
	lieu_id = lieu_doc.get("_id", "")
	tables, messages = _salle(lieu_id)

	table_id = body.get("table_id") or ""
	if table_id:
		table = next((t for t in tables if t.get("_id") == table_id), None)
		if table is None:
			raise HTTPException(status_code=404, detail="Cette table n'existe plus.")
	else:
		# ⚠️ Le plafond porte sur TOUTES les tables de la salle, y compris celles qu'on ne
		# montre plus à ce personnage : elles occupent la place tout de même.
		table = auberge.nouvelle_table(lieu_id, tables)
		if table is None:
			raise HTTPException(
				status_code=409,
				detail="Toutes les tables sont prises ; asseyez-vous à l'une d'elles.")
		tables.append(table)

	# ⚠️ `sauf` : se rasseoir à SA propre table ne doit pas effacer ce qu'on vient d'y dire.
	modifiees, a_supprimer = auberge.quitter_tables(character, tables, messages,
													sauf=table.get("_id"))
	ok, raison = auberge.asseoir(table, character)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)

	# La table porte l'état visible de ce geste : elle est autoritative. Le personnage suit
	# (il porte le marqueur `taverne_table`, sans lequel sortir de l'auberge ne le relèverait
	# plus) — 409 aussi, sinon le marqueur mentirait dès le prochain déplacement.
	if save_doc(table) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	for m in a_supprimer:
		delete_doc(m)
	efface = {m.get("_id") for m in a_supprimer}
	messages = [m for m in messages if m.get("_id") not in efface]
	for autre in modifiees:
		save_doc(autre)          # best-effort : il vient d'en être levé
	tables, messages = _purger_tables_vides(tables, messages)
	return _payload(character, lieu_doc, tables, messages)


@auberge_router.post("/auberge/message")
async def poster_message(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Parler à sa table. Le plafond s'applique APRÈS l'ajout : le plus ancien saute."""
	character, lieu_doc = _acces_auberge(current_user)
	lieu_id = lieu_doc.get("_id", "")
	char_id = character.get("_id", "")
	tables, messages = _salle(lieu_id)

	table = auberge.table_du_personnage(tables, char_id)
	if table is None:
		raise HTTPException(status_code=409, detail="Prenez d'abord une table.")

	# Une ligne de conversation : les blancs sont écrasés, pas de multi-ligne ici. Borné à la
	# longueur d'une annonce faute d'avoir besoin d'un second réglage pour si peu.
	texte = auberge.nettoyer_ligne(body.get("texte"), int(character_stats.AUBERGE_ANNONCE_LONGUEUR_MAX))
	if not texte:
		raise HTTPException(status_code=422, detail="Un message vide ne se dit pas.")
	if cadence.message_trop_rapide(char_id):
		raise HTTPException(status_code=429, detail="Reprenez votre souffle avant de poursuivre.")

	doc = auberge.nouveau_message(lieu_id, character, texte,
								  support=auberge.SUPPORT_TABLE, table_id=table.get("_id"))
	if save_doc(doc) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	messages.append(doc)

	# Plafond : les plus ANCIENS de CETTE table sautent (les messages sont triés par cree_at).
	de_la_table = auberge.de_support(messages, auberge.SUPPORT_TABLE, table.get("_id"))
	for vieux in auberge.messages_en_trop(de_la_table):
		delete_doc(vieux)
		messages = [m for m in messages if m.get("_id") != vieux.get("_id")]

	table["activite_at"] = auberge.now_epoch()
	save_doc(table)             # annexe : la table survit très bien à un horodatage périmé
	return _payload(character, lieu_doc, tables, messages)


@auberge_router.post("/auberge/annonce")
async def poser_annonce(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Épingler une annonce au tableau d'information. Exige papier, encre ET plume d'oie, et
	DÉPENSE le papier et l'encre — la plume est un `outil`, elle sert et ressert. Écrire
	coûte donc à chaque fois, et le scriptorium y gagne un débouché.

	⚠️ Le joueur n'est pas seul à savoir écrire : un COMPAGNON qui a ses propres fournitures
	prend la plume à sa place (`ecrivain_id`), et l'avis porte alors SA signature — nom et
	portrait, dénormalisés par `nouveau_message` comme pour n'importe quel message.

	⚠️ Chacun écrit avec SON sac : on ne met pas les fournitures en commun (contrairement à
	la hache de `bois.a_outil_coupe`). Contrôle ET dépense portent sur le seul écrivain —
	un contrôle plus large que la dépense ferait accepter l'annonce sans rien retirer, et
	écrire redeviendrait gratuit en silence."""
	character, lieu_doc = _acces_auberge(current_user)
	ecrivain, membres = _ecrivain(character, body)
	soi = ecrivain is character

	manquantes = auberge.fournitures_manquantes(get_doc, [ecrivain])
	if manquantes:
		libelles = {"papier": "du papier", "encre": "de l'encre",
					"plume_a_ecrire": "une plume à écrire"}
		sujet = ("Il vous manque " if soi
				 else f"Il manque à {auberge.nom_affichable(ecrivain)} ")
		raise HTTPException(
			status_code=422,
			detail=sujet + ", ".join(libelles.get(m, m) for m in manquantes) + ".")

	texte = auberge.nettoyer_texte(body.get("texte"),
								   int(character_stats.AUBERGE_ANNONCE_LONGUEUR_MAX))
	if not texte:
		raise HTTPException(status_code=422, detail="Une annonce vide ne s'affiche pas.")

	# ⚠️ MÊME SÉQUENCE que `consommer` / `lancer_sort` : on retire en MÉMOIRE, on sauve
	# l'objet produit, puis le personnage. Un échec du premier save laisse donc le sac
	# intact en base — le joueur ne perd jamais ses fournitures sans avoir son avis.
	retire, _ = auberge.retirer_fournitures(get_doc, ecrivain)
	if not retire:
		# Le contrôle vient de passer : on ne tombe ici qu'en cas de course entre deux
		# écritures. Mieux vaut un refus qu'une annonce gratuite.
		raise HTTPException(status_code=409,
							detail="Les fournitures viennent de manquer.")

	doc = auberge.nouveau_message(lieu_doc.get("_id", ""), ecrivain, texte,
								  support=auberge.SUPPORT_TABLEAU)
	if save_doc(doc) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	# ⚠️ Seul l'ÉCRIVAIN est muté et sauvé — le principal ne l'est pas quand un compagnon
	# écrit, et le sauver pour rien bousculerait son `_rev` sans aucune raison. Quand
	# l'écrivain EST le principal, c'est mot pour mot la séquence d'avant.
	if save_doc(ecrivain) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	payload = _payload(character, lieu_doc, membres=membres)
	payload["consomme"] = list(auberge.FOURNITURES_CONSOMMEES)
	payload["ecrivain"] = auberge.nom_affichable(ecrivain)
	payload["ecrivain_compagnon"] = not soi
	# ⚠️ Le SAC vient de changer (Convention §10) : sans ce bloc, la fiche resterait figée sur
	# l'inventaire du dernier chargement de /play et le joueur y verrait encore son papier.
	# ⚠️ Publié SEULEMENT quand c'est le principal qui a écrit : `_applyInventoryPayload`
	# écrase les globales de la fiche sans savoir à qui elles appartiennent — y verser le sac
	# d'un compagnon les mélangerait durablement (Convention §1). Le sac du principal, lui,
	# n'a pas bougé ; c'est le bloc `ecrivains` du payload qui resynchronise le panneau.
	if soi:
		payload["inventaire_payload"] = _inventory_payload(character)
	return payload


@auberge_router.post("/auberge/annonce/retirer")
async def retirer_annonce(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Décrocher une annonce. ⚠️ AUCUN contrôle de propriété — n'importe qui dans l'auberge
	peut retirer n'importe quel avis, c'est le geste physique d'un tableau de village. La
	seule garde est d'être dans CETTE auberge : on ne décloue pas à distance (le message doit
	appartenir à ce lieu ET au tableau, sinon un id forgé effacerait une conversation)."""
	character, lieu_doc = _acces_auberge(current_user)
	message_id = body.get("message_id") or ""
	doc = get_doc(message_id) if message_id else None
	if (not doc or doc.get("type") != auberge.TYPE_MESSAGE
			or doc.get("lieu") != lieu_doc.get("_id")
			or doc.get("support") != auberge.SUPPORT_TABLEAU):
		raise HTTPException(status_code=404, detail="Cette annonce n'est plus affichée.")
	if delete_doc(doc) is None:
		raise HTTPException(status_code=409, detail="Conflit de suppression — réessayez.")
	return _payload(character, lieu_doc)


@auberge_router.post("/auberge/services")
async def proposer_services(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Inscrire SON personnage au tableau (ou mettre à jour ses conditions) : part de butin
	et clauses saisies par le joueur, bornées (`mercenaires.nettoyer_exigences`). Gratuit.
	⚠️ Seul le PRINCIPAL s'inscrit (`get_selected_character`) ; et on ne change pas les
	termes d'un contrat en cours (409)."""
	character, lieu_doc = _acces_auberge(current_user)
	if banc_test.est_test(character):
		raise HTTPException(status_code=403, detail=banc_test.REFUS_MONDE_PARTAGE)
	ancienne = get_doc(mercenaires.id_offre(character["_id"]))
	if ancienne and mercenaires.clone_courant(ancienne, get_doc):
		raise HTTPException(status_code=409,
							detail="Vous êtes engagé : vos conditions ne changent pas en cours de contrat.")
	exigences = mercenaires.nettoyer_exigences(body)
	offre = mercenaires.nouvelle_offre(character, lieu_doc, exigences, ancienne)
	if save_doc(offre) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return _payload(character, lieu_doc)


@auberge_router.post("/auberge/services/retirer")
async def retirer_services(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Retirer ses services. L'offre est GARDÉE (statut `retire`) : elle tient l'historique des
	clones dont l'XP reste à encaisser. Un clone en service quitte le groupe de son recruteur
	au prochain passage de celui-ci (`recrutement.departs_volontaires`), sac au sol."""
	character, lieu_doc = _acces_auberge(current_user)
	offre = get_doc(mercenaires.id_offre(character["_id"]))
	if not offre or offre.get("statut") != "affiche":
		raise HTTPException(status_code=404, detail="Vous ne proposez pas vos services.")
	offre["statut"] = "retire"
	if save_doc(offre) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return _payload(character, lieu_doc)


@auberge_router.post("/auberge/services/engager")
async def engager_services(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Engager le personnage d'un autre joueur : un CLONE neuf (sac vide) rejoint le groupe.
	Le client n'appelle qu'après acceptation des conditions (dialogue d'embauche).

	⚠️ Ordre d'écriture : l'OFFRE d'abord, autoritative — deux recruteurs qui se croisent
	butent sur son `_rev` (409), il n'y en a jamais deux. Puis le personnage, puis le clone."""
	character, lieu_doc = _acces_auberge(current_user)
	# Banc de quête : l'XP et la part des victoires forcées remonteraient au vrai joueur.
	if banc_test.est_test(character):
		raise HTTPException(status_code=403, detail=banc_test.REFUS_MONDE_PARTAGE)
	offre_id = str(body.get("offre_id") or "")
	offre = get_doc(offre_id) if offre_id.startswith(mercenaires.PREFIXE_OFFRE) else None
	if offre and offre.get("lieu") != lieu_doc.get("_id"):
		offre = None   # on n'engage qu'au tableau où l'offre est clouée
	ok, raison, code = mercenaires.peut_engager(character, offre, get_doc)
	if not ok:
		raise HTTPException(status_code=code, detail=raison)
	original = get_doc(offre.get("character_id") or "")
	if not original:
		raise HTTPException(status_code=404, detail="Ce personnage n'existe plus.")

	clone = mercenaires.creer_clone(original, offre)
	ok, raison = recrutement.embaucher(character, clone, get_doc)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	offre["clone_id"] = clone["_id"]
	offre["clones"] = list(offre.get("clones") or []) + [clone["_id"]]
	if save_doc(offre) is None:
		raise HTTPException(status_code=409, detail="Quelqu'un vient de l'engager avant vous.")
	# Personnage AVANT le clone : un clone non sauvé laisse un id mort dans le groupe (ignoré
	# par `groupe_effectif`) et une offre de nouveau libre — jamais l'inverse, un clone
	# `embauche` qu'aucun groupe ne contient, qui bloquerait l'offre pour toujours.
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	if save_doc(clone) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	payload = _payload(character, lieu_doc)
	payload["engage"] = {"nom": f"{clone.get('prenom', '')} {clone.get('nom', '')}".strip()}
	payload["groupe_visible"] = True
	return payload


@auberge_router.post("/auberge/nuit")
async def passer_la_nuit(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Passer la nuit : PV/PM au maximum pour toute l'expédition, étals de la cité
	réapprovisionnés, tableau de recrues renouvelé, et fin de soirée du personnage.

	⚠️ `async def` DÉLIBÉRÉMENT : cet endpoint écrit une soixantaine de docs lieu, et du
	parallélisme réel ouvrirait une fenêtre où deux joueurs approvisionnent le même étal.
	⚠️ Aucune horloge n'avance (calendrier calculé, le même pour tous) : une nuit par jour de
	Telluris et par personnage, et le monde partagé (étals, recrues) ne tourne qu'à la
	première nuit du jour dans la cité (`auberge.monde_a_tourner`)."""
	character, lieu_doc, cout = _acces_nuit(current_user)
	now = auberge.now_epoch()
	# 0. Une nuit par jour de Telluris (`calendrier.jour_absolu`) : le calendrier est le même pour
	#    tous, une nuit ne l'avance pas — elle ne peut donc pas se répéter dans le même jour.
	if not auberge.nuit_permise(character, now):
		raise HTTPException(status_code=409, detail="Vous avez déjà dormi aujourd'hui : "
							"une nouvelle nuit sera possible après minuit de Telluris.")

	# 1. Le débit passe APRÈS toutes les gardes : on ne prend l'argent que si la nuit a lieu.
	if cout and debit_character(character, cout) is None:
		raise HTTPException(status_code=409, detail="Vous n'avez pas de quoi payer la chambre.")

	compagnons = recrutement.groupe_effectif(character, get_doc)
	betes = montures.montures_effectives(character, get_doc)

	# 1 bis. Chez soi (propriétaire) : les aménagements agissent sur les DORMEURS (personnage,
	#    hébergés, puis compagnons tant qu'il reste une place) et les montures présentes —
	#    malus dissipés, effets à durée posés (REMPLACÉS d'une nuit à l'autre, jamais empilés).
	#    AVANT le repos : un buff de Résistance relève le max que `reposer` va remplir.
	chez_soi = (proprietes.est_propriete(lieu_doc)
				and proprietes.role_de(character, lieu_doc) == proprietes.PROPRIETAIRE)
	cat_prop, employes, annexes, reveil = None, [], [], {}
	if chez_soi:
		cat_prop = proprietes.catalogue(get_doc)
		employes = proprietes.employes_effectifs(lieu_doc, get_doc)
		heberges = proprietes.heberges_effectifs(character, lieu_doc, get_doc)
		logees = proprietes.montures_logees(character, lieu_doc, get_doc)
		annexes = heberges + logees                # ne font pas la nuit, mais en profitent
		dormeurs = proprietes.dormeurs(character, lieu_doc, cat_prop, compagnons, heberges)
		reveil = proprietes.appliquer_reveil(lieu_doc, cat_prop, employes, dormeurs, betes + logees,
												 get_doc_fn=get_doc)

	# 2. Repos — le principal, puis chaque compagnon et chaque monture. Les trois docs sont
	#    des miroirs, `reposer` s'y applique telle quelle.
	vitals = auberge.reposer(character)
	# Vitaux de chaque porteur, renvoyés pour ses cartes : la fin de nuit ne recharge plus la page.
	vitals_porteurs = {porteur["_id"]: auberge.reposer(porteur) for porteur in compagnons + betes}

	# 3. Les étals de la CITÉ. Même garde qu'à la visite (`main.py`) : on ne tick que ce qui
	#    a du stock ou un approvisionnement configuré, sinon un lieu sans commerce ne
	#    pourrait de toute façon rien produire.
	# ⚠️ Une implantation pend au PAYS : ses étals sont ceux qu'elle porte elle-même (elle EST
	# leur cité) — jamais toutes les villes du pays.
	parent_id = (lieu_doc["_id"] if colonisation.est_implantation(lieu_doc)
				 else lieu_doc.get("lieu_parent") or character.get("cite") or "")
	passes = int(character_stats.AUBERGE_NUIT_PASSES_ATELIER)
	magasins = 0
	voisins = (find_docs({"type": "lieu", "lieu_parent": parent_id}) or []) if parent_id else []
	# Flux de la cité ouvert UNE fois pour toutes les boutiques : ce que les PNJ prennent chez
	# l'une revient en matière chez celles dont une recette en a l'usage. Le doc de la ville est
	# lu une fois et sauvé au plus une fois — un `find_docs` de voisins par écoulement aurait
	# coûté ~60 × N requêtes sur cet endpoint, déjà le plus lourd du jeu.
	# ⚠️ Le monde PARTAGÉ (étals, recrues) ne tourne qu'à la PREMIÈRE nuit d'un jour de Telluris
	# dans cette cité : sinon chaque dormeur ferait tourner l'économie de tous. L'état est
	# RÉCLAMÉ avant le travail : un échec d'écriture (un autre dormeur l'a pris) ⇒ on s'abstient.
	monde_tourne = False
	if parent_id:
		etat_id = auberge.etat_nuit_cite_id(parent_id)
		etat = get_doc(etat_id)
		if auberge.monde_a_tourner(etat, now):
			monde_tourne = save_doc(auberge.noter_monde(etat, parent_id, now)) is not None
	flux = flux_cite(get_doc(parent_id) if parent_id else None) if monde_tourne else None
	# Les étals qui ont bougé partent en UNE écriture groupée (`save_docs`) : un `save_doc` par
	# boutique faisait l'essentiel des ~15 s de la nuit. Best-effort, comme avant.
	a_sauver = []
	for boutique in (voisins if monde_tourne else []):
		if not (boutique.get("stock_matieres") or boutique.get("stock_vente")
				or appro_leaves_lieu(boutique) or montures.lieu_vend_montures(boutique)):
			continue
		# `lieu_recettes` est mémoïsé par process : les dizaines d'appels touchent le mémo.
		# Un scriptorium y ajoute son petit lot de recettes virtuelles (sort/recette/carte),
		# ⚠️ RE-TIRÉ à chaque passe : chaque livre ne cuit qu'une fois par passe
		# (`max_par_passe`), un tirage unique rendrait `passes` copies du même sujet. Coût nul
		# pour un magasin ordinaire (`recettes_effectives` = `recettes_lieu` mémoïsé).
		change = False
		for _ in range(passes):
			recettes = scriptorium.recettes_effectives(boutique, find_docs, get_doc, save_doc)
			change = tick_atelier(boutique, recettes, flux) or change
		if change:
			a_sauver.append(boutique)
	magasins = sum(save_docs(a_sauver))
	persister_flux(flux, save_doc)

	# 3 bis. Chez soi : le temps écoulé est rattrapé, PLUS les passes de la nuit, comme les étals
	#    de la cité (`utils/echanges_cite`) : production sur le flux du BIEN, échanges avec les
	#    boutiques de la cité (les `voisins` déjà tickés ci-dessus, sans second `find_docs`),
	#    récoltes. Le tableau d'embauche se renouvelle. Le bien est sauvé une fois, en dernier.
	ateliers = 0
	if chez_soi:
		bilan = echanges_cite.rattraper(lieu_doc, cat_prop, get_doc, lambda _q: voisins,
										passes_extra=passes, employes=employes)
		ateliers = sum(1 for e in employes if proprietes.est_atelier(e))
		proprietes.rafraichir_candidats(lieu_doc, cat_prop, employes, get_doc,
										recrutement.portraits_disponibles(), force=True,
										portraits_personnel=proprietes.portraits_personnel_disponibles())
		bilan["a_sauver"] = [d for d in bilan["a_sauver"] if d is not lieu_doc] + [lieu_doc]
		echanges_cite.persister(bilan, save_doc)

	# 4. Les recrues. ⚠️ On PÉRIME au lieu de supprimer : c'est ce qui fait traverser
	#    `retirer_du_tableau`, le chokepoint qui sait qu'un ANCIEN COMPAGNON repasse `parti`
	#    au lieu d'être détruit — son doc porte l'affinité mémorisée, le supprimer romprait
	#    le lien. Les tableaux de QUÊTES ne tournent pas ici : ils gardent leur péremption.
	recrues = 0
	for voisin in (voisins if monde_tourne else []):
		if not recrutement.lieu_recrute(voisin):
			continue
		perimees = recrutement.recrues_du_giver(voisin.get("_id", ""))
		for av in perimees:
			av["expire_at"] = auberge.now_epoch() - 1
		save_docs(perimees)      # une écriture groupée, AVANT de remplir le tableau
		recrues += len(recrutement.remplir_tableau_recrues(voisin, character))

	# 4 bis. Les commandes EN FABRICATION sont prêtes au réveil. Elles vivent sur le doc
	#    personnage : persistées par le même `save_doc` que la bourse et les PV.
	commandes = commande_util.achever_pendant_la_nuit(character)

	# 5. Fin de soirée : ses messages de table s'effacent, ses tables se ferment POUR LUI.
	tables, messages = _salle(lieu_doc.get("_id", ""))
	modifiees, a_supprimer = auberge.fermer_soiree(character, tables, messages)

	# 6. Le personnage est AUTORITATIF (il porte la bourse et les PV) ; tout le reste est
	#    annexe, best-effort — au pire une table garde un dormeur une minute de plus.
	auberge.noter_nuit(character, now)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	for porteur in compagnons + betes:
		save_doc(porteur)
	for doc in annexes:
		if doc.get("_id") in reveil:
			save_doc(doc)
	for m in a_supprimer:
		delete_doc(m)
	efface = {x.get("_id") for x in a_supprimer}
	messages = [m for m in messages if m.get("_id") not in efface]

	# Les tables qu'il vient de quitter sont persistées, puis celles que plus personne
	# n'occupe s'effacent avec ce qu'elles portent. ⚠️ La purge passe sur `messages` DÉJÀ
	# amputé des siens, sinon une table qu'il était seul à occuper survivrait à vide.
	for t in modifiees:
		save_doc(t)
	tables, messages = _purger_tables_vides(tables, messages)

	payload = _payload(character, lieu_doc, tables, messages)
	chez_soi = proprietes.est_propriete(lieu_doc)
	payload.update({
		# Chez soi ⇔ propriété : `_acces_nuit` n'y laisse entrer que qui peut y dormir.
		"log": auberge.messages_nuit(colonisation.lieu_de_nuit(lieu_doc, get_doc), auberge.NUIT_LOG_LIGNES, chez_soi=chez_soi),
		# Récit de la PROCHAINE nuit, tiré à neuf : le client le garde pour l'égrener au prochain
		# clic (sinon il rejouait le log figé de `/play`). Remplace celui de `_payload`, qui
		# ignore le « chez soi ».
		"nuit_log": auberge.messages_nuit(colonisation.lieu_de_nuit(lieu_doc, get_doc), auberge.NUIT_LOG_LIGNES, chez_soi=chez_soi),
		"vitals": vitals,
		"vitals_porteurs": vitals_porteurs,
		"cout": cout,
		"magasins": magasins,
		"ateliers": ateliers,
		"recrues": recrues,
		"commandes": commandes,
		"compagnons": len(compagnons),
		"montures": len(betes),
		# Effets du réveil chez soi, par bénéficiaire (bilan affiché au matin).
		"reveil": [{"id": d["_id"], "nom": auberge.nom_affichable(d) if not montures.est_monture(d)
					else (d.get("nom") or d.get("prenom") or "Monture"), "effets": reveil[d["_id"]]}
				   for d in [character] + compagnons + betes + annexes if d.get("_id") in reveil],
	})
	if reveil:
		# Convention §10 : effets actifs, caracts et apprentissage de chaque fiche touchée —
		# `_appliquerFiche` ne l'applique qu'à la fiche de SON `id`.
		payload["fiches"] = [fiche_util.fiche_resync(d, get_doc, find_docs)
							 for d in [character] + compagnons if d.get("_id") in reveil]
	return payload
