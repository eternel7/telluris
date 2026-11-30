# Le siège d'Uanna (Mu, rang A) — delta seul (demande du 29/11/2026).
#
# Le siège restait fermé par `quete_reussie quete:le_siege_d_uanna`, quête qui n'existait pas
# (`gen_mu_temples_marche.Q_UANNA`). Elle est ici, simple affaire de parole :
#   Tūwhare Ihimaera (Conseil et Templiers) confie une pierre de séance, une fois le scellement de la
#   porte compris (`enigme:scellement_de_la_porte`, commun aux voies de la parole et du combat) →
#   transport vers `lieu:siege_d_uanna_de_mu`, ouvert pendant ET après (`ou` de la barrière) →
#   Atareta Pōtiki, la lectrice du siège, reçoit la pierre (destinataire `livre`) : quête réussie.
# Après : la lectrice parle des seuils, des cercles des murs, du mot « demeure » (deux lectures, jamais
# tranchées), et refuse le relevé comme le Sage refuse de recevoir. Aucun combat, aucune énigme.
#
# Tūwhare et le siège sont RELUS du dump (ce qui a été retouché en base survit) ; rejouable, idempotent.
# ⚠️ `gen_mu_temples_marche.py` réécrit le siège DE ZÉRO : le rejouer après cet import l'effacerait.
#
#   python dev/gen_siege_d_uanna.py [dump]  →  jsons/siege_d_uanna_a_importer.json

import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_quetes_de_mu")
V = G.V
choix, noeud, ajouter_choix, sans_rev = V.choix, V.noeud, V.ajouter_choix, V.sans_rev

SORTIE = os.path.join(RACINE, "jsons", "siege_d_uanna_a_importer.json")

Q = "quete:le_siege_d_uanna"
TUWHARE = "pnj:tuwhare_ihimaera"
CONSEIL = "lieu:conseil_et_templiers_de_mu"
UANNA = "lieu:siege_d_uanna_de_mu"
LECTRICE = "pnj:atareta_potiki_siege_d_uanna"
PORTRAIT_LECTRICE = "lectrice_naine_f_siege_d_uanna01.webp"
PIERRE = "item:pierre_de_seance_du_conseil_de_mu"
E_SCELLEMENT = G.E_SCELLEMENT
DUREE = 30 * 24 * 3600  # un transport écrit sans `duree` expire en une heure réelle
RELUS = (TUWHARE, UANNA)

SCELLEMENT_COMPRIS = {"enigme_resolue": {"id": E_SCELLEMENT}}


def offre():
	return {"id": Q, "titre": "Le siège d'Uanna",
			"description": "Tūwhare Ihimaera, maître de séance du Conseil de Mu, vous a confié une pierre de "
						   "séance scellée d'un fil d'or. Portez-la au siège d'Uanna, au fond de la cité, et "
						   "remettez-la à la lectrice, Atareta Pōtiki. On porte une pierre de séance, on ne la lit pas.",
			"destination": UANNA,
			"cargaison": [{"item": PIERRE, "quantite": 1, "poids": 1}],
			"duree": DUREE, "proba": 1, "unique": True,
			"recompenses": {"xp": 150, "cuivre": 0}}


def pierre():
	return G.item_quete(PIERRE, "Pierre de séance du Conseil",
						"Un galet gris, rond et plat comme une paume, ceint d'un fil d'or noué. Le Conseil de Mu "
						"y grave ce qu'il veut faire entendre à un siège ; celui qui la porte n'a pas à savoir quoi.",
						icon="🪨", poids=1, categorie="composant")


# ── Tūwhare Ihimaera, le donneur ──

def tuwhare(doc):
	ajouter_choix(doc, "accueil", [
		# AVANT, scellement pas encore compris : un siège fermé, rien de plus.
		choix("uanna_ferme", "« Le siège d'Uanna, au fond, ne s'ouvre jamais ? »", "uanna_ferme",
			  condition={**G.avant(Q), "enigme_resolue": {"id": E_SCELLEMENT, "attendu": False}}),
		# AVANT, scellement compris : l'offre.
		choix("uanna_offre", "« Le siège d'Uanna… on dit qu'il ne reçoit personne. »", "uanna_offre",
			  condition={**G.avant(Q), **SCELLEMENT_COMPRIS, "transport_offert": True}),
		# L'offre n'a pas pu être posée à l'entrée (un autre transport en cours, par exemple).
		choix("uanna_plus_tard", "« Et le siège d'Uanna ? »", "uanna_plus_tard",
			  condition={**G.avant(Q), **SCELLEMENT_COMPRIS, "transport_offert": False}),
		choix("uanna_pendant", "« La pierre de séance… »", "uanna_pendant", condition=G.pendant(Q)),
		choix("uanna_apres", "« La lectrice d'Uanna a reçu la pierre. »", "uanna_apres", condition=G.apres(Q)),
	])
	n = doc["dialogue"]["noeuds"]
	n["uanna_ferme"] = noeud(
		"« Pas pour les visiteurs. Pour le Conseil, quelquefois. » Il regarde vers le fond de la cité, là où "
		"l'édifice se tient en retrait des autres. « Uanna tient les seuils. Les seuils n'aiment pas qu'on "
		"vienne les voir sans raison. »",
		choix("accueil", "Revenir.", "accueil"))
	n["uanna_offre"] = noeud(
		"« Il ne reçoit personne. Il reçoit une parole du Conseil, quand le Conseil en a une. » Tūwhare se tait "
		"un moment. « Vous êtes descendu jusqu'au sceau. Peu d'entre nous l'ont vu de si près. Ce que vous y "
		"avez compris, je ne vous le demande pas. Mais le siège d'Uanna veut toujours savoir qui s'est approché "
		"d'une porte. » Il sort de sa manche une pierre grise, ceinte d'un fil d'or. « Une pierre de séance. On "
		"la porte, on ne la lit pas. »",
		choix("accepter", "Prendre la pierre de séance.", action={"service": "transport", "op": "accepter"}),
		choix("accueil", "« Pas encore. »", "accueil"))
	n["uanna_accepte"] = noeud(
		"Il pose la pierre dans votre main, plus lourde qu'elle n'en a l'air. « Le siège est au fond, derrière "
		"tous les autres. La lectrice s'appelle Atareta Pōtiki. Ne frappez pas : la porte s'ouvrira pour la "
		"pierre. Pour vous, je n'en sais rien. »",
		choix("fin", "(Prendre congé.)", "fin"))
	n["uanna_trop_charge"] = noeud(
		"Il retient la pierre. « Vos mains sont pleines. Une pierre de séance ne se porte pas au fond d'un sac "
		"qui déborde. Revenez quand vous aurez de la place. »",
		choix("accueil", "Revenir.", "accueil"))
	n["uanna_plus_tard"] = noeud(
		"« Pas aujourd'hui. » Il ne dit pas pourquoi. « Repassez me voir. Le siège d'Uanna n'est pas pressé. Il "
		"ne l'a jamais été. »",
		choix("accueil", "Revenir.", "accueil"))
	n["uanna_pendant"] = noeud(
		"« Portez-la à la lectrice, et à elle seule. Le Sage, personne ne le voit. » Il ajoute, plus bas : « Et "
		"ne la faites pas tourner dans vos doigts en marchant. Les Templiers le remarquent. »",
		choix("accueil", "Revenir.", "accueil"))
	n["uanna_apres"] = noeud(
		"« Je sais. Elle l'a fait savoir au Conseil. » Il hoche la tête, une fois. « Le Sage n'a rien répondu. "
		"Ici, c'est déjà une réponse. Certains au Conseil y lisent une approbation. D'autres, qu'il attend de "
		"voir ce que vous ferez de ce que vous avez vu. »",
		choix("accueil", "Revenir.", "accueil"))
	doc["services"] = dict(doc.get("services") or {})
	doc["services"]["transport"] = {"offre": offre(),
									"noeuds": {"accepte": "uanna_accepte", "trop_charge": "uanna_trop_charge"}}
	return doc


# ── Atareta Pōtiki, la lectrice du siège ──

def lectrice():
	n = {
		"accueil": noeud(
			"Une naine aux cheveux blancs nattés très serré, assise derrière une table basse, une lampe à sa "
			"droite et un registre fermé d'un fermoir de corail à sa gauche. Elle ne se lève pas. « Le siège "
			"d'Uanna. Je suis la lectrice. Je lis pour le Sage ce qu'il n'a plus le temps de lire. »",
			choix("remettre", "Lui tendre la pierre de séance.",
				  condition={**G.pendant(Q), "transport_a_livrer": True},
				  action={"service": "transport", "op": "livrer"}),
			choix("attendre", "« Qui vous a dit que je venais ? »", "attendre", condition=G.pendant(Q)),
			choix("seuils", "« Qu'est-ce que ce siège garde ? »", "seuils", condition=G.apres(Q)),
			choix("murs", "« Ces cercles, sur les murs ? »", "murs", condition=G.apres(Q)),
			choix("demeure", "« Sur le relevé, certains seuils sont marqués : demeure. »", "demeure",
				  condition=G.apres(Q)),
			choix("sage", "« Le Sage me recevra-t-il ? »", "sage", condition=G.apres(Q)),
			choix("fin", "(La laisser lire.)", "fin")),
		"attendre": noeud(
			"« Personne. La porte s'est ouverte, alors quelqu'un portait une pierre du Conseil. » Elle tend la "
			"main, paume ouverte, sans impatience.",
			choix("accueil", "Revenir.", "accueil")),
		"pierre_remise": noeud(
			"Atareta brise le fil d'or du pouce, sans regarder la pierre. Elle se lève, ouvre la seconde porte "
			"juste assez pour passer, et la referme derrière elle. Il ne reste que vous et les cercles gravés. Le "
			"temps d'en compter une vingtaine, elle revient, les mains vides.",
			choix("suite", "« Alors ? »", "pierre_lue")),
		"pierre_lue": noeud(
			"« Le Sage l'a reçue. Il ne vous recevra pas. » Elle se rassied. « Il permet que vous reveniez dans "
			"cette salle quand vous voudrez, et que je réponde à ce que vous demanderez. Pas à tout. Il a dit : "
			"pas à tout. »",
			choix("accueil", "« Alors je demande. »", "accueil"),
			choix("fin", "(Repartir.)", "fin")),
		"sans_pierre": noeud(
			"Elle regarde vos mains, puis votre visage. « La porte s'est ouverte pour une pierre. Je ne la vois "
			"pas. Retrouvez-la, ou retournez voir le maître de séance. »",
			choix("accueil", "Revenir.", "accueil")),
		"seuils": noeud(
			"« Les seuils que personne n'a bâtis. Ceux qui étaient là avant les frères, ou qui sont venus sans "
			"eux. Uanna les relève depuis que Mu relève quelque chose. » Elle pose la main sur le registre "
			"fermé, sans l'ouvrir. « Le relevé ne sort pas d'ici. Ce que vous en savez peut-être, vous le tenez "
			"d'ailleurs, et je ne demanderai pas de qui. »",
			choix("accueil", "Revenir.", "accueil")),
		"murs": noeud(
			"« Chacun est un seuil. Barré : fermé, ou mort, on ne sait pas toujours lequel. Laissé ouvert : on "
			"ne sait pas. » Elle suit un cercle du regard sans le désigner. « Il y a plus de cercles ouverts "
			"qu'on ne voudrait. » Elle ne dit pas combien.",
			choix("accueil", "Revenir.", "accueil")),
		"demeure": noeud(
			"« Demeure. » Elle répète le mot comme on goûte une eau. « Les anciens lecteurs y lisaient : quelqu'un "
			"y demeure. Moi, j'y lis : le seuil demeure. Il tient, personne ne l'a fermé. Le Sage ne m'a jamais "
			"dit lequel de nous a raison. » Un temps. « Sous la cité, la porte demeure. Qu'il y ait quelqu'un "
			"derrière, vous en savez peut-être plus que moi. Pour les autres, il faudrait aller voir. »",
			choix("autres", "« Les autres ? »", "autres"),
			choix("accueil", "Revenir.", "accueil")),
		"autres": noeud(
			"« Je ne les lirai pas. » Elle le dit sans dureté. « Ce que le relevé tait, c'est le Sage qui l'a "
			"voulu. Ce que d'autres en ont recopié, ce n'est plus mon affaire. Un volcan, un arbre, une ville "
			"sainte… On en parle en bas, au marché, comme on parle de la pluie. Les marchands ne lisent pas. »",
			choix("accueil", "Revenir.", "accueil")),
		"sage": noeud(
			"« Non. Personne, depuis que je lis ici. Il écoute par la porte. Il entend tout. Il répond rarement. » "
			"Elle effleure le fermoir de corail. « Les Sages ne sortent pas de Mu. Ce n'est pas une règle. C'est "
			"qu'ils ont oublié comment on fait. »",
			choix("accueil", "Revenir.", "accueil")),
	}
	return V.pnj_doc(LECTRICE, "Atareta Pōtiki", "nain",
					 "Lectrice du siège d'Uanna : elle lit pour le Sage des seuils naturels, et garde sa porte.",
					 PORTRAIT_LECTRICE, n, vocation="lettre",
					 services={"transport": {"noeuds": {"livre": "pierre_remise", "incomplet": "sans_pierre"}}})


# ── Le siège ──

def siege(doc):
	doc["texte"] = ("Une antichambre haute et nue, au plus profond de Mu. Les murs sont couverts de cercles gravés "
					"qui se recoupent, les uns barrés d'un trait, les autres laissés ouverts ; une lumière blanche, "
					"irisée comme l'intérieur d'un coquillage, tombe d'une fente du plafond. Au fond, une seconde "
					"porte de pierre, close. Une table basse, une lampe, un registre au fermoir de corail.")
	acces = dict(doc.get("acces") or {})
	acces["conditions"] = [G.ouvert_pour(G.transport_actif(UANNA), Q)]
	doc["acces"] = acces
	entree = V.entree_pnj(LECTRICE, "Atareta Pōtiki", PORTRAIT_LECTRICE,
						  "Une naine aux cheveux blancs nattés, derrière une table basse, devant la seconde porte.",
						  [])
	doc["pnj"] = [e for e in doc.get("pnj") or [] if e.get("character") != LECTRICE] + [entree]
	return doc


def generer(par_id):
	manquants = [i for i in RELUS + (E_SCELLEMENT,) if i not in par_id]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	return [tuwhare(sans_rev(par_id[TUWHARE])), siege(sans_rev(par_id[UANNA])), lectrice(), pierre()]


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	collisions = [d["_id"] for d in docs if d["_id"] in par_id and d["_id"] not in RELUS]
	if collisions:
		print("⚠️ ids déjà présents au dump (écrasés par l'import) :", ", ".join(collisions))
	fautes = V.controler(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", ", ".join(d["_id"] for d in docs if d["_id"] not in par_id) or "aucun")
	print("Retouchés :", ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
