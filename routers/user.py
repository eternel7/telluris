from typing import Annotated
from fastapi import FastAPI, HTTPException, Depends, APIRouter, Response, Request, Body
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel
import bcrypt
import copy
import re
import uuid
import random
import os
from db.config import save_doc, save_docs, get_doc, delete_doc, find_docs
from utils import pouvoirs_objets
from utils import exigence_arme
from utils import exigence_caract
from utils import palier_vocation
from utils import banc_test as banc_test_util
from utils.auth import get_current_user, create_access_token, ouvrir_session, fermer_session, revoquer_sessions
from utils.characters import (
	get_user_characters, get_selected_character, grant_xp,
	sync_equipment_bonus, carried_weight, charge_max_of,
	restriction_satisfaite,
	main_occupee_par_deux_mains, liberer_pour_deux_mains, equiper_au_depart,
	item_ref_id, item_ref_weight, resolve_item_ref, poids_bounds, tirer_poids, lieu_label,
	ref_gardee, garder_ref,
	money_to_cuivre, cuivre_to_purse, credit_character,
	nettoyer_nom_objet, renommer_ref, marquer_joue,
)
from utils.marche import (
	debit_character, merchant_cha, prix_achat_lieu, marchander,
	convertir_apres_achat, resolve_stock_vente, tick_atelier, lieu_buys, params_vente_lieu,
	fiche_item_fields, flux_cite, persister_flux, est_negociant, cles_consommees,
	get_relation, relation_value, marchandage_bloque, appliquer_marchandage,
	compter_transaction, ingredients_sorts_monde, items_issus_trophee,
	prix_courant, prix_marche, stock_cible_pour, _relation_seuil_bonus, now_epoch,
	relations_lieux_payload, prix_lot_achat, quantite_lot, LOT_ACHAT_MAX,
)
from utils.lieux import get_lieu_links, get_lieu_directions, est_cite_de_depart, connexions_du_lieu, noeud_destination, lieu_est_ville_image
from utils import donjon
from utils import images_relais
from utils import tresor as tresor_util
from utils.combat import instantiate_monsters, instantiate_rencontre, create_combat_doc, resolve_first_turns, finalize_combat, build_monster_snapshot, _crediter_xp_membre
from utils import combat_arrivee
from utils.zones import resolve_zone_event, load_zone_defs_for_lieu, resolve_recolte, peupler_lieu
from utils import zones as zones_util
from utils import quetes
from utils import calendrier
from utils import bois
from utils import carcasse
from utils import consommables
from utils import pieges_exploration
from utils import charge_magie
from utils import vol as vol_util
from utils import traversee as traversee_util
from utils import bruit as bruit_util
from utils import sorts as sorts_util
from utils import competences as competences_util
from utils import slots_actions
from utils import focalisation
from utils import activites
from utils import guides
from utils import intro
from utils import transport
from utils import recrutement
from utils import mercenaires
from utils import acces
from utils import traces_vecues
from utils import archives
from utils import passe_muraille
from utils import pnj as pnj_util
from utils import proprietes
from utils import colonisation
from utils import cadence
from utils import courriel
from utils import motdepasse
from utils import montures
from utils import contenants
from utils import escorte
from utils import indicateurs
from utils import expedition
from utils import traces as traces_util
from utils import filtres_boutique
from utils import auberge
from utils import fiche as fiche_util
from utils import vocations as vocations_util
from utils import scriptorium
from utils import negoce
from utils import renom
from utils import journal as journal_util
from models import character_stats
from models.character_stats import (
	BaseStats, EquipmentBonus, compute_derived_stats, DerivedStats,
	compute_xp_cost, compute_stat_cap, compute_character_level
)

class User(BaseModel):
	email: str
	username: str | None = None
	disabled: bool | None = None
	
user_router = APIRouter()

class RegisterRequest(BaseModel):
	username: str
	email: str
	password: str
	password_again: str

def _ip_appelant(request: Request) -> str:
	return cadence.ip_du_client(request.client.host if request.client else "",
								request.headers.get("x-forwarded-for", ""))

@user_router.post("/register")
async def register_user(user: RegisterRequest, request: Request):
	# Une adresse, pas un identifiant libre : `user:google_<sub>` / `user:apple_<sub>` sont
	# réservés aux comptes sociaux (routers/oauth.py), et l'id du doc est bâti dessus.
	if (len(user.email) > 254 or user.email.count("@") != 1
			or any(c.isspace() or c in "/\\" for c in user.email)):
		raise HTTPException(status_code=400, detail="Adresse de courriel invalide")
	# Plafond par IP avant la base : il freine la création en série comme le balayage
	# d'adresses (« existe déjà » en dit une à chaque essai, d'où tout essai compté).
	if cadence.plafond_atteint(_ip_appelant(request), seau="inscription"):
		raise HTTPException(status_code=429,
							detail="Trop d'inscriptions depuis cet emplacement. Réessayez plus tard.")

	user_id = "user:"+user.email
	user_doc = get_doc(user_id)
	if user_doc:
		raise HTTPException(status_code=400, detail="L'utilisateur existe déjà")

	# Même règle qu'à la réinitialisation (source unique) : le champ annonçait
	# « 8 caractères, 1 majuscule, 1 chiffre, 1 symbole » sans que rien ne le vérifie.
	erreur = motdepasse.verifier_force(user.password, user.password_again)
	if erreur:
		raise HTTPException(status_code=400, detail=erreur)

	hashed_pw = bcrypt.hashpw(user.password.encode(), bcrypt.gensalt())
	token = create_access_token({"user_id": user_id})

	save_doc({
		"_id": user_id,
		"username": user.username,
		"email": user.email,
		"type": "user",
		"password": hashed_pw.decode(),
		"token": token
	})
	content = {"token": token, "user_id": user_id, "username": user.username}
	response = JSONResponse(content=content)
	ouvrir_session(response, user_id)
	return response

class LoginRequest(BaseModel):
	email: str
	password: str
	
@user_router.post("/login")
async def login_user(user: LoginRequest, request: Request):
	# Avant bcrypt : un essai refusé ne coûte ni lecture ni calcul. Le bon sceau est refusé
	# aussi — sinon la réponse dirait à l'acharné qu'il l'a trouvé.
	ip = _ip_appelant(request)
	if cadence.connexion_bloquee(ip, user.email):
		raise HTTPException(status_code=429,
							detail="Trop d'essais infructueux. Réessayez dans un quart d'heure.")
	user_doc = get_doc("user:"+user.email)
	# Compte social (ou sceau tombé au rattachement OAuth) : pas de `password` → refus net, pas de 500.
	if (not user_doc or not user_doc.get("password")
			or not bcrypt.checkpw(user.password.encode(), user_doc["password"].encode())):
		cadence.noter_echec_connexion(ip, user.email)
		raise HTTPException(status_code=400, detail="Invalid credentials")
		
	token = create_access_token({"user_id": user_doc["_id"]})
	content = {"token": token, "user_id":	user_doc["_id"], "username":	user_doc["username"]}
	response = JSONResponse(content=content)
	ouvrir_session(response, user_doc["_id"])
	return	response

@user_router.post("/auth/rafraichir")
async def rafraichir_session(current_user: Annotated[User, Depends(get_current_user)]):
	"""Renouvellement explicite. La rotation elle-même est faite AVANT l'endpoint par
	`session.RafraichissementMiddleware` (pour toute requête) : ici, on ne fait que dire
	si une session valide en est sortie."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	return {"ok": True}

@user_router.post("/auth/deconnexion")
async def deconnexion(request: Request):
	"""Révoque la session (famille de rafraîchissement) et efface les cookies."""
	response = JSONResponse(content={"ok": True})
	fermer_session(request, response)
	return response

class OubliRequest(BaseModel):
	email: str

def _base_url_courriel(request: Request) -> str:
	"""Origine des liens envoyés par courriel. `APP_BASE_URL` D'ABORD : `request.base_url`
	se construit sur l'en-tête `Host`, que le client choisit — un lien de réinitialisation
	bâti dessus partirait vers le domaine de l'attaquant, dans la boîte de la victime."""
	return os.getenv("APP_BASE_URL") or str(request.base_url)

@user_router.post("/mot-de-passe/oubli")
async def mot_de_passe_oubli(request: Request, demande: OubliRequest):
	"""Demande de réinitialisation. ⚠️ Réponse IDENTIQUE que l'adresse soit connue ou non
	(et quel que soit le sort de l'envoi) : distinguer les deux ferait de cet écran un
	oracle disant quelles adresses ont un compte."""
	# Plafond par IP AVANT toute lecture : c'est le balayage d'adresses au hasard qu'il
	# freine, et celui-là ne touche jamais un compte. Un 429 ici ne dit rien d'un compte
	# (il ne dépend que de l'appelant), donc il peut être franc — contrairement au refus
	# de cadence plus bas, qui doit se taire.
	ip = _ip_appelant(request)
	if cadence.plafond_atteint(ip):
		raise HTTPException(status_code=429,
							detail="Trop de demandes depuis cet emplacement. Réessayez plus tard.")

	email = (demande.email or "").strip()
	user_doc = get_doc("user:" + email) if email else None
	if user_doc:
		jetons = motdepasse.jetons_du_compte(user_doc["_id"], find_docs)
		for perime in motdepasse.jetons_perimes(jetons):
			delete_doc(perime)
		# Cadence max : on REND LA MÊME RÉPONSE sans rien envoyer. Le joueur pressé
		# ne voit pas de différence, la boîte visée ne prend pas l'averse.
		if motdepasse.demande_trop_recente(jetons):
			return {"message": motdepasse.MESSAGE_DEMANDE}

		jeton, doc_jeton = motdepasse.nouveau_jeton(user_doc["_id"])
		if save_doc(doc_jeton) is not None:
			lien = motdepasse.lien_reinitialisation(_base_url_courriel(request), jeton)
			sujet, corps = motdepasse.courriel_de_reinitialisation(user_doc.get("username"), lien)
			# Destinataire = l'adresse PORTÉE PAR LE COMPTE, jamais la chaîne saisie : un
			# compte social sans courriel (`user:apple_<sub>`) ne doit rien recevoir.
			courriel.envoyer(user_doc.get("email") or "", sujet, corps)
	return {"message": motdepasse.MESSAGE_DEMANDE}

class ReinitialisationRequest(BaseModel):
	jeton: str
	password: str
	password_again: str

@user_router.post("/mot-de-passe/reinitialiser")
async def mot_de_passe_reinitialiser(demande: ReinitialisationRequest):
	"""Grave le nouveau sceau et CONSOMME le lien. Le jeton est contrôlé avant le mot de
	passe, mais n'est détruit qu'après l'écriture : une saisie refusée laisse le joueur
	réessayer avec le même lien."""
	doc_jeton = motdepasse.jeton_utilisable(demande.jeton, get_doc)
	if not doc_jeton:
		raise HTTPException(status_code=400, detail="Lien de réinitialisation invalide ou expiré")

	erreur = motdepasse.verifier_force(demande.password, demande.password_again)
	if erreur:
		raise HTTPException(status_code=400, detail=erreur)

	user_doc = get_doc(doc_jeton["user_id"])
	if not user_doc:
		raise HTTPException(status_code=400, detail="Lien de réinitialisation invalide ou expiré")

	user_doc["password"] = bcrypt.hashpw(demande.password.encode(), bcrypt.gensalt()).decode()
	if save_doc(user_doc) is None:
		raise HTTPException(status_code=500, detail="Échec de l'enregistrement du nouveau sceau")
	delete_doc(doc_jeton)
	# Nouveau sceau : toute session ouverte avec l'ancien est fermée (accès restants ≤ 15 min).
	revoquer_sessions(user_doc["_id"])
	return {"reinitialise": True}

@user_router.post("/character")
async def add_character(response: Response, current_user: Annotated[User, Depends(get_current_user)], characterinfo: dict = Body(...),):
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	
	user_id = current_user["_id"]
	db_user = get_doc(user_id)
	if not db_user:
		raise HTTPException(status_code=404, detail="User not found")

	# Le portrait est obligatoire : on rejette une image manquante, non-string,
	# avec séparateur de chemin (anti path-traversal) ou absente du dossier des portraits.
	image = characterinfo.get("image") if characterinfo else None
	characters_dir = os.path.join(os.path.dirname(__file__), "..", "templates", "resources", "characters")
	if (not isinstance(image, str) or not image
			or "/" in image or "\\" in image
			or not images_relais.existe(os.path.join(characters_dir, image))):
		raise HTTPException(status_code=422, detail="Un portrait valide est requis pour créer un personnage.")

	# La cité de départ est obligatoire, au même titre que le portrait : sans elle le
	# personnage naît HORS DU MONDE (`cite`/`lieu` vides, position 0,0) et n'est plus jouable.
	# ⚠️ `get_doc("")` ne rend PAS None : `couchdb2` construit l'URL en joignant les segments,
	# donc un id vide interroge la RACINE de la base et rend son document d'info — un dict,
	# sans `default_position`. Le repli `{"x":0,"y":0}` avalait donc la faute jusqu'au bout,
	# sans la moindre exception.
	# ⚠️ On exige une cité RÉELLEMENT PROPOSÉE (`lieux.est_cite_de_depart`, la source unique
	# qui alimente aussi la grille de l'écran de création) et pas seulement un `lieu:*` qui
	# existe : sinon une requête forgée ferait naître un personnage dans une boutique ou une
	# salle de donjon.
	cite = characterinfo.get("cite") if characterinfo else None
	if not est_cite_de_depart(cite, get_doc):
		raise HTTPException(status_code=422, detail="Une cité de départ valide est requise pour créer un personnage.")
	lieu = get_doc(cite)

	# Prénom et nom étaient écrits BRUTS : ni longueur maximale, ni retrait des caractères de
	# contrôle, et aucun `maxlength` côté client. C'est le nom que la salle commune d'une
	# taverne fige dans `auteur_nom` et montre à TOUS LES AUTRES JOUEURS — il doit être borné
	# AVANT d'y entrer. ⚠️ On BORNE sans échapper (Convention §9) : c'est `escapeHtml` qui
	# neutralise au rendu, échapper ici produirait un double échappement.
	prenom = auberge.nettoyer_ligne(characterinfo.get("prenom") if characterinfo else "", IDENTITE_MAX)
	nom = auberge.nettoyer_ligne(characterinfo.get("nom") if characterinfo else "", IDENTITE_MAX)
	if not prenom or not nom:
		raise HTTPException(status_code=422, detail="Un prénom et un nom sont requis pour créer un personnage.")

	if (characterinfo and "bonusStats" in characterinfo):
		caractUp = characterinfo["bonusStats"]
		points_depenses = sum(
			sum(i * character_stats.XP_COEFF.get(key, 1) for i in range(1, bonus + 1))
			for key, bonus in caractUp.items()
		)
		if points_depenses>10:
			raise HTTPException(status_code=406, detail="Incorrect info for character creation, to much points spend.")
		races = get_doc("rules:races")
		race = next((r for r in races["value"] if r["id"] == characterinfo["race"]), None)
		caract = {
			k: race['stats'].get(k, 0) + caractUp.get(k, 0)
			for k in race['stats']
		}
		base = BaseStats(
			v=caract.get("V", 0),
			f=caract.get("F", 0),
			r=caract.get("R", 0),
			ag=caract.get("Ag", 0),
			vol=caract.get("Vol", 0),
			int_=caract.get("Int", 0),
			cha=caract.get("Cha", 0),
			ch=caract.get("Ch", 0),
		)
		derived = compute_derived_stats(base=base, niveau=0)
		position = lieu.get("default_position",{"x" : 0, "y" : 0})
		vocations = get_doc("rules:vocations")
		vocation = next((v for v in vocations["value"] if v["id"] == characterinfo["voc"]), None)
		inventaire_de_base = vocation.get("equipement_de_base", []) if vocation else []

		# Garde anti-faute-de-frappe : chaque réf d'équipement de départ doit résoudre
		# vers un item existant (IDs CouchDB sensibles à la casse). Une réf morte est
		# ignorée ET signalée — sinon elle resterait dans l'inventaire du personnage,
		# invisible et non équipable (resolve_item_ref / _inventory_payload la filtrent
		# silencieusement à l'affichage).
		inventaire_valide = []
		for ref in inventaire_de_base:
			if resolve_item_ref(ref):
				inventaire_valide.append(ref)
			else:
				print(f"[add_character] equipement_de_base ignoré (item introuvable) : "
					f"{item_ref_id(ref)!r} — vocation {characterinfo['voc']!r}")
		inventaire_de_base = inventaire_valide

		# Sort de départ : les vocations « pures magiciennes » (SORT_VOCATIONS_DEPART)
		# choisissent UN sort niveau 0 de l'école native de leur vocation à la
		# création (validé serveur, cf. sorts.sort_de_depart_valide).
		# Dégradé gracieux : si aucun sort niveau 0 n'existe encore en base pour la
		# vocation (contenu non importé), on laisse créer sans sort.
		sorts_init: list = []
		if characterinfo["voc"] in character_stats.SORT_VOCATIONS_DEPART:
			sort_initial = characterinfo.get("sort_initial")
			if sort_initial:
				sort_doc = sorts_util.normaliser_sort(get_doc(sort_initial))
				if not sorts_util.sort_de_depart_valide(sort_doc, characterinfo["voc"], vocations):
					raise HTTPException(status_code=422, detail="Sort de départ invalide pour cette vocation.")
				sorts_init = [sort_doc["id"]]
			else:
				candidats = [s for d in find_docs({"type": "sort"})
							 if (s := sorts_util.normaliser_sort(d))
							 and sorts_util.sort_de_depart_valide(s, characterinfo["voc"], vocations)]
				if candidats:
					raise HTTPException(status_code=422, detail="Choisissez un sort de départ pour cette vocation.")

		# Compétence de départ : miroir exact du sort pour TOUTES les autres vocations
		# (complément de SORT_VOCATIONS_DEPART) — on choisit un sort OU une compétence de
		# niveau 0, jamais les deux. Même dégradé gracieux si le contenu n'est pas importé.
		competences_init: list = []
		if competences_util.vocation_choisit_competence(characterinfo["voc"]):
			competence_initiale = characterinfo.get("competence_initiale")
			if competence_initiale:
				comp_doc = competences_util.normaliser_competence(get_doc(competence_initiale))
				if (not comp_doc or comp_doc["vocation"] != characterinfo["voc"]
						or comp_doc["niveau"] != 0):
					raise HTTPException(status_code=422, detail="Compétence de départ invalide pour cette vocation.")
				competences_init = [comp_doc["id"]]
			else:
				candidats = [c for d in find_docs({"type": "competence"})
							 if (c := competences_util.normaliser_competence(d))
							 and c["vocation"] == characterinfo["voc"] and c["niveau"] == 0]
				if candidats:
					raise HTTPException(status_code=422, detail="Choisissez une compétence de départ pour cette vocation.")

		unique_id = "character:" + user_id + "_" + str(uuid.uuid4())
		character_dict = {
			'_id' : unique_id,
			'user_id' : user_id,
			'type' : "character",
			'sex': characterinfo["sex"],
			'race': characterinfo["race"],
			'voc': characterinfo["voc"],
			'image': characterinfo["image"],
			'prenom': prenom,
			'nom': nom,
			'cite': characterinfo["cite"],
			'lieu': characterinfo["cite"],
			'position': position,
			'caracteristiques_current': caract,
			'currentPV': derived.pv_max,
			'currentPM': derived.pm_max,
			'lieux_visites': [characterinfo["cite"]],
			'xp_total': 0,
			'attribute_points': 0,
			'vocations_niveaux': {characterinfo["voc"]: 0},
			'inventaire': list(inventaire_de_base),
			'slots': {s: None for s in ['main_droite', 'main_gauche', 'torse', 'tete', 'epaules', 'jambes', 'pieds', 'mains', 'anneau_1', 'anneau_2', 'cou', 'ceinture']},
			'equipment_bonus': {},
			'or': 0,
			'argent': 0,
			'cuivre': 0,
			'quetes_actives': [],
			'quetes_terminees': [],
			# Rang de guilde par cité (clé = lieu_parent) — progresse via les épreuves de rang
			# du comptoir (utils/chasse). Absent ⇒ rang F ; v1 = prestige/affichage seul.
			'rangs_guilde': {},
			'sorts_connus': sorts_init,
			'competences_connues': competences_init,
			'competences_bonus': {},
			}
		# Équipement de départ EN MAIN, pas au sac : chaque objet va dans son premier slot
		# libre (mêmes règles que l'équipement manuel). AVANT les passives : une passive
		# exigeant une arme (utils/exigence_arme) ou accordée par un objet porté la voit.
		equiper_au_depart(character_dict, lambda r: get_doc(item_ref_id(r)))
		eq_bonus = sync_equipment_bonus(character_dict)
		# Une compétence passive buffe en permanence : on dénormalise son bonus, puis on
		# recalcule les max pour démarrer PV/PM pleins DANS les valeurs bufffées (une passive
		# en R relève pv_max, l'équipement porté aussi). `caracteristiques_current` reste la
		# valeur brute, jamais bufffée.
		competences_util.recompute_competences_bonus(character_dict, get_doc)
		derived = _derived_from_character(character_dict, eq_bonus)
		character_dict['currentPV'] = derived.pv_max
		character_dict['currentPM'] = derived.pm_max
		# Intro narrative : si la cité porte un bloc `intro`, le personnage démarre à
		# `position_depart` (périphérie) avec le statut en_cours — l'overlay du premier
		# /play racontera la fuite du village natal. Sans bloc : comportement inchangé.
		intro.demarrer(character_dict, lieu)
		save_doc(character_dict)
	
	return get_user_characters(current_user)
	
@user_router.delete("/character")
async def delete_character(	
	response: Response, 
	current_user: Annotated[User, Depends(get_current_user)], 
	characterinfo: dict = Body(...)):

	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	
	current_user_id = current_user["_id"]
	db_user = get_doc(current_user_id)
	if not db_user:
		raise HTTPException(status_code=404, detail="User not found")
		
	if characterinfo:
		index = characterinfo["id"]
		character_id = characterinfo["character"]["_id"]	
		characterToDelete = get_doc(character_id)
		character = characterinfo["character"]
		if (
			characterToDelete["user_id"] == current_user_id and 
			characterToDelete["sex"] == character["sex"] and
			characterToDelete["voc"] == character["voc"] and
			characterToDelete["race"] == character["race"] and
			characterToDelete["nom"] == character["nom"] and
			characterToDelete["prenom"] == character["prenom"]
		 ):
			delete_doc(characterToDelete)
		else:
			raise HTTPException(status_code=404, detail="Character not found")
	
	return get_user_characters(current_user)	
	
@user_router.post("/select_character")
def select_character(
	response: Response, 
	current_user: Annotated[User, Depends(get_current_user)], 
	characterinfo: dict = Body(...)):
	
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	
	current_user_id = current_user["_id"]
	db_user = get_doc(current_user_id)
	if not db_user:
		raise HTTPException(status_code=404, detail="User not found")
		
	if characterinfo:
		index = characterinfo["id"]
		character_id = characterinfo["character"]["_id"]	
		characterSelected = get_doc(character_id)
		character = characterinfo["character"]
		if (
			characterSelected["user_id"] == current_user_id and 
			characterSelected["sex"] == character["sex"] and
			characterSelected["voc"] == character["voc"] and
			characterSelected["race"] == character["race"] and
			characterSelected["nom"] == character["nom"] and
			characterSelected["prenom"] == character["prenom"]
		 ):
			db_user["selected_character"] = character_id
			if save_doc(db_user) is None:
				raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
			return characterSelected
		else:
			raise HTTPException(status_code=404, detail="Character not found")
	else:
		raise HTTPException(status_code=404, detail="Invalid character selection")

@user_router.post("/update_character_portrait")
def update_character_portrait(
	response: Response, 
	current_user: Annotated[User, Depends(get_current_user)], 
	portrait_info: dict = Body(...)):
	
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	
	if portrait_info:
		# Le cadrage appartient au PORTEUR affiché : la fiche sert aussi les compagnons, et le
		# leur vit sur leur doc `aventurier:*` (les jetons alliés du combat le relisent).
		# Sans `compagnon_id`, `_acteur` rend le personnage sélectionné — comportement d'avant.
		character_to_update, _principal = _acteur(current_user, portrait_info)

		match = re.search(r"translate\((-?\d+\.?\d*)px,\s*(-?\d+\.?\d*)px\)", portrait_info["value"])
		zoom = portrait_info["zoom"]
		if match:
			x = float(match.group(1))
			y = float(match.group(2))
			character_to_update["portrait_translate"] = {"x": x, "y": y}
			character_to_update["portrait_zoom"] = zoom
			if save_doc(character_to_update) is None:
				raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
			return character_to_update
		else:
			raise HTTPException(status_code=406, detail="Incorrect info for character portrait update")
	else:
		raise HTTPException(status_code=405, detail="No info for character portrait update")

# Prénom et nom : MÊME règle à la création et au renommage (`/renommer_personnage`).
IDENTITE_MAX = 30


@user_router.post("/renommer_personnage")
def renommer_personnage(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...)):
	"""Change le prénom et le nom du personnage SÉLECTIONNÉ. Pas de `_acteur` : un compagnon
	ne se rebaptise pas. Même nettoyage qu'à la création (on BORNE sans échapper, §9). Les
	copies déjà figées ailleurs (`auteur_nom` d'une table de taverne) restent historiques."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	prenom = auberge.nettoyer_ligne((body or {}).get("prenom"), IDENTITE_MAX)
	nom = auberge.nettoyer_ligne((body or {}).get("nom"), IDENTITE_MAX)
	if not prenom or not nom:
		raise HTTPException(status_code=422, detail="Un prénom et un nom sont requis.")
	character["prenom"], character["nom"] = prenom, nom
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return {"prenom": prenom, "nom": nom}


def _set_ressource_recoltable(character: dict, zone_event: dict | None, lieu_doc: dict,
	favori: tuple | None = None) -> None:
	"""Pose (ou efface) le champ transitoire `ressource_recoltable` selon l'événement de zone.
	Si l'événement est de type « ressource » et qu'une ressource est récoltable, on stocke une
	réf `{item, poids}` (poids d'instance tiré dans les bornes de l'item) ; sinon None.
	`favori` (focalisation) = (item_id, mult) → pondère le tirage de récolte ; l'activité du
	moment (`utils/activites.py`) pondère sa famille quand ce favori n'est pas au pool."""
	item_id = resolve_recolte(zone_event, lieu_doc, get_doc,
		favori=favori[0] if favori else None,
		favori_mult=favori[1] if favori else 1.0,
		favoris=activites.favoris_recolte(character, lieu_doc, get_doc))
	if not item_id:
		character["ressource_recoltable"] = None
		return
	item = get_doc(item_id)
	pmin, pmax = poids_bounds(item)
	poids = round(random.uniform(pmin, pmax), 2) if pmax > pmin else pmin
	character["ressource_recoltable"] = {"item": item_id, "poids": poids}


def _evenement_de_zone(character: dict, lieu_doc: dict, pos: dict) -> tuple:
	"""`(zone_event, lieu_peuple)` à la case `pos`. Le tirage, le biais de focalisation et la
	récolte lisent le contenu EFFECTIF du lieu (`zones.peupler_lieu` : défauts des zones
	compris) ; ⚠️ `lieu_peuple` est une copie à ne jamais sauver — l'appelant garde `lieu_doc`
	(brut) pour ses écritures (stock, location…)."""
	if not lieu_doc.get("zone_influences"):
		return None, lieu_doc
	lieu_peuple = peupler_lieu(lieu_doc, get_doc)
	zone_defs = load_zone_defs_for_lieu(lieu_peuple, get_doc)
	zone_event = resolve_zone_event(
		pos["x"], pos["y"], lieu_peuple["zone_influences"], zone_defs,
		# 🎯 quête d'abord, puis l'activité du moment : un seul biais par type d'événement.
		boost=[focalisation.boost_zone_event(character, lieu_peuple, get_doc),
			   activites.boost_zone_event(character, lieu_peuple, get_doc)],
		facteur_combat=_facteur_combat_bruit(character, lieu_doc, pos) * _facteur_combat_fete(character, lieu_doc))
	return zone_event, lieu_peuple


def _facteur_combat_fete(character: dict, lieu_doc: dict) -> float:
	"""Routes plus sûres pendant une fête (utils/calendrier.py) : `EVENT_ROUTES_FACTEUR` sur la
	cité en fête et jusqu'à `EVENT_ROUTES_PAS` connexions, 1 ailleurs. Une erreur de lecture ne
	bloque jamais un pas : facteur neutre."""
	try:
		return calendrier.facteur_routes(lieu_doc, calendrier.events_du_monde(find_docs),
										 quetes.now_epoch(), get_doc, connexions_du_lieu,
										 calendrier.events_forces(character))
	except Exception as e:
		print(f"[fetes] facteur des routes illisible ({(lieu_doc or {}).get('_id')}) : {e}")
		return 1.0


def _bruit_portee(character: dict, lieu_doc: dict | None, pos: dict | None = None) -> dict:
	"""Arguments de portée du bruit (`bruit.s_applique`) à la case du personnage. Les zones
	ne sont lues que sur une carte de ville (hors des remparts : case à rencontres)."""
	est_ville = lieu_est_ville_image(lieu_doc)
	return {"en_mer": traversee_util.en_mer(character), "est_ville": est_ville,
			"rencontres_ici": est_ville and zones_util.rencontres_a(
				lieu_doc, pos or character.get("position"), get_doc)}


def _bruit_payload(character: dict, lieu_doc: dict | None) -> dict | None:
	"""Bloc `bruit` de l'indicateur de /play (None hors de sa portée : ville, mer)."""
	return bruit_util.bloc_ici(character, lieu_doc, get_doc, **_bruit_portee(character, lieu_doc))


def _facteur_combat_bruit(character: dict, lieu_doc: dict, pos: dict | None = None) -> float:
	"""Multiplicateur de fréquence des COMBATS de zone selon le bruit du groupe
	(`utils/bruit.py`) ; 1 hors de sa portée (ville, mer) ou mécanique inactive."""
	if not bruit_util.s_applique(lieu_doc, **_bruit_portee(character, lieu_doc, pos)):
		return 1.0
	return bruit_util.facteur_combat(bruit_util.du_groupe(character, get_doc)["points"])


def _zone_event_payload(zone_event: dict | None) -> dict | None:
	"""Événement de zone tel que le client le CONSOMME — c'est-à-dire le combat, et rien
	d'autre. Le type « ressource » a déjà son canal (`ressource_recoltable`) ; tous les
	autres (`pnj`, `ambiance`, `quete`, `commerce`, `tresor`…) n'ont AUCUN code derrière et
	ne servaient qu'à un toast d'ambiance, retiré. ⚠️ Ils restent dans `table_evenements` :
	ils y pèsent comme « il ne se passe rien » et les enlever ferait monter d'autant la
	fréquence des combats aléatoires."""
	if zone_event and zone_event.get("type") == "combat":
		return zone_event
	return None


def _echecs_payload(echues: list) -> list:
	"""Courses de transport dont le délai vient d'expirer, pour le toast client."""
	return [{"titre": q.get("titre", "—"), **({"sans_sanction": True} if q.get("sans_sanction") else {})}
			for q in echues or []]


def _recolte_payload(character: dict) -> dict | None:
	"""Ressource récoltable résolue pour l'affichage (sidebar) : {item, nom, icon, poids} ou None."""
	ref = character.get("ressource_recoltable")
	if not ref:
		return None
	doc = resolve_item_ref(ref)
	if not doc:
		return None
	return {
		"item": doc.get("item"),
		"nom": doc.get("nom", "Ressource"),
		"icon": doc.get("icon", "🌿"),
		"poids": doc.get("poids", 0),
		"a_couper": bois.item_est_coupable(doc),
	}


def _ouvrir_donjon_a_etages(character: dict, donjon_doc: dict, lieu_doc: dict,
							point_apparition: dict) -> str:
	"""Ouvre la descente dans un donjon à étages : le combat unique de l'expédition, sur son
	premier étage (`lieu_doc`), le groupe furtif au point d'apparition de la connexion.
	Un combat déjà actif est REPRIS, jamais doublé (même garde que les autres entrées)."""
	for c in (find_docs({"type": "combat", "user_id": character["user_id"]}) or []):
		if c.get("character_id") == character["_id"] and c.get("status") == "active":
			return c["_id"]
	compagnons = recrutement.groupe_effectif(character, get_doc)
	montures_groupe = montures.montures_effectives(character, get_doc)
	# SECOURS : des aventuriers attendus sur ce PREMIER étage y sont retrouvés (rendez-vous de
	# donjon). Character d'abord (autoritatif, 409), docs `protege:*` ensuite.
	retrouves = escorte.rencontres_en_combat(character, lieu_doc["_id"], get_doc)
	if retrouves:
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		for doc in retrouves:
			save_doc(doc)
	proteges_groupe = escorte.proteges_effectifs(character, get_doc)
	profils = find_docs({"type": "profil"}) or []
	monstres = donjon.monstres_de_salle(
		donjon_doc, lieu_doc["_id"], profils, len(compagnons), get_doc, instantiate_monsters)
	commission = donjon.imposer_elite_commission(
		character, monstres, lieu_doc["_id"],
		donjon.especes_de_salle(donjon_doc, lieu_doc["_id"], get_doc),
		get_doc, build_monster_snapshot)
	tresor = tresor_util.preparer_tresor(
		donjon_doc, lieu_doc["_id"], profils, len(compagnons), get_doc, instantiate_monsters)
	passages = donjon.passages_de_l_etage(
		connexions_du_lieu(lieu_doc["_id"]), lieu_doc["_id"], donjon_doc,
		lambda lid: lieu_label(get_doc(lid), lid))
	tags = list(lieu_doc.get("tags") or [])
	bonus = donjon.bonus_furtivite_groupe(
		[character] + list(compagnons), tags, competences_util.furtivite_passive, get_doc)
	combat_doc = create_combat_doc(
		character, monstres, tags, lieu_doc.get("image", ""), battle_map=lieu_doc,
		compagnons=compagnons, montures=montures_groupe, proteges=proteges_groupe,
		point_apparition=point_apparition,
		etages={"donjon": donjon_doc["_id"], "etage": lieu_doc["_id"],
				"passages": passages, "archives": []},
		furtivite_groupe=bonus, tresor=tresor)
	if commission and commission.get("narration"):
		combat_doc["chasse_narration"] = commission["narration"]
	resolve_first_turns(combat_doc)
	if combat_doc["status"] != "active":
		finalize_combat(combat_doc)
	save_doc(combat_doc)
	return combat_doc["_id"]


def _declencher_combat_arrivee(character: dict, lieu_doc: dict,
							   point_apparition: dict) -> str | None:
	"""Combat d'ARRIVÉE (`utils/combat_arrivee.py`) : le gardien du lieu et ses comparses,
	sur la carte du lieu, le groupe à la case d'arrivée. None si le lieu n'en porte pas, si le
	gardien est mort depuis moins de son délai de réapparition (lieu vide), ou si le bestiaire
	ne le connaît pas. ⚠️ Appelé APRÈS `_effets_arrivee` : le personnage est déjà sauvé dans le
	lieu, c'est là qu'il se retrouve à l'issue du combat. Combat actif repris, jamais doublé."""
	regle = combat_arrivee.spec(lieu_doc)
	if not regle:
		return None
	etat = get_doc(combat_arrivee.etat_id(lieu_doc["_id"]))
	if combat_arrivee.abattu_recemment(etat, regle, quetes.now_epoch()):
		return None
	for c in (find_docs({"type": "combat", "user_id": character["user_id"]}) or []):
		if c.get("character_id") == character["_id"] and c.get("status") == "active":
			return c["_id"]
	cible = get_doc(regle["espece"])
	if not cible:
		return None
	accompagnants = [d for d in (get_doc(e) for e in regle["accompagnants"]) if d]
	compagnons = recrutement.groupe_effectif(character, get_doc)
	monstres = instantiate_rencontre(
		cible, accompagnants, find_docs({"type": "profil"}) or [],
		combat_arrivee.nb_accompagnants(regle, len(compagnons)) if accompagnants else 0,
		profil_weights=regle["profil_weights"])
	if not monstres:
		return None
	combat_doc = create_combat_doc(
		character, monstres, list(lieu_doc.get("tags") or []), lieu_doc.get("image", ""),
		battle_map=lieu_doc, compagnons=compagnons,
		montures=montures.montures_effectives(character, get_doc),
		proteges=escorte.proteges_effectifs(character, get_doc),
		point_apparition=point_apparition)
	combat_doc[combat_arrivee.CHAMP] = combat_arrivee.marque(lieu_doc["_id"], regle)
	resolve_first_turns(combat_doc)
	if combat_doc["status"] != "active":
		finalize_combat(combat_doc)
	save_doc(combat_doc)
	return combat_doc["_id"]


def _effets_arrivee(character: dict, destination: str, destination_pos: dict,
					lieu_doc: dict) -> dict:
	"""Arrivée RÉELLE dans un autre lieu, et tout ce qu'elle entraîne : quêtes de visite,
	focalisation atteinte, XP de découverte, sol vidé, événement de zone, intro, courses,
	escortes, taverne, tour de monde — puis le save et les docs du groupe. Partagée par la
	branche « lien » de `move_character` et le DÉBARQUEMENT d'une traversée
	(`routers/traversee.py`) : arriver au port par la mer, c'est arriver comme par la porte.
	Renvoie le payload `{"moved": 1, …}` de la branche lien."""
	character["lieu"] = destination
	character["position"] = destination_pos
	# Puits d'Uppsala passé pendant le blót, les mains pleines (livre des Archives) : AVANT `lieux_visites`.
	traces_vecues.noter_puits(character, destination,
		lambda conds: acces.clauses_remplies(character, conds, get_doc), quetes.now_epoch())
	# Progression des quêtes « aller en X » (persistée avec le déplacement).
	quetes.maj_progress_visite(character, destination)
	# Focalisation : arrivée au lieu guidé → effacée + toast côté client.
	focus_atteint = focalisation.effacer_si_lieu_atteint(character, destination)
	# Activité du moment (⋮ d'« Attendre un tour ») : propre au lieu quitté.
	activites.effacer(character)
	xp_gain = 0
	niveau_up = False
	niveau_new = compute_character_level(character.get("xp_total", 0))
	lieux_visites = character.get("lieux_visites", [])
	# Propriété de joueur : découvrir le bien d'AUTRUI rapporte l'XP d'un lieu
	# (une fois, comme tout lieu) ; le sien, jamais — chaque achat en crée un.
	if destination not in lieux_visites and not (
			proprietes.est_propriete(lieu_doc)
			and lieu_doc.get("proprietaire") == character.get("_id")) and not (
			lieu_doc.get("type") == "implantation"          # la sienne : aucune XP de découverte
			and lieu_doc.get("fondateur") == character.get("_id")):
		lieux_visites.append(destination)
		character["lieux_visites"] = lieux_visites
		xp_gain = lieu_doc.get("xp_decouverte", character_stats.XP_DECOUVERTE_LIEU)
		# XP + montée de niveau : règle partagée avec les combats.
		info = grant_xp(character, xp_gain)
		niveau_up = info["niveau_up"]
		niveau_new = info["niveau_apres"]
	# Changement de lieu : le sol (objets posés) est transitoire et perdu, et le
	# marchand choisi dans une propriété ne suit pas (champ transitoire).
	character["objets_au_sol"] = []
	character.pop("atelier_courant", None)
	# Événement de zone résolu AVANT le save pour persister la ressource récoltable.
	zone_event, lieu_peuple = _evenement_de_zone(character, lieu_doc, destination_pos)
	_set_ressource_recoltable(character, zone_event, lieu_peuple,
		favori=focalisation.favori_recolte(character))
	# Intro : une arrivée par porte peut déposer directement en zone
	# sûre de la cité (le reload affichera la conclusion via sessionStorage).
	intro_terminee = intro.conclure_si_en_securite(character, lieu_doc)
	xp_partage = xp_gain
	if intro_terminee and intro_terminee.get("xp"):
		info = grant_xp(character, intro_terminee["xp"])
		niveau_up = niveau_up or info["niveau_up"]
		niveau_new = info["niveau_apres"]
		xp_partage += int(intro_terminee["xp"] or 0)
	# Courses de transport échues (expiration paresseuse : pas de tick de fond).
	transports_echoues = transport.traiter_expirations(
		character, quetes.now_epoch(), get_doc, save_doc)
	# ESCORTES (même motif : traitement paresseux à chaque point de
	# passage). C'est CETTE branche qui solde la dépose — la seule qui
	# change de lieu. Les docs `protege:*` et `relation` sont ANNEXES et
	# persistés par le chokepoint ; le personnage reste autoritatif.
	escorte_maj = escorte.traiter_deplacement(
		character, lieu_doc, destination_pos,
		get_doc, save_doc, find_docs)
	# Taverne : sortir de l'auberge, c'est se lever de table — ses messages
	# partent avec lui et la table s'efface si elle se vide. ⚠️ Coût NUL sans le
	# marqueur `taverne_table` : la quasi-totalité des déplacements sort aussitôt.
	auberge.traiter_deplacement(
		character, get_doc, save_doc, delete_doc, find_docs)
	if escorte_maj["depose"]:
		# ⚠️ L'XP de la dépose est créditée au principal par
		# `appliquer_recompenses(compagnons=[])` ; elle est PARTAGÉE avec la
		# compagnie par `_apply_world_turn_groupe`, seul endroit du chemin
		# de déplacement qui charge ET sauve les docs compagnons.
		xp_partage += int(escorte_maj["depose"].get("xp") or 0)
		niveau_up = niveau_up or bool(escorte_maj["depose"].get("niveau_up"))
		niveau_new = compute_character_level(character.get("xp_total", 0))
	compagnons, montures_groupe, groupe_avant = _auras_du_groupe(character)
	_apply_world_turn_regen(character)
	marquer_joue(character)
	save_doc(character)
	# Docs du groupe : ANNEXES, donc persistés APRÈS le personnage (régén +
	# XP partagée de la compagnie, cf. _apply_world_turn_groupe).
	xp_compagnie = recrutement.xp_compagnie_payload(
		_apply_world_turn_groupe(character, xp_partage, compagnons,
								 montures_groupe, groupe_avant),
		xp_partage)
	return {"moved": 1, "transports_echoues": _echecs_payload(transports_echoues), "escorte": escorte_maj, "xp_gain": xp_gain, "niveau_up": niveau_up, "niveau": niveau_new, "xp_compagnie": xp_compagnie, "zone_event": _zone_event_payload(zone_event), "vitals": _vitals_payload(character), "bruit": _bruit_payload(character, lieu_doc), "ressource_recoltable": _recolte_payload(character), "effets_actifs": consommables.effets_actifs_payload(character), "caracts_detail": _caracts_payload(character), "focalisation_atteinte": {"lieu": destination, "nom": lieu_label(lieu_doc, destination)} if focus_atteint else None, "intro_terminee": intro_terminee}


def _guide_au_franchissement(character: dict, lieu_doc: dict, move: dict,
							 link: dict | None = None) -> tuple[dict | None, dict | None]:
	"""Connexion vers la carte d'un pays, ou portail, avec un guide. Cf. `guide_quitte`.
	⚠️ Garde au SERVEUR : tous les chemins vers `moveTo` passent ici (liste des lieux, PNJ)."""
	portail = guides.lien_portail(link)
	if not portail and not guides.mene_hors_de_sa_cite(lieu_doc):
		return None, None
	return guide_quitte(character, bool(move.get("guide_adieu")), get_doc, portail)


def guide_quitte(character: dict, adieu: bool, get_doc_fn, portail: bool = False) -> tuple[dict | None, dict | None]:
	"""(réponse d'avertissement, None) tant que le joueur n'a pas confirmé, sans rien changer ;
	(None, guide parti, à sauver par l'appelant) ensuite ; (None, None) sans guide. Partagé par
	la branche « lien » de `move_character` et le seuil de Notre-Dame (`routers/pnj.py`)."""
	guide = guides.guide_de(character, get_doc_fn)
	if not guide:
		return None, None
	if not adieu:
		vue = guides.avertissement(guide, guides.regles_de(get_doc_fn), character.get("lieu", ""),
								   get_doc_fn, portail)
		return {"moved": 0, "guide_avertissement": vue}, None
	ok, raison = guides.laisser_partir(character, guide)
	if not ok:
		raise HTTPException(status_code=409, detail=raison)
	return None, guide


def _pnjs_ici(character: dict, lieu_doc: dict) -> list:
	"""Ids des PNJ présents qui se tiennent sur la case du personnage — mêmes filtres que la
	ligne d'action de /play et que le dialogue (`pnj.entrees_pnj_actives`)."""
	return [e.get("character") for e in pnj_util.entrees_pnj_actives(
		character, lieu_doc, transport.entree_marchand,
		lambda conds: acces.clauses_remplies(character, conds, get_doc))]


# ⚠️ `def`, PAS `async def` : l'accès base est synchrone — en coroutine il gèlerait la boucle
# d'événements (donc TOUS les joueurs) le temps de la requête ; en `def`, FastAPI l'exécute
# dans son threadpool. Cf. telluris-db § Endpoints hors de la boucle.
@user_router.post("/move_character")
def move_character(
	response: Response, 
	current_user: Annotated[User, Depends(get_current_user)], 
	move: dict = Body(...)):
	
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
		
	if move :
		character_to_update = get_selected_character(current_user)
		if not character_to_update:
			raise HTTPException(status_code=406, detail="Incorrect info for character move")
			
		position = character_to_update["position"]
		lieu_courant = character_to_update["lieu"]

		# Surcharge : on ne peut pas se DÉPLACER si le poids porté dépasse la charge max
		# (cas typique : on a ramassé un objet trop lourd, inventaire vide → bloqué tant
		# qu'on ne s'est pas délesté). Le « wait » (move 0,0) reste autorisé pour pouvoir
		# ouvrir l'inventaire / régénérer.
		# En mer, le navire avance seul (`/api/traversee/avancer`) : aucun pas, aucun lien,
		# pas même l'attente — le joueur ne reprend la main qu'au débarquement.
		if traversee_util.en_mer(character_to_update):
			raise HTTPException(status_code=409, detail="Vous êtes en mer — le navire vous mène à bon port.")
		est_deplacement = ("link" in move) or bool(move.get("x")) or bool(move.get("y"))
		if est_deplacement and carried_weight(character_to_update) > charge_max_of(character_to_update):
			raise HTTPException(status_code=409, detail="Trop chargé pour vous déplacer — déposez un objet.")

		if "link" in move:
			# Non filtré : le filtre d'affichage de get_lieu_links n'est pas un verrou —
			# la garde 403 explicite ci-dessous l'est.
			links = get_lieu_links(current_user, filtrer_acces=False)
			target_id = move["link"]
			# 1. Trouver le bon lien par son _id
			link = next((l for l in links if l["_id"] == target_id), None)

			# 2. Le nœud où mène le lien : celui d'un autre lieu, ou — connexion INTERNE à la
			#    carte (escalier, trappe) — l'autre extrémité sur ce même lieu.
			if link:
				node, interne = noeud_destination(link, lieu_courant, position)
				if node:
					destination = node["lieu"]
					lieu_doc = get_doc(destination)
					if lieu_doc:
						# ⚠️ Interne : on ne franchit aucune barrière (on est déjà dans ce lieu — même
						# règle que get_lieu_links, qui ne filtre jamais le lieu courant) et on
						# n'ouvre aucune descente de donjon. Tout le reste est un déplacement RÉEL :
						# sol vidé, événement de zone, escortes, tour de monde.
						# PASSE-MURAILLE (réglage 🧱 du menu ⚙️, utils/passe_muraille.py) : un lien
						# vers une porte de rempart dépose sur la case de la cité au bout de la
						# paire. Les DEUX portes restent des barrières : chacune est éprouvée comme
						# la destination (garde ci-dessous), aucun accès n'est contourné. Paire
						# indécidable ⇒ déplacement ordinaire.
						if not interne and move.get("passe_muraille") and passe_muraille.est_porte(lieu_doc):
							saut = passe_muraille.traversee(destination, connexions_du_lieu, get_doc)
							sortie_doc = get_doc(saut[1]["lieu"]) if saut else None
							jumelle_doc = get_doc(saut[0]) if saut else None
							if saut and sortie_doc and jumelle_doc:
								for doc_porte in (lieu_doc, jumelle_doc):
									ok, raison = acces.acces_autorise(character_to_update, doc_porte, get_doc)
									if not ok:
										raise HTTPException(status_code=403, detail=raison)
								node, destination, lieu_doc = saut[1], saut[1]["lieu"], sortie_doc
								# Retour dans le lieu où l'on est (cité de part et d'autre du mur) :
								# aucune barrière à éprouver, comme une connexion interne.
								interne = destination == lieu_courant
						if not interne:
							ok, raison = acces.acces_autorise(character_to_update, lieu_doc, get_doc)
							if not ok:
								raise HTTPException(status_code=403, detail=raison)
							# Propriété de joueur : garde PROPRE, hors du kill-switch des
							# barrières de PNJ — une chambre louée reste inviolable même
							# quand `ACCES_GARDIEN_ACTIF` est coupé. Location périmée au passage.
							if proprietes.est_propriete(lieu_doc):
								if proprietes.traiter_expiration_location(lieu_doc):
									save_doc(lieu_doc)
								ok, raison = proprietes.acces_propriete(character_to_update, lieu_doc)
								if not ok:
									raise HTTPException(status_code=403, detail=raison)
							# Sous-lieu d'une implantation : fermé sans PNJ au poste (ou endommagé).
							ok, raison = colonisation.sous_lieu_ouvert(lieu_doc, get_doc)
							if not ok:
								raise HTTPException(status_code=403, detail=raison)
							# Implantation abandonnée : on n'entre pas dans une ruine.
							if colonisation.est_implantation(lieu_doc):
								ok, raison = colonisation.implantation_ouverte(lieu_doc, colonisation.regles(get_doc))
								if not ok:
									raise HTTPException(status_code=403, detail=raison)
						# Donjon à étages : la connexion ne DÉPLACE pas le personnage, elle ouvre
						# la descente — un combat dont il ne sort que par un passage vers la
						# surface. Son `lieu` reste celui d'où il est descendu.
						guide_parti = None
						if not interne:
							avertir, guide_parti = _guide_au_franchissement(character_to_update, lieu_doc, move, link)
							if avertir:
								return avertir
						donjon_etages = None if interne else donjon.donjon_a_etages_de(lieu_doc, find_docs)
						if donjon_etages:
							combat_id = _ouvrir_donjon_a_etages(
								character_to_update, donjon_etages, lieu_doc,
								{"x": node["pos"][0], "y": node["pos"][1]})
							if guide_parti:
								save_doc(guide_parti)
							return {"moved": 0, "combat_id": combat_id}
						destination_pos = {"x": node["pos"][0], "y": node["pos"][1] }
						# Implantation par sa sortie vers le pays : la première entrée ACTUELLE du modèle.
						if colonisation.est_implantation(lieu_doc):
							destination_pos = colonisation.arrivee_implantation(lieu_doc, link.get("_id"), destination_pos)
						print("move to ", destination, destination_pos)
						arrivee = _effets_arrivee(character_to_update, destination, destination_pos, lieu_doc)
						# Doc ANNEXE, sauvé après le personnage (déjà sorti de son groupe).
						if guide_parti:
							save_doc(guide_parti)
						# Gardien du lieu (`combat_arrivee`) : le combat s'ouvre à l'arrivée, le
						# client y part (`combat_id`) — l'événement de zone tiré est ignoré.
						if not interne:
							combat_id = _declencher_combat_arrivee(
								character_to_update, lieu_doc, destination_pos)
							if combat_id:
								arrivee["combat_id"] = combat_id
						return arrivee
				raise HTTPException(status_code=404, detail="Incorrect movement info")
		elif ("x" in move and "y" in move
			and isinstance(move["x"], int) and isinstance(move["y"], int)):
			ancienne_pos = {"x": position["x"], "y": position["y"]}
			movex = (move["x"] > 0) - (move["x"] < 0) # -1 0 1
			movey = (move["y"] > 0) - (move["y"] < 0) # -1 0 1
			position["x"] += movex
			position["y"] += movey
			lieu_doc = get_doc(lieu_courant)
			if (lieu_doc and
				position["x"]>=0 and position["y"]>=0
				and position["x"]<=lieu_doc["dimensions"]["x"] and position["y"]<=lieu_doc["dimensions"]["y"]):
				character_to_update["position"] = position
				# Déplacement effectif (≠ « wait » 0,0) : le sol transitoire est vidé.
				ground_cleared = (position["x"], position["y"]) != (ancienne_pos["x"], ancienne_pos["y"])
				if ground_cleared:
					character_to_update["objets_au_sol"] = []
				access = get_lieu_directions(current_user, lieu_doc, position)
				# Événement de zone résolu AVANT le save pour persister la ressource récoltable.
				zone_event, lieu_peuple = _evenement_de_zone(character_to_update, lieu_doc, position)
				_set_ressource_recoltable(character_to_update, zone_event, lieu_peuple,
					favori=focalisation.favori_recolte(character_to_update))
				# Intro : conclusion quand le pas atteint la zone de sécurité de la cité.
				intro_terminee = intro.conclure_si_en_securite(character_to_update, lieu_doc)
				intro_xp = {"gain": 0, "niveau_up": False, "niveau": None}
				xp_partage = 0
				if intro_terminee and intro_terminee.get("xp"):
					info = grant_xp(character_to_update, intro_terminee["xp"])
					intro_xp = {"gain": intro_terminee["xp"], "niveau_up": info["niveau_up"], "niveau": info["niveau_apres"]}
					xp_partage = int(intro_terminee["xp"] or 0)
				# Courses de transport échues (expiration paresseuse : pas de tick de fond).
				transports_echoues = transport.traiter_expirations(
					character_to_update, quetes.now_epoch(), get_doc, save_doc)
				# ESCORTES : c'est ici que se joue la RENCONTRE — le 3×3 du rendez-vous est
				# dans la grille du lieu courant, donc atteint par un pas, sans rechargement
				# de page (le toast part avec la réponse).
				escorte_maj = escorte.traiter_deplacement(
					character_to_update, lieu_doc, character_to_update["position"],
					get_doc, save_doc, find_docs)
				if escorte_maj["depose"]:
					xp_partage += int(escorte_maj["depose"].get("xp") or 0)
				compagnons, montures_groupe, groupe_avant = _auras_du_groupe(character_to_update)
				_apply_world_turn_regen(character_to_update)
				# VOL MAGIQUE (utils/vol.py) : le tour de monde a pu l'éteindre au-dessus de l'eau
				# ou d'une falaise — chute sur la case de sol la plus proche. APRÈS le tick, donc
				# un vol à 1 tour restant porte encore ce pas-ci et lâche son porteur à l'arrivée.
				chute = vol_util.chute_exploration(character_to_update, lieu_doc)
				if chute:
					access = get_lieu_directions(current_user, lieu_doc, character_to_update["position"])
				# PIÈGES du lieu (utils/pieges_exploration.py), sur la case d'arrivée définitive. Les
				# compagnons touchés ou crédités sont sauvés par `_apply_world_turn_groupe`, plus bas.
				pieges_pas = (pieges_exploration.au_pas(
					character_to_update, compagnons, vol_util.vol_actif(character_to_update),
					crediter_fn=_crediter_xp_membre) if ground_cleared or chute else None)
				# Archives akashiques : ce qu'il dit à ce pas (utils/archives.py).
				archives_dit = (archives.au_pas(character_to_update, lieu_doc, ancienne_pos, get_doc, find_docs)
								if ground_cleared else None)
				marquer_joue(character_to_update)
				# Hors de la boucle d'événements, une autre action du MÊME joueur peut avoir
				# écrit entre-temps : CouchDB refuse (`_rev`) — le dire, le client rebondit.
				if save_doc(character_to_update) is None:
					raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
				# Docs du groupe : ANNEXES, donc persistés APRÈS le personnage. Un pas ne
				# rapporte pas d'XP — seule une conclusion d'intro peut en partager ici.
				_apply_world_turn_groupe(character_to_update, xp_partage, compagnons, montures_groupe, groupe_avant)
				links = get_lieu_links(current_user)
				# Un pas ne recharge pas la page : la sanction de réputation (−1 chez le donneur ET
				# sa maison) doit repartir avec la réponse, sinon l'onglet 🤝 — rendu 100 % client —
				# resterait sur le payload injecté au chargement. Payload calculé seulement en cas
				# d'échec (il relit les docs relation) ; la branche « lien », elle, recharge /play.
				# Une dépose d'escorte fait aussi monter la relation du donneur : même arbitrage,
				# le payload n'est calculé que s'il a quelque chose à dire (il relit tous les
				# docs relation + un doc lieu complet par lieu connu).
				relations_lieux = (relations_lieux_payload(character_to_update)
								   if (transports_echoues or escorte_maj["depose"] or escorte_maj["secours_echoues"]) else None)
				return {"transports_echoues": _echecs_payload(transports_echoues), "escorte": escorte_maj, "relations_lieux": relations_lieux, "position": character_to_update["position"], "links": links, "lieux_marques": indicateurs.marques_lieux(character_to_update), "access": access, "volant": vol_util.vol_actif(character_to_update), "chute": chute, "pieges": pieges_exploration.vue_client(character_to_update, compagnons), "pieges_pas": pieges_pas, "fiche": fiche_util.fiche_resync(character_to_update, get_doc, find_docs) if pieges_pas and pieges_pas["reperes"] else None, "zone_event": _zone_event_payload(zone_event), "activites": activites.activites_du_lieu(lieu_peuple, get_doc, character_to_update["position"]), "vitals": _vitals_payload(character_to_update), "bruit": _bruit_payload(character_to_update, lieu_doc), "ground_cleared": ground_cleared, "ressource_recoltable": _recolte_payload(character_to_update), "effets_actifs": consommables.effets_actifs_payload(character_to_update), "caracts_detail": _caracts_payload(character_to_update), "affinites_detail": recrutement.affinites_detail_payload(character_to_update, get_doc), "guidage": focalisation.guidage(character_to_update, lieu_doc, find_docs, get_doc), "intro_terminee": intro_terminee, "intro_xp": intro_xp, "colonie_offre": colonisation.offre_fonder(character_to_update, lieu_doc, character_to_update["position"], get_doc, find_docs, connexions_du_lieu), "proprietes_offre": proprietes.offre_ici(lieu_doc, character_to_update["position"], auberge.lieu_est_taverne(lieu_doc), proprietes.catalogue(get_doc), get_doc), "pnjs_ici": _pnjs_ici(character_to_update, lieu_doc), "archives": archives.payload(character_to_update, lieu_doc, get_doc, find_docs), "archives_dit": archives_dit, "traces": traces_util.traces_ici(character_to_update, lieu_doc, get_doc, find_docs, expedition.membres(character_to_update, get_doc), lieu_est_ville_image(lieu_doc))}
	raise HTTPException(status_code=404, detail="Incorrect movement info")


@user_router.post("/piege/desamorcer")
def desamorcer_piege(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...)):
	"""Désamorce un piège REPÉRÉ au contact, hors combat (`utils/pieges_exploration.py`) : le
	meilleur désamorceur du groupe qui n'a pas encore échoué dessus tente un jet.
	Body {"piege_id"}. Réponse : {desamorcage, pieges, fiche}."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")
	compagnons = recrutement.groupe_effectif(character, get_doc)
	res, erreur = pieges_exploration.desamorcer(
		character, compagnons, str((body or {}).get("piege_id") or ""), get_doc,
		crediter_fn=_crediter_xp_membre)
	if erreur:
		raise HTTPException(status_code=409, detail=erreur)
	membre = res.pop("membre")
	# Le personnage porte l'état du piège : autoritatif d'abord, le compagnon (XP, outil) ensuite.
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	if membre is not character:
		save_doc(membre)
	return {"desamorcage": res, "pieges": pieges_exploration.vue_client(character, compagnons),
			"fiche": fiche_util.fiche_resync(membre, get_doc, find_docs),
			# Outil du PRINCIPAL brisé : son sac a changé (celui d'un compagnon se relit à l'ouverture).
			"inventaire_maj": _inventory_payload(character)
				if res["outil_brise"] and membre is character else None}


@user_router.post("/focaliser")
def focaliser(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...)):
	"""Pose / retire (toggle) la focalisation du personnage.

	Body {"type": "lieu"|"quete", "cible": id}. Une seule focalisation à la fois
	(poser remplace l'existante). Réponse : {focalisation, guidage} pour resync client.
	"""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")

	type_ = body.get("type")
	cible = body.get("cible")
	if type_ not in ("lieu", "quete") or not cible:
		raise HTTPException(status_code=422, detail="Focalisation invalide (type lieu|quete + cible requis)")
	if type_ == "lieu":
		doc = get_doc(cible)
		if not doc or doc.get("type") != "lieu":
			raise HTTPException(status_code=404, detail="Lieu introuvable")
		if cible == character.get("lieu"):
			raise HTTPException(status_code=422, detail="Vous êtes déjà sur place")
	else:
		q = quetes.quete_active(character, cible)
		if not q:
			raise HTTPException(status_code=404, detail="Quête introuvable dans vos quêtes actives")
		if not focalisation.quete_focalisable(q):
			raise HTTPException(status_code=422, detail="Cette quête ne peut pas être focalisée.")

	focalisation.poser_focalisation(character, type_, cible)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit d'écriture, réessayez")

	lieu_doc = get_doc(character.get("lieu")) or {}
	return {
		"focalisation": focalisation.payload_client(character, get_doc),
		"guidage": focalisation.guidage(character, lieu_doc, find_docs, get_doc),
	}


@user_router.post("/activite")
def choisir_activite(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...)):
	"""Pose (`{"cle": "bois"}`) ou retire (`{"cle": null}`) l'activité du moment dans le lieu
	courant (`utils/activites.py`) — refusée si la case ne la rend pas possible. Distincte de
	la focalisation. Réponse : {activite, activites} pour resync du menu ⋮."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")
	cle = (body or {}).get("cle") or None
	lieu_doc = get_doc(character.get("lieu")) or {}
	offertes = activites.activites_du_lieu(peupler_lieu(lieu_doc, get_doc), get_doc, character.get("position"))
	if cle is not None and cle not in {a["cle"] for a in offertes}:
		raise HTTPException(status_code=422, detail="Rien de tel à faire ici.")
	activites.poser(character, cle)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return {"activite": activites.payload(character), "activites": offertes}


_VALID_STATS = {"V", "F", "R", "Ag", "Vol", "Int", "Cha", "Ch"}

_VALID_SLOTS = {
    "main_droite", "main_gauche", "torse", "tete", "epaules", "jambes",
    "pieds", "mains", "anneau_1", "anneau_2", "cou", "ceinture",
} | set(montures.SLOTS_MONTURE)   # harnachement : admis selon le porteur (`montures.slot_admis`)


def _derived_from_character(character: dict, equipment: EquipmentBonus) -> DerivedStats:
    # Buffs de consommables inclus : les dérivées (pv_max, dégâts…) en profitent partout
    # (vitals, régén, equip/unequip). Volontairement PAS bufées : charge_max_of (un buff
    # F expiré ne doit pas bloquer le déplacement en surcharge), les plafonds/coûts d'XP
    # (spend_xp) et restriction_satisfaite à l'équipement (anti-exploit).
    stats = consommables.caracts_avec_buffs(character)
    base = BaseStats(
        v=stats.get("V", 0), f=stats.get("F", 0),
        r=stats.get("R", 0), ag=stats.get("Ag", 0),
        vol=stats.get("Vol", 0), int_=stats.get("Int", 0),
        cha=stats.get("Cha", 0), ch=stats.get("Ch", 0),
    )
    voc_niveau = character.get("vocations_niveaux", {}).get(character.get("voc", ""), 0)
    return compute_derived_stats(base, niveau=voc_niveau, equipment=equipment)


def _apply_world_turn_regen(character: dict) -> None:
    """Régén à chaque tour de jeu hors combat : ceil(R/20) PV et ceil(Vol/20) PM (+ les
    bonus regen_pv/regen_pm des effets actifs), plafonnés aux max. Puis décrémente les
    effets actifs (ordre régén-puis-tick : duree N = N applications). Si un buff expire,
    les max ont pu redescendre → re-clamp."""
    eq = sync_equipment_bonus(character)
    derived = _derived_from_character(character, eq)
    regen_pv, regen_pm = consommables.regen_par_tour(character)
    avant_pv = character.get("currentPV", derived.pv_max)
    character["currentPV"] = min(derived.pv_max, avant_pv + regen_pv)
    character["currentPM"] = max(0, min(derived.pm_max, character.get("currentPM", derived.pm_max) + regen_pm))
    # POISON (régén nette négative) : hors combat il ronge mais ne tue jamais — plancher
    # 1 PV (sans relever qui serait déjà plus bas). En combat, il peut mettre à terre.
    if regen_pv < 0:
        character["currentPV"] = max(character["currentPV"], min(avant_pv, 1))
    if consommables.tick_effets(character):
        derived = _derived_from_character(character, eq)
        character["currentPV"] = min(character["currentPV"], derived.pv_max)
        character["currentPM"] = min(character["currentPM"], derived.pm_max)


def _auras_du_groupe(character: dict) -> tuple[list, list, dict]:
    """AURAS hors combat (passives à zone) : tout le groupe profite de celles de chacun.
    Pose `auras_recues` sur le principal, ses compagnons ET ses montures — AVANT la régén
    du tour, qui les lit — et rend `(compagnons, montures, avant)` chargés, à repasser à
    `_apply_world_turn_groupe` : les recharger là-bas donnerait un SECOND dict du même doc
    (cf. sa docstring), et l'aura posée ici serait perdue. Rien n'est sauvé ici."""
    compagnons = recrutement.groupe_effectif(character, get_doc)
    montures_groupe = montures.montures_effectives(character, get_doc)
    # Empreinte prise AVANT l'aura : `_apply_world_turn_groupe` ne sauve que ce qui a bougé.
    avant = _empreintes(compagnons + montures_groupe)
    competences_util.appliquer_auras_groupe([character, *compagnons], montures_groupe)
    return compagnons, montures_groupe, avant


def _empreintes(porteurs: list) -> dict:
    """`{_id: copie profonde}` des docs du groupe tels que CHARGÉS — le témoin contre lequel
    `_apply_world_turn_groupe` décide qui a changé pendant le tour."""
    return {p.get("_id"): copy.deepcopy(p) for p in porteurs if p}


def _apply_world_turn_groupe(character: dict, xp_partage: int = 0,
                             compagnons: list | None = None,
                             montures_groupe: list | None = None,
                             avant: dict | None = None) -> list:
    """Le tour monde vaut pour TOUT le groupe : chaque compagnon régénère PV/PM et
    décrémente ses effets actifs exactement comme le joueur — un doc `aventurier:*` est
    un miroir du character, `_apply_world_turn_regen` s'y applique tel quel. Les docs
    compagnons sont ANNEXES au personnage : sauvés ici, séparément.

    Les MONTURES régénèrent au même titre : leur doc est le même miroir, elles pansent
    donc leurs plaies en marchant comme le reste de l'expédition. Elles ne sont pas
    renvoyées — l'appelant ne se sert du retour que pour les compagnons.

    ⚠️ `xp_partage` (XP de découverte + d'intro de CE déplacement) est appliqué ICI et
    nulle part ailleurs : cette fonction est le SEUL endroit du chemin de déplacement qui
    charge ET sauve les docs compagnons. Les recharger en amont pour y écrire l'XP rendrait
    un SECOND dict du même document — deux `save_doc` sur le même `_rev`, une écriture
    perdue en silence. Le retour reste la liste des compagnons ACTIFS : c'est
    `xp_compagnie_payload` qui y isole la compagnie, avec le même prédicat que
    `partager_xp`."""
    if compagnons is None:
        compagnons = recrutement.groupe_effectif(character, get_doc)
    if montures_groupe is None:
        montures_groupe = montures.montures_effectives(character, get_doc)
    # ⚠️ Une écriture coûte ~40 lectures (relevé du journal : ~166 ms contre ~4) : on ne
    # sauve QUE les docs que le tour a changés (aura, régén, effet, XP), en UN envoi groupé.
    # Un groupe en pleine forme n'écrit rien. Porteur sans témoin ⇒ sauvé (repli sûr).
    if avant is None:
        avant = _empreintes(compagnons + montures_groupe)
    recrutement.partager_xp(character, xp_partage, compagnons=compagnons)
    modifies = []
    for porteur in compagnons + montures_groupe:
        _apply_world_turn_regen(porteur)
        if porteur != avant.get(porteur.get("_id")):
            modifies.append(porteur)
    save_docs(modifies)
    return compagnons


def _caracts_payload(character: dict) -> dict:
    """Détail par caract (base/total/delta/sources nommées) pour la grille « Profil modifié »
    de la fiche : l'équipement doit être resynchronisé avant tout repli de buffs."""
    sync_equipment_bonus(character)
    return consommables.caracts_detail(character)


def _vitals_payload(character: dict) -> dict:
    """PV/PM courants + max, pour rafraîchir les jauges côté client sans recharger."""
    eq = sync_equipment_bonus(character)
    derived = _derived_from_character(character, eq)
    return {
        "currentPV": character.get("currentPV", derived.pv_max),
        "pv_max": derived.pv_max,
        "currentPM": character.get("currentPM", derived.pm_max),
        "pm_max": derived.pm_max,
    }


def _acteur(current_user, body: dict) -> tuple[dict, dict]:
	"""Résout le PORTEUR d'une action de fiche : le personnage sélectionné, ou l'un de ses
	compagnons — ou l'une de ses montures — si le corps porte un `compagnon_id`. Renvoie
	`(porteur, principal)` — les deux sont le MÊME dict hors mode compagnon (un seul
	`save_doc` suffit alors).

	Un doc `aventurier:*` comme un doc `monture:*` est un miroir du character (mêmes champs),
	donc tous les helpers de ce module s'y appliquent tels quels — c'est déjà ce que fait
	`_apply_world_turn_groupe` et, en combat, `_actor_character_id`. Ni l'un ni l'autre n'a
	de `user_id` : l'unique preuve d'appartenance est `porteurs_effectifs` (statut + lien
	vers CE personnage — « embauche »/`embauche_par`, « acquise »/`acquise_par`)."""
	principal = get_selected_character(current_user)
	if not principal:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	compagnon_id = (body or {}).get("compagnon_id")
	if not compagnon_id:
		return principal, principal

	av = next(
		(a for a in recrutement.porteurs_effectifs(principal, get_doc) if a.get("_id") == compagnon_id),
		None,
	)
	if av is None:
		raise HTTPException(status_code=403, detail="Ce porteur ne fait pas partie de votre groupe")
	return av, principal


def _refuser_clone(porteur: dict) -> None:
	"""Compagnon-JOUEUR : progression et équipement porté sont ceux de l'ORIGINAL, relus à
	chaque lecture (`mercenaires.synchroniser`). Rien de ce qui s'y écrit (équiper, ôter,
	dépenser des points, apprendre) ne se propage : on le refuse plutôt que de le perdre en
	silence. Son sac, lui, se manipule librement."""
	if mercenaires.est_clone(porteur):
		raise HTTPException(status_code=403,
							detail="Son équipement et sa progression appartiennent à son joueur.")


def _cible_alliee(principal: dict, lanceur: dict, body: dict) -> dict:
	"""Résout la CIBLE d'un effet bénéfique hors combat (`cible: "allie"`) : le personnage
	principal, un compagnon ou une monture du groupe, désigné par `cible_id`.

	⚠️ Le LANCEUR est testé EN PREMIER. `porteurs_effectifs` relit les docs en base : si la
	cible est le lanceur lui-même, en passer par là rendrait un SECOND dict du même document
	— deux `save_doc` concurrents sur un `_rev` identique, donc une écriture perdue en
	silence. Renvoyer le dict déjà en main garantit qu'on ne manipule qu'un seul objet.

	Miroir de `_acteur` pour la preuve d'appartenance : un doc `aventurier:*`/`monture:*`
	n'a pas de `user_id`, seul `porteurs_effectifs` atteste du lien avec CE personnage.
	"""
	cible_id = (body or {}).get("cible_id")
	if not cible_id:
		raise HTTPException(status_code=422, detail="Cet effet demande une cible")
	cible = _membre_du_groupe(principal, lanceur, cible_id)
	if cible is None:
		raise HTTPException(status_code=403, detail="Cette cible ne fait pas partie de votre groupe")
	return cible


def _membre_du_groupe(principal: dict, acteur: dict, membre_id: str) -> dict | None:
	"""Le principal, l'acteur ou l'un des porteurs du groupe désigné par `membre_id`, ou
	None s'il n'en fait pas partie (cible d'un sort, destinataire d'un ramassage…).

	⚠️ L'acteur et le principal sont rendus tels qu'EN MAIN : `porteurs_effectifs` relit les
	docs en base, et un second dict du même doc ferait deux `save_doc` sur un `_rev`
	identique — une écriture perdue en silence."""
	if membre_id == acteur.get("_id"):
		return acteur
	if membre_id == principal.get("_id"):
		return principal
	return next(
		(a for a in recrutement.porteurs_effectifs(principal, get_doc) if a.get("_id") == membre_id),
		None,
	)


def _save_cast(lanceur: dict, cible: dict, principal: dict) -> None:
	"""Persiste un lancement hors combat : jusqu'à TROIS docs distincts (le lanceur qui
	paie les PM, la cible qui reçoit l'effet, le principal qui porte le groupe).

	Le LANCEUR est autoritatif (409 s'il ne passe pas) : c'est lui qui a payé. Un échec sur
	la cible est signalé mais non bloquant — même compromis best-effort que `_save_acteur`
	et que la séquence bi-doc du combat, faute d'écriture multi-documents atomique en
	CouchDB. Les doublons sont écartés par IDENTITÉ (`is`), pas par id : deux dicts du même
	doc ne doivent jamais arriver ici (cf. `_cible_alliee`)."""
	if save_doc(lanceur) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	deja = [lanceur]
	for autre in (cible, principal):
		if any(autre is d for d in deja):
			continue
		deja.append(autre)
		if save_doc(autre) is None:
			print(f"cast: échec de sauvegarde de {autre.get('_id')} (effet non persisté)")


def _save_acteur(porteur: dict, principal: dict) -> None:
	"""Sauve le porteur (autoritatif : 409 en cas de conflit) puis, si l'action a aussi muté
	le personnage principal (le sol lui appartient), son doc en best-effort — même séquence
	bi-doc que le recrutement et le combat."""
	if save_doc(porteur) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	if principal is not porteur:
		save_doc(principal)


@user_router.post("/spend_xp")
def spend_xp(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")

	stat_key  = body.get("stat")
	new_value = body.get("new_value")
	use_bonus = body.get("use_max_bonus", False)

	if stat_key not in _VALID_STATS or not isinstance(new_value, int):
		raise HTTPException(status_code=422, detail="Paramètres invalides")

	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)

	races = get_doc("rules:races")
	race  = next((r for r in races["value"] if r["id"] == character["race"]), None)
	if not race:
		raise HTTPException(status_code=404, detail="Race introuvable")

	stats_max_race     = race.get("stats_max", {})
	race_min           = race.get("stats", {}).get(stat_key, 0)
	nb_max_accessibles = race.get("nb_max_accessibles", 3)
	max_bonus          = race.get("max_bonus")
	max_bonus_used     = character.get("max_bonus_used")

	current_stats = character.get("caracteristiques_current", {})
	current_val   = current_stats.get(stat_key, 0)

	if new_value <= current_val:
		raise HTTPException(status_code=422, detail="La nouvelle valeur doit être supérieure à la valeur actuelle")

	# Calculer le plafond effectif (avant d'activer un éventuel bonus)
	effective_bonus_used = max_bonus_used
	if use_bonus:
		if max_bonus_used is not None:
			raise HTTPException(status_code=422, detail="Le bonus racial est déjà utilisé")
		if not max_bonus:
			raise HTTPException(status_code=422, detail="Cette race n'a pas de bonus de dépassement")
		effective_bonus_used = stat_key

	cap = compute_stat_cap(
		stat_key=stat_key,
		stats_max=stats_max_race,
		nb_max_accessibles=nb_max_accessibles,
		current_stats=current_stats,
		max_bonus=max_bonus,
		max_bonus_used=effective_bonus_used,
	)

	if new_value > cap:
		raise HTTPException(status_code=422, detail=f"Plafond de {cap} atteint pour {stat_key}")

	cost = compute_xp_cost(stat_key, current_val, new_value, race_min)
	attribute_points = character.get("attribute_points", 0)
	if attribute_points < cost:
		raise HTTPException(status_code=422, detail=f"Points insuffisants (besoin {cost}, disponible {attribute_points})")

	# Appliquer la montée de stat
	character["caracteristiques_current"][stat_key] = new_value
	character["attribute_points"] = attribute_points - cost
	if use_bonus:
		character["max_bonus_used"] = stat_key
	# Une carac qui monte peut remplir l'EXIGENCE d'une passive connue : agrégat recalé ici.
	competences_util.synchroniser_competences_bonus(character, get_doc)

	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	# Dérivées bufées + équipées (mêmes valeurs que la fiche : le client les recopie tel
	# quel dans #sh-drv-*). Les plafonds, eux, restent calculés sur les caracts BRUTES.
	derived = _derived_from_character(character, sync_equipment_bonus(character))
	stats_cur = character["caracteristiques_current"]

	new_caps = {
		code: compute_stat_cap(
			stat_key=code,
			stats_max=stats_max_race,
			nb_max_accessibles=nb_max_accessibles,
			current_stats=stats_cur,
			max_bonus=max_bonus,
			max_bonus_used=character.get("max_bonus_used"),
		)
		for code in _VALID_STATS
	}

	return {
		"stat":          stat_key,
		"new_value":     new_value,
		"attribute_points": character["attribute_points"],
		"stat_caps":     new_caps,
		# Le bonus racial vient peut-être d'être consommé : sans ce retour, le client
		# continuerait à offrir le geste sur les AUTRES caracts jusqu'au prochain /play.
		"max_bonus_used": character.get("max_bonus_used"),
		"derived_stats": fiche_util.derivees_affichees(character, derived.model_dump()),
		"caracts_detail": consommables.caracts_detail(character),
		# Exigences de caractéristique : une compétence connue se réactive, une apprenable
		# s'ouvre (`exigence_ok`) — sans ces listes, l'onglet ⚡ resterait figé.
		"competences": competences_util.liste_competences_payload(character, get_doc, "exploration"),
		"competences_apprenables": competences_util.competences_apprenables(
			character, find_docs, get_doc("rules:vocations")),
		"vitals": _vitals_payload(character),
	}


@user_router.post("/equip")
def equip_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	item_id = body.get("item_id")
	slot    = body.get("slot")

	if not item_id or slot not in _VALID_SLOTS:
		raise HTTPException(status_code=422, detail="Paramètres invalides")

	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)
	if not montures.slot_admis(character, slot):
		raise HTTPException(status_code=422, detail=(
			"Seul le harnachement va sur une monture." if montures.est_monture(character)
			else "Ce harnachement se pose sur une monture."))

	inventaire = character.get("inventaire", [])
	# Référence correspondant à l'item (chaîne legacy ou objet {item, poids}). L'`index` vise
	# L'EXEMPLAIRE : deux épées identiques ne se valent plus dès que l'une porte un nom (ou un
	# poids) à elle. Absent ou désaligné ⇒ premier exemplaire de l'item, comme avant.
	idx = body.get("index")
	if (isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(inventaire)
			and item_ref_id(inventaire[idx]) == item_id):
		ref = inventaire[idx]
	else:
		ref = next((r for r in inventaire if item_ref_id(r) == item_id), None)
	if ref is None:
		raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")

	item = get_doc(item_id)
	if not item:
		raise HTTPException(status_code=404, detail="Objet introuvable")

	if slot not in item.get("slots", []):
		raise HTTPException(status_code=422, detail=f"Slot '{slot}' incompatible avec cet objet")

	# Prérequis de caractéristiques (armes) : blocage dur à l'équipement (sémantique ET).
	ok, manque = restriction_satisfaite(
		item.get("restriction"), character.get("caracteristiques_current", {})
	)
	if not ok:
		besoin = ", ".join(f"{c} {m}" for c, m in manque.items())
		raise HTTPException(
			status_code=422,
			detail=f"Caractéristiques insuffisantes pour équiper {item.get('nom', 'cet objet')} ({besoin}).",
		)

	slots = character.get("slots", {})

	# Arme à deux mains dans l'AUTRE main : rien n'est stocké dans le slot bloqué (pas de
	# double comptage du poids/des bonus), donc c'est ici, à la lecture, qu'on le refuse.
	bloquant = main_occupee_par_deux_mains(slots, lambda r: get_doc(item_ref_id(r)), slot)
	if bloquant:
		raise HTTPException(
			status_code=422,
			detail=f"Main occupée par {bloquant.get('nom', 'une arme à deux mains')} — déséquipez-la d'abord.",
		)

	displaced = slots.get(slot)
	if displaced:
		inventaire.append(displaced)

	# Une arme à deux mains libère l'AUTRE main en s'équipant : son éventuel occupant
	# repart au sac, comme le displaced du slot cible ci-dessus.
	autre = liberer_pour_deux_mains(slots, item, slot)
	if autre and slots.get(autre):
		inventaire.append(slots[autre])
		slots[autre] = None

	slots[slot] = ref          # garde la référence (poids d'instance préservé)
	inventaire.remove(ref)
	character["slots"]      = slots
	character["inventaire"] = inventaire
	_garde_harnachement(character)

	eq_bonus = sync_equipment_bonus(character)
	# Une passive accordée par un objet porté (utils/pouvoirs_objets) entre ou sort de l'agrégat.
	competences_util.synchroniser_competences_bonus(character, get_doc)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	derived = _derived_from_character(character, eq_bonus)
	return _reponse_equipement(character, slots, inventaire, derived)


def _garde_harnachement(porteur: dict) -> None:
	"""Une monture dont on change le harnachement doit rester sous sa capacité : remplacer
	un bât par une selle, ou l'ôter, réduit ce qu'elle peut porter sans rien changer à ce
	qu'elle porte. 409 AVANT le save — le doc muté en mémoire est abandonné."""
	if montures.est_monture(porteur) and not montures.harnachement_tient(porteur, get_doc):
		raise HTTPException(status_code=409, detail=(
			f"{porteur.get('nom', 'La monture')} porte trop pour cela — allégez son sac d'abord."))


def _reponse_equipement(character: dict, slots: dict, inventaire: list, derived) -> dict:
	"""Réponse partagée d'equip/unequip. `charge`/`charge_max` : le harnachement d'une
	monture déplace sa capacité, que le panneau 👥 recopie pour griser ses flèches."""
	return {
		"slots":           {s: resolve_item_ref(v) if v else None for s, v in slots.items()},
		"inventaire":      [d for r in inventaire if (d := resolve_item_ref(r))],
		"equipment_bonus": character["equipment_bonus"],
		"derived_stats":   fiche_util.derivees_affichees(character, derived.model_dump()),
		"caracts_detail":  consommables.caracts_detail(character),
		"charge":          round(carried_weight(character), 2),
		"charge_max":      montures.charge_max_porteur(character),
		# Fiche (⚡, barre de combat) : un objet porté peut accorder un pouvoir (🏆).
		"fiche":           _fiche_payload(character),
	}


@user_router.post("/unequip")
def unequip_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	slot = body.get("slot")

	if slot not in _VALID_SLOTS:
		raise HTTPException(status_code=422, detail="Slot invalide")

	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)
	# Son équipement est à lui : l'ôter puis le transférer revendrait une arme fournie par le jeu.
	if montures.est_guide(character):
		raise HTTPException(status_code=403, detail="Un guide garde son équipement.")

	slots   = character.get("slots", {})
	ref = slots.get(slot)
	if not ref:
		raise HTTPException(status_code=422, detail="Slot déjà vide")

	inventaire = character.get("inventaire", [])
	inventaire.append(ref)     # remet la référence (poids d'instance préservé)
	slots[slot] = None
	character["slots"]      = slots
	character["inventaire"] = inventaire
	_garde_harnachement(character)

	eq_bonus = sync_equipment_bonus(character)
	# Une passive accordée par un objet porté (utils/pouvoirs_objets) entre ou sort de l'agrégat.
	competences_util.synchroniser_competences_bonus(character, get_doc)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	derived = _derived_from_character(character, eq_bonus)
	return _reponse_equipement(character, slots, inventaire, derived)


def _inventory_payload(character: dict, sol_doc: dict | None = None) -> dict:
	"""Réponse partagée par drop/pickup : inventaire, sol et slots résolus en docs
	(poids d'instance inclus), plus la charge courante et la charge max.

	Le SOL n'appartient pas au porteur mais au lieu où se tient le personnage principal :
	un compagnon n'a ni `lieu` ni `position`. Quand le porteur est un compagnon, on passe
	donc le doc du principal en `sol_doc` — sac du compagnon, sol du joueur.

	⚠️ `charge_max` passe par `montures.charge_max_porteur` : le porteur peut être une
	monture, dont la capacité est démultipliée. `charge_max_of` seul sous-évaluerait son
	sac d'un facteur 3 à 5, et le client recopie cette valeur pour griser ses flèches."""
	slots = character.get("slots", {})
	sol   = sol_doc if sol_doc is not None else character
	payload = {
		"slots":         {s: resolve_item_ref(v) if v else None for s, v in slots.items()},
		"inventaire":    [d for r in character.get("inventaire", []) if (d := resolve_item_ref(r))],
		"objets_au_sol": [d for r in sol.get("objets_au_sol", []) if (d := resolve_item_ref(r))],
		"charge":        round(carried_weight(character), 2),
		"charge_max":    montures.charge_max_porteur(character),
		# CHARGE → CANALISATION recalculée au même endroit que la charge physique : tout ce
		# qui bouge l'inventaire passe par ce payload (ramasser, déposer, équiper, acheter,
		# consommer, recevoir un don, écrire un livre). Sans cette ligne, le palier de
		# canalisation resterait figé sur le dernier chargement de /play — le symptôme le
		# plus difficile à relier à sa cause (CLAUDE.md §10).
		# ⚠️ La capacité MAGIQUE reste `charge_max_of`, brute : `charge_max_porteur` ci-dessus
		# est la capacité PHYSIQUE, démultipliée sur une monture. Une monture porte plus,
		# elle ne canalise pas mieux — et elle ne lance pas de sorts.
		"charge_magie":  charge_magie.bloc_charge(
			charge_magie.charge_magique_portee(character, resolve_item_ref),
			charge_max_of(character),
			consommables.canalisation_bonus(character),
		),
	}
	# Outils PARTAGÉS par l'expédition (hache, lame) : lus depuis le PRINCIPAL — le sol est
	# le sien, le groupe aussi. Un appel sans `sol_doc` dont le porteur n'est pas un
	# personnage (compagnon, monture) n'a pas de groupe à lire : la clé est omise et le
	# client garde sa dernière valeur.
	if str(sol.get("_id", "")).startswith("character:"):
		payload["outils_groupe"] = expedition.outils_partages(sol, get_doc)
	return payload


def _fiche_payload(character: dict) -> dict | None:
	"""Bloc `fiche` d'une réponse d'action (utils/fiche.fiche_resync) : ce qu'un objet, de
	l'XP ou des points changent sur la fiche — « 📖 Apprendre » d'abord (grimoire acquis ou
	cédé). ⚠️ None pour une MONTURE : elle porte, elle n'a ni fiche ni sorts."""
	if str(character.get("_id", "")).startswith("monture:"):
		return None
	return fiche_util.fiche_resync(character, get_doc, find_docs)


def _take_ref(refs: list, idx, item_id):
	"""Retire et renvoie la référence d'item ciblée. On adresse par index (deux
	exemplaires d'un même item peuvent avoir des poids d'instance distincts), vérifié
	via `item_id` ; repli sur le premier exemplaire de l'item si l'index est désaligné.
	None si introuvable."""
	if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(refs) \
			and (item_id is None or item_ref_id(refs[idx]) == item_id):
		return refs.pop(idx)
	if item_id is not None:
		pos = next((i for i, r in enumerate(refs) if item_ref_id(r) == item_id), None)
		if pos is not None:
			return refs.pop(pos)
	return None


@user_router.post("/pickup_item")
def pickup_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Reprend un objet posé au sol. Si la charge max est alors dépassée, des objets
	ALÉATOIRES de l'inventaire (hors l'exemplaire repris) tombent au sol jusqu'à repasser
	sous la limite. Si l'objet repris seul (ou l'équipement) suffit à dépasser, on reste
	surchargé (déplacement bloqué tant qu'on ne se déleste pas).

	Un compagnon ramasse DANS LE SOL DU JOUEUR : le tas par terre est celui du lieu où se
	tient le principal, le sac (et la charge max qui borne le ramassage) sont ceux du porteur —
	mêmes règles que le principal."""
	character, principal = _acteur(current_user, body)

	au_sol = principal.get("objets_au_sol", [])
	picked = _take_ref(au_sol, body.get("index"), body.get("item_id"))
	if picked is None:
		raise HTTPException(status_code=422, detail="Objet absent du sol")

	inventaire = character.get("inventaire", [])
	inventaire.append(picked)
	character["inventaire"]     = inventaire
	principal["objets_au_sol"]  = au_sol

	# Auto-délestage : on protège exactement l'exemplaire ramassé (par identité), le
	# reste est candidat au largage aléatoire tant que le poids porté dépasse la limite.
	cmax = charge_max_of(character)
	auto_dropped = []
	while carried_weight(character) > cmax:
		candidats_idx = [i for i, r in enumerate(inventaire) if r is not picked]
		if not candidats_idx:
			break
		victime = inventaire.pop(random.choice(candidats_idx))
		au_sol.append(victime)
		doc = resolve_item_ref(victime)
		auto_dropped.append(doc.get("nom") if doc else item_ref_id(victime))
	character["inventaire"]     = inventaire
	principal["objets_au_sol"]  = au_sol

	_save_acteur(character, principal)
	payload = _inventory_payload(character, principal)
	payload["auto_dropped"] = auto_dropped
	payload["fiche"] = _fiche_payload(character)
	return payload


@user_router.post("/renommer_objet")
def renommer_objet(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Donne un nom propre à UN exemplaire équipable ou contenant — au sac (`index`) ou porté (`slot`).
	Le nom vit sur la référence (`nom_perso`), jamais sur le doc item : cf.
	`characters.renommer_ref`. `nom` vide ⇒ l'objet reprend son nom d'origine.

	Porteur via `_acteur` : un compagnon renomme SON équipement (CLAUDE.md §1). Le sol n'est
	pas proposé — un objet posé n'appartient à personne."""
	character, principal = _acteur(current_user, body)
	item_id = body.get("item_id")

	slot = body.get("slot")
	if slot is not None:
		if slot not in _VALID_SLOTS:
			raise HTTPException(status_code=422, detail="Slot invalide")
		slots = character.get("slots") or {}
		ref = slots.get(slot)
		if not ref or (item_id is not None and item_ref_id(ref) != item_id):
			raise HTTPException(status_code=422, detail="Aucun objet à cet emplacement")
		conteneur, cle = slots, slot
	else:
		inventaire = character.get("inventaire") or []
		idx = body.get("index")
		if not (isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(inventaire)
				and (item_id is None or item_ref_id(inventaire[idx]) == item_id)):
			raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")
		ref = inventaire[idx]
		conteneur, cle = inventaire, idx

	item = get_doc(item_ref_id(ref))
	if not item:
		raise HTTPException(status_code=404, detail="Objet introuvable")
	# Même critère que /equip : un objet équipable déclare ses emplacements. Un contenant se
	# renomme aussi : plusieurs coffres identiques seraient sinon indiscernables.
	if not item.get("slots") and not contenants.est_contenant(item):
		raise HTTPException(status_code=422, detail="Seuls un équipement ou un contenant se renomment")

	brut = body.get("nom") or ""
	nom = nettoyer_nom_objet(brut)
	if str(brut).strip() and not nom:
		raise HTTPException(status_code=422, detail="Ce nom ne contient aucun caractère autorisé")

	conteneur[cle] = renommer_ref(ref, nom, item_ref_weight(ref))
	# Seul le PORTEUR change (pas le sol du principal) : pas de `_save_acteur`, dont la
	# seconde écriture réécrirait pour rien le doc du principal en mode compagnon.
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return _inventory_payload(character, principal)


@user_router.post("/consommer")
def consommer_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Consomme un item du sac (potion, nourriture…) : applique la part instantanée
	(pv/pm, clampée aux max) et empile l'éventuel effet à durée (buffs/régén, décrémenté
	à chaque tour monde). Pas de garde de surcharge : consommer allège."""
	character, principal = _acteur(current_user, body)

	inventaire = character.get("inventaire", [])
	ref = _take_ref(inventaire, body.get("index"), body.get("item_id"))
	if ref is None:
		raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")
	item = resolve_item_ref(ref)
	if not item or not consommables.est_consommable(item):
		# Rien n'a été sauvegardé : la ref poppée reste en mémoire seulement.
		raise HTTPException(status_code=422, detail="Cet objet ne peut pas être consommé")
	character["inventaire"] = inventaire

	# Buff empilé AVANT le calcul des max : une potion mixte soigne dans le max bufffé.
	effet = consommables.empiler_effet(character, item)
	eq = sync_equipment_bonus(character)
	derived = _derived_from_character(character, eq)
	rendu = consommables.appliquer_instantane(character, item, derived.pv_max, derived.pm_max)

	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	payload = _inventory_payload(character, principal)
	payload["vitals"] = _vitals_payload(character)
	payload["effets_actifs"] = consommables.effets_actifs_payload(character)
	payload["caracts_detail"] = _caracts_payload(character)
	payload["consomme"] = {
		"nom": item.get("nom", "?"),
		"icon": item.get("icon", "🧪"),
		"pv_rendu": rendu["pv_rendu"],
		"pm_rendu": rendu["pm_rendu"],
		"effet": dict(effet) if effet else None,
	}
	return payload


def _partager_soin_exploration(lanceur: dict, cible: dict, effets: dict, pv_rendu: int) -> int:
	"""PARTAGE DE SOIN hors combat (cf. `combat._partager_soin`) : le LANCEUR recueille
	`partage_soin` % des PV réellement rendus à un AUTRE que lui, borné à son PV max.
	Mute le lanceur (persisté par `_save_cast`) ; rend les PV reçus."""
	pct = int(effets.get("partage_soin", 0) or 0)
	if pct <= 0 or cible is lanceur or pv_rendu <= 0:
		return 0
	pv_max = _derived_from_character(lanceur, sync_equipment_bonus(lanceur)).pv_max
	avant = int(lanceur.get("currentPV", 0) or 0)
	lanceur["currentPV"] = min(pv_max, avant + pv_rendu * pct // 100)
	return lanceur["currentPV"] - avant


@user_router.post("/lancer_sort")
def lancer_sort(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Lance un sort connu HORS combat : débite les PM du LANCEUR, applique la part
	instantanée (pv/pm clampés) et empile l'éventuel effet à durée (buffs/régén,
	décrémenté au tour monde) sur la CIBLE. Les composants engagés (`composants` = ids
	item) sont re-vérifiés : les consommés quittent le sac, les catalyseurs restent.

	Deux personnages peuvent être en jeu, et il ne faut pas les confondre :
	  • le LANCEUR = `_acteur` (`compagnon_id`) — il connaît le sort, paie les PM et
	    fournit les composants ; c'est SA fiche qui est ouverte ;
	  • la CIBLE = lui-même (`cible: "soi"`) ou un allié désigné par `cible_id`
	    (`cible: "allie"` — compagnon ou monture, cf. `_cible_alliee`).
	⚠️ Cet endpoint lisait `get_selected_character` et ignorait donc `compagnon_id` : un
	sort lancé depuis la fiche d'un compagnon débitait les PM du PRINCIPAL et le buffait
	lui. Même classe de bug que le mélange des barres de slots du 2026-07-19."""
	character, principal = _acteur(current_user, body)

	sort_id = body.get("sort_id")
	if not pouvoirs_objets.connait(character, sort_id, get_doc):
		raise HTTPException(status_code=422, detail="Sort inconnu du personnage")
	sort = sorts_util.normaliser_sort(get_doc(sort_id))
	if not sort or not sorts_util.sort_utilisable_exploration(sort):
		raise HTTPException(status_code=422, detail="Ce sort ne peut pas être lancé hors combat")
	# PM sous la CHARGE du lanceur (utils/charge_magie) : un porteur bardé canalise moins
	# bien. Calculé UNE fois et réutilisé au débit — relire séparément exposerait la garde
	# et la facture à diverger si l'inventaire bougeait entre les deux.
	cout_pm = charge_magie.cout_pm_porteur(character, sort, resolve_item_ref)
	dette = (character.get("competences_bonus") or {}).get("dette_sang", 0)
	if sorts_util.pv_de_la_dette(cout_pm, character.get("currentPM"), character.get("currentPV"), dette) is None:
		raise HTTPException(status_code=409, detail="PM insuffisants")
	# DÉPENSE DE PV : « certains effets peuvent remplacer tout ou partie de leur coût en PM
	# par une dépense directe de PV ». Contrôlée AVANT les composants, comme les PM — mais
	# sur le coût de BASE : un composant qui alourdirait la facture en sang ne doit pas
	# pouvoir la faire passer d'un cheveu au-dessus des PV du lanceur après coup.
	# ⚠️ `>` STRICT : un sort ne laisse jamais son auteur à 0 PV.
	# Caracts EFFECTIVES du lanceur (buffs compris) : les formules à caractéristiques
	# (`"cout_pv": "{Vol/10}"`, `"soin": "1D6+{Vol/10}"`) se résolvent sur elles.
	caracts_lanceur = consommables.caracts_avec_buffs(character)
	cout_pv_base = sorts_util.cout_pv_de(sort.get("effets"), caracts_lanceur)
	if cout_pv_base and int(character.get("currentPV", 0) or 0) <= cout_pv_base:
		raise HTTPException(status_code=409, detail="Pas assez de PV pour payer ce sort")
	# DETTE DE SANG (passive de relique) : les PM manquants se paient en PV, en plus du `cout_pv`.
	pv_dette = sorts_util.pv_de_la_dette(cout_pm, character.get("currentPM"), character.get("currentPV"),
										 dette, cout_pv_base)
	if pv_dette is None:
		raise HTTPException(status_code=409, detail="Pas assez de PV pour payer ce sort")

	# Composants engagés : indisponibles/inconnus ignorés (mode dégradé, jamais bloquant).
	etat = {c["item"]: c for c in sorts_util.composants_etat(sort, character)}
	inventaire = character.get("inventaire", [])
	engages: list = []
	for cid in body.get("composants") or []:
		c = etat.get(cid)
		if not c or not c["disponible"] or cid in engages:
			continue
		if c["consomme"] and _take_ref(inventaire, None, cid) is None:
			continue
		engages.append(cid)
	character["inventaire"] = inventaire
	# Résolution UNIQUE des formules (et tirage du `soin`) — même chokepoint qu'en combat.
	effets = sorts_util.resoudre_effets(sorts_util.effets_effectifs(sort, engages), caracts_lanceur)

	# Cible : soi-même, ou l'allié désigné. Résolue APRÈS les gardes du lanceur pour
	# qu'un sort inconnu ou sans PM échoue sur SA vraie cause.
	cible = _cible_alliee(principal, character, body) if sort["cible"] == "allie" else character

	# Buff empilé AVANT le calcul des max (même règle que les consommables), puis
	# débit PM (LANCEUR) et part instantanée clampée aux max bufffés (CIBLE).
	effet = sorts_util.empiler_effet_sort(cible, sort, effets)
	eq = sync_equipment_bonus(cible)
	derived = _derived_from_character(cible, eq)
	character["currentPM"] = max(0, int(character.get("currentPM", 0) or 0) - cout_pm)
	# Le sang du LANCEUR, jamais celui de la cible : c'est lui qui paie son propre sort.
	# ⚠️ Débité AVANT la part instantanée, qui peut soigner la cible — et donc le lanceur
	# quand il se vise lui-même. Un sort qui coûte 10 PV et en rend 10 doit être neutre,
	# pas rentable.
	if cout_pv_base:
		character["currentPV"] = max(1, int(character.get("currentPV", 0) or 0)
									 - int(effets.get("cout_pv", cout_pv_base) or 0))
	if pv_dette:
		character["currentPV"] = max(1, int(character.get("currentPV", 0) or 0) - pv_dette)
	avant_pv = int(cible.get("currentPV", 0) or 0)
	avant_pm = int(cible.get("currentPM", 0) or 0)
	cible["currentPV"] = min(derived.pv_max, avant_pv + effets["pv"])
	cible["currentPM"] = min(derived.pm_max, avant_pm + effets["pm"])
	partage = _partager_soin_exploration(character, cible, effets, cible["currentPV"] - avant_pv)

	_save_cast(character, cible, principal)
	payload = _inventory_payload(character, principal)
	payload["vitals"] = _vitals_payload(character)
	payload["effets_actifs"] = consommables.effets_actifs_payload(character)
	payload["caracts_detail"] = _caracts_payload(character)
	payload["sorts"] = sorts_util.liste_sorts_payload(character, get_doc, "exploration")
	# Règle de marche du pavé : seul le vol du PRINCIPAL compte (il porte la position).
	payload["volant"] = vol_util.vol_actif(principal)
	payload["lance"] = {
		"nom": sort["nom"],
		"icon": sort["icon"],
		"pv_rendu": cible["currentPV"] - avant_pv,
		"pm_rendu": cible["currentPM"] - avant_pm,
		"partage_soin": partage,
		"effet": dict(effet) if effet else None,
		# Renseignés seulement pour un sort d'allié : le client sait alors que les PV/PM
		# rendus ne concernent PAS la fiche ouverte, et rafraîchit la bonne carte.
		"cible_id": cible.get("_id") if cible is not character else None,
		"cible_nom": cible.get("nom") if cible is not character else None,
		"cible_vitaux": _vitals_payload(cible) if cible is not character else None,
	}
	return payload


@user_router.post("/apprendre_sort")
def apprendre_sort(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Apprend un sort : coût en points de caractéristique ((niveau+1) × SORT_COUT_COEFF),
	école de magie pratiquée à un niveau suffisant (native ou achetée — MÊME règle que
	`sorts_apprenables`, qui alimente la liste affichée) et grimoire l'enseignant porté
	(sac ou équipé, NON consommé — un livre se relit). Ajoute l'id à `sorts_connus`. Un
	compagnon apprend avec SES points et le grimoire porté dans SON sac (d'où le transfert
	d'objets du groupe)."""
	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)

	sort = sorts_util.normaliser_sort(get_doc(body.get("sort_id")))
	if not sort:
		raise HTTPException(status_code=422, detail="Sort introuvable")
	if sort["enseignement"]:
		raise HTTPException(status_code=403, detail="Ce sort ne s'enseigne que de maître à élève")
	vocations = get_doc("rules:vocations")
	refus = sorts_util.verifier_apprentissage(character, sort, vocations)
	if refus:
		raise HTTPException(status_code=refus[0], detail=refus[1])
	if sorts_util.grimoire_pour(character, sort["id"], resolve_item_ref,
								proprietes.refs_bibliotheque(character, get_doc)) is None:
		raise HTTPException(status_code=409, detail="Grimoire requis pour apprendre ce sort")

	sorts_util.appliquer_apprentissage(character, sort)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	return {
		"attribute_points": character["attribute_points"],
		"sorts_connus": list(character["sorts_connus"]),
		"sorts": sorts_util.liste_sorts_payload(character, get_doc, "exploration"),
		"apprenables": sorts_util.sorts_apprenables(character, find_docs, resolve_item_ref, vocations, proprietes.refs_bibliotheque(character, get_doc)),
		"sorts_magies": sorts_util.apprentissage_magies_payload(character, vocations),
		"appris": {"nom": sort["nom"], "icon": sort["icon"]},
		# Un talent appris peut ouvrir la montée de vocation (palier) : resync (§10).
		"voc_palier": palier_vocation.etat_palier(character, find_docs, vocations),
	}


@user_router.post("/utiliser_competence")
def utiliser_competence(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Utilise une compétence ACTIVE hors combat : débite les PM éventuels du LANCEUR,
	applique la part instantanée (pv/pm clampés) et empile l'effet à durée sur la CIBLE
	(soi, ou l'allié désigné par `cible_id`). Miroir exact de `lancer_sort`, sans
	composants — une compétence ne consomme aucun objet. Les passives ne s'« utilisent »
	pas : leur bonus est permanent (competences_bonus).

	⚠️ Même correctif que `lancer_sort` : cet endpoint lisait `get_selected_character` et
	ignorait `compagnon_id`, donc une compétence lancée depuis la fiche d'un compagnon
	s'appliquait au principal."""
	character, principal = _acteur(current_user, body)

	competence_id = body.get("competence_id")
	if not pouvoirs_objets.connait(character, competence_id, get_doc):
		raise HTTPException(status_code=422, detail="Compétence inconnue du personnage")
	comp = competences_util.normaliser_competence(get_doc(competence_id))
	if not comp or not competences_util.competence_utilisable_exploration(comp):
		raise HTTPException(status_code=422, detail="Cette compétence ne peut pas être utilisée hors combat")
	# Exigence d'arme (cf. utils/exigence_arme), sur l'équipement du LANCEUR, avant tout débit.
	manque = exigence_arme.manquante(comp, exigence_arme.armes_portees(character, get_doc))
	if manque:
		raise HTTPException(status_code=422, detail=f"Cette compétence exige {manque}.")
	if not competences_util.exigence_remplie(character, comp, apprise=False):
		raise HTTPException(status_code=422, detail="Caractéristiques insuffisantes : exige "
							+ exigence_caract.libelle(comp["exigences"]))
	# Même tarif de charge que les sorts : sorts et compétences partagent le contrat.
	cout_pm = charge_magie.cout_pm_porteur(character, comp, resolve_item_ref)
	if int(character.get("currentPM", 0) or 0) < cout_pm:
		raise HTTPException(status_code=409, detail="PM insuffisants")

	# Buff empilé AVANT le calcul des max (même règle que les consommables et les sorts),
	# puis débit PM et part instantanée clampée aux max bufffés.
	effets = sorts_util.resoudre_effets(comp["effets"], consommables.caracts_avec_buffs(character))
	cible = _cible_alliee(principal, character, body) if comp["cible"] == "allie" else character
	effet = competences_util.empiler_effet_competence(cible, {**comp, "effets": effets})
	eq = sync_equipment_bonus(cible)
	derived = _derived_from_character(cible, eq)
	character["currentPM"] = max(0, int(character.get("currentPM", 0) or 0) - cout_pm)
	avant_pv = int(cible.get("currentPV", 0) or 0)
	avant_pm = int(cible.get("currentPM", 0) or 0)
	cible["currentPV"] = min(derived.pv_max, avant_pv + effets["pv"])
	cible["currentPM"] = min(derived.pm_max, avant_pm + effets["pm"])
	partage = _partager_soin_exploration(character, cible, effets, cible["currentPV"] - avant_pv)

	_save_cast(character, cible, principal)
	payload = _inventory_payload(character, principal)
	payload["vitals"] = _vitals_payload(character)
	payload["effets_actifs"] = consommables.effets_actifs_payload(character)
	payload["caracts_detail"] = _caracts_payload(character)
	payload["competences"] = competences_util.liste_competences_payload(character, get_doc, "exploration")
	payload["volant"] = vol_util.vol_actif(principal)
	payload["utilisee"] = {
		"nom": comp["nom"],
		"icon": comp["icon"],
		"pv_rendu": cible["currentPV"] - avant_pv,
		"pm_rendu": cible["currentPM"] - avant_pm,
		"partage_soin": partage,
		"effet": dict(effet) if effet else None,
		"cible_id": cible.get("_id") if cible is not character else None,
		"cible_nom": cible.get("nom") if cible is not character else None,
		"cible_vitaux": _vitals_payload(cible) if cible is not character else None,
	}
	return payload


@user_router.post("/apprendre_competence")
def apprendre_competence(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Apprend une compétence de sa vocation : coût en points de caractéristique
	((niveau + 1) × COMPETENCE_COUT_COEFF) et niveau de vocation suffisant. Miroir de
	`apprendre_sort`, sans grimoire (l'équivalent viendra avec l'arbre de compétences).
	Ajoute l'id à `competences_connues` et re-dénormalise le bonus des passives."""
	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)

	comp = competences_util.normaliser_competence(get_doc(body.get("competence_id")))
	if not comp:
		raise HTTPException(status_code=422, detail="Compétence introuvable")
	if comp["id"] in (character.get("competences_connues") or []):
		raise HTTPException(status_code=422, detail="Compétence déjà connue")
	if comp["vocation"] != character.get("voc"):
		raise HTTPException(status_code=422, detail="Cette compétence n'est pas de votre vocation")
	niveaux = character.get("vocations_niveaux", {})
	if niveaux.get(comp["vocation"], 0) < comp["niveau"]:
		raise HTTPException(status_code=422, detail="Niveau de vocation insuffisant")
	vocations = get_doc("rules:vocations")
	if sorts_util.apprentissage_exclu(comp, character.get("voc"), vocations):
		raise HTTPException(status_code=422, detail="Votre vocation ne pratique pas ce type de compétence")
	if not competences_util.exigence_remplie(character, comp):
		raise HTTPException(status_code=422, detail="Caractéristiques insuffisantes : exige "
							+ exigence_caract.libelle(comp["exigences"]))

	cout = competences_util.cout_apprentissage(comp)
	attribute_points = character.get("attribute_points", 0)
	if attribute_points < cout:
		raise HTTPException(status_code=422, detail=f"Points insuffisants (besoin {cout}, disponible {attribute_points})")

	character["attribute_points"] = attribute_points - cout
	character.setdefault("competences_connues", []).append(comp["id"])
	# Une passive apprise buffe immédiatement : re-dénormaliser AVANT le save.
	competences_util.recompute_competences_bonus(character, get_doc)
	# Compétence de PIÈGE : son action (🔎 / 🛠 / pose) n'a d'autre bouton que sa case de
	# barre — posée d'office dans la première case libre (rien si la barre est pleine).
	if competences_util.action_piege(comp):
		slots_actions.placer_si_libre(character, {"type": "competence", "ref": comp["id"]}, get_doc)
	# Une AURA apprise couvre tout le groupe hors combat, montures comprises : `auras_recues`
	# reposé sur chaque membre. ⚠️ Le porteur (peut-être un compagnon) est réinjecté À SA
	# PLACE — relu par `groupe_effectif`, ce serait un second dict du même doc, et l'une des
	# deux écritures serait perdue.
	membres = [character if m.get("_id") == character.get("_id") else m
			   for m in expedition.membres(_principal, get_doc)]
	autres = [m for m in competences_util.appliquer_auras_groupe(
				  membres, montures.montures_effectives(_principal, get_doc))
			  if m is not character]
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	for m in autres:   # best-effort : le porteur, autoritatif, est déjà sauvé
		save_doc(m)

	return {
		"attribute_points": character["attribute_points"],
		"competences_connues": list(character["competences_connues"]),
		"competences": competences_util.liste_competences_payload(character, get_doc, "exploration"),
		"competences_apprenables": competences_util.competences_apprenables(character, find_docs, vocations),
		"vitals": _vitals_payload(character),
		"caracts_detail": _caracts_payload(character),
		"appris": {"nom": comp["nom"], "icon": comp["icon"]},
		# Un talent appris peut ouvrir la montée de vocation (palier) : resync (§10).
		"voc_palier": palier_vocation.etat_palier(character, find_docs, vocations),
		"slots": slots_actions.slots_payload(character, get_doc),
	}


@user_router.post("/apprendre_magie")
def apprendre_magie(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Achète la PRATIQUE d'une nouvelle école de magie (réservé aux vocations
	polyvalentes — le lettré). Coût en points de caractéristique = cout_ecole(0). Ajoute
	l'école à `magies_apprises` au niveau 0 ; débloque l'apprentissage de ses sorts."""
	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)
	if not sorts_util.peut_apprendre_magie(character):
		raise HTTPException(status_code=403, detail="Cette vocation ne peut pas apprendre d'autres écoles de magie.")

	vocations = get_doc("rules:vocations")
	ecole = str(body.get("ecole") or "").strip()
	if not ecole or ecole not in sorts_util.ecoles_du_monde(vocations):
		raise HTTPException(status_code=422, detail="École de magie inconnue")
	if ecole not in sorts_util.ecoles_achetables(character, vocations):
		raise HTTPException(status_code=422, detail="École déjà pratiquée")

	cout = sorts_util.cout_ecole(0)
	attribute_points = character.get("attribute_points", 0)
	if attribute_points < cout:
		raise HTTPException(status_code=422, detail=f"Points insuffisants (besoin {cout}, disponible {attribute_points})")

	character["attribute_points"] = attribute_points - cout
	character.setdefault("magies_apprises", {})[ecole] = 0
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	return {
		"attribute_points": character["attribute_points"],
		"sorts_magies": sorts_util.apprentissage_magies_payload(character, vocations),
		"apprenables": sorts_util.sorts_apprenables(character, find_docs, resolve_item_ref, vocations, proprietes.refs_bibliotheque(character, get_doc)),
		"apprise": {"ecole": ecole},
	}


@user_router.post("/monter_magie")
def monter_magie(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Monte d'un niveau une école ACHETÉE (dans `magies_apprises`). Coût =
	cout_ecole(niveau courant). L'école native se monte via spend_xp_vocation."""
	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)

	vocations = get_doc("rules:vocations")
	ecole = str(body.get("ecole") or "").strip()
	apprises = character.get("magies_apprises") or {}
	if ecole not in apprises:
		raise HTTPException(status_code=422, detail="École non pratiquée (achetée)")

	niveau = int(apprises[ecole])
	cout = sorts_util.cout_ecole(niveau)
	attribute_points = character.get("attribute_points", 0)
	if attribute_points < cout:
		raise HTTPException(status_code=422, detail=f"Points insuffisants (besoin {cout}, disponible {attribute_points})")

	character["attribute_points"] = attribute_points - cout
	character["magies_apprises"][ecole] = niveau + 1
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	return {
		"attribute_points": character["attribute_points"],
		"sorts_magies": sorts_util.apprentissage_magies_payload(character, vocations),
		"apprenables": sorts_util.sorts_apprenables(character, find_docs, resolve_item_ref, vocations, proprietes.refs_bibliotheque(character, get_doc)),
		"ecole": {"ecole": ecole, "niveau": niveau + 1},
	}


@user_router.post("/slot_action")
def slot_action(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Pose (ou vide) une action dans une case de la barre de combat.

	Corps : `{position, entree: {type, ref} | null, compagnon_id?}` — `entree: null`
	vide la case. Les trois actions obligatoires (mêlée, ramasser, fuir) ne se vident
	pas : elles se DÉPLACENT (`/slot_deplacer`), d'où le 422 renvoyé par `vider_slot`."""
	character, _principal = _acteur(current_user, body)

	try:
		entree = body.get("entree")
		if entree is None:
			slots_actions.vider_slot(character, body.get("position"), get_doc)
		else:
			slots_actions.poser_slot(character, body.get("position"), entree, get_doc)
	except ValueError as err:
		raise HTTPException(status_code=422, detail=str(err))

	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	return {"slots": slots_actions.slots_payload(character, get_doc)}


@user_router.post("/slot_deplacer")
def slot_deplacer(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Échange deux cases de la barre (glisser-déposer). Seul geste capable de bouger une
	action obligatoire — l'échange garantit qu'aucune ne peut être perdue au passage."""
	character, _principal = _acteur(current_user, body)

	try:
		slots_actions.deplacer_slot(character, body.get("source"), body.get("cible"), get_doc)
	except ValueError as err:
		raise HTTPException(status_code=422, detail=str(err))

	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	return {"slots": slots_actions.slots_payload(character, get_doc)}


@user_router.post("/recolter")
def recolter_ressource(
	current_user: Annotated[User, Depends(get_current_user)],
):
	"""Récolte la ressource rendue disponible par le dernier événement de zone « ressource »
	(champ transitoire `ressource_recoltable`). Ajoute l'item au sac (refus 409 si la charge
	max serait dépassée), puis vide le champ (consommé)."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	ref = character.get("ressource_recoltable")
	if not ref:
		raise HTTPException(status_code=404, detail="Rien à récolter ici.")

	doc = resolve_item_ref(ref)
	if not doc:
		# Item disparu de la base : on nettoie le champ.
		character["ressource_recoltable"] = None
		save_doc(character)
		raise HTTPException(status_code=404, detail="Ressource introuvable.")

	# Bois (item « a_couper ») : récolter = abattre AVEC un outil ; les pièces (tier
	# immédiatement plus petit) tombent au SOL (pas de contrôle de charge), à ramasser
	# ensuite. Sans outil → refus.
	if bois.item_est_coupable(doc):
		if not bois.a_outil_coupe(character, get_doc, recrutement.groupe_effectif(character, get_doc)):
			raise HTTPException(status_code=409, detail="Il faut un outil de coupe (hache, scie…) pour récolter du bois.")
		pieces = bois.couper_ref(ref, doc, find_docs) or [ref]
		au_sol = character.get("objets_au_sol", [])
		au_sol.extend(pieces)
		character["objets_au_sol"] = au_sol
		character["ressource_recoltable"] = None
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		payload = _inventory_payload(character)
		payload["recolte"] = {"nom": doc.get("nom", "Bois"), "icon": doc.get("icon", "🪵"), "coupe": True, "n": len(pieces)}
		payload["ressource_recoltable"] = None
		return payload

	if carried_weight(character) + item_ref_weight(ref) > charge_max_of(character):
		raise HTTPException(status_code=409, detail="Trop chargé pour récolter — déposez un objet.")

	inventaire = character.get("inventaire", [])
	inventaire.append(ref)
	character["inventaire"] = inventaire
	character["ressource_recoltable"] = None

	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	payload = _inventory_payload(character)
	payload["recolte"] = {"nom": doc.get("nom", "Ressource"), "icon": doc.get("icon", "🌿")}
	payload["ressource_recoltable"] = None
	return payload


@user_router.post("/couper")
def couper_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Débite un objet et dépose les morceaux au SOL du principal (poids conservé). Retire la
	source du sac (du personnage OU d'un compagnon via `compagnon_id`) OU du sol. Body :
	{index, item_id, source:"sac"|"sol", compagnon_id?}.

	DEUX découpes derrière UN seul geste (le bouton 🪓), aiguillées par le doc source :
	  · **carcasse** portant un champ `decoupe` → portions localisées (tête, corps, pattes…),
	    outil = une **arme tranchante** ;
	  · **bois** « a_couper » → pièces du tier immédiatement plus petit, outil = une hache.
	Les deux outils sont PARTAGÉS par le groupe (`expedition.porteur_avec_tag`).

	⚠️ L'aiguillage se fait sur le DOC SOURCE et l'outil n'est exigé qu'après : tester la hache
	d'abord refuserait de débiter un cerf au couteau, avec en prime un message qui parle de
	scie. La carcasse passe en premier — un item ne porte jamais les deux champs, mais si cela
	arrivait, c'est la découpe la plus spécifique qui doit gagner."""
	porteur, principal = _acteur(current_user, body)

	source = body.get("source")
	# Le sac coupé est celui du PORTEUR (compagnon si `compagnon_id`) ; le sol est TOUJOURS
	# celui du principal (il appartient au lieu — un compagnon n'a ni lieu ni position).
	refs = principal.get("objets_au_sol", []) if source == "sol" else porteur.get("inventaire", [])
	idx, item_id = body.get("index"), body.get("item_id")

	target_ref = _find_ref(refs, idx, item_id)
	if target_ref is None:
		raise HTTPException(status_code=422, detail="Objet introuvable.")

	source_doc = get_doc(item_ref_id(target_ref))
	compagnons = recrutement.groupe_effectif(principal, get_doc)
	# Toute carcasse se découpe, sans condition de poids ; pièces créées à la volée au besoin
	# (`carcasse.assurer_decoupe`), APRÈS le contrôle de l'outil : un refus n'écrit rien.
	if carcasse.item_est_decoupable(source_doc):
		if not carcasse.a_arme_tranchante(principal, get_doc, compagnons):
			raise HTTPException(status_code=409,
								detail="Il faut une arme tranchante (couteau, épée, hache…).")
		try:
			source_doc = carcasse.assurer_decoupe(source_doc, get_doc, save_doc)
		except ValueError as err:
			raise HTTPException(status_code=409, detail=str(err))
		pieces = carcasse.decouper_ref(target_ref, source_doc)
	else:
		if not bois.a_outil_coupe(principal, get_doc, compagnons):
			raise HTTPException(status_code=409, detail="Il faut un outil de coupe (hache, scie…).")
		pieces = bois.couper_ref(target_ref, source_doc, find_docs)
	if not pieces:
		raise HTTPException(status_code=422, detail="Cet objet ne peut pas être coupé davantage.")

	if _take_ref(refs, idx, item_id) is None:
		raise HTTPException(status_code=409, detail="Conflit — réessayez.")
	if source == "sol":
		principal["objets_au_sol"] = refs
	else:
		porteur["inventaire"] = refs
	au_sol = principal.get("objets_au_sol", [])
	au_sol.extend(pieces)
	principal["objets_au_sol"] = au_sol

	# Porteur autoritatif (409 si conflit) puis principal en best-effort — le sol lui
	# appartient (bi-doc). Hors mode compagnon, porteur EST principal → un seul save.
	_save_acteur(porteur, principal)

	cible_doc = get_doc(pieces[0]["item"])
	payload = _inventory_payload(porteur, principal)
	payload["coupe"] = {
		"n": len(pieces),
		"nom": cible_doc.get("nom", "pièces") if cible_doc else "pièces",
		"taille": cible_doc.get("sous_categorie", "") if cible_doc else "",
	}
	# Une découpe de carcasse rend des pièces HÉTÉROGÈNES (1 tête, 4 pattes, 1 queue…) : le
	# résumé mono-item de `coupe` ne saurait pas le dire. On publie donc le détail en plus,
	# jamais à la place — les toasts de la coupe du bois lisent `coupe` et ne bougent pas.
	# ⚠️ Un seul `get_doc` par item DISTINCT : les docs `item:*` sont dans le cache de requête,
	# mais 4 pattes ne justifient pas 4 appels.
	if len({p["item"] for p in pieces}) > 1:
		noms: dict[str, str] = {}
		detail: list[dict] = []
		for p in pieces:
			if p["item"] not in noms:
				doc = get_doc(p["item"]) or {}
				noms[p["item"]] = doc.get("nom") or p["item"]
				detail.append({"item": p["item"], "nom": noms[p["item"]], "n": 0, "poids": 0.0})
			ligne = next(d for d in detail if d["item"] == p["item"])
			ligne["n"] += 1
			ligne["poids"] = round(ligne["poids"] + float(p.get("poids", 0) or 0), 2)
		payload["decoupe"] = detail
	return payload


def _current_lieu_doc(character: dict) -> dict | None:
	"""Doc du lieu où se trouve le personnage (repli sur sa cité).

	⚠️ Dans une PROPRIÉTÉ, le « lieu » marchand est le PNJ employé choisi (champ transitoire
	`atelier_courant`, cf. utils/proprietes.atelier_actif) : il a la forme d'une boutique, et
	le marché, le marchandage et les commandes le traitent tel quel."""
	lieu = get_doc(character.get("lieu", character.get("cite")))
	return proprietes.atelier_actif(character, lieu, get_doc) or lieu


def _comptoir_ouvert(character: dict, lieu_doc: dict | None) -> None:
	"""403 si le comptoir de ce lieu est CLOS (nuit, boutique ordinaire — `utils/horaires.py`) :
	achat, vente, marchandage et commandes. Le lieu se visite, le tenancier prend les remises."""
	from utils import calendrier, horaires
	if horaires.comptoir_clos(lieu_doc, calendrier.periode_effective(character, now_epoch())):
		raise HTTPException(status_code=403, detail=horaires.REFUS)


def _find_ref(refs: list, idx, item_id):
	"""Comme _take_ref mais sans retirer : renvoie la réf ciblée (index vérifié item_id,
	repli premier exemplaire), ou None. Utilisé par le marchandage (lecture seule)."""
	if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(refs) \
			and (item_id is None or item_ref_id(refs[idx]) == item_id):
		return refs[idx]
	if item_id is not None:
		return next((r for r in refs if item_ref_id(r) == item_id), None)
	return None


def _relation_prix(character: dict, lieu_doc: dict) -> dict:
	"""Relation d'un écran de PRIX : cote inchangée, bonus du renom de cité posé (utils/renom.py)."""
	return renom.avec_renom(get_relation(character, lieu_doc), character, lieu_doc, get_doc, find_docs)


def _prix_vente_joueur(lieu_doc: dict, relation: dict | None, item: dict, item_id: str,
					   ref=None) -> tuple[int, int, int]:
	"""`(prix, pmin, pmax)` d'une vente joueur → lieu : source UNIQUE de `_marchand_vendables`
	(prix affiché) et `sell_item` (prix appliqué). Un NÉGOCIANT paie `V × (1 − commission)`
	selon la relation (utils/negoce.py), sans stock ni marchandage ; tout autre lieu, le prix
	marché de sa fourchette de rachat."""
	if est_negociant(lieu_doc):
		pmin, pmax = negoce.bornes_rachat(item, ref)
		return negoce.prix_rachat(item, relation, ref), pmin, pmax
	pmin, pmax, stock_mat = params_vente_lieu(lieu_doc, item, item_id, ref)
	cible = stock_cible_pour(lieu_doc, item)
	return prix_marche(relation, item_id, pmin, pmax, "vente", stock_mat, cible), pmin, pmax


def _marchand_vendables(character: dict, lieu_doc: dict, relation: dict | None = None,
						porteurs_tiers: list | None = None) -> list:
	"""Liste des items que le marchand du lieu achète, **agrégée sur toute l'expédition** :
	le sac du personnage principal PUIS celui de chaque porteur — compagnon OU monture (une
	bête de somme est là pour rapporter du butin lourd : ce qu'elle porte doit être vendable
	sans transfert préalable). Chaque entrée porte son prix courant (négocié ou base pondéré
	relation) et sa fourchette min–max. Adressée par `index` (dans le sac de SON porteur,
	vérifié par item_id : deux exemplaires peuvent peser/valoir différemment) +
	`compagnon_id` (None = principal → le porteur de l'objet). La relation/le marchandage
	restent ceux du principal : c'est lui qui traite et encaisse."""
	# (compagnon_id, doc, nom affiché, icône) — None pour le principal (objets non badgés
	# côté UI). Une monture n'a pas de `prenom`, seulement un `nom`.
	porteurs = [(None, character, "", "")]
	for c in (porteurs_tiers or []):
		icon = "🐴" if montures.est_monture(c) else "👤"
		porteurs.append((c.get("_id"), c, c.get("prenom") or c.get("nom") or "Porteur", icon))

	# Chaque contenant ouvert d'un porteur est un porteur de plus (utils/contenants.py,
	# § Contenants comme porteurs) : `index` est alors la position dans SON contenu, et le
	# bloc `contenant` l'adresse dans le sac de son porteur.
	sacs = []
	now = now_epoch()
	for compagnon_id, porteur, nom, porteur_icon in porteurs:
		sacs.append((compagnon_id, porteur.get("inventaire", []), nom, porteur_icon, None))
		for v in contenants.sacs_ouverts([porteur], get_doc, now):
			c = v[contenants.CLE_VIRTUEL]
			doc_c = c["doc"] or {}
			nom_c = (resolve_item_ref(c["ref"]) or {}).get("nom") or doc_c.get("nom") or "Contenant"
			sacs.append((compagnon_id, c["ref"]["contenu"], f"{nom_c} · {nom}" if nom else nom_c,
						 doc_c.get("icon") or "👜",
						 {"index": c["index"], "item_id": item_ref_id(c["ref"]), "nom": nom_c}))

	vendables = []
	ingredients = None   # lu au premier objet vendable seulement
	for compagnon_id, refs, nom, porteur_icon, contenant in sacs:
		for idx, ref in enumerate(refs):
			item = resolve_item_ref(ref)
			if not item or not lieu_buys(lieu_doc, item):
				continue
			item_id = item.get("item") or item.get("_id")
			prix_cuivre, pmin, pmax = _prix_vente_joueur(lieu_doc, relation, item, item_id, ref)
			negocie = (not est_negociant(lieu_doc)
					   and (relation or {}).get("prix_negocies", {}).get(item_id, {}).get("vente") is not None)
			vendables.append({
				"index": idx,
				"compagnon_id": compagnon_id,
				"porteur_nom": nom,
				"porteur_icon": porteur_icon,
				"contenant": contenant,
				"item_id": item_id,
				"nom": item.get("nom"),
				"icon": item.get("icon"),
				"poids": round(float(item.get("poids", 0) or 0), 2),
				"prix_cuivre": prix_cuivre,
				"prix": cuivre_to_purse(prix_cuivre),
				"prix_min_purse": cuivre_to_purse(pmin),
				"prix_max_purse": cuivre_to_purse(pmax),
				"negocie": negocie,
				"garde": ref_gardee(ref),
				**fiche_item_fields(item),
			})
			if ingredients is None:
				ingredients = ingredients_sorts_monde()
			vendables[-1]["filtres"] = filtres_boutique.filtres_item(item, ingredients, items_issus_trophee())
	return vendables


@user_router.get("/marchand/quotes")
def marchand_quotes(
	current_user: Annotated[User, Depends(get_current_user)],
):
	"""Liste initiale du panneau Vente : objets vendables ici + bourse + relation au lieu.

	⚠️ `def` et non `async def` (lecture PURE : `get_relation` renvoie l'existant ou un dict
	frais NON sauvé) → FastAPI le bascule sur le threadpool et la boucle d'événements cesse
	d'être bloquée pendant les lectures. `sell_item`/`buy_item`/`marchander` restent
	`async def` : ils écrivent, et `save_doc(lieu_doc)` est best-effort par conception — du
	parallélisme réel ouvrirait une fenêtre où deux joueurs achètent le même dernier
	exemplaire.

	⚠️ Pas de `relations_lieux` ici : l'endpoint ne mute AUCUNE relation, et ce payload relit
	tous les docs relation + un doc lieu COMPLET (jusqu'à ~29 Ko avec `cells`) par lieu connu.
	L'onglet 🤝 est semé par `RELATIONS_LIEUX_INIT` au chargement de /play et resynchronisé
	par les endpoints qui font vraiment bouger une relation (fidélité, crit de marchandage,
	dialogue PNJ, course échue)."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	lieu_doc = _current_lieu_doc(character)
	_comptoir_ouvert(character, lieu_doc)
	relation = _relation_prix(character, lieu_doc)
	porteurs = recrutement.porteurs_effectifs(character, get_doc)
	return {
		"lieu_label": lieu_label(lieu_doc),
		# Un marchand employé n'achète rien à SON maître (il lui confie au 📦 Coffre) ; un
		# visiteur, lui, lui vend comme à une boutique.
		"vendables": ([] if proprietes.vend_au_proprietaire(character, lieu_doc, get_doc)
					  else _marchand_vendables(character, lieu_doc, relation, porteurs)),
		"achetables": resolve_stock_vente(lieu_doc, relation),
		"cha_marchand": merchant_cha(lieu_doc),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		"relation": relation_value(relation),
		# Négociant : commission (en %) fixée par la relation, pas de marchandage côté vente.
		"negociant": est_negociant(lieu_doc),
		"commission": (int(round(negoce.commission(relation) * 100))
					   if est_negociant(lieu_doc) else None),
		"bloque_jusqu": int(relation.get("marchandage_bloque_jusqu", 0) or 0),
		"now": now_epoch(),
	}


def _negociateur(character: dict) -> tuple[dict, int, bool]:
	"""Qui mène le marchandage : le membre de l'expédition au plus haut Cha BUFFÉ.

	Une capacité mise en commun (cf. utils/expedition.py) : le groupe laisse parler son
	beau parleur, à condition que sa confiance atteigne MARCHANDAGE_COMPAGNON_AFFINITE_MIN.
	⚠️ Seul le JET change — la relation, le blocage de marchandage et le prix négocié
	restent ceux du principal (c'est lui qui a la cote auprès du marchand).

	⚠️ `sync_equipment_bonus` sur CHAQUE membre avant tout `caracts_avec_buffs` : le
	champ dénormalisé qu'il lit serait sinon celui du dernier calcul (même précédent que
	`combat.py` et `recrutement._derives_de`)."""
	membres = expedition.membres(character, get_doc)
	for m in membres:
		sync_equipment_bonus(m)
	return expedition.meilleur_negociateur(character, membres[1:])


def _appliquer_fidelite(character: dict, relation: dict, payload: dict, n: int = 1) -> None:
	"""Compte la transaction dans la fidélité du marchand et resynchronise le payload.
	Chokepoint unique de sell_item/buy_item. Le doc relation est ANNEXE → écrit en
	best-effort (comme lieu_doc) et SEULEMENT s'il a bougé.
	⚠️ À appeler APRÈS le calcul du prix (la transaction se règle à la cote d'avant) et
	AVANT `_marchand_vendables`/`resolve_stock_vente`, pour que les listes renvoyées
	reflètent la nouvelle cote (Conventions §10).
	`n` : achat groupé — autant de transactions que d'exemplaires, comme achetés un à un."""
	gain = modifie = False
	for _ in range(max(1, int(n))):
		fid = compter_transaction(relation)
		gain, modifie = gain or fid["gain"], modifie or fid["modifie"]
	fid = {**fid, "gain": gain, "modifie": modifie}
	if fid["modifie"]:
		save_doc(relation)
	payload["fidelite"] = fid
	if fid["gain"]:
		# Une relation a bougé → l'onglet 🤝 doit se resynchroniser. Calculé SEULEMENT en
		# cas de gain : relations_lieux_payload relit tous les docs relation + lieu.
		payload["relations_lieux"] = relations_lieux_payload(character)


REFUS_GARDE = "Objet gardé 🔒 : rendez-le vendable (⋮) pour le céder."


@user_router.post("/garder_objet")
def garder_objet(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Garde 🔒 (ou rend vendable) UN exemplaire du panneau de vente : `garde` vit sur la
	référence (`characters.garder_ref`). Adressage de `/sell_item` : `index` + `item_id`, porteur
	par `_acteur` (`compagnon_id`), contenant par `index_contenant` / `item_id_contenant`.
	Seul le PORTEUR change (le contenant est dans son sac) ; renvoie `vendables` recalculé."""
	porteur, principal = _acteur(current_user, body)
	refs, _ref_c, refus = contenants.sac_vise(porteur, body.get("index_contenant"),
											  body.get("item_id_contenant"), get_doc, now_epoch())
	if refus:
		raise HTTPException(status_code=refus[0], detail=refus[1])
	ref = _find_ref(refs, body.get("index"), body.get("item_id"))
	if ref is None:
		raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")
	pos = next(i for i, r in enumerate(refs) if r is ref)
	refs[pos] = garder_ref(ref, bool(body.get("garde")), item_ref_weight(ref))
	if save_doc(porteur) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	lieu_doc = _current_lieu_doc(principal)
	relation = _relation_prix(principal, lieu_doc)
	payload = _inventory_payload(principal)
	payload["vendables"] = ([] if proprietes.vend_au_proprietaire(principal, lieu_doc, get_doc)
							else _marchand_vendables(principal, lieu_doc, relation,
													 recrutement.porteurs_effectifs(principal, get_doc)))
	payload["achetables"] = resolve_stock_vente(lieu_doc, relation)   # le panneau redessine les deux listes
	return payload


@user_router.post("/sell_item")
async def sell_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Vend un objet au marchand du lieu courant. L'objet peut appartenir au personnage OU
	à un compagnon du groupe (`compagnon_id` optionnel) — l'expédition met en commun ses
	biens —, mais **l'argent revient toujours au personnage principal** (qui rétribue déjà
	ses compagnons via leur part de butin). Adressage par index vérifié par item_id (robuste
	au décalage après chaque vente puisqu'on re-render depuis `vendables`)."""
	porteur, principal = _acteur(current_user, body)
	# Banc de quête : le butin d'un personnage de test n'entre pas dans les rayons des joueurs.
	if banc_test_util.est_test(principal):
		raise HTTPException(status_code=403, detail=banc_test_util.REFUS_MONDE_PARTAGE)

	lieu_doc = _current_lieu_doc(principal)
	_comptoir_ouvert(principal, lieu_doc)
	if proprietes.vend_au_proprietaire(principal, lieu_doc, get_doc):
		raise HTTPException(status_code=403, detail="Vos affaires avec lui se règlent au 📦 Coffre.")
	relation = _relation_prix(principal, lieu_doc)
	if relation_value(relation) <= 0:
		raise HTTPException(status_code=403, detail="Ce marchand refuse de traiter avec vous.")

	# L'objet peut être RANGÉ dans un contenant du porteur (`index_contenant`/`item_id_contenant`) :
	# le contenant est alors un porteur de plus (utils/contenants.py).
	refs, ref_c, refus = contenants.sac_vise(porteur, body.get("index_contenant"),
											 body.get("item_id_contenant"), get_doc, now_epoch())
	if refus:
		raise HTTPException(status_code=refus[0], detail=refus[1])
	ref = _take_ref(refs, body.get("index"), body.get("item_id"))
	if ref is None:
		raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")

	# Contenant plein : le marchand achète le contenant, jamais ce qu'il contient sans le
	# voir (Auteur, 02/11). Même remarque : `pop` sans save, sans effet sur le doc.
	if not contenants.est_vide(ref):
		raise HTTPException(status_code=409, detail=contenants.REFUS_PLEIN)
	if ref_gardee(ref):
		raise HTTPException(status_code=409, detail=REFUS_GARDE)
	item = resolve_item_ref(ref)
	if not item or not lieu_buys(lieu_doc, item):
		# On a `pop` la ref mais on raise avant tout save_doc : sans effet sur le doc.
		raise HTTPException(status_code=422, detail="Le marchand n'achète pas cet objet")

	# Prix appliqué = prix marché (prix courant relation/marchandage modulé par le stock du
	# marchand en cette matière), calculé AVANT que le lieu n'absorbe l'objet.
	item_id = item.get("item") or item.get("_id")
	prix, _, _ = _prix_vente_joueur(lieu_doc, relation, item, item_id, ref)
	purse = credit_character(principal, prix)   # l'argent va au principal, l'objet quitte le porteur
	contenants.nettoyer(ref_c)

	if proprietes.est_atelier(lieu_doc):
		# Marchand employé d'une propriété : l'objet entre comme un objet confié, puis un tick
		# SANS approvisionnement sur le flux de SA propriété — jamais celui de la ville (même
		# séquence que buy_item). Le visiteur est payé comme en boutique, caisse intacte — sauf
		# chez un NÉGOCIANT, dont la conversion en cuivre va à la caisse (utils/negoce.py).
		prop = get_doc(lieu_doc.get("propriete", "")) or {}
		flux = proprietes.flux_propriete(prop) if prop else None
		cles = proprietes.cles_utiles_flux(prop, lieu_doc, get_doc) if est_negociant(lieu_doc) else None
		proprietes.racheter(lieu_doc, item, flux, cles, ref)
		proprietes.produire(lieu_doc, flux, 1, proprietes.catalogue(get_doc))
	elif est_negociant(lieu_doc):
		# Négociant de ville : rayon si l'objet vaut cher, sinon flux de la cité (si un atelier
		# en a l'usage), sinon converti — le cuivre part chez les PNJ (utils/negoce.py).
		cite_id = lieu_doc.get("lieu_parent")
		flux = flux_cite(get_doc(cite_id) if cite_id else None)
		negoce.absorber(lieu_doc, item, flux, cles_consommees(), ref)
	else:
		# Le lieu absorbe l'objet acheté → matières → stock vendable (mute lieu_doc). Le flux de
		# la cité voyage avec le tick : ce que les PNJ prennent au rayon repart chez les ateliers
		# qui en ont l'usage (None hors d'une ville → comportement d'avant).
		cite_id = lieu_doc.get("lieu_parent")
		flux = flux_cite(get_doc(cite_id) if cite_id else None)
		convertir_apres_achat(lieu_doc, item, flux)

	# Porteur d'abord (autoritatif : l'objet est retiré pour de bon → pas de double vente),
	# puis le principal (monnaie, best-effort si compagnon). Même séquence bi-doc que drop.
	_save_acteur(porteur, principal)
	save_doc(lieu_doc)  # best-effort : le stock du lieu est une commodité monde
	persister_flux(flux, save_doc)  # une écriture du doc cité, et seulement si le pool a bougé

	porteurs = recrutement.porteurs_effectifs(principal, get_doc)
	payload = _inventory_payload(principal)
	_appliquer_fidelite(principal, relation, payload)
	payload["purse"] = purse
	payload["vendables"] = _marchand_vendables(principal, lieu_doc, relation, porteurs)
	payload["achetables"] = resolve_stock_vente(lieu_doc, relation)
	payload["vendu"] = {"nom": item.get("nom"), "prix": cuivre_to_purse(prix)}
	# Céder un grimoire ferme son sort à l'apprentissage : fiche de CELUI qui a vendu.
	payload["fiche"] = _fiche_payload(porteur)
	payload["relation"] = relation_value(relation)
	if est_negociant(lieu_doc):
		# La fidélité peut avoir fait bouger la relation, donc la commission (Conventions §10).
		payload["commission"] = int(round(negoce.commission(relation) * 100))
	return payload


@user_router.post("/buy_item")
async def buy_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Achète un objet du stock de vente du lieu courant. Marchandage à l'achat (le
	joueur veut le prix le plus bas). Refus si fonds insuffisants ou surcharge."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	lieu_doc = _current_lieu_doc(character) or {}
	_comptoir_ouvert(character, lieu_doc)
	relation = _relation_prix(character, lieu_doc)
	if relation_value(relation) <= 0:
		raise HTTPException(status_code=403, detail="Ce marchand refuse de traiter avec vous.")

	item_id = body.get("item_id")
	stock_vente = lieu_doc.get("stock_vente", [])
	entry = next((e for e in stock_vente if e.get("item_id") == item_id and int(e.get("qty", 0)) > 0), None)
	if entry is None:
		raise HTTPException(status_code=422, detail="Objet indisponible à la vente ici")

	# Achat groupé (⋮ de la ligne) : `quantite` de 1 à LOT_ACHAT_MAX, TOUT ou RIEN.
	n = quantite_lot(body.get("quantite"))
	if n is None:
		raise HTTPException(status_code=422, detail="Pas plus de %d exemplaires d'un coup." % LOT_ACHAT_MAX)
	if n > int(entry.get("qty", 0)):
		raise HTTPException(status_code=422, detail="Il n'en reste que %d en rayon." % int(entry.get("qty", 0)))

	item = resolve_item_ref(item_id)
	if not item:
		raise HTTPException(status_code=422, detail="Objet introuvable")

	# Prix marché à l'achat (relation/marchandage modulé par le stock en rayon de ce produit),
	# calculé avant le décrément du stock — chaque exemplaire au stock restant (`prix_lot`).
	pmin, pmax = prix_achat_lieu(lieu_doc, item, item_id)
	cible = stock_cible_pour(lieu_doc, item)
	prix = prix_lot_achat(relation, item_id, pmin, pmax, int(entry.get("qty", 0)), cible, n)[-1]

	# Poids d'instance tiré dans les bornes du doc (fixe ⇒ sans tirage), contrôlé puis stocké.
	poids_lot = [tirer_poids(item) for _ in range(n)]
	if carried_weight(character) + sum(poids_lot) > charge_max_of(character):
		raise HTTPException(status_code=422, detail="Trop chargé pour porter cet objet"
							if n == 1 else "Trop chargé pour porter ces %d objets" % n)

	purse = debit_character(character, prix)
	if purse is None:
		raise HTTPException(status_code=422, detail="Fonds insuffisants")

	# Décrément du stock du lieu + ajout à l'inventaire. Réf `{item, poids}` pour un doc à
	# fourchette (le poids tiré voyage avec l'exemplaire) ; sinon la réf nue d'avant — poids
	# fixe et objets virtuels du scriptorium gardent exactement leur forme.
	entry["qty"] = int(entry.get("qty", 0)) - n
	lieu_doc["stock_vente"] = [e for e in stock_vente if int(e.get("qty", 0)) > 0]
	pmin, pmax = poids_bounds(item)
	character.setdefault("inventaire", []).extend(
		{"item": item_id, "poids": poids} if pmax > pmin else item_id for poids in poids_lot)

	# Marchand employé d'une propriété : le prix va dans SA caisse (le propriétaire la relève).
	atelier = proprietes.est_atelier(lieu_doc)
	if atelier:
		proprietes.encaisser(lieu_doc, prix)

	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	if atelier:
		# Tick d'atelier SANS approvisionnement gratuit, sur le flux de SA propriété — jamais
		# celui de la ville (utils/proprietes.produire).
		prop = get_doc(lieu_doc.get("propriete", "")) or {}
		flux = proprietes.flux_propriete(prop) if prop else None
		proprietes.produire(lieu_doc, flux, 1, proprietes.catalogue(get_doc))
	else:
		# Tick marché à l'achat aussi (approvisionnement + production + écoulement PNJ), comme à
		# la vente et à l'entrée du lieu — l'achat vient de retirer du stock à reconstituer. Un
		# scriptorium y ajoute son petit lot de recettes virtuelles (sort/recette/carte).
		cite_id = lieu_doc.get("lieu_parent")
		flux = flux_cite(get_doc(cite_id) if cite_id else None)
		tick_atelier(lieu_doc, scriptorium.recettes_effectives(lieu_doc, find_docs, get_doc, save_doc), flux)
	save_doc(lieu_doc)  # best-effort : décrément du stock monde (et caisse d'un atelier)
	persister_flux(flux, save_doc)

	payload = _inventory_payload(character)
	_appliquer_fidelite(character, relation, payload, n)
	payload["purse"] = purse
	payload["vendables"] = _marchand_vendables(character, lieu_doc, relation, recrutement.porteurs_effectifs(character, get_doc))
	payload["achetables"] = resolve_stock_vente(lieu_doc, relation)
	payload["achete"] = {"nom": item.get("nom"), "prix": cuivre_to_purse(prix), "quantite": n}
	# Un grimoire acheté ouvre son sort à l'apprentissage (`grimoire_ok`) : sans ce bloc,
	# « 📖 Apprendre » resterait grisé jusqu'au prochain /play.
	payload["fiche"] = _fiche_payload(character)
	payload["relation"] = relation_value(relation)
	return payload


@user_router.post("/marchander")
async def marchander_item(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Tente un marchandage explicite sur un objet (sens "vente" ou "achat"). Jet Cha
	joueur vs Cha marchand + bonus de relation. Réussite → persiste le prix négocié pour
	cet objet. Crit réussite (roll ≤ MAX) → +1 relation ; crit échec (roll ≥ MIN) →
	−1 relation ET blocage du marchandage pendant MARCHANDAGE_BLOCAGE_SECONDES. Ne touche
	ni l'inventaire ni la bourse (le prix s'applique à la prochaine vente/achat)."""
	# Le porteur peut être un compagnon (marchandage d'un objet du groupe) ; le principal
	# reste celui qui négocie et dont dépend la relation au marchand.
	porteur, principal = _acteur(current_user, body)
	character = principal

	sens = body.get("sens")
	if sens not in ("vente", "achat"):
		raise HTTPException(status_code=422, detail="Sens de marchandage invalide")

	lieu_doc = _current_lieu_doc(character) or {}
	_comptoir_ouvert(character, lieu_doc)
	relation = get_relation(character, lieu_doc)
	if relation_value(relation) <= 0:
		raise HTTPException(status_code=403, detail="Ce marchand refuse de traiter avec vous.")

	now = now_epoch()
	if marchandage_bloque(relation, now):
		raise HTTPException(status_code=403, detail="Le marchand refuse de négocier pour l'instant.")

	# Résoudre l'objet et sa fourchette de prix (vente : ref du sac du porteur ; achat : stock du lieu).
	item_id = body.get("item_id")
	if sens == "vente":
		if proprietes.vend_au_proprietaire(character, lieu_doc, get_doc):
			raise HTTPException(status_code=403, detail="Vos affaires avec lui se règlent au 📦 Coffre.")
		if est_negociant(lieu_doc):
			raise HTTPException(status_code=403,
								detail="Le négociant ne marchande pas : sa commission suit votre relation.")
		refs, _ref_c, refus = contenants.sac_vise(porteur, body.get("index_contenant"),
												  body.get("item_id_contenant"), get_doc, now)
		if refus:
			raise HTTPException(status_code=refus[0], detail=refus[1])
		ref = _find_ref(refs, body.get("index"), item_id)
		if ref is None:
			raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")
		if ref_gardee(ref):
			raise HTTPException(status_code=409, detail=REFUS_GARDE)
		item = resolve_item_ref(ref)
		if not item or not lieu_buys(lieu_doc, item):
			raise HTTPException(status_code=422, detail="Le marchand n'achète pas cet objet")
		item_id = item.get("item") or item.get("_id")
		pmin, pmax, _ = params_vente_lieu(lieu_doc, item, item_id, ref)
	else:  # achat
		entry = next((e for e in lieu_doc.get("stock_vente", [])
					  if e.get("item_id") == item_id and int(e.get("qty", 0)) > 0), None)
		if entry is None:
			raise HTTPException(status_code=422, detail="Objet indisponible à la vente ici")
		item = resolve_item_ref(item_id)
		if not item:
			raise HTTPException(status_code=422, detail="Objet introuvable")
		pmin, pmax = prix_achat_lieu(lieu_doc, item, item_id)

	seuil_bonus = _relation_seuil_bonus(relation_value(relation))
	nego, nego_cha, nego_compagnon = _negociateur(character)
	deal = marchander(pmin, pmax, nego_cha, merchant_cha(lieu_doc), sens, seuil_bonus)
	issue = appliquer_marchandage(relation, item_id, sens, deal, now)

	if save_doc(relation) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	return {
		"sens": sens,
		"deal": deal,
		"crit": issue["crit"],
		"relation": issue["relation"],
		"prix_negocie": cuivre_to_purse(issue["prix_negocie"]) if issue["prix_negocie"] is not None else None,
		"bloque_jusqu": issue["bloque_jusqu"],
		"now": now,
		# Une règle invisible n'existe pas : quand c'est un compagnon qui a parlé, le toast
		# doit le NOMMER. Cas nominal (le joueur négocie lui-même) → `compagnon: False`, le
		# client se tait plutôt que de commenter chaque marchandage.
		"negociateur": {
			"nom": nego.get("prenom") or nego.get("nom") or "Un compagnon",
			"cha": nego_cha,
			"compagnon": nego_compagnon,
		},
		# ⚠️ `porteurs_effectifs` comme les 3 autres endpoints du marchand : avec
		# `groupe_effectif`, les objets portés par une MONTURE disparaissaient de la liste
		# de vente juste après un marchandage.
		"vendables": _marchand_vendables(character, lieu_doc, relation,
										 recrutement.porteurs_effectifs(character, get_doc)),
		"achetables": resolve_stock_vente(lieu_doc, relation),
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		# ⚠️ Recalculé SEULEMENT sur un crit, comme `_appliquer_fidelite` : seul le critique
		# fait bouger la cote (±1) et le blocage, les deux champs que ce payload publie. Une
		# réussite simple ne touche que `prix_negocies`, qui n'y figure pas et repart déjà
		# via `vendables`/`achetables`. Côté client, `Array.isArray(null)` est faux ⇒ pas de
		# rendu — et ce payload relit tous les docs relation + lieu.
		"relations_lieux": relations_lieux_payload(character) if issue["crit"] else None,
	}


@user_router.post("/spend_xp_vocation")
def spend_xp_vocation(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(default={}),
):
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")

	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)

	voc = character.get("voc", "")
	vocations_niveaux = character.get("vocations_niveaux", {})
	voc_niveau = vocations_niveaux.get(voc, 0)
	cout = (voc_niveau + 1) * character_stats.XP_VOC_COEFF

	# Plafond AVANT le contrôle des points : au maximum, rien ne se dépense (le bouton de la
	# fiche est masqué, cette garde arrête l'appel forgé). Lu via le module : variable de monde.
	voc_max = character_stats.VOC_NIVEAU_MAX
	if voc_niveau >= voc_max:
		raise HTTPException(status_code=422, detail=f"Niveau de vocation maximal atteint ({voc_max})")

	attribute_points = character.get("attribute_points", 0)
	if attribute_points < cout:
		raise HTTPException(status_code=422, detail=f"Points insuffisants (besoin {cout}, disponible {attribute_points})")

	# Palier : au moins VOC_TALENTS_MIN talents du niveau courant appris (utils/palier_vocation.py).
	motif = palier_vocation.motif_refus(palier_vocation.etat_palier(character, find_docs, get_doc("rules:vocations")))
	if motif:
		raise HTTPException(status_code=422, detail=motif)

	vocations_niveaux[voc] = voc_niveau + 1
	character["vocations_niveaux"] = vocations_niveaux
	character["attribute_points"] = attribute_points - cout
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	return {
		"attribute_points": character["attribute_points"],
		"voc_niveau":    voc_niveau + 1,
		"voc_niveau_max": voc_max,
		"xp_cout_next":  (voc_niveau + 2) * character_stats.XP_VOC_COEFF,
		# Le niveau débloque des compétences / sorts : « 📖 Apprendre » se resynchronise (§10).
		"fiche": _fiche_payload(character),
	}


def _acteur_vocation(current_user, body: dict) -> dict:
	"""Porteur d'une action de changement de vocation : principal ou compagnon RECRUTÉ
	(chokepoint `_acteur`). ⚠️ Ni clone (sa progression est celle de son joueur), ni monture."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character, _principal = _acteur(current_user, body)
	_refuser_clone(character)
	if str(character.get("_id", "")).startswith("monture:"):
		raise HTTPException(status_code=403, detail="Une monture n'a pas de vocation.")
	return character


def _vocation_payload(character: dict) -> dict:
	"""État de l'écran « Changer de vocation » : vocation courante, accessibles et leur prix."""
	rules_vocations = get_doc("rules:vocations")
	rules_transitions = get_doc(vocations_util.TRANSITIONS_DOC_ID)
	return {
		"voc": character.get("voc", ""),
		"voc_niveau": vocations_util.niveau_courant(character),
		"attribute_points": character.get("attribute_points", 0),
		"options": vocations_util.options(character, rules_vocations, rules_transitions),
	}


@user_router.post("/vocation/options")
def vocation_options(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(default={}),
):
	"""Vocations accessibles depuis celle du porteur (`compagnon_id` via `_actionBody`)."""
	return _vocation_payload(_acteur_vocation(current_user, body))


@user_router.post("/changer_vocation")
def changer_vocation(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(default={}),
):
	"""Change la vocation du porteur (`vocation` = id visé). Règles et prix : utils/vocations.py.
	Rien ne se perd (sorts, compétences, niveaux) ; on repart aspirant dans la nouvelle voie.
	Renvoie la fiche recalculée (§10) — « 📖 Apprendre » change avec la vocation."""
	character = _acteur_vocation(current_user, body)
	rules_vocations = get_doc("rules:vocations")
	rules_transitions = get_doc(vocations_util.TRANSITIONS_DOC_ID)
	cible = (body or {}).get("vocation")
	motif = vocations_util.refus(character, cible, rules_vocations, rules_transitions)
	if motif:
		raise HTTPException(status_code=motif[0], detail=motif[1])
	recap = vocations_util.appliquer_changement(character, cible, rules_vocations, rules_transitions)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return {
		**recap,
		"voc": character["voc"],
		"voc_niveau": vocations_util.niveau_courant(character),
		"attribute_points": character["attribute_points"],
		"specialite": character.get("specialite"),
		"fiche": _fiche_payload(character),
	}


@user_router.post("/journal")
def ecrire_journal(
	current_user: Annotated[User, Depends(get_current_user)],
	body: dict = Body(...),
):
	"""Consigne une entrée dans le carnet du personnage (onglet 📖).

	⚠️ Le carnet appartient au PRINCIPAL et à lui seul — pas de `_acteur` ici, contrairement
	aux autres actions de fiche : l'onglet est `tab-principal-only` (un compagnon n'a ni
	quêtes, ni relations marchandes, ni journal), et l'on écrit son journal avec SA propre
	plume, jamais avec celle d'un compagnon.

	⚠️ Exige papier + encre + plume et DÉPENSE le papier et l'encre — la plume est un `outil`,
	elle sert et ressert. C'est la règle du tableau d'information de l'auberge, réutilisée
	telle quelle (`utils/auberge.py`) : deux règles d'écriture divergentes seraient un défaut.

	⚠️ MÊME SÉQUENCE que `consommer` / `lancer_sort` / `poser_annonce` : contrôle du texte
	AVANT la dépense (une saisie vide ne coûte pas une feuille), retrait en MÉMOIRE, puis un
	seul `save_doc`. Un échec laisse donc le sac intact en base."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")

	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")

	manquantes = auberge.fournitures_manquantes(get_doc, [character])
	if manquantes:
		libelles = {"papier": "du papier", "encre": "de l'encre",
					"plume_a_ecrire": "une plume à écrire"}
		raise HTTPException(
			status_code=422,
			detail="Il vous manque " + ", ".join(libelles.get(m, m) for m in manquantes) + ".")

	texte = auberge.nettoyer_texte(body.get("texte"), journal_util.longueur_max())
	if not texte:
		raise HTTPException(status_code=422, detail="Une page blanche ne s'écrit pas.")

	retire, _ = auberge.retirer_fournitures(get_doc, character)
	if not retire:
		# Le contrôle vient de passer : on ne tombe ici qu'en cas de course entre deux
		# écritures. Mieux vaut un refus qu'une entrée gratuite.
		raise HTTPException(status_code=409, detail="Vos fournitures viennent de vous manquer.")

	# Le lieu est consigné sous son LIBELLÉ : les docs `lieu:*` sont les plus gros du jeu et
	# hors du cache de requête — le résoudre au rendu coûterait une lecture par entrée
	# affichée (même dénormalisation qu'`auteur_nom` sur un message de taverne).
	lieu_id = character.get("lieu", "")
	journal_util.nouvelle_entree(character, texte,
								 lieu_label(get_doc(lieu_id), lieu_id) if lieu_id else "")

	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

	payload = journal_util.journal_payload(character, get_doc)
	payload["consomme"] = list(auberge.FOURNITURES_CONSOMMEES)
	# ⚠️ Le SAC vient de changer (Convention §10) : sans ce bloc, l'onglet 🎒 resterait figé
	# sur l'inventaire du dernier chargement de /play et le joueur y verrait encore sa feuille.
	payload["inventaire_payload"] = _inventory_payload(character)
	return payload
