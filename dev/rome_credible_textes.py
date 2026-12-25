# dev/rome_credible_textes.py
# Textes du lot « Rome crédible » (dev/gen_rome_credible.py). Conception et arbitrages : docs/plan_rome_credible.md.
#
# REPLIQUES = {pnj: [R(...)]} : répliques AJOUTÉES à un arbre déjà en jeu. R pose un choix dans `parent` et un nœud,
# tous deux préfixés `rc_` (rejeu sans effet). Voix d'un PNJ : relire son arbre avant d'y toucher.
# ⚠️ Vérité pour l'Auteur seul (jamais écrite ici) : ce que ferme vraiment le sceau, qui a muré l'arche du grain.

import gen_quetes_du_paradis as G

ATTENTE, COPIES, RONDE = "lieu:salle_de_l_attente", "lieu:cabinet_des_copies", "lieu:chemin_de_ronde_celeste"
REMIEL, SARIEL, RAGUEL = "pnj:remiel", "pnj:sariel", "pnj:raguel"
E_LOI, E_RAPPORTS, E_CORDE = "enigme:la_loi_recopiee", "enigme:les_rapports_non_lus", "enigme:le_jour_sans_barges"
QUAI, CURIE, RUELLE = "lieu:quai_aux_grains_de_ripa", "lieu:curie_du_senat", "lieu:ruelle_des_porteuses_d_eau"
SABLE, LIMBES = "lieu:sable_du_colisee", "lieu:haut_enfer"
CENCIO, STEFANIA, MARCIA, CARBO = "pnj:cencio_des_frangipani", "pnj:stefania_colonna", "pnj:marcia_scribe_des_veilles", "pnj:carbo_chef_des_haleurs"
CARPOPHORE, TULLIA = "pnj:carpophore_le_nettoyeur", "pnj:tullia_des_jetons"


def _aff(nom):
	return f"pnj:{nom}_sept_affaires"


LIVILLA, NONIA, AURELIA, FAUSTA = _aff("livilla"), _aff("nonia"), _aff("aurelia"), _aff("fausta")
JORDAN, SCIARRA, NASO, CHRESTE = _aff("jordan"), _aff("sciarra"), _aff("naso"), _aff("chreste")
GREFFIERS_CURIE = (_aff("hilaire_curie"), _aff("hilaire_curie_apres"))

Q_RAPPORTS, Q_BARGES = "quete:les_rapports_non_lus", "quete:le_jour_sans_barges"
ISSUES = {Q_RAPPORTS: ("gregoire", "petronille", "marozia"), Q_BARGES: ("soutenir", "vendre", "negocier")}
RAPPORT, CORDE = "item:rapport_d_acca", "item:corde_a_quatre_noeuds"
ORDRE_PAPE, ORDRE_DOYENNE, ORDRE_SENATRIX = "item:ordre_de_lecture_du_pape", "item:consigne_de_petronille", "item:offre_de_marozia"
CORDON, BAREME, DEMANDE = "item:cordon_d_aurelia", "item:bareme_des_pierleoni", "item:tablette_de_sciarra"


# ─── Conditions ─────────────────────────────────────────────────────────────────────────
def fait(*ids, sauf=()):
	return {"quete_reussie": [{"id": i} for i in ids] + [{"id": i, "attendu": False} for i in sauf]}


# De retour du trône. Suspendu = on a vu la Voix, et rien n'est tranché (aucun état neuf : `passages` + ni l'un ni l'autre).
VU = {"passages": {"lieu": G.TRONE, "min": 1}}
SCELLE, REFUSE = fait(G.Q_SCELLER), fait(G.Q_REFUSER)
SUSPENDU = {**VU, **G.SANS_CHOIX}
SABLE_SEUL, CIRE_SEULE = fait(G.Q_JEUX, sauf=(G.Q_MAROZIA,)), fait(G.Q_MAROZIA, sauf=(G.Q_JEUX,))
LES_DEUX = fait(G.Q_JEUX, G.Q_MAROZIA)
LOI_LUE = {"enigme_resolue": {"id": E_LOI}}


def issue(q, cle):
	return f"{q}_{cle}"


def R(parent, id_, label, texte, si=None, suites=(), vers=None):
	"""Une réplique : choix `id_` dans `parent`, nœud `id_`, puis retour vers `vers` (défaut : `parent`)."""
	return {"parent": parent, "id": id_, "label": label, "texte": texte, "si": si, "suites": suites, "vers": vers or parent}


def S(id_, label, texte, si=None, suites=()):
	"""Une relance, posée dans le nœud de la réplique qui la porte."""
	return {"id": id_, "label": label, "texte": texte, "si": si, "suites": suites}


REPLIQUES = {
	# ═══ Le Paradis ═══════════════════════════════════════════════════════════════════════
	G.METATRON: [
		R("sentence", "suspendre", "« Pas sans savoir. »",
			"« Pas sans savoir. » Il le répète sans le lire, et cela lui prend du temps. « Ce n'est ni fait, ni refusé. Je n'ai "
			"pas de ligne pour cela. » La lumière court sur ses ailes, cherche, revient. « Alors cela reste ouvert. L'issue aussi. »",
			G.SANS_CHOIX, [
				S("terme", "« Combien de temps ? »",
					"« On n'a pas gravé de terme. » Il a l'air de s'apercevoir que c'est vrai de toutes les autres lignes."),
			]),
		R("refuser", "croire", "« Refuser, c'est croire celui d'en bas ? »",
			"« Refuser, c'est ne pas me croire. » Il mesure l'écart entre les deux phrases. « Il n'est pas nécessaire de croire "
			"quelqu'un d'autre. »"),
		R("accueil", "encore", "« Je n'ai pas décidé. »",
			"« Je sais. La ligne brille toujours. » Il incline l'aile, pour ne plus l'avoir dans les yeux. « Elle me gêne pour "
			"lire les autres. » Il ne vous presse pas.", {**G.SANS_CHOIX, "don_recu": True}),
		R("accueil", "premiere", "« Votre toute première ligne, que dit-elle ? »",
			"Il remonte d'aile en aile. C'est long. Tout en haut, la lumière est ébréchée. « “… et que cela soit.” » Il s'arrête. "
			"« Elle commence par “et”. »", LOI_LUE, [
				S("avant_et", "« Et avant “et” ? »",
					"« On m'a donné la suite. » Il touche le bord ébréché, du bout du doigt. « Je n'avais pas remarqué qu'il manquait "
					"quelque chose. Une suite, on la lit. »"),
			]),
		R("accueil", "mot", "« Sur l'issue, vos copies ne disent pas le même mot. »",
			"« “Nulle issue.” » Il approche l'aile, si près que la lumière lui mange la main. « Dessous, on avait gravé autre "
			"chose. C'est repris. Je ne lis que le dessus. »", LOI_LUE, [
				S("recours", "« Dessous, il y a “recours” ? »",
					"« Ce serait une autre sentence. » Les lignes baissent, une à une, puis remontent. « Ce serait la même porte. »"),
			]),
		R("accueil", "juge", "« Qui juge ceux qui attendent, en bas ? »",
			"« Celui qui siège. » Il regarde le trône. La poussière s'arrête au bord. « Qu'on me porte leur cause, et je la lirai. »",
			LOI_LUE, [
				S("chemin", "« Par où la porterait-on ? »",
					"« Il y avait un chemin. » Il cherche lequel, aile après aile. « On ne m'a pas donné à lire qu'il servait. »"),
			]),
	],
	G.RAPHAEL: [
		R("questions", "remiel", "« Où mène ce passage, sur le côté ? »",
			"« Chez Rémiel. Il garde ceux qu'on ne m'a pas encore envoyés. » Il enfile son aiguille. « Je lui demande combien ils "
			"sont. Il me demande combien j'ai de plateaux. »"),
		R("questions", "plateau", "« Rien n'a changé, ici ? »",
			"« Un plateau ne sert plus. » Il en montre un, le plus petit, déjà poussiéreux. « On me l'apportait vide, de temps en "
			"temps. Je croyais à une erreur. Depuis vous, on ne me l'apporte plus. »", SCELLE),
		R("questions", "ombre", "« Rien n'a changé, ici ? »",
			"« Une ombre est venue. Seule. » Il baisse la voix. « Elle n'était sur aucune liste. Elle a demandé si c'était ici. J'ai "
			"dit oui. » Il regarde les grands plateaux, contre le mur. « Elle s'est assise. Je n'ai pas encore osé la peser. »", REFUSE),
		R("questions", "sorti", "« On m'a confié un sceau. »",
			"« Je sais. On m'a fait sortir un plateau, et on ne m'a pas dit de le ranger. » Il l'essuie avec sa manche. « Je le tiens "
			"propre, en attendant. »", SUSPENDU),
	],
	G.URIEL: [
		R("questions", "sariel", "« Et cette petite porte, au bout ? »",
			"« Sariel. Elle relit ceux qui relisent. » La flamme fléchit dans sa paume. « N'y posez pas un livre à l'envers. »"),
	],
	G.MICHEL: [
		R("questions", "raguel", "« Quelqu'un marche, là-haut. »",
			"« Raguël. Il nous surveille. » Michel ne lève pas les yeux. « C'est son poste. Je ne l'ai jamais vu s'asseoir. »"),
	],
	# ═══ L'Hekla ══════════════════════════════════════════════════════════════════════════
	G.GIZURR: [
		R("scelle", "nuits", "« Vos hommes dorment mieux ? »",
			"« Ils ne dorment plus. » Il range la feuille de relève sous une autre. « Ils entendent quelque chose derrière la roche. "
			"Pas un coup, pas une voix. Ils disent : quelqu'un qui cherche une poignée. »", vers="accueil", suites=[
				S("volcan", "« Et le volcan ? »",
					"« Trois débordements ce mois-ci. J'en comptais deux par an. » Il raye une ligne. « Les savants disent : la saison. »"),
			]),
		R("refuse", "pas", "« Rien n'est sorti ? »",
			"« Des pas. Ils partent de la glace, ils font onze enjambées vers la cour. » Il pose un doigt sur la carte. « Ils ne "
			"reviennent pas. Ils s'arrêtent. Autour, la neige est intacte. »", vers="accueil", suites=[
				S("volcan_fuite", "« Et le volcan ? »",
					"« Calme. Il fume un peu, toujours du même côté. » Il regarde par la meurtrière. « On s'y fait. C'est ce qui m'ennuie. »"),
			]),
		R("accueil", "ouvert", "« On me demande de fermer l'issue. Je n'ai pas répondu. »",
			"« Qui ça, “on” ? » Il lève aussitôt la main. « Non. » Il pousse vers vous le registre des veilles. « Six hommes devant, "
			"quatre heures chacun. Prenez votre temps. Eux aussi, ils le prennent. »", SUSPENDU),
	],
	"pnj:vieillard_des_limbes": [
		R("accueil", "plus", "« Vous attendez toujours ? »",
			"« Non. » Il a l'air surpris de le dire. « Un matin, on n'attendait plus. Personne n'a rien annoncé. C'est comme un bruit "
			"qui s'arrête. » Il vous regarde. « C'était bien, d'attendre. »", SCELLE),
		R("accueil", "remis", "« Vous attendez toujours ? »",
			"« On recommence. » Autour de vous, toutes les ombres se sont assises face à la même paroi. « Je ne sais pas ce qu'on "
			"attend. Mais c'est par là. »", REFUSE),
		R("accueil", "pareil", "« Vous attendez toujours ? »",
			"« Comme d'habitude. » Il écoute, la tête penchée. « Un peu mieux. »", SUSPENDU),
	],
	# ═══ La pieuse ════════════════════════════════════════════════════════════════════════
	G.GREGOIRE: [
		R("accueil", "motif", "« Et vous, qu'attendez-vous de mon voyage ? »",
			"« Une phrase. » Il regarde les clés, au mur. « On m'en a transmis onze. Certaines nuits, je crois savoir ce que disait "
			"l'autre. Ces nuits-là, j'espère que vous ne la trouverez pas. »", {"passages": {"lieu": G.TRONE, "max": 0}}),
		R("accueil", "renom_sable", "« Que dit-on de moi ? »",
			"« Que quarante sénateurs ont ri en regardant couler votre sang. » Ce n'est pas contre vous. « On vous saluera. Méfiez-vous "
			"de ceux qui salueront les premiers. »", SABLE_SEUL),
		R("accueil", "renom_cire", "« Que dit-on de moi ? »",
			"« Que vous avez obtenu en quelques jours ce que les Crescentii demandent depuis des générations. » Il croise les mains. "
			"« On ne vous applaudira pas. On cherchera ce que cela a coûté, et à qui. »", CIRE_SEULE),
		R("accueil", "renom_deux", "« Que dit-on de moi ? »",
			"« Que vous avez l'acclamation et la signature. » Il réfléchit. « Il y a dans cette ville des familles qui n'ont ni l'une "
			"ni l'autre depuis un siècle. Ne dînez pas n'importe où. »", LES_DEUX),
		R("accueil", "retour_ouvert", "« Me revoici, par l'escalier. »",
			"Il a renvoyé tout le monde. « Alors ? » Vous parlez des marches, de la balance, d'un siège. Puis la chaleur vous monte à "
			"la gorge, et plus rien ne sort. Il attend, penché en avant. « On vous a posé une question, là-haut, dit-il enfin. Et vous "
			"n'y avez pas répondu. »", SUSPENDU, [
				S("issue_ouverte", "« On veut que je ferme une porte. J'ai dit : pas sans savoir. »",
					"« On peut leur dire cela ? » Il s'assied, lentement. « Je n'ai jamais rien demandé à la mienne. Je croyais que "
					"c'était cela, la garder. »"),
			]),
		R("accueil", "veilles_moins", "« Vous avez changé les veilles. »",
			"« J'ai retiré deux hommes de l'escalier. » Il cherche une raison, et on le voit en écarter plusieurs. « Othon m'a déjà "
			"demandé pourquoi. J'ai répondu que c'était un ordre. »", SCELLE),
		R("accueil", "veilles_plus", "« Vous avez changé les veilles. »",
			"« J'ai doublé celles de nuit. » Il regarde l'escalier, derrière vous. « Par prudence. » Il n'a pas l'air d'aimer ce mot. "
			"« C'est ce que j'ai fait écrire. »", REFUSE),
		R("accueil", "veilles_alternent", "« Vous avez changé les veilles. »",
			"« Une nuit double, une nuit simple. » Il s'en excuse presque. « Tant que vous n'aurez pas tranché, je ne sais pas contre "
			"quoi je garde. »", SUSPENDU),
		R("accueil", "heritier_scelle", "« Que direz-vous à votre successeur ? »",
			"« Mes onze phrases. » Il les compte sur l'accoudoir. À la dixième, son doigt reste levé. « Il y en a une que je "
			"préférerais ne pas lui donner. » Il ne bouge plus pendant un long moment. « Ah, dit le pape. C'est donc ainsi que cela "
			"se passe. »", SCELLE),
		R("accueil", "heritier_refuse", "« Que direz-vous à votre successeur ? »",
			"« Douze phrases. » Il ouvre un tiroir, y prend un feuillet plié, l'y remet. « J'ai écrit la dernière cette nuit. Ce n'est "
			"pas celle qui manque. C'est la mienne. »", REFUSE, [
				S("sienne", "« Que dit-elle ? »",
					"« Elle est pour lui. » Il pose la main à plat sur le tiroir. « Voilà que je m'y mets aussi. »"),
			]),
		R("accueil", "heritier_ouvert", "« Que direz-vous à votre successeur ? »",
			"« Onze phrases. Ou dix. Ou douze. » Il a presque un sourire. « Nous sommes deux, maintenant, à garder quelque chose en "
			"poche. »", SUSPENDU),
	],
	G.HILAIRE: [
		R("accueil", "accords", "« Ils s'étaient déjà mis d'accord, les deux maîtres ? »",
			"« Quatre fois qui comptent. » Il tire une liasse plus jaune que les autres. « Laquelle ? Je donne la date, et ce qui "
			"manque à la page. Le reste n'est pas de mon ressort. »", None, [
				S("accord_pantheon", "« La plus ancienne. »",
					"« Le Panthéon. L'hiver d'avant la grande Vague. Au premier gel, les familles ferment la porte aux Templiers. Aux "
					"amandiers, elles la rouvrent. » Il suit la ligne du doigt. « Il manque le nom des relèves qui étaient de l'autre "
					"côté. On a mis : “quelques-unes”. »"),
				S("accord_ange", "« Celle de ce château. »",
					"« Le printemps suivant. Une porte neuve, dans un tombeau que tenaient les Crescentii. Ils ont signé. » Il approche "
					"la page de la lampe. « La signature n'est pas de la même encre que le nom. Il manque quelqu'un pour le dire. »"),
				S("accord_arche", "« L'arche du grain. »",
					"« Une séance du Sénat. Il manque la date. » Il retourne la feuille : le dos est blanc. « La papauté a demandé copie. "
					"On lui a répondu qu'il n'y avait pas d'original. Elle a gardé la réponse. »"),
				S("accord_fontaine", "« La plus récente. »",
					"« La fontaine du Trastevere. Trente-huit ans. Voté des deux côtés, sans une rature. » Il tourne la page, puis une "
					"autre. « Il manque la fontaine. »"),
				S("avis", "« Et vous, qu'en pensez-vous ? »",
					"La plume reste au-dessus du papier. Une goutte tombe. « J'ai fait une tache », dit-il."),
			]),
		R("onze", "douzieme", "« Et la douzième ? »",
			"Il regarde vers la fenêtre, où le pape vous tourne le dos. Puis il sort une page très ancienne. Onze lignes. À la place "
			"de la dernière, on a gratté le parchemin jusqu'à voir le jour au travers. Il ne reste qu'un signe, au bout. « Mon maître "
			"disait qu'on ne gratte pas la ponctuation. Cela ferait croire qu'elle comptait. »\n\nUn point d'interrogation. Près de la "
			"fenêtre, personne ne bouge plus.", VU, vers="accueil"),
	],
	G.OTHON: [
		R("tombeau", "blocus", "« Pourquoi le pape l'a-t-il pris ? »",
			"« À cause d'un hiver. » Il ferme son registre. « On ne partait que par le Panthéon, à l'époque. Les familles voulaient "
			"leur mot à dire sur Saint-Pierre. Un matin de gel, elles ont fermé, avec nos relèves de l'autre côté. » Il se tait. « Au "
			"printemps, elles ont rouvert. Il en manquait. L'année d'après, on avait notre porte à nous. »", vers="accueil", suites=[
				S("carrieres", "« Et les Crescentii ? »",
					"« Les carrières sont à eux, les maçons aussi. Ils ont vendu la pierre qui les a mis dehors. » Il tapote le mur. « Ils "
					"disent que le château leur appartient toujours. Que nous, on est seulement posés dedans. »"),
			]),
		R("cachet", "mefiance", "« Vous vous méfiez de moi. »",
			"« On garde une porte depuis avant la ville. Et on va l'ouvrir à quelqu'un que l'Enfer a laissé repartir. » Il regarde "
			"encore vos bottes. « Quand on me rend un prisonnier sans rançon, moi, je le fouille. »", vers="accueil"),
		R("accueil", "renom_sable", "« On vous a parlé de moi ? »",
			"« On me demande si vous passez souvent. Des gamins, avec des bouts de palme. » Il rature une ligne. « J'ai répondu que "
			"c'était un château, pas une loge. »", SABLE_SEUL),
		R("accueil", "renom_cire", "« On vous a parlé de moi ? »",
			"« Les Frangipani ont envoyé demander qui vous étiez. Les Pierleoni, combien vous aviez payé. » Il tourne une page. « J'ai "
			"dit : bottes correctes. »", CIRE_SEULE),
		R("accueil", "renom_deux", "« On vous a parlé de moi ? »",
			"« J'ai dû vous ouvrir une page à part. » Il vous la montre. Elle est pleine. « D'habitude, je fais ça pour les morts. »", LES_DEUX),
		R("accueil", "releve_moins", "« La relève a changé. »",
			"« Deux hommes de moins sur l'escalier. J'ai demandé pourquoi. » Il souffle par le nez. « “C'est un ordre.” Je sais que "
			"c'est un ordre, c'est moi qui l'écris. »", SCELLE),
		R("accueil", "releve_plus", "« La relève a changé. »",
			"« Double garde, toutes les nuits. Par prudence. » Il compte sur ses doigts. « J'ai trente ans de prudence. On n'a jamais "
			"eu besoin d'être deux. »", REFUSE),
		R("accueil", "releve_alterne", "« La relève a changé. »",
			"« Double une nuit, simple la suivante. J'ai demandé la règle. » Il baisse la voix. « Il m'a dit qu'il la cherchait. »", SUSPENDU),
	],
	G.PETRONILLE: [
		R("accueil", "poste", "« Vous êtes ici depuis longtemps ? »",
			"« Quarante ans de basilique. Je suis la doyenne de la garde. Ça veut dire que les autres sont morts. » Elle montre "
			"l'autre rive d'un coup d'aiguille. « Marozia habite à mille pas. Elle a jamais descendu ces marches. Moi, je les ai "
			"jamais quittées. On se connaît très bien. »"),
		R("descendre", "quatre", "« Et les trois autres ? »",
			"« Un qui ne dort plus qu'assis. Une qui ne ment plus, et ça lui a coûté un mari et deux frères. » Elle compte ses mailles. "
			"« Et un qui est redescendu. »", vers="accueil", suites=[
				S("redescendu", "« On l'a forcé ? »",
					"« Il avait balayé chez lui, et laissé la clé au voisin. » Elle s'aperçoit qu'elle a perdu son rang, et le reprend au début."),
			]),
		R("accueil", "quatre_apres", "« Les quatre qui sont remontés avant moi ? »",
			"« Le premier, je vous l'ai dit : on a retrouvé sa femme. Un qui ne dort plus qu'assis. Une qui ne ment plus. Un qui est "
			"redescendu. » Elle vous regarde. « J'ai pas encore de phrase pour vous. Je suis pas pressée. »", VU),
		R("accueil", "mur_froid", "« Le mur rouge a changé. »",
			"« Il a refroidi. » Elle rentre les mains dans ses manches. « Trente ans que je m'y chauffais le dos, l'hiver. Je l'avais "
			"dit à personne. »", SCELLE),
		R("accueil", "mur_tiede", "« Le mur rouge a changé. »",
			"« Il tiédit, la nuit. Vers la quatrième heure. » Une maille, une autre. « Acca y pose la main. Elle croit que je la vois "
			"pas. »", REFUSE),
		R("accueil", "mur_hesite", "« Le mur rouge a changé. »",
			"« Froid hier, tiède ce matin. » Elle vous détaille. « On dirait quelqu'un qui se décide pas. »", SUSPENDU),
		R("accueil", "hommes", "« Le pape a changé vos hommes. »",
			"« Et il dit pas pourquoi. » Elle tire sur la laine. « Mon père, quand il changeait la serrure, il disait pas pourquoi non "
			"plus. On dormait mal quand même. »", VU),
	],
	G.ACCA: [
		R("accueil", "froid", "« L'enduit est froid. »",
			"« Il l'a toujours été. » Près de l'arbre, à hauteur de paume, une trace plus claire est toute récente. Acca remet son gant.", SCELLE),
		R("accueil", "tiede", "« L'enduit est tiède. »",
			"« C'est la lampe », dit-elle. La lampe est par terre, à dix pas.", REFUSE),
	],
	G.AELIS_ROME: [
		R("accueil", "pas_fini", "« Je n'ai pas fini, là-haut. »",
			"« Alors ne me racontez rien encore. » Elle referme son carnet sur son doigt. « Une moitié de récit, je la finirais toute "
			"seule, et je finis toujours trop vite. »", SUSPENDU),
	],
	# ═══ La pécheresse ════════════════════════════════════════════════════════════════════
	G.MAROZIA: [
		R("pourquoi", "premiere", "« Savoir, ou savoir la première ? »",
			"« Vous faites une différence ? » Elle range le stylet du côté de sa main. « Ce que je sais avant les autres, je peux "
			"choisir de le leur dire. Ce que je sais après, on me l'apprend. »", vers="accueil"),
		R("accueil", "colonna", "« Vous leur avez demandé, aux Colonna ? »",
			"« Ce matin. » Elle ne quitte pas sa tablette des yeux. « Ils ont dit oui avant la fin de la phrase. Onze ans, et trois "
			"vignobles. »"),
		R("accueil", "retour_ouvert", "« J'ai franchi la porte. »",
			"Elle a fait sortir Albéric. Vous commencez. Les marches, la balance, une voix. Puis votre gorge brûle, et vous vous "
			"taisez. Elle note l'endroit. « On attend quelque chose de vous, là-haut. » Elle souffle sur la cire. « Faites-les "
			"attendre. Je ne crois pas que cela leur soit déjà arrivé. »", SUSPENDU),
		R("accueil", "creuse", "« Vous avez creusé ? »",
			"Un plan de la basilique est cloué au mur, avec quatre aiguilles. « Une veuve, un homme assis, une femme trop franche, une "
			"maison fermée. J'ai fait demander à leurs proches où ils s'arrêtaient de parler. » Elle en plante une cinquième. C'est la "
			"vôtre. « Au même mot. »", VU, [
				S("quel_mot", "« Lequel ? »",
					"« Je ne l'ai pas. J'ai celui d'avant. » Elle regarde votre gorge. « C'est “nous”. »"),
			]),
	],
	G.ALBERIC: [
		R("accueil", "dame", "« Cette dame, debout, qui est-ce ? »",
			"« Une Colonna. Ils ne s'assoient pas. » Il parle sans remuer les lèvres. « Elle n'est pas venue pour la senatrix. Elle est "
			"venue voir qui a fait lever tant de mains sans demander la sienne. »", SABLE_SEUL),
		R("accueil", "saturnales", "« Il y a un bonnet d'affranchi, sous votre pile. »",
			"« Les Saturnales. » Il le couvre d'une tablette. « Sept jours où la senatrix me sert à table. Elle sert très bien. »", None, [
				S("huitieme", "« Et le huitième ? »",
					"Il aligne trois tablettes, qui l'étaient déjà. « Le huitième, elle m'a demandé ce que j'avais commandé, le troisième "
					"soir. J'avais ri, je crois. » Il ne dit pas ce qu'il avait commandé. « Depuis, je note tout. »"),
			]),
	],
	CHRESTE: [
		R("accueil", "saturnales", "« Aux Saturnales, c'est lui qui goûte ? »",
			"« Sept jours. » Elle a presque souri. « Il goûtait pour nous, à genoux, le bonnet de travers. Il fait bien les choses, "
			"quand il les fait. »", None, [
				S("huitieme", "« Et après ? »",
					"« Après, il y a le huitième jour. » Ses mains restent à plat. « On m'a demandé si j'avais aimé être servie. J'ai dit "
					"que je m'en souvenais plus. C'était la bonne réponse. »"),
			]),
	],
	G.SPICULUS: [
		R("accueil", "travers", "« On me regarde de travers, ici. »",
			"« C'est vous, la tablette ? » Il crache à côté de la cage. « Ici, on lève la main quand ça saigne. Vous, vous l'avez fait "
			"lever avec un stylet. » Il montre un homme à ceinture rouge, près de l'escalier. « Cencio. Les paris des Frangipani. Il "
			"avait misé que vous descendriez. »", CIRE_SEULE),
		R("accueil", "annonce", "« Vous n'annoncez plus pareil. »",
			"« Avant, je criais le nombre de morts. Ça les faisait asseoir. » Il essaie une clé. « Depuis que vous êtes sur "
			"l'escalier, je crie les noms. En entier. Ça les fait taire. C'est mauvais pour le vin. »", VU, [
				S("loges_payent", "« Et les loges ? »",
					"« Elles paient double, les jours où vous êtes sur l'affiche. Elles veulent voir si ça se voit. » Il ne dit pas quoi. "
					"« Moi, je leur dis que oui. »"),
			]),
	],
	CARPOPHORE: [
		R("soir", "menu", "« Qui choisit le menu ? »",
			"« Les loges. » Il se gratte le crâne avec la hampe. « On demande aux combattants ce qui leur ferait plaisir, et puis on "
			"commande ce que les loges ont envie de voir manger. L'an dernier, un gars voulait des œufs. On lui a servi un cygne. »", vers="accueil"),
	],
	TULLIA: [
		R("prix", "qui_achete", "« Qui les achète ? »",
			"« Deux sur trois, c'est les loges. Pour leurs cochers, leurs cuisinières. » Elle frotte un jeton. « Ils aiment bien que ça "
			"ait l'air plein de gens d'en bas. Ils les choisissent propres. »", vers="accueil"),
	],
	NONIA: [
		R("accueil", "jeton", "« Vous descendez, au Repas du sable ? »",
			"« Le jeton, c'est dix jours de farine. » Elle montre la rue. « On s'est cotisés. C'est le petit du tanneur qui a tiré la "
			"paille. Il veut voir un minotaure de près. »", {"event": {"id": "event:rome_repas_du_sable", "dans_jours": 10}}, [
				S("pain_du_sable", "« Qui fait le pain, pour ces tables-là ? »",
					"« Moi. » Elle frotte ses avant-bras. « Quarante miches. On me les paie après les jeux. L'an dernier, après les jeux, "
					"c'était au printemps. »"),
			]),
		R("accueil", "rumeur", "« On parle de moi, dans la rue ? »",
			"« On dit que vous rentrez de chez les morts, et que vous leur avez porté du pain. » Elle attend. « C'est pas vrai ? "
			"Dommage. J'aurais demandé lesquels. »", VU),
	],
	G.JUNIA: [
		R("accueil", "renom_sable", "« On me connaît, sur la butte ? »",
			"« Le vieux Colonna a demandé si c'était vous, sur le sable. Lui, il n'avait pas levé la main. » Elle jette du grain. "
			"« Personne ne la lui avait demandée. »", SABLE_SEUL),
		R("accueil", "renom_cire", "« On me connaît, sur la butte ? »",
			"« Les Colonna vous ont salué, de la terrasse. Ils ne saluent personne. » Elle se retourne. « Même les oies ont regardé. »", CIRE_SEULE),
		R("accueil", "renom_deux", "« On me connaît, sur la butte ? »",
			"« Tout le monde vous trouve bien. » Elle referme son sac de grain. « Mon arrière-grand-mère disait : qui plaît à toutes les "
			"oies ne dort plus. »", LES_DEUX),
		R("accueil", "rumeur", "« Vos oies me tournent le dos. »",
			"« C'est nouveau. » Elle en repousse une du pied. « En ville, on raconte que vous avez volé une plume à l'ange de bronze, et "
			"qu'il vous a laissé faire. » Elle regarde vos mains. « Moi, je le dis pas. Je regarde les oies. »", VU),
	],
	LIVILLA: [
		R("accueil", "pourquoi", "« Pourquoi cette ville est-elle ainsi ? »",
			"« Les vieux disent : l'argent. Les Templiers : l'oisiveté. Le mage de la rue des Potiers a une histoire de courants, sous "
			"les pavés. » Elle retourne le gobelet. « Et chacun vous montre la maison d'à côté. »"),
		R("accueil", "renom_sable", "« On parle de ma palme ? »",
			"« On vous imite, au fond, le soir. Avec un tabouret pour la manticore. » Elle essuie. « C'est le tabouret qui gagne, la "
			"plupart du temps. »", SABLE_SEUL),
		R("accueil", "renom_cire", "« On parle de ma tablette ? »",
			"« Tout bas. » Elle pose le gobelet sans bruit. « On dit que vous avez les mains propres. Ici, ce n'est pas un compliment. »", CIRE_SEULE),
		R("accueil", "renom_deux", "« On parle de moi ? »",
			"« Vous avez la moitié de la ville pour vous, et l'autre moitié aussi. » Elle vous ressert. « Mon grand-père disait : c'est "
			"le moment de payer son ardoise. »", LES_DEUX),
		R("accueil", "rumeur", "« Où croit-on que j'étais ? »",
			"« Chez le pape, chez Marozia, ou chez un démon. » Elle aligne trois gobelets. « La table du fond a ouvert les paris. Le "
			"démon est à deux contre un. »", VU),
		R("salle", "rumeur_barges", "« Les haleurs font une tête… »",
			"« Carbo, leur chef, s'est assis hier. Sur le quai aux grains, au milieu de la journée. » Ses oreilles se dressent. « Je "
			"l'avais jamais vu assis. »", {"quete_active": {"id": Q_BARGES, "attendu": False}, **fait(sauf=(Q_BARGES,))}),
		R("salle", "echo_barges_soutenir", "« Le fleuve s'est arrêté, un matin. »",
			"« On entendait les mouettes ! » Elle rit. « À midi, un client m'a demandé pourquoi sa soupe manquait de sel. Le sel était "
			"sur la barge. »", fait(issue(Q_BARGES, "soutenir"))),
		R("salle", "echo_barges_negocier", "« Un haleur a parlé à la Curie. »",
			"« Debout, mais dedans. » Elle lève un doigt. « On avait mis un tapis, à cause des bottes. Il s'est essuyé les pieds en "
			"entrant, et en sortant. »", fait(issue(Q_BARGES, "negocier"))),
		R("salle", "echo_barges_vendre", "« Les Pierleoni ont leur péage. »",
			"« Un cuivre de plus sur mon poisson. » Elle recompte la monnaie, plus lentement que d'habitude. « Quelqu'un a donné le "
			"jour. On finit toujours par savoir qui. »", fait(issue(Q_BARGES, "vendre"))),
	],
	JORDAN: [
		R("accueil", "porte", "« Et la porte de Saint-Pierre, elle vous intéresse ? »",
			"« Une porte, c'est un pont. » Il fait un nœud, pour l'exemple. « Onze qui descendent, quatre qui remontent. À un cuivre, "
			"ça ne pèse pas lourd. Mais le principe ! Qu'on nous donne d'abord Saint-Ange. Pour l'autre, nous serons raisonnables. »"),
		R("accueil", "quais", "« Le quai est à vous ? »",
			"« Le fleuve est à tout le monde. » Il désigne les poutres, les anneaux, les trappes. « Nous, nous n'avons que l'endroit où "
			"l'on s'arrête. »"),
	],
	SCIARRA: [
		R("accueil", "majorite", "« On dit que rien ne se vote sans vous. »",
			"« Nous n'avons jamais rien proposé. » Il lisse un pli du coussin. « Les autres comptent leurs voix. Puis ils se tournent "
			"vers cette place, et ils recomptent. »"),
		R("accueil", "terres", "« Marozia vous offre des terres ? »",
			"« Depuis onze ans. Nous en avons. Et les sources, jusqu'aux collines. » Il a l'air sincèrement perplexe. « Une phrase "
			"aurait suffi. Avec un point d'interrogation au bout. »"),
	],
	FAUSTA: [
		R("accueil", "sacs", "« Si vous posiez vos sacs, un matin ? »",
			"« Les cages. » Elle a répondu sans réfléchir, et elle réfléchit après. « Celles des jeux. Elles passent par ici, et "
			"personne d'autre veut les porter, ça mord. Un matin sans nous, y a pas de bêtes au Colisée. »", {"quete_active": {"id": Q_BARGES}}),
	],
	AURELIA: [
		R("accueil", "joug", "« Si vous posiez votre joug, un matin ? »",
			"« Ici, on aurait soif. On a l'habitude. » Elle regarde vers le Palatin. « Là-haut, leurs fontaines à vin, qui est-ce qui "
			"les tient fraîches ? » Elle n'avait jamais posé la question à voix haute.", {"quete_active": {"id": Q_BARGES}}),
	],
}
for _p in GREFFIERS_CURIE:
	REPLIQUES[_p] = [
		R("accueil", "familles", "« Que veulent les quatre familles ? »",
			"Il tire quatre rubans d'un tiroir. « Crescentii : les carrières, les maçons, et un château qu'on leur rendrait. Pierleoni : "
			"les quais, et un péage partout où l'on passe. Frangipani : les jeux, les paris, la première place. » Il pose le quatrième, "
			"tout seul. « Colonna : néant. J'écris cela depuis vingt ans. Et rien ne se vote quand ils toussent. »"),
	]


# ═══ Les trois archanges qu'on ne combat pas ════════════════════════════════════════════════
# {pid: (nom, portrait, description, accueil, [S(...)])}
ARCHANGES = {
	REMIEL: ("Rémiel", "remiel_paradis01.webp", "Un archange assis au bout d'un banc, une lanterne entre les pieds, l'oreille tendue.",
		"Un archange est assis au bout du premier banc, une lanterne entre les pieds. Il lève un doigt, attend, le baisse. "
		"« Excusez-moi. J'avais cru qu'on frappait. »", [
			S("qui", "« Qui attendez-vous ? »",
				"« Personne. Ce sont eux qui attendent. » Il montre la porte étroite, au fond. Elle n'a pas de poignée. « Ceux dont la "
				"cause n'est pas venue. Ils sont très bas, et très nombreux. »"),
			S("demandent", "« Que demandent-ils ? »",
				"« Toujours la même chose. “Jusqu'à quand ?” » Il remonte la mèche. « J'ai transmis. »", None, [
					S("repondu", "« Et que vous a-t-on répondu ? »",
						"Il regarde la flamme un moment. « Que c'était bien transmis. »"),
				]),
			S("porte", "« Elle s'ouvre, cette porte ? »",
				"« Pas d'ici. » La pierre est polie, à hauteur d'épaule, de ce côté-ci. Il suit votre regard. « C'est moi, dit-il. "
				"J'écoute s'ils sont encore là. »"),
			S("combat", "« Vous n'allez pas me combattre ? »",
				"« Vous êtes déjà sur mon banc. » C'est vrai. Vous n'aviez pas senti vos genoux plier. « Personne n'a annoncé votre venue. "
				"Ici, cela ne change rien. On n'y annonce personne. »"),
			S("vieillard", "« J'ai parlé à un vieillard, dans les Limbes. »",
				"« Comment va-t-il ? » Il l'a demandé trop vite. Il se reprend. « On me dit combien ils sont. On ne me dit jamais comment "
				"ils vont. »", {"passages": {"lieu": LIMBES, "min": 1}}),
			S("scelle", "« L'issue est fermée. »",
				"« J'ai entendu. » Il approche la lanterne de la porte. « Cette nuit-là, ils ont cessé de demander jusqu'à quand. Tous "
				"ensemble. » Il attend encore un peu. « Je préférais quand ils demandaient. »", SCELLE),
			S("refuse", "« J'ai laissé l'issue ouverte. »",
				"« Il en est passé un. » Il compte les bancs, comme s'il pouvait en manquer. « Je lui ai prêté la lanterne pour monter "
				"chez Raphaël. Je n'en avais pas le droit. Enfin, personne ne l'a écrit. »", REFUSE),
			S("suspendu", "« On me demande de fermer l'issue. »",
				"« Et vous avez demandé jusqu'à quand. » Un petit rire lui échappe, qui a l'air de l'étonner. « Vous aussi, alors. »", SUSPENDU),
		]),
	SARIEL: ("Sariel", "sariel_paradis01.webp", "Une archange aux poignets tachés d'encre, qui superpose deux feuilles à contre-jour.",
		"Une archange tient deux feuilles l'une sur l'autre, à la lumière. « Ne respirez pas. » Elle compte les lignes. « Respirez. »", [
			S("cherche", "« Que cherchez-vous ? »",
				"« Les fautes. » Elle pose les feuilles à égale distance du bord. « Une main se trompe d'une lettre, cela se voit. Un "
				"esprit se trompe, et il recopie très bien. »"),
			S("copies", "« Ces deux feuilles sont pareilles. »",
				"« À un mot près. Article neuf. L'une dit : “nulle issue”. L'autre : “nul recours”. » Elle les retourne. « Même main. Même "
				"encre. »", None, [
					S("laquelle", "« Laquelle est la bonne ? »",
						"« L'une des deux est une faute. » Elle hésite, et on voit que cela ne lui arrive pas. « J'ai demandé qu'on me "
						"corrige. J'attends. »"),
					S("envoyee", "« Laquelle a-t-on envoyée en bas ? »",
						"« Les deux. » Elle redresse une feuille d'un cheveu. « Pas le même siècle. »"),
				]),
			S("original", "« Où est l'original ? »",
				"« On recopie toujours la copie d'avant. C'est la règle. La première, il faut la demander à la galerie. » Elle regarde "
				"l'encre, à ses poignets. « La galerie dit qu'il faut me la demander. »"),
			S("pensees", "« Vous jugez les pensées ? »",
				"« Je les relis. » Son regard descend jusqu'à vos mains, et remonte. « La vôtre est écrite très serré. »"),
			S("eau", "« Que montre cette vitre ? »",
				"« De l'eau. Elle montre à l'envers. » Le cabinet s'y reflète, et vous dedans. « À l'endroit, on lit ce qu'on attend. »"),
			S("scelle", "« J'ai scellé l'issue. »",
				"« “Nulle issue.” Exécuté. » Elle trace une petite croix devant la première feuille. Sa plume s'arrête au-dessus de la "
				"seconde, et y reste.", SCELLE),
			S("refuse", "« J'ai refusé de sceller l'issue. »",
				"« Alors il reste deux feuilles. » Elle les remet sous la loupe, et ses épaules descendent un peu. « Une faute qu'on n'a "
				"pas exécutée, cela se corrige. »", REFUSE),
			S("suspendu", "« On attend de moi que je scelle l'issue. »",
				"« Vous avez lu avant de signer ? » C'est la première fois qu'elle vous regarde pour autre chose que vos fautes. « Asseyez-vous. "
				"Personne ne lit avant. »", SUSPENDU),
		]),
	RAGUEL: ("Raguël", "raguel_paradis01.webp", "Un archange en manteau de veilleur, qui marche et ne s'arrête pas.",
		"Un archange vient vers vous le long du parapet, du pas de quelqu'un qui n'arrive jamais. Il ne s'arrête pas. « Marchez avec moi. »", [
			S("garde", "« Contre quoi montez-vous la garde ? »",
				"« Pas contre dehors. » Les créneaux donnent sur les toits de la cité. « Il faut bien quelqu'un pour surveiller ceux qui "
				"surveillent. »"),
			S("releve", "« Qui vous relève ? »",
				"« On m'a dit de faire le tour. » Il marche. « On ne m'a pas dit combien de fois. »", None, [
					S("depuis", "« Depuis quand ? »",
						"Dans les dalles, le sillon vous arrive à la cheville. « Regardez où vous mettez les pieds », dit-il."),
				]),
			S("vus", "« Qu'avez-vous vu, chez les vôtres ? »",
				"« Raphaël raccommode la nuit. Uriel relit toujours la même page. Michel compte ses rayures. » Douze pas. « Et quand la "
				"Voix se tait, ils lèvent tous la tête. Ensemble. Puis ils se remettent à ce qu'ils faisaient. »"),
			S("tour", "« J'ai fait le tour des autres. »",
				"« Le tour. » Le mot lui plaît. « Rémiel aussi, sur son banc ? Il oublie de dire qu'il est là. » Il vous fait de la place, côté "
				"nuages.", {"passages": {"lieu": COPIES, "min": 1}, "enigme_resolue": {"id": E_LOI, "attendu": False}}),
			S("montagne", "« On entend quelque chose, en bas. »",
				"Il tend la lance vers un endroit plus sombre des nuages. « Une montagne. Elle respire par un trou. » Il écoute, sans "
				"ralentir. « Un trou, on veut toujours le boucher. J'ai connu des jarres sans trou. »"),
			S("scelle", "« On a bouché le trou. »",
				"« Je sais. Ça respire plus court. » Il a allongé le pas. « Avant, je l'entendais un tour sur deux. »", SCELLE),
			S("refuse", "« On m'a demandé de boucher ce trou. J'ai dit non. »",
				"« Il en sort un filet. Un peu chaque nuit. » Il change sa lance de main. « Un filet, je peux le surveiller. Un siècle ou deux. »", REFUSE),
			S("suspendu", "« On m'a demandé de boucher ce trou. J'y réfléchis. »",
				"« Réfléchissez en marchant », dit-il. Vous faites un tour entier. Il a l'air content de la compagnie.", SUSPENDU),
			S("apres_rapport", "« Vous avez repris votre ronde. »",
				"« Il faut bien. » Il marche moins vite. « Demandez à la Voix ce que dit sa première ligne. Nous, nous n'avons jamais "
				"demandé. Je surveille cela aussi. »", LOI_LUE),
		]),
}

# {lieu: (label, image, texte, tags, lieu relié, case dans le lieu relié, bouton aller, bouton retour, pnj)}
SALLES = {
	ATTENTE: ("La salle de l'attente", "salle_de_l_attente01.webp",
		"Des bancs de pierre creusés, à perte de vue, et personne dessus. Au sol, des traces de pas sans nombre vont toutes vers une "
		"porte étroite. Aucune n'en revient.", ["paradis", "interieur"], G.BALANCE, (2, 8),
		"Pousser jusqu'à la salle de l'attente", "Revenir à la balance", REMIEL),
	COPIES: ("Le cabinet des copies", "cabinet_des_copies01.webp",
		"Deux pupitres identiques se font face. Entre eux, des feuilles sèchent sur un cordon. Dans le mur, une vitre d'eau immobile "
		"reflète tout à l'envers.", ["paradis", "interieur"], G.REGISTRES, (29, 8),
		"Entrer dans le cabinet des copies", "Revenir dans la galerie", SARIEL),
	RONDE: ("Le chemin de ronde", "chemin_de_ronde_celeste01.webp",
		"Une muraille sans fin, au-dessus des nuages. Un seul pas, toujours le même, y a creusé un sillon. Les créneaux regardent "
		"vers l'intérieur.", ["paradis", "ciel"], G.ENVOI, (12, 7),
		"Prendre le chemin de ronde", "Redescendre aux marches de l'envoi", RAGUEL),
}


# ═══ Énigmes ════════════════════════════════════════════════════════════════════════════════
ENIGMES = {
	E_LOI: dict(nom="Ce que la cité ne dit pas", famille="deduction", lieu=RONDE,
		conditions=[{"passages": {"lieu": x, "min": 1}} for x in (ATTENTE, COPIES, RONDE)],
		texte="Raguël marche, et vous marchez à côté de lui. « Faites-moi votre rapport, dit-il. Pas ce qu'ils vous ont dit. Ce que "
			"cela donne, quand on met tout bout à bout. »",
		elements={"indices": [
			{"id": "tache", "label": "La tache de Raphaël", "fait": "Sa main a tremblé au septième article. En bas, on a recopié la tache avec le reste."},
			{"id": "milieu", "label": "Le début, selon Uriel", "fait": "La loi commence au milieu d'une phrase. Il l'a lue plus que personne. Il n'a jamais lu ce qui précède."},
			{"id": "mot", "label": "Les deux feuilles de Sariel", "fait": "Même main, même encre, un mot de différence. Elle a demandé qu'on la corrige. Elle attend."},
			{"id": "quand", "label": "La question de Rémiel", "fait": "« Jusqu'à quand ? » Il a transmis. On lui a répondu que c'était bien transmis."},
			{"id": "ronde", "label": "La ronde de Raguël", "fait": "On lui a dit de faire le tour. On ne lui a pas dit combien de fois."},
			{"id": "plateaux", "label": "Les plateaux contre le mur", "fait": "Trop nombreux, et neufs pour la plupart. On attendait plus de monde."},
		], "conclusions": [
			{"id": "faux", "label": "L'un d'eux a falsifié la loi, et les autres le couvrent."},
			{"id": "ordre", "label": "La loi est très ancienne. Le reste est affaire de patience."},
			{"id": "sans_nouvelles", "label": "Chacun copie, transmet ou garde. Aucun n'a de nouvelles de celui qui a dicté."},
		]},
		solution={"conclusion": "sans_nouvelles", "indices": ["milieu", "mot", "quand", "ronde"], "seuil": 3},
		reussite="Raguël s'arrête. Le silence de ses pas fait lever une aile, là-bas, puis une autre. « C'est ce que je vois d'ici, "
			"dit-il. Je n'avais personne à qui le rapporter. » Il regarde le haut de l'escalier, puis le sillon. Il reprend sa marche.",
		echec="« Faites un tour de plus », dit Raguël sans ralentir.",
		commentaires=[
			{"quand": "examen:quand", "qui": {"vocation": "pretre"}, "texte": "« “Bien transmis.” On m'a appris à répondre cela aux familles. »"},
			{"quand": "echec", "qui": {"vocation": "lettre"}, "texte": "« Cherchez moins qui ment. Cherchez qui a reçu une réponse. »"},
		]),
	E_RAPPORTS: dict(nom="Rien à signaler", famille="deduction", lieu=G.SAINT_ANGE,
		conditions=[{"quete_active": {"types": ["collect"], "cible": RAPPORT}}],
		texte="Marcia pose cinq rouleaux devant vous, et tourne la tête pendant que vous brisez les cachets. « Pourquoi ne les lit-on "
			"plus ? »",
		elements={"indices": [
			{"id": "premiere", "label": "La première ligne", "fait": "« Rien à signaler. » Les cinq commencent ainsi, à la même place."},
			{"id": "deuxieme", "label": "La deuxième ligne", "fait": "« … sinon que le banc du bas a changé de côté. » « … sinon que les chiens n'entrent plus. » Les cinq en ont une."},
			{"id": "cachets", "label": "Les cachets", "fait": "Intacts, sous quatre doigts de poussière. Le plus vieux a trente ans."},
			{"id": "registre", "label": "Le registre des entrées", "fait": "On y coche chaque rapport reçu. Un oubli coûte une semaine de solde. Aucune colonne ne dit ce qu'il contient."},
			{"id": "mains", "label": "Les écritures", "fait": "Cinq mains différentes, toutes appliquées. L'une a recommencé un mot pour qu'il soit lisible."},
		], "conclusions": [
			{"id": "dorment", "label": "Les veilleurs dorment, et signent quand même."},
			{"id": "cache", "label": "Quelqu'un cache ces rapports au pape."},
			{"id": "habitude", "label": "On veille toujours aussi bien. C'est d'écouter les veilleurs qu'on a perdu l'habitude."},
		]},
		solution={"conclusion": "habitude", "indices": ["deuxieme", "cachets", "registre", "mains"], "seuil": 3},
		reussite="Marcia relit les cinq deuxièmes lignes à la suite, comme une seule phrase. Elle les relit une fois de trop. « Ils ont "
			"tout écrit, dit-elle. Juste après “rien”. » Elle compte les rouleaux de la semaine. « Il en manque un. »",
		echec="« Ce n'est pas ce que disent les cinq. » Marcia les remet dans l'ordre.",
		commentaires=[
			{"quand": "examen:registre", "qui": {"vocation": "guerrier"}, "texte": "« J'ai connu une caserne comme ça. On comptait les lances. Personne ne regardait les pointes. »"},
		]),
	E_CORDE: dict(nom="Ce qui s'arrête", famille="association", lieu=RUELLE,
		conditions=[{"quete_active": {"types": ["collect"], "cible": CORDE}}],
		texte="Nonia déroule un bout de corde sur le rebord de la fenêtre. Carbo y a fait un nœud. « Un par métier. Mais je ne le fais "
			"pas faire pour rien. Si chacun s'arrête, qu'est-ce qui s'arrête ? »",
		elements={"gauche": [{"id": "haleurs", "texte": "Les haleurs."}, {"id": "boulangers", "texte": "Les boulangers."},
							 {"id": "porteuses", "texte": "Les porteuses d'eau."}, {"id": "portefaix", "texte": "Les portefaix du quai."}],
				  "droite": [{"id": "cages", "texte": "Les bêtes n'arrivent pas aux jeux."}, {"id": "vin", "texte": "Les fontaines à vin tiédissent, au Palatin."},
							 {"id": "marbre", "texte": "Le marbre des statues reste sur l'eau."}, {"id": "rebord", "texte": "On ouvre ses volets sur un rebord vide."}]},
		solution={"paires": {"haleurs": "marbre", "boulangers": "rebord", "porteuses": "vin", "portefaix": "cages"}, "seuil": 4},
		reussite="Nonia fait le deuxième nœud. La corde passe de porte en porte, et revient plus courte. « Quatre, dit-elle. On n'avait "
			"jamais compté. »",
		echec="« Vous parlez comme un inspecteur. » Nonia reprend la corde. « Allez leur demander. Fausta est au quai, Aurelia est là. »",
		commentaires=[
			{"quand": "echec", "qui": {"vocation": "voleur"}, "texte": "« Pas ce qui manquerait à la rue. Ce qui manquerait là-haut. »"},
		]),
}

OBJETS = {
	RAPPORT: ("Le rapport d'Acca", "📜", "Une feuille pliée en huit, jamais envoyée. Elle ne commence pas par « Rien à signaler ». La première ligne a été "
		"recommencée trois fois : « Le mur est tiède. J'ai laissé ma main dessus jusqu'à la relève. »"),
	CORDE: ("La corde à quatre nœuds", "🪢", "Un bout de cordage de halage, long comme le bras. Quatre nœuds, de quatre mains : un de batelier, un tout plat, un "
		"serré à blanc, un qui ressemble à une natte."),
	ORDRE_PAPE: ("L'ordre de lecture du pape", "✉️", "Quelques lignes de la main de Grégoire, sans sceau ni secrétaire, pour la scribe Marcia, au Château Saint-Ange."),
	ORDRE_DOYENNE: ("La consigne de Pétronille", "✉️", "Un carré de lin où les mots sont brodés à la laine grise. Pour la scribe Marcia, au Château Saint-Ange."),
	ORDRE_SENATRIX: ("L'offre de Marozia", "✉️", "Une tablette close, l'empreinte d'un anneau dans la cire. Pour la scribe Marcia, au Château Saint-Ange. Personne ne "
		"vous a dit de qui elle venait."),
	CORDON: ("Le cordon d'Aurelia", "🪢", "Le cordon d'un seau, avec un seul nœud au bout. Pour Carbo, au quai aux grains de Ripa : c'est un jour."),
	BAREME: ("Le barème des Pierleoni", "📜", "Un tarif à l'encre encore fraîche : un cuivre par barge. Pour le crieur Naso, à la Curie."),
	DEMANDE: ("La tablette de Sciarra", "✉️", "Une tablette bordée d'argent, écrite par un Colonna de sa propre main. Pour Carbo, au quai aux grains de Ripa."),
}
