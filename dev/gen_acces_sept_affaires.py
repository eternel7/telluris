#!/usr/bin/env python
# dev/gen_acces_sept_affaires.py
# ACCÈS AUX SEPT AFFAIRES DE ROME (Auteur, 26/12/2026) : un commanditaire ne confie rien à un inconnu. Il parle à qui la
# ville CONNAÎT (`renom_min` palier `connu` à Rome) OU à qui vient avec Pasquino, le guide que donne le pape — et alors il
# accepte à contrecœur. Conception : docs/plan_sept_affaires_de_rome.md § 7.
#
# Aucun code moteur : l'offre mène à un nœud de MÉFIANCE, où le joueur répond par l'une des deux voies (pas de OU ni de
# négation de `renom_min` dans un choix) ; la condition est répétée sur l'acceptation (le serveur revalide choix par choix).
# « À votre service » = les conditions de PRÉSENCE de Pasquino, relues dans le dump : une seule vérité, le lieu n'importe pas.
# Docs RELUS, seul l'accès change (Hilaire et Aurelia ont été enrichis par d'autres lots). Rejouable.
# ⚠️ `gen_sept_affaires_de_rome` réécrit ces donneurs de zéro : le rejouer efface cette barrière (et les ajouts des autres lots).
#
#   python dev/gen_acces_sept_affaires.py [dump.json] [--remise-a-zero "Zora Scarmouche"]
#   → jsons/acces_sept_affaires_a_importer.json (l'option y joint le personnage sans ses quêtes de Rome, cf. gen_retrait_quetes_cite)

import argparse
import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

SORTIE = os.path.join(RACINE, "jsons", "acces_sept_affaires_a_importer.json")
ROME, PASQUINO, LIEU_DU_GUIDE = "lieu:rome", "pnj:pasquino_guide_du_pape", "lieu:porte_du_capitole"
RENOM = {"renom_min": {"cite": ROME, "palier": "connu"}}

# donneur : méfiance, réplique du renom, réplique du guide, demande faite à contrecœur devant le guide
TEXTES = {
	"anicius": (
		"« Rien qui regarde un passant. » Il vous détaille des bottes jusqu'au col, et s'arrête au col. « Votre nom ? Vous voyez, il "
		"ne me dit rien. Dans cette ville, on est quelqu'un, ou l'on marche derrière quelqu'un. »",
		"« On me connaît, à Rome. Demandez. »", "« Pasquino marche devant moi. »",
		"Il cherche l'autre toge pourpre des yeux, la trouve, et rajuste la sienne. « Ah. Le guide du pape. » Il baisse la voix. « Qu'il "
		"reste où il est. Il s'agit du sceau de mes pères. Un vieux garde du rempart, Decimus, l'a gardé par-devers lui. Il traîne au "
		"pied de l'échafaudage. Il dit que je lui dois quelque chose. »"),
	"rabirius": (
		"« Perdu ? Qui dit perdu ? » Le grain lui file entre les doigts. « Votre tête ne me dit rien. Je ne parle de mes pertes qu'aux "
		"gens qu'on connaît en ville. Ou à ceux que quelqu'un m'amène. »",
		"« Demandez mon nom sur le quai. »", "« C'est Pasquino qui m'amène. »",
		"Le nain referme le poing sur son grain. « Lui. » Il compte les pas qui le séparent du guide, puis ceux qui le séparent de l'eau. "
		"« Trois convois. Retrouvez-moi les bordereaux, ils doivent traîner dans les caves. On n'y descend plus trop, à cause des bêtes. "
		"Et lui, qu'il ne descende pas derrière vous. »"),
	"apicius": (
		"« Des bras, j'en ai quarante. » La cuillère vous désigne. « Un visage, cela se présente. Je ne confie rien à un convive que "
		"personne n'a invité. Que Rome me dise votre nom, ou que l'on vous tienne la porte. »",
		"« Rome connaît mon nom. »", "« Pasquino m'a tenu la porte. »",
		"La cuillère s'arrête en l'air. « Il a mangé ? » Il fait signe qu'on lui porte un plat, n'importe lequel, vite. « Qu'on le serve, "
		"et qu'il ne compte pas mes goûteurs. » Puis, plus bas : « Je cherche une caisse. Mon dernier service. Mon cuisinier est parti "
		"avec, Matius. Il doit cuire des soupes au Trastevere. »"),
	"caecilia": (
		"« Personne. » Elle pose la main sur le second couvert. « On m'a déjà posé des questions. Des gens très aimables, que nul ici ne "
		"connaissait. » Elle regarde la porte, puis vous. « Qui répond de vous ? »",
		"« Interrogez la salle. On me connaît. »", "« Pasquino, le guide du pape. »",
		"« Il dîne là, parfois. Dos au mur. » Elle tire le second couvert vers elle. « Mon fils dîne ici le mardi. Il a vingt-six ans. Il "
		"est allé à une réception, chez Marozia. Il n'en est pas revenu. » Ses doigts lissent la nappe, longtemps. « Demandez sans "
		"demander. Et ne lui demandez pas, à lui. »"),
	"hilaire_curie": (
		"La plume reste en l'air. « Je dois écrire qui me le demande. » Il attend, la pointe au-dessus de la page. « Un nom que la ville "
		"connaît, ou le nom de qui vous conduit. L'un des deux. Sinon la ligne reste blanche, et moi, je me tais. »",
		"« Écrivez le mien. On le connaît. »", "« Pasquino me conduit. »",
		"Il écrit quatre lettres et s'arrête. « Je le mets souvent, ce nom-là. » Son doigt remonte la colonne, hésite, et il tourne la page. "
		"« Filocalus m'écrivait depuis trente ans. Son dernier billet dit que les noms qu'on lui a fait graver ne sont pas ceux qui "
		"devraient être là. C'est moi qui lui avais transmis la commande. »"),
	"carpophore_salle": (
		"« On dit. » La chaîne repart. « Qui, on ? Vous, je vous remets pas. Ceux que je remets pas, ici, c'est des parieurs. » Il "
		"trempe son chiffon. « Trouvez quelqu'un qui réponde de vous. Ou toute la ville, ça m'ira. »",
		"« La ville me connaît. »", "« Pasquino m'attend à la grille. »",
		"La graisse goutte sur sa botte. Il ne l'essuie pas. « À la grille. Oui. » Il vous regarde les épaules, puis les pieds, comme on prend "
		"une mesure. « Ceux qu'il amène, d'habitude, j'ai pas l'occasion de leur parler. » Il pousse un tabouret vers vous. « Titus. C'est "
		"la bête qui a gagné, il paraît. Il avait un bandage sous le gant. On met pas un bandage à un mort. Le médecin écrit tout, "
		"là-haut. Il me dira rien, à moi. »"),
	"aurelia": (
		"« Et ça vous fait quoi ? » Elle ne lâche pas le joug. « Des gens qui posent la question, j'en ai eu trois. Ils notent, ils s'en "
		"vont. On vous connaît, en ville ? Quelqu'un vous amène ? »",
		"« On me connaît, oui. Que vous a-t-on répondu ? »", "« Pasquino m'a conduit jusqu'ici. »",
		"« Ici ? Lui ? » Elle regarde par-dessus votre épaule, et tire ses seaux derrière elle. « Il vous a dit qu'y avait rien à voir, je "
		"parie. » Elle parle plus bas. « Le Sénat, il m'a dit de m'asseoir. Y a de l'argent, y a des maçons, y a tout. Il manque un "
		"papier. Le petit de la veuve a la fièvre, lui, il sait pas qu'il manque un papier. Allez-y. Mais revenez sans lui. »"),
}


def pid(cle):
	return f"pnj:{cle}_sept_affaires"


def condition_du_guide(par_id):
	"""Les conditions de présence de Pasquino, en condition de DIALOGUE (`quete_reussie` y prend une liste)."""
	entree = next((e for e in (par_id.get(LIEU_DU_GUIDE) or {}).get("pnj") or [] if e.get("character") == PASQUINO), None)
	if not entree:
		sys.exit(f"ERREUR : {PASQUINO} absent de {LIEU_DU_GUIDE}")
	cond = {}
	for clause in entree["conditions"]:
		(cle, filtre), = clause.items()
		if cle == "quete_reussie":
			cond.setdefault(cle, []).append(copy.deepcopy(filtre))
		elif cle == "passages" and cle not in cond:
			cond[cle] = copy.deepcopy(filtre)
		else:
			sys.exit(f"ERREUR : condition de présence de Pasquino non traduite : {cle}")
	return cond


def poser(doc, textes, guide):
	doc = {k: copy.deepcopy(v) for k, v in doc.items() if k != "_rev"}
	n = doc["dialogue"]["noeuds"]
	mefie, dit_renom, dit_guide, demande = textes
	next(c for c in n["accueil"]["choix"] if c["id"] == "offre")["next"] = "mefie"
	accepter = next(c for c in n["propose"]["choix"] if c["id"] == "accepter")
	reflechir = next(c for c in n["propose"]["choix"] if c["id"] == "reflechir")
	accepter["condition"] = copy.deepcopy(RENOM)
	n["mefie"] = {"texte": mefie, "choix": [
		{"id": "connu", "label": dit_renom, "next": "propose", "condition": copy.deepcopy(RENOM)},
		{"id": "guide", "label": dit_guide, "next": "propose_guide", "condition": copy.deepcopy(guide)},
		{"id": "plus_tard", "label": "« Je reviendrai. »", "next": "accueil"}]}
	n["propose_guide"] = {"texte": demande, "choix": [dict(copy.deepcopy(accepter), condition=copy.deepcopy(guide)),
													  copy.deepcopy(reflechir)]}
	return doc


def generer(par_id):
	from utils import lint_dialogues
	absents = [pid(c) for c in TEXTES if pid(c) not in par_id]
	if absents:
		sys.exit("ERREUR : absents du dump : " + ", ".join(absents))
	guide = condition_du_guide(par_id)
	docs = [poser(par_id[pid(c)], t, guide) for c, t in TEXTES.items()]
	lint = lint_dialogues.analyser(docs)
	if lint["erreurs"] or lint["avertissements"]:
		sys.exit("ERREUR :\n  " + "\n  ".join(str(t) for t in lint["trouvailles"]))
	return docs


def main(argv):
	from models.character_stats import QUETE_REUSSITE_RELATION_DELTA
	import gen_retrait_quetes_cite as R
	p = argparse.ArgumentParser()
	p.add_argument("dump", nargs="?")
	p.add_argument("--remise-a-zero", metavar="PRÉNOM NOM")
	a = p.parse_args(argv)
	dump = a.dump or sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	if a.remise_a_zero:
		perso, relations, retirees = R.retirer(R.personnage(par_id, a.remise_a_zero), ROME, par_id, QUETE_REUSSITE_RELATION_DELTA)
		print(f"{a.remise_a_zero} : {len(retirees)} quêtes de Rome retirées, {len(relations)} cotes corrigées")
		docs += [perso, *relations]
	docs = [d for d in docs if {k: v for k, v in par_id[d["_id"]].items() if k != "_rev"} != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=1) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv[1:])
