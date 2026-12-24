import random
import time
from fastapi import FastAPI, HTTPException, Depends, APIRouter, Response, Request, Body
from db.config import get_doc, save_doc, find_docs
from models import character_stats
from models.character_stats import compute_character_level, EquipmentBonus, BaseStats, compute_derived_stats, normalize_dice

def get_user_characters(current_user: dict = Body(...)):
	if not current_user:
		return None
	
	db_user = get_doc(current_user["_id"])
	if not db_user:
		return None
	
	# characters :
	selector = {
		"type": "character",
		"user_id": current_user["_id"]
	}
	characters = find_docs(selector)
	# Rang affiché = le MEILLEUR obtenu, toutes cités confondues : `rangs_guilde` est par
	# cité et aucun doc `character:*` ne porte de champ `rang` (celui des `aventurier:*` est
	# le rang d'une RECRUE, autre chose). Même dénormalisation que /play (main.py).
	# ⚠️ Import PARESSEUX : `chasse` → `recrutement` → CE module, un import de tête boucle.
	from utils.chasse import meilleur_rang
	for c in characters:
		c["niveau"] = compute_character_level(c.get("xp_total", 0))
		c["rang"] = meilleur_rang(c.get("rangs_guilde") or {})
	return characters
	
def get_selected_character(current_user: dict = Body(...)):
	if not current_user:
		return None
	user_id = current_user["_id"]
	db_user = get_doc(user_id)
	if not db_user:
		return None
	
	#selected character for current user
	character_id = db_user["selected_character"]
	character = get_doc(character_id)
	
	if not character or not character["user_id"] == user_id:
		return None

	# Agrégat des passives recalé à CHAQUE chargement sur les docs de compétence actuels : une
	# passive rééquilibrée en base s'applique aux personnages qui la connaissent déjà. Import
	# tardif, le module competences dépend (via consommables) de celui-ci. On ne sauve que
	# si l'agrégat a changé, en best-effort.
	from utils.competences import synchroniser_competences_bonus
	if synchroniser_competences_bonus(character, get_doc):
		save_doc(character)

	return character


def marquer_joue(character: dict, now: int | None = None, intervalle: int = 0) -> bool:
	"""Pose `dernier_jeu` (epoch) ; True si le champ a changé, donc à sauver. Ne sauve rien.

	⚠️ À n'appeler que sur un chemin qui sauve déjà le personnage, JAMAIS dans
	`get_selected_character` : les sondages (taverne…) y passent aussi. Ils compteraient comme
	du jeu, et leurs écritures concurrentes feraient échouer les vraies actions en conflit.
	`intervalle` borne la fréquence pour un chemin qui n'écrirait sinon rien (/play)."""
	maintenant = int(now if now is not None else time.time())
	dernier = character.get("dernier_jeu")
	if isinstance(dernier, int) and 0 <= maintenant - dernier < intervalle:
		return False
	character["dernier_jeu"] = maintenant
	return dernier != maintenant

# ── Références d'items (inventaire / sol / slots / butin) ──────────────────────
# Une référence d'item stockée est SOIT une chaîne "item:xxx" (legacy → poids = min
# de l'item), SOIT un objet {"item": "item:xxx", "poids": <nombre>} portant le poids
# propre à l'instance (tiré au loot). Le champ `poids` d'un doc item peut lui-même être
# un nombre fixe OU un tableau [min, max].

def item_ref_id(ref) -> str | None:
	"""ID de l'item depuis une référence (chaîne legacy ou objet {item, poids})."""
	if isinstance(ref, dict):
		return ref.get("item")
	return ref


def poids_bounds(item: dict) -> tuple[float, float]:
	"""(min, max) du poids d'un doc item ; `poids` peut être [min, max] ou un nombre."""
	p = (item or {}).get("poids", 0)
	if isinstance(p, (list, tuple)) and len(p) >= 2:
		return float(p[0] or 0), float(p[1] or 0)
	val = float(p or 0)
	return val, val


def tirer_poids(item: dict, rand_fn=random.random) -> float:
	"""Poids d'INSTANCE tiré uniformément dans les bornes du doc (arrondi au centième, même
	formule que `transport.choisir_cargaison`) ; poids fixe ⇒ ce poids, sans tirage."""
	pmin, pmax = poids_bounds(item)
	if pmax <= pmin:
		return pmin
	return round(pmin + (pmax - pmin) * rand_fn(), 2)


def item_ref_weight(ref) -> float:
	"""Poids effectif d'une référence : poids stocké si {item, poids}, sinon min de l'item."""
	if isinstance(ref, dict) and ref.get("poids") is not None:
		return float(ref.get("poids") or 0)
	item = get_doc(item_ref_id(ref)) if item_ref_id(ref) else None
	return poids_bounds(item)[0]


def item_ref_lieu(ref) -> str | None:
	"""Lieu d'ÉMISSION de l'instance : `lieu_parent` porté par la RÉFÉRENCE, jamais par le doc.
	Une carte de guilde est un objet GÉNÉRIQUE (`item:carte_aventurier`, un seul doc pour tout
	le monde) — c'est l'exemplaire remis qui sait de quelle guilde il vient."""
	if isinstance(ref, dict):
		return ref.get("lieu_parent")
	return None


# ── Nom propre d'un exemplaire (« Crocdeloup ») ─────────────────────────────────
# Le nom choisi par le joueur vit sur la RÉFÉRENCE (`nom_perso`), jamais sur le doc item
# partagé par tout le monde : équiper, poser, transférer déplacent la ref telle quelle, le nom
# suit ; vendre la dissout dans le rayon (stocké par id), le nom disparaît — voulu.
#
# ⚠️ JEU DE CARACTÈRES RESTREINT, et c'est la défense XSS : les noms d'objets sont interpolés
# sans échappement dans des dizaines d'`innerHTML` et d'`onclick` du client, écrits du temps où
# aucun nom n'était saisi par un joueur. Lettres, chiffres, espace, `’ - . ,` ne peuvent rien
# y casser ; `'` droit est converti en `’` (il fermerait une chaîne JS d'un `onclick`).
NOM_PERSO_MAX = 40   # même borne que `recrutement.nettoyer_nom_compagnie`
_NOM_PERSO_PONCTUATION = frozenset("’-.,")


def nettoyer_nom_objet(brut) -> str:
	"""Nom d'exemplaire assaini : caractères hors liste retirés, blancs écrasés, borné à
	`NOM_PERSO_MAX`. "" si rien d'affichable ne reste (l'endpoint en fait un 422)."""
	texte = "" if brut is None else str(brut).replace("'", "’")
	garde = "".join(c if (c.isalnum() or c in _NOM_PERSO_PONCTUATION) else " "
					for c in texte if c.isalnum() or c in _NOM_PERSO_PONCTUATION or c.isspace())
	return " ".join(garde.split())[:NOM_PERSO_MAX].strip()


def renommer_ref(ref, nom: str, poids=None) -> dict:
	"""La référence renommée (mutée si dict, convertie si chaîne legacy). `nom` DÉJÀ nettoyé ;
	vide ⇒ `nom_perso` retiré, l'objet reprend son nom d'origine.

	`poids` sert à la conversion d'une chaîne : il FIGE le poids effectif de l'exemplaire
	(`item_ref_weight`), sans quoi la charge portée bougerait au renommage. Pur, sans DB."""
	if not isinstance(ref, dict):
		ref = {"item": ref} if poids is None else {"item": ref, "poids": poids}
	if nom:
		ref["nom_perso"] = nom
	else:
		ref.pop("nom_perso", None)
	return ref


# ── Objet GARDÉ (🔒, « ne pas vendre ») ──────────────────────────────────────────
# Choix du joueur sur UN exemplaire, porté par la RÉFÉRENCE comme `nom_perso` : il suit l'objet
# partout (sac, compagnon, contenant). Effet : le marchand ne le voit plus comme vendable — ni
# « Vendre » ni « Marchander » au panneau, refus serveur (`/sell_item`, `/marchander`). Rien
# d'autre ne le lit : un objet gardé s'équipe, se pose, se transmet comme avant.
CLE_GARDE = "garde"


def ref_gardee(ref) -> bool:
	return isinstance(ref, dict) and ref.get(CLE_GARDE) is True


def garder_ref(ref, garde: bool, poids=None) -> dict:
	"""La référence gardée ou rendue vendable (mutée si dict, convertie si chaîne legacy ; `poids`
	fige le poids effectif à la conversion, comme `renommer_ref`). Pur, sans DB."""
	if not isinstance(ref, dict):
		ref = {"item": ref} if poids is None else {"item": ref, "poids": poids}
	if garde:
		ref[CLE_GARDE] = True
	else:
		ref.pop(CLE_GARDE, None)
	return ref


def item_label(nom: str, lieu_doc: dict | None) -> str:
	"""« Carte d'aventurier (Auxerre) » — le nom du doc, suffixé du lieu de l'instance."""
	label = (lieu_doc or {}).get("label") or (lieu_doc or {}).get("nom")
	return f"{nom} ({label})" if label else nom


def lieu_label(lieu_doc: dict | None, lieu_id: str = "") -> str:
	"""« L'Athanor » — le nom AFFICHABLE d'un lieu, jamais `lieu:athanor`.

	Pendant de `item_label` pour les lieux, et **source unique** : le nom d'un lieu part
	dans les libellés de quêtes, les placeholders de dialogue, l'onglet 🤝 et le guidage 🧭.
	La formule était recopiée à sept endroits, dont un l'a oubliée (le type `escorte` de
	`quetes._cible_nom`, qui rendait l'identifiant brut au joueur).

	⚠️ Les docs `lieu:*` portent **`label` et lui seul** (90 sur 90 dans le dump, aucun `nom`,
	aucune `description`) : le repli sur `nom` ne sert qu'aux docs d'un autre type qu'on
	passerait ici. Dernier repli = le **slug** de l'id, jamais l'id entier — un identifiant
	affiché est un défaut, un slug reste lisible.

	⚠️ Prend le **DOC**, pas l'id : les `lieu:*` sont les plus gros documents du jeu et sont
	EXCLUS du cache de requête (ils portent un état de partie). Tout appelant tient déjà le
	doc ; `lieu_id` ne sert qu'à nommer le repli quand la lecture n'a rien rendu.
	"""
	doc = lieu_doc or {}
	return (doc.get("label") or doc.get("nom")
			or (doc.get("_id") or lieu_id or "").split(":", 1)[-1])


# ---------------------------------------------------------------------------
# Salles gardées déjà nettoyées — « ce combat-là a été gagné »
# ---------------------------------------------------------------------------
# `character["battle_maps_gagnees"]` = ids des salles dont le joueur a remporté le combat
# d'entrée. Champ absent ⇒ comportement d'avant à la lettre, AUCUNE migration.
#
# ⚠️ Ce qu'on y note est la SALLE GARDÉE (la porte franchie), jamais le `battle_map_id` du
# doc combat. Une salle de donjon reste un lieu `battle_map` ordinaire, donc TIRABLE COMME
# DÉCOR par `combat.select_battle_map` : `lieu:grotte_en_foret` porte les tags
# `chemin/foret/bois`, si bien que la moindre escarmouche en forêt autour d'Auxerre peut s'y
# dérouler. Marquer d'après le décor ferait « gagner » un combat de donjon qui n'a jamais eu
# lieu — et refermerait sa porte pendant qu'une barrière conditionnée dessus s'ouvrirait.
# C'est `routers/pnj._declencher_combat_donjon` qui timbre `combat_doc["salle_gardee"]` :
# lui seul sait qu'on est entré PAR une porte.
#
# ⚠️ Ici et pas dans `utils/combat.py` : `utils/acces.py` doit LIRE ce champ et ne peut pas
# importer le combat (cycle `combat` → `lieux` → `acces`). Les deux importent déjà ce
# module-ci, qui est celui des helpers de document personnage.

def victoire_acquise(character: dict, lieu_id: str) -> bool:
	"""Le joueur a-t-il déjà remporté le combat d'entrée de cette salle gardée ?"""
	if not lieu_id:
		return False
	return lieu_id in ((character or {}).get("battle_maps_gagnees") or [])


def noter_victoire(character: dict, lieu_id: str) -> bool:
	"""Enregistre la victoire sur une salle gardée (mute sans sauver — l'appelant persiste).
	Renvoie True si le champ a changé. Dédoublonné, donc idempotent : rejouer la
	finalisation d'un combat ne l'allonge pas."""
	if character is None or not lieu_id:
		return False
	gagnees = character.setdefault("battle_maps_gagnees", [])
	if lieu_id in gagnees:
		return False
	gagnees.append(lieu_id)
	return True


# Gardien qui reprend son poste (Auteur, 11/12/2026 — l'Hekla et le Paradis) : vaincu, il quitte
# son poste ; il le reprend à la VISITE SUIVANTE de ce personnage dans le lieu où il se tient.
# `character["gardes_levees"] = {salle_id: {"lieu": lieu_id, "passage": n}}` : le compte de
# passages (`pnj.compter_passage`) de ce lieu au moment de la victoire. Écrit à CHAQUE victoire
# (une revanche le fait repartir jusqu'à la visite suivante). Champ absent ⇒ rien (aucune
# migration) : une victoire d'avant ce champ compte comme ancienne, le gardien est à son poste.

def noter_garde_levee(character: dict, salle_id: str, lieu_id: str) -> bool:
	"""Note qu'on a vaincu le gardien de `salle_id` pendant le passage COURANT dans `lieu_id`
	(mute sans sauver — l'appelant persiste). False si un argument manque."""
	if character is None or not salle_id or not lieu_id:
		return False
	passages = character.get("passages")
	n = passages.get(lieu_id) if isinstance(passages, dict) else 0
	n = n if isinstance(n, int) and not isinstance(n, bool) else 0
	gardes = character.get("gardes_levees")
	if not isinstance(gardes, dict):
		gardes = {}
	gardes[salle_id] = {"lieu": lieu_id, "passage": n}
	character["gardes_levees"] = gardes
	return True


def gardien_a_son_poste(character: dict, salle_id: str) -> bool:
	"""Le gardien de cette salle gardée tient-il son poste pour ce personnage ? Oui s'il n'a
	jamais été vaincu, ou si le personnage est ressorti puis revenu dans son lieu depuis sa
	dernière défaite. Une entrée illisible ou absente ⇒ à son poste (fail-open voulu : le pire
	est un défi facultatif de plus, jamais un passage fermé — celui-ci se lit sur
	`victoire_acquise`, que rien ici ne touche)."""
	if not salle_id or not victoire_acquise(character, salle_id):
		return True
	entree = ((character or {}).get("gardes_levees") or {}).get(salle_id)
	if not isinstance(entree, dict):
		return True
	lieu_id, n = entree.get("lieu"), entree.get("passage")
	if not lieu_id or not isinstance(n, int) or isinstance(n, bool):
		return True
	courant = ((character or {}).get("passages") or {}).get(lieu_id)
	courant = courant if isinstance(courant, int) and not isinstance(courant, bool) else 0
	return courant > n


def resolve_item_ref(ref):
	"""Référence → doc item complet, avec `poids` écrasé par le poids effectif de
	l'instance (nombre) et `_id`/`item` conservés. None si l'item n'existe plus.

	Chokepoint d'affichage : tout ce que voit le client (sac, sol, paperdoll, fiche objet,
	marché, combat, butin) passe par ici et n'affiche que `nom` — c'est donc le seul endroit
	où le lieu d'émission d'une instance devient visible."""
	item_id = item_ref_id(ref)
	if not item_id:
		return None
	doc = get_doc(item_id)
	if not doc:
		return None
	doc = dict(doc)
	doc["poids"] = item_ref_weight(ref)
	doc["item"] = item_id
	# Un grimoire n'a pas d'école propre : elle vit sur les sorts qu'il enseigne. Résolue
	# ICI et pas côté client, qui ne connaît que les sorts qu'il peut apprendre — soit
	# précisément PAS ceux d'une école qui lui est fermée, là où l'information est la plus
	# utile. Import tardif : utils.sorts dépend de ce module. Ne coûte des lectures qu'aux
	# grimoires, les autres items ne paient que le test de sous-catégorie.
	from utils.sorts import est_grimoire, ecoles_de_grimoire
	if est_grimoire(doc):
		doc["magies"] = ecoles_de_grimoire(doc, get_doc, get_doc("rules:vocations"))
	# Pouvoirs accordés par l'objet porté (utils/pouvoirs_objets) : nommés ici, l'item n'en
	# connaît que les ids. Import tardif : ce module dépend de `characters`.
	if doc.get("competences"):
		from utils import pouvoirs_objets
		doc["pouvoirs"] = pouvoirs_objets.pouvoirs_de(doc, get_doc)
	# Manuscrit personnel (utils/scriptorium.py) : le texte du joueur vit sur la RÉFÉRENCE,
	# jamais sur le doc générique — zéro lecture DB de plus, tout est déjà sur `ref`. Import
	# tardif : ce module dépend de `characters` (item_sous_categorie, lieu_label).
	from utils import scriptorium
	if item_sous_categorie(doc) == scriptorium.SOUS_CATEGORIE_LIVRE_ECRIT and isinstance(ref, dict) and ref.get("texte"):
		doc["description"] = ref.get("texte") or doc.get("description")
		doc["nom"] = scriptorium.titre_livre(doc.get("nom") or item_id, ref)
	# Images d'un livre (utils/livres_images.py) : planche déposée à la racine de
	# `resources/livres`, illustrations du sous-dossier nommé comme l'item — relues ici, à la
	# lecture, pour que déposer un fichier suffise. Les autres objets ne paient qu'un test.
	if doc.get("categorie") == "livre":
		from utils import livres_images
		if (images := livres_images.images_de(doc)):
			doc["images"] = images
	# Note de renseignement (utils/renseignement.py) : la piste vit sur la RÉFÉRENCE.
	from utils import renseignement
	if renseignement.est_note(ref):
		doc["description"] = ref["piste"].get("texte") or doc.get("description")
		doc["nom"] = renseignement.titre_note(doc.get("nom") or item_id, ref)
		doc["note_renseignement"] = True
	# Contenant (utils/contenants.py) : capacité, charge et nombre d'objets rangés sur
	# CETTE référence ; masqués hors marée. Import tardif : contenants dépend de ce module.
	if doc.get("contenant"):
		import time
		from utils import contenants
		if (bloc := contenants.resume(ref, doc, int(time.time()))):
			doc["contenant"] = bloc
	if (lieu_id := item_ref_lieu(ref)):
		doc["lieu_parent"] = lieu_id
		doc["nom"] = item_label(doc.get("nom") or item_id, get_doc(lieu_id))
	# Trophée signé du chasseur (utils/chasse_signee) : la ligne vit sur la RÉFÉRENCE.
	if isinstance(ref, dict) and isinstance(ref.get("chasse"), dict):
		from utils.chasse_signee import libelle
		doc["chasse"] = libelle(ref["chasse"])
	# Nom choisi par le joueur : EN DERNIER, il l'emporte sur tout libellé calculé. Le nom
	# qu'il remplace part en `nom_origine`, que seule la fiche objet affiche en sous-titre.
	if isinstance(ref, dict) and ref.get("nom_perso"):
		doc["nom_origine"] = doc.get("nom") or item_id
		doc["nom"] = ref["nom_perso"]
	return doc


# ── Zones du corps et emplacements qui les couvrent ──────────────────────────────
# Table de correspondance de la LOCALISATION DES TOUCHES : le d100 rend une zone
# (cf. character_stats.LOCALISATION_TOUCHES), on cherche ici quelle pièce la protège.
#
# ⚠️ « bras » est le slot `mains` — ce n'est pas une erreur : la silhouette du paperdoll
# libelle déjà cet emplacement « Bras » (play_town_telluris.html), et ce sont bien les
# gantelets qui couvrent les avant-bras.
# Tout emplacement ABSENT de cette table protège PARTOUT (cf. `pa_hors_zone`) : le
# bouclier de la main gauche intercepte où que porte le coup, le collier et la ceinture
# ne couvrent aucune zone identifiable. Les armes (main_droite) n'ont normalement pas de
# `bonus_pa`, sauf les dagues de parade — traitées comme un bouclier, ce qui est juste.
ZONE_SLOT = {
	"tete": "tete", "epaules": "epaules", "torse": "torse",
	"bras": "mains", "jambes": "jambes", "pieds": "pieds",
}
SLOT_ZONE = {slot: zone for zone, slot in ZONE_SLOT.items()}


# Catégories dont le champ `effets` est consommé AILLEURS et ne doit donc jamais être
# replié dans le bonus d'équipement : `consommable` (effet de la potion, appliqué à
# l'ingestion) et `arme` (effet du coup, appliqué à la CIBLE — cf. utils/sorts.effets_d_arme).
# ⚠️ Exception : une ARME dont `effets` n'a PAS de `duree` n'a aucun effet de coup
# (`sorts.part_durative` est faux) — son bloc est alors celui d'une pièce portée
# (`arme_effets_portes`) : la baguette qui régénère les PM de son porteur.
CATEGORIES_EFFETS_A_L_USAGE = ("arme", "consommable")


def arme_effets_portes(item: dict) -> bool:
	"""Vrai si le bloc `effets` de cette ARME se lit comme celui d'une pièce PORTÉE
	(`regen_*`, `esquive`, `canalisation` au porteur) : aucune `duree`, donc aucun effet de
	coup à poser sur la cible. Avec une `duree`, le bloc reste l'effet du coup (bolas,
	poison) et ne touche jamais le porteur."""
	effets = (item or {}).get("effets")
	if str((item or {}).get("categorie") or "") != "arme" or not isinstance(effets, dict):
		return False
	return _effet_int(effets.get("duree")) <= 0


def _effet_int(val) -> int:
	"""Entier tolérant, miroir local de `consommables._as_int` — que ce module ne peut pas
	importer : `utils.consommables` dépend de lui."""
	try:
		return int(val or 0)
	except (TypeError, ValueError):
		return 0


def recompute_equipment_bonus(slots: dict) -> EquipmentBonus:
	"""Cumule les bonus des items équipés en relisant chaque doc depuis CouchDB.

	`slots` = dict {slot_name: ref|None} où ref est une chaîne id OU un objet
	{item, poids}. Les valeurs sont relues à chaque appel (`get_doc`) pour que toute
	modif d'un item en base soit reflétée sans ré-équiper. Partagé par /play (fiche),
	le snapshot de combat et equip/unequip — jamais servi depuis un cache.

	⚠️ Itère sur `.items()` et non `.values()` : le NOM du slot est nécessaire pour
	ventiler les PA par zone du corps (localisation des touches). Invariant tenu ici et
	épinglé par les tests : `pa == pa_hors_zone + somme(pa_zones)`.
	"""
	bonus = EquipmentBonus()
	vitesses = []  # [(bonus V > 0, source)] — non cumulatifs, cf. _appliquer_vitesse_max
	pieces_panoplies: dict[str, set] = {}  # {panoplie: {item_id}} — cf. panoplies_actives
	for slot, ref in slots.items():
		item_id = item_ref_id(ref)
		if not item_id:
			continue
		item = get_doc(item_id)
		if not item:
			continue
		_cumuler_item(bonus, item, item_id, slot, vitesses)
		panoplie = item.get("panoplie")
		if isinstance(panoplie, str) and panoplie:
			pieces_panoplies.setdefault(panoplie, set()).add(item_id)
	for source in panoplies_actives(pieces_panoplies):
		_cumuler_item(bonus, source, source["_id"], None, vitesses)
	_appliquer_vitesse_max(bonus, vitesses)
	return bonus


def panoplies_actives(pieces: dict, rules: dict | None = None) -> list:
	"""Bonus de PANOPLIE d'espèce (`docs/conception_trophees_legendaires.md` § 6), calculé à
	la lecture, jamais stocké. `pieces` = {panoplie: {ids d'items distincts équipés}} (champ
	item `panoplie`) ; `rules` = doc `rules:panoplies` (relu si absent) :
	`{"panoplies": {id: {"nom", "icon", "seuils": {"2": {bonus d'item…}, "3": {…}}}}}`.
	Seul le PLUS HAUT seuil atteint s'applique (les seuils ne se cumulent pas : le 3 inclut
	le 2). Rend une liste de pseudo-items `{_id, nom, icon, bonus_*…}` que
	`recompute_equipment_bonus` cumule comme un objet porté sans slot (PA hors zone)."""
	if not pieces:
		return []
	if rules is None:
		rules = get_doc("rules:panoplies") or {}
	table = (rules or {}).get("panoplies") or {}
	out = []
	for pid in sorted(pieces):
		decl = table.get(pid)
		if not isinstance(decl, dict):
			continue
		n = len(pieces[pid])
		atteints = []
		for seuil, modifs in (decl.get("seuils") or {}).items():
			try:
				k = int(seuil)
			except (TypeError, ValueError):
				continue
			if 1 < k <= n and isinstance(modifs, dict):
				atteints.append((k, modifs))
		if not atteints:
			continue
		k, modifs = max(atteints, key=lambda e: e[0])
		champs = {c: v for c, v in modifs.items() if c in CLES_PANOPLIE}
		out.append({**champs, "_id": f"panoplie:{pid}", "categorie": "panoplie",
					"nom": f"{decl.get('nom') or pid} ({k} pièces)", "icon": decl.get("icon") or "🛡"})
	return out


# Ce qu'un seuil de panoplie peut apporter : les champs de bonus d'un objet porté, rien d'autre.
CLES_PANOPLIE = ("bonus_pa", "bonus_pv", "bonus_pm", "bonus_cc", "bonus_cd", "bonus_degats",
				 "bonus_initiative", "bonus", "effets")


def _cumuler_item(bonus: EquipmentBonus, item: dict, item_id: str, slot, vitesses: list) -> None:
	"""Ajoute à `bonus` ce qu'apporte UN objet porté (`slot` None : hors zone du corps)."""
	pa_item = item.get("bonus_pa", 0) or 0
	bonus.pa += pa_item
	if pa_item:
		zone = SLOT_ZONE.get(str(slot))
		if zone:
			bonus.pa_zones[zone] = bonus.pa_zones.get(zone, 0) + pa_item
		else:
			bonus.pa_hors_zone += pa_item
	bonus.pv           += item.get("bonus_pv", 0)
	bonus.pm           += item.get("bonus_pm", 0)
	bonus.malus_depl   += item.get("bonus_malus_depl", 0)
	bonus.cc_bonus     += item.get("bonus_cc", 0)
	bonus.cd_bonus     += item.get("bonus_cd", 0)
	bonus.degats_bonus += item.get("bonus_degats", 0)
	# `bonus_degats_dice` porte le NOMBRE DE FACES en base (6 = 1D6) — normalisé ici,
	# sinon il serait concaténé en "+6", c.-à-d. lu comme un modificateur plat.
	dice = normalize_dice(item.get("bonus_degats_dice"))
	if dice:
		bonus.degats_dice = f"{bonus.degats_dice}+{dice}" if bonus.degats_dice else dice
	bonus.initiative   += item.get("bonus_initiative", 0)

	# Buffs de caractéristiques portés par l'objet : le champ `bonus` = {caract: delta},
	# PLUS `bonus_malus_depl`, qui est lui aussi un delta sur V (données : -1, -2 pour les
	# armures lourdes) et se cumule donc naturellement avec un éventuel `bonus.V`.
	# ⚠️ V POSITIF NON CUMULATIF entre objets : seul le plus fort bonus de Vitesse compte
	# (`_appliquer_vitesse_max`, après la boucle). Les malus de V, eux, s'additionnent.
	buffs = {}
	for caract, delta in (item.get("bonus") or {}).items():
		try:
			delta = int(delta)
		except (TypeError, ValueError):
			continue
		if delta:
			buffs[str(caract)] = buffs.get(str(caract), 0) + delta
	try:
		malus_v = int(item.get("bonus_malus_depl", 0) or 0)
	except (TypeError, ValueError):
		malus_v = 0
	v_bonus = max(0, buffs.get(CARACT_VITESSE, 0))
	v_malus = min(0, buffs.get(CARACT_VITESSE, 0)) + malus_v
	buffs.pop(CARACT_VITESSE, None)
	if v_malus:
		buffs[CARACT_VITESSE] = v_malus
	if buffs or v_bonus:
		for caract, delta in buffs.items():
			bonus.buffs[caract] = bonus.buffs.get(caract, 0) + delta
		source = {
			"nom":   item.get("nom", item_id),
			"icon":  item.get("icon", "⚔"),
			"buffs": buffs,
		}
		if v_bonus:
			vitesses.append((v_bonus, source))
		bonus.buffs_sources.append(source)

	# Régén, esquive et aide à la canalisation conférées par l'objet PORTÉ (focus
	# magique, talisman, robe de mage…) : tant qu'il est équipé, elles jouent en
	# permanence — à chaque tour de monde comme de combat pour la régén, à chaque
	# attaque physique subie pour l'esquive, à chaque sort lancé pour la canalisation.
	# ⚠️ Elles se déclarent dans `effets`, JAMAIS dans `bonus` : ce dernier ne porte que
	# des CARACTÉRISTIQUES, et `caracts_avec_buffs` écarte toute clé absente de
	# `caracteristiques_current` — un `bonus:{esquive:3}` serait silencieusement inerte.
	# ⚠️ Le champ `effets` a DÉJÀ deux autres sens, qu'il ne faut pas rejouer ici :
	# sur un `consommable` c'est l'effet de la potion (utils/consommables), sur une
	# `arme` c'est l'effet porté par le coup, dont la cible par DÉFAUT est l'ENNEMI
	# (utils/sorts.effets_d_arme) — replier les bolas ici donnerait à leur porteur un
	# −2 en V permanent. D'où la liste d'exclusion, et elle seule.
	if (str(item.get("categorie") or "") not in CATEGORIES_EFFETS_A_L_USAGE
			or arme_effets_portes(item)):
		effets_portes = item.get("effets") or {}
		bonus.regen_pv += _effet_int(effets_portes.get("regen_pv"))
		bonus.regen_pm += _effet_int(effets_portes.get("regen_pm"))
		bonus.esquive  += _effet_int(effets_portes.get("esquive"))
		bonus.canalisation += _effet_int(effets_portes.get("canalisation"))
	else:
		effets_portes = {}

	# Infobulle des dérivées : ce que CET objet apporte directement à une dérivée, nommé.
	propres = {
		"pv": item.get("bonus_pv", 0), "pm": item.get("bonus_pm", 0), "pa": pa_item,
		"cc": item.get("bonus_cc", 0), "cd": item.get("bonus_cd", 0),
		"initiative": item.get("bonus_initiative", 0), "degats": item.get("bonus_degats", 0),
		"degats_dice": dice,
		"regen_pv": _effet_int(effets_portes.get("regen_pv")),
		"regen_pm": _effet_int(effets_portes.get("regen_pm")),
		"esquive": _effet_int(effets_portes.get("esquive")),
		"canalisation": _effet_int(effets_portes.get("canalisation")),
	}
	propres = {k: v for k, v in propres.items() if v}
	if propres:
		bonus.derivees_sources.append(
			{"nom": item.get("nom", item_id), "icon": item.get("icon", "⚔"), **propres})


# Code de la Vitesse dans `bonus` / `caracteristiques_current`.
CARACT_VITESSE = "V"


def _appliquer_vitesse_max(bonus: EquipmentBonus, vitesses: list) -> None:
	"""Non-cumul des bonus de Vitesse portés : parmi `vitesses` = [(bonus_v > 0, source)],
	seul le PLUS FORT s'ajoute à `bonus.buffs["V"]` (ex æquo : le premier slot gagne). Les
	autres restent nommés dans leur source sous `domines` — `consommables.caracts_detail`
	les liste INACTIFS, comme un effet à durée dominé. La source retenue porte son bonus dans
	`buffs` (net de son propre malus éventuel), si bien que la somme des sources = le total.
	Mute `bonus` en place."""
	if not vitesses:
		return
	v_max, gagnante = max(vitesses, key=lambda e: e[0])  # max garde le PREMIER ex æquo
	net = bonus.buffs.get(CARACT_VITESSE, 0) + v_max
	if net:
		bonus.buffs[CARACT_VITESSE] = net
	else:
		bonus.buffs.pop(CARACT_VITESSE, None)
	propre = gagnante["buffs"].get(CARACT_VITESSE, 0) + v_max
	if propre:
		gagnante["buffs"][CARACT_VITESSE] = propre
	else:
		gagnante["buffs"].pop(CARACT_VITESSE, None)
	for v, source in vitesses:
		if source is not gagnante:
			source["domines"] = {CARACT_VITESSE: v}
	# Une source sans plus aucun buff n'est gardée que si elle porte un bonus dominé.
	bonus.buffs_sources[:] = [s for s in bonus.buffs_sources if s["buffs"] or s.get("domines")]


def sync_equipment_bonus(character: dict) -> EquipmentBonus:
	"""Recalcule le bonus d'équipement depuis les slots ET le dénormalise dans
	character["equipment_bonus"] (mute en place, NE SAUVEGARDE PAS).

	À appeler AVANT tout caracts_avec_buffs / compute_derived_stats : c'est ce champ
	dénormalisé que lit utils/consommables._sources_de_buffs pour replier les buffs de
	caractéristiques de l'équipement. Miroir de competences.recompute_competences_bonus.
	"""
	bonus = recompute_equipment_bonus(character.get("slots", {}))
	character["equipment_bonus"] = bonus.model_dump()
	return bonus


def carried_weight(character: dict) -> float:
	"""Poids total porté = somme des poids effectifs des références de l'inventaire ET
	des items équipés (slots). Une référence chaîne (legacy) vaut le min de l'item ;
	une référence {item, poids} vaut son poids d'instance.

	Sert à la contrainte de charge (charge_max) et au malus de déplacement en combat.
	"""
	refs = list(character.get("inventaire", []))
	refs += [v for v in (character.get("slots") or {}).values() if v]
	return sum(item_ref_weight(r) for r in refs)


def charge_max_of(character: dict) -> int:
	"""Charge maximale portable du personnage (kg).

	Dérivée autoritative `F*5` via `compute_derived_stats` (indépendante du niveau et
	de l'équipement). Sert à la contrainte de charge en exploration comme en combat.
	"""
	stats = character.get("caracteristiques_current", {})
	base = BaseStats(
		v=stats.get("V", 0), f=stats.get("F", 0), r=stats.get("R", 0),
		ag=stats.get("Ag", 0), vol=stats.get("Vol", 0), int_=stats.get("Int", 0),
		cha=stats.get("Cha", 0), ch=stats.get("Ch", 0),
	)
	return compute_derived_stats(base, niveau=0).charge_max


def restriction_satisfaite(restriction: dict | None, caracs: dict) -> tuple[bool, dict]:
	"""Vérifie les minimums de caractéristiques d'une arme (champ item `restriction`).

	`restriction` = {caract: min, …} (ex. {"F": 30, "Ag": 25}). Sémantique **ET** :
	toutes les caract listées doivent atteindre leur minimum. `caracs` = dict des
	caractéristiques courantes du personnage (`caracteristiques_current`).

	Retourne (ok, manque) où `manque` = {caract: min} des entrées non satisfaites
	(vide si ok). Une restriction absente/vide est toujours satisfaite. Helper pur
	(sans DB) → partagé par l'équipement et testable.
	"""
	if not restriction or not isinstance(restriction, dict):
		return True, {}
	manque = {}
	for caract, mini in restriction.items():
		try:
			seuil = int(mini)
		except (TypeError, ValueError):
			continue
		if int((caracs or {}).get(caract, 0) or 0) < seuil:
			manque[caract] = seuil
	return (not manque), manque


_MAINS = ("main_droite", "main_gauche")


def autre_main(slot: str) -> str:
	"""L'autre emplacement de main, pour un slot qui EST une main (appelant garde)."""
	return "main_gauche" if slot == "main_droite" else "main_droite"


def main_occupee_par_deux_mains(slots: dict, resolve_item_fn, slot: str) -> dict | None:
	"""Doc de l'arme à deux mains qui bloque `slot` (portée par l'AUTRE main), ou None
	si `slot` n'est pas une main, l'autre main est vide, ou son occupant n'est pas
	`deux_mains`. `resolve_item_fn(ref) -> dict|None` résout une référence en doc item
	(DB injectée par l'appelant : `lambda ref: get_doc(item_ref_id(ref))`). Helper pur
	(sans DB) → partagé par l'équipement et testable, même précédent que
	`restriction_satisfaite`."""
	if slot not in _MAINS:
		return None
	autre_ref = slots.get(autre_main(slot))
	if not autre_ref:
		return None
	item = resolve_item_fn(autre_ref)
	return item if item and item.get("deux_mains") else None


def liberer_pour_deux_mains(slots: dict, item: dict, slot: str) -> str | None:
	"""Si `item` est une arme à deux mains posée dans `slot`, l'AUTRE main à libérer en
	plus (son éventuel occupant retourne au sac) ; None sinon."""
	if slot not in _MAINS or not (item or {}).get("deux_mains"):
		return None
	return autre_main(slot)


def equiper_au_depart(character: dict, resolve_item_fn) -> list[str]:
	"""Équipe à la création ce que l'inventaire de départ permet de porter : chaque objet
	va dans le premier de SES `slots` libre, aux mêmes règles que l'équipement manuel
	(`restriction_satisfaite` sur le BRUT, main bloquée par une arme à deux mains). Rien
	n'est jamais délogé : ce qui ne trouve pas de place reste au sac. Les objets aux slots
	les MOINS nombreux passent d'abord (tri stable) — une lame qui ne va qu'en main droite
	n'y est pas devancée par une dague qui irait aussi en main gauche.
	Mute `slots` et `inventaire`, NE SAUVEGARDE PAS ; l'appelant resynchronise les bonus
	(`sync_equipment_bonus`). Renvoie les slots remplis, dans l'ordre de pose."""
	slots = character.setdefault("slots", {})
	inventaire = character.get("inventaire") or []
	caracs = character.get("caracteristiques_current") or {}
	candidats = []
	for ref in inventaire:
		item = resolve_item_fn(ref)
		if not item:
			continue
		places = [s for s in item.get("slots") or [] if s in slots]
		if places and restriction_satisfaite(item.get("restriction"), caracs)[0]:
			candidats.append((ref, item, places))
	candidats.sort(key=lambda c: len(c[2]))
	poses = []
	for ref, item, places in candidats:
		for slot in places:
			if slots.get(slot) or main_occupee_par_deux_mains(slots, resolve_item_fn, slot):
				continue
			autre = liberer_pour_deux_mains(slots, item, slot)
			if autre and slots.get(autre):
				continue
			slots[slot] = ref
			inventaire.remove(ref)
			poses.append(slot)
			break
	character["inventaire"] = inventaire
	return poses


def grant_xp(character: dict, amount: int) -> dict:
	"""Ajoute `amount` XP au personnage et attribue les points de montée de niveau.

	Mute `character` en place (`xp_total`, `attribute_points`) mais NE SAUVEGARDE PAS :
	l'appelant persiste le personnage avec ses autres modifications (régén, position,
	PV de sortie de combat…). Règle : +N points par niveau gagné (passage au niveau N
	→ +N points), partagée entre la découverte de lieux et les récompenses de combat.

	Retourne un récap : {xp_gain, niveau_avant, niveau_apres, niveau_up, points_gagnes}.
	"""
	amount = max(0, int(amount or 0))
	xp_before = character.get("xp_total", 0)
	niveau_avant = compute_character_level(xp_before)
	character["xp_total"] = xp_before + amount
	niveau_apres = compute_character_level(character["xp_total"])
	points_gagnes = sum(range(niveau_avant + 1, niveau_apres + 1))
	if points_gagnes:
		character["attribute_points"] = character.get("attribute_points", 0) + points_gagnes
	return {
		"xp_gain": amount,
		"niveau_avant": niveau_avant,
		"niveau_apres": niveau_apres,
		"niveau_up": niveau_apres > niveau_avant,
		"points_gagnes": points_gagnes,
	}


# ── Monnaie (Or / Argent / Cuivre) ─────────────────────────────────────────────
# Trois paliers ; le cuivre est la base. 1 or = 100 argent = 10 000 cuivre.
# Le personnage stocke or/argent/cuivre comme entiers (absents = 0).

CUIVRE_PAR_ARGENT = 100
ARGENT_PAR_OR     = 100
CUIVRE_PAR_OR     = CUIVRE_PAR_ARGENT * ARGENT_PAR_OR   # 10 000


def money_to_cuivre(character: dict) -> int:
	"""Bourse du personnage convertie en cuivre (base)."""
	return (
		int(character.get("or", 0) or 0) * CUIVRE_PAR_OR
		+ int(character.get("argent", 0) or 0) * CUIVRE_PAR_ARGENT
		+ int(character.get("cuivre", 0) or 0)
	)


def cuivre_to_purse(total_cuivre: int) -> dict:
	"""Total en cuivre → bourse normalisée {or, argent, cuivre}."""
	total = max(0, int(total_cuivre or 0))
	o, reste = divmod(total, CUIVRE_PAR_OR)
	a, c = divmod(reste, CUIVRE_PAR_ARGENT)
	return {"or": o, "argent": a, "cuivre": c}


def credit_character(character: dict, cuivre: int) -> dict:
	"""Ajoute `cuivre` à la bourse du personnage et la mute en place (or/argent/cuivre
	normalisés). NE SAUVEGARDE PAS (l'appelant persiste, comme `grant_xp`). Retourne
	la bourse mise à jour."""
	purse = cuivre_to_purse(money_to_cuivre(character) + max(0, int(cuivre or 0)))
	character["or"]     = purse["or"]
	character["argent"] = purse["argent"]
	character["cuivre"] = purse["cuivre"]
	return purse


def valeur_entry_to_cuivre(entry) -> int:
	"""Une entrée de prix {or, ag, cu} → cuivre. Robuste aux clés absentes."""
	if not isinstance(entry, dict):
		return 0
	return (
		int(entry.get("or", 0) or 0) * CUIVRE_PAR_OR
		+ int(entry.get("ag", 0) or 0) * CUIVRE_PAR_ARGENT
		+ int(entry.get("cu", 0) or 0)
	)


# ── Éligibilité & prix de vente marchand ───────────────────────────────────────

def item_sous_categorie(item_doc: dict) -> str | None:
	"""Sous-catégorie marchande d'un item. Explicite via `sous_categorie` (ex.
	« carcasse » sur les dépouilles), sinon repli sur la `categorie` de l'item.
	None si l'item n'existe pas. Un `sous_categorie` vide ("") est ignoré (repli)."""
	if not item_doc:
		return None
	return item_doc.get("sous_categorie") or item_doc.get("categorie")


def item_sale_price_cuivre(item_doc: dict, ref) -> int:
	"""Prix de vente proposé (en cuivre). Si l'item porte un champ `valeur`, on propose
	le MIN (laisse la place au marchandage futur vers le max) ; sinon, pour une dépouille,
	`xp_monstre.prix_depouille` ; sinon prix dérivé `poids × MULT_RARETE × PRIX_DERIVE_BASE`,
	minimum 1."""
	valeur = (item_doc or {}).get("valeur")
	if valeur is not None:
		entry = valeur[0] if isinstance(valeur, (list, tuple)) and valeur else valeur
		prix = valeur_entry_to_cuivre(entry)
		if prix > 0:
			return prix
	# DÉPOUILLE (item à `source_espece`) : prix tiré de la dangerosité du spécimen, pas de son
	# poids × rareté (cf. utils/xp_monstre). Import paresseux : xp_monstre → potentiel → combat.
	# Note de renseignement : prix tiré du grade de la menace décrite (sur la référence).
	from utils import renseignement
	if renseignement.est_note(ref):
		return renseignement.prix_note(ref)
	from utils import xp_monstre
	if xp_monstre.est_depouille(item_doc):
		instance = ref if isinstance(ref, dict) else {}
		return xp_monstre.prix_depouille(item_doc, instance.get("poids"), instance.get("profil"), get_doc)
	mult = character_stats.MULT_RARETE.get((item_doc or {}).get("rarete"), 1)
	poids = item_ref_weight(ref)
	return max(1, round(poids * mult * character_stats.PRIX_DERIVE_BASE))