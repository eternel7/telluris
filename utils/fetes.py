# utils/fetes.py
# Habillage d'un lieu pendant les événements des cités (logique PURE, mute sans sauver).
#
# Conception : docs/lore/systemes/20261215_fetes_en_jeu.md (Auteur, 15/12/2026). Le calcul de
# date et de « en cours » vit dans utils/calendrier.py ; ici, ce que /play en montre :
#   · l'IMAGE propre à l'événement (`event.images[lieu]`, sur le doc `event:*`, jamais sur le
#     lieu) — tirée par `images_lieu` sur une VUE du lieu dont `images`/`image` sont celles de
#     l'événement, tant qu'au moins un fichier existe (sinon l'image ordinaire, jamais un 404) ;
#   · la MUSIQUE de l'événement (même contrat que le donjon : `musique`, `musique_volume`) ;
#   · une AMBIANCE tirée à l'ENTRÉE dans le lieu et gardée tant qu'on y reste (champ
#     transitoire `ambiance_event`, sémantique de `pnj_present`) ;
#   · la BULLE d'annonce, une fois par ÉDITION et par personnage (`events_vus`, purgé des
#     éditions finies à la lecture).
# Un lieu est « en fête » s'il est un des `lieux` de l'événement ou si sa cité l'est
# (`calendrier.concerne`, ancêtres par `lieu_parent`).
# ⚠️ Deux portées (Auteur, 19/12/2026) : l'ANNONCE (et la date, `fetes_ici`) vaut pour toute la
# cité ; l'AMBIANCE et la MUSIQUE ne valent que dans les `lieux` de l'événement (`dans_ses_lieux`)
# — sinon le Seuil de la boîte ou une boutique de Lutècia tiraient les ambiances des Curiosités.

import random

from utils import calendrier

CHAMP_AMBIANCE = "ambiance_event"
CHAMP_VUS = "events_vus"


def events_ici(events: list, now: float, lieu_id: str | None, ancetres: list | tuple,
			   forces: set | frozenset = frozenset()) -> list:
	"""Événements en cours (ou forcés par le banc 🧪) qui concernent ce lieu, par `_id`."""
	out = [e for e in events or []
		   if (calendrier.en_cours(e, now) or e.get("_id") in forces)
		   and calendrier.concerne(e, lieu_id, ancetres)]
	out.sort(key=lambda e: e.get("_id") or "")
	return out


def dans_ses_lieux(events: list, lieu_id: str | None) -> list:
	"""Les événements dont ce lieu est un des `lieux` écrits (ni la cité, ni ses autres sous-lieux) :
	portée de l'ambiance et de la musique."""
	return [e for e in events or [] if lieu_id and lieu_id in ((e or {}).get("lieux") or [])]


def vue_image(lieu_doc: dict, events: list, existe_fn) -> dict | None:
	"""Une VUE du lieu dont les images sont celles du premier événement qui en propose une
	SERVABLE pour ce lieu (fichier présent), ou None : l'image ordinaire reste."""
	lieu_id = (lieu_doc or {}).get("_id")
	for e in events or []:
		fichiers = [f for f in ((e.get("images") or {}).get(lieu_id) or [])
					if isinstance(f, str) and f and existe_fn(f)]
		if fichiers:
			return dict(lieu_doc, images=fichiers, image=fichiers[0])
	return None


def musique(events: list) -> dict | None:
	"""Le premier événement qui porte une musique, sous la forme `{musique, musique_volume}`
	que lit `donjon.musique_du_donjon` (qui la borne)."""
	for e in events or []:
		if e.get("musique"):
			out = {"musique": e["musique"]}
			if "musique_volume" in e:
				out["musique_volume"] = e["musique_volume"]
			return out
	return None


def poser_ambiance(character: dict, lieu_id: str | None, events: list, nouvelle_entree: bool,
				   choix_fn=random.choice) -> bool:
	"""Tire un texte d'ambiance à l'ENTRÉE dans un lieu en fête (gardé tant qu'on y reste,
	retiré hors fête). → True si le champ a changé."""
	actuel = (character or {}).get(CHAMP_AMBIANCE) or {}
	textes = [(e.get("_id"), t) for e in events or [] for t in (e.get("ambiances") or [])
			  if isinstance(t, str) and t]
	if not textes or not lieu_id:
		if actuel:
			character.pop(CHAMP_AMBIANCE, None)
			return True
		return False
	ids = {eid for eid, _ in textes}
	if (not nouvelle_entree and actuel.get("lieu") == lieu_id and actuel.get("event") in ids
			and (actuel.get("event"), actuel.get("texte")) in textes):
		return False
	eid, texte = choix_fn(textes)
	character[CHAMP_AMBIANCE] = {"lieu": lieu_id, "event": eid, "texte": texte}
	return True


def ambiance(character: dict, lieu_id: str | None) -> str | None:
	a = (character or {}).get(CHAMP_AMBIANCE) or {}
	return a.get("texte") if a.get("lieu") == lieu_id else None


def annonces_a_montrer(character: dict, events: list, now: float,
					   tous: list | None = None) -> tuple[list, bool]:
	"""Annonces des événements de ce lieu (`events`) pas encore vues pour leur édition :
	(textes, change). Marque les éditions comme vues, et purge celles qui sont finies, lues
	dans `tous` (tous les événements du monde) : le champ ne grandit pas."""
	vus = [v for v in (character or {}).get(CHAMP_VUS) or [] if isinstance(v, str)]
	cles_en_cours = set()
	textes = []
	for e in events or []:
		cle = calendrier.cle_edition(e, now) or f"{e.get('_id')}@force"
		cles_en_cours.add(cle)
		if cle not in vus and e.get("annonce"):
			textes.append(f"🎉 {e['annonce']}")
			vus.append(cle)
	# Garde les éditions encore en cours AILLEURS : la purge ne vise que les éditions finies.
	garder = [v for v in vus if v in cles_en_cours or _edition_vivante(v, tous if tous is not None else events, now)]
	avant = list((character or {}).get(CHAMP_VUS) or [])
	if garder != avant:
		character[CHAMP_VUS] = garder
		return textes, True
	return textes, False


def _edition_vivante(cle: str, events: list, now: float) -> bool:
	"""Une clé `event:x@annee` dont l'événement est encore dans cette édition (vrai aussi pour
	un événement absent de la liste courante : on ne purge que ce qu'on sait fini)."""
	eid, _, annee = cle.partition("@")
	doc = next((e for e in events or [] if e.get("_id") == eid), None)
	if doc is None:
		return True
	ed = calendrier.edition_en_cours(doc, now)
	return bool(ed) and str(ed["annee"]) == annee


def date_payload(now: float) -> dict:
	"""Date de Telluris pour l'en-tête de /play : libellé et instant réel du jour suivant."""
	d = calendrier.date_telluris(now)
	return {"libelle": calendrier.libelle_date(d), "jour_suivant_epoch": d["jour_suivant_epoch"]}
