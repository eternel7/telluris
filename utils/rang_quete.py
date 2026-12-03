"""Rang d'une quête DÉDUIT DE LA MENACE de sa cible (pur, DB injectée).

Quêtes kill / collect / chasse : le rang est celui de la bête à affronter, mesurée comme le
reste du jeu (`potentiel.potentiel_menace` → `potentiel.rang_de_potentiel`) :
- kill, collect d'une matière animale : l'espèce sous le grade de RÉFÉRENCE
  (`potentiel.RANG_PROFIL_REFERENCE`, ce que l'espèce EST — même lecture que /admin/table) ;
  collect : espèce de `focalisation.especes_de_carcasse` (`source_espece`, puis le nom) ;
- chasse : l'élite à son grade résolu (`objectif.profil`).
Une collecte de ressource (aucune espèce) ou une cible illisible ⇒ None.

Avant (Auteur, 03/12) : toute quête sans `rang` écrit valait F — les générées l'avaient même
en dur. Un F STOCKÉ sur une quête kill / collect / chasse est donc tenu pour « non renseigné »
(`rang_affiche`) : aucune migration, les snapshots déjà acceptés se lisent juste (CLAUDE.md §4).
Un rang écrit au-dessus de F garde le dernier mot.
"""

from utils.recrutement import RANGS

TYPES_MENACE = ("kill", "collect", "chasse")


def rang_menace(objectif: dict | None, get_doc_fn) -> str | None:
	"""Rang de la menace de la cible d'un objectif, ou None (type sans bête, cible illisible)."""
	obj = objectif or {}
	t, cible = obj.get("type"), obj.get("cible")
	if t not in TYPES_MENACE or not isinstance(cible, str):
		return None
	from utils import potentiel, xp_monstre   # paresseux : potentiel → simulateur → combat
	profil = potentiel.RANG_PROFIL_REFERENCE
	if t == "collect":
		from utils import focalisation   # paresseux : focalisation importe quetes
		candidates = focalisation.especes_de_carcasse(cible, get_doc_fn)
		espece = next((e for e in candidates if get_doc_fn(e)), None)
	else:
		espece = cible
		if t == "chasse" and obj.get("profil"):
			profil = obj["profil"]
	if not espece:
		return None
	v = xp_monstre.potentiel_specimen(espece, profil, get_doc_fn)
	return potentiel.rang_de_potentiel(v) if v is not None else None


def rang_affiche(q: dict | None, get_doc_fn) -> str:
	"""Rang à AFFICHER d'une quête (offre ou snapshot) : le rang écrit s'il dépasse F, sinon
	la menace de sa cible, sinon le rang écrit, sinon F."""
	q = q or {}
	ecrit = q.get("rang") if q.get("rang") in RANGS else None
	if ecrit and ecrit != RANGS[0]:
		return ecrit
	return rang_menace(q.get("objectif"), get_doc_fn) or ecrit or RANGS[0]
