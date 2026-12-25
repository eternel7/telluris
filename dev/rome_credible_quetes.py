# dev/rome_credible_quetes.py
# Quêtes et personnages neufs du lot « Rome crédible » (dev/gen_rome_credible.py) : la SECONDE voie vers la porte
# (sable / cire, obtenue chez l'opposant), « Rien à signaler » (Marcia) et « Le jour sans barges » (Carbo).
#
# Mécanique sans code neuf :
#   · seconde voie : l'opposant porte une offre d'apport au MÊME id que la quête du donneur habituel ;
#   · issue d'une quête : une course (`services.transport`) par donneur, un seul donneur écrit par lieu
#     (`transport.donneur_present` ne retient que le premier). Les trois issues s'excluent par leurs conditions.

import gen_quetes_du_paradis as G
import rome_credible_textes as T
from rome_credible_textes import S, fait, issue

UN_JOUR = 24 * 3600   # délai réel d'une course : large, l'enjeu est de choisir et non de courir


def _hostile(q, autre):
	"""La porte des opposants : l'autre voie est faite, celle-ci ne l'est ni n'est en cours."""
	return {**fait(autre, sauf=(q,)), "apport_offert": True}


# ⚠️ `conditions` = PRÉSENCE (vocabulaire de utils/acces) : `quete_reussie` y prend UN dict, jamais une liste.
# ═══ Personnages neufs : {pid: dict(nom, race, vocation, portrait, lieu, conditions, entree, description, accueil, fin, suites)}
PNJ = {
	T.CENCIO: dict(nom="Cencio", race="humain", vocation="voleur", portrait="full_guide_ancien_aventurier_m_humain02.webp",
		lieu=G.COLISEE, conditions=[{"quete_reussie": {"id": G.Q_MAROZIA}}], entree="Un homme à ceinture rouge, au pied de l'escalier des loges, qui ne regarde que vous.",
		description="Il tient les paris des Frangipani au Colisée. Il n'a jamais misé pour lui.",
		accueil="Un homme à ceinture rouge compte des jetons d'une seule main. Il savait que vous étiez là avant de lever la tête. « Tiens. La cire. »",
		fin="(Passer votre chemin.)", suites=[
			S("probleme", "« Vous avez un problème avec moi ? »",
				"« Moi ? Non. J'avais misé que vous descendriez. » Un jeton claque sur les autres. « Mes maîtres, eux, ont une loge au "
				"soleil depuis trois ans. Ils attendaient qu'on ait besoin d'eux. Et vous êtes passé par le bureau. »",
				_hostile(G.Q_JEUX, G.Q_MAROZIA), [
					S("argent", "« Combien, pour qu'on en reste là ? »",
						"« Vous voyez ? Encore une affaire de bureau. » Il vous tourne le dos. « Revenez quand vous aurez autre chose dans la "
						"bouche. »"),
					S("dispense", "« Votre sable, j'ai pu m'en passer. »",
						"« C'est ce qu'on dit d'en haut. » Il ramasse ses jetons, un à un. « Bonne journée. »"),
					S("quarante", "« Quarante sénateurs ont voté. Aucun ne connaît mon visage. »",
						"Il cesse de compter. « Aucun, non. » Pour la première fois, il vous regarde plus haut que la bourse. « Ici, on lève la "
						"main pour quelqu'un. Là-bas, on la lève pour une tablette. Et qu'est-ce que ça vous ferait, à vous, qu'on vous voie ? »",
						None, [
							S("gloire", "« Je les ferai applaudir. »",
								"« Ils applaudissent aussi les cages. » Il a déjà repris son compte."),
							S("prime", "« J'y gagnerais quoi ? »",
								"« Du sable. » Il souffle sur ses doigts. « Revenez quand ce sera autre chose. »"),
							S("debout", "« Que ma parole tienne debout toute seule. »",
								"Il fait sauter un jeton, le rattrape, et ne regarde pas de quel côté il est tombé. « Deux minotaures, une manticore. "
								"Spiculus garde la grille. Vous me rapportez la palme, à moi. Je la monte aux loges, et mes maîtres vont la poser sur la "
								"table du pape, bien au milieu. » Il hausse les épaules. « Ça ne vous ouvrira rien de plus. Ça se saura, c'est tout. »"),
						]),
				]),
			S("maitres", "« Que veulent les Frangipani ? »",
				"« Être assis devant. » Il a répondu sans réfléchir. « L'ombre, c'est ce qu'ils disent aux gens. Il y a cent ans, les jeux "
				"ne commençaient pas avant qu'ils soient assis. »"),
			S("apres", "« Vos maîtres sont contents ? »",
				"« Ils ont porté la palme eux-mêmes. À pied, par le milieu de la rue. » Il fait claquer un jeton. « Et ils sont revenus au "
				"soleil. »", fait(G.Q_JEUX)),
		]),
	T.STEFANIA: dict(nom="Stefania Colonna", race="elfe", vocation="lettre", portrait="noble_f_elfe_01.webp",
		lieu=G.ANTICHAMBRE, conditions=[{"quete_reussie": {"id": G.Q_JEUX}}], entree="Une elfe en velours sombre, debout près de la tenture. Tout le banc évite de la regarder.",
		description="Elle parle pour les Colonna quand ils estiment qu'il faut parler. C'est la deuxième fois.",
		accueil="Une elfe en velours sombre se tient debout près de la tenture. Le banc est à moitié vide ; personne ne lui a proposé de "
			"s'asseoir. « C'est votre sang que j'ai vu, sur le sable », dit-elle. Ce n'est pas un compliment.",
		fin="(S'incliner.)", suites=[
			S("grief", "« Je vous ai déplu ? »",
				"« Quarante mains se sont levées. » Elle regarde les siennes. « Mon oncle avait gardé la sienne sur le genou. On a compté sans "
				"lui, et on a trouvé que c'était assez. »", _hostile(G.Q_MAROZIA, G.Q_JEUX), [
					S("suffi", "« Le compte y était. »",
						"« Il y était. » Elle se tourne vers la fenêtre, et la fenêtre a l'air de l'intéresser beaucoup."),
					S("offrir", "« Que puis-je lui offrir ? »",
						"« Marozia offre des vignes. » Elle sourit à peine. « Nous avons des vignes. »"),
					S("demande", "« Personne ne lui a demandé ? »",
						"« Non. » Un temps. « Ni avant, ni après. Vous êtes la première personne à le remarquer, et vous venez du sable. » Elle "
						"tourne une bague. « Et que lui demanderiez-vous ? »", None, [
							S("voix", "« Sa voix. »",
								"« Comme tout le monde, donc. Mais vous, au moins, vous l'auriez dit. » Elle attend manifestement mieux."),
							S("silence", "« De ne pas s'opposer. »",
								"« Il ne s'oppose jamais. C'est ce qui inquiète. »"),
							S("avis", "« Ce qu'il en pense. »",
								"Elle ne répond pas tout de suite. Sur le banc, quelqu'un a cessé de tousser. « Alors faites cela proprement. Une voix "
								"écrite, celle de Marozia, avec les quatre familles dessous. La nôtre comprise. » Elle désigne le pupitre d'Albéric. "
								"« Rapportez-moi la tablette. Je la porterai à mon oncle, puis au pape. Dans cet ordre. »"),
						]),
				]),
			S("majorite", "« On dit que rien ne passe sans vous. »",
				"« On le dit. Nous, nous ne disons rien. » Elle a l'air de trouver cela suffisant."),
			S("apres", "« Et votre oncle ? »",
				"« Il a lu la tablette deux fois. Puis il a levé la main. » Elle montre comment : à peine, le coude sur l'accoudoir. « Il était "
				"seul dans la pièce. »", fait(G.Q_MAROZIA)),
		]),
	T.MARCIA: dict(nom="Marcia", race="oni", vocation="lettre", portrait="scribe_oni_f_saint_ange01.webp",
		lieu=G.SAINT_ANGE, conditions=[], entree="Une Oni en robe de scribe, une pile de rouleaux fermés dans les bras.",
		description="Scribe au Château Saint-Ange depuis l'automne. Elle range les rapports de veille.",
		accueil="Une Oni souffle sur un rouleau et recule, le temps que la poussière retombe. « Pardon. C'est la première fois qu'on le "
			"dérange. »", fin="(La laisser ranger.)", suites=[
			S("rayons", "« Vous êtes la gardienne de tout cela ? »",
				"« J'en suis le rangement. » Elle montre les casiers, jusqu'à la voûte. « Une nuit, un rapport. Quelqu'un est resté debout "
				"jusqu'au matin, pour chacun. »"),
			S("qui_lire", "« À qui faut-il les donner ? »",
				"« Le pape les lirait lui-même, la nuit, et ne dirait rien à personne. » Elle compte sur ses doigts tachés. « Pétronille les "
				"rendrait à ceux qui les ont écrits. Et il y a la senatrix. On m'a fait savoir, par Albéric, qu'elle les lirait tous, et vite. » "
				"Elle tient toujours la pile. « Allez en voir un. Un seul. Qu'il me l'écrive, et je les remets. »",
				fait(T.Q_RAPPORTS, sauf=[issue(T.Q_RAPPORTS, c) for c in T.ISSUES[T.Q_RAPPORTS]])),
			S("suite_gregoire", "« Le pape les lit ? »",
				"« Il en lit trois par nuit. Il descend lui-même les chercher, en chaussons. » Elle baisse la voix. « Il me les rend sans un mot. "
				"Mais la deuxième ligne est soulignée. »", fait(issue(T.Q_RAPPORTS, "gregoire"))),
			S("suite_petronille", "« Pétronille les a reçus ? »",
				"« Elle les fait lire à voix haute, à la relève, par celui qui arrive à celui qui s'en va. » Elle a un rouleau ouvert sur le "
				"pupitre. Il n'y a pas de poussière dessus. « Il y en a un qui a pleuré. C'était le sien. Il avait douze ans de plus. »",
				fait(issue(T.Q_RAPPORTS, "petronille"))),
			S("suite_marozia", "« La senatrix les a lus ? »",
				"« Tous, en quatre jours. Elle a renvoyé des questions. Numérotées. De très bonnes questions. » Marcia regarde les casiers "
				"vides. « Elle n'a pas renvoyé les rapports. »", fait(issue(T.Q_RAPPORTS, "marozia"))),
		]),
	T.CARBO: dict(nom="Carbo", race="humain", vocation="guerrier", portrait="chef_des_haleurs_humain_m_ripa01.webp",
		lieu=T.QUAI, conditions=[], entree="Un haleur assis sur une bitte d'amarrage. Les barges, derrière lui, avancent encore.",
		description="Chef des haleurs de Ripa. Trente ans de corde, une épaule plus basse que l'autre.",
		accueil="Un homme est assis sur une bitte d'amarrage, au milieu de la journée. Tout le quai fait un détour pour ne pas le voir. « Je "
			"m'essaie », dit-il.", fin="(Le laisser assis.)", suites=[
			S("epaule", "« C'est la corde, cette marque ? »",
				"« Une barge de marbre, c'est vingt épaules. » Il fait rouler la sienne. « Le marbre monte au Champ de Mars, il devient un "
				"monsieur debout. J'en ai tiré onze. Aucun n'a de cou. »"),
			S("choisir", "« Et maintenant ? »",
				"« On sait qu'on peut. » Il passe le pouce sur les nœuds. « Aurelia veut qu'on le fasse, un matin, sans prévenir ; elle donnera "
				"le jour. Sciarra, le Colonna, a fait demander si on parlerait. Et le félin d'à côté paierait cher pour savoir quand. » Il vous "
				"rend votre regard. « Vous passez partout, vous. Nous, on a que le quai. »",
				fait(T.Q_BARGES, sauf=[issue(T.Q_BARGES, c) for c in T.ISSUES[T.Q_BARGES]])),
			S("suite_soutenir", "« Alors, ce matin-là ? »",
				"« On s'est assis. C'est tout. » Il cherche comment le dire. « À la quatrième heure, un sénateur est descendu voir le fleuve. Il "
				"est resté longtemps. Il a demandé comment il s'appelait, celui qui tirait. Je lui ai dit : lequel ? »",
				fait(issue(T.Q_BARGES, "soutenir"))),
			S("suite_negocier", "« La Curie vous a écouté ? »",
				"« Un homme de plus par corde, et le pain pesé devant nous. » Il compte les deux sur la même main. « Le Colonna a posé la question, "
				"tout le monde a attendu, et il a levé la main. Ils avaient l'air étonnés que ça tienne en deux lignes. »",
				fait(issue(T.Q_BARGES, "negocier"))),
			S("suite_vendre", "« Vous êtes debout. »",
				"« Le matin dit, il y avait des gardes sur chaque corde. » Il ne vous regarde pas. « On a tiré. Le péage, c'est nous qui le "
				"payons, au bout du compte. » Il défait un nœud, l'ongle blanc. « Il y avait quatre personnes à connaître le jour. J'en ai connu "
				"cinq. »", fait(issue(T.Q_BARGES, "vendre"))),
		]),
}

# ═══ Offres d'apport : {pid: dict(offre, où l'accepter, textes)}
#   `depuis` = nœuds (ids sans préfixe) où se pose « accepter » ; `accueil` = libellé + condition si l'offre s'ouvre à l'accueil.
APPORTS = {
	T.CENCIO: dict(offre=G.offre(G.Q_JEUX, "Les jeux du Colisée",
			"Vous avez la voix écrite du Sénat, pas son acclamation. Présentez-vous à Spiculus, survivez aux jeux, et rapportez la palme à "
			"Cencio, l'homme des Frangipani, au Colisée.", G.PALME, 800),
		depuis=("debout",), accepter="« J'irai sur le sable. »", accepte="« Alors j'ai peut-être gagné. » Il range un jeton à part des autres.",
		rappel_label="« Pour la palme… »", rappel="« Spiculus. La grille. Et regardez la queue de la manticore, pas la gueule. J'ai de l'argent dessus. »",
		remettre="Lui donner la palme.", remis="Il la prend par le bout où il n'y a pas de sang. « Ils se sont levés, là-haut. Tous. Même celui qui "
			"dormait. » Il défait sa ceinture rouge et l'enroule autour de la palme. « Le pape l'aura ce soir. Il n'aimera pas l'emballage. »"),
	T.STEFANIA: dict(offre=G.offre(G.Q_MAROZIA, "La voix de Marozia",
			"Vous avez l'acclamation du Sénat, mais personne n'a rien demandé aux Colonna. Aidez Albéric à rallier les quatre familles, obtenez la "
			"tablette de Marozia et rapportez-la à Stefania Colonna, dans l'antichambre.", G.TABLETTE, 800),
		depuis=("avis",), accepter="« Vous l'aurez. »", accepte="« Je reste debout », dit-elle, et cela ressemble à un délai.",
		rappel_label="« Pour la tablette… »", rappel="« Albéric sait ce qui lui manque. Écoutez la ville, puis remplissez ses blancs. Le nôtre est le plus facile. "
			"Personne ne le trouve. »",
		remettre="Lui donner la tablette.", remis="Elle lit jusqu'au dernier nom, qui est le sien, et passe l'ongle dessus. « On a écrit “consultés”. » "
			"Elle garde la tablette contre elle, l'écriture en dedans. « C'est un joli mot. Je ne l'avais jamais vu à cette place. »"),
	T.MARCIA: dict(offre=G.offre(T.Q_RAPPORTS, "Rien à signaler",
			"Au Château Saint-Ange, la scribe Marcia range des années de rapports de veille que personne n'a ouverts. Cherchez avec elle pourquoi, "
			"puis apportez-lui celui qui manque.", T.RAPPORT, 250),
		accueil=("« Que sont ces rouleaux ? »", None), propose="« Les rapports de veille. Un par nuit. » Elle tire sur un cordon ; il n'a jamais été dénoué. "
			"« À mon arrivée, j'ai demandé où ranger ceux qu'on avait lus. On m'a demandé lesquels. » Elle ne plaisante pas. « J'en ai mis cinq de "
			"côté. Je voudrais comprendre avant de le dire à quelqu'un. »",
		depuis=("propose",), accepter="« Ouvrons-les. »", accepte="Elle dégage un coin de pupitre avec le coude. « Je n'ai pas le droit de briser un "
			"cachet. Vous, personne ne vous l'a interdit. »",
		rappel_label="« Où en est-on ? »", rappel="« Les cinq rapports sont là. » Elle les aligne. « Et si l'un des veilleurs de cette semaine n'a rien rendu, "
			"c'est Acca, à la nécropole. Elle rend toujours. »",
		remettre="Lui donner le rapport d'Acca.", remis="Elle lit la première ligne, celle qui a été recommencée trois fois. « Elle ne commence pas comme les "
			"autres. » Marcia ne le range pas. Elle le pose à plat, sur le pupitre, sous la lampe. « Celui-là aura été lu. Reste à savoir à qui "
			"je donne les autres. »"),
	T.CARBO: dict(offre=G.offre(T.Q_BARGES, "Le jour sans barges",
			"À Ripa, les haleurs se demandent ce qui arriverait s'ils s'asseyaient tous un matin. Portez la corde de Carbo à Nonia, ruelle des "
			"Porteuses-d'Eau, trouvez ce que chaque métier peut arrêter, puis rapportez la corde nouée.", T.CORDE, 250),
		accueil=("« Vous vous essayez à quoi ? »", None), propose="« À rien faire. » Il pose les mains sur ses genoux, comme deux outils. « Il m'est venu une "
			"idée, l'autre jour. Tout ce qui se mange ici, je l'ai tiré. Si je m'assois, ça s'arrête où ? » Il sort un bout de corde, avec un "
			"nœud. « Faudrait demander aux autres. Un nœud par métier. Moi, si je quitte le quai, on me remplace. »",
		depuis=("propose",), accepter="« Donnez-moi cette corde. »", accepte="« Commencez par Nonia, la boulangère, ruelle des Porteuses-d'Eau. » Il a déjà l'air "
			"moins assis. « Si elle rit, vous revenez, et on n'en parle plus. »",
		rappel_label="« Pour la corde… »", rappel="« Nonia, ruelle des Porteuses-d'Eau. Quatre nœuds, pas un de moins. »",
		remettre="Lui rendre la corde.", remis="Il compte les nœuds, les yeux fermés, du bout du pouce. Puis il recommence. « Quatre. » Il se lève, "
			"s'aperçoit qu'il est debout, et se rassoit exprès. « Le marbre, les bêtes, le vin, le pain. On tient tout ça depuis toujours, et "
			"personne nous l'avait dit. »"),
}

# ═══ Dons et énigmes accrochés à un PNJ : {pid: dict(item, choix, si, fait, trop_charge)} / {pid: (énigme, choix, si[, nœud])}
DONS = {
	G.ACCA: dict(item=T.RAPPORT, choix="« Il manque votre rapport de cette semaine. »", si={"quete_active": {"id": T.Q_RAPPORTS}, "enigme_resolue": {"id": T.E_RAPPORTS}},
		fait="La lampe s'abaisse. « Je l'ai écrit. Je ne l'ai pas envoyé. » Elle le sort de sa manche, plié en huit. « On ne lit que quand on "
			"n'attend rien. J'ai pensé que cette fois, quelqu'un répondrait. » Elle vous le donne trop vite. « Vous voyez, je n'ai rien dit. »",
		trop="« Vous portez trop de choses. Posez-en une. Pas contre le mur. »"),
	T.NONIA: dict(item=T.CORDE, choix="« Je peux reprendre la corde ? »", si={"quete_active": {"id": T.Q_BARGES}, "enigme_resolue": {"id": T.E_CORDE}},
		fait="Elle vous la passe au poignet, comme on fait aux enfants pour qu'ils ne la perdent pas. « Dites-lui que je n'ai pas ri. »",
		trop="« Vous portez déjà la moitié de la rue. Allégez-vous. »"),
}
HOOKS = {
	T.MARCIA: (T.E_RAPPORTS, "Ouvrir les cinq rapports.", {"quete_active": {"id": T.Q_RAPPORTS}, "enigme_resolue": {"id": T.E_RAPPORTS, "attendu": False}}),
	T.NONIA: (T.E_CORDE, "Lui montrer la corde de Carbo.", {"quete_active": {"id": T.Q_BARGES}, "enigme_resolue": {"id": T.E_CORDE, "attendu": False}}),
	T.RAGUEL: (T.E_LOI, "Lui faire votre rapport.", {"passages": {"lieu": T.ATTENTE, "min": 1}, "enigme_resolue": {"id": T.E_LOI, "attendu": False}}, "rc_tour"),
}


# ═══ Les issues : une course par donneur ═════════════════════════════════════════════════════
def _course(q, cle, item, vers, titre, description, **textes):
	return dict(q=q, cle=cle, item=item, vers=vers, titre=titre, description=description, **textes)


COURSES = {
	G.GREGOIRE: _course(T.Q_RAPPORTS, "gregoire", T.ORDRE_PAPE, G.SAINT_ANGE, "Ce que le pape lira",
		"Le pape Grégoire lira lui-même les rapports de veille. Portez son ordre à la scribe Marcia, au Château Saint-Ange. Ce choix est définitif.",
		offre="« On n'ouvre plus les rapports de vos veilleurs. »", propose="Il pose sa plume. « Depuis quand ? » Vous le lui dites. Il ne demande pas qui, "
			"il ne cherche personne du regard. « On m'en apporte la liste, chaque lundi. Je la signe. » Il attire une feuille. « Je peux les "
			"lire. Je ne pourrai pas dire ce que j'y cherche. »",
		accepter="« Écrivez-le à Marcia. »", refuser="« Je vais y réfléchir. »", accepte="Il écrit quatre lignes, sans appeler Hilaire. « Elle me trouvera ridicule. Tant pis. »",
		relance="« Votre ordre à Marcia… »", rappel="« Il est toujours dans votre main. » Il a l'air de craindre que vous le lui rendiez.",
		apres="« Vous les lisez ? »", suite="« Trois par nuit. » Il a les yeux rouges. « Il y a un homme, il y a dix-neuf ans, qui a écrit : “J'ai cru entendre "
			"mon nom.” Rien d'autre. J'étais dans la pièce au-dessus. »"),
	G.PETRONILLE: _course(T.Q_RAPPORTS, "petronille", T.ORDRE_DOYENNE, G.SAINT_ANGE, "Ce que la relève lira",
		"Pétronille fera lire les rapports de veille par ceux qui veillent. Portez sa consigne à la scribe Marcia, au Château Saint-Ange. Ce choix est définitif.",
		offre="« Les rapports de vos gardes, on ne les ouvre pas. »", propose="L'aiguille s'arrête. « J'en ai écrit quatorze cents. » Elle compte encore, pour être "
			"sûre. « Dans un, je disais que j'avais peur. J'ai attendu la réponse, je me rappelle. Puis je me suis dit : c'est la réponse. » "
			"Elle tire un carré de lin. « Qu'on me les rende. On se les lira entre nous. »",
		accepter="« Je le dis à Marcia. »", refuser="« Je vais y réfléchir. »", accepte="Elle brode six mots à la laine grise, plus vite que vous ne les liriez. « Elle "
			"saura. Ça s'ouvre pas, ça se lit. »",
		relance="« Votre consigne… »", rappel="« Le carré de lin. À la petite Oni, au château. Perdez-le pas, j'ai plus de gris. »",
		apres="« On vous les a lus ? »", suite="« Le mien est sorti hier. Celui où j'avais peur. » Elle finit son rang. « C'est un gamin de vingt ans qui l'a lu. Il a "
			"levé les yeux, et il a dit : moi aussi. »"),
	G.ALBERIC: _course(T.Q_RAPPORTS, "marozia", T.ORDRE_SENATRIX, G.SAINT_ANGE, "Ce que la senatrix lira",
		"Marozia lirait les rapports de veille que Saint-Ange n'ouvre plus. Portez son offre à la scribe Marcia, au Château Saint-Ange. Ce choix est définitif.",
		offre="« À Saint-Ange, personne n'ouvre les rapports de veille. »", propose="Il ne note pas. C'est la première fois que vous le voyez ne pas noter. « Combien "
			"d'années ? » Il disparaît derrière la tenture, et revient avec une tablette encore tiède. « Elle les lira. Elle répondra, même. » "
			"Il hésite. « Elle ne les rendra pas. Je vous le dis parce que vous ne l'avez pas demandé. »",
		accepter="« Je porte la tablette. »", refuser="« Je vais y réfléchir. »", accepte="« Vous ne savez pas de qui elle vient, dit-il. Elle non plus ne le saura pas, "
			"pendant une phrase ou deux. »",
		relance="« La tablette pour Marcia… »", rappel="« Au château. À la scribe. Pas au sergent, il lit les bottes. »",
		apres="« Elle les a lus ? »", suite="« Elle a dormi dessus. Je veux dire : à côté. » Il aligne une tablette. « Elle a fait une carte des nuits où ils ont écrit la "
			"même chose. Elle ne me l'a pas montrée. Elle l'a retournée quand je suis entré. »"),
	T.AURELIA: _course(T.Q_BARGES, "soutenir", T.CORDON, T.QUAI, "Le jour dit",
		"Les métiers s'arrêteront ensemble, un matin, sans prévenir. Portez le cordon d'Aurelia à Carbo, au quai aux grains de Ripa. Ce choix est définitif.",
		offre="« Carbo attend un jour. »", propose="« Le jour, c'est l'eau qui le dit. » Elle dénoue le cordon d'un seau. « On prévient personne. Si on prévient, c'est "
			"une demande. Si on prévient pas, c'est un matin. » Elle vous regarde. « Y aura rien à manger non plus chez nous, ce jour-là. »",
		accepter="« Je lui porte. »", refuser="« Je vais y réfléchir. »", accepte="Elle fait un seul nœud, au bout. « Il saura compter. »",
		relance="« Votre cordon… »", rappel="« Au quai. Dans sa main à lui. Si vous le montrez à quelqu'un, on aura prévenu. »",
		apres="« Vous avez posé votre joug ? »", suite="« Toute une matinée. » Elle se frotte la nuque. « Au Palatin, ils ont envoyé un petit demander si on était malades. On lui "
			"a donné à boire. »"),
	T.JORDAN: _course(T.Q_BARGES, "vendre", T.BAREME, T.CURIE, "Le prix d'un matin",
		"Les Pierleoni savent maintenant quel matin les haleurs s'arrêteront. Portez leur barème au crieur Naso, à la Curie. Ce choix est définitif.",
		offre="« Les haleurs préparent quelque chose. »", propose="La ficelle ne bouge plus. « Combien voulez-vous ? » Il lève la main. « Non, ne répondez pas : trois "
			"pièces d'argent, et je n'ai rien demandé. Des gardes au bon moment, et pour les payer, un cuivre par barge. » Il a presque l'air "
			"désolé. « Si ce n'est pas moi, ce sera un maladroit. »",
		accepter="Lui dire le jour.", refuser="« Oubliez cela. »", accepte="Il fait un nœud, bien serré, à sa ficelle. « Portez ceci au crieur. Qu'on l'apprenne par la voix de quelqu'un "
			"d'autre. »",
		relance="« Votre barème… »", rappel="« Au crieur, à la Curie. Je n'aime pas voir traîner un prix. »",
		apres="« Les barges paient ? »", suite="« Sans un mot. » Il tire sur la ficelle. « Avant, ils m'insultaient. Je connais le prix d'une insulte. D'un silence, pas encore. »"),
	T.SCIARRA: _course(T.Q_BARGES, "negocier", T.DEMANDE, T.QUAI, "Une question bien posée",
		"Sciarra Colonna demanderait aux haleurs ce qu'ils veulent, devant la Curie. Portez sa tablette à Carbo, au quai aux grains de Ripa. Ce choix est définitif.",
		offre="« Des haleurs voudraient qu'on les écoute. »", propose="Il repose le coussin. « Ils l'ont demandé ? » « Ils n'ont pas osé. » Il reste un moment sans "
			"rien épousseter. « Alors c'est à nous de demander. Je ne promets pas la réponse. Je sais seulement poser la question debout, et me "
			"taire ensuite. Les autres n'aiment pas du tout quand nous nous taisons. »",
		accepter="« Écrivez-le-leur. »", refuser="« Je vais y réfléchir. »", accepte="Il écrit lui-même, en s'appliquant. À la fin de la phrase, il dessine le point d'interrogation comme un "
			"bijou.",
		relance="« Votre tablette… »", rappel="« Au quai, à ce monsieur Carbo. On dit bien monsieur ? »",
		apres="« Ils sont venus ? »", suite="« Un seul. Il s'est tenu à cette place. » Il montre le carreau, devant le coussin. « Il a dit deux phrases. J'ai siégé onze ans, et je n'en "
			"avais jamais entendu de si courtes. »"),
}

# Ce que répond le destinataire, à la livraison (commun à ses issues ; la suite est dans PNJ[…]["suites"]).
RECUS = {
	T.MARCIA: dict(choix="Lui remettre le pli.", incomplet="« Le pli n'est pas là. » Elle regarde sous la pile, par politesse.",
		livre="Elle lit debout, et relit. Puis elle prend la première pile dans ses bras, tout en haut du premier casier. « Il y en a pour "
			"des mois », dit-elle. Elle n'a pas l'air de s'en plaindre.",
		relances=(("suite_gregoire", "« Vous êtes soulagée ? »"), ("suite_petronille", "« Vous êtes soulagée ? »"), ("suite_marozia", "« Vous êtes soulagée ? »"))),
	T.CARBO: dict(choix="Lui remettre ce qu'on vous a confié.", incomplet="« Vos mains sont vides. J'ai l'habitude, mais c'est les miennes, d'ordinaire. »",
		livre="Il le tourne dans ses gros doigts, longtemps. « Bon », dit-il. Il se lève, va d'une barge à l'autre, et à chaque barge un homme "
			"s'arrête, écoute, et hoche la tête.",
		relances=(("suite_soutenir", "« Ce sera quand ? » (Attendre avec lui.)"), ("suite_negocier", "« Vous irez ? » (Attendre avec lui.)"))),
	T.NASO: dict(choix="Lui donner le barème des Pierleoni.", incomplet="« Pas de papier, pas de cri ! »",
		livre="« Un cuivre par barge ! À compter de ce matin ! Par ordre… » Il cherche un nom au bas du barème, le retourne. « Par ordre. » Dehors, "
			"quelqu'un crache par terre. Naso boit une gorgée d'eau, et reprend un peu moins fort.", relances=()),
}

# Qui réagit à une issue sans l'avoir portée : même forme que T.REPLIQUES.
ECHOS = {
	G.ACCA: [T.R("accueil", "lu", "« On a lu votre rapport. »",
		"« Quelqu'un a répondu. » Elle a un feuillet neuf dans la manche. Elle le touche, sans le sortir. « Il a écrit : la mienne aussi. »", fait(issue(T.Q_RAPPORTS, "petronille")))],
	T.NONIA: [
		T.R("accueil", "barges_vendre", "« On a parlé de moi, au quai ? »",
			"« Pas un mot. » Elle reprend la miche qu'elle allait vous tendre, et la pose sur le rebord d'à côté.", fait(issue(T.Q_BARGES, "vendre"))),
		T.R("accueil", "barges_soutenir", "« Et votre matin sans pain ? »",
			"« J'ai dormi jusqu'au jour. » Elle en a encore l'air étonnée. « Le four faisait un drôle de bruit, en refroidissant. »", fait(issue(T.Q_BARGES, "soutenir"))),
	],
}
