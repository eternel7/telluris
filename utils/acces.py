# utils/acces.py
# Barrière d'accès à un lieu, gardée par un PNJ — « un PNJ ouvre un lieu sous
# conditions ». Pattern utils/recrutement.py / utils/transport.py : logique PURE, DB
# injectée (get_doc_fn), mute sans jamais sauvegarder — l'appelant persiste.
#
# La barrière est une DONNÉE portée par le lieu de DESTINATION (jamais par le doc
# `connection` : un lieu peut avoir plusieurs portes, la barrière est une propriété
# du lieu, pas du chemin) :
#
#   "acces": {
#     "gardien": "pnj:xxx",       # informatif (lore/403), ne participe pas au test
#     "refus": "texte du 403",    # informatif
#     "cycle": 1,                 # crochet de révocation du futur reset de donjon
#     "conditions": [ {...}, {...} ]   # ET logique, liste vide/absente = lieu libre
#   }
#
# Vocabulaire des conditions (trois clés) :
#   - quete_active: {lieu?, types?, giver_categorie?, cible?, objectif_atteint?} — une entrée
#     de character["quetes_actives"] satisfait TOUS les filtres fournis (chacun optionnel).
#     ⚠️ `objectif_atteint: false` = « la quête est encore À FAIRE ». Sans lui, une quête
#     ACCOMPLIE mais pas encore rapportée continue d'ouvrir la porte : le joueur peut rejouer
#     le donjon en boucle jusqu'à ce qu'il aille enfin rendre compte. C'est le filtre qui
#     ferme la boucle, et il doit être explicite (l'absence = comportement historique).
#   - item: {item, lieu_parent?} — miroir de recrutement.acces_autorise (carte
#     d'aventurier de guilde) : une référence POSSÉDÉE par le groupe (sac, équipement,
#     contenants, compagnons, montures : `recrutement.refs_du_groupe`) a
#     item_ref_id(ref) == item, et si lieu_parent est fourni,
#     item_ref_lieu(ref) == lieu_parent (porte verrouillée à clef).
#   - rang_min: {cite, rang} — le rang de guilde du perso dans CETTE cité
#     (character["rangs_guilde"][cite], absent ⇒ le premier de l'échelle) atteint au moins
#     `rang` sur l'échelle recrutement.RANGS. Une porte de prestige : le maître de guilde
#     ne reçoit pas les novices.
#   - quete_reussie: {id, attendu?} — la quête nommée a été MENÉE À BIEN (archive sans échec,
#     même prédicat que la condition de dialogue homonyme). L'état d'APRÈS, que `quete_active`
#     ne voit plus : c'est ce qui retire un PNJ d'un lieu une fois sa mission accomplie.
#   - quete_reussie_cite: {cite, attendu?} — au moins une quête DONNÉE DANS CETTE CITÉ a été
#     menée à bien (archive sans échec dont le `giver` remonte, par `lieu_parent`, jusqu'à
#     `cite` — ou dont la `cite` est archivée telle quelle, cas de l'épreuve d'apport). Pour
#     les quêtes générées, qu'aucun id nommé ne couvre. ⚠️ Les archives d'AVANT ce champ n'ont
#     ni `giver` ni `cite` : elles ne comptent pas (aucune migration).
#   - enigme_resolue: {id, attendu?} — l'énigme nommée (`enigme:*`) est résolue par le
#     personnage (utils/enigmes.py) ; même prédicat que la condition de dialogue homonyme.
#   - gardien_a_son_poste: {lieu, attendu?} — le gardien de la salle gardée `lieu` tient son
#     poste : jamais vaincu, ou le personnage est ressorti puis revenu dans le lieu où il se
#     tient depuis sa dernière défaite (`characters.gardien_a_son_poste`). Sert à sa PRÉSENCE et
#     à la barrière de sa salle : une revanche facultative, le passage qu'il gardait restant
#     ouvert par `combat_gagne` (Auteur, 11/12/2026, Hekla et Paradis).
#   - ou: [clause, clause, …] — la SEULE clause composite : vraie dès qu'UNE des sous-clauses
#     l'est. `conditions` restant un ET, c'est ce qui rend enfin exprimable un « A OU B ».
#     ⚠️ Elle est née d'un besoin qu'aucune négation ne couvrait : deux docs de lieu qui se
#     relaient (la grotte HABITÉE tant que la meute tient le seuil, la grotte VIDE le reste
#     du temps) sont complémentaires sur une CONJONCTION — « pas de quête OU combat gagné ».
#     Chaque sous-clause est une clause ordinaire, validée et fail-closed comme les autres
#     (récursion) ; une liste absente, vide ou mal formée REFUSE.
#
# ⚠️ LE MÊME VOCABULAIRE SERT AILLEURS QU'AUX PORTES : une entrée `pnj` d'un doc lieu peut
# porter `conditions: [...]`, évalué par `clauses_remplies` — c'est ce qui fait qu'un PNJ ne
# se montre que dans un certain état du monde (Armand ne hèle le joueur au seuil de la grotte
# que tant que la quête des bûcherons court). Un seul évaluateur, un seul fail-closed.
#
# ⚠️ FAIL-CLOSED : une clé de condition inconnue REFUSE l'accès (jamais un troisième
# comportement silencieux). Le garde-fou contre le contenu muet est le linter
# (utils/lint_dialogues.conditions_invalides), pas une permissivité du moteur.
#
# État persistant : character["laissez_passer"] = {lieu_id: {"pose_at", "par", "cycle"}}.
# Champ absent ⇒ aucun laissez-passer — aucune migration. Le laissez-passer mémorise
# le `cycle` qui l'a émis : si `lieu["acces"]["cycle"]` change (futur reset de donjon),
# il est périmé sans une ligne de code supplémentaire.


from models import character_stats
from utils.characters import item_ref_id, item_ref_lieu, victoire_acquise, gardien_a_son_poste
# L'échelle des rangs de guilde est lue à sa SOURCE (jamais recopiée : elle est passée de
# 7 à 8 crans une fois déjà). `utils.recrutement` la définit ; `utils.chasse` fait le même
# import — on ne passe pas par lui, qui tirerait zones + quetes dans ce module minimal.
from utils.recrutement import RANGS, refs_du_groupe
# Condition `passages` : le prédicat vit dans `utils/pnj` (module minimal : random +
# character_stats), qui le partage avec les choix de dialogue — aucun cycle.
from utils.pnj import (CONDITIONS_QUETE, PASSAGES_CLES, QUETE_ACTIVE_DESCRIPTIFS, RELATION_MIN_CLES, _quete_nommee_ok,
					   caract_min_ok, passages_ok, quete_decrite, relation_min_ok)
from utils import exigence_caract
# Condition `enigme_resolue` : prédicat partagé avec les choix de dialogue (module pur).
from utils.enigmes import enigme_resolue_ok
from utils.commun import now_epoch


# Clés de condition reconnues par `conditions_remplies`. Toute autre clé fait échouer
# `conditions_invalides` (signalée par le linter) ET `conditions_remplies` (fail-closed).
CONDITIONS_CONNUES = {"quete_active", "quete_reussie", "quete_echouee", "quete_retard",
					  "quete_reussie_cite", "item",
					  "rang_min", "combat_gagne", "gardien_a_son_poste", "lieu_visite", "passages",
					  "enigme_resolue", "event", "periode", "renom_min", "ou",
					  "caract_min", "relation_min", "intro_raison", "commission_donjon", "marque_dialogue"}
# ⚠️ Le MÊME vocabulaire que les dialogues (`pnj.CONDITIONS_STRUCTUREES`), moins `offre` et les flags,
# qui parlent du PNJ à qui l'on s'adresse : ajouter une condition, c'est l'ajouter des deux côtés
# (verrouillé par tests/test_conditions_communes.py).

# Conditions dont la valeur est un TEXTE, pas un objet de sous-filtres.
CONDITIONS_TEXTE = {"intro_raison": "", "commission_donjon": "donjon:", "marque_dialogue": ""}

# Sous-filtres reconnus par condition. ⚠️ Les valider AUSSI : une clé de premier niveau
# inconnue refuse (fail-closed, donc visible en jeu), mais un SOUS-filtre inconnu était
# simplement ignoré — donc PERMISSIF, donc invisible. Un `objectifatteint` mal orthographié
# rouvrirait la boucle du donjon sans que rien ne le signale. C'est le linter qui les attrape.
SOUS_FILTRES_CONNUS = {
	# `attendu` = la NÉGATION, absente jusqu'ici : « tant qu'AUCUNE quête active ne satisfait
	# ce filtre ». C'est ce qui permet de masquer un lieu PENDANT une quête (la grotte vide,
	# le temps qu'on aille dans celle qui est habitée). Même mot, même sémantique que la
	# condition de dialogue `quete_reussie.attendu` : un seul vocabulaire de négation.
	"quete_active": set(QUETE_ACTIVE_DESCRIPTIFS) | {"id", "attendu"},
	# Une quête MENÉE À BIEN, nommée par son id — l'état d'APRÈS, que `quete_active` ne voit
	# plus (la quête a quitté `quetes_actives`). Même `attendu` que partout ailleurs.
	"quete_reussie": {"id", "attendu"},
	# Archivée en ÉCHEC et jamais réussie / réussie APRÈS son échéance souple (escorte `retard_min`).
	"quete_echouee": {"id", "attendu"},
	"quete_retard": {"id", "attendu"},
	"quete_reussie_cite": {"cite", "attendu"},
	"item": {"item", "lieu_parent", "attendu"},
	"rang_min": {"cite", "rang"},
	# Palier de RENOM dans une cité (utils/renom.CLES) — même prédicat que les dialogues.
	"renom_min": {"cite", "palier"},
	"combat_gagne": {"lieu", "attendu"},
	# Le gardien de cette SALLE tient-il son poste (`characters.gardien_a_son_poste`) ? Vaincu, il
	# le reprend à la visite suivante : présence du gardien ET barrière de sa salle.
	"gardien_a_son_poste": {"lieu", "attendu"},
	"lieu_visite": {"lieu", "attendu"},
	# Une énigme NOMMÉE résolue (utils/enigmes.py) — même `attendu` que partout ailleurs.
	"enigme_resolue": {"id", "attendu"},
	# Un ÉVÉNEMENT des cités en cours (utils/calendrier.py) : `dans_jours` l'annonce, `enigme`
	# ouvre l'énigme de l'édition ; même `attendu` que partout ailleurs.
	"event": {"id", "attendu", "dans_jours", "enigme"},
	# Jour ou nuit de Telluris (utils/calendrier.py) : une CHAÎNE « jour » | « nuit », pas un dict —
	# validée par `conditions_invalides` à part.
	"periode": set(),
	# Nombre d'ENTRÉES dans un lieu, bornes incluses — prédicat partagé avec les dialogues
	# (`utils/pnj.passages_ok`), qui en tient la liste des sous-clés.
	"passages": set(PASSAGES_CLES),
	# `ou` porte une LISTE de clauses, pas un dict de sous-filtres : rien à valider ici,
	# tout se joue par récursion dans `conditions_invalides`.
	"ou": set(),
	# Caractéristiques BRUTES : les sous-clés sont les stats (`pnj.caract_min_ok`).
	"caract_min": set(exigence_caract.STATS),
	"relation_min": set(RELATION_MIN_CLES),
	# Textes (`CONDITIONS_TEXTE`) : raison de l'intro ; donjon visé par la commission en cours ; clé d'une
	# récompense de relation `unique` déjà versée par un dialogue (ce qui retient une issue PARLÉE).
	"intro_raison": set(),
	"commission_donjon": set(),
	"marque_dialogue": set(),
}


def vocabulaire_conditions() -> dict:
	"""Le vocabulaire des clauses tel que le moteur le consomme, sous forme SÉRIALISABLE
	(`set` → listes triées), pour les éditeurs : `/admin/dialogues` et les conditions de
	présence d'un PNJ du formulaire de lieu de `/admin/editor`. Servi, JAMAIS recopié en JS.

	`rangs` garde l'ORDRE de l'échelle `recrutement.RANGS` : c'est une échelle, pas un
	ensemble — la trier alphabétiquement mettrait « A » sous « F ». `paliers` : l'échelle du renom
	de cité, dans son ordre aussi."""
	from utils import renom
	return {
		"cles": sorted(CONDITIONS_CONNUES),
		"sous_filtres": {c: sorted(s) for c, s in SOUS_FILTRES_CONNUS.items()},
		"rangs": list(RANGS),
		"paliers": list(renom.CLES),
		"textes": dict(CONDITIONS_TEXTE),   # valeur = un texte, avec son préfixe d'id
	}


def gate_de(lieu_doc: dict) -> dict | None:
	"""Le bloc `acces` du lieu, ou None s'il est absent/vide."""
	acces = (lieu_doc or {}).get("acces")
	return acces if acces else None


def cycle_de(lieu_doc: dict) -> int:
	"""Cycle courant de la barrière (défaut 1 si le lieu n'en porte pas)."""
	return int((gate_de(lieu_doc) or {}).get("cycle", 1))


def conditions_invalides(lieu_doc: dict) -> list[str]:
	"""Chemins fautifs des conditions de la barrière (`quete_active.objectifatteint`), sans doublon."""
	return list(dict.fromkeys(chemin for chemin, _ in fautes_acces(lieu_doc)))


def fautes_acces(lieu_doc: dict) -> list[tuple]:
	"""`[(chemin, faute en clair)]` des conditions de la barrière du lieu."""
	return fautes_clauses((gate_de(lieu_doc) or {}).get("conditions") or [])


def fautes_clauses(conditions, libres=frozenset(), prefixe: str = "") -> list[tuple]:
	"""`[(chemin, faute)]` d'une LISTE de clauses d'une clé (barrière, présence d'un PNJ, offre d'influence, branche d'un
	`ou`). `libres` = clés admises en plus du vocabulaire commun (flags et `offre` d'un dialogue)."""
	if not isinstance(conditions, list):
		return [(prefixe.rstrip(".") or "conditions", "doit être une liste de clauses")]
	fautes = []
	for i, clause in enumerate(conditions):
		if not isinstance(clause, dict) or len(clause) != 1:
			fautes.append((f"{prefixe}clause {i + 1}", "exactement une clé attendue"))
			continue
		(cle, filtre), = clause.items()
		fautes += fautes_condition(cle, filtre, libres, prefixe)
	return fautes


def fautes_condition(cle: str, filtre, libres=frozenset(), prefixe: str = "") -> list[tuple]:
	"""CONTRÔLE UNIQUE d'une condition, dans un dialogue comme sur un lieu : `[(chemin, faute)]`, vide si bien formée.
	Une clé inconnue refuse (donc se voit en jeu) ; une SOUS-clé inconnue est ignorée par le moteur, la condition devient
	permissive sans symptôme : c'est ici qu'elle s'attrape. ⚠️ RÉCURSIF par `ou`."""
	nom = f"{prefixe}{cle}"
	if cle in libres:
		return []
	if cle not in CONDITIONS_CONNUES:
		return [(nom, "inconnue du moteur")]
	if cle == "ou":
		if not isinstance(filtre, list) or not filtre:
			return [(nom, "doit être une liste non vide de clauses")]
		return fautes_clauses(filtre, libres, f"{nom}.")
	if cle in CONDITIONS_QUETE and isinstance(filtre, list):
		if not filtre:
			return [(nom, "est une liste vide")]
		return [x for f in filtre for x in fautes_condition(cle, f, libres, prefixe)]
	if cle == "periode":
		from utils import calendrier
		return [] if calendrier.filtre_periode_valide(filtre) else [(nom, 'doit valoir "jour" ou "nuit"')]
	if cle in CONDITIONS_TEXTE:
		p = CONDITIONS_TEXTE[cle]
		return [] if _texte_valide(cle, filtre) else [
			(nom, f"doit être un id (`{p}...`), reçu {filtre!r}" if p else f"doit être un texte, reçu {filtre!r}")]
	if not isinstance(filtre, dict):
		return [(nom, "doit être un objet")]
	fautes = [(f"{nom}.{s}", "sous-clé inconnue") for s in sorted(set(filtre) - SOUS_FILTRES_CONNUS[cle])]
	# Une sous-clé mal orthographiée explique d'ordinaire la valeur manquante : une faute à la fois.
	return fautes or [(nom, f) for f in _fautes_de_valeur(cle, filtre)]


def _texte_valide(cle: str, filtre) -> bool:
	if cle == "intro_raison" and filtre is None:
		return True   # `null` = « arrivé sans raison d'intro »
	return isinstance(filtre, str) and bool(filtre) and filtre.startswith(CONDITIONS_TEXTE[cle])


# Sous-filtre sans lequel la clause est fausse pour toujours, et préfixes d'id attendus.
_CIBLE_OBLIGATOIRE = {"item": ("item", "item:"), "quete_reussie_cite": ("cite", "lieu:"),
					  "combat_gagne": ("lieu", "lieu:"), "gardien_a_son_poste": ("lieu", "lieu:"),
					  "lieu_visite": ("lieu", "lieu:"), "passages": ("lieu", "lieu:"), "event": ("id", "event:"),
					  "enigme_resolue": ("id", "enigme:"), "rang_min": ("cite", "lieu:"),
					  "renom_min": ("cite", ("lieu:", "implantation:")),
					  **{c: ("id", "quete:") for c in CONDITIONS_QUETE}}


def _entier(v) -> bool:
	return isinstance(v, int) and not isinstance(v, bool)


def _fautes_de_valeur(cle: str, filtre: dict) -> list[str]:
	"""Valeurs qui rendent un filtre (un dict) faux pour toujours, en clair."""
	fautes = []
	if cle in _CIBLE_OBLIGATOIRE and not quete_decrite(cle, filtre):
		sous, prefixe = _CIBLE_OBLIGATOIRE[cle]
		if not isinstance(filtre.get(sous), str) or not filtre[sous].startswith(prefixe):
			attendu = prefixe if isinstance(prefixe, str) else prefixe[0]
			fautes.append(f"`{sous}` doit être un id (`{attendu}...`)")
	if not isinstance(filtre.get("attendu", True), bool):
		fautes.append("`attendu` doit être un booléen (`true`/`false`)")
	if cle == "passages":
		fautes += [f"`{b}` doit être un entier" for b in ("min", "max") if b in filtre and not _entier(filtre[b])]
		if "min" not in filtre and "max" not in filtre:
			fautes.append("sans `min` ni `max`")
		if _entier(filtre.get("min")) and _entier(filtre.get("max")) and filtre["min"] > filtre["max"]:
			fautes.append("`min` > `max`")
	elif cle == "event":
		if "dans_jours" in filtre and not (_entier(filtre["dans_jours"]) and filtre["dans_jours"] >= 0):
			fautes.append("`dans_jours` doit être un entier ≥ 0")
		if "enigme" in filtre and not str(filtre["enigme"] or "").startswith("enigme:"):
			fautes.append("`enigme` doit être un id (`enigme:...`)")
	elif cle == "rang_min" and filtre.get("rang") not in RANGS:
		fautes.append(f"`rang` doit être l'un de {', '.join(RANGS)}")
	elif cle == "renom_min":
		from utils import renom
		if renom.palier_de_cle(filtre.get("palier")) is None:
			fautes.append(f"`palier` doit être l'un de {', '.join(renom.CLES)}")
	elif cle == "caract_min":
		if not filtre:
			fautes.append('doit être un objet non vide `{"Int": 45}`')
		fautes += [f"seuil de `{s}` : un entier > 0 attendu, reçu {v!r}" for s, v in filtre.items()
				   if not _entier(v) or v <= 0]
	elif cle == "relation_min":
		lieux, seuil = filtre.get("lieux"), filtre.get("seuil", 0)
		if not isinstance(lieux, list) or not lieux or not all(isinstance(l, str) and l for l in lieux):
			fautes.append("`lieux` doit être une liste non vide d'ids de lieu")
		if isinstance(seuil, bool) or not isinstance(seuil, (int, float)):
			fautes.append("`seuil` doit être un nombre")
	return fautes


def _quete_satisfait(q: dict, filtre: dict, character: dict, get_doc_fn) -> bool:
	obj = q.get("objectif") or {}
	if "id" in filtre and (not filtre["id"] or q.get("id") != filtre["id"]):
		return False
	if "lieu" in filtre and obj.get("lieu") != filtre["lieu"]:
		return False
	if "cible" in filtre and obj.get("cible") != filtre["cible"]:
		return False
	if "types" in filtre and obj.get("type") not in (filtre.get("types") or []):
		return False
	if "giver_categorie" in filtre:
		giver_doc = get_doc_fn(q.get("giver")) if q.get("giver") else None
		if (giver_doc or {}).get("categorie") != filtre["giver_categorie"]:
			return False
	if "objectif_atteint" in filtre:
		# Import PARESSEUX : `utils.quetes` tire bois/expedition/recrutement/marche, et ce
		# module-ci est importé par `utils.lieux`, donc par le combat et la focalisation. On
		# ne recopie pas la règle pour autant (elle a déjà changé une fois) : on appelle le
		# prédicat d'origine. Même idiome que `quetes._focalisable`.
		from utils.quetes import objectif_atteint
		if bool(objectif_atteint(character, q)) != bool(filtre["objectif_atteint"]):
			return False
	return True


def _condition_quete_active(character: dict, filtre: dict, get_doc_fn) -> bool:
	"""Une quête active satisfait-elle ce filtre ? `attendu: false` inverse la réponse
	(« tant qu'aucune ne le satisfait »).

	⚠️ `attendu` est RETIRÉ du filtre avant le test : ce n'est pas un champ de quête, et
	`_quete_satisfait` l'ignorerait en silence — ce serait une négation qu'on croit avoir
	écrite et qui ne s'applique jamais."""
	filtre = dict(filtre or {})
	attendu = filtre.pop("attendu", True)
	if not isinstance(attendu, bool):
		return False   # fail-closed, comme une clé inconnue
	if "id" in filtre and (not filtre["id"] or not isinstance(filtre["id"], str)):
		return False   # id illisible : faux sous la négation aussi
	actives = (character or {}).get("quetes_actives") or []
	return any(_quete_satisfait(q, filtre, character, get_doc_fn) for q in actives) is attendu


def _condition_combat_gagne(character: dict, filtre: dict) -> bool:
	"""Le combat d'entrée de cette SALLE GARDÉE a-t-il été remporté ? `attendu: false` pour
	l'inverse — c'est ainsi qu'une porte de combat ne s'ouvre qu'une fois.

	⚠️ `lieu` est OBLIGATOIRE, et fail-closed s'il manque : pas de défaut implicite « la
	salle qui porte la barrière », qui serait juste pour la porte du combat et faux pour
	toute barrière conditionnée sur le combat d'UN AUTRE lieu (la clairière dégagée devant
	la grotte est gardée par la victoire remportée dans `lieu:grotte_en_foret`)."""
	lieu_id = (filtre or {}).get("lieu")
	if not lieu_id or not isinstance(lieu_id, str):
		return False
	attendu = (filtre or {}).get("attendu", True)
	if not isinstance(attendu, bool):
		return False
	return victoire_acquise(character, lieu_id) is attendu


def _condition_gardien_a_son_poste(character: dict, filtre: dict) -> bool:
	"""Le gardien de cette salle gardée tient-il son poste ? `attendu: false` pour l'inverse.
	⚠️ `lieu` obligatoire et `attendu` booléen, fail-closed sinon — même règle que `combat_gagne`."""
	lieu_id = (filtre or {}).get("lieu")
	if not lieu_id or not isinstance(lieu_id, str):
		return False
	attendu = (filtre or {}).get("attendu", True)
	if not isinstance(attendu, bool):
		return False
	return gardien_a_son_poste(character, lieu_id) is attendu


def _condition_item(character: dict, filtre: dict, get_doc_fn=None) -> bool:
	"""Le GROUPE possède-t-il l'objet ? Sac, équipement porté, contenants, compagnons,
	montures (`recrutement.refs_du_groupe`) — jamais le sol. `attendu: false` pour l'inverse
	(« tant qu'il ne l'a pas »), fail-closed si l'objet ou `attendu` est illisible."""
	item_id = (filtre or {}).get("item")
	attendu = (filtre or {}).get("attendu", True)
	if not item_id or not isinstance(item_id, str) or not isinstance(attendu, bool):
		return False
	lieu_parent = filtre.get("lieu_parent")
	return any(item_ref_id(ref) == item_id and (not lieu_parent or item_ref_lieu(ref) == lieu_parent)
			   for ref in refs_du_groupe(character, get_doc_fn)) is attendu


def _condition_relation_min(character: dict, filtre, get_doc_fn) -> bool:
	from utils import marche    # paresseux, comme `quetes`
	lire = get_doc_fn or (lambda _i: None)
	return relation_min_ok(filtre, lambda lid: marche.relation_value(
		marche.get_relation(character, lire(lid) or {"_id": lid}, lire)))


def _condition_commission_donjon(character: dict, filtre, get_doc_fn) -> bool:
	"""La commission d'éradication en cours vise-t-elle une salle de CE donjon ?"""
	from utils import donjon    # paresseux : `donjon` importe ce module
	com = donjon.commission_active(character)
	lieu_id = ((com or {}).get("objectif") or {}).get("lieu")
	if not lieu_id or not _texte_valide("commission_donjon", filtre) or not get_doc_fn:
		return False
	return bool(donjon.battle_map_entry(get_doc_fn(filtre) or {}, lieu_id))


def _condition_event(character: dict, filtre, get_doc_fn) -> bool:
	"""Un événement des cités en cours (ou annoncé, ou son énigme de l'édition) — prédicat
	PARTAGÉ avec les dialogues (`calendrier.event_ok`). Le doc est lu ici, l'heure aussi :
	aucun état stocké, la condition se recalcule à chaque lecture. Fail-closed."""
	from utils import calendrier
	if not calendrier.filtre_event_valide(filtre):
		return False
	doc = get_doc_fn(filtre["id"]) if get_doc_fn else None
	etat = calendrier.etat_event(doc, now_epoch(), calendrier.events_forces(character))
	return calendrier.event_ok(filtre, etat)


def _condition_periode(character: dict, filtre) -> bool:
	"""Jour ou nuit de Telluris — prédicat PARTAGÉ avec les dialogues (`calendrier.periode_ok`).
	L'heure est lue ici : rien de stocké, la condition se recalcule à chaque lecture (un PNJ de
	jour quitte la présence au prochain tirage d'entrée). Forçage du banc 🧪 compris."""
	from utils import calendrier
	return calendrier.periode_ok(filtre, calendrier.periode_effective(character, now_epoch()))


def _condition_lieu_visite(character: dict, filtre: dict) -> bool:
	"""Le joueur a-t-il déjà mis les pieds dans ce lieu ? `attendu: false` pour l'inverse —
	c'est ainsi qu'un lieu ne se traverse QU'UNE FOIS.

	`character["lieux_visites"]` est écrit par le déplaceur à la première arrivée
	(`routers/user.move_character`, celui-là même qui verse l'XP de découverte) : on ne
	mémorise donc rien de neuf, on lit une trace qui existait déjà.

	⚠️ Un lieu qui se referme sur son visiteur reste QUITTABLE : `get_lieu_links` ne filtre
	jamais le lieu COURANT (« on ne s'expulse pas soi-même ») et la garde 403 de
	`move_character` porte sur la DESTINATION. Le joueur y entre, la porte se referme
	derrière lui, et il ressort par où il veut.

	⚠️ `lieu` obligatoire, fail-closed s'il manque — même règle que `combat_gagne`."""
	lieu_id = (filtre or {}).get("lieu")
	if not lieu_id or not isinstance(lieu_id, str):
		return False
	attendu = (filtre or {}).get("attendu", True)
	if not isinstance(attendu, bool):
		return False
	return (lieu_id in ((character or {}).get("lieux_visites") or [])) is attendu


def rang_min_satisfait(character: dict, filtre: dict) -> bool:
	"""Le rang de guilde du perso DANS CETTE CITÉ atteint-il le seuil ? Rang courant absent
	⇒ le premier de l'échelle (miroir de `chasse.rang_de`). Un `cite`/`rang` manquant, ou un
	rang hors échelle (côté donnée comme côté perso), REFUSE — même esprit fail-closed que
	la clé inconnue : on n'ouvre pas une porte sur une comparaison qu'on ne sait pas faire.

	PUBLIQUE parce que la barrière de lieu n'est plus le seul client : une offre écrite peut
	elle aussi exiger un rang (`services.escorte.offre.rang_min`). Un seul comparateur, donc
	un seul vocabulaire `{cite, rang}` et une seule sémantique fail-closed dans tout le jeu —
	le dupliquer ouvrirait la porte à deux comportements divergents sur la même donnée."""
	cite = (filtre or {}).get("cite")
	seuil = (filtre or {}).get("rang")
	if not cite or not seuil or seuil not in RANGS:
		return False
	courant = ((character or {}).get("rangs_guilde") or {}).get(cite, RANGS[0])
	if courant not in RANGS:
		return False
	return RANGS.index(courant) >= RANGS.index(seuil)


def rang_min_de(filtre: dict) -> str | None:
	"""Le rang EXIGÉ par un filtre `rang_min`, ou None si le filtre est absent/illisible.

	Sert à faire porter à une quête le rang qui commande son accès : une mission réservée au
	rang E EST une mission de rang E — l'annoncer « F » dans la fiche serait mentir au joueur
	sur le palier auquel il vient d'accéder. Le contrôle d'accès, lui, reste
	`rang_min_satisfait` : ce helper ne décide de RIEN, il ne fait que lire l'étiquette.

	⚠️ Même bornage que le comparateur (`rang not in RANGS` ⇒ None) : un seuil illisible ne
	doit pas devenir un rang d'affichage inventé. L'appelant retombe alors sur son défaut."""
	rang = (filtre or {}).get("rang")
	return rang if rang in RANGS else None


def rang_min_du_lieu(lieu_doc: dict) -> str | None:
	"""Le rang exigé par la BARRIÈRE de ce lieu (`acces.conditions[].rang_min`), ou None si
	le lieu est libre / gardé par autre chose. Lecture seule : ne décide de rien, c'est
	`conditions_remplies` qui garde la porte.

	Sert à étiqueter une quête du rang qui commande réellement son accès — cf.
	`donjon.rang_commission`. Plusieurs `rang_min` sur un même lieu (cas non écrit à ce jour,
	mais la liste est un ET logique) ⇒ le plus élevé, seul cohérent avec la conjonction."""
	gate = gate_de(lieu_doc)
	if not gate:
		return None
	rangs = [
		rang_min_de(condition.get("rang_min"))
		for condition in gate.get("conditions") or []
		if isinstance(condition, dict) and condition.get("rang_min")
	]
	return rang_le_plus_eleve(*rangs)


def rang_le_plus_eleve(*rangs) -> str | None:
	"""Le plus haut de plusieurs rangs sur l'échelle `RANGS`. Les `None` et les valeurs hors
	échelle sont IGNORÉS (même bornage que `rang_min_de`) ; aucun rang lisible ⇒ None.

	⚠️ C'est ici — et pas chez l'appelant — que vit la comparaison, pour que l'échelle reste
	lue à sa source. Elle est déjà passée de 7 à 8 crans une fois : un module qui la
	recopierait pour trier deviendrait faux en silence."""
	connus = [r for r in rangs if r in RANGS]
	return max(connus, key=RANGS.index) if connus else None


def rang_de_quete(explicite: str | None, *seuils, defaut: str) -> str:
	"""Rang AFFICHÉ d'une quête générée — **SOURCE UNIQUE, sans exception** : commissions de
	donjon comme offres écrites passent par ici, et par rien d'autre.

	Ordre, invariable :
	1. `explicite` — le `rang` écrit par l'auteur ; il a le dernier mot ;
	2. sinon le **PLUS ÉLEVÉ** des `seuils` qui commandent l'accès à la quête (les
	   `rang_min` de sa spec et des barrières qu'il faut franchir pour l'obtenir ou la
	   rendre) : une mission réservée au rang E EST une mission de rang E ;
	3. sinon `defaut`.

	⚠️ Le **MAXIMUM**, jamais un repli en cascade : le prix d'entrée d'une quête, c'est la
	porte la plus stricte du chemin. Un « celle-ci sinon celle-là » afficherait le plus
	FAIBLE des deux dès qu'une seconde barrière monte, donc un mensonge.

	⚠️ **Le bornage vaut AUSSI pour `explicite`** (`rang_le_plus_eleve` filtre sur `RANGS`) :
	un rang hors échelle écrit à la main retombe sur les seuils puis sur le défaut, au lieu
	de peindre un cran qui n'existe pas. C'est la même sévérité que partout ailleurs sur ce
	vocabulaire — une exception ici rouvrirait deux comportements sur la même donnée."""
	return rang_le_plus_eleve(explicite) or rang_le_plus_eleve(*seuils) or defaut


def _condition_rang_min(character: dict, filtre: dict) -> bool:
	"""Condition `rang_min` d'une barrière de lieu — délègue au comparateur partagé."""
	return rang_min_satisfait(character, filtre)


def _condition_quete_nommee(character: dict, cle: str, filtre: dict) -> bool:
	"""Cette quête a-t-elle été MENÉE À BIEN ? `attendu: false` pour l'inverse — c'est ainsi
	qu'un PNJ quitte un lieu une fois sa mission accomplie (les paladins du parvis d'Auxerre,
	partis à Notre-Dame avec le convoi de Lutecia).

	Complément de `quete_active`, qui ne voit plus une quête sortie de `quetes_actives`.
	Même forme pour `quete_echouee` et `quete_retard`. Délègue aux ensembles PARTAGÉS avec les
	conditions de dialogue homonymes (`quetes.quetes_reussies` : archive sans échec), par import PARESSEUX — même idiome que `objectif_atteint`, pour la même
	raison : `utils.quetes` tire bois/expedition/recrutement/marche.

	⚠️ `id` obligatoire (chaîne non vide) et `attendu` booléen, fail-closed sinon — SOUS LA
	NÉGATION AUSSI : un id illisible lu comme "jamais réussie" rouvrirait pour toujours ce qu'il
	devait refermer."""
	from utils import quetes
	ids = {"quete_reussie": quetes.quetes_reussies, "quete_echouee": quetes.quetes_echouees,
		   "quete_retard": quetes.quetes_en_retard}[cle]
	return _quete_nommee_ok(filtre, ids(character))


# Garde-fou de la remontée `lieu_parent` : une chaîne cyclique ou absurdement longue ne doit
# jamais boucler. Aucune hiérarchie du jeu ne dépasse 3 étages (pays → cité → lieu → sous-lieu).
_PROFONDEUR_CITE_MAX = 8


def _lieu_dans_cite(lieu_id, cite: str, get_doc_fn) -> bool:
	"""`lieu_id` est-il `cite`, ou un lieu dont la chaîne `lieu_parent` y remonte ?"""
	vus = set()
	while lieu_id and isinstance(lieu_id, str) and lieu_id not in vus \
			and len(vus) < _PROFONDEUR_CITE_MAX:
		if lieu_id == cite:
			return True
		vus.add(lieu_id)
		lieu_id = ((get_doc_fn(lieu_id) if get_doc_fn else None) or {}).get("lieu_parent")
	return False


def _condition_quete_reussie_cite(character: dict, filtre: dict, get_doc_fn) -> bool:
	"""Une quête donnée dans cette cité a-t-elle été MENÉE À BIEN ? `attendu: false` pour
	l'inverse — c'est ainsi qu'un lieu disparaît dès la première quête faite ailleurs (les
	restes du convoi de Lutecia, effacés par la première quête rendue à Lutecia).

	Archive comptée : sans `echec`, et `cite` archivée égale, ou `giver` qui remonte jusqu'à
	`cite`. Chaque donneur n'est résolu qu'une fois (les archives d'un même comptoir se
	répètent). ⚠️ `cite` obligatoire et `attendu` booléen, fail-closed sinon — sous la
	négation aussi, même règle que `quete_reussie`."""
	cite = (filtre or {}).get("cite")
	if not cite or not isinstance(cite, str):
		return False
	attendu = (filtre or {}).get("attendu", True)
	if not isinstance(attendu, bool):
		return False
	givers = set()
	trouve = False
	for t in (character or {}).get("quetes_terminees") or []:
		if not isinstance(t, dict) or t.get("echec"):
			continue
		if t.get("cite") == cite:
			trouve = True
			break
		giver = t.get("giver")
		if giver and isinstance(giver, str):
			givers.add(giver)
	if not trouve:
		trouve = any(_lieu_dans_cite(g, cite, get_doc_fn) for g in sorted(givers))
	return trouve is attendu


def _clause_remplie(character: dict, condition, get_doc_fn) -> bool:
	"""UNE clause du ET. ⚠️ RÉCURSIVE par `ou` — et fail-closed à chaque étage : une
	clause qui n'est pas un dict d'EXACTEMENT une clé refuse, une clé inconnue refuse, et
	un `ou` dont la valeur n'est pas une liste NON VIDE refuse aussi. Une disjonction vide
	serait le pire des cas : « aucune raison d'entrer » lue comme « entrez »."""
	if not isinstance(condition, dict) or len(condition) != 1:
		return False
	(cle, filtre), = condition.items()
	# Un objet attendu, un texte ou une liste reçus : refus, jamais une erreur 500 (un `_condition_*` lit `.get`).
	if filtre and not isinstance(filtre, dict) and cle not in ("ou", "periode", *CONDITIONS_TEXTE) \
			and not (isinstance(filtre, list) and cle in CONDITIONS_QUETE):
		return False
	if cle == "quete_active" and isinstance(filtre, list):
		# LISTE de filtres = ET, comme dans un dialogue (`pnj._quete_nommee_ok`) ; vide ⇒ faux.
		return bool(filtre) and all(isinstance(f, dict) and _condition_quete_active(character, f, get_doc_fn)
									for f in filtre)
	if cle == "quete_active":
		return _condition_quete_active(character, filtre or {}, get_doc_fn)
	if cle in ("quete_reussie", "quete_echouee", "quete_retard"):
		return _condition_quete_nommee(character, cle, filtre or {})
	if cle == "quete_reussie_cite":
		return _condition_quete_reussie_cite(character, filtre or {}, get_doc_fn)
	if cle == "item":
		return _condition_item(character, filtre or {}, get_doc_fn)
	if cle == "rang_min":
		return _condition_rang_min(character, filtre or {})
	if cle == "renom_min":
		from utils import renom    # paresseux : tire `marche` (même raison que `quetes`)
		return renom.filtre_valide(filtre) and renom.condition_ok(filtre, renom.renoms(character))
	if cle == "combat_gagne":
		return _condition_combat_gagne(character, filtre or {})
	if cle == "gardien_a_son_poste":
		return _condition_gardien_a_son_poste(character, filtre or {})
	if cle == "lieu_visite":
		return _condition_lieu_visite(character, filtre or {})
	if cle == "passages":
		return passages_ok((character or {}).get("passages"), filtre)
	if cle == "enigme_resolue":
		return enigme_resolue_ok(character, filtre)
	if cle == "event":
		return _condition_event(character, filtre, get_doc_fn)
	if cle == "periode":
		return _condition_periode(character, filtre)
	if cle == "caract_min":
		return caract_min_ok(filtre, (character or {}).get("caracteristiques_current"))
	if cle == "relation_min":
		return _condition_relation_min(character, filtre, get_doc_fn)
	if cle == "intro_raison":
		return _texte_valide(cle, filtre) and ((character or {}).get("intro") or {}).get("raison") == filtre
	if cle == "commission_donjon":
		return _condition_commission_donjon(character, filtre, get_doc_fn)
	if cle == "marque_dialogue":
		return _texte_valide(cle, filtre) and filtre in ((character or {}).get("dialogues_relations") or {})
	if cle == "ou":
		if not isinstance(filtre, list) or not filtre:
			return False
		return any(_clause_remplie(character, sous, get_doc_fn) for sous in filtre)
	# Fail-closed : une clé inconnue refuse toujours (typo ≠ porte ouverte).
	return False


def clauses_remplies(character: dict, conditions, get_doc_fn) -> bool:
	"""Le ET d'une liste de clauses, SANS bloc `acces` autour — vide/absente ⇒ True.
	
	Extrait de `conditions_remplies` pour que le MÊME vocabulaire (et le même fail-closed)
	serve ailleurs qu'aux portes : c'est ce qui conditionne la PRÉSENCE d'un PNJ dans un
	lieu (`pnj[].conditions`, cf. `utils/pnj.entrees_pnj`). Deux évaluateurs pour deux
	formes de la même donnée finiraient par diverger."""
	return all(_clause_remplie(character, c, get_doc_fn) for c in (conditions or []))


def fautes_presence(lieu_doc: dict) -> list[tuple]:
	"""`[(chemin, faute en clair)]` des `conditions` de présence des PNJ du lieu, pour le linter.

	⚠️ Même danger qu'une barrière, à l'envers : fail-closed veut dire ici que le PNJ ne se
	montre JAMAIS. Sur un gardien, c'est un lieu devenu inatteignable — et rien ne le dit
	en jeu, le seuil paraît simplement désert."""
	return [f for i, e in enumerate((lieu_doc or {}).get("pnj") or []) if isinstance(e, dict) and e.get("conditions")
			for f in fautes_clauses(e["conditions"], prefixe=f"pnj[{i}].conditions.")]


def conditions_pnj_invalides(lieu_doc: dict) -> list[str]:
	"""Chemins fautifs seuls de `fautes_presence`, sans doublon."""
	return list(dict.fromkeys(chemin for chemin, _ in fautes_presence(lieu_doc)))


def conditions_remplies(character: dict, lieu_doc: dict, get_doc_fn) -> tuple[bool, str]:
	"""Toutes les conditions du lieu sont-elles remplies (ET logique) ? (ok, raison du
	refus — le `refus` du lieu, ou un texte générique). Pas de barrière ⇒ (True, "")."""
	gate = gate_de(lieu_doc)
	if not gate:
		return True, ""
	if clauses_remplies(character, gate.get("conditions"), get_doc_fn):
		return True, ""
	return False, gate.get("refus", "L'accès vous est refusé.")


def laissez_passer_valide(character: dict, lieu_doc: dict) -> bool:
	"""Un laissez-passer posé pour ce lieu, ET émis pour le cycle courant."""
	lieu_id = (lieu_doc or {}).get("_id")
	if not lieu_id:
		return False
	entree = ((character or {}).get("laissez_passer") or {}).get(lieu_id)
	if not entree:
		return False
	return int(entree.get("cycle", -1)) == cycle_de(lieu_doc)


def poser_laissez_passer(character: dict, lieu_doc: dict, pnj_id: str) -> dict:
	"""Pose le laissez-passer de CE lieu (mute `character["laissez_passer"]`, ne
	sauve pas). Renvoie l'entrée posée."""
	lieu_id = (lieu_doc or {}).get("_id")
	entree = {"pose_at": now_epoch(), "par": pnj_id, "cycle": cycle_de(lieu_doc)}
	laissez_passer = character.setdefault("laissez_passer", {})
	laissez_passer[lieu_id] = entree
	return entree


def revoquer(character: dict, lieu_id: str) -> bool:
	"""Retire le laissez-passer de ce lieu (mute, ne sauve pas). Appelé par le futur
	reset de donjon. Renvoie True si quelque chose a été retiré."""
	laissez_passer = (character or {}).get("laissez_passer") or {}
	if lieu_id in laissez_passer:
		del laissez_passer[lieu_id]
		return True
	return False


def acces_autorise(character: dict, lieu_doc: dict, get_doc_fn) -> tuple[bool, str]:
	"""CHOKEPOINT unique. Ordre : kill-switch → pas de barrière → laissez-passer valide
	→ conditions. (ok, raison) — la raison est le texte à remonter au joueur (403)."""
	if not character_stats.ACCES_GARDIEN_ACTIF:
		return True, ""
	gate = gate_de(lieu_doc)
	if not gate:
		return True, ""
	if laissez_passer_valide(character, lieu_doc):
		return True, ""
	return conditions_remplies(character, lieu_doc, get_doc_fn)
