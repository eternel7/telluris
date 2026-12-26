# utils/pnj.py
# PNJ de lieu avec dialogues à choix + services. Un doc `lieu:*` porte un champ `pnj`
# (liste d'entrées {character:"pnj:xxx", portrait, image?, probabilite, description}) ;
# le tirage de présence se fait à l'ENTRÉE dans le lieu et est persisté en champ
# transitoire character["pnj_present"] = {"lieu": id, "characters": [id, …]} — un refresh
# ne re-tire jamais (liste vide = « tirage fait, personne »).
# Les présences sont CUMULABLES : chaque entrée `pnj` tire SA probabilité, indépendamment
# des autres, et tous ceux qui passent sont là ensemble (une ligne d'action chacun, dans
# l'ordre de la liste du lieu). ⚠️ Forme d'AVANT le cumul, `{"lieu": id, "character": id|None}`,
# relue telle quelle (Conventions §4 : aucune migration) — cf. `_ids_presents`.
# Une entrée peut porter **`cases: [[x, y], …]`** : le PNJ est tiré à l'entrée du lieu comme
# les autres, mais ne se tient QUE sur ces cases — bouton et dialogue n'existent que là
# (`sur_sa_case`, appliqué à la LECTURE par `entrees_pnj_actives`). Sans `cases` : tout le lieu.
#
# Le doc PNJ (`type:"pnj"`) porte :
# - `dialogue` : {"noeud_depart": id, "noeud_attente"?: id, "departs"?: [{condition, noeud}],
#                 "noeuds": {id: {texte, texte_gratuit?, delai_min?, choix:[...]}}}
#   Chaque choix = {id, label, next?, action:{"service":"soin"}?, condition?}. Les choix
#   sont FILTRÉS côté serveur par condition (le client n'adresse que des choix visibles,
#   par `choix_id`). Conditions v1 : {"relation_min": {"lieux":[...], "seuil": n}} (OU
#   logique sur les lieux) et {"intro_raison": "<id>"}. {"caract_min": {"Int": 45}} = seuil
#   de caractéristique BRUTE (`caract_min_ok`), annoncé au joueur par la marque « [Int] »
#   du choix (`stats_de_condition`).
#   `delai_min` (secondes, sur un NŒUD) ferme le dialogue de ce PNJ le temps voulu, et
#   `noeud_attente` (sur la RACINE) est ce qu'il répond entre-temps — cf. section
#   « Délai de réouverture ».
#   `relation` (sur un NŒUD) = {delta, lieu?, unique?} : le RENDRE fait bouger la réputation
#   du joueur, UNE SEULE FOIS ; `relation_reinit` (sur un autre nœud) rouvre ce versement —
#   cf. section « Récompense de relation portée par un nœud ».
# - `services.soin` : {cout_cuivre, fraction_pv, gratuit_si:{lieux, seuil, conditions?, fraction_pv},
#   noeuds:{fait, sans_fonds, inutile}} — data-driven, seuil par défaut en world-var
#   PNJ_REPUTATION_SEUIL ; `conditions` = clauses du vocabulaire commun (`gratuit_ok`).
# - `services.don` : {item, quantite, cout_cuivre, gratuit_si:{lieux, seuil},
#   noeuds:{fait, sans_fonds, trop_charge}} — remise d'un objet (ex. eau bénite),
#   gratuit si bonne réputation ; contrôle de charge côté router.
# - `services.vente` : {articles:[{item, cout_cuivre, trophee?}], noeuds:{fait, sans_fonds,
#   trop_charge, sans_trophee?}}
#   — VENTE À PRIX FIXE de plusieurs objets (`article_en_vente`) : un choix par article,
#   action `{"service":"vente", "op":"acheter", "item":"item:x"}` ; placeholders {objet},
#   {prix}, {trophee}. Ni stock, ni fabrication, ni relation. Principal seul, contrôle de charge
#   côté router ; le `trophee` (morceau de monstre laissé au vendeur) se prend dans les sacs du
#   groupe (principal en tête, compagnons, montures, contenants).
# - `services.rachat` : {articles:[{item, cout_cuivre, prime_signee?}], noeuds:{fait, sans_objet}}
#   — le COLLECTIONNEUR rachète à prix fixe (`article_rachete`), action
#   `{"service":"rachat", "op":"vendre"[, "item":"item:x"]}` : sans `item`, TOUT ce que le groupe
#   porte parmi ses articles ; placeholders {objet}, {prix}. Pièce signée payée + `prime_signee`
#   (50 % par défaut). Flag `rachat_possible` : au moins un article est porté.
# - `services.transport` : {noeuds:{propose, infos, accepte, trop_charge, livre, incomplet},
#   offre?:{id, destination, cargaison, duree, proba, unique, titre, description, recompenses}}
#   — quête de course (utils/transport.py). Sans `offre`, la course est TIRÉE AU HASARD et le
#   donneur doit être un magasin (cas des tenanciers) ; AVEC `offre`, elle est ÉCRITE et
#   N'IMPORTE QUEL PNJ peut la confier, magasin ou non (ex. le réceptionniste de la guilde et
#   sa mission d'initiation). Les conditions `transport_offert` / `transport_a_livrer` /
#   `transport_en_cours` / `transport_accompli` sont des FLAGS posés par le router.
# - `services.direction` : {noeuds:{trouve, proche, inconnu}} — le PNJ indique le chemin d'un
#   lieu de SA ville (aidé : datalist, suggestions), ou d'un lieu HORS de sa ville nommé
#   EXACTEMENT (non aidé ; `trouve`, {direction} = porte, étapes, région), dont le joueur SAISIT le nom : un choix `"saisie": true` (+ action
#   `{"service":"direction"}`) s'affiche en champ texte, la valeur arrive en `saisie` dans le
#   POST. Placeholders : {lieu} + {direction} (trouve), {recherche} + {suggestions} (proche),
#   {recherche} (inconnu). Recherche pure : utils/transport.chercher_lieu_nomme.
#   La saisie peut aussi être un TYPE de magasin (sa catégorie) : réponse `trouve` pour le
#   plus proche de ce type ; {recherche} + {type} (type_propose : type à Levenshtein ≤ 3,
#   « Oui » ajouté par le router, « Non » écrit → type_inconnu). Un type se reconnaît aussi par
#   ses alias (`transport.alias_type` : « guilde », « taverne »…) ; la maison de guilde éclatée
#   n'est qu'UN type. Aide à la saisie : le router pose `aide` (types puis noms des lieux de la
#   ville) sur le choix `saisie` → `<datalist>` du champ.
# Placeholders substitués serveur dans texte/label : {prenom}, {cout}, plus toute clé de
# `contexte["placeholders"]` posée par le router — {pnj} (le nom EFFECTIF de celui à qui l'on
# parle, cf. `nom_effectif`), {destinataire} / {donneur} (les PNJ des deux bouts d'une course),
# {destination}, {direction}, {repere}, {colis}, {poids}, {delai}, {xp}, {prime}, {expediteur},
# {attente} (minutes restant avant qu'un dialogue en délai puisse rouvrir).
# ⚠️ RÈGLE : un dialogue ne cite JAMAIS un nom de PNJ en dur. Les docs `pnj:marchand_*` sont
# GÉNÉRIQUES (un par catégorie, partagé par toutes les boutiques) et chaque lieu peut renommer
# son tenancier via `nom` dans son entrée `pnj` — un nom écrit dans un texte mentirait.
#
# Les magasins ne portent pas de champ `pnj` : leur tenancier est dérivé de leur catégorie
# par `marchand_fn` (utils/transport.entree_marchand), injecté dans la résolution de présence.
#
# Logique pure (DB injectée : relation_value_fn), mute sans save — l'endpoint persiste.

import random

from models import character_stats
# Condition `enigme_resolue` : module PUR sans import, il ne tire rien dans ce module minimal.
from utils import enigmes
from utils import exigence_caract


# ---------------------------------------------------------------------------
# Présence dans le lieu
# ---------------------------------------------------------------------------

def entrees_pnj(lieu_doc: dict, marchand_fn=None, condition_fn=None) -> list:
	"""Entrées `pnj` effectives du lieu : le champ explicite s'il existe, sinon le tenancier
	implicite fourni par `marchand_fn(lieu_doc)` (les magasins ne portent pas de champ `pnj`
	— leur tenancier est dérivé de leur catégorie, cf. utils/transport.entree_marchand).
	
	CHOKEPOINT de la présence : le filtre `conditions` est posé ICI et nulle part ailleurs,
	si bien que le tirage, la relecture du tirage persisté et le nommage à distance en
	héritent d'un coup. Une entrée peut porter **`conditions: [...]`** — le vocabulaire des
	barrières de lieu (`utils/acces.py`), évalué par le `condition_fn` INJECTÉ : ce module
	n'importe que `random` + `character_stats`, y brancher `utils.acces` y tirerait
	characters + recrutement (même arbitrage que `quetes_reussies`, injecté lui aussi).
	
	⚠️ FAIL-CLOSED : une entrée conditionnée est écartée quand aucun `condition_fn` n'est
	fourni. Un appelant qui l'oublierait montrerait sinon le PNJ dans TOUS les états du
	monde, en silence — la faute exactement inverse de celle qu'on veut. Corollaire
	assumé : `nom_pnj_du_lieu` (qui nomme le tenancier d'un lieu où l'on n'est pas, sans
	personnage sous la main) ne nomme jamais un PNJ conditionné, et passe au suivant.
	
	⚠️ Champ absent ⇒ entrée toujours présente : aucune migration."""
	explicites = (lieu_doc or {}).get("pnj") or []
	if explicites:
		return [e for e in explicites if _entree_visible(e, condition_fn)]
	implicite = marchand_fn(lieu_doc) if marchand_fn else None
	return [implicite] if implicite else []


def _entree_visible(entree, condition_fn) -> bool:
	"""L'entrée est-elle offerte dans l'état du monde courant ? Sans `conditions`, toujours."""
	if not isinstance(entree, dict):
		return False
	conditions = entree.get("conditions")
	if not conditions:
		return True
	return bool(condition_fn and condition_fn(conditions))


def tirer_pnjs_presents(lieu_doc: dict, rand_fn=random.random, marchand_fn=None,
						condition_fn=None) -> list:
	"""Tire les PNJ présents parmi les entrées `pnj` du lieu. Les présences sont
	CUMULABLES : chaque entrée est tirée POUR ELLE-MÊME (`rand_fn() < probabilite`) et
	toutes celles qui passent sont retenues — la probabilité de rencontre de chacune reste
	donc pleinement prise en compte, aucune n'est court-circuitée par une voisine. L'ordre
	de la liste du lieu est conservé : c'est l'ordre des lignes d'action.

	⚠️ Un même `character` n'est retenu qu'une fois : c'est son id qui adresse le dialogue,
	deux entrées jumelles donneraient deux boutons pour un seul interlocuteur."""
	presents = []
	for entree in entrees_pnj(lieu_doc, marchand_fn, condition_fn):
		pnj_id = entree.get("character")
		if not pnj_id or pnj_id in presents:
			continue
		try:
			proba = float(entree.get("probabilite", 1.0))
		except (TypeError, ValueError):
			proba = 1.0
		if rand_fn() < proba:
			presents.append(pnj_id)
	return presents


def poser_pnj_present(character: dict, lieu_doc: dict, rand_fn=random.random,
					  marchand_fn=None, condition_fn=None) -> bool:
	"""Pose le champ transitoire `pnj_present` si le personnage vient d'entrer dans ce
	lieu (mute sans save). No-op si le tirage a déjà été fait pour ce lieu (refresh
	stable). Renvoie True si le champ a changé (l'appelant décide de sauvegarder)."""
	lieu_id = (lieu_doc or {}).get("_id")
	if not lieu_id:
		return False
	present = character.get("pnj_present") or {}
	if present.get("lieu") == lieu_id:
		return False
	# Compté AVANT le tirage : les `conditions` de présence voient le passage EN COURS
	# (1 dès la première entrée).
	compter_passage(character, lieu_id)
	character["pnj_present"] = {
		"lieu": lieu_id,
		"characters": tirer_pnjs_presents(lieu_doc, rand_fn, marchand_fn, condition_fn),
	}
	return True


def _conditions_citent_enigme(conditions, enigme_id: str) -> bool:
	"""Une clause `enigme_resolue` de CETTE énigme figure-t-elle dans `conditions` (sous-clauses
	`ou` comprises) ?"""
	for clause in conditions if isinstance(conditions, list) else []:
		if not isinstance(clause, dict):
			continue
		filtre = clause.get("enigme_resolue")
		if isinstance(filtre, dict) and filtre.get("id") == enigme_id:
			return True
		if _conditions_citent_enigme(clause.get("ou"), enigme_id):
			return True
	return False


def tirage_appoint_enigme(character: dict, lieu_doc: dict, enigme_id: str,
						  rand_fn=random.random, marchand_fn=None, condition_fn=None) -> list:
	"""Résoudre une énigme sur place fait paraître les PNJ qu'elle conditionne, sans ressortir :
	seules les entrées dont les `conditions` CITENT cette énigme, désormais remplies et absentes
	du tirage d'entrée, sont tirées (`probabilite` comprise) et ajoutées à `pnj_present`. Les
	autres présences ne sont pas retirées (convention 6). Mute sans save ; renvoie les ids ajoutés.
	⚠️ No-op si le tirage d'entrée porte sur un autre lieu (il sera refait à l'entrée)."""
	present = (character or {}).get("pnj_present") or {}
	lieu_id = (lieu_doc or {}).get("_id")
	if not lieu_id or present.get("lieu") != lieu_id:
		return []
	presents = _ids_presents(character)
	ajoutes = []
	for entree in entrees_pnj(lieu_doc, marchand_fn, condition_fn):
		pnj_id = entree.get("character")
		if (not pnj_id or pnj_id in presents or pnj_id in ajoutes
				or not _conditions_citent_enigme(entree.get("conditions"), enigme_id)):
			continue
		try:
			proba = float(entree.get("probabilite", 1.0))
		except (TypeError, ValueError):
			proba = 1.0
		if rand_fn() < proba:
			ajoutes.append(pnj_id)
	if ajoutes:
		character["pnj_present"] = {"lieu": lieu_id, "characters": presents + ajoutes}
	return ajoutes


# ---------------------------------------------------------------------------
# Passages dans un lieu
# ---------------------------------------------------------------------------
# `character["passages"] = {lieu_id: n}` : nombre d'ENTRÉES dans le lieu, compté au même
# point que le tirage de présence (`poser_pnj_present`) — donc avec sa sémantique : un
# refresh ne compte rien, ressortir puis rentrer compte un passage, une connexion interne
# (même lieu) n'en compte aucun. Champ absent ⇒ 0 partout (aucune migration : un personnage
# d'avant ce champ commence à compter à sa prochaine entrée).
# Lu par la condition `passages` = {lieu, min?, max?} (bornes INCLUSES, au moins une), dans
# les DEUX vocabulaires : présence d'un PNJ / barrière de lieu (`utils/acces.py`) et choix de
# dialogue (`condition_ok`). UN prédicat, `passages_ok`, partagé par les deux.

PASSAGES_CLES = frozenset({"lieu", "min", "max"})


def compter_passage(character: dict, lieu_id: str) -> int:
	"""+1 passage dans ce lieu (mute sans save). Renvoie le nouveau compte."""
	passages = character.get("passages")
	if not isinstance(passages, dict):
		passages = {}
	n = passages.get(lieu_id)
	n = (n if isinstance(n, int) and not isinstance(n, bool) else 0) + 1
	passages[lieu_id] = n
	character["passages"] = passages
	return n


def _borne(filtre: dict, cle: str):
	"""(présente, valeur) d'une borne : un entier (pas un booléen), sinon invalide."""
	if cle not in filtre:
		return False, None
	v = filtre[cle]
	if isinstance(v, bool) or not isinstance(v, int):
		raise ValueError(cle)
	return True, v


def passages_ok(passages, filtre) -> bool:
	"""Le nombre de passages dans `filtre["lieu"]` est-il dans [min, max] ?

	⚠️ FAIL-CLOSED, comme `lieu_visite` : `lieu` absent, sous-clé inconnue, borne non entière
	ou AUCUNE borne ⇒ False. Un filtre sans borne serait « toujours vrai » — c'est le
	linter qui doit le signaler, pas le moteur qui doit l'ouvrir."""
	if not isinstance(filtre, dict) or set(filtre) - PASSAGES_CLES:
		return False
	lieu_id = filtre.get("lieu")
	if not lieu_id or not isinstance(lieu_id, str):
		return False
	try:
		a_min, mini = _borne(filtre, "min")
		a_max, maxi = _borne(filtre, "max")
	except ValueError:
		return False
	if not (a_min or a_max):
		return False
	n = (passages or {}).get(lieu_id) if isinstance(passages, dict) else 0
	n = n if isinstance(n, int) and not isinstance(n, bool) else 0
	return (not a_min or n >= mini) and (not a_max or n <= maxi)


def sur_sa_case(entree: dict, position) -> bool:
	"""Le personnage en `position` ({x, y}) se tient-il là où l'entrée place son PNJ ? Sans
	`cases`, partout. ⚠️ FAIL-CLOSED : une entrée à `cases` sans position lisible est écartée."""
	cases = (entree or {}).get("cases")
	if not cases:
		return True
	try:
		ici = [int(position["x"]), int(position["y"])]
	except (TypeError, KeyError, ValueError):
		return False
	return any(isinstance(c, (list, tuple)) and len(c) == 2 and list(c) == ici for c in cases)


def _ids_presents(character: dict) -> list:
	"""Les ids tirés à l'entrée. ⚠️ Aucune migration (Conventions §4) : un personnage
	sauvegardé AVANT le cumul porte `character: id|None` et non `characters: [...]` — il
	continue de tourner, avec son unique PNJ, jusqu'à son prochain déplacement."""
	present = (character or {}).get("pnj_present") or {}
	ids = present.get("characters")
	if isinstance(ids, list):
		return [pnj_id for pnj_id in ids if pnj_id]
	pnj_id = present.get("character")
	return [pnj_id] if pnj_id else []


# Entrée `pnj` marquée `reste_la_visite: true` : une fois TIRÉE à l'entrée (condition tenue), elle reste
# rendue jusqu'au départ du lieu même si sa condition cesse de tenir — la scène que l'action vient
# de clore se finit (Ana, Échidna et Aélis devant la porte scellée : poser l'écaille livre le transport
# qui conditionne leur présence ; sans cela, « Regarder » répondait « Personne à qui parler ici » et
# Échidna ne pouvait plus remettre son relevé). `pnj_present` étant vidé au premier déplacement réel
# (Conventions §6), la visite suivante repasse par la condition. Le TIRAGE, lui, la garde toujours.
CLE_RESTE_LA_VISITE = "reste_la_visite"


def _entrees_relues(lieu_doc: dict, marchand_fn, condition_fn, presents: set) -> list:
	"""`entrees_pnj` à la RELECTURE du tirage : même chokepoint, sauf qu'une entrée
	`reste_la_visite` déjà tirée (`presents`) passe sans repasser sa condition."""
	explicites = (lieu_doc or {}).get("pnj") or []
	if not explicites:
		return entrees_pnj(lieu_doc, marchand_fn, condition_fn)
	return [e for e in explicites if _entree_visible(e, condition_fn)
			or (isinstance(e, dict) and e.get(CLE_RESTE_LA_VISITE) is True and e.get("character") in presents)]


def entrees_pnj_actives(character: dict, lieu_doc: dict, marchand_fn=None,
						condition_fn=None, toutes_cases: bool = False) -> list:
	"""Les entrées `pnj` du lieu correspondant au tirage persisté, dans l'ordre du lieu.
	Liste vide si le tirage est périmé, si personne n'est là, ou si le lieu n'a pas de pnj ;
	une entrée retirée de la donnée depuis le tirage disparaît d'elle-même.

	⚠️ Le filtre `conditions` joue ICI AUSSI, et pas seulement au tirage : `pnj_present` est
	un champ TRANSITOIRE persisté, et `poser_pnj_present` est un no-op tant qu'on reste dans
	le lieu. Un PNJ tiré alors que sa condition tenait continuerait donc de parler après
	qu'elle a cessé de tenir. La condition est autoritative à la LECTURE.

	Même chose pour `cases` : seuls les PNJ de la case du personnage sont rendus — sauf
	`toutes_cases=True` (tirage des offres à l'entrée : un donneur posté ailleurs dans la cité
	propose sa course quand on le rejoint). Filtré AVANT le dédoublonnage : deux entrées d'un
	même PNJ à des cases différentes le placent à chacune."""
	present = (character or {}).get("pnj_present") or {}
	lieu_id = (lieu_doc or {}).get("_id")
	if not lieu_id or present.get("lieu") != lieu_id:
		return []
	presents = set(_ids_presents(character))
	if not presents:
		return []
	# ⚠️ UNE entrée par PNJ, la première : un lieu peut lister plusieurs variantes d'identité
	# (nom, portrait) du MÊME doc — quatre tenancières au Garde-manger des 3 fées. Sous
	# l'ancienne règle « la première entrée qui passe gagne », les suivantes étaient
	# inatteignables ; les rendre toutes ferait quatre boutons pour un seul interlocuteur.
	vues, retenues = set(), []
	for e in _entrees_relues(lieu_doc, marchand_fn, condition_fn, presents):
		pnj_id = e.get("character")
		if (pnj_id in presents and pnj_id not in vues
				and (toutes_cases or sur_sa_case(e, (character or {}).get("position")))):
			vues.add(pnj_id)
			retenues.append(e)
	return retenues


def entree_pnj_active(character: dict, lieu_doc: dict, marchand_fn=None,
					  condition_fn=None, pnj_id: str | None = None) -> dict | None:
	"""L'entrée d'UN des PNJ présents, ou None. Avec `pnj_id`, celle de CE PNJ (le dialogue
	adresse explicitement son interlocuteur — plusieurs peuvent être là) ; sans lui, la
	première présente, dans l'ordre du lieu."""
	actives = entrees_pnj_actives(character, lieu_doc, marchand_fn, condition_fn)
	if pnj_id:
		return next((e for e in actives if e.get("character") == pnj_id), None)
	return actives[0] if actives else None


def nom_effectif(entree: dict, pnj_doc: dict) -> str:
	"""Nom sous lequel CE lieu présente le PNJ : l'entrée du lieu prime (une boutique nomme son
	tenancier — « Lucinda Mortecroix » à La Flèche d'Argent), repli sur le doc générique.

	⚠️ Source unique du nom affiché : un dialogue de PNJ **générique** ne doit JAMAIS citer un
	nom en dur (le doc est partagé par toutes les boutiques de la catégorie, et chacune peut
	renommer son tenancier) — il utilise le placeholder `{pnj}`, posé depuis ici par le router."""
	return (entree or {}).get("nom") or (pnj_doc or {}).get("nom", "???")


def nom_pnj_du_lieu(lieu_doc: dict, get_doc_fn, marchand_fn=None) -> str | None:
	"""Nom effectif du PNJ d'un lieu qu'on ne visite PAS (le destinataire d'une livraison, le
	donneur d'une course) : on ne peut pas s'appuyer sur le tirage de présence, on prend donc
	la PREMIÈRE entrée du lieu — l'ordre de la liste vaut priorité, comme dans
	`tirer_pnj_present`. None si personne ne tient ce lieu."""
	for entree in entrees_pnj(lieu_doc, marchand_fn):
		pnj_id = entree.get("character")
		if not pnj_id:
			continue
		return nom_effectif(entree, get_doc_fn(pnj_id) or {})
	return None


def resume_presences(lieu_doc: dict) -> list:
	"""Résumé des entrées `pnj` d'un lieu pour l'ÉDITEUR de carte — la vue inverse « ce PNJ
	apparaît aussi dans… » : `[{character, nom?, probabilite, conditionne}]`, dans l'ordre
	du lieu.

	⚠️ Ne publie QUE ces clés : `progeniture`, `description`, `montures` n'ont rien à faire
	dans les options chargées à chaque ouverture de formulaire.
	`probabilite` est lue comme au tirage (`tirer_pnjs_presents`) : absente ou illisible ⇒ 1.0.
	Les `conditions` ne sont pas évaluées (aucun personnage) : on dit seulement qu'il y en a.
	Le tenancier IMPLICITE d'une boutique sans champ `pnj` n'y figure pas."""
	resume = []
	for entree in (lieu_doc or {}).get("pnj") or []:
		if not isinstance(entree, dict) or not entree.get("character"):
			continue
		try:
			proba = float(entree.get("probabilite", 1.0))
		except (TypeError, ValueError):
			proba = 1.0
		item = {"character": entree["character"], "probabilite": proba,
				"conditionne": bool(entree.get("conditions"))}
		if entree.get("nom"):
			item["nom"] = entree["nom"]
		resume.append(item)
	return resume


def pnj_payload(entree: dict, pnj_doc: dict) -> dict:
	"""Payload de rendu du PNJ présent (template /play + panneau de dialogue).
	Nom/portrait/description : l'entrée du lieu prime (identité propre à la boutique), repli
	doc PNJ. C'est ce qui permet de donner un tenancier NOMMÉ à un magasin tout en réutilisant
	le doc — et donc le dialogue — générique de sa catégorie."""
	return {
		"character": (pnj_doc or {}).get("_id") or entree.get("character"),
		"nom": nom_effectif(entree, pnj_doc),
		"portrait": entree.get("portrait") or (pnj_doc or {}).get("portrait"),
		"image_lieu": entree.get("image"),
		"description": entree.get("description") or (pnj_doc or {}).get("description", ""),
	}


# ---------------------------------------------------------------------------
# Contexte & conditions de dialogue
# ---------------------------------------------------------------------------

def _lieux_cites(pnj_doc: dict) -> set:
	"""Tous les lieux référencés par les conditions de l'arbre + gratuit_si des services
	(pour ne résoudre que les relations utiles)."""
	lieux = set()
	for service in ((pnj_doc or {}).get("services") or {}).values():
		for lid in ((service or {}).get("gratuit_si") or {}).get("lieux") or []:
			lieux.add(lid)
	for cond in conditions_de_l_arbre(pnj_doc):
		filtre = cond.get("relation_min")
		lieux.update(l for l in ((filtre if isinstance(filtre, dict) else {}).get("lieux") or []) if isinstance(l, str))
	return lieux


def conditions_de_l_arbre(pnj_doc: dict, departs: bool = True):
	"""Chaque condition de l'arbre (dict non vide) : choix de tous les nœuds, `departs`, et les
	sous-clauses de tout `ou`, `gratuit_si.conditions` des services. SEUL parcours des conditions d'un dialogue."""
	dialogue = (pnj_doc or {}).get("dialogue") or {}
	porteurs = [c for noeud in (dialogue.get("noeuds") or {}).values() for c in (noeud or {}).get("choix") or []]
	if departs and isinstance(dialogue.get("departs"), list):
		porteurs += dialogue["departs"]
	file = [p.get("condition") for p in porteurs if isinstance(p, dict)]
	for service in ((pnj_doc or {}).get("services") or {}).values():
		gratuit = service.get("gratuit_si") if isinstance(service, dict) else None
		if isinstance(gratuit, dict) and isinstance(gratuit.get("conditions"), list):
			file += gratuit["conditions"]
	while file:
		cond = file.pop(0)
		if not isinstance(cond, dict) or not cond:
			continue
		yield cond
		if isinstance(cond.get("ou"), list):
			file = cond["ou"] + file


def cite_un_renom(pnj_doc: dict) -> bool:
	"""L'arbre teste-t-il un `renom_min` ? Le renom relit toutes les cotes du personnage : le router
	ne le calcule que pour ces arbres-là."""
	return any("renom_min" in cond for cond in conditions_de_l_arbre(pnj_doc))


def contexte_dialogue(character: dict, pnj_doc: dict, relation_value_fn,
					  flags: dict | None = None, placeholders: dict | None = None,
					  quetes_reussies: set | None = None,
					  quetes_actives: set | None = None,
					  donjons_commission: set | None = None,
					  events_etat: dict | None = None,
					  periode: str | None = None,
					  quetes_echouees: set | None = None,
					  quetes_en_retard: set | None = None,
					  renoms: dict | None = None,
					  clause_fn=None) -> dict:
	"""Contexte d'évaluation des conditions : relations du personnage avec les lieux
	cités par l'arbre/les services (`relation_value_fn(lieu_id) -> int`, injectée par le
	router) + raison d'intro éventuelle. Ajoute aussi `prenom` pour les placeholders.

	`flags` = booléens d'état supplémentaires que les conditions peuvent tester (ex.
	`transport_offert`, `transport_a_livrer`) ; `placeholders` = valeurs à substituer dans
	les textes (ex. `{destination}`, `{direction}`) ; `quetes_reussies` / `quetes_actives` =
	les ids des quêtes menées à bien et de celles EN COURS, que testent les conditions
	`quete_reussie` et `quete_active`. Tous sont fournis par le router, qui seul connaît le
	lieu courant et l'état des quêtes.

	⚠️ Les deux ensembles de quêtes sont INJECTÉS, jamais calculés ici (le router appelle
	`quetes.quetes_reussies` / `quetes.quetes_actives_ids`) : ce module n'importe que `random`
	et `models.character_stats`, et y brancher `utils.quetes` tirerait bois/marche/
	recrutement/db dans un module minimal. Même arbitrage que le commentaire d'import de
	`utils/acces.py`, et même seam que `relation_value_fn`. ⚠️ Paramètres en DERNIER avec
	défaut : `contexte_dialogue` est appelé positionnellement par les tests existants."""
	relations = {}
	for lid in _lieux_cites(pnj_doc):
		try:
			relations[lid] = int(relation_value_fn(lid))
		except (TypeError, ValueError):
			relations[lid] = 0
	return {
		"relations": relations,
		"intro_raison": ((character or {}).get("intro") or {}).get("raison"),
		"prenom": (character or {}).get("prenom", ""),
		"flags": dict(flags or {}),
		"placeholders": dict(placeholders or {}),
		"quetes_reussies": set(quetes_reussies or ()),
		"quetes_actives": set(quetes_actives or ()),
		"quetes_echouees": set(quetes_echouees or ()),
		"quetes_en_retard": set(quetes_en_retard or ()),
		# Lu par la condition `passages` (cf. « Passages dans un lieu »).
		"passages": dict((character or {}).get("passages") or {}),
		# Lu par la condition `rang_min` (rang de guilde PAR CITÉ).
		"rangs_guilde": dict((character or {}).get("rangs_guilde") or {}),
		# Lu par la condition `offre` : ids des offres que ce PNJ tient maintenant, posés sur
		# la VUE du doc par `utils/offres.vue_pnj` (jamais en base).
		"offres_retenues": set((pnj_doc or {}).get("_offres_retenues") or ()),
		# Lu par la condition `commission_donjon` : donjon(s) visé(s) par la commission
		# d'éradication EN COURS (ids générés, donc innommables par `quete_active`). Injecté
		# par le router (`donjon.donjon_de_lieu`), même seam que les quêtes.
		"donjons_commission": set(donjons_commission or ()),
		# Lu par la condition `enigme_resolue` : énigmes résolues, sur le doc personnage (aucune
		# lecture DB), cf. utils/enigmes.py.
		"enigmes_resolues": enigmes.resolues(character),
		# Lu par la condition `caract_min` : caractéristiques BRUTES (convention 3 — un buff
		# n'ouvre jamais une réplique).
		"caracts_brutes": dict((character or {}).get("caracteristiques_current") or {}),
		# Lu par la condition `event` : {event_id: {jours, enigme}} (`calendrier.etats_events`),
		# INJECTÉ par le router, qui seul lit les docs et l'heure (même seam que les quêtes).
		"events": dict(events_etat or {}),
		# Lu par la condition `periode` : « jour » / « nuit » (`calendrier.periode_effective`),
		# INJECTÉE par le router comme les événements ; absente ⇒ toute condition `periode` est fausse.
		"periode": periode,
		# Lu par la condition `renom_min` : {cité: valeur} (`renom.renoms`), INJECTÉ par le router
		# si l'arbre en teste un (`cite_un_renom`) ; absent ⇒ renom nul partout.
		"renoms": dict(renoms or {}),
		# Évalue une clause du vocabulaire des LIEUX (`acces.clauses_remplies` sur ce personnage),
		# INJECTÉE par le router, appelée seulement si l'arbre en pose une ; absente ⇒ faux.
		"clause_fn": clause_fn,
		# Lus par les JETS de caractéristique d'un choix (`jet`) : résultats déjà tirés, clés
		# `cle_jet` — la chance et le « déjà tenté » du libellé en dépendent.
		"pnj_id": (pnj_doc or {}).get("_id"),
		"jets_dialogue": dict((character or {}).get("jets_dialogue") or {}),
	}


# Clés de `condition` traitées comme des FORMES STRUCTURÉES ; tout le reste est un flag
# booléen du contexte. Le linter (`utils/lint_dialogues`) lit cet ensemble.
CONDITIONS_STRUCTUREES = frozenset({
	"relation_min", "intro_raison", "quete_reussie", "quete_active", "passages", "rang_min",
	"offre", "commission_donjon", "enigme_resolue", "caract_min", "event", "periode",
	"quete_echouee", "quete_retard", "renom_min",
	"item", "quete_reussie_cite", "combat_gagne", "gardien_a_son_poste", "lieu_visite",
	"marque_dialogue", "ou"})

# ⚠️ UN SEUL vocabulaire pour les dialogues et les lieux (barrière `acces`, présence d'un PNJ) :
# `acces.CONDITIONS_CONNUES` = cet ensemble, moins ce qui parle du PNJ à qui l'on s'adresse
# (verrouillé par tests/test_conditions_communes.py).
CONDITIONS_DU_PNJ = frozenset({"offre"})
# Celles que le dialogue confie à l'évaluateur des lieux (`contexte["clause_fn"]`).
CONDITIONS_PAR_CLAUSE = frozenset({"item", "quete_reussie_cite", "combat_gagne", "gardien_a_son_poste", "lieu_visite",
								   "marque_dialogue"})
# Filtres de `quete_active` qui décrivent une quête sans la nommer : même délégation.
QUETE_ACTIVE_DESCRIPTIFS = frozenset({"lieu", "types", "giver_categorie", "cible", "objectif_atteint"})
RELATION_MIN_CLES = frozenset({"lieux", "seuil"})


def quete_decrite(cle: str, filtre) -> bool:
	"""Un `quete_active` qui DÉCRIT sa quête (type, cible, donneur…), forme venue des barrières ; sans aucun
	filtre, « une quête quelconque en cours »."""
	return cle == "quete_active" and isinstance(filtre, dict) and (
		bool(QUETE_ACTIVE_DESCRIPTIFS & set(filtre)) or not set(filtre) - {"attendu"})


def relation_min_ok(filtre, relation_fn) -> bool:
	"""Condition `relation_min: {lieux: [...], seuil?}` : OU sur les lieux, seuil par défaut
	`PNJ_REPUTATION_SEUIL`. PARTAGÉ dialogues / lieux. `relation_fn(lieu_id) -> int`. Fail-closed."""
	if not isinstance(filtre, dict) or not isinstance(filtre.get("lieux"), list):
		return False
	seuil = filtre.get("seuil", character_stats.PNJ_REPUTATION_SEUIL)
	if isinstance(seuil, bool) or not isinstance(seuil, (int, float)):
		return False
	return any(relation_fn(lid) >= seuil for lid in filtre["lieux"] if isinstance(lid, str))


def _clause_du_lieu_ok(clause: dict, contexte: dict) -> bool:
	evaluer = contexte.get("clause_fn")
	return bool(evaluer and evaluer(clause))


def _seuils_caract(filtre) -> dict | None:
	"""`{stat: seuil}` d'une condition `caract_min` bien formée, None sinon : objet non vide,
	chaque clé dans `exigence_caract.STATS`, chaque seuil un entier > 0 (jamais un booléen)."""
	if not isinstance(filtre, dict) or not filtre:
		return None
	for stat, seuil in filtre.items():
		if stat not in exigence_caract.STATS or isinstance(seuil, bool) \
				or not isinstance(seuil, int) or seuil <= 0:
			return None
	return filtre


def caract_min_ok(filtre, caracts_brutes) -> bool:
	"""Condition `caract_min` = `{stat: seuil}`, ET logique, bornes INCLUSES, sur les caracts
	BRUTES (`caracteristiques_current`). ⚠️ FAIL-CLOSED : un filtre mal formé (stat inconnue,
	seuil non entier ou ≤ 0, objet vide) masque le choix — le linter le signale
	(`acces.fautes_condition`)."""
	seuils = _seuils_caract(filtre)
	if seuils is None:
		return False
	caracts_brutes = caracts_brutes or {}
	for stat, seuil in seuils.items():
		try:
			valeur = int(caracts_brutes.get(stat, 0) or 0)
		except (TypeError, ValueError):
			return False
		if valeur < seuil:
			return False
	return True


def stats_de_condition(condition: dict | None) -> list:
	"""Stats d'une condition `caract_min` bien formée, dans l'ordre de `exigence_caract.STATS`
	— la marque « [Int] » du choix, DÉRIVÉE de la condition comme les pastilles « ! » / « ? »
	(aucune donnée à écrire, la marque ne peut pas mentir). Vide sinon."""
	seuils = _seuils_caract((condition or {}).get("caract_min"))
	if seuils is None:
		return []
	return [s for s in exigence_caract.STATS if s in seuils]

# Les deux conditions qui nomment une QUÊTE : même forme `{id, attendu}`, même sémantique
# fail-closed, seul l'ensemble consulté change — d'où UN prédicat partagé plutôt que deux
# copies qui finiraient par diverger sur le traitement d'un filtre mal formé.
# ⚠️ Elles sont COMPLÉMENTAIRES et non contraires : une quête jamais acceptée est absente des
# DEUX. C'est leur CONJONCTION en `attendu: false` qui dit « tant qu'on ne m'a pas encore
# confié ceci » — `quete_reussie` seul laisserait le choix visible pendant toute la mission,
# `quete_active` seul le laisserait revenir une fois la mission rendue.
CONDITIONS_QUETE = {
	"quete_reussie": "quetes_reussies",
	"quete_active": "quetes_actives",
	"quete_echouee": "quetes_echouees",
	"quete_retard": "quetes_en_retard",
}


def _quete_nommee_ok(filtre, ids) -> bool:
	"""Prédicat PARTAGÉ de `quete_reussie` et `quete_active`, toutes deux de la forme
	`{"id": "quete:xxx", "attendu": true|false}`.

	Elles testent une quête NOMMÉE, et c'est ce qui les distingue des flags
	`escorte_accomplie` / `transport_accompli` / `escorte_en_cours` : ceux-là sont dérivés de
	l'offre portée par le PNJ à qui l'on PARLE, donc toujours faux chez un tiers. Ici
	n'importe quel PNJ peut réagir à n'importe quelle quête — c'est ce qui permet à deux
	paladins de ne parler d'une rescapée qu'une fois qu'un autre PNJ l'a fait ramener, et à
	un réceptionniste de cesser d'annoncer une mission que son maître a déjà confiée.

	`attendu` absent ⇒ True. La forme `attendu: false` est le seul moyen d'exprimer une
	NÉGATION dans une condition de dialogue — `condition_ok` n'en a pas pour les formes
	structurées, et le couple de flags complémentaires (`acces_libere`/`acces_menace`) ne peut
	pas porter d'id.

	⚠️ FAIL-CLOSED : un filtre mal formé (pas un dict, `id` absent ou non textuel) masque le
	choix au lieu de l'afficher. Même arbitrage que pour un flag inconnu, et pour la même
	raison : le garde-fou contre le contenu muet est le LINTER, pas une permissivité du
	moteur — un choix qui s'affiche à tort révélerait l'intrigue, un choix masqué se voit.

	LISTE de filtres = ET : chacun doit tenir. Seul moyen de nommer DEUX quêtes sous la même clé
	(« Jumièges réussie ET la pièce pas encore réussie ») — un dict n'a qu'une clé `quete_reussie`,
	et `dict(AVANT, quete_reussie=…)` en écrasait la négation (choix rouvert pour toujours).
	Liste vide ⇒ faux (fail-closed, comme un filtre mal formé)."""
	if isinstance(filtre, list):
		return bool(filtre) and all(_quete_nommee_ok(f, ids) for f in filtre)
	if not isinstance(filtre, dict):
		return False
	quete_id = filtre.get("id")
	if not quete_id or not isinstance(quete_id, str):
		return False
	attendu = filtre.get("attendu", True)
	if not isinstance(attendu, bool):
		return False
	return (quete_id in (ids or set())) is attendu


def condition_ok(condition: dict | None, contexte: dict) -> bool:
	"""Évalue une condition de choix. Sans condition → True. `relation_min` = OU logique
	sur les lieux (une relation ≥ seuil suffit) ; `intro_raison` = égalité stricte ;
	`quete_reussie` / `quete_active` = état d'une quête NOMMÉE ; `passages` = nombre
	d'entrées dans un lieu, entre deux bornes (`passages_ok`) ; `rang_min` = rang de guilde
	dans une cité (`{cite, rang}`, `acces.rang_min_satisfait`) ; toute autre clé est un **flag
	booléen** du contexte (ex. `transport_offert`) — un flag absent vaut False, ce qui masque
	le choix."""
	if not condition:
		return True
	if "relation_min" in condition:
		relations = contexte.get("relations") or {}
		if not relation_min_ok(condition["relation_min"], lambda lid: relations.get(lid, 0)):
			return False
	for cle in CONDITIONS_PAR_CLAUSE & set(condition):
		if not _clause_du_lieu_ok({cle: condition[cle]}, contexte):
			return False
	if "ou" in condition:
		# Même forme que dans une barrière : liste NON VIDE de clauses d'UNE clé, dont une au moins tient.
		sous = condition["ou"]
		if not isinstance(sous, list) or not any(
				isinstance(c, dict) and len(c) == 1 and condition_ok(c, contexte) for c in sous):
			return False
	if "intro_raison" in condition:
		if contexte.get("intro_raison") != condition["intro_raison"]:
			return False
	for cle, source in CONDITIONS_QUETE.items():
		if cle not in condition:
			continue
		filtres = condition[cle] if isinstance(condition[cle], list) else [condition[cle]]
		if not filtres or not all(
				_clause_du_lieu_ok({cle: f}, contexte) if quete_decrite(cle, f)
				else _quete_nommee_ok(f, contexte.get(source)) for f in filtres):
			return False
	if "passages" in condition and not passages_ok(contexte.get("passages"), condition["passages"]):
		return False
	if "rang_min" in condition:
		# MÊME comparateur que la barrière de lieu et l'offre d'escorte (`{cite, rang}`,
		# fail-closed) : un seul vocabulaire de rang dans tout le jeu. Import paresseux —
		# `acces` importe ce module (`passages_ok`), et ce module reste minimal.
		from utils import acces
		if not isinstance(condition["rang_min"], dict) or not acces.rang_min_satisfait({"rangs_guilde": contexte.get("rangs_guilde")},
										condition["rang_min"]):
			return False
	if "offre" in condition:
		# L'offre NOMMÉE est-elle celle que ce PNJ tient maintenant pour son service ? Départage
		# deux choix conditionnés sur le même flag (`transport_offert`…) quand le PNJ porte
		# plusieurs `offres` (utils/offres.py). Fail-closed : id non textuel ⇒ faux.
		qid = condition["offre"]
		if not isinstance(qid, str) or qid not in (contexte.get("offres_retenues") or ()):
			return False
	if "commission_donjon" in condition:
		# Une commission d'éradication EN COURS vise-t-elle une salle de CE donjon ? Les ids de
		# commission sont générés : seule cette forme permet à un tiers (Borin) d'y réagir.
		# Fail-closed : id non textuel ⇒ faux.
		did = condition["commission_donjon"]
		if not isinstance(did, str) or did not in (contexte.get("donjons_commission") or ()):
			return False
	if "enigme_resolue" in condition:
		# Une énigme NOMMÉE est-elle résolue ? Même forme `{id, attendu}` et même prédicat
		# fail-closed que les quêtes nommées : un seul vocabulaire de négation.
		if not _quete_nommee_ok(condition["enigme_resolue"], contexte.get("enigmes_resolues")):
			return False
	if "caract_min" in condition and not caract_min_ok(condition["caract_min"], contexte.get("caracts_brutes")):
		return False
	if "event" in condition:
		# Un événement des cités : prédicat PARTAGÉ avec les barrières (`calendrier.event_ok`).
		from utils import calendrier
		filtre = condition["event"]
		eid = filtre.get("id") if isinstance(filtre, dict) else None
		if not calendrier.event_ok(filtre, (contexte.get("events") or {}).get(eid)):
			return False
	if "periode" in condition:
		# Jour ou nuit de Telluris : prédicat PARTAGÉ avec les barrières (`calendrier.periode_ok`).
		from utils import calendrier
		if not calendrier.periode_ok(condition["periode"], contexte.get("periode")):
			return False
	if "renom_min" in condition:
		# Palier de renom dans une cité : prédicat PARTAGÉ avec les barrières (`renom.condition_ok`).
		from utils import renom
		if not renom.condition_ok(condition["renom_min"], contexte.get("renoms")):
			return False
	flags = contexte.get("flags") or {}
	for cle, attendu in condition.items():
		if cle in CONDITIONS_STRUCTUREES:
			continue
		if bool(flags.get(cle)) is not bool(attendu):
			return False
	return True


# ---------------------------------------------------------------------------
# Marques « ! » / « ? » d'un choix et d'un nœud
# ---------------------------------------------------------------------------
# Convention MMO : « ! » = une offre neuve t'attend ici, « ? » = une quête en cours attend
# une remise ou une rencontre. La marque d'un choix est DÉRIVÉE de sa condition, jamais
# authorée : un choix n'est affiché que si `condition_ok` passe, donc si sa condition cite
# `transport_offert`, c'est que le flag est vrai. Aucune donnée à éditer, aucune migration,
# et la marque ne peut pas mentir.

MARQUE_OFFRE = "!"
MARQUE_RAPPORT = "?"

# ⚠️ Sous-ensembles STRICTS de `lint_dialogues.FLAGS_CONNUS` (épinglé par un test) : un flag
# mal orthographié ici vaudrait False en silence et la marque ne s'afficherait jamais.
FLAGS_OFFRE = frozenset({
	"transport_offert", "escorte_offerte", "secours_offert", "rang_offert",
	"commission_offerte", "acces_ouvrable", "apport_offert",
})
FLAGS_RAPPORT = frozenset({
	"transport_a_livrer", "transport_a_rapporter",
	"rang_a_rapporter", "commission_a_rapporter", "acces_accompli",
	"rang_apport_possible", "apport_possible",
})


def marque_de_condition(condition: dict | None) -> str | None:
	"""La marque d'un choix, dérivée de sa CONDITION. None quand rien n'attend le joueur.

	⚠️ `{"transport_offert": false}` est un VERROU, pas une offre : `condition_ok` compare
	`bool(flags.get(cle)) is not bool(attendu)`, donc une condition peut exiger l'ABSENCE du
	flag. Toute entrée dont `attendu` est faux est ignorée — sinon le nœud « rien à te
	proposer aujourd'hui » porterait un « ! ».

	⚠️ `relation_min` / `intro_raison` ne sont pas des flags : ils sortent d'eux-mêmes du
	test `cle in FLAGS_*`, mais leur `attendu` est un dict (donc truthy) — c'est bien
	l'appartenance aux deux frozensets qui décide, pas la véracité.

	`!` prime sur `?` : un choix qui offre ET attend un rapport annonce l'offre."""
	if not condition:
		return None
	rapport = False
	for cle, attendu in condition.items():
		if not attendu:
			continue
		if cle in FLAGS_OFFRE:
			return MARQUE_OFFRE
		if cle in FLAGS_RAPPORT:
			rapport = True
	return MARQUE_RAPPORT if rapport else None


def _choix_visibles(pnj_doc: dict, noeud_id: str, contexte: dict) -> list:
	"""Choix BRUTS (docs de donnée, pas la vue client) de ce nœud dont la condition passe.

	⚠️ Filtre UNIQUE, consommé par `noeud_client` ET `marque_noeud` : deux boucles de
	filtrage divergeraient un jour, et le badge cesserait de correspondre au contenu du
	panneau."""
	noeud = (((pnj_doc or {}).get("dialogue") or {}).get("noeuds") or {}).get(noeud_id)
	if not noeud:
		return []
	from utils import horaires    # boutique close la nuit : commerce masqué (dialogue « à la porte »)
	flags = contexte.get("flags") or {}
	return [
		choix for choix in (noeud.get("choix") or [])
		if choix.get("id") and condition_ok(choix.get("condition"), contexte)
		and not horaires.choix_clos(choix, flags)
	]


def marque_noeud(pnj_doc: dict, noeud_id: str, contexte: dict) -> str | None:
	"""La plus forte marque des choix VISIBLES de ce nœud — donc la marque du bouton 🗣 quand
	on la calcule sur le nœud de départ effectif.

	⚠️ Dérivée des CHOIX et non des flags bruts : `any(flags[f] for f in FLAGS_OFFRE)`
	promettrait un « ! » à un PNJ qui n'a aucune branche pour l'exploiter. La promesse tenue
	est « badge ! ⇒ en entrant, je trouve un choix ! ». Bénéfice gratuit : sous `delai_min`,
	`noeud_depart_effectif` sert `noeud_attente`, dont les choix ne portent rien → aucun badge."""
	marque = None
	for choix in _choix_visibles(pnj_doc, noeud_id, contexte):
		m = marque_de_condition(choix.get("condition"))
		if m == MARQUE_OFFRE:
			return MARQUE_OFFRE
		if m == MARQUE_RAPPORT:
			marque = MARQUE_RAPPORT
	return marque


# ---------------------------------------------------------------------------
# Navigation de l'arbre
# ---------------------------------------------------------------------------

# Espace insécable des guillemets français, posée AU RENDU et jamais dans la donnée : les
# docs `pnj:*` gardent des espaces ordinaires, lisibles et éditables à la main dans /admin.
#
# ⚠️ C'est le CARACTÈRE U+00A0, surtout pas l'entité `&nbsp;` : le texte du nœud est écrit
# par le client en **`textContent`** (`renderPnjNoeud`, play_town_telluris.html) — une entité
# HTML y serait affichée telle quelle, « &nbsp;Bonjour » en toutes lettres, sur les 1874
# guillemets du contenu. Les libellés de choix, eux, partent en `innerHTML` : le caractère
# est la seule forme qui rende correctement dans LES DEUX chemins.
#
# ⚠️ U+00A0 et non U+202F (l'espace fine que préconise l'Imprimerie nationale) : c'est
# l'équivalent exact de `&nbsp;`, et sa couverture est totale dans les polices. Changer de
# finesse ne demande que de toucher cette constante.
ESPACE_INSECABLE = " "


def _espaces_insecables(texte: str) -> str:
	"""Colle les guillemets français à ce qu'ils encadrent : `« ` → `« `, ` »` → ` »`.

	Empêche un guillemet de se retrouver seul en fin de ligne. ⚠️ IDEMPOTENT : après la
	première passe il ne reste plus d'espace ordinaire adjacente, donc rejouer ne fait rien
	— et un texte déjà saisi avec des insécables n'est pas touché. ⚠️ Appliqué APRÈS la
	substitution des placeholders : une enseigne ou un nom de PNJ injecté qui porterait des
	guillemets en bénéficie aussi (`« Impitoyable »`, les qualificatifs de chasse)."""
	if not texte:
		return texte
	return (texte
			.replace("« ", "«" + ESPACE_INSECABLE)
			.replace(" »", ESPACE_INSECABLE + "»"))


def _substituer(texte: str, contexte: dict, soin: dict | None) -> str:
	"""Placeholders {prenom} / {cout} (coût effectif du soin, « gratuit » si offert), plus
	toute clé de `contexte["placeholders"]` posée par le router (ex. {destination},
	{direction}, {repere}, {delai}, {xp} pour les quêtes de transport).

	CHOKEPOINT de rendu du texte de dialogue : le texte du nœud ET chaque libellé de choix y
	passent (`noeud_client`), et rien d'autre n'atteint le client. C'est donc ici, et nulle
	part ailleurs, que se pose la typographie."""
	if not texte:
		return ""
	texte = texte.replace("{prenom}", str(contexte.get("prenom", "")))
	if "{cout}" in texte:
		if soin and not soin.get("gratuit") and soin.get("cout_cuivre", 0) > 0:
			cout = f"{soin['cout_cuivre']} cuivre"
		else:
			cout = "gratuit"
		texte = texte.replace("{cout}", cout)
	for cle, valeur in (contexte.get("placeholders") or {}).items():
		texte = texte.replace("{" + str(cle) + "}", str(valeur))
	return _espaces_insecables(texte)


# ---------------------------------------------------------------------------
# Jets de caractéristique d'un choix
# ---------------------------------------------------------------------------
# Un choix peut porter `jet` = {"stat", "difficulte", "succes", "echec", "retenter_apres"?} :
# le joueur TENTE (persuader, intimider, mentir…), le serveur tire un d100 sur la
# caractéristique BRUTE du personnage (convention 3 : un buff ne fait pas réussir), et la
# suite est le nœud `succes` ou `echec` — jamais `next`.
#   • seuil = 50 + caract − difficulté, borné à [5, 95] : l'idiome des jets d100 du jeu
#     (`pieges.seuil_detection`) ; jet ≤ seuil = réussite ;
#   • le résultat est MÉMORISÉ sur le personnage (`jets_dialogue[cle_jet]`) : rouvrir le
#     dialogue rejoue la même issue, sans nouveau tirage — sinon tenter jusqu'à réussir
#     viderait le risque de son sens. `retenter_apres` (secondes) rouvre un nouveau tirage
#     une fois ce délai passé ; absent, la première issue est définitive ;
#   • le client ne reçoit que la stat, la chance (%) et l'issue déjà acquise, jamais la
#     difficulté ni les nœuds.
JET_SEUIL_BASE = 50
JET_SEUIL_MIN, JET_SEUIL_MAX = 5, 95          # idiome des jets d100 (pieges.seuil_detection)
JET_CLES = frozenset({"stat", "difficulte", "succes", "echec", "retenter_apres"})


def jet_de(choix: dict | None) -> dict | None:
	"""Bloc `jet` normalisé d'un choix, None s'il est absent ou mal formé (FAIL-CLOSED : le
	linter le signale, et le choix retombe alors sur `next`)."""
	brut = (choix or {}).get("jet")
	if not isinstance(brut, dict):
		return None
	stat, succes, echec = brut.get("stat"), brut.get("succes"), brut.get("echec")
	if stat not in exigence_caract.STATS or not isinstance(succes, str) or not succes \
			or not isinstance(echec, str) or not echec:
		return None
	diff = brut.get("difficulte", 0)
	if isinstance(diff, bool) or not isinstance(diff, int):
		return None
	retenter = brut.get("retenter_apres")
	if retenter is not None and (isinstance(retenter, bool) or not isinstance(retenter, int) or retenter < 0):
		return None
	return {"stat": stat, "difficulte": diff, "succes": succes, "echec": echec, "retenter_apres": retenter}


def seuil_jet(jet: dict, caracts_brutes: dict | None) -> int:
	"""Seuil d100 du jet : 50 + caract BRUTE − difficulté, borné à [5, 95]."""
	try:
		valeur = int((caracts_brutes or {}).get(jet["stat"], 0) or 0)
	except (TypeError, ValueError):
		valeur = 0
	return max(JET_SEUIL_MIN, min(JET_SEUIL_MAX, JET_SEUIL_BASE + valeur - int(jet["difficulte"])))


def cle_jet(pnj_id, noeud_id, choix_id) -> str:
	return f"{pnj_id}|{noeud_id}|{choix_id}"


def jet_acquis(jets: dict | None, cle: str, jet: dict, now: int | None) -> dict | None:
	"""Résultat mémorisé encore valable, None sinon. Sans `retenter_apres`, il l'est toujours ;
	avec, jusqu'à ce délai après le tirage (`now` None ⇒ toujours valable)."""
	memo = (jets or {}).get(cle)
	if not isinstance(memo, dict) or not isinstance(memo.get("reussi"), bool):
		return None
	if jet.get("retenter_apres") is not None and now is not None:
		try:
			if int(now) - int(memo.get("at", 0)) >= int(jet["retenter_apres"]):
				return None
		except (TypeError, ValueError):
			return None
	return memo


def lancer_jet(character: dict, pnj_id, noeud_id: str, choix: dict, now: int,
			   rand_fn=random.randint) -> dict | None:
	"""Résout le jet d'un choix : issue mémorisée si elle vaut encore, sinon tirage d100
	(`rand_fn(1, 100)`, injecté) MÉMORISÉ sur `character` (muté, non sauvé — l'appelant
	persiste). Renvoie {stat, seuil, tirage, reussi, deja, suivant}, None sans jet valide."""
	jet = jet_de(choix)
	if not jet:
		return None
	cle = cle_jet(pnj_id, noeud_id, choix.get("id"))
	jets = character.setdefault("jets_dialogue", {})
	memo = jet_acquis(jets, cle, jet, now)
	if memo:
		reussi, tirage, seuil, deja = memo["reussi"], memo.get("tirage"), memo.get("seuil"), True
	else:
		seuil = seuil_jet(jet, character.get("caracteristiques_current"))
		tirage = int(rand_fn(1, 100))
		reussi, deja = tirage <= seuil, False
		jets[cle] = {"reussi": reussi, "tirage": tirage, "seuil": seuil, "at": int(now)}
	return {"stat": jet["stat"], "seuil": seuil, "tirage": tirage, "reussi": reussi,
			"deja": deja, "suivant": jet["succes"] if reussi else jet["echec"]}


def jet_client(choix: dict, noeud_id: str, contexte: dict) -> dict | None:
	"""Vue client du jet d'un choix : stat, chance en %, et issue déjà acquise (`acquis` :
	True / False, None si le jet reste à tenter). Jamais la difficulté ni les nœuds."""
	jet = jet_de(choix)
	if not jet:
		return None
	memo = jet_acquis(contexte.get("jets_dialogue"), cle_jet(contexte.get("pnj_id"), noeud_id, choix.get("id")),
					  jet, contexte.get("now"))
	return {"stat": jet["stat"], "chance": seuil_jet(jet, contexte.get("caracts_brutes")),
			"acquis": memo["reussi"] if memo else None}


def choix_ferme(choix: dict) -> bool:
	"""Le choix ne fait que fermer le dialogue : aucune `action`, aucun hook (`deplacer`,
	`enigme`, `saisie`, `rejouer`), aucun `jet`, et sa suite est `fin` ou absente. Le serveur
	n'y attache aucun effet (`fin` n'est pas un nœud : rien à armer)."""
	if any(choix.get(k) for k in ("action", "deplacer", "enigme", "influence", "saisie", "rejouer", "jet")):
		return False
	return choix.get("next") in (None, "", "fin")


def noeud_client(pnj_doc: dict, noeud_id: str, contexte: dict, soin: dict | None = None) -> dict | None:
	"""Nœud prêt à afficher : texte (variante `texte_gratuit` si le soin est offert),
	placeholders substitués, choix filtrés par condition (id + label + marqueur action
	booléen + `marque` « ! »/« ? » dérivée de la condition — jamais l'arbre entier ni les
	conditions elles-mêmes). None si le nœud n'existe pas."""
	noeuds = (((pnj_doc or {}).get("dialogue") or {}).get("noeuds") or {})
	noeud = noeuds.get(noeud_id)
	if not noeud:
		return None
	texte = noeud.get("texte", "")
	if soin and soin.get("gratuit") and noeud.get("texte_gratuit"):
		texte = noeud["texte_gratuit"]
	# ⚠️ Filtre PARTAGÉ avec `marque_noeud` : le badge du bouton 🗣 doit correspondre, choix
	# pour choix, à ce que le panneau affichera une fois ouvert.
	choix_visibles = [
		{
			"id": choix["id"],
			"label": _substituer(choix.get("label", ""), contexte, soin),
			"action": bool(choix.get("action")),
			# Verdict de la condition, jamais la condition elle-même (on n'expose pas l'arbre).
			"marque": marque_de_condition(choix.get("condition")),
			# Stats d'une condition `caract_min` (« [Int] » devant le libellé) : seules les clés,
			# jamais les seuils.
			"caract": stats_de_condition(choix.get("condition")),
			# Jet de caractéristique (`jet`) : stat, chance %, issue déjà acquise — rien d'autre.
			"jet": jet_client(choix, noeud_id, contexte),
			# Choix à SAISIE LIBRE : le client affiche un champ texte et envoie sa valeur en
			# `saisie` avec le `choix_id`.
			"saisie": bool(choix.get("saisie")),
			# Choix qui ne fait que CLORE : le client ferme le panneau sans requête. Le serveur ne
			# faisait rien pour lui, et le PNJ a pu partir entre-temps (Aélis rejoint le groupe à
			# l'acceptation et quitte les Archives) : le POST tombait en 404.
			"ferme": choix_ferme(choix),
		}
		for choix in _choix_visibles(pnj_doc, noeud_id, contexte)
	]
	vue = {
		"id": noeud_id,
		"texte": _substituer(texte, contexte, soin),
		"choix": choix_visibles,
	}
	# Illustration de la réplique : fichier de `towns/`, montré au-dessus du texte.
	if noeud.get("image"):
		vue["image"] = noeud["image"]
	return vue


def choix_valide(pnj_doc: dict, noeud_id: str, choix_id: str, contexte: dict) -> dict | None:
	"""Le choix demandé s'il existe dans ce nœud ET que sa condition passe (revalidation
	serveur — le client ne fait pas foi). None sinon (422 côté router)."""
	noeuds = (((pnj_doc or {}).get("dialogue") or {}).get("noeuds") or {})
	noeud = noeuds.get(noeud_id)
	if not noeud:
		return None
	for choix in noeud.get("choix") or []:
		if choix.get("id") == choix_id:
			return choix if condition_ok(choix.get("condition"), contexte) else None
	return None


# ---------------------------------------------------------------------------
# Délai de réouverture
# ---------------------------------------------------------------------------
# Un nœud peut porter `delai_min` (secondes) : l'atteindre ferme le dialogue de CE PNJ pour
# ce temps-là. La racine peut porter `noeud_attente`, servi à la place de `noeud_depart` tant
# que le délai court (refus PARLÉ — un silence serait indiscernable d'un bug).
#
# ⚠️ Le moteur ne connaît AUCUN « nœud de fin » : `fin` est une sentinelle de chaîne lue par
# le router, et le serveur ne sait jamais qu'une conversation s'achève — il sait seulement
# quel nœud il vient de RENDRE. Le délai s'arme donc au rendu du nœud qui le porte.
#
# État : character["dialogues_delais"][pnj_id] = {"jusqu": epoch, "noeud": id qui a armé} —
# une entrée par PNJ, écrasée à chaque armement. Forme calquée sur `laissez_passer` ;
# péremption PARESSEUSE par comparaison d'epoch (miroir de marche.marchandage_bloque), aucun
# tick de fond, aucune purge : une entrée échue est inerte. Champ absent ⇒ aucun délai.


def delai_min_de(pnj_doc: dict, noeud_id: str) -> int:
	"""Délai de réouverture (secondes) déclaré par ce nœud. 0 = aucun (champ absent, non
	numérique ou ≤ 0 — une valeur illisible ne verrouille rien)."""
	try:
		return max(0, int(_noeud(pnj_doc, noeud_id).get("delai_min", 0) or 0))
	except (TypeError, ValueError):
		return 0


def armer_delai(character: dict, pnj_id: str, pnj_doc: dict, noeud_id: str,
				now: int) -> dict | None:
	"""Arme le délai de ce PNJ si `noeud_id` en déclare un. Renvoie l'entrée posée, ou None
	si le nœud n'en porte pas — dans ce cas RIEN n'est écrit (pas même le dictionnaire).
	Mute sans sauvegarder : l'appelant persiste."""
	delai = delai_min_de(pnj_doc, noeud_id)
	if not delai or not pnj_id:
		return None
	entree = {"jusqu": int(now) + delai, "noeud": noeud_id}
	character.setdefault("dialogues_delais", {})[pnj_id] = entree
	return entree


def delai_restant(character: dict, pnj_id: str, now: int) -> int:
	"""Secondes restant avant que le dialogue de ce PNJ puisse rouvrir ; 0 = libre (aucun
	délai posé, ou déjà échu). ⚠️ Ne mute pas : un getter ne purge pas."""
	entree = ((character or {}).get("dialogues_delais") or {}).get(pnj_id) or {}
	try:
		return max(0, int(entree.get("jusqu", 0) or 0) - int(now))
	except (TypeError, ValueError):
		return 0


def _noeud(pnj_doc: dict, noeud_id: str) -> dict:
	"""Le nœud demandé, ou un dict vide (aucun accès à l'arbre ne doit lever)."""
	return (((pnj_doc or {}).get("dialogue") or {}).get("noeuds") or {}).get(noeud_id) or {}


def noeud_depart_effectif(pnj_doc: dict, restant: int, contexte: dict | None = None) -> str:
	"""Nœud par lequel ouvrir le dialogue : `noeud_attente` tant que le délai court, sinon le
	premier des `departs` dont la condition tient, sinon `noeud_depart`.

	`dialogue.departs = [{"condition": {...}, "noeud": id}, …]` : départs CONDITIONNELS, lus
	dans l'ordre, sous le MÊME `condition_ok` que les choix (flags et conditions structurées du
	`contexte`). Né pour le gardien qui reprend son poste (Auteur, 11/12/2026) : vaincu, il
	ouvre sur son nœud de retour (`{"acces_vaincu": true}`). Sans `contexte`, ignorés (aucun
	flag ne peut tenir) ; un départ sans condition ou vers un nœud inexistant est sauté — c'est
	le linter qui le signale.

	⚠️ Repli fail-OPEN assumé quand `noeud_attente` désigne un nœud INEXISTANT : `noeud_client`
	renverrait None, donc un PNJ muet dont le panneau se referme aussitôt — injouable, et
	indiscernable d'un bug. Le flag `dialogue_en_attente` reste posé de toute façon (les
	conditions verrouillent quand même) et c'est le linter qui attrape la référence morte."""
	dialogue = (pnj_doc or {}).get("dialogue") or {}
	depart = dialogue.get("noeud_depart", "accueil")
	attente = dialogue.get("noeud_attente")
	noeuds = dialogue.get("noeuds") or {}
	if restant > 0 and attente and attente in noeuds:
		return attente
	if contexte is not None:
		for d in dialogue.get("departs") or []:
			if (isinstance(d, dict) and d.get("noeud") in noeuds
					and isinstance(d.get("condition"), dict) and d["condition"]
					and condition_ok(d["condition"], contexte)):
				return d["noeud"]
	return depart


# ---------------------------------------------------------------------------
# Récompense de relation portée par un NŒUD
# ---------------------------------------------------------------------------
# Un nœud peut porter `relation` = {delta, lieu?, unique?} : le RENDRE fait bouger la
# réputation du joueur. C'est le seul chemin par lequel un auteur de dialogue peut toucher
# une relation depuis la DONNÉE (tous les autres — transport, marchandage, fidélité,
# renoncement — sont des chemins spécialisés écrits en dur).
#
# ⚠️ VERSÉ UNE SEULE FOIS. Un nœud reste atteignable tant que sa condition tient (le flag
# `acces_accompli` vaut vrai jusqu'au rapport à la guilde) : sans garde, fermer et rouvrir le
# panneau monterait la relation à 100. La clé du marqueur est DÉRIVÉE par défaut
# (`<pnj_id>:<noeud_id>`), donc un auteur qui n'y pense pas obtient quand même le
# comportement sûr ; `unique` (chaîne) la force quand deux nœuds partagent la récompense.
#
# La récompense se ROUVRE explicitement : un autre nœud porte `relation_reinit` = un id de
# nœud (ou une liste), et le rendre OUBLIE le versement — chez le gardien du donjon, c'est le
# nœud par lequel il fait descendre le joueur : redescendre, c'est repartir pour un tour.
# ⚠️ On nomme un NŒUD, jamais une clé brute : la clé est relue par `recompense_relation_de`,
# donc `unique` explicite et clé dérivée marchent pareil, et le linter peut vérifier la cible.
#
# État : character["dialogues_relations"] = {cle: epoch}. Forme calquée sur
# `dialogues_delais`/`laissez_passer` ; champ absent ⇒ rien n'a été versé, AUCUNE migration.


def recompense_relation_de(pnj_doc: dict, noeud_id: str) -> dict | None:
	"""Bloc `relation` de ce nœud, NORMALISÉ en `{lieu, delta, cle}` — `lieu` à None = le lieu
	courant (le router tranche), `cle` = l'identité du versement.

	None si le nœud n'existe pas, ne porte pas de bloc, ou si le `delta` est nul ou illisible :
	miroir de `delai_min_de`, une valeur qu'on ne sait pas lire ne fait rien plutôt que de
	lever — c'est le linter qui signale le bloc fautif, pas le moteur en pleine conversation."""
	bloc = _noeud(pnj_doc, noeud_id).get("relation")
	if not isinstance(bloc, dict):
		return None
	try:
		delta = int(bloc.get("delta", 1))
	except (TypeError, ValueError):
		return None
	if not delta:
		return None
	unique = bloc.get("unique")
	cle = unique if isinstance(unique, str) and unique else f"{(pnj_doc or {}).get('_id')}:{noeud_id}"
	lieu = bloc.get("lieu")
	return {"lieu": lieu if isinstance(lieu, str) and lieu else None, "delta": delta, "cle": cle}


def relation_deja_versee(character: dict, cle: str) -> bool:
	"""Cette récompense a-t-elle déjà été encaissée ? ⚠️ Ne mute pas : un getter ne purge pas
	(même règle que `delai_restant`)."""
	return cle in ((character or {}).get("dialogues_relations") or {})


def marquer_relation_versee(character: dict, cle: str, now: int) -> None:
	"""Note le versement (mute sans sauvegarder : l'appelant persiste). L'epoch n'est lu par
	personne — il est là pour qu'un marqueur reste diagnosticable en base."""
	character.setdefault("dialogues_relations", {})[cle] = int(now)


def relations_a_reinitialiser(pnj_doc: dict, noeud_id: str) -> list:
	"""Clés de versement que le rendu de ce nœud doit OUBLIER (champ `relation_reinit`, chaîne
	ou liste d'ids de nœuds du même doc).

	⚠️ Fail-SOFT : un id qui ne désigne aucun nœud, ou un nœud sans bloc `relation`, est ignoré
	en silence — le moteur ne casse pas une conversation pour une référence morte, et le linter
	la signale avant l'import (une levée qui ne lève rien laisserait une récompense fermée pour
	toujours, sans le moindre symptôme en jeu)."""
	brut = _noeud(pnj_doc, noeud_id).get("relation_reinit")
	if isinstance(brut, str):
		brut = [brut]
	if not isinstance(brut, list):
		return []
	cles = []
	for cible in brut:
		recompense = recompense_relation_de(pnj_doc, cible) if isinstance(cible, str) else None
		if recompense and recompense["cle"] not in cles:
			cles.append(recompense["cle"])
	return cles


def oublier_relations_versees(character: dict, cles) -> bool:
	"""Retire ces marqueurs : les récompenses redeviennent versables une fois. Mute sans
	sauvegarder ; renvoie True si quelque chose a bougé (l'appelant décide de persister)."""
	versees = (character or {}).get("dialogues_relations") or {}
	modifie = False
	for cle in cles or []:
		if versees.pop(cle, None) is not None:
			modifie = True
	return modifie


# ---------------------------------------------------------------------------
# Service de soin
# ---------------------------------------------------------------------------

def gratuit_ok(gratuit_si, contexte: dict) -> bool:
	"""`gratuit_si` d'un service (soin, don) : la réputation (`lieux` + `seuil`, règle de `relation_min`) OU
	`conditions`, une liste non vide de clauses du vocabulaire commun qui tiennent TOUTES. Fail-closed."""
	if not isinstance(gratuit_si, dict):
		return False
	relations = contexte.get("relations") or {}
	filtre = {k: gratuit_si[k] for k in RELATION_MIN_CLES if k in gratuit_si}
	if relation_min_ok(filtre, lambda lid: relations.get(lid, 0)):
		return True
	conditions = gratuit_si.get("conditions")
	return isinstance(conditions, list) and bool(conditions) and all(
		isinstance(c, dict) and len(c) == 1 and condition_ok(c, contexte) for c in conditions)


def soin_effectif(pnj_doc: dict, contexte: dict) -> dict | None:
	"""Paramètres effectifs du soin pour CE personnage : gratuit et plus efficace si
	l'une des relations de `gratuit_si.lieux` atteint le seuil (défaut world-var
	PNJ_REPUTATION_SEUIL). None si le PNJ n'offre pas ce service."""
	service = (((pnj_doc or {}).get("services") or {}).get("soin"))
	if not service:
		return None
	gratuit_si = service.get("gratuit_si") or {}
	gratuit = gratuit_ok(gratuit_si, contexte)
	if gratuit:
		fraction = float(gratuit_si.get("fraction_pv", 1.0))
		cout = 0
	else:
		fraction = float(service.get("fraction_pv", 0.5))
		cout = max(0, int(service.get("cout_cuivre", 0)))
	return {"cout_cuivre": cout, "fraction_pv": fraction, "gratuit": gratuit}


def appliquer_soin(character: dict, pv_max: int, fraction: float) -> int:
	"""Rend `fraction × pv_max` PV, clampé au max (mute currentPV, NE SAUVEGARDE PAS).
	Renvoie les PV effectivement rendus."""
	avant = int(character.get("currentPV", pv_max) or 0)
	rendu = max(0, round(int(pv_max) * float(fraction)))
	character["currentPV"] = min(int(pv_max), avant + rendu)
	return character["currentPV"] - avant


# ---------------------------------------------------------------------------
# Service de don (remise d'un objet — ex. eau bénite du temple)
# ---------------------------------------------------------------------------

def don_effectif(pnj_doc: dict, contexte: dict) -> dict | None:
	"""Paramètres effectifs du service `don` pour CE personnage : quel item, quelle
	quantité, et son coût — **gratuit** si l'une des relations de `gratuit_si.lieux`
	atteint le seuil (défaut world-var PNJ_REPUTATION_SEUIL). None si le PNJ n'offre pas
	ce service. Miroir de `soin_effectif`. Schéma data attendu :
	`services.don = {item, quantite, cout_cuivre, gratuit_si:{lieux, seuil},
	lieu_parent?, rang_guilde?, unique?, une_fois?, noeuds:{fait, sans_fonds, trop_charge}}`.

	Trois clés font d'un don une INSCRIPTION (la carte de guilde remise sans épreuve) :
	`lieu_parent` (`"auto"` = la cité du lieu, résolue par le router comme les récompenses de
	transport), `rang_guilde` (même forme que `recompenses.rang_guilde`) et `unique` (refusé
	tant que le GROUPE possède déjà cet exemplaire, cf. `don_deja_recu` ; `unique_porteurs`,
	historique, est lu mais ne change plus rien). Rendues BRUTES :
	ce module ne lit aucun doc lieu. `rang_reconnu` (id de cité, optionnel) : la guilde qui
	inscrit RECONNAÎT le rang déjà gagné dans cette autre cité (`chasse.reconnaitre_rang`)."""
	service = (((pnj_doc or {}).get("services") or {}).get("don"))
	if not service or not service.get("item"):
		return None
	gratuit = gratuit_ok(service.get("gratuit_si"), contexte)
	cout = 0 if gratuit else max(0, int(service.get("cout_cuivre", 0)))
	return {
		"item": service.get("item"),
		"quantite": max(1, int(service.get("quantite", 1))),
		"cout_cuivre": cout,
		"gratuit": gratuit,
		"lieu_parent": service.get("lieu_parent"),
		"rang_guilde": service.get("rang_guilde"),
		"rang_reconnu": service.get("rang_reconnu"),
		"unique": bool(service.get("unique")),
		"unique_porteurs": bool(service.get("unique_porteurs")),
		"une_fois": bool(service.get("une_fois")),
	}


# Don `une_fois` : ce PNJ ne donne qu'UNE fois à ce personnage, que l'objet soit gardé, vendu ou perdu — un
# REGISTRE (`character["dons_recus"]`, ids de PNJ), là où `unique` lit ce que le groupe porte. Champ absent ⇒ rien reçu.

def don_deja_fait(character: dict, pnj_id: str) -> bool:
	recus = (character or {}).get("dons_recus")
	return bool(pnj_id) and isinstance(recus, list) and pnj_id in recus


def noter_don(character: dict, pnj_id: str) -> None:
	"""Inscrit ce donneur au registre (mute sans sauver — l'appelant persiste)."""
	recus = character.get("dons_recus")
	recus = list(recus) if isinstance(recus, list) else []
	if pnj_id and pnj_id not in recus:
		recus.append(pnj_id)
	character["dons_recus"] = recus


def appliquer_don(character: dict, item_id: str, poids: list,
				  lieu_parent: str | None = None) -> int:
	"""Ajoute une instance de `item_id` par poids de `poids` (tirés par l'appelant,
	`characters.tirer_poids`), chacune en référence `{item, poids}` (mute `inventaire`, NE
	SAUVEGARDE PAS). Renvoie la quantité ajoutée.
	Le contrôle de charge et le débit se font côté router avant l'appel.
	`lieu_parent` (déjà RÉSOLU) est posé sur chaque référence : c'est l'instance qui dit de
	quelle guilde vient une carte (`characters.item_ref_lieu`)."""
	inv = character.setdefault("inventaire", [])
	for p in poids:
		ref = {"item": item_id, "poids": float(p)}
		if lieu_parent:
			ref["lieu_parent"] = lieu_parent
		inv.append(ref)
	return len(poids)


def article_en_vente(pnj_doc: dict, item_id) -> dict | None:
	"""Article du service `vente` que désigne un choix (`action.item`) : `{item, cout_cuivre,
	trophee}`, ou None si ce PNJ ne vend pas cet objet. Schéma data :
	`services.vente = {articles: [{item, cout_cuivre, trophee?}], noeuds: {fait, sans_fonds,
	trop_charge, sans_trophee?}}`.
	`trophee` (`item:…`, optionnel) : un morceau de monstre que le client LAISSE au vendeur en
	plus du prix (un exemplaire, pris dans les sacs de l'expédition) — None sans trophée.
	Prix FIXE, écrit dans l'article : ni stock, ni fabrication, ni marchandage, ni relation
	(l'Architecte de l'institut et ses copies, Auteur 02/11). Un prix illisible ou négatif rend
	l'article invendable (None) plutôt que gratuit."""
	if not isinstance(item_id, str):
		return None
	service = (((pnj_doc or {}).get("services") or {}).get("vente")) or {}
	for article in service.get("articles") or []:
		if not isinstance(article, dict) or article.get("item") != item_id:
			continue
		try:
			cout = int(article.get("cout_cuivre"))
		except (TypeError, ValueError):
			return None
		trophee = article.get("trophee")
		if trophee is not None and not (isinstance(trophee, str) and trophee.startswith("item:")):
			return None
		return {"item": item_id, "cout_cuivre": cout, "trophee": trophee} if cout >= 0 else None
	return None


# Collectionneur (`docs/conception_trophees_legendaires.md` § 9) : service `rachat`, miroir de
# `vente` — le PNJ RACHÈTE à prix fixe une liste de parties de bêtes précises.
PRIME_SIGNEE_DEFAUT = 0.5   # +50 % pour une pièce signée du chasseur (utils/chasse_signee)


def article_rachete(pnj_doc: dict, item_id) -> dict | None:
	"""`{item, cout_cuivre, prime_signee}` de l'article que ce PNJ rachète, ou None.
	`services.rachat` : {articles:[{item, cout_cuivre, prime_signee?}], noeuds:{fait, sans_objet}}.
	Un prix illisible, nul ou négatif rend l'article non rachetable."""
	if not isinstance(item_id, str):
		return None
	service = (((pnj_doc or {}).get("services") or {}).get("rachat")) or {}
	for article in service.get("articles") or []:
		if not isinstance(article, dict) or article.get("item") != item_id:
			continue
		try:
			cout = int(article.get("cout_cuivre"))
			prime = float(article.get("prime_signee", PRIME_SIGNEE_DEFAUT))
		except (TypeError, ValueError):
			return None
		if cout <= 0 or prime < 0:
			return None
		return {"item": item_id, "cout_cuivre": cout, "prime_signee": prime}
	return None


def exemplaire_a_racheter(sacs: list, item_id: str, ref_id_fn) -> tuple | None:
	"""`(index du sac, index de la ref)` de l'exemplaire à céder : une pièce SIGNÉE d'abord (la
	prime revient au joueur), sinon la première, sacs dans l'ordre (principal en tête)."""
	premier = None
	for i, sac in enumerate(sacs or []):
		for j, ref in enumerate((sac or {}).get("inventaire") or []):
			if ref_id_fn(ref) != item_id:
				continue
			if isinstance(ref, dict) and isinstance(ref.get("chasse"), dict):
				return i, j
			if premier is None:
				premier = (i, j)
	return premier


def articles_rachetes(pnj_doc: dict) -> list:
	"""Tous les articles lisibles du service `rachat`, dans l'ordre de la donnée."""
	service = (((pnj_doc or {}).get("services") or {}).get("rachat")) or {}
	out = []
	for article in service.get("articles") or []:
		lu = article_rachete(pnj_doc, (article or {}).get("item") if isinstance(article, dict) else None)
		if lu:
			out.append(lu)
	return out


def rachat_possible(pnj_doc: dict, sacs: list, ref_id_fn) -> bool:
	"""Le groupe porte-t-il au moins une pièce que ce collectionneur recherche ?"""
	return any(exemplaire_a_racheter(sacs, a["item"], ref_id_fn) for a in articles_rachetes(pnj_doc))


def prix_rachat(article: dict, ref) -> int:
	signee = isinstance(ref, dict) and isinstance(ref.get("chasse"), dict)
	return int(round(article["cout_cuivre"] * (1 + (article["prime_signee"] if signee else 0))))


def don_deja_recu(character: dict, item_id: str, lieu_parent: str | None,
				  ref_id_fn, ref_lieu_fn, porteurs: list | None = None) -> bool:
	"""Garde d'un don `unique` : le personnage porte-t-il DÉJÀ cet exemplaire (même item, même
	`lieu_parent`) ?
	⚠️ Un état porté, pas un registre : perdue, la carte se redemande. Le tableau de recrues
	(`recrutement.porte_carte_valable`) lit TOUT le groupe : une carte confiée à une monture y
	ouvre, et ne se redonne donc pas. Aucun champ neuf sur le personnage (CLAUDE.md §4).
	`ref_id_fn`/`ref_lieu_fn` = `characters.item_ref_id`/`item_ref_lieu`, injectés : ce module
	n'importe que `random` et `character_stats`.
	`porteurs` (`recrutement.porteurs_effectifs`, injecté par l'appelant pour TOUT don `unique` ;
	`unique_porteurs` n'y change plus rien) : le sac des compagnons et des montures compte aussi — pas le SOL, d'où l'on peut tout laisser
	tomber (Auteur, 03/11). Équipement porté et contenants comptent toujours
	(`contenants.refs_possedees`, import paresseux : ce module reste minimal)."""
	from utils import contenants
	return any(ref_id_fn(ref) == item_id and ref_lieu_fn(ref) == lieu_parent
			   for ref in contenants.refs_possedees([character] + list(porteurs or [])))


def don_a_remplacer(character: dict, don_conf: dict, lieu_parent: str | None,
					deja_recu: bool, inscrit_fn) -> bool:
	"""Carte PERDUE : don `unique` localisé à une cité (`lieu_parent` RÉSOLU), plus dans le sac
	(`deja_recu` faux), alors que le personnage est déjà INSCRIT à la guilde de cette cité
	(`inscrit_fn` = `chasse.inscrit_a_la_guilde`, injecté). Flag `don_a_remplacer` : le
	réceptionniste se moque, puis refait la carte (nœud `noeuds.remplacement`).
	Le rang ne bouge pas : il vit dans `rangs_guilde`, jamais sur la carte — la nouvelle
	vaut l'ancienne, et `crediter_rang` ne rétrograde pas."""
	return bool((don_conf or {}).get("unique") and (don_conf or {}).get("item")
				and lieu_parent and not deja_recu and inscrit_fn(character, lieu_parent))
