# dev/ressorts_emotionnels_textes.py
# Textes des cinq moments (dev/gen_ressorts_emotionnels.py) : Auxerre, Lutècia, Rome, Yggdrasil, Enfer.
# Une réplique ajoutée à un arbre EXISTANT = S(id, label, texte, si, suites) ; un arbre NEUF = {noeud: (texte, [choix])}.
# Arbitrages : docs/archives/lore/personnages/20261225_ressorts_emotionnels.md.

Q_RECHERCHE = "quete:la_petite_du_lavoir"
Q_CAISSE = "quete:la_caisse_des_moineaux"
Q_DENONCER, Q_COUVRIR, Q_ROMPRE = (f"quete:la_page_du_guide_{x}" for x in ("denoncer", "couvrir", "rompre"))
ISSUES_GUIDE = (Q_DENONCER, Q_COUVRIR, Q_ROMPRE)
Q_CONVOI = "quete:escorte_convoi_de_lutecia"
Q_GRAVURE = "quete:celles_qui_gravent"
Q_PORTE = "quete:la_porte_de_saint_pierre"
Q_SOUCI = "quete:plantes_d_elise"
AFFAIRES = ("quete:le_dernier_empereur", "quete:le_prix_du_grain", "quete:le_banquet_des_derniers_jours",
			"quete:les_chambres_de_marozia", "quete:les_noms_effaces", "quete:le_sang_du_colisee", "quete:le_senat_des_absents")
AFFAIRES_MIN = 3   # Auteur : ses fautes se découvrent après trois des sept affaires

E_REGISTRE = "enigme:le_registre_des_guides"
CRISTAL = "item:cristal_de_mana_jaune"
PAGE = "item:page_du_registre_des_guides"
CRISTAUX = 20      # Auteur : vingt cristaux, un jour réel

AUXERRE, COUR = "lieu:auxerre", "lieu:la_cour_des_moineaux"
CATHEDRALE = "lieu:la_cathedrale_saint_etienne_d_auxerre"
TEMPLE = "lieu:temple_de_malakor"
COQ, CONSERVES = "lieu:le_coq_de_lutece", "lieu:la_maison_des_conserves"
SAINT_ANGE, AUDIENCE = "lieu:chateau_saint_ange", "lieu:salle_d_audience_de_saint_ange"
RIPA, RUELLE = "lieu:quai_aux_grains_de_ripa", "lieu:ruelle_des_porteuses_d_eau"
CAPITOLE, SEPT_TABLES = "lieu:porte_du_capitole", "lieu:la_table_des_sept_peches_du_palatin"
HAUT_ENFER = "lieu:haut_enfer"


def fait(q, oui=True):
	return {"id": q} if oui else {"id": q, "attendu": False}


def reussies(*oui, sauf=()):
	return {"quete_reussie": [fait(q) for q in oui] + [fait(q, False) for q in sauf]}


def S(id_, label, texte, si=None, suites=()):
	return {"id": id_, "label": label, "texte": texte, "si": si, "suites": list(suites)}


def C(id_, label, vers=None, si=None, **kw):
	return dict({"id": id_, "label": label}, **({"next": vers} if vers else {}), **({"condition": si} if si else {}), **kw)


def passage(lieu, **bornes):
	return {"passages": {"lieu": lieu, **bornes}}


OK = C("ok", "Revenir.", "accueil")
FIN = C("fin", "(S'éloigner.)", "fin")

# ═══ Auxerre — Églantine ════════════════════════════════════════════════════════════════════
AVANT = {"quete_active": fait(Q_RECHERCHE, False), "quete_reussie": fait(Q_RECHERCHE, False)}
PENDANT = {"quete_active": fait(Q_RECHERCHE)}
APRES = {"quete_reussie": fait(Q_RECHERCHE)}

ENFANT = {
	"accueil": ("Une petite elfe rousse, pieds nus, dans un manteau d'adulte dont le bas a pris toute la boue de la rue. Elle fait "
		"tourner une fleur d'églantine entre deux doigts et vous regarde venir.", [
		C("connait", "« On se connaît ? »", "connait", AVANT),
		C("village", "« Tu viens du village. »", "village", AVANT),
		C("petits", "« Et ces deux-là ? »", "petits", AVANT),
		C("fini", "« C'est fini. On rentre. »", "fini", PENDANT),
		C("noyer", "« Tu te souviens du noyer ? »", "noyer", PENDANT),
		C("bras", "« Fais voir ton bras. »", "bras", {**APRES, "quete_retard": fait(Q_RECHERCHE)}),
		C("dormir", "« Tu dors où ? »", "dormir", APRES),
		C("retour", "« Tu retournes dans les bois ? »", "retour", APRES),
		C("fin", "« À plus tard. »", "fin")]),
	"connait": ("« Le lavoir », dit-elle. Elle attend. « Tu tenais la corde. Moi, je tombais dedans. » Elle vous tend la fleur, la "
		"reprend avant que vous l'ayez touchée. « Églantine. Tu disais que c'était un nom qui pique. »", [
		C("grandi", "« Tu as grandi. »", "grandi"), OK]),
	"grandi": ("Elle regarde le bas de son manteau, puis vos bottes. « Toi aussi. » Elle réfléchit. « Surtout les bottes. »", [OK]),
	"village": ("« J'étais déjà là. » Du menton, elle montre la porte de la ville. « Quand on a su, je me suis assise en face, tous les "
		"matins. Pour voir qui arriverait. » Elle compte sur ses doigts. Elle s'arrête au premier. « Toi. »", [
		C("autres", "« Personne d'autre ? »", "autres"), OK]),
	"autres": ("« J'y vais encore, des fois. » Elle replie son doigt. « Le garde me garde un bout de pain. Il croit que je viens pour ça. »", [OK]),
	"petits": ("Derrière elle, deux enfants se sont arrêtés en même temps qu'elle. « Colin. L'autre, c'est Pie. Je leur ai rien demandé, ils "
		"suivent. » Elle baisse la voix. « On passe par le trou du rempart. Y a des noisettes, sous les feuillus. »", [
		C("danger", "« Il y a des loups, là-bas. »", "danger"), OK]),
	"danger": ("« On court vite. » Elle regarde les jambes de Pie, qui doit avoir cinq ans. « Moi, je cours vite. »", [OK]),
	"fini": ("Elle ne dit rien pendant un moment. Puis sa main attrape le bas de votre manche, et la garde. « T'as mis du temps. » Un "
		"peu plus loin : « Colin et Pie sont rentrés ? Je leur ai dit de courir. Je suis restée devant. »", [OK]),
	"noyer": ("« On n'avait pas le droit d'y monter. » Elle marche dans vos pas, exactement dans vos pas. « T'y montais quand même. Et "
		"c'est moi qu'on grondait, parce que je restais en bas à crier que t'y étais. »", [OK]),
	"bras": ("Elle remonte la manche jusqu'au coude, et la redescend aussitôt. Une bande serrée, du poignet à la saignée. Ses deux derniers "
		"doigts ne se ferment plus. « Ça a mordu avant que t'arrives. » Elle fait passer la fleur dans l'autre main. « C'est pas grave. "
		"J'en ai huit autres. »", [OK]),
	"dormir": ("« On a trouvé une cour, contre le rempart, en bas de la ville. Il manque un toit, mais il manque personne dessous. » Elle vous jauge. « Reviens quand "
		"tu seras quelqu'un, à la Guilde. Là, t'es encore trop comme nous. Les grands du coin, ils te verraient même pas. »", [
		C("grands", "« Quels grands ? »", "grands"), OK]),
	"grands": ("Colin ne balance plus sa jambe. « Ceux à qui elle est, la cour », dit Églantine. Elle arrache un pétale. « Ils ont dit qu'on s'arrangerait. »", [OK]),
	"retour": ("« Non. » Elle regarde Pie, qui regarde ailleurs. « Eux non plus. Je leur ai montré où c'était, le bruit. »", [OK]),
}

# Ajouts à l'arbre d'Hersende (sacristine, elle vouvoie)
HERSENDE_PROPOSE = ("Elle pose le chandelier. Contre le mur, un éclat de tuile porte trois noms à la craie. Deux sont rayés. « Le révérend me les laisse "
	"quand il change de marches. Les petits qui passent par le trou du rempart, et qu'on n'a pas revus à la cloche. » Son ongle s'arrête "
	"sur le dernier. « Églantine. Une elfe. Elle a renvoyé les deux autres en courant. »")
HERSENDE_REPROPOSE = ("« Un charbonnier l'a portée jusqu'ici, la dernière fois. Elle respirait. » Hersende gratte la tuile, là où le nom avait "
	"été rayé, puis récrit. « Elle a tenu une semaine. Ce matin, le trou du rempart était encore ouvert. »")
HERSENDE_OU = "« {direction}. Le charbonnier a vu un manteau trop grand entre les arbres, et il n'a pas osé quitter le chemin. » Elle essuie la craie de son pouce. « Il a honte. Il a laissé du bois. »"
HERSENDE_REFUS = "« Alors je demande aux charbonniers. Ils la ramènent, d'habitude. » Elle reprend son chandelier. Son ongle ne trouve plus la cire."
HERSENDE_ACCEPTE = ("Elle prend dans le pot une chandelle neuve, l'allume, et la pose à côté de la tuile. « Neuf heures, celle-là. Je les coule "
	"moi-même. » La flamme se redresse. « Après, il fera noir là-bas aussi. Ramenez-la ici. »")
HERSENDE_RELANCE = "Elle ne vous regarde pas : elle regarde la chandelle. « {direction}. Si elle est avec vous, laissez-la s'asseoir. Sinon, ne vous asseyez pas. »"
HERSENDE_MERCI = ("Le troisième nom est rayé. La chandelle est à côté, soufflée, avec un bon doigt de cire. « Je ne l'ai pas refondue. » Elle la range à "
	"part. « Elle est passée la prendre des yeux, hier. Elle a dit que c'était du gâchis. »")
HERSENDE_TARD = ("Le troisième nom est rayé. Il ne reste de la chandelle qu'une tache, sur la pierre. « J'ai bandé ce que j'ai pu. » Hersende frotte "
	"la tache, qui ne part pas. « Elle n'a pas pleuré. Elle m'a demandé si les deux petits avaient mangé. »")

RECHERCHE = {
	"id": Q_RECHERCHE, "titre": "La petite du lavoir",
	"description": "Églantine, une petite elfe de votre village, est restée sous les feuillus, hors des remparts d'Auxerre, pour laisser "
		"deux enfants s'enfuir. Retrouvez-la et ramenez-la vivante à Hersende, sur les marches du temple. Une enfant seule ne tient pas "
		"longtemps dans ces bois.",
	"destination": TEMPLE, "rencontre": {"lieu": AUXERRE, "zones": ["zone:foret_feuillus"]},
	"retard_min": 45,   # Auteur : trois quarts d'heure réels ; trop tard, elle est retrouvée blessée
	"proteges": [{"prenom": "Églantine", "nom": "", "race": "elfe", "sex": "F", "image": "", "description":
		"Une petite elfe rousse dans un manteau trop grand. Elle marche dans vos pas, exactement dans vos pas.",
		"en_retard": {"pv_depart": 0.15, "description": "Une petite elfe rousse. La manche gauche de son manteau est noire et raide, et elle la "
			"tient contre elle sans en parler."}}],
	"unique": True, "rang_min": {"cite": AUXERRE, "rang": "E"}, "recompenses": {"xp": 60, "cuivre": 0},
}

CAISSE_AVANT = {"quete_active": fait(Q_CAISSE, False), "quete_reussie": fait(Q_CAISSE, False)}
CAISSE_EN_COURS = {"quete_active": fait(Q_CAISSE)}
CAISSE_FAITE = {"quete_reussie": fait(Q_CAISSE)}
CAISSE_RATEE = {"quete_echouee": fait(Q_CAISSE)}
TIEDE = {"relation_min": {"lieux": [COUR], "seuil": 44}}   # part de 50 : une suite de refus la refroidit

CHEFFE = {
	"accueil": ("Églantine est assise sur un tonneau, près d'un brasero. Le manteau ne traîne plus par terre. Une fleur sèche est piquée à son "
		"col, et une demi-douzaine d'enfants font semblant de ne pas vous avoir vu entrer.", [
		C("cour", "« C'est donc ici. »", "cour"),
		C("bras", "« Et ta main ? »", "bras", {"quete_retard": fait(Q_RECHERCHE)}),
		C("ennuis", "« Tu ne me regardes pas. »", "ennuis", {**CAISSE_AVANT, "apport_offert": True}),
		C("rappel", "« La caisse… »", "rappel", {"apport_en_cours": True, "apport_possible": False}),
		C("remettre", "Poser les cristaux sur le tonneau.", None, {"apport_possible": True}, action={"service": "apport", "op": "remettre"}),
		C("fin", "« Je repasserai. »", "fin")]),
	"cour": ("« La cour des Moineaux. C'est Pie qui a trouvé le nom. » Pie, une tête de plus qu'avant, compte des croûtons et les range par taille. "
		"« On est onze. Personne dort dehors, personne mange en dernier deux jours de suite. » Un temps. « Sauf moi, mais c'est moi qui compte. »", [OK]),
	"bras": ("Elle ouvre et ferme trois doigts. Les deux autres restent où ils sont. « J'ai appris de l'autre côté. » Elle lance un caillou de "
		"la main droite, sans viser. Il sonne sur le seau, au fond de la cour. « Tu vois. Tu m'as rendu service. »", [OK]),
	"ennuis": ("« Sous la halle, derrière toi. Te retourne pas. » Elle sourit, comme si vous veniez de dire quelque chose de drôle. « Il est là "
		"depuis ce matin. Une caisse est passée par ici, et elle est repartie plus légère. Pas par nous. » Elle pousse une braise du pied. "
		"« Il dit que si. »", [
		C("combien", "« Combien ? »", "combien"), C("plus_tard", "« Pas maintenant. »", "accueil")]),
	"combien": ("« Vingt cristaux. Les jaunes. » Elle le dit très vite. « Dans douze nuits. » Un des petits a cessé de jouer. « T'es la seule personne "
		"que je connaisse qui sort de la Guilde sans qu'on lui demande ce qu'elle a dans les poches. Moi, je t'ai jamais rien demandé. » Elle "
		"regarde ailleurs. « Même au lavoir. »", [
		C("sinon", "« Et sinon ? »", "sinon"),
		C("accepter", "« Tu les auras. »", None, {"apport_offert": True}, action={"service": "apport", "op": "accepter"}),
		C("refuser", "« Il faut que je réfléchisse. »", "accueil")]),
	"sinon": ("« Sinon rien. » Elle rajuste les bandes de ses poignets. Le nœud est déjà fait ; elle le refait. « On déménagera. »", [
		C("accepter", "« Tu les auras. »", None, {"apport_offert": True}, action={"service": "apport", "op": "accepter"}),
		C("refuser", "« Il faut que je réfléchisse. »", "accueil")]),
	"accepte": ("Elle hoche la tête, une fois. « Achète, trouve, je veux pas savoir. » Puis, sans bouger les lèvres : « Tout ce qui sort de la mine dort "
		"à Saint-Étienne avant le convoi. Des piles hautes comme l'ogre qui les garde. La nuit, il est tout seul. » Elle souffle sur ses doigts. « La nuit, moi, je "
		"suis sous le porche. Je dis ça. »", [C("voler", "« Voler les Paladins ? »", "voler"), C("fin", "(Quitter la cour.)", "fin")]),
	"voler": ("« Ils les comptent à l'arrivée. Pas au départ. » Elle hausse les épaules, et le manteau d'homme les hausse un peu après elle. « Je "
		"t'oblige pas. J'ai jamais obligé personne. »", [
		C("fin", "(Quitter la cour.)", "fin")]),
	"rappel": ("« Encore {reste}. » Sous la halle, quelqu'un tousse. « Avant les douze nuits. Le jour, je suis ici. La nuit, sous le porche de "
		"Saint-Étienne. »", [OK]),
	"remis": ("Elle les recouvre du manteau avant d'avoir fini de compter. Puis elle compte quand même, dessous, à tâtons. Vingt. Elle en fait passer un "
		"dans sa manche, le sort, l'y remet. « Pie. Va dire au monsieur qu'on déménage pas. » Quand Pie est loin, elle garde la main à plat sur la "
		"bosse que fait le manteau. « Je t'ai dit merci, pour les bois ? » Elle réfléchit. « Bon. Ben voilà. »", [C("fin", "(La laisser compter.)", "fin")]),
	# Réussite : elle redemande à chaque rencontre ; les refus refroidissent l'accueil, sans autre suite.
	"demande": ("« Ah. Justement. » Églantine se pousse pour vous faire une place sur le tonneau. « T'en aurais pas un, ou deux ? Des jaunes. C'est pour "
		"Colin, il a trouvé quelqu'un qui… enfin. C'est la dernière fois. » Ils sont quatorze autour du brasero, maintenant.", [
		C("donner", "Lui donner un cristal jaune.", None, {"rachat_possible": True}, action={"service": "rachat", "op": "vendre", "item": CRISTAL}),
		C("refuser", "« Pas aujourd'hui. »", "refus"),
		C("halle", "« Il n'y a plus personne, sous la halle. »", "halle", dict(TIEDE)),
		C("fin", "« Je ne fais que passer. »", "fin")]),
	"donne": ("Elle le regarde contre le jour, un œil fermé, comme une marchande. Puis elle vous met une pièce de cuivre dans la main et referme vos doigts "
		"dessus. « On vole pas les gens, ici. »", [
		C("encore", "Lui en donner un autre.", None, {"rachat_possible": True}, action={"service": "rachat", "op": "vendre", "item": CRISTAL}),
		C("fin", "« À la prochaine. »", "fin")]),
	"rien": ("« T'as les poches vides ? » Elle les tâte quand même. « Bon. La prochaine fois. »", [C("fin", "« La prochaine fois. »", "fin")]),
	"refus": ("« C'est rien. » Elle se remet au milieu du tonneau. « Je demandais comme ça. »", [C("fin", "(La laisser.)", "fin")]),
	"halle": ("« Il vient plus. C'est moi qui passe le voir. » Elle tourne la fleur sèche à son col. « Il dit que j'ai la tête sur les épaules. » Les "
		"petits se sont tus. « Quoi ? Il faut bien que quelqu'un y aille. »", [C("retour", "« Rien. »", "demande")]),
	"demande_froide": ("Églantine ne descend pas du tonneau. « T'as des jaunes ? » Elle connaît la réponse, et regarde déjà le suivant. « Un ou deux. Je "
		"demande, on sait jamais. »", [
		C("donner", "Lui donner un cristal jaune.", None, {"rachat_possible": True}, action={"service": "rachat", "op": "vendre", "item": CRISTAL}),
		C("refuser", "« Non. »", "refus"),
		C("fin", "(Passer.)", "fin")]),
	# Échec : un œil en moins, et la rancœur.
	"borgne": ("Églantine est debout devant le brasero, les bras croisés. Un bandeau lui barre l'œil gauche. Derrière elle, les petits se sont serrés "
		"les uns contre les autres. Sa fleur n'a plus que deux pétales. « Douze nuits », dit-elle.", [
		C("oeil", "« Ton œil… »", "oeil"), C("cristaux", "« Je n'ai pas pu. »", "cristaux"),
		C("reste", "« Tu as besoin de quelque chose ? »", "reste"), C("fin", "(Repartir.)", "fin")]),
	"oeil": ("« Un par caisse. C'est ce qu'il a dit. Il est correct, il m'a laissé choisir lequel. » Elle ne porte pas la main au bandeau. « J'ai gardé celui "
		"qui voit la porte. »", [C("ok", "Revenir.", "borgne")]),
	"cristaux": ("« T'as pas pu. » Elle répète les mots l'un après l'autre, comme on compte la monnaie. « La treizième nuit, Pie est resté devant l'entrée "
		"de la cour. Il disait que tu courais vite. »", [C("ok", "Revenir.", "borgne")]),
	"reste": ("« Non. » Elle a répondu avant la fin de votre phrase. Puis elle prend le croûton que Pie lui tend, le casse en deux, et lui en rend le plus "
		"gros morceau. « On s'est arrangés. »", [C("ok", "Revenir.", "borgne")]),
}

CAISSE = {
	"id": Q_CAISSE, "titre": "La caisse des Moineaux",
	"description": "Églantine doit vingt cristaux de mana jaunes à un homme qui attend sous la halle. Elle a douze nuits d'Auxerre pour les rendre. "
		"Trouvez-les comme vous voudrez, et portez-les-lui à la cour des Moineaux, de jour.",
	"item": CRISTAL, "quantite": CRISTAUX, "unique": True, "expire_h": 24, "recompenses": {"xp": 250, "cuivre": 0}, "rang": "C",
}

# Le vol : (nœud, texte, libellé de confirmation, stat, difficulté) — un échec mène à `pris`.
VOL_INTRO = ("Sous le porche, le manteau d'Églantine a la couleur de la pierre. « L'ogre est au fond, tout seul. Il empile. Quand il soulève, il "
	"souffle, et là, il entend plus rien. » Elle pousse la petite porte du bout des doigts. Un trait de lune entre dans la nef. « Je tousse si on "
	"vient. Une fois, c'est un chat. Deux fois, tu cours. »")
VOL = [
	("bas_cote", "Le bas-côté sent la cire et la corde. À gauche, des bâts empilés ; à droite, un banc qu'on a tiré en travers, exprès. Au-delà, un "
		"trousseau pend à un clou, et il bouge un peu dans le courant d'air. Au fond, un souffle, un choc de bois, puis plus rien.", 15),
	("nef", "Une première pile attend sous une bâche, à l'écart, toutes les cires tournées vers la porte. Entre elle et vous, dix pas de dalles nues, "
		"et une lampe à huile posée au milieu. On l'a remplie ce soir. L'ogre a le dos tourné.", 20),
	("caisses", "Sous la bâche, le bois est tiède. La quatrième caisse a déjà été ouverte : le clou tourne sans grincer. Il y en a trois autres "
		"au-dessus d'elle.", 25),
]
VOL_ENTRER = 15
VOL_CHANCE = ("cire", "Le couvercle se lève. Sous la paille, la lumière jaune vous monte aux poignets. Au fond de la nef, on n'entend plus empiler.", 20)
VOL_REVEIL = [
	("marches", "Un pas. Puis un autre, lourd, sur les dalles. Une lanterne vient, et l'ombre d'un tablier avec elle. Il reste un pilier, et votre "
		"main est encore dans la caisse.", 40),
	("pilier", "« Le vent », dit une grosse voix. Elle n'a pas l'air d'y croire. La lanterne fait le tour de la pile. Elle s'arrête à un sceau, "
		"le tourne du côté de la porte, repart vers vous.", 45),
]
VOL_TAS = ("Au fond, il soulève de nouveau, et souffle. La paille est retombée dans la caisse, et la lumière avec elle. Vingt y tiennent dans un sac, sans "
	"tinter, si on les serre.")
VOL_PRIS = ("Une main se pose sur votre épaule. Elle la couvre tout entière. « Doucement », dit Gervais. Il ne vous demande rien. Il regarde vos mains, puis "
	"la caisse, et vous conduit jusqu'au parvis comme on reconduit quelqu'un qui s'est trompé de porte. « Je vais devoir le dire. » La petite porte "
	"se ferme. Deux fenêtres s'éclairent. Sous le porche, il n'y a plus personne.")
VOL_ATTENTE = "Le manteau, sous le porche, ne se détache pas de la pierre. « Pas cette nuit. Il a tiré un tabouret contre la porte. » Un silence. « Il a un livre. Il lit pas vite. »"
VOL_FAIT = ("Vingt. Le sac pèse à peine plus qu'une miche, et il tiédit contre votre hanche. Vous remettez la paille, le couvercle, le clou qui tourne. Le "
	"bruit des caisses n'a pas changé. Dehors, Églantine n'a pas toussé. Elle regarde le sac, puis vous, un peu plus longtemps. « Demain, dit-elle. À la cour. »")
VOL_CHARGE = "Le sac ne passerait pas entre les bâts. Il faut d'abord vous délester."
VOL_DEHORS = "« File. » Elle a déjà remonté son col. « On s'est pas vus. »"

# ═══ Lutècia — Colombe, Marjolaine ══════════════════════════════════════════════════════════
COLOMBE = [
	S("milo", "« Vous étiez la sœur de Milo. »", "Elle finit de fermer son pot. Le couvercle fait trois tours ; elle lui en fait faire un quatrième. "
		"« Je suis. » Sous le comptoir, il y a quatre bols, et trois ont servi. « Le soir, j'en sors un de trop. Je le range. Le lendemain, il est sorti. »",
		reussies(Q_CONVOI), [
		S("bornes", "« Il parlait des routes. »", "« C'est ma faute. » Un peu de sel est tombé sur le bois ; elle y trace un trait, puis un autre. « Je lui ai appris "
			"à lire sur les bornes. On n'avait que ça. Il a su “Rhemi” avant de savoir “maman”. » Elle efface du plat de la main. « Alors, forcément. Il a voulu "
			"voir la suivante. »"),
		S("fin_vraie", "« J'étais du convoi. »", "« Je sais. J'attendais que vous le disiez. » Elle retourne l'écriteau de la porte, essuie un tabouret, et vous "
			"le pousse. « On m'a raconté trois fois. Trois fois, il n'a pas souffert. » Elle s'assied de l'autre côté, les mains sur les genoux. « Vous y étiez, "
			"vous. Racontez-moi la fin. »", None, [
			S("raconter", "(Raconter, sans rien ôter.)", "Elle vous écoute jusqu'au bout. À un endroit, ses lèvres bougent en même temps que les vôtres. Quand vous "
				"vous taisez, elle demande : « Il a dit quelque chose ? » Vous le lui dites. Vous deviez lui raconter la route, à lui, en premier. « Alors vous "
				"lui devez une histoire. » Elle se lève, sort le quatrième bol, et le laisse sur la table. « Moi, j'ai le temps. »"),
			S("adoucir", "« Il n'a pas souffert. »", "« Quatre », dit Colombe. Elle retourne l'écriteau de la porte. Une cliente attendait ; elle lui sourit, lui tend "
				"un pot, compte la monnaie sans se tromper. Quand vous sortez, elle vous glisse un bocal de cornichons. « Il les aimait. Revenez, un jour où vous "
				"aurez le temps. »")]),
	])]

MARJOLAINE = {
	"accueil": ("Au bout du banc, près de l'âtre, une adolescente au tablier vert trop long recopie une étiquette dans un carnet. Il y a une chaise libre devant les "
		"pots. Elle a pris le banc. Elle lève la tête au bruit de la porte, puis la baisse. « Pardon. Je peux vous aider ? Enfin… je peux essayer. »", [
		C("carnet", "« Qu'est-ce que vous recopiez ? »", "carnet"),
		C("elise", "« Vous travailliez avec Élise ? »", "elise"),
		C("souci", "« Les fleurs de souci, sur la table… »", "souci", {"quete_reussie": fait(Q_SOUCI)}),
		C("fin", "(La laisser à son carnet.)", "fin")]),
	"carnet": ("« Le sien. Elle écrivait vite, et elle sautait des mots. » Elle tourne la page vers vous. À gauche, une main pressée ; à droite, une autre, "
		"très droite. Les pages de droite s'arrêtent au milieu du carnet. « Là, elle a mis : “jamais plus de trois, sinon”. » Marjolaine cherche dans la marge. "
		"« Sinon quoi ? »", [C("demander", "« Vous pourriez demander. »", "demander"), OK]),
	"demander": ("« L'apothicaire dit que ça purge. La cuisinière dit que ça endort. » Elle trempe sa plume. « Alors j'en mets deux. »", [OK]),
	"elise": ("« Marjolaine. Son apprentie. » Elle lisse son tablier ; l'ourlet a été repris deux fois, et il traîne encore. « Je voulais porter le panier, ce "
		"matin-là. Elle a dit : “Reste tenir la boutique.” » Elle regarde la table, les six pots, la chaise. « C'est même pas une boutique. »", [
		C("rester", "« Et vous êtes restée. »", "rester"), OK]),
	"rester": ("« Elle a dit : “À tout à l'heure.” » Un client tousse, à l'autre bout de la salle. Marjolaine est déjà debout, un pot dans la main. Elle lit "
		"l'étiquette, la relit, et y va.", [OK]),
	"souci": ("« C'était vous. » Elle va chercher un bouquet pendu à la poutre, la tête en bas. « Je les ai laissées trois jours sur la table. J'osais pas. Elles "
		"commençaient à noircir. » Un pétale orange lui reste au doigt. « Elle aurait crié. Alors je les ai mises à sécher. »", [OK]),
}

# ═══ Enfer — Élise reste (seconde visite des Limbes) ════════════════════════════════════════
ELISE = [
	S("asseoir", "(Vous asseoir à côté d'elle.)", "Ses mains s'arrêtent, et cette fois elles ne reprennent pas. Elle les pose à plat sur la pierre. « Je ne suis pas "
		"rentrée, ce matin-là. » Elle attend un peu, comme on laisse infuser. « Le panier était plein, et j'ai entendu quelque chose derrière moi. J'ai fait le tour. "
		"Je n'arrive jamais à la soupe. »", passage(HAUT_ENFER, min=2), [
		S("ramener", "« Je peux vous ramener. »", "« Où ? » Elle vous laisse chercher. « Au Coq, il y a une chaise. J'espère bien que quelqu'un s'est assis dessus. » De "
			"l'autre côté de la plaine, une ombre s'est levée, a fait trois pas, et ne sait plus. Élise la suit des yeux. « Il en arrive tous les jours. Ils ne savent "
			"pas où ils sont. Il faut quelqu'un pour leur demander s'ils boitent. »", None, [
			S("panser", "« Personne ne saigne, ici. Vous l'avez dit. »", "« Non. » Elle se lève, et secoue de son tablier des herbes qui n'y sont pas. « Ça ne les empêche "
				"pas d'avoir mal quelque part. » Elle vous regarde des pieds à la tête, une dernière fois. « Je reste. Ce n'est pas toi qui me laisses, tu m'entends ? "
				"C'est moi qui ai du monde. »")]),
		S("marjolaine", "« Marjolaine tient toujours la table. »", "« Elle met trop peu de tout. Elle a peur de ses mains. » Élise plie les doigts, comme sur un manche "
			"de cuiller. « Jamais plus de trois, sinon ça ne fait que dormir. Voilà. J'avais oublié de l'écrire. » Elle cherche encore. « Et qu'elle raccourcisse ce "
			"tablier. »"),
		S("bientot", "« À tout à l'heure ? »", "Elle rit, le petit rire sec du Coq. « Non. » Elle a déjà un pas vers l'ombre qui tourne en rond, là-bas. « Prends ton temps. »"),
	])]

# ═══ Yggdrasil — Aélis s'arrête ═════════════════════════════════════════════════════════════
AELIS_ARRET = S("arret", "« Vous remontez avec moi ? »", "Elle regarde la première branche, longtemps, la main sur son compas ouvert. Puis elle le referme. Le petit bruit "
	"porte jusqu'à l'autre rive. « Non. » Elle sourit en le disant. « J'ai marché avec vous jusqu'où je savais mesurer. Au-dessus, ce n'est plus Telluris qu'on apprend. "
	"Je crois que c'est vous. »", reussies(Q_GRAVURE), [
	S("vie", "« Vous avez cherché cela toute votre vie. »", "« J'ai cherché où elles habitaient. Qui tenait le couteau. Combien de fois. » Elle fait tourner le copeau dans ses "
		"doigts. « Là-haut, on ne demande pas combien. Et la seule question que j'y porterais, c'est la vôtre. » Elle referme la main dessus. « Je n'ai rien fait pour "
		"qu'on m'y réponde. »"),
	S("verite", "« Et si la vérité était là-haut ? »", "« Peut-être. » Elle a de l'eau jusqu'aux genoux, et ne s'en occupe pas. « La vérité n'est pas forcément une victoire. » "
		"Elle rattache la corde à votre ceinture, vérifie le nœud, tire dessus. « Redescendez quand même. »"),
	S("babylone", "« Qu'allez-vous faire ? »", "« Ce que je sais faire. » Ses yeux sont revenus aux racines, aux trois trouées de lumière entre elles. « Celle-ci n'a pas été bâtie, et "
		"pourtant elle tient. J'aimerais savoir sur combien de dehors une porte peut ouvrir. À Babylone, il y a une tour dont on n'a jamais compté les étages. » Elle tousse, "
		"et ce n'est pas le froid. « Venez. Pas pour vous, cette fois. Pour porter la caisse. »", None, [
		S("viendrai", "« Je porterai la caisse. »", "« Elle est lourde. » Elle a répondu trop vite. Elle essuie le compas à sa manche, qui est trempée, et le mouille davantage. « Quand "
			"vous en aurez fini avec votre arbre. Je ne pars pas sans avoir séché. »"),
		S("plus_tard", "« Pas tout de suite. »", "« Non. Pas tout de suite. » Elle montre la branche du menton. « Elle est à Babylone depuis plus longtemps que vous et moi. Elle attendra "
			"bien que vous ayez fini de monter. »")]),
])

# ═══ Rome — Pasquino ════════════════════════════════════════════════════════════════════════
GUIDE_LIBRE = {"quete_reussie": [fait(q, False) for q in (*ISSUES_GUIDE, Q_PORTE)]}
A_LU = {"enigme_resolue": {"id": E_REGISTRE}}

PASQUINO = {
	"accueil": ("Un Félin barbu, dans une toge pourpre un peu trop propre pour la rue, fait tourner un trousseau autour de son doigt. Il l'arrête avant que les clés ne "
		"sonnent. « Vous voilà. Par ici, on évite la file. »", [
		C("direction", "« Où se trouve… ? »", "direction_demande"),
		C("cles", "« Toutes ces clés ? »", "cles"),
		C("colisee", "« Vous venez au Colisée ? »", "colisee"),
		C("familles", "« Vous connaissez tout le monde. »", "familles"),
		C("ripa", "« Le quai aux grains, on y vole ? »", "ripa", passage(RIPA, min=1)),
		C("ruelle", "« La ruelle des Porteuses-d'Eau… »", "ruelle", passage(RUELLE, min=1)),
		C("registre", "« J'ai lu le registre des guides. »", "registre", {**A_LU, **GUIDE_LIBRE}),
		C("rappel", "« Cette page… »", "rappel", {"apport_en_cours": True, "apport_possible": False}),
		C("remettre", "Lui rendre la page.", None, {"apport_possible": True}, action={"service": "apport", "op": "remettre"}),
		C("couvert", "« On continue ? »", "couvert", {"quete_reussie": fait(Q_COUVRIR)}),
		C("fin", "« Je connais le chemin. »", "fin")]),
	"cles": ("« Celle-ci, un cellier. Celle-ci, une veuve. Celle-ci… » Il la retourne. « Une porte qui n'existe plus, mais le mur est resté poli avec moi. » Il pousse, à côté de "
		"vous, un volet que vous aviez pris pour de la pierre. Derrière, un escalier, de l'air frais. « Après vous. C'est offert. »", [
		C("qui", "« Qui vous les donne ? »", "qui"), OK]),
	"qui": ("« On ne me les donne pas. On me les laisse. » Le trousseau repart autour du doigt. « Une maison qui vous confie sa petite porte vous demande toujours, un jour, de "
		"regarder ailleurs. C'est le loyer. »", [OK]),
	"colisee": ("Ses oreilles se couchent, puis se redressent. « Trop de bruit pour moi. Allez-y. Je connais. »", [C("raison", "« Vous y êtes déjà entré ? »", "raison"), OK]),
	"raison": ("« Jusqu'à la grille. » Il examine une clé, qui n'a rien. « On m'attend toujours dehors. Je veux dire : c'est moi qui attends. »", [OK]),
	"familles": ("« Les Colonna saluent. Les Frangipani comptent. Les Pierleoni se souviennent. » Il ajuste un pli de sa toge. « Moi, je rends service, et on oublie que c'est moi. C'est "
		"le métier. »", [C("pape", "« Et le pape ? »", "pape"), OK]),
	"pape": ("« Il m'a fait venir, il m'a regardé, il a dit : “Celui-là.” » Il a l'air content, et il cherche encore pourquoi. « Il y avait de meilleurs guides sur le banc. »", [OK]),
	"ripa": ("« On y compte mal. Ce n'est pas la même chose. » Il salue un débardeur, qui change de trottoir. « Ne posez pas la question à voix haute. À Ripa, les gens tombent à l'eau. »", [OK]),
	"ruelle": ("« Vieilles maisons. Bois sec. » Il a dit cela trop vite, et il sourit pour le rattraper. « Je n'y mène personne. Il n'y a rien à voir. »", [OK]),
	"registre": ("Le trousseau ne tourne plus. « Quelle page ? » Vous le lui dites. Il hoche la tête, lentement, comme s'il vérifiait une addition. « Onze. Vous en avez trouvé onze ? » Il se "
		"gratte la barbe. « Moi, j'en comptais neuf. »", [
		C("noms", "« C'étaient des gens. »", "noms"),
		C("argent", "« Combien, pour ne rien dire ? »", "argent"),
		C("rendre", "« Reprenez cette page. »", "propose", {"apport_offert": True}),
		C("fin", "(Le planter là.)", "fin")]),
	"noms": ("« On me demandait un nom. N'importe lequel, disait-on. Les jours où je n'en avais pas, on écrivait le mien. » Il regarde ses mains, qui n'ont rien. « J'ai la voix douce. On me suit. "
		"À la grille, ils me disaient merci. »", [C("ok", "Revenir.", "registre")]),
	"argent": ("« Trente, le grain. Dix, le feu. L'eau, on m'a payé d'une toge. » Il lisse le pourpre du plat de la main, sans avoir l'air de le remarquer. « J'aurais dit quoi, et à qui ? Ceux à "
		"qui on se plaint étaient ceux qui payaient. »", [C("ok", "Revenir.", "registre")]),
	"propose": ("Il ne tend pas la main. « Sans elle, il ne reste que le registre, et Othon sait compter jusqu'à quarante. » Il réfléchit. « Vous auriez un guide pour toujours. Et je ne vous "
		"demanderais jamais, un jour, de regarder ailleurs. » Une bourse a glissé de sa manche. « Enfin. Une seule fois. »", [
		C("accepter", "« Une seule fois. »", None, {"apport_offert": True}, action={"service": "apport", "op": "accepter"}),
		C("refuser", "« Je n'ai pas décidé. »", "accueil")]),
	"accepte": ("Il a fermé les yeux à demi. « Vous l'avez sur vous ? »", [
		C("remettre", "Lui rendre la page.", None, {"apport_possible": True}, action={"service": "apport", "op": "remettre"}),
		C("fin", "« Plus tard. »", "fin")]),
	"rappel": ("« Je n'ai pas la page. Donc rien n'est fait. » Il sourit à quelqu'un, derrière vous. « Continuons à marcher, voulez-vous. »", [OK]),
	"remis": ("Il ne la lit pas. Il la déchire dans le sens des lignes, soigneusement, et mange le coin où il y a son nom. Le reste part dans le Tibre, ou dans un caniveau qui y va. « Voilà. » Il "
		"choisit une clé. Il la tient à l'endroit, puis à l'envers. « Où voulez-vous aller ? »", [C("fin", "(Prendre la bourse.)", "fin")]),
	"couvert": ("« Bien sûr. » Il marche désormais un pas derrière vous, et non devant. « Les Colonna vous saluent. Ils ne vous connaissent pas encore, mais je leur ai dit que vous étiez "
		"quelqu'un de bien. »", [OK]),
	"direction_demande": ("« Dites un nom, ou dites ce qu'il vous faut. Un temple, un lit, une lame. Rome a trois de chaque, et deux mentent. »", [
		C("direction_chercher", "Demander", None, None, saisie=True, action={"service": "direction"}), C("direction_annuler", "« Rien, finalement. »", "accueil")]),
	"direction_trouve": ("« {lieu} ? C'est {direction}. Dites que vous venez de ma part. » Il se ravise. « Ou ne le dites pas. »", [
		C("direction_encore", "« Et un autre ? »", "direction_demande"), C("direction_merci", "« Merci. »", "fin")]),
	"direction_proche": ("« “{recherche}” ? » Il goûte le mot. « Vous voulez dire {suggestions}. »", [
		C("direction_encore", "« Un autre endroit. »", "direction_demande"), C("direction_merci", "« Laissez. »", "fin")]),
	"direction_inconnu": ("« “{recherche}” ? » Il passe ses clés en revue. « Pas ici. Ou alors on ne m'a pas laissé la clé, et cela m'inquiéterait. »", [
		C("direction_encore", "« Un autre endroit. »", "direction_demande"), C("direction_merci", "« Laissez. »", "fin")]),
	"direction_type_propose": ("« “{recherche}” ? Vous cherchez : {type} ? »", [C("direction_type_non", "« Non. »", "direction_type_inconnu")]),
	"direction_type_inconnu": ("« Rome a tout, sauf ça. »", [
		C("direction_encore", "« Un autre endroit. »", "direction_demande"), C("direction_merci", "« Laissez. »", "fin")]),
}
DIRECTION = {"noeuds": {k: f"direction_{k}" for k in ("trouve", "proche", "inconnu", "type_propose", "type_inconnu")}}
# Où il attend le joueur : partout, SAUF au Colisée et à Saint-Pierre (Auteur).
PASQUINO_LIEUX = [SAINT_ANGE, CAPITOLE, RIPA, RUELLE, "lieu:curie_du_senat", "lieu:chantier_du_triomphe", "lieu:maison_des_lampes_de_suburre",
				  "lieu:bibliotheque_du_senat", "lieu:salle_du_grand_banquet"]

ENIGME = {
	"_id": E_REGISTRE, "type": "enigme", "nom": "Le registre des guides", "famille": "deduction", "lieux": [SAINT_ANGE], "bouton": True,
	"texte": "Sur la table du corps de garde, un grand registre est resté ouvert à la quarantième page. Une ligne par étranger, une colonne par guide. Vous avez traîné dans assez "
		"d'affaires, à Rome, pour en reconnaître les noms. Que dit la colonne de Pasquino ?",
	"elements": {"indices": [
		{"id": "sorties", "label": "Les entrées et les sorties", "fait": "Onze étrangers confiés à Pasquino depuis l'hiver. Aucun n'a signé sa sortie. Les autres guides n'en ont perdu qu'un, et c'était de fièvre."},
		{"id": "grille", "label": "La dernière étape", "fait": "Pour les onze, la même mention, d'une petite écriture : « Laissé à la grille du Colisée. »"},
		{"id": "demandes", "label": "Les demandes jointes", "fait": "Des billets épinglés, sans signature, sur du beau papier. « Un qui n'ait pas de famille en ville. » « Un qui ne parle pas la langue. »"},
		{"id": "recus", "label": "Trois reçus pliés", "fait": "« Trente, pour n'avoir pas vu les barges. » « Dix, pour ne mener personne dans la ruelle avant la fin du banquet. » « Une toge, pour l'eau. »"},
		{"id": "solde", "label": "Sa solde", "fait": "Neuf deniers par lune, comme les autres guides. Versée à l'heure."},
		{"id": "marge", "label": "Une croix dans la marge", "fait": "À côté de votre ligne, à l'encre fraîche, une petite croix. L'encre est celle des lettres du pape."},
	], "conclusions": [
		{"id": "negligent", "label": "Il perd ses voyageurs : c'est un mauvais guide, rien de plus."},
		{"id": "menace", "label": "On vole les étrangers au Colisée, et il n'ose pas le dire au château."},
		{"id": "vend", "label": "Il livre ceux que les familles demandent, il fournit l'arène, et il s'est fait payer pour taire le reste."},
	]},
	"solution": {"conclusion": "vend", "indices": ["sorties", "grille", "demandes", "recus"], "seuil": 3},
	"reussite": "Onze lignes, onze fois la même grille. Au bas de la colonne, quelqu'un a fait le total, puis l'a gratté. Votre ligne est la douzième. Derrière vous, la plume d'Othon ne court plus. « On m'a "
		"dit de le laisser ouvert », dit-il.",
	"echec": "La colonne dit autre chose. Vous reprenez à la première ligne.",
	"commentaires": [
		{"quand": "examen:demandes", "qui": {"vocation": "voleur"}, "texte": "« Pas de famille, pas la langue. Moi aussi, c'est ceux-là que je choisirais. »"},
		{"quand": "examen:recus", "qui": {"vocation": "marchand"}, "texte": "« Des reçus ? Pour ça ? Il s'attendait à devoir se défendre un jour. »"},
		{"quand": "echec", "qui": {"vocation": "lettre"}, "texte": "« Ne lisez pas les noms. Lisez ce qui est pareil. »"},
	],
}
PAGE_DOC = (PAGE, "Page du registre des guides", "La quarantième page du registre du Château Saint-Ange, détachée proprement. Onze noms d'étrangers dans la colonne de Pasquino, onze fois la même "
	"grille. Le douzième nom est le vôtre.")

PAGE_LIBRE = {**A_LU, **GUIDE_LIBRE}
OTHON = {"label": "« Il manque quelque chose, à cette page. »",
	"fait": "« Quoi ? » Il se penche. Il lit la colonne jusqu'en bas, et reste penché. Puis il détache la page, sans se presser, et la pose au bord de la table, de votre côté. Il compte celles qui restent. "
		"« Trente-neuf. » Il l'écrit.",
	"trop": "« Vous n'avez plus une main libre. Posez quelque chose. »"}

# Les trois issues, chacune chez un PNJ sans apport. `accepte` propose aussitôt de remettre : la page est au sac.
JUNIA = {"q": Q_DENONCER, "titre": "La page du guide : la crier",
	"description": "Junia garde les oies du Capitole, celles qu'on entend de toutes les collines. Donnez-lui la page de Pasquino, et tout Rome saura les onze noms. On ne reprend pas un cri.",
	"recompenses": {"xp": 200, "cuivre": 0},
	"label": "« J'ai une page à faire lire. »",
	"propose": "Elle essuie ses doigts et lit, en remuant les lèvres. À la troisième ligne, elle regarde qui passe derrière vous. « C'est pas des oiseaux, ça. » Elle vous rend la page. « Ici, quand quelqu'un vient "
		"la nuit, on crie. C'est tout ce qu'on sait faire. Je le crie, demain les sept collines le savent, et les familles aussi. » Une oie lui tire l'ourlet. « Après, ça se ramasse pas. »",
	"accepter": "« Criez-le. »", "refuser": "« Pas encore. »",
	"accepte": "« Donnez. » Elle a posé son seau.",
	"rappel_label": "« Pour cette page… »", "rappel": "« Sans la page, je crie quoi ? Un prénom ? »",
	"remettre": "Lui donner la page de Pasquino.",
	"remis": "Elle lit le premier nom. Pas fort. L'oie la plus proche lève le cou. Elle lit le deuxième, et le troisième. Au cinquième, tout l'enclos crie, et des volets s'ouvrent chez les Colonna. Elle continue, "
		"d'une voix égale, jusqu'au onzième. Il y en a un douzième. Elle vous regarde, plie la page, et ne le lit pas.",
	"apres_label": "« Et Pasquino ? »",
	"apres": "« Sa maison est vide. Le trousseau était pendu dehors, à la poignée. » Elle jette du grain. « Les Colonna ont fait dire qu'ils l'avaient jamais employé. Personne leur avait demandé. » Deux femmes "
		"attendent, un peu plus loin, avec un prénom à lui faire vérifier."}
LIVILLA = {"q": Q_ROMPRE, "titre": "La page du guide : la rendre sans un mot",
	"description": "Pasquino dîne à la Table des Sept Péchés, dos au mur. Livilla peut glisser la page sous son assiette. Il comprendra ; personne d'autre n'en saura rien.",
	"recompenses": {"xp": 200, "cuivre": 0},
	"label": "« Pasquino mange chez vous ? »",
	"propose": "« Table du fond, dos au mur. Il laisse toujours trop. » Ses oreilles ont pivoté vers la table avant ses yeux. « Vous voulez l'attendre ? » Elle voit la page dans votre main, et ne demande pas ce que "
		"c'est. « Ou vous ne voulez pas. »",
	"accepter": "« Mettez ceci sous son assiette. »", "refuser": "« Je repasserai. »",
	"accepte": "« Un message avec ? » Elle attend. « Bon. Sans message. »",
	"rappel_label": "« Pour l'assiette du fond… »", "rappel": "« L'assiette est là. C'est ce qui va dessous que je n'ai pas. »",
	"remettre": "Lui donner la page, pliée en quatre.",
	"remis": "Elle retourne l'assiette du fond, pose la page dessous, et repose l'assiette bien droite. « Je n'ai rien lu. » Elle essuie un verre qui était sec. « Je n'ai rien lu, mais vous mangez ici quand vous voulez. "
		"Et vous vous asseyez là où je vous vois. »",
	"apres_label": "« Il est venu dîner ? »",
	"apres": "« Il a soulevé l'assiette. Il a lu debout. » Livilla pose un trousseau sur le comptoir, avec bruit. « Il a payé avec ça. Trente clés. J'ouvre quoi, moi, avec trente clés ? » Elle les pousse vers le mur. « Il en "
		"viendra un autre, à cette table. Il en vient toujours un autre. »"}
COUVRIR = {"q": Q_COUVRIR, "titre": "La page du guide : la faire disparaître",
	"description": "Pasquino vous demande de lui rendre la page du registre. Il restera votre guide, et onze noms retourneront au silence.", "recompenses": {"xp": 100, "cuivre": 4000}}

GREGOIRE = [
	S("guide", "« Je ne connais pas la ville. »", "« Prenez Pasquino. Il attend au pied des marches. Il attend toujours au pied de quelque chose. » Il redresse un rouleau qui était droit. « Il a la clé de toutes les maisons "
		"qui comptent. Demandez-vous ce qu'on y range. » Et, comme vous alliez répondre : « Regardez bien où il vous mène. »", {"quete_reussie": GUIDE_LIBRE["quete_reussie"]}),
	S("savait_crie", "« Vous saviez, pour Pasquino. »", "« On entend très bien les oies, d'ici. » Il ferme la fenêtre. « Si j'avais envoyé des gardes, quatre familles m'auraient demandé de quel droit. On ne demande pas "
		"à une oie de quel droit elle crie. » Il pose devant lui onze petits papiers, un par nom. « Il me fallait quelqu'un qui ne soit pas d'ici. Je ne vous ai pas demandé votre avis. Je vous le devais. »",
		reussies(Q_DENONCER)),
	S("savait_tu", "« Vous saviez, pour Pasquino. »", "« Il dit beaucoup de bien de vous. » Le pape vous regarde, sans colère, et c'est long. « Othon m'a rendu trente-neuf pages. J'en avais compté quarante. » Il prend sa "
		"plume, et raye, sur une feuille que vous ne voyez pas, quelque chose qu'il avait préparé. « Je pensais que vous le diriez à ma place. C'était beaucoup vous demander, sans vous le demander. »",
		reussies(Q_COUVRIR)),
	S("savait_rompu", "« Vous saviez, pour Pasquino. »", "« Il est parti hier, à pied, par la porte des pèlerins. Sans ses clés. » Il laisse passer un moment. « Je vous l'avais donné pour que cela se sache. Vous avez fait que "
		"lui le sache. » Il ouvre la main sur la table, vide. « Je ne suis pas certain que ce soit moins. Il y a onze maisons, quelque part, où l'on met encore un couvert. »", reussies(Q_ROMPRE)),
	S("parti", "« Pasquino n'est plus au pied des marches. »", "« Non. Il a rendu ses clés ce matin. Toutes, sauf une. » Grégoire regarde la place vide, par la fenêtre. « Il n'a rien dit. J'espérais que vous me diriez "
		"quelque chose, vous. » Il attend. Dehors, un autre guide s'assied sur la marche. « Cela ne fait rien. »", reussies(Q_PORTE, sauf=ISSUES_GUIDE)),
]
