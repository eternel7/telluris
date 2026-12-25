#!/usr/bin/env python
# dev/gen_dialogues_apres_lucifer.py
# Les dialogues de l'Enfer savent si l'on est descendu jusqu'à Lucifer (Auteur, 23/12/2026).
#
#   Repère : le nombre de passages au cœur du Cocyte (`passages`, compté à l'entrée du lieu ; Lucifer y est toujours).
#   Aucun drapeau neuf : un personnage déjà descendu est reconnu sans migration.
#   AVANT (`max: 0`)  : les questions que la descente rend caduques (« Qu'y a-t-il derrière la porte ? »).
#   APRÈS (`min: 1`)  : une réplique par PNJ de l'Enfer et de la forteresse, qui réagit à ce que l'on a vu.
#   Chacun donne son point de vue, aucun ne tranche ; le joueur reste au neutre, le tutoiement de chacun est tenu.
#
# Source UNIQUE : `adapter(doc)` est aussi appelée par les générateurs qui réécrivent ces PNJ (l'Hekla, les grands
# démons) — les rejouer n'efface donc rien. Idempotent.
#
# DELTA seul (CLAUDE.md § 11, § 18) : relit les docs `pnj:*` du dump le plus récent.
# Usage : python dev/gen_dialogues_apres_lucifer.py [jsons/telluris-dump-….json]
#   → jsons/dialogues_apres_lucifer_a_importer.json

import copy
import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RACINE not in sys.path:
	sys.path.insert(0, RACINE)

from utils import lint_dialogues  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "dialogues_apres_lucifer_a_importer.json")

COCYTE = "lieu:coeur_du_cocyte"
AVANT = {"lieu": COCYTE, "max": 0}
APRES = {"lieu": COCYTE, "min": 1}

Q_DESCENTE = "quete:la_descente_de_l_hekla"
DESCENTE_A_PROPOSER = {"quete_active": {"id": Q_DESCENTE, "attendu": False},
					   "quete_reussie": {"id": Q_DESCENTE, "attendu": False}, "apport_offert": True}
DESCENTE_NON_RENDUE = {"quete_reussie": {"id": Q_DESCENTE, "attendu": False}}

# ── Questions que la descente rend caduques : (pnj, nœud, id du choix) ──
CADUQUES = (
	("pnj:saemundr_hekla", "accueil", "enfer_chasse"),
	("pnj:saemundr_hekla", "accueil", "enfer_ruse"),
	("pnj:saemundr_hekla", "accueil", "dante_chasse"),
	("pnj:saemundr_hekla", "accueil", "dante_ruse"),
	("pnj:saemundr_d_akureyri", "sort_01", "suite"),
	("pnj:gizurr_thorvaldsson", "accueil", "copie"),
	("pnj:gizurr_thorvaldsson", "accueil", "passage"),
	("pnj:aelis_de_montfaucon_hekla", "accueil", "offre"),
	("pnj:aelis_de_montfaucon_hekla", "accueil", "rappel"),
	("pnj:ombre_de_milo", "accueil", "partir"),
	("pnj:gardien_enchaine", "accueil", "lucifer"),
	("pnj:prisonnier_cornu", "accueil", "lui"),
	("pnj:lucifugus", "accueil", "prison"),
	("pnj:lucifugus", "parler", "prison"),
)

# ── Textes et libellés repris : ce qui supposait déjà, ou ignorait, la descente ──
LIBELLES = {
	# Avant la descente, on ne le tient que des détenus du puits.
	("pnj:lucifugus", "accueil", "prison"): "« On dit votre maître enchaîné, en bas. »",
	("pnj:lucifugus", "parler", "prison"): "« On dit votre maître enchaîné, en bas. »",
}
TEXTES = {
	# « Je n'en sais rien » passe d'`accepte`, lu dans les deux états, à `propose`, lu avant la descente seulement.
	("pnj:aelis_de_montfaucon_hekla", "propose"):
		"Elle repose son compas. « À Mu, nous avions affaire à une porte qu'on avait fermée. Ici, nous allons entrer "
		"dans un lieu dont personne ne connaît les règles. Ne supposez pas que ce que vous avez appris à Mu vaut ici. "
		"On dit qu'en bas, la glace remplace le feu. Je n'en sais rien. » Un temps. « Je reste. Allez jusqu'au fond, "
		"et revenez me dire ce qu'il y a. Rapportez-moi quelque chose de là-bas, que je puisse mesurer. »",
	("pnj:aelis_de_montfaucon_hekla", "accepte"):
		"« Neuf cercles, si le poète florentin dit vrai. Il ne dit pas tout vrai. » Elle vous tend une lanterne. « Je "
		"vous attends ici. »",
}

# ── Répliques d'après : (pnj, nœuds où elle s'ouvre, id, libellé, réponse, retour, options) ──
# options : `condition` en plus · `suite` = nœud existant rouvert (réponse None) · `reprend` = nœud caduc dont on garde
# les répliques secondaires · `choix` = choix de la réponse, à la place du simple retour.
ACC, RET, DEMON = ("accueil",), ("retour",), ("accueil", "parler")
REPLIQUES = (
	# ── La forteresse ──
	("pnj:saemundr_hekla", ACC, "enfer_fond", "« J'ai vu pour qui les geôliers travaillent. »",
	 "Il se retourne, cette fois. « Et lui ? Il le leur demande ? » Vous repensez aux chaînes, et vous secouez la tête. "
	 "Sæmundr regarde de nouveau la porte de fer. « Je dormais mieux quand je croyais ne pas comprendre. »",
	 "accueil", {}),
	("pnj:saemundr_hekla", ACC, "dante_fond", "« Le poète florentin disait vrai. Pas partout. »",
	 "« Où se trompe-t-il ? » Il a déjà un carnet à la main. Vous cherchez. Plus vous tenez un cercle, plus votre "
	 "souvenir ressemble au poème. Il attend, puis range le carnet sans avoir rien écrit. « Oui », dit-il. « C'est ce "
	 "que je craignais. »", "accueil", {}),
	("pnj:saemundr_d_akureyri", ACC, "porte_fond", "« J'en remonte. »",
	 "Il regarde vos manches. Les siennes sont brûlées jusqu'au coude. « Vous, on vous a laissé remonter sans rien vous "
	 "prendre. » Il réfléchit. « Vérifiez quand même. »", "accueil", {}),
	("pnj:saemundr_d_akureyri", ("sort_01",), "suite_fond", "« J'ai vu ce qu'il y a au fond du gouffre. »",
	 "« Et ça vous a répondu ? » Vous doutez que ce soit le mot. Il hoche la tête comme si c'en était un. « Ici, "
	 "ça répond quand on l'appelle. Chaque fois que je lance la Colère, je me demande qui la laisse monter. »",
	 "accueil", {}),
	("pnj:gizurr_thorvaldsson", ACC, "passage_fond", "« Je remonte du fond. »",
	 "« Vos mains. » Il les regarde, compte les doigts, trace un trait dans une colonne qui n'en a pas beaucoup. « Voyez "
	 "l'architecte. C'est elle qui pose les questions. Moi, je compte ceux qui reviennent. »",
	 "accueil", {"condition": DESCENTE_NON_RENDUE}),
	("pnj:aelis_de_montfaucon_hekla", ACC, "offre_fond", "« Je remonte du fond. »",
	 "Elle repose son compas, lentement, et regarde vos mains. Elles sont vides. « Racontez-moi tout ce que vous "
	 "voudrez. Je ne pourrai rien en mesurer. » Ce n'est pas un reproche. « Accepteriez-vous d'y retourner ? "
	 "Rapportez-moi quelque chose de là-bas. »", "accueil",
	 {"condition": DESCENTE_A_PROPOSER,
	  "choix": ({"id": "accepter", "label": "« Je reviendrai. »", "action": {"service": "apport", "op": "accepter"}},
				{"id": "plus_tard", "label": "« Pas encore. »", "next": "fin"})}),
	("pnj:aelis_de_montfaucon_hekla", ACC, "rappel_fond", "« J'ai vu le fond. »",
	 "« Et vous n'en avez rien rapporté. » Un linge plié en quatre attend au bord de la table, à côté des instruments. "
	 "« Demandez à qui s'y trouve. Le pire qu'on puisse vous répondre, c'est non. » Elle s'arrête sur ce qu'elle vient de "
	 "dire. « Enfin. Je suppose. »", "accueil", {"condition": {"apport_en_cours": True, "apport_possible": False}}),
	("pnj:demon_captif_de_l_hekla", ACC, "vu_lucifer", "« J'ai vu Lucifer. »",
	 "« Il a demandé de mes nouvelles ? » Le sourire est trop large. Vous ne répondez pas, et il diminue. « Dites aux "
	 "autres que oui. Cela ne vous coûte rien. »", "accueil", {}),

	# ── Les Limbes ──
	("pnj:vieillard_des_limbes", ACC, "vu_lucifer", "« J'ai vu l'ange dans la glace. »",
	 "« Il attend aussi ? » Vous ne savez pas quoi répondre. Le vieillard se pousse un peu sur sa pierre, comme pour "
	 "faire de la place. « Alors nous sommes un de plus. »", "accueil", {}),
	("pnj:ombre_de_milo", ACC, "vu_lucifer", "« J'ai vu ce qu'il y a tout en bas. »",
	 "« Et tu me le racontes en premier ? » Vous dites la glace, les chaînes, les ailes. Son doigt descend le long du "
	 "parchemin, descend encore, arrive au bord et s'arrête. « Il me faudrait une feuille plus grande », dit Milo.",
	 "accueil", {}),
	("pnj:ombre_d_elise", ACC, "vu_lucifer", "« Je remonte de tout en bas. »",
	 "« Montre tes doigts. » Elle les plie un par un, l'oreille penchée. « Le froid les a pris. Ne les frotte pas, quoi "
	 "qu'on te dise. » Elle les enferme entre ses paumes grises. Elles ne chauffent rien. Elle les garde quand même.",
	 "accueil", {}),

	# ── Les gardiens des cercles : on ne remonte de là-bas qu'après les avoir vaincus, donc à leur retour ──
	("pnj:charon", RET, "vu_lucifer", "« J'ai vu Lucifer. »",
	 "« Lui, je ne l'ai jamais eu dans ma barque. » Charon regarde l'eau noire, longtemps. « Je me souviens de tous ceux "
	 "que je passe. » La rame n'a pas bougé.", "retour", {}),
	("pnj:minos", RET, "vu_lucifer", "« Et Lucifer ? Vous l'avez jugé ? »",
	 "La queue se lève, s'enroule une fois, retombe. « On me l'a donné déjà jugé. » Sa main cherche la couronne, la "
	 "redresse. « Ceux-là, je n'ai pas le droit de les relire. »", "retour", {}),
	("pnj:ciacco", RET, "vu_lucifer", "« J'ai vu Lucifer. »",
	 "Pour une fois, il ne rit pas. « Il a mangé ? » Il montre une chaise, au bout de la table, la seule qui soit propre. "
	 "« Je lui garde une place. Depuis le début. Il n'est jamais venu. »", "retour", {}),
	("pnj:plutus", RET, "vu_lucifer", "« J'ai vu celui que vous appelez. »",
	 "« Papè… » Plutus s'approche, renifle vos mains, là où le givre les a prises, et recule à quatre pattes. « Satàn », "
	 "dit-il tout bas. On dirait une question.", "retour", {}),
	("pnj:phlegyas", RET, "vu_lucifer", "« Je remonte du fond. »",
	 "« On ne remonte pas ! » Il se tourne vers la tour, attend, se retourne vers vous, furieux. « Il n'y a pas de signal "
	 "pour ceux qui remontent. Comment veux-tu que je sache quand venir ? »", "retour", {}),
	("pnj:les_furies", RET, "vu_lucifer", "« J'ai parlé à Lucifer. »",
	 "Le fouet de Tisiphone glisse d'une main dans l'autre. « Il a levé les yeux ? » demande Mégère. « Il a dit notre "
	 "nom ? » demande Alecto. Vous mettez trop longtemps à répondre. C'est Alecto qui se détourne la première.",
	 "retour", {}),
	("pnj:geryon", RET, "vu_lucifer", "« J'ai vu ce qu'il y a au fond. »",
	 "« Il vous a parlé avec franchise, n'est-ce pas ? » Le visage est plein de bonté. « C'est ce que l'on remarque "
	 "d'abord, chez lui. » Derrière, pour une fois, la queue de scorpion ne bouge plus.", "retour", {}),
	("pnj:malacoda", RET, "vu_lucifer", "« J'ai vu votre maître. »",
	 "« Quel honneur ! » Malacoda s'incline plus bas que d'habitude. Dans la poix, plus personne ne ricane. « Il ne ment "
	 "jamais, à ce qu'on dit. » Il se redresse, un peu gêné pour lui. « Nous avons tous nos faiblesses. »", "retour", {}),
	("pnj:antee", RET, "vu_lucifer", "« J'ai vu ce qu'il y a en bas. »",
	 "« Il a froid ? » Antée regarde entre ses pieds. « Mes frères disent que la glace monte. Moi, je ne sens rien. » Il "
	 "soulève un talon, à peine. Un craquement. Il le repose vite.", "retour", {}),

	# ── Les détenus ──
	("pnj:femme_du_tombeau", ACC, "vu_lucifer", "« J'ai vu le fond. Votre dieu n'y était pas. »",
	 "« Vous l'auriez reconnu ? » Elle le demande sans malice. La cendre tombe de ses cils. « Moi, je ne sais plus si je "
	 "le reconnaîtrais. »", "accueil", {}),
	("pnj:gardien_enchaine", ACC, "vu_lucifer", "« J'ai vu Lucifer dans la glace. »",
	 "« Et il vous a laissé repartir. » Il se tait longtemps. « Il n'a pas toujours été prisonnier. » Il détourne les "
	 "yeux. « Je n'en dirai pas plus. »", "accueil", {"reprend": "lucifer"}),
	("pnj:prisonnier_cornu", ACC, "vu_lucifer", "« Lucifer porte plus de chaînes que vous. »",
	 "« Et tu l'as plaint, je parie. » Il rit, puis le rire s'en va. « Leur maître. Leur prisonnier. Tu as vu les deux au "
	 "même endroit. » Il tire sur son collier. « Moi, au moins, personne ne me salue. »",
	 "accueil", {}),
	("pnj:orphee", ACC, "vu_lucifer", "« Je remonte du fond. »",
	 "« Vous avez regardé derrière vous, en remontant ? » Il attend, les mains à plat sur la lyre. « Non. Ne me le dites "
	 "pas. »", "accueil", {}),
	("pnj:paolo_et_francesca", ACC, "vu_lucifer", "« Tout en bas aussi, il y a du vent. Il vient de ses ailes. »",
	 "« Le nôtre est tiède », dit-il. « Le nôtre est à nous », dit-elle. Une page du livre se soulève ; ils posent la "
	 "main dessus en même temps.", "accueil", {}),
	("pnj:sisyphe", ACC, "vu_lucifer", "« J'ai vu Lucifer. Il ne peut plus bouger. »",
	 "« Du tout ? » Sisyphe regarde son rocher, puis ses mains blanches. « Et on ne lui a rien laissé à pousser ? » Il "
	 "secoue la tête. « Ça, c'est cruel. »", "accueil", {}),
	("pnj:ulysse", ACC, "vu_lucifer", "« J'ai vu le fond. »",
	 "La flamme se redresse d'un coup. « Par quel chemin ? » Vous ouvrez la bouche. « Non ! » Elle tremble. "
	 "« Taisez-vous. Si je le sais, je n'aurai plus de raison d'y aller. »", "accueil", {}),
	("pnj:faust", ACC, "vu_lucifer", "« J'ai parlé à Lucifer. »",
	 "Pour la première fois, il lève les yeux du parchemin. « Il a répondu à vos questions ? » Son ongle s'arrête sur "
	 "une ligne. « À toutes ? Méfiez-vous. Le mien faisait pareil. »", "accueil", {}),
	("pnj:verrine", ACC, "vu_lucifer", "« J'ai parlé à Lucifer. »",
	 "La porte se referme, puis se rouvre, d'un doigt. « À Aix, on m'a demandé son grade. J'ai dit : empereur. Ils l'ont "
	 "écrit. » L'œil rond cherche quelque chose sur votre visage. « Il l'est ? Vous l'avez vu, vous. »", "accueil", {}),

	# ── Les grands démons ──
	("pnj:asmodee", DEMON, "vu_lucifer", "« J'ai vu Lucifer. »",
	 "« Jusqu'où ? » La glace le prend aux hanches, dites-vous. Asmodée ramène sa patte de coq sous le trône, ravi. "
	 "« Personne n'a jamais vu ses pieds. Je me suis toujours posé la question. »", "parler", {}),
	("pnj:belzebuth", DEMON, "vu_lucifer", "« J'ai vu Lucifer, pris dans la glace. »",
	 "« Il se plaint ? » Vous dites que non. Les mouches se serrent un peu sur ses épaules. « C'est mauvais signe, quand "
	 "ils ne se plaignent plus. J'aurais dû descendre. » Il regarde les mouches. « Elles ne supportent pas le froid. »",
	 "parler", {}),
	("pnj:mammon", DEMON, "vu_lucifer", "« Et Lucifer, combien vaut-il ? »",
	 "Il tourne des pages, beaucoup de pages. « Un trône, des geôliers, un nom. C'est porté en entretien. » Son doigt "
	 "descend jusqu'au total. « Réglé d'avance. » Il gratte le chiffre de l'ongle. « On ne m'a pas dit par qui. »",
	 "parler", {}),
	("pnj:leviathan", DEMON, "vu_lucifer", "« Tout au fond, l'eau a gelé. »",
	 "L'œil se ferme, longtemps. Rien ne bouge dans la grotte. « Cette eau-là ne me répond plus. » Il se rouvre. « Il y a "
	 "quelque chose de pris dedans. Tout petit. Je croyais que c'était un caillou. »", "parler", {}),
	("pnj:astaroth", DEMON, "vu_lucifer", "« J'ai parlé à Lucifer. »",
	 "« Dans le noir ? » La main se resserre autour de la lampe. « Personne ne lui en a jamais descendu une. » La flamme "
	 "hésite entre deux visages. « J'y ai pensé. Et puis j'ai pensé à l'huile. »", "parler", {}),
	("pnj:abaddon", DEMON, "vu_lucifer", "« J'ai vu Lucifer. »",
	 "« Qui était de garde ? » Vous cherchez. Personne, autour du lac. La queue de scorpion manque un battement. « Un "
	 "poste sans sentinelle. » Il se retient de se tourner vers sa margelle.", "parler", {}),
	("pnj:belial", DEMON, "vu_lucifer", "« J'ai vu Lucifer. Il ne se défend pas. »",
	 "« C'est un client impossible. » Il tend la main vers le plus haut des rayons et en rapporte un étui vide. « J'ai la "
	 "peine. Je n'ai jamais pu me faire remettre le jugement. » Il range l'étui avec beaucoup de soin.", "parler", {}),
	("pnj:samael", DEMON, "vu_lucifer", "« J'ai vu Lucifer dans la glace. »",
	 "« J'entends ses ailes. » La goutte tremble au bout de l'épée. « De quoi l'accuse-t-on ? » C'est bien à vous qu'il "
	 "le demande.", "parler", {}),
	("pnj:paimon", DEMON, "vu_lucifer", "« Lucifer m'a parlé. »",
	 "« À vous. » La règle s'abaisse. « Il a posé une question, au moins ? Il en posait toujours une. » Vous allez "
	 "répondre ; il lève la main, très vite. « Ne soufflez pas. »", "parler", {}),
	("pnj:mephistopheles", DEMON, "vu_lucifer", "« J'ai parlé à Lucifer. »",
	 "Il incline sa plume dans la lumière bleue. « Et il ne vous a rien proposé. » Vous réfléchissez. Rien, en effet. "
	 "« Voilà », dit Méphistophélès. « C'est ce qui m'a toujours inquiété, chez lui. »", "parler", {}),
	("pnj:lucifugus", DEMON, "prison_vue", "« J'ai vu les chaînes de votre maître. »", None, None, {"suite": "prison"}),
)

PNJ = tuple(dict.fromkeys([t[0] for t in CADUQUES] + [t[0] for t in REPLIQUES]))


def _noeud(noeuds, pid, nid):
	if nid not in noeuds:
		sys.exit(f"ERREUR : {pid} n'a pas de nœud `{nid}`")
	return noeuds[nid]


def _inserer(liste, neuf):
	"""Avant le combat (« combattre », « defier »), sinon avant le dernier choix : le retour ou l'adieu."""
	liste = [c for c in liste if c.get("id") != neuf["id"]]
	ids = [c.get("id") for c in liste]
	rang = next((ids.index(i) for i in ("combattre", "defier") if i in ids), max(0, len(liste) - 1))
	while rang and ids[rang - 1].startswith("rc_"):   # le lot « Rome crédible » se pose APRÈS celui-ci
		rang -= 1
	return liste[:rang] + [neuf] + liste[rang:]


def adapter(doc):
	"""Pose sur `doc` (un `pnj:*`, muté) ce qui le concerne ; tout autre doc ressort intact. IDEMPOTENT. Renvoie le doc."""
	pid = doc.get("_id")
	if pid not in PNJ:
		return doc
	noeuds = (doc.get("dialogue") or {}).get("noeuds") or {}
	for p, nid, cid in CADUQUES:
		if p != pid:
			continue
		choix = next((c for c in _noeud(noeuds, pid, nid).get("choix") or [] if c.get("id") == cid), None)
		if choix is None:
			sys.exit(f"ERREUR : {pid} [{nid}] n'a pas de choix `{cid}`")
		choix["condition"] = dict(choix.get("condition") or {}, passages=dict(AVANT))
		choix["label"] = LIBELLES.get((p, nid, cid), choix["label"])
	for (p, nid), texte in TEXTES.items():
		if p == pid:
			_noeud(noeuds, pid, nid)["texte"] = texte
	for p, parents, cid, label, reponse, retour, options in REPLIQUES:
		if p != pid:
			continue
		condition = dict(copy.deepcopy(options.get("condition") or {}), passages=dict(APRES))
		suite = options.get("suite") or cid
		for nid in parents:
			n = _noeud(noeuds, pid, nid)
			n["choix"] = _inserer(n.get("choix") or [], {"id": cid, "label": label, "next": suite,
														 "condition": copy.deepcopy(condition)})
		if reponse is None:
			_noeud(noeuds, pid, suite)
			continue
		suites = [copy.deepcopy(c) for c in options.get("choix") or ()]
		if options.get("reprend"):
			suites = [copy.deepcopy(c) for c in _noeud(noeuds, pid, options["reprend"])["choix"] if c["id"] != "ok"]
		if not options.get("choix"):
			suites.append({"id": "ok", "label": "Revenir.", "next": retour})
		noeuds[cid] = {"texte": reponse, "choix": suites}
	return doc


def generer(par_id):
	"""Docs `pnj:*` du dump que l'adaptation change (copies, sans `_rev`), dans l'ordre de `PNJ`."""
	manquants = [p for p in PNJ + (COCYTE,) if p not in par_id]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	sortie = []
	for pid in PNJ:
		base = {k: v for k, v in par_id[pid].items() if k != "_rev"}
		doc = adapter(copy.deepcopy(base))
		if doc != base:
			sortie.append(doc)
	return sortie


def main(argv):
	chemin = argv[1] if len(argv) > 1 else sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(chemin, encoding="utf-8") as f:
		docs = generer({d["_id"]: d for d in json.load(f)["docs"]})
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	rapport = lint_dialogues.analyser(docs)
	if rapport["erreurs"]:
		sys.exit("ERREUR (linter) :\n  " + "\n  ".join(
			str(t) for t in rapport["trouvailles"] if t.get("niveau") == "erreur"))
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs, {rapport['avertissements']} avertissement(s) → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
