# utils/donjon.py
# Donjons : un lieu de combat FERMÉ, dont l'entrée est gardée par un PNJ et le contenu
# curaté par un document — et la « commission d'éradication » qui y donne droit.
#
# Un doc `donjon:*` dit TROIS choses, et rien d'autre :
#
#   {
#     "_id": "donjon:xxx", "type": "donjon", "nom": "...",
#     "portail": "lieu:yyy",                    # informatif (lore) : d'où l'on descend
#     "niveau_max": 3,                          # plafond de GRADE (optionnel, cf. plus bas)
#     "niveau_min": 2,                          # plancher de GRADE (optionnel, même cascade)
#     "battle_maps": [                          # les salles, et QUI y vit
#       {"lieu": "lieu:zzz", "especes": ["espece:a", "espece:b"],
#        "niveau_max": 4, "niveau_min": 2, "nb_monstres": 3,
#        "composition": {"espece:a": 1, "espece:b": 2}}   # optionnel : effectif EXACT par espèce
#     ]
#   }
#
# ⚠️ `niveau_max` EST LE BOUTON DE DIFFICULTÉ, et il n'est pas optionnel en pratique. Un lieu
# explorable borne implicitement ses grades par la distribution de ses zones d'influence
# (`resolve_profil_weights`) ; un donjon n'a pas de zones, donc RIEN ne le borne — sans ce
# plafond, l'élite reçoit le profil de plus haut niveau de toute la base (niveau 6), ce qui
# donne des monstres à 5 points d'armure et ~400 PV : mathématiquement imbattable pour qui
# vient de décrocher son rang D. Le plafond se pose par SALLE (elle prime) ou pour le donjon
# entier ; absent = aucune borne (comportement historique, à réserver aux donjons profonds).
#
# ⚠️ `niveau_min` est son SYMÉTRIQUE, et suit la MÊME cascade (salle → donjon → aucune) : il
# empêche une salle de fin d'opposer encore des Novices. Les deux bornes valent pour toute la
# salle — l'ÉLITE mandatée comme son ESCORTE (`_profils_dans_fourchette`). Elles ne sont
# toutefois pas symétriques en cas de conflit : le plancher CÈDE au plafond plutôt que de
# vider la salle (cf. `_profils_dans_fourchette`).
#
# ⚠️ `nb_monstres` (même cascade encore) fixe l'EFFECTIF de la salle, là où le moteur calcule
# sinon `3 + compagnons // 2`. C'est ce qui permet à une fiction de COMPTER ses ennemis : dès
# qu'un dialogue dit « trois, toujours les trois mêmes », le bonus de compagnons dément le
# texte sous les yeux du joueur. L'effectif écrit est donc FIXE — la fiction l'emporte sur
# l'équilibrage automatique, salle par salle, et seulement là où l'auteur le demande.
#
# ⚠️ POURQUOI un doc à part, et pas des `rencontres`/`zone_influences` sur le lieu : une
# salle de donjon est un lieu `categorie:"battle_map"` — il n'a ni `connection`, ni
# `lieu_parent`, ni grille d'exploration. On n'y « marche » pas, donc il n'a pas de zones
# d'influence où placer des espèces, et `resolve_profil_weights` n'a rien à résoudre. Le
# contenu d'un donjon est CURATÉ (choisi à la main, pièce par pièce), là où celui d'un lieu
# explorable est tiré par géométrie. D'où : pas de position, pas de zones, et le grade de
# l'élite = le profil compatible de plus haut niveau de la base (`_profil_max_compatible`).
#
# DONJON À ÉTAGES (`"mode": "etages"` sur le doc donjon ; absent ⇒ donjon classique ci-dessus,
# aucune migration). Même doc, mêmes salles, même cascade de grade — mais on ne descend plus
# par un gardien qui ouvre un combat : chaque salle est un ÉTAGE, relié aux autres et à la
# surface par des `connection` ordinaires, dont le `pos` d'arrivée est le point d'apparition
# FIXE du groupe. Toute la descente est UN SEUL combat, qui change de carte d'étage en étage
# (cf. `combat.changer_d_etage`) et ne s'achève jamais par la victoire : on en sort par une
# connexion vers la surface, ou par la défaite. Le groupe entre à chaque étage en furtivité,
# les monstres y rôdent jusqu'à le repérer. Vaut pour des catacombes qu'on descend comme pour
# une tour qu'on gravit — « étage », jamais « niveau » (`niveau_*` = le GRADE).
#
# La COMMISSION D'ÉRADICATION est une quête `chasse` ORDINAIRE (`objectif.type == "chasse"`),
# pas un troisième système : elle est donc progressée par `quetes.maj_progress_chasse` (déjà
# appelée dans `finalize_combat`) et focalisable comme les autres — aucune ligne à ajouter
# dans utils/combat.py ni utils/quetes.py. Seule sa GÉNÉRATION diffère (tirée dans le doc
# donjon, pas dans les zones du lieu). Elle se distingue d'une épreuve de rang par
# `source == "commission"` — `utils/chasse.py` filtrant partout sur `source == "rang"`, les
# deux familles ne se confondent jamais.
#
# ⚠️ Une seule commission active à la fois (`commission_active`), et pas de `unique` : une
# commission soldée peut être redemandée. C'est un contrat de travail répétable, pas une
# étape de scénario.
#
# Logique pure (DB injectée : get_doc_fn / find_docs_fn), mute sans jamais sauvegarder —
# l'endpoint persiste. Pattern de utils/transport.py et utils/chasse.py.

import random
import uuid

from models import character_stats
from utils.characters import lieu_label, victoire_acquise
from utils import accord_espece, acces, chasse, quetes
from utils.animations import est_son
from utils.zones import profils_compatibles


# Rang d'une commission quand AUCUNE barrière `rang_min` ne la commande (cf.
# `rang_commission`). Valeur historique, conservée pour ne rien changer au contenu déjà en
# base : un donjon libre d'accès reste étiqueté `D`.
RANG_COMMISSION_DEFAUT = "D"


# ── Lecture du doc donjon ────────────────────────────────────────────────────────

def battle_maps_de(donjon_doc: dict) -> list:
	"""Les entrées `{lieu, especes}` du donjon (liste vide si le doc est absent/mal formé)."""
	entrees = (donjon_doc or {}).get("battle_maps") or []
	return [e for e in entrees if isinstance(e, dict) and e.get("lieu")]


def battle_map_entry(donjon_doc: dict, lieu_id: str) -> dict | None:
	"""L'entrée du donjon décrivant CETTE salle, ou None. C'est elle qui porte le pool
	d'espèces du combat qu'on y déclenche."""
	for e in battle_maps_de(donjon_doc):
		if e.get("lieu") == lieu_id:
			return e
	return None


def donjon_de_lieu(lieu_id: str, find_docs_fn) -> dict | None:
	"""Le donjon dont une salle est `lieu_id` (None si aucun). C'est le SEUL lien salle →
	donjon : un lieu `battle_map` ne sait pas à quel donjon il appartient (il est aussi
	tirable comme décor de combat ordinaire par `combat.select_battle_map`), c'est le donjon
	qui le revendique."""
	if not lieu_id:
		return None
	for d in (find_docs_fn({"type": "donjon"}) or []):
		if battle_map_entry(d, lieu_id):
			return d
	return None


def proteges_admis(lieu_doc: dict | None) -> bool:
	"""Les personnes ESCORTÉES entrent-elles dans le combat de cette salle gardée ? Non quand
	la salle porte `proteges_restent_dehors: true` : le joueur les laisse à la porte (Aélis
	attend sur le seuil de la nef de Jumièges). Champ absent ⇒ oui, comportement d'avant.
	Ne vaut QUE pour la salle gardée : les rencontres de la route embarquent toujours les
	protégés, sinon l'escorte n'en serait plus une."""
	return not (lieu_doc or {}).get("proteges_restent_dehors")


MODE_ETAGES = "etages"


def est_a_etages(donjon_doc: dict | None) -> bool:
	"""Le donjon se parcourt-il étage par étage ? Champ `mode` absent ⇒ donjon classique."""
	return (donjon_doc or {}).get("mode") == MODE_ETAGES


def donjon_a_etages_de(lieu_doc: dict | None, find_docs_fn) -> dict | None:
	"""Le donjon à étages dont `lieu_doc` est un étage, ou None.

	Filtre de DONNÉE d'abord (`battle_map` + tag `donjon`, le marqueur déjà posé sur toute
	salle de donjon, cf. `combat.TAG_BATTLE_MAP_EXCLU`) : le `find_docs` de `donjon_de_lieu`
	n'est payé que pour une salle de donjon, jamais pour une porte de cité."""
	d = lieu_doc or {}
	if d.get("categorie") != "battle_map" or "donjon" not in (d.get("tags") or []):
		return None
	donjon_doc = donjon_de_lieu(d.get("_id"), find_docs_fn)
	return donjon_doc if est_a_etages(donjon_doc) else None


# ── Musique d'un donjon ──────────────────────────────────────────────────────────
# `musique` (fichier de `templates/resources/sounds`, mount `/sounds`) et `musique_volume`
# ([0,1], optionnel) sur le doc `donjon:*` : jouée EN BOUCLE par la page de combat dès
# l'arrivée dans le donjon. Champ absent ⇒ silence, comme avant.
MUSIQUE_VOLUME_DEFAUT = 0.5


def donjon_du_combat(combat_doc: dict | None, get_doc_fn, find_docs_fn) -> dict | None:
	"""Le donjon où se déroule ce combat, ou None (rencontre ordinaire).

	⚠️ Jamais d'après `battle_map_id` : une salle de donjon reste TIRABLE COMME DÉCOR
	(`combat.select_battle_map`), une escarmouche en forêt jouerait sinon la musique de la
	grotte aux loups. Seuls les deux chemins d'ENTRÉE le savent : `etages.donjon` (donjon à
	étages) et `salle_gardee` (la porte franchie, `routers/pnj._declencher_combat_donjon`)."""
	c = combat_doc or {}
	donjon_id = (c.get("etages") or {}).get("donjon")
	if donjon_id:
		return get_doc_fn(donjon_id)
	return donjon_de_lieu(c.get("salle_gardee"), find_docs_fn)


def musique_du_donjon(donjon_doc: dict | None) -> dict | None:
	"""`{fichier, volume}` à jouer, ou None. Le nom est BORNÉ à un fichier du dossier des
	sons (aucun chemin, extension jouable) : il part tel quel dans une URL `/sounds/…`."""
	d = donjon_doc or {}
	fichier = str(d.get("musique") or "").strip()
	if (not fichier or "/" in fichier or "\\" in fichier or fichier.startswith(".")
			or not est_son(fichier)):
		return None
	try:
		volume = float(d.get("musique_volume", MUSIQUE_VOLUME_DEFAUT))
	except (TypeError, ValueError):
		volume = MUSIQUE_VOLUME_DEFAUT
	return {"fichier": fichier, "volume": min(1.0, max(0.0, volume))}


def _niveau(profil: dict) -> int:
	"""Niveau d'un profil, défaut 1 — lu partout par la même formule (un `niveau: 0` ou
	`null` vaut 1, comme dans le reste du moteur)."""
	return int((profil or {}).get("niveau", 1) or 1)


def _borne_de(donjon_doc: dict, lieu_id: str | None, cle: str) -> int | None:
	"""Cascade d'une borne de grade : la SALLE prime, le donjon sert de défaut, sinon None.

	⚠️ Écrite UNE fois pour les deux bornes. `niveau_max` et `niveau_min` doivent se résoudre
	exactement pareil — deux cascades séparées finiraient par diverger (l'une tolérant une
	valeur illisible que l'autre refuse), et un contenu se retrouverait avec un plancher lu
	sur la salle et un plafond lu sur le donjon sans que rien ne le signale."""
	entree = battle_map_entry(donjon_doc, lieu_id) if lieu_id else None
	for source in (entree, donjon_doc):
		brut = (source or {}).get(cle)
		if brut is not None:
			try:
				return int(brut)
			except (TypeError, ValueError):
				# Donnée illisible : on ne DEVINE pas une borne (ni 0, qui bloquerait tout,
				# ni « pas de borne », qui rendrait le donjon imbattable en silence). On
				# passe à la source suivante, et le linter du contenu reste le garde-fou.
				continue
	return None


def niveau_max_de(donjon_doc: dict, lieu_id: str = None) -> int | None:
	"""Plafond de grade applicable à cette salle : son `niveau_max` s'il en a un, sinon celui
	du donjon, sinon None (aucune borne). La salle PRIME — une antichambre et le fond d'une
	mine n'ont aucune raison d'opposer la même chose."""
	return _borne_de(donjon_doc, lieu_id, "niveau_max")


def niveau_min_de(donjon_doc: dict, lieu_id: str = None) -> int | None:
	"""Plancher de grade applicable à cette salle — même cascade que `niveau_max_de`.

	Il répond au besoin inverse du plafond : empêcher qu'une salle de fin de donjon oppose
	encore des Novices. Champ absent ⇒ aucun plancher, donc le comportement d'avant à la
	lettre (aucune migration)."""
	return _borne_de(donjon_doc, lieu_id, "niveau_min")


# Garde-fou de l'effectif d'une salle. Ce n'est pas une devinette (le projet n'en fait pas
# sur une donnée illisible) mais une borne : un `nb_monstres: 30` tapé pour `3` produirait un
# combat injouable et un placement interminable, sans que rien ne le signale.
NB_MONSTRES_MAX = 12


def nb_monstres_de(donjon_doc: dict, lieu_id: str = None) -> int | None:
	"""Effectif EXACT de la salle, ou None si l'auteur n'en impose aucun — même cascade que
	les bornes de grade (la salle prime, le donjon sert de défaut).

	⚠️ C'est le seul moyen de tenir une fiction qui COMPTE ses ennemis. Le défaut du moteur
	(`3 + compagnons // 2`) est une règle d'équilibrage : elle ajoute un monstre par tranche
	de deux compagnons, ce qui est juste pour un donjon générique et faux dès qu'un dialogue
	dit « trois, toujours les trois mêmes ». Champ absent ⇒ le défaut s'applique, donc
    comportement d'avant à la lettre et AUCUNE migration.

	⚠️ L'effectif fixé est FIXE : le bonus de compagnons ne s'y ajoute pas. C'est le prix
	assumé — on choisit la fiction contre l'équilibrage automatique, salle par salle.
	⚠️ Planché à 1 : une salle gardée sans opposition rendrait `instantiate_monsters` vide,
	donc un 422 « Ce passage ne mène à aucun danger connu » — une porte morte au lieu d'un
	combat. Plafonné à `NB_MONSTRES_MAX`."""
	brut = _borne_de(donjon_doc, lieu_id, "nb_monstres")
	if brut is None:
		return None
	return max(1, min(NB_MONSTRES_MAX, brut))


def _profils_dans_fourchette(profils: list, niveau_max: int | None,
							 niveau_min: int | None = None) -> list:
	"""Les profils utilisables dans la fourchette de grade `[niveau_min, niveau_max]`.

	⚠️ LES DEUX BORNES SONT DES SOUHAITS, PAS DES GARDES — et elles ne se valent pas en cas
	de conflit. La règle, dans l'ordre :

	1. le PLAFOND s'applique ; s'il est si bas qu'il n'admet aucun profil, on retombe sur
	   les profils de plus bas niveau disponibles (règle d'origine, inchangée) ;
	2. le PLANCHER s'applique ensuite ; s'il ne laisse rien (plancher au-dessus du plafond,
	   ou aucun profil compatible à ce niveau), il est IGNORÉ et l'on garde le résultat du
	   plafond.

	Le plancher cède donc toujours au plafond. C'est délibéré et c'est le prolongement du
	choix déjà fait pour le plafond : mieux vaut un donjon trop facile qu'un donjon VIDE de
	monstres — `instantiate_monsters` sans profil retomberait sur le point médian de
	l'espèce, tous grades confondus, ce qui est précisément ce que ces bornes cherchent à
	éviter. Un donjon trop tendre est un défaut visible en jeu ; un donjon sans opposition
	est un blocage, et un `niveau_min: 4` posé par erreur sous un `niveau_max: 2` ne doit pas
	vider la salle en silence.
	"""
	if niveau_max is None:
		sous = list(profils or [])
	else:
		sous = [p for p in (profils or []) if _niveau(p) <= niveau_max]
		if not sous and profils:
			plancher = min(_niveau(p) for p in profils)
			sous = [p for p in profils if _niveau(p) == plancher]
	if niveau_min is None:
		return sous
	hauts = [p for p in sous if _niveau(p) >= niveau_min]
	return hauts or sous


def especes_de_salle(donjon_doc: dict, lieu_id: str, get_doc_fn) -> list:
	"""Docs `espece:*` peuplant cette salle (ceux qui existent réellement en base)."""
	entree = battle_map_entry(donjon_doc, lieu_id) or {}
	docs = []
	for eid in entree.get("especes") or []:
		doc = get_doc_fn(eid)
		if doc:
			docs.append(doc)
	return docs


def composition_de(donjon_doc: dict, lieu_id: str) -> list | None:
	"""Composition EXACTE de la salle, `composition: {"espece:a": 1, "espece:b": 3}` sur son
	entrée de `battle_maps` → [(espece_id, n)] dans l'ordre écrit, ou None (tirage au hasard
	parmi `especes`, comportement d'avant). Garantit un boss ACCOMPAGNÉ, ce qu'un tirage ne peut
	pas : chaque monstre y est tiré au hasard parmi les espèces. Ne vaut que pour des espèces
	listées dans `especes` ; total borné par `NB_MONSTRES_MAX` (premiers servis)."""
	brut = (battle_map_entry(donjon_doc, lieu_id) or {}).get("composition")
	if not isinstance(brut, dict):
		return None
	listees = set((battle_map_entry(donjon_doc, lieu_id) or {}).get("especes") or [])
	out, total = [], 0
	for eid, n in brut.items():
		if eid not in listees or isinstance(n, bool) or not isinstance(n, int) or n < 1:
			continue
		n = min(n, NB_MONSTRES_MAX - total)
		if n < 1:
			break
		out.append((eid, n))
		total += n
	return out or None


def monstres_de_salle(donjon_doc: dict, lieu_id: str, profils: list, nb_compagnons: int,
					  get_doc_fn, instantiate_fn, nb: int | None = None,
					  especes: list | None = None) -> list:
	"""Les monstres qui peuplent cette salle : espèces de la salle, grades dans sa
	fourchette, effectif écrit (sinon `3 + compagnons // 2`). Liste vide si la salle n'a
	aucune espèce. Partagé par le donjon classique et chaque étage d'un donjon à étages.

	`nb` / `especes` (docs) remplacent l'effectif et les espèces de la salle, la fourchette
	de grade restant la sienne — renforts et mimique d'un trésor (`utils/tresor.py`).

	`instantiate_fn` = `combat.instantiate_monsters`, injecté (ce module n'importe pas le
	moteur de combat). `zone_tags` vide : les espèces sont déjà choisies à la main."""
	pool_especes = especes if especes is not None else especes_de_salle(
		donjon_doc, lieu_id, get_doc_fn)
	if not pool_especes:
		return []
	dispo = _profils_dans_fourchette(
		profils, niveau_max_de(donjon_doc, lieu_id), niveau_min_de(donjon_doc, lieu_id))
	compo = composition_de(donjon_doc, lieu_id) if especes is None and nb is None else None
	if compo:
		# Composition ÉCRITE : chaque espèce en nombre exact (le boss est garanti présent).
		par_id = {e.get("_id"): e for e in pool_especes}
		monstres = []
		for eid, n in compo:
			if eid in par_id:
				monstres += instantiate_fn([par_id[eid]], dispo, n, []) or []
		# Ids renumérotés : chaque fournée repart de `monstre_0` (`combat.build_monster_snapshot`).
		for i, m in enumerate(monstres):
			m["id"] = f"monstre_{i}"
		return monstres
	if nb is None:
		nb = nb_monstres_de(donjon_doc, lieu_id)
	if nb is None:
		nb = 3 + int(nb_compagnons or 0) // 2
	return instantiate_fn(pool_especes, dispo, nb, []) or []


def passages_de_l_etage(connexions: list, lieu_id: str, donjon_doc: dict, label_fn) -> list:
	"""Les points de passage d'un étage, tirés de ses `connection` (docs bruts de la vue
	reseau/liens_cases) : `[{id, pos, vers_lieu, vers_pos, surface, label}]`.

	`pos` = la case de la connexion SUR cet étage ; `vers_pos` = le point d'apparition fixe
	de l'autre côté. `surface` = la destination n'est pas un étage de ce donjon — l'emprunter
	termine l'expédition. `label_fn(lieu_id)` nomme la destination quand le nœud n'a pas de
	libellé propre."""
	passages = []
	for conn in connexions or []:
		nodes = [n for n in (conn.get("nodes") or []) if isinstance(n, dict)]
		ici = next((n for n in nodes if n.get("lieu") == lieu_id), None)
		autre = next((n for n in nodes if n.get("lieu") and n.get("lieu") != lieu_id), None)
		if not ici or not autre or len(ici.get("pos") or []) < 2 or len(autre.get("pos") or []) < 2:
			continue
		passages.append({
			"id": conn.get("_id"),
			"pos": {"x": int(ici["pos"][0]), "y": int(ici["pos"][1])},
			"vers_lieu": autre["lieu"],
			"vers_pos": {"x": int(autre["pos"][0]), "y": int(autre["pos"][1])},
			"surface": battle_map_entry(donjon_doc, autre["lieu"]) is None,
			"label": autre.get("label") or label_fn(autre["lieu"]),
		})
	return passages


def bonus_furtivite_groupe(docs_membres: list, map_tags, furtivite_fn, get_doc_fn) -> dict:
	"""`{character_id: bonus}` de furtivité passive de chaque membre qui AGIT (principal et
	compagnons), évalué contre les tags de l'étage — `furtivite_fn` =
	`competences.furtivite_passive`, injecté. Les montures et personnes escortées entrent
	furtives sans bonus."""
	return {d["_id"]: int(furtivite_fn(d, get_doc_fn, set(map_tags or [])) or 0)
			for d in docs_membres or [] if d and d.get("_id")}


# ── Grade de l'élite ────────────────────────────────────────────────────────────

def _profil_max_compatible(espece_doc: dict, profils: list) -> dict | None:
	"""Profil de plus haut niveau COMPATIBLE avec l'espèce (`restriction_tags ⊆ tags`), parmi
	les `profils` fournis. Égalité de niveau → tirage au hasard.

	⚠️ Prend la LISTE des profils, pas un `find_docs_fn` : `tirer_cible` l'appelle une fois
	par espèce du donjon, et `_contexte` (routers/pnj.py) appelle `tirer_cible` à CHAQUE
	rendu de nœud de dialogue — une requête par espèce et par affichage serait gratuite.

	⚠️ Pas de `resolve_profil_weights` ici, contrairement à `chasse._profils_compatibles` :
	il n'y a ni zone d'influence ni position dans un donjon. Le contenu étant curaté à la
	main, l'élite est simplement « ce que la base sait faire de plus redoutable » pour cette
	espèce — un donjon n'est pas censé être tendre."""
	# Prédicat PARTAGÉ (`zones.profil_compatible`), jamais recopié : c'est la même règle qui
	# borne l'ACCOMPAGNEMENT dans `instantiate_monsters` et le grade d'une élite de chasse.
	compat = profils_compatibles(profils, espece_doc)
	if not compat:
		return None
	niv_max = max(int(p.get("niveau", 1) or 1) for p in compat)
	return random.choice([p for p in compat if int(p.get("niveau", 1) or 1) == niv_max])


def tirer_cible(donjon_doc: dict, get_doc_fn, find_docs_fn) -> dict | None:
	"""Choisit la proie d'une commission parmi `cibles_de` : `{lieu, lieu_doc, espece, profil}`
	(docs résolus), ou None si le donjon n'offre aucune cible jouable."""
	candidats = cibles_de(donjon_doc, get_doc_fn, find_docs_fn)
	return random.choice(candidats) if candidats else None


def cibles_de(donjon_doc: dict, get_doc_fn, find_docs_fn, profils: list | None = None) -> list:
	"""Toutes les proies jouables d'un donjon, `{lieu, lieu_doc, espece, profil}`.
	`profils` : déjà requêtés par l'appelant (un mandat multi-donjons ne les relit qu'une fois).

	Une salle ne compte que si son lieu existe ET porte une grille (`cells`) : sans grille,
	`create_combat_doc` retomberait sur une carte ouverte générique et le décor du donjon
	serait perdu. Une espèce ne compte que si un profil lui est compatible.

	Le grade de l'élite est le plus haut de la FOURCHETTE de la salle (`niveau_min_de` /
	`niveau_max_de`). Le plancher ne la change qu'au cas limite : elle prend déjà le plus
	haut grade compatible, il ne joue donc que si le plafond de la salle admettait des
	profils qu'aucune espèce ne peut porter et que le repli descendait trop bas."""
	if profils is None:
		profils = find_docs_fn({"type": "profil"}) or []
	candidats = []
	for entree in battle_maps_de(donjon_doc):
		lieu_doc = get_doc_fn(entree["lieu"])
		if not lieu_doc or not lieu_doc.get("cells"):
			continue
		dispo = _profils_dans_fourchette(
			profils,
			niveau_max_de(donjon_doc, entree["lieu"]),
			niveau_min_de(donjon_doc, entree["lieu"]),
		)
		for espece_doc in especes_de_salle(donjon_doc, entree["lieu"], get_doc_fn):
			profil = _profil_max_compatible(espece_doc, dispo)
			if profil:
				candidats.append({
					"lieu": entree["lieu"], "lieu_doc": lieu_doc,
					"espece": espece_doc, "profil": profil,
				})
	return candidats


# ── Construction de la commission ───────────────────────────────────────────────

def rang_commission(bureau_doc: dict, lieu_doc: dict) -> str:
	"""Rang AFFICHÉ d'une commission : **le rang qui commande réellement son accès**, pris
	sur les barrières de la chaîne — la SALLE visée et le BUREAU qui la mandate —, le plus
	élevé des deux l'emportant. Aucune barrière de rang ⇒ `RANG_COMMISSION_DEFAUT`.

	⚠️ Lire la seule salle ne suffirait pas, et c'est le cœur du sujet : dans la chaîne
	écrite, la mine est gardée par un `quete_active` (« montre ton mandat »), et c'est le
	BUREAU du maître de guilde qui porte le `rang_min` (la porte de Borin). Le prix d'entrée
	d'une commission, c'est la porte la plus stricte qu'il faut franchir pour l'obtenir —
	pas seulement celle qui se trouve au bout.

	Une commission n'a pas de `rang` d'auteur (elle est générée) : le premier argument de
	`acces.rang_de_quete` est donc None. Tout le reste de la règle — maximum des seuils,
	bornage sur l'échelle, repli — vit là-bas, en SOURCE UNIQUE partagée avec les offres
	écrites (`escorte.rang_de_offre`) : aucune exception, aucun comportement à faire diverger."""
	return acces.rang_de_quete(
		None,
		acces.rang_min_du_lieu(lieu_doc),
		acces.rang_min_du_lieu(bureau_doc),
		defaut=RANG_COMMISSION_DEFAUT,
	)


def construire_commission(bureau_doc: dict, cible: dict) -> dict | None:
	"""Doc `quete:*` d'une commission d'éradication (NON persisté : l'acceptation en fait un
	snapshot, comme les épreuves de rang). None si la cible est incomplète.

	⚠️ Aucune `position` dans l'objectif : on n'entre pas dans un donjon en marchant sur une
	case, mais en passant devant son gardien. `dans_zone_chasse` traite l'absence de position
	comme « contrainte de lieu seule », qui est exactement la règle voulue ici."""
	if not cible or not cible.get("espece") or not cible.get("profil"):
		return None
	espece_doc, profil = cible["espece"], cible["profil"]
	lieu_doc = cible.get("lieu_doc") or {}
	grade = chasse.qualificatif_de(profil)
	lieu_nom = lieu_label(lieu_doc, cible.get("lieu") or "")
	xp = max(1, round(quetes._xp_unitaire(espece_doc, profil.get("_id")) * character_stats.QUETE_CHASSE_XP_FACTEUR))
	cuivre = max(0, round(xp * character_stats.QUETE_CUIVRE_PAR_XP))
	sub = (bureau_doc.get("_id", "") or "").split(":", 1)[-1]
	return {
		"_id": f"quete:{sub}_commission_{uuid.uuid4().hex[:12]}",
		"type": "quete",
		"source": "commission",
		"giver": bureau_doc.get("_id"),
		"lieu_parent": bureau_doc.get("lieu_parent"),
		"titre": f"Commission d'éradication : {accord_espece.groupe(espece_doc, 'le')} « {grade} »",
		"description": (
			f"La Guilde mandate une compagnie pour purger {lieu_nom}. "
			f"{accord_espece.majuscule(accord_espece.groupe(espece_doc, 'un'))} « {grade} » y "
			f"tient les galeries : abattez-{accord_espece.pronom(espece_doc)}, "
			f"et le rapport suffira à rouvrir le chantier."
		),
		"rang": rang_commission(bureau_doc, lieu_doc),
		"objectif": {
			"type": "chasse",
			"cible": espece_doc["_id"],
			"lieu": cible["lieu"],
			"profil": profil["_id"],
			"quantite": 1,
		},
		"recompenses": {"xp": xp, "cuivre": cuivre, "items": []},
		"narration": _narration_commission(espece_doc, grade, lieu_nom),
		"statut": "offerte",
	}


def _narration_commission(espece_doc: dict, grade: str, lieu_nom: str) -> str:
	"""Ambiance pré-combat à la descente dans le donjon (l'espèce variant, elle est générée
	à la volée, pas figée dans un nœud de dialogue — même parti que `chasse._narration_rang`)."""
	return (
		f"L'air de {lieu_nom} est saturé de poussière de pierre. Quelque part dans le noir, "
		f"{accord_espece.groupe(espece_doc, 'un')} « {grade} » a fait des galeries son territoire — "
		f"et {accord_espece.sujet(espece_doc)} vous a entendus venir "
		f"bien avant que vous ne {accord_espece.pronom(espece_doc)} voyiez."
	)


# ── État joueur ─────────────────────────────────────────────────────────────────

def commission_active(character: dict) -> dict | None:
	"""LA commission en cours (une seule à la fois), ou None."""
	for q in (character or {}).get("quetes_actives") or []:
		if q.get("source") == "commission":
			return q
	return None


def commission_active_pour_lieu(character: dict, lieu_id: str) -> dict | None:
	"""La commission en cours qui vise CETTE salle, ou None — c'est elle qui décide de l'élite
	à faire surgir dans le combat qu'on y déclenche."""
	q = commission_active(character)
	if q and (q.get("objectif") or {}).get("lieu") == lieu_id:
		return q
	return None


def imposer_elite_commission(character: dict, monstres: list, lieu_id: str,
							 pool_especes: list, get_doc_fn, snapshot_fn) -> dict | None:
	"""Impose l'élite de la commission qui vise CETTE salle sur le premier monstre de son
	espèce — à défaut sur le premier tout court : sans elle, le joueur nettoierait la salle
	sans jamais pouvoir compléter sa commission. Mute `monstres` ; renvoie la commission servie
	(None sinon). Partagé par la salle gardée (`routers/pnj.py`) et CHAQUE étage d'un donjon à
	étages (entrée et changement d'étage) — oublié aux étages, la cible n'y surgissait jamais.

	Une commission déjà accomplie (élite tombée, pas encore rapportée) ne réclame plus rien.
	`snapshot_fn` = `combat.build_monster_snapshot`, injecté (module pur)."""
	q = commission_active_pour_lieu(character, lieu_id)
	if not q or not monstres or chasse.chasse_accomplie(q):
		return None
	obj = q.get("objectif") or {}
	espece_doc = next((e for e in pool_especes or [] if e.get("_id") == obj.get("cible")), None)
	profil_doc = get_doc_fn(obj.get("profil")) if obj.get("profil") else None
	if not espece_doc or not profil_doc:
		return None
	idx = next(
		(i for i, m in enumerate(monstres) if m.get("espece_id") == obj.get("cible")), 0)
	ancien = monstres[idx]
	elite = snapshot_fn(espece_doc, profil_doc, idx)
	elite["id"] = ancien["id"]
	elite["pos"] = ancien.get("pos", elite.get("pos"))
	elite["quete_chasse"] = q.get("id") or q.get("_id")
	monstres[idx] = elite
	return q


def commission_a_rapporter(character: dict) -> dict | None:
	"""La commission dont l'élite est tombée (`progress >= quantite`) mais qui n'a pas encore
	été soldée au bureau. La progression vient de `quetes.maj_progress_chasse`, générique."""
	q = commission_active(character)
	if q and quetes.objectif_atteint(character, q):
		return q
	return None


def offre_commission_pour(character: dict, bureau_doc: dict, donjon_doc: dict,
						  get_doc_fn, find_docs_fn) -> dict | None:
	"""La commission que ce bureau peut confier MAINTENANT, ou None (une déjà en cours, ou
	donjon sans cible jouable). Lecture pure : rien n'est muté, rien n'est mémorisé.

	⚠️ Pas de champ transitoire `*_offert` ici, contrairement à `transport`/`rang` : l'offre
	est REBÂTIE à chaque affichage. Ça se voit — la cible peut changer entre deux ouvertures
	du dialogue —, et c'est assumé : le maître de guilde puise dans une pile de contrats, il
	ne réserve pas un dossier au joueur qui n'a rien signé."""
	return offre_commission_parmi(character, bureau_doc, [donjon_doc], get_doc_fn, find_docs_fn)


# ── Mandat de PLUSIEURS donjons (Petra : Shaqilath mandate ses quatre tombeaux) ──────
# `services.commission.donjons: [...]` à côté de l'historique `donjon` (un seul) : absent ⇒
# la liste d'un élément, aucune migration. Chaque donjon garde SA barrière de rang, posée sur
# ses salles (`acces.conditions[].rang_min`) : le bureau ne propose que les donjons dont le
# personnage franchirait toutes les barrières — sinon il recevrait un mandat que le Templier
# refuserait à la porte. Une salle sans `rang_min` ne filtre rien (comportement d'avant).

def donjons_du_service(commission_conf: dict, get_doc_fn) -> list:
	"""Les docs donjon d'un service `commission` : `donjons` (liste), sinon `donjon` (seul).
	Ids introuvables ignorés ; liste vide ⇒ le PNJ ne mandate rien."""
	conf = commission_conf or {}
	ids = [i for i in (conf.get("donjons") or []) if i] or ([conf["donjon"]] if conf.get("donjon") else [])
	return [doc for doc in (get_doc_fn(i) for i in ids) if doc]


def _salles_docs(donjon_doc: dict, get_doc_fn) -> list:
	return [doc for doc in (get_doc_fn(e["lieu"]) for e in battle_maps_de(donjon_doc)) if doc]


def rang_du_donjon(bureau_doc: dict, donjon_doc: dict, get_doc_fn) -> str:
	"""Rang AFFICHÉ d'une commission de ce donjon : la barrière la plus stricte de TOUTES ses
	salles et du bureau (`acces.rang_de_quete`, source unique). Dans un donjon à étages, la
	barrière est sur l'étage d'entrée, pas forcément sur la salle de l'élite tirée."""
	return acces.rang_de_quete(
		None,
		*(acces.rang_min_du_lieu(doc) for doc in _salles_docs(donjon_doc, get_doc_fn)),
		acces.rang_min_du_lieu(bureau_doc),
		defaut=RANG_COMMISSION_DEFAUT,
	)


def rang_suffisant(character: dict, donjon_doc: dict, get_doc_fn) -> bool:
	"""Le personnage franchit-il TOUTES les barrières `rang_min` des salles du donjon ?
	Même comparateur que la porte (`acces.rang_min_satisfait`) : aucune règle recopiée."""
	for doc in _salles_docs(donjon_doc, get_doc_fn):
		for condition in (acces.gate_de(doc) or {}).get("conditions") or []:
			if isinstance(condition, dict) and condition.get("rang_min") \
					and not acces.rang_min_satisfait(character, condition["rang_min"]):
				return False
	return True


def offre_commission_parmi(character: dict, bureau_doc: dict, donjon_docs: list,
						   get_doc_fn, find_docs_fn) -> dict | None:
	"""La commission que ce bureau peut confier MAINTENANT parmi ses donjons, ou None (une
	déjà en cours, aucun donjon à la portée du rang, ou aucune cible jouable). La proie est
	tirée parmi les cibles de TOUS les donjons accessibles (une pile de contrats, cf.
	`offre_commission_pour`) ; son rang est celui de SON donjon (`rang_du_donjon`)."""
	if commission_active(character):
		return None
	accessibles = [d for d in donjon_docs if d and rang_suffisant(character, d, get_doc_fn)]
	if not accessibles:
		return None
	profils = find_docs_fn({"type": "profil"}) or []
	candidats = [(d, c) for d in accessibles for c in cibles_de(d, get_doc_fn, find_docs_fn, profils)]
	if not candidats:
		return None
	donjon_doc, cible = random.choice(candidats)
	offre = construire_commission(bureau_doc, cible)
	if offre and len(battle_maps_de(donjon_doc)) > 1:
		offre["rang"] = rang_du_donjon(bureau_doc, donjon_doc, get_doc_fn)
	return offre


def accepter_commission(character: dict, offre: dict) -> dict | None:
	"""Empile le snapshot de l'offre dans `quetes_actives` (mute, sans save). None si l'offre
	est vide. `source`/`narration` sont reposés APRÈS le snapshot, qui ne copie que les champs
	communs à toutes les quêtes (miroir de `chasse.accepter_rang`)."""
	if not offre:
		return None
	snap = quetes.snapshot_quete(offre)
	snap["type"] = "quete"
	snap["source"] = "commission"
	snap["narration"] = offre.get("narration")
	character.setdefault("quetes_actives", []).append(snap)
	return snap


def solder_commission(character: dict, quete_id: str) -> dict | None:
	"""Rend compte au bureau d'une commission accomplie : XP + prime, quête archivée (mute
	sans save). None si la quête est introuvable ou pas encore accomplie. Miroir de
	`chasse.solder_rang`, SANS promotion de rang : une commission paie, elle n'élève pas."""
	actives = (character or {}).get("quetes_actives") or []
	q = next(
		(x for x in actives
		 if (x.get("id") or x.get("_id")) == quete_id and x.get("source") == "commission"),
		None,
	)
	if q is None or not quetes.objectif_atteint(character, q):
		return None
	recap = quetes.appliquer_recompenses(character, q)
	character["quetes_actives"] = [x for x in actives if x is not q]
	character.setdefault("quetes_terminees", []).append({
		"id": q.get("id") or q.get("_id"),
		"titre": q.get("titre", "—"),
		"rang": q.get("rang", "D"),
		# ⚠️ `source` + `lieu` en plus de la forme archivée habituelle : sans eux, l'archive
		# ne dit pas QUEL donjon a été purgé, et plus rien ne distingue « la mine est
		# nettoyée » de « je n'y suis jamais allé » (cf. `donjon_purge`). Les deux clés sont
		# inertes pour le reste du jeu, qui ne lit que `titre`/`rang`/`termine_at`.
		"source": "commission",
		"lieu": (q.get("objectif") or {}).get("lieu"),
		"giver": q.get("giver"),   # lu par acces.quete_reussie_cite
		"termine_at": quetes.now_epoch(),
	})
	return {"recompenses": recap}


def _deja_purge(character: dict, lieu_id: str) -> bool:
	"""Une victoire dans la salle, ou l'archive d'une commission soldée qui la visait."""
	if victoire_acquise(character, lieu_id):
		return True
	return any(t.get("source") == "commission" and t.get("lieu") == lieu_id
			   for t in (character or {}).get("quetes_terminees") or [])


def _commission_en_cours(character: dict, lieu_id: str) -> bool:
	"""Une commission visant cette salle est prise et son élite encore debout."""
	q = commission_active_pour_lieu(character, lieu_id)
	return bool(q) and not quetes.objectif_atteint(character, q)


def donjon_reinfeste(character: dict, lieu_doc: dict | None) -> bool:
	"""La salle, déjà nettoyée une fois, est-elle de nouveau infestée ? Seulement pour une salle
	qui porte `reinfestation: true` : elle redevient menacée dès qu'une NOUVELLE commission la
	vise, jusqu'à ce que l'élite de celle-ci tombe. C'est le joueur qui l'apprend en acceptant
	la commission — aucune horloge (CLAUDE.md §5). Le gardien y gagne sa réplique « ça remonte »."""
	lieu_id = (lieu_doc or {}).get("_id")
	if not lieu_id or not (lieu_doc or {}).get("reinfestation"):
		return False
	return _commission_en_cours(character, lieu_id) and _deja_purge(character, lieu_id)


def donjon_purge(character: dict, lieu_id: str, lieu_doc: dict | None = None) -> bool:
	"""La menace de CETTE salle a-t-elle été éliminée — que le rapport soit rendu ou non ?

	Deux traces possibles : la commission encore active dont l'objectif est atteint (le joueur
	revient du donjon mais n'a pas encore rendu compte), ou l'archive d'une commission soldée
	visant ce lieu. C'est ce que le gardien doit savoir pour dire si les mineurs descendent.

	⚠️ Se distingue de `commission_a_rapporter` (le laps de temps AVANT le rapport) : cette
	fonction reste vraie APRÈS. ⚠️ Une commission soldée avant l'ajout de `lieu` à l'archive
	n'est pas détectable — dégradation gracieuse assumée (le gardien parle alors comme si la
	mine était encore infestée), aucune migration.

	`lieu_doc` portant `reinfestation: true` : la salle n'est libérée que jusqu'à la PROCHAINE
	commission acceptée (`donjon_reinfeste`). Champ absent ⇒ libérée à vie, comme avant — la
	grotte aux loups, événement de récit qui n'a lieu qu'une fois.
	"""
	if donjon_reinfeste(character, lieu_doc):
		return False
	# Une VICTOIRE remportée dans la salle est, littéralement, la menace éliminée. C'est la
	# trace la plus directe des trois, et la seule qui ne suppose aucune commission : elle
	# rend `acces_libere` / `acces_menace` utilisables par TOUT lieu gardé, pas seulement par
	# un donjon mandaté — sans quoi un gardien réciterait son refus générique à un joueur qui
	# vient d'abattre ce qu'il gardait.
	if victoire_acquise(character, lieu_id):
		return True
	q = commission_active_pour_lieu(character, lieu_id)
	if q and quetes.objectif_atteint(character, q):
		return True
	for t in (character or {}).get("quetes_terminees") or []:
		if t.get("source") == "commission" and t.get("lieu") == lieu_id:
			return True
	return False
