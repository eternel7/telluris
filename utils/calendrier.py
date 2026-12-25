# utils/calendrier.py
# Calendrier de Telluris et événements des cités (logique PURE, aucune base).
#
# Conception : docs/lore/systemes/20261215_fetes_en_jeu.md (Auteur, 15/12/2026).
#
# HORLOGE — une année de Telluris = un mois réel : 12 mois de 30 jours, un jour de Telluris =
# `CALENDRIER_HEURES_PAR_JOUR` heures réelles, compté depuis `CALENDRIER_ORIGINE` (epoch du 1er
# janvier de l'an 1). Rien n'est stocké ni avancé : la date se CALCULE depuis l'heure, injectée
# (`now`), jamais lue ici — les tests fixent l'instant. Une seule horloge pour tous.
#
# ÉVÉNEMENT — doc `event:*` générique, la périodicité n'est qu'un champ :
#   {nom, categorie, cite, lieux, debut: {mois, jour[, annee]}, duree_jours,
#    recurrence: {annees, decalage} | {cycle: [5, 6], decalage} | absente (ponctuel, debut.annee),
#    annonce, rumeurs, ambiances, musique, images: {lieu: [fichiers]}, enigmes, souvenir, carnet}
#   « En cours » = le jour courant tombe dans une ÉDITION [début, début + durée[. Une édition à
#   cheval sur deux années (Brumalia, Makahiki) se lit sans cas particulier.
#   PNJ, offres et accès ne vivent PAS dans le doc : ils portent la condition `event` (acces).
#
# Toutes les durées sont en JOURS DE TELLURIS ; le temps réel n'apparaît que dans l'interface.

import math

from models import character_stats

JOURS_PAR_MOIS = 30
MOIS_PAR_AN = 12
JOURS_PAR_AN = JOURS_PAR_MOIS * MOIS_PAR_AN

MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
		"septembre", "octobre", "novembre", "décembre")

# Catégories du référentiel de l'Auteur (récit, § 11 du document source).
CATEGORIES = frozenset({"carnaval", "moissons", "tournoi", "pelerinage", "foire", "festival",
						"curiosites", "commemoration", "vendanges", "printemps", "lumieres",
						"unions", "animaux", "solstice"})
# Grandes fêtes : celles qui remplissent les auberges (EVENT_AUBERGE_FACTEUR).
GRANDES_FETES = frozenset({"foire", "pelerinage", "tournoi", "carnaval"})

# Écart le plus long cherché pour la prochaine édition : le Feu nouveau revient tous les 52 ans.
_RECHERCHE_ANNEES_MAX = 200

_NOMBRES = ("zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
			"dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept",
			"dix-huit", "dix-neuf", "vingt")


# ─── Horloge ────────────────────────────────────────────────────────────────────────────

def secondes_par_jour() -> float:
	return float(character_stats.CALENDRIER_HEURES_PAR_JOUR) * 3600.0


def jour_absolu(now: float) -> int:
	"""Numéro du jour de Telluris depuis l'origine (0 = 1er janvier de l'an 1), entier relatif."""
	return math.floor((float(now) - float(character_stats.CALENDRIER_ORIGINE)) / secondes_par_jour())


def date_du_jour(jour_abs: int) -> dict:
	"""{annee, mois, jour, jour_an} d'un jour absolu (an 1 à l'origine, mois et jours dès 1)."""
	annee = jour_abs // JOURS_PAR_AN + 1
	jour_an = jour_abs % JOURS_PAR_AN
	return {"annee": annee, "mois": jour_an // JOURS_PAR_MOIS + 1,
			"jour": jour_an % JOURS_PAR_MOIS + 1, "jour_an": jour_an}


def date_telluris(now: float) -> dict:
	"""Date de Telluris à l'instant `now` (epoch), plus l'instant réel du prochain changement
	de jour (`jour_suivant_epoch`, pour l'infobulle de /play)."""
	j = jour_absolu(now)
	d = date_du_jour(j)
	d["jour_abs"] = j
	d["jour_suivant_epoch"] = int(float(character_stats.CALENDRIER_ORIGINE) + (j + 1) * secondes_par_jour())
	return d


def libelle_date(d: dict) -> str:
	"""« 1er juin », « 14 juin » — sans millésime (règle du monde)."""
	jour = int(d.get("jour") or 1)
	mois = MOIS[(int(d.get("mois") or 1) - 1) % MOIS_PAR_AN]
	return f"{'1er' if jour == 1 else jour} {mois}"


def libelle_ecart(jours: int) -> str:
	"""Écart dit par un PNJ, en jours de Telluris : « aujourd'hui », « demain », « dans trois
	jours ». Jamais d'heure réelle dans la bouche d'un PNJ."""
	if jours <= 0:
		return "aujourd'hui"
	if jours == 1:
		return "demain"
	if jours == 2:
		return "après-demain"
	return f"dans {_NOMBRES[jours] if jours < len(_NOMBRES) else jours} jours"


# ─── Cycle jour / nuit ──────────────────────────────────────────────────────────────────
# Propriété CALCULÉE du calendrier (Auteur, 17/12/2026) : ni état en base, ni tick, ni
# notification ; `now` injecté. La NUIT = `CYCLE_NUIT_FRACTION` du jour de Telluris, CENTRÉE
# sur minuit (1/3 ⇒ 20:00 → 04:00, 40 min réelles sur un jour de 2 h). Deux états seulement,
# sans crépuscule. Intervalles SEMI-OUVERTS : le jour = [début du jour, début de la nuit[, tout
# le reste est nuit (04:00 pile = jour, 20:00 pile = nuit, minuit = nuit et nouvelle date).
# Indépendant des événements, du portail, de la marée et de tout autre temps du jeu.

PERIODES = ("jour", "nuit")
MINUTES_PAR_JOUR = 24 * 60
# Personnage de TEST seulement (banc 🧪) : période imposée à ce seul personnage, l'horloge du
# monde ne bouge pas (`periode_effective`, même garde que `events_forces`).
CHAMP_PERIODE_FORCEE = "periode_forcee"
# Moments DITS par un PNJ (placeholder {moment}) : la période découpée à parts égales — jamais
# d'heure chiffrée dans la bouche d'un PNJ.
MOMENTS = {"jour": ("au petit matin", "dans la matinée", "dans l'après-midi", "en fin de journée"),
		   "nuit": ("à la nuit tombée", "au cœur de la nuit", "avant l'aube")}
# Lieux à ciel ouvert, voilés de bleu la nuit (/play et /combat) ; tag `exterieur` pour en
# ajouter un, `interieur` pour en retirer un. Boutiques, donjons, grottes : jamais. Implantation
# (`colonisation.CATEGORIE`) : la colonie elle-même, ses bâtiments gardant leur catégorie propre.
CATEGORIES_EXTERIEUR = frozenset({"ville", "pays", "chemin", "Porte de rempart", "quai",
								  "guilde_aventurier_exterieur", "implantation"})
# Aube et crépuscule : PUREMENT VISUELS (/play, `scripts/cycle.js`), de part et d'autre de chaque
# transition, en heures de Telluris (1 ⇒ crépuscule 19:00 → 21:00, aube 03:00 → 05:00). La période
# des conditions reste binaire.
CYCLE_TRANSITION_HEURES = 1.0
# Tolérance des comparaisons aux transitions : 1/3 n'est pas exact en flottant.
_EPS = 1e-6


def fraction_nuit() -> float:
	return min(0.95, max(0.05, float(character_stats.CYCLE_NUIT_FRACTION)))


def bornes_jour() -> tuple[float, float]:
	"""(début du jour, début de la nuit) en secondes RÉELLES depuis minuit de Telluris."""
	spj = secondes_par_jour()
	demi = spj * fraction_nuit() / 2
	return demi, spj - demi


def position_dans_le_jour(now: float) -> float:
	"""Secondes réelles écoulées depuis minuit de Telluris, dans [0, durée du jour[."""
	return (float(now) - float(character_stats.CALENDRIER_ORIGINE)) % secondes_par_jour()


def _periode_a(pos: float) -> str:
	debut_jour, debut_nuit = bornes_jour()
	return "jour" if debut_jour - _EPS <= pos < debut_nuit - _EPS else "nuit"


def periode_journee(now: float) -> str:
	"""« jour » ou « nuit » à l'instant `now` — la même pour tous les joueurs."""
	return _periode_a(position_dans_le_jour(now))


def heure_telluris(now: float) -> dict:
	"""{heure, minute, libelle « HH:MM »} de Telluris (horloge de 24 h) à l'instant `now`."""
	minutes = math.floor(position_dans_le_jour(now) * MINUTES_PAR_JOUR / secondes_par_jour() + _EPS)
	minutes = min(MINUTES_PAR_JOUR - 1, max(0, minutes))
	h, m = divmod(minutes, 60)
	return {"heure": h, "minute": m, "libelle": f"{h:02d}:{m:02d}"}


def _moment_a(pos: float, periode: str) -> str:
	spj = secondes_par_jour()
	debut_jour, debut_nuit = bornes_jour()
	if periode == "jour":
		part = (pos - debut_jour) / max(_EPS, debut_nuit - debut_jour)
	else:
		part = ((pos - debut_nuit) % spj) / max(_EPS, spj - (debut_nuit - debut_jour))
	moments = MOMENTS[periode]
	return moments[min(len(moments) - 1, max(0, int(part * len(moments))))]


def etat_journee(now: float) -> dict:
	"""Tout ce que le jeu sait du moment : date (`date_telluris`), heure, période, moment dit,
	`ecoule_s` depuis minuit de Telluris, `reste_s` avant le prochain changement de période,
	son instant réel (`changement_epoch`) et la période qui suivra (`periode_suivante`)."""
	pos = position_dans_le_jour(now)
	periode = _periode_a(pos)
	debut_jour, debut_nuit = bornes_jour()
	if periode == "jour":
		prochain = debut_nuit
	elif pos < debut_jour - _EPS:
		prochain = debut_jour
	else:
		prochain = secondes_par_jour() + debut_jour
	heure = heure_telluris(now)
	return {"date": date_telluris(now), "heure": heure["libelle"], "heure_h": heure["heure"],
			"minute": heure["minute"], "periode": periode, "moment": _moment_a(pos, periode),
			"ecoule_s": pos, "reste_s": prochain - pos,
			"changement_epoch": float(now) + (prochain - pos),
			"periode_suivante": "nuit" if periode == "jour" else "jour"}


def periode_forcee(character: dict | None) -> str | None:
	"""Période imposée par le banc 🧪 — jamais pour un personnage qui n'est pas de test."""
	if not (character or {}).get("test"):
		return None
	v = (character or {}).get(CHAMP_PERIODE_FORCEE)
	return v if v in PERIODES else None


def periode_effective(character: dict | None, now: float) -> str:
	"""Période lue par les conditions : celle du monde, sauf forçage du banc 🧪."""
	return periode_forcee(character) or periode_journee(now)


def moment_effectif(character: dict | None, now: float) -> str:
	"""Le moment dit (placeholder {moment}) ; période forcée par le banc 🧪 ⇒ son moment médian."""
	force = periode_forcee(character)
	if force and force != periode_journee(now):
		moments = MOMENTS[force]
		return moments[len(moments) // 2]
	return etat_journee(now)["moment"]


def filtre_periode_valide(filtre) -> bool:
	return isinstance(filtre, str) and filtre in PERIODES


def periode_ok(filtre, periode: str | None) -> bool:
	"""La condition `periode: "jour" | "nuit"`, PARTAGÉE dialogues + accès + présence de PNJ.
	Fail-closed : valeur inconnue ⇒ faux ; période inconnue (contexte sans heure) ⇒ faux."""
	return filtre_periode_valide(filtre) and filtre == periode


def lieu_exterieur(lieu_doc: dict | None) -> bool:
	"""Le lieu est-il à ciel ouvert ? Tag `interieur` > tag `exterieur` > catégorie."""
	tags = (lieu_doc or {}).get("tags") or []
	if "interieur" in tags:
		return False
	return "exterieur" in tags or (lieu_doc or {}).get("categorie") in CATEGORIES_EXTERIEUR


def lieu_sans_icone(lieu_doc: dict | None) -> bool:
	"""Lieu tagué `interieur` : l'en-tête de /play n'affiche que l'heure, sans ☀ / 🌙 / 🌅 / 🌇."""
	return "interieur" in ((lieu_doc or {}).get("tags") or [])


def cycle_payload(now: float, lieu_doc: dict | None = None, character: dict | None = None) -> dict:
	"""Ce que le client (`scripts/cycle.js`) lit pour avancer l'horloge SANS requête : les
	paramètres du calendrier, l'état calculé au rendu, la période forcée (banc 🧪) et si le
	lieu se voile la nuit. Le client ne reçoit aucune horloge propre : il refait le même calcul
	sur l'heure réelle, commune à tous. `serveur_s` = l'instant du serveur au rendu : le client
	en tire l'écart avec l'horloge du PC et s'y recale (un PC déréglé ne change pas la période)."""
	etat = etat_journee(now)
	return {"origine": float(character_stats.CALENDRIER_ORIGINE), "serveur_s": float(now),
			"secondes_par_jour": secondes_par_jour(), "fraction_nuit": fraction_nuit(),
			"mois": list(MOIS), "heure": etat["heure"], "periode": etat["periode"],
			"transition_heures": CYCLE_TRANSITION_HEURES,
			"forcee": periode_forcee(character), "exterieur": lieu_exterieur(lieu_doc),
			"sans_icone": lieu_sans_icone(lieu_doc)}


# ─── Lecture d'un événement ─────────────────────────────────────────────────────────────

def _jour_an_debut(event: dict) -> int | None:
	debut = (event or {}).get("debut") or {}
	try:
		mois, jour = int(debut.get("mois")), int(debut.get("jour"))
	except (TypeError, ValueError):
		return None
	if not (1 <= mois <= MOIS_PAR_AN and 1 <= jour <= JOURS_PAR_MOIS):
		return None
	return (mois - 1) * JOURS_PAR_MOIS + (jour - 1)


def duree(event: dict) -> int:
	try:
		return max(1, int((event or {}).get("duree_jours") or 1))
	except (TypeError, ValueError):
		return 1


def _rythme(event: dict):
	"""(periode, offsets, decalage) d'un événement récurrent, ou None pour un ponctuel.
	Une année y porte une édition si (y − 1 − decalage) mod periode ∈ offsets."""
	rec = (event or {}).get("recurrence")
	if rec is None:
		return None
	if not isinstance(rec, dict):
		return False
	try:
		decalage = int(rec.get("decalage") or 0)
	except (TypeError, ValueError):
		return False
	cycle = rec.get("cycle")
	if cycle is not None:
		if not isinstance(cycle, list) or not cycle or not all(isinstance(c, int) and not isinstance(c, bool) and c > 0 for c in cycle):
			return False
		offsets, cumul = [], 0
		for c in cycle:
			offsets.append(cumul)
			cumul += c
		return cumul, offsets, decalage
	try:
		annees = int(rec.get("annees", 1))
	except (TypeError, ValueError):
		return False
	if annees < 1:
		return False
	return annees, [0], decalage


def annee_a_une_edition(event: dict, annee: int) -> bool:
	r = _rythme(event)
	if r is False:
		return False
	if r is None:
		try:
			return int(((event or {}).get("debut") or {}).get("annee")) == annee
		except (TypeError, ValueError):
			return False
	periode, offsets, decalage = r
	return (annee - 1 - decalage) % periode in offsets


def numero_edition(event: dict, annee: int) -> int:
	"""Rang de l'édition de l'année `annee` (0, 1, 2… d'une édition à la suivante) : sert au
	tirage DÉTERMINISTE de l'énigme de l'édition. Ponctuel ⇒ 0."""
	r = _rythme(event)
	if not r:
		return 0
	periode, offsets, decalage = r
	k = annee - 1 - decalage
	tour, reste = divmod(k, periode)
	rang = max((i for i, o in enumerate(offsets) if o <= reste), default=0)
	return tour * len(offsets) + rang


def edition_en_cours(event: dict, now: float) -> dict | None:
	"""L'édition qui couvre le jour courant : {annee, debut, fin} (jours absolus, fin exclue),
	ou None. Cherche l'année courante et celles d'avant que la durée peut atteindre."""
	s = _jour_an_debut(event)
	if s is None:
		return None
	j = jour_absolu(now)
	annee = j // JOURS_PAR_AN + 1
	d = duree(event)
	for recul in range(0, d // JOURS_PAR_AN + 2):
		y = annee - recul
		if not annee_a_une_edition(event, y):
			continue
		debut = (y - 1) * JOURS_PAR_AN + s
		if debut <= j < debut + d:
			return {"annee": y, "debut": debut, "fin": debut + d}
	return None


def prochaine_edition(event: dict, now: float) -> dict | None:
	"""La prochaine édition qui COMMENCE après le jour courant (exclu), ou None."""
	s = _jour_an_debut(event)
	if s is None:
		return None
	j = jour_absolu(now)
	annee = j // JOURS_PAR_AN + 1
	for avance in range(0, _RECHERCHE_ANNEES_MAX + 1):
		y = annee + avance
		if not annee_a_une_edition(event, y):
			continue
		debut = (y - 1) * JOURS_PAR_AN + s
		if debut > j:
			return {"annee": y, "debut": debut, "fin": debut + duree(event)}
	return None


def en_cours(event: dict, now: float) -> bool:
	return edition_en_cours(event, now) is not None


def jours_avant(event: dict, now: float) -> int | None:
	"""0 si l'événement est en cours, sinon le nombre de jours de Telluris avant la prochaine
	édition, None s'il n'en a plus."""
	if en_cours(event, now):
		return 0
	nxt = prochaine_edition(event, now)
	return None if nxt is None else nxt["debut"] - jour_absolu(now)


def debut_epoch(jour_abs: int) -> int:
	"""Instant réel où commence ce jour de Telluris (pour l'interface et l'admin)."""
	return int(float(character_stats.CALENDRIER_ORIGINE) + jour_abs * secondes_par_jour())


# ─── Où un événement a lieu ─────────────────────────────────────────────────────────────

def events_du_monde(find_docs_fn) -> list:
	"""Tous les docs `event:*` (type `event`), par la recherche injectée — mise en cache de
	contenu par `db.config.find_docs` (préfixe `event:` classé). Illisibles écartés."""
	try:
		docs = find_docs_fn({"type": "event"}) or []
	except Exception:
		return []
	return [d for d in docs if isinstance(d, dict) and str(d.get("_id", "")).startswith("event:")
			and not fautes_event(d)]


def concerne(event: dict, lieu_id: str | None, ancetres: list | tuple = ()) -> bool:
	"""Vrai si `lieu_id` est un des `lieux` de l'événement, ou si sa CITÉ en est une (un
	ancêtre de `ancetres`, chaîne des `lieu_parent` du lieu)."""
	if not lieu_id:
		return False
	lieux = set((event or {}).get("lieux") or [])
	cite = (event or {}).get("cite")
	if cite:
		lieux.add(cite)
	return lieu_id in lieux or any(a in lieux for a in ancetres)


def ancetres(lieu_doc: dict | None, get_doc_fn, profondeur: int = 6) -> list:
	"""Chaîne des `lieu_parent` d'un lieu, du parent direct vers le haut."""
	out, courant = [], lieu_doc or {}
	for _ in range(profondeur):
		parent = courant.get("lieu_parent")
		if not parent or not isinstance(parent, str) or parent in out:
			break
		out.append(parent)
		courant = get_doc_fn(parent) or {}
	return out


def events_en_cours(events: list, now: float, lieu_id: str | None = None,
					ancetres_lieu: list | tuple = ()) -> list:
	"""Événements en cours, ceux qui concernent `lieu_id` seulement s'il est donné."""
	return [e for e in events or []
			if en_cours(e, now) and (lieu_id is None or concerne(e, lieu_id, ancetres_lieu))]


def prochains_events(events: list, now: float, horizon_jours: int | None = None,
					 cites: set | None = None) -> list:
	"""Événements en cours ou qui commencent dans l'horizon (jours de Telluris), triés du plus
	proche au plus lointain : [{event, jours, en_cours}]. `cites` limite aux cités données."""
	horizon = character_stats.EVENT_HORIZON_JOURS if horizon_jours is None else horizon_jours
	out = []
	for e in events or []:
		if cites is not None and e.get("cite") not in cites:
			continue
		j = jours_avant(e, now)
		if j is None or j > horizon:
			continue
		out.append({"event": e, "jours": j, "en_cours": j == 0})
	out.sort(key=lambda x: (x["jours"], x["event"].get("_id") or ""))
	return out


# ─── Contenu tiré par édition ───────────────────────────────────────────────────────────

def enigme_de_l_edition(event: dict, now: float) -> str | None:
	"""L'énigme ouverte pendant l'édition en cours : `enigmes[numero % n]`, DÉTERMINISTE (même
	énigme pour tous, une autre à l'édition suivante). Hors édition ou sans liste ⇒ None."""
	enigmes = [x for x in (event or {}).get("enigmes") or [] if isinstance(x, str) and x]
	ed = edition_en_cours(event, now)
	if not enigmes or ed is None:
		return None
	return enigmes[numero_edition(event, ed["annee"]) % len(enigmes)]


def cle_edition(event: dict, now: float) -> str | None:
	"""`event:x@annee` de l'édition en cours (bulle d'annonce vue une fois par édition)."""
	ed = edition_en_cours(event, now)
	return None if ed is None else f"{event.get('_id')}@{ed['annee']}"


def est_grande_fete(event: dict) -> bool:
	return (event or {}).get("categorie") in GRANDES_FETES


# ─── Contrôle d'un doc ──────────────────────────────────────────────────────────────────

def fautes_event(doc: dict) -> list:
	"""Fautes qui rendraient un `event:*` inerte en silence (générateur, /admin/evenements)."""
	fautes = []
	if not isinstance(doc, dict) or not str(doc.get("_id", "")).startswith("event:"):
		return ["_id sans préfixe event:"]
	if not doc.get("nom"):
		fautes.append("nom absent")
	if doc.get("categorie") not in CATEGORIES:
		fautes.append(f"categorie inconnue : {doc.get('categorie')!r}")
	if not str(doc.get("cite") or "").startswith("lieu:"):
		fautes.append("cite absente ou sans préfixe lieu:")
	if _jour_an_debut(doc) is None:
		fautes.append("debut illisible (mois 1-12, jour 1-30)")
	if not isinstance(doc.get("duree_jours"), int) or doc["duree_jours"] < 1:
		fautes.append("duree_jours doit être un entier ≥ 1")
	r = _rythme(doc)
	if r is False:
		fautes.append("recurrence illisible")
	elif r is None and not isinstance((doc.get("debut") or {}).get("annee"), int):
		fautes.append("événement ponctuel sans debut.annee")
	for cle in ("lieux", "enigmes", "rumeurs", "ambiances"):
		if cle in doc and not (isinstance(doc[cle], list) and all(isinstance(x, str) and x for x in doc[cle])):
			fautes.append(f"{cle} doit être une liste de chaînes")
	if any(not str(x).startswith("lieu:") for x in doc.get("lieux") or []):
		fautes.append("lieux : préfixe lieu: attendu")
	if any(not str(x).startswith("enigme:") for x in doc.get("enigmes") or []):
		fautes.append("enigmes : préfixe enigme: attendu")
	images = doc.get("images")
	if images is not None and not (isinstance(images, dict) and all(
			str(k).startswith("lieu:") and isinstance(v, list) and all(isinstance(f, str) and f for f in v)
			for k, v in images.items())):
		fautes.append("images : {lieu:x: [fichiers]} attendu")
	if doc.get("souvenir") is not None and not str(doc["souvenir"]).startswith("item:"):
		fautes.append("souvenir : préfixe item: attendu")
	return fautes


# ─── Condition `event` (barrières, présence des PNJ, dialogues) ─────────────────────────
# Forme : {"event": {"id": "event:x", "attendu"?: bool, "dans_jours"?: int ≥ 0,
#                    "enigme"?: "enigme:y"}}. UN prédicat (`event_ok`) pour les deux
# vocabulaires : `acces` (lit le doc et l'horloge) et `pnj.condition_ok` (lit l'état des
# événements injecté par le router dans le contexte). Fail-closed : filtre mal formé ⇒ faux.
#   · sans sous-filtre : l'événement est EN COURS ;
#   · `dans_jours: N`  : en cours OU commence dans au plus N jours (un PNJ en parle AVANT) ;
#   · `enigme: E`      : E est l'énigme tirée pour l'édition en cours ;
#   · `attendu: false` : la négation, comme partout.

EVENT_CLES = frozenset({"id", "attendu", "dans_jours", "enigme"})

# Champ du personnage (de TEST seulement) qui force un événement « en cours » : posé par le
# banc 🧪 (`banc_test.forcer_condition`), lu par `etat_event`. Ignoré hors personnage de test.
CHAMP_FORCES = "events_forces"


def events_forces(character: dict | None) -> set:
	"""Événements forcés par le banc 🧪 — jamais pour un personnage qui n'est pas de test."""
	if not (character or {}).get("test"):
		return set()
	return {x for x in (character or {}).get(CHAMP_FORCES) or [] if isinstance(x, str)}


def etat_event(event: dict | None, now: float, forces: set | frozenset = frozenset()) -> dict | None:
	"""{jours, enigme} d'un événement : `jours` = 0 en cours, N avant la prochaine édition,
	None plus jamais ; `enigme` = celle de l'édition en cours. Forcé ⇒ en cours, avec
	l'énigme de l'édition de l'année courante. Doc absent ou illisible ⇒ None."""
	if not isinstance(event, dict) or fautes_event(event):
		return None
	if event.get("_id") in forces:
		enigmes = [x for x in event.get("enigmes") or [] if isinstance(x, str) and x]
		annee = jour_absolu(now) // JOURS_PAR_AN + 1
		return {"jours": 0,
				"enigme": enigmes[numero_edition(event, annee) % len(enigmes)] if enigmes else None}
	return {"jours": jours_avant(event, now), "enigme": enigme_de_l_edition(event, now)}


def etats_events(events: list, now: float, forces: set | frozenset = frozenset()) -> dict:
	"""{event_id: etat} de tous les événements — contexte des conditions de dialogue."""
	out = {}
	for e in events or []:
		etat = etat_event(e, now, forces)
		if etat is not None:
			out[e["_id"]] = etat
	return out


def filtre_event_valide(filtre) -> bool:
	if not isinstance(filtre, dict) or not str(filtre.get("id") or "").startswith("event:"):
		return False
	if set(filtre) - EVENT_CLES:
		return False
	if "attendu" in filtre and not isinstance(filtre["attendu"], bool):
		return False
	if "dans_jours" in filtre and not (isinstance(filtre["dans_jours"], int)
									   and not isinstance(filtre["dans_jours"], bool)
									   and filtre["dans_jours"] >= 0):
		return False
	if "enigme" in filtre and not str(filtre["enigme"] or "").startswith("enigme:"):
		return False
	return True


def event_ok(filtre, etat: dict | None) -> bool:
	"""La condition `event` sur l'état de SON événement (`etat_event`). Fail-closed : filtre
	mal formé ⇒ faux, quel que soit `attendu` ; événement inconnu ⇒ jamais en cours."""
	if not filtre_event_valide(filtre):
		return False
	jours = (etat or {}).get("jours")
	if "dans_jours" in filtre:
		vrai = jours is not None and jours <= filtre["dans_jours"]
	else:
		vrai = jours == 0
	if vrai and "enigme" in filtre:
		vrai = (etat or {}).get("enigme") == filtre["enigme"]
	return vrai is filtre.get("attendu", True)


# ─── Service PNJ `evenements` : ce qu'un habitant dit des fêtes de sa ville ──────────────

def rumeur_du_jour(event: dict, now: float) -> str:
	"""Une phrase de `event.rumeurs`, stable pour un jour de Telluris (un refresh ne la change
	pas), différente d'un jour à l'autre."""
	rumeurs = [r for r in (event or {}).get("rumeurs") or [] if isinstance(r, str) and r]
	if not rumeurs:
		return ""
	return rumeurs[jour_absolu(now) % len(rumeurs)]


def texte_evenements(prochains: list, now: float) -> str:
	"""La réplique d'un PNJ sur les fêtes de sa cité (`prochains_events`) : nom, écart en jours
	de Telluris (jamais d'heure réelle), et la rumeur du jour. Vide si rien n'est en vue."""
	morceaux = []
	for p in prochains or []:
		e = p["event"]
		ecart = "en ce moment" if p.get("en_cours") else libelle_ecart(int(p.get("jours") or 0))
		phrase = f"{e.get('nom', '—')}, {ecart}."
		rumeur = rumeur_du_jour(e, now)
		morceaux.append(f"{phrase} {rumeur}".strip())
	return "\n\n".join(morceaux)


# ─── Affiches au tableau des auberges ───────────────────────────────────────────────────

def pays_de(lieu_doc: dict | None, get_doc_fn) -> str | None:
	"""Le premier ancêtre de catégorie `pays` (le lieu lui-même s'il en est un)."""
	if (lieu_doc or {}).get("categorie") == "pays":
		return lieu_doc.get("_id")
	for a in ancetres(lieu_doc, get_doc_fn):
		if (get_doc_fn(a) or {}).get("categorie") == "pays":
			return a
	return None


def nom_de_cite(cite_doc: dict | None) -> str:
	"""Le nom d'une cité pour une phrase : son libellé sans « La capitale » ni « La cité de »
	(« La capitale Lutècia » → « Lutècia »)."""
	import re
	return re.sub(r"^(la capitale|la cité de|la cité d'|la ville de|la ville d')\s*", "",
				  str((cite_doc or {}).get("label") or ""), flags=re.IGNORECASE).strip()


def affiches(events: list, now: float, lieu_doc: dict | None, get_doc_fn) -> list:
	"""Affiches DÉRIVÉES (jamais écrites en base) des fêtes en cours ou dans l'horizon des
	cités du même pays que la taverne : [{texte}], de la plus proche à la plus lointaine."""
	pays = pays_de(lieu_doc, get_doc_fn)
	if not pays:
		return []
	out = []
	for p in prochains_events(events, now):
		e = p["event"]
		cite_doc = get_doc_fn(e.get("cite")) or {}
		if pays_de(cite_doc, get_doc_fn) != pays:
			continue
		ecart = "en ce moment" if p["en_cours"] else libelle_ecart(p["jours"])
		cite = nom_de_cite(cite_doc) or e.get("cite", "")
		out.append({"texte": f"🎉 {e.get('nom', '—')} — {cite}, {ecart}."})
	return out


# ─── Routes plus sûres autour d'une cité en fête ────────────────────────────────────────
# Pendant une fête, les Paladins tiennent les chemins : les combats de zone baissent
# (`EVENT_ROUTES_FACTEUR`) sur la cité, ses sous-lieux, et les lieux à au plus
# `EVENT_ROUTES_PAS` connexions. ⚠️ Une carte de PAYS n'est jamais traversée par cette
# recherche (elle jouxte toutes ses cités : une fête de Lutècia apaiserait toute la France) —
# même règle que le voisinage des secours (`secours.voisinage`, `CATEGORIE_PAYS`).

def _voisins(lieu_id: str, connexions_fn) -> list:
	out = []
	for conn in (connexions_fn(lieu_id) or []):
		for n in (conn or {}).get("nodes") or []:
			lid = n.get("lieu") if isinstance(n, dict) else None
			if lid and lid != lieu_id and lid not in out:
				out.append(lid)
	return out


def lieu_proche_d_une_fete(lieu_doc: dict | None, events_en_cours: list, get_doc_fn,
						   connexions_fn, pas: int | None = None) -> bool:
	"""Ce lieu est-il une cité en fête (ou un de ses sous-lieux), ou à ≤ `pas` connexions d'un
	des lieux de la fête ? Parcours en largeur DEPUIS le lieu (une requête par lieu atteint),
	pays exclus. Aucune fête en cours ⇒ faux sans rien lire."""
	if not events_en_cours or not lieu_doc:
		return False
	pas = character_stats.EVENT_ROUTES_PAS if pas is None else pas
	cibles = set()
	for e in events_en_cours:
		cibles.update(e.get("lieux") or [])
		if e.get("cite"):
			cibles.add(e["cite"])
	depart = lieu_doc.get("_id")
	if depart in cibles or any(a in cibles for a in ancetres(lieu_doc, get_doc_fn)):
		return True
	if lieu_doc.get("categorie") == "pays":
		return False
	vus, frontiere = {depart}, [depart]
	for _ in range(max(0, int(pas))):
		suivante = []
		for lid in frontiere:
			for v in _voisins(lid, connexions_fn):
				if v in vus:
					continue
				vus.add(v)
				if v in cibles:
					return True
				if (get_doc_fn(v) or {}).get("categorie") == "pays":
					continue
				suivante.append(v)
		frontiere = suivante
	return False


def facteur_routes(lieu_doc: dict | None, events: list, now: float, get_doc_fn,
				   connexions_fn, forces=frozenset()) -> float:
	"""Multiplicateur des combats de zone : `EVENT_ROUTES_FACTEUR` près d'une fête, 1 sinon."""
	actifs = [e for e in events or [] if en_cours(e, now) or e.get("_id") in forces]
	if lieu_proche_d_une_fete(lieu_doc, actifs, get_doc_fn, connexions_fn):
		return float(character_stats.EVENT_ROUTES_FACTEUR)
	return 1.0


# ─── Auberges pleines ───────────────────────────────────────────────────────────────────

def facteur_auberge(lieu_doc: dict | None, events: list, now: float, get_doc_fn,
					forces=frozenset()) -> float:
	"""Multiplicateur du prix de la nuit dans une taverne : `EVENT_AUBERGE_FACTEUR` pendant une
	GRANDE fête (foire, pèlerinage, tournoi, carnaval) de sa cité, 1 sinon — les
	commémorations d'un jour ne remplissent pas les chambres."""
	if not lieu_doc:
		return 1.0
	anc = ancetres(lieu_doc, get_doc_fn)
	for e in events or []:
		if est_grande_fete(e) and (en_cours(e, now) or e.get("_id") in forces) \
				and concerne(e, lieu_doc.get("_id"), anc):
			return float(character_stats.EVENT_AUBERGE_FACTEUR)
	return 1.0


# ─── Souvenirs et carnet : le premier succès à une fête ─────────────────────────────────
# `event.quetes` = les ids des épreuves de la fête (offres écrites : apport, escorte…). Au
# PREMIER succès à l'une d'elles, le personnage reçoit le SOUVENIR de la fête (une fois par fête,
# jamais renouvelé : `events_souvenirs`) ; chaque succès note la ligne `carnet` au journal.
# Effets du souvenir PORTÉ (doc item, champ `souvenir: {cite}`) : un cran de relation avec sa
# cité chez ses marchands, NON cumulatif (`bonus_relation_souvenir`), et les répliques de
# reconnaissance écrites sous la condition `item` existante. ⚠️ Convention 3 : il n'ouvre ni
# plafond ni tarif d'XP — seulement le prix des marchands de SA cité.

CHAMP_SOUVENIRS = "events_souvenirs"


def event_de_quete(quete_id: str | None, events: list) -> dict | None:
	if not quete_id:
		return None
	return next((e for e in events or [] if quete_id in (e.get("quetes") or [])), None)


def recompense_de_fete(character: dict, quete_id: str | None, events: list) -> dict | None:
	"""Ce que rapporte une épreuve de fête réussie (mute `events_souvenirs`, sans sauver) :
	{event, souvenir (id d'item ou None si déjà reçu), carnet}. None hors épreuve de fête."""
	e = event_de_quete(quete_id, events)
	return None if e is None else crediter_fete(character, e)


def crediter_fete(character: dict, e: dict) -> dict:
	"""Le succès à une fête, quelle que soit l'épreuve (quête, combat des grands jeux) — cf. `recompense_de_fete`."""
	recus = [x for x in (character or {}).get(CHAMP_SOUVENIRS) or [] if isinstance(x, str)]
	souvenir = None
	if e.get("souvenir") and e["_id"] not in recus:
		souvenir = e["souvenir"]
		recus.append(e["_id"])
		character[CHAMP_SOUVENIRS] = recus
	return {"event": e["_id"], "souvenir": souvenir, "carnet": e.get("carnet") or ""}


def bonus_relation_souvenir(refs_portees: list, cite_id: str | None, get_doc_fn) -> int:
	"""+1 si l'une des références PORTÉES est un souvenir de cette cité, 0 sinon (non
	cumulatif : un cran par cité, quel que soit le nombre de souvenirs)."""
	if not cite_id:
		return 0
	for ref in refs_portees or []:
		iid = ref.get("item") if isinstance(ref, dict) else ref
		if not isinstance(iid, str) or not iid.startswith("item:souvenir"):
			continue
		if ((get_doc_fn(iid) or {}).get("souvenir") or {}).get("cite") == cite_id:
			return 1
	return 0
