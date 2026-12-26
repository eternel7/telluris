# routers/pnj.py
# Endpoints des PNJ de lieu (dialogues à choix + services) et de l'intro narrative.
# La logique est pure dans utils/pnj.py (et utils/intro.py) ; ici on gère l'interaction :
# résoudre le PNJ présent, naviguer l'arbre, exécuter le service de soin (débit + PV),
# choisir la raison de la fuite. Pattern calqué sur routers/user.py :
# get_selected_character → muter → save_doc is None ⇒ 409.

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Body

from db.config import get_doc, save_doc, find_docs
from models import character_stats
from utils.auth import get_current_user
from utils.characters import (
	get_selected_character, sync_equipment_bonus,
	money_to_cuivre, cuivre_to_purse,
	tirer_poids, carried_weight, charge_max_of, item_ref_id, item_ref_lieu, resolve_item_ref,
	item_ref_weight, credit_character,
	gardien_a_son_poste, lieu_label, victoire_acquise,
)
from utils.marche import (
	ajuster_relation, debit_character, get_relation, relation_value,
	relations_lieux_payload, _lieu_image_route,
)
from utils import pnj
from utils import portraits_pnj
from utils import intro
from utils import traces_vecues
from utils import transport
from utils import offres
from utils import chasse
from utils import quetes
from utils import focalisation
from utils import acces
from utils import donjon
from utils import arene
from utils import recrutement
from utils import montures
from utils import escorte
from utils import secours
from utils import renom
from utils import indicateurs
from utils import apport
from utils import artisans_legende
from utils import contenants
from utils import expedition
from utils import traversee as traversee_util
from utils import portails
from utils import fiche as fiche_util
from utils import sorts as sorts_util
from utils import recherche_personne
from utils import calendrier
from utils.combat import (
	instantiate_monsters, build_monster_snapshot, create_combat_doc,
	resolve_first_turns, finalize_combat,
)
from utils.lieux import get_lieu_links
from routers.user import _derived_from_character, _vitals_payload, _inventory_payload, _effets_arrivee, guide_quitte
from routers.traversee import nom_port as nom_port_traversee

pnj_router = APIRouter()


def _pnj_du_lieu(character: dict, pnj_id: str | None = None) -> tuple[dict, dict, dict]:
	"""(entrée pnj du lieu, doc PNJ, doc lieu) du PNJ auquel on parle au lieu courant ;
	404 sinon. `entree_marchand` fournit le tenancier implicite des magasins (aucun doc
	`lieu:*` marchand ne porte de champ `pnj`).

	Les présences étant CUMULABLES, le client dit à QUI il parle (`pnj_id`) : c'est le seul
	moyen de désigner un interlocuteur parmi plusieurs. Sans lui, on retombe sur le premier
	présent — un client d'avant le cumul continue donc de parler au tenancier."""
	lieu_doc = get_doc(character.get("lieu", ""))
	# ⚠️ Le filtre `conditions` de l'entrée est repassé ICI aussi : `pnj_present` est un champ
	# transitoire PERSISTÉ, et sans lui le PNJ tiré quand sa condition tenait resterait
	# joignable par l'endpoint après qu'elle a cessé de tenir — le bouton disparaît du /play
	# mais la requête, elle, passe encore.
	entree = pnj.entree_pnj_active(
		character, lieu_doc or {}, transport.entree_marchand,
		lambda conds: acces.clauses_remplies(character, conds, get_doc), pnj_id)
	# Voix d'une personne ESCORTÉE (`voix_protege`, utils/escorte) : elle vous suit, on lui parle
	# où que l'on soit — seulement quand le client la désigne, jamais par défaut.
	if not entree and pnj_id:
		entree = next((v for v in escorte.voix_des_proteges(character, get_doc, find_docs)
					   if v["character"] == pnj_id), None)
	# VUE du doc (utils/offres.py) : un PNJ à plusieurs `offres` n'en tient qu'une par service,
	# celle en cours ou celle tirée à l'entrée — tout le reste du router n'en voit qu'une.
	pnj_doc = offres.vue_pnj(get_doc(entree["character"]) if entree else None, character, lieu_doc)
	if not entree or not pnj_doc:
		raise HTTPException(status_code=404, detail="Personne à qui parler ici.")
	return entree, pnj_doc, lieu_doc


def _inscrit_sans_carte_valable(character: dict, cite: str | None) -> bool:
	"""Garde de la carte PERDUE : inscrit à cette cité ET aucune carte qui y vaille au sac. Le
	porteur d'une carte de capitale reconnue y est reçu en membre : rien à remplacer, il
	peut toujours s'inscrire (et faire recopier le rang de la capitale, `chasse.inscrire`)."""
	return (chasse.inscrit_a_la_guilde(character, cite)
			and not recrutement.porte_carte_valable(character, cite, get_doc))


def _lieu_parent_don(don: dict, lieu_doc: dict | None) -> str | None:
	"""`lieu_parent` RÉSOLU de l'exemplaire qu'un don remet, None s'il n'en déclare pas.
	`"auto"` = la cité du lieu, par le MÊME résolveur que les récompenses de transport
	(`transport.items_recompense`) : la carte de Borin et celle d'un don ne divergent pas."""
	if not (don or {}).get("lieu_parent"):
		return None
	refs = transport.items_recompense(
		[{"item": don.get("item"), "lieu_parent": don["lieu_parent"]}], lieu_doc)
	return refs[0].get("lieu_parent") if refs else None


def _contexte(character: dict, pnj_doc: dict, lieu_doc: dict | None = None,
			  entree: dict | None = None) -> dict:
	"""Contexte de dialogue avec la résolution de relation fermée sur la DB (le lieu peut
	ne pas exister → relation neutre sur doc minimal, get_relation ne sauvegarde pas).

	`{pnj}` (le nom sous lequel CE lieu présente son PNJ) est posé pour TOUT dialogue, course
	ou pas : un doc `pnj:marchand_*` est générique, seul le lieu sait comment s'appelle son
	tenancier — un dialogue ne peut donc pas écrire de nom en dur.

	Y ajoute l'état des quêtes de transport du lieu courant : les FLAGS qui rendent
	visibles les choix « une course pour moi ? » / « je vous apporte une livraison », et
	les PLACEHOLDERS d'orientation ({destination}, {direction}, {repere}…) que le donneur
	récite quand on l'interroge sur la destination.

	`transport_en_cours` (course confiée par CE lieu, pas encore livrée) laisse le donneur
	relancer le joueur ; `transport_accompli` (course ÉCRITE `unique` déjà réussie) lui laisse
	saluer un joueur qui a fait ses preuves plutôt que reproposer une mission accomplie."""
	def _rel(lieu_id: str) -> int:
		lieu = get_doc(lieu_id) or {"_id": lieu_id}
		return relation_value(get_relation(character, lieu))

	flags: dict = {}
	placeholders: dict = {"pnj": pnj.nom_effectif(entree or {}, pnj_doc)}
	# Délai de réouverture : posé HORS du bloc `if lieu_doc`, comme {pnj} — il ne dépend que du
	# PNJ. `dialogue_en_attente` est le seul verrou (aucun service n'est refusé en dur) : c'est
	# la donnée qui conditionne ses choix, comme le fait déjà `transport_mefiance`.
	restant = pnj.delai_restant(character, pnj_doc.get("_id"), quetes.now_epoch())
	flags["dialogue_en_attente"] = restant > 0
	if restant > 0:
		# Même unité et même formule que {delai} du transport : des minutes, jamais 0.
		placeholders["attente"] = max(1, restant // 60)
	if lieu_doc:
		offre = transport.offre_courante(character, lieu_doc)
		a_livrer = transport.transport_a_livrer(character, lieu_doc.get("_id"))
		en_cours = transport.course_du_donneur(character, lieu_doc.get("_id"))
		a_rapporter = transport.retour_attendu(character, lieu_doc.get("_id"))
		spec = transport.offre_spec(pnj_doc)
		# ⚠️ `update` et non `flags = {…}` : les drapeaux posés avant ce bloc (le délai de
		# réouverture, qui ne dépend pas du lieu) seraient effacés par une réassignation.
		flags.update({
			"transport_offert": bool(offre),
			"transport_a_livrer": bool(a_livrer),
			# Course livrée dont il reste à rendre compte ici (courses `retour`) : c'est le donneur
			# qui solde. `transport_en_cours` (relance) l'exclut — la marchandise est déjà remise.
			"transport_a_rapporter": bool(a_rapporter),
			"transport_en_cours": bool(en_cours and not en_cours.get("livree_at")),
			"transport_accompli": bool(spec and transport.deja_reussie(character, spec.get("id"))),
			# Le tenancier ne confie rien à un joueur mal vu — ni à celui avec qui il vient de se
			# fâcher (marchandage bloqué) : le choix « une course pour moi ? » devient un REFUS
			# parlé, au lieu de disparaître (silence indiscernable d'un tirage négatif — la
			# sanction serait invisible).
			"transport_mefiance": transport.mefiance(character, lieu_doc, pnj_doc, get_doc,
													 quetes.now_epoch()),
		})
		# Une course déjà confiée se raconte avec les mêmes mots qu'une offre (le snapshot a la
		# même forme) : le donneur peut rappeler la destination et le temps qu'il reste.
		if offre or en_cours:
			placeholders.update(_placeholders_offre(offre or en_cours, lieu_doc))
		elif spec:
			# Une course ÉCRITE se raconte même quand elle n'est plus vivante : le nœud « vétéran »
			# ne s'affiche QU'APRÈS la réussite (l'offre a disparu, la quête est archivée) et doit
			# pouvoir nommer qui a reçu la marchandise. Destination et récompenses sont écrites ;
			# seul le poids d'un colis sans poids écrit est tiré — `rand_fn` figé au minimum pour
			# que le texte reste le MÊME d'un affichage à l'autre.
			apercu = transport.generer_transport_authore(spec, lieu_doc, find_docs, get_doc,
														 rand_fn=lambda: 0.0)
			if apercu:
				placeholders.update(_placeholders_offre(apercu, lieu_doc))
		# ESCORTES : une personne à retrouver puis à ramener vivante. L'offre est toujours
		# ÉCRITE (`services.escorte.offre`) — on n'improvise pas quelqu'un à protéger —, donc
		# n'importe quel PNJ peut en confier une, comme pour une course écrite.
		# ⚠️ Il n'y a pas de flag « à livrer » : la dépose est AUTOMATIQUE, elle se solde en
		# passant la porte du lieu de destination (cf. `escorte.traiter_deplacement`), sans
		# repasser par un dialogue. Le seul geste de dialogue est l'acceptation.
		spec_esc = escorte.offre_spec(pnj_doc)
		# La PROGÉNITURE d'un magasin : le bloc vit sur l'ENTRÉE du lieu (un `pnj:marchand_*`
		# est générique et partagé par plusieurs boutiques), avec repli sur le doc.
		bloc_esc = escorte.progeniture_de(entree, pnj_doc)
		offre_esc = escorte.offre_courante(character, lieu_doc, pnj_doc)
		en_cours_esc = escorte.escorte_du_donneur(character, lieu_doc.get("_id"))
		# Une escorte à DÉPOSER ici, quel qu'en soit le donneur : c'est ainsi que le parent a
		# un mot pour l'enfant que la GUILDE lui ramène — sans quoi il resterait muet pendant
		# toute la mission menée en son nom.
		vers_esc = escorte.escorte_vers(character, lieu_doc.get("_id"))
		flags.update({
			# Un SECOURS (utils/secours.py) a ses propres flags : le texte écrit d'une escorte
			# (« un enfant qui n'est pas rentré ») ne doit jamais présenter des aventuriers.
			"escorte_offerte": bool(offre_esc) and not secours.est_secours(offre_esc),
			"escorte_en_cours": bool(en_cours_esc) and not secours.est_secours(en_cours_esc),
			"secours_offert": secours.est_secours(offre_esc),
			"secours_en_cours": secours.est_secours(en_cours_esc),
			# Escorte d'influence : son donneur est une personnalité, ce n'est l'enfant de personne ici.
			"escorte_progeniture_en_cours": bool(vers_esc) and not vers_esc.get("influence") and vers_esc.get("giver") != lieu_doc.get("_id"),
			"escorte_accomplie": bool(
				(spec_esc and escorte.deja_reussie(character, spec_esc.get("id")))
				or (bloc_esc and escorte.progeniture_accomplie(character, lieu_doc.get("_id"), bloc_esc))
			),
			# Le tenancier ne parle pas de sa famille à un inconnu : refus PARLÉ, miroir exact
			# de `transport_mefiance`. Sans lui le choix disparaîtrait sans un mot, et le
			# joueur n'apprendrait jamais qu'il lui faut d'abord gagner cette confiance.
			"escorte_mefiance": escorte.mefiance(character, lieu_doc, entree, pnj_doc, get_doc,
												 quetes.now_epoch()),
			# Le donneur ne confie pas sa mission à un inconnu : le refus est PARLÉ, sinon le
			# choix disparaîtrait sans un mot — indiscernable d'un « rien à proposer », et le
			# joueur n'apprendrait jamais ce qu'on attend de lui (miroir de `transport_mefiance`).
			"escorte_rang_insuffisant": escorte.rang_insuffisant(character, pnj_doc),
		})
		# Le rang EXIGÉ est un placeholder à part de `{rang}` (le rang COURANT, posé par le
		# seul comptoir de guilde) : ce sont deux valeurs, et les confondre ferait dire au
		# donneur l'inverse de ce qu'il veut dire.
		rang_esc = escorte.rang_requis(spec_esc) or escorte.rang_requis(escorte.recherche_spec(pnj_doc))
		if rang_esc:
			placeholders["rang_requis"] = rang_esc.get("rang", "")
		if offre_esc or en_cours_esc or vers_esc:
			placeholders.update(_placeholders_escorte(offre_esc or en_cours_esc or vers_esc, lieu_doc))
		elif spec_esc:
			# Une escorte écrite se raconte même quand elle n'est plus vivante : le nœud de
			# remerciement ne s'affiche QU'APRÈS la réussite (l'offre a disparu, la quête est
			# archivée) et doit encore pouvoir nommer la personne et la destination. Rien n'y
			# est tiré au sort SAUF la case du rendez-vous, sans effet sur ces placeholders.
			# ⚠️ AUCUN aperçu pour la progéniture ni pour le registre de guilde : `_contexte`
			# est rappelé à CHAQUE rendu de nœud, et rejouer `familles_de_la_cite` y coûterait
			# un `find_docs` plus une lecture par boutique à chaque clic. Ces sources tirent au
			# sort, donc un aperçu mentirait de toute façon sur l'enfant réellement engagé.
			apercu = escorte.generer_escorte_authoree(spec_esc, lieu_doc, find_docs, get_doc)
			if apercu:
				placeholders.update(_placeholders_escorte(apercu, lieu_doc))
		# Épreuves de RANG de guilde (comptoir seulement) : flags qui montrent les choix
		# « une épreuve pour moi ? » / « c'est fait » et placeholders ({espece}/{lieu}/{rang}/
		# {rang_vise}) que le maître d'armes récite. Le rang est propre à la CITÉ (lieu_parent).
		# ⚠️ `rang_max` = « CE COMPTOIR a atteint son plafond » (`rang_max` de son doc lieu, défaut
		# `RANG_GUILDE_MAX_DEFAUT`), et NON « sommet de l'échelle » : une guilde s'arrête à ce que
		# son bestiaire justifie, et son nœud dit bien « ce que cette guilde peut t'offrir ».
		if chasse.est_comptoir(lieu_doc):
			cite = lieu_doc.get("lieu_parent")
			rang_courant = chasse.rang_de(character, cite)
			offre_rang = chasse.offre_rang_courante(character, lieu_doc)
			a_rapporter = chasse.rang_a_rapporter(character, cite)
			flags["rang_offert"] = bool(offre_rang)
			flags["rang_a_rapporter"] = bool(a_rapporter)
			flags["rang_max"] = chasse.rang_plafond_atteint(rang_courant, lieu_doc)
			placeholders["rang"] = rang_courant
			if offre_rang or a_rapporter:
				placeholders.update(_placeholders_rang(offre_rang or a_rapporter, rang_courant))
		# Épreuve d'APPORT (`services.rang.apport`) : un rang obtenu en REMETTANT un objet, sans
		# chasse. Deux flags, parce qu'il y a deux gestes : le PNJ dit ce qu'il veut
		# (`rang_apport_offert`), puis le reçoit (`rang_apport_possible` = l'un des objets est porté
		# par le joueur ou un de ses porteurs). Les porteurs ne sont lus qu'au cran concerné.
		spec_apport = chasse.apport_spec(pnj_doc)
		if spec_apport:
			cite_apport = lieu_doc.get("lieu_parent")
			ouvert = chasse.apport_offert(character, cite_apport, spec_apport)
			flags["rang_apport_offert"] = ouvert
			flags["rang_apport_possible"] = ouvert and chasse.sac_avec_apport(
				_sacs_remise(character, recrutement.porteurs_effectifs(character, get_doc)),
				spec_apport) is not None
			rec_apport = spec_apport.get("recompenses") or {}
			# `setdefault` : une épreuve de CHASSE offerte ou en cours garde ses propres valeurs.
			placeholders.setdefault("rang", chasse.rang_de(character, cite_apport))
			placeholders.setdefault("rang_vise", spec_apport["rang_vise"])
			placeholders.setdefault("xp", rec_apport.get("xp", 0))
			placeholders.setdefault("prime", rec_apport.get("cuivre", 0))
		# Collectionneur (`services.rachat`) : le choix de vente ne s'affiche que si le groupe
		# porte au moins une pièce recherchée.
		if (pnj_doc.get("services") or {}).get("rachat"):
			flags["rachat_possible"] = pnj.rachat_possible(
				pnj_doc, _sacs_remise(character, recrutement.porteurs_effectifs(character, get_doc)),
				item_ref_id)
		# Don UNIQUE (la carte de guilde remise à l'inscription) : le choix se masque tant que
		# l'exemplaire est dans le sac, et revient s'il est perdu.
		don_conf = (pnj_doc.get("services") or {}).get("don") or {}
		cite_don = _lieu_parent_don(don_conf, lieu_doc)
		flags["don_recu"] = bool(
			don_conf.get("unique") and don_conf.get("item")
			and pnj.don_deja_recu(character, don_conf["item"], cite_don,
								  item_ref_id, item_ref_lieu,
								  # TOUT le groupe, comme la porte et le tableau de recrues.
								  recrutement.porteurs_effectifs(character, get_doc)))
		# Don `une_fois` : le REGISTRE du personnage, pas son sac (`pnj.don_deja_fait`).
		if don_conf.get("une_fois") and don_conf.get("item"):
			flags["don_recu"] = pnj.don_deja_fait(character, pnj_doc.get("_id"))
		# Carte PERDUE par un inscrit : le choix « j'ai perdu ma carte » remplace l'inscription.
		# `{rang}` = celui du registre, que la nouvelle carte porte à l'identique.
		flags["don_a_remplacer"] = pnj.don_a_remplacer(
			character, don_conf, cite_don, flags["don_recu"], _inscrit_sans_carte_valable)
		if flags["don_a_remplacer"]:
			placeholders.setdefault("rang", chasse.rang_de(character, cite_don))
		# Commissions d'éradication (maître de guilde) : `services.commission.donjon` (ou
		# `donjons`, liste — `donjon.donjons_du_service`) est le SEUL lien PNJ → donjon. L'offre est REBÂTIE à chaque affichage (pas de champ
		# transitoire `*_offert`, cf. `donjon.offre_commission_pour`) → les placeholders
		# {espece}/{lieu}/{xp} viennent de l'offre courante, ou de la commission en cours
		# quand il n'y a plus rien à proposer (c'est elle que le PNJ relance ou solde).
		commission_conf = (pnj_doc.get("services") or {}).get("commission") or {}
		donjon_docs = donjon.donjons_du_service(commission_conf, get_doc)
		if donjon_docs:
			en_cours = donjon.commission_active(character)
			a_solder = donjon.commission_a_rapporter(character)
			offre_com = donjon.offre_commission_parmi(
				character, lieu_doc, donjon_docs, get_doc, find_docs)
			flags["commission_offerte"] = bool(offre_com)
			flags["commission_a_rapporter"] = bool(a_solder)
			# « en cours » exclut « à rapporter » : l'élite abattue, ce n'est plus une relance
			# qu'il faut proposer mais un rapport à rendre (miroir de `transport_en_cours`).
			flags["commission_en_cours"] = bool(en_cours and not a_solder)
			if offre_com or en_cours:
				placeholders.update(_placeholders_commission(offre_com or en_cours))
		# Accès conditionné à un lieu (PNJ gardien) : `services.acces.lieu` est le SEUL
		# lien PNJ → lieu gardé (aucun find_docs, aucun id en dur ici). `{portail}` = le
		# label du lieu gardé, pour que George puisse le nommer sans le citer en dur.
		acces_conf = (pnj_doc.get("services") or {}).get("acces") or {}
		lieu_garde = get_doc(acces_conf["lieu"]) if acces_conf.get("lieu") else None
		if lieu_garde:
			deja = acces.laissez_passer_valide(character, lieu_garde)
			ok, _raison = acces.acces_autorise(character, lieu_garde, get_doc)
			# Mission REMPLIE mais pas encore rapportée : la barrière vient de se refermer
			# (`objectif_atteint: false` côté condition), et le gardien doit pouvoir le dire
			# AUTREMENT qu'en récitant son refus générique — le joueur a fait le travail, lui
			# répondre « pas de commission, pas de descente » serait absurde.
			q_finie = donjon.commission_active_pour_lieu(character, lieu_garde["_id"])
			accompli = bool(q_finie and quetes.objectif_atteint(character, q_finie))
			flags["acces_ouvrable"] = ok and not deja
			flags["acces_accompli"] = accompli
			# ⚠️ `acces_refuse` EXCLUT le cas accompli, sinon les deux choix s'afficheraient
			# ensemble (le refus ET les félicitations).
			flags["acces_refuse"] = not ok and not accompli
			flags["acces_ouvert"] = deja
			# La menace derrière la porte est-elle éliminée ? Reste vrai APRÈS le rapport,
			# contrairement à `acces_accompli` — c'est l'état du LIEU, pas celui de la quête :
			# le gardien peut ainsi parler du monde qui a changé (les mineurs descendent
			# enfin) même une fois la commission archivée.
			# ⚠️ DEUX flags complémentaires, et non un seul : `condition_ok` n'a pas de
			# négation (une condition doit être VRAIE pour afficher son choix), donc « la
			# menace court toujours » a besoin de son propre flag pour porter la variante
			# inverse du même dialogue.
			libere = donjon.donjon_purge(character, lieu_garde["_id"], lieu_garde)
			flags["acces_libere"] = libere
			flags["acces_menace"] = not libere
			# Salle à `reinfestation` reprise par une nouvelle commission : la menace est REVENUE
			# (sous-cas de `acces_menace`) — le gardien dit « ça remonte » plutôt que de réciter
			# l'attente des premiers jours.
			flags["acces_reinfeste"] = donjon.donjon_reinfeste(character, lieu_garde)
			# Le gardien a DÉJÀ été vaincu (salle gardée) : il s'en souvient — c'est ce qui ouvre
			# son dialogue sur le nœud du retour (`dialogue.departs`), revanche facultative.
			flags["acces_vaincu"] = victoire_acquise(character, lieu_garde["_id"])
			# Vaincu et PAS ENCORE revenu à son poste : il est à terre, dans la visite de sa défaite.
			flags["acces_a_terre"] = (flags["acces_vaincu"]
									  and not gardien_a_son_poste(character, lieu_garde["_id"]))
			placeholders["portail"] = lieu_label(lieu_garde)
	# Quête d'APPORT (`services.apport`, utils/apport.py) : l'offre écrite, sa remise (par le
	# donneur ou un autre PNJ du même lieu). `setdefault` : {xp}/{prime}/{objet} d'un autre
	# service déjà posé gardent leur valeur.
	if lieu_doc and (pnj_doc.get("services") or {}).get("apport"):
		flags.update(apport.etat(character, pnj_doc, lieu_doc.get("_id"),
								 _sacs_remise(character, recrutement.porteurs_effectifs(character, get_doc))[1:]))
		for cle, val in apport.placeholders(character, pnj_doc, lieu_doc.get("_id"),
											_nom_item).items():
			placeholders.setdefault(cle, val)
	# Les quêtes MENÉES À BIEN et celles EN COURS, pour les conditions `quete_reussie` et
	# `quete_active` : elles visent une quête NOMMÉE, donc n'importe quel PNJ peut réagir à ce
	# qu'un autre a confié ou fait accomplir. Aucune lecture DB — `quetes_terminees` et
	# `quetes_actives` vivent sur le doc personnage, déjà chargé.
	# TRAVERSÉE : le capitaine annonce le port d'arrivée, le nombre de passagers et le prix
	# du passage pour CE groupe — recalculés à chaque rendu (une recrue de plus change le prix).
	if (pnj_doc.get("services") or {}).get("traversee"):
		offre_tr = _offre_traversee(character, pnj_doc, lieu_doc)
		if offre_tr:
			placeholders.update(offre_tr["placeholders"])
	# PORTAIL DE NOTRE-DAME : le tableau des seuils de la tranche courante (utils/portails.py).
	# {fermeture} = le temps avant que la tranche ne tourne ; {seuils_suivants} = ceux qu'elle
	# annonce ; `cristal_jaune_porte` dit si le joueur a de quoi payer le passage.
	# Tableau FIXE (`fixe`, Chapelle Palatine) : toutes les portes de l'ancrage, toujours
	# ouvertes, sans {fermeture} ni {seuils_suivants} ; sans `cout`, le passage est gratuit.
	if (pnj_doc.get("services") or {}).get("portail"):
		conf_p = pnj_doc["services"]["portail"]
		now = quetes.now_epoch()
		fixe = bool(conf_p.get("fixe"))
		arrivees = _arrivees_portail(conf_p)
		ouverts = arrivees if fixe else portails.seuils_ouverts(arrivees, conf_p.get("ancrage"), now)
		cout = conf_p.get("cout") or {}
		flags["cristal_jaune_porte"] = not cout.get("item") or quetes.compter_sacs(
			_sacs_portail(character), cout["item"]) >= int(cout.get("quantite", 1) or 1)
		flags["seuils_ouverts"] = bool(ouverts) or bool(_portes_de_l_ancrage(character, conf_p))
		# Dit par Aénor en temps du MONDE, sans chiffre (le compte à rebours réel reste aux boutons).
		placeholders["fermeture"] = (portails.texte_duree_monde(ouverts[0]["ferme_dans_s"])
									 if ouverts and not fixe else "—")
		placeholders["seuils_suivants"] = "—" if fixe else ", ".join(
			_labels_arrivees(portails.seuils_suivants(arrivees, conf_p.get("ancrage"), now))) or "—"
		# Dit dans la phrase (« coûte un cristal de mana jaune ») : sans la majuscule du nom.
		if cout.get("item"):
			nom_cout = _nom_item(cout["item"])
			placeholders["cristal"] = nom_cout[:1].lower() + nom_cout[1:]
	# ARÈNE rejouable (`services.arene`, utils/arene.py) : rang, combat du jour, grands jeux.
	conf_a = (pnj_doc.get("services") or {}).get("arene") or {}
	arene_doc = get_doc(conf_a["arene"]) if conf_a.get("arene") else None
	if arene_doc:
		flags_a, dits_a = arene.etat_dialogue(character, arene_doc, calendrier.events_du_monde(find_docs),
											  quetes.now_epoch(), calendrier.events_forces(character))
		flags.update(flags_a)
		placeholders.update(dits_a)
	# ENSEIGNEMENT d'un MAÎTRE (`services.enseignement.sort`) : ce que le maître peut
	# transmettre à CE personnage — l'épreuve, elle, est une condition `quete_reussie` écrite.
	conf_e = (pnj_doc.get("services") or {}).get("enseignement")
	if conf_e:
		sort_e = sorts_util.normaliser_sort(get_doc(conf_e.get("sort")))
		flags.update(sorts_util.etat_enseignement(character, sort_e, get_doc("rules:vocations")))
		placeholders["sort"] = (sort_e or {}).get("nom", "—")
		placeholders["cout"] = sorts_util.cout_apprentissage(sort_e) if sort_e else 0
	# Condition `commission_donjon` : le donjon de la commission EN COURS, pour TOUT PNJ (Borin
	# indique le temple-portail pendant une commission de la mine). Une lecture `find_docs`
	# seulement quand une commission court.
	com = donjon.commission_active(character)
	don_com = donjon.donjon_de_lieu((com or {}).get("objectif", {}).get("lieu"), find_docs) if com else None
	# Condition `event` : état de chaque événement des cités à cet instant (calculé, rien de
	# stocké ; forçage du banc 🧪 pour le seul personnage de test).
	now_ev = quetes.now_epoch()
	events_monde = calendrier.events_du_monde(find_docs)
	# Service `evenements` (aubergistes, réceptionnistes, crieurs) : ce que le PNJ dit des
	# fêtes de SA cité — en cours ou dans l'horizon `EVENT_HORIZON_JOURS`. Cité = celle du lieu
	# où il se tient (ancêtres par `lieu_parent`), ou `services.evenements.cite`.
	# Réplique de RECONNAISSANCE : le personnage porte un souvenir d'une fête de la cité où se
	# tient ce PNJ (sac ou équipement, `calendrier.bonus_relation_souvenir`). Un flag, comme
	# `cristal_jaune_porte` : aucun opérateur de condition nouveau.
	_refs_portees = list(character.get("inventaire") or []) + [
		v for v in (character.get("slots") or {}).values() if v]
	flags["souvenir_porte"] = any(
		calendrier.bonus_relation_souvenir(_refs_portees, c, get_doc)
		for c in [(lieu_doc or {}).get("_id")] + calendrier.ancetres(lieu_doc, get_doc) if c)
	conf_ev = (pnj_doc.get("services") or {}).get("evenements")
	if conf_ev is not None:
		cites_ev = {conf_ev.get("cite")} if isinstance(conf_ev, dict) and conf_ev.get("cite") else (
			set(calendrier.ancetres(lieu_doc, get_doc)) | {(lieu_doc or {}).get("_id")})
		prochains = calendrier.prochains_events(events_monde, now_ev, cites=cites_ev)
		flags["evenements_a_venir"] = bool(prochains)
		flags["evenements_en_cours"] = any(p["en_cours"] for p in prochains)
		placeholders["evenements"] = calendrier.texte_evenements(prochains, now_ev) or "—"
	# Cycle jour / nuit (`calendrier.etat_journee`) : condition `periode` et placeholders
	# {periode} / {moment} — jamais d'heure chiffrée dans la bouche d'un PNJ. Forçage du banc 🧪.
	periode_ici = calendrier.periode_effective(character, now_ev)
	placeholders.setdefault("periode", periode_ici)
	# Comptoir clos la nuit (utils/horaires.py) : flag pour des répliques « à la porte ».
	from utils import horaires
	flags["boutique_fermee"] = periode_ici == "nuit" and horaires.ferme_la_nuit(lieu_doc)
	# Services `vente` / `rachat` hors boutique (marché, commanderie…) : clos avec le comptoir du lieu.
	flags[horaires.FLAG_VENTE_CLOSE] = horaires.comptoir_clos(lieu_doc, periode_ici)
	placeholders.setdefault("moment", calendrier.moment_effectif(character, now_ev))
	contexte = pnj.contexte_dialogue(character, pnj_doc, _rel, flags, placeholders,
									 quetes.quetes_reussies(character),
									 quetes.quetes_actives_ids(character),
									 {don_com["_id"]} if don_com and don_com.get("_id") else None,
									 calendrier.etats_events(events_monde, now_ev,
															 calendrier.events_forces(character)),
									 periode_ici,
									 quetes.quetes_echouees(character),
									 quetes.quetes_en_retard(character),
									 renom.renoms(character) if pnj.cite_un_renom(pnj_doc) else None,
									 lambda clause: acces.clauses_remplies(character, [clause], get_doc))
	# Horloge des jets de caractéristique (`retenter_apres`, `pnj.jet_acquis`).
	contexte["now"] = quetes.now_epoch()
	return contexte


def marque_pnj(character: dict, pnj_doc: dict, lieu_doc: dict | None = None,
			   entree: dict | None = None) -> str | None:
	"""Marque « ! » / « ? » du bouton 🗣 : la plus forte marque des choix VISIBLES du nœud
	par lequel ce PNJ ouvrirait maintenant (`noeud_depart_effectif`, donc `noeud_attente`
	tant qu'un `delai_min` court → aucun badge).

	⚠️ RIGOUREUSEMENT LECTURE SEULE. Le GET dialogue, lui, applique les effets du nœud de
	départ (`_appliquer_effets_noeud(..., armer=False)`) ; ce chemin-ci ne doit ni armer un
	`delai_min`, ni verser une récompense `relation` — sinon le simple affichage de `/play`
	consommerait la récompense UNIQUE d'un nœud que le joueur n'a jamais vu.

	⚠️ Helper de ROUTER partagé avec `main.py`, en tension assumée avec la convention §2
	(« un helper partagé vit dans `utils/` ») : `_contexte` fait ~190 lignes et dépend de
	`get_doc`/`find_docs` + transport/escorte/chasse/donjon/acces — le déplacer serait un
	refactor sans rapport. Précédent dans le même fichier : `main.py` importe déjà
	`_actor_character_id` de `routers.combat`."""
	if not character_stats.INDICATEURS_ACTIFS or not pnj_doc:
		return None
	contexte = _contexte(character, pnj_doc, lieu_doc, entree)
	depart = pnj.noeud_depart_effectif(
		pnj_doc, pnj.delai_restant(character, pnj_doc.get("_id"), quetes.now_epoch()),
		contexte)
	return pnj.marque_noeud(pnj_doc, depart, contexte)


def pnjs_presents_resync(character: dict) -> dict:
	"""Lignes 🗣 de /play recalculées SANS recharger la page, après un changement d'état qui
	peut jouer sur les `conditions` d'une entrée ou d'un choix (énigme résolue, …) :
	`pnjs_ici` (ids dont la ligne est visible — client `_majPnjsIci`) et `pnj_marques`
	({pnj_id: "!"|"?"|None} — client `_majPnjMarques`), `pnjs_noms` ({pnj_id: nom} des présents,
	toutes cases — client `_ajouterLignesPnj`). Mêmes calculs que le rendu de /play (main.py), en
	LECTURE SEULE : aucun tirage, ni d'offre ni de présence (convention 6). Seule exception, faite
	AVANT par l'appelant : la résolution d'une énigme (`pnj.tirage_appoint_enigme`)."""
	lieu_doc = get_doc(character.get("lieu", "")) or {}
	conds = lambda c: acces.clauses_remplies(character, c, get_doc)
	ici = [e.get("character") for e in pnj.entrees_pnj_actives(
		character, lieu_doc, transport.entree_marchand, conds)]
	marques, noms = {}, {}
	for e in pnj.entrees_pnj_actives(character, lieu_doc, transport.entree_marchand, conds,
									 toutes_cases=True):
		d = offres.vue_pnj(get_doc(e.get("character")), character, lieu_doc)
		# Nom de chaque présent : le client CRÉE la ligne 🗣 d'un PNJ que /play n'a pas rendu
		# (tiré après coup, `pnj.tirage_appoint_enigme`) — client `_majPnjsIci`.
		noms[e["character"]] = pnj.nom_effectif(e, d)
		if d:
			marques[e["character"]] = marque_pnj(character, d, lieu_doc, e)
	# Voix des personnes escortées : une escorte acceptée dans ce dialogue fait paraître la
	# sienne, une dépose la retire (client `_majVoixProteges`).
	voix = escorte.voix_payload(escorte.voix_des_proteges(character, get_doc, find_docs))
	return {"pnjs_ici": ici, "pnj_marques": marques, "pnjs_noms": noms, "voix_proteges": voix}


def _lien_vers(current_user: dict, lieu_courant: str, destination: str) -> str | None:
	"""`_id` du doc `connection` reliant le lieu COURANT à `destination`, ou None s'il n'y en a
	pas — c'est ce que le hook `deplacer` d'un choix de dialogue rend au client.

	⚠️ On ne déplace PAS le personnage ici. Le client rappelle `moveTo(link_id)`, donc l'unique
	endpoint de déplacement (`/api/move_character`), qui porte une quinzaine d'effets de bord
	(quêtes `visite`, focalisation, XP de découverte, sol transitoire, événement de zone,
	conclusion d'intro, courses échues, régén de tour…). Les recopier ici garantirait la
	divergence ; et la garde 403 de `move_character` reste la seule autorité sur le passage —
	un `deplacer` mal placé dans un dialogue ne peut donc pas forcer une porte fermée.

	`filtrer_acces=False` : la barrière est revérifiée par le déplaceur, et au moment où l'on
	résout ce lien le laissez-passer vient peut-être tout juste d'être posé."""
	if not destination or destination == lieu_courant:
		return None
	for link in (get_lieu_links(current_user, filtrer_acces=False) or []):
		if any(n.get("lieu") == destination for n in link.get("nodes", [])):
			return link.get("_id")
	return None


def _verser_relation_noeud(character: dict, pnj_doc: dict, lieu_doc: dict | None,
						   noeud_id: str) -> dict | None:
	"""Marque (SANS créditer) la récompense de relation portée par le nœud qu'on s'apprête à
	rendre. Renvoie `{lieu_id, delta}`, ou None s'il n'y en a pas / si elle a déjà été versée.

	⚠️ Le marqueur est posé AVANT le crédit, et l'appelant n'encaisse que si le character a été
	sauvegardé : un conflit coûte au pire une récompense non versée, jamais une récompense
	versée deux fois."""
	recompense = pnj.recompense_relation_de(pnj_doc, noeud_id)
	if not recompense or pnj.relation_deja_versee(character, recompense["cle"]):
		return None
	# `lieu` absent = le lieu où l'on parle : c'est le cas courant, et c'est ce qui rend le
	# bloc réutilisable tel quel dans le dialogue d'un autre PNJ.
	lieu_id = recompense["lieu"] or (lieu_doc or {}).get("_id")
	if not lieu_id:
		return None
	pnj.marquer_relation_versee(character, recompense["cle"], quetes.now_epoch())
	return {"lieu_id": lieu_id, "delta": recompense["delta"]}


def _crediter_relation(character: dict, gain: dict, reponse: dict) -> None:
	"""Applique le delta au doc `relation` visé et publie de quoi rafraîchir l'onglet 🤝.
	Le doc `relation` est ANNEXE (hors character) : sauvé ici, best-effort, comme dans
	`transport.reussir_transport`.

	⚠️ `relations_lieux_payload` relit TOUS les docs relation et un doc lieu complet par lieu
	connu : il n'est calculé que quand une relation a réellement bougé (cf. le même arbitrage
	dans les endpoints du marchand)."""
	lieu = get_doc(gain["lieu_id"]) or {"_id": gain["lieu_id"]}
	relation = get_relation(character, lieu)
	valeur = ajuster_relation(relation, gain["delta"])
	save_doc(relation)
	reponse["relation_gain"] = {
		"lieu": gain["lieu_id"],
		"nom": lieu_label(lieu),
		"delta": gain["delta"],
		"valeur": valeur,
	}
	reponse["relations_lieux"] = relations_lieux_payload(character)


def _appliquer_effets_noeud(character: dict, pnj_doc: dict, lieu_doc: dict | None,
							noeud_id: str, reponse: dict, armer: bool) -> bool:
	"""Effets de bord du RENDU d'un nœud, dans l'ordre : verser sa récompense de relation,
	LEVER celles qu'il rouvre (`relation_reinit`), puis armer son délai de réouverture.
	Renvoie True si le contexte doit être reconstruit avant de rendre le nœud.

	⚠️ Verser d'abord, lever ensuite : un nœud peut ainsi récompenser ET se rouvrir lui-même.
	⚠️ `armer=False` au GET — un `delai_min` porté par le nœud de départ verrouillerait le PNJ
	dès la première ouverture (cf. utils/pnj, section Délai de réouverture). La RÉCOMPENSE, elle,
	s'applique des deux côtés : c'est le seul moyen qu'un nœud d'accueil paie la première visite,
	et le garde d'unicité rend les ouvertures suivantes inertes.
	⚠️ Le character est ANNEXE ici (un service vient peut-être de le sauver et c'est lui qui
	portait l'autorité) : sauvegarde best-effort, jamais de 409. La levée, elle, est MUETTE —
	aucun payload, aucun toast : le joueur n'a pas à savoir qu'un compteur s'est rouvert."""
	gain = _verser_relation_noeud(character, pnj_doc, lieu_doc, noeud_id)
	oublie = pnj.oublier_relations_versees(
		character, pnj.relations_a_reinitialiser(pnj_doc, noeud_id))
	armee = pnj.armer_delai(character, pnj_doc.get("_id"), pnj_doc, noeud_id,
						   quetes.now_epoch()) if armer else None
	if not (gain or oublie or armee):
		return False
	if save_doc(character) is not None and gain:
		_crediter_relation(character, gain, reponse)
	return bool(gain or armee)


def _nom_item(item_id: str) -> str:
	"""Nom affichable d'un item (repli : la fin de son id)."""
	return (get_doc(item_id) or {}).get("nom") or (item_id or "").split(":", 1)[-1]


def _resoudre_apport(character: dict, pnj_doc: dict, lieu_doc: dict, op: str,
					 reponse: dict) -> tuple[str | None, dict]:
	"""Service `apport` (utils/apport.py) : renvoie (nœud de résultat, placeholders).

	`accepter` : la quête `collect` est posée dans les actives (nœud `accepte`).
	`remettre` : les pièces portées sont déposées jusqu'au reste à faire. Incomplète → nœud
	             `partiel` ; complète → récompenses (XP partagée avec la compagnie, cuivre),
	             archivage réussi, réputation du donneur (+1), nœud `remis`."""
	noeuds = ((pnj_doc.get("services") or {}).get("apport") or {}).get("noeuds") or {}
	lieu_id = (lieu_doc or {}).get("_id")

	if op == "accepter":
		q = apport.accepter(character, pnj_doc, lieu_id, get_doc)
		if not q:
			raise HTTPException(status_code=422, detail="Rien à vous confier ici.")
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		reponse["apport"] = {"accepte": q.get("titre", "—")}
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		return noeuds.get("accepte"), apport.placeholders(character, pnj_doc, lieu_id, _nom_item)

	if op == "remettre":
		# ⚠️ Groupe chargé AVANT la récompense et repassé : mêmes dicts que ceux qu'on sauve —
		# et que ceux dont les sacs fournissent les pièces (compagnons puis montures).
		groupe = recrutement.groupe_effectif(character, get_doc)
		sacs = _sacs_remise(character, groupe + montures.montures_porteuses(character, get_doc))
		q, n, complete, touches = apport.remettre(character, pnj_doc, lieu_id, sacs[1:])
		if not q or n <= 0:
			raise HTTPException(status_code=422, detail="Vous n'avez rien de ce qui est demandé.")
		touches = _reporter_remise(character, sacs, touches)
		dits = apport.placeholders(character, pnj_doc, lieu_id, _nom_item)
		recap = recu = None
		if complete:
			recap = quetes.appliquer_recompenses(character, q, compagnons=groupe)
			focalisation.effacer_si_quete(character, q.get("id"))
			apport.archiver(character, q, quetes.now_epoch())
			# Récompense `compagnon` (le Bagage) : son doc AVANT le personnage, comme à l'étable —
			# un orphelin est ignoré, un index vers le vide ne l'est pas.
			espece_id = (q.get("recompenses") or {}).get("compagnon")
			if espece_id:
				recu = montures.recevoir_compagnon(character, get_doc(espece_id), get_doc)
			if recu and save_doc(recu) is None:
				raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		_sauver_porteurs(touches)
		reponse["inventaire_payload"] = _inventory_payload(character)
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		if not complete:
			reponse["apport"] = {"depose": n, "reste": dits.get("reste", 0), "objet": dits.get("objet")}
			return noeuds.get("partiel"), dits
		# Annexes APRÈS le save autoritatif (la quête a quitté les actives : pas de double paie).
		_sauver_compagnie(recap)
		relation_gain = quetes.recompenser_donneur(character, lieu_doc, get_doc, save_doc)
		reponse["apport"] = {
			"remis": True,
			"titre": q.get("titre", "—"),
			"xp": recap["xp"].get("xp_gain", 0),
			"niveau_up": recap["xp"].get("niveau_up", False),
			"xp_compagnie": _xp_compagnie(recap),
		}
		if q.get("id") in artisans_legende.epreuves(lieu_doc):
			reponse["apport"]["ouvre_comptoir"] = True
		if recu:
			reponse["apport"]["compagnon"] = recu.get("nom")
			reponse["groupe_visible"] = True
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
		reponse["vitals"] = _vitals_payload(character)
		if relation_gain is not None:
			reponse["relations_lieux"] = relations_lieux_payload(character)
		return noeuds.get("remis"), dict(dits, reste=0)

	raise HTTPException(status_code=422, detail="Action d'apport inconnue.")


def _sauver_compagnie(recap: dict) -> None:
	"""Persiste les docs `aventurier:*` que `quetes.appliquer_recompenses` a crédités de la
	MÊME XP que le principal (compagnons ENGAGÉS DURABLEMENT seulement).

	⚠️ À appeler APRÈS le `save_doc(character)` autoritatif, jamais avant : le turn-in est
	alors acquis (la quête a quitté `quetes_actives`), donc un 409 rejoué ne peut plus les
	payer deux fois. Best-effort, comme les docs `relation`/`lieu` — un échec ici ne coûte
	que l'XP d'un compagnon, pas la quête du joueur."""
	for av in (recap or {}).get("compagnie") or []:
		save_doc(av)


def _xp_compagnie(recap: dict) -> dict | None:
	"""Mention client de l'XP partagée (None = rien à annoncer). Source unique commune aux
	trois services qui soldent une quête : transport, rang, commission."""
	return recrutement.xp_compagnie_payload(
		(recap or {}).get("compagnie") or [],
		((recap or {}).get("xp") or {}).get("xp_gain", 0),
	)


def _sacs_remise(character: dict, porteurs: list) -> list:
	"""Sacs d'une REMISE de quête : le principal EN TÊTE, ses porteurs, puis les contenants
	ouverts de tous — porteurs de plus, comme un compagnon (utils/contenants.py)."""
	return contenants.avec_contenants([character] + list(porteurs or []), get_doc, quetes.now_epoch())


def _reporter_remise(character: dict, sacs: list, touches: list) -> list:
	"""Après une remise : réécrit le contenu des contenants sur leur référence, et renvoie les
	docs RÉELS à persister (hors principal). ⚠️ AVANT le `save_doc(character)` autoritatif :
	un contenant du principal voyage sur son doc."""
	contenants.reporter(sacs)
	return contenants.porteurs_reels(touches, exclure=character)


def _sauver_porteurs(touches: list) -> None:
	"""Persiste les sacs des porteurs (compagnons, montures) vidés par une remise d'objets de
	quête. ⚠️ APRÈS le save autoritatif du personnage, best-effort (la quête est acquise) ;
	un même dict ressauvé ensuite par `_sauver_compagnie` porte déjà son `_rev` neuf."""
	for p in touches or []:
		save_doc(p)


def _cloturer_contrats(character: dict, lieu_doc: dict, compagnons: list | None = None) -> list:
	"""Fin des contrats d'UNE MISSION quand la quête est rendue DANS une guilde. Mute le
	personnage et les docs compagnons ; À APPELER AVANT le `save_doc(character)` autoritatif.

	⚠️ Il charge le groupe lui-même, et c'est SANS DANGER parce qu'il ne mute et ne renvoie
	que des NON-PERMANENTS, là où `_sauver_compagnie` ne sauve que des permanents : les deux
	ensembles sont disjoints (`engager_permanent` retire `contrat`, `_attacher` retire
	`permanent`). Sans cet invariant, les deux tiendraient deux dicts du même document.
	⚠️ Quand un sac de compagnon a servi à la remise, l'appelant passe `compagnons` (les dicts
	déjà mutés) : un contrat échu et un sac vidé doivent partir dans la MÊME écriture."""
	return recrutement.cloturer_contrats_mission(character, lieu_doc, compagnons=compagnons)


def _sauver_contrats(libres: list, reponse: dict, character: dict) -> None:
	"""Persiste les compagnons libérés et fait remonter de quoi bâtir le pop-up de reprise.
	⚠️ APRÈS le save autoritatif, comme `_sauver_compagnie` : le turn-in est alors acquis,
	un 409 rejoué ne peut plus rejouer le départ. Best-effort."""
	for av in libres or []:
		save_doc(av)
	if libres:
		# Même remise de renom qu'à la signature (`routers/recrutement._remise`).
		remise = renom.remise(character, get_doc(character.get("lieu", "")) or {}, get_doc, find_docs)
		reponse["contrats_echus"] = [recrutement.vue_contrat_echu(av, remise) for av in libres]


def _nom_pnj(lieu_id: str | None) -> str | None:
	"""Nom du PNJ qui tient ce lieu (le tenancier implicite d'un magasin y compris), sans y
	être : c'est ainsi que le donneur peut nommer la personne à qui livrer, et le destinataire
	celle qui l'envoie. None si le lieu n'existe pas ou n'a personne."""
	lieu = get_doc(lieu_id) if lieu_id else None
	if not lieu:
		return None
	return pnj.nom_pnj_du_lieu(lieu, get_doc, transport.entree_marchand)


def _placeholders_offre(offre: dict, lieu_doc: dict) -> dict:
	"""Valeurs récitées par le donneur pour décrire la course. Fonctionne aussi bien sur une
	offre (pas encore acceptée : `duree`) que sur le snapshot d'une course active (`expire_at`)
	— {delai} = les minutes qu'il RESTE dans ce dernier cas."""
	dest_id = (offre.get("objectif") or {}).get("cible")
	indice = transport.indice_destination(lieu_doc, dest_id, find_docs, get_doc)
	rec = offre.get("recompenses") or {}
	cargaison = offre.get("cargaison") or []
	if offre.get("expire_at"):
		restant = int(offre["expire_at"]) - quetes.now_epoch()
	else:
		restant = int(offre.get("duree", 3600))
	# Un marchand dit « dix kilos », pas « 10.0 kilos » : on ne garde la décimale que si elle
	# porte une information (cargaison aux poids tirés au hasard).
	poids = transport.poids_cargaison(cargaison)
	return {
		"destination": indice["nom"],
		# Le lieu où livrer ({destination}) et la personne à qui livrer ({destinataire}) sont deux
		# choses : « Présente le jeton à Hermine Valcorbe » vs « Destination : Fumée de l'Yonne ».
		"destinataire": _nom_pnj(dest_id) or indice["nom"],
		"direction": transport.texte_indice(indice),
		"repere": indice.get("repere") or indice["nom"],
		"colis": len(cargaison),
		"poids": int(poids) if float(poids).is_integer() else poids,
		"delai": max(1, restant // 60),
		"xp": rec.get("xp", 0),
		"prime": rec.get("cuivre", 0),
	}


def _placeholders_escorte(q: dict, lieu_doc: dict) -> dict:
	"""Valeurs récitées par le donneur d'une escorte. Fonctionne aussi bien sur une offre
	(pas encore acceptée) que sur le snapshot d'une escorte active — les deux ont la même
	forme. `{destination}`/`{lieu_rencontre}` sont des ENSEIGNES (lieux), `{protege}` une
	PERSONNE : ne jamais confondre, et ne jamais écrire de nom en dur (règle commune à tous
	les dialogues, cf. utils/lint_dialogues)."""
	obj = q.get("objectif") or {}
	dest_id = obj.get("cible")
	indice = transport.indice_destination(lieu_doc, dest_id, find_docs, get_doc)
	rdv = obj.get("rencontre") or {}
	rdv_id = rdv.get("lieu")
	rdv_doc = get_doc(rdv_id) if rdv_id else None
	rec = q.get("recompenses") or {}
	# Une salle de donjon porte une DESCRIPTION en guise de label : on nomme le donjon et l'étage.
	nom_rdv = (secours.nom_du_lieu({"lieu": rdv_id, "donjon": rdv["donjon"]}, get_doc)
			   if rdv.get("donjon") else None)
	return {
		"protege": escorte.noms_proteges(q.get("proteges") or []),
		"destination": indice["nom"],
		"destinataire": _nom_pnj(dest_id) or indice["nom"],
		"direction": transport.texte_indice(indice),
		"repere": indice.get("repere") or indice["nom"],
		# Le lieu du rendez-vous : absent quand la personne attend chez le donneur (elle
		# rejoint le groupe à l'acceptation), auquel cas on nomme le lieu où l'on parle.
		"lieu_rencontre": nom_rdv or (lieu_label(rdv_doc, rdv_id or "") if rdv_doc
									  else lieu_label(lieu_doc)),
		"xp": rec.get("xp", 0),
		"prime": rec.get("cuivre", 0),
	}


def _offre_traversee(character: dict, pnj_doc: dict, lieu_doc: dict | None) -> dict | None:
	"""La traversée que vend ce capitaine, ICI : `{route, cout, placeholders}`, ou None si la
	route n'existe pas ou ne part pas de ce lieu (un capitaine ne vend que son quai).
	Passagers = `expedition.membres` (le principal et ses compagnons, jamais de monture) ;
	montures = `montures.montures_effectives`, au supplément de la route."""
	conf = (pnj_doc.get("services") or {}).get("traversee") or {}
	route = get_doc(conf.get("route", "")) if conf.get("route") else None
	if not traversee_util.est_route(route) or not lieu_doc:
		return None
	if (route.get("depart") or {}).get("lieu") != lieu_doc.get("_id"):
		return None
	# Un guide est un doc `monture:*` mais il embarque comme une personne, pas comme une bête.
	suiveurs = montures.montures_effectives(character, get_doc)
	nb_guides = sum(1 for m in suiveurs if montures.est_guide(m))
	nb_passagers = len(expedition.membres(character, get_doc)) + nb_guides
	nb_montures = len(suiveurs) - nb_guides
	cout = traversee_util.prix(route, nb_passagers, nb_montures)
	return {"route": route, "cout": cout, "placeholders": {
		"port_arrivee": nom_port_traversee(route),
		"tarif": traversee_util.texte_bourse(cout) if cout else "rien",
		"passagers": nb_passagers,
	}}


def _resoudre_traversee(character: dict, pnj_doc: dict, lieu_doc: dict, op: str,
						reponse: dict) -> str | None:
	"""Service `traversee`, op `embarquer` : débit du passage puis embarquement — le joueur
	perd la main, le client recharge /play en mode voyage. Bourse vide ⇒ `sans_fonds`, rien
	débité, rien sauvé. Pas de garde de charge : c'est le navire qui porte."""
	noeuds = ((pnj_doc.get("services") or {}).get("traversee") or {}).get("noeuds") or {}
	if op != "embarquer":
		raise HTTPException(status_code=422, detail="Opération de traversée inconnue.")
	if traversee_util.en_mer(character):
		raise HTTPException(status_code=409, detail="Vous êtes déjà en mer.")
	offre = _offre_traversee(character, pnj_doc, lieu_doc)
	if not offre:
		raise HTTPException(status_code=422, detail="Aucune traversée ne part d'ici.")
	if offre["cout"] > 0 and debit_character(character, offre["cout"]) is None:
		return noeuds.get("sans_fonds")
	traversee_util.embarquer(character, offre["route"], quetes.now_epoch())
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	reponse["traversee"] = {"port": offre["placeholders"]["port_arrivee"]}
	reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
	return noeuds.get("embarque")


def _arrivees_portail(conf: dict) -> list:
	"""Points d'arrivée du tableau : TOUS les liens portail du monde (utils/portails.py) —
	ou, tableau `fixe`, les seules portes de l'ancrage."""
	liens = find_docs({"type": "connection", "metadata.type": portails.TYPE_PORTAIL}) or []
	if conf.get("fixe"):
		return portails.arrivees_fixes(liens, conf.get("ancrage"))
	return portails.arrivees_candidates(liens, conf.get("ancrage"))


def _portes_de_l_ancrage(character: dict, conf: dict) -> list:
	"""Tableau TIRÉ (Notre-Dame) : les portes de l'ancrage lui-même (lien portail qui y touche,
	Mu), jamais tirées au sort, toujours ouvertes — mais pour le seul personnage qui en franchit
	la barrière `acces` : une porte fermée ne s'affiche pas (elle trahirait sa destination).
	Tableau `fixe` : aucune (ses portes SONT le tableau)."""
	if conf.get("fixe"):
		return []
	liens = find_docs({"type": "connection", "metadata.type": portails.TYPE_PORTAIL}) or []
	return [a for a in portails.arrivees_fixes(liens, conf.get("ancrage"))
			if acces.acces_autorise(character, get_doc(a["lieu"]) or {}, get_doc)[0]]


def _label_arrivee(arrivee: dict) -> str:
	"""« Alexandrie », « Petra — La Khazneh » : le lieu d'arrivée, précédé de sa cité quand
	c'est un sous-lieu."""
	doc = get_doc(arrivee["lieu"]) or {}
	label = lieu_label(doc, arrivee["lieu"])
	parent = get_doc(doc.get("lieu_parent", "")) if doc.get("lieu_parent") else None
	if parent and parent.get("categorie") not in ("pays", "continent"):
		return f"{lieu_label(parent, doc['lieu_parent'])} — {label}"
	return label


def _labels_arrivees(arrivees: list) -> list:
	"""Les libellés d'un tableau : deux portes d'un même lieu se distinguent par l'endroit où
	chacune mène d'habitude (`portails.libelles_distincts`)."""
	vers = [", ".join(_label_arrivee({"lieu": v}) for v in a.get("vers") or []) for a in arrivees]
	return portails.libelles_distincts([_label_arrivee(a) for a in arrivees], vers)


def _porte_gabarit(pnj_doc: dict, noeud_id: str, gabarit: str) -> bool:
	"""Le nœud `noeud_id` de l'arbre porte-t-il le choix gabarit du portail (condition ignorée) ?"""
	noeud = ((((pnj_doc or {}).get("dialogue") or {}).get("noeuds") or {}).get(noeud_id)) or {}
	return any(c.get("id") == gabarit for c in noeud.get("choix") or [])


def _choix_portail(character: dict, pnj_doc: dict, noeud: dict | None) -> None:
	"""Remplace, dans le nœud RENDU, le choix gabarit `services.portail.choix` par une réplique
	par seuil ouvert (« Alexandrie — se referme dans 1 min 40 »). Chacune REJOUE ce choix avec la
	clé du seuil en `saisie` (même mécanique que les suggestions du service `direction`) : le
	serveur revalide le choix, puis le seuil, au franchissement. Mute `noeud` en place.
	Le nœud des seuils (celui qui porte le gabarit DANS L'ARBRE, choix visible ou non — sans
	cristal, il est masqué) reçoit `seuils_dans_s` : à cette échéance, le client le redemande
	(`/api/pnj/portail/seuils`), texte d'Aénor compris ({fermeture}, {seuils_suivants})."""
	conf = (pnj_doc.get("services") or {}).get("portail")
	if not conf or not noeud:
		return
	gabarit = conf.get("choix", "franchir")
	now = quetes.now_epoch()
	if not conf.get("fixe") and _porte_gabarit(pnj_doc, noeud["id"], gabarit):
		noeud["seuils_dans_s"] = portails.ferme_dans_s(now)
	idx = next((i for i, c in enumerate(noeud.get("choix") or []) if c.get("id") == gabarit), None)
	if idx is None:
		return
	if conf.get("fixe"):
		ouverts = _arrivees_portail(conf)
	else:
		# Portes de l'ancrage (Mu) EN TÊTE, sans compte à rebours ; puis les seuils tirés.
		ouverts = _portes_de_l_ancrage(character, conf) + portails.seuils_ouverts(
			_arrivees_portail(conf), conf.get("ancrage"), now)
	generes = []
	for a, label in zip(ouverts, _labels_arrivees(ouverts)):
		base = f"🌀 {label}"
		tire = "ferme_dans_s" in a
		choix = {
			"id": gabarit,
			"label": base + (
				f" — se referme dans {portails.texte_duree(a['ferme_dans_s'])}" if tire else ""),
			"action": True,
			"marque": None,
			"saisie": False,
			"rejouer": {"noeud": noeud["id"], "saisie": a["cle"]},
		}
		# Compte à rebours du libellé, tenu à la seconde par le client (`_pnjReboursTick`).
		if tire:
			choix["rebours"] = {"base": base, "ferme_dans_s": a["ferme_dans_s"]}
		generes.append(choix)
	noeud["choix"][idx:idx + 1] = generes


def _noeud_seuils(character: dict, pnj_doc: dict, lieu_doc: dict, contexte: dict,
				  noeud_id: str) -> dict | None:
	"""Le nœud `noeud_id` re-rendu sur la tranche COURANTE (texte et {fermeture} compris), pour
	le client dont le compte à rebours vient de tomber à zéro. Lecture seule : aucun effet de
	nœud, aucun délai armé. N'est servi QUE le nœud qui porte le choix gabarit du portail dans
	l'arbre — jamais un nœud arbitraire. Sa condition n'est PAS exigée : sans cristal, le choix
	est masqué mais le texte d'Aénor doit tourner comme le tableau. None sinon."""
	conf = (pnj_doc.get("services") or {}).get("portail")
	if not conf or conf.get("fixe") or conf.get("ancrage") != (lieu_doc or {}).get("_id"):
		return None
	if not _porte_gabarit(pnj_doc, noeud_id, conf.get("choix", "franchir")):
		return None
	noeud = pnj.noeud_client(pnj_doc, noeud_id, contexte, pnj.soin_effectif(pnj_doc, contexte))
	_choix_portail(character, pnj_doc, noeud)
	return noeud


def _sacs_portail(character: dict) -> list:
	"""De quoi payer le passage : le sac du personnage PUIS ses contenants ouverts — porteurs de
	plus (utils/contenants.py). ⚠️ Pas les compagnons : c'est le voyageur qui paie, comme avant.
	Le cristal du sac part d'abord."""
	return contenants.avec_contenants([character], get_doc, quetes.now_epoch())


def _resoudre_portail(character: dict, pnj_doc: dict, lieu_doc: dict, op: str, saisie,
					  reponse: dict, guide_adieu: bool = False) -> str | None:
	"""Service `portail`, op `franchir` : l'ancrage court-circuite le lien portail choisi et
	dépose le groupe à SON point d'arrivée, contre un cristal jaune. Aucun lien n'est emprunté :
	le personnage est relocalisé par `_effets_arrivee`, comme au débarquement d'une traversée.
	⚠️ La barrière `acces` du lieu d'arrivée n'est PAS consultée — c'est tout le court-circuit
	(sauf tableau `fixe`, qui franchit la porte elle-même : refus → `refus_acces`).
	Seuil refermé (tranche passée au-delà de la grâce) → `ferme` ; pas de cristal →
	`refus_cristal` ; rien n'est retiré ni sauvé dans ces deux cas. Un guide prévient APRÈS ces
	refus et avant le cristal : il ne dit adieu que pour un passage réellement possible."""
	conf = (pnj_doc.get("services") or {}).get("portail") or {}
	noeuds = conf.get("noeuds") or {}
	if op != "franchir":
		raise HTTPException(status_code=422, detail="Opération de portail inconnue.")
	if conf.get("ancrage") != (lieu_doc or {}).get("_id"):
		raise HTTPException(status_code=422, detail="Aucun seuil ne s'ouvre ici.")
	if traversee_util.en_mer(character):
		raise HTTPException(status_code=409, detail="Vous êtes en mer.")
	if carried_weight(character) > charge_max_of(character):
		raise HTTPException(status_code=409, detail="Trop chargé pour vous déplacer — déposez un objet.")
	if conf.get("fixe"):
		seuil = next((a for a in _arrivees_portail(conf) if a["cle"] == str(saisie or "")), None)
	else:
		# Une porte de l'ancrage n'est servie qu'à qui en franchit la barrière (revérifiée ici).
		seuil = next((a for a in _portes_de_l_ancrage(character, conf) if a["cle"] == str(saisie or "")),
					 None) or portails.seuil_franchissable(
			_arrivees_portail(conf), conf.get("ancrage"), str(saisie or ""), quetes.now_epoch())
	if not seuil:
		return noeuds.get("ferme")
	cout = conf.get("cout") or {}
	item_id, quantite = cout.get("item", ""), int(cout.get("quantite", 1) or 1)
	sacs = _sacs_portail(character)
	if item_id and quetes.compter_sacs(sacs, item_id) < quantite:
		return noeuds.get("refus_cristal")
	dest_doc = get_doc(seuil["lieu"])
	if not dest_doc:
		raise HTTPException(status_code=409, detail="Ce seuil ne mène plus nulle part.")
	# Tableau fixe : ce n'est PAS un court-circuit — on franchit la porte elle-même, donc sa
	# barrière (`acces` du lieu d'arrivée) tient, comme pour un déplacement par le lien.
	if conf.get("fixe") and not acces.acces_autorise(character, dest_doc, get_doc)[0]:
		return noeuds.get("refus_acces")
	avertir, guide_parti = guide_quitte(character, guide_adieu, get_doc, portail=True)
	if avertir:
		reponse["guide_avertissement"] = avertir["guide_avertissement"]
		return None
	if item_id:
		quetes.retirer_items_sacs(sacs, item_id, quantite)
		contenants.reporter(sacs)   # un cristal rangé quitte son contenant, sur le doc du personnage
	arrivee = _effets_arrivee(character, seuil["lieu"],
							  {"x": seuil["pos"][0], "y": seuil["pos"][1]}, dest_doc)
	# Doc ANNEXE, sauvé après le personnage (déjà sorti de son groupe).
	if guide_parti:
		save_doc(guide_parti)
	reponse["portail"] = {"lieu": _label_arrivee(seuil), "arrivee": arrivee}
	return noeuds.get("ouvert")


def _aide_saisie_direction(pnj_doc: dict, lieu_doc: dict, noeud: dict | None) -> None:
	"""Pose `aide` (liste de propositions du `<datalist>` du champ) sur chaque choix à SAISIE
	du nœud servi dont l'action est le service `direction` : types de lieux puis noms des lieux
	de la ville (`transport.aide_saisie_direction`). Rien à lire si aucun tel choix n'est visible."""
	if not noeud:
		return
	brut = ((((pnj_doc or {}).get("dialogue") or {}).get("noeuds") or {}).get(noeud.get("id")) or {})
	actions = {c.get("id"): c.get("action") for c in brut.get("choix") or []}
	aide = None
	for c in noeud.get("choix") or []:
		action = actions.get(c.get("id"))
		if not (c.get("saisie") and isinstance(action, dict) and action.get("service") == "direction"):
			continue
		if aide is None:
			aide = transport.aide_saisie_direction(lieu_doc, find_docs)
		c["aide"] = aide


def _resoudre_direction(pnj_doc: dict, lieu_doc: dict, saisie) -> tuple[str | None, dict]:
	"""Service `direction` : le PNJ cherche le lieu SAISI par le joueur parmi ceux de sa ville,
	puis, sur nom exact, hors de sa ville.
	Dans l'ordre :
	1. nom exact À LA LETTRE (casse ignorée) → `trouve`, avec la phrase d'orientation des
	   courses ({direction} : « au sud-est d'ici, tout près de … ») ;
	2. TYPE de lieu exact (sa catégorie ou l'un de ses `transport.alias_type` — « guilde »,
	   « taverne » —, magasin ou non : `transport.lieux_par_type`) →
	   `trouve` aussi, MÊME FORME que par le nom, pour le lieu de ce type le plus proche (`transport.plus_proche`) — AVANT le nom à
	   article près : « fumoir » est le type, pas l'enseigne « Le Fumoir » ;
	3. nom exact à article près → `trouve` ;
	3 bis. lieu HORS de la ville nommé exactement (`transport.chercher_lieu_lointain`, aucune
	   aide à la saisie) → `trouve`, {direction} = `transport.texte_lointain` (distance, région
	   hors du pays, cap sur la carte, sortie de la cité) ;
	4. type à `TYPE_LEVENSHTEIN_MAX` au plus → `type_propose` ({type}) ; le « Oui » (`_type`,
	   retiré par le router) rejoue la saisie avec le type exact → étape 2 ;
	5. nom approchant dans la ville, sinon lieu lointain approchant
	   (`transport.approcher_lieu_lointain` : mot du nom, faute de frappe) → `proche` et ses
	   {suggestions} ; sinon `inconnu`.
	{recherche} = la saisie assainie, rendue au joueur en `textContent` seulement."""
	noeuds = ((pnj_doc.get("services") or {}).get("direction") or {}).get("noeuds") or {}
	nom = transport.nettoyer_recherche_lieu(saisie)
	trouve = transport.chercher_lieu_nomme(nom, lieu_doc, find_docs)
	par_type = transport.lieux_par_type(lieu_doc, find_docs)
	type_trouve = transport.chercher_type(nom, par_type)
	if trouve.get("exact") and (trouve["exact"][1].casefold() == nom.casefold()
								or not type_trouve.get("exact")):
		lieu_id, label = trouve["exact"]
		indice = transport.indice_destination(lieu_doc, lieu_id, find_docs, get_doc)
		return noeuds.get("trouve"), {"lieu": label, "direction": transport.texte_indice(indice)}
	if type_trouve.get("exact"):
		lieu_id, label = transport.plus_proche(lieu_doc, par_type[type_trouve["exact"]], find_docs)
		indice = transport.indice_destination(lieu_doc, lieu_id, find_docs, get_doc)
		return noeuds.get("trouve"), {"lieu": label, "direction": transport.texte_indice(indice)}
	# Hors de la ville : nom EXACT seulement, ni aide ni suggestion (saisie non assistée) —
	# avant les approximations de la ville : un nom juste l'emporte sur un type approchant.
	index = transport.index_lieux_lointains(find_docs)
	graphe = focalisation.charger_graphe(find_docs)
	loin = transport.chercher_lieu_lointain(nom, lieu_doc, index, graphe)
	if loin:
		return noeuds.get("trouve"), {"lieu": loin[1],
									  "direction": transport.texte_lointain(lieu_doc, loin[0], index, graphe)}
	if type_trouve.get("proche"):
		# `_type` n'est pas un placeholder : le router le retire pour bâtir le « Oui ».
		return noeuds.get("type_propose"), {
			"recherche": nom, "type": transport.libelle_type_joueur(type_trouve["proche"]),
			"_type": type_trouve["proche"]}
	# Sinon, un lieu lointain approchant (« Hekla » → la forteresse de l'Hekla) : sa réplique
	# rejoue le nom exact, qui aboutit à l'étape 3 bis.
	noms = trouve.get("suggestions") or transport.approcher_lieu_lointain(nom, lieu_doc, index, graphe)
	if noms:
		dits_noms = [transport.article_minuscule(n) for n in noms]
		liste = dits_noms[0] if len(noms) == 1 else ", ".join(dits_noms[:-1]) + " ou " + dits_noms[-1]
		# `_noms` n'est pas un placeholder : le router le retire pour bâtir les répliques.
		return noeuds.get("proche"), {"recherche": nom, "suggestions": liste, "_noms": noms}
	return noeuds.get("inconnu"), {"recherche": nom}


def _solder_echeances(character: dict, echues: list) -> list:
	"""Secours échus (paresseux) : personnage sauvé d'abord (avec les courses `echues`, déjà
	soldées), puis personnes libérées et cote du comptoir. Renvoie les secours échoués."""
	echus, liberes = secours.expirer(character, quetes.now_epoch(), get_doc)
	if echues or echus:
		save_doc(character)
	for doc in liberes:
		save_doc(doc)
	for q in echus:
		secours.sanctionner(character, q, secours.perte_retard(), get_doc, save_doc)
	return echus


def _resoudre_escorte(character: dict, pnj_doc: dict, lieu_doc: dict, op: str,
					  reponse: dict) -> tuple[str | None, dict]:
	"""Exécute une action du service `escorte` : `accepter`, ou `refuser` pour un SECOURS (cote du
	comptoir en baisse, utils/secours.py). La
	dépose se solde toute seule en franchissant la porte du lieu de destination, sans
	dialogue (`escorte.traiter_deplacement`, appelé par le déplaceur). Miroir simplifié de
	`_resoudre_transport`, sans `livrer` ni `rapporter`.

	Aucun contrôle de charge : on n'emporte pas une personne dans son sac."""
	noeuds = ((pnj_doc.get("services") or {}).get("escorte") or {}).get("noeuds") or {}

	if op == "accepter":
		offre = escorte.offre_courante(character, lieu_doc, pnj_doc)
		if not offre:
			raise HTTPException(status_code=422, detail="Aucune escorte à prendre ici.")
		# Un secours a son propre nœud de suite (le comptoir d'Auxerre parle aussi d'enfants).
		cle_suite = "secours_accepte" if secours.est_secours(offre) and noeuds.get("secours_accepte") else "accepte"
		# Calculés AVANT la mutation : l'offre disparaît du lieu une fois acceptée, mais le
		# nœud « je compte sur vous » doit encore pouvoir nommer la personne et la destination.
		dits = _placeholders_escorte(offre, lieu_doc)
		q, docs = escorte.accepter_escorte(character, offre, get_doc)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		# Les docs `protege:*` sont ANNEXES : persistés APRÈS le save autoritatif, comme les
		# docs de la compagnie. Ils ne naissent ici que si la personne attend chez le donneur
		# (spec sans `rencontre`) ; sinon ils naîtront au rendez-vous.
		for doc in docs:
			save_doc(doc)
		reponse["escorte"] = {
			"accepte": q.get("titre"),
			"rejoint": [escorte.nom_complet(d) for d in docs],
		}
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		return noeuds.get(cle_suite), dits

	if op == "refuser":
		offre = escorte.offre_courante(character, lieu_doc, pnj_doc)
		if not secours.est_secours(offre):
			raise HTTPException(status_code=422, detail="Aucune demande de secours à refuser ici.")
		dits = _placeholders_escorte(offre, lieu_doc)
		q = secours.refuser(character)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		if secours.sanctionner(character, q, secours.perte_refus(), get_doc, save_doc):
			reponse["relations_lieux"] = relations_lieux_payload(character)
			reponse["secours_refuse"] = {"titre": q.get("titre"), "perte": secours.perte_refus()}
		return noeuds.get("secours_refuse"), dits

	raise HTTPException(status_code=422, detail="Action d'escorte inconnue.")


@pnj_router.get("/pnj/dialogue")
async def pnj_dialogue(current_user: Annotated[dict, Depends(get_current_user)],
					   pnj_id: str | None = None):
	"""État initial du panneau de dialogue : PNJ présent + nœud de départ (choix filtrés).
	`pnj_id` (query) = celui des PNJ présents à qui l'on parle ; le premier à défaut."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")

	entree, pnj_doc, lieu_doc = _pnj_du_lieu(character, pnj_id)
	# Une course dont le délai vient d'expirer ne doit pas être livrable : on solde les
	# échéances (et leur sanction de réputation) avant de composer le dialogue.
	echues = transport.traiter_expirations(character, quetes.now_epoch(), get_doc, save_doc)
	# Secours dont le délai est passé : même solde paresseux.
	secours_echus = _solder_echeances(character, echues)
	contexte = _contexte(character, pnj_doc, lieu_doc, entree)
	# Un dialogue encore sous délai s'ouvre sur son `noeud_attente` (refus parlé) et non sur son
	# nœud de départ. ⚠️ Le GET n'ARME jamais : un `delai_min` porté par le nœud de départ
	# verrouillerait le PNJ dès la première ouverture — c'est une faute que le linter signale.
	depart = pnj.noeud_depart_effectif(
		pnj_doc, pnj.delai_restant(character, pnj_doc.get("_id"), quetes.now_epoch()),
		contexte)
	reponse = {
		# Une course a pu périmer en ouvrant le dialogue : la sanction de réputation est déjà
		# appliquée en base, l'onglet 🤝 (rendu client) doit la voir.
		"relations_lieux": relations_lieux_payload(character) if echues or secours_echus else None,
	}
	# Le nœud d'ouverture peut porter une récompense de relation (jamais un armement de délai :
	# il se verrouillerait lui-même). Si elle est versée, les conditions `relation_min` de ses
	# propres choix doivent être filtrées sur la NOUVELLE cote.
	if _appliquer_effets_noeud(character, pnj_doc, lieu_doc, depart, reponse, armer=False):
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
	reponse["pnj"] = pnj.pnj_payload(entree, pnj_doc)
	# Plusieurs portraits : tirage gardé pour le passage. Save best-effort (perdu ⇒ simple retirage).
	lieu_id = (lieu_doc or {}).get("_id")
	if portraits_pnj.tirer(character, pnj_doc, lieu_id):
		save_doc(character)
	reponse["pnj"]["portrait"] = portraits_pnj.portrait_dialogue(
		character, pnj_doc, lieu_id, entree.get("portrait"))
	reponse["noeud"] = pnj.noeud_client(pnj_doc, depart, contexte,
										pnj.soin_effectif(pnj_doc, contexte))
	if reponse["noeud"]:
		# Boutique close la nuit, sans réplique de nuit écrite : on parle « par le judas ».
		from utils import horaires
		reponse["noeud"]["texte"] = horaires.replique_porte(
			reponse["noeud"]["texte"], contexte.get("flags"), pnj_doc)
	_ajouter_recherche(character, pnj_doc, reponse["noeud"], depart)
	_choix_portail(character, pnj_doc, reponse["noeud"])
	_choix_arene(character, pnj_doc, reponse["noeud"])
	_aide_saisie_direction(pnj_doc, lieu_doc, reponse["noeud"])
	# Badge du bouton 🗣 : recalculé sur le contexte SERVI (une course échue vient peut-être
	# de faire tomber une offre). Marque de lieux gratuite (0 lecture), cf. utils/indicateurs.
	reponse["pnj_marque"] = pnj.marque_noeud(pnj_doc, depart, contexte)
	reponse["lieux_marques"] = indicateurs.marques_lieux(character)
	return reponse


def _noter_donneur(character: dict, pnj_doc: dict, ids_avant: set, reponse: dict) -> None:
	"""Pose `donneur` (ce PNJ) sur les quêtes que l'action vient d'ajouter aux actives — la ligne
	« Donnée par » et « Je cherche quelqu'un… » (utils/recherche_personne). Second save
	BEST-EFFORT : en cas d'échec, le donneur reste relu depuis les offres écrites quand il le peut."""
	neuves = [q for q in character.get("quetes_actives") or []
			  if q.get("id") not in ids_avant and not q.get("donneur")]
	if not neuves or not pnj_doc.get("_id"):
		return
	for q in neuves:
		q["donneur"] = pnj_doc["_id"]
	save_doc(character)
	if "fiche_actives" in reponse:
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)


def _ajouter_recherche(character: dict, pnj_doc: dict, noeud: dict | None, depart: str) -> None:
	"""« Je cherche quelqu'un… » sur le nœud de DÉPART d'un PNJ qui sait indiquer un lieu (service
	`direction`), dès qu'une quête active cite un donneur autre que l'interlocuteur. Choix
	SYNTHÉTIQUE : hors de l'arbre, résolu par /pnj/recherche."""
	if not noeud or noeud.get("id") != depart or not recherche_personne.peut_indiquer(pnj_doc):
		return
	if recherche_personne.personnes_citees(character, get_doc, exclure=pnj_doc.get("_id")):
		recherche_personne.ajouter_choix(noeud)


@pnj_router.post("/pnj/recherche")
def pnj_recherche(current_user: Annotated[dict, Depends(get_current_user)],
				  body: dict = Body(...)):
	"""« Je cherche quelqu'un… » (utils/recherche_personne). Body {"pnj_id"?, "personne"?} :
	sans `personne`, la liste des personnes citées ; avec, la réponse de l'interlocuteur et son
	croquis. Aucun état ne bouge, rien n'est sauvé."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")
	_entree, pnj_doc, _lieu_doc = _pnj_du_lieu(character, body.get("pnj_id"))
	if not recherche_personne.peut_indiquer(pnj_doc):
		raise HTTPException(status_code=422, detail="Ce personnage ne sait pas vous indiquer de chemin.")
	personnes = recherche_personne.personnes_citees(character, get_doc, exclure=pnj_doc.get("_id"))
	cle = body.get("personne")
	if not cle:
		return {"noeud": recherche_personne.noeud_liste(personnes)}
	personne = next((p for p in personnes if p["pnj"] == cle), None)
	if not personne:
		raise HTTPException(status_code=422, detail="Aucune personne de ce nom dans vos quêtes.")
	rep = recherche_personne.repondre(
		character, pnj_doc.get("_id"), personne, get_doc, focalisation.charger_graphe(find_docs),
		pnj._ids_presents(character), _lieu_image_route)
	return {"noeud": recherche_personne.noeud_reponse(rep["texte"]), "croquis": rep.get("croquis")}


@pnj_router.get("/pnj/portail/seuils")
def pnj_portail_seuils(current_user: Annotated[dict, Depends(get_current_user)],
							 noeud: str, pnj_id: str | None = None):
	"""Tableau des seuils RAFRAÎCHI quand la tranche tourne (compte à rebours client à zéro) :
	le nœud `noeud` re-rendu, sans aucun effet (cf. `_noeud_seuils`). 422 hors du nœud des seuils."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")
	entree, pnj_doc, lieu_doc = _pnj_du_lieu(character, pnj_id)
	rendu = _noeud_seuils(character, pnj_doc, lieu_doc,
						  _contexte(character, pnj_doc, lieu_doc, entree), noeud)
	if not rendu:
		raise HTTPException(status_code=422, detail="Aucun tableau de seuils ici.")
	return {"noeud": rendu}


@pnj_router.post("/pnj/dialogue/choix")
async def pnj_dialogue_choix(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...)):
	"""Résout un choix de dialogue (stateless, revalidé serveur).
	Body {"noeud", "choix_id", "pnj_id"?, "saisie"?} — `pnj_id` désigne l'interlocuteur (les
	présences sont cumulables) ; à défaut, le premier PNJ présent. `saisie` = le texte libre
	d'un choix `saisie: true` (seul le service `direction` le lit).
	Un choix à action `{"service":"soin"}` débite et soigne ; `{"service":"don"}` remet un
	objet (contrôle de charge + débit, séquence modèle buy_item) ; un choix simple renvoie
	le nœud suivant, `noeud: null` = fin (le client ferme)."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")

	entree, pnj_doc, lieu_doc = _pnj_du_lieu(character, body.get("pnj_id"))
	echues = transport.traiter_expirations(character, quetes.now_epoch(), get_doc, save_doc)
	# Secours dont le délai est passé : même solde paresseux.
	secours_echus = _solder_echeances(character, echues)
	contexte = _contexte(character, pnj_doc, lieu_doc, entree)
	noeud_id = body.get("noeud")
	choix = pnj.choix_valide(pnj_doc, noeud_id, body.get("choix_id"), contexte)
	if not choix:
		raise HTTPException(status_code=422, detail="Choix de dialogue invalide.")
	from utils import horaires
	if horaires.choix_clos(choix, contexte.get("flags")):
		# Vente / rachat d'une boutique ou d'un lieu clos la nuit : même refus que le comptoir.
		raise HTTPException(status_code=403, detail=horaires.REFUS)

	soin = pnj.soin_effectif(pnj_doc, contexte)
	reponse: dict = {}
	suggestions_direction: list = []
	if echues or secours_echus:
		# Sanction d'une course périmée en cours de dialogue. Un service `transport` qui solde
		# ensuite une livraison réécrira ce champ avec un payload encore plus frais.
		reponse["relations_lieux"] = relations_lieux_payload(character)

	# Une demande de secours vient d'être EXPOSÉE : repartir sans y répondre vaudra refus
	# (`secours.refus_au_depart`, à l'entrée du lieu suivant). Le client le dit au joueur.
	if ((choix.get("condition") or {}).get("secours_offert") is True
			and secours.perte_refus() > 0
			and secours.entendre(character, (lieu_doc or {}).get("_id")) and save_doc(character) is not None):
		reponse["secours_entendu"] = True

	# Quêtes actives AVANT l'action : celles qui apparaissent ensuite ont CE PNJ pour donneur.
	ids_avant = {q.get("id") for q in character.get("quetes_actives") or []}
	action = choix.get("action") or {}
	if action.get("service") == "soin":
		if not soin:
			raise HTTPException(status_code=422, detail="Ce personnage ne soigne pas.")
		noeuds_soin = (pnj_doc.get("services", {}).get("soin", {}).get("noeuds", {}))
		eq = sync_equipment_bonus(character)
		derived = _derived_from_character(character, eq)
		if int(character.get("currentPV", derived.pv_max)) >= derived.pv_max:
			# PV pleins : rien débité, le PNJ le fait remarquer.
			suivant = noeuds_soin.get("inutile")
		elif soin["cout_cuivre"] > 0 and debit_character(character, soin["cout_cuivre"]) is None:
			# Bourse vide : rien débité (debit_character n'a pas mutés les fonds), rien sauvé.
			suivant = noeuds_soin.get("sans_fonds")
		else:
			pv_rendu = pnj.appliquer_soin(character, derived.pv_max, soin["fraction_pv"])
			if save_doc(character) is None:
				raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
			suivant = noeuds_soin.get("fait")
			reponse["soin"] = {
				"pv_rendu": pv_rendu,
				"gratuit": soin["gratuit"],
				"cout": soin["cout_cuivre"],
			}
		reponse["vitals"] = _vitals_payload(character)
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
	elif action.get("service") == "don":
		don = pnj.don_effectif(pnj_doc, contexte)
		if not don:
			raise HTTPException(status_code=422, detail="Ce personnage n'a rien à donner.")
		lieu_parent_don = _lieu_parent_don(don, lieu_doc)
		# ⚠️ Garde AUTORITATIVE du don `unique` : le flag `don_recu` ne fait que masquer le choix.
		if don["unique"] and pnj.don_deja_recu(
				character, don["item"], lieu_parent_don, item_ref_id, item_ref_lieu,
				recrutement.porteurs_effectifs(character, get_doc)):
			raise HTTPException(status_code=422, detail="Vous avez déjà reçu cet objet.")
		if don["une_fois"] and pnj.don_deja_fait(character, pnj_doc.get("_id")):
			raise HTTPException(status_code=422, detail="Vous avez déjà reçu cet objet.")
		item_doc = get_doc(don["item"])
		if not item_doc:
			raise HTTPException(status_code=422, detail="Objet du don introuvable.")
		noeuds_don = (pnj_doc.get("services", {}).get("don", {}).get("noeuds", {}))
		# Lu AVANT la remise : une fois la carte au sac, elle n'est plus « à remplacer ».
		remplacement = pnj.don_a_remplacer(character, don, lieu_parent_don, False,
										   _inscrit_sans_carte_valable)
		# Un poids d'instance TIRÉ par exemplaire (`tirer_poids`, fixe ⇒ sans tirage), contrôlé
		# sur leur total.
		poids = [tirer_poids(item_doc) for _ in range(max(1, int(don["quantite"])))]
		if carried_weight(character) + sum(poids) > charge_max_of(character):
			# Surcharge : rien donné, rien débité, le PNJ le fait remarquer.
			suivant = noeuds_don.get("trop_charge")
		elif don["cout_cuivre"] > 0 and debit_character(character, don["cout_cuivre"]) is None:
			# Bourse vide : rien débité (fonds non mutés), rien donné.
			suivant = noeuds_don.get("sans_fonds")
		else:
			pnj.appliquer_don(character, don["item"], poids, lieu_parent_don)
			if don["une_fois"]:
				pnj.noter_don(character, pnj_doc.get("_id"))
			# Inscription portée par le don (`rang_guilde`), résolue comme une récompense de
			# transport : la cité est celle du lieu. `crediter_rang` ne rétrograde jamais.
			spec_rang = transport.rang_guilde_recompense(don["rang_guilde"], lieu_doc).get("rang_guilde")
			# Une carte de CAPITALE reconnue ici, au sac, relève ce rang d'inscription au sien
			# (`chasse.inscrire`) : la carte de la ville est remise à ce rang au minimum.
			promu = chasse.inscrire(character, spec_rang, get_doc) if spec_rang else None
			# Rang d'une autre cité RECONNU à l'inscription (`rang_reconnu`) : jamais en dessous
			# du rang d'inscription, `crediter_rang` ne rétrogradant pas.
			if spec_rang and don.get("rang_reconnu"):
				promu = chasse.reconnaitre_rang(character, don["rang_reconnu"], spec_rang.get("cite")) or promu
			if save_doc(character) is None:
				raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
			# Carte perdue : le réceptionniste se moque (`remplacement`) ; sans ce nœud, `fait`.
			suivant = (remplacement and noeuds_don.get("remplacement")) or noeuds_don.get("fait")
			if remplacement:
				# `{rang}` relu APRÈS un éventuel `rang_reconnu` : la carte refaite dit le rang du jour.
				contexte["placeholders"]["rang"] = chasse.rang_de(character, lieu_parent_don)
			reponse["don"] = {
				"remplacement": remplacement,
				"item": don["item"],
				"nom": item_doc.get("nom"),
				"icon": item_doc.get("icon"),
				"quantite": don["quantite"],
				"gratuit": don["gratuit"],
				"cout": don["cout_cuivre"],
			}
			reponse["inventaire_payload"] = _inventory_payload(character)
			if promu:
				# Même forme que le solde d'une épreuve de rang : le client resynchronise l'affichage.
				rangs_guilde = character.get("rangs_guilde") or {}
				reponse["rang"] = {
					"promu": promu,
					"xp_compagnie": None,
					"meilleur": chasse.meilleur_rang(rangs_guilde),
					"detail": chasse.rangs_guilde_title(rangs_guilde, get_doc),
				}
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
	elif action.get("service") == "vente":
		suivant = _resoudre_vente(character, pnj_doc, action, contexte, reponse)
	elif action.get("service") == "rachat":
		suivant = _resoudre_rachat(character, pnj_doc, action, contexte, reponse)
	elif action.get("service") == "transport":
		suivant, dits = _resoudre_transport(character, pnj_doc, lieu_doc, action.get("op"), reponse)
		# Le contexte a changé (course acceptée/livrée) → refiltrer les choix du nœud suivant
		# sur les nouveaux FLAGS, sinon le marchand reproposerait la course qu'il vient de
		# confier. Les PLACEHOLDERS, eux, viennent de l'action : l'offre n'existe plus une fois
		# acceptée, mais le nœud de résultat doit encore pouvoir citer le délai et la destination.
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits)
	elif action.get("service") == "escorte":
		suivant, dits = _resoudre_escorte(character, pnj_doc, lieu_doc, action.get("op"), reponse)
		# Même raison que le transport : l'escorte vient d'être prise → refiltrer les choix sur
		# les nouveaux flags, en conservant les placeholders de l'action.
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits)
	elif action.get("service") == "rang":
		suivant, dits = _resoudre_rang(character, pnj_doc, lieu_doc, action.get("op"), reponse)
		# Même raison que le transport : le contexte a changé (épreuve prise / soldée) → on
		# refiltre les choix sur les nouveaux flags, en conservant les placeholders de l'action.
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits)
	elif action.get("service") == "commission":
		suivant, dits = _resoudre_commission(character, pnj_doc, lieu_doc,
											 action.get("op"), reponse)
		# Même raison que le rang : la commission vient d'être prise ou soldée → refiltrer
		# les choix sur les nouveaux flags, en conservant les placeholders de l'action.
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits)
	elif action.get("service") == "acces":
		suivant, dits = _resoudre_acces(current_user, character, pnj_doc, lieu_doc,
										 action.get("op"), reponse)
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits)
	elif action.get("service") == "arene":
		suivant = _resoudre_arene(character, pnj_doc, action.get("op"), body.get("saisie"), reponse)
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
	elif action.get("service") == "apport":
		suivant, dits = _resoudre_apport(character, pnj_doc, lieu_doc, action.get("op"), reponse)
		# Quête prise ou remise → refiltrer les choix sur les nouveaux flags.
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits)
	elif action.get("service") == "traversee":
		suivant = _resoudre_traversee(character, pnj_doc, lieu_doc, action.get("op"), reponse)
	elif action.get("service") == "renseignement":
		# 🔎 « Que sait-on de… ? » (réceptionniste de guilde) : rien ne bouge ici — le client
		# ouvre le panneau de renseignement sur CE PNJ (routers/renseignement.py tranche tout).
		conf_r = (pnj_doc.get("services") or {}).get("renseignement") or {}
		reponse["renseignement"] = {"pnj": pnj_doc.get("_id")}
		suivant = (conf_r.get("noeuds") or {}).get("ouvre")
	elif action.get("service") == "enseignement":
		suivant = _resoudre_enseignement(character, pnj_doc, action.get("op"), reponse)
		# Le sort est appris : refiltrer les choix sur les nouveaux flags (`enseignement_connu`).
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
	elif action.get("service") == "portail":
		contexte["placeholders"]["destination"] = "—"
		suivant = _resoudre_portail(character, pnj_doc, lieu_doc, action.get("op"),
									body.get("saisie"), reponse, bool(body.get("guide_adieu")))
		if reponse.get("portail"):
			contexte["placeholders"]["destination"] = reponse["portail"]["lieu"]
	elif action.get("service") == "direction":
		# Simple consultation : aucun état ne bouge, donc aucun flag à refiltrer.
		suivant, dits = _resoudre_direction(pnj_doc, lieu_doc, body.get("saisie"))
		# Les noms suggérés (nœud `proche`) deviennent des répliques cliquables, ajoutées au
		# nœud rendu plus bas : elles rejouent CE choix de saisie avec le nom exact.
		suggestions_direction = transport.choix_suggestions(
			dits.pop("_noms", []), noeud_id, body.get("choix_id"))
		# Type approchant (nœud `type_propose`) : « Oui » rejoue la saisie avec le type exact.
		type_propose = dits.pop("_type", None)
		if type_propose:
			suggestions_direction = transport.choix_confirmation_type(
				type_propose, noeud_id, body.get("choix_id"))
		contexte["placeholders"].update(dits)
	elif pnj.jet_de(choix):
		# JET DE CARACTÉRISTIQUE : d100 sur la caract BRUTE, issue mémorisée sur le personnage
		# (rouvrir le dialogue rejoue la même issue) — la suite est `succes` ou `echec`.
		resultat = pnj.lancer_jet(character, pnj_doc.get("_id"), noeud_id, choix, quetes.now_epoch())
		if not resultat["deja"] and save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		suivant = resultat.pop("suivant")
		reponse["jet"] = resultat
		# Le libellé du choix rejoué doit dire « déjà tenté » : contexte relu après le tirage.
		dits_courants = dict(contexte.get("placeholders") or {})
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits_courants)
	else:
		suivant = choix.get("next")

	if action:
		_noter_donneur(character, pnj_doc, ids_avant, reponse)
	# Hook de DÉPLACEMENT AUTOMATIQUE, utilisable par n'importe quel choix de n'importe quel
	# dialogue : `"deplacer": "lieu:xxx"` → le client enchaîne sur son déplacement normal
	# (`moveTo`), donc sur `/api/move_character` et tous ses effets de bord. Résolu APRÈS
	# l'action : quand c'est un gardien qui vous fait entrer, le laissez-passer doit déjà être
	# posé, sinon le déplaceur refuserait en 403.
	# ⚠️ Un lien manquant est SILENCIEUX ici (`deplacer` absent de la réponse) : le dialogue se
	# déroule normalement, le joueur va au lieu à pied. C'est voulu — un contenu qui vise un
	# lieu non relié ne doit pas casser la conversation. Le contrôle est le linter + le BFS.
	if choix.get("deplacer"):
		link_id = _lien_vers(current_user, character.get("lieu"), choix["deplacer"])
		if link_id:
			reponse["deplacer"] = link_id
	# Hook d'ÉNIGME : `"enigme": "enigme:xxx"` → le client ouvre le panneau d'énigme. Rien n'est
	# accordé ici : `routers/enigmes` revérifie lieu, prérequis et conditions à l'ouverture.
	if isinstance(choix.get("enigme"), str) and choix["enigme"].startswith("enigme:"):
		reponse["enigme"] = choix["enigme"]
	# Hook d'INFLUENCE : `"influence": "pnj:xxx"` (personnalité = PNJ à bloc `influence`) → le client ouvre l'antichambre. Rien n'est
	# accordé ici : `routers/influence` revérifie lieu et présence de l'intermédiaire à chaque requête.
	if isinstance(choix.get("influence"), str) and choix["influence"].startswith("pnj:"):
		reponse["influence"] = choix["influence"]
	# Effets de bord du nœud qu'on s'apprête à rendre : sa récompense de relation, la levée
	# qu'il déclare, et son délai de réouverture. Le moteur ne connaît aucune « fin » (cf.
	# utils/pnj) : tout cela s'arme au RENDU du nœud qui le porte.
	if _appliquer_effets_noeud(character, pnj_doc, lieu_doc, suivant, reponse, armer=True):
		# Même raison que les branches de service ci-dessus : sans reconstruction, le nœud qui
		# arme le délai afficherait {attente} en clair et filtrerait ses propres choix sur le
		# flag périmé — et celui qui vient d'offrir de la réputation les filtrerait sur la cote
		# d'avant. Les placeholders de l'action sont réinjectés par-dessus, comme elles.
		dits_courants = dict(contexte.get("placeholders") or {})
		contexte = _contexte(character, pnj_doc, lieu_doc, entree)
		contexte["placeholders"].update(dits_courants)
	# Scène facultative dont un livre des Archives dépend (utils/traces_vecues) : best-effort.
	if traces_vecues.noter_dialogue(character, pnj_doc.get("_id"), suivant):
		save_doc(character)
	if not suivant or suivant == "fin":
		reponse["noeud"] = None
	else:
		reponse["noeud"] = pnj.noeud_client(pnj_doc, suivant, contexte, soin)
		if reponse["noeud"] and suggestions_direction:
			reponse["noeud"]["choix"] = suggestions_direction + reponse["noeud"]["choix"]
		_choix_portail(character, pnj_doc, reponse["noeud"])
		_choix_arene(character, pnj_doc, reponse["noeud"])
		_aide_saisie_direction(pnj_doc, lieu_doc, reponse["noeud"])
		# Retour au nœud de départ : « Je cherche quelqu'un… » y revient aussi.
		_ajouter_recherche(character, pnj_doc, reponse["noeud"], pnj.noeud_depart_effectif(
			pnj_doc, pnj.delai_restant(character, pnj_doc.get("_id"), quetes.now_epoch()), contexte))
	# Badge du 🗣 et marques de lieux, sur le contexte DÉJÀ reconstruit par les branches de
	# service ci-dessus : aucune lecture supplémentaire. Indispensable — accepter une course
	# doit faire DISPARAÎTRE le « ! » quand le joueur ferme le panneau, sinon le badge paraît
	# cassé ; et la porte du destinataire doit prendre son « ? » dans le même geste.
	if character_stats.INDICATEURS_ACTIFS:
		depart = pnj.noeud_depart_effectif(
			pnj_doc, pnj.delai_restant(character, pnj_doc.get("_id"), quetes.now_epoch()),
			contexte)
		reponse["pnj_marque"] = pnj.marque_noeud(pnj_doc, depart, contexte)
	reponse["lieux_marques"] = indicateurs.marques_lieux(character)
	# Fiche (XP, niveau, points, « 📖 Apprendre ») : seulement quand un service a bougé le
	# personnage (quête/course/rang → `fiche_actives`, don/remise → `inventaire_payload`) ;
	# une réplique simple ne paie pas ce recalcul.
	if "fiche_actives" in reponse or "inventaire_payload" in reponse:
		reponse["fiche"] = fiche_util.fiche_resync(character, get_doc, find_docs)
	# Une ACTION peut changer les conditions de présence des PNJ du lieu (une escorte acceptée
	# emmène Aélis hors des Archives) : lignes 🗣 recalculées, sinon la sienne resterait
	# cliquable et répondrait « Personne à qui parler ici ». Une réplique simple n'y touche pas.
	if action:
		reponse.update(pnjs_presents_resync(character))
	return reponse


def _resoudre_vente(character: dict, pnj_doc: dict, action: dict, contexte: dict,
					reponse: dict) -> str | None:
	"""Service `vente` (op `acheter`) : l'article désigné par `action.item`, à son prix FIXE,
	au sac du principal. Séquence du `don` : trophée présent, charge, débit, puis remise ; un
	refus ne touche à rien. Placeholders {objet}, {prix} et {trophee} posés pour toutes les issues.

	Article à TROPHÉE (`trophee: "item:…"`) : un exemplaire laissé au vendeur, pris dans les
	sacs de l'expédition, principal EN TÊTE (Convention §7) puis compagnons, montures et
	contenants (`_sacs_remise`) — une aile de dragon voyage souvent sur la mule. Absent ⇒
	`sans_trophee`. La charge du principal compte ce que le trophée libère de SON sac."""
	article = pnj.article_en_vente(pnj_doc, action.get("item"))
	if action.get("op") != "acheter" or not article:
		raise HTTPException(status_code=422, detail="Ce personnage ne vend pas cet objet.")
	item_doc = get_doc(article["item"])
	if not item_doc:
		raise HTTPException(status_code=422, detail="Objet introuvable.")
	noeuds = ((pnj_doc.get("services") or {}).get("vente") or {}).get("noeuds") or {}
	contexte["placeholders"]["objet"] = item_doc.get("nom", article["item"])
	contexte["placeholders"]["prix"] = traversee_util.texte_bourse(article["cout_cuivre"])
	trophee = article["trophee"]
	sacs, libere = [], 0.0
	if trophee:
		contexte["placeholders"]["trophee"] = _nom_item(trophee)
		sacs = _sacs_remise(character, recrutement.porteurs_effectifs(character, get_doc))
		# Le premier exemplaire retiré est celui du sac du principal, s'il en porte un.
		ref = next((r for r in character.get("inventaire") or [] if item_ref_id(r) == trophee), None)
		libere = item_ref_weight(ref) if ref is not None else 0.0
	poids = tirer_poids(item_doc)
	if trophee and quetes.compter_sacs(sacs, trophee) < 1:
		suivant = noeuds.get("sans_trophee")
	elif carried_weight(character) - libere + poids > charge_max_of(character):
		suivant = noeuds.get("trop_charge")
	elif article["cout_cuivre"] > 0 and debit_character(character, article["cout_cuivre"]) is None:
		# Bourse trop légère : debit_character n'a pas muté les fonds, rien n'est sauvé.
		suivant = noeuds.get("sans_fonds")
	else:
		touches = []
		if trophee:
			_, touches = quetes.retirer_items_sacs(sacs, trophee, 1)
			touches = _reporter_remise(character, sacs, touches)
		pnj.appliquer_don(character, article["item"], [poids])
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		_sauver_porteurs(touches)
		suivant = noeuds.get("fait")
		reponse["vente"] = {
			"item": article["item"],
			"nom": item_doc.get("nom"),
			"icon": item_doc.get("icon"),
			"cout": article["cout_cuivre"],
			"trophee": contexte["placeholders"].get("trophee"),
		}
		reponse["inventaire_payload"] = _inventory_payload(character)
	reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
	return suivant


def _resoudre_rachat(character: dict, pnj_doc: dict, action: dict, contexte: dict,
					 reponse: dict) -> str | None:
	"""Service `rachat` (op `vendre`) : le collectionneur paie à prix fixe les pièces qu'il
	recherche, prises dans les sacs du groupe (principal en tête, `_sacs_remise`). Avec
	`action.item`, un exemplaire de cet article ; sans, TOUS les exemplaires de tous ses
	articles. Une pièce signée est payée avec sa prime (`pnj.prix_rachat`). Rien ⇒ `sans_objet`."""
	if action.get("op") != "vendre":
		raise HTTPException(status_code=422, detail="Ce personnage ne rachète pas cela.")
	if action.get("item") is not None:
		article = pnj.article_rachete(pnj_doc, action.get("item"))
		if not article:
			raise HTTPException(status_code=422, detail="Ce personnage ne rachète pas cet objet.")
		articles, un_seul = [article], True
	else:
		articles, un_seul = pnj.articles_rachetes(pnj_doc), False
	noeuds = ((pnj_doc.get("services") or {}).get("rachat") or {}).get("noeuds") or {}
	sacs = _sacs_remise(character, recrutement.porteurs_effectifs(character, get_doc))
	vendus, total, signees, touches_idx = [], 0, 0, set()
	for article in articles:
		while True:
			place = pnj.exemplaire_a_racheter(sacs, article["item"], item_ref_id)
			if place is None:
				break
			i, j = place
			ref = sacs[i]["inventaire"].pop(j)
			if i > 0:
				touches_idx.add(i)
			total += pnj.prix_rachat(article, ref)
			signees += int(isinstance(ref, dict) and isinstance(ref.get("chasse"), dict))
			vendus.append(_nom_item(article["item"]))
			if un_seul:
				break
	contexte["placeholders"]["objet"] = ", ".join(dict.fromkeys(vendus)) or (
		_nom_item(articles[0]["item"]) if articles else "")
	contexte["placeholders"]["prix"] = traversee_util.texte_bourse(total)
	if not vendus:
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
		return noeuds.get("sans_objet")
	touches = _reporter_remise(character, sacs, [sacs[i] for i in sorted(touches_idx)])
	credit_character(character, total)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	_sauver_porteurs(touches)
	reponse["rachat"] = {"nom": contexte["placeholders"]["objet"], "nombre": len(vendus),
						 "prix": total, "signee": signees > 0}
	reponse["inventaire_payload"] = _inventory_payload(character)
	reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
	return noeuds.get("fait")


def _resoudre_enseignement(character: dict, pnj_doc: dict, op: str, reponse: dict) -> str | None:
	"""Service `enseignement` : un MAÎTRE transmet `services.enseignement.sort`, seule voie
	d'apprentissage d'un sort `enseignement` (aucun grimoire). MÊMES règles que
	`/api/apprendre_sort` (`sorts.verifier_apprentissage`), grimoire excepté ; un sort qui en
	`ameliore` un autre le remplace. Nœuds de résultat : `appris` / `refus`."""
	conf = (pnj_doc.get("services") or {}).get("enseignement") or {}
	noeuds = conf.get("noeuds") or {}
	if op != "apprendre":
		raise HTTPException(status_code=422, detail="Action d'enseignement inconnue.")
	sort = sorts_util.normaliser_sort(get_doc(conf.get("sort")))
	if not sort:
		raise HTTPException(status_code=422, detail="Sort introuvable")
	refus = sorts_util.verifier_apprentissage(character, sort, get_doc("rules:vocations"))
	if refus:
		reponse["enseignement"] = {"refus": refus[1]}
		return noeuds.get("refus")
	sorts_util.appliquer_apprentissage(character, sort)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	reponse["enseignement"] = {"appris": {"nom": sort["nom"], "icon": sort["icon"]}}
	# Onglet ⚡, points et barre d'action (le sort remplacé y change de case) — Convention §10.
	reponse["fiche"] = fiche_util.fiche_resync(character, get_doc, find_docs)
	return noeuds.get("appris")


def _resoudre_transport(character: dict, pnj_doc: dict, lieu_doc: dict, op: str,
						reponse: dict) -> tuple[str | None, dict]:
	"""Exécute une action du service `transport` : renvoie (nœud de résultat, placeholders
	que ce nœud peut citer).

	`accepter` : le donneur remet la cargaison (refus si le sac ne suit pas).
	`livrer`   : le destinataire prend livraison — refus si le joueur ne porte plus tout. Il
	             paie et fait remonter sa recommandation chez le donneur (+1 relation), SAUF
	             pour une course `retour` : il ne fait alors que prendre la marchandise.
	`rapporter`: le donneur d'une course `retour` solde lui-même (XP, prime, items — la carte
	             d'aventurier) une fois la livraison faite.
	Les autres opérations (proposer/informer) sont de simples `next` conditionnés côté
	donnée : elles n'arrivent jamais ici."""
	noeuds = ((pnj_doc.get("services") or {}).get("transport") or {}).get("noeuds") or {}

	if op == "accepter":
		offre = transport.offre_courante(character, lieu_doc)
		if not offre:
			raise HTTPException(status_code=422, detail="Aucune course à prendre ici.")
		# Calculés AVANT la mutation : l'offre disparaît du lieu une fois acceptée, mais le
		# nœud « voilà la marchandise » doit encore pouvoir citer le délai et la destination.
		dits = _placeholders_offre(offre, lieu_doc)
		poids = transport.poids_cargaison(offre.get("cargaison") or [])
		if carried_weight(character) + poids > charge_max_of(character):
			# Surcharge : rien remis, l'offre reste sur la table.
			return noeuds.get("trop_charge"), dits
		q = transport.accepter_transport(character, offre)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		reponse["transport"] = {"accepte": q.get("titre"), "expire_at": q.get("expire_at")}
		reponse["inventaire_payload"] = _inventory_payload(character)
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		return noeuds.get("accepte"), dits

	if op == "livrer":
		q = transport.transport_a_livrer(character, lieu_doc.get("_id"))
		if not q:
			raise HTTPException(status_code=422, detail="Aucune livraison attendue ici.")
		giver_doc = get_doc(q.get("giver")) if q.get("giver") else None
		rec = q.get("recompenses") or {}
		expediteur = lieu_label(giver_doc) or "l'expéditeur"
		dits = {
			"destination": lieu_label(lieu_doc),
			# {expediteur} = l'enseigne d'où part la marchandise ; {donneur} = qui l'a confiée.
			"expediteur": expediteur,
			"donneur": _nom_pnj(q.get("giver")) or expediteur,
			"colis": len(q.get("cargaison") or []),
			"xp": rec.get("xp", 0),
			"prime": rec.get("cuivre", 0),
		}
		# La cargaison peut voyager sur un compagnon ou une monture (principal EN TÊTE, §7).
		# ⚠️ Ces MÊMES dicts sont repassés au solde et à la fin de contrat (un seul dict par doc).
		groupe = recrutement.groupe_effectif(character, get_doc)
		touches: list = []
		sacs = _sacs_remise(character, groupe + montures.montures_porteuses(character, get_doc))
		if not transport.livrer_transport(character, q, sacs[1:], touches):
			# Cargaison incomplète (vendue, jetée) : la quête reste active, le délai court.
			return noeuds.get("incomplet"), dits
		touches = _reporter_remise(character, sacs, touches)
		if q.get("retour"):
			# Course à retour : le destinataire prend la marchandise mais ne paie pas — tout se
			# solde chez le donneur, à qui il faut aller rendre compte.
			recap = transport.livrer_en_attente_de_retour(character, q, lieu_doc, get_doc, save_doc)
			if save_doc(character) is None:
				raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
			_sauver_porteurs(touches)
			reponse["transport"] = {"remis": q.get("titre"), "en_rayon": sum(recap["rayon"].values())}
			reponse["inventaire_payload"] = _inventory_payload(character)
			reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
			# Le nœud de reçu, à défaut celui de livraison (les tenanciers génériques n'en ont
			# qu'un : la plupart des courses se paient sur place).
			return noeuds.get("livre_retour") or noeuds.get("livre"), dits
		# Le doc `relation` est annexe (hors character) : reussir_transport le persiste, le
		# character est sauvé juste après — un conflit sur la relation n'annule pas la livraison.
		recap = transport.reussir_transport(character, q, lieu_doc, get_doc, save_doc,
											compagnons=groupe)
		focalisation.effacer_si_quete(character, q.get("id"))
		libres = _cloturer_contrats(character, lieu_doc, compagnons=groupe)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		_sauver_porteurs(touches)
		_sauver_compagnie(recap)
		_sauver_contrats(libres, reponse, character)
		reponse["transport"] = {
			"livre": q.get("titre"),
			"xp": recap["xp"].get("xp_gain", 0),
			"niveau_up": recap["xp"].get("niveau_up", False),
			"xp_compagnie": _xp_compagnie(recap),
			"relation": recap["relation"],
			# Nombre de colis effectivement montés en rayon (le reste part en arrière-boutique).
			"en_rayon": sum(recap["rayon"].values()),
		}
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
		reponse["vitals"] = _vitals_payload(character)
		reponse["inventaire_payload"] = _inventory_payload(character)
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		reponse["focalisation"] = focalisation.payload_client(character, get_doc)
		# Le doc `relation` du donneur vient de monter : l'onglet 🤝 est rendu 100 % client, il
		# faut lui renvoyer le payload complet (comme le fait /api/marchander), sinon il resterait
		# sur celui injecté au chargement de /play.
		reponse["relations_lieux"] = relations_lieux_payload(character)
		return noeuds.get("livre"), dits

	if op == "rapporter":
		q = transport.retour_attendu(character, lieu_doc.get("_id"))
		if not q:
			raise HTTPException(status_code=422, detail="Aucune course à rapporter ici.")
		rec = q.get("recompenses") or {}
		dest_id = (q.get("objectif") or {}).get("cible")
		dest_doc = get_doc(dest_id) if dest_id else None
		dits = {
			# Le donneur peut citer celle qui a pris livraison (« {destinataire} a sa viande »).
			"destination": lieu_label(dest_doc, dest_id or ""),
			"destinataire": _nom_pnj(dest_id) or lieu_label(dest_doc, dest_id or ""),
			"colis": len(q.get("cargaison") or []),
			"xp": rec.get("xp", 0),
			"prime": rec.get("cuivre", 0),
		}
		recap = transport.rapporter_transport(character, q, get_doc, save_doc)
		focalisation.effacer_si_quete(character, q.get("id"))
		libres = _cloturer_contrats(character, lieu_doc)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		_sauver_compagnie(recap)
		_sauver_contrats(libres, reponse, character)
		# Les items de récompense (la carte d'aventurier) sont entrés au sac avec la prime.
		# `resolve_item_ref` — pas `get_doc` — pour que le toast porte le nom de l'INSTANCE :
		# « Carte d'aventurier (Auxerre) », pas le nom nu du doc générique.
		reponse["transport"] = {
			"livre": q.get("titre"),
			"xp": recap["xp"].get("xp_gain", 0),
			"niveau_up": recap["xp"].get("niveau_up", False),
			"xp_compagnie": _xp_compagnie(recap),
			"relation": recap["relation"],
			"items": [
				(resolve_item_ref(ref) or {}).get("nom") or item_ref_id(ref)
				for ref in (rec.get("items") or [])
			],
		}
		# Inscription à la guilde portée par la récompense (première mission) : MÊME payload
		# que la promotion du comptoir, donc le client n'a rien de neuf à savoir — toast +
		# `updateRang(meilleur, detail)`. Émis seulement si le rang a réellement bougé.
		if recap.get("rang"):
			rangs_guilde = character.get("rangs_guilde") or {}
			reponse["rang"] = {
				"promu": recap["rang"],
				"meilleur": chasse.meilleur_rang(rangs_guilde),
				"detail": chasse.rangs_guilde_title(rangs_guilde, get_doc),
			}
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
		reponse["vitals"] = _vitals_payload(character)
		reponse["inventaire_payload"] = _inventory_payload(character)
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		reponse["focalisation"] = focalisation.payload_client(character, get_doc)
		reponse["relations_lieux"] = relations_lieux_payload(character)
		return noeuds.get("rapporte"), dits

	raise HTTPException(status_code=422, detail="Action de transport inconnue.")


def _placeholders_rang(q: dict, rang_courant: str) -> dict:
	"""Placeholders qu'un nœud du service `rang` peut citer : espèce et lieu de l'élite à
	traquer, rang courant, rang visé et XP de récompense."""
	obj = q.get("objectif", {}) or {}
	espece_doc = get_doc(obj.get("cible")) if obj.get("cible") else None
	lieu_cible = get_doc(obj.get("lieu")) if obj.get("lieu") else None
	rec = q.get("recompenses") or {}
	return {
		"espece": (espece_doc or {}).get("nom") or (obj.get("cible") or "").split(":", 1)[-1],
		"lieu": lieu_label(lieu_cible, obj.get("lieu") or ""),
		"rang": rang_courant,
		"rang_vise": q.get("rang_vise") or chasse.rang_suivant(rang_courant),
		"xp": rec.get("xp", 0),
	}


def _resoudre_rang(character: dict, pnj_doc: dict, lieu_doc: dict, op: str,
				   reponse: dict) -> tuple[str | None, dict]:
	"""Exécute une action du service `rang` du comptoir de guilde :
	`accepter` : le maître d'armes confie l'épreuve de rang offerte (chasse à l'élite).
	`rapporter`: il solde une épreuve accomplie → promotion de rang (par cité) + XP + prime.
	Renvoie (nœud de résultat, placeholders que ce nœud peut citer)."""
	noeuds = ((pnj_doc.get("services") or {}).get("rang") or {}).get("noeuds") or {}
	cite = lieu_doc.get("lieu_parent")

	if op == "accepter":
		offre = chasse.offre_rang_courante(character, lieu_doc)
		if not offre:
			raise HTTPException(status_code=422, detail="Aucune épreuve de rang à prendre ici.")
		# Calculés AVANT la mutation : l'offre est vidée à l'acceptation, mais le nœud de résultat
		# doit encore pouvoir nommer la cible et le rang visé.
		dits = _placeholders_rang(offre, chasse.rang_de(character, cite))
		q = chasse.accepter_rang(character)
		if not q:
			raise HTTPException(status_code=422, detail="Aucune épreuve de rang à prendre ici.")
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		reponse["rang"] = {"accepte": q.get("titre")}
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		return noeuds.get("accepte"), dits

	if op == "rapporter":
		q = chasse.rang_a_rapporter(character, cite)
		if not q:
			raise HTTPException(status_code=422, detail="Aucune épreuve de rang à solder ici.")
		dits = _placeholders_rang(q, chasse.rang_de(character, cite))
		resultat = chasse.solder_rang(character, q.get("id") or q.get("_id"))
		if not resultat:
			raise HTTPException(status_code=422, detail="Épreuve de rang non accomplie.")
		libres = _cloturer_contrats(character, lieu_doc)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		_sauver_compagnie(resultat["recompenses"])
		_sauver_contrats(libres, reponse, character)
		# L'épreuve réussie monte la réputation chez son donneur. ⚠️ APRÈS le save autoritatif :
		# la quête a quitté `quetes_actives` en base, un 409 rejoué ne peut pas payer deux fois.
		relation_gain = quetes.recompenser_donneur(
			character, get_doc(q.get("giver")) if q.get("giver") else None, get_doc, save_doc)
		# Le rang affiché est désormais le NOUVEAU (après promotion).
		dits["rang"] = resultat["promu"]
		rangs_guilde = character.get("rangs_guilde") or {}
		reponse["rang"] = {
			"promu": resultat["promu"],
			"xp": resultat["recompenses"]["xp"].get("xp_gain", 0),
			"niveau_up": resultat["recompenses"]["xp"].get("niveau_up", False),
			"xp_compagnie": _xp_compagnie(resultat["recompenses"]),
			# Le MEILLEUR rang toutes villes confondues + son détail : même calcul que /play
			# (utils/chasse), pour que la carte du joueur se resynchronise sans reload — une
			# promotion à Rhemi ne fait pas forcément remonter l'affichage si Auxerre est
			# déjà mieux classée.
			"meilleur": chasse.meilleur_rang(rangs_guilde),
			"detail": chasse.rangs_guilde_title(rangs_guilde, get_doc),
		}
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
		reponse["vitals"] = _vitals_payload(character)
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		# ⚠️ Seulement en cas de gain : ce payload relit tous les docs relation + un doc lieu
		# COMPLET par lieu connu (cf. la branche `livrer` du transport, même motif).
		if relation_gain is not None:
			reponse["relations_lieux"] = relations_lieux_payload(character)
		return noeuds.get("rapporte"), dits

	if op == "apporter":
		spec = chasse.apport_spec(pnj_doc)
		if not spec or not chasse.apport_offert(character, cite, spec):
			raise HTTPException(status_code=422, detail="Aucune épreuve d'apport à solder ici.")
		# Principal EN TÊTE puis ses porteurs (compagnons, montures) : à égalité, c'est le sac du
		# joueur qui se vide (§7). ⚠️ Les MÊMES dicts de compagnons servent au solde et à la fin
		# de contrat : un seul dict par doc `aventurier:*`.
		groupe = recrutement.groupe_effectif(character, get_doc)
		sacs = _sacs_remise(character, groupe + montures.montures_porteuses(character, get_doc))
		i = chasse.sac_avec_apport(sacs, spec)
		if i is None:
			raise HTTPException(status_code=422, detail="Vous n'avez rien de ce qui est demandé.")
		objet_id = chasse.retirer_objet_apport(sacs[i], spec)
		touches = _reporter_remise(character, sacs, [sacs[i]])
		resultat = chasse.solder_apport(character, cite, spec, compagnons=groupe)
		libres = _cloturer_contrats(character, lieu_doc, compagnons=groupe)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		# ⚠️ Le sac d'un PORTEUR après le save autoritatif, best-effort : le rang atteint referme
		# l'apport (`apport_offert`), un échec ici laisse au pire l'objet dans la sacoche — jamais un
		# second rang.
		_sauver_porteurs(touches)
		_sauver_compagnie(resultat["recompenses"])
		_sauver_contrats(libres, reponse, character)
		relation_gain = quetes.recompenser_donneur(character, lieu_doc, get_doc, save_doc)
		rec = spec.get("recompenses") or {}
		dits = {
			"rang": resultat["promu"],
			"rang_vise": resultat["promu"],
			"objet": (get_doc(objet_id) or {}).get("nom") or objet_id,
			"xp": rec.get("xp", 0),
			"prime": rec.get("cuivre", 0),
		}
		rangs_guilde = character.get("rangs_guilde") or {}
		reponse["rang"] = {
			"promu": resultat["promu"],
			"xp": resultat["recompenses"]["xp"].get("xp_gain", 0),
			"niveau_up": resultat["recompenses"]["xp"].get("niveau_up", False),
			"xp_compagnie": _xp_compagnie(resultat["recompenses"]),
			"meilleur": chasse.meilleur_rang(rangs_guilde),
			"detail": chasse.rangs_guilde_title(rangs_guilde, get_doc),
		}
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
		reponse["vitals"] = _vitals_payload(character)
		reponse["inventaire_payload"] = _inventory_payload(character)
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		if relation_gain is not None:
			reponse["relations_lieux"] = relations_lieux_payload(character)
		return noeuds.get("apporte"), dits

	raise HTTPException(status_code=422, detail="Action de rang inconnue.")


def _placeholders_commission(q: dict) -> dict:
	"""Placeholders qu'un nœud du service `commission` peut citer : l'espèce à éradiquer, la
	salle du donjon où elle tient ses galeries, et l'XP promise. Mêmes clés que le service
	`rang` (`{espece}`/`{lieu}`/`{xp}`) — c'est le même geste, traquer une élite désignée."""
	obj = (q or {}).get("objectif") or {}
	espece_doc = get_doc(obj.get("cible")) if obj.get("cible") else None
	lieu_cible = get_doc(obj.get("lieu")) if obj.get("lieu") else None
	rec = (q or {}).get("recompenses") or {}
	return {
		"espece": (espece_doc or {}).get("nom") or (obj.get("cible") or "").split(":", 1)[-1],
		"lieu": lieu_label(lieu_cible, obj.get("lieu") or ""),
		"xp": rec.get("xp", 0),
		"prime": rec.get("cuivre", 0),
	}


def _resoudre_commission(character: dict, pnj_doc: dict, lieu_doc: dict, op: str,
						 reponse: dict) -> tuple[str | None, dict]:
	"""Exécute une action du service `commission` (maître de guilde) :
	`accepter` : il confie une commission d'éradication (quête `chasse` visant une salle de
	  donjon — c'est elle qui, seule, ouvrira la porte gardée du donjon).
	`rapporter`: il solde une commission accomplie → XP + prime (aucune promotion de rang,
	  contrairement au service `rang` : une commission paie, elle n'élève pas).
	Renvoie (nœud de résultat, placeholders que ce nœud peut citer). Miroir de `_resoudre_rang`."""
	commission_conf = (pnj_doc.get("services") or {}).get("commission") or {}
	noeuds = commission_conf.get("noeuds") or {}
	donjon_docs = donjon.donjons_du_service(commission_conf, get_doc)
	if not donjon_docs:
		raise HTTPException(status_code=422, detail="Ce personnage ne mandate aucune commission.")

	if op == "accepter":
		# ⚠️ L'offre est RETIRÉE ici (`offre_commission_pour` la rebâtit à chaque appel, elle
		# n'est jamais mémorisée) : la cible acceptée est celle de CE tirage, pas celle que le
		# joueur croyait avoir lue au nœud précédent s'il a rechargé entre-temps. Assumé — le
		# nœud de résultat récite la cible réellement engagée.
		offre = donjon.offre_commission_parmi(character, lieu_doc, donjon_docs, get_doc, find_docs)
		if not offre:
			raise HTTPException(status_code=422, detail="Aucune commission à prendre ici.")
		dits = _placeholders_commission(offre)
		q = donjon.accepter_commission(character, offre)
		if not q:
			raise HTTPException(status_code=422, detail="Aucune commission à prendre ici.")
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		reponse["commission"] = {"accepte": q.get("titre")}
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		return noeuds.get("accepte"), dits

	if op == "rapporter":
		q = donjon.commission_a_rapporter(character)
		if not q:
			raise HTTPException(status_code=422, detail="Aucune commission à solder ici.")
		# Calculés AVANT la mutation : la quête quitte `quetes_actives` au soldement, mais le
		# nœud de résultat doit encore pouvoir nommer la bête et la prime.
		dits = _placeholders_commission(q)
		resultat = donjon.solder_commission(character, q.get("id") or q.get("_id"))
		if not resultat:
			raise HTTPException(status_code=422, detail="Commission non accomplie.")
		libres = _cloturer_contrats(character, lieu_doc)
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		_sauver_compagnie(resultat["recompenses"])
		_sauver_contrats(libres, reponse, character)
		# Même chokepoint que le tableau et l'épreuve de rang : le +1 va au DONNEUR de la
		# commission (le bureau du maître), que `relation_lieu` route vers son comptoir.
		relation_gain = quetes.recompenser_donneur(
			character, get_doc(q.get("giver")) if q.get("giver") else None, get_doc, save_doc)
		reponse["commission"] = {
			"rapporte": q.get("titre"),
			"xp": resultat["recompenses"]["xp"].get("xp_gain", 0),
			"niveau_up": resultat["recompenses"]["xp"].get("niveau_up", False),
			"xp_compagnie": _xp_compagnie(resultat["recompenses"]),
		}
		reponse["purse"] = cuivre_to_purse(money_to_cuivre(character))
		reponse["vitals"] = _vitals_payload(character)
		reponse["fiche_actives"], reponse["fiche_terminees"] = quetes.fiche_details(character)
		if relation_gain is not None:
			reponse["relations_lieux"] = relations_lieux_payload(character)
		return noeuds.get("rapporte"), dits

	raise HTTPException(status_code=422, detail="Action de commission inconnue.")


def _declencher_combat_donjon(character: dict, lieu_garde: dict) -> str | None:
	"""Ouvre le combat d'une salle de donjon, et renvoie son id (None si le donjon n'a rien à
	opposer). Miroir SIMPLIFIÉ de `routers.combat.start_combat` — trois différences assumées :

	· le pool d'espèces vient du doc `donjon:*` (curaté), pas des zones du lieu ;
	· l'élite de la commission est GARANTIE présente, là où `start_combat` ne la marque que si
	  le tirage naturel l'a fait apparaître (ici, franchir la porte EST l'événement de chasse) ;
	· aucune furtivité d'entrée : on descend par un escalier gardé, annoncé, pas en embuscade.

	Anti-doublon repris tel quel : un combat déjà actif est REPRIS plutôt que doublé, sinon
	repasser devant le gardien laisserait des combats orphelins en base."""
	en_cours = _combat_actif(character)
	if en_cours:
		return en_cours

	donjon_doc = donjon.donjon_de_lieu(lieu_garde.get("_id"), find_docs)
	if not donjon_doc:
		return None
	pool_especes = donjon.especes_de_salle(donjon_doc, lieu_garde["_id"], get_doc)
	if not pool_especes:
		return None

	compagnons = recrutement.groupe_effectif(character, get_doc)
	montures_groupe = montures.montures_effectives(character, get_doc)
	# SECOURS : des aventuriers attendus DANS cette salle y sont retrouvés (rendez-vous de
	# donjon). Character d'abord (autoritatif, 409), docs `protege:*` ensuite.
	if donjon.proteges_admis(lieu_garde):
		retrouves = escorte.rencontres_en_combat(character, lieu_garde["_id"], get_doc)
		if retrouves:
			if save_doc(character) is None:
				raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
			for doc in retrouves:
				save_doc(doc)
	# Une salle peut laisser les personnes escortées à la porte (`proteges_restent_dehors`).
	proteges_groupe = (escorte.proteges_effectifs(character, get_doc)
					   if donjon.proteges_admis(lieu_garde) else [])
	# Espèces, fourchette de grade (vaut pour TOUTE la salle, escorte de l'élite comprise) et
	# effectif (écrit, sinon un monstre de plus par tranche de deux compagnons — ni montures
	# ni personnes escortées, qui ne combattent pas) : règle partagée avec les étages.
	monstres = donjon.monstres_de_salle(
		donjon_doc, lieu_garde["_id"], find_docs({"type": "profil"}) or [],
		len(compagnons), get_doc, instantiate_monsters)
	if not monstres:
		return None

	# L'élite mandatée, imposée sur le premier monstre de son espèce — et à défaut sur le
	# premier tout court : sans elle le joueur nettoierait la salle sans jamais pouvoir
	# compléter sa commission (le combat est à usage unique, il n'y a pas de seconde chance).
	q = donjon.imposer_elite_commission(
		character, monstres, lieu_garde["_id"], pool_especes, get_doc, build_monster_snapshot)
	narration = q.get("narration") if q else None

	combat_doc = create_combat_doc(
		character, monstres, list(lieu_garde.get("tags") or []),
		lieu_garde.get("image", ""), battle_map=lieu_garde,
		compagnons=compagnons, montures=montures_groupe, proteges=proteges_groupe,
	)
	# ⚠️ Le seul endroit du jeu qui sache qu'on entre PAR UNE PORTE gardée. `finalize_combat`
	# ne peut pas le déduire de `battle_map_id` : une salle de donjon reste tirable comme
	# décor de combat ordinaire (`select_battle_map`), et une escarmouche en forêt tombée sur
	# la même carte marquerait alors une victoire de donjon qui n'a pas eu lieu.
	combat_doc["salle_gardee"] = lieu_garde["_id"]
	if narration:
		combat_doc["chasse_narration"] = narration
	resolve_first_turns(combat_doc)
	if combat_doc["status"] != "active":
		finalize_combat(combat_doc)
	save_doc(combat_doc)
	return combat_doc["_id"]


def _choix_arene(character: dict, pnj_doc: dict, noeud: dict | None) -> None:
	"""Remplace, dans le nœud RENDU, le choix gabarit `services.arene.choix` par une réplique par affiche que le rang
	du personnage lui ouvre aujourd'hui (`arene.choix_affiches`, même mécanique que `_choix_portail`)."""
	conf = (pnj_doc.get("services") or {}).get("arene")
	if not conf or not noeud:
		return
	gabarit = conf.get("choix", "combat")
	idx = next((i for i, c in enumerate(noeud.get("choix") or []) if c.get("id") == gabarit), None)
	if idx is None:
		return
	ouvertes = arene.affiches_ouvertes(character, get_doc(conf.get("arene")) or {},
									   calendrier.jour_absolu(quetes.now_epoch()))
	noeud["choix"][idx:idx + 1] = arene.choix_affiches(gabarit, noeud["id"], ouvertes)


def _resoudre_arene(character: dict, pnj_doc: dict, op: str, saisie, reponse: dict) -> str | None:
	"""Service `arene` : `combattre` (l'affiche du jour nommée par `saisie`) ou `jeux` (l'étape suivante des grands
	jeux). Tout est revérifié ici — rang, jour, affiche. Renvoie le nœud de résultat ; `combat_id` dans la réponse.

	⚠️ Ordre des écritures : le combat est PRÊT, le personnage est sauvé (jour pris, 409), puis le combat. Un combat
	déjà actif est repris, sans prendre le jour."""
	conf = (pnj_doc.get("services") or {}).get("arene") or {}
	noeuds = conf.get("noeuds") or {}
	arene_doc = get_doc(conf["arene"]) if conf.get("arene") else None
	if not arene_doc or op not in ("combattre", "jeux"):
		raise HTTPException(status_code=422, detail="Ce personnage ne tient aucune arène.")
	en_cours = _combat_actif(character)
	if en_cours:
		reponse["combat_id"] = en_cours
		return noeuds.get("entre")
	now = quetes.now_epoch()
	jour = calendrier.jour_absolu(now)
	if arene.deja_combattu(character, arene_doc["_id"], jour):
		return noeuds.get("deja")
	edition = etape = None
	if op == "jeux":
		edition = arene.edition_des_jeux(arene_doc, calendrier.events_du_monde(find_docs), now,
										 calendrier.events_forces(character))
		etape = arene.etape_des_jeux(character, arene_doc, edition)
		affiche = arene.affiche_des_jeux(arene_doc, edition, etape) if etape is not None else None
	else:
		affiche = next((a for a in arene.affiches_ouvertes(character, arene_doc, jour) if a["id"] == saisie), None)
	if not affiche:
		# L'affiche a tourné (minuit de Telluris), les jeux sont finis, ou le rang manque.
		return noeuds.get("refus")
	salle = get_doc(affiche.get("lieu"))
	compagnons = recrutement.groupe_effectif(character, get_doc)
	monstres = arene.monstres_de(affiche, find_docs({"type": "profil"}) or [], len(compagnons), get_doc,
								 instantiate_monsters) if salle else []
	if not monstres:
		raise HTTPException(status_code=422, detail="Les cages sont vides.")
	# Les personnes escortées restent dans les gradins : le sable est aux combattants.
	combat_doc = create_combat_doc(
		character, monstres, list(salle.get("tags") or []), salle.get("image", ""), battle_map=salle,
		compagnons=compagnons, montures=montures.montures_effectives(character, get_doc), proteges=[])
	combat_doc["arene"] = arene.bloc_combat(arene_doc, affiche, monstres, edition, etape)
	arene.noter_combat(character, arene_doc["_id"], jour)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	resolve_first_turns(combat_doc)
	if combat_doc["status"] != "active":
		finalize_combat(combat_doc)
	save_doc(combat_doc)
	reponse["combat_id"] = combat_doc["_id"]
	return noeuds.get("entre")


def _combat_actif(character: dict) -> str | None:
	"""Le combat encore ouvert de ce personnage : on le REPREND plutôt que d'en doubler un."""
	return next((c["_id"] for c in find_docs({"type": "combat", "user_id": character["user_id"]}) or []
				 if c.get("character_id") == character["_id"] and c.get("status") == "active"), None)


def _resoudre_acces(current_user: dict, character: dict, pnj_doc: dict, lieu_doc: dict,
					 op: str, reponse: dict) -> tuple[str | None, dict]:
	"""Exécute l'action `passer` du service `acces` (PNJ gardien d'un lieu). Miroir strict de
	`_resoudre_rang`. Renvoie (nœud de résultat, placeholders que ce nœud peut citer).

	DEUX natures de porte, selon le lieu gardé :
	· un lieu EXPLORABLE → on pose un laissez-passer, et le lieu apparaît dans la liste des
	  sous-lieux (comportement d'origine : le temple-portail de Saint-Austrelin) ;
	· une SALLE DE DONJON (`categorie:"battle_map"`) → il n'y a rien à « visiter » (ni
	  `connection`, ni grille d'exploration, ni zones) : franchir la porte OUVRE LE COMBAT.
	  Aucun laissez-passer n'est donc posé — chaque descente est un engagement neuf."""
	acces_conf = (pnj_doc.get("services") or {}).get("acces") or {}
	noeuds = acces_conf.get("noeuds") or {}
	lieu_garde = get_doc(acces_conf["lieu"]) if acces_conf.get("lieu") else None
	if not lieu_garde:
		raise HTTPException(status_code=422, detail="Ce personnage ne garde aucun accès.")
	dits = {"portail": lieu_label(lieu_garde)}

	if op == "passer":
		if acces.laissez_passer_valide(character, lieu_garde):
			return noeuds.get("deja"), dits
		ok, _raison = acces.acces_autorise(character, lieu_garde, get_doc)
		if not ok:
			return noeuds.get("refus"), dits
		# Un étage de donjon à étages se franchit par sa connexion (`move_character`) : le
		# gardien pose le laissez-passer, comme devant un lieu explorable.
		if (lieu_garde.get("categorie") == "battle_map"
				and not donjon.donjon_a_etages_de(lieu_garde, find_docs)):
			# ⚠️ `_declencher_combat_donjon` SAUVEGARDE le doc combat, jamais le character :
			# rien n'a été muté sur lui (aucun laissez-passer posé), il n'y a donc rien à
			# persister ici — et surtout rien à écraser sur un `_rev` déjà relu.
			combat_id = _declencher_combat_donjon(character, lieu_garde)
			if not combat_id:
				raise HTTPException(status_code=422,
									detail="Ce passage ne mène à aucun danger connu.")
			reponse["combat_id"] = combat_id
			return noeuds.get("ouvre"), dits
		acces.poser_laissez_passer(character, lieu_garde, pnj_doc.get("_id"))
		if save_doc(character) is None:
			raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
		reponse["acces"] = {"lieu": lieu_garde.get("_id"), "nom": dits["portail"]}
		# Sans ceci le portail n'apparaîtrait qu'au prochain rechargement de /play : le
		# laissez-passer vient d'être posé, mais la liste des sous-lieux a été rendue à
		# l'ouverture de la page.
		reponse["links"] = get_lieu_links(current_user)
		return noeuds.get("ouvre"), dits

	raise HTTPException(status_code=422, detail="Action d'accès inconnue.")


@pnj_router.post("/intro/raison")
def intro_raison(
	current_user: Annotated[dict, Depends(get_current_user)],
	body: dict = Body(...)):
	"""Persiste la raison de la fuite choisie dans l'overlay d'intro. Body {"raison": id}.
	Renvoie le texte de suite propre à la raison (affiché avant « Prendre la route »)."""
	if not current_user:
		raise HTTPException(status_code=401, detail="Invalid session credentials")
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=406, detail="Aucun personnage sélectionné")

	if not intro.intro_en_cours(character):
		raise HTTPException(status_code=409, detail="Aucune introduction en cours.")
	lieu_doc = get_doc(character.get("cite", "")) or {}
	raison = intro.raison_valide(lieu_doc, body.get("raison"))
	if not raison:
		raise HTTPException(status_code=422, detail="Raison inconnue.")

	character["intro"]["raison"] = raison["id"]
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return {"raison": raison["id"], "texte_suite": raison.get("texte_suite", "")}
