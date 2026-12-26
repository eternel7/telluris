# routers/influence.py
# Antichambre d'une personnalité d'influence (utils/influence.py) : l'intermédiaire, présent dans son lieu,
# montre l'étape et un ou deux indices, propose les offres tirées à l'entrée, en confie une, et reçoit le
# rapport des quêtes `influence.RENDUES_ICI`. Transport, escorte et secours se soldent en arrivant à destination
# (chemins ordinaires de ces quêtes) ; une preuve à `rendus` se remet, se vend, se garde ou se détruit (`issue`),
# et une preuve gardée se monnaie une fois (`/influence/silence`) ; un interlocuteur y demande une faveur
# (`/influence/faveur`) ; l'abandon passe par `/api/quetes/abandonner` (Confiance −).
# Personnalité = doc `pnj:*` à bloc `influence`. Ouvert par un choix de dialogue `"influence": "pnj:…"` (hook comme `enigme`) ; RIEN n'est accordé
# par le choix : chaque requête revérifie le lieu et la présence de l'intermédiaire.

from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException

from db.config import find_docs, get_doc, save_doc
from routers.pnj import _inventory_payload, _pnj_du_lieu, pnjs_presents_resync
from routers.renseignement import piste_exacte
from utils import contenants, escorte, focalisation, indicateurs, influence, journal, portraits_pnj, quetes, rang_quete
from utils import recrutement, secours, transport
from utils.auth import get_current_user
from utils.lieux import connexions_du_lieu, get_lieu_links
from utils.characters import carried_weight, charge_max_of, credit_character, cuivre_to_purse, get_selected_character, money_to_cuivre
from utils import fiche as fiche_util

influence_router = APIRouter()


def _perso_et_personnalite(current_user: dict, pid) -> tuple:
	"""(personnage, doc personnalité) — 404 sans personnage ou personnalité, 403 hors de l'antichambre
	ou en l'absence de l'intermédiaire (présence repassée comme pour tout dialogue)."""
	character = get_selected_character(current_user)
	if not character:
		raise HTTPException(status_code=404, detail="Personnage introuvable")
	perso = get_doc(pid) if influence.id_personnalite(pid) else None
	if not influence.est_personnalite(perso):
		raise HTTPException(status_code=404, detail="Personne ne reçoit à ce nom.")
	b = influence.bloc_perso(perso)
	if character.get("lieu") != b.get("antichambre"):
		raise HTTPException(status_code=403, detail="Son antichambre n'est pas ici.")
	try:
		_pnj_du_lieu(character, b.get("intermediaire"))
	except HTTPException:
		raise HTTPException(status_code=403, detail="Personne ne vous reçoit en ce moment.")
	return character, perso


def _nom_cible(cible_id: str) -> str:
	doc = get_doc(cible_id) if cible_id else None
	return (doc or {}).get("label") or (doc or {}).get("nom") or str(cible_id).split(":", 1)[-1].replace("_", " ")


def _possible(character: dict, perso: dict):
	"""Filtre du TIRAGE : un secours n'est proposé que s'il y a quelqu'un à secourir à la portée du joueur."""
	def _fn(tpl: dict) -> bool:
		if tpl["objectif"]["type"] != "secours":
			return True
		b = influence.bloc_perso(perso)
		return bool(secours.candidats_ouverts(character, get_doc(b.get("antichambre")) or {}, {}, b.get("cite"),
											  find_docs, get_doc, quetes.now_epoch()))
	return _fn


def _accepter_personnes(character: dict, perso: dict, tpl: dict) -> tuple:
	"""(quête, docs `protege:*` à persister APRÈS le personnage) d'une offre `escorte` ou `secours`."""
	b = influence.bloc_perso(perso)
	lieu_doc = get_doc(b.get("antichambre")) or {}
	if tpl["objectif"]["type"] == "secours":
		offre = secours.offre_antichambre(character, lieu_doc, b.get("cite"), tpl, find_docs, get_doc)
	else:
		offre = escorte.generer_escorte_authoree(influence.spec_escorte(perso, tpl), lieu_doc, find_docs, get_doc)
	if not offre:
		raise HTTPException(status_code=422, detail="Personne à ramener pour le moment.")
	offre["giver"] = perso["_id"]
	# `accepter_escorte` vide l'offre d'escorte du lieu : celle d'un voisin n'a rien à y voir.
	offre_du_lieu = character.get("escorte_offerte")
	snapshot, docs = escorte.accepter_escorte(character, offre, get_doc)
	character["escorte_offerte"] = offre_du_lieu
	return snapshot, docs


def _payload(character: dict, perso: dict, cles: list | None = None) -> dict:
	"""Vue de l'antichambre + resync de la fiche (Conventions §10)."""
	pid = perso["_id"]
	op = influence.opinions(character, pid, perso, get_doc)   # départ et souvenirs compris
	et = influence.etape(op)
	if cles is None:
		tirage = (character.get("influence_offres") or {}).get(pid) or {}
		cles = tirage.get("cles") or []
	b = influence.bloc_perso(perso)
	interm = get_doc(b.get("intermediaire")) or {}
	fiche_actives, fiche_terminees = quetes.fiche_details(character)
	ids = {q.get("id") for q in influence.quetes_de(character, pid)}
	# Preuve en main confiée par un AUTRE, que cette personnalité prendrait (choix au rendu).
	ids |= {q.get("id") for q in character.get("quetes_actives") or []
			if influence.issues_ici(q, pid) and quetes.objectif_atteint(character, q)}
	en_cours = []
	for d in fiche_actives:
		if d.get("id") not in ids:
			continue
		q = quetes.quete_active(character, d["id"]) or {}
		d = dict(d)
		d["rendable_ici"] = (q.get("objectif") or {}).get("type") in influence.RENDUES_ICI
		if d.get("complete"):
			d["issues"] = [{"issue": i, "libelle": influence.libelle_issue(i, influence.rendus_de(q).get("prix", 0))}
						   for i in influence.issues_ici(q, pid)]
		en_cours.append(d)
	return {
		"personnalite": {"id": pid, "nom": perso.get("nom"), "siege": b.get("siege"),
						 "portrait": portraits_pnj.portrait_effectif(character, perso, b.get("antichambre"))},
		"intermediaire": {"nom": interm.get("nom"),
						  "portrait": portraits_pnj.portrait_effectif(character, interm, b.get("antichambre"))},
		"etape": et,
		"etape_libelle": influence.LIBELLES_ETAPE.get(et, et),
		"indices": influence.indices(op),
		"fermee": et == influence.RIVAL,
		"offres": [influence.vue_offre(t, _nom_cible) for t in influence.offres_proposees(character, perso, cles, get_doc)],
		"en_cours": en_cours,
		"preuves": [{k: p.get(k) for k in ("cle", "preuve", "prix")} for p in influence.preuves_contre(character, pid)],
		"faveurs": influence.vue_faveurs(character, perso, quetes.now_epoch(), get_doc),
		"fiche_actives": fiche_actives,
		"fiche_terminees": fiche_terminees,
		"purse": cuivre_to_purse(money_to_cuivre(character)),
		"focalisation": focalisation.payload_client(character, get_doc),
		"lieux_marques": indicateurs.marques_lieux(character),
		"fiche": fiche_util.fiche_resync(character, get_doc, find_docs),
	}


@influence_router.get("/influence")
async def influence_antichambre(current_user: Annotated[dict, Depends(get_current_user)], personnalite: str = ""):
	character, perso = _perso_et_personnalite(current_user, personnalite)
	cles, tire = influence.offres_tirees(character, perso, possible_fn=_possible(character, perso), get_doc_fn=get_doc)
	antichambre = influence.bloc_perso(perso).get("antichambre")
	interm = get_doc(influence.bloc_perso(perso).get("intermediaire")) or {}
	for doc in (perso, interm):
		tire = portraits_pnj.tirer(character, doc, antichambre) or tire
	if tire and save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	return _payload(character, perso, cles)


@influence_router.post("/influence/accepter")
async def influence_accepter(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	character, perso = _perso_et_personnalite(current_user, body.get("personnalite"))
	pid, cle = perso["_id"], body.get("cle")
	cles, _ = influence.offres_tirees(character, perso, possible_fn=_possible(character, perso), get_doc_fn=get_doc)
	tpl = next((t for t in influence.offres_proposees(character, perso, cles, get_doc) if t["cle"] == cle), None)
	if not tpl:
		raise HTTPException(status_code=404, detail="Cette affaire n'est plus proposée.")
	bloc = influence.bloc_influence(perso, tpl)
	reponse = {}
	type_, proteges = tpl["objectif"]["type"], []
	if type_ in influence.PERSONNES:
		snapshot, proteges = _accepter_personnes(character, perso, tpl)
	elif type_ == "transport":
		lieu_doc = get_doc(influence.bloc_perso(perso).get("antichambre"))
		offre = transport.generer_transport_authore(
			influence.spec_transport(perso, tpl), lieu_doc, find_docs, get_doc) if lieu_doc else None
		if not offre:
			raise HTTPException(status_code=422, detail="La cargaison n'est pas prête.")
		poids = transport.poids_cargaison(offre.get("cargaison") or [])
		if carried_weight(character) + poids > charge_max_of(character):
			raise HTTPException(status_code=409, detail="Vous êtes trop chargé pour prendre ce pli.")
		offre["giver"] = pid
		# `accepter_transport` vide l'offre de course du lieu : celle d'un tenancier voisin n'a rien à y voir.
		offre_du_lieu = character.get("transport_offert")
		snapshot = transport.accepter_transport(character, offre)
		character["transport_offert"] = offre_du_lieu
		reponse["inventaire_payload"] = _inventory_payload(character)
	else:
		if type_ == "chasse":
			q = influence.construire_chasse(
				perso, tpl, get_doc, connexions_du_lieu(influence.bloc_perso(perso).get("cite")))
		else:
			q = influence.construire_quete(perso, tpl)
		if not q:
			raise HTTPException(status_code=422, detail="La bête a quitté ces terres. Repassez plus tard.")
		snapshot = quetes.snapshot_quete(q)
		loc = influence.localisation_de(tpl)
		if loc:
			# Hors de `objectif`, comme l'apport situé : bouton 🗺️ de l'onglet 📜 (`quete_detail`).
			snapshot["localisation"] = loc
		character.setdefault("quetes_actives", []).append(snapshot)
	snapshot["influence"] = bloc
	influence.retirer_tiree(character, pid, cle)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	for doc in proteges:
		save_doc(doc)
	reponse.update(_payload(character, perso))
	reponse["accepte"] = {"titre": snapshot.get("titre")}
	if proteges:
		reponse["accepte"]["rejoint"] = [escorte.nom_complet(d) for d in proteges]
		reponse.update(pnjs_presents_resync(character))
	return reponse


@influence_router.post("/influence/rendre")
async def influence_rendre(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Rapport d'une quête `influence.RENDUES_ICI` : une collecte dépose d'abord ce que porte le
	groupe (remise partielle permise) ; objectif atteint ⇒ récompenses, opinions, archivage."""
	character, perso = _perso_et_personnalite(current_user, body.get("personnalite"))
	q = quetes.quete_active(character, body.get("quete_id"))
	# Preuve à choix : elle se rend aussi chez qui d'autre la prend. Sans `issue`, chez le donneur = la remettre.
	issues = influence.issues_ici(q, perso["_id"])
	issue = body.get("issue") or ("remettre" if "remettre" in issues else None)
	if not q or (q.get("giver") != perso["_id"] and not issues):
		raise HTTPException(status_code=404, detail="Aucune affaire de ce nom en cours ici.")
	if (q.get("objectif") or {}).get("type") not in influence.RENDUES_ICI:
		raise HTTPException(status_code=422, detail="Cette affaire se règle ailleurs.")
	if (issues or issue) and issue not in issues:
		raise HTTPException(status_code=422, detail="Ce choix ne se fait pas ici.")
	reponse = {}
	touches = []
	if q["objectif"]["type"] == "collect" and not quetes.objectif_atteint(character, q):
		sacs = contenants.avec_contenants(
			[character] + recrutement.porteurs_effectifs(character, get_doc), get_doc, quetes.now_epoch())
		n, touches = quetes.deposer_collect(character, q, sacs[1:])
		contenants.reporter(sacs)
		touches = contenants.porteurs_reels(touches, exclure=character)
		reponse["depose"] = n
		reponse["inventaire_payload"] = _inventory_payload(character)
	recap = None
	groupe = []
	if quetes.objectif_atteint(character, q):
		# Mêmes dicts pour la récompense et la sauvegarde (un seul dict par doc, cf. routers/quetes).
		groupe = recrutement.groupe_effectif(character, get_doc)
		solde = influence.quete_a_solder(q, issue) if issue else q
		recap = quetes.appliquer_recompenses(character, solde, compagnons=groupe)
		focalisation.effacer_si_quete(character, q.get("id"))
		character["quetes_actives"] = [a for a in character.get("quetes_actives", []) if a.get("id") != q.get("id")]
		character.setdefault("quetes_terminees", []).append({
			"id": q.get("id"),
			"titre": q.get("titre", "—"),
			"rang": rang_quete.rang_affiche(q, get_doc),
			"recompenses": solde.get("recompenses", {}),
			"giver": q.get("giver"),
			"cite": (q.get("influence") or {}).get("cite"),   # lu par acces.quete_reussie_cite (un PNJ n'a pas de lieu)
			"termine_at": quetes.now_epoch(),
			**({"issue": issue} if issue else {}),
			# Preuve partie ailleurs : le commanditaire n'a pas été servi, sa quête n'est pas « réussie ».
			**({"echec": True} if issue and issue != "remettre" else {}),
		})
	elif not reponse.get("depose"):
		raise HTTPException(status_code=422, detail="L'affaire n'est pas encore réglée.")
	focalisation.effacer_si_objectif_atteint(character)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	# Annexes APRÈS le save autoritatif : sacs des porteurs vidés, XP de la compagnie.
	for p in touches:
		save_doc(p)
	for av in groupe:
		save_doc(av)
	reponse.update(_payload(character, perso))
	if recap:
		inf = recap.get("influence") or {}
		reponse["termine"] = {
			"titre": q.get("titre", "—"),
			"xp": recap["xp"].get("xp_gain", 0),
			"niveau_up": recap["xp"].get("niveau_up", False),
			"recompenses": solde.get("recompenses", {}),
			"issue": issue,
			"etape_avant": influence.LIBELLES_ETAPE.get(inf.get("etape_avant"), inf.get("etape_avant")),
			"etape": influence.LIBELLES_ETAPE.get(inf.get("etape"), inf.get("etape")),
		}
	return reponse


@influence_router.post("/influence/silence")
async def influence_silence(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Chantage : monnayer UNE fois une preuve gardée contre la personnalité qui reçoit ici."""
	character, perso = _perso_et_personnalite(current_user, body.get("personnalite"))
	preuve = influence.monnayer_silence(character, perso["_id"], body.get("cle"))
	if not preuve:
		raise HTTPException(status_code=404, detail="Vous n'avez rien à taire ici.")
	credit_character(character, preuve["prix"])
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	reponse = _payload(character, perso)
	reponse["silence"] = {"preuve": preuve["preuve"], "cuivre": preuve["prix"]}
	return reponse


@influence_router.post("/influence/faveur")
def influence_faveur(current_user: Annotated[dict, Depends(get_current_user)], body: dict = Body(...)):
	"""Demander une faveur (`cle`, et `quete_id` pour un renseignement). Un refus ne coûte rien."""
	character, perso = _perso_et_personnalite(current_user, body.get("personnalite"))
	f = next((f for f in influence.faveurs_de(perso) if f["cle"] == body.get("cle")), None)
	if not f:
		raise HTTPException(status_code=404, detail="Cette faveur ne se demande pas ici.")
	now = quetes.now_epoch()
	refus = influence.refus_faveur(character, perso, f, now, get_doc)
	if refus:
		raise HTTPException(status_code=409, detail=refus)
	accordee = {"titre": f["titre"], "type": f["type"]}
	if f["type"] == "renseignement":
		q = next((q for q in influence.quetes_a_renseigner(character) if q.get("id") == body.get("quete_id")), None)
		if not q:
			raise HTTPException(status_code=422, detail="Choisissez une quête dont la cible se cherche encore.")
		piste = piste_exacte(character, q["objectif"]["cible"])
		if not piste:
			raise HTTPException(status_code=409, detail="Personne ici ne sait où cela se trouve. Rien ne vous est compté.")
		accordee["texte"] = piste["texte"]
	influence.accorder_faveur(character, perso, f, now, get_doc)
	if save_doc(character) is None:
		raise HTTPException(status_code=409, detail="Conflit de sauvegarde — réessayez.")
	reponse = _payload(character, perso)
	if f["type"] == "remise":
		reste = influence.remise_active(character, influence.bloc_perso(perso)["cite"], now)
		accordee["texte"] = f"Les marchands de la cité vous font un prix de faveur pendant {influence.duree_txt(reste)}."
	elif f["type"] == "renseignement":
		reponse["journal"] = journal.journal_payload(character, get_doc)
	else:
		accordee["texte"] = f"La porte vous est ouverte : {_nom_cible(f['lieu'])}."
		reponse["links"] = get_lieu_links(current_user)
	reponse["faveur"] = accordee
	return reponse
