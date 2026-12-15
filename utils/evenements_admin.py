# utils/evenements_admin.py
# Page /admin/evenements (logique PURE) : le calendrier de l'année de Telluris, ce qui est en
# cours, ce qui vient (avec l'heure RÉELLE de son début), et les MANQUES de chaque événement —
# ce qui le rendrait inerte en jeu sans aucun symptôme : cité, lieux, énigmes, souvenir absents
# du monde, image absente du disque, épreuve que personne ne propose, doc mal formé.
#
# Les règles vivent dans utils/calendrier.py ; ici, on ne fait que les lire pour l'auteur.

from utils import calendrier


def _recurrence_txt(e: dict) -> str:
	rec = e.get("recurrence")
	if rec is None:
		return f"ponctuel (an {((e.get('debut') or {}).get('annee'))})"
	if isinstance(rec, dict) and rec.get("cycle"):
		return "tous les " + " puis ".join(str(c) for c in rec["cycle"]) + " ans"
	n = (rec or {}).get("annees", 1) if isinstance(rec, dict) else 1
	return "chaque année" if n == 1 else f"tous les {n} ans"


def manques(e: dict, get_doc_fn, image_existe_fn, quetes_offertes: set) -> list:
	"""Ce qui manque à un événement pour exister en jeu (textes lisibles)."""
	out = list(calendrier.fautes_event(e))
	if e.get("cite") and not get_doc_fn(e["cite"]):
		out.append(f"cité absente : {e['cite']}")
	for lid in e.get("lieux") or []:
		if not get_doc_fn(lid):
			out.append(f"lieu absent : {lid}")
	for lid, fichiers in (e.get("images") or {}).items():
		if not get_doc_fn(lid):
			out.append(f"image pour un lieu absent : {lid}")
		for f in fichiers or []:
			if not image_existe_fn(f):
				out.append(f"image absente du disque : {f}")
	for eid in e.get("enigmes") or []:
		if not get_doc_fn(eid):
			out.append(f"énigme absente : {eid}")
	if e.get("souvenir") and not get_doc_fn(e["souvenir"]):
		out.append(f"souvenir absent : {e['souvenir']}")
	for qid in e.get("quetes") or []:
		if qid not in quetes_offertes:
			out.append(f"épreuve que personne ne propose : {qid}")
	if not e.get("annonce"):
		out.append("aucune annonce (pas de bulle à l'arrivée)")
	return out


def tableau(events: list, now: float, get_doc_fn, image_existe_fn, quetes_offertes: set) -> dict:
	"""Tout le contenu de la page. `events` = docs BRUTS (fautifs compris, pour les montrer)."""
	date = calendrier.date_telluris(now)
	lignes = []
	for e in events or []:
		propre = not calendrier.fautes_event(e)
		ed = calendrier.edition_en_cours(e, now) if propre else None
		nxt = calendrier.prochaine_edition(e, now) if propre else None
		cite_doc = get_doc_fn(e.get("cite")) if e.get("cite") else None
		debut = e.get("debut") or {}
		lignes.append({
			"id": e.get("_id"),
			"nom": e.get("nom") or e.get("_id"),
			"categorie": e.get("categorie"),
			"cite": calendrier.nom_de_cite(cite_doc) or e.get("cite"),
			"date": calendrier.libelle_date(debut) if propre else "—",
			"jour_an": ((int(debut.get("mois") or 1) - 1) * calendrier.JOURS_PAR_MOIS
						+ int(debut.get("jour") or 1) - 1) if propre else 999,
			"duree": calendrier.duree(e),
			"recurrence": _recurrence_txt(e),
			"en_cours": ed is not None,
			"fin_epoch": calendrier.debut_epoch(ed["fin"]) if ed else None,
			"prochain_epoch": calendrier.debut_epoch(nxt["debut"]) if nxt else None,
			"jours_avant": (nxt["debut"] - date["jour_abs"]) if nxt else None,
			"manques": manques(e, get_doc_fn, image_existe_fn, quetes_offertes),
		})
	lignes.sort(key=lambda l: (l["jour_an"], l["id"] or ""))
	return {
		"date": calendrier.libelle_date(date),
		"annee": date["annee"],
		"jour_suivant_epoch": date["jour_suivant_epoch"],
		"heures_par_jour": calendrier.secondes_par_jour() / 3600,
		"lignes": lignes,
		"en_cours": [l for l in lignes if l["en_cours"]],
		"a_venir": sorted([l for l in lignes if not l["en_cours"] and l["prochain_epoch"]],
						  key=lambda l: l["prochain_epoch"])[:12],
		"nb_manques": sum(1 for l in lignes if l["manques"]),
	}


def quetes_offertes(pnjs: list) -> set:
	"""Ids des quêtes ÉCRITES proposées par un PNJ (`services.<x>.offre.id` ou `.offres[]`)."""
	out = set()
	for p in pnjs or []:
		for conf in ((p or {}).get("services") or {}).values():
			if not isinstance(conf, dict):
				continue
			offre = conf.get("offre")
			if isinstance(offre, dict) and offre.get("id"):
				out.add(offre["id"])
			for o in conf.get("offres") or []:
				oid = ((o or {}).get("offre") or {}).get("id") if isinstance(o, dict) else None
				if oid:
					out.add(oid)
	return out
