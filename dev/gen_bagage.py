#!/usr/bin/env python
# dev/gen_bagage.py
# LE BAGAGE et l'atelier de LU BAN (décidé par l'Auteur le 23/12/2026) — docs/conception_bagage.md. Hommage à
# Terry Pratchett : un coffre en poirier savant qui suit son maître. Moteur : utils/montures.py (« Le Bagage »),
# utils/artisans_legende.py.
#
#   - Pékin relié : quatre portes vers la Chine du Nord, un seuil vers Tokyo ;
#   - au pays de Lu (Shandong) : le verger, puis la Maison des Mille Mécanismes (tout ce qui est en bois) ;
#   - l'épreuve « La plus petite poire » (Rong donne la branche, Lu Ban la reçoit) ouvre le comptoir ;
#   - la quête « Ce qui suit » : gabarit (dame Yun) → ferrures (Brokkr) → charnières (le puîné d'Ivaldi) → dame Yun,
#     dont la récompense `compagnon` est le Bagage. Chaque étape se redemande : rien de perdu ne bloque ;
#   - Villard : la piste, puis la scène du retour (don `une_fois` = « scène vue ») ;
#   - deux rumeurs de taverne, un livre, 🔎.
#
# Un PNJ = une offre `apport` : deux offres chez le même se tireraient au hasard sans voir leurs prérequis.
# PNJ et lieux déjà en base : RELUS, on n'y ajoute que nos nœuds et nos choix. Images à venir (AVERTISSEMENT, pas
# de refus). Cases des portes de Pékin et du seuil de Tokyo : PROVISOIRES, à recaler dans l'éditeur.
#
#   python dev/gen_bagage.py [dump.json]   → jsons/bagage_a_importer.json (delta seul)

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
from utils import artisans_legende, montures  # noqa: E402

V, G = L.V, L.G
choix, noeud, sans_rev = V.choix, V.noeud, V.sans_rev
avant, pendant, apres = G.avant, G.pendant, G.apres

SORTIE = os.path.join(RACINE, "jsons", "bagage_a_importer.json")

# ── Déjà en base ──
PEKIN, TOKYO, CHINE = "lieu:pekin", "lieu:tokyo", "lieu:chine_du_nord"
VILLARD, BROKKR, PUINE = "pnj:villard_de_honnecourt", L.BROKKR, "pnj:ivaldi_le_puine"
LION, SOUPE = "lieu:au_lion_d_or", "lieu:la_derniere_soupe_de_skipakrok"
FRANCE = "lieu:france"
RESERVE = ["item:Hampe_de_cornouiller", "item:Rondin_de_If", "item:Bloc_de_buis"]
# Pièces de bois sans tag de matière en base : désignées par leur id (`artisans_legende.travaille`).
BOIS_NOMMES = [
	"item:Baguette_houx", "item:Baguette_ouvragee", "item:Baton_a_deux_bouts", "item:Baton_bois_vivant",
	"item:Baton_canalisateur", "item:Baton_cornu", "item:Baton_de_combat", "item:Baton_de_seidr",
	"item:Boomerang_de_chasse", "item:Cabillot", "item:Canne_ferree", "item:Casse_tete_polynesien",
	"item:Gourdin", "item:Jo", "item:Macuahuitl", "item:Massue", "item:Massue_du_geant_du_mont_saint_michel",
	"item:Atlatl", "item:Daikyu", "item:Rame_du_nocher", "item:Rungu", "item:Seidstafr",
	"item:Guiterne", "item:Harpe", "item:Luth", "item:Psalterion", "item:Rebec", "item:Vielle_a_roue",
	"item:Vielle_de_maitre", "item:Viole_d_archet", "item:flute",
]
REQUIS = ([PEKIN, TOKYO, CHINE, VILLARD, BROKKR, PUINE, LION, SOUPE, FRANCE] + RESERVE + BOIS_NOMMES
		  + [m["item"] for m in L.MATIERES_LIVRE])

# ── Neufs ──
Q_POIRE, Q_SUIT = "quete:la_plus_petite_poire", "quete:ce_qui_suit"
VERGER, MAISON = "lieu:le_verger_du_pays_de_lu", "lieu:la_maison_des_mille_mecanismes"
RONG, LU_BAN, YUN = "pnj:rong_du_verger", "pnj:lu_ban", "pnj:dame_yun"
ODILE, HALVARD = "pnj:odile_du_lion_d_or", "pnj:halvard_le_charpentier"
BRANCHE, GABARIT = "item:Branche_de_poirier_savant", "item:gabarit_de_dame_yun"
FERRURES, MONTEES, CROQUIS = "item:ferrures_du_bagage", "item:ferrures_montees_du_bagage", "item:croquis_du_bagage"
ESPECE = montures.ESPECE_BAGAGE
LIVRE = "ouvrage_mes_vacances_par_un_etranger"

IMG = {VERGER: "le_verger_du_pays_de_lu01.webp", MAISON: "la_maison_des_mille_mecanismes01.webp"}
IMG_ESPECE = "bagage_transparent.webp"
PORTRAITS = {
	RONG: "rong_enfant_humain_m_pays_de_lu01.webp", LU_BAN: "lu_ban_humain_m_pays_de_lu01.webp",
	YUN: "dame_yun_humaine_f_pays_de_lu01.webp", ODILE: "servante_humaine_f_lion_d_or_lutecia01.webp",
	HALVARD: "calfat_ogre_m_nidaros01.webp",
}

# Portes de Pékin : [case de Pékin, case de la Chine du Nord], autour de la case (59, 20) du géoréférencement.
PORTES_PEKIN = {"nord": ([50, 3], [59, 19]), "sud": ([44, 45], [59, 21]),
				"est": ([85, 27], [60, 20]), "ouest": ([2, 30], [58, 20])}
SEUIL_PEKIN, SEUIL_TOKYO = [65, 27], [30, 14]
POS_VERGER = [60, 27]


def et(*conditions):
	"""ET de conditions portant des clés distinctes (une clé écrasée rouvrirait un choix en silence)."""
	out = {}
	for c in conditions:
		if set(out) & set(c):
			raise ValueError(f"clés en double : {set(out) & set(c)}")
		out.update(copy.deepcopy(c))
	return out


def non_reussie(q):
	return {"quete_reussie": {"id": q, "attendu": False}}


# ---------------------------------------------------------------------------------------------
# Le pays de Lu
# ---------------------------------------------------------------------------------------------

def rong():
	q = Q_POIRE
	n = {
		"accueil": noeud(
			"Un enfant est assis au pied du plus vieux poirier, un plateau sur les genoux. Dessus, des poires, rangées de "
			"la plus grosse à la plus petite. Il n'en a mangé aucune.",
			choix("plateau", "« Lu Ban m'envoie. Pour une branche. »", "plateau", condition=et(pendant(q), {"don_recu": False})),
			choix("porte", "« Et maintenant ? »", "porte", condition=et(pendant(q), {"don_recu": True})),
			choix("apres", "« Il vous en reste ? »", "apres", condition=apres(q)),
			choix("poires", "« Elles sont à vous, ces poires ? »", "poires"),
			choix("fin", "(Le laisser à son plateau.)", "fin")),
		"poires": noeud(
			"« À la maison. On est sept, et moi l'avant-dernier. » Il remet une poire dans l'alignement. « On me demande "
			"toujours laquelle je prends. Après, on me regarde. »",
			choix("retour", "Revenir.", "accueil")),
		"plateau": noeud(
			"Il lève le plateau à deux mains. « Alors choisissez. » Au-dessus de vous, les feuilles se sont tues. Il n'y a "
			"pourtant pas eu de vent.",
			choix("grosse", "Prendre la plus grosse.", "grosse"),
			choix("belle", "Prendre la plus belle.", "belle"),
			choix("petite", "Prendre la plus petite.", "petite"),
			choix("fin", "(Ne rien prendre.)", "fin")),
		"grosse": noeud(
			"Elle est farineuse. Rien ne bouge dans l'arbre. L'enfant reprend le trognon et remet une poire à la place, tout "
			"aussi grosse. « Presque tout le monde la prend. »",
			choix("encore", "Regarder encore le plateau.", "plateau"),
			choix("fin", "(S'éloigner.)", "fin")),
		"belle": noeud(
			"Rouge d'un côté, dorée de l'autre. Elle a un ver. L'arbre ne dit rien. C'est un silence très poli. « Le ver "
			"aussi l'avait choisie », dit l'enfant.",
			choix("encore", "Regarder encore le plateau.", "plateau"),
			choix("fin", "(S'éloigner.)", "fin")),
		"petite": noeud(
			"Elle tient dans le creux de la main, un peu verte. L'enfant ne sourit pas encore. « Pourquoi celle-là ? »",
			choix("faim", "« Je n'avais pas très faim. »", "faim"),
			choix("piege", "« Parce que c'est la bonne réponse. »", "piege"),
			choix("reste", "« Il en restera une grosse pour quelqu'un d'autre. »",
				  condition=et(pendant(q), {"don_recu": False}), action={"service": "don"})),
		"faim": noeud(
			"Il hoche la tête, déçu. « Alors ce n'est pas choisir. » Il reprend la poire et la repose au bout du rang.",
			choix("encore", "Regarder encore le plateau.", "plateau"),
			choix("fin", "(S'éloigner.)", "fin")),
		"piege": noeud(
			"Une poire tombe de l'arbre et vous manque de peu. L'enfant la ramasse. « Il n'aime pas qu'on réponde à sa place. »",
			choix("encore", "Regarder encore le plateau.", "plateau"),
			choix("fin", "(S'éloigner.)", "fin")),
		"branche": noeud(
			"Un craquement, sans hâte. Une branche se détache et se pose à vos pieds, debout, appuyée contre votre jambe. "
			"« Il a réfléchi », dit l'enfant. Il a l'air content pour elle. « La porte est au fond du verger. »",
			choix("fin", "(Ramasser la branche.)", "fin")),
		"trop_charge": noeud(
			"La branche commence à pencher, puis se redresse. « Vous n'avez plus de mains », remarque l'enfant.",
			choix("fin", "(S'alléger d'abord.)", "fin")),
		"porte": noeud(
			"« Maintenant, vous la portez là-bas. » Il montre le fond du verger. « Pas la tête en bas. Elle boude. »",
			choix("retour", "Revenir.", "accueil")),
		"apres": noeud(
			"« La plus petite. » Il vous la tend sans regarder le plateau. « Je l'avais mise de côté. Pour voir si vous "
			"reviendriez. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(RONG, "Rong", "humain", "L'avant-dernier de sept enfants. Il garde les poires du verger, et les compte peu.",
		PORTRAITS[RONG], n, services={"don": {
			"item": BRANCHE, "quantite": 1, "cout_cuivre": 0, "unique": True,
			"noeuds": {"fait": "branche", "sans_fonds": "branche", "trop_charge": "trop_charge"}}})


def lu_ban():
	q = Q_POIRE
	n = {
		"accueil": noeud(
			"Un homme aux manches relevées pose une équerre sur une planche, regarde, et enlève un copeau que vous ne voyiez "
			"pas. Au-dessus de lui, un oiseau de bois tourne en rond, au bout de fils que personne ne tire.",
			choix("demande", "« On salue votre nom, chez les charpentiers. »", "propose",
				  condition=et(avant(q), {"apport_offert": True})),
			choix("rappel", "« La branche… »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("branche", "Poser la branche de poirier sur l'établi.", "branche", condition={"apport_possible": True}),
			choix("travail", "« Que travaillez-vous ? »", "travail", condition=apres(q)),
			choix("coffre", "« Il est parti avec moi. Le coffre. »", "coffre", condition=apres(Q_SUIT)),
			choix("oiseau", "« Et cet oiseau ? »", "oiseau"),
			choix("fin", "(Le laisser à son équerre.)", "fin")),
		"oiseau": noeud(
			"« Il devait voler trois jours. » Il ne lève pas la tête. « C'était il y a longtemps. Je ne lui ai jamais dit "
			"qu'il pouvait s'arrêter. »",
			choix("retour", "Revenir.", "accueil")),
		"propose": noeud(
			"« Ils saluent l'équerre. C'est elle qui a raison. » Il la repose. « Avant d'ouvrir une caisse d'outils pour "
			"quelqu'un, je lui demande une branche. Une seule, du vieux poirier, dehors. On ne la coupe pas. »",
			choix("comment", "« On fait comment, alors ? »", "comment"),
			choix("accepte", "« Je vous la rapporte. »", condition={"apport_offert": True},
				  action={"service": "apport", "op": "accepter"}),
			choix("retour", "« Une autre fois. »", "accueil")),
		"comment": noeud(
			"« Il la donne. Ou non. » Un copeau tombe. « Il y a un enfant, dessous, avec un plateau. Ne lui demandez pas la "
			"réponse. Il la connaît, il serait gêné. »",
			choix("retour", "Revenir à l'établi.", "propose")),
		"accepte": noeud(
			"Il a déjà repris sa planche. « Et n'apportez pas de scie. Il en a vu une, une fois. »",
			choix("fin", "(Sortir dans le verger.)", "fin")),
		"rappel": noeud(
			"« Dehors. Le plus vieux. » Il souffle sur le bois. « S'il se tait, recommencez. Il n'est pas rancunier. Pas pour "
			"des poires. »",
			choix("retour", "Revenir.", "accueil")),
		"branche": noeud(
			"Il ne la touche pas. Il attend. La branche roule sur l'établi, s'arrête, et se tourne de son côté. « Bien, dit-il "
			"à voix basse. Bien. » Vous n'êtes pas sûr qu'il vous parle à vous.",
			choix("laisser", "La lui laisser.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("retour", "La reprendre.", "accueil")),
		"remis": noeud(
			"« Du poirier savant. Ça réfléchit. J'en ferai une planche quand il sera d'accord. » Pour la première fois, il "
			"vous regarde. « Ce que vous avez en bois, je peux le reprendre. » Derrière la cloison, une voix de femme : « Et "
			"demande donc si ça marche ! »",
			choix("fin", "(Regarder du côté de la cloison.)", "fin")),
		"travail": noeud(
			"« Tout ce qui a été un arbre. Un arc, une arbalète, une hampe, un bouclier, un bâton, un luth. » Il désigne le "
			"bout de l'établi. « Vous posez la pièce, ce que vous voulez y voir entrer, et une offrande au moins aussi rare "
			"que la pièce. Je la mets au poirier. Il aime qu'on pense à lui. »",
			choix("metal", "« Et le fer ? »", "metal"),
			choix("retour", "Revenir.", "accueil")),
		"metal": noeud(
			"« Il y a des gens pour ça. Dans le froid. » Il cherche un mot aimable. « Ils sont précis. »",
			choix("retour", "Revenir.", "accueil")),
		"coffre": noeud(
			"« J'ai coupé, j'ai ajusté, j'ai poli. Il est passé devant moi comme devant une chaise. » Il pose l'équerre bien "
			"droite. « C'est du bon travail. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(LU_BAN, "Lu Ban", "humain",
		"Maître charpentier du pays de Lu. Les gens de métier disent son nom avant de poser l'équerre.",
		PORTRAITS[LU_BAN], n, vocation="artisan", services={"apport": {
			"offre": {
				"id": q, "titre": "La plus petite poire",
				"description": "Lu Ban n'ouvre pas ses outils à n'importe qui. Il veut une branche du plus vieux poirier de son "
							   "verger, et elle ne se coupe pas : l'arbre la donne, ou se tait. Un enfant, dessous, tient un "
							   "plateau de poires.",
				"item": BRANCHE, "quantite": 1, "unique": True, "rang": "B", "recompenses": {"xp": 200, "cuivre": 0}},
			"noeuds": {"accepte": "accepte", "remis": "remis", "partiel": "rappel"}}})


def dame_yun():
	q = Q_SUIT
	n = {
		"accueil": noeud(
			"Une femme aux doigts tachés de laque ouvre un parapluie de papier huilé, le referme, l'ouvre encore. Elle écoute "
			"le bruit de la dernière baleine. « Lui, il coupe. Moi, je ferme. »",
			choix("marche", "« Vous demandiez si ça marche. »", "propose",
				  condition=et(pas_commencee(Q_POIRE), {"apport_offert": True})),
			choix("rappel", "« Les ferrures… »", "rappel", condition={"apport_en_cours": True, "apport_possible": False}),
			choix("gabarit", "« Je n'ai plus votre gabarit. »",
				  condition=et(pendant(q), {"don_recu": False, "apport_possible": False}), action={"service": "don"}),
			choix("ferrures", "Lui montrer les ferrures montées.", "ferrures", condition={"apport_possible": True}),
			choix("apres", "« Il va bien. »", "apres", condition=apres(q)),
			choix("parapluie", "« C'est vous qui les faites ? »", "parapluie"),
			choix("fin", "(La laisser à ses baleines.)", "fin")),
		"parapluie": noeud(
			"« Il avait bâti un abri tous les dix pas, sur la route, pour que je ne me mouille pas. J'ai fait un abri qui "
			"vient avec moi. » Le parapluie se ferme d'un claquement sec. « Il a été trois jours sans dîner. »",
			choix("retour", "Revenir.", "accueil")),
		"propose": noeud(
			"« Un coffre. Tout le monde sait faire un coffre. Mais on le pose, et il reste où on l'a posé. » Elle montre une "
			"planche de poirier, contre le mur. La planche s'est rapprochée. « Le bois est prêt. Il ne lui manque que de quoi "
			"tenir sa langue. »",
			choix("quoi", "« Des ferrures ? »", "quoi"),
			choix("retour", "« Je repasserai. »", "accueil")),
		"quoi": noeud(
			"« Le laiton, chez les deux nains qui ne savent pas marier ce que les autres marient, eux si. Les charnières, chez "
			"les trois frères au navire qui se plie : un couvercle qui s'ouvre plus loin que son bord, ils ont ça. » Elle "
			"compte sur les baleines. « Dans cet ordre. Et qu'ils ne se croisent pas. »",
			choix("accepte", "« Je m'en charge. »", condition={"apport_offert": True},
				  action={"service": "apport", "op": "accepter"}),
			choix("retour", "« C'est loin. Je repasserai. »", "accueil")),
		"accepte": noeud(
			"Elle découpe un papier huilé en quatre coups de lame, sans mesurer. Des coins, une serrure, deux charnières. "
			"« Le gabarit. S'ils discutent, montrez-leur le trou de la serrure. Ils adorent discuter d'un trou. »",
			choix("gabarit", "Prendre le gabarit.", condition=et(pendant(q), {"don_recu": False}), action={"service": "don"}),
			choix("fin", "(Le laisser là pour l'instant.)", "fin")),
		"gabarit": noeud(
			"« Plié en quatre, jamais en trois. » Le papier garde le pli tout seul.",
			choix("fin", "(Ranger le gabarit.)", "fin")),
		"trop_charge": noeud(
			"« C'est du papier. » Elle regarde votre sac avec pitié. « Vous voyez bien qu'il vous faut un coffre. »",
			choix("fin", "(S'alléger d'abord.)", "fin")),
		"rappel": noeud(
			"« Les nains d'abord, sous leur volcan. Puis les frères, derrière leur glace. Le gabarit contre le laiton, le "
			"laiton contre les charnières. » La planche a encore changé de mur. « Dépêchez-vous un peu. Il s'ennuie. »",
			choix("retour", "Revenir.", "accueil")),
		"ferrures": noeud(
			"Elle ouvre une charnière et la referme douze fois. À la treizième, elle ne la rend plus. « Mon mari travaille "
			"porte fermée. Il a horreur qu'on lui dise où est l'équerre. Vous attendez avec moi ? »",
			choix("attendre", "Attendre devant la porte.", "porte"),
			choix("retour", "« Pas encore. »", "accueil")),
		"porte": noeud(
			"On entend scier. On entend raboter, longtemps. Un silence. Quelqu'un dit « non » d'une voix calme, puis « non » "
			"encore. Et puis quelque chose trottine. Dame Yun referme son parapluie. « Un coffre, ça ne trottine pas », "
			"dit-elle, très satisfaite.",
			choix("ouvrir", "Ouvrir la porte.", condition={"apport_possible": True},
				  action={"service": "apport", "op": "remettre"}),
			choix("retour", "« Une minute. »", "accueil")),
		"remis": noeud(
			"Un coffre cerclé de laiton fait le tour de la pièce sur des centaines de petites jambes. Il passe devant Lu Ban "
			"sans ralentir. Il s'arrête devant vous. Il attend. Vous faites un pas de côté ; lui aussi. Le couvercle se "
			"soulève d'un doigt : du linge propre, plié, qui sent la lavande. Il n'y avait pas de linge dans la planche.",
			choix("nom", "« Il a un nom ? »", "nom"),
			choix("fin", "(Avancer, pour voir.)", "fin")),
		"nom": noeud(
			"« Il y a des lettres près de la serrure. Trois. Je ne les ai pas gravées. Lui non plus. » Dame Yun suit du doigt "
			"un G, un N, un U. « Tant qu'on les répète, paraît-il, quelqu'un n'est pas tout à fait parti. » Elle retire sa main "
			"avant le couvercle. « Appelez-le le Bagage. Il a l'air de s'y attendre. »",
			choix("fin", "(Se mettre en route. Écouter ce qui suit.)", "fin")),
		"apres": noeud(
			"« Il a mangé mon mètre, avant de partir. » Elle ouvre un parapluie neuf. « S'il se ferme, laissez-le. Une porte "
			"fermée, ça réfléchit. Il revient toujours. Demandez-leur, à ceux qui ont essayé de le perdre. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(YUN, "Dame Yun", "humain", "Elle fait des parapluies, et tout ce qui doit fermer juste. Lu Ban est son mari.",
		PORTRAITS[YUN], n, vocation="artisan", services={
			"apport": {
				"offre": {
					"id": q, "titre": "Ce qui suit",
					"description": "Dame Yun veut fermer un coffre que personne n'aura à porter. Montrez son gabarit à Brokkr, sous le "
								   "Krafla, qui battra les ferrures ; portez les ferrures au puîné des fils d'Ivaldi, au-dessus de "
								   "Nidaros, qui posera les charnières ; rapportez le tout au pays de Lu. Les deux maisons n'ouvrent "
								   "qu'à ceux qui ont passé leur épreuve.",
					"item": MONTEES, "quantite": 1, "unique": True, "rang": "B",
					"recompenses": {"xp": 500, "cuivre": 0, "compagnon": ESPECE}},
				"noeuds": {"accepte": "accepte", "remis": "remis", "partiel": "rappel"}},
			"don": {"item": GABARIT, "quantite": 1, "cout_cuivre": 0, "unique": True,
					"noeuds": {"fait": "gabarit", "sans_fonds": "gabarit", "trop_charge": "trop_charge"}}})


def pas_commencee(prerequis):
	"""« Ce qui suit » s'ouvre une fois `prerequis` réussie, et se tait dès qu'elle est prise ou faite."""
	return {"quete_active": {"id": Q_SUIT, "attendu": False},
			"quete_reussie": [{"id": prerequis}, {"id": Q_SUIT, "attendu": False}]}


# ---------------------------------------------------------------------------------------------
# PNJ relus : Brokkr, le puîné d'Ivaldi, Villard
# ---------------------------------------------------------------------------------------------

def _enrichir(doc, noeuds, ajouts, services):
	"""PNJ RELU : nos nœuds et nos choix en plus. Un service déjà tenu par un autre contenu ⇒ refus."""
	doc = copy.deepcopy(sans_rev(doc))
	doc["dialogue"]["noeuds"].update(noeuds)
	for nid, nouveaux in ajouts.items():
		if nid not in doc["dialogue"]["noeuds"]:
			sys.exit(f"ERREUR : {doc['_id']} n'a plus de nœud « {nid} »")
		V.ajouter_choix(doc, nid, nouveaux)
	for cle, service in services.items():
		present = (doc.get("services") or {}).get(cle)
		if present and present != service:
			sys.exit(f"ERREUR : {doc['_id']} a déjà un service « {cle} »")
		doc.setdefault("services", {})[cle] = service
	return doc


def _echange(item, trophee, fait, sans_trophee, trop_charge):
	"""Troc par le service `vente` : un objet contre un autre, sans prix."""
	return {"vente": {"articles": [{"item": item, "cout_cuivre": 0, "trophee": trophee}],
					  "noeuds": {"fait": fait, "sans_fonds": sans_trophee, "trop_charge": trop_charge,
								 "sans_trophee": sans_trophee}}}


def brokkr(doc):
	troc = {"service": "vente", "op": "acheter", "item": FERRURES}
	epreuve = {"quete_active": {"id": Q_SUIT}, "quete_reussie": {"id": L.Q_SOUFFLET}}
	n = {
		"coffre_non": noeud(
			"Il ne regarde même pas le papier. « Le soufflet d'abord. Après, on parle de coffres. »",
			choix("retour", "Revenir.", "accueil")),
		"coffre": noeud(
			"Il prend le gabarit entre deux doigts noirs. Le soufflet ne s'arrête pas. « Du laiton. Pour un coffre. » Il "
			"tourne le papier. « Et pourquoi la serrure s'ouvre du dedans ? »",
			choix("donner", "Lui laisser le gabarit.", condition=copy.deepcopy(epreuve), action=dict(troc)),
			choix("retour", "« Je réfléchis encore. »", "accueil")),
		"coffre_fait": noeud(
			"Sindri a frappé toute la nuit sans poser une question ; c'est mauvais signe. Huit coins, deux bandes, une serrure "
			"qui a l'air d'avoir un avis. « Et les charnières ? Ne me dites pas. » Le soufflet monte. « Qu'est-ce qu'ils vous "
			"ont demandé, en échange ? À nous, vous pouvez le dire. »",
			choix("fin", "« Rien encore. »", "fin")),
		"coffre_sans": noeud(
			"« Avec quelles mesures ? » Il attend. « La dame au parapluie découpe ça dans du papier. Retournez la voir. »",
			choix("fin", "(Retourner chercher le gabarit.)", "fin")),
		"coffre_charge": noeud(
			"« Du laiton, ça se porte. Vous, vous débordez déjà. » Il garde les ferrures sur l'enclume.",
			choix("fin", "(S'alléger d'abord.)", "fin")),
	}
	entrees = [
		choix("coffre_non", "« Une dame Yun m'envoie, pour des ferrures. »", "coffre_non", condition={
			"quete_active": {"id": Q_SUIT}, "quete_reussie": {"id": L.Q_SOUFFLET, "attendu": False}}),
		choix("coffre", "« Une dame Yun m'envoie, pour des ferrures. »", "coffre", condition=copy.deepcopy(epreuve))]
	return _enrichir(doc, n, {"accueil": entrees},
					 _echange(FERRURES, GABARIT, "coffre_fait", "coffre_sans", "coffre_charge"))


def puine(doc):
	troc = {"service": "vente", "op": "acheter", "item": MONTEES}
	verdicts = {"ivaldi": L.Q_POUR_IVALDI, "freres": L.Q_POUR_LES_FRERES}
	en_cours = lambda q: {"quete_active": {"id": Q_SUIT}, "quete_reussie": {"id": q}}  # noqa: E731
	n = {
		"charnieres_non": noeud(
			"« Des charnières. » Il regarde ses frères. « Il y a d'abord un procès, ici. Personne n'ouvre rien tant qu'il n'est "
			"pas jugé. »",
			choix("retour", "Revenir.", "accueil")),
		"charnieres": noeud(
			"« Un couvercle qui s'ouvre plus loin que son bord. » Il plie un coin du navire, le déplie. « Oui. On a ça. » Puis, "
			"plus bas : « C'est leur laiton, n'est-ce pas ? Montrez. Ils ont fait les angles comment ? »",
			*[choix(f"donner_{v}", "Lui confier les ferrures.", condition=en_cours(q), action=dict(troc))
			  for v, q in verdicts.items()],
			choix("retour", "« Pas encore. »", "accueil")),
		"charnieres_faites": noeud(
			"Il coud le laiton. Il n'y a pas d'autre mot. Quand il ouvre la charnière, on voit un peu trop loin derrière. « Ne "
			"mettez pas la main là. » Il vous rend le tout, enveloppé. « Qu'est-ce qu'ils vous ont demandé, les deux autres ? "
			"Non. Si. Non. »",
			choix("fin", "« Des mesures. »", "fin")),
		"charnieres_sans": noeud(
			"« Des charnières sur quoi ? » Il tend une main vide, poliment. « Il faut le laiton d'abord. Le leur. Oui. Je sais. »",
			choix("fin", "(Aller chercher les ferrures.)", "fin")),
		"charnieres_charge": noeud(
			"Il regarde vos sangles, en homme du métier. « Vous allez craquer à gauche. Posez quelque chose. »",
			choix("fin", "(S'alléger d'abord.)", "fin")),
	}
	libelle = "« Il me faudrait des charnières. »"
	entrees = [choix(f"charnieres_{v}", libelle, "charnieres", condition=en_cours(q)) for v, q in verdicts.items()]
	entrees.append(choix("charnieres_non", libelle, "charnieres_non", condition={
		"quete_active": {"id": Q_SUIT}, "quete_reussie": [{"id": q, "attendu": False} for q in verdicts.values()]}))
	return _enrichir(doc, n, {"accueil": entrees},
					 _echange(MONTEES, FERRURES, "charnieres_faites", "charnieres_sans", "charnieres_charge"))


def villard(doc):
	entree = lambda: choix("bagage", "« Et un coffre qui marcherait tout seul ? »", "bagage_01",  # noqa: E731
						   condition=non_reussie(Q_SUIT))
	d_ou = lambda: choix("d_ou", "« D'où vient-il ? »", "bagage_04")  # noqa: E731
	pas_vue = et(apres(Q_SUIT), {"don_recu": False})
	n = {
		"bagage_01": noeud(
			"Le compas s'arrête au milieu du cercle. « Qui vous a parlé de lui ? » Villard regarde par-dessus son épaule, puis "
			"ouvre son carnet à la dernière page. Un coffre, dessiné vingt fois. Dessous, des jambes. Des centaines de petites "
			"jambes. « Le Bagage. »",
			choix("existe", "« Il existe ? »", "bagage_02")),
		"bagage_02": noeud(
			"« Du poirier savant. Un bois qui réfléchit. Ou qui boude, ça dépend du conteur. Il suit son maître partout, il "
			"garde ce qu'on lui confie, et il mange ce qui l'agace. » Il tapote une de ses besaces. « Rien de vivant dans mes "
			"sacs, je vous l'ai dit. Lui, c'est le sac qui est vivant. »",
			choix("voir", "« Vous aimeriez le voir. »", "bagage_03"), d_ou()),
		"bagage_03": noeud(
			"Il pose la main à plat sur le dessin, à la place du couvercle. « Le voir. Compter les jambes. Le toucher, là. "
			"Prendre une mesure, une seule, avec ce compas. » La main reste où elle est. « S'il veut bien. »",
			d_ou()),
		"bagage_04": noeud(
			"« Un aubergiste jurait l'avoir servi. Enfin, son maître. Un étranger à quatre yeux, qui payait en or et trouvait "
			"tout pittoresque, même l'incendie. Un mage courait devant, avec le mot écrit sur son chapeau. Mal écrit. » Villard "
			"referme le carnet. « Le coffre venait d'Orient. Au pays de Lu, les charpentiers saluent leur équerre en disant un "
			"nom. Lu Ban. Si vous y allez… » Il ne finit pas sa phrase.",
			choix("fin", "« Si j'y vais, je vous raconterai. »", "fin")),
		"bagage_retour_01": noeud(
			"Le compas tombe. Villard ne le ramasse pas. Le Bagage s'est planté au milieu de la Cour, couvercle clos. Le nain "
			"s'agenouille, tend la main, s'arrête à un doigt du bois. Le couvercle s'entrouvre. Il y a des dents. Villard ne "
			"recule pas. Le Bagage avance d'un pas. De beaucoup de pas.",
			choix("laisser", "(Laisser faire.)", "bagage_retour_02")),
		"bagage_retour_02": noeud(
			"La paume se pose. Personne ne parle, sous les arches. Puis Villard mesure. « Trois pieds. » Il recommence. "
			"« Quatre. » Il recommence encore, et ses épaules se mettent à trembler. Il rit. Il referme le carnet sans avoir "
			"noté un chiffre. « Mon compas ? » Le Bagage mâche.",
			choix("relever", "L'aider à se relever.", condition=copy.deepcopy(pas_vue), action={"service": "don"})),
		"bagage_croquis": noeud(
			"Il arrache la dernière page du carnet et vous la met dans la main. « Prenez-le, celui-là est raté. Ils sont tous "
			"ratés. J'en ai dessiné vingt et je n'avais jamais mis les bonnes jambes. » Il s'essuie les yeux avec sa manche. "
			"« Elles sont beaucoup mieux que ça. »",
			choix("fin", "(Ranger le croquis.)", "fin")),
		"bagage_charge": noeud(
			"Il arrache la dernière page de son carnet, vous la tend, et voit vos bras. « Une feuille, tout de même. » Il la "
			"garde pour vous.",
			choix("fin", "(S'alléger d'abord.)", "fin")),
		"bagage_retour_03": noeud(
			"Le compas est sur l'établi, astiqué, posé sur un mouchoir plié qui sent la lavande. Villard n'y a pas touché. « Il "
			"n'était pas à moi, ce mouchoir. »",
			choix("retour", "Revenir à l'établi.", "etabli")),
	}
	retours = [
		choix("bagage_retour", "S'écarter, pour qu'il voie ce qui vous suit.", "bagage_retour_01", condition=copy.deepcopy(pas_vue)),
		choix("bagage_compas", "« Votre compas est revenu ? »", "bagage_retour_03",
			  condition=et(apres(Q_SUIT), {"don_recu": True}))]
	return _enrichir(doc, n, {"legendes": [entree()], "art_02": [entree()], "etabli": retours}, {"don": {
		"item": CROQUIS, "quantite": 1, "cout_cuivre": 0, "une_fois": True,
		"noeuds": {"fait": "bagage_croquis", "sans_fonds": "bagage_croquis", "trop_charge": "bagage_charge"}}})


# ---------------------------------------------------------------------------------------------
# Les rumeurs — chacune un morceau, aucune ne dit tout
# ---------------------------------------------------------------------------------------------

def odile():
	n = {
		"accueil": noeud(
			"Une servante compte des chopes à voix haute, perd le compte, et recommence sans s'énerver. À son poignet, une "
			"vieille marque en demi-cercle, bien régulière.",
			choix("marque", "« Un chien ? »", "marque"),
			choix("fin", "(La laisser compter.)", "fin")),
		"marque": noeud(
			"« Un coffre. » Elle attend que vous ayez fini de sourire. « J'ai voulu le pousser pour balayer dessous. On ne m'y "
			"reprendra pas. Il a rendu le balai le lendemain. Propre. »",
			choix("a_qui", "« À qui était-il ? »", "a_qui"),
			choix("retour", "Revenir.", "accueil")),
		"a_qui": noeud(
			"« Un petit monsieur, avec deux yeux de verre par-dessus les siens. Il payait en or, il ne savait pas que c'en "
			"était. Il voulait voir une vraie bagarre. On lui en a fait une. » Elle reprend ses chopes. « Il a demandé si on "
			"faisait la même le jeudi. »",
			choix("venait", "« D'où venait-il ? »", "venait"),
			choix("retour", "Revenir.", "accueil")),
		"venait": noeud(
			"« De l'autre bout. L'Orient. Il disait que chez lui, un arbre n'a pas d'avis sur tout, sauf un. » Elle hausse les "
			"épaules. « Un fruitier, je crois. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(ODILE, "Odile", "humain", "Servante au Lion d'Or, à Lutècia, depuis plus longtemps que les tables.",
					 PORTRAITS[ODILE], n)


def halvard():
	n = {
		"accueil": noeud(
			"Un ogre aux mains fendues par le sel a posé une équerre à côté de sa soupe. Avant de prendre la cuillère, il la "
			"touche du doigt et marmonne deux mots.",
			choix("equerre", "« Vous lui parlez ? »", "equerre"),
			choix("fin", "(Le laisser manger.)", "fin")),
		"equerre": noeud(
			"« On salue. Je l'ai appris d'un calfat qui l'avait appris sur une jonque. On dit le nom du maître, et la planche "
			"ne fend pas. » Il réfléchit. « Elle fend moins. »",
			choix("nom", "« Quel nom ? »", "nom"),
			choix("retour", "Revenir.", "accueil")),
		"nom": noeud(
			"« Lu Ban. » Il le dit très bas. « Le calfat disait qu'il reprend encore. N'importe quoi, tant que c'est du bois : un "
			"arc, une hampe, un bouclier. Mais qu'il faut d'abord plaire à un poirier. » Il vide son bol. « J'ai ri, moi aussi. »",
			choix("ou", "« Et où est-il ? »", "ou"),
			choix("retour", "Revenir.", "accueil")),
		"ou": noeud(
			"« Au pays de Lu. Après Pékin, on descend vers une grande montagne. Le calfat n'en savait pas plus. Il avait le mal "
			"de terre. »",
			choix("retour", "Revenir.", "accueil")),
	}
	return V.pnj_doc(HALVARD, "Halvard", "ogre", "Charpentier de marine à Nidaros. Il salue son équerre avant de manger.",
					 PORTRAITS[HALVARD], n, vocation="artisan")


def livre():
	"""Hors des récits historiques, comme « Le Manche trop court » ; recette portée par la France."""
	return [
		{"_id": f"item:{LIVRE}", "type": "item", "nom": "« Ce que j'ai fait de mes vacances »", "icon": "📒",
		 "description": "« Jour un. Les habitants sont charmants. Un homme m'a montré son couteau, de très près. Jour deux. "
						"L'auberge a brûlé, avec beaucoup de caractère. J'ai fait des images. Mon guide court devant ; c'est une "
						"coutume, je crois. Jour cinq. Trois personnes ont voulu porter mon Bagage. On ne les a pas revues. Je "
						"n'ai jamais eu de coffre plus serviable : il est en poirier savant, c'est du bois de chez nous, et l'on "
						"ne le coupe pas, on le lui demande. Jour neuf. J'ai retrouvé dans mes chemises un soulier qui n'est pas "
						"à moi. Je conseille vivement la région. » — Copié à Lutècia. L'original a des traces de dents.",
		 "rarete": "peu_commun", "categorie": "livre", "sous_categorie": "ouvrage", "slots": [], "tags": [], "poids": 0.6},
		{"_id": f"recette:{LIVRE}", "type": "recette", "lieu_categorie": "scriptorium", "objet_final": LIVRE,
		 "quantite_produite": 1, "matieres_premieres": copy.deepcopy(L.MATIERES_LIVRE), "lieu_portee": [FRANCE]},
	]


# ---------------------------------------------------------------------------------------------
# Objets, espèce, lieux, liens
# ---------------------------------------------------------------------------------------------

def _objet(id_, nom, icon, poids, description, rarete="rare", tags=("quete", "bagage")):
	return {"_id": id_, "type": "item", "nom": nom, "sous_categorie": "", "icon": icon, "description": description,
			"rarete": rarete, "categorie": "document", "slots": [], "poids": poids, "tags": list(tags)}


def objets():
	return [
		_objet(BRANCHE, "Branche de poirier savant", "🌿", 1,
			   "Le bois est tiède. Posée quelque part, elle n'y est plus tout à fait quand on revient. On ne la coupe pas : "
			   "l'arbre la donne, quand il a fini de réfléchir.", "legendaire"),
		_objet(GABARIT, "Gabarit de dame Yun", "📐", 0.1,
			   "Un papier huilé découpé sans mesurer : huit coins, une serrure, deux charnières. Le trou de la serrure est "
			   "percé de l'intérieur."),
		_objet(FERRURES, "Ferrures de laiton", "🔩", 4,
			   "Battues sous le Krafla. Huit coins, deux bandes, une serrure. Elles ne tintent pas quand on les pose ; elles "
			   "attendent."),
		_objet(MONTEES, "Ferrures montées", "🗝️", 4.5,
			   "Le laiton de Brokkr et Sindri, les charnières des fils d'Ivaldi. Ouvertes, elles laissent voir un peu trop "
			   "loin derrière. Les deux maisons ont demandé ce que l'autre en disait."),
		_objet(CROQUIS, "Un croquis raté du Bagage", "📜", 0.1,
			   "Un coffre dessiné au compas par Villard de Honnecourt. Sous le coffre, des centaines de petites jambes, toutes "
			   "fausses. Dans la marge, rayé trois fois : « S'il veut bien. »", tags=("souvenir", "bagage")),
	]


def espece():
	"""Le compagnon : une bête de somme que personne ne vend. Capacité FIXE (`charge_fixe_kg`)."""
	fixe = lambda n: {"min": n, "max": n}  # noqa: E731
	return {"_id": ESPECE, "type": "espece", "nom": "Le Bagage", "jeton": {"taille": "1x1", "forme": "rectangle"},
			"genre": "m", "nom_propre": True, "image": IMG_ESPECE,
			"description": "Un coffre en poirier savant cerclé de laiton, porté par des centaines de petites jambes. Sous le "
						   "couvercle, une tortue de marqueterie nage, quatre éléphants debout sur la carapace, un disque posé "
						   "sur leur dos. Près de la serrure, trois lettres : GNU. On y trouve du linge propre, plié, qui sent "
						   "la lavande ; on ne trouve jamais qui l'a repassé. Il suit. Il revient. Il a des dents.",
			"base_attributes": {"V": fixe(6), "F": fixe(60), "R": fixe(80), "Ag": fixe(30), "Vol": fixe(90), "Int": fixe(20),
								"Cha": fixe(0), "Ch": fixe(40)},
			"tags": ["compagnon", "unique"], "proprietes": {"charge_fixe_kg": 2500}, "animation": "animation:son_bete_01"}


def present(pid, nom, description):
	return V.entree_pnj(pid, nom, PORTRAITS[pid], description, [])


def verger():
	return {"_id": VERGER, "type": "lieu", "label": "Le verger du pays de Lu", "image": IMG[VERGER],
			"categorie": "chemin", "lieu_parent": CHINE,
			"texte": "Des poiriers en rangs, au pied d'une grande montagne. Les rangs ne sont pas tout à fait ceux d'hier. Au "
					 "fond, une porte ronde, et derrière la porte un bruit de rabot.",
			"tags": ["exterieur", "rural", "verger"],
			"pnj": [present(RONG, "Rong", "Un enfant assis sous le plus vieux poirier, un plateau de poires sur les genoux.")]}


def maison():
	return {"_id": MAISON, "type": "lieu", "label": "La Maison des Mille Mécanismes", "image": IMG[MAISON],
			"categorie": "monument", "lieu_parent": VERGER,
			"texte": "Pas un clou. Les poutres se tiennent par la main. Des tiroirs s'ouvrent quand on approche, pour voir, et se "
					 "referment. Un oiseau de bois tourne sous le plafond.",
			"tags": ["interieur", "sur_mesure", "ouvert_nuit"],
			"artisan_legende": {
				"familles": ["arc", "arbalete", "bouclier", "hast"] + list(BOIS_NOMMES), "quete": Q_POIRE,
				"metier": "grand_arsenal", "reserve": list(RESERVE), "sujet": "Celui dont on salue l'équerre",
				"rumeurs": {
					"rumeur": "Les charpentiers saluent leur équerre en disant un nom. Il paraît que l'homme travaille encore.",
					"region": "Il est en Orient, au pays de Lu, passé Pékin, au pied d'une grande montagne. Il reprend tout ce qui "
							  "est en bois.",
					"exact": "La Maison des Mille Mécanismes, au fond d'un verger de poiriers du pays de Lu, au sud-est de Pékin. "
							 "Il vous demandera une branche. Ne prenez pas la plus grosse poire."}},
			"pnj": [present(LU_BAN, "Lu Ban", "Un charpentier aux manches relevées, une équerre à la main."),
					present(YUN, "Dame Yun", "Une femme aux doigts tachés de laque, qui ouvre et ferme un parapluie.")]}


def liens():
	noms = {"nord": "du nord", "sud": "du sud", "est": "de l'est", "ouest": "de l'ouest"}
	portes = [G.lien(CHINE, pays, "Pékin — par " + noms[c].replace("du ", "le ").replace("de ", ""), PEKIN,
					 "Prendre la route " + noms[c], pos_b=cite, slug=f"chine_du_nord_to_pekin_{c}")
			  for c, (cite, pays) in PORTES_PEKIN.items()]
	return portes + [
		G.lien(TOKYO, SEUIL_TOKYO, "Franchir le seuil vers Pékin", PEKIN, "Franchir le seuil vers Tokyo", pos_b=SEUIL_PEKIN,
			   type_="portail", slug="tokyo_to_pekin"),
		G.lien(CHINE, POS_VERGER, "Entrer dans le verger de poiriers", VERGER, "Reprendre la route du pays de Lu"),
		G.lien(VERGER, [0, 0], "Pousser la porte ronde, au fond", MAISON, "Ressortir dans le verger"),
	]


# ---------------------------------------------------------------------------------------------
# Assemblage et contrôles
# ---------------------------------------------------------------------------------------------

def generer(par_id):
	for requis in REQUIS:
		if requis not in par_id:
			sys.exit(f"ERREUR : {requis} absent du dump")
	relus = [brokkr(par_id[BROKKR]), puine(par_id[PUINE]), villard(par_id[VILLARD]),
			 L.avec_compagnon(par_id[LION], present(ODILE, "Odile", "Une servante qui compte ses chopes à voix haute.")),
			 L.avec_compagnon(par_id[SOUPE], present(HALVARD, "Halvard", "Un ogre qui a posé une équerre à côté de sa soupe."))]
	neufs = [rong(), lu_ban(), dame_yun(), odile(), halvard(), verger(), maison(), espece()] + objets() + livre() + liens()
	return relus + G.garder_grilles_de_la_base(G.garder_portes_de_la_base(neufs, par_id), par_id)


def controler_lot(docs, par_id):
	tous = {**par_id, **{d["_id"]: d for d in docs}}
	fautes = []
	depart = next(n["pos"] for n in tous["link:guilde_aventurier_exterieur01_to_pekin"]["nodes"] if n["lieu"] == PEKIN)
	arrivee = next(n["pos"] for n in tous["link:mongolie_to_chine_du_nord_01"]["nodes"] if n["lieu"] == CHINE)
	guilde = next(n["pos"] for n in tous["link:guilde_aventurier_exterieur01_to_tokyo"]["nodes"] if n["lieu"] == TOKYO)
	for lieu, origine in ((PEKIN, depart), (CHINE, arrivee), (TOKYO, guilde)):
		atteintes = L.joignables(tous[lieu], origine)
		fautes += [f"{d['_id']} : {n['pos']} hors d'atteinte dans {lieu}" for d in docs if d.get("type") == "connection"
				   for n in d["nodes"] if n["lieu"] == lieu and tuple(n["pos"]) not in atteintes]
	bloc = artisans_legende.bloc(tous[MAISON])
	fautes += [f"{i} n'est pas façonnable par Lu Ban" for i in BOIS_NOMMES if not artisans_legende.travaille(bloc, tous[i])]
	offres = {o["id"] for d in tous.values() if d.get("type") == "pnj" for s in (d.get("services") or {}).values()
			  for o in [s.get("offre"), *[x.get("offre") for x in s.get("offres") or []]] if o}
	texte = json.dumps([d for d in docs if d.get("type") == "pnj"], ensure_ascii=False)
	fautes += [f"{q} n'est l'offre de personne" for q in (Q_POIRE, Q_SUIT, L.Q_SOUFFLET, L.Q_POUR_IVALDI, L.Q_POUR_LES_FRERES)
			   if q not in offres or q not in texte]
	return fautes


def images_manquantes(docs):
	"""Images pas encore faites : le lot s'importe, l'écran montrera un cadre vide."""
	dossier = {"lieu": "towns", "pnj": "pnj", "espece": "monsters"}
	attendues = {(dossier[d["type"]], d.get("image") or d.get("portrait")) for d in docs
				 if d["_id"] in (VERGER, MAISON, ESPECE, *PORTRAITS)}
	return sorted(f"{a}/{b}" for a, b in attendues
				  if not os.path.exists(os.path.join(RACINE, "templates", "resources", a, b)))


def main(argv):
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = V.controler(docs, par_id) + controler_lot(docs, par_id)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	if images_manquantes(docs):
		print("⚠️ images à faire :", ", ".join(images_manquantes(docs)))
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
