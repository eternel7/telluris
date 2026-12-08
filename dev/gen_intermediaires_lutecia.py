# Intermédiaires d'influence de Lutècia — delta seul (demande du 06/12/2026).
#
# Premier lot du système d'interactions d'influence (docs/conception_interactions_influence.md § 8) : un PNJ
# intermédiaire par siège du conseil, plus la pègre. Ici, leur PRÉSENCE et un dialogue de présentation ; les
# offres d'influence viendront avec le moteur.
#   Prévôt       → Étienne Boileau, clerc        → lieu NEUF lieu:maison_aux_piliers (place de Grève)
#   Guilde       → Éléonore de Vaugirard         (existante, rien à importer)
#   Templiers    → Florian Bouzereau             (existant, rien à importer)
#   Paladins     → Thibaut de Clichy, chancelier → lieu:montmartre (relu, présence ajoutée)
#   Architectes  → Pierre de Montreuil, greffier → lieu:la_cour_des_arches (relu, présence ajoutée)
#   Marchands    → Perrenelle Marcel, facteur    → lieu:la_maison_de_negoce_de_la_greve (relu, présence ajoutée
#                                                   APRÈS le tenancier : pnj[0] reste le négociant)
#   Pègre        → Ragot, archisuppôt            → lieu NEUF lieu:cour_des_miracles ; le Grand Coësre n'apparaît jamais
# Images : dev/gen_images_influence_lutecia.py. Noms des intermédiaires : propositions (séance de Lutècia).
# Cases des deux portes dans la grille de Lutècia : proposées (libres, sans porte voisine), à recaler dans l'éditeur.
#
#   python dev/gen_intermediaires_lutecia.py [dump]  →  jsons/intermediaires_lutecia_a_importer.json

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


V = _charger("gen_vestiges_premier_passage")
choix, noeud, sans_rev = V.choix, V.noeud, V.sans_rev

SORTIE = os.path.join(RACINE, "jsons", "intermediaires_lutecia_a_importer.json")
LUTECIA = "lieu:lutecia"

MAISON = "lieu:maison_aux_piliers"
COUR = "lieu:cour_des_miracles"
MONTMARTRE = "lieu:montmartre"
ARCHES = "lieu:la_cour_des_arches"
GREVE = "lieu:la_maison_de_negoce_de_la_greve"
RELUS = (MONTMARTRE, ARCHES, GREVE)

BOILEAU = "pnj:etienne_boileau"
MARCEL = "pnj:perrenelle_marcel"
CLICHY = "pnj:thibaut_de_clichy"
MONTREUIL = "pnj:pierre_de_montreuil"
RAGOT = "pnj:ragot_archisuppot"

# Cases des portes dans la grille de Lutècia (valeur 1 comme toutes les portes, aucune porte dans le 3×3).
POS_MAISON = [46, 24]  # quai de la rive droite, face à Notre-Dame : la place de Grève (Auteur, 08/12)
POS_COUR = [48, 13]    # au nord des Grandes Halles (48, 17) — validé (Auteur, 08/12)

PORTRAITS = {
	BOILEAU: "clerc_hobbit_m_maison_aux_piliers01.webp",
	MARCEL: "facteur_ogre_f_hanse_de_l_eau01.webp",
	CLICHY: "chancelier_nain_m_montmartre01.webp",
	MONTREUIL: "greffier_elfe_m_cour_des_arches01.webp",
	RAGOT: "archisuppot_humain_m_cour_des_miracles01.webp",
}
IMAGE_MAISON = "maison_aux_piliers_lutecia01.webp"
IMAGES_COUR = ["cour_des_miracles_lutecia01.webp", "cour_des_miracles_lutecia02.webp"]

PARTIR = "« Je repasserai. »"


def _pnj(id_, nom, race, vocation, description, noeuds):
	return {"_id": id_, "type": "pnj", "nom": nom, "race": race, "vocation": vocation,
			"portrait": PORTRAITS[id_], "description": description,
			"dialogue": {"noeud_depart": "accueil", "noeuds": noeuds}}


def _retour(texte, *autres):
	"""Nœud de réponse : on revient à l'accueil ou on s'en va."""
	return noeud(texte, *autres, choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin"))


# Quêtes réelles de Lutècia, lues comme MÉMOIRE des PNJ (relation individuelle, telluris-scenarios § Récurrence) :
# une réplique qui suppose un acte passé se conditionne sur lui ; sans lui, la réplique ne s'affiche pas.
Q_JUMIEGES = "quete:escorte_aelis_abbaye_de_jumieges"
Q_MU = "quete:partir_pour_mu"
Q_SAINT_DENIS = "quete:escorte_montmartre_route_de_saint_denis"
QUETES_CITEES = (Q_JUMIEGES, Q_MU, Q_SAINT_DENIS)


def offres_ecrites(par_id):
	"""Ids des offres écrites des PNJ du dump (`services.<x>.offre` ou `.offres[].offre`) : une condition qui
	nomme une quête absente serait fausse pour toujours, sans symptôme (fail-closed)."""
	ids = set()
	for d in par_id.values():
		if d.get("type") != "pnj":
			continue
		for service in (d.get("services") or {}).values():
			if not isinstance(service, dict):
				continue
			for o in [service.get("offre")] + [e.get("offre") for e in service.get("offres") or [] if isinstance(e, dict)]:
				if isinstance(o, dict) and o.get("id"):
					ids.add(o["id"])
	return ids


def _rang(rang):
	return {"rang_min": {"cite": LUTECIA, "rang": rang}}


def _faite(quete):
	return {"quete_reussie": {"id": quete}}


# Le conflit des cristaux jaunes (fiche politique de Lutècia) : chaque intermédiaire en donne SA lecture, jamais
# la même (témoins qui varient) — la Hanse veut les vendre, les Architectes les ménager, les Paladins des moyens
# pour les convois, le clerc compte les voix, la pègre colporte une rumeur que rien ne confirme.


def boileau():
	return _pnj(BOILEAU, "Étienne Boileau", "hobbit", "lettre",
				"Clerc de la prévôté, à la Maison aux Piliers. Un hobbit fluet en robe noire, des besicles de corne "
				"au bout du nez, l'index taché d'encre. Il tient le registre des métiers de Lutècia, et quelques "
				"autres choses qu'il ne nomme pas.", {
		"accueil": noeud(
			"Un hobbit en robe noire lève les yeux de son registre, trempe sa plume et attend. Derrière lui, sur "
			"les bancs de chêne, trois solliciteurs n'ont pas bougé depuis votre entrée. « Nom, cité, objet de la "
			"visite. Dans cet ordre. »",
			choix("connu", "« Mon nom est-il déjà dans ce registre ? »", "connu", condition=_rang("B")),
			choix("prevot", "« Je voudrais voir le prévôt. »", "prevot"),
			choix("conseil", "« Qui siège ici ? »", "conseil"),
			choix("cristaux", "« On se dispute les cristaux jaunes, à ce qu'on dit. »", "cristaux"),
			choix("partir", PARTIR, "fin")),
		"connu": _retour(
			"Il tourne trois pages sans chercher, pose le doigt sur une ligne. « Le Grand Relais a votre nom à un "
			"rang qui fait parler. Les Halles disent que vous payez comptant. » Il lève les yeux par-dessus ses "
			"besicles. « Ici, personne n'a encore rien dit. Ça viendra, dans un sens ou dans l'autre. »"),
		"prevot": noeud(
			"Il pose la plume. « Tout le monde voudrait voir le prévôt. » Il tourne une page couverte de noms ; "
			"plusieurs sont barrés d'un trait net. « Le prévôt reçoit ceux dont le conseil parle. Le conseil parle "
			"de ceux qui lui ont rendu service. Revenez quand on parlera de vous. »",
			choix("attente", "« Et en attendant ? »", "attente"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"attente": _retour(
			"« En attendant, je note. » Il écrit votre nom sans rien vous demander de plus, et souffle sur l'encre. "
			"« Ce qu'on fait pour la ville, ce qu'on fait contre elle. On passe d'une colonne à l'autre plus vite "
			"qu'on ne croit. »"),
		"conseil": noeud(
			"« Cinq sièges. » Il les compte sur ses doigts tachés d'encre. « La Guilde, les Architectes, les "
			"Templiers de Notre-Dame, les Paladins de Montmartre, la Hanse de l'eau. Le prévôt préside, et "
			"départage quand ils sont deux contre deux et que le cinquième boude. » Il ne sourit pas. « Ça "
			"arrive. »",
			choix("boude", "« Qui boude, d'habitude ? »", "boude"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"boude": _retour(
			"La plume s'arrête au-dessus de l'encrier. « Un clerc qui répond à cette question ne reste pas "
			"clerc longtemps. » Il la trempe. « Demandez à la Hanse qui elle n'invite pas à dîner. »"),
		"cristaux": noeud(
			"« On se les dispute en séance, oui. » Il ouvre le registre à la fin, où les pages n'ont pas de "
			"colonnes. « Je ne dis pas qui a raison. Je note qui a voté quoi, et ce qu'on lui a promis la veille. "
			"La deuxième colonne est toujours plus longue que la première. »",
			choix("promis", "« Et qui promet quoi ? »", "promis"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"promis": _retour(
			"Il referme le registre d'un coup sec, sans claquer. « Ça, c'est la page qu'on ne lit pas aux "
			"solliciteurs. » Il désigne les bancs d'un mouvement du menton. Aucun des trois n'a levé la tête."),
	})


def marcel():
	return _pnj(MARCEL, "Perrenelle Marcel", "ogre", "marchand",
				"Facteur de la Hanse de l'eau, la compagnie des bateliers et des négociants du fleuve, qui parle "
				"pour les marchands au conseil de Lutècia. Une ogresse en drap bleu sombre, une nef d'argent à "
				"l'épaule, des tailles de bois entaillées à la ceinture.", {
		"accueil": noeud(
			"Une ogresse en drap bleu entaille une taille de bois au couteau, compte les entailles du pouce, puis "
			"vous regarde. « Vous vendez, vous achetez, ou vous venez pour la Hanse ? Le comptoir, c'est à côté. "
			"Moi, c'est le fleuve. »",
			choix("bateliers", "« On vous a parlé de moi ? »", "bateliers", condition=_rang("B")),
			choix("hanse", "« Qu'est-ce que la Hanse ? »", "hanse"),
			choix("siege", "« Vous siégez au conseil ? »", "siege"),
			choix("cristaux", "« Et les cristaux jaunes ? »", "cristaux"),
			choix("partir", PARTIR, "fin")),
		"bateliers": _retour(
			"Elle décroche une taille de sa ceinture, la tourne vers la lumière. Les entailles sont fraîches. "
			"« Les bateliers. Ils disent qu'avec vous, une cargaison arrive entière ou n'arrive pas, mais qu'on "
			"sait toujours pourquoi. » Elle raccroche la taille. « C'est plus rare que l'honnêteté. »"),
		"hanse": _retour(
			"« Les bateliers, les négociants du fleuve, et ceux qui leur prêtent. » Elle tapote la petite nef "
			"d'argent à son épaule. « Tout ce qui entre à Lutècia par l'eau passe sous nos yeux : le grain de la "
			"Beauce, le vin, la pierre. Le conseil nous garde un siège parce que, sans nous, il a faim au bout "
			"d'une semaine. »"),
		"siege": noeud(
			"« Pas moi. Le maître de la Hanse. » Elle hausse ses larges épaules. « Moi, je compte, je fais savoir, "
			"et je me souviens de qui a payé à l'heure. » Elle glisse la taille à sa ceinture, à côté de cinq "
			"autres. « Ça finit toujours par peser plus lourd qu'un siège. »",
			choix("tailles", "« Cinq tailles. Cinq comptes ? »", "tailles"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"tailles": _retour(
			"Elle pose la main dessus, à plat. « Cinq sièges. » Un silence. Dehors, un débardeur jure en laissant "
			"tomber un tonneau sur la grève. « Chacun nous doit quelque chose. Certains le savent. »"),
		"cristaux": _retour(
			"Elle cesse de compter. « Les Templiers les rationnent, la Guilde en réclame pour ses rangs A, et nous, "
			"on voudrait seulement qu'ils se vendent comme le reste, au poids et au grand jour. » Elle reprend son "
			"couteau. « Tant qu'on les cache, d'autres les vendent dans le noir. Le jour où le conseil votera "
			"là-dessus, la Hanse se souviendra de ses amis. »"),
	})


def clichy():
	return _pnj(CLICHY, "Thibaut de Clichy", "nain", "paladin",
				"Chancelier du commandeur des Paladins de Montmartre. Un nain à la barbe grise tressée en deux "
				"nattes cerclées de fer, tunique ivoire sur cotte de mailles. Il garde le sceau du commandeur "
				"quand celui-ci est sur les routes, c'est-à-dire presque toujours.", {
		"accueil": noeud(
			"Un nain en tunique ivoire roule une carte, la noue d'un cordon, la pose sur une pile d'autres. Par la "
			"fenêtre, une baliste pointe vers un ciel vide. « Le commandeur est sur les routes, comme d'habitude. "
			"Je tiens son sceau en attendant. »",
			choix("saint_denis", "« J'ai mené le convoi de Saint-Denis avec Bouchard. »", "saint_denis",
				  condition=_faite(Q_SAINT_DENIS)),
			choix("role", "« Que faites-vous ici ? »", "role"),
			choix("conseil", "« Et le conseil de la ville ? »", "conseil"),
			choix("cristaux", "« Les cristaux jaunes passent par vos routes ? »", "cristaux"),
			choix("partir", PARTIR, "fin")),
		"saint_denis": _retour(
			"Il défait le cordon d'une carte, la déroule, pose le pouce sur un coude de la route du nord. Une "
			"croix fraîche à l'encre y est tracée. « Le coude. Bouchard a fait son rapport. » Il roule la carte. "
			"« Je l'ai porté au conseil. Ils ont voté une palissade. » Il ne dit pas si elle a été bâtie."),
		"role": _retour(
			"« Je compte les relais qui tiennent et ceux qui ne tiennent plus. » Il tapote la pile de cartes. "
			"« Chaque convoi que nous escortons revient avec la liste de ce qui manque : une palissade, un puits, "
			"trois hommes. Je la porte au conseil. Le conseil la lit, en général. »"),
		"conseil": noeud(
			"« Nous y siégeons. Nous y votons peu. » Il gratte sa barbe tressée. « Les routes ne sont à personne : "
			"ni à Lutècia, ni à une autre cité. Alors quand la ville veut quelque chose de nous, elle demande. Et "
			"quand nous voulons quelque chose d'elle… » Il désigne les cartes empilées. « … nous attendons. »",
			choix("sceau", "« Et ce sceau ? »", "sceau"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"sceau": _retour(
			"Il soulève le disque de bronze au bout de sa chaînette et le laisse retomber contre la tunique. « Il "
			"ouvre les relais, les écuries, les portes des monastères-relais. Il ferme aussi quelques bouches. » "
			"Il ne précise pas lesquelles."),
		"cristaux": _retour(
			"« Ceux d'Auxerre, oui. Mine, entrepôt, route, porte du sud-est. » Il suit le trajet du doigt sur une carte "
			"sans la regarder. « Chaque convoi coûte trois paladins pendant dix jours. Le conseil se dispute le prix "
			"des cristaux ; personne ne parle de celui de l'escorte. » Il laisse retomber sa main. « Qu'ils les "
			"rationnent ou qu'ils les vendent, je veux seulement qu'on paie la route. »"),
	})


def montreuil():
	return _pnj(MONTREUIL, "Pierre de Montreuil", "elfe", "lettre",
				"Greffier de la Cour des Arches. Un elfe aux longs cheveux noirs noués sur la nuque, robe d'atelier "
				"gris ardoise tachée d'encre et de poussière de pierre. C'est lui qui porte au conseil de Lutècia "
				"les avis de l'Institut des Architectes.", {
		"accueil": noeud(
			"Un elfe en robe grise mesure au compas un plan de voûte, reporte la mesure, fronce les sourcils, "
			"recommence. « Si vous cherchez Maître Villard, il est à sa table. Si vous cherchez l'Institut, vous y "
			"êtes. Si vous cherchez le conseil, c'est moi qui y porte nos avis. »",
			choix("mu", "« J'ai accompagné Aélis jusqu'à Mu. »", "mu", condition=_faite(Q_MU)),
			choix("jumieges", "« Vous avez lu les mesures de Jumièges ? »", "jumieges", condition=_faite(Q_JUMIEGES)),
			choix("avis", "« Quels avis ? »", "avis"),
			choix("cristaux", "« Que pensent les Architectes des cristaux jaunes ? »", "cristaux"),
			choix("partir", PARTIR, "fin")),
		"mu": _retour(
			"Le compas s'immobilise. « On me l'a dit. » Il reporte une mesure, très soigneusement, à côté de celle "
			"qu'il avait déjà prise. « J'ai demandé trois fois à parachever ma formation là-bas. Trois fois, on m'a "
			"répondu que les archives avaient besoin de moi. » Il souffle sur la poussière du plan. « Elles en ont "
			"besoin, c'est vrai. »"),
		"jumieges": _retour(
			"« Lues, recopiées, archivées. » Il tire un rouleau d'un casier sans chercher. « Elles ne s'accordent "
			"avec aucun portail que nous connaissons. Aélis y voit une porte ancienne. Maître Villard, une mauvaise "
			"lecture. » Il remet le rouleau à sa place. « Je les ai rangées entre les deux. »"),
		"avis": noeud(
			"« Sur les portails, surtout. » Il referme le compas d'un geste sec. « Le conseil vote sur des choses "
			"qu'il ne comprend pas. On les lui explique. Il vote quand même autre chose. » Il roule le plan. « Mon "
			"travail, c'est que la deuxième partie arrive moins souvent. »",
			choix("batir", "« Vous bâtissez, aussi ? »", "batir"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"batir": _retour(
			"« Je dessine, je vérifie, j'archive. » D'un mouvement du menton, il montre les plans épinglés aux "
			"piliers. « On a beaucoup bâti dans cette ville, et presque rien de ce qui compte n'a été bâti par "
			"nous. » Il n'en dit pas davantage."),
		"cristaux": _retour(
			"« Que Notre-Dame est l'œuvre d'un des frères, et que personne ici ne saurait la refaire. » Il ne lève "
			"pas les yeux. « La Hanse voudrait que le portail serve davantage, les Templiers qu'il serve moins, et "
			"nous qu'il serve longtemps. Chaque cristal brûlé pour un passage de confort, c'est un cristal qui "
			"manquera le jour où l'ancrage faiblira. » Un trait de plume. « S'il faiblit un jour. Nous n'en savons "
			"rien. »"),
	})


def ragot():
	return _pnj(RAGOT, "Ragot", "humain", "lettre",
				"Archisuppôt de la Cour des Miracles : un ancien écolier de la Montagne, maigre, à qui manquent deux "
				"dents, qui enseigne l'argot aux gueux et reçoit les étrangers. Au-dessus de lui, le Grand Coësre, "
				"que personne ne nomme.", {
		"accueil": noeud(
			"Assis sur un tonneau, un homme maigre défait un bandage qui ne cachait rien et le roule avec soin. Ses "
			"yeux descendent jusqu'à votre bourse, s'y arrêtent, remontent. « Tiens. Quelqu'un qui n'est pas d'ici "
			"et qui entre quand même. Tu cherches ton chemin, ou tu cherches quelque chose ? »",
			choix("broche", "« Pourquoi tout le monde regarde ma carte de guilde ? »", "broche", condition=_rang("A")),
			choix("coesre", "« Qui commande ici ? »", "coesre"),
			choix("ecole", "« Vous enseignez quoi ? »", "ecole"),
			choix("miracles", "« Ces infirmes… »", "miracles"),
			choix("cristaux", "« On vend des cristaux jaunes, par ici ? »", "cristaux"),
			choix("partir", "« Je ne fais que passer. »", "passer")),
		"broche": _retour(
			"« Du mythril. » Il siffle entre ses dents qui manquent. « Ici, on n'en voit qu'une fois l'an, et "
			"jamais au cou de quelqu'un qui marche tout seul. » Derrière vous, deux cagoux cessent de parler. "
			"« Garde-la sous ta chemise. Pas pour nous. Pour ceux qui passent la nuit à la Grève. »"),
		"coesre": _retour(
			"Il rit sans bruit. « Personne, si on te demande. » Il se penche. « Le Grand Coësre. Tu ne le verras "
			"pas. Moi, je l'ai vu trois fois, et les trois fois ce n'était pas le même. » Il se redresse. « Les "
			"cagoux font la loi dans la cour, les archisuppôts font l'école. Moi, je fais l'école. »"),
		"ecole": noeud(
			"« L'argot, pardi. » Il compte sur ses doigts : « le jobelin, le narquois, le blesche. Qui parle comme "
			"nous passe partout où nous passons. Qui ne parle pas… » Il désigne la ruelle tordue, derrière vous. "
			"« … retrouve rarement la sortie du premier coup. » Il lisse sa robe rapiécée. « J'étais écolier sur la "
			"Montagne. On m'y a appris le latin. Ici, l'argot rapporte davantage. »",
			choix("clerc", "« Et en ville, qui parle l'argot ? »", "clerc"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"clerc": _retour(
			"« Plus de monde que tu ne crois. » Il tire un fil de son bandage, le casse. « Le petit clerc de la "
			"Maison aux Piliers, par exemple. Il tient deux registres, à ce qu'on raconte. Un pour le conseil, et un "
			"qu'il ne montre à personne. » Il hausse les épaules. « Ou bien c'est un cagou qui l'a inventé pour se "
			"rendre intéressant. Ici, on invente beaucoup. »"),
		"miracles": _retour(
			"Près du feu, un aveugle compte ses pièces une à une à la lueur des braises ; un estropié se lève, "
			"étire son dos, accroche sa béquille à un clou. Ragot hausse les épaules. « Les miracles. Tous les "
			"soirs. » Il sourit de toutes les dents qui lui restent. « Le jour, la ville paie pour ne pas les voir. "
			"Le soir, ils lui rendent ses yeux et ses jambes. Personne ne se plaint. »"),
		"cristaux": _retour(
			"Il regarde à droite, puis à gauche, puis éclate de rire. « Des jaunes ? Ici ? » Il baisse la voix. "
			"« Il en remonte des catacombes plus que les Templiers n'en comptent, à ce qu'on dit. Et pas tous "
			"par l'Enclos. » Il reprend son bandage. « Moi, j'en ai jamais vu un. Mais je "
			"connais trois cagoux qui jurent en avoir tenu. Ça fait trois histoires, et pas une qui se ressemble. »"),
		"passer": noeud(
			"« C'est ce qu'ils disent tous. » Il reprend son bandage là où il l'avait laissé.",
			choix("partir", PARTIR, "fin")),
	})


def _presence(id_, nom, description):
	return {"character": id_, "nom": nom, "portrait": PORTRAITS[id_], "probabilite": 1, "description": description}


P_BOILEAU = _presence(BOILEAU, "Étienne Boileau",
					  "Un hobbit en robe noire derrière un haut pupitre, un registre ouvert sous la main.")
P_MARCEL = _presence(MARCEL, "Perrenelle Marcel",
					 "Une ogresse en drap bleu, près de la porte ouverte sur le fleuve, qui entaille une taille de bois.")
P_CLICHY = _presence(CLICHY, "Thibaut de Clichy",
					 "Un nain en tunique ivoire penché sur une table couverte de cartes de routes.")
P_MONTREUIL = _presence(MONTREUIL, "Pierre de Montreuil",
						"Un elfe en robe grise qui mesure un plan de voûte au compas, sous les arcades.")
P_RAGOT = _presence(RAGOT, "Ragot",
					"Un homme maigre assis sur un tonneau, qui défait un bandage sans plaie dessous.")


def maison_aux_piliers():
	return {"_id": MAISON, "type": "lieu", "label": "La Maison aux Piliers", "image": IMAGE_MAISON,
			"categorie": "hotel_de_ville", "lieu_parent": LUTECIA, "pnj": [P_BOILEAU]}


def cour_des_miracles():
	return {"_id": COUR, "type": "lieu", "label": "La Cour des Miracles", "image": IMAGES_COUR[0],
			"images": list(IMAGES_COUR), "categorie": "cour_des_miracles", "lieu_parent": LUTECIA, "pnj": [P_RAGOT]}


def _lien(id_, lieu, pos, type_):
	return {"_id": id_, "type": "connection",
			"nodes": [{"lieu": LUTECIA, "pos": list(pos)}, {"lieu": lieu, "pos": [0, 0]}],
			"metadata": {"type": type_, "status": "ouvert"}}


def avec_presence(doc, presence):
	"""Ajoute (ou remplace) la présence d'un PNJ à la FIN de la liste du lieu relu : pnj[0] ne change pas."""
	doc["pnj"] = [p for p in doc.get("pnj") or [] if p.get("character") != presence["character"]] + [dict(presence)]
	return doc


def generer(par_id):
	manquants = [i for i in RELUS + (LUTECIA,) if i not in par_id]
	offres = offres_ecrites(par_id)
	manquants += [q for q in QUETES_CITEES if q not in offres]
	if manquants:
		sys.exit("ERREUR : absents du dump : " + ", ".join(manquants))
	return [
		maison_aux_piliers(), cour_des_miracles(),
		_lien("link:maison_aux_piliers_to_lutecia", MAISON, POS_MAISON, "hotel_de_ville"),
		_lien("link:cour_des_miracles_to_lutecia", COUR, POS_COUR, "cour_des_miracles"),
		boileau(), marcel(), clichy(), montreuil(), ragot(),
		avec_presence(sans_rev(par_id[MONTMARTRE]), P_CLICHY),
		avec_presence(sans_rev(par_id[ARCHES]), P_MONTREUIL),
		avec_presence(sans_rev(par_id[GREVE]), P_MARCEL),
	]


def controler(docs, par_id):
	fautes = V.controler(docs, par_id)
	for id_, nom in PORTRAITS.items():
		if not os.path.exists(os.path.join(RACINE, "templates", "resources", "pnj", nom)):
			fautes.append(f"{id_} : portrait absent ({nom})")
	for nom in [IMAGE_MAISON] + IMAGES_COUR:
		if not os.path.exists(os.path.join(RACINE, "templates", "resources", "towns", nom)):
			fautes.append(f"image de lieu absente ({nom})")
	cells = par_id[LUTECIA].get("cells") or []
	for pos in (POS_MAISON, POS_COUR):
		x, y = pos
		if not (0 <= y < len(cells) and 0 <= x < len(cells[y])) or cells[y][x] != 1:
			fautes.append(f"case {pos} de Lutècia hors grille ou non praticable")
	for d in docs:
		if d.get("type") == "lieu" and d["_id"] in RELUS:
			avant = par_id[d["_id"]].get("pnj") or []
			if avant and d["pnj"][0] != avant[0]:
				fautes.append(f"{d['_id']} : pnj[0] modifié")
	return fautes


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	collisions = [d["_id"] for d in docs if d["_id"] in par_id and d["_id"] not in RELUS]
	if collisions:
		print("⚠️ ids déjà présents au dump (écrasés par l'import) :", ", ".join(collisions))
	fautes = controler(docs, par_id)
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
