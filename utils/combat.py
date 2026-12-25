import re
import math
import os
import random
import uuid
import copy
import time
from db.config import get_doc, save_doc, find_docs
from models import character_stats
from models.character_stats import (
	BaseStats, EquipmentBonus, compute_derived_stats
)
from utils.lieux import nav_allows, MOVE_OFFSETS
from utils.characters import (
	cuivre_to_purse,
	grant_xp, sync_equipment_bonus, carried_weight, poids_bounds, tirer_poids, item_ref_id,
	lieu_label, noter_victoire, noter_garde_levee, resolve_item_ref, recompute_equipment_bonus, autre_main,
	credit_character, marquer_joue, charge_max_of,
)
from utils.consommables import (
	caracts_avec_buffs, canalisation_bonus, est_consommable, effet_instantane, effets_de,
	esquive_bonus, regen_bonus,
	cumul_effets, identite_source, poser_effet, _as_int as _eff_int,
	_as_signed_int as _regen_int, effet_en_cours, en_temps_reel, now_epoch,
)
from utils import charge_magie
from utils.sorts import (
	part_durative, effets_d_arme, concat_degats, INCANTATION_PA_MAX, pv_de_la_dette,
	capacite_utilisable_combat, effets_agissent_sur_cible,
	est_incantation_longue, est_maintenu, pm_par_pa, seuil_concentration,
	sorts_eligibles_espece, resoudre_effets, portee_effective, resoudre_temps,
	provocation_pure, mur_effectif, normaliser_sort, ETATS_MENTAUX, ETATS_TOUR, ETATS_ROMPUS_AU_DEGAT, TAG_SANS_ESPRIT,
)
from utils.zones_effet import axe_facing, cases_effet, placement_visuel
from utils.quetes import maj_progress_kills, maj_progress_chasse, recompenser_lieux, remettre_fete
# `utils/zones.py` est une FEUILLE (math/random seulement) : aucun cycle possible.
from utils.zones import profils_compatibles, profils_candidats
from utils.focalisation import effacer_si_objectif_atteint
from utils import recrutement
from utils import mercenaires
from utils import montures as montures_util
from utils import escorte as escorte_util
from utils import animations as animations_util
from utils import jetons
from utils import equipement_monstre
from utils import variantes_monstre
from utils import elites
from utils import debuffs_monstre
from utils import renfort_monstre
from utils import parties_corps
from utils import journal
from utils import pieges as pieges_util
from utils import pieges_exploration
from utils import tresor as tresor_util
from utils import vol as vol_util
from utils import bruit as bruit_util
from utils import images_monstres
from utils import contenants as contenants_util
from utils import xp_monstre
from utils import capacites_monstre
from utils import ia_monstre
from utils import formation as formation_util
from utils import chasse_signee
from utils import exigence_arme
from utils import composition_rencontre as composition
from utils import combat_arrivee
from utils import murs as murs_util
from utils import arene as arene_util
from utils import calendrier

BATTLE_MAPS = [
	"map0001.webp", "map0002.webp", "map0003.webp", "map0004.webp",
	"map0005.webp", "map0006.webp", "map0007.jpg", "abandonned_church01.webp",
]

# Tag qui retire une battle map du tirage de décor ordinaire (`select_battle_map`) :
# une salle de donjon ne s'atteint que par son gardien. Filtre de DONNÉE — préféré à
# `donjon.donjon_de_lieu`, qui coûterait un find_docs à chaque entrée en combat.
TAG_BATTLE_MAP_EXCLU = "donjon"

# Tag d'une battle map réservée aux combats EN MER (pont de navire) : hors traversée
# (`traversee.en_mer`), elle quitte le pool — sans lui, le repli uniforme et le tag `eau`
# des lacs, marais et rivières la sortaient en pleine terre.
TAG_BATTLE_MAP_EN_MER = "en_mer"

# Tag d'un lieu EXPLORABLE dont les combats se livrent sur SA carte, et nulle part ailleurs
# (zones de l'Enfer : aucune battle map ordinaire n'en a le décor).
TAG_COMBAT_SUR_PLACE = "combat_sur_place"


def combat_sur_place(lieu: dict | None) -> bool:
	"""Le lieu est-il sa propre battle map ? Il faut le tag ET une grille."""
	return bool(lieu and lieu.get("cells") and TAG_COMBAT_SUR_PLACE in (lieu.get("tags") or []))

# Donjon à étages : distance de Chebyshev minimale entre le point d'apparition FIXE du groupe
# et les monstres tirés sur l'étage. Sans elle, un monstre pourrait naître au contact du
# groupe et l'entrée furtive ne vaudrait rien. Repli sans contrainte sur un étage trop petit.
DISTANCE_MIN_APPARITION = 5


def _compute_actions_max(ag: int, v: int) -> int:
	"""Nombre d'actions par tour dérivé des stats : max(1, ceil(Ag/40 + V/2))."""
	return max(1, math.ceil(ag / 40 + v / 2))


def _charge_penalized_deplacement(deplacement_base: int, charge: float, charge_max: float) -> int:
	"""Déplacement de combat après malus de charge.

	Au-delà de la moitié de la charge max, le déplacement est divisé par deux
	(arrondi à l'inférieur, minimum 1). En-dessous, valeur de base inchangée.
	"""
	if charge_max > 0 and charge > charge_max / 2:
		return max(1, deplacement_base // 2)
	return max(1, deplacement_base)


def _recompute_player_deplacement(joueur: dict) -> None:
	"""Réapplique le malus de charge au déplacement du joueur (après un ramassage)."""
	joueur["deplacement"] = _charge_penalized_deplacement(
		joueur.get("deplacement_base", joueur.get("deplacement", 1)),
		joueur.get("charge", 0), joueur.get("charge_max", 0),
	)


def _ajuster_charge_magique(joueur: dict, delta_poids: float, coef: float = 1.0) -> None:
	"""Suit la charge MAGIQUE au rythme de la charge physique, en combat.

	Le snapshot fige `charge_magique` à l'entrée (la résolution d'un coup ne lit pas la
	base) : chaque site qui bouge `charge` doit donc bouger celle-ci du même mouvement,
	sans quoi ramasser une carcasse alourdirait le sac sans alourdir la magie. `coef` est
	le `charge_magique` de l'objet quand on l'a sous la main ; à défaut 1.0, c'est-à-dire
	le poids physique — le repli déjà retenu partout ailleurs.

	⚠️ Repli sur `charge` quand la clé manque : un combat ouvert AVANT cette mécanique n'a
	pas de `charge_magique` sur ses snapshots, et doit continuer de tourner (CLAUDE.md §4).
	"""
	actuelle = joueur.get("charge_magique")
	if actuelle is None:
		actuelle = joueur.get("charge", 0)
	joueur["charge_magique"] = max(0.0, round(float(actuelle) + delta_poids * coef, 2))


def etat_charge_snapshot(joueur: dict) -> tuple:
	"""`(ratio, canalisation)` d'un SNAPSHOT de combat, à passer aux `liste_*_payload`.

	Hors combat ces listes mesurent la charge sur le doc personnage ; en combat c'est faux
	dès le premier ramassage — le butin vit sur le snapshot (`butin_ramasse`) et n'entre
	dans l'inventaire du doc qu'à la fin. Sans cette passerelle, l'étiquette d'une case
	resterait au tarif d'avant le ramassage pendant que le moteur, lui, facture le vrai.
	"""
	charge = joueur.get("charge_magique")
	if charge is None:
		charge = joueur.get("charge", 0)
	return (charge_magie.ratio_charge(charge, joueur.get("charge_max", 0)),
			joueur.get("canalisation", 0))


def bloc_charge_snapshot(joueur: dict) -> dict:
	"""Bloc `charge_magie` d'un SNAPSHOT, pour le payload de combat — même forme que celui
	que `fiche.bloc_fiche` publie en ville, pour que le client n'ait qu'un seul format."""
	charge = joueur.get("charge_magique")
	if charge is None:
		charge = joueur.get("charge", 0)
	return charge_magie.bloc_charge(charge, joueur.get("charge_max", 0),
									joueur.get("canalisation", 0))


def _penalite_charge_acteur(joueur: dict, capacite: dict | None) -> float:
	"""Pénalité de charge appliquée à CETTE capacité pour CET acteur, ici et maintenant.

	Lit le seul snapshot — aucune base, aucun doc personnage : c'est la règle absolue de
	la résolution d'un coup. Un acteur sans `charge_max` (monstre, invocation, fixture)
	donne un ratio de 0, donc aucune pénalité : la mécanique est celle des porteurs.
	"""
	ratio, canalisation = etat_charge_snapshot(joueur)
	return charge_magie.penalite_finale(ratio, capacite, canalisation)


def _maintien_du(joueur: dict, entree: dict) -> int:
	"""PM d'entretien réellement dus ce tour-ci pour ce sort maintenu, charge comprise.

	Écrit `maintien_effectif` sur l'entrée de concentration ET sur la chip correspondante
	(`effets_actifs`, retrouvée par `source_id`) : le client annonce `🔄 N PM/round` depuis
	la chip, et afficher la base pendant qu'on prélève le tarif chargé serait un mensonge
	à l'écran. **Source unique** du montant, partagée par le prélèvement de début de tour
	et par la pénalité d'un test de concentration réussi."""
	du = charge_magie.maintien_effectif(
		entree.get("maintien"), _penalite_charge_acteur(joueur, entree))
	entree["maintien_effectif"] = du
	sort_id = str(entree.get("sort_id") or "")
	for chip in joueur.get("effets_actifs") or []:
		if str(chip.get("source_id") or "") == sort_id:
			chip["maintien"] = du
			break
	return du


def _cout_pm_charge(joueur: dict, capacite: dict | None) -> int:
	"""PM de lancement d'une capacité sous la charge du porteur. **Source unique** : la
	garde « PM insuffisants » et le débit doivent lire exactement la même valeur, sinon un
	sort serait proposé puis refusé (ou pire, débité d'un autre montant)."""
	return charge_magie.cout_pm_effectif(
		(capacite or {}).get("cout_pm"), _penalite_charge_acteur(joueur, capacite))


# Origines de buffs lues à l'ENTRÉE en combat : tout sauf « aura » — l'aura de groupe
# d'exploration (`auras_recues`) y devient positionnelle (cf. `_recalculer_auras`).
_ORIGINES_SNAPSHOT: tuple = ("effet", "equipement", "competence")


# ── Effets à durée EN COMBAT ─────────────────────────────────────────────────
# Un snapshot de joueur porte une liste `effets_actifs` VIVANTE (même forme d'entrée que
# character["effets_actifs"] : {nom, icon, buffs, regen_pv, regen_pm, esquive, restants}),
# alimentée à l'entrée par les effets déjà en cours et par tout sort/compétence/consommable
# à durée lancé pendant le combat. Elle est décrémentée au tour de son porteur
# (_tick_effets_combat) et reversée sur le personnage à la fin (_finalize_membre).
#
# Pour que ces effets pèsent réellement sur les dérivées, le snapshot conserve de quoi les
# RECALCULER : `caracts_base` (caracts + buffs PERMANENTS d'équipement et de passives),
# `equipment_bonus` et `voc_niveau`. Un snapshot d'avant cette feature n'a pas ces champs :
# _refresh_snapshot_stats sort alors sans rien toucher → un combat déjà en base tourne à
# l'identique, sans migration.


def _buffs_des_effets(acteur: dict) -> dict:
	"""Buffs de caract portés par les effets vivants du snapshot — NON CUMULATIFS (meilleur
	bonus + pire malus par caract, cf. utils/consommables.cumul_effets). Les permanents
	(équipement, passives) sont déjà figés dans `caracts_base` : rien à scinder ici."""
	return cumul_effets(acteur.get("effets_actifs") or [])["buffs"]


def caracts_effectives(acteur: dict) -> dict:
	"""Caractéristiques EFFECTIVES d'un snapshot : `caracts_base` + Σ buffs de ses effets
	vivants (non cumulatifs), clampées ≥ 0. SOURCE UNIQUE — `_refresh_snapshot_stats` en
	tire les dérivées, les formules à caractéristiques (`sorts.resoudre_effets`) y lisent
	le lanceur. Snapshot d'avant la feature (sans `caracts_base`) ⇒ {}."""
	stats = dict(acteur.get("caracts_base") or {})
	if not stats:
		return {}
	for code, delta in _buffs_des_effets(acteur).items():
		if code in stats:
			stats[code] = max(0, int(stats[code] or 0) + delta)
	return stats


def _refresh_snapshot_stats(acteur: dict) -> None:
	"""Recompose les dérivées d'un snapshot depuis `caracts_base` + Σ buffs de ses effets
	vivants. Chokepoint unique : tout ce qui ajoute ou retire un effet en combat finit ici.

	⚠️ Deux valeurs restent FIGÉES à l'entrée en combat et ne sont JAMAIS recalculées :
	  • `actions_max` — _refresh_actions recalcule actions_restantes = actions_max − Σ
		compteurs. Un actions_max qui bouge en plein tour offrirait des actions gratuites
		au moment du cast, puis un budget incohérent à l'expiration du buff.
	  • `charge_max` — même exclusion anti-exploit qu'en exploration (charge_max_of ignore
		les buffs) : un buff de F qui expire rendrait rétroactivement surchargé.
	"""
	# VOL MAGIQUE (utils/vol.py) : DÉRIVÉ des effets vivants, jamais stocké à part — posé
	# AVANT la sortie en tête, un vieux snapshot sans `caracts_base` lévite aussi. Clé ABSENTE
	# sans vol : un snapshot ordinaire reste celui d'avant, à la lettre (lue par `_can_fly`
	# et, côté client, par `acteurVole`).
	if vol_util.vol_actif(acteur):
		acteur["vol_magique"] = True
	else:
		acteur.pop("vol_magique", None)
	stats = caracts_effectives(acteur)
	if not stats:
		return  # snapshot d'avant la feature : rien à recalculer
	# Volant SOUS COUVERT (`_appliquer_couvert`) : V // 3, après les buffs — c'est la vitesse
	# effective qui est entravée, et l'entrave survit à l'expiration d'un buff.
	if acteur.get("sous_couvert"):
		stats["V"] = int(stats.get("V", 0) or 0) // COUVERT_DIVISEUR

	base = BaseStats(
		v=stats.get("V", 0), f=stats.get("F", 0), r=stats.get("R", 0),
		ag=stats.get("Ag", 0), vol=stats.get("Vol", 0), int_=stats.get("Int", 0),
		cha=stats.get("Cha", 0), ch=stats.get("Ch", 0),
	)
	equipment = _equipment_bonus_de(acteur)
	# ⚠️ `des_cc_base` DOIT être repassé : sans lui, le premier effet posé ou expiré
	# recomposerait `degats_cc` à 1 dé et retirerait au monstre son attaque naturelle, en
	# silence et pour le reste du combat. Absent ⇒ 1, donc un combat déjà en base garde
	# rigoureusement le comportement d'avant (aucune migration).
	derived = compute_derived_stats(base, niveau=acteur.get("voc_niveau", 0), equipment=equipment,
									des_cc=int(acteur.get("des_cc_base", 1) or 1))

	acteur["cc"] = derived.cc
	acteur["cc_lourde"] = derived.cc_lourde
	acteur["cc_equilibree"] = derived.cc_equilibree
	acteur["cd"] = derived.cd
	acteur["ag"] = base.ag
	acteur["ch"] = base.ch
	acteur["pa"] = derived.pa
	# Localisation : seule la VENTILATION est portée par le snapshot ; la part globale
	# s'en déduit (`pa` − Σ zones), donc un debuff de R la fait bouger toute seule.
	acteur["pa_zones"] = dict(derived.pa_zones)
	acteur["pm_def"] = derived.pm_def
	acteur["toucher_magique"] = derived.toucher_magique
	acteur["degats_cc"] = derived.degats_cc
	acteur["degats_cd"] = derived.degats_cd
	acteur["initiative"] = derived.initiative
	# Plancher à 1 : un debuff de R assez violent amènerait pv_max à 0, donc currentPV à 0
	# au re-clamp — un acteur « mort » sans que personne ne l'ait frappé, et sans que
	# `vivant` soit mis à jour (le combat resterait bloqué sur un cadavre debout).
	acteur["pv_max"] = max(1, derived.pv_max)
	acteur["pm_max"] = max(0, derived.pm_max)
	acteur["deplacement_base"] = derived.deplacement
	# Esquive = passives permanentes (figées à l'entrée) + la MEILLEURE des effets vivants
	# (non-cumul : deux dissimulations ne s'additionnent pas).
	acteur["esquive"] = acteur.get("esquive_base", 0) + cumul_effets(
		acteur.get("effets_actifs") or [])["esquive"]

	# `attaque_profils` reste FIGÉ lui aussi : les recalculer relirait les docs d'items en
	# base (_weapon_attacks fait un get_doc par slot) à chaque tour, dans ce qui doit rester
	# du calcul pur. Le seul effet perdu est la portée d'une arme de jet (F // FACTEUR_DEGATS_ARMURE, soit +1
	# case pour 20 de Force et FACTEUR_DEGATS_ARMURE = 20) — négligeable au regard du coût.

	# Un buff de R/Vol qui expire abaisse les max : on re-clampe plutôt que de laisser
	# des PV au-dessus du plafond (l'inverse — un buff qui monte le max — ne soigne pas).
	acteur["currentPV"] = min(int(acteur.get("currentPV", acteur["pv_max"]) or 0), acteur["pv_max"])
	acteur["currentPM"] = min(int(acteur.get("currentPM", acteur["pm_max"]) or 0), acteur["pm_max"])
	# ⚠️ Une monture est immobilisée à l'entrée (`deplacement: 0`, hors ordre d'initiative) :
	# recalculer son déplacement depuis V la remettrait en marche. Elle est dans `joueurs`,
	# donc CIBLABLE — un debuff qui la touche ne doit pas la « réveiller ». Même raison, même
	# traitement, pour une personne ESCORTÉE.
	if acteur.get("est_monture") or acteur.get("est_protege"):
		acteur["deplacement"] = 0
	else:
		_recompute_player_deplacement(acteur)


def _equipment_bonus_de(acteur: dict) -> EquipmentBonus:
	"""EquipmentBonus du snapshot (stocké en dict pour rester sérialisable en base)."""
	brut = acteur.get("equipment_bonus")
	if isinstance(brut, EquipmentBonus):
		return brut
	try:
		return EquipmentBonus(**(brut or {}))
	except Exception:
		return EquipmentBonus()


def est_marque(acteur: dict) -> bool:
	"""MARQUE (Auteur, 09/12) : une entrée vivante `marque` — l'acteur ne peut plus se cacher."""
	return any(e.get("marque") for e in (acteur or {}).get("effets_actifs") or [])


def _soin_recu(acteur: dict, montant: int) -> int:
	"""PV réellement rendus à `acteur` sur un soin de `montant` : l'ANTI-SOIN le plus fort de
	ses entrées vivantes (sans cumul, plafond `ANTI_SOIN_PCT_MAX`) en retire sa part.
	Chokepoint de TOUT soin en combat (capacité, partage, drain, potion, régénération)."""
	if montant <= 0:
		return montant
	pct = max((_eff_int(e.get("anti_soin")) for e in (acteur or {}).get("effets_actifs") or []),
			  default=0)
	pct = min(pct, max(0, int(character_stats.ANTI_SOIN_PCT_MAX)))
	return montant - montant * pct // 100


def _empiler_effet_combat(acteur: dict, source: dict, effets: dict, tour: int) -> dict | None:
	"""Empile la part à durée de `effets` sur les effets vivants du snapshot (mute en
	place). Renvoie l'entrée créée, None si rien à empiler.

	L'entrée a EXACTEMENT la forme de celles de character["effets_actifs"] (plus un
	`pose_tour` retiré à la sortie du combat) : c'est ce qui permet à _finalize_membre de
	la reverser telle quelle sur le personnage, où le tick d'exploration la reprendra.

	⚠️ Non-cumul : `poser_effet` remplace toute entrée de MÊME SOURCE (`source_id`, timbré
	ici faute de clé de famille à ce niveau — le snapshot ne sait pas s'il pose un sort, une
	compétence ou une potion). Vaut aussi pour les debuffs posés sur une cible : relancer le
	même sort sur le même monstre le rafraîchit au lieu de l'empiler.

	⚠️ Un sort MAINTENU pose son entrée même sans part durative : un Mur de feu ou un Lien
	de vie n'a aucun buff propre — son effet vit ailleurs (une nappe, un autre corps) — mais
	il doit se voir dans les chips ✨ avec son entretien, faute de quoi le joueur paierait
	chaque round pour quelque chose d'invisible.
	"""
	eff = effets or {}
	maintien = _eff_int((source or {}).get("maintien"))
	if not part_durative(eff) and not maintien:
		return None
	entry = {
		"source_id": identite_source(source),
		"nom": (source or {}).get("nom", "Effet"),
		"icon": (source or {}).get("icon", "✨"),
		"buffs": dict(eff.get("buffs") or {}),
		# SIGNÉES : une régén négative est un POISON (perte au tour du porteur).
		"regen_pv": _regen_int(eff.get("regen_pv")),
		"regen_pm": _regen_int(eff.get("regen_pm")),
		"esquive": _eff_int(eff.get("esquive")),
		"restants": _eff_int(eff.get("duree")),
		# Tour de la pose : le tick du même tour la saute, sinon un effet lancé pendant
		# son propre tour perdrait un point avant d'avoir servi.
		"pose_tour": int(tour or 0),
	}
	if _eff_int(eff.get("vol")):
		# VOL MAGIQUE : `_refresh_snapshot_stats` (ci-dessous) en dérive `vol_magique`.
		entry["vol"] = 1
	if _eff_int(eff.get("provocation")):
		# PROVOCATION : le provocateur (`provocateur_id`) est timbré par l'appelant qui
		# connaît le lanceur (`_resoudre_coup_capacite`) ; lue par `_cible_joueur`.
		entry["provocation"] = 1
	if _eff_int(eff.get("marque")):
		# MARQUE : plus de dissimulation tant que l'entrée vit (`est_marque`).
		entry["marque"] = 1
	if _eff_int(eff.get("anti_soin")):
		# ANTI-SOIN : part des soins reçus perdue tant que l'entrée vit (`_soin_recu`).
		entry["anti_soin"] = min(100, _eff_int(eff.get("anti_soin")))
	if _eff_int(eff.get("abattre")):
		# ABATTRE : la cible ne vole plus tant que l'entrée vit (`vol.abattu`, lu par
		# `_can_fly`) ; la chute éventuelle est jouée par `_resoudre_coup_capacite`.
		entry["abattu"] = 1
	if _eff_int(eff.get("lutte")):
		# LUTTE : l'étreinte (`etreint_par` est timbré par `_resoudre_coup_capacite`).
		entry["lutte"] = 1
	for cle in ETATS_MENTAUX:
		if _eff_int(eff.get(cle)):
			# ÉTAT MENTAL : lu par `_etat_mental` au tour du monstre. L'auteur (`etat_par`) est
			# timbré par l'appelant qui connaît le lanceur, comme `provocateur_id`.
			entry[cle] = 1
	if maintien:
		# ⚠️ `maintenu` fait SAUTER le décrément (cf. _tick_effets_combat) : « tant qu'il
		# peut payer, le sort reste actif ». `duree` ne veut donc plus rien dire pour lui —
		# c'est la concentration qui le tient, et le défaut de PM qui le fait tomber.
		entry["maintenu"] = True
		entry["maintien"] = maintien
		entry["restants"] = max(1, entry["restants"])
	poser_effet(acteur, entry)
	_refresh_snapshot_stats(acteur)
	return entry


def _avec_vfx(entree: dict, canal: str, cible_id: str, source_anim=None, acteur_id=None) -> dict:
	"""Ajoute la charge d'animation à une entrée de journal — et RIEN si rien n'est résolu.

	Le journal ne porte AUCUN id (`{tour, acteur (un NOM), kind, texte}`) : le client ne
	peut donc pas déduire qui a été touché par quoi, et les tours de monstres sont
	entièrement résolus côté serveur avant la réponse HTTP. C'est ce qui fait de l'entrée
	de journal le SEUL canal possible pour transporter une animation.

	Clé ABSENTE quand aucune animation n'est configurée : les combats déjà en base et tout
	contenu non lié continuent de tourner à l'identique, sans migration."""
	charge = animations_util.vfx(canal, cible_id, source_anim, acteur_id)
	if charge:
		entree["vfx"] = charge
	return entree


def _vfx_de_zone(joueur: dict, monstre: dict, source: dict) -> dict | None:
	"""Charge de l'animation de ZONE d'une capacité offensive, ou None.

	Jouée UNE fois au lancement (souffle qui part du lanceur, explosion au point d'impact),
	avant les impacts posés sur chaque victime par `_resoudre_coup_capacite`. Il faut donc
	une POSITION que n'a aucun acteur : `centre` (cases monde, flottantes) et `axe` viennent
	de `zones_effet.placement_visuel`, sur la MÊME ancre que `_cases_zone_offensive` (case de
	l'emprise de la cible la plus proche du lanceur).

	⚠️ Aucun défaut de canal : sans `animation_zone` sur le doc, rien — comportement d'avant.
	`acteur` et `cible` restent portés, pour un éventuel vol depuis le lanceur.
	`decalage_y_base` : cf. ci-dessous, le client centre la nappe sur la case."""
	anim = str((source or {}).get("animation_zone") or "").strip()
	zone = (source or {}).get("zone")
	if not anim or not zone or not joueur.get("pos") or not monstre.get("pos"):
		return None
	jx, jy = joueur["pos"]["x"], joueur["pos"]["y"]
	place = placement_visuel(zone, (jx, jy), jetons.case_proche(monstre, jx, jy),
							 joueur.get("facing", 0))
	if not place:
		return None
	charge = animations_util.vfx("zone", monstre.get("id", ""), anim, joueur.get("id", ""))
	if not charge:
		return None
	charge.update(place)
	# Base du décalage vertical : le payload du catalogue porte des décalages EFFECTIFS (base
	# comprise), qui calent un IMPACT sur le sol de sa case ; une nappe se centre sur la case,
	# et le client a besoin de la base pour retrouver le réglage propre du doc.
	charge["decalage_y_base"] = animations_util.DECALAGE_Y_BASE
	return charge


# Champs d'un snapshot que le CLIENT PEINT, et qui doivent donc attendre la ligne de
# journal qui les explique : vitalité, mort, position. Tout le reste (compteurs d'action,
# effets, détection, charge) suit l'état autoritatif immédiatement.
# `cap` : l'orientation d'un grand jeton (utils/jetons.py) — un pivot doit se révéler avec
# le glissement qu'il accompagne, pas avant.
CHAMPS_ETAT = ("currentPV", "currentPM", "vivant", "morte", "pos", "facing", "cap")


# Profondeur des DEUX gardes d'idempotence indexées par id de combat : `combats_recompenses`
# (finalisation : XP/PV/butin ramassé, un par doc de membre) et `butin_collectes` (butin de
# victoire encaissé par /collect, sur le principal seul).
#
# ⚠️ C'est une FENÊTRE anti-doublon, jamais un journal : un doc `combat:*` terminé est
# finalisé PUIS SUPPRIMÉ au passage suivant à /play (main.py), donc un id sorti de la fenêtre
# ne peut plus jamais revenir se faire payer. Les dimensionner ensemble est délibéré — elles
# reposent sur ce même fait ; `butin_collectes` n'était pas borné du tout et grossissait
# d'une clé par combat pillé (70 sur un personnage de la base de référence).
#
# ⚠️ Aucune migration : un doc déjà en base dépasse la borne jusqu'à sa prochaine écriture,
# qui le retaille toute seule.
MEMOIRE_COMBATS_MAX = 10


def _avec_etat(entree: dict, *acteurs: dict) -> dict:
	"""Ajoute à une entrée de journal l'état des acteurs QU'ELLE VIENT DE CHANGER.

	Même canal et même motif que `_avec_vfx`, pour la même raison : le journal ne porte
	aucun id, et un tour de monstre est entièrement résolu avant la réponse HTTP. Sans
	cette charge, le client ne peut pas savoir quelle ligne explique quelle perte de PV —
	il n'a d'autre choix que de tout appliquer d'un bloc, donc AVANT les animations, et le
	joueur voit le résultat avant le coup.

	⚠️ À appeler APRÈS la mutation : on photographie l'acteur tel qu'il est, pas un delta.
	⚠️ `pos` est COPIÉ — le snapshot garde son dict d'un pas à l'autre.
	⚠️ Un acteur qu'AUCUNE entrée ne nomme n'est jamais gelé côté client : il suit l'état
	final tout de suite. Une couverture partielle dégrade donc vers « immédiat », jamais
	vers « faux ». Clé absente si aucun acteur (un combat déjà en base tourne à l'identique).
	"""
	etat: dict = {}
	for acteur in acteurs:
		aid = str((acteur or {}).get("id") or "")
		if not acteur or not aid:
			continue
		vue = {k: acteur[k] for k in CHAMPS_ETAT if k in acteur}
		if isinstance(vue.get("pos"), dict):
			vue["pos"] = dict(vue["pos"])
		etat[aid] = vue
	if etat:
		entree["etat"] = etat
	return entree


def _appliquer_effet_sur_cible(combat_doc: dict, cible: dict, source: dict,
							   effets: dict, tour: int, hostile: bool = True) -> dict | None:
	"""Empile la part à durée d'un sort/compétence OFFENSIF sur la CIBLE touchée.

	Miroir exact de la pose « sur soi » (même entrée, même chokepoint de recalcul), à trois
	différences près :
	  • elle n'est posée qu'en cas de TOUCHE — un sort qui se dissipe ne débuffe personne ;
	  • une cible MORTE du même coup n'est pas affectée (rien à ralentir dans un cadavre) ;
	  • elle ne remonte sur aucun doc : `_finalize_membre` ne reverse que les effets des
		membres du groupe, et un monstre ne survit pas au combat.

	Le tick est déjà générique : `_reset_turn_budget` appelle `_tick_effets_combat` pour les
	monstres comme pour les joueurs → la durée compte en TOURS DE LA CIBLE, ce qui est la
	lecture attendue (« -10 Ag pendant 2 tours » = les 2 prochains tours de l'ennemi).
	"""
	if not cible or not cible.get("vivant", True):
		return None
	if hostile and _sans_esprit(cible) and any(_eff_int((effets or {}).get(c)) for c in ETATS_MENTAUX):
		# SANS ESPRIT (tag d'espèce) : rien à fasciner, envoûter ni effrayer. Les autres parts
		# du même effet (buffs, poison…) s'appliquent normalement.
		effets = {k: v for k, v in effets.items() if k not in ETATS_MENTAUX}
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": int(tour or 0), "acteur": cible.get("nom", "?"), "kind": "sys",
			"texte": f"🗿 {cible.get('nom', '?')} n'a pas d'esprit à troubler : "
					 f"{(source or {}).get('nom', 'le sort')} glisse sur lui.",
		}, cible))
	entry = _empiler_effet_combat(cible, source, effets, tour)
	if not entry:
		return None
	if entry.get("marque") and cible.get("furtif"):
		_briser_furtivite(combat_doc, cible)   # MARQUE : un furtif marqué est révélé
	if _rompu_au_degat(entry):
		# SOMMEIL / CHARME : rompus au premier dégât. PV de référence = ceux de la POSE (après
		# les dégâts du même coup) ; `_blesse_depuis_pose` compare, `_rompre_fascination` les
		# défait aussitôt frappé.
		entry["pv_pose"] = int(cible.get("currentPV", 0) or 0)
	# `cible` en état : poser l'effet est passé par _refresh_snapshot_stats, qui re-clampe
	# ses PV/PM (un debuff de R abaisse pv_max).
	combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
		"tour": int(tour or 0),
		"acteur": cible.get("nom", "?"),
		"kind": "sys",
		"texte": f"{entry.get('icon', '✨')} {cible.get('nom', '?')} "
				 f"{'subit' if hostile else 'bénéficie de'} "
				 f"{entry.get('nom', 'un effet')} ({entry['restants']} tour(s)).",
	}, "debuff" if hostile else "buff", cible.get("id", "")), cible))
	return entry


def _appliquer_effet_arme(combat_doc: dict, attaquant: dict, cible: dict,
						  profil: dict) -> dict | None:
	"""Empile la part à durée portée par l'ARME à l'impact — bolas qui entravent, lame
	qui affaiblit, hampe qui étourdit.

	N'appelle que des chokepoints existants : un effet d'arme se pose exactement comme un
	effet de sort, sur le même bloc `effets`, avec la même durée en tours de celui qui le
	subit. À n'appeler qu'après une TOUCHE (le seuil de toucher est le seul jet ; il n'y a
	pas de résistance propre à l'effet) et après la mise à jour de `vivant` : le
	chokepoint refuse une cible morte, on ne ralentit pas un cadavre.

	`effets_cible` décide de QUI subit — `ennemi` (le défaut) ou `soi`, une arme qui
	nourrit celui qui la manie. `_empiler_effet_combat` timbre l'identité de la source, si
	bien qu'une arme frappant deux fois **relance** son effet au lieu de l'empiler
	(non-cumul : une source = une entrée)."""
	effets = profil.get("effets")
	if not effets:
		return None
	source = {"nom": profil.get("label", "Arme"), "icon": "⚔️",
			  "id": profil.get("effets_source_id") or ""}
	if profil.get("effets_cible") == "soi":
		return _empiler_effet_combat(attaquant, source, effets, combat_doc["tour"])
	return _appliquer_effet_sur_cible(combat_doc, cible, source, effets, combat_doc["tour"])


def _lancer_sur_allie(combat_doc: dict, lanceur: dict, cible: dict, source: dict,
					  effets: dict, portee: int, grid: dict) -> dict:
	"""Applique un sort/une compétence bénéfique à un ALLIÉ (compagnon ou monture).

	Chokepoint partagé par les deux branches `cible == "allie"` de `resolve_action` : la
	seule différence entre un sort et une compétence à cet endroit serait le libellé, ce
	qui ne justifie pas deux copies de la même logique.

	⚠️ **Aucun jet de toucher.** Un allié ne se défend pas : on ne rate pas une main
	tendue. C'est ce qui rend `jet` (cc/cd/magique) sans objet ici — il ne concerne que
	les cibles hostiles.

	⚠️ **Pas d'interdiction « engagé au corps à corps ».** Elle existe pour les effets
	OFFENSIFS à distance (on n'incante pas tranquillement une bombe avec une épée sous la
	gorge) ; l'appliquer aux soins les rendrait impossibles exactement au moment où ils
	servent. La ligne de vue, elle, reste exigée au-delà du contact : on ne soigne pas à
	travers un mur.
	"""
	if not cible:
		return {"error": "Allié invalide."}
	# Seul un allié DEBOUT est visable : soigner un membre à 0 PV le remettrait en jeu,
	# donc changerait la condition de défaite et l'ordre du tour. Relever un compagnon à
	# terre mérite sa propre mécanique, pas un effet de bord d'un sort de soin.
	if cible.get("currentPV", 0) <= 0:
		return {"error": f"{cible.get('nom', 'Cet allié')} est à terre."}
	portee = max(1, int(portee or 1))
	if _cheby(lanceur, cible) > portee:
		return {"error": "Allié hors de portée."}
	if portee > 1 and not _vue_acteurs(grid["cells"], lanceur, cible):
		return {"error": "Ligne de vue obstruée."}
	return _appliquer_soutien(combat_doc, lanceur, cible, source, effets)


def _appliquer_soutien(combat_doc: dict, lanceur: dict, cible: dict, source: dict,
					   effets: dict) -> dict:
	"""Pose un effet BÉNÉFIQUE sur un allié — l'application seule, SANS aucune garde.

	Séparé de `_lancer_sur_allie` (qui garde portée, ligne de vue et « à terre ») parce
	qu'une ZONE de soutien sert des alliés que ces gardes refuseraient : la forme couvre
	sa propre distance, et elle a déjà été filtrée par le terrain et la ligne de vue
	depuis son ancre. L'appelant reste responsable d'écarter un allié à terre.
	"""
	avant_pv, avant_pm = cible.get("currentPV", 0), cible.get("currentPM", 0)
	cible["currentPV"] = min(cible.get("pv_max", avant_pv),
							 avant_pv + _soin_recu(cible, int(effets.get("pv", 0) or 0)))
	cible["currentPM"] = min(cible.get("pm_max", avant_pm), avant_pm + int(effets.get("pm", 0) or 0))
	pv_rendu = cible["currentPV"] - avant_pv
	pm_rendu = cible["currentPM"] - avant_pm
	effet_pose = _appliquer_effet_sur_cible(
		combat_doc, cible, source, effets, combat_doc["tour"], hostile=False)
	# Une dissimulation lancée sur un allié le dissimule LUI (et remet la détection des
	# monstres à zéro) : _activer_furtivite prend déjà son porteur en paramètre.
	if int(effets.get("furtivite", 0) or 0) > 0:
		_activer_furtivite(combat_doc, cible, int(effets["furtivite"]))

	gains = " / ".join(s for s in (
		f"+{pv_rendu} PV" if pv_rendu else "",
		f"+{pm_rendu} PM" if pm_rendu else "",
		f"effet {effet_pose['restants']} tour(s)" if effet_pose else "",
	) if s) or "aucun effet"
	# ⚠️ Le LANCEUR n'est pas en état : ses PM sont débités par l'appelant APRÈS ce retour
	# (branche `sort`/`competence` de resolve_action). Le nommer ici gèlerait son affichage
	# sur une valeur d'avant le débit ; ne pas le nommer le laisse suivre l'état final.
	combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
		"tour": combat_doc["tour"],
		"acteur": lanceur["nom"],
		"kind": "sys",
		"texte": f"{lanceur['nom']} lance {source.get('nom', 'un effet')} "
				 f"sur {cible['nom']} ({gains}).",
	}, "soin", cible.get("id", ""), (source or {}).get("animation"), lanceur.get("id", "")), cible))
	return {
		"cible": cible["nom"], "cible_id": cible.get("id"),
		"cible_pv": cible["currentPV"], "cible_pv_max": cible.get("pv_max"),
		"cible_pm": cible["currentPM"], "cible_pm_max": cible.get("pm_max"),
		"pv_rendu": pv_rendu, "pm_rendu": pm_rendu,
		"effet_cible": dict(effet_pose) if effet_pose else None,
	}


# ── Capacités offensives (sorts & compétences) : un coup, une zone ───────────────
# Les deux branches de `resolve_action` posaient le MÊME mécanisme (seuil, jet, dégâts,
# localisation, journal, part à durée) dans deux copies qui ne différaient que par la
# plume. La zone d'effet ayant besoin de le rejouer une fois PAR CIBLE, il devient un
# chokepoint unique, les libellés restant portés par la branche appelante.
#
# Champs disponibles dans chaque gabarit : {acteur} {cible} {nom} {nom_fumble} {ou}
# {dmg} {pv} {pv_max} {roll} {seuil}. ⚠️ `nom_fumble` existe parce que le repli du nom
# d'un sort diffère entre ses lignes (« un sort » / « le sort ») ; pour une compétence
# les deux valent la même chose.
TEXTES_SORT = {
	"kill_crit": "{acteur} lance {nom} d'une puissance CRITIQUE et pulvérise {cible} !",
	"kill": "{acteur} lance {nom} et élimine {cible} !",
	"crit": "{acteur} lance {nom} d'une puissance CRITIQUE : {cible} encaisse{ou} {dmg} "
			"dégâts ! (jet {roll} — PV : {pv}/{pv_max})",
	"hit": "{acteur} lance {nom} : {cible} encaisse{ou} {dmg} dégâts ! "
		   "(PV : {pv}/{pv_max})",
	"prend": "{acteur} lance {nom} sur {cible} : le sort prend.",
	"fumble": "{acteur} bafouille son incantation : {nom_fumble} lui explose au visage ! "
			  "(jet {roll} / seuil {seuil})",
	"miss": "{acteur} lance {nom} sur {cible} mais le sort se dissipe ! "
			"(jet {roll} / seuil {seuil})",
	"kill_sournois": "{acteur} lance {nom} — {sournois} — et pulvérise {cible} !",
	"crit_sournois": "{acteur} lance {nom} — {sournois} : {cible} encaisse{ou} {dmg} "
					 "dégâts ! (jet {roll} — PV : {pv}/{pv_max})",
}
TEXTES_COMPETENCE = {
	"kill_crit": "{acteur} utilise {nom} — coup CRITIQUE — et élimine {cible} !",
	"kill": "{acteur} utilise {nom} et élimine {cible} !",
	"crit": "{acteur} utilise {nom} — coup CRITIQUE : {cible} encaisse{ou} {dmg} dégâts ! "
			"(jet {roll} — PV : {pv}/{pv_max})",
	"hit": "{acteur} utilise {nom} : {cible} encaisse{ou} {dmg} dégâts ! "
		   "(PV : {pv}/{pv_max})",
	"prend": "{acteur} utilise {nom} sur {cible} : la prise porte.",
	"fumble": "{acteur} rate complètement {nom} sur {cible} et se découvre ! "
			  "(jet {roll} / seuil {seuil})",
	"miss": "{acteur} utilise {nom} sur {cible} mais manque son coup ! "
			"(jet {roll} / seuil {seuil})",
	"kill_sournois": "{acteur} utilise {nom} — {sournois} — et élimine {cible} !",
	"crit_sournois": "{acteur} utilise {nom} — {sournois} : {cible} encaisse{ou} {dmg} "
					 "dégâts ! (jet {roll} — PV : {pv}/{pv_max})",
}

# ── Profil d'une CAPACITÉ — la seule chose qui distingue un sort d'une compétence ──
# Sorts et compétences suivent le MÊME chemin de lancement (`_lancer_capacite`) : mêmes
# `effets`, mêmes cibles, mêmes mécaniques de round et de grille. Ce qui les sépare tient
# en cinq lignes, rassemblées ici plutôt que dispersées dans deux branches jumelles.
#
# ⚠️ Deux différences ne sont PAS cosmétiques :
#   - `notation` : une frappe de compétence en `cc`/`cd` emprunte les dés de l'arme
#     équipée — mêlée, arc ou arme de lancer (`_profil_emprunte`) ; un sort n'emprunte rien ;
#   - `portee` : une compétence emprunte aussi la PORTÉE de cette arme et en dérive son
#     drapeau `ranged` (une hallebarde frappe à 2 cases EN mêlée), là où un sort tient
#     simplement `portee > 1` pour « à distance ».
# Les trois autres (clé de résultat, textes de journal, verbe) sont de l'habillage.
PROFIL_SORT = {
	"cle": "sort",
	"textes": TEXTES_SORT,
	"verbe": "lance",
	"nom_defaut": "un sort",
	"icon_defaut": "🔮",
	"sans_effet": "Ce sort n'a aucun effet sur une cible.",
	"engage": "Un ennemi vous menace au corps à corps : impossible d'incanter.",
}
PROFIL_COMPETENCE = {
	"cle": "competence",
	"textes": TEXTES_COMPETENCE,
	"verbe": "utilise",
	"nom_defaut": "une compétence",
	"icon_defaut": "⚡",
	"sans_effet": "Cette compétence n'a aucun effet sur une cible.",
	"engage": "Un ennemi vous menace au corps à corps : impossible.",
}
PROFILS = {"sort": PROFIL_SORT, "competence": PROFIL_COMPETENCE}


def _profil_de(kind) -> dict:
	"""Profil d'une capacité par son type. Défaut `sort` — c'est le chemin historique, et
	un `kind` absent vient forcément d'un doc de combat écrit avant le partage."""
	return PROFILS.get(str(kind or "sort"), PROFIL_SORT)


def _notation_capacite(joueur: dict, doc: dict, effets: dict, profil: dict) -> str:
	"""Notation de dégâts d'une capacité qui part. Une COMPÉTENCE de contact ajoute les dés
	de l'arme en main (chokepoint `_degats_competence`) ; un sort garde les siens."""
	if not effets.get("degats"):
		return ""
	if profil["cle"] == "competence":
		return _degats_competence(joueur, doc, effets)
	return effets.get("degats", "")


def _portee_capacite(joueur: dict, doc: dict, profil: dict) -> tuple:
	"""`(portée effective, à distance ?)`. Une COMPÉTENCE emprunte l'allonge de son arme et
	en dérive `ranged` ; un sort est « à distance » dès que sa portée dépasse 1."""
	if profil["cle"] == "competence":
		return _portee_competence(joueur, doc)
	# Portée à FORMULE (`"3+{Int/20}"`) résolue sur les caracts effectives du lanceur.
	portee = max(1, int(portee_effective(doc, caracts_effectives(joueur)) or 1))
	return portee, portee > 1


def _cases_zone_offensive(joueur: dict, monstre: dict, zone: dict, grid: dict) -> set:
	"""Cases `(x, y)` couvertes par la ZONE d'une capacité offensive visant `monstre`.

	Source unique de la géométrie d'une zone hostile : `cibles_de_zone` (qui est touché au
	lancement) et `_poser_zone_persistante` (où le feu reste) lisent la MÊME forme.
	Grand jeton : la forme se pose sur la case de son emprise la plus proche du lanceur, et
	une victime est prise dès qu'UNE de ses cases est dans la forme (utils/jetons.py)."""
	jx, jy = joueur["pos"]["x"], joueur["pos"]["y"]
	# Grand monstre à PARTIES DU CORPS : la zone part de sa case de TÊTE la plus proche de la
	# cible (souffle, morsure), et non du coin haut-gauche de son emprise.
	tete = parties_corps.ancre_tete(joueur, monstre) if monstre is not joueur else None
	if tete is not None:
		jx, jy = tete
	return set(cases_effet(
		zone,
		(jx, jy),
		jetons.case_proche(monstre, jx, jy),
		joueur.get("facing", 0),
		praticable=lambda x, y: _passable(grid["cells"], x, y),
		vue=lambda x0, y0, x1, y1: _line_of_sight(grid["cells"], x0, y0, x1, y1),
	))


def cibles_de_zone(combat_doc: dict, joueur: dict, monstre: dict, zone: dict,
				   grid: dict) -> list:
	"""Monstres vivants touchés par la ZONE d'une capacité offensive, cible désignée EN TÊTE.

	`zone` est la vue normalisée d'`utils/zones_effet` (None ⇒ la seule cible désignée).
	La géométrie est filtrée par le terrain et la ligne de vue DEPUIS L'ANCRE : une
	explosion ne brûle pas l'intérieur d'un mur et ne contourne pas l'angle d'un couloir.

	⚠️ **La cible DÉSIGNÉE est toujours de la liste**, même si la forme ne la couvre pas
	(zone ancrée sur le lanceur et poussée trop loin par son `decalage`, par exemple).
	C'est contre elle que la portée, la ligne de vue et l'engagement au corps à corps ont
	été validés, et c'est elle que le joueur a payé pour frapper : l'écarter rendrait un
	sort visiblement sans effet sur l'ennemi qu'on vient de désigner.

	⚠️ **Monstres seulement.** Une zone hostile ne touche ici QUE des monstres. Le seul tir
	ami au lancement est déclaré par la donnée (`zone.tir_ami`, Rayon/Lance de lumière) et
	passe par `allies_de_zone`, jamais par cette liste.
	"""
	if not zone:
		return [monstre]
	cases = _cases_zone_offensive(joueur, monstre, zone, grid)
	autres = [m for m in combat_doc["monstres"]
			  if m["vivant"] and m is not monstre and m.get("pos")
			  and any(c in cases for c in jetons.cases_emprise(m))]
	return [monstre] + autres


def allies_de_zone(combat_doc: dict, joueur: dict, monstre: dict, zone: dict,
				   grid: dict) -> list:
	"""Acteurs DEBOUT du camp du joueur pris dans une zone OFFENSIVE à `tir_ami` — le
	lanceur exclu (il tire, il n'est pas sur la trajectoire). Compagnons, montures,
	escortés, invocations : tout corps de `joueurs`. Liste vide sans `tir_ami`."""
	if not zone or not zone.get("tir_ami"):
		return []
	cases = _cases_zone_offensive(joueur, monstre, zone, grid)
	return [j for j in combat_doc.get("joueurs") or []
			if j is not joueur and _debout(j) and j.get("pos")
			and any(c in cases for c in jetons.cases_emprise(j))]


def beneficiaires_de_zone(combat_doc: dict, lanceur: dict, principal: dict, zone: dict,
						  grid: dict) -> list:
	"""Alliés DEBOUT servis par la zone d'une capacité bénéfique, `principal` EN TÊTE.

	Jumeau de `cibles_de_zone` pour l'autre camp. `principal` est l'allié DÉSIGNÉ pour une
	capacité `cible: "allie"`, et le LANCEUR lui-même pour une capacité `cible: "soi"` —
	qui n'en désigne aucun, et dont la forme se pose donc toujours sur lui.

	⚠️ **Le lanceur profite d'une zone dans laquelle il se tient**, alors qu'il ne peut
	jamais être *désigné* comme allié (`allyTargets` l'exclut côté client). Les deux ne
	disent pas la même chose : une vague de soin centrée sur un compagnon blessé qui
	épargnerait le soigneur debout au milieu serait une surprise, pas une règle.

	⚠️ **Un allié à TERRE est écarté** — même raison que dans `_lancer_sur_allie` : le
	remettre en jeu changerait la condition de défaite et l'ordre du tour. Relever un
	compagnon mérite sa propre mécanique.

	⚠️ **Montures, personnes escortées et invocations sont de la partie** : elles sont sur
	la grille et déjà visables une par une, rien ne justifie qu'une nappe les traverse
	sans les toucher. Aucun MONSTRE n'en profite, symétrique exact du « pas de tir ami ».
	"""
	if not zone:
		return [principal]
	lx, ly = lanceur["pos"]["x"], lanceur["pos"]["y"]
	cases = set(cases_effet(
		zone,
		(lx, ly),
		jetons.case_proche(principal, lx, ly),
		lanceur.get("facing", 0),
		praticable=lambda x, y: _passable(grid["cells"], x, y),
		vue=lambda x0, y0, x1, y1: _line_of_sight(grid["cells"], x0, y0, x1, y1),
	))
	autres = [p for p in combat_doc.get("joueurs", [])
			  if p is not principal and p.get("pos") and p.get("currentPV", 0) > 0
			  and any(c in cases for c in jetons.cases_emprise(p))]
	return [principal] + autres


def _partager_soin(combat_doc: dict, lanceur: dict, source: dict, effets: dict,
				   resultats: list) -> int:
	"""PARTAGE DE SOIN (`effets.partage_soin`, %) : le lanceur recueille une part des PV
	RÉELLEMENT rendus aux AUTRES bénéficiaires de ce lancement. Rend les PV reçus.

	Calqué sur le drain : assiette = PV effectivement rendus (un allié déjà plein ne
	rapporte rien), UNE fois par lancement sur la SOMME (jamais par bénéficiaire), crédit
	borné à `pv_max`. ⚠️ Le lanceur est exclu de l'assiette : dans sa propre zone il est
	déjà soigné, il ne se partage pas son soin à lui-même. ⚠️ Ligne de journal SÉPARÉE et
	nommant le lanceur (`currentPV` est dans `CHAMPS_ETAT`), à poser APRÈS le débit des PM.
	La régénération à durée n'est pas « rendue » au lancement : hors assiette."""
	pct = int(effets.get("partage_soin", 0) or 0)
	if pct <= 0:
		return 0
	lanceur_id = lanceur.get("id")
	somme = sum(int(r.get("pv_rendu", 0) or 0) for r in resultats or []
				if r and r.get("cible_id") != lanceur_id)
	avant = int(lanceur.get("currentPV", 0) or 0)
	lanceur["currentPV"] = min(int(lanceur.get("pv_max", avant) or avant),
							   avant + _soin_recu(lanceur, somme * pct // 100))
	recu = lanceur["currentPV"] - avant
	if recu > 0:
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": lanceur["nom"],
			"kind": "sys",
			"texte": f"{lanceur['nom']} recueille {recu} PV du soin partagé "
					 f"({(source or {}).get('nom', 'le sort')}).",
		}, lanceur))
	return recu


def _servir_zone_soutien(combat_doc: dict, lanceur: dict, principal: dict, source: dict,
						 effets: dict, zone: dict, grid: dict) -> list:
	"""Sert les alliés que la zone ajoute au bénéficiaire déjà traité. Rend leurs résultats.

	⚠️ À n'appeler qu'APRÈS que `principal` a reçu son dû (par `_lancer_sur_allie` pour une
	capacité `allie`, par la branche `soi` pour le lanceur) : il est en tête de la liste et
	volontairement sauté ici, sinon il encaisserait deux fois le même soin.
	"""
	return [_appliquer_soutien(combat_doc, lanceur, p, source, effets)
			for p in beneficiaires_de_zone(combat_doc, lanceur, principal, zone, grid)[1:]]


# ── Auras : passives à zone, POSITIONNELLES en combat ────────────────────────────
# Une aura (competences.est_aura) est portée par le snapshot de son émetteur (`auras`) et
# posée, sur chaque allié que sa zone couvre, comme une entrée VIVANTE d'`effets_actifs`
# marquée `aura: True` : régén, buffs et esquive passent alors par les chokepoints existants
# (`_tick_effets_combat`, `_refresh_snapshot_stats`, `cumul_effets` — donc NON cumulatives :
# deux prêtres qui se chevauchent ne soignent qu'une fois). L'entrée ne se décrémente pas et
# ne survit pas au combat (`_effets_a_reverser`).

def _entree_aura(aura: dict, emetteur: dict) -> dict:
	"""Entrée d'`effets_actifs` qu'une aura pose sur un allié couvert. `source_id` distingue
	les porteurs (deux prêtres = deux chips), le non-cumul tenant à `cumul_effets`."""
	return {
		"source_id": f"aura:{aura.get('id', '')}:{emetteur.get('id', '')}",
		"aura": True,
		"nom": aura.get("nom", "Aura"),
		"icon": aura.get("icon", "✨"),
		"buffs": dict(aura.get("buffs") or {}),
		"regen_pv": _regen_int(aura.get("regen_pv")),
		"regen_pm": _regen_int(aura.get("regen_pm")),
		"esquive": _eff_int(aura.get("esquive")),
		"restants": 0,
	}


def _entrees_aura_attendues(combat_doc: dict, grid: dict) -> dict:
	"""{id du snapshot: [entrées aura]} selon les positions du moment. Émetteur debout et
	placé seulement ; bénéficiaires = `beneficiaires_de_zone` ancrée sur l'émetteur (terrain,
	ligne de vue, alliés à terre écartés, jamais un monstre)."""
	attendues: dict = {}
	for emetteur in combat_doc.get("joueurs", []):
		auras = emetteur.get("auras") or []
		if not auras or not emetteur.get("pos") or emetteur.get("currentPV", 0) <= 0:
			continue
		for aura in auras:
			for p in beneficiaires_de_zone(combat_doc, emetteur, emetteur, aura.get("zone"), grid):
				attendues.setdefault(p.get("id"), []).append(_entree_aura(aura, emetteur))
	for j in combat_doc.get("joueurs", []):
		if en_fureur(j):
			attendues.setdefault(j.get("id"), []).append(_entree_aura(
				{"id": "fureur", "nom": "Fureur du blessé", "icon": "🩸", "buffs": j["fureur"]}, j))
	return attendues


# FUREUR (passive `fureur` {caract: Δ}) : ses buffs valent tant que le porteur est SOUS cette part
# de ses PV — posée et retirée par le recalcul des auras, comme une aura sur lui seul.
FUREUR_SEUIL_PCT = 30


def en_fureur(acteur: dict) -> bool:
	pv = acteur.get("currentPV", 0)
	return bool(acteur.get("fureur")) and 0 < pv * 100 <= acteur.get("pv_max", 0) * FUREUR_SEUIL_PCT


def _poser_entrees_aura(acteur: dict, voulues: list) -> bool:
	"""Remplace les entrées `aura` d'un acteur ; recalcule ses dérivées SEULEMENT si elles
	changent. Rend True s'il y a eu changement."""
	actifs = acteur.get("effets_actifs") or []
	if [e for e in actifs if e.get("aura")] == voulues:
		return False
	acteur["effets_actifs"] = [e for e in actifs if not e.get("aura")] + voulues
	_refresh_snapshot_stats(acteur)
	return True


def poser_auras_propres(snap: dict) -> None:
	"""Pose sur un snapshot SES PROPRES auras, sans grille : le porteur est toujours dans sa
	zone (ancrée sur lui). Sert le simulateur, dont le duel 1D n'a ni grille ni allié — sans
	quoi le banc d'essai ignorerait une aura que le jeu applique."""
	_poser_entrees_aura(snap, [_entree_aura(a, snap) for a in (snap.get("auras") or [])])


def _recalculer_auras(combat_doc: dict, grid: dict | None = None) -> None:
	"""Chokepoint unique des auras : remet les entrées `aura` de chaque allié en accord avec
	les positions et les vivants. Appelé au placement, en tête de tour, en fin d'action et
	à chaque KO. ⚠️ IDEMPOTENT : aucun allié n'est touché si ses entrées n'ont pas changé
	(CLAUDE.md §17) — sinon chaque appel relancerait `_refresh_snapshot_stats` pour rien."""
	joueurs = combat_doc.get("joueurs") or []
	porteurs = [j for j in joueurs if j.get("auras") or j.get("fureur")]
	if not porteurs and not any(e.get("aura") for j in joueurs
								for e in (j.get("effets_actifs") or [])):
		return
	if grid is None:
		grid = get_combat_grid(combat_doc)
	attendues = _entrees_aura_attendues(combat_doc, grid)
	for j in joueurs:
		_poser_entrees_aura(j, attendues.get(j.get("id"), []))


def skill_capacite(joueur: dict, source: dict, effets: dict, mode_jet: str, kind: str) -> int:
	"""Précision PHYSIQUE (`cc`/`cd`) d'un sort ou d'une compétence — SOURCE UNIQUE du moteur,
	du simulateur et des potentiels. `cd` ⇒ `cd` ; `cc` ⇒ `cc`, sauf une frappe MARTIALE de
	COMPÉTENCE (`kind == "competence"`, à dés), portée AVEC l'arme de mêlée
	(`_profil_emprunte`) : elle touche sous la typologie de cette arme — la main droite en
	combat à deux armes (premier de `coups_du_profil`)."""
	if mode_jet == "cd":
		return int(joueur.get("cd", 0) or 0)
	if kind == "competence":
		emprunte = _profil_emprunte(joueur, dict(source or {}, effets=effets))
		if emprunte is not None:
			return coups_du_profil(joueur, emprunte)[0][1]
	return int(joueur.get("cc", 0) or 0)


def arme_de_capacite(joueur: dict, source: dict, effets: dict, mode_jet: str, kind: str) -> dict | None:
	"""Profil de l'arme dont une capacité emprunte le CRITIQUE (`CLES_CRITIQUE`) — SOURCE UNIQUE
	du moteur et du simulateur : une frappe martiale de compétence, portée avec l'arme
	(`_profil_emprunte`, main droite à deux armes). Sort, magie, pur affaiblissement ⇒ None."""
	if kind != "competence" or mode_jet == "magique":
		return None
	profil = _profil_emprunte(joueur, dict(source or {}, effets=effets))
	return coups_du_profil(joueur, profil)[0][0] if profil is not None else None


# ── Défis résistibles ─────────────────────────────────────────────────────────────
# `effets.provocation_resistible` : la cible jette sa VOLONTÉ contre la `provocation_carac` du
# lanceur (Cha à défaut) ; `provocation_malus` retranche à ce jet. Résister ôte la provocation,
# les états mentaux et l'`abattre` du défi ; ses dégâts, eux, sont pris. Une espèce sans esprit
# y est insensible, un berserker y cède plus volontiers (Auteur, 24/12/2026).
# Lancé par un MONSTRE, le défi n'impose pas sa cible au joueur : `_malus_provoque`.
RESISTANCE_PROVOCATION_BASE = 40
RESISTANCE_PROVOCATION_BERSERKER = 15
MALUS_PROVOQUE = 20


def seuil_resistance_provocation(lanceur: dict, cible: dict, malus: int, carac: str = "") -> int:
	"""d100 ≤ seuil ⇒ la cible résiste. Bornes [5, 95] de tout jet du jeu."""
	vol = caracts_effectives(cible).get("Vol", _eff_int(cible.get("vol")))
	affront = caracts_effectives(lanceur).get(carac or "Cha", 0)
	if ia_monstre.berserker(cible.get("ia")):
		malus += RESISTANCE_PROVOCATION_BERSERKER
	return max(5, min(95, RESISTANCE_PROVOCATION_BASE + (vol - affront) // 2 - malus))


def _malus_provoque(combat_doc: dict, attaquant: dict, cible: dict) -> int:
	"""Points de toucher que perd un acteur PROVOQUÉ PAR UN MONSTRE encore debout quand il
	frappe un autre que lui ; le défi le plus récent l'emporte."""
	for entree in reversed((attaquant or {}).get("effets_actifs") or []):
		if entree.get("provocation"):
			provocateur = _get_monstre(combat_doc, entree.get("provocateur_id"))
			if provocateur is not None and _debout(provocateur):
				return 0 if provocateur is cible else MALUS_PROVOQUE
	return 0


def _resister_provocation(combat_doc: dict, lanceur: dict, cible: dict, effets: dict) -> dict:
	"""Jet de résistance ; rend les effets qui s'appliquent vraiment."""
	if _sans_esprit(cible):
		resiste, texte = True, f"🗿 {cible['nom']} n'a pas d'honneur à blesser : le défi glisse sur lui."
	else:
		seuil = seuil_resistance_provocation(lanceur, cible, _eff_int(effets.get("provocation_malus")),
											 effets.get("provocation_carac") or "")
		roll = random.randint(1, 100)
		resiste = roll <= seuil
		texte = ((f"🛑 {cible['nom']} garde son sang-froid et ignore le défi "
				  if resiste else f"💢 {cible['nom']} ne supporte pas l'affront ")
				 + f"(jet {roll} / résistance {seuil}).")
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": cible["nom"], "kind": "sys", "texte": texte,
	}, cible))
	if not resiste:
		return effets
	return {k: v for k, v in effets.items()
			if k not in ("provocation", "abattre") and k not in ETATS_MENTAUX}


# ── Lutte : deux corps tenus au contact ───────────────────────────────────────────
def _etreinte(combat_doc: dict, acteur: dict) -> dict | None:
	"""L'autre corps de la lutte où `acteur` est pris, None sinon. DÉRIVÉE de l'entrée `lutte`
	du monstre : elle cesse d'elle-même si l'un tombe ou s'ils ne se touchent plus."""
	for monstre in combat_doc.get("monstres") or []:
		entree = next((e for e in monstre.get("effets_actifs") or [] if e.get("lutte")), None)
		if entree is None or not _debout(monstre):
			continue
		lutteur = _get_joueur(combat_doc, entree.get("etreint_par"))
		if lutteur is None or not _debout(lutteur) or _cheby(lutteur, monstre) > 1:
			continue
		if acteur is monstre:
			return lutteur
		if acteur is lutteur:
			return monstre
	return None


def _resoudre_coup_capacite(combat_doc: dict, joueur: dict, monstre: dict, source: dict,
							effets: dict, notation: str, mode_jet: str, canal: str,
							textes: dict, noms: dict) -> tuple:
	"""UN coup de capacité offensive sur UNE cible : jet, dégâts, journal, part à durée.

	Chokepoint partagé par les branches `sort` et `competence` de `resolve_action`, et
	rejoué une fois par cible d'une zone d'effet. Ne touche NI les PM, NI le compteur
	d'actions, NI la furtivité, NI la victoire : tout cela est propre au lancement, pas
	au coup, et se paie une seule fois même quand la zone frappe cinq ennemis.

	⚠️ `notation` est calculée par l'appelant (une compétence de contact y ajoute les dés
	de l'arme) : elle ne dépend pas de la cible, la recalculer par victime serait faux
	pour rien. En revanche la LOCALISATION et le jet de toucher sont retirés pour chacune
	— une boule de feu peut griller l'un et manquer l'autre.

	Rend `(resultat, jet)`.
	"""
	if mode_jet == "magique":
		seuil = _magic_hit_threshold(joueur.get("toucher_magique", 0)
									 - _malus_provoque(combat_doc, joueur, monstre), monstre.get("pm_def", 0))
	else:
		skill = skill_capacite(joueur, source, effets, mode_jet, canal) - _malus_provoque(combat_doc, joueur, monstre)
		seuil = _hit_threshold(skill, _defense_physique(monstre))
	furtif_coup = _attaque_furtive(joueur, monstre)
	resistible = _eff_int((effets or {}).get("provocation_resistible")) > 0
	if resistible and provocation_pure(effets):
		# DÉFI PUR : rien à toucher — la volonté de la cible est le seul jet (ci-dessous).
		jet = {"roll": 0, "seuil": seuil, "touche": True, "critique": False, "fumble": False,
			   "mult_degats": 1, "furtif": False}
	else:
		jet = _resoudre_jet(joueur, monstre, seuil, furtif=furtif_coup,
							arme=arme_de_capacite(joueur, source, effets, mode_jet, canal))
	_marquer_agression(monstre, joueur, combat_doc, furtif_coup, source)
	ctx = {"acteur": joueur["nom"], "cible": monstre["nom"], "roll": jet["roll"],
		   "seuil": seuil, "ou": "", "dmg": 0,
		   "pv": monstre["currentPV"], "pv_max": monstre["pv_max"], **noms}
	anim = (source or {}).get("animation")

	if not jet["touche"]:
		cle = "fumble" if jet["fumble"] else "miss"
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": cle,
			"texte": textes[cle].format(**ctx),
		}, cle, monstre.get("id", ""), acteur_id=joueur.get("id", "")), joueur))
		return {"hit": False, "fumble": jet["fumble"], "roll": jet["roll"], "seuil": seuil,
				"cible": monstre["nom"], "cible_id": monstre.get("id")}, jet

	if notation:
		touchee, ctx["ou"] = localiser_coup(joueur, monstre)
		dmg = calculer_degats(joueur, monstre, notation, jet["mult_degats"], mode_jet,
							  zone=touchee)
	else:
		dmg = 0   # capacité de pur debuff : elle touche sans blesser
	avant_pv = monstre["currentPV"]
	monstre["currentPV"] = max(0, monstre["currentPV"] - dmg)
	_concentration_monstre(combat_doc, monstre, joueur, dmg)
	ctx["dmg"] = dmg
	ctx["pv"] = monstre["currentPV"]
	if notation:
		_ailes_touchees(combat_doc, monstre, touchee, avant_pv)

	# ── DÉGÂTS AUX PM ────────────────────────────────────────────────────────────
	# « Ils ne réduisent pas directement les PV. » Un sort peut porter les deux à la fois
	# (Éclair siphonnant : 10 aux PV et 5 aux PM).
	# ⚠️ AUCUNE soustraction des PA : une armure n'arrête pas une siphonie. C'est pour cela
	# que le jet passe par `roll_dice` en direct et non par `calculer_degats`.
	dmg_pm = 0
	notation_pm = (effets or {}).get("degats_pm") or ""
	if notation_pm:
		dmg_pm = int(roll_dice(notation_pm) * jet["mult_degats"])
		avant_pm = _eff_int(monstre.get("currentPM"))
		monstre["currentPM"] = max(0, avant_pm - dmg_pm)
		dmg_pm = avant_pm - monstre["currentPM"]

	# ── DRAIN ────────────────────────────────────────────────────────────────────
	# « Le drain ne récupère que sur les dégâts EFFECTIVEMENT infligés, et non sur les
	# dégâts théoriques du sort. » D'où l'écart réel de PV (`avant_pv − currentPV`) et non
	# `dmg` : le `max(0, …)` ci-dessus fait qu'un coup mortel de 40 sur une cible à 5 PV ne
	# nourrit le lanceur que de 5.
	# ⚠️ Rendu par la fonction, jamais crédité ici : le contrat de ce chokepoint est de ne
	# toucher ni les PM du lanceur, ni son action, ni sa furtivité, ni la victoire — et le
	# plafond `drain_max` vaut UNE FOIS PAR LANCEMENT, pas une fois par victime d'une zone.
	inflige = avant_pv - monstre["currentPV"]
	drain_pv = (inflige * _eff_int((effets or {}).get("drain_pv"))) // 100
	drain_pm = (inflige * _eff_int((effets or {}).get("drain_pm"))) // 100

	if dmg and monstre["currentPV"] <= 0:
		monstre["vivant"] = False
		cle, kind, geles = ("kill_crit" if jet["critique"] else "kill"), "kill", (joueur, monstre)
	elif dmg:
		cle = "crit" if jet["critique"] else "hit"
		kind, geles = cle, (joueur, monstre)
	else:
		# La ligne posée juste après par `_appliquer_effet_sur_cible` dira ce que la
		# cible encaisse ; celle-ci ne gèle donc PAS la cible (elle ne la change pas).
		cle, kind, geles = "prend", "hit", (joueur,)
	sournois = libelle_sournois(jet)
	if sournois and cle in ("kill_crit", "crit"):
		cle, ctx["sournois"] = f"{cle.split('_')[0]}_sournois", sournois
	combat_doc["log"].append(_avec_etat(_avec_vfx({
		"tour": combat_doc["tour"],
		"acteur": joueur["nom"],
		"kind": kind,
		"texte": textes[cle].format(**ctx),
	}, canal, monstre.get("id", ""), anim, joueur.get("id", "")), *geles))

	# Ligne PROPRE aux dégâts de PM : `currentPM` est dans `CHAMPS_ETAT`, donc l'anneau de
	# mana de la cible ne bougera qu'à la révélation de cette ligne-ci. La fondre dans la
	# ligne de dégâts ferait chuter les deux jauges d'un coup, sans dire pourquoi.
	if dmg_pm:
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "hit",
			"texte": f"{monstre['nom']} voit sa magie se vider : −{dmg_pm} PM "
					 f"({monstre['currentPM']}/{monstre.get('pm_max', 0)}).",
		}, monstre))

	# Part à DURÉE sur la CIBLE : posée seulement si la capacité a TOUCHÉ, et jamais sur
	# une cible que le même coup vient d'abattre.
	volait = _can_fly(monstre)
	if resistible and _debout(monstre):
		effets = _resister_provocation(combat_doc, joueur, monstre, effets)
	if _eff_int((effets or {}).get("lutte")) and jetons.est_grand(monstre):
		effets = {**effets, "lutte": 0}   # on n'enlace pas une bête de plusieurs cases
	effet_cible = _appliquer_effet_sur_cible(combat_doc, monstre, source, effets,
											 combat_doc["tour"])
	if effet_cible and effet_cible.get("abattu") and volait:
		# ABATTRE : le volant touché est cloué au sol (`_can_fly` lit l'entrée) — et s'il
		# surplombe une falaise, il y tombe, un dé par case, par le chokepoint de la chute.
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys",
			"texte": f"🪢 {monstre['nom']} est cloué au sol : il ne peut plus voler.",
		}, monstre))
		_atterrir(combat_doc, monstre)
	if effet_cible and effet_cible.get("provocation"):
		# L'entrée EST celle des `effets_actifs` du monstre (`poser_effet` la stocke telle
		# quelle) : la timbrer ici suffit. Relancer la même capacité la remplace — donc le
		# dernier qui provoque avec elle devient la cible.
		effet_cible["provocateur_id"] = joueur.get("id")
	if effet_cible and effet_cible.get("lutte"):
		effet_cible["etreint_par"] = joueur.get("id")
	if effet_cible and any(effet_cible.get(c) for c in ETATS_MENTAUX):
		# Auteur de l'état : la DÉROUTE fuit devant lui (`_tour_en_deroute`).
		effet_cible["etat_par"] = joueur.get("id")
	return {"hit": True, "dmg": dmg, "critique": jet["critique"],
			"cible": monstre["nom"], "cible_id": monstre.get("id"),
			"cible_pv": monstre["currentPV"],
			# Remontés au LANCEMENT, qui seul sait plafonner et créditer une fois.
			"dmg_pm": dmg_pm, "cible_pm": _eff_int(monstre.get("currentPM")),
			"drain_pv": drain_pv, "drain_pm": drain_pm,
			"effet_cible": dict(effet_cible) if effet_cible else None}, jet


def _resoudre_capacite_offensive(combat_doc: dict, joueur: dict, cibles: list,
								 source: dict, effets: dict, notation: str,
								 mode_jet: str, canal: str, textes: dict,
								 noms: dict) -> tuple:
	"""Le coup ci-dessus, joué sur CHAQUE cible de la zone. Rend `(resultat, jet_principal)`.

	Le résultat est celui de la cible DÉSIGNÉE (premier élément), enrichi de `cibles` —
	la liste complète — dès qu'il y en a plus d'une. Le client garde donc exactement le
	payload qu'il lisait avant pour une capacité mono-cible.

	⚠️ **Seul le jet de la cible désignée peut faire échouer critiquement le lanceur.**
	Chaque victime a bien son propre jet (elles n'ont ni la même défense ni la même
	chance), mais faire du fumble une loterie à N tirages punirait les zones larges
	exactement parce qu'elles sont larges — un cône de cinq cases deviendrait le geste le
	plus dangereux du jeu pour celui qui le lance.
	"""
	resultats = []
	jet_principal = None
	for cible in cibles:
		res, jet = _resoudre_coup_capacite(combat_doc, joueur, cible, source, effets,
										   notation, mode_jet, canal, textes, noms)
		if jet_principal is None:
			jet_principal = jet
		resultats.append(res)
	principal = dict(resultats[0])
	if len(resultats) > 1:
		principal["cibles"] = resultats
	# DRAIN : sommé sur toutes les victimes, plafonné UNE FOIS PAR LANCEMENT, puis crédité
	# au lanceur. ⚠️ C'est ici et pas dans `_resoudre_coup_capacite` : `drain_max` est le
	# plafond du SORT, pas celui de chaque victime — sinon une zone de cinq ennemis
	# rendrait cinq fois le plafond, et le sort le plus large serait aussi le plus
	# nourrissant.
	total_pv = sum(_eff_int(r.get("drain_pv")) for r in resultats)
	total_pm = sum(_eff_int(r.get("drain_pm")) for r in resultats)
	plafond = _eff_int((effets or {}).get("drain_max"))
	if plafond:
		total_pv = min(total_pv, plafond)
		total_pm = min(total_pm, plafond)
	if total_pv or total_pm:
		avant_pv, avant_pm = joueur["currentPV"], _eff_int(joueur.get("currentPM"))
		# Clampés aux max du lanceur : un drain ne fait pas déborder une jauge.
		joueur["currentPV"] = min(joueur.get("pv_max", avant_pv), avant_pv + _soin_recu(joueur, total_pv))
		joueur["currentPM"] = min(joueur.get("pm_max", avant_pm), avant_pm + total_pm)
		gains = " / ".join(s for s in (
			f"+{joueur['currentPV'] - avant_pv} PV" if joueur["currentPV"] != avant_pv else "",
			f"+{joueur['currentPM'] - avant_pm} PM" if joueur["currentPM"] != avant_pm else "",
		) if s)
		if gains:
			combat_doc["log"].append(_avec_etat({
				"tour": combat_doc["tour"],
				"acteur": joueur["nom"],
				"kind": "sys",
				"texte": f"{joueur['nom']} draine la vie de ses victimes ({gains}).",
			}, joueur))
		principal["drain"] = {"pv": joueur["currentPV"] - avant_pv,
							  "pm": joueur["currentPM"] - avant_pm}
	return principal, jet_principal


# Ce qui tient lieu d'attaquant au POISON dans `_traiter_ko` (aucune Chance, aucun camp).
POISON_ATTAQUANT = {"id": "poison", "nom": "Poison", "ch": 0}


def _tick_effets_combat(combat_doc: dict, acteur: dict) -> None:
	"""Début de tour d'un acteur : régén des effets, décrément, purge, recalcul.

	La `duree` compte donc en TOURS DU PORTEUR — même nombre qu'en exploration (où elle
	compte les déplacements), et indépendante du nombre de combattants.
	"""
	actifs = acteur.get("effets_actifs") or []
	# Régén PERMANENTE portée par le snapshot (objet équipé, passives) : elle joue à CHAQUE
	# tour, y compris sans le moindre effet à durée en cours — sortir en tête sur `not actifs`
	# la ferait disparaître dès qu'un focus magique est la seule source du porteur.
	# ⚠️ `.get(..., 0)` : un combat déjà en base n'a pas ces champs (aucune migration).
	base_pv = _regen_int(acteur.get("regen_pv_base"))
	base_pm = _regen_int(acteur.get("regen_pm_base"))
	if not actifs and not (base_pv or base_pm):
		return
	tour = int(combat_doc.get("tour", 0) or 0)

	# 1. Régénération (avant le décrément : un effet à 1 restant soigne une dernière fois).
	# ⚠️ Même arithmétique que `consommables.regen_bonus`, dont ceci est le pendant en
	# combat : les sources PERMANENTES s'ADDITIONNENT, le non-cumul (meilleure régén seule)
	# ne joue qu'ENTRE effets à durée. Les faire cumuler autrement ferait diverger la régén
	# d'un tour de combat de celle d'un tour de monde, pour un même porteur.
	cumul = cumul_effets(actifs)
	pv = base_pv + cumul["regen_pv"]
	pm = base_pm + cumul["regen_pm"]
	# Tombé juste avant (zone persistante du même début de tour) : ni régén qui relèverait un
	# corps à terre, ni poison sur un mort.
	if (pv or pm) and _debout(acteur):
		avant_pv, avant_pm = acteur.get("currentPV", 0), acteur.get("currentPM", 0)
		# Régén NETTE signée : négative = POISON. Aucun jet, aucune armure, ni lien de vie ni
		# test de concentration — un poison n'est pas un coup (même parti pris que `cout_pv`).
		# Planchers 0 : en combat, le poison peut mettre à terre ou tuer.
		acteur["currentPV"] = max(0, min(acteur.get("pv_max", avant_pv), avant_pv + _soin_recu(acteur, pv)))
		acteur["currentPM"] = max(0, min(acteur.get("pm_max", avant_pm), avant_pm + pm))
		d_pv = acteur["currentPV"] - avant_pv
		d_pm = acteur["currentPM"] - avant_pm
		gains = " / ".join(s for s in (
			f"+{d_pv} PV" if d_pv > 0 else "", f"+{d_pm} PM" if d_pm > 0 else "") if s)
		pertes = " / ".join(s for s in (
			f"−{-d_pv} PV" if d_pv < 0 else "", f"−{-d_pm} PM" if d_pm < 0 else "") if s)
		nom = acteur.get("nom", "?")
		if gains:
			combat_doc.setdefault("log", []).append(_avec_etat({
				"tour": tour, "acteur": nom, "kind": "sys",
				"texte": f"{nom} régénère ({gains}).",
			}, acteur))
		if pertes:
			mort = acteur["currentPV"] <= 0
			est_monstre = str(acteur.get("id") or "").startswith("monstre_")
			if mort and est_monstre:
				acteur["vivant"] = False
			combat_doc.setdefault("log", []).append(_avec_etat({
				"tour": tour, "acteur": nom, "kind": "kill" if (mort and est_monstre) else "hit",
				"texte": (f"☠ {nom} succombe au poison !" if (mort and est_monstre)
						  else f"☠ {nom} souffre du poison ({pertes})."),
			}, acteur))
			if mort:
				if est_monstre:
					_check_victory(combat_doc)
				else:
					_traiter_ko(combat_doc, acteur, POISON_ATTAQUANT)
				# Mort du poison : plus rien à décompter, son tour ne se jouera pas — sauf
				# relevé par sa RENAISSANCE (`_renaitre`).
				if acteur["currentPV"] <= 0:
					return

	# 2. Décrément + purge. Une entrée posée CE tour-ci est épargnée — une entrée MAINTENUE
	# aussi, et pour toujours : sa durée n'est pas un compte à rebours mais la capacité de
	# son lanceur à payer l'entretien (cf. `_payer_maintiens`, qui la retire quand il ne le
	# peut plus). La décrémenter ferait tomber le sort au bout de `duree` tours alors même
	# que le mage paie, ce qui est exactement ce que « sort maintenu » exclut. Une AURA non
	# plus : elle dure tant que sa zone couvre le porteur (`_recalculer_auras`). Une entrée en
	# TEMPS RÉEL (`expire_a`, réveil chez soi) ne s'use pas au tour : elle tombe à l'échéance.
	restants, expires = [], []
	maintenant = now_epoch()
	for eff in actifs:
		if eff.get("maintenu") or eff.get("aura") or int(eff.get("pose_tour", -1)) == tour:
			restants.append(eff)
			continue
		if en_temps_reel(eff):
			(restants if effet_en_cours(eff, maintenant) else expires).append(eff)
			continue
		eff["restants"] = _eff_int(eff.get("restants")) - 1
		(restants if eff["restants"] > 0 else expires).append(eff)
	acteur["effets_actifs"] = restants

	# 3. Les dérivées suivent (un buff expiré doit cesser de compter immédiatement).
	# ⚠️ AVANT les lignes de dissipation : elles portent l'état de l'acteur, qui n'est
	# arrêté qu'une fois les max recalculés et les PV/PM re-clampés.
	if expires:
		_refresh_snapshot_stats(acteur)

	for eff in expires:
		combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
			"tour": tour, "acteur": acteur.get("nom", "?"), "kind": "sys",
			"texte": f"{eff.get('icon', '✨')} {eff.get('nom', 'Effet')} se dissipe "
					 f"({acteur.get('nom', '?')}).",
		}, "dissipation", acteur.get("id", "")), acteur))
	# Fin d'un VOL au-dessus d'une falaise : chute (APRÈS la ligne de dissipation).
	if any(eff.get("vol") for eff in expires):
		_atterrir(combat_doc, acteur)


# ── Grille de combat ─────────────────────────────────────────────────────────
# Terrain cells[y][x] : -1 inaccessible, 0 inaccessible sauf vol, 1 accessible,
# 3 = falaise (infranchissable au sol, mais transparente à la vision : on tire/lance
# un sort par-dessus), n>1 accessible sous condition. Deux prédicats distincts :
# `_walkable` (déplacement, exclut les falaises sauf vol) et `_passable` (vision, seuil
# >= 1, donc une falaise ne bloque pas la ligne de vue).
DEFAULT_GRID_W = 13
DEFAULT_GRID_H = 11
TERRAIN_FALAISE = 3


def _can_fly(actor: dict) -> bool:
	"""L'acteur peut-il franchir les falaises ? `volant` (ailes d'une espèce, posé par
	`_appliquer_couvert`) OU `vol_magique` (sort de vol, dérivé de ses effets vivants par
	`_refresh_snapshot_stats`). ⚠️ La lévitation ignore le COUVERT : seules les ailes s'y
	replient. ⚠️ Un acteur ABATTU (`vol.abattu`, effet `abattre`) ne vole plus, ni d'ailes ni
	de magie, tant que l'entrée vit : à son expiration il reprend l'air sans rien d'autre."""
	if vol_util.abattu(actor):
		return False
	# AILES BRISÉES (utils/parties_corps.py) : plus de vol d'espèce ; la magie porte encore.
	if actor.get("ailes_brisees"):
		return bool(actor.get("vol_magique"))
	return bool(actor.get("volant") or actor.get("vol_magique"))


# ── Vol et couvert ───────────────────────────────────────────────────────────
# Une espèce taguée `vol` (dragon, griffon, pégase…) VOLE : aucun terrain praticable (`>= 1`)
# ne la bloque, falaise comprise. Mais dans un lieu COUVERT (tag `couvert` : grotte,
# catacombes…) elle ne peut pas déployer ses ailes : elle marche, et lourdement — V // 3 et
# actions // 3. Un dragon ne vole pas dans une grotte.
#   • `vol_espece` est posé sur le snapshot à sa CONSTRUCTION (monstre, invocation) ou à
#     l'entrée (monture, depuis son espèce) ; clé ABSENTE sinon : un snapshot ordinaire reste
#     celui d'avant, à la lettre.
#   • `combat_doc["couvert"]` se décide à l'entrée et à chaque changement d'étage, depuis les
#     tags du LIEU du combat (battle map ∪ tags de zone). Absent (combat d'avant) ⇒ découvert.
#   • ⚠️ V // 3 est appliqué dans `_refresh_snapshot_stats`, APRÈS les buffs : c'est lui qui
#     recompose déplacement et initiative, et un buff de V qui expire ne doit pas effacer
#     l'entrave. `actions_max`, lui, est FIGÉ au snapshot (cf. `_refresh_snapshot_stats`) :
#     sa valeur d'origine est gardée dans `actions_max_libre`, pour la rendre à un étage
#     découvert.
TAG_ESPECE_VOL = "vol"
TAG_LIEU_COUVERT = "couvert"
COUVERT_DIVISEUR = 3


def espece_vole(espece: dict | None) -> bool:
	"""L'espèce vole-t-elle ? Tag `vol` sur le doc `espece:*`."""
	return TAG_ESPECE_VOL in ((espece or {}).get("tags") or [])


def lieu_couvert(*listes_tags) -> bool:
	"""Le lieu du combat est-il COUVERT ? Vrai si l'une des listes de tags porte `couvert`
	(battle map, zone d'exploration, étage)."""
	return any(TAG_LIEU_COUVERT in (tags or []) for tags in listes_tags)


def _appliquer_couvert(acteur: dict, couvert: bool) -> None:
	"""Pose l'état de vol d'un acteur selon le lieu. Sans `vol_espece`, ne touche à RIEN.
	Réversible : appelé à chaque changement d'étage, il rend ailes et actions à un étage
	découvert. Mute sans sauvegarder."""
	if not acteur.get("vol_espece"):
		return
	acteur["volant"] = not couvert
	if couvert:
		acteur["sous_couvert"] = True
	else:
		acteur.pop("sous_couvert", None)
	libre = int(acteur.setdefault("actions_max_libre", acteur.get("actions_max", 1)) or 1)
	acteur["actions_max"] = max(1, libre // COUVERT_DIVISEUR) if couvert else libre
	# Dérivées (V // 3 : déplacement, initiative…) puis budget du tour sur le nouveau max.
	_refresh_snapshot_stats(acteur)
	_refresh_actions(acteur)


def _open_grid(w: int = DEFAULT_GRID_W, h: int = DEFAULT_GRID_H) -> dict:
	"""Grille entièrement praticable (terrain ouvert, fallback sans battle map)."""
	return {"dims": {"x": w, "y": h}, "cells": [[1] * w for _ in range(h)]}


def _passable(cells: list, x: int, y: int) -> bool:
	"""Case transparente à la vision (`>= 1`) : une falaise (3) n'arrête pas un projectile,
	seul un mur (`< 1`) le fait. Prédicat de LIGNE DE VUE uniquement — pour le déplacement
	voir `_walkable`."""
	if not cells or y < 0 or y >= len(cells):
		return False
	row = cells[y]
	if x < 0 or x >= len(row):
		return False
	if row[x] < 1:
		return False
	# Un MUR dressé et plein (utils/murs.py) coupe la vue comme un mur de terrain.
	return not (isinstance(cells, murs_util.GrilleMuree) and cells.opaque(x, y))


def _walkable(cells: list, x: int, y: int, flying: bool = False, ailes: bool = False) -> bool:
	"""Case franchissable au DÉPLACEMENT : praticable (`>= 1`) et, sauf vol, pas une falaise.
	`ailes` (`_ailes_deployees`) : un PILIER ISOLÉ se survole aussi (`_pilier_isole`)."""
	if not cells or y < 0 or y >= len(cells):
		return False
	row = cells[y]
	if x < 0 or x >= len(row):
		return False
	val = row[x]
	if val < 1:
		return ailes and _pilier_isole(cells, x, y)
	return flying or ailes or val != TERRAIN_FALAISE


# ── Ailes déployées : se faufiler entre les piliers ──────────────────────────────
# Un volant À DÉCOUVERT n'est arrêté que par une LIGNE de cases à 0 : un pilier isolé (un
# arbre, une colonne — aucun autre 0 parmi ses 8 voisines) passe sous ses ailes, emprise
# comprise. Deux 0 qui se touchent, même en diagonale, font une ligne et bloquent.
#   • Ailes d'ESPÈCE seules (`volant`, posé par `_appliquer_couvert`) : sous couvert,
#     abattu ou ailes brisées, rien ne change ; le vol MAGIQUE non plus (la marche du joueur
#     est `scripts/deplacement.js`, intact).
#   • `nav` : seuls ses COINS (pas diagonal) cèdent ; un mur fin cardinal arrête toujours.
#     Un coin interdit entre deux 0 orthogonaux reste interdit (ce serait franchir une ligne).
#     Jamais plus strict que la marche : un pas que `nav` permet reste permis.
#   • Ligne de vue inchangée : le pilier arrête toujours les tirs.
#   • Serveur seul : seuls des acteurs joués par le serveur portent des ailes d'espèce
#     (monstres, invocations) ; un volant abattu au-dessus d'un pilier en chute (`_atterrir`).

def _ailes_deployees(actor: dict) -> bool:
	"""L'acteur vole-t-il de ses AILES, à découvert ? (`volant` est faux sous couvert.)"""
	return (bool(actor.get("volant")) and not actor.get("ailes_brisees")
			and not vol_util.abattu(actor))


def _mur(cells: list, x: int, y: int) -> bool:
	"""Case DANS la grille et à 0 (le hors-grille n'est pas un mur : c'est la borne)."""
	return 0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x] < 1


def _pilier_isole(cells: list, x: int, y: int) -> bool:
	"""(x, y) est-il un 0 sans aucun autre 0 parmi ses 8 voisines ?"""
	return _mur(cells, x, y) and not any(
		_mur(cells, x + dx, y + dy) for dx, dy in MOVE_OFFSETS)


def _pas_nav_ok(nav: dict, cells: list, x: int, y: int, dx: int, dy: int,
				ailes: bool = False) -> bool:
	"""Pas (dx, dy) depuis (x, y) permis par la carte. Sans `ailes` : `nav_allows`, à la
	lettre. Avec : un pas diagonal ignore aussi les coins du `nav`, sauf entre deux 0 (une
	ligne). Jamais plus strict que la marche : ce que `nav` permet reste permis."""
	if nav_allows(nav, x, y, dx, dy):
		return True
	return bool(ailes and dx and dy) and not (_mur(cells, x + dx, y) and _mur(cells, x, y + dy))


def _cheby(a: dict, b: dict) -> int:
	"""Distance de Chebyshev entre deux ACTEURS — entre leurs EMPRISES (utils/jetons.py).
	Chokepoint unique de toutes les portées et adjacences du moteur : deux 1x1 donnent
	exactement l'écart case à case d'avant, un grand jeton se touche par n'importe quel bord."""
	return jetons.distance(a, b)


def _line_of_sight(cells: list, x0: int, y0: int, x1: int, y1: int) -> bool:
	"""Ligne de vue libre entre deux cases (tracé de Bresenham).

	Bloquée si une case INTERMÉDIAIRE (hors extrémités) n'est pas praticable
	(`cells < 1`) — un mur arrête le projectile. `nav` n'est pas consulté : le tir
	survole les coins nav-bloqués, seul le terrain (murs) bloque la trajectoire.
	"""
	dx = abs(x1 - x0)
	dy = abs(y1 - y0)
	sx = 1 if x0 < x1 else -1
	sy = 1 if y0 < y1 else -1
	err = dx - dy
	x, y = x0, y0
	while True:
		if (x, y) != (x0, y0) and (x, y) != (x1, y1) and not _passable(cells, x, y):
			return False
		if x == x1 and y == y1:
			return True
		e2 = 2 * err
		if e2 > -dy:
			err -= dy
			x += sx
		if e2 < dx:
			err += dx
			y += sy


def _vue_acteurs(cells: list, a: dict, b: dict) -> bool:
	"""Ligne de vue entre deux ACTEURS : vraie si AU MOINS UNE paire (case de a, case de b)
	se voit. Deux 1x1 ⇒ exactement `_line_of_sight` d'une case à l'autre ; un grand jeton
	dépasse d'un mur tant qu'une de ses cases reste à découvert."""
	# Une case d'emprise HORS carte ne voit ni n'est vue (bord de carte, utils/jetons.py).
	def en_grille(c):
		return 0 <= c[1] < len(cells) and 0 <= c[0] < len(cells[c[1]])
	cases_a = [c for c in jetons.cases_emprise(a) if en_grille(c)] if cells else jetons.cases_emprise(a)
	cases_b = [c for c in jetons.cases_emprise(b) if en_grille(c)] if cells else jetons.cases_emprise(b)
	return any(_line_of_sight(cells, x0, y0, x1, y1)
			   for (x0, y0) in cases_a for (x1, y1) in cases_b)


# ── Orientation : on ne frappe pas dans son dos ──────────────────────────────────
# Un acteur porte un DEVANT : le `facing` d'un acteur piloté par le joueur (la caméra,
# action `tourner`), le `cap` d'un acteur joué par le serveur (monstre, invocation —
# posé face au groupe au placement, suivi à chaque pas). Devant, et les cases DIRECTEMENT
# à gauche et à droite, se frappent ; dès une rangée en arrière, il faut pivoter.
# ⚠️ Un quart de tour suffit toujours : la cible dans le dos passe sur le côté.

def _axe_acteur(acteur: dict) -> tuple:
	"""Axe monde du devant d'un acteur : son `facing` s'il en porte un (ou, camp du joueur,
	s'il n'a pas encore de `cap` — défaut 0, le Nord), sinon son `cap` (défaut `jetons`)."""
	camp_joueur = str(acteur.get("id", "")).startswith("joueur_")
	if "facing" in acteur or (camp_joueur and "cap" not in acteur):
		return axe_facing(acteur.get("facing", 0))
	return jetons.CAPS[jetons.cap_de(acteur)]


def _dans_le_dos(a: dict, b: dict) -> bool:
	"""`b` est-il TOUT ENTIER derrière la rangée arrière de `a` ? Projection des emprises
	sur l'axe de `a` : les côtés (projection égale) et les diagonales avant passent.
	`a` en HÉRISSON (dos à dos, `_alerte_dos_a_dos`) n'a plus de dos."""
	if a.get("herisson"):
		return False
	fx, fy = _axe_acteur(a)
	arriere = min(x * fx + y * fy for (x, y) in jetons.cases_emprise(a))
	return max(x * fx + y * fy for (x, y) in jetons.cases_emprise(b)) < arriere


def _peut_frapper(cells: list, a: dict, b: dict) -> bool:
	"""Chokepoint de TOUT coup porté (arme, capacité offensive, IA) hors portée : ligne de
	vue — en mêlée aussi, un fouet ne frappe pas à travers un mur — et cible pas dans le dos."""
	return _vue_acteurs(cells, a, b) and not _dans_le_dos(a, b)


def _refus_frappe(cells: list, a: dict, b: dict) -> str | None:
	"""Message de refus d'un coup du joueur sur `b`, ou None s'il peut frapper."""
	if not _vue_acteurs(cells, a, b):
		return "Ligne de vue obstruée."
	if _dans_le_dos(a, b):
		return "Cible dans votre dos : pivotez d'abord."
	return None


def _traversable_par(occupant: dict, traversant: dict | None) -> bool:
	"""`traversant` peut-il passer sur les cases d'`occupant` ? Seul un joueur JOUABLE, et
	seulement sur un grand allié NON JOUABLE (monture, personne escortée, invocation de plus
	d'une case) : l'échange de places qui débloque un 1x1 est géométriquement impossible avec
	un 2x2, qui enfermerait sinon le groupe. Les monstres, eux, n'y passent jamais."""
	return (traversant is not None and traversant.get("jouable", True) is not False
			and occupant.get("jouable") is False and jetons.est_grand(occupant))


def _occupied_set(combat_doc: dict, exclude: dict | None = None,
				  traversant: dict | None = None) -> set:
	"""Ensemble des (x,y) occupés par des acteurs vivants (hors `exclude`) — TOUTES les cases
	de chaque emprise. `traversant` (un joueur qui se déplace) ignore les grands alliés non
	jouables, qu'il a le droit de traverser (`_traversable_par`). Les MURS dressés comptent
	aussi (utils/murs.py), sauf pour un volant ou, s'ils sont `passe_allies`, pour le groupe."""
	acteur = exclude or traversant
	occ = murs_util.cases_bloquees(combat_doc, acteur, acteur is not None and _can_fly(acteur))
	return occ | _corps_occupes(combat_doc, exclude, traversant)


def _corps_occupes(combat_doc: dict, exclude: dict | None = None,
				   traversant: dict | None = None) -> set:
	"""Les seules cases prises par des CORPS — `_occupied_set` sans les murs dressés."""
	occ = set()
	for j in combat_doc["joueurs"]:
		if j is not exclude and j.get("currentPV", 1) > 0 and not _traversable_par(j, traversant):
			occ.update(jetons.cases_emprise(j))
	for m in combat_doc["monstres"]:
		if m is not exclude and m["vivant"]:
			occ.update(jetons.cases_emprise(m))
	return occ


def _occupied_at(combat_doc: dict, x: int, y: int, traversant: dict | None = None) -> bool:
	return (x, y) in _occupied_set(combat_doc, traversant=traversant)


def _allie_echangeable(combat_doc: dict, x: int, y: int) -> dict | None:
	"""L'acteur NON JOUABLE (monture, personne escortée) vivant sur (x,y), ou None.

	⚠️ `jouable is False` STRICTEMENT : un joueur ordinaire n'a pas la clé, et un
	`.get("jouable")` falsy rendrait tout le groupe échangeable. Un compagnon jouable
	garde sa case — il a son propre tour pour s'en aller — et un monstre encore plus.
	⚠️ 1x1 SEULEMENT : un grand allié ne s'échange pas, il se traverse (`_traversable_par`)."""
	for j in combat_doc["joueurs"]:
		if (j.get("jouable") is False and j.get("currentPV", 1) > 0
				and not jetons.est_grand(j) and jetons.couvre(j, x, y)):
			return j
	return None


def _echange_possible(cells: list, a: dict, b: dict) -> bool:
	"""Deux acteurs peuvent-ils PERMUTER leurs cases ? Chacun doit pouvoir TENIR sur celle
	de l'autre — `_walkable` avec le vol de CELUI QUI ARRIVE, dans les deux sens. Un joueur
	volant posé sur une falaise n'échange donc pas avec une monture qui l'y suivrait mal."""
	return (_walkable(cells, b["pos"]["x"], b["pos"]["y"], _can_fly(a))
			and _walkable(cells, a["pos"]["x"], a["pos"]["y"], _can_fly(b)))


def _move_ap_used_for(actor: dict, cells_moved: int) -> int:
	"""AP consommés pour `cells_moved` cases : ceil(cells * actions_max / deplacement)."""
	dep = max(1, actor.get("deplacement", 1))
	return math.ceil(cells_moved * actor["actions_max"] / dep)


def _refresh_actions(actor: dict) -> None:
	"""Recalcule actions_restantes = actions_max - attaques - ramassages - consommations
	- sorts - compétences - éditions de barre - canalisation - pénalités - AP_déplacement.

	`penalites` = actions perdues sur échec critique (cf. _appliquer_fumble). Comme
	actions_restantes est TOUJOURS recalculé ici, une pénalité doit être un compteur :
	poser actions_restantes = 0 à la main serait écrasé au prochain appel.

	`canalisation` = PA versés CE TOUR dans une incantation longue (cf.
	_avancer_incantation). Même raison d'être un compteur, et même piège : une incantation
	qui poserait directement actions_restantes = 0 se ferait rendre son budget au premier
	déplacement du joueur."""
	used = (actor.get("attaques", 0) + actor.get("ramasses", 0)
			+ actor.get("consommes", 0) + actor.get("sorts", 0)
			+ actor.get("competences", 0) + actor.get("editions", 0)
			+ actor.get("canalisation", 0) + actor.get("penalites", 0)
			+ _move_ap_used_for(actor, actor.get("cells_moved", 0)))
	actor["actions_restantes"] = max(0, actor["actions_max"] - used)


def _reset_turn_budget(actor: dict, combat_doc: dict | None = None) -> None:
	"""Réinitialise le budget d'un acteur en début de tour.

	Seul hook « début de tour d'acteur » du moteur : c'est donc ici que les effets à durée
	régénèrent, se décrémentent et expirent, que l'entretien des sorts maintenus est prélevé
	et qu'une incantation longue avance (`combat_doc` fourni). Sans `combat_doc` — appels de
	test, monstres — le budget seul est réinitialisé.

	⚠️ ORDRE : entretien et incantation viennent APRÈS la remise à `actions_max`, parce que
	l'incantation DÉPENSE ce budget. Les inverser lui donnerait un tour d'avance, puis un
	budget plein pour agir malgré la canalisation.
	"""
	if combat_doc is not None:
		# ZONES PERSISTANTES : qui COMMENCE son tour dans le feu brûle. ⚠️ L'acteur peut en
		# tomber : chaque appelant le relit avant de le faire agir.
		_bruler_zones(combat_doc, actor)
		# Auras remises à jour AVANT la régén du tour : elle lit la couverture du moment.
		_recalculer_auras(combat_doc)
		_tick_effets_combat(combat_doc, actor)
	actor["cells_moved"] = 0
	actor["attaques"] = 0
	actor["ramasses"] = 0
	actor["consommes"] = 0
	actor["sorts"] = 0
	actor["competences"] = 0
	# ⚠️ Compté dans _refresh_actions ET remis à zéro ICI : sans cette ligne, réorganiser
	# sa barre serait gratuit dès le deuxième tour.
	actor["editions"] = 0
	# RECHARGES des capacités innées d'un monstre : un tour de moins à chaque début de tour.
	capacites_monstre.decrementer_recharges(actor)
	actor.pop("capacite_lancee", None)   # au plus une capacité de monstre par tour
	# Une dette d'action (échec critique commis alors qu'il ne restait rien à perdre)
	# se paie MAINTENANT : elle devient la pénalité du nouveau tour, puis s'efface.
	actor["penalites"] = actor.get("dette_actions", 0)
	actor["dette_actions"] = 0
	# ⚠️ Remis à zéro ICI comme `editions`, et AVANT `_avancer_incantation` qui le remplit :
	# les PA versés dans l'incantation sont mémorisés par `pa_investis`, pas par ce compteur,
	# qui ne mesure que la dépense DU TOUR (cf. _refresh_actions).
	actor["canalisation"] = 0
	actor["actions_restantes"] = actor["actions_max"]
	_refresh_actions(actor)
	# ⚠️ `combat_doc` peut être le PSEUDO-DOC du simulateur (ni grille ni monstres, cf.
	# utils/simulateur) : les deux helpers ci-dessous ne lisent que `tour`, `log` et
	# `joueurs` via `.get(...)`, et sortent en tête sur un acteur qui n'entretient ni ne
	# canalise rien — c'est-à-dire toujours, au banc d'essai.
	if combat_doc is not None:
		_payer_maintiens(combat_doc, actor)
		_avancer_incantation(combat_doc, actor)


def _avancer_tour(combat_doc: dict) -> None:
	"""Passe la main à l'acteur suivant d'`ordre_initiative` ; débordement ⇒ tour suivant.

	SOURCE UNIQUE de l'avancement — sept copies verbatim de ces quatre lignes vivaient dans
	les fins de tours serveur (monstre, défenseur, invocation) et dans `_resolve_until_player`.
	Le compteur `tour` n'avance QUE sur le débordement : c'est lui qui définit un « round »,
	et donc la cadence des effets à durée comme celle de l'entretien des sorts maintenus.

	⚠️ **N'est PAS le chemin de `_purger_invocations`**, qui RÉPARE l'index après un retrait
	(aucun `+1`, et un clamp à 0 en plus). Y router la purge ferait sauter un acteur à chaque
	invocation dissipée.
	"""
	idx = combat_doc["acteur_courant_index"] + 1
	if idx >= len(combat_doc["ordre_initiative"]):
		idx = 0
		combat_doc["tour"] += 1
		for seg in murs_util.expirer(combat_doc):
			combat_doc.setdefault("log", []).append({
				"tour": combat_doc["tour"], "acteur": "Système", "kind": "sys",
				"texte": f"{seg['icon']} {seg['nom']} : l'obstacle cède et disparaît."})
	combat_doc["acteur_courant_index"] = idx


# ── Concentration : sorts MAINTENUS et incantations LONGUES ──────────────────────
# Deux états de snapshot, tous deux propres au COMBAT (jamais reversés sur un doc
# personnage, cf. `_finalize_membre`) :
#
#   acteur["concentrations"] = [{sort_id, nom, icon, maintien, cible_id}]
#       Ce que le lanceur ENTRETIENT. Prélevé en PM au début de CHACUN de ses tours
#       (`_payer_maintiens`), sans coûter le moindre PA. Ce qu'il ne peut plus payer tombe.
#
#   acteur["incantation"] = {sort_id, …, pa_total, pa_investis, pm_total, pm_verses, …}
#       Ce qu'il est en train de LANCER. Absorbe ses PA tour après tour
#       (`_avancer_incantation`) jusqu'à ce que le sort parte.
#
# Les deux sont FRAGILES : un coup encaissé déclenche un test de concentration par objet
# tenu (cf. `_tester_concentration`). C'est ce qui fait du mage un artilleur à protéger.
# ⚠️ Clés ABSENTES sur un combat déjà en base, et sur tout acteur qui n'a rien lancé : tout
# ce qui les lit sort en tête sur une liste vide (CLAUDE.md §4).


def _concentrations(acteur: dict) -> list:
	"""Liste (vivante) des sorts entretenus par l'acteur — vide s'il n'entretient rien."""
	return (acteur or {}).get("concentrations") or []


def _rompre_concentration(combat_doc: dict, acteur: dict, entree: dict, texte: str) -> None:
	"""Un sort maintenu s'arrête : entretien, effet, invocations et lien de vie disparaissent.

	CHOKEPOINT UNIQUE de l'arrêt — appelé par le défaut de paiement (`_payer_maintiens`),
	par l'échec d'un test de concentration et par la fin de combat. Quatre choses à défaire,
	et les oublier laisserait des états orphelins que plus rien ne nettoierait :
	  1. l'entrée d'`effets_actifs` de même source (puis recalcul des dérivées) ;
	  2. les créatures que ce sort tenait sur la grille ;
	  3. le lien de vie posé sur le protégé — sinon il continuerait d'encaisser pour un
		 protecteur qui ne paie plus ;
	  4. la zone persistante qu'il entretenait — sinon le mur brûlerait sans lanceur.

	⚠️ Mute sans sauver, comme tout `utils/*`. ⚠️ Tolère un `combat_doc` réduit (le
	pseudo-doc du simulateur n'a ni `joueurs` ni `monstres`).
	"""
	sort_id = str(entree.get("sort_id") or "")
	acteur["concentrations"] = [c for c in _concentrations(acteur)
								if str(c.get("sort_id") or "") != sort_id]

	# 1. L'effet qu'il portait — et celui qu'il avait posé AILLEURS.
	# ⚠️ Balaie TOUS les acteurs, monstres compris : un sort maintenu OFFENSIF (Mur de feu)
	# pose sa part durative sur ses VICTIMES, pas sur son lanceur. Ne nettoyer que ce
	# dernier laisserait le débuff en place pour toujours — et `maintenu` l'exempte
	# justement du décrément, donc plus rien ne l'aurait jamais retiré.
	porteurs = ([acteur] + list(combat_doc.get("joueurs") or [])
				+ list(combat_doc.get("monstres") or []))
	vus = set()
	retombes = []
	for porteur in porteurs:
		if id(porteur) in vus:
			continue
		vus.add(id(porteur))
		avant = porteur.get("effets_actifs") or []
		restants = [e for e in avant if str(e.get("source_id") or "") != sort_id]
		if len(restants) != len(avant):
			porteur["effets_actifs"] = restants
			_refresh_snapshot_stats(porteur)
			if any(e.get("vol") for e in avant if e not in restants):
				retombes.append(porteur)

	# 2. Les créatures qu'il tenait. ⚠️ `_dissiper_invocation` et jamais un marquage à la
	# main : elle pose aussi `currentPV = 0`, que lisent `_joueurs_vivants` et `_occupied_set`.
	for invoc in list(combat_doc.get("joueurs") or []) + list(combat_doc.get("monstres") or []):
		if (invoc.get("est_invocation") and str(invoc.get("sort_maintenu") or "") == sort_id
				and invoc.get("invocateur_id") == acteur.get("id")):
			_dissiper_invocation(combat_doc, invoc,
								 f"{invoc['nom']} se dissipe : l'appel n'est plus tenu.")

	# 3. Le lien de vie qu'il tissait.
	cible_id = str(entree.get("cible_id") or "")
	for protege in list(combat_doc.get("joueurs") or []):
		lien = protege.get("lien_vie") or {}
		if lien and str(lien.get("source_id") or "") == sort_id and (
				not cible_id or protege.get("id") == cible_id):
			protege.pop("lien_vie", None)

	# 4. Le feu qu'il tenait sur la grille (zone persistante).
	_retirer_zones_persistantes(combat_doc, acteur, sort_id)

	combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
		"tour": int(combat_doc.get("tour", 0) or 0),
		"acteur": acteur.get("nom", "?"),
		"kind": "sys",
		"texte": texte,
	}, "dissipation", acteur.get("id", "")), acteur))
	# 5. Un VOL maintenu qui tombe : ses porteurs suspendus au-dessus d'une falaise chutent.
	for porteur in retombes:
		_atterrir(combat_doc, porteur)


def _payer_maintiens(combat_doc: dict, acteur: dict) -> None:
	"""Début de tour : l'acteur verse les PM d'entretien de chacun de ses sorts maintenus.

	« À chaque round, le jeteur doit dépenser le coût de maintien en PM. Tant qu'il peut
	payer ce coût, le sort reste actif. » Le maintien ne consomme AUCUN PA et n'empêche pas
	de lancer autre chose — c'est pour cela qu'il est prélevé ici et non par un compteur
	d'action.

	⚠️ Paiement dans l'ORDRE DE POSE, et chacun est tenté : celui qui n'est pas payable
	tombe, les suivants — moins chers — peuvent encore tenir. Faire tomber toute la file au
	premier impayé punirait le mage prévoyant qui garde un petit sort en réserve.
	⚠️ La `duree` compte en tours du PORTEUR partout dans le moteur (cf.
	`_tick_effets_combat`) : prélever au début du tour du lanceur met l'entretien à la même
	cadence, et le rend indépendant du nombre de combattants.
	"""
	for entree in list(_concentrations(acteur)):
		# ⚠️ L'entretien se REFACTURE à chaque tour au tarif de la charge COURANTE — c'est
		# l'inverse de l'incantation, qui fige le sien. Un mage qui ramasse un butin au
		# tour 3 doit sentir son mur de feu peser plus lourd au tour 4 ; il peut aussi
		# lâcher son sac pour le retenir. La base reste intacte sur l'entrée : seule
		# `maintien_effectif` bouge, sinon la pénalité se composerait avec elle-même.
		du = _maintien_du(acteur, entree)
		if du <= 0:
			continue
		if _eff_int(acteur.get("currentPM")) < du:
			_rompre_concentration(
				combat_doc, acteur, entree,
				f"{entree.get('icon', '✨')} {entree.get('nom', 'Le sort')} s'effondre : "
				f"{acteur.get('nom', '?')} n'a plus les {du} PM du maintien.")
			continue
		acteur["currentPM"] = _eff_int(acteur.get("currentPM")) - du


# ── Zones PERSISTANTES : le feu reste sur la grille ──────────────────────────────
# Toute capacité OFFENSIVE (`cible: "ennemi"`) MAINTENUE et à ZONE (Mur de feu) ne frappe pas
# qu'au lancement : ses cases, FIGÉES à ce moment-là, restent actives tant que la
# concentration est payée. Aucun champ ne le déclare : c'est DÉRIVÉ du doc (zone + maintien),
# à la lecture — donc aucun réimport. ⚠️ Limité à l'offensif : un soutien de zone maintenu
# garde son comportement (buff posé sur les corps, pas sur les cases). État de combat seul :
#
#   combat_doc["zones_persistantes"] = [{id, sort_id, lanceur_id, nom, icon, cases,
#                                        degats, jet, canal, animation, effets, source}]
#
# Brûle QUICONQUE s'y trouve — monstres, compagnons, montures, escortés, invocations et le
# lanceur lui-même (le seul tir ami du jeu, assumé : c'est un mur, pas un ciblage) :
#   • en COMMENÇANT son tour dessus (`_reset_turn_budget`), une fois par zone ;
#   • à CHAQUE PAS qui le fait entrer ou rester dans la zone (pas de monstre ou d'invocation,
#     `deplacer` du joueur, allié échangé) et à l'ARRIVÉE d'un saut.
# Un allié présent au LANCEMENT n'est pas touché par l'impact (ciblage offensif = monstres) :
# il brûle à son propre tour. ⚠️ Retirée par `_rompre_concentration` (défaut de PM,
# concentration perdue, relâche) ; lanceur à terre ⇒ zone INERTE (non rompue).
# ⚠️ Clé ABSENTE sur un combat déjà en base et au simulateur : tout lecteur sort en tête.

def _zones_persistantes(combat_doc: dict) -> list:
	return (combat_doc or {}).get("zones_persistantes") or []


def _debout(acteur: dict) -> bool:
	"""Monstre vivant ou acteur du camp du joueur à plus de 0 PV (une invocation ne porte
	pas `vivant`, un joueur à terre le garde parfois à True : les deux tests sont requis)."""
	return acteur.get("vivant", True) is not False and acteur.get("currentPV", 0) > 0


def _poser_zone_persistante(combat_doc: dict, joueur: dict, monstre: dict, sdoc: dict,
							effets: dict, notation: str, mode_jet: str, canal: str,
							grid: dict) -> dict | None:
	"""Inscrit la zone d'une capacité offensive MAINTENUE à zone ; None sinon.

	Cases figées AU LANCEMENT (le mur ne suit pas son lanceur). Relancer le même sort
	remplace son mur précédent — même dé-duplication que les concentrations."""
	zone = sdoc.get("zone")
	if not zone or not est_maintenu(sdoc):
		return None
	sort_id = str(sdoc.get("id") or "")
	lanceur_id = str(joueur.get("id") or "")
	cases = sorted(_cases_zone_offensive(joueur, monstre, zone, grid), key=lambda c: (c[1], c[0]))
	if not cases:
		return None
	entree = {
		"id": f"{sort_id}:{lanceur_id}",
		"sort_id": sort_id,
		"lanceur_id": lanceur_id,
		"nom": sdoc.get("nom", "Zone"),
		"icon": sdoc.get("icon", "🔥"),
		"cases": [[x, y] for x, y in cases],
		"degats": notation or "",
		"jet": mode_jet,
		"canal": canal,
		# Animation du sort, rejouée à chaque brûlure (sans doc à relire en combat).
		# Absente sur un mur déjà en base ⇒ défaut du canal, comme avant.
		"animation": str(sdoc.get("animation") or ""),
		"effets": dict(effets or {}),
		# De quoi rejouer `_appliquer_effet_sur_cible` sans le doc : même `source_id` que la
		# pose initiale (une brûlure RAFRAÎCHIT le débuff), même `maintien` (entrée maintenue,
		# balayée chez TOUS les acteurs par `_rompre_concentration`).
		"source": {"id": sort_id, "nom": sdoc.get("nom", "Zone"),
				   "icon": sdoc.get("icon", "🔥"),
				   "maintien": _eff_int(sdoc.get("maintien"))},
	}
	combat_doc["zones_persistantes"] = [
		z for z in _zones_persistantes(combat_doc) if z.get("id") != entree["id"]] + [entree]
	return entree


def _retirer_zones_persistantes(combat_doc: dict, acteur: dict, sort_id: str) -> None:
	zones = _zones_persistantes(combat_doc)
	if not zones:
		return
	lanceur_id = str(acteur.get("id") or "")
	combat_doc["zones_persistantes"] = [
		z for z in zones
		if not (str(z.get("sort_id") or "") == sort_id
				and str(z.get("lanceur_id") or "") == lanceur_id)]


def _bruler_zones(combat_doc: dict, acteur: dict) -> None:
	"""L'acteur brûle dans chaque zone persistante que couvre son emprise.

	CHOKEPOINT de tous les déclencheurs : début de tour (`_reset_turn_budget`), chaque pas
	(monstres, invocations, `deplacer`, allié échangé) et l'arrivée d'un saut. Ne tient AUCUN
	compte de ce qui a déjà brûlé : chaque appel est une brûlure par zone couverte."""
	if not _zones_persistantes(combat_doc) or not acteur.get("pos"):
		return
	emprise = set(jetons.cases_emprise(acteur))
	for zone in list(_zones_persistantes(combat_doc)):
		if not _debout(acteur) or combat_doc.get("status", "active") != "active":
			return
		# Une brûlure précédente a pu rompre une concentration, donc éteindre un mur.
		if zone not in _zones_persistantes(combat_doc):
			continue
		lanceur = (_get_joueur(combat_doc, zone.get("lanceur_id"))
				   or _get_monstre(combat_doc, zone.get("lanceur_id")))
		if lanceur is None or lanceur.get("currentPV", 0) <= 0:
			continue   # zone inerte : plus personne ne la nourrit
		if not any((x, y) in emprise for x, y in zone.get("cases") or []):
			continue
		if zone.get("epargne_monstres") and str(acteur.get("id", "")).startswith("monstre_"):
			continue   # sol embrasé d'un boss (`_phase_boss`) : il ne brûle que ses ennemis
		_bruler(combat_doc, zone, lanceur, acteur)


def _bruler(combat_doc: dict, zone: dict, lanceur: dict, victime: dict) -> None:
	"""UNE brûlure : dégâts AUTOMATIQUES (ni jet de toucher, ni critique — on ne rate pas la
	flamme sur laquelle on se tient), puis part durative rafraîchie.

	Un MONSTRE tombe comme sous un sort (`vivant`, victoire, XP conservée). Un acteur du camp
	du joueur passe par la MÊME cascade qu'un coup de monstre (`_do_attack_on`) : lien de vie,
	test de concentration, `_traiter_ko` — le lanceur tenant lieu d'attaquant."""
	tour = int(combat_doc.get("tour", 0) or 0)
	icon, nom_zone, nom = zone.get("icon", "🔥"), zone.get("nom", "la zone"), victime.get("nom", "?")
	notation = zone.get("degats") or ""
	dmg = (calculer_degats(lanceur, victime, notation, 1, zone.get("jet") or "magique")
		   if notation else 0)
	canal = zone.get("canal") or "sort"
	phrase = zone.get("phrase") or "brûle dans"

	def _ligne(cible: dict, texte: str, kind: str = "hit") -> None:
		combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
			"tour": tour, "acteur": lanceur.get("nom", "?"), "kind": kind, "texte": texte,
		}, canal, cible.get("id", ""), zone.get("animation"), lanceur.get("id", "")), cible))

	if str(victime.get("id") or "").startswith("monstre_"):
		victime["currentPV"] = max(0, victime["currentPV"] - dmg)
		if victime["currentPV"] <= 0:
			victime["vivant"] = False
			_ligne(victime, f"{icon} {nom} {'périt dans' if phrase == 'brûle dans' else 'succombe à'} {nom_zone} !", "kill")
			_check_victory(combat_doc)
			return
		if dmg:
			_ligne(victime, f"{icon} {nom} {phrase} {nom_zone} : {dmg} dégâts "
							f"(PV : {victime['currentPV']}/{victime.get('pv_max', 0)}).")
	else:
		if not _blesser_allie(combat_doc, lanceur, victime, dmg, _ligne,
							  f"{icon} {nom} {phrase} {nom_zone}"):
			return
	_appliquer_effet_sur_cible(combat_doc, victime, zone.get("source") or {},
							   zone.get("effets") or {}, tour)


def _blesser_allie(combat_doc: dict, attaquant: dict, victime: dict, dmg: int,
				   ligne, intro: str) -> bool:
	"""Dégâts `dmg` infligés par le camp du joueur à l'un des SIENS : la MÊME cascade qu'un
	coup de monstre (`_do_attack_on`) — lien de vie, test de concentration, `_traiter_ko`,
	`attaquant` tenant lieu d'agresseur. Rend True si la victime est encore debout.

	Source unique des deux tirs amis : brûlure d'une zone persistante (`_bruler`) et zone
	offensive à `tir_ami` au lancement (`_frapper_allies_de_zone`) — et des capacités
	lancées par un MONSTRE (`_coup_capacite_monstre`). `ligne(cible, texte)`
	écrit le journal (chaque appelant porte son vfx) ; `intro` ouvre la ligne de la victime."""
	# ⚠️ Les DEUX déductions avant tout `_traiter_ko` (même raison que `_do_attack_on`).
	dmg_def, dmg_prot, protecteur = _rediriger_lien_vie(combat_doc, victime, dmg)
	victime["currentPV"] = max(0, victime["currentPV"] - dmg_def)
	if protecteur is not None:
		protecteur["currentPV"] = max(0, protecteur["currentPV"] - dmg_prot)
	if dmg:
		ligne(victime, f"{intro} : {dmg} dégâts "
					   f"(PV : {victime['currentPV']}/{victime.get('pv_max', 0)}).")
	if protecteur is not None:
		ligne(protecteur, f"Le lien de vie détourne {dmg_prot} dégâts vers "
						  f"{protecteur['nom']} ! "
						  f"(PV : {protecteur['currentPV']}/{protecteur['pv_max']})")
	if dmg_def > 0:
		_tester_concentration(combat_doc, victime, attaquant, dmg_def)
	if protecteur is not None and dmg_prot > 0:
		_tester_concentration(combat_doc, protecteur, attaquant, dmg_prot)
	if victime["currentPV"] <= 0:
		_traiter_ko(combat_doc, victime, attaquant)
	if protecteur is not None and protecteur["currentPV"] <= 0:
		_traiter_ko(combat_doc, protecteur, attaquant)
	return _debout(victime)


def _frapper_allies_de_zone(combat_doc: dict, joueur: dict, allies: list, sdoc: dict,
							effets: dict, notation: str, mode_jet: str, canal: str,
							nom_capacite: str) -> list:
	"""TIR AMI au lancement (`zone.tir_ami`) : chaque allié sur la trajectoire prend des
	dégâts AUTOMATIQUES (ni jet de toucher, ni critique — comme une zone persistante : on
	n'esquive pas un trait qui ne vous visait pas), puis la part durative du sort s'il tient
	debout. Rend `[{id, nom, degats, pv}]` pour le payload."""
	tour = int(combat_doc.get("tour", 0) or 0)
	touches = []

	def _ligne(cible: dict, texte: str, kind: str = "hit") -> None:
		combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
			"tour": tour, "acteur": joueur.get("nom", "?"), "kind": kind, "texte": texte,
		}, canal, cible.get("id", ""), sdoc.get("animation"), joueur.get("id", "")), cible))

	for allie in allies:
		if combat_doc.get("status", "active") != "active" or not _debout(allie):
			continue
		dmg = calculer_degats(joueur, allie, notation, 1, mode_jet) if notation else 0
		debout = _blesser_allie(combat_doc, joueur, allie, dmg, _ligne,
								f"⚠ {allie.get('nom', '?')} est pris dans {nom_capacite}")
		touches.append({"id": allie.get("id"), "nom": allie.get("nom"), "degats": dmg,
						"pv": allie.get("currentPV", 0)})
		if debout:
			_appliquer_effet_sur_cible(combat_doc, allie, sdoc, effets, tour)
	return touches


# ── PIÈGES (utils/pieges.py) ──────────────────────────────────────────────────
# `combat_doc["pieges"]` : liste COMPLÈTE (cachés compris) — jamais servie telle quelle au
# client (`vue_client`). Clé ABSENTE sur un combat déjà en base : tout lecteur sort en tête.
#   • camp `monde`  : tiré depuis le tag `pieges_<q>_<d>` de la carte (`_poser_pieges`), à
#     l'ouverture et à chaque étage, loin des cases de départ ; déclenché par le camp du
#     joueur, ignoré des monstres (leur antre).
#   • camp `joueur` : posé par l'action `poser_piege` ; ignoré du camp du joueur, déclenché
#     par un monstre qui ne l'a pas flairé (`_flairer_pieges`, `_cases_evitees`).
# CHOKEPOINT des pas : `_pieges_au_pas`, appelé à côté de chaque `_bruler_zones` d'un PAS
# ou d'une arrivée (jamais au début de tour).

def _pieges(combat_doc: dict) -> list:
	return (combat_doc or {}).get("pieges") or []


def _d100(rand_fn=None) -> int:
	"""Jet d100. ⚠️ Défaut résolu À L'APPEL (même raison que `tirer_localisation`) : un test
	qui remplace `random.random` doit l'atteindre."""
	return int((rand_fn or random.random)() * 100) + 1


def _poser_pieges(combat_doc: dict, lieu_doc: dict | None, grid: dict,
				  point_apparition: dict | None = None, rand_fn=None,
				  deja_poses: list | None = None) -> None:
	"""Remplace les pièges du combat par ceux de la carte `lieu_doc` (tag `pieges_<q>_<d>`).

	`deja_poses` (combat SUR PLACE) : les pièges de l'exploration, repris tels quels — repérés,
	désamorcés ou sautés compris (`utils/pieges_exploration.py`). Aucun tirage.

	APPELÉ APRÈS `_place_actors` : les cases de départ sont alors connues — le point
	d'apparition fixe d'un donjon/étage s'il existe, sinon la case de chaque membre du
	groupe. Les pièges posés par le joueur à l'étage quitté restent en bas avec lui."""
	params = pieges_util.parametres_du_tag((lieu_doc or {}).get("tags"))
	if deja_poses is not None:
		combat_doc["pieges"] = deja_poses
		combat_doc["pieges_lieu"] = (lieu_doc or {}).get("_id")
		_detecter_a_l_arrivee(combat_doc, rand_fn)
		return
	if params is None and not combat_doc.get("pieges"):
		return
	combat_doc["pieges"] = []
	if params is None:
		return
	qte, danger = params
	if point_apparition is not None:
		departs = [(int(point_apparition.get("x", -1)), int(point_apparition.get("y", -1)))]
	else:
		departs = [c for j in combat_doc["joueurs"] if j.get("pos")
				   for c in jetons.cases_emprise(j)]
	interdites = set(_occupied_set(combat_doc))
	for p in (combat_doc.get("etages") or {}).get("passages") or []:
		pos = p.get("pos") or {}
		if pos.get("x") is not None and pos.get("y") is not None:
			interdites.add((int(pos["x"]), int(pos["y"])))
	serie = int(combat_doc.get("pieges_serie", 0) or 0)
	combat_doc["pieges_serie"] = serie + 1
	combat_doc["pieges"] = pieges_util.placer_pieges(
		grid["cells"], grid["dims"], departs, interdites, qte, danger,
		rand_fn=rand_fn, prefixe=f"piege_{serie}_",
		types=pieges_util.types_du_tag((lieu_doc or {}).get("tags")))
	_detecter_a_l_arrivee(combat_doc, rand_fn)


def _detecter_a_l_arrivee(combat_doc: dict, rand_fn=None) -> None:
	"""Le groupe arrive peut-être déjà à portée d'un piège : chaque détecteur tente sa chance."""
	for j in combat_doc["joueurs"]:
		if _debout(j):
			_detecter_pieges(combat_doc, j, rand_fn=rand_fn)


def _detecter_pieges(combat_doc: dict, acteur: dict, bonus: int = 0,
					 nouvelle_tentative: bool = False, rand_fn=None) -> list:
	"""Jets de détection de l'acteur sur les pièges CACHÉS du monde à ≤ PIEGE_PORTEE_DETECTION.

	À l'approche (`nouvelle_tentative` faux) : UN jet par (piège, détecteur), mémorisé dans
	`tentes`. La fouille (`nouvelle_tentative`) passe outre — c'est précisément une nouvelle
	chance. Chaque réussite rapporte XP_DETECTION au DÉTECTEUR (`xp_pieges`, son compteur
	personnel, crédité par `_finalize_membre`). Renvoie les pièges repérés."""
	if _eff_int(acteur.get("detection_pieges")) <= 0 or not acteur.get("pos"):
		return []
	emprise = jetons.cases_emprise(acteur)
	aid = acteur.get("id", "")
	reperes = []
	for p in _pieges(combat_doc):
		if p.get("camp") != pieges_util.CAMP_MONDE or p.get("etat") != pieges_util.ETAT_CACHE:
			continue
		if pieges_util.distance_piege(p, emprise) > pieges_util.PIEGE_PORTEE_DETECTION:
			continue
		if not nouvelle_tentative and aid in p.get("tentes", []):
			continue
		if aid not in p.setdefault("tentes", []):
			p["tentes"].append(aid)
		seuil = pieges_util.seuil_detection(acteur, p, bonus)
		roll = _d100(rand_fn)
		if roll > seuil:
			continue
		p["etat"] = pieges_util.ETAT_DETECTE
		acteur["xp_pieges"] = _eff_int(acteur.get("xp_pieges")) + pieges_util.XP_DETECTION
		reperes.append(p)
		ou = ("sur le coffre" if tresor_util.piege_d_ouverture(p)
			  else f"en [{p['x']},{p['y']}]")
		combat_doc.setdefault("log", []).append({
			"tour": combat_doc.get("tour", 0), "acteur": acteur.get("nom", "?"), "kind": "sys",
			"texte": f"🪤 {acteur.get('nom', '?')} repère un piège {ou} "
					 f"(jet {roll} / seuil {seuil}) (+{pieges_util.XP_DETECTION} XP).",
		})
	return reperes


def _pieges_au_pas(combat_doc: dict, acteur: dict, rand_fn=None) -> None:
	"""CHOKEPOINT : un acteur vient d'ARRIVER sur une case (pas, échange, saut).

	Camp du joueur : détection d'abord (on repère la case où l'on pose le pied), puis
	déclenchement des pièges du MONDE actifs sous son emprise — un piège DÉTECTÉ se déclenche
	quand même, seul le désamorçage le neutralise. Monstre : seuls les pièges du JOUEUR.
	Un acteur volant ne déclenche rien (aucun poids sur la plaque)."""
	if not _pieges(combat_doc) or not acteur.get("pos") or not _debout(acteur):
		return
	if combat_doc.get("status", "active") != "active" or _can_fly(acteur):
		return
	est_monstre = str(acteur.get("id") or "").startswith("monstre_")
	if not est_monstre:
		_detecter_pieges(combat_doc, acteur, rand_fn=rand_fn)
	emprise = jetons.cases_emprise(acteur)
	camp = pieges_util.CAMP_JOUEUR if est_monstre else pieges_util.CAMP_MONDE
	for p in list(_pieges(combat_doc)):
		if combat_doc.get("status", "active") != "active" or not _debout(acteur):
			return
		if p.get("camp") != camp or not pieges_util.est_actif(p):
			continue
		# Piège d'un COFFRE : c'est de l'ouvrir qui le déclenche (`_action_ouvrir_tresor`).
		if tresor_util.piege_d_ouverture(p) or not pieges_util.couvre(p, emprise):
			continue
		p["etat"] = pieges_util.ETAT_DECLENCHE
		if est_monstre:
			_declencher_sur_monstres(combat_doc, p)
		else:
			_declencher_sur_joueur(combat_doc, p, acteur)


# Ce qui tient lieu d'attaquant à une CHUTE dans les cascades partagées (concentration, KO).
CHUTE_ATTAQUANT = {"id": "chute", "nom": "Chute", "ch": 0}


def _atterrir(combat_doc: dict, acteur: dict) -> None:
	"""CHOKEPOINT de la fin d'un VOL MAGIQUE (`utils/vol.py`) : l'acteur ne vole plus et son
	emprise surplombe une case qu'il ne peut pas fouler (falaise) ⇒ il CHUTE sur la case libre
	la plus proche (`vol.case_la_plus_proche`, emprise complète) et subit UN DÉ PAR CASE
	parcourue (`vol.notation_chute` : D20 depuis une falaise — seul terrain qu'un vol ouvre en
	combat, l'eau s'y franchit déjà) — automatiques, ni jet ni armure. Puis la cascade d'un coup reçu (lien de vie, concentration,
	KO) pour le camp du joueur, celle d'un monstre brûlé sinon ; enfin zone persistante et
	pièges de la case d'arrivée, comme au bout d'un saut.

	Appelé par les deux sorties d'un vol : expiration (`_tick_effets_combat`) et rupture d'un
	vol maintenu (`_rompre_concentration`). Sans grille (simulateur), acteur à terre, encore en
	vol (ailes d'espèce) ou pied déjà sur une case praticable ⇒ rien. Aucune case libre ⇒ il
	reste en place, sans dégât : il n'y a nulle part où tomber."""
	grid = combat_doc.get("grid") or {}
	cells, dims = grid.get("cells"), grid.get("dims") or {}
	if not cells or not acteur.get("pos") or not _debout(acteur) or _can_fly(acteur):
		return
	# Un MUR sous l'emprise n'est pas un vide : c'est une bête tassée (`_obstacle_jeton`).
	if all(_walkable(cells, cx, cy) or _mur(cells, cx, cy) or not (0 <= cy < len(cells) and 0 <= cx < len(cells[cy]))
		   for cx, cy in jetons.cases_emprise(acteur)):
		return
	occupees = _occupied_set(combat_doc, exclude=acteur)
	largeur, hauteur = int(dims.get("x", 0) or 0), int(dims.get("y", 0) or 0)
	_x0, _y0, w, h = jetons.emprise(acteur)

	def _tient(cx: int, cy: int) -> bool:
		# Cases HORS carte ignorées, centre dans la carte (bord de carte, utils/jetons.py).
		cases = jetons.cases_en_carte((cx, cy, w, h), lambda px, py: 0 <= px < largeur and 0 <= py < hauteur)
		return cases is not None and all(_walkable(cells, px, py) and (px, py) not in occupees
										 for px, py in cases)

	vers = vol_util.case_la_plus_proche(acteur["pos"]["x"], acteur["pos"]["y"],
										largeur, hauteur, _tient)
	if vers is None:
		return
	tour = int(combat_doc.get("tour", 0) or 0)
	nom = acteur.get("nom", "?")
	# Terrain de la chute : le PIRE sous l'emprise (le plus de faces) parmi les cases qu'elle
	# ne peut pas fouler — une grande créature à cheval sur une falaise s'y fracasse.
	terrain = max((cells[cy][cx] if 0 <= cy < len(cells) and 0 <= cx < len(cells[cy]) else None
				   for cx, cy in jetons.cases_emprise(acteur)
				   if not _walkable(cells, cx, cy) and not _mur(cells, cx, cy)
				   and 0 <= cy < len(cells) and 0 <= cx < len(cells[cy])),
				  key=vol_util.faces_de_chute)
	notation = vol_util.notation_chute(
		terrain, vol_util.distance_cases((acteur["pos"]["x"], acteur["pos"]["y"]), vers))
	acteur["pos"] = {"x": vers[0], "y": vers[1]}
	dmg = roll_dice(notation)
	est_monstre = str(acteur.get("id") or "").startswith("monstre_")
	# ⚠️ UNE ligne `move` portant le nouvel état (position ET PV) : le jeton glisse vers sa
	# case d'arrivée, la barre chute avec lui.
	if est_monstre:
		acteur["currentPV"] = max(0, acteur["currentPV"] - dmg)
		mort = acteur["currentPV"] <= 0
		if mort:
			acteur["vivant"] = False
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": tour, "acteur": nom, "kind": "kill" if mort else "move",
			"texte": (f"🪂 {nom} s'écrase en [{vers[0]},{vers[1]}] !" if mort else
					  f"🪂 {nom} chute en [{vers[0]},{vers[1]}] ({notation}) : {dmg} dégâts "
					  f"(PV : {acteur['currentPV']}/{acteur.get('pv_max', 0)})."),
		}, acteur))
		if mort:
			_check_victory(combat_doc)
			return
	else:
		dmg_def, dmg_prot, protecteur = _rediriger_lien_vie(combat_doc, acteur, dmg)
		acteur["currentPV"] = max(0, acteur["currentPV"] - dmg_def)
		if protecteur is not None:
			protecteur["currentPV"] = max(0, protecteur["currentPV"] - dmg_prot)
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": tour, "acteur": nom, "kind": "move",
			"texte": f"🪂 {nom} chute en [{vers[0]},{vers[1]}] ({notation}) : {dmg_def} dégâts "
					 f"(PV : {acteur['currentPV']}/{acteur.get('pv_max', 0)}).",
		}, acteur))
		if protecteur is not None:
			combat_doc["log"].append(_avec_etat({
				"tour": tour, "acteur": nom, "kind": "hit",
				"texte": f"Le lien de vie détourne {dmg_prot} dégâts vers {protecteur['nom']} ! "
						 f"(PV : {protecteur['currentPV']}/{protecteur['pv_max']})",
			}, protecteur))
		if dmg_def > 0:
			_tester_concentration(combat_doc, acteur, CHUTE_ATTAQUANT, dmg_def)
		if protecteur is not None and dmg_prot > 0:
			_tester_concentration(combat_doc, protecteur, CHUTE_ATTAQUANT, dmg_prot)
		if acteur["currentPV"] <= 0:
			_traiter_ko(combat_doc, acteur, CHUTE_ATTAQUANT)
		if protecteur is not None and protecteur["currentPV"] <= 0:
			_traiter_ko(combat_doc, protecteur, CHUTE_ATTAQUANT)
	# La case d'arrivée vaut comme un pas : zone persistante, pièges.
	_bruler_zones(combat_doc, acteur)
	_pieges_au_pas(combat_doc, acteur)


def _pseudo_attaquant(piege: dict) -> dict:
	"""Ce qui tient lieu d'attaquant à un piège dans les cascades partagées (concentration,
	KO) : aucune Chance, aucun camp."""
	return {"id": piege.get("id", "piege"), "nom": piege.get("nom") or "Piège", "ch": 0}


def _declencher_sur_joueur(combat_doc: dict, piege: dict, victime: dict) -> None:
	"""Un membre du groupe déclenche un piège du monde : dégâts AUTOMATIQUES (ni jet de
	toucher ni armure — on ne pare pas une plaque de pression), puis la MÊME cascade qu'un
	coup reçu (`_bruler`) : lien de vie, concentration, KO."""
	tour = int(combat_doc.get("tour", 0) or 0)
	attaquant = _pseudo_attaquant(piege)
	dmg = roll_dice(piege.get("degats") or pieges_util.degats_de(piege.get("danger", 1)))
	dmg_def, dmg_prot, protecteur = _rediriger_lien_vie(combat_doc, victime, dmg)
	victime["currentPV"] = max(0, victime["currentPV"] - dmg_def)
	if protecteur is not None:
		protecteur["currentPV"] = max(0, protecteur["currentPV"] - dmg_prot)
	combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
		"tour": tour, "acteur": attaquant["nom"], "kind": "hit",
		"texte": f"{piege.get('icon', '🪤')} {victime.get('nom', '?')} déclenche {pieges_util.recit(piege)} : "
				 f"{dmg} dégâts (PV : {victime['currentPV']}/{victime.get('pv_max', 0)}).",
	}, "piege", victime.get("id", ""), pieges_util.ANIM_DECLENCHEMENT), victime))
	if protecteur is not None:
		combat_doc["log"].append(_avec_etat({
			"tour": tour, "acteur": attaquant["nom"], "kind": "hit",
			"texte": f"Le lien de vie détourne {dmg_prot} dégâts vers {protecteur['nom']} ! "
					 f"(PV : {protecteur['currentPV']}/{protecteur['pv_max']})",
		}, protecteur))
	if dmg_def > 0:
		_tester_concentration(combat_doc, victime, attaquant, dmg_def)
	if protecteur is not None and dmg_prot > 0:
		_tester_concentration(combat_doc, protecteur, attaquant, dmg_prot)
	if victime["currentPV"] <= 0:
		_traiter_ko(combat_doc, victime, attaquant)
	if protecteur is not None and protecteur["currentPV"] <= 0:
		_traiter_ko(combat_doc, protecteur, attaquant)
	# Ce que le piège laisse (poison, entrave, givre…) : sur qui a marché dessus, s'il tient debout.
	if piege.get("effets") and _debout(victime):
		_appliquer_effet_sur_cible(combat_doc, victime, pieges_util.source_de(piege),
								   piege["effets"], tour)


def _declencher_sur_monstres(combat_doc: dict, piege: dict) -> None:
	"""Un monstre déclenche un piège du joueur : CHAQUE monstre debout dans ses cases subit
	ses dégâts (un jet par victime) puis ses effets — chemin d'un monstre brûlé (`_bruler`) :
	`vivant`, victoire, XP conservée."""
	tour = int(combat_doc.get("tour", 0) or 0)
	nom_piege = piege.get("nom") or "le piège"
	icon = piege.get("icon", "🪤")
	premiere = True
	for m in list(combat_doc.get("monstres") or []):
		if not m.get("vivant") or not pieges_util.couvre(piege, jetons.cases_emprise(m)):
			continue
		dmg = roll_dice(piege.get("degats") or pieges_util.degats_de(piege.get("danger", 1)))
		m["currentPV"] = max(0, m["currentPV"] - dmg)
		entree = {"tour": tour, "acteur": nom_piege, "kind": "hit",
				  "texte": f"{icon} {m.get('nom', '?')} déclenche {nom_piege} : {dmg} dégâts "
						   f"(PV : {m['currentPV']}/{m.get('pv_max', 0)})."}
		if m["currentPV"] <= 0:
			m["vivant"] = False
			entree["kind"] = "kill"
			entree["texte"] = f"{icon} {m.get('nom', '?')} périt dans {nom_piege} !"
		# Une seule animation par déclenchement : la plaque saute une fois.
		if premiere:
			_avec_vfx(entree, "piege", m.get("id", ""), pieges_util.ANIM_DECLENCHEMENT)
			premiere = False
		combat_doc.setdefault("log", []).append(_avec_etat(entree, m))
		if not m["vivant"]:
			_check_victory(combat_doc)
			if combat_doc.get("status", "active") != "active":
				return
			continue
		if piege.get("effets"):
			_appliquer_effet_sur_cible(combat_doc, m, {"nom": nom_piege, "icon": icon,
													   "id": piege.get("id", "")},
									   piege["effets"], tour)


def _flairer_pieges(combat_doc: dict, monstre: dict, rand_fn=None) -> None:
	"""Début du tour d'un monstre : un jet par piège du JOUEUR actif à portée de flair qu'il
	n'a pas encore jaugé. Réussite ⇒ il le connaît (`vu_par`) et le contournera
	(`_cases_evitees`). Le joueur n'en voit qu'une ligne discrète et un détour."""
	if not _pieges(combat_doc) or not monstre.get("pos") or not monstre.get("vivant"):
		return
	emprise = jetons.cases_emprise(monstre)
	mid = monstre.get("id", "")
	for p in _pieges(combat_doc):
		if p.get("camp") != pieges_util.CAMP_JOUEUR or not pieges_util.est_actif(p):
			continue
		if mid in p.get("tentes", []):
			continue
		if pieges_util.distance_piege(p, emprise) > pieges_util.PIEGE_PORTEE_DETECTION:
			continue
		p.setdefault("tentes", []).append(mid)
		if _d100(rand_fn) <= pieges_util.seuil_detection_monstre(monstre, p):
			p.setdefault("vu_par", []).append(mid)
			combat_doc.setdefault("log", []).append({
				"tour": combat_doc.get("tour", 0), "acteur": monstre.get("nom", "?"),
				"kind": "sys", "texte": f"{monstre.get('nom', '?')} flaire le piège.",
			})


def _cases_evitees(combat_doc: dict, monstre: dict) -> set:
	"""Cases des pièges du joueur ACTIFS que ce monstre a flairés : il ne s'y engage pas."""
	mid = (monstre or {}).get("id", "")
	return {tuple(c) for p in _pieges(combat_doc)
			if p.get("camp") == pieges_util.CAMP_JOUEUR and pieges_util.est_actif(p)
			and mid in (p.get("vu_par") or [])
			for c in p.get("cases") or []}


def _garde_action(acteur: dict) -> str | None:
	"""Une action pleine (comme une attaque) tient-elle encore dans le budget du tour ?"""
	_refresh_actions(acteur)
	if acteur.get("actions_restantes", 0) < 1:
		return "Plus d'actions disponibles."
	return None


def _payer_action(acteur: dict) -> None:
	acteur["attaques"] = acteur.get("attaques", 0) + 1
	_refresh_actions(acteur)


def _action_fouiller(combat_doc: dict, joueur: dict, rand_fn=None) -> dict:
	"""Fouille volontaire : 1 action, nouvelle tentative (bonus PIEGE_BONUS_FOUILLE) sur les
	pièges cachés à portée. Réservée aux porteurs de « Détection des pièges »."""
	if _eff_int(joueur.get("detection_pieges")) <= 0:
		return {"error": "Vous ne savez pas chercher les pièges."}
	err = _garde_action(joueur)
	if err:
		return {"error": err}
	_payer_action(joueur)
	combat_doc["log"].append({
		"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys",
		"texte": f"🔎 {joueur['nom']} fouille les environs.",
	})
	reperes = _detecter_pieges(combat_doc, joueur, bonus=pieges_util.PIEGE_BONUS_FOUILLE,
							   nouvelle_tentative=True, rand_fn=rand_fn)
	if not reperes:
		# ⚠️ Sans dire s'il y avait quelque chose à trouver.
		combat_doc["log"].append({
			"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys",
			"texte": f"🔎 {joueur['nom']} ne trouve rien.",
		})
	return {"fouille": True, "reperes": [p["id"] for p in reperes]}


def _action_desamorcer(combat_doc: dict, joueur: dict, piege_id: str | None,
					   rand_fn=None) -> dict:
	"""Désamorçage d'un piège DÉTECTÉ au contact : 1 action, jet d100 contre
	`seuil_desamorcage`. Réussite ⇒ inerte (+XP_DESAMORCAGE) ; échec ⇒ il reste actif, on
	peut retenter. Une animation + un son pour chaque issue."""
	if _eff_int(joueur.get("desamorcage")) <= 0:
		return {"error": "Vous ne savez pas désamorcer les pièges."}
	piege = next((p for p in pieges_util.pieges_desamorcables(
		_pieges(combat_doc), joueur, jetons.cases_emprise(joueur)) if p.get("id") == piege_id),
		None)
	if piege is None:
		return {"error": "Aucun piège désamorçable ici."}
	err = _garde_action(joueur)
	if err:
		return {"error": err}
	_payer_action(joueur)
	seuil = pieges_util.seuil_desamorcage(joueur, piege)
	roll = _d100(rand_fn)
	reussi = roll <= seuil
	if reussi:
		piege["etat"] = pieges_util.ETAT_DESAMORCE
		joueur["xp_pieges"] = _eff_int(joueur.get("xp_pieges")) + pieges_util.XP_DESAMORCAGE
		texte = (f"🛠 {joueur['nom']} désamorce le piège (jet {roll} / seuil {seuil}) "
				 f"(+{pieges_util.XP_DESAMORCAGE} XP).")
		anim = pieges_util.ANIM_DESAMORCAGE_REUSSI
	else:
		texte = f"🛠 {joueur['nom']} échoue à désamorcer le piège (jet {roll} / seuil {seuil})."
		brise = pieges_util.briser_outil(joueur, roll)
		if brise:
			texte += f" {brise['nom']} se brise dans le mécanisme."
		anim = pieges_util.ANIM_DESAMORCAGE_RATE
	# Ancrée sur le désamorceur : le piège n'est pas un acteur, le client ne sait placer un
	# sprite que sur un id de snapshot.
	combat_doc["log"].append(_avec_vfx({
		"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys", "texte": texte,
	}, "desamorcage", joueur.get("id", ""), anim))
	return {"desamorce": reussi, "piege_id": piege["id"]}


def _action_poser_piege(combat_doc: dict, joueur: dict, piege_arg: dict | None,
						x, y, grid: dict) -> dict:
	"""Pose d'un piège du JOUEUR (compétence `pose_piege`, item déjà retiré du sac par le
	router — qui le rend si on refuse ici). 1 action ; case au sol, libre, sans piège actif,
	à portée de l'emprise. L'emprise du piège = carré de rayon `zone`."""
	pose = (piege_arg or {}).get("pose")
	if not pose:
		return {"error": "Compétence de pose invalide."}
	if x is None or y is None:
		return {"error": "Case manquante."}
	x, y = int(x), int(y)
	cells = grid["cells"]
	if not pieges_util.case_au_sol(cells, x, y):
		return {"error": "On ne pose pas de piège ici."}
	if pieges_util.distance_piege({"cases": [[x, y]]}, jetons.cases_emprise(joueur)) > pose["portee"]:
		return {"error": "Case hors de portée."}
	if _occupied_at(combat_doc, x, y):
		return {"error": "Case occupée."}
	if any(pieges_util.est_actif(p) and pieges_util.couvre(p, [(x, y)])
		   for p in _pieges(combat_doc)):
		return {"error": "Un piège occupe déjà cette case."}
	err = _garde_action(joueur)
	if err:
		return {"error": err}
	_payer_action(joueur)
	serie = len(_pieges(combat_doc))
	piege = pieges_util.nouveau_piege(
		f"piege_j{combat_doc.get('pieges_serie', 0)}_{serie}", pieges_util.CAMP_JOUEUR, x, y,
		pose["danger"], cases=pieges_util.cases_carre(x, y, pose["zone"], cells),
		degats=pose["degats"], effets=pose["effets"],
		nom=pose.get("nom") or piege_arg.get("nom") or "Piège",
		icon=pose.get("icon") or piege_arg.get("icon") or "🪤",
		poseur_id=joueur.get("id"))
	combat_doc.setdefault("pieges", []).append(piege)
	# L'item posé a quitté le sac → la charge portée baisse (même séquence qu'un composant).
	poids = float((piege_arg or {}).get("poids_consomme", 0) or 0)
	if poids:
		joueur["charge"] = round(max(0.0, joueur.get("charge", 0) - poids), 2)
		_ajuster_charge_magique(joueur, -poids)
		_recompute_player_deplacement(joueur)
	combat_doc["log"].append({
		"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys",
		"texte": f"{piege['icon']} {joueur['nom']} pose {piege['nom']} en [{x},{y}].",
	})
	return {"pose": True, "piege_id": piege["id"]}


# ── TRÉSOR (utils/tresor.py) ──────────────────────────────────────────────────
# `etages.tresors[<lieu>]` : le coffre de chaque étage visité, tiré à la première entrée de
# l'expédition — {x, y, nom, icon, etat, objets, cuivre, piege_id, mimique?, renforts?}.
# ⚠️ Jamais servi au client (`vue_client` le remplace par `etages.tresor`, vue publique) :
# il porte le contenu d'un coffre fermé et les monstres que son piège réserve.
# Son piège vit dans `combat_doc["pieges"]` tant que le groupe est à l'étage (détection,
# désamorçage, rendu : ceux de tout piège), et retourne dans le coffre quand il le quitte.

def _tresor_courant(combat_doc: dict) -> dict | None:
	etages = combat_doc.get("etages") or {}
	return (etages.get("tresors") or {}).get(etages.get("etage"))


def _piege_du_tresor(combat_doc: dict, etat: dict | None) -> dict | None:
	pid = (etat or {}).get("piege_id")
	return next((p for p in _pieges(combat_doc) if pid and p.get("id") == pid), None)


def installer_tresor(combat_doc: dict, tresor: dict | None, grid: dict,
					 point_apparition: dict | None = None, rand_fn=None) -> None:
	"""Pose le coffre de l'étage courant, APRÈS `_place_actors` et `_poser_pieges`.

	Première entrée de l'expédition : `tresor` (`tresor.preparer_tresor`) est mémorisé et
	placé — case écrite, sinon tirée loin du départ, hors passages et acteurs. Retour à un
	étage déjà vu : son coffre tel qu'on l'a laissé (`tresor` ignoré), piège compris ; une
	mimique qu'on n'a pas abattue y attend toujours. Un piège de salle sur la case du coffre
	est retiré : le coffre a le sien."""
	etages = combat_doc.get("etages")
	if not etages:
		return
	tresors = etages.setdefault("tresors", {})
	lieu = etages.get("etage")
	etat = tresors.get(lieu)
	if etat is None:
		if not tresor:
			return
		depart = ((int(point_apparition.get("x", -1)), int(point_apparition.get("y", -1)))
				  if point_apparition else None)
		interdites = set(_occupied_set(combat_doc))
		for p in etages.get("passages") or []:
			pos = p.get("pos") or {}
			if pos.get("x") is not None and pos.get("y") is not None:
				interdites.add((int(pos["x"]), int(pos["y"])))
		case = tresor_util.case_du_tresor(grid["cells"], grid["dims"], tresor.get("pos"),
										  depart, interdites, rand_fn=rand_fn)
		if case is None:
			return
		etat = {k: v for k, v in tresor.items() if k not in ("pos", "piege", "lieu")}
		etat.update({"x": case[0], "y": case[1], "etat": tresor_util.ETAT_FERME})
		if tresor.get("piege"):
			etat["piege"] = tresor_util.nouveau_piege_du_coffre(
				f"piege_tresor_{len(tresors)}", case[0], case[1], tresor["piege"], etat["nom"])
			etat["piege_id"] = etat["piege"]["id"]
		tresors[lieu] = etat
	case = (etat["x"], etat["y"])
	combat_doc["pieges"] = [p for p in _pieges(combat_doc)
							if not pieges_util.couvre(p, [case])]
	if etat.get("piege"):
		combat_doc["pieges"].append(etat.pop("piege"))
		for j in combat_doc["joueurs"]:
			if _debout(j):
				_detecter_pieges(combat_doc, j, rand_fn=rand_fn)
	if etat.get("etat") == tresor_util.ETAT_ANIME and etat.get("mimique"):
		_faire_surgir_mimique(combat_doc, etat, grid)


def _ranger_tresor(combat_doc: dict) -> None:
	"""On quitte l'étage : le piège du coffre (désamorcé, déclenché ou intact) y reste."""
	etat = _tresor_courant(combat_doc)
	piege = _piege_du_tresor(combat_doc, etat)
	if piege is not None:
		etat["piege"] = piege


def _numeroter_monstre(combat_doc: dict, monstre: dict) -> dict:
	"""Id à la suite de TOUS les monstres de l'expédition (cf. `changer_d_etage`)."""
	archives = (combat_doc.get("etages") or {}).get("archives") or []
	monstre["id"] = f"monstre_{len(archives) + len(combat_doc.get('monstres') or [])}"
	return monstre


def _faire_surgir_mimique(combat_doc: dict, etat: dict, grid: dict) -> dict | None:
	"""Le coffre s'anime : sa mimique paraît sur la case du coffre (ou au plus près), sait
	où est le groupe et joue juste après l'acteur courant (comme une invocation)."""
	m = _numeroter_monstre(combat_doc, copy.deepcopy(etat["mimique"]))
	places = _cases_invocation(combat_doc, grid, {"pos": {"x": etat["x"], "y": etat["y"]}},
							   1, m.get("jeton"))
	if not places:
		return None
	m["pos"] = places[0]["pos"]
	if places[0]["cap"]:
		m["cap"] = places[0]["cap"]
	if places[0]["reduit"]:
		m.pop("jeton", None)
	m["detecte"] = True
	_appliquer_couvert(m, bool(combat_doc.get("couvert")))
	combat_doc["monstres"].append(m)
	combat_doc["ordre_initiative"].insert(combat_doc.get("acteur_courant_index", 0) + 1, m["id"])
	etat["etat"] = tresor_util.ETAT_ANIME
	etat["mimique_id"] = m["id"]
	return m


def _faire_accourir(combat_doc: dict, renforts: list, origine: dict, grid: dict) -> list:
	"""Alarme : les renforts paraissent dans la région du coffre, à au moins
	DISTANCE_MIN_APPARITION de l'ouvreur (ils accourent de loin), et savent où est le
	groupe. En fin d'ordre d'initiative : ils jouent au prochain passage de la ronde."""
	ox, oy = origine["pos"]["x"], origine["pos"]["y"]
	region = _reachable_region(grid["cells"], grid["dims"], grid.get("nav", {}), (ox, oy))
	occupees = _occupied_set(combat_doc)
	arrives = []
	for brut in renforts or []:
		m = _numeroter_monstre(combat_doc, copy.deepcopy(brut))
		pool = [c for c in region if c not in occupees]
		loin = [c for c in pool if max(abs(c[0] - ox), abs(c[1] - oy)) >= DISTANCE_MIN_APPARITION]
		pool = sorted(loin or pool)
		if not pool:
			break
		if jetons.est_grand(m):
			random.shuffle(pool)
			if not _poser_emprise(m, pool, region, occupees, origine, dims=grid["dims"]):
				m.pop("jeton", None)
				m["pos"] = {"x": pool[0][0], "y": pool[0][1]}
		else:
			c = random.choice(pool)
			m["pos"] = {"x": c[0], "y": c[1]}
			m["cap"] = jetons.cap_vers(m, origine)
		occupees.update(jetons.cases_emprise(m))
		m["detecte"] = True
		_appliquer_couvert(m, bool(combat_doc.get("couvert")))
		combat_doc["monstres"].append(m)
		combat_doc["ordre_initiative"].append(m["id"])
		arrives.append(m)
	return arrives


def _mimique_abattue(combat_doc: dict, etat: dict) -> bool:
	mid = etat.get("mimique_id")
	return not any(m.get("id") == mid and m.get("vivant") for m in combat_doc.get("monstres") or [])


def _etat_tresor(combat_doc: dict, etat: dict | None) -> str | None:
	"""État LU du coffre : une mimique abattue rend le coffre (fermé, son piège a joué)."""
	if not etat:
		return None
	if etat.get("etat") == tresor_util.ETAT_ANIME and _mimique_abattue(combat_doc, etat):
		return tresor_util.ETAT_FERME
	return etat.get("etat")


def _menace_au_contact(combat_doc: dict, joueur: dict) -> bool:
	return any(m["vivant"] and _cheby(joueur, m) <= 1 for m in combat_doc["monstres"])


def _peut_ouvrir_tresor(combat_doc: dict, joueur: dict | None) -> bool:
	"""Garde UNIQUE de l'ouverture (action et bouton du client)."""
	etat = _tresor_courant(combat_doc)
	return bool(joueur and joueur.get("character_id") and joueur.get("pos")
				and _debout(joueur) and joueur.get("jouable", True) is not False
				and _etat_tresor(combat_doc, etat) in tresor_util.ETATS_OUVRABLES
				and tresor_util.a_portee(etat, jetons.cases_emprise(joueur))
				and not _menace_au_contact(combat_doc, joueur))


def _peut_examiner_tresor(combat_doc: dict, joueur: dict | None) -> bool:
	"""Garde UNIQUE de l'examen (action et bouton du client) : « Détection des pièges », coffre
	FERMÉ au contact, pas d'ennemi au corps à corps. ⚠️ Proposé que le coffre soit piégé ou
	non — ne le masquer que sans piège trahirait le coffre ; il disparaît seulement quand le
	piège est déjà connu de tous (repéré, désamorcé ou déclenché)."""
	etat = _tresor_courant(combat_doc)
	if not (joueur and _eff_int(joueur.get("detection_pieges")) > 0
			and joueur.get("character_id") and joueur.get("pos") and _debout(joueur)
			and joueur.get("jouable", True) is not False
			and _etat_tresor(combat_doc, etat) == tresor_util.ETAT_FERME
			and tresor_util.a_portee(etat, jetons.cases_emprise(joueur))
			and not _menace_au_contact(combat_doc, joueur)):
		return False
	piege = _piege_du_tresor(combat_doc, etat)
	return piege is None or piege.get("etat") == pieges_util.ETAT_CACHE


def _action_examiner_tresor(combat_doc: dict, joueur: dict, rand_fn=None) -> dict:
	"""Examiner le coffre avant de l'ouvrir : 1 action, nouveau jet de détection sur SON seul
	piège avec `PIEGE_BONUS_EXAMEN`. Repéré ⇒ détecté (+XP_DETECTION), donc désamorçable au
	contact par qui sait désamorcer. Répétable, une action à chaque fois.
	⚠️ L'échec et l'absence de piège s'écrivent pareil : le journal ne trahit rien."""
	if _eff_int(joueur.get("detection_pieges")) <= 0:
		return {"error": "Vous ne savez pas chercher les pièges."}
	if not _peut_examiner_tresor(combat_doc, joueur):
		return {"error": "Aucun coffre à examiner ici."}
	err = _garde_action(joueur)
	if err:
		return {"error": err}
	_payer_action(joueur)
	etat = _tresor_courant(combat_doc)
	tour, nom = combat_doc["tour"], joueur["nom"]
	combat_doc["log"].append({"tour": tour, "acteur": nom, "kind": "sys",
							  "texte": f"🔎 {nom} examine {etat['nom']}."})
	piege = _piege_du_tresor(combat_doc, etat)
	if piege is not None:
		aid = joueur.get("id", "")
		if aid not in piege.setdefault("tentes", []):
			piege["tentes"].append(aid)
		seuil = pieges_util.seuil_detection(joueur, piege, pieges_util.PIEGE_BONUS_EXAMEN)
		roll = _d100(rand_fn)
		if roll <= seuil:
			piege["etat"] = pieges_util.ETAT_DETECTE
			joueur["xp_pieges"] = _eff_int(joueur.get("xp_pieges")) + pieges_util.XP_DETECTION
			combat_doc["log"].append({
				"tour": tour, "acteur": nom, "kind": "sys",
				"texte": f"🪤 {nom} repère un piège sur le coffre (jet {roll} / seuil {seuil}) "
						 f"(+{pieges_util.XP_DETECTION} XP).",
			})
			return {"examen": True, "repere": True}
	combat_doc["log"].append({"tour": tour, "acteur": nom, "kind": "sys",
							  "texte": f"🔎 {nom} ne trouve rien de suspect."})
	return {"examen": True, "repere": False}


def _action_ouvrir_tresor(combat_doc: dict, joueur: dict, grid: dict) -> dict:
	"""Ouvrir le coffre de l'étage : 1 action, au contact, même en plein combat — mais pas
	avec un ennemi au corps à corps (règle du ramassage d'une carcasse).

	Piège encore actif (caché ou seulement détecté) ⇒ il se déclenche d'abord : dégâts à
	l'ouvreur, alarme, ou mimique — le coffre s'anime et ne s'ouvre qu'une fois abattu.
	Puis l'ouvreur emporte ce que sa charge permet (au sac à la fin du combat, quelle que
	soit l'issue, comme le butin ramassé), plus toute la bourse ; le reste demeure dans le
	coffre, qu'un autre peut vider."""
	etat = _tresor_courant(combat_doc)
	if _etat_tresor(combat_doc, etat) not in tresor_util.ETATS_OUVRABLES:
		return {"error": "Aucun coffre à ouvrir ici."}
	if not joueur.get("character_id") or joueur.get("jouable", True) is False:
		return {"error": "Seul un membre du groupe peut ouvrir ce coffre."}
	if not tresor_util.a_portee(etat, jetons.cases_emprise(joueur)):
		return {"error": "Le coffre est hors de portée."}
	if _menace_au_contact(combat_doc, joueur):
		return {"error": "Un ennemi vous menace au corps à corps."}
	err = _garde_action(joueur)
	if err:
		return {"error": err}
	_payer_action(joueur)
	etat["etat"] = _etat_tresor(combat_doc, etat)
	tour, nom = combat_doc["tour"], joueur["nom"]
	combat_doc["log"].append({"tour": tour, "acteur": nom, "kind": "sys",
							  "texte": f"{etat['icon']} {etat['nom']} : {nom} l'ouvre."})
	piege = _piege_du_tresor(combat_doc, etat)
	if piege is not None and pieges_util.est_actif(piege):
		piege["etat"] = pieges_util.ETAT_DECLENCHE
		effet = piege.get("effet")
		if effet == tresor_util.EFFET_MIMIQUE and etat.get("mimique"):
			m = _faire_surgir_mimique(combat_doc, etat, grid)
			if m is not None:
				combat_doc["log"].append(_avec_etat(_avec_vfx({
					"tour": tour, "acteur": m["nom"], "kind": "sys",
					"texte": f"{etat['icon']} Le coffre s'anime : {m['nom']} !",
				}, "piege", m["id"], pieges_util.ANIM_DECLENCHEMENT), m))
				return {"tresor": "mimique", "monstre_id": m["id"]}
			effet = tresor_util.EFFET_DEGATS   # nulle part où paraître : la lame part quand même
		if effet == tresor_util.EFFET_ALARME:
			arrives = _faire_accourir(combat_doc, etat.pop("renforts", None), joueur, grid)
			combat_doc["log"].append(_avec_vfx({
				"tour": tour, "acteur": nom, "kind": "sys",
				"texte": f"🔔 Le coffre sonne l'alarme : {len(arrives)} créature(s) accourent !",
			}, "piege", joueur.get("id", ""), pieges_util.ANIM_DECLENCHEMENT))
		else:
			_declencher_sur_joueur(combat_doc, piege, joueur)
		if combat_doc.get("status", "active") != "active" or not _debout(joueur):
			return {"tresor": "piege"}
	pris, restes = tresor_util.prendre(etat.get("objets"), joueur.get("charge", 0),
									   joueur.get("charge_max", 0))
	for o in pris:
		joueur.setdefault("butin_ramasse", []).append({"item": o["item"], "poids": o["poids"]})
		joueur["charge"] = round(joueur.get("charge", 0) + o["poids"], 2)
		_ajuster_charge_magique(joueur, o["poids"],
								charge_magie.coefficient_item(get_doc(o["item"]) or {}))
	if pris:
		_recompute_player_deplacement(joueur)
	cuivre = _eff_int(etat.pop("cuivre", 0))
	if cuivre:
		joueur["cuivre_ramasse"] = _eff_int(joueur.get("cuivre_ramasse")) + cuivre
	etat["objets"] = restes
	etat["etat"] = tresor_util.ETAT_OUVERT if restes else tresor_util.ETAT_VIDE
	trouve = [f"{o.get('icon', '')} {o['nom']}".strip() for o in pris]
	if cuivre:
		trouve.append(f"🪙 {cuivre} cuivre")
	texte = (f"{nom} emporte : {', '.join(trouve)}." if trouve else f"{nom} ne trouve rien à emporter.")
	if restes:
		texte += f" Trop lourd : {len(restes)} objet(s) restent dans le coffre."
	combat_doc["log"].append({"tour": tour, "acteur": nom, "kind": "sys", "texte": texte})
	return {"tresor": etat["etat"], "pris": [o["nom"] for o in pris], "cuivre": cuivre,
			"restes": len(restes), "charge": joueur.get("charge", 0)}


def vue_client(combat_doc: dict) -> dict:
	"""Ce que le CLIENT reçoit du doc de combat — copie superficielle, le doc n'est pas muté.

	⚠️ Seul filtre des pièges cachés : le doc part tel quel au navigateur, qui les lirait
	sinon dans la console. Pose aussi ce que le client ne recalcule pas (§10) : les pièges
	que l'ACTEUR COURANT peut désamorcer, et s'il peut fouiller."""
	annoter_passages(combat_doc)
	# ⚠️ Posé dans TOUS les combats, pièges ou non : un bouton « Fouiller » qui n'apparaîtrait
	# que sur une carte piégée trahirait la carte.
	vue = dict(combat_doc)
	# CHASSEURS FURTIFS cachés : ni jeton, ni badge d'initiative tant qu'ils n'ont pas surgi.
	caches = {m.get("id") for m in combat_doc.get("monstres") or [] if m.get("cache")}
	if caches:
		vue["monstres"] = [m for m in combat_doc["monstres"] if m.get("id") not in caches]
		ordre = combat_doc.get("ordre_initiative") or []
		idx = int(combat_doc.get("acteur_courant_index", 0) or 0)
		courant = ordre[idx] if 0 <= idx < len(ordre) else None
		vue["ordre_initiative"] = [i for i in ordre if i not in caches]
		if courant in vue["ordre_initiative"]:
			vue["acteur_courant_index"] = vue["ordre_initiative"].index(courant)
	# TRÉSOR : jamais `etages.tresors` (contenu fermé, monstres réservés) — sa vue publique.
	if combat_doc.get("etages"):
		etages = {k: v for k, v in combat_doc["etages"].items() if k != "tresors"}
		etat = _tresor_courant(combat_doc)
		publique = tresor_util.vue_publique(
			dict(etat, etat=_etat_tresor(combat_doc, etat)) if etat else None)
		if publique:
			etages["tresor"] = publique
		vue["etages"] = etages
	tous = _pieges(combat_doc)
	vue["pieges"] = pieges_util.pieges_publics(tous)
	acteur = None
	ordre = combat_doc.get("ordre_initiative") or []
	idx = int(combat_doc.get("acteur_courant_index", 0) or 0)
	if 0 <= idx < len(ordre):
		acteur = _get_joueur(combat_doc, ordre[idx])
	vue["pieges_desamorcables"] = ([p["id"] for p in pieges_util.pieges_desamorcables(
		tous, acteur, jetons.cases_emprise(acteur))] if acteur and acteur.get("pos") else [])
	vue["peut_fouiller"] = bool(acteur and _eff_int(acteur.get("detection_pieges")) > 0)
	vue["peut_desamorcer"] = bool(acteur and _eff_int(acteur.get("desamorcage")) > 0)
	vue["peut_ouvrir_tresor"] = _peut_ouvrir_tresor(combat_doc, acteur)
	vue["peut_examiner_tresor"] = _peut_examiner_tresor(combat_doc, acteur)
	vue["contenants_butin"] = contenants_butin(combat_doc)
	return vue


def contenants_butin(combat_doc: dict) -> list:
	"""Contenants des membres éligibles au butin (ni monture morte, ni personne escortée —
	mêmes filtres que `/collect`), comme destinataires de l'overlay de répartition. Calculé
	seulement quand une répartition est ouverte (victoire, ou butin d'étage en attente) : il
	relit le doc de chaque membre. Chaque entrée porte `character_id` = son porteur."""
	if combat_doc.get("status") != "victoire" and not (combat_doc.get("etages") or {}).get("butin_etage"):
		return []
	import time
	out = []
	for j in combat_doc.get("joueurs") or []:
		cid = j.get("character_id")
		if not cid or j.get("morte") or j.get("est_protege"):
			continue
		doc = get_doc(cid)
		if not doc:
			continue
		# Déjà finalisé pour ce membre : le butin d'étage est DANS le contenant, ne pas le recompter.
		deja_verse = combat_doc.get("_id") in (doc.get("combats_recompenses") or [])
		attente = {} if deja_verse else {
			contenants_util.cle(cid, i): kg
			for i, kg in butin_contenant_en_attente(j, doc.get("inventaire")).items()}
		for c in contenants_util.destinations([doc], get_doc, int(time.time()), en_attente=attente):
			c["character_id"] = cid
			c["porteur_nom"] = j.get("nom") or c["porteur_nom"]
			out.append(c)
	return out


def _effets_a_reverser(snap: dict) -> list:
	"""Effets à durée d'un snapshot qui survivent à la SORTIE du combat.

	SOURCE UNIQUE des trois sites de `finalize_combat` (membre du groupe, monture, personne
	escortée) : un buff est un buff, qu'il ait été lancé avant le combat ou pendant, et il
	ne meurt pas avec lui. `pose_tour` n'a de sens qu'en combat et ne suit pas.

	⚠️ Un effet MAINTENU ne suit pas non plus, et c'est l'essentiel : il n'existe que tant
	que quelqu'un paie son entretien chaque round, et il n'y a pas de round en exploration.
	Le reverser tel quel poserait sur le personnage un buff que plus rien ne prélève et que
	plus rien ne fait tomber — permanent et gratuit, donc un exploit. Même raison pour une
	AURA : elle n'existe que tant que son porteur est à côté. Un effet en TEMPS RÉEL suit
	tant que son échéance n'est pas passée (`effet_en_cours`). Un ÉTAT MENTAL non plus (sommeil
	posé sur un joueur par un boss) : il ne gouverne qu'un tour de combat. Ni un DÉFI, qui
	meurt avec la présence du monstre qui l'a lancé.
	"""
	maintenant = now_epoch()
	return [
		{k: v for k, v in eff.items() if k not in ("pose_tour", "maintenu", "maintien")}
		for eff in (snap or {}).get("effets_actifs") or []
		if effet_en_cours(eff, maintenant) and not eff.get("maintenu") and not eff.get("aura")
		and not any(eff.get(c) for c in (*ETATS_MENTAUX, "provocation"))
	]


def _payer_cout_pv(combat_doc: dict, joueur: dict, source: dict, cout_pv: int) -> None:
	"""Le lanceur paie une partie du prix en SANG (`effets.cout_pv`).

	« Certains effets peuvent remplacer tout ou partie de leur coût en PM par une dépense
	directe de PV, faisant de la vie du jeteur une ressource magique utilisable. »

	⚠️ Ces PV ne sont PAS des dégâts subis : ils ne déclenchent aucun test de concentration,
	ne passent par aucun lien de vie et ne rompent pas la furtivité. La dépense est
	volontaire — c'est le prix demandé, pas un coup reçu.
	⚠️ L'appelant a déjà garanti `currentPV > cout_pv` : le plancher est ici une ceinture.
	"""
	if cout_pv <= 0:
		return
	joueur["currentPV"] = max(1, _eff_int(joueur.get("currentPV")) - cout_pv)
	combat_doc.setdefault("log", []).append(_avec_etat({
		"tour": int(combat_doc.get("tour", 0) or 0),
		"acteur": joueur.get("nom", "?"),
		"kind": "sys",
		"texte": f"{joueur.get('nom', '?')} paie {(source or {}).get('nom', 'le sort')} "
				 f"de son sang : −{cout_pv} PV.",
	}, joueur))


def pm_payables(acteur: dict, cout_pm: int, kind: str, cout_pv: int = 0) -> bool:
	"""Les PM de cette capacité sont-ils payables ? Un SORT peut l'être de sang
	(`sorts.pv_de_la_dette`), une compétence jamais."""
	dette = _eff_int(acteur.get("dette_sang")) if kind == "sort" else 0
	return pv_de_la_dette(cout_pm, _eff_int(acteur.get("currentPM")),
						  _eff_int(acteur.get("currentPV")), dette, cout_pv) is not None


def _debiter_pm(combat_doc: dict, joueur: dict, cout_pm: int, source: dict | None) -> None:
	"""CHOKEPOINT du débit des PM d'une capacité, garde `pm_payables` déjà passée : ce que la
	réserve ne couvre pas se paie en PV, comme un `cout_pv` (ni coup reçu, ni concentration)."""
	disponibles = max(0, _eff_int(joueur.get("currentPM")))
	joueur["currentPM"] = max(0, disponibles - _eff_int(cout_pm))
	_payer_cout_pv(combat_doc, joueur, source or {}, max(0, _eff_int(cout_pm) - disponibles))


def _buff_du_lanceur(combat_doc: dict, joueur: dict, source: dict, effets: dict) -> None:
	"""BUFF DU LANCEUR (`effets.buffs_lanceur`, RÉSOLU) d'une capacité qui vise un ENNEMI :
	posé sur le lanceur au lancement, touche ou non (comme `cout_pv`), pour la `duree` de
	la capacité — Défi d'honneur du duelliste : il provoque ET il s'échauffe. Entrée à part
	(`source_id` suffixé) : ne remplace pas le debuff que la même capacité pose sur sa cible."""
	buffs = {c: v for c, v in ((effets or {}).get("buffs_lanceur") or {}).items() if v}
	if not buffs or (effets or {}).get("duree", 0) in (0, None) or not _debout(joueur):
		return
	src = dict(source or {}, id=f"{identite_source(source)}:lanceur")
	entree = _empiler_effet_combat(joueur, src, {"buffs": buffs, "duree": effets["duree"]},
								   combat_doc["tour"])
	if entree:
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": int(combat_doc.get("tour", 0) or 0), "acteur": joueur.get("nom", "?"),
			"kind": "sys",
			"texte": f"{(source or {}).get('icon', '✨')} {joueur.get('nom', '?')} s'échauffe : "
					 + ", ".join(f"{c} {v:+d}" for c, v in buffs.items())
					 + f" ({entree['restants']} tour(s)).",
		}, joueur))


def _armer_incantation(combat_doc: dict, joueur: dict, sdoc: dict, effets: dict,
					   cible_id: str | None, dx, dy, kind: str = "sort",
					   camp: str = "joueur") -> dict:
	"""Arme une incantation LONGUE, puis y verse déjà les PA du tour en cours.

	Le sort ne part pas : il devient un état du snapshot que `_avancer_incantation` fera
	progresser à chaque tour du lanceur. La cible visée est mémorisée telle quelle et
	re-validée à la résolution.

	⚠️ `doc` et `effets` sont STOCKÉS dans le combat, pas relus plus tard : la résolution a
	lieu depuis `_reset_turn_budget`, qui n'a aucun accès à la base (tout `utils/combat` est
	du calcul pur). Ce sont des dicts normalisés, donc sérialisables tels quels.
	"""
	profil = _profil_de(kind)
	joueur["incantation"] = {
		"sort_id": sdoc.get("id", ""),
		# ⚠️ Le TYPE est mémorisé avec le reste : la résolution a lieu des tours plus tard,
		# depuis `_reset_turn_budget`, qui n'a aucun moyen de redeviner si ce qui s'arme est
		# un sort ou une compétence. Absent (bloc armé avant le partage) ⇒ `sort`.
		"kind": profil["cle"],
		"nom": sdoc.get("nom", profil["nom_defaut"]),
		"icon": sdoc.get("icon", profil["icon_defaut"]),
		"doc": dict(sdoc),
		"effets": dict(effets or {}),
		"cible_id": cible_id,
		"dx": dx,
		"dy": dy,
		"pa_total": max(1, int(sdoc.get("incantation", 1) or 1)),
		"pa_investis": 0,
		# ⚠️ **Le seul tarif de charge FIGÉ du jeu**, et c'est voulu : une incantation
		# absorbe tout le budget du lanceur et NE S'ABANDONNE PAS. Facturer au tarif du
		# moment où l'on s'engage est cohérent avec cet engagement — et recalculer à
		# chaque tranche ferait varier le prix d'un round à l'autre sous un ramassage.
		"pm_total": _cout_pm_charge(joueur, sdoc),
		"pm_verses": 0,
		# Camp du lanceur : un MONSTRE achève par son propre chemin (`_achever_incantation_monstre`),
		# le joueur par `_lancer_capacite`. Absent (bloc d'avant) ⇒ joueur.
		"camp": camp,
	}
	combat_doc.setdefault("log", []).append(_avec_etat({
		"tour": int(combat_doc.get("tour", 0) or 0),
		"acteur": joueur.get("nom", "?"),
		"kind": "sys",
		"texte": f"{joueur.get('nom', '?')} entame l'incantation de "
				 f"{sdoc.get('nom', profil['nom_defaut'])} "
				 f"({joueur['incantation']['pa_total']} PA).",
	}, joueur))
	_avancer_incantation(combat_doc, joueur)
	# ⚠️ Relu APRÈS l'avancement : le tour a pu la mener à terme (le sort est parti) ou la
	# rompre (plus de PM). Renvoyer le bloc capturé avant afficherait une barre de progression
	# pour une incantation qui n'existe plus.
	return {profil["cle"]: sdoc.get("nom"), "incantation": _incantation_payload(joueur)}


def _incantation_payload(joueur: dict) -> dict | None:
	"""Vue CLIENT de l'incantation en cours — None s'il n'y en a pas.

	⚠️ `doc` et `effets` en sont retirés : le client n'a rien à en faire, et le sort complet
	pèse plus lourd que tout le reste du payload d'action."""
	inc = (joueur or {}).get("incantation")
	if not inc:
		return None
	return {k: v for k, v in inc.items() if k not in ("doc", "effets")}


def _rompre_incantation(combat_doc: dict, joueur: dict, texte: str) -> None:
	"""L'incantation en cours s'arrête sans que le sort parte. Les PM déjà versés sont PERDUS.

	« Une interruption peut donc faire perdre les PM déjà dépensés » : c'est tout le risque
	du mage artilleur, et la raison pour laquelle ses alliés doivent le couvrir. Les
	composants consommés, eux, sont partis dès le démarrage — eux aussi sont perdus.
	"""
	inc = joueur.get("incantation")
	if not inc:
		return
	# ⚠️ Posé à None plutôt que retiré : `incantation` est dans `CHAMPS_ETAT`, et
	# `_avec_etat` ne photographie que les clés PRÉSENTES. Retirée, la fin de l'incantation
	# ne serait jamais gelée et la barre de progression du client resterait pleine jusqu'au
	# prochain rafraîchissement complet.
	joueur["incantation"] = None
	perdus = _eff_int(inc.get("pm_verses"))
	combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
		"tour": int(combat_doc.get("tour", 0) or 0),
		"acteur": joueur.get("nom", "?"),
		"kind": "sys",
		"texte": texte + (f" ({perdus} PM perdus)" if perdus else ""),
	}, "dissipation", joueur.get("id", "")), joueur))


def _avancer_incantation(combat_doc: dict, joueur: dict) -> None:
	"""Verse dans l'incantation en cours TOUS les PA dont le lanceur dispose ce tour.

	« Le jeteur dépense ses PA disponibles pour faire progresser l'incantation. Les PA
	investis sont conservés d'un round à l'autre. Le sort n'est lancé qu'une fois la
	totalité des PA nécessaires dépensée. »

	Arithmétique des PM, verrouillée par `tests/test_combat_incantation.py` sur l'exemple du
	livre de règles : la tranche vaut `ceil(cout_pm / incantation)` et la réserve baisse au
	fur et à mesure, donc **les derniers PA peuvent être gratuits** — un Météore de 15 PM en
	6 PA verse 3 PM par PA, les 15 PM sont couverts au 5ᵉ, et le 6ᵉ ne coûte rien.

	⚠️ Le sort part ICI, des tours après le clic, par le même chokepoint que le lancement
	direct (`_lancer_capacite`). Sa cible est RE-VALIDÉE à ce moment : morte ou hors de portée,
	le sort se perd — c'est le prix du temps d'incantation.
	⚠️ `joueur["canalisation"]` est un COMPTEUR (cf. `_refresh_actions`) : poser
	`actions_restantes = 0` serait écrasé au premier recalcul.
	⚠️ Tolère le pseudo-doc du simulateur : sortie en tête sur un acteur sans `incantation`,
	et `get_combat_grid` n'est appelé qu'au moment de résoudre.
	"""
	inc = joueur.get("incantation")
	if not inc:
		return
	pa_total = max(1, _eff_int(inc.get("pa_total")))
	pm_total = _eff_int(inc.get("pm_total"))
	tranche = -(-pm_total // pa_total)

	while _eff_int(inc.get("pa_investis")) < pa_total and joueur.get("actions_restantes", 0) > 0:
		du = min(tranche, pm_total - _eff_int(inc.get("pm_verses")))
		if du > 0 and not pm_payables(joueur, du, inc.get("kind", "sort")):
			_rompre_incantation(
				combat_doc, joueur,
				f"{joueur.get('nom', '?')} n'a plus les {du} PM qu'exige la suite de "
				f"l'incantation : le sort se défait.")
			return
		if du > 0:
			_debiter_pm(combat_doc, joueur, du, inc)
			inc["pm_verses"] = _eff_int(inc.get("pm_verses")) + du
		inc["pa_investis"] = _eff_int(inc.get("pa_investis")) + 1
		joueur["canalisation"] = _eff_int(joueur.get("canalisation")) + 1
		_refresh_actions(joueur)

	if _eff_int(inc.get("pa_investis")) < pa_total:
		# Encore du chemin : une ligne par tour, pour que le joueur voie où il en est.
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": int(combat_doc.get("tour", 0) or 0),
			"acteur": joueur.get("nom", "?"),
			"kind": "sys",
			"texte": f"{joueur.get('nom', '?')} poursuit son incantation de "
					 f"{inc.get('nom', 'un sort')} ({inc['pa_investis']}/{pa_total} PA).",
		}, joueur))
		return

	# L'incantation aboutit : le sort part MAINTENANT.
	# ⚠️ None et non un retrait — même raison que dans `_rompre_incantation` : la clé doit
	# rester présente pour que `_avec_etat` gèle sa disparition.
	joueur["incantation"] = None
	if inc.get("camp") == "monstre":
		_achever_incantation_monstre(combat_doc, joueur, inc)
		return
	sdoc = dict(inc.get("doc") or {})
	# ⚠️ Les PM ont été versés par tranches : les redébiter ferait payer le sort deux fois.
	sdoc["cout_pm"] = 0
	grid = get_combat_grid(combat_doc)
	result, jet = _lancer_capacite(combat_doc, joueur, sdoc, inc.get("effets") or {},
								   inc.get("cible_id"), inc.get("dx"), inc.get("dy"), grid,
								   inc.get("kind", "sort"))
	if "error" in result:
		# Cible morte, hors de portée, plus de place pour l'invocation… Le sort est perdu,
		# et les PM avec lui : rien à rembourser, ils ont été dépensés round après round.
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": int(combat_doc.get("tour", 0) or 0),
			"acteur": joueur.get("nom", "?"),
			"kind": "sys",
			"texte": f"{joueur.get('nom', '?')} achève son incantation dans le vide : "
					 f"{result['error']}",
		}, joueur))
		return
	if jet and jet["fumble"]:
		_appliquer_fumble(combat_doc, joueur)
	_check_victory(combat_doc)


def _find_path(cells: list, dims: dict, start: tuple, goal: tuple, blocked: set,
			   nav: dict | None = None, flying: bool = False, ailes: bool = False) -> list | None:
	"""A* 8-directions (heuristique Chebyshev). Porté du prototype client.
	`ailes` : volant à découvert, qui se faufile entre les piliers (`_ailes_deployees`).

	Mêmes règles que le déplacement du joueur : un pas est valide s'il vise une case
	dans la grille, praticable (`cells >= 1`), non `blocked` (sauf la case d'arrivée,
	occupable par la cible) et autorisé par `nav` (masques de la carte, diagonales
	incluses). Les diagonales coûtant 1 case, l'heuristique est la distance de
	Chebyshev (admissible) plutôt que Manhattan.
	Retourne la liste [(x,y), ...] de start à goal inclus, ou None.
	"""
	nav = nav or {}
	w, h = dims["x"], dims["y"]
	sx, sy = start
	gx, gy = goal
	start_node = {"x": sx, "y": sy, "g": 0, "h": max(abs(gx - sx), abs(gy - sy)), "parent": None}
	start_node["f"] = start_node["h"]
	open_list = [start_node]
	closed = set()

	while open_list:
		open_list.sort(key=lambda n: n["f"])
		cur = open_list.pop(0)
		if cur["x"] == gx and cur["y"] == gy:
			path = []
			node = cur
			while node:
				path.append((node["x"], node["y"]))
				node = node["parent"]
			return path[::-1]
		closed.add((cur["x"], cur["y"]))
		for dx, dy in MOVE_OFFSETS:
			nx, ny = cur["x"] + dx, cur["y"] + dy
			if nx < 0 or nx >= w or ny < 0 or ny >= h:
				continue
			if not _walkable(cells, nx, ny, flying, ailes):
				continue
			if not _pas_nav_ok(nav, cells, cur["x"], cur["y"], dx, dy, ailes):
				continue
			if (nx, ny) in closed:
				continue
			is_goal = (nx == gx and ny == gy)
			if (nx, ny) in blocked and not is_goal:
				continue
			g = cur["g"] + 1
			existing = next((n for n in open_list if n["x"] == nx and n["y"] == ny), None)
			if existing is None:
				node = {"x": nx, "y": ny, "g": g, "h": max(abs(gx - nx), abs(gy - ny)), "parent": cur}
				node["f"] = node["g"] + node["h"]
				open_list.append(node)
			elif g < existing["g"]:
				existing["g"] = g
				existing["f"] = g + existing["h"]
				existing["parent"] = cur
	return None


def _nearest_passable(cells: list, dims: dict, tx: int, ty: int, occupied: set,
					  flying: bool = False) -> tuple:
	"""Case praticable et libre la plus proche de (tx, ty) par recherche en spirale."""
	w, h = dims["x"], dims["y"]
	tx = max(0, min(w - 1, tx))
	ty = max(0, min(h - 1, ty))
	for radius in range(0, max(w, h) + 1):
		for dy in range(-radius, radius + 1):
			for dx in range(-radius, radius + 1):
				if max(abs(dx), abs(dy)) != radius:
					continue
				x, y = tx + dx, ty + dy
				if _walkable(cells, x, y, flying) and (x, y) not in occupied:
					return (x, y)
	return (tx, ty)


# ── Placement initial des acteurs ─────────────────────────────────────────────
# Central placé aléatoirement sur un sol type 1 : 50 % à ~5 cases du centre, 50 % à
# ~5 cases des bords (distance élargie « ou plus » si nécessaire pour pouvoir loger
# et rejoindre les monstres). Les monstres sont ensuite dispersés aléatoirement sur
# des cases atteignables depuis lui — la région joignable est calculée une fois par
# flood fill, donc toute case tirée garantit un chemin (équivaut à « tirer au hasard
# puis tester un chemin, sinon reboucler », sans le coût de la boucle).
PLAYER_CENTER_DIST: int = 5   # mode « centre »  : distance cible depuis le centre
PLAYER_BORDER_INSET: int = 5  # mode « bordure » : distance cible depuis les bords


def _iter_cells(dims: dict):
	for y in range(dims["y"]):
		for x in range(dims["x"]):
			yield x, y


def _is_type1(cells: list, x: int, y: int) -> bool:
	"""Sol « normal » praticable (type exactement 1)."""
	return 0 <= y < len(cells) and 0 <= x < len(cells[y]) and cells[y][x] == 1


def _reachable_region(cells: list, dims: dict, nav: dict, start: tuple,
					  flying: bool = False, ailes: bool = False) -> set:
	"""Toutes les cases franchissables atteignables depuis `start`.

	Flood fill 8-directions respectant `nav` — mêmes règles que l'A* de
	déplacement (`_walkable`), donc cette région == l'ensemble des cases que l'A* sait joindre.
	"""
	sx, sy = start
	if not _walkable(cells, sx, sy, flying, ailes):
		return set()
	w, h = dims["x"], dims["y"]
	seen = {(sx, sy)}
	stack = [(sx, sy)]
	while stack:
		x, y = stack.pop()
		for dx, dy in MOVE_OFFSETS:
			nx, ny = x + dx, y + dy
			if (nx, ny) in seen or nx < 0 or nx >= w or ny < 0 or ny >= h:
				continue
			if (not _walkable(cells, nx, ny, flying, ailes)
					or not _pas_nav_ok(nav, cells, x, y, dx, dy, ailes)):
				continue
			seen.add((nx, ny))
			stack.append((nx, ny))
	return seen


def _player_cell_candidates(cells: list, dims: dict, occupied: set, mode: str) -> list:
	"""Cases type 1 libres, ordonnées selon le mode de placement du central.

	Préférence aux cases à >= distance cible (5) du centre (mode 'centre') ou des
	bords (mode 'bordure'), la plus proche de la cible d'abord puis de plus en plus
	loin (« ou plus »). Ordre aléatoire à l'intérieur d'un même palier de distance.
	"""
	w, h = dims["x"], dims["y"]
	cx, cy = w // 2, h // 2
	target = PLAYER_CENTER_DIST if mode == "centre" else PLAYER_BORDER_INSET
	tiers: dict = {}
	for x, y in _iter_cells(dims):
		if not _is_type1(cells, x, y) or (x, y) in occupied:
			continue
		if mode == "centre":
			d = max(abs(x - cx), abs(y - cy))
		else:
			d = min(x, y, w - 1 - x, h - 1 - y)
		# « d cases ou plus » : d >= cible prioritaire (excédent minimal d'abord),
		# cases plus proches que la cible reléguées en dernier recours.
		key = (0, d - target) if d >= target else (1, target - d)
		tiers.setdefault(key, []).append((x, y))
	ordered = []
	for key in sorted(tiers):
		bucket = tiers[key]
		random.shuffle(bucket)
		ordered.extend(bucket)
	return ordered


def _nearest_of(pool, ref: tuple) -> tuple | None:
	"""Case de `pool` la plus proche de `ref` (distance Chebyshev), ou None si vide."""
	best, best_d = None, None
	for c in pool:
		d = max(abs(c[0] - ref[0]), abs(c[1] - ref[1]))
		if best_d is None or d < best_d:
			best, best_d = c, d
	return best


def _first_passable_cells(cells: list, dims: dict, count: int, flying: bool = False) -> list:
	"""Les `count` premières cases franchissables en balayant depuis (0,0)."""
	out = []
	for x, y in _iter_cells(dims):
		if _walkable(cells, x, y, flying):
			out.append((x, y))
			if len(out) >= count:
				return out
	return out


def _place_actors(combat_doc: dict, grid: dict, point_apparition: dict | None = None) -> None:
	"""Place le groupe joueur puis disperse les monstres aléatoirement, en garantissant
	qu'ils peuvent rejoindre le personnage central.

	`point_apparition` ({x, y}, donjon à étages) : le central y est posé tel quel au lieu du
	tirage centre/bordure, et les monstres naissent à `DISTANCE_MIN_APPARITION` au moins.

	1. Tirage 50/50 du mode du central : ~5 cases du centre, ou ~5 cases des bords.
	2. Central + groupe potentiel sur des cases type 1 libres ; la distance s'élargit
	   (« ou plus ») jusqu'à une case dont la région atteignable peut tout loger.
	3. Vérification que tous les joueurs se rejoignent (sols >= 1) ; sinon repli sur
	   les premiers sols > 0 trouvés depuis (0,0).
	4. Monstres placés aléatoirement sur des cases de la région du central — donc
	   toujours joignables (remplace « tirer au hasard puis reboucler si non joint »).
	"""
	cells, dims = grid["cells"], grid["dims"]
	nav = grid.get("nav", {})
	joueurs = combat_doc["joueurs"]
	monstres = combat_doc["monstres"]
	occupied: set = set()

	# Cases distinctes à loger dans la région — un grand jeton en compte plusieurs.
	need = sum(l * p for l, p in (jetons.dims_jeton(a) for a in joueurs + monstres))

	# 1-2. Mode + recherche d'une case type 1 pour le central dont la région
	#      atteignable est assez grande pour le groupe ET les monstres.
	main = joueurs[0]
	main_cell, region = None, set()
	spawn = None
	if point_apparition is not None:
		spawn = (int(point_apparition.get("x", -1)), int(point_apparition.get("y", -1)))
		if _walkable(cells, spawn[0], spawn[1]):
			main_cell, region = spawn, _reachable_region(cells, dims, nav, spawn)
		else:
			spawn = None   # point hors carte ou dans un mur : placement ordinaire
	if main_cell is None:
		mode = "centre" if random.random() < 0.5 else "bordure"
		for cand in _player_cell_candidates(cells, dims, occupied, mode):
			reg = _reachable_region(cells, dims, nav, cand)
			if len(reg) >= need:
				main_cell, region = cand, reg
				break

	# FORMATION du groupe (utils/formation, panneau 👥) : hors embuscade, chaque membre qui a
	# une case la vise, tournée vers les monstres — donc posés AVANT lui, hors du carré de la
	# formation (toute rotation y reste). Les autres (escortés, gardes…) au plus près, après.
	positions = combat_doc.get("formation") or {}
	# VEILLEUR (passive de relique) : un membre qui la porte garde la formation en embuscade.
	en_formation = bool(positions) and (not formation_util.combat_embuscade(monstres)
										or any(_eff_int(j.get("veilleur")) for j in joueurs))
	monstres_places = False

	placed_ok = False
	if main_cell is not None:
		main["pos"] = {"x": main_cell[0], "y": main_cell[1]}
		occupied.add(main_cell)
		cibles = {}
		suiveurs = joueurs[1:]
		if en_formation:
			rayon = max(max(abs(p["dx"]), abs(p["dy"])) for p in positions.values())
			carre = {c for c in region
					 if max(abs(c[0] - main_cell[0]), abs(c[1] - main_cell[1])) <= rayon}
			_placer_monstres(monstres, cells, dims, region, occupied, spawn, main, exclus=carre)
			monstres_places = True
			cap = formation_util.cap_face(main_cell, [jetons.centre(m) for m in monstres])
			for j in suiveurs:
				p = positions.get(j.get("character_id"))
				if p and not j.get("est_protege") and not j.get("est_garde"):
					dx, dy = formation_util.tourner(p["dx"], p["dy"], cap)
					cibles[j["id"]] = (main_cell[0] + dx, main_cell[1] + dy)
			suiveurs = ([j for j in suiveurs if j["id"] in cibles]
						+ [j for j in suiveurs if j["id"] not in cibles])
		# Groupe potentiel : cases type 1 libres de la région, au plus près de SA cible
		# (sa case de formation, sinon le central).
		ok = True
		for j in suiveurs:
			cible = cibles.get(j["id"], main_cell)
			free = [c for c in region if c not in occupied]
			if jetons.est_grand(j):
				# Grande monture : l'ancre la plus proche de sa cible où toute l'emprise tient.
				ancres = sorted(free, key=lambda c: (max(abs(c[0] - cible[0]),
														 abs(c[1] - cible[1])), c[1], c[0]))
				if _poser_emprise(j, ancres, region, occupied, main, dims=grid["dims"]):
					continue
				j.pop("jeton", None)   # nulle part où la loger : posée en 1x1 pour ce combat
			pool = [c for c in free if _is_type1(cells, c[0], c[1])] or free
			if j["id"] in cibles:
				# Ex æquo départagés vers la cible exacte puis l'ordre de lecture : déterministe,
				# et le membre ne bascule pas du mauvais côté de la formation.
				pick = min(pool, key=lambda c: (max(abs(c[0] - cible[0]), abs(c[1] - cible[1])),
												(c[0] - cible[0]) ** 2 + (c[1] - cible[1]) ** 2,
												c[1], c[0]), default=None)
			else:
				pick = _nearest_of(pool, cible)
			if pick is None:
				ok = False
				break
			j["pos"] = {"x": pick[0], "y": pick[1]}
			occupied.add(pick)
		# 3. Tous les joueurs doivent partager la région du central.
		placed_ok = ok and all((j["pos"]["x"], j["pos"]["y"]) in region for j in joueurs)

	# 3. (repli) Aucun placement valide : premiers sols > 0 depuis (0,0).
	if not placed_ok:
		fallback = _first_passable_cells(cells, dims, len(joueurs))
		occupied = set()
		for i, j in enumerate(joueurs):
			if jetons.est_grand(j):
				j.pop("jeton", None)   # le repli pose une case par acteur
			pos = fallback[i] if i < len(fallback) else (0, 0)
			j["pos"] = {"x": pos[0], "y": pos[1]}
			occupied.add(pos)
		region = _reachable_region(cells, dims, nav, (main["pos"]["x"], main["pos"]["y"]))
		monstres_places = False   # repli : les monstres sont reposés sur la nouvelle région

	# 4. Monstres : cases aléatoires de la région du central (toutes joignables).
	if not monstres_places:
		_placer_monstres(monstres, cells, dims, region, occupied, spawn, main)


def _placer_monstres(monstres: list, cells: list, dims: dict, region: set, occupied: set,
					 spawn: tuple | None, main: dict, exclus=()) -> None:
	"""Étape 4 de `_place_actors` : chaque monstre sur une case aléatoire libre de `region`,
	à `DISTANCE_MIN_APPARITION` de `spawn` si possible, tourné vers le central. `exclus`
	(carré de la formation) : évité tant qu'il reste de la place ailleurs."""
	base = (main["pos"]["x"], main["pos"]["y"])
	for m in monstres:
		pool = [c for c in region if c not in occupied]
		hors = [c for c in pool if c not in exclus]
		pool = hors or pool
		if spawn is not None:
			loin = [c for c in pool
					if max(abs(c[0] - spawn[0]), abs(c[1] - spawn[1])) >= DISTANCE_MIN_APPARITION]
			pool = loin or pool
		if jetons.est_grand(m):
			# Grand jeton : ancres de la région dans un ordre aléatoire, tourné vers le groupe.
			ancres = sorted(pool)
			random.shuffle(ancres)
			if _poser_emprise(m, ancres, region, occupied, main, dims=dims):
				continue
			m.pop("jeton", None)   # carte trop petite : posé en 1x1 (fail-soft)
		if pool:
			pos = random.choice(pool)
		else:  # région saturée (carte minuscule) : repli sur la case libre la plus proche.
			pos = _nearest_passable(cells, dims, base[0], base[1], occupied)
		m["pos"] = {"x": pos[0], "y": pos[1]}
		m["cap"] = jetons.cap_vers(m, main)   # face au groupe, comme un grand jeton
		occupied.add(pos)


def _caps_face_a(sonde: dict, repere: dict) -> list:
	"""Les deux caps à essayer pour poser un grand jeton : celui qui fait face à `repere`,
	puis celui de l'autre axe (toujours vers lui) — un couloir peut refuser le premier."""
	premier = jetons.cap_vers(sonde, repere)
	(sx, sy), (rx, ry) = jetons.centre(sonde), jetons.centre(repere)
	if premier in ("gauche", "droite"):
		second = "bas" if ry >= sy else "haut"
	else:
		second = "droite" if rx >= sx else "gauche"
	return [premier, second]


def _poser_emprise(acteur: dict, ancres, region: set, occupied: set, repere: dict,
				   accepte=None, dims: dict | None = None) -> bool:
	"""Pose `acteur` (grand jeton) sur la première ancre de `ancres` où TOUTE son emprise tient
	dans `region` sans chevaucher `occupied`, en essayant les deux caps de `_caps_face_a`.
	`accepte(sonde)` (optionnel) : condition de plus sur la pose (cf. `_cases_invocation`).
	Mute `pos`, `cap` et `occupied` ; rend False si rien ne tient (l'appelant décide du repli).

	`dims` (bord de carte, utils/jetons.py) : faute de pose entière, une SECONDE passe laisse
	déborder l'emprise hors de la carte — cases hors carte ignorées, cases centrales dedans —,
	l'ancre devenant une case quelconque de l'emprise. La première passe, inchangée, garde la
	priorité : là où la bête tenait, elle est posée comme avant."""
	for (x, y) in ancres:
		sonde = {"pos": {"x": x, "y": y}, "jeton": acteur.get("jeton")}
		for cap in _caps_face_a(sonde, repere):
			sonde["cap"] = cap
			cases = jetons.cases_emprise(sonde)
			if (all(c in region and c not in occupied for c in cases)
					and (accepte is None or accepte(sonde))):
				acteur["pos"] = {"x": x, "y": y}
				acteur["cap"] = cap
				occupied.update(cases)
				return True
	if not dims:
		return False
	dans_carte = _dans_carte({"dims": dims})
	for (ax, ay) in ancres:
		sonde = {"pos": {"x": ax, "y": ay}, "jeton": acteur.get("jeton")}
		for cap in _caps_face_a(sonde, repere):
			largeur, profondeur = jetons.dims_jeton(sonde)
			w, h = jetons.dims_orientees(largeur, profondeur, cap)
			for dy in range(h):
				for dx in range(w):
					rect = (ax - dx, ay - dy, w, h)
					cases = jetons.cases_en_carte(rect, dans_carte)
					if (cases is None or len(cases) == w * h
							or not all(c in region and c not in occupied for c in cases)):
						continue
					essai = {"pos": {"x": rect[0], "y": rect[1]}, "jeton": acteur.get("jeton"),
							 "cap": cap}
					if accepte is not None and not accepte(essai):
						continue
					acteur["pos"] = dict(essai["pos"])
					acteur["cap"] = cap
					occupied.update(cases)
					return True
	return False


def select_battle_map(terrain_tags: list, depart_lieu: dict | None,
					  en_mer: bool = False) -> dict | None:
	"""Sélection pondérée d'un lieu battle map selon le recoupement de tags de TERRAIN.

	`terrain_tags` = décor des zones actives (`zones.terrain_tags_actifs`), PAS les
	`tags` de l'événement tiré : ceux-là nomment des créatures pour un événement
	`combat` (loup, brigand…) et ne recoupent jamais un tag de carte — le tirage était
	donc uniforme, et la mine sortait en pleine forêt une fois sur quatre.

	Un lieu de départ tagué `combat_sur_place` est rendu tel quel, sans tirage. Sinon, trois
	règles :
	  1. une salle de donjon (tag `donjon`) n'est JAMAIS tirée comme décor ordinaire —
	     on n'y descend que par son gardien (cf. § Donjons) ;
	     une carte taguée `en_mer` (pont de navire) ne l'est qu'en traversée (`en_mer`) ;
	  2. au moins UN tag commun est exigé, et le poids est le nombre de tags communs ;
	  3. repli si rien ne matche : tirage uniforme sur tout le pool hors donjon. Une
	     zone dont le terrain n'a pas encore de carte (urbaine, marais…) garde ainsi le
	     comportement historique au lieu de tomber sur la grille ouverte, et l'import
	     d'une carte au bon tag l'active sans toucher au code.

	Retourne le lieu, ou None si aucune carte exploitable (l'appelant retombe alors sur
	la grille ouverte de `get_combat_grid`).
	"""
	if combat_sur_place(depart_lieu):
		return depart_lieu
	candidates = [
		b for b in (find_docs({"type": "lieu", "categorie": "battle_map"}) or [])
		if b.get("cells") and TAG_BATTLE_MAP_EXCLU not in (b.get("tags") or [])
		and (en_mer or TAG_BATTLE_MAP_EN_MER not in (b.get("tags") or []))
	]
	if not candidates:
		return None
	# Les tags du lieu de départ restent dans le pool : ils permettent à un auteur de
	# taguer un lieu d'exploration pour surcharger le décor de ses combats.
	pool_tags = set(terrain_tags or []) | set((depart_lieu or {}).get("tags", []))
	communs = [len(set(b.get("tags", [])) & pool_tags) for b in candidates]
	matching = [(b, n) for b, n in zip(candidates, communs) if n > 0]
	if not matching:
		return random.choice(candidates)
	return random.choices([b for b, _ in matching], weights=[n for _, n in matching], k=1)[0]


def get_combat_grid(combat_doc: dict) -> dict:
	"""Résout la grille {dims, cells, nav} du combat.

	`cells`/`nav` ne sont PAS dupliqués dans le doc combat : on référence le lieu
	battle map (`battle_map_id`) et on lit sa grille à la demande. `nav` = masque des
	directions interdites par case (cf. utils.lieux.get_final_mask), comme play_town.
	Repli sur une grille ouverte (taille `grid_dims`) si aucun lieu. Tolère un ancien
	doc avec `grid` en ligne.
	"""
	bm_id = combat_doc.get("battle_map_id")
	if bm_id:
		lieu = get_doc(bm_id)
		if lieu and lieu.get("cells"):
			return {
				"dims": lieu["dimensions"],
				"cells": murs_util.murer(lieu["cells"], combat_doc),
				"nav": lieu.get("nav", {}),
			}
	if combat_doc.get("grid", {}).get("cells"):  # rétro-compat docs existants
		grid = combat_doc["grid"]
		grid.setdefault("nav", {})
		return dict(grid, cells=murs_util.murer(grid["cells"], combat_doc))
	dims = combat_doc.get("grid_dims") or {"x": DEFAULT_GRID_W, "y": DEFAULT_GRID_H}
	grid = _open_grid(dims["x"], dims["y"])
	grid["nav"] = {}  # grille ouverte = aucune direction interdite
	grid["cells"] = murs_util.murer(grid["cells"], combat_doc)
	return grid


def roll_dice(notation: str) -> int:
	"""Évalue une notation de dégâts et retourne au moins 1.

	Gère les termes simples ('1D6+3', '2D8', 'D4-1') comme les expressions
	composites issues des armes ('1D6+1D4+2', '1D8+1D6-1') : chaque terme 'nDm'
	est lancé (signe pris en compte), puis les entiers isolés sont additionnés.
	"""
	notation = notation.upper().replace(" ", "")
	total = 0
	for sign, n, sides in re.findall(r"([+-]?)(\d*)D(\d+)", notation):
		rolled = sum(random.randint(1, int(sides)) for _ in range(int(n or "1")))
		total += -rolled if sign == "-" else rolled
	# Modificateurs plats : entiers signés restants une fois les dés retirés.
	for mod in re.findall(r"[+-]?\d+", re.sub(r"[+-]?\d*D\d+", "", notation)):
		total += int(mod)
	return max(1, total)


# ── Localisation des touches ─────────────────────────────────────────────────
# Un d100 décide OÙ le coup porte ; seuls les PA de la pièce couvrant cette zone
# s'appliquent, plus ceux qui protègent partout (armure naturelle, bouclier).

# Libellés de journal — c'est par là que la mécanique devient visible en jeu.
ZONE_LIBELLE = {
	"tete": "à la tête", "epaules": "à l'épaule", "torse": "au torse",
	"bras": "au bras", "jambes": "à la jambe", "pieds": "au pied",
}


def _table_localisation() -> list:
	"""Bornes hautes triées, lues à chaud (`character_stats.LOCALISATION_TOUCHES`).
	Bornes ≤ 0 écartées : elles ne pourraient jamais gagner et fausseraient les parts."""
	table = [(int(b), str(z)) for z, b in
			 (character_stats.LOCALISATION_TOUCHES or {}).items() if int(b) > 0]
	return sorted(table)


def tirer_localisation(rand_fn=None) -> str | None:
	"""Zone frappée par ce coup — d100 contre la table des bornes hautes.

	`None` = pas de localisation (table vide ou illisible) : l'appelant retombe alors
	sur les PA agrégés, c'est-à-dire le comportement d'avant la feature.
	⚠️ `rand_fn` résolue À L'APPEL (même piège que `des_fn` de `calculer_degats`) : une
	valeur par défaut figerait la référence et les tests qui monkeypatchent `random`
	ne l'atteindraient plus."""
	table = _table_localisation()
	if not table:
		return None
	roll = (rand_fn or random.randint)(1, 100)
	for borne, zone in table:
		if roll <= borne:
			return zone
	return table[-1][1]   # jet au-delà de la dernière borne : la table ne monte pas à 100


def _parts_de_zone() -> dict:
	"""Part de chaque zone dans le d100 (largeur de sa tranche / 100). Sert à l'ESPÉRANCE
	des PA, celle que consomment les estimations du simulateur et des potentiels."""
	table = _table_localisation()
	if not table:
		return {}
	parts, precedent = {}, 0
	for borne, zone in table:
		parts[zone] = max(0, borne - precedent) / 100.0
		precedent = borne
	return parts


def localiser_coup(attaquant: dict, defenseur: dict) -> tuple:
	"""`(zone, « à la tête »…)` d'un coup qui touche. Grand monstre à PARTIES DU CORPS
	(utils/parties_corps.py) : la partie la plus proche de l'attaquant, sans d100 ; sinon le
	d100 de `tirer_localisation`. Chokepoint de TOUS les sites qui portent un coup."""
	zone = parties_corps.partie_visee(defenseur, attaquant)
	if zone is not None:
		return zone, f" {parties_corps.LIBELLES[zone]}"
	zone = tirer_localisation()
	return zone, (f" {ZONE_LIBELLE[zone]}" if zone in ZONE_LIBELLE else "")


def _ailes_touchees(combat_doc: dict, monstre: dict, zone: str | None, avant_pv: int) -> None:
	"""Coup porté AUX AILES : cumule les PV réellement retirés ; au seuil, le monstre perd le
	vol d'espèce (ligne de journal) et chute s'il surplombait une falaise (`_atterrir`)."""
	if zone != parties_corps.AILES:
		return
	if not parties_corps.blesser_ailes(monstre, avant_pv - int(monstre.get("currentPV", 0))):
		return
	if monstre.get("vivant", True) and monstre.get("currentPV", 0) > 0:
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc.get("tour"), "acteur": monstre["nom"], "kind": "sys",
			"texte": f"Les ailes de {monstre['nom']} sont brisées : il ne peut plus voler !",
		}, monstre))
		_atterrir(combat_doc, monstre)


def pa_de_zone(defenseur: dict, zone: str | None = None):
	"""Points d'armure à opposer à un coup, selon l'endroit frappé.

	⚠️ La part GLOBALE (armure naturelle + bouclier, cou, ceinture) est DÉRIVÉE de
	`pa − Σ pa_zones`, jamais stockée à côté. Deux champs indépendants divergeraient dès
	que `pa` est surchargé — ce que font les stats forcées du simulateur et nombre de
	tests, qui posent un `pa` à la main sur un snapshot. Ici, forcer `pa` déplace le
	global et la ventilation reste vraie.

	Trois régimes :
	  • `pa_zones` absent ou vide (monstre, combat déjà en base, étalon des potentiels)
		⇒ tout est global : le `pa` agrégé s'applique, exactement comme avant la
		feature — aucune migration, et l'armure NATURELLE d'un monstre est bien
		uniforme ;
	  • `zone is None` ⇒ ESPÉRANCE : global + Σ (part de la tranche × PA de la zone).
		C'est ce qu'il faut aux estimations, qui doivent rester déterministes ;
	  • sinon ⇒ global + PA de la pièce couvrant cette zone (0 si elle est nue).
	"""
	total = int(defenseur.get("pa", 0) or 0)
	if zone in parties_corps.MULT_PA:
		# PARTIE DU CORPS d'un grand monstre (utils/parties_corps.py) : ses PA modulés.
		return int(round(total * parties_corps.MULT_PA[zone]))
	zones = {z: int(v or 0) for z, v in (defenseur.get("pa_zones") or {}).items()}
	global_ = total - sum(zones.values())
	if not zones:
		return total
	if zone is None:
		return global_ + sum(part * zones.get(z, 0) for z, part in _parts_de_zone().items())
	return global_ + zones.get(zone, 0)


def calculer_degats(attaquant: dict, defenseur: dict, notation: str,
					mult_degats: int = 1, jet: str = "cc", des_fn=None,
					zone: str | None = None, perce_armure: int = 0):
	"""SOURCE UNIQUE des dégâts d'un coup qui TOUCHE — le seul endroit à modifier pour
	changer la façon dont une frappe blesse.

	Traversée par les cinq sites qui portent un coup (attaque de monstre, arme du joueur,
	sort, compétence, duel du simulateur) ET par les deux qui l'ESTIMENT (choix d'option
	du simulateur, offense des potentiels). Une formule recopiée ailleurs ferait diverger
	le jeu de son propre banc d'essai — c'est exactement ce que ce chokepoint supprime.

	Règle actuelle : dés × multiplicateur de critique, PUIS soustraction des PA, plancher
	à 1. Le critique double le COUP, pas la pénétration d'armure ; la magie ignore les PA
	(la défense magique a déjà joué dans le seuil de toucher).

	`des_fn` évalue la notation : `roll_dice` pour jouer un coup (défaut, rend un `int`),
	`simulateur.moyenne_de_des` pour l'espérer (rend un `float`). Même injection que les
	`get_doc_fn`/`rand_fn` du projet — c'est ce qui garde scores et coups sur UNE formule.
	⚠️ Le défaut est résolu DANS LE CORPS et non en valeur par défaut du paramètre : une
	valeur par défaut est évaluée à la DÉFINITION du module, donc elle figerait la
	référence et les nombreux tests qui monkeypatchent `roll_dice` ne l'atteindraient
	plus — ils verraient les vrais dés tomber sans rien pouvoir y faire.

	⚠️ CINQ POINTS À CONNAÎTRE AVANT DE TOUCHER À LA FORMULE :

	1. `attaquant` est passé bien qu'inutilisé par la règle d'aujourd'hui. C'est
	   délibéré : ajouter demain la Force au coup ne changera ni cette signature ni les
	   sept sites d'appel. Ne pas le retirer comme paramètre mort.
	2. Les caractéristiques BRUTES ne sont pas au premier niveau d'un snapshot : ni `F`
	   ni `R` n'y existent. Elles vivent dans `attaquant["caracts_base"]["F"]` et
	   `defenseur["caracts_base"]["R"]` (avec `.get`, un snapshot d'avant la feature des
	   effets à durée n'en porte pas).
	3. L'arithmétique se fait sur le RÉSULTAT du tirage, jamais dans la notation :
	   `des_fn` attend une chaîne (`"1D6+2"`), pas un nombre.
	4. F et R sont DÉJÀ comptées une fois — la Force dans la taille du dé
	   (`_caract_to_dice_`) plus `F // FACTEUR_DEGATS_ARMURE` de bonus plat, la Résistance dans les PA
	   (`R // FACTEUR_DEGATS_ARMURE`). Les rajouter brutes les compterait deux fois, et à
	   l'échelle ×10 des caracts ce serait un terme de ±50 sur un dé qui rend 5 : le dé ne
	   pèserait plus rien. Passer par les world-vars ou par `jet` (ne pas donner la Force
	   à un sort) plutôt que par une addition brute.
	5. Les PA opposés dépendent de la ZONE frappée : passer par `pa_de_zone`, jamais
	   par `defenseur["pa"]`, qui reste le total toutes pièces confondues.
	"""
	bruts = (des_fn or roll_dice)(notation) * mult_degats
	if des_fn is None:
		bruts = int(bruts)   # ×2,5 d'une arme à critique puissant : un coup joué reste entier
	# `zone` = l'endroit frappé (cf. `tirer_localisation`). Absente ⇒ espérance des PA,
	# ce qu'attendent les estimations ; la magie, elle, n'oppose aucune armure.
	pa = 0 if jet == "magique" else pa_de_zone(defenseur, zone)
	if perce_armure:
		# PERCE-ARMURE de l'arme : retranché aux PA, jamais au-dessous de 0.
		pa = max(min(pa, 0), pa - perce_armure)
	return max(1, bruts - pa)


def roll_monster_stats(espece: dict, profil: dict) -> BaseStats:
	base = espece.get("base_attributes", {})
	mods = profil.get("attributs_modifier", {})

	def roll(key):
		bmin = base.get(key, {}).get("min", 1)
		bmax = base.get(key, {}).get("max", 5)
		mod = mods.get(key, {})
		delta = random.randint(mod.get("min", 0), mod.get("max", 0)) if mod else 0
		return max(bmin, min(bmax, bmin + delta))

	return BaseStats(
		v=roll("V"), f=roll("F"), r=roll("R"), ag=roll("Ag"),
		vol=roll("Vol"), int_=roll("Int"), cha=roll("Cha"), ch=roll("Ch"),
	)


def _espece_midpoint(espece: dict) -> BaseStats:
	base = espece.get("base_attributes", {})
	def mid(key):
		bmin = base.get(key, {}).get("min", 1)
		bmax = base.get(key, {}).get("max", 5)
		return (bmin + bmax) // 2
	return BaseStats(
		v=mid("V"), f=mid("F"), r=mid("R"), ag=mid("Ag"),
		vol=mid("Vol"), int_=mid("Int"), cha=mid("Cha"), ch=mid("Ch"),
	)


# % des dégâts infligés rendus en PV · PA ignorés (bloc `effets` d'une arme).
EFFETS_DU_COUP = ("vol_vie", "perce_armure")
# CRITIQUE D'ARME (Auteur, 25/12/2026), champs de l'item, propres à l'arme qui frappe :
# `bonus_crit` = points ajoutés à la fenêtre de réussite critique (d100) ;
# `bonus_crit_degats` = % ajoutés au multiplicateur d'une VRAIE réussite critique (50 ⇒ ×2,5).
CLES_CRITIQUE = ("bonus_crit", "bonus_crit_degats")
# Tout ce qui, sur un profil, n'appartient qu'à UNE arme (deux armes : jamais à l'autre).
CLES_DU_COUP = EFFETS_DU_COUP + CLES_CRITIQUE


def _poser_effets_arme(profil: dict, item: dict) -> None:
	"""Pose sur un profil (ou un coup) la part DURATIVE du bloc `effets` de l'arme.
	La part durative SEULE : les dégâts d'une arme passent par ses `bonus_degats*`, pas
	par ce bloc. Rien à empiler ⇒ pas de clé, donc pas de test à l'impact."""
	effets, cible = effets_d_arme(item)
	# Effets du COUP sans durée : posés à part, clé absente sans l'effet.
	for cle in EFFETS_DU_COUP:
		if effets.get(cle):
			profil[cle] = effets[cle]
	for cle in CLES_CRITIQUE:
		if _eff_int(item.get(cle)) > 0:
			profil[cle] = _eff_int(item[cle])
	if part_durative(effets):
		profil["effets"] = effets
		profil["effets_cible"] = cible
		# Identité de non-cumul ancrée sur l'ID de l'arme, pas sur son nom : deux docs
		# peuvent partager un `nom`, jamais un `_id` (cf. cle_source).
		profil["effets_source_id"] = item.get("_id", "")


def _weapon_attacks(character: dict, base: BaseStats) -> list:
	"""Profils d'attaque disponibles selon les armes équipées.

	Une entrée par mode (cac/jet/tir) : la meilleure portée si plusieurs armes du même
	mode. Le mode vient d'un tag de l'item (`tir`/`jet`, défaut `cac`) ; les armes d'hast
	sont du `cac` à `portee >= 2` (pas de mode dédié). Une attaque de mêlée (poings,
	portée 1) est TOUJOURS disponible. Chaque profil porte les clés à lire dans le
	snapshot joueur : `toucher` (cc|cc_equilibree|cc_lourde|cd) et `degats`
	(degats_cc|degats_cd).

	- cac : toucher selon la TYPOLOGIE de l'arme (tag `lourde`/`legere`, sinon équilibrée ;
	  `cc` = légère), dégâts degats_cc (basé F), portée = item.portee (>=1).
	- jet : toucher cd comme le tir (Auteur, 25/12/2026), dégâts degats_cc (basé F), portée =
	  item.portee + F//JET_PORTEE_F_DIV.
	- tir : toucher cd, dégâts degats_cd (basé Ag), portée = item.portee.
	- deux armes de mêlée en main : le profil `cac` porte `coups` (une entrée par arme, main
	  droite d'abord), résolus en deux jets par `coups_du_profil`.

	Un profil emporte aussi la part DURATIVE du bloc `effets` de l'arme qui l'a gagné
	(`effets`/`effets_cible`), appliquée à l'impact par `_appliquer_effet_arme`. C'est le
	seul moment où les docs d'items sont relus : `attaque_profils` reste ensuite FIGÉ dans
	le snapshot (cf. `_refresh_snapshot_stats`), donc l'effet d'une arme est arrêté à
	l'entrée en combat comme sa portée et ses dégâts. Un profil sans `effets` (arme
	ordinaire, ou combat déjà en base) ne déclenche rien : aucune migration.
	"""
	jet_div = max(1, character_stats.JET_PORTEE_F_DIV)
	best: dict = {}
	# Armes de MÊLÉE en main, pour le combat à deux armes : (slot, item, portée).
	armes_cac: list = []

	def consider(mode, portee, ranged, toucher, degats, item, typologie=None):
		cur = best.get(mode)
		if cur is not None and portee <= cur["portee"]:
			return
		profil = {"mode": mode, "portee": max(1, int(portee)), "ranged": ranged,
				  "toucher": toucher, "degats": degats, "label": item.get("nom", "Arme"),
				  # Animation d'impact de CETTE arme (vide = repli sur le défaut du mode).
				  # Posée ici parce que c'est le SEUL moment où les docs d'items sont relus :
				  # aucune lecture DB ne doit avoir lieu pendant la résolution d'un coup.
				  "animation": str(item.get("animation") or ""),
				  # L'id de l'arme n'était posé (`effets_source_id`) que si elle portait un
				  # effet duratif : une arme ordinaire était anonyme dans le snapshot.
				  "item_id": str(item.get("_id") or "")}
		if typologie:
			profil["typologie"] = typologie
		_poser_effets_arme(profil, item)
		best[mode] = profil

	for slot, ref in (character.get("slots") or {}).items():
		item_id = item_ref_id(ref)
		if not item_id:
			continue
		item = get_doc(item_id)
		if not item or item.get("categorie") != "arme":
			continue
		# Nom propre de l'exemplaire (`characters.renommer_ref`) → libellé du profil. COPIE :
		# le doc sort du cache de requête. Le non-cumul reste ancré sur l'`_id`, jamais le nom.
		if isinstance(ref, dict) and ref.get("nom_perso"):
			item = dict(item, nom=ref["nom_perso"])
		tags = set(item.get("tags", []))
		base_portee = int(item.get("portee", 1) or 1)
		# TYPOLOGIE (lourde / équilibrée / légère) : décide de la clé de précision du profil
		# pour la mêlée ; tir ET jet lisent `cd`.
		typo = character_stats.typologie_arme(item)
		cle = character_stats.CLE_PRECISION_TYPOLOGIE[typo]
		if "tir" in tags:
			consider("tir", base_portee, True, "cd", "degats_cd", item)
		elif "jet" in tags:
			consider("jet", base_portee + base.f // jet_div, True, "cd", "degats_cc", item)
		else:  # cac par défaut (inclut les armes d'hast, portee >= 2)
			consider("cac", base_portee, False, cle, "degats_cc", item, typo)
			if slot in ("main_droite", "main_gauche"):
				armes_cac.append((slot, item, base_portee))

	# COMBAT À DEUX ARMES : une arme de mêlée dans CHAQUE main ⇒ UN COUP PAR ARME, chacun
	# sous sa propre typologie et son propre `bonus_cc`, avec les mêmes règles de dégâts
	# (cf. `coups_du_profil`). La main droite frappe la première. Une arme à deux mains
	# n'occupe qu'un slot (`liberer_pour_deux_mains`) : elle reste seule, comme le bouclier.
	if len(armes_cac) >= 2 and "cac" in best:
		armes_cac.sort(key=lambda a: 0 if a[0] == "main_droite" else 1)
		coups = []
		for slot, item, portee in armes_cac:
			typo = character_stats.typologie_arme(item)
			coup = {"slot": slot, "item_id": str(item.get("_id") or ""),
					"label": item.get("nom", "Arme"), "typologie": typo,
					"toucher": character_stats.CLE_PRECISION_TYPOLOGIE[typo],
					"portee": max(1, int(portee)),
					"bonus_cc": int(item.get("bonus_cc", 0) or 0),
					"des": character_stats.normalize_dice(item.get("bonus_degats_dice")),
					"plat": int(item.get("bonus_degats", 0) or 0),
					"animation": str(item.get("animation") or "")}
			_poser_effets_arme(coup, item)
			coups.append(coup)
		best["cac"]["coups"] = coups
		best["cac"]["label"] = " + ".join(c["label"] for c in coups)

	best.setdefault("cac", {"mode": "cac", "portee": 1, "ranged": False,
							"toucher": "cc", "degats": "degats_cc", "label": "Mains nues",
							"typologie": "legere"})
	return [best[m] for m in ("cac", "jet", "tir") if m in best]


def _profil_attaque(joueur: dict, mode: str | None = None) -> dict:
	"""Profil d'attaque du snapshot pour un MODE — sélecteur unique, pendant serveur du
	`attackProfile(mode)` du client. Deux replis, dans cet ordre : le mode demandé, puis la
	mêlée, puis les mains nues — `_weapon_attacks` posant toujours un `cac`, le dernier ne
	sert qu'aux snapshots d'avant `attaque_profils` (combat déjà en base : aucune migration).
	"""
	attaques = joueur.get("attaque_profils") or []
	profil = next((a for a in attaques if a.get("mode") == mode), None) if mode else None
	if profil is None:
		profil = next((a for a in attaques if a.get("mode") == "cac"), None)
	if profil is None:
		profil = {"mode": "cac", "portee": joueur.get("portee", 1), "ranged": False,
				  "toucher": "cc", "degats": "degats_cc"}
	return profil


def skill_du_profil(acteur: dict, profil: dict) -> int:
	"""Précision d'un acteur pour un profil d'attaque — SOURCE UNIQUE des sites qui
	résolvent (ou estiment) un coup d'arme. `toucher` nomme la clé du snapshot : `cd` au tir et au jet,
	sinon la clé de la typologie (`cc`, `cc_equilibree`, `cc_lourde`). Clé absente (combat
	déjà en base, snapshot d'avant la typologie) ⇒ `cc` : aucune migration."""
	cle = (profil or {}).get("toucher", "cc")
	if cle == "cd":
		return int(acteur.get("cd", 0) or 0)
	val = acteur.get(cle)
	return int((acteur.get("cc", 0) if val is None else val) or 0)


def notation_du_profil(acteur: dict, profil: dict) -> str:
	"""Notation de dégâts d'un profil d'attaque (repli `degats_cc`, puis 1D4)."""
	return (acteur.get((profil or {}).get("degats", "degats_cc"))
			or acteur.get("degats_cc", "1D4"))


def coups_du_profil(acteur: dict, profil: dict) -> list:
	"""Les COUPS d'une attaque : `[(sous_profil, skill, notation)]` — SOURCE UNIQUE du
	combat à deux armes, pour le jeu, le simulateur et les potentiels.

	Un profil sans `coups` (une seule arme, mains nues, jet, tir, combat déjà en base) donne
	UN coup, exactement celui d'avant. Avec `coups` (une arme de mêlée dans chaque main),
	chaque arme frappe :
	- précision = celle de SA typologie, moins le `bonus_cc` de l'autre arme (le snapshot les
	  additionne tous : il reste la formule, les objets qui ne sont pas des armes et le sien) ;
	- dégâts = `degats_cc` moins les dés et le plat de l'autre arme (`retirer_des_arme`) :
	  il reste le dé et le bonus de F, les objets qui ne sont pas des armes et les siens.
	La PREMIÈRE arme (main droite) s'arrête là. Les SUIVANTES :
	- perdent la part de la Force (`character_stats.part_de_force_cc` : dé et bonus de F) —
	  la Force ne frappe qu'une fois par attaque ; snapshot sans `caracts_base` (combat déjà
	  en base) ⇒ part gardée, comportement d'avant ;
	- prennent `DEUX_ARMES_MALUS_SECOND` en précision.
	La passive `ambidextre` (snapshot) lève le malus de précision ET rend TOUTE la part de F
	(dé et bonus) à la seconde arme.
	Tout reste recalculé depuis le snapshot : un buff de F ou d'Ag pèse sur chaque coup."""
	coups = (profil or {}).get("coups") or []
	if len(coups) < 2:
		return [(profil, skill_du_profil(acteur, profil), notation_du_profil(acteur, profil))]
	base_notation = acteur.get("degats_cc") or "1D4"
	force = caracts_effectives(acteur).get("F")
	des_force, plat_force = (character_stats.part_de_force_cc(force) if force is not None
							 else ("", 0))
	ambidextre = _eff_int(acteur.get("ambidextre")) > 0
	malus = 0 if ambidextre else int(character_stats.DEUX_ARMES_MALUS_SECOND or 0)
	resultat = []
	for i, coup in enumerate(coups):
		autres = [c for j, c in enumerate(coups) if j != i]
		sous = {k: v for k, v in profil.items()
				if k not in ("coups", "effets", "effets_cible", "effets_source_id", *CLES_DU_COUP)}
		for k in ("label", "animation", "item_id", "toucher", "portee", "typologie",
				  "effets", "effets_cible", "effets_source_id", *CLES_DU_COUP):
			if k in coup:
				sous[k] = coup[k]
		skill = skill_du_profil(acteur, sous) - sum(int(c.get("bonus_cc", 0) or 0) for c in autres)
		des_autres = [c.get("des", "") for c in autres if c.get("des")]
		plat_autres = sum(int(c.get("plat", 0) or 0) for c in autres)
		if i and not ambidextre:
			skill -= malus
			if des_force:
				des_autres.append(des_force)
			plat_autres += plat_force
		notation = character_stats.retirer_des_arme(base_notation, "+".join(des_autres),
													plat_autres)
		resultat.append((sous, skill, notation))
	return resultat


def coups_par_arme(character: dict, base: BaseStats, derived: dict) -> list | None:
	"""Coups AFFICHÉS d'un combattant à deux armes, main droite d'abord : `[(précision,
	notation)]` par `coups_du_profil` — l'affichage ne peut pas diverger du jet (malus de
	seconde arme, part de F, ambidextrie compris). None avec une seule arme : les dérivées
	disent déjà le vrai. `base` = caracts BUFFÉES, `derived` = les dérivées qui en sortent.
	Chaque coup rend aussi `{label, des, plat, force, typologie, bonus_cc, bonus_cc_autres}` —
	l'arme, ses propres dés et bonus, si la part de F lui revient, sa typologie, son bonus de
	précision et celui des autres armes — pour l'infobulle de la fiche (`fiche.derivees_detail`)."""
	cac = next((a for a in _weapon_attacks(character, base) if a.get("mode") == "cac"), None)
	if not cac or len(cac.get("coups") or []) < 2:
		return None
	acteur = {k: derived[k] for k in character_stats.CLE_PRECISION_TYPOLOGIE.values() if k in derived}
	acteur["degats_cc"] = derived.get("degats_cc") or "1D4"
	acteur["caracts_base"] = {"F": base.f}
	acteur["ambidextre"] = _eff_int((character.get("competences_bonus") or {}).get("ambidextre"))
	# Même règle que `coups_du_profil` : la part de F ne revient qu'à la 1ʳᵉ arme, sauf ambidextrie.
	return [(skill, notation, {"label": sous.get("label", "Arme"), "des": coup.get("des", ""),
							   "plat": int(coup.get("plat", 0) or 0),
							   "force": i == 0 or acteur["ambidextre"] > 0,
							   "typologie": coup.get("typologie", "legere"),
							   "bonus_cc": int(coup.get("bonus_cc", 0) or 0),
							   "bonus_cc_autres": sum(int(c.get("bonus_cc", 0) or 0)
													  for j, c in enumerate(cac["coups"]) if j != i)})
			for i, ((sous, skill, notation), coup)
			in enumerate(zip(coups_du_profil(acteur, cac), cac["coups"]))]


def _profil_arme_monstre(monstre: dict) -> dict:
	"""Profil d'attaque PRINCIPAL d'un monstre : le meilleur mode À DISTANCE (tir puis
	jet) s'il en a un, sinon le corps à corps — c'est lui qui pilote à la fois le
	kiting (`_deplacement_ia`) et le coup porté. Repli mains nues par défaut : monstre
	sans `attaque_profils` (non-humanoïde, ou combat déjà en base — aucune migration)."""
	attaques = monstre.get("attaque_profils") or []
	for mode in ("tir", "jet", "cac"):
		profil = next((a for a in attaques if a.get("mode") == mode), None)
		if profil:
			return profil
	profil = {"mode": "cac", "portee": monstre.get("portee", 1), "ranged": False,
			  "toucher": "cc", "degats": "degats_cc"}
	# VENIN de l'attaque naturelle (passive innée `cible: ennemi`, cf. utils/capacites_monstre) :
	# posé sur le profil comme l'effet d'une arme, donc par `_appliquer_effet_arme` à l'impact.
	impact = monstre.get("effets_impact")
	if impact and impact.get("effets"):
		profil.update({"effets": impact["effets"], "effets_cible": "ennemi",
					   "effets_source_id": impact.get("source_id", ""),
					   "label": impact.get("nom") or "Attaque"})
	return profil


def _est_soigneur(character: dict) -> bool:
	"""Le personnage connaît-il un sort ou une compétence qui rend des PV (`soin` ou `pv` > 0) ?
	Lu par l'IA « maillon faible » (`ia_monstre.priorite_maillon`)."""
	from utils import competences as competences_util, sorts as sorts_util
	docs = (sorts_util.sorts_connus_docs(character, get_doc)
			+ competences_util.competences_connues_docs(character, get_doc))
	for d in docs:
		eff = d.get("effets") or {}
		if str(eff.get("soin") or "").strip() or _eff_int(eff.get("pv")) > 0:
			return True
	return False


def build_joueur_snapshot(character: dict, joueur_index: int = 0) -> dict:
	# Buffs de consommables inclus : un combat démarré pendant un buff en profite
	# intégralement (pv_max, cc, dégâts, initiative, actions, déplacement) — mais PAS
	# charge_max, brute comme en exploration (charge_max_of). Ces effets sont désormais VIVANTS
	# dans le snapshot : décrémentés au tour de leur porteur (_tick_effets_combat) puis
	# reversés sur le personnage (_finalize_membre). Une potion bue juste avant d'entrer
	# ne dure donc plus tout le combat.
	# Bonus recalculé depuis les items équipés (slots = IDs) plutôt que depuis le champ
	# stocké equipment_bonus, périmé si un item a été modifié en base sans ré-équiper. Posé
	# AVANT caracts_avec_buffs, qui y lit les buffs de caract portés par les objets.
	equipment = sync_equipment_bonus(character)
	# ⚠️ Sans l'origine « aura » : l'aura de GROUPE d'exploration (`auras_recues`) n'entre pas
	# en combat, où une aura devient positionnelle (`_recalculer_auras`).
	stats = caracts_avec_buffs(character, origines=_ORIGINES_SNAPSHOT)
	# Base PERMANENTE (équipement + passives, SANS les effets temporaires) : c'est depuis
	# elle que _refresh_snapshot_stats recompose les dérivées à chaque changement d'effet.
	# `stats` ci-dessus = caracts_base + Σ buffs des effets entrants → le snapshot construit
	# ici et un refresh immédiat donnent exactement les mêmes valeurs.
	caracts_base = caracts_avec_buffs(character, origines=("equipement", "competence"))
	_regen_permanente = regen_bonus(character, origines=("equipement", "competence"))
	base = BaseStats(
		v=stats.get("V", 0), f=stats.get("F", 0), r=stats.get("R", 0),
		ag=stats.get("Ag", 0), vol=stats.get("Vol", 0), int_=stats.get("Int", 0),
		cha=stats.get("Cha", 0), ch=stats.get("Ch", 0),
	)
	voc_niveau = character.get("vocations_niveaux", {}).get(character.get("voc", ""), 0)
	derived = compute_derived_stats(base, niveau=voc_niveau, equipment=equipment)

	# Charge portée à l'entrée en combat → malus de déplacement si > charge_max/2.
	# ⚠️ `charge_max_of` (Force BRUTE, CLAUDE.md §3), jamais `derived.charge_max` qui lit la
	# Force buffée (équipement, potions) : la répartition du butin (/collect) borne sur
	# cette valeur, et l'inventaire d'exploration sur `charge_max_of` — un bijou de F
	# promettait sinon des kilos que l'inventaire déclarait ensuite en surcharge.
	charge = round(carried_weight(character), 2)
	charge_max = charge_max_of(character)
	deplacement = _charge_penalized_deplacement(derived.deplacement, charge, charge_max)
	# Charge MAGIQUE (poids × coefficient `charge_magique` des items) et aide à la
	# canalisation : figées sur le snapshot parce que la résolution d'un coup n'a PAS le
	# droit de lire la base. Recalculées aux mêmes deux sites que `charge` (ramassage,
	# consommation), donc jamais périmées — cf. `_recompute_charge_magique`.
	charge_mag = round(charge_magie.charge_magique_portee(character, resolve_item_ref), 2)
	canalisation = canalisation_bonus(character, origines=_ORIGINES_SNAPSHOT)

	# Profils d'attaque selon les armes équipées (mêlée/jet/tir) + portée de mêlée (legacy).
	attaques = _weapon_attacks(character, base)
	portee_cac = next((a["portee"] for a in attaques if a["mode"] == "cac"), 1)

	return {
		"id": f"joueur_{joueur_index}",
		"character_id": character["_id"],
		"nom": character.get("nom", "Aventurier"),
		"voc": character.get("voc", ""),
		"race": character.get("race", ""),
		"image": character.get("image", ""),
		"currentPV": character.get("currentPV", derived.pv_max),
		"pv_max": derived.pv_max,
		"currentPM": character.get("currentPM", derived.pm_max),
		"pm_max": derived.pm_max,
		"actions_restantes": _compute_actions_max(base.ag, base.v),
		"actions_max": _compute_actions_max(base.ag, base.v),
		"cc": derived.cc,
		"cc_lourde": derived.cc_lourde,
		"cc_equilibree": derived.cc_equilibree,
		"cd": derived.cd,
		"ag": base.ag,
		# Ch : écart de Chance attaquant/cible = glissement des fenêtres de critique
		# (_seuils_critiques). Valeur AVEC buffs, comme le reste du snapshot.
		"ch": base.ch,
		"pa": derived.pa,
		# Localisation des touches : ce que chaque pièce couvre. `pa` reste le TOTAL —
		# ce qui protège partout s'en déduit (cf. `pa_de_zone`), pour qu'un `pa`
		# surchargé (stats forcées du simulateur) reste cohérent.
		"pa_zones": dict(derived.pa_zones),
		"pm_def": derived.pm_def,
		"toucher_magique": derived.toucher_magique,
		"degats_cc": derived.degats_cc,
		"degats_cd": derived.degats_cd,
		"initiative": derived.initiative,
		"deplacement": deplacement,            # après malus de charge
		"deplacement_base": derived.deplacement,  # sans malus (pour recalcul au ramassage)
		"charge": charge,
		"charge_max": charge_max,
		"charge_magique": charge_mag,
		"canalisation": canalisation,
		"portee": portee_cac,
		"attaque_profils": attaques,   # profils d'attaque (cac/jet/tir) ; ≠ "attaques" (compteur)
		# Armes et bouclier en main (cf. utils/exigence_arme), FIGÉS à l'entrée comme les
		# profils : garde de l'exigence d'arme des compétences et profil emprunté. Clé absente
		# (combat déjà en base) ⇒ aucune vérification.
		"armes_portees": exigence_arme.armes_portees(character, get_doc),
		"pos": {"x": 0, "y": 0},
		"facing": 0,
		"cells_moved": 0,
		"attaques": 0,
		"ramasses": 0,
		"consommes": 0,
		"sorts": 0,
		"competences": 0,
		# Actions perdues sur échec critique : `penalites` compte dans le budget du tour
		# courant, `dette_actions` reporte au suivant ce qui n'a pas pu être payé.
		"penalites": 0,
		"dette_actions": 0,
		# Esquive = malus au seuil de toucher PHYSIQUE des attaques subies (cc/cd,
		# jamais la magie). Somme des passives (competences_bonus) + effets actifs.
		"esquive": esquive_bonus(character, origines=_ORIGINES_SNAPSHOT),
		# Part PERMANENTE seule : _refresh_snapshot_stats y rajoute celle des effets
		# vivants, qui varie au fil du combat.
		"esquive_base": esquive_bonus(character, origines=("equipement", "competence")),
		# Régén PERMANENTE (objet porté + passives), appliquée à chaque tour du porteur par
		# _tick_effets_combat. Part permanente SEULE, comme `esquive_base` : celle des effets
		# à durée vit dans `effets_actifs` et varie au fil du combat.
		# ⚠️ Elle N'INCLUT PAS la régén naturelle (ceil(R/20) PV, ceil(Vol/20) PM) du tour de
		# monde : on ne se soigne pas de soi-même sous le feu, seul un objet ou une passive
		# le fait. Ne pas la rajouter ici en croyant aligner les deux tours.
		"regen_pv_base": _regen_permanente[0],
		"regen_pm_base": _regen_permanente[1],
		# ── De quoi RECALCULER les dérivées quand un effet est posé ou expire ──
		"caracts_base": caracts_base,
		"equipment_bonus": equipment.model_dump() if hasattr(equipment, "model_dump") else dict(equipment or {}),
		"voc_niveau": voc_niveau,
		# Effets à durée VIVANTS : copies (jamais les entrées du doc perso, qui seraient
		# alors mutées par le combat avant même sa conclusion).
		"effets_actifs": [dict(eff) for eff in (character.get("effets_actifs") or [])],
		# Furtivité : tant que furtif, un monstre non-détecté ne vient pas au joueur.
		# Posée à l'entrée en combat (passives conditionnées au terrain) ou par une
		# active/un sort ; brisée par toute action offensive du joueur.
		"furtif": False,
		"furtivite_bonus": 0,
		"butin_ramasse": [],   # références {item, poids} des carcasses ramassées en combat
		# AURAS que CE combattant émet (passives à zone, dénormalisées par
		# competences.recompute_competences_bonus) : appliquées selon les positions par
		# `_recalculer_auras`. Absent (combat d'avant) ⇒ aucune aura.
		"auras": [dict(a) for a in ((character.get("competences_bonus") or {}).get("auras") or [])],
		# PIÈGES (utils/pieges.py) : Int = l'œil de la détection ; bonus des passives
		# dénormalisés par competences.recompute_competences_bonus (> 0 = droit d'agir).
		# Absents (agrégat d'avant) ⇒ 0.
		"int": base.int_,
		# SOIGNEUR (maillon faible, Auteur, 09/12) : connaît une capacité qui rend des PV. Clé
		# ABSENTE sinon — un vieux snapshot sans elle n'est simplement pas visé comme tel.
		**({"soigneur": True} if _est_soigneur(character) else {}),
		"detection_pieges": _eff_int((character.get("competences_bonus") or {}).get("detection_pieges")),
		"desamorcage": _eff_int((character.get("competences_bonus") or {}).get("desamorcage")),
		# AMBIDEXTRE (passive) : pas de malus de précision à la seconde arme
		# (`coups_du_profil`). Absent (agrégat d'avant, monstre) ⇒ malus.
		"ambidextre": _eff_int((character.get("competences_bonus") or {}).get("ambidextre")),
		# RIPOSTE (passive, exigence d'arme déjà tranchée par l'agrégat) : contre-attaque
		# après un coup de mêlée raté (`_riposter`). Absent (agrégat d'avant) ⇒ jamais.
		"riposte": _eff_int((character.get("competences_bonus") or {}).get("riposte")),
		# LAME VENIMEUSE, VENGEANCE, FUREUR (passives) : clés absentes sans la compétence.
		**{cle: (character.get("competences_bonus") or {})[cle]
		   for cle in ("venin_arme", "vengeance", "fureur",
					   "epines", "morsure", "renaissance", "dette_sang", "veilleur")
		   if (character.get("competences_bonus") or {}).get(cle)},
		# Outils de crochetage du SAC (meilleur en tête) : ils n'augmentent le seuil que de qui
		# sait déjà désamorcer — sans la compétence, inutile de relire l'inventaire.
		"outils_desamorcage": (pieges_util.outils_desamorcage(character.get("inventaire"), get_doc)
							   if _eff_int((character.get("competences_bonus") or {}).get("desamorcage")) > 0
							   else []),
		"xp_pieges": 0,
		# VOL MAGIQUE lancé en exploration et encore actif : dérivé de `effets_actifs`, comme
		# le fait `_refresh_snapshot_stats` (clé absente sinon).
		**({"vol_magique": True} if vol_util.vol_actif(character) else {}),
	}


def _pick_profil(profils: list, profil_weights: dict | None):
	"""Tire un profil parmi `profils` (déjà filtrés, p.ex. cap ville).

	Si `profil_weights` est fourni, tirage pondéré restreint aux profils présents
	dans `profils` (les ids inconnus / hors cap / poids ≤ 0 sont ignorés). Repli sur
	un tirage uniforme si aucun candidat pondéré ne subsiste.
	"""
	if not profils:
		return None
	# Candidats PARTAGÉS avec la lecture des traces (`zones.profils_candidats`).
	candidats, poids = profils_candidats(profils, profil_weights)
	if poids:
		return random.choices(candidats, weights=poids, k=1)[0]
	return random.choice(candidats)


def instantiate_monsters(
	especes: list, profils: list, nb: int, zone_tags: list,
	profil_weights: dict | None = None,
	espece_weights: dict | None = None,
) -> list:
	matching = [e for e in especes if set(e.get("tags", [])) & set(zone_tags)]
	pool = matching if matching else especes
	if not pool:
		return []

	# Focalisation : tirage d'espèce pondéré (défaut 1.0 par espèce — une cible absente
	# du pool est sans effet). Repli uniforme si les poids sont tous nuls.
	poids_especes = None
	if espece_weights:
		poids_especes = [max(0.0, espece_weights.get(e.get("_id"), 1.0)) for e in pool]
		if sum(poids_especes) <= 0:
			poids_especes = None

	# ⚠️ Le filtre `restriction_tags` est appliqué APRÈS le tirage de l'espèce, et pas une
	# fois pour toute la fournée : un pool peut mêler des espèces aux tags différents (le
	# donjon-mine oppose gobelins, rats, chauves-souris et araignées dans la même salle), et
	# un profil `distance` légitime sur le gobelin ne l'est pas sur le rat. Filtrer en amont
	# reviendrait à appliquer à tout le monde la contrainte de la plus pauvre en tags.
	# Mémoïsé par espèce : `nb` peut valoir une dizaine de monstres pour un pool de deux.
	compat: dict = {}
	monstres = []
	for i in range(nb):
		espece = (
			random.choices(pool, weights=poids_especes, k=1)[0]
			if poids_especes else random.choice(pool)
		)
		eid = espece.get("_id")
		if eid not in compat:
			compat[eid] = profils_compatibles(profils, espece)
		# Aucun compatible ⇒ `None`, donc le point médian de l'espèce (cf.
		# `build_monster_snapshot`) — exactement ce que produisait déjà un `profils` vide.
		# ⚠️ Ne JAMAIS replier ici sur la liste non filtrée : ce serait rouvrir le défaut.
		profil = _pick_profil(compat[eid], profil_weights)
		monstres.append(build_monster_snapshot(espece, profil, i))

	return monstres


def instantiate_rencontre(
	cible: dict, accompagnants: list, profils: list, nb_accompagnants: int,
	profil_weights: dict | None = None,
) -> list:
	"""Rencontre COMPOSÉE (apport situé, `apport.rencontre_situee_ici`) : exactement UN
	spécimen de `cible`, puis `nb_accompagnants` monstres tirés uniformément parmi les docs
	`accompagnants` — jamais une autre espèce. Grade par le même tirage que
	`instantiate_monsters` (profils compatibles, poids de la zone). Indices contigus : les ids
	des snapshots restent uniques."""
	if not cible:
		return []
	especes = [cible] + [random.choice(accompagnants) for _ in range(max(0, nb_accompagnants))
						 if accompagnants]
	compat: dict = {}
	monstres = []
	for i, espece in enumerate(especes):
		eid = espece.get("_id")
		if eid not in compat:
			compat[eid] = profils_compatibles(profils, espece)
		monstres.append(build_monster_snapshot(espece, _pick_profil(compat[eid], profil_weights), i))
	return monstres


def instantiate_groupes(
	especes: list, profils: list, budget: float, cout_fn,
	plafond: int | None = None, proba_second: float | None = None,
	profil_weights: dict | None = None, espece_weights: dict | None = None,
	rand=None, affinites: dict | None = None, compagnons: int = 0,
	bruit: float | None = None,
) -> list:
	"""Rencontre GROUPÉE PAR ESPÈCE (Auteur, 15/11) : une espèce principale tirée dans
	`especes` (pondérée par `espece_weights`, la focalisation), dont les spécimens dépensent
	`budget` — chacun coûte `cout_fn(espece, profil)`, son potentiel de menace au grade tiré.
	On ajoute tant que le spécimen suivant tient dans le reste : plus la bête est puissante,
	moins elle vient nombreuse. Avec `proba_second`, une SECONDE espèce du pool dépense le
	reste. Chaque groupe a au moins un spécimen ; le total ne dépasse jamais `plafond`.

	`plafond` / `proba_second` absents ⇒ world-vars `RENCONTRE_PLAFOND` /
	`RENCONTRE_SECOND_GROUPE_PROBA`. `rand` (défaut : module `random`) tire les espèces et le
	second groupe — injecté par les tests ; le grade passe par `_pick_profil`, comme ailleurs.
	Coût illisible (None) ou nul ⇒ le spécimen prend tout le reste du budget : une bête qu'on
	ne sait pas mesurer ne doit pas venir en nuée.

	`affinites` = doc `rules:affinites_especes` : formes, hiérarchie, rôles et second groupe
	ASSOCIÉ (`_instantiate_groupes_composes`, règles dans `utils/composition_rencontre`).
	Absent ⇒ le comportement d'avant, à la lettre — et le champ `effectif` des espèces (la
	fourchette) n'est lu qu'AVEC ce doc. `compagnons` = taille du groupe du joueur : `budget`
	l'inclut déjà (× (1 + `RENCONTRE_BUDGET_COMPAGNON` × n)) ; la fourchette l'en retire.

	`bruit` = points de bruit du groupe (`utils/bruit.py`, Auteur 17/11) : avec la fourchette,
	l'effectif est tiré à la POSITION que donne le bruit (seul ⇒ bas, convoi ⇒ haut, jamais
	au-delà) au lieu du milieu décalé par les compagnons, et la part de budget par spécimen se
	calcule sur le milieu de la fourchette (grades inchangés) ; la chance du second groupe est
	multipliée par `bruit.facteur_second`. None (ou mécanique inactive) ⇒ comportement d'avant.
	Auteur 21/11 : une NUÉE plafonne à `bruit.plafond_nuee` ; SILENCIEUX ⇒ plancher de fourchette
	abaissé à 1, meute à 1, aucun second groupe (`bruit.silencieux`)."""
	rand = rand or random
	plafond = max(1, int(plafond if plafond is not None else character_stats.RENCONTRE_PLAFOND))
	if proba_second is None:
		proba_second = character_stats.RENCONTRE_SECOND_GROUPE_PROBA
	if bruit is not None and not bruit_util.actif():
		bruit = None
	if bruit is not None:
		proba_second = min(1.0, float(proba_second) * bruit_util.facteur_second(bruit))
	pool = list(especes or [])
	if not pool:
		return []
	regles = composition.regles(affinites)
	if regles:
		return _instantiate_groupes_composes(
			pool, profils, budget, cout_fn, plafond, proba_second, profil_weights,
			espece_weights, rand, regles, compagnons, bruit)

	def tirer(candidats):
		if espece_weights:
			poids = [max(0.0, espece_weights.get(e.get("_id"), 1.0)) for e in candidats]
			if sum(poids) > 0:
				return rand.choices(candidats, weights=poids, k=1)[0]
		return rand.choice(candidats)

	monstres: list = []
	restant = max(0.0, float(budget or 0))

	def remplir(espece):
		nonlocal restant
		compat = profils_compatibles(profils, espece)
		premier = True
		while len(monstres) < plafond:
			profil = _pick_profil(compat, profil_weights)
			cout = cout_fn(espece, profil)
			cout = float(cout) if cout else 0.0
			if cout <= 0:
				cout = max(restant, 1.0)
			if not premier and cout > restant:
				return
			monstres.append(build_monster_snapshot(espece, profil, len(monstres)))
			restant = max(0.0, restant - cout)
			premier = False

	principale = tirer(pool)
	remplir(principale)
	autres = [e for e in pool if e.get("_id") != principale.get("_id")]
	if autres and len(monstres) < plafond and rand.random() < float(proba_second):
		remplir(tirer(autres))
	return monstres


def _instantiate_groupes_composes(
	pool: list, profils: list, budget: float, cout_fn, plafond: int, proba_base: float,
	profil_weights: dict | None, espece_weights: dict | None, rand, r: dict,
	compagnons: int = 0, bruit: float | None = None,
) -> list:
	"""Rencontre COMPOSÉE (Auteur, 15/11) — `instantiate_groupes` avec `rules:affinites_especes`.

	Groupe : un CHEF (grade tiré, relevé d'1 à `chef_crans_max` crans tant que le budget le
	paie — groupe PRINCIPAL seulement : un charognard ou une proie ne mène rien), puis une SUITE tirée sous son niveau ; un humanoïde répartit sa suite entre les rôles
	que ses profils compatibles offrent. SOLITAIRE : seul, le budget relève son grade cran par
	cran. MEUTE : le chef descend jusqu'à ce que `meute_min` spécimens tiennent, et la meute
	atteint toujours ce minimum. RÔDEUR : au plus `rodeur_max`. Second groupe (jamais derrière
	un solitaire, jamais un solitaire) : `composition.proba_second`, association tirée parmi
	celles qui ont un candidat, sinon espèce au hasard ; la proie d'une chasse fuit
	(`fuite_pct`), les charognards plafonnent à `charognards.max`.

	FOURCHETTE (Auteur, 16/11) : une espèce qui porte `effectif` [min, max] vient en un nombre
	TIRÉ dans sa fourchette (`composition.tirer_effectif`, penché vers le milieu), décalé d'un
	par paire de `compagnons` ; elle prime sur meute / rôdeur (pas sur solitaire). Le budget ne
	règle alors que les GRADES : une part par spécimen, SANS le bonus de compagnons (ils
	ajoutent des spécimens, pas des crans). Chef relevé tant que la suite au plus bas grade
	tient dans la part du groupe, suite tirée parmi les grades que sa part paie.

	EXCEPTIONS par tag (Auteur, 16/11) : NUÉE — sans fourchette, grades libres, un spécimen de
	plus tant que le budget le paie, jusqu'à `RENCONTRE_PLAFOND_NUEE` ; si le second groupe passe,
	il se sert d'abord sur la moitié du budget. CHEF (solitaire tagué) — suite GARANTIE tirée dans
	ses associations présentes au pool (aucune ⇒ seul), sur `RENCONTRE_CHEF_SUITE_PART` du budget
	réservée ; le chef relève son grade sur le reste."""
	monstres: list = []
	restant = max(0.0, float(budget or 0))
	decalage = max(0, int(compagnons or 0)) // 2
	facteur = 1 + character_stats.RENCONTRE_BUDGET_COMPAGNON * max(0, int(compagnons or 0))

	def tirer(candidats):
		if espece_weights:
			poids = [max(0.0, espece_weights.get(e.get("_id"), 1.0)) for e in candidats]
			if sum(poids) > 0:
				return rand.choices(candidats, weights=poids, k=1)[0]
		return rand.choice(candidats)

	def cout(espece, profil):
		c = cout_fn(espece, profil)
		c = float(c) if c else 0.0
		# Coût illisible : le spécimen prend tout le reste (même parti pris qu'avant).
		return c if c > 0 else max(restant, 1.0)

	def remplir(espece, max_n=None, fuite=None, meneur=True, effectif=None):
		"""`effectif` = `(n, part)` : nombre FIXÉ et budget du groupe (fourchette) ; None ⇒
		l'effectif se dépense au budget restant."""
		nonlocal restant
		cands, poids = profils_candidats(profils_compatibles(profils, espece), profil_weights)
		w = dict(zip([p["_id"] for p in cands], poids)) if poids else None
		ech = composition.echelle(cands)

		def tirer_profil(sous):
			if not sous:
				return None
			if w:
				pw = [w.get(p["_id"], 0) for p in sous]
				if sum(pw) > 0:
					return rand.choices(sous, weights=pw, k=1)[0]
			return rand.choice(sous)

		def au(niv):
			return tirer_profil(composition.au_niveau(cands, niv))

		def ajouter(profil):
			nonlocal restant
			c = cout(espece, profil)
			snap = build_monster_snapshot(espece, profil, len(monstres))
			if fuite:
				snap["ia"] = {**ia_monstre.ia_de(snap), "fuite": max(fuite, ia_monstre.ia_de(snap)["fuite"])}
			monstres.append(snap)
			restant = max(0.0, restant - c)
			return c

		def suite_sous(comptes, niv_chef):
			"""Profils candidats du suivant : sous le chef, dans le rôle le moins pourvu."""
			sous = cands
			if roles and cands:
				# Rôles offerts SOUS le chef (sinon tous) : la suite reste au-dessous de lui.
				offerts = ({composition.role(p) for p in cands if composition.niveau(p) < niv_chef}
						   or {composition.role(p) for p in cands})
				rl = composition.role_suivant(comptes, offerts)
				sous = [p for p in cands if composition.role(p) == rl]
			dessous = [p for p in sous if composition.niveau(p) < niv_chef]
			if not dessous and sous:
				bas = min(composition.niveau(p) for p in sous)
				dessous = composition.au_niveau(sous, bas)
			return dessous

		def compter(comptes, profil):
			if roles and profil is not None:
				comptes[composition.role(profil)] = comptes.get(composition.role(profil), 0) + 1

		limite = composition.effectif_max(espece, r)
		if max_n is not None:
			limite = max_n if limite is None else min(limite, max_n)
		mini = composition.effectif_min(espece, r)
		if bruit is not None:
			mini = bruit_util.meute_min(mini, bruit)   # silencieux ⇒ l'éclaireur isolé
		roles = composition.joue_des_roles(espece, r)

		chef = tirer_profil(cands)
		if composition.est_solitaire(espece, r):
			# Le budget restant relève le grade, cran par cran, tant qu'il le paie.
			while chef is not None:
				suivant = composition.decaler(composition.niveau(chef), 1, ech)
				if suivant == composition.niveau(chef):
					break
				mieux = au(suivant)
				if mieux is None or cout(espece, mieux) > restant:
					break
				chef = mieux
			ajouter(chef)
			return
		if composition.est_nuee(espece, r):
			# NUÉE : grades libres, un spécimen de plus tant que le budget le paie, jusqu'au
			# plafond des nuées (ou de l'association : les charognards restent peu nombreux).
			plaf = max(plafond, character_stats.RENCONTRE_PLAFOND_NUEE)
			if bruit is not None:
				# BRUIT (Auteur 21/11) : la nuée elle-même vient moins nombreuse au groupe discret.
				plaf = min(plaf, len(monstres) + bruit_util.plafond_nuee(bruit, plaf))
			if max_n is not None:
				plaf = min(plaf, len(monstres) + max_n)
			premier = True
			while len(monstres) < plaf:
				profil = tirer_profil(cands)
				if not premier and cout(espece, profil) > restant:
					return
				ajouter(profil)
				premier = False
			return
		if effectif is not None:
			n, part = effectif
			plus_bas = au(ech[0]) if ech else None
			suite_min = (n - 1) * cout(espece, plus_bas) if plus_bas is not None else 0.0
			if chef is not None and meneur:
				crans = 1 + int(rand.random() * max(1, int(r["hierarchie"].get("chef_crans_max") or 1)))
				haut = composition.decaler(composition.niveau(chef), crans, ech)
				while haut > composition.niveau(chef):
					candidat = au(haut)
					if candidat is not None and cout(espece, candidat) + suite_min <= part:
						chef = candidat
						break
					haut = composition.decaler(haut, -1, ech)
			if chef is not None and ech:
				# La part ne paie pas chef + suite au plus bas : le chef descend.
				while (composition.niveau(chef) > ech[0]
					   and cout(espece, chef) + suite_min > part):
					chef = au(composition.decaler(composition.niveau(chef), -1, ech))
			part -= ajouter(chef)
			comptes = {composition.role(chef): 1} if roles and chef is not None else {}
			niv_chef = composition.niveau(chef)
			for i in range(1, n):
				dessous = suite_sous(comptes, niv_chef)
				payables = [p for p in dessous if cout(espece, p) <= part / (n - i)]
				if not payables and dessous:
					payables = composition.au_niveau(dessous, min(composition.niveau(p) for p in dessous))
				profil = tirer_profil(payables)
				part -= ajouter(profil)
				compter(comptes, profil)
			return
		if chef is not None and meneur:
			crans = 1 + int(rand.random() * max(1, int(r["hierarchie"].get("chef_crans_max") or 1)))
			haut = composition.decaler(composition.niveau(chef), crans, ech)
			while haut > composition.niveau(chef):
				candidat = au(haut)
				if candidat is not None and cout(espece, candidat) <= restant:
					chef = candidat
					break
				haut = composition.decaler(haut, -1, ech)
		if chef is not None and mini > 1 and ech:
			# MEUTE : le chef descend jusqu'à laisser de quoi payer la suite minimale.
			plus_bas = au(ech[0])
			while (composition.niveau(chef) > ech[0]
				   and cout(espece, chef) + (mini - 1) * cout(espece, plus_bas) > restant):
				chef = au(composition.decaler(composition.niveau(chef), -1, ech))
		ajouter(chef)
		n = 1
		comptes = {composition.role(chef): 1} if roles and chef is not None else {}
		niv_chef = composition.niveau(chef)
		while len(monstres) < plafond and (limite is None or n < limite):
			profil = tirer_profil(suite_sous(comptes, niv_chef))
			if n >= mini and cout(espece, profil) > restant:
				return
			ajouter(profil)
			n += 1
			compter(comptes, profil)

	def choisir_second(principale):
		"""`(espèce, association)` du second groupe, ou None (règles inchangées)."""
		autres = composition.candidats_second(principale, pool, r)
		if not autres or len(monstres) >= plafond:
			return None
		if rand.random() >= composition.proba_second(proba_base, len(autres), r):
			return None
		assoc = composition.associations(principale, autres, r)
		if assoc:
			nom = rand.choice(sorted(assoc))
			return tirer(assoc[nom]), nom
		return tirer(autres), None

	def fourche(espece):
		"""Fourchette d'effectif, sauf pour une nuée (le budget seul décide)."""
		return None if composition.est_nuee(espece, r) else composition.fourchette(espece)

	def avec_budget(montant, action):
		"""Exécute `action` avec `montant` pour seul budget ; le reste est rendu ensuite."""
		nonlocal restant
		mis_de_cote = max(0.0, restant - montant)
		restant -= mis_de_cote
		action()
		restant += mis_de_cote

	def remplir_suite(seconde, nom, montant, deja):
		"""Second groupe sur `montant` seulement : sa fourchette (grades sur une part par
		spécimen, sans bonus de compagnons), ou — nuée, sans champ — le budget dépensé."""
		fuite = composition.fuite_association(nom, r)
		if fourche(seconde) is None:
			avec_budget(montant, lambda: remplir(seconde, max_n=composition.plafond_association(nom, r),
												 fuite=fuite, meneur=False))
			return
		m0, n2 = nombre(seconde, nom, deja)
		if n2 > 0:
			avec_budget(montant, lambda: remplir(seconde, fuite=fuite, meneur=False,
												 effectif=(n2, montant / facteur / m0 * n2)))

	def nombre(espece, nom, deja):
		"""`(n0, n)` : effectif tiré SANS compagnons, puis décalé et borné (plafond, association).
		Avec le BRUIT : `n` tiré à la position du bruit (sans décalage), `n0` = milieu de la
		fourchette — la part de budget par spécimen, donc les grades, ne suivent pas l'effectif."""
		if bruit is not None:
			f = fourche(espece)
			n0 = bruit_util.milieu(f)
			n = bruit_util.tirer_effectif(bruit_util.fourchette_tirage(f, bruit),
										  bruit_util.position_fourchette(bruit), rand)
		else:
			n0 = composition.tirer_effectif(fourche(espece), rand)
			n = n0 + decalage
		borne = composition.plafond_association(nom, r)
		if borne is not None:
			n = min(n, borne)
		return n0, max(0, min(n, plafond - deja))

	principale = tirer(pool)
	if composition.est_chef(principale, r):
		# CHEF : suite GARANTIE, tirée dans ses associations présentes au pool (sinon il vient
		# seul) ; `RENCONTRE_CHEF_SUITE_PART` du budget lui est réservée, le chef relève son
		# grade sur le reste.
		autres = composition.candidats_second(principale, pool, r)
		assoc = composition.associations(principale, autres, r)
		if assoc:
			nom = rand.choice(sorted(assoc))
			seconde = tirer(assoc[nom])
			reserve = restant * character_stats.RENCONTRE_CHEF_SUITE_PART
			avec_budget(restant - reserve, lambda: remplir(principale))
			remplir_suite(seconde, nom, reserve, len(monstres))
			return monstres
	if composition.est_nuee(principale, r):
		# NUÉE : si le second groupe passe, il se sert D'ABORD (moitié du budget), puis la nuée
		# dépense tout ce qui reste.
		second = choisir_second(principale)
		if second is not None:
			remplir_suite(second[0], second[1], restant / 2, 0)
		remplir(principale)
		return monstres
	f1 = None if composition.est_solitaire(principale, r) else fourche(principale)
	if f1 is None:
		remplir(principale)
		if composition.est_solitaire(principale, r):
			return monstres
		second = choisir_second(principale)
		if second is None:
			return monstres
		remplir_suite(second[0], second[1], restant, len(monstres))
		return monstres

	# Principale à fourchette : les deux effectifs d'abord, puis le budget partagé par spécimen.
	n0, n1 = nombre(principale, None, 0)
	n1 = max(1, n1)
	# Le plafond doit laisser de la place ; `choisir_second` le vérifie sur `monstres`, vide ici.
	second = choisir_second(principale) if n1 < plafond else None
	m0, n2, seconde, nom = 0, 0, None, None
	if second is not None:
		seconde, nom = second
		if fourche(seconde) is None:
			m0, n2 = 1, 1   # dépense le reste du budget, comme avant ; pèse un spécimen
		else:
			m0, n2 = nombre(seconde, nom, n1)
	part = restant / facteur / (n0 + (m0 if n2 > 0 else 0))
	remplir(principale, effectif=(n1, part * n1))
	if seconde is not None and n2 > 0:
		if fourche(seconde) is None:
			remplir(seconde, max_n=composition.plafond_association(nom, r),
					fuite=composition.fuite_association(nom, r), meneur=False)
		else:
			remplir(seconde, fuite=composition.fuite_association(nom, r), meneur=False,
					effectif=(n2, part * n2))
	return monstres


def armure_naturelle_espece(espece: dict) -> int:
	"""PA NATURELS SUPPLÉMENTAIRES d'une espèce (champ `armure_naturelle` du doc `espece:*`,
	posé par `dev/gen_armure_naturelle.py` selon le rang), ajoutés à `R // facteur`.
	Absent ou illisible ⇒ 0 : le comportement d'avant (CLAUDE.md §4)."""
	try:
		return max(0, int((espece or {}).get("armure_naturelle") or 0))
	except (TypeError, ValueError):
		return 0


def avec_armure_naturelle(equipment: EquipmentBonus, armure: int) -> EquipmentBonus:
	"""Replie `armure` PA naturels dans l'agrégat d'équipement (mute et renvoie). Comptés
	HORS ZONE : l'armure naturelle protège partout, comme le bouclier — l'invariant
	`pa == pa_hors_zone + Σ pa_zones` tient. Passer par l'agrégat, plutôt que par le seul `pa`
	du snapshot, est ce qui la fait survivre à `_refresh_snapshot_stats` (relu à chaque effet)."""
	if armure > 0:
		equipment.pa += armure
		equipment.pa_hors_zone += armure
	return equipment


def des_cc_espece(espece: dict) -> int:
	"""Nombre de dés de Force au corps à corps pour l'attaque NATURELLE de cette espèce.

	SEUL point de décision : une espèce sans le tag `humanoide` frappe avec ce qu'elle a
	sur elle (crocs, griffes, cornes) et gagne un dé de base supplémentaire — un humanoïde,
	lui, tire ses dégâts de l'arme qu'il équipe. La valeur est ensuite RECOPIÉE dans le
	snapshot (`des_cc_base`), parce que `_refresh_snapshot_stats` recompose `degats_cc` à
	chaque effet posé ou expiré : sans elle en mémoire, le premier debuff venu retirerait
	le dé en silence et il faudrait relire le doc espèce à chaque tour."""
	if character_stats.TAG_HUMANOIDE in ((espece or {}).get("tags") or []):
		return 1
	return max(1, int(character_stats.MONSTRE_DES_CC_NATURELS or 1))


def items_equipables_monstre(espece: dict) -> list:
	"""`[(item_id, item_doc)]` que cette espèce PEUT porter : ses `items` dont le doc existe et
	est une arme, une armure ou un catalyseur — un catalyseur SEUL pour une espèce sans le tag
	`humanoide`, qui garde son corps et son attaque naturelle (la perle de Léviathan). SOURCE UNIQUE de « ce qu'un monstre porte » — le tirage
	(`roll_monster_equipment`) et l'espérance d'équipement des potentiels
	(`potentiel.potentiel_espece`) lisent la même règle."""
	out = []
	portables = ("catalyseur",)
	if character_stats.TAG_HUMANOIDE in ((espece or {}).get("tags") or []):
		portables += ("arme", "armure")
	for item_id in (str(i) for i in (espece or {}).get("items") or [] if i):
		item = get_doc(item_id)
		if item and item.get("categorie") in portables:
			out.append((item_id, item))
	return out


def roll_monster_equipment(espece: dict, profil: dict | None = None,
						   creer_variantes: bool = True) -> dict:
	"""Tire l'équipement d'un monstre parmi `espece['items']` : un jet
	INDÉPENDANT par item éligible, à la chance que lui donne son PROFIL (niveau, rareté, rôle :
	`utils/equipement_monstre`, armes du rôle tirées d'abord ; profil absent ⇒
	`MONSTRE_EQUIPEMENT_PROBA`), affecté à un
	slot libre parmi ceux que l'item couvre (`item['slots']`, même confiance que
	`_weapon_attacks`/`recompute_equipment_bonus`, qui ne valident pas davantage). Une
	arme `deux_mains` bloque l'AUTRE main SANS y rien écrire, comme l'équipement joueur
	(`liberer_pour_deux_mains`). Renvoie `{slot: item_id}` (chaîne, jamais {item, poids}
	: pas d'exemplaire personnalisé pour un monstre). Vide ⇒ armure naturelle + mains
	nues, à la lettre — c'est le repli de `build_monster_snapshot`.
	Chaque pièce posée peut devenir une VARIANTE fabriquée selon le profil
	(`utils/variantes_monstre`), créée en base au besoin — sauf `creer_variantes=False`
	(simulateur : seule une variante déjà en base est portée)."""
	pool = items_equipables_monstre(espece)
	if not pool:
		return {}
	pieces = equipement_monstre.ordre_de_tirage(equipement_monstre.probas_pieces(pool, profil))
	slots: dict[str, str] = {}
	occupied: set[str] = set()
	for item_id, item, proba, _prio in pieces:
		if random.random() >= proba:
			continue
		candidats = [s for s in (item.get("slots") or []) if s not in occupied]
		if not candidats:
			continue
		slot = random.choice(candidats)
		deux_mains = bool(item.get("deux_mains")) and slot in ("main_droite", "main_gauche")
		if deux_mains and autre_main(slot) in occupied:
			continue
		slots[slot] = variantes_monstre.variante_pour(
			item_id, espece, profil, get_doc, find_docs, save_doc if creer_variantes else None)
		occupied.add(slot)
		if deux_mains:
			occupied.add(autre_main(slot))
	return slots


MONSTERS_IMAGES_PATH = "templates/resources/monsters"


# Listing du dossier /monsters gardé `_FICHIERS_MONSTRES_TTL` secondes : /admin/table bâtit
# ~1 500 snapshots de monstre d'un coup (potentiels de 300+ espèces), un `listdir` chacun
# suffisait à dépasser le délai du proxy (504) sur un volume Docker monté.
_FICHIERS_MONSTRES_TTL = 5.0
_fichiers_monstres_cache: tuple = (float("-inf"), ())


def _fichiers_monstres() -> tuple[str, ...]:
	"""Images du dossier /monsters, relues au plus toutes les `_FICHIERS_MONSTRES_TTL`
	secondes : une image déposée sert sans redémarrage. Erreur d'OS → () (repli sur
	`espece.image`), non mémorisée."""
	global _fichiers_monstres_cache
	now = time.monotonic()
	lu_a, fichiers = _fichiers_monstres_cache
	if now - lu_a < _FICHIERS_MONSTRES_TTL:
		return fichiers
	try:
		fichiers = tuple(os.listdir(MONSTERS_IMAGES_PATH))
	except OSError:
		return ()
	_fichiers_monstres_cache = (now, fichiers)
	return fichiers


def roll_monster_sorts(espece: dict, niveau: int, profil_id=None) -> list[str]:
	"""Sorts ATTRIBUÉS à un monstre à sa création — toute espèce, humanoïde ou non : X =
	niveau du profil, borné au nombre de sorts éligibles pour CE profil
	(`sorts.sorts_eligibles_espece`, tags `magie_*` compris), tirés SANS REMISE. Stockés
	tels quels (`sorts_connus`, même champ/forme que `character['sorts_connus']`).
	Seuls les sorts que son IA sait LANCER sont tirables (`capacites_monstre.sort_lancable_par_ia`) :
	un tirage gâché sur un sort qu'il ne jouera jamais lui retirait sa magie."""
	pool = [s for s in sorts_eligibles_espece(espece, get_doc, find_docs, profil_id)
			if capacites_monstre.sort_lancable_par_ia(s)]
	if not pool:
		return []
	x = max(0, min(int(niveau or 0), len(pool)))
	if x == 0:
		return []
	return [s["id"] for s in random.sample(pool, x)]


def build_monster_snapshot(espece: dict, profil: dict | None, idx: int, equiper: bool = True,
						   calculer_xp: bool = True, creer_variantes: bool = True) -> dict:
	"""Snapshot d'UN monstre (stats dérivées + XP) pour un profil donné. `profil is None`
	→ repli sur le point médian de l'espèce (niveau 1). Extrait de la boucle
	d'`instantiate_monsters` pour pouvoir reconstruire un monstre à profil FORCÉ (quête de
	chasse : l'élite recherchée) sans dupliquer la dérivation des stats.
	`equiper=False` saute le TIRAGE d'équipement d'un humanoïde (il reste nu) : le snapshot de
	référence des potentiels doit être déterministe — l'équipement y est compté en espérance
	(`potentiel.potentiel_espece`).
	`calculer_xp=False` laisse `xp_reward` à 0 : le simulateur (donc le potentiel, qui construit
	ses belligérants par ICI) n'en a pas besoin — et calculer l'XP demande le potentiel, ce qui
	bouclerait sans fin."""
	if profil:
		base_stats = roll_monster_stats(espece, profil)
		niveau = profil.get("niveau", 1)
		profil_id = profil["_id"]
	else:
		base_stats = _espece_midpoint(espece)
		niveau = 1
		profil_id = None

	des_cc = des_cc_espece(espece)
	is_humanoide = character_stats.TAG_HUMANOIDE in (espece.get("tags") or [])
	# COMPÉTENCES INNÉES (utils/capacites_monstre) : les passives `soi` s'ajoutent à ses
	# caracts BRUTES avant la dérivation (un monstre n'a ni fiche ni plafond à protéger), la
	# passive `ennemi` arme son attaque naturelle (venin). Formules résolues sur les caracts
	# tirées, donc AVANT les passives elles-mêmes.
	competences_innees = capacites_monstre.competences_espece(espece, get_doc)
	caracts_tirees = {"V": base_stats.v, "F": base_stats.f, "R": base_stats.r, "Ag": base_stats.ag,
					  "Vol": base_stats.vol, "Int": base_stats.int_, "Cha": base_stats.cha,
					  "Ch": base_stats.ch}
	passives = capacites_monstre.passives_permanentes(competences_innees, caracts_tirees)
	effets_impact = capacites_monstre.effets_a_l_impact(competences_innees, caracts_tirees)
	if passives["buffs"]:
		c = {k: max(0, v + int(passives["buffs"].get(k, 0))) for k, v in caracts_tirees.items()}
		base_stats = BaseStats(v=c["V"], f=c["F"], r=c["R"], ag=c["Ag"], vol=c["Vol"],
							   int=c["Int"], cha=c["Cha"], ch=c["Ch"])
	slots_monstre: dict = {}
	equipment = EquipmentBonus()
	attaque_profils = None
	if equiper:
		slots_monstre = roll_monster_equipment(espece, profil, creer_variantes)
		if slots_monstre:
			equipment = recompute_equipment_bonus(slots_monstre)
	if is_humanoide:
		attaque_profils = _weapon_attacks({"slots": slots_monstre}, base_stats)
	# ARMURE NATURELLE de l'espèce : cumulée aux pièces d'un humanoïde armé (Auteur, 15/11).
	# + RENFORT des hauts profils (utils/renfort_monstre, Auteur 10/12) : déterministe, donc
	# compté aussi par le snapshot de référence (potentiel, XP).
	armure_naturelle = armure_naturelle_espece(espece) + renfort_monstre.armure_profil(
		espece, niveau if profil else None)
	avec_armure_naturelle(equipment, armure_naturelle)
	derived = compute_derived_stats(base_stats, niveau=niveau, equipment=equipment, des_cc=des_cc)
	portee = max(1, int(_profil_arme_monstre({"attaque_profils": attaque_profils or []}).get("portee", 1)))
	# XP dérivée de la DANGEROSITÉ du spécimen (espèce × grade tiré) : courbe en paliers de
	# `utils/xp_monstre`, la même que lisent les récompenses des quêtes.
	xp_reward = xp_monstre.xp_specimen(espece["_id"], profil_id, get_doc) if calculer_xp else 0

	snap = {
		"id": f"monstre_{idx}",
		"nom": espece.get("nom", "Monstre"),
		"espece_id": espece["_id"],
		# Un monstre porte les MÊMES champs de recalcul qu'un joueur (`caracts_base`,
		# `voc_niveau`, `esquive_base`, `effets_actifs`) : c'est ce qui rend
		# _refresh_snapshot_stats opérant sur lui, donc ce qui donne une prise à un
		# debuff. Il n'a ni équipement ni passive → `caracts_base` = ses stats brutes.
		"caracts_base": {
			"V": base_stats.v, "F": base_stats.f, "R": base_stats.r, "Ag": base_stats.ag,
			"Vol": base_stats.vol, "Int": base_stats.int_, "Cha": base_stats.cha,
			"Ch": base_stats.ch,
		},
		"voc_niveau": niveau,
		# Dés de Force de son attaque naturelle (2 hors `humanoide`). FIGÉ à l'entrée comme
		# les autres `*_base`, et relu par `_refresh_snapshot_stats` : c'est ce qui fait
		# survivre le dé supplémentaire à un buff ou à un debuff de Force.
		"des_cc_base": des_cc,
		"esquive_base": passives["esquive"],
		"regen_pv_base": passives["regen_pv"],
		"regen_pm_base": passives["regen_pm"],
		"effets_actifs": [],
		"profil_id": profil_id,
		# Variante d'image de l'espèce, FIGÉE au snapshot : l'arme équipée désigne
		# l'évidente (`_arc`), sinon tirage à poids égaux (cf. utils/images_monstres).
		"image": images_monstres.choisir_image(
			espece.get("image", ""), _fichiers_monstres(),
			[d for d in (get_doc(i) for i in slots_monstre.values()) if d and d.get("categorie") == "arme"]),
		# Animation d'impact des attaques de CETTE espèce (vide = repli sur le canal
		# `monstre`). Copiée au snapshot : le doc `espece:*` n'est plus relu ensuite.
		"animation": str(espece.get("animation") or ""),
		"currentPV": max(1, derived.pv_max),
		"pv_max": max(1, derived.pv_max),
		# RÉSERVE DE MANA d'un monstre. Il ne lance rien — c'est une réserve à VIDER, pas à
		# dépenser : sans elle, un sort à `degats_pm` serait inerte sur la seule cible qu'il
		# puisse viser, et toute la mécanique anti-lanceur n'existerait que sur le papier.
		# ⚠️ Même formule que les joueurs (`compute_derived_stats` : Vol×2 + Int×2), donc
		# une bête sans volonté ni intelligence n'a rien à siphonner — ce qui est juste.
		# ⚠️ Un combat déjà en base n'a pas ces clés : tout ce qui les lit passe par
		# `.get(..., 0)` (CLAUDE.md §4). `_refresh_snapshot_stats` les recompose et les
		# re-clampe ensuite comme celles d'un joueur, sans une ligne de plus.
		"currentPM": max(0, derived.pm_max),
		"pm_max": max(0, derived.pm_max),
		"actions_restantes": _compute_actions_max(base_stats.ag, base_stats.v),
		"actions_max": _compute_actions_max(base_stats.ag, base_stats.v),
		"cc": derived.cc,
		"cc_lourde": derived.cc_lourde,
		"cc_equilibree": derived.cc_equilibree,
		"ag": base_stats.ag,
		# Vol/Int alimentent le jet de DÉTECTION contre un joueur furtif (repli
		# Int−10 puis Ag−30 pour les créatures sans volonté/intelligence).
		"vol": base_stats.vol,
		"int": base_stats.int_,
		# Ch : glissement des fenêtres de critique (_seuils_critiques). Beaucoup
		# d'espèces ont encore Ch = 0 en base → delta large en faveur du joueur.
		"ch": base_stats.ch,
		"pa": derived.pa,
		# Un monstre SANS équipement n'a que son armure NATURELLE, uniforme : `pa_zones`
		# vide ⇒ tout est global, la localisation ne change rien pour lui. Un humanoïde
		# ARMÉ (armure tirée, cf. `roll_monster_equipment`) a un `derived.pa_zones` non
		# vide, exactement comme un joueur équipé — même formule, aucun cas particulier.
		"pa_zones": dict(derived.pa_zones),
		"pm_def": derived.pm_def,
		# Précision des capacités MAGIQUES qu'il lance (sorts, souffles) — même dérivée que
		# le joueur. Absente d'un combat déjà en base : lue `.get(..., 0)`.
		"toucher_magique": derived.toucher_magique,
		"degats_cc": derived.degats_cc,
		"initiative": derived.initiative,
		"deplacement": derived.deplacement,
		"portee": portee,
		"pos": {"x": 0, "y": 0},
		"cells_moved": 0,
		"attaques": 0,
		# Actions perdues sur échec critique (cf. _appliquer_fumble) — les monstres
		# fumblent comme les joueurs.
		"penalites": 0,
		"dette_actions": 0,
		"vivant": True,
		# Tags d'espèce embarqués : predateur/proie pilotent la chasse entre
		# monstres quand le joueur est furtif et non détecté.
		"tags": list(espece.get("tags", [])),
		"detecte": TAG_INSENSIBLE_FURTIVITE in (espece.get("tags") or []),
		"xp_reward": xp_reward,
		"niveau": niveau,   # niveau du profil → pondère le tirage du poids de carcasse
	}
	# Grand jeton (utils/jetons.py) : clé ABSENTE pour une espèce 1x1 sans forme, dont le
	# snapshot reste celui d'avant, à la lettre. `cap` est posé au placement.
	jeton = jetons.jeton_espece(espece)
	if jeton:
		snap["jeton"] = jeton
	# Espèce VOLANTE : l'état de vol (ou l'entrave sous couvert) est posé à l'entrée dans le
	# lieu du combat (`_appliquer_couvert`). Clé absente sinon, même parti pris que `jeton`.
	if espece_vole(espece):
		snap["vol_espece"] = True
	# Équipement et sorts d'un humanoïde : clés ABSENTES sinon (non-humanoïde, ou
	# humanoïde sans rien tiré) — même parti pris que `jeton`/`vol_espece` ci-dessus,
	# et même comportement d'avant pour un humanoïde nu (`_profil_arme_monstre` retombe
	# alors sur son repli mains nues, identique à ce qu'`attaque_profils` porterait).
	# Armure naturelle : clé ABSENTE sans bonus. `equipment_bonus` la porte aussi (relu par
	# `_refresh_snapshot_stats`) ; `armure_naturelle` sert au banc (`simulateur._equiper_snapshot`
	# recompose l'agrégat depuis des slots et doit la remettre).
	if armure_naturelle:
		snap["armure_naturelle"] = armure_naturelle
		snap["equipment_bonus"] = equipment.model_dump()
	if slots_monstre:
		snap["slots"] = slots_monstre
		snap["equipment_bonus"] = equipment.model_dump()
	if is_humanoide and slots_monstre:
		snap["attaque_profils"] = attaque_profils
		# `cd`/`degats_cd` manquent à TOUT snapshot monstre (`_refresh_snapshot_stats` les
		# recompose seulement au premier effet posé, cf. `_equiper_snapshot` côté
		# simulateur) : sans eux ICI, un humanoïde à l'arc toucherait avec un `cd` de 0
		# et ses dégâts retomberaient sur `degats_cc` (mêlée) tant qu'aucun buff/debuff
		# n'avait forcé le recalcul. Posés seulement s'il a un profil À DISTANCE qui les
		# lit — un humanoïde mêlée n'en a pas plus besoin qu'une bête.
		if attaque_profils and any(p.get("mode") in ("tir", "jet") for p in attaque_profils):
			snap["cd"] = derived.cd
			snap["degats_cd"] = derived.degats_cd
	# Sorts : toute espèce dont les tags `magie_*` (ou `magies`/`sorts`) ouvrent un pool à
	# CE profil — plus réservés aux humanoïdes.
	sorts_connus = roll_monster_sorts(espece, niveau, profil_id)
	if sorts_connus:
		snap["sorts_connus"] = sorts_connus
	# Compétences innées ACTIVES (lancées par l'IA) et venin de l'attaque naturelle : clés
	# ABSENTES sinon, même parti pris que `jeton`.
	actives = [c["id"] for c in competences_innees if c.get("mode") == "active"]
	if actives:
		snap["competences_monstre"] = actives
	# POUVOIR d'une pièce portée (utils/pouvoirs_objets) : l'IA le lance comme ses capacités.
	pouvoirs = capacites_monstre.pouvoirs_portes(slots_monstre, caracts_tirees, get_doc) if slots_monstre else []
	if pouvoirs:
		snap["pouvoirs_objets"] = pouvoirs
	# DEBUFFS du rôle (utils/debuffs_monstre) : un humanoïde à profil, au TIRAGE (comme son
	# équipement : `equiper=False` = snapshot de référence déterministe, sans debuff).
	if is_humanoide and equiper:
		debuffs_monstre.poser(snap, debuffs_monstre.tirer(profil))
	# COMPÉTENCE de famille des hauts profils (utils/renfort_monstre), au TIRAGE comme les debuffs.
	if profil and equiper:
		deja = [c.get("id") for c in competences_innees] + list(snap.get("competences_monstre") or [])
		ajout = renfort_monstre.tirer_competence(espece, niveau, deja)
		if ajout:
			snap.setdefault("competences_monstre", []).append(ajout)
	# Type d'IA (tags `ia_*`, utils/ia_monstre), FIGÉ au snapshot pour ce profil.
	ia = ia_monstre.ia_du_snapshot(espece.get("tags"), profil_id)
	if ia:
		snap["ia"] = ia
	if effets_impact:
		snap["effets_impact"] = effets_impact
	return snap


# ── Invocations ──────────────────────────────────────────────────────────────
# Une INVOCATION est une créature ALLIÉE apparue en plein combat par un sort (bloc
# `invocation` du doc, normalisé par `utils.sorts.invocation_de`). Elle vit dans
# `combat_doc["joueurs"]`, comme une monture ou une personne escortée : tout ce qui parcourt
# cette liste — ciblage des monstres, jetons alliés, cases occupées, badges — la voit sans
# code neuf.
#
# Ce qui la distingue des deux autres acteurs `jouable: False` :
#   · elle a un TOUR, joué par le SERVEUR (`_run_invocation_turn`) : elle se DÉPLACE puis
#     frappe, là où la personne escortée qui se défend ne fait jamais un pas. Elle figure
#     donc dans `ordre_initiative` (comme une escortée qui se défend, jamais comme une
#     monture) — d'où l'exclusion explicite de la liste « hors tour » du bandeau ;
#   · elle est TEMPORAIRE : `invocation_restants` tours d'action, puis elle se dissipe ;
#   · elle n'a AUCUN doc en base (pas de `character_id`), ce qui suffit à la faire sauter
#     par `finalize_combat` (`doc = get_doc(cid) if cid else None`) et par les bénéficiaires
#     de `/collect` : ni XP, ni butin, ni affinité, ni sauvegarde. Rien d'elle ne survit au
#     combat, et c'est voulu.
#
# ⚠️ Elle reste `jouable: False` : `_combattants_vivants` ne la compte pas, donc un groupe
# entièrement à terre perd même si son invocation tient encore debout. Sans cela, un joueur
# KO derrière une créature invoquée bloquerait le combat sans que personne puisse jouer.


def build_invocation_snapshot(espece: dict, profil: dict | None, joueur_index: int,
							  duree: int, invocateur: dict | None = None) -> dict:
	"""Snapshot d'UNE créature invoquée, côté JOUEUR — `build_monster_snapshot` re-keyé.

	Mêmes stats dérivées qu'un monstre de la même espèce (c'est le même bestiaire), donc le
	même travail de dérivation, mais un id `joueur_*` : c'est lui que lisent `_get_joueur`,
	`_resolve_until_player` et la branche `est_joueur` de `_do_attack_on`.

	`profil is None` → point médian de l'espèce au niveau 1 : DÉTERMINISTE (le tirage d'un
	`profil:*` passe par `roll_monster_stats`, donc par `random`). C'est le défaut des sorts
	qui ne nomment pas de profil.
	"""
	snap = build_monster_snapshot(espece, profil, joueur_index)
	snap["id"] = f"joueur_{joueur_index}"
	# Clés qui n'ont de sens que sur un ENNEMI : une invocation ne se loote pas, ne rapporte
	# aucune XP et n'a personne à détecter. `vivant` en particulier doit disparaître — du
	# côté joueur, c'est `currentPV > 0` qui fait foi (cf. `_joueurs_vivants`), et un
	# `vivant: True` figé dans les entrées de journal (`CHAMPS_ETAT`) mentirait au client.
	for cle in ("vivant", "detecte", "xp_reward"):
		snap.pop(cle, None)
	snap["jouable"] = False
	snap["est_invocation"] = True
	snap["invocation_restants"] = max(1, int(duree or 1))
	snap["invocateur_id"] = str((invocateur or {}).get("id") or "")
	snap["invocateur_nom"] = str((invocateur or {}).get("nom") or "")
	# Pas de magie : une créature invoquée ne lance rien. Posés explicitement parce que
	# `_tick_effets_combat` et les anneaux de badge les lisent.
	snap["currentPM"] = 0
	snap["pm_max"] = 0
	# Esquive : un monstre n'en porte pas de clé, mais `_defense_physique` la lit sur la
	# CIBLE — un debuff d'esquive posé sur l'invocation doit avoir où atterrir.
	snap["esquive"] = 0
	# Profil d'attaque explicite (et non le repli « mains nues » de `_profil_attaque`) :
	# c'est lui qui porte l'animation d'impact de l'espèce, sans quoi les coups de la
	# créature seraient muets là où ceux du même monstre en face s'animent.
	# ⚠️ Une invocation HUMANOÏDE garde le sien (posé par `build_monster_snapshot` :
	# arme tirée, portée réelle) au lieu d'être écrasée en mêlée forcée — c'est ce qui
	# lui permet de kiter comme n'importe quel monstre archer (`_run_invocation_turn`).
	if character_stats.TAG_HUMANOIDE not in (espece.get("tags") or []):
		snap["attaque_profils"] = [{
			"mode": "cac", "portee": snap.get("portee", 1), "ranged": False,
			"toucher": "cc", "degats": "degats_cc",
			"label": espece.get("nom", "Griffes"),
			"animation": str(espece.get("animation") or ""),
		}]
	return snap


def _prochain_index_joueur(combat_doc: dict) -> int:
	"""Prochain indice de snapshot `joueur_*` JAMAIS attribué dans ce combat, et le réserve.

	⚠️ SURTOUT PAS `len(joueurs)` : une invocation purgée libère son indice, qui serait
	réattribué à la suivante. Or les entrées de journal déjà écrites portent l'état des
	acteurs PAR ID (`_avec_etat`, `_avec_vfx`) — une ligne de la créature d'avant irait
	alors s'appliquer à celle d'après, et le client la verrait mourir en naissant.

	Le compteur vit sur le doc (donc il survit au retrait ET au tour suivant). Absent
	— combat déjà en base, ou premier appel — il repart du plus grand indice présent + 1,
	ce qui est exact : aucune invocation n'a pu être purgée avant le premier appel.
	"""
	suivant = combat_doc.get("prochain_joueur_index")
	if not isinstance(suivant, int):
		suivant = 0
		for j in combat_doc.get("joueurs") or []:
			suffixe = str(j.get("id", "")).rsplit("_", 1)[-1]
			if suffixe.isdigit():
				suivant = max(suivant, int(suffixe) + 1)
	combat_doc["prochain_joueur_index"] = suivant + 1
	return suivant


def _emprise_se_degage(sonde: dict, grid: dict, ailes: bool = False) -> bool:
	"""Un grand jeton posé là peut-il quitter ENTIÈREMENT son emprise de départ (une
	position sans aucune case commune avec elle) ? Terrain et `nav` seuls : les autres
	acteurs bougent, la carte non. Exploration bornée par `jetons.EXPANSIONS_MAX` ; une poche
	se vide vite, un terrain dégagé répond en quelques pas."""
	cells, dims, nav = grid["cells"], grid["dims"], grid.get("nav", {})

	def praticable(x, y):
		return 0 <= x < dims["x"] and 0 <= y < dims["y"] and _walkable(cells, x, y, ailes, ailes)

	def nav_ok(x, y, dx, dy):
		return _pas_nav_ok(nav, cells, x, y, dx, dy, ailes)

	depart = set(jetons.cases_emprise(sonde))
	etat0 = (sonde["pos"]["x"], sonde["pos"]["y"], jetons.cap_de(sonde))
	vus, file = {etat0}, [etat0]
	while file and len(vus) < jetons.EXPANSIONS_MAX:
		vue = jetons.vue_etat(sonde, file.pop(0))
		for dx, dy in MOVE_OFFSETS:
			pas = jetons.pas_jeton(vue, dx, dy, set(), praticable, nav_ok,
								   dans_carte=_dans_carte(grid))
			if pas is None:
				continue
			etat = (pas[0]["x"], pas[0]["y"], pas[1])
			if etat in vus:
				continue
			if depart.isdisjoint(jetons.cases_emprise(jetons.vue_etat(sonde, etat))):
				return True
			vus.add(etat)
			file.append(etat)
	return False


def _cases_invocation(combat_doc: dict, grid: dict, origine: dict, nombre: int,
					  jeton: dict | None = None, ailes: bool = False) -> list:
	"""Jusqu'à `nombre` places libres où faire apparaître des créatures autour d'`origine`,
	les plus proches d'abord. Chaque place : `{"pos", "cap", "reduit"}`.

	Bornées à la RÉGION ATTEIGNABLE depuis l'invocateur (`_reachable_region`, mêmes règles
	de terrain et de `nav` que l'A* de déplacement) : une créature ne doit jamais surgir
	derrière un mur, d'où elle ne pourrait ni rejoindre l'ennemi ni être rejointe. Renvoie
	moins de places que demandé s'il n'y a pas la place — et une liste vide si l'invocateur
	est totalement encerclé, ce que l'appelant traite comme un échec du sort.

	Grand `jeton` : toute l'emprise doit tenir ; sinon la créature est posée en 1x1
	(`reduit: True`), comme au placement initial. Parmi les places où elle tient, la plus
	proche D'OÙ ELLE PEUT SORTIR (`_emprise_se_degage`) : sinon une poche entre quatre arbres
	où le rectangle tient tout juste la clouerait là pour tout le combat. La plus proche tout
	court n'est qu'un dernier recours.

	`ailes` : créature volante appelée à découvert — région, emprise et sortie suivent ses
	règles (falaises, piliers isolés : `_ailes_deployees`).
	"""
	ox, oy = origine["pos"]["x"], origine["pos"]["y"]
	occupees = _occupied_set(combat_doc)
	region = _reachable_region(grid["cells"], grid["dims"], grid.get("nav", {}), (ox, oy),
							   flying=ailes, ailes=ailes)
	libres = [c for c in region if c not in occupees]
	libres.sort(key=lambda c: (max(abs(c[0] - ox), abs(c[1] - oy)), c[1], c[0]))
	places = []
	for _ in range(max(0, int(nombre))):
		sonde = {"jeton": jeton}
		if jetons.est_grand(sonde) and (
				_poser_emprise(sonde, libres, region, occupees, origine,
							   accepte=lambda s: _emprise_se_degage(s, grid, ailes),
							   dims=grid["dims"])
				or _poser_emprise(sonde, libres, region, occupees, origine, dims=grid["dims"])):
			places.append({"pos": sonde["pos"], "cap": sonde["cap"], "reduit": False})
			continue
		case = next((c for c in libres if c not in occupees), None)
		if case is None:
			break
		occupees.add(case)
		places.append({"pos": {"x": case[0], "y": case[1]}, "cap": None,
					   "reduit": jetons.est_grand(sonde)})
	return places


def invoquer(combat_doc: dict, lanceur: dict, sort: dict, grid: dict) -> list:
	"""Fait apparaître les créatures du bloc `invocation` de `sort` (vue normalisée) autour
	de `lanceur`, et les inscrit dans le combat. Renvoie les snapshots créés (vide = aucune
	case libre : le sort n'a rien pu appeler).

	⚠️ Elles sont insérées dans `ordre_initiative` JUSTE APRÈS l'acteur courant, et non à
	leur rang d'initiative : tout ce qui précède l'index courant garderait sinon un rang
	décalé d'un cran, et `acteur_courant_index` désignerait brusquement quelqu'un d'autre en
	plein tour. Elles jouent donc dès le tour où on les appelle — ce que dit déjà la fiction
	(« il surgit ») — puis suivent l'ordre comme tout le monde.
	"""
	invocation = sort.get("invocation") or {}
	espece = get_doc(invocation.get("espece"))
	if not espece or espece.get("type") != "espece":
		return []
	profil = get_doc(invocation["profil"]) if invocation.get("profil") else None
	if profil is not None and profil.get("type") != "profil":
		profil = None

	places = _cases_invocation(combat_doc, grid, lanceur, invocation.get("nombre", 1),
							   jetons.jeton_espece(espece),
							   ailes=espece_vole(espece) and not combat_doc.get("couvert"))
	crees = []
	for place in places:
		snap = build_invocation_snapshot(
			espece, profil, _prochain_index_joueur(combat_doc),
			invocation.get("duree", 1), lanceur)
		# Sort d'origine : c'est par lui que `_enregistrer_concentration` reconnaît les
		# créatures que CE lancement vient d'appeler. Sans lui, un second sort d'invocation
		# maintenu adopterait les créatures du premier.
		snap["sort_id"] = sort.get("id", "")
		# Créature volante appelée sous couvert : entravée comme les autres.
		_appliquer_couvert(snap, bool(combat_doc.get("couvert")))
		snap["pos"] = place["pos"]
		if place["cap"]:
			snap["cap"] = place["cap"]
		if place["reduit"]:
			snap.pop("jeton", None)
		combat_doc["joueurs"].append(snap)
		crees.append(snap)

	ordre = combat_doc["ordre_initiative"]
	insert_at = combat_doc["acteur_courant_index"] + 1
	for i, snap in enumerate(crees):
		ordre.insert(insert_at + i, snap["id"])
	return crees


def _dissiper_invocation(combat_doc: dict, invoc: dict, texte: str) -> None:
	"""Marque une invocation comme dissipée (elle quittera le combat à la prochaine purge).

	⚠️ `currentPV = 0` EN PLUS du drapeau : c'est ce que lisent `_joueurs_vivants` (ciblage
	des monstres) et `_occupied_set` (sa case redevient libre) — le drapeau seul la laisserait
	encaisser des coups et bloquer un passage jusqu'à la purge."""
	invoc["dissipe"] = True
	invoc["currentPV"] = 0
	if "vivant" in invoc:   # créature d'un MONSTRE : c'est `vivant` qui fait foi de ce côté
		invoc["vivant"] = False
	combat_doc["log"].append(_avec_etat(_avec_vfx({
		"tour": combat_doc["tour"],
		"acteur": "Système",
		"kind": "sys",
		"texte": texte,
	}, "dissipation", invoc.get("id", "")), invoc))


def _purger_invocations(combat_doc: dict) -> None:
	"""Retire du combat les invocations dissipées ou abattues — CHOKEPOINT UNIQUE, appelé en
	tête de chaque itération de `_resolve_until_player`.

	Les retirer (plutôt que les laisser à 0 PV comme un compagnon à terre) est ce qui fait
	disparaître leur jeton côté client, qui reconstruit ses tokens depuis `joueurs` et purge
	ceux qu'il n'y voit plus. Mais cela DÉCALE `ordre_initiative` : l'index courant est donc
	recalculé sur l'acteur qu'il désignait, par comptage des entrées supprimées avant lui —
	jamais par recherche de son id, qui peut être justement celui qu'on retire.
	"""
	_nettoyer_monstres_tombes(combat_doc)
	morts = {j["id"] for j in combat_doc["joueurs"]
			 if j.get("est_invocation") and (j.get("dissipe") or j.get("currentPV", 0) <= 0)}
	# Créatures d'un MONSTRE : retirées elles aussi (ni butin ni XP à garder d'elles).
	morts_m = {m["id"] for m in combat_doc.get("monstres") or []
			   if m.get("est_invocation") and (m.get("dissipe") or not m.get("vivant"))}
	if not morts and not morts_m:
		return
	combat_doc["joueurs"] = [j for j in combat_doc["joueurs"] if j["id"] not in morts]
	if morts_m:
		combat_doc["monstres"] = [m for m in combat_doc["monstres"] if m["id"] not in morts_m]
		morts = morts | morts_m
	ordre = combat_doc["ordre_initiative"]
	idx = combat_doc["acteur_courant_index"]
	retires_avant = sum(1 for i, aid in enumerate(ordre) if i < idx and aid in morts)
	combat_doc["ordre_initiative"] = [aid for aid in ordre if aid not in morts]
	idx -= retires_avant
	# L'acteur courant lui-même a pu partir : l'index garde alors sa valeur et désigne
	# celui qui a pris sa place. Débordement ⇒ tour suivant, comme partout ailleurs.
	if idx >= len(combat_doc["ordre_initiative"]):
		idx = 0
		combat_doc["tour"] += 1
	combat_doc["acteur_courant_index"] = max(0, idx)
	# Les créatures d'un monstre parties, il ne reste peut-être plus que des morts en face.
	if morts_m and combat_doc.get("status") == "active":
		_check_victory(combat_doc)


def _nettoyer_monstres_tombes(combat_doc: dict) -> None:
	"""Un monstre tombé ne tient plus rien : ses sorts maintenus se rompent (`_rompre_concentration`
	— créatures, zones persistantes et effets avec eux), son incantation se perd, et les
	créatures qu'il avait appelées se dissipent. Appelé par `_purger_invocations`, donc en
	tête de chaque itération de `_resolve_until_player` : paresseux, quel que soit le site
	qui l'a abattu."""
	monstres = combat_doc.get("monstres") or []
	tombes = {m.get("id") for m in monstres if not m.get("vivant")}
	for m in monstres:
		if m.get("vivant"):
			continue
		for entree in list(_concentrations(m)):
			_rompre_concentration(combat_doc, m, entree,
								  f"{entree.get('icon', '✨')} {entree.get('nom', 'Le sort')} "
								  f"s'éteint avec {m.get('nom', '?')}.")
		if m.get("incantation"):
			m["incantation"] = None
	for m in monstres:
		if (m.get("est_invocation") and m.get("vivant") and not m.get("dissipe")
				and (m.get("invocateur_id") in tombes
					 or _get_monstre(combat_doc, m.get("invocateur_id")) is None)):
			_dissiper_invocation(combat_doc, m,
								 f"{m['nom']} se dissipe : {m.get('invocateur_nom') or 'son maître'} est tombé.")


def _snapshot_protege(p: dict, joueur_index: int) -> dict:
	"""Snapshot d'une personne ESCORTÉE (cf. `create_combat_doc`) : ciblable, non jouable,
	immobile ; un tour SERVEUR si elle sait se défendre. Partagé avec `ajouter_proteges`."""
	snap = build_joueur_snapshot(p, joueur_index=joueur_index)
	snap["jouable"] = False
	snap["est_protege"] = True
	snap["deplacement"] = 0
	snap["deplacement_base"] = 0
	if p.get("se_defend"):
		snap["se_defend"] = True
	return snap


def ajouter_proteges(combat_doc: dict, proteges: list) -> list:
	"""Fait entrer dans un combat EN COURS des personnes retrouvées sur place (rendez-vous de
	donjon d'un secours, `escorte.rencontres_en_combat`). Mute sans sauvegarder ; renvoie les
	snapshots ajoutés.

	⚠️ À appeler AVANT `changer_d_etage` : c'est lui qui les PLACE (`_place_actors`) et qui
	recompose l'initiative à partir des ids présents dans `ordre_initiative` — d'où l'ajout
	ici de celles qui se défendent (seules à avoir un tour, comme à la création). Ids
	`joueur_<n>` pris à la suite des joueurs déjà présents : aucun doublon possible."""
	snaps = []
	deja = {j.get("character_id") for j in combat_doc.get("joueurs") or []}
	for p in proteges or []:
		if p.get("_id") in deja:
			continue
		snap = _snapshot_protege(p, len(combat_doc["joueurs"]))
		combat_doc["joueurs"].append(snap)
		if snap.get("se_defend"):
			combat_doc.setdefault("ordre_initiative", []).append(snap["id"])
		snaps.append(snap)
	if snaps:
		noms = ", ".join(s.get("nom", "?") for s in snaps)
		combat_doc.setdefault("log", []).append({
			"tour": int(combat_doc.get("tour", 0) or 0),
			"acteur": "Système",
			"kind": "sys",
			# Formulation NEUTRE en genre : le groupe retrouvé peut être mixte.
			"texte": f"Vous retrouvez {noms}. Reste à les ramener à l'air libre.",
		})
	return snaps


def create_combat_doc(
	character: dict, monstres: list, zone_tags: list, map_image: str,
	battle_map: dict | None = None,
	furtivite_initiale: int = 0,
	compagnons: list | None = None,
	montures: list | None = None,
	proteges: list | None = None,
	point_apparition: dict | None = None,
	etages: dict | None = None,
	furtivite_groupe: dict | None = None,
	tresor: dict | None = None,
	gardes: list | None = None,
	pieges_du_lieu: list | None = None,
) -> dict:
	"""`pieges_du_lieu` : pièges de l'exploration, sur un combat SUR PLACE (cf. `_poser_pieges`).
	`gardes` (voie de colonisation) : les PNJ gardes d'une implantation, aux côtés du
	fondateur quand le lieu est attaqué — tour joué par le serveur (`se_defend`), jamais par
	le joueur ; leur sort revient à l'implantation (`_finalize_colonie`).
	`etages` (donjon à étages) : état de la descente, posé tel quel sur le doc — il retire
	la fin par victoire et la fuite, et ouvre l'action `emprunter`. Le groupe entier y entre
	furtif (`furtivite_groupe` = {character_id: bonus passif}), au `point_apparition` fixe.
	`tresor` : trésor de ce premier étage (`tresor.preparer_tresor`), ou None."""
	joueur = build_joueur_snapshot(character, joueur_index=0)
	# Furtivité passive à l'entrée (conditions de terrain déjà évaluées par l'appelant
	# via competences.furtivite_passive) : posée AVANT resolve_first_turns pour que les
	# monstres à meilleure initiative testent leur détection dès le tour 1. Sur le
	# joueur principal SEUL (v1) : les compagnons entrent à découvert.
	if furtivite_initiale > 0:
		joueur["furtif"] = True
		joueur["furtivite_bonus"] = int(furtivite_initiale)
	# Compagnons recrutés (docs `aventurier:*`, miroirs du character) : mêmes snapshots
	# que le joueur — _place_actors et l'initiative gèrent déjà N joueurs.
	joueurs = [joueur] + [
		build_joueur_snapshot(c, joueur_index=i + 1)
		for i, c in enumerate(compagnons or [])
	]
	# Montures : elles SUIVENT le groupe sur la carte (elles portent la charge, on ne les
	# laisse pas à la porte) mais ne combattent pas. Snapshot standard — c'est ce qui les
	# rend ciblables par les monstres — puis on les marque `jouable: False` et on les
	# immobilise. Elles vivent dans `joueurs` : tout ce qui parcourt cette liste (ciblage,
	# placement, jetons alliés) les voit sans code neuf.
	montures_snaps = []
	# Un Bagage FERMÉ (défaite récente) reste hors du combat.
	montures = [m for m in montures or [] if not montures_util.est_ferme(m)]
	for i, m in enumerate(montures):
		snap = build_joueur_snapshot(m, joueur_index=len(joueurs) + i)
		snap["jouable"] = False
		snap["est_monture"] = True
		snap["deplacement"] = 0
		snap["deplacement_base"] = 0
		# `charge_max_of` vaut F×5 : sur une monture il faut le multiplicateur
		# d'espèce, sinon la répartition du butin de fin lui refuserait des carcasses
		# qu'elle peut parfaitement porter (/collect borne sur CETTE valeur).
		snap["charge_max"] = montures_util.charge_max_porteur(m)
		# Gabarit relu sur l'ESPÈCE, jamais recopié sur le doc monture : une retouche du
		# bestiaire vaut tout de suite pour les bêtes déjà achetées (aucune migration).
		espece_monture = get_doc(m["espece"]) if m.get("espece") else None
		snap["image"] = montures_util.image_de(m, espece_monture)  # relue sur l'espèce, comme le gabarit
		jeton = jetons.jeton_espece(espece_monture) if espece_monture else None
		if jeton:
			snap["jeton"] = jeton
		# Pégase, grand faucon… : même règle de vol qu'un monstre (relue sur l'espèce).
		if espece_vole(espece_monture):
			snap["vol_espece"] = True
		# Guide local : une personne, pas une bête. Il se défend comme un paladin d'escorte
		# (`_run_defenseur_turn`), qu'on l'interroge ou non : ne pas être payé pour guider
		# n'empêche pas de sauver sa peau. Le reste de son statut de monture ne change pas.
		if montures_util.est_guide(m):
			snap["se_defend"] = True
		if montures_util.est_bagage(m):
			snap["est_bagage"] = True
		montures_snaps.append(snap)
	joueurs += montures_snaps

	# Personnes ESCORTÉES : même traitement qu'une monture — elles suivent le groupe, sont
	# sur la carte donc CIBLABLES, mais ne jouent pas. C'est tout l'enjeu de la quête : le
	# joueur doit s'interposer.
	# Exception : une personne qui SAIT SE DÉFENDRE (`se_defend`, posé par la spec de l'offre)
	# reçoit un tour, joué par le SERVEUR (`_run_defenseur_turn`) — jamais un pas, un coup sur
	# l'ennemi au contact. Elle reste `jouable: False` : défaite, échange de places et
	# finalisation (mort ⇒ échec de l'escorte) ne changent pas.
	# ⚠️ Pas de `charge_max` recalculé, contrairement aux montures : un protégé ne porte pas
	# pour le groupe (il est absent de `porteurs_effectifs`), la dérivée standard suffit.
	proteges_snaps = [_snapshot_protege(p, len(joueurs) + i) for i, p in enumerate(proteges or [])]
	joueurs += proteges_snaps

	# Gardes d'une implantation : même traitement qu'une personne qui sait se défendre — un
	# tour joué par le serveur, sur l'ennemi au contact — mais marqués `est_garde` : ni XP,
	# ni affinité, ni quête d'escorte (`finalize_combat` les met de côté).
	for i, g in enumerate(gardes or []):
		snap = build_joueur_snapshot(g, joueur_index=len(joueurs))
		snap["jouable"] = False
		snap["est_garde"] = True
		snap["se_defend"] = True
		snap["deplacement"] = 0
		snap["deplacement_base"] = 0
		joueurs.append(snap)

	# Vol ou entrave sous COUVERT (tags de la battle map ∪ tags de zone), AVANT l'ordre
	# d'initiative : V // 3 abaisse aussi l'initiative d'un volant entravé.
	couvert = lieu_couvert(zone_tags, (battle_map or {}).get("tags"))
	# Lot 3 (Auteur, 09/12) : affixes d'élite, chasseurs cachés, phases des boss.
	preparer_monstres(monstres)
	for acteur in joueurs + list(monstres):
		_appliquer_couvert(acteur, couvert)

	# ⚠️ `ordre_initiative` n'accueille QUE les acteurs qui ont un tour : une monture qui y
	# figurerait obtiendrait un tour que personne ne peut jouer (_resolve_until_player rendrait
	# la main au client sur un acteur qui n'a pas d'actions) — le combat s'arrêterait là.
	# La personne escortée qui se défend y entre, elle : son tour est joué par
	# `_resolve_until_player`, qui ne rend jamais la main sur elle.
	ordre = _ordre_par_initiative(
		[j for j in joueurs if j.get("jouable", True) or j.get("se_defend")] + list(monstres))

	combat_id = f"combat:{uuid.uuid4().hex}"
	combat_doc = {
		"_id": combat_id,
		"type": "combat",
		"user_id": character["user_id"],
		"character_id": character["_id"],
		"status": "active",
		"tour": 1,
		"ordre_initiative": ordre,
		"acteur_courant_index": 0,
		"map_image": map_image,
		"zone_tags": zone_tags,
		# Lieu couvert : relu par les invocations (`invoquer`) ; recalculé à chaque étage.
		"couvert": couvert,
		"joueurs": joueurs,
		"monstres": monstres,
		"log": [{"tour": 1, "acteur": "Système", "kind": "sys", "texte": "Le combat commence !"}],
		"xp_gagnee": 0,
	}
	# On référence le lieu battle map (grille statique non dupliquée). `cells` est
	# résolu à la demande via get_combat_grid(). Repli = grille ouverte.
	# `nav` DOIT être inclus : le placement (_reachable_region) suit les mêmes règles que
	# le déplacement (_find_path, qui charge nav via get_combat_grid). Sans lui, une carte
	# scindée par des masques nav (ex. chemin2) ferait spawn un monstre dans une région
	# nav-séparée du joueur → injoignable malgré la garantie de _place_actors.
	if battle_map:
		combat_doc["battle_map_id"] = battle_map["_id"]
		grid = {"dims": battle_map["dimensions"], "cells": battle_map["cells"],
				"nav": battle_map.get("nav", {})}
	else:
		grid = _open_grid()
		combat_doc["grid_dims"] = grid["dims"]
	# Formation du panneau 👥 (compagnons, montures, guide présents), FIGÉE sur le doc : les
	# étages suivants d'un donjon la relisent. Clé absente sans formation (placement d'avant).
	positions = formation_util.formation_de(
		character, [d["_id"] for d in list(compagnons or []) + list(montures or []) if d.get("_id")])
	if positions:
		combat_doc["formation"] = positions
	_place_actors(combat_doc, grid, point_apparition)
	if etages is not None:
		combat_doc["etages"] = etages
		_entrer_en_furtivite(combat_doc, furtivite_groupe)
	# PIÈGES de la carte (tag `pieges_<q>_<d>`) : après le placement ET les passages, pour
	# rester loin des cases de départ et ne jamais couvrir une sortie.
	_poser_pieges(combat_doc, battle_map, grid, point_apparition, deja_poses=pieges_du_lieu)
	installer_tresor(combat_doc, tresor, grid, point_apparition)
	# Auras posées dès le placement : les alliés côte à côte en profitent dès le tour 1.
	_recalculer_auras(combat_doc, grid)
	return combat_doc


def _ordre_par_initiative(acteurs: list) -> list:
	"""Ids des acteurs, meilleure initiative en tête (tri stable : à égalité, l'ordre de la
	liste — donc le camp du joueur, listé d'abord — l'emporte)."""
	return [a["id"] for a in sorted(acteurs, key=lambda a: a.get("initiative", 0), reverse=True)]


def _entrer_en_furtivite(combat_doc: dict, bonus_par_perso: dict | None = None) -> None:
	"""Donjon à étages : TOUT le groupe entre dans l'étage furtif — montures et personnes
	escortées comprises (visibles, elles attireraient tous les monstres sur le groupe). Le
	bonus passif de chaque membre (`competences.furtivite_passive`, calculé par l'appelant)
	est indexé par `character_id`. Les monstres de l'étage n'ont encore repéré personne."""
	bonus_par_perso = bonus_par_perso or {}
	for j in combat_doc["joueurs"]:
		j["furtif"] = True
		j["furtivite_bonus"] = int(bonus_par_perso.get(j.get("character_id"), 0) or 0)
	for m in combat_doc["monstres"]:
		_oublier_detection(m)
		# Entrée dans l'étage : la 1re ombre que ces monstres voient (gratuite).
		_compter_ombre(m)


# ── Helpers internes ────────────────────────────────────────────────────────

def _get_joueur(combat_doc: dict, actor_id: str) -> dict | None:
	for j in combat_doc["joueurs"]:
		if j["id"] == actor_id:
			return j
	return None


def _get_monstre(combat_doc: dict, actor_id: str) -> dict | None:
	for m in combat_doc["monstres"]:
		if m["id"] == actor_id:
			return m
	return None


def _hit_threshold(attaquant_cc: int, defenseur_ag: int) -> int:
	"""Seuil de réussite sur un d100 (jet <= seuil = touché).

	Jet sous CC, difficulté = Ag du défenseur : seuil = 50 + CC - Ag.
	Donc CC == Ag → 50 %. Clampé à [5, 95] pour garder toujours une marge.
	"""
	return max(5, min(95, 50 + attaquant_cc - defenseur_ag))


def _defense_physique(defenseur: dict) -> int:
	"""Difficulté défensive contre un jet PHYSIQUE (cc/cd) : Ag + esquive.

	SOURCE UNIQUE des trois sites qui résolvent un jet martial — attaque d'arme
	(`_do_attack_on`), compétence à `jet` cc/cd, et sort de contact à `jet` cc/cd. Les
	compétences ne lisaient que l'Ag : un buff d'esquive sur la cible y était ignoré,
	alors qu'il comptait face à une arme. La magie, elle, ne passe jamais par ici — elle
	se résout sur la pm_def, où l'esquive n'a rien à faire.
	"""
	return int(defenseur.get("ag", 0) or 0) + int(defenseur.get("esquive", 0) or 0)


def _profil_emprunte(joueur: dict, competence: dict) -> dict | None:
	"""Profil d'attaque dont une compétence EMPRUNTE les dés et la portée — SOURCE UNIQUE
	de `_degats_competence` et `_portee_competence`, pour qu'ils ne divergent jamais.

	Une frappe MARTIALE à dés est un coup PORTÉ AVEC l'arme :
	- `jet: "cc"` → le profil `cac` (repli mains nues de `_profil_attaque`) ;
	- `jet: "cd"` → le profil `tir`, sinon `jet` (arme de lancer), pris STRICTEMENT dans
	  `attaque_profils`. ⚠️ Jamais le repli `cac` : `degats_cd` somme les dés de TOUTES les
	  armes équipées (`_format_damage`), un porteur d'épée sans arc tirerait avec l'épée.
	  Aucune arme à distance ⇒ `None` : la compétence garde ses seuls dés.
	⚠️ `magique` n'emprunte jamais rien : une frappe magique ne se négocie pas au poids de
	la hache. Une compétence SANS dés (entrave, cri, soin `cible: "allie"` — que
	`normaliser_competence` met en `cc` PAR DÉFAUT) non plus.
	"""
	comp = competence or {}
	if not (comp.get("effets") or {}).get("degats"):
		return None
	jet = comp.get("jet", "cc")
	# EXIGENCE D'ARME : l'emprunt suit l'arme qui la remplit — « Couteaux de lancer » prend
	# le couteau même avec un arc en main. Mode non désigné (bouclier, mains nues), aucune
	# exigence ou snapshot d'avant ⇒ règle ci-dessous, inchangée.
	if jet in ("cc", "cd"):
		mode = exigence_arme.mode_emprunte(comp.get("arme"), joueur.get("armes_portees"))
		if mode == "cac":
			return _profil_attaque(joueur, "cac")
		if mode:
			profil = next((a for a in joueur.get("attaque_profils") or []
						   if a.get("mode") == mode), None)
			if profil is not None:
				return profil
	if jet == "cc":
		return _profil_attaque(joueur, "cac")
	if jet == "cd":
		attaques = joueur.get("attaque_profils") or []
		for mode in ("tir", "jet"):
			profil = next((a for a in attaques if a.get("mode") == mode), None)
			if profil is not None:
				return profil
	return None


def _degats_competence(joueur: dict, competence: dict, effets: dict) -> str:
	"""Notation de dégâts d'une compétence — SOURCE UNIQUE.

	Une frappe MARTIALE (`jet: "cc"` ou `"cd"`) est un coup PORTÉ AVEC l'arme, pas un effet
	à côté : elle AJOUTE les dégâts du profil emprunté (`_profil_emprunte`) à ses propres
	dés — `degats_cc` au contact et pour une arme de lancer, `degats_cd` pour un arc. Sans
	quoi une active coûtant 1 action ET des PM frappait moins fort qu'une attaque ordinaire
	gratuite.

	⚠️ Une compétence SANS dés (pur debuff : entrave, cri de guerre) reste sans dés — sinon
	une prise qui ne blesse pas deviendrait une attaque.
	⚠️ Snapshot sans la clé de dégâts du profil (combat déjà en base) ⇒ la compétence garde
	ses seuls dés : aucune migration.
	"""
	base = (effets or {}).get("degats", "")
	profil = _profil_emprunte(joueur, dict(competence or {}, effets=effets))
	if not base or profil is None:
		return base
	# Deux armes de mêlée : les dés de la compétence passent par la main droite (premier
	# coup) ; la seconde arme frappe ensuite à part (`coups_seconde_arme_competence`).
	if profil.get("coups"):
		return concat_degats(coups_du_profil(joueur, profil)[0][2], base)
	return concat_degats(joueur.get(profil.get("degats", "degats_cc"), ""), base)


def coups_seconde_arme_competence(joueur: dict, competence: dict, effets: dict) -> list:
	"""Coups de la SECONDE arme (et suivantes) qui accompagnent une frappe martiale de
	compétence à deux armes — SOURCE UNIQUE du moteur et du simulateur.

	`[(sous_profil, skill, notation)]` tirés de `coups_du_profil` après le premier : ni les
	dés ni les effets de la compétence (déjà portés par la main droite), la part de Force
	retirée et le malus de seconde arme. Vide hors deux armes ou sans profil emprunté (pur
	debuff, compétence magique, tir)."""
	if not (effets or {}).get("degats"):
		return []
	profil = _profil_emprunte(joueur, dict(competence or {}, effets=effets))
	if profil is None or len(profil.get("coups") or []) < 2:
		return []
	return coups_du_profil(joueur, profil)[1:]


def _coups_seconde_arme(combat_doc: dict, joueur: dict, monstre: dict, competence: dict,
						effets: dict, furtif: bool) -> tuple:
	"""Joue sur la cible DÉSIGNÉE les coups de la seconde arme d'une compétence à deux armes
	(cf. `coups_seconde_arme_competence`), mêmes règles que l'action `attaquer` : un coup
	hors d'allonge est sauté, rien ne part sur une cible abattue. Rend `(résultats, fumble)` ;
	le décompte (action, fumble, victoire) reste au lancement."""
	resultats, fumble = [], False
	for sous, skill, notation in coups_seconde_arme_competence(joueur, competence, effets):
		if not monstre.get("vivant", True) or monstre.get("currentPV", 0) <= 0:
			break
		if (joueur.get("pos") and monstre.get("pos")
				and _cheby(joueur, monstre) > int(sous.get("portee", 1) or 1)):
			continue
		r, j = _frapper_monstre_coup(combat_doc, joueur, monstre, sous, skill, notation, furtif)
		resultats.append(r)
		fumble = fumble or bool(j.get("fumble"))
	return resultats, fumble


def _portee_competence(joueur: dict, competence: dict) -> tuple:
	"""Portée EFFECTIVE d'une compétence et son caractère « à distance » — SOURCE UNIQUE.

	Même porte que `_degats_competence` (`_profil_emprunte`), et pour la même raison : une
	frappe martiale à dés est un coup PORTÉ AVEC l'arme. Elle en emprunte les dés — et donc
	aussi la PORTÉE : une arme d'hast frappe à 2 cases par `attaquer`, la compétence portée
	par cette même hallebarde aussi ; un tir de compétence porte aussi loin que l'arc.

	⚠️ `max` et NON un remplacement : une portée écrite par l'auteur n'est jamais rabaissée par
	l'arme en main.
	⚠️ Rien d'emprunté ⇒ allonge 1 : un pur debuff de contact, un soin `cible: "allie"`, une
	compétence `magique`, une `cd` sans arme à distance.
	⚠️ **Le drapeau `ranged` est le vrai piège.** Au contact, il se mesure à l'allonge — on
	est « à distance » quand on frappe AU-DELÀ de ce que l'arme atteint : hériter des 2 cases
	d'une hast ne doit pas rendre la compétence INTERDITE en mêlée. Emprunté à un arc ou à une
	arme de lancer, il suit le profil (`ranged: True`) : un tir reste un tir, interdit engagé
	et soumis à la ligne de vue, comme `attaquer` en mode tir. À allonge 1 la formule se
	réduit exactement à `portee > 1` : comportement d'avant pour tout le reste.
	⚠️ Snapshot sans `attaque_profils` (combat déjà en base) ⇒ mains nues au contact, rien à
	distance : aucune migration.
	"""
	comp = competence or {}
	portee = max(1, int(portee_effective(comp, caracts_effectives(joueur)) or 1))
	profil = _profil_emprunte(joueur, comp)
	# Deux armes de mêlée : l'allonge est celle de la main droite, qui porte le coup.
	porteur = ((profil.get("coups") or [profil])[0]) if profil else None
	allonge = max(1, int(porteur.get("portee", 1) or 1)) if porteur else 1
	portee = max(portee, allonge)
	return portee, portee > allonge or bool(profil and profil.get("ranged"))


def _magic_hit_threshold(toucher_magique: int, cible_pm_def: int) -> int:
	"""Seuil de réussite d'un sort offensif sur d100 (miroir de _hit_threshold) :
	50 + toucher magique − défense magique de la cible, clampé [5, 95]. La défense
	magique remplace l'esquive (Ag) ET l'armure : les dégâts d'un sort qui touche ne
	sont PAS réduits par les PA (l'armure physique n'arrête pas la magie)."""
	return max(5, min(95, 50 + toucher_magique - cible_pm_def))


def _seuils_critiques(attaquant: dict, defenseur: dict, arme: dict | None = None) -> tuple:
	"""Fenêtres de critique d'un jet d100 offensif, glissées par l'écart de Chance.

	delta = Ch attaquant − Ch cible, divisé par CRIT_CHANCE_DIVISEUR : la chance élargit
	la réussite critique ET repousse l'échec critique, symétriquement. Les deux world-vars
	génériques restent des garde-fous — un jet ≤ CRIT_REUSSITE_MAX est TOUJOURS une réussite
	critique, un jet ≥ CRIT_ECHEC_MIN toujours un échec —, donc le glissement ne peut que
	jouer en faveur du plus chanceux. Renvoie (seuil_reussite, seuil_echec).

	Snapshot sans `ch` (combat créé avant la feature) → delta 0 = fenêtres de base.

	`arme` = profil de l'arme qui frappe : son `bonus_crit` élargit la seule réussite critique,
	APRÈS le jeu de la Chance, sans jamais mordre sur l'échec critique.
	"""
	ok, ko = _seuils_de_chance(attaquant, defenseur)
	bonus = max(0, _eff_int((arme or {}).get("bonus_crit")))
	return (max(ok, min(ok + bonus, ko - 1)) if bonus else ok), ko


def _seuils_de_chance(attaquant: dict, defenseur: dict) -> tuple:
	"""Fenêtres `(réussite, échec)` de la seule Chance (cf. `_seuils_critiques`)."""
	base_ok = int(character_stats.CRIT_REUSSITE_MAX)
	base_ko = int(character_stats.CRIT_ECHEC_MIN)
	div = int(character_stats.CRIT_CHANCE_DIVISEUR)
	if div <= 0:
		return base_ok, base_ko          # mécanique désactivée
	glissement = (attaquant.get("ch", 0) - defenseur.get("ch", 0)) // div
	return max(base_ok, base_ok + glissement), min(base_ko, base_ko + glissement)


def _attaque_furtive(attaquant: dict, defenseur: dict) -> bool:
	"""Coup porté EN FURTIVITÉ : l'attaquant est furtif ET cette cible ne l'a pas repéré
	(même test que la chasse des monstres)."""
	return bool(attaquant.get("furtif")) and not defenseur.get("detecte")


def libelle_sournois(jet: dict) -> str:
	"""Libellé de journal d'un critique dû à la FURTIVITÉ, "" sinon : le critique
	automatique d'un coup furtif qui touche (×2) est une « ATTAQUE SOURNOISE », une vraie
	réussite critique en furtivité (×4) une « ATTAQUE SOURNOISE CRITIQUE »."""
	if not (jet.get("furtif") and jet.get("critique")):
		return ""
	return "ATTAQUE SOURNOISE CRITIQUE" if jet.get("mult_degats", 0) >= 4 else "ATTAQUE SOURNOISE"


def mult_critique(arme: dict | None, furtif: bool = False):
	"""Multiplicateur d'une vraie réussite critique : ×2 (×4 en furtivité) + la puissance de
	l'arme. Entier sans elle, comme avant."""
	base = 4 if furtif else 2
	pct = max(0, _eff_int((arme or {}).get("bonus_crit_degats")))
	return base + pct / 100 if pct else base


def _resoudre_jet(attaquant: dict, defenseur: dict, seuil: int, furtif: bool = False,
				  arme: dict | None = None) -> dict:
	"""Un jet d100 offensif : {roll, seuil, touche, critique, fumble, mult_degats, furtif}.

	Le critique PRIME sur le seuil de toucher : une réussite critique touche même si le
	seuil était raté, un échec critique rate même si le seuil passait. Si un réglage
	extrême faisait se croiser les deux fenêtres, la réussite l'emporte (ordre des tests).

	`furtif` (cf. `_attaque_furtive`, passé EXPLICITEMENT par les seuls sites offensifs du
	camp du joueur) : le jet reste fait — raté et échec critique possibles —, mais un coup
	qui TOUCHE devient un critique automatique (×2), et une vraie réussite critique fait ×4.

	`arme` = profil de l'arme qui frappe (`CLES_CRITIQUE`) : `bonus_crit` élargit la fenêtre,
	`bonus_crit_degats` ajoute au multiplicateur — sur une VRAIE réussite critique seulement,
	jamais sur le critique automatique d'un coup furtif ou d'une cible endormie.
	"""
	crit_ok, crit_ko = _seuils_critiques(attaquant, defenseur, arme)
	roll = random.randint(1, 100)
	if _endormi(defenseur):
		# ENDORMI (état mental `sommeil`) : tout coup touche, et critique — le jet ne sert
		# plus qu'au journal ; le coup le réveillera (`_rompre_fascination`).
		return {"roll": roll, "seuil": seuil, "touche": True, "critique": True,
				"fumble": False, "mult_degats": 4 if furtif else 2, "furtif": furtif}
	if roll <= crit_ok:
		return {"roll": roll, "seuil": seuil, "touche": True,
				"critique": True, "fumble": False, "mult_degats": mult_critique(arme, furtif),
				"furtif": furtif}
	if roll >= crit_ko:
		return {"roll": roll, "seuil": seuil, "touche": False,
				"critique": False, "fumble": True, "mult_degats": 1, "furtif": furtif}
	touche = roll <= seuil
	critique = touche and furtif
	return {"roll": roll, "seuil": seuil, "touche": touche,
			"critique": critique, "fumble": False, "mult_degats": 2 if critique else 1,
			"furtif": furtif}


def _appliquer_fumble(combat_doc: dict, acteur: dict) -> None:
	"""Échec critique : coûte une action de plus que celle déjà dépensée.

	S'il n'en reste aucune (le fumble était la dernière action du tour), la pénalité est
	REPORTÉE au tour suivant via `dette_actions` — sans ce report, le clamp `max(0, …)`
	de _refresh_actions l'avalerait silencieusement. À appeler APRÈS l'incrément du
	compteur d'action et son _refresh_actions, sinon actions_restantes est périmé.
	"""
	if acteur.get("actions_restantes", 0) > 0:
		acteur["penalites"] = acteur.get("penalites", 0) + 1
		_refresh_actions(acteur)
		texte = f"{acteur['nom']} perd pied : une action de perdue !"
	else:
		acteur["dette_actions"] = acteur.get("dette_actions", 0) + 1
		texte = f"{acteur['nom']} perd pied : il entamera son prochain tour avec une action de moins !"
	combat_doc["log"].append({
		"tour": combat_doc["tour"],
		"acteur": acteur["nom"],
		"kind": "sys",
		"texte": texte,
	})


def passage_franchissable(combat_doc: dict, passage: dict) -> bool:
	"""Le groupe peut-il emprunter ce passage ? Un combattant debout — principal OU
	compagnon — doit être SUR sa case, et tous les autres former avec lui une FILE continue :
	chacun adjacent (Chebyshev ≤ 1, entre emprises) à un autre, de proche en proche depuis
	cette tête — un groupe de 7 peut s'étirer sur 7 cases, diagonale comprise. Montures,
	personnes escortées, invocations et membres à terre (principal compris) suivent sans
	condition. Le groupe change d'étage ENSEMBLE : personne ne fouille l'étage pendant qu'un
	autre attend à l'escalier (cf. `test_un_compagnon_sur_le_passage_ne_part_pas_sans_le_principal`).

	⚠️ Surtout pas « tous à une case du passage » : au fond d'un couloir d'une case de large,
	le passage n'a qu'UNE voisine praticable, et un groupe de trois y restait enfermé pour
	toujours (on ne fuit pas un donjon) — cf. `test_un_couloir_en_cul_de_sac_se_franchit_en_file`."""
	pos = passage.get("pos") or {}
	x, y = pos.get("x"), pos.get("y")
	if x is None or y is None:
		return False
	combattants = _combattants_vivants(combat_doc)
	tete = next((j for j in combattants if jetons.couvre(j, x, y)), None)
	if tete is None:
		return False
	relies, frontiere = [tete], [tete]
	restants = [j for j in combattants if j is not tete]
	while frontiere and restants:
		courant = frontiere.pop()
		voisins = [j for j in restants if _cheby(courant, j) <= 1]
		restants = [j for j in restants if _cheby(courant, j) > 1]
		relies.extend(voisins)
		frontiere.extend(voisins)
	return not restants


def annoter_passages(combat_doc: dict) -> dict:
	"""Pose `franchissable` sur chaque passage d'un donjon à étages, pour le client (qui ne
	recalcule jamais la règle). Recalculé à chaque réponse, jamais lu par le serveur."""
	for p in (combat_doc.get("etages") or {}).get("passages") or []:
		p["franchissable"] = passage_franchissable(combat_doc, p)
	return combat_doc


def _monstres_de_l_expedition(combat_doc: dict) -> list:
	"""Tous les monstres affrontés : ceux des étages quittés (archivés) puis ceux de l'étage
	courant. C'est la liste des kills, de l'XP et du bestiaire d'un donjon à étages."""
	archives = list((combat_doc.get("etages") or {}).get("archives") or [])
	return archives + list(combat_doc.get("monstres") or [])


def _etage_nettoye(combat_doc: dict) -> bool:
	"""Plus aucun ennemi vivant à l'étage courant."""
	return all(not m.get("vivant", True) for m in combat_doc.get("monstres") or [])


def butin_d_etage(combat_doc: dict) -> list:
	"""Butin de l'étage courant à répartir en le quittant : `[{monstre_id, cle, item_id, nom,
	poids}]` — carcasses (celles déjà ramassées en combat exclues) et objets équipés des
	humanoïdes, une ligne chacun (cf. `_butin_du_monstre`).

	⚠️ Poids tirés UNE fois et mémorisés sur `etages.butin_etage` (clé = l'étage) : l'overlay
	peut être fermé puis rouvert, un nouveau tirage à chaque ouverture laisserait le joueur
	relancer le dé jusqu'à obtenir la carcasse légère."""
	etages = combat_doc["etages"]
	memo = etages.get("butin_etage") or {}
	if memo.get("etage") != etages.get("etage"):
		dispo = []
		for m in combat_doc.get("monstres") or []:
			if m.get("vivant", True):
				continue
			dispo.extend(_butin_du_monstre(m))
		_signer_butin(dispo, combat_doc)
		memo = {"etage": etages.get("etage"), "dispo": dispo}
		etages["butin_etage"] = memo
	# `loote` (ramassage en combat) ne retire que la CARCASSE ; les objets restent proposés.
	loote = {m["id"] for m in combat_doc.get("monstres") or [] if m.get("loote")}
	return [d for d in memo.get("dispo") or []
			if d.get("slot") or d.get("monstre_id") not in loote]


def _position_attente(inventaire: list, entree: dict) -> int | None:
	"""Position ACTUELLE du contenant d'une entrée `butin_contenants` : par son rang parmi ses
	homonymes (`rang`), jamais par la position notée à l'attribution — un piège posé, un remède
	bu ou un composant payé en cours de descente retire un objet du sac (sauvé aussitôt) et
	décale tout ce qui suit. Entrée sans `rang` (écrite avant lui) : ancienne adresse."""
	return contenants_util.position_par_rang(inventaire or [], entree.get("item_id"),
											 entree.get("rang"), entree.get("index"))


def butin_contenant_en_attente(snap: dict, inventaire: list) -> dict:
	"""kg promis à chaque contenant par un butin d'étage pas encore versé (`butin_contenants`
	du snapshot), clé = sa position dans `inventaire`, le sac du membre RELU."""
	out: dict = {}
	for e in (snap or {}).get("butin_contenants") or []:
		pos = _position_attente(inventaire, e)
		if pos is None:
			continue
		out[pos] = round(out.get(pos, 0)
						 + sum(float((r or {}).get("poids") or 0) for r in e.get("refs") or []), 2)
	return out


def verser_butin_contenants(snap: dict, doc: dict) -> list:
	"""Range dans leur contenant les lignes de butin d'étage qui lui ont été attribuées.
	Contenant introuvable ⇒ la réf part au sac, comme `butin_ramasse` : rien ne se perd.
	Capacité REVÉRIFIÉE (filet : l'attribution l'a déjà validée) : ce qui ne tient plus est
	RENVOYÉ en `(item_id du contenant, réf)` — cf. `_excedent_au_sol`. Mute sans sauver."""
	excedent = []
	for e in (snap or {}).get("butin_contenants") or []:
		pos = _position_attente(doc.get("inventaire") or [], e)
		for ref in e.get("refs") or []:
			if pos is None:
				doc.setdefault("inventaire", []).append(ref)
				continue
			ok, _r, _c = contenants_util.deposer(doc, pos, e.get("item_id"), ref, get_doc)
			if not ok:
				excedent.append((e.get("item_id"), ref))
	return excedent


def _excedent_au_sol(combat_doc: dict, snap: dict, excedent: list) -> list:
	"""Annonce l'excédent d'un contenant plein : une phrase par contenant dans
	`combat_doc["excedent_au_sol"]` (relayée par le client jusqu'au toast de /play, patron
	`butin_sol_notif`). Renvoie les réfs, à poser au sol du principal. Mute sans sauver."""
	par_contenant: dict = {}
	for iid, ref in excedent or []:
		par_contenant.setdefault(iid, []).append(ref)
	annonces = combat_doc.setdefault("excedent_au_sol", []) if par_contenant else []
	for iid, refs in par_contenant.items():
		contenant = (get_doc(iid) or {}).get("nom") or "Le contenant"
		objets = ", ".join((get_doc(item_ref_id(r)) or {}).get("nom") or "un objet" for r in refs)
		verbe = "tombe" if len(refs) == 1 else "tombent"
		annonces.append(f"🫳 {contenant} de {(snap or {}).get('nom') or '?'} est plein : {objets} "
						f"{verbe} au sol — tout disparaît au premier pas.")
	return [ref for _iid, ref in excedent or []]


def _poser_au_sol(character: dict, refs: list) -> None:
	"""Pose `refs` au sol (transitoire, §6) du personnage principal. Mute sans sauver."""
	if refs:
		character["objets_au_sol"] = list(character.get("objets_au_sol") or []) + list(refs)


def _vers_le_sol(character: dict, au_sol: list | None, refs: list) -> None:
	"""`au_sol` (liste d'attente de `finalize_combat`, posée APRÈS la remontée d'un donjon qui
	vide le sol) si fournie, sinon le sol du principal tout de suite."""
	if au_sol is not None:
		au_sol.extend(refs)
	else:
		_poser_au_sol(character, refs)


def _repartir_butin_d_etage(combat_doc: dict, dispo: list, attributions: list) -> str | None:
	"""Met les carcasses attribuées dans le `butin_ramasse` de leur bénéficiaire — celui que
	`_finalize_membre` verse au sac quelle que soit l'issue. Ce que personne n'emporte reste à
	l'étage. Refus GLOBAL (rien n'est pris) si un bénéficiaire est hors du groupe ou
	surchargé : miroir de `/collect`, charge lue sur le SNAPSHOT. Renvoie l'erreur ou None."""
	par_cle = {cle_butin(d): d for d in dispo}
	# Mêmes bénéficiaires que `/collect` : ni monture morte, ni personne escortée.
	membres = {j["character_id"]: j for j in combat_doc["joueurs"]
			   if j.get("character_id") and not j.get("morte") and not j.get("est_protege")}
	par_benef: dict = {}
	# CONTENANT d'un bénéficiaire (utils/contenants.py) : clé (cid, index, item_id). Le doc
	# du membre est lu pour localiser le contenant ; la ligne attend sur le snapshot
	# (`butin_contenants`) que `_finalize_membre` la range — sans charger le sac.
	par_contenant: dict = {}
	for a in attributions or []:
		cle, cid = a.get("cle") or a.get("monstre_id"), a.get("beneficiaire_id")
		if cle not in par_cle:
			continue
		if cid not in membres:
			return "Bénéficiaire hors du groupe de combat."
		if a.get("contenant_index") is not None or a.get("contenant_item_id"):
			par_contenant.setdefault((cid, a.get("contenant_index"), a.get("contenant_item_id")), []).append(cle)
		else:
			par_benef.setdefault(cid, []).append(cle)
	for cid, cles in par_benef.items():
		j = membres[cid]
		if j.get("charge", 0) + sum(par_cle[c]["poids"] for c in cles) > j.get("charge_max", 0) + 1e-6:
			return f"Charge maximale dépassée pour {j.get('nom', 'ce personnage')}."
	vers_contenant: dict = {}
	docs_membres: dict = {}
	for (cid, idx_c, iid_c), cles in par_contenant.items():
		doc = docs_membres.setdefault(cid, get_doc(cid) or {})
		pos, _doc_c = contenants_util.contenant_de(doc, idx_c, iid_c, get_doc)
		if pos is None:
			return "Contenant introuvable dans ce sac."
		vers_contenant.setdefault((cid, pos), []).extend(cles)
	for (cid, pos), cles in vers_contenant.items():
		ref_c = docs_membres[cid]["inventaire"][pos]
		refs = [ref_de_butin(par_cle[c]) for c in cles]
		ok, raison = contenants_util.peut_recevoir(
			ref_c, get_doc(item_ref_id(ref_c)), refs, get_doc,
			deja_kg=butin_contenant_en_attente(membres[cid], docs_membres[cid]["inventaire"]).get(pos, 0))
		if not ok:
			return raison
	monstres = {m["id"]: m for m in combat_doc.get("monstres") or []}
	for (cid, pos), cles in vers_contenant.items():
		j = membres[cid]
		inv = docs_membres[cid]["inventaire"]
		iid = item_ref_id(inv[pos])
		entree = next((e for e in j.setdefault("butin_contenants", [])
					   if _position_attente(inv, e) == pos), None)
		if entree is None:
			# `rang` : adresse stable du contenant (cf. `_position_attente`) ; `index` informatif.
			entree = {"index": pos, "item_id": iid, "rang": contenants_util.rang_homonyme(inv, pos),
					  "refs": []}
			j["butin_contenants"].append(entree)
		for cle in cles:
			d = par_cle[cle]
			if not d.get("slot"):
				_ensure_loot_item((monstres.get(d.get("monstre_id")) or {}).get("espece_id", ""),
								  (monstres.get(d.get("monstre_id")) or {}).get("nom", ""))
				(monstres.get(d.get("monstre_id")) or {})["loote"] = True
			entree["refs"].append(ref_de_butin(d))
			combat_doc["log"].append({
				"tour": combat_doc["tour"],
				"acteur": j.get("nom", ""),
				"kind": "sys",
				"texte": f"{j.get('nom', '')} range {d.get('nom', 'une carcasse')} dans un contenant.",
			})
	for cid, cles in par_benef.items():
		j = membres[cid]
		for cle in cles:
			d = par_cle[cle]
			monstre = monstres.get(d.get("monstre_id")) or {}
			if d.get("slot"):
				# Objet équipé : pas de `loote`, qui ne marque que la carcasse.
				item = get_doc(d["item_id"])
			else:
				item = _ensure_loot_item(monstre.get("espece_id", ""), monstre.get("nom", ""))
				monstre["loote"] = True
			j.setdefault("butin_ramasse", []).append(ref_de_butin(d))
			j["charge"] = round(j.get("charge", 0) + d["poids"], 2)
			_ajuster_charge_magique(j, d["poids"], charge_magie.coefficient_item(item or {}))
			combat_doc["log"].append({
				"tour": combat_doc["tour"],
				"acteur": j.get("nom", ""),
				"kind": "sys",
				"texte": f"{j.get('nom', '')} emporte {d.get('nom', 'une carcasse')}.",
			})
		_recompute_player_deplacement(j)
	combat_doc["etages"].pop("butin_etage", None)
	return None


def _sortir_du_donjon(combat_doc: dict, passage: dict) -> None:
	"""Remontée à la surface : la SEULE victoire d'un donjon à étages. L'XP est celle de
	toute la descente ; `sortie` est appliquée au personnage par `finalize_combat`, dans la
	même sauvegarde que l'XP (même garde d'idempotence)."""
	xp = sum(int(m.get("xp_reward", 0) or 0)
			 for m in _monstres_de_l_expedition(combat_doc) if not m.get("vivant", True))
	combat_doc["xp_gagnee"] = xp
	combat_doc["status"] = "victoire"
	combat_doc["sortie"] = {"lieu": passage.get("vers_lieu"),
							"pos": dict(passage.get("vers_pos") or {})}
	combat_doc["log"].append({
		"tour": combat_doc["tour"],
		"acteur": "Système",
		"kind": "sys",
		"texte": f"Le groupe remonte à l'air libre. {xp} XP gagnés.",
	})


def changer_d_etage(combat_doc: dict, lieu_doc: dict, point_apparition: dict,
					monstres: list, passages: list, bonus_par_perso: dict | None = None,
					tresor: dict | None = None) -> None:
	"""Le même combat passe à l'étage `lieu_doc`. Mute sans sauvegarder.

	Conservé : les joueurs (PV, PM, effets, sorts maintenus, butin ramassé), le compteur de
	tours, le journal. Remplacé : la carte, les monstres (ceux de l'étage quitté sont
	archivés pour l'XP et les quêtes ; leurs carcasses restent en bas), les passages.
	Le groupe réapparaît au point fixe, furtif, et un ordre d'initiative neuf commence.
	`tresor` : trésor de l'étage atteint s'il n'y a pas encore été tiré (sinon ignoré)."""
	etages = combat_doc["etages"]
	_ranger_tresor(combat_doc)
	etages.setdefault("archives", []).extend(combat_doc.get("monstres") or [])
	# Ids renumérotés à la suite de TOUS les monstres déjà vus : le journal garde les lignes
	# des étages passés, et deux `monstre_0` y désigneraient deux bêtes différentes.
	depart = len(etages["archives"])
	for i, m in enumerate(monstres):
		m["id"] = f"monstre_{depart + i}"
	preparer_monstres(monstres)
	combat_doc["monstres"] = monstres
	combat_doc["battle_map_id"] = lieu_doc["_id"]
	combat_doc.pop("grid_dims", None)
	combat_doc.pop("murs", None)   # un mur dressé reste à l'étage quitté
	combat_doc["map_image"] = lieu_doc.get("image", "")
	combat_doc["zone_tags"] = list(lieu_doc.get("tags") or [])
	# Couvert ou non, étage par étage : un griffon entravé dans les catacombes retrouve ses
	# ailes en débouchant sur une salle à ciel ouvert (`_appliquer_couvert` est réversible).
	# AVANT l'ordre d'initiative ci-dessous, qui lit l'initiative recomposée.
	couvert = lieu_couvert(combat_doc["zone_tags"])
	combat_doc["couvert"] = couvert
	for acteur in list(combat_doc["joueurs"]) + monstres:
		_appliquer_couvert(acteur, couvert)
	etages["etage"] = lieu_doc["_id"]
	etages["passages"] = list(passages)
	grid = {"dims": lieu_doc["dimensions"], "cells": lieu_doc["cells"],
			"nav": lieu_doc.get("nav", {})}
	_place_actors(combat_doc, grid, point_apparition)
	# Pièges de l'étage atteint (ceux du précédent restent en bas, posés ou non).
	_poser_pieges(combat_doc, lieu_doc, grid, point_apparition)
	installer_tresor(combat_doc, tresor, grid, point_apparition)
	_entrer_en_furtivite(combat_doc, bonus_par_perso)
	joueurs_en_jeu = set(combat_doc["ordre_initiative"])
	combat_doc["ordre_initiative"] = _ordre_par_initiative(
		[j for j in combat_doc["joueurs"] if j["id"] in joueurs_en_jeu] + monstres)
	combat_doc["acteur_courant_index"] = 0
	combat_doc["log"].append({
		"tour": combat_doc["tour"],
		"acteur": "Système",
		"kind": "sys",
		"texte": f"Le groupe atteint {lieu_label(lieu_doc, lieu_doc['_id'])}.",
	})
	_recalculer_auras(combat_doc, grid)
	_resolve_until_player(combat_doc, grid, start_at_current=True)


def _flee_threshold(joueur_init: int, monstre_init_max: int) -> int:
	"""Seuil de fuite sur d100 : 50 + init joueur - meilleure init ennemie, clampé [5, 95]."""
	return max(5, min(95, 50 + joueur_init - monstre_init_max))


def _check_victory(combat_doc: dict) -> None:
	# Donjon à étages : un étage vidé n'est PAS une fin — on n'en sort que par un passage
	# vers la surface (`_sortir_du_donjon`) ou par la défaite.
	if combat_doc.get("etages"):
		return
	if all(not m["vivant"] for m in combat_doc["monstres"]):
		xp = sum(m["xp_reward"] for m in combat_doc["monstres"])
		combat_doc["xp_gagnee"] = xp
		combat_doc["status"] = "victoire"
		combat_doc["log"].append({
			"tour": combat_doc["tour"],
			"acteur": "Système",
			"kind": "sys",
			"texte": f"Victoire ! {xp} XP gagnés.",
		})


def _poser_lien_vie(combat_doc: dict, lanceur: dict, protege: dict, sdoc: dict,
					effets: dict) -> None:
	"""Tisse un lien de vie entre le lanceur (PROTECTEUR) et l'allié désigné (PROTÉGÉ).

	Le bloc vit sur le PROTÉGÉ — c'est lui qui encaisse, donc lui que `_rediriger_lien_vie`
	interroge à chaque coup. Le lanceur, lui, porte la concentration qui le finance
	(cf. `_enregistrer_concentration`), et c'est par `source_id` que les deux se retrouvent
	quand le sort tombe.

	⚠️ Un lanceur ne se lie pas à lui-même : il encaisserait ce qu'il encaisse déjà, pour
	un entretien en PM. Le bloc est alors simplement ignoré.
	"""
	lien = (effets or {}).get("lien_vie")
	if not lien or not protege or protege is lanceur:
		return
	protege["lien_vie"] = {
		"protecteur_id": lanceur.get("id", ""),
		"protecteur_nom": lanceur.get("nom", "?"),
		"source_id": sdoc.get("id", ""),
		"part": int(lien.get("part", 0) or 0),
		"reduction": int(lien.get("reduction", 0) or 0),
	}
	combat_doc.setdefault("log", []).append(_avec_etat({
		"tour": int(combat_doc.get("tour", 0) or 0),
		"acteur": lanceur.get("nom", "?"),
		"kind": "sys",
		"texte": f"{lanceur.get('nom', '?')} tisse un lien de vie avec "
				 f"{protege.get('nom', '?')} : {lien.get('part', 0)} % des coups reçus "
				 f"lui reviendront.",
	}, lanceur))


def _verifier_saut(combat_doc: dict, sauteur: dict, effets: dict, dx, dy,
				   grid: dict) -> dict:
	"""Une destination de saut est-elle recevable ? `{}` si oui (ou si ce n'est pas un saut).

	SÉPARÉE de `_sauter` parce qu'elle est appelée DEUX fois : une première en tête de
	`_lancer_capacite`, AVANT le moindre débit de PM, et une seconde par `_sauter` lui-même.
	Sans la première, une case invalide coûtait le sort sans rien téléporter — alors que la
	règle du moteur est constante : un sort qui ne part pas ne se paie pas (cf.
	`_lancer_sur_allie`, « PM NON débités : le sort n'est jamais parti »).

	Ce qui n'est PAS vérifié fait tout l'intérêt du sort : ni `nav`, ni chemin praticable,
	ni ligne de vue. On franchit le mur, on ne le contourne pas.
	"""
	portee = max(0, int((effets or {}).get("saut", 0) or 0))
	if portee <= 0:
		return {}
	if not sauteur:
		return {"error": "Personne à téléporter."}
	if dx is None or dy is None:
		return {"error": "Aucune case de destination désignée."}
	nx, ny = int(dx), int(dy)
	dims, cells = grid["dims"], grid["cells"]
	if nx < 0 or nx >= dims["x"] or ny < 0 or ny >= dims["y"]:
		return {"error": "Hors de la zone."}
	# Portée mesurée d'EMPRISE à case, comme toutes les portées du moteur (`_cheby`) : une
	# grande créature saute depuis son bord le plus proche.
	if jetons.distance(sauteur, {"pos": {"x": nx, "y": ny}}) > portee:
		return {"error": "Destination hors de portée du saut."}

	# Emprise d'ARRIVÉE : une seule case pour un jeton ordinaire, le rectangle complet pour
	# une grande créature (cap courant — un saut ne fait pas pivoter la bête). Toutes doivent
	# être praticables ET libres. ⚠️ `exclude=sauteur` : il quitte ses propres cases, elles
	# ne doivent pas se bloquer elles-mêmes sur un saut court qui les recouvre.
	occupees = _occupied_set(combat_doc, exclude=sauteur)
	largeur, profondeur = jetons.dims_jeton(sauteur)
	w, h = jetons.dims_orientees(largeur, profondeur, jetons.cap_de(sauteur))
	# Cases HORS carte ignorées, centre dans la carte (bord de carte, utils/jetons.py).
	cases = jetons.cases_en_carte((nx, ny, w, h), _dans_carte(grid))
	if cases is None:
		return {"error": "Hors de la zone."}
	for cx, cy in cases:
		if not _walkable(cells, cx, cy, _can_fly(sauteur)):
			return {"error": "Terrain infranchissable à l'arrivée."}
		if (cx, cy) in occupees:
			return {"error": "Case occupée."}
	return {}


def _sauter(combat_doc: dict, lanceur: dict, sauteur: dict, effets: dict,
			dx, dy, grid: dict) -> dict:
	"""Téléporte `sauteur` sur la case (dx, dy) — coordonnées ABSOLUES. `{}` si pas un saut.

	« Le déplacement est instantané : les cases situées entre le départ et l'arrivée ne sont
	pas parcourues. » D'où ce qui n'est PAS vérifié, et qui fait tout l'intérêt du sort :
	ni `nav`, ni chemin praticable, ni ligne de vue. On franchit le mur, on ne le contourne
	pas. Restent la portée (Chebyshev depuis le sauteur), le terrain d'ARRIVÉE et la place.

	⚠️ `dx`/`dy` sont ici des coordonnées ABSOLUES, alors que la branche `deplacer` de
	`resolve_action` les clampe à [-1, 1] comme des deltas. Deux sémantiques sur un même
	champ, donc : c'est pourquoi seul `_sauter` les lit tels quels, et jamais l'inverse.
	⚠️ Journal : UNE seule entrée `move`, avec tout l'écart de `pos`. Le jeton glisse alors
	d'un trait sans parcourir les cases — la téléportation s'anime toute seule, sans une
	ligne de client (cf. `telluris-combat` § Révélation différée).
	⚠️ Un GRAND jeton doit tenir tout entier à l'arrivée, `cap` courant compris.
	"""
	if not (effets or {}).get("saut"):
		return {}
	erreur = _verifier_saut(combat_doc, sauteur, effets, dx, dy, grid)
	if erreur:
		return erreur

	nx, ny = int(dx), int(dy)
	ancienne = {"x": sauteur["pos"]["x"], "y": sauteur["pos"]["y"]}
	sauteur["pos"] = {"x": nx, "y": ny}
	combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
		"tour": int(combat_doc.get("tour", 0) or 0),
		"acteur": lanceur.get("nom", "?"),
		"kind": "move",
		"texte": f"{sauteur.get('nom', '?')} disparaît et reparaît en [{nx},{ny}].",
	}, "sort", sauteur.get("id", "")), sauteur))
	# Atterrir dans une zone persistante brûle, comme y entrer à pied.
	_bruler_zones(combat_doc, sauteur)
	_pieges_au_pas(combat_doc, sauteur)
	return {"saut": {"acteur_id": sauteur.get("id"), "de": ancienne,
					 "vers": {"x": nx, "y": ny}}}


def _verifier_echange(combat_doc: dict, lanceur: dict, allie: dict | None, grid: dict) -> dict:
	"""L'échange de place (`effets.echange`) entre le lanceur et la cible désignée — un ALLIÉ
	ou un ENNEMI (`allie` désigne alors le monstre) — est-il recevable ? `{}` si oui. Appelée en tête de `_lancer_capacite`, AVANT tout débit, puis
	par `_echanger` — même règle que le saut : une capacité qui ne part pas ne se paie pas.

	⚠️ Aucune DISTANCE ici : la portée de la capacité en décide (`_lancer_sur_allie`), le
	contenu fixe le contact. Restent les règles de la PERMUTATION, celles de l'échange d'un
	pas (`_echange_possible`) : chacun doit tenir sur la case de l'autre, vol compris.
	⚠️ 1x1 des deux côtés — une emprise de plusieurs cases ne tient pas dans une case — et
	aucun TIERS sur l'une des deux cases (le lanceur peut traverser une grande monture : les
	deux se superposeraient)."""
	if not allie or allie is lanceur:
		return {"error": "Personne avec qui échanger sa place."}
	if jetons.est_grand(lanceur) or jetons.est_grand(allie):
		return {"error": "Une grande créature ne peut pas échanger sa place."}
	if not _echange_possible(grid["cells"], lanceur, allie):
		return {"error": "L'un de vous ne tiendrait pas sur la case de l'autre."}
	cases = {(lanceur["pos"]["x"], lanceur["pos"]["y"]), (allie["pos"]["x"], allie["pos"]["y"])}
	tiers = [a for a in combat_doc["joueurs"] if a.get("currentPV", 0) > 0] + \
			[m for m in combat_doc["monstres"] if m.get("vivant")]
	for acteur in tiers:
		if acteur is lanceur or acteur is allie or not acteur.get("pos"):
			continue
		if any(jetons.couvre(acteur, x, y) for x, y in cases):
			return {"error": "La place est prise."}
	return {}


def _echanger(combat_doc: dict, lanceur: dict, allie: dict, grid: dict) -> dict:
	"""PERMUTE les cases du lanceur et de la cible désignée (allié OU ennemi).
	`{"echange": …}` ou `{"error": …}`.

	⚠️ Journal : UNE entrée `move` qui NOMME les deux corps (`_avec_etat`) — sans quoi l'un
	des jetons suivrait l'état final tout de suite et l'autre attendrait la révélation : ils
	ne glisseraient pas ensemble (même raison que l'échange d'un pas).
	⚠️ Arriver sur une zone persistante ou un piège a ses effets, pour chacun — comme y
	entrer à pied ou y atterrir d'un saut."""
	erreur = _verifier_echange(combat_doc, lanceur, allie, grid)
	if erreur:
		return erreur
	de_lanceur = dict(lanceur["pos"])
	de_allie = dict(allie["pos"])
	lanceur["pos"], allie["pos"] = dict(de_allie), dict(de_lanceur)
	combat_doc.setdefault("log", []).append(_avec_etat(_avec_vfx({
		"tour": int(combat_doc.get("tour", 0) or 0),
		"acteur": lanceur.get("nom", "?"),
		"kind": "move",
		"texte": f"{lanceur.get('nom', '?')} prend la place de {allie.get('nom', '?')}.",
	}, "sort", allie.get("id", "")), lanceur, allie))
	for acteur in (lanceur, allie):
		_bruler_zones(combat_doc, acteur)
		_pieges_au_pas(combat_doc, acteur)
	return {"echange": {"lanceur_id": lanceur.get("id"), "allie_id": allie.get("id"),
						"lanceur_vers": dict(lanceur["pos"]), "allie_vers": dict(allie["pos"])}}


def _rediriger_lien_vie(combat_doc: dict, defenseur: dict, dmg: int) -> tuple:
	"""Répartit un coup entre le protégé et son protecteur. N'APPLIQUE rien.

	Rend `(dégâts pour le défenseur, dégâts pour le protecteur, protecteur ou None)` ;
	l'appelant écrit les deux PV, de façon que la ligne de coup affiche déjà le bon total.

	« Le transfert ne crée pas de nouveaux dégâts : il déplace la perte de PV d'une cible
	vers une autre. » `reduction` est absorbée d'abord, `part` du reste part au protecteur —
	l'exemple du livre de règles (20 dégâts, part 50 %) donne bien 10 et 10.

	⚠️ Lien SANS protecteur valide (mort, à terre, ou disparu du combat) ⇒ comportement
	d'avant, à la lettre : le protégé encaisse tout. Un lien qui absorberait encore alors
	que son porteur est au sol protégerait gratuitement.
	⚠️ **Ce chokepoint n'est atteint que depuis `_do_attack_on` et `_bruler`** (zone
	persistante), seuls endroits où un acteur du camp du joueur perd des PV sous un coup. `_resoudre_coup_capacite` et
	`_frapper_monstre` ne frappent QUE des monstres, par construction — le jour où un
	monstre lancera un sort offensif par le premier, le lien de vie cessera de fonctionner
	en silence. Même angle mort au banc d'essai : `utils/simulateur` applique ses dégâts en
	parallèle, un duel 1 contre 1 n'ayant personne à protéger.
	"""
	lien = (defenseur or {}).get("lien_vie") or {}
	if not lien or dmg <= 0:
		return dmg, 0, None
	protecteur = next(
		(p for p in combat_doc.get("joueurs") or []
		 if p.get("id") == lien.get("protecteur_id") and p.get("currentPV", 0) > 0),
		None)
	if protecteur is None or protecteur is defenseur:
		return dmg, 0, None
	reduction = max(0, min(100, int(lien.get("reduction", 0) or 0)))
	part = max(0, min(100, int(lien.get("part", 0) or 0)))
	reduit = dmg - (dmg * reduction) // 100
	transfere = (reduit * part) // 100
	return reduit - transfere, transfere, (protecteur if transfere > 0 else None)


def _concentration_monstre(combat_doc: dict, monstre: dict, attaquant: dict, dmg: int) -> None:
	"""Un MONSTRE frappé et encore debout teste sa concentration, comme un lanceur du camp du
	joueur (`_tester_concentration`) : son incantation et ses sorts maintenus sont fragiles."""
	if dmg > 0 and monstre.get("currentPV", 0) > 0:
		_rompre_fascination(combat_doc, monstre)
		_tester_concentration(combat_doc, monstre, attaquant, dmg)


def _tester_concentration(combat_doc: dict, acteur: dict, attaquant: dict,
						  degats_subis: int) -> None:
	"""Un coup encaissé menace ce que l'acteur TIENT : son incantation et ses sorts maintenus.

	« Lorsqu'un lanceur subit une attaque pendant une incantation, il effectue un test de
	concentration. » Quatre issues, par objet tenu :
	  • réussite critique → rien ne bouge ;
	  • réussite         → ça tient, au prix d'une TRANCHE de PM (cf. sorts.pm_par_pa) ;
	  • échec            → l'incantation est perdue, ou le sort maintenu tombe ;
	  • échec critique   → idem, PLUS une action perdue (`_appliquer_fumble`).

	⚠️ **Un jet PAR objet tenu** — c'est le choix de conception retenu, à l'inverse de la
	règle des zones d'effet (un seul fumble possible, quel que soit le nombre de cibles).
	Ici la multiplication du risque est la contrepartie assumée d'entretenir plusieurs
	sorts à la fois : un mage qui en tient trois est trois fois plus exposé.
	⚠️ `_resoudre_jet` et non un `random` local : c'est lui qui fait que la CHANCE pilote
	les fenêtres de critique, celle du lanceur comme celle de qui le frappe.
	⚠️ Des PV dépensés volontairement (`effets.cout_pv`) n'atteignent JAMAIS ce test : ce
	sont un prix payé, pas un coup reçu.
	"""
	if not acteur.get("incantation") and not _concentrations(acteur):
		return
	seuil = seuil_concentration(acteur.get("vol", acteur.get("caracts_base", {}).get("Vol", 0)),
								degats_subis)

	def _issue():
		jet = _resoudre_jet(acteur, attaquant, seuil)
		if jet["critique"]:
			return "critique", jet
		if jet["fumble"]:
			return "fumble", jet
		return ("reussite" if jet["touche"] else "echec"), jet

	# 1. L'incantation en cours.
	inc = acteur.get("incantation")
	if inc:
		issue, _ = _issue()
		if issue == "reussite":
			penalite = min(_eff_int(acteur.get("currentPM")), pm_par_pa(inc.get("doc") or {}))
			acteur["currentPM"] = _eff_int(acteur.get("currentPM")) - penalite
			combat_doc.setdefault("log", []).append(_avec_etat({
				"tour": int(combat_doc.get("tour", 0) or 0),
				"acteur": acteur.get("nom", "?"),
				"kind": "sys",
				"texte": f"{acteur.get('nom', '?')} vacille mais tient son incantation "
						 f"(−{penalite} PM).",
			}, acteur))
		elif issue in ("echec", "fumble"):
			_rompre_incantation(combat_doc, acteur,
								f"{acteur.get('nom', '?')} perd le fil de son incantation !")
			if issue == "fumble":
				_appliquer_fumble(combat_doc, acteur)

	# 2. Chacun des sorts maintenus.
	for entree in list(_concentrations(acteur)):
		issue, _ = _issue()
		if issue == "critique":
			continue
		if issue == "reussite":
			# Tenir sous le coup coûte une fois l'entretien — au tarif de la CHARGE, comme
			# le prélèvement de début de tour : les deux sont le même geste (payer pour ne
			# pas lâcher), et les facturer différemment serait incompréhensible.
			penalite = min(_eff_int(acteur.get("currentPM")), _maintien_du(acteur, entree))
			acteur["currentPM"] = _eff_int(acteur.get("currentPM")) - penalite
			continue
		_rompre_concentration(
			combat_doc, acteur, entree,
			f"{entree.get('icon', '✨')} {entree.get('nom', 'Le sort')} se rompt sous le coup "
			f"({acteur.get('nom', '?')}).")
		if issue == "fumble":
			_appliquer_fumble(combat_doc, acteur)


def _traiter_ko(combat_doc: dict, defenseur: dict, attaquant: dict) -> None:
	"""Un corps vient de tomber à 0 PV : marqueurs, ligne de journal, défaite ou victoire.

	Extrait de `_do_attack_on`, qui ne pouvait abattre qu'UN acteur par coup. Le LIEN DE
	VIE en fait tomber potentiellement DEUX — le protégé et son protecteur — et les deux
	doivent suivre exactement la même cascade.

	⚠️ `est_joueur` est RECALCULÉ ici depuis la victime, jamais hérité du défenseur : un
	protecteur du camp du joueur passerait sinon par la branche « proie », qui le
	déclarerait mort-depçable et lui retirerait son XP.
	⚠️ Les marqueurs (`morte`, `dissipe`) sont posés AVANT la ligne, qui photographie
	l'état de la victime (`_avec_etat`) : après, `morte: False` serait figé dans le journal
	et la cargaison d'une monture ne se déverserait jamais à l'écran.
	"""
	est_joueur = str(defenseur.get("id", "")).startswith("joueur_")
	if est_joueur and _renaitre(combat_doc, defenseur):
		return
	if est_joueur:
		# KO d'un membre du groupe : le combat continue tant qu'il reste un
		# joueur debout — la défaite n'arrive que TOUS à terre.
		est_monture = defenseur.get("est_monture")
		est_protege = defenseur.get("est_protege")
		# La cargaison vit sur le DOC de la monture, pas sur son snapshot : on se
		# contente de la marquer ici, `finalize_combat` déversera son sac AU SOL (là
		# où le doc est chargé, et sauvé) — la ligne ci-dessous le dit déjà, il aura
		# fallu le mécanisme du sol pour qu'elle cesse de mentir. Une personne ESCORTÉE
		# porte le même marqueur `morte` — c'est `_finalize_protege` qui en tirera la
		# mort et l'échec de la quête, au même endroit et pour la même raison.
		# ⚠️ Marqué AVANT la ligne, qui porte l'état du défenseur (`morte`).
		if est_monture or est_protege:
			defenseur["morte"] = True
		if defenseur.get("est_invocation"):
			# Une créature invoquée n'est pas « à terre » : elle cesse d'être là.
			# ⚠️ Marquée `dissipe` ICI, sinon elle traînerait à 0 PV jusqu'à son
			# propre tour — que `_resolve_until_player` saute justement parce
			# qu'elle est à 0 PV. Personne ne la retirerait jamais du combat.
			defenseur["dissipe"] = True
			texte_ko = f"{defenseur['nom']} est mis en pièces et se dissipe en fumée."
		elif defenseur.get("est_bagage"):
			texte_ko = f"{defenseur['nom']} claque son couvercle et rentre ses jambes. Il ne s'ouvrira plus avant un moment."
		elif est_monture:
			texte_ko = f"{defenseur['nom']} s'effondre — sa charge se répand au sol !"
		elif est_protege:
			# ⚠️ Tournure NEUTRE en genre : le snapshot ne porte pas le sexe, et une
			# escorte peut viser n'importe qui — un accord fautif se verrait à chaque
			# partie. (Même précaution que la règle « aucun pronom genré » des dialogues.)
			texte_ko = f"{defenseur['nom']} s'effondre… La promesse n'aura pas tenu."
		else:
			texte_ko = f"{defenseur['nom']} est à terre !"
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": "Système",
			"kind": "sys",
			"texte": texte_ko,
		}, defenseur))
		# Un porteur d'aura à terre n'émet plus ; un allié à terre ne reçoit plus.
		_recalculer_auras(combat_doc)
		if not defenseur.get("est_invocation"):
			_venger(combat_doc, defenseur, attaquant)
		# ⚠️ `_combattants_vivants` et non la liste brute : une monture debout ne
		# doit pas empêcher la défaite d'être déclarée (plus personne ne joue).
		# ⚠️ Garde `status` : depuis le lien de vie, un même coup peut faire tomber DEUX
		# corps, donc appeler cette cascade deux fois. Sans elle, la seconde réécrirait
		# « Tout le groupe est à terre… Défaite. » une deuxième fois dans le journal.
		if not _combattants_vivants(combat_doc) and combat_doc["status"] == "active":
			combat_doc["status"] = "defaite"
			combat_doc["log"].append({
				"tour": combat_doc["tour"],
				"acteur": "Système",
				"kind": "sys",
				"texte": "Tout le groupe est à terre… Défaite.",
			})
	else:
		# Proie tuée par un monstre : le joueur n'en tire pas l'XP (kill qu'il
		# n'a pas fait) mais la carcasse reste dépeçable (butin conservé).
		defenseur["vivant"] = False
		defenseur["tue_par_monstre"] = True
		defenseur["xp_reward"] = 0
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": attaquant["nom"],
			"kind": "kill",
			"texte": f"{attaquant['nom']} abat {defenseur['nom']} !",
		}, defenseur))
		_check_victory(combat_doc)


def _renaitre(combat_doc: dict, acteur: dict) -> bool:
	"""RENAISSANCE (passive de relique, % des PV max) : une fois par combat, le porteur qui tombe
	se relève aussitôt. True s'il est relevé — aucun KO n'a lieu."""
	pct = _eff_int(acteur.get("renaissance"))
	if pct <= 0 or acteur.get("renaissance_usee"):
		return False
	acteur["renaissance_usee"] = True
	acteur["currentPV"] = max(1, -(-_eff_int(acteur.get("pv_max")) * pct // 100))
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": acteur.get("nom", "?"), "kind": "sys",
		"texte": f"🔥 {acteur.get('nom', '?')} tombe… et renaît de ses cendres ! "
				 f"(PV : {acteur['currentPV']}/{acteur.get('pv_max', 0)})",
	}, acteur))
	_recalculer_auras(combat_doc)
	return True


def _vol_de_vie(combat_doc: dict, attaquant: dict, profil: dict, infliges: int) -> None:
	"""VOL DE VIE d'une arme (`effets.vol_vie`, %) : part des dégâts RÉELLEMENT infligés rendue à
	qui la manie, au moins 1 PV, comme tout soin reçu (`_soin_recu`)."""
	pct = _eff_int(profil.get("vol_vie"))
	if pct <= 0 or infliges <= 0 or not _debout(attaquant):
		return
	avant = attaquant["currentPV"]
	rendu = _soin_recu(attaquant, max(1, infliges * pct // 100))
	attaquant["currentPV"] = min(attaquant.get("pv_max", avant), avant + rendu)
	if attaquant["currentPV"] <= avant:
		return
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": attaquant.get("nom", "?"), "kind": "sys",
		"texte": f"🧛 {profil.get('label', 'Arme')} rend {attaquant['currentPV'] - avant} PV à "
				 f"{attaquant.get('nom', '?')} (PV : {attaquant['currentPV']}/{attaquant.get('pv_max', 0)}).",
	}, attaquant))


def _reaction_au_contact(combat_doc: dict, porteur: dict, attaquant: dict, profil: dict) -> None:
	"""Un coup de MÊLÉE d'un monstre a TOUCHÉ le porteur, encore debout : ÉPINES (dés automatiques,
	sans armure, comme `_venger`) puis MORSURE (affaiblissement à durée)."""
	if ((profil or {}).get("mode", "cac") != "cac" or combat_doc.get("status") != "active"
			or not (porteur.get("epines") or porteur.get("morsure")) or not _debout(porteur)):
		return
	if porteur.get("epines") and _debout(attaquant):
		_bruler(combat_doc, {"icon": "🦔", "nom": f"l'armure d'épines de {porteur.get('nom', '?')}",
							 "phrase": "subit", "degats": porteur["epines"]}, porteur, attaquant)
	if porteur.get("morsure") and _debout(attaquant):
		_appliquer_effet_sur_cible(combat_doc, attaquant,
								   {"id": "morsure", "nom": "Morsure du givre", "icon": "❄️"},
								   porteur["morsure"], combat_doc["tour"])


def _venger(combat_doc: dict, tombe: dict, attaquant: dict) -> None:
	"""VENGEANCE (passive, nombre de D6) : un allié tombe, chaque porteur debout le fait payer
	au monstre qui l'a abattu — dégâts automatiques, une fois par round."""
	if not str((attaquant or {}).get("id", "")).startswith("monstre_"):
		return
	for vengeur in combat_doc.get("joueurs") or []:
		if (not _eff_int(vengeur.get("vengeance")) or vengeur is tombe or not _debout(vengeur)
				or not _debout(attaquant) or vengeur.get("vengeance_tour") == combat_doc["tour"]):
			continue
		vengeur["vengeance_tour"] = combat_doc["tour"]
		_bruler(combat_doc, {"icon": "⚖️", "nom": f"la vengeance de {vengeur['nom']}",
							 "phrase": "subit", "degats": f"{vengeur['vengeance']}D6"},
				vengeur, attaquant)


def _do_attack_on(combat_doc: dict, attaquant: dict, defenseur: dict,
				   profil: dict | None = None) -> None:
	"""Attaque physique d'un monstre sur un défenseur — le joueur (cas normal) OU un
	autre monstre (chasse prédateur/proie pendant la furtivité du joueur). L'`esquive`
	du défenseur gonfle sa difficulté défensive (l'Ag), jamais sur la magie.

	`profil` (cf. `_profil_arme_monstre`) : mode/toucher/dégâts de l'ATTAQUE — mêlée
	mains nues par défaut (repli si absent, combat déjà en base : aucune migration),
	sinon celui de l'arme tirée d'un humanoïde armé (cac/jet/tir), même idiome que
	`_frapper_monstre` côté joueur-attaque-monstre.

	Décompte l'action de l'attaquant lui-même : un échec critique en coûte une SECONDE
	(ou l'endette pour le tour suivant), ce qui exige que le budget soit déjà à jour."""
	profil = profil or {"mode": "cac", "toucher": "cc", "degats": "degats_cc",
						 "portee": attaquant.get("portee", 1)}
	attaquant["attaques"] = attaquant.get("attaques", 0) + 1
	_refresh_actions(attaquant)
	# COMBAT À DEUX ARMES (humanoïde armé) : un coup par arme, mêmes règles que le joueur
	# (`coups_du_profil`) ; le second est perdu si le premier a mis la cible à terre ; une
	# seule pénalité d'échec critique pour toute l'attaque.
	coups = coups_du_profil(attaquant, profil)
	if len(coups) > 1 and attaquant.get("pos") and defenseur.get("pos"):
		dist = _cheby(attaquant, defenseur)
		coups = [c for c in coups if int(c[0].get("portee", 1) or 1) >= dist] or coups
	fumble = False
	for n, (sous, skill, notation) in enumerate(coups):
		# … ni s'il est tombé lui-même sur une RIPOSTE au premier (`_riposter`).
		if n and (defenseur.get("currentPV", 0) <= 0 or defenseur.get("vivant") is False
				  or attaquant.get("vivant") is False or combat_doc.get("status") != "active"):
			break
		fumble = _coup_sur(combat_doc, attaquant, defenseur, sous, skill, notation) or fumble
	if fumble:
		_appliquer_fumble(combat_doc, attaquant)


def _coup_sur(combat_doc: dict, attaquant: dict, defenseur: dict, profil: dict,
			  skill: int, notation: str) -> bool:
	"""UN coup d'arme d'un monstre (cf. `_do_attack_on`) : jet, dégâts, journal, KO.
	Renvoie True sur un échec critique — la pénalité est appliquée par l'appelant, une fois."""
	est_joueur = str(defenseur.get("id", "")).startswith("joueur_")
	if est_joueur and _entree_etat(attaquant, "mirage") is not None:
		# MIRAGE (état mental) : il s'acharne sur un double illusoire — le coup se perd.
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": attaquant["nom"], "kind": "miss",
			"texte": f"🪞 {attaquant['nom']} frappe un double illusoire de {defenseur['nom']}.",
		}, attaquant))
		return False
	seuil = _hit_threshold(skill, _defense_physique(defenseur))
	# CHASSEUR FURTIF qui surgit de l'ombre (`_tour_cache`) : son premier coup est sournois.
	jet = _resoudre_jet(attaquant, defenseur, seuil,
						furtif=bool(attaquant.pop("frappe_sournoise", False)), arme=profil)
	roll = jet["roll"]
	if jet["touche"]:
		# Formule partagée avec le joueur, les sorts, les compétences et le simulateur.
		# La zone frappée décide des PA opposés (pièce couvrante + protections globales).
		zone, ou = localiser_coup(attaquant, defenseur)
		dmg = calculer_degats(attaquant, defenseur, notation,
							  jet["mult_degats"], profil.get("toucher", "cc"), zone=zone,
							  perce_armure=_eff_int(profil.get("perce_armure")))
		if profil.get("facteur_degats"):
			# Coup de QUEUE (utils/parties_corps.py) : une fraction du coup, plancher à 1.
			dmg = max(1, int(dmg * profil["facteur_degats"]))
			ou = f"{ou} d'un coup de queue"
		avant_pv_def = defenseur["currentPV"]
		# LIEN DE VIE : une partie du coup peut être absorbée puis reportée sur un
		# protecteur. ⚠️ Les DEUX déductions de PV avant le moindre `_traiter_ko` : la
		# première cascade interroge `_combattants_vivants`, qui répondrait sur un état
		# incomplet si le protecteur n'avait pas encore encaissé sa part.
		dmg_def, dmg_prot, protecteur = _rediriger_lien_vie(combat_doc, defenseur, dmg)
		defenseur["currentPV"] = max(0, defenseur["currentPV"] - dmg_def)
		if protecteur is not None:
			protecteur["currentPV"] = max(0, protecteur["currentPV"] - dmg_prot)
		# Un tour de monstre est entièrement résolu côté serveur : sans cette charge sur
		# l'entrée de journal, un coup encaissé par le joueur ne pourrait jamais s'animer.
		# ⚠️ L'ATTAQUANT est en état lui aussi, alors que ses PV ne bougent pas : c'est sa
		# POSITION qui compte. Un prédateur qui fond sur sa proie (_chasse_ou_erre) n'écrit
		# aucune ligne de déplacement — sans lui ici, il n'aurait aucune ligne où arriver.
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"],
			"acteur": attaquant["nom"],
			"kind": "crit" if jet["critique"] else "hit",
			"texte": (
				f"{attaquant['nom']} porte un COUP CRITIQUE à {defenseur['nom']}{ou} : {dmg} dégâts ! "
				f"(PV : {defenseur['currentPV']}/{defenseur['pv_max']})"
				if jet["critique"] else
				f"{attaquant['nom']} touche {defenseur['nom']}{ou} pour {dmg} dégâts ! "
				f"(PV : {defenseur['currentPV']}/{defenseur['pv_max']})"
			),
		# Canal "monstre" TOUJOURS, quel que soit le mode : c'est le défaut réservé aux
		# attaques de monstre (distinct des canaux cac/tir/jet du joueur), seule
		# l'animation SOURCE change — celle de l'arme d'abord, l'espèce à défaut.
		}, "monstre", defenseur.get("id", ""),
			profil.get("animation") or attaquant.get("animation"), attaquant.get("id", "")),
			attaquant, defenseur))
		if protecteur is not None:
			# ⚠️ Ligne SÉPARÉE, et non un troisième acteur gelé sur la ligne ci-dessus :
			# `_gelerActeurs` (client) ne rembobine que les acteurs qu'une entrée NOMME, et
			# `_avec_vfx` ne porte qu'UNE cible. Sans sa propre ligne, la barre du protecteur
			# chuterait dès l'arrivée de la réponse, avant que le coup ne s'anime — le défaut
			# même que toute la révélation différée existe pour empêcher.
			combat_doc["log"].append(_avec_etat(_avec_vfx({
				"tour": combat_doc["tour"],
				"acteur": protecteur["nom"],
				"kind": "hit",
				"texte": f"Le lien de vie détourne {dmg_prot} dégâts vers "
						 f"{protecteur['nom']} ! "
						 f"(PV : {protecteur['currentPV']}/{protecteur['pv_max']})",
			}, "monstre", protecteur.get("id", "")), protecteur))
		# CONCENTRATION : chaque corps qui a réellement perdu des PV risque ce qu'il tenait.
		# ⚠️ Avant les cascades de KO : un mort n'a plus rien à concentrer, et la ligne se
		# lirait absurdement après son « est à terre ».
		if dmg_def > 0:
			_tester_concentration(combat_doc, defenseur, attaquant, dmg_def)
		if protecteur is not None and dmg_prot > 0:
			_tester_concentration(combat_doc, protecteur, attaquant, dmg_prot)
		if defenseur["currentPV"] <= 0:
			_traiter_ko(combat_doc, defenseur, attaquant)
		elif not est_joueur:
			_ailes_touchees(combat_doc, defenseur, zone, avant_pv_def)
		if protecteur is not None and protecteur["currentPV"] <= 0:
			# Le protecteur peut tomber sous le coup qu'il absorbe — même cascade, et le
			# même `attaquant` en est la cause, même s'il ne l'a jamais visé.
			_traiter_ko(combat_doc, protecteur, attaquant)
		# Part à durée du coup (venin d'une bête, arme empoisonnée d'un humanoïde) : même
		# chokepoint que le coup d'un joueur. Rien sur un corps à terre.
		if defenseur.get("currentPV", 0) > 0 and defenseur.get("vivant", True):
			_appliquer_effet_arme(combat_doc, attaquant, defenseur, profil)
		_vol_de_vie(combat_doc, attaquant, profil, avant_pv_def - max(0, avant_pv_def - dmg_def))
		if est_joueur:
			_reaction_au_contact(combat_doc, defenseur, attaquant, profil)
	else:
		# Rien n'a changé chez le défenseur, mais l'attaquant vient peut-être d'arriver
		# (chasse d'une proie, sans ligne de déplacement) : sa position doit se poser ici.
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"],
			"acteur": attaquant["nom"],
			"kind": "fumble" if jet["fumble"] else "miss",
			"texte": (
				f"{attaquant['nom']} rate LAMENTABLEMENT son attaque ! (jet {roll} / seuil {seuil})"
				if jet["fumble"] else
				f"{attaquant['nom']} rate son attaque ! (jet {roll} / seuil {seuil})"
			),
		}, "fumble" if jet["fumble"] else "miss", defenseur.get("id", ""),
			acteur_id=attaquant.get("id", "")), attaquant))
		if est_joueur:
			_riposter(combat_doc, defenseur, attaquant, profil)
	return bool(jet["fumble"])


# ── Riposte (passive `riposte`, duelliste) ────────────────────────────────────────
# Un coup de MÊLÉE d'un monstre qui RATE un acteur du camp du joueur portant la passive lui
# ouvre une contre-attaque : son arme de mêlée, jet de toucher NORMAL (aucune touche
# automatique), mêmes dégâts et journal qu'une attaque (`_frapper_monstre`), sans action
# décomptée — un échec critique coûte quand même, comme le coup d'opportunité. Une fois par
# round (`riposte_tour`), sur un attaquant à l'allonge de son arme et pas dans son dos.

def _riposter(combat_doc: dict, defenseur: dict, attaquant: dict, profil_attaque: dict | None) -> None:
	if (_eff_int(defenseur.get("riposte")) <= 0
			or (profil_attaque or {}).get("mode", "cac") != "cac"
			or combat_doc.get("status") != "active"
			or not _debout(defenseur) or not _debout(attaquant)
			or defenseur.get("riposte_tour") == combat_doc.get("tour")
			or not defenseur.get("pos") or not attaquant.get("pos")):
		return
	profil = _profil_attaque(defenseur, "cac")
	if (profil.get("mode") != "cac"
			or _cheby(defenseur, attaquant) > max(1, int(profil.get("portee", 1) or 1))
			or _dans_le_dos(defenseur, attaquant)):
		return
	defenseur["riposte_tour"] = combat_doc.get("tour")
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": defenseur.get("nom", "?"), "kind": "sys",
		"texte": f"↩️ {defenseur.get('nom', '?')} pare et riposte !",
	}, defenseur))
	_result, jet = _frapper_monstre(combat_doc, defenseur, attaquant, profil)   # ne décompte rien
	if jet.get("fumble"):
		_appliquer_fumble(combat_doc, defenseur)
	if not attaquant.get("vivant", True):
		_check_victory(combat_doc)


def _joueurs_vivants(combat_doc: dict) -> list:
	"""Tous les acteurs du camp du joueur encore debout, MONTURES COMPRISES : c'est la
	liste du CIBLAGE (un monstre peut s'en prendre à une bête de somme). Pour savoir si
	le combat est perdu, voir `_combattants_vivants` — les deux ne se confondent pas."""
	return [j for j in combat_doc["joueurs"] if j.get("currentPV", 0) > 0]


def _combattants_vivants(combat_doc: dict) -> list:
	"""Les acteurs encore debout qui peuvent AGIR. ⚠️ Distinct de `_joueurs_vivants` :
	une monture ne joue pas. Si on comptait sur elle pour décider de la défaite, un groupe
	entièrement à terre avec une monture indemne ne perdrait jamais — et plus personne ne
	pouvant jouer, le combat resterait bloqué indéfiniment."""
	return [j for j in _joueurs_vivants(combat_doc) if j.get("jouable", True)]


def _provocateur(combat_doc: dict, monstre: dict) -> dict | None:
	"""Le joueur qui PROVOQUE ce monstre (entrée `provocation` de ses `effets_actifs`), s'il
	est encore debout — la provocation la plus RÉCENTE l'emporte. None sinon : provocateur
	tombé ou parti ⇒ le monstre reprend son ciblage ordinaire, l'effet restant inerte
	jusqu'à son expiration."""
	vivants = {j.get("id"): j for j in _joueurs_vivants(combat_doc)}
	for entree in reversed(monstre.get("effets_actifs") or []):
		if entree.get("provocation") and entree.get("provocateur_id") in vivants:
			return vivants[entree["provocateur_id"]]
	return None


def _cible_joueur(combat_doc: dict, monstre: dict) -> dict | None:
	"""Cible de l'IA d'un monstre parmi les joueurs VIVANTS qu'il voit (un furtif non
	détecté est exclu) : le plus proche (Chebyshev) par défaut, sinon selon l'axe `cible` de
	son IA (`ia_monstre.choisir_cible` : prédateur = le plus blessé qu'il atteint ce tour,
	berserker = son dernier agresseur). None si aucun joueur visible — tous furtifs non
	détectés (le monstre tentera une détection) ou tous KO.

	PROVOCATION d'abord (`_provocateur`) : un monstre provoqué vise son provocateur, de
	près comme de loin, même furtif — on ne provoque pas en restant caché. SEUL point de
	choix de cible de l'IA : déplacement ET frappe passent ici."""
	provocateur = _provocateur(combat_doc, monstre)
	if provocateur is not None:
		return provocateur
	visibles = [
		j for j in _joueurs_vivants(combat_doc)
		if not (j.get("furtif") and not monstre.get("detecte"))
	]
	if not visibles:
		return None
	allonge = (_eff_int(monstre.get("deplacement")) - _eff_int(monstre.get("cells_moved"))
			   + max(1, _eff_int(_profil_arme_monstre(monstre).get("portee")) or 1))
	ia = ia_monstre.ia_de(monstre)
	# MAILLON FAIBLE (Auteur, 09/12) : un monstre assez malin vise l'incantation, le soigneur,
	# le plus blessé — parmi ceux qu'il atteint ce tour.
	return ia_monstre.choisir_cible(
		ia, monstre, visibles,
		lambda j: _cheby(monstre, j), lambda j: _cheby(monstre, j) <= allonge,
		maillon_faible=ia_monstre.tacticien(ia, monstre, character_stats.MAILLON_FAIBLE_INT))


def _marquer_agression(monstre: dict, agresseur: dict, combat_doc: dict | None = None,
					   furtif: bool = False, source: dict | None = None) -> None:
	"""Un acteur du camp du joueur ATTAQUE ce monstre (touché ou non) : il devient son
	dernier agresseur (cible d'un berserker) et un embusqué se réveille. Frappe venue de
	l'OMBRE (`furtif`) ⇒ son groupe se met dos à dos (`_alerte_dos_a_dos`). Capacité (`source`)
	sur un MIMÉTIQUE ⇒ il la retient (`elites.retenir_capacite`)."""
	if not str((monstre or {}).get("id", "")).startswith("monstre_"):
		return
	if monstre.pop("cache", None) and combat_doc is not None:
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": "Système", "kind": "sys",
			"texte": f"{monstre.get('nom', '?')}, débusqué, sort de l'ombre !",
		}, monstre))
	if combat_doc is not None and furtif:
		_alerte_dos_a_dos(combat_doc)
	if source is not None:
		elites.retenir_capacite(monstre, source, combat_doc)
	monstre["dernier_agresseur"] = agresseur.get("id")
	if ia_monstre.ia_de(monstre)["deplacement"] == "embuscade":
		monstre["eveille"] = True


def _do_monster_attack(combat_doc: dict, monstre: dict, joueur: dict,
						profil: dict | None = None) -> None:
	_do_attack_on(combat_doc, monstre, joueur, profil)


# ── Capacités lancées par un MONSTRE (utils/capacites_monstre) ───────────────────
# Pendant « monstre → camp du joueur » de `_lancer_capacite`. Le coup passe par la MÊME
# cascade qu'un coup de griffe (`_blesser_allie` : lien de vie, concentration, KO) et la
# part à durée par le même chokepoint (`_appliquer_effet_sur_cible`).

def _cibles_visibles(combat_doc: dict, monstre: dict) -> list:
	"""Joueurs que ce monstre peut viser : son provocateur seul s'il est provoqué, sinon tout
	joueur debout qu'il voit (un furtif non détecté est invisible) — règle de `_cible_joueur`."""
	provocateur = _provocateur(combat_doc, monstre)
	if provocateur is not None:
		return [provocateur]
	return [j for j in _joueurs_vivants(combat_doc)
			if not (j.get("furtif") and not monstre.get("detecte"))]


def _joueurs_de_zone(combat_doc: dict, monstre: dict, cible: dict, zone: dict | None,
					 grid: dict) -> list:
	"""Joueurs debout pris dans la zone d'une capacité du monstre visant `cible`, cible EN
	TÊTE (même géométrie que les zones du joueur, `_cases_zone_offensive`). Une zone hostile
	de monstre ne touche jamais un autre monstre."""
	if not zone:
		return [cible]
	cases = _cases_zone_offensive(monstre, cible, zone, grid)
	autres = [j for j in _joueurs_vivants(combat_doc)
			  if j is not cible and j.get("pos") and any(c in cases for c in jetons.cases_emprise(j))]
	return [cible] + autres


def _monstres_de_zone(combat_doc: dict, monstre: dict, zone: dict | None, grid: dict) -> list:
	"""Monstres vivants couverts par un SOUTIEN de zone ancré sur le lanceur (hurlement de
	meute) ; sans zone, le lanceur seul."""
	if not zone:
		return [monstre]
	cases = _cases_zone_offensive(monstre, monstre, zone, grid)
	return [monstre] + [m for m in combat_doc["monstres"]
						if m is not monstre and m.get("vivant") and m.get("pos")
						and any(c in cases for c in jetons.cases_emprise(m))]


def _case_de_saut_monstre(combat_doc: dict, monstre: dict, effets: dict, grid: dict) -> tuple | None:
	"""Case où un monstre se téléporte (`effets.saut`) pour mettre un joueur visible à portée de
	son arme, ou None : une proie est déjà à portée, ses jambes suffisent à la rejoindre, ou
	aucune case recevable (`_verifier_saut`, piège flairé évité). Un EMBUSQUÉ ne quitte pas son
	poste à pied : ses jambes ne comptent pas pour une proie hors de sa laisse. À distance, la case la plus
	ÉLOIGNÉE de la proie ; puis le saut le plus court. Ordre total, donc déterministe."""
	cibles = _cibles_visibles(combat_doc, monstre)
	allonge = max(1, int(_profil_arme_monstre(monstre).get("portee", monstre.get("portee", 1)) or 1))
	jambes = max(0, _eff_int(monstre.get("deplacement")) - _eff_int(monstre.get("cells_moved")))
	cells = grid["cells"]
	ia = ia_monstre.ia_de(monstre)
	poste = ia["deplacement"] == "embuscade"
	if poste and _eff_int(monstre.get("cells_moved")):
		return None   # il regagne son poste : pas de nouveau bond dans le même tour

	def _a_pied(j: dict) -> int:
		return 0 if poste and _hors_laisse(monstre, j, ia, allonge) else jambes

	if not cibles or any(_cheby(monstre, j) <= allonge + _a_pied(j) and _vue_acteurs(cells, monstre, j) for j in cibles):
		return None
	portee, pos = _eff_int(effets.get("saut")), monstre["pos"]
	evitees = _cases_evitees(combat_doc, monstre)
	marge = portee + max(jetons.dims_jeton(monstre))
	choix = []
	for y in range(pos["y"] - marge, pos["y"] + marge + 1):
		for x in range(pos["x"] - marge, pos["x"] + marge + 1):
			if (x, y) in evitees or _verifier_saut(combat_doc, monstre, effets, x, y, grid):
				continue
			arrivee = dict(monstre, pos={"x": x, "y": y})
			atteintes = [_cheby(arrivee, j) for j in cibles
						 if _cheby(arrivee, j) <= allonge and _vue_acteurs(cells, arrivee, j)]
			if atteintes:
				choix.append((-min(atteintes), max(abs(x - pos["x"]), abs(y - pos["y"])), y, x))
	if not choix:
		return None
	_, _, y, x = min(choix)
	return x, y


def _options_capacite_monstre(combat_doc: dict, monstre: dict, grid: dict) -> list:
	"""Options d'IA : chaque capacité active payable et rechargée, × chaque cible à portée et
	en vue (hostile) ou ses bénéficiaires (soutien). Effets résolus sur ses caracts."""
	caracts = caracts_effectives(monstre)
	recharges = monstre.get("recharges") or {}
	options = []
	for cap in capacites_monstre.actives_du_monstre(monstre, get_doc):
		if recharges.get(cap["id"], 0) > 0 or cap.get("cout_pm", 0) > _eff_int(monstre.get("currentPM")):
			continue
		effets = resoudre_effets(cap["effets"], caracts)
		# Incantation et maintien FORMULÉS résolus sur ses caracts, comme pour le joueur.
		cap = resoudre_temps(cap, caracts, effets)
		base = {"cap": cap, "effets": effets, "source_id": cap["id"]}
		if cap.get("pouvoir_de"):
			# Pouvoir d'une pièce portée : le prix en SANG vaut pour lui comme pour le joueur.
			if _eff_int(effets.get("cout_pv")) >= _eff_int(monstre.get("currentPV")):
				continue
			if effets.get("saut"):
				case = _case_de_saut_monstre(combat_doc, monstre, effets, grid)
				if case is None:
					continue
				base["saut"] = case
		if cap.get("invocation"):
			# INVOCATION : la créature EST l'effet. Notée par `capacites_monstre.score_option`,
			# nulle tant que celles d'un lancement précédent du même sort tiennent encore.
			actives = sum(1 for m in combat_doc.get("monstres") or []
						  if m.get("est_invocation") and m.get("vivant")
						  and m.get("invocateur_id") == monstre.get("id")
						  and m.get("sort_id") == cap["id"])
			options.append(dict(base, hostile=False, cible=monstre, invocation=True,
								nombre=_eff_int((cap.get("invocation") or {}).get("nombre")) or 1,
								invocations_actives=actives))
			continue
		if cap["cible"] == "ennemi":
			if effets.get("provocation") and provocation_pure(effets) and not any(
					m is not monstre and _debout(m) for m in combat_doc["monstres"]):
				continue   # seul, il n'a personne à couvrir : le défi ne servirait à rien
			portee = max(1, int(portee_effective(cap, caracts) or 1))
			for j in _cibles_visibles(combat_doc, monstre):
				if _cheby(monstre, j) > portee or not _vue_acteurs(grid["cells"], monstre, j):
					continue
				options.append(dict(base, hostile=True, cible=j,
									victimes=_joueurs_de_zone(combat_doc, monstre, j, cap.get("zone"), grid)))
		elif cap["cible"] == "allie":
			# Soin / buff d'allié (sort tiré) : un monstre allié à portée et en vue, lui compris.
			portee = max(1, int(portee_effective(cap, caracts) or 1))
			for m in combat_doc["monstres"]:
				if (m.get("vivant") and m.get("pos") and _cheby(monstre, m) <= portee
						and _vue_acteurs(grid["cells"], monstre, m)):
					options.append(dict(base, hostile=False, cible=m, beneficiaires=[m]))
		else:
			options.append(dict(base, hostile=False, cible=monstre,
								beneficiaires=_monstres_de_zone(combat_doc, monstre, cap.get("zone"), grid)))
	return options


def _coup_capacite_monstre(combat_doc: dict, monstre: dict, victime: dict, cap: dict,
						   effets: dict, source: dict | None = None) -> tuple:
	"""UN coup de capacité de monstre sur UN joueur : jet, dégâts (cascade `_blesser_allie`),
	dégâts aux PM, part à durée. Rend `(pv réellement retirés, jet)`."""
	mode_jet = cap.get("jet") or "magique"
	if mode_jet == "magique":
		seuil = _magic_hit_threshold(_eff_int(monstre.get("toucher_magique")), _eff_int(victime.get("pm_def")))
	else:
		skill = _eff_int(monstre.get("cd")) if mode_jet == "cd" and monstre.get("cd") else _eff_int(monstre.get("cc"))
		seuil = _hit_threshold(skill, _defense_physique(victime))
	resistible = _eff_int(effets.get("provocation_resistible")) > 0
	if resistible and provocation_pure(effets):
		jet = {"roll": 0, "seuil": seuil, "touche": True, "critique": False, "fumble": False,
			   "mult_degats": 1, "furtif": False}   # DÉFI PUR : la volonté est le seul jet
	else:
		jet = _resoudre_jet(monstre, victime, seuil)
	nom = cap.get("nom", "Capacité")
	anim = cap.get("animation") or monstre.get("animation")
	if not jet["touche"]:
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "miss",
			"texte": f"{victime['nom']} échappe à {nom} de {monstre['nom']} ! "
					 f"(jet {jet['roll']} / seuil {seuil})",
		}, "miss", victime.get("id", ""), acteur_id=monstre.get("id", "")), monstre))
		return 0, jet

	kind = "crit" if jet["critique"] else "hit"

	def ligne(cible, texte):
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": kind, "texte": texte,
		}, "monstre", cible.get("id", ""), anim, monstre.get("id", "")), monstre, cible))

	avant = victime["currentPV"]
	notation = effets.get("degats") or ""
	if notation:
		zone, ou = localiser_coup(monstre, victime)
		dmg = calculer_degats(monstre, victime, notation, jet["mult_degats"], mode_jet, zone=zone)
		critique = "COUP CRITIQUE — " if jet["critique"] else ""
		_blesser_allie(combat_doc, monstre, victime, dmg, ligne,
					   f"{critique}{nom} de {monstre['nom']} frappe {victime['nom']}{ou}")
	else:
		ligne(victime, f"{nom} de {monstre['nom']} atteint {victime['nom']}.")
	if effets.get("degats_pm") and _debout(victime):
		avant_pm = _eff_int(victime.get("currentPM"))
		victime["currentPM"] = max(0, avant_pm - roll_dice(effets["degats_pm"]) * jet["mult_degats"])
		if victime["currentPM"] != avant_pm:
			combat_doc["log"].append(_avec_etat({
				"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "hit",
				"texte": f"{victime['nom']} voit sa magie se vider : −{avant_pm - victime['currentPM']} PM "
						 f"({victime['currentPM']}/{victime.get('pm_max', 0)}).",
			}, victime))
	if _debout(victime):
		source = source or {"id": cap["id"], "nom": nom, "icon": cap.get("icon", "✨")}
		if resistible:
			effets = _resister_provocation(combat_doc, monstre, victime, effets)
		pose = _appliquer_effet_sur_cible(combat_doc, victime, source, effets, combat_doc["tour"])
		if pose and pose.get("provocation"):
			pose.update(provocateur_id=monstre.get("id"), provocateur_nom=monstre["nom"],
						malus_provoque=MALUS_PROVOQUE)
	return avant - victime["currentPV"], jet


def _lancer_capacite_monstre(combat_doc: dict, monstre: dict, option: dict,
							 grid: dict | None = None, depuis_incantation: bool = False) -> None:
	"""Le monstre lance l'option retenue : 1 action, ses PM, la recharge, puis le coup sur
	chaque victime (hostile), le soutien sur chaque bénéficiaire ou les créatures qu'il
	appelle (invocation). Le drain est sommé puis plafonné UNE fois par lancement
	(`drain_max`), comme pour le joueur.

	Sorts LONGS, par les chokepoints du joueur :
	  • incantation longue → ARMÉE (`_armer_incantation`, camp `monstre`) : ses PA et ses PM
		s'y versent tour après tour, et elle revient ICI à son terme (`depuis_incantation`,
		ni action ni PM de plus) par `_achever_incantation_monstre` ;
	  • sort maintenu → inscrit dans ses concentrations (`_enregistrer_concentration`),
		entretenu par `_payer_maintiens`, rompu par un coup (`_tester_concentration`) ;
		offensif à zone ⇒ zone PERSISTANTE (`_poser_zone_persistante`)."""
	cap, effets = option["cap"], option["effets"]
	if grid is None:
		grid = get_combat_grid(combat_doc)
	cible = option.get("cible") or {}
	if est_incantation_longue(cap) and not depuis_incantation:
		_armer_incantation(combat_doc, monstre, cap, effets, cible.get("id"), None, None,
						   "sort", camp="monstre")
		return
	if not depuis_incantation:
		monstre["currentPM"] = max(0, _eff_int(monstre.get("currentPM")) - _eff_int(cap.get("cout_pm")))
		monstre["attaques"] = monstre.get("attaques", 0) + 1
		_refresh_actions(monstre)
	if cap.get("pouvoir_de"):
		_payer_cout_pv(combat_doc, monstre, cap, _eff_int(effets.get("cout_pv")))
	if _eff_int(cap.get("recharge")):
		monstre.setdefault("recharges", {})[cap["id"]] = _eff_int(cap["recharge"])
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
		"texte": f"{cap.get('icon', '✨')} {monstre['nom']} utilise {cap.get('nom', 'une capacité')}"
				 + (f" ({cap['pouvoir_de']})" if cap.get("pouvoir_de") else "") + " !",
	}, monstre))
	# `maintien` sur la source : les parts duratives d'un sort maintenu portent `maintenu`
	# (jamais décrémentées, balayées par `_rompre_concentration`), comme chez le joueur.
	source = {"id": cap["id"], "nom": cap.get("nom", ""), "icon": cap.get("icon", "✨"),
			  "maintien": _eff_int(cap.get("maintien"))}
	if option.get("invocation"):
		crees = invoquer_monstre(combat_doc, monstre, cap, grid)
		if not crees:
			combat_doc["log"].append(_avec_etat({
				"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
				"texte": f"Rien ne répond à l'appel de {monstre['nom']} : pas de place.",
			}, monstre))
			return
		for c in crees:
			combat_doc["log"].append(_avec_etat(_avec_vfx({
				"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
				"texte": f"{c['nom']} répond à l'appel de {monstre['nom']}"
						 + (" — tenu par concentration." if est_maintenu(cap)
							else f" ({c['invocation_restants']} tour(s))."),
			}, "invocation", monstre.get("id", ""), cap.get("animation")), c))
		_enregistrer_concentration(combat_doc, monstre, cap, None)
		return
	if not option.get("hostile"):
		for b in option.get("beneficiaires") or []:
			if not _debout(b):
				continue
			if _eff_int(effets.get("pv")):
				b["currentPV"] = min(b.get("pv_max", 0), b["currentPV"] + _soin_recu(b, _eff_int(effets["pv"])))
			if _eff_int(effets.get("pm")):
				b["currentPM"] = min(b.get("pm_max", 0), _eff_int(b.get("currentPM")) + _eff_int(effets["pm"]))
			_appliquer_effet_sur_cible(combat_doc, b, source, effets, combat_doc["tour"], hostile=False)
		if option.get("saut"):
			_sauter(combat_doc, monstre, monstre, effets, *option["saut"], grid)
		_enregistrer_concentration(combat_doc, monstre, cap, cible.get("id"))
		return
	inflige = 0
	fumble = False
	if effets_agissent_sur_cible(effets):
		for victime in option.get("victimes") or []:
			victime["derniere_capacite_subie"] = cap["id"]   # ÉCHO (`_capacite_en_echo`)
	_souffler_murs(combat_doc, monstre, cible, cap, effets, grid)
	for n, victime in enumerate(option.get("victimes") or []):
		if combat_doc.get("status") != "active":
			break
		pv, jet = _coup_capacite_monstre(combat_doc, monstre, victime, cap, effets, source)
		inflige += pv
		fumble = fumble or (n == 0 and jet["fumble"])
	# Sort MAINTENU offensif : entretien inscrit, et son feu reste sur la grille s'il a une zone.
	if _enregistrer_concentration(combat_doc, monstre, cap, cible.get("id")) and cible:
		_poser_zone_persistante(combat_doc, monstre, cible, cap, effets,
								effets.get("degats") or "", cap.get("jet") or "magique",
								"sort", grid)
	drain = (inflige * _eff_int(effets.get("drain_pv"))) // 100
	if _eff_int(effets.get("drain_max")):
		drain = min(drain, _eff_int(effets["drain_max"]))
	if drain and monstre.get("vivant"):
		avant = monstre["currentPV"]
		monstre["currentPV"] = min(monstre.get("pv_max", avant), avant + drain)
		if monstre["currentPV"] != avant:
			combat_doc["log"].append(_avec_etat({
				"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
				"texte": f"{monstre['nom']} draine la vie de ses victimes (+{monstre['currentPV'] - avant} PV).",
			}, monstre))
	if fumble:
		_appliquer_fumble(combat_doc, monstre)


def _achever_incantation_monstre(combat_doc: dict, monstre: dict, inc: dict) -> None:
	"""L'incantation d'un MONSTRE aboutit : la cible est RE-VALIDÉE (vivante, à portée, en vue
	— morte ou partie, le sort se perd, PM compris), puis le sort part par
	`_lancer_capacite_monstre` sans action ni PM de plus (déjà versés par tranches).
	⚠️ Vaut sa capacité du tour : `capacite_lancee`, posé APRÈS la remise du budget."""
	grid = get_combat_grid(combat_doc)
	cap = dict(inc.get("doc") or {}, cout_pm=0)
	effets = dict(inc.get("effets") or {})
	monstre["capacite_lancee"] = True
	option = {"cap": cap, "effets": effets, "source_id": cap.get("id", "")}

	def _vide(raison: str) -> None:
		combat_doc.setdefault("log", []).append(_avec_etat({
			"tour": int(combat_doc.get("tour", 0) or 0), "acteur": monstre.get("nom", "?"),
			"kind": "sys",
			"texte": f"{monstre.get('nom', '?')} achève son incantation dans le vide : {raison}",
		}, monstre))

	portee = max(1, int(portee_effective(cap, caracts_effectives(monstre)) or 1))
	if cap.get("invocation"):
		option.update(hostile=False, cible=monstre, invocation=True)
	elif cap.get("cible") == "ennemi":
		cible = _get_joueur(combat_doc, inc.get("cible_id"))
		if (cible is None or cible.get("currentPV", 0) <= 0 or _cheby(monstre, cible) > portee
				or not _vue_acteurs(grid["cells"], monstre, cible)):
			_vide("sa cible n'est plus là.")
			return
		option.update(hostile=True, cible=cible,
					  victimes=_joueurs_de_zone(combat_doc, monstre, cible, cap.get("zone"), grid))
	elif cap.get("cible") == "allie":
		cible = _get_monstre(combat_doc, inc.get("cible_id"))
		if cible is None or not cible.get("vivant") or _cheby(monstre, cible) > portee:
			_vide("son allié n'est plus là.")
			return
		option.update(hostile=False, cible=cible, beneficiaires=[cible])
	else:
		option.update(hostile=False, cible=monstre,
					  beneficiaires=_monstres_de_zone(combat_doc, monstre, cap.get("zone"), grid))
	_lancer_capacite_monstre(combat_doc, monstre, option, grid, depuis_incantation=True)
	_check_victory(combat_doc)


def _prochain_index_monstre(combat_doc: dict) -> int:
	"""Prochain indice `monstre_*` JAMAIS attribué dans ce combat (même raison que
	`_prochain_index_joueur` : un id réattribué hériterait des lignes de journal d'un autre)."""
	suivant = combat_doc.get("prochain_monstre_index")
	if not isinstance(suivant, int):
		suivant = 0
		for m in combat_doc.get("monstres") or []:
			suffixe = str(m.get("id", "")).rsplit("_", 1)[-1]
			if suffixe.isdigit():
				suivant = max(suivant, int(suffixe) + 1)
	combat_doc["prochain_monstre_index"] = suivant + 1
	return suivant


def invoquer_monstre(combat_doc: dict, monstre: dict, sort: dict, grid: dict) -> list:
	"""Créatures du bloc `invocation` appelées par un MONSTRE : elles rejoignent SON camp
	(`monstres`), jouent leur tour comme lui (`_run_monster_turn`, IA de leur espèce) et
	s'insèrent dans `ordre_initiative` juste après l'acteur courant (cf. `invoquer`).

	Ni XP, ni butin, ni progression de quête (`est_invocation`) ; elles se dissipent à
	l'épuisement de leur durée, à la mort de leur invocateur (`_purger_invocations`), ou avec
	la concentration qui les tient (sort maintenu, `sort_maintenu`)."""
	invocation = sort.get("invocation") or {}
	espece = get_doc(invocation.get("espece"))
	if not espece or espece.get("type") != "espece":
		return []
	profil = get_doc(invocation["profil"]) if invocation.get("profil") else None
	if profil is not None and profil.get("type") != "profil":
		profil = None
	places = _cases_invocation(combat_doc, grid, monstre, invocation.get("nombre", 1),
							   jetons.jeton_espece(espece),
							   ailes=espece_vole(espece) and not combat_doc.get("couvert"))
	crees = []
	for place in places:
		snap = build_monster_snapshot(espece, profil, _prochain_index_monstre(combat_doc),
									  calculer_xp=False)
		snap["xp_reward"] = 0
		snap["est_invocation"] = True
		snap["invocation_restants"] = max(1, int(invocation.get("duree", 1) or 1))
		snap["invocateur_id"] = str(monstre.get("id") or "")
		snap["invocateur_nom"] = str(monstre.get("nom") or "")
		snap["sort_id"] = sort.get("id", "")
		_appliquer_couvert(snap, bool(combat_doc.get("couvert")))
		snap["pos"] = place["pos"]
		if place["cap"]:
			snap["cap"] = place["cap"]
		if place["reduit"]:
			snap.pop("jeton", None)
		combat_doc["monstres"].append(snap)
		crees.append(snap)
	ordre = combat_doc["ordre_initiative"]
	insert_at = combat_doc["acteur_courant_index"] + 1
	for i, snap in enumerate(crees):
		ordre.insert(insert_at + i, snap["id"])
	return crees


def _tenter_capacite_monstre(combat_doc: dict, monstre: dict, grid: dict, rand_fn=None) -> bool:
	"""Au plus UNE capacité par tour : rend True si le monstre en a lancé une. RÉDUIT AU
	SILENCE (état mental `silence`) : aucune."""
	if _entree_etat(monstre, "silence") is not None:
		return False
	if (monstre.get("capacite_lancee") or not monstre.get("vivant")
			or monstre.get("actions_restantes", 0) <= 0 or combat_doc.get("status") != "active"):
		return False
	from utils.simulateur import moyenne_de_des   # import local : simulateur importe ce module
	option = capacites_monstre.choisir_capacite(
		_options_capacite_monstre(combat_doc, monstre, grid), moyenne_de_des, rand_fn)
	if option is None:
		return False
	monstre["capacite_lancee"] = True
	_lancer_capacite_monstre(combat_doc, monstre, option, grid)
	return True


def _predicats_jeton(grid: dict, acteur: dict) -> tuple:
	"""(praticable, nav_ok) injectés dans `utils/jetons.py` — mêmes règles que `_find_path`."""
	cells, dims, nav = grid["cells"], grid["dims"], grid.get("nav", {})
	flying, ailes = _can_fly(acteur), _ailes_deployees(acteur)
	return ((lambda x, y: 0 <= x < dims["x"] and 0 <= y < dims["y"]
			 and _walkable(cells, x, y, flying, ailes)),
			(lambda x, y, dx, dy: _pas_nav_ok(nav, cells, x, y, dx, dy, ailes)))


def _obstacle_jeton(grid: dict):
	"""Cases qu'une emprise TASSÉE peut chevaucher (utils/jetons.py, emprise compressible) :
	un MUR dans la grille (`_mur`) — jamais le hors-grille, jamais une falaise."""
	cells = grid["cells"]
	return lambda x, y: _mur(cells, x, y)


def _dans_carte(grid: dict):
	"""Case dans les bornes de la carte. Une case d'emprise HORS carte est IGNORÉE (ni
	bloquante, ni comptée), cases centrales exceptées (utils/jetons.py, bord de carte)."""
	dims = grid["dims"]
	return lambda x, y: 0 <= x < dims["x"] and 0 <= y < dims["y"]


def _poser_etat_jeton(acteur: dict, etat: tuple) -> None:
	"""Applique un état (x0, y0, cap, compression) de `utils/jetons.py` au snapshot."""
	acteur["pos"] = {"x": etat[0], "y": etat[1]}
	acteur["cap"] = etat[2]
	acteur["compression"] = etat[3] if len(etat) > 3 else 0


def _pas_budget_ok(acteur: dict) -> bool:
	"""Reste-t-il assez d'AP pour UN pas de plus (coût proportionnel) ?"""
	projected = (acteur["attaques"] + acteur.get("penalites", 0)
				 + _move_ap_used_for(acteur, acteur["cells_moved"] + 1))
	return projected <= acteur["actions_max"]


def _pivoter_vers(combat_doc: dict, acteur: dict, cible: dict, grid: dict) -> bool:
	"""Quart de tour d'un acteur JOUÉ PAR LE SERVEUR vers le côté de `cible` (dans son dos) :
	elle passe sur le côté ou devant (`_dans_le_dos`). Même prix que l'action `tourner` du
	joueur — une case du budget de déplacement. Grand jeton : la nouvelle emprise doit tenir.
	Rend False sans rien changer si le budget manque ou si le pivot ne suffit pas."""
	if acteur["cells_moved"] >= acteur.get("deplacement", 1) or not _pas_budget_ok(acteur):
		return False
	fx, fy = _axe_acteur(acteur)
	(ax, ay), (bx, by) = jetons.centre(acteur), jetons.centre(cible)
	droite = (bx - ax) * -fy + (by - ay) * fx >= 0   # côté droit = (-fy, fx), repère monde
	sonde = dict(acteur)
	if "facing" in acteur:
		sonde["facing"] = (acteur.get("facing", 0) + (90 if droite else -90)) % 360
	else:
		axe = (-fy, fx) if droite else (fy, -fx)
		sonde["cap"] = next(c for c, v in jetons.CAPS.items() if v == axe)
		if jetons.est_grand(acteur):
			praticable, _ = _predicats_jeton(grid, acteur)
			bloque = _occupied_set(combat_doc, exclude=acteur)
			cases = jetons.cases_en_carte(jetons.emprise(sonde), _dans_carte(grid))
			if cases is None or not all(praticable(x, y) and (x, y) not in bloque
										for (x, y) in cases):
				return False
	if _dans_le_dos(sonde, cible):
		return False
	for cle in ("facing", "cap"):
		if cle in sonde:
			acteur[cle] = sonde[cle]
	acteur["cells_moved"] += 1
	_refresh_actions(acteur)
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"],
		"acteur": acteur["nom"],
		"kind": "move",
		"texte": f"{acteur['nom']} pivote vers {cible['nom']}.",
	}, acteur))
	return True


_PROFIL_MAINS_NUES_MONSTRE = {"mode": "cac", "toucher": "cc", "degats": "degats_cc"}


def _coup_de_queue_possible(grid: dict, monstre: dict, cible: dict) -> bool:
	"""Cible DANS LE DOS d'un grand monstre à parties et au contact de sa QUEUE, en vue :
	seule exception à l'interdit de frapper dans son dos (utils/parties_corps.py)."""
	return (parties_corps.a_des_parties(monstre) and _dans_le_dos(monstre, cible)
			and parties_corps.queue_au_contact(monstre, cible)
			and _vue_acteurs(grid["cells"], monstre, cible))


def _pret_a_frapper(combat_doc: dict, acteur: dict, cible: dict, grid: dict) -> bool:
	"""L'IA peut-elle porter son coup sur `cible` (déjà à portée) ? Ligne de vue exigée ;
	cible dans le dos ⇒ elle pivote d'abord (`_pivoter_vers`), si son budget le permet."""
	if not _vue_acteurs(grid["cells"], acteur, cible):
		return False
	return not _dans_le_dos(acteur, cible) or _pivoter_vers(combat_doc, acteur, cible, grid)


# ── Lot 2 de l'IA (Auteur, 09/12) : attaques d'opportunité, dos à dos ─────────────
# ATTAQUE D'OPPORTUNITÉ, dans les DEUX sens : qui quitte le contact d'un ennemi debout, qui le
# voit et lui fait face (`_peut_frapper` aux positions d'AVANT le pas) reçoit un coup gratuit
# de son arme de mêlée — une fois par tour de combat et par ennemi (`opportunite_tour`).
# Hors jeu : incantation, état de tour (sommeil, charme…), arme à distance, monstre qui n'a
# pas repéré un furtif, joueur furtif (frapper le révélerait), acteur non jouable, monstre
# caché (chasseur furtif). Chokepoint `_opportunites_au_pas`, appelé à chaque pas de monstre
# (`_grand_pas_vers`, `_monster_step_toward`, `_monster_step_away`) et au `deplacer` du joueur.

def _hors_de_combat(acteur: dict) -> bool:
	"""Incantation en cours ou état de TOUR posé (sans effet de bord, contrairement à
	`_etat_mental`) : l'acteur ne saisit aucune ouverture."""
	return bool(acteur.get("incantation")) or any(
		_entree_etat(acteur, cle) is not None for cle in ETATS_TOUR)


def profil_opportunite(combat_doc: dict, menacant: dict, avant: dict, cells: list) -> dict | None:
	"""Profil du coup d'opportunité de `menacant` sur l'acteur qui quitte son contact (`avant` =
	cet acteur à sa position d'AVANT le pas), None s'il ne peut pas le punir."""
	if not _debout(menacant) or _hors_de_combat(menacant):
		return None
	if menacant.get("opportunite_tour") == combat_doc.get("tour"):
		return None
	if str(menacant.get("id", "")).startswith("monstre_"):
		if menacant.get("cache") or (avant.get("furtif") and not menacant.get("detecte")):
			return None
		profil = _profil_arme_monstre(menacant)
	else:
		if (not menacant.get("jouable", True) or menacant.get("furtif")
				or avant.get("cache")):
			return None
		profil = _profil_attaque(menacant, "cac")
	if profil.get("ranged") or profil.get("mode") in ("tir", "jet"):
		return None
	if _cheby(menacant, avant) > 1 or not _peut_frapper(cells, menacant, avant):
		return None
	return profil


def _coup_d_opportunite(combat_doc: dict, menacant: dict, cible: dict, profil: dict) -> None:
	"""Le coup GRATUIT : mêmes jet, dégâts et journal qu'une attaque ordinaire, sans action
	décomptée (un échec critique coûte quand même, comme toujours)."""
	menacant["opportunite_tour"] = combat_doc.get("tour")
	combat_doc.setdefault("log", []).append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": menacant.get("nom", "?"), "kind": "sys",
		"texte": f"⚔ {cible.get('nom', '?')} quitte le contact de {menacant.get('nom', '?')}, "
				 f"qui profite de l'ouverture !",
	}, menacant))
	if str(menacant.get("id", "")).startswith("monstre_"):
		avant_attaques = menacant.get("attaques", 0)
		_do_attack_on(combat_doc, menacant, cible, profil)   # décompte une action : rendue
		menacant["attaques"] = avant_attaques
		_refresh_actions(menacant)
	else:
		_result, jet = _frapper_monstre(combat_doc, menacant, cible, profil)   # ne décompte rien
		if jet.get("fumble"):
			_appliquer_fumble(combat_doc, menacant)
		if not cible.get("vivant", True):
			_check_victory(combat_doc)


def _opportunites_au_pas(combat_doc: dict, acteur: dict, avant: dict, cells: list) -> None:
	"""Chaque ennemi dont `acteur` vient de quitter le contact (`avant` → position courante)
	tente son coup d'opportunité (`profil_opportunite`)."""
	if not character_stats.ATTAQUE_OPPORTUNITE or combat_doc.get("status", "active") != "active":
		return
	est_monstre = str(acteur.get("id", "")).startswith("monstre_")
	if not _debout(acteur) or (not est_monstre and not acteur.get("jouable", True)):
		return
	adverses = combat_doc.get("joueurs") if est_monstre else combat_doc.get("monstres")
	for menacant in list(adverses or []):
		if not _debout(acteur) or combat_doc.get("status", "active") != "active":
			return
		if not menacant.get("pos") or _cheby(menacant, acteur) <= 1:
			continue
		profil = profil_opportunite(combat_doc, menacant, avant, cells)
		if profil is not None:
			_coup_d_opportunite(combat_doc, menacant, acteur, profil)


def _instantane_pas(acteur: dict) -> dict:
	"""L'acteur tel qu'AVANT son pas (position et orientation figées), pour `_opportunites_au_pas`."""
	return {**acteur, "pos": dict(acteur.get("pos") or {})}


# DOS À DOS : une frappe venue de l'OMBRE (attaque furtive) met tout le groupe de monstres en
# HÉRISSON pour `HERISSON_TOURS` de ses tours : plus de dos (`_dans_le_dos` faux pour lui — on
# ne le contourne plus, on ne disparaît plus derrière lui), et, s'il ne voit personne, il se
# resserre contre le congénère le plus proche au lieu d'errer.

def _alerte_dos_a_dos(combat_doc: dict) -> None:
	tours = max(0, int(character_stats.HERISSON_TOURS))
	if not tours:
		return
	vivants = [m for m in combat_doc.get("monstres") or [] if m.get("vivant") and not m.get("cache")]
	if not vivants:
		return
	nouveau = not any(m.get("herisson") for m in vivants)
	for m in vivants:
		m["herisson"] = tours
	if nouveau:
		combat_doc.setdefault("log", []).append({
			"tour": combat_doc["tour"], "acteur": "Système", "kind": "sys",
			"texte": "🦔 Frappés depuis l'ombre, les ennemis se resserrent dos à dos !",
		})


def _se_resserrer(combat_doc: dict, monstre: dict, grid: dict) -> bool:
	"""En hérisson sans cible visible : un pas vers le congénère debout le plus proche."""
	allies = [m for m in combat_doc.get("monstres") or []
			  if m is not monstre and m.get("vivant") and m.get("pos") and not m.get("cache")]
	if not monstre.get("herisson") or not allies:
		return False
	allie = min(allies, key=lambda m: _cheby(monstre, m))
	if _cheby(monstre, allie) <= 1:
		return True
	pas = _rejoindre(combat_doc, monstre, allie, grid, 1)
	if pas:
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "move",
			"texte": f"{monstre['nom']} se serre contre {allie['nom']} ({pas} case(s)).",
		}, monstre))
	return True


# ── Lot 3 (Auteur, 09/12) : affixes d'élite, chasseurs furtifs, boss à phases ──────
# Décisions dans `utils/elites.py` ; ici, leur application au combat. Posés au spawn par
# `preparer_monstres` (create_combat_doc, changer_d_etage — jamais une invocation), joués
# APRÈS chaque action par `_reactions_elites` (resolve_action, boucle `_resolve_until_player`).
# CHASSEUR FURTIF = espèce taguée `furtif` : il entre CACHÉ (`cache`, absent de `vue_client`),
# approche sans bruit, surgit pour un coup sournois (×2, `frappe_sournoise`), puis se recache
# à la fin de son tour si aucun joueur debout ne l'a sous les yeux (`sous_le_regard`, orienté).

TAG_CHASSEUR_FURTIF = "furtif"


def preparer_monstres(monstres: list, rand_fn=random.random) -> None:
	"""Traits tirés au spawn (mute les snapshots) : chasseur caché, affixes, phase 0 d'un boss."""
	traites = set()
	for i, m in enumerate(monstres or []):
		if m.get("est_invocation"):
			continue
		if TAG_CHASSEUR_FURTIF in (m.get("tags") or []):
			m["cache"] = True
		if elites.est_boss(m):
			m.setdefault("phase", 0)
		if i in traites:
			continue
		espece = get_doc(m.get("espece_id")) or {}
		if not elites.eligible(espece, m):
			continue
		libres = [k for k in range(i + 1, len(monstres)) if k not in traites
				  and monstres[k].get("espece_id") == m.get("espece_id")
				  and not monstres[k].get("est_invocation")]
		affixes = elites.tirer_affixes(rand_fn, jumeau_possible=bool(libres), niveau=m.get("niveau"))
		elites.appliquer_affixes(m, affixes, espece)
		if "jumeau" in affixes:
			k = libres[0]
			traites.add(k)
			jumeau = monstres[k]
			elites.appliquer_affixes(jumeau, ["jumeau"], espece)
			m["jumeau_de"], jumeau["jumeau_de"] = jumeau["id"], m["id"]
			m["pv_lien"], jumeau["pv_lien"] = m["currentPV"], jumeau["currentPV"]


def _tour_cache(combat_doc: dict, monstre: dict, grid: dict) -> None:
	"""Tour d'un chasseur CACHÉ : sans journal tant qu'il approche (sa position ne fuit pas),
	puis il surgit et porte un coup sournois s'il est à portée et en position."""
	joueur = _cible_joueur(combat_doc, monstre)
	if joueur is None:
		return
	profil = _profil_arme_monstre(monstre)
	portee = max(1, int(profil.get("portee", monstre.get("portee", 1))))
	if _cheby(monstre, joueur) > portee:
		_deplacement_ia(combat_doc, monstre, joueur, grid, profil)
	if (not monstre.get("vivant") or combat_doc["status"] != "active"
			or _cheby(monstre, joueur) > portee or not _pret_a_frapper(combat_doc, monstre, joueur, grid)):
		return
	monstre.pop("cache", None)
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
		"texte": f"🗡 {monstre['nom']} surgit de l'ombre et fond sur {joueur['nom']} !",
	}, monstre))
	monstre["frappe_sournoise"] = True
	_do_monster_attack(combat_doc, monstre, joueur, profil)
	monstre.pop("frappe_sournoise", None)


def _se_recacher(combat_doc: dict, monstre: dict, grid: dict) -> None:
	"""Fin de tour d'un chasseur furtif à découvert : il replonge dans l'ombre si aucun joueur
	debout ne le regarde (ligne de vue, et lui pas dans le dos du joueur)."""
	if (monstre.get("cache") or not monstre.get("vivant") or monstre.get("est_invocation")
			or TAG_CHASSEUR_FURTIF not in (monstre.get("tags") or [])
			or combat_doc.get("status") != "active"):
		return
	cells = grid.get("cells") if grid else None
	if any(sous_le_regard(cells, j, monstre, visible=True) for j in _combattants_vivants(combat_doc)):
		return
	monstre["cache"] = True
	monstre.pop("herisson", None)
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
		"texte": f"{monstre['nom']} se fond dans l'ombre.",
	}, monstre))


def _ligne_elite(combat_doc: dict, acteur: dict, texte: str, kind: str = "sys") -> None:
	combat_doc.setdefault("log", []).append(_avec_etat({
		"tour": combat_doc.get("tour", 0), "acteur": acteur.get("nom", "?"), "kind": kind,
		"texte": texte,
	}, acteur))


def _reactions_elites(combat_doc: dict, grid: dict | None = None) -> None:
	"""Après une action : PV des jumeaux partagés, explosion des vengeurs tombés, rage sous le
	seuil, phases franchies par un boss. Sans élite ni boss : rien (aucune grille lue)."""
	monstres = combat_doc.get("monstres") or []
	if not any(m.get("affixes") or "phase" in m for m in monstres):
		return
	par_id = {m.get("id"): m for m in monstres}
	# 1. JUMEAUX — une fois par paire, avant tout : une mort peut être annulée par le partage.
	for m in monstres:
		j = par_id.get(m.get("jumeau_de"))
		if j is None or str(m.get("id")) > str(j.get("id")):
			continue
		etats = (m.get("vivant"), j.get("vivant"))
		elites.partager_pv(m, j)
		for x in (m, j):
			if x["currentPV"] <= 0 and x.get("vivant"):
				x["vivant"] = False
				_ligne_elite(combat_doc, x, f"{x['nom']} s'effondre avec son double !", "kill")
			elif x["currentPV"] > 0 and not x.get("vivant"):
				x["vivant"] = True
				_ligne_elite(combat_doc, x, f"{x['nom']} se relève, porté par son double "
											f"(PV : {x['currentPV']}/{x['pv_max']}).")
		if etats != (m.get("vivant"), j.get("vivant")):
			_check_victory(combat_doc)
	for m in list(monstres):
		if combat_doc.get("status") != "active":
			return
		# 2. VENGEUR tombé : il explose au contact.
		if elites.a_affixe(m, "vengeur") and not m.get("vivant") and not m.get("vengeance_faite"):
			m["vengeance_faite"] = True
			dmg = elites.degats_vengeur(m)
			_ligne_elite(combat_doc, m, f"💥 {m['nom']} explose en mourant !")
			for victime in [j for j in combat_doc.get("joueurs") or [] if _debout(j) and j.get("pos")]:
				if m.get("pos") and _cheby(m, victime) <= 1:
					_blesser_allie(combat_doc, m, victime, dmg,
								   lambda c, t: _ligne_elite(combat_doc, c, t, "hit"),
								   f"💥 {victime['nom']} est pris dans l'explosion")
			continue
		if not m.get("vivant"):
			continue
		# 3. ENRAGÉ sous son seuil.
		if elites.doit_enrager(m):
			m["enrage_actif"] = True
			b = int(character_stats.ELITE_ENRAGE_BUFF)
			_empiler_effet_combat(m, {"id": "elite:rage", "nom": "Rage", "icon": "😡"},
								  {"buffs": {"F": b, "Ag": b}, "duree": 999}, combat_doc.get("tour", 0))
			_ligne_elite(combat_doc, m, f"😡 {m['nom']} entre dans une rage folle !")
		# 4. BOSS : chaque seuil franchi déclenche sa phase, une fois.
		if "phase" in m:
			atteinte = elites.phase_atteinte(m)
			while int(m.get("phase", 0)) < atteinte and m.get("vivant"):
				m["phase"] = int(m.get("phase", 0)) + 1
				if grid is None:
					grid = get_combat_grid(combat_doc)
				_phase_boss(combat_doc, m, m["phase"], grid)


def _cases_autour_ennemis(combat_doc: dict, grid: dict) -> list:
	"""Cases praticables au contact (et sous) chaque ennemi debout du boss : le sol qu'il embrase."""
	dims, cells = grid["dims"], grid["cells"]
	cases = set()
	for j in combat_doc.get("joueurs") or []:
		if not _debout(j) or not j.get("pos"):
			continue
		for (x, y) in jetons.cases_emprise(j):
			for dx in (-1, 0, 1):
				for dy in (-1, 0, 1):
					nx, ny = x + dx, y + dy
					if 0 <= nx < dims["x"] and 0 <= ny < dims["y"] and _walkable(cells, nx, ny, False):
						cases.add((nx, ny))
	return sorted(cases, key=lambda c: (c[1], c[0]))


def _phase_boss(combat_doc: dict, boss: dict, n: int, grid: dict) -> str:
	"""Phase `n` d'un boss (`elites.action_de_phase`). Rend l'action jouée."""
	espece = get_doc(boss.get("espece_id")) or {}
	invocations = [c for c in capacites_monstre.actives_du_monstre(boss, get_doc) if c.get("invocation")]
	action = elites.action_de_phase(n, espece.get("phases"), bool(invocations),
									bool(boss.get("vol_espece")))
	tour = combat_doc.get("tour", 0)
	_ligne_elite(combat_doc, boss, f"⚠ {boss['nom']}, blessé, change de tactique !")
	if action == "invoquer":
		crees = invoquer_monstre(combat_doc, boss, invocations[0], grid) if invocations else []
		if crees:
			_ligne_elite(combat_doc, boss, f"{boss['nom']} appelle des renforts : "
										   f"{', '.join(c['nom'] for c in crees)}.")
	elif action == "sol_en_feu":
		cases = _cases_autour_ennemis(combat_doc, grid)
		if cases:
			niveau = max(1, int(boss.get("niveau", 1) or 1))
			source = {"id": "phase:sol_en_feu", "nom": "Sol embrasé", "icon": "🔥", "maintien": 0}
			combat_doc["zones_persistantes"] = [
				z for z in _zones_persistantes(combat_doc)
				if z.get("id") != f"phase:{boss['id']}"] + [{
					"id": f"phase:{boss['id']}", "sort_id": source["id"],
					"lanceur_id": str(boss.get("id")), "nom": source["nom"], "icon": "🔥",
					"cases": [[x, y] for x, y in cases], "degats": f"{niveau}D6",
					"jet": "magique", "canal": "sort", "animation": "", "effets": {},
					"source": source, "epargne_monstres": True}]
			_ligne_elite(combat_doc, boss, f"🔥 {boss['nom']} embrase le sol sous ses ennemis !")
	elif action == "envol":
		_empiler_effet_combat(boss, {"id": "phase:envol", "nom": "Envol", "icon": "🪽"},
							  {"vol": 1, "esquive": elites.ENVOL_ESQUIVE, "duree": elites.ENVOL_TOURS}, tour)
		_ligne_elite(combat_doc, boss, f"🪽 {boss['nom']} prend son envol, hors d'atteinte !")
	else:
		soin = max(1, round(int(boss.get("pv_max", 1)) * elites.PROTECTION_SOIN_PCT))
		boss["currentPV"] = min(int(boss.get("pv_max", 1)), int(boss.get("currentPV", 0)) + soin)
		if boss.get("jumeau_de"):
			boss["pv_lien"] = boss["currentPV"]
		_empiler_effet_combat(boss, {"id": "phase:protection", "nom": "Carapace", "icon": "🛡"},
							  {"buffs": {"R": elites.PROTECTION_BUFF_R}, "duree": elites.PROTECTION_TOURS}, tour)
		_ligne_elite(combat_doc, boss, f"🛡 {boss['nom']} se replie sur lui-même et panse ses plaies "
									   f"(+{soin} PV).")
	return action


def _grand_pas_vers(combat_doc: dict, acteur: dict, cible: dict, grid: dict, blocked: set) -> bool:
	"""Un pas d'un GRAND jeton vers `cible` : A* sur les états (ancre, cap) jusqu'à ce que son
	emprise soit à portée, en vue et la cible devant ou sur le côté (`_peut_frapper`), puis le
	premier pas — pivot compris (utils/jetons.py)."""
	portee = max(1, int(acteur.get("portee", 1) or 1))
	praticable, nav_ok = _predicats_jeton(grid, acteur)
	chemin = jetons.chemin_jeton(
		acteur,
		but=lambda vue: (jetons.distance(vue, cible) <= portee
						 and _peut_frapper(grid["cells"], vue, cible)),
		heuristique=lambda vue: max(0, jetons.distance(vue, cible) - portee),
		bloque=blocked, praticable=praticable, nav_ok=nav_ok, obstacle=_obstacle_jeton(grid),
		dans_carte=_dans_carte(grid),
	)
	if not chemin or len(chemin) < 2 or not _pas_budget_ok(acteur):
		return False
	avant = _instantane_pas(acteur)
	_poser_etat_jeton(acteur, chemin[1])
	acteur["cells_moved"] += 1
	_refresh_actions(acteur)
	_opportunites_au_pas(combat_doc, acteur, avant, grid["cells"])
	_bruler_zones(combat_doc, acteur)
	_pieges_au_pas(combat_doc, acteur)
	return True


def _monster_step_toward(combat_doc: dict, monstre: dict, joueur: dict, grid: dict,
						 jusqu_a_la_case: bool = False) -> bool:
	"""Avance le monstre d'une case vers le joueur via A*. Retourne True si déplacé.
	`jusqu_a_la_case` : `joueur` n'est qu'une CASE à atteindre (`{"pos": …}` — approche de
	meute, retour au poste) ; le monstre peut y entrer."""
	# Pièges du joueur que ce monstre a flairés : il ne s'y engage pas (`_flairer_pieges`).
	blocked = _occupied_set(combat_doc, exclude=monstre) | _cases_evitees(combat_doc, monstre)
	if jetons.est_grand(monstre):
		return _grand_pas_vers(combat_doc, monstre, joueur, grid, blocked)
	mx, my = monstre["pos"]["x"], monstre["pos"]["y"]
	# Cible à grand jeton : on vise la case de son emprise la plus proche (la sienne pour un 1x1).
	but = jetons.case_proche(joueur, mx, my)
	path = _find_path(
		grid["cells"], grid["dims"],
		(mx, my),
		but,
		blocked,
		grid.get("nav", {}),
		flying=_can_fly(monstre),
		ailes=_ailes_deployees(monstre),
	)
	if not path or len(path) < 2:
		return False
	nxt = path[1]
	# Ne pas entrer sur la case du joueur (cible) ni une case occupée.
	if (not jusqu_a_la_case and jetons.couvre(joueur, nxt[0], nxt[1])) or nxt in blocked:
		return False
	# Vérifier qu'il reste assez d'AP pour ce pas (coût proportionnel).
	if not _pas_budget_ok(monstre):
		return False
	# Le cap suit la marche, pour TOUT monstre : le dessin d'un jeton à forme s'oriente, et
	# le DOS bouge avec lui (`_dans_le_dos`).
	avant = _instantane_pas(monstre)
	monstre["cap"] = jetons.cap_vers(monstre, {"pos": {"x": nxt[0], "y": nxt[1]}})
	monstre["pos"] = {"x": nxt[0], "y": nxt[1]}
	monstre["cells_moved"] += 1
	_refresh_actions(monstre)
	_opportunites_au_pas(combat_doc, monstre, avant, grid["cells"])
	_bruler_zones(combat_doc, monstre)
	_pieges_au_pas(combat_doc, monstre)
	return True


def _monster_step_away(combat_doc: dict, monstre: dict, cible: dict, grid: dict,
						portee: int) -> bool:
	"""Un pas de RECUL loin de `cible` (kiting d'un monstre armé à distance trop
	approché) : pas de nouveau pathfinder, extension minimale des step-functions
	existantes. Retourne True si déplacé.

	Monstre 1x1 : scan glouton des 8 voisins (mêmes filtres que `_wander_step` —
	nav bitmask, terrain, cases occupées), choisit celui qui MAXIMISE la distance à
	`cible` ; aucun candidat ne l'améliore ⇒ pas de pas (même idiome de repli que les
	autres step-functions). Grand jeton : réutilise `jetons.chemin_jeton` (déjà l'A*
	générique de `_grand_pas_vers`) avec un but INVERSÉ : s'éloigner jusqu'à `portee`
	(heuristique admissible, même raisonnement que `_grand_pas_vers`)."""
	# Pièges du joueur que ce monstre a flairés : il ne s'y engage pas (`_flairer_pieges`).
	blocked = _occupied_set(combat_doc, exclude=monstre) | _cases_evitees(combat_doc, monstre)
	if jetons.est_grand(monstre):
		praticable, nav_ok = _predicats_jeton(grid, monstre)
		chemin = jetons.chemin_jeton(
			monstre,
			but=lambda vue: jetons.distance(vue, cible) >= portee,
			heuristique=lambda vue: max(0, portee - jetons.distance(vue, cible)),
			bloque=blocked, praticable=praticable, nav_ok=nav_ok, obstacle=_obstacle_jeton(grid),
			dans_carte=_dans_carte(grid),
		)
		if not chemin or len(chemin) < 2 or not _pas_budget_ok(monstre):
			return False
		avant = _instantane_pas(monstre)
		_poser_etat_jeton(monstre, chemin[1])
		monstre["cells_moved"] += 1
		_refresh_actions(monstre)
		_opportunites_au_pas(combat_doc, monstre, avant, grid["cells"])
		_bruler_zones(combat_doc, monstre)
		_pieges_au_pas(combat_doc, monstre)
		return True
	x, y = monstre["pos"]["x"], monstre["pos"]["y"]
	cells, dims, nav = grid["cells"], grid["dims"], grid.get("nav", {})
	flying, ailes = _can_fly(monstre), _ailes_deployees(monstre)
	dist_actuelle = jetons.distance(monstre, cible)
	best = None
	best_dist = dist_actuelle
	for dx, dy in MOVE_OFFSETS:
		nx, ny = x + dx, y + dy
		if not (0 <= nx < dims["x"] and 0 <= ny < dims["y"]):
			continue
		if (nx, ny) in blocked or not _pas_nav_ok(nav, cells, x, y, dx, dy, ailes):
			continue
		if not _walkable(cells, nx, ny, flying, ailes):
			continue
		d = jetons.distance({"pos": {"x": nx, "y": ny}}, cible)
		if d > best_dist:
			best_dist = d
			best = (nx, ny)
	if best is None or not _pas_budget_ok(monstre):
		return False
	# Il RECULE : il garde la menace devant lui (sinon il lui tournerait le dos, et devrait
	# pivoter avant chaque tir — cf. `_dans_le_dos`).
	avant = _instantane_pas(monstre)
	monstre["pos"] = {"x": best[0], "y": best[1]}
	monstre["cap"] = jetons.cap_vers(monstre, cible)
	monstre["cells_moved"] += 1
	_refresh_actions(monstre)
	_opportunites_au_pas(combat_doc, monstre, avant, grid["cells"])
	_bruler_zones(combat_doc, monstre)
	_pieges_au_pas(combat_doc, monstre)
	return True


def _deplacement_ia(combat_doc: dict, monstre: dict, cible: dict, grid: dict,
					 profil: dict) -> tuple:
	"""Déplacement d'IA d'un monstre (ou d'une invocation) vers/loin de `cible`, selon
	son profil d'attaque actif (`_profil_arme_monstre`) : se rapproche si hors de
	portée, s'écarte si trop près et armé à distance, ne bouge pas s'il est déjà à
	portée idéale. Renvoie `(steps, verbe)` — `verbe` distingue le texte de log entre
	un monstre qui avance et un monstre qui recule prudemment."""
	portee = max(1, int(profil.get("portee", monstre.get("portee", 1))))
	ranged = bool(profil.get("ranged"))
	steps = 0
	safety = 0
	# Sans ligne de vue, reculer ne sert à rien : il contourne l'obstacle (approche).
	if (ranged and _cheby(monstre, cible) < portee
			and _vue_acteurs(grid["cells"], monstre, cible)):
		while (combat_doc["status"] == "active" and _debout(monstre)
			   and monstre["actions_restantes"] > 0
			   and _cheby(monstre, cible) < portee
			   and monstre["cells_moved"] < monstre.get("deplacement", 1)
			   and safety < 100):
			safety += 1
			if not _monster_step_away(combat_doc, monstre, cible, grid, portee):
				break
			steps += 1
		return steps, "recule prudemment devant"
	# `vivant` : un pas dans une zone persistante (Mur de feu) peut le tuer en chemin.
	# ⚠️ `_debout` : une INVOCATION emprunte cette fonction et ne porte pas `vivant`.
	while (combat_doc["status"] == "active" and _debout(monstre)
		   and monstre["actions_restantes"] > 0
		   and (_cheby(monstre, cible) > portee
				or not _vue_acteurs(grid["cells"], monstre, cible))
		   and monstre["cells_moved"] < monstre.get("deplacement", 1)
		   and safety < 100):
		safety += 1
		if not _monster_step_toward(combat_doc, monstre, cible, grid):
			break
		steps += 1
	return steps, "avance vers"


# Tag d'espèce : le monstre perçoit les furtifs (esprit, sens surnaturel) — `detecte`
# posé dès le snapshot et jamais effacé : ni embuscade, ni coup furtif contre lui.
TAG_INSENSIBLE_FURTIVITE = "insensible_furtivite"


def _oublier_detection(monstre: dict) -> None:
	"""La furtivité (re)commence : le monstre doit réussir un nouveau jet — sauf s'il
	est `insensible_furtivite`, qui garde le joueur repéré."""
	monstre["detecte"] = TAG_INSENSIBLE_FURTIVITE in (monstre.get("tags") or [])


def _detection_threshold(monstre: dict, joueur: dict) -> int:
	"""Seuil du jet de détection d'un joueur furtif (d100, jet ≤ seuil = repéré).
	Compétence de détection = Vol du monstre, repli Int−10 (créature sans volonté),
	repli Ag−30 (créature sans intelligence). Difficulté = Ag du joueur + son bonus de
	furtivité + la DISTANCE qui les sépare, à raison de DETECTION_DISTANCE_FACTEUR points
	par case (plus on est loin, plus on est dur à repérer — variable de monde, lue via le
	module pour rester réglable à chaud). Même idiome que _hit_threshold : 50 + skill −
	difficulté, [5, 95]."""
	vol = int(monstre.get("vol", 0) or 0)
	intel = int(monstre.get("int", 0) or 0)
	if vol > 0:
		skill = vol
	elif intel > 0:
		skill = intel - 10
	else:
		skill = int(monstre.get("ag", 0) or 0) - 30
	cases = _cheby(monstre, joueur) if monstre.get("pos") and joueur.get("pos") else 0
	difficulte = (int(joueur.get("ag", 0) or 0)
				  + int(joueur.get("furtivite_bonus", 0) or 0)
				  + cases * max(0, character_stats.DETECTION_DISTANCE_FACTEUR))
	return max(5, min(95, 50 + skill + mefiance_de(monstre) + elites.bonus_detection(monstre)
					  - difficulte))


def mefiance_de(monstre: dict) -> int:
	"""MÉFIANCE CUMULATIVE (Auteur, 09/12) : points ajoutés au seuil de détection de ce
	monstre — `DETECTION_MEFIANCE_RETOUR` par entrée dans l'ombre qu'il a VUE au-delà de la
	première (`ombres_vues`, compté par `_compter_ombre`). Champ absent ⇒ 0 (d'avant)."""
	vues = int(monstre.get("ombres_vues", 0) or 0)
	return max(0, vues - 1) * max(0, int(character_stats.DETECTION_MEFIANCE_RETOUR))


def _compter_ombre(monstre: dict) -> None:
	"""Une entrée dans l'ombre de plus, vue par ce monstre debout (les morts n'apprennent rien)."""
	if monstre.get("vivant", True):
		monstre["ombres_vues"] = int(monstre.get("ombres_vues", 0) or 0) + 1


def sous_le_regard(cells: list | None, monstre: dict, joueur: dict,
				   visible: bool | None = None) -> bool:
	"""Le monstre a-t-il ce joueur SOUS LES YEUX : debout, le joueur à sa connaissance —
	`visible` (à découvert ou déjà repéré ; défaut : il l'a repéré, ou le joueur n'est pas
	furtif), ligne de vue, et le joueur PAS dans son dos (son `cap` ; Auteur, 09/12 : passer
	derrière lui puis disparaître marche). Grille absente ⇒ ligne de vue supposée (duel du
	simulateur, en ligne droite)."""
	if visible is None:
		visible = bool(monstre.get("detecte")) or not joueur.get("furtif")
	if not monstre.get("vivant", True) or not visible:
		return False
	if not monstre.get("pos") or not joueur.get("pos"):
		return False
	if cells is not None and not _vue_acteurs(cells, monstre, joueur):
		return False
	return not _dans_le_dos(monstre, joueur)


def perdre_la_trace(cells: list | None, monstre: dict, joueur: dict,
					etait_furtif: bool | None = None) -> bool:
	"""Ce monstre perd-il la trace de `joueur` qui se fond dans l'ombre ? Il compte cette
	ombre (méfiance), puis l'oublie SAUF s'il le regarde (`sous_le_regard`) : il le voyait à
	découvert (`etait_furtif` faux : état AVANT la dissimulation, défaut l'état courant) ou
	l'avait repéré — il reste alors `detecte`. Renvoie True si la détection est effacée.
	SOURCE UNIQUE du moteur et du simulateur."""
	if etait_furtif is None:
		etait_furtif = bool(joueur.get("furtif"))
	visible = bool(monstre.get("detecte")) or not etait_furtif
	regarde = sous_le_regard(cells, monstre, joueur, visible=visible)
	_compter_ombre(monstre)
	if regarde:
		monstre["detecte"] = True
		return False
	_oublier_detection(monstre)
	return True


def _tenter_detection(combat_doc: dict, monstre: dict, joueur: dict,
					  echec_texte: str | None = None) -> bool:
	"""Jet de détection d100 (≤ seuil = repéré). Une réussite est DÉFINITIVE pour le
	combat. Tiré en début de tour du monstre, ou par la cible d'une attaque à distance."""
	seuil = _detection_threshold(monstre, joueur)
	roll = random.randint(1, 100)
	if roll <= seuil:
		monstre["detecte"] = True
		combat_doc["log"].append({
			"tour": combat_doc["tour"],
			"acteur": monstre["nom"],
			"kind": "sys",
			"texte": f"{monstre['nom']} vous repère ! (jet {roll} / seuil {seuil})",
		})
		return True
	if echec_texte:
		combat_doc["log"].append({
			"tour": combat_doc["tour"],
			"acteur": monstre["nom"],
			"kind": "sys",
			"texte": f"{echec_texte} (jet {roll} / seuil {seuil})",
		})
	return False


def _briser_furtivite(combat_doc: dict, joueur: dict) -> None:
	"""Toute action OFFENSIVE du joueur (attaque, sort ou compétence sur un ennemi)
	révèle sa position — se déplacer/consommer/ramasser ne brise pas la furtivité."""
	if not joueur.get("furtif"):
		return
	joueur["furtif"] = False
	joueur["furtivite_bonus"] = 0
	combat_doc["log"].append({
		"tour": combat_doc["tour"],
		"acteur": joueur["nom"],
		"kind": "sys",
		"texte": f"{joueur['nom']} sort de l'ombre : tous les ennemis l'ont repéré !",
	})


def _activer_furtivite(combat_doc: dict, joueur: dict, bonus: int) -> None:
	"""Pose l'état furtif (compétence active ou sort, `effets.furtivite > 0`). Chaque
	monstre compte cette ombre (méfiance cumulative) et perd la trace du joueur — sauf
	celui qui l'a SOUS LES YEUX (ligne de vue, joueur pas dans son dos : `perdre_la_trace`),
	qui reste alerté et est nommé au journal."""
	if est_marque(joueur):
		combat_doc["log"].append({
			"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys",
			"texte": f"🎯 {joueur['nom']} est marqué : impossible de se fondre dans l'ombre.",
		})
		return
	etait_furtif = bool(joueur.get("furtif"))
	joueur["furtif"] = True
	joueur["furtivite_bonus"] = max(int(joueur.get("furtivite_bonus", 0) or 0), int(bonus))
	cells = (get_combat_grid(combat_doc) or {}).get("cells")
	temoins = [m["nom"] for m in combat_doc["monstres"]
			   if not perdre_la_trace(cells, m, joueur, etait_furtif)
			   and m.get("vivant", True)
			   and TAG_INSENSIBLE_FURTIVITE not in (m.get("tags") or [])]
	combat_doc["log"].append({
		"tour": combat_doc["tour"],
		"acteur": joueur["nom"],
		"kind": "sys",
		"texte": f"{joueur['nom']} se fond dans les ombres…",
	})
	if temoins:
		combat_doc["log"].append({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "sys",
			"texte": f"{', '.join(temoins)} ne quitte pas {joueur['nom']} des yeux : "
					 f"on ne disparaît pas sous un regard.",
		})


def _furtivite_apres_offensive(combat_doc: dict, joueur: dict, cible: dict | None,
							   distant: bool) -> None:
	"""Sort du joueur furtif après une action offensive. Corps à corps = révélation
	totale ; à distance = seule la CIBLE tente un jet de détection (tuée d'un trait ou
	déjà alertée : aucun jet — l'embuscade tient toujours pour les autres)."""
	if not joueur.get("furtif"):
		return
	if not distant or est_marque(joueur):
		_briser_furtivite(combat_doc, joueur)
		return
	if not cible or not cible.get("vivant") or cible.get("detecte"):
		return
	_tenter_detection(
		combat_doc, cible, joueur,
		echec_texte=f"{cible['nom']} cherche d'où vient le coup sans repérer {joueur['nom']} !",
	)


def _proie_la_plus_proche(combat_doc: dict, predateur: dict) -> dict | None:
	"""Le plus proche monstre vivant taggé `proie` (≠ lui-même), pour la chasse d'un
	prédateur pendant que le joueur est furtif. None si aucune proie sur la carte."""
	proies = [m for m in combat_doc["monstres"]
			  if m["vivant"] and m["id"] != predateur["id"]
			  and "proie" in (m.get("tags") or [])]
	if not proies:
		return None
	return min(proies, key=lambda m: _cheby(predateur, m))


def _wander_step(combat_doc: dict, monstre: dict, grid: dict) -> bool:
	"""Un pas d'errance : case voisine aléatoire praticable (mêmes règles que le
	déplacement — nav bitmask, terrain, cases occupées). Retourne True si déplacé."""
	# Pièges du joueur que ce monstre a flairés : il ne s'y engage pas (`_flairer_pieges`).
	blocked = _occupied_set(combat_doc, exclude=monstre) | _cases_evitees(combat_doc, monstre)
	if jetons.est_grand(monstre):
		# Grand jeton : les pas qui tiennent (pivot compris), tirés au hasard.
		praticable, nav_ok = _predicats_jeton(grid, monstre)
		obstacle = _obstacle_jeton(grid)
		dans_carte = _dans_carte(grid)
		etats = [e for e in (jetons.pas_jeton(monstre, dx, dy, blocked, praticable, nav_ok,
											  obstacle, dans_carte)
							 for dx, dy in MOVE_OFFSETS) if e]
		if not etats or not _pas_budget_ok(monstre):
			return False
		pos, cap, compression = random.choice(etats)
		_poser_etat_jeton(monstre, (pos["x"], pos["y"], cap, compression))
		monstre["cells_moved"] += 1
		_refresh_actions(monstre)
		_bruler_zones(combat_doc, monstre)
		_pieges_au_pas(combat_doc, monstre)
		return True
	x, y = monstre["pos"]["x"], monstre["pos"]["y"]
	cells, dims, nav = grid["cells"], grid["dims"], grid.get("nav", {})
	flying, ailes = _can_fly(monstre), _ailes_deployees(monstre)
	options = []
	for dx, dy in MOVE_OFFSETS:
		nx, ny = x + dx, y + dy
		if not (0 <= nx < dims["x"] and 0 <= ny < dims["y"]):
			continue
		if (nx, ny) in blocked or not _pas_nav_ok(nav, cells, x, y, dx, dy, ailes):
			continue
		if not _walkable(cells, nx, ny, flying, ailes):
			continue
		options.append((nx, ny))
	if not options:
		return False
	projected = (monstre["attaques"] + monstre.get("penalites", 0)
				 + _move_ap_used_for(monstre, monstre["cells_moved"] + 1))
	if projected > monstre["actions_max"]:
		return False
	nx, ny = random.choice(options)
	# Le cap suit la marche, pour TOUT monstre : le dessin d'un jeton à forme s'oriente, et
	# le DOS bouge avec lui (`_dans_le_dos`).
	monstre["cap"] = jetons.cap_vers(monstre, {"pos": {"x": nx, "y": ny}})
	monstre["pos"] = {"x": nx, "y": ny}
	monstre["cells_moved"] += 1
	_refresh_actions(monstre)
	_bruler_zones(combat_doc, monstre)
	_pieges_au_pas(combat_doc, monstre)
	return True


def _chasse_ou_erre(combat_doc: dict, monstre: dict, grid: dict) -> None:
	"""Tour alternatif d'un monstre qui n'a PAS détecté le joueur furtif : un prédateur
	chasse la proie la plus proche (mêmes règles d'attaque, la victime ne rapporte pas
	d'XP mais reste au butin) ; sinon il erre au hasard."""
	proie = None
	if "predateur" in (monstre.get("tags") or []):
		proie = _proie_la_plus_proche(combat_doc, monstre)
	if proie is not None:
		profil = _profil_arme_monstre(monstre)
		portee = max(1, int(profil.get("portee", monstre.get("portee", 1))))
		if proie["vivant"]:
			_deplacement_ia(combat_doc, monstre, proie, grid, profil)
		while (combat_doc["status"] == "active" and monstre["vivant"]
			   and monstre["actions_restantes"] > 0
			   and proie["vivant"] and _cheby(monstre, proie) <= portee
			   and _pret_a_frapper(combat_doc, monstre, proie, grid)):
			_do_attack_on(combat_doc, monstre, proie, profil)   # décompte l'action lui-même
		return
	# Errance : quelques pas au hasard, sans jamais fondre sur le joueur.
	steps = 0
	safety = 0
	while (combat_doc["status"] == "active" and monstre["vivant"]
		   and monstre["actions_restantes"] > 0
		   and monstre["cells_moved"] < monstre.get("deplacement", 1)
		   and safety < 100):
		safety += 1
		if not _wander_step(combat_doc, monstre, grid):
			break
		steps += 1
	if steps > 0 and monstre["vivant"]:
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": monstre["nom"],
			"kind": "move",
			"texte": f"{monstre['nom']} erre en cherchant du regard ({steps} case(s)).",
		}, monstre))


# ── États mentaux (sorts.ETATS_MENTAUX) ──────────────────────────────────────────────────
# Parts à durée posées sur un MONSTRE touché. Les états de TOUR (`ETATS_TOUR`) sont lus à SON
# tour, un seul à la fois et par priorité : sommeil (rien, coups subis critiques), charme
# (rien), pétrification illusoire (immobile, frappe ce qui est au contact), envoûtement
# (frappe ses congénères), confusion (agit, erre ou frappe le plus proche, au hasard),
# attirance (marche vers le lanceur sans frapper), déroute (fuit le lanceur ; acculé, se
# bat). Les MODIFICATEURS jouent à leur site : silence (`_tenter_capacite_monstre`), mirage
# (`_coup_sur`), oubli (cible de `_jouer_tour_monstre`). Sommeil et charme
# rompent au premier dégât. Les SORTS tirés d'un monstre n'en portent jamais
# (`capacites_monstre.EFFETS_HORS_IA`) ; une compétence INNÉE peut en poser sur un joueur, qui
# perd alors son tour (`_tour_perdu_joueur`).

def _sans_esprit(acteur: dict) -> bool:
	"""Espèce immunisée contre les états mentaux (tag `sans_esprit` du snapshot)."""
	return TAG_SANS_ESPRIT in ((acteur or {}).get("tags") or [])


def _rompu_au_degat(entree: dict) -> bool:
	return any(entree.get(c) for c in ETATS_ROMPUS_AU_DEGAT)


def _rompre_fascination(combat_doc: dict, monstre: dict) -> bool:
	"""Retire SOMMEIL et CHARME d'un monstre frappé (ligne de journal) ; vrai s'il en portait.
	Appelé au coup (`_concentration_monstre`) et, paresseusement (`_blesse_depuis_pose`), pour
	les blessures qui ne passent pas par là (zone persistante, poison…)."""
	actifs = monstre.get("effets_actifs") or []
	rompus = [e for e in actifs if _rompu_au_degat(e)]
	if not rompus:
		return False
	monstre["effets_actifs"] = [e for e in actifs if not _rompu_au_degat(e)]
	_refresh_snapshot_stats(monstre)
	reveil = "son sommeil" if any(e.get("sommeil") for e in rompus) else "sa fascination"
	combat_doc.setdefault("log", []).append(_avec_etat({
		"tour": combat_doc.get("tour", 0), "acteur": monstre.get("nom", "?"), "kind": "sys",
		"texte": f"💢 La douleur arrache {monstre.get('nom', '?')} à {reveil}.",
	}, monstre))
	# Charme MAINTENU : le lanceur cesse de payer pour une fascination qui n'est plus.
	for entree in rompus:
		if not entree.get("maintenu"):
			continue
		sort_id = str(entree.get("source_id") or "")
		for lanceur in combat_doc.get("joueurs") or []:
			if lanceur.get("id") != entree.get("etat_par"):
				continue
			conc = next((c for c in _concentrations(lanceur)
						 if str(c.get("sort_id") or "") == sort_id), None)
			if conc is not None:
				_rompre_concentration(combat_doc, lanceur, conc,
									  f"{lanceur.get('nom', '?')} relâche "
									  f"{entree.get('nom', 'son charme')} : la cible est éveillée.")
	return True


def _entree_etat(monstre: dict, cle: str) -> dict | None:
	"""Entrée vivante de l'état `cle` (sans effet sur une espèce `sans_esprit`)."""
	if _sans_esprit(monstre):
		return None
	return next((e for e in monstre.get("effets_actifs") or [] if e.get(cle)), None)


def _blesse_depuis_pose(combat_doc: dict, monstre: dict) -> None:
	"""Rupture PARESSEUSE : un sommeil / charme dont le porteur a perdu des PV depuis la pose."""
	pv = int(monstre.get("currentPV", 0) or 0)
	if any(_rompu_au_degat(e) and pv < int(e.get("pv_pose", pv) or 0)
		   for e in monstre.get("effets_actifs") or []):
		_rompre_fascination(combat_doc, monstre)


def _endormi(monstre: dict) -> bool:
	"""Endormi, et pas encore blessé depuis : les coups qu'il subit sont critiques."""
	entree = _entree_etat(monstre, "sommeil")
	return entree is not None and int(monstre.get("currentPV", 0) or 0) >= int(
		entree.get("pv_pose", 0) or 0)


def _etat_mental(combat_doc: dict, monstre: dict) -> tuple:
	"""`(état, entrée)` de l'état de TOUR qui gouverne ce tour, ou `(None, None)`."""
	_blesse_depuis_pose(combat_doc, monstre)
	for cle in ETATS_TOUR:
		entree = _entree_etat(monstre, cle)
		if entree is not None:
			return cle, entree
	return None, None


# Sur un JOUEUR, tout état de TOUR coûte le tour entier (Auteur, 09/12 : gros debuffs des boss).
# Seules les compétences INNÉES d'un monstre peuvent en poser : les sorts tirés restent fermés
# aux états (`capacites_monstre.EFFETS_HORS_IA`). Sommeil et charme se rompent au premier dégât
# subi depuis la pose (`_blesse_depuis_pose`, lu au début de son tour).
TEXTES_TOUR_PERDU = {
	"sommeil": "💤 {nom} dort : son tour passe.",
	"charme": "💗 {nom}, fasciné(e), laisse passer son tour.",
	"petrification": "🗿 {nom}, pétrifié(e), ne peut rien faire ce tour-ci.",
	"envoutement": "🌀 {nom}, envoûté(e), reste sans volonté ce tour-ci.",
	"confusion": "😵 {nom}, confus(e), erre sans agir ce tour-ci.",
	"attirance": "🧲 {nom}, attiré(e), oublie de combattre ce tour-ci.",
	"deroute": "😱 {nom}, saisi(e) d'effroi, ne fait rien ce tour-ci.",
}


def _tour_perdu_joueur(combat_doc: dict, joueur: dict) -> bool:
	"""Début du tour d'un joueur : un état de tour vivant le lui fait perdre (ligne de journal).
	Faux sans état — y compris sommeil ou charme rompus par une blessure depuis la pose."""
	etat, _entree = _etat_mental(combat_doc, joueur)
	if etat is None:
		return False
	combat_doc.setdefault("log", []).append(_avec_etat({
		"tour": combat_doc.get("tour", 0), "acteur": joueur.get("nom", "?"), "kind": "sys",
		"texte": TEXTES_TOUR_PERDU.get(etat, "{nom} perd son tour.").format(nom=joueur.get("nom", "?")),
	}, joueur))
	return True


def _tour_envoute(combat_doc: dict, monstre: dict, grid: dict, verbe: str = "envoûté") -> None:
	"""ENVOÛTÉ (ou CONFUS tombé sur un congénère) : il marche sur le monstre vivant le plus
	proche et le frappe de ses attaques ordinaires (`_frapper_monstre`, même jet, même
	journal qu'un allié du joueur). Aucun autre monstre ⇒ il reste immobile.
	⚠️ Une victime qu'il abat ne rapporte ni XP ni butin (`xp_reward` 0, `sans_butin`)."""
	profil = _profil_arme_monstre(monstre)
	portee = max(1, int(profil.get("portee", monstre.get("portee", 1)) or 1))

	def proche():
		autres = [m for m in combat_doc["monstres"]
				  if m is not monstre and m.get("vivant") and not m.get("dissipe")]
		return min(autres, key=lambda m: _cheby(monstre, m)) if autres else None

	cible = proche()
	if cible is None:
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
			"texte": f"🌀 {monstre['nom']}, {verbe}, cherche en vain un ennemi parmi les siens.",
		}, monstre))
		return
	steps, _ = _deplacement_ia(combat_doc, monstre, cible, grid, profil)
	if steps > 0 and _debout(monstre):
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "move",
			"texte": f"🌀 {monstre['nom']}, {verbe}, se retourne contre {cible['nom']} "
					 f"({steps} case(s)).",
		}, monstre))
	safety = 0
	while (combat_doc["status"] == "active" and _debout(monstre)
		   and monstre["actions_restantes"] > 0 and safety < 100):
		safety += 1
		if cible is None or not cible.get("vivant"):
			cible = proche()
		if (cible is None or _cheby(monstre, cible) > portee
				or not _pret_a_frapper(combat_doc, monstre, cible, grid)):
			break
		_, jet = _frapper_monstre(combat_doc, monstre, cible, profil)
		if not cible.get("vivant"):
			cible["xp_reward"] = 0
			cible["sans_butin"] = True
		monstre["attaques"] = monstre.get("attaques", 0) + 1
		_refresh_actions(monstre)
		if jet["fumble"]:
			_appliquer_fumble(combat_doc, monstre)
		_check_victory(combat_doc)


def _tour_confus(combat_doc: dict, monstre: dict, grid: dict) -> bool:
	"""CONFUS : un tiers des tours il agit normalement (faux), un tiers il erre d'une case,
	un tiers il frappe la créature la plus proche, quel que soit son camp — un joueur au plus
	près, c'est son tour ordinaire (faux). Vrai si le tour est joué ici."""
	tirage = random.randint(1, 3)
	if tirage == 1:
		return False
	if tirage == 2:
		bouge = _wander_step(combat_doc, monstre, grid)
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"],
			"kind": "move" if bouge else "sys",
			"texte": (f"❓ {monstre['nom']}, confus, titube sans but." if bouge
					  else f"❓ {monstre['nom']}, confus, reste hébété."),
		}, monstre))
		return True
	monstres = [m for m in combat_doc["monstres"]
				if m is not monstre and m.get("vivant") and not m.get("dissipe")]
	joueurs = _joueurs_vivants(combat_doc)
	m_proche = min((_cheby(monstre, m) for m in monstres), default=None)
	j_proche = min((_cheby(monstre, j) for j in joueurs), default=None)
	if m_proche is None or (j_proche is not None and j_proche <= m_proche):
		return False
	_tour_envoute(combat_doc, monstre, grid, verbe="confus")
	return True


def _auteur_ou_plus_proche(combat_doc: dict, monstre: dict, entree: dict) -> dict | None:
	"""Le joueur debout auteur de l'état (`etat_par`), à défaut le plus proche."""
	vivants = _joueurs_vivants(combat_doc)
	auteur = next((j for j in vivants if j.get("id") == entree.get("etat_par")), None)
	if auteur is None and vivants:
		auteur = min(vivants, key=lambda j: _cheby(monstre, j))
	return auteur


def _tour_petrifie(combat_doc: dict, monstre: dict, grid: dict,
				   inaction: str = "se croit changé en pierre et ne bouge pas") -> None:
	"""PÉTRIFIÉ (illusion) ou pris dans une LUTTE : il ne fait pas un pas ni ne lance rien, mais
	frappe tout joueur visible à son allonge, tant qu'il lui reste des actions."""
	profil = _profil_arme_monstre(monstre)
	portee = max(1, int(profil.get("portee", monstre.get("portee", 1)) or 1))
	coups = 0
	while (combat_doc["status"] == "active" and monstre["vivant"]
		   and monstre["actions_restantes"] > 0 and coups < 100):
		a_portee = [j for j in _cibles_visibles(combat_doc, monstre)
					if _cheby(monstre, j) <= portee and _vue_acteurs(grid["cells"], monstre, j)]
		if not a_portee:
			break
		cible = min(a_portee, key=lambda j: _cheby(monstre, j))
		if not _pret_a_frapper(combat_doc, monstre, cible, grid):
			break
		_do_monster_attack(combat_doc, monstre, cible, profil)
		coups += 1
	if not coups:
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
			"texte": f"🗿 {monstre['nom']} {inaction}.",
		}, monstre))


def _tour_attire(combat_doc: dict, monstre: dict, entree: dict, grid: dict) -> None:
	"""ATTIRÉ : il marche vers l'auteur de l'état jusqu'à son contact, sans frapper ni rien
	lancer."""
	auteur = _auteur_ou_plus_proche(combat_doc, monstre, entree)
	pas = _rejoindre(combat_doc, monstre, auteur, grid, 1) if auteur is not None else 0
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "move" if pas else "sys",
		"texte": (f"✨ {monstre['nom']}, attiré, s'approche de {auteur['nom']} ({pas} case(s))."
				  if pas else f"✨ {monstre['nom']}, attiré, ne quitte pas des yeux "
							  f"{auteur['nom'] if auteur else 'son charmeur'}."),
	}, monstre))


def _cible_oubliee(combat_doc: dict, monstre: dict, joueur: dict | None) -> dict | None:
	"""OUBLI (modificateur) : il perd sa cible et marche sur le joueur visible le PLUS
	LOINTAIN — provocation comprise, il l'a oubliée aussi. Sans oubli : `joueur` inchangé."""
	if _entree_etat(monstre, "oubli") is None:
		return joueur
	visibles = [j for j in _joueurs_vivants(combat_doc)
				if not (j.get("furtif") and not monstre.get("detecte"))]
	return max(visibles, key=lambda j: _cheby(monstre, j)) if visibles else joueur


def _tour_en_deroute(combat_doc: dict, monstre: dict, entree: dict, grid: dict) -> bool:
	"""EN DÉROUTE : il fuit son auteur (`etat_par`, à défaut le joueur debout le plus proche)
	de tout son déplacement. Vrai s'il a fui ; faux s'il est acculé — il se bat alors."""
	menace = _auteur_ou_plus_proche(combat_doc, monstre, entree)
	if menace is None:
		return False
	pas = _fuir(combat_doc, monstre, menace, grid)
	if pas:
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "move",
			"texte": f"😱 {monstre['nom']}, en déroute, fuit devant {menace['nom']} ({pas} case(s)).",
		}, monstre))
	return bool(pas)


def _run_monster_turn(combat_doc: dict, monstre: dict, grid: dict) -> None:
	"""Tour d'un monstre (`_jouer_tour_monstre`), plus la DURÉE d'une créature qu'un monstre a
	invoquée : décomptée à la fin de SON tour (elle agit `duree` fois, celui de son
	apparition compris), gelée tant qu'un sort maintenu la tient — miroir de
	`_run_invocation_turn`."""
	_jouer_tour_monstre(combat_doc, monstre, grid)
	_se_recacher(combat_doc, monstre, grid)
	# DOS À DOS : un tour de hérisson de moins, à la fin de SON tour.
	if monstre.get("herisson"):
		monstre["herisson"] = int(monstre["herisson"]) - 1
		if monstre["herisson"] <= 0:
			monstre.pop("herisson", None)
	if monstre.get("est_invocation") and monstre.get("vivant") and not monstre.get("sort_maintenu"):
		monstre["invocation_restants"] = int(monstre.get("invocation_restants", 1)) - 1
		if monstre["invocation_restants"] <= 0:
			_dissiper_invocation(combat_doc, monstre,
								 f"{monstre['nom']} retourne d'où il vient — l'appel est épuisé.")


def _jouer_tour_monstre(combat_doc: dict, monstre: dict, grid: dict) -> None:
	"""Tour d'un monstre : se rapprocher du joueur (A*) puis attaquer si à portée.
	Joueur FURTIF : le monstre doit d'abord le détecter (jet en début de tour, réussite
	définitive pour le combat) ; tant qu'il ne l'a pas repéré, il ne vient pas vers lui
	— un prédateur chasse une proie, les autres errent."""
	_reset_turn_budget(monstre, combat_doc)
	# Mort en commençant son tour dans une zone persistante (Mur de feu) : il ne joue pas.
	if not monstre["vivant"] or combat_doc["status"] != "active":
		_avancer_tour(combat_doc)
		return
	# INCANTATION longue en cours : `_reset_turn_budget` vient d'y verser ses PA. Il ne bouge
	# ni ne frappe tant qu'il canalise (le repli d'un hit-and-run ne lit que ses cases).
	if monstre.get("incantation"):
		_avancer_tour(combat_doc)
		return
	# ÉTAT MENTAL (charme / envoûtement / déroute) : il gouverne le tour entier, sauf une
	# déroute acculée, qui laisse le monstre se battre normalement.
	etat, entree_etat = _etat_mental(combat_doc, monstre)
	if etat in ("sommeil", "charme"):
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
			"texte": (f"💤 {monstre['nom']} dort profondément." if etat == "sommeil"
					  else f"💫 {monstre['nom']}, fasciné, ne fait rien."),
		}, monstre))
		_avancer_tour(combat_doc)
		return
	if etat == "petrification":
		_tour_petrifie(combat_doc, monstre, grid)
		_avancer_tour(combat_doc)
		return
	if etat == "envoutement":
		_tour_envoute(combat_doc, monstre, grid)
		_avancer_tour(combat_doc)
		return
	if etat == "attirance":
		_tour_attire(combat_doc, monstre, entree_etat, grid)
		_avancer_tour(combat_doc)
		return
	if etat == "confusion" and _tour_confus(combat_doc, monstre, grid):
		_avancer_tour(combat_doc)
		return
	if etat == "deroute" and _tour_en_deroute(combat_doc, monstre, entree_etat, grid):
		_avancer_tour(combat_doc)
		return
	if (lutteur := _etreinte(combat_doc, monstre)) is not None:
		_tour_petrifie(combat_doc, monstre, grid, f"se débat dans l'étreinte de {lutteur['nom']}")
		_avancer_tour(combat_doc)
		return
	# CHASSEUR FURTIF encore caché : il approche sans bruit et surgit pour frapper.
	if monstre.get("cache"):
		_tour_cache(combat_doc, monstre, grid)
		_avancer_tour(combat_doc)
		return
	# PIÈGES du joueur à portée : il les flaire (ou non) avant de choisir ses pas.
	_flairer_pieges(combat_doc, monstre)
	profil = _profil_arme_monstre(monstre)
	portee = max(1, int(profil.get("portee", monstre.get("portee", 1))))

	# Cible résolue en début de tour : le joueur vivant le plus proche. Aucun joueur
	# visible = tous furtifs non détectés → jet de détection sur le plus proche, puis
	# chasse/errance en cas d'échec (comportement furtivité inchangé).
	joueur = _cible_joueur(combat_doc, monstre)
	if joueur is None:
		furtifs = [j for j in _joueurs_vivants(combat_doc) if j.get("furtif")]
		cible_furtive = min(furtifs, key=lambda j: _cheby(monstre, j)) if furtifs else None
		if cible_furtive is None or not _tenter_detection(combat_doc, monstre, cible_furtive):
			if not _se_resserrer(combat_doc, monstre, grid):
				_chasse_ou_erre(combat_doc, monstre, grid)
			_avancer_tour(combat_doc)
			return
		joueur = cible_furtive
	# OUBLI : il a perdu sa cible — le joueur le plus lointain devient la sienne.
	oublieux = _entree_etat(monstre, "oubli") is not None
	joueur = _cible_oubliee(combat_doc, monstre, joueur)

	# TYPE D'IA (tags `ia_*`, utils/ia_monstre) : défaut = brute / plus proche / jamais de fuite.
	ia = ia_monstre.ia_de(monstre)
	dep = ia["deplacement"]
	recule = not ia_monstre.berserker(ia)   # un berserker ne recule jamais

	# EMBUSCADE : immobile et silencieux tant qu'il dort.
	if dep == "embuscade" and not _embuscade_eveillee(combat_doc, monstre, ia):
		_avancer_tour(combat_doc)
		return
	# FUITE : sous son seuil de PV, il s'éloigne de tout joueur ; acculé, il se bat.
	if ia_monstre.doit_fuir(ia, monstre):
		pas = _fuir(combat_doc, monstre, joueur, grid)
		if pas:
			combat_doc["log"].append(_avec_etat({
				"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "move",
				"texte": f"{monstre['nom']} prend la fuite ({pas} case(s)).",
			}, monstre))
			_avancer_tour(combat_doc)
			return

	# CAPACITÉ (souffle, regard, cri…) : tentée d'abord depuis sa case — un dragon souffle
	# de loin —, sinon après son déplacement. Une seule par tour (`capacite_lancee`).
	depart = dict(monstre["pos"])
	_tenter_capacite_monstre(combat_doc, monstre, grid)
	bondi = monstre["pos"] != depart   # saut d'une pièce portée : il frappe là où il paraît
	if not monstre["vivant"] or combat_doc["status"] != "active":
		_avancer_tour(combat_doc)
		return
	if joueur.get("currentPV", 0) <= 0 or bondi:
		joueur = _cible_joueur(combat_doc, monstre)
		if oublieux and not bondi:
			joueur = _cible_oubliee(combat_doc, monstre, joueur)
		if joueur is None:
			_avancer_tour(combat_doc)
			return

	# Phase déplacement, selon le type d'IA. Défaut : se rapprocher du joueur, ou s'en
	# écarter s'il est armé à distance et déjà trop proche (`_deplacement_ia`).
	vers = joueur
	if dep == "protecteur" and (allie := _allie_a_couvrir(combat_doc, monstre)) is not None:
		vers = allie
		steps, verbe = _rejoindre(combat_doc, monstre, allie, grid,
								  ia_monstre.DISTANCE_PROTECTEUR), "se porte auprès de"
	elif dep == "embuscade" and not bondi and _hors_laisse(monstre, joueur, ia, portee):
		vers = {"nom": "son poste"}
		steps, verbe = _rejoindre(combat_doc, monstre, {"pos": monstre["poste"]}, grid, 0), "regagne"
	elif dep == "meute" and not jetons.est_grand(monstre):
		steps, verbe = _approche_meute(combat_doc, monstre, joueur, grid, profil)
	elif dep == "artilleur":
		profil_dep = dict(profil, portee=_portee_visee_monstre(monstre, profil), ranged=recule)
		steps, verbe = _deplacement_ia(combat_doc, monstre, joueur, grid, profil_dep)
	else:
		steps, verbe = _deplacement_ia(combat_doc, monstre, joueur, grid, profil)
	# Mort en chemin (zone persistante) : la ligne de brûlure porte déjà sa position.
	if steps > 0 and monstre["vivant"]:
		# Le jeton ne saute plus à sa case d'arrivée dès la réponse : il y glisse quand
		# cette ligne est révélée, puis frappe. Le chemin case par case n'est pas rejoué
		# (un seul log `move` agrégé par tour) — c'est un glissement, pas une marche.
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": monstre["nom"],
			"kind": "move",
			"texte": f"{monstre['nom']} {verbe} {vers.get('nom', 'son poste')} ({steps} case(s)).",
		}, monstre))
	_tenter_capacite_monstre(combat_doc, monstre, grid)
	if vers is joueur and joueur is not None and joueur.get("currentPV", 0) > 0:
		_percer_mur(combat_doc, monstre, joueur, grid, profil, portee)

	# Phase attaque : frapper tant qu'à portée et qu'il reste des actions. Si la cible
	# tombe (KO) en cours de tour, le monstre se rabat sur le joueur visible suivant.
	# HIT AND RUN : un coup (n avec `ia_hit_and_run_<n>`), puis il se replie avec ce qui lui
	# reste de jambes (la moitié de son déplacement au plus avec `_<n>`).
	coups = 0
	while (combat_doc["status"] == "active" and monstre["vivant"]
		   and monstre["actions_restantes"] > 0
		   and not (dep == "hit_and_run" and recule and coups >= ia_monstre.coups_hit_and_run(ia))):
		if joueur is None or joueur.get("currentPV", 0) <= 0:
			joueur = _cible_joueur(combat_doc, monstre)
			if oublieux:
				joueur = _cible_oubliee(combat_doc, monstre, joueur)
		if joueur is None or _cheby(monstre, joueur) > portee:
			break
		if _coup_de_queue_possible(grid, monstre, joueur):
			# Dans son dos, au contact de sa QUEUE : il frappe sans pivoter (utils/parties_corps).
			_do_monster_attack(combat_doc, monstre, joueur, dict(
				profil or _PROFIL_MAINS_NUES_MONSTRE, portee=monstre.get("portee", 1),
				facteur_degats=parties_corps.COUP_DE_QUEUE_FACTEUR))
			coups += 1
			continue
		if not _pret_a_frapper(combat_doc, monstre, joueur, grid):
			break
		_do_monster_attack(combat_doc, monstre, joueur, profil)   # décompte l'action lui-même
		coups += 1
	if dep == "hit_and_run" and recule and coups and joueur is not None and monstre["vivant"]:
		pas = _fuir(combat_doc, monstre, joueur, grid,
					ia_monstre.repli_hit_and_run(ia, monstre.get("deplacement", 1)))
		if pas:
			combat_doc["log"].append(_avec_etat({
				"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "move",
				"texte": f"{monstre['nom']} se replie hors d'atteinte ({pas} case(s)).",
			}, monstre))

	_avancer_tour(combat_doc)


# ── Types d'IA : briques de déplacement (utils/ia_monstre) ─────────────────────

def _embuscade_eveillee(combat_doc: dict, monstre: dict, ia: dict) -> bool:
	"""Un embusqué se réveille quand un joueur VISIBLE entre dans son rayon, quand on
	l'attaque (`_marquer_agression`) ou quand on le provoque. Son poste = la case où il
	attendait (posé à son premier tour, avant tout pas)."""
	monstre.setdefault("poste", dict(monstre["pos"]))
	if monstre.get("eveille"):
		return True
	rayon = int(ia.get("rayon") or ia_monstre.RAYON_EMBUSCADE_DEFAUT)
	proches = [j for j in _cibles_visibles(combat_doc, monstre) if _cheby(monstre, j) <= rayon]
	if _provocateur(combat_doc, monstre) is None and not proches:
		return False
	monstre["eveille"] = True
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "sys",
		"texte": f"{monstre['nom']} surgit de sa cachette !",
	}, monstre))
	return True


def _hors_laisse(monstre: dict, cible: dict, ia: dict, portee: int) -> bool:
	"""La cible est-elle trop loin du POSTE pour qu'un embusqué l'y frappe sans quitter sa
	laisse (rayon + `LAISSE_MARGE`) ? Il regagne alors son poste au lieu de la poursuivre."""
	poste = monstre.get("poste")
	if not poste:
		return False
	laisse = int(ia.get("rayon") or ia_monstre.RAYON_EMBUSCADE_DEFAUT) + ia_monstre.LAISSE_MARGE
	return _cheby({"pos": poste}, cible) > laisse + portee


def _fuir(combat_doc: dict, monstre: dict, menace: dict, grid: dict,
		  max_pas: int | None = None) -> int:
	"""S'éloigne de `menace` avec tout son déplacement restant (`max_pas` cases au plus) ;
	rend le nombre de pas."""
	pas = 0
	limite = 100 if max_pas is None else min(100, int(max_pas))
	while (combat_doc["status"] == "active" and _debout(monstre)
		   and monstre["cells_moved"] < monstre.get("deplacement", 1) and pas < limite):
		if not _monster_step_away(combat_doc, monstre, menace, grid, 99):
			break
		pas += 1
	return pas


def _rejoindre(combat_doc: dict, monstre: dict, but: dict, grid: dict, distance: int) -> int:
	"""Marche vers `but` (allié à couvrir, ou case de poste : `{"pos": …}`) jusqu'à en être à
	`distance` au plus ; rend le nombre de pas."""
	case = "id" not in but
	pas = 0
	while (combat_doc["status"] == "active" and _debout(monstre)
		   and _cheby(monstre, but) > distance
		   and monstre["cells_moved"] < monstre.get("deplacement", 1) and pas < 100):
		if not _monster_step_toward(combat_doc, monstre, but, grid, jusqu_a_la_case=case):
			break
		pas += 1
	return pas


def _allie_a_couvrir(combat_doc: dict, monstre: dict) -> dict | None:
	"""Protecteur : le monstre allié le plus blessé, s'il est hors de sa portée de garde."""
	allie = ia_monstre.le_plus_blesse([m for m in combat_doc["monstres"] if m is not monstre])
	if allie is None or _cheby(monstre, allie) <= ia_monstre.DISTANCE_PROTECTEUR:
		return None
	return allie


def _portee_visee_monstre(monstre: dict, profil: dict) -> int:
	"""Artilleur : la plus grande portée entre son arme et ses capacités payables."""
	portee = max(1, int(profil.get("portee", monstre.get("portee", 1)) or 1))
	caracts = caracts_effectives(monstre)
	recharges = monstre.get("recharges") or {}
	for cap in capacites_monstre.actives_du_monstre(monstre, get_doc):
		if (cap["cible"] == "ennemi" and recharges.get(cap["id"], 0) <= 0
				and cap.get("cout_pm", 0) <= _eff_int(monstre.get("currentPM"))):
			portee = max(portee, int(portee_effective(cap, caracts) or 1))
	return portee


def _approche_meute(combat_doc: dict, monstre: dict, cible: dict, grid: dict, profil: dict) -> tuple:
	"""Meute : vise la case voisine de la cible la mieux placée — dos > flanc > face, une
	case déjà visée par un congénère pénalisée (`ia_monstre.score_case_meute`) — et y marche.
	Déjà au contact, ou aucune case libre : déplacement ordinaire."""
	portee = max(1, int(profil.get("portee", monstre.get("portee", 1)) or 1))
	if _cheby(monstre, cible) <= portee and _vue_acteurs(grid["cells"], monstre, cible):
		return 0, "avance vers"
	cells, dims = grid["cells"], grid["dims"]
	bloque = _occupied_set(combat_doc, exclude=monstre) | _cases_evitees(combat_doc, monstre)
	visees = {tuple(m["case_visee"]) for m in combat_doc["monstres"]
			  if m is not monstre and m.get("vivant") and m.get("case_visee")}
	fx, fy = _axe_acteur(cible)
	tx, ty = cible["pos"]["x"], cible["pos"]["y"]
	flying, ailes = _can_fly(monstre), _ailes_deployees(monstre)
	candidates = []
	for dx, dy in MOVE_OFFSETS:
		x, y = tx + dx, ty + dy
		if not (0 <= x < dims["x"] and 0 <= y < dims["y"]) or (x, y) in bloque:
			continue
		if not _walkable(cells, x, y, flying, ailes):
			continue
		score = ia_monstre.score_case_meute(dx * fx + dy * fy, (x, y) in visees)
		candidates.append((-score, _cheby(monstre, {"pos": {"x": x, "y": y}}), (x, y)))
	if not candidates:
		return _deplacement_ia(combat_doc, monstre, cible, grid, profil)
	_, _, case = min(candidates)
	monstre["case_visee"] = list(case)
	pas = _rejoindre(combat_doc, monstre, {"pos": {"x": case[0], "y": case[1]}}, grid, 0)
	if _cheby(monstre, cible) > portee:
		# Chemin de flanc bouché : il finit son approche par le plus court.
		suite, _ = _deplacement_ia(combat_doc, monstre, cible, grid, profil)
		pas += suite
	return pas, "encercle"


def _frapper_monstre(combat_doc: dict, attaquant: dict, monstre: dict, profil: dict) -> tuple:
	"""Résout UNE attaque d'un acteur du camp du joueur sur un monstre, selon un profil d'attaque :
	jet, localisation, dégâts, ligne de journal (kill/hit/miss) et effet d'arme. Renvoie
	`(result, jet)`.

	Partagé par l'action `attaquer` du joueur et le tour de la personne escortée qui se défend
	(`_run_defenseur_turn`) : même jet, même formule, même journal — aucun coup gratuit.
	⚠️ Le DÉCOMPTE reste à l'appelant (furtivité, `attaques`, fumble, victoire) : la personne
	escortée n'est jamais furtive, et l'ordre des lignes de journal du joueur ne doit pas bouger.
	Ni portée ni ligne de vue ne sont contrôlées ici.

	⚠️ COMBAT À DEUX ARMES (`coups_du_profil`) : un coup PAR ARME, main droite d'abord, sous
	les mêmes règles ; la furtivité est évaluée UNE fois, pour toute l'attaque (les deux jets en
	profitent) ; un coup dont l'arme n'atteint pas la cible est sauté ; si le premier tue, le
	second est perdu. `result` agrège les coups (`coups` = le détail), `jet.fumble` vaut si
	l'UN des jets est un échec critique — l'appelant n'applique qu'une pénalité.
	"""
	furtif = _attaque_furtive(attaquant, monstre)
	_marquer_agression(monstre, attaquant, combat_doc, furtif)
	coups = coups_du_profil(attaquant, profil)
	if len(coups) > 1 and attaquant.get("pos") and monstre.get("pos"):
		dist = _cheby(attaquant, monstre)
		a_portee = [c for c in coups if int(c[0].get("portee", 1) or 1) >= dist]
		coups = a_portee or coups
	resultats, jets = [], []
	for sous, skill, notation in coups:
		if resultats and (not monstre.get("vivant", True) or monstre.get("currentPV", 0) <= 0):
			break
		r, j = _frapper_monstre_coup(combat_doc, attaquant, monstre, sous, skill, notation, furtif)
		resultats.append(r)
		jets.append(j)
	if len(resultats) == 1:
		return resultats[0], jets[0]
	touches = [r for r in resultats if r.get("hit")]
	result = dict(touches[-1] if touches else resultats[-1])
	result["hit"] = bool(touches)
	if touches:
		result["dmg"] = sum(r.get("dmg", 0) for r in touches)
		result["critique"] = any(r.get("critique") for r in touches)
	result["coups"] = resultats
	jet = dict(jets[0], fumble=any(j.get("fumble") for j in jets))
	return result, jet


VENIN_ARME_DUREE = 3   # tours du porteur, comme les poisons d'arme du jeu


def _frapper_monstre_coup(combat_doc: dict, attaquant: dict, monstre: dict, profil: dict,
						  skill: int, notation: str, furtif: bool) -> tuple:
	"""UN coup d'une arme (cf. `_frapper_monstre`) : jet, localisation, dégâts, journal,
	effet d'arme. `skill`/`notation` viennent de `coups_du_profil`, `furtif` de l'attaque."""
	seuil = _hit_threshold(skill - _malus_provoque(combat_doc, attaquant, monstre), _defense_physique(monstre))
	jet = _resoudre_jet(attaquant, monstre, seuil, furtif=furtif, arme=profil)
	roll = jet["roll"]
	if not jet["touche"]:
		combat_doc["log"].append(_avec_vfx({
			"tour": combat_doc["tour"],
			"acteur": attaquant["nom"],
			"kind": "fumble" if jet["fumble"] else "miss",
			"texte": (
				f"{attaquant['nom']} rate LAMENTABLEMENT son attaque sur {monstre['nom']} ! "
				f"(jet {roll} / seuil {seuil})"
				if jet["fumble"] else
				f"{attaquant['nom']} rate son attaque sur {monstre['nom']} ! (jet {roll} / seuil {seuil})"
			),
		}, "fumble" if jet["fumble"] else "miss", monstre.get("id", ""),
			acteur_id=attaquant.get("id", "")))
		return {"hit": False, "fumble": jet["fumble"], "roll": roll, "seuil": seuil}, jet

	zone, ou = localiser_coup(attaquant, monstre)
	dmg = calculer_degats(attaquant, monstre, notation, jet["mult_degats"],
						  profil.get("toucher", "cc"), zone=zone,
						  perce_armure=_eff_int(profil.get("perce_armure")))
	avant_pv = monstre["currentPV"]
	monstre["currentPV"] = max(0, monstre["currentPV"] - dmg)
	_ailes_touchees(combat_doc, monstre, zone, avant_pv)
	_concentration_monstre(combat_doc, monstre, attaquant, dmg)
	# L'animation suit le MODE de l'arme (cac/jet/tir), avec celle de l'arme elle-même en
	# priorité : le profil la porte depuis le snapshot, aucun doc n'est relu ici.
	anim_arme = profil.get("animation")
	# Critique dû à la furtivité : « une ATTAQUE SOURNOISE [CRITIQUE] » (libelle_sournois).
	sournois = libelle_sournois(jet)
	critique = f"une {sournois}" if sournois else "un COUP CRITIQUE"
	if monstre["currentPV"] <= 0:
		monstre["vivant"] = False
		texte = (f"{attaquant['nom']} porte {critique} et élimine {monstre['nom']} !"
				 if jet["critique"] else
				 f"{attaquant['nom']} élimine {monstre['nom']} !")
		kind = "kill"
	else:
		texte = (
			f"{attaquant['nom']} porte {critique} à {monstre['nom']}{ou} : {dmg} dégâts ! "
			f"(jet {roll} — PV : {monstre['currentPV']}/{monstre['pv_max']})"
			if jet["critique"] else
			f"{attaquant['nom']} touche {monstre['nom']}{ou} pour {dmg} dégâts ! "
			f"(PV : {monstre['currentPV']}/{monstre['pv_max']})"
		)
		kind = "crit" if jet["critique"] else "hit"
	combat_doc["log"].append(_avec_etat(_avec_vfx({
		"tour": combat_doc["tour"],
		"acteur": attaquant["nom"],
		"kind": kind,
		"texte": texte,
	}, profil.get("mode", "cac"), monstre.get("id", ""), anim_arme, attaquant.get("id", "")),
		monstre))
	# Après la mise à jour de `vivant` : le chokepoint refuse une cible morte.
	effet_arme = _appliquer_effet_arme(combat_doc, attaquant, monstre, profil)
	_vol_de_vie(combat_doc, attaquant, profil, avant_pv - monstre["currentPV"])
	if _eff_int(attaquant.get("venin_arme")):
		# LAME VENIMEUSE (passive) : poison (PV/tour) à chaque coup porté, rafraîchi sans cumul.
		_appliquer_effet_sur_cible(
			combat_doc, monstre, {"id": "venin_arme", "nom": "Venin de lame", "icon": "🗡️"},
			{"regen_pv": -_eff_int(attaquant["venin_arme"]), "duree": VENIN_ARME_DUREE},
			combat_doc["tour"])
	result = {"hit": True, "dmg": dmg, "critique": jet["critique"],
			  "cible": monstre["nom"], "cible_pv": monstre["currentPV"]}
	if effet_arme:
		result["effet_arme"] = {"nom": effet_arme.get("nom"),
								"restants": effet_arme.get("restants")}
	return result, jet


def _run_defenseur_turn(combat_doc: dict, joueur: dict, grid: dict) -> None:
	"""Tour d'une personne escortée qui SAIT SE DÉFENDRE (`se_defend`) ou d'un guide local — joué par le serveur,
	comme celui d'un monstre, et ne rend donc jamais la main au client.

	Elle ne fait JAMAIS un pas : la couvrir reste l'affaire du joueur. Elle frappe, à l'allonge
	de son arme de mêlée, l'ennemi au contact le plus entamé (le premier en cas d'égalité),
	tant qu'il lui reste des actions. Personne à portée ⇒ elle passe, sans ligne de journal
	(sinon une ligne par tour pour ne rien dire).

	Budget, jet, fumble et victoire sont ceux du joueur (`_frapper_monstre`) : aucun coup
	gratuit. ⚠️ Elle reste `jouable: False` — sa survie n'empêche pas la défaite
	(`_combattants_vivants`) : elle ne bouge pas, un groupe à terre ne gagnerait jamais."""
	_reset_turn_budget(joueur, combat_doc)
	if joueur.get("currentPV", 0) <= 0 or combat_doc["status"] != "active":
		_avancer_tour(combat_doc)   # tombée dans une zone persistante en début de tour
		return
	profil = _profil_attaque(joueur, "cac")
	portee = max(1, int(profil.get("portee", 1)))
	safety = 0
	while (combat_doc["status"] == "active" and joueur.get("currentPV", 0) > 0
		   and joueur["actions_restantes"] > 0 and safety < 100):
		safety += 1
		cibles = [m for m in combat_doc["monstres"]
				  if m["vivant"] and _cheby(joueur, m) <= portee
				  and _vue_acteurs(grid["cells"], joueur, m)]
		if not cibles:
			break
		# Une cible devant d'abord ; dans le dos, elle pivote (`_pret_a_frapper`).
		monstre = min(cibles, key=lambda m: (_dans_le_dos(joueur, m), m["currentPV"]))
		if not _pret_a_frapper(combat_doc, joueur, monstre, grid):
			break
		_, jet = _frapper_monstre(combat_doc, joueur, monstre, profil)
		joueur["attaques"] = joueur.get("attaques", 0) + 1
		_refresh_actions(joueur)
		# Après le décompte de l'attaque : un fumble coûte une action de PLUS.
		if jet["fumble"]:
			_appliquer_fumble(combat_doc, joueur)
		_check_victory(combat_doc)

	_avancer_tour(combat_doc)


def _run_invocation_turn(combat_doc: dict, invoc: dict, grid: dict) -> None:
	"""Tour d'une créature INVOQUÉE — joué par le serveur, comme celui d'un monstre : elle
	fonce sur l'ennemi vivant le plus proche (A*, mêmes règles de terrain et de `nav`) puis
	frappe tant qu'il lui reste des actions.

	Miroir exact de `_run_monster_turn`, camp inversé et sans furtivité (une créature
	appelée à grand bruit ne surprend personne, et aucun monstre ne se cache d'elle). Budget,
	jet, fumble et victoire passent par les chokepoints du joueur (`_frapper_monstre`) :
	aucun coup gratuit.

	DURÉE : décomptée à la FIN de son tour, de sorte qu'une créature appelée pour `duree`
	tours agisse exactement `duree` fois — celui de son apparition compris."""
	_reset_turn_budget(invoc, combat_doc)
	# Tombée en commençant son tour dans une zone persistante : elle ne joue pas.
	if not _debout(invoc) or combat_doc["status"] != "active":
		_avancer_tour(combat_doc)
		return
	# `_profil_arme_monstre` : une invocation HUMANOÏDE garde son arme (cf.
	# `build_invocation_snapshot`), les autres retombent sur le `cac` mains nues posé
	# à sa création — même sélecteur que `_run_monster_turn`, camp inversé.
	profil = _profil_arme_monstre(invoc)
	portee = max(1, int(profil.get("portee", 1)))

	cibles = [m for m in combat_doc["monstres"] if m["vivant"]]
	cible = min(cibles, key=lambda m: _cheby(invoc, m)) if cibles else None

	steps, verbe = (0, "bondit vers")
	if cible is not None:
		steps, verbe = _deplacement_ia(combat_doc, invoc, cible, grid, profil)
		if verbe == "avance vers":
			verbe = "bondit vers"   # même flair qu'avant pour l'approche
	if steps > 0 and _debout(invoc):
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": invoc["nom"],
			"kind": "move",
			"texte": f"{invoc['nom']} {verbe} {cible['nom']} ({steps} case(s)).",
		}, invoc))

	safety = 0
	while (combat_doc["status"] == "active" and _debout(invoc)
		   and invoc["actions_restantes"] > 0 and safety < 100):
		safety += 1
		if cible is None or not cible["vivant"]:
			vivants = [m for m in combat_doc["monstres"] if m["vivant"]]
			cible = min(vivants, key=lambda m: _cheby(invoc, m)) if vivants else None
		if (cible is None or _cheby(invoc, cible) > portee
				or not _pret_a_frapper(combat_doc, invoc, cible, grid)):
			break
		_, jet = _frapper_monstre(combat_doc, invoc, cible, profil)
		invoc["attaques"] = invoc.get("attaques", 0) + 1
		_refresh_actions(invoc)
		if jet["fumble"]:
			_appliquer_fumble(combat_doc, invoc)
		_check_victory(combat_doc)

	# ⚠️ Une créature TENUE par un sort maintenu ne compte plus ses tours : c'est l'entretien
	# en PM qui la garde là (cf. `_payer_maintiens`), et c'est le défaut de paiement qui la
	# renvoie. Continuer le compte à rebours la ferait disparaître alors que son invocateur
	# paie toujours — deux horloges pour une seule créature, dont la plus courte gagnerait.
	if not invoc.get("sort_maintenu"):
		invoc["invocation_restants"] = int(invoc.get("invocation_restants", 1)) - 1
		if invoc["invocation_restants"] <= 0:
			_dissiper_invocation(combat_doc, invoc,
								 f"{invoc['nom']} retourne d'où il vient — l'appel est épuisé.")

	_avancer_tour(combat_doc)


def _resolve_until_player(combat_doc: dict, grid: dict, start_at_current: bool = False) -> None:
	"""Run monster turns until it's a player's turn.

	start_at_current=True  : process the actor at acteur_courant_index first (combat init).
	start_at_current=False : advance past the current actor first (after player action).

	Les personnes escortées qui se défendent et les créatures INVOQUÉES (`joueur_*` à
	`jouable: False`) sont jouées ICI, comme des monstres : la main ne s'arrête jamais sur
	elles. C'est aussi ici que les invocations expirées quittent le combat.
	"""
	ordre = combat_doc["ordre_initiative"]
	# Garde-fou de boucle. Une itération est consommée par : un tour de monstre, de défenseur
	# ou d'invocation, un joueur à terre ou un monstre mort qu'on saute — et désormais un
	# tour de CANALISATION, sauté parce que l'incantation a mangé tout le budget. Ce dernier
	# poste dépend du CONTENU (un sort peut demander jusqu'à INCANTATION_PA_MAX PA, soit
	# autant de tours sautés pour un lanceur), d'où la marge explicite : sans elle, un groupe
	# de mages sur un sort très long épuiserait le compteur et sortirait, en silence, sur un
	# combat figé.
	max_iter = len(ordre) * (20 + INCANTATION_PA_MAX)

	if not start_at_current:
		# Move past current actor before entering the loop
		_avancer_tour(combat_doc)

	for _ in range(max_iter):
		# Lot 3 : jumeaux, vengeurs, rages, phases des boss — après chaque tour joué.
		_reactions_elites(combat_doc, grid)
		if combat_doc["status"] != "active":
			break
		# Invocations dissipées ou abattues : elles quittent le combat ICI, seul endroit qui
		# puisse remettre `acteur_courant_index` d'aplomb après un retrait. ⚠️ `ordre` est
		# relu juste après — la purge remplace la liste, elle ne la mute pas en place.
		_purger_invocations(combat_doc)
		ordre = combat_doc["ordre_initiative"]
		if not ordre:
			break
		if combat_doc["acteur_courant_index"] >= len(ordre):
			combat_doc["acteur_courant_index"] = 0
		actor_id = ordre[combat_doc["acteur_courant_index"]]
		if actor_id.startswith("joueur_"):
			joueur = _get_joueur(combat_doc, actor_id)
			if joueur and joueur.get("currentPV", 0) > 0:
				# ⚠️ `is False` STRICTEMENT : un joueur ordinaire ne porte pas la clé.
				if joueur.get("est_invocation"):
					_run_invocation_turn(combat_doc, joueur, grid)
					continue
				if joueur.get("jouable") is False:
					_run_defenseur_turn(combat_doc, joueur, grid)
					continue
				# ⚠️ C'est `_reset_turn_budget` qui prélève l'entretien des sorts maintenus
				# ET fait avancer une incantation longue : le budget qu'il rend peut donc
				# être déjà entièrement mangé quand il revient.
				_reset_turn_budget(joueur, combat_doc)
				# Tombé en commençant son tour dans une zone persistante (Mur de feu) : il
				# est à terre, son tour est sauté comme celui de tout joueur KO.
				if joueur.get("currentPV", 0) <= 0:
					_avancer_tour(combat_doc)
					continue
				# ÉTAT MENTAL posé par un monstre (compétence innée d'un boss) : tour perdu.
				if _tour_perdu_joueur(combat_doc, joueur):
					_avancer_tour(combat_doc)
					continue
				if joueur["actions_restantes"] <= 0:
					# CANALISATION : la main ne va PAS au client. Il n'aurait aucune action
					# à jouer et `resolve_action` lui refuserait tout, `passer` compris —
					# le joueur resterait devant une interface morte.
					# ⚠️ On teste le BUDGET, jamais un drapeau « canalise » : un lanceur dont
					# l'entretien vient d'échouer (plus de PM, incantation rompue) a retrouvé
					# son budget et doit rejouer normalement. Un drapeau le sauterait à vie.
					# ⚠️ `_avancer_tour` AVANT `continue` : sans lui on tourne sur le même
					# index, `max_iter` s'épuise en silence et le combat ressort avec la main
					# plantée sur le lanceur — tous les boutons éteints, partie bloquée.
					_avancer_tour(combat_doc)
					continue
				break
			# Joueur KO (à terre) : son tour est sauté, comme un monstre mort.
			_avancer_tour(combat_doc)
			continue
		monstre = _get_monstre(combat_doc, actor_id)
		if not monstre or not monstre["vivant"]:
			# Dead monster — skip
			_avancer_tour(combat_doc)
			continue
		_run_monster_turn(combat_doc, monstre, grid)


def _advance_and_resolve(combat_doc: dict, grid: dict) -> None:
	"""After a player action: advance past the player and resolve all monster turns."""
	_resolve_until_player(combat_doc, grid, start_at_current=False)


def resolve_first_turns(combat_doc: dict) -> None:
	"""Called after combat creation: if monsters go first, resolve their turns."""
	_resolve_until_player(combat_doc, get_combat_grid(combat_doc), start_at_current=True)


# ── API publique ────────────────────────────────────────────────────────────

def _lancer_capacite(combat_doc: dict, joueur: dict, sdoc: dict, effets: dict,
					 cible_id: str | None, dx, dy, grid: dict, kind: str = "sort") -> tuple:
	"""Résout une CAPACITÉ qui PART — sort ou compétence : les quatre familles de
	lancement, et rien d'autre.

	CHOKEPOINT PARTAGÉ par les QUATRE chemins qui font partir une capacité : le lancement
	direct d'un sort, celui d'une compétence, et la fin d'une INCANTATION LONGUE de l'un ou
	de l'autre, qui se résout des tours plus tard depuis `_avancer_incantation`. Tous
	doivent aboutir au même état : des copies divergeraient au premier effet ajouté — c'est
	exactement ce qui était arrivé aux gardes d'éligibilité.

	`kind` ne sert qu'à choisir le PROFIL (cf. `PROFIL_SORT` / `PROFIL_COMPETENCE`) : les
	dés et l'allonge empruntés à l'arme, les textes de journal et la clé de résultat. Toute
	la mécanique — saut, lien de vie, zones, furtivité, entretien — est commune.

	⚠️ Ne touche NI le compteur d'actions, NI la charge (composants), NI le fumble, NI la
	victoire : tout cela appartient au LANCEMENT et se paie une seule fois, alors qu'une
	incantation longue traverse plusieurs tours. L'appelant s'en charge.
	⚠️ Les PM de lancement sont débités ICI pour un sort instantané ; une incantation
	longue les a déjà versés par tranches (`pm_verses`) et passe `cout_pm` à 0.

	Rend `(resultat, jet)` — `jet` renseigné par la seule branche offensive.
	"""
	profil = _profil_de(kind)
	cle = profil["cle"]
	nom_capacite = sdoc.get("nom", profil["nom_defaut"])
	# PM sous la CHARGE du lanceur (utils/charge_magie) : un porteur bardé canalise moins
	# bien. Même fonction que la garde de `resolve_action`, sinon un sort serait proposé
	# à un prix et débité à un autre. ⚠️ Une incantation longue arrive ici avec `cout_pm`
	# déjà à 0 (ses PM sont partis par tranches) : la pénalité ne s'applique pas deux fois.
	cout_pm = _cout_pm_charge(joueur, sdoc)
	# Une compétence ne porte jamais de bloc `invocation` (`normaliser_competence` ne le
	# lit pas) : le `.get` suffit, aucune garde par type n'est nécessaire.
	invocation = sdoc.get("invocation") or None
	jet = None   # renseigné seulement par la branche offensive (jet de toucher)
	zone_persistante = None   # (monstre, notation, mode_jet) — branche offensive seulement
	# ⚠️ Le SAUT se valide AVANT le moindre débit : sa destination est désignée par le
	# joueur, donc refusable, et la règle du moteur est constante — un sort qui ne part pas
	# ne se paie pas. La branche qui l'exécute revalidera, c'est le même chokepoint.
	if effets.get("saut"):
		sauteur = (_get_joueur(combat_doc, cible_id) if sdoc.get("cible") == "allie"
				   else joueur)
		if sauteur is not None:
			erreur = _verifier_saut(combat_doc, sauteur, effets, dx, dy, grid)
			if erreur:
				return erreur, None
	# ÉCHANGE DE PLACE : validé lui aussi AVANT tout débit et tout soutien appliqué, avec un
	# allié comme avec un ennemi. Une cible absente, hors de portée ou à terre est refusée
	# plus bas par la garde de sa branche, avant que rien ne soit posé.
	if effets.get("echange") and sdoc.get("cible") in ("allie", "ennemi"):
		partenaire = None
		if cible_id:
			partenaire = (_get_joueur(combat_doc, cible_id) if sdoc.get("cible") == "allie"
						  else _get_monstre(combat_doc, cible_id))
		if partenaire is not None:
			erreur = _verifier_echange(combat_doc, joueur, partenaire, grid)
			if erreur:
				return erreur, None
	if sdoc.get("mur"):
		# MUR (utils/murs.py) : ne vise personne, dresse un obstacle — exclusif des autres
		# branches, comme l'invocation ; refusé avant tout débit.
		cases, erreur = _verifier_mur(combat_doc, joueur, sdoc, dx, dy, grid, profil)
		if erreur:
			return erreur, None
		_debiter_pm(combat_doc, joueur, cout_pm, sdoc)
		return {cle: nom_capacite, "mur": _dresser_mur(combat_doc, joueur, sdoc, cases, profil)}, None
	if effets.get("echo"):
		sdoc, effets, kind_echo = _capacite_en_echo(joueur, sdoc)
		if sdoc is None:
			return {"error": "Aucune capacité ennemie ne vous a encore frappé."}, None
		return _lancer_capacite(combat_doc, joueur, sdoc, effets, cible_id, None, None, grid,
								kind_echo)
	if invocation:
		# INVOCATION : le sort ne vise personne, il ajoute des combattants. Testée AVANT
		# `cible`, qui ne décrit pas ce qu'elle fait (une invocation est `soi` par défaut,
		# mais elle ne se pose rien sur soi).
		# ⚠️ Aucune case libre autour du lanceur ⇒ le sort NE PART PAS : ni PM, ni action.
		# Le contraire ferait payer plein tarif une incantation dont il ne sort rien, et
		# c'est le seul échec ici qui ne doit rien à un jet de dés.
		# ⚠️ EXCLUSIF des trois autres branches : un sort qui invoque n'applique aucun de
		# ses `effets`. Ce qu'il produit est la créature, pas un buff — et lui laisser les
		# deux ferait d'une invocation le meilleur sort de soi du jeu, pour le même coût.
		crees = invoquer(combat_doc, joueur, sdoc, grid)
		if not crees:
			return {"error": "Aucune place autour de vous pour faire apparaître la créature."}, None
		_debiter_pm(combat_doc, joueur, cout_pm, sdoc)
		noms = ", ".join(c["nom"] for c in crees)
		# Tenue par concentration, la créature ne décompte pas ses tours : annoncer sa
		# `duree` serait faux (cf. `_enregistrer_concentration`).
		tenue = ("tenu par concentration" if est_maintenu(sdoc)
				 else f"{crees[0]['invocation_restants']} tour(s)")
		# Animation PROPRE au sort seulement, jouée sur le LANCEUR : canal `invocation`
		# absent de COMBAT_ANIMATIONS_DEFAUT, donc aucun défaut ne s'y substitue — un sort
		# sans `animation` reste muet, comme avant.
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "sys",
			"texte": f"{joueur['nom']} {profil['verbe']} {nom_capacite} : {noms} "
					 f"répond à l'appel ({tenue}).",
		}, "invocation", joueur.get("id", ""), sdoc.get("animation")), joueur))
		result = {cle: nom_capacite,
				  "invoques": [{"id": c["id"], "nom": c["nom"],
								"restants": c["invocation_restants"]} for c in crees]}
	elif sdoc.get("cible") == "allie":
		# Sort d'entraide : compagnon OU monture, désigné par son id de snapshot.
		# Aucun jet, aucun compteur d'attaque — seulement l'action et les PM.
		allie = _get_joueur(combat_doc, cible_id) if cible_id else None
		res_allie = _lancer_sur_allie(combat_doc, joueur, allie, sdoc, effets,
									  _portee_capacite(joueur, sdoc, profil)[0], grid)
		if "error" in res_allie:
			return res_allie, None   # PM NON débités : la capacité n'est jamais partie
		_debiter_pm(combat_doc, joueur, cout_pm, sdoc)
		result = {cle: nom_capacite, **res_allie}
		# ZONE DE SOUTIEN : les alliés que la forme ajoute au désigné, lui déjà servi.
		# ⚠️ Les gardes de `_lancer_sur_allie` (portée, ligne de vue, « à terre ») ne
		# valent que pour le DÉSIGNÉ : c'est contre lui que le sort a été autorisé.
		autres = _servir_zone_soutien(combat_doc, joueur, allie, sdoc, effets,
									  sdoc.get("zone"), grid)
		if autres:
			result["beneficiaires"] = autres
		# PARTAGE DE SOIN : le désigné ET la zone, le lanceur exclu de l'assiette.
		partage = _partager_soin(combat_doc, joueur, sdoc, effets, [res_allie] + autres)
		if partage:
			result["partage_soin"] = partage
		# LIEN DE VIE : le sort ne pose rien sur le désigné, il TISSE entre lui et le
		# lanceur. Posé après le soutien, pour que la zone serve d'abord normalement.
		_poser_lien_vie(combat_doc, joueur, allie, sdoc, effets)
		# ÉCHANGE DE PLACE (« Attention, messire ! ») : validé en tête, exécuté ici.
		if effets.get("echange"):
			echange = _echanger(combat_doc, joueur, allie, grid)
			if "error" in echange:
				return echange, None
			result.update(echange)
		# SAUT sur un allié : la case d'arrivée est celle que le joueur a désignée.
		saut = _sauter(combat_doc, joueur, allie, effets, dx, dy, grid)
		if "error" in saut:
			return saut, None
		result.update(saut)
	elif sdoc.get("cible") == "ennemi":
		# Dégâts, dégâts de PM OU part à durée : un sort offensif peut n'être qu'un debuff
		# (« −10 Ag pendant 2 tours »), il lui suffit d'avoir quelque chose à faire.
		# ⚠️ Garde partagée avec la sous-branche `ennemi` des compétences
		# (`sorts.effets_agissent_sur_cible`) : une siphonie pure (`degats_pm` seul, sans
		# le moindre dégât de PV) doit passer des deux côtés. Elle est le cœur de la
		# famille anti-lanceur.
		if not effets_agissent_sur_cible(effets):
			return {"error": profil["sans_effet"]}, None
		monstre = _get_monstre(combat_doc, cible_id) if cible_id else None
		if not monstre or not monstre["vivant"] or monstre.get("cache"):
			return {"error": "Cible invalide."}, None
		# Portée EFFECTIVE : une compétence de contact emprunte l'ALLONGE de l'arme en
		# main, comme elle en emprunte les dés (chokepoint `_portee_capacite`).
		sort_portee, est_a_distance = _portee_capacite(joueur, sdoc, profil)
		# Règles à distance identiques au jet/tir : interdit si engagé au corps à corps,
		# et exige une ligne de vue. ⚠️ Piloté par le drapeau `ranged` et non par
		# `portee > 1` : une hallebarde frappe à 2 cases EN MÊLÉE.
		# EXCEPTION : une provocation PURE se lance engagé (`provocation_pure`) — c'est au
		# contact que le garde en a besoin ; la ligne de vue, elle, reste exigée.
		if (est_a_distance and not provocation_pure(effets)
				and any(m["vivant"] and _cheby(joueur, m) <= 1 for m in combat_doc["monstres"])):
			return {"error": profil["engage"]}, None
		# Ligne de vue et dos : à distance comme au contact allongé (cf. `_peut_frapper`).
		refus = _refus_frappe(grid["cells"], joueur, monstre)
		if refus:
			return {"error": refus}, None
		if _cheby(joueur, monstre) > sort_portee:
			return {"error": "Cible hors de portée."}, None

		# La capacité part : PM débités AVANT le jet (raté = PM quand même dépensés).
		_debiter_pm(combat_doc, joueur, cout_pm, sdoc)
		# Jet porté par la DONNÉE, exactement comme pour les compétences :
		# `magique` (défaut des sorts) se résout sous toucher_magique contre la
		# pm_def ; un sort de CONTACT marqué `cc`/`cd` (« au toucher ») exige
		# d'abord de poser la main — jet martial contre la défense physique.
		mode_jet = sdoc.get("jet") or ("cc" if cle == "competence" else "magique")
		# ÉCHANGE DE PLACE à DISTANCE (cible hors contact) : le jet martial ne vaut qu'au
		# corps à corps — à distance on ne saisit personne, l'échange se résout comme un
		# SORT (`toucher_magique` contre `pm_def`). C'est la distance RÉELLE qui décide,
		# pas la portée de la capacité : au contact, le jet de la donnée s'applique.
		if effets.get("echange") and _cheby(joueur, monstre) > 1:
			mode_jet = "magique"
		# ZONE D'EFFET : la cible désignée d'abord, puis tout monstre pris dans la
		# forme (cf. utils/zones_effet.py). `zone` absente ⇒ liste d'un seul élément,
		# donc exactement le comportement d'avant.
		cibles_sort = cibles_de_zone(combat_doc, joueur, monstre, sdoc.get("zone"), grid)
		notation = _notation_capacite(joueur, sdoc, effets, profil)
		premiere_ligne = len(combat_doc.setdefault("log", []))
		# Furtivité lue AVANT le coup, pour toute l'attaque (seconde arme comprise).
		furtif_attaque = _attaque_furtive(joueur, monstre)
		result, jet = _resoudre_capacite_offensive(
			combat_doc, joueur, cibles_sort, sdoc, effets, notation,
			mode_jet, cle, profil["textes"],
			{"nom": nom_capacite, "nom_fumble": nom_capacite})
		# DEUX ARMES : une frappe martiale de COMPÉTENCE porte ses dés par la main droite,
		# puis la seconde arme frappe à son tour sur la cible désignée (`coups_du_profil`).
		if cle == "competence" and mode_jet != "magique":
			coups_sec, fumble_sec = _coups_seconde_arme(combat_doc, joueur, monstre, sdoc,
														 effets, furtif_attaque)
			if coups_sec:
				result["coups_arme"] = coups_sec
				if fumble_sec and jet is not None and not jet.get("fumble"):
					jet = dict(jet, fumble=True)   # une seule pénalité pour toute l'action
		# TIR AMI (`zone.tir_ami`) : les alliés sur la trajectoire, APRÈS les monstres.
		allies_pris = allies_de_zone(combat_doc, joueur, monstre, sdoc.get("zone"), grid)
		if allies_pris:
			result["allies_touches"] = _frapper_allies_de_zone(
				combat_doc, joueur, allies_pris, sdoc, effets, notation, mode_jet, cle,
				nom_capacite)
		# ANIMATION DE ZONE : portée par la PREMIÈRE ligne du lancement (celle de la cible
		# désignée, touchée ou non) sous `vfx_zone`, que le client joue AVANT son `vfx`.
		# Pas de ligne à elle : le journal n'a rien à dire de plus qu'« il lance ».
		vfx_zone = _vfx_de_zone(joueur, monstre, sdoc)
		if vfx_zone and len(combat_doc["log"]) > premiere_ligne:
			combat_doc["log"][premiere_ligne]["vfx_zone"] = vfx_zone
		result[cle] = nom_capacite
		# ZONE PERSISTANTE (Mur de feu) : posée plus bas, une fois la concentration inscrite.
		zone_persistante = (monstre, notation, mode_jet)

		# ÉCHANGE DE PLACE avec l'ENNEMI désigné : seulement s'il a été TOUCHÉ (un effet
		# offensif passe par le jet) et s'il est encore debout — on ne prend pas la place
		# d'un cadavre. En zone, seule la cible désignée permute. La géométrie a été validée
		# en tête, avant le débit.
		if effets.get("echange") and result.get("hit") and monstre["vivant"]:
			echange = _echanger(combat_doc, joueur, monstre, grid)
			if "error" not in echange:
				result.update(echange)

		# Incanter au contact révèle le lanceur (touché ou raté) ; à distance, seule la
		# cible tente de le repérer — foudroyée sur place, elle n'en a même pas le temps.
		_furtivite_apres_offensive(combat_doc, joueur, monstre, est_a_distance)
	else:
		# Capacité sur soi : toujours lançable ; débit PM puis part instantanée clampée.
		_debiter_pm(combat_doc, joueur, cout_pm, sdoc)
		avant_pv, avant_pm = joueur["currentPV"], joueur["currentPM"]
		joueur["currentPV"] = min(joueur["pv_max"], avant_pv + _soin_recu(joueur, int(effets.get("pv", 0) or 0)))
		joueur["currentPM"] = min(joueur["pm_max"], avant_pm + int(effets.get("pm", 0) or 0))
		pv_rendu = joueur["currentPV"] - avant_pv
		pm_rendu = joueur["currentPM"] - avant_pm
		# Part à DURÉE : empilée sur les effets vivants du snapshot (buffs de caract,
		# régén, esquive), qui recalcule aussitôt les dérivées du lanceur.
		effet_pose = _empiler_effet_combat(joueur, sdoc, effets, combat_doc["tour"])
		gains = " / ".join(s for s in (
			f"+{pv_rendu} PV" if pv_rendu else "",
			f"+{pm_rendu} PM" if pm_rendu else "",
			f"effet {effet_pose['restants']} tour(s)" if effet_pose else "",
		) if s) or "aucun effet"
		# Animation de la capacité sur le LANCEUR, canal `buff` (déclaré dans
		# COMBAT_ANIMATIONS_DEFAUT, vide par défaut) : sans animation propre ni défaut
		# réglé en base, rien ne se joue — comportement d'avant.
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "sys",
			"texte": f"{joueur['nom']} {profil['verbe']} {nom_capacite} ({gains}).",
		}, "buff", joueur.get("id", ""), sdoc.get("animation")), joueur))
		# Sort de dissimulation (effets.furtivite > 0) : pose l'état furtif et
		# remet la détection de tous les monstres à zéro.
		if int(effets.get("furtivite", 0) or 0) > 0:
			_activer_furtivite(combat_doc, joueur, int(effets["furtivite"]))
		result = {cle: nom_capacite, "pv_rendu": pv_rendu, "pm_rendu": pm_rendu,
				  "furtif": bool(joueur.get("furtif")),
				  "effets_actifs": [dict(e) for e in joueur.get("effets_actifs") or []]}
		# ZONE DE SOUTIEN autour de soi (cri de ralliement, nappe de soin) : le
		# lanceur vient d'être servi ci-dessus, la forme est ancrée sur lui et, faute
		# de cible désignée, orientée par son `facing`.
		autres = _servir_zone_soutien(combat_doc, joueur, joueur, sdoc, effets,
									  sdoc.get("zone"), grid)
		if autres:
			result["beneficiaires"] = autres
		# PARTAGE DE SOIN : la part de ce que la zone a rendu aux AUTRES.
		partage = _partager_soin(combat_doc, joueur, sdoc, effets, autres)
		if partage:
			result["partage_soin"] = partage
			result["pv_rendu"] = joueur["currentPV"] - avant_pv
		# SAUT sur soi : le cas courant de la téléportation tactique.
		saut = _sauter(combat_doc, joueur, joueur, effets, dx, dy, grid)
		if "error" in saut:
			return saut, None
		result.update(saut)

	# ⚠️ ICI et pas plus haut : on n'entretient que ce qui est réellement parti. Toutes les
	# sorties en erreur ci-dessus ont déjà rendu la main, donc aucune concentration
	# fantôme ne survit à un sort refusé.
	entree = _enregistrer_concentration(combat_doc, joueur, sdoc, cible_id)
	if entree:
		result["concentrations"] = [dict(c) for c in _concentrations(joueur)]
		# Le feu ne reste que sur ce qui est RÉELLEMENT entretenu — que la cible désignée
		# ait été touchée ou non : le sort est parti, le mur se dresse.
		if zone_persistante is not None:
			visee, notation, mode_jet = zone_persistante
			z = _poser_zone_persistante(combat_doc, joueur, visee, sdoc, effets,
										notation, mode_jet, cle, grid)
			if z:
				result["zone_persistante"] = {"id": z["id"], "cases": z["cases"]}
	return result, jet


# ── Murs dressés (utils/murs.py) : pose, assaut, percée ──────────────────────────

def _verifier_mur(combat_doc: dict, joueur: dict, sdoc: dict, dx, dy, grid: dict,
				  profil: dict) -> tuple:
	"""`(cases, None)` du mur que ce lancement dresserait sur la case ABSOLUE (dx, dy), ou
	`(None, {"error"})`. Le mur que le lanceur tient déjà ne gêne pas : il va tomber."""
	if dx is None or dy is None:
		return None, {"error": "Aucune case désignée."}
	x, y = int(dx), int(dy)
	dims, cells = grid["dims"], grid["cells"]
	if not (0 <= x < dims["x"] and 0 <= y < dims["y"]):
		return None, {"error": "Hors de la zone."}
	if _cheby(joueur, {"pos": {"x": x, "y": y}}) > _portee_capacite(joueur, sdoc, profil)[0]:
		return None, {"error": "Case hors de portée."}
	jx, jy = joueur["pos"]["x"], joueur["pos"]["y"]
	if not _line_of_sight(cells, jx, jy, x, y):
		return None, {"error": "Pas de ligne de vue."}
	prises = _corps_occupes(combat_doc) | {
		murs_util.case_de(s) for s in murs_util.segments(combat_doc)
		if s.get("lanceur_id") != joueur.get("id")}

	def tient(cx, cy):
		return 0 <= cx < dims["x"] and 0 <= cy < dims["y"] and _walkable(cells, cx, cy)

	if sdoc["mur"]["forme"] == "anneau":
		occupant = next((m for m in combat_doc["monstres"] if m["vivant"] and not m.get("cache")
						 and jetons.couvre(m, x, y)), None)
		cases = murs_util.cases_anneau(
			jetons.cases_emprise(occupant) if occupant else [(x, y)], tient)
	else:
		if not tient(x, y):
			return None, {"error": "Rien ne tient sur ce terrain."}
		if (x, y) in prises:
			return None, {"error": "Case occupée."}
		cases = murs_util.cases_barre((jx, jy), (x, y), sdoc["mur"]["cases"], tient)
	cases = [c for c in cases if c not in prises]
	return (cases, None) if cases else (None, {"error": "Aucune case libre pour dresser ce mur."})


def _dresser_mur(combat_doc: dict, joueur: dict, sdoc: dict, cases: list, profil: dict) -> dict:
	mur = mur_effectif(sdoc, caracts_effectives(joueur))
	poses = murs_util.dresser(combat_doc, joueur, sdoc, mur, cases)
	combat_doc["log"].append(_avec_etat(_avec_vfx({
		"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys",
		"texte": f"{sdoc.get('icon', '🧱')} {joueur['nom']} {profil['verbe']} "
				 f"{sdoc.get('nom', 'un mur')} : {len(poses)} case(s) barrée(s) "
				 f"({mur['pv']} PV, {mur['pa']} PA chacune) pour {mur['duree']} rounds.",
	}, "invocation", joueur.get("id", ""), sdoc.get("animation")), joueur))
	return {"id": poses[0]["mur_id"], "cases": [list(c) for c in cases]}


def _frapper_segment(combat_doc: dict, acteur: dict, seg: dict, profil: dict) -> int:
	"""Une attaque d'arme sur un segment de mur : touche automatique (il ne bouge pas), chaque
	arme à son tour. Au CONTACT, le mur rend ce qu'il porte (`riposte`, `contact`)."""
	perdus = 0
	for sous, _skill, notation in coups_du_profil(acteur, profil):
		if seg["pv"] > 0 and int(sous.get("portee", 1) or 1) >= _cheby(acteur, seg):
			perdus += murs_util.entamer(combat_doc, seg, roll_dice(notation),
										murs_util.est_feu(sous.get("animation")))
	combat_doc["log"].append(_avec_etat({
		"tour": combat_doc["tour"], "acteur": acteur["nom"], "kind": "hit",
		"texte": f"{seg['icon']} {acteur['nom']} frappe {seg['nom']} : {perdus} dégâts "
				 + (f"(PV : {seg['pv']}/{seg['pv_max']})." if seg["pv"]
					else "— une brèche s'ouvre !"),
	}, acteur))
	if not profil.get("ranged") and _cheby(acteur, seg) <= 1 and (seg["riposte"] or seg["contact"]):
		lanceur = (_get_joueur(combat_doc, seg["lanceur_id"])
				   or {"id": "", "nom": seg["nom"], "currentPV": 1})
		_bruler(combat_doc, {
			"icon": seg["icon"], "nom": seg["nom"], "phrase": "se blesse contre",
			"degats": seg["riposte"], "effets": seg["contact"] or {},
			"source": {"id": seg["mur_id"], "nom": seg["nom"], "icon": seg["icon"]},
		}, lanceur, acteur)
	return perdus


def _souffler_murs(combat_doc: dict, monstre: dict, cible: dict, cap: dict, effets: dict,
				   grid: dict) -> None:
	"""Une capacité de ZONE d'un monstre entame aussi les murs qu'elle couvre (le feu double
	sur ceux qui le craignent). Géométrie lue SANS les murs : ils sont la cible, pas l'écran."""
	if not (murs_util.segments(combat_doc) and cap.get("zone") and effets.get("degats")
			and cible.get("pos")):
		return
	nue = dict(grid, cells=list(grid["cells"]))
	cases = _cases_zone_offensive(monstre, cible, cap["zone"], nue)
	feu = murs_util.est_feu(cap.get("animation")) or murs_util.est_feu(cap.get("animation_zone"))
	for seg in list(murs_util.segments(combat_doc)):
		if murs_util.case_de(seg) not in cases:
			continue
		perdus = murs_util.entamer(combat_doc, seg, roll_dice(effets["degats"]), feu)
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"], "acteur": monstre["nom"], "kind": "hit",
			"texte": f"{seg['icon']} {seg['nom']} encaisse {perdus} dégâts "
					 + (f"(PV : {seg['pv']}/{seg['pv_max']})." if seg["pv"]
						else "— une brèche s'ouvre !"),
		}, monstre))


def _cases_du_chemin(monstre: dict, cible: dict, grid: dict, bloque: set, portee: int) -> list | None:
	"""Chemin d'un monstre jusqu'à sa cible : l'ensemble de cases couvertes à chaque pas."""
	if not jetons.est_grand(monstre):
		mx, my = monstre["pos"]["x"], monstre["pos"]["y"]
		chemin = _find_path(grid["cells"], grid["dims"], (mx, my), jetons.case_proche(cible, mx, my),
							bloque, grid.get("nav", {}), flying=_can_fly(monstre),
							ailes=_ailes_deployees(monstre))
		return chemin and [{c} for c in chemin]
	praticable, nav_ok = _predicats_jeton(grid, monstre)
	chemin = jetons.chemin_jeton(
		monstre,
		but=lambda vue: jetons.distance(vue, cible) <= portee and _peut_frapper(grid["cells"], vue, cible),
		heuristique=lambda vue: max(0, jetons.distance(vue, cible) - portee),
		bloque=bloque, praticable=praticable, nav_ok=nav_ok, obstacle=_obstacle_jeton(grid),
		dans_carte=_dans_carte(grid))
	return chemin and [set(jetons.cases_emprise(jetons.vue_etat(monstre, e))) for e in chemin]


def _segment_genant(combat_doc: dict, monstre: dict, cible: dict, grid: dict, portee: int) -> dict | None:
	"""Le segment qui ferme à ce monstre TOUT chemin vers sa cible ; None s'il peut contourner,
	ou si la voie resterait fermée sans les murs."""
	fermees = murs_util.cases_bloquees(combat_doc, monstre, _can_fly(monstre))
	if not fermees:
		return None
	corps = _corps_occupes(combat_doc, exclude=monstre)
	if _cases_du_chemin(monstre, cible, grid, corps | fermees, portee):
		return None
	nue = dict(grid, cells=list(grid["cells"]))
	for cases in _cases_du_chemin(monstre, cible, nue, corps, portee) or []:
		touchees = cases & fermees
		if touchees:
			return next(s for s in murs_util.segments(combat_doc) if murs_util.case_de(s) in touchees)
	return None


def _percer_mur(combat_doc: dict, monstre: dict, joueur: dict, grid: dict, profil: dict,
				portee: int) -> None:
	"""Cible hors d'atteinte derrière un mur sans contournement : le monstre marche sur le
	segment gênant, le frappe, et reprend son approche si la brèche s'ouvre."""
	def atteint(but):
		return _cheby(monstre, but) <= portee and _vue_acteurs(grid["cells"], monstre, but)

	def peut_jouer():
		return combat_doc["status"] == "active" and _debout(monstre) and monstre["actions_restantes"] > 0

	if not murs_util.segments(combat_doc) or atteint(joueur) or not peut_jouer():
		return
	seg = _segment_genant(combat_doc, monstre, joueur, grid, portee)
	if seg is None:
		return
	while (peut_jouer() and not atteint(seg)
		   and monstre["cells_moved"] < monstre.get("deplacement", 1)
		   and _monster_step_toward(combat_doc, monstre, seg, grid)):
		pass
	while peut_jouer() and seg["pv"] > 0 and atteint(seg) and _pret_a_frapper(combat_doc, monstre, seg, grid):
		monstre["attaques"] = monstre.get("attaques", 0) + 1
		_refresh_actions(monstre)
		_frapper_segment(combat_doc, monstre, seg, profil)
	if seg["pv"] <= 0 and peut_jouer():
		_deplacement_ia(combat_doc, monstre, joueur, grid, profil)


# ── Écho ─────────────────────────────────────────────────────────────────────────
# Ce qu'un écho ne rejoue pas : ce qui vise une case, un allié, ou se paie en PV.
ECHO_EFFETS_OTES = ("saut", "echange", "vol", "lien_vie", "partage_soin", "cout_pv", "echo", "lutte")


def _capacite_en_echo(joueur: dict, echo: dict) -> tuple:
	"""`(capacité, effets, kind)` : la dernière capacité qu'un monstre a lancée sur ce joueur,
	résolue sur SES caracts, au prix et au moins à la portée de l'écho. `(None, {}, "")` si
	rien ne l'a encore frappé."""
	cid = str(joueur.get("derniere_capacite_subie") or "")
	brut = get_doc(cid) if cid else None
	if cid.startswith("sort:"):
		cap, kind = normaliser_sort(brut), "sort"
	else:
		from utils.competences import normaliser_competence
		cap, kind = normaliser_competence(brut), "competence"
	if not cap:
		return None, {}, ""
	caracts = caracts_effectives(joueur)
	effets = {k: v for k, v in resoudre_effets(cap["effets"], caracts).items()
			  if k not in ECHO_EFFETS_OTES}
	portee = max(portee_effective(cap, caracts) or 1, portee_effective(echo, caracts) or 1)
	return dict(cap, nom=f"{echo.get('nom', 'Écho')} : {cap['nom']}", cible="ennemi",
				cout_pm=echo.get("cout_pm", 0), sensibilite_charge=echo.get("sensibilite_charge"),
				portee=portee, portee_formule="", maintien=0, incantation=1, mur=None,
				invocation=None, effets=effets), effets, kind


def _enregistrer_concentration(combat_doc: dict, joueur: dict, sdoc: dict,
							   cible_id: str | None) -> dict | None:
	"""Inscrit un sort MAINTENU dans les concentrations du lanceur — None s'il n'en est pas un.

	L'entrée est ce que `_payer_maintiens` prélèvera à chaque tour, et ce que
	`_rompre_concentration` défera. Elle rattache aussi les objets que le sort TIENT :
	  • les créatures qu'il vient d'appeler (marquées `sort_maintenu`), pour qu'elles se
		dissipent avec lui plutôt qu'à l'épuisement de leur propre compteur ;
	  • le lien de vie qu'il pose sur le protégé.
	"""
	if not est_maintenu(sdoc):
		return None
	sort_id = sdoc.get("id", "")
	entree = {
		"sort_id": sort_id,
		"nom": sdoc.get("nom", "un sort"),
		"icon": sdoc.get("icon", "🔮"),
		"maintien": max(0, int(sdoc.get("maintien", 0) or 0)),
		# Sensibilité du sort à la CHARGE, recopiée depuis le doc : `_payer_maintiens`
		# recalcule l'entretien à CHAQUE tour et n'a plus le doc sous la main. Sans elle,
		# l'entretien retomberait sur la sensibilité par défaut du monde au 2ᵉ round.
		"sensibilite_charge": sdoc.get("sensibilite_charge"),
		"cible_id": cible_id or "",
	}
	concentrations = [c for c in _concentrations(joueur)
					  if str(c.get("sort_id") or "") != sort_id]
	concentrations.append(entree)
	joueur["concentrations"] = concentrations

	# Chip de suivi sur le LANCEUR. ⚠️ Indispensable pour un sort maintenu OFFENSIF (Mur de
	# feu) ou un LIEN DE VIE : leur part durative vit sur la victime ou sur le protégé, donc
	# le lanceur n'a rien dans ses propres `effets_actifs` — il paierait chaque round pour
	# quelque chose d'invisible, sans même pouvoir le relâcher (la chip EST le bouton).
	if not any(str(e.get("source_id") or "") == sort_id
			   for e in joueur.get("effets_actifs") or []):
		poser_effet(joueur, {
			"source_id": sort_id, "nom": entree["nom"], "icon": entree["icon"],
			"buffs": {}, "regen_pv": 0, "regen_pm": 0, "esquive": 0,
			"restants": 1, "pose_tour": int(combat_doc.get("tour", 0) or 0),
			"maintenu": True, "maintien": entree["maintien"],
		})

	# RELANCER remplace (comme le Mur de feu) : les créatures qu'un lancement PRÉCÉDENT de
	# ce sort tenait se dissipent. ⚠️ Sans cela, l'entrée d'entretien ci-dessus étant
	# remplacée, chaque relance ajoutait des créatures gelées pour un seul paiement.
	# Les créatures de CE lancement n'ont pas encore `sort_maintenu` : elles restent.
	# ⚠️ Les DEUX camps : un monstre aussi tient des créatures (`invoquer_monstre`).
	camps = list(combat_doc.get("joueurs") or []) + list(combat_doc.get("monstres") or [])
	for invoc in camps:
		if (invoc.get("est_invocation") and not invoc.get("dissipe")
				and invoc.get("invocateur_id") == joueur.get("id")
				and str(invoc.get("sort_maintenu") or "") == sort_id):
			_dissiper_invocation(combat_doc, invoc,
								 f"{invoc['nom']} se dissipe : l'appel est relancé.")

	# Les créatures que CE sort vient d'appeler cessent de compter leurs tours : c'est
	# l'entretien qui les tient désormais (cf. `_run_invocation_turn`).
	for invoc in camps:
		if (invoc.get("est_invocation") and not invoc.get("sort_maintenu")
				and invoc.get("invocateur_id") == joueur.get("id")
				and invoc.get("sort_id") == sort_id):
			invoc["sort_maintenu"] = sort_id
	return entree


def resolve_action(
	combat_doc: dict, action_type: str, cible_id: str | None = None,
	dx: int | None = None, dy: int | None = None, sens: int | None = None,
	mode: str | None = None, item: dict | None = None, sort: dict | None = None,
	competence: dict | None = None, attributions: list | None = None,
	piege: dict | None = None,
) -> dict:
	"""Résout une action du joueur (cf. `_resoudre_action_joueur`), puis remet les AURAS en
	accord avec les positions : un pas, un saut ou une invocation peut faire entrer ou
	sortir un allié de la zone d'un porteur. Une action refusée n'a rien bougé.
	`attributions` : répartition du butin d'étage (`emprunter`, donjon à étages).
	`piege` : `{piege_id}` (désamorcer) ou `{pose, nom, icon, x, y}` (poser_piege)."""
	result = _resoudre_action_joueur(combat_doc, action_type, cible_id, dx, dy, sens, mode,
									 item, sort, competence, attributions, piege)
	if not (result or {}).get("error"):
		_reactions_elites(combat_doc)
		_recalculer_auras(combat_doc)
	return result


def _resoudre_action_joueur(
	combat_doc: dict, action_type: str, cible_id: str | None = None,
	dx: int | None = None, dy: int | None = None, sens: int | None = None,
	mode: str | None = None, item: dict | None = None, sort: dict | None = None,
	competence: dict | None = None, attributions: list | None = None,
	piege: dict | None = None,
) -> dict:
	ordre = combat_doc["ordre_initiative"]
	actor_id = ordre[combat_doc["acteur_courant_index"]]

	if not actor_id.startswith("joueur_"):
		return {"error": "Ce n'est pas le tour du joueur."}

	joueur = _get_joueur(combat_doc, actor_id)
	if not joueur:
		return {"error": "Joueur introuvable."}
	if joueur.get("jouable") is False:
		# Garde défensive : une personne escortée qui se défend joue un tour SERVEUR
		# (`_run_defenseur_turn`) — la main ne s'arrête jamais sur elle, un doc en vol non plus.
		return {"error": "Ce n'est pas le tour du joueur."}
	if joueur.get("currentPV", 0) <= 0:
		# Garde défensive : un joueur à terre ne devrait jamais avoir la main
		# (_resolve_until_player le saute), mais un doc en vol ne doit pas agir.
		return {"error": f"{joueur['nom']} est à terre."}
	if joueur["actions_restantes"] <= 0:
		return {"error": "Plus d'actions disponibles."}

	portee = joueur.get("portee", 1)
	grid = get_combat_grid(combat_doc)
	result: dict = {}

	if action_type == "deplacer":
		if dx is None or dy is None:
			return {"error": "Direction manquante."}
		dx = max(-1, min(1, int(dx)))
		dy = max(-1, min(1, int(dy)))
		if dx == 0 and dy == 0:
			return {"error": "Direction nulle."}

		if (adverse := _etreinte(combat_doc, joueur)) is not None:
			return {"error": f"Vous tenez {adverse['nom']} à bras-le-corps : impossible de bouger."}
		dims, cells = grid["dims"], grid["cells"]
		nx, ny = joueur["pos"]["x"] + dx, joueur["pos"]["y"] + dy
		if nx < 0 or nx >= dims["x"] or ny < 0 or ny >= dims["y"]:
			return {"error": "Hors de la zone."}
		if not _walkable(cells, nx, ny, _can_fly(joueur)):
			return {"error": "Terrain infranchissable."}
		if not nav_allows(grid.get("nav", {}), joueur["pos"]["x"], joueur["pos"]["y"], dx, dy):
			return {"error": "Direction bloquée."}
		# Case occupée par un acteur NON JOUABLE (monture, personne escortée) : il n'a ni tour
		# ni budget de déplacement, il enfermerait donc le joueur pour tout le combat. On
		# ÉCHANGE les deux places, au prix d'un pas ordinaire. La règle : chacun doit pouvoir
		# tenir sur la case de l'autre (la jambe ALLER est la garde de terrain ci-dessus).
		# ⚠️ Aucun second contrôle `nav` pour la direction retour : `get_final_mask` est
		# bidirectionnel (il vérifie la source ET la cible), l'appel ci-dessus la couvre déjà.
		# ⚠️ Une case couverte par un GRAND allié non jouable n'est pas « occupée » pour le
		# joueur : il la traverse (`_traversable_par`) — l'échange de places est impossible avec
		# une emprise de plusieurs cases, qui l'enfermerait pour tout le combat.
		echange = None
		if _occupied_at(combat_doc, nx, ny, traversant=joueur):
			echange = _allie_echangeable(combat_doc, nx, ny)
			if echange is None:
				mur = any(murs_util.case_de(s) == (nx, ny) for s in murs_util.segments(combat_doc))
				return {"error": "Un mur barre le passage." if mur else "Case occupée."}
			if not _echange_possible(cells, joueur, echange):
				return {"error": f"{echange['nom']} ne peut pas tenir sur votre case."}
			# L'échangé atterrit sur l'ancienne case du joueur : si celui-ci traversait un grand
			# allié, les deux bêtes se superposeraient.
			ox, oy = joueur["pos"]["x"], joueur["pos"]["y"]
			if any(p is not joueur and p is not echange and p.get("currentPV", 1) > 0
				   and jetons.couvre(p, ox, oy) for p in combat_doc["joueurs"]):
				return {"error": f"{echange['nom']} ne peut pas tenir sur votre case."}
		if joueur["cells_moved"] >= joueur.get("deplacement", 1):
			return {"error": "Budget de déplacement épuisé."}
		projected = (joueur["attaques"] + joueur.get("penalites", 0)
					 + _move_ap_used_for(joueur, joueur["cells_moved"] + 1))
		if projected > joueur["actions_max"]:
			return {"error": "Plus d'actions pour se déplacer."}

		# ⚠️ Dicts NEUFS des deux côtés : le journal copie l'état par acteur, une référence
		# partagée ferait dériver une ligne déjà écrite.
		ancienne = {"x": joueur["pos"]["x"], "y": joueur["pos"]["y"]}
		avant_pas = _instantane_pas(joueur)
		joueur["pos"] = {"x": nx, "y": ny}
		if echange is not None:
			echange["pos"] = ancienne
		joueur["cells_moved"] += 1
		_refresh_actions(joueur)
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "move",
			"texte": (f"{joueur['nom']} échange sa place avec {echange['nom']}."
					  if echange is not None
					  else f"{joueur['nom']} se déplace en [{nx},{ny}]."),
		# ⚠️ L'échangé est passé LUI AUSSI : il vient de bouger. Absent de `etat`, son jeton
		# suivrait l'état final tout de suite pendant que celui du joueur attend la révélation
		# du journal — les deux corps ne glisseraient pas ensemble. (`None` est ignoré.)
		}, joueur, echange))
		# ATTAQUES D'OPPORTUNITÉ : quitter le contact d'un ennemi qui vous fait face.
		_opportunites_au_pas(combat_doc, joueur, avant_pas, cells)
		# ZONES PERSISTANTES : chaque pas dans le feu brûle — l'échangé aussi, il a bougé.
		_bruler_zones(combat_doc, joueur)
		if echange is not None:
			_bruler_zones(combat_doc, echange)
		# PIÈGES : même chokepoint de pas que les zones — l'échangé a bougé lui aussi.
		_pieges_au_pas(combat_doc, joueur)
		if echange is not None:
			_pieges_au_pas(combat_doc, echange)
		result = {"moved": True, "pos": joueur["pos"]}

	elif action_type == "tourner":
		# Rotation ±90° (caméra). Coûte une case du budget de déplacement.
		if sens not in (-1, 1):
			return {"error": "Sens de rotation invalide."}
		if joueur["cells_moved"] >= joueur.get("deplacement", 1):
			return {"error": "Budget de déplacement épuisé."}
		projected = (joueur["attaques"] + joueur.get("penalites", 0)
					 + _move_ap_used_for(joueur, joueur["cells_moved"] + 1))
		if projected > joueur["actions_max"]:
			return {"error": "Plus d'actions pour pivoter."}

		joueur["facing"] = (joueur.get("facing", 0) + sens * 90) % 360
		joueur["cells_moved"] += 1
		_refresh_actions(joueur)
		combat_doc["log"].append(_avec_etat({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "move",
			"texte": f"{joueur['nom']} pivote ({'droite' if sens > 0 else 'gauche'}).",
		}, joueur))
		result = {"turned": True, "facing": joueur["facing"]}

	elif action_type == "attaquer":
		alive = [m for m in combat_doc["monstres"] if m["vivant"]]
		if not alive:
			return {"error": "Aucune cible disponible."}

		# Profil d'attaque selon le mode demandé (arme), repli sur la mêlée (cac) —
		# sélecteur partagé avec _portee_competence, qui y lit l'allonge de l'arme.
		profil = _profil_attaque(joueur, mode)
		atk_portee = max(1, int(profil.get("portee", 1)))
		is_ranged = bool(profil.get("ranged"))

		seg = murs_util.segment(combat_doc, cible_id) if cible_id else None
		if seg:
			monstre = seg   # un pan de mur : mêmes gardes de portée et de vue qu'un ennemi
		elif cible_id:
			monstre = _get_monstre(combat_doc, cible_id)
			if not monstre or not monstre["vivant"] or monstre.get("cache"):
				return {"error": "Cible invalide."}
		else:
			candidats = [m for m in alive if not m.get("cache") and _cheby(joueur, m) <= atk_portee
						 and _peut_frapper(grid["cells"], joueur, m)]
			if not candidats:
				return {"error": "Aucune cible à portée. Rapprochez-vous."}
			monstre = candidats[0]

		# Combat à distance (jet/tir) : pas d'engagement au corps à corps.
		if is_ranged and any(m["vivant"] and _cheby(joueur, m) <= 1 for m in combat_doc["monstres"]):
			return {"error": "Un ennemi vous menace au corps à corps : impossible de tirer."}
		# Ligne de vue et dos : pour TOUTE arme — une allonge de mêlée (fouet, hallebarde)
		# ne frappe pas à travers un mur, et personne ne frappe derrière lui.
		refus = _refus_frappe(grid["cells"], joueur, monstre)
		if refus:
			return {"error": refus}
		if _cheby(joueur, monstre) > atk_portee:
			return {"error": "Cible hors de portée."}

		if seg:
			joueur["attaques"] += 1
			_refresh_actions(joueur)
			return {"hit": True, "cible": seg["nom"],
					"dmg": _frapper_segment(combat_doc, joueur, seg, profil), "cible_pv": seg["pv"]}

		result, jet = _frapper_monstre(combat_doc, joueur, monstre, profil)

		_furtivite_apres_offensive(combat_doc, joueur, monstre, is_ranged)
		joueur["attaques"] += 1
		_refresh_actions(joueur)
		# Après le décompte de l'attaque : un fumble coûte une action de PLUS.
		if jet["fumble"]:
			_appliquer_fumble(combat_doc, joueur)
		_check_victory(combat_doc)

	elif action_type == "passer":
		combat_doc["log"].append({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "sys",
			"texte": f"{joueur['nom']} passe son tour.",
		})
		joueur["actions_restantes"] = 0
		result = {"passed": True}

	elif action_type == "interrompre":
		# Cesser d'entretenir un sort MAINTENU dont on ne veut plus payer le prix. GRATUIT —
		# relâcher un effort n'est pas un geste, et faire payer la sortie enfermerait un mage
		# dans son propre sort jusqu'à ce que ses PM s'épuisent.
		# ⚠️ Ne vise QUE les sorts maintenus, et c'est délibéré : une INCANTATION ne
		# s'abandonne pas. Elle absorbe tout le budget du tour (`_avancer_incantation`), donc
		# la main ne revient jamais au joueur tant qu'elle dure — commencer un Météore, c'est
		# s'y engager. Seuls un coup encaissé (test de concentration) ou le manque de PM
		# peuvent encore l'arrêter, et c'est précisément ce qui fait du mage un artilleur que
		# ses alliés doivent protéger.
		entree = next((c for c in _concentrations(joueur)
					   if str(c.get("sort_id") or "") == str(cible_id or "")), None)
		if not entree:
			return {"error": "Vous n'entretenez pas ce sort."}
		_rompre_concentration(
			combat_doc, joueur, entree,
			f"{joueur['nom']} cesse d'entretenir {entree.get('nom', 'son sort')}.")
		result = {"interrompu": True,
				  "concentrations": [dict(c) for c in _concentrations(joueur)],
				  "currentPM": joueur["currentPM"]}

	elif action_type == "dissiper_mur":
		# Laisser tomber son propre mur : GRATUIT, comme relâcher un sort maintenu.
		otes = murs_util.retirer_du_lanceur(combat_doc, joueur["id"])
		if not otes:
			return {"error": "Vous n'avez dressé aucun mur."}
		combat_doc["log"].append({
			"tour": combat_doc["tour"], "acteur": joueur["nom"], "kind": "sys",
			"texte": f"{otes[0]['icon']} {joueur['nom']} laisse tomber {otes[0]['nom']}."})
		result = {"mur_dissipe": True}

	elif action_type == "fuir":
		if combat_doc.get("etages"):
			return {"error": "On ne fuit pas un donjon : trouvez un passage vers la surface."}
		init_max = max(
			(m["initiative"] for m in combat_doc["monstres"] if m["vivant"]),
			default=0,
		)
		seuil = _flee_threshold(joueur["initiative"], init_max)
		flee_roll = random.randint(1, 100)
		if flee_roll <= seuil:
			combat_doc["status"] = "fuite"
			combat_doc["log"].append({
				"tour": combat_doc["tour"],
				"acteur": joueur["nom"],
				"kind": "flee",
				"texte": f"{joueur['nom']} prend la fuite !",
			})
			result = {"fled": True}
		else:
			combat_doc["log"].append({
				"tour": combat_doc["tour"],
				"acteur": joueur["nom"],
				"kind": "flee",
				"texte": f"{joueur['nom']} tente de fuir mais échoue ! (jet {flee_roll}/{seuil})",
			})
			joueur["actions_restantes"] = 0
			result = {"fled": False, "roll": flee_roll, "seuil": seuil}

	elif action_type == "emprunter":
		# Donjon à étages : franchir une connexion. Aucune action n'est décomptée — la sortie
		# clôt le combat, et un changement d'étage (orchestré par le router, qui charge
		# l'étage suivant) repart d'un ordre d'initiative neuf.
		etages = combat_doc.get("etages")
		if not etages:
			return {"error": "Aucun passage à emprunter ici."}
		passage = next((p for p in etages.get("passages") or [] if p.get("id") == cible_id), None)
		if passage is None:
			return {"error": "Passage inconnu."}
		if not passage_franchissable(combat_doc, passage):
			return {"error": "Tout le groupe doit se tenir au passage, en file derrière celui qui l'occupe."}
		# Étage vidé qu'on quitte pour un AUTRE étage : son butin se répartit avant de partir
		# (la sortie vers la surface a déjà le sien, `butin_disponible` à la victoire).
		# `attributions` None = pas encore décidé → on renvoie les carcasses sans bouger ;
		# une liste (même vide) = la répartition choisie, appliquée avant le changement.
		if not passage.get("surface") and _etage_nettoye(combat_doc):
			dispo = butin_d_etage(combat_doc)
			if dispo and attributions is None:
				return {"butin_etage": dispo, "passage_id": passage.get("id")}
			if dispo:
				erreur = _repartir_butin_d_etage(combat_doc, dispo, attributions)
				if erreur:
					return {"error": erreur}
		if passage.get("surface"):
			_sortir_du_donjon(combat_doc, passage)
			result = {"sortie": True}
		else:
			result = {"passage": dict(passage)}

	elif action_type == "ramasser":
		# Ramasser la carcasse d'un ennemi mort adjacent, coûte 1 action. Interdit si
		# un ennemi VIVANT est au corps à corps (adjacent) → il faut d'abord se dégager.
		if any(m["vivant"] and _cheby(joueur, m) <= 1 for m in combat_doc["monstres"]):
			return {"error": "Un ennemi vous menace au corps à corps."}
		morts_adj = [
			m for m in combat_doc["monstres"]
			if not m["vivant"] and not m.get("loote") and _cheby(joueur, m) <= 1
		]
		if not morts_adj:
			return {"error": "Aucune carcasse à portée."}
		if cible_id:
			monstre = next((m for m in morts_adj if m["id"] == cible_id), None)
			if monstre is None:
				return {"error": "Carcasse invalide."}
		else:
			monstre = morts_adj[0]

		item = _ensure_loot_item(monstre.get("espece_id", ""), monstre.get("nom", ""))
		if item is None:
			return {"error": "Cette créature ne laisse aucun reste."}
		poids = _roll_carcasse_weight(item, monstre.get("niveau", 1))
		if joueur.get("charge", 0) + poids > joueur.get("charge_max", 0):
			return {"error": "Trop lourd : vous ne pouvez pas porter cette carcasse."}

		monstre["loote"] = True
		# Référence {item, poids} : le poids d'instance tiré est conservé dans l'inventaire.
		ref = {"item": item["_id"], "poids": poids}
		if monstre.get("profil_id"):
			ref["profil"] = monstre["profil_id"]   # grade du spécimen → prix (cf. ref_de_butin)
		chasse = chasse_signee.signature(item, item.get("nom"), int(time.time()))
		if chasse:
			chasse["par"] = chasse_signee.nom_des_chasseurs([joueur.get("nom")])
			ref["chasse"] = chasse
		joueur.setdefault("butin_ramasse", []).append(ref)
		joueur["charge"] = round(joueur.get("charge", 0) + poids, 2)
		_ajuster_charge_magique(joueur, poids, charge_magie.coefficient_item(item))
		_recompute_player_deplacement(joueur)  # malus de charge éventuel
		joueur["ramasses"] = joueur.get("ramasses", 0) + 1
		_refresh_actions(joueur)
		combat_doc["log"].append({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "sys",
			"texte": f"{joueur['nom']} récupère {item.get('nom', 'une carcasse')}.",
		})
		result = {"looted": True, "item": item.get("nom"), "charge": joueur["charge"]}

	elif action_type == "consommer":
		# Consommer un item du sac (doc résolu injecté par le router, qui l'a déjà retiré
		# de l'inventaire du personnage), coûte 1 action. Part INSTANTANÉE (pv/pm) ET part
		# à DURÉE (buffs/régén/esquive) s'appliquent — une potion d'armure vaut en combat
		# autant que le sort équivalent.
		if not item or not est_consommable(item) or not effet_instantane(item):
			return {"error": "Cet objet ne peut pas être consommé en combat."}
		eff = effets_de(item)
		# Empilé AVANT la part instantanée : un buff de R relève pv_max, dans lequel le
		# soin de la même potion peut alors se loger (miroir d'appliquer_instantane).
		effet_pose = _empiler_effet_combat(joueur, item, eff, combat_doc["tour"])
		avant_pv, avant_pm = joueur["currentPV"], joueur["currentPM"]
		joueur["currentPV"] = min(joueur["pv_max"], avant_pv + _soin_recu(joueur, eff["pv"]))
		joueur["currentPM"] = min(joueur["pm_max"], avant_pm + eff["pm"])
		# L'item quitte le sac → la charge portée baisse (miroir inverse du ramassage).
		_poids_consomme = float(item.get("poids", 0) or 0)
		joueur["charge"] = round(max(0.0, joueur.get("charge", 0) - _poids_consomme), 2)
		_ajuster_charge_magique(joueur, -_poids_consomme, charge_magie.coefficient_item(item))
		_recompute_player_deplacement(joueur)
		joueur["consommes"] = joueur.get("consommes", 0) + 1
		_refresh_actions(joueur)
		pv_rendu = joueur["currentPV"] - avant_pv
		pm_rendu = joueur["currentPM"] - avant_pm
		gains = " / ".join(s for s in (
			f"+{pv_rendu} PV" if pv_rendu else "",
			f"+{pm_rendu} PM" if pm_rendu else "",
			f"effet {effet_pose['restants']} tour(s)" if effet_pose else "",
		) if s) or "aucun effet"
		combat_doc["log"].append(_avec_etat(_avec_vfx({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "sys",
			"texte": f"{joueur['nom']} consomme {item.get('nom', 'un objet')} ({gains}).",
		}, "consommable", joueur.get("id", ""), item.get("animation")), joueur))
		result = {"consomme": True, "item": item.get("nom"),
				  "pv_rendu": pv_rendu, "pm_rendu": pm_rendu, "charge": joueur["charge"],
				  "effets_actifs": [dict(e) for e in joueur.get("effets_actifs") or []]}

	elif action_type == "editer_barre":
		# Réorganiser sa barre d'action sous le feu coûte 1 action : improviser un plan
		# a un prix. C'est l'ENTRÉE en mode édition qui est facturée, pas chaque case —
		# une fois le temps pris, on réarrange autant qu'on veut.
		#
		# Aucune mutation du personnage ici : le CONTENU des cases vit sur le doc
		# `character:*`/`aventurier:*` et reste écrit par /api/slot_action, qui n'a pas
		# à connaître le combat. Le moteur ne débite que le temps passé.
		joueur["editions"] = joueur.get("editions", 0) + 1
		_refresh_actions(joueur)
		combat_doc["log"].append({
			"tour": combat_doc["tour"],
			"acteur": joueur["nom"],
			"kind": "sys",
			"texte": f"{joueur['nom']} réorganise sa barre d'action.",
		})
		result = {"edition_barre": True}

	elif action_type == "sort":
		# Lancer un sort connu, coûte 1 action + cout_pm PM. Le router injecte
		# `sort = {doc (normalisé), effets (fusionnés avec les bonus des composants
		# engagés), composants_engages, poids_consommes}` — les composants consommés
		# ont déjà été retirés du sac du personnage en mémoire. S'appliquent la part
		# INSTANTANÉE (degats/pv/pm, ou furtivité = état posé instantanément) ET la part
		# à DURÉE (buffs/régén/esquive), empilée sur les effets vivants du snapshot.
		if not sort or not sort.get("doc"):
			return {"error": "Sort invalide."}
		# FORMULES À CARACTÉRISTIQUES résolues ICI, une fois : tout ce qui suit (coût en PV,
		# incantation armée, application, zone persistante) lit des entiers. Une incantation
		# longue fige donc sa puissance à l'ARMEMENT, comme son tarif. `resoudre_temps` fait
		# de même pour l'entretien et les PA d'incantation formulés (renfort de composant
		# rejoué sur la valeur résolue).
		sdoc = resoudre_temps(sort["doc"], caracts_effectives(joueur), sort.get("effets"))
		effets = resoudre_effets(sort.get("effets") or {}, caracts_effectives(joueur))
		cout_pm = _cout_pm_charge(joueur, sdoc)
		# ⚠️ MÊME FONCTION que `sorts.sort_utilisable_combat`, celle qui a filtré ce sort
		# côté router : les deux ne peuvent plus diverger. `effets` est passé à part —
		# ce sont les effets FUSIONNÉS avec le bonus des composants engagés, et c'est sur
		# eux qu'il faut juger, pas sur ceux du doc nu.
		if not capacite_utilisable_combat(sdoc, effets):
			return {"error": "Ce sort n'a aucun effet utilisable en combat."}
		cout_pv = max(0, int(effets.get("cout_pv", 0) or 0))
		# ⚠️ `>` STRICT : à 0 PV le lanceur est « à terre ». Un sort capable d'assommer son
		# auteur par sa seule facture ouvrirait une condition de défaite absurde.
		if cout_pv and joueur["currentPV"] <= cout_pv:
			return {"error": "Pas assez de PV pour payer ce sort."}
		if sdoc.get("mur"):   # avant d'armer une incantation longue : rien ne se paie en vain
			erreur = _verifier_mur(combat_doc, joueur, sdoc, dx, dy, grid, PROFIL_SORT)[1]
			if erreur:
				return erreur

		if est_incantation_longue(sdoc):
			# INCANTATION LONGUE : le sort ne part pas maintenant. Il s'arme, puis absorbe
			# les PA du lanceur tour après tour (`_avancer_incantation`), et se résout de
			# lui-même quand la totalité des PA a été versée.
			# ⚠️ Testée AVANT le débit des PM : ils partent par TRANCHES, une par PA.
			if joueur.get("incantation"):
				return {"error": "Une incantation est déjà en cours."}
			result = _armer_incantation(combat_doc, joueur, sdoc, effets, cible_id, dx, dy)
			jet = None
			_payer_cout_pv(combat_doc, joueur, sdoc, cout_pv)
		else:
			if not pm_payables(joueur, cout_pm, "sort", cout_pv):
				return {"error": "PM insuffisants."}
			result, jet = _lancer_capacite(combat_doc, joueur, sdoc, effets,
										   cible_id, dx, dy, grid, "sort")
			if "error" in result:
				return result   # rien n'a été payé : le sort n'est jamais parti
			_payer_cout_pv(combat_doc, joueur, sdoc, cout_pv)
			_buff_du_lanceur(combat_doc, joueur, sdoc, effets)

		# Les composants consommés quittent le sac → la charge portée baisse.
		poids_consommes = float(sort.get("poids_consommes", 0) or 0)
		if poids_consommes:
			joueur["charge"] = round(max(0.0, joueur.get("charge", 0) - poids_consommes), 2)
			# Coefficient inconnu ici : le router agrège PLUSIEURS composants en un seul
			# poids. Repli à 1.0, soit le poids physique — le défaut partout ailleurs.
			_ajuster_charge_magique(joueur, -poids_consommes)
			_recompute_player_deplacement(joueur)
			result["charge"] = joueur["charge"]
		result["currentPM"] = joueur["currentPM"]
		# ⚠️ Une incantation LONGUE ne passe pas par ce compteur : ses PA sont déjà décomptés
		# un par un par `canalisation` (cf. `_avancer_incantation`). L'ajouter ferait payer
		# une action de plus le tour où le mage se contente de commencer à incanter.
		if not est_incantation_longue(sdoc):
			joueur["sorts"] = joueur.get("sorts", 0) + 1
		_refresh_actions(joueur)
		# Après le décompte du sort : une incantation ratée sur un échec critique coûte
		# une action de PLUS (les PM, eux, sont déjà partis avant le jet).
		if jet and jet["fumble"]:
			_appliquer_fumble(combat_doc, joueur)
		_check_victory(combat_doc)

	elif action_type == "competence":
		# Utiliser une compétence ACTIVE connue, coûte 1 action + cout_pm PM (souvent 0 :
		# une compétence martiale ne consomme pas de magie). Le router injecte la compétence
		# normalisée. Les compétences PASSIVES n'arrivent jamais ici — leur bonus est déjà
		# intégré au snapshot (competences_bonus → caracts_avec_buffs).
		#
		# ⚠️ MIROIR EXACT de la branche `sort` ci-dessus, et ce n'est plus une promesse
		# tenue à la main : les deux appellent `_lancer_capacite`, qui porte toute la
		# mécanique (saut, lien de vie, zones, furtivité, entretien). Ne restent ici que
		# le compteur d'actions, le fumble et la victoire — ce qui appartient au LANCEMENT
		# et se paie une seule fois, alors qu'une incantation longue traverse des tours.
		if not competence:
			return {"error": "Compétence invalide."}
		# EXIGENCE D'ARME, AVANT tout débit (cf. utils/exigence_arme) : lue sur le snapshot.
		manque = exigence_arme.manquante(competence, joueur.get("armes_portees"))
		if manque:
			return {"error": f"Cette compétence exige {manque}."}
		competence = resoudre_temps(competence, caracts_effectives(joueur))
		effets = resoudre_effets(competence.get("effets") or {}, caracts_effectives(joueur))
		cout_pm = _cout_pm_charge(joueur, competence)
		# ⚠️ MÊME FONCTION que `competences.competence_utilisable_combat`, celle qui a
		# filtré cette compétence côté router : les deux ne peuvent plus diverger.
		if not capacite_utilisable_combat(competence, effets):
			return {"error": "Cette compétence n'a aucun effet utilisable en combat."}
		cout_pv = max(0, int(effets.get("cout_pv", 0) or 0))
		# ⚠️ `>` STRICT : à 0 PV le porteur est « à terre ». Une capacité capable d'assommer
		# son auteur par sa seule facture ouvrirait une condition de défaite absurde.
		if cout_pv and joueur["currentPV"] <= cout_pv:
			return {"error": "Pas assez de PV pour payer cette compétence."}

		if est_incantation_longue(competence):
			# INCANTATION LONGUE : la compétence ne part pas maintenant. Elle s'arme, puis
			# absorbe les PA du porteur tour après tour, et se résout d'elle-même quand la
			# totalité des PA a été versée — par le même chemin que les sorts.
			# ⚠️ Testée AVANT le débit des PM : ils partent par TRANCHES, une par PA.
			if joueur.get("incantation"):
				return {"error": "Une incantation est déjà en cours."}
			result = _armer_incantation(combat_doc, joueur, competence, effets,
										cible_id, dx, dy, "competence")
			resultat_jet = None
			_payer_cout_pv(combat_doc, joueur, competence, cout_pv)
		else:
			if joueur["currentPM"] < cout_pm:
				return {"error": "PM insuffisants."}
			result, resultat_jet = _lancer_capacite(combat_doc, joueur, competence, effets,
													cible_id, dx, dy, grid, "competence")
			if "error" in result:
				return result   # rien n'a été payé : la compétence n'est jamais partie
			_payer_cout_pv(combat_doc, joueur, competence, cout_pv)
			_buff_du_lanceur(combat_doc, joueur, competence, effets)

		result["currentPM"] = joueur["currentPM"]
		# ⚠️ Une incantation LONGUE ne passe pas par ce compteur : ses PA sont déjà décomptés
		# un par un par `canalisation` (cf. `_avancer_incantation`). L'ajouter ferait payer
		# une action de plus le tour où le porteur se contente de commencer.
		if not est_incantation_longue(competence):
			joueur["competences"] = joueur.get("competences", 0) + 1
		_refresh_actions(joueur)
		# Après le décompte de la compétence : un échec critique coûte une action de PLUS.
		if resultat_jet and resultat_jet["fumble"]:
			_appliquer_fumble(combat_doc, joueur)
		_check_victory(combat_doc)

	elif action_type == "fouiller":
		result = _action_fouiller(combat_doc, joueur)
		if result.get("error"):
			return result

	elif action_type == "desamorcer":
		result = _action_desamorcer(combat_doc, joueur, (piege or {}).get("piege_id"))
		if result.get("error"):
			return result

	elif action_type == "poser_piege":
		result = _action_poser_piege(combat_doc, joueur, piege, (piege or {}).get("x"),
									 (piege or {}).get("y"), grid)
		if result.get("error"):
			return result

	elif action_type == "ouvrir_tresor":
		result = _action_ouvrir_tresor(combat_doc, joueur, grid)
		if result.get("error"):
			return result

	elif action_type == "examiner_tresor":
		result = _action_examiner_tresor(combat_doc, joueur)
		if result.get("error"):
			return result

	else:
		return {"error": f"Action inconnue : {action_type}"}

	# À terre de son propre fait (un pas ou un saut dans une zone persistante) : la main passe.
	if combat_doc["status"] == "active" and (joueur["actions_restantes"] <= 0
											 or joueur.get("currentPV", 0) <= 0):
		_advance_and_resolve(combat_doc, grid)

	return result


# ── Butin (loot) ──────────────────────────────────────────────────────────────
# Loot 1-pour-1 avec le bestiaire : un monstre tué laisse une « carcasse » dont
# l'_id suit la règle item:<sub_id>, où sub_id = la partie de l'espece_id après
# "espece:". Les 133 carcasses sont pré-générées (item.json importé) ; on en crée
# une à la volée pour toute espèce ajoutée ensuite au bestiaire sans item associé.
# Ces carcasses sont des composants destinés à être transformés par les PNJ
# (boucher, alchimiste, magicien, forgeron…).

def _loot_item_id(espece_id: str) -> str | None:
	"""item:<sub_id> à partir d'un espece_id ('espece:<sub_id>'), ou None si malformé."""
	if not espece_id or not espece_id.startswith("espece:"):
		return None
	return "item:" + espece_id[len("espece:"):]


def _build_loot_item(item_id: str, espece_id: str, nom_fallback: str) -> dict:
	"""Doc item « Restes de … » créé à la volée pour une espèce sans carcasse pré-générée.

	Lit le doc espèce (si présent) pour le nom et un poids dérivé de la Force moyenne
	(échelle ×10 : F_moy/5, ×0.5 si petite_taille, ×2 si géant, borné 0.5–25 kg).
	"""
	espece = get_doc(espece_id) or {}
	nom = espece.get("nom") or nom_fallback or item_id[len("item:"):]
	base_f = espece.get("base_attributes", {}).get("F", {})
	f_avg = (base_f.get("min", 10) + base_f.get("max", 10)) / 2
	poids = f_avg / 5
	tags = set(espece.get("tags", []))
	if "petite_taille" in tags:
		poids *= 0.5
	if "geant" in tags:
		poids *= 2
	poids = round(max(0.5, min(25.0, poids)), 1)
	return {
		"_id": item_id,
		"type": "item",
		"nom": f"Restes de {nom}",
		"icon": "🦴",
		"rarete": "commun",
		"categorie": "composant",
		"slots": [],
		"poids": poids,
		"description": f"Dépouille de {nom} récupérée à l'issue du combat.",
		"source_espece": espece_id,
		"loot_defaut": True,
	}


def _ensure_loot_item(espece_id: str, nom_fallback: str = "") -> dict | None:
	"""Retourne le doc item carcasse d'une espèce, en le créant en base si absent.

	None si l'espece_id est malformé ou si la création échoue. Partagé par le
	ramassage en combat et par la construction du butin disponible à la victoire.
	"""
	item_id = _loot_item_id(espece_id)
	if not item_id:
		return None
	item = get_doc(item_id)
	if item is not None:
		return item
	item = _build_loot_item(item_id, espece_id, nom_fallback)
	if save_doc(item) is None:
		return None
	return item


def _roll_carcasse_weight(item: dict, niveau: int) -> float:
	"""Poids tiré pour une instance de carcasse.

	Si l'item a un poids fixe → ce poids. S'il a un poids [min, max] → on tire min OU
	max via random.choices, pondéré par le niveau du profil de l'ennemi :
	weights = [max(1, 7-niveau), max(1, 1+niveau)] → bas niveau ⇒ plutôt le min (léger),
	haut niveau ⇒ plutôt le max (lourd).
	"""
	pmin, pmax = poids_bounds(item)
	if pmin == pmax:
		return pmin
	w_min = max(1, 7 - niveau)
	w_max = max(1, 1 + niveau)
	return random.choices([pmin, pmax], weights=[w_min, w_max])[0]


def _carcasse_payload(monstre: dict) -> dict | None:
	"""Descripteur {monstre_id, item_id, nom, poids} de la carcasse d'un monstre, le
	poids étant tiré selon le niveau du profil (cf. _roll_carcasse_weight).

	None si la créature ne laisse pas de reste (espece_id malformé) ou si la
	création de l'item échoue.
	"""
	item = _ensure_loot_item(monstre.get("espece_id", ""), monstre.get("nom", ""))
	if item is None:
		return None
	return {
		"monstre_id": monstre["id"],
		"cle": monstre["id"],
		"item_id": item["_id"],
		"nom": item.get("nom", item["_id"]),
		"poids": _roll_carcasse_weight(item, monstre.get("niveau", 1)),
		# Signature du chasseur (bête rare+) : `par` posé par `_signer_butin`, au combat.
		**({"chasse": c} if (c := chasse_signee.signature(item, item.get("nom"), int(time.time()))) else {}),
		# Grade du spécimen : il fixe le prix de la dépouille (`xp_monstre.prix_depouille`) et
		# voyage sur la référence (`ref_de_butin`). Absent pour un monstre sans profil.
		**({"profil": monstre["profil_id"]} if monstre.get("profil_id") else {}),
	}


def ref_de_butin(d: dict) -> dict:
	"""Référence d'inventaire `{item, poids[, profil]}` d'une ligne de butin. SEUL constructeur :
	le grade d'une carcasse (son prix) ne doit se perdre sur aucun chemin — sac, contenant, sol."""
	ref = {"item": d["item_id"], "poids": d["poids"]}
	if d.get("profil"):
		ref["profil"] = d["profil"]
	if isinstance(d.get("chasse"), dict):
		ref["chasse"] = dict(d["chasse"])   # copie : deux refs ne partagent jamais un dict
	return ref


def _signer_butin(dispo: list, combat_doc: dict) -> list:
	"""Pose le nom du chasseur (le PRINCIPAL du combat) sur les dépouilles signées."""
	pid = combat_doc.get("character_id")
	noms = [j.get("nom") for j in combat_doc.get("joueurs") or [] if j.get("character_id") == pid]
	return chasse_signee.signer_par(dispo, noms[:1])


def cle_butin(d: dict) -> str:
	"""Clé UNIQUE d'une ligne de butin. Carcasse : le `monstre_id` (forme d'avant — combats et
	gardes `butin_collectes` déjà en base restent valides) ; objet équipé : `<monstre_id>|<slot>`.
	Une entrée sans `cle` (combat antérieur) est une carcasse."""
	return d.get("cle") or d["monstre_id"]


def _objets_payload(monstre: dict) -> list[dict]:
	"""Une ligne de butin par objet ÉQUIPÉ d'un humanoïde (`slots` tiré par
	`roll_monster_equipment`) : `{monstre_id, cle, slot, item_id, nom, poids}`, poids d'instance
	tiré dans les bornes du doc (`tirer_poids`). Sans `slots` (bête, humanoïde nu)
	⇒ []. Un item absent de la base est sauté."""
	lignes = []
	for slot, item_id in (monstre.get("slots") or {}).items():
		item = get_doc(item_id) if item_id else None
		if not item:
			continue
		lignes.append({
			"monstre_id": monstre["id"],
			"cle": f"{monstre['id']}|{slot}",
			"slot": slot,
			"item_id": item_id,
			"nom": item.get("nom", item_id),
			"poids": tirer_poids(item),
		})
	return lignes


def _butin_du_monstre(monstre: dict) -> list[dict]:
	"""Butin d'un monstre MORT : sa carcasse (sauf déjà ramassée en combat, `loote` — qui ne
	concerne QUE la carcasse) puis, pour un humanoïde, chacun de ses objets équipés."""
	if monstre.get("est_invocation"):
		return []   # une créature appelée retourne d'où elle vient : rien à dépecer
	if monstre.get("sans_butin"):
		return []   # abattu par un congénère ENVOÛTÉ (`_tour_envoute`) : rien à prendre
	lignes = []
	if not monstre.get("loote"):
		payload = _carcasse_payload(monstre)
		if payload:
			lignes.append(payload)
	return lignes + _objets_payload(monstre)


def verser_butin_au_sol(character: dict, combat_doc: dict, deja=None) -> list[dict]:
	"""Verse au SOL du principal les éléments de `butin_disponible` (carcasses, objets
	équipés des humanoïdes) que personne n'a emportés, et les inscrit par CLÉ de ligne
	(`cle_butin`) dans la MÊME garde que l'encaissement. Mute `character`
	(`objets_au_sol` + `butin_collectes`) et `combat_doc` (`butin_disponible` vidé) ;
	ne sauvegarde RIEN — l'appelant persiste. Renvoie `[{nom, poids}]` de ce qui est tombé.

	POURQUOI. Une carcasse est INDIVISIBLE tant qu'elle est dans le butin : l'overlay de fin
	l'attribue entière à un membre, ou à personne. Un cerf de 180 kg qu'aucun membre ne peut
	porter n'avait donc qu'une issue, disparaître — exactement le butin que `utils/carcasse.py`
	existe pour rendre accessible (« on emporte la tête et les pattes, on abandonne le corps »).
	Au sol, il redevient débitable (`POST /api/couper`, `source:"sol"`) puis emportable morceau
	par morceau. Plus aucun geste ne détruit du butin : abandonner, c'est laisser par terre et
	faire un pas.

	⚠️ Le sol appartient au PERSONNAGE et non au lieu (champ transitoire, vidé au premier pas
	par les DEUX branches de `move_character`) : il n'y a aucun cas particulier à écrire pour
	une salle de donjon, où le joueur n'a de toute façon jamais bougé — ni `routers/combat.py`
	ni `_declencher_combat_donjon` n'écrivent `lieu`/`position`, la salle n'est qu'un décor de
	battle map. La pile l'attend là où il se tient, c.-à-d. au seuil.

	⚠️ MÊME garde que l'encaissement (`butin_collectes[combat_id]`) : « déjà sorti du butin »
	vaut pour un sac COMME pour le sol. Sans cela, un second /collect — ou le filet de /play
	après un `save_doc(combat_doc)` best-effort échoué — reverserait la carcasse une seconde
	fois. `deja` = ce que l'appelant vient d'encaisser, pas encore écrit dans la garde.

	⚠️ Aucune lecture de doc : `butin_disponible` porte déjà `item_id`, `nom` et `poids`. Le
	poids versé est celui de l'INSTANCE (tiré au butin), comme à l'encaissement — c'est lui que
	`carcasse.decouper_ref` répartit entre les pièces.

	⚠️ VICTOIRE SEULEMENT. `butin_disponible` n'a de sens qu'à la victoire — c'est là, et là
	seulement, que `finalize_combat` le remplit —, et le garde interdit qu'une écriture
	future y verse quoi que ce soit qui se retrouverait au sol sans qu'on l'ait décidé.
	Précédent : la cargaison d'une monture tombée y transitait POUR TOUTES LES ISSUES, si
	bien qu'un filet non gardé aurait rendu sur une défaite un butin délibérément perdu.
	(Elle va désormais au sol directement, cf. `_finalize_monture`.)
	"""
	if combat_doc.get("status") != "victoire":
		return []
	combat_id = combat_doc.get("_id")
	guard = character.get("butin_collectes", {})
	if not isinstance(guard, dict):
		guard = {}
	traites = set(guard.get(combat_id, [])) | set(deja or ())

	au_sol = character.get("objets_au_sol", [])
	verses = []
	for d in (combat_doc.get("butin_disponible") or []):
		if not d.get("monstre_id"):
			continue
		cle = cle_butin(d)
		if cle in traites:
			continue
		au_sol.append(ref_de_butin(d))
		verses.append({"nom": d.get("nom", d["item_id"]), "poids": d["poids"]})
		traites.add(cle)
	character["objets_au_sol"] = au_sol

	# ⚠️ `pop` AVANT l'écriture : réassigner une clé existante ne la déplace pas en fin de
	# dict, et l'ordre d'insertion EST l'ordre de récence qui décide de l'éviction.
	guard.pop(combat_id, None)
	guard[combat_id] = sorted(traites)
	character["butin_collectes"] = dict(list(guard.items())[-MEMOIRE_COMBATS_MAX:])
	combat_doc["butin_disponible"] = []
	return verses


def _crediter_xp_membre(doc: dict, xp: int) -> None:
	"""XP d'un membre. Compagnon-JOUEUR : la même XP remonte AUSSI à son original, par le
	compteur monotone du clone (`mercenaires.crediter_xp`, encaissé au /play de l'original) —
	même doc que la garde `combats_recompenses`, donc exactly-once."""
	grant_xp(doc, xp)
	mercenaires.crediter_xp(doc, xp)


def _finalize_clone_mort(combat_doc: dict, snap: dict, doc: dict, character: dict,
						 au_sol: list | None = None) -> bool:
	"""Compagnon-JOUEUR tombé à 0 PV, QUELLE QUE SOIT L'ISSUE : il quitte le groupe et son
	SAC se répand au sol du principal (sauvé par `_finalize_membre` du principal, sous SON
	garde exactly-once — même schéma que `_finalize_monture`). Son équipement reste : il
	appartient à l'original. Garde d'idempotence PAR DOC, comme les autres passes."""
	combat_id = combat_doc.get("_id")
	rewarded = doc.get("combats_recompenses", [])
	if combat_id in rewarded:
		return False
	ramasse = [i for i in snap.get("butin_ramasse", []) if i]
	if ramasse:
		doc["inventaire"] = list(doc.get("inventaire") or []) + ramasse
	_vers_le_sol(character, au_sol, _excedent_au_sol(combat_doc, snap, verser_butin_contenants(snap, doc)))
	# XP des pièges : acquise au geste, elle remonte quand même à l'original.
	if _eff_int(snap.get("xp_pieges")) > 0:
		mercenaires.crediter_xp(doc, _eff_int(snap.get("xp_pieges")))
	sac = mercenaires.mourir(character, doc)
	if sac:
		character["objets_au_sol"] = list(character.get("objets_au_sol") or []) + sac
	rewarded.append(combat_id)
	doc["combats_recompenses"] = rewarded[-MEMOIRE_COMBATS_MAX:]
	return save_doc(doc) is not None


def _finalize_membre(combat_doc: dict, joueur: dict, doc: dict, status: str,
					 au_sol: list | None = None) -> bool:
	"""Applique l'issue du combat au doc d'UN membre du groupe (principal ou compagnon,
	les docs `aventurier:*` étant des miroirs du character) : PV (KO → relevé à 1),
	PM, XP pleine (v1) et butin ramassé par CE membre → SON sac. Garde d'idempotence
	PAR DOC (`combats_recompenses`, même document que l'XP). Sauvegarde ; True si la
	récompense vient d'être appliquée."""
	combat_id = combat_doc.get("_id")
	rewarded = doc.get("combats_recompenses", [])
	if combat_id in rewarded:
		return False

	if status == "victoire":
		# Un membre KO à la victoire est relevé à 1 PV (jamais de mort définitive).
		doc["currentPV"] = max(1, joueur.get("currentPV", 0))
		# XP + montée de niveau : règle partagée avec la découverte de lieux. XP
		# pleine pour chaque membre (v1, pas de partage).
		_crediter_xp_membre(doc, combat_doc.get("xp_gagnee", 0))
	elif status == "defaite":
		doc["currentPV"] = 1
	elif status == "fuite":
		doc["currentPV"] = max(1, joueur.get("currentPV", 0))
	# XP des PIÈGES (détection / désamorçage) : personnelle et acquise AU GESTE, donc créditée
	# quelle que soit l'issue — sous la même garde d'idempotence que l'XP de victoire.
	if _eff_int(joueur.get("xp_pieges")) > 0:
		_crediter_xp_membre(doc, _eff_int(joueur.get("xp_pieges")))
	# PM réappliqués pour TOUTES les issues (le PM n'est pas la ressource de KO ; une
	# potion de PM bue en combat doit persister).
	doc["currentPM"] = max(0, joueur.get("currentPM", doc.get("currentPM", 0)))

	# Effets à durée encore vivants : reversés sur le personnage, où le tick d'exploration
	# (_apply_world_turn_regen) les reprend. Un buff est un buff — qu'il ait été lancé
	# avant le combat ou pendant, il ne meurt pas avec lui. `pose_tour` n'a de sens qu'en
	# combat et ne suit pas.
	restants = _effets_a_reverser(joueur)
	# Écrasement (pas d'extend) : ces entrées SONT celles du personnage, copiées à l'entrée
	# en combat puis décrémentées — les rajouter les dupliquerait.
	if restants or joueur.get("effets_actifs") is not None:
		doc["effets_actifs"] = restants

	# Butin ramassé en plein combat (action « ramasser ») : conservé quelle que soit
	# l'issue, dans le sac du membre qui l'a saisi. Ajouté dans le MÊME doc que l'XP
	# → couvert par l'idempotence atomique (pas de double).
	ramasse = [i for i in joueur.get("butin_ramasse", []) if i]
	if ramasse:
		inventaire = doc.get("inventaire", [])
		inventaire.extend(ramasse)
		doc["inventaire"] = inventaire
	# Butin d'étage attribué à un CONTENANT de ce membre : rangé dedans (même garde) ; ce qui
	# n'y tient plus tombe au sol du PRINCIPAL (`au_sol` : liste d'attente de `finalize_combat`,
	# sinon ce doc-ci). ⚠️ Compagnon : sauvé avant le principal — si le save du principal
	# échoue ensuite, cet excédent est perdu.
	_vers_le_sol(doc, au_sol, _excedent_au_sol(combat_doc, joueur, verser_butin_contenants(joueur, doc)))
	# Outils de crochetage brisés en désamorçant : retirés du sac de CE membre, sous la même
	# garde d'idempotence (sinon /play qui re-finalise en retirerait un second).
	if joueur.get("outils_brises"):
		doc["inventaire"] = pieges_util.retirer_outils_brises(doc.get("inventaire"), joueur["outils_brises"])
	# Bourse d'un TRÉSOR ouvert par CE membre : même règle que le butin ramassé.
	if _eff_int(joueur.get("cuivre_ramasse")) > 0:
		credit_character(doc, _eff_int(joueur.get("cuivre_ramasse")))

	# Idempotence atomique : le combat est enregistré dans le doc du membre,
	# sauvegardé avec l'XP. Borné pour éviter une croissance illimitée.
	rewarded.append(combat_id)
	doc["combats_recompenses"] = rewarded[-MEMOIRE_COMBATS_MAX:]
	return save_doc(doc) is not None


def _finalize_monture(combat_doc: dict, snap: dict, doc: dict, status: str,
					  character: dict, au_sol: list | None = None) -> bool:
	"""Applique l'issue du combat au doc d'UNE monture. Elle ne gagne pas d'XP (elle porte,
	elle ne se bat pas) et n'a pas d'affinité — seuls ses PV comptent, et sa survie.

	Tombée à 0 PV, elle est PERDUE (world-var MONTURE_MORT_DEFINITIVE) : elle quitte le
	troupeau et sa cargaison se DÉVERSE AU SOL du principal (champ transitoire, perdu au
	premier pas), d'où le joueur emporte ce qu'il peut porter et débite le reste.

	⚠️ QUELLE QUE SOIT L'ISSUE, et c'est un changement délibéré : la cargaison passait par
	`butin_disponible`, qui n'est proposé QU'À LA VICTOIRE — une défaite l'emportait donc
	(« prix assumé du risque »). Le sol n'a pas cette contrainte : la bête tombe là où elle
	tombe, sa charge s'y répand (le log du KO le dit déjà), et le groupe relevé à 1 PV la
	retrouve sur place.

	⚠️ C'est aussi le seul chemin qui préserve les RÉFÉRENCES telles quelles : le détour par
	le butin les reconstruisait en `{item, poids}`, perdant `lieu_parent` (donc le libellé
	« Carte d'aventurier (Auxerre) ») et aplatissant les réfs legacy en chaîne nue. Il
	économise au passage une lecture de doc item par objet porté.

	⚠️ La cargaison est versée sur le doc du PRINCIPAL, sauvé par `_finalize_membre` juste
	après — donc sous SON garde exactly-once, là où le reste de cette fonction est sous
	celui de la bête. Rien de neuf (`montures_util.tuer` mute déjà `character["montures"]`)
	et rien à craindre : `finalize_combat` sort AVANT cette boucle quand le principal a
	déjà été récompensé.

	Même garde d'idempotence PAR DOC que `_finalize_membre` : une re-finalisation ne peut
	ni ressusciter la bête ni dupliquer sa cargaison."""
	combat_id = combat_doc.get("_id")
	rewarded = doc.get("combats_recompenses", [])
	if combat_id in rewarded:
		return False

	# Carcasses chargées sur la bête au changement d'étage d'un donjon (`butin_ramasse`) :
	# dans son sac AVANT l'aiguillage, donc déversées au sol avec le reste si elle est morte.
	ramasse = [i for i in snap.get("butin_ramasse", []) if i]
	if ramasse:
		doc["inventaire"] = list(doc.get("inventaire") or []) + ramasse
	# Butin rangé dans un contenant de la bête : AVANT `tuer`, le contenant plein se répand alors avec la cargaison.
	_vers_le_sol(character, au_sol, _excedent_au_sol(combat_doc, snap, verser_butin_contenants(snap, doc)))

	if snap.get("morte") and montures_util.est_bagage(doc):
		montures_util.fermer(doc)   # jamais perdu, cargaison comprise
	elif snap.get("morte") and character_stats.MONTURE_MORT_DEFINITIVE:
		cargaison = montures_util.tuer(character, doc)
		if cargaison:
			au_sol = character.get("objets_au_sol", [])
			au_sol.extend(cargaison)
			character["objets_au_sol"] = au_sol
	else:
		# Survivante (ou mort désactivée) : relevée comme un membre du groupe.
		doc["currentPV"] = max(1, snap.get("currentPV", 0))
		doc["currentPM"] = max(0, snap.get("currentPM", doc.get("currentPM", 0)))
		# Effets à durée encore vivants (un buff lancé sur la bête par un allié) :
		# reversés comme pour un membre du groupe. Un doc `monture:*` étant un miroir
		# du character, le tick d'exploration les reprend sans code supplémentaire.
		restants = _effets_a_reverser(snap)
		if restants or snap.get("effets_actifs") is not None:
			doc["effets_actifs"] = restants

	rewarded.append(combat_id)
	doc["combats_recompenses"] = rewarded[-MEMOIRE_COMBATS_MAX:]
	return save_doc(doc) is not None


def _finalize_protege(combat_doc: dict, snap: dict, doc: dict, status: str,
					  character: dict) -> bool:
	"""Applique l'issue du combat au doc d'UNE personne escortée. Passe DÉDIÉE, hors de la
	boucle des compagnons — sinon elle toucherait de l'XP, une affinité, et serait relevée à
	1 PV alors que tout l'enjeu de la quête est qu'elle puisse mourir.

	Tombée à 0 PV, elle MEURT (world-var ESCORTE_MORT_DEFINITIVE) : elle quitte le groupe et
	l'escorte est archivée EN ÉCHEC, avec la sanction de réputation chez le donneur ET toute
	sa maison (`escorte.echouer` → `quetes.sanctionner_renoncement`). Rien ne tombe au sol :
	son sac part avec elle — ce ne serait pas un butin, ce serait un dépouillement.

	⚠️ Le personnage est muté ICI mais sauvé par `_finalize_membre` juste après (même save
	que l'XP), exactement comme `_finalize_monture` — c'est ce qui rend l'archivage de la
	quête atomique avec le reste de la finalisation.

	Même garde d'idempotence PAR DOC que `_finalize_membre` : une re-finalisation ne peut ni
	ressusciter la personne ni sanctionner deux fois."""
	combat_id = combat_doc.get("_id")
	rewarded = doc.get("combats_recompenses", [])
	if combat_id in rewarded:
		return False

	if snap.get("morte") and character_stats.ESCORTE_MORT_DEFINITIVE:
		escorte_util.tuer(character, doc)
		q = next(
			(x for x in escorte_util.escortes_actives(character)
			 if (x.get("id") or x.get("_id")) == doc.get("quete")),
			None,
		)
		if q is not None:
			escorte_util.echouer(character, q, get_doc, save_doc, find_docs)
	else:
		# Survivante (ou mort désactivée) : relevée comme un membre du groupe.
		doc["currentPV"] = max(1, snap.get("currentPV", 0))
		doc["currentPM"] = max(0, snap.get("currentPM", doc.get("currentPM", 0)))
		# Effets à durée encore vivants (un soin lancé sur elle par un allié) : reversés,
		# comme pour un membre du groupe — son doc est un miroir du character.
		restants = _effets_a_reverser(snap)
		if restants or snap.get("effets_actifs") is not None:
			doc["effets_actifs"] = restants

	rewarded.append(combat_id)
	doc["combats_recompenses"] = rewarded[-MEMOIRE_COMBATS_MAX:]
	return save_doc(doc) is not None


def _finalize_colonie(combat_doc: dict, status: str) -> None:
	"""Issue d'un combat de la voie de colonisation sur son implantation : attaque repoussée ou
	subie, gardes tombés (morts pour de bon), tanière vidée (`colonisation.issue_combat`)."""
	from utils import colonisation
	info = combat_doc.get("colonie") or {}
	imp = get_doc(info.get("implantation") or "")
	if not imp:
		return
	morts = [j.get("character_id") for j in combat_doc.get("joueurs") or []
			 if j.get("est_garde") and j.get("currentPV", 0) <= 0]
	reg = colonisation.regles(get_doc)
	employes = colonisation.employes_effectifs(imp, get_doc)
	touches = colonisation.issue_combat(imp, reg, info, status, morts, employes, combat_doc.get("_id"))
	if touches is None:
		return
	for d in touches + colonisation.synchroniser_tenanciers(imp, reg, employes, get_doc):
		save_doc(d)
	save_doc(imp)


def finalize_combat(combat_doc: dict) -> bool:
	"""Applique l'issue du combat (XP/PV/butin) à TOUS les membres du groupe en base —
	compagnons (docs `aventurier:*`) d'abord, personnage principal en dernier.

	Idempotent ET atomique PAR DOC : l'id du combat est enregistré dans le
	`combats_recompenses` de chaque membre, c.-à-d. DANS LE MÊME document que son XP.
	La récompense ne peut donc être appliquée qu'une seule fois par membre, même si
	une sauvegarde échoue par ailleurs, et reste rattrapable (par /play) si
	`combat_action` n'a pas pu la finaliser.

	Sur le principal SEUL : progression des quêtes de chasse, focalisation, et deltas
	d'affinité envers les compagnons (+VICTOIRE / +KO, dans le même save que l'XP).

	Retourne True si la récompense du PRINCIPAL vient d'être appliquée et sauvegardée.
	"""
	status = combat_doc.get("status")
	if status not in ("victoire", "defaite", "fuite"):
		return False  # combat encore actif → rien à appliquer

	principal_id = combat_doc["character_id"]
	character = get_doc(principal_id)
	if not character:
		return False

	# Compagnons d'abord (best-effort chacun), principal en dernier : si le save du
	# principal échoue, /play re-finalisera — les compagnons déjà servis sont protégés
	# par leur propre garde d'idempotence.
	# Excédent des contenants pleins des AUTRES membres : posé au sol du principal juste avant
	# son `_finalize_membre`, APRÈS la remontée d'un donjon (qui vide le sol), donc à l'arrivée.
	excedent_sol: list = []
	compagnons_traites = []
	montures_traitees = []
	proteges_traites = []
	clones_morts = []
	joueur_principal = None
	for j in combat_doc["joueurs"]:
		cid = j.get("character_id")
		if cid == principal_id:
			joueur_principal = j
			continue
		doc = get_doc(cid) if cid else None
		if not doc:
			continue
		# ⚠️ Une monture n'est PAS un compagnon : elle ne gagne pas d'XP, n'a pas
		# d'affinité, et à 0 PV elle meurt au lieu d'être relevée. `_finalize_membre` lui
		# appliquerait les trois — elle a sa propre passe, plus bas.
		if j.get("est_monture"):
			montures_traitees.append((j, doc))
			continue
		# ⚠️ Ni une personne ESCORTÉE : elle ne gagne pas d'XP, n'a pas d'affinité, et à 0 PV
		# elle meurt (et fait échouer sa quête) au lieu d'être relevée. Passe dédiée, plus bas.
		if j.get("est_protege"):
			proteges_traites.append((j, doc))
			continue
		# ⚠️ Ni un garde d'implantation : son sort revient au lieu (`_finalize_colonie`).
		if j.get("est_garde"):
			continue
		# ⚠️ Ni un compagnon-JOUEUR tombé : il MEURT (hors du groupe, sac au sol) au lieu
		# d'être relevé. Passe dédiée, plus bas, sous le garde du principal.
		if mercenaires.est_clone(doc) and j.get("currentPV", 0) <= 0:
			clones_morts.append((j, doc))
			continue
		_finalize_membre(combat_doc, j, doc, status, au_sol=excedent_sol)
		compagnons_traites.append((j, doc))
	if joueur_principal is None:
		joueur_principal = combat_doc["joueurs"][0]

	combat_id = combat_doc.get("_id")
	# Implantation (défense ou tanière) : idempotent de son côté (`combats_traites` du lieu),
	# donc AVANT le garde du principal — un save du lieu manqué se rattrape à la finalisation
	# suivante, même si le principal est déjà servi.
	if combat_doc.get("colonie"):
		_finalize_colonie(combat_doc, status)
	if combat_id in character.get("combats_recompenses", []):
		combat_doc["recompense_appliquee"] = True  # déjà appliqué au principal
		return False

	# Butin des monstres tués (carcasse non ramassée + objets équipés d'un humanoïde, une
	# ligne chacun) : proposé dans l'overlay de fin UNIQUEMENT en cas de victoire. Le joueur
	# choisit quoi emporter via POST /api/combat/{id}/collect (borné par charge_max) — pas
	# d'ajout automatique.
	if status == "victoire":
		dispo = []
		for m in combat_doc["monstres"]:
			# Un vivant ne laisse rien : une sortie de donjon à étages est une
			# victoire même quand des monstres rôdent encore à l'étage.
			if m.get("vivant", False):
				continue
			dispo.extend(_butin_du_monstre(m))
		_signer_butin(dispo, combat_doc)
		combat_doc["butin_disponible"] = dispo

	# Montures : une bête tombée quitte le troupeau et déverse sa cargaison au SOL du
	# principal (elle ne passe plus par `butin_disponible`, qui n'est proposé qu'à la
	# victoire — cf. `_finalize_monture`). Mute `character`, sauvé juste en dessous.
	for j, doc in montures_traitees:
		_finalize_monture(combat_doc, j, doc, status, character, au_sol=excedent_sol)

	# Personnes escortées — même place, même motif que les montures : le personnage est muté
	# ici (retrait du groupe, archivage de la quête en échec) et sauvé par `_finalize_membre`
	# juste en dessous, dans le même save que l'XP.
	for j, doc in proteges_traites:
		_finalize_protege(combat_doc, j, doc, status, character)

	# Compagnons-joueurs tombés : même place, même motif (sac versé sur le principal).
	for j, doc in clones_morts:
		_finalize_clone_mort(combat_doc, j, doc, character, au_sol=excedent_sol)

	# Progression des quêtes de chasse : compte les monstres tués (toute issue), sous le
	# même garde exactly-once que l'XP → pas de double comptage si /play re-finalise.
	# Donjon à étages : les monstres des étages quittés comptent aussi (archivés).
	tous_monstres = _monstres_de_l_expedition(combat_doc)
	# Colons escortés (voie de colonisation) : une défaite les disperse. Persisté avec l'XP.
	if status == "defaite":
		character.pop("colons", None)
	maj_progress_kills(character, tous_monstres)
	# Quêtes de « chasse » (élite marquée) : complétées si le monstre porteur du quete_chasse
	# est tombé. Même fenêtre d'idempotence que les kills ci-dessus.
	maj_progress_chasse(character, tous_monstres)
	# Bestiaire du carnet (onglet 📖) : TOUTES les espèces de ce combat, tuées OU NON — c'est
	# un carnet d'observation, une bête qu'on a fuie a bien été rencontrée. D'où un hook à
	# part de `maj_progress_kills`, qui ne retient que les morts.
	# ⚠️ Ici et pas dans `start_combat` : celui-ci ne sauve JAMAIS le doc personnage, alors
	# que cette zone-ci est déjà sous le garde exactly-once `combats_recompenses` et sera
	# persistée par le `_finalize_membre` du principal, plus bas — donc coût zéro. Et rien
	# n'échappe au hook : /play interdit d'abandonner un combat actif et re-finalise les
	# combats terminés.
	# ⚠️ Le doc `lieu:*` (le plus gros du jeu, hors cache de requête) n'est relu QUE si une
	# espèce de ce combat n'a pas encore ce lieu à son actif : un combat répété au même
	# endroit ne coûte aucune lecture.
	lieu_id = character.get("lieu", "")
	monstres = tous_monstres
	label = ""
	if journal.lieux_a_nommer(character, monstres, lieu_id):
		label = lieu_label(get_doc(lieu_id), lieu_id)
	journal.noter_rencontres(character, monstres, lieu_id, label)
	# Salle gardée nettoyée : la porte par laquelle on est entré ne se rouvrira plus, et une
	# barrière peut s'ouvrir derrière (la clairière dégagée devant la grotte aux loups).
	# ⚠️ `salle_gardee` et JAMAIS `battle_map_id` : cf. `characters.noter_victoire` — la même
	# carte sert de décor aux combats de zone, qui ne franchissent aucune porte.
	# ⚠️ Même place et même motif que le bestiaire ci-dessus : déjà sous le garde
	# exactly-once `combats_recompenses`, persisté par le `_finalize_membre` du principal —
	# donc aucun `save_doc` ajouté.
	if status == "victoire" and combat_doc.get("salle_gardee"):
		noter_victoire(character, combat_doc["salle_gardee"])
		# Le gardien quitte son poste jusqu'à la VISITE SUIVANTE du lieu où il se tenait (la salle
		# s'ouvre depuis son dialogue, le personnage n'a pas quitté ce lieu) : à CHAQUE victoire,
		# une revanche comprise (`characters.gardien_a_son_poste`).
		noter_garde_levee(character, combat_doc["salle_gardee"], character.get("lieu"))
	# Arène rejouable (utils/arene.py) : bourse et, à la première victoire d'une édition des
	# grands jeux, souvenir et carnet — même save que l'XP, donc même garde exactly-once.
	gain_arene = None
	if status == "victoire" and combat_doc.get("arene"):
		gain_arene = _gagner_arene(character, combat_doc["arene"])
	# Donjon à étages : remontée par un passage vers la surface — le groupe réapparaît à
	# l'arrivée de la connexion (une défaite le laisse au lieu d'où il est descendu).
	# Même save que l'XP, donc même garde exactly-once. Le sol est transitoire (§6).
	sortie = combat_doc.get("sortie") or {}
	if status == "victoire" and sortie.get("lieu"):
		character["lieu"] = sortie["lieu"]
		character["position"] = {"x": int(sortie.get("pos", {}).get("x", 0)),
								 "y": int(sortie.get("pos", {}).get("y", 0))}
		character["objets_au_sol"] = []
		character["ressource_recoltable"] = None
	# Combat SUR PLACE : ce que le groupe a repéré, désamorcé ou déclenché le reste en exploration.
	pieges_exploration.reprendre_du_combat(character, combat_doc)
	# Focalisation : objectif de la quête focalisée atteint → effacée (même save).
	effacer_si_objectif_atteint(character)

	# Affinités (même doc que l'XP → idempotent) : une victoire ensemble resserre les
	# liens ; laisser un compagnon se faire mettre à terre les abîme.
	for j, doc in compagnons_traites:
		delta = character_stats.AFFINITE_DELTA_VICTOIRE if status == "victoire" else 0
		if j.get("currentPV", 0) <= 0:
			delta += character_stats.AFFINITE_DELTA_KO
		if delta:
			recrutement.ajuster_affinite(character, doc["_id"], delta)

	_poser_au_sol(character, excedent_sol)  # persisté par `_finalize_membre`, même save que l'XP
	marquer_joue(character)  # persisté par `_finalize_membre`, même save que l'XP
	if not _finalize_membre(combat_doc, joueur_principal, character, status):
		return False  # échec de sauvegarde → ne pas marquer, on réessaiera

	if gain_arene:
		combat_doc["arene"]["gain"] = gain_arene
		if gain_arene["premiere"]:
			# Doc `relation:*` annexe : APRÈS le personnage (autoritatif), au mieux.
			arene_doc = get_doc(combat_doc["arene"]["id"]) or {}
			recompenser_lieux(character, [get_doc(arene_doc.get("cite"))], get_doc, save_doc)
	_noter_gardien_abattu(combat_doc)
	combat_doc["recompense_appliquee"] = True
	return True


def _gagner_arene(character: dict, bloc: dict) -> dict:
	"""Gains d'un combat d'arène gagné (mute `character`, sans sauver) → `{bourse, purse, premiere, souvenir}`."""
	gain = arene_util.noter_victoire(character, bloc)
	credit_character(character, gain["bourse"])
	gain["purse"] = cuivre_to_purse(gain["bourse"])
	gain["souvenir"] = None
	event = get_doc(bloc["jeux"]["edition"].rsplit("@", 1)[0]) if gain["premiere"] else None
	if event:
		fete = remettre_fete(character, calendrier.crediter_fete(character, event))
		if fete["souvenir"]:
			gain["souvenir"] = (get_doc(fete["souvenir"]) or {}).get("nom")
	return gain


def _noter_gardien_abattu(combat_doc: dict) -> None:
	"""Combat d'arrivée (`utils/combat_arrivee.py`) : le gardien tombé, sa mort se note sur le
	doc d'état GLOBAL du lieu — le délai de réapparition part pour tous les joueurs. Toute
	issue (tué puis fuite compte). Best-effort : un échec d'écriture laisse le lieu gardé."""
	if not combat_doc.get(combat_arrivee.CHAMP):
		return
	lieu_id = combat_doc[combat_arrivee.CHAMP].get("lieu")
	etat = get_doc(combat_arrivee.etat_id(lieu_id)) if lieu_id else None
	doc = combat_arrivee.noter_abattu(etat, combat_doc, int(time.time()))
	if doc is not None and save_doc(doc) is None:
		print("combat_arrivee : mort du gardien non notée", lieu_id)
