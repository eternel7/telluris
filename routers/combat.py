import os
import random
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
import threading
from db.config import get_doc, save_doc, find_docs
from utils import pouvoirs_objets
from utils.auth import get_current_user
from utils.characters import get_selected_character, carried_weight, charge_max_of, resolve_item_ref, item_ref_weight, item_ref_id
from utils import contenants
from utils import pieges_exploration
from utils.consommables import liste_consommables_combat
from utils.sorts import (
    normaliser_sort, sort_utilisable_combat, composants_etat, effets_effectifs,
    liste_sorts_payload, doc_effectif,
)
from utils.competences import (
    normaliser_competence, competence_utilisable_combat, liste_competences_payload,
    furtivite_passive, exigence_remplie,
)
from utils import exigence_caract
from routers.user import _take_ref
from utils.zones import (
    load_zone_defs_for_lieu, compute_zone_intensity, resolve_profil_weights,
    especes_rencontrables,
    terrain_tags_actifs,
    peupler_lieu, cles_actives,
)
from utils import focalisation
from utils import traversee
from utils import recrutement
from utils import montures
from utils import escorte
from utils import sorts as sorts_util
from utils import competences as competences_util
from utils import slots_actions
from utils.combat import (
    BATTLE_MAPS, instantiate_monsters, instantiate_rencontre, instantiate_groupes, create_combat_doc, build_monster_snapshot,
    resolve_first_turns, resolve_action, finalize_combat, select_battle_map, combat_sur_place,
    verser_butin_au_sol, cle_butin, etat_charge_snapshot, bloc_charge_snapshot,
    changer_d_etage, ajouter_proteges, annoter_passages, vue_client, caracts_effectives, ref_de_butin,
)
from utils import donjon
from utils import tresor as tresor_util
from utils.lieux import connexions_du_lieu, lieu_est_ville_image
from utils.characters import lieu_label
from utils import chasse
from utils import apport
from utils import xp_monstre
from utils import composition_rencontre
from utils import bruit as bruit_util
from models import character_stats

combat_router = APIRouter()

TOWNS_IMAGES_PATH = "templates/resources/towns"
# TOWN_PROFIL_NIVEAU_MAX : variable de monde (rules:world_variables), lue via
# character_stats.TOWN_PROFIL_NIVEAU_MAX pour rester vivante après un reload.


def _is_town_lieu(lieu: dict | None) -> bool:
    """Le lieu est-il associé à une image du dossier TOWNS ?"""
    return lieu_est_ville_image(lieu)


def _active_zone_placements(lieu: dict, character: dict) -> tuple[list, dict]:
    """Placements de zone actifs (intensité > 0) à la position du personnage, ET les
    zone-defs chargées pour les résoudre.

    On renvoie les placements eux-mêmes (pas seulement les ids de def) pour pouvoir
    lire un éventuel `profil_weights` propre à l'instance de zone ; et les defs, que
    l'appelant relirait sinon en base pour rien (`terrain_tags` du décor).
    """
    placements = lieu.get("zone_influences", [])
    if not placements:
        return [], {}
    pos = character.get("position", {})
    px, py = pos.get("x", 0), pos.get("y", 0)
    zone_defs = load_zone_defs_for_lieu(lieu, get_doc)
    actifs = []
    for placement in placements:
        zone_def = zone_defs.get(placement.get("zone"))
        if zone_def and compute_zone_intensity(px, py, placement, zone_def) > 0.0:
            actifs.append(placement)
    return actifs, zone_defs


def _actor_character_id(combat_doc: dict) -> str:
    """Doc personnage de l'ACTEUR COURANT du combat : le `character_id` porté par le
    snapshot du joueur dont c'est le tour (un compagnon boit SES potions, lance SES
    sorts). Repli sur le personnage principal (tour d'un monstre, doc en vol)."""
    ordre = combat_doc.get("ordre_initiative", [])
    idx = combat_doc.get("acteur_courant_index", 0)
    actor_id = ordre[idx] if 0 <= idx < len(ordre) else None
    if actor_id and str(actor_id).startswith("joueur_"):
        for j in combat_doc.get("joueurs", []):
            if j.get("id") == actor_id and j.get("character_id"):
                return j["character_id"]
    return combat_doc["character_id"]


class StartCombatRequest(BaseModel):
    tags: list[str] = []
    intensite: float = 0.5
    modificateurs: dict = {}


class LootAttribution(BaseModel):
    monstre_id: str
    # Clé de LIGNE du butin (`utils.combat.cle_butin`) : un humanoïde donne sa carcasse ET ses
    # objets équipés, plusieurs lignes par monstre. Absente (ancien client) ⇒ `monstre_id`.
    cle: str | None = None
    beneficiaire_id: str  # character_id d'un membre du combat (character:* ou aventurier:*)
    # Destinataire = un CONTENANT du sac de ce bénéficiaire (utils/contenants.py) : la ligne y
    # est rangée et ne pèse rien pour lui ; seule la capacité du contenant borne.
    contenant_index: int | None = None
    contenant_item_id: str | None = None


class ActionRequest(BaseModel):
    type: str
    cible_id: str | None = None
    dx: int | None = None
    dy: int | None = None
    sens: int | None = None
    mode: str | None = None
    # Action « consommer » : adressage de l'item du sac par index vérifié item_id.
    index: int | None = None
    item_id: str | None = None
    # Action « sort » : id du sort + composants à engager (ids item, re-vérifiés serveur).
    sort_id: str | None = None
    composants: list[str] = []
    # Action « competence » : id de la compétence active (re-vérifiée serveur).
    competence_id: str | None = None
    # Action « emprunter » (donjon à étages) : répartition du butin de l'étage vidé qu'on
    # quitte. Absent = pas encore décidé (le moteur renvoie les carcasses sans bouger).
    attributions: list[LootAttribution] | None = None
    # PIÈGES : « desamorcer » vise `piege_id` ; « poser_piege » pose `competence_id` (bloc
    # `pose_piege`) sur la case (`x`, `y`).
    piege_id: str | None = None
    x: int | None = None
    y: int | None = None


class CollectLootRequest(BaseModel):
    # Répartition du butin entre les membres du groupe : chaque carcasse va au sac du
    # bénéficiaire choisi (borné par SA charge). `monstre_ids` = repli legacy → tout au
    # principal (compat clients/appels antérieurs à la répartition).
    attributions: list[LootAttribution] = []
    monstre_ids: list[str] = []


# Les endpoints de ce routeur sont des `def` (threadpool) : un combat n'appartient qu'à un
# joueur, il n'a pas à attendre ceux des autres. Cf. telluris-db § Endpoints hors de la boucle.
#
# ⚠️ Le démarrage est « chercher un combat actif, sinon en créer un » : deux requêtes du même
# joueur en parallèle en créeraient DEUX. Les démarrages passent donc l'un après l'autre
# (ils sont rares et brefs) ; actions et butin, eux, sont protégés par le `_rev` du combat.
_VERROU_DEMARRAGE = threading.Lock()


@combat_router.post("/combat/start")
def start_combat(
    body: StartCombatRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    with _VERROU_DEMARRAGE:
        return _demarrer_combat(body, current_user)


def _demarrer_combat(body: StartCombatRequest, current_user: dict):
    if not current_user:
        raise HTTPException(status_code=401, detail="Non authentifié")

    character = get_selected_character(current_user)
    if not character:
        raise HTTPException(status_code=404, detail="Personnage introuvable")

    # Anti-doublon : si un combat est déjà actif pour ce personnage, le reprendre.
    existing = find_docs({"type": "combat", "user_id": current_user["_id"]}) or []
    for c in existing:
        if c.get("character_id") == character["_id"] and c.get("status") == "active":
            return {"combat_id": c["_id"]}

    especes_all = find_docs({"type": "espece"}) or []
    profils_all = find_docs({"type": "profil"}) or []
    if not especes_all:
        raise HTTPException(status_code=500, detail="Aucune espèce en base")

    depart_lieu = get_doc(character.get("lieu")) if character.get("lieu") else None
    # EN MER (utils/traversee.py) : la carte de mer est nue — la route porte la zone de danger
    # du segment courant et ses rencontres. On lit donc la carte « vue depuis le navire » ;
    # tout le reste de cet endpoint l'ignore (même pool, même décor par terrain_tags).
    if traversee.en_mer(character):
        route = get_doc(character["traversee"].get("route", ""))
        if traversee.est_route(route):
            depart_lieu = traversee.lieu_en_mer(
                depart_lieu, route, int(character["traversee"].get("etape", 0)))

    # Contenu EFFECTIF (défauts des zones + compléments + placements − exclusions) : copie
    # jamais sauvée (`zones.peupler_lieu`).
    depart_lieu = peupler_lieu(depart_lieu, get_doc)
    # Espèces rencontrables = celles du lieu dont une zone concernée est active à la
    # position du personnage (rencontres: [{espece, zones:[clé de localisation]}]).
    active_placements, zone_defs = (
        _active_zone_placements(depart_lieu, character) if depart_lieu else ([], {})
    )
    actives = cles_actives(active_placements)
    espece_ids = especes_rencontrables(depart_lieu, actives)
    pool_especes = [e for e in especes_all if e["_id"] in espece_ids]
    # ÉPREUVE DE RANG : dans le 3×3 de l'élite traquée, la rencontre est GARANTIE — le pool se
    # réduit à son espèce (même si la case praticable retenue sort de ses zones) et l'opposition
    # de base à un seul monstre, que `chasse.marquer_elites` promeut plus bas. Sans quoi l'élite
    # ne sortait qu'au gré du tirage, entre des bêtes bien pires qu'elle (`chasse.epreuve_rang_ici`).
    epreuve = chasse.epreuve_rang_ici(character, depart_lieu["_id"]) if depart_lieu else None
    if epreuve:
        cible_epreuve = (epreuve.get("objectif") or {}).get("cible")
        pool_epreuve = [e for e in especes_all if e["_id"] == cible_epreuve]
        if pool_epreuve:
            pool_especes = pool_epreuve
        else:
            epreuve = None
    # APPORT SITUÉ à rencontre garantie (la Bête de Maëlys) : dans le 3×3 de la carte 🗺️, la
    # cible et ses seuls accompagnants écrits (`apport.rencontre_situee_ici`), jamais le reste
    # du pool de la zone. L'épreuve de rang garde la priorité. Cible absente du bestiaire ⇒
    # rencontre ordinaire.
    situee, cible_situee, accompagnants_situes, nb_situes = None, None, [], 0
    if depart_lieu and not epreuve:
        situee = apport.rencontre_situee_ici(character, depart_lieu["_id"])
        if situee:
            rencontre = situee["localisation"]["rencontre"]
            par_id = {e["_id"]: e for e in especes_all}
            cible_situee = par_id.get(rencontre["espece"])
            accompagnants_situes = [par_id[e] for e in rencontre["accompagnants"] if e in par_id]
            nb_situes = rencontre["nb_accompagnants"] if accompagnants_situes else 0
            if cible_situee:
                pool_especes = [cible_situee] + accompagnants_situes
            else:
                situee = None

    # Aucune espèce associée aux zones actives → pas de combat.
    if not pool_especes:
        return {"combat_id": None}

    # Dans une ville (image TOWNS) : profils de niveau 1 à 2 max.
    profils = profils_all
    if _is_town_lieu(depart_lieu):
        profils = [p for p in profils_all if p.get("niveau", 1) <= character_stats.TOWN_PROFIL_NIVEAU_MAX]

    # Distribution de grades (profils) : override des zones actives, sinon défaut lieu.
    profil_weights = resolve_profil_weights(active_placements, depart_lieu or {})

    # Compagnons recrutés : ils entrent en combat avec le joueur — l'opposition est
    # relevée d'un monstre par tranche de 2 compagnons (à équilibrer en jeu).
    compagnons = recrutement.groupe_effectif(character, get_doc)
    # Les montures suivent le groupe sur la carte mais ne combattent pas : elles ne
    # relèvent donc PAS l'opposition (ce serait punir le joueur d'emmener son barda).
    montures_groupe = montures.montures_effectives(character, get_doc)
    # Les personnes ESCORTÉES suivent aussi le groupe, et pour la même raison ne relèvent pas
    # l'opposition : accepter de protéger quelqu'un ne doit pas rendre les rencontres plus
    # dures — c'est déjà une cible de plus à couvrir.
    proteges_groupe = escorte.proteges_effectifs(character, get_doc)
    # ÉPREUVE DE RANG : un seul monstre (l'élite), relevé d'un par paire de compagnons. Hors
    # épreuve, l'effectif sort du BUDGET de menace (`instantiate_groupes`) : chaque compagnon
    # l'élargit de `RENCONTRE_BUDGET_COMPAGNON`.
    nb_monstres = 1 + len(compagnons) // 2
    budget = (character_stats.RENCONTRE_BUDGET * max(0.0, float(body.intensite or 0))
              * (1 + character_stats.RENCONTRE_BUDGET_COMPAGNON * len(compagnons)))
    # BRUIT du groupe (`utils/bruit.py`) : position dans la fourchette d'effectif et chance du
    # second groupe, en zone de nature seulement (ni ville, ni mer). Les montures et les escortés
    # y comptent — ils ne relèvent toujours PAS le budget (les grades).
    bruit = None
    # Carte de ville : hors des remparts (case dont une zone active a des rencontres, le pool
    # `espece_ids` ci-dessus), le bruit joue aussi (Auteur, 11/12).
    if bruit_util.s_applique(depart_lieu, en_mer=traversee.en_mer(character),
                             est_ville=_is_town_lieu(depart_lieu), rencontres_ici=bool(espece_ids)):
        bruit = bruit_util.mesurer(
            character, compagnons, montures_groupe, proteges_groupe, carried_weight,
            lambda p: montures.charge_max_porteur(p, get_doc))["points"]
    # Espèces déjà filtrées par zone → pas de re-filtrage par tags (zone_tags vide).
    # Focalisation : l'espèce ciblée pèse plus lourd dans le tirage (si présente au pool).
    if situee:
        monstres = instantiate_rencontre(
            cible_situee, accompagnants_situes, profils,
            nb_situes + (len(compagnons) // 2 if accompagnants_situes else 0),
            profil_weights=profil_weights,
        )
    elif epreuve:
        monstres = instantiate_monsters(
            pool_especes, profils, nb_monstres, [], profil_weights=profil_weights,
            espece_weights=focalisation.espece_weights_focus(character, get_doc),
        )
    else:
        monstres = instantiate_groupes(
            pool_especes, profils, budget,
            lambda e, p: xp_monstre.potentiel_specimen(e["_id"], (p or {}).get("_id"), get_doc),
            profil_weights=profil_weights,
            espece_weights=focalisation.espece_weights_focus(character, get_doc),
            affinites=get_doc(composition_rencontre.DOC_ID),
            # Fourchette d'effectif (`espece.effectif`) : un spécimen de plus par paire — sauf
            # avec le bruit, qui place l'effectif dans la fourchette.
            compagnons=len(compagnons),
            bruit=bruit,
        )
    if not monstres:
        return {"combat_id": None}

    # Quêtes de « chasse » : si un combat tire NATURELLEMENT l'espèce cible dans ce lieu, UN
    # monstre de cette espèce est promu en élite — on lui applique le profil déjà résolu à la
    # génération (pas de re-résolution ici). Hors épreuve de rang (pool réduit plus haut), on ne
    # force PAS l'espèce à apparaître : si elle n'est pas au pool, rien n'est marqué. La variante « rang » (comptoir) porte une narration
    # pré-combat, affichée en overlay au chargement du combat. Toute la règle (chasses encore à
    # faire, une bête par contrat, partage en dernier recours) vit dans `chasse.marquer_elites`,
    # pur et testable.
    chasse_narration = None
    if depart_lieu:
        chasse_narration = chasse.marquer_elites(
            character, monstres, depart_lieu["_id"], pool_especes,
            get_doc, build_monster_snapshot,
        )

    # Sélection pondérée d'une battle map (lieu) selon le TERRAIN des zones actives.
    # ⚠️ Surtout pas `body.tags` : pour un événement `combat` ce sont des noms de
    # créatures (loup, brigand…), qui ne recoupent jamais un tag de carte — le tirage
    # devenait uniforme et la mine sortait en pleine forêt. Le terrain est dérivé ICI,
    # côté serveur, plutôt que renvoyé par le client : même information, sans confiance.
    terrain = terrain_tags_actifs(active_placements, zone_defs)
    battle_map = select_battle_map(terrain, depart_lieu, en_mer=traversee.en_mer(character))
    map_image = battle_map.get("image") if battle_map else random.choice(BATTLE_MAPS)
    # Furtivité passive à l'entrée en combat : conditions de terrain évaluées contre les
    # tags de la battle map ∪ tags de zone (ex. Furtivité sylvestre du forestier en forêt).
    map_tags = set((battle_map or {}).get("tags", [])) | set(terrain)
    furtivite = furtivite_passive(character, get_doc, map_tags)
    # Le combat référence le lieu battle map (cells non dupliqué) ; repli grille ouverte.
    combat_doc = create_combat_doc(character, monstres, body.tags, map_image,
                                   battle_map=battle_map, furtivite_initiale=furtivite,
                                   compagnons=compagnons, montures=montures_groupe,
                                   proteges=proteges_groupe,
                                   # Combat sur la carte du lieu : le groupe est là où il se tenait.
                                   point_apparition=character.get("position") if combat_sur_place(depart_lieu) else None,
                                   # … et parmi les pièges qu'il y a laissés ou repérés.
                                   pieges_du_lieu=pieges_exploration.pour_combat(
                                       character, depart_lieu, connexions_du_lieu(depart_lieu["_id"]))
                                   if combat_sur_place(depart_lieu) else None)
    if chasse_narration:
        combat_doc["chasse_narration"] = chasse_narration
    resolve_first_turns(combat_doc)  # no-op if player goes first
    # Cas limite : les monstres terminent déjà le combat au 1er tour.
    if combat_doc["status"] != "active":
        finalize_combat(combat_doc)
    save_doc(combat_doc)

    return {"combat_id": combat_doc["_id"]}


@combat_router.get("/combat/{combat_id}")
def get_combat(
    combat_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Non authentifié")

    combat_doc = get_doc(combat_id)
    if not combat_doc or combat_doc.get("type") != "combat":
        raise HTTPException(status_code=404, detail="Combat introuvable")

    if combat_doc["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=403, detail="Accès refusé")

    # ⚠️ `vue_client` et jamais le doc brut : il contient les pièges CACHÉS.
    return vue_client(combat_doc)


@combat_router.get("/combat/{combat_id}/acteur")
def combat_acteur(
    combat_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    """Ressources de l'ACTEUR COURANT (principal ou compagnon) pour le client :
    consommables/sorts/compétences utilisables en combat + épinglés + portrait —
    mêmes helpers que la page /combat, le doc `aventurier:*` étant character-shaped.
    Appelé au changement d'acteur (hook client) pour recharger les sélecteurs."""
    if not current_user:
        raise HTTPException(status_code=401, detail="Non authentifié")

    combat_doc = get_doc(combat_id)
    if not combat_doc or combat_doc.get("type") != "combat":
        raise HTTPException(status_code=404, detail="Combat introuvable")
    if combat_doc["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=403, detail="Accès refusé")

    acteur_id = _actor_character_id(combat_doc)
    doc = get_doc(acteur_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Personnage introuvable")

    # Charge de l'acteur prise sur son SNAPSHOT : en combat le butin ramassé vit là,
    # et c'est lui que le moteur facture. Sans cela, l'étiquette d'une case resterait
    # au tarif d'avant le ramassage pendant que les PM, eux, partiraient au vrai.
    _snap = next((j for j in combat_doc.get("joueurs") or []
                  if j.get("character_id") == acteur_id), None)
    _etat_charge = etat_charge_snapshot(_snap) if _snap else None
    _caracts_snap = caracts_effectives(_snap) if _snap else None

    return {
        "character_id": acteur_id,
        "nom": doc.get("nom", ""),
        "prenom": doc.get("prenom", ""),
        "image": doc.get("image", ""),
        "consommables": liste_consommables_combat(doc, resolve_item_ref),
        # Charge → canalisation, resynchronisée à chaque changement d'acteur : chaque
        # membre du groupe porte SON sac, donc son propre palier.
        "charge_magie": bloc_charge_snapshot(_snap) if _snap else None,
        "sorts": liste_sorts_payload(doc, get_doc, "combat", _etat_charge, _caracts_snap),
        "competences": liste_competences_payload(doc, get_doc, "combat", _etat_charge, _caracts_snap),
        # Compétences de PIÈGES de cet acteur (cases 🔎 / 🛠 / pose ; item requis, stock au sac).
        "actions_pieges": competences_util.actions_pieges_payload(doc, get_doc),
        # Barre d'action : les slots appartiennent à l'ACTEUR — chaque membre du groupe
        # a sa propre disposition, rechargée à chaque changement de tour.
        "slots": slots_actions.slots_payload(doc, get_doc),
        "slots_max": slots_actions.slots_max(),
    }


@combat_router.post("/combat/{combat_id}/collect")
def collect_loot(
    combat_id: str,
    body: CollectLootRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    """Ramasse à la victoire le butin — carcasses et objets équipés des humanoïdes, une
    ligne chacun (clé `cle`) —, réparti entre les membres du groupe.

    Le butin n'est jamais ajouté automatiquement : le client envoie des `attributions`
    `{monstre_id, beneficiaire_id}` (repli legacy `monstre_ids` → tout au principal).
    Chaque carcasse rejoint l'inventaire de SON bénéficiaire sous forme de référence
    {item, poids} (poids d'instance tiré au butin), borné par la charge max de ce membre.
    ⚠️ Ce que personne n'emporte n'est PAS perdu : il tombe au SOL du principal
    (`verser_butin_au_sol`), où une carcasse trop lourde redevient débitable (🪓) puis
    emportable morceau par morceau — jusqu'au premier pas, qui vide le sol.
    La garde d'idempotence `butin_collectes[combat_id]` (sur le principal) mémorise ce qui
    est SORTI du butin, sac ou sol → une reprise après échec partiel ne peut jamais le
    dupliquer.
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Non authentifié")

    combat_doc = get_doc(combat_id)
    if not combat_doc or combat_doc.get("type") != "combat":
        raise HTTPException(status_code=404, detail="Combat introuvable")
    if combat_doc["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=403, detail="Accès refusé")
    if combat_doc.get("status") != "victoire":
        raise HTTPException(status_code=400, detail="Butin disponible uniquement après une victoire.")

    character = get_doc(combat_doc["character_id"])
    if not character:
        raise HTTPException(status_code=404, detail="Personnage introuvable")
    principal_id = character["_id"]

    dispo = {cle_butin(d): d for d in combat_doc.get("butin_disponible", [])}
    # Bénéficiaires légitimes = les membres qui ont combattu (source de vérité : joueurs[]).
    # Une monture VIVANTE en est un — c'est même le meilleur porteur du groupe ; une
    # monture MORTE non : elle a quitté le troupeau, lui attribuer une carcasse la ferait
    # disparaître dans un doc que plus personne ne lit.
    # ⚠️ Une personne ESCORTÉE n'en est JAMAIS un, vivante ou non : elle n'est pas une
    # porteuse (absente de `porteurs_effectifs`), on ne lui transfère rien, et son doc quitte
    # le jeu à la dépose — la carcasse partirait avec elle.
    snap_par_cid = {
        j["character_id"]: j
        for j in combat_doc.get("joueurs", [])
        if j.get("character_id") and not j.get("morte") and not j.get("est_protege")
    }

    guard = character.get("butin_collectes", {})
    if not isinstance(guard, dict):
        guard = {}
    deja = set(guard.get(combat_id, []))

    # Repli legacy : une liste de monstre_ids nus → tout au principal.
    attributions = body.attributions or [
        LootAttribution(monstre_id=mid, beneficiaire_id=principal_id)
        for mid in (body.monstre_ids or [])
    ]

    # Regroupement par bénéficiaire ; carcasses non proposées / déjà encaissées ignorées.
    # Une attribution à un CONTENANT de ce bénéficiaire part dans `par_contenant`, clé
    # (cid, index, item_id) : elle ne charge pas son sac.
    par_benef: dict[str, list[str]] = {}
    par_contenant: dict[tuple, list[str]] = {}
    for a in attributions:
        cle = a.cle or a.monstre_id
        if cle not in dispo or cle in deja:
            continue
        if a.beneficiaire_id not in snap_par_cid:
            raise HTTPException(status_code=422, detail="Bénéficiaire hors du groupe de combat.")
        if a.contenant_index is not None or a.contenant_item_id:
            par_contenant.setdefault(
                (a.beneficiaire_id, a.contenant_index, a.contenant_item_id), []).append(cle)
        else:
            par_benef.setdefault(a.beneficiaire_id, []).append(cle)

    # Docs des bénéficiaires : le principal est déjà chargé (ne pas le re-fetcher → éviter
    # deux versions du même doc / conflit _rev).
    docs: dict[str, dict] = {principal_id: character}
    for cid in list(par_benef) + [k[0] for k in par_contenant]:
        if cid not in docs:
            d = get_doc(cid)
            if not d:
                raise HTTPException(status_code=404, detail="Bénéficiaire introuvable.")
            docs[cid] = d

    # Contenants : localisés, capacité CUMULÉE par contenant, aucun contenant dedans — refus
    # global, comme la surcharge. Deux clés peuvent viser le même contenant (index désaligné) :
    # on regroupe par position réelle.
    vers_contenant: dict[tuple, list[str]] = {}
    for (cid, idx_c, iid_c), cles in par_contenant.items():
        pos, _doc_c = contenants.contenant_de(docs[cid], idx_c, iid_c, get_doc)
        if pos is None:
            raise HTTPException(status_code=422, detail="Contenant introuvable dans ce sac.")
        vers_contenant.setdefault((cid, pos), []).extend(cles)
    for (cid, pos), cles in vers_contenant.items():
        ref_c = docs[cid]["inventaire"][pos]
        refs = [ref_de_butin(dispo[c]) for c in cles]
        ok, raison = contenants.peut_recevoir(ref_c, get_doc(item_ref_id(ref_c)), refs, get_doc)
        if not ok:
            raise HTTPException(status_code=422, detail=raison)

    # Contrôle de charge PAR bénéficiaire — refus global (aucune carcasse encaissée) pour
    # que la validation reste atomique. charge_max = celle du snapshot (cohérente avec l'UI).
    for cid, cles in par_benef.items():
        doc = docs[cid]
        add_w = sum(dispo[cle]["poids"] for cle in cles)
        charge_max = snap_par_cid[cid].get("charge_max") or charge_max_of(doc)
        if carried_weight(doc) + add_w > charge_max + 1e-6:
            nom = snap_par_cid[cid].get("nom", "Ce personnage")
            raise HTTPException(status_code=422, detail=f"Charge maximale dépassée pour {nom}.")
        refus = next((r for cle in cles
                      if (r := montures.refus_du_porteur(doc, ref_de_butin(dispo[cle]), get_doc))), "")
        if refus:
            raise HTTPException(status_code=422, detail=refus)

    # Encaissement en mémoire.
    noms = []
    encaisses = set(deja)
    for cid, cles in par_benef.items():
        doc = docs[cid]
        inventaire = doc.get("inventaire", [])
        for cle in cles:
            # Référence {item, poids} : on conserve le poids d'instance tiré au butin.
            inventaire.append(ref_de_butin(dispo[cle]))
            noms.append(dispo[cle]["nom"])
            encaisses.add(cle)
        doc["inventaire"] = inventaire
    for (cid, pos), cles in vers_contenant.items():
        doc = docs[cid]
        for cle in cles:
            ref = ref_de_butin(dispo[cle])
            contenants.deposer(doc, pos, item_ref_id(doc["inventaire"][pos]), ref, get_doc,
                               controler=False)
            noms.append(dispo[cle]["nom"])
            encaisses.add(cle)

    # Ce que PERSONNE n'a emporté tombe au SOL du principal (transitoire, perdu au premier
    # pas) plutôt que de disparaître : une carcasse est indivisible dans l'overlay, mais au
    # sol elle redevient débitable (bouton 🪓 → POST /api/couper, `source:"sol"`) puis
    # emportable morceau par morceau. Le chokepoint écrit AUSSI la garde d'idempotence —
    # « sorti du butin » vaut pour un sac comme pour le sol (cf. `verser_butin_au_sol`).
    # ⚠️ AVANT le `save_doc(character)` autoritatif ci-dessous : c'est lui qui persiste les
    # deux mutations (sac des bénéficiaires et sol du principal) d'un seul geste.
    au_sol = verser_butin_au_sol(character, combat_doc, deja=encaisses)

    # Principal d'abord (il porte la garde) : si le save d'un compagnon échoue ensuite, la
    # garde est déjà posée → au pire une carcasse de compagnon est perdue, jamais dupliquée.
    if save_doc(character) is None:
        raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
    for cid, doc in docs.items():
        if cid == principal_id:
            continue
        if save_doc(doc) is None:
            raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")

    # Best-effort : refléter les carcasses encaissées sur le doc combat (cosmétique,
    # le combat est supprimé au retour sur /play). Non bloquant si la sauvegarde échoue.
    # Seules les clés de CARCASSE (= l'id du monstre) : `loote` ne marque qu'elle.
    for m in combat_doc["monstres"]:
        if m["id"] in encaisses:
            m["loote"] = True
    save_doc(combat_doc)

    par_membre = {cid: round(carried_weight(docs[cid]), 2) for cid in par_benef}
    return {"collected": noms, "au_sol": au_sol, "par_membre": par_membre}


def _passer_a_l_etage(combat_doc: dict, passage: dict) -> None:
    """Charge l'étage au bout de `passage` et y fait passer le combat (mute, sans save).
    Effectif, grades et passages de l'étage : mêmes règles qu'à l'entrée
    (`routers.user._ouvrir_donjon_a_etages`)."""
    donjon_doc = get_doc(combat_doc["etages"].get("donjon"))
    lieu_doc = get_doc(passage.get("vers_lieu"))
    if not donjon_doc or not lieu_doc or not lieu_doc.get("cells"):
        raise HTTPException(status_code=422, detail="Ce passage ne mène nulle part.")
    principal = combat_doc["character_id"]
    membres = [j for j in combat_doc["joueurs"]
               if j.get("jouable", True) and j.get("character_id")]
    nb_compagnons = sum(1 for j in membres if j["character_id"] != principal)
    profils = find_docs({"type": "profil"}) or []
    monstres = donjon.monstres_de_salle(
        donjon_doc, lieu_doc["_id"], profils, nb_compagnons, get_doc, instantiate_monsters)
    # Élite de la commission qui vise CET étage (même règle qu'à l'entrée et qu'en salle gardée).
    principal_doc = get_doc(principal)
    if principal_doc:
        donjon.imposer_elite_commission(
            principal_doc, monstres, lieu_doc["_id"],
            donjon.especes_de_salle(donjon_doc, lieu_doc["_id"], get_doc),
            get_doc, build_monster_snapshot)
    # Trésor tiré à la PREMIÈRE entrée de l'expédition seulement (le moteur garde le coffre).
    tresor = None
    if lieu_doc["_id"] not in (combat_doc["etages"].get("tresors") or {}):
        tresor = tresor_util.preparer_tresor(
            donjon_doc, lieu_doc["_id"], profils, nb_compagnons, get_doc, instantiate_monsters)
    passages = donjon.passages_de_l_etage(
        connexions_du_lieu(lieu_doc["_id"]), lieu_doc["_id"], donjon_doc,
        lambda lid: lieu_label(get_doc(lid), lid))
    bonus = donjon.bonus_furtivite_groupe(
        [get_doc(j["character_id"]) for j in membres],
        lieu_doc.get("tags") or [], furtivite_passive, get_doc)
    # SECOURS : des aventuriers attendus à CET étage y sont retrouvés et entrent dans le combat
    # AVANT le changement d'étage, qui les place et recompose l'initiative. Character d'abord
    # (autoritatif, 409), docs `protege:*` ensuite.
    retrouves = (escorte.rencontres_en_combat(principal_doc, lieu_doc["_id"], get_doc)
                 if principal_doc else [])
    if retrouves:
        if save_doc(principal_doc) is None:
            raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
        for doc in retrouves:
            save_doc(doc)
        ajouter_proteges(combat_doc, retrouves)
    changer_d_etage(combat_doc, lieu_doc, passage.get("vers_pos") or {},
                    monstres, passages, bonus, tresor)


@combat_router.post("/combat/{combat_id}/action")
def combat_action(
    combat_id: str,
    body: ActionRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Non authentifié")

    combat_doc = get_doc(combat_id)
    if not combat_doc or combat_doc.get("type") != "combat":
        raise HTTPException(status_code=404, detail="Combat introuvable")

    if combat_doc["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=403, detail="Accès refusé")

    if combat_doc["status"] != "active":
        raise HTTPException(status_code=400, detail="Ce combat est terminé")

    # Doc personnage de l'ACTEUR COURANT (principal ou compagnon `aventurier:*`) :
    # consommer/sort/compétence lisent et mutent le sac/les sorts de CE membre.
    # Résolu AVANT resolve_action (qui peut faire avancer le tour).
    acteur_id = _actor_character_id(combat_doc)

    # Action « consommer » : l'inventaire vit sur le doc character, pas dans le combat.
    # On retire la ref ICI (en mémoire seulement) et on passe le doc résolu à
    # resolve_action ; le character n'est sauvegardé qu'après le combat (voir plus bas).
    character = None
    item_doc = None
    if body.type == "consommer":
        character = get_doc(acteur_id)
        if not character:
            raise HTTPException(status_code=404, detail="Personnage introuvable")
        inventaire = character.get("inventaire", [])
        ref = _take_ref(inventaire, body.index, body.item_id)
        if ref is None:
            raise HTTPException(status_code=422, detail="Objet absent de l'inventaire")
        item_doc = resolve_item_ref(ref)  # poids d'instance scalaire, `effets` préservé
        if item_doc is None:
            raise HTTPException(status_code=422, detail="Objet introuvable")
        character["inventaire"] = inventaire

    # Action « sort » : le sort est re-vérifié serveur (connu + utilisable en combat),
    # les composants engagés aussi (indisponibles ignorés = mode dégradé) ; les
    # composants CONSOMMÉS sont retirés du sac ICI (en mémoire seulement), le character
    # n'est sauvegardé qu'après le combat (même séquence que « consommer »).
    sort_arg = None
    sort_consomme_items = False
    if body.type == "sort":
        character = get_doc(acteur_id)
        if not character:
            raise HTTPException(status_code=404, detail="Personnage introuvable")
        if not pouvoirs_objets.connait(character, body.sort_id, get_doc):
            raise HTTPException(status_code=422, detail="Sort inconnu du personnage")
        sort_norm = normaliser_sort(get_doc(body.sort_id))
        if sort_norm is None or not sort_utilisable_combat(sort_norm):
            raise HTTPException(status_code=422, detail="Sort inutilisable en combat")
        etat = {c["item"]: c for c in composants_etat(sort_norm, character)}
        inventaire = character.get("inventaire", [])
        engages: list = []
        poids_consommes = 0.0
        for cid in (body.composants or []):
            c = etat.get(cid)
            if not c or not c["disponible"] or cid in engages:
                continue
            if c["consomme"]:
                ref = _take_ref(inventaire, None, cid)
                if ref is None:
                    continue
                poids_consommes += item_ref_weight(ref)
                sort_consomme_items = True
            engages.append(cid)
        character["inventaire"] = inventaire
        effets = effets_effectifs(sort_norm, engages)
        sort_arg = {
            # Doc RENFORCÉ par les composants (durée/nombre d'invocation, entretien) : le
            # moteur lit ces champs sur le doc, jamais dans `effets`.
            "doc": doc_effectif(sort_norm, effets),
            "effets": effets,
            "composants_engages": engages,
            "poids_consommes": round(poids_consommes, 2),
        }

    # Action « compétence » : re-vérifiée serveur (connue + active + utilisable en combat).
    # Bien plus simple qu'un sort : aucun composant, donc aucune mutation d'inventaire. Les PM
    # vivent sur le snapshot du combat et sont réécrits sur le personnage par finalize_combat.
    competence_arg = None
    if body.type == "competence":
        character = get_doc(acteur_id)
        if not character:
            raise HTTPException(status_code=404, detail="Personnage introuvable")
        if not pouvoirs_objets.connait(character, body.competence_id, get_doc):
            raise HTTPException(status_code=422, detail="Compétence inconnue du personnage")
        competence_arg = normaliser_competence(get_doc(body.competence_id))
        if competence_arg is None or not competence_utilisable_combat(competence_arg):
            raise HTTPException(status_code=422, detail="Compétence inutilisable en combat")
        # EXIGENCE DE CARACTÉRISTIQUE (caract BRUTE, immobile en combat) : inactive sinon.
        if not exigence_remplie(character, competence_arg):
            raise HTTPException(status_code=422, detail="Caractéristiques insuffisantes : exige "
                                + exigence_caract.libelle(competence_arg["exigences"]))

    # Action « poser_piege » : la compétence est re-vérifiée (connue + bloc `pose_piege`) et
    # SON item retiré du sac ICI, en mémoire — même séquence que les composants d'un sort :
    # le personnage n'est sauvegardé que si le moteur accepte la pose.
    piege_arg = None
    if body.type == "desamorcer":
        piege_arg = {"piege_id": body.piege_id}
    if body.type == "poser_piege":
        character = get_doc(acteur_id)
        if not character:
            raise HTTPException(status_code=404, detail="Personnage introuvable")
        if not pouvoirs_objets.connait(character, body.competence_id, get_doc):
            raise HTTPException(status_code=422, detail="Compétence inconnue du personnage")
        comp_pose = normaliser_competence(get_doc(body.competence_id))
        pose = (comp_pose or {}).get("pose_piege")
        if not pose:
            raise HTTPException(status_code=422, detail="Cette compétence ne pose pas de piège")
        if not exigence_remplie(character, comp_pose):
            raise HTTPException(status_code=422, detail="Caractéristiques insuffisantes : exige "
                                + exigence_caract.libelle(comp_pose["exigences"]))
        inventaire = character.get("inventaire", [])
        ref = _take_ref(inventaire, None, pose["item"])
        if ref is None:
            item_requis = get_doc(pose["item"]) or {}
            raise HTTPException(status_code=422,
                                detail=f"Il vous faut : {item_requis.get('nom', pose['item'])}")
        character["inventaire"] = inventaire
        piege_arg = {"pose": pose, "competence_id": comp_pose["id"],
                     "nom": pose.get("nom") or comp_pose["nom"],
                     "icon": pose.get("icon") or comp_pose["icon"],
                     "x": body.x, "y": body.y,
                     "poids_consomme": round(item_ref_weight(ref), 2)}

    attributions = None if body.attributions is None else [
        {"monstre_id": a.monstre_id, "cle": a.cle, "beneficiaire_id": a.beneficiaire_id,
         "contenant_index": a.contenant_index, "contenant_item_id": a.contenant_item_id}
        for a in body.attributions]
    action_result = resolve_action(combat_doc, body.type, body.cible_id, body.dx, body.dy, body.sens, body.mode, item=item_doc, sort=sort_arg, competence=competence_arg, attributions=attributions, piege=piege_arg)
    # Donjon à étages : le passage vers un autre étage est validé par le moteur, l'étage
    # suivant (carte, monstres, passages) est chargé ICI — le moteur ne lit pas la base.
    if action_result.get("passage"):
        _passer_a_l_etage(combat_doc, action_result["passage"])

    # Persist the combat state first (source of truth). couchdb2 met à jour le
    # _rev en place ; un échec (conflit 409) renvoie None → on prévient le client
    # au lieu de laisser le doc DB et l'UI se désynchroniser silencieusement.
    saved = save_doc(combat_doc)
    if saved is None:
        raise HTTPException(
            status_code=409,
            detail="Conflit de sauvegarde — le combat a été rechargé.",
        )

    # Consommation réussie : retirer l'item du sac, APRÈS le combat (409 combat → rien
    # n'est perdu, l'item reste au sac) mais AVANT finalize_combat (qui relit le
    # character frais). Un échec ici est bénin et en faveur du joueur (soin acquis,
    # potion gardée, borné par le budget d'action) : on ne fait pas échouer la requête.
    consommables_payload = None
    if body.type == "consommer" and character is not None:
        if "error" not in action_result:
            if save_doc(character) is None:
                print(f"consommer: échec de sauvegarde du personnage {character.get('_id')} (item non retiré)")
                character = get_doc(acteur_id) or character
        else:
            # Action refusée : rien n'a été consommé, relire l'état réel pour le sélecteur.
            character = get_doc(acteur_id) or character
        consommables_payload = liste_consommables_combat(character, resolve_item_ref)

    # Sort réussi avec composant(s) consommé(s) : retirer les items du sac, même
    # séquence que « consommer » (échec bénin en faveur du joueur).
    sorts_payload = None
    if body.type == "sort" and character is not None:
        if "error" not in action_result:
            if sort_consomme_items and save_doc(character) is None:
                print(f"sort: échec de sauvegarde du personnage {character.get('_id')} (composants non retirés)")
                character = get_doc(acteur_id) or character
        else:
            # Action refusée : rien n'a été consommé, relire l'état réel.
            character = get_doc(acteur_id) or character
        # Même règle qu'au-dessus : le tarif affiché suit la charge du SNAPSHOT, qui
        # vient peut-être de changer (composants consommés, butin ramassé).
        _snap = next((j for j in combat_doc.get("joueurs") or []
                      if j.get("character_id") == acteur_id), None)
        sorts_payload = liste_sorts_payload(
            character, get_doc, "combat", etat_charge_snapshot(_snap) if _snap else None,
            caracts_effectives(_snap) if _snap else None)

    # Piège posé : l'item quitte le sac pour de bon (refus ⇒ relu, rien n'a été retiré).
    pieges_payload = None
    if body.type == "poser_piege" and character is not None:
        if "error" not in action_result:
            if save_doc(character) is None:
                print(f"poser_piege: échec de sauvegarde du personnage {character.get('_id')} (item non retiré)")
                character = get_doc(acteur_id) or character
        else:
            character = get_doc(acteur_id) or character
        pieges_payload = competences_util.actions_pieges_payload(character, get_doc)

    # Combat persisté : applique les récompenses au personnage (idempotent).
    if combat_doc["status"] != "active":
        finalize_combat(combat_doc)
        save_doc(combat_doc)  # persiste le flag recompense_appliquee

    # ⚠️ `vue_client` et jamais le doc brut : il contient les pièges CACHÉS.
    response = {"combat": vue_client(combat_doc), "action_result": action_result}
    if pieges_payload is not None:
        response["actions_pieges"] = pieges_payload
    if consommables_payload is not None:
        response["consommables"] = consommables_payload
    if sorts_payload is not None:
        response["sorts"] = sorts_payload
    # Charge → canalisation recalculée à CHAQUE action : ramasser une carcasse ou
    # consommer une potion déplace la charge du snapshot, donc le palier ET les coûts PM.
    # Sans ce bloc, l'étiquette d'une case resterait au tarif d'avant le ramassage
    # jusqu'au prochain changement d'acteur (CLAUDE.md §10).
    _acteur_snap = next((j for j in combat_doc.get("joueurs") or []
                         if j.get("character_id") == acteur_id), None)
    if _acteur_snap is not None:
        response["charge_magie"] = bloc_charge_snapshot(_acteur_snap)
    return response
