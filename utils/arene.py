# utils/arene.py
# Arène rejouable (pur, DB injectée, ne sauve jamais) — le Colisée de Rome, docs/plan_colisee.md.
#
# Doc `arene:*` : `{nom, cite, cites, texte_defaite, affiches: [affiche], jeux?: {event, rang_min, etapes: [[affiche]]}}`,
# affiche = `{id, rang, titre, lieu, composition: {espece: n}, renfort?, niveau_min, niveau_max}`.
# ⚠️ Type à part, jamais un `donjon:*` : une arène n'est ni un repaire de secours, ni une salle à purger. Le combat ne
# porte pas `salle_gardee` — la fosse de l'arc du Paradis partage ce sable, et une victoire notée la fermerait.
#
# RÈGLES (Auteur, 25/12/2026) :
#   · combats ordinaires : UNE affiche par rang et par jour de Telluris (tirage déterministe, la même pour tous),
#     ouverte au rang tenu dans une des `cites` et à tous les rangs en dessous ;
#   · un combat par jour de Telluris et par personnage, grands jeux compris (temps du monde, CLAUDE.md § 5 bis) ;
#   · grands jeux (`jeux.event`) : les `etapes` dans l'ordre, la suivante s'ouvre par la victoire ; une étape à
#     plusieurs affiches en tire une par édition (la bête de l'année) ;
#   · gains : l'XP des monstres et une bourse. Les bêtes restent à l'arène, aucune dépouille.
#
# État sur le personnage : `character.arenes[<arene_id>] = {jour, jeux: {edition, gagnes}}`.

import hashlib

from models import character_stats
from utils import calendrier, donjon
from utils.recrutement import RANGS

CHAMP = "arenes"


def _tirage(graine: str, n: int) -> int:
	return int(hashlib.sha256(graine.encode("utf-8")).hexdigest(), 16) % n


def rang_de(character: dict, arene_doc: dict) -> str | None:
	"""Le meilleur rang de guilde tenu dans une des cités de l'arène. None : inscrit nulle part (jamais le F de repli
	de `chasse.rang_de`, qui ouvrirait le sable à un inconnu)."""
	rangs = (character or {}).get("rangs_guilde") or {}
	tenus = [rangs[c] for c in (arene_doc or {}).get("cites") or [] if rangs.get(c) in RANGS]
	return max(tenus, key=RANGS.index) if tenus else None


def affiches_du_jour(arene_doc: dict, jour: int) -> list:
	"""Une affiche par rang, du plus haut au plus bas : la même pour tous, tout le jour de Telluris."""
	par_rang: dict = {}
	for a in (arene_doc or {}).get("affiches") or []:
		if a.get("rang") in RANGS:
			par_rang.setdefault(a["rang"], []).append(a)
	return [par_rang[r][_tirage(f"{arene_doc.get('_id')}:{jour}:{r}", len(par_rang[r]))]
			for r in reversed(RANGS) if r in par_rang]


def affiches_ouvertes(character: dict, arene_doc: dict, jour: int) -> list:
	"""Celles du jour que son rang lui ouvre : le sien et tous ceux d'en dessous."""
	rang = rang_de(character, arene_doc)
	if rang is None:
		return []
	return [a for a in affiches_du_jour(arene_doc, jour) if RANGS.index(a["rang"]) <= RANGS.index(rang)]


def _etat(character: dict, arene_id: str) -> dict:
	return ((character or {}).get(CHAMP) or {}).get(arene_id) or {}


def deja_combattu(character: dict, arene_id: str, jour: int) -> bool:
	return _etat(character, arene_id).get("jour") == jour


def noter_combat(character: dict, arene_id: str, jour: int) -> None:
	"""Le combat du jour est pris (mute, sans sauver) : compté à l'ENTRÉE, une fuite ne le rend pas."""
	character.setdefault(CHAMP, {}).setdefault(arene_id, {})["jour"] = jour


# ─── Grands jeux ────────────────────────────────────────────────────────────────────────

def edition_des_jeux(arene_doc: dict, events: list, now: float, forces=frozenset()) -> str | None:
	"""`event:x@annee` si les grands jeux ont lieu maintenant (ou sont forcés par le banc 🧪), sinon None."""
	eid = ((arene_doc or {}).get("jeux") or {}).get("event")
	event = next((e for e in events or [] if eid and e.get("_id") == eid), None)
	if event is None:
		return None
	if eid in forces:
		return f"{eid}@{calendrier.date_telluris(now)['annee']}"
	return calendrier.cle_edition(event, now)


def etape_des_jeux(character: dict, arene_doc: dict, edition: str | None) -> int | None:
	"""Indice de la prochaine étape de CETTE édition, None : pas de jeux, rang trop bas, ou tout est gagné."""
	jeux = (arene_doc or {}).get("jeux") or {}
	rang = rang_de(character, arene_doc)
	if not edition or rang is None or RANGS.index(rang) < RANGS.index(jeux.get("rang_min", RANGS[0])):
		return None
	gagnes = etapes_gagnees(character, arene_doc, edition)
	return gagnes if gagnes < len(jeux.get("etapes") or []) else None


def etapes_gagnees(character: dict, arene_doc: dict, edition: str | None) -> int:
	jeux = _etat(character, (arene_doc or {}).get("_id")).get("jeux") or {}
	return int(jeux.get("gagnes", 0) or 0) if edition and jeux.get("edition") == edition else 0


def affiche_des_jeux(arene_doc: dict, edition: str, etape: int) -> dict:
	"""L'affiche d'une étape ; à plusieurs, une par édition — les éditions se SUIVENT dans la liste."""
	choix = arene_doc["jeux"]["etapes"][etape]
	return choix[int(edition.rsplit("@", 1)[1]) % len(choix)]


# ─── Combat ─────────────────────────────────────────────────────────────────────────────

def salle_de(affiche: dict, nb_compagnons: int) -> dict:
	"""La forme `donjon:*` d'une affiche, pour `donjon.monstres_de_salle` : composition écrite, plus un `renfort` par
	tranche de deux compagnons (même pas que les donjons)."""
	compo = dict(affiche.get("composition") or {})
	if affiche.get("renfort") and int(nb_compagnons or 0) >= 2:
		compo[affiche["renfort"]] = compo.get(affiche["renfort"], 0) + int(nb_compagnons) // 2
	return {"battle_maps": [{"lieu": affiche.get("lieu"), "especes": list(compo), "composition": compo,
							 "niveau_min": affiche.get("niveau_min"), "niveau_max": affiche.get("niveau_max")}]}


def monstres_de(affiche: dict, profils: list, nb_compagnons: int, get_doc_fn, instantiate_fn) -> list:
	"""Les bêtes de l'affiche, sans dépouille ni à la fin ni au ramassage : elles appartiennent à l'arène."""
	monstres = donjon.monstres_de_salle(salle_de(affiche, nb_compagnons), affiche.get("lieu"), profils, nb_compagnons,
										get_doc_fn, instantiate_fn)
	for m in monstres:
		m["sans_butin"] = m["loote"] = True
	return monstres


def bloc_combat(arene_doc: dict, affiche: dict, monstres: list, edition: str | None = None,
				etape: int | None = None) -> dict:
	"""Le bloc `arene` du doc combat : tout ce que la fin de combat doit savoir, figé à l'entrée."""
	xp = sum(int(m.get("xp_reward", 0) or 0) for m in monstres)
	facteur = float(character_stats.ARENE_JEUX_FACTEUR) if edition else 1.0
	bloc = {"id": arene_doc.get("_id"), "affiche": affiche.get("id"), "titre": affiche.get("titre"),
			"bourse": max(1, round(xp * float(character_stats.ARENE_CUIVRE_PAR_XP) * facteur)),
			"texte_defaite": arene_doc.get("texte_defaite") or ""}
	if edition:
		bloc["jeux"] = {"edition": edition, "etape": etape}
	return bloc


def noter_victoire(character: dict, bloc: dict) -> dict:
	"""Victoire (mute, sans sauver ; la bourse est créditée par l'appelant) → `{bourse, premiere}` : `premiere` = premier
	combat gagné de cette édition des grands jeux, celui qui vaut souvenir, carnet et relation."""
	jeux = bloc.get("jeux")
	if not jeux:
		return {"bourse": bloc.get("bourse", 0), "premiere": False}
	etat = character.setdefault(CHAMP, {}).setdefault(bloc["id"], {})
	avant = etat.get("jeux") or {}
	gagnes = int(avant.get("gagnes", 0) or 0) if avant.get("edition") == jeux["edition"] else 0
	etat["jeux"] = {"edition": jeux["edition"], "gagnes": max(gagnes, int(jeux["etape"]) + 1)}
	return {"bourse": bloc.get("bourse", 0), "premiere": gagnes == 0}


# ─── Dialogue (service `arene` d'un PNJ) ────────────────────────────────────────────────

def etat_dialogue(character: dict, arene_doc: dict, events: list, now: float, forces=frozenset()) -> tuple[dict, dict]:
	"""(flags, placeholders) du maître des jeux."""
	jour = calendrier.jour_absolu(now)
	rang = rang_de(character, arene_doc)
	deja = deja_combattu(character, arene_doc.get("_id"), jour)
	edition = edition_des_jeux(arene_doc, events, now, forces)
	etape = etape_des_jeux(character, arene_doc, edition)
	flags = {"arene_ouverte": rang is not None and not deja, "arene_deja": rang is not None and deja,
			 "arene_sans_rang": rang is None, "jeux_ouverts": etape is not None and not deja,
			 "jeux_gagnes": bool(edition) and etapes_gagnees(character, arene_doc, edition) > 0 and etape is None}
	dits = {"jeux_combat": affiche_des_jeux(arene_doc, edition, etape)["titre"] if etape is not None else "—"}
	return flags, dits


def choix_affiches(gabarit: str, noeud_id: str, affiches: list) -> list:
	"""Une réplique par affiche ouverte, à la place du choix gabarit : chacune le REJOUE avec l'id de l'affiche en
	`saisie` (mécanique du service `portail`)."""
	return [{"id": gabarit, "label": f"⚔️ Rang {a['rang']} : {a['titre']}.", "action": True, "marque": None,
			 "saisie": False, "rejouer": {"noeud": noeud_id, "saisie": a["id"]}} for a in affiches]


def fautes(doc: dict, get_doc_fn) -> list:
	"""Fautes qui rendraient une affiche injouable en silence (lancé par le générateur)."""
	out, ids = [], set()
	jeux = doc.get("jeux") or {}
	toutes = list(doc.get("affiches") or []) + [a for e in jeux.get("etapes") or [] for a in e]
	for a in toutes:
		if a.get("id") in ids:
			out.append(f"{a.get('id')} : id en double")
		ids.add(a.get("id"))
		if a.get("rang") not in RANGS or not a.get("titre"):
			out.append(f"{a.get('id')} : rang ou titre")
		if (get_doc_fn(a.get("lieu")) or {}).get("categorie") != "battle_map":
			out.append(f"{a.get('id')} : {a.get('lieu')} n'est pas une carte de combat")
		for e in [*(a.get("composition") or {}), *([a["renfort"]] if a.get("renfort") else [])]:
			if not get_doc_fn(e):
				out.append(f"{a.get('id')} : {e} absente")
		if not a.get("composition"):
			out.append(f"{a.get('id')} : composition vide")
	if any(not e for e in jeux.get("etapes") or []):
		out.append("jeux : étape vide")
	return out
