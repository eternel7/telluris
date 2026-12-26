# utils/lint_dialogues.py
# Contrôle de cohérence des arbres de dialogue PNJ — logique PURE (aucune DB, aucun I/O),
# partagée par le script `dev/lint_dialogues.py` et le bouton « Vérifier » de la page
# d'import `/admin` (même précédent que `utils/xlsx.py`, partagé par l'export bestiaire et
# l'export du tableau admin).
#
# POURQUOI : un dialogue est de la DONNÉE, jamais typée ni exécutée à l'import. Une
# référence morte (`next` vers un nœud inexistant, `services.transport.noeuds.accepte`
# pointant à côté) ou une condition mal orthographiée ne se voit qu'en JOUANT la branche —
# et une branche conditionnée qui ne s'affiche jamais est indiscernable d'un tirage
# malheureux. Ce module rend ces fautes visibles AVANT l'import.
#
# Les listes de référence ci-dessous décrivent ce que le moteur consomme réellement
# (utils/pnj.py, routers/pnj.py) : les tenir à jour quand un service ou un flag est ajouté.

import re

from models import character_stats

from utils import acces
from utils import exigence_caract
from utils.pnj import PASSAGES_CLES
from utils import pnj as pnj_util
from utils import apport as apport_util
from utils import offres as offres_util

# ── Ce que le moteur connaît ─────────────────────────────────────────────────────

# Placeholders substituables : {prenom}/{cout} (utils/pnj._substituer) + tout ce que le
# router pose dans `contexte["placeholders"]` (routers/pnj.py).
PLACEHOLDERS_CONNUS = {
	"prenom", "cout",
	# Noms de PERSONNES (jamais d'enseigne) — cf. règle « aucun nom en dur ».
	"pnj", "destinataire", "donneur",
	# Quêtes de transport : enseignes des deux bouts + descriptif de la cargaison.
	"destination", "expediteur", "direction", "repere",
	"colis", "poids", "delai", "xp", "prime",
	# Quêtes de chasse / rang de guilde.
	"espece", "lieu", "rang", "rang_vise",
	# Épreuve d'apport : le nom de l'objet remis.
	"objet",
	# Escortes : la PERSONNE à protéger + l'enseigne où on la retrouve. ({destination},
	# {direction}, {repere}, {xp}, {prime} sont partagés avec le transport.)
	# ⚠️ `rang_requis` (le rang EXIGÉ par une offre) est distinct de `rang` (le rang COURANT,
	# posé par le seul comptoir) : deux valeurs, deux placeholders.
	"protege", "lieu_rencontre", "rang_requis",
	# Accès conditionné à un lieu (PNJ gardien) : le label du lieu gardé.
	"portail",
	# Délai de réouverture : minutes restant avant que le dialogue rouvre.
	"attente",
	# Service `direction` : le nom SAISI par le joueur et les noms approchants proposés.
	# ({lieu} et {direction} sont partagés avec les quêtes.)
	"recherche", "suggestions",
	# … et le TYPE de magasin proposé (`type_propose` : sa catégorie, lue en clair).
	"type",
	# Quête d'APPORT ({objet}, {xp}, {prime} partagés) : quantité demandée, reste à remettre.
	"quantite", "reste",
	# Service `evenements` : la réplique calculée sur les fêtes de la cité du PNJ.
	"evenements",
	# Service `arene` : le prochain combat des grands jeux.
	"jeux_combat",
	# Traversée maritime (service `traversee`) : port d'arrivée, prix pour CE groupe, têtes.
	"port_arrivee", "tarif", "passagers",
	# Portail de Notre-Dame (service `portail`) : fin de la tranche courante, seuils de la
	# suivante, nom de l'item payé. ({destination} partagé avec les quêtes.)
	"fermeture", "seuils_suivants", "cristal",
	# Enseignement d'un maître (service `enseignement`) : nom du sort, coût en points.
	"sort", "cout",
	# Vente à prix fixe (service `vente`) : prix de l'article, morceau de monstre laissé en
	# échange ({objet} partagé).
	"prix", "trophee",
	# Cycle jour / nuit (routers/pnj.py, `calendrier`) : « jour » / « nuit » et le moment DIT
	# (« dans la matinée »…) — jamais d'heure chiffrée.
	"periode", "moment",
}

# Placeholders qui ne valent QUE pour l'instant de la réplique : dans un nœud de SERVICE, une
# consigne (horaire, rendez-vous, « revenez… ») doit rester vraie quand la période change —
# avertissement (`analyser_doc`), écrire « à la tombée de la nuit » plutôt que « {moment} ».
PLACEHOLDERS_DE_L_INSTANT = {"moment"}

# Clés de `condition` : deux formes structurées, tout le reste est traité comme un FLAG
# booléen du contexte (utils/pnj.condition_ok). Un flag inconnu vaut False → le choix
# disparaît pour toujours, silencieusement : c'est la faute la plus coûteuse à diagnostiquer.
# ⚠️ Miroir EXACT de `utils.pnj.CONDITIONS_STRUCTUREES` (épinglé par un test) : une clé
# structurée oubliée ici serait signalée comme flag inconnu sur du contenu correct, et une
# clé de trop laisserait passer une vraie faute.
CONDITIONS_STRUCTUREES = {
	"relation_min", "intro_raison", "quete_reussie", "quete_active", "passages", "rang_min",
	"offre", "commission_donjon", "enigme_resolue", "caract_min", "event", "periode",
	"quete_echouee", "quete_retard", "renom_min",
	"item", "quete_reussie_cite", "combat_gagne", "gardien_a_son_poste", "lieu_visite", "ou"}

# Les conditions qui NOMMENT une quête. ⚠️ Miroir de `utils.pnj.CONDITIONS_QUETE` : elles
# partagent la forme `{id, attendu}` et le même prédicat côté moteur, donc le même contrôle.
CONDITIONS_QUETE = {"quete_reussie", "quete_active", "quete_echouee", "quete_retard"}

# Sous-clés de ces conditions. ⚠️ Les valider est le contrôle qui COMPTE, exactement comme
# pour `acces.SOUS_FILTRES_CONNUS` : une clé de premier niveau inconnue est refusée par le
# moteur (donc visible en jeu), tandis qu'une SOUS-clé fautive est ignorée en silence — un
# `attendus: false` mal orthographié rendrait la condition positive, et le choix qui devait
# rester caché s'afficherait, révélant l'intrigue sans le moindre symptôme.
QUETE_REUSSIE_CLES = {"id", "attendu"}


def fautes_passages(filtre) -> list:
	"""Ce qui rend une condition `passages` FAUSSE POUR TOUJOURS (cf. `pnj.passages_ok`),
	en clair — vide si elle est bien formée."""
	if not isinstance(filtre, dict):
		return ["doit être un objet `{\"lieu\": \"lieu:...\", \"min\": n, \"max\": n}`"]
	fautes = [f"sous-clé `{s}` inconnue" for s in sorted(set(filtre) - PASSAGES_CLES)]
	lieu = filtre.get("lieu")
	if not isinstance(lieu, str) or not lieu.startswith("lieu:"):
		fautes.append("`lieu` doit être un id de lieu (`lieu:...`)")
	bornes = {}
	for cle in ("min", "max"):
		if cle in filtre:
			v = filtre[cle]
			if isinstance(v, bool) or not isinstance(v, int):
				fautes.append(f"`{cle}` doit être un entier")
			else:
				bornes[cle] = v
	if "min" not in filtre and "max" not in filtre:
		fautes.append("sans `min` ni `max`")
	if "min" in bornes and "max" in bornes and bornes["min"] > bornes["max"]:
		fautes.append("`min` > `max`")
	return fautes


def fautes_caract_min(filtre) -> list:
	"""Ce qui rend une condition `caract_min` FAUSSE POUR TOUJOURS (cf. `pnj.caract_min_ok`,
	fail-closed), en clair — vide si elle est bien formée."""
	if not isinstance(filtre, dict) or not filtre:
		return ["doit être un objet non vide `{\"Int\": 45}`"]
	fautes = []
	for stat, seuil in filtre.items():
		if stat not in exigence_caract.STATS:
			fautes.append(f"stat `{stat}` inconnue (l'une de {', '.join(exigence_caract.STATS)})")
		if isinstance(seuil, bool) or not isinstance(seuil, int) or seuil <= 0:
			fautes.append(f"seuil de `{stat}` : un entier > 0 attendu, reçu {seuil!r}")
	return fautes


def fautes_rang_min(filtre) -> list:
	"""Ce qui rend une condition `rang_min` FAUSSE POUR TOUJOURS (cf.
	`acces.rang_min_satisfait`, fail-closed), en clair — vide si elle est bien formée."""
	if not isinstance(filtre, dict):
		return ["doit être un objet `{\"cite\": \"lieu:...\", \"rang\": \"E\"}`"]
	fautes = [f"sous-clé `{s}` inconnue" for s in sorted(set(filtre) - acces.SOUS_FILTRES_CONNUS["rang_min"])]
	cite = filtre.get("cite")
	if not isinstance(cite, str) or not cite.startswith("lieu:"):
		fautes.append("`cite` doit être un id de lieu (`lieu:...`)")
	if filtre.get("rang") not in acces.RANGS:
		fautes.append(f"`rang` doit être l'un de {', '.join(acces.RANGS)}")
	return fautes


def fautes_ou(filtre) -> list:
	"""Ce qui fausse un `ou` (même forme que dans une barrière), en clair ; contrôle ses sous-clauses."""
	if not isinstance(filtre, list) or not filtre:
		return ["doit être une liste non vide de clauses"]
	fautes = []
	for i, clause in enumerate(filtre):
		if not isinstance(clause, dict) or len(clause) != 1:
			fautes.append(f"clause {i + 1} : exactement une clé attendue")
			continue
		(cle, f), = clause.items()
		if cle == "ou":
			sous = fautes_ou(f)
		elif cle in FAUTES_CONDITION:
			sous = FAUTES_CONDITION[cle](f)
		elif cle in pnj_util.CONDITIONS_PAR_CLAUSE or pnj_util.quete_decrite(cle, f):
			sous = acces.fautes_clause(cle, f)
		elif cle in CONDITIONS_STRUCTUREES or cle in FLAGS_CONNUS:
			sous = []
		else:
			sous = ["inconnue du moteur"]
		fautes += [f"clause {i + 1}, `{cle}` : {x}" for x in sous]
	return fautes


def fautes_renom_min(filtre) -> list:
	"""Ce qui rend une condition `renom_min` FAUSSE POUR TOUJOURS (`renom.condition_ok`,
	fail-closed), en clair — vide si elle est bien formée."""
	from utils import renom
	if not isinstance(filtre, dict):
		return ["doit être un objet `{\"cite\": \"lieu:...\", \"palier\": \"connu\"}`"]
	fautes = [f"sous-clé `{s}` inconnue" for s in sorted(set(filtre) - acces.SOUS_FILTRES_CONNUS["renom_min"])]
	cite = filtre.get("cite")
	if not isinstance(cite, str) or not cite.startswith(("lieu:", "implantation:")):
		fautes.append("`cite` doit être un id de lieu (`lieu:...`)")
	if renom.palier_de_cle(filtre.get("palier")) is None:
		fautes.append(f"`palier` doit être l'un de {', '.join(renom.CLES)}")
	return fautes


FAUTES_CONDITION = {"passages": fautes_passages, "caract_min": fautes_caract_min,
					"rang_min": fautes_rang_min, "renom_min": fautes_renom_min}

FLAGS_CONNUS = {
	# Service `evenements` : une fête de la cité en cours ou dans l'horizon / en cours.
	"evenements_a_venir", "evenements_en_cours",
	# Le personnage porte un souvenir d'une fête de la cité où se tient le PNJ.
	"souvenir_porte",
	# La nuit, comptoir clos (utils/horaires.py) : le tenancier ne prend que les remises « à la porte ».
	"boutique_fermee",
	# La nuit, services `vente` / `rachat` d'un lieu clos (marché, commanderie… — utils/horaires.py).
	"vente_close",
	# Service `arene` (utils/arene.py) : combat du jour libre / déjà pris / aucun rang de guilde ;
	# grands jeux : une étape à prendre / l'édition entièrement gagnée.
	"arene_ouverte", "arene_deja", "arene_sans_rang", "jeux_ouverts", "jeux_gagnes",
	"transport_offert", "transport_a_livrer", "transport_a_rapporter",
	"transport_en_cours", "transport_accompli", "transport_mefiance",
	"rang_offert", "rang_a_rapporter", "rang_max",
	# Épreuve d'APPORT : ouverte au cran du dessous / l'un des objets est porté.
	"rang_apport_offert", "rang_apport_possible",
	# Collectionneur (`services.rachat`) : le groupe porte au moins une pièce recherchée.
	"rachat_possible",
	# Don UNIQUE (carte de guilde) : l'exemplaire est déjà dans le sac ; don `une_fois` : ce PNJ a déjà donné.
	"don_recu",
	# Carte PERDUE par un inscrit de cette cité (`pnj.don_a_remplacer`) : le choix de remplacement.
	"don_a_remplacer",
	# Escortes. ⚠️ Pas de flag « à déposer » : la dépose est AUTOMATIQUE (elle se solde en
	# franchissant la porte du lieu de destination), le dialogue n'a qu'un geste — accepter.
	"escorte_offerte", "escorte_en_cours", "escorte_accomplie",
	# Refus PARLÉ d'une offre réservée à un rang de guilde (`offre.rang_min`), miroir de
	# `transport_mefiance` : sans lui le choix disparaîtrait sans un mot.
	"escorte_rang_insuffisant",
	# Progéniture d'un tenancier : sa porte à lui est la CONFIANCE (relation), pas le rang —
	# d'où un second refus parlé, exactement calqué sur `transport_mefiance`.
	"escorte_mefiance",
	# Un enfant de CE magasin est sous escorte, mais c'est la GUILDE qui l'a confiée : sans ce
	# flag le parent resterait muet pendant toute la mission menée en son nom.
	# Complémentaire de `escorte_en_cours`, qui ne vaut que si le lieu est le DONNEUR.
	"escorte_progeniture_en_cours",
	# SECOURS (utils/secours.py) : offre et mission du comptoir, DISJOINTES de
	# `escorte_offerte` / `escorte_en_cours` — le texte d'une escorte écrite (un enfant
	# disparu) ne doit jamais présenter des aventuriers en péril.
	"secours_offert", "secours_en_cours",
	"acces_ouvrable", "acces_refuse", "acces_ouvert", "acces_accompli",
	# Salle gardée DÉJÀ remportée : le gardien s'en souvient (départ `departs` de son retour).
	"acces_vaincu",
	# … et pas encore revenu à son poste (visite de sa défaite) : il parle à terre.
	"acces_a_terre",
	# Complémentaires : l'un ou l'autre, jamais les deux (cf. `_contexte`).
	"acces_libere", "acces_menace",
	# Sous-cas de `acces_menace` : salle à `reinfestation` reprise par une nouvelle commission.
	"acces_reinfeste",
	"commission_offerte", "commission_en_cours", "commission_a_rapporter",
	# Délai de réouverture d'un dialogue (`delai_min` sur un nœud). Se teste dans les DEUX
	# sens : `condition_ok` compare `bool(flag) is not bool(attendu)`, donc
	# `{"dialogue_en_attente": false}` est le verrou d'un choix qui doit disparaître.
	"dialogue_en_attente",
	# Quête d'APPORT (utils/apport.py) : offerte, en cours, remettable (une pièce portée),
	# menée à bien.
	"apport_offert", "apport_en_cours", "apport_possible", "apport_accompli",
	# Portail de Notre-Dame (utils/portails.py) : de quoi payer / la tranche a des seuils.
	"cristal_jaune_porte", "seuils_ouverts",
	# ENSEIGNEMENT d'un maître (`sorts.etat_enseignement`) : déjà connu, forme simple non
	# maîtrisée, école/niveau insuffisants, points insuffisants, tout est réuni.
	"enseignement_connu", "enseignement_prerequis_manquant", "enseignement_niveau_insuffisant",
	"enseignement_points_insuffisants", "enseignement_possible",
}

# Nœuds de résultat que le ROUTER va chercher par leur clé. Les absents laissent le
# dialogue se fermer sans un mot à l'issue de l'action.
# ⚠️ `propose` / `infos` / `mefiance` n'y figurent pas volontairement : aucun code ne les
# lit, ils sont atteints par un `next` ordinaire — les déclarer reste utile en
# documentation, mais leur absence n'est pas une faute.
NOEUDS_REQUIS = {
	"soin": {"fait", "sans_fonds", "inutile"},
	"don":  {"fait", "sans_fonds", "trop_charge"},
	"rang": {"accepte", "rapporte"},
	"commission": {"accepte", "rapporte"},
	# Une escorte n'a QUE `accepte` : le donneur ne revoit pas le joueur pour solder — la
	# dépose se fait chez le destinataire, en passant la porte, sans dialogue.
	"escorte": {"accepte"},
	# `deja` reste optionnel — un gardien peut ne pas reconnaître les habitués.
	"acces": {"ouvre", "refus"},
	# `type_inconnu` n'est pas lu par le router (atteint par le « Non » de `type_propose`),
	# mais sans lui la question n'a pas de réponse négative.
	"direction": {"trouve", "proche", "inconnu", "type_propose", "type_inconnu"},
	# Embarquer : payé (le client recharge /play en mode voyage) ou bourse trop légère.
	"traversee": {"embarque", "sans_fonds"},
	# Franchir un seuil : déposé à l'arrivée (le client recharge /play), seuil refermé, ou
	# pas de cristal dans le sac.
	"portail": {"ouvert", "ferme", "refus_cristal"},
	# Enseignement d'un maître : sort transmis, ou refus (règle d'apprentissage non remplie).
	"enseignement": {"appris", "refus"},
	# Arène rejouable : la grille monte, combat du jour déjà pris, affiche qui n'est plus offerte.
	"arene": {"entre", "deja", "refus"},
	# Renseignement (réceptionniste de guilde) : le nœud affiché pendant que le panneau 🔎 s'ouvre.
	"renseignement": {"ouvre"},
	# Vente à prix fixe : objet remis, bourse trop légère, ou sac trop lourd.
	"vente": {"fait", "sans_fonds", "trop_charge"},
	"rachat": {"fait", "sans_objet"},
}

# Le transport a DEUX rôles, et presque aucun PNJ ne tient les deux :
#  · DONNEUR — il confie la cargaison. Tout PNJ peut l'être (une course écrite dans
#    `services.transport.offre` n'exige pas d'être un magasin).
#  · DESTINATAIRE — il en prend livraison. Seul un magasin l'est (`lieu_buys` suppose des
#    recettes), donc en pratique un tenancier générique `pnj:marchand_*`.
# Exiger les nœuds des deux rôles de tout le monde ferait crier au défaut sur un donneur
# parfaitement correct (le réceptionniste de guilde ne reçoit jamais de colis).
# Nœud OPTIONNEL du don : carte perdue refaite (repli sur `fait` s'il manque).
DON_REMPLACEMENT = {"remplacement"}
# Vente : nœud exigé dès qu'un article demande un TROPHÉE (morceau de monstre absent des sacs).
VENTE_TROPHEE = {"sans_trophee"}
TRANSPORT_DONNEUR = {"accepte", "trop_charge"}
TRANSPORT_DESTINATAIRE = {"livre", "incomplet"}
TRANSPORT_RETOUR = {"rapporte"}   # course `retour` : le donneur solde au retour
RANG_APPORT = {"apporte"}         # épreuve d'apport : le PNJ reçoit l'objet
# Quête d'APPORT : le donneur (`offre`) accepte, tout PNJ qui la REÇOIT (offre ou `quete`)
# a besoin des deux nœuds de remise.
APPORT_DONNEUR = set(apport_util.NOEUDS_DONNEUR)
APPORT_RECEVEUR = set(apport_util.NOEUDS_RECEVEUR)

# Même raisonnement pour l'escorte : `mefiance` n'a de sens que là où la CONFIANCE est la
# porte, c'est-à-dire chez un tenancier qui déclare une progéniture. L'exiger de tous ferait
# crier au défaut sur un donneur d'escorte ÉCRITE parfaitement correct (le révérend n'a pas
# de cote à faire monter avant de parler d'une disparue).
ESCORTE_MEFIANCE = {"mefiance"}

# Actions qui n'ont de sens QUE si quelque chose est en cours, et le flag qui l'atteste.
# Sans lui, le PNJ propose « Je vous apporte une livraison » à un joueur qui n'a rien à
# livrer : le choix s'affiche toujours, l'action échoue (ou ne fait rien) à l'exécution.
# `accepter` n'y figure pas : on l'atteint par le nœud d'offre, lui-même déjà conditionné.
ACTIONS_A_CONDITIONNER = {
	("transport", "livrer"):    "transport_a_livrer",
	("transport", "rapporter"): "transport_a_rapporter",
	("rang", "rapporter"):      "rang_a_rapporter",
	("rang", "apporter"):       "rang_apport_possible",
	("commission", "rapporter"): "commission_a_rapporter",
	("acces", "passer"):        "acces_ouvrable",
	("apport", "remettre"):     "apport_possible",
	("enseignement", "apprendre"): "enseignement_possible",
}

# Clés du bloc `relation` d'un nœud (utils/pnj.recompense_relation_de). Tout le reste y est
# ignoré en silence — une récompense qu'on croit avoir écrite et qui ne se verse jamais.
RELATION_CLES = {"lieu", "delta", "unique"}

# Sentinelle de fin : `routers/pnj.py` fait `if not suivant or suivant == "fin"` → nœud
# None → le panneau se ferme. Ce n'est donc PAS un nœud à déclarer.
FIN = "fin"

# Un doc `pnj:marchand_*` est GÉNÉRIQUE : partagé par toutes les boutiques du métier, et
# chaque lieu rebaptise son tenancier via `nom` dans son entrée `pnj`. Un nom écrit dans
# son texte mentirait. Les mots ci-dessous ne sont pas des noms propres (« Le vieux
# Renaud » → seul « Renaud » compte).
MOTS_NON_SIGNIFIANTS = {
	"le", "la", "les", "un", "une", "des", "du", "de", "dame", "maitre", "maître",
	"frere", "frère", "vieux", "vieille", "ombre", "sieur", "messire",
}


def _noms_propres(nom: str) -> set:
	"""Mots significatifs d'un nom de tenancier, pour la détection de nom en dur."""
	return {m for m in re.findall(r"[A-Za-zÀ-ÿ]+", nom or "")
			if len(m) > 3 and m.lower() not in MOTS_NON_SIGNIFIANTS}


def _textes_du_noeud(noeud: dict) -> list:
	"""Tout ce qu'un joueur peut LIRE dans un nœud : les deux variantes de texte et les
	libellés des choix (un placeholder fautif dans un label est tout aussi visible)."""
	textes = [noeud.get("texte", ""), noeud.get("texte_gratuit", "")]
	textes += [c.get("label", "") for c in noeud.get("choix") or []]
	return [t for t in textes if t]


def services_deplies(doc: dict) -> list:
	"""`[(service, conf)]` du doc, un service à `offres` (utils/offres.py) DÉPLIÉ en autant de
	confs qu'il a d'entrées — chacune vue comme une offre seule (`offre` + `noeuds`), c'est
	ainsi que le moteur la servira (`offres.vue_pnj`). Un service sans `offres` est rendu tel
	quel."""
	out = []
	for service, conf in (doc.get("services") or {}).items():
		conf = conf if isinstance(conf, dict) else {}
		liste = conf.get("offres")
		if service in offres_util.SERVICES_LISTABLES and isinstance(liste, list):
			base = {k: v for k, v in conf.items() if k not in ("offres", "offre", "noeuds")}
			for e in liste:
				e = e if isinstance(e, dict) else {}
				out.append((service, {**base, "offre": e.get("offre"), "noeuds": e.get("noeuds") or {}}))
		else:
			out.append((service, conf))
	return out


def ids_offres(doc: dict) -> set:
	"""Ids de toutes les offres écrites du doc (listées ou à l'ancienne) : ce que la
	condition `offre` peut nommer."""
	return {
		(conf.get("offre") or {}).get("id")
		for _, conf in services_deplies(doc) if isinstance(conf.get("offre"), dict)
	} - {None}


def _entrees(doc: dict, noeuds: dict) -> set:
	"""Points d'entrée de l'arbre : le nœud de départ, le nœud d'attente (servi à sa place
	pendant un délai de réouverture) ET tous les nœuds de service (le router y saute
	directement après une action — ils ne sont atteints par aucun `next`)."""
	dialogue = doc.get("dialogue") or {}
	depart = dialogue.get("noeud_depart")
	entrees = {depart} if depart else set()
	if dialogue.get("noeud_attente"):
		entrees.add(dialogue["noeud_attente"])
	entrees |= {d.get("noeud") for d in dialogue.get("departs") or [] if isinstance(d, dict)}
	for _, conf in services_deplies(doc):
		entrees |= {nid for nid in (conf.get("noeuds") or {}).values() if nid}
	return {e for e in entrees if e in noeuds}


def _atteignables(noeuds: dict, entrees: set) -> set:
	"""Fermeture transitive des `next` depuis les points d'entrée."""
	vus, pile = set(), list(entrees)
	while pile:
		nid = pile.pop()
		if nid in vus:
			continue
		vus.add(nid)
		for choix in noeuds[nid].get("choix") or []:
			for cible in suites_choix(choix):
				if cible in noeuds:
					pile.append(cible)
	return vus


def suites_choix(choix: dict) -> list:
	"""Nœuds où un choix peut mener : `next`, ou les deux issues de son `jet`
	(`pnj.lancer_jet` — la suite n'est alors jamais `next`)."""
	jet = (choix or {}).get("jet")
	if isinstance(jet, dict):
		return [c for c in (jet.get("succes"), jet.get("echec")) if isinstance(c, str) and c]
	cible = (choix or {}).get("next")
	return [cible] if cible else []


def fautes_jet(jet) -> list:
	"""Ce qui rend un bloc `jet` inopérant (`pnj.jet_de` → None : le choix retombe sur `next`)."""
	if not isinstance(jet, dict):
		return [f"doit être un objet `{{stat, difficulte, succes, echec}}`, reçu {jet!r}"]
	fautes = []
	if jet.get("stat") not in exigence_caract.STATS:
		fautes.append(f"`stat` {jet.get('stat')!r} inconnue (attendu : {', '.join(exigence_caract.STATS)})")
	for cle in ("succes", "echec"):
		if not isinstance(jet.get(cle), str) or not jet.get(cle):
			fautes.append(f"`{cle}` manquant : il faut un nœud pour chaque issue")
	diff = jet.get("difficulte", 0)
	if isinstance(diff, bool) or not isinstance(diff, int):
		fautes.append(f"`difficulte` doit être un entier, reçu {diff!r}")
	ret = jet.get("retenter_apres")
	if ret is not None and (isinstance(ret, bool) or not isinstance(ret, int) or ret < 0):
		fautes.append(f"`retenter_apres` doit être un entier de secondes ≥ 0, reçu {ret!r}")
	for sous in sorted(set(jet) - pnj_util.JET_CLES):
		fautes.append(f"sous-clé `{sous}` inconnue, ignorée")
	return fautes


def analyser_doc(doc: dict) -> list:
	"""Anomalies d'UN document. Renvoie une liste de
	`{doc_id, niveau: "erreur"|"avertissement", noeud, message}`, vide si tout va bien.
	Un doc sans bloc `dialogue` NI bloc `acces` n'est pas concerné (ce n'est pas une
	faute : la plupart des documents du jeu n'ont ni l'un ni l'autre) — l'appelant le
	compte alors comme « ignoré ». Un `lieu:*` gardé porte `acces` mais typiquement
	AUCUN `dialogue` (c'est son gardien qui en a un) : il est quand même analysé, pour
	le seul contrôle qui le concerne (`acces.conditions_invalides`)."""
	doc_id = doc.get("_id", "?")
	trouvailles = []

	def signaler(niveau, message, noeud=None):
		trouvailles.append({"doc_id": doc_id, "niveau": niveau,
							"noeud": noeud, "message": message})

	def erreur(message, noeud=None):
		signaler("erreur", message, noeud)

	def avertir(message, noeud=None):
		signaler("avertissement", message, noeud)

	# Barrière d'accès (utils/acces.py) : une clé de condition hors vocabulaire connu
	# refuserait TOUJOURS l'accès (fail-closed, silencieusement) — c'est le typo que le
	# moteur ne peut pas rattraper lui-même. Un `lieu:*` gardé n'a le plus souvent AUCUN
	# `dialogue` (c'est son gardien qui en porte un) : ce contrôle doit donc s'exécuter
	# même quand le doc n'a rien d'autre à analyser.
	for cle in acces.conditions_invalides(doc):
		erreur(f"acces.conditions : clé `{cle}` inconnue du vocabulaire — fail-closed, "
			   f"ce lieu refusera TOUJOURS l'accès.")

	# Présence conditionnée d'un PNJ (`pnj[].conditions`, même vocabulaire) : fail-closed
	# veut dire ici que le PNJ ne se montre JAMAIS. Sur un GARDIEN, c'est un lieu devenu
	# inatteignable, et rien ne le dit en jeu — le seuil paraît simplement désert.
	for cle in acces.conditions_pnj_invalides(doc):
		erreur(f"{cle} : clé inconnue du vocabulaire — fail-closed, ce PNJ ne se montrera "
			   f"JAMAIS (et s'il garde un lieu, ce lieu devient inatteignable).")

	dialogue = doc.get("dialogue") or {}
	if not dialogue:
		return trouvailles

	noeuds = dialogue.get("noeuds") or {}
	depart = dialogue.get("noeud_depart")

	# NB : on ne signale PAS un `_rev` présent. `admin_import_bulk` réattache toujours le
	# `_rev` courant avant d'écrire, un `_rev` périmé dans le fichier est donc sans effet —
	# et tous les exports en portent un. Le signaler noierait les vraies fautes.
	if not noeuds:
		erreur("`dialogue.noeuds` est vide : parler à ce PNJ n'affichera rien.")
		return trouvailles
	if not depart:
		erreur("`dialogue.noeud_depart` absent.")
	elif depart not in noeuds:
		erreur(f"`noeud_depart` désigne `{depart}`, qui n'existe pas.")

	# Délai de réouverture (`delai_min` sur un nœud, `noeud_attente` sur la racine). Rien
	# n'est typé à l'import : une valeur illisible ne verrouille rien et un nœud d'attente
	# mort laisse le moteur retomber sur le départ — dans les deux cas le contenu ment en
	# silence, et c'est ici qu'on l'attrape.
	attente = dialogue.get("noeud_attente")
	if attente and attente not in noeuds:
		erreur(f"`noeud_attente` désigne `{attente}`, qui n'existe pas : le dialogue rouvrira "
			   f"sur son nœud de départ malgré le délai.")
	# Départs conditionnels (`dialogue.departs`, `pnj.noeud_depart_effectif`) : un départ sans
	# condition, vers un nœud mort, ou sur un flag inconnu est SAUTÉ en silence par le moteur.
	departs = dialogue.get("departs")
	if departs is not None and not isinstance(departs, list):
		erreur("`dialogue.departs` doit être une liste de `{condition, noeud}`.")
		departs = []
	for i, d in enumerate(departs or []):
		if not isinstance(d, dict):
			erreur(f"`dialogue.departs[{i}]` n'est pas un objet `{{condition, noeud}}`.")
			continue
		if d.get("noeud") not in noeuds:
			erreur(f"`dialogue.departs[{i}]` désigne `{d.get('noeud')}`, qui n'existe pas : "
				   f"ce départ ne sera jamais pris.")
		cond = d.get("condition")
		if not isinstance(cond, dict) or not cond:
			erreur(f"`dialogue.departs[{i}]` n'a pas de condition : ce départ ne sera jamais pris "
				   f"(c'est `noeud_depart` qui sert le cas général).")
			continue
		for cle in cond:
			if cle not in CONDITIONS_STRUCTUREES and cle not in FLAGS_CONNUS:
				erreur(f"`dialogue.departs[{i}]` : condition `{cle}` inconnue du moteur — un flag "
					   f"absent vaut False, ce départ ne sera jamais pris.")

	avec_delai = []
	for nid, noeud in noeuds.items():
		brut = (noeud or {}).get("delai_min")
		if brut is None:
			continue
		try:
			valeur = int(brut)
		except (TypeError, ValueError):
			valeur = 0
		if valeur <= 0:
			erreur(f"`delai_min` vaut {brut!r} : il doit être un entier de secondes > 0, "
				   f"sinon il ne verrouille rien.", nid)
			continue
		avec_delai.append(nid)
		if nid == depart or (attente and nid == attente):
			role = "de départ" if nid == depart else "d'attente"
			erreur(f"`delai_min` sur le nœud {role} : ce PNJ se verrouillerait lui-même à "
				   f"chaque ouverture.", nid)
	if avec_delai and not attente:
		# Le délai serait alors totalement muet : ni nœud d'attente, ni choix conditionné —
		# le joueur ne verrait qu'un PNJ qui ne propose plus rien, sans savoir pourquoi.
		conditionne = any("dialogue_en_attente" in (c.get("condition") or {})
						  for n in noeuds.values() for c in n.get("choix") or [])
		if not conditionne:
			avertir("un `delai_min` est déclaré sans `noeud_attente` ni aucune condition "
					"`dialogue_en_attente` : le délai sera invisible pour le joueur.")

	# Récompense de relation portée par un nœud (`relation`), et levée de son unicité
	# (`relation_reinit`). Mêmes enjeux que `delai_min` : rien n'est typé à l'import, donc un
	# bloc mal orthographié est IGNORÉ en silence (la réputation ne monte simplement jamais).
	# ⚠️ La levée est le contrôle le plus important : si elle ne désigne rien, la récompense
	# reste fermée POUR TOUJOURS et le dialogue se déroule pourtant normalement.
	for nid, noeud in noeuds.items():
		bloc = (noeud or {}).get("relation")
		if bloc is not None and not isinstance(bloc, dict):
			erreur(f"`relation` vaut {bloc!r} : attendu un objet {{delta, lieu?, unique?}} — "
				   f"ce nœud ne versera aucune réputation.", nid)
		elif isinstance(bloc, dict):
			for cle in sorted(set(bloc) - RELATION_CLES):
				erreur(f"`relation.{cle}` : clé inconnue du moteur, elle sera ignorée.", nid)
			try:
				delta = int(bloc.get("delta", 1))
			except (TypeError, ValueError):
				delta = 0
			if not delta:
				erreur(f"`relation.delta` vaut {bloc.get('delta')!r} : il doit être un entier "
					   f"non nul, sinon ce nœud ne versera rien.", nid)
			lieu = bloc.get("lieu")
			if lieu is not None and not (isinstance(lieu, str) and lieu.startswith("lieu:")):
				erreur(f"`relation.lieu` doit être un id de lieu (`lieu:...`), reçu {lieu!r} — "
					   f"la récompense irait sur une relation fantôme.", nid)
			unique = bloc.get("unique")
			if unique is not None and not (isinstance(unique, str) and unique):
				erreur(f"`relation.unique` doit être une chaîne non vide, reçu {unique!r} : la "
					   f"clé retomberait silencieusement sur celle dérivée du nœud.", nid)

		brut = (noeud or {}).get("relation_reinit")
		if brut is None:
			continue
		cibles = [brut] if isinstance(brut, str) else brut
		if not isinstance(cibles, list) or not all(isinstance(c, str) for c in cibles):
			erreur(f"`relation_reinit` vaut {brut!r} : attendu un id de nœud, ou une liste "
				   f"d'ids de nœuds.", nid)
			continue
		for cible in cibles:
			if cible not in noeuds:
				erreur(f"`relation_reinit` désigne `{cible}`, qui n'existe pas : la récompense "
					   f"ne se rouvrira JAMAIS.", nid)
			elif not isinstance((noeuds[cible] or {}).get("relation"), dict):
				erreur(f"`relation_reinit` désigne `{cible}`, qui ne porte aucun bloc "
					   f"`relation` : cette levée ne lève rien.", nid)

	# Un dialogue générique ne doit citer aucun nom : le lieu rebaptise son tenancier.
	noms_interdits = _noms_propres(doc.get("nom")) if doc_id.startswith("pnj:marchand_") else set()

	# Flags qui gardent l'ACCÈS à chaque nœud : ceux de ses propres choix, plus ceux des
	# choix qui y mènent (un nœud atteint par « Vous avez une livraison ? » est déjà gardé,
	# ses choix n'ont pas à répéter la condition).
	gardes = {nid: set() for nid in noeuds}
	for nid, noeud in noeuds.items():
		for choix in noeud.get("choix") or []:
			cles = set(choix.get("condition") or {})
			gardes[nid] |= cles
			for cible in suites_choix(choix):
				if cible in gardes:
					gardes[cible] |= cles

	# Nœuds de SERVICE : ceux où le router saute après une action, et ceux dont un choix en
	# déclenche une (`action.service`).
	noeuds_service = {nid for _, conf in services_deplies(doc)
					  for nid in ((conf or {}).get("noeuds") or {}).values() if nid}
	noeuds_service |= {nid for nid, noeud in noeuds.items()
					   if any((c.get("action") or {}).get("service") for c in noeud.get("choix") or [])}

	for nid, noeud in noeuds.items():
		choix_list = noeud.get("choix") or []
		if not choix_list:
			erreur("aucun choix : le joueur ne peut ni répondre ni sortir.", nid)

		vus_ids = set()
		for choix in choix_list:
			cid = choix.get("id")
			if not cid:
				erreur("un choix sans `id` : il est ignoré au rendu.", nid)
				continue
			if cid in vus_ids:
				# `choix_valide` renvoie le PREMIER trouvé : le doublon est inaccessible.
				erreur(f"deux choix portent l'id `{cid}` — le second ne sera jamais joué.", nid)
			vus_ids.add(cid)

			cible = choix.get("next")
			if cible and cible != FIN and cible not in noeuds:
				erreur(f"choix `{cid}` mène à `{cible}`, qui n'existe pas.", nid)
			# Jet de caractéristique (`pnj.lancer_jet`) : deux issues, qui REMPLACENT `next`.
			jet_valide = False
			if "jet" in choix:
				fautes = fautes_jet(choix["jet"])
				for faute in fautes:
					erreur(f"choix `{cid}` : `jet` {faute} — le jet est IGNORÉ, le choix "
						   f"retombe sur `next`.", nid)
				if not fautes:
					for issue in ("succes", "echec"):
						ic = choix["jet"][issue]
						if ic != FIN and ic not in noeuds:
							erreur(f"choix `{cid}` : `jet.{issue}` mène à `{ic}`, qui n'existe pas.", nid)
					if choix.get("action"):
						erreur(f"choix `{cid}` : `jet` et `action` sur le même choix — l'action "
							   f"l'emporte, le jet n'est jamais lancé.", nid)
					if cible:
						avertir(f"choix `{cid}` : `next` est ignoré quand le choix porte un `jet` "
								f"(la suite est `succes` ou `echec`).", nid)
					jet_valide = True
			if not cible and not choix.get("action") and not jet_valide:
				avertir(f"choix `{cid}` n'a ni `next` ni `action` : il ferme le dialogue "
						f"(comme `{FIN}`). L'écrire explicitement lèverait le doute.", nid)

			conditions = set(choix.get("condition") or {})
			for cle in conditions:
				if cle in CONDITIONS_STRUCTUREES:
					continue
				if cle not in FLAGS_CONNUS:
					erreur(f"choix `{cid}` : condition `{cle}` inconnue du moteur. Un flag "
						   f"absent vaut False → ce choix ne s'affichera JAMAIS.", nid)

			# `quete_reussie` / `quete_active` : les SEULES conditions qui nomment une
			# quête, donc les seules dont une faute de frappe passe inaperçue en jeu — le
			# choix reste simplement caché pour toujours (ou s'affiche toujours, dans la
			# forme `attendu: false`). Même forme, même prédicat moteur, même contrôle.
			# Une LISTE de filtres = ET (`pnj._quete_nommee_ok`) : chacun est contrôlé à part.
			for cq in sorted(conditions & CONDITIONS_QUETE):
				valeur = (choix.get("condition") or {}).get(cq)
				if isinstance(valeur, list) and not valeur:
					erreur(f"choix `{cid}` : `{cq}` est une liste vide — fail-closed, le "
						   f"choix ne s'affichera JAMAIS.", nid)
				filtres = valeur if isinstance(valeur, list) else [valeur]
				for filtre in filtres:
					if not isinstance(filtre, dict):
						erreur(f"choix `{cid}` : `{cq}` doit être un objet "
							   f"`{{\"id\": \"quete:...\", \"attendu\": true|false}}` (ou une liste "
							   f"de tels objets) — fail-closed, le choix ne s'affichera JAMAIS.", nid)
						continue
					if pnj_util.quete_decrite(cq, filtre):
						for faute in acces.fautes_clause(cq, filtre):
							erreur(f"choix `{cid}` : `{cq}` {faute}.", nid)
						continue
					qid = filtre.get("id")
					if not isinstance(qid, str) or not qid.startswith("quete:"):
						erreur(f"choix `{cid}` : `{cq}.id` doit être un id de quête "
							   f"(`quete:...`) — fail-closed, le choix ne s'affichera "
							   f"JAMAIS.", nid)
					for sous in set(filtre) - QUETE_REUSSIE_CLES:
						erreur(f"choix `{cid}` : `{cq}.{sous}` inconnue. Une "
							   f"sous-clé fautive est IGNORÉE en silence — la condition "
							   f"redevient positive et le choix s'affiche à tort.", nid)
					if "attendu" in filtre and not isinstance(filtre["attendu"], bool):
						erreur(f"choix `{cid}` : `{cq}.attendu` doit être un "
							   f"booléen (`true`/`false`).", nid)

			# `event` : un événement des cités (`calendrier.filtre_event_valide`) — id `event:…`,
			# sous-clés `attendu`, `dans_jours`, `enigme`. Fail-closed : mal formé ⇒ jamais affiché.
			if "event" in conditions:
				from utils import calendrier
				if not calendrier.filtre_event_valide((choix.get("condition") or {}).get("event")):
					erreur(f"choix `{cid}` : `event` doit être `{{\"id\": \"event:...\"}}` avec "
						   f"au plus `attendu` (booléen), `dans_jours` (entier ≥ 0), `enigme` "
						   f"(`enigme:...`) — fail-closed, le choix ne s'affichera JAMAIS.", nid)

			# `periode` : « jour » ou « nuit » (`calendrier.filtre_periode_valide`). Fail-closed.
			if "periode" in conditions:
				from utils import calendrier
				if not calendrier.filtre_periode_valide((choix.get("condition") or {}).get("periode")):
					erreur(f"choix `{cid}` : `periode` doit valoir \"jour\" ou \"nuit\" — "
						   f"fail-closed, le choix ne s'affichera JAMAIS.", nid)

			# `enigme_resolue` : même forme `{id, attendu}` que les quêtes nommées, id `enigme:…`.
			if "enigme_resolue" in conditions:
				filtre = (choix.get("condition") or {}).get("enigme_resolue")
				if not isinstance(filtre, dict) or not isinstance(filtre.get("id"), str) \
						or not filtre["id"].startswith("enigme:"):
					erreur(f"choix `{cid}` : `enigme_resolue` doit être "
						   f"`{{\"id\": \"enigme:...\", \"attendu\": true|false}}` — "
						   f"fail-closed, le choix ne s'affichera JAMAIS.", nid)
				else:
					for sous in set(filtre) - QUETE_REUSSIE_CLES:
						erreur(f"choix `{cid}` : `enigme_resolue.{sous}` inconnue — ignorée "
							   f"en silence, la condition redevient positive.", nid)

			# Hook d'énigme : `"enigme": "enigme:xxx"` ouvre le panneau d'énigme après le choix.
			eni = choix.get("enigme")
			if eni is not None and not (isinstance(eni, str) and eni.startswith("enigme:")):
				erreur(f"choix `{cid}` : `enigme` doit être un id d'énigme (`enigme:...`), "
					   f"reçu {eni!r} — le panneau ne s'ouvrirait jamais.", nid)

			# Hook d'influence : `"influence": "pnj:xxx"` (PNJ à bloc `influence`) ouvre l'antichambre (routers/influence).
			inf = choix.get("influence")
			if inf is not None and not (isinstance(inf, str) and inf.startswith("pnj:")):
				erreur(f"choix `{cid}` : `influence` doit être un id de personnalité (`pnj:...`), "
					   f"reçu {inf!r} — l'antichambre ne s'ouvrirait jamais.", nid)

			# `passages` : fail-closed côté moteur (`pnj.passages_ok`) — un filtre fautif
			# cache le choix pour toujours, sans symptôme en jeu.
			if "passages" in conditions:
				for faute in fautes_passages((choix.get("condition") or {}).get("passages")):
					erreur(f"choix `{cid}` : `passages` {faute} — fail-closed, le choix "
						   f"ne s'affichera JAMAIS.", nid)

			# `offre` : nomme une offre ÉCRITE de ce PNJ (utils/offres.py) — un id qui n'en
			# est pas une laisse le choix caché pour toujours.
			if "offre" in conditions:
				qid = (choix.get("condition") or {}).get("offre")
				if not isinstance(qid, str) or qid not in ids_offres(doc):
					erreur(f"choix `{cid}` : `offre` {qid!r} ne désigne aucune offre écrite de "
						   f"ce PNJ — fail-closed, le choix ne s'affichera JAMAIS.", nid)

			# `commission_donjon` : nomme un DONJON (`donjon:...`) — un id fautif laisse le
			# choix caché pour toujours (fail-closed, `pnj.condition_ok`).
			if "commission_donjon" in conditions:
				did = (choix.get("condition") or {}).get("commission_donjon")
				if not isinstance(did, str) or not did.startswith("donjon:"):
					erreur(f"choix `{cid}` : `commission_donjon` doit être un id de donjon "
						   f"(`donjon:...`), reçu {did!r} — fail-closed, le choix ne "
						   f"s'affichera JAMAIS.", nid)

			# `caract_min` : seuil de caractéristique brute, fail-closed (`pnj.caract_min_ok`).
			if "caract_min" in conditions:
				for faute in fautes_caract_min((choix.get("condition") or {}).get("caract_min")):
					erreur(f"choix `{cid}` : `caract_min` {faute} — fail-closed, le choix "
						   f"ne s'affichera JAMAIS.", nid)

			# `rang_min` : même comparateur fail-closed que la barrière de lieu.
			if "rang_min" in conditions:
				for faute in fautes_rang_min((choix.get("condition") or {}).get("rang_min")):
					erreur(f"choix `{cid}` : `rang_min` {faute} — fail-closed, le choix "
						   f"ne s'affichera JAMAIS.", nid)

			# Conditions venues des lieux, évaluées par `acces` ; et la disjonction `ou`.
			for cle in sorted(conditions & (pnj_util.CONDITIONS_PAR_CLAUSE | {"ou"})):
				filtre = choix["condition"][cle]
				for faute in (fautes_ou(filtre) if cle == "ou" else acces.fautes_clause(cle, filtre)):
					erreur(f"choix `{cid}` : `{cle}` {faute} — le choix s'afficherait à contretemps, "
						   f"ou JAMAIS.", nid)

			# `renom_min` : palier de renom dans une cité, même comparateur que la barrière de lieu.
			if "renom_min" in conditions:
				for faute in fautes_renom_min((choix.get("condition") or {}).get("renom_min")):
					erreur(f"choix `{cid}` : `renom_min` {faute} — fail-closed, le choix "
						   f"ne s'affichera JAMAIS.", nid)

			# Hook de déplacement automatique : `"deplacer": "lieu:xxx"`. On ne peut pas
			# vérifier que le lieu EXISTE (pas de DB ici), mais un `true`/`"bureau"`/id sans
			# préfixe ne déplacerait jamais personne — et en silence, puisque le router
			# omet simplement le champ quand il ne résout aucun lien.
			dep = choix.get("deplacer")
			if dep is not None and not (isinstance(dep, str) and dep.startswith("lieu:")):
				erreur(f"choix `{cid}` : `deplacer` doit être un id de lieu (`lieu:...`), "
					   f"reçu {dep!r} — le déplacement serait ignoré en silence.", nid)

			action = choix.get("action") or {}
			# Vente : l'objet du choix doit être un article du service, sinon 422 au clic.
			if action.get("service") == "vente":
				if action.get("op") != "acheter":
					erreur(f"choix `{cid}` : le service `vente` n'a que l'op `acheter`, "
						   f"reçu {action.get('op')!r}.", nid)
				elif pnj_util.article_en_vente(doc, action.get("item")) is None:
					erreur(f"choix `{cid}` : `action.item` {action.get('item')!r} n'est pas un "
						   f"article lisible de `services.vente.articles` — le clic échouerait.", nid)
			if action.get("service") == "rachat":
				if action.get("op") != "vendre":
					erreur(f"choix `{cid}` : le service `rachat` n'a que l'op `vendre`, "
						   f"reçu {action.get('op')!r}.", nid)
				elif action.get("item") is not None and pnj_util.article_rachete(doc, action.get("item")) is None:
					erreur(f"choix `{cid}` : `action.item` {action.get('item')!r} n'est pas un "
						   f"article lisible de `services.rachat.articles` — le clic échouerait.", nid)
			attendu = ACTIONS_A_CONDITIONNER.get((action.get("service"), action.get("op")))
			if attendu and attendu not in (conditions | gardes.get(nid, set())):
				erreur(f"choix `{cid}` déclenche `{action['service']}/{action['op']}` sans "
					   f"condition `{attendu}` : il sera proposé au joueur même quand il n'a "
					   f"rien à remettre.", nid)

		for texte in _textes_du_noeud(noeud):
			for cle in re.findall(r"\{(\w+)\}", texte):
				if cle not in PLACEHOLDERS_CONNUS:
					erreur(f"placeholder `{{{cle}}}` inconnu : il restera affiché tel quel.", nid)
				elif cle in PLACEHOLDERS_DE_L_INSTANT and nid in noeuds_service:
					avertir(f"`{{{cle}}}` dans un nœud de service : il ne dit que l'instant de la "
							f"réplique. Une consigne (horaire, rendez-vous) doit rester vraie quand la "
							f"période change — écrire « à la tombée de la nuit », pas « revenez {{{cle}}} ».", nid)
			for nom in noms_interdits:
				if re.search(rf"\b{re.escape(nom)}\b", texte):
					erreur(f"le nom « {nom} » est écrit en dur. Ce document est générique et "
						   f"chaque lieu renomme son tenancier : utiliser `{{pnj}}`.", nid)

	# Nœuds de service : déclarés mais absents (référence morte), ou manquants alors que le
	# router ira les chercher.
	for service, conf in services_deplies(doc):
		declares = (conf or {}).get("noeuds") or {}
		for cle, nid in declares.items():
			if nid not in noeuds:
				erreur(f"`services.{service}.noeuds.{cle}` désigne `{nid}`, qui n'existe pas "
					   f"dans le dialogue.")
		if service == "transport":
			offre = (conf or {}).get("offre")
			# DONNEUR : une course ÉCRITE, ou le tenancier générique (course tirée au hasard).
			# Un PNJ qui ne déclare que `livre`/`incomplet` est un destinataire pur (Aélis
			# reçoit la lettre de la Guilde) : il ne confie rien.
			# Sauf le NÉGOCIANT : sans recette, il ne confie aucune course tirée (`est_magasin`
			# faux) — il ne fait que recevoir (`transport.tient_boutique`).
			donneur = bool(offre) or (doc_id.startswith("pnj:marchand_")
									  and doc_id[len("pnj:marchand_"):] not in character_stats.CATEGORIES_NEGOCE)
			attendus = set(TRANSPORT_DONNEUR) if donneur else set()
			if offre and offre.get("retour"):
				attendus |= TRANSPORT_RETOUR
			# Destinataire : le tenancier de magasin (cf. commentaire plus haut), ou tout PNJ
			# qui déclare en recevoir une (`livre`) — il lui faut alors aussi `incomplet`.
			if doc_id.startswith("pnj:marchand_") or "livre" in declares:
				attendus |= TRANSPORT_DESTINATAIRE
		elif service == "escorte":
			attendus = set(NOEUDS_REQUIS["escorte"])
			# Le tenancier générique est le seul à qui la confiance puisse manquer.
			if doc_id.startswith("pnj:marchand_"):
				attendus |= ESCORTE_MEFIANCE
			# Une acceptation qui DÉPLACE ne revient jamais au dialogue : le client suit
			# `deplacer` (`moveTo`, page rechargée) sans rendre le nœud suivant. Exiger
			# `accepte` y ferait écrire un texte que personne ne lira — et nuisible quand le
			# PNJ est masqué dès l'acceptation (convoi de Lutecia) : si le lien venait à
			# manquer, ce nœud s'afficherait et le clic suivant échouerait en 404.
			# ⚠️ TOUTES les acceptations doivent déplacer : une seule qui reste sur place
			# fermerait le dialogue sans un mot, et l'avertissement redevient juste.
			acceptations = [
				c for n in noeuds.values() if isinstance(n, dict)
				for c in (n.get("choix") or [])
				if isinstance(c, dict) and isinstance(c.get("action"), dict)
				and c["action"].get("service") == "escorte" and c["action"].get("op") == "accepter"
			]
			if acceptations and all(isinstance(c.get("deplacer"), str)
									and c["deplacer"].startswith("lieu:") for c in acceptations):
				attendus.discard("accepte")
		elif service == "rang":
			attendus = set(NOEUDS_REQUIS["rang"])
			apport = (conf or {}).get("apport")
			if apport is not None:
				attendus |= RANG_APPORT
				# `chasse.apport_spec` IGNORE une spec illisible : le PNJ ne proposerait jamais
				# l'épreuve, et rien ne dirait pourquoi.
				items = apport.get("items") if isinstance(apport, dict) else None
				if not isinstance(apport, dict) or apport.get("rang_vise") not in acces.RANGS[1:]:
					erreur("`services.rang.apport.rang_vise` doit être un rang de guilde au-dessus du "
						   f"premier ({', '.join(acces.RANGS[1:])}) — l'épreuve serait ignorée.")
				elif not items or any(not (isinstance(i, str) and i.startswith("item:")) for i in items):
					erreur("`services.rang.apport.items` doit lister des ids `item:…` (au moins un) — "
						   "l'épreuve serait ignorée ou ne reconnaîtrait jamais l'objet.")
		elif service == "apport":
			attendus = set(APPORT_RECEVEUR)
			if (conf or {}).get("offre") is not None:
				attendus |= APPORT_DONNEUR
				# `apport.offre_spec` IGNORE une offre illisible : le PNJ ne proposerait rien.
				if apport_util.offre_spec({"services": {"apport": conf}}) is None:
					erreur("`services.apport.offre` illisible : `id` (`quete:…`), `item` "
						   "(`item:…`) et `quantite` (entier ≥ 1) sont requis — l'offre "
						   "serait ignorée.")
				elif "localisation" in (conf.get("offre") or {}) \
						and apport_util.localisation_spec(conf["offre"]["localisation"]) is None:
					erreur("`services.apport.offre.localisation` illisible : `{lieu: \"lieu:…\", "
						   "position: {x, y}}` (entiers ≥ 0), `rencontre` éventuelle `{espece, "
						   "accompagnants: [\"espece:…\"], nb_accompagnants ≥ 0}` — ni carte 🗺️ "
						   "ni rencontre garantie.")
			elif apport_util.quete_id_de({"services": {"apport": conf}}) is None:
				erreur("`services.apport` sans `offre` ni `quete` (`quete:…`) : ce PNJ ne "
					   "recevrait aucune remise.")
		elif service == "vente":
			attendus = set(NOEUDS_REQUIS["vente"])
			articles = (conf or {}).get("articles")
			if not isinstance(articles, list) or not articles:
				erreur("`services.vente.articles` doit lister au moins un article "
					   "`{item, cout_cuivre}` — ce PNJ ne vendrait rien.")
			else:
				for article in articles:
					item = article.get("item") if isinstance(article, dict) else None
					if not (isinstance(item, str) and item.startswith("item:")) \
							or pnj_util.article_en_vente(doc, item) is None:
						erreur(f"`services.vente.articles` : article illisible {article!r} — "
							   f"`item` (`item:…`), `cout_cuivre` (entier ≥ 0) et, s'il y en a un, "
							   f"`trophee` (`item:…`) sont requis.")
					elif article.get("trophee"):
						attendus |= VENTE_TROPHEE
		elif service == "rachat":
			attendus = set(NOEUDS_REQUIS["rachat"])
			articles = (conf or {}).get("articles")
			if not isinstance(articles, list) or not articles or any(
					pnj_util.article_rachete(doc, (a or {}).get("item") if isinstance(a, dict) else None) is None
					for a in articles):
				erreur("`services.rachat.articles` : chaque article doit être `{item: \"item:…\", "
					   "cout_cuivre > 0[, prime_signee ≥ 0]}` — ce PNJ ne rachèterait rien.")
		elif service == "portail" and (conf or {}).get("fixe"):
			# Tableau fixe : aucun seuil ne se referme ; sans `cout`, rien à payer ; la
			# barrière de la porte, elle, peut refuser.
			attendus = {"ouvert", "refus_acces"} | ({"refus_cristal"} if (conf or {}).get("cout") else set())
		else:
			attendus = NOEUDS_REQUIS.get(service, set())
		for cle in attendus - set(declares):
			avertir(f"`services.{service}.noeuds` ne déclare pas `{cle}` : après cette action "
					f"le dialogue se fermera sans réponse.")

	for nid in set(noeuds) - _atteignables(noeuds, _entrees(doc, noeuds)):
		erreur("nœud inatteignable : aucun `next` ni service n'y mène (texte mort).", nid)

	return trouvailles


# ── Scènes coupées : présence ↔ action du dialogue (lieux ET PNJ, donc hors `analyser_doc`) ──
# La condition d'une présence est REPASSÉE à chaque clic (`pnj.entrees_pnj_actives`). Une action qui
# la fait tomber (« Poser l'écaille sur le seuil » livre le transport dont dépendent Ana, Échidna et
# Aélis devant la porte scellée) efface le PNJ au clic suivant : « Personne à qui parler ici », et un
# choix « après la quête » chez lui n'est jamais visible. Remède : `reste_la_visite` sur l'entrée.
# Op d'un service qui TERMINE une quête (active → réussie) / qui en ACCEPTE une (→ active), le type
# d'objectif de ses quêtes, et les issues (`services[s].noeuds`) où l'état du monde a bougé — une issue
# d'échec (`trop_charge`, `incomplet`…) laisse la présence telle quelle.
OPS_TERMINENT = {"livrer", "rapporter", "apporter", "remettre"}
OPS_ACCEPTENT = {"accepter"}
TYPE_DU_SERVICE = {"transport": "transport", "escorte": "escorte", "apport": "collect"}
ISSUES_REUSSITE = {"accepte", "secours_accepte", "livre", "livre_retour", "rapporte", "remis", "apporte"}


def _clause_tombe(clause, op: str, type_q: str | None, quetes: dict) -> bool:
	"""La clause de présence peut-elle cesser de tenir après `op`, qui touche `quetes` (id →
	destination, None si inconnue) de type `type_q` ? Une clause qui nomme une autre quête, une autre
	destination ou un autre type ne tombe pas ; une clause sans filtre tombe (prudence)."""
	if not isinstance(clause, dict) or len(clause) != 1:
		return False
	(cle, f), = clause.items()
	if cle == "ou":
		return isinstance(f, list) and bool(f) and all(_clause_tombe(c, op, type_q, quetes) for c in f)
	if cle not in ("quete_active", "quete_reussie") or not isinstance(f, dict):
		return False
	attendu = f.get("attendu", True)
	vise = (not f.get("id") or f["id"] in quetes) \
		and (not f.get("cible") or f["cible"] in quetes.values()) \
		and (not f.get("types") or type_q in f["types"])
	if not vise:
		return False
	if op in OPS_TERMINENT:
		return (cle == "quete_active" and attendu is not False) or (cle == "quete_reussie" and attendu is False)
	if op in OPS_ACCEPTENT:
		return cle == "quete_active" and attendu is False
	return False


def _ids_quete_active(clause, offres: dict) -> set:
	"""Ids des quêtes qu'une clause `quete_active` (attendue) désigne : par `id`, ou par `cible`
	pour une offre de transport/escorte écrite vers cette destination (`offres` : id → destination)."""
	if not isinstance(clause, dict) or list(clause) != ["quete_active"]:
		return set()
	f = clause["quete_active"] or {}
	if f.get("attendu", True) is False:
		return set()
	if f.get("id"):
		return {f["id"]}
	return {q for q, dest in offres.items() if f.get("cible") and dest == f.get("cible")}


def fautes_scenes_coupees(docs, ids=None) -> list:
	"""Messages de `scenes_coupees` (voir ci-dessous)."""
	return [m for concernes, _pid, m in scenes_coupees(docs) if ids is None or concernes & set(ids)]


def scenes_coupees(docs) -> list:
	"""Contrôle CROISÉ lieux × PNJ d'un lot de docs (sortie de générateur, dump) : [(ids concernés, pnj, message)].

	1. Scène coupée : entrée `pnj` conditionnée, sans `reste_la_visite`, dont le PNJ porte un choix
	   à action (service à op `OPS_TERMINENT`/`OPS_ACCEPTENT`) qui peut faire tomber la condition, et
	   dont le nœud d'issue (`services[s].noeuds`) offre encore un choix qui n'est pas `choix_ferme`.
	2. Choix inaccessible : choix conditionné `quete_reussie: {id: Q}` chez un PNJ dont TOUTES les
	   présences exigent Q en cours (par id ou par la destination de son offre), sans `reste_la_visite`.

	`ids` : ne garder que les fautes qui nomment l'un de ces docs (la sortie d'UN générateur, lue
	sur le dump : un défaut d'un autre lot, pas encore importé, ne fait pas échouer celui-ci)."""
	par_id = {d.get("_id"): d for d in docs if isinstance(d, dict)}
	offres = {}
	for d in par_id.values():
		for _, conf in services_deplies(d):
			o = conf.get("offre")
			if isinstance(o, dict) and o.get("id") and o.get("destination"):
				offres[o["id"]] = o["destination"]
	presences = {}
	for lieu in par_id.values():
		for e in lieu.get("pnj") or []:
			if isinstance(e, dict) and e.get("character"):
				presences.setdefault(e["character"], []).append((lieu.get("_id"), e))
	fautes = []
	for pid, entrees in presences.items():
		doc = par_id.get(pid) or {}
		noeuds = (doc.get("dialogue") or {}).get("noeuds") or {}
		services = dict(services_deplies(doc))
		actions = [(nid, c) for nid, n in noeuds.items() for c in (n.get("choix") or [])
				   if isinstance(c.get("action"), dict)]
		for lieu_id, e in entrees:
			conds = e.get("conditions") or []
			if not conds or e.get(pnj_util.CLE_RESTE_LA_VISITE) is True:
				continue
			for nid, c in actions:
				service, op = c["action"].get("service"), c["action"].get("op") or ""
				conf = services.get(service) or {}
				if op in OPS_ACCEPTENT:     # la quête acceptée : l'offre de CE service
					o = conf.get("offre") or {}
					quetes = {o["id"]: o.get("destination")} if o.get("id") else {}
				else:                       # la quête terminée ici : celles qui y sont livrées
					quetes = {q: d for q, d in offres.items() if d == lieu_id}
				if not quetes or not any(_clause_tombe(cl, op, TYPE_DU_SERVICE.get(service), quetes) for cl in conds):
					continue
				issues = [i for k, i in (conf.get("noeuds") or {}).items() if k in ISSUES_REUSSITE]
				suite = [i for i in issues if i in noeuds and not all(
					pnj_util.choix_ferme(x) for x in noeuds[i].get("choix") or [])]
				if suite:
					fautes.append(({lieu_id, pid}, pid, f"{lieu_id} · {pid} : le choix « {c.get('id')} » ({nid}, {service}/{op}) "
								  f"fait tomber sa présence, mais l'issue {sorted(suite)} continue la scène — "
								  "« Personne à qui parler ici » au clic suivant (`reste_la_visite` sur l'entrée)"))
		if any(e.get(pnj_util.CLE_RESTE_LA_VISITE) is True for _, e in entrees):
			continue
		for nid, n in noeuds.items():
			for c in n.get("choix") or []:
				qr = (c.get("condition") or {}).get("quete_reussie")
				for f in (qr if isinstance(qr, list) else [qr]):
					q = f.get("id") if isinstance(f, dict) and f.get("attendu", True) is not False else None
					if q and all(any(q in _ids_quete_active(cl, offres) for cl in (e.get("conditions") or []))
								 for _, e in entrees):
						fautes.append(({pid} | {l for l, _ in entrees}, pid, f"{pid} : le choix « {c.get('id')} » ({nid}) exige {q} réussie, mais le PNJ "
									  f"n'est présent que {q} en cours — choix jamais visible"))
	return fautes


def analyser(payload) -> dict:
	"""Analyse un payload d'import complet — les deux formats acceptés par
	`/admin/import-bulk` (tableau d'objets, ou `{"docs": [...]}`).

	Renvoie `{analyses, ignores, erreurs, avertissements, trouvailles[]}`. `ignores` compte
	les documents sans bloc `dialogue` : la plupart des docs du jeu (items, lieux, espèces)
	n'en ont pas, ce n'est pas une anomalie."""
	if isinstance(payload, dict) and isinstance(payload.get("docs"), list):
		docs = payload["docs"]
	elif isinstance(payload, list):
		docs = payload
	elif isinstance(payload, dict):
		docs = [payload]          # un document seul, collé tel quel
	else:
		return {"analyses": 0, "ignores": 0, "erreurs": 0, "avertissements": 0,
				"trouvailles": [{"doc_id": "?", "niveau": "erreur", "noeud": None,
								 "message": "Format non reconnu : attendu un tableau "
											"d'objets ou {\"docs\": [...]}."}]}

	trouvailles, analyses, ignores = [], 0, 0
	for doc in docs:
		if not isinstance(doc, dict):
			ignores += 1
			continue
		# ⚠️ Un lieu peut n'avoir NI dialogue NI barrière et porter quand même une entrée `pnj`
		# conditionnée — le seuil de la grotte est exactement ce cas. L'omettre reviendrait à
		# ne jamais contrôler la donnée qui peut faire disparaître un gardien.
		if (not (doc.get("dialogue") or {}) and not (doc.get("acces") or {})
				and not acces.conditions_pnj_invalides(doc)
				and not any(isinstance(e, dict) and e.get("conditions")
						for e in (doc.get("pnj") or []))):
			ignores += 1
			continue
		analyses += 1
		trouvailles.extend(analyser_doc(doc))

	# Contrôle CROISÉ lieux × PNJ du lot : un dialogue qui efface son PNJ en pleine scène, un choix
	# jamais visible (`scenes_coupees`). Ne voit que ce que le lot contient.
	for _concernes, pid, message in scenes_coupees([d for d in docs if isinstance(d, dict)]):
		trouvailles.append({"doc_id": pid, "niveau": "erreur", "noeud": None, "message": message})

	return {
		"analyses": analyses,
		"ignores": ignores,
		"erreurs": sum(1 for t in trouvailles if t["niveau"] == "erreur"),
		"avertissements": sum(1 for t in trouvailles if t["niveau"] == "avertissement"),
		"trouvailles": trouvailles,
	}
