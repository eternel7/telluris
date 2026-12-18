# utils/horaires.py
# Boutiques et cycle jour / nuit (logique PURE) — Auteur, 17/12/2026.
#
# La NUIT (`calendrier.periode_effective`), le COMPTOIR d'une boutique ordinaire est CLOS : on
# entre toujours (aucune barrière), mais ni achat, ni vente, ni marchandage, ni commande (devis,
# passer, relancer, annuler ; le RETRAIT reste ouvert, cf. GUICHET DE NUIT). Rien d'autre ne change : stocks, prix, ateliers des
# propriétés, commandes en cours et échanges avec la cité tournent comme avant (rattrapage
# paresseux) ; le tenancier reste là pour une REMISE (course, apport) « à la porte ».
#
# OUVERTS LA NUIT : tavernes et étables (capacités `taverne` / `montures`, catégorie OU tag),
# temples, apothicaires, pègre (Cour des miracles), quais, négociants (on revend toujours son
# butin, Auteur 18/12/2026) — `CATEGORIES_OUVERTES_NUIT`. Tags du
# lieu pour déroger : `ouvert_nuit` (une boutique de nuit), `ferme_nuit` (une taverne qui ferme).
# GUICHET DE NUIT (18/12/2026) : comptoir clos, on CONSULTE encore ses commandes et on RETIRE une
# pièce payée et terminée (`GESTES_GUICHET`, routers/commande.py) — la nuit ferme les nouveaux
# engagements, pas le résultat d'un engagement payé. Devis, passer, relancer, annuler : refusés.
# L'atelier d'une PROPRIÉTÉ suit la même règle par sa catégorie (le propriétaire garde son coffre,
# sa caisse et son personnel, qui ne passent pas par le comptoir).
#
# Image de NUIT : liste EXPLICITE `images_nuit` du lieu (jamais lue dans le dossier), sur une VUE
# du lieu comme l'image d'une fête ; priorité fête > nuit > ordinaire (main.py).

CATEGORIES_OUVERTES_NUIT = frozenset({
	"temple", "temple_portail", "temple_templier", "cathedral", "chapelle_palatine",
	"apothicairerie", "grande_apothicairerie", "cour_des_miracles", "quai", "negociant",
})
# Gestes de commande permis comptoir clos (cf. GUICHET DE NUIT ci-dessus).
GESTES_GUICHET = frozenset({"consulter", "retirer"})
TAG_OUVERT = "ouvert_nuit"
TAG_FERME = "ferme_nuit"
CHAMP_IMAGES_NUIT = "images_nuit"
# Dit par le serveur (refus 403) et par le client : le préfixe 🌙 le distingue d'une erreur.
REFUS = "🌙 Volets clos : le comptoir rouvre au petit matin."

# DIALOGUE « à la porte » (Auteur, 18/12/2026) : la nuit, le PNJ d'une boutique close parle encore
# (courses, escortes, quêtes, renseignement : rien ne s'arrête, aucun délai ne court contre le
# joueur), mais ses choix de COMMERCE (`SERVICES_COMPTOIR`) disparaissent et sont refusés (REFUS).
# Sans réplique de nuit écrite (aucune condition sur `FLAG_DIALOGUE` dans ses docs), sa réplique
# d'ouverture est précédée de `REPLIQUE_PORTE`.
FLAG_DIALOGUE = "boutique_fermee"
SERVICES_COMPTOIR = frozenset({"vente", "rachat"})
REPLIQUE_PORTE = "(Volets clos : on vous répond par le judas.)"
# Services PNJ `vente` (prix fixe) et `rachat` HORS boutique — marché, commanderie, institut… (Auteur, 18/12/2026) :
# la nuit, il suit la règle du comptoir du LIEU (`comptoir_clos`, tags `ouvert_nuit` / `ferme_nuit`
# compris), sans réplique « à la porte » ; posé par routers/pnj comme `FLAG_DIALOGUE`.
FLAG_VENTE_CLOSE = "vente_close"


def choix_de_comptoir(choix: dict | None) -> bool:
	"""Ce choix de dialogue fait-il du commerce (vente / rachat) ?"""
	return ((choix or {}).get("action") or {}).get("service") in SERVICES_COMPTOIR


def choix_clos(choix: dict | None, flags: dict | None) -> bool:
	"""Choix de commerce (vente / rachat) d'une boutique close, ou d'un lieu clos la nuit (flags
	de dialogue posés par routers/pnj)."""
	flags = flags or {}
	return bool(flags.get(FLAG_DIALOGUE) or flags.get(FLAG_VENTE_CLOSE)) and choix_de_comptoir(choix)


def _mentionne_flag(noeud) -> bool:
	if isinstance(noeud, dict):
		return FLAG_DIALOGUE in noeud or any(_mentionne_flag(v) for v in noeud.values())
	if isinstance(noeud, list):
		return any(_mentionne_flag(v) for v in noeud)
	return False


def ecrit_pour_la_nuit(pnj_doc: dict | None) -> bool:
	"""Le dialogue de ce PNJ a-t-il ses propres répliques de boutique close (une condition sur
	`boutique_fermee`, dans l'arbre ou ses services) ? Alors pas de réplique générique."""
	doc = pnj_doc or {}
	return _mentionne_flag(doc.get("dialogue")) or _mentionne_flag(doc.get("services"))


def replique_porte(texte: str, flags: dict | None, pnj_doc: dict | None) -> str:
	"""Réplique d'ouverture, précédée de `REPLIQUE_PORTE` si la boutique est close et que le
	dialogue n'a rien d'écrit pour la nuit."""
	if not (flags or {}).get(FLAG_DIALOGUE) or ecrit_pour_la_nuit(pnj_doc):
		return texte
	return REPLIQUE_PORTE + ("\n\n" + texte if texte else "")


def ouvert_la_nuit(lieu_doc: dict | None) -> bool:
	"""Ce lieu tient-il comptoir la nuit ? Tag `ferme_nuit` > tag `ouvert_nuit` > taverne /
	étable (capacités) > catégorie de garde."""
	from utils import capacites    # recopie pure des prédicats de capacité (aucun cycle d'import)
	tags = (lieu_doc or {}).get("tags") or []
	if TAG_FERME in tags:
		return False
	if TAG_OUVERT in tags:
		return True
	caps = capacites.capacites_de(lieu_doc or {})
	if caps.get("taverne") or caps.get("montures"):
		return True
	return (lieu_doc or {}).get("categorie") in CATEGORIES_OUVERTES_NUIT


def comptoir_clos(lieu_doc: dict | None, periode: str | None) -> bool:
	"""Le comptoir de ce lieu est-il clos à cette période ? Jamais de jour, jamais sans lieu."""
	return periode == "nuit" and bool(lieu_doc) and not ouvert_la_nuit(lieu_doc)


def ferme_la_nuit(lieu_doc: dict | None) -> bool:
	"""Pour la CARTE : la destination est une boutique (aux yeux du joueur) qui ferme la nuit —
	son marqueur se grise quand la nuit tombe (`scripts/cycle.js`)."""
	from utils import transport    # paresseux : tire `marche`
	return bool(lieu_doc) and transport.tient_boutique(lieu_doc) and not ouvert_la_nuit(lieu_doc)


def vue_nuit(lieu_doc: dict | None, periode: str | None, existe_fn) -> dict | None:
	"""Une VUE du lieu dont les images sont ses `images_nuit` SERVABLES, la nuit ; None sinon
	(l'image ordinaire reste). Fichier absent écarté : jamais de 404."""
	if periode != "nuit" or not lieu_doc:
		return None
	vus, fichiers = set(), []
	for f in lieu_doc.get(CHAMP_IMAGES_NUIT) or []:
		if isinstance(f, str) and f and f not in vus and existe_fn(f):
			vus.add(f)
			fichiers.append(f)
	if not fichiers:
		return None
	return dict(lieu_doc, images=fichiers, image=fichiers[0])
