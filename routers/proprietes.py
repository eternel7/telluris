# routers/proprietes.py
# Endpoints des propriétés résidentielles : acheter (zone habitable d'une ville), louer une
# chambre (auberge), puis, DEDANS, occuper/quitter, vendre/abandonner, aménager, engager du
# personnel, héberger des compagnons, déposer/retirer au coffre. Le moteur est
# utils/proprietes.py ; ici l'accès, l'argent et la persistance.
#
# Pattern routers/montures.py : prélude d'accès, `_payload` qui RECALCULE tout le bloc
# (Convention §10), `save_doc(...) is None ⇒ 409`, débit APRÈS toutes les gardes. Docs
# annexes neufs (propriété, lien, employé) sauvés AVANT le personnage : un échec ensuite
# laisse un orphelin invisible plutôt qu'un index pointant dans le vide.
#
# ⚠️ Aucune route ne change `type_propriete` : il n'existe pas de conversion de type.

import os
import time
import unicodedata
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Body

from db.config import get_doc, save_doc, delete_doc, find_docs
from utils.auth import get_current_user
from utils.characters import (
	get_selected_character, cuivre_to_purse, money_to_cuivre, resolve_item_ref,
	credit_character, tirer_poids, poids_bounds, carried_weight, charge_max_of, item_ref_weight, item_ref_id,
)
from utils.marche import debit_character
from utils import marche as marche_util
from utils import renom
from utils import auberge
from utils import banc_test
from utils import recrutement
from utils import montures
from utils import images_relais
from utils import proprietes
from utils import echanges_cite
from utils import contenants
from utils import sacs_groupe
from utils import escorte
from utils import commande as commande_util
from utils import fiche as fiche_util
# Sens d'import : `routers/proprietes` → `routers/user`, jamais l'inverse (précédent :
# routers/auberge).
from routers.user import _inventory_payload
from utils.lieux import connexions_du_lieu, get_lieu_links

proprietes_router = APIRouter()

# Dossier des images de lieux (mount `/towns` de main.py) : les images d'un type de bien y
# sont lues pour le sélecteur 🖼️ (`proprietes.images_du_type`).
TOWNS_IMAGES_PATH = "templates/resources/towns"


def _fichiers_images() -> list:
	try:
		return os.listdir(TOWNS_IMAGES_PATH)
	except OSError:
		return []


def _regions() -> dict:
	return (get_doc("rules:regions") or {}).get("regions") or {}


def _images_vue(prop: dict, tdef: dict) -> dict:
	fichiers = _fichiers_images()
	return {"courante": images_relais.nom_present(prop.get("image", ""), fichiers),
			"choix": proprietes.images_du_type(tdef, fichiers, _regions())}


# ── Vues ─────────────────────────────────────────────────────────────────────────

def _type_view(cat: dict, tdef: dict, prix: dict | None = None) -> dict:
	"""`prix` : détail de `proprietes.prix_achat` (offre d'achat) ; absent ⇒ prix de base."""
	base = int(tdef.get("prix_cuivre") or 0)
	return {
		"id": tdef.get("id", ""),
		"label": tdef.get("label", ""),
		"rang": tdef.get("rang", 0),
		"description": tdef.get("description", ""),
		"prix": prix["prix"] if prix else base,
		"prix_base": base,
		"majoration": ({k: prix[k] for k in ("voisinage_pct", "occupation_facteur", "proprietes_case", "renom_pct")}
					   if prix else None),
		"capacites": {
			"occupants_max": int(tdef.get("occupants_max") or 0),
			"personnel_max": int(tdef.get("personnel_max") or 0),
			"stockage_kg": int(tdef.get("stockage_kg") or 0),
		},
		"amenagements": [a.get("nom", a.get("id")) for a in proprietes.amenagements_du_type(cat, tdef.get("id"))],
	}


def _resume(p: dict, cat: dict, character: dict) -> dict:
	tdef = proprietes.type_def(cat, p.get("type_propriete")) or {}
	return {
		"id": p["_id"],
		"label": p.get("label", ""),
		"type": tdef.get("label", p.get("type_propriete", "")),
		"mode": p.get("mode"),
		"statut": p.get("statut"),
		"expire_at": p.get("expire_at"),
		"residence": character.get("residence") == p["_id"],
		"cite": p.get("lieu_parent"),
	}


def _mes_proprietes(character: dict, cat: dict) -> list:
	"""Une location échue en disparaît d'elle-même (son auberge la garde pour les affaires)."""
	return [_resume(p, cat, character) for p in proprietes.proprietes_de(character, get_doc)
			if not proprietes.location_perimee(p)]


def _voisinage_ici(character: dict, lieu_doc: dict, cat: dict) -> dict:
	"""Voisinage de la case du personnage (boutiques, guilde, biens déjà achetés ici)."""
	pos = character.get("position") or {}
	return proprietes.voisinage(
		connexions_du_lieu(lieu_doc.get("_id")), lieu_doc.get("_id"),
		int(pos.get("x", 0)), int(pos.get("y", 0)),
		int(proprietes.reglages_prix(cat)["rayon"]), get_doc)


def _payload_offre(character: dict, lieu_doc: dict, cat: dict) -> dict:
	"""Ce qui s'acquiert ICI : types des zones habitables couvrant la case (prix MAJORÉ par
	le voisinage et l'occupation de la case), et/ou une chambre à louer si le lieu est une
	auberge (prix de base)."""
	types = []
	vois = None
	remise = renom.remise(character, lieu_doc, get_doc, find_docs)
	for tid in proprietes.types_achetables_ici(lieu_doc, character.get("position"), get_doc):
		tdef = proprietes.type_def(cat, tid)
		if tdef:                                   # zone pointant un type absent : ignorée
			if vois is None:
				vois = _voisinage_ici(character, lieu_doc, cat)
			types.append(_type_view(cat, tdef, proprietes.prix_achat(tdef, cat, vois, remise)))
	location = None
	if auberge.lieu_est_taverne(lieu_doc):
		tdef = _type_location(cat)
		if tdef:
			loc = proprietes.location_de(tdef)
			ch = proprietes.chambre_louee_ici(character, lieu_doc.get("_id"), get_doc)
			if ch:
				proprietes.traiter_expiration_location(ch)
			location = {
				"type": _type_view(cat, tdef),
				"prix": _loyer(loc, remise),
				"duree_s": loc["duree_s"],
				"grace_s": proprietes.grace_location_s(cat),
				"chambre": _resume(ch, cat, character) if ch else None,
			}
	return {
		"types": types,
		"location": location,
		"mes_proprietes": _mes_proprietes(character, cat),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
	}


def _loyer(loc: dict, remise: float) -> int:
	return int(round(loc["prix_cuivre"] * (1 - remise)))


def _type_location(cat: dict) -> dict | None:
	"""Le type qui se loue (la Chambre) — le premier du catalogue porteur de `location`."""
	return next((t for t in cat.get("types") or [] if proprietes.location_de(t)), None)


def _payload_ici(character: dict, prop: dict, cat: dict, role: str, extra: dict | None = None) -> dict:
	tdef = proprietes.type_def(cat, prop.get("type_propriete")) or {}
	employes = proprietes.employes_effectifs(prop, get_doc)
	caps = proprietes.capacites(prop, cat)
	gardien = proprietes.gardien_present(prop, cat, employes)
	resident = character.get("residence") == prop["_id"] if role == proprietes.PROPRIETAIRE else False
	gere = role == proprietes.PROPRIETAIRE
	heberges = proprietes.heberges_effectifs(character, prop, get_doc) if gere else []

	actifs = {am for am, _d, _e in proprietes.effets_actifs_du_bien(prop, cat, employes)}

	def am_view(am_id):
		a = proprietes.amenagement_def(cat, am_id) or {"id": am_id, "nom": am_id}
		return {"id": a.get("id"), "nom": a.get("nom", am_id), "categorie": a.get("categorie", ""),
				"cout": int(a.get("cout_cuivre") or 0), "description": a.get("description", ""),
				# Effets lisibles ; `effets_poste` : il faut l'employé au poste pour qu'ils jouent.
				"effets": proprietes.textes_effets(a, cat),
				"poste_requis": bool(a.get("effets_poste")) and not proprietes.exercee(cat, employes, am_id),
				"actif": am_id in actifs}

	revente_ok, revente_raison = proprietes.revente_autorisee(
		tdef, get_doc(prop.get("lieu_parent")) if prop.get("lieu_parent") else None)
	payload = {
		"role": role,
		"propriete": {
			"id": prop["_id"], "label": prop.get("label", ""), "mode": prop.get("mode"),
			"statut": prop.get("statut"), "expire_at": prop.get("expire_at"),
			"proprietaire_nom": prop.get("proprietaire_nom", ""), "residence": resident,
		},
		"type": {"id": tdef.get("id", ""), "label": tdef.get("label", ""), "rang": tdef.get("rang", 0),
				 "description": tdef.get("description", "")},
		"capacites": {
			**caps,
			"occupants": proprietes.occupants(resident, prop),
			"personnel": len(employes),
			"stockage_utilise": proprietes.poids_coffre(prop),
		},
		"installes": [am_view(a) for a in prop.get("amenagements") or []],
		"disponibles": [am_view(a["id"]) for a in proprietes.amenagements_disponibles(prop, cat)] if gere else [],
		"heberges": [{"id": a["_id"], "nom": proprietes.nom_personnage(a), "image": a.get("image", "")}
					 for a in heberges],
		"hebergeables": [{"id": a["_id"], "nom": proprietes.nom_personnage(a)}
						 for a in recrutement.groupe_effectif(character, get_doc)] if gere else [],
		"employes": [_employe_view(cat, e) for e in employes],
		"activites": [dict(a, metier_label=(proprietes.metier_def(cat, a["metier"]) or {}).get("label", a["metier"]))
					  for a in proprietes.activites(prop, cat, employes)],
		"gardien": gardien,
		"revente": {"autorisee": gere and revente_ok and prop.get("mode") == proprietes.MODE_ACHAT,
					"raison": revente_raison, "prix": proprietes.prix_revente(tdef, prop, cat)},
		# Gestes ouverts par les aménagements : récoltes, registre, écurie.
		"recoltes": proprietes.recoltes(prop, cat) if gere else [],
		"registre": gere and proprietes.registre(prop, cat),
		"ecurie": {
			"places": caps["ecurie"],
			"logees": [{"id": m["_id"], "nom": m.get("nom", "Monture")}
					   for m in proprietes.montures_logees(character, prop, get_doc)] if gere else [],
			"logeables": [{"id": m["_id"], "nom": m.get("nom", "Monture"), "charge": bool(m.get("inventaire"))}
						  for m in montures.montures_effectives(character, get_doc)
						  if not montures.est_guide(m) and not montures.est_bagage(m)] if gere else [],
		},
		"mes_proprietes": _mes_proprietes(character, cat),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		# Lignes 🏷️/💰 de la sidebar : un renvoi ou un gardien installé les fait bouger.
		"sidebar": proprietes.vue_sidebar(prop, cat, employes, role),
		# Échanges avec la cité (utils/echanges_cite) : fiche du négociant et journal, au maître.
		"negoce": _negoce_view(character, prop, cat, employes) if gere else None,
		"journal_echanges": list(prop.get("echanges_journal") or []) if gere else [],
		# Sélecteur 🖼️ : images du MÊME type, au seul propriétaire (une chambre louée n'en a pas).
		"images": _images_vue(prop, tdef) if gere and prop.get("mode") == proprietes.MODE_ACHAT else None,
	}
	if extra:
		payload.update(extra)
	return payload


def _employe_view(cat: dict, e: dict) -> dict:
	"""Vue d'un employé — mêmes clés que la carte de personnage là où elles se recoupent
	(`prenom`/`nom`/`image`/`image_base`) : il s'affiche comme un PNJ, portrait `/pnj` d'abord."""
	route, _ = escorte.image_protege(e.get("portrait", ""))
	return {
		"id": e["_id"], "nom": proprietes.nom_personnage(e),
		"prenom": e.get("prenom", ""), "nom_famille": e.get("nom", ""),
		"image": e.get("portrait", ""), "image_base": route,
		"metier": e.get("metier"),
		"metier_label": (proprietes.metier_def(cat, e.get("metier")) or {}).get("label", e.get("metier")),
		"poste_nom": (proprietes.amenagement_def(cat, e.get("poste")) or {}).get("nom", ""),
		"categorie": e.get("categorie", ""),
		"categorie_label": categorie_label(e.get("categorie", "")) if e.get("categorie") else "",
		"marchand": proprietes.est_atelier(e),
		"grande": proprietes.grande_maison(e),
		# Option du propriétaire (clic sur la carte) : vend-il à la cité ? Absent ⇒ oui.
		"vente_cite": echanges_cite.vente_autorisee(e),
	}


def _negoce_view(character: dict, prop: dict, cat: dict, employes: list) -> dict | None:
	"""Fiche du négociant du bien : capacités dérivées, séances (livres réservées au Lettré)."""
	neg = echanges_cite.negociant_du_bien(employes)
	if not neg:
		return None
	regln = echanges_cite.reglages_negociant(cat)
	now = int(time.time())
	return {
		"id": neg["_id"], "nom": proprietes.nom_personnage(neg),
		**echanges_cite.capacites_negociant(neg, regln),
		"lettre": character.get("voc") == regln.get("vocation_livres", "lettre"),
		"livres_dans_s": echanges_cite._delai_restant(neg, "livres_at", regln, now),
		"formation_dans_s": echanges_cite._delai_restant(neg, "formation_at", regln, now),
		"formation_cout": echanges_cite.cout_formation(neg, regln),
		"seance_xp": echanges_cite.gain_seance(neg, regln),
		"achats": proprietes.effet_actif(prop, cat, employes, "achats_cite"),
	}


def categorie_label(categorie: str) -> str:
	"""« grand_laboratoire_alchimique » → « Grand laboratoire alchimique » : les catégories de
	boutique n'ont pas de libellé en base, c'est leur identifiant qui fait foi."""
	return (categorie or "").replace("_", " ").capitalize()


# ── Préludes d'accès ─────────────────────────────────────────────────────────────

def _personnage(current_user: dict) -> dict:
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	return character


def _ici(current_user: dict) -> tuple[dict, dict, dict, str]:
	"""(personnage, propriété, catalogue, rôle) : il faut être DANS la propriété. La
	location est périmée au passage (paresseux)."""
	character = _personnage(current_user)
	prop = get_doc(character.get("lieu", ""))
	if not prop or not proprietes.est_propriete(prop):
		raise HTTPException(status_code=403, detail="Vous n'êtes dans aucune propriété.")
	if proprietes.traiter_expiration_location(prop):
		save_doc(prop)
	role = proprietes.role_de(character, prop)
	if not role:
		raise HTTPException(status_code=403, detail=proprietes.acces_propriete(character, prop)[1])
	return character, prop, proprietes.catalogue(get_doc), role


def _exiger(role: str, *attendus) -> None:
	if role not in attendus:
		raise HTTPException(status_code=403, detail="Seul le propriétaire peut faire cela.")


def _reprises(character: dict, cat: dict) -> list:
	"""Chambres délaissées au-delà du délai de grâce : reprises (coffre perdu) au passage."""
	return proprietes.appliquer_reprises(character, cat, get_doc, save_doc, delete_doc)


def _sauver(*docs) -> None:
	"""Sauve dans l'ordre donné ; le DERNIER est l'autoritatif (409 sur conflit). Les
	précédents aussi : un échec avant le principal n'a encore rien engagé."""
	for d in docs:
		if save_doc(d) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")


# ── Acquisition ──────────────────────────────────────────────────────────────────

@proprietes_router.get("/proprietes/offre")
async def offre(current_user: Annotated[dict, Depends(get_current_user)]):
	character = _personnage(current_user)
	lieu_doc = get_doc(character.get("lieu", "")) or {}
	cat = proprietes.catalogue(get_doc)
	reprises = _reprises(character, cat)
	payload = _payload_offre(character, lieu_doc, cat)
	if not payload["types"] and not payload["location"]:
		raise HTTPException(status_code=403, detail="Aucune propriété à acquérir ici.")
	payload["chambres_reprises"] = reprises
	if reprises:                                   # leur porte vient de disparaître
		payload["links"] = get_lieu_links(current_user)
	return payload


@proprietes_router.post("/proprietes/acheter")
async def acheter(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Achète une propriété du type proposé par la zone habitable de CETTE case. La
	propriété naît à l'achat, avec sa connexion depuis cette case (visible de tous)."""
	character = _personnage(current_user)
	# Banc de quête : un bien acquis met une porte neuve sur la carte de tous les joueurs.
	if banc_test.est_test(character):
		raise HTTPException(status_code=403, detail=banc_test.REFUS_MONDE_PARTAGE)
	lieu_doc = get_doc(character.get("lieu", "")) or {}
	cat = proprietes.catalogue(get_doc)
	type_id = body.get("type")
	if not type_id or type_id not in proprietes.types_achetables_ici(
			lieu_doc, character.get("position"), get_doc):
		raise HTTPException(status_code=403, detail="Ce type de propriété ne s'acquiert pas ici.")
	tdef = proprietes.type_def(cat, type_id)
	if not tdef:
		raise HTTPException(status_code=404, detail="Type de propriété inconnu.")
	# Recalculé ici, jamais lu du client : voisinage marchand + biens déjà sur la case.
	prix = proprietes.prix_achat(tdef, cat, _voisinage_ici(character, lieu_doc, cat),
								 renom.remise(character, lieu_doc, get_doc, find_docs))["prix"]
	if money_to_cuivre(character) < prix:
		raise HTTPException(status_code=409, detail="Vous n'avez pas de quoi payer ce bien.")

	pos = character.get("position") or {}
	prop = proprietes.creer_propriete(
		tdef, lieu_doc.get("_id"),
		{"lieu": lieu_doc.get("_id"), "pos": [pos.get("x", 0), pos.get("y", 0)]},
		character, proprietes.MODE_ACHAT)
	lien = proprietes.creer_lien(prop)
	if debit_character(character, prix) is None:
		raise HTTPException(status_code=409, detail="Fonds insuffisants.")
	proprietes.acquerir(character, prop, prix)
	_sauver(prop, lien, character)

	payload = _payload_offre(character, lieu_doc, cat)
	payload["achetee"] = _resume(prop, cat, character)
	# La porte vient de naître sur cette case : la liste des lieux la montre sans F5.
	payload["links"] = get_lieu_links(current_user)
	return payload


@proprietes_router.post("/proprietes/louer")
async def louer(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Loue (ou prolonge) une chambre dans CETTE auberge. Relouer réactive la même
	chambre : ses affaires y sont restées, rien n'est recréé."""
	character = _personnage(current_user)
	# Banc de quête : un bien acquis met une porte neuve sur la carte de tous les joueurs.
	if banc_test.est_test(character):
		raise HTTPException(status_code=403, detail=banc_test.REFUS_MONDE_PARTAGE)
	lieu_doc = get_doc(character.get("lieu", "")) or {}
	if not auberge.lieu_est_taverne(lieu_doc):
		raise HTTPException(status_code=403, detail="On ne loue de chambre qu'à l'auberge.")
	cat = proprietes.catalogue(get_doc)
	tdef = _type_location(cat)
	if not tdef:
		raise HTTPException(status_code=404, detail="Aucune chambre à louer.")
	# Avant `chambre_louee_ici` : une chambre reprise ne se prolonge pas, on en loue une neuve.
	reprises = _reprises(character, cat)
	loc = proprietes.location_de(tdef)
	loyer = _loyer(loc, renom.remise(character, lieu_doc, get_doc, find_docs))
	if money_to_cuivre(character) < loyer:
		raise HTTPException(status_code=409, detail="Vous n'avez pas de quoi payer la chambre.")

	prop = proprietes.chambre_louee_ici(character, lieu_doc.get("_id"), get_doc)
	nouveaux = []
	if prop is None:
		pos = character.get("position") or {}
		prop = proprietes.creer_propriete(
			tdef, lieu_doc.get("lieu_parent"),
			{"lieu": lieu_doc.get("_id"), "pos": [pos.get("x", 0), pos.get("y", 0)]},
			character, proprietes.MODE_LOCATION)
		prop["expire_at"] = 0
		nouveaux.append(proprietes.creer_lien(prop))
		proprietes.acquerir(character, prop, loyer)
	proprietes.prolonger_location(prop, loc["duree_s"])
	if debit_character(character, loyer) is None:
		raise HTTPException(status_code=409, detail="Fonds insuffisants.")
	_sauver(prop, *nouveaux, character)

	payload = _payload_offre(character, lieu_doc, cat)
	payload["louee"] = _resume(prop, cat, character)
	payload["chambres_reprises"] = reprises
	# Première location : la porte de la chambre vient de naître (cf. `acheter`).
	payload["links"] = get_lieu_links(current_user)
	return payload


# ── Dans la propriété ────────────────────────────────────────────────────────────

@proprietes_router.get("/proprietes/ici")
async def ici(current_user: Annotated[dict, Depends(get_current_user)]):
	character, prop, cat, role = _ici(current_user)
	return _payload_ici(character, prop, cat, role)


@proprietes_router.post("/proprietes/occuper")
async def occuper(current_user: Annotated[dict, Depends(get_current_user)]):
	character, prop, cat, role = _ici(current_user)
	ok, raison = proprietes.occuper(character, prop)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(character)
	return _payload_ici(character, prop, cat, role)


@proprietes_router.post("/proprietes/quitter")
async def quitter(current_user: Annotated[dict, Depends(get_current_user)]):
	character, prop, cat, role = _ici(current_user)
	ok, raison = proprietes.quitter(character, prop)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(character)
	return _payload_ici(character, prop, cat, role)


def _ceder(current_user: dict, statut: str) -> dict:
	"""Vente ou abandon : le bien quitte le joueur AVEC ses aménagements, son lien est
	supprimé, et le personnage ressort sur la case d'origine (il ne peut pas rester dans
	un lieu qui n'a plus de porte)."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	employes = proprietes.employes_effectifs(prop, get_doc)
	ok, raison = proprietes.peut_ceder(prop, employes)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	tdef = proprietes.type_def(cat, prop.get("type_propriete")) or {}
	gain = 0
	if statut == proprietes.VENDUE:
		ok, raison = proprietes.revente_autorisee(
			tdef, get_doc(prop.get("lieu_parent")) if prop.get("lieu_parent") else None)
		if not ok:
			raise HTTPException(status_code=409, detail=raison)
		gain = proprietes.prix_revente(tdef, prop, cat)
		credit_character(character, gain)
	proprietes.ceder(character, prop, statut, employes)
	origine = prop.get("origine") or {}
	opos = origine.get("pos") or [0, 0]
	character["lieu"] = origine.get("lieu") or character.get("cite")
	character["position"] = {"x": opos[0], "y": opos[1]}
	_sauver(prop, character)
	for e in employes:
		save_doc(e)                                # best-effort, comme un congédiement
	lien = get_doc(prop.get("lien", "")) if prop.get("lien") else None
	if lien:
		delete_doc(lien)
	return {"sortie": True, "gain": gain, "statut": statut, "label": prop.get("label", ""),
			"purse": cuivre_to_purse(money_to_cuivre(character))}


@proprietes_router.post("/proprietes/vendre")
async def vendre(current_user: Annotated[dict, Depends(get_current_user)]):
	return _ceder(current_user, proprietes.VENDUE)


@proprietes_router.post("/proprietes/abandonner")
async def abandonner(current_user: Annotated[dict, Depends(get_current_user)]):
	return _ceder(current_user, proprietes.ABANDONNEE)


@proprietes_router.post("/proprietes/installer")
async def installer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	am_id = body.get("amenagement")
	ok, raison = proprietes.peut_installer(prop, cat, am_id)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	cout = int((proprietes.amenagement_def(cat, am_id) or {}).get("cout_cuivre") or 0)
	if debit_character(character, cout) is None:
		raise HTTPException(status_code=409, detail="Vous n'avez pas de quoi payer cet aménagement.")
	proprietes.installer(prop, am_id)
	_sauver(prop, character)
	return _payload_ici(character, prop, cat, role)


@proprietes_router.post("/proprietes/image")
async def changer_image(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Le propriétaire change l'image de son bien, à tout moment, parmi celles de son type."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	if prop.get("mode") != proprietes.MODE_ACHAT:
		raise HTTPException(status_code=403, detail="Une chambre louée garde son image.")
	tdef = proprietes.type_def(cat, prop.get("type_propriete")) or {}
	ok, raison = proprietes.changer_image(prop, tdef, _fichiers_images(), _regions(), body.get("image"))
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(prop)
	return _payload_ici(character, prop, cat, role)


@proprietes_router.get("/proprietes/embauche")
async def embauche(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Tableau d'embauche (propriétaire) : un candidat par poste libre, renouvelé
	paresseusement comme un tableau de recrues."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	employes = proprietes.employes_effectifs(prop, get_doc)
	if proprietes.rafraichir_candidats(prop, cat, employes, get_doc, recrutement.portraits_disponibles(),
									   portraits_personnel=proprietes.portraits_personnel_disponibles()):
		save_doc(prop)
	return _payload_embauche(character, prop, cat, employes)


def _payload_embauche(character: dict, prop: dict, cat: dict, employes: list, extra=None) -> dict:
	caps = proprietes.capacites(prop, cat)
	complet = len(employes) >= caps["personnel_max"]

	def carte(c):
		route, _ = escorte.image_protege(c.get("portrait", ""))
		mdef = proprietes.metier_def(cat, c.get("metier")) or {}
		return {
			"id": c["id"], "prenom": c.get("prenom", ""), "nom": c.get("nom", ""),
			"race": c.get("race", ""), "sex": c.get("sex", ""),
			"image": c.get("portrait", ""), "image_base": route,
			"metier_label": mdef.get("label", c.get("metier", "")),
			"poste_nom": (proprietes.amenagement_def(cat, c.get("amenagement")) or {}).get("nom", ""),
			"categorie_label": categorie_label(c.get("categorie", "")) if c.get("categorie") else "",
			"grande": c.get("categorie") in (proprietes.character_stats.LIEU_CATEGORIES_FUSION or {}),
			"cout": int(c.get("cout") or 0),
		}
	payload = {
		"candidats": [carte(c) for c in prop.get("candidats") or []],
		"employes": [_employe_view(cat, e) for e in employes],
		"personnel": len(employes), "personnel_max": caps["personnel_max"], "complet": complet,
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		# Lignes 🏷️/💰 de la sidebar (le tableau d'embauche est réservé au propriétaire).
		"sidebar": proprietes.vue_sidebar(prop, cat, employes, proprietes.PROPRIETAIRE),
	}
	if extra:
		payload.update(extra)
	return payload


@proprietes_router.post("/proprietes/engager")
async def engager(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Embauche un candidat du tableau : il devient un `employe:*` de CETTE propriété."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	candidat = proprietes.candidat_par_id(prop, body.get("candidat_id"))
	if candidat is None:
		raise HTTPException(status_code=404, detail="Ce candidat n'est plus disponible.")
	employes = proprietes.employes_effectifs(prop, get_doc)
	ok, raison = proprietes.peut_engager(prop, cat, employes, candidat.get("metier"), candidat.get("amenagement"))
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	if debit_character(character, int(candidat.get("cout") or 0)) is None:
		raise HTTPException(status_code=409, detail="Vous n'avez pas de quoi engager ce personnel.")
	employe = proprietes.creer_employe(prop, candidat, character)
	proprietes.engager(prop, employe)
	proprietes.retirer_candidat(prop, candidat["id"])
	employes.append(employe)
	proprietes.rafraichir_candidats(prop, cat, employes, get_doc, recrutement.portraits_disponibles(),   # poste pourvu : candidats rivaux retirés
									portraits_personnel=proprietes.portraits_personnel_disponibles())
	_sauver(employe, prop, character)
	mdef = proprietes.metier_def(cat, employe["metier"]) or {}
	return _payload_embauche(character, prop, cat, employes,
							 {"engage": f"{proprietes.nom_personnage(employe)} ({mdef.get('label', employe['metier'])})"})


@proprietes_router.post("/proprietes/renvoyer")
async def renvoyer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	employe = next((e for e in proprietes.employes_effectifs(prop, get_doc)
					if e.get("_id") == body.get("employe_id")), None)
	if employe is None:
		raise HTTPException(status_code=404, detail="Cet employé ne travaille pas ici.")
	if int(employe.get("caisse_cuivre") or 0):
		raise HTTPException(status_code=409, detail="Relevez d'abord sa caisse.")
	proprietes.renvoyer(prop, employe)
	_sauver(prop)
	save_doc(employe)
	return _payload_ici(character, prop, cat, role)


def _employe_ici(prop: dict, employe_id) -> dict:
	employe = next((e for e in proprietes.employes_effectifs(prop, get_doc)
					if e.get("_id") == employe_id), None)
	if employe is None:
		raise HTTPException(status_code=404, detail="Cet employé ne travaille pas ici.")
	return employe


@proprietes_router.post("/proprietes/employe/vente")
async def employe_vente(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Clic sur la carte d'un PNJ producteur : le propriétaire autorise ou interdit sa vente
	automatique (boutiques de la cité, crieur). Les visiteurs peuvent toujours lui acheter."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	employe = _employe_ici(prop, body.get("employe_id"))
	if not proprietes.est_atelier(employe):
		raise HTTPException(status_code=409, detail="Ce PNJ ne vend rien.")
	employe["vente_cite"] = bool(body.get("autorisee"))
	_sauver(employe)
	return _payload_ici(character, prop, cat, role)


@proprietes_router.post("/proprietes/negociant/livres")
async def negociant_livres(current_user: Annotated[dict, Depends(get_current_user)]):
	"""« 📒 Tenir les livres » : le propriétaire Lettré fait progresser son négociant."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	neg = echanges_cite.negociant_du_bien(proprietes.employes_effectifs(prop, get_doc))
	if not neg:
		raise HTTPException(status_code=409, detail="Il n'y a pas de négociant ici.")
	ok, raison, pts = echanges_cite.tenir_les_livres(character, neg, echanges_cite.reglages_negociant(cat))
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(neg)
	return _payload_ici(character, prop, cat, role, {"negoce_xp_gagne": pts})


@proprietes_router.post("/proprietes/negociant/former")
async def negociant_former(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Formation payée du négociant : prix calculé AVANT la séance, débité si elle a lieu."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	neg = echanges_cite.negociant_du_bien(proprietes.employes_effectifs(prop, get_doc))
	if not neg:
		raise HTTPException(status_code=409, detail="Il n'y a pas de négociant ici.")
	regln = echanges_cite.reglages_negociant(cat)
	cout = echanges_cite.cout_formation(neg, regln)
	if cout > money_to_cuivre(character):
		raise HTTPException(status_code=409, detail="Vous n'avez pas de quoi payer la formation.")
	ok, raison, pts = echanges_cite.former(neg, regln)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	debit_character(character, cout)
	_sauver(neg, character)
	return _payload_ici(character, prop, cat, role, {"negoce_xp_gagne": pts, "formation_payee": cout})


def _compagnon(aventurier_id) -> dict:
	av = get_doc(aventurier_id) if aventurier_id else None
	if not av or av.get("type") != "aventurier":
		raise HTTPException(status_code=404, detail="Compagnon introuvable.")
	return av


@proprietes_router.post("/proprietes/heberger")
async def heberger(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	av = _compagnon(body.get("aventurier_id"))
	ok, raison = proprietes.heberger(character, prop, cat, av)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(prop, character)
	save_doc(av)
	return _payload_ici(character, prop, cat, role)


@proprietes_router.post("/proprietes/reprendre")
async def reprendre(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	av = _compagnon(body.get("aventurier_id"))
	ok, raison = proprietes.reprendre(character, prop, av, get_doc)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(prop, character)
	save_doc(av)
	return _payload_ici(character, prop, cat, role)


# ── Coffre et ateliers : l'inventaire du lieu, présenté comme celui du groupe ─────

def _payload_coffre(character: dict, prop: dict, cat: dict, role: str, employes: list | None = None,
					extra: dict | None = None) -> dict:
	"""Deux colonnes, comme `GET /api/groupe` : à gauche le sac du personnage (`principal`)
	ou d'un de ses PORTEURS (`porteurs` : compagnons puis montures, mêmes sacs que
	`/groupe`), à droite le COFFRE puis chaque atelier (matières confiées, rayon, caisse)."""
	if employes is None:
		employes = proprietes.employes_effectifs(prop, get_doc)
	gardien = proprietes.gardien_present(prop, cat, employes)
	coffre_visible = (role in (proprietes.PROPRIETAIRE, proprietes.LOCATAIRE, proprietes.ANCIEN_LOCATAIRE)
					  or proprietes.peut_retirer(role, prop, gardien)[0])
	gere = role == proprietes.PROPRIETAIRE
	ateliers = []
	for e in employes:
		if not proprietes.est_atelier(e):
			continue
		ateliers.append(dict(_employe_view(cat, e),
			matieres=[{"cle": k, "qty": int(q)} for k, q in sorted((e.get("stock_matieres") or {}).items()) if int(q) > 0] if gere else [],
			produits=[{"item_id": r["item_id"], "nom": (resolve_item_ref(r["item_id"]) or {}).get("nom", r["item_id"]),
					   "qty": int(r.get("qty") or 0)} for r in e.get("stock_vente") or []] if gere else [],
			caisse=int(e.get("caisse_cuivre") or 0) if (gere or not gardien) else None))
	payload = {
		"role": role,
		"gardien": gardien,
		"principal": _inventory_payload(character),
		"porteurs": sacs_groupe.porteurs_payload(character, get_doc, resolve_item_ref),
		"coffre": {
			"visible": coffre_visible,
			"depot": role in (proprietes.PROPRIETAIRE, proprietes.LOCATAIRE),
			"charge": proprietes.poids_coffre(prop),
			"charge_max": proprietes.capacites(prop, cat)["stockage_kg"],
			# Ordre alphabétique (sans accents ni casse) ; `idx` garde la position réelle dans le coffre.
			"inventaire": sorted(
				(dict(d, idx=i) for i, r in enumerate(prop.get("coffre") or [])
				 if (d := resolve_item_ref(r))),
				key=lambda d: unicodedata.normalize("NFD", str(d.get("nom") or "")).encode("ascii", "ignore").decode().lower(),
			) if coffre_visible else [],
			# Contenants rangés ici, ouvrables sur place (colonne de droite).
			"contenants": sacs_groupe.contenants_rangement(prop.get("coffre"), get_doc, resolve_item_ref,
														   int(time.time())) if coffre_visible else [],
		},
		"ateliers": ateliers,
		# Contenu des contenants OUVERTS de chaque sac, par id de porteur ("" = le vôtre) : un
		# contenant est un porteur de plus pour CONFIER à un marchand (utils/contenants.py).
		# `index` = position du contenant dans le sac ; `idx` de chaque objet = dans le contenu.
		"contenants": _contenants_sacs(character) if gere else {},
		# Contenants de vos sacs comme SAC DE GAUCHE à part entière (comme au panneau 👥) :
		# déposer au coffre, en prendre, confier ou reprendre directement, sans rien sortir.
		"sacs_contenants": _sacs_contenants(character),
		"caisse_totale": sum(int(e.get("caisse_cuivre") or 0) for e in employes),
		"caisse_accessible": gere or (role == proprietes.VISITEUR and not gardien
									  and prop.get("mode") == proprietes.MODE_ACHAT),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
	}
	# Bibliothèque chez soi : les grimoires du coffre comptent pour apprendre — un dépôt ou un
	# retrait change « 📖 Apprendre » de la fiche (Convention §10 ; `_appliquerFiche` ne
	# l'applique qu'à la fiche de son `id`).
	if gere and proprietes.effet_actif(prop, cat, employes, "grimoires_coffre"):
		payload["fiche"] = fiche_util.fiche_resync(character, get_doc, find_docs)
	if extra:
		payload.update(extra)
	return payload


def _contenants_sacs(character: dict) -> dict:
	sacs = [character] + recrutement.porteurs_effectifs(character, get_doc)
	out = {}
	for v in contenants.sacs_ouverts(sacs, get_doc, int(time.time())):
		c = v[contenants.CLE_VIRTUEL]
		cle = "" if c["porteur"] is character else c["porteur"].get("_id")
		out.setdefault(cle, []).append({
			"index": c["index"], "item_id": item_ref_id(c["ref"]),
			"nom": v["nom"], "icon": (c["doc"] or {}).get("icon") or "👜",
			"contenu": [dict(d, idx=j) for j, r in enumerate(v["inventaire"]) if (d := resolve_item_ref(r))],
		})
	return out


def _sacs_contenants(character: dict) -> list:
	return sacs_groupe.sacs_contenants(character, get_doc, resolve_item_ref, int(time.time()))


def _contenant_vise(porteur: dict, body: dict) -> tuple[int | None, dict | None]:
	"""(position, doc) du contenant DESTINATAIRE adressé dans ce sac ; (None, None) sans
	adresse ; 404 si l'adresse ne désigne plus un contenant."""
	pos_c, doc_c, introuvable = sacs_groupe.contenant_vise(porteur, body, get_doc)
	if introuvable:
		raise HTTPException(status_code=404, detail="Contenant introuvable dans ce sac.")
	return pos_c, doc_c


def _porteur(character: dict, compagnon_id) -> dict:
	"""Le sac visé (`sacs_groupe.porteur_vise`) ; 403 hors du groupe."""
	p = sacs_groupe.porteur_vise(character, compagnon_id, get_doc)
	if p is None:
		raise HTTPException(status_code=403, detail="Ce porteur ne fait pas partie de votre groupe.")
	return p


@proprietes_router.get("/proprietes/coffre")
async def coffre(current_user: Annotated[dict, Depends(get_current_user)]):
	character, prop, cat, role = _ici(current_user)
	return _payload_coffre(character, prop, cat, role)


@proprietes_router.post("/proprietes/coffre/transferer")
async def coffre_transferer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Sac ↔ coffre. `vers_coffre` : propriétaire ou locataire, borné par le stockage dérivé.
	`vers_principal` : ses affaires, ou un VISITEUR chez un propriétaire sans gardien — le vol
	(`vol: true`). Le sac est celui du personnage, ou d'un de ses porteurs (compagnon ou
	monture) si le corps porte un `compagnon_id` ; le RÔLE reste celui du personnage.
	`index_contenant`/`item_id_contenant` : un CONTENANT de ce sac en est la source
	(`vers_coffre`, marée haute) ou le destinataire (`vers_principal`, marée basse comprise,
	borné par sa capacité, jamais un contenant dedans) — utils/contenants.py.
	`index_rangement`/`item_id_rangement` : côté coffre, un CONTENANT rangé dedans remplace le
	coffre (mêmes droits, vol compris) — utils/sacs_groupe.py."""
	character, prop, cat, role = _ici(current_user)
	porteur = _porteur(character, body.get("compagnon_id"))
	sens = body.get("sens")
	if sens == "vers_coffre":
		refs, ref_c, refus = contenants.sac_vise(porteur, body.get("index_contenant"),
												 body.get("item_id_contenant"), get_doc, int(time.time()))
		if refus:
			raise HTTPException(status_code=refus[0], detail=refus[1])
		pos = proprietes.localiser(refs, body.get("index"), body.get("item_id"))
		if pos is None:
			raise HTTPException(status_code=404, detail="Objet absent de l'inventaire.")
		dedans = sacs_groupe.dans_contenant_rangement(body)
		ok, raison = proprietes.peut_deposer(role, prop, cat, refs[pos], dedans)
		if ok and dedans:
			ok, raison = sacs_groupe.deposer_dans_rangement(prop.get("coffre") or [], body, refs, pos, get_doc)
		if not ok:
			raise HTTPException(status_code=409, detail=raison)
		if dedans:
			contenants.nettoyer(ref_c)
		elif ref_c is None:
			proprietes.deposer(porteur, prop, pos)
		else:
			prop.setdefault("coffre", []).append(refs.pop(pos))
			contenants.nettoyer(ref_c)
		_sauver(prop, porteur)
		return _payload_coffre(character, prop, cat, role)
	if sens != "vers_principal":
		raise HTTPException(status_code=422, detail="Sens de transfert inconnu.")
	employes = proprietes.employes_effectifs(prop, get_doc)
	ok, raison = proprietes.peut_retirer(role, prop, proprietes.gardien_present(prop, cat, employes))
	if not ok:
		raise HTTPException(status_code=403, detail=raison)
	refs, ref_r, refus = sacs_groupe.source_rangement(prop.get("coffre") or [], body, get_doc, int(time.time()))
	if refus:
		raise HTTPException(status_code=refus[0], detail=refus[1])
	pos = proprietes.localiser(refs, body.get("index"), body.get("item_id"))
	if pos is None:
		raise HTTPException(status_code=404, detail="Cet objet n'est plus dans le rangement.")
	pos_c, doc_c = _contenant_vise(porteur, body)
	if pos_c is not None:
		ok, raison = contenants.peut_ranger(porteur["inventaire"][pos_c], doc_c, refs[pos],
											resolve_item_ref(refs[pos]) or {})
		if not ok:
			raise HTTPException(status_code=409, detail=raison)
	elif not recrutement.peut_porter(porteur, refs[pos]):
		raise HTTPException(status_code=409, detail="Vous ne pouvez pas porter davantage." if porteur is character
							else recrutement.raison_refus_port(porteur, refs[pos], "Ce porteur"))
	# Dispositifs défensifs : un voleur n'emporte qu'une fraction du coffre par fenêtre.
	limite = proprietes.vol_limite(prop, cat, employes) if role == proprietes.VISITEUR else None
	ok, raison = proprietes.vol_coffre_autorise(prop, limite, refs[pos])
	if not ok:
		raise HTTPException(status_code=403, detail=raison)
	proprietes.noter_vol_coffre(prop, limite, refs[pos])
	ref = refs.pop(pos)
	contenants.nettoyer(ref_r)
	if pos_c is None:
		porteur.setdefault("inventaire", []).append(ref)
	else:
		contenants.deposer(porteur, pos_c, item_ref_id(porteur["inventaire"][pos_c]), ref, get_doc,
						   controler=False)
	_sauver(prop, porteur)
	return _payload_coffre(character, prop, cat, role, employes, {"vol": role == proprietes.VISITEUR})


@proprietes_router.post("/proprietes/coffre/renommer")
async def coffre_renommer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Nomme un contenant rangé au coffre. Propriétaire ou locataire seulement, jamais un visiteur."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE, proprietes.LOCATAIRE)
	refus = sacs_groupe.renommer_contenant(prop.get("coffre") or [], body, get_doc)
	if refus:
		raise HTTPException(status_code=refus[0], detail=refus[1])
	_sauver(prop)
	return _payload_coffre(character, prop, cat, role)


def _atelier_de(prop: dict, employe_id) -> dict:
	e = next((x for x in proprietes.employes_effectifs(prop, get_doc)
			  if x.get("_id") == employe_id and proprietes.est_atelier(x)), None)
	if e is None:
		raise HTTPException(status_code=404, detail="Ce marchand ne travaille pas ici.")
	return e


@proprietes_router.post("/proprietes/atelier/donner")
async def atelier_donner(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Le propriétaire CONFIE un objet de son sac à un marchand (sans retour : il devient
	matière d'atelier, ou marchandise du rayon s'il est de ceux qu'il produit). Depuis le
	sac d'un porteur (compagnon ou monture) si le corps porte un `compagnon_id`."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	atelier = _atelier_de(prop, body.get("employe_id"))
	porteur = _porteur(character, body.get("compagnon_id"))
	# L'objet peut être RANGÉ dans un contenant du porteur (`index_contenant`/`item_id_contenant`).
	refs, ref_c, refus = contenants.sac_vise(porteur, body.get("index_contenant"),
											 body.get("item_id_contenant"), get_doc, int(time.time()))
	if refus:
		raise HTTPException(status_code=refus[0], detail=refus[1])
	pos = proprietes.localiser(refs, body.get("index"), body.get("item_id"))
	if pos is None:
		raise HTTPException(status_code=404, detail="Objet absent de l'inventaire.")
	item = resolve_item_ref(refs[pos])
	# Un NÉGOCIANT verse au flux du bien ce que ses autres ateliers consomment (utils/negoce).
	flux = proprietes.flux_propriete(prop) if marche_util.est_negociant(atelier) else None
	ok, raison = proprietes.donner(atelier, item or {}, flux,
								   proprietes.cles_utiles_flux(prop, atelier, get_doc) if flux else None,
								   refs[pos])
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	refs.pop(pos)
	contenants.nettoyer(ref_c)
	_sauver(atelier, porteur)
	marche_util.persister_flux(flux, save_doc)  # best-effort, seulement si le pool a bougé
	return _payload_coffre(character, prop, cat, role)


@proprietes_router.post("/proprietes/atelier/reprendre")
async def atelier_reprendre(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Le propriétaire reprend un exemplaire du rayon de son marchand (gratuit), dans son sac
	ou celui d'un porteur (`compagnon_id`), ou dans un CONTENANT de ce sac
	(`index_contenant`/`item_id_contenant` : borné par sa capacité, sans peser)."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	atelier = _atelier_de(prop, body.get("employe_id"))
	porteur = _porteur(character, body.get("compagnon_id"))
	item_id = body.get("item_id")
	item = resolve_item_ref(item_id) if item_id else None
	if not item:
		raise HTTPException(status_code=404, detail="Objet introuvable.")
	poids = tirer_poids(item)
	pmin, pmax = poids_bounds(item)
	ref = {"item": item_id, "poids": poids} if pmax > pmin else item_id
	pos_c, doc_c = _contenant_vise(porteur, body)
	if pos_c is not None:
		ok, raison = contenants.peut_ranger(porteur["inventaire"][pos_c], doc_c, ref, item)
		if not ok:
			raise HTTPException(status_code=409, detail=raison)
	elif not recrutement.peut_porter(porteur, ref):
		raise HTTPException(status_code=409, detail="Vous ne pouvez pas porter davantage." if porteur is character
							else recrutement.raison_refus_port(porteur, ref, "Ce porteur"))
	if not proprietes.reprendre_produit(atelier, item_id):
		raise HTTPException(status_code=404, detail="Ce produit n'est plus en rayon.")
	if pos_c is None:
		porteur.setdefault("inventaire", []).append(ref)
	else:
		contenants.deposer(porteur, pos_c, item_ref_id(porteur["inventaire"][pos_c]), ref, get_doc,
						   controler=False)
	_sauver(atelier, porteur)
	return _payload_coffre(character, prop, cat, role)


@proprietes_router.post("/proprietes/atelier/choisir")
async def atelier_choisir(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Tout visiteur s'adresse à un marchand : `atelier_courant` (TRANSITOIRE, vidé au premier
	déplacement) désigne le « lieu » que le marché et les commandes traiteront."""
	character, prop, cat, role = _ici(current_user)
	atelier = _atelier_de(prop, body.get("employe_id"))
	character["atelier_courant"] = atelier["_id"]
	_sauver(character)
	return {
		**_employe_view(cat, atelier),
		"commande": commande_util.lieu_prend_commandes(atelier, get_doc),
		"sur_mesure": commande_util.lieu_fabrique_sur_mesure(atelier),
		# Vente/Achat : pour un visiteur seulement — le maître confie et reprend au 📦 Coffre.
		"echange": role != proprietes.PROPRIETAIRE,
	}


@proprietes_router.post("/proprietes/caisse/relever")
async def caisse_relever(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Le propriétaire relève la caisse de ses marchands. Un VISITEUR la vide aussi quand
	aucun gardien ne veille : c'est un vol (`vol: true`)."""
	character, prop, cat, role = _ici(current_user)
	employes = proprietes.employes_effectifs(prop, get_doc)
	gardien = proprietes.gardien_present(prop, cat, employes)
	if role != proprietes.PROPRIETAIRE and not proprietes.peut_retirer(role, prop, gardien)[0]:
		raise HTTPException(status_code=403, detail="Cette caisse ne vous est pas accessible.")
	ateliers = [e for e in employes if proprietes.est_atelier(e)]
	# Dispositifs défensifs : un voleur n'emporte qu'une part de la caisse, une fois par fenêtre.
	vol = role != proprietes.PROPRIETAIRE
	limite = proprietes.vol_limite(prop, cat, employes) if vol else None
	fraction = proprietes.fraction_caisse_volable(prop, limite)
	total = proprietes.relever_caisse(ateliers, fraction)
	if not total:
		raise HTTPException(status_code=409, detail="La caisse est vide." if fraction else
							"Des dispositifs défensifs gardent la caisse : revenez plus tard.")
	credit_character(character, total)
	# Les caisses d'abord : un échec ensuite perd le relevé plutôt que de le DOUBLER (une
	# caisse restée pleine se relèverait une seconde fois). La fenêtre de vol, avec elles.
	_sauver(*ateliers, *([prop] if limite else []), character)
	return _payload_coffre(character, prop, cat, role, employes,
						   {"releve": total, "vol": role == proprietes.VISITEUR})


# ── Gestes ouverts par les aménagements ──────────────────────────────────────────

@proprietes_router.post("/proprietes/registre/relever")
async def registre_relever(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Table ou bureau : depuis CE bien, le propriétaire relève la caisse des ateliers de tous
	ses biens de la même cité. Caisses sauvées AVANT le personnage (jamais de double relevé)."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	if not proprietes.registre(prop, cat):
		raise HTTPException(status_code=403, detail="Il faut un bureau pour tenir le registre.")
	biens = proprietes.biens_du_registre(character, prop, get_doc)
	# Le temps écoulé d'abord : on relève ce que les ateliers ont gagné jusqu'à cet instant.
	echanges_cite.rattraper_biens(biens, cat, get_doc, find_docs, save_doc)
	ateliers = []
	for bien in biens:
		ateliers += [e for e in proprietes.employes_effectifs(bien, get_doc) if proprietes.est_atelier(e)]
	total = proprietes.relever_caisse(ateliers)
	if not total:
		raise HTTPException(status_code=409, detail="Les caisses sont vides.")
	credit_character(character, total)
	_sauver(*ateliers, character)
	return _payload_ici(character, prop, cat, role, {"releve": total})


@proprietes_router.post("/proprietes/recolter")
async def recolter(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Jardin, terrain privé : le propriétaire récolte, une fois par délai (état sur le bien).
	Dans son sac, sous sa charge maximale — on dépose avant de récolter."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	ok, raison, refs = proprietes.recolter(prop, cat, body.get("amenagement"), get_doc)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	if carried_weight(character) + sum(item_ref_weight(r) for r in refs) > charge_max_of(character):
		raise HTTPException(status_code=409, detail="Trop chargé pour récolter — déposez un objet.")
	character.setdefault("inventaire", []).extend(refs)
	_sauver(prop, character)
	noms = [(resolve_item_ref(r) or {}).get("nom", "?") for r in refs]
	return _payload_ici(character, prop, cat, role,
						{"recolte": noms, "inventaire_payload": _inventory_payload(character)})


def _monture(monture_id) -> dict:
	m = get_doc(monture_id) if monture_id else None
	if not m or not montures.est_monture(m):
		raise HTTPException(status_code=404, detail="Monture introuvable.")
	return m


@proprietes_router.post("/proprietes/ecurie/loger")
async def ecurie_loger(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Laisse une monture à l'écurie du bien : elle ne suit plus le groupe mais RESTE dans le
	plafond du troupeau (`montures.montures_possedees`)."""
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	m = _monture(body.get("monture_id"))
	ok, raison = proprietes.loger_monture(character, prop, cat, m)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(m, prop)
	return _payload_ici(character, prop, cat, role)


@proprietes_router.post("/proprietes/ecurie/reprendre")
async def ecurie_reprendre(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, prop, cat, role = _ici(current_user)
	_exiger(role, proprietes.PROPRIETAIRE)
	m = _monture(body.get("monture_id"))
	ok, raison = proprietes.reprendre_monture(character, prop, m)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	_sauver(prop, m)
	return _payload_ici(character, prop, cat, role)
