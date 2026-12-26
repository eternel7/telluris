"""Sortie directe des maisons de guilde (Auteur, 26/12/2026) : depuis le comptoir et le bureau du
maître, un bouton « Ressortir dans la ville » qui saute les pièces restantes et la façade.

- Une connexion par lieu de départ, vers la case de la cité où s'ouvre la maison (relue sur sa porte
  actuelle, jamais recopiée).
- SENS UNIQUE : `"bouton": false` sur le nœud de la cité (`lieux.depart_interdit`) — aucun bouton ni
  marqueur depuis la rue, on entre toujours par la façade, et le bureau reste gardé.
- Pas depuis la réception (Auteur, 26/12) : « sortir dans la rue » y est déjà, le bouton ferait double
  emploi. Une sortie en base que ce lot ne veut plus part en `_deleted`.
- Rien pour une implantation : sa maison de guilde (`guilde_colonie`) n'a qu'une pièce, dont le lien
  posé par `colonisation.creer_sous_lieu` donne déjà sur la carte.
- Le label d'un nœud est le bouton qui MÈNE à ce nœud (CLAUDE.md §11 bis).

⚠️ La case est écrite dans chaque connexion : déplacer la porte d'une guilde (🎯 dans l'éditeur) ne
déplace pas ses sorties. Relancer ce générateur après l'export suivant les réaligne.

Usage : python dev/gen_sorties_guilde.py [dump.json]
Sortie : jsons/sorties_guilde_a_importer.json (delta seul)
"""

import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from dev.dumps import dump_demande  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "sorties_guilde_a_importer.json")
LABEL = "Ressortir dans la ville"
DEPARTS = {"guilde_aventurier_comptoir", "bureau_maitre_guilde"}
# Les pièces d'une maison, traversées pour retrouver sa porte sur la cité.
MAISON = DEPARTS | {"guilde_aventurier", "guilde_aventurier_exterieur"}
PREFIXE = "link:sortie_directe_"


def _slug(_id: str) -> str:
	return _id.split(":", 1)[1]


def _voisins(liens: list, lieu_id: str) -> list:
	"""`[(nœud d'en face)]` des connexions de ce lieu, sorties directes de ce lot exclues."""
	out = []
	for lien in liens:
		if lien["_id"].startswith(PREFIXE):
			continue
		ici = [n for n in lien["nodes"] if n.get("lieu") == lieu_id]
		autres = [n for n in lien["nodes"] if n.get("lieu") != lieu_id]
		if ici and len(autres) == 1:
			out.append(autres[0])
	return out


def porte_de_la_maison(par_id: dict, liens: list, lieu_id: str) -> dict:
	"""Nœud de la cité par lequel on entre dans la maison dont `lieu_id` est une pièce."""
	cite = par_id[lieu_id]["lieu_parent"]
	vus, file, portes = {lieu_id}, [lieu_id], []
	while file:
		for n in _voisins(liens, file.pop(0)):
			if n["lieu"] == cite:
				portes.append(n)
			elif n["lieu"] not in vus and (par_id.get(n["lieu"]) or {}).get("categorie") in MAISON:
				vus.add(n["lieu"])
				file.append(n["lieu"])
	if len(portes) != 1:
		raise SystemExit(f"ERREUR : {lieu_id} — {len(portes)} porte(s) sur {cite}, une seule attendue.")
	return portes[0]


def sorties(par_id: dict) -> list:
	"""Toutes les connexions de sortie directe voulues, déjà en base ou non."""
	liens = [d for d in par_id.values() if d.get("type") == "connection"]
	out = []
	for lieu_id in sorted(i for i, d in par_id.items() if d.get("categorie") in DEPARTS):
		cite = par_id[lieu_id]["lieu_parent"]
		if any(n["lieu"] == cite for n in _voisins(liens, lieu_id)):
			continue  # donne déjà sur la ville
		porte = porte_de_la_maison(par_id, liens, lieu_id)
		out.append({
			"_id": f"{PREFIXE}{_slug(lieu_id)}_to_{_slug(cite)}",
			"type": "connection",
			"nodes": [
				{"lieu": cite, "pos": list(porte["pos"]), "label": LABEL, "bouton": False},
				{"lieu": lieu_id, "pos": [0, 0]},
			],
			"metadata": {"type": "guilde_aventurier", "status": "ouvert"},
		})
	return out


def delta(par_id: dict) -> list:
	sans_rev = lambda d: {k: v for k, v in (d or {}).items() if k != "_rev"}  # noqa: E731
	voulues = sorties(par_id)
	ids = {d["_id"] for d in voulues}
	perimees = [{"_id": i, "_deleted": True} for i in sorted(par_id) if i.startswith(PREFIXE) and i not in ids]
	return [d for d in voulues if sans_rev(par_id.get(d["_id"])) != d] + perimees


def main(argv) -> None:
	with open(dump_demande(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = delta(par_id)
	print(f"{len(sorties(par_id))} sorties directes voulues, {len(docs)} à importer")
	if not docs:
		return
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump({"docs": docs}, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print("écrit :", os.path.relpath(SORTIE, RACINE))


if __name__ == "__main__":
	main(sys.argv)
