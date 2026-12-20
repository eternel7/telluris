#!/usr/bin/env python
# dev/gen_traces_grigori.py
# Traces des Grigori, des rangs D à B (Auteur, 20/12/2026 ; docs/plan_traces_grigori.md,
# docs/lore/personnages/20261220_trame_principale_trois_fils.md).
#
# Des lignes gravées dans une langue que personne ne lit (l'hénochien, « la langue des anges ») suivent
# l'aventurier dès ses premiers rangs. On les remarque, on les recopie, on les oublie. Elles n'expliquent
# rien. Les Grigori ne sont la cause de rien : ni des portails, ni de la boîte de Villard, ni de Jumièges.
#
#   D · Philibert (catacombes) : une pierre gravée au fond de l'ossuaire ; Maëlys l'a recopiée, autrefois.
#   C · Aélis (Archives des Seuils), Jumièges réussie : la ligne relevée autour du portail du chœur.
#   C · Villard (Cour des Arches), la pièce derrière le mur réussie : le signe de la plaque de bronze, qu'il élude.
#   B · Aélis, les vestiges réussis : la ligne du seuil de l'arche éteinte, posée sur celle de Jumièges.
#   B · Maëlys, les vestiges réussis : sa liasse de copies, l'ossuaire « il y a des années ».
#   B · La porte qui ne devait pas s'ouvrir : AUCUNE trace, volontairement.
#
# AJOUTS SEULEMENT : chaque PNJ est RELU au dump le plus récent ; on n'y pose qu'un choix (avant le congé) et
# ses nœuds, remplacés à l'identique au rejeu (idempotent). Aucune mécanique, aucune XP, aucun objet.
# ⚠️ UN SEUL FICHIER À IMPORTER (CLAUDE.md §18) : seuls les PNJ qui changent partent.
#
# Usage : python dev/gen_traces_grigori.py [jsons/telluris-dump-….json]
# Sortie : jsons/traces_grigori_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "jsons", "traces_grigori_a_importer.json")

PHILIBERT = "pnj:philibert_des_catacombes"
AELIS = "pnj:aelis_de_montfaucon_archives"
VILLARD = "pnj:villard_de_honnecourt"
MAELYS = "pnj:maelys"

Q_JUMIEGES = "quete:escorte_aelis_abbaye_de_jumieges"
Q_PIECE = "quete:piece_derriere_le_mur"
Q_VESTIGES = "quete:vestiges_du_premier_passage"

# Choix de congé devant lesquels le choix neuf se glisse (le congé reste le dernier).
CONGES = ("fin", "rien")


def reussie(qid):
	return {"quete_reussie": {"id": qid}}


def choix(id_, label, next_, condition=None):
	c = {"id": id_, "label": label, "next": next_}
	if condition:
		c["condition"] = condition
	return c


def noeud(texte, *les_choix):
	return {"texte": texte, "choix": list(les_choix)}


# (PNJ, nœud où le choix s'ajoute, choix, nœuds ajoutés). Le nœud de retour est celui d'où l'on vient.
TRACES = [
	# ── D · Philibert, au fond de l'ossuaire ──────────────────────────────────────────────────────
	(PHILIBERT, "accueil",
	 choix("grigori", "« Vous lisez les murs. Il y a autre chose que des os, là-dessous ? »", "grigori_01"),
	 {
		 "grigori_01": noeud(
			 "Philibert se tait un moment, la lanterne éteinte contre la hanche. « Une pierre. Au fond de "
			 "l'ossuaire, derrière une rangée de crânes que personne n'a rangés, ni moi ni les autres. Des signes "
			 "gravés dessus. Pas des lettres. » Du bout du doigt, il trace dans la poussière de la table trois "
			 "traits, une boucle, un point, puis les efface du plat de la main. « Ça ne se lit pas. Ça se regarde. »",
			 choix("qui", "« Quelqu'un d'autre l'a vue ? »", "grigori_02"),
			 choix("retour", "Revenir.", "accueil")),
		 "grigori_02": noeud(
			 "« La maîtresse de la Guilde. Elle est descendue une fois, sans escorte, avec une lanterne qui "
			 "marchait. Elle a recopié les signes sur un vélin, deux fois, pour être sûre. » Il sourit. « Elle n'a "
			 "rien demandé. Ceux qui posent des questions, en bas, on les entend de loin. Elle, on ne l'a pas "
			 "entendue. »",
			 choix("retour", "Revenir.", "accueil")),
	 }),
	# ── C · Aélis, la ligne du chœur de Jumièges ─────────────────────────────────────────────────
	(AELIS, "accueil",
	 choix("grigori_jumieges", "« À Jumièges, autour du portail… ces signes dans la pierre du chœur ? »",
		   "grigori_jumieges", reussie(Q_JUMIEGES)),
	 {
		 "grigori_jumieges": noeud(
			 "Aélis tire de sous la pile un feuillet à part, plié en quatre, plus usé que les autres. « Je les ai "
			 "relevés le premier soir, à la lueur du portail. Ce n'est pas une de mes trois théories. » Elle le "
			 "déplie : une ligne de signes anguleux, une boucle, un point. « Ce n'est pas une écriture "
			 "d'Architecte. Ni de Lutècia, ni de Rome, ni d'aucun registre de ces galeries. Les vieux maîtres "
			 "disent que c'est la langue des anges, et ils parlent d'autre chose. » Elle replie la feuille "
			 "le long des plis. « Je ne sais même pas si on l'a gravée avant le portail, ou après. »",
			 choix("retour", "Revenir.", "accueil")),
	 }),
	# ── C · Villard, la plaque de bronze ─────────────────────────────────────────────────────────
	(VILLARD, "etabli",
	 choix("grigori_plaque", "« La plaque de bronze de la boîte… ce signe, dans le coin ? »", "grigori_plaque",
		   reussie(Q_PIECE)),
	 {
		 "grigori_plaque": noeud(
			 "Villard repose son compas. Il ne regarde pas la plaque, posée au bout de l'établi sous un chiffon ; "
			 "il regarde vos mains. « Une marque de maître d'œuvre. Une marque de passage. Il y en a sur toutes "
			 "les vieilles pièces. » Il tire le chiffon d'un coup sec sur le coin de la plaque. « Ça ne veut rien "
			 "dire. » Il reprend son compas et trace un cercle, puis un second par-dessus le premier, sans s'en "
			 "apercevoir.",
			 choix("retour", "Revenir.", "etabli")),
	 }),
	# ── B · Aélis, deux lignes l'une sur l'autre ─────────────────────────────────────────────────
	(AELIS, "accueil",
	 choix("grigori_deux", "« La ligne gravée sur le seuil de l'arche éteinte… »", "grigori_deux",
		   reussie(Q_VESTIGES)),
	 {
		 "grigori_deux": noeud(
			 "Aélis pose côte à côte deux feuillets : celui de Jumièges, usé aux plis, et un neuf, relevé sous "
			 "l'arche éteinte. Elle les fait glisser l'un sur l'autre, à contre-jour de la fenêtre. Trois signes "
			 "se recouvrent exactement. Les autres, non. « La même main ? Ou la même langue, écrite par deux mains "
			 "qui ne se sont jamais vues ? » Elle ne lâche pas les feuilles. « Et le nom de Mu, sous la clé de "
			 "voûte, n'est pas dans cette langue-là. Quelqu'un est passé par ces deux portes. Avant les Frères, "
			 "ou après. Je ne sais même pas ça. »",
			 choix("retour", "Revenir.", "accueil")),
	 }),
	# ── B · Maëlys, la liasse du tiroir ──────────────────────────────────────────────────────────
	(MAELYS, "accueil",
	 choix("grigori_copies", "« Aélis a rapproché deux inscriptions : Jumièges, et l'arche sous les catacombes. »",
		   "grigori_copies", reussie(Q_VESTIGES)),
	 {
		 "grigori_copies": noeud(
			 "Maëlys ne répond pas. Elle ouvre un tiroir de la grande table, en sort une liasse de vélins nouée "
			 "d'un ruban passé et en tire un, sans chercher : trois traits, une boucle, un point. Elle le pose "
			 "devant vous. « L'ossuaire, il y a des années. Et d'autres, au fond de donjons qui ne se touchent "
			 "pas. » Elle remet le vélin dans la liasse et renoue le ruban. « Dites à Aélis de garder ses copies. "
			 "Et de ne les montrer qu'à moi. » Sa main reste un instant sur le tiroir fermé.",
			 choix("retour", "Revenir.", "accueil")),
	 }),
]
PNJ = tuple(dict.fromkeys(p for p, *_ in TRACES))


def _sans_rev(doc):
	d = copy.deepcopy(doc)
	d.pop("_rev", None)
	return d


def poser(doc, ou, le_choix, noeuds):
	"""Glisse `le_choix` dans le nœud `ou` (avant le congé ; remplacé s'il y est déjà) et pose `noeuds`."""
	tous = doc["dialogue"]["noeuds"]
	liste = [c for c in tous[ou]["choix"] if c.get("id") != le_choix["id"]]
	rang = next((i for i, c in enumerate(liste) if c.get("id") in CONGES), len(liste))
	liste.insert(rang, copy.deepcopy(le_choix))
	tous[ou]["choix"] = liste
	for nid, n in noeuds.items():
		tous[nid] = copy.deepcopy(n)


def generer(par_id):
	"""Les PNJ des traces, RELUS au dump puis complétés. Tous sont rendus (le filtre du delta est dans `main`)."""
	manquants = [p for p in PNJ if p not in par_id]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	docs = {p: _sans_rev(par_id[p]) for p in PNJ}
	for pid, ou, le_choix, noeuds in TRACES:
		if ou not in docs[pid]["dialogue"]["noeuds"]:
			sys.exit(f"ERREUR : {pid} n'a pas de nœud « {ou} »")
		poser(docs[pid], ou, le_choix, noeuds)
	return [docs[p] for p in PNJ]


def dernier_dump(argv):
	if len(argv) > 1:
		return argv[1]
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		sys.exit("ERREUR : aucun dump jsons/telluris-dump-*.json")
	return dumps[-1]


def main(argv):
	with open(dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = [d for d in generer(par_id) if d != _sans_rev(par_id[d["_id"]])]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs ({', '.join(d['_id'] for d in docs)}) → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
