# routers/recrutement.py
# Endpoints du tableau de recrutement d'un lieu recruteur (tag "recrutement" ou guilde
# d'aventuriers). Le moteur (utils/recrutement.py) génère/complète les recrues ; ici on
# gère l'interaction joueur : consulter le tableau (carte d'aventurier de la cité
# requise), embaucher (gratuit — c'est l'ACCEPTATION des clauses de conduite), refuser
# ces clauses (la recrue quitte le tableau), congédier (autorisé partout, miroir de
# l'abandon de quête). Pattern calqué sur routers/quetes.py : muter → save_doc is None ⇒ 409.

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Body

from db.config import get_doc, save_doc, find_docs
from utils.auth import get_current_user
from utils.characters import (
	get_selected_character, cuivre_to_purse, money_to_cuivre,
	carried_weight, charge_max_of, resolve_item_ref, item_ref_weight,
)
# ⚠️ `debit_character` vit dans utils/marche.py (et non dans utils/characters.py, où sont
# `credit_character` et la bourse) : c'est le seul débit du jeu, il refuse en rendant None.
from utils.marche import debit_character
from utils import recrutement
from utils import expedition
from utils import mercenaires
from utils import montures
from utils import renom
from utils import escorte
from utils import fiche as fiche_util
from utils import contenants
from utils import formation as formation_util
from utils.characters import item_ref_id
import time
# Une monture est un porteur du groupe : le panneau 👥 la rend avec la même carte que les
# compagnons. On réutilise sa vue plutôt que de la recopier — même précédent que
# `_inventory_payload` importé de routers/user.py juste en dessous.
from routers.montures import _monture_view
# Le sac d'un compagnon se sert exactement comme celui du joueur (mêmes refs, mêmes docs
# résolus) : on réutilise le payload d'inventaire de routers/user.py plutôt que de le
# recopier — précédent : routers/combat.py importe déjà `_take_ref` du même module.
from routers.user import _inventory_payload, _fiche_payload
from models.character_stats import compute_character_level
from models import character_stats

recrutement_router = APIRouter()


def _lieu_recruteur(character: dict) -> dict:
	"""Doc du lieu courant s'il recrute ; 403 sinon (miroir de _guild_lieu)."""
	lieu_doc = get_doc(character.get("lieu", ""))
	if not lieu_doc or not recrutement.lieu_recrute(lieu_doc):
		raise HTTPException(status_code=403, detail="Aucun tableau de recrutement ici.")
	return lieu_doc


def _acces_tableau(current_user: dict) -> tuple[dict, dict]:
	"""(personnage, lieu) pour toute opération sur le tableau : personnage sélectionné (404),
	lieu recruteur (403), carte d'aventurier de la cité (403). Prélude commun au board, à
	l'embauche et au refus."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	lieu_doc = _lieu_recruteur(character)
	ok, raison = recrutement.acces_autorise(character, lieu_doc)
	if not ok:
		raise HTTPException(status_code=403, detail=raison)
	return character, lieu_doc


def _remise(character: dict, lieu_doc: dict) -> float:
	"""Remise du renom de cité sur un contrat de mission — affichée ET débitée."""
	return renom.remise(character, lieu_doc, get_doc, find_docs) if recrutement.lieu_de_guilde(lieu_doc) else 0.0


def _recrue_du_tableau(lieu_doc: dict, body: dict) -> dict:
	"""Doc de la recrue visée par le corps de requête, vérifié comme proposée PAR CE LIEU.
	Le statut (`offert` ?) est laissé aux gardes métier, qui remontent en 409."""
	av_id = body.get("aventurier_id")
	av = get_doc(av_id) if av_id else None
	if not av or av.get("type") != "aventurier":
		raise HTTPException(status_code=404, detail="Recrue introuvable")
	if av.get("giver") != lieu_doc.get("_id"):
		raise HTTPException(status_code=403, detail="Cette recrue n'est pas proposée ici.")
	return av


def _nom_de(av: dict) -> str:
	return f"{av.get('prenom', '')} {av.get('nom', '')}".strip()


def _recrue_view(character: dict, av: dict, lieu_doc: dict | None = None, remise: float = 0.0) -> dict:
	"""Vue d'une recrue pour le client : identité + conditions EFFECTIVES (affinité
	déduite) + mémoire du lien (`affinite` brute — None si jamais rencontrée).

	Source unique des recrues ET du groupe (`_groupe_view` n'y ajoute que les vitaux) : le
	client en fait des CARTES de personnage (part-character-card.html), d'où le niveau de
	vocation et le cadrage du portrait — sans eux, la carte ne saurait ni afficher la ligne
	d'identité complète ni recadrer l'image comme son porteur l'a réglée."""
	affinite_brute = (character.get("affinites", {}) or {}).get(av["_id"])
	vue = {
		"id": av["_id"],
		"prenom": av.get("prenom", ""),
		"nom": av.get("nom", ""),
		"race": av.get("race", ""),
		"voc": av.get("voc", ""),
		"voc_niveau": (av.get("vocations_niveaux") or {}).get(av.get("voc", ""), 0),
		"sex": av.get("sex", ""),
		# ⚠️ Pas de `rang` : il n'appartient qu'au principal (cf. recrutement.RANGS). La carte
		# de personnage n'affiche donc la mention « Rang » que pour lui.
		"niveau": compute_character_level(av.get("xp_total", 0)),
		"specialite": av.get("specialite", ""),
		"image": av.get("image", ""),
		"portrait_zoom": av.get("portrait_zoom"),
		"portrait_translate": av.get("portrait_translate"),
		"exigences_effectives": recrutement.conditions_effectives(
			av, recrutement.affinite_de(character, av["_id"])),
		"affinite": affinite_brute,
		"permanent": bool(av.get("permanent")),
		# Compagnon-JOUEUR (personnage d'un autre joueur) : badge, ni engagement durable ni
		# équipement modifiable côté client.
		"joueur": mercenaires.est_clone(av),
		# Points d'attribut non dépensés : le client en dérive la pastille verte du bouton
		# 👥 Groupe (`_majPointsCompagnons`). Servi ici parce que ce payload est la SEULE vue
		# qui liste tous les compagnons à la fois — la fiche d'un compagnon ne dit rien des autres.
		"attribute_points": av.get("attribute_points", 0),
		"deja_connu": av["_id"] in (character.get("compagnons_connus", {}) or {}),
		# Vitaux : la carte les affiche (barres + ligne PV/PM) pour un compagnon comme pour une
		# recrue — son doc est la source, ses max se recalculent comme ceux du joueur.
		**recrutement.vitaux_de(av),
	}
	# Termes d'un contrat d'UNE MISSION, offerts SEULEMENT dans une maison de guilde : c'est
	# là qu'il se signe. Le client en fait le second accord du dialogue d'embauche ; son
	# absence est ce qui le réduit au seul accord ordinaire. ⚠️ Le mode d'un contrat DÉJÀ
	# signé, lui, voyage dans `exigences_effectives.mode` — source unique, propagée par
	# `conditions_effectives` aux quatre vues qui l'appellent.
	if lieu_doc is not None and recrutement.lieu_de_guilde(lieu_doc):
		vue["mission"] = recrutement.offre_mission(av, remise)
	return vue


def _protege_view(p: dict) -> dict:
	"""Vue d'une personne sous protection. Mêmes clés que `_recrue_view` là où le client les
	partage (`id`/`prenom`/`nom`/`race`/`image`/vitaux) : c'est la même carte de personnage.
	`est_protege` permet au client de la ranger sous son propre sous-titre 🛡️ et de ne lui
	offrir AUCUNE action — on ne congédie pas quelqu'un qu'on a promis de ramener.

	`image_base` : /pnj d'abord, /characters en dernier ressort (`escorte.image_protege`) — le
	portrait d'une personne nommée dans le service d'un PNJ reste rangé avec les PNJ.

	⚠️ Carte NON éditable et NON cliquable : une escortée est hors de `groupe_effectif`,
	donc `_acteur` refuserait (403) d'enregistrer son cadrage de portrait, et elle n'a pas de
	fiche (ni équipement, ni sorts, ni XP). Elle n'apparaît pas non plus dans la section 🎒 :
	`porteurs_effectifs` ne la contient pas — on ne lui transfère rien."""
	return {
		"id": p["_id"],
		"prenom": p.get("prenom", ""),
		"nom": p.get("nom", ""),
		"race": p.get("race", ""),
		"sex": p.get("sex", ""),
		"image": p.get("image", ""),
		"image_base": escorte.image_protege(p.get("image", ""))[0],
		"description": p.get("description", ""),
		"est_protege": True,
		# Elle frappe l'ennemi au contact en combat (`combat._run_defenseur_turn`) : la carte le dit.
		"se_defend": bool(p.get("se_defend")),
		**escorte.vitaux_de(p),
	}


def _groupe_view(character: dict) -> list:
	"""Le groupe actif (même vue que les recrues : `_recrue_view` porte déjà les vitaux)."""
	return [_recrue_view(character, av) for av in recrutement.groupe_effectif(character, get_doc)]


def _appliquer_departs(character: dict) -> list:
	"""Check paresseux des départs volontaires (affinité < seuil) : persiste les docs
	mutés (compagnons puis personnage) et renvoie les noms partis pour le toast."""
	partis = recrutement.departs_volontaires(character, get_doc)
	if partis:
		for av in partis:
			save_doc(av)
		save_doc(character)
	return [_nom_de(av) for av in partis]


def _payload(character: dict, recrues: list | None = None, lieu_doc: dict | None = None) -> dict:
	"""État commun renvoyé par tous les endpoints du panneau.

	⚠️ `lieu_doc` n'est passé QUE là où le lieu est déjà en main (board, embauche, refus,
	congédiement, reprise) : le faire relire ici coûterait un doc `lieu:*`, les plus gros du
	jeu et hors du cache de requête. `GET /groupe` s'en passe — le client tient le global
	Jinja `LIEU_DE_GUILDE`, exact puisque tout changement de lieu recharge /play."""
	payload = {
		"groupe": _groupe_view(character),
		"plafond": recrutement.taille_max_groupe(),
		# ⚠️ Le client ne RECOMPTE plus le groupe : un compagnon engagé durablement en fait
		# partie sans occuper de place. Liste et garde bougent ensemble — les deux
		# compteurs (`#rec-plafond`, `#grp-plafond`) et le `disabled` d'Embaucher lisent
		# ce nombre, jamais `groupe.length`.
		"places_occupees": recrutement.places_occupees(character, get_doc),
		"seuil_engagement": int(character_stats.AFFINITE_SEUIL_ENGAGEMENT),
		"compagnie": character.get("compagnie"),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		"affinites_detail": recrutement.affinites_detail_payload(character, get_doc),
		# Les montures voyagent avec le groupe mais n'en sont pas membres (ni affinité, ni
		# part de butin, ni plafond commun) : liste et plafond SÉPARÉS, que le client rend
		# dans son propre regroupement en fin de panneau.
		"montures": [_monture_view(m)
					 for m in montures.montures_effectives(character, get_doc)
					 if not montures.est_guide(m)],
		"montures_plafond": montures.plafond_montures(),
		# Le guide local : doc `monture:*`, mais ni relâché ni rangé avec les bêtes.
		"guide": next((_monture_view(m)
					   for m in montures.montures_effectives(character, get_doc)
					   if montures.est_guide(m)), None),
		# Les personnes escortées ferment la marche : ni membres du groupe (pas d'affinité,
		# pas de part de butin, pas de plafond), ni porteuses. Elles n'ont ni plafond ni
		# action — elles sont là tant que la quête dure.
		"proteges": [_protege_view(p)
					 for p in escorte.proteges_effectifs(character, get_doc)],
		# Bouton 👥 Groupe de /play : masqué tant que le panneau n'a personne à montrer.
		"groupe_visible": recrutement.groupe_visible(character, get_doc),
		# Hache / lame partagées : le groupe vient peut-être de changer (client : `_majBoutonGroupe`).
		"outils_groupe": expedition.outils_partages(character, get_doc),
		# Formation de combat (utils/formation) : grille et cases des porteurs présents ;
		# identités lues dans `groupe` / `guide` / `montures` ci-dessus.
		"formation": formation_util.vue(character, _ids_formation(character)),
	}
	if lieu_doc is not None:
		# Un contrat d'une mission se signe, se rompt sans frais et s'achève ICI : le client
		# en tire ses libellés (l'accord offert, le texte de la confirmation de rupture).
		payload["lieu_de_guilde"] = recrutement.lieu_de_guilde(lieu_doc)
	if recrues is not None:
		remise = _remise(character, lieu_doc) if lieu_doc else 0.0
		payload["recrues"] = [_recrue_view(character, av, lieu_doc, remise) for av in recrues]
	return payload


@recrutement_router.get("/recrutement/board")
async def recrutement_board(current_user: Annotated[dict, Depends(get_current_user)]):
	character, lieu_doc = _acces_tableau(current_user)
	departs = _appliquer_departs(character)
	recrues = recrutement.remplir_tableau_recrues(lieu_doc, character)
	payload = _payload(character, recrues, lieu_doc)
	if departs:
		payload["departs"] = departs
	return payload


@recrutement_router.post("/recrutement/embaucher")
async def recrutement_embaucher(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Embauche = ACCEPTATION des conditions de la recrue (part de butin + clauses de
	conduite) : le client ne l'appelle qu'après validation du dialogue d'engagement, par
	lequel passe TOUTE embauche — la part de butin est une exigence même sans clause.

	`mode` : absent ou "contrat" ⇒ contrat ORDINAIRE, comportement d'avant à la lettre ;
	"mission" ⇒ contrat d'UNE MISSION, payé d'avance contre une part réduite, et qui
	s'achèvera de lui-même à la première quête rendue dans une guilde.

	⚠️ Gardes ORDONNÉES, contrôle AVANT la dépense (séquence de `consommer`/`don`) : le
	groupe complet doit refuser avant tout débit, et un débit refusé laisse la bourse
	intacte — rien n'est sauvé tant que les deux ont passé."""
	character, lieu_doc = _acces_tableau(current_user)
	av = _recrue_du_tableau(lieu_doc, body)

	contrat = None
	if body.get("mode") == "mission":
		if not recrutement.lieu_de_guilde(lieu_doc):
			raise HTTPException(status_code=403, detail="Un contrat de mission se signe à la guilde.")
		termes = recrutement.offre_mission(av, _remise(character, lieu_doc))
		ok, raison = recrutement.peut_embaucher(character, av)
		if not ok:
			raise HTTPException(status_code=409, detail=raison)
		if debit_character(character, termes["cout_cuivre"]) is None:
			raise HTTPException(status_code=409, detail="Fonds insuffisants.")
		contrat = {"mode": "mission", "part_butin_pct": termes["part_butin_pct"],
				   "cout_cuivre": termes["cout_cuivre"],
				   "signe_at": recrutement.now_epoch(), "giver": lieu_doc.get("_id")}

	ok, raison = recrutement.embaucher(character, av, contrat=contrat)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	# La recrue quitte le tableau (best-effort : un échec ici n'annule pas l'embauche,
	# groupe_effectif filtre par embauche_par — pattern acceptation de quête).
	save_doc(av)

	recrues = recrutement.remplir_tableau_recrues(lieu_doc, character)
	payload = _payload(character, recrues, lieu_doc)
	payload["embauche"] = {"nom": _nom_de(av), "mission": bool(contrat),
						   "cout": (contrat or {}).get("cout_cuivre", 0)}
	return payload


@recrutement_router.post("/recrutement/reprendre")
async def recrutement_reprendre(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Reprend pour UNE MISSION DE PLUS un compagnon dont le contrat vient d'échoir — le
	geste positif du pop-up de fin de contrat. Se signe à la guilde, comme l'embauche.

	Les termes sont NEUFS (`offre_mission` au niveau atteint), pas ceux du contrat échu.
	⚠️ Gardes ordonnées du plus général au plus précis (404 perso → 404 doc → 403 lieu →
	409 métier → 409 fonds), pour que le premier message soit le vrai motif ; et le débit
	vient EN DERNIER — un refus ne laisse jamais la bourse entamée."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	av_id = body.get("aventurier_id")
	av = get_doc(av_id) if av_id else None
	if not av or av.get("type") != "aventurier":
		raise HTTPException(status_code=404, detail="Compagnon introuvable")

	lieu_doc = get_doc(character.get("lieu", ""))
	if not recrutement.lieu_de_guilde(lieu_doc):
		raise HTTPException(status_code=403, detail="Un contrat de mission se signe à la guilde.")

	ok, raison = recrutement.peut_reprendre(character, av, get_doc)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)

	termes = recrutement.offre_mission(av, _remise(character, lieu_doc))
	if debit_character(character, termes["cout_cuivre"]) is None:
		raise HTTPException(status_code=409, detail="Fonds insuffisants.")
	contrat = {"mode": "mission", "part_butin_pct": termes["part_butin_pct"],
			   "cout_cuivre": termes["cout_cuivre"],
			   "signe_at": recrutement.now_epoch(), "giver": lieu_doc.get("_id")}

	ok, raison = recrutement.reprendre(character, av, contrat, get_doc)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	save_doc(av)  # best-effort, comme l'embauche

	payload = _payload(character, lieu_doc=lieu_doc)
	payload["reprise"] = {"nom": _nom_de(av), "cout": termes["cout_cuivre"]}
	return payload


@recrutement_router.post("/recrutement/refuser")
async def recrutement_refuser(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Refus des conditions : la recrue se vexe et QUITTE le tableau (`retirer_du_tableau`
	tranche entre suppression et retour au statut `parti` pour un ancien compagnon). Le
	refus ne coûte AUCUNE affinité — éconduire un inconnu n'a pas de coût social — donc le
	personnage n'est pas muté : pas de save_doc(character), pas de branche de conflit."""
	character, lieu_doc = _acces_tableau(current_user)
	av = _recrue_du_tableau(lieu_doc, body)

	ok, raison = recrutement.peut_refuser(av)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	recrutement.retirer_du_tableau(av)  # persiste ou supprime lui-même

	# La place libérée est aussitôt repeuplée (remplir_tableau_recrues complète jusqu'à
	# offre.nb) : le tableau ne rétrécit pas, la recrue refusée est simplement remplacée.
	recrues = recrutement.remplir_tableau_recrues(lieu_doc, character)
	payload = _payload(character, recrues, lieu_doc)
	payload["refus"] = {"nom": _nom_de(av)}
	return payload


@recrutement_router.post("/recrutement/congedier")
async def recrutement_congedier(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Congédier est autorisé PARTOUT (miroir de l'abandon de quête) : l'onglet 🤝 est
	atteignable n'importe où. Le doc du compagnon est CONSERVÉ (mémoire du lien)."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	av_id = body.get("aventurier_id")
	av = get_doc(av_id) if av_id else None
	if not av or av.get("type") != "aventurier":
		raise HTTPException(status_code=404, detail="Compagnon introuvable")

	# ⚠️ Le lieu est lu AVANT le congédiement (il l'était déjà, plus bas, pour le payload —
	# aucune lecture de plus) : rompre À LA GUILDE un contrat d'une mission est gratuit, et
	# c'est `congedier` qui en décide. Le mode est relevé avant, le bloc étant retiré ensuite.
	lieu_doc = get_doc(character.get("lieu", ""))
	mission = ((av.get("contrat") or {}).get("mode") == "mission")
	au_sol_avant = len(character.get("objets_au_sol") or [])

	ok, raison = recrutement.congedier(character, av, lieu_doc)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	save_doc(av)  # best-effort, comme l'embauche

	# À un lieu recruteur → tableau à jour ; ailleurs → payload léger (groupe + 👥).
	recrues = None
	if lieu_doc and recrutement.lieu_recrute(lieu_doc) and recrutement.acces_autorise(character, lieu_doc)[0]:
		recrues = recrutement.remplir_tableau_recrues(lieu_doc, character)
	payload = _payload(character, recrues, lieu_doc)
	payload["congedie"] = {
		"nom": _nom_de(av),
		# Une rupture sans frais est une information de jeu : sans elle, le joueur ne saurait
		# pas que rompre ailleurs lui aurait coûté quelque chose.
		"sans_frais": bool(mission and recrutement.lieu_de_guilde(lieu_doc)),
	}
	# Compagnon-JOUEUR : son sac vient d'être posé au sol du principal (Convention §10).
	if len(character.get("objets_au_sol") or []) != au_sol_avant:
		payload["congedie"]["sac_au_sol"] = True
		payload["inventaire_payload"] = _inventory_payload(character)
	return payload


@recrutement_router.post("/recrutement/engager")
async def recrutement_engager(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Engagement DURABLE d'un compagnon dévoué : il renonce à sa part de butin, sort du
	plafond de groupe et rejoint la compagnie du joueur — qu'il BAPTISE si elle n'existe
	pas encore (les engagements suivants la rejoignent sans re-saisie).

	Autorisé PARTOUT, comme congédier : c'est un geste privé entre le joueur et son
	compagnon, on ne le renvoie pas à la guilde pour cela. Les gardes sont ordonnées du
	plus général au plus précis, pour que le premier message soit le vrai motif."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	av = _compagnon(character, body.get("aventurier_id"))  # 403 si hors groupe

	# Déjà engagé / pas assez dévoué AVANT le contrôle du nom : le nom manquant ne doit
	# pas masquer le vrai motif du refus.
	ok, raison = recrutement.peut_engager(character, av)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)

	nom = body.get("nom_compagnie")
	if not character.get("compagnie") and not recrutement.nettoyer_nom_compagnie(nom):
		raise HTTPException(status_code=422, detail="Donnez un nom à votre compagnie.")

	ok, raison = recrutement.engager_permanent(character, av, nom)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	save_doc(av)  # best-effort, comme l'embauche

	payload = _payload(character)
	payload["engage"] = {"nom": _nom_de(av), "compagnie": character["compagnie"]["nom"]}
	return payload


@recrutement_router.post("/groupe/compagnie")
def groupe_renommer_compagnie(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Renomme la compagnie. Elle doit EXISTER (409 sinon) : on ne fonde pas une compagnie
	sans membre — elle naît du premier engagement, et lui survit ensuite."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	ok, raison = recrutement.renommer_compagnie(character, body.get("nom"))
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return _payload(character)


def _ids_formation(character: dict) -> list:
	"""Qui a une case de formation : compagnons, montures et guide (`porteurs_effectifs`) —
	jamais les personnes escortées, placées au plus près du principal."""
	return [p["_id"] for p in recrutement.porteurs_effectifs(character, get_doc)]


@recrutement_router.post("/groupe/formation")
def groupe_formation(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Enregistre la formation de combat `{positions: {id: {dx, dy}}}`, NORMALISÉE contre le
	groupe présent (membre inconnu, case hors grille ou déjà prise : ignorés)."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	ids = _ids_formation(character)
	character["formation"] = formation_util.normaliser(
		body.get("positions"), ids, formation_util.cote_grille(len(ids)))
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return {"formation": formation_util.vue(character, ids)}


# ── Gestion du groupe hors combat (panneau 👥) ────────────────────────────────────
#
# Un doc `aventurier:*` n'a PAS de `user_id` : sa seule preuve d'appartenance est
# `groupe_effectif` (statut « embauche » + `embauche_par`). C'est le garde de tous les
# endpoints ci-dessous — miroir de `_acteur` (routers/user.py), qui protège de la même
# façon les actions de fiche menées pour le compte d'un compagnon.

def _compagnon(character: dict, av_id: str) -> dict:
	av = next(
		(a for a in recrutement.groupe_effectif(character, get_doc) if a.get("_id") == av_id),
		None,
	)
	if av is None:
		raise HTTPException(status_code=403, detail="Ce compagnon ne fait pas partie de votre groupe")
	return av


def _porteurs_du_groupe(character: dict) -> list:
	"""Tous ceux qui peuvent porter un objet pour le joueur : compagnons PUIS montures."""
	return recrutement.porteurs_effectifs(character, get_doc)


def _porteur_du_groupe(character: dict, porteur_id: str) -> dict:
	"""Doc du porteur visé, compagnon OU monture, avec la même preuve d'appartenance dans
	les deux cas (statut + lien vers CE personnage). Garde des transferts."""
	p = next((x for x in _porteurs_du_groupe(character) if x.get("_id") == porteur_id), None)
	if p is None:
		raise HTTPException(status_code=403, detail="Ce porteur ne fait pas partie de votre groupe")
	return p


def _charge_view(porteur: dict) -> dict:
	"""⚠️ `charge_max_porteur` et non `charge_max_of` : une monture porte bien davantage,
	et c'est ce plafond que le client recopie pour griser ses flèches de transfert."""
	return {"charge": round(carried_weight(porteur), 2),
			"charge_max": montures.charge_max_porteur(porteur)}


def _harnachement_view(porteur: dict) -> dict:
	"""Emplacements de harnachement d'une MONTURE (résolus, vides compris : le panneau les
	affiche tous) ; rien pour un compagnon, dont l'équipement vit dans sa fiche."""
	if not montures.est_monture(porteur) or montures.est_guide(porteur):
		return {}
	slots = porteur.get("slots") or {}
	return {"harnachement": {s: (resolve_item_ref(slots[s]) if slots.get(s) else None)
							 for s in montures.SLOTS_MONTURE}}


def _contenants_view(character: dict) -> dict:
	"""Contenants du groupe comme DESTINATAIRES (principal, compagnons, montures, guide) :
	`contenants` (liste, principal en tête) et `sacs` — une entrée par clé, au format d'un sac
	de porteur pour que le panneau 👥 les affiche en colonne de droite sans code à part :
	contenu résolu (vide hors marée), charge = poids rangé, plafond = capacité."""
	now = int(time.time())
	porteurs = [character] + _porteurs_du_groupe(character)
	liste = contenants.destinations(porteurs, get_doc, now)
	par_id = {p.get("_id"): p for p in porteurs}
	sacs = {}
	for c in liste:
		ref_c = (par_id[c["porteur_id"]].get("inventaire") or [])[c["index"]]
		vue = contenants.vue(ref_c, get_doc(c["item_id"]), now, resolve_item_ref)
		sacs[c["cle"]] = {
			"charge": c["charge_kg"] if c["accessible"] else 0,
			"charge_max": c["capacite_kg"],
			"inventaire": [{k: v for k, v in d.items() if k != "idx"} for d in vue.get("contenu") or []],
			"contenant": c,
		}
	return {"contenants": liste, "sacs": sacs}


@recrutement_router.get("/groupe")
def groupe_etat(current_user: Annotated[dict, Depends(get_current_user)]):
	"""État du groupe pour le panneau 👥, disponible PARTOUT (contrairement au board de
	recrutement, qui exige un lieu recruteur et la carte d'aventurier)."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	departs = _appliquer_departs(character)
	payload = _payload(character)
	payload["principal"] = {
		"id": character["_id"],
		"prenom": character.get("prenom", ""),
		"nom": character.get("nom", ""),
		"image": character.get("image", ""),
		**_charge_view(character),
		"inventaire": [d for r in character.get("inventaire", []) if (d := resolve_item_ref(r))],
	}
	# Sacs des porteurs (compagnons ET montures) : le panneau affiche deux inventaires côte
	# à côte et doit pouvoir griser une flèche de transfert AVANT l'appel serveur (même
	# arithmétique que peut_porter).
	payload["sacs"] = {
		p["_id"]: {
			**_charge_view(p),
			"inventaire": [d for r in p.get("inventaire", []) if (d := resolve_item_ref(r))],
			**_harnachement_view(p),
		}
		for p in _porteurs_du_groupe(character)
	}
	ctn = _contenants_view(character)
	payload["contenants"] = ctn["contenants"]
	payload["sacs"].update(ctn["sacs"])
	if departs:
		payload["departs"] = departs
	return payload


@recrutement_router.get("/groupe/compagnon/{av_id:path}")
def groupe_compagnon(
	current_user: Annotated[dict, Depends(get_current_user)],
	av_id: str,
):
	"""Fiche complète d'un compagnon : de quoi rebasculer le panneau de fiche du client sur
	lui (mêmes clés que le contexte de /play, cf. utils/fiche.bloc_fiche). Le SOL affiché
	reste celui du personnage principal — un compagnon n'a ni lieu ni position."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	av = _compagnon(character, av_id)

	race = fiche_util.race_de(av, get_doc)
	payload = {
		"id": av["_id"],
		"prenom": av.get("prenom", ""),
		"nom": av.get("nom", ""),
		"sex": av.get("sex", ""),
		"race": av.get("race", ""),
		"race_nom": race.get("nom", av.get("race", "")),
		"voc": av.get("voc", ""),
		# ⚠️ Pas de `rang` : il n'appartient qu'au principal (cf. recrutement.RANGS).
		"specialite": av.get("specialite", ""),
		"image": av.get("image", ""),
		# Cadrage du portrait : le client mesure l'image, mais il ne peut pas DEVINER le
		# recadrage déjà enregistré sur ce compagnon (absent d'une recrue neuve → défaut :
		# zoom 100, centré). Mêmes champs que ceux relus par les jetons alliés en combat.
		"portrait_zoom": av.get("portrait_zoom"),
		"portrait_translate": av.get("portrait_translate"),
		"niveau": compute_character_level(av.get("xp_total", 0)),
		"xp_total": av.get("xp_total", 0),
		"attribute_points": av.get("attribute_points", 0),
		"caracteristiques_current": dict(av.get("caracteristiques_current", {})),
		"race_min": dict(race.get("stats", {})),
		"race_max": dict(race.get("stats_max", {})),
		"vocations_niveaux": dict(av.get("vocations_niveaux", {})),
		"voc_niveau": av.get("vocations_niveaux", {}).get(av.get("voc", ""), 0),
		"derived_stats": fiche_util.derived_de(av),
		"vitals": recrutement.vitaux_de(av),
		"equipment_bonus": av.get("equipment_bonus", {}),
		"exigences_effectives": recrutement.conditions_effectives(
			av, recrutement.affinite_de(character, av["_id"])),
		"affinite": recrutement.affinite_de(character, av["_id"]),
		# Compagnon-JOUEUR : paperdoll en lecture seule (le serveur refuse de toute façon, 403).
		"est_clone": mercenaires.est_clone(av),
	}
	payload.update(_inventory_payload(av, character))
	payload.update(fiche_util.bloc_fiche(av, get_doc, find_docs, race))
	return payload


@recrutement_router.post("/groupe/transferer")
def groupe_transferer(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Passe un objet entre le sac du joueur et celui d'un porteur du groupe — compagnon ou
	MONTURE, indifféremment (`_porteur_du_groupe` prouve l'appartenance dans les deux cas,
	`peut_porter` applique le bon plafond). Refus DUR (409) si le destinataire dépasse sa
	charge max : rien ne tombe au sol, rien n'est perdu — le client grise d'ailleurs la
	flèche à l'avance. Un bout du transfert est TOUJOURS le principal."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	if body.get("contenant_index") is not None or body.get("contenant_item_id"):
		return _transferer_contenant(character, body)

	av = _porteur_du_groupe(character, body.get("compagnon_id") or "")
	sens = body.get("sens")
	if sens not in ("vers_compagnon", "vers_principal"):
		raise HTTPException(status_code=422, detail="Sens de transfert invalide")

	source, cible = (character, av) if sens == "vers_compagnon" else (av, character)
	ok, raison, ref = recrutement.transferer_ref(source, cible, body.get("index"), body.get("item_id"))
	if not ok:
		# « Objet absent » = requête incohérente (422) ; refus de charge = 409, comme les
		# autres gardes de surcharge du jeu (move_character, /recolter).
		code = 422 if ref is None and raison.startswith("Objet") else 409
		raise HTTPException(status_code=code, detail=raison)

	# Principal autoritatif (409 si conflit), compagnon en best-effort — même séquence
	# bi-doc que l'embauche et le congédiement.
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	save_doc(av)

	doc = resolve_item_ref(ref)
	# Un objet sorti d'un sac décale les positions des contenants qui le suivent : leurs clés
	# (`porteur#index`) sont recalculées, sinon le panneau adresserait le mauvais exemplaire.
	ctn = _contenants_view(character)
	return {
		"principal": _inventory_payload(character),
		"compagnon": _inventory_payload(av, character),
		"compagnon_id": av["_id"],
		"contenants": ctn["contenants"],
		"sacs_contenants": ctn["sacs"],
		# Un grimoire passé d'un sac à l'autre ouvre ou ferme un sort du principal.
		"fiche": _fiche_payload(character),
		"transfere": {
			"nom": (doc or {}).get("nom", "?"),
			"icon": (doc or {}).get("icon", "📦"),
			"poids": item_ref_weight(ref),
			"vers": "compagnon" if sens == "vers_compagnon" else "principal",
		},
	}


def _transferer_contenant(character: dict, body: dict) -> dict:
	"""Branche CONTENANT de `/groupe/transferer` : `compagnon_id` désigne le porteur du
	contenant (le principal compris), `contenant_index`/`contenant_item_id` le contenant.
	`vers_compagnon` = sac du principal → contenant (toujours permis, marée basse comprise) ;
	`vers_principal` = contenant → sac du principal (marée haute, charge du principal).

	⚠️ Le contenant peut être dans le sac du principal : on retire la réf par IDENTITÉ et on
	renvoie `contenant_cle`, la clé recalculée (l'index du contenant a pu glisser)."""
	porteur_id = body.get("compagnon_id") or ""
	porteur = character if porteur_id == character.get("_id") else _porteur_du_groupe(character, porteur_id)
	sens = body.get("sens")
	if sens not in ("vers_compagnon", "vers_principal"):
		raise HTTPException(status_code=422, detail="Sens de transfert invalide")
	idx_c, iid_c = body.get("contenant_index"), body.get("contenant_item_id")
	pos_c, _doc_c = contenants.contenant_de(porteur, idx_c, iid_c, get_doc)
	if pos_c is None:
		raise HTTPException(status_code=404, detail="Contenant introuvable dans ce sac.")
	ref_c = porteur["inventaire"][pos_c]

	if sens == "vers_compagnon":
		inv = character.get("inventaire") or []
		pos = recrutement._localiser_ref(inv, body.get("index"), body.get("item_id"))
		if pos is None:
			raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")
		ref = inv[pos]
		ok, raison, ref_c = contenants.deposer(porteur, pos_c, item_ref_id(ref_c), ref, get_doc)
		if not ok:
			raise HTTPException(status_code=409, detail=raison)
		inv.pop(next(i for i, r in enumerate(inv) if r is ref))
		character["inventaire"] = inv
	else:
		now = int(time.time())
		ref = contenants.trouver_dedans(porteur, pos_c, item_ref_id(ref_c),
										body.get("index"), body.get("item_id"), get_doc)
		if ref is None:
			raise HTTPException(status_code=422, detail="Cet objet n'est plus dans le contenant.")
		if not recrutement.peut_porter(character, ref):
			raise HTTPException(status_code=409, detail="Vous ne pouvez pas porter davantage.")
		ok, raison, ref = contenants.retirer(porteur, pos_c, item_ref_id(ref_c),
											 body.get("index"), body.get("item_id"), get_doc, now)
		if not ok:
			raise HTTPException(status_code=409, detail=raison)
		character.setdefault("inventaire", []).append(ref)
		ref_c = porteur["inventaire"][pos_c]

	# Principal autoritatif, porteur du contenant en best-effort (même séquence bi-doc).
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	if porteur is not character:
		save_doc(porteur)

	pos_apres = next((i for i, r in enumerate(porteur.get("inventaire") or []) if r is ref_c), pos_c)
	ctn = _contenants_view(character)
	doc = resolve_item_ref(ref)
	return {
		"principal": _inventory_payload(character),
		"compagnon": _inventory_payload(porteur, character),
		"compagnon_id": porteur["_id"],
		"contenants": ctn["contenants"],
		"sacs_contenants": ctn["sacs"],
		"contenant_cle": contenants.cle(porteur["_id"], pos_apres),
		"fiche": _fiche_payload(character),
		"transfere": {
			"nom": (doc or {}).get("nom", "?"),
			"icon": (doc or {}).get("icon", "📦"),
			"poids": item_ref_weight(ref),
			"vers": "compagnon" if sens == "vers_compagnon" else "principal",
		},
	}
