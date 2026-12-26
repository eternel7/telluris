# models/character_stats.py
# Modèles Pydantic pour les stats de personnage Telluris / Légende

from pydantic import BaseModel, Field
import contextlib
import contextvars
import math
import re

# ── Variables de monde (réglables sans redéploiement) ───────────────────
# Les constantes ci-dessous sont les valeurs PAR DÉFAUT (fallback). Au démarrage,
# `load_world_variables()` les écrase avec le doc CouchDB `rules:world_variables`
# s'il existe (cf. plus bas). Ce module reste SANS dépendance DB au niveau import
# (le chargeur importe db.config paresseusement) pour que les tests pure-Python
# continuent de tourner.
#
# ⚠️ Toujours lire ces tunables via le module (`character_stats.XP_VOC_COEFF`),
# jamais par `from character_stats import XP_VOC_COEFF` : le chargeur réassigne
# les globales, donc une copie importée par valeur resterait figée.

WORLD_VARIABLES_DOC_ID: str = "rules:world_variables"

# Bouton de réglage central de la létalité. Modèle de résolution des dégâts :
#   Dégâts = caract // FACTEUR + arme − (R_cible // FACTEUR)
# où `caract` = F au corps à corps, Ag au tir. Les points d'armure (PA) suivent
# la même règle : PA = R // FACTEUR. Baisser le facteur amplifie le poids des
# caractéristiques brutes (bonus de dégâts ET armure plus gros) → les écarts de
# stats décident plus vite l'issue ; l'augmenter rapproche le combat des seuls
# dés + chances de toucher. C'est le levier pour régler le nombre de rounds.
FACTEUR_DEGATS_ARMURE: int = 20

# ── Attaques NATURELLES des créatures non humanoïdes ─────────────────────
# Un humanoïde frappe avec ce qu'il tient : ses dégâts viennent de son arme
# (`equipment.degats_dice`), et son dé de Force n'est qu'un socle. Une bête n'a pas
# d'arme à équiper — crocs, griffes, cornes et masse sont SON armement, et rien dans
# le modèle ne le comptait : un loup et un bandit désarmé de même Force frappaient
# exactement pareil. D'où un dé de base SUPPLÉMENTAIRE au corps à corps, de la même
# taille que celui dérivé de la Force (`_caract_to_dice_`), pour toute espèce SANS le
# tag `humanoide`.
#
# ⚠️ Ne concerne QUE le corps à corps : les monstres n'ont pas d'attaque à distance
# (cf. CLAUDE.md § Attaques par mode), et `degats_cd` d'une espèce ne sert à rien.
# ⚠️ Levier d'équilibrage MASSIF — il touche tous les combats du jeu. À **1**, le
# comportement d'avant est restauré à la lettre (plancher : zéro dé n'aurait pas de sens).
TAG_HUMANOIDE: str = "humanoide"
MONSTRE_DES_CC_NATURELS: int = 2
# Probabilité, PAR item éligible de `espece["items"]`, qu'un monstre humanoïde
# l'équipe à sa création (cf. `utils.combat.roll_monster_equipment`).
MONSTRE_EQUIPEMENT_PROBA: float = 0.65
# ÉQUIPEMENT SELON LE PROFIL (Auteur, 09/12 ; `utils/equipement_monstre.py`) :
# · chance de porter chaque pièce selon le NIVEAU du profil (clé = niveau ; au-delà du plus
#   haut, la dernière valeur ; niveau absent du barème ⇒ `MONSTRE_EQUIPEMENT_PROBA`) ;
MONSTRE_EQUIPEMENT_PROBA_NIVEAU: dict[str, float] = {
	"1": 0.35, "2": 0.55, "3": 0.65, "4": 0.75, "5": 0.85, "6": 0.95,
}
# · RARETÉ : niveau de profil à partir duquel une pièce de cette rareté se porte à plein ;
#   chaque niveau en dessous multiplie sa chance par `MONSTRE_EQUIPEMENT_RARETE_DECOTE`
#   (rareté inconnue ou absente ⇒ commune) ;
MONSTRE_EQUIPEMENT_RARETE_NIVEAU: dict[str, int] = {
	"commun": 1, "peu_commun": 3, "rare": 5, "epique": 6, "legendaire": 6,
}
MONSTRE_EQUIPEMENT_RARETE_DECOTE: float = 0.35
# · RÔLE (`restriction_tags` du profil : `distance` / `magique`, sinon mêlée) : une arme hors
#   du rôle, quand l'espèce en a une du rôle, voit sa chance × `_HORS_ROLE` ; l'armure de
#   métal d'un tireur ou d'un mage × `_METAL_DECOTE`.
MONSTRE_EQUIPEMENT_HORS_ROLE: float = 0.3
MONSTRE_EQUIPEMENT_METAL_DECOTE: float = 0.25
# VARIANTES FABRIQUÉES À LA VOLÉE (Auteur, 09/12 ; `utils/variantes_monstre.py`) : chance
# qu'une pièce portée soit une variante sur mesure, rareté de ses matières selon le niveau du
# profil, nombre de matières par palier, poids du thème de l'espèce et de sa région au tirage.
MONSTRE_VARIANTE_PROBA: float = 0.5
MONSTRE_VARIANTE_PALIER_NIVEAU: dict[str, str] = {
	"1": "commun", "2": "commun", "3": "peu_commun", "4": "rare", "5": "tres_rare", "6": "legendaire",
}
MONSTRE_VARIANTE_MATIERES: dict[str, int] = {
	"commun": 1, "peu_commun": 1, "rare": 2, "tres_rare": 2, "legendaire": 3,
}
MONSTRE_VARIANTE_POIDS_THEME: float = 4.0
MONSTRE_VARIANTE_POIDS_REGION: float = 2.0
# RENCONTRE GROUPÉE PAR ESPÈCE (`utils.combat.instantiate_groupes`) : une espèce principale
# dépense un BUDGET de menace (`RENCONTRE_BUDGET` × intensité × (1 + `RENCONTRE_BUDGET_COMPAGNON`
# par compagnon)), chaque spécimen coûtant son potentiel de menace (celui de l'XP) : plus la bête
# est dangereuse, moins elle vient nombreuse. Au moins un monstre, jamais plus de
# `RENCONTRE_PLAFOND` (planché à 1) ; `RENCONTRE_SECOND_GROUPE_PROBA` (bornée [0, 1]) = chance
# qu'une seconde espèce du pool dépense le reste (au moins un spécimen). Calibrage (Auteur,
# 15/11) : potentiel médian au grade combattant F 13 · E 38 · D 69 · C 126 · B 209.
# Avec `rules:affinites_especes`, la chance est multipliée par la DIVERSITÉ du pool
# (`composition_rencontre.proba_second`) et le second groupe est ASSOCIÉ au premier ; 0,35
# (Auteur, 15/11 — 0,2 avant) compense ce que la diversité retire aux zones pauvres.
RENCONTRE_BUDGET: float = 240.0
RENCONTRE_BUDGET_COMPAGNON: float = 0.5
RENCONTRE_PLAFOND: int = 8
RENCONTRE_SECOND_GROUPE_PROBA: float = 0.35
# Exceptions par TAG (Auteur, 16/11, avec `rules:affinites_especes`) : une NUÉE (tag `nuee`)
# dépense le budget sans fourchette jusqu'à `RENCONTRE_PLAFOND_NUEE` (planché à
# `RENCONTRE_PLAFOND`) ; un CHEF (tag `chef` sur un solitaire) réserve `RENCONTRE_CHEF_SUITE_PART`
# du budget (bornée [0, 1]) à sa suite, tirée dans ses associations.
RENCONTRE_PLAFOND_NUEE: int = 12
RENCONTRE_CHEF_SUITE_PART: float = 0.4
# BRUIT DU GROUPE (`utils/bruit.py`, Auteur 17/11) : un petit groupe léger fait moins de bruit, donc
# attire moins d'ennemis. Points = 1 (joueur) + `_COMPAGNON` × compagnons + `_MONTURE` × montures
# (guides compris) + `_PROTEGE` × escortés + `_CHARGE` × taux de charge du groupe (porté / charge
# max cumulée). Rapport r = points / `_REFERENCE` (le groupe qui joue comme avant) : position dans la
# fourchette d'effectif min(1, r/2), chance du second groupe × min(r, `_SECOND_MAX`), fréquence des
# COMBATS de zone × clamp(r, `_FREQ_MIN`, `_FREQ_MAX`). Zones de nature seulement (ni ville, ni mer,
# ni donjon à étages). `_REFERENCE` à 0 ⇒ mécanique désactivée (comportement d'avant).
# SILENCIEUX (Auteur 21/11) : r < `_SILENCIEUX` (0,5 = seul, charge < 25 % avec les défauts) ⇒
# plancher de fourchette abaissé à 1, meute réduite à 1, aucun second groupe. Les NUÉES suivent le
# bruit à tout niveau : plafond = `RENCONTRE_PLAFOND_NUEE` × min(1, r/2), planché à 1.
RENCONTRE_BRUIT_REFERENCE: float = 3.0
RENCONTRE_BRUIT_COMPAGNON: float = 1.0
RENCONTRE_BRUIT_MONTURE: float = 0.5
RENCONTRE_BRUIT_PROTEGE: float = 0.5
RENCONTRE_BRUIT_CHARGE: float = 2.0
RENCONTRE_BRUIT_SILENCIEUX: float = 0.5
RENCONTRE_BRUIT_FREQ_MIN: float = 0.6
RENCONTRE_BRUIT_FREQ_MAX: float = 1.5
RENCONTRE_BRUIT_SECOND_MAX: float = 1.5

# ── Facteur SIMULÉ (banc d'essai /admin/simulateur) ──────────────────────
# Le simulateur doit pouvoir répondre à « et si le facteur valait 10 ? » SANS toucher ni
# la base ni la partie des joueurs. Un simple `character_stats.FACTEUR_DEGATS_ARMURE = 10`
# le temps du calcul contaminerait tout le serveur : un joueur qui résout un combat
# pendant la seconde du run verrait ses dégâts changer sans rien avoir demandé.
#
# D'où un ContextVar, comme le cache de documents (cf. RequestDocCacheMiddleware) : un
# endpoint `def` tourne dans le threadpool avec une COPIE du contexte, donc un `set()`
# fait pendant la requête n'est vu que par ELLE. Aucun verrou nécessaire, aucune fenêtre
# de contamination.
#
# ⚠️ Toujours lire le facteur par `facteur_degats_armure()` dans un CALCUL de dérivée.
# La globale reste la valeur du monde : c'est elle que publie `current_world_variables()`
# et que recharge `load_world_variables()` — un facteur simulé ne doit jamais fuiter vers
# l'écran des variables de monde ni vers le doc CouchDB.
_FACTEUR_ARMURE_SIMULE: contextvars.ContextVar = contextvars.ContextVar(
	"_facteur_armure_simule", default=None)


def facteur_degats_armure() -> int:
	"""Facteur EFFECTIF ici et maintenant : celui du monde, ou celui d'une simulation en
	cours dans CETTE requête. Planché à 1 — un facteur nul serait une division par zéro
	dans les trois dérivées qui l'utilisent (PA, dégâts cc, dégâts cd)."""
	simule = _FACTEUR_ARMURE_SIMULE.get()
	return max(1, int(simule if simule else FACTEUR_DEGATS_ARMURE))


@contextlib.contextmanager
def facteur_degats_armure_simule(valeur):
	"""Le temps du bloc, les dérivées se calculent avec `valeur` — pour la requête
	courante seulement. `None`, 0 ou la valeur du monde ⇒ rien n'est posé (le contexte
	reste vierge et l'on repart exactement sur le comportement d'avant)."""
	try:
		voulu = int(valeur or 0)
	except (TypeError, ValueError):
		voulu = 0
	# ⚠️ Le plancher à 1 ne s'applique qu'APRÈS ce test : le poser avant ferait d'un
	# champ vide (0, None) une simulation à facteur 1, soit la létalité maximale, là où
	# l'on veut ne rien surcharger du tout.
	if voulu <= 0 or voulu == int(FACTEUR_DEGATS_ARMURE):
		yield
		return
	jeton = _FACTEUR_ARMURE_SIMULE.set(voulu)
	try:
		yield
	finally:
		_FACTEUR_ARMURE_SIMULE.reset(jeton)

# ── Localisation des touches ─────────────────────────────────────────────────
# Un jet de d100 décide OÙ le coup porte, et seuls les PA de la pièce couvrant cette
# zone s'appliquent (plus ceux qui protègent partout : armure naturelle, bouclier).
#
# Forme = BORNES HAUTES CUMULÉES, et non des paires min/max : une table de bornes ne
# peut ni laisser de trou ni se chevaucher. Le jet tombe dans la première zone dont la
# borne est ≥ lui. Tête 01-07, Épaules 08-15, Torse 16-50, Bras 51-73, Jambes 74-89,
# Pieds 90-100.
#
# ⚠️ Les clés sont des ZONES, pas des slots : la correspondance zone → emplacement
# d'équipement vit dans `utils/characters.ZONE_SLOT` (« bras » y est le slot `mains`).
# Vider ce dict désactive la mécanique — les PA agrégés d'avant s'appliquent alors.
LOCALISATION_TOUCHES: dict[str, int] = {
	"tete": 7, "epaules": 15, "torse": 50, "bras": 73, "jambes": 89, "pieds": 100,
}

# Bonus de portée des armes de JET dérivé de la Force : portee_jet = item.portee + F // JET_PORTEE_F_DIV.
# Sur l'échelle ×10 (F ≈ 10-100), un diviseur de 20 donne +0 à +5 cases selon la puissance.
JET_PORTEE_F_DIV: int = 20

# COMBAT À DEUX ARMES : malus de précision des coups de la SECONDE arme (et des suivantes),
# levé par la passive `ambidextre` (cf. combat.coups_du_profil). 0 = aucun malus.
DEUX_ARMES_MALUS_SECOND: int = 20

# TYPOLOGIE de précision des armes de corps à corps, posée par tag sur l'item :
# `lourde`, `legere`, aucun des deux ⇒ « equilibree ». Poids (F, Ag) de la précision,
# divisée par 4 : lourde (3F+Ag), équilibrée (2F+2Ag), légère (F+3Ag). La légère EST le `cc`
# d'avant la typologie : mains nues et attaques naturelles des monstres la gardent. Le tir
# et le jet ne sont pas concernés (`cd`). Tags posés par `dev/gen_typologie_armes.py`.
TAG_ARME_LOURDE: str = "lourde"
TAG_ARME_LEGERE: str = "legere"
TYPOLOGIE_CC: dict[str, tuple] = {
	"lourde": (3, 1), "equilibree": (2, 2), "legere": (1, 3),
}
# Facteur multipliant la distance entre 2 protagoniste dont l'un est furtif. 
# Le resultat obtenu vient augmenté la difficulte du jet de detection
DETECTION_DISTANCE_FACTEUR: int = 5
# MÉFIANCE CUMULATIVE (Auteur, 09/12) : chaque NOUVELLE entrée dans l'ombre au cours d'un même
# combat ajoute ce nombre de points au seuil de détection des monstres (la 1re est gratuite).
DETECTION_MEFIANCE_RETOUR: int = 10
# LOT 2 de l'IA (Auteur, 09/12). ATTAQUE D'OPPORTUNITÉ : quitter le contact d'un ennemi qui vous
# voit et vous fait face lui offre un coup gratuit, une fois par tour de combat (1 = actif).
ATTAQUE_OPPORTUNITE: int = 1
# DOS À DOS : après une frappe venue de l'ombre, le groupe de monstres se met en hérisson pendant
# ce nombre de ses tours — plus de dos, et il se resserre s'il ne voit personne.
HERISSON_TOURS: int = 2
# MAILLON FAIBLE : un monstre d'Int au moins égale (IA de cible par défaut) vise d'abord, parmi
# ceux qu'il atteint ce tour, le lanceur en incantation, puis le soigneur, puis le plus blessé.
MAILLON_FAIBLE_INT: int = 40
# LOT 3 (Auteur, 09/12). AFFIXES D'ÉLITE : un spécimen de profil au moins de ce niveau reçoit,
# avec cette chance, 1 à `ELITE_AFFIXE_MAX` traits nommés dans son titre (utils/elites.py).
ELITE_AFFIXE_NIVEAU_MIN: int = 4
ELITE_AFFIXE_PROBA: float = 0.35
# Chance d'affixe PAR NIVEAU de profil (Auteur, 10/12) ; niveau au-delà du barème ⇒ la dernière
# valeur, en deçà ou barème vide ⇒ `ELITE_AFFIXE_PROBA`.
ELITE_AFFIXE_PROBA_NIVEAU: dict[str, float] = {"4": 0.35, "5": 0.5, "6": 0.65}
ELITE_AFFIXE_MAX: int = 3
ELITE_VIGILANT_DETECTION: int = 25   # points de détection en plus (Vigilant)
ELITE_VENGEUR_PCT: float = 0.15      # dégâts de l'explosion = part des PV max (Vengeur)
ELITE_REGENERANT_PCT: float = 0.05   # PV max régénérés par tour (Régénérant)
ELITE_ENRAGE_SEUIL: float = 0.5      # part des PV sous laquelle il enrage (Enragé)
ELITE_ENRAGE_BUFF: int = 15          # F et Ag gagnées en enrageant
# DEBUFFS selon le PROFIL (Auteur, 09/12 ; utils/debuffs_monstre.py) : chance par niveau de profil
# qu'un humanoïde reçoive un debuff de son rôle (mage, archer, mêlée) ; absent du barème = aucun.
MONSTRE_DEBUFF_PROBA_NIVEAU: dict[str, float] = {"3": 0.35, "4": 0.5, "5": 0.65, "6": 0.8}
# RENFORT des hauts profils (Auteur, 10/12 ; utils/renfort_monstre.py), hors espèce `unique` :
# PA naturels AJOUTÉS par niveau de profil (absent du barème = 0) ;
MONSTRE_ARMURE_PROFIL_NIVEAU: dict[str, int] = {"5": 1, "6": 2}
# chance par niveau de profil d'une compétence innée ACTIVE de plus, tirée au pool de sa famille.
MONSTRE_COMPETENCE_PROBA_NIVEAU: dict[str, float] = {"5": 0.5, "6": 0.8}
# ANTI-SOIN : part maximale (en %) des soins qu'un effet peut retirer.
ANTI_SOIN_PCT_MAX: int = 90
# BOSS À PHASES : seuils de PV (en part des PV max) où un `boss` change de comportement.
BOSS_PHASES_SEUILS: list = [0.66, 0.33]

# XP gagnée à la découverte d'un lieu (fallback si le lieu n'a pas de xp_decouverte).
XP_DECOUVERTE_LIEU: int = 10

# Progression de niveau (suite arithmétique, remplace les ex-seuils ×3) : le passage au
# niveau n coûte XP_NIVEAU_BASE + (n−1)·XP_NIVEAU_INCREMENT. Avec les défauts 50/100 :
# coûts par niveau 50, 150, 250, … → XP cumulée quadratique 50, 200, 450, 800, 1250…
# INCREMENT > 0 garantit chaque niveau strictement plus cher que le précédent ;
# INCREMENT = 0 → coût constant par niveau. Réglable à chaud (world-vars).
XP_NIVEAU_BASE: int = 50
XP_NIVEAU_INCREMENT: int = 100

# Dans une ville (lieu à image TOWNS), niveau de profil de monstre maximal rencontrable.
TOWN_PROFIL_NIVEAU_MAX: int = 2

# V coûte 10× plus cher, toutes les autres stats coûtent 1 par point au-dessus du min racial
XP_COEFF: dict[str, int] = {"V": 10}
XP_VOC_COEFF: int = 5
# Plafond du niveau de VOCATION (principal comme compagnon) : `spend_xp_vocation` refuse
# au-delà, la fiche masque le bouton « Monter ». 10 = le contenu des compétences (1 → 10).
VOC_NIVEAU_MAX: int = 10
# PALIER de vocation (utils/palier_vocation.py) : talents (compétences de la vocation + sorts
# de son école native) du niveau n à avoir appris pour monter de n à n+1 — plafonné au
# contenu du palier (un palier qui en offre moins n'exige que ce qu'il offre).
VOC_TALENTS_MIN: int = 2
# CHANGEMENT DE VOCATION (utils/vocations.py). Vers une vocation NOUVELLE :
# round(BASE × FACTEUR^(n + k)), n = niveau de la vocation quittée, k = vocations déjà
# pratiquées hors la courante (le correctif contre le papillonnage). Vers une vocation déjà
# CONNUE : min(RETOUR, prix d'un changement neuf).
VOC_CHANGEMENT_BASE: int = 5
VOC_CHANGEMENT_FACTEUR: float = 1.5
VOC_RETOUR_COUT: int = 10

# Réduction du plafond pour les stats hors quota d'accessibilité
# V perd 1 point, toutes les autres perdent 10 points sous le max racial
_SUB_CAP_REDUCTION: dict[str, int] = {"V": 1}

# ── Économie marchande ────────────────────────────────────────────────────────
# Prix dérivé d'un objet vendable sans champ `valeur` (en cuivre) :
#   cuivre = poids × MULT_RARETE[rarete] × PRIX_DERIVE_BASE
PRIX_DERIVE_BASE: float = 2.0
MULT_RARETE: dict[str, float] = {
	"commun": 1, "peu_commun": 10, "rare": 30, "tres_rare": 100, "legendaire": 500, "mythique": 1000, "divin" : 10000
}
# Catégories d'objets qui sont des MATIÈRES ou des DEMI-PRODUITS, pas des pièces finies :
# elles n'entrent pas au catalogue de commande d'un artisan (`marche.item_commandable`) et ne
# sont jamais personnalisables sur mesure (`marche.est_intermediaire`).
#
# ⚠️ Classement par CATÉGORIE et non par « cet objet est-il consommé par une recette ? ».
# Ce second critère a été mesuré et écarté : `item_sous_categorie` retombe sur `categorie`
# quand `sous_categorie` est vide, donc une recette consommant la clé `arme` fait passer TOUTES
# les armes pour des intermédiaires (l'Arc long, la Plumbata, l'armure de cuir et le harnais
# quittaient le catalogue). La catégorie, elle, classe juste : au dump du 20/09, les 438 items
# `composant`/`metal` sont sans exception non équipables (`slots` vide).
CATEGORIES_INTERMEDIAIRES: set = {"composant", "metal"}
# Pièces FINIES qui se commandent au catalogue mais ne se PERSONNALISENT pas sur mesure
# (`marche.est_personnalisable`) : leur valeur tient à leur contenu ou à leur nature, pas à
# leur matière — un grimoire enseigne un sort, une lettre de créance identifie, une miche se
# mange. Le tag `personnalisable` sur un doc item déroge (grimoire de pacte enluminé), le tag
# `non_personnalisable` ferme un cas isolé. ⚠️ Ne touche PAS `item_commandable`.
CATEGORIES_NON_PERSONNALISABLES: set = {"livre", "document", "munition"}
# Comparées à la `sous_categorie` ÉCRITE du doc (jamais au repli sur `categorie`).
SOUS_CATEGORIES_NON_PERSONNALISABLES: set = {"legume", "fruit", "boulangerie", "cuisine"}
# ── Approvisionnement des ateliers (au tick) ─────────────────────────────────────
# Ce qu'un marchand achète au joueur ET les matières « feuilles » à auto-approvisionner ne
# sont PLUS des world-vars : ils sont DÉRIVÉS des recettes (`recette:*`, champ `lieu_categorie`
# + matières d'entrée) par `utils/marche.py` (`besoins_categorie` / `appro_leaves_categorie`).
# Seul reste réglable ici le **débit/tick** de l'appro (que les recettes n'encodent pas) :
# à chaque `tick_atelier` (vente/visite), chaque feuille consommée par les recettes du lieu
# (entrée jamais produite, hors `carcasse`) est injectée à `APPRO_DEBIT[sous_cat]` unités
# (sinon `APPRO_DEBIT_DEFAUT`). En pratique : les métaux pour l'armurerie. Un débit à 0
# désactive l'appro de la matière (garde `q > 0`) : `herbe` et `seve` restent fournies
# par la récolte des joueurs, pas par l'atelier.
# ⚠️ Une clé item-ref (`item:mithril`) se règle SOUS SON ID : sans entrée dédiée, le débit
# retombe sur la sous-catégorie du doc (`metaux_precieux` pour les trois lingots), puis sur le
# défaut — jamais sur la clé courte `mithril`.
APPRO_DEBIT: dict[str, int] = {
	"fer": 5,
	"acier": 3,
	"bronze": 5,
	"mithril": 1,
	"herbe": 0,
	"seve": 0,
	"item:mithril": 1,
	"item:orichalque": 1,
	"item:adamantite": 1,
	"cuir_brut": 1,
	"crins": 1,
	"tendons": 1,
	"boyaux": 1,
	"graisse": 1,
	"poils": 1,
	"os": 1,
	"plumes": 1,
	"sang": 1,
	"coeur": 1,
	"crocs": 1,
	"yeux": 1,
	"crane": 1,
	"griffes": 1,
	"viande": 1,
	"foie": 1,
	"item:viande": 1,
	"item:foie": 1,
	"item:boyaux": 1,
	"item:graisse": 1,
	"item:Herbes_medicinales": 2,
	"item:Seve_de_chene": 2,
	"item:Herbes_a_bruler": 2,
}
APPRO_DEBIT_DEFAUT: int = 5
# Matières LIVRÉES À UNE CATÉGORIE PAR DÉCLARATION, sans qu'aucune de ses recettes les consomme :
# {categorie_de_lieu: [clé matière, …]}. Le fournisseur les apporte comme une feuille
# (`approvisionner` : réserve + comptoir, au débit `APPRO_DEBIT`), et le lieu les rachète au
# joueur (`besoins_categorie`). Fusion comprise : une grande maison reçoit aussi ce qu'on
# déclare pour les métiers qu'elle réunit.
# POURQUOI : une matière de SUR-MESURE (les lingots précieux) n'est l'intrant d'aucune recette —
# sans cette table, il aurait fallu inventer des pièces pour qu'elle soit livrée quelque part.
APPRO_EXTRA: dict[str, list] = {
	"grand_arsenal": ["item:mithril", "item:orichalque", "item:adamantite"],
	"tannerie": ["cuir_brut", "tendons", "graisse"],
	"armurerie": ["crins", "tendons", "plumes", "crocs"],
	"atelier_de_cirier": ["crins", "graisse", "poils", "sang"],
	"bourrellerie": ["crins"],
	"brosserie": ["crins", "poils", "plumes"],
	"corderie": ["crins"],
	"lutherie": ["crins", "boyaux", "poils", "os"],
	"atelier_de_l_empenneur": ["tendons", "boyaux", "plumes"],
	"cordonnerie": ["tendons"],
	"fletcher": ["tendons", "boyaux", "plumes"],
	"taxidermie": ["tendons", "graisse", "poils", "os", "plumes", "crocs", "yeux", "crane", "griffes"],
	"boyauderie": ["boyaux", "graisse", "viande"],
	"apothicairerie": ["graisse", "foie"],
	"cabinet_des_specimens": ["graisse", "sang", "coeur", "yeux"],
	"fumoir": ["graisse", "coeur", "viande", "foie"],
	"laboratoire_d_alchimie": ["graisse", "sang", "coeur", "yeux", "griffes"],
	"salaison": ["graisse", "coeur", "viande"],
	"savonnerie": ["graisse"],
	"necromancie": ["poils", "crane"],
	"tissage": ["poils"],
	"atelier_d_artisan": ["os"],
	"bijouterie": ["os", "crocs", "griffes"],
	"tabletterie": ["os", "sang", "crocs", "crane"],
	"grande_manufacture_textile": ["plumes"],
	"plumasserie": ["plumes"],
	"scriptorium": ["plumes", "sang"],
	"cuisine": ["coeur", "viande", "foie"],
	"maison_des_conserves": ["item:viande", "item:boyaux"],
	"grandes_halles_alimentaires": ["item:foie", "item:graisse"],
}

# ── Magasins de niveau supérieur (grandes manufactures) ─────────────────────────
# Une catégorie de lieu peut EN INCLURE d'autres : ses recettes, ce qu'elle achète au joueur
# et ses feuilles d'approvisionnement sont l'UNION des siennes et de celles des catégories
# incluses. Une `grande_apothicairerie` sait donc tout faire de l'apothicairerie ET du
# jardinier, plus ses propres recettes — dont les intrants croisent plusieurs des métiers
# réunis, ce qu'aucune boutique de base ne peut avoir en stock.
#
# ⚠️ Résolu À LA LECTURE des index de `utils/marche.py` (`categories_incluses`) : aucune
# recette n'est dupliquée en base, et la table reste réglable à chaud depuis /admin — le
# rechargement des variables de monde vide déjà `reset_prix_cache()`.
LIEU_CATEGORIES_FUSION: dict[str, list[str]] = {
	"grande_apothicairerie":             ["apothicairerie", "jardinier"],
	"institut_medico_alchimique":        ["apothicairerie", "laboratoire_d_alchimie"],
	"grand_arsenal":                     ["armurerie", "tannerie", "bourrellerie", "corderie",
										  "fletcher", "atelier_de_l_empenneur"],
	"grande_manufacture_du_cuir":        ["tannerie", "maroquinerie", "cordonnerie", "bourrellerie"],
	"grande_manufacture_textile":        ["tissage", "plumasserie", "brosserie"],
	"grandes_halles_alimentaires":       ["boucherie", "salaison", "fumoir", "cuisine"],
	"grande_orfevrerie":                 ["bijouterie", "tabletterie"],
	"manufacture_des_instruments":       ["lutherie", "boyauderie", "plumasserie"],
	"grande_maison_des_arts":            ["atelier_d_artisan", "bijouterie", "tabletterie"],
	"manufacture_des_savons_et_parfums": ["savonnerie", "apothicairerie", "atelier_de_cirier"],
	"grand_scriptorium":                 ["scriptorium", "atelier_de_cirier"],
	"grand_laboratoire_alchimique":      ["laboratoire_d_alchimie", "apothicairerie", "bijouterie"],
	"institut_de_thanaturgie":           ["necromancie", "laboratoire_d_alchimie"],
	"cabinet_des_specimens":             ["taxidermie", "plumasserie", "tabletterie", "necromancie"],  # nécromant : Auteur, 11/12/2026
	"grande_corderie":                   ["corderie", "boyauderie", "tissage"],
	"grand_atelier_d_empennage":         ["atelier_de_l_empenneur", "plumasserie", "fletcher"],
	"grande_boulangerie":                ["boulangerie", "cuisine"],
	"maison_des_conserves":              ["boucherie", "salaison", "fumoir", "boulangerie"],
	# Bibliothèques (Auteur, 22/11/2026) : tout le rayon du scriptorium, ce qui les distingue
	# est leur plafond de récits historiques (`RECITS_PLAFOND`).
	"bibliotheque":                      ["scriptorium"],
	"grande_bibliotheque":               ["bibliotheque"],
}


# ── Marchandage ─────────────────────────────────────────────────────────────────
# Le prix d'une transaction est interpolé entre le min et le max de l'objet
# (`valeur` à deux bornes, sinon min dérivé et max = min × PRIX_MAX_FACTEUR). Le
# marchandage est un jet opposé Cha joueur vs Cha marchand. Le Cha du marchand vient
# de CHA_MARCHAND_PAR_CATEGORIE[lieu.categorie], sinon du global CHA_MARCHAND (un
# champ `cha` posé sur le doc lieu le supplante).
CHA_MARCHAND: int = 50
# Une grande maison marchande mieux qu'un atelier de quartier : elle réunit plusieurs métiers
# sous un toit et n'a pas besoin de la vente. Dérivé de la table de fusion pour qu'ouvrir une
# catégorie supérieure n'oblige jamais à penser à deux endroits.
CHA_MARCHAND_PAR_CATEGORIE: dict[str, int] = {
	"bijouterie": 70,
	**{cat: 65 for cat in LIEU_CATEGORIES_FUSION},
}
PRIX_MAX_FACTEUR: float = 3.0
# Marge appliquée à chaque étape de transformation (coût de revient propagé) :
# prix_produit ≈ coût_ingrédients × (quantite_matiere / quantite_produite) × MARGE_TRANSFO.
# Composé sur les chaînes (produit en N étapes ≈ ×MARGE^N). Réglable à chaud via /admin.
MARGE_TRANSFO: float = 5.0
# Rachat : un lieu rachète au joueur les biens qu'il produit, dans une bande plafonnée à son
# coût de revient `pmin` → `[round(pmin × RACHAT_FACTEUR), pmin]` (garantit rachat ≤ pmin ≤ prix
# de vente, quelle que soit la relation). `RACHAT_FACTEUR` ∈ ]0,1] = plancher de la bande.
RACHAT_FACTEUR: float = 0.6

# ── Négociant (« marchand pur », utils/negoce.py) ────────────────────────────────
# Catégories de lieu qui achètent TOUT sans recette. Rachat = V × (1 − commission), V = pmin,
# commission LINÉAIRE en relation : MAX à 0, MIN à 100 (aucun marchandage côté vente).
CATEGORIES_NEGOCE: list = ["negociant"]
NEGOCE_COMMISSION_MIN: float = 0.10
NEGOCE_COMMISSION_MAX: float = 0.30
# Valeur (pmin, cuivre) à partir de laquelle un objet racheté part en RAYON ; en dessous il
# part au flux (ville ou propriété), ou se convertit en cuivre s'il n'y sert à personne.
NEGOCE_SEUIL_REVENTE_CUIVRE: int = 2000
# Conversion = RACHAT_FACTEUR × V × (1 + bonus). ⚠️ Doit rester ≤ V (tests/test_negoce.py) :
# au-delà, acheter à V puis confier au négociant rapporterait.
NEGOCE_BONUS_CONVERSION: float = 0.25

# ── Jets de dés (seuils de critique génériques) ──────────────────────────────────
# Bornes de critique applicables à TOUT jet d100 (marchandage, combat, etc.) :
# roll ≤ CRIT_REUSSITE_MAX = réussite critique ; roll ≥ CRIT_ECHEC_MIN = échec critique.
CRIT_REUSSITE_MAX: int = 5
CRIT_ECHEC_MIN: int = 96
# Diviseur de l'écart de Chance dans les seuils de critique EN COMBAT : delta =
# Ch attaquant − Ch cible, et les deux fenêtres glissent de (delta // W) — la chance
# élargit la réussite critique ET repousse l'échec critique, symétriquement. Les deux
# bornes ci-dessus restent des garde-fous : un jet ≤ CRIT_REUSSITE_MAX est toujours une
# réussite critique, un jet ≥ CRIT_ECHEC_MIN toujours un échec. Plus W est grand, moins
# la Chance pèse ; 0 = mécanique désactivée (fenêtres fixes).
CRIT_CHANCE_DIVISEUR: int = 10

# Nombre de cases de la barre d'action de combat (grille 10 colonnes × 2 rangées).
# Chaque personnage y range ses actions à une position STABLE — c'est ce qui permet la
# mémoire musculaire. Trois entrées sont obligatoires (mêlée, ramasser, fuir) : elles se
# déplacent librement mais ne peuvent jamais être retirées. Réduire cette valeur tronque
# la barre par la fin ; les entrées au-delà sont oubliées à la première écriture.
COMBAT_SLOTS_MAX: int = 15

# ── Animations de combat (feuilles de sprites `animation:*`) ─────────────────────
# Animation jouée SUR LA CIBLE quand un coup porte, par CANAL. Un doc de contenu
# (`sort:*`, `competence:*`, `item:*`, `espece:*`) peut porter son propre champ
# `animation` : il prime toujours (cf. animations.animation_pour). Cette table n'est que
# le REPLI, canal par canal.
# ⚠️ Valeurs vides par défaut : aucun fichier du dossier `icons/effects` n'a de découpe
# garantie sans configuration, et une animation mal découpée est pire que pas d'animation.
# Le contenu se règle en base (/admin → variables de monde), jamais dans le code.
# Valeurs de la base (sons d'action `animation:son_*`) ; une animation absente = aucun effet.
COMBAT_ANIMATIONS_DEFAUT: dict[str, str] = {
	"cac": "animation:son_cac", "jet": "animation:son_jet", "tir": "animation:son_tir",  # modes d'attaque du joueur
	"monstre": "animation:son_monstre",  # attaque de monstre sans animation d'espèce
	"sort": "animation:son_sort", "competence": "animation:son_competence", "consommable": "animation:son_consommable",
	"soin": "animation:son_soin", "buff": "animation:son_buff", "debuff": "animation:son_debuff",  # effets sans dégâts
	"miss": "animation:son_miss", "fumble": "animation:son_fumble", "dissipation": "animation:son_dissipation",
}

# ── Relation marchand (marchandage volontaire) ───────────────────────────────────
# La relation perso×lieu (doc `type:"relation"`) est un entier sur 0–100, neutre à
# 50. Elle pondère le prix de base (sans marchander : médian à 50, meilleur au-dessus,
# pire en dessous) ET le seuil du marchandage volontaire, via l'écart au neutre
# (relation−50) × RELATION_SEUIL_COEFF. Relation 0 = transactions interdites au lieu.
# Marchander = action explicite : crit réussite (CRIT_REUSSITE_MAX) → +1 relation ; crit
# échec (CRIT_ECHEC_MIN) → −1 relation ET blocage du marchandage pendant MARCHANDAGE_BLOCAGE_SECONDES.
RELATION_INITIALE: int = 50
RELATION_SEUIL_COEFF: float = 2.0
MARCHANDAGE_BLOCAGE_SECONDES: int = 3600
# Le jet de marchandage est mené par le membre du groupe au plus haut Cha (buffs compris) :
# un compagnon ne prend la parole à la place du joueur que si sa confiance atteint ce seuil.
# ⚠️ Ne concerne QUE les compagnons (le principal n'a pas d'affinité envers lui-même) : 0 =
# tous les compagnons éligibles, PAS « principal seul » (miroir de QUETE_TRANSPORT_RELATION_MIN).
MARCHANDAGE_COMPAGNON_AFFINITE_MIN: int = 50
# Fidélité : commercer régulièrement répare une relation dégradée. Tous les
# RELATION_FIDELITE_TRANSACTIONS échanges (ventes ET achats confondus) avec le MÊME lieu,
# +1 de relation tant qu'elle est SOUS RELATION_FIDELITE_SEUIL.
# ⚠️ Le compteur ne tourne QUE sous le seuil (remis à zéro au-dessus) : il faut 10 échanges
# depuis la brouille pour regagner un point. 0 transaction = mécanique désactivée.
# Le seuil peut être réglé AU-DESSUS du neutre (50) pour que la fidélité mène plus haut.
RELATION_FIDELITE_TRANSACTIONS: int = 10
RELATION_FIDELITE_SEUIL: int = 55
# Seuil de « bonne réputation » par défaut pour les PNJ (services gratuits/améliorés,
# conditions de dialogue relation_min) = palier « Estimé ». Surchargable par PNJ
# dans la donnée (`gratuit_si.seuil`, `condition.relation_min.seuil`).
PNJ_REPUTATION_SEUIL: int = 56

# ── Quêtes (guilde + moteur de génération) ───────────────────────────────────────
# Le tableau d'une guilde maintient un pool de QUETE_BOARD_TAILLE offres générées
# (complété à la volée à chaque ouverture, en plus des quêtes authorées). La quantité
# d'objectif est tirée dans [QUETE_QTE_MIN, QUETE_QTE_MAX] (réduite pour les cibles
# difficiles). Récompenses dérivées de l'XP unitaire du combat (cohérence avec le grind) :
# xp = round(xp_unitaire × quantite × QUETE_XP_FACTEUR) ; cuivre = round(xp × QUETE_CUIVRE_PAR_XP).
QUETE_BOARD_TAILLE: int = 6
QUETE_QTE_MIN: int = 2
QUETE_QTE_MAX: int = 8
QUETE_XP_FACTEUR: float = 1.5
QUETE_CUIVRE_PAR_XP: float = 3.0
# Poids max (kg) d'un objet d'une quête de collecte : on ne réclame pas d'objet plus lourd
# (ex. un arbre entier) — pour le bois, on cible des pièces transportables de l'essence.
QUETE_COLLECT_POIDS_MAX: float = 100.0
# RAYON (cases, distance de Chebyshev) autour duquel une CAPITALE chasse dans le pays qu'elle
# relie (`quetes.pays_relies`) : kill, collect, chasse du tableau ET épreuve de rang n'y visent que
# les zones dont le centre est à ≤ ce rayon d'une porte de la capitale sur la carte du pays. Sans
# lui, Lutecia envoyait traquer un griffon au cœur des Alpes, à travers tout le pays.
# 0 (ou moins) = pays entier (comportement d'avant).
QUETE_PAYS_RAYON: int = 10
# Durée de vie d'une offre GÉNÉRÉE au tableau : passé son terme, elle est réputée prise par
# un autre aventurier — son doc est supprimé et une nouvelle offre la remplace (péremption
# PARESSEUSE, évaluée à l'ouverture du tableau). Les 6 offres naissant au même instant, un
# délai fixe ferait basculer tout le tableau d'un bloc : la durée effective est donc tirée
# dans [D × (1 − JITTER), D × (1 + JITTER)] → le tableau tourne par petites touches.
# JITTER = 0 → durée fixe (bascule en bloc).
QUETE_BOARD_DUREE_SECONDES: int = 3600
QUETE_BOARD_DUREE_JITTER: float = 0.5

# ── Renom de cité (utils/renom.py) ───────────────────────────────────────────────
# Renom = somme des écarts à RELATION_INITIALE de toutes les cotes du personnage dans la cité.
# SEUIL_* : entrée des paliers Connu, Estimé, Protégé, Figure. Tout le reste vaut PAR PALIER (0 à 4) :
# PRIME_PCT = prime de cuivre du tableau de guilde ; CONFIANCE = points ajoutés à la cote pour une
# course ou une progéniture ; COURSE_PROBA_PCT = fréquence de ces offres ; CARGAISON_PCT = bornes ET
# prime d'une course ; PRIX_COTE = points de cote pour les prix ; REMISE_PCT = nuit, guide, contrat de
# mission, logement ; RENSEIGNEMENT_COTE = points de cote pour le jet 🔎. 0 = effet désactivé.
RENOM_SEUIL_CONNU: int = 10
RENOM_SEUIL_ESTIME: int = 30
RENOM_SEUIL_PROTEGE: int = 60
RENOM_SEUIL_FIGURE: int = 100
RENOM_PRIME_PCT: float = 5.0
RENOM_CONFIANCE: int = 5
RENOM_COURSE_PROBA_PCT: float = 25.0
RENOM_CARGAISON_PCT: float = 10.0
RENOM_PRIX_COTE: int = 2
RENOM_REMISE_PCT: float = 3.0
RENOM_RENSEIGNEMENT_COTE: int = 10
# Tableau de guilde : places RÉSERVÉES aux Estimés, en plus de QUETE_BOARD_TAILLE ; nombre d'offres
# générées toujours ouvertes à tous, quel que soit leur rang.
QUETE_BOARD_RESERVEES: int = 1
QUETE_BOARD_OUVERTES_MIN: int = 3
# Abandon VOLONTAIRE d'une quête : points perdus par lieu de la maison du donneur (course échue et
# escorté mort restent à QUETE_TRANSPORT_RELATION_DELTA).
QUETE_ABANDON_RELATION_DELTA: int = 3

# ── Quêtes de transport (magasins) ───────────────────────────────────────────────
# À chaque ENTRÉE dans un lieu marchand, le tenancier a QUETE_TRANSPORT_PROBA de chance
# de proposer une course : livrer une cargaison à un autre magasin qui rachète ces biens,
# en QUETE_TRANSPORT_DUREE_SECONDES de temps RÉEL. La cargaison est bornée par DEUX
# contraintes (poids cumulé ET nombre d'objets) : on empile les instances une à une et on
# s'arrête dès que l'ajout suivant franchirait l'une d'elles.
# Récompense : QUETE_TRANSPORT_XP (× (1 + distance) si la destination est dans une autre
# ville) + une prime de round(xp × QUETE_CUIVRE_PAR_XP). Réussite → +QUETE_TRANSPORT_RELATION_DELTA
# de relation avec le magasin donneur ; échec (délai dépassé) ou abandon → −autant.
QUETE_TRANSPORT_PROBA: float = 0.30
QUETE_TRANSPORT_DUREE_SECONDES: int = 3600
QUETE_TRANSPORT_POIDS_MAX: float = 100.0
QUETE_TRANSPORT_NB_MAX: int = 10
QUETE_TRANSPORT_XP: int = 10
QUETE_TRANSPORT_RELATION_DELTA: int = 1
# Réussir une quête monte la réputation chez son DONNEUR (tous canaux : tableau de guilde,
# épreuve de rang, commission de donjon, course, escorte). Variable DISTINCTE de la sanction
# ci-dessus : le gain s'applique à un canal répétable (le tableau), la sanction non — il faut
# pouvoir baisser l'un sans toucher à l'autre. ⚠️ Asymétrie voulue : la maison punit
# collectivement (`lieux_solidaires`), elle ne remercie QUE le donneur.
QUETE_REUSSITE_RELATION_DELTA: int = 1
# On ne confie pas sa marchandise à quelqu'un qu'on voit d'un mauvais œil : sous ce seuil de
# relation, le tenancier ne propose AUCUNE course générée (0 = garde-fou désactivé). Ne concerne
# pas les courses ÉCRITES (`services.transport.offre`), que le scénario décide de confier.
QUETE_TRANSPORT_RELATION_MIN: int = 50
# À la livraison, chaque objet a cette chance de finir en RAYON (`stock_vente`) du magasin
# destinataire — à condition qu'il vende ce produit (`lieu_produit`). Le reste part à
# l'atelier / à la consommation : la course a donc un effet visible mais partiel sur l'étal.
QUETE_TRANSPORT_STOCK_PROBA: float = 0.50

# ── Quêtes de chasse (élite à profil élevé) + rang de guilde ─────────────────────
# Traquer UN ennemi marqué d'un profil élevé dans un lieu précis. L'élite valant bien plus
# qu'un individu normal, son XP est majorée : xp = round(xp_unitaire × QUETE_CHASSE_XP_FACTEUR)
# (cuivre via QUETE_CUIVRE_PAR_XP). À l'entrée d'un COMPTOIR de guilde avec PNJ présent,
# QUETE_CHASSE_PROBA_RANG donne la chance de se voir proposer une épreuve de rang (grade `max`).
QUETE_CHASSE_XP_FACTEUR: float = 3.0
QUETE_CHASSE_PROBA_RANG: float = 0.5
# Rang le plus élevé qu'un comptoir de guilde peut délivrer quand son doc lieu ne porte pas de
# `rang_max`. Une guilde ne promeut pas au-delà de ce que son bestiaire justifie : monter plus
# haut demande la guilde d'une autre cité. ⚠️ Valeur hors de recrutement.RANGS ⇒ plus aucune
# promotion nulle part (symptôme bruyant, préféré à un plafond silencieusement trop permissif).
RANG_GUILDE_MAX_DEFAUT: str = "D"
# PLANCHER DE PUISSANCE de la cible d'une épreuve de rang : rang VISÉ → `potentiel_combat`
# minimum de l'espèce sous son profil résolu, ÉQUIPEMENT ESPÉRÉ et bonus humanoïde compris,
# × le facteur de FUITE INTERDITE (`potentiel.potentiel_menace`, la mesure du rang de
# /admin/table ; facteur ajouté le 04/11, après la calibration ci-dessous). Une cible sous le plancher est
# écartée ; plus aucune ⇒ pas d'épreuve (fail-closed). Rang absent ⇒ aucun plancher. Calibré
# sur le dump du 2026-10-13 : à Auxerre, le grade max (`combattant`) va de 8 (écureuil) à 57
# (grand sanglier) — E garde loup/sanglier/cerf/gobelin armé/grand sanglier, D le seul grand
# sanglier ; au-delà, ≈ quartiles et queue du bestiaire sans profil (Q3 108, P90 179, P99 463),
# car ces rangs exigent le bestiaire d'autres cités.
QUETE_RANG_POTENTIEL_MIN: dict[str, float] = {
	"E": 25.0, "D": 50.0, "C": 105.0, "B": 175.0, "A": 250.0, "S": 400.0, "S+": 600.0,
}
# Part de PROMOTION d'une épreuve de rang, ajoutée à l'XP de la bête (Auteur, 31/10) : le TIERS du
# coût du niveau d'entrée du rang VISÉ (chasse.xp_promotion). Niveaux d'entrée : table des rangs
# de la Guilde (Auteur, 12/08). Rang absent ⇒ aucune part. Le cuivre ne la suit pas.
QUETE_RANG_NIVEAU_ENTREE: dict[str, int] = {
	"E": 10, "D": 21, "C": 31, "B": 41, "A": 51, "S": 61, "S+": 81,
}
QUETE_RANG_PART_NIVEAU: float = 1 / 3

# ── XP d'un monstre et prix de sa dépouille (utils/xp_monstre.py) ─────────────────────────
# XP = courbe en PALIERS sur la menace du SPÉCIMEN (`potentiel.potentiel_menace`, espèce × grade
# tiré) : au plancher du rang R (`QUETE_RANG_POTENTIEL_MIN`), une bête rapporte XP_MONSTRE_PART_NIVEAU
# du coût du niveau d'entrée de R (`QUETE_RANG_NIVEAU_ENTREE`), interpolation linéaire entre deux
# planchers, prolongée au-delà du dernier (Auteur, 14/11 : un monstre S ≈ 1/20 du niveau 61, soit
# ≈ 20 victimes de son rang par niveau à TOUS les rangs ; 1/10 le 13/11). Aucune table de plus :
# les deux tables des rangs en sont la seule source.
XP_MONSTRE_PART_NIVEAU: float = 0.05
# Prix d'une DÉPOUILLE (carcasse, portion, ossements, résidu — tout item à `source_espece`) :
# CARCASSE_PRIX_REF_CUIVRE × (xp / CARCASSE_PRIX_REF_XP) ^ CARCASSE_PRIX_EXPOSANT, × poids de
# l'instance / poids moyen de la carcasse. Calibré sur le dump du 12/11 (Auteur, 13/11) : rang F
# médian (59 XP) ≈ 50 cu, rang S médian (726 XP) ≈ 40 000 cu.
CARCASSE_PRIX_REF_XP: float = 700.0
CARCASSE_PRIX_REF_CUIVRE: float = 36000.0
CARCASSE_PRIX_EXPOSANT: float = 2.66

# ── Focalisation ─────────────────────────────────────────────────────────────────
# Le personnage peut se focaliser sur une quête active : les tirages aléatoires sont
# biaisés vers son objectif. FOCUS_EVENEMENT_MULT multiplie le poids des entrées de
# `table_evenements` du type visé (combat pour kill, ressource pour collect) quand la
# cible est présente dans une zone active ; FOCUS_CIBLE_MULT multiplie le poids de la
# cible elle-même dans le tirage (espèce dans le pool de combat, item dans la récolte).
FOCUS_EVENEMENT_MULT: float = 3.0
FOCUS_CIBLE_MULT: float = 3.0
# Activité du moment (⋮ de « ⌛ Attendre un tour », utils/activites.py) : chasser, bois,
# cueillette… sans quête. Même mécanique, multiplicateurs propres : le type d'événement
# visé, puis les ressources de la famille à la récolte. Un seul biais par type de tirage,
# celui de la quête 🎯 d'abord.
FOCUS_ACTIVITE_EVENEMENT_MULT: float = 2.0
FOCUS_ACTIVITE_CIBLE_MULT: float = 3.0

# ── Sorts (magie) ────────────────────────────────────────────────────────────────
# Apprendre un sort coûte des points de caractéristique : (niveau_sort + 1) × SORT_COUT_COEFF
# (miroir de spend_xp_vocation), à condition de porter le grimoire qui l'enseigne et d'avoir
# le niveau de vocation requis. SORT_VOCATIONS_DEPART = vocations « pures magiciennes » qui
# choisissent UN sort gratuit (parmi les niveau 0 de leur vocation) à la création du perso.
SORT_COUT_COEFF: int = 2
# Test de CONCENTRATION : quand un lanceur encaisse un coup pendant une incantation longue
# ou alors qu'il entretient un sort maintenu, il jette un d100 sous
# `50 + Vol/CONCENTRATION_VOL_DIV − dégâts subis` (clampé [5, 95], cf.
# utils/sorts.seuil_concentration). Baisser le diviseur rend les mages plus solides sous le
# feu ; le monter en fait des artilleurs qu'il faut vraiment protéger.
CONCENTRATION_VOL_DIV: int = 2
SORT_VOCATIONS_DEPART: list = [
	"elementaliste", "mage", "illusionniste", "lettre", "druide",
	"chaman", "pretre", "necromancien", "demoniste",
]
# Accès aux sorts par ÉCOLE de magie. Les vocations polyvalentes (le lettré, « érudit
# universel ») peuvent ACHETER la pratique d'autres écoles avec des points de
# caractéristique — coût (niveau_ecole + 1) × MAGIE_ECOLE_COUT_COEFF (miroir des sorts).
# Chaque école achetée a son propre niveau (character["magies_apprises"]), monté
# séparément, sans impact sur les stats dérivées. Les spécialistes restent sur leur école
# native. Une école native se monte via spend_xp_vocation (vocations_niveaux).
MAGIE_POLYVALENTE_VOCATIONS: list = ["lettre"]
MAGIE_ECOLE_COUT_COEFF: int = 2

# ── Compétences (vocation) ───────────────────────────────────────────────────────
# Miroir des sorts pour les vocations non magiciennes : un doc `competence:*` porte une
# vocation, un niveau, un mode (passive/active) et des `effets` au même format. Apprendre
# une compétence coûte (niveau + 1) × COMPETENCE_COUT_COEFF points de caractéristique.
# Les vocations qui choisissent une compétence de niveau 0 à la création sont le COMPLÉMENT
# de SORT_VOCATIONS_DEPART (règle dérivée : on choisit un sort OU une compétence, jamais
# les deux) — pas de liste à maintenir en double.
COMPETENCE_COUT_COEFF: int = 2

# ── Charge portée → canalisation du mana ─────────────────────────────────────────
# Le poids n'est pas qu'une limite d'inventaire : c'est l'effort que le corps subit
# pendant qu'il manipule le mana. Le ratio `charge_magique / charge_max` (utils/charge_magie)
# renchérit les PM de LANCEMENT et l'entretien des sorts MAINTENUS — jamais la concentration
# ni les PA d'incantation, et jamais au point d'interdire la magie.
#
# ⚠️ `CHARGE_MAGIE_PEN_MAX = 0` DÉSACTIVE toute la mécanique : c'est l'interrupteur de repli
# si l'équilibrage déplaît, sans toucher une ligne de code.
#
# `FRANCHISE` : sous ce ratio, aucune pénalité — le mage voyage léger sans y penser. Le monter
# rend la magie confortable plus longtemps. `PEN_MAX` : la pénalité atteinte pile à 100 % de la
# capacité, approchée en QUADRATIQUE depuis la franchise (progression douce, aucune rupture).
# `PENTE_SURCHARGE` : ce qui s'ajoute par unité de ratio AU-DELÀ de 100 %, volontairement plus
# raide — la surcharge doit se payer. `PEN_PLAFOND` borne le tout (3.0 = coût ×4).
CHARGE_MAGIE_FRANCHISE: float = 0.25
CHARGE_MAGIE_PEN_MAX: float = 0.60
CHARGE_MAGIE_PENTE_SURCHARGE: float = 1.5
CHARGE_MAGIE_PEN_PLAFOND: float = 3.0
# Sensibilité d'un sort/compétence SANS champ `sensibilite_charge` (0 = insensible au poids,
# 1 = plein effet). Monter ce défaut durcit d'un coup tout le répertoire non annoté.
SENSIBILITE_CHARGE_DEFAUT: float = 0.5
# Borne du coefficient `charge_magique` d'un item (poids RESSENTI par la canalisation, défaut
# 1.0 = le poids physique) : < 1 pour un sac dimensionnel, > 1 pour un artefact léger mais
# pesant sur le mana. Le plafond évite qu'une donnée aberrante gèle la magie.
CHARGE_MAGIQUE_COEF_MAX: float = 10.0
# Bornes HAUTES des paliers lisibles, partagées par le serveur et l'affichage. Au-delà du
# dernier, c'est la surcharge. ⚠️ Muté en place au rechargement (lu par attribut de module).
CHARGE_MAGIE_PALIERS: dict[str, float] = {
	"legere": 0.25, "moderee": 0.5, "importante": 0.75, "lourde": 1.0,
}
# Plafond de la réduction (%) qu'un objet/buff peut apporter à la pénalité de charge (champ
# `effets.canalisation` : robe de mage, ceinture de force, bottes magiques). ⚠️ < 100 par
# construction : la charge ne doit JAMAIS pouvoir être entièrement annulée, sinon
# l'arbitrage « s'équiper ou canaliser » disparaît.
CANALISATION_REDUCTION_MAX: int = 90
# Renfort (%) d'un sort dont les composants CONSOMMÉS sont dépensés, EN PLUS de leur `bonus`
# écrit : part des effets de base du sort, formules comprises (`sorts.renfort_effets`).
# 0 = le bonus écrit seul.
COMPOSANT_CONSOMME_RENFORT_PCT: int = 75

# ── Recrutement d'aventuriers & compagnons ───────────────────────────────────────
# Un lieu recruteur (tag "recrutement" ou guilde d'aventuriers) affiche un tableau de
# recrues générées (docs `aventurier:*`, miroir du character). L'offre dépend de la
# taille de la cité : table par `sous_categorie` du lieu_parent (repli "defaut"),
# surchargeable champ à champ par `lieu.recrutement_restrictions`. Une recrue offerte
# a une durée de vie jittée (même rotation paresseuse que le tableau de quêtes).
# Une recrue exige une PART du butin : % prélevé sur le cuivre des récompenses de
# quête au turn-in (tirée dans [MIN, MAX], biaisée haut avec le niveau), réduite par
# l'affinité (1 pt de part par AFFINITE_REDUC_PART pts d'affinité au-dessus de 50).
# CARTE_REQUISE : le tableau n'est visible qu'avec la carte d'aventurier de la cité
# en sac. CAUTION_CUIVRE = porte restée inerte à 0 : l'engagement durable est gratuit,
# il se paie en confiance (cf. AFFINITE_SEUIL_ENGAGEMENT).
# ⚠️ GROUPE_TAILLE_MAX ne plafonne que les compagnons NON PERMANENTS : un compagnon
# engagé durablement sort du décompte (`recrutement.places_occupees`).
RECRUTEMENT_OFFRE_PAR_SOUS_CATEGORIE: dict[str, dict] = {
	"capitale": {"nb": 6, "niveau_max": 5},
	"ville":    {"nb": 4, "niveau_max": 2},
	"defaut":   {"nb": 2, "niveau_max": 1},
}
RECRUTEMENT_GROUPE_TAILLE_MAX: int = 2
RECRUTEMENT_BOARD_DUREE_SECONDES: int = 7200
RECRUTEMENT_BOARD_DUREE_JITTER: float = 0.5
RECRUTEMENT_PART_BUTIN_MIN: int = 10
RECRUTEMENT_PART_BUTIN_MAX: int = 30
RECRUTEMENT_NIVEAU_POINTS_PAR_NIVEAU: int = 6
RECRUTEMENT_CARTE_REQUISE: bool = True
RECRUTEMENT_CAUTION_CUIVRE: int = 0
# Contrat d'UNE MISSION (signé à la guilde) : troisième mode de lien, entre le contrat
# ordinaire (sans terme, part 10-30 %) et l'engagement durable (part nulle, hors plafond).
# Il se PAIE d'avance en cuivre — COUT + COUT_PAR_NIVEAU × niveau de la recrue — contre une
# part de butin RÉDUITE (part brute × PART_FACTEUR, plancher PART_MIN, l'affinité restant
# déductible par-dessus). Il s'achève de lui-même à la première quête rendue DANS une guilde.
# ⚠️ PART_FACTEUR est clampé [0.0, 1.0] : au-dessus de 1, un contrat court coûterait à la
# fois de l'argent ET plus de butin qu'un contrat ordinaire — l'inverse de son objet.
RECRUTEMENT_MISSION_COUT_CUIVRE: int = 300
RECRUTEMENT_MISSION_COUT_PAR_NIVEAU: int = 200
RECRUTEMENT_MISSION_PART_FACTEUR: float = 0.5
RECRUTEMENT_MISSION_PART_MIN: int = 0
# Affinité perso×compagnon (0-100, neutre 50) — même échelle que les relations de lieu.
# Mémorisée sur le character (`affinites`), elle survit au congédiement : un ancien
# compagnon apprécié (≥ SEUIL_REMISE) réapparaît au tableau de son giver ; sous
# SEUIL_DEPART, un compagnon actif quitte le groupe de lui-même.
# À SEUIL_ENGAGEMENT (palier « Dévoué »), le joueur peut l'engager DURABLEMENT : il
# renonce à sa part de butin et sort du plafond de groupe, mais le renvoyer coûte
# DELTA_CONGEDIE_PERMANENT au lieu des deltas ordinaires (la rupture d'un engagement
# blesse davantage qu'un contrat qui s'achève).
AFFINITE_INITIALE: int = 50
AFFINITE_DELTA_QUETE: int = 2
AFFINITE_DELTA_VICTOIRE: int = 1
AFFINITE_DELTA_KO: int = -5
AFFINITE_DELTA_CONGEDIE: int = -1
AFFINITE_DELTA_CONGEDIE_EN_QUETE: int = -3
AFFINITE_DELTA_CONGEDIE_PERMANENT: int = -15
AFFINITE_SEUIL_DEPART: int = 30
AFFINITE_SEUIL_REMISE: int = 60
AFFINITE_SEUIL_ENGAGEMENT: int = 90
AFFINITE_REDUC_PART: int = 10

# ── Montures de transport ────────────────────────────────────────────────────────
# Une étable (`categorie:"etable"` ou tag "montures") vend des montures — docs
# `monture:*`, miroir du character comme `aventurier:*`, mais NON JOUABLES : elles
# n'ont pas de tour en combat, ne s'y déplacent pas, et servent de porteurs. Leur
# capacité = charge_max_of (F*5) × `espece.proprietes.charge_mult` : c'est le seul
# moyen d'augmenter durablement l'emport d'une expédition. Plafond SÉPARÉ de celui
# des compagnons (une monture n'est pas une épée : les mettre en concurrence
# forcerait un arbitrage absurde entre porter et se battre).
# MORT_DEFINITIVE : à 0 PV la monture est perdue et sa cargaison tombe AU SOL, où
# elle se ramasse (ou se découpe) comme n'importe quel tas — QUELLE QUE SOIT l'issue
# du combat, contrairement au butin de victoire ; à False elle est seulement KO,
# relevée à 1 PV comme un compagnon.
MONTURE_GROUPE_MAX: int = 2
MONTURE_CHARGE_MULT_DEFAUT: float = 1.2
MONTURE_PRIX_DEFAUT: int = 2000
MONTURE_MORT_DEFINITIVE: bool = True
# Le Bagage (`montures.est_bagage`) ne meurt pas : à 0 PV il se ferme, tant d'heures RÉELLES.
BAGAGE_FERMETURE_H: float = 1.0

# ── Escortes (personnes à protéger) ──────────────────────────────────────────────
# Une quête d'escorte confie au joueur une ou plusieurs personnes à retrouver puis à
# ramener VIVANTES. En combat, une personne protégée se comporte comme une monture :
# snapshot dans `joueurs` (donc ciblable), non jouable, immobile, hors initiative.
# MORT_DEFINITIVE : à 0 PV elle MEURT et la quête échoue (sanction de réputation chez
# le donneur et toute sa maison) ; à False elle est seulement KO, relevée à 1 PV comme
# un compagnon, et la quête survit. Miroir exact de MONTURE_MORT_DEFINITIVE — c'est le
# seul réglage du système : le rendez-vous, la récompense et l'unicité sont de la DONNÉE
# (la spec `services.escorte.offre`), et la sanction réutilise QUETE_TRANSPORT_RELATION_DELTA.
ESCORTE_MORT_DEFINITIVE: bool = True

# Escortes de PROGÉNITURE — la seule source d'escorte GÉNÉRÉE. Un tenancier dont l'entrée
# `pnj` du lieu déclare une `progeniture` peut demander qu'on retrouve son enfant, et le
# comptoir de la guilde centralise ces disparitions (bloc `services.escorte.recherche`).
# PROBA : tirage à l'ENTRÉE dans la boutique — « faible » par conception, on ne perd pas un
#   enfant tous les jours ; le bloc de donnée peut la surcharger boutique par boutique.
# RELATION_MIN : un marchand ne confie pas sa famille au premier venu. Comparateur `>=`,
#   comme QUETE_TRANSPORT_RELATION_MIN — deux comparateurs divergents pour la même notion
#   de confiance seraient une source de bug bien plus coûteuse que le point d'écart. 0 =
#   garde-fou désactivé.
# GUILDE_PROBA : le comptoir, lui, recense TOUTES les disparitions de la cité — il en a
#   donc bien plus souvent une à confier qu'un tenancier isolé.
# XP : récompense par défaut, surchargée par `recompenses.xp` du bloc.
ESCORTE_PROGENITURE_PROBA: float = 0.05
ESCORTE_PROGENITURE_RELATION_MIN: int = 60
ESCORTE_GUILDE_PROBA: float = 0.25
ESCORTE_PROGENITURE_XP: int = 25

# Escortes de SECOURS (utils/secours.py) — le comptoir de la guilde confie le sauvetage de 2 à 3
# aventuriers en péril autour de la cité ou dans un donjon proche (bloc `services.escorte.secours`).
# PROBA : tirage à l'entrée du comptoir (le bloc peut la surcharger), APRÈS le registre des
#   disparitions s'il n'a rien rendu.
# XP : par NIVEAU du lieu de péril (`niveau_min` de la salle, 1 pour un lieu explorable) ; la
#   prime en cuivre en dérive par QUETE_CUIVRE_PAR_XP. `recompenses.xp` du bloc surcharge.
# DELAI_H : ils ne tiendront pas indéfiniment — passé ce délai depuis l'acceptation, la quête
#   échoue (sanction : RETARD_RELATION_DELTA). 0 = aucun délai.
# PV_DEPART : fraction des PV max avec laquelle on les retrouve (blessés : c'est le « péril »).
# FENETRE_H : un même lieu ne peut porter qu'UN secours par fenêtre (id stable sur la tranche).
# NB_MIN / NB_MAX : taille du groupe à secourir.
SECOURS_PROBA: float = 0.25
SECOURS_XP: int = 20
SECOURS_DELAI_H: int = 48
SECOURS_PV_DEPART: float = 0.5
SECOURS_FENETRE_H: int = 24
SECOURS_NB_MIN: int = 2
SECOURS_NB_MAX: int = 3
# REFUS_RELATION_DELTA : refuser de secourir (le dire, ou quitter le comptoir sans répondre après avoir
#   entendu la demande) — perdu sur la cote du comptoir, donc sur le renom de la cité. 0 = gratuit.
# RETARD_RELATION_DELTA : délai d'un secours ACCEPTÉ dépassé.
SECOURS_REFUS_RELATION_DELTA: int = 2
SECOURS_RETARD_RELATION_DELTA: int = 2

# ── Influence politique (utils/influence.py, docs/conception_interactions_influence.md) ──────────
# Six opinions cachées par personnalité et par personnage ; le joueur voit l'ÉTAPE qui s'en déduit.
# MONTANT_1/2/3 : valeur de `+` / `++` / `+++` (et de leurs négatifs) dans les impacts d'une offre.
# DECROISSANCE : la n-ième réussite de la même offre ne rapporte que DECROISSANCE ** n de ses hausses
#   (l'Intérêt, lui, ne monte qu'à la première) ; les baisses tombent entières.
# BORNE : chaque opinion reste dans [-BORNE, +BORNE].
# SEUIL_* : rapport (somme des opinions hors crainte) qui ouvre chaque étape ; RIVAL = rapport, confiance
#   ou intérêt au plus à ce seuil (une trahison suffit).
# INDICE_SEUIL : valeur absolue à partir de laquelle une opinion donne un indice visible (deux au plus).
# OFFRES_MAX : offres tirées à chaque entrée dans l'antichambre.
INFLUENCE_MONTANT_1: float = 1
INFLUENCE_MONTANT_2: float = 3
INFLUENCE_MONTANT_3: float = 6
INFLUENCE_DECROISSANCE: float = 0.5
# Plancher du rendement d'une affaire rejouée : sans lui, une personnalité aux offres peu nombreuses plafonnait
# sous l'étape suivante, quoi que fasse le joueur (Auteur, 22/12/2026).
INFLUENCE_RENDEMENT_MIN: float = 0.25
INFLUENCE_BORNE: float = 30
INFLUENCE_SEUIL_CONNU: float = 4
INFLUENCE_SEUIL_INTERLOCUTEUR: float = 12
INFLUENCE_SEUIL_ALLIE: float = 25
INFLUENCE_SEUIL_RIVAL: float = -5
INFLUENCE_INDICE_SEUIL: float = 3
INFLUENCE_OFFRES_MAX: int = 3
# Remise accordée en faveur : durée (temps RÉEL) et relation dont valent alors les prix de la cité (0-100 ;
# 50 = prix médian, 75 = meilleur prix possible).
INFLUENCE_FAVEUR_REMISE_H: float = 24
INFLUENCE_FAVEUR_REMISE_RELATION: int = 70

# ── Tavernes (tables, tableau d'information, nuit) ───────────────────────────────
# Une auberge (`categorie: "auberge"` ou tag `taverne`) offre trois choses : des TABLES
# où les joueurs se parlent, un TABLEAU d'information où l'on épingle une annonce, et la
# NUIT — PV/PM au maximum, étals de la cité réapprovisionnés, tableau de recrues renouvelé.
# ⚠️ Aucune horloge, aucun temps partagé : passer la nuit est un geste LOCAL au personnage.
# NUIT_COUT_CUIVRE : prix de la chambre — 0 rend la nuit gratuite sans toucher au code.
# NUIT_PASSES_ATELIER : passes de `tick_atelier` par magasin de la cité. C'est le bouton de
#   générosité de la nuit ; le monter renchérit d'autant le coût de l'endpoint (une passe =
#   une chance d'approvisionner, de produire et d'écouler PAR magasin).
# MESSAGE_DUREE_SECONDES : durée de vie d'un message de TABLE (86400 = un jour). ⚠️ Ne vaut
#   PAS pour une annonce du tableau, qui ne périme jamais et ne part qu'à la main.
AUBERGE_NUIT_COUT_CUIVRE: int = 50
AUBERGE_NUIT_PASSES_ATELIER: int = 2
AUBERGE_MESSAGE_DUREE_SECONDES: int = 86400
AUBERGE_TABLE_MESSAGES_MAX: int = 10
AUBERGE_TABLES_MAX: int = 8
AUBERGE_ANNONCE_LONGUEUR_MAX: int = 800

# --- Compagnons-joueurs (utils/mercenaires.py) : clauses saisies par le joueur qui s'inscrit ---
MERCENAIRE_CLAUSES_MAX: int = 5
MERCENAIRE_CLAUSE_LONGUEUR_MAX: int = 120

# --- Traversées maritimes (utils/traversee.py) ---
# PAS_MS : cadence du navire en mer, en millisecondes entre deux cases — le client attend
#   ce délai après chaque pas avant de demander le suivant (pur confort de lecture).
TRAVERSEE_PAS_MS: int = 900
# NAVIGATION_TAG / NAVIGATION_FACTEUR : un membre du groupe (principal, compagnon ou monture, sac ou
#   équipement — `expedition.porteur_avec_tag`) porte un objet de ce tag (la Pierre de soleil de
#   Reykjavik) ⇒ la chance de rencontre de CHAQUE case de traversée est multipliée par le facteur
#   (Auteur, 05/12/2026 : divisée par deux). Plancher 0, plafond 1 : un objet n'ajoute jamais de danger.
TRAVERSEE_NAVIGATION_TAG: str = "navigation"
TRAVERSEE_NAVIGATION_FACTEUR: float = 0.5
# Arène rejouable (utils/arene.py) : bourse d'un combat gagné = XP des bêtes × ce facteur (une quête en vaut 3,
# mais l'arène garde les dépouilles) ; grands jeux : cette bourse, multipliée.
ARENE_CUIVRE_PAR_XP: float = 1.0
ARENE_JEUX_FACTEUR: float = 3.0

# --- Déplacement au clic de /play (mode ⚙️ « Déplacement au clic », scripts/deplacement.js) ---
# PORTEE_MAX : nombre maximal de pas d'un trajet déclenché par un clic sur la carte ; au-delà
#   (ou case injoignable), les cases joignables sont surlignées au lieu de marcher.
#   0 = AUCUNE limite : toute case de la carte joignable par la règle de marche (défaut).
CLIC_PORTEE_MAX: int = 0

# --- Portail de Notre-Dame : tableau des seuils (utils/portails.py) ---
# FENETRE_MINUTES : durée d'une tranche — le tirage des seuils ouverts change à chaque
#   tranche de l'epoch réel (aucune horloge, aucun tick). SEUILS_OUVERTS : combien de points
#   d'arrivée la commanderesse propose à la fois (borné par le nombre de portails existants).
PORTAIL_FENETRE_MINUTES: int = 2
PORTAIL_SEUILS_OUVERTS: int = 3

# --- Calendrier de Telluris et événements des cités (utils/calendrier.py) ---
# Une année de Telluris = un mois réel (Auteur, 15/12/2026) : 12 mois de 30 jours, un jour de
#   Telluris = CALENDRIER_HEURES_PAR_JOUR heures réelles (2 ⇒ 720 h = 30 jours réels).
#   CALENDRIER_ORIGINE = instant (epoch UTC) du 1er janvier de l'an 1 ; le changer décale tout
#   le calendrier, sans migration. Aucun tick : la date se CALCULE à chaque lecture.
# EVENT_HORIZON_JOURS : jours de Telluris d'avance avec lesquels PNJ et tableaux d'auberge
#   annoncent une fête. EVENT_ROUTES_FACTEUR : facteur des combats de zone autour d'une cité
#   en fête (lieux à ≤ EVENT_ROUTES_PAS connexions). EVENT_AUBERGE_FACTEUR : prix de la nuit et
#   des services de taverne pendant les grandes fêtes de la cité.
CALENDRIER_ORIGINE: int = 1767225600   # 2026-01-01T00:00:00Z
CALENDRIER_HEURES_PAR_JOUR: float = 2.0
# CYCLE_NUIT_FRACTION : part du jour de Telluris qui est la NUIT, centrée sur minuit (1/3 ⇒ nuit
#   de 20:00 à 04:00, 40 min réelles sur un jour de 2 h) ; suit CALENDRIER_HEURES_PAR_JOUR.
CYCLE_NUIT_FRACTION: float = 1 / 3
EVENT_HORIZON_JOURS: int = 10
EVENT_ROUTES_FACTEUR: float = 0.7
EVENT_ROUTES_PAS: int = 2
EVENT_AUBERGE_FACTEUR: float = 1.5

# --- Marée d'un contenant (utils/contenants.py, Sac de Manannán) ---
# Temps RÉEL, aucune horloge (comme le portail) : marée haute toutes les PERIODE_S (vraie
#   période semi-diurne lunaire, 12 h 25 min 12 s), fenêtre de FENETRE_S centrée sur la
#   pleine mer (Auteur, 02/11 : 3 h) ; REFERENCE_EPOCH = un instant de pleine mer (phase).
MAREE_PERIODE_S: int = 44712
MAREE_FENETRE_S: int = 10800
MAREE_REFERENCE_EPOCH: int = 1793606400

# ── Journal du personnage (onglet 📖) ─────────────────────────────────────────────
# Le CARNET, pas un log. ⚠️ Écrire une entrée suit EXACTEMENT la règle du tableau
# d'information d'une auberge : papier + encre + plume exigés, papier et encre dépensés
# (cf. auberge.FOURNITURES_ANNONCE / FOURNITURES_CONSOMMEES — une seule règle d'écriture
# dans tout le jeu). Les trois réglages ci-dessous sont donc INDÉPENDANTS de ceux de la
# taverne : on peut vouloir un avis public court et un carnet intime long.
# LONGUEUR_MAX : signes d'une entrée. ENTREES_MAX : mémo borné, les plus ANCIENNES sautent.
# BESTIAIRE_LIEUX_MAX : lieux retenus par espèce — le carnet dit où l'on a commencé à la
#   croiser, il n'a pas à devenir un journal de bord.
JOURNAL_LONGUEUR_MAX: int = 800
JOURNAL_ENTREES_MAX: int = 50
JOURNAL_BESTIAIRE_LIEUX_MAX: int = 5

# ── Renseignement 🔎 (utils/renseignement.py — compétence telluris-renseignement) ──
# Défauts « jeu standard » validés par l'Auteur (13-14/11/2026).
# DELAI_MINUTES : une recherche par personnage × lieu × méthode sur cette durée.
# PORTEE_LIEUX : seuls les N lieux PORTEURS de piste les plus proches (en liens) comptent.
# FAUSSE_PCT : part des rumeurs (échec du jet) qui désignent un endroit où la cible n'est pas.
# EXACT_FACTEUR : jet ≤ seuil × facteur ⇒ lieu exact + grade (belle réussite).
# RELATION_POIDS / RELATION_MAX : (relation − RELATION_INITIALE) × poids, borné à ± max, au seuil.
# COUT_MULT : multiplicateur du coût de base par niveau obtenu (rumeur, cité/région, exact).
# BRAS_DE_FER_PV : PV perdus au bras de fer (jamais sous 1). INFORMATEUR_MULT : surcoût de
# l'informateur de taverne ; INFORMATEUR_PROBA : chance qu'il soit là à l'ENTRÉE.
# POURBOIRE_FACTEUR / POURBOIRE_DES : pourboire d'une belle chanson = coût de base × facteur + dés.
# XP_BELLE : XP de celui qui agit, sur belle réussite seulement.
RENS_DELAI_MINUTES: int = 240
RENS_PORTEE_LIEUX: int = 12
RENS_FAUSSE_PCT: int = 20
RENS_EXACT_FACTEUR: float = 0.5
RENS_RELATION_POIDS: float = 0.2
RENS_RELATION_MAX: int = 15
RENS_COUT_MULT: dict = {"rumeur": 1.0, "region": 1.5, "exact": 2.0}
RENS_BRAS_DE_FER_PV: str = "1D6"
RENS_INFORMATEUR_MULT: float = 1.5
RENS_INFORMATEUR_PROBA: float = 0.5
RENS_POURBOIRE_FACTEUR: float = 2.0
RENS_POURBOIRE_DES: str = "1D10"
RENS_XP_BELLE: int = 10
# Salle commune de guilde (Auteur, 14/11) : pourboire d'une recrue (× RENS_COUT_MULT × (1 + niveau/10)),
# bonus au seuil quand la cible est dans son pays d'origine, affinité gagnée à être écoutée.
RENS_RECRUE_POURBOIRE: int = 5
RENS_RECRUE_ORIGINE_BONUS: int = 15
RENS_RECRUE_AFFINITE: int = 1
# « Où se trouve ce donjon ? » (utils/localisation_donjons, Auteur 24/12) : rayon minimal en cases de
# route, et élargissement autour de la distance de la ville la plus proche.
RENS_DONJON_RAYON_MIN: int = 15
RENS_DONJON_TOLERANCE: float = 1.25

# ── Scriptorium (écrit personnel + production automatique de livres) ─────────────
# LONGUEUR_MAX : signes d'un manuscrit personnel (même règle papier+encre+plume que
# l'annonce/le journal, réglage INDÉPENDANT — cf. utils/scriptorium.py). PAPIER/ENCRE :
# coût matière d'un livre auto-produit (sort/recette/carte) par le tick d'atelier du
# scriptorium — leviers de RARETÉ : plus ils sont hauts, plus la production dispute la
# même réserve de papier/encre que l'écriture des joueurs et se fait rare.
SCRIPTORIUM_LIVRE_LONGUEUR_MAX: int = 800
SCRIPTORIUM_LIVRE_PAPIER: int = 3
SCRIPTORIUM_LIVRE_ENCRE: int = 2

# ── Commandes auprès d'un artisan (cf. utils/commande.py, utils/fabrication.py) ───
# Un atelier fabrique sur commande ce que ses recettes savent produire ; un grand magasin
# (categorie de LIEU_CATEGORIES_FUSION, ou tag `sur_mesure`) sait en plus assembler une
# VARIANTE inédite à partir de matières fournies ou achetées sur place.
#
# DELAI : secondes entre la commande payée et le retrait. 0 = fabrication immédiate (utile
# pour tester sans attendre). PEREMPTION : au-delà, la commande non retirée est perdue —
# l'artisan a écoulé la pièce. Contrôlé PARESSEUSEMENT (le statut est dérivé de l'horloge,
# aucun tick de fond), comme tout ce qui expire dans le jeu.
COMMANDE_DELAI_SECONDES: int = 600
COMMANDE_PEREMPTION_SECONDES: int = 259200   # trois jours
# Matières distinctes qu'une variante peut combiner. Borne la combinatoire : chaque
# combinaison inédite crée un doc item ET un doc recette permanents.
COMMANDE_MATIERES_MAX: int = 3
# Exemplaires d'UNE MÊME matière dans une pièce. L'apport additif d'une matière est multiplié
# par sa quantité (`fabrication.appliquer_modificateurs`) : sans borne, « acier ×20 » donnait
# +40 dégâts. Le client envoie toujours 1 ; ce plafond ferme la requête forgée.
COMMANDE_QUANTITE_MAX: int = 1
# Bonus d'une matière HORS de la famille de la pièce (`fabrication.borner_hors_famille`) :
# des dégâts sur une armure, des points d'armure sur une arme. Ignoré si l'objet de base ne
# porte pas déjà ce bonus ; sinon la valeur finale ne dépasse pas base × ce plafond (une
# Dague de parade à 2 PA plafonne à 10). La matière RENFORCE un rôle, elle n'en crée pas.
FABRICATION_PLAFOND_HORS_FAMILLE: float = 5.0
# ⚠️ Plus de marge propre au sur-mesure (`COMMANDE_MARGE`, retirée le 08/11) : la `valeur`
# d'une variante est le devis de sa fabrication, du plus favorable au moins favorable
# (`fabrication.valeur_variante`) — façon et complexité ci-dessous en sont la marge.
# Plafond du PRODUIT des facteurs `valeur` des matières d'une variante (appliqué au seul HAUT
# du base, la matière étant déjà comptée à son coût). Sans lui, trois matières précieuses se
# composaient à ×8 ; 3.0 = l'ordre de grandeur de PRIX_MAX_FACTEUR.
COMMANDE_FACTEUR_VALEUR_MAX: float = 3.0
# Part du prix du base facturée en façon, même quand le client fournit tout : l'artisan vend
# son temps. Le supplément de complexité en est un multiple, par matière au-delà de la première.
COMMANDE_FACON_PART: float = 0.25
COMMANDE_COMPLEXITE_PART: float = 0.15

# ── Accès (barrières PNJ gardiennes) ──────────────────────────────────────────────
# Un lieu peut porter un bloc `acces` (gardien, conditions, cycle) qui en interdit
# l'entrée tant que les conditions ne sont pas remplies — cf. utils/acces.py.
# False = déverrouillage d'urgence (toutes les barrières tombent), utile si un joueur
# s'enferme dehors ou pour isoler un bug de rendu d'un bug de condition.
ACCES_GARDIEN_ACTIF: bool = True

# ── Indicateurs « ! » / « ? » (offres et remises) ─────────────────────────────────
# Marques posées sur les boutons de sous-lieux, le bouton 🗣 et les choix de dialogue :
# « ! » = une offre neuve attend le joueur, « ? » = une quête en cours attend une remise
# ou une rencontre ici. False = tout disparaît (ni marque de lieu, ni badge PNJ, ni marque
# de choix). Le badge du 🗣 est le seul calcul non gratuit et il tombe sur le chemin le plus
# chaud du jeu (/play) : il doit pouvoir se couper sans toucher au code.
INDICATEURS_ACTIFS: bool = True

# ── Récolte & découpe du bois ────────────────────────────────────────────────────
# Échelle des tailles de bois, du plus petit au plus grand. Couper un item « a_couper »
# produit des pièces du tier immédiatement plus petit (même `essence`), poids conservé.
# `branche` n'a pas le tag a_couper → terminal. La coupe nécessite un item portant le tag
# OUTIL_COUPE_BOIS_TAG dans le sac/équipement. COUPE_MAX_PIECES borne le nombre de pièces
# générées par coupe (anti-explosion : le reliquat est aggloméré dans la dernière pièce).
BOIS_A_COUPER: list = ["branche", "petit_rondin", "rondin", "gros_rondin", "tronc", "arbre"]
OUTIL_COUPE_BOIS_TAG: str = "outil_coupe_bois"
COUPE_MAX_PIECES: int = 40

# ── Découpe des grosses carcasses en portions localisées ─────────────────────────
# Une carcasse trop lourde pour être emportée (`charge_max = F×5`, soit 250–500 kg en
# pratique) peut être débitée SUR PLACE en portions anatomiques — tête, corps, pattes,
# queue, ailes — que l'on choisit d'emporter ou d'abandonner. Même geste que la coupe du
# bois (`POST /api/couper`, bouton 🪓), même mise en commun de l'outil dans le groupe
# (`expedition.porteur_avec_tag`), mais un AUTRE outil : il faut une lame, pas une hache
# de bûcheron — d'où un tag distinct.
#
# Toute carcasse se découpe, sans condition de poids (Auteur 12/12) : `utils/carcasse`.
# `CARCASSE_DECOUPE_POIDS_MIN` n'est plus une condition : c'est la taille CIBLE d'un morceau
# (une portion se coupe en assez de morceaux pour que chacun pèse moins, et au moins deux).
CARCASSE_TRANCHANT_TAG: str = "tranchant"
CARCASSE_DECOUPE_POIDS_MIN: float = 100.0

# ── Dépeçage des carcasses (boucherie) ──────────────────────────────────────────
# Une carcasse vendue à une boucherie est décomposée en matières premières selon les
# `tags` de son espèce. Table tunable tag → matières produites (un sous-cat répété
# = quantité ; on prend le MAX par sous-cat entre sources, pas la somme, pour ne pas
# gonfler). `_charnu_base` s'applique à toute créature charnue (ni esprit/incorporel,
# ni construct/elementaire, ni mort-vivant). Les morts-vivants n'utilisent que leurs
# propres entrées (os). Garde : `plumes` retiré si l'espèce est `draconique`.
# Les quantités finales sont mises à l'échelle du POIDS de la carcasse (cf.
# DEPECAGE_POIDS_REF) — il n'y a plus de bucket petite_taille/geant.
# Une entrée peut être une sous-catégorie (cas courant) OU une clé item-ref `item:*`
# pour cibler un item précis (ex. `item:Sang_demon_seche` sur `demon`, `item:Poison_de_base`
# sur `venin` — sa seule source avec la recette `alchimie_poison_de_base`) : elle circule
# telle quelle jusqu'au rayon (matiere_item_id la laisse intacte), sans passer par la
# résolution sous_cat→item.
#
# ⚠️ `boyaux` est sur `_charnu_base` (et redit sur `animal`) et PAS seulement sur
# `geant`/`grande_taille` : ces deux tags-là ne portent que 3 espèces sur 139, si bien
# qu'aucune boucherie n'en mettait en rayon — or la BOYAUDERIE n'a AUCUNE feuille
# d'appro (tous ses intrants sortent de recettes de boucherie, cf.
# `marche.appro_leaves_categorie`), donc `approvisionner` ne lui livre rien et 4 de ses
# 6 recettes sur 6 attendaient des boyaux qui n'existaient nulle part. La redite sur
# `animal` est sans effet arithmétique (on prend le MAX par sous-cat, pas la somme) :
# elle documente la matière là où on la cherche, et survivrait à un retrait de la base.
DEPECAGE_TAGS: dict[str, list] = {
	"_charnu_base": [
	  "viande",
	  "viande",
	  "coeur",
	  "os",
	  "sang",
	  "graisse",
	  "tendons",
	  "boyaux",
	  "foie",
	  "crane"
	],
	"animal": [
	  "cuir_brut",
	  "crocs",
	  "coeur",
	  "poils",
	  "tendons",
	  "boyaux",
	  "foie",
	  "crane"
	],
	"monstre": [
	  "cuir_brut",
	  "crocs",
	  "coeur",
	  "boyaux",
	  "foie",
	  "crane"
	],
	"humanoide": [
	  "cuir_brut",
	  "coeur",
	  "foie",
	  "crane"
	],
	"monture": [
	  "cuir_brut",
	  "coeur",
	  "crins",
	  "tendons",
	  "boyaux",
	  "foie",
	  "crane"
	],
	"bete_de_somme": [
	  "cuir_brut",
	  "coeur",
	  "crins",
	  "tendons",
	  "boyaux",
	  "foie",
	  "crane"
	],
	"draconique": [
	  "cuir_brut",
	  "crocs",
	  "griffes",
	  "tendons",
	  "coeur",
	  "boyaux",
	  "foie",
	  "crane"
	],
	"reptile": [
	  "cuir_brut",
	  "crocs"
	],
	"demon": [
	  "cuir_brut",
	  "crocs",
	  "griffes",
	  "coeur",
	  "item:Sang_demon_seche",
	  "foie",
	  "crane"
	],
	"infernal": [
	  "griffes",
	  "coeur"
	],
	"celeste": [
	  "griffes",
	  "coeur"
	],
	"ange": [
	  "plumes",
	  "coeur",
	  "tendons",
	  "foie",
	  "crane"
	],
	"vol": [
	  "plumes",
	  "griffes"
	],
	"venin": [
	  "crocs",
	  "item:Poison_de_base"
	],
	"foret": [
	  "poils",
	  "tendons"
	],
	"froid": [
	  "poils",
	  "tendons"
	],
	"geant": [
	  "tendons",
	  "boyaux",
	  "foie",
	  "crane"
	],
	"grande_taille": [
	  "boyaux",
	  "tendons",
	  "crane"
	],
	"boss": [
	  "coeur",
	  "yeux",
	  "crane"
	],
	"legendaire": [
	  "coeur",
	  "foie",
	  "yeux"
	],
	"magique": [
	  "yeux"
	],
	"petrification": [
	  "yeux"
	],
	"undead": [
	  "os",
	  "os",
	  "crane"
	],
	"non_mort": [
	  "os",
	  "os",
	  "crane"
	]
  }

# Échelle du dépeçage : quantité de chaque matière = max(1, round(base × poids / DEPECAGE_POIDS_REF)).
# Le poids de la carcasse pilote seul la production (conservation de la masse). À ce poids de
# référence on retrouve les quantités de base des recettes ; plus lourd → proportionnellement plus.
DEPECAGE_POIDS_REF: float = 5.0

# Probabilité, à chaque vente à un atelier, de déclencher une passe de production (batch) ;
# sinon la matière vendue est seulement stockée. Réglable à chaud via /admin.
ATELIER_TRANSFO_PROBA: float = 0.10

# ── Prix offre/demande (stock cible) ──────────────────────────────────────────────
# Le prix d'un bien est modulé par l'écart entre le stock du marchand et un stock cible :
# stock élevé → moins cher (le marchand brade) ; stock bas → plus cher. Le facteur est borné
# ±PRIX_AMPLITUDE_STOCK et le prix final reste dans [pmin, pmax]. Le stock cible est défini
# PAR LIEU (champ `stock_cible` : {item|sous_categorie|categorie → cible}), STOCK_CIBLE_DEFAUT
# servant de repli ultime.
#
# ⚠️ 25 et non 100 (la valeur d'origine) : la cible ne règle PAS le niveau des prix — sur un
# panier fixe des 512 lignes de rayon du dump, passer de 100 à 25 ne bouge le prix total que
# de −3 %. Elle règle le NIVEAU DE STOCK, et deux mécaniques entières en dépendaient :
#   · à 100, 46 % des lignes se vendaient au PLAFOND (+PRIX_AMPLITUDE_STOCK) — la boutique se
#     comportait comme en pénurie permanente, alors que son stock médian est de 4 ; à 25, plus
#     aucune ;
#   · l'écoulement PNJ et le chaînage des ateliers n'opèrent QUE sur le surplus au-dessus de la
#     cible : à 100 seules 64 des 512 lignes y étaient éligibles (×5 à 25), et un atelier devait
#     empiler 100 exemplaires d'un intermédiaire avant sa première pièce chaînée.
# Descendre plus bas (12, 8, 5) ne gagne presque plus rien et vide les vitrines.
# Réglable à chaud depuis /admin, comme toutes les variables de monde.
STOCK_CIBLE_DEFAUT: int = 25
PRIX_AMPLITUDE_STOCK: float = 0.30
# Écoulement PNJ des produits finis : à chaque vente/visite, proba de vendre aux PNJ une
# fraction de l'excédent (au-dessus de la cible) de chaque produit en rayon.
VENTE_PNJ_PROBA: float = 0.10
VENTE_PNJ_FRACTION: float = 0.05
# Part de ce que les PNJ consomment qui NE DISPARAÎT PAS du monde : elle est versée au pool
# de flux de la CITÉ (`lieu.flux_marchand`), où les ateliers dont une recette réclame cette
# matière viennent puiser à leur propre tick. Ce que le boulanger vend aux habitants nourrit
# l'aubergiste. 0 = comportement d'avant (tout s'évapore), 1 = circuit fermé.
VENTE_PNJ_REDISTRIB: float = 0.5
# Déversement DÉTERMINISTE du surplus au pool de la cité : ce qui dépasse le stock cible d'un
# rayon, et que le lieu ne consomme pas lui-même, part à la ville à chaque tick — sans tirage
# ni arrondi. C'est ce qui fait circuler les sous-produits du dépeçage (os, cuir, tendons) du
# boucher vers le tabletier. 0 = comportement d'avant (seuls les achats PNJ alimentent le pool).
FLUX_SURPLUS_PART: float = 1.0
# Part d'une ligne du pool qu'UN atelier emporte à son tick. À 1 le premier arrivé rafle tout
# et ses sœurs trouvent zéro ; en dessous, le lot se partage sur plusieurs passages. Plancher
# d'une unité : une ligne de 1 reste prenable.
FLUX_PART_MAX: float = 0.5
# Plafond d'un INTERMÉDIAIRE que l'atelier consomme lui-même : au-delà, la recette qui le produit
# ne cuit plus. Ce rayon-là ne part jamais au flux (on ne déverse pas ce qu'on consomme) : sans
# plafond, une recette amont seule applicable empilait sans fin (858 boucles de fer à Chartres
# pour une cible de 25, le fer brûlé avec). ≥ `STOCK_CIBLE_DEFAUT`, sinon le chaînage, qui ne
# puise que le surplus au-dessus de la cible, n'aurait jamais rien à prendre.
STOCK_INTERMEDIAIRE_MAX: int = 50
# Majoration du REVENDEUR : une étable met en rayon le harnachement de monture puisé au flux de
# la cité (`marche.puiser_revente`) et le vend à ce facteur × la fourchette de l'artisan qui
# le fabrique. ≥ 1 : acheter à la source reste toujours le meilleur prix (anti-arbitrage).
REVENTE_MAJORATION: float = 1.15
# Récits historiques (items tagués `ouvrage_historique`, `utils/recits.py`) : nombre maximal
# de TITRES DISTINCTS en rayon, un exemplaire de chacun, par catégorie de lieu (Auteur,
# 22/11/2026). Tenu à la FABRICATION et à la vente d'un atelier de propriété aux boutiques ;
# un récit vendu par le joueur est toujours accepté. Catégorie absente = sans plafond.
# `RECITS_PLAFOND_CAPITALE` remplace la valeur quand la cité du lieu est une capitale
# (`sous_categorie: "capitale"`).
RECITS_PLAFOND: dict[str, int] = {
	"scriptorium": 1,
	"grand_scriptorium": 1,
	"bibliotheque": 5,
	"grande_bibliotheque": 10,
}
RECITS_PLAFOND_CAPITALE: dict[str, int] = {
	"scriptorium": 3,
	"grand_scriptorium": 3,
}


def current_world_variables() -> dict:
	"""Snapshot des variables de monde effectives (telles qu'appliquées en mémoire)."""
	return {
		"FACTEUR_DEGATS_ARMURE": FACTEUR_DEGATS_ARMURE,
		"MONSTRE_DES_CC_NATURELS": MONSTRE_DES_CC_NATURELS,
		"MONSTRE_EQUIPEMENT_PROBA": MONSTRE_EQUIPEMENT_PROBA,
		"MONSTRE_EQUIPEMENT_PROBA_NIVEAU": dict(MONSTRE_EQUIPEMENT_PROBA_NIVEAU),
		"MONSTRE_DEBUFF_PROBA_NIVEAU": dict(MONSTRE_DEBUFF_PROBA_NIVEAU),
		"MONSTRE_ARMURE_PROFIL_NIVEAU": dict(MONSTRE_ARMURE_PROFIL_NIVEAU),
		"MONSTRE_COMPETENCE_PROBA_NIVEAU": dict(MONSTRE_COMPETENCE_PROBA_NIVEAU),
		"ANTI_SOIN_PCT_MAX": ANTI_SOIN_PCT_MAX,
		"MONSTRE_EQUIPEMENT_RARETE_NIVEAU": dict(MONSTRE_EQUIPEMENT_RARETE_NIVEAU),
		"MONSTRE_EQUIPEMENT_RARETE_DECOTE": MONSTRE_EQUIPEMENT_RARETE_DECOTE,
		"MONSTRE_EQUIPEMENT_HORS_ROLE": MONSTRE_EQUIPEMENT_HORS_ROLE,
		"MONSTRE_EQUIPEMENT_METAL_DECOTE": MONSTRE_EQUIPEMENT_METAL_DECOTE,
		"MONSTRE_VARIANTE_PROBA": MONSTRE_VARIANTE_PROBA,
		"MONSTRE_VARIANTE_PALIER_NIVEAU": dict(MONSTRE_VARIANTE_PALIER_NIVEAU),
		"MONSTRE_VARIANTE_MATIERES": dict(MONSTRE_VARIANTE_MATIERES),
		"MONSTRE_VARIANTE_POIDS_THEME": MONSTRE_VARIANTE_POIDS_THEME,
		"MONSTRE_VARIANTE_POIDS_REGION": MONSTRE_VARIANTE_POIDS_REGION,
		"RENCONTRE_BUDGET": RENCONTRE_BUDGET,
		"RENCONTRE_BUDGET_COMPAGNON": RENCONTRE_BUDGET_COMPAGNON,
		"RENCONTRE_PLAFOND": RENCONTRE_PLAFOND,
		"RENCONTRE_SECOND_GROUPE_PROBA": RENCONTRE_SECOND_GROUPE_PROBA,
		"RENCONTRE_PLAFOND_NUEE": RENCONTRE_PLAFOND_NUEE,
		"RENCONTRE_CHEF_SUITE_PART": RENCONTRE_CHEF_SUITE_PART,
		"RENCONTRE_BRUIT_REFERENCE": RENCONTRE_BRUIT_REFERENCE,
		"RENCONTRE_BRUIT_COMPAGNON": RENCONTRE_BRUIT_COMPAGNON,
		"RENCONTRE_BRUIT_MONTURE": RENCONTRE_BRUIT_MONTURE,
		"RENCONTRE_BRUIT_PROTEGE": RENCONTRE_BRUIT_PROTEGE,
		"RENCONTRE_BRUIT_CHARGE": RENCONTRE_BRUIT_CHARGE,
		"RENCONTRE_BRUIT_SILENCIEUX": RENCONTRE_BRUIT_SILENCIEUX,
		"RENCONTRE_BRUIT_FREQ_MIN": RENCONTRE_BRUIT_FREQ_MIN,
		"RENCONTRE_BRUIT_FREQ_MAX": RENCONTRE_BRUIT_FREQ_MAX,
		"RENCONTRE_BRUIT_SECOND_MAX": RENCONTRE_BRUIT_SECOND_MAX,
		"LOCALISATION_TOUCHES": dict(LOCALISATION_TOUCHES),
		"JET_PORTEE_F_DIV": JET_PORTEE_F_DIV,
		"DEUX_ARMES_MALUS_SECOND": DEUX_ARMES_MALUS_SECOND,
		"DETECTION_DISTANCE_FACTEUR": DETECTION_DISTANCE_FACTEUR,
		"DETECTION_MEFIANCE_RETOUR": DETECTION_MEFIANCE_RETOUR,
		"ATTAQUE_OPPORTUNITE": ATTAQUE_OPPORTUNITE,
		"HERISSON_TOURS": HERISSON_TOURS,
		"MAILLON_FAIBLE_INT": MAILLON_FAIBLE_INT,
		"ELITE_AFFIXE_NIVEAU_MIN": ELITE_AFFIXE_NIVEAU_MIN,
		"ELITE_AFFIXE_PROBA": ELITE_AFFIXE_PROBA,
		"ELITE_AFFIXE_PROBA_NIVEAU": dict(ELITE_AFFIXE_PROBA_NIVEAU),
		"ELITE_AFFIXE_MAX": ELITE_AFFIXE_MAX,
		"ELITE_VIGILANT_DETECTION": ELITE_VIGILANT_DETECTION,
		"ELITE_VENGEUR_PCT": ELITE_VENGEUR_PCT,
		"ELITE_REGENERANT_PCT": ELITE_REGENERANT_PCT,
		"ELITE_ENRAGE_SEUIL": ELITE_ENRAGE_SEUIL,
		"ELITE_ENRAGE_BUFF": ELITE_ENRAGE_BUFF,
		"BOSS_PHASES_SEUILS": BOSS_PHASES_SEUILS,
		"XP_DECOUVERTE_LIEU": XP_DECOUVERTE_LIEU,
		"XP_NIVEAU_BASE": XP_NIVEAU_BASE,
		"XP_NIVEAU_INCREMENT": XP_NIVEAU_INCREMENT,
		"TOWN_PROFIL_NIVEAU_MAX": TOWN_PROFIL_NIVEAU_MAX,
		"XP_COEFF": dict(XP_COEFF),
		"XP_VOC_COEFF": XP_VOC_COEFF,
		"VOC_NIVEAU_MAX": VOC_NIVEAU_MAX,
		"VOC_TALENTS_MIN": VOC_TALENTS_MIN,
		"VOC_CHANGEMENT_BASE": VOC_CHANGEMENT_BASE,
		"VOC_CHANGEMENT_FACTEUR": VOC_CHANGEMENT_FACTEUR,
		"VOC_RETOUR_COUT": VOC_RETOUR_COUT,
		"SUB_CAP_REDUCTION": dict(_SUB_CAP_REDUCTION),
		"PRIX_DERIVE_BASE": PRIX_DERIVE_BASE,
		"MULT_RARETE": dict(MULT_RARETE),
		"CATEGORIES_INTERMEDIAIRES": sorted(CATEGORIES_INTERMEDIAIRES),
		"CATEGORIES_NON_PERSONNALISABLES": sorted(CATEGORIES_NON_PERSONNALISABLES),
		"SOUS_CATEGORIES_NON_PERSONNALISABLES": sorted(SOUS_CATEGORIES_NON_PERSONNALISABLES),
		"APPRO_DEBIT": dict(APPRO_DEBIT),
		"APPRO_DEBIT_DEFAUT": APPRO_DEBIT_DEFAUT,
		"APPRO_EXTRA": {k: list(v) for k, v in APPRO_EXTRA.items()},
		"CHA_MARCHAND": CHA_MARCHAND,
		"CHA_MARCHAND_PAR_CATEGORIE": dict(CHA_MARCHAND_PAR_CATEGORIE),
		"LIEU_CATEGORIES_FUSION": {k: list(v) for k, v in LIEU_CATEGORIES_FUSION.items()},
		"PRIX_MAX_FACTEUR": PRIX_MAX_FACTEUR,
		"MARGE_TRANSFO": MARGE_TRANSFO,
		"RACHAT_FACTEUR": RACHAT_FACTEUR,
		"CATEGORIES_NEGOCE": list(CATEGORIES_NEGOCE),
		"NEGOCE_COMMISSION_MIN": NEGOCE_COMMISSION_MIN,
		"NEGOCE_COMMISSION_MAX": NEGOCE_COMMISSION_MAX,
		"NEGOCE_SEUIL_REVENTE_CUIVRE": NEGOCE_SEUIL_REVENTE_CUIVRE,
		"NEGOCE_BONUS_CONVERSION": NEGOCE_BONUS_CONVERSION,
		"DEPECAGE_TAGS": {k: list(v) for k, v in DEPECAGE_TAGS.items()},
		"DEPECAGE_POIDS_REF": DEPECAGE_POIDS_REF,
		"ATELIER_TRANSFO_PROBA": ATELIER_TRANSFO_PROBA,
		"STOCK_CIBLE_DEFAUT": STOCK_CIBLE_DEFAUT,
		"PRIX_AMPLITUDE_STOCK": PRIX_AMPLITUDE_STOCK,
		"VENTE_PNJ_PROBA": VENTE_PNJ_PROBA,
		"VENTE_PNJ_FRACTION": VENTE_PNJ_FRACTION,
		"VENTE_PNJ_REDISTRIB": VENTE_PNJ_REDISTRIB,
		"FLUX_SURPLUS_PART": FLUX_SURPLUS_PART,
		"FLUX_PART_MAX": FLUX_PART_MAX,
		"STOCK_INTERMEDIAIRE_MAX": STOCK_INTERMEDIAIRE_MAX,
		"REVENTE_MAJORATION": REVENTE_MAJORATION,
		"RECITS_PLAFOND": dict(RECITS_PLAFOND),
		"RECITS_PLAFOND_CAPITALE": dict(RECITS_PLAFOND_CAPITALE),
		"CRIT_REUSSITE_MAX": CRIT_REUSSITE_MAX,
		"CRIT_ECHEC_MIN": CRIT_ECHEC_MIN,
		"CRIT_CHANCE_DIVISEUR": CRIT_CHANCE_DIVISEUR,
		"COMBAT_SLOTS_MAX": COMBAT_SLOTS_MAX,
		"COMBAT_ANIMATIONS_DEFAUT": dict(COMBAT_ANIMATIONS_DEFAUT),
		"RELATION_INITIALE": RELATION_INITIALE,
		"RELATION_SEUIL_COEFF": RELATION_SEUIL_COEFF,
		"MARCHANDAGE_BLOCAGE_SECONDES": MARCHANDAGE_BLOCAGE_SECONDES,
		"MARCHANDAGE_COMPAGNON_AFFINITE_MIN": MARCHANDAGE_COMPAGNON_AFFINITE_MIN,
		"RELATION_FIDELITE_TRANSACTIONS": RELATION_FIDELITE_TRANSACTIONS,
		"RELATION_FIDELITE_SEUIL": RELATION_FIDELITE_SEUIL,
		"PNJ_REPUTATION_SEUIL": PNJ_REPUTATION_SEUIL,
		"QUETE_BOARD_TAILLE": QUETE_BOARD_TAILLE,
		"QUETE_QTE_MIN": QUETE_QTE_MIN,
		"QUETE_QTE_MAX": QUETE_QTE_MAX,
		"QUETE_XP_FACTEUR": QUETE_XP_FACTEUR,
		"QUETE_CUIVRE_PAR_XP": QUETE_CUIVRE_PAR_XP,
		"QUETE_COLLECT_POIDS_MAX": QUETE_COLLECT_POIDS_MAX,
		"QUETE_PAYS_RAYON": QUETE_PAYS_RAYON,
		"QUETE_BOARD_DUREE_SECONDES": QUETE_BOARD_DUREE_SECONDES,
		"QUETE_BOARD_DUREE_JITTER": QUETE_BOARD_DUREE_JITTER,
		"QUETE_TRANSPORT_PROBA": QUETE_TRANSPORT_PROBA,
		"QUETE_TRANSPORT_DUREE_SECONDES": QUETE_TRANSPORT_DUREE_SECONDES,
		"QUETE_TRANSPORT_POIDS_MAX": QUETE_TRANSPORT_POIDS_MAX,
		"QUETE_TRANSPORT_NB_MAX": QUETE_TRANSPORT_NB_MAX,
		"QUETE_TRANSPORT_XP": QUETE_TRANSPORT_XP,
		"QUETE_TRANSPORT_RELATION_DELTA": QUETE_TRANSPORT_RELATION_DELTA,
		"QUETE_REUSSITE_RELATION_DELTA": QUETE_REUSSITE_RELATION_DELTA,
		"QUETE_TRANSPORT_RELATION_MIN": QUETE_TRANSPORT_RELATION_MIN,
		"QUETE_TRANSPORT_STOCK_PROBA": QUETE_TRANSPORT_STOCK_PROBA,
		"QUETE_CHASSE_XP_FACTEUR": QUETE_CHASSE_XP_FACTEUR,
		"QUETE_CHASSE_PROBA_RANG": QUETE_CHASSE_PROBA_RANG,
		"RANG_GUILDE_MAX_DEFAUT": RANG_GUILDE_MAX_DEFAUT,
		"QUETE_RANG_POTENTIEL_MIN": dict(QUETE_RANG_POTENTIEL_MIN),
		"QUETE_RANG_NIVEAU_ENTREE": dict(QUETE_RANG_NIVEAU_ENTREE),
		"QUETE_RANG_PART_NIVEAU": QUETE_RANG_PART_NIVEAU,
		"XP_MONSTRE_PART_NIVEAU": XP_MONSTRE_PART_NIVEAU,
		"CARCASSE_PRIX_REF_XP": CARCASSE_PRIX_REF_XP,
		"CARCASSE_PRIX_REF_CUIVRE": CARCASSE_PRIX_REF_CUIVRE,
		"CARCASSE_PRIX_EXPOSANT": CARCASSE_PRIX_EXPOSANT,
		"FOCUS_EVENEMENT_MULT": FOCUS_EVENEMENT_MULT,
		"FOCUS_CIBLE_MULT": FOCUS_CIBLE_MULT,
		"FOCUS_ACTIVITE_EVENEMENT_MULT": FOCUS_ACTIVITE_EVENEMENT_MULT,
		"FOCUS_ACTIVITE_CIBLE_MULT": FOCUS_ACTIVITE_CIBLE_MULT,
		"SORT_COUT_COEFF": SORT_COUT_COEFF,
		"CONCENTRATION_VOL_DIV": CONCENTRATION_VOL_DIV,
		"SORT_VOCATIONS_DEPART": list(SORT_VOCATIONS_DEPART),
		"MAGIE_POLYVALENTE_VOCATIONS": list(MAGIE_POLYVALENTE_VOCATIONS),
		"MAGIE_ECOLE_COUT_COEFF": MAGIE_ECOLE_COUT_COEFF,
		"COMPETENCE_COUT_COEFF": COMPETENCE_COUT_COEFF,
		"CHARGE_MAGIE_FRANCHISE": CHARGE_MAGIE_FRANCHISE,
		"CHARGE_MAGIE_PEN_MAX": CHARGE_MAGIE_PEN_MAX,
		"CHARGE_MAGIE_PENTE_SURCHARGE": CHARGE_MAGIE_PENTE_SURCHARGE,
		"CHARGE_MAGIE_PEN_PLAFOND": CHARGE_MAGIE_PEN_PLAFOND,
		"SENSIBILITE_CHARGE_DEFAUT": SENSIBILITE_CHARGE_DEFAUT,
		"CHARGE_MAGIQUE_COEF_MAX": CHARGE_MAGIQUE_COEF_MAX,
		"CHARGE_MAGIE_PALIERS": dict(CHARGE_MAGIE_PALIERS),
		"CANALISATION_REDUCTION_MAX": CANALISATION_REDUCTION_MAX,
		"COMPOSANT_CONSOMME_RENFORT_PCT": COMPOSANT_CONSOMME_RENFORT_PCT,
		"RECRUTEMENT_OFFRE_PAR_SOUS_CATEGORIE": {k: dict(v) for k, v in RECRUTEMENT_OFFRE_PAR_SOUS_CATEGORIE.items()},
		"RECRUTEMENT_GROUPE_TAILLE_MAX": RECRUTEMENT_GROUPE_TAILLE_MAX,
		"RECRUTEMENT_BOARD_DUREE_SECONDES": RECRUTEMENT_BOARD_DUREE_SECONDES,
		"RECRUTEMENT_BOARD_DUREE_JITTER": RECRUTEMENT_BOARD_DUREE_JITTER,
		"RECRUTEMENT_PART_BUTIN_MIN": RECRUTEMENT_PART_BUTIN_MIN,
		"RECRUTEMENT_PART_BUTIN_MAX": RECRUTEMENT_PART_BUTIN_MAX,
		"RECRUTEMENT_NIVEAU_POINTS_PAR_NIVEAU": RECRUTEMENT_NIVEAU_POINTS_PAR_NIVEAU,
		"RECRUTEMENT_CARTE_REQUISE": RECRUTEMENT_CARTE_REQUISE,
		"RECRUTEMENT_CAUTION_CUIVRE": RECRUTEMENT_CAUTION_CUIVRE,
		"RECRUTEMENT_MISSION_COUT_CUIVRE": RECRUTEMENT_MISSION_COUT_CUIVRE,
		"RECRUTEMENT_MISSION_COUT_PAR_NIVEAU": RECRUTEMENT_MISSION_COUT_PAR_NIVEAU,
		"RECRUTEMENT_MISSION_PART_FACTEUR": RECRUTEMENT_MISSION_PART_FACTEUR,
		"RECRUTEMENT_MISSION_PART_MIN": RECRUTEMENT_MISSION_PART_MIN,
		"AFFINITE_INITIALE": AFFINITE_INITIALE,
		"AFFINITE_DELTA_QUETE": AFFINITE_DELTA_QUETE,
		"AFFINITE_DELTA_VICTOIRE": AFFINITE_DELTA_VICTOIRE,
		"AFFINITE_DELTA_KO": AFFINITE_DELTA_KO,
		"AFFINITE_DELTA_CONGEDIE": AFFINITE_DELTA_CONGEDIE,
		"AFFINITE_DELTA_CONGEDIE_EN_QUETE": AFFINITE_DELTA_CONGEDIE_EN_QUETE,
		"AFFINITE_DELTA_CONGEDIE_PERMANENT": AFFINITE_DELTA_CONGEDIE_PERMANENT,
		"AFFINITE_SEUIL_DEPART": AFFINITE_SEUIL_DEPART,
		"AFFINITE_SEUIL_REMISE": AFFINITE_SEUIL_REMISE,
		"AFFINITE_SEUIL_ENGAGEMENT": AFFINITE_SEUIL_ENGAGEMENT,
		"AFFINITE_REDUC_PART": AFFINITE_REDUC_PART,
		"MONTURE_GROUPE_MAX": MONTURE_GROUPE_MAX,
		"MONTURE_CHARGE_MULT_DEFAUT": MONTURE_CHARGE_MULT_DEFAUT,
		"MONTURE_PRIX_DEFAUT": MONTURE_PRIX_DEFAUT,
		"MONTURE_MORT_DEFINITIVE": MONTURE_MORT_DEFINITIVE,
		"BAGAGE_FERMETURE_H": BAGAGE_FERMETURE_H,
		"ESCORTE_MORT_DEFINITIVE": ESCORTE_MORT_DEFINITIVE,
		"ESCORTE_PROGENITURE_PROBA": ESCORTE_PROGENITURE_PROBA,
		"ESCORTE_PROGENITURE_RELATION_MIN": ESCORTE_PROGENITURE_RELATION_MIN,
		"ESCORTE_GUILDE_PROBA": ESCORTE_GUILDE_PROBA,
		"ESCORTE_PROGENITURE_XP": ESCORTE_PROGENITURE_XP,
		"SECOURS_PROBA": SECOURS_PROBA,
		"SECOURS_XP": SECOURS_XP,
		"SECOURS_DELAI_H": SECOURS_DELAI_H,
		"SECOURS_PV_DEPART": SECOURS_PV_DEPART,
		"SECOURS_FENETRE_H": SECOURS_FENETRE_H,
		"SECOURS_NB_MIN": SECOURS_NB_MIN,
		"SECOURS_NB_MAX": SECOURS_NB_MAX,
		"RENOM_SEUIL_CONNU": RENOM_SEUIL_CONNU,
		"RENOM_SEUIL_ESTIME": RENOM_SEUIL_ESTIME,
		"RENOM_SEUIL_PROTEGE": RENOM_SEUIL_PROTEGE,
		"RENOM_SEUIL_FIGURE": RENOM_SEUIL_FIGURE,
		"RENOM_PRIME_PCT": RENOM_PRIME_PCT,
		"RENOM_CONFIANCE": RENOM_CONFIANCE,
		"RENOM_COURSE_PROBA_PCT": RENOM_COURSE_PROBA_PCT,
		"RENOM_CARGAISON_PCT": RENOM_CARGAISON_PCT,
		"RENOM_PRIX_COTE": RENOM_PRIX_COTE,
		"RENOM_REMISE_PCT": RENOM_REMISE_PCT,
		"RENOM_RENSEIGNEMENT_COTE": RENOM_RENSEIGNEMENT_COTE,
		"QUETE_BOARD_RESERVEES": QUETE_BOARD_RESERVEES,
		"QUETE_BOARD_OUVERTES_MIN": QUETE_BOARD_OUVERTES_MIN,
		"QUETE_ABANDON_RELATION_DELTA": QUETE_ABANDON_RELATION_DELTA,
		"SECOURS_REFUS_RELATION_DELTA": SECOURS_REFUS_RELATION_DELTA,
		"SECOURS_RETARD_RELATION_DELTA": SECOURS_RETARD_RELATION_DELTA,
		"INFLUENCE_MONTANT_1": INFLUENCE_MONTANT_1,
		"INFLUENCE_MONTANT_2": INFLUENCE_MONTANT_2,
		"INFLUENCE_MONTANT_3": INFLUENCE_MONTANT_3,
		"INFLUENCE_DECROISSANCE": INFLUENCE_DECROISSANCE,
		"INFLUENCE_RENDEMENT_MIN": INFLUENCE_RENDEMENT_MIN,
		"INFLUENCE_BORNE": INFLUENCE_BORNE,
		"INFLUENCE_SEUIL_CONNU": INFLUENCE_SEUIL_CONNU,
		"INFLUENCE_SEUIL_INTERLOCUTEUR": INFLUENCE_SEUIL_INTERLOCUTEUR,
		"INFLUENCE_SEUIL_ALLIE": INFLUENCE_SEUIL_ALLIE,
		"INFLUENCE_SEUIL_RIVAL": INFLUENCE_SEUIL_RIVAL,
		"INFLUENCE_INDICE_SEUIL": INFLUENCE_INDICE_SEUIL,
		"INFLUENCE_OFFRES_MAX": INFLUENCE_OFFRES_MAX,
		"INFLUENCE_FAVEUR_REMISE_H": INFLUENCE_FAVEUR_REMISE_H,
		"INFLUENCE_FAVEUR_REMISE_RELATION": INFLUENCE_FAVEUR_REMISE_RELATION,
		"AUBERGE_NUIT_COUT_CUIVRE": AUBERGE_NUIT_COUT_CUIVRE,
		"TRAVERSEE_PAS_MS": TRAVERSEE_PAS_MS,
		"TRAVERSEE_NAVIGATION_TAG": TRAVERSEE_NAVIGATION_TAG,
		"TRAVERSEE_NAVIGATION_FACTEUR": TRAVERSEE_NAVIGATION_FACTEUR,
		"ARENE_CUIVRE_PAR_XP": ARENE_CUIVRE_PAR_XP,
		"ARENE_JEUX_FACTEUR": ARENE_JEUX_FACTEUR,
		"CLIC_PORTEE_MAX": CLIC_PORTEE_MAX,
		"PORTAIL_FENETRE_MINUTES": PORTAIL_FENETRE_MINUTES,
		"CALENDRIER_ORIGINE": CALENDRIER_ORIGINE,
		"CALENDRIER_HEURES_PAR_JOUR": CALENDRIER_HEURES_PAR_JOUR,
		"CYCLE_NUIT_FRACTION": CYCLE_NUIT_FRACTION,
		"EVENT_HORIZON_JOURS": EVENT_HORIZON_JOURS,
		"EVENT_ROUTES_FACTEUR": EVENT_ROUTES_FACTEUR,
		"EVENT_ROUTES_PAS": EVENT_ROUTES_PAS,
		"EVENT_AUBERGE_FACTEUR": EVENT_AUBERGE_FACTEUR,
		"PORTAIL_SEUILS_OUVERTS": PORTAIL_SEUILS_OUVERTS,
		"MAREE_PERIODE_S": MAREE_PERIODE_S,
		"MAREE_FENETRE_S": MAREE_FENETRE_S,
		"MAREE_REFERENCE_EPOCH": MAREE_REFERENCE_EPOCH,
		"AUBERGE_NUIT_PASSES_ATELIER": AUBERGE_NUIT_PASSES_ATELIER,
		"AUBERGE_MESSAGE_DUREE_SECONDES": AUBERGE_MESSAGE_DUREE_SECONDES,
		"AUBERGE_TABLE_MESSAGES_MAX": AUBERGE_TABLE_MESSAGES_MAX,
		"AUBERGE_TABLES_MAX": AUBERGE_TABLES_MAX,
		"AUBERGE_ANNONCE_LONGUEUR_MAX": AUBERGE_ANNONCE_LONGUEUR_MAX,
		"MERCENAIRE_CLAUSES_MAX": MERCENAIRE_CLAUSES_MAX,
		"MERCENAIRE_CLAUSE_LONGUEUR_MAX": MERCENAIRE_CLAUSE_LONGUEUR_MAX,
		"JOURNAL_LONGUEUR_MAX": JOURNAL_LONGUEUR_MAX,
		"JOURNAL_ENTREES_MAX": JOURNAL_ENTREES_MAX,
		"JOURNAL_BESTIAIRE_LIEUX_MAX": JOURNAL_BESTIAIRE_LIEUX_MAX,
		"RENS_DELAI_MINUTES": RENS_DELAI_MINUTES,
		"RENS_PORTEE_LIEUX": RENS_PORTEE_LIEUX,
		"RENS_FAUSSE_PCT": RENS_FAUSSE_PCT,
		"RENS_EXACT_FACTEUR": RENS_EXACT_FACTEUR,
		"RENS_RELATION_POIDS": RENS_RELATION_POIDS,
		"RENS_RELATION_MAX": RENS_RELATION_MAX,
		"RENS_COUT_MULT": dict(RENS_COUT_MULT),
		"RENS_BRAS_DE_FER_PV": RENS_BRAS_DE_FER_PV,
		"RENS_INFORMATEUR_MULT": RENS_INFORMATEUR_MULT,
		"RENS_INFORMATEUR_PROBA": RENS_INFORMATEUR_PROBA,
		"RENS_POURBOIRE_FACTEUR": RENS_POURBOIRE_FACTEUR,
		"RENS_POURBOIRE_DES": RENS_POURBOIRE_DES,
		"RENS_XP_BELLE": RENS_XP_BELLE,
		"RENS_RECRUE_POURBOIRE": RENS_RECRUE_POURBOIRE,
		"RENS_RECRUE_ORIGINE_BONUS": RENS_RECRUE_ORIGINE_BONUS,
		"RENS_RECRUE_AFFINITE": RENS_RECRUE_AFFINITE,
		"RENS_DONJON_RAYON_MIN": RENS_DONJON_RAYON_MIN,
		"RENS_DONJON_TOLERANCE": RENS_DONJON_TOLERANCE,
		"SCRIPTORIUM_LIVRE_LONGUEUR_MAX": SCRIPTORIUM_LIVRE_LONGUEUR_MAX,
		"SCRIPTORIUM_LIVRE_PAPIER": SCRIPTORIUM_LIVRE_PAPIER,
		"SCRIPTORIUM_LIVRE_ENCRE": SCRIPTORIUM_LIVRE_ENCRE,
		"COMMANDE_DELAI_SECONDES": COMMANDE_DELAI_SECONDES,
		"COMMANDE_PEREMPTION_SECONDES": COMMANDE_PEREMPTION_SECONDES,
		"COMMANDE_MATIERES_MAX": COMMANDE_MATIERES_MAX,
		"COMMANDE_QUANTITE_MAX": COMMANDE_QUANTITE_MAX,
		"FABRICATION_PLAFOND_HORS_FAMILLE": FABRICATION_PLAFOND_HORS_FAMILLE,
		"COMMANDE_FACTEUR_VALEUR_MAX": COMMANDE_FACTEUR_VALEUR_MAX,
		"COMMANDE_FACON_PART": COMMANDE_FACON_PART,
		"COMMANDE_COMPLEXITE_PART": COMMANDE_COMPLEXITE_PART,
		"ACCES_GARDIEN_ACTIF": ACCES_GARDIEN_ACTIF,
		"INDICATEURS_ACTIFS": INDICATEURS_ACTIFS,
		"BOIS_A_COUPER": list(BOIS_A_COUPER),
		"OUTIL_COUPE_BOIS_TAG": OUTIL_COUPE_BOIS_TAG,
		"COUPE_MAX_PIECES": COUPE_MAX_PIECES,
		"CARCASSE_TRANCHANT_TAG": CARCASSE_TRANCHANT_TAG,
		"CARCASSE_DECOUPE_POIDS_MIN": CARCASSE_DECOUPE_POIDS_MIN,
	}


# Snapshot des valeurs PAR DÉFAUT du code, figé à l'import (AVANT tout load_world_variables) :
# l'état « via le code » seul, indépendant du doc CouchDB. Exposé en lecture seule dans /admin
# comme référence à recopier. current_world_variables() renvoie des copies → snapshot immuable.
CODE_DEFAULTS: dict = current_world_variables()


def load_world_variables() -> dict:
	"""Charge `rules:world_variables` depuis CouchDB et écrase les valeurs par
	défaut de ce module. À appeler une fois au démarrage de l'app (idempotent).

	Fallback robuste : toute clé absente — ou DB injoignable, ou doc manquant —
	conserve la valeur par défaut déjà en place. Format attendu du doc :

		{ "_id": "rules:world_variables", "type": "rules",
		  "value": { "FACTEUR_DEGATS_ARMURE": 20, "XP_DECOUVERTE_LIEU": 1,
					 "XP_COEFF": {"V": 10}, "XP_VOC_COEFF": 5,
					 "SUB_CAP_REDUCTION": {"V": 1} } }

	Les dicts (XP_COEFF, SUB_CAP_REDUCTION) sont mutés en place pour rester vivants
	côté importateurs ; les scalaires sont réassignés (à lire via le module).
	Retourne le snapshot effectif.
	"""
	global MONSTRE_DES_CC_NATURELS, MONSTRE_EQUIPEMENT_PROBA
	global MONSTRE_EQUIPEMENT_RARETE_DECOTE, MONSTRE_EQUIPEMENT_HORS_ROLE, MONSTRE_EQUIPEMENT_METAL_DECOTE
	global DETECTION_MEFIANCE_RETOUR, ATTAQUE_OPPORTUNITE, HERISSON_TOURS, MAILLON_FAIBLE_INT
	global ELITE_AFFIXE_NIVEAU_MIN, ELITE_AFFIXE_PROBA, ELITE_AFFIXE_MAX, ELITE_VIGILANT_DETECTION
	global ELITE_VENGEUR_PCT, ELITE_REGENERANT_PCT, ELITE_ENRAGE_SEUIL, ELITE_ENRAGE_BUFF
	global BOSS_PHASES_SEUILS, ANTI_SOIN_PCT_MAX
	global MONSTRE_VARIANTE_PROBA, MONSTRE_VARIANTE_POIDS_THEME, MONSTRE_VARIANTE_POIDS_REGION
	global RENCONTRE_BUDGET, RENCONTRE_BUDGET_COMPAGNON, RENCONTRE_PLAFOND, RENCONTRE_SECOND_GROUPE_PROBA
	global RENCONTRE_PLAFOND_NUEE, RENCONTRE_CHEF_SUITE_PART
	global RENCONTRE_BRUIT_REFERENCE, RENCONTRE_BRUIT_COMPAGNON, RENCONTRE_BRUIT_MONTURE, RENCONTRE_BRUIT_PROTEGE
	global RENCONTRE_BRUIT_CHARGE, RENCONTRE_BRUIT_FREQ_MIN, RENCONTRE_BRUIT_FREQ_MAX, RENCONTRE_BRUIT_SECOND_MAX
	global RENCONTRE_BRUIT_SILENCIEUX
	global FACTEUR_DEGATS_ARMURE, JET_PORTEE_F_DIV, DETECTION_DISTANCE_FACTEUR, XP_DECOUVERTE_LIEU, TOWN_PROFIL_NIVEAU_MAX, XP_VOC_COEFF, PRIX_DERIVE_BASE
	global XP_NIVEAU_BASE, XP_NIVEAU_INCREMENT, DEUX_ARMES_MALUS_SECOND, VOC_NIVEAU_MAX, VOC_TALENTS_MIN
	global VOC_CHANGEMENT_BASE, VOC_CHANGEMENT_FACTEUR, VOC_RETOUR_COUT
	global CHA_MARCHAND, PRIX_MAX_FACTEUR, MARGE_TRANSFO, RACHAT_FACTEUR, DEPECAGE_POIDS_REF, ATELIER_TRANSFO_PROBA, APPRO_DEBIT_DEFAUT
	global NEGOCE_COMMISSION_MIN, NEGOCE_COMMISSION_MAX, NEGOCE_SEUIL_REVENTE_CUIVRE, NEGOCE_BONUS_CONVERSION
	global STOCK_CIBLE_DEFAUT, PRIX_AMPLITUDE_STOCK, VENTE_PNJ_PROBA, VENTE_PNJ_FRACTION, VENTE_PNJ_REDISTRIB
	global FLUX_SURPLUS_PART, FLUX_PART_MAX, REVENTE_MAJORATION, STOCK_INTERMEDIAIRE_MAX
	global CRIT_REUSSITE_MAX, CRIT_ECHEC_MIN, CRIT_CHANCE_DIVISEUR, COMBAT_SLOTS_MAX
	global RELATION_INITIALE, RELATION_SEUIL_COEFF, MARCHANDAGE_BLOCAGE_SECONDES
	global MARCHANDAGE_COMPAGNON_AFFINITE_MIN
	global RELATION_FIDELITE_TRANSACTIONS, RELATION_FIDELITE_SEUIL
	global PNJ_REPUTATION_SEUIL
	global QUETE_BOARD_TAILLE, QUETE_QTE_MIN, QUETE_QTE_MAX, QUETE_XP_FACTEUR, QUETE_CUIVRE_PAR_XP
	global QUETE_PAYS_RAYON
	global QUETE_COLLECT_POIDS_MAX, QUETE_BOARD_DUREE_SECONDES, QUETE_BOARD_DUREE_JITTER
	global QUETE_TRANSPORT_PROBA, QUETE_TRANSPORT_DUREE_SECONDES, QUETE_TRANSPORT_POIDS_MAX
	global QUETE_TRANSPORT_NB_MAX, QUETE_TRANSPORT_XP, QUETE_TRANSPORT_RELATION_DELTA
	global QUETE_REUSSITE_RELATION_DELTA
	global QUETE_TRANSPORT_STOCK_PROBA, QUETE_TRANSPORT_RELATION_MIN
	global QUETE_CHASSE_XP_FACTEUR, QUETE_CHASSE_PROBA_RANG, RANG_GUILDE_MAX_DEFAUT
	global QUETE_RANG_PART_NIVEAU, XP_MONSTRE_PART_NIVEAU
	global CARCASSE_PRIX_REF_XP, CARCASSE_PRIX_REF_CUIVRE, CARCASSE_PRIX_EXPOSANT
	global FOCUS_EVENEMENT_MULT, FOCUS_CIBLE_MULT
	global FOCUS_ACTIVITE_EVENEMENT_MULT, FOCUS_ACTIVITE_CIBLE_MULT
	global SORT_COUT_COEFF, MAGIE_ECOLE_COUT_COEFF, COMPETENCE_COUT_COEFF
	global CHARGE_MAGIE_FRANCHISE, CHARGE_MAGIE_PEN_MAX, CHARGE_MAGIE_PENTE_SURCHARGE
	global CHARGE_MAGIE_PEN_PLAFOND, SENSIBILITE_CHARGE_DEFAUT, CHARGE_MAGIQUE_COEF_MAX
	global CANALISATION_REDUCTION_MAX, COMPOSANT_CONSOMME_RENFORT_PCT
	global CONCENTRATION_VOL_DIV
	global RECRUTEMENT_GROUPE_TAILLE_MAX, RECRUTEMENT_BOARD_DUREE_SECONDES, RECRUTEMENT_BOARD_DUREE_JITTER
	global RECRUTEMENT_PART_BUTIN_MIN, RECRUTEMENT_PART_BUTIN_MAX, RECRUTEMENT_NIVEAU_POINTS_PAR_NIVEAU
	global RECRUTEMENT_CARTE_REQUISE, RECRUTEMENT_CAUTION_CUIVRE
	global RECRUTEMENT_MISSION_COUT_CUIVRE, RECRUTEMENT_MISSION_COUT_PAR_NIVEAU
	global RECRUTEMENT_MISSION_PART_FACTEUR, RECRUTEMENT_MISSION_PART_MIN
	global AFFINITE_INITIALE, AFFINITE_DELTA_QUETE, AFFINITE_DELTA_VICTOIRE, AFFINITE_DELTA_KO
	global AFFINITE_DELTA_CONGEDIE, AFFINITE_DELTA_CONGEDIE_EN_QUETE
	global AFFINITE_DELTA_CONGEDIE_PERMANENT
	global AFFINITE_SEUIL_DEPART, AFFINITE_SEUIL_REMISE, AFFINITE_REDUC_PART
	global AFFINITE_SEUIL_ENGAGEMENT
	global MONTURE_GROUPE_MAX, MONTURE_CHARGE_MULT_DEFAUT, MONTURE_PRIX_DEFAUT
	global MONTURE_MORT_DEFINITIVE, BAGAGE_FERMETURE_H
	global ESCORTE_MORT_DEFINITIVE
	global ESCORTE_PROGENITURE_PROBA, ESCORTE_PROGENITURE_RELATION_MIN
	global ESCORTE_GUILDE_PROBA, ESCORTE_PROGENITURE_XP
	global SECOURS_PROBA, SECOURS_XP, SECOURS_DELAI_H, SECOURS_PV_DEPART
	global SECOURS_FENETRE_H, SECOURS_NB_MIN, SECOURS_NB_MAX
	global RENOM_SEUIL_CONNU, RENOM_SEUIL_ESTIME, RENOM_SEUIL_PROTEGE, RENOM_SEUIL_FIGURE
	global RENOM_PRIME_PCT, RENOM_CONFIANCE, RENOM_COURSE_PROBA_PCT, RENOM_CARGAISON_PCT
	global RENOM_PRIX_COTE, RENOM_REMISE_PCT, RENOM_RENSEIGNEMENT_COTE, QUETE_BOARD_RESERVEES
	global QUETE_BOARD_OUVERTES_MIN, QUETE_ABANDON_RELATION_DELTA, SECOURS_REFUS_RELATION_DELTA, SECOURS_RETARD_RELATION_DELTA
	global INFLUENCE_MONTANT_1, INFLUENCE_MONTANT_2, INFLUENCE_MONTANT_3, INFLUENCE_DECROISSANCE, INFLUENCE_BORNE, INFLUENCE_SEUIL_CONNU
	global INFLUENCE_SEUIL_INTERLOCUTEUR, INFLUENCE_SEUIL_ALLIE, INFLUENCE_SEUIL_RIVAL, INFLUENCE_INDICE_SEUIL, INFLUENCE_OFFRES_MAX
	global INFLUENCE_RENDEMENT_MIN, INFLUENCE_FAVEUR_REMISE_H, INFLUENCE_FAVEUR_REMISE_RELATION
	global AUBERGE_NUIT_COUT_CUIVRE, AUBERGE_NUIT_PASSES_ATELIER, TRAVERSEE_PAS_MS, CLIC_PORTEE_MAX
	global TRAVERSEE_NAVIGATION_TAG, TRAVERSEE_NAVIGATION_FACTEUR
	global ARENE_CUIVRE_PAR_XP, ARENE_JEUX_FACTEUR
	global PORTAIL_FENETRE_MINUTES, PORTAIL_SEUILS_OUVERTS
	global CALENDRIER_ORIGINE, CALENDRIER_HEURES_PAR_JOUR, EVENT_HORIZON_JOURS
	global CYCLE_NUIT_FRACTION
	global EVENT_ROUTES_FACTEUR, EVENT_ROUTES_PAS, EVENT_AUBERGE_FACTEUR
	global MAREE_PERIODE_S, MAREE_FENETRE_S, MAREE_REFERENCE_EPOCH
	global AUBERGE_MESSAGE_DUREE_SECONDES, AUBERGE_TABLE_MESSAGES_MAX
	global AUBERGE_TABLES_MAX, AUBERGE_ANNONCE_LONGUEUR_MAX
	global MERCENAIRE_CLAUSES_MAX, MERCENAIRE_CLAUSE_LONGUEUR_MAX
	global JOURNAL_LONGUEUR_MAX, JOURNAL_ENTREES_MAX, JOURNAL_BESTIAIRE_LIEUX_MAX
	global RENS_DELAI_MINUTES, RENS_PORTEE_LIEUX, RENS_FAUSSE_PCT, RENS_EXACT_FACTEUR
	global RENS_RELATION_POIDS, RENS_RELATION_MAX, RENS_BRAS_DE_FER_PV, RENS_INFORMATEUR_MULT
	global RENS_INFORMATEUR_PROBA, RENS_POURBOIRE_FACTEUR, RENS_POURBOIRE_DES, RENS_XP_BELLE
	global RENS_RECRUE_POURBOIRE, RENS_RECRUE_ORIGINE_BONUS, RENS_RECRUE_AFFINITE, RENS_DONJON_RAYON_MIN, RENS_DONJON_TOLERANCE
	global SCRIPTORIUM_LIVRE_LONGUEUR_MAX, SCRIPTORIUM_LIVRE_PAPIER, SCRIPTORIUM_LIVRE_ENCRE
	global COMMANDE_DELAI_SECONDES, COMMANDE_PEREMPTION_SECONDES, COMMANDE_MATIERES_MAX, COMMANDE_QUANTITE_MAX
	global FABRICATION_PLAFOND_HORS_FAMILLE
	global COMMANDE_FACON_PART, COMMANDE_COMPLEXITE_PART, COMMANDE_FACTEUR_VALEUR_MAX
	global ACCES_GARDIEN_ACTIF, INDICATEURS_ACTIFS
	global OUTIL_COUPE_BOIS_TAG, COUPE_MAX_PIECES
	global CARCASSE_TRANCHANT_TAG, CARCASSE_DECOUPE_POIDS_MIN
	try:
		from db.config import get_doc  # import paresseux : pas de dépendance DB à l'import
		doc = get_doc(WORLD_VARIABLES_DOC_ID)
	except Exception:
		doc = None
	v = (doc or {}).get("value") or {}

	FACTEUR_DEGATS_ARMURE      = int(v.get("FACTEUR_DEGATS_ARMURE", FACTEUR_DEGATS_ARMURE))
	# Plancher à 1 : une attaque naturelle sans le moindre dé ne serait plus une attaque.
	MONSTRE_DES_CC_NATURELS = max(1, int(v.get("MONSTRE_DES_CC_NATURELS", MONSTRE_DES_CC_NATURELS)))
	MONSTRE_EQUIPEMENT_PROBA = max(0.0, min(1.0, float(v.get("MONSTRE_EQUIPEMENT_PROBA", MONSTRE_EQUIPEMENT_PROBA))))
	RENCONTRE_BUDGET = max(0.0, float(v.get("RENCONTRE_BUDGET", RENCONTRE_BUDGET)))
	RENCONTRE_BUDGET_COMPAGNON = max(0.0, float(v.get("RENCONTRE_BUDGET_COMPAGNON", RENCONTRE_BUDGET_COMPAGNON)))
	RENCONTRE_PLAFOND = max(1, int(v.get("RENCONTRE_PLAFOND", RENCONTRE_PLAFOND)))
	RENCONTRE_SECOND_GROUPE_PROBA = max(0.0, min(1.0, float(v.get("RENCONTRE_SECOND_GROUPE_PROBA", RENCONTRE_SECOND_GROUPE_PROBA))))
	RENCONTRE_PLAFOND_NUEE = max(RENCONTRE_PLAFOND, int(v.get("RENCONTRE_PLAFOND_NUEE", RENCONTRE_PLAFOND_NUEE)))
	RENCONTRE_CHEF_SUITE_PART = max(0.0, min(1.0, float(v.get("RENCONTRE_CHEF_SUITE_PART", RENCONTRE_CHEF_SUITE_PART))))
	RENCONTRE_BRUIT_REFERENCE = max(0.0, float(v.get("RENCONTRE_BRUIT_REFERENCE", RENCONTRE_BRUIT_REFERENCE)))
	RENCONTRE_BRUIT_COMPAGNON = max(0.0, float(v.get("RENCONTRE_BRUIT_COMPAGNON", RENCONTRE_BRUIT_COMPAGNON)))
	RENCONTRE_BRUIT_MONTURE = max(0.0, float(v.get("RENCONTRE_BRUIT_MONTURE", RENCONTRE_BRUIT_MONTURE)))
	RENCONTRE_BRUIT_PROTEGE = max(0.0, float(v.get("RENCONTRE_BRUIT_PROTEGE", RENCONTRE_BRUIT_PROTEGE)))
	RENCONTRE_BRUIT_CHARGE = max(0.0, float(v.get("RENCONTRE_BRUIT_CHARGE", RENCONTRE_BRUIT_CHARGE)))
	RENCONTRE_BRUIT_SILENCIEUX = max(0.0, float(v.get("RENCONTRE_BRUIT_SILENCIEUX", RENCONTRE_BRUIT_SILENCIEUX)))
	RENCONTRE_BRUIT_FREQ_MIN = max(0.0, float(v.get("RENCONTRE_BRUIT_FREQ_MIN", RENCONTRE_BRUIT_FREQ_MIN)))
	# Le plafond ne descend pas sous le plancher (un intervalle inversé ne voudrait rien dire).
	RENCONTRE_BRUIT_FREQ_MAX = max(RENCONTRE_BRUIT_FREQ_MIN, float(v.get("RENCONTRE_BRUIT_FREQ_MAX", RENCONTRE_BRUIT_FREQ_MAX)))
	RENCONTRE_BRUIT_SECOND_MAX = max(0.0, float(v.get("RENCONTRE_BRUIT_SECOND_MAX", RENCONTRE_BRUIT_SECOND_MAX)))
	JET_PORTEE_F_DIV           = max(1, int(v.get("JET_PORTEE_F_DIV", JET_PORTEE_F_DIV)))
	DEUX_ARMES_MALUS_SECOND    = max(0, int(v.get("DEUX_ARMES_MALUS_SECOND", DEUX_ARMES_MALUS_SECOND)))
	DETECTION_DISTANCE_FACTEUR = max(0, int(v.get("DETECTION_DISTANCE_FACTEUR", DETECTION_DISTANCE_FACTEUR)))
	DETECTION_MEFIANCE_RETOUR = max(0, int(v.get("DETECTION_MEFIANCE_RETOUR", DETECTION_MEFIANCE_RETOUR)))
	ATTAQUE_OPPORTUNITE = 1 if int(v.get("ATTAQUE_OPPORTUNITE", ATTAQUE_OPPORTUNITE)) else 0
	HERISSON_TOURS = max(0, int(v.get("HERISSON_TOURS", HERISSON_TOURS)))
	MAILLON_FAIBLE_INT = max(0, int(v.get("MAILLON_FAIBLE_INT", MAILLON_FAIBLE_INT)))
	ELITE_AFFIXE_NIVEAU_MIN = max(1, int(v.get("ELITE_AFFIXE_NIVEAU_MIN", ELITE_AFFIXE_NIVEAU_MIN)))
	ELITE_AFFIXE_PROBA = max(0.0, min(1.0, float(v.get("ELITE_AFFIXE_PROBA", ELITE_AFFIXE_PROBA))))
	ELITE_AFFIXE_MAX = max(1, min(3, int(v.get("ELITE_AFFIXE_MAX", ELITE_AFFIXE_MAX))))
	ELITE_VIGILANT_DETECTION = max(0, int(v.get("ELITE_VIGILANT_DETECTION", ELITE_VIGILANT_DETECTION)))
	ELITE_VENGEUR_PCT = max(0.0, min(1.0, float(v.get("ELITE_VENGEUR_PCT", ELITE_VENGEUR_PCT))))
	ELITE_REGENERANT_PCT = max(0.0, min(1.0, float(v.get("ELITE_REGENERANT_PCT", ELITE_REGENERANT_PCT))))
	ELITE_ENRAGE_SEUIL = max(0.0, min(1.0, float(v.get("ELITE_ENRAGE_SEUIL", ELITE_ENRAGE_SEUIL))))
	ELITE_ENRAGE_BUFF = max(0, int(v.get("ELITE_ENRAGE_BUFF", ELITE_ENRAGE_BUFF)))
	_seuils = v.get("BOSS_PHASES_SEUILS", BOSS_PHASES_SEUILS)
	if isinstance(_seuils, list):
		try:
			BOSS_PHASES_SEUILS = sorted({max(0.0, min(1.0, float(x))) for x in _seuils}, reverse=True)
		except (TypeError, ValueError):
			pass
	MONSTRE_EQUIPEMENT_RARETE_DECOTE = max(0.0, min(1.0, float(v.get("MONSTRE_EQUIPEMENT_RARETE_DECOTE", MONSTRE_EQUIPEMENT_RARETE_DECOTE))))
	MONSTRE_EQUIPEMENT_HORS_ROLE = max(0.0, min(1.0, float(v.get("MONSTRE_EQUIPEMENT_HORS_ROLE", MONSTRE_EQUIPEMENT_HORS_ROLE))))
	MONSTRE_EQUIPEMENT_METAL_DECOTE = max(0.0, min(1.0, float(v.get("MONSTRE_EQUIPEMENT_METAL_DECOTE", MONSTRE_EQUIPEMENT_METAL_DECOTE))))
	MONSTRE_VARIANTE_PROBA = max(0.0, min(1.0, float(v.get("MONSTRE_VARIANTE_PROBA", MONSTRE_VARIANTE_PROBA))))
	MONSTRE_VARIANTE_POIDS_THEME = max(0.0, float(v.get("MONSTRE_VARIANTE_POIDS_THEME", MONSTRE_VARIANTE_POIDS_THEME)))
	MONSTRE_VARIANTE_POIDS_REGION = max(0.0, float(v.get("MONSTRE_VARIANTE_POIDS_REGION", MONSTRE_VARIANTE_POIDS_REGION)))
	if isinstance(v.get("MONSTRE_VARIANTE_PALIER_NIVEAU"), dict):
		paliers = {}
		for niv, rarete in v["MONSTRE_VARIANTE_PALIER_NIVEAU"].items():
			try:
				paliers[str(int(niv))] = str(rarete)
			except (TypeError, ValueError):
				continue
		MONSTRE_VARIANTE_PALIER_NIVEAU.clear()
		MONSTRE_VARIANTE_PALIER_NIVEAU.update(paliers)
	if isinstance(v.get("MONSTRE_VARIANTE_MATIERES"), dict):
		nombres = {}
		for rarete, n in v["MONSTRE_VARIANTE_MATIERES"].items():
			try:
				nombres[str(rarete)] = max(1, min(3, int(n)))
			except (TypeError, ValueError):
				continue
		MONSTRE_VARIANTE_MATIERES.clear()
		MONSTRE_VARIANTE_MATIERES.update(nombres)
	# Dicts MUTÉS EN PLACE ; valeur illisible écartée.
	if isinstance(v.get("MONSTRE_EQUIPEMENT_PROBA_NIVEAU"), dict):
		bareme = {}
		for niv, proba in v["MONSTRE_EQUIPEMENT_PROBA_NIVEAU"].items():
			try:
				bareme[str(int(niv))] = max(0.0, min(1.0, float(proba)))
			except (TypeError, ValueError):
				continue
		MONSTRE_EQUIPEMENT_PROBA_NIVEAU.clear()
		MONSTRE_EQUIPEMENT_PROBA_NIVEAU.update(bareme)
	if isinstance(v.get("MONSTRE_DEBUFF_PROBA_NIVEAU"), dict):
		bareme_debuff = {}
		for niv, proba in v["MONSTRE_DEBUFF_PROBA_NIVEAU"].items():
			try:
				bareme_debuff[str(int(niv))] = max(0.0, min(1.0, float(proba)))
			except (TypeError, ValueError):
				continue
		MONSTRE_DEBUFF_PROBA_NIVEAU.clear()
		MONSTRE_DEBUFF_PROBA_NIVEAU.update(bareme_debuff)
	ANTI_SOIN_PCT_MAX = max(0, min(100, int(v.get("ANTI_SOIN_PCT_MAX", ANTI_SOIN_PCT_MAX))))
	# Barèmes par niveau de profil, MUTÉS EN PLACE ; entrée illisible écartée.
	for _nom, _bareme, _lire in (("ELITE_AFFIXE_PROBA_NIVEAU", ELITE_AFFIXE_PROBA_NIVEAU, lambda x: max(0.0, min(1.0, float(x)))),
							   ("MONSTRE_COMPETENCE_PROBA_NIVEAU", MONSTRE_COMPETENCE_PROBA_NIVEAU, lambda x: max(0.0, min(1.0, float(x)))),
							   ("MONSTRE_ARMURE_PROFIL_NIVEAU", MONSTRE_ARMURE_PROFIL_NIVEAU, lambda x: max(0, int(x)))):
		if isinstance(v.get(_nom), dict):
			_neuf = {}
			for niv, val in v[_nom].items():
				try:
					_neuf[str(int(niv))] = _lire(val)
				except (TypeError, ValueError):
					continue
			_bareme.clear()
			_bareme.update(_neuf)
	if isinstance(v.get("MONSTRE_EQUIPEMENT_RARETE_NIVEAU"), dict):
		seuils = {}
		for rarete, niv in v["MONSTRE_EQUIPEMENT_RARETE_NIVEAU"].items():
			try:
				seuils[str(rarete)] = int(niv)
			except (TypeError, ValueError):
				continue
		MONSTRE_EQUIPEMENT_RARETE_NIVEAU.clear()
		MONSTRE_EQUIPEMENT_RARETE_NIVEAU.update(seuils)
	XP_DECOUVERTE_LIEU         = int(v.get("XP_DECOUVERTE_LIEU", XP_DECOUVERTE_LIEU))
	XP_NIVEAU_BASE             = max(1, int(v.get("XP_NIVEAU_BASE", XP_NIVEAU_BASE)))
	XP_NIVEAU_INCREMENT        = max(0, int(v.get("XP_NIVEAU_INCREMENT", XP_NIVEAU_INCREMENT)))
	TOWN_PROFIL_NIVEAU_MAX     = int(v.get("TOWN_PROFIL_NIVEAU_MAX", TOWN_PROFIL_NIVEAU_MAX))
	XP_VOC_COEFF               = int(v.get("XP_VOC_COEFF", XP_VOC_COEFF))
	VOC_NIVEAU_MAX             = max(0, int(v.get("VOC_NIVEAU_MAX", VOC_NIVEAU_MAX)))
	VOC_TALENTS_MIN            = max(0, int(v.get("VOC_TALENTS_MIN", VOC_TALENTS_MIN)))
	VOC_CHANGEMENT_BASE        = max(0, int(v.get("VOC_CHANGEMENT_BASE", VOC_CHANGEMENT_BASE)))
	# Plancher à 1 : un facteur < 1 rendrait le changement MOINS cher en montant de niveau.
	VOC_CHANGEMENT_FACTEUR     = max(1.0, float(v.get("VOC_CHANGEMENT_FACTEUR", VOC_CHANGEMENT_FACTEUR)))
	VOC_RETOUR_COUT            = max(0, int(v.get("VOC_RETOUR_COUT", VOC_RETOUR_COUT)))
	if isinstance(v.get("XP_COEFF"), dict):
		XP_COEFF.clear()
		XP_COEFF.update({k: int(x) for k, x in v["XP_COEFF"].items()})
	if isinstance(v.get("SUB_CAP_REDUCTION"), dict):
		_SUB_CAP_REDUCTION.clear()
		_SUB_CAP_REDUCTION.update({k: int(x) for k, x in v["SUB_CAP_REDUCTION"].items()})

	PRIX_DERIVE_BASE = float(v.get("PRIX_DERIVE_BASE", PRIX_DERIVE_BASE))
	if isinstance(v.get("MULT_RARETE"), dict):
		MULT_RARETE.clear()
		MULT_RARETE.update({k: float(x) for k, x in v["MULT_RARETE"].items()})
	# Muté EN PLACE (comme les dicts voisins) : `marche` lit la variable via le module, mais
	# un `set` réassigné serait invisible à tout `from ... import` existant.
	if isinstance(v.get("CATEGORIES_INTERMEDIAIRES"), list):
		CATEGORIES_INTERMEDIAIRES.clear()
		CATEGORIES_INTERMEDIAIRES.update(str(c) for c in v["CATEGORIES_INTERMEDIAIRES"])
	for _cle, _ens in (("CATEGORIES_NON_PERSONNALISABLES", CATEGORIES_NON_PERSONNALISABLES),
					   ("SOUS_CATEGORIES_NON_PERSONNALISABLES", SOUS_CATEGORIES_NON_PERSONNALISABLES)):
		if isinstance(v.get(_cle), list):
			_ens.clear()
			_ens.update(str(c) for c in v[_cle])
	if isinstance(v.get("APPRO_DEBIT"), dict):
		APPRO_DEBIT.clear()
		APPRO_DEBIT.update({k: int(x) for k, x in v["APPRO_DEBIT"].items()})
	APPRO_DEBIT_DEFAUT = int(v.get("APPRO_DEBIT_DEFAUT", APPRO_DEBIT_DEFAUT))
	if isinstance(v.get("APPRO_EXTRA"), dict):
		APPRO_EXTRA.clear()
		APPRO_EXTRA.update({str(k): [str(c) for c in (x or []) if c]
							for k, x in v["APPRO_EXTRA"].items() if isinstance(x, list)})

	CHA_MARCHAND     = int(v.get("CHA_MARCHAND", CHA_MARCHAND))
	PRIX_MAX_FACTEUR = float(v.get("PRIX_MAX_FACTEUR", PRIX_MAX_FACTEUR))
	MARGE_TRANSFO    = float(v.get("MARGE_TRANSFO", MARGE_TRANSFO))
	RACHAT_FACTEUR   = float(v.get("RACHAT_FACTEUR", RACHAT_FACTEUR))
	# Liste MUTÉE EN PLACE (lue via le module par `marche.est_negociant`).
	if isinstance(v.get("CATEGORIES_NEGOCE"), list):
		CATEGORIES_NEGOCE[:] = [str(c) for c in v["CATEGORIES_NEGOCE"] if c]
	NEGOCE_COMMISSION_MIN       = float(v.get("NEGOCE_COMMISSION_MIN", NEGOCE_COMMISSION_MIN))
	NEGOCE_COMMISSION_MAX       = float(v.get("NEGOCE_COMMISSION_MAX", NEGOCE_COMMISSION_MAX))
	NEGOCE_SEUIL_REVENTE_CUIVRE = int(v.get("NEGOCE_SEUIL_REVENTE_CUIVRE", NEGOCE_SEUIL_REVENTE_CUIVRE))
	NEGOCE_BONUS_CONVERSION     = float(v.get("NEGOCE_BONUS_CONVERSION", NEGOCE_BONUS_CONVERSION))
	if isinstance(v.get("CHA_MARCHAND_PAR_CATEGORIE"), dict):
		CHA_MARCHAND_PAR_CATEGORIE.clear()
		CHA_MARCHAND_PAR_CATEGORIE.update({k: int(x) for k, x in v["CHA_MARCHAND_PAR_CATEGORIE"].items()})
	# Dict MUTÉ EN PLACE (modèle de DEPECAGE_TAGS) : `utils/marche.categories_incluses` le lit
	# par attribut de module à chaque résolution. Les valeurs illisibles sont écartées plutôt que
	# de faire tomber le chargement — une table vide désactive proprement la fusion.
	if isinstance(v.get("LIEU_CATEGORIES_FUSION"), dict):
		fusions = {}
		for cat, incluses in v["LIEU_CATEGORIES_FUSION"].items():
			if isinstance(incluses, (list, tuple)):
				fusions[str(cat)] = [str(c) for c in incluses if c]
		LIEU_CATEGORIES_FUSION.clear()
		LIEU_CATEGORIES_FUSION.update(fusions)
	if isinstance(v.get("DEPECAGE_TAGS"), dict):
		DEPECAGE_TAGS.clear()
		DEPECAGE_TAGS.update({k: list(x) for k, x in v["DEPECAGE_TAGS"].items()})
	DEPECAGE_POIDS_REF = float(v.get("DEPECAGE_POIDS_REF", DEPECAGE_POIDS_REF))
	ATELIER_TRANSFO_PROBA = float(v.get("ATELIER_TRANSFO_PROBA", ATELIER_TRANSFO_PROBA))
	STOCK_CIBLE_DEFAUT   = int(v.get("STOCK_CIBLE_DEFAUT", STOCK_CIBLE_DEFAUT))
	PRIX_AMPLITUDE_STOCK = float(v.get("PRIX_AMPLITUDE_STOCK", PRIX_AMPLITUDE_STOCK))
	VENTE_PNJ_PROBA      = float(v.get("VENTE_PNJ_PROBA", VENTE_PNJ_PROBA))
	VENTE_PNJ_FRACTION   = float(v.get("VENTE_PNJ_FRACTION", VENTE_PNJ_FRACTION))
	VENTE_PNJ_REDISTRIB  = float(v.get("VENTE_PNJ_REDISTRIB", VENTE_PNJ_REDISTRIB))
	FLUX_SURPLUS_PART    = float(v.get("FLUX_SURPLUS_PART", FLUX_SURPLUS_PART))
	FLUX_PART_MAX        = float(v.get("FLUX_PART_MAX", FLUX_PART_MAX))
	STOCK_INTERMEDIAIRE_MAX = int(v.get("STOCK_INTERMEDIAIRE_MAX", STOCK_INTERMEDIAIRE_MAX))
	REVENTE_MAJORATION   = float(v.get("REVENTE_MAJORATION", REVENTE_MAJORATION))
	# Dicts MUTÉS EN PLACE (lus par attribut de module dans `utils/recits.py`).
	for nom, table in (("RECITS_PLAFOND", RECITS_PLAFOND), ("RECITS_PLAFOND_CAPITALE", RECITS_PLAFOND_CAPITALE)):
		if isinstance(v.get(nom), dict):
			lue = {}
			for cat, n in v[nom].items():
				try:
					lue[str(cat)] = max(0, int(n))
				except (TypeError, ValueError):
					continue
			table.clear()
			table.update(lue)

	CRIT_REUSSITE_MAX            = int(v.get("CRIT_REUSSITE_MAX", CRIT_REUSSITE_MAX))
	CRIT_ECHEC_MIN               = int(v.get("CRIT_ECHEC_MIN", CRIT_ECHEC_MIN))
	CRIT_CHANCE_DIVISEUR         = int(v.get("CRIT_CHANCE_DIVISEUR", CRIT_CHANCE_DIVISEUR))
	COMBAT_SLOTS_MAX             = int(v.get("COMBAT_SLOTS_MAX", COMBAT_SLOTS_MAX))
	# Dict MUTÉ EN PLACE (modèle de DEPECAGE_TAGS) : `utils/animations` le lit par
	# attribut de module à chaque résolution — une réassignation le laisserait sur
	# l'ancien objet et le réglage à chaud n'aurait aucun effet.
	if isinstance(v.get("COMBAT_ANIMATIONS_DEFAUT"), dict):
		COMBAT_ANIMATIONS_DEFAUT.clear()
		COMBAT_ANIMATIONS_DEFAUT.update({str(k): str(x or "") for k, x in v["COMBAT_ANIMATIONS_DEFAUT"].items()})
	# Idem, MUTÉ EN PLACE : `utils/combat.tirer_localisation` lit la table par attribut
	# de module à chaque coup porté. Les bornes illisibles sont écartées plutôt que de
	# faire tomber le chargement — une table vide désactive proprement la mécanique.
	if isinstance(v.get("LOCALISATION_TOUCHES"), dict):
		bornes = {}
		for zone, borne in v["LOCALISATION_TOUCHES"].items():
			try:
				bornes[str(zone)] = int(borne)
			except (TypeError, ValueError):
				continue
		LOCALISATION_TOUCHES.clear()
		LOCALISATION_TOUCHES.update(bornes)
	RELATION_INITIALE            = int(v.get("RELATION_INITIALE", RELATION_INITIALE))
	RELATION_SEUIL_COEFF         = float(v.get("RELATION_SEUIL_COEFF", RELATION_SEUIL_COEFF))
	MARCHANDAGE_BLOCAGE_SECONDES = int(v.get("MARCHANDAGE_BLOCAGE_SECONDES", MARCHANDAGE_BLOCAGE_SECONDES))
	MARCHANDAGE_COMPAGNON_AFFINITE_MIN = int(v.get("MARCHANDAGE_COMPAGNON_AFFINITE_MIN", MARCHANDAGE_COMPAGNON_AFFINITE_MIN))
	RELATION_FIDELITE_TRANSACTIONS = int(v.get("RELATION_FIDELITE_TRANSACTIONS", RELATION_FIDELITE_TRANSACTIONS))
	RELATION_FIDELITE_SEUIL        = int(v.get("RELATION_FIDELITE_SEUIL", RELATION_FIDELITE_SEUIL))
	PNJ_REPUTATION_SEUIL         = int(v.get("PNJ_REPUTATION_SEUIL", PNJ_REPUTATION_SEUIL))

	QUETE_BOARD_TAILLE  = int(v.get("QUETE_BOARD_TAILLE", QUETE_BOARD_TAILLE))
	QUETE_QTE_MIN       = int(v.get("QUETE_QTE_MIN", QUETE_QTE_MIN))
	QUETE_QTE_MAX       = int(v.get("QUETE_QTE_MAX", QUETE_QTE_MAX))
	QUETE_XP_FACTEUR    = float(v.get("QUETE_XP_FACTEUR", QUETE_XP_FACTEUR))
	QUETE_CUIVRE_PAR_XP = float(v.get("QUETE_CUIVRE_PAR_XP", QUETE_CUIVRE_PAR_XP))
	QUETE_COLLECT_POIDS_MAX = float(v.get("QUETE_COLLECT_POIDS_MAX", QUETE_COLLECT_POIDS_MAX))
	QUETE_PAYS_RAYON = int(v.get("QUETE_PAYS_RAYON", QUETE_PAYS_RAYON))
	QUETE_BOARD_DUREE_SECONDES = int(v.get("QUETE_BOARD_DUREE_SECONDES", QUETE_BOARD_DUREE_SECONDES))
	QUETE_BOARD_DUREE_JITTER = float(v.get("QUETE_BOARD_DUREE_JITTER", QUETE_BOARD_DUREE_JITTER))
	QUETE_TRANSPORT_PROBA   = float(v.get("QUETE_TRANSPORT_PROBA", QUETE_TRANSPORT_PROBA))
	QUETE_TRANSPORT_DUREE_SECONDES = int(v.get("QUETE_TRANSPORT_DUREE_SECONDES", QUETE_TRANSPORT_DUREE_SECONDES))
	QUETE_TRANSPORT_POIDS_MAX = float(v.get("QUETE_TRANSPORT_POIDS_MAX", QUETE_TRANSPORT_POIDS_MAX))
	QUETE_TRANSPORT_NB_MAX  = int(v.get("QUETE_TRANSPORT_NB_MAX", QUETE_TRANSPORT_NB_MAX))
	QUETE_TRANSPORT_XP      = int(v.get("QUETE_TRANSPORT_XP", QUETE_TRANSPORT_XP))
	QUETE_TRANSPORT_RELATION_DELTA = int(v.get("QUETE_TRANSPORT_RELATION_DELTA", QUETE_TRANSPORT_RELATION_DELTA))
	QUETE_REUSSITE_RELATION_DELTA = int(v.get("QUETE_REUSSITE_RELATION_DELTA", QUETE_REUSSITE_RELATION_DELTA))
	QUETE_TRANSPORT_RELATION_MIN = int(v.get("QUETE_TRANSPORT_RELATION_MIN", QUETE_TRANSPORT_RELATION_MIN))
	QUETE_TRANSPORT_STOCK_PROBA = float(v.get("QUETE_TRANSPORT_STOCK_PROBA", QUETE_TRANSPORT_STOCK_PROBA))
	QUETE_CHASSE_XP_FACTEUR = float(v.get("QUETE_CHASSE_XP_FACTEUR", QUETE_CHASSE_XP_FACTEUR))
	QUETE_CHASSE_PROBA_RANG = float(v.get("QUETE_CHASSE_PROBA_RANG", QUETE_CHASSE_PROBA_RANG))
	RANG_GUILDE_MAX_DEFAUT  = str(v.get("RANG_GUILDE_MAX_DEFAUT", RANG_GUILDE_MAX_DEFAUT))
	# Dict MUTÉ EN PLACE ; valeur illisible écartée (ce rang perd son plancher) plutôt que de
	# faire tomber le chargement.
	if isinstance(v.get("QUETE_RANG_POTENTIEL_MIN"), dict):
		planchers = {}
		for rang, seuil in v["QUETE_RANG_POTENTIEL_MIN"].items():
			try:
				planchers[str(rang)] = float(seuil)
			except (TypeError, ValueError):
				continue
		QUETE_RANG_POTENTIEL_MIN.clear()
		QUETE_RANG_POTENTIEL_MIN.update(planchers)
	# Même patron : dict MUTÉ EN PLACE, valeur illisible écartée.
	if isinstance(v.get("QUETE_RANG_NIVEAU_ENTREE"), dict):
		entrees = {}
		for rang, niveau in v["QUETE_RANG_NIVEAU_ENTREE"].items():
			try:
				entrees[str(rang)] = int(niveau)
			except (TypeError, ValueError):
				continue
		QUETE_RANG_NIVEAU_ENTREE.clear()
		QUETE_RANG_NIVEAU_ENTREE.update(entrees)
	QUETE_RANG_PART_NIVEAU = max(0.0, float(v.get("QUETE_RANG_PART_NIVEAU", QUETE_RANG_PART_NIVEAU)))
	XP_MONSTRE_PART_NIVEAU = max(0.0, float(v.get("XP_MONSTRE_PART_NIVEAU", XP_MONSTRE_PART_NIVEAU)))
	CARCASSE_PRIX_REF_XP = max(1.0, float(v.get("CARCASSE_PRIX_REF_XP", CARCASSE_PRIX_REF_XP)))
	CARCASSE_PRIX_REF_CUIVRE = max(0.0, float(v.get("CARCASSE_PRIX_REF_CUIVRE", CARCASSE_PRIX_REF_CUIVRE)))
	CARCASSE_PRIX_EXPOSANT = max(0.0, float(v.get("CARCASSE_PRIX_EXPOSANT", CARCASSE_PRIX_EXPOSANT)))

	FOCUS_EVENEMENT_MULT = float(v.get("FOCUS_EVENEMENT_MULT", FOCUS_EVENEMENT_MULT))
	FOCUS_CIBLE_MULT     = float(v.get("FOCUS_CIBLE_MULT", FOCUS_CIBLE_MULT))
	FOCUS_ACTIVITE_EVENEMENT_MULT = float(v.get("FOCUS_ACTIVITE_EVENEMENT_MULT", FOCUS_ACTIVITE_EVENEMENT_MULT))
	FOCUS_ACTIVITE_CIBLE_MULT     = float(v.get("FOCUS_ACTIVITE_CIBLE_MULT", FOCUS_ACTIVITE_CIBLE_MULT))

	SORT_COUT_COEFF = max(0, int(v.get("SORT_COUT_COEFF", SORT_COUT_COEFF)))
	# Plancher à 1 : c'est un DIVISEUR (seuil_concentration divise la Volonté par lui).
	CONCENTRATION_VOL_DIV = max(1, int(v.get("CONCENTRATION_VOL_DIV", CONCENTRATION_VOL_DIV)))
	if isinstance(v.get("SORT_VOCATIONS_DEPART"), list):
		SORT_VOCATIONS_DEPART[:] = [str(x) for x in v["SORT_VOCATIONS_DEPART"]]
	MAGIE_ECOLE_COUT_COEFF = max(0, int(v.get("MAGIE_ECOLE_COUT_COEFF", MAGIE_ECOLE_COUT_COEFF)))
	if isinstance(v.get("MAGIE_POLYVALENTE_VOCATIONS"), list):
		MAGIE_POLYVALENTE_VOCATIONS[:] = [str(x) for x in v["MAGIE_POLYVALENTE_VOCATIONS"]]
	COMPETENCE_COUT_COEFF = max(0, int(v.get("COMPETENCE_COUT_COEFF", COMPETENCE_COUT_COEFF)))
	# Charge → magie. Clamps : la franchise reste STRICTEMENT sous 1 (à 1 la mécanique ne
	# s'exprimerait qu'en surcharge, et la division `(1 − franchise)` exploserait) ; la
	# pénalité max et la pente restent ≥ 0 (une charge ne peut pas rendre la magie moins
	# chère) ; la sensibilité par défaut vit dans [0, 1] comme celle d'un doc.
	CHARGE_MAGIE_FRANCHISE = min(0.99, max(0.0, float(
		v.get("CHARGE_MAGIE_FRANCHISE", CHARGE_MAGIE_FRANCHISE))))
	CHARGE_MAGIE_PEN_MAX = max(0.0, float(v.get("CHARGE_MAGIE_PEN_MAX", CHARGE_MAGIE_PEN_MAX)))
	CHARGE_MAGIE_PENTE_SURCHARGE = max(0.0, float(
		v.get("CHARGE_MAGIE_PENTE_SURCHARGE", CHARGE_MAGIE_PENTE_SURCHARGE)))
	CHARGE_MAGIE_PEN_PLAFOND = max(0.0, float(
		v.get("CHARGE_MAGIE_PEN_PLAFOND", CHARGE_MAGIE_PEN_PLAFOND)))
	SENSIBILITE_CHARGE_DEFAUT = min(1.0, max(0.0, float(
		v.get("SENSIBILITE_CHARGE_DEFAUT", SENSIBILITE_CHARGE_DEFAUT))))
	# Plancher à 1.0 : un coefficient d'item plafonné sous 1 interdirait tout artefact
	# « léger mais pesant sur le mana », qui est la moitié de la raison d'être du champ.
	CHARGE_MAGIQUE_COEF_MAX = max(1.0, float(
		v.get("CHARGE_MAGIQUE_COEF_MAX", CHARGE_MAGIQUE_COEF_MAX)))
	# Borné à 99 : à 100 un seul objet annulerait la charge et l'arbitrage disparaîtrait.
	CANALISATION_REDUCTION_MAX = min(99, max(0, int(
		v.get("CANALISATION_REDUCTION_MAX", CANALISATION_REDUCTION_MAX))))
	COMPOSANT_CONSOMME_RENFORT_PCT = max(0, int(
		v.get("COMPOSANT_CONSOMME_RENFORT_PCT", COMPOSANT_CONSOMME_RENFORT_PCT)))
	# Muté EN PLACE (utils/charge_magie lit la table par attribut de module à chaque appel).
	# Les bornes illisibles sont écartées plutôt que de faire tomber le chargement ; une
	# table vide ramène tout au palier de surcharge, ce qui reste lisible.
	if isinstance(v.get("CHARGE_MAGIE_PALIERS"), dict):
		paliers = {}
		for nom, borne in v["CHARGE_MAGIE_PALIERS"].items():
			try:
				paliers[str(nom)] = float(borne)
			except (TypeError, ValueError):
				continue
		CHARGE_MAGIE_PALIERS.clear()
		CHARGE_MAGIE_PALIERS.update(paliers)

	if isinstance(v.get("RECRUTEMENT_OFFRE_PAR_SOUS_CATEGORIE"), dict):
		RECRUTEMENT_OFFRE_PAR_SOUS_CATEGORIE.clear()
		RECRUTEMENT_OFFRE_PAR_SOUS_CATEGORIE.update({
			k: {"nb": int(x.get("nb", 0)), "niveau_max": int(x.get("niveau_max", 0))}
			for k, x in v["RECRUTEMENT_OFFRE_PAR_SOUS_CATEGORIE"].items()
			if isinstance(x, dict)
		})
	RECRUTEMENT_GROUPE_TAILLE_MAX = max(0, int(v.get("RECRUTEMENT_GROUPE_TAILLE_MAX", RECRUTEMENT_GROUPE_TAILLE_MAX)))
	RECRUTEMENT_BOARD_DUREE_SECONDES = int(v.get("RECRUTEMENT_BOARD_DUREE_SECONDES", RECRUTEMENT_BOARD_DUREE_SECONDES))
	RECRUTEMENT_BOARD_DUREE_JITTER = float(v.get("RECRUTEMENT_BOARD_DUREE_JITTER", RECRUTEMENT_BOARD_DUREE_JITTER))
	RECRUTEMENT_PART_BUTIN_MIN = max(0, int(v.get("RECRUTEMENT_PART_BUTIN_MIN", RECRUTEMENT_PART_BUTIN_MIN)))
	RECRUTEMENT_PART_BUTIN_MAX = max(RECRUTEMENT_PART_BUTIN_MIN, int(v.get("RECRUTEMENT_PART_BUTIN_MAX", RECRUTEMENT_PART_BUTIN_MAX)))
	RECRUTEMENT_NIVEAU_POINTS_PAR_NIVEAU = max(0, int(v.get("RECRUTEMENT_NIVEAU_POINTS_PAR_NIVEAU", RECRUTEMENT_NIVEAU_POINTS_PAR_NIVEAU)))
	RECRUTEMENT_CARTE_REQUISE = bool(v.get("RECRUTEMENT_CARTE_REQUISE", RECRUTEMENT_CARTE_REQUISE))
	RECRUTEMENT_CAUTION_CUIVRE = max(0, int(v.get("RECRUTEMENT_CAUTION_CUIVRE", RECRUTEMENT_CAUTION_CUIVRE)))
	RECRUTEMENT_MISSION_COUT_CUIVRE = max(0, int(v.get("RECRUTEMENT_MISSION_COUT_CUIVRE", RECRUTEMENT_MISSION_COUT_CUIVRE)))
	RECRUTEMENT_MISSION_COUT_PAR_NIVEAU = max(0, int(v.get("RECRUTEMENT_MISSION_COUT_PAR_NIVEAU", RECRUTEMENT_MISSION_COUT_PAR_NIVEAU)))
	# Clampé [0, 1] : > 1 rendrait le contrat court plus cher EN BUTIN que l'ordinaire.
	RECRUTEMENT_MISSION_PART_FACTEUR = max(0.0, min(1.0, float(v.get("RECRUTEMENT_MISSION_PART_FACTEUR", RECRUTEMENT_MISSION_PART_FACTEUR))))
	RECRUTEMENT_MISSION_PART_MIN = max(0, int(v.get("RECRUTEMENT_MISSION_PART_MIN", RECRUTEMENT_MISSION_PART_MIN)))
	AFFINITE_INITIALE = int(v.get("AFFINITE_INITIALE", AFFINITE_INITIALE))
	AFFINITE_DELTA_QUETE = int(v.get("AFFINITE_DELTA_QUETE", AFFINITE_DELTA_QUETE))
	AFFINITE_DELTA_VICTOIRE = int(v.get("AFFINITE_DELTA_VICTOIRE", AFFINITE_DELTA_VICTOIRE))
	AFFINITE_DELTA_KO = int(v.get("AFFINITE_DELTA_KO", AFFINITE_DELTA_KO))
	AFFINITE_DELTA_CONGEDIE = int(v.get("AFFINITE_DELTA_CONGEDIE", AFFINITE_DELTA_CONGEDIE))
	AFFINITE_DELTA_CONGEDIE_EN_QUETE = int(v.get("AFFINITE_DELTA_CONGEDIE_EN_QUETE", AFFINITE_DELTA_CONGEDIE_EN_QUETE))
	AFFINITE_DELTA_CONGEDIE_PERMANENT = int(v.get("AFFINITE_DELTA_CONGEDIE_PERMANENT", AFFINITE_DELTA_CONGEDIE_PERMANENT))
	AFFINITE_SEUIL_DEPART = int(v.get("AFFINITE_SEUIL_DEPART", AFFINITE_SEUIL_DEPART))
	AFFINITE_SEUIL_REMISE = int(v.get("AFFINITE_SEUIL_REMISE", AFFINITE_SEUIL_REMISE))
	AFFINITE_SEUIL_ENGAGEMENT = int(v.get("AFFINITE_SEUIL_ENGAGEMENT", AFFINITE_SEUIL_ENGAGEMENT))
	AFFINITE_REDUC_PART = max(1, int(v.get("AFFINITE_REDUC_PART", AFFINITE_REDUC_PART)))

	MONTURE_GROUPE_MAX = max(0, int(v.get("MONTURE_GROUPE_MAX", MONTURE_GROUPE_MAX)))
	# Plancher à 1.0 : un multiplicateur < 1 ferait d'une monture un porteur PIRE
	# qu'un humain de même Force, ce qui n'a aucun sens de jeu.
	MONTURE_CHARGE_MULT_DEFAUT = max(1.0, float(v.get("MONTURE_CHARGE_MULT_DEFAUT", MONTURE_CHARGE_MULT_DEFAUT)))
	MONTURE_PRIX_DEFAUT = max(0, int(v.get("MONTURE_PRIX_DEFAUT", MONTURE_PRIX_DEFAUT)))
	MONTURE_MORT_DEFINITIVE = bool(v.get("MONTURE_MORT_DEFINITIVE", MONTURE_MORT_DEFINITIVE))
	BAGAGE_FERMETURE_H = max(0.0, float(v.get("BAGAGE_FERMETURE_H", BAGAGE_FERMETURE_H)))
	ESCORTE_MORT_DEFINITIVE = bool(v.get("ESCORTE_MORT_DEFINITIVE", ESCORTE_MORT_DEFINITIVE))
	ESCORTE_PROGENITURE_PROBA = float(v.get("ESCORTE_PROGENITURE_PROBA", ESCORTE_PROGENITURE_PROBA))
	ESCORTE_PROGENITURE_RELATION_MIN = int(v.get("ESCORTE_PROGENITURE_RELATION_MIN", ESCORTE_PROGENITURE_RELATION_MIN))
	ESCORTE_GUILDE_PROBA = float(v.get("ESCORTE_GUILDE_PROBA", ESCORTE_GUILDE_PROBA))
	ESCORTE_PROGENITURE_XP = max(0, int(v.get("ESCORTE_PROGENITURE_XP", ESCORTE_PROGENITURE_XP)))
	SECOURS_PROBA = float(v.get("SECOURS_PROBA", SECOURS_PROBA))
	SECOURS_XP = max(0, int(v.get("SECOURS_XP", SECOURS_XP)))
	SECOURS_DELAI_H = max(0, int(v.get("SECOURS_DELAI_H", SECOURS_DELAI_H)))
	# Jamais 0 PV : un protégé retrouvé mort ferait échouer la quête sans un coup porté.
	SECOURS_PV_DEPART = min(1.0, max(0.05, float(v.get("SECOURS_PV_DEPART", SECOURS_PV_DEPART))))
	SECOURS_FENETRE_H = max(1, int(v.get("SECOURS_FENETRE_H", SECOURS_FENETRE_H)))
	SECOURS_NB_MIN = max(1, int(v.get("SECOURS_NB_MIN", SECOURS_NB_MIN)))
	SECOURS_NB_MAX = max(SECOURS_NB_MIN, int(v.get("SECOURS_NB_MAX", SECOURS_NB_MAX)))
	RENOM_SEUIL_CONNU = max(0, int(v.get("RENOM_SEUIL_CONNU", RENOM_SEUIL_CONNU)))
	RENOM_SEUIL_ESTIME = max(0, int(v.get("RENOM_SEUIL_ESTIME", RENOM_SEUIL_ESTIME)))
	RENOM_SEUIL_PROTEGE = max(0, int(v.get("RENOM_SEUIL_PROTEGE", RENOM_SEUIL_PROTEGE)))
	RENOM_SEUIL_FIGURE = max(0, int(v.get("RENOM_SEUIL_FIGURE", RENOM_SEUIL_FIGURE)))
	RENOM_PRIME_PCT = max(0.0, float(v.get("RENOM_PRIME_PCT", RENOM_PRIME_PCT)))
	RENOM_CONFIANCE = max(0, int(v.get("RENOM_CONFIANCE", RENOM_CONFIANCE)))
	RENOM_COURSE_PROBA_PCT = max(0.0, float(v.get("RENOM_COURSE_PROBA_PCT", RENOM_COURSE_PROBA_PCT)))
	RENOM_CARGAISON_PCT = max(0.0, float(v.get("RENOM_CARGAISON_PCT", RENOM_CARGAISON_PCT)))
	RENOM_PRIX_COTE = max(0, int(v.get("RENOM_PRIX_COTE", RENOM_PRIX_COTE)))
	RENOM_REMISE_PCT = max(0.0, float(v.get("RENOM_REMISE_PCT", RENOM_REMISE_PCT)))
	RENOM_RENSEIGNEMENT_COTE = max(0, int(v.get("RENOM_RENSEIGNEMENT_COTE", RENOM_RENSEIGNEMENT_COTE)))
	QUETE_BOARD_RESERVEES = max(0, int(v.get("QUETE_BOARD_RESERVEES", QUETE_BOARD_RESERVEES)))
	QUETE_BOARD_OUVERTES_MIN = max(0, int(v.get("QUETE_BOARD_OUVERTES_MIN", QUETE_BOARD_OUVERTES_MIN)))
	QUETE_ABANDON_RELATION_DELTA = max(0, int(v.get("QUETE_ABANDON_RELATION_DELTA", QUETE_ABANDON_RELATION_DELTA)))
	SECOURS_REFUS_RELATION_DELTA = max(0, int(v.get("SECOURS_REFUS_RELATION_DELTA", SECOURS_REFUS_RELATION_DELTA)))
	SECOURS_RETARD_RELATION_DELTA = max(0, int(v.get("SECOURS_RETARD_RELATION_DELTA", SECOURS_RETARD_RELATION_DELTA)))
	INFLUENCE_MONTANT_1 = float(v.get("INFLUENCE_MONTANT_1", INFLUENCE_MONTANT_1))
	INFLUENCE_MONTANT_2 = float(v.get("INFLUENCE_MONTANT_2", INFLUENCE_MONTANT_2))
	INFLUENCE_MONTANT_3 = float(v.get("INFLUENCE_MONTANT_3", INFLUENCE_MONTANT_3))
	INFLUENCE_DECROISSANCE = min(1.0, max(0.0, float(v.get("INFLUENCE_DECROISSANCE", INFLUENCE_DECROISSANCE))))
	INFLUENCE_RENDEMENT_MIN = min(1.0, max(0.0, float(v.get("INFLUENCE_RENDEMENT_MIN", INFLUENCE_RENDEMENT_MIN))))
	INFLUENCE_BORNE = max(1.0, float(v.get("INFLUENCE_BORNE", INFLUENCE_BORNE)))
	INFLUENCE_SEUIL_CONNU = float(v.get("INFLUENCE_SEUIL_CONNU", INFLUENCE_SEUIL_CONNU))
	INFLUENCE_SEUIL_INTERLOCUTEUR = float(v.get("INFLUENCE_SEUIL_INTERLOCUTEUR", INFLUENCE_SEUIL_INTERLOCUTEUR))
	INFLUENCE_SEUIL_ALLIE = float(v.get("INFLUENCE_SEUIL_ALLIE", INFLUENCE_SEUIL_ALLIE))
	INFLUENCE_SEUIL_RIVAL = float(v.get("INFLUENCE_SEUIL_RIVAL", INFLUENCE_SEUIL_RIVAL))
	INFLUENCE_INDICE_SEUIL = float(v.get("INFLUENCE_INDICE_SEUIL", INFLUENCE_INDICE_SEUIL))
	INFLUENCE_OFFRES_MAX = max(0, int(v.get("INFLUENCE_OFFRES_MAX", INFLUENCE_OFFRES_MAX)))
	INFLUENCE_FAVEUR_REMISE_H = max(0.0, float(v.get("INFLUENCE_FAVEUR_REMISE_H", INFLUENCE_FAVEUR_REMISE_H)))
	INFLUENCE_FAVEUR_REMISE_RELATION = min(100, max(0, int(v.get("INFLUENCE_FAVEUR_REMISE_RELATION", INFLUENCE_FAVEUR_REMISE_RELATION))))
	AUBERGE_NUIT_COUT_CUIVRE = max(0, int(v.get("AUBERGE_NUIT_COUT_CUIVRE", AUBERGE_NUIT_COUT_CUIVRE)))
	# Plancher à 150 ms : en dessous, l'animation de caméra (`--map-anim`) n'a plus le temps
	# de montrer la case avant la suivante.
	TRAVERSEE_PAS_MS = max(150, int(v.get("TRAVERSEE_PAS_MS", TRAVERSEE_PAS_MS)))
	TRAVERSEE_NAVIGATION_TAG = str(v.get("TRAVERSEE_NAVIGATION_TAG", TRAVERSEE_NAVIGATION_TAG))
	TRAVERSEE_NAVIGATION_FACTEUR = min(1.0, max(0.0, float(v.get("TRAVERSEE_NAVIGATION_FACTEUR", TRAVERSEE_NAVIGATION_FACTEUR))))
	ARENE_CUIVRE_PAR_XP = max(0.0, float(v.get("ARENE_CUIVRE_PAR_XP", ARENE_CUIVRE_PAR_XP)))
	ARENE_JEUX_FACTEUR  = max(0.0, float(v.get("ARENE_JEUX_FACTEUR", ARENE_JEUX_FACTEUR)))
	CLIC_PORTEE_MAX = max(0, int(v.get("CLIC_PORTEE_MAX", CLIC_PORTEE_MAX)))   # 0 = toute la carte
	PORTAIL_FENETRE_MINUTES = max(1, int(v.get("PORTAIL_FENETRE_MINUTES", PORTAIL_FENETRE_MINUTES)))
	PORTAIL_SEUILS_OUVERTS = max(1, int(v.get("PORTAIL_SEUILS_OUVERTS", PORTAIL_SEUILS_OUVERTS)))
	CALENDRIER_ORIGINE = int(v.get("CALENDRIER_ORIGINE", CALENDRIER_ORIGINE))
	# Plancher : un jour de Telluris d'au moins 6 minutes réelles (zéro diviserait par zéro).
	CALENDRIER_HEURES_PAR_JOUR = max(0.1, float(v.get("CALENDRIER_HEURES_PAR_JOUR", CALENDRIER_HEURES_PAR_JOUR)))
	# Bornes : ni jour ni nuit ne disparaissent (une nuit nulle ou totale n'aurait plus de transition).
	CYCLE_NUIT_FRACTION = min(0.95, max(0.05, float(v.get("CYCLE_NUIT_FRACTION", CYCLE_NUIT_FRACTION))))
	EVENT_HORIZON_JOURS = max(0, int(v.get("EVENT_HORIZON_JOURS", EVENT_HORIZON_JOURS)))
	EVENT_ROUTES_FACTEUR = min(1.0, max(0.0, float(v.get("EVENT_ROUTES_FACTEUR", EVENT_ROUTES_FACTEUR))))
	EVENT_ROUTES_PAS = max(0, int(v.get("EVENT_ROUTES_PAS", EVENT_ROUTES_PAS)))
	EVENT_AUBERGE_FACTEUR = max(1.0, float(v.get("EVENT_AUBERGE_FACTEUR", EVENT_AUBERGE_FACTEUR)))
	# Planchers : une période nulle diviserait par zéro ; la fenêtre reste dans la période.
	MAREE_PERIODE_S = max(3600, int(v.get("MAREE_PERIODE_S", MAREE_PERIODE_S)))
	MAREE_FENETRE_S = min(MAREE_PERIODE_S, max(60, int(v.get("MAREE_FENETRE_S", MAREE_FENETRE_S))))
	MAREE_REFERENCE_EPOCH = int(v.get("MAREE_REFERENCE_EPOCH", MAREE_REFERENCE_EPOCH))
	# Plancher à 1 : zéro passe rendrait la nuit muette côté marché — les étals ne
	# bougeraient pas d'un pouce, et c'est la moitié de ce qu'on vient y chercher.
	AUBERGE_NUIT_PASSES_ATELIER = max(1, int(v.get("AUBERGE_NUIT_PASSES_ATELIER", AUBERGE_NUIT_PASSES_ATELIER)))
	# Plancher à 60 s : une durée nulle ferait mourir un message avant d'être lu une fois.
	AUBERGE_MESSAGE_DUREE_SECONDES = max(60, int(v.get("AUBERGE_MESSAGE_DUREE_SECONDES", AUBERGE_MESSAGE_DUREE_SECONDES)))
	# Planchers à 1 : une table sans message ni place ne serait pas une table.
	AUBERGE_TABLE_MESSAGES_MAX = max(1, int(v.get("AUBERGE_TABLE_MESSAGES_MAX", AUBERGE_TABLE_MESSAGES_MAX)))
	AUBERGE_TABLES_MAX = max(1, int(v.get("AUBERGE_TABLES_MAX", AUBERGE_TABLES_MAX)))
	AUBERGE_ANNONCE_LONGUEUR_MAX = max(1, int(v.get("AUBERGE_ANNONCE_LONGUEUR_MAX", AUBERGE_ANNONCE_LONGUEUR_MAX)))
	MERCENAIRE_CLAUSES_MAX = max(0, int(v.get("MERCENAIRE_CLAUSES_MAX", MERCENAIRE_CLAUSES_MAX)))
	MERCENAIRE_CLAUSE_LONGUEUR_MAX = max(1, int(v.get("MERCENAIRE_CLAUSE_LONGUEUR_MAX", MERCENAIRE_CLAUSE_LONGUEUR_MAX)))
	# Planchers à 1 : un carnet qui ne retient rien, ou dont les entrées ne peuvent rien
	# contenir, ne serait pas un carnet.
	JOURNAL_LONGUEUR_MAX = max(1, int(v.get("JOURNAL_LONGUEUR_MAX", JOURNAL_LONGUEUR_MAX)))
	JOURNAL_ENTREES_MAX = max(1, int(v.get("JOURNAL_ENTREES_MAX", JOURNAL_ENTREES_MAX)))
	JOURNAL_BESTIAIRE_LIEUX_MAX = max(1, int(v.get("JOURNAL_BESTIAIRE_LIEUX_MAX", JOURNAL_BESTIAIRE_LIEUX_MAX)))
	# Renseignement : planchers à 0 (délai nul = réglage de test), portée planchée à 1 (une
	# portée nulle ferait taire toute recherche), pourcentages et facteurs bornés à [0, 1].
	RENS_DELAI_MINUTES = max(0, int(v.get("RENS_DELAI_MINUTES", RENS_DELAI_MINUTES)))
	RENS_PORTEE_LIEUX = max(1, int(v.get("RENS_PORTEE_LIEUX", RENS_PORTEE_LIEUX)))
	RENS_FAUSSE_PCT = max(0, min(100, int(v.get("RENS_FAUSSE_PCT", RENS_FAUSSE_PCT))))
	RENS_EXACT_FACTEUR = max(0.0, min(1.0, float(v.get("RENS_EXACT_FACTEUR", RENS_EXACT_FACTEUR))))
	RENS_RELATION_POIDS = max(0.0, float(v.get("RENS_RELATION_POIDS", RENS_RELATION_POIDS)))
	RENS_RELATION_MAX = max(0, int(v.get("RENS_RELATION_MAX", RENS_RELATION_MAX)))
	if isinstance(v.get("RENS_COUT_MULT"), dict):
		RENS_COUT_MULT.update({str(k): max(0.0, float(x)) for k, x in v["RENS_COUT_MULT"].items()})
	RENS_BRAS_DE_FER_PV = str(v.get("RENS_BRAS_DE_FER_PV", RENS_BRAS_DE_FER_PV))
	RENS_INFORMATEUR_MULT = max(0.0, float(v.get("RENS_INFORMATEUR_MULT", RENS_INFORMATEUR_MULT)))
	RENS_INFORMATEUR_PROBA = max(0.0, min(1.0, float(v.get("RENS_INFORMATEUR_PROBA", RENS_INFORMATEUR_PROBA))))
	RENS_POURBOIRE_FACTEUR = max(0.0, float(v.get("RENS_POURBOIRE_FACTEUR", RENS_POURBOIRE_FACTEUR)))
	RENS_POURBOIRE_DES = str(v.get("RENS_POURBOIRE_DES", RENS_POURBOIRE_DES))
	RENS_XP_BELLE = max(0, int(v.get("RENS_XP_BELLE", RENS_XP_BELLE)))
	RENS_RECRUE_POURBOIRE = max(0, int(v.get("RENS_RECRUE_POURBOIRE", RENS_RECRUE_POURBOIRE)))
	RENS_RECRUE_ORIGINE_BONUS = int(v.get("RENS_RECRUE_ORIGINE_BONUS", RENS_RECRUE_ORIGINE_BONUS))
	RENS_RECRUE_AFFINITE = max(0, int(v.get("RENS_RECRUE_AFFINITE", RENS_RECRUE_AFFINITE)))
	RENS_DONJON_RAYON_MIN = max(0, int(v.get("RENS_DONJON_RAYON_MIN", RENS_DONJON_RAYON_MIN)))
	RENS_DONJON_TOLERANCE = max(1.0, float(v.get("RENS_DONJON_TOLERANCE", RENS_DONJON_TOLERANCE)))
	# Plancher à 1 : un manuscrit qui ne peut rien contenir ne serait pas un manuscrit ; un
	# coût matière nul rendrait la production des livres gratuite (donc pas rare).
	SCRIPTORIUM_LIVRE_LONGUEUR_MAX = max(1, int(v.get("SCRIPTORIUM_LIVRE_LONGUEUR_MAX", SCRIPTORIUM_LIVRE_LONGUEUR_MAX)))
	SCRIPTORIUM_LIVRE_PAPIER = max(1, int(v.get("SCRIPTORIUM_LIVRE_PAPIER", SCRIPTORIUM_LIVRE_PAPIER)))
	SCRIPTORIUM_LIVRE_ENCRE = max(1, int(v.get("SCRIPTORIUM_LIVRE_ENCRE", SCRIPTORIUM_LIVRE_ENCRE)))
	# Délai à 0 = fabrication immédiate (assumé, c'est le réglage de test) ; la péremption a un
	# plancher d'une seconde, sinon toute commande naîtrait déjà périmée.
	COMMANDE_DELAI_SECONDES = max(0, int(v.get("COMMANDE_DELAI_SECONDES", COMMANDE_DELAI_SECONDES)))
	COMMANDE_PEREMPTION_SECONDES = max(1, int(v.get("COMMANDE_PEREMPTION_SECONDES", COMMANDE_PEREMPTION_SECONDES)))
	COMMANDE_MATIERES_MAX = max(1, int(v.get("COMMANDE_MATIERES_MAX", COMMANDE_MATIERES_MAX)))
	COMMANDE_QUANTITE_MAX = max(1, int(v.get("COMMANDE_QUANTITE_MAX", COMMANDE_QUANTITE_MAX)))
	FABRICATION_PLAFOND_HORS_FAMILLE = max(1.0, float(v.get("FABRICATION_PLAFOND_HORS_FAMILLE", FABRICATION_PLAFOND_HORS_FAMILLE)))
	COMMANDE_FACTEUR_VALEUR_MAX = max(1.0, float(v.get("COMMANDE_FACTEUR_VALEUR_MAX", COMMANDE_FACTEUR_VALEUR_MAX)))
	COMMANDE_FACON_PART = max(0.0, float(v.get("COMMANDE_FACON_PART", COMMANDE_FACON_PART)))
	COMMANDE_COMPLEXITE_PART = max(0.0, float(v.get("COMMANDE_COMPLEXITE_PART", COMMANDE_COMPLEXITE_PART)))
	ACCES_GARDIEN_ACTIF = bool(v.get("ACCES_GARDIEN_ACTIF", ACCES_GARDIEN_ACTIF))
	INDICATEURS_ACTIFS = bool(v.get("INDICATEURS_ACTIFS", INDICATEURS_ACTIFS))

	if isinstance(v.get("BOIS_A_COUPER"), list):
		BOIS_A_COUPER[:] = [str(x) for x in v["BOIS_A_COUPER"]]
	OUTIL_COUPE_BOIS_TAG = str(v.get("OUTIL_COUPE_BOIS_TAG", OUTIL_COUPE_BOIS_TAG))
	COUPE_MAX_PIECES     = int(v.get("COUPE_MAX_PIECES", COUPE_MAX_PIECES))
	CARCASSE_TRANCHANT_TAG = str(v.get("CARCASSE_TRANCHANT_TAG", CARCASSE_TRANCHANT_TAG))
	# Planché à 0 : un seuil négatif rendrait « découpable » tout ce qui pèse quelque chose,
	# alors que le champ `decoupe` reste seul juge en jeu.
	CARCASSE_DECOUPE_POIDS_MIN = max(0.0, float(v.get("CARCASSE_DECOUPE_POIDS_MIN", CARCASSE_DECOUPE_POIDS_MIN)))

	return current_world_variables()


# ── Caractéristiques de base ──────────────────────────────────────────────────

class BaseStats(BaseModel):
	"""Caractéristiques de base saisies à la création / augmentées par XP."""
	v:   int = Field(0, ge=0, description="Vitesse")
	f:   int = Field(0, ge=0, description="Force")
	r:   int = Field(0, ge=0, description="Résistance")
	ag:  int = Field(0, ge=0, description="Agilité")
	vol: int = Field(0, ge=0, description="Volonté")
	int_: int = Field(0, ge=0, alias="int", description="Intelligence")
	cha: int = Field(0, ge=0, description="Charisme")
	ch:  int = Field(0, ge=0, description="Chance")

	model_config = {"populate_by_name": True}


# ── Bonus d'équipement ────────────────────────────────────────────────────────

class EquipmentBonus(BaseModel):
	"""Bonus cumulés de tous les équipements portés."""
	pv:			int = 0	# Bonus PV (objets magiques)
	pm:			int = 0	# Bonus PM
	pa:			int = 0	# Valeur d'armure TOTALE (toutes pièces confondues)
	# Ventilation de ce même total par ZONE DU CORPS, pour la localisation des touches :
	# seuls les PA de la pièce couvrant la zone frappée s'appliquent au coup.
	# ⚠️ INVARIANT : pa == pa_hors_zone + somme(pa_zones) — un PA ne doit jamais
	# disparaître de la ventilation (cf. utils/characters.recompute_equipment_bonus).
	pa_zones:	dict[str, int] = Field(default_factory=dict)
	# PA des pièces qui ne couvrent AUCUNE zone (bouclier, cou, ceinture, anneaux) :
	# elles protègent partout, comme l'armure naturelle.
	pa_hors_zone: int = 0
	malus_depl:	int = 0	# Delta de V des armures (négatif = lourde) — replié dans `buffs`
	cc_bonus:	  int = 0	# Bonus attaque CàC (arme)
	cd_bonus:	  int = 0	# Bonus attaque distance (arme)
	degats_bonus:  int = 0	# Bonus dégâts plat (arme) : +x
	degats_dice:   str = ""   # Dés de dégâts additionnels (arme) : ex "1D4", "1D4+1D6"
	initiative:	int = 0	# Bonus initiative (objets)
	# Bonus de CARACTÉRISTIQUES (champ item `bonus` = {caract: delta}). Agrégé ici puis
	# replié par utils/consommables._sources_de_buffs comme n'importe quel buff : les
	# dérivées en profitent via BaseStats, sans double comptage avec les champs ci-dessus.
	buffs:		 dict[str, int] = Field(default_factory=dict)
	# Détail nommé du même agrégat, pour le tooltip de la fiche : [{nom, icon, buffs}].
	buffs_sources: list[dict] = Field(default_factory=list)
	# Détail nommé des bonus qui pèsent DIRECTEMENT sur une dérivée (PV, PM, PA, précision,
	# initiative, dégâts, régén, esquive, canalisation) : [{nom, icon, <champ>: Δ…}], un
	# objet (ou une panoplie) par entrée — l'infobulle des dérivées (fiche.derivees_detail).
	derivees_sources: list[dict] = Field(default_factory=list)
	# Régénération PERMANENTE conférée par les objets PORTÉS (champ item `effets`, cf.
	# utils/characters.recompute_equipment_bonus). Repliée par
	# utils/consommables._sources_de_buffs comme n'importe quelle source de régén : elle
	# s'ADDITIONNE aux passives, et le non-cumul (max) ne joue qu'entre effets à durée.
	regen_pv:	  int = 0
	regen_pm:	  int = 0
	# Esquive PERMANENTE conférée par les objets portés (même canal `effets`) : malus au
	# seuil de toucher PHYSIQUE des attaques subies. Repliée par consommables.esquive_bonus,
	# qui la lit au PREMIER NIVEAU de l'agrégat — d'où un champ à part, et non une entrée
	# de `buffs` (où `esquive` n'est pas une caractéristique et serait ignorée en silence).
	esquive:	  int = 0
	# Aide à la CANALISATION sous la charge (même canal `effets`, même raison d'être un champ
	# à part qu'`esquive`) : pourcentage retranché à la pénalité de charge magique
	# (utils/charge_magie), plafonné par CANALISATION_REDUCTION_MAX. Une robe de mage ou une
	# ceinture de force allège le mana, elle n'ouvre PAS la limite de portage — `charge_max_of`
	# reste brute (anti-exploit, cf. en-tête de utils/consommables).
	canalisation: int = 0


# ── Stats dérivées calculées ──────────────────────────────────────────────────

class DerivedStats(BaseModel):
	"""Stats calculées — jamais stockées en base, toujours recalculées."""

	# Points de ressources
	pv_max:	int
	pm_max:	int

	# Combat
	initiative:  int
	deplacement: int   # cases par action
	cc:		  int   # compétence corps à corps (arme LÉGÈRE, mains nues, attaque naturelle)
	cd:		  int   # compétence à distance
	pa:		  int   # points d'armure TOTAUX (armure naturelle + toutes les pièces)
	# Localisation des touches : ce qui protège PARTOUT (armure naturelle + bouclier,
	# cou, ceinture) et ce qui ne protège qu'une zone. `pa` reste le total, lu par la
	# fiche, les potentiels et tout snapshot d'avant la feature.
	pa_global:   int = 0
	pa_zones:	dict[str, int] = Field(default_factory=dict)
	pm_def:	  int   # défense magique
	toucher_magique: int   # compétence de lancer de sorts offensifs
	degats_cc:   str   # ex: "1D6+3"
	degats_cd:   str   # ex: "1D4+1"
	# Précision des armes LOURDES / ÉQUILIBRÉES (cf. TYPOLOGIE_CC). Valeurs par défaut :
	# un DerivedStats construit à la main (tests, appelants anciens) reste valide.
	cc_lourde:   int = 0
	cc_equilibree: int = 0

	# Divers
	charge_max:  int   # kg
	xp_cout_niv: int   # coût XP pour monter au prochain niveau

def compute_derived_stats(
	base:	  BaseStats,
	niveau:	int,
	equipment: EquipmentBonus = EquipmentBonus(),
	des_cc:	int = 1,
) -> DerivedStats:
	"""
	Calcule toutes les stats dérivées à partir des stats de base,
	du niveau et de l'équipement.

	`des_cc` = nombre de dés de Force au CORPS À CORPS. **1 pour tout le monde**, sauf
	l'attaque naturelle d'une espèce sans le tag `humanoide` (cf. `build_monster_snapshot`) :
	une bête n'a pas d'arme à équiper, ses crocs sont son armement. ⚠️ Défaut à 1 : aucun
	appelant existant ne change de comportement, et le tir (`degats_cd`) n'est jamais
	concerné — les monstres n'attaquent qu'au contact.
	"""
	# ── PV max ──────────────────────────────────────────────────────
	pv_max = (base.r * 3) + base.f + equipment.pv

	# ── PM max ──────────────────────────────────────────────────────
	pm_max = (base.vol * 2) + (base.int_ * 2) + equipment.pm

	# ── Initiative ──────────────────────────────────────────────────
	initiative = (base.ag + base.v*20) // 3 + equipment.initiative

	# ── Déplacement ─────────────────────────────────────────────────
	# `equipment.malus_depl` n'est PAS soustrait ici : c'est un delta sur V, replié dans
	# equipment.buffs par recompute_equipment_bonus, donc déjà présent dans `base.v` (et
	# pesant aussi sur l'initiative et le cd). Le soustraire une seconde fois le compterait
	# deux fois. Le champ reste exposé à titre informatif (fiche objet, marché).
	deplacement = max(1, base.v)

	# ── Corps à corps ────────────────────────────────────────────────
	# Une précision par TYPOLOGIE d'arme (`TYPOLOGIE_CC`) ; `cc` reste la LÉGÈRE (F + 3Ag),
	# celle des mains nues et des attaques naturelles — la valeur d'avant la typologie.
	cc = precision_typologie(base.f, base.ag, "legere") + equipment.cc_bonus
	cc_lourde = precision_typologie(base.f, base.ag, "lourde") + equipment.cc_bonus
	cc_equilibree = precision_typologie(base.f, base.ag, "equilibree") + equipment.cc_bonus

	# ── À distance ──────────────────────────────────────────────────
	cd = ((3*base.ag) + (base.v *10)) // 4 + equipment.cd_bonus

	# ── Armure ───────────────────────────────────────────────────────
	pa = (base.r // facteur_degats_armure()) + equipment.pa
	# Localisation : l'armure naturelle protège PARTOUT, comme le bouclier et les pièces
	# qui ne couvrent aucune zone. Le reste ne vaut que pour la zone frappée.
	pa_global = (base.r // facteur_degats_armure()) + equipment.pa_hors_zone
	pa_zones = dict(equipment.pa_zones)

	# ── Défense magique ───────────────────────────────────────────────
	pm_def = (base.vol // 2) + (base.int_ // 4)

	# ── Toucher magique ───────────────────────────────────────────────
	# Miroir de cc/cd (bande 0-100, échelle ×10) : Int porte la précision des
	# sorts (3:1), Vol l'appuie. Opposé au pm_def de la cible dans le jet.
	toucher_magique = ((base.int_ * 3) + base.vol) // 4

	# ── Dégâts corps à corps ─────────────────────────────────────────
	# Bonus de puissance F//FACTEUR, miroir exact des PA = R//FACTEUR : deux builds
	# de caractéristiques égales s'annulent, et ce sont les armes (+x / +1DX) qui
	# font la différence de dégâts.
	degats_cc = _format_damage(
		_caract_to_dice_(base.f), base.f // facteur_degats_armure(), equipment,
		base_count=des_cc
	)

	# ── Dégâts à distance ─────────────────────────────────────────────
	# Même logique : la puissance du tir suit l'Ag (Ag//FACTEUR), miroir des PA.
	degats_cd = _format_damage(
		_caract_to_dice_(base.ag), base.ag // facteur_degats_armure(), equipment
	)

	# ── Charge max ────────────────────────────────────────────────────
	charge_max = base.f * 5

	# ── Coût XP niveau suivant ────────────────────────────────────────
	# Aligné sur compute_character_level : passage au niveau n+1 = BASE + n·INCREMENT.
	xp_cout_niv = XP_NIVEAU_BASE + niveau * XP_NIVEAU_INCREMENT

	return DerivedStats(
		pv_max=pv_max,
		pm_max=pm_max,
		initiative=initiative,
		deplacement=deplacement,
		cc=cc,
		cc_lourde=cc_lourde,
		cc_equilibree=cc_equilibree,
		cd=cd,
		pa=pa,
		pa_global=pa_global,
		pa_zones=pa_zones,
		pm_def=pm_def,
		toucher_magique=toucher_magique,
		degats_cc=degats_cc,
		degats_cd=degats_cd,
		charge_max=charge_max,
		xp_cout_niv=xp_cout_niv,
	)

def compute_xp_cost(stat_key: str, from_val: int, to_val: int, race_min: int) -> int:
	"""
	Coût total en XP pour passer `stat_key` de `from_val` à `to_val`.
	Coût marginal de N→N+1 = (N+1 - race_min) × coeff.
	"""
	if to_val <= from_val:
		return 0
	coeff = XP_COEFF.get(stat_key, 1)
	return sum((n + 1 - race_min) * coeff for n in range(from_val, to_val))

def compute_stat_cap(
	stat_key:		   str,
	stats_max:		  dict,
	nb_max_accessibles: int,
	current_stats:	  dict,
	max_bonus:		  dict | None = None,
	max_bonus_used:	 str | None = None,
) -> int:
	"""
	Retourne le plafond effectif d'une stat pour ce personnage.

	- Si la race a un max_bonus et que ce stat est celui utilisé → stats_max + bonus.
	- Si le quota d'accessibilité n'est pas plein → stats_max normal.
	- Sinon → stats_max - 1 (V) ou stats_max - 10 (autres).
	"""
	absolute_max = stats_max.get(stat_key, 0)

	# Bonus racial activé sur cette stat (règle humain)
	if max_bonus_used == stat_key and max_bonus:
		return absolute_max + max_bonus.get(stat_key, 0)

	# Compter les stats déjà au max racial
	nb_at_max = sum(
		1 for k, v in current_stats.items()
		if v >= stats_max.get(k, 0)
	)

	# Cette stat est déjà au max → son plafond reste absolute_max
	if current_stats.get(stat_key, 0) >= absolute_max:
		return absolute_max

	# Quota non atteint → peut monter jusqu'au max racial
	if nb_at_max < nb_max_accessibles:
		return absolute_max

	# Quota plein → sous-plafond
	reduction = _SUB_CAP_REDUCTION.get(stat_key, 10)
	return max(0, absolute_max - reduction)


def compute_character_level(xp_total: int) -> int:
	"""Niveau personnage basé sur l'XP totale. Le passage au niveau n coûte
	XP_NIVEAU_BASE + (n−1)·XP_NIVEAU_INCREMENT."""
	base = int(XP_NIVEAU_BASE)
	inc = int(XP_NIVEAU_INCREMENT)
	if base <= 0:
		return 0
	niveau, seuil = 0, base
	while xp_total > seuil:
		niveau += 1
		seuil += base + niveau * max(0, inc)
	return niveau


def xp_seuil_niveau(niveau: int) -> int:
	"""XP cumulée du seuil d'un niveau (formule fermée de la suite arithmétique) : le
	niveau n est acquis quand xp_total > xp_seuil_niveau(n) ; 0 pour le niveau 0.
	Sert à l'affichage (« Prochain niveau à X XP », barre de progression) — miroir de
	compute_character_level, garder les deux synchro."""
	n = max(0, int(niveau))
	return n * int(XP_NIVEAU_BASE) + max(0, int(XP_NIVEAU_INCREMENT)) * n * (n - 1) // 2


_DICE_RE = re.compile(r"(\d*)D(\d+)", re.IGNORECASE)


def normalize_dice(raw) -> str:
	"""Normalise le champ item `bonus_degats_dice` en notation complète.

	La donnée porte le plus souvent le seul NOMBRE DE FACES (`6` = un dé à 6 faces =
	"1D6") ; une notation déjà complète ("1D6", "2D4+1D6") est acceptée telle quelle.
	Sans cette normalisation, un `6` se retrouverait concaténé en "+6" — c.-à-d. lu comme
	un modificateur plat, à l'affichage comme au jet (roll_dice).
	"""
	if raw is None or raw == "":
		return ""
	if isinstance(raw, bool):
		return ""
	if isinstance(raw, (int, float)):
		faces = int(raw)
		return f"1D{faces}" if faces > 0 else ""
	s = str(raw).strip().upper().replace(" ", "")
	if not s:
		return ""
	if "D" not in s:
		try:
			faces = int(s)
		except ValueError:
			return ""
		return f"1D{faces}" if faces > 0 else ""
	return s


def _format_damage(base_die: int, stat_bonus: int, equipment: EquipmentBonus,
				   base_count: int = 1) -> str:
	"""Assemble la notation de dégâts : dé(s) de base + dés d'arme + modificateur plat.

	- `base_die`	: dé dérivé de la caractéristique (F au CàC, Ag au tir).
	- `base_count`  : COMBIEN de ce dé-là. 1 partout, sauf l'attaque naturelle d'une
	  créature non humanoïde (cf. `MONSTRE_DES_CC_NATURELS`) : ses crocs SONT son arme.
	- `stat_bonus`  : bonus de puissance physique = caract // FACTEUR (miroir des PA).
	- `equipment.degats_dice` : dés additionnels de l'arme (+1DX), concaténables.
	- `equipment.degats_bonus`: modificateur plat de l'arme (+x).

	Les dés de MÊME taille sont regroupés (1D6 + 1D6 → "2D6"), dans l'ordre d'apparition
	(le dé de caract d'abord). Ex : F=24 sans arme → "1D6+1" ; avec une hache +4/+1D6 →
	"2D6+5" ; avec une épée +1/+1D4 → "1D6+1D4+2". Un loup de F=24 → "2D6+1".
	"""
	dice: dict[int, int] = {base_die: max(1, int(base_count or 1))}
	for n, sides in _DICE_RE.findall(equipment.degats_dice or ""):
		sides = int(sides)
		dice[sides] = dice.get(sides, 0) + int(n or "1")

	expr = "+".join(f"{count}D{sides}" for sides, count in dice.items())
	flat = stat_bonus + equipment.degats_bonus
	if flat:
		expr += f"{flat:+d}"
	return expr


def precision_typologie(f: int, ag: int, typologie: str) -> int:
	"""Précision de corps à corps d'une TYPOLOGIE d'arme, sans bonus d'équipement :
	(poids_F·F + poids_Ag·Ag) // 4 d'après `TYPOLOGIE_CC`. Typologie inconnue ⇒ légère."""
	wf, wag = TYPOLOGIE_CC.get(typologie) or TYPOLOGIE_CC["legere"]
	return (wf * int(f or 0) + wag * int(ag or 0)) // 4


def typologie_arme(item: dict) -> str:
	"""Typologie d'un doc d'arme lue dans ses tags : `lourde`, `legere`, sinon `equilibree`."""
	tags = set((item or {}).get("tags") or [])
	if TAG_ARME_LOURDE in tags:
		return "lourde"
	if TAG_ARME_LEGERE in tags:
		return "legere"
	return "equilibree"


# Clé du snapshot qui porte la précision d'une typologie (`cc` = la légère, historique).
CLE_PRECISION_TYPOLOGIE: dict[str, str] = {
	"lourde": "cc_lourde", "equilibree": "cc_equilibree", "legere": "cc",
}


_TERME_DEGATS_RE = re.compile(r"([+-]?)(\d*)D(\d+)|([+-]?\d+)", re.IGNORECASE)


def part_de_force_cc(f: int) -> tuple[str, int]:
	"""Part de la FORCE dans `degats_cc` : `(dé, plat)` — le dé dérivé de F et le bonus
	F // FACTEUR, exactement ce que `compute_derived_stats` y met. Le combat à deux armes la
	retire des coups de la seconde arme (cf. combat.coups_du_profil) : la Force ne frappe
	qu'une fois par attaque."""
	f = int(f or 0)
	return f"1D{_caract_to_dice_(f)}", f // facteur_degats_armure()


def grouper_des(des: str) -> str:
	"""Dés d'une notation regroupés par taille, dans l'ordre : « 1D8+1D6+1D6 » → « 1D8+2D6 »
	(affichage : infobulle des dégâts de la fiche). Vide ⇒ vide."""
	dice: dict[int, int] = {}
	for n, faces in _DICE_RE.findall(des or ""):
		dice[int(faces)] = dice.get(int(faces), 0) + int(n or "1")
	return "+".join(f"{c}D{f}" for f, c in dice.items() if c > 0)


def retirer_des_arme(notation: str, des: str = "", plat: int = 0) -> str:
	"""Retire d'une notation de dégâts les dés et le plat d'UNE arme.

	Sert au combat à deux armes : `degats_cc` additionne les dés et plats de toutes les
	armes portées (`_format_damage`) ; le coup d'une arme en retire ceux de l'AUTRE pour ne
	garder que la F, les objets qui ne sont pas des armes, et ses propres dés. Même format de
	sortie que `_format_damage` (dés groupés par taille, dans l'ordre, plat signé)."""
	dice: dict[int, int] = {}
	flat = 0
	for signe, n, faces, constante in _TERME_DEGATS_RE.findall(notation or ""):
		if faces:
			dice[int(faces)] = dice.get(int(faces), 0) + (-1 if signe == "-" else 1) * int(n or "1")
		elif constante:
			flat += int(constante)
	for n, faces in _DICE_RE.findall(des or ""):
		dice[int(faces)] = dice.get(int(faces), 0) - int(n or "1")
	flat -= int(plat or 0)
	expr = "+".join(f"{c}D{f}" for f, c in dice.items() if c > 0) or "1D4"
	if flat:
		expr += f"{flat:+d}"
	return expr


def _caract_to_dice_(f: int) -> int:
	"""Convertit une caracteristique en valeur de dé standard."""
	if f <= 20:  return 4
	if f <= 30:  return 5
	if f <= 40:  return 6
	if f <= 50:  return 8
	if f <= 60:  return 10
	if f <= 70:  return 12
	if f <= 80:  return 15
	if f <= 90:  return 20
	return 25
