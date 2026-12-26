#!/usr/bin/env python
# dev/gen_retrait_quetes_cite.py
# Remet un personnage à zéro sur les quêtes d'UNE cité (Zora à Rome, Auteur 26/12/2026) : quêtes en cours et terminées,
# énigmes, combats de salle, influence des personnalités, et la réputation (+1 par réussite) que ces quêtes ont donnée.
# GARDÉS : XP et argent gagnés, lieux visités, passages, rang et carte de guilde, carnet, bestiaire.
# ⚠️ L'import est un PUT COMPLET : ce qui a été joué depuis le dump est perdu → régénérer sur un dump frais.
#
#   python dev/gen_retrait_quetes_cite.py "Zora Scarmouche" lieu:rome [dump.json] → jsons/retrait_quetes_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
SORTIE = os.path.join(RACINE, "jsons", "retrait_quetes_a_importer.json")


def lieux_de(cite, par_id):
	"""La cité et tout lieu qui y mène par `lieu_parent`."""
	def dedans(i, vus=()):
		return i == cite or (i in par_id and i not in vus and dedans(par_id[i].get("lieu_parent"), (*vus, i)))
	return {i for i, d in par_id.items() if d.get("type") == "lieu" and dedans(i)}


def retirer(perso, cite, par_id, gain=1):
	"""(personnage remis à zéro, relations corrigées, quêtes retirées). Ne mute rien ; rejouable (deuxième passe vide)."""
	c, lieux = copy.deepcopy(perso), lieux_de(cite, par_id)
	c.pop("_rev", None)
	personnalites = {i for i, d in par_id.items() if (d.get("influence") or {}).get("cite") == cite}

	def d_ici(q):
		return q.get("giver") in lieux | personnalites or q.get("cite") == cite

	retirees = [q for q in c.get("quetes_terminees") or [] if d_ici(q)]
	for champ in ("quetes_actives", "quetes_terminees"):
		c[champ] = [q for q in c.get(champ) or [] if not d_ici(q)]
	for champ, garde in (
			("enigmes", lambda k, v: not set((par_id.get(k) or {}).get("lieux") or []) & lieux),
			("influence", lambda k, v: k not in personnalites),
			("influence_offres", lambda k, v: k not in personnalites),
			("gardes_levees", lambda k, v: k not in lieux)):
		if champ in c:
			c[champ] = {k: v for k, v in c[champ].items() if garde(k, v)}
	if "battle_maps_gagnees" in c:
		c["battle_maps_gagnees"] = [x for x in c["battle_maps_gagnees"] if x not in lieux]
	relations = []
	for d in par_id.values():
		if d.get("type") != "relation" or d.get("character_id") != perso["_id"]:
			continue
		n = sum(1 for q in retirees if q.get("giver") == d.get("lieu_id") and not q.get("echec"))
		if n:
			r = {k: copy.deepcopy(v) for k, v in d.items() if k != "_rev"}
			r["value"] = max(0, r["value"] - n * gain)
			relations.append(r)
	return c, relations, retirees


def personnage(par_id, nom):
	persos = [d for d in par_id.values() if d.get("type") == "character" and f"{d.get('prenom')} {d.get('nom')}" == nom]
	if len(persos) != 1:
		sys.exit(f"ERREUR : {len(persos)} personnage(s) nommé(s) {nom}")
	return persos[0]


def main():
	from models.character_stats import QUETE_REUSSITE_RELATION_DELTA
	if len(sys.argv) < 3:
		sys.exit("Usage : gen_retrait_quetes_cite.py \"Prénom Nom\" lieu:cite [dump.json]")
	dump = sys.argv[3] if len(sys.argv) > 3 else sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	perso = personnage(par_id, sys.argv[1])
	c, relations, retirees = retirer(perso, sys.argv[2], par_id, QUETE_REUSSITE_RELATION_DELTA)
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump([c, *relations], f, ensure_ascii=False, indent=1)
	print(f"{len(retirees)} quête(s) retirée(s), {len(relations)} relation(s) corrigée(s) → {SORTIE}")
	print("Gardés :", sum((q.get("recompenses") or {}).get("xp") or 0 for q in retirees), "XP et",
		  sum((q.get("recompenses") or {}).get("cuivre") or 0 for q in retirees), "cuivre")
	for k in c:
		if c[k] != perso.get(k):
			print("  modifié :", k)
	for r in relations:
		print("  ", r["lieu_id"], par_id[r["_id"]]["value"], "→", r["value"])


if __name__ == "__main__":
	main()
