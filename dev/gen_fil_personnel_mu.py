# Le fil personnel à Mu (roadmap § 12 bis ; Auteur, 24/12/2026) — delta seul.
#
# Échidna demandait déjà « Et vous, qui vous envoie ? » sans que le joueur puisse répondre. Il le peut,
# selon la raison de départ choisie à l'intro (`intro_raison`). Elle en tire SA théorie : les dieux font un
# héros en lui ôtant sa maison (la folie d'Héraclès). Croyance avouée, jamais un fait — elle devine, là où
# Minos SAIT ; le mot « jeter » reste à Lucifer.
#   - pnj:echidna     réponses par raison, règle, trois répliques ; phrase avant le combat ; fissure après
#                     Cerbère (« la maison était vide ») ; retour après la descente de l'Hekla
#   - Aélis (antre)   voie du combat : seconde gravure, puis la contradiction
#   - Aélis (fare)    voie de la parole : la contradiction
#
# Les trois PNJ sont RELUS du dump, seuls ces nœuds et choix y sont posés : rejouable, idempotent.
# ⚠️ `gen_quetes_de_mu.py` et `gen_partir_pour_mu.py` réécrivent ces PNJ : rejouer celui-ci APRÈS eux.
#
#   python dev/gen_fil_personnel_mu.py [dump]  →  jsons/fil_personnel_mu_a_importer.json

import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

from utils import lint_dialogues  # noqa: E402


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_quetes_de_mu")
choix, noeud, ajouter_choix, apres = G.choix, G.noeud, G.ajouter_choix, G.apres
SORTIE = os.path.join(RACINE, "jsons", "fil_personnel_mu_a_importer.json")
Q_HEKLA = "quete:la_descente_de_l_hekla"

# raison de l'intro (None = aucune) → (réponse du joueur, réplique d'Échidna)
REPONSES = {
	"pillage": ("« Personne. On a brûlé mon village. »",
		"Ses anneaux cessent de glisser. « Combien de maisons ont brûlé, cette nuit-là ? » Elle vous regarde "
		"des bottes au front. « Et combien sont descendues jusqu'à moi ? »"),
	"famine": ("« Personne. La terre ne nourrissait plus les miens. »",
		"« La faim couche les gens. » Elle vous regarde, debout sur la pierre mouillée. « Vous, elle vous a "
		"fait lever, et prendre une route. »"),
	"exil": ("« Personne. Les miens ne voulaient plus de moi. »",
		"« Un seul nom, parmi tous les vôtres. » Une griffe raie la pierre, une fois. « Et c'est ce nom-là "
		"qui arrive ici. »"),
	"secret": ("(Ne pas répondre.)",
		"Elle attend. Une goutte tombe de la voûte, puis une autre. « Lui non plus ne le disait pas. Je l'ai "
		"su par d'autres. »"),
	None: ("« Personne. »", "« C'est ce qu'ils répondent tous. »"),
}


def contredit(retour):
	"""La théorie contraire, commune aux deux Aélis : Échidna n'a vu que ceux qui sont arrivés."""
	return noeud(
		"« Des villages brûlent chaque été. Des gens partent, chaque hiver. » Aélis taille son crayon, et les "
		"copeaux tombent sur sa manche. « Elle a vu arriver ceux qui sont arrivés. Les autres ne sont pas "
		"descendus lui dire qu'elle se trompait. » Elle souffle sur la mine. « Je n'ai pas de meilleure "
		"réponse. Seulement celle-là. »",
		choix("ok", "Revenir.", retour))


def echidna(doc):
	doc = G.sans_rev(doc)
	n = doc["dialogue"]["noeuds"]
	ajouter_choix(doc, "qui", [
		choix(f"envoie_{r or 'aucune'}", label, f"envoie_{r or 'aucune'}", condition={"intro_raison": r})
		for r, (label, _) in REPONSES.items()])
	for r, (_, texte) in REPONSES.items():
		n[f"envoie_{r or 'aucune'}"] = noeud(texte, choix("suite", "(Attendre la suite.)", "regle"))
	n["regle"] = noeud(
		"« Celui qui a tué mes enfants en avait, lui aussi. Une déesse lui a troublé la raison, et il les a "
		"tués de ses mains. Ensuite, on lui a dit où marcher pour s'en laver. » Elle pose une griffe sur un "
		"crâne de lion, sans appuyer. « On croit que les dieux choisissent un héros. Ils prennent quelqu'un, "
		"ils lui ôtent sa maison, et ils regardent s'il marche. »",
		choix("doute", "« Vous le savez, ou vous le croyez ? »", "regle_doute"),
		choix("obeir", "« Je n'obéis à personne. »", "regle_obeir"),
		choix("comptes", "« Qu'ils rendent des comptes. »", "regle_comptes"),
		choix("ok", "Revenir.", "accueil"))
	n["regle_doute"] = noeud(
		"« Je le crois. » L'eau se referme sur ses anneaux. « J'ai eu longtemps pour le croire. Une mère aime "
		"mieux que quelqu'un l'ait voulu. »",
		choix("ok", "Revenir.", "accueil"))
	n["regle_obeir"] = noeud(
		"« Lui obéissait à un roi. Il n'a jamais vu qui parlait derrière. » Elle penche la tête. « Et vous, "
		"qui vous a montré le chemin jusqu'ici ? »",
		choix("ok", "Revenir.", "accueil"))
	n["regle_comptes"] = noeud(
		"« J'ai crié vers eux tout le temps que cette porte est restée close. » Elle écoute, comme si la "
		"réponse pouvait encore venir. « Si vous trouvez à qui parler, dites-lui mon nom. »",
		choix("ok", "Revenir.", "accueil"))
	n["combat_ouvert"]["texte"] = (
		"« Vous faites leur ouvrage. Comme lui. Lui aussi, on lui avait pris sa maison avant de l'armer. »")

	ajouter_choix(doc, "accueil", [
		choix("fissure", "« Et moi, qui m'envoie ? »", "fissure", condition=apres(G.Q_PAROLE)),
		choix("hekla", "« Je reviens de l'Hekla. »", "hekla",
			  condition={"quete_reussie": [{"id": G.Q_PAROLE}, {"id": Q_HEKLA}]})])
	n["fissure"] = noeud(
		"« Avant qu'il revienne, j'aurais dit : les dieux. » Une des trois têtes soupire dans son sommeil. "
		"« La maison était vide, et il la gardait encore. Plus personne ne lui en donnait l'ordre. » Elle se "
		"tait. « Ils ont voulu votre départ. Ou ils l'ont voulu, puis ils s'en sont allés. Ou personne ne l'a "
		"voulu. Je ne sais pas laquelle des trois je préfère. »",
		choix("ok", "Revenir.", "accueil"))
	n["hekla"] = noeud(
		"« Vide ? » Elle l'a dit avant que vous ayez quitté la dernière marche. Contre ses anneaux, une "
		"oreille se dresse, puis deux.",
		choix("enchaine", "« Non. Quelqu'un y est enchaîné. »", "hekla_enchaine"))
	n["hekla_enchaine"] = noeud(
		"« Enchaîné. » Sa griffe passe lentement dans la fourrure d'un des trois cous, là où le poil n'a "
		"jamais repoussé. « Et qui tient la chaîne ? »",
		choix("avant", "« Il dit : ceux qui étaient avant. »", "hekla_avant"),
		choix("question", "« Il m'a posé votre question. »", "hekla_question"))
	n["hekla_avant"] = noeud(
		"« Avant. » Elle retourne le mot, comme une pierre dont on cherche le dessous. « Alors il ment. Ou "
		"bien j'accuse les fils à la place des pères. » Le chien repose ses têtes, l'une après l'autre. « Il "
		"reste deux lignes sur votre copie. Saint-Pierre. L'arbre du nord. »",
		choix("ok", "Revenir.", "accueil"))
	n["hekla_question"] = noeud(
		"« Qui vous envoie ? » Un souffle, qui pourrait être un rire. « Il ne le sait donc pas non plus. On ne "
		"demande pas ce qu'on sait. » Elle regarde l'eau noire. « Il reste deux lignes sur votre copie. "
		"Saint-Pierre. L'arbre du nord. »",
		choix("ok", "Revenir.", "accueil"))
	return doc


def aelis_antre(doc):
	doc = G.sans_rev(doc)
	n = doc["dialogue"]["noeuds"]
	ajouter_choix(doc, "reliques", [choix("gravure", "« Et l'autre gravure, plus bas ? »", "gravure")])
	n["gravure"] = noeud(
		"Aélis approche la lampe. « Le même homme. Sans la massue. » Il est assis, les mains ouvertes, et trois "
		"petites silhouettes sont couchées devant lui. Elle passe le pouce sur le trait, presque effacé. "
		"« Celle-ci est plus ancienne que l'autre. Elle savait ce qu'on lui avait pris, à lui. »",
		choix("contredit", "« Elle croit qu'on prend leur maison aux héros. »", "contredit"),
		choix("ok", "Revenir.", "accueil"))
	n["contredit"] = contredit("accueil")
	return doc


def aelis_fare(doc):
	doc = G.sans_rev(doc)
	# À l'accueil, jamais dans « dieux » : `gen_quetes_de_mu.aelis_mu` réécrit ce nœud et orphelinerait la réplique.
	ajouter_choix(doc, "accueil", [choix("contredit", "« Échidna croit que les dieux prennent leur maison aux héros. »",
										 "contredit", condition=apres(G.Q_PAROLE))])
	doc["dialogue"]["noeuds"]["contredit"] = contredit("accueil")
	return doc


RETOUCHES = {G.ECHIDNA: echidna, G.AELIS_ANTRE: aelis_antre, G.AELIS_MU: aelis_fare}


def generer(par_id):
	absents = [i for i in RETOUCHES if i not in par_id]
	if absents:
		sys.exit("ERREUR : absents du dump : " + ", ".join(absents))
	return [f(par_id[i]) for i, f in RETOUCHES.items()]


def main(argv):
	with open(G.V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = [f"{d['_id']} : {t}" for d in docs for t in lint_dialogues.analyser_doc(d)]
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if G.sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)} :", ", ".join(d["_id"] for d in docs))


if __name__ == "__main__":
	main(sys.argv)
