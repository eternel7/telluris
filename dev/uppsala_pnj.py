# dev/uppsala_pnj.py
# Les huit PNJ écrits d'Uppsala (dev/gen_uppsala.py) : textes et services, aucune autre logique.
# Lore : docs/lore/cites/20261222_histoire_d_uppsala.md. Ce qu'aucun d'eux ne tranche : Freyr ou Gylfi, qui repose
# sous les tertres, qui compte au fond du grand, qui est Gangleri, où mène le puits.

from dev.gen_petra import choix, noeud, pnj_doc

BUREAU = "lieu:la_halle_des_neuf_bancs_bureau_du_maitre"
INGIGERDR = "pnj:ingigerdr_des_neuf_bancs"
DONJONS = ["donjon:uppsala_tertre_petit", "donjon:uppsala_tertre_milieu", "donjon:uppsala_tertre_grand"]

RETOUR = choix("retour", "Une autre question…", "accueil")


def fin(label):
	return choix("fin", label)


def thora():
	return pnj_doc("thora_gardienne_du_puits", "Þóra", "nain", "pretre", "gardienne_thora_naine_f_uppsala01.webp",
		"Gardienne du puits d'Uppsala, la voix des gardiennes du temple. Une naine aux mains rougies par l'eau froide, "
		"qui se rappelle chaque offrande, et jamais la main qui l'a faite.",
		{
			"accueil": noeud(
				"{pnj} est assise sur la margelle, les mains rouges de froid. Elle ne se lève pas, elle se pousse. « Il y a de "
				"la place. Ne vous penchez pas trop, {prenom}. Pas à cause de la chute. On a vite envie de rester. »",
				choix("puits", "« Que jette-t-on dans ce puits ? »", "puits"),
				choix("arbre", "« Quel arbre est-ce ? »", "arbre"),
				choix("chaine", "« Une chaîne d'or, et aucune muraille ? »", "chaine"),
				choix("tertres", "« Qui repose sous les tertres ? »", "tertres"),
				fin("(La laisser à son eau.)")),
			"puits": noeud(
				"« Des bagues. Des couteaux. Une fois, un sabot d'enfant. » Elle trempe deux doigts et les regarde goutter. « "
				"Je me rappelle chaque chose. Les mains, je les oublie, c'est mieux pour tout le monde. »",
				choix("fond", "« Et cela va où ? »", "fond"), RETOUR),
			"fond": noeud(
				"« J'ai vu passer quelqu'un. » Elle le dit comme on parle du temps. « Une seule fois. Les gens rient, quand je "
				"raconte ça. Riez, si vous voulez. » Elle essuie sa main sur sa robe. « Le puits ne veut pas ce qui coûte. Il "
				"veut ce qui manque. »",
				choix("moi", "« Et moi, si je donnais quelque chose ? »", "moi"), RETOUR),
			"moi": noeud(
				"Elle vous regarde longtemps, puis elle regarde l'eau. « Vous tenez encore à tout. Ça se voit à votre façon de "
				"serrer votre sac. » Elle tapote la margelle. « Revenez vous asseoir. L'eau ne part pas. »",
				RETOUR, fin("« Je reviendrai. »")),
			"arbre": noeud(
				"« Un charpentier est venu, un vieux, le meilleur de la côte. Il reconnaissait un bois les yeux fermés. Il a posé "
				"le nez sur l'écorce. » {pnj} lève la tête vers les branches. « Il a rangé son couteau, et il m'a demandé s'il "
				"pouvait dîner ici. »",
				RETOUR),
			"chaine": noeud(
				"« Un commandeur voulait un mur. Un bon commandeur, il avait apporté les plans. » Elle montre la chaîne qui court "
				"d'un pignon à l'autre. « Je lui ai dit que ses gens gardaient très bien ce qui sort. Ici, rien ne sort. » Elle "
				"sourit. « Le suivant a apporté les mêmes plans. »",
				RETOUR),
			"tertres": noeud(
				"« En ville, on vous dira Odin, Thor et Freyr. C'est plus beau. » Sa voix ne change pas. « Nous disons Aun, Egil "
				"et Adils. Aun a donné neuf fils pour vivre vieux. Tous les neuf ans, on dit leurs noms, un par un, avant de "
				"donner quoi que ce soit. » Elle attend un peu. « Allez écouter au grand tertre, si on vous laisse entrer. "
				"Puis dites-moi qui compte. »",
				RETOUR),
		})


def eirikr():
	return pnj_doc("eirikr_roi_d_uppsala", "Eiríkr", "elfe", "noble", "roi_eirikr_elfe_m_uppsala01.webp",
		"Roi d'Uppsala, de la lignée des Ynglingar. Un elfe qui compte les hivers sur des bâtonnets, et qui gouverne sous le "
		"regard de l'assemblée.",
		{
			"accueil": noeud(
				"Le roi entaille un bâtonnet, souffle sur le copeau et le range avec les autres. Il n'y a pas de garde devant le "
				"siège. « Approchez, on gèle près de la porte. Vous venez pour les tertres. Tout le monde vient pour les "
				"tertres. »",
				choix("batons", "« Que comptez-vous ? »", "batons"),
				choix("or", "« À qui va l'or des tertres ? »", "or"),
				choix("lignee", "« Vous descendez vraiment de Freyr ? »", "lignee"),
				fin("(Saluer, et sortir.)")),
			"batons": noeud(
				"« Les hivers. Il y en a trois qui se suivent sans rien entre eux, là. » Son pouce s'arrête sur le bois. « On a "
				"brûlé les bancs de cette halle, puis les lits. J'ai dormi où vous êtes. » Il repose le bâtonnet bien droit. « "
				"Depuis, je compte. Ça ne sert à rien, et je dors mieux. »",
				RETOUR),
			"or": noeud(
				"« À la cité. » La réponse vient vite, comme une leçon. « Un de mes pères l'a voulu pour lui. On l'a mené sur la "
				"glace et on lui a parlé des puits. » Il regarde la table nue. « Avec cet or, je referais le pont, la digue et "
				"deux toits sur trois. J'en parle à l'assemblée chaque hiver. Chaque hiver, elle m'écoute très poliment. »",
				RETOUR),
			"lignee": noeud(
				"« Les gardiennes le disent. Dans les auberges, on dit que Freyr a trouvé la place prise et qu'il s'est assis "
				"dedans. » Il hausse une épaule sous la fourrure. « J'ai un siège, dans les deux histoires. Et en face, dans les "
				"deux, quelqu'un qui peut m'en faire lever. »",
				choix("face", "« Qui donc ? »", "face"), RETOUR),
			"face": noeud(
				"« Þorgnýr. Il dit la loi, au champ du Disting. Allez le voir, il s'ennuie entre deux assemblées. » Le roi "
				"reprend son couteau. « Ne lui dites pas que j'ai dit ça. Il le sait. »",
				RETOUR),
		})


def thorgnyr():
	return pnj_doc("thorgnyr_diseur_de_loi", "Þorgnýr", "ogre", "lettre", "diseur_de_loi_thorgnyr_ogre_m_uppsala01.webp",
		"Diseur de loi d'Uppsala, le troisième du nom. Un ogre dont la barbe descend aux genoux, et dont la voix fait lever "
		"l'assemblée du Disting.",
		{
			"accueil": noeud(
				"Le vieil ogre tient les yeux fermés. Il ne dort pas : un doigt se lève quand vous approchez. « Vous marchez comme "
				"quelqu'un qui n'est pas d'ici. Asseyez-vous par terre. L'autre siège est au roi, et il est froid. »",
				choix("loi", "« Vous connaissez la loi par cœur ? »", "loi"),
				choix("puits", "« On raconte qu'on a jeté des rois dans des puits. »", "puits"),
				choix("etranger", "« Un étranger peut-il parler au Disting ? »", "etranger"),
				choix("domaldi", "« Qui était Dómaldi ? »", "domaldi"),
				fin("(Le laisser à son silence.)")),
			"loi": noeud(
				"« Un tiers chaque hiver. À voix haute, devant tout le monde. » Il ouvre un œil. « Si je me trompe, quelqu'un "
				"tousse. En trois ans, j'ai tout dit, et je recommence. Mon père faisait pareil. Il toussait plus que moi. »",
				RETOUR),
			"puits": noeud(
				"« Mon grand-père en parlait. Il ne disait jamais combien. » Il gratte sa barbe très lentement. « Une fois, j'ai "
				"dû le rappeler à un roi. Celui d'à présent n'en a pas eu besoin. Il regarde la glace avant de parler. C'est un "
				"bon début, pour un roi. »",
				RETOUR),
			"etranger": noeud(
				"« Non. À la foire, tant que vous voulez. On y dit d'ailleurs des choses plus justes. » Il montre du menton les "
				"boucliers pendus aux pieux. « Ici, quand on est d'accord, on frappe le fer. Quand on ne l'est pas, on se tait. "
				"C'est le silence qui fait peur aux rois. »",
				RETOUR),
			"domaldi": noeud(
				"Il referme les yeux. Le vent passe entre les pierres. « Trois mauvaises récoltes. Des bœufs, le premier "
				"automne. Puis pire. Puis lui. » Un long moment. « L'année d'après fut bonne. Je l'ai cherché dans la loi, vous "
				"savez, ce qu'il faut en penser. Il n'y a rien. »",
				RETOUR, fin("(Ne rien ajouter.)")),
		})


def finnr():
	return pnj_doc("finnr_des_neuf_bancs", "Finnr", "hobbit", "receptionniste", "guilde_hobbit_m_uppsala01.webp",
		"Réceptionniste de la Halle des Neuf Bancs. Un jeune hobbit roux, emmitouflé dans une écharpe trop longue, qui tient "
		"son registre debout sur un tabouret.",
		{
			"accueil": noeud(
				"Un hobbit se hisse sur un tabouret, disparaît dans son écharpe et en ressort par le haut. « La Halle des Neuf "
				"Bancs, {prenom} ! Moi, c'est {pnj}. Prenez un banc. Enfin, un des huit. »",
				choix("inscription", "« Je voudrais ma carte d'aventurier. »", "inscription_propose",
					{"don_recu": False, "don_a_remplacer": False}),
				choix("carte_perdue", "« J'ai… perdu ma carte d'aventurier. »", condition={"don_a_remplacer": True},
					action={"service": "don"}),
				choix("rang_proposer", "« Une épreuve pour monter en rang ? »", "rang_propose", {"rang_offert": True}),
				choix("rang_rapporter", "« C'est fait. Le « {espece} {rang_vise} » est tombé. »",
					condition={"rang_a_rapporter": True}, action={"service": "rang", "op": "rapporter"}),
				choix("rang_sommet", "« Reste-t-il une épreuve à ma mesure ? »", "rang_sommet", {"rang_max": True}),
				choix("bureau", "« Je voudrais voir la maîtresse de la Guilde. »", condition={"acces_ouvrable": True},
					action={"service": "acces", "op": "passer"}),
				choix("bureau_deja", "« Je monte voir la maîtresse. »", "acces_deja", {"acces_ouvert": True}),
				choix("bureau_refus", "« Qui dirige la Guilde, ici ? »", "acces_refus", {"acces_refuse": True}),
				choix("neuvieme", "« Et le neuvième banc ? »", "neuvieme"),
				choix("tertres", "« Comment descend-on dans les tertres ? »", "tertres"),
				choix("secours_offre", "« Des aventuriers à secourir ? »", "secours_propose", {"secours_offert": True}),
				choix("secours_relance", "« Au sujet de {protege}… »", "secours_relance", {"secours_en_cours": True}),
				choix("renseignement", "« Que sait-on, à la Guilde, de ce que je cherche ? »",
					action={"service": "renseignement"}),
				choix("rien", "« Rien pour l'instant. »")),
			"neuvieme": noeud(
				"« Personne ne s'y assoit. Moi non plus, et pourtant j'ai mal aux jambes. » Il baisse la voix. « On m'a dit que "
				"c'était pour quelqu'un qui n'est pas remonté. On m'a dit aussi que c'était pour quelqu'un qui n'est pas encore "
				"descendu. Je passe le chiffon dessus, et je ne demande plus. »",
				RETOUR),
			"tertres": noeud(
				"« Avec le rang A d'Uppsala et un mandat de la maîtresse. Les deux ! Des gens arrivent avec un seul, et Úlfr les "
				"renvoie, et c'est sur moi qu'ils crient. » Il souffle sur ses doigts. « Le petit d'abord. Puis celui du milieu. "
				"Le grand, eh bien. Ceux qui en remontent me demandent toujours quel jour on est. »",
				RETOUR),
			"inscription_propose": noeud(
				"{pnj} ouvre le registre, qui fait la moitié de sa taille. « Nom, lignée, ce que vous savez faire. Et montrez-moi "
				"votre carte de Lutècia, si vous en avez une : on recopie le rang. On ne va pas vous faire courir après des "
				"loups si vous avez déjà tué pire. »",
				choix("inscrire", "« Inscrivez-moi. »", action={"service": "don"}),
				choix("attendre", "« Pas encore. »", "accueil")),
			"inscription_faite": noeud(
				"Il souffle sur l'encre, qui gèle un peu au bord. « Voilà votre carte d'Uppsala, {prenom}. Le rang de Lutècia est "
				"recopié, s'il y en avait un. Le tableau est derrière vous, entre le troisième banc et le quatrième. »",
				choix("merci", "« Merci. »"), RETOUR),
			"inscription_sans_fonds": noeud(
				"« Mais c'est gratuit ! » Il a l'air sincèrement peiné. « Qui vous a raconté le contraire ? »",
				fin("« Je reviendrai. »")),
			"inscription_trop_charge": noeud(
				"« Votre sac déborde, {prenom}. Une carte, ça ne pèse rien, et elle ne rentre pas. Posez quelque chose. Pas sur "
				"le neuvième banc. »",
				fin("« Je reviens le sac plus léger. »")),
			"carte_remplacee": noeud(
				"« Dans le puits ? » {pnj} se penche, plein d'espoir. « Non ? Dommage, ça aurait compté comme une offrande. » Il "
				"retrouve votre page. « Rang {rang}, c'est écrit. Je vous en refais une, {prenom}. Cousez-la dans la doublure, "
				"moi j'y couds tout. »",
				choix("merci", "« Merci. Je ferai attention. »"), RETOUR),
			"rang_propose": noeud(
				"{pnj} suit une ligne du doigt, et son doigt ralentit. « Il y a bien ça. Un {espece} pas comme les autres, du côté "
				"de {lieu}. Si vous l'abattez, j'écris {rang_vise} à côté de votre nom, et {xp} points d'expérience. »",
				choix("rang_accepter", "« Je m'en occupe. »", action={"service": "rang", "op": "accepter"}),
				choix("rang_reflechir", "« Laissez-moi y réfléchir. »", "accueil")),
			"rang_accepte": noeud(
				"« {lieu}, donc. » Il note, puis relève la tête. « Prenez un deuxième pantalon. Tout le monde oublie le deuxième "
				"pantalon. »",
				fin("« J'y vais. »")),
			"rang_rapporte": noeud(
				"Il vous fait répéter la fin deux fois, la bouche ouverte. Puis il se redresse, très officiel, et manque de "
				"tomber du tabouret. « Rang {rang} ! C'est moi qui l'écris. Regardez comme je l'écris bien. »",
				fin("« Merci. »")),
			"rang_sommet": noeud(
				"« Rang {rang}. » Il cherche la ligne du dessous, puis celle du dessus. « Il n'y a plus de place au-dessus, "
				"{prenom}. J'ai regardé. »",
				fin("« Je comprends. »"), RETOUR),
			"acces_ouvre": noeud(
				"« Rang {rang}, c'est dans le registre, donc c'est vrai. » Il tire l'échelle, qui est plus lourde que lui. « "
				"{portail}, c'est là-haut. Elle fait semblant de ne pas vous entendre arriver. »",
				choix("monter", "Monter au bureau.", deplacer=BUREAU)),
			"acces_deja": noeud(
				"« Elle est là-haut. Elle est toujours là-haut. » Il pousse l'échelle du pied.",
				choix("monter", "Monter au bureau.", deplacer=BUREAU)),
			"acces_refus": noeud(
				"« Ingigerðr Hákonardóttir. Elle a rapporté le premier anneau du grand tertre, et laissé deux doigts en échange. » "
				"Il montre lesquels. « Elle ne reçoit qu'à partir du rang D d'ici, et vous êtes à {rang}, {prenom}. Le tableau, "
				"d'abord. »",
				fin("« J'y travaille. »"), RETOUR),
			"secours_propose": noeud(
				"Le hobbit ne plaisante plus. Il tourne une page où l'encre a bavé. « {protege}. Ils devaient rentrer. On les a "
				"vus pour la dernière fois là : {lieu_rencontre}. Quelqu'un les a entendus crier, donc ils sont vivants. »",
				choix("secours_details", "« Qu'attend la Guilde ? »", "secours_details"),
				choix("secours_refuser", "« Ce n'est pas pour moi. »", "accueil")),
			"secours_details": noeud(
				"« Qu'on les ramène ici : {destination}. {xp} points d'expérience, {prime} pièces de cuivre. » Il serre son "
				"écharpe. « Il gèle la nuit. Dans quelques jours, je devrai rayer la ligne. Je n'aime pas rayer. »",
				choix("secours_accepter", "« J'y vais. »", action={"service": "escorte", "op": "accepter"}),
				choix("secours_refuser", "« Laissez-moi y réfléchir. »", "accueil")),
			"secours_acceptee": noeud(
				"Il écrit votre nom en face des leurs, en appuyant fort. « Ils pourront se battre, je crois. Courir, non. Restez "
				"devant eux, {prenom}. Je garde la soupe au chaud. »",
				fin("« Je pars sur-le-champ. »"), RETOUR),
			"secours_relance": noeud(
				"« {protege} ? » Il a gardé la page ouverte, un caillou posé dessus. « Toujours {lieu_rencontre}, à ce qu'on "
				"sait. On les attend ici, {destination}. La soupe tient encore. »",
				choix("retour", "« J'y retourne. »")),
			"renseignement_ouvre": noeud(
				"« Ah, ça ! » Il empile trois registres et grimpe dessus. « Les gens racontent, et moi j'écris. Tout n'est pas "
				"vrai, mais tout est écrit. Vous cherchez quoi ? »",
				choix("retour", "« Merci. »", "accueil")),
		},
		{
			"don": {"item": "item:carte_aventurier", "quantite": 1, "cout_cuivre": 0, "lieu_parent": "auto",
				"rang_guilde": "F", "unique": True, "rang_reconnu": "lieu:lutecia",
				"noeuds": {"fait": "inscription_faite", "sans_fonds": "inscription_sans_fonds",
					"trop_charge": "inscription_trop_charge", "remplacement": "carte_remplacee"}},
			"rang": {"noeuds": {"propose": "rang_propose", "accepte": "rang_accepte", "rapporte": "rang_rapporte"}},
			"acces": {"lieu": BUREAU,
				"noeuds": {"ouvre": "acces_ouvre", "refus": "acces_refus", "deja": "acces_deja"}},
			"escorte": {"secours": {"cite": "lieu:uppsala"},
				"noeuds": {"secours_accepte": "secours_acceptee", "accepte": "secours_acceptee"}},
			"renseignement": {"noeuds": {"ouvre": "renseignement_ouvre"}},
		})


def ingigerdr():
	return pnj_doc(INGIGERDR.split(":", 1)[1], "Ingigerðr Hákonardóttir", "humain", "maitre_de_guilde",
		"guilde_humain_f_uppsala01.webp",
		"Maîtresse de la Halle des Neuf Bancs. Une humaine sèche, marquée par le gel, qui mandate les compagnies pour les trois "
		"tertres et fait tourner sur sa table un anneau d'or qu'elle n'a jamais porté.",
		{
			"accueil": noeud(
				"Un anneau d'or tourne sur la table, ralentit, tombe. {pnj} pose dessus une main à trois doigts. « Je vous ai "
				"entendu monter. La quatrième marche. » Devant elle, trois tas de cailloux, un grand et deux moins grands.",
				choix("commission", "« Vous avez un mandat pour moi ? »", "commission_propose", {"commission_offerte": True}),
				choix("commission_rapport", "« C'est fait. Il ne compte plus rien. »",
					condition={"commission_a_rapporter": True}, action={"service": "commission", "op": "rapporter"}),
				choix("commission_relance", "« Mon mandat… »", "commission_relance", {"commission_en_cours": True}),
				choix("aucun", "« Vous avez un mandat pour moi ? »", "aucun_mandat",
					{"commission_offerte": False, "commission_en_cours": False, "commission_a_rapporter": False}),
				choix("anneau", "« Cet anneau ? »", "anneau"),
				choix("voix", "« Qu'entend-on, au fond du grand tertre ? »", "voix"),
				choix("rien", "« Rien. Je voulais vous voir. »")),
			"commission_propose": noeud(
				"Elle prend un caillou sur l'un des tas et le pose devant vous. « {lieu}. Il y a là un {espece} qui a pris de la "
				"place. Les autres s'arrêtent quand il s'arrête. » Le caillou reste entre vous. « Abattez-le. {xp} points "
				"d'expérience, {prime} pièces de cuivre. L'or qui est en bas appartient à la cité, sauf ce qui tombe dans vos "
				"poches pendant que vous courez. »",
				choix("accepter", "« Donnez-moi ce mandat. »", action={"service": "commission", "op": "accepter"}),
				choix("refuser", "« Pas celui-là. »", "accueil")),
			"commission_accepte": noeud(
				"Elle scelle le mandat avec l'anneau. « {espece}, {lieu}. Montrez ça à Úlfr. Il lira le sceau, puis il vous "
				"regardera, puis il lira encore. Laissez-le faire. »",
				fin("« Ce sera fait. »")),
			"commission_relance": noeud(
				"« {espece}, {lieu}. » Le caillou est toujours au bord de la table, seul. « Je ne l'ai pas remis sur le tas, "
				"{prenom}. »",
				fin("« J'y retourne. »")),
			"commission_rapporte": noeud(
				"Elle vous écoute, prend le caillou et ouvre la fenêtre. Elle le jette dans la neige. « Voilà. » {prime} pièces "
				"de cuivre changent de côté de la table, et {xp} points vont à votre nom. « Il en reviendra un autre. Ils sont "
				"patients, là-dessous. Ce soir, buvez. »",
				fin("« Merci, maîtresse. »")),
			"aucun_mandat": noeud(
				"« Pour les tertres, il me faut quelqu'un au rang A d'ici. » Elle ne le dit pas méchamment. « J'en ai envoyé au "
				"rang B, la première année. Le banc du bas s'est vidé d'un coup. Passez au tableau, {prenom}. Je serai encore "
				"là. »",
				choix("ok", "« Je reviendrai. »"), RETOUR),
			"anneau": noeud(
				"« Grand tertre, première descente. Je l'ai pris au bras de quelqu'un, et ce quelqu'un a tenu bon. » Elle montre "
				"sa main gauche. « La cité m'a laissé l'anneau. L'assemblée a voté. Þorgnýr a dit que le compte y était. »",
				RETOUR),
			"voix": noeud(
				"L'anneau s'arrête net sous son doigt. « Quelqu'un qui compte. Un, deux, trois. Doucement, comme on compte des "
				"moutons, ou des enfants qui rentrent. » Elle regarde ses tas de cailloux. « À neuf, il s'arrête. On attend. On "
				"se dit qu'il va dire dix. »",
				choix("dix", "« Et il le dit ? »", "dix"), RETOUR),
			"dix": noeud(
				"« Non. » Elle relance l'anneau. « Il recommence. »",
				RETOUR, fin("(Descendre sans bruit.)")),
		},
		{"commission": {"donjons": list(DONJONS),
			"noeuds": {"accepte": "commission_accepte", "rapporte": "commission_rapporte"}}})


def ulfr():
	return pnj_doc("ulfr_commandeur_des_tertres", "Úlfr", "ogre", "templier", "templier_ogre_m_uppsala01.webp",
		"Commandeur templier du fort des tertres, aux portes d'Uppsala. Un ogre au crâne rasé qui écoute la terre plus qu'il ne "
		"parle, et qui n'a pas encore renoncé à son mur.",
		{
			"accueil": noeud(
				"L'ogre lève une main énorme pour vous faire taire. Il écoute, la joue presque contre les pierres. Puis il se "
				"redresse, la barbe pleine de givre. « Rien. C'est l'heure où il se repose. Que voulez-vous ? »",
				choix("mandat_petit", "« J'ai un mandat pour le petit tertre. »", "mandat_petit",
					{"commission_donjon": DONJONS[0]}),
				choix("mandat_milieu", "« J'ai un mandat pour le tertre du milieu. »", "mandat_milieu",
					{"commission_donjon": DONJONS[1]}),
				choix("mandat_grand", "« J'ai un mandat pour le grand tertre. »", "mandat_grand",
					{"commission_donjon": DONJONS[2]}),
				choix("consignes", "« Que faut-il pour descendre ? »", "consignes"),
				choix("rois", "« Qui sont-ils, là-dessous ? »", "rois"),
				choix("mur", "« Et l'arbre ? Vous ne le gardez pas ? »", "mur"),
				fin("(Le laisser écouter.)")),
			"consignes": noeud(
				"« Un mandat d'Ingigerðr, de la Halle des Neuf Bancs. Le rang A d'Uppsala. » Il compte sur deux doigts gros comme "
				"des manches de hache. « Avec ça, l'entrée est là. Sans ça, elle est là aussi, mais je suis devant. »",
				RETOUR),
			"mandat_petit": noeud(
				"Il lit le sceau, vous regarde, et relit le sceau. « Le petit. Trois trous au plafond, trois tas dessous. Ne "
				"touchez pas aux tas. » Il réfléchit. « Vous toucherez aux tas. Alors gardez le dos au mur. »",
				fin("(Aller à l'entrée.)")),
			"mandat_milieu": noeud(
				"« Celui du milieu. Il y a un navire. » Il lit encore. « Un navire, à deux jours de la mer. Mes gens n'aiment pas "
				"ça, et ils ont vu des choses. Passez au large de la coque. Les rameurs sont restés près des rames. »",
				fin("(Aller à l'entrée.)")),
			"mandat_grand": noeud(
				"Il lit une fois. Pas deux. « La galerie, trois salles, puis l'escalier. En bas, il y a une autre sortie, elle ne "
				"s'ouvre que de dedans. » Il vous tend sa lanterne, se ravise, et vous la tend quand même. « Si vous "
				"l'entendez compter, ne comptez pas avec lui. Un des miens a commencé. »",
				fin("(Aller à l'entrée.)")),
			"rois": noeud(
				"« Des rois. Des vrais, avec les anneaux. » Il gratte le givre de sa barbe. « La ville dit trois dieux, les "
				"gardiennes disent trois morts. Moi, je tiens une porte, trois même. Ce qui pousse derrière ne m'a jamais donné "
				"son nom. »",
				RETOUR),
			"mur": noeud(
				"« J'ai dessiné un mur. » Il a l'air un peu gêné, pour quelqu'un de cette taille. « Un beau mur. La naine m'a "
				"écouté jusqu'au bout, et elle m'a montré sa chaîne. Le lendemain, elle a fait porter du pain au fort. » Il "
				"regarde ses mains. « J'ai gardé les plans. »",
				RETOUR),
		})


def gangleri():
	return pnj_doc("gangleri_au_banc_du_fond", "Gangleri", "humain", None, "voyageur_gangleri_humain_m_uppsala01.webp",
		"Un vieil homme borgne au large chapeau, qui prend parfois le banc du fond, à l'auberge d'Uppsala. Il interroge tout le "
		"monde, répond peu, et paie toujours.",
		{
			"accueil": noeud(
				"Sous le large chapeau, un seul œil, très clair. Le vieil homme pousse vers vous une corne pleine que personne n'a "
				"commandée. « Asseyez-vous. J'ai des questions, j'en ai toujours. D'où venez-vous, {prenom} ? Pas la ville. "
				"Avant. »",
				choix("loin", "« De loin. »", "loin"),
				choix("oubli", "« Je ne sais plus très bien. »", "oubli"),
				choix("vous", "« Et vous ? »", "vous"),
				fin("(Laisser la corne, et partir.)")),
			"loin": noeud(
				"« De loin. » Il a l'air ravi, comme si on lui offrait quelque chose. « Voilà une réponse qui marche encore. Et "
				"qu'avez-vous laissé, là-bas, à quoi vous pensez le soir ? »",
				choix("quelqu_un", "« Quelqu'un. »", "note"),
				choix("rien", "« Rien. »", "note_rien"),
				choix("tais", "(Se taire.)", "note")),
			"oubli": noeud(
				"« Ah. » L'œil ne vous quitte plus. « On m'en a pris une partie aussi, une fois. J'avais demandé le prix avant. » "
				"Il touche le bord de son chapeau, du côté sombre. « On devrait toujours demander le prix avant. Buvez. »",
				choix("quoi", "« Qu'avez-vous acheté ? »", "note"), RETOUR),
			"vous": noeud(
				"« Ici, on m'appelle Gangleri. » Il rit sans bruit. « Et vous, comment vous appelle-t-on, quand vous n'êtes pas "
				"dans la pièce ? »",
				choix("sais_pas", "« Je n'en sais rien. »", "nom"), choix("connaissez", "« On se connaît ? »", "connu"), RETOUR),
			"nom": noeud(
				"« Non ? Et ça ne vous empêche pas de dormir ? » L'œil brille. « Demandez, un jour. Pas à un ami. »",
				RETOUR),
			"connu": noeud(
				"« Qu'est-ce que vous en pensez, vous ? » Il attend, vraiment curieux, et hoche la tête à votre silence. « "
				"C'est ce que tout le monde répond. »",
				RETOUR),
			"note": noeud(
				"Il ne dit rien d'abord. Dans la salle, quelqu'un rit, une chaise tombe. « Bien, dit-il enfin. Gardez ça. Ne le "
				"donnez pas trop vite, si on vous le demande. » Il pose une pièce sur la table, puis une seconde pour vous.",
				fin("« Merci. »"), RETOUR),
			"note_rien": noeud(
				"« Rien. » Il goûte le mot. « J'ai connu un arbre à qui on ne laissait rien non plus. Il a tenu. » Il pose deux "
				"pièces sur la table. « Repassez. On change de réponse, en marchant. »",
				fin("« Peut-être. »"), RETOUR),
		})


def gudrun():
	return pnj_doc("gudrun_du_banc_du_fond", "Guðrún", "ogre", "aubergiste", "aubergiste_ogre_f_uppsala01.webp",
		"Aubergiste du Banc du fond, à Uppsala. Une ogresse au fichu rouge, qui porte six cornes à boire à la fois et n'en a "
		"jamais renversé une.",
		{
			"accueil": noeud(
				"Six cornes pleines arrivent sur la table d'à côté, sans une goutte perdue. {pnj} s'essuie les mains. « Entrez, "
				"fermez, la porte, la porte ! Voilà. Vous mangez du poisson ? Ici, on mange du poisson. »",
				choix("banc", "« Pourquoi « Au Banc du fond » ? »", "banc"),
				choix("ville", "« Que faut-il voir, à Uppsala ? »", "ville"),
				choix("gylfi", "« C'est Freyr qui a fondé la cité ? »", "gylfi"),
				choix("route", "« Par où repart-on ? »", "route"),
				fin("(La laisser servir.)")),
			"banc": noeud(
				"« À cause du vieux. » Elle montre le coin sombre, sous un clou où pend parfois un chapeau. « Il vient quand il "
				"veut. Un œil, un manteau, et des questions, des questions. Ma mère le servait. Sa mère aussi, elle disait. » "
				"Elle hausse les épaules. « Il paie. Il paie toujours. Qu'est-ce que vous voulez que je demande de plus ? »",
				RETOUR),
			"ville": noeud(
				"« L'arbre. Tout le monde va voir l'arbre. Jetez quelque chose au puits, ça porte bonheur, ou alors c'est le "
				"contraire, on ne sait plus. » Elle compte sur ses doigts. « Le temple, on y entre, il faut essuyer ses bottes. "
				"Le champ du Disting. Et au nord, les tertres. Ça, on y va quand on a de quoi. Rang A, qu'ils demandent. »",
				RETOUR),
			"gylfi": noeud(
				"« Ne dites pas ça trop fort dans l'enclos, mais non. » Elle se penche. « Il y avait déjà un roi. Gylfi. Il a "
				"voulu savoir, il est parti demander, et on s'est moqué de lui toute une nuit. Freyr est arrivé après, il a vu "
				"un siège, il s'est assis. » Elle se redresse. « Une gardienne vous dira le contraire. Elle mange ici aussi. »",
				RETOUR),
			"route": noeud(
				"« À l'ouest, Nidaros. Des montagnes, puis des forêts, puis encore des montagnes. Au bout, il y a deux arches : "
				"une qui sent le soufre, une qui sent le hareng. » Elle réfléchit. « Prenez le hareng. »",
				RETOUR),
		})


PNJ = {slug: doc for slug, doc in (
	("thora", thora()), ("eirikr", eirikr()), ("thorgnyr", thorgnyr()), ("finnr", finnr()),
	("ingigerdr", ingigerdr()), ("ulfr", ulfr()), ("gangleri", gangleri()), ("gudrun", gudrun()))}
