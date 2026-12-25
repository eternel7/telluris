# dev/sept_affaires_pnj.py
# PERSONNAGES des sept affaires de Rome (dev/gen_sept_affaires_de_rome.py). Une fiche = un dict :
#   lieu, nom, race, desc (fiche), vu (ligne du lieu), accueil, fin, dit [(id, libellé, condition|None, texte)]
#   quete    {affaire, titre, desc, xp, cuivre, offre, propose, oui, accepte, rappel_l, rappel, remettre, remis, apres_l, apres}
#   issue    (affaire, cle) + mêmes clés de texte + `autre_l`, `autre` : ce qu'il dit si une AUTRE issue a été choisie
#   don      {objet, l, fait}  ·  enigme {affaire, l, parole}  ·  combat {salle, l, texte, oui, ouvre, refus, apres_l, apres}
# Conditions : raccourcis de texte résolus par le générateur ("avant:x", "pendant:x", "apres:x", "resolue:x").

from sept_affaires_textes import (ANTICHAMBRE, AUBERGE, BANQUET, BASILIQUE, BIBLIO, CHANTIER, COLISEE, CURIE, GEOLES, GRAVEUR,
								  INFIRMERIE, LAMPES, LOGE, NETTOYEURS, QUAI, RUELLE, S_BETES, S_CAVES, S_EAUX)

ANICIUS = {"lieu": CHANTIER, "nom": "Anicius", "race": "humain", "fin": "(Le laisser à son socle.)",
	"desc": "Aristocrate du Palatin. Il se dit du sang des anciens césars, et il le croit.",
	"vu": "Un homme en toge pourpre, qui se tient comme s'il avait déjà un socle sous les pieds.",
	"accueil": "Un homme en toge pourpre recule de trois pas, regarde le pied de marbre, avance de deux. « Plus haut, dit-il à "
			   "personne. Il faut qu'on le voie du Tibre. »",
	"dit": [("rome", "« Rome n'est plus un empire. »", None,
			 "« Vous l'avez dit trop fort. » Il regarde si quelqu'un a entendu. « Les routes se perdent, les alliés comptent leurs sous. "
			 "Je sais tout cela. Une ville qui ne croit plus en sa grandeur n'a plus de raison de se défendre. »")]}
RABIRIUS = {"lieu": QUAI, "nom": "Rabirius", "race": "nain", "fin": "(Le laisser à ses sacs.)",
	"desc": "Négociant en grain de Ripa. Il prête à plusieurs sénateurs, et ne leur réclame jamais rien.",
	"vu": "Un nain en manteau de fourrure, au mois où l'on n'en porte pas.",
	"accueil": "Un nain en fourrure soupèse une poignée de grain et la laisse retomber en écoutant le bruit. « Sec. Dieux merci, sec. »",
	"dit": [("prix", "« Le pain est cher. »", None,
			 "« Le grain est rare. » Un sac crève derrière lui ; il y pose le pied sans se retourner. « On m'accuse, vous savez. On accuse "
			 "toujours celui qui en a encore. »")]}
APICIUS = {"lieu": BANQUET, "nom": "Apicius", "race": "ogre", "fin": "(S'incliner.)",
	"desc": "Le meilleur hôte du Palatin. Ses menus sont copiés dans toute la ville, par des gens qui n'en ont mangé que l'odeur.",
	"vu": "Un ogre aux doigts bagués, qui goûte l'air avant de goûter les plats.",
	"accueil": "Un ogre immense tient une cuillère minuscule. Il goûte, ferme les yeux, et fait signe qu'on jette le reste.",
	"dit": [("danger", "« Vos goûteurs sont malades. »", None,
			 "« Un plat sans danger est un plat que n'importe qui peut manger. » Il choisit un pétale et le pose sur sa langue. « Demain, ils "
			 "raconteront qu'ils en étaient. Vous verrez. »")]}
CARPOPHORE = {"lieu": NETTOYEURS, "nom": "Carpophore", "race": "nain", "fin": "(Le laisser à la porte.)",
	"desc": "Gladiateur et chef des nettoyeurs du Colisée.",
	"vu": "Un nain au crâne rasé, assis face à la porte entrebâillée.",
	"accueil": "Carpophore graisse une chaîne déjà grasse. Il s'est assis de façon à voir la porte, et le tablier pendu au dernier clou.",
	"dit": [("tablier", "« À qui est ce tablier ? »", None,
			 "« Au prochain. » Il tire un maillon vers lui. « Titus devait venir avec nous, après la saison. Il avait déjà choisi sa pique. "
			 "Une trop courte. »")]}
HILAIRE = {"lieu": CURIE, "nom": "Hilaire", "race": "hobbit", "fin": "(Laisser la plume courir.)",
	"desc": "Greffier du Château Saint-Ange le matin, de la Curie l'après-midi.",
	"vu": "Un hobbit perché sur un tabouret, qui écrit face à des sièges vides.",
	"accueil": "Hilaire écrit devant douze coussins vides. « Séance ouverte. Présents : moi. » Il trempe sa plume. « Le matin, j'écris pour "
			   "le pape. L'après-midi, pour ceux qui ne sont pas venus. »",
	"don": {"objet": "item:proces_verbaux_d_hilaire", "affaire": "eaux", "l": "« Frontin dit que tout est écrit chez vous. »",
			"fait": "Il descend de son tabouret, ce qui l'oblige à lâcher sa plume. Quarante ans de séances, sanglés de cuir. « Les dates, les "
					"signatures, le dépôt où dort le plomb. Personne ne me les a jamais demandés. » Il hésite. « Je conserve les décisions. "
					"Je ne les prends pas. »"},
	"dit": [("savoir", "« Vous saviez, et vous n'avez rien dit ? »", "resolue:eaux",
			 "La plume s'arrête. « J'ai tout écrit. » Il regarde la page, puis ses doigts, tachés jusqu'à la deuxième phalange. « J'ai cru que "
			 "c'était la même chose. »")]}

PNJ = {
	# ══ L'auberge ══
	"livilla": {"lieu": AUBERGE, "nom": "Livilla", "race": "felin", "fin": "(Reposer son gobelet.)",
		"desc": "Aubergiste de La Table des Sept Péchés, au Palatin. Elle entend tout et ne répète que ce qui l'arrange.",
		"vu": "Une féline aux tempes grises, derrière son comptoir, les oreilles tournées vers la salle.",
		"accueil": "Une féline aux tempes grises essuie le même gobelet depuis votre entrée. Ses oreilles, elles, font le tour de la salle.",
		"dit": [("nom", "« D'où vient le nom de l'auberge ? »", None,
				 "« De mon grand-père. Il avait sept tables, et chacune lui a fait perdre quelque chose. » Elle repose le gobelet. « Il disait "
				 "que les clients trouveraient tout seuls lesquelles. »")]},
	# ══ I ══
	"anicius": dict(ANICIUS, quete={"affaire": "empereur", "titre": "Le dernier empereur", "xp": 300, "cuivre": 1500,
		"desc": "Anicius fait dresser sa statue au Palatin et veut l'ancien sceau aux lauriers pour la cérémonie. Il dit qu'un vétéran du "
				"chantier, Decimus, le lui a volé. Rapportez le sceau à Anicius, au chantier du triomphe.",
		"offre": "« Il vous manque quelque chose ? »",
		"propose": "« Le sceau de mes pères. » Il montre son doigt nu. « Sans lui, ce ne sera qu'une statue. Un vieux garde du rempart l'a gardé "
				   "par-devers lui, Decimus. Il traîne au pied de l'échafaudage. Il dit que je lui dois quelque chose. Tout le monde dit cela. »",
		"oui": "« Je lui parlerai. »",
		"accepte": "« Ne parlez pas d'argent. Cela gâche les cérémonies. » Il a déjà repris ses trois pas en arrière.",
		"rappel_l": "« Pour le sceau… »", "rappel": "« Decimus. Un ogre, un seul œil, et une mémoire très désagréable. »",
		"remettre": "Lui tendre le sceau aux lauriers.",
		"remis": "Il ne le prend pas tout de suite. Puis il le presse dans sa paume, si fort que la couronne s'y imprime. « Vous voyez. Il me "
				 "va. » Son regard glisse vers votre sac. « On m'a dit qu'Eutrope vous avait confié des papiers. Quand vous aurez choisi à "
				 "qui les montrer, repassez me voir. »",
		"apres_l": "« Le sceau vous va bien. »", "apres": "Il regarde sa paume. La couronne s'y voit encore."}),
	"anicius_apres": dict(ANICIUS, variante_de="anicius", issue=("empereur", "accepter"), titre="Le dossier au feu", xp=100, cuivre=6000,
		q_desc="Anicius paierait cher le dossier d'Eutrope, pour le brûler. Apportez-le-lui au chantier du triomphe. Ce choix est définitif.",
		offre="« Combien pour les papiers d'Eutrope ? »",
		propose="« Six pièces d'argent… non. Plus. » Il a baissé la voix. « Je ne vous demande pas de mentir. Je vous demande de laisser une "
				"ville dormir. Vous croyez qu'ils montent la garde pour un marchand de sel ? »",
		oui="« Vous les aurez. »",
		accepte="Il tire lui-même le brasero près du socle. Il n'a appelé personne.",
		rappel_l="« Les papiers… »", rappel="« Tous. Eutrope garde toujours une copie de ce qui l'effraie, demandez-lui la copie. »",
		remettre="Poser le dossier sur le brasero.",
		remis="Le parchemin se tord. On lit encore « salinator » un instant, puis plus rien. Anicius regarde jusqu'au bout. « Il était "
			  "honnête, vous savez, murmure-t-il. Mon père me l'avait dit. » Il se redresse, et sa voix revient. « Qu'on hisse la tête ! »",
		apres_l="« La cérémonie s'est bien passée ? »", apres="« Magnifique. » Il fixe le bas du socle. « On a trouvé un sac de sel, ce matin. "
			  "Tout petit. Vous n'en avez parlé à personne ? »",
		autre_l="« Votre statue tient debout ? »", autre="« Elle, oui. » Il ne recule plus pour la regarder. « Vous auriez pu me le dire en "
			  "face. Je crois que j'aurais compris. » Il réfléchit. « Non. »"),
	"decimus": {"lieu": CHANTIER, "nom": "Decimus", "race": "ogre", "fin": "(Le laisser compter.)",
		"desc": "Vétéran de la garde du rempart, borgne. On lui doit trente et un mois de solde.",
		"vu": "Un ogre borgne, assis contre le socle, qui grave un bâton de plus.",
		"accueil": "Un vieil ogre borgne grave un bâton au bas du socle, à côté de beaucoup d'autres. « Trente et un. » Il souffle sur la poussière.",
		"don": {"objet": "item:sceau_des_anicii", "affaire": "empereur", "l": "« J'ai lu son arbre. Je sais ce qu'il vaut. »",
				"fait": "Il sort le sceau de sa botte. « Son père me l'a laissé en gage, un hiver. Il avait honte, lui. » Il le retourne une fois, et "
						"vous le donne. « Rendez-le-lui. Un gage, ça sert à rien si personne se souvient de la dette. »"},
		"dit": [("sceau", "« Anicius veut son sceau. »", "pendant:empereur",
				 "« Je sais. Il envoie quelqu'un chaque semaine. » Il ne lève pas la tête. « Allez d'abord lire son arbre, à la bibliothèque du "
				 "Sénat. Un elfe le recopie, il a les mains qui tremblent. Après, si vous le voulez encore, on parlera. »"),
				("oeil", "« Votre œil, c'était au rempart ? »", None,
				 "« Une nuit de brume, porte de l'est. Une bête avec trop de pattes. » Il gratte sa paupière. « On était douze. Le lendemain, il y "
				 "avait le marché, comme d'habitude. C'était le but. »"),
				("noms", "« Votre nom est sur le socle. »", "apres:empereur:honorer",
				 "Il a posé la main dessous, à plat, comme sur l'épaule de quelqu'un. « Ils ont mis les onze autres aussi. » Il compte quand même.")]},
	"eutrope": {"lieu": BIBLIO, "nom": "Eutrope", "race": "elfe", "fin": "(Le laisser à sa colle.)",
		"desc": "Historien. Une famille le loge, le nourrit, et relit ses pages.",
		"vu": "Un elfe voûté, qui cache sa page de la manche quand on approche.",
		"accueil": "Un elfe voûté encolle un parchemin, tout au bout de la dernière table. Quand vous approchez, sa manche se pose sur la page.",
		"enigme": {"affaire": "empereur", "l": "« C'est l'arbre des Anicius ? »",
				   "parole": "« Celui qu'on m'a commandé. » Il insiste un peu sur le dernier mot, et vous laisse regarder."},
		"don": {"objet": "item:dossier_d_eutrope", "affaire": "empereur", "l": "« Vous avez gardé le vrai ? »",
				"fait": "Il soulève la doublure de son manteau. « Le vrai arbre. Et la liste des gens qu'on n'a pas payés, je l'ai trouvée dans le même "
						"coffre. » Il ne lâche pas tout de suite. « La sculptrice en ferait quelque chose. L'intendante aussi. Moi, si vous "
						"revenez, je le lirai. J'ai la voix pour. Je crois. »"},
		"dit": [("peur", "« Que risquez-vous ? »", None,
				 "« Une chambre chauffée. » Il a répondu trop vite. « On ne menace pas un historien. On lui demande s'il est bien, là où il est. »")],
		"issue": ("empereur", "reveler"), "titre": "Le marchand de sel", "xp": 200, "cuivre": 500,
		"q_desc": "Eutrope est prêt à lire la vraie généalogie d'Anicius pendant sa cérémonie. Apportez-lui son dossier, à la bibliothèque du "
				  "Sénat. Ce choix est définitif.",
		"offre": "« Vous le liriez en public ? »",
		"propose": "« Sur les marches. Au moment des trompettes, elles couvriront le début. » Il se frotte les mains, elles tremblent encore. « Après, "
				   "il faudra que je dorme ailleurs. »",
		"oui": "« Je vous l'apporte. »", "accepte": "« Alors je vais relire ma ponctuation », dit-il, et il s'assoit d'un coup.",
		"rappel_l": "« Pour la lecture… »", "rappel": "« Il me faut le dossier. De mémoire, j'arrondirais les angles. C'est le métier qui rentre. »",
		"remettre": "Lui rendre le dossier.",
		"remis": "Il lit. D'abord pour ses pieds, puis pour le premier rang, puis pour toute la rue. À « marchand de sel », quelqu'un rit ; à la liste des "
				 "impayés, plus personne. Quand il replie la page, ses mains ne tremblent plus. Il les regarde, étonné.",
		"apres_l": "« Où dormez-vous, maintenant ? »", "apres": "« Chez un boulanger. On m'y réveille à trois heures. » Il a de la farine au coude. « Je n'ai "
				 "jamais si bien écrit. »",
		"autre_l": "« Vous écrivez toujours ? »", "autre": "Sa manche s'est posée sur la page. « Des choses vraies, dit-il. Pour plus tard. »"},
	"paccia": {"lieu": CHANTIER, "nom": "Paccia", "race": "nain", "fin": "(La laisser frapper.)",
		"desc": "Sculptrice. Elle a taillé un pied impérial et n'a pas encore été payée pour les orteils.",
		"vu": "Une naine couverte de poudre de marbre, un maillet à la ceinture.",
		"accueil": "Une naine blanche de poussière frappe trois coups, passe le pouce, frappe encore. « S'il vous envoie dire qu'il paiera demain, "
				   "gardez votre souffle. »",
		"dit": [("tete", "« Il ressemble à la statue ? »", None,
				 "« Il m'a demandé de prendre un modèle. J'ai pris Decimus, pour les épaules. » Elle cligne d'un œil blanc de poudre. « Pour l'œil, j'ai "
				 "dû inventer. »")],
		"issue": ("empereur", "honorer"), "titre": "Les noms du socle", "xp": 200, "cuivre": 500,
		"q_desc": "Paccia veut graver au socle de la statue les noms des artisans et des gardes impayés. Apportez-lui le dossier d'Eutrope, au "
				  "chantier du triomphe. Ce choix est définitif.",
		"offre": "« Et si la fête servait à quelqu'un d'autre ? »",
		"propose": "Le maillet reste en l'air. « Il veut une inscription. Il ne sait pas encore laquelle. » Elle caresse le socle nu. « Donnez-moi des noms. "
				   "Tous. Pas “les ouvriers”. Des noms. »",
		"oui": "« J'ai une liste. »", "accepte": "« Le voile tombe à midi. Je grave vite, quand ce n'est pas pour lui. »",
		"rappel_l": "« Pour les noms… »", "rappel": "« La liste est dans les papiers d'Eutrope. Je ne grave pas de mémoire, c'est comme ça qu'on en oublie un. »",
		"remettre": "Lui donner le dossier.",
		"remis": "À midi, le voile tombe. Anicius lève le bras, attend les cris. La foule s'est approchée du socle et lit, à voix basse, chacun son nom. "
				 "Decimus a retiré son bonnet. Anicius garde le bras levé encore un moment, puis il lit, lui aussi.",
		"apres_l": "« Il vous a payée ? »", "apres": "« Le lendemain. En personne. » Elle hausse les épaules, et il en tombe de la poussière. « Il m'a demandé s'il "
				 "restait de la place, en bas. »",
		"autre_l": "« Toujours sur ce chantier ? »", "autre": "« On m'a payé trois orteils. » Elle frappe. « Je lui fais trois orteils. »"},
	"mucia": {"lieu": CHANTIER, "nom": "Mucia", "race": "hobbit", "fin": "(La laisser à ses comptes.)",
		"desc": "Intendante d'Anicius. Elle signe à sa place, et paie avec ce qui n'existe pas.",
		"vu": "Une hobbit au chignon serré, un boulier sous le bras.",
		"accueil": "Une hobbit au chignon serré déplace trois boules de son boulier, en remet une. « Si c'est une facture, mettez-la avec les autres. » "
				   "Elle montre une caisse.",
		"dit": [("maitre", "« Il croit vraiment à tout cela ? »", None,
				 "« Il pleure devant les bustes, le soir. Les vrais. » Elle fait claquer une boule. « On ne ruine pas une maison par mensonge. On la ruine par "
				 "sincérité. »")],
		"issue": ("empereur", "taire"), "titre": "Le prix du silence", "xp": 100, "cuivre": 4000,
		"q_desc": "Mucia, l'intendante d'Anicius, est prête à acheter le dossier d'Eutrope et le silence qui va avec. Apportez-le-lui au chantier du "
				  "triomphe. Ce choix est définitif.",
		"offre": "« J'ai lu l'arbre d'Eutrope. »",
		"propose": "Le boulier ne claque plus. « Combien ? » Elle n'attend pas. « Je vous donne ce qu'il reste des rideaux de la villa. Vous, vous me donnez "
				   "ces papiers, et je les garde. Pas pour lui. Contre lui. »",
		"oui": "« Marché conclu. »", "accepte": "« Ne me le montrez pas ici. Il a une vue excellente, pour ce qui ne le regarde pas. »",
		"rappel_l": "« Notre affaire… »", "rappel": "« Les papiers d'abord. Je connais les gens qui ont une copie : ils n'en ont jamais. »",
		"remettre": "Lui glisser le dossier.",
		"remis": "Elle le fait disparaître sous son boulier et vous compte la somme sans se tromper. Puis elle prend une feuille neuve et écrit, tout en haut : "
				 "« Paccia, orteils ». « Il signera, dit-elle. Désormais, il signera tout. »",
		"apres_l": "« Il signe ? »", "apres": "« Sans lire. » La caisse des factures est presque vide. Elle n'a pas l'air d'en être fière, ni autrement.",
		"autre_l": "« Les comptes sont bons ? »", "autre": "« Ils le seront quand on aura vendu les rideaux. » Elle regarde le pied de marbre. « Et ça, si quelqu'un "
				 "chausse grand. »"},
	# ══ II ══
	"rabirius": dict(RABIRIUS, quete={"affaire": "grain", "titre": "Le prix du grain", "xp": 300, "cuivre": 1500,
		"desc": "Rabirius, négociant à Ripa, a perdu trois convois de grain entre le port et ses entrepôts. Il veut qu'on en retrouve les bordereaux. "
				"Voyez les gens du quai : Fausta, qui tient la trappe des caves, et l'ancien comptable Vibius.",
		"offre": "« On dit que vous avez perdu des convois. »",
		"propose": "« Trois. » Il essuie un œil sec. « Retrouvez-moi les bordereaux, que mes associés du Sénat voient bien que je n'y suis pour rien. Ils "
				   "doivent traîner dans les caves. On n'y descend plus trop, à cause des bêtes. »",
		"oui": "« Je descendrai. »", "accepte": "« Fausta a la barre de la trappe. Et n'écoutez pas trop le vieux Vibius. Il compte tout haut. »",
		"rappel_l": "« Vos bordereaux… »", "rappel": "« Trois feuillets, dans les caves. Fausta vous ouvrira. Prenez une lampe, et pas de fromage. »",
		"remettre": "Lui remettre les trois bordereaux.",
		"remis": "Il les lit à bout de bras, et un coin de sa bouche remonte. « Perdus. C'est écrit. » Il les plie très petit. « Vous avez causé avec Vibius, "
				 "on m'a dit. Un homme fatigué. S'il vous a donné quelque chose, revenez m'en parler avant d'en parler. »",
		"apres_l": "« Vos associés sont rassurés ? »", "apres": "« Ils dorment. » Il n'a pas l'air d'en dire autant de lui."}),
	"rabirius_apres": dict(RABIRIUS, variante_de="rabirius", issue=("grain", "negocier"), titre="Un cuivre de moins", xp=100, cuivre=5000,
		q_desc="Rabirius baisserait le prix du grain, un peu, contre les registres de Vibius et votre silence. Apportez-les-lui au quai aux grains. Ce "
			   "choix est définitif.",
		offre="« Vibius tenait un second registre. »",
		propose="Le grain lui coule entre les doigts, jusqu'au dernier. « Asseyez-vous. » Il n'y a pas de siège. « Je baisse le boisseau. Pas de beaucoup : si je "
				"le baisse trop, on saura qu'il pouvait baisser. Et vous, vous avez de quoi voyager. »",
		oui="« D'accord. »", accepte="« Je savais qu'on pouvait compter ensemble. »",
		rappel_l="« Le prix du boisseau… »", rappel="« Il descend quand les registres arrivent. Un sac contre un sac. »",
		remettre="Lui céder les registres de Vibius.",
		remis="Il feuillette, s'arrête, revient en arrière. « Il écrivait même mes éternuements. » Il jette le tout dans un sac vide et tire le cordon. Dehors, on "
			  "efface déjà l'ardoise des prix. On y écrit le nouveau. Un cuivre de moins.",
		apres_l="« Le prix tient ? »", apres="« Il tient. » Il tapote un sac plein. « On me salue, dans la rue. Un peu. C'est agréable. »",
		autre_l="« Les affaires vont bien ? »", autre="Les trois chats ont maigri. « On m'a compris de travers », dit Rabirius. Il a gardé la fourrure, il la serre des "
			  "deux mains."),
	"fausta": {"lieu": QUAI, "nom": "Fausta", "race": "ogre", "fin": "(La laisser porter.)",
		"desc": "Débardeuse du quai de Ripa. On la paie pour porter, et un peu plus pour ne pas compter.",
		"vu": "Une ogresse, un sac sur chaque épaule, une barre de fer en travers des reins.",
		"accueil": "Une ogresse pose deux sacs, sans bruit, comme on couche des enfants. « Si vous restez là, vous aurez de la farine partout. »",
		"combat": {"salle": S_CAVES, "l": "« Rabirius dit que vous tenez la trappe. »",
				   "texte": "« Je tiens la barre. La trappe, c'est elles qui la tiennent. » Un choc fait sauter la poussière du fer. « Des rats. Gros. Avec tout ce "
							"qu'on a descendu, ils ont fait des petits. Et il y a une chose des vieilles tombes, avec eux. »",
				   "oui": "« Ouvrez. »", "ouvre": "La barre tombe. Une odeur de grain chaud monte, et des dizaines de petits yeux.",
				   "refus": "« Pas maintenant. Le quai est plein. »",
				   "apres_l": "« C'était plein de sacs, en bas. »",
				   "apres": "Elle regarde ailleurs. « Jusqu'au plafond. Je sais. C'est moi qui les ai descendus. »"},
		"don": {"objet": "item:bordereaux_des_trois_convois", "quand": "vaincu", "affaire": "grain", "l": "« Je cherche trois bordereaux. »",
				"fait": "Elle ne va pas les chercher dans la cave. Elle les tire de son corsage. « C'est mes croix, dessus. Deux cuivres la croix. J'ai trois petits. » "
						"Elle vous les tend. « Vibius sait lire ce que ça veut dire. Moi, je sais juste que je les ai faites. »"}},
	"vibius": {"lieu": QUAI, "nom": "Vibius", "race": "hobbit", "fin": "(Le laisser compter.)",
		"desc": "Ancien comptable du Sénat, congédié pour excès de précision.",
		"vu": "Un vieux hobbit qui compte les sacs à voix basse, et recommence.",
		"accueil": "Un vieux hobbit pointe les sacs du doigt. « Deux cent douze. Deux cent douze ce matin aussi. Et on en vend. » Il vous aperçoit et se tait.",
		"enigme": {"affaire": "grain", "l": "« Vous comptez pour qui ? »", "parole": "« Pour moi. Personne d'autre n'en veut. » Il étale trois feuillets, et surveille l'escalier."},
		"don": {"objet": "item:registres_de_vibius", "affaire": "grain", "l": "« Vous avez gardé une trace ? »",
				"fait": "Il s'assoit sur un sac, le fouille sous lui, en tire un gros cahier tiède. « Dix ans. J'y mettais aussi ce que je ne devais pas mettre. » Il vous le "
						"pose sur les bras. « Marozia aime les chiffres. Nonia, au Trastevere, aime le pain. Rabirius aime le silence. Moi, j'aimerais dormir. »"},
		"dit": [("arche", "« C'est quoi, cette vieille colonne : “par l'arche” ? »", "resolue:grain",
				 "« Le grain qui venait par la porte de Carthage. Avant. » Il pose le doigt sur une colonne vide. « Mon maître la recopiait, son maître aussi. On trace le "
				 "trait, on met zéro. Personne ne m'a jamais dit pourquoi elle s'arrête. J'ai demandé une fois. J'étais encore employé. »")]},
	"nonia": {"lieu": RUELLE, "nom": "Nonia", "race": "humain", "fin": "(Prendre congé.)",
		"desc": "Boulangère du Trastevere. Elle cuit de nuit et livre avant qu'on ait le temps de refuser.",
		"vu": "Une femme aux bras blancs de farine, un panier à chaque coude.",
		"accueil": "Une femme aux avant-bras blancs pose une miche sur un rebord de fenêtre, frappe au volet et s'en va avant qu'on ouvre.",
		"dit": [("gratuit", "« Vous ne leur demandez rien ? »", None,
				 "« Les petits, ça mange en marchant, on n'a pas le temps de compter. » Elle retourne son panier vide. « Ma farine, si. Elle est passée du simple au double. "
				 "Je mets de la fève. Ne le dites pas. Ils font semblant de ne pas sentir. »")],
		"issue": ("grain", "redistribuer"), "titre": "Les charrettes sans lanterne", "xp": 200, "cuivre": 500,
		"q_desc": "Les registres de Vibius disent où dort le grain caché. Nonia et ses voisins iraient le chercher. Apportez-les-lui, ruelle des Porteuses-d'Eau. Ce choix "
				  "est définitif.",
		"offre": "« Si vous saviez où est le grain ? »",
		"propose": "Elle pose ses paniers. « J'irais. » Elle montre les volets, l'un après l'autre. « Le tanneur a une charrette. La veuve du trois a un âne. Celui d'en face ne parle "
				   "à personne, il fera le guet. Il me faut juste les adresses. »",
		"oui": "« Vous les aurez. »", "accepte": "« Alors je vais dire à la veuve de nourrir son âne. »",
		"rappel_l": "« Pour cette nuit… »", "rappel": "« Les registres du vieux comptable. Sans eux, on ouvrirait la mauvaise porte, et une seule fois. »",
		"remettre": "Lui donner les registres.",
		"remis": "On a graissé les essieux avec du beurre. Pas un mot de la nuit ; seulement des sacs, de main en main, et Fausta qui en porte quatre et ne regarde personne. À "
				 "l'aube, Nonia ouvre son four. Elle vous tend la première miche. Il n'y a pas de fève dedans.",
		"apres_l": "« Le pain est meilleur. »", "apres": "« On a caché le reste chez tout le monde. S'ils veulent le reprendre, il faudra visiter la ville entière. »",
		"autre_l": "« Le four tourne ? »", "autre": "« Il tourne. » Elle vous donne quand même un quignon. On y sent la fève."},
	"jordan": {"lieu": QUAI, "nom": "Jordan Pierleoni", "race": "felin", "fin": "(Le laisser compter les roues.)",
		"desc": "Un Pierleoni. Sa famille a perdu le péage d'un pont, et n'en a jamais fini avec les charrettes.",
		"vu": "Un félin en pourpoint vert, accoudé, qui fait un nœud à une ficelle à chaque charrette.",
		"accueil": "Un félin en pourpoint vert fait un nœud à une ficelle. Une charrette passe. Il en fait un autre. « Quarante et un. À un cuivre l'essieu, on nous doit "
				   "un palais. »",
		"dit": [("nuit", "« Il en passe aussi la nuit ? »", None,
				 "« Surtout la nuit. Lourdes à l'aller, vides au retour. » Ses pupilles s'arrondissent. « Mais on ne m'a rien demandé. On ne demande jamais rien aux Pierleoni. »"),
				("arche", "« Vous savez où était la porte de Carthage ? »", None,
				 "« Sous ces greniers. » Il tape du talon. « Mon oncle disait : sous l'Aventin. Ma tante, sous le Circus. Ils ne se sont plus parlé. » Il refait un nœud. « Ce qui est sûr, "
				 "c'est que ceux qui vendent le grain n'aimeraient pas qu'on creuse. »")],
		"issue": ("lampes", "exploiter"), "titre": "À l'unanimité", "xp": 100, "cuivre": 6000,
		"q_desc": "Jordan Pierleoni paierait le carnet des lampes, pour tenir les autres familles. Apportez-le-lui au quai aux grains. Ce choix est définitif.",
		"offre": "« Un carnet plein de sénateurs, ça vous dit ? »",
		"propose": "La ficelle lui échappe. Une charrette passe, il ne la compte pas. « On nous rirait encore au nez, avec ça ? » Il se lisse une oreille. « Je ne ferais de mal à personne. Je "
				   "leur dirais seulement bonjour. En les regardant un peu plus longtemps. »",
		"oui": "« Je vous l'apporte. »", "accepte": "« Prenez la rue du bas. Il n'y a pas de balcon. »",
		"rappel_l": "« Le carnet… »", "rappel": "« Pas de copie. Une copie, c'est un cousin de trop. »",
		"remettre": "Lui vendre le carnet des lampes.",
		"remis": "Il lit debout, ses lèvres bougent, et son sourire s'en va page après page. « Celui-là a fait sauter ma fille sur ses genoux. » Il paie. Il tient parole aussi : Lucius sort le soir même, par la "
				 "grande porte. Le notaire du sénateur lui tenait le manteau.",
		"apres_l": "« Le Sénat vous écoute ? »", "apres": "« Religieusement. » Il a rangé la ficelle. « On ne m'invite plus à dîner. On me demande si je suis libre. »",
		"autre_l": "« Combien de charrettes ? »", "autre": "« J'ai perdu le compte. » Il regarde sa ficelle, contrarié. « J'ai recommencé. »"},
	# ══ III ══
	"apicius": dict(APICIUS, quete={"affaire": "banquet", "titre": "Le banquet des derniers jours", "xp": 300, "cuivre": 1500,
		"desc": "Apicius donne un banquet de vingt-deux services. La caisse du dernier a disparu avec le cuisinier Matius, renvoyé, qui loge au Trastevere, ruelle des "
				"Porteuses-d'Eau. Rapportez-la dans la salle du grand banquet. Sur place, la goûteuse Chreste sait pourquoi il est parti.",
		"offre": "« Vous cherchez des bras ? »",
		"propose": "« Je cherche une caisse. » La cuillère fait un petit rond. « Mon dernier service. On me l'a apportée de très loin, et de très bas. Mon cuisinier est parti avec, par "
				   "dépit. Matius. Il doit cuire des soupes au Trastevere. »",
		"oui": "« Je vous la ramène. »", "accepte": "« Gardez-la froide. Et ne l'ouvrez pas, vous auriez faim. »",
		"rappel_l": "« Votre caisse… »", "rappel": "« Le vingt-deuxième service ! Que voulez-vous que je serve après le vingt et unième ? Du fromage ? »",
		"remettre": "Déposer la caisse froide à ses pieds.", "image_remis": "INCENDIE",
		"remis": "On applaudit la caisse. Puis un serviteur entre en courant, de la suie au visage, et s'arrête, parce que personne ne s'arrête. « Le Trastevere brûle. La fontaine est à "
				 "sec. » Derrière les colonnes, le ciel est orange. Les convives se tournent vers leur hôte. « Après le dessert, dit Apicius. On enverra les gardes. »\n\nUne naine "
				 "vous regarde, près du mur. Elle touche la clé pendue à son cou.",
		"apres_l": "« Il reste du dessert ? »", "apres": "« Toujours. » Il regarde la porte par où l'on emporte les plats."}),
	"apicius_apres": dict(APICIUS, variante_de="apicius", issue=("banquet", "diner"), titre="Le vingt-deuxième service", xp=100, cuivre=4000,
		q_desc="Apicius veut récupérer la clé de ses celliers et vous garde une place à sa table, où l'on parle librement. Rapportez-la-lui dans la salle du grand banquet. Ce choix "
			   "est définitif.",
		offre="« Il reste une place, à votre table ? »",
		propose="« Près de moi. » Un convive se pousse. « On m'a pris une clé. Rendez-la-moi et asseyez-vous. Vous entendrez des choses qu'on ne dit que la bouche pleine. »",
		oui="« J'ai faim. »", accepte="On vous verse du vin. Dehors, quelqu'un court dans la rue.",
		rappel_l="« Votre clé… »", rappel="« Mes celliers sont ouverts à n'importe qui, vous rendez-vous compte ? »",
		remettre="Poser la clé près de son assiette, et s'asseoir.",
		remis="Le vingt-deuxième service a cuit une heure. On vous raconte tout : qui achète, qui vend, qui dort chez qui, combien de sacs publics ont fini en croûte dorée. Vers minuit, "
			  "la lueur baisse, toute seule. « Vous voyez, dit Apicius. Il suffisait d'attendre. »",
		apres_l="« Quand est le prochain ? »", apres="« Vous êtes sur la liste. » Il le dit comme on remet une médaille.",
		autre_l="« Et le prochain banquet ? »", autre="« Il n'y aura plus de vingt-deuxième service. » Il repose la petite cuillère. « Les gens mangent en regardant la porte, maintenant. »"),
	"chreste": {"lieu": BANQUET, "nom": "Chreste", "race": "nain", "fin": "(La laisser attendre.)",
		"desc": "Goûteuse d'Apicius. Elle goûte, puis elle attend.",
		"vu": "Une naine en tunique de service, assise contre le mur, une coupelle vide sur les genoux.",
		"accueil": "Une naine en tunique blanche est assise contre le mur, les mains à plat sur les genoux. « Je travaille, dit-elle. J'attends de voir. »",
		"enigme": {"affaire": "banquet", "l": "« Qui est malade, ici ? »", "parole": "« Ceux du mur. Pas ceux des lits. » Elle se pousse pour que vous voyiez les coupelles."},
		"don": {"objet": "item:cle_des_celliers_d_apicius", "affaire": "banquet", "quand": "apres", "l": "« Cette clé, elle ouvre quoi ? »",
				"fait": "Elle passe la chaîne par-dessus sa tête. « Les celliers. Et la citerne, celle des fontaines à vin. Il y a de quoi noyer la rue. » Elle vous la met dans la main. « Rufilla "
						"est en bas avec trois seaux. L'édile mange, là, au deuxième lit. Matius est dans la ruelle, et il a son sel. Dépêchez-vous de choisir. »"},
		"dit": [("caisse", "« Matius a volé la caisse ? »", "pendant:banquet",
				 "« Il l'a emportée loin de nous. » Elle regarde les coupelles. « Trouvez d'abord ce qu'il y a dedans. Il ne la rendra qu'à quelqu'un qui le sait. »")]},
	"matius": {"lieu": RUELLE, "nom": "Matius", "race": "elfe", "fin": "(Le laisser touiller.)",
		"desc": "Cuisinier renvoyé par Apicius. Il a gardé sa cuillère.",
		"vu": "Un elfe en tablier taché, penché sur un chaudron posé à même la rue.",
		"accueil": "Un elfe en tablier touille un chaudron, au milieu de la ruelle. Une file d'enfants tient des bols. « Pas de crème, pas de paon. C'est chaud. Suivant. »",
		"don": {"objet": "item:caisse_du_dernier_service", "affaire": "banquet", "l": "« Des champignons de nacre, mangés crus. »",
				"fait": "La louche s'arrête. « Trois heures de feu ! Je l'ai dit, je l'ai écrit sur le mur ! » Il va chercher la caisse sous un escalier. « Prenez. Dites à celui qui m'a remplacé "
						"de les cuire. C'est un gamin, on ne le paie même pas. Dites-lui trois heures. »"},
		"dit": [("caisse", "« Apicius réclame sa caisse. »", "pendant:banquet",
				 "« Qu'il réclame. » Il remplit un bol. « Demandez d'abord à Chreste, contre le mur, pourquoi elle a les lèvres qui brillent. »")],
		"issue": ("banquet", "saler"), "titre": "Une pincée de sel", "xp": 150, "cuivre": 1000,
		"q_desc": "Matius veut entrer dans les celliers d'Apicius et saler tout ce qui s'y trouve. Donnez-lui la clé, ruelle des Porteuses-d'Eau. Ce choix est définitif.",
		"offre": "« Et si on gâchait son dessert ? »",
		"propose": "Il sourit, pour la première fois. « Il me reste un tonneau de sel. Un cuisinier, ça ne casse rien. Ça assaisonne. » Une cendre tombe dans la soupe. Il lève les yeux vers le "
				   "bout de la ruelle. « Il faut choisir vite. »",
		"oui": "« Prenez votre tonneau. »", "accepte": "« Donnez-moi une heure. Non. Une demie. »",
		"rappel_l": "« Pour les celliers… »", "rappel": "« La clé de Chreste. Le reste, je connais le chemin, j'y ai passé vingt ans. »",
		"remettre": "Lui donner la clé des celliers.",
		"remis": "Vous entendez les cris depuis la rue. D'abord un, puis vingt-deux. Matius ressort par la petite porte, blanc jusqu'aux coudes. Il rit. Et puis il voit le ciel, au-dessus du "
				 "Trastevere, et il se met à courir.",
		"apres_l": "« On parle encore de ce dessert. »", "apres": "« On m'a proposé une place. » Il touille. « Il manque trois bols dans la file. Ils ont déménagé, je crois. J'ai demandé. »",
		"autre_l": "« Qu'est-ce qu'il y a, aujourd'hui ? »", "autre": "« Des pois. Hier aussi. » Il vous tend un bol. Il a dû en racheter : ils ne sont plus noircis."},
	"rufilla": {"lieu": RUELLE, "nom": "Rufilla", "race": "oni", "fin": "(La laisser à ses seaux.)",
		"desc": "Sergente des vigiles, qui veillent sur les feux de Rome. Elle a onze postes à tenir, et six seaux.",
		"vu": "Une Oni à la peau rouge brique, une hache à crochet dans le dos, qui compte des seaux.",
		"accueil": "Une Oni à la peau rouge brique passe la main sur un mur, comme on tâte un front. « Tiède. » Elle va au suivant. « L'été, les toits d'ici n'attendent qu'une excuse. »",
		"dit": [("seaux", "« C'est tout ce que vous avez ? »", None,
				 "« J'en avais douze. On m'en a pris six pour rafraîchir du vin. » Elle renverse le dernier : une goutte. « De toute façon, avec cette fontaine… »")],
		"issue": ("banquet", "secourir"), "titre": "La chaîne des seaux", "xp": 250, "cuivre": 0,
		"q_desc": "Le Trastevere brûle, et la fontaine est à sec. La citerne d'Apicius est pleine. Apportez la clé des celliers à la sergente Rufilla, ruelle des Porteuses-d'Eau. Ce choix est "
				  "définitif.",
		"offre": "« Où est l'eau la plus proche ? »",
		"propose": "« Là-haut. » Elle montre le palais illuminé. « La citerne des fontaines à vin. J'ai demandé. On m'a dit : après le dessert. » Une poutre craque. Elle ne sursaute pas, elle "
				   "compte les gens derrière elle. « J'ai quarante bras et pas de clé. »",
		"oui": "« Je vais vous l'ouvrir. »", "accepte": "« Courez. Moi, je fais la file. »",
		"rappel_l": "« La citerne… »", "rappel": "« La clé ! La goûteuse la porte au cou ! »",
		"remettre": "Lui lancer la clé.",
		"remis": "La file va du palais à la ruelle. Des porteuses, un tanneur, deux invités en pourpre qui ont posé leur coupe. Les seaux montent vides, descendent pleins, sentent encore le vin. "
				 "À l'aube, tout est noir, tout fume, et tout le monde se compte. Rufilla compte deux fois. « Tous », dit-elle, et elle s'assoit par terre.",
		"apres_l": "« Combien de seaux, maintenant ? »", "apres": "« Dix-neuf. » Elle les a mis en rang. « Il y en a deux en argent. Personne n'est venu les réclamer. »",
		"autre_l": "« Le feu est éteint ? »", "autre": "« À l'aube. Il n'avait plus rien à manger. » Trois maisons manquent, dans la rangée. Elle a posé un seau devant chacune."},
	"volumnia": {"lieu": BANQUET, "nom": "Volumnia", "race": "humain", "fin": "(La laisser à son assiette.)",
		"desc": "Édile de Rome. Elle a la charge des marchés, et beaucoup d'invitations.",
		"vu": "Une femme en robe de fête, un insigne d'édile à demi caché sous une guirlande.",
		"accueil": "Une femme en robe de fête repousse une assiette, en accepte une autre. Sous la guirlande, on devine un insigne. « Je ne travaille pas ce soir », dit-elle avant qu'on lui parle.",
		"dit": [("marches", "« Vous surveillez les marchés ? »", None,
				 "« Les poids, les prix, la fraîcheur. » Elle mâche moins vite. « Je sais ce que coûte chaque chose sur cette table. J'essaie de ne pas faire l'addition. »")],
		"issue": ("banquet", "confondre"), "titre": "L'inventaire", "xp": 200, "cuivre": 1000,
		"q_desc": "Les celliers d'Apicius contiennent des vivres destinés aux distributions publiques. L'édile Volumnia, à sa table, peut les faire ouvrir devant tous. Donnez-lui la clé, dans la "
				  "salle du grand banquet. Ce choix est définitif.",
		"offre": "« D'où viennent ces sacs marqués du Sénat ? »",
		"propose": "Elle repose son verre exactement sur la trace qu'il avait laissée. « Je ne peux pas forcer une porte. » Elle regarde les autres lits, un par un. « Si quelqu'un l'ouvrait, en "
				   "revanche, je serais bien obligée de regarder. »",
		"oui": "« Vous regarderez. »", "accepte": "Elle retire la guirlande. L'insigne brille mal, il n'a pas servi depuis longtemps.",
		"rappel_l": "« Les celliers… »", "rappel": "« Apportez-moi de quoi ouvrir. Et ne me laissez pas le temps de réfléchir. »",
		"remettre": "Lui tendre la clé, devant tout le monde.",
		"remis": "Elle se lève. Les musiciens s'arrêtent d'eux-mêmes. On l'entend compter, en bas, d'une voix qui porte : onze sacs au sceau de la distribution, quatre tonneaux, l'huile des écoles. "
				 "Personne ne mange plus. Dehors, la lueur orange a gagné une rue. « Écrivez aussi l'heure », dit Volumnia, plus bas.",
		"apres_l": "« Et l'inventaire ? »", "apres": "« Affiché. Apicius a payé l'amende. » Elle ne porte plus de guirlande. « Les trois maisons, je ne savais pas dans quelle colonne les mettre. »",
		"autre_l": "« Vous travaillez, ce soir ? »", "autre": "« Non. » Elle a retourné son insigne. On ne voit que l'épingle."},
	# ══ IV ══
	"caecilia": {"lieu": AUBERGE, "nom": "Cæcilia", "race": "hobbit", "fin": "(La laisser à sa soupe.)",
		"desc": "Dame d'une bonne famille du Palatin. Elle cherche son fils sans le dire.",
		"vu": "Une hobbit voilée, seule à sa table, deux couverts devant elle.",
		"accueil": "Une hobbit voilée est assise devant deux couverts. La soupe ne fume plus. Quand la porte s'ouvre, elle regarde d'abord la taille de qui entre.",
		"quete": {"affaire": "lampes", "titre": "Les chambres de Marozia", "xp": 300, "cuivre": 1500,
			"desc": "Lucius, le fils adulte de Cæcilia, a disparu après une réception chez Marozia. Cherchez-le discrètement : l'antichambre de Marozia, puis la maison des lampes, à Suburre. "
					"Rapportez à Cæcilia, à La Table des Sept Péchés, une preuve qu'il est en vie.",
			"offre": "« Vous attendez quelqu'un ? »",
			"propose": "« Mon fils dîne ici le mardi. » On n'est pas mardi. « Il a vingt-six ans, il fait ce qu'il veut. Il est allé à une réception, chez Marozia. Il n'en est pas revenu fâché, "
					   "ni ivre. Il n'en est pas revenu. » Elle redresse le second couvert. « Demandez sans demander. »",
			"oui": "« Comment s'appelle-t-il ? »", "accepte": "« Lucius. » Elle regarde autour d'elle, comme si le prénom avait fait du bruit. « Marozia vous parlera peut-être, dans l'antichambre. "
					   "Elle parle volontiers aux gens qui ne sont personne. Pardon. »",
			"rappel_l": "« À propos de Lucius… »", "rappel": "« Chez Marozia. Et puis à Suburre, il parlait d'une maison avec des lampes. Il disait : tu ne comprendrais pas. »",
			"remettre": "Poser l'anneau devant elle.",
			"remis": "Elle le passe à son pouce. Il tient. « Il est vivant. » Elle ne pose pas la question suivante tout de suite. « Il aurait pu sortir, et il ne l'a pas fait. Il y a quelqu'un d'autre, "
					 "dans cette maison. » Elle pousse vers vous le second couvert. « Faites ce que vous croyez juste. Mais faites-le vite. »",
			"apres_l": "« Des nouvelles de Lucius ? »", "apres": "« Il a mangé, mardi. » Elle remue sa soupe, qui fume. « Il n'a pas parlé. Il a mangé. »", "apres_issue": True}},
	"thais": {"lieu": LAMPES, "nom": "Thaïs", "race": "elfe", "fin": "(Se perdre dans la musique.)",
		"desc": "Hôtesse de la maison des lampes, à Suburre. La maison ne lui appartient pas.",
		"vu": "Une elfe en robe sombre, qui allume et éteint les lampes sans jamais se presser.",
		"accueil": "Une elfe en robe sombre baisse la mèche d'une lampe bleue. « Ici, on cause, on joue, on boit. Le reste ne regarde que ceux qui sont d'accord. » Elle marque un temps. « En principe. »",
		"enigme": {"affaire": "lampes", "l": "« Que vend-on, ici ? »", "parole": "« C'est la mauvaise question », dit-elle, et elle ouvre la main sur quatre jetons."},
		"don": {"objet": "item:carnet_des_lampes", "affaire": "lampes", "l": "« Vous notez tout, n'est-ce pas ? »",
				"fait": "Elle décroche une lampe éteinte. Le carnet est dans le socle. « Mon assurance. Le propriétaire est sénateur, il envoie son notaire. S'il m'arrive quelque chose… » Elle vous le "
						"donne, et ses doigts restent un instant dessus. « Il est arrivé quelque chose. Pas à moi. Prenez. »"},
		"dit": [("marozia", "« C'est Marozia qui commande ? »", "resolue:lampes",
				 "« Elle ? Elle écoute à une porte sur trois. » Thaïs rit tout bas. « Et l'hiver dernier, elle a fait sortir deux des nôtres, une nuit, avant qu'une famille vienne les chercher. Elle ne "
				 "vous le dira pas. Elle dirait que cela l'arrangeait. »")]},
	"lucius": {"lieu": LAMPES, "nom": "Lucius", "race": "hobbit", "fin": "(Redescendre sans bruit.)", "presence": "lucius",
		"desc": "Fils de Cæcilia. Il a posé une question à voix haute, dans une maison où l'on parle bas.",
		"vu": "Derrière la porte sans lampe, un jeune hobbit aux yeux cernés.",
		"accueil": "Derrière la porte sans lampe, un jeune hobbit est assis au bord d'un lit. La clé est dehors. Il parle tout bas. « Vous n'êtes pas le notaire. »",
		"don": {"objet": "item:anneau_de_lucius", "affaire": "lampes", "l": "« Votre mère vous cherche. »",
				"fait": "Il retire l'anneau, non sans mal. « Dites-lui que je mange. » Il jette un œil au couloir. « Le notaire me laisserait sortir, si je signais que je n'ai rien vu. Syra, elle, ne "
						"sortirait pas. Alors je ne signe pas. »"},
		"dit": [("syra", "« Qui est Syra ? »", None,
				 "« Elle a une dette. Son père, en fait. On lui demande de faire parler les gens. Moi, par exemple. » Ses oreilles rougissent. « Elle me l'a dit. Le troisième soir. Personne ne lui avait "
				 "demandé de me le dire. »")],
		"issue": ("lampes", "liberer"), "titre": "À voix haute", "xp": 200, "cuivre": 500,
		"q_desc": "Lucius veut sortir avec le carnet des lampes et le lire sur le Forum. Apportez-le-lui, à la maison des lampes. Ce choix est définitif.",
		"offre": "« Si vous sortiez avec des preuves ? »",
		"propose": "Il se lève. « Je lirais tout. Les initiales aussi, on les reconnaîtra. » Puis il se rassoit. « Ils s'en prendront à la maison de ma mère. À Thaïs. Il faudra que Syra soit loin, avant "
				   "la première page. »",
		"oui": "« Tenez-vous prêt. »", "accepte": "« Je suis prêt depuis dix-neuf jours. »",
		"rappel_l": "« Pour sortir d'ici… »", "rappel": "« Le carnet de Thaïs. Sans lui, je ne suis qu'un fils de famille qui a mal dormi. »",
		"remettre": "Lui donner le carnet, et ouvrir la porte.",
		"remis": "Vous passez entre les lampes. Le notaire se lève, et se rassoit : trop de monde regarde. Syra est déjà partie, par la cour, un foulard de Thaïs sur la tête. Dehors, Lucius marche "
				 "vers le Forum. Il ne court pas. Il apprend la première ligne par cœur."},
	"syra": {"lieu": LAMPES, "nom": "Syra", "race": "ogre", "presence": "syra", "fin": "(La laisser à son plateau.)",
		"desc": "Elle sert à la maison des lampes. Elle doit la maison de son père à un sénateur.",
		"vu": "Une jeune ogresse qui porte un plateau et ne renverse jamais rien.",
		"accueil": "Une ogresse d'une trentaine d'années passe entre les tables, un plateau à bout de bras. Rien ne tremble dans les verres. « Lampe jaune, à gauche. C'est la plus calme. »",
		"dit": [("dette", "« Vous travaillez ici depuis longtemps ? »", None,
				 "« Six ans. J'en devais deux. » Elle essuie un cercle de vin. « Il y a des intérêts. On m'a expliqué, avec un dessin. »")],
		"issue": ("lampes", "proteger"), "titre": "Neuf lits vides", "xp": 250, "cuivre": 0,
		"q_desc": "Le carnet des lampes dit aussi qui est tenu, et par quelle dette. Syra s'en servirait pour faire partir les siens. Donnez-le-lui, à la maison des lampes. Ce choix est définitif.",
		"offre": "« Combien voudraient partir ? »",
		"propose": "Elle pose le plateau. C'est la première fois. « Huit. Neuf avec moi. » Elle parle vers le mur. « Il faudrait savoir ce qu'on a écrit sur chacun. Pour qu'on ne nous le relise pas "
				   "ailleurs. Et une barque. La barque, j'ai. »",
		"oui": "« Je trouverai ce qui est écrit. »", "accepte": "« Ne me regardez plus, maintenant. » Elle a repris le plateau.",
		"rappel_l": "« Pour les neuf… »", "rappel": "« Le carnet. Thaïs le cache où il y a de la lumière. »",
		"remettre": "Glisser le carnet sous son plateau.",
		"remis": "Elle déchire neuf pages, une par une, et les brûle à neuf lampes. Le reste, elle vous demande de le jeter au Tibre. La nuit suivante, une barque descend le fleuve, sans feu. Neuf "
				 "personnes, et un hobbit qui rame mal. Personne ne leur demande leur nom.",
		"apres_l": "« Vous êtes encore là ? »", "apres": "« Je suis revenue chercher la clé de chez mon père. » Elle vous la montre. « Le bateau repart mardi. Lucius, lui, dîne chez sa mère. »",
		"autre_l": "« Et cette dette ? »", "autre": "« Quelqu'un l'a rachetée, ou brûlée. On ne m'a pas dit. » Elle porte toujours son plateau. « Je peux sortir l'après-midi. Je vais jusqu'au pont. »"},
	"marozia_antichambre": {"lieu": ANTICHAMBRE, "nom": "Marozia", "race": "humain", "fin": "(Se retirer.)", "presence": "marozia", "portrait": "marozia_senatrix_humain_f_rome01.webp",
		"desc": "Senatrix d'une très vieille famille de Rome.",
		"vu": "Marozia traverse sa propre antichambre, sans hâte. Les bancs se sont tus.",
		"accueil": "Marozia s'est arrêtée au milieu de sa propre antichambre. Les quémandeurs regardent leurs pieds. « Vous n'êtes pas sur la liste d'Albéric, dit-elle. J'aime assez. »",
		"dit": [("disparu", "« Un jeune homme a disparu, après votre réception. »", "pendant:lampes",
				 "« À Rome, personne ne disparaît. On cesse seulement de demander où il est. » Elle rajuste son anneau. « Vous demandez, vous. Voilà qui est rafraîchissant. À Suburre, il y a une maison "
				 "où l'on aime les lampes. Je n'y suis jamais allée. »"),
				("vous", "« Vous saviez. »", "resolue:lampes",
				 "« Je sais beaucoup de choses que je n'ai pas faites. » Elle le dit sans se défendre. « Si je fermais cette maison, il s'en ouvrirait trois, et je n'aurais plus d'oreille dans "
				 "aucune. Trouvez-moi une meilleure réponse. Je la cherche depuis dix ans. »")],
		"issue": ("lampes", "allier"), "titre": "Une oreille de moins", "xp": 150, "cuivre": 3000,
		"q_desc": "Marozia ferait sortir Lucius et reprendrait la maison des lampes, en échange du carnet. Apportez-le-lui dans son antichambre. Ce choix est définitif.",
		"offre": "« J'ai peut-être quelque chose pour vous. »",
		"propose": "D'un geste, elle fait sortir les bancs. Tous. « Le garçon rentre ce soir. La maison change de main avant l'aube, les dettes avec elle. » Elle attend. « Vous vous demandez ce que "
				   "j'en ferai ? C'est la bonne question. Je n'y répondrai pas. »",
		"oui": "« Le garçon d'abord. »", "accepte": "Elle claque des doigts. Albéric est déjà en train d'écrire une adresse.",
		"rappel_l": "« Notre arrangement… »", "rappel": "« J'ai tenu ma part pendant que vous montiez l'escalier. À vous. »",
		"remettre": "Lui remettre le carnet des lampes.",
		"remis": "Elle ne l'ouvre pas devant vous. « On me dira que je suis devenue pire. » Elle glisse le carnet dans sa manche. « Les gens de cette maison dormiront chez eux. Notez les deux, vous qui "
				 "notez. » En bas, une litière s'arrête, rideaux fermés.",
		"apres_l": "« Qu'avez-vous fait du carnet ? »", "apres": "« Je l'ai lu une fois. J'ai une excellente mémoire, hélas. » Elle passe sans ralentir.",
		"autre_l": "« Lucius est rentré. »", "autre": "« Je l'ai appris par la rue. » Elle vous détaille un peu plus longtemps que la dernière fois. « C'est la première chose, cette année, que j'apprends "
				 "par la rue. »"},
	# ══ V ══
	"hilaire_curie": dict(HILAIRE, quete={"affaire": "noms", "titre": "Les noms effacés", "xp": 300, "cuivre": 1000,
		"desc": "Le graveur Filocalus est tombé de son échafaudage après avoir envoyé un message au greffier Hilaire. Voyez son atelier, près du Capitole, et son apprentie Prisca. Hilaire, à la Curie, "
				"veut savoir ce qu'il y avait sur la dernière pierre.",
		"offre": "« C'est votre ami qui est tombé ? »",
		"propose": "« Nous nous écrivions. Trente ans. Nous nous étions vus deux fois. » Il déplie un billet et le lit sans l'intonation : « Les noms que vous m'avez demandé de graver ne sont pas ceux qui "
				   "devraient être là. » Il le replie dans les mêmes plis. « C'est moi qui lui avais transmis la commande. »",
		"oui": "« Je vais voir l'atelier. »", "accepte": "« Prisca, son apprentie, n'a rien voulu déplacer. Dites-lui… » Il cherche. Il écrit. Il barre. « Ne lui dites rien. »",
		"rappel_l": "« Pour Filocalus… »", "rappel": "« L'atelier est près du Capitole. Je veux savoir ce qu'il a vu sur cette pierre. Seulement cela. Pour commencer. »",
		"remettre": "Lui remettre l'estampage.",
		"remis": "Il l'approche de la lampe. Sous le nom des Crescentii, un autre apparaît, puis un troisième. « Ils se grattent les uns les autres. Depuis toujours. » Sa plume court, s'arrête. « J'ai "
				 "recopié tout cela, moi, sans regarder dessous. » Il range le billet dans la page. « S'il existe d'autres pierres, réfléchissez avant de me les apporter. Je ne sais que garder. »",
		"apres_l": "« Vous pensez encore à lui ? »", "apres": "« Il y a une lettre, sur mon bureau. Je l'avais commencée avant. » Il trempe sa plume. « Je la finis un peu chaque jour. »"}),
	"hilaire_curie_apres": dict(HILAIRE, variante_de="hilaire_curie", issue=("noms", "archiver"), titre="Une cote de plus", xp=150, cuivre=2000,
		q_desc="Hilaire garderait les plaques des gardiens de l'arche aux archives, et laisserait les familles en débattre. Apportez-les-lui à la Curie. Ce choix est définitif.",
		offre="« Que feriez-vous de vieilles plaques ? »",
		propose="« Une cote, une date, une armoire. » Il ne lève pas les yeux. « Les quatre familles viendront les lire. Séparément. Puis ensemble, si l'armoire est assez étroite. Ce n'est pas grand-chose. "
				"Mais rien ne se perd. »",
		oui="« Gardez-les bien. »", accepte="Il prépare l'étiquette. L'encre a le temps de sécher deux fois.",
		rappel_l="« Les plaques… »", rappel="« Vitalis les a, je crois. Il a demandé trois fois si l'on punissait encore les vols de marbre. »",
		remettre="Lui confier les quatre plaques.",
		remis="Il les pose côte à côte, et les bords se rejoignent. « Elles étaient d'un seul bloc. » Il reste longtemps sans écrire, et c'est la première fois que vous le voyez ainsi. Puis il ouvre son "
			  "registre. « Reçu ce jour. Quatre familles. Une arche. » Il souligne « une ».",
		apres_l="« Elles sont toujours là, ces plaques ? »", apres="« Les Frangipani viennent le matin. Les Colonna l'après-midi. J'ai mis la chaise de l'autre côté, hier. Ils se sont croisés. »",
		autre_l="« Il y a du monde, à la Curie ? »", autre="« On me demande si j'ai une copie. » Il ferme un tiroir du genou. « Je réponds que je suis greffier. Ils ne comprennent pas que c'est une réponse. »"),
	"prisca": {"lieu": GRAVEUR, "nom": "Prisca", "race": "humain", "fin": "(La laisser à ses lettres.)",
		"desc": "Apprentie du graveur Filocalus.",
		"vu": "Une jeune femme aux doigts gris, assise à côté d'une forme laissée dans la poussière.",
		"accueil": "Une jeune femme repasse au doigt une lettre déjà gravée. Un A. Elle fait le tour de la forme laissée au sol, sans jamais y poser le pied.",
		"enigme": {"affaire": "noms", "l": "« Je peux regarder l'échafaudage ? »", "parole": "« Regardez. Ne ramassez pas. » Elle s'est assise sur l'alphabet."},
		"don": {"objet": "item:estampage_de_la_derniere_pierre", "affaire": "noms", "l": "« Hilaire voudrait la dernière pierre. »",
				"fait": "Elle étale un papier, frotte au charbon, sans appuyer. Un nom monte. Puis, dessous, un autre. « Il l'avait vu. Il disait : la pierre se souvient mieux que nous, il suffit de la "
						"chatouiller. » Elle roule la feuille. « Vitalis en a pris d'autres. Demandez-lui. Moi, je ne peux pas encore. »"},
		"dit": [("maitre", "« C'était un bon maître ? »", None, "« Il me faisait refaire les O. » Elle en montre un mur entier. « Quatre ans de O. » Le dernier est parfait. Il n'est pas daté.")],
		"issue": ("noms", "regraver"), "titre": "Tous les noms", "xp": 250, "cuivre": 0,
		"q_desc": "Prisca veut remettre au mur les plaques des gardiens de l'arche, avec tous les noms. Apportez-les-lui, à l'atelier de Filocalus. Ce choix est définitif.",
		"offre": "« Et si on les remettait à leur place ? »",
		"propose": "« Au mur ? Toutes ? » Elle regarde ses mains. « Ils viendront avec des maçons. » Elle prend quand même un ciseau, l'essaie sur l'ongle. « Je graverai profond. Il faudra qu'ils cassent le mur. »",
		"oui": "« Je vous les apporte. »", "accepte": "« Alors il me faut du plomb. Et du pain. Ça va être long. »",
		"rappel_l": "« Pour le mur… »", "rappel": "« Les quatre plaques de Vitalis. J'ai déjà fait les trous. »",
		"remettre": "Lui donner les quatre plaques.",
		"remis": "Elle travaille de nuit, à la lampe. Au matin, les passants s'arrêtent. Quatre familles, une seule phrase, et une arche. Tout en bas, un nom plus petit, tout frais : Filocalus. L'O est "
				 "parfait. Elle a posé le pied sur la forme, au sol, sans y penser.",
		"apres_l": "« Le mur tient ? »", "apres": "« Ils sont venus deux fois avec des maçons. » Elle affûte son ciseau. « Les maçons ont lu. Puis ils sont repartis. »",
		"autre_l": "« Vous gravez toujours ? »", "autre": "« Des enseignes. » Elle tourne la planche vers le mur. « Des noms qui paient. »"},
	"vitalis": {"lieu": GRAVEUR, "nom": "Vitalis", "race": "nain", "fin": "(Le laisser ranger.)",
		"desc": "Marbrier. Son atelier est en face de celui de Filocalus, depuis vingt ans.",
		"vu": "Un nain bien mis, qui range un atelier qui n'est pas le sien.",
		"accueil": "Un nain à la barbe peignée range des ciseaux par taille. Ce n'est pas son atelier. « J'aide », dit-il. Personne ne lui avait rien demandé.",
		"don": {"objet": "item:plaques_des_gardiens_de_l_arche", "affaire": "noms", "l": "« C'est votre ciseau, par terre. »",
				"fait": "Il s'assoit. « Je voulais que la pierre se raye. Qu'il recommence. Une fois. » Il n'arrive pas à fermer la main. « On lui donnait les beaux murs. Toujours lui. Je n'ai pas pensé qu'il "
						"monterait sans vérifier. Il vérifiait toujours. » Il tire un sac de sous l'établi. « J'ai pris ça aussi. Je voulais voir ce qu'il avait trouvé. C'est très beau. Emportez-le. »"},
		"dit": [("metier", "« Vous le connaissiez bien ? »", None, "« Vingt ans que je vois sa porte. » Il aligne deux ciseaux. « Il me saluait. Tous les matins. Je n'ai jamais su s'il se moquait. »"),
				("suite", "« Et maintenant ? »", "apres:noms", "« Je suis allé voir les gardes. Ils ont écrit : accident. » Il pose les mains sur l'établi. « Prisca me fait graver des O. J'en suis à trois cents. "
				 "Elle les efface. »")]},
	"naso": {"lieu": CURIE, "nom": "Naso", "race": "hobbit", "fin": "(Se boucher une oreille.)",
		"desc": "Crieur du Forum. Il annonce les décrets, les enchères et les chiens perdus.",
		"vu": "Un hobbit au torse large, une cloche à la main, qui se gargarise.",
		"accueil": "Un hobbit se gargarise, crache dans un vase de marbre et salue. « Naso, crieur ! Décrets, enchères, chiens perdus ! Aujourd'hui : surtout des chiens. »",
		"dit": [("decrets", "« Pas de décrets ? »", None, "« Pour un décret, il faut des sénateurs. » Il fait tinter la cloche, un seul coup, dans la salle vide. L'écho met du temps. « Vous entendez ? Belle salle. »")],
		"issue": ("noms", "publier"), "titre": "Dans l'ordre de l'alphabet", "xp": 200, "cuivre": 1000,
		"q_desc": "Naso crierait sur le Forum tout ce que disent les plaques des gardiens de l'arche, sans épargner aucune famille. Apportez-les-lui à la Curie. Ce choix est définitif.",
		"offre": "« Vous crieriez n'importe quoi ? »",
		"propose": "« Tout ce qui est écrit ! C'est ma règle. Je ne crie pas ce qu'on me raconte. » Il s'approche et baisse la voix, ce qui ne change pas grand-chose. « Si c'est gravé, je le crie deux fois. »",
		"oui": "« C'est gravé. »", "accepte": "« Je garde ma voix, alors. » Il se tait. On sent que cela lui coûte.",
		"rappel_l": "« Pour l'annonce… »", "rappel": "Il montre sa gorge, puis tend les mains, paumes en l'air. Il les veut, ces plaques.",
		"remettre": "Lui donner les quatre plaques.",
		"remis": "Il monte sur une borne. « Colonna ! Crescentii ! Frangipani ! Pierleoni ! Ont juré ENSEMBLE ! Et effacé CHACUN ! » Au bout de la place, on le répète. Des volets s'ouvrent. D'autres se "
				 "ferment. Naso descend, sans voix, ravi.",
		"apres_l": "« Et vos clients ? »", "apres": "« Les Colonna ne me paient plus. » C'est un filet de voix. « Les autres non plus. Mais les gens m'arrêtent, ils me demandent la suite. » Il tousse. « Il y a une suite ? »",
		"autre_l": "« Quoi de neuf ? »", "autre": "« PERDU ! Chien roux ! » Il se masse le cou. « C'est le même que la semaine dernière. Il aime être cherché. »"},
	"sciarra": {"lieu": CURIE, "nom": "Sciarra Colonna", "race": "elfe", "fin": "(Prendre congé.)",
		"desc": "Un Colonna. Il n'occupe pas son siège, il passe voir s'il est toujours là.",
		"vu": "Un elfe en noir, une main posée sur un coussin où il ne s'assoit pas.",
		"accueil": "Un elfe en noir et argent époussette un coussin et ne s'y assoit pas. « Rien n'a été décidé sans nous ? Tant mieux. »",
		"dit": [("siege", "« Vous siégez ici ? »", None, "« Nous y sommes attendus. C'est différent. » Il lisse l'écusson du dossier. « Le jour où l'on ne nous attendra plus, nous viendrons. »")],
		"issue": ("noms", "vendre"), "titre": "Aux absents", "xp": 100, "cuivre": 7000,
		"q_desc": "Sciarra Colonna achèterait les plaques des gardiens de l'arche, pour rappeler aux autres familles ce qu'elles ont juré. Apportez-les-lui à la Curie. Ce choix est définitif.",
		"offre": "« Votre nom est sur de vieilles plaques. »",
		"propose": "« En premier ? » Il a répondu avant de réfléchir. Il sourit, trop tard. « Peu importe. Je paie bien. Les Crescentii racontent depuis cent ans qu'ils étaient seuls. J'aimerais leur offrir un "
				   "dîner, et une lecture. »",
		"oui": "« Nous sommes d'accord. »", "accepte": "« N'en parlez pas aux Pierleoni. Ils compteraient les lettres. »",
		"rappel_l": "« Les plaques… »", "rappel": "« Les quatre. Avec trois, on se dispute. Avec quatre, on gagne. »",
		"remettre": "Lui vendre les quatre plaques.",
		"remis": "Il passe le doigt sur les noms, cherche le sien, le trouve. Troisième. Quelque chose bouge dans sa mâchoire. « On peut lire dans l'autre sens », décide-t-il. Il paie en or, sans compter, et "
				 "retourne la quatrième plaque face contre table.",
		"apres_l": "« Ce dîner ? »", "apres": "« Délicieux. Les Crescentii n'ont pas touché au dessert. » Il époussette le coussin. « Les Frangipani ont graissé la patte à un maçon. Il va falloir que je m'assoie, "
				 "un de ces jours. »",
		"autre_l": "« On parle de votre famille. »", "autre": "« Qui ? » Il attend la réponse avec trop d'intérêt. « Et qu'en dit-on ? Non. Dites-moi seulement : beaucoup ? »"},
	# ══ VI ══
	"carpophore_salle": dict(CARPOPHORE, portrait="nettoyeur_nain_m_colisee01.webp", quete={"affaire": "colisee", "titre": "Le sang du Colisée", "xp": 300, "cuivre": 500,
		"desc": "Titus est mort sur le sable. Carpophore, chef des nettoyeurs, a vu sur son corps des blessures plus vieilles que le combat. Voyez Galien, à l'infirmerie du Colisée, et rapportez à Carpophore "
				"le nom de celui qui l'a envoyé là.",
		"offre": "« On m'a dit que vous ne dormiez plus. »",
		"propose": "« Quand c'est la bête qui gagne, on passe devant. On le regarde pas. » Il arrête la chaîne. « Lui, je l'ai regardé. Il avait un bandage sous le gant. On met pas un bandage à un mort. » Il montre "
				   "l'escalier du menton. « Le médecin écrit tout. Il me dira rien, à moi. J'ai pas les mots. »",
		"oui": "« J'irai lui parler. »", "accepte": "« Je veux le nom de celui qui a dit oui. Pas la bête. La bête, je l'ai rentrée. »",
		"rappel_l": "« Pour Titus… »", "rappel": "« Galien, à l'infirmerie. Le lit du fond. On l'a laissé fait. »",
		"remettre": "Lui donner le constat de Galien.",
		"remis": "Il lit en suivant du doigt. Il y arrive. « Batiatus. » Dehors, quelque chose cède, puis des cris, puis la chaîne d'une herse. Un nettoyeur passe la tête. « C'est Crixus et les autres. Ils ont pris les "
				 "geôles. Ils ont ouvert les cages. » Carpophore se lève. Dans les gradins, au-dessus, la foule tape des pieds : elle croit que c'est au programme.",
		"apres_l": "« On les entend d'ici. »", "apres": "« Ils sont à trois portes. » Il n'a pas repris la chaîne."}),
	"carpophore_salle_apres": dict(CARPOPHORE, portrait="nettoyeur_nain_m_colisee01.webp", variante_de="carpophore_salle", issue=("colisee", "negocier"), titre="Sans pique", xp=250, cuivre=0,
		q_desc="Carpophore irait parler aux gladiateurs et aux gardes, le livre des paris à la main, pour que personne d'autre ne meure. Apportez-le-lui dans la salle des nettoyeurs. Ce choix est définitif.",
		offre="« Il y a encore quelque chose à faire ? »",
		propose="« J'entre. » Il a déjà décroché la chaîne, et la repose. « Eux, ils me connaissent, je les ai tous ramassés une fois. Les gardes aussi. Faut juste que j'aie quelque chose à montrer aux deux. »",
		oui="« Je vous le trouve. »", accepte="« Faites vite. Quand la foule s'ennuie, elle descend. »",
		rappel_l="« Pour les geôles… »", rappel="« Crixus a pris le livre de Batiatus. Avec ça, je peux parler. Sans, je suis un nain dans un couloir. »",
		remettre="Lui donner le livre des paris.",
		remis="Il entre sans pique. On attend. Au-dessus, on siffle. Enfin la grille s'ouvre : les gardes d'abord, puis Crixus, puis les autres, les mains visibles. Carpophore ferme la marche. « Le médecin parle avant "
			  "chaque combat, dit-il. S'il dit non, c'est non. Ils ont signé. » Il regarde le tablier au dernier clou, le décroche, et le tend à Crixus.",
		apres_l="« Ils tiennent parole ? »", apres="« Le médecin a dit non trois fois. » Il tend l'oreille vers la porte. « La foule râle. Elle s'habitue. »",
		autre_l="« C'est calme, aujourd'hui. »", autre="Le tablier est toujours au dernier clou. « Ouais », dit Carpophore. Il surveille quand même la porte."),
	"galien": {"lieu": INFIRMERIE, "nom": "Galien", "race": "humain", "fin": "(Le laisser à ses aiguilles.)",
		"desc": "Médecin des gladiateurs. Il a plus appris ici que dans tous ses livres, et il aimerait mieux pas.",
		"vu": "Un homme aux manches retroussées, qui range ses aiguilles par taille.",
		"accueil": "Un homme aux manches retroussées tourne le dos au soupirail. À chaque clameur, un peu de poussière lui tombe dans les cheveux. Il ne l'essuie plus. « Vous marchez droit. Que puis-je pour vous ? »",
		"enigme": {"affaire": "colisee", "l": "« Je viens pour Titus. »", "parole": "Il baisse la voix et le drap, dans cet ordre."},
		"don": {"objet": "item:constat_de_galien", "affaire": "colisee", "l": "« Vous l'écririez ? »",
				"fait": "« C'est fait. » Il plie la page, la déplie, ajoute une virgule. « Je signe d'ordinaire en bas. Cette fois, j'ai signé en haut. » Il vous la tend. « Dites à Carpophore qu'il lit très bien. Il n'ose pas, "
						"c'est tout. »"},
		"dit": [("livres", "« Vous écrivez beaucoup. »", None, "« Tout. Où passe le sang, à quoi tient un doigt. » Il referme une boîte. « Mes confrères me demandent comment j'en sais autant. Je leur dis que j'ai de bons yeux. »")]},
	"crixus": {"lieu": GEOLES, "nom": "Crixus", "race": "elfe", "fin": "(Reculer, les mains visibles.)", "presence": "crixus",
		"desc": "Gladiateur, meneur de la révolte des souterrains.",
		"vu": "Un elfe au bras droit cuirassé, debout devant une cage ouverte.",
		"accueil": "Un elfe au bras cuirassé se tient dans le couloir. Derrière lui, trois gardes assis par terre, vivants. Les cages sont ouvertes. « Pas un pas de plus. Vous, vous n'êtes pas d'ici. Parlez. »",
		"combat": {"salle": S_BETES, "l": "« Où sont les bêtes ? »",
				   "texte": "« Sur le sable. » Il l'avoue comme on montre une blessure. « On voulait leur faire peur. Elles sont montées par la rampe, et la herse est coincée. Si elles trouvent l'escalier, elles sont dans les "
							"gradins. Il y a des enfants, aujourd'hui. »",
				   "oui": "« J'y vais. »", "ouvre": "Il lève la herse à l'épaule, juste assez. Dehors, quarante mille personnes croient que vous êtes le spectacle.",
				   "refus": "« La herse est retombée. Attendez. »", "apres_l": "« Elles sont rentrées. »",
				   "apres": "« J'ai entendu. Ils ont applaudi. » Il regarde ses mains. « Ils applaudissent tout. »"},
		"don": {"objet": "item:livre_des_paris_de_batiatus", "quand": "vaincu", "affaire": "colisee", "l": "« Que voulez-vous, au juste ? »",
				"fait": "Il tire un livre rouge de sa ceinture. « Qu'on lise ça. Une petite croix devant ceux qui ne devaient pas ressortir. Titus avait la sienne. » Il tourne une page. « Moi, c'est pour jeudi. » Il vous le "
						"donne. « Vous avez risqué votre peau pour les gens d'en haut, et vous voilà quand même. Décidez. Moi, j'ai encore les poings fermés, je choisirais mal. »"},
		"dit": [("titus", "« Vous étiez son ami ? »", None, "« Il me volait mon pain. » Un muscle bouge dans sa joue. « Tous les jours. Hier, j'ai coupé la miche en deux, comme d'habitude. »")],
		"issue": ("colisee", "fuir"), "titre": "Sept casques", "xp": 200, "cuivre": 500,
		"q_desc": "Avec le livre des paris, Crixus tiendrait les gardes le temps de faire sortir les siens par les machines du Colisée. Rapportez-le-lui aux geôles. Ce choix est définitif.",
		"offre": "« Vous pourriez partir. »",
		"propose": "« Par les treuils. La cage monte, on descend. » Il a déjà tout regardé. « Les gardes ne bougeront pas, si je leur montre qui a parié sur eux aussi. Il y a leurs noms, à la fin. »",
		"oui": "« Je vous le rends. »", "accepte": "« Sept. On est sept. Comptez avec moi. »",
		"rappel_l": "« Pour les treuils… »", "rappel": "« Le livre. Sans lui, on est juste sept hommes qui courent. »",
		"remettre": "Lui rendre le livre des paris.",
		"remis": "Il montre la dernière page aux gardes. L'un d'eux lit deux fois, puis ôte son casque et s'assoit dessus. Ils passent un à un dans la cage du treuil. Les machinistes ont tourné la tête, tous ensemble, vers le "
				 "plafond. Crixus passe le dernier. Il a gardé une moitié de miche."},
	"batiatus": {"lieu": LOGE, "nom": "Batiatus", "race": "humain", "fin": "(Reculer dans l'ombre.)",
		"desc": "Maître de troupe et organisateur de combats. Il connaît la valeur de chacun, au cuivre près.",
		"vu": "Un homme parfumé, qui serre des mains sous un éventail.",
		"accueil": "Un homme parfumé serre une main sous un éventail, et la lâche en vous voyant. « Placez, placez ! Ou regardez. C'est gratuit, de regarder. Enfin, presque. »",
		"dit": [("morts", "« Vos hommes meurent beaucoup. »", None, "« Moins que des mineurs. » Il l'a déjà dit cent fois. « On les nourrit, on les soigne, on crie leur nom. Et s'ils tombent, on s'en souvient jusqu'au soir. Qui vous en "
				 "promet autant ? »")],
		"issue": ("colisee", "ecraser"), "titre": "L'ordre dans les gradins", "xp": 100, "cuivre": 6000,
		"q_desc": "Batiatus paierait pour récupérer son livre des paris ; les gardes reprendraient les geôles. Apportez-le-lui dans sa loge du Colisée. Ce choix est définitif.",
		"offre": "« Il y a du désordre, en bas. »",
		"propose": "L'éventail s'arrête. « Ils ont mon livre. » Il se reprend. « Il y a quarante mille personnes au-dessus de ces cages. Vous voulez discuter de morale, ou vous voulez qu'elles rentrent chez elles ? Rapportez-le. Les "
				   "gardes feront le reste, proprement. »",
		"oui": "« Proprement. »", "accepte": "« J'ai toujours dit que l'ordre n'avait pas de prix. Le vôtre est raisonnable. »",
		"rappel_l": "« Votre livre… »", "rappel": "« Rouge, fermoir de cuivre. Ne le lisez pas. C'est très technique. »",
		"remettre": "Lui rendre le livre des paris.",
		"remis": "Il le glisse sous son coussin et lève deux doigts. En bas, des boucliers descendent l'escalier, en rang. On entend le bruit, il est bref. La vieille servante, à la balustrade, a mis sa main devant sa bouche. « Voilà », "
				 "dit Batiatus. Dans les gradins, on applaudit quelqu'un qui balaie.",
		"apres_l": "« Qui se bat, demain ? »", "apres": "« Des nouveaux. » Il a changé de livre. Celui-ci est vert. « Très motivés. »",
		"autre_l": "« Bonne journée ? »", "autre": "« Les loges parient petit. » Il sourit de toutes ses dents. L'éventail bat trop vite. « On me demande des avis de médecin, vous vous rendez compte ? »"},
	# ══ VII ══
	"aurelia": {"lieu": RUELLE, "nom": "Aurelia", "race": "ogre", "fin": "(La laisser à ses seaux.)",
		"desc": "Porteuse d'eau du Trastevere. Trente voisins l'ont choisie pour parler au Sénat, parce qu'on l'entend.",
		"vu": "Une ogresse aux épaules de bœuf, un joug et deux seaux vides.",
		"accueil": "Une ogresse pose son joug contre la fontaine sèche. Il y a deux creux dans la pierre, à sa mesure. « Si c'est pour boire, faut aller au Champ de Mars. Si c'est pour regarder, regardez. »",
		"quete": {"affaire": "eaux", "titre": "Le Sénat des absents", "xp": 300, "cuivre": 300,
			"desc": "La conduite du Trastevere s'est effondrée, l'eau manque, on tombe malade. Le Sénat n'a pas dit non : il attend un relevé. Voyez Frontin, curateur des eaux, à la Curie, puis Cocceius, le maçon de la ruelle. "
					"Rapportez le relevé de la conduite à Aurelia, ruelle des Porteuses-d'Eau.",
			"offre": "« Que vous a répondu le Sénat ? »",
			"propose": "« De m'asseoir. » Elle rit, mais ses seaux ne bougent pas. « On était trente. Ils ont été très polis. Y a de l'argent, y a des maçons, y a tout. Il manque un papier. Le petit de la veuve a la fièvre, lui, il sait pas "
					   "qu'il manque un papier. »",
			"oui": "« Je vais le chercher, ce papier. »", "accepte": "« Frontin, à la Curie. C'est un brave homme. C'est ça, le pire. »",
			"rappel_l": "« Pour le relevé… »", "rappel": "« Frontin en haut, Cocceius ici. Moi, je fais la route du Champ de Mars. Huit voyages, aujourd'hui. »",
			"remettre": "Lui donner le relevé de la conduite.",
			"remis": "Elle le tient à l'envers, puis à l'endroit. « C'est tout ? » Un trait, une voûte, six mesures. « Trente-huit ans pour ça. » Elle le passe à Cocceius, qui le passe à la veuve, qui le passe au tanneur. « Bon. Maintenant, "
					 "faut quelqu'un pour décider. Et vous avez déjà vu ce qui se passe, quand on attend quelqu'un. »",
			"apres_l": "« Comment va le petit de la veuve ? »", "apres": "« Il a mangé. » Elle touche le bois de son joug.", "apres_issue": True,
			"apres_sauf": {"abandonner": "« On lui rapporte l'eau du Champ de Mars. » Elle remet le joug sur ses épaules. « Douze voyages, maintenant. Mon fils commence demain. »"}}},
	"frontin": {"lieu": CURIE, "nom": "Frontin", "race": "elfe", "fin": "(Le laisser à ses piles.)",
		"desc": "Curateur des eaux de Rome. Il connaît chaque conduite, et attend l'autorisation de les réparer.",
		"vu": "Un elfe âgé, presque caché derrière des dossiers.",
		"accueil": "Un elfe âgé relit un dossier, le pose sur une pile, prend celui du dessous. « Un instant. Je suis à vous dès que… » Il regarde la pile. « Je suis à vous. »",
		"enigme": {"affaire": "eaux", "l": "« Le Trastevere n'a plus d'eau. »", "parole": "« Je sais. J'ai été le premier à l'écrire. » Il dégage un coin de table."},
		"dit": [("autres", "« C'est le seul chantier en attente ? »", None, "« Oh, non. » Il compte sur les tranches. « Le rempart nord, un pan qui penche. Les greniers de Ripa, le plancher. La rue des Muletiers. Les vannes du Tibre, celles qui nous "
				 "évitent la crue. » Il tapote la dernière pile. « Celle-ci, ce sont les jeux de septembre. Elle est signée. »")],
		"issue": ("eaux", "forcer"), "titre": "Onze signatures", "xp": 200, "cuivre": 1000,
		"q_desc": "Les procès-verbaux d'Hilaire disent qui a reporté les travaux, et quand. Frontin oserait les afficher. Apportez-les-lui à la Curie. Ce choix est définitif.",
		"offre": "« Et si l'on affichait qui a dit “plus tard” ? »",
		"propose": "« Afficher ? » Il se lève, et trois dossiers glissent. Il ne les ramasse pas. « Avec les noms ? Il faudrait un marteau. » Il en a un, dans son tiroir. Il est encore dans son papier. « On me l'a donné le jour de ma nomination. »",
		"oui": "« Sortez-le du papier. »", "accepte": "« Oui. » Il pose le marteau sur la table, à côté de sa plume. Il les regarde tous les deux.",
		"rappel_l": "« Pour l'affichage… »", "rappel": "« Hilaire a tout gardé. Demandez-lui. Il ne refuse jamais, personne ne lui demande. »",
		"remettre": "Lui donner les procès-verbaux.",
		"remis": "Le premier clou part de travers. Le onzième, non. Des gens montent les marches pour lire, puis s'assoient, et ne repartent pas. Vers midi, une litière arrive. Puis quatre. Pour la première fois depuis longtemps, il manque des "
				 "coussins. Frontin a gardé le marteau à la main pendant tout le vote.",
		"apres_l": "« Ils ont payé ? »", "apres": "« Chacun un onzième. Ils se surveillent. » La pile a baissé. « J'ai affiché le rempart nord, ce matin. Je n'ai prévenu personne. »",
		"autre_sauf": {"abandonner": "« Le dossier ? Il est là. » Il montre le haut de la pile, puis baisse la main. « Je l'ai déjà revu passer. On le reconnaît à la tache. »"},
		"autre_l": "« Vous attendez toujours ? »", "autre": "« J'ai un dossier de moins. » Il en est le premier surpris. « On l'a réglé sans moi. J'ai cherché le formulaire pour l'inscrire. Il n'existe pas. »"},
	"cocceius": {"lieu": RUELLE, "nom": "Cocceius", "race": "nain", "fin": "(Le laisser écouter la pierre.)",
		"desc": "Maître maçon du Trastevere. Il a proposé de travailler gratis ; il manquait un formulaire.",
		"vu": "Un nain, l'oreille collée à une dalle.",
		"accueil": "Un nain est couché sur la rue, l'oreille contre une dalle. « Chut. » Il écoute. « Y a pas d'eau. Y a quelque chose qui marche. »",
		"combat": {"salle": S_EAUX, "l": "« Frontin vous autorise à ouvrir. »", "resolue": "eaux",
				   "texte": "« Lui ? Autorise ? » Il s'assoit. « Il l'a dit avec sa bouche ? » Il crache dans ses mains. « La voûte est tombée sur le captage. L'eau stagne, et des bêtes sont remontées du Tibre. Y a la sacoche du dernier inspecteur, en bas. "
							"Le reste de l'inspecteur, je sais pas. »",
				   "oui": "« Soulevez la dalle. »", "ouvre": "Quatre voisins, une barre, un cri. La dalle bascule. L'air qui sort est froid, et vieux.",
				   "refus": "« Pas comme ça. Et pas maintenant. »", "apres_l": "« C'est vide, en bas. »",
				   "apres": "« J'ai mis la main sur la voûte. Elle tient encore à moitié. C'est du beau travail. C'est ça qui m'énerve. »"},
		"don": {"objet": "item:releve_de_la_conduite", "quand": "vaincu", "affaire": "eaux", "l": "« Et la sacoche ? »",
				"fait": "Il l'a déjà ouverte. « Le relevé. Y a tout. Et son casse-croûte, enfin, y a eu. » Il vous tend la feuille et garde la sacoche contre lui. « Il avait noté l'heure. Il pensait remonter pour midi. »"},
		"issue": ("eaux", "batir"), "titre": "La rue creuse", "xp": 250, "cuivre": 0,
		"q_desc": "Les procès-verbaux d'Hilaire disent où dort le plomb déjà payé. Cocceius et les habitants répareraient eux-mêmes. Apportez-les-lui, ruelle des Porteuses-d'Eau. Ce choix est définitif.",
		"offre": "« Vous sauriez la réparer sans eux ? »",
		"propose": "« Sans qui ? » Il a l'air de chercher sincèrement. « J'ai six gars. La ruelle en a quarante. Ce qui manque, c'est le plomb. Il est payé, il paraît. Il dort dans un dépôt, et on veut pas me dire lequel. Ça doit être écrit quelque part. »",
		"oui": "« C'est écrit. »", "accepte": "« Alors je dis à tout le monde de venir avec une pelle. Et à Nonia de faire du pain. »",
		"rappel_l": "« Pour le plomb… »", "rappel": "« L'adresse. Je lis pas vite, mais je lis. »",
		"remettre": "Lui donner les procès-verbaux.",
		"remis": "Neuf nuits. On creuse en se relayant, on dort sur les tas de sable. Rufilla a prêté ses seaux ; un sénateur est venu voir, il a sali ses sandales, il est resté une heure. Le dixième matin, le lion de la fontaine tousse, crache de la boue, puis de "
				 "l'eau. Personne ne crie. On regarde Aurelia poser son joug.",
		"apres_l": "« La fontaine coule. »", "apres": "« On a formé des gens. La rue d'à côté nous a demandé. » Il montre un trou, deux maisons plus loin. « Y a pas de formulaire non plus. »",
		"autre_sauf": {"abandonner": "« On a rescellé la dalle. » Il est couché dessus, l'oreille contre la pierre. « Ça goutte. Personne m'a demandé d'écouter. »"},
		"autre_l": "« Du travail, en ce moment ? »", "autre": "« Je regarde comment les autres font. » Il a la main posée sur la dalle. « J'aurais mis plus de pente. »"},
	"cethegus": {"lieu": CURIE, "nom": "Cethegus", "race": "humain", "fin": "(Le laisser somnoler.)",
		"desc": "Sénateur. Le seul présent. Il fait trop chaud chez lui.",
		"vu": "Un sénateur assoupi, les pieds sur le coussin de son voisin.",
		"accueil": "Un sénateur ouvre un œil. « Séance levée ? » Il le referme. « Je suis venu pour le marbre. C'est la salle la plus fraîche de Rome. »",
		"dit": [("travail", "« Que faites-vous, au Sénat ? »", None, "« J'empêche. » Il bâille. « C'est très sous-estimé. Neuf idées sur dix sont mauvaises. En refusant tout, je ne me trompe qu'une fois. »")],
		"issue": ("eaux", "abandonner"), "titre": "La séance suivante", "xp": 50, "cuivre": 8000,
		"q_desc": "Le sénateur Cethegus paierait pour que les procès-verbaux d'Hilaire restent dans une pile, et la conduite avec eux. Apportez-les-lui à la Curie. Ce choix est définitif.",
		"offre": "« Ces procès-verbaux vous gênent ? »",
		"propose": "Les deux yeux s'ouvrent. « Moi ? Mon père. Et mon oncle. » Il retire ses pieds du coussin. « Écoutez, on ne va pas remuer trente-huit ans pour une fontaine. Il y en a d'autres. Je vous dédommage de la marche. »",
		"oui": "« C'est loin, le Trastevere. »", "accepte": "« N'est-ce pas ? » Il se recale. « Vous voyez, on se comprend. »",
		"rappel_l": "« Notre affaire… »", "rappel": "« Rien ne presse. Rien ne presse jamais. »",
		"remettre": "Lui laisser les procès-verbaux.",
		"remis": "Il ne les brûle pas, il ne les cache pas. Il les pose sur la plus haute pile de Frontin, tout en haut, et met un autre dossier dessus. « Voilà. À la séance suivante. » Il vous paie très largement. Dehors, une ogresse passe, un joug sur les épaules. Elle a "
				 "ralenti devant la porte, puis elle a repris son pas.",
		"apres_l": "« La séance suivante, c'est quand ? »", "apres": "« Laquelle ? » Il dort déjà.",
		"autre_l": "« Il y a eu du bruit, ici. »", "autre": "« Affreux. » Il a changé de siège, celui-ci est plus loin de la porte. « Des gens sur les marches. Avec des pelles, des marteaux, que sais-je. Ils avaient l'air de savoir où ils allaient. »"},
}

# ─── Personnages déjà en jeu : une issue de plus, rien d'autre ne change ────────────────
RELUS = {
	"pnj:alberic_secretaire_de_marozia": {"lieu": ANTICHAMBRE, "issue": ("grain", "denoncer"), "titre": "Une affaire de chiffres", "xp": 200, "cuivre": 2000,
		"q_desc": "Les registres de Vibius prouvent que plusieurs sénateurs cachent du grain. Remettez-les à Albéric, dans l'antichambre de Marozia. Ce choix est définitif.",
		"offre": "« J'ai des chiffres qui intéresseraient la senatrix. »",
		"propose": "Il s'arrête d'aligner. « Des chiffres de qui ? » Il pousse une tablette vierge, puis la retire. « Non. Ne me le dites pas sur le pas d'une porte. Si c'est du grain, elle voudra l'original. Une copie, "
				   "elle en a déjà trois, et elles ne disent pas la même chose. »",
		"oui": "« C'est l'original. »", "accepte": "« Alors vous passez devant le monsieur du printemps. » Il change une tablette de place. Le banc entier l'a vu.",
		"rappel_l": "« Pour les chiffres… »", "rappel": "« Les registres. Dans mes mains. Le banc a des oreilles, et de la famille. »",
		"remettre": "Lui remettre les registres de Vibius.",
		"remis": "Il pèse le cahier, l'ouvre au milieu, lit une ligne, puis ferme la porte du cabinet, qui était déjà fermée. « Elle ne criera pas. Elle invitera deux de ces messieurs à déjeuner. » Il cherche le mot. « Ils n'auront pas "
				 "faim. » Il vous paie sur la caisse des fleurs.",
		"apres_l": "« Elle a lu les registres ? »", "apres": "« Deux fois. La seconde, elle souriait. » Il redresse une tablette. « Je ne sais pas laquelle des deux m'inquiète. »"},
	"pnj:spiculus_maitre_des_jeux": {"lieu": COLISEE, "issue": ("colisee", "reveler"), "titre": "Les petites croix", "xp": 250, "cuivre": 500,
		"q_desc": "Spiculus lirait le livre des paris de Batiatus devant tous les gradins. Apportez-le-lui au Colisée. Ce choix est définitif.",
		"offre": "« Vous saviez, pour Titus ? »",
		"propose": "Il vérifie un verrou. Il ne vérifie pas le suivant. « J'ai vu passer un gars qui respirait d'un côté. J'ai ouvert la grille. C'est mon métier. » Il a la clé dans la main, serrée. « Ils veulent voir un homme se battre pour sa "
				   "vie. Mais ils ne veulent pas qu'il la sauve trop souvent. Apportez-moi de quoi le prouver, et je le crie. Moi, ils m'écoutent. »",
		"oui": "« Je l'apporte. »", "accepte": "« Quarante-deux fois ils ont crié mon nom. Ils me doivent bien une minute de silence. »",
		"rappel_l": "« Pour Titus… »", "rappel": "« Le livre rouge de Batiatus. Crixus l'a piqué, aux geôles. »",
		"remettre": "Lui donner le livre des paris.",
		"remis": "Il descend sur le sable, seul, le livre ouvert. Il lit une date, un nom, une mise. Il lit les croix. Il lit celles de demain. À la dixième, on n'entend plus que les stores qui claquent. Aux geôles, les gardes et les révoltés se "
				 "sont assis ensemble pour écouter. Là-haut, une loge s'est vidée. « C'est tout », dit Spiculus, et il ratisse ses propres pas.",
		"apres_l": "« Ils ont compris ? »", "apres": "« Une semaine. » Il fait sonner son trousseau. « Une semaine sans crier “encore”. Je pensais pas voir ça. »"},
	"pnj:petronille_doyenne_de_la_porte": {"lieu": BASILIQUE, "issue": ("eaux", "temple"), "titre": "La garde de l'eau", "xp": 200, "cuivre": 500,
		"q_desc": "Les Templiers prendraient en charge la conduite du Trastevere, le temps des travaux, si on leur prouve que le Sénat y a renoncé. Apportez les procès-verbaux d'Hilaire à Pétronille, à la basilique Saint-Pierre. Ce choix est "
				  "définitif.",
		"offre": "« Vos Templiers savent garder une fontaine ? »",
		"propose": "« On garde une porte. Une fontaine, c'est une porte avec de l'eau. » Elle finit son rang. « Mais on traverse pas le Tibre sans papier. Le Sénat dirait qu'on lui prend sa ville. Prouvez-moi qu'il l'a posée par terre, je la "
				   "ramasse. » L'aiguille reste en l'air. « Et ce qu'on ramasse, on le rend pas toujours vite. Je vous le dis. »",
		"oui": "« Je vous le prouverai. »", "accepte": "« Prenez votre temps. Enfin, non. Pas eux, vous. »",
		"rappel_l": "« Pour la fontaine… »", "rappel": "« Les papiers du petit greffier. Le matin, il est chez nous. L'après-midi, il est chez eux. »",
		"remettre": "Lui donner les procès-verbaux.",
		"remis": "Elle lit les trente-huit ans d'une traite, sans lâcher sa laine. « Ben voyons. » Elle siffle entre ses doigts. Douze manteaux blancs se lèvent. À la nuit, ils creusent ; au matin, l'eau coule, et deux gardes sont postés devant. On fait la "
				 "queue en rang. Aurelia demande jusqu'à quand. « Jusqu'à la relève », répond Pétronille.",
		"apres_l": "« Vos gardes sont encore à la fontaine ? »", "apres": "« Ils l'ont repeinte. » Elle compte ses mailles. « Une petite m'a demandé si l'eau était à nous. J'ai dit non. J'ai mis du temps. »"},
}
