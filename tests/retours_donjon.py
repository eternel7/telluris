# tests/retours_donjon.py
# Entrées dérobées d'un donjon à ÉTAGES, pour les tests de générateurs (et le contrôle d'un donjon posé à la main).
#
# On entre par l'étage 1 (gardé : sceau, mandat, rang) ; le dernier étage ressort souvent droit à la surface. Une
# connexion se parcourt dans les DEUX sens : sans `"bouton": false` sur le nœud de la SURFACE, ce retour devient,
# vu du portail, un bouton qui mène tout droit à l'étage profond — sceau et étages sautés (porte du Nord → brasier
# de Muspell, forteresse d'Akureyri → source de Niflheim, deux temples de Pétra : corrigés le 06/12).
#
# `entrees_derobees(connexions, docs)` → `[(link_id, surface, étage, rang de l'étage)]`, vide si tout va bien :
# un lien surface ↔ étage de rang ≥ 2 est une faute si on peut en partir depuis la surface (pas de `bouton: false`
# sur son nœud, cf. `utils.lieux.depart_interdit`) et que l'étage n'a pas son propre bloc `acces`.


def entrees_derobees(connexions, docs):
	fautes = []
	donjons = [d for d in docs.values() if d.get("type") == "donjon" and d.get("mode") == "etages"]
	for dj in donjons:
		etages = [e.get("lieu") for e in dj.get("battle_maps") or []]
		for conn in connexions:
			nodes = [n for n in conn.get("nodes") or [] if isinstance(n, dict)]
			if len(nodes) != 2:
				continue
			for k in (0, 1):
				surface, etage = nodes[k], nodes[1 - k]
				if surface.get("lieu") in etages or etage.get("lieu") not in etages:
					continue
				rang = etages.index(etage["lieu"]) + 1
				if rang < 2 or surface.get("bouton") is False or "acces" in (docs.get(etage["lieu"]) or {}):
					continue
				fautes.append((conn.get("_id"), surface["lieu"], etage["lieu"], rang))
	return fautes
