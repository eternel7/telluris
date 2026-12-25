# dev/sept_affaires_textes.py
# TEXTES des sept affaires de Rome (dev/gen_sept_affaires_de_rome.py) : personnages, objets, énigmes, échos.
# Conception : docs/plan_sept_affaires_de_rome.md. Aucun dialogue ne nomme un péché (document de l'Auteur, 25/12/2026).
#
# Une AFFAIRE = une quête principale (apport chez le donneur) + une pièce à conviction, remise à UN destinataire parmi
# trois ou quatre (apports exclusifs). `bref` = ce que le joueur en dit à Livilla ; `echo` = ce que la ville en dit.

CHANTIER, QUAI, RUELLE, BANQUET = ("lieu:chantier_du_triomphe", "lieu:quai_aux_grains_de_ripa",
								   "lieu:ruelle_des_porteuses_d_eau", "lieu:salle_du_grand_banquet")
LAMPES, CURIE, GRAVEUR = "lieu:maison_des_lampes_de_suburre", "lieu:curie_du_senat", "lieu:atelier_de_filocalus"
AUBERGE, BIBLIO, ANTICHAMBRE = ("lieu:la_table_des_sept_peches_du_palatin", "lieu:bibliotheque_du_senat",
								"lieu:antichambre_de_marozia")
COLISEE, NETTOYEURS, INFIRMERIE = "lieu:colisee", "lieu:colisee_salle_des_nettoyeurs", "lieu:colisee_infirmerie"
GEOLES, LOGE, BASILIQUE = "lieu:colisee_geoles", "lieu:colisee_loge", "lieu:basilique_saint_pierre"
S_CAVES, S_BETES, S_EAUX = "lieu:combat_des_caves_a_grain", "lieu:combat_des_betes_lachees", "lieu:combat_de_la_chambre_des_eaux"

# ─── Les sept affaires ──────────────────────────────────────────────────────────────────
# cle : (quête, objet demandé, pièce à conviction, énigme, issues {cle: (bref, écho)})
AFFAIRES = {
	"empereur": {
		"quete": "quete:le_dernier_empereur", "objet": "item:sceau_des_anicii", "piece": "item:dossier_d_eutrope",
		"table": "Livilla pose un gobelet sur la première table. « Celle du dernier empereur. »",
		"rumeur": ("La statue", "« On parle d'une statue… »",
				   "« Au Palatin, trois rues barrées pour un pied de marbre. Un seul pied. » Livilla empile des bols. « Le "
				   "reste d'Anicius arrive par morceaux. Il cherche quelqu'un qui retrouve les choses. Demandez-le au "
				   "chantier du triomphe, il est toujours devant. »"),
		"issues": {
			"reveler": ("« Tout le monde a entendu la vraie généalogie. »",
						"« Un marchand de sel ! » Livilla rit sans bruit. « Hier, un gosse a jeté une poignée de gros sel sous "
						"son balcon. Il est sorti, Anicius. Il a tout balayé lui-même. »"),
			"accepter": ("« Le dossier a brûlé. Il a eu sa cérémonie. »",
						 "« Belle fête. On a vu le sceau de loin. » Elle essuie un bol déjà sec. « Les tailleurs de pierre ont "
						 "bu ici, après. Je les ai mis sur l'ardoise. »"),
			"honorer": ("« Les noms des ouvriers sont sur le socle. »",
						"« On lui a dressé sa statue, et les gens regardent les pieds. » Livilla sourit. « Ma voisine y a emmené "
						"sa mère. Le quatrième nom en partant du bas, c'est son fils. »"),
			"taire": ("« Son intendante a payé pour qu'on se taise. »",
					  "« Mucia règle ses fournisseurs à l'heure, maintenant. Tous. » Elle vous sert plus que la mesure. « On "
					  "se demande ce qui lui a pris. »"),
		}},
	"grain": {
		"quete": "quete:le_prix_du_grain", "objet": "item:bordereaux_des_trois_convois", "piece": "item:registres_de_vibius",
		"table": "Elle coupe une tranche de pain, la pose sur la deuxième table, et ne la quitte pas des yeux.",
		"rumeur": ("Le pain", "« Votre pain a rétréci. »",
				   "« Même prix, deux doigts de moins. » Elle montre, avec ses doigts. « Un négociant de Ripa, Rabirius, "
				   "pleure trois convois perdus. Au quai aux grains. Il pleure bien. »"),
		"issues": {
			"denoncer": ("« Les registres sont chez Marozia. »",
						 "« Deux sénateurs sont partis soigner leur foie à la campagne. Le même matin. » Elle hausse une "
						 "épaule. « Le pain a repris un doigt. Un seul. »"),
			"redistribuer": ("« Le grain est parti au Trastevere. »",
							 "« Toute une nuit, des charrettes sans lanterne. Au matin, chaque four du Trastevere fumait. » Elle "
							 "renifle. « Ça sentait jusqu'ici. Mes clients ont demandé ce que c'était. »"),
			"negocier": ("« Rabirius a baissé ses prix. »",
						 "« Un cuivre de moins, le pain. Juste un. » Elle retourne la miche. « Personne ne l'a remercié, "
						 "personne ne l'a insulté. Il doit trouver que c'est bien joué. »"),
		}},
	"banquet": {
		"quete": "quete:le_banquet_des_derniers_jours", "objet": "item:caisse_du_dernier_service",
		"piece": "item:cle_des_celliers_d_apicius",
		"table": "Sur la troisième, elle met une assiette vide, très grande, et la tourne d'un quart.",
		"rumeur": ("Le banquet", "« Un grand banquet se prépare ? »",
				   "« Chez Apicius. Vingt-deux services. Il m'a pris mes deux serveuses. » Elle baisse la voix. « Une seule est "
				   "revenue. L'autre vomit depuis trois jours. Allez voir sa salle, au Palatin, il manque de bras. »"),
		"issues": {
			"secourir": ("« La citerne a été ouverte à temps. »",
						 "« La ruelle est noire, mais elle est debout. » Livilla pousse vers vous un pain rond. « C'est de leur "
						 "part. Ils l'ont apporté à six. »"),
			"confondre": ("« Les celliers ont été ouverts devant ses invités. »",
						  "« L'édile a fait l'inventaire en robe de fête, sans finir son verre. Onze sacs de la distribution "
						  "publique. » Elle compte sur ses griffes. « Trois maisons ont brûlé, pendant ce temps-là. »"),
			"diner": ("« J'ai dîné avec eux. »",
					  "« Vous avez bien mangé ? » Elle le demande gentiment. « Trois maisons ont brûlé, ce soir-là. On voyait la "
					  "lueur sur vos fenêtres, d'ici. »"),
			"saler": ("« Personne n'a pu avaler le dernier service. »",
					  "« Du sel. Dans tout ! Un sénateur a bu l'eau des fleurs. » Elle s'essuie les yeux. Puis elle range son "
					  "torchon. « Trois maisons ont brûlé, ce soir-là. On a moins ri, au Trastevere. »"),
		}},
	"lampes": {
		"quete": "quete:les_chambres_de_marozia", "objet": "item:anneau_de_lucius", "piece": "item:carnet_des_lampes",
		"table": "La quatrième, elle l'éclaire d'une petite lampe, puis pince la mèche.",
		"rumeur": ("La dame au voile", "« Qui est la dame, au fond ? »",
				   "« Cæcilia. Une bonne famille. Elle commande une soupe et la regarde refroidir. » Livilla ne se retourne pas. "
				   "« Trois soirs de suite. Elle attend quelqu'un qui saurait demander sans demander. »"),
		"issues": {
			"liberer": ("« Lucius a tout lu sur le Forum. »",
						"« Il lisait mal, le petit. Il tremblait. On l'a écouté quand même jusqu'au bout. » Elle souffle une "
						"chandelle. « Le lendemain, on a cassé les volets de sa mère. Elle les a laissés cassés. »"),
			"proteger": ("« Ceux qui voulaient partir sont partis. »",
						 "« Neuf lits vides, à Suburre. Même les draps ont disparu. » Elle hausse les sourcils. « Un batelier me "
						 "doit de l'argent. Depuis cette nuit-là, il a l'air de trouver que c'est moi qui lui en dois. »"),
			"allier": ("« Marozia a le carnet. »",
					   "« Lucius est rentré chez lui en litière, rideaux fermés. » Elle repasse un pli de sa nappe. « Et la maison "
					   "des lampes a changé de propriétaire. On dit que les dettes ont été brûlées. On dit aussi : recopiées. »"),
			"exploiter": ("« Un Pierleoni a acheté le carnet. »",
						  "« Le Sénat a voté pour les Pierleoni, hier. À l'unanimité. » Elle répète le mot, lentement. « Il y en a "
						  "un qui pleurait en levant la main. »"),
		}},
	"noms": {
		"quete": "quete:les_noms_effaces", "objet": "item:estampage_de_la_derniere_pierre",
		"piece": "item:plaques_des_gardiens_de_l_arche",
		"table": "Sur la cinquième, quelqu'un a gravé des initiales au couteau. Elle passe le pouce dessus.",
		"rumeur": ("Le graveur", "« On a sonné la cloche des artisans, ce matin. »",
				   "« Filocalus, le graveur. Tombé de son échafaudage. » Elle fait la moue. « Quarante ans qu'il montait dessus. Le "
				   "greffier Hilaire a quitté sa plume pour aller voir la corde. Il est à la Curie, l'après-midi. »"),
		"issues": {
			"regraver": ("« Les plaques sont de nouveau au mur. »",
						 "« Il y a la queue, devant ce mur. Chaque famille cherche la sienne, et celle d'à côté. » Elle ricane. "
						 "« Deux cochers se sont battus. Leurs maîtres, eux, se sont salués très bas. »"),
			"publier": ("« Naso a tout crié sur le Forum. »",
						"« Il les a toutes lues, les familles. Dans l'ordre de l'alphabet, pour ne vexer personne. » Livilla "
						"lève un doigt. « Elles sont toutes vexées. »"),
			"archiver": ("« Hilaire a gardé les plaques. »",
						 "« Quatre litières devant la Curie, tout l'après-midi. Elles sont reparties à la même heure. » Elle plie un "
						 "torchon en quatre. « Il paraît qu'ils négocient. Il paraît surtout qu'ils se parlent. »"),
			"vendre": ("« Les Colonna ont payé pour les plaques. »",
					   "« Un Colonna a offert à boire à toute la rue. » Elle regarde son gobelet. « Il a porté un toast “aux "
					   "absents”. Les Crescentii sont sortis. »"),
		}},
	"colisee": {
		"quete": "quete:le_sang_du_colisee", "objet": "item:constat_de_galien", "piece": "item:livre_des_paris_de_batiatus",
		"table": "Sur la sixième, elle retourne un gobelet, et le vin fait une tache qu'elle n'essuie pas.",
		"rumeur": ("Titus", "« Vous alliez aux jeux, vous ? »",
				   "« Pour Titus. Il saluait toujours du même côté, celui où l'on paie moins. » Elle rince un verre longtemps. "
				   "« Le chef des nettoyeurs ne dort plus. Il est sous les gradins, dans leur salle. »"),
		"issues": {
			"ecraser": ("« Les gardes ont repris les geôles. »",
						"« On a entendu les gradins d'ici. Puis plus rien. » Elle baisse une chaise. « Il y a des jeux demain. "
						"Batiatus a baissé le prix des places. »"),
			"fuir": ("« Ils sont sortis par les machines. »",
					 "« Sept casques sur le sable, au matin, bien alignés. Et personne dessous. » Ses oreilles bougent. « Un "
					 "homme a dormi au grenier. Il a payé avec une boucle de ceinturon. Elle est belle. »"),
			"negocier": ("« Carpophore a ramené tout le monde. »",
						 "« Il est entré sans pique, Carpophore. Il est ressorti avec les gardes devant, et les autres derrière. » "
						 "Elle hoche la tête. « Maintenant, avant chaque combat, le médecin parle le premier. »"),
			"reveler": ("« Spiculus a lu les paris à la foule. »",
						"« Quarante mille personnes qui se taisent, vous avez déjà entendu ça ? » Elle fait un petit cercle dans l'air. "
						"« Et puis ils ont tous regardé les loges. Il paraît que les éventails sont tombés. »"),
		}},
	"eaux": {
		"quete": "quete:le_senat_des_absents", "objet": "item:releve_de_la_conduite", "piece": "item:proces_verbaux_d_hilaire",
		"table": "La septième table boite. Elle glisse un éclat de bois sous le pied, comme chaque soir, sans doute.",
		"rumeur": ("L'eau", "« L'eau a un drôle de goût. »",
				   "« Je la fais venir du Champ de Mars. Celle du Trastevere ne coule plus. » Elle recouvre la cruche. « Aurelia, la "
				   "porteuse, est montée au Sénat avec trente voisines. On leur a offert des chaises. Allez la voir, ruelle des "
				   "Porteuses-d'Eau. »"),
		"issues": {
			"batir": ("« Les habitants ont réparé la conduite. »",
					  "« Ils ont creusé la nuit, les gens du Trastevere, et vendu leurs poissons le jour. » Elle vous verse un verre, "
					  "à ras. « Goûtez. C'est la leur. »"),
			"forcer": ("« Frontin a cloué les procès-verbaux à la porte. »",
					   "« Onze signatures sur la porte de la Curie, avec les dates. » Livilla se frotte les mains. « Ils ont voté en "
					   "une matinée. Il y avait la moitié du quartier sur les marches. Assise. »"),
			"temple": ("« Les Templiers tiennent la conduite. »",
					   "« De l'eau claire, une garde toutes les quatre heures, et plus un volet ouvert après la cloche. » Elle penche "
					   "la tête. « Les gens disent merci. Ils le disent tout bas. »"),
			"abandonner": ("« Le dossier est resté sur la pile. »",
						   "« Aurelia est repassée devant l'auberge. Deux seaux, comme avant. » Livilla prend la cruche et l'emporte "
						   "en cuisine sans vous servir."),
		}},
}
ORDRE = tuple(AFFAIRES)

# ─── Objets : (nom, icône, poids, description) ──────────────────────────────────────────
OBJETS = {
	"item:sceau_des_anicii": ("Sceau aux lauriers", "🔏", 0.4,
		"Un gros sceau de bronze : une couronne de laurier, et un profil si usé qu'on peut y voir qui l'on veut."),
	"item:dossier_d_eutrope": ("Dossier d'Eutrope", "📁", 0.5,
		"La vraie généalogie des Anicius, qui commence par un marchand de sel, et la liste de ceux que le chantier n'a pas payés. "
		"L'historien, la sculptrice, l'intendante ou Anicius lui-même le voudraient. Il n'y en a qu'un."),
	"item:bordereaux_des_trois_convois": ("Bordereaux des trois convois", "🧾", 0.2,
		"Trois feuillets tachés d'eau. Chacun porte une croix à la place de la signature, de la même main."),
	"item:registres_de_vibius": ("Registres de Vibius", "📒", 1.5,
		"Dix ans d'entrées de grain, recopiées chaque soir par un comptable qui n'arrivait pas à dormir. Le secrétaire de "
		"Marozia, la boulangère du Trastevere ou Rabirius en feraient trois usages différents."),
	"item:caisse_du_dernier_service": ("Caisse du dernier service", "📦", 4.0,
		"Une petite caisse plombée, froide au toucher. Un cristal de mana y tient au frais des champignons couleur de nacre."),
	"item:cle_des_celliers_d_apicius": ("Clé des celliers d'Apicius", "🗝️", 0.3,
		"Elle ouvre les réserves et la grande citerne du palais. La sergente des vigiles, l'édile, le cuisinier renvoyé ou "
		"Apicius : une seule main la prendra."),
	"item:anneau_de_lucius": ("Anneau de Lucius", "💍", 0.1,
		"Un anneau mince, à la taille d'un hobbit. À l'intérieur, un prénom de femme, à demi limé."),
	"item:carnet_des_lampes": ("Carnet des lampes", "📓", 0.2,
		"Des initiales, des dates, des sommes, et ce que chacun a fini par dire. Lucius, Syra, Marozia ou un Pierleoni "
		"sauraient quoi en faire. Aucun n'en ferait la même chose."),
	"item:estampage_de_la_derniere_pierre": ("Estampage de la dernière pierre", "🗞️", 0.2,
		"Un papier frotté au charbon. Sous le nom qu'on lit d'abord, il y en a un autre, plus ancien, en creux."),
	"item:plaques_des_gardiens_de_l_arche": ("Plaques des gardiens de l'arche", "🪨", 3.0,
		"Quatre petites plaques de marbre retirées d'un mur. Des familles qui ne se parlent plus y jurent ensemble de garder "
		"une arche. L'apprentie, le crieur, Hilaire ou un Colonna les attendent."),
	"item:constat_de_galien": ("Constat de Galien", "🩺", 0.1,
		"Une page d'une écriture nette : l'état du corps de Titus avant son dernier combat, et le nom de celui qui l'a déclaré apte."),
	"item:livre_des_paris_de_batiatus": ("Livre des paris de Batiatus", "📕", 0.8,
		"Les mises, les loges, et une petite croix devant les combattants qui ne devaient pas ressortir. Batiatus le réclame ; "
		"Crixus, Carpophore et Spiculus aussi."),
	"item:releve_de_la_conduite": ("Relevé de la conduite", "🗺️", 0.3,
		"Le plan de la chambre des eaux, tel qu'un inspecteur l'a laissé en bas, dans sa sacoche. L'encre a coulé, les mesures tiennent."),
	"item:proces_verbaux_d_hilaire": ("Procès-verbaux d'Hilaire", "📜", 1.2,
		"Quarante ans de séances où la réparation fut remise à la suivante, avec les noms, et l'adresse du dépôt où dort le plomb "
		"déjà payé. Cocceius, Frontin, Pétronille ou le sénateur Cethegus : à vous de choisir."),
	"item:tablette_des_fondations": ("Tablette des fondations", "🪨", 2.5,
		"Une tablette de pierre grise, trouvée sous un vieux bâtiment du Capitole. Un arbre sans feuilles y est gravé, aux racines "
		"aussi longues que les branches. Dessous, une ligne à demi effacée : « La cité ne tombe pas lorsqu'elle perd ses murs. "
		"Elle tombe lorsqu'elle ne sait plus pourquoi elle les a bâtis. »"),
}

# ─── Lieux neufs : (label, catégorie, texte, position dans Rome, bouton d'entrée) ───────
LIEUX = {
	CHANTIER: ("Le chantier du triomphe", "place",
		"Un pied de marbre haut comme une porte, posé sur un socle vide. La tête attend plus loin, sous une bâche. On a accroché "
		"les guirlandes avant de finir les échafaudages. Au bas du socle, des bâtons gravés au clou : des journées de travail.",
		(59, 35), "Entrer sur le chantier du triomphe"),
	QUAI: ("Le quai aux grains de Ripa", "quai",
		"Des sacs jusqu'aux poutres, et trois chats trop gros pour chasser. Une balance de bronze penche un peu, à vide. Derrière, "
		"une trappe de fer donne sur les caves. Quelque chose gratte dessous.",
		(48, 37), "Descendre au quai aux grains"),
	RUELLE: ("La ruelle des Porteuses-d'Eau", "rue",
		"Une fontaine à tête de lion, la gueule sèche. Des seaux font la queue, tout seuls, dans l'ordre où on les a posés. Le "
		"linge pend raide. Au bout de la ruelle, une rigole passe sous une dalle, et l'on n'entend rien couler.",
		(27, 32), "Entrer dans la ruelle des Porteuses-d'Eau"),
	BANQUET: ("La salle du grand banquet", "palais",
		"Des lits de table, des pétales jusqu'aux chevilles. Un paon rôti regarde les convives avec ses propres yeux. On emporte "
		"les plats entamés par une porte, on en apporte d'autres par la même. Contre un mur, quatre serviteurs goûtent, puis attendent.",
		(59, 37), "Entrer dans la salle du banquet"),
	LAMPES: ("La maison des lampes", "maison",
		"Une lampe par porte, de couleurs différentes. On vous prend votre manteau, on ne vous demande pas votre nom, on le note. "
		"Des musiciens jouent assez fort pour qu'on parle, et assez bas pour qu'on écoute. À l'étage, une seule porte n'a pas de lampe.",
		(55, 19), "Entrer dans la maison des lampes"),
	CURIE: ("La Curie", "palais",
		"Trois rangs de sièges de marbre, douze coussins. La poussière dessine sur presque tous le même rond intact. Au milieu, une "
		"table plie sous les dossiers. Dehors, on entend des gens attendre.",
		(55, 32), "Entrer dans la Curie"),
	GRAVEUR: ("L'atelier de Filocalus", "atelier",
		"Des lettres partout, à l'envers, à l'endroit, des alphabets entiers appuyés au mur. Un échafaudage couché, une corde. "
		"Quelqu'un a balayé autour d'une forme, et laissé la forme.",
		(49, 31), "Entrer dans l'atelier du graveur"),
}

# ─── Salles de combat : (label, modèle de grille, image, gardien, bêtes, grade min, max, refus, donjon) ───
SALLES = {
	S_CAVES: ("Les caves à grain", "lieu:catacombes0001", "catacombes0001.webp", "fausta", QUAI,
			  {"espece:rat_geant": 5, "espece:goule": 1}, 1, 2, ["donjon", "sous-terrain", "couvert"],
			  "La trappe est fermée d'une barre de fer.",
			  "D'anciennes galeries de tombes, sous le quai de Ripa, où l'on entasse le grain."),
	S_BETES: ("Les bêtes lâchées", "lieu:combat_de_l_arene_du_colisee", "arene_du_colisee01.webp", "crixus", GEOLES,
			  {"espece:ours": 1, "espece:hyenes": 3}, 2, 3, ["donjon", "arene"],
			  "La grille qui monte au sable est baissée.",
			  "Les cages ouvertes par la révolte, et ce qui en est sorti, sur le sable vide."),
	S_EAUX: ("La chambre des eaux", "lieu:salle_de_l_arche_eteinte", "salle_de_l_arche_eteinte.webp", "cocceius", RUELLE,
			 {"espece:crocodile": 2, "espece:slime": 3}, 2, 3, ["donjon", "sous-terrain", "couvert", "humide"],
			 "La dalle est retombée sur la conduite.",
			 "Une chambre de captage effondrée, sous le Trastevere. L'eau n'en sort plus ; autre chose y est entré."),
}


# ─── Énigmes ────────────────────────────────────────────────────────────────────────────
def _ded(nom, lieu, texte, indices, conclusions, bonne, cles, seuil, reussite, echec, comm):
	return {"nom": nom, "famille": "deduction", "lieu": lieu, "texte": texte,
			"elements": {"indices": [{"id": i, "label": a, "fait": b} for i, a, b in indices],
						 "conclusions": [{"id": i, "label": a} for i, a in conclusions]},
			"solution": {"conclusion": bonne, "indices": cles, "seuil": seuil},
			"reussite": reussite, "echec": echec, "commentaires": comm}


def _asso(nom, lieu, texte, gauche, droite, paires, seuil, reussite, echec, comm):
	return {"nom": nom, "famille": "association", "lieu": lieu, "texte": texte,
			"elements": {"gauche": [{"id": i, "texte": t} for i, t in gauche],
						 "droite": [{"id": i, "texte": t} for i, t in droite]},
			"solution": {"paires": paires, "seuil": seuil},
			"reussite": reussite, "echec": echec, "commentaires": comm}


ENIGMES = {
	"empereur": _ded("L'arbre des Anicius", BIBLIO,
		"Eutrope déroule un arbre peint de la longueur de la table. Des césars en haut, Anicius en bas. « Tout est à sa place, "
		"dit-il. Dites-moi ce qui n'y est pas. »",
		[("encre", "L'encre des branches", "Noire et mate en bas. En haut, chez les césars, elle colle encore un peu au doigt."),
		 ("trou", "Un trou d'aiguille", "Le parchemin a été cousu au milieu. Deux peaux, deux grains différents."),
		 ("dorure", "La dorure du cadre", "Belle, régulière, payée d'avance. L'atelier a signé dans un coin."),
		 ("sel", "Le premier nom sous la couture", "« Anicius, salinator. » On a gratté le second mot, pas assez."),
		 ("dates", "L'âge des ancêtres", "Tous morts vieux, sauf un, à six ans. Rien d'étrange dans une grande famille.")],
		[("volee", "L'arbre est vrai, mais volé à une autre famille."), ("cousu", "On a cousu des césars au-dessus d'un marchand de sel."),
		 ("oubli", "Il manque un héritier, effacé par ses frères.")],
		"cousu", ["encre", "trou", "sel"], 2,
		"Eutrope passe l'ongle sous la couture. Elle cède sans bruit. « Un marchand de sel. Honnête, d'ailleurs, j'ai vérifié. "
		"C'était le meilleur de la famille. »",
		"« Non. » Il a l'air presque déçu. « Regardez où la peau change. »",
		[("examen:encre", "lettre", "Une encre de cette semaine."), ("examen:sel", "voleur", "On gratte toujours trop vite le mot qui gêne.")]),
	"grain": _ded("Trois convois perdus", QUAI,
		"Vibius a étalé trois feuillets sur un sac. « Trois convois, perdus la même semaine. Voilà ce qu'on m'a demandé de recopier. "
		"Moi, je recopie bien. Je lis aussi. »",
		[("tempete", "Le premier : coulé par gros temps", "Le registre des haleurs, le même jour : « Eau plate, chaleur, un âne mort. »"),
		 ("croix", "Les signatures", "Trois capitaines différents, trois croix. Le même coup de plume qui accroche en haut."),
		 ("peage", "Le péage du pont", "Trois passages de lourdes charrettes cette semaine-là, de nuit. Payés sans discuter."),
		 ("rats", "Le troisième : mangé par les rats", "Le rapport compte les sacs vides. On ne retrouve jamais que des sacs neufs."),
		 ("prix", "Le prix du boisseau", "Il a monté deux jours AVANT le premier naufrage.")],
		[("pirates", "Des pillards de la rivière ont pris les trois."), ("jamais", "Rien n'a été perdu : le grain est arrivé, et on l'a caché."),
		 ("capitaines", "Les capitaines l'ont vendu en route.")],
		"jamais", ["croix", "peage", "prix", "tempete"], 3,
		"« Voilà », dit Vibius. Il recule jusqu'à sentir un mur dans son dos. « Je le savais. C'est différent, quand quelqu'un d'autre "
		"le dit. »",
		"Il secoue la tête, très poliment. « Alors le prix aurait monté après. »",
		[("examen:croix", "voleur", "Une seule main. Et elle s'ennuyait."), ("ouverture", "lettre", "Un registre ment moins bien que trois.")]),
	"banquet": _ded("Le plat qui rend malade", BANQUET,
		"Chreste a posé quatre coupelles devant elle. « On goûte, et on attend. Ils sont neuf à s'être couchés. Lui dit que c'est la "
		"chaleur. Aidez-moi à trouver ce que c'est, avant le prochain service. »",
		[("huitres", "Les huîtres", "Tout le monde en a mangé, même les chats de la cour. Les chats vont bien."),
		 ("vin", "Le vin résiné", "Seuls les invités en reçoivent. Aucun invité n'est couché."),
		 ("nacre", "Les champignons de nacre", "On les goûte crus, au déballage. Les invités, eux, les ont cuits, trois heures."),
		 ("levres", "Les lèvres des malades", "Un liseré pâle, qui brille quand on approche la lampe."),
		 ("heure", "L'heure des premiers maux", "Le soir où l'on a ouvert la première caisse froide.")],
		[("chaleur", "La chaleur, comme il le dit."), ("cuisine", "Quelqu'un, en cuisine, empoisonne les plats."),
		 ("champignons", "Les champignons de nacre, goûtés crus.")],
		"champignons", ["nacre", "levres", "heure"], 2,
		"Chreste repousse la quatrième coupelle du bout du doigt. « Matius l'avait dit. Trois heures de feu, ou rien. On l'a mis dehors "
		"avec sa cuillère. »",
		"« Non. Ceux-là seraient malades aussi. » Elle montre les chats.",
		[("examen:nacre", "forestier", "Ça ne se mange pas cru. Même les limaces attendent."), ("examen:levres", "pretre", "Ce n'est pas la chaleur.")]),
	"lampes": _asso("Quatre portes, quatre lampes", LAMPES,
		"Thaïs fait glisser quatre jetons de verre sur la table. « On croit que les gens viennent ici acheter. Ils viennent vendre. "
		"Regardez ce que chacun a laissé, et dites-moi quoi. »",
		[("verte", "Lampe verte : un officier a raconté sa ronde, porte par porte, pour qu'on l'admire."),
		 ("bleue", "Lampe bleue : un armateur a signé avant de lire, et il a souri en signant."),
		 ("rouge", "Lampe rouge : un vieux sénateur a promis de lever la main, mardi."),
		 ("blanche", "Lampe blanche : un juge a oublié un nom sur sa liste.")],
		[("contrat", "Un contrat."), ("vote", "Un vote."), ("protection", "Un procès qui n'aura pas lieu."), ("secret", "Un renseignement.")],
		{"verte": "secret", "bleue": "contrat", "rouge": "vote", "blanche": "protection"}, 4,
		"Thaïs reprend ses jetons un à un. « Et ceux d'en face, vous vous êtes demandé ce qu'on leur prenait ? Certains sont là parce "
		"qu'ils aiment les lampes. D'autres parce qu'ils doivent la maison à quelqu'un. » Elle regarde l'étage. « Un garçon l'a "
		"demandé, lui. À voix haute. Sortez, qu'on vous voie sortir. Puis revenez : à l'étage, la porte sans lampe. »",
		"« Vous pensez à ce qu'ils ont eu. Pensez à ce qu'ils ont laissé. »",
		[("ouverture", "voleur", "Les meilleures maisons ne volent rien. On leur donne."), ("echec", "menestrel", "Écoutez la fin de chaque phrase.")]),
	"noms": _ded("La corde du graveur", GRAVEUR,
		"Prisca n'a touché à rien. L'échafaudage est couché, la corde aussi. « Il montait là-haut avant ma naissance, dit-elle. Il ne "
		"tombait pas. Regardez, vous. Moi, je ne vois plus. »",
		[("corde", "La corde", "Neuve, solide. Elle n'a pas cassé : le nœud est intact."),
		 ("cale", "La cale de bois", "Il en manque une sous le pied gauche. On l'a retrouvée sur l'établi, propre."),
		 ("ciseau", "Un ciseau, au sol", "Il n'est pas de l'atelier. Une bague de cuivre au manche, la marque d'un marbrier."),
		 ("message", "Le brouillon du message", "« Les noms que vous m'avez demandé de graver ne sont pas ceux qui devraient être là. »"),
		 ("pierre", "La pierre du bas", "Celle qu'il gravait ce matin-là. Quelqu'un a rayé la première lettre d'un coup sec, de dépit.")],
		[("famille", "Une grande famille l'a fait tuer pour son message."), ("chute", "Il a eu un vertige."),
		 ("rival", "Un confrère a retiré la cale pour lui gâcher sa pierre.")],
		"rival", ["cale", "ciseau", "pierre"], 2,
		"Prisca ramasse le ciseau par la bague. « Vitalis. » Elle ne crie pas. Au fond de l'atelier, un nain a cessé de faire semblant "
		"de ranger.",
		"« Alors pourquoi la cale est-elle propre ? » demande-t-elle.",
		[("examen:cale", "forestier", "On ne range pas une cale. On la retire."), ("examen:message", "lettre", "Ce mot-là a fait peur à plus de monde qu'il n'en a tué.")]),
	"colisee": _ded("Le corps de Titus", INFIRMERIE,
		"Le drap est remonté jusqu'au menton. Galien ouvre son carnet. « On m'a demandé d'écrire : tué par le minotaure. J'écris ce que je "
		"vois. Dites-moi ce que vous voyez, et j'écrirai cela. »",
		[("corne", "La plaie de corne", "Large, nette, au flanc. Elle suffisait."),
		 ("cote", "Les côtes, à gauche", "Trois, cassées, et déjà à moitié ressoudées. Dix jours au moins."),
		 ("paume", "La paume droite", "Un bandage neuf sous le gantelet. Dessous, on voit l'os."),
		 ("levre", "Une odeur aux lèvres", "Du pavot. De quoi marcher sans se plaindre jusqu'à la grille."),
		 ("casque", "Le casque, sur l'oreiller", "Bien poli. Ses camarades l'ont astiqué cette nuit.")],
		[("loyal", "Un combat loyal, et une bête plus forte."), ("vengeance", "Un camarade l'a blessé avant l'entrée."),
		 ("envoye", "On l'a envoyé sur le sable en le sachant déjà brisé.")],
		"envoye", ["cote", "paume", "levre"], 2,
		"Galien écrit trois lignes, sans rature. « J'avais signé qu'il devait garder le lit un mois. Quelqu'un a signé en dessous. » Il sable "
		"la page. « Batiatus. Il a une très belle signature. »",
		"« Cela n'explique pas le pavot », dit Galien, et il attend, la plume levée.",
		[("examen:cote", "guerrier", "Avec ça, on ne lève pas un bouclier."), ("examen:levre", "pretre", "Quelqu'un voulait qu'il tienne debout. Pas longtemps.")]),
	"eaux": _asso("Qui attend qui", CURIE,
		"Frontin aligne quatre dossiers. « Les plans existent. Le plomb est acheté. Les maçons sont prêts. Il ne manque qu'une décision. » "
		"Il tapote chaque pile. « Chacun attend quelque chose. Trouvez quoi, et vous saurez depuis quand j'attends. »",
		[("tresor", "Le trésorier : il paiera dès qu'un nom répondra du chantier."), ("familles", "Les familles : elles donneront leur nom quand les travaux seront votés."),
		 ("senat", "Le Sénat : il votera sur un relevé complet de la conduite."), ("curateur", "Le curateur des eaux : il complétera son relevé quand on lui paiera un maçon pour descendre.")],
		[("argent", "Il attend le trésorier."), ("nom", "Il attend les familles."), ("vote", "Il attend le Sénat."), ("releve", "Il attend le curateur.")],
		{"tresor": "nom", "familles": "vote", "senat": "releve", "curateur": "argent"}, 4,
		"Frontin contemple le cercle. « Trente-huit ans. Je l'avais dessiné sur ma table, au début, et puis on a posé un dossier dessus. » Il "
		"cherche une plume. « Le dernier feuillet est resté en bas, dans la sacoche d'un inspecteur. Dites à Cocceius, ruelle des "
		"Porteuses-d'Eau, que je l'autorise à soulever la dalle. Dites-lui que… que je l'autorise. Moi. »",
		"« Hélas, non. Celui-là attend quelqu'un d'autre. »",
		[("ouverture", "lettre", "Quatre serpents, et chacun tient la queue du suivant."), ("echec", "voleur", "Commencez par celui qui a l'argent.")]),
}
