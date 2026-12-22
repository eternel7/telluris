# routers/enigmes.py — panneau d'énigme de /play (utils/enigmes.py ; docs/conception_enigmes.md).
#
# Le SERVEUR tranche : la solution ne quitte jamais `utils/enigmes`, le client n'envoie que des
# essais et ne reçoit que `enigmes.vue_client`. L'ouverture se revérifie à CHAQUE requête
# (lieu, prérequis, conditions) : un choix de dialogue `"enigme": "enigme:…"` ne fait que
# demander au client d'ouvrir le panneau, il n'accorde rien.
#
# Les énigmes se jouent sur le personnage PRINCIPAL (aucun `compagnon_id`) : l'état vit sur
# son doc, et les compagnons ne font que commenter.

import time
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException

from db.config import get_doc, save_doc, find_docs
from utils.auth import get_current_user
from utils.characters import get_selected_character, grant_xp
from utils import fiche as fiche_util
from utils.lieux import get_lieu_links
from utils import acces
from utils import enigmes
from utils import escorte
from utils import journal
from utils import recrutement
from utils import indicateurs
from utils import pnj as pnj_util
from utils import quetes
from utils import transport
from routers.pnj import pnjs_presents_resync

enigmes_router = APIRouter()


def _personnage(current_user: dict) -> dict:
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")
	return character


def _enigme_ouverte(character: dict, enigme_id) -> dict:
	"""Doc de l'énigme, ouvrable ICI par ce personnage — sinon 404/403."""
	doc = get_doc(enigme_id) if isinstance(enigme_id, str) and enigme_id.startswith("enigme:") else None
	if not doc or doc.get("type") != "enigme":
		raise HTTPException(status_code=404, detail="Énigme introuvable.")
	ok, motif = enigmes.ouvrable(doc, character,
								 lambda conds: acces.clauses_remplies(character, conds, get_doc))
	if not ok:
		raise HTTPException(status_code=403, detail=motif)
	return doc


def _voix(character: dict) -> list:
	"""Qui peut commenter : les escortés (par prénom), puis les compagnons (par vocation)."""
	voix = [{"prenom": p.get("prenom", ""), "protege": True}
			for p in escorte.proteges_effectifs(character, get_doc)]
	voix += [{"prenom": c.get("prenom", ""), "vocation": c.get("voc")}
			 for c in recrutement.groupe_effectif(character, get_doc)]
	return voix


@enigmes_router.get("/enigme")
def enigme_ouvrir(current_user: Annotated[dict, Depends(get_current_user)], id: str = ""):
	character = _personnage(current_user)
	doc = _enigme_ouverte(character, id)
	return {"enigme": enigmes.vue_client(doc, character),
			"commentaires": enigmes.commentaires(doc, ["ouverture"], _voix(character))}


@enigmes_router.post("/enigme/action")
def enigme_action(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Body {"id", "action", …} — champs propres à l'action (`cle`, `positions`, `gauche`/`droite`,
	`placement`, `actives`/`ancrees`). Un essai FAUX n'est pas une erreur : 200 + remarque."""
	character = _personnage(current_user)
	doc = _enigme_ouverte(character, body.get("id"))
	deja = enigmes.est_resolue(character, doc["_id"])
	try:
		resultat = enigmes.agir(doc, character, str(body.get("action") or ""), body, int(time.time()))
	except enigmes.EssaiInvalide as exc:
		raise HTTPException(status_code=422, detail=str(exc))
	# XP de résolution (10 du premier coup, 5 du deuxième, rien ensuite — enigmes.pex_resolution).
	gain_xp = grant_xp(character, resultat["pex"]) if resultat.get("pex") else None
	# PNJ conditionnés par CETTE énigme : tirés maintenant, sans attendre de ressortir (le Púca
	# dans l'alcôve des cinq arches) — avant la sauvegarde, `pnj_present` étant persisté.
	if resultat["resolue"] and not deja:
		quetes.maj_progress_enigme(character, doc["_id"])
		pnj_util.tirage_appoint_enigme(
			character, get_doc(character.get("lieu", "")) or {}, doc["_id"],
			marchand_fn=transport.entree_marchand,
			condition_fn=lambda conds: acces.clauses_remplies(character, conds, get_doc))
	# Déjà résolue : rien ne bouge, sauf une note prise en réexaminant une déduction.
	if (not deja or resultat.get("note_ajoutee")) and save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	reponse = {
		"enigme": enigmes.vue_client(doc, character),
		"resultat": resultat,
		"commentaires": enigmes.commentaires(doc, resultat["evenements"], _voix(character)),
		# Onglet 📖 resynchronisé : ses notes 🧩 viennent de bouger (convention 10).
		"journal": journal.journal_payload(character, get_doc),
	}
	if resultat["resolue"] and not deja:
		# Tout ce que /play a rendu et qui peut dépendre de `enigme_resolue` (prérequis, accès,
		# conditions d'entrée PNJ ou de choix) est resynchronisé — la page n'est pas rechargée
		# (convention 10) : portes et marques de lieux, énigmes à bouton, lignes 🗣.
		# Onglet 📜 : une affaire d'influence peut attendre cette résolution.
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		reponse["links"] = get_lieu_links(current_user)
		reponse["lieux_marques"] = indicateurs.marques_lieux(character)
		reponse["enigmes_ici"] = enigmes.enigmes_du_lieu(
			find_docs({"type": "enigme"}), character,
			lambda conds: acces.clauses_remplies(character, conds, get_doc))
		reponse.update(pnjs_presents_resync(character))
	if gain_xp:
		reponse["xp"] = gain_xp
		reponse["fiche"] = fiche_util.fiche_resync(character, get_doc, find_docs)
	return reponse
