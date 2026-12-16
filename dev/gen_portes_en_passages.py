#!/usr/bin/env python
# dev/gen_portes_en_passages.py
# Portes de rempart des cités HORS DE FRANCE remplacées par une simple connexion interne (demande du 16/12/2026) :
# la paire de lieux `Porte de rempart` (extérieur + intérieur, image du fonds générique `porte_de_ville_*`) et ses
# trois liens (carte → extérieur, extérieur → intérieur, intérieur → carte) deviennent UN lien `passage` sur la
# carte de la cité, de la case de la porte extérieure à celle de la porte intérieure — la forme déjà en place à
# Orléans, Reykjavik, Aksoum, Akureyri et pour trois portes d'Aix (`passe_muraille`, `grille_matieres` la lisent).
#
#   python dev/gen_portes_en_passages.py [jsons/telluris-dump-….json]
#     → jsons/portes_en_passages_a_importer.json : liens neufs + `{"_id", "_deleted": true}` des 42 lieux-portes
#       et de leurs 63 liens. Rejoué après import : plus aucune porte, rien à écrire.
#
# Libellés (le bouton lu à l'AUTRE bout, CLAUDE.md § 11 bis) : le nœud du dehors garde celui de la carte
# (« au-delà des remparts », lu depuis le dedans) ; le nœud du dedans reprend le sien s'il en a un (« Entrer dans
# le Palais », Bucarest), sinon « entrer dans la fortification », comme Aix.
# ⚠️ Les générateurs qui ont posé ces portes (gen_petra, gen_camelot, gen_ports_manche…) les recréeraient s'ils
# étaient rejoués tels quels.

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "portes_en_passages_a_importer.json")
CATEGORIE_PORTE = "Porte de rempart"   # utils/passe_muraille.CATEGORIE_PORTE
FRANCE = "lieu:france"
LABEL_DEHORS = "au-delà des remparts"
LABEL_DEDANS = "entrer dans la fortification"
METADATA = {"type": "passage", "status": "ouvert"}


def pays_de(lieu_id, par_id):
	cur = par_id.get(lieu_id)
	for _ in range(10):
		if not cur or cur.get("categorie") == "pays":
			break
		cur = par_id.get(cur.get("lieu_parent"))
	return cur["_id"] if cur and cur.get("categorie") == "pays" else None


def portes_hors_de_france(par_id):
	return {i for i, d in par_id.items() if d.get("type") == "lieu" and d.get("categorie") == CATEGORIE_PORTE
			and pays_de(d.get("lieu_parent"), par_id) not in (None, FRANCE)}


def _est_exterieur(porte):
	return porte["_id"].endswith("_exterieur") or "extérieur" in (porte.get("label") or "").lower()


def convertir(par_id):
	"""PURE. (liens neufs, suppressions, erreurs) pour toutes les portes hors de France du dump `par_id`."""
	portes = portes_hors_de_france(par_id)
	liens = [d for d in par_id.values() if d.get("type") == "connection"
			 and any(n.get("lieu") in portes for n in d.get("nodes") or [])]
	vers_carte, paires, erreurs = {}, [], []
	for l in liens:
		dans = [n for n in l["nodes"] if n.get("lieu") in portes]
		if len(dans) == 2:
			paires.append(l)
		elif len(dans) == 1:
			carte = next(n for n in l["nodes"] if n.get("lieu") not in portes)
			if dans[0]["lieu"] in vers_carte:
				erreurs.append(f"{dans[0]['lieu']} : deux liens vers une carte")
			vers_carte[dans[0]["lieu"]] = carte
	neufs, vus = [], set()
	for l in sorted(paires, key=lambda d: d["_id"]):
		a, b = (par_id[n["lieu"]] for n in l["nodes"])
		if _est_exterieur(a) == _est_exterieur(b):
			erreurs.append(f"{l['_id']} : impossible de distinguer l'extérieur de l'intérieur")
			continue
		ext, int_ = (a, b) if _est_exterieur(a) else (b, a)
		dehors, dedans = vers_carte.get(ext["_id"]), vers_carte.get(int_["_id"])
		if not dehors or not dedans or dehors["lieu"] != dedans["lieu"] or dehors["lieu"] != ext.get("lieu_parent"):
			erreurs.append(f"{l['_id']} : cases de la carte introuvables ou sur deux cartes")
			continue
		cite = dehors["lieu"].split(":", 1)[1]
		(xe, ye), (xi, yi) = dehors["pos"], dedans["pos"]
		_id = f"link:{cite}_{xe}_{ye}_to_{cite}_{xi}_{yi}"
		if _id in par_id or _id in vus:
			erreurs.append(f"{_id} : id déjà pris")
			continue
		vus.add(_id)
		neufs.append({"_id": _id, "type": "connection", "nodes": [
			{"lieu": dedans["lieu"], "pos": [xi, yi], "label": dedans.get("label") or LABEL_DEDANS},
			{"lieu": dehors["lieu"], "pos": [xe, ye], "label": dehors.get("label") or LABEL_DEHORS}],
			"metadata": dict(METADATA)})
	if len(paires) * 2 != len(portes) or len(vers_carte) != len(portes):
		erreurs.append(f"{len(portes)} portes, {len(paires)} paires, {len(vers_carte)} liens vers une carte")
	suppressions = [{"_id": i, "_deleted": True} for i in sorted(portes | {l["_id"] for l in liens})]
	return neufs, suppressions, erreurs


def dernier_dump(argv):
	if len(argv) > 1:
		return argv[1]
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("ERREUR : aucun jsons/telluris-dump-*.json")
	return dumps[-1]


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	chemin = dernier_dump(argv)
	with open(chemin, encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	neufs, suppressions, erreurs = convertir(par_id)
	if erreurs:
		sys.exit("ERREUR :\n  " + "\n  ".join(erreurs))
	if not neufs and not suppressions:
		print("Rien à importer : plus aucune porte de rempart hors de France.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(neufs + suppressions, ensure_ascii=False, indent=2) + "\n")
	par_cite = {}
	for l in neufs:
		par_cite[l["nodes"][0]["lieu"]] = par_cite.get(l["nodes"][0]["lieu"], 0) + 1
	print(f"{os.path.basename(chemin)} → {os.path.relpath(SORTIE, RACINE)} : {len(neufs)} passage(s) "
		  f"({', '.join(f'{c[5:]} {n}' for c, n in sorted(par_cite.items()))}), {len(suppressions)} suppression(s)")


if __name__ == "__main__":
	main(sys.argv)
