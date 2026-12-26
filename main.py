import os
import re
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import Annotated
from fastapi import FastAPI, Request, Depends, HTTPException, Response, Body, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, StreamingResponse, FileResponse
from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from jinja2.utils import htmlsafe_json_dumps
from fastapi.staticfiles import StaticFiles
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware
from PIL import Image
from routers.user import user_router, User
from routers.oauth import router as oauth_router
from routers.zones import zones_router
from routers.bestiaire import bestiaire_router
from routers.combat import combat_router, _actor_character_id
from routers.quetes import quetes_router
from routers.pnj import pnj_router, marque_pnj as pnj_router_marque_pnj
from routers.recrutement import recrutement_router
from routers.montures import montures_router
from routers.guides import guides_router
from routers.proprietes import proprietes_router
from routers.colonisation import colonisation_router
from routers import colonisation as colonisation_routes
from routers.auberge import auberge_router
from routers.scriptorium import scriptorium_router
from routers.commande import commande_router
from routers.traversee import traversee_router, payload_play as traversee_payload_play
from routers.contenants import contenants_router
from routers.transmission import transmission_router
from routers.enigmes import enigmes_router
from routers.archives import archives_router
from routers.influence import influence_router
from routers.renseignement import renseignement_router
from routers import renseignement as renseignement_routes
from routers.animations import animations_router
from routers.banc_test import banc_router
from utils.combat import (
	get_combat_grid, finalize_combat, verser_butin_au_sol, etat_charge_snapshot, caracts_effectives,
	bloc_charge_snapshot, annoter_passages, vue_client,
)
from db.config import find_docs, get_doc, save_doc, delete_doc, dump_all_docs, RequestDocCacheMiddleware
from db import config as db_config
from utils.auth import get_current_user, create_access_token, expiration_acces
from utils import session as session_util
from utils.origine import OrigineMiddleware
from utils.credits_audio import lire_credits
from markupsafe import Markup
from utils.characters import get_user_characters, get_selected_character, sync_equipment_bonus, resolve_item_ref, charge_max_of, credit_character, marquer_joue
from utils import derniers_joues as derniers_joues_util
from utils import superposition_monde as superposition_monde_util
from utils import aide as aide_util
from utils import enigmes as enigmes_util
from utils import archives as archives_util
from utils import pieges as pieges_util
from utils import pieges_exploration
from utils import images_lieu as images_lieu_util
from utils import calendrier as calendrier_util
from utils import horaires as horaires_util
from utils import fetes as fetes_util
from utils import evenements_admin as evenements_admin_util
from utils import filtres_boutique
from utils import images_relais
from utils import kit_presse
from utils.statiques import PortraitsStatic, RelaisWebp
from utils import quetes
from utils import donjon as donjon_util
from utils import musique as musique_util
from utils import dump as dump_util
from utils import bois
from utils import consommables
from utils import vol as vol_util
from utils import sorts as sorts_util
from utils import competences as competences_util
from utils import slots_actions
from utils import focalisation
from utils import traces as traces_util
from utils import traversee as traversee_util
from utils import bruit as bruit_util
from utils import zones as zones_util
from utils import activites as activites_util
from utils import expedition as expedition_util
from utils import pnj as pnj_util
from utils import intro as intro_util
from utils import transport as transport_util
from utils import chasse as chasse_util
from utils import recrutement as recrutement_util
from utils import mercenaires as mercenaires_util
from utils import montures as montures_util
from utils import proprietes as proprietes_util
from utils import colonisation as colonisation_util
from utils import echanges_cite
from utils import auberge as auberge_util
from utils import scriptorium as scriptorium_util
from utils import renseignement as renseignement_util
from utils import artisans_legende
from utils import commande as commande_util
from utils import escorte as escorte_util
from utils import secours as secours_util
from utils import offres as offres_util
from utils import indicateurs as indicateurs_util
from utils import fiche as fiche_util
from utils import acces
from utils import courriel
from utils import motdepasse as motdepasse_util
from utils import journal as journal_util
from utils import animations as animations_util
from utils import murs_visuels as murs_visuels_util
from utils import lint_dialogues
from utils import exigence_caract
from utils import banc_test as banc_test_util
from utils import dev_tools
from utils import imports_dispo
from utils import icones_cites as icones_cites_util
from utils import serveur as serveur_util
from utils import journal_serveur
from utils import grimoires as grimoires_util
from utils import carte_vocations
from utils import catalogue_capacites
from utils import catalogue_matieres
from utils import lore as lore_util
from utils import lore_outils, lore_livre, lore_audio
from utils import chronologie as chronologie_util
from utils import simulateur as simulateur_util
from utils import potentiel as potentiel_util
from utils.marche import (tick_atelier, reset_prix_cache, besoins_lieu, appro_leaves_lieu,
						  relations_lieux_payload, flux_cite, persister_flux, prix_range_cuivre,
						  est_negociant)
from utils import graphe_recettes
from utils.lieux import (ORIGINES_IMAGE_LIEU, get_lieu_links, get_lieu_directions, get_lieux_ids, cites_de_depart, lieu_router,
						 connexions_du_lieu, connexion_cachee, passages_du_lieu, voile_hors_pays,
						 lieu_est_ville_image)
from utils.grille_image import CATEGORIE_PAYS
from models import character_stats
from models.character_stats import compute_derived_stats, BaseStats, compute_stat_cap, compute_character_level, xp_seuil_niveau, load_world_variables

@asynccontextmanager
async def _cycle_de_vie(_app):
	"""Démarrage (remplace `@app.on_event("startup")`, déprécié) : secrets d'abord, puis variables de monde."""
	_exiger_secrets()
	_charger_variables_monde()
	yield


app = FastAPI(lifespan=_cycle_de_vie)

# Journal du serveur (/admin, menu ⋮) : AVANT le handler ci-dessous, qui écrit alors dans le tee.
journal_serveur.installer()

logger = logging.getLogger("telluris")
if not logger.handlers:
	_log_handler = logging.StreamHandler()
	_log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
	logger.addHandler(_log_handler)
logger.setLevel(logging.INFO)
logger.propagate = False


# Types de docs dont l'écriture périme les caches process de `utils/marche.py`
# (coût de revient, besoins/feuilles dérivés des recettes, recettes par catégorie).
# ⚠️ `lieu` en fait partie depuis la PORTÉE GÉOGRAPHIQUE des recettes : la chaîne d'ancêtres
# `lieu_parent` est mémoïsée (`marche.portees_lieu`), donc rebrancher une cité depuis /admin
# doit périmer le mémo — sans quoi le changement reste sans effet jusqu'au redémarrage.
_TYPES_PRIX = {"recette", "item", "lieu"}


def _exiger_secrets() -> None:
	"""Refus de démarrer sans secrets. Les replis de `db/config.py` sont PUBLICS (dans le dépôt) :
	avec la `SECRET_KEY` par défaut, n'importe qui forge le cookie d'accès d'un admin."""
	manquants = [v for v in ("SECRET_KEY", "COUCHDB_PASSWORD") if not os.getenv(v)]
	if manquants:
		raise RuntimeError("Variable(s) d'environnement requise(s) absente(s) du .env : "
						   + ", ".join(manquants))


def _charger_variables_monde() -> None:
	"""Charge les variables de monde (rules:world_variables) au démarrage.
	Fallback silencieux sur les valeurs par défaut du module si la DB/doc manque."""
	load_world_variables()


# CORS : l'app est servie sur UNE origine, aucun appel croisé n'est attendu. ⚠️ Jamais `*` avec
# `allow_credentials` : Starlette renvoie alors l'`Origin` de CHAQUE requête comme autorisée,
# cookies compris. Seule l'origine publique déclarée (`APP_BASE_URL`) est admise.
_ORIGINE_APP = os.getenv("APP_BASE_URL", "").rstrip("/")
if _ORIGINE_APP:
	app.add_middleware(
		CORSMiddleware,
		allow_origins=[_ORIGINE_APP],
		allow_credentials=True,
		allow_methods=["*"],
		allow_headers=["*"],
	)
# SameSite=none required for Apple's cross-site POST callback; fine for Google/Facebook too.
# ⚠️ Un cookie SameSite=none SANS `Secure` est rejeté par le navigateur : la session (le
# `state` OAuth) ne revient jamais → `mismatching_state`. En HTTPS (`APP_BASE_URL`) : none +
# Secure ; en HTTP local : lax, qui suffit au retour GET de Google/Facebook.
_SESSION_HTTPS = os.getenv("APP_BASE_URL", "").startswith("https://")
app.add_middleware(
	SessionMiddleware,
	secret_key=os.getenv("SESSION_SECRET", os.getenv("SECRET_KEY")),
	same_site="none" if _SESSION_HTTPS else "lax",
	https_only=_SESSION_HTTPS,
)
# Cache de `get_doc` à portée requête + instrumentation des accès base (cf. db/config.py).
# Middleware ASGI PUR : BaseHTTPMiddleware exécuterait l'aval dans une tâche anyio distincte
# et casserait la propagation du ContextVar. Coupé sur /admin (import-bulk lit ET écrit).
app.add_middleware(RequestDocCacheMiddleware)
# Renouvellement de session : accès court rechargé depuis le jeton de rafraîchissement
# (rotation, cf. utils/session.py) AVANT tout endpoint, pages comme /api. Extérieur
# à tout sauf la garde d'origine. Les montages statiques n'en ont pas besoin.
app.add_middleware(
	session_util.RafraichissementMiddleware,
	decoder_acces=expiration_acces,
	creer_acces=create_access_token,
	get_doc_fn=get_doc,
	save_doc_fn=save_doc,
	delete_doc_fn=delete_doc,
	ignorer=("/scripts/", "/icons/", "/polices/", "/characters/", "/battle_maps/", "/maps/",
		"/towns/", "/monsters/", "/pnj/", "/sounds/"),
)
# Écriture venue d'un autre site → 403 (utils/origine.py). Ajouté en dernier = le plus EXTÉRIEUR.
app.add_middleware(OrigineMiddleware)

# Definit ou se trouvent les fichiers HTML
templates = Jinja2Templates(directory="templates")
templates.env.policies["json.dumps_kwargs"] = {"sort_keys": False}

@pass_context
def url_relative(ctx, name, /, **path_params):
	"""`url_for` des templates rendu en CHEMIN seul (`/icons/favicon.svg`), sans schéma ni
	hôte : le navigateur le résout avec ceux de la page. L'`url_for` de Starlette rend une
	URL absolue au schéma vu par uvicorn — `http` derrière un proxy TLS, donc des ressources
	bloquées en contenu mixte sur la page HTTPS."""
	return ctx["request"].url_for(name, **path_params).path

templates.env.globals["url_for"] = url_relative

class _ScriptsRevalides(StaticFiles):
	"""JS partagé (/scripts) : `no-cache` = le navigateur REVALIDE à chaque chargement
	(ETag → 304 si rien n'a bougé). Sans en-tête, Chrome le resservait de son cache
	heuristique après une mise à jour : la page neuve appelait une fonction absente de
	l'ancien fichier (`accesExploration`), `updateControls` levait au chargement et
	tout le script de la page s'arrêtait là — pavé flottant compris."""
	async def get_response(self, path, scope):
		response = await super().get_response(path, scope)
		response.headers["Cache-Control"] = "no-cache"
		return response

app.mount("/scripts", _ScriptsRevalides(directory="templates/scripts"), name="scripts")

SCRIPTS_PATH = "templates/scripts"

@pass_context
def script_url(ctx, path):
	"""URL d'un script de /scripts VERSIONNÉE par son mtime (`?v=`). Le `no-cache` ne
	vaut que pour les réponses NEUVES : une copie déjà en cache heuristique reste « fraîche »
	et Chrome ne la redemande pas — l'en-tête n'arrive donc jamais. Une URL qui change avec
	le fichier contourne ce cache ; le stat à chaque rendu suit un `git pull` sans redémarrage."""
	try:
		version = os.stat(os.path.join(SCRIPTS_PATH, path)).st_mtime_ns
	except OSError:
		version = 0
	return f"{ctx['request'].url_for('scripts', path=path).path}?v={version:x}"

templates.env.globals["script_url"] = script_url
app.mount("/icons", StaticFiles(directory="templates/resources/icons"), name="icons")
# Polices hébergées (ex-Google Fonts) : cf. templates/part-polices.html.
app.mount("/polices", StaticFiles(directory="templates/resources/polices"), name="polices")
CHARACTERS_IMAGES_PATH = "templates/resources/characters"
PNJ_IMAGES_PATH = "templates/resources/pnj"
app.mount("/characters", PortraitsStatic(directory=CHARACTERS_IMAGES_PATH, dossier_guides=PNJ_IMAGES_PATH), name="characters")
BATTLE_MAPS_IMAGES_PATH = "templates/resources/battle_maps"
app.mount("/battle_maps", RelaisWebp(directory=BATTLE_MAPS_IMAGES_PATH), name="battle_maps")
MAPS_IMAGES_PATH = "templates/resources/maps"
app.mount("/maps", StaticFiles(directory=MAPS_IMAGES_PATH), name="maps")
TOWNS_IMAGES_PATH = "templates/resources/towns"
app.mount("/towns", RelaisWebp(directory=TOWNS_IMAGES_PATH), name="towns")
MONSTERS_IMAGES_PATH = "templates/resources/monsters"
app.mount("/monsters", StaticFiles(directory=MONSTERS_IMAGES_PATH), name="monsters")
app.mount("/pnj", RelaisWebp(directory=PNJ_IMAGES_PATH), name="pnj")
# Scènes illustrées des énigmes (utils/enigmes.py, champ `image`) : sans image, le panneau
# retombe sur ses commandes parchemin + SVG.
ENIGMES_IMAGES_PATH = "templates/resources/enigmes"
app.mount("/enigmes", StaticFiles(directory=ENIGMES_IMAGES_PATH), name="enigmes")
# Images des livres (utils/livres_images.py) : une image à la racine = une planche achetable
# au scriptorium ; un sous-dossier nommé comme un item = les illustrations de ce livre.
LIVRES_IMAGES_PATH = "templates/resources/livres"
app.mount("/livres", StaticFiles(directory=LIVRES_IMAGES_PATH), name="livres")
# Sons des animations de combat — servis au COMBAT comme à l'éditeur (/admin/animations).
# ⚠️ Des noms de fichiers contiennent des espaces (« melee sound.wav ») : côté client, tout
# passe par encodeURIComponent, comme les feuilles d'effets.
SOUNDS_PATH = "templates/resources/sounds"
app.mount("/sounds", StaticFiles(directory=SOUNDS_PATH), name="sounds")

@app.exception_handler(StarletteHTTPException)
async def page_introuvable(request: Request, exc: StarletteHTTPException):
	"""404 d'une NAVIGATION (le navigateur demande du HTML) : page illustrée. Tout le reste —
	`/api`, fetch, images, autres codes — garde la réponse JSON que le client sait lire."""
	if (exc.status_code != 404 or request.method != "GET" or request.url.path.startswith("/api/")
			or "text/html" not in request.headers.get("accept", "")):
		return await http_exception_handler(request, exc)
	return templates.TemplateResponse(
		request=request,
		name="introuvable_telluris.html",
		status_code=404,
		context={"title": "Page introuvable",
				 "detail": exc.detail if exc.detail != "Not Found" else ""},
	)

app.include_router(user_router, prefix="/api")
app.include_router(lieu_router, prefix="/api")
app.include_router(zones_router, prefix="/api")
app.include_router(bestiaire_router, prefix="/api")
app.include_router(combat_router, prefix="/api")
app.include_router(quetes_router, prefix="/api")
app.include_router(pnj_router, prefix="/api")
app.include_router(influence_router, prefix="/api")
app.include_router(recrutement_router, prefix="/api")
app.include_router(montures_router, prefix="/api")
app.include_router(guides_router, prefix="/api")
app.include_router(proprietes_router, prefix="/api")
app.include_router(colonisation_router, prefix="/api")
app.include_router(auberge_router, prefix="/api")
app.include_router(scriptorium_router, prefix="/api")
app.include_router(commande_router, prefix="/api")
app.include_router(traversee_router, prefix="/api")
app.include_router(contenants_router, prefix="/api")
app.include_router(transmission_router, prefix="/api")
app.include_router(enigmes_router, prefix="/api")
app.include_router(archives_router, prefix="/api")
app.include_router(renseignement_router, prefix="/api")
# Sans préfixe : ce router porte des chemins des DEUX familles (`/api/admin/...` en
# lecture, `/admin/...` en écriture, comme les endpoints d'admin de main.py).
app.include_router(animations_router)
# Banc de quête 🧪 : `/api/banc/*` (raccourcis, personnages de test) et `/admin/dialogues/apercu`.
app.include_router(banc_router)
app.include_router(oauth_router)
	
@app.get("/", response_class=HTMLResponse)
def read_root(request: Request):
	# Lignes « Transitions → … » des cartes de vocation : relues dans `rules:vocations_transitions`
	# (source unique, celle du changement de vocation), libellés dans `rules:vocations`.
	# Page publique : une base injoignable ou un doc absent n'y affiche simplement aucune ligne.
	try:
		transitions_voc = (get_doc("rules:vocations_transitions") or {}).get("value") or {}
		voc_labels = {str(v.get("id")): v.get("label") or v.get("id")
					  for v in (get_doc("rules:vocations") or {}).get("value") or []}
	except Exception:
		transitions_voc, voc_labels = {}, {}
	return templates.TemplateResponse(
		request=request,
		name="home_telluris.html",
		context={"title": "Ubi Chartae Finiunt", "transitions_voc": transitions_voc,
				 "voc_labels": voc_labels}
	)

# Application installable (PWA) : ouverte depuis l'icône, elle tourne sans barre de navigateur
# sur TOUTES les pages — le plein écran de l'API, lui, meurt à chaque navigation
# (cf. part-plein-ecran.html). Desktop : `fullscreen` retombe en fenêtre sans barre.
@app.get("/manifest.webmanifest")
def manifest():
	return JSONResponse(
		media_type="application/manifest+json",
		content={
			"name": "Telluris",
			"short_name": "Telluris",
			"lang": "fr",
			"start_url": "/embleme",
			"scope": "/",
			"display": "fullscreen",
			"background_color": "#0e0b08",
			"theme_color": "#0e0b08",
			"icons": [
				# Logo de l'application : telluris_logo.png SEUL. Une seconde icône plus grande
				# (ex. telluris_logo_no_dragon, 1024) serait préférée par le navigateur.
				# ⚠️ Pas de SVG (favicon, telluris_logo) : `width="100%"` sans hauteur, aucune
				# taille propre → Chrome ne sait pas le décoder comme icône d'application.
				{"src": "/icons/telluris_logo.png", "sizes": "614x614", "type": "image/png", "purpose": "any"},
			],
			# Fenêtre d'installation enrichie : au moins une capture `wide` (bureau) et une
			# sans form_factor (mobile). `sizes` = dimensions RÉELLES du fichier.
			# Illustrations du jeu en attendant de vraies captures d'écran.
			"screenshots": [
				{"src": "/towns/auberge_europe03.webp", "sizes": "1408x768", "type": "image/webp",
					"form_factor": "wide", "label": "Telluris — une auberge"},
				{"src": "/towns/portail_de_temple_notre_dame.webp", "sizes": "896x1193", "type": "image/webp",
					"label": "Telluris — un portail de temple"},
			],
		},
	)
	
@app.get("/admin/bestiaire", response_class=HTMLResponse)
def bestiaire_editor(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	if (not current_user or
		"admin" not in current_user or
		current_user["admin"] != 1):
		return RedirectResponse(url="/auth")
	return templates.TemplateResponse(
		request=request,
		name="admin_bestiaire_editor.html",
		context={"title": "Éditeur Bestiaire"}
	)

@app.get("/admin/editor", response_class=HTMLResponse)
def read_root(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	if (not current_user or
		"admin" not in current_user or
		current_user["admin"] != 1 ):
		return RedirectResponse(url="/auth")	
	lieux = get_lieux_ids(current_user)
	return templates.TemplateResponse(
		request=request,
		name="admin_map_editor.html",
		context={
			"title": "Map Grid Editor",
			"lieux": lieux
			}
	)

def _require_admin_page(request: Request, current_user):
	"""Retourne une RedirectResponse vers /auth si l'utilisateur n'est pas admin, sinon None."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		return RedirectResponse(url="/auth")
	return None

@app.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_telluris.html",
		context={"title": "Administration"}
	)

def _distinct_doc_types() -> list:
	"""Types de documents réellement présents en base (user:* exclus, comme le dump).
	Partagé par /admin/exports et /admin/table (liste de sélection)."""
	return sorted({
		d["type"] for d in dump_all_docs()
		if isinstance(d, dict) and d.get("type")
		and not str(d.get("_id", "")).startswith("user:")
	})

@app.get("/admin/exports", response_class=HTMLResponse)
def admin_exports(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_exports.html",
		context={"title": "Exports", "doc_types": _distinct_doc_types()}
	)

@app.get("/admin/animations", response_class=HTMLResponse)
def admin_animations(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Écran « Animations de combat » : scan du dossier de feuilles de sprites, réglage de
	la découpe avec aperçu animé, et liaison au contenu (sorts, compétences, items, espèces)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_animations.html",
		context={"title": "Animations de combat"}
	)

@app.get("/admin/table", response_class=HTMLResponse)
def admin_table(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Écran « Mise à jour en tableau » : visualisation tabulaire des docs CouchDB par type,
	avec édition du JSON d'un élément."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_table.html",
		context={"title": "Mise à jour en tableau", "doc_types": _distinct_doc_types()}
	)

@app.get("/admin/table/data")
def admin_table_data(
	current_user: Annotated[User, Depends(get_current_user)],
	doc_type: str = Query("", alias="type"),
):
	"""Documents d'un type (JSON simple pour l'UI tableau ; user:* exclus)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	t = (doc_type or "").strip()
	if not t:
		raise HTTPException(status_code=400, detail="Paramètre 'type' requis")
	docs = [d for d in (find_docs({"type": t}) or [])
			if not str(d.get("_id", "")).startswith("user:")]
	sortie = {"type": t, "docs": docs}
	calcules = _colonnes_calculees(t, docs)
	if calcules is not None:
		sortie["calcules"] = calcules
	return sortie

def _colonnes_calculees(doc_type: str, docs: list):
	"""Colonnes CALCULÉES de /admin/table : `{_id: {colonne: valeur}}`, servies À CÔTÉ des
	docs, jamais dedans — un Save de l'éditeur JSON les persisterait sinon en base.
	None = aucune pour ce type, ou non calculables (le client n'affiche alors pas la colonne
	plutôt qu'une valeur fausse)."""
	if doc_type != "connection":
		return None
	from utils import connexions_orphelines as co
	cites = co.lieux_cites(docs)
	trouves = find_docs({"_id": {"$in": cites}}, fields=["_id"]) if cites else []
	if trouves is None:
		return None   # ⚠️ existence illisible : tout marquer « inexistant » serait mentir
	existants = {d["_id"] for d in trouves if d.get("_id")}
	return {d["_id"]: {"node_inexistant": bool(co.noeuds_inexistants(d, existants))}
		for d in docs if d.get("_id")}

@app.put("/admin/doc")
def admin_update_doc(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: dict = Body(...),
):
	"""Met à jour (ou crée) un document depuis le JSON édité dans l'écran tableau.
	Réattache le `_rev` courant de la base (anti-conflit) avant l'écriture."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	doc_id = payload.get("_id")
	if not doc_id:
		raise HTTPException(status_code=400, detail="Champ '_id' requis.")
	existing = get_doc(doc_id)
	if existing and existing.get("_rev"):
		payload["_rev"] = existing["_rev"]   # _rev courant → évite le conflit d'écriture
	elif "_rev" in payload and not existing:
		payload.pop("_rev")                  # doc absent en base → création (pas de _rev)
	saved = save_doc(payload)
	if saved is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — rechargez et réessayez.")
	if payload.get("type") in _TYPES_PRIX:
		reset_prix_cache()   # cf. admin_import_bulk : caches process de prix/recettes
	return {"saved": True, "doc": payload}

@app.delete("/admin/doc")
def admin_delete_doc(
	current_user: Annotated[User, Depends(get_current_user)],
	doc_id: str = Query("", alias="id"),
):
	"""Supprime un document depuis l'écran tableau (bouton Delete de l'overlay JSON).
	Le `_rev` est relu en base (jamais celui du client), comme pour la mise à jour."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	doc_id = (doc_id or "").strip()
	if not doc_id:
		raise HTTPException(status_code=400, detail="Paramètre 'id' requis.")
	existing = get_doc(doc_id)
	if not existing:
		raise HTTPException(status_code=404, detail="Document introuvable.")
	delete_doc(existing)
	# `delete_doc` avale les exceptions et renvoie None dans TOUS les cas : le succès
	# ne se lit pas au retour, on le vérifie par relecture.
	if get_doc(doc_id) is not None:
		raise HTTPException(status_code=409, detail="Échec de la suppression — rechargez et réessayez.")
	return {"deleted": True, "_id": doc_id}

@app.get("/admin/exports/bestiaire")
def admin_export_bestiaire(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	from dev.export_bestiaire import build_bestiaire_xlsx_bytes
	data = build_bestiaire_xlsx_bytes()
	return Response(
		content=data,
		media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
		headers={"Content-Disposition": 'attachment; filename="bestiaire.xlsx"'},
	)

@app.post("/admin/table/export.xlsx")
def admin_table_export_xlsx(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: dict = Body(...),
):
	"""Export Excel des lignes affichées dans l'écran tableau. Le client envoie les
	colonnes (clés de 1er niveau ordonnées) et les documents complets déjà filtrés ;
	la sérialisation OOXML est mutualisée avec l'export bestiaire (utils/xlsx)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	import re
	from utils.xlsx import build_xlsx_bytes, rows_from_docs
	columns = payload.get("columns")
	rows = payload.get("rows")
	if not isinstance(columns, list) or not isinstance(rows, list):
		raise HTTPException(status_code=400, detail="Champs 'columns' et 'rows' (listes) requis.")
	sheet = rows_from_docs(columns, rows)
	data = build_xlsx_bytes([("Export", sheet, frozenset())])
	# Nom fourni par le client (type + filtres + horodatage) ; assaini par sécurité.
	name = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(payload.get("filename") or "")) or "export.xlsx"
	if not name.lower().endswith(".xlsx"):
		name += ".xlsx"
	return Response(
		content=data,
		media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
		headers={"Content-Disposition": f'attachment; filename="{name}"'},
	)

def _dump_payload(now, avec_users: bool = False) -> dict:
	"""Le dump complet — format et filtrage délégués à `utils.dump.payload` (SOURCE UNIQUE,
	partagée avec les outils de dev/ et les générateurs lancés à la main).
	`avec_users` : l'export téléchargé garde les `user:*` (restauration à l'identique) ;
	le dump committable les exclut, avec `refresh:*` et `reset:*` (`dump.PREFIXES_PRIVES`)."""
	return dump_util.payload(dump_all_docs(), now, avec_users=avec_users)


def _telecharger_dump(avec_users: bool) -> Response:
	now = dump_util.maintenant()
	data = json.dumps(_dump_payload(now, avec_users=avec_users), ensure_ascii=False, indent=2).encode("utf-8")
	return Response(
		content=data,
		media_type="application/json",
		headers={"Content-Disposition": f'attachment; filename="{dump_util.nom_fichier(now)}"'},
	)

@app.get("/admin/exports/couchdb")
def admin_export_couchdb(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	return _telecharger_dump(avec_users=True)

@app.get("/admin/exports/couchdb-sans-users")
def admin_export_couchdb_sans_users(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Le MÊME dump que celui qu'écrivent les outils de dev/ (`utils.dump`) : sans `user:*`,
	donc committable tel quel dans `jsons/`."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	return _telecharger_dump(avec_users=False)

@app.post("/admin/exports/dump-pr")
def admin_export_dump_pr(current_user: Annotated[User, Depends(get_current_user)]):
	"""Dump committable (sans `user:*`) généré sur le serveur, commité sur une NOUVELLE branche
	partant du `main` distant, poussé, puis PR vers `main` FUSIONNÉE aussitôt (`utils/serveur.publier_dump` :
	arbre de travail et branche courante intacts)."""
	_require_admin_api(current_user)
	now = dump_util.maintenant()
	payload = _dump_payload(now, avec_users=False)
	if not payload["docs"]:
		raise HTTPException(status_code=503, detail="Dump vide — CouchDB injoignable ?")
	contenu = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
	try:
		res, erreur = serveur_util.publier_dump(contenu, dump_util.nom_fichier(now), payload["doc_count"])
	except serveur_util.GitAbsent:
		raise HTTPException(status_code=503, detail=_GIT_ABSENT)
	if erreur:
		raise HTTPException(status_code=erreur[0], detail=erreur[1])
	return res

@app.get("/admin/exports/by-type")
def admin_export_by_type(
	request: Request,
	current_user: Annotated[User, Depends(get_current_user)],
	doc_type: str = Query("", alias="type"),
):
	"""Export JSON de tous les documents partageant la même valeur de champ `type`.
	Fichier nommé `<type>-AAAAMMJJ-HHMMSS.json`."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	import json, datetime, re
	t = (doc_type or "").strip()
	if not t:
		raise HTTPException(status_code=400, detail="Paramètre 'type' requis")
	# Exclut les user:* (données sensibles ; seul le dump complet les garde, pour restaurer).
	docs = [d for d in (find_docs({"type": t}) or [])
			if not str(d.get("_id", "")).startswith("user:")]
	now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
	payload = {
		"db": "telluris",
		"type": t,
		"exported_at": now.isoformat() + "Z",
		"doc_count": len(docs),
		"docs": docs,
	}
	data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
	safe_t = re.sub(r"[^A-Za-z0-9_-]+", "_", t) or "type"   # nom de fichier sûr
	filename = f"{safe_t}-{now:%Y%m%d-%H%M%S}.json"
	return Response(
		content=data,
		media_type="application/json",
		headers={"Content-Disposition": f'attachment; filename="{filename}"'},
	)

@app.get("/admin/world_variables")
def admin_get_world_variables(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Renvoie les variables de monde actuellement appliquées en mémoire."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	return character_stats.current_world_variables()

@app.get("/admin/world_variables/defaults")
def admin_get_world_variables_defaults(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Valeurs PAR DÉFAUT du code (snapshot figé à l'import, hors doc CouchDB) — référence
	lecture seule pour /admin."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	return character_stats.CODE_DEFAULTS

@app.put("/admin/world_variables")
def admin_save_world_variables(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: dict = Body(...),
):
	"""Persiste les variables éditées dans le doc CouchDB rules:world_variables.
	N'applique PAS les valeurs en mémoire : utiliser /reload pour les charger à chaud.

	CouchDB exige le _rev courant pour mettre à jour un doc existant : on le lit
	juste avant l'écriture et on l'attache (création sans _rev si le doc n'existe pas)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")

	doc_id = character_stats.WORLD_VARIABLES_DOC_ID

	def _save_with_current_rev():
		doc = {"_id": doc_id, "type": "rules", "value": payload}
		existing = get_doc(doc_id)
		print("existing",existing)
		if existing and existing.get("_rev"):
			doc["_rev"] = existing["_rev"]
		return save_doc(doc)

	saved = _save_with_current_rev()
	if saved is None:
		raise HTTPException(status_code=500, detail="Échec de la sauvegarde CouchDB (rules:world_variables).")
	return {"saved": True, "id": doc_id, "value": payload}

@app.post("/admin/world_variables/reload")
def admin_reload_world_variables(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Recharge rules:world_variables depuis CouchDB à chaud (sans redéploiement)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	variables = load_world_variables()
	reset_prix_cache()   # MARGE_TRANSFO / recettes / items peuvent avoir changé → vider le cache de coût
	return {"reloaded": True, "variables": variables}

@app.get("/auth", response_class=HTMLResponse)
async def read_page_auth(request: Request):
	is_new = "new" in request.query_params
	is_google_auth = bool(os.getenv("GOOGLE_CLIENT_ID"))
	is_apple_auth = bool(os.getenv("APPLE_CLIENT_ID"))
	is_facebook_auth = bool(os.getenv("FACEBOOK_CLIENT_ID"))
	# Même logique que les trois boutons sociaux : une porte ne s'ouvre que si ce qui
	# est derrière existe. Sans relais SMTP, le volet « Sceau Secret oublié ? »
	# promettrait un messager qui ne part jamais.
	is_reset_mail = courriel.smtp_est_configure()
	return templates.TemplateResponse(
		request=request,
		name="auth_telluris.html",
		context={
			"title": "Authentification",
			"is_new": is_new,
			"is_google_auth": is_google_auth,
			"is_apple_auth": is_apple_auth,
			"is_facebook_auth": is_facebook_auth,
			"is_reset_mail": is_reset_mail
		}
	)

@app.get("/reinitialisation", response_class=HTMLResponse)
async def read_page_reinitialisation(request: Request):
	"""Page ouverte depuis le lien du courriel. Le jeton est vérifié DÈS L'AFFICHAGE :
	un lien périmé montre l'impasse et le renvoi vers une nouvelle demande, au lieu de
	faire saisir deux fois un mot de passe pour rien."""
	jeton = request.query_params.get("jeton", "")
	return templates.TemplateResponse(
		request=request,
		name="reinitialisation_telluris.html",
		context={
			"title": "Nouveau Sceau Secret",
			"jeton": jeton,
			"jeton_valide": motdepasse_util.jeton_utilisable(jeton, get_doc) is not None,
		}
	)

@app.get("/embleme", response_class=HTMLResponse)
def get_embleme(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	if not current_user:
		return RedirectResponse(url="/auth")
	# rules :
	races = get_doc("rules:races")
	races_proximity = get_doc("rules:races_proximity")
	vocations = get_doc("rules:vocations")
	vocations_proximity = get_doc("rules:vocations_proximity")
	
	# characters :
	characters = get_user_characters(current_user)
	
	# characters available images : 
	valid_extensions = (".jpg", ".jpeg", ".png", ".webp", ".gif")
	characters_images = []
	if os.path.exists(CHARACTERS_IMAGES_PATH):
		for filename in os.listdir(CHARACTERS_IMAGES_PATH):
			full_path = os.path.join(CHARACTERS_IMAGES_PATH, filename)
			if (os.path.isfile(full_path) and filename.lower().endswith(valid_extensions)):
				file_url = request.url_for("characters", path=filename).path
				race = os.path.splitext(filename)[0].rsplit("_", 1)[-1].rstrip("0123456789")  # `…_<race>NN.<ext>`, webp compris
				characters_images.append({
					"name": filename,
					"sex": "F" if "_f_" in filename else "M",
					"voc": filename[:filename.index("_")],
					"race": race,
					"url": str(file_url)
				})
	# towns images : les cités de départ viennent de `lieux.cites_de_depart` (source unique,
	# partagée avec la garde d'`add_character`) — la page n'ajoute que l'URL servable, qui
	# demande le `Request` et n'a donc pas sa place dans le helper.
	towns_images = [
		{**c, "blurb": c["label"], "url": request.url_for("towns", path=c["filename"]).path}
		for c in cites_de_depart(get_doc)
	]
	return templates.TemplateResponse(
		request=request,
		name ="user_home_telluris.html",
		context= {
			"user_doc": current_user,
			"characters": characters,
			"title": 'Your domain',
			"races" : races,
			"races_proximity" : races_proximity,
			"vocations" : vocations,
			"vocations_proximity" : vocations_proximity,
			"characters_images": characters_images,
			"towns_images": towns_images,
			"xp_coeff": character_stats.XP_COEFF,
			# Choix du sort de départ à la création : vocations « pures magiciennes »
			# + sorts niveau 0 par vocation (id, nom, icon, description).
			"sort_vocations_depart": list(character_stats.SORT_VOCATIONS_DEPART),
			"sorts_depart": sorts_util.sorts_depart_par_vocation(find_docs, vocations),
			# Compétences niveau 0 par vocation : les vocations HORS sort_vocations_depart
			# choisissent une compétence à la place du sort (complément exact, dérivé client).
			"competences_depart": competences_util.competences_depart_par_vocation(find_docs),
		}
	)
	
# ⚠️ `def`, PAS `async def` : l'accès base est synchrone — en coroutine il gèlerait la boucle
# d'événements (donc TOUS les joueurs) le temps de la requête ; en `def`, FastAPI l'exécute
# dans son threadpool. Cf. telluris-db § Endpoints hors de la boucle.
@app.get("/play", response_class=HTMLResponse)
def get_playground(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	if not current_user:
		return RedirectResponse(url="/auth")
	
	user_id = current_user["_id"]
	db_user = get_doc(user_id)
	if not db_user:
		return RedirectResponse(url="/auth")
	
	# Selected character for current user
	character = get_selected_character(current_user)

	if not character:
		return RedirectResponse(url="/auth")

	# Combats : on ne peut pas abandonner un combat actif en quittant la page.
	# Un combat actif → on y retourne ; les combats terminés → récompense (filet de
	# sécurité, idempotent) puis nettoyage.
	user_combats = find_docs({"type": "combat", "user_id": user_id}) or []
	combats_termines = []
	for c in user_combats:
		if c.get("character_id") != character["_id"]:
			continue
		if c.get("status") == "active":
			return RedirectResponse(url=f"/combat/{c['_id']}")
		finalize_combat(c)  # filet de sécurité, idempotent
		# ⚠️ Le doc n'est PAS supprimé ici : il porte encore son `butin_disponible`, et le sol
		# doit être persisté avant qu'il ne disparaisse (suppression après le save, plus bas).
		combats_termines.append(c)
	# Relire le personnage frais juste avant le rendu : issue d'un combat 
	character = get_doc(character["_id"]) or character
	# FILET : quitter la page de combat sans cliquer « Récupérer et continuer » ne perd plus le
	# butin — ce que personne n'a emporté tombe au SOL (transitoire, perdu au premier pas), où
	# une carcasse trop lourde redevient débitable. ⚠️ APRÈS la relecture ci-dessus :
	# `finalize_combat` relit et sauve SA propre copie du personnage, muter la copie périmée
	# écraserait l'XP qu'il vient d'écrire. Chemin SILENCIEUX (aucun toast) : la pile se voit
	# dans la section « ⬇️ Au sol » de la fiche 🎒. La garde `butin_collectes` rend l'appel
	# inerte quand /collect a déjà tout versé.
	butin_au_sol = [v for c in combats_termines for v in verser_butin_au_sol(character, c)]

	vocations = get_doc("rules:vocations")
	vocation = next((v for v in vocations["value"] if v["id"] == character["voc"]), None)
	races = get_doc("rules:races")
	race = next((r for r in races["value"] if r["id"] == character["race"]), None)
	# Chambres d'auberge délaissées au-delà du délai de grâce : reprises par l'aubergiste,
	# coffre perdu (paresseux, avant de relire le lieu : on a pu y être ressorti).
	chambres_reprises = proprietes_util.appliquer_reprises(
		character, proprietes_util.catalogue(get_doc), get_doc, save_doc, delete_doc)
	lieu = character.get("lieu",character["cite"])
	grid_doc = get_doc(lieu)
	# Propriété de joueur : location périmée PARESSEUSEMENT, et expulsion si l'on se trouve
	# dans un bien qui ne nous admet plus (vendu/abandonné pendant qu'on y était, chambre
	# d'autrui) — on ressort sur la case d'où part sa porte, qui n'existe peut-être plus.
	if proprietes_util.est_propriete(grid_doc):
		if proprietes_util.traiter_expiration_location(grid_doc):
			save_doc(grid_doc)
		if not proprietes_util.acces_propriete(character, grid_doc)[0]:
			_origine = grid_doc.get("origine") or {}
			_opos = _origine.get("pos") or [0, 0]
			character["lieu"] = _origine.get("lieu") or character["cite"]
			character["position"] = {"x": _opos[0], "y": _opos[1]}
			save_doc(character)
			lieu = character["lieu"]
			grid_doc = get_doc(lieu)
	# Implantation (voie de colonisation) : le temps écoulé est rattrapé PARESSEUSEMENT par la
	# présence du fondateur ou d'un associé ; un changement de palier a pu changer la grille
	# sous les pieds de quiconque s'y trouvait — on le ramène à la première entrée.
	est_implantation = colonisation_util.est_implantation(grid_doc)
	role_implantation, colonie_evenements, colonie_reperes, colonie_attaque = None, [], [], False
	if character.get("association") or character.get("demande_association"):
		if colonisation_util.synchroniser_association(character, get_doc):
			save_doc(character)
	if est_implantation:
		_reg_col = colonisation_util.regles(get_doc)
		role_implantation = colonisation_util.role_de(character, grid_doc)
		# Fondateur, associé ou soutien sur place : l'implantation n'est pas abandonnée.
		if colonisation_util.marquer_presence(grid_doc, role_implantation, _reg_col):
			save_doc(grid_doc)
		# Le lieu modèle a pu être retouché (entrées 🚪, grille) : sortie, bâtiments et portes le suivent.
		colonisation_routes.suivre_modele_ici(grid_doc, _reg_col)
		_pos = character.get("position") or {}
		_entrees = colonisation_util.entrees_de(grid_doc)
		if _entrees and not colonisation_util.case_marchable(grid_doc, _pos.get("x", -1), _pos.get("y", -1)):
			character["position"] = {"x": _entrees[0][0], "y": _entrees[0][1]}
			save_doc(character)
		if colonisation_util.vaut_presence(role_implantation):
			_site_col = colonisation_routes.site_de(grid_doc, _reg_col)
			_emp_col = colonisation_util.employes_effectifs(grid_doc, get_doc)
			colonie_evenements = colonisation_routes.rattraper_ici(
				character, grid_doc, _reg_col, role_implantation, _site_col, _emp_col)
			# Présent, il peut être pris dans une attaque : elle se JOUE (§ 6).
			if colonisation_util.attaque_presente(grid_doc, _reg_col, _site_col, _emp_col):
				save_doc(grid_doc)
		colonie_attaque = bool(grid_doc.get("attaque_en_cours")) and colonisation_util.vaut_presence(role_implantation)
		colonie_reperes = colonisation_util.reperes_carte(grid_doc, _reg_col)
		# Colons escortés : ils s'installent à l'arrivée (§ 10, « Amener des colons »).
		if character.get("colons"):
			_n = colonisation_util.deposer_colons(character, grid_doc, _reg_col,
												  colonisation_util.employes_effectifs(grid_doc, get_doc))
			save_doc(grid_doc)
			save_doc(character)
			if _n:
				colonie_evenements.append(f"{_n} colon(s) s'installent.")
	# Bouton « Fonder » : son `<li>` est émis sur toute carte de pays à qui tient une charte
	# (`colonie_fonder_li`), VISIBLE seulement là où la case peut être fondée (`colonie_offre`,
	# même jugement que `peut_fonder` : jamais sur un point de connexion). Un pas ne recharge
	# pas la page : `move_character` renvoie `colonie_offre`, le client le bascule. La charte
	# s'achète au bureau d'un maître de guilde (bouton « 📜 Charte de colonisation »).
	colonie_fonder_li = (bool(grid_doc) and grid_doc.get("categorie") == CATEGORIE_PAYS
						 and bool(colonisation_util.charte_de(character)))
	colonie_offre = colonie_fonder_li and colonisation_util.offre_fonder(
		character, grid_doc, character.get("position") or {}, get_doc, find_docs, connexions_du_lieu)
	# Auberge d'une cité : on y trouve des colons, pour qui fonde ou s'associe (§ 10).
	colonie_colons = (auberge_util.lieu_est_taverne(grid_doc) and not colonisation_util.est_sous_lieu(grid_doc)
					  and bool(colonisation_util.implantations_de(character) or character.get("association")))
	colonie_maison_guilde = bool(grid_doc) and colonisation_util.est_sous_lieu(grid_doc) \
		and grid_doc.get("categorie") == "guilde_colonie"
	colonie_charte = (colonisation_util.est_bureau_de_guilde(grid_doc)
					  and colonisation_util.rang_suffisant(character, colonisation_util.regles(get_doc)))
	# Atelier : chaque visite du lieu lance un tick marché (approvisionnement + production +
	# écoulement PNJ des produits finis), comme à chaque vente. On ne déclenche que s'il y a de la
	# matière/produits en stock OU un approvisionnement configuré pour la catégorie (sinon le lieu
	# ne pourrait jamais s'amorcer) ; on ne persiste que si quelque chose a changé. Une étable,
	# sans recette ni appro, s'amorce aussi : elle puise au flux le harnachement qu'elle revend.
	if grid_doc and (grid_doc.get("stock_matieres") or grid_doc.get("stock_vente")
			or appro_leaves_lieu(grid_doc) or montures_util.lieu_vend_montures(grid_doc)):
		# Recettes passées explicitement, comme sell_item / convertir_apres_achat. Un
		# scriptorium y ajoute son petit lot de recettes VIRTUELLES (sort/recette/carte),
		# scopées à SON lieu_parent — cf. utils/scriptorium.recettes_effectives.
		# Flux de la cité : la boutique y puise ce dont ses recettes ont besoin et y reverse
		# une part de ce que les PNJ lui prennent. `flux_cite` rend None hors d'une ville.
		cite_id = grid_doc.get("lieu_parent")
		flux = flux_cite(get_doc(cite_id) if cite_id else None)
		if tick_atelier(grid_doc, scriptorium_util.recettes_effectives(grid_doc, find_docs, get_doc, save_doc), flux):
			save_doc(grid_doc)
		persister_flux(flux, save_doc)
	# Courses de transport échues : l'expiration est PARESSEUSE (aucun tick de fond dans le
	# jeu) — on la solde à chaque point de passage. La sanction de réputation part avec.
	transports_echoues = transport_util.traiter_expirations(
		character, quetes.now_epoch(), get_doc, save_doc)
	# PNJ de lieu : tirage de présence à l'ENTRÉE (persisté → un refresh ne re-tire pas), une
	# probabilité par entrée et les présences CUMULABLES — plusieurs PNJ peuvent tenir le lieu.
	# Un magasin n'a pas de champ `pnj` : son tenancier est dérivé de sa catégorie.
	# Écriture dans le GET assumée (précédent : tick_atelier) ; un conflit de save serait
	# rejoué au prochain rendu, on ne lève pas de 409 ici.
	change = bool(transports_echoues) or bool(butin_au_sol)
	# Une entrée `pnj` peut être CONDITIONNÉE (`conditions`, vocabulaire des barrières de
	# lieu) : Armand ne hèle le joueur au seuil de la grotte que tant que la quête des
	# bûcherons court. L'évaluateur est INJECTÉ — `utils/pnj.py` reste un module minimal.
	conditions_pnj = lambda conds: acces.clauses_remplies(character, conds, get_doc)
	entree_lieu = pnj_util.poser_pnj_present(character, grid_doc,
								  marchand_fn=transport_util.entree_marchand,
								  condition_fn=conditions_pnj)
	change |= entree_lieu
	# PIÈGES du lieu : tirés au même instant, gardés jusqu'à la sortie. Les connexions ne sont
	# lues que pour un lieu tagué (aucun piège sur un passage).
	change |= pieges_exploration.poser(
		character, grid_doc, connexions_du_lieu(grid_doc.get("_id"))
		if pieges_util.parametres_du_tag(grid_doc.get("tags")) else ())
	# Image tirée au sort parmi les `images` du lieu, au même instant que la présence des PNJ
	# (utils/images_lieu.py) : un rafraîchissement ne retire pas, une nouvelle entrée si.
	_image_servable = lambda f: any(images_relais.existe(os.path.join(d, f)) for _r, d in ORIGINES_IMAGE_LIEU)
	# Événements des cités (utils/calendrier.py, utils/fetes.py) : fêtes EN COURS qui concernent
	# ce lieu ou sa cité (forçage du banc 🧪 pour le seul personnage de test). L'image propre à
	# l'événement se tire sur une VUE du lieu ; l'ambiance à l'entrée ; l'annonce une fois par
	# édition. Rien de stocké hors du personnage : la date se calcule.
	now_fete = quetes.now_epoch()
	events_monde = calendrier_util.events_du_monde(find_docs)
	events_lieu = fetes_util.events_ici(
		events_monde, now_fete, grid_doc.get("_id"), calendrier_util.ancetres(grid_doc, get_doc),
		calendrier_util.events_forces(character))
	# Image : fête > NUIT (`images_nuit` du lieu, utils/horaires.py) > ordinaire. La période est
	# celle du personnage (forçage du banc 🧪 compris).
	periode_ici = calendrier_util.periode_effective(character, now_fete)
	vue_fete = fetes_util.vue_image(grid_doc, events_lieu, _image_servable)
	vue_nuit = None if vue_fete else horaires_util.vue_nuit(grid_doc, periode_ici, _image_servable)
	doc_image = vue_fete or vue_nuit or grid_doc
	change |= images_lieu_util.poser_image_tiree(character, doc_image, _image_servable, entree_lieu)
	# Ambiance et musique : les seuls `lieux` de l'événement ; l'annonce, toute la cité.
	events_ses_lieux = fetes_util.dans_ses_lieux(events_lieu, grid_doc.get("_id"))
	change |= fetes_util.poser_ambiance(character, grid_doc.get("_id"), events_ses_lieux, entree_lieu)
	annonces_fete, _vus_change = fetes_util.annonces_a_montrer(character, events_lieu, now_fete, events_monde)
	change |= _vus_change
	# Informateur de taverne (🔎 renseignement) : même sémantique de tirage à l'entrée. Index
	# vide : la méthode d'informateur s'exerce sur des prédicats sans géographie (taverne).
	change |= renseignement_util.poser_informateur(
		character, grid_doc, renseignement_util.regles_de(get_doc), {})
	# Réception de guilde : tableau des recrues purgé puis complété au passage, comme à
	# l'ouverture du panneau de recrutement. Sans cela, des recrues toutes périmées (personne
	# n'a rouvert le tableau) privent la pièce de son 🔎 — la méthode `recrues` interroge les
	# recrues offertes. Tableau déjà plein ⇒ aucune écriture ; n'écrit que des docs `aventurier`.
	if grid_doc.get("categorie") == "guilde_aventurier":
		try:
			recrutement_util.remplir_tableau_recrues(grid_doc, character)
		except Exception as e:
			print(f"[play] tableau des recrues illisible ({grid_doc.get('_id')}) : {e}")
	# Les PNJ arrêtés pour cette entrée sont résolus AVANT l'offre de course : c'est parmi eux
	# qu'on cherche celui qui porte une course écrite (`services.transport.offre`), auquel cas
	# le lieu n'a pas à être un magasin (le réceptionniste de la guilde confie sa mission
	# d'initiation). ⚠️ Le donneur se CHERCHE (`donneur_present`) au lieu d'être le premier
	# venu : depuis le cumul des présences, un PNJ muet placé en tête de liste ferait taire
	# en silence l'offre de son voisin.
	# ⚠️ `toutes_cases` : un PNJ posté sur certaines cases (`cases`) est tiré pour TOUT le lieu
	# — ses offres aussi, prêtes quand on le rejoint ; seule sa ligne d'action suit la case.
	pnj_entrees = pnj_util.entrees_pnj_actives(character, grid_doc,
								  transport_util.entree_marchand, conditions_pnj,
								  toutes_cases=True)
	pnj_paires = [(e, get_doc(e["character"])) for e in pnj_entrees]
	pnj_paires = [(e, d) for e, d in pnj_paires if d]
	# PNJ à PLUSIEURS offres par service (`offres`, Maëlys) : l'offre proposée est tirée à
	# l'entrée (persistée, même sémantique que pnj_present), puis chaque doc est remplacé par
	# sa VUE — un seul bloc par service — avant tout tirage d'offre et tout calcul de badge.
	change |= offres_util.poser_offres_tirees(character, grid_doc, [d for _, d in pnj_paires])
	pnj_paires = [(e, offres_util.vue_pnj(d, character, grid_doc)) for e, d in pnj_paires]
	# Offre de course : tirée à l'entrée, persistée (même sémantique que pnj_present).
	change |= transport_util.poser_transport_offert(character, grid_doc, find_docs, get_doc,
													pnj_doc=transport_util.donneur_present(
														[d for _, d in pnj_paires]))
	# Offre d'ESCORTE : même sémantique, même recherche de donneur. L'ENTRÉE du lieu part avec —
	# c'est elle qui porte la `progeniture` d'un tenancier (le doc `pnj:marchand_*` est
	# générique, deux boutiques d'un même métier le partagent).
	# Demande de SECOURS entendue au comptoir et laissée sans réponse : quitter le lieu, c'est refuser.
	secours_refuse = secours_util.refus_au_depart(character, grid_doc.get("_id"))
	change |= bool(secours_refuse)
	entree_esc, pnj_doc_esc = escorte_util.donneur_present(pnj_paires, character)
	change |= escorte_util.poser_escorte_offerte(character, grid_doc, find_docs, get_doc,
												 pnj_doc=pnj_doc_esc, entree=entree_esc)
	# Compagnons : départs volontaires paresseux (affinité tombée sous le seuil pendant
	# l'absence) — les docs `aventurier:*` sont annexes, persistés séparément ; le retrait
	# du groupe part avec le save du personnage ci-dessous. Toast au rendu.
	# Offre d'épreuve de RANG : au comptoir de guilde avec PNJ présent, tirée à l'entrée (même
	# sémantique que l'offre de course). Hors comptoir, purge un éventuel reliquat d'offre.
	change |= chasse_util.poser_rang_offert(character, grid_doc, get_doc, find_docs,
		pnj_present=bool(pnj_paires))
	compagnons_partis = recrutement_util.departs_volontaires(character, get_doc)
	for _av in compagnons_partis:
		save_doc(_av)
	change |= bool(compagnons_partis)
	# Compagnon-JOUEUR : ce que mes clones (mon personnage engagé par d'autres) ont gagné
	# depuis mon dernier passage — XP et part de butin, encaissées par DELTA (idempotent).
	# L'offre (doc annexe) est sauvée à part ; le principal part avec le `change` ci-dessous.
	_offre_services = get_doc(mercenaires_util.id_offre(character["_id"]))
	gains_services = mercenaires_util.encaisser(character, _offre_services, get_doc)
	if gains_services["offre_mutee"]:
		save_doc(_offre_services)
	change |= bool(gains_services["xp"] or gains_services["cuivre"])
	# ⚠️ AUCUNE purge de sorts : un sort appris l'est à vie, changement de vocation compris
	# (seul l'APPRENTISSAGE suit la vocation courante, cf. sorts.niveau_ecole).
	# VOL MAGIQUE éteint au-dessus de l'eau ou d'une falaise hors d'un pas (fin de combat —
	# la position d'exploration est celle d'avant la rencontre) : chute PARESSEUSE, ici.
	chute_vol = vol_util.chute_exploration(character, grid_doc)
	change |= bool(chute_vol)
	_compagnons = recrutement_util.groupe_effectif(character, get_doc)
	_a_sauver = []
	# AURAS hors combat : tout le groupe profite de celles de chacun (`auras_recues`),
	# reposées paresseusement ici — un compagnon parti ou une aura apprise se voit au
	# prochain rendu. Compagnons persistés à part.
	_montures = montures_util.montures_effectives(character, get_doc)
	# Effets en TEMPS RÉEL échus (réveil chez soi, `expire_a`) : purgés PARESSEUSEMENT ici, sans
	# attendre un pas — sinon un bonus échu compterait tant que le joueur ne bouge pas.
	_maintenant = consommables.now_epoch()
	change |= bool(consommables.purger_expires(character, _maintenant))
	for _doc in [*_compagnons, *_montures]:
		if consommables.purger_expires(_doc, _maintenant) and _doc not in _a_sauver:
			_a_sauver.append(_doc)
	for _m in competences_util.appliquer_auras_groupe([character, *_compagnons], _montures):
		if _m is character:
			change = True
		elif _m not in _a_sauver:
			_a_sauver.append(_m)
	for _av in _a_sauver:
		save_doc(_av)
	# Intervalle : recharger la page n'écrit pas le personnage à chaque fois.
	if marquer_joue(character, intervalle=60):
		change = True
	sauve = save_doc(character) is not None if change else True
	# Cote du comptoir : APRÈS le save (conflit ⇒ le refus se rejouera au prochain rendu, une fois).
	if not sauve or not (secours_refuse and secours_util.sanctionner(
			character, secours_refuse, secours_util.perte_refus(), get_doc, save_doc)):
		secours_refuse = None
	# Combats terminés : supprimés SEULEMENT une fois le personnage sauvé — sur conflit, le
	# butin resté au doc combat sera reversé au sol au prochain /play plutôt que de partir
	# avec lui. La garde `butin_collectes` rend ce rattrapage inoffensif s'il a déjà eu lieu.
	for c in combats_termines:
		delete_doc(c)
	# Une ligne d'action par PNJ présent, dans l'ordre du lieu, chacune avec SA marque.
	# Indicateurs « ! » / « ? ». Le badge d'un 🗣 est la plus forte marque des choix visibles du
	# nœud d'ouverture — donc EXACT par construction, contrairement à un « ! » posé sur une
	# porte voisine (dont l'offre n'est tirée qu'à l'entrée : cf. utils/indicateurs). ⚠️ Chemin
	# LECTURE SEULE : il n'arme aucun `delai_min` et ne verse aucune récompense de relation.
	# `ici` : faux pour un PNJ posté sur d'AUTRES cases (`cases`) — sa ligne est émise masquée,
	# et `pnjs_ici` de `move_character` la bascule à chaque pas (un pas ne recharge pas la page).
	_ici = {e.get("character") for e in pnj_util.entrees_pnj_actives(
		character, grid_doc, transport_util.entree_marchand, conditions_pnj)}
	pnjs_presents = [
		dict(pnj_util.pnj_payload(e, d),
			 marque=pnj_router_marque_pnj(character, d, grid_doc, e),
			 ici=e.get("character") in _ici)
		for e, d in pnj_paires
	]
	lieux_marques = indicateurs_util.marques_lieux(character)
	# Énigmes à bouton OUVRABLES ici (utils/enigmes.py) ; le serveur revérifie à l'ouverture.
	enigmes_ici = enigmes_util.enigmes_du_lieu(find_docs({"type": "enigme"}), character, conditions_pnj)
	position = character.get("position", {"x" : 1 ,"y" : 1})
	# Carte de ville : le bruit n'y agit qu'aux cases à rencontres (hors des remparts).
	_ville_ici = lieu_est_ville_image(grid_doc)
	links = get_lieu_links(current_user)
	# Gestion de la grille
	dimensions = grid_doc.get("dimensions",None)
	image = images_lieu_util.image_effective(character, doc_image, _image_servable)
	# PNJ présent : l'entrée du lieu peut fournir une variante d'image AVEC le PNJ visible
	# (repli silencieux sur l'image de base — ex. version « _vide » — si absente du disque).
	# ⚠️ Une seule image de fond pour le lieu : le PREMIER présent qui en propose une la donne
	# (deux variantes ne se superposent pas, il n'y a qu'un décor).
	# Une image de fête ou de nuit EST la scène : aucune variante « avec le PNJ » (`variante_pnj`).
	image = images_lieu_util.variante_pnj(
		pnjs_presents, bool(vue_fete or vue_nuit),
		lambda f: images_relais.existe(os.path.join(TOWNS_IMAGES_PATH, f))) or image
	# Origines servables, dans l'ordre (utils/lieux.ORIGINES_IMAGE_LIEU) : towns, maps, battle_maps, puis pnj — la
	# scène d'un portrait sert de décor sans copie (boutiques du marché du Dôme).
	image_route, image_path = next(((r, images_relais.chemin(os.path.join(d, image))) for r, d in ORIGINES_IMAGE_LIEU
									if image and images_relais.existe(os.path.join(d, image))), (None, None))
	if not image_route:
		raise HTTPException(status_code=404, detail=f"Image introuvable : {image}")
	with Image.open(image_path) as img:
		# Récupérer les dimensions (largeur, hauteur)
		largeur, hauteur = img.size
		if dimensions:
			# Pas d'arrondi : une case peut faire 15,64 px (1408/90). Arrondie à 16, l'erreur
			# se cumule par colonne et décale le jeton de ~x×0,36 px (≈2 cases en x=81).
			dim_x = largeur/dimensions["x"]
			dim_y = hauteur/dimensions["y"]
		else:
			dim_x = largeur
			dim_y = hauteur

	access = get_lieu_directions(current_user, grid_doc, position)

	# Marqueurs de TOUTES les connexions de la carte (pays comme ville), filtrées comme la liste
	# des sous-lieux ; couleur et pictogramme selon le lieu destination (`enseignes_icones`).
	# Le voile du hors-pays (cases à 0) reste propre à une carte de PAYS.
	carte_voile = None
	if grid_doc.get("categorie") == CATEGORIE_PAYS and grid_doc.get("cells"):
		carte_voile = voile_hors_pays(grid_doc["cells"])
	passages = passages_du_lieu(character, lieu)
	# Bâtiments posés d'une implantation : pictogramme et halo des REPÈRES (on n'y entre pas).
	passages += colonie_reperes
	# Icônes des implantations du pays (choisies par leur fondateur, imposées dès le Bourg) :
	# toujours visibles, au-dessus de leur case — elles localisent la colonie de loin.
	colonie_icones = []
	cite_icones = []
	if grid_doc.get("categorie") == CATEGORIE_PAYS:
		# Icônes des cités reliées au pays, au barycentre de leurs points de connexion
		# (`utils/icones_cites.py`) : propre à la cité, sinon celle de son type dans sa région.
		cite_icones = icones_cites_util.icones_cites(
			connexions_du_lieu(lieu), lieu, get_doc, connexion_cachee(character, lieu),
			get_doc("rules:regions"), colonisation_routes.fichiers_towns())
		_imps = find_docs({"type": colonisation_util.TYPE_DOC, "lieu_parent": lieu},
						  ["_id", "label", "palier", "icone_carte", "origine"]) or []
		if _imps:
			colonie_icones = colonisation_util.icones_carte(_imps, colonisation_util.regles(get_doc),
				colonisation_routes.fichiers_towns(), colonisation_routes.regions_du_monde())
	# Rayon de visibilité des marqueurs (Tchebychev) : 2 cases dans une ville (rues denses,
	# boutiques serrées), 1 ailleurs.
	rayon_passage = 2 if grid_doc.get("categorie") == "ville" else 1
	# Traces de la pire menace possible à la position (`utils/traces.py`) : annoncées au
	# chargement, puis à chaque pas qui change la lecture (bloc `traces` de move_character).
	# ⚠️ `lieu` est ici l'IDENTIFIANT ; le doc est `grid_doc`.
	traces_ici = traces_util.traces_ici(character, grid_doc, get_doc, find_docs,
										expedition_util.membres(character, get_doc),
										lieu_est_ville_image(grid_doc))

	# Propriétés : `est_propriete` ouvre le panneau « 🏠 » du bien où l'on se tient. Dans une
	# propriété, chaque visite RATTRAPE le temps écoulé (`utils/echanges_cite` : une passe par
	# heure réelle environ, plafonnée) — production, échanges avec les boutiques de la cité,
	# récoltes. Le propriétaire n'a même pas à entrer : n'importe quel lieu de sa cité rattrape
	# ses biens. Les marchands se présentent ensuite comme les PNJ d'un lieu (plus bas).
	# ⚠️ ICI et pas plus bas : le relevé de caisse SAUVE le personnage, et à partir de la ligne
	# « Dérivées bufées » ce dict est DÉCORÉ pour le template (inventaire/slots/sol remplacés par
	# les docs item RÉSOLUS, `derived_stats`, `niveau`, `rang`…). Sauvé après, il écrivait en
	# base des copies complètes des docs item à la place des références.
	est_propriete = proprietes_util.est_propriete(grid_doc)
	dort_chez_soi = est_propriete and proprietes_util.peut_dormir(character, grid_doc)
	_cat_proprietes = proprietes_util.catalogue(get_doc)
	role_propriete = proprietes_util.role_de(character, grid_doc) if est_propriete else None
	releve_caisse = 0
	gain_echanges = 0
	_employes = []
	if est_propriete:
		_employes = proprietes_util.employes_effectifs(grid_doc, get_doc)
		_bilan = echanges_cite.rattraper(grid_doc, _cat_proprietes, get_doc, find_docs, employes=_employes)
		echanges_cite.persister(_bilan, save_doc)
		if role_propriete == proprietes_util.PROPRIETAIRE:
			gain_echanges += _bilan["gain"]
	if character.get("proprietes"):
		gain_echanges += echanges_cite.rattraper_biens(
			echanges_cite.biens_a_rattraper(character, grid_doc, get_doc), _cat_proprietes,
			get_doc, find_docs, save_doc, exclure=(grid_doc.get("_id"),))
	# Intendant au Bureau administratif : la caisse est relevée à l'arrivée du maître.
	# Les caisses d'abord (jamais de double relevé), le personnage ensuite.
	if (est_propriete and role_propriete == proprietes_util.PROPRIETAIRE
			and proprietes_util.releve_auto(grid_doc, _cat_proprietes, _employes)):
		_ateliers = [_e for _e in _employes if proprietes_util.est_atelier(_e)]
		releve_caisse = proprietes_util.relever_caisse(_ateliers)
		if releve_caisse:
			for _e in _ateliers:
				save_doc(_e)
			credit_character(character, releve_caisse)
			save_doc(character)

	# Dérivées bufées (équipement, passives, consommables/sorts), charge max exceptée : elle
	# reste brute, c'est la limite réellement appliquée par la garde de surcharge. Les stats
	# BRUTES restent la référence des plafonds/coûts d'XP (stat_caps, dans bloc_fiche).
	# Les stats dérivées ne sont jamais stockées.
	character["derived_stats"] = fiche_util.derived_de(character)
	character["niveau"] = compute_character_level(character.get("xp_total", 0))

	# Rang de guilde affiché = le MEILLEUR obtenu, toutes cités confondues (`rangs_guilde`
	# est par cité) ; le détail par ville alimente l'infobulle au survol.
	rangs_guilde = character.get("rangs_guilde") or {}
	character["rang"] = chasse_util.meilleur_rang(rangs_guilde)
	character["rangs_guilde_title"] = chasse_util.rangs_guilde_title(rangs_guilde, get_doc)

	# Résolution inventaire : références → documents complets (poids d'instance inclus)
	character["inventaire"] = [
		doc for ref in character.get("inventaire", [])
		if (doc := resolve_item_ref(ref))
	]
	# Résolution slots : références → documents complets (None si vide)
	character["slots"] = {
		slot: resolve_item_ref(ref) if ref else None
		for slot, ref in character.get("slots", {}).items()
	}
	# Résolution des objets au sol (transitoires) : références → documents complets
	character["objets_au_sol"] = [
		doc for ref in character.get("objets_au_sol", [])
		if (doc := resolve_item_ref(ref))
	]

	# Contenu des onglets Stats et ⚡ (plafonds, seuils d'XP, profil modifié, sorts, écoles,
	# compétences) : SOURCE UNIQUE `utils/fiche.bloc_fiche`, partagée avec la fiche d'un
	# compagnon (GET /api/groupe/compagnon/{id}) — le client rend les deux avec les mêmes
	# fonctions, sous les mêmes clés.
	fiche_bloc = fiche_util.bloc_fiche(character, get_doc, find_docs, race or {})

	# Pas de mesure du portrait ici : la fiche sert aussi les COMPAGNONS, dont l'image n'a pas
	# les dimensions de celle du joueur. La taille native est mesurée dans le navigateur
	# (naturalWidth/Height, cf. makePortraitViewport) — la mesurer ici la figerait sur le
	# personnage de la page. (La page de combat, elle, garde sa mesure : cf. /combat.)

	# Quêtes : suivi rendu serveur dans l'onglet 📜 de la fiche (progression + récompenses).
	# `quete_detail` lit l'inventaire pour la progression des collectes (item_ref_id gère les
	# refs déjà résolues en docs ci-dessus). `est_guilde` conditionne le bouton « Tableau ».
	character["quetes_actives_detail"], character["quetes_terminees_detail"] = quetes.fiche_details(character)
	est_guilde = (grid_doc.get("categorie") == "guilde_aventurier")

	# Recrutement : `est_recrutement` conditionne le bouton « Recrues » (le contrôle de la
	# carte d'aventurier se fait à l'ouverture du board — 403 explicite).
	est_recrutement = recrutement_util.lieu_recrute(grid_doc)

	# Maison de guilde : un contrat d'UNE MISSION s'y signe, s'y rompt sans frais et s'y
	# achève. ⚠️ Variable NOUVELLE — surtout pas `est_guilde`, qui doit rester strictement
	# `categorie == "guilde_aventurier"` : c'est elle qui conditionne le bouton « Tableau
	# des quêtes », et l'élargir ouvrirait un tableau là où il n'y en a pas.
	lieu_de_guilde = recrutement_util.lieu_de_guilde(grid_doc)

	# Étable : `est_etable` conditionne le bouton « Montures ». Pas de contrôle d'accès
	# ici (ni carte, ni relation) — acheter une bête de somme ne demande rien d'autre
	# que de l'argent, contrairement au tableau de recrutement.
	est_etable = montures_util.lieu_vend_montures(grid_doc)

	# Taverne : `est_auberge` conditionne le bouton « Salle commune ». Aucun contrôle d'accès
	# non plus — on entre dans une auberge comme dans une étable ; c'est l'écriture d'une
	# annonce qui demande quelque chose (papier, encre, plume), pas la porte.
	est_auberge = auberge_util.lieu_est_taverne(grid_doc)

	# Scriptorium : `est_scriptorium` conditionne le bouton « Écrire ». Aucun contrôle
	# d'accès (comme l'auberge/l'étable) — c'est l'écriture elle-même qui demande papier,
	# encre et plume, pas la porte.
	# Un bien dont la bibliothèque est tenue en est un (vue en mémoire, jamais sauvée).
	est_scriptorium = scriptorium_util.lieu_est_scriptorium(proprietes_util.lieu_effectif(grid_doc, get_doc))

	# 🔎 Se renseigner : dès qu'une méthode du groupe s'exerce ici (ou l'informateur est là).
	renseignement_dispo = renseignement_routes.disponible(character)

	# Commande : DEUX flags, et ils ne disent pas la même chose.
	# `est_commande` (dérivé : le lieu a-t-il des recettes ?) ouvre la section « Commande » du
	# panneau marchand — tout atelier refait ce qu'il sait faire. `est_sur_mesure` n'ouvre que
	# le bouton « Sur mesure » : chez un artisan ordinaire il ne doit pas exister du tout,
	# sans quoi l'interface laisserait croire qu'on peut y faire inventer quelque chose.
	# Une étable prend commande du harnachement que fabriquent les boutiques de SA cité : elle
	# seule paie la lecture des voisines (`lieu:` hors cache de requête).
	est_commande = commande_util.lieu_prend_commandes(
		grid_doc, get_doc,
		commande_util.voisins_cite(grid_doc, find_docs)
		if commande_util.lieu_commande_revente(grid_doc) else None)
	est_sur_mesure = commande_util.lieu_fabrique_sur_mesure(grid_doc)
	# Artisan de légende (utils/artisans_legende.py) : un comptoir de sur-mesure SEUL, sans rayon,
	# ouvert après son épreuve.
	est_artisan_legende = artisans_legende.ouvert(character, grid_doc)
	est_commande = est_commande or est_artisan_legende
	# « Passer la nuit » est une action de la SIDEBAR, pas du panneau : elle doit donc être
	# servie ici. Le log part avec — le client l'égrène PENDANT que le POST est en vol, et
	# il ne l'aurait pas en main s'il fallait d'abord ouvrir la salle commune. Même raison
	# que la `compagnie` : sinon l'information n'apparaîtrait qu'après ouverture du panneau.
	# Propriétés : `est_propriete` ouvre le panneau « 🏠 » du bien où l'on se tient ;
	# `proprietes_offre` ouvre celui d'acquisition (zone habitable peinte sur CETTE case
	# d'une ville, ou chambre à louer dans une auberge). Chez soi, la nuit est GRATUITE et
	# passe par le même flux que celle de l'auberge (`routers/auberge._acces_nuit`).
	# (`est_propriete`, `dort_chez_soi`, rattrapage et relevé de caisse : calculés plus haut,
	# AVANT la décoration du personnage pour le template.)
	proprietes_ateliers = []
	caisse_accessible = False
	if est_propriete:
		# Même source que la resync d'embauche/renvoi (`routers/proprietes`, clé `sidebar`).
		_vue = proprietes_util.vue_sidebar(grid_doc, _cat_proprietes, _employes, role_propriete)
		proprietes_ateliers = _vue["ateliers"]
		caisse_accessible = _vue["caisse_accessible"]
		# La section « Commande » du panneau marchand doit exister : c'est le choix du
		# marchand qui l'active ou non côté client (catalogue / grande maison).
		est_commande = est_commande or bool(proprietes_ateliers)
	proprietes_offre = proprietes_util.offre_ici(
		grid_doc, character.get("position"), est_auberge, _cat_proprietes, get_doc)
	auberge_nuit = ({
		"cout": 0 if dort_chez_soi else auberge_util.cout_nuit(grid_doc, calendrier_util.facteur_auberge(
			grid_doc, events_monde, now_fete, get_doc, calendrier_util.events_forces(character))),
		"log": auberge_util.messages_nuit(colonisation_util.lieu_de_nuit(grid_doc, get_doc), auberge_util.NUIT_LOG_LIGNES,
										   chez_soi=dort_chez_soi),
		# Une nuit par jour de Telluris : secondes réelles avant la prochaine (0 = permise).
		"attente_s": auberge_util.nuit_attente_s(character, auberge_util.now_epoch()),
	} if (est_auberge or dort_chez_soi or est_implantation) else None)

	# Ressource récoltable (événement de zone « ressource ») : résolue pour l'affichage initial
	# du bouton « Récolter » dans la sidebar (champ transitoire posé par move_character).
	ressource_recoltable = None
	_rec_ref = character.get("ressource_recoltable")
	if _rec_ref:
		_rec_doc = resolve_item_ref(_rec_ref)
		if _rec_doc:
			ressource_recoltable = {
				"item": _rec_doc.get("item"),
				"nom": _rec_doc.get("nom", "Ressource"),
				"icon": _rec_doc.get("icon", "🌿"),
				"poids": _rec_doc.get("poids", 0),
				"a_couper": bois.item_est_coupable(_rec_doc),
			}

	# Relations de lieu : vue agrégée des relations marchandes du personnage (docs
	# type:"relation"). Échelle 0–100 (neutre 50 ; 0 = transactions interdites), distincte
	# des affinités PNJ (0–100, neutre 50, champ affinites_detail). Rendu serveur dans l'onglet 🤝 ;
	# le même payload est resynchronisé côté client via quotes/marchander (renderFicheRelations).
	relations_lieux = relations_lieux_payload(character)

	# Focalisation : état (boutons 🧭/🎯) + guidage éventuel vers un lieu, servis au rendu
	# initial (le changement de lieu recharge la page → l'état doit survivre au reload).
	focalisation_payload = focalisation.payload_client(character, get_doc)
	guidage_payload = focalisation.guidage(character, grid_doc, find_docs, get_doc)
	# Activité du moment : menu ⋮ du bouton « ⌛ Attendre un tour » (utils/activites.py).
	activites_payload = activites_util.activites_du_lieu(
		zones_util.peupler_lieu(grid_doc, get_doc), get_doc, character.get("position")) if grid_doc else []

	# Intro narrative : overlay au premier rendu (tant qu'aucune raison de fuite n'est
	# choisie) — le bloc de personnalisation vit sur le doc lieu de la cité.
	intro_payload = intro_util.payload_overlay(character, grid_doc)
	# UNE musique par page (utils/musique.py) : l'intro (écran-seuil → conclusion, rechargements
	# compris), sinon la FÊTE en cours (même dans une taverne), sinon la taverne (un morceau au hasard de `sounds/taverne/<région>`, sinon de
	# `sounds/taverne`), sinon celle du LIEU (`musique` du doc, même contrat que le donjon :
	# l'antre d'Échidna, la chambre du sceau). Région lue pour une taverne seulement.
	region_taverne = (zones_util.region_de(grid_doc, get_doc(zones_util.REGLES_REGIONS), get_doc)
		if auberge_util.lieu_est_taverne(grid_doc) else None)
	page_musique = musique_util.musique_de_page(
		intro_util.musique(character, grid_doc),
		auberge_util.musique_taverne(grid_doc, lambda dossier: os.listdir(
			os.path.join(SOUNDS_PATH, dossier)), region_taverne),
		donjon_util.musique_du_donjon(grid_doc),
		donjon_util.musique_du_donjon(fetes_util.musique(events_ses_lieux)))

	return templates.TemplateResponse(
		request=request,
		name ="play_town_telluris.html",
		context= {
			"title": grid_doc.get("label"),
			"image_route": image_route,
			"character": character,
			"lieu": lieu,
			"image": image,
			"position": position,
			"links": links,
			"vocation": vocation,
			# Icône + libellé par vocation : la fiche sert aussi les compagnons, qui n'ont
			# pas forcément la vocation du joueur (cf. openCompagnonSheet).
			"vocations_labels": {
				v["id"]: {"icon": v.get("icon", ""), "label": v.get("label", v["id"])}
				for v in (vocations.get("value") or [])
			},
			"race": race,
			"dimensions": dimensions,
			"dim_x": dim_x,
			"dim_y": dim_y,
			"access" : access,
			"carte_voile": carte_voile,
			"passages": passages,
			"colonie_icones": colonie_icones,
			"cite_icones": cite_icones,
			"rayon_passage": rayon_passage,
			# Déplacement au clic (mode ⚙️) : la grille ENTIÈRE, car le client calcule chemin et
			# cases joignables (aucune règle de marche côté serveur, scripts/deplacement.js).
			"carte_clic": ({"cells": grid_doc["cells"], "nav": grid_doc.get("nav") or {}}
				if dimensions and grid_doc.get("cells") else None),
			"clic_portee": character_stats.CLIC_PORTEE_MAX,
			"pieges_ici": pieges_exploration.vue_client(character, _compagnons),
			"traces": traces_ici,
			# Bruit du groupe (`utils/bruit.py`) : indicateur 🤫/👣/📣, resynchronisé à chaque pas.
			"bruit": bruit_util.bloc_ici(character, grid_doc, get_doc,
				en_mer=traversee_util.en_mer(character), est_ville=_ville_ici,
				rencontres_ici=_ville_ici and zones_util.rencontres_a(grid_doc, position, get_doc)),
			# Règle de marche du pavé : `>= 1` en vol, `=== 1` à pied (scripts/deplacement.js).
			"volant": vol_util.vol_actif(character),
			"chute_vol": chute_vol,
			# Portée réelle d'une arme de jet sur la fiche objet (miroir de combat._weapon_attacks).
			"jet_portee_f_div": character_stats.JET_PORTEE_F_DIV,
			# Aide au démarrage (bouton ? de la carte) : facteur d'armure, table des dés, monnaie.
			"aide_regles": aide_util.regles_aide(),
			# stat_caps, xp_coeff/xp_voc_coeff, xp_niv_prev/next, effets_actifs,
			# caracts_detail, sorts*, competences* — cf. utils/fiche.bloc_fiche.
			**fiche_bloc,
			"lieu_categorie": grid_doc.get("categorie"),
			# Texte d'ambiance libre porté par le doc `lieu:*` (champ `texte`) : affiché en tête
			# de la sidebar, au-dessus des Actions et des Lieux. Champ absent = rien de rendu.
			"lieu_texte": grid_doc.get("texte"),
			"achat_sous_categories": besoins_lieu(grid_doc),
			# Négociant : aucune recette, donc aucun besoin — il achète pourtant tout (utils/negoce).
			"est_negociant": est_negociant(grid_doc),
			"est_guilde": est_guilde,
			"est_recrutement": est_recrutement,
			"lieu_de_guilde": lieu_de_guilde,
			"est_etable": est_etable,
			"est_auberge": est_auberge,
			"est_scriptorium": est_scriptorium,
			"renseignement_dispo": renseignement_dispo,
			"est_commande": est_commande,
			"est_sur_mesure": est_sur_mesure,
			"est_artisan_legende": est_artisan_legende,
			# Pastilles de l'entonnoir du panneau marchand (catalogue statique, cf. utils/filtres_boutique).
			"filtres_boutique": filtres_boutique.catalogue(),
			"auberge_nuit": auberge_nuit,
			"est_propriete": est_propriete,
			"est_implantation": est_implantation,
			"role_implantation": role_implantation,
			"colonie_evenements": colonie_evenements,
			"colonie_offre": colonie_offre,
			"colonie_fonder_li": colonie_fonder_li,
			"colonie_attaque": colonie_attaque,
			"colonie_charte": colonie_charte,
			"colonie_maison_guilde": colonie_maison_guilde,
			"colonie_colons": colonie_colons,
			"proprietes_offre": proprietes_offre,
			"role_propriete": role_propriete,
			"proprietes_ateliers": proprietes_ateliers,
			"releve_caisse": releve_caisse,
			"gain_echanges": gain_echanges,
			"caisse_accessible": caisse_accessible,
			# Compagnons connus + affinités (onglet 🤝 section 👥, rendu client) — resynchronisé
			# après embauche/congédiement/retour de combat.
			"affinites_detail": recrutement_util.affinites_detail_payload(character, get_doc),
			# La compagnie du joueur (badge ✦ sur les cartes de compagnons engagés) : servie
			# ici, sinon elle n'apparaîtrait qu'après ouverture du panneau 👥.
			"compagnie": character.get("compagnie"),
			# Pastille verte du bouton 👥 : un compagnon a-t-il des points d'attribut à
			# répartir ? Servie ici pour la même raison que la compagnie — sans elle, il
			# faudrait ouvrir le panneau pour apprendre qu'il y a quelque chose à y faire.
			"compagnons_points": recrutement_util.compagnons_a_repartir(character, get_doc),
			# Bouton 👥 Groupe masqué tant que personne n'accompagne le joueur.
			"groupe_visible": recrutement_util.groupe_visible(character, get_doc),
			# Compagnons partis d'eux-mêmes pendant l'absence (affinité sous le seuil) : toast.
			"gains_services": {"xp": gains_services["xp"], "cuivre": gains_services["cuivre"]},
			# Demande de secours laissée sans réponse au comptoir qu'on vient de quitter : toast.
			"secours_refuse": ({"titre": secours_refuse.get("titre"), "perte": secours_util.perte_refus()}
							   if secours_refuse else None),
			"compagnons_partis": [
				f"{av.get('prenom', '')} {av.get('nom', '')}".strip() for av in compagnons_partis
			],
			# Les PNJ présents, cumulés : une ligne d'action par PNJ, dans l'ordre du lieu.
			# Chacun porte sa marque « ! »/« ? » (badge de SON bouton 🗣).
			"pnjs_presents": pnjs_presents,
			# Personnes escortées qui ont une voix (`voix_protege`) : on leur parle où que l'on soit.
			"voix_proteges": escorte_util.voix_payload(escorte_util.voix_des_proteges(character, get_doc, find_docs)),
			"enigmes_ici": enigmes_ici,
			# Archives akashiques : livres de la travée (None partout ailleurs, aucune lecture).
			"archives": archives_util.payload(character, grid_doc, get_doc, find_docs),
			# Map {lieu_id: "?"} des lieux où une quête active attend une remise. Elle porte
			# TOUS les lieux concernés (courant compris) — c'est le client qui l'intersecte
			# avec les portes qu'il affiche.
			"lieux_marques": lieux_marques,
			# Courses échues pendant l'absence du joueur : toast d'échec au rendu.
			"transports_echoues": [
				{"titre": q.get("titre", "—"), "sans_sanction": bool(q.get("sans_sanction"))}
				for q in transports_echoues
			],
			"chambres_reprises": chambres_reprises,
			# Événements des cités : date de Telluris (en-tête), fêtes en cours ici, ambiance
			# tirée à l'entrée, annonces à montrer en bulle (une fois par édition).
			"date_telluris": fetes_util.date_payload(now_fete),
			"fetes_ici": [{"id": e["_id"], "nom": e.get("nom", "")} for e in events_lieu],
			# Cycle jour / nuit : paramètres du calendrier pour l'horloge de l'en-tête et le voile
			# de nuit d'un lieu à ciel ouvert (`scripts/cycle.js` refait le calcul, sans requête).
			"cycle": calendrier_util.cycle_payload(now_fete, grid_doc, character),
			# Comptoir clos la nuit (boutique ordinaire, utils/horaires.py) : le bouton 🏷️ le dit ;
			# le serveur refuse achat, vente, marchandage et commandes.
			"comptoir_clos": horaires_util.comptoir_clos(
				proprietes_util.atelier_actif(character, grid_doc, get_doc) or grid_doc, periode_ici),
			# Montrée en bulle à l'ENTRÉE seulement (un rafraîchissement ne la répète pas).
			"ambiance_fete": fetes_util.ambiance(character, grid_doc.get("_id")) if entree_lieu else None,
			"annonces_fete": annonces_fete,
			"intro": intro_payload,
			"page_musique": page_musique,
			"ressource_recoltable": ressource_recoltable,
			# Hache / lame portées par N'IMPORTE QUEL membre de l'expédition (bouton 🪓/🔪) ;
			# resynchronisé par `outils_groupe` de `_inventory_payload`.
			"outils_groupe": expedition_util.outils_partages(character, get_doc),
			"relations_lieux": relations_lieux,
			# Onglet 📖 : le carnet du personnage + son bestiaire. ⚠️ Clé de PREMIER NIVEAU et
			# non `bloc_fiche` : ce bloc-là est fusionné dans le payload d'un compagnon, or
			# l'onglet est `tab-principal-only` — le journal n'appartient qu'au principal.
			"journal": journal_util.journal_payload(character, get_doc),
			"focalisation": focalisation_payload,
			"guidage": guidage_payload,
			"activite": activites_util.payload(character),
			"activites": activites_payload,
			# Traversée maritime en cours (utils/traversee.py) : mode voyage — le navire avance
			# seul, pavé et lieux masqués. None à terre.
			"traversee": traversee_payload_play(character),
			# Banc de quête 🧪 (utils/banc_test.py) : panneau rendu pour un ADMIN sur un personnage de test.
			"banc_test": banc_test_util.actif(current_user, character),
		},
		# Page dynamique par-personnage (PV/XP changent après combat) : jamais en cache,
		# sinon le retour de combat affiche un état périmé tant qu'on n'a pas rechargé.
		headers={"Cache-Control": "no-store"},
	)

@app.get("/combat/{combat_id}", response_class=HTMLResponse)
def get_combat_page(
	request: Request,
	combat_id: str,
	current_user: Annotated[User, Depends(get_current_user)],
):
	if not current_user:
		return RedirectResponse(url="/auth")

	combat_doc = get_doc(combat_id)
	if not combat_doc or combat_doc.get("type") != "combat":
		# Combat disparu (terminé, purgé, lien périmé) : retour à l'emblème plutôt qu'un 404 brut.
		return RedirectResponse(url="/embleme")

	if combat_doc["user_id"] != current_user["_id"]:
		return RedirectResponse(url="/play")
	annoter_passages(combat_doc)

	character = get_doc(combat_doc["character_id"])
	if not character:
		return RedirectResponse(url="/play")

	# Taille native du portrait : permet de reproduire dans les jetons de combat la portion
	# d'image cadrée par le joueur (portrait_zoom/portrait_translate), comme dans play_town.
	try:
		with Image.open(images_relais.chemin(CHARACTERS_IMAGES_PATH + "/" + character.get("image", ""))) as portrait:
			portrait_largeur, portrait_hauteur = portrait.size
	except Exception:
		portrait_largeur, portrait_hauteur = 100, 100

	# ⚠️ Les ressources rendues sont celles de l'ACTEUR COURANT, pas du principal : si
	# l'initiative revient d'abord à un compagnon, la page doit s'ouvrir sur SES sorts /
	# consommables / compétences. Le client ne resynchronise qu'au CHANGEMENT d'acteur
	# (hook `lastActorId`), donc le premier rendu doit déjà être le bon — sinon le joueur
	# voit et peut déclencher les commandes du principal pendant le tour du compagnon.
	acteur = get_doc(_actor_character_id(combat_doc)) or character
	# État de CHARGE de l'acteur pris sur son SNAPSHOT et non sur son doc : en combat le
	# butin ramassé vit sur le snapshot, et c'est lui que le moteur facture.
	_acteur_snap = next((j for j in combat_doc.get("joueurs") or []
						 if j.get("character_id") == acteur.get("_id")), None)
	_etat_charge = etat_charge_snapshot(_acteur_snap) if _acteur_snap else None
	# Caracts EFFECTIVES de l'acteur (buffs de combat compris) : les formules à
	# caractéristiques des sorts s'affichent résolues sur elles.
	_caracts_snap = caracts_effectives(_acteur_snap) if _acteur_snap else None

	# Portraits de TOUS les membres du groupe (joueur + compagnons `aventurier:*`) :
	# le client rend les tokens alliés et le panneau du membre actif à partir de là.
	portraits_joueurs = {}
	for j in combat_doc.get("joueurs", []):
		cid = j.get("character_id")
		cdoc = character if cid == character["_id"] else (get_doc(cid) if cid else None)
		img = (cdoc or {}).get("image") or j.get("image", "")
		# Une monture est illustrée par l'image de son ESPÈCE, servie par /monsters : ni le
		# dossier ni le mount ne sont ceux d'un portrait de personnage.
		est_monture = bool(j.get("est_monture"))
		# Créature INVOQUÉE : illustrée par l'image de son ESPÈCE, exactement comme une
		# monture — servie par /monsters, jamais par /characters (où son fichier n'existe
		# pas : le jeton et le badge resteraient vides).
		est_invocation = bool(j.get("est_invocation"))
		# ⚠️ Portrait ENTIER (jamais recadré) pour ce qui n'est pas un aventurier : une bête
		# comme une personne escortée n'a pas de cadrage de fiche (`portrait_zoom` /
		# `portrait_translate` absents) — le cadrage par défaut zoomerait sur un fragment.
		# C'est le SERVEUR qui le dit : le client ne doit pas le déduire du dossier d'image.
		entier = est_monture or est_invocation or bool(j.get("est_protege"))
		if (cdoc or {}).get("guide"):
			# Guide local : un doc `monture:*`, mais illustré par un portrait de PERSONNE.
			base, dossier = escorte_util.image_protege(img)
		elif est_monture or est_invocation:
			base, dossier = "/monsters", MONSTERS_IMAGES_PATH
		elif j.get("est_protege"):
			# Personne escortée : /pnj d'abord, /characters en dernier ressort — même
			# résolution que sa carte de groupe (`_protege_view`).
			base, dossier = escorte_util.image_protege(img)
		else:
			base, dossier = "/characters", CHARACTERS_IMAGES_PATH
		try:
			with Image.open(images_relais.chemin(dossier + "/" + img)) as p:
				largeur, hauteur = p.size
		except Exception:
			largeur, hauteur = 100, 100
		portraits_joueurs[j["id"]] = {
			"image": img,
			"base": base,
			"entier": entier,
			"largeur": largeur,
			"hauteur": hauteur,
			"portrait_zoom": (cdoc or {}).get("portrait_zoom"),
			"portrait_translate": (cdoc or {}).get("portrait_translate"),
			"nom": (cdoc or {}).get("nom", j.get("nom", "")),
			"prenom": (cdoc or {}).get("prenom", ""),
		}

	return templates.TemplateResponse(
		request=request,
		name="combat_telluris.html",
		context={
			"title": "Combat",
			# Banc de quête 🧪 : bouton 🏆 « Gagner le combat » (admin + personnage de test),
			# tant que le combat est actif — sinon il flotterait au-dessus de l'écran de fin.
			"banc_test": banc_test_util.actif(current_user, character) and combat_doc.get("status") == "active",
			# ⚠️ `vue_client` et jamais le doc brut : il contient les pièges CACHÉS.
			"combat": vue_client(combat_doc),
			# Cycle jour / nuit : voile de nuit si le combat se tient à ciel ouvert (lieu du
			# personnage — la battle map n'en est que le décor), avancé sans requête (cycle.js).
			"cycle": calendrier_util.cycle_payload(quetes.now_epoch(),
												   get_doc(character.get("lieu")) if character.get("lieu") else None,
												   character),
			"character": character,
			"portrait_largeur": portrait_largeur,
			"portrait_hauteur": portrait_hauteur,
			"grid": get_combat_grid(combat_doc),
			# Consommables du sac utilisables en combat (effet instantané pv/pm), avec
			# index d'origine — resynchronisés par la réponse de l'action « consommer ».
			"consommables": consommables.liste_consommables_combat(acteur, resolve_item_ref),
			# Sorts connus utilisables en combat (part instantanée degats/pv/pm), avec
			# disponibilité des composants — resynchronisés par la réponse de l'action « sort ».
			# Charge → canalisation de l'acteur : même bloc qu'en ville, pour que le client
			# n'ait qu'un seul format à lire.
			"charge_magie": bloc_charge_snapshot(_acteur_snap) if _acteur_snap else None,
			"sorts": sorts_util.liste_sorts_payload(acteur, get_doc, "combat", _etat_charge, _caracts_snap),
			# Compétences ACTIVES utilisables en combat (part instantanée degats/pv/pm/
			# furtivité) — les passives buffent déjà le snapshot, elles n'apparaissent pas ici.
			"competences": competences_util.liste_competences_payload(acteur, get_doc, "combat", _etat_charge, _caracts_snap),
			# Compétences de PIÈGES de l'acteur (cases 🔎 / 🛠 / pose ; item requis, stock au sac).
			"actions_pieges": competences_util.actions_pieges_payload(acteur, get_doc),
			# Barre d'action : grille de slots à positions STABLES, propre à l'acteur —
			# resynchronisée par GET /api/combat/{id}/acteur au changement de tour.
			"slots": slots_actions.slots_payload(acteur, get_doc),
			"slots_max": slots_actions.slots_max(),
			# Portraits du groupe (tokens alliés + panneau du membre actif côté client).
			"portraits_joueurs": portraits_joueurs,
			# Catalogue des animations ACTIVES : le journal porte l'id (`vfx.anim`), le
			# client y lit la découpe de la feuille. Les brouillons en sont exclus.
			"animations": animations_util.catalogue_payload(find_docs({"type": "animation"}) or []),
			# Planches des murs dressés : le segment porte le slug (`visuel`), jamais l'image.
			"murs_visuels": murs_visuels_util.catalogue(),
			# Musique du DONJON (`musique` du doc `donjon:*`), jouée en boucle ; None hors donjon.
			"musique": donjon_util.musique_du_donjon(
				donjon_util.donjon_du_combat(combat_doc, get_doc, find_docs)),
		},
		headers={"Cache-Control": "no-store"},
	)

@app.post("/admin/import-bulk")
def admin_import_bulk(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: list | dict = Body(...),
):
	"""Import en masse de documents dans CouchDB, avec suivi de progression.

	Accepte deux formats : un tableau d'objets (``[ {...}, ... ]``) ou le format
	``_bulk_docs`` (``{"docs": [ {...}, ... ]}``). Chaque document est upserté :
	si un doc de même ``_id`` existe déjà, son ``_rev`` courant est réattaché pour
	éviter un conflit d'écriture CouchDB.

	La réponse est un flux NDJSON (``application/x-ndjson``) : une ligne JSON par
	événement (``start`` → ``progress`` par document → ``done``), ce qui permet au
	client d'afficher une barre de progression en temps réel sans WebSocket."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")

	# Normalise les deux formats acceptés vers une liste de docs.
	# (Validation faite AVANT le streaming pour pouvoir renvoyer un vrai 400 ;
	# une fois le flux commencé, le statut HTTP 200 est déjà parti.)
	if isinstance(payload, dict) and isinstance(payload.get("docs"), list):
		docs = payload["docs"]
	elif isinstance(payload, list):
		docs = payload
	else:
		raise HTTPException(
			status_code=400,
			detail='Format attendu : tableau d\'objets ou {"docs": [...]}.',
		)

	if not docs:
		raise HTTPException(status_code=400, detail="Aucun document à importer.")

	who = current_user.get("_id", "?")
	total = len(docs)

	def _stream():
		"""Générateur synchrone (exécuté en threadpool par Starlette) : importe les
		documents un à un en émettant une ligne NDJSON de progression à chaque étape."""
		logger.info("Import bulk demandé par %s : %d document(s) à traiter.", who, total)
		yield json.dumps({"event": "start", "total": total}) + "\n"

		saved, failed, errors = 0, 0, []
		for i, doc in enumerate(docs):
			if not isinstance(doc, dict):
				failed += 1
				msg = f"#{i}: élément ignoré (pas un objet JSON)."
				errors.append(msg)
				logger.warning("Import bulk : %s", msg)
				doc_id, ok = None, False
			else:
				# Upsert : si l'_id existe déjà en base, on attache son _rev courant.
				doc_id = doc.get("_id")
				if doc_id:
					existing = get_doc(doc_id)
					if existing and existing.get("_rev"):
						doc["_rev"] = existing["_rev"]
				if save_doc(doc) is None:
					failed += 1
					msg = f"#{i} ({doc_id or '?'}): échec d'écriture CouchDB."
					errors.append(msg)
					logger.warning("Import bulk : %s", msg)
					ok = False
				else:
					saved += 1
					logger.info("Import bulk : doc sauvegardé %s", doc_id or "(sans _id)")
					ok = True

			yield json.dumps({
				"event": "progress", "processed": i + 1, "total": total,
				"saved": saved, "failed": failed, "id": doc_id, "ok": ok,
			}) + "\n"

		logger.info(
			"Import bulk terminé par %s : %d importé(s), %d échec(s), %d au total.",
			who, saved, failed, total,
		)
		# Recettes et items alimentent des caches process (coût de revient, besoins/feuilles
		# de marché, recettes par catégorie de lieu). Sans ce vidage, importer une recette
		# n'avait AUCUN effet tant qu'on ne rechargeait pas les variables de monde.
		if any(isinstance(d, dict) and d.get("type") in _TYPES_PRIX for d in docs):
			reset_prix_cache()

		yield json.dumps({
			"event": "done", "imported": saved, "failed": failed,
			"total": total, "errors": errors[:20],
		}) + "\n"

	return StreamingResponse(
		_stream(),
		media_type="application/x-ndjson",
		headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
	)


@app.get("/admin/imports-disponibles")
def admin_imports_disponibles(current_user: Annotated[User, Depends(get_current_user)]):
	"""Fichiers `jsons/*_a_importer.json` que la base ne reflète pas encore (menu ⋮ de la carte
	d'import) : non importés d'abord, importés mais différents ensuite. Appelé par le client
	APRÈS le chargement de /admin — une lecture par doc, jamais sur le chemin de la page."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	dossier = os.path.join(dev_tools.RACINE, "jsons")
	return {"fichiers": imports_dispo.disponibles(dossier, db_config._db_get)}


@app.get("/admin/imports-disponibles/contenu")
def admin_imports_disponibles_contenu(
	current_user: Annotated[User, Depends(get_current_user)],
	fichier: str = Query(...),
):
	"""Texte d'un fichier de la liste, tel quel, pour remplir la zone d'import. Nom vérifié
	contre la liste du dossier (jamais un chemin du client)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	chemin = imports_dispo.chemin_sur(os.path.join(dev_tools.RACINE, "jsons"), fichier)
	if not chemin:
		raise HTTPException(status_code=404, detail="Fichier inconnu.")
	with open(chemin, encoding="utf-8") as f:
		return Response(f.read(), media_type="application/json",
						headers={"Cache-Control": "no-store"})


@app.post("/admin/lint-dialogues")
def admin_lint_dialogues(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: list | dict = Body(...),
):
	"""Contrôle de cohérence des arbres de dialogue AVANT import — en LECTURE SEULE, rien
	n'est écrit en base.

	Un dialogue est de la donnée : ni typée, ni exécutée à l'import. Un `next` vers un nœud
	inexistant, un nœud de service mal nommé ou une condition mal orthographiée ne se voient
	qu'en jouant la branche — et une branche conditionnée qui ne s'affiche jamais est
	indiscernable d'un tirage malheureux. D'où ce passage préalable.

	Même moteur que `dev/lint_dialogues.py` (`utils/lint_dialogues.analyser`), et mêmes deux
	formats de corps que `/admin/import-bulk` : le bouton peut porter sur ce que contient
	déjà la zone de saisie, sans rien reformater."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	return lint_dialogues.analyser(payload)


# ── Éditeur de dialogues & d'offres de quête ─────────────────────────────────
# Écran « Dialogues & quêtes » : éditer un arbre de dialogue `pnj:*` et les specs
# `services.transport.offre` / `services.escorte.offre` (= les quêtes AUTHORÉES du jeu,
# qui ne sont pas des docs `quete:*`). ⚠️ La page n'ÉCRIT RIEN en base : elle produit le
# document complet à coller dans la carte d'import de `/admin`. Elle lit les docs par
# `GET /admin/table/data?type=pnj` et se fait contrôler par `POST /admin/lint-dialogues`.

def _conditions_d_un_choix() -> dict:
	voc = acces.vocabulaire_conditions()
	voc["cles"] = sorted(lint_dialogues.CONDITIONS_STRUCTUREES)
	voc["textes"] = dict(voc["textes"], offre="quete:")
	voc["flags"] = sorted(lint_dialogues.FLAGS_CONNUS)
	return voc


def _vocabulaire_dialogues() -> dict:
	"""Le vocabulaire que le moteur consomme RÉELLEMENT, servi au template.

	⚠️ Servi, jamais recopié en JS. C'est exactement le risque documenté pour
	`utils/capacites.py` : une liste recopiée dans le front diverge du moteur en SILENCE
	(un flag ajouté à `FLAGS_CONNUS` manquerait à l'éditeur, qui laisserait alors saisir
	une condition que le linter refuse — ou pire, l'inverse).

	⚠️ Ces constantes sont des `set` et un dict à clés TUPLE : ni l'un ni l'autre n'est
	sérialisable par `| tojson`. D'où les listes triées et l'aplatissement de
	`ACTIONS_A_CONDITIONNER` en `[{service, op, flag}]`."""
	return {
		"placeholders": sorted(lint_dialogues.PLACEHOLDERS_CONNUS),
		"flags": sorted(lint_dialogues.FLAGS_CONNUS),
		"conditions_quete": sorted(lint_dialogues.CONDITIONS_QUETE),
		"quete_cles": sorted(lint_dialogues.QUETE_REUSSIE_CLES),
		"relation_cles": sorted(lint_dialogues.RELATION_CLES),
		# Échelle des rangs de guilde, DANS L'ORDRE (sélecteurs de l'aperçu pas à pas).
		"rangs": acces.vocabulaire_conditions()["rangs"],
		"paliers": acces.vocabulaire_conditions()["paliers"],
		# Constructeur de conditions d'un choix (scripts/conditions_editeur.js), commun au formulaire de lieu :
		# le vocabulaire des lieux, plus ce qui n'a de sens que face à un PNJ (`offre`, flags).
		"conditions": _conditions_d_un_choix(),
		"fin": lint_dialogues.FIN,
		# Jet de caractéristique d'un choix (`pnj.jet_de`) : stats lançables.
		"stats": list(exigence_caract.STATS),
		# Nœuds de résultat par service : tout ce que `routers/pnj.py` va chercher par sa
		# clé. Le transport n'est pas dans `NOEUDS_REQUIS` (ses deux rôles ne sont pas
		# exigés du même PNJ), on le reconstitue depuis ses trois ensembles.
		# ⚠️ `livre_retour` et `deja` sont lus par le router mais absents des listes du
		# linter — le premier n'y figure nulle part, le second est volontairement optionnel
		# (un gardien peut ne pas reconnaître les habitués). Sans cette mention l'éditeur
		# ne les proposerait pas, et ils resteraient introuvables autrement qu'en lisant
		# le router.
		"noeuds_service": dict(
			{s: sorted(v) for s, v in lint_dialogues.NOEUDS_REQUIS.items()},
			transport=sorted(lint_dialogues.TRANSPORT_DONNEUR
							 | lint_dialogues.TRANSPORT_DESTINATAIRE
							 | lint_dialogues.TRANSPORT_RETOUR
							 | {"livre_retour"}),
			escorte=sorted(set(lint_dialogues.NOEUDS_REQUIS["escorte"])
						   | lint_dialogues.ESCORTE_MEFIANCE),
			don=sorted(set(lint_dialogues.NOEUDS_REQUIS["don"]) | lint_dialogues.DON_REMPLACEMENT),
			acces=sorted(set(lint_dialogues.NOEUDS_REQUIS["acces"]) | {"deja"}),
			rang=sorted(set(lint_dialogues.NOEUDS_REQUIS["rang"]) | lint_dialogues.RANG_APPORT),
			apport=sorted(lint_dialogues.APPORT_DONNEUR | lint_dialogues.APPORT_RECEVEUR),
			vente=sorted(set(lint_dialogues.NOEUDS_REQUIS["vente"]) | lint_dialogues.VENTE_TROPHEE),
		),
		"actions": [
			{"service": service, "op": op, "flag": flag}
			for (service, op), flag in sorted(lint_dialogues.ACTIONS_A_CONDITIONNER.items())
		],
		# Les flags que `routers/pnj.py:_contexte` ne pose QUE si le service est déclaré :
		# sans lui le choix ne s'affiche jamais, et le linter ne peut pas le voir (il ne
		# teste que l'appartenance à `FLAGS_CONNUS`). L'éditeur, lui, connaît les services
		# du document — il peut donc avertir.
		"flags_par_service": {
			"transport": sorted(f for f in lint_dialogues.FLAGS_CONNUS if f.startswith("transport_")),
			"escorte": sorted(f for f in lint_dialogues.FLAGS_CONNUS if f.startswith("escorte_")),
			"rang": sorted(f for f in lint_dialogues.FLAGS_CONNUS if f.startswith("rang_")),
			"commission": sorted(f for f in lint_dialogues.FLAGS_CONNUS if f.startswith("commission_")),
			"acces": sorted(f for f in lint_dialogues.FLAGS_CONNUS if f.startswith("acces_")),
			"don": sorted(f for f in lint_dialogues.FLAGS_CONNUS if f.startswith("don_")),
			"apport": sorted(f for f in lint_dialogues.FLAGS_CONNUS if f.startswith("apport_")),
		},
	}


@app.get("/admin/dialogues", response_class=HTMLResponse)
def admin_dialogues(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_dialogues.html",
		context={"title": "Dialogues & quêtes", "vocabulaire": _vocabulaire_dialogues()},
	)


@app.get("/admin/cartes-monde", response_class=HTMLResponse)
def admin_cartes_monde(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Superposition des cartes de pays sur le monde (`utils/superposition_monde`)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	reperes, meta = _reperes_cartes_monde()
	lieux = find_docs({"type": "lieu", "categorie": "pays"}, fields=[
		"_id", "label", "categorie", "sous_categorie", "image", "dimensions", "cells",
	]) or []
	posees, ecartees = superposition_monde_util.cartes_du_monde(
		lieux, reperes, _cadres_cartes_monde(), _image_carte_existe, meta,
	)
	return templates.TemplateResponse(
		request=request,
		name="admin_cartes_monde.html",
		context={
			"title": "Cartes du monde superposées",
			"cartes": posees,
			"fonds": superposition_monde_util.fonds_du_monde(
				reperes, _image_carte_existe, meta=meta, lieux_existants={l.get("_id") for l in lieux}),
			"ecartees": ecartees,
		},
	)


def _image_carte_existe(image):
	return os.path.isfile(os.path.join(MAPS_IMAGES_PATH, image))


def _cadres_cartes_monde():
	"""Cadres écrits des cartes de pays (tableaux des prompts)."""
	textes = []
	for doc in ("docs/prompts_cartes_europe_afrique.md", "docs/prompts_cartes_monde.md"):
		try:
			with open(doc, encoding="utf-8") as f:
				textes.append(f.read())
		except OSError:
			pass
	return superposition_monde_util.lire_cadres(textes)


def _reperes_cartes_monde():
	"""Repères effectifs : docs `georef:*` en base, sinon le fichier (amorce)."""
	from dev.georeferencement_cartes import REPERES
	docs = find_docs({"type": "georef"}) or []
	return superposition_monde_util.fusionner_reperes(REPERES, docs)


# Masques d'eau des cartes de pays, par (image, date de modification, colonnes, rangées) : lus
# une fois par process (~70 ms par image), l'outil 🛤️ les redemande à chaque tracé.
_EAU_CARTES_CACHE = {}


def _eau_carte_monde(lieu):
	image = lieu.get("image")
	dims = lieu.get("dimensions") or {}
	chemin = os.path.join(MAPS_IMAGES_PATH, image) if image else None
	if not chemin or not os.path.isfile(chemin):
		return None
	cle = (image, os.path.getmtime(chemin), dims.get("x"), dims.get("y"))
	if cle not in _EAU_CARTES_CACHE:
		_EAU_CARTES_CACHE[cle] = superposition_monde_util.eau_de_l_image(chemin, dims["x"], dims["y"])
	return _EAU_CARTES_CACHE[cle]


@app.get("/admin/cartes-monde/voies")
def admin_cartes_monde_voies(current_user: Annotated[User, Depends(get_current_user)]):
	"""Entrée de l'outil 🛤️ Voies du monde (`templates/scripts/voies_monde.js`) : grilles des
	cartes de pays, connexions, traversées (`superposition_monde.donnees_voies`)."""
	_require_admin_api(current_user)
	pays = find_docs({"type": "lieu", "categorie": "pays"}, fields=[
		"_id", "label", "categorie", "sous_categorie", "image", "dimensions", "cells", "nav",
	]) or []
	ids_pays = {l.get("_id") for l in pays}
	autres = [l for l in find_docs({"type": "lieu"}, fields=["_id", "label"]) or [] if l.get("_id") not in ids_pays]
	return superposition_monde_util.donnees_voies(
		pays + autres,
		find_docs({"type": "connection"}, fields=["_id", "nodes", "metadata"]) or [],
		find_docs({"type": "traversee"}, fields=["_id", "depart", "arrivee"]) or [],
		eau_de=_eau_carte_monde,
	)


_SLUG_CARTE = re.compile(r"^[a-z0-9_]{1,80}$")


@app.put("/admin/cartes-monde/reperes")
def admin_cartes_monde_reperes(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: dict = Body(...),
):
	"""Enregistre les repères d'une carte dans `georef:<slug>` (relu puis fusionné ; `rev` =
	version vue par le client, 409 si le doc a bougé depuis). Renvoie l'entrée recalculée."""
	_require_admin_api(current_user)
	slug = str(payload.get("slug") or "")
	if not _SLUG_CARTE.match(slug):
		raise HTTPException(status_code=400, detail="Carte inconnue.")
	fond = slug in superposition_monde_util.FONDS
	lieu = None if fond else get_doc("lieu:" + slug)
	dims = superposition_monde_util.dimensions_editables(slug, lieu)
	if not dims:
		raise HTTPException(status_code=404, detail="Carte inconnue.")
	liste, erreur = superposition_monde_util.valider_reperes(payload.get("reperes"), *dims)
	if erreur:
		raise HTTPException(status_code=422, detail=erreur)
	doc_id = superposition_monde_util.PREFIXE_GEOREF + slug
	doc = get_doc(doc_id)
	if (doc or {}).get("_rev") != (payload.get("rev") or None):
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde : ces repères ont changé depuis le chargement de la page.")
	doc = dict(doc or {}, _id=doc_id, type="georef", reperes=liste)
	if save_doc(doc) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde : rechargez la page.")
	lid = "lieu:" + slug
	reperes = {lid: superposition_monde_util.reperes_de_liste(liste)}
	meta = {lid: {"origine": "base", "rev": doc.get("_rev")}}
	if fond:
		cartes = superposition_monde_util.fonds_du_monde(
			reperes, _image_carte_existe, {slug: superposition_monde_util.FONDS[slug]}, meta,
			lieux_existants={lid} if get_doc(lid) else ())
	else:
		cartes, _ = superposition_monde_util.cartes_du_monde(
			[lieu], reperes, _cadres_cartes_monde(), _image_carte_existe, meta)
	return {"carte": cartes[0] if cartes else None, "rev": doc.get("_rev")}


@app.get("/admin/personnages-recents", response_class=HTMLResponse)
def admin_personnages_recents(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Les derniers personnages joués et leur emplacement actuel."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	personnages = find_docs({"type": "character"}, fields=[
		"_id", "prenom", "nom", "race", "voc", "xp_total", "lieu", "position", "traversee", "dernier_jeu",
	]) or []
	combats = find_docs({"type": "combat", "status": "active"}, fields=["character_id"]) or []
	return templates.TemplateResponse(
		request=request,
		name="admin_personnages_recents.html",
		context={
			"title": "Derniers personnages joués",
			"lignes": derniers_joues_util.derniers_joues(personnages, get_doc, combats),
		},
	)


@app.get("/admin/evenements", response_class=HTMLResponse)
def admin_evenements(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Calendrier de Telluris : l'année des fêtes, ce qui est en cours, ce qui vient (heure
	réelle), et ce qui manque à chaque événement pour exister en jeu (utils/evenements_admin.py)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	events = find_docs({"type": "event"}) or []
	pnjs = find_docs({"type": "pnj"}, fields=["_id", "services"]) or []
	_image_servable = lambda f: any(images_relais.existe(os.path.join(d, f)) for _r, d in ORIGINES_IMAGE_LIEU)
	return templates.TemplateResponse(
		request=request,
		name="admin_evenements.html",
		context={
			"title": "Événements des cités",
			"t": evenements_admin_util.tableau(events, quetes.now_epoch(), get_doc, _image_servable,
											   evenements_admin_util.quetes_offertes(pnjs)),
		},
	)


# ── Outils de dev/ ───────────────────────────────────────────────────────────
# Écran « Outils de développement » : lancer un script de `dev/` et suivre sa sortie en
# direct. ⚠️ Le client n'envoie qu'un `id` du catalogue (`utils/dev_tools`) — jamais un
# chemin ni une commande : cf. la liste blanche, seule chose qui sépare cet écran d'une
# exécution de code arbitraire derrière un cookie admin.

@app.get("/admin/dev-tools", response_class=HTMLResponse)
def admin_dev_tools(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_dev_tools.html",
		context={"title": "Outils de développement", "outils": dev_tools.catalogue_payload()},
	)


# ── Serveur : mise à jour du code + redémarrage ──────────────────────────────
# Carte « 🖥 Serveur » de /admin. Aucune entrée du client : les commandes git sont écrites
# dans `utils/serveur` (ff-only, instantané + pré-contrôle : jamais de perte de modif locale).

def _require_admin_api(current_user):
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")


_GIT_ABSENT = "git n'est pas installé dans le conteneur : ajouter `git` à l'apt-get du docker-compose puis recréer le conteneur."


@app.get("/admin/serveur/etat")
def admin_serveur_etat(
	current_user: Annotated[User, Depends(get_current_user)],
	fetch: int = Query(1),
):
	"""État du dépôt (branche, amont, retard, fichiers locaux) + `demarre_a` du process.
	`fetch=0` : sans `git fetch` — le sondage d'après redémarrage n'a besoin que de `demarre_a`."""
	_require_admin_api(current_user)
	try:
		res = serveur_util.etat(fetch=bool(fetch))
		res["git_ok"] = True
	except serveur_util.GitAbsent:
		res = {"git_ok": False, "git_erreur": _GIT_ABSENT}
	res["demarre_a"] = serveur_util.DEMARRE_A
	res["outil_en_cours"] = dev_tools.en_cours()
	res["maj_longue_en_cours"] = serveur_util.etat_longue()["en_cours"]
	return res


@app.post("/admin/serveur/mettre-a-jour")
def admin_serveur_mettre_a_jour(current_user: Annotated[User, Depends(get_current_user)]):
	"""Avance rapide sur l'amont de la branche courante. 409 = refus SANS rien modifier
	(conflit avec une modif locale, divergence, déjà en cours)."""
	_require_admin_api(current_user)
	try:
		res, erreur = serveur_util.mettre_a_jour()
	except serveur_util.GitAbsent:
		raise HTTPException(status_code=503, detail=_GIT_ABSENT)
	if erreur:
		raise HTTPException(status_code=erreur[0], detail=erreur[1])
	return res


@app.post("/admin/serveur/redemarrer")
def admin_serveur_redemarrer(current_user: Annotated[User, Depends(get_current_user)]):
	"""Re-exec d'uvicorn dans ~1 s. Refusé si un outil de dev/ tourne (il serait tué) ou si
	une source Python ne compile pas (l'app ne repartirait pas)."""
	_require_admin_api(current_user)
	outil = dev_tools.en_cours()
	if outil:
		raise HTTPException(status_code=409, detail=f"« {outil} » tourne encore (outils de développement) : attendre sa fin ou l'arrêter.")
	if serveur_util.etat_longue()["en_cours"]:
		raise HTTPException(status_code=409, detail="Une mise à jour longue écrit encore les fichiers : attendre sa fin.")
	erreurs = serveur_util.verifier_code()
	if erreurs:
		raise HTTPException(status_code=422, detail="Redémarrage refusé, erreur de syntaxe : " + " · ".join(erreurs[:10]))
	serveur_util.programmer_redemarrage()
	return {"demarre_a": serveur_util.DEMARRE_A}


# Menu ⋮ de la carte 🖥 Serveur. Chemins et commits du client revérifiés dans `utils/serveur`.

def _git_ou_503(fn, *args, **kw):
	try:
		res, erreur = fn(*args, **kw)
	except serveur_util.GitAbsent:
		raise HTTPException(status_code=503, detail=_GIT_ABSENT)
	if erreur:
		raise HTTPException(status_code=erreur[0], detail=erreur[1])
	return res


@app.post("/admin/serveur/maj-longue")
def admin_serveur_maj_longue(current_user: Annotated[User, Depends(get_current_user)]):
	"""La mise à jour en tâche de fond, sans délai court ; répond aussitôt (409 si déjà en cours)."""
	_require_admin_api(current_user)
	return _git_ou_503(serveur_util.lancer_longue)


@app.get("/admin/serveur/maj-longue")
def admin_serveur_maj_longue_etat(current_user: Annotated[User, Depends(get_current_user)]):
	"""Suivi de la mise à jour longue (aucun appel git)."""
	_require_admin_api(current_user)
	return serveur_util.etat_longue()


@app.get("/admin/serveur/diff")
def admin_serveur_diff(current_user: Annotated[User, Depends(get_current_user)], chemin: str = Query(...)):
	"""Diff d'un fichier modifié localement (lecture seule)."""
	_require_admin_api(current_user)
	return _git_ou_503(serveur_util.diff_local, chemin)


@app.post("/admin/serveur/commit-push")
def admin_serveur_commit_push(current_user: Annotated[User, Depends(get_current_user)], payload: dict = Body(...)):
	"""Fichiers locaux cochés → commit sur une NOUVELLE branche, push, PR vers l'amont.
	Arbre de travail, index et branche courante intacts."""
	_require_admin_api(current_user)
	return _git_ou_503(serveur_util.publier_locaux, payload.get("chemins"), payload.get("message"))


@app.get("/admin/serveur/historique")
def admin_serveur_historique(current_user: Annotated[User, Depends(get_current_user)]):
	"""Derniers commits de la branche courante, pour « Revenir à un commit »."""
	_require_admin_api(current_user)
	return _git_ou_503(serveur_util.historique)


@app.post("/admin/serveur/revenir")
def admin_serveur_revenir(current_user: Annotated[User, Depends(get_current_user)], payload: dict = Body(...)):
	"""`reset --keep` sur un commit de l'historique ; 409 = refus sans rien modifier."""
	_require_admin_api(current_user)
	return _git_ou_503(serveur_util.revenir, str(payload.get("commit") or ""))


@app.post("/admin/serveur/verifier-code")
def admin_serveur_verifier_code(current_user: Annotated[User, Depends(get_current_user)]):
	"""Compilation des sources Python, sans redémarrer (le contrôle fait avant ⟳)."""
	_require_admin_api(current_user)
	return {"erreurs": serveur_util.verifier_code()}


@app.get("/admin/serveur/journal")
def admin_serveur_journal(current_user: Annotated[User, Depends(get_current_user)], lignes: int = Query(400)):
	"""Dernières lignes du journal du process (depuis le dernier démarrage)."""
	_require_admin_api(current_user)
	res = journal_serveur.dernieres(lignes)
	res["demarre_a"] = serveur_util.DEMARRE_A
	return res


@app.get("/admin/grimoires/manquants")
def admin_grimoires_manquants(current_user: Annotated[User, Depends(get_current_user)]):
	"""Sorts sans grimoire UNIQUE — l'alerte de /admin. Lecture seule : c'est l'outil
	`gen_grimoires` de /admin/dev-tools qui génère. Règle : `grimoires.sorts_sans_grimoire_unique`."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	# ⚠️ `enseignement` DANS la projection : la règle écarte les sorts transmis par un maître
	# (Lance de lumière) — sans ce champ, l'alerte les comptait alors que `gen_grimoires`,
	# qui lit les docs complets, n'avait rien à générer.
	sorts = find_docs({"type": "sort"}, fields=["_id", "nom", "niveau", "magie", "enseignement"])
	grims = find_docs({"type": "item", "sous_categorie": "grimoire"}, fields=["_id", "sous_categorie", "sorts"])
	if sorts is None or grims is None:
		raise HTTPException(status_code=503, detail="Base injoignable")
	manquants = grimoires_util.sorts_sans_grimoire_unique(sorts, grims)
	return {"nb": len(manquants),
			"sorts": [{k: s.get(k) for k in ("_id", "nom", "niveau", "magie")} for s in manquants]}


def _villes() -> list:
	"""Les cités gérables sur /admin/lieux (`dev_tools.est_ville`), triées par label.
	Projetées : les `cells` de chaque carte n'ont rien à faire ici."""
	docs = find_docs({"type": "lieu"}, fields=["_id", "label", "categorie", "sous_categorie"]) or []
	return sorted(
		({"_id": d["_id"], "label": d.get("label") or d["_id"]}
		 for d in docs if d.get("_id") and dev_tools.est_ville(d)),
		key=lambda v: v["label"].lower(),
	)


def _preparer_outil(outil: dict, valeurs: dict) -> dict:
	"""Écrit ce qu'un outil paramétré relit : le dump régénéré et la spec JSON.
	⚠️ Noms choisis ICI, jamais par le client ; chemins rendus RELATIFS à la racine du dépôt."""
	now = dump_util.maintenant()
	horodatage = f"{now:%Y%m%d-%H%M%S}"
	fichiers = {}
	if outil.get("dump_frais"):
		fichiers["dump"] = dump_util.ecrire_dump_frais(dev_tools.RACINE, dump_all_docs, now)
	spec = dev_tools.spec_a_ecrire(outil, valeurs)
	if spec is not None:
		os.makedirs(os.path.join(dev_tools.RACINE, "jsons", "outils"), exist_ok=True)
		rel = f"jsons/outils/{outil['id']}-{horodatage}.json"
		with open(os.path.join(dev_tools.RACINE, rel), "w", encoding="utf-8") as f:
			json.dump(spec, f, ensure_ascii=False, indent=2)
		fichiers["spec"] = rel
	return fichiers


@app.post("/admin/dev-tools/lancer")
def admin_dev_tools_lancer(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: dict = Body(...),
):
	"""Démarre un outil du catalogue. 409 si un autre tourne encore (un seul run à la fois :
	deux générateurs écrivent volontiers le même fichier). Un outil paramétré reçoit `params`,
	validé par `dev_tools.valider_params` (422 sinon)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	outil_id = str(payload.get("outil", ""))
	outil = next((o for o in dev_tools.CATALOGUE if o["id"] == outil_id), None)
	run, erreur = dev_tools.lancer(
		outil_id, payload.get("params"),
		preparer=_preparer_outil,
		# Les villes ne sont relues que si l'outil en attend une : la liste coûte une requête.
		villes_connues=[v["_id"] for v in _villes()]
			if outil and any(p["type"] == "ville" for p in outil.get("params") or []) else (),
	)
	if erreur:
		raise HTTPException(status_code=erreur[0], detail=erreur[1])
	return {"run_id": run["run_id"], "label": run["label"], "fini": run["fini"]}


@app.get("/admin/dev-tools/sortie")
def admin_dev_tools_sortie(
	current_user: Annotated[User, Depends(get_current_user)],
	outil: str = Query(""),
):
	"""Le fichier produit par le DERNIER run réussi d'un outil — ce que 📥 Importer envoie à
	`/admin/import-bulk`. Chemin tiré du catalogue, jamais du client ; refusé s'il date d'avant
	le run (cf. `dev_tools.sortie_fraiche`)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	chemin, erreur = dev_tools.sortie_fraiche(outil)
	if erreur:
		raise HTTPException(status_code=erreur[0], detail=erreur[1])
	with open(os.path.join(dev_tools.RACINE, chemin), encoding="utf-8") as f:
		data = json.load(f)
	docs = data["docs"] if isinstance(data, dict) and isinstance(data.get("docs"), list) else data
	if not isinstance(docs, list):
		raise HTTPException(status_code=422, detail=f"{chemin} n'est pas une liste de documents.")
	return {"chemin": chemin, "docs": docs,
			"ids": [d.get("_id") for d in docs if isinstance(d, dict)]}


@app.get("/admin/lieux", response_class=HTMLResponse)
def admin_lieux(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Gestion des lieux d'une ville : tableau des connexions de la cité (1re colonne partagée
	avec le mode Lieux de l'éditeur) et outils de dev/ appliqués à la ville ou aux lignes affichées."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_lieux.html",
		context={"title": "Gestion des lieux", "villes": _villes(),
				 "outils": dev_tools.catalogue_payload("lieux")},
	)


@app.get("/admin/dev-tools/log")
def admin_dev_tools_log(
	current_user: Annotated[User, Depends(get_current_user)],
	offset: int = Query(0),
):
	"""Tail : les lignes à partir d'`offset` (index absolu), et l'offset suivant à renvoyer.

	Scrutation plutôt que SSE — le client réattaque avec l'offset qu'on lui a donné, donc une
	requête perdue ne troue pas le journal et un rechargement de page reprend le fil."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	return dev_tools.journal(offset)


@app.post("/admin/dev-tools/arreter")
def admin_dev_tools_arreter(current_user: Annotated[User, Depends(get_current_user)]):
	"""SIGTERM sur le run courant — sans quoi un script qui pend verrouillerait l'écran."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	return {"arrete": dev_tools.arreter()}


# ── Simulateur de duel ───────────────────────────────────────────────────────
# Banc d'essai d'équilibrage : deux belligérants (espèce ± profil, ou character), un
# duel 1D Monte Carlo sur les vraies formules du moteur (utils/simulateur), et les
# potentiels de combat/support dont les règles vivent dans utils/potentiel.

@app.get("/admin/simulateur", response_class=HTMLResponse)
def admin_simulateur(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	# Types de lieu proposés = les battle maps réelles et leurs tags (c'est contre eux
	# que condition_remplie et la furtivité d'entrée s'évaluent en jeu). ⚠️ find_docs
	# PROJETÉ : sans fields, chaque doc arriverait avec ses `cells`.
	battle_maps = sorted(
		find_docs({"type": "lieu", "categorie": "battle_map"},
				  fields=["_id", "nom", "tags"]) or [],
		key=lambda d: str(d.get("nom") or d.get("_id", "")))
	return templates.TemplateResponse(
		request=request,
		name="admin_simulateur.html",
		context={"title": "Simulateur de duel", "battle_maps": battle_maps,
				 # Valeur du MONDE (jamais un facteur simulé) : l'écran la pré-remplit et
				 # l'affiche en repère à côté du champ d'essai.
				 "facteur_armure": character_stats.FACTEUR_DEGATS_ARMURE,
				 # Clés que l'overlay peut forcer — la liste vient du module pur, jamais
				 # recopiée dans le template.
				 "stats_forcables": list(simulateur_util.STATS_FORCABLES)},
	)


@app.get("/admin/sorts", response_class=HTMLResponse)
def admin_sorts(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Catalogue des sorts par école : texte de l'onglet ⚡, export .md, JSON lecture/écriture."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_capacites.html",
		context={"title": "Sorts par école", "famille": "sorts"}
	)


@app.get("/admin/zones", response_class=HTMLResponse)
def admin_zones(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Zones d'influence : défauts (espèces, ressources, par région), usage, doc zone, régions,
	aperçu lecture seule du contenu effectif d'un lieu (API : routers/zones.py /api/zones-admin/*)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_zones.html",
		context={"title": "Zones d'influence"}
	)


@app.get("/admin/competences", response_class=HTMLResponse)
def admin_competences(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Catalogue des compétences par vocation (même écran que les sorts)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_capacites.html",
		context={"title": "Compétences par vocation", "famille": "competences"}
	)


@app.get("/admin/matieres", response_class=HTMLResponse)
def admin_matieres(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Comparateur des matières de fabrication : tableau triable, carte de chaleur, nuage de
	points, comparateur épinglé (cf. utils/catalogue_matieres)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_matieres.html",
		context={"title": "Matières de fabrication"}
	)


@app.get("/admin/vocations", response_class=HTMLResponse)
def admin_vocations(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Carte des changements de vocation : roue des passages, itinéraire chiffré, barème
	(cf. utils/carte_vocations)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect

	def portrait(vid):
		chemin = f"vocations/{vid}.webp"
		if not os.path.isfile(os.path.join("templates/resources/icons", chemin)):
			return ""
		return request.url_for("icons", path=chemin).path

	return templates.TemplateResponse(
		request=request,
		name="admin_vocations.html",
		context={"title": "Changements de vocation",
				 "carte": carte_vocations.carte(get_doc("rules:vocations"),
												get_doc("rules:vocations_transitions"), portrait)}
	)


@app.get("/admin/lore", response_class=HTMLResponse)
def admin_lore(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Index du lore (docs/lore + Document maître), lu RENDU dans la page — utils/lore.py ;
	durée, thèmes, parcours, « quoi de neuf » : utils/lore_outils.py."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	entrees = lore_outils.enrichir(lore_util.lister())
	donnees = lore_outils.charger_entites()
	return templates.TemplateResponse(
		request=request,
		name="admin_lore.html",
		context={"title": "Lore de Telluris", "groupes": lore_util.grouper(entrees),
				 "types": donnees["types"], "parcours": lore_outils.parcours(entrees),
				 "nouveautes": lore_outils.quoi_de_neuf(entrees),
				 "selections": lore_livre.selections_disponibles(entrees),
				 "audio_lore": lore_audio.options_client(lore_audio.piper_disponible())}
	)


@app.get("/admin/roadmap", response_class=HTMLResponse)
def admin_roadmap(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""docs/roadmap.md rendu (même rendu échappé que le lore, utils/lore.py), cases à cocher lisibles."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	corps, sommaire = lore_util.rendre_fichier("roadmap.md")
	return templates.TemplateResponse(
		request=request,
		name="admin_roadmap.html",
		context={"title": "Roadmap", "corps": lore_util.cases_a_cocher(corps), "sommaire": sommaire}
	)


def _exiger_admin_api(current_user):
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")


@app.get("/admin/lore/recherche")
def admin_lore_recherche(current_user: Annotated[User, Depends(get_current_user)], q: str = Query("", max_length=200)):
	"""Recherche PLEIN TEXTE du lore (titre, résumé, corps ; sans casse ni accents)."""
	_exiger_admin_api(current_user)
	return {"resultats": lore_outils.rechercher(q, lore_util.lister())}


@app.get("/admin/lore/encyclopedie", response_class=HTMLResponse)
def admin_lore_encyclopedie(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Une fiche par entité de docs/lore/entites.json, avec les pages qui la citent."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request, name="admin_lore_encyclopedie.html",
		context={"title": "Encyclopédie du lore", "familles": lore_outils.encyclopedie(lore_util.lister())}
	)


@app.get("/admin/lore/carte", response_class=HTMLResponse)
def admin_lore_carte(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Les cités de entites.json sur la carte du monde en jeu, réseau des portails tracé."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request, name="admin_lore_carte.html",
		context={"title": "Carte du lore", "carte": lore_outils.carte()}
	)


@app.put("/admin/lore/carte/positions")
def admin_lore_carte_positions(current_user: Annotated[User, Depends(get_current_user)],
							   payload: dict = Body(...)):
	"""Positions des cités ADAPTÉES à la carte peinte : champ `carte` [x %, y %] de
	docs/lore/entites.json ({positions: {id: [x, y]}}) ; lat/lon inchangés."""
	_require_admin_api(current_user)
	try:
		n = lore_outils.ecrire_positions(payload.get("positions"))
	except ValueError as e:
		raise HTTPException(status_code=422, detail=str(e))
	except OSError as e:
		raise HTTPException(status_code=500, detail=f"Écriture de entites.json impossible : {e}")
	return {"enregistrees": n, "carte": lore_outils.carte()}


def _lore_livre(selection: str):
	entrees = lore_outils.enrichir(lore_util.lister())
	pages = lore_livre.selection(selection, entrees, lore_outils.parcours(entrees))
	if not pages:
		raise HTTPException(status_code=404, detail="Sélection vide ou inconnue")
	chaps = lore_livre.chapitres(pages, lambda e: lore_util.sans_echanges(lore_outils.rendu_et_texte(e["chemin"])[0]))
	return lore_livre.libelle_selection(selection), chaps


@app.get("/admin/lore/livre", response_class=HTMLResponse)
def admin_lore_livre(request: Request, current_user: Annotated[User, Depends(get_current_user)],
					 selection: str = Query("redige", max_length=60)):
	"""Une sélection du lore sur une seule page, mise en page pour l'impression (→ PDF)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	titre, chaps = _lore_livre(selection)
	return templates.TemplateResponse(
		request=request, name="admin_lore_livre.html",
		context={"title": titre, "chapitres": chaps, "selection": selection}
	)


@app.get("/admin/lore/livre.epub")
def admin_lore_livre_epub(current_user: Annotated[User, Depends(get_current_user)],
						  selection: str = Query("redige", max_length=60)):
	"""La même sélection en EPUB 3 (utils/lore_livre.py), pour liseuse."""
	_exiger_admin_api(current_user)
	titre, chaps = _lore_livre(selection)
	donnees = lore_livre.epub(f"Telluris — {titre}", chaps, f"urn:telluris:lore:{selection}")
	return Response(content=donnees, media_type="application/epub+zip",
					headers={"Content-Disposition": f'attachment; filename="{lore_livre.nom_fichier(selection)}"'})


@app.post("/admin/lore/audio")
def admin_lore_audio(body: dict, current_user: Annotated[User, Depends(get_current_user)]):
	"""Lance (ou retrouve en cache) l'audio Piper des blocs envoyés → état des tronçons
	(utils/lore_audio.py). 503 sans Piper : le client garde la voix du navigateur."""
	_exiger_admin_api(current_user)
	if not lore_audio.piper_disponible():
		raise HTTPException(status_code=503, detail="Piper absent du conteneur")
	try:
		return lore_audio.GENERATEUR.demander(body.get("textes"), body.get("voix") or lore_audio.VOIX_DEFAUT,
											  prefetch=bool(body.get("prefetch")))
	except ValueError as e:
		raise HTTPException(status_code=400, detail=str(e))


@app.get("/admin/lore/audio/etat/{cle_plan}")
def admin_lore_audio_etat(cle_plan: str, current_user: Annotated[User, Depends(get_current_user)]):
	"""État d'un plan déjà demandé (sondé par le client tant qu'il est `en_cours`).
	⚠️ Routes audio déclarées AVANT `/admin/lore/{cle:path}`, qui les capterait."""
	_exiger_admin_api(current_user)
	etat = lore_audio.GENERATEUR.etat(cle_plan)
	if etat is None:
		raise HTTPException(status_code=404, detail="Plan inconnu")
	return etat


@app.get("/admin/lore/audio/fichier/{nom}")
def admin_lore_audio_fichier(nom: str, current_user: Annotated[User, Depends(get_current_user)]):
	"""Un tronçon audio (nom = empreinte de son contenu : immuable, cache long)."""
	_exiger_admin_api(current_user)
	chemin = lore_audio.GENERATEUR.chemin(nom)
	if chemin is None:
		raise HTTPException(status_code=404, detail="Audio inconnu")
	return FileResponse(chemin, media_type="audio/mpeg" if nom.endswith(".mp3") else "audio/wav",
						headers={"Cache-Control": "private, max-age=31536000, immutable"})


@app.get("/admin/lore/chronologie", response_class=HTMLResponse)
def admin_lore_chronologie(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Frise SVG du lore (docs/lore/chronologie.json, utils/chronologie.py). ⚠️ Déclarée AVANT
	`/admin/lore/{cle:path}`, qui la capterait sinon (404 « fichier de lore inconnu »)."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_lore_chronologie.html",
		# JSON sérialisé ICI, sans `|tojson` : ce filtre trie les clés, et l'appui long doit
		# montrer chaque élément dans l'ordre de sa source. Même échappement HTML que `tojson`.
		context={"payload_json": htmlsafe_json_dumps(chronologie_util.payload(chronologie_util.charger()), ensure_ascii=False)}
	)


@app.get("/admin/lore/{cle:path}", response_class=HTMLResponse)
def admin_lore_fichier(cle: str, request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Un fichier du lore rendu en HTML. ⚠️ Liste blanche (`lore.chemin_de`) : 404 hors périmètre."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	chemin = lore_util.chemin_de(cle)
	if chemin is None:
		raise HTTPException(status_code=404, detail="Fichier de lore inconnu")
	entrees = lore_util.lister()
	entree = next(e for e in entrees if e["chemin"] == chemin)
	voisins = [e for e in entrees if e["section"] == entree["section"]]
	k = voisins.index(entree)
	corps, sommaire, texte = lore_outils.rendu_et_texte(chemin)
	donnees = lore_outils.charger_entites()
	compte = lore_outils.entites_citees(texte, donnees)
	entree = dict(entree, minutes=lore_outils.duree_minutes(lore_outils.nb_mots(texte)),
				  mtime=int((lore_util.RACINE / chemin).stat().st_mtime))
	parcours = lore_outils.parcours(lore_outils.enrichir(entrees))
	return templates.TemplateResponse(
		request=request,
		name="admin_lore.html",
		context={"title": entree["titre"], "entree": entree, "sommaire": sommaire,
				 "corps": lore_outils.lier_entites(corps, donnees, entree["cle"]),
				 "illustrations": lore_outils.illustrations(compte, donnees, cle_courante=entree["cle"]),
				 "etape": lore_outils.position_parcours(parcours, entree["cle"]),
				 "audio_lore": lore_audio.options_client(lore_audio.piper_disponible()),
				 "precedent": voisins[k - 1] if k > 0 else None,
				 "suivant": voisins[k + 1] if k + 1 < len(voisins) else None}
	)


@app.get("/admin/sorts/data")
def admin_sorts_data(current_user: Annotated[User, Depends(get_current_user)]):
	"""Sorts groupés par école (cf. utils/catalogue_capacites), docs bruts compris."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	docs = find_docs({"type": "sort"})
	if docs is None:
		raise HTTPException(status_code=503, detail="Base injoignable")
	ids = catalogue_capacites.items_composants(docs)
	items = find_docs({"_id": {"$in": ids}}, fields=["_id", "nom", "icon"]) if ids else []
	return catalogue_capacites.catalogue_sorts(
		docs, {d["_id"]: d for d in items or [] if d.get("_id")}, get_doc("rules:vocations"))


@app.get("/admin/competences/data")
def admin_competences_data(current_user: Annotated[User, Depends(get_current_user)]):
	"""Compétences groupées par vocation (cf. utils/catalogue_capacites), docs bruts compris."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	docs = find_docs({"type": "competence"})
	if docs is None:
		raise HTTPException(status_code=503, detail="Base injoignable")
	return catalogue_capacites.catalogue_competences(docs, get_doc("rules:vocations"))


@app.get("/admin/matieres/data")
def admin_matieres_data(current_user: Annotated[User, Depends(get_current_user)]):
	"""Matières qui apportent quelque chose au sur-mesure, chiffres tels que le façonnage les
	lit, familles de pièces ouvertes par leurs tags (cf. utils/catalogue_matieres)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	docs = find_docs({"type": "item"})
	if docs is None:
		raise HTTPException(status_code=503, detail="Base injoignable")
	return catalogue_matieres.catalogue(docs, find_docs({"type": "espece"}))


@app.get("/admin/recettes-graphe", response_class=HTMLResponse)
def admin_recettes_graphe(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	"""Écran « Graphe des recettes » : réseau item → recette → item, recherche, filtres, fiche."""
	redirect = _require_admin_page(request, current_user)
	if redirect:
		return redirect
	return templates.TemplateResponse(
		request=request,
		name="admin_recettes_graphe.html",
		context={"title": "Graphe des recettes"}
	)


@app.get("/admin/recettes-graphe/data")
def admin_recettes_graphe_data(current_user: Annotated[User, Depends(get_current_user)]):
	"""Graphe complet (cf. utils/graphe_recettes). ⚠️ find_docs PROJETÉ sur les items : le
	graphe n'a besoin que de l'étiquette, la fiche relit le doc entier à la demande."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	recettes = find_docs({"type": "recette"}) or []
	items = find_docs({"type": "item"},
					  fields=["_id", "nom", "icon", "categorie", "sous_categorie", "rarete",
							  "tags", "fabrication"]) or []
	return graphe_recettes.construire_graphe(recettes, items)


@app.get("/admin/recettes-graphe/item")
def admin_recettes_graphe_item(
	current_user: Annotated[User, Depends(get_current_user)],
	item_id: str = Query("", alias="id"),
):
	"""Fiche d'un item : doc complet + fourchette de prix (calculée ici, pas pour tout le graphe)."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	if not item_id.startswith("item:"):
		raise HTTPException(status_code=400, detail="Paramètre 'id' (item:…) requis")
	doc = get_doc(item_id)
	if not doc:
		return {"doc": None, "prix": None}
	pmin, pmax = prix_range_cuivre(doc, item_id)
	return {"doc": doc, "prix": {"min": pmin, "max": pmax}}


@app.post("/admin/simulateur/run")
def admin_simulateur_run(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: dict = Body(...),
):
	"""Lance N passes de duel + calcule les potentiels des deux camps.

	Body : {"a": {"type": "espece"|"character", "id", "profil"?}, "b": {…},
	"distance": int, "passes": int}. Bornes serveur sur distance/passes — un admin ne
	doit pas pouvoir pendre le process. Les belligérants sont construits UNE fois
	(build_joueur_snapshot lit la base) et repassés au duel comme aux potentiels."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	distance = max(1, min(50, int(payload.get("distance") or 5)))
	passes = max(1, min(5000, int(payload.get("passes") or 500)))
	# Terrain = tags de battle_map (furtivité d'entrée + conditions d'arsenal). Bornés :
	# une liste forgée ne doit pas gonfler les logs ni le payload.
	terrain = [str(t).strip()[:40] for t in (payload.get("terrain") or [])[:12] if str(t).strip()]
	# Facteur de létalité ESSAYÉ le temps de ce run : il ne touche ni la base ni la partie
	# des joueurs (ContextVar, isolé à cette requête — cf. character_stats). Il doit
	# envelopper la CONSTRUCTION des belligérants autant que le duel : PA et dégâts sont
	# figés dans les snapshots, les calculer avant l'override ne changerait rien.
	facteur_reel = int(character_stats.FACTEUR_DEGATS_ARMURE)
	facteur = max(1, min(200, int(payload.get("facteur_armure") or facteur_reel)))
	# Objets (consommables du sac) autorisés ou non — clé absente ⇒ autorisés, le
	# comportement d'avant.
	objets = bool(payload.get("objets", True))

	def _potentiels(bel):
		return {
			"combat": potentiel_util.potentiel_combat(bel["snapshot_reference"], bel["arsenal"]),
			"support": potentiel_util.potentiel_support(bel["snapshot_reference"], bel["arsenal"]),
		}

	with character_stats.facteur_degats_armure_simule(facteur):
		try:
			bel_a = simulateur_util.construire_belligerant(payload.get("a"), get_doc,
														  tuple(terrain), objets)
			bel_b = simulateur_util.construire_belligerant(payload.get("b"), get_doc,
														  tuple(terrain), objets)
		except ValueError as e:
			raise HTTPException(status_code=422, detail=str(e))
		except LookupError as e:
			raise HTTPException(status_code=404, detail=str(e))
		resultats = simulateur_util.simuler_belligerants(bel_a, bel_b, distance, passes)
		potentiels = {"a": _potentiels(bel_a), "b": _potentiels(bel_b)}

	return {
		"resultats": resultats,
		"potentiels": potentiels,
		"terrain": terrain,
		"objets": objets,
		# Les clés réellement forcées par camp — un run truqué doit le dire à l'écran.
		"stats_forcees": {
			camp: sorted((simulateur_util.normaliser_stats_forcees(
				(payload.get(camp) or {}).get("stats")) or {}).keys())
			for camp in ("a", "b")
		},
		# Emplacements réellement équipés (lus sur le snapshot, donc APRÈS validation).
		"equipement": {
			camp: sorted((bel["snapshot_reference"].get("_sim_equipement") or {}).keys())
			for camp, bel in (("a", bel_a), ("b", bel_b))
		},
		# Le facteur essayé ET celui du monde : l'écran doit pouvoir dire qu'il a dévié.
		"facteur_armure": facteur,
		"facteur_armure_reel": facteur_reel,
		# Les pondérations affichées à l'écran — la règle éditable vit dans utils/potentiel.
		"regles": potentiel_util.REGLES_POTENTIEL,
	}


@app.post("/admin/simulateur/profil")
def admin_simulateur_profil(
	current_user: Annotated[User, Depends(get_current_user)],
	payload: dict = Body(...),
):
	"""Stats dérivées d'UN belligérant, telles que le duel les jouerait.

	C'est ce qui permet à l'overlay « stats forcées » de s'ouvrir pré-rempli avec les
	vraies valeurs, sans avoir à lancer une simulation d'abord. Même terrain et même
	facteur simulé que le run, sinon les PA affichés ne seraient pas ceux qu'on va jouer."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	terrain = [str(t).strip()[:40] for t in (payload.get("terrain") or [])[:12] if str(t).strip()]
	facteur = max(1, min(200, int(payload.get("facteur_armure")
								  or character_stats.FACTEUR_DEGATS_ARMURE)))
	with character_stats.facteur_degats_armure_simule(facteur):
		try:
			bel = simulateur_util.construire_belligerant(payload.get("spec"), get_doc,
														 tuple(terrain),
														 bool(payload.get("objets", True)))
		except ValueError as e:
			raise HTTPException(status_code=422, detail=str(e))
		except LookupError as e:
			raise HTTPException(status_code=404, detail=str(e))
		return {"label": bel["label"],
				"profil": simulateur_util.fiche_snapshot(bel["snapshot_reference"])}


# Colonnes calculées de /admin/table, dans leur ordre d'affichage.
POTENTIEL_COLONNES = ["potentiel_combat", "potentiel_survie", "potentiel_support"]
RANG_COLONNES = ["potentiel_rang", "fuite_pct", "rang", "rang_libelle"]


@app.get("/admin/simulateur/potentiels")
def admin_simulateur_potentiels(
	current_user: Annotated[User, Depends(get_current_user)],
	doc_type: str = Query("", alias="type"),
):
	"""Potentiels de combat/support de TOUS les docs d'un type — colonnes calculées de
	l'écran /admin/table (espece et character seulement).

	⚠️ Les valeurs restent HORS des docs : le tableau les affiche en colonnes virtuelles,
	sinon un Save de l'éditeur JSON persisterait des dérivées en base. Espèce = snapshot
	médian sans profil (baseline comparable) ; character = pleine forme, barre d'action.
	Un doc invalide est simplement absent du résultat — sa ligne reste dans le tableau."""
	if (not current_user or "admin" not in current_user or current_user["admin"] != 1):
		raise HTTPException(status_code=403, detail="Admin only")
	t = (doc_type or "").strip()
	if t not in ("espece", "character"):
		raise HTTPException(status_code=422,
							detail="Potentiels calculables pour 'espece' ou 'character' seulement")
	# Cache de requête posé À LA MAIN : le middleware le coupe sur /admin, et sans lui chaque
	# `get_doc` / `find_docs` partait en base (~5 000 + ~800 pour 318 espèces → 504). Lecture seule.
	with db_config.cache_de_requete():
		return _potentiels_de_type(t)


def _potentiels_de_type(t: str) -> dict:
	"""Corps de `admin_simulateur_potentiels` (type déjà validé), sous cache de requête."""
	docs = [d for d in (find_docs({"type": t}) or [])
			if not str(d.get("_id", "")).startswith("user:")]
	# Les docs sont déjà en main : construire_belligerant les relit par ce getter local
	# (une espèce ne relit qu'elle-même ; un character relit aussi ses items équipés,
	# eux via la base).
	locaux = {d["_id"]: d for d in docs if d.get("_id")}
	def _get_doc_local(doc_id):
		return locaux.get(doc_id) or get_doc(doc_id)
	# TRACES (504 du 12/12) : avancement et part de la base dans le journal du serveur — le
	# calcul continue après que le proxy a coupé, le journal dit donc jusqu'où il est allé.
	t0, db0 = time.perf_counter(), db_config.stats_db()
	def _trace(etape):
		db = db_config.stats_db()
		logger.info("potentiels %s : %s — %.1f s (base %.1f s, get:%d find:%d)", t, etape,
					time.perf_counter() - t0, db["s"] - db0["s"],
					db["get"] - db0["get"], db["find"] - db0["find"])
	_trace(f"{len(docs)} docs lus")
	durees = []
	potentiels = {}
	for i, d in enumerate(docs, 1):
		did = d.get("_id")
		if not did:
			continue
		if i % 50 == 0:
			_trace(f"{i}/{len(docs)}")
		t_doc = time.perf_counter()
		try:
			bel = simulateur_util.construire_belligerant({"type": t, "id": did}, _get_doc_local)
			# UN seul appel : `survie` est le sous-score défensif de potentiel_combat.
			combat_pot = potentiel_util.potentiel_combat(bel["snapshot_reference"], bel["arsenal"])
			# Espèce : potentiel ÉQUIPEMENT ESPÉRÉ + bonus humanoïde compris (même valeur que le
			# plancher des épreuves de rang) ; la survie reste celle du spécimen nu.
			total = (potentiel_util.potentiel_espece(did, None, _get_doc_local)["total"]
					 if t == "espece" else combat_pot["total"])
			potentiels[did] = {
				"potentiel_combat": total,
				"potentiel_survie": combat_pot["survie"],
				"potentiel_support": potentiel_util.potentiel_support(
					bel["snapshot_reference"], bel["arsenal"])["total"],
			}
		except Exception:
			continue
		if t == "espece":
			# Rang de dangerosité (`potentiel.rang_espece`) : calcul à part, sous le grade de
			# référence — son échec n'efface pas les potentiels déjà obtenus.
			try:
				potentiels[did].update(potentiel_util.rang_espece(did, _get_doc_local))
			except Exception:
				pass
		durees.append((time.perf_counter() - t_doc, did))
	_trace(f"fini, {len(potentiels)} calculés")
	logger.info("potentiels %s : plus lents %s", t, " ".join(
		f"{did}={s:.2f}s" for s, did in sorted(durees, reverse=True)[:8]))
	return {"type": t, "potentiels": potentiels,
			"colonnes": POTENTIEL_COLONNES + (RANG_COLONNES if t == "espece" else [])}

# ── Pages legal ───────────────────────────────────────────────────────

@app.get("/mentions", response_class=HTMLResponse)
def mentions_legales(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	return templates.TemplateResponse(
		request=request,
		name="mentions_legales_telluris.html",
		context={"title": "Mentions légales",
				 "credits_audio": Markup(c) if (c := lire_credits(f"{SOUNDS_PATH}/license.txt")) else None},
	)

@app.get("/contact", response_class=HTMLResponse)
def contact_info(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	return templates.TemplateResponse(
		request=request,
		name="contact_telluris.html",
		context={"title": "Contact"},
	)
	
@app.get("/confidentialite", response_class=HTMLResponse)
def confidentialite_info(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	return templates.TemplateResponse(
		request=request,
		name="confidentialite_telluris.html",
		context={"title": "Confidentialité"},
	)
	
@app.get("/presse", response_class=HTMLResponse)
def presse_info(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
	return templates.TemplateResponse(
		request=request,
		name="presse_telluris.html",
		context={"title": "Presse",
				 "taille_kit": f"{len(kit_presse.archive()) / 1e6:.1f}".replace(".", ",")},
	)

@app.get("/presse/telluris_logos.zip")
def presse_logos():
	return Response(kit_presse.archive(), media_type="application/zip",
					headers={"Content-Disposition": 'attachment; filename="telluris_logos.zip"'})
	
	