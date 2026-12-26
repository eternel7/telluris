# tests/choix_visibles.py — « quels choix de ce PNJ le joueur voit-il ? », sans base ni personnage : le contexte d'un
# dialogue tel que `pnj.condition_ok` le lit, bâti des seuls faits nommés par le test.

from utils import acces, pnj


def contexte(actives=(), reussies=(), flags=None, *, echouees=(), retard=(), enigmes=(), retenues=(), donjons=(),
			 passages=None, rangs=None, relations=None, raison=None, sac=(), **autres):
	return {
		"quetes_actives": set(actives), "quetes_reussies": set(reussies), "quetes_echouees": set(echouees),
		"quetes_en_retard": set(retard), "enigmes_resolues": set(enigmes), "offres_retenues": set(retenues),
		"donjons_commission": set(donjons), "flags": dict(flags or {}), "passages": passages or {},
		"rangs_guilde": rangs or {}, "relations": relations or {}, "intro_raison": raison, "events": {},
		"clause_fn": lambda c: acces.clauses_remplies({"inventaire": list(sac)}, [c], lambda _i: None), **autres}


def visibles(doc, noeud=None, *args, **faits) -> set:
	"""Ids des choix visibles au nœud (départ par défaut), pour les faits de `contexte`."""
	return {c["id"] for c in pnj._choix_visibles(doc, noeud or doc["dialogue"]["noeud_depart"], contexte(*args, **faits))}
