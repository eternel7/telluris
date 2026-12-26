#!/usr/bin/env python
# dev/gen_nidaros.py
# Artisans de légende, lot 2 — NIDAROS et LE COMPTOIR D'IVALDI (Norvège, décidé par l'Auteur le 22/12/2026) :
# docs/lore/cites/20261222_histoire_de_nidaros.md, docs/lore/systemes/20261222_artisans_de_legende.md § 4.
#
#   - la cité (grille : dev/grille_nidaros.py), sa Guilde, sa halle royale, celle du jarl, la cale, neuf commerces ;
#   - la porte de bois du sanctuaire-portail, les trois routes vers la Scandinavie méridionale ;
#   - la cascade gelée et le Comptoir d'Ivaldi derrière (bloc `artisan_legende`) ;
#   - l'épreuve « Rejuger le pari » : un bras d'Hrímþurs, un osselet, deux verdicts qui s'excluent et ouvrent tous
#     deux le comptoir ; le perdant perd 45 points de relation ;
#   - trois rumeurs, un livre, 🔎 ; la forge des deux frères gagne les bijoux (textes dans gen_artisans_legende).
#
# Images : dev/gen_images_nidaros.py. Un lieu déjà en base est gardé tel quel (stocks, retouches de l'éditeur).
#
#   python dev/gen_nidaros.py [dump.json]   → jsons/nidaros_a_importer.json (delta seul)

import copy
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


L = _charger("gen_artisans_legende")
import gen_guildes_cites  # noqa: E402
import grille_nidaros  # noqa: E402
from gen_magasins import slug_lieu  # noqa: E402
from utils import artisans_legende  # noqa: E402

V, G = L.V, L.G
choix, noeud, sans_rev = V.choix, V.noeud, V.sans_rev
apres = G.apres

SORTIE = os.path.join(RACINE, "jsons", "nidaros_a_importer.json")

# ── Déjà en base ──
PAYS = "lieu:scandinavie_meridionale"
SANCTUAIRE = G.NIDAROS
BRAS = "item:hrimthurs_bras"
MODELE_RECEPTION = "pnj:thorunn_hyrna"
EXCLUSIONS_DE = "lieu:reykjavik"          # mêmes latitudes, même faune écartée
RESERVE = ["item:cuir", "item:argent", "item:metaux_precieux"]
REQUIS = [PAYS, SANCTUAIRE, BRAS, MODELE_RECEPTION, EXCLUSIONS_DE, L.FORGE] + RESERVE + [m["item"] for m in L.MATIERES_LIVRE]

# ── Neufs ──
CITE = G.CITE_NIDAROS
CASCADE, COMPTOIR = "lieu:la_cascade_prise", "lieu:le_comptoir_d_ivaldi"
HALLE_ROI, HLADIR, CALE = "lieu:la_halle_du_roi_nidaros", "lieu:la_halle_de_hladir", "lieu:la_cale_du_long_serpent"
AINE, PUINE, CADET = "pnj:ivaldi_l_aine", "pnj:ivaldi_le_puine", "pnj:ivaldi_le_cadet"
ERIC, SIGURDR, THORBERGR = "pnj:eric_a_la_hache", "pnj:sigurdr_jarl_de_hladir", "pnj:thorbergr_skafhogg"
RAGNFRIDR, HALLA, GROA = "pnj:ragnfridr_la_trappeuse", "pnj:halla_du_fil_d_or", "pnj:groa_la_voiliere"
BERGLJOT, HALLFREDR = "pnj:bergljot_des_partants", "pnj:hallfredr_des_partants"
OSSELET = "item:osselet_d_ivaldi"
LIVRE = "ouvrage_les_six_merveilles"
Q_LANCE = "quete:refaire_la_lance"
Q_IVALDI, Q_FRERES = L.Q_POUR_IVALDI, L.Q_POUR_LES_FRERES
VERDICT = "verdict:pari_des_nains"         # un seul versement, quel que soit le verdict
PERTE = -45

IMG = {CITE: "nidaros_city01.webp", CASCADE: "cascade_gelee_de_norvege01.webp", COMPTOIR: "le_comptoir_d_ivaldi01.webp",
	   HALLE_ROI: "halle_du_roi_nidaros01.webp", HLADIR: "halle_de_hladir_nidaros01.webp",
	   CALE: "cale_du_long_serpent_nidaros01.webp"}
PORTRAITS = {
	AINE: "ivaldi_aine_nain_m_comptoir01.webp", PUINE: "ivaldi_puine_nain_m_comptoir01.webp",
	CADET: "ivaldi_cadet_nain_m_comptoir01.webp", ERIC: "roi_humain_m_nidaros01.webp", SIGURDR: "jarl_elfe_m_hladir01.webp",
	THORBERGR: "charpentier_ogre_m_nidaros01.webp", RAGNFRIDR: "trappeuse_hobbit_f_nidaros01.webp",
	HALLA: "orfevre_feline_f_nidaros02.webp", GROA: "voiliere_humaine_f_nidaros01.webp",
	BERGLJOT: "guilde_nain_f_nidaros01.webp", HALLFREDR: "guilde_hobbit_m_nidaros01.webp",
}

# Cases relevées sur les cartes (contrôlées par `controler_cases`).
ROUTES = {                                  # (case du pays, case de la cité, libellé, bouton de sortie)
	"ouest": ((35, 6), (1, 21), "Nidaros — par l'ouest", "Prendre la route de l'ouest"),
	"sud": ((36, 7), (8, 45), "Nidaros — par le sud", "Prendre la route du sud"),
	"est": ((37, 6), (84, 23), "Nidaros — par l'est", "Prendre la route de l'est"),
}
POS_CASCADE = (30, 14)                      # au pied des sommets enneigés, au sud de la cité
PORTES = {SANCTUAIRE: (43, 26), HALLE_ROI: (56, 22), HLADIR: (74, 25), CALE: (51, 12), "guilde": (44, 20)}
# (catégorie, enseigne, image, case, tenancier, portrait) ; l'auberge n'a pas de tenancier.
COMMERCES = [
	("auberge", "La Dernière Soupe de Skipakrók", "auberge_europe_nidaros01.webp", (39, 23), None, None),
	("armurerie", "L'Enclume du Kaupang", "armurerie_europe_nidaros01.webp", (50, 22), "Hárekr", "marchand_nain_m_armurerie01.webp"),
	("bijouterie", "Le Fil d'Or du Kaupang", "bijouterie_europe_nidaros02.webp", (35, 22), "Sigrún",
	 "marchand_elfe_f_bijouterie03.webp"),
	("tissage", "Les Voiles de Skipakrók", "tissage_europe_nidaros01.webp", (41, 16), "Ástríðr", "marchand_nain_f_tissage01.webp"),
	("corderie", "Le Câble de Skipakrók", "corderie_europe_nidaros01.webp", (30, 11), "Hrói", "marchand_humain_m_corderie03.webp"),
	("scriptorium", "Les Runes de la Nef", "scriptorium_europe_nidaros01.webp", (47, 26), "Oddr",
	 "marchand_humain_m_scriptorium04.webp"),
	("etable", "Les Chevaux de la Nið", "etable_europe_nidaros01.webp", (21, 22), "Ingigerðr", "marchand_nain_f_etable05.webp"),
	("negociant", "Le Comptoir du Kaupang", "negociant_europe_nidaros01.webp", (46, 13), "Skjálgr",
	 "marchand_ogre_m_negociant01.webp"),
	("fumoir", "Le Saumon de la Nið", "fumoir_europe_nidaros01.webp", (36, 12), "Ragna", "marchand_humain_f_fumoir02.webp"),
	("atelier_d_artisan", "La Proue d'Eyrar", "atelier_d_artisan_europe_nidaros01.webp", (59, 10), "Kolbeinn",
	 "marchand_hobbit_m_atelier_d_artisan02.webp"),
]
AUBERGE, TISSAGE, BIJOUTERIE = "auberge", "tissage", "bijouterie"


# ---------------------------------------------------------------------------------------------
# Le Comptoir d'Ivaldi : trois fils, une table, deux pointes
# ---------------------------------------------------------------------------------------------

def ok(vers="accueil"):
	return choix("retour", "Revenir.", vers)


def pas_encore_juge():
	return [apres(Q_LANCE)["quete_reussie"], {"id": Q_IVALDI, "attendu": False}, {"id": Q_FRERES, "attendu": False}]


def offre(q, titre, description, item, xp):
	return {"id": q, "titre": titre, "description": description, "item": item, "quantite": 1, "unique": True,
			"recompenses": {"xp": xp, "cuivre": 0}}


def aine():
	juger = {"quete_reussie": pas_encore_juge()}
	n = {
		"accueil": noeud(
			"La cascade est prise d'un bloc, et le jour passe au travers, bleu. Un vieux nain à la barbe en tresses se tient "
			"derrière une table nue, les mains dans le dos. Trois sièges ; il ne vous en propose aucun. « Nous n'attendions "
			"personne. Vous voyez, tout est rangé. »",
			choix("demande", "« On dit que vous reprenez ce que personne ne sait refaire. »", "demande",
				  condition={"apport_offert": True}),
			choix("rappel", "« Le bras… »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("remettre", "Poser le bras d'Hrímþurs sur la table.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("osselet", "« Je suis là pour juger. »", condition={**juger, "don_recu": False},
				  action={"service": "don"}),
			choix("pointes", "Regarder les deux pointes.", "pointes", condition=dict(juger)),
			choix("travail_ivaldi", "« Comment travaillez-vous ? »", "travail", condition=apres(Q_IVALDI)),
			choix("travail_freres", "« Vous travaillez encore pour moi ? »", "travail_perdu", condition=apres(Q_FRERES)),
			choix("nom", "« Et vous êtes ? »", "nom"),
			choix("fin", "(Repasser derrière la glace.)", "fin")),
		"nom": noeud(
			"« Les fils d'Ivaldi. » Il laisse un temps, comme on laisse la place à une question. « Trois. On nous appelle "
			"comme notre père. Les autres, les deux, tout le monde sait leurs noms. » Il redresse un siège qui était droit.",
			ok()),
		"demande": noeud(
			"« La robe, la bague, la lance. Oui. » Il regarde vos mains, puis vos bottes, puis vos mains. « Autrefois, on "
			"nous a jugés. Trois juges, sur trois trônes, et tous les trois repartaient avec un cadeau dans les bras. Un "
			"marteau, notamment. » Le mot sort plus bas que les autres. « Nous aimerions que ce soit refait. Par quelqu'un "
			"qui n'a rien à y gagner. »",
			choix("suite", "« Que faut-il faire ? »", "propose"),
			choix("dieux", "« Vous parlez de dieux. »", "dieux"),
			choix("plus_tard", "« Ce n'est pas mon affaire. »", "fin")),
		"dieux": noeud(
			"« Je parle de clients. » Il passe la main sur la table, dans le sens du bois. « Nous leur avons fait une lance, un "
			"navire et des cheveux. Ils ont dit merci. Puis ils ont dit : les autres, c'est mieux. »",
			ok("demande")),
		"propose": noeud(
			"« Refaire la pointe de la lance. Celle qui est partie, nous l'avions trempée dans un froid qu'on ne trouve pas au "
			"bord des lacs. Il se garde dans la chair d'un géant du givre, et nulle part ailleurs. Un bras suffit. » Il hésite. "
			"« On en croise en Islande, au nord, derrière le sceau d'Akureyri. Chez eux. Mes frères ont ri quand je l'ai dit. "
			"Pas longtemps. » (Récompense : {xp} XP.)",
			choix("accepter", "« Vous aurez ce bras. »", action={"service": "apport", "op": "accepter"}),
			choix("plus_tard", "« Pas maintenant. »", "fin")),
		"accepte": noeud(
			"« C'est lourd. Prenez une bête de somme. » Il s'incline, d'un doigt. « Et ne passez pas par le Krafla. Ils vous "
			"demanderaient pour qui c'est. »",
			choix("fin", "(Partir.)", "fin")),
		"rappel": noeud(
			"« Un bras d'Hrímþurs. Derrière le sceau d'Akureyri. » Les trois sièges sont tournés vers la table, à présent. "
			"« Nous ne sommes pas pressés. Nous ne l'avons jamais dit, en tout cas. »", ok()),
		"remis": noeud(
			"Le givre court sur la table et s'arrête au bord. Le plus jeune des trois emporte le bras sans un mot. On entend un "
			"seul coup de marteau, puis l'eau, qui ne crie pas : elle se tait. Il revient avec une pointe de lance et la "
			"couche sur le bois. L'aîné va chercher au fond d'un coffre un linge plié en huit. Dedans, une autre pointe, plus "
			"courte, plus sombre. « Celle-ci est d'eux. Nous l'avons achetée. Très cher. » Il pousse vers vous un petit os poli. "
			"« Vous le donnerez à celui de mes frères que vous croyez. »",
			choix("prendre", "Prendre l'osselet.", action={"service": "don"}),
			choix("fin", "« Laissez-moi un moment. »", "fin")),
		"osselet": noeud(
			"« Mon cadet parle pour la nôtre. L'autre parle pour la leur. Il a perdu à la courte paille, il faut bien que "
			"quelqu'un la défende. » Il se rassied enfin, et regarde le mur. « Moi, je n'ai rien dit. Une fois donné, l'os ne "
			"se reprend pas. »",
			choix("pointes", "Regarder les deux pointes.", "pointes"), ok()),
		"trop_charge": noeud("« Vous n'avez plus une poche où mettre un osselet. » Il le garde dans sa paume. « Posez quelque "
							 "chose. Nous ne regarderons pas. »", ok()),
		"pointes": noeud(
			"L'une est fine comme une feuille de saule. Vous la soulevez : elle se tourne d'elle-même vers la porte, vers le "
			"feu, vers ce que vous regardez. Au plat, près de la soie, une ligne claire, un cheveu. L'autre est trapue, un peu "
			"de travers. Elle porte une centaine de marques de coups ; aucune n'est entrée.",
			choix("question", "« Que dois-je juger, au juste ? »", "question"), ok()),
		"question": noeud(
			"« Laquelle des deux est la mieux faite. » Il croise les doigts. « On nous avait posé la question comme ça. "
			"Personne n'avait demandé pour quoi faire. »", ok()),
		"travail": noeud(
			"Il vous tire un siège. « Posez la pièce ici. Une arme, une bague, une robe, une botte, une baguette. Pas de "
			"cuirasse de fer : cela, c'est de la chaudronnerie, voyez en Islande. Vous apportez ce que vous voulez y voir "
			"entrer ; nous avons un peu de cuir, d'argent et d'or. » Il lisse la table. « Et une offrande. Une matière, une "
			"dépouille, au moins aussi rare que la pièce. Nous la mettons sous la glace. C'est pour la cascade. »",
			choix("cascade", "« Pour la cascade ? »", "cascade"), ok()),
		"travail_perdu": noeud(
			"« Naturellement. » Il ne vous tire pas de siège. « Une arme, une bague, une robe, une botte, une baguette. Pas de "
			"cuirasse de fer ; pour cela, vous avez vos amis. Vous apportez la matière, sauf un peu de cuir, d'argent et d'or. Et "
			"une offrande, au moins aussi rare que la pièce, que nous mettons sous la glace. » Une politesse, au bout d'un "
			"silence : « Nous avions demandé un juge. Nous en avons eu un. »",
			choix("cascade", "« Sous la glace ? »", "cascade"), ok()),
		"cascade": noeud(
			"« Elle a gelé le jour où nous sommes rentrés de là-haut. Elle n'a jamais fondu. » Il prête l'oreille : rien ne "
			"coule. « Tant qu'on lui donne quelque chose, elle tient. Enfin, c'est ce que nous disons. Personne n'a envie "
			"d'essayer. »", ok()),
	}
	return V.pnj_doc(AINE, "L'aîné des fils d'Ivaldi", "nain",
		"L'aîné des trois. Il reçoit, range, et n'a rien oublié.", PORTRAITS[AINE], n, vocation="artisan",
		services={
			"don": {"item": OSSELET, "quantite": 1, "cout_cuivre": 0, "unique": True, "unique_porteurs": True,
					"noeuds": {"fait": "osselet", "sans_fonds": "osselet", "trop_charge": "trop_charge"}},
			"apport": {"offre": offre(Q_LANCE, "Refaire la lance",
				"Les fils d'Ivaldi veulent rejuger le pari qu'ils ont perdu contre Brokkr et Sindri. Pour retremper la pointe de "
				"leur lance, il leur faut un bras d'Hrímþurs, un géant du givre ; on en croise derrière le portail "
				"d'Akureyri, en Islande. Rapportez-le au Comptoir d'Ivaldi.", BRAS, 300),
				"noeuds": {"accepte": "accepte", "remis": "remis", "partiel": "rappel"}}})


def _defenseur(q, q_autre, label_offre, textes, titre, description, lieu_perdant):
	"""Celui des deux frères qui reçoit l'osselet : verdict définitif, exclu par l'autre (`libre_de_l_autre`)."""
	exclu = G.libre_de_l_autre(q_autre)
	condition = {"apport_offert": True, "quete_active": exclu["quete_active"],
				 "quete_reussie": [apres(Q_LANCE)["quete_reussie"], exclu["quete_reussie"]]}
	remettre = {"condition": {"apport_possible": True}, "action": {"service": "apport", "op": "remettre"}}
	noeuds = {
		"propose": noeud(textes["propose"], choix("accepter", "« Je sais ce que je fais. »",
												  action={"service": "apport", "op": "accepter"}),
						 choix("plus_tard", "« Pas encore. »", "accueil")),
		"accepte": noeud(textes["accepte"], choix("donner", "Lui donner l'osselet.", **remettre),
						 choix("attendre", "(Garder encore l'osselet.)", "fin")),
		"rappel": noeud("« Vous n'avez pas l'os. » Un regard vers la table. « Demandez-le à l'aîné. Il en a d'autres, il ne vous "
						"le dira pas. »", ok()),
		"remis": noeud(textes["remis"], choix("fin", "(Les laisser.)", "fin"),
					   relation={"delta": PERTE, "lieu": lieu_perdant, "unique": VERDICT}),
	}
	les_choix = [choix("offre", label_offre, "propose", condition=condition),
				 choix("rappel", "« Le verdict… »", "rappel",
					   condition={"apport_en_cours": True, "apport_possible": False}),
				 choix("remettre", "Lui donner l'osselet.", **remettre)]
	services = {"apport": {"offre": offre(q, titre, description, OSSELET, 100),
						   "noeuds": {"accepte": "accepte", "remis": "remis", "partiel": "rappel"}}}
	return noeuds, les_choix, services


def cadet():
	noeuds, les_choix, services = _defenseur(
		Q_IVALDI, Q_FRERES, "« La vôtre. »", {
			"propose": "Le menton remonte d'un doigt. « Une pointe qui trouve. À quoi sert une pointe qui dure, si elle est "
					   "plantée dans un arbre ? » Il tend la main, la retire, l'essuie sur sa cuirasse. « Dites-le quand vous "
					   "serez sûr. On ne rejuge pas deux fois. »",
			"accepte": "Il tend la main pour de bon. Elle n'est pas tout à fait immobile. « Les deux autres l'apprendront. Ils "
					   "apprennent tout, sous leur montagne. Ils vous en voudront. »",
			"remis": "Ses doigts se referment sur l'os. Il ne crie pas. Il le pose au milieu de la table, très droit, et recule d'un "
					 "pas pour le voir. « Bien, dit l'aîné. C'est noté. » Personne n'écrit rien. Le troisième replie lentement "
					 "le linge en huit autour de la pointe sombre. « Elle est quand même bien, celle-là », dit-il. On vous tire un "
					 "siège."},
		"Le verdict : pour les fils d'Ivaldi",
		"Entre la pointe qui trouve sa cible et la pointe qui ne casse pas, vous donnez raison aux fils d'Ivaldi. Donnez "
		"l'osselet au cadet, au Comptoir. Ce choix est définitif : le Comptoir vous sera ouvert, et Brokkr et Sindri vous en "
		"voudront.", L.FORGE)
	return V.pnj_doc(CADET, "Le cadet des fils d'Ivaldi", "nain",
		"Le plus jeune des trois. Il a fait la lance, et il répond avant qu'on demande.", PORTRAITS[CADET], {
			"accueil": noeud(
				"Le plus jeune se tient debout contre le foyer blanc, une lance en travers du corps. Il vous a vu venir ; il fait "
				"celui qui vient de vous voir.",
				*les_choix,
				choix("plaider", "« Pourquoi la vôtre ? »", "plaider", condition={"quete_reussie": pas_encore_juge()}),
				choix("lance", "« C'est vous qui l'avez faite ? »", "lance"),
				choix("apres", "« Toujours content ? »", "apres", condition=apres(Q_IVALDI)),
				choix("froid", "« Sans rancune. »", "froid", condition=apres(Q_FRERES)),
				choix("fin", "(Le laisser à son feu.)", "fin")),
			"lance": noeud(
				"« La première. Celle de là-haut. » Il fait tourner la hampe. « Le borgne s'en sert encore. Enfin, je crois. S'il "
				"avait dû s'en plaindre, il serait revenu. » Il guette votre visage. « Il serait revenu, non ? »", ok()),
			"plaider": noeud(
				"« Prenez-la. Lancez-la sans regarder. » Il parle vite. « Elle touche. Toujours. La leur est solide, je ne dis pas. Une "
				"enclume aussi, c'est solide. » Il baisse la voix : « La ligne claire, près de la soie, vous l'avez vue. Elle y "
				"est depuis la première. Elle finira par casser là. Un jour. Après avoir tout touché. »", ok()),
			"apres": noeud(
				"« Content de quoi ? » Il a remis l'osselet dans sa poche ; on en devine la bosse, et il y porte la main sans s'en "
				"rendre compte. « C'était évident. »", ok()),
			"froid": noeud(
				"« Aucune. » Il frotte la hampe avec un chiffon, au même endroit, longtemps. « Je refais la soie. Sans la ligne. "
				"Revenez dans cent ans. »", ok()),
			**noeuds}, vocation="artisan", services=services)


def puine():
	noeuds, les_choix, services = _defenseur(
		Q_FRERES, Q_IVALDI, "« La leur. »", {
			"propose": "L'aiguille d'or reste en l'air. « La leur. » Il regarde derrière vous, vers le foyer, et baisse la voix. « Vous "
					   "avez vu les marques ? J'ai tapé dessus tout un hiver. Je n'ai pas pu… » Il pique dans l'étoffe. « Réfléchissez "
					   "bien. Il faudra que je leur annonce. »",
			"accepte": "Il pose son ouvrage et ouvre la main, à moitié. « Ils ne vous mettront pas dehors. Nous avons promis. Mais "
					   "l'aîné sera très poli. Vous verrez. C'est pire. »",
			"remis": "Il garde l'os dans son poing. « C'est la leur », dit-il à la table. Le cadet repose sa lance contre le mur ; elle "
					 "glisse, il la rattrape, la repose. L'aîné hoche la tête deux fois. « Merci. Nous vous avions demandé la "
					 "vérité. » Il range un siège, puis le deuxième, puis le troisième. « Le Comptoir vous est ouvert. Comme "
					 "convenu. »"},
		"Le verdict : pour Brokkr et Sindri",
		"Entre la pointe qui trouve sa cible et la pointe qui ne casse pas, vous donnez raison à Brokkr et Sindri. Donnez "
		"l'osselet au puîné, au Comptoir. Ce choix est définitif : le Comptoir vous sera ouvert quand même, et les fils "
		"d'Ivaldi vous en voudront.", COMPTOIR)
	return V.pnj_doc(PUINE, "Le puîné des fils d'Ivaldi", "nain",
		"Celui du milieu. Il file l'or, et défend les absents.", PORTRAITS[PUINE], {
			"accueil": noeud(
				"Un nain rond coud, assis contre le métier. Son aiguille tire un fil d'or si fin qu'on ne le voit que quand il "
				"bouge. Il vous sourit, regarde ses frères, et sourit moins.",
				*les_choix,
				choix("plaider", "« Vous défendez vraiment la leur ? »", "plaider",
					  condition={"quete_reussie": pas_encore_juge()}),
				choix("fil", "« Qu'est-ce que vous cousez ? »", "fil"),
				choix("navire", "« Et ce navire, là-bas ? »", "navire"),
				choix("apres", "« Je leur ai donné raison. À vos frères. »", "apres", condition=apres(Q_IVALDI)),
				choix("merci", "« Ils sont fâchés ? »", "merci", condition=apres(Q_FRERES)),
				choix("fin", "(Le laisser coudre.)", "fin")),
			"plaider": noeud(
				"« Il faut bien que quelqu'un le fasse. » Il se penche. « Le manche du marteau est trop court, tout le monde le dit. Moi "
				"je dis : trop court, et il n'a jamais cassé. La nôtre… » Il écarte deux doigts, l'épaisseur d'un cheveu. « Mon "
				"frère la connaît, cette ligne. Il l'a trouvée avant moi. Il n'a rien dit. »", ok()),
			"fil": noeud(
				"« Des cheveux. » Il en laisse tomber un sur votre manche : il est tiède, et il s'allonge, un peu. « On en a fait pour une "
				"dame. Quelqu'un lui avait coupé les siens, la nuit, pour rire. Ceux-là ont pris racine. » Il reprend le fil. « Elle "
				"a pleuré. Personne n'a mis ça dans l'histoire. »", ok()),
			"navire": noeud(
				"Sur l'établi, une coque pas plus longue que l'avant-bras, voile levée. « Pliez-la, elle tient dans la poche. "
				"Dépliez-la, il y a de la place pour tout le monde, et le vent vient. » Il souffle dessus ; la voile se gonfle. « Une "
				"voilière de Nidaros a trouvé le pli toute seule, une fois. Sur un mouchoir. On ne lui a pas dit. »", ok()),
			"apres": noeud(
				"« Je sais. C'est bien. » Il coud trois points. « J'ai gardé l'autre pointe. Dans le linge. Je tape dessus, de temps en "
				"temps. »", ok()),
			"merci": noeud(
				"« Ils ne me parlent plus du même côté de la table. » Il rit sans bruit. « Ça passera. Il y a eu pire. Il y a eu "
				"le marteau. »", ok()),
			**noeuds}, vocation="artisan", services=services)


# ---------------------------------------------------------------------------------------------
# La cité : le roi, le jarl, la cale
# ---------------------------------------------------------------------------------------------

def eric():
	return V.pnj_doc(ERIC, "Éric à la Hache", "humain",
		"Roi élu de Nidaros. Il tient son titre de l'assemblée d'Eyrar, et le sait.", PORTRAITS[ERIC], {
			"accueil": noeud(
				"Un homme gris est assis sur la première marche du haut-siège, pas dessus. La hache est posée à la place du roi. "
				"« Asseyez-vous. Par terre, comme moi. Là-haut, on a froid au dos. »",
				choix("siege", "« C'est votre siège, pourtant. »", "siege"),
				choix("egill", "« Un scalde vous a insulté, dit-on. »", "egill"),
				choix("jarl", "« Et l'homme de Hlaðir ? »", "jarl"),
				choix("navire", "« Le grand navire, sur la cale, est à vous ? »", "navire"),
				choix("fin", "(Se lever.)", "fin")),
			"siege": noeud(
				"« Il est à l'assemblée. Ils me l'ont prêté à Eyrar, un matin de pluie, en tapant sur leurs boucliers. » Il gratte un "
				"éclat de la marche avec l'ongle. « Ce qui se donne en tapant se reprend en se taisant. J'écoute beaucoup, "
				"dehors, quand il pleut. »", ok()),
			"egill": noeud(
				"« Une perche. Une tête de cheval au bout, tournée vers ma porte. Et des vers. » Il connaît les vers ; on le voit à "
				"ses lèvres. « Il est venu ensuite jusqu'ici, sous ce toit. J'avais dit : au matin. Il a passé la nuit à composer. Il "
				"prétend qu'une hirondelle criait à la fenêtre pour l'en empêcher. »",
				choix("matin", "« Et au matin ? »", "matin"),
				choix("hirondelle", "« Une hirondelle ? »", "hirondelle"), ok()),
			"matin": noeud(
				"« Vingt strophes à ma gloire. Pas une n'est vraie. Elles sont très belles. » Il se tait assez pour que le feu "
				"s'entende. « Je l'ai laissé partir. On ne tue pas quelqu'un qui vient de vous rendre plus grand que vous "
				"n'êtes. On ne l'invite pas non plus. »", ok()),
			"hirondelle": noeud(
				"« En plein hiver. » Il regarde une porte, au fond, qui est fermée. « La reine Gunnhildr aime beaucoup les oiseaux. "
				"Ne lui en parlez pas. »", ok()),
			"jarl": noeud(
				"« Sigurðr. Il a les terres, les bateaux et le sel. Moi, j'ai la hache. » Il la regarde, sur le siège. « Il vient à chaque "
				"assemblée. Il s'assied au même endroit, il apporte du bœuf pour tous. Il n'a jamais rien demandé. Méfiez-vous "
				"des gens qui n'ont jamais rien demandé. »", ok()),
			"navire": noeud(
				"« Je l'ai commandé. » Il lève un doigt. « Le chêne vient de Hlaðir. » Un deuxième. « Et le charpentier dit qu'il est à "
				"lui. » Il referme la main. « Il part au printemps. Il faudra bien que quelqu'un soit à la barre. »", ok()),
		}, vocation="noble")


def sigurdr():
	return V.pnj_doc(SIGURDR, "Sigurðr", "elfe",
		"Jarl de Hlaðir : les terres, les navires, le sel. Il reçoit, et il attend.", PORTRAITS[SIGURDR], {
			"accueil": noeud(
				"On vous a mis une corne dans la main avant que vous ayez dit votre nom. Un elfe en fourrure se pousse sur le banc. "
				"« Il y a de la place. Il y a toujours de la place, ici. Mangez, vous parlerez mieux. »",
				choix("roi", "« Vous n'êtes pas à la table du roi ? »", "roi"),
				choix("depart", "« Tous ces coffres s'en vont où ? »", "depart"),
				choix("navire", "« Le grand navire vous doit son chêne. »", "navire"),
				choix("montagnes", "« On parle de Jötunheim, au sud. »", "montagnes"),
				choix("fin", "(Finir la corne.)", "fin")),
			"roi": noeud(
				"« J'y vais aux fêtes. Il me sert lui-même. » Il coupe la viande, vous donne le meilleur morceau. « Un bon roi. Le "
				"troisième que je vois. » Il lèche son couteau. « Mon père en a vu quatre. »", ok()),
			"depart": noeud(
				"« Là où il n'y a encore personne pour leur dire non. Autrefois l'Islande. Aujourd'hui… » Il fait un geste large, vers "
				"l'eau. « Je leur vends le sel, la corde et la barque. Je ne les retiens jamais. Ceux qu'on retient reviennent "
				"réclamer. Ceux qu'on aide écrivent. »", ok()),
			"navire": noeud(
				"« Quarante chênes. Mon grand-père les avait vus plantés. » Il sourit. « Le roi l'a commandé, c'est exact. Il n'a pas "
				"parlé de payer, et je n'ai pas insisté. Nous sommes si bons amis. »", ok()),
			"montagnes": noeud(
				"« C'est ainsi qu'on les nomme quand on veut que les enfants rentrent. » Il baisse un peu la voix. « Des trolls y "
				"dorment. J'y ai des pâturages, à la lisière. Chaque été mes bergers me rendent le compte des moutons, et chaque "
				"été je fais semblant de le croire. »", ok()),
		}, vocation="noble")


def thorbergr():
	return V.pnj_doc(THORBERGR, "Þorbergr Skafhögg", "ogre",
		"Le maître charpentier du Long Serpent. Son surnom veut dire « coups de rabot ».", PORTRAITS[THORBERGR], {
			"accueil": noeud(
				"Un ogre passe la paume sur un bordage, lentement, de la proue vers la poupe, les yeux fermés. Il s'arrête, retire "
				"une écharde, recommence. « Ne marchez pas sur les copeaux. J'écoute. »",
				choix("surnom", "« On vous appelle Coups-de-rabot ? »", "surnom"),
				choix("qui", "« Pour qui est ce navire ? »", "qui"),
				choix("petit", "« Il y en a de plus petits ? »", "petit"),
				choix("fin", "(Le laisser écouter.)", "fin")),
			"surnom": noeud(
				"« Depuis une nuit. » Il pose la main à plat sur la coque. « Tout le monde le trouvait superbe. Moi je le trouvais "
				"épais. Je suis revenu avec une hache et j'ai entaillé tout ce bord-là. Un coup par planche. Profond. »",
				choix("matin", "« Et le lendemain ? »", "matin"), ok()),
			"matin": noeud(
				"« Le roi a promis de pendre celui qui avait fait ça. J'ai dit : c'est moi. Puis j'ai raboté, jusqu'au fond des "
				"entailles. » Il fait courir son pouce : pas une trace. « Quand j'ai eu fini, il m'a demandé de faire pareil de "
				"l'autre côté. »", ok()),
			"qui": noeud(
				"« Le roi dit : pour moi. Le jarl dit : on verra. » Il ramasse un copeau, le sent, le jette. « Moi, je lui parle. À lui. Il "
				"a trente-quatre bancs de rameurs et personne ne lui a rien demandé. »", ok()),
			"petit": noeud(
				"« Le contraire du mien ? Il y en a un, dans les histoires. Il se plie. » Il montre ses deux mains, larges comme des "
				"pelles, et essaie de les imaginer pliant une planche. « Ceux qui l'ont fait, je leur demanderais une seule "
				"chose. Où ils ont mis les clous. »", ok()),
		}, vocation="artisan")


# ---------------------------------------------------------------------------------------------
# Les rumeurs — chacune un morceau, aucune ne dit tout
# ---------------------------------------------------------------------------------------------

def ragnfridr():
	return V.pnj_doc(RAGNFRIDR, "Ragnfríðr", "hobbit",
		"Trappeuse des montagnes du sud. Elle descend vendre ses peaux et boire chaud.", PORTRAITS[RAGNFRIDR], {
			"accueil": noeud(
				"Une petite femme en bonnet de fourrure mange sa soupe sans lâcher la cuillère entre deux bouchées. Des raquettes "
				"sèchent contre son banc. « La place est prise. Bon. Non. Asseyez-vous. »",
				choix("montagnes", "« Vous chassez dans les montagnes ? »", "montagnes"),
				choix("trolls", "« Il y a vraiment des trolls ? »", "trolls"),
				choix("fin", "(La laisser à sa soupe.)", "fin")),
			"montagnes": noeud(
				"« Au sud. Jötunheim, comme disent ceux qui n'y vont pas. » Elle racle le bol. « L'été, tout y fond. Les ruisseaux, les "
				"névés, tout. Sauf une chute. Elle reste prise d'un bloc, avec les fleurs au pied. »",
				choix("chute", "« Vous vous en êtes approchée ? »", "chute"), ok()),
			"chute": noeud(
				"« Une fois. Il y avait de la lumière dedans. Pas dessus. Dedans. » Elle repose la cuillère, pour la première fois. « Et "
				"quelqu'un qui disait à quelqu'un d'autre de ranger. »", ok()),
			"trolls": noeud(
				"« Ils dorment. » Elle souffle sur le bol. « Vous voyez une colline avec des bouleaux dessus, vous passez. Vous voyez une "
				"colline avec des bouleaux dessus et deux trous qui fument, vous passez aussi. Mais ailleurs. »", ok()),
		}, vocation="forestier")


def halla():
	return V.pnj_doc(HALLA, "Halla", "felin",
		"Tire-fil au Fil d'Or du Kaupang. Ses yeux valent une loupe, et elle a une loupe.", PORTRAITS[HALLA], {
			"accueil": noeud(
				"Une Féline tient un collier entre deux doigts, devant la fenêtre. Une oreille se tourne vers vous ; le reste ne bouge "
				"pas. « Vous êtes dans ma lumière. »",
				choix("fil", "« Joli fil. »", "fil"),
				choix("fin", "(Se pousser.)", "fin")),
			"fil": noeud(
				"« C'est moi qui l'ai tiré. Je suis la meilleure de la côte. » Aucune vantardise ; elle lit une mesure. « Une dame est "
				"passée avec un fil plus fin. Tiède. J'ai laissé le bout sur l'établi, le soir. Le matin, il était plus long. »",
				choix("qui", "« Qui l'avait fait ? »", "qui"), ok()),
			"qui": noeud(
				"« Des gens à qui on apporte. Bague, robe, ceinture, peu importe qui l'a faite. Elle leur avait laissé une griffe en échange, "
				"quelque chose de rare. Pas pour l'anneau. Pour rien. » L'oreille se couche un peu. « Elle m'a dit aussi qu'ils "
				"n'avaient pas voulu commencer tout de suite. Ils lui ont demandé si elle savait trancher. »",
				choix("trancher", "« Trancher quoi ? »", "trancher"), ok()),
			"trancher": noeud(
				"« Elle a cru qu'ils parlaient de tissu. » Elle repose le collier et, d'un ongle, remet une maille droite. « Vous êtes "
				"encore dans ma lumière. »", ok()),
		}, vocation="artisan")


def groa():
	return V.pnj_doc(GROA, "Gróa", "humain",
		"La plus vieille voilière de Skipakrók. Elle coud, et ne rend jamais d'avis.", PORTRAITS[GROA], {
			"accueil": noeud(
				"Une vieille femme coud une voile rayée qui déborde de ses genoux et passe la porte. Elle tire le fil avec les dents. "
				"« Tenez-moi ça. Non, plus haut. Voilà. Que vouliez-vous ? »",
				choix("voile", "« C'est pour le grand navire ? »", "voile"),
				choix("mouchoir", "« Et ce mouchoir, là ? »", "mouchoir"),
				choix("fin", "(Lui rendre son coin de voile.)", "fin")),
			"voile": noeud(
				"« Pour qui la paiera. Il y a deux messieurs qui en parlent, et ils en parlent très bien. » Elle fait un nœud. « Je couds "
				"l'ourlet le plus lentement que je peux. »", ok()),
			"mouchoir": noeud(
				"Il est plié en bateau. Elle le déplie : il couvre la table. Elle le replie : il tient dans sa paume. « Je ne sais pas "
				"comment j'ai fait. Une fois. Trois messieurs barbus sont venus le voir. Très polis. Ils sentaient la neige, en plein "
				"mois de juin. »",
				choix("trois", "« Que voulaient-ils ? »", "trois"), ok()),
			"trois": noeud(
				"« Que je leur dise laquelle de deux pièces était la mieux faite. J'ai répondu que je cousais. » Elle mord le fil. « Le plus "
				"vieux m'a remerciée. Il a dit que cela faisait longtemps qu'ils cherchaient quelqu'un, et que la dernière fois, ils "
				"étaient mal tombés. »",
				choix("ou", "« Où sont-ils rentrés ? »", "ou"), ok()),
			"ou": noeud("« Par la route du sud. À pied. Et sans raquettes. » Elle vous reprend le coin de voile. « J'ai regardé. »", ok()),
		}, vocation="artisan")


def livre():
	"""Hors des récits historiques, comme « Le Manche trop court ». Recette PORTÉE par la Scandinavie méridionale."""
	return [
		{"_id": f"item:{LIVRE}", "type": "item", "nom": "« Les Six Merveilles »", "icon": "📘",
		 "description": "Loki avait coupé, la nuit, les cheveux de Sif. Pour garder ses os entiers, il courut chez les fils "
						"d'Ivaldi, qui lui firent une chevelure d'or qui pousse, un navire qui se plie et une lance qui trouve. "
						"Il aurait pu rentrer. Il préféra parier sa tête que deux autres frères ne feraient pas mieux. Il en vint un "
						"sanglier aux soies d'or, un anneau d'où tombent huit anneaux toutes les neuf nuits, et un marteau au manche "
						"trop court. Trois dieux s'assirent et jugèrent. On écrivit que le marteau l'emportait, parce qu'il gardait "
						"leur porte. On n'écrivit pas ce que répondirent les fils d'Ivaldi. Une main plus récente a noté dans la "
						"marge : « Ils n'ont rien répondu. Ils ont demandé qui jugeait les juges. » — Copié à Nidaros.",
		 "rarete": "peu_commun", "categorie": "livre", "sous_categorie": "ouvrage", "slots": [], "tags": [], "poids": 0.6},
		{"_id": f"recette:{LIVRE}", "type": "recette", "lieu_categorie": "scriptorium", "objet_final": LIVRE,
		 "quantite_produite": 1, "matieres_premieres": copy.deepcopy(L.MATIERES_LIVRE), "lieu_portee": [PAYS]},
	]


def osselet():
	d = G.item_quete(OSSELET, "L'osselet d'Ivaldi",
		"Un petit os poli par des mains, sans marque d'aucun côté. Il ne sert qu'une fois : à dire laquelle.", icon="🦴", poids=0.1)
	d["tags"] = ["quete", "ivaldi"]
	return d


# ---------------------------------------------------------------------------------------------
# La Guilde : La Maison des Partants
# ---------------------------------------------------------------------------------------------

GUILDE = "La Maison des Partants"


def bergljot(par_id, bureau):
	"""Services et nœuds d'un comptoir de guilde relus sur celui d'Akureyri (carte perdue, rang, secours,
	renseignement) ; tout ce qui parle d'Akureyri est réécrit ici (contrôlé par `controler_cases`)."""
	modele = sans_rev(par_id[MODELE_RECEPTION])
	services, noeuds = copy.deepcopy(modele["services"]), copy.deepcopy(modele["dialogue"]["noeuds"])
	services["acces"]["lieu"] = bureau
	services["escorte"]["secours"]["cite"] = CITE
	noeuds["accueil"]["texte"] = (
		"Une naine aux longues tresses grises ouvre un registre qui a pris l'eau, au moins une fois. En vous voyant, elle remonte "
		"son col sur une broche d'argent. « La Maison des Partants. Bergljót. Vous arrivez, {prenom}, ou vous partez ? Ici, "
		"c'est la première question. »")
	for c in noeuds["accueil"]["choix"]:
		if c["id"] == "q1":
			c["label"] = "« Pourquoi « des Partants » ? »"
		elif c["id"] == "q2":
			c["label"] = "« Jolie broche. »"
	ecrits = {
		"inscription_faite": "Quelques lignes, un peu de sable, et {pnj} pousse vers vous une plaque de cuir frappée d'une proue. « Votre "
							 "carte de Nidaros, {prenom}. Si vous portez un rang de Lutècia, il est recopié. Le tableau est dans la salle "
							 "commune, sous la quille. »",
		"rang_sommet": "« Rang {rang} : c'est tout ce que la Maison des Partants peut reconnaître, {prenom}. Pour monter plus haut, il "
					   "faudra une capitale et son gibier. Beaucoup sont partis d'ici pour ça. »",
		"acces_ouvre": "« Rang {rang}, le registre en témoigne. » {pnj} désigne l'échelle de coupée, au fond. « C'est là-haut : {portail}. "
					   "Tenez la corde. »",
		"acces_deja": "« Vous connaissez le chemin. » Un geste vers l'échelle de coupée. « Tenez la corde, {prenom}. »",
		"acces_refus": "« Hallfreðr. Le maître de la Guilde. Il ne reçoit qu'à partir du rang D de Nidaros, {prenom}, et vous en êtes à "
					   "{rang}. Ne le regrettez pas trop : il vous réciterait quelque chose. »",
		"q1": "« Parce que c'est d'ici qu'on part. Mon registre a deux colonnes. » Elle vous le tourne : la première est pleine. La "
			  "seconde a des blancs, beaucoup. « Pour l'Islande, on avait embarqué jusqu'aux portes des maisons. La mienne, "
			  "d'arrière-grand-mère, a dû finir en banc à Reykjavik. »",
		"q2": "Le col remonte. « Un souvenir de famille. De Hlaðir. » Elle aligne les plumes devant elle. « Quand le jarl demande "
			  "combien d'aventuriers j'ai sous la main, je réponds que je compte mal. Quand le roi le demande, aussi. »",
		"carte_remplacee": "Bergljót pose sa plume. « Perdue. » Elle ouvre un tiroir ; il est plein de plaques frappées d'une proue, noircies, "
						   "gondolées. « Celles-là, c'est la mer qui les a rendues. Sans personne autour. » Elle en choisit une neuve. "
						   "« Rang {rang}, comme avant. Je préfère de loin qu'on vienne me dire qu'on l'a égarée, {prenom}. »",
	}
	for n in noeuds.values():
		for c in n["choix"]:
			if c.get("deplacer"):
				c["deplacer"] = bureau
	for nid, texte in ecrits.items():
		noeuds[nid]["texte"] = texte
	return V.pnj_doc(BERGLJOT, "Bergljót", "nain",
		"Réceptionniste de la Maison des Partants. Une naine grisonnante et très droite, née à Hlaðir, qui compte mal quand il le faut.",
		PORTRAITS[BERGLJOT], noeuds, vocation="receptionniste", services=services)


def hallfredr():
	return V.pnj_doc(HALLFREDR, "Hallfreðr", "hobbit",
		"Maître de la Maison des Partants. Un hobbit au nez fort, scalde à ses heures, que le roi a surnommé le Difficile.",
		PORTRAITS[HALLFREDR], {
			"accueil": noeud(
				"Un hobbit essuie une épée nue posée en travers de ses genoux. Au mur, une poutre hérissée de couteaux, un par nom. "
				"« Attention en vous asseyant, elle n'a pas de fourreau. Moi non plus, à ce qu'on dit. »",
				choix("mandat", "« Vous avez un mandat pour moi ? »", "aucun_mandat"),
				choix("q1", "« Une épée sans fourreau ? »", "q1"),
				choix("q2", "« Tous ces couteaux… »", "q2"),
				choix("rien", "« Rien. Je voulais vous voir. »", "fin")),
			"aucun_mandat": noeud(
				"« Pas de mandat. J'ai mieux : un vers qui boite. » Il attend, une seconde, que vous demandiez lequel. « Non. Bon. "
				"Voyez le tableau, en bas. »",
				choix("ok", "« Je reviendrai. »", "fin"), ok()),
			"q1": noeud(
				"« Le roi me l'a donnée contre un poème. En me la tendant, il a dit : elle n'a pas de fourreau, trouvez-en un sans blesser "
				"personne. » Il montre une cicatrice sur son pouce. « Trois ans. Elle coupe tous ceux que je lui fais. C'était "
				"une critique, je pense, du poème. »", ok()),
			"q2": noeud(
				"« Chacun en plante un en partant et le reprend au retour. » Il ne se tourne pas vers la poutre. « Je ne les compte pas. "
				"J'ai essayé d'en faire une strophe. Il y avait trop de noms, et aucun ne rimait. »", ok()),
		}, vocation="maitre_de_guilde")


def guilde(cite, par_id):
	lieux, liens = gen_guildes_cites.docs_guilde(cite, GUILDE, "la_maison_des_partants", PORTES["guilde"])
	for d in lieux:
		d["image"] = d["image"].replace(".jpg", "01.webp")
	comptoir, bureau = lieux[2], lieux[3]
	comptoir["pnj"] = [present(BERGLJOT, "Bergljót", "Une naine aux longues tresses grises, un registre gondolé devant elle.")]
	bureau["pnj"] = [present(HALLFREDR, "Hallfreðr", "Un hobbit au nez fort, une épée nue en travers des genoux.")]
	return lieux + liens + [bergljot(par_id, bureau["_id"]), hallfredr()]


# ---------------------------------------------------------------------------------------------
# Les lieux
# ---------------------------------------------------------------------------------------------

def present(pid, nom, description):
	return V.entree_pnj(pid, nom, PORTRAITS[pid], description, [])


def zone(x0, x1, y0, y1, nom, forme="rectangle"):
	return {"x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "w": x1 - x0, "h": y1 - y0, "rot": 0, "forme": forme, "zone": nom,
			"bbox": {"x_min": float(x0), "x_max": float(x1), "y_min": float(y0), "y_max": float(y1)}}


def cite(par_id):
	cells = grille_nidaros.nidaros()
	return {"_id": CITE, "type": "lieu", "label": "Nidaros", "image": IMG[CITE], "categorie": "ville", "sous_categorie": "ville",
			"lieu_parent": PAYS, "dimensions": {"x": grille_nidaros.L, "y": grille_nidaros.H}, "cells": cells, "nav": {},
			"tags": [], "exclusions": copy.deepcopy(par_id[EXCLUSIONS_DE].get("exclusions") or []),
			"zone_influences": [
				zone(28, 60, 13, 30, "zone::coeur_ville", "ellipse"), zone(26, 54, 9, 17, "zone::quartier_marchand_ville"),
				zone(0, 86, 1, 8, "zone:fjord"), zone(18, 46, 30, 41, "zone:riviere"), zone(63, 70, 12, 38, "zone:riviere"),
				zone(1, 11, 8, 26, "zone:terres_cultivees"), zone(66, 85, 28, 36, "zone:terres_cultivees"),
				zone(1, 20, 32, 46, "zone:taiga"), zone(20, 50, 41, 47, "zone:taiga")]}


def commerces():
	compagnons = {
		AUBERGE: present(RAGNFRIDR, "Ragnfríðr", "Une petite femme en bonnet de fourrure, des raquettes contre son banc."),
		TISSAGE: present(GROA, "Gróa", "Une vieille voilière sous une montagne de toile rayée."),
		BIJOUTERIE: present(HALLA, "Halla", "Une Féline aux cheveux gris, un collier d'argent levé vers la lumière."),
	}
	docs = []
	for cat, label, image, pos, nom, portrait in COMMERCES:
		lid = "lieu:" + slug(label)
		lieu = {"_id": lid, "type": "lieu", "label": label, "image": image, "categorie": cat, "lieu_parent": CITE,
				"stock_matieres": {}, "stock_vente": []}
		pnj = [{"character": f"pnj:marchand_{cat}", "portrait": portrait, "nom": nom}] if nom else []
		if cat in compagnons:
			pnj.append(compagnons[cat])
		if pnj:
			lieu["pnj"] = pnj
		docs += [lieu, {"_id": f"link:{cat}01_to_nidaros", "type": "connection",
						"nodes": [{"lieu": CITE, "pos": list(pos)}, {"lieu": lid, "pos": [0, 0]}],
						"metadata": {"type": cat, "status": "ouvert"}}]
	return docs


def slug(label):
	"""`slug_lieu` écarte le « ð » (Nið → ni) : on l'écrit « d »."""
	return slug_lieu(label.replace("ð", "d"))


def monuments():
	return [
		G.lieu(HALLE_ROI, "La halle du roi",
			"Des piliers sculptés jusqu'au toit, un feu au milieu, des bancs assez longs pour toute une côte. Au bout, un haut-siège vide, "
			"une hache posée dessus. Le vent de la rivière passe sous la porte et couche les flammes du même côté.",
			"palais", CITE, image=IMG[HALLE_ROI], tags=["interieur"],
			pnj=[present(ERIC, "Éric à la Hache", "Un homme gris, assis sur la marche, au pied de son propre siège.")]),
		G.lieu(HLADIR, "La halle de Hlaðir",
			"Hors les murs, de l'autre côté du pont, derrière une palissade qu'on ne ferme pas. Il fait chaud, il y a de la viande, et "
			"par la grande porte on voit d'ici tous les navires de la cité.",
			"palais", CITE, image=IMG[HLADIR], tags=["interieur"],
			pnj=[present(SIGURDR, "Sigurðr", "Un elfe en fourrure qui se pousse déjà pour vous faire une place.")]),
		G.lieu(CALE, "La cale du Long Serpent",
			"Trente-quatre bancs de rameurs, une tête de dragon qui n'a pas encore d'yeux. La coque sent le goudron et le chêne frais. Des "
			"gens s'arrêtent, comptent les bordages, repartent sans parler.",
			"quai", CITE, image=IMG[CALE], tags=["exterieur"],
			pnj=[present(THORBERGR, "Þorbergr", "Un ogre à la barbe rousse, la paume à plat sur la coque.")]),
	]


def montagnes():
	return [
		{"_id": CASCADE, "type": "lieu", "label": "La cascade prise", "image": IMG[CASCADE], "categorie": "chemin",
		 "lieu_parent": PAYS,
		 "texte": "Une chute haute comme une tour, arrêtée net. Au pied, des fleurs, et un lac que le soleil n'a pas entamé. Rien ne "
				  "coule. À travers la glace, très loin derrière, quelque chose brille, bouge, et se remet en place.",
		 "dimensions": {"x": grille_nidaros.CASCADE_L, "y": grille_nidaros.CASCADE_H}, "cells": grille_nidaros.cascade(), "nav": {},
		 "tags": ["exterieur", "montagne", "glacier", "neige"]},
		{"_id": COMPTOIR, "type": "lieu", "label": "Le Comptoir d'Ivaldi", "image": IMG[COMPTOIR], "categorie": "grotte",
		 "lieu_parent": CASCADE,
		 "texte": "Derrière la cascade, une salle bleue où tout est à sa place. Trois établis : l'or, le feu blanc, un navire plus petit "
				  "qu'un bras. Au milieu, une table nue et trois sièges, tournés du même côté.",
		 # `ouvert_nuit` : sous la glace, ni jour ni volets. `sur_mesure` : capacité des grandes maisons.
		 "tags": ["interieur", "souterrain", "glacier", "sur_mesure", "ouvert_nuit"],
		 "artisan_legende": {
			 "familles": ["arme", "bijou", "armure_tissu", "armure_cuir", "catalyseur"], "quete": [Q_IVALDI, Q_FRERES],
			 "metier": "grand_arsenal", "reserve": list(RESERVE), "sujet": "Ceux qui cherchent un juge",
			 "rumeurs": {
				 "rumeur": "Quelque part au-dessus de Nidaros, on reprend les robes, les bagues et les lances que nul ne sait refaire.",
				 "region": "Ils sont dans les montagnes au sud de Nidaros, là où l'on dit que dorment les trolls. Une cascade y reste "
						   "gelée tout l'été.",
				 "exact": "La cascade prise, au pied des sommets, au sud de Nidaros. On passe derrière la glace. Ils vous demanderont un "
						  "bras de géant du givre, puis de trancher."}},
		 "pnj": [present(AINE, "Celui qui range", "Un vieux nain à la barbe tressée, les mains dans le dos, derrière une table nue."),
				 present(CADET, "Celui à la lance", "Un nain blond, une lance en travers du corps, qui guettait la porte."),
				 present(PUINE, "Celui qui coud", "Un nain rond qui coud avec un fil d'or qu'on voit à peine.")]},
	]


def liens():
	sortie = [
		G.lien(CITE, PORTES[SANCTUAIRE], "Entrer dans la nef de pierre", SANCTUAIRE, "Pousser la porte de bois",
			   slug="sanctuaire_portail_to_nidaros"),
		G.lien(CITE, PORTES[HALLE_ROI], "Entrer dans la halle du roi", HALLE_ROI, "Ressortir de la halle", type_="palais"),
		G.lien(CITE, PORTES[HLADIR], "Entrer dans la halle de Hlaðir", HLADIR, "Ressortir devant la palissade", type_="palais"),
		G.lien(CITE, PORTES[CALE], "Descendre à la cale", CALE, "Remonter sur le quai", type_="quai"),
		G.lien(PAYS, POS_CASCADE, "S'approcher de la cascade prise", CASCADE, "Redescendre vers la vallée",
			   pos_b=grille_nidaros.SENTIER),
		G.lien(CASCADE, grille_nidaros.FENTE, "Passer derrière la glace", COMPTOIR, "Repasser derrière la glace", type_="passage"),
	]
	for cle, (pays, case, entrer, sortir) in ROUTES.items():
		sortie.append(G.lien(PAYS, pays, entrer, CITE, sortir, pos_b=case, slug=f"scandinavie_to_nidaros_{cle}"))
	return sortie


def forge_des_freres(par_id):
	doc = sans_rev(par_id[L.FORGE])
	doc["artisan_legende"] = L.forge()["artisan_legende"]
	return doc


def sanctuaire(par_id):
	doc = sans_rev(par_id[SANCTUAIRE])
	doc["texte"], doc["lieu_parent"] = G.TEXTE_NIDAROS, CITE
	return doc


def generer(par_id):
	for requis in REQUIS:
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	la_cite = cite(par_id)
	neufs = ([la_cite] + commerces() + guilde(la_cite, par_id) + monuments() + montagnes() + liens()
			 + [aine(), cadet(), puine(), eric(), sigurdr(), thorbergr(), ragnfridr(), halla(), groa(), osselet()] + livre())
	# Un lieu déjà importé vit sa vie (stocks, flux, PNJ de campagne, grille retouchée) : la base le garde.
	neufs = [sans_rev(par_id[d["_id"]]) if d["type"] == "lieu" and d["_id"] in par_id else d for d in neufs]
	return ([sanctuaire(par_id), forge_des_freres(par_id), L.brokkr(), L.sindri(), L.salgerdr()]
			+ G.garder_portes_de_la_base(neufs, par_id))


def controler_cases(docs, par_id):
	tous = {**par_id, **{d["_id"]: d for d in docs}}
	fautes = []
	connexions = [d for d in tous.values() if d.get("type") == "connection"]

	def cases(lieu):
		# Une arrivée à sens unique (sortie directe de la guilde) n'est pas une porte : elle partage sa case.
		return [tuple(n["pos"]) for d in connexions for n in d["nodes"]
				if n["lieu"] == lieu and n.get("bouton") is not False]
	for lieu, depart in ((CITE, PORTES[SANCTUAIRE]), (CASCADE, grille_nidaros.SENTIER)):
		atteintes = L.joignables(tous[lieu], depart)
		portes = cases(lieu)
		fautes += [f"{lieu} : {p} hors d'atteinte de {depart}" for p in portes if p not in atteintes]
		fautes += [f"{lieu} : deux portes en {p}" for p in set(portes) if portes.count(p) > 1]
	route = ROUTES["ouest"][0]
	atteintes = L.joignables(tous[PAYS], route)
	fautes += [f"{PAYS} : {p} hors d'atteinte de Nidaros" for p in [POS_CASCADE] + [r[0] for r in ROUTES.values()]
			   if tuple(p) not in atteintes]
	for d in docs:
		dossier = {"pnj": "pnj", "lieu": "battle_maps" if d["_id"] == CASCADE else "towns"}.get(d.get("type"))
		image = d.get("portrait") if d.get("type") == "pnj" else d.get("image")
		if dossier and not os.path.exists(os.path.join(RACINE, "templates", "resources", dossier, image or "?")):
			fautes.append(f"{d['_id']} : image {image} absente de {dossier}/")
		for e in d.get("pnj") or []:
			if e["character"] not in tous:
				fautes.append(f"{d['_id']} : {e['character']} inconnu")
	recopie = json.dumps(tous[BERGLJOT], ensure_ascii=False)
	fautes += [f"Bergljót : « {mot} » recopié d'Akureyri" for mot in ("Akureyri", "Refuge", "Helgi", "Thórunn", "refuge_du_fjord")
			   if mot.lower() in recopie.lower()]
	if len(artisans_legende.epreuves(tous[COMPTOIR])) != 2:
		fautes.append("le Comptoir n'a pas ses deux verdicts")
	return fautes


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = V.controler(docs, par_id) + controler_cases(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	docs = [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]
	if not docs:
		print("Rien à importer : le dump est à jour.")
		return
	print("Neufs :", len([d for d in docs if d["_id"] not in par_id]), "· retouchés :",
		  ", ".join(d["_id"] for d in docs if d["_id"] in par_id) or "aucun")
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	try:
		sys.stdout.reconfigure(encoding="utf-8")
	except Exception:
		pass
	main(sys.argv)
