# utils/apercu_dialogue.py
# Aperçu PAS À PAS d'un arbre de dialogue pour /admin/dialogues (pur) : l'administrateur
# parcourt le dialogue en cours d'édition avec des conditions qu'il coche ou décoche (flags,
# quêtes réussies ou en cours, énigmes, rangs, relations, passages…), sans personnage et sans
# rien écrire en base.
#
# ⚠️ Aucune règle recopiée : le verdict d'un choix est celui de `pnj.condition_ok`, le rendu du
# nœud celui de `pnj.noeud_client`, le contexte celui de `pnj.contexte_dialogue`. L'aperçu ne
# fait que fabriquer un personnage FICTIF à partir des cases cochées.
#
# Contrairement au client de /play, l'aperçu MONTRE les choix masqués (grisés, avec leur
# condition) : c'est un outil d'auteur, pas une vue joueur.

import json

from utils import pnj

# Clés de condition structurées dont la valeur porte un IDENTIFIANT à inventorier.
_IDS = ("quete_reussie", "quete_active", "quete_echouee", "quete_retard", "enigme_resolue", "event")


def _cle_clause(clause: dict) -> str:
	"""Clause évaluée par `acces`, sous sa forme POSITIVE et en texte : la case à cocher « ce fait est vrai »."""
	return json.dumps({c: {k: v for k, v in f.items() if k != "attendu"} if isinstance(f, dict) else f
					   for c, f in clause.items()}, ensure_ascii=False, sort_keys=True)


def _ajouter(liste: list, valeur) -> None:
	if valeur not in (None, "") and valeur not in liste:
		liste.append(valeur)


def inventaire_conditions(pnj_doc: dict) -> dict:
	"""Ce que les conditions de cet arbre testent — de quoi bâtir les cases de l'aperçu."""
	inv = {"flags": [], "quete_reussie": [], "quete_active": [], "enigme_resolue": [],
		   "rang_min": [], "relation_min": [], "intro_raison": [], "passages": [],
		   "offre": [], "commission_donjon": [], "caract_min": [], "event": [], "periode": [],
		   "quete_echouee": [], "quete_retard": [], "renom_min": [], "clauses": []}
	for cond in pnj.conditions_de_l_arbre(pnj_doc, departs=False):
		for cle, val in cond.items():
			decrites = [f for f in (val if isinstance(val, list) else [val])
						if cle in pnj.CONDITIONS_PAR_CLAUSE or pnj.quete_decrite(cle, f)]
			for f in decrites:
				_ajouter(inv["clauses"], _cle_clause({cle: f}))
			if cle in _IDS:
				# Une quête nommée peut porter une LISTE de filtres (ET, `pnj._quete_nommee_ok`).
				for f in (val if isinstance(val, list) else [val]):
					if f in decrites:
						continue
					_ajouter(inv[cle], f.get("id") if isinstance(f, dict) else None)
			elif cle == "rang_min" and isinstance(val, dict):
				_ajouter(inv["rang_min"], {"cite": val.get("cite"), "rang": val.get("rang")})
			elif cle == "renom_min" and isinstance(val, dict):
				_ajouter(inv["renom_min"], val.get("cite"))
			elif cle == "relation_min" and isinstance(val, dict):
				for lid in val.get("lieux") or []:
					_ajouter(inv["relation_min"], lid)
			elif cle == "intro_raison":
				_ajouter(inv["intro_raison"], val)
			elif cle == "passages" and isinstance(val, dict):
				_ajouter(inv["passages"], val.get("lieu"))
			elif cle == "periode":
				_ajouter(inv["periode"], val if isinstance(val, str) else None)
			elif cle in ("offre", "commission_donjon"):
				_ajouter(inv[cle], val if isinstance(val, str) else None)
			elif cle == "caract_min" and isinstance(val, dict):
				for stat in val:
					_ajouter(inv["caract_min"], stat if isinstance(stat, str) else None)
			elif cle not in pnj.CONDITIONS_STRUCTUREES:
				_ajouter(inv["flags"], cle)
	for cle in ("flags", "quete_reussie", "quete_active", "enigme_resolue", "event", "relation_min",
				"intro_raison", "passages", "offre", "commission_donjon", "caract_min", "periode",
				"quete_echouee", "quete_retard", "renom_min", "clauses"):
		inv[cle].sort(key=str)
	return inv


def contexte_apercu(pnj_doc: dict, etat: dict | None) -> dict:
	"""Le contexte de `condition_ok` pour l'état coché. `etat` :
	`{flags: [..], quetes_reussies: [..], quetes_actives: [..], quetes_echouees: [..],
	quetes_en_retard: [..], enigmes_resolues: [..],
	rangs_guilde: {cite: rang}, relations: {lieu: n}, intro_raison: str, passages: {lieu: n},
	offres_retenues: [..], donjons_commission: [..], events_en_cours: [..], caracts: {stat: n},
	renoms: {cite: palier}, clauses_vraies: [..] (`_cle_clause`), periode: "jour" | "nuit", prenom: str}` — tout
	est facultatif."""
	# ⚠️ `etat` vient du client : chaque champ est RELU à sa forme (dict de nombres, liste de
	# textes), un champ d'une autre forme vaut vide — jamais une erreur 500.
	etat = etat if isinstance(etat, dict) else {}

	def textes(cle):
		v = etat.get(cle)
		return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []

	def table(cle, garder):
		v = etat.get(cle)
		return {k: x for k, x in v.items() if isinstance(k, str) and garder(x)} if isinstance(v, dict) else {}

	def entier(x):
		return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) < 1e9

	raison = etat.get("intro_raison")
	prenom = etat.get("prenom")
	fictif = {
		"prenom": prenom if isinstance(prenom, str) and prenom else "Aventurier",
		"intro": {"raison": raison} if isinstance(raison, str) and raison else {},
		"passages": {k: int(v) for k, v in table("passages", entier).items()},
		"rangs_guilde": table("rangs_guilde", lambda x: isinstance(x, str)),
		"enigmes": {e: {"resolue": True} for e in textes("enigmes_resolues")},
		"caracteristiques_current": {k: int(v) for k, v in table("caracts", entier).items()},
	}
	relations = {k: int(v) for k, v in table("relations", entier).items()}
	# Un PALIER coché devient la plus petite valeur de renom qui l'atteint.
	from utils import renom
	paliers = {c: renom.palier_de_cle(p) for c, p in table("renoms", lambda x: renom.palier_de_cle(x) is not None).items()}
	vraies = set(textes("clauses_vraies"))

	def clause_ok(clause):
		(_, filtre), = clause.items()
		attendu = filtre.get("attendu", True) if isinstance(filtre, dict) else None
		return isinstance(attendu, bool) and (_cle_clause(clause) in vraies) is attendu

	doc = dict(pnj_doc or {})
	doc["_offres_retenues"] = textes("offres_retenues")
	return pnj.contexte_dialogue(
		fictif, doc, lambda lid: relations.get(lid, 0),
		flags={f: True for f in textes("flags")},
		quetes_reussies=set(textes("quetes_reussies")),
		quetes_actives=set(textes("quetes_actives")),
		donjons_commission=set(textes("donjons_commission")),
		# Événements cochés « en cours » (sans énigme d'édition : `enigme` reste masqué).
		events_etat={e: {"jours": 0, "enigme": None} for e in textes("events_en_cours")},
		# Période choisie (aucune ⇒ toute condition `periode` est fausse, comme sans heure).
		periode=etat.get("periode") if etat.get("periode") in ("jour", "nuit") else None,
		quetes_echouees=set(textes("quetes_echouees")),
		quetes_en_retard=set(textes("quetes_en_retard")),
		renoms={c: renom.seuils()[p - 1] if p else 0 for c, p in paliers.items()},
		clause_fn=clause_ok,
	)


def noeud_apercu(pnj_doc: dict, noeud_id: str, contexte: dict) -> dict | None:
	"""Le nœud tel que le joueur le lirait (`pnj.noeud_client`), plus TOUS les choix de la donnée :
	`visible` (verdict de `condition_ok`), `condition`, `next`, `action`, `hooks`. None si absent."""
	vue = pnj.noeud_client(pnj_doc, noeud_id, contexte)
	if vue is None:
		return None
	labels = {c["id"]: c for c in vue["choix"]}
	noeud = pnj_doc["dialogue"]["noeuds"][noeud_id]
	choix = []
	for c in noeud.get("choix") or []:
		cid = c.get("id")
		visible = cid in labels
		choix.append({
			"id": cid,
			"label": labels[cid]["label"] if visible else str(c.get("label") or ""),
			"visible": visible,
			"marque": pnj.marque_de_condition(c.get("condition")),
			"caract": pnj.stats_de_condition(c.get("condition")),
			"condition": c.get("condition") or None,
			"next": c.get("next") or None,
			"action": c.get("action") or None,
			# Jet de caractéristique : stat, chance du personnage fictif, et ses deux issues.
			"jet": _jet_apercu(c, noeud_id, contexte),
			"hooks": [h for h in ("deplacer", "enigme", "saisie", "rejouer") if c.get(h)],
		})
	return {"id": noeud_id, "texte": vue["texte"], "choix": choix}


def _jet_apercu(choix: dict, noeud_id: str, contexte: dict) -> dict | None:
	jet = pnj.jet_de(choix)
	if not jet:
		return None
	vue = pnj.jet_client(choix, noeud_id, contexte)
	return {"stat": jet["stat"], "chance": vue["chance"], "succes": jet["succes"], "echec": jet["echec"]}


def depart(pnj_doc: dict) -> dict:
	"""Les deux entrées possibles de l'arbre : départ et attente (sous `delai_min`)."""
	d = (pnj_doc or {}).get("dialogue") or {}
	return {"noeud_depart": d.get("noeud_depart"), "noeud_attente": d.get("noeud_attente")}


def apercu(pnj_doc: dict, noeud_id: str | None, etat: dict | None) -> dict:
	"""Réponse complète de l'aperçu : nœud courant (départ par défaut), entrées, inventaire."""
	entrees = depart(pnj_doc)
	nid = noeud_id or entrees["noeud_depart"]
	contexte = contexte_apercu(pnj_doc, etat)
	return {
		"noeud": noeud_apercu(pnj_doc, nid, contexte) if nid else None,
		"demande": nid,
		"entrees": entrees,
		"inventaire": inventaire_conditions(pnj_doc),
	}
