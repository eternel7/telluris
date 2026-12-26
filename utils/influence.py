# utils/influence.py
# Interactions d'influence auprès des personnalités d'une cité (docs/conception_interactions_influence.md).
# Logique PURE : aucune DB, mute sans sauver (l'endpoint persiste), hasard injecté (`rand_fn`).
#
# Une PERSONNALITÉ = un doc `pnj:*` qui porte un bloc `influence` (siège, cité, antichambre, intermédiaire,
# offres) — une seule identité par personne (Auteur, 08/12/2026) ; celle qu'on ne rencontre jamais (le Grand
# Coësre) est un `pnj:*` présent dans aucun lieu. Elle porte sur chaque personnage six OPINIONS
# indépendantes, cachées : confiance · respect · dépendance · crainte · dette · intérêt. Le joueur n'en
# voit que l'ÉTAPE qui s'en déduit (inconnu → connu → interlocuteur → allié, ou rival) et un ou deux
# INDICES (« On vous doit un service. »).
#
# Opinions sur le personnage : `character["influence"][personnalite_id] = {"opinions": {…}, "sortes":
# {cle_offre: n}}` — champ absent ⇒ tout à 0, aucune migration. Elles ne retombent JAMAIS sans contact
# (aucun tick, décision de l'Auteur du 06/12/2026) : seuls les actes du joueur les font bouger.
#
# Offres : écrites dans le bloc `influence` du PNJ (`offres: [{cle, titre, description, etape_min, objectif,
# impacts, perdant?, recompenses?}]`), tirées À L'ENTRÉE dans l'antichambre (même sémantique que
# `pnj_present` : un rechargement ne re-tire rien, ressortir et rentrer re-tire) et confiées par
# l'intermédiaire. Chaque offre est une mécanique DÉJÀ en jeu :
#   • `kill`, `collect`, `visite` — quête ordinaire du moteur, rendue à l'antichambre ;
#   • `chasse {cible, lieu, profil}` — une bête d'exception, de grade ÉCRIT ; sa case est tirée à
#     l'ACCEPTATION (carte de pays réduite aux abords de la cité, comme le tableau d'une capitale), rendue à
#     l'antichambre ;
#   • `enigme {cible}` — une affaire à démêler (doc `enigme:*`) ; l'offre disparaît une fois l'énigme résolue
#     (elle l'est pour toujours), rendue à l'antichambre ;
#   • `transport` — course ordinaire, soldée chez le destinataire ;
#   • `escorte {destination, proteges, rencontre?}` — escorte ordinaire, soldée en arrivant à destination ;
#     Une chasse ou une escorte écrite vise UN être nommé : réussie, elle ne revient plus (`UNIQUES`) ;
#   • `secours` — aventuriers en péril autour de la cité (`utils/secours.py`), lieu et personnes tirés à
#     l'ACCEPTATION, ramenés à l'antichambre. Une seule escorte ou un seul secours à la fois.
# La quête porte un bloc `influence` figé à l'acceptation ; c'est
# `quetes.appliquer_recompenses` — chokepoint unique des récompenses — qui le lit (`appliquer_reussite`).
#
# Rendement décroissant (pas de farm, aucun plafond d'offres) : la n-ième réussite de la MÊME offre auprès
# de la même personnalité ne rapporte que `INFLUENCE_DECROISSANCE ** n` de ses gains (jamais moins que
# `INFLUENCE_RENDEMENT_MIN`), et l'Intérêt ne monte qu'à la première (« jamais par la répétition »). Les baisses, elles, tombent entières.
#
# Aucun avantage de combat : rien ici ne touche équipement, stats ou PV (canon § 12).
#
# Trois champs facultatifs du doc, tous lus À LA LECTURE (absents ⇒ comportement d'avant, aucune
# migration ; Mu, docs/conception_influence_mu.md § 1 et § 3) :
#   • `influence.opinions_depart` = {opinion: code} — l'accueil d'une cité selon l'interlocuteur ;
#   • `influence.souvenirs` = [{conditions, impacts}] — la mémoire de la trame : un acte passé déplace
#     les opinions. DÉRIVÉ, jamais stocké : il compte une seule fois, quoi qu'il arrive ensuite ;
#   • `offres[].conditions` = l'offre n'est proposée qu'une fois ces conditions remplies.
# Opinion lue = part STOCKÉE (les actes de la relation, bornée à l'écriture) + départ + souvenirs, bornée.
# Conditions : le vocabulaire COMMUN des lieux et des dialogues (`acces.CONDITIONS_CONNUES`), liste en ET, fail-closed ;
# forme courte `{"quete_reussie": "quete:x"}` admise. `marque_dialogue` retient une issue PARLÉE, comme celle de Hemo.

import random
import uuid

from models import character_stats

OPINIONS = ("confiance", "respect", "dependance", "crainte", "dette", "interet")
# Étapes POSITIVES, dans l'ordre ; `rival` est hors de l'échelle (il ferme les offres).
ETAPES = ("inconnu", "connu", "interlocuteur", "allie")
RIVAL = "rival"
LIBELLES_ETAPE = {
	"inconnu": "Inconnu", "connu": "Connu", "interlocuteur": "Interlocuteur", "allie": "Allié", RIVAL: "Rival",
}
# Mécaniques acceptées dans une offre — chacune déjà en jeu, aucune règle neuve.
MECANIQUES = ("kill", "collect", "visite", "transport", "chasse", "escorte", "secours", "enigme")
# Mécaniques RENDUES à l'antichambre (transport, escorte et secours se soldent en arrivant à destination).
RENDUES_ICI = ("kill", "collect", "visite", "chasse", "enigme")
# Mécaniques qui confient des personnes : une seule en cours à la fois.
PERSONNES = ("escorte", "secours")
# Celles qui visent un être précis : jamais deux fois.
UNIQUES = ("chasse", "escorte")

# ── Choix au rendu (conception § 4) : une offre SENSIBLE qui rapporte une preuve, un document ou une
# information porte `rendus = {preuve, concerne, prix, autre?, pegre?}` ; l'objectif atteint, le joueur décide.
#   remettre  au commanditaire : les impacts de l'offre, son perdant, son cuivre
#   autre     à `autre`, dans SON antichambre : il doit un service ; le commanditaire l'apprend (trahison)
#   vendre    à `pegre`, dans son antichambre : `prix` ; `concerne` craint
#   garder    preuve gardée contre `concerne`, à monnayer UNE fois chez lui (`monnayer_silence`, `prix`)
#   detruire  rien ne se sait ; `concerne` doit un service
# Vendre, garder, détruire : la mission n'est pas rendue, Confiance − du commanditaire (Auteur, 22/12).
# Quelle que soit l'issue, l'offre ne revient pas (la preuve est unique). Le milieu clandestin n'existe pas
# encore : son « + » se pose en Confiance chez la personnalité de la pègre.
MECANIQUES_A_PREUVE = ("visite", "enigme")
CLES_RENDUS = ("preuve", "concerne", "prix", "autre", "pegre")
# issue → [(rôle dans l'affaire, impacts)] ; `remettre` suit l'offre elle-même.
IMPACTS_ISSUE = {
	"remettre": [],
	"autre": [("autre", {"dette": "++"}), ("personnalite", {"confiance": "--"})],
	"vendre": [("pegre", {"confiance": "+"}), ("concerne", {"crainte": "+"}), ("personnalite", {"confiance": "-"})],
	"garder": [("personnalite", {"confiance": "-"})],
	"detruire": [("concerne", {"dette": "+"}), ("personnalite", {"confiance": "-"})],
}
IMPACTS_SILENCE = {"crainte": "+", "confiance": "--"}

# ── Faveurs (conception § 5) : `influence.faveurs = [{cle, titre, type, description?, lieu?}]`, à demander
# une fois `interlocuteur`. Une faveur consomme de la Dette (COUT_FAVEUR), jusqu'à faire du joueur l'obligé de la
# personnalité : tant que la Dette est négative, plus aucune faveur, et chaque affaire menée pour elle en
# rembourse REMBOURSEMENT. Aucune n'aide au combat (canon § 12).
#   remise          prix de faveur chez les marchands de sa cité, INFLUENCE_FAVEUR_REMISE_H (temps réel) ; lu par
#                   `marche._avec_faveur`, la relation (`value`) ne bouge pas
#   renseignement   lieu exact, sans jet ni portée, de ce que cherche une quête en cours (kill / collect)
#   laissez_passer  ouvre `lieu` (bloc `acces`) comme le ferait son gardien
FAVEURS = ("remise", "renseignement", "laissez_passer")
ETAPE_FAVEUR = "interlocuteur"
COUT_FAVEUR = "--"
REMBOURSEMENT = "+"

PREFIXE = "pnj:"

# Indices (textes d'interface : clarté d'abord). Une opinion n'en donne un qu'à partir de
# INFLUENCE_INDICE_SEUIL en valeur absolue ; les deux plus marquées seulement.
_INDICES = {
	("confiance", 1): "On vous croit sur parole.",
	("confiance", -1): "On se méfie de vous.",
	("respect", 1): "On parle de vous avec égards.",
	("respect", -1): "On doute de vos talents.",
	("dependance", 1): "On compte sur vous.",
	("crainte", 1): "On vous surveille de près.",
	("dette", 1): "On vous doit un service.",
	("dette", -1): "Vous lui devez un service.",
	("interet", 1): "Vos vues s'accordent.",
	("interet", -1): "Vos intérêts divergent.",
}


# ── Lecture des opinions ─────────────────────────────────────────────────────────

def est_personnalite(doc) -> bool:
	"""Un doc PNJ qui porte un bloc `influence` ? Sert de garde aux lecteurs de `giver` qui attendent un lieu."""
	return isinstance(doc, dict) and str(doc.get("_id", "")).startswith(PREFIXE) and isinstance(doc.get("influence"), dict)


def id_personnalite(v) -> bool:
	"""Forme d'un id de personnalité (`pnj:…`) — contrôle de forme seul, le bloc se vérifie sur le doc."""
	return isinstance(v, str) and v.startswith(PREFIXE) and len(v) > len(PREFIXE)


def bloc_perso(doc: dict) -> dict:
	"""Le bloc `influence` d'une personnalité (vide sinon)."""
	b = (doc or {}).get("influence")
	return b if isinstance(b, dict) else {}


def _bloc(character: dict, pid: str, creer: bool = False) -> dict:
	tout = (character or {}).get("influence")
	if not isinstance(tout, dict):
		if not creer:
			return {}
		tout = {}
		character["influence"] = tout
	bloc = tout.get(pid)
	if not isinstance(bloc, dict):
		if not creer:
			return {}
		bloc = {}
		tout[pid] = bloc
	return bloc


def _clauses(conds):
	"""Clauses au format COMMUN : `{"quete_reussie": "quete:x"}` (forme courte des docs en base) → `{"id": …}`."""
	if not isinstance(conds, list):
		return conds
	return [{"quete_reussie": {"id": c["quete_reussie"]}}
			if isinstance(c, dict) and len(c) == 1 and isinstance(c.get("quete_reussie"), str) else c for c in conds]


def fautes_conditions(conds) -> list:
	"""Fautes d'une liste de conditions (vide = lisible) : contrôle commun aux lieux et aux dialogues."""
	from utils import acces  # paresseux : acces importe characters et recrutement
	if not isinstance(conds, list) or not conds:
		return ["`conditions` = liste non vide"]
	return [f"condition `{chemin}` : {faute}" for chemin, faute in acces.fautes_clauses(_clauses(conds))]


def conditions_ok(character: dict, conds, get_doc_fn=None) -> bool:
	"""Toutes remplies ? Absentes ⇒ vrai ; illisibles ⇒ FAUX (fail-closed, le générateur les refuse). Sans
	`get_doc_fn`, une condition qui relit un lieu ou un événement ne tient pas."""
	if conds is None:
		return True
	if fautes_conditions(conds):
		return False
	from utils import acces
	return acces.clauses_remplies(character, _clauses(conds), get_doc_fn or (lambda _i: None))


def _stockees(character: dict, pid: str) -> dict:
	brut = _bloc(character, pid).get("opinions") or {}
	out = {}
	for o in OPINIONS:
		v = brut.get(o, 0)
		out[o] = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0
	return out


def base_opinions(character: dict, perso_doc: dict | None, get_doc_fn=None) -> dict:
	"""Part DÉRIVÉE des opinions : départ de la personnalité + souvenirs remplis. {opinion: valeur}."""
	b = bloc_perso(perso_doc)
	out = {o: 0.0 for o in OPINIONS}
	sources = [b.get("opinions_depart")]
	for s in b.get("souvenirs") or []:
		if isinstance(s, dict) and conditions_ok(character, s.get("conditions"), get_doc_fn):
			sources.append(s.get("impacts"))
	for impacts in sources:
		if impacts_valides(impacts):
			for o, code in impacts.items():
				out[o] += montant(code)
	return out


def opinions(character: dict, pid: str, perso_doc: dict | None = None, get_doc_fn=None) -> dict:
	"""Les six opinions de la personnalité `pid` sur ce personnage (0 pour toute valeur absente ou illisible).
	Avec son doc : la part dérivée (départ, souvenirs) s'y ajoute, et le tout reste dans la borne."""
	out = _stockees(character, pid)
	if perso_doc:
		base = base_opinions(character, perso_doc, get_doc_fn)
		out = {o: _borner(out[o] + base[o]) for o in OPINIONS}
	return out


def rapport(op: dict) -> float:
	"""Ce qui rapproche : tout sauf la crainte (une menace n'est pas une alliance)."""
	return sum(op.get(o, 0) for o in OPINIONS if o != "crainte")


def etape(op: dict) -> str:
	"""Étape déduite des opinions. Rival dès que la confiance ou l'intérêt, ou le rapport entier, tombe au
	seuil de rivalité : une trahison suffit, quoi qu'aient rapporté les services d'avant."""
	seuil_rival = float(character_stats.INFLUENCE_SEUIL_RIVAL)
	r = rapport(op)
	if r <= seuil_rival or op.get("confiance", 0) <= seuil_rival or op.get("interet", 0) <= seuil_rival:
		return RIVAL
	if r >= float(character_stats.INFLUENCE_SEUIL_ALLIE):
		return "allie"
	if r >= float(character_stats.INFLUENCE_SEUIL_INTERLOCUTEUR):
		return "interlocuteur"
	if r >= float(character_stats.INFLUENCE_SEUIL_CONNU):
		return "connu"
	return "inconnu"


def etape_de(character: dict, pid: str, perso_doc: dict | None = None, get_doc_fn=None) -> str:
	return etape(opinions(character, pid, perso_doc, get_doc_fn))


def etape_atteinte(et: str, minimum: str) -> bool:
	"""`et` ouvre-t-elle ce qui exige `minimum` ? Un rival n'atteint rien ; une étape illisible non plus."""
	if et == RIVAL or et not in ETAPES or minimum not in ETAPES:
		return False
	return ETAPES.index(et) >= ETAPES.index(minimum)


def indices(op: dict) -> list:
	"""Un ou deux indices, les opinions les plus marquées d'abord (ordre de OPINIONS aux ex æquo)."""
	seuil = float(character_stats.INFLUENCE_INDICE_SEUIL)
	candidats = []
	for o in OPINIONS:
		v = op.get(o, 0)
		if abs(v) < seuil:
			continue
		texte = _INDICES.get((o, 1 if v > 0 else -1))
		if texte:
			candidats.append((-abs(v), OPINIONS.index(o), texte))
	candidats.sort()
	return [t for _, _, t in candidats[:2]]


# ── Mouvement des opinions ───────────────────────────────────────────────────────

def montant(code) -> float | None:
	"""`+` / `++` / `+++` (et leurs négatifs) → valeur ; None si illisible. Les trois paliers sont des
	variables de monde (INFLUENCE_MONTANT_1/2/3)."""
	if not isinstance(code, str) or not code or len(code) > 3 or set(code) not in ({"+"}, {"-"}):
		return None
	paliers = (character_stats.INFLUENCE_MONTANT_1, character_stats.INFLUENCE_MONTANT_2,
			   character_stats.INFLUENCE_MONTANT_3)
	v = float(paliers[len(code) - 1])
	return v if code[0] == "+" else -v


def impacts_valides(impacts) -> bool:
	return (isinstance(impacts, dict) and bool(impacts)
			and all(o in OPINIONS and montant(c) is not None for o, c in impacts.items()))


def _borner(v: float) -> float:
	b = float(character_stats.INFLUENCE_BORNE)
	return round(max(-b, min(b, v)), 2)


def appliquer(character: dict, pid: str, impacts: dict, repetitions: int = 0) -> dict:
	"""Fait bouger les opinions de `pid` (mute). `repetitions` = réussites PRÉCÉDENTES de la même offre :
	les hausses en sont réduites (et l'Intérêt n'en a aucune), les baisses jamais. → {opinion: delta}."""
	if not impacts_valides(impacts):
		return {}
	facteur = max(float(character_stats.INFLUENCE_DECROISSANCE) ** max(0, int(repetitions)),
				  float(character_stats.INFLUENCE_RENDEMENT_MIN))
	bloc = _bloc(character, pid, creer=True)
	op = bloc.get("opinions")
	if not isinstance(op, dict):
		op = {}
		bloc["opinions"] = op
	deltas = {}
	for o, code in impacts.items():
		v = montant(code)
		if v > 0:
			if o == "interet" and repetitions > 0:
				continue
			v *= facteur
		avant = _stockees(character, pid)[o]
		apres = _borner(avant + v)
		if apres != avant:
			op[o] = apres
			deltas[o] = round(apres - avant, 2)
	return deltas


def repetitions(character: dict, pid: str, sorte: str) -> int:
	n = (_bloc(character, pid).get("sortes") or {}).get(sorte, 0)
	return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0


def appliquer_reussite(character: dict, q: dict, get_doc_fn=None) -> dict | None:
	"""Réussite d'une quête d'influence (appelé par `quetes.appliquer_recompenses`) : impacts sur le
	donneur (réduits par la répétition), puis sur le perdant éventuel. None si la quête n'en est pas une.
	`get_doc_fn` (facultatif) relit les personnalités : les étapes rendues comptent alors leur part dérivée
	(départ, souvenirs). → {personnalite, etape_avant, etape, perdant?: {personnalite, etape}}."""
	bloc = (q or {}).get("influence")
	if not isinstance(bloc, dict) or not id_personnalite(bloc.get("personnalite")):
		return None

	def _doc(i):
		return get_doc_fn(i) if get_doc_fn else None

	pid, sorte = bloc["personnalite"], str(bloc.get("sorte") or "")
	issue = bloc.get("issue") if bloc.get("rendus") else None
	if issue:
		_bloc(character, pid, creer=True).setdefault("issues", {})[sorte] = issue
	if issue and issue != "remettre":
		# Étapes rendues : celles de la personnalité chez qui l'on se trouve.
		ici = bloc["rendus"][{"autre": "autre", "vendre": "pegre"}[issue]] if issue in ("autre", "vendre") else pid
		avant = etape_de(character, ici, _doc(ici), get_doc_fn)
		_appliquer_issue(character, bloc)
		return {"personnalite": ici, "issue": issue, "etape_avant": avant, "etape": etape_de(character, ici, _doc(ici), get_doc_fn)}
	perso = _doc(pid)
	avant = etape_de(character, pid, perso, get_doc_fn)
	du = _stockees(character, pid)["dette"]
	appliquer(character, pid, bloc.get("impacts") or {}, repetitions(character, pid, sorte))
	if du < 0:
		_rembourser(character, pid)
	if sorte:
		sortes = _bloc(character, pid, creer=True).setdefault("sortes", {})
		sortes[sorte] = repetitions(character, pid, sorte) + 1
	out = {"personnalite": pid, "nom": bloc.get("nom"), "etape_avant": avant,
		   "etape": etape_de(character, pid, perso, get_doc_fn)}
	perdant = bloc.get("perdant")
	if isinstance(perdant, dict) and id_personnalite(perdant.get("personnalite")) \
			and perdant["personnalite"] != pid:
		appliquer(character, perdant["personnalite"], perdant.get("impacts") or {})
		out["perdant"] = {"personnalite": perdant["personnalite"],
						  "etape": etape_de(character, perdant["personnalite"], _doc(perdant["personnalite"]), get_doc_fn)}
	return out


# ── Choix au rendu ───────────────────────────────────────────────────────────────

def fautes_rendus(tpl: dict) -> list:
	"""Fautes du bloc `rendus` d'une offre (vide = lisible, ou bloc absent)."""
	if "rendus" not in tpl:
		return []
	r = tpl["rendus"]
	if not isinstance(r, dict) or set(r) - set(CLES_RENDUS):
		return [f"`rendus` = clés {CLES_RENDUS}"]
	fautes = []
	if not isinstance(r.get("preuve"), str) or not r["preuve"]:
		fautes.append("`rendus.preuve` = nom de la preuve")
	if not _entier_pos(r.get("prix")):
		fautes.append("`rendus.prix` = cuivre ≥ 1")
	roles = [r[k] for k in ("concerne", "autre", "pegre") if k in r]
	if "concerne" not in r or not all(id_personnalite(v) for v in roles):
		fautes.append("`rendus.concerne` (et `autre`, `pegre`) = pnj:…")
	elif r.get("pegre") in (r["concerne"], r.get("autre")):
		fautes.append("`rendus.pegre` ne peut être ni le concerné ni l'autre destinataire")
	if not ("autre" in r or "pegre" in r):
		fautes.append("`rendus` : au moins un autre destinataire (`autre` ou `pegre`)")
	if (tpl.get("objectif") or {}).get("type") not in MECANIQUES_A_PREUVE:
		fautes.append(f"`rendus` réservé aux objectifs {MECANIQUES_A_PREUVE}")
	if tpl.get("etape_min", "inconnu") == "inconnu":
		fautes.append("`rendus` réservé aux offres sensibles (`etape_min` connu ou plus)")
	return fautes


def rendus_de(q: dict) -> dict:
	"""Bloc `rendus` FIGÉ d'une quête ; vide sans choix (quête prise avant lui : rendue au seul donneur)."""
	r = ((q or {}).get("influence") or {}).get("rendus")
	return r if isinstance(r, dict) else {}


def issues_ici(q: dict, pid: str) -> list:
	"""Ce que le joueur peut faire de la preuve dans l'antichambre de `pid`."""
	r = rendus_de(q)
	if not r:
		return []
	if pid == q["influence"].get("personnalite"):
		return ["remettre", "garder", "detruire"]
	return [issue for issue, role in (("autre", "autre"), ("vendre", "pegre")) if r.get(role) == pid]


def libelle_issue(issue: str, prix: int = 0) -> str:
	return {"remettre": "Remettre la preuve", "garder": "Garder la preuve pour vous",
			"detruire": "Détruire la preuve", "autre": "Remettre la preuve ici",
			"vendre": f"Vendre la preuve ({prix} cuivre)"}[issue]


def quete_a_solder(q: dict, issue: str) -> dict:
	"""La quête telle qu'on la solde pour cette issue (COPIE) : l'XP est acquise, le cuivre du commanditaire
	ne se touche qu'en lui remettant la preuve, celui de la pègre qu'en la lui vendant."""
	rec = dict(q.get("recompenses") or {})
	if issue != "remettre":
		rec["cuivre"] = int(rendus_de(q)["prix"]) if issue == "vendre" else 0
	return dict(q, recompenses=rec, influence=dict(q["influence"], issue=issue))


def preuve_deja_soldee(character: dict, pid: str, cle: str) -> bool:
	return cle in (_bloc(character, pid).get("issues") or {})


def preuves_contre(character: dict, pid: str) -> list:
	"""Preuves gardées contre cette personnalité : [{cle, preuve, prix, personnalite}]."""
	brut = _bloc(character, pid).get("preuves")
	return [p for p in brut if isinstance(p, dict)] if isinstance(brut, list) else []


def _appliquer_issue(character: dict, bloc: dict) -> None:
	"""Une issue autre que `remettre` : opinions de chacun, preuve gardée contre le concerné. Mute."""
	r, issue = bloc["rendus"], bloc["issue"]
	roles = dict(r, personnalite=bloc["personnalite"])
	for role, impacts in IMPACTS_ISSUE[issue]:
		appliquer(character, roles[role], impacts)
	if issue == "garder":
		_bloc(character, r["concerne"], creer=True).setdefault("preuves", []).append(
			{"cle": bloc["sorte"], "preuve": r["preuve"], "prix": r["prix"], "personnalite": bloc["personnalite"]})


def monnayer_silence(character: dict, pid: str, cle: str) -> dict | None:
	"""Chantage, une seule fois par preuve : la preuve part, la personnalité craint et se méfie. Mute les
	opinions ; le cuivre (`prix`) est crédité par l'appelant. → la preuve, ou None."""
	preuves = preuves_contre(character, pid)
	preuve = next((p for p in preuves if p.get("cle") == cle), None)
	if not preuve:
		return None
	_bloc(character, pid)["preuves"] = [p for p in preuves if p is not preuve]
	appliquer(character, pid, IMPACTS_SILENCE)
	return preuve


def renoncer(character: dict, pid: str) -> dict:
	"""Offre abandonnée ou laissée filer : la parole n'est pas tenue (Confiance −, comme le renoncement à
	une quête de Guilde). Mute. → deltas."""
	return appliquer(character, pid, {"confiance": "-"})


# ── Faveurs ──────────────────────────────────────────────────────────────────────

def _rembourser(character: dict, pid: str) -> None:
	"""Une affaire menée pour une personnalité à qui l'on doit un service : la dette du joueur s'allège,
	sans jamais devenir un crédit (ni décroissance par répétition). Mute."""
	dette = _stockees(character, pid)["dette"]
	if dette < 0:
		_bloc(character, pid)["opinions"]["dette"] = min(0.0, _borner(dette + montant(REMBOURSEMENT)))


def fautes_faveur(f) -> list:
	"""Fautes d'une faveur écrite (vide = lisible)."""
	if not isinstance(f, dict):
		return ["faveur illisible"]
	cle = f.get("cle")
	fautes = []
	if not isinstance(cle, str) or not cle.replace("_", "").isalnum():
		fautes.append(f"faveur : `cle` illisible : {cle!r}")
	if not f.get("titre"):
		fautes.append(f"faveur {cle} : `titre` manquant")
	if f.get("type") not in FAVEURS:
		fautes.append(f"faveur {cle} : `type` hors {FAVEURS}")
	if (f.get("type") == "laissez_passer") != str(f.get("lieu", "")).startswith("lieu:"):
		fautes.append(f"faveur {cle} : `lieu` lieu:… pour un laissez_passer, et lui seul")
	return fautes


def faveurs_de(perso_doc: dict) -> list:
	return [f for f in bloc_perso(perso_doc).get("faveurs") or [] if not fautes_faveur(f)]


def quetes_a_renseigner(character: dict) -> list:
	"""Quêtes en cours dont la cible se cherche encore (une chasse porte déjà sa carte)."""
	from utils import quetes  # paresseux : quetes importe déjà ce module
	return [q for q in (character or {}).get("quetes_actives") or []
			if (q.get("objectif") or {}).get("type") in ("kill", "collect") and (q["objectif"].get("cible"))
			and not quetes.objectif_atteint(character, q)]


def remise_active(character: dict, cite: str, now: int) -> int:
	"""Secondes de remise restantes chez les marchands de cette cité (0 = aucune)."""
	r = ((character or {}).get("influence_remises") or {}).get(cite)
	fin = r.get("jusqu_a") if isinstance(r, dict) else 0
	return max(0, int(fin) - int(now)) if isinstance(fin, (int, float)) and not isinstance(fin, bool) else 0


def relation_de_faveur(character: dict, portees, now: int) -> int:
	"""Relation dont valent les prix d'une boutique (ses portées : lieu → cité → pays) sous une remise ; 0 sinon."""
	return (int(character_stats.INFLUENCE_FAVEUR_REMISE_RELATION)
			if any(remise_active(character, p, now) for p in portees) else 0)


def duree_txt(secondes: int) -> str:
	"""Durée RÉELLE dite dans l'interface."""
	return f"{-(-secondes // 3600)} h" if secondes > 3600 else f"{max(1, -(-secondes // 60))} min"


def refus_faveur(character: dict, perso_doc: dict, f: dict, now: int, get_doc_fn) -> str | None:
	"""Pourquoi cette faveur ne s'obtient pas maintenant, dit au joueur ; None si elle s'accorde."""
	op = opinions(character, perso_doc.get("_id"), perso_doc, get_doc_fn)
	if etape(op) == RIVAL:
		return "On ne vous accorde plus rien ici."
	if op["dette"] < 0:
		return "Vous lui devez déjà un service : menez d'abord ses affaires."
	if not etape_atteinte(etape(op), ETAPE_FAVEUR):
		return f"Étape exigée : {LIBELLES_ETAPE[ETAPE_FAVEUR]}."
	if f["type"] == "remise":
		reste = remise_active(character, bloc_perso(perso_doc).get("cite"), now)
		return f"Remise déjà en cours dans la cité, encore {duree_txt(reste)}." if reste else None
	if f["type"] == "renseignement":
		return None if quetes_a_renseigner(character) else "Aucune quête en cours dont la cible se cherche."
	from utils import acces
	lieu = get_doc_fn(f["lieu"])
	if not lieu:
		return "Cette porte n'existe plus."
	return "Cette porte vous est déjà ouverte." if acces.acces_autorise(character, lieu, get_doc_fn)[0] else None


def vue_faveurs(character: dict, perso_doc: dict, now: int, get_doc_fn) -> list:
	"""Faveurs montrées au joueur, dès l'étape `connu` ou tant qu'il doit un service (rien chez une inconnue
	ou une rivale). `refus` = pourquoi le bouton manque ; `quetes` = ce qu'on peut faire chercher."""
	op = opinions(character, perso_doc.get("_id"), perso_doc, get_doc_fn)
	if etape(op) == RIVAL or not (etape_atteinte(etape(op), "connu") or op["dette"] < 0):
		return []
	out = []
	for f in faveurs_de(perso_doc):
		v = {k: f.get(k) for k in ("cle", "titre", "type", "description")}
		v["refus"] = refus_faveur(character, perso_doc, f, now, get_doc_fn)
		if f["type"] == "remise":
			v["duree"] = duree_txt(int(character_stats.INFLUENCE_FAVEUR_REMISE_H * 3600))
		if f["type"] == "renseignement" and not v["refus"]:
			v["quetes"] = [{"id": q.get("id"), "titre": q.get("titre")} for q in quetes_a_renseigner(character)]
		out.append(v)
	return out


def accorder_faveur(character: dict, perso_doc: dict, f: dict, now: int, get_doc_fn) -> None:
	"""Pose l'effet d'une faveur (le renseignement est cherché par l'appelant) et la fait payer. Mute."""
	if f["type"] == "remise":
		character.setdefault("influence_remises", {})[bloc_perso(perso_doc)["cite"]] = {
			"jusqu_a": int(now + character_stats.INFLUENCE_FAVEUR_REMISE_H * 3600), "par": perso_doc["_id"]}
	elif f["type"] == "laissez_passer":
		from utils import acces
		acces.poser_laissez_passer(character, get_doc_fn(f["lieu"]), perso_doc["_id"])
	appliquer(character, perso_doc["_id"], {"dette": COUT_FAVEUR})


# ── Offres de l'antichambre ──────────────────────────────────────────────────────

def _entier_pos(v) -> bool:
	return isinstance(v, int) and not isinstance(v, bool) and v >= 1


def fautes_offre(tpl) -> list:
	"""Fautes d'une offre écrite (le générateur refuse le doc qui en a). Liste vide = offre jouable."""
	if not isinstance(tpl, dict):
		return ["offre illisible"]
	fautes = []
	cle = tpl.get("cle")
	if not isinstance(cle, str) or not cle or not cle.replace("_", "").isalnum():
		fautes.append(f"`cle` illisible : {cle!r}")
	if not tpl.get("titre"):
		fautes.append(f"{cle} : `titre` manquant")
	if tpl.get("etape_min", "inconnu") not in ETAPES:
		fautes.append(f"{cle} : `etape_min` hors {ETAPES}")
	if not impacts_valides(tpl.get("impacts")):
		fautes.append(f"{cle} : `impacts` illisibles")
	perdant = tpl.get("perdant")
	if perdant is not None and not (isinstance(perdant, dict) and id_personnalite(perdant.get("personnalite"))
									and impacts_valides(perdant.get("impacts"))):
		fautes.append(f"{cle} : `perdant` illisible")
	obj = tpl.get("objectif")
	type_ = (obj or {}).get("type") if isinstance(obj, dict) else None
	if type_ not in MECANIQUES:
		fautes.append(f"{cle} : `objectif.type` hors {MECANIQUES}")
	elif type_ == "kill" and not (str(obj.get("cible", "")).startswith("espece:") and _entier_pos(obj.get("quantite"))):
		fautes.append(f"{cle} : kill = `cible` espece:… et `quantite` ≥ 1")
	elif type_ == "collect" and not (str(obj.get("cible", "")).startswith("item:") and _entier_pos(obj.get("quantite"))):
		fautes.append(f"{cle} : collect = `cible` item:… et `quantite` ≥ 1")
	elif type_ == "visite" and not str(obj.get("cible", "")).startswith("lieu:"):
		fautes.append(f"{cle} : visite = `cible` lieu:…")
	elif type_ == "transport":
		cargaison = obj.get("cargaison")
		if not str(obj.get("destination", "")).startswith("lieu:"):
			fautes.append(f"{cle} : transport = `destination` lieu:…")
		if not (isinstance(cargaison, list) and cargaison and all(
				isinstance(c, dict) and str(c.get("item", "")).startswith("item:") for c in cargaison)):
			fautes.append(f"{cle} : transport = `cargaison` [{{item, quantite?, poids?}}]")
	elif type_ == "chasse":
		if not all(str(obj.get(champ, "")).startswith(prefixe) for champ, prefixe in
				   (("cible", "espece:"), ("lieu", "lieu:"), ("profil", "profil:"))):
			fautes.append(f"{cle} : chasse = `cible` espece:…, `lieu` lieu:… et `profil` profil:…")
	elif type_ == "enigme" and not str(obj.get("cible", "")).startswith("enigme:"):
		fautes.append(f"{cle} : enigme = `cible` enigme:…")
	elif type_ == "escorte":
		proteges, rdv = obj.get("proteges"), obj.get("rencontre")
		if not str(obj.get("destination", "")).startswith("lieu:"):
			fautes.append(f"{cle} : escorte = `destination` lieu:…")
		if not (isinstance(proteges, list) and proteges and all(
				isinstance(p, dict) and p.get("prenom") and p.get("race") for p in proteges)):
			fautes.append(f"{cle} : escorte = `proteges` [{{prenom, race, …}}]")
		if rdv is not None and not (isinstance(rdv, dict) and str(rdv.get("lieu", "")).startswith("lieu:")):
			fautes.append(f"{cle} : escorte = `rencontre` {{lieu: lieu:…, zones?, position?}}")
	if "localisation" in tpl:
		loc = tpl["localisation"]
		if type_ not in ("kill", "collect"):
			fautes.append(f"{cle} : `localisation` réservée aux kill / collect")
		elif not isinstance(loc, dict) or "rencontre" in loc or localisation_de(tpl) is None:
			fautes.append(f"{cle} : `localisation` = {{lieu: lieu:…, position: {{x, y}}}} (sans rencontre)")
	if "conditions" in tpl:
		fautes += [f"{cle} : {f}" for f in fautes_conditions(tpl["conditions"])]
	fautes += [f"{cle} : {f}" for f in fautes_rendus(tpl)]
	rec = tpl.get("recompenses")
	if rec is not None and not (isinstance(rec, dict) and all(
			isinstance(rec.get(k, 0), int) and not isinstance(rec.get(k, 0), bool) and rec.get(k, 0) >= 0
			for k in ("xp", "cuivre"))):
		fautes.append(f"{cle} : `recompenses` = {{xp, cuivre}} entiers ≥ 0")
	return fautes


def fautes_personnalite(doc: dict) -> list:
	"""Fautes d'une personnalité (doc PNJ + bloc `influence`) : identité, ancrage et chaque offre ; deux offres
	de même `cle` aussi."""
	fautes = []
	if not str((doc or {}).get("_id", "")).startswith(PREFIXE) or doc.get("type") != "pnj" or not doc.get("nom"):
		return ["`_id` pnj:…, `type: pnj` et `nom` exigés"]
	b = doc.get("influence")
	if not isinstance(b, dict):
		return ["bloc `influence` absent"]
	for champ, prefixe in (("antichambre", "lieu:"), ("intermediaire", "pnj:"), ("cite", "lieu:")):
		if not str(b.get(champ, "")).startswith(prefixe):
			fautes.append(f"`influence.{champ}` doit commencer par {prefixe}")
	if b.get("intermediaire") == doc.get("_id"):
		fautes.append("l'intermédiaire ne peut être la personnalité elle-même")
	if "opinions_depart" in b and not impacts_valides(b["opinions_depart"]):
		fautes.append("`opinions_depart` illisibles")
	souvenirs = b.get("souvenirs")
	if souvenirs is not None:
		if not isinstance(souvenirs, list):
			fautes.append("`souvenirs` = liste")
		else:
			for s in souvenirs:
				if not (isinstance(s, dict) and impacts_valides(s.get("impacts"))):
					fautes.append(f"souvenir illisible : {s!r}")
				else:
					fautes += [f"souvenir : {f}" for f in fautes_conditions(s.get("conditions"))]
	faveurs = b.get("faveurs") or []
	fautes += [x for f in faveurs for x in fautes_faveur(f)]
	noms = [f.get("cle") for f in faveurs if isinstance(f, dict)]
	fautes += [f"faveur en double : {c}" for c in sorted({c for c in noms if noms.count(c) > 1}, key=str)]
	offres = b.get("offres") or []
	cles = [t.get("cle") for t in offres if isinstance(t, dict)]
	fautes += [f"`cle` en double : {c}" for c in sorted({c for c in cles if cles.count(c) > 1})]
	for tpl in offres:
		fautes += fautes_offre(tpl)
	for tpl in offres:
		if isinstance(tpl, dict) and ((tpl.get("perdant") or {}).get("personnalite") == doc.get("_id")):
			fautes.append(f"{tpl.get('cle')} : le perdant ne peut être la personnalité elle-même")
		r = tpl.get("rendus") if isinstance(tpl, dict) else None
		if isinstance(r, dict) and doc.get("_id") in (r.get("concerne"), r.get("autre"), r.get("pegre")):
			fautes.append(f"{tpl.get('cle')} : le commanditaire ne peut être un autre rôle de `rendus`")
	return fautes


def quete_en_cours(character: dict, pid: str, cle: str) -> bool:
	"""Une quête de cette offre court-elle déjà ? (une seule à la fois par offre)."""
	for q in (character or {}).get("quetes_actives") or []:
		b = q.get("influence") or {}
		if b.get("personnalite") == pid and b.get("sorte") == cle:
			return True
	return False


def _objectif_ouvert(tpl: dict, character: dict, pid: str) -> bool:
	"""L'état du personnage laisse-t-il prendre cet objectif ? Énigme déjà résolue (pour toujours), bête
	déjà abattue ou personne déjà conduite ⇒ non ; une personne à la fois sous sa garde."""
	obj = tpl["objectif"]
	if tpl.get("rendus") and preuve_deja_soldee(character, pid, tpl["cle"]):
		return False
	if obj["type"] in UNIQUES and repetitions(character, pid, tpl["cle"]):
		return False
	if obj["type"] == "enigme":
		from utils.enigmes import est_resolue  # paresseux : ce module reste pur à l'import
		return not est_resolue(character, obj["cible"])
	if obj["type"] in PERSONNES:
		return not any((q.get("objectif") or {}).get("type") == "escorte"
					   for q in (character or {}).get("quetes_actives") or [])
	return True


def offres_eligibles(perso_doc: dict, character: dict, get_doc_fn=None) -> list:
	"""Offres écrites jouables, ouvertes par l'étape et leurs `conditions`, sans quête de la même offre en
	cours, et dont l'objectif reste ouvert (`_objectif_ouvert`). Rival ⇒ aucune."""
	pid = perso_doc.get("_id")
	et = etape_de(character, pid, perso_doc, get_doc_fn)
	return [tpl for tpl in bloc_perso(perso_doc).get("offres") or []
			if not fautes_offre(tpl) and etape_atteinte(et, tpl.get("etape_min", "inconnu"))
			and conditions_ok(character, tpl.get("conditions"), get_doc_fn)
			and not quete_en_cours(character, pid, tpl["cle"])
			and _objectif_ouvert(tpl, character, pid)]


def passage_courant(character: dict, lieu_id: str) -> int:
	"""Nombre d'entrées dans le lieu (`pnj.poser_pnj_present`) : c'est lui qui date un tirage."""
	n = ((character or {}).get("passages") or {}).get(lieu_id, 0)
	return n if isinstance(n, int) and not isinstance(n, bool) else 0


def offres_tirees(character: dict, perso_doc: dict, rand_fn=random.random, possible_fn=None,
				  get_doc_fn=None) -> tuple:
	"""Les clés d'offres tirées pour CE passage dans l'antichambre ; tire si le passage a changé.
	`possible_fn(tpl)` (facultatif) écarte du TIRAGE ce que le monde ne permet pas (secours sans personne à
	secourir). Mute `character["influence_offres"]`. → (cles, a_sauver)."""
	pid, lieu = perso_doc.get("_id"), bloc_perso(perso_doc).get("antichambre")
	passage = passage_courant(character, lieu)
	tous = character.get("influence_offres")
	if not isinstance(tous, dict):
		tous = {}
	tirage = tous.get(pid)
	if isinstance(tirage, dict) and tirage.get("lieu") == lieu and tirage.get("passage") == passage \
			and isinstance(tirage.get("cles"), list):
		return list(tirage["cles"]), False
	eligibles = [tpl["cle"] for tpl in offres_eligibles(perso_doc, character, get_doc_fn)
				 if possible_fn is None or possible_fn(tpl)]
	nb = max(0, int(character_stats.INFLUENCE_OFFRES_MAX))
	cles = []
	while eligibles and len(cles) < nb:
		cles.append(eligibles.pop(min(len(eligibles) - 1, int(rand_fn() * len(eligibles)))))
	tous[pid] = {"lieu": lieu, "passage": passage, "cles": cles}
	character["influence_offres"] = tous
	return cles, True


def offres_proposees(character: dict, perso_doc: dict, cles: list, get_doc_fn=None) -> list:
	"""Les offres tirées encore valables (étape, aucune quête de la même offre), dans l'ordre du tirage."""
	par_cle = {tpl["cle"]: tpl for tpl in offres_eligibles(perso_doc, character, get_doc_fn)}
	return [par_cle[c] for c in cles if c in par_cle]


def retirer_tiree(character: dict, pid: str, cle: str) -> None:
	tirage = (character.get("influence_offres") or {}).get(pid)
	if isinstance(tirage, dict) and isinstance(tirage.get("cles"), list):
		tirage["cles"] = [c for c in tirage["cles"] if c != cle]


def bloc_influence(perso_doc: dict, tpl: dict) -> dict:
	"""Bloc FIGÉ à l'acceptation sur la quête : ce que sa réussite fera bouger, chez qui."""
	bloc = {"personnalite": perso_doc.get("_id"), "nom": perso_doc.get("nom"), "sorte": tpl["cle"],
			"lieu": bloc_perso(perso_doc).get("antichambre"), "cite": bloc_perso(perso_doc).get("cite"),
			"impacts": dict(tpl["impacts"])}
	if tpl.get("perdant"):
		bloc["perdant"] = {"personnalite": tpl["perdant"]["personnalite"],
						   "impacts": dict(tpl["perdant"]["impacts"])}
	if tpl.get("rendus"):
		bloc["rendus"] = dict(tpl["rendus"])
	return bloc


def quete_id(perso_doc: dict, tpl: dict, uid: str | None = None) -> str:
	slug = str(perso_doc.get("_id", "")).split(":", 1)[-1]
	return f"quete:influence_{slug}_{tpl['cle']}_{uid or uuid.uuid4().hex[:10]}"


def construire_quete(perso_doc: dict, tpl: dict, uid: str | None = None) -> dict:
	"""Doc d'offre `kill` / `collect` / `visite` / `enigme` au format du moteur (`quetes.snapshot_quete` le fige),
	donneur = la personnalité. Rang affiché : celui écrit, sinon F (non renseigné)."""
	obj = dict(tpl["objectif"])
	if obj["type"] in ("visite", "enigme"):
		obj["quantite"] = 1
	rec = tpl.get("recompenses") or {}
	return {
		"_id": quete_id(perso_doc, tpl, uid),
		"type": "quete",
		"source": "influence",
		"giver": perso_doc.get("_id"),
		"titre": tpl["titre"],
		"description": tpl.get("description", ""),
		"rang": tpl.get("rang", "F"),
		"objectif": {k: obj[k] for k in ("type", "cible", "quantite") if k in obj},
		"recompenses": {"xp": int(rec.get("xp", 0)), "cuivre": int(rec.get("cuivre", 0)), "items": []},
	}


def construire_chasse(perso_doc: dict, tpl: dict, get_doc_fn, connexions: list | None = None,
					  uid: str | None = None) -> dict | None:
	"""Doc d'offre `chasse` : la case de la bête se tire ICI, à l'acceptation, comme pour une
	chasse du tableau (`quetes._generer_chasse`). `connexions` = celles de la cité : sur une carte de pays,
	la bête se tient à portée de ses portes. None si la bête ne hante plus ce lieu."""
	from utils import chasse, quetes, rang_quete, zones  # paresseux : quetes importe ce module
	obj = tpl["objectif"]
	lieu, espece = get_doc_fn(obj["lieu"]), get_doc_fn(obj["cible"])
	if not lieu or not espece:
		return None
	lieu = zones.peupler_lieu(lieu, get_doc_fn)
	if lieu.get("categorie") == "pays":
		cite = bloc_perso(perso_doc).get("cite")
		portes = [n["pos"] for c in connexions or [] if any(n.get("lieu") == cite for n in c.get("nodes") or [])
				  for n in c["nodes"] if n.get("lieu") == lieu["_id"] and n.get("pos")]
		lieu = quetes.pays_a_portee(lieu, portes, int(character_stats.QUETE_PAYS_RAYON))
	position = chasse.position_de_chasse(lieu, espece)
	if position is None:
		return None
	q = construire_quete(perso_doc, tpl, uid)
	q["objectif"] = {"type": "chasse", "cible": obj["cible"], "lieu": obj["lieu"], "profil": obj["profil"],
					 "quantite": 1, "position": position}
	if not tpl.get("rang"):
		q["rang"] = rang_quete.rang_menace(q["objectif"], get_doc_fn) or "F"
	return q


def spec_escorte(perso_doc: dict, tpl: dict, uid: str | None = None) -> dict:
	"""Spec au format `services.escorte.offre` pour `escorte.generer_escorte_authoree`. Sans `rencontre`,
	la personne attend à l'antichambre et part aussitôt avec le joueur."""
	obj = tpl["objectif"]
	rec = tpl.get("recompenses") or {}
	spec = {
		"id": quete_id(perso_doc, tpl, uid),
		"titre": tpl["titre"],
		"description": tpl.get("description", ""),
		"destination": obj["destination"],
		"proteges": [dict(p) for p in obj["proteges"]],
		"recompenses": {k: int(rec.get(k, 0)) for k in ("xp", "cuivre")},
	}
	if obj.get("rencontre"):
		spec["rencontre"] = dict(obj["rencontre"])
	return spec


def localisation_de(tpl: dict) -> dict | None:
	"""`localisation` ÉCRITE d'une offre kill / collect, normalisée (`apport.localisation_spec`), sans
	rencontre — carte seule (Auteur, 12/12/2026). Absente ou illisible ⇒ None ; à défaut, la carte est
	DÉRIVÉE à l'affichage (`carte_quete.localisation_derivee`)."""
	if not isinstance(tpl, dict) or not isinstance(tpl.get("localisation"), dict):
		return None
	from utils.apport import localisation_spec  # paresseux : ce module reste pur à l'import
	loc = localisation_spec(tpl["localisation"])
	return {"lieu": loc["lieu"], "position": dict(loc["position"])} if loc else None


def spec_transport(perso_doc: dict, tpl: dict, uid: str | None = None) -> dict:
	"""Spec au format `services.transport.offre` pour `transport.generer_transport_authore`."""
	obj = tpl["objectif"]
	spec = {
		"id": quete_id(perso_doc, tpl, uid),
		"titre": tpl["titre"],
		"description": tpl.get("description", ""),
		"rang": tpl.get("rang", "F"),
		"destination": obj["destination"],
		"cargaison": [dict(c) for c in obj["cargaison"]],
	}
	if _entier_pos(obj.get("duree")):
		spec["duree"] = obj["duree"]
	if tpl.get("recompenses"):
		spec["recompenses"] = {k: int(tpl["recompenses"].get(k, 0)) for k in ("xp", "cuivre")}
	return spec


def quetes_de(character: dict, pid: str) -> list:
	"""Quêtes actives confiées par cette personnalité."""
	return [q for q in (character or {}).get("quetes_actives") or [] if q.get("giver") == pid]


def lieu_de_remise(q: dict) -> str | None:
	"""Antichambre où se rend une quête d'influence (le lieu de son intermédiaire, figé au bloc)."""
	return ((q or {}).get("influence") or {}).get("lieu")


def vue_offre(tpl: dict, nom_cible_fn=None) -> dict:
	"""Vue client d'une offre : rien des impacts ni du perdant (les opinions restent cachées)."""
	obj = tpl["objectif"]
	cible = obj.get("destination") if obj["type"] in ("transport", "escorte") else obj.get("cible")
	return {
		"cle": tpl["cle"],
		"titre": tpl["titre"],
		"description": tpl.get("description", ""),
		"type": obj["type"],
		"quantite": obj.get("quantite", 1),
		"cible_nom": nom_cible_fn(cible) if nom_cible_fn and cible else cible,
		**({"lieu_nom": nom_cible_fn(obj["lieu"]) if nom_cible_fn else obj["lieu"]} if obj["type"] == "chasse" else {}),
		**({"qui": ", ".join(p["prenom"] for p in obj["proteges"])} if obj["type"] == "escorte" else {}),
		"recompenses": {k: int((tpl.get("recompenses") or {}).get(k, 0)) for k in ("xp", "cuivre")},
		**({"preuve": tpl["rendus"]["preuve"]} if tpl.get("rendus") else {}),
		"sensible": tpl.get("etape_min", "inconnu") != "inconnu" or bool(tpl.get("conditions")),
	}
