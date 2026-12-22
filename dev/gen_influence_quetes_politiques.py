# Quêtes politiques par donneur d'ordre : chasse, escorte, secours et énigme dans les offres d'influence.
#
# Conception : docs/conception_interactions_influence.md § 3 (catalogue par personnalité). Moteur :
# utils/influence.py (`MECANIQUES`). AJOUTE des offres aux 32 personnalités déjà en jeu (Lutècia, Auxerre,
# Reykjavik, Mu) : le doc est RELU du dump, seul `influence.offres` reçoit les offres d'ici, à la suite.
#
#   Donneur d'ordre                 Mécaniques ajoutées
#   Dirigeant, échevins, assemblée  escorte (émissaire, collecteur, témoin), énigme (acte, comptes), chasse
#   Guilde                          secours (disparus écrits à Auxerre, où aucun lieu de péril n'est ouvert), chasse
#   Templiers                       chasse (ce qui est sorti du portail)
#   Paladins                        escorte (pèlerins, blessés), chasse sur les routes
#   Architectes                     énigme (voûte, arche, vasque), escorte d'un technicien
#   Marchands                       chasse (le convoi disparu), escorte d'un commis
#   Temple, hof                     escorte (qui veille, qui pleure, qui revient)
#   Garde (Ulfheðnar)               chasse, secours
#   Pègre                           escorte de quelqu'un que la cité cherche ; la chasse aux charbonniers
#
# Choix au rendu (§ 4) : sept visites « connu » à Lutècia (PREUVES), une par membre du conseil et la pègre, et les
# huit visites et énigmes « connu » déjà écrites ailleurs reçoivent leur bloc `rendus` (RENDUS).
#
# Faveurs (§ 5) : chaque personnalité reçoit `influence.faveurs` (FAVEURS), ouvertes à un interlocuteur. Remise à
# qui tient les prix d'une cité, renseignement à qui a des yeux, laissez-passer aux seuls maîtres de Guilde, pour leur
# bureau : aucune autre porte gardée des quatre cités n'est ouverte ainsi, elles tiennent à une quête ou à la trame.
#
# Règles tenues : Mu n'a pas de Guilde, donc aucun secours ; une offre « connu » a un perdant ; à Mu elle suit la
# confiance d'Ana ; récompenses = XP et cuivre seuls ; une personne escortée ne sait pas se battre, sauf les
# deux disparus de la Guilde d'Auxerre.
# Grade d'une bête ÉCRIT (`profil`) : ni l'Islande ni Mu n'ont de grades dans leurs zones.
#
# ⚠️ Les quatre `gen_influence_<cité>.py` réécrivent la liste d'offres ENTIÈRE : les rejouer après l'import de ce
# lot retirerait ces offres ; rejouer alors ce générateur sur le dump suivant.
#
#   python dev/gen_influence_quetes_politiques.py [dump]  →  jsons/influence_quetes_politiques_a_importer.json

import copy
import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from utils import influence, secours, zones  # noqa: E402


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


V = _charger("gen_vestiges_premier_passage")
IL = _charger("gen_influence_lutecia")
offre, sans_rev = IL.offre, V.sans_rev

SORTIE = os.path.join(RACINE, "jsons", "influence_quetes_politiques_a_importer.json")
IMAGES = os.path.join(RACINE, "templates", "resources", "characters")
MU = "lieu:mu"
SENSIBLE_MU = [{"quete_reussie": "quete:confiance_qui_se_merite"}]
INCONNU, CONNU = "inconnu", "connu"


def rec(xp, cuivre):
	return {"xp": xp, "cuivre": cuivre}


def perd(pid, impacts):
	return {"personnalite": pid, "impacts": impacts}


def chasse(espece, lieu, profil="profil:veteran"):
	return {"type": "chasse", "cible": espece, "lieu": lieu, "profil": profil}


def enigme(id_):
	return {"type": "enigme", "cible": id_}


def escorte(destination, *proteges, rencontre=None, zones_rencontre=None):
	o = {"type": "escorte", "destination": destination, "proteges": list(proteges)}
	if rencontre:
		o["rencontre"] = {"lieu": rencontre, **({"zones": zones_rencontre} if zones_rencontre else {})}
	return o


SECOURS = {"type": "secours"}


def personne(prenom, nom, race, sex, image, description):
	return {"prenom": prenom, "nom": nom, "race": race, "sex": sex, "image": image, "description": description}


# ── Énigmes (déductions, une par donneur) ────────────────────────────────────────

def _deduction(id_, nom, lieu, texte, indices, conclusions, solution, reussite, commentaires):
	bonne, essentiels = solution
	return {
		"_id": id_, "type": "enigme", "nom": nom, "famille": "deduction", "lieux": [lieu], "texte": texte,
		"elements": {"indices": [{"id": i, "label": l, "fait": f} for i, l, f in indices],
					 "conclusions": [{"id": i, "label": l} for i, l in conclusions]},
		"solution": {"conclusion": bonne, "indices": list(essentiels), "seuil": 2},
		"reussite": reussite,
		"echec": "Quelque chose ne tient pas. Reprenez ce que vous avez vu.",
		"conditions": [{"quete_active": {"types": ["enigme"], "cible": id_}}],
		"commentaires": [{"quand": q, "qui": {"vocation": v}, "texte": t} for q, v, t in commentaires],
		"bouton": True,
	}


DEUX_ACTES = "enigme:les_deux_actes_du_petit_pont"
VOUTE = "enigme:la_voute_d_essai"
CAISSES = "enigme:les_deux_comptes_de_l_entrepot"
FISSURE = "enigme:la_fissure_de_l_assise"
SENTENCE = "enigme:la_sentence_recopiee"
VASQUE = "enigme:la_vasque_qui_palit"

ENIGMES = [
	_deduction(
		DEUX_ACTES, "Les deux actes du Petit-Pont", "lieu:le_grand_scriptorium_de_la_cite",
		"Deux actes, une seule maison. Le premier la donne à l'aîné, le second à la cadette. Même date, même nom au bas "
		"de la page. Un copiste les a posés côte à côte sur un pupitre, et il est retourné à ses plumes.",
		[("parchemin", "Le grain des deux parchemins",
		  "Celui de l'aîné est jauni sur les bords. Celui de la cadette aussi, mais la tache s'arrête net, au doigt."),
		 ("sceau", "Les deux sceaux de cire",
		  "Même matrice. Sur l'acte de l'aîné, la cire a une entaille au bord. Sur l'autre, l'entaille n'y est pas."),
		 ("registre", "Le registre des sceaux",
		  "La matrice a été ébréchée l'hiver d'avant la date des deux actes. Tout sceau posé depuis porte l'entaille."),
		 ("signature", "Les deux signatures",
		  "Identiques, au trait près. Personne ne signe deux fois de la même façon."),
		 ("maison", "Le plan de la maison",
		  "Deux étages sur le Petit-Pont, une cave qui prend l'eau. Rien qui explique une querelle.")],
		[("aine", "L'acte de l'aîné est faux."),
		 ("cadette", "L'acte de la cadette est faux."),
		 ("deux", "Le défunt a signé les deux, et ne savait plus ce qu'il voulait.")],
		("cadette", ("parchemin", "sceau", "registre", "signature")),
		"La cire sans entaille vient d'un sceau d'avant l'hiver, décollé d'une autre page et reposé sur celle-ci. L'acte "
		"de la cadette est un faux. Reste à savoir si elle le sait.",
		[("examen:signature", "voleur", "Celui qui a calqué ça avait le modèle sous la main. Et la main sûre."),
		 ("examen:registre", "lettre", "On note tout, ici. Même une ébréchure.")]),
	_deduction(
		VOUTE, "La voûte d'essai", "lieu:la_cour_des_arches",
		"Au fond de la cour, une voûte de calcaire tient sur ses cintres, haute comme un ogre. Une lézarde part de la clef "
		"et s'arrête à mi-pente. Trois apprentis la regardent. Aucun ne passe dessous.",
		[("lezarde", "La lézarde",
		  "Elle s'ouvre du côté du puits, et se referme du côté du mur. Une feuille y entre d'un côté, pas de l'autre."),
		 ("mortier", "Le mortier",
		  "Sec et dur sous l'ongle, le même partout."),
		 ("sol", "Le sol sous les deux piles",
		  "La pile du mur repose sur la dalle. Celle du puits repose sur la terre ; un filet d'eau y a laissé sa trace."),
		 ("niveau", "Le fil à plomb",
		  "Suspendu à la clef, il tombe d'un pouce vers le puits."),
		 ("cristal", "Le cristal des mesures",
		  "Il luit comme hier, et comme avant-hier. Les apprentis ont tout noté.")],
		[("mortier", "Le mortier a été mal gâché."),
		 ("mana", "Le cristal des mesures a tiré sur la pierre."),
		 ("pile", "Une des deux piles s'enfonce.")],
		("pile", ("lezarde", "sol", "niveau")),
		"La pile du puits descend dans la terre mouillée, et la voûte s'ouvre pour la suivre. Ni le mortier ni le cristal "
		"n'y sont pour rien. Un apprenti pousse du pied une cale sous le cintre, puis va chercher une pelle.",
		[("examen:sol", "forestier", "La terre est grasse, ici. Elle n'a jamais séché."),
		 ("examen:cristal", "mage", "Il dort. S'il avait tiré sur quoi que ce soit, vous l'auriez dans les dents.")]),
	_deduction(
		CAISSES, "Les deux comptes de l'entrepôt", "lieu:la_cathedrale_saint_etienne_d_auxerre",
		"Les caisses de la mine s'alignent entre les piliers, chacune au sceau des Templiers. Deux registres les suivent : "
		"celui de la sortie du temple, celui du départ du convoi. Entre les deux, chaque caisse a maigri.",
		[("sceaux", "Les sceaux des caisses",
		  "Intacts, tous. La cire n'a été ni fendue, ni reprise à la lame chaude."),
		 ("registres", "Les deux registres",
		  "Chaque caisse perd la même part de son poids, les petites comme les grandes."),
		 ("paille", "La paille de calage",
		  "Au temple, on la mouille contre la poussière jaune. Ici, elle craque sous les doigts."),
		 ("balance", "La balance de l'entrepôt",
		  "Les poids sont poinçonnés, le fléau revient droit."),
		 ("mulets", "Les mulets du convoi",
		  "Cinq bêtes, une boiteuse. Elles mangent dans leur coin et n'ont rien à dire des caisses.")],
		[("templiers", "Les Templiers gonflent le poids à la sortie de la mine."),
		 ("paladins", "Les Paladins se servent avant le départ."),
		 ("paille", "Personne ne vole rien : c'est la paille qui sèche.")],
		("paille", ("sceaux", "registres", "paille")),
		"La paille part mouillée du temple et arrive sèche au convoi. Le poids qui manque est de l'eau. Deux ordres et un "
		"comte se regardent de travers depuis des mois pour trois seaux d'eau.",
		[("examen:paille", "forestier", "Une nuit entre des piliers pareils, et la paille rend tout ce qu'elle a bu."),
		 ("examen:sceaux", "voleur", "Rien. Et croyez-moi, je cherche.")]),
	_deduction(
		FISSURE, "La fissure de l'assise", "lieu:hallgrimskirkja",
		"Sous l'arche, une dalle de basalte s'est fendue pendant la nuit. Ari a tracé un cercle de craie autour, et posé "
		"une bougie au milieu. La flamme penche.",
		[("bougie", "La flamme de la bougie",
		  "Elle penche loin de la fente. Quelque chose souffle d'en bas, doucement, et s'arrête, et reprend."),
		 ("main", "Les bords de la fente",
		  "Tièdes, et humides. Votre paume en garde une odeur d'œuf."),
		 ("arche", "Les marques de l'arche",
		  "Les repères gravés sur les montants tombent encore en face l'un de l'autre. L'arche n'a pas bougé."),
		 ("bassin", "Le bassin des sources, dehors",
		  "Il a baissé d'une main depuis hier. Les laveuses s'en plaignent."),
		 ("craie", "Les cercles de craie effacés",
		  "Ari en a tracé d'autres, avant celui-ci. Il ne vous en a pas parlé.")],
		[("arche", "L'arche travaille et fend son assise."),
		 ("sources", "Les sources chaudes ont changé de chemin et passent sous la dalle."),
		 ("dessous", "Quelque chose creuse sous l'arche.")],
		("sources", ("bougie", "main", "bassin")),
		"L'eau chaude a trouvé un autre chemin, et il passe sous l'arche. La pierre n'a pas cédé au portail : elle a cédé "
		"à la vapeur. Ari efface son cercle avec la manche. Pourquoi les sources ont tourné, il ne le dit pas.",
		[("examen:main", "druide", "L'île respire. D'habitude, elle le fait plus loin."),
		 ("examen:arche", "mage", "L'arche est calme. Plus calme que celui qui la mesure.")]),
	_deduction(
		SENTENCE, "La sentence recopiée", "lieu:le_velin_des_sagas_de_la_tour",
		"Une sentence de l'Althing sur les séchoirs à morue de la baie. L'original a pris l'eau ; on ne lit plus que la "
		"copie. Elle donne à une grande maison toute la grève, « jusqu'au rocher ». Les pêcheurs disent que non.",
		[("mot", "Le dernier mot de la ligne",
		  "« Rocher » est écrit plus serré que le reste, et le vélin s'amincit dessous."),
		 ("original", "L'original mouillé",
		  "À contre-jour, la dernière lettre du mot descend sous la ligne. « Rocher » n'a pas de lettre qui descende."),
		 ("copiste", "Le livre du scriptorium",
		  "La copie a été payée deux fois : à la commande, puis trois jours plus tard, « pour correction »."),
		 ("greve", "La carte de la grève",
		  "Entre le premier séchoir et le rocher, il y a l'étang. La moitié des pêcheurs y sèchent leur morue."),
		 ("encre", "L'encre",
		  "La même que celle de tous les livres de la maison. Elle ne vous apprend rien.")],
		[("erreur", "Le copiste a mal lu un mot abîmé."),
		 ("retouche", "On a fait changer un mot après coup, contre paiement."),
		 ("juste", "La copie est fidèle, et les pêcheurs se trompent.")],
		("retouche", ("mot", "original", "copiste")),
		"Le mot a été gratté et refait : la sentence s'arrêtait à l'étang, pas au rocher. Quelqu'un a payé la correction. "
		"Le livre dit la somme ; à la place du nom, il y a un trait.",
		[("examen:mot", "lettre", "On gratte, on ponce, on réécrit. Le vélin, lui, s'en souvient."),
		 ("examen:copiste", "voleur", "« Pour correction ». Il aurait pu écrire « pour silence », c'est le même prix.")]),
	_deduction(
		VASQUE, "La vasque qui pâlit", "lieu:institut_de_mu",
		"Cinq vasques sur un rebord de nacre, cinq branches de corail jaune. Quatre luisent. La cinquième a la couleur "
		"d'un os, et sa lumière tremble. Rawiri a poussé les quatre autres un peu plus loin.",
		[("eau", "L'eau de la cinquième vasque",
		  "Claire, légère. Celle des quatre autres est si dense que la lumière y ralentit."),
		 ("bord", "Le bord des vasques",
		  "Un liseré de sel blanc sur la cinquième. Rien sur les autres : l'eau des abysses n'en laisse pas."),
		 ("cahier", "Le cahier des changements d'eau",
		  "Quatre vasques remplies par la même main. La cinquième par une autre, un jour où le bassin gardé était fermé."),
		 ("branche", "La coupe de la branche",
		  "Nette, bien cicatrisée. Elle a été coupée par quelqu'un qui sait."),
		 ("rebord", "La place sur le rebord",
		  "La même lumière, la même chaleur que pour les quatre autres.")],
		[("maladie", "Le corail est malade, et les autres suivront."),
		 ("coupe", "La branche a été mal coupée."),
		 ("eau", "On l'a remplie avec de l'eau du récif, faute de mieux.")],
		("eau", ("eau", "bord", "cahier")),
		"Ce n'est pas une maladie : quelqu'un a trouvé le bassin fermé et a puisé au récif. Rawiri change l'eau. La branche "
		"met longtemps, puis une pointe rallume. Il referme le cahier sans regarder le nom.",
		[("examen:eau", "mage", "Elle étouffe. C'est la première fois que je le dis d'une pierre."),
		 ("examen:cahier", "lettre", "L'autre main est plus jeune. Elle appuie trop.")]),
]


# ── Offres, par personnalité ─────────────────────────────────────────────────────

FRANCE, ISLANDE = "lieu:france", "lieu:islande"
GREVE = "lieu:la_maison_de_negoce_de_la_greve"

OFFRES = {
	# — Lutècia —
	"pnj:prevot_de_lutecia": [
		offre("une_voix_pour_chartres", "Une voix pour Chartres",
			  "Aubertin Lescot porte à Chartres la réponse du prévôt sur le grain de Beauce, et il la porte de tête : "
			  "rien n'est écrit. Conduisez-le en vie à la Halle aux changes des Épars. Boileau l'a fait répéter trois fois.",
			  INCONNU,
			  escorte("lieu:la_halle_aux_changes_des_epars",
					  personne("Aubertin", "Lescot", "hobbit", "M", "lettre_m_hobbit03.webp",
							   "Émissaire de la prévôté. Ses lèvres remuent quand il marche : il répète. Il ne sait pas se battre.")),
			  {"confiance": "+", "respect": "+"}, rec(60, 60)),
		offre("deux_actes_une_maison", "Deux actes, une maison",
			  "Une maison du Petit-Pont, deux héritiers, deux actes à la même date. L'un des deux est faux, et la prévôté "
			  "doit dire lequel. Les actes vous attendent au Grand Scriptorium de la Cité. Boileau veut une réponse, pas un avis.",
			  INCONNU, enigme(DEUX_ACTES), {"respect": "+"}, rec(40, 50)),
	],
	"pnj:maelys": [
		offre("ceux_qui_ne_sont_pas_rentres", "Ceux qui ne sont pas rentrés",
			  "Leurs noms sont encore à la craie sur le tableau du Relais, et leurs lits sont faits. La maîtresse n'efface "
			  "jamais un nom avant qu'on ait cherché.",
			  INCONNU, dict(SECOURS), {"respect": "++"}, rec(80, 80)),
		offre("l_ours_des_collines", "L'ours des collines",
			  "Un vieil ours tient un vallon près des remparts. Il a appris le bruit des mailles, et il attend qu'on soit "
			  "passé pour charger. La maîtresse n'y envoie plus de cuivre.",
			  INCONNU, chasse("espece:ours", FRANCE), {"dependance": "+"}, rec(120, 100)),
	],
	"pnj:aenor_de_sully": [
		offre("la_gargouille_du_clocher_mort", "La gargouille du clocher mort",
			  "Une gargouille a pris un clocher abandonné, hors les murs. Elle descend sur qui lève la tête. Montmartre "
			  "dit que le ciel est son affaire ; Aénor de Sully ne compte pas attendre que Montmartre s'en souvienne.",
			  CONNU, chasse("espece:gargouille", FRANCE), {"respect": "++"}, rec(200, 160),
			  perd("pnj:commandeur_de_montmartre", {"interet": "-"})),
	],
	"pnj:commandeur_de_montmartre": [
		offre("deux_pelerins_pour_chartres", "Deux pèlerins pour Chartres",
			  "Jehanne et Guiraud Moreau vont au labyrinthe de Chartres, à pied. Le chancelier leur a montré la carte et ses "
			  "cercles rouges ; ils ont demandé si l'on pouvait partir ce soir. Menez-les en vie à la Halte des Pèlerins.",
			  INCONNU,
			  escorte("lieu:la_halte_des_pelerins",
					  personne("Jehanne", "Moreau", "nain", "F", "pretre_f_nain01.webp",
							   "Elle porte les deux sacs et compte ses pas à voix haute. Elle ne sait pas se battre."),
					  personne("Guiraud", "Moreau", "nain", "M", "pretre_m_nain03.webp",
							   "Il s'arrête à chaque borne et repart quand sa sœur tousse. Il ne sait pas se battre.")),
			  {"confiance": "+"}, rec(70, 60)),
		offre("le_meneur_de_la_route", "Le meneur de la route",
			  "Trois battues, trois meutes dispersées, et la route n'est pas plus sûre. Un seul loup les rassemble chaque "
			  "fois. Il boite de l'arrière gauche, et il ne se montre qu'une fois les archers partis.",
			  INCONNU, chasse("espece:loup", FRANCE), {"respect": "+"}, rec(110, 90)),
	],
	"pnj:architecte_en_chef_de_la_cour_des_arches": [
		offre("la_lezarde_de_la_voute", "La lézarde de la voûte",
			  "La voûte d'essai s'est lézardée, et chaque atelier accuse l'autre. L'Architecte en chef voudrait l'œil de "
			  "quelqu'un qui n'a rien bâti. La voûte est au fond de la cour. Ne passez pas dessous.",
			  INCONNU, enigme(VOUTE), {"respect": "+"}, rec(40, 40)),
	],
	"pnj:grand_coesre": [
		offre("prendre_l_air_de_la_loire", "Prendre l'air de la Loire",
			  "Margue a vu quelque chose, un soir, dans un couloir de la Maison aux Piliers. Depuis, des gens polis demandent "
			  "où elle dort. Menez-la en vie à la Pesée juste du Martroi, à Orléans. Le prévôt aurait aimé lui parler avant.",
			  CONNU,
			  escorte("lieu:la_pesee_juste_du_martroi",
					  personne("Margue", "la Belette", "felin", "F", "voleur_f_felin02.webp",
							   "Ses oreilles tournent avant sa tête. Elle s'assied toujours face à la porte. Elle court bien ; "
							   "elle ne sait pas se battre.")),
			  {"confiance": "++"}, rec(80, 90), perd("pnj:prevot_de_lutecia", {"interet": "-"})),
	],
	"pnj:hanse_de_l_eau": [
		offre("la_bete_du_halage", "La bête du halage",
			  "Une gabarre est descendue seule, l'amarre rompue, le sel intact. Les haleurs parlent d'un cheval noir au bord "
			  "de l'eau, la crinière trempée par temps sec. Perrenelle ne paie pas pour des histoires : elle paie pour la bête.",
			  INCONNU, chasse("espece:kelpie", FRANCE), {"dependance": "+"}, rec(170, 150)),
		offre("celui_qui_porte_les_tailles", "Celui qui porte les tailles",
			  "Colas Vauquelin rapporte aux gabarriers d'Orléans les tailles de la saison : un fagot de bâtons entaillés, et "
			  "toutes les dettes du fleuve dessus. Menez-le en vie à la Maison de négoce des Gabarres.",
			  INCONNU,
			  escorte("lieu:la_maison_de_negoce_des_gabarres",
					  personne("Colas", "Vauquelin", "ogre", "M", "lettre_m_ogre02.webp",
							   "Commis de la Hanse. Il tient son fagot de tailles comme un nouveau-né. Il ne sait pas se battre.")),
			  {"confiance": "+"}, rec(60, 70)),
	],

	# — Auxerre —
	"pnj:hugues_de_noyers": [
		offre("la_collectrice_d_escolives", "La collectrice d'Escolives",
			  "Ermesinde Courtois va lever la taxe à Escolives. Le dernier collecteur en est revenu sans sa mule. Le comte "
			  "voudrait que celle-ci arrive en vie, et que le village la voie arriver avec du monde.",
			  INCONNU,
			  escorte("lieu:escolives",
					  personne("Ermesinde", "Courtois", "nain", "F", "lettre_f_nain02.webp",
							   "Collectrice du comte. Un coffret vide à l'aller, une plume derrière l'oreille. "
							   "Elle ne sait pas se battre.")),
			  {"dependance": "+"}, rec(60, 350)),
		offre("une_affaire_de_chasse", "Une affaire de chasse",
			  "Un ours a tué un homme du comte sur la route. Au palais, on dit que cet homme n'avait aucune raison d'être là. "
			  "Josselin voudrait la bête morte, et que personne ne demande où il allait.",
			  CONNU, chasse("espece:ours", FRANCE), {"dette": "++"}, rec(130, 700),
			  perd("pnj:mahaut_de_vermenton", {"interet": "-"})),
	],
	"pnj:mahaut_de_vermenton": [
		offre("le_poids_qui_manque", "Le poids qui manque",
			  "Chaque caisse pèse moins à l'entrepôt qu'à la sortie de la mine. Les Templiers regardent les Paladins, qui "
			  "regardent le comte. Les échevins voudraient savoir avant de crier au voleur. Les caisses et les deux registres "
			  "sont à la cathédrale.",
			  INCONNU, enigme(CAISSES), {"respect": "+"}, rec(40, 250)),
		offre("une_voix_a_la_greve", "Une voix à la Grève",
			  "Les échevins envoient Thècle Rousselet parler du prix des cristaux à la Hanse, sans passer par le comte. "
			  "Menez-la en vie à la Maison de Négoce de la Grève, à Lutècia. Au palais, on l'apprendra bien assez tôt.",
			  CONNU,
			  escorte(GREVE,
					  personne("Thècle", "Rousselet", "hobbit", "F", "lettre_f_hobbit03.webp",
							   "Notaire des tanneurs. Elle a cousu ses chiffres dans l'ourlet de sa cape. Elle ne sait pas se battre.")),
			  {"dependance": "++"}, rec(90, 600), perd("pnj:hugues_de_noyers", {"interet": "-"})),
	],
	"pnj:gautier_de_valcroix": [
		offre("deux_gobelets_de_trop", "Deux gobelets de trop",
			  "Au Bastion, deux gobelets restent pleins sur une table, et Borin interdit qu'on les range. Rosamonde Tillet et "
			  "Isambart Legoux devaient relever un piège en forêt, au plus noir du bois d'Auxerre. Retrouvez-les, et ramenez-les "
			  "en vie au comptoir. Le maître n'a pas d'autre équipe à envoyer.",
			  INCONNU,
			  escorte("lieu:le_bastion_de_l_yonne_comptoir",
					  dict(personne("Rosamonde", "Tillet", "humain", "F", "guerrier_f_humain03.webp",
									"Elle a noué sa ceinture autour de la cuisse d'Isambart et garde l'épée à la main."),
						   se_defend=True, pv_depart=0.5),
					  dict(personne("Isambart", "Legoux", "nain", "M", "guerrier_m_nain02.webp",
									"Il marche. Il a dit qu'il marcherait. Il s'appuie sur sa hache."),
						   se_defend=True, pv_depart=0.5),
					  rencontre="lieu:auxerre", zones_rencontre=["zone:foret_dense"]),
			  {"respect": "++"}, rec(80, 500)),
		offre("la_fileuse_du_chemin_creux", "La fileuse du chemin creux",
			  "Une araignée grande comme un cheval a tendu un chemin creux d'un talus à l'autre. On y a retrouvé une botte. "
			  "Le maître veut savoir à qui est l'autre.",
			  INCONNU, chasse("espece:araignee_geante", FRANCE), {"dependance": "+"}, rec(140, 700)),
	],
	"pnj:aymar_de_seignelay": [
		offre("ce_qui_a_pris_l_air", "Ce qui a pris l'air",
			  "Une chauve-souris de la mine est passée au-dessus des chaires une nuit de relève, plus grosse que les autres. "
			  "Elle chasse dehors, à présent. Le commandeur préfère que cela se règle avant d'avoir à l'écrire.",
			  INCONNU, chasse("espece:chauve_souris", FRANCE), {"dette": "+"}, rec(120, 600)),
	],
	"pnj:dame_eleonore_de_rochefort": [
		offre("le_charretier_du_dernier_convoi", "Le charretier du dernier convoi",
			  "Perrot Baillet s'est cassé le bras au dernier départ, et le convoi est parti sans lui. Sa charrette l'attend à "
			  "Lutècia, chez la Hanse. Menez-le en vie à la Maison de Négoce de la Grève. Il tient à conduire d'une main.",
			  INCONNU,
			  escorte(GREVE,
					  personne("Perrot", "Baillet", "humain", "M", "forestier_m_humain03.webp",
							   "Charretier des Paladins, le bras en écharpe. Il parle aux mulets des autres. "
							   "Il ne sait pas se battre.")),
			  {"confiance": "+"}, rec(80, 500)),
		offre("celui_qui_suit_les_charrettes", "Celui qui suit les charrettes",
			  "Un loup seul suit chaque convoi depuis l'automne, toujours sous le vent. Quand il hurle, il y en a dix. Gervais "
			  "a tracé ses haltes sur la carte : elles tombent là où l'on s'arrête pour la nuit.",
			  INCONNU, chasse("espece:loup", FRANCE), {"respect": "+"}, rec(120, 600)),
	],
	"pnj:reverend_malakor": [
		offre("celui_qui_ne_dort_plus", "Celui qui ne dort plus",
			  "À Escolives, le vieil Adelin Marceau garde une chandelle allumée depuis trois saisons et n'ouvre plus à "
			  "personne. Le révérend lui a promis un banc au temple. Allez le chercher, et ramenez-le en vie.",
			  INCONNU,
			  escorte("lieu:temple_de_malakor",
					  personne("Adelin", "Marceau", "humain", "M", "moine_m_humain06.webp",
							   "Ancien mineur. Il protège sa chandelle de la main, même en plein jour. Il ne sait pas se battre."),
					  rencontre="lieu:escolives"),
			  {"confiance": "+", "respect": "+"}, rec(70, 350)),
	],
	"pnj:le_maitre_de_la_vente": [
		offre("le_chene_qui_marche", "Le chêne qui marche",
			  "Il s'est levé la nuit où l'on a allumé la grande meule, et il est revenu depuis, deux fois, étouffer le feu à "
			  "mains nues. Fanchon dit que les cousins ne lui en veulent pas. Ils ont seulement besoin de charbon.",
			  INCONNU, chasse("espece:homme_arbre", FRANCE), {"dette": "+"}, rec(130, 650)),
		offre("un_cousin_au_vert", "Un cousin au vert",
			  "Les gens du comte ont compté les sacs de Gillot, et ils ont compté juste. Menez-le en vie au Passeur de Loire, "
			  "à Orléans ; il y a là une chambre au nom de quelqu'un d'autre.",
			  CONNU,
			  escorte("lieu:au_passeur_de_loire",
					  personne("Gillot", "Main-Noire", "ogre", "M", "barbare_m_ogre06.webp",
							   "Charbonnier. La suie ne part plus de ses paumes, et il les garde dans ses manches. "
							   "Il ne veut frapper personne.")),
			  {"confiance": "++"}, rec(100, 800), perd("pnj:hugues_de_noyers", {"interet": "-"})),
	],

	# — Reykjavik —
	"pnj:thorkell_mani": [
		offre("le_troll_de_la_borne", "Le troll de la borne",
			  "Un troll plus vieux que les autres s'assied chaque nuit sur la même borne, face à la ville, et ne la quitte "
			  "qu'à l'aube. Il compte les feux, dit le gouverneur. Il ne dit pas d'où il le tient.",
			  INCONNU, chasse("espece:troll", ISLANDE, "profil:heros"), {"dependance": "+"}, rec(420, 1200)),
	],
	"pnj:snorri_sturluson": [
		offre("le_temoin_d_akureyri", "Le témoin d'Akureyri",
			  "Ljótr a vu qui a déplacé la borne d'un pâturage. Il veut bien le dire, mais à la Halle, et devant tout le "
			  "monde. Allez le chercher au Refuge du Fjord, à Akureyri, et ramenez-le en vie à la Halle d'Ingólfur.",
			  INCONNU,
			  escorte("lieu:la_halle_d_ingolfur",
					  personne("Ljótr", "Ketilsson", "nain", "M", "lettre_m_nain04.webp",
							   "Témoin devant l'Althing. Il ne parle pas de ce qu'il a vu ; il dit qu'il ne veut pas l'user. "
							   "Il ne sait pas se battre."),
					  rencontre="lieu:le_refuge_du_fjord_interieur"),
			  {"confiance": "+", "respect": "+"}, rec(280, 700)),
		offre("jusqu_au_rocher", "Jusqu'au rocher",
			  "Une sentence sur les séchoirs de la baie, recopiée après un dégât d'eau, donne toute la grève à une grande "
			  "maison. Snorri se souvient d'une grève plus courte. La copie est au Vélin des Sagas de la Tour.",
			  CONNU, enigme(SENTENCE), {"respect": "++"}, rec(200, 500),
			  perd("pnj:thorfinnr_karlsefni", {"interet": "-"})),
	],
	"pnj:hallveig_frodadottir": [
		offre("une_corde_coupee", "Une corde coupée",
			  "Des chasseurs de la Halle ont laissé une corde au bord d'une crevasse. Karli l'a remontée : elle est coupée, "
			  "pas rompue. Ils sont donc descendus plus bas.",
			  INCONNU, dict(SECOURS), {"respect": "++"}, rec(220, 600)),
		offre("le_contrat_que_personne_ne_rend", "Le contrat que personne ne rend",
			  "Quatre équipes ont pris ce contrat, et quatre l'ont reposé sur le comptoir sans un mot. Un griffon, sur un "
			  "piton. La maîtresse a doublé la prime. Elle n'a pas rouvert le dossier depuis.",
			  INCONNU, chasse("espece:griffon", ISLANDE), {"dependance": "+"}, rec(480, 1400)),
	],
	"pnj:gunnarr_hamundarson": [
		offre("ce_qui_brule_hors_du_gouffre", "Ce qui brûle hors du gouffre",
			  "La neige fond en ligne droite depuis le volcan, et la ligne s'allonge chaque nuit. Þórdís l'a reportée sur la "
			  "carte. Au bout, il y a quelque chose qui marche.",
			  INCONNU, chasse("espece:elementaux", ISLANDE), {"respect": "+"}, rec(380, 1050)),
	],
	"pnj:audr_de_hallgrimskirkja": [
		offre("kalfr_rentre_chez_lui", "Kálfr rentre chez lui",
			  "Kálfr le morutier a passé l'hiver sur une paillasse de la Hallgrímskirkja. Il remarche, et il ne parle que "
			  "d'Akureyri. La route est longue pour une jambe et demie. Menez-le en vie au Refuge du Fjord.",
			  INCONNU,
			  escorte("lieu:le_refuge_du_fjord_interieur",
					  personne("Kálfr", "Bjarnarson", "ogre", "M", "chaman_m_ogre01.webp",
							   "Morutier d'Akureyri. Sa béquille est une rame sciée. Il ne sait pas se battre.")),
			  {"confiance": "+"}, rec(260, 650)),
		offre("la_louve_du_relais", "La louve du relais",
			  "Une louve grise a suivi une charrette jusque dans la cour d'un relais, et elle a attendu qu'on ferme la porte "
			  "derrière elle. Le relais est vide, depuis. Erpr l'a rayé de sa liste, sans appuyer.",
			  INCONNU, chasse("espece:loup", ISLANDE), {"respect": "+"}, rec(360, 1000)),
	],
	"pnj:ari_thorgilsson": [
		offre("le_cercle_de_craie", "Le cercle de craie",
			  "Une dalle s'est fendue sous l'arche pendant la nuit. Ari a tracé un cercle autour et n'en a parlé ni à la "
			  "commandeure, ni au commandeur. Il voudrait que quelqu'un regarde avant eux. C'est ici, sous l'arche.",
			  INCONNU, enigme(FISSURE), {"confiance": "+", "respect": "+"}, rec(180, 450)),
	],
	"pnj:thorfinnr_karlsefni": [
		offre("le_traineau_qui_n_est_pas_arrive", "Le traîneau qui n'est pas arrivé",
			  "Un traîneau de soufre s'est perdu, l'attelage avec. On a retrouvé les patins, et la piste d'un ours blanc, "
			  "large comme un bouclier. Karlsefni a déjà passé le soufre en perte. Il voudrait y passer l'ours.",
			  INCONNU, chasse("espece:ours_polaire", ISLANDE), {"dependance": "+"}, rec(380, 1100)),
	],
	"pnj:thorgeirr_godi": [
		offre("une_nuit_au_cairn", "Une nuit au cairn",
			  "Ásdís doit veiller seule au cairn du glacier avant de servir le hof. Seule là-haut ; personne n'a dit seule en "
			  "chemin. Menez-la en vie jusqu'au cairn. Au retour, dit Steinvör, elle saura marcher.",
			  INCONNU,
			  escorte("lieu:cairn_du_glacier",
					  personne("Ásdís", "Úlfsdóttir", "elfe", "F", "druide_f_elfe07.webp",
							   "Elle entrera au hof si elle redescend. Elle a pris du sel et pas de pain. "
							   "Elle ne sait pas se battre.")),
			  {"confiance": "+"}, rec(260, 600)),
	],
	"pnj:egill_skallagrimsson": [
		offre("l_aigle_de_l_esja", "L'aigle de l'Esja",
			  "Un aigle a emporté un veau, puis le chien qui gardait le veau. Egill cherche une rime depuis. Il dit qu'il la "
			  "trouvera quand on lui rapportera la longueur de l'aile.",
			  INCONNU, chasse("espece:aigle_geant", ISLANDE), {"respect": "+"}, rec(460, 1300)),
		offre("la_corne_dans_la_brume", "La corne dans la brume",
			  "Une corne a sonné deux fois dans la brume, puis une fois, plus bas. Ce n'était pas une corne d'Ulfheðinn. "
			  "Arinbjörn a compté les siens : ils sont tous là. Il faut aller voir quand même.",
			  INCONNU, dict(SECOURS), {"confiance": "+"}, rec(200, 550)),
	],
	"pnj:le_fort_du_hraun": [
		offre("trois_hivers_dehors", "Trois hivers dehors",
			  "L'Althing a donné trois hivers à Hrappr, et le premier n'est pas fini. Il a une sœur au-delà des remparts "
			  "d'Akureyri, et une façon de tousser qui n'attendra pas. Menez-le en vie jusqu'à Akureyri.",
			  CONNU,
			  escorte("lieu:akureyri",
					  personne("Hrappr", "Sveinsson", "hobbit", "M", "voleur_m_hobbit04.webp",
							   "Proscrit. Il s'excuse quand il tousse. Il ne sait pas se battre.")),
			  {"confiance": "++"}, rec(320, 900), perd("pnj:snorri_sturluson", {"interet": "-"})),
	],

	# — Mu (aucune Guilde : aucun secours) —
	"pnj:hemi_taurua": [
		offre("la_vieille_du_bassin", "La vieille du bassin",
			  "Une murène a perdu un œil contre une lance de Tipene, il y a longtemps. Elle est revenue. Elle ne remonte plus "
			  "par la conduite que les Templiers surveillent.",
			  INCONNU, chasse("espece:murene_de_bassin", MU), {"respect": "+"}, rec(420, 1200)),
	],
	"pnj:ra_mu": [
		offre("la_jardiniere_qui_veut_parler", "La jardinière qui veut parler",
			  "Hinewai a travaillé au sas. Elle veut bien dire à l'assemblée ce qu'elle y a vu, si l'on vient la chercher aux "
			  "jardins de la paroi et si l'on reste près d'elle jusqu'au Conseil. Ramenez-la en vie.",
			  INCONNU,
			  escorte("lieu:conseil_et_templiers_de_mu",
					  personne("Hinewai", "Rangihuna", "hobbit", "F", "druide_f_hobbit02.webp",
							   "Jardinière de la paroi. De la terre sous les ongles, et un jeton de nacre serré dans le poing. "
							   "Elle ne sait pas se battre."),
					  rencontre="lieu:jardins_de_la_paroi"),
			  {"confiance": "+", "respect": "+"}, rec(220, 650)),
	],
	"pnj:rongo_matiu": [
		offre("la_premiere_vasque_de_rewi", "La première vasque de Rewi",
			  "Rewi porte pour la première fois une branche vivante, dans une vasque pleine à ras bord. Menez-le en vie à "
			  "l'atelier du souffleur. Aria a promis de ne pas demander si la vasque a débordé.",
			  INCONNU,
			  escorte("lieu:atelier_du_souffleur_de_vasques",
					  personne("Rewi", "Paratene", "nain", "M", "lettre_m_nain01.webp",
							   "Apprenti des Cristalliers. Il marche les yeux sur l'eau de sa vasque. Il ne sait pas se battre.")),
			  {"dependance": "+"}, rec(200, 600)),
	],
	"pnj:whetu_arapeta": [
		offre("la_cinquieme_vasque", "La cinquième vasque",
			  "Cinq vasques de corail à l'Institut, et l'une pâlit. S'il s'agit d'un mal, il faudra éloigner les autres, et le "
			  "dire au Conseil. Le maître voudrait savoir avant d'avoir à le dire. Demandez à voir le rebord de nacre.",
			  INCONNU, enigme(VASQUE), {"respect": "+"}, rec(200, 600)),
	],
	"pnj:matiu_horomona": [
		offre("henare_et_sa_piece_de_bronze", "Hēnare et sa pièce de bronze",
			  "Hēnare est seul à connaître le pas de vis des vieux sas, et l'atelier d'artefacts a besoin de lui une journée. "
			  "Depuis qu'une équipe est restée derrière une porte, il ne traverse plus la cité seul. Menez-le en vie.",
			  INCONNU,
			  escorte("lieu:atelier_d_artefacts_de_mu",
					  personne("Hēnare", "Tautahi", "ogre", "M", "elementaliste_m_ogre02.webp",
							   "Technicien de la lisière. Il pose la main sur chaque porte avant de la passer. "
							   "Il ne sait pas se battre.")),
			  {"confiance": "+"}, rec(200, 550)),
	],
	"pnj:tamahae_rangiora": [
		offre("celle_qui_tient_la_conduite", "Celle qui tient la conduite",
			  "Les autres murènes s'écartent quand elle passe. Hōne a mesuré la largeur d'une morsure sur une porte de relais, "
			  "puis il a rangé sa règle. Le commandeur veut qu'on la prenne là où elle chasse, pas chez lui.",
			  INCONNU, chasse("espece:murene_de_bassin", MU, "profil:heros"), {"dette": "+"}, rec(480, 1400)),
	],
	"pnj:te_rangi_huatahi": [
		offre("jusqu_a_la_derniere_barque", "Jusqu'à la dernière barque",
			  "Mereana porte le nom de son frère à la mer, comme il se doit : à pied, sans parler, jusqu'au quai. Les conduites "
			  "ne respectent pas les cortèges. Marchez avec elle, et qu'elle arrive en vie.",
			  INCONNU,
			  escorte("lieu:quai_des_pecheurs_de_mu",
					  personne("Mereana", "Pōtiki", "humain", "F", "menestrel_f_humain02.webp",
							   "Un bol de sel entre les mains, un nom qu'elle dira trois fois. Elle ne sait pas se battre.")),
			  {"confiance": "+"}, rec(180, 450)),
	],
	"pnj:le_courant": [
		offre("une_plongeuse_a_changer_d_air", "Une plongeuse à changer d'air",
			  "Tui descendait la cloche, la nuit, pour des gens qui ne disaient pas leur nom. Le Conseil a retrouvé la corde ; "
			  "il lui manque les mains. Menez-la en vie aux ouvrages de la périphérie. Pou s'occupe de la suite.",
			  CONNU,
			  escorte("lieu:ouvrages_de_la_peripherie",
					  personne("Tui", "Waitoa", "elfe", "F", "voleur_f_elfe06.webp",
							   "Plongeuse. Elle retient son souffle quand on la regarde trop longtemps. Elle ne sait pas se battre.")),
			  {"confiance": "++"}, rec(360, 1300), perd("pnj:ra_mu", {"interet": "-"})),
	],
}

for _o in OFFRES["pnj:le_courant"]:
	_o["conditions"] = [dict(c) for c in SENSIBLE_MU]


# ── Choix au rendu : la preuve, qui elle compromet, qui d'autre la prendrait ─────

PREVOT, MAELYS, AENOR = "pnj:prevot_de_lutecia", "pnj:maelys", "pnj:aenor_de_sully"
MONTMARTRE, HANSE = "pnj:commandeur_de_montmartre", "pnj:hanse_de_l_eau"
ARCHES, COESRE = "pnj:architecte_en_chef_de_la_cour_des_arches", "pnj:grand_coesre"
VENTE, HRAUN, COURANT = "pnj:le_maitre_de_la_vente", "pnj:le_fort_du_hraun", "pnj:le_courant"


def rendus(preuve, concerne, prix, autre=None, pegre=None):
	r = {"preuve": preuve, "concerne": concerne, "prix": prix}
	return dict(r, **({"autre": autre} if autre else {}), **({"pegre": pegre} if pegre else {}))


def preuve(cle, titre, description, lieu, impacts, recompenses, bloc):
	return dict(offre(cle, titre, description, CONNU, {"type": "visite", "cible": lieu}, impacts, recompenses,
					  perd(bloc["concerne"], {"interet": "-"})), rendus=bloc)


PREUVES = {
	PREVOT: preuve(
		"le_feuillet_coupe", "Le feuillet coupé",
		"Dans le registre du conseil, un feuillet a été coupé au ras de la couture : celui où Notre-Dame déclarait ses "
		"cristaux. Le Grand Scriptorium de la Cité en garde la copie. Boileau l'a demandée deux fois ; deux fois, on lui a "
		"montré une main bandée. Allez la chercher, et rapportez-la.",
		"lieu:le_grand_scriptorium_de_la_cite", {"confiance": "++"}, rec(60, 60),
		rendus("la copie du feuillet", AENOR, 120, autre=HANSE, pegre=COESRE)),
	AENOR: preuve(
		"deux_noms_sans_mandat", "Deux noms sans mandat",
		"Deux aventuriers sont remontés des catacombes sans mandat, de la poussière jaune sous les ongles. Ils dorment au "
		"Coq de Lutèce et paient d'avance. Allez y relever leurs noms. La Guilde voudrait les connaître avant l'ordre.",
		"lieu:le_coq_de_lutece", {"confiance": "++"}, rec(60, 60),
		rendus("les deux noms", MAELYS, 120, autre=MAELYS, pegre=COESRE)),
	MONTMARTRE: preuve(
		"le_manteau_blanc_du_peage", "Le péage au manteau blanc",
		"Sur la route du nord, quelqu'un en manteau blanc fait payer le passage aux charrettes. Celles de la Hanse passent "
		"sans ralentir. À la Grappe des Faubourgs, on tient à la craie le compte de ce qu'il boit, et de qui paie. "
		"Rapportez l'ardoise à Thibaut.",
		"lieu:la_grappe_des_faubourgs", {"confiance": "++"}, rec(60, 60),
		rendus("l'ardoise de la Grappe", HANSE, 120, autre=PREVOT, pegre=COESRE)),
	MAELYS: preuve(
		"un_contrat_deja_sec", "Un contrat déjà sec",
		"Le conseil n'a pas encore voté qui descendrait sous la ville, et l'encre du contrat est déjà sèche : une compagnie "
		"privée, un seing de la prévôté. Le Vélin de la Seine en a tiré un double. La maîtresse le veut sur sa table avant "
		"la séance.",
		"lieu:le_velin_de_la_seine", {"dependance": "++"}, rec(60, 60),
		rendus("le double du contrat", PREVOT, 120, autre=HANSE, pegre=COESRE)),
	ARCHES: preuve(
		"la_cale_sciee", "La cale sciée",
		"Une cale de l'arche d'essai a cédé d'un coup. Le bois est sain, et la coupe trop droite pour une cassure. La Besogne "
		"des Halles reconnaîtrait sa scie, et la maison marchande qui la lui a louée. Le greffier attend la cale, et un nom.",
		"lieu:la_besogne_des_halles", {"dette": "++"}, rec(60, 60),
		rendus("la cale et le nom", HANSE, 120, autre=PREVOT, pegre=COESRE)),
	HANSE: preuve(
		"neuf_chevaux_pour_douze", "Neuf chevaux pour douze",
		"Montmartre a fait payer douze paladins pour le dernier convoi. Au Licol des Écoles, on n'a pansé que neuf chevaux "
		"ce soir-là, et le registre de l'étable ne sait pas mentir. Perrenelle Marcel en voudrait la page.",
		"lieu:le_licol_des_ecoles", {"dependance": "++"}, rec(60, 60),
		rendus("la page de l'étable", MONTMARTRE, 120, autre=PREVOT, pegre=COESRE)),
	COESRE: preuve(
		"une_bague_au_sceau_lime", "Une bague au sceau limé",
		"Une bague a quitté la Cour des Miracles dans la mauvaise poche. Le sceau en est limé, mais pas assez : on y devine "
		"encore une arche. Elle attend preneur à la Sertissure des Faubourgs. Ragot aimerait la revoir avant que l'Institut "
		"ne la réclame.",
		"lieu:la_sertissure_des_faubourgs", {"dette": "++"}, rec(60, 60),
		rendus("la bague au sceau limé", ARCHES, 120, autre=ARCHES)),
}
for _pid, _offre in PREUVES.items():
	OFFRES[_pid].append(_offre)

# Offres « connu » écrites par les générateurs de cité (et l'énigme de Snorri ci-dessus) : seul `rendus` s'y ajoute.
RENDUS = {
	("pnj:hugues_de_noyers", "des_sacs_qui_pesent_trop"): rendus("le compte des sacs", VENTE, 120, autre=VENTE),
	("pnj:gautier_de_valcroix", "les_parts_des_aventuriers"):
		rendus("le compte des descentes", "pnj:aymar_de_seignelay", 120, autre="pnj:hugues_de_noyers", pegre=VENTE),
	("pnj:mahaut_de_vermenton", "le_prix_de_lutecia"):
		rendus("le prix de la Hanse", HANSE, 120, autre="pnj:hugues_de_noyers", pegre=VENTE),
	("pnj:thorgeirr_godi", "ce_que_reve_le_gouverneur"):
		rendus("le rêve du gouverneur", "pnj:thorkell_mani", 120, autre="pnj:snorri_sturluson", pegre=HRAUN),
	("pnj:thorkell_mani", "ce_qu_on_porte_au_cairn"):
		rendus("le secret du cairn", "pnj:hallveig_frodadottir", 120, autre="pnj:hallveig_frodadottir", pegre=HRAUN),
	("pnj:snorri_sturluson", "jusqu_au_rocher"):
		rendus("la vraie borne de la grève", "pnj:thorfinnr_karlsefni", 120, autre="pnj:thorfinnr_karlsefni", pegre=HRAUN),
	("pnj:ra_mu", "compter_les_vasques"):
		rendus("le compte des vasques", "pnj:rongo_matiu", 120, autre="pnj:whetu_arapeta", pegre=COURANT),
	("pnj:tamahae_rangiora", "la_galerie_qu_on_veut_murer"):
		rendus("l'ordre de murer", "pnj:hemi_taurua", 120, autre="pnj:whetu_arapeta", pegre=COURANT),
}


def remise(cle, titre, description):
	return {"cle": cle, "titre": titre, "type": "remise", "description": description}


def renseigne(cle, titre, description):
	return {"cle": cle, "titre": titre, "type": "renseignement", "description": description}


def bureau(lieu, description):
	return {"cle": "une_audience", "titre": "Une audience", "type": "laissez_passer", "lieu": lieu,
			"description": description}


# Ce que chaque personnalité accorde à un interlocuteur : UNE faveur, et l'audience en plus chez les maîtres de Guilde.
FAVEURS = {
	# — Lutècia —
	"pnj:prevot_de_lutecia": [remise(
		"un_mot_aux_metiers", "Un mot aux métiers",
		"Boileau passe chez les jurés avec un billet plié. Les marchands de Lutècia vous achètent et vous vendent au "
		"prix de la maison.")],
	"pnj:maelys": [
		bureau("lieu:le_grand_relais_des_frontieres_bureau_du_maitre",
			   "Éléonore de Vaugirard s'écarte de l'escalier du fond : le bureau de la maîtresse vous est ouvert, "
			   "quel que soit votre rang."),
		renseigne("le_registre_des_contrats", "Le registre des contrats",
				  "Vaugirard feuillette les contrats rendus et s'arrête sur une ligne : l'endroit exact où trouver ce "
				  "que demande l'une de vos quêtes.")],
	"pnj:aenor_de_sully": [renseigne(
		"les_carnets_de_la_garde", "Les carnets de la garde",
		"Les Templiers notent qui passe et d'où il revient. Bouzereau y cherche l'endroit exact où trouver ce que "
		"demande l'une de vos quêtes.")],
	"pnj:commandeur_de_montmartre": [renseigne(
		"ce_que_voient_les_patrouilles", "Ce que voient les patrouilles",
		"Thibaut de Clichy interroge les cavaliers qui rentrent. L'un d'eux connaît l'endroit exact où trouver ce que "
		"demande l'une de vos quêtes.")],
	"pnj:architecte_en_chef_de_la_cour_des_arches": [renseigne(
		"les_releves_de_la_cour", "Les relevés de la Cour",
		"Pierre de Montreuil déroule un relevé annoté dans la marge : l'endroit exact où trouver ce que demande l'une "
		"de vos quêtes.")],
	"pnj:hanse_de_l_eau": [remise(
		"le_prix_de_la_hanse", "Le prix de la Hanse",
		"Perrenelle Marcel raye un chiffre et en écrit un autre. Les marchands de Lutècia vous achètent et vous vendent "
		"au prix des gens de la Hanse.")],
	"pnj:grand_coesre": [renseigne(
		"les_yeux_de_la_cour", "Les yeux de la Cour",
		"Ragot siffle entre ses doigts ; trois gamins détalent. Le dernier revenu donne l'endroit exact où trouver ce "
		"que demande l'une de vos quêtes.")],
	# — Auxerre —
	"pnj:hugues_de_noyers": [renseigne(
		"les_forestiers_du_comte", "Les forestiers du comte",
		"Josselin de Chablis fait monter un forestier aux bottes crottées, qui connaît l'endroit exact où trouver ce "
		"que demande l'une de vos quêtes.")],
	"pnj:mahaut_de_vermenton": [remise(
		"le_prix_des_echevins", "Le prix des échevins",
		"Colin de Saint-Bris appose le petit sceau. Les marchands d'Auxerre vous achètent et vous vendent au prix des "
		"gens de la cité.")],
	"pnj:gautier_de_valcroix": [
		bureau("lieu:bureau_du_maitre_de_guilde_d_auxerre",
			   "Borin lève le bras qui barrait l'escalier : le bureau du maître vous est ouvert, quel que soit votre rang."),
		renseigne("les_anciens_du_bastion", "Les anciens du Bastion",
				  "Borin pose votre question à la grande table. Un ancien répond sans lever le nez de sa chope : "
				  "l'endroit exact où trouver ce que demande l'une de vos quêtes.")],
	"pnj:aymar_de_seignelay": [renseigne(
		"le_livre_des_descentes", "Le livre des descentes",
		"George Dourdan suit du doigt la colonne des retours : l'endroit exact où trouver ce que demande l'une de vos "
		"quêtes.")],
	"pnj:dame_eleonore_de_rochefort": [renseigne(
		"les_feuilles_de_route", "Les feuilles de route",
		"Gervais d'Appoigny sort les feuilles des derniers convois. Un charretier a noté l'endroit exact où trouver ce "
		"que demande l'une de vos quêtes.")],
	"pnj:reverend_malakor": [renseigne(
		"ce_qui_se_dit_aux_veillees", "Ce qui se dit aux veillées",
		"Hersende de Courson fait le tour des bancs. Quelqu'un connaît l'endroit exact où trouver ce que demande "
		"l'une de vos quêtes.")],
	"pnj:le_maitre_de_la_vente": [renseigne(
		"trois_coups_sur_un_tronc", "Trois coups sur un tronc",
		"Fanchon frappe trois coups, on lui répond plus loin sous les arbres. Les charbonniers vous donnent l'endroit "
		"exact où trouver ce que demande l'une de vos quêtes.")],
	# — Reykjavik —
	"pnj:thorkell_mani": [remise(
		"la_parole_du_gouverneur", "La parole du gouverneur",
		"Hallgerðr descend au marché avec un mot du gouverneur. Les marchands de Reykjavík vous achètent et vous "
		"vendent au prix des gens de la halle.")],
	"pnj:snorri_sturluson": [renseigne(
		"les_temoins_de_l_assemblee", "Les témoins de l'assemblée",
		"Njáll relit les dépositions de l'an passé. L'une donne l'endroit exact où trouver ce que demande l'une de vos "
		"quêtes.")],
	"pnj:hallveig_frodadottir": [
		bureau("lieu:la_halle_des_fumees_bureau_du_maitre",
			   "Karli vous fait signe de passer : le bureau de la maîtresse vous est ouvert, quel que soit votre rang."),
		renseigne("les_pistes_de_la_halle", "Les pistes de la Halle",
				  "Karli plante un couteau dans la carte clouée au mur : l'endroit exact où trouver ce que demande "
				  "l'une de vos quêtes.")],
	"pnj:gunnarr_hamundarson": [renseigne(
		"le_rapport_du_fort", "Le rapport du fort",
		"Þórdís Súrsdóttir rouvre les rapports descendus du volcan : l'endroit exact où trouver ce que demande l'une "
		"de vos quêtes y figure.")],
	"pnj:audr_de_hallgrimskirkja": [renseigne(
		"les_cairns_des_voies", "Les cairns des voies",
		"Erpr compte les cairns sur ses doigts, puis s'arrête à l'un d'eux : l'endroit exact où trouver ce que demande "
		"l'une de vos quêtes.")],
	"pnj:ari_thorgilsson": [renseigne(
		"le_livre_des_lieux", "Le livre des lieux",
		"Oddi souffle sur une page et la tourne vers vous : l'endroit exact où trouver ce que demande l'une de vos "
		"quêtes.")],
	"pnj:thorfinnr_karlsefni": [remise(
		"le_prix_des_grandes_maisons", "Le prix des grandes maisons",
		"Bjarni Herjólfsson vous passe au poignet un lien de laine teinte. Les marchands de Reykjavík le regardent, "
		"puis vous font le prix des grandes maisons.")],
	"pnj:thorgeirr_godi": [renseigne(
		"sous_la_peau_de_mouton", "Sous la peau de mouton",
		"Steinvör attend que Þorgeirr sorte de sous sa peau de mouton. Il nomme l'endroit exact où trouver ce que "
		"demande l'une de vos quêtes.")],
	"pnj:egill_skallagrimsson": [renseigne(
		"ceux_qui_courent_la_lande", "Ceux qui courent la lande",
		"Arinbjörn hume votre manche, sort, revient avec de la boue aux genoux. Il a l'endroit exact où trouver ce que "
		"demande l'une de vos quêtes.")],
	"pnj:le_fort_du_hraun": [renseigne(
		"les_guetteurs_du_hraun", "Les guetteurs du hraun",
		"Glaumr crie un nom dans une faille, et la faille répond. Les guetteurs donnent l'endroit exact où trouver ce "
		"que demande l'une de vos quêtes.")],
	# — Mu —
	"pnj:hemi_taurua": [renseigne(
		"la_ronde_du_bassin", "La ronde du bassin",
		"Tipene Kahurangi rappelle la dernière ronde. Un garde aux cheveux mouillés donne l'endroit exact où trouver ce "
		"que demande l'une de vos quêtes.")],
	"pnj:ra_mu": [remise(
		"le_jeton_du_conseil", "Le jeton du Conseil",
		"Tūwhare Ihimaera vous prête un jeton de nacre. Les marchands de Mu le retournent, puis vous font le prix des "
		"gens de la cité.")],
	"pnj:rongo_matiu": [remise(
		"le_prix_des_cristalliers", "Le prix des Cristalliers",
		"Aria Kōpūtai envoie un apprenti prévenir les étals. Les marchands de Mu vous achètent et vous vendent comme à "
		"quelqu'un du Siège.")],
	"pnj:whetu_arapeta": [renseigne(
		"les_plans_de_l_institut", "Les plans de l'Institut",
		"Rawiri Tane étale un plan et le tourne deux fois avant d'y poser le doigt : l'endroit exact où trouver ce que "
		"demande l'une de vos quêtes.")],
	"pnj:matiu_horomona": [renseigne(
		"les_equipes_de_la_lisiere", "Les équipes de la lisière",
		"Rangi Waiora attend la relève et pose votre question à chacun. Le dernier connaît l'endroit exact où trouver "
		"ce que demande l'une de vos quêtes.")],
	"pnj:tamahae_rangiora": [renseigne(
		"les_marques_des_galeries", "Les marques des galeries",
		"Hōne Parata lit les marques laissées à la craie par la garde : l'endroit exact où trouver ce que demande l'une "
		"de vos quêtes.")],
	"pnj:te_rangi_huatahi": [renseigne(
		"ce_que_rapportent_les_barques", "Ce que rapportent les barques",
		"Kiri Tawhai questionne ceux qui déposent leurs offrandes. Un pêcheur connaît l'endroit exact où trouver ce que "
		"demande l'une de vos quêtes.")],
	"pnj:le_courant": [renseigne(
		"les_oreilles_du_quai", "Les oreilles du quai",
		"L'Écaille laisse tomber trois mots à une vendeuse d'algues. On vous glisse l'endroit exact où trouver ce que "
		"demande l'une de vos quêtes.")],
}


def generer(par_id):
	"""→ (docs à livrer, personnalités) : les énigmes neuves, puis chaque personnalité relue, ses offres d'ici
	posées à la suite des siennes (rejouable : une offre de même clé est remplacée)."""
	persos = []
	for pid, neuves in OFFRES.items():
		if not influence.est_personnalite(par_id.get(pid)):
			sys.exit(f"ERREUR : {pid} n'est pas une personnalité du dump")
		doc = copy.deepcopy(sans_rev(par_id[pid]))
		cles = {o["cle"] for o in neuves}
		doc["influence"]["offres"] = ([o for o in doc["influence"]["offres"] if o["cle"] not in cles]
									  + copy.deepcopy(neuves))
		for o in doc["influence"]["offres"]:
			if (pid, o["cle"]) in RENDUS:
				o["rendus"] = dict(RENDUS[pid, o["cle"]])
		doc["influence"]["faveurs"] = copy.deepcopy(FAVEURS[pid])
		persos.append(doc)
	return copy.deepcopy(ENIGMES) + persos, persos


def verifier(par_id, docs, persos):
	"""Refuse ce qui casserait en jeu sans symptôme. On contrôle le monde APRÈS import."""
	monde = dict(par_id, **{d["_id"]: d for d in docs})
	connexions = [d for d in monde.values() if d.get("type") == "connection"]
	fautes = V.controler([d for d in docs if d.get("type") == "enigme"], par_id)

	def trouver(selecteur, fields=None):
		return [d for d in monde.values() if all(d.get(k) == v for k, v in selecteur.items() if not isinstance(v, dict))]

	def touchant(lieu):
		return [c for c in connexions if any(n.get("lieu") == lieu for n in c.get("nodes") or [])]

	noms_pris = {(d.get("nom") or "").lower() for d in monde.values() if d.get("type") == "pnj"}
	cibles = [o["objectif"]["cible"] for liste in OFFRES.values() for o in liste if o["objectif"]["type"] == "enigme"]
	if sorted(cibles) != sorted(e["_id"] for e in ENIGMES):
		fautes.append("chaque énigme a UNE offre, et une seule (elle ne se résout qu'une fois)")
	for doc in persos:
		b = doc["influence"]
		fautes += [f"{doc['_id']} : {f}" for f in influence.fautes_personnalite(doc)]
		for f in b["faveurs"]:
			lieu = monde.get(f.get("lieu")) or {}
			if f["type"] == "laissez_passer" and [set(c) for c in (lieu.get("acces") or {}).get("conditions") or []] \
					!= [{"rang_min"}]:
				fautes.append(f"{doc['_id']}/{f['cle']} : {f['lieu']} n'est pas gardé par le seul rang")
			if f["type"] == "remise" and not any(
					d.get("stock_vente") and d.get("lieu_parent") == b["cite"] for d in monde.values()):
				fautes.append(f"{doc['_id']}/{f['cle']} : aucun marchand à {b['cite']}")
		portes = touchant(b["cite"])
		cles = {o["cle"] for o in b["offres"]}
		fautes += [f"{doc['_id']}/{c} : `rendus` d'une offre absente du dump" for p, c in RENDUS
				   if p == doc["_id"] and c not in cles]
		for tpl in b["offres"]:
			# Une antichambre gardée va bien si l'offre exige déjà les mêmes quêtes (Siège d'Enmebulugga).
			ouvertes = {c.get("quete_reussie") for c in tpl.get("conditions") or []}
			for role in ("concerne", "autre", "pegre"):
				qui = (tpl.get("rendus") or {}).get(role)
				if not qui:
					continue
				if not influence.est_personnalite(monde.get(qui)):
					fautes.append(f"{doc['_id']}/{tpl['cle']} : {role} {qui} n'est pas une personnalité")
					continue
				salle = monde.get(monde[qui]["influence"]["antichambre"]) or {"acces": {"conditions": [{}]}}
				if any((c.get("quete_reussie") or {}).get("id") not in ouvertes
					   for c in (salle.get("acces") or {}).get("conditions") or []):
					fautes.append(f"{doc['_id']}/{tpl['cle']} : l'antichambre de {qui} est gardée")
		for tpl in b["offres"]:
			if tpl["cle"] not in {o["cle"] for o in OFFRES[doc["_id"]]}:
				continue
			obj, ou = tpl["objectif"], f"{doc['_id']}/{tpl['cle']}"
			if obj["type"] == "visite" and (monde.get(obj["cible"]) or {"acces": 1}).get("acces"):
				fautes.append(f"{ou} : {obj['cible']} absent ou gardé (bloc `acces`)")
			if tpl["etape_min"] == CONNU and not influence.est_personnalite(
					monde.get((tpl.get("perdant") or {}).get("personnalite"))):
				fautes.append(f"{ou} : offre « connu » sans perdant")
			if obj["type"] == "secours" and b["cite"] == MU:
				fautes.append(f"{ou} : Mu n'a pas de Guilde, aucun secours")
			if obj["type"] == "secours" and not secours.candidats(b["cite"], monde.get, trouver, touchant):
				fautes.append(f"{ou} : personne n'est jamais en péril autour de {b['cite']}")
			if obj["type"] == "chasse":
				espece, profil = monde.get(obj["cible"]) or {}, monde.get(obj["profil"]) or {}
				if not zones.profils_compatibles([profil], espece):
					fautes.append(f"{ou} : {obj['profil']} ne convient pas à {obj['cible']}")
				if not influence.construire_chasse(doc, tpl, monde.get, portes):
					fautes.append(f"{ou} : {obj['cible']} n'a aucune zone à portée de {b['cite']}")
			if obj["type"] == "escorte":
				for l in filter(None, (obj["destination"], (obj.get("rencontre") or {}).get("lieu"))):
					if l not in monde or monde[l].get("acces"):
						fautes.append(f"{ou} : {l} absent ou gardé (bloc `acces`)")
				for p in obj["proteges"]:
					if f"{p['prenom']} {p['nom']}".strip().lower() in noms_pris:
						fautes.append(f"{ou} : {p['prenom']} {p['nom']} existe déjà")
					if not p["nom"]:   # `escorte` replie un nom vide sur le prénom : « Ljótr Ljótr »
						fautes.append(f"{ou} : {p['prenom']} sans nom")
					if not os.path.exists(os.path.join(IMAGES, p["image"])):
						fautes.append(f"{ou} : portrait absent ({p['image']})")
			if obj["type"] == "enigme":
				for l in monde[obj["cible"]]["lieux"]:
					if l not in monde or monde[l].get("acces"):
						fautes.append(f"{ou} : {l} absent ou gardé (bloc `acces`)")
	return fautes


def delta(par_id, docs):
	return [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs, persos = generer(par_id)
	fautes = verifier(par_id, docs, persos)
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(map(str, fautes)))
	docs = delta(par_id, docs)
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
