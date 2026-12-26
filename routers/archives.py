# routers/archives.py — Archives akashiques (/play) : livres d'une travée, voix, échange du blanc
# (utils/archives.py, utils/archives_blanc.py ; docs/plan_archives_akashiques.md).
#
# Le serveur revérifie à chaque requête que le livre est sous la main (lieu, travée) et rejoue
# l'échange depuis ses réponses : le client n'envoie qu'un id de livre ou un numéro de réponse.
# Tout se joue sur le personnage PRINCIPAL (aucun `compagnon_id`).

import time
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import FileResponse

from db.config import get_doc, save_doc, find_docs
from utils import archives, archives_blanc, auberge, lore_audio, quetes
from utils.auth import get_current_user
from utils.characters import get_selected_character
from routers.user import _effets_arrivee

archives_router = APIRouter()

ITEM_PHRASE = "item:une_phrase_pliee"


def faits(character: dict) -> archives.Faits:
	return archives.faits_en_jeu(character, get_doc, find_docs)


def _ici(current_user: dict) -> tuple:
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")
	lieu_doc = get_doc(character.get("lieu", ""))
	if not archives.conf(lieu_doc):
		raise HTTPException(status_code=403, detail="Il n'y a rien à lire ici.")
	return character, lieu_doc


def _livre(character: dict, lieu_doc: dict, livre_id) -> tuple:
	f, a = faits(character), archives.conf(lieu_doc)
	livre = archives.trouver(a["etage"], len(a["travees"]), livre_id, f,
							 archives.travee_ici(lieu_doc, character.get("position")))
	if not livre:
		raise HTTPException(status_code=404, detail="Ce livre n'est pas sur ce rayon.")
	return livre, f


def _sauver(character: dict) -> None:
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")


@archives_router.post("/archives/lire")
def archives_lire(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, lieu_doc = _ici(current_user)
	livre, f = _livre(character, lieu_doc, body.get("livre"))
	ouvert = archives.refuser(character, livre)
	if ouvert is None:
		deja = livre["id"] in f.lus
		archives.noter_lecture(character, livre["id"])
		f = faits(character)
		# Un livre du personnage peut changer avec cette lecture (« la première ») : relu.
		ouvert = archives.ouvrir(_livre(character, lieu_doc, livre["id"])[0], f)
		if not deja:
			_sauver(character)
	else:
		_sauver(character)
	# Ce qu'il ajoute se joue comme une réplique : son nom, son portrait.
	ouvert["qui"] = {"prenom": character.get("prenom", ""), "portrait": character.get("image")}
	return {"livre": ouvert, "archives": archives.payload(character, lieu_doc, get_doc, find_docs)}


@archives_router.post("/archives/emporter")
def archives_emporter(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, lieu_doc = _ici(current_user)
	livre, f = _livre(character, lieu_doc, body.get("livre"))
	if livre["id"] not in f.lus or not archives.emporter(character, livre):
		raise HTTPException(status_code=422, detail="Ce livre reste sur son rayon.")
	_sauver(character)
	return {"emporte": character["archives"].get("emporte") == livre["id"]}


# ── La voix ─────────────────────────────────────────────────────────────────────
# Mêmes tronçons et même cache que /admin/lore (utils/lore_audio.py), bornés à ce que le
# personnage a sous les yeux : le client ne fournit jamais de texte.

def _demander_voix(character: dict, textes: list) -> dict:
	if not lore_audio.piper_disponible():
		raise HTTPException(status_code=503, detail="Voix indisponible")
	try:
		# `prefetch` : la demande d'un joueur n'abandonne pas celle d'un autre.
		return lore_audio.GENERATEUR.demander(textes, archives.voix_de(character), prefetch=True)
	except ValueError as e:
		raise HTTPException(status_code=422, detail=str(e))


@archives_router.post("/archives/voix")
def archives_voix(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Body {"livre": id, "partie": "page"|"apres"} ou {"blanc": true} → état des tronçons (422 si rien à dire)."""
	character, lieu_doc = _ici(current_user)
	if body.get("blanc"):
		etape, _, blanc = _etape(character, lieu_doc)
		etat = _demander_voix(character, [b["t"] for b in etape["dit"] if _se_dit(b["t"])] or ["Attends."])
		_preparer_suites(character, blanc, etape)
		return etat
	livre, f = _livre(character, lieu_doc, body.get("livre"))
	if livre.get("refus") or livre.get("sec"):
		raise HTTPException(status_code=422, detail="Il ne l'ouvre pas.")
	textes = archives.textes_a_dire(archives.ouvrir(livre, f), "apres" if body.get("partie") == "apres" else "page")
	if not textes:
		raise HTTPException(status_code=422, detail="Rien à dire.")
	return _demander_voix(character, textes)


@archives_router.get("/archives/voix/etat/{cle}")
def archives_voix_etat(cle: str, current_user: Annotated[dict, Depends(get_current_user)]):
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	etat = lore_audio.GENERATEUR.etat(cle)
	if etat is None:
		raise HTTPException(status_code=404, detail="Voix inconnue")
	return etat


@archives_router.get("/archives/voix/fichier/{nom}")
def archives_voix_fichier(nom: str, current_user: Annotated[dict, Depends(get_current_user)]):
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	chemin = lore_audio.GENERATEUR.chemin(nom)
	if chemin is None:
		raise HTTPException(status_code=404, detail="Voix inconnue")
	return FileResponse(chemin, media_type="audio/mpeg" if nom.endswith(".mp3") else "audio/wav",
						headers={"Cache-Control": "private, max-age=31536000, immutable"})


def _se_dit(t: str) -> bool:
	return any(c.isalnum() for c in t)


def _preparer_suites(character: dict, blanc: dict, etape: dict) -> None:
	"""La réplique de chaque réponse possible, générée pendant qu'il lit."""
	for i in range(len(etape["choix"])):
		suite, _ = archives_blanc.rejouer(blanc["faits"], (blanc.get("reponses") or []) + [{"c": i, "ms": None}])
		textes = [b["t"] for b in suite["dit"] if _se_dit(b["t"])]
		if textes:
			lore_audio.GENERATEUR.demander(textes, archives.voix_de(character), prefetch=True)


# ── Le blanc ────────────────────────────────────────────────────────────────────

def _etape(character: dict, lieu_doc: dict) -> tuple:
	"""(étape courante, réponses données, bloc `blanc` — celui du personnage, ou un neuf non posé)."""
	if not archives.au_blanc(lieu_doc, character.get("position"), character):
		raise HTTPException(status_code=403, detail="Il n'y a personne à qui parler ici.")
	blanc = (character.get("archives") or {}).get("blanc") or {"faits": archives_blanc.faits_de(faits(character))}
	etape, n = archives_blanc.rejouer(blanc["faits"], blanc.get("reponses"))
	return etape, n, blanc


@archives_router.get("/archives/blanc")
def archives_blanc_lire(current_user: Annotated[dict, Depends(get_current_user)]):
	"""L'étape où l'échange en est (reprise comprise)."""
	character, lieu_doc = _ici(current_user)
	etape, n, blanc = _etape(character, lieu_doc)
	return {"etape": archives_blanc.vue(etape, n, archives_blanc.retour(blanc, etape, int(time.time())))}


@archives_router.post("/archives/blanc")
def archives_blanc_repondre(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Body {"n", "c", "ms", "apres"} ou {"n", "texte"}. `n` périmé (double clic, autre onglet) : l'étape
	courante est renvoyée telle quelle."""
	character, lieu_doc = _ici(current_user)
	etape, n, blanc = _etape(character, lieu_doc)
	if body.get("n") != n:
		return {"etape": archives_blanc.vue(etape, n)}
	texte = ""
	if etape.get("libre"):
		texte = auberge.nettoyer_texte(body.get("texte"), archives_blanc.PHRASE_MAX, 4)
	if not archives_blanc.repondre(blanc, {**body, "libre": bool(texte)}, int(time.time())):
		raise HTTPException(status_code=422, detail="Cette réponse n'est pas dans la liste.")
	if etape.get("libre"):
		# La feuille pliée, blanche ou non ; il n'en redit jamais le contenu.
		character.setdefault("inventaire", []).append(
			{"item": ITEM_PHRASE, **({"texte": texte} if texte else {}), "cree_at": int(time.time())})
	character.setdefault("archives", {})["blanc"] = blanc
	_sauver(character)
	suite, m = archives_blanc.rejouer(blanc["faits"], blanc["reponses"])
	return {"etape": archives_blanc.vue(suite, m)}


@archives_router.post("/archives/blanc/sortir")
def archives_blanc_sortir(current_user: Annotated[dict, Depends(get_current_user)]):
	"""Fin de l'échange : sa décision est archivée comme une quête réussie (le blanc se ferme par la
	barrière du lieu), et il se retrouve à la cime."""
	character, lieu_doc = _ici(current_user)
	etape, _, blanc = _etape(character, lieu_doc)
	if not etape.get("fin"):
		raise HTTPException(status_code=422, detail="L'échange n'est pas fini.")
	sortie = archives.conf(lieu_doc).get("sortie") or {}
	cime = get_doc(sortie.get("lieu", ""))
	if not cime:
		raise HTTPException(status_code=409, detail="La cime est introuvable.")
	blanc["decision"], blanc["seconde"] = etape["fin"], etape.get("seconde")
	character["archives"]["blanc"] = blanc
	character["archives"]["premier_pas"] = etape["fin"]
	qid = archives.quete_de_fin(etape["fin"])
	if not any(q.get("id") == qid for q in character.get("quetes_terminees") or []):
		character.setdefault("quetes_terminees", []).append(
			{"id": qid, "titre": "Après le blanc", "rang": "S+", "termine_at": quetes.now_epoch()})
	return _effets_arrivee(character, sortie["lieu"], dict(sortie["position"]), cime)
