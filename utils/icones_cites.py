"""Icônes des cités sur la carte d'un pays (pur).

Une cité (`categorie` dans `CATEGORIES_CITE`) reliée à la carte d'un pays y reçoit une icône,
comme une implantation (`colonisation.icones_carte`), posée au BARYCENTRE des points de
connexion qui y mènent depuis cette carte (Londres : 12 points, une icône). Fichier cherché
dans `towns/`, du plus propre au plus général :
  1. `cite_icon_<slug>`            propre à `lieu:<slug>` ;
  2. `cite_<type>_icon_<region>`   type = `sous_categorie` (capitale, ville, village ; autre ⇒ ville),
                                   région de `rules:regions` (`zones.region_de`, parents compris) ;
aucun ⇒ pas d'icône (le marqueur de passage reste). Extensions : webp > png > jpg.
Images : `dev/gen_images_cites.py`. Rien n'est stocké : relu à chaque /play.
"""
from utils import zones

CATEGORIES_CITE = ("ville",)
TYPES = ("capitale", "ville", "village")
TYPE_DEFAUT = "ville"
EXTENSIONS = (".webp", ".png", ".jpg", ".jpeg")


def type_cite(lieu: dict) -> str:
	t = (lieu or {}).get("sous_categorie")
	return t if t in TYPES else TYPE_DEFAUT


def slug(lieu_id: str) -> str:
	return str(lieu_id or "").split(":", 1)[-1]


def _premier(bases, fichiers) -> str | None:
	presents = set(fichiers or ())
	for base in bases:
		for ext in EXTENSIONS:
			if base + ext in presents:
				return base + ext
	return None


def fichier_icone(lieu: dict, region: str | None, fichiers) -> str | None:
	"""Icône d'une cité : la sienne, sinon celle de son type dans sa région, sinon None."""
	bases = [f"cite_icon_{slug((lieu or {}).get('_id'))}"]
	if region:
		bases.append(f"cite_{type_cite(lieu)}_icon_{region}")
	return _premier(bases, fichiers)


def barycentre(positions) -> tuple[float, float]:
	"""Barycentre des positions DISTINCTES (deux liens sur une même case ne la comptent qu'une fois)."""
	pts = sorted({(float(p[0]), float(p[1])) for p in positions})
	return (round(sum(x for x, _ in pts) / len(pts), 2), round(sum(y for _, y in pts) / len(pts), 2))


def icones_cites(connexions, pays_id: str, get_doc_fn, est_fermee, regles_regions: dict | None,
				 fichiers) -> list[dict]:
	"""`[{x, y, fichier, label, type, lieu}]` des cités reliées à `pays_id` qui ont une icône ;
	x, y = barycentre (cases, décimales) des nœuds posés sur le pays. `est_fermee(conn)` écarte
	ce que la liste des sous-lieux cache (même filtre que les marqueurs). Trié par lieu."""
	points: dict = {}
	for conn in connexions or []:
		if est_fermee(conn):
			continue
		noeuds = conn.get("nodes") or []
		ici = [n for n in noeuds if (n or {}).get("lieu") == pays_id and len(list(n.get("pos") or [])) >= 2]
		autres = {(n or {}).get("lieu") for n in noeuds if (n or {}).get("lieu") not in (None, pays_id)}
		for lid in autres:
			for n in ici:
				points.setdefault(lid, []).append(list(n["pos"])[:2])
	out = []
	for lid in sorted(points):
		doc = get_doc_fn(lid) or {}
		if doc.get("categorie") not in CATEGORIES_CITE:
			continue
		fichier = fichier_icone(doc, zones.region_de(doc, regles_regions, get_doc_fn), fichiers)
		if not fichier:
			continue
		x, y = barycentre(points[lid])
		out.append({"x": x, "y": y, "fichier": fichier, "label": doc.get("label", ""),
					"type": type_cite(doc), "lieu": lid})
	return out
