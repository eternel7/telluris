# routers/banc_test.py
# Banc de quête 🧪 — routes d'administration (logique : utils/banc_test.py, aperçu des
# dialogues : utils/apercu_dialogue.py).
#
#   /api/banc/personnages, /cloner, /instantane, /restaurer, /supprimer, /jouer : gestion des personnages
#     de test depuis /admin (un administrateur, ses PROPRES personnages).
#   /api/banc/etat, /aller, /avancer, /horloge, /condition, /victoire : raccourcis du panneau 🧪
#     de /play et du bouton 🏆 de /combat — SOUS LA GARDE `banc_test.actif` (admin ET
#     personnage de test sélectionné), 403 sinon.
#   /admin/dialogues/apercu : aperçu pas à pas d'un arbre de dialogue (n'écrit rien).
#
# ⚠️ `def` et non `async def` : accès base synchrone (cf. telluris-db § Endpoints hors de la boucle).

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException

from db.config import delete_doc, find_docs, get_doc, save_doc
from routers.user import _effets_arrivee
from utils import apercu_dialogue
from utils import banc_test
from utils import quetes
from utils import traversee as traversee_util
from utils.auth import get_current_user
from utils.characters import get_selected_character, lieu_label
from utils.combat import finalize_combat
from utils.focalisation import effacer_si_objectif_atteint
from utils.recrutement import RANGS

banc_router = APIRouter()


def _admin(current_user: dict) -> dict:
	if not banc_test.est_admin(current_user):
		raise HTTPException(status_code=403, detail="Réservé aux administrateurs.")
	return current_user


def _test_courant(current_user: dict) -> dict:
	"""Le personnage sélectionné, s'il est un personnage de test de cet administrateur."""
	_admin(current_user)
	character = get_selected_character(current_user)
	if not banc_test.actif(current_user, character):
		raise HTTPException(status_code=403, detail="Banc de test : sélectionnez un personnage de test.")
	return character


def _sauver(doc: dict) -> None:
	if save_doc(doc) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")


def _lieu_txt(character: dict) -> str:
	lid = character.get("lieu", "")
	return lieu_label(get_doc(lid), lid) if lid else ""


def _combat_actif(character: dict) -> dict | None:
	return next(iter(find_docs({"type": "combat", "character_id": character["_id"],
								"status": "active"}) or []), None)


def _quete(character: dict, quete_id) -> dict:
	q = quetes.quete_active(character, str(quete_id or ""))
	if not q:
		raise HTTPException(status_code=404, detail="Quête active introuvable.")
	return q


# ── Personnages de test (/admin) ───────────────────────────────────────────────

def _personnages(current_user: dict) -> list:
	selection = (get_doc(current_user["_id"]) or {}).get("selected_character")
	persos = find_docs({"type": "character", "user_id": current_user["_id"]}) or []
	return [{
		"id": c["_id"],
		"nom": f"{c.get('prenom', '')} {c.get('nom', '')}".strip(),
		"test": banc_test.est_test(c),
		"source": c.get(banc_test.CHAMP_SOURCE),
		"instantane": isinstance(c.get(banc_test.CHAMP_INSTANTANE), dict),
		"selectionne": c["_id"] == selection,
	} for c in sorted(persos, key=lambda c: (not banc_test.est_test(c), c.get("prenom", "")))]


def _perso_admin(current_user: dict, body: dict, test_requis: bool) -> dict:
	_admin(current_user)
	c = get_doc(str(body.get("character_id") or ""))
	if not c or c.get("type") != "character" or c.get("user_id") != current_user["_id"]:
		raise HTTPException(status_code=404, detail="Personnage introuvable.")
	if test_requis and not banc_test.est_test(c):
		raise HTTPException(status_code=403, detail="Ce n'est pas un personnage de test.")
	return c


@banc_router.get("/api/banc/personnages")
def banc_personnages(current_user: Annotated[dict, Depends(get_current_user)]):
	_admin(current_user)
	return {"personnages": _personnages(current_user)}


@banc_router.post("/api/banc/cloner")
def banc_cloner(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	source = _perso_admin(current_user, body, test_requis=False)
	clone = banc_test.cloner(source, f"character:{current_user['_id']}_{uuid.uuid4()}")
	banc_test.journaliser(clone, f"Clone de test de {source.get('prenom', '')} {source.get('nom', '')}".strip(),
						  _lieu_txt(clone))
	banc_test.prendre_instantane(clone)
	_sauver(clone)
	return {"personnages": _personnages(current_user), "clone": clone["_id"]}


@banc_router.post("/api/banc/instantane")
def banc_instantane(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	c = _perso_admin(current_user, body, test_requis=True)
	banc_test.prendre_instantane(c)
	_sauver(c)
	return {"personnages": _personnages(current_user)}


@banc_router.post("/api/banc/restaurer")
def banc_restaurer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	c = _perso_admin(current_user, body, test_requis=True)
	if not banc_test.restaurer(c):
		raise HTTPException(status_code=409, detail="Aucun instantané à restaurer.")
	_sauver(c)
	return {"personnages": _personnages(current_user)}


@banc_router.post("/api/banc/supprimer")
def banc_supprimer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Efface un personnage de test (jamais un vrai : `test_requis`). Les docs créés par lui
	(combats, protégés, biens) restent en base, comme pour Restaurer."""
	c = _perso_admin(current_user, body, test_requis=True)
	delete_doc(c)
	return {"personnages": _personnages(current_user)}


@banc_router.post("/api/banc/jouer")
def banc_jouer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	c = _perso_admin(current_user, body, test_requis=True)
	user = get_doc(current_user["_id"])
	user["selected_character"] = c["_id"]
	_sauver(user)
	return {"url": "/play"}


# ── Raccourcis (/play, /combat) ────────────────────────────────────────────────

@banc_router.get("/api/banc/etat")
def banc_etat(current_user: Annotated[dict, Depends(get_current_user)]):
	character = _test_courant(current_user)
	lieu = get_doc(character.get("lieu", "")) or {}
	combat = _combat_actif(character)
	return {
		"quetes": banc_test.vue_quetes(character, get_doc, find_docs),
		"horloge_h": character.get(banc_test.CHAMP_HORLOGE) or 0,
		"lieu": character.get("lieu"),
		"cite": lieu.get("lieu_parent") or character.get("cite"),
		"rangs_guilde": character.get("rangs_guilde") or {},
		"rangs": list(RANGS),
		"conditions": list(banc_test.CONDITIONS_FORCABLES),
		"combat_id": (combat or {}).get("_id"),
		"instantane": isinstance(character.get(banc_test.CHAMP_INSTANTANE), dict),
	}


@banc_router.post("/api/banc/aller")
def banc_aller(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character = _test_courant(current_user)
	if traversee_util.en_mer(character):
		raise HTTPException(status_code=409, detail="En mer : attendez le débarquement.")
	if _combat_actif(character):
		raise HTTPException(status_code=409, detail="Un combat est en cours.")
	q = _quete(character, body.get("quete_id"))
	dests = banc_test.destinations(character, q, get_doc, find_docs)
	d = next((d for d in dests if d["cle"] == body.get("cle")), None) or (dests[0] if dests else None)
	if not d:
		raise HTTPException(status_code=404, detail="Aucune destination pour cette quête.")
	lieu_doc = get_doc(d["lieu"])
	pos = d["position"] or banc_test.position_d_entree(
		lieu_doc, find_docs({"type": "connection", "nodes": {"$elemMatch": {"lieu": d["lieu"]}}}) or [])
	banc_test.journaliser(character, f"Téléporté — {d['label']} ({q.get('titre', '—')})",
						  lieu_label(lieu_doc, d["lieu"]))
	# ⚠️ L'arrivée RÉELLE (`_effets_arrivee`, partagée avec `move_character`) : visite, rencontre
	# et dépose d'escorte, événement de zone, tour de monde, save — le raccourci saute la route,
	# pas les règles du lieu d'arrivée.
	return _effets_arrivee(character, d["lieu"], pos, lieu_doc)


@banc_router.post("/api/banc/avancer")
def banc_avancer(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character = _test_courant(current_user)
	q = _quete(character, body.get("quete_id"))
	if not banc_test.avancable(q):
		raise HTTPException(status_code=422, detail="Cet objectif ne s'avance pas (déjà atteint, ou à jouer en y allant).")
	avant = quetes.progress_courant(character, q)
	apres = banc_test.avancer(character, q, tout=bool(body.get("tout")))
	effacer_si_objectif_atteint(character)
	banc_test.journaliser(character, f"Objectif avancé {avant} → {apres} ({q.get('titre', '—')})",
						  _lieu_txt(character))
	_sauver(character)
	return {"ok": True, "progress": apres}


@banc_router.post("/api/banc/horloge")
def banc_horloge(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character = _test_courant(current_user)
	try:
		heures = float(body.get("heures"))
	except (TypeError, ValueError):
		raise HTTPException(status_code=422, detail="Nombre d'heures invalide.")
	if not 0 < heures <= 24 * 365:
		raise HTTPException(status_code=422, detail="Entre 0 et 8 760 heures.")
	n = banc_test.vieillir(character, heures)
	banc_test.journaliser(character, f"Horloge avancée de {heures:g} h ({n} échéance(s) déplacée(s))",
						  _lieu_txt(character))
	_sauver(character)
	return {"ok": True, "dates": n, "horloge_h": character.get(banc_test.CHAMP_HORLOGE)}


@banc_router.post("/api/banc/condition")
def banc_condition(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character = _test_courant(current_user)
	try:
		texte = banc_test.forcer_condition(character, str(body.get("cle") or ""), body.get("filtre") or {},
										   bool(body.get("valeur", True)), get_doc, quetes.now_epoch())
	except ValueError as e:
		raise HTTPException(status_code=422, detail=str(e))
	banc_test.journaliser(character, "Condition forcée : " + texte, _lieu_txt(character))
	_sauver(character)
	return {"ok": True, "texte": texte}


@banc_router.post("/api/banc/victoire")
def banc_victoire(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character = _test_courant(current_user)
	combat_doc = get_doc(str(body.get("combat_id") or ""))
	if (not combat_doc or combat_doc.get("type") != "combat"
			or combat_doc.get("user_id") != current_user["_id"]
			or combat_doc.get("character_id") != character["_id"]):
		raise HTTPException(status_code=404, detail="Combat introuvable.")
	# Combat d'implantation : son issue s'écrit sur le doc PARTAGÉ du lieu (`_finalize_colonie`).
	if combat_doc.get("colonie"):
		raise HTTPException(status_code=403, detail=banc_test.REFUS_MONDE_PARTAGE)
	if not banc_test.victoire_immediate(combat_doc):
		raise HTTPException(status_code=409, detail="Ce combat est terminé.")
	# Carnet AVANT la finalisation : `finalize_combat` relit le personnage et le sauve.
	banc_test.journaliser(character, "Combat gagné d'office", _lieu_txt(character))
	_sauver(character)
	_sauver(combat_doc)
	finalize_combat(combat_doc)   # la VRAIE fin de combat : XP, butin, quêtes kill / chasse
	save_doc(combat_doc)          # flag recompense_appliquee
	return {"ok": True}


# ── Aperçu des dialogues (/admin/dialogues) ────────────────────────────────────

@banc_router.post("/admin/dialogues/apercu")
def dialogues_apercu(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	_admin(current_user)
	doc = body.get("doc")
	dialogue = doc.get("dialogue") if isinstance(doc, dict) else None
	if not isinstance(dialogue, dict) or not isinstance(dialogue.get("noeuds"), dict):
		raise HTTPException(status_code=422, detail="Document PNJ sans arbre de dialogue.")
	noeud = body.get("noeud")
	try:
		return apercu_dialogue.apercu(doc, str(noeud) if noeud else None, body.get("etat"))
	except (AttributeError, TypeError, ValueError, KeyError):
		# Un arbre en cours d'édition peut être mal formé (nœud ou choix qui n'est pas un objet) :
		# le dire, pas répondre 500. Le linter (🔍 Vérifier) en donne le détail.
		raise HTTPException(status_code=422, detail="Arbre mal formé — lancez 🔍 Vérifier les dialogues.")
