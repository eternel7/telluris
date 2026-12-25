#!/usr/bin/env python
# dev/gen_repliques_cristaux.py
# Quatre répliques de Notre-Dame accordées au lore des cristaux (Auteur, 25/10 et 25/12/2026) :
#   · la mine d'Auxerre donne surtout des jaunes, parfois des violets, et ses convois approvisionnent Lutècia ;
#   · un cristal JAUNE paie chaque passage, la gemme VIOLETTE tient l'ancrage.
# Dialogue seul : un passage de texte par PNJ, le reste du doc est celui du dump. Rejeu sans effet.
# ⚠️ Aénor dit où le JOUEUR en trouve : le butin de la mine d'Auxerre n'en contient pas, d'où les catacombes et Chartres.
# Usage : python dev/gen_repliques_cristaux.py [jsons/telluris-dump-….json]

import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RACINE, os.path.join(RACINE, "dev")]
import gen_echos_du_colisee as E  # noqa: E402
from utils import lint_dialogues  # noqa: E402

G = E.G
SORTIE = os.path.join(RACINE, "jsons", "repliques_cristaux_a_importer.json")
# (PNJ, nœud, passage du dump, passage corrigé)
REPLIQUES = [
	("pnj:aenor_de_sully", "refus_cristal",
	 "« On en trouve tout au fond des catacombes, et, dit-on, dans le coffre du puits de Chartres. Revenez avec un cristal. »",
	 "« Les nôtres viennent d'Auxerre, par caisses, et chacun est compté avant d'entrer ici. Pour le vôtre, descendez. Il en "
	 "reste quelques-uns tout au fond des catacombes, et, dit-on, dans le coffre du puits de Chartres. Revenez avec un cristal. »"),
	("pnj:dame_eleonore_de_rochefort_lutecia", "portail",
	 "La même caisse, taillée en gemmes violettes par les ateliers du quartier, fait tourner cette arche : une gemme de deux "
	 "cent cinquante grammes, et le passage s'ouvre vers n'importe quel point du monde connu. »",
	 "La même caisse, ici, ouvre des routes. Ce sont des jaunes, presque tous : un cristal fond dans la roue de l'autel, et "
	 "quelqu'un passe, vers n'importe quel point du monde connu. Les violets sont rares. Ceux-là, on les taille, et ils "
	 "tiennent l'ancrage. »"),
	("pnj:frere_martin_de_clairvaux_lutecia", "bruit",
	 "« Nos cristaux passent chez les tailleurs du quartier et en ressortent en gemmes violettes de deux cent cinquante "
	 "grammes. Une gemme, un voyage. J'ai fait le calcul pour les sept caisses.",
	 "« Nos caisses sont pleines de jaunes, avec un violet de temps en temps, que les tailleurs du quartier gardent pour "
	 "l'autel. Un cristal jaune, un voyage. J'ai fait le calcul pour les sept caisses."),
	("pnj:templier_florian_bouzereau", "gemmes",
	 "« Une gemme violette de deux cent cinquante grammes, pas plus lourde que ça, posée au cœur de l'autel, et l'arche vous "
	 "ouvre un chemin jusqu'à l'autre bout du monde connu.",
	 "« Une gemme violette de deux cent cinquante grammes, pas plus lourde que ça, posée au cœur de l'autel, et l'arche tient. "
	 "Après, c'est un cristal jaune par tête, et elle vous ouvre un chemin jusqu'à l'autre bout du monde connu."),
]


def generer(par_id):
	docs = []
	for pid, noeud, avant, apres in REPLIQUES:
		doc = json.loads(json.dumps(G.sans_rev(par_id[pid])))
		n = doc["dialogue"]["noeuds"][noeud]
		if apres not in n["texte"]:
			if n["texte"].count(avant) != 1:
				raise SystemExit(f"ERREUR : {pid} / {noeud} a changé depuis l'écriture du générateur, à relire.")
			n["texte"] = n["texte"].replace(avant, apres)
		docs.append(doc)
	return docs


def main(argv):
	with open(G.V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	assert generer({**par_id, **{d["_id"]: d for d in docs}}) == docs, "rejeu non idempotent"
	bilan = lint_dialogues.analyser(docs)
	if bilan["erreurs"]:
		sys.exit("ERREUR : " + json.dumps(bilan["trouvailles"], ensure_ascii=False, indent=1))
	docs = [d for d in docs if G.sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)} ; avertissements : {bilan['avertissements']}")


if __name__ == "__main__":
	main(sys.argv)
