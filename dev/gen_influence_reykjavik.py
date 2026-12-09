# Influence de Reykjavik — personnalités, intermédiaires, antichambres (demande du 08/12/2026), delta seul.
#
# Moteur : utils/influence.py (docs/conception_interactions_influence.md). Décisions de l'Auteur (08/12/2026) :
# DIX sièges, Auðr commandeure des Paladins, pègre = les proscrits des champs de lave passeurs d'une contrebande
# de cristaux jaunes, un portrait pour CHAQUE personnalité (sauf le chef de la pègre, jamais vu). Noms neufs,
# intermédiaires, offres : délégués à Claude, propositions dans la séance de Reykjavik.
#
#   Siège        Personnalité (pnj:*)             Intermédiaire                    Antichambre
#   Gouverneur   Þorkell máni (neuf)              Hallgerðr (neuve)                lieu NEUF la Halle d'Ingólfur
#   Althing      Snorri Sturluson (neuf)          Njáll (neuf)                     la Halle d'Ingólfur
#   Guilde       Hallveig Fródadóttir (relue)     Karli (relu)                     la Halle des Fumées, comptoir
#   Templiers    Gunnarr Hámundarson (neuf)       Þórdís Súrsdóttir (relue)        la commanderie
#   Paladins     Auðr (relue, commandeure)        Erpr (neuf)                      la Hallgrímskirkja
#   Architectes  Ari Þorgilsson (neuf)            Oddi (neuf)                      la Hallgrímskirkja
#   Marchands    Þorfinnr Karlsefni (neuf)        Bjarni Herjólfsson (neuf)        le Comptoir de l'Esja (après Tolman)
#   Hof          Þorgeirr (neuf)                  Steinvör (neuve)                 lieu NEUF le Hof des Sources
#   Ulfheðnar    Egill Skallagrímsson (neuf)      Arinbjörn (neuf)                 lieu NEUF la Salle des Ulfheðnar
#   Pègre        « le Fort » (neuf, jamais vu)    Glaumr (neuf)                    lieu NEUF les Grottes du Hraun (hors murs)
#
# Le conflit de la cité (fiche politique) : l'Hekla, la garder fermée ou y laisser descendre. Chaque intermédiaire
# en donne SA lecture (témoins qui varient), et les offres se disputent les mêmes biens (cristal jaune : Templiers
# contre pègre ; cairn : gouverneur contre Guilde).
# Portraits et images de lieu : dev/gen_images_influence_reykjavik.py. Le même fichier porte les quatre
# personnalités NEUVES de Lutècia avec leur portrait (dev/gen_influence_lutecia.IDENTITES) : un seul import.
# Cases des quatre portes : proposées (libres, aucune porte dans le 3×3), à recaler dans l'éditeur.
#
#   python dev/gen_influence_reykjavik.py [dump]  →  jsons/influence_reykjavik_a_importer.json

import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

from utils import influence  # noqa: E402
from utils import lint_dialogues  # noqa: E402


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


V = _charger("gen_vestiges_premier_passage")
IL = _charger("gen_influence_lutecia")
IM = _charger("gen_intermediaires_lutecia")
choix, noeud, sans_rev = V.choix, V.noeud, V.sans_rev
offre, kill, collect, visite, transport = IL.offre, IL.kill, IL.collect, IL.visite, IL.transport

SORTIE = os.path.join(RACINE, "jsons", "influence_reykjavik_a_importer.json")
REYKJAVIK = "lieu:reykjavik"
TROIS_JOURS = 3 * 24 * 3600
DEUX_JOURS = 2 * 24 * 3600
PARTIR = "« Je repasserai. »"

# Lieux neufs, et lieux relus où un intermédiaire est posté (pnj[0] inchangé : présence ajoutée à la FIN).
HALLE = "lieu:la_halle_d_ingolfur"
HOF = "lieu:le_hof_des_sources"
SALLE = "lieu:la_salle_des_ulfhednar"
HRAUN = "lieu:les_grottes_du_hraun"
COMPTOIR_GUILDE = "lieu:la_halle_des_fumees_comptoir"
COMMANDERIE = "lieu:commanderie_de_reykjavik"
TOUR = "lieu:hallgrimskirkja"
ESJA = "lieu:le_comptoir_de_l_esja"
RELUS = (TOUR, ESJA)
PORTE_DE_FER = "lieu:le_comptoir_de_la_porte_de_fer"   # le négociant du fort de l'Hekla (Auteur, 08/12)

# Cases des portes (valeur 1, aucune porte ni PNJ posé dans le 3×3) : au nord du cœur, près de la tour, à la
# porte de l'est, et dehors dans les champs de lave de l'est (Hallmundr en descend, (67, 31)).
POSITIONS = {HALLE: [43, 26], HOF: [52, 30], SALLE: [63, 33], HRAUN: [72, 33]}

# Personnalités.
GOUV = "pnj:thorkell_mani"
LOI = "pnj:snorri_sturluson"
GUILDE = "pnj:hallveig_frodadottir"     # relue
TEMPLIERS = "pnj:gunnarr_hamundarson"
PALADINS = "pnj:audr_de_hallgrimskirkja"  # relue : devient commandeure
ARCHITECTES = "pnj:ari_thorgilsson"
MARCHANDS = "pnj:thorfinnr_karlsefni"
HOF_PERSO = "pnj:thorgeirr_godi"
ULFHEDNAR = "pnj:egill_skallagrimsson"
PEGRE = "pnj:le_fort_du_hraun"
RELUES = (GUILDE, PALADINS)

# Intermédiaires.
HALLGERDR = "pnj:hallgerdr_de_la_halle"
NJALL = "pnj:njall_le_conseiller"
KARLI = "pnj:karli_de_la_baie"          # relu
THORDIS = "pnj:thordis_sursdottir"      # relue
ERPR = "pnj:erpr_chancelier"
ODDI = "pnj:oddi_des_etoiles"
BJARNI = "pnj:bjarni_herjolfsson"
STEINVOR = "pnj:steinvor_gydja"
ARINBJORN = "pnj:arinbjorn_ulfhedinn"
GLAUMR = "pnj:glaumr_du_hraun"

PORTRAITS = {
	GOUV: "gouverneur_nain_m_reykjavik01.webp",
	LOI: "diseur_de_loi_hobbit_m_reykjavik01.webp",
	TEMPLIERS: "commandeur_humain_m_hallgrimskirkja01.webp",
	ARCHITECTES: "architecte_elfe_m_reykjavik01.webp",
	MARCHANDS: "grand_marchand_hobbit_m_reykjavik01.webp",
	HOF_PERSO: "godi_ogre_m_reykjavik01.webp",
	ULFHEDNAR: "chef_ulfhednar_ogre_m_reykjavik01.webp",
	HALLGERDR: "intendante_humaine_f_halle_d_ingolfur01.webp",
	NJALL: "conseiller_de_loi_nain_m_reykjavik01.webp",
	ERPR: "chancelier_hobbit_m_hallgrimskirkja01.webp",
	ODDI: "greffier_humain_m_hallgrimskirkja01.webp",
	BJARNI: "facteur_ogre_m_comptoir_de_l_esja01.webp",
	STEINVOR: "gydja_elfe_f_hof_des_sources01.webp",
	ARINBJORN: "ulfhedinn_elfe_m_reykjavik01.webp",
	GLAUMR: "receleur_hobbit_m_grottes_du_hraun01.webp",
}
IMAGES_LIEUX = {
	HALLE: ["halle_d_ingolfur_reykjavik01.webp"],
	HOF: ["hof_des_sources_reykjavik01.webp"],
	SALLE: ["salle_des_ulfhednar_reykjavik01.webp"],
	HRAUN: ["grottes_du_hraun_reykjavik01.webp", "grottes_du_hraun_reykjavik02.webp"],
}

# Quêtes réelles de l'île, lues comme MÉMOIRE des PNJ : une réplique qui suppose un acte passé se conditionne sur lui.
Q_CAIRN = "quete:l_offrande_du_cairn"
Q_LANCE = "quete:epreuve_lance_reykjavik"
Q_MALEBRANCHE = "quete:chasse_au_malebranche"
Q_GUDRIDR = "quete:gudridr_la_chanteuse"
Q_REMONTE = "quete:ce_qui_remonte"
Q_DESCENTE = "quete:la_descente_de_l_hekla"
Q_DEMON = "quete:le_demon_qui_ment"
QUETES_CITEES = (Q_CAIRN, Q_LANCE, Q_MALEBRANCHE, Q_GUDRIDR, Q_REMONTE, Q_DESCENTE, Q_DEMON)


def _faite(quete):
	return {"quete_reussie": {"id": quete}}


def _retour(texte, *autres):
	return noeud(texte, *autres, choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin"))


def _pnj(id_, nom, race, vocation, description, noeuds=None):
	doc = {"_id": id_, "type": "pnj", "nom": nom, "race": race, "vocation": vocation,
		   "portrait": PORTRAITS[id_], "description": description}
	if noeuds:
		doc["dialogue"] = {"noeud_depart": "accueil", "noeuds": noeuds}
	return doc


# ─── Les personnalités neuves : présentes dans AUCUN lieu (on passe par leur intermédiaire) ───

IDENTITES = {
	GOUV: ("Þorkell máni", "nain", None,
		   "Gouverneur de Reykjavik, élu par l'Althing. Un nain petit-fils d'Ingólfur, qui se tourne vers la baie et "
		   "laisse passer un long silence avant de trancher."),
	LOI: ("Snorri Sturluson", "hobbit", "lettre",
		  "Diseur de la loi : il la récite de mémoire devant l'Althing, un tiers à chaque session, debout sur un "
		  "rocher pour qu'on le voie. On lit son Edda jusqu'à Lutècia."),
	TEMPLIERS: ("Gunnarr Hámundarson", "humain", "templier",
				"Commandeur des Templiers de la Hallgrímskirkja, qui gardent l'arche vers Nidaros. Il ne l'a "
				"jamais franchie : « Elle est belle. Je n'ai besoin d'aucun autre pays. »"),
	ARCHITECTES: ("Ari Þorgilsson", "elfe", "lettre",
				  "Architecte en chef de Reykjavik, qu'on surnomme le savant : il tient l'arche vers Nidaros, le "
				  "portail altéré d'Akureyri, et le livre des premiers venus de l'île."),
	MARCHANDS: ("Þorfinnr Karlsefni", "hobbit", "marchand",
				"Il parle pour les grandes maisons du soufre et de la morue. Il a navigué plus à l'ouest que "
				"quiconque, et n'en raconte que les prix."),
	HOF_PERSO: ("Þorgeirr", "ogre", "chaman",
				"Goði du Hof des Sources, qui consacre l'Althing. Pour trancher une querelle qui coupait l'île en "
				"deux, il resta un jour et une nuit couché sous son manteau, sans dire un mot."),
	ULFHEDNAR: ("Egill Skallagrímsson", "ogre", "forestier",
				"Chef des Ulfheðnar qui chassent pour la cité, petit-fils de Kveldúlfr d'Akureyri. Il compose des "
				"vers sur chaque bête qu'il abat."),
	PEGRE: ("Le Fort", None, None,
			"Le chef des proscrits des champs de lave. Personne ne l'a vu ; on lui donne le nom d'un proscrit "
			"d'autrefois, qui tint dix-neuf hivers hors la loi."),
}

# (personnalité, siège, antichambre, intermédiaire, réplique, réponse, offres)
PERSONNALITES = [
	(GOUV, "Gouverneur de Reykjavik", HALLE, HALLGERDR,
	 "« Le gouverneur aurait-il une affaire à confier ? »",
	 "Elle ne lève pas les yeux du feu. « Le gouverneur écoute. Il attend. » Elle remet une bûche, la regarde "
	 "prendre. « Quand il saura ce qu'il veut, il faudra que quelqu'un l'ait déjà fait. Ce pourrait être vous. »",
	 [offre("trolls_de_la_lande", "Les trolls de la lande",
			"Deux trolls descendent la nuit jusqu'aux bergeries au pied des remparts. L'Althing en parlera à la "
			"prochaine session ; le gouverneur voudrait qu'il n'y ait plus rien à en dire.",
			"inconnu", kill("espece:troll", 2), {"respect": "+"}, {"xp": 220, "cuivre": 650}),
	  offre("la_porte_muree", "La porte murée",
			"La Vague a muré une arche à la porte du Nord. Le gouverneur a rêvé d'elle deux nuits de suite. Allez "
			"voir si elle tient toujours, et revenez dire ce que vous avez vu.",
			"inconnu", visite("lieu:porte_du_nord_de_reykjavik"), {"dependance": "+"}, {"xp": 60, "cuivre": 150}),
	  offre("ce_qu_on_porte_au_cairn", "Ce qu'on porte au cairn",
			"La maîtresse de la Halle envoie des ballots scellés au cairn du glacier, et ne dit pas pour qui. Le "
			"gouverneur voudrait savoir ce qui veille là-haut avant que la Guilde ne le lui apprenne.",
			"connu", visite("lieu:cairn_du_glacier"), {"confiance": "++"}, {"xp": 180, "cuivre": 400},
			perdant={"personnalite": GUILDE, "impacts": {"interet": "-"}})]),
	(LOI, "Althing", HALLE, NJALL,
	 "« Le diseur de la loi a-t-il besoin de quelqu'un ? »",
	 "Il passe la main sur son menton nu, comme on lisse une barbe absente. « Snorri récite la loi. Moi, je dis "
	 "comment s'en servir. » Il pose deux doigts sur la table, l'un après l'autre. « Il y a des choses que l'Althing "
	 "ne peut pas demander tout haut. On me les demande à moi. »",
	 [offre("velin_pour_la_loi", "Du vélin pour la loi",
			"La loi ne s'écrit pas, mais les sentences, si. Njáll manque de parchemin pour les jugements de "
			"l'été ; il ne veut pas de celui du scriptorium, qui sent la colle de poisson.",
			"inconnu", collect("item:Parchemin_vierge", 4), {"dependance": "+"}, {"xp": 100, "cuivre": 300}),
	  offre("un_temoin_a_akureyri", "Un témoin à Akureyri",
			"Le thing d'Akureyri doit envoyer un homme entendre la loi à l'Althing. Il n'est pas venu l'an passé. "
			"Allez jusque là-bas et faites savoir qu'on l'attend.",
			"inconnu", visite("lieu:akureyri"), {"confiance": "+"}, {"xp": 150, "cuivre": 350}),
	  offre("un_mort_qui_revient", "Un mort qui revient",
			"Un homme proscrit par l'Althing est mort dans la lande, et il revient. La loi l'a déjà jugé une fois : "
			"Snorri veut qu'on en finisse par le fer, avant que le goði ne réclame un rite.",
			"connu", kill("espece:draugr", 1), {"respect": "++"}, {"xp": 320, "cuivre": 900},
			perdant={"personnalite": HOF_PERSO, "impacts": {"interet": "-"}})]),
	(GUILDE, "Guilde des Aventuriers", COMPTOIR_GUILDE, KARLI,
	 "« La maîtresse a-t-elle des affaires hors du tableau ? »",
	 "Il essuie une corne à boire, la repose, regarde l'escalier qui monte au bureau. « Elle dit toujours qu'on "
	 "viendra me le demander. » Il ouvre un registre plus petit que l'autre, glissé sous le comptoir. « Elle le "
	 "savait avant moi, c'est tout. »",
	 [offre("wyverns_des_pistes", "Wyverns sur les pistes",
			"Deux wyverns tiennent la piste des contreforts et les chasseurs de la Halle font un détour d'une "
			"journée. La maîtresse veut qu'on rouvre le chemin court.",
			"inconnu", kill("espece:wyvern", 2), {"respect": "+"}, {"xp": 240, "cuivre": 700}),
	  offre("lichen_pour_les_blesses", "Du lichen pour les blessés",
			"Les blessés de la Halle boivent de la tisane de lichen faute de mieux. Karli en compte les tasses ; "
			"il en faut davantage.",
			"inconnu", collect("item:Lichen", 6), {"confiance": "+"}, {"xp": 90, "cuivre": 250}),
	  offre("le_dragnard_des_pistes", "Le dragnard des pistes",
			"Un dragnard rôde là où chassent les Ulfheðnar. Egill le veut pour une strophe ; la maîtresse le veut "
			"pour un contrat, et elle préfère que ce soit la Halle qui le rapporte.",
			"connu", kill("espece:dragnard", 1), {"dependance": "++"}, {"xp": 350, "cuivre": 950},
			perdant={"personnalite": ULFHEDNAR, "impacts": {"interet": "-"}})]),
	(TEMPLIERS, "Templiers de la Hallgrímskirkja", COMMANDERIE, THORDIS,
	 "« Le commandeur a-t-il besoin de quelqu'un ? »",
	 "Elle trempe sa plume, inscrit un chiffre, puis seulement vous regarde. « Le commandeur ne demande rien à "
	 "personne. Moi, je compte ce qui manque. » Elle tourne le registre d'un quart. « Il manque toujours "
	 "quelque chose. »",
	 [offre("harpies_de_la_tour", "Les harpies de la tour",
			"Des harpies tournent autour du clocher et plongent sur les toits de tourbe. Les veilleurs de la tour "
			"en ont compté trois ; Þórdís a noté le chiffre.",
			"inconnu", kill("espece:harpie", 3), {"respect": "+"}, {"xp": 200, "cuivre": 600}),
	  offre("morue_pour_le_fort", "De la morue pour le fort",
			"Six ballots de morue séchée pour le négociant de la cour, au fort de l'Hekla. La porte du fort ne "
			"s'ouvre qu'à qui sait déjà ce qu'il garde : n'acceptez que si on vous y laisse entrer.",
			"connu", transport(PORTE_DE_FER, [{"item": "item:Morue_sechee", "quantite": 6}], TROIS_JOURS),
			{"confiance": "++"}, {"xp": 260, "cuivre": 700}),
	  offre("un_eclat_sans_registre", "Un éclat sans registre",
			"Un cristal de mana jaune, de ceux qui circulent sans être passés par le registre. Rapporté ici, il "
			"retourne au compte de l'ordre ; dans le hraun, quelqu'un s'en apercevra.",
			"connu", collect("item:cristal_de_mana_jaune", 1), {"respect": "++", "dependance": "+"},
			{"xp": 300, "cuivre": 0}, perdant={"personnalite": PEGRE, "impacts": {"interet": "-"}})]),
	(PALADINS, "Paladins des voies de l'île", TOUR, ERPR,
	 "« La commandeure a-t-elle besoin de bras ? »",
	 "Il déroule une carte de l'île, si usée qu'on voit le jour à travers les plis. « Elle est sur la route du "
	 "sud. Elle y est presque toujours. » Il pose le doigt sur un relais, puis sur un autre. « Ceux-là tiennent. "
	 "Ceux-là, je ne sais plus. »",
	 [offre("loups_de_la_route_du_sud", "Les loups de la route du sud",
			"Les loups suivent les charrettes de morue qui descendent vers le volcan. Les charretiers ne s'arrêtent "
			"plus pour dormir.",
			"inconnu", kill("espece:loup", 5), {"respect": "+"}, {"xp": 160, "cuivre": 450}),
	  offre("remedes_pour_les_relais", "Des remèdes pour les relais",
			"Les relais de la route du sud n'ont plus un remède dans leurs coffres. Erpr tient la liste ; elle "
			"commence par le gué de la Þjórsá.",
			"inconnu", collect("item:remede", 3), {"confiance": "+"}, {"xp": 110, "cuivre": 300}),
	  offre("l_ours_blanc_du_gue", "L'ours blanc du gué",
			"Un ours blanc descendu des glaces a pris le gué pour territoire. La Halle a mis sa tête à prix ; la "
			"commandeure préfère qu'un paladin, ou un ami des paladins, s'en charge d'abord.",
			"connu", kill("espece:ours_polaire", 1), {"dette": "++"}, {"xp": 330, "cuivre": 900},
			perdant={"personnalite": GUILDE, "impacts": {"interet": "-"}})]),
	(ARCHITECTES, "Architectes de la Hallgrímskirkja", TOUR, ODDI,
	 "« L'Architecte en chef a-t-il besoin de quelqu'un ? »",
	 "Il note une hauteur d'ombre, ferme son carnet sur son pouce. « Ari a toujours besoin de quelqu'un. Il "
	 "mesure plus de choses qu'il n'a de mains. » Un regard vers l'arche. « Et certaines mesures se prennent loin "
	 "d'ici. »",
	 [offre("basalte_pour_le_gabarit", "Du basalte pour le gabarit",
			"Ari taille un gabarit de pierre pour vérifier l'assise de l'arche. Il veut du basalte des colonnes, "
			"pas celui des carrières du port.",
			"inconnu", collect("item:basalte", 4), {"dependance": "+"}, {"xp": 100, "cuivre": 300}),
	  offre("l_autre_bout_de_l_arche", "L'autre bout de l'arche",
			"Les passages instables de la forteresse-portail d'Akureyri sont scellés. Ari voudrait qu'on aille voir, "
			"de ce côté-là, si les sceaux tiennent.",
			"inconnu", visite("lieu:forteresse_portail_d_akureyri"), {"respect": "+"}, {"xp": 150, "cuivre": 350}),
	  offre("l_obsidienne_du_volcan", "L'obsidienne du volcan",
			"De l'obsidienne ramassée sur les flancs du volcan, pour les mesures de l'atelier. Les Templiers "
			"n'aiment pas qu'on gratte près de leur montagne ; Ari dit que ses mesures ne regardent qu'elles.",
			"connu", collect("item:obsidienne", 3), {"respect": "++"}, {"xp": 280, "cuivre": 700},
			perdant={"personnalite": TEMPLIERS, "impacts": {"interet": "-"}})]),
	(MARCHANDS, "Grandes maisons du soufre et de la morue", ESJA, BJARNI,
	 "« Karlsefni a-t-il une affaire pour moi ? »",
	 "Il compte à mi-voix des tonneaux sur une liste, s'interrompt à sept. « Karlsefni paie au poids. Il paie à "
	 "l'heure. » Il reprend à huit. « Et il oublie vite ceux qui reviennent plus légers qu'ils ne sont partis. »",
	 [offre("morue_pour_la_hanse", "De la morue pour la Hanse",
			"Quatre ballots de morue séchée pour la Maison de négoce de la Grève, à Lutècia. La Hanse de l'eau "
			"les attend avant le carême des marins ; Karlsefni tient à ce qu'ils arrivent avant ceux de Bruges.",
			"inconnu", transport("lieu:la_maison_de_negoce_de_la_greve",
								 [{"item": "item:Morue_sechee", "quantite": 4}], TROIS_JOURS),
			{"confiance": "+"}, {"xp": 200, "cuivre": 550}),
	  offre("soufre_avant_les_autres", "Du soufre avant les autres",
			"Le grand laboratoire rachète tout le soufre qui descend des solfatares. Karlsefni veut le sien avant "
			"que le prix ne monte.",
			"inconnu", collect("item:Soufre", 5), {"interet": "+"}, {"xp": 90, "cuivre": 300}),
	  offre("l_huile_de_l_hiver", "L'huile de l'hiver",
			"De l'huile de phoque, pour les lampes de l'hiver. Le gouverneur veut la taxer au port cette année ; "
			"Karlsefni veut la sienne en réserve avant que l'Althing ne vote.",
			"connu", collect("item:Huile_de_phoque", 4), {"dependance": "++"}, {"xp": 250, "cuivre": 650},
			perdant={"personnalite": GOUV, "impacts": {"interet": "-"}})]),
	(HOF_PERSO, "Hof des Sources", HOF, STEINVOR,
	 "« Le goði aurait-il besoin de quelqu'un ? »",
	 "Elle essuie le bol de bronze avec un pan de sa manche, longtemps. « Þorgeirr ne demande pas. Il se couche "
	 "sous son manteau, et quand il se relève, il sait. » Elle repose le bol. « Moi, je sais ce qu'il lui faudra "
	 "à son réveil. »",
	 [offre("hydromel_pour_le_blot", "De l'hydromel pour le blót",
			"Le blót d'avant l'Althing demande de l'hydromel des longues nuits. Le hof en a versé plus qu'il n'en "
			"a reçu cette année.",
			"inconnu", collect("item:Hydromel_des_longues_nuits", 2), {"confiance": "+"}, {"xp": 80, "cuivre": 250}),
	  offre("une_bete_pour_le_blot", "Une bête pour le blót",
			"Le blót demande un bœuf musqué, pris dans la lande et non acheté. Steinvör dit que les dieux "
			"reconnaissent une bête qui a couru.",
			"inconnu", kill("espece:boeufs_musques", 1), {"dependance": "+"}, {"xp": 140, "cuivre": 400}),
	  offre("ce_que_reve_le_gouverneur", "Ce que rêve le gouverneur",
			"Le gouverneur fait des rêves, et il ne les raconte pas au hof. Þorgeirr voudrait qu'on aille "
			"l'écouter à la Halle d'Ingólfur, et qu'on revienne dire ce qu'il a tu.",
			"connu", visite(HALLE), {"dette": "++"}, {"xp": 160, "cuivre": 350},
			perdant={"personnalite": GOUV, "impacts": {"interet": "-"}})]),
	(ULFHEDNAR, "Ulfheðnar de la cité", SALLE, ARINBJORN,
	 "« Egill a-t-il une bête pour moi ? »",
	 "Il cesse de racler la peau tendue sur le cadre. « Egill a toujours une bête. Il lui manque la strophe. » "
	 "Il essuie la lame sur sa cuisse. « Ramène-lui de quoi chanter, il se souviendra de ton nom dans les "
	 "vers. »",
	 [offre("le_petit_dragon_de_l_esja", "Le petit dragon de l'Esja",
			"Un petit dragon a pris un nid sur les pentes de l'Esja, au-dessus des pâturages. Egill a déjà la "
			"première moitié du poème.",
			"inconnu", kill("espece:petit_dragon", 1), {"respect": "+"}, {"xp": 260, "cuivre": 700}),
	  offre("griffons_des_contreforts", "Les griffons des contreforts",
			"Deux griffons enlèvent les agneaux des contreforts. Les bergers paient les Ulfheðnar en laine ; "
			"Arinbjörn voudrait les payer en griffons.",
			"inconnu", kill("espece:griffon", 2), {"confiance": "+"}, {"xp": 240, "cuivre": 650}),
	  offre("une_strophe_pour_un_demon", "Une strophe pour un démon",
			"Un Malebranche échappé du volcan se terre dans les cavités. Seuls les Templiers ont le droit d'y "
			"chasser ; Egill veut ce démon pour son poème, et il ne demande la permission à personne.",
			"connu", kill("espece:malebranche", 1), {"respect": "++"}, {"xp": 400, "cuivre": 1000},
			perdant={"personnalite": TEMPLIERS, "impacts": {"interet": "-"}})]),
	(PEGRE, "Proscrits du hraun", HRAUN, GLAUMR,
	 "« Il y aurait du travail, pour le Fort ? »",
	 "Il rit, jette un caillou dans le noir de la grotte et écoute où il tombe. « Le Fort, il parle pas aux gens "
	 "de la ville. Moi, je parle à tout le monde. » Il bâille. « C'est même ce qu'on me reproche. »",
	 [offre("un_paquet_pour_lutecia", "Un paquet pour Lutècia",
			"Un paquet cousu dans une peau de phoque, pas plus gros qu'un poing. À la Pesée juste de la Montagne, "
			"à Lutècia, quelqu'un l'attend et ne posera pas de questions. Vous non plus.",
			"inconnu", transport("lieu:la_pesee_juste_de_la_montagne",
								 [{"item": "item:relique", "quantite": 1}], DEUX_JOURS),
			{"confiance": "+"}, {"xp": 180, "cuivre": 600}),
	  offre("du_pain_pour_le_hraun", "Du pain pour le hraun",
			"Un proscrit n'a plus droit au toit ni au pain, et aucun marchand de la ville ne lui vend rien. Glaumr "
			"veut de la morue séchée pour les grottes, sans dire combien ils sont.",
			"inconnu", collect("item:Morue_sechee", 5), {"dette": "+"}, {"xp": 90, "cuivre": 250}),
	  offre("un_eclat_qui_n_existe_pas", "Un éclat qui n'existe pas",
			"Un cristal de mana jaune, que personne n'inscrira nulle part. Glaumr ne dit pas qui le paiera. "
			"L'intendante de la commanderie le saurait, si elle comptait celui-là.",
			"connu", collect("item:cristal_de_mana_jaune", 1), {"dette": "++"}, {"xp": 300, "cuivre": 1200},
			perdant={"personnalite": TEMPLIERS, "impacts": {"interet": "-"}})]),
]


# ─── Les intermédiaires neufs ───

def hallgerdr():
	return _pnj(HALLGERDR, "Hallgerðr", "humain", "lettre",
				"Intendante de la Halle d'Ingólfur, où siège le gouverneur. Une grande femme aux cheveux d'un blond "
				"de paille, si longs qu'elle les noue deux fois. Elle tient les clés de la halle, et le compte de "
				"ceux qu'on y laisse entrer.", {
		"accueil": noeud(
			"Une grande femme aux cheveux noués deux fois remue les braises du foyer long. Entre les deux piliers "
			"sculptés du haut-siège, le siège est vide. « Le gouverneur n'est pas là. Il est toujours un peu "
			"ailleurs, même quand il est là. »",
			choix("cairn", "« J'ai porté le ballot de la maîtresse au cairn. »", "cairn", condition=_faite(Q_CAIRN)),
			choix("piliers", "« Ces deux piliers ? »", "piliers"),
			choix("gouverneur", "« Comment est-il, le gouverneur ? »", "gouverneur"),
			choix("hekla", "« Et l'Hekla ? On en parle, ici ? »", "hekla"),
			choix("partir", PARTIR, "fin")),
		"cairn": _retour(
			"Elle repose le tisonnier. « On me l'a dit. » Elle regarde vers la porte comme si quelqu'un allait "
			"entrer. « Le gouverneur aussi a rêvé d'un cairn, cette nuit-là. Il ne m'a pas dit lequel. »"),
		"piliers": _retour(
			"« Ceux d'Ingólfur. » Elle pose la paume sur le bois noirci, là où les sculptures sont usées comme par "
			"des milliers de mains. « Il les a jetés à la mer et il a bâti où ils ont touché terre. On dit que ceux "
			"qui les ont retrouvés avaient rêvé d'eux. » Elle retire la main. « On dit beaucoup de choses. »"),
		"gouverneur": noeud(
			"« Patient. » Elle attise le feu. « Avant de trancher, il se tourne vers la baie et il attend. Les "
			"conseillers croient qu'il réfléchit. » Une étincelle saute sur la pierre, elle l'écrase du pied. « Moi, "
			"je crois qu'il écoute. »",
			choix("ecoute", "« Il écoute quoi ? »", "ecoute"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"ecoute": _retour(
			"Elle ne répond pas tout de suite. Dehors, le vent rabat la fumée des sources contre les volets. « Une "
			"fois, quelqu'un m'a demandé une mèche de mes cheveux. J'ai refusé. » Elle hausse les épaules. « Il "
			"faut savoir à qui l'on doit quelque chose. Lui aussi le sait, je crois. »"),
		"hekla": _retour(
			"« Ici, on parle d'un fort au sud où les Templiers montent des charrettes de morue. » Elle compte sur "
			"ses doigts. « On ne sait pas ce qu'il garde. On ne peut pas voter sur ce qu'on ne sait pas nommer. "
			"Alors l'Althing n'en parle pas. » Elle sourit à peine. « Le gouverneur, si. En dormant. »"),
	})


def njall():
	return _pnj(NJALL, "Njáll", "nain", "lettre",
				"Conseiller de loi, à la Halle d'Ingólfur. Un nain sans barbe, ce dont on se moque dans son dos ; "
				"on vient pourtant de toute l'île lui demander comment gagner un procès à l'Althing.", {
		"accueil": noeud(
			"Un nain au menton nu trie des bâtonnets gravés d'encoches sur une table, en petits tas qu'il déplace "
			"d'un doigt. « Vous venez pour un procès ? On vient toujours pour un procès. Ceux qui disent le "
			"contraire en préparent un. »",
			choix("barbe", "« On se moque de votre menton, à ce qu'on dit. »", "barbe"),
			choix("snorri", "« Le diseur de la loi, c'est vous ? »", "snorri"),
			choix("proscrits", "« Que deviennent ceux que l'Althing condamne ? »", "proscrits"),
			choix("hekla", "« La loi dit quelque chose de l'Hekla ? »", "hekla"),
			choix("partir", PARTIR, "fin")),
		"barbe": _retour(
			"Il ne cesse pas de trier. « Les fils de certaines maisons m'appellent le vieux sans barbe. » Un "
			"bâtonnet passe d'un tas à l'autre. « Leurs pères me paient pour plaider. Je ne leur ai jamais rendu "
			"la moquerie. Je la garde. On ne sait jamais quand elle servira. »"),
		"snorri": noeud(
			"« Non. Snorri dit la loi, de mémoire, un tiers à chaque été. » Il lève un bâtonnet. « Il ne s'est "
			"trompé qu'une fois, et on le lui rappelle encore. Moi, je dis comment s'en servir. C'est moins "
			"glorieux, et ça rapporte davantage. »",
			choix("fois", "« Trompé sur quoi, cette fois-là ? »", "fois"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"fois": _retour(
			"Njáll repose le bâtonnet très exactement là où il était. « Ça, il faut le demander à celui qui l'a "
			"interrompu. » Un temps. « Il est mort l'hiver suivant. D'un rhume. » Il ne sourit pas."),
		"proscrits": _retour(
			"« La proscription. » Il pousse un bâtonnet hors de tous les tas. « Plus de toit, plus de pain, plus "
			"de loi pour le protéger. Qui le tue ne doit rien à personne. » Il regarde le bâtonnet isolé. « La "
			"plupart meurent dans l'hiver. Certains vivent dans le hraun, à l'est. Et ceux-là, la loi ne sait plus "
			"où les compter. »"),
		"hekla": _retour(
			"« Rien. » Il rassemble les tas d'un revers de main. « Le fort est aux Templiers ; l'Althing n'y a pas "
			"de voix. Ce que la loi ne nomme pas, l'Althing ne peut ni l'ouvrir ni le fermer. » Il recommence à "
			"trier. « Le jour où quelqu'un voudra que la loi le nomme, il viendra me voir. Ils viennent tous me "
			"voir. »"),
	})


def erpr():
	return _pnj(ERPR, "Erpr", "hobbit", "paladin",
				"Chancelier de la commandeure des Paladins, à la Hallgrímskirkja. Un hobbit trapu en tunique "
				"blanche sur une veste de peau de mouton, qui tient les registres des relais pendant qu'Auðr est sur "
				"les routes.", {
		"accueil": noeud(
			"Un hobbit en tunique blanche, une veste de peau de mouton par-dessus, compte des fers à cheval dans "
			"une caisse et les range par taille. « La commandeure est sur la route du sud. Je tiens les registres. "
			"Et les fers, apparemment. »",
			choix("lance", "« Auðr m'a enseigné la Lance. »", "lance", condition=_faite(Q_LANCE)),
			choix("audr", "« On dit qu'Auðr porte le nom d'une fondatrice. »", "audr"),
			choix("templiers", "« Vous partagez la tour avec les Templiers ? »", "templiers"),
			choix("hekla", "« La route du sud mène au volcan ? »", "hekla"),
			choix("partir", PARTIR, "fin")),
		"lance": _retour(
			"Il pose le fer qu'il tenait. « Je sais. J'ai noté le jour. » Il ouvre le registre à une page où "
			"plusieurs noms ont été rayés, puis réécrits. « Elle en enseigne une par hiver, à peu près. Elle "
			"n'a jamais dit pourquoi celle-ci plutôt qu'une autre. »"),
		"audr": _retour(
			"« Elle ne dit ni oui ni non. » Il reprend un fer, le soupèse. « Mon arrière-grand-père a reçu sa terre "
			"d'une femme qui portait ce nom, et qui était venue par la mer. Il était son affranchi. » Il range le "
			"fer. « Je ne lui ai jamais demandé si c'était elle. On ne pose pas cette question à quelqu'un qui "
			"vous a donné une terre. »"),
		"templiers": noeud(
			"« La même tour, deux escaliers. » Il montre deux portes, l'une ouverte, l'autre close. « Eux gardent "
			"l'arche vers le monde. Nous, les routes de l'île. Le commandeur Gunnarr n'a jamais passé l'arche. La "
			"commandeure n'a jamais passé une nuit sous ce toit. » Il hausse les épaules. « Ça fait de bons "
			"voisins. »",
			choix("conseil", "« Et quand il faut décider quelque chose ensemble ? »", "conseil"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"conseil": _retour(
			"« Ça n'arrive pas. » Il referme la caisse de fers. « Les routes ne sont à personne. Ni à Reykjavik, ni "
			"à Akureyri. Quand la cité veut quelque chose de nous, elle demande. » Il tapote le registre. « Et elle "
			"attend la réponse plus longtemps qu'elle ne croit. »"),
		"hekla": _retour(
			"« Elle y mène les charrettes de morue, et elle en ramène les peaux. » Il suit du doigt un trait d'encre "
			"sur la carte, jusqu'à un relais cerclé deux fois. « Ce qu'il y a au fort ne nous regarde pas. Si "
			"quelque chose en sort un jour, c'est sur la route qu'on l'apprendra. » Il ne lève pas les yeux. « En "
			"premier. »"),
	})


def oddi():
	return _pnj(ODDI, "Oddi", "humain", "lettre",
				"Greffier de l'Architecte en chef, à la Hallgrímskirkja. Un humain maigre au cou tanné, qu'on "
				"appelle Oddi des étoiles : il compte les levers du soleil sur l'horizon depuis le haut de la tour, "
				"et ne se trompe jamais du jour.", {
		"accueil": noeud(
			"Un homme maigre est assis sous une meurtrière, un carnet sur les genoux. Il marque d'un trait de "
			"charbon l'endroit où l'ombre de la colonne touche le dallage, puis lève les yeux. « Vous tombez entre "
			"deux mesures. C'est le bon moment. »",
			choix("aelis", "« Aélis de Montfaucon attendait au bord du gouffre. »", "aelis",
				  condition=_faite(Q_DESCENTE)),
			choix("etoiles", "« Pourquoi « des étoiles » ? »", "etoiles"),
			choix("ari", "« Que fait l'Architecte en chef ? »", "ari"),
			choix("hekla", "« Les Architectes savent ce qu'il y a sous l'Hekla ? »", "hekla"),
			choix("partir", PARTIR, "fin")),
		"aelis": _retour(
			"Il ferme son carnet sur son pouce. « Elle est passée ici, au retour. Elle a recopié trois de mes "
			"tables, sans dire pourquoi. » Il rouvre le carnet. « J'ai l'impression qu'elle cherchait une "
			"différence, et qu'elle l'a trouvée. »"),
		"etoiles": _retour(
			"« Parce que je regarde le soleil, et qu'on ne dit pas « Oddi du soleil ». » Il montre une encoche sur "
			"le rebord de la meurtrière. « Le jour le plus long, l'ombre touche celle-ci. Je le dis aux bergers six "
			"semaines à l'avance. » Il hausse les épaules. « Ils me croient. L'arche, elle, ne m'a jamais demandé "
			"mon avis. »"),
		"ari": noeud(
			"« Il mesure. » Oddi désigne l'arche, qui jette sa lumière sous les voûtes. « L'arche vers Nidaros, "
			"celle d'Akureyri, celle que la Vague a murée à la porte du Nord. Et il écrit le livre des premiers "
			"venus de l'île, ceux qui ont suivi les piliers. » Un temps. « Il voudrait rouvrir la porte du Nord. "
			"Il ne le dit qu'à moi. »",
			choix("nord", "« Pourquoi la rouvrir ? »", "nord"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"nord": _retour(
			"« Pour qu'Akureyri ne dépende plus d'une seule porte. Ou pour savoir ce que la Vague a muré. » Il note "
			"une ombre. « Avec Ari, c'est souvent les deux. Il ne sait pas lequel des deux il veut davantage. »"),
		"hekla": _retour(
			"Il ne répond pas tout de suite. « On sait que personne ne l'a bâti. » Il referme le carnet. « Une "
			"porte qu'on a bâtie, on sait comment elle tient. Celle-là, personne ne sait la fermer, et Ari interdit "
			"qu'on bâtisse quoi que ce soit à proximité. » Il se lève. « Ce qu'il y a dessous, les Architectes "
			"de Lutècia le savent peut-être. Ici, on mesure la fumée. »"),
	})


def bjarni():
	return _pnj(BJARNI, "Bjarni Herjólfsson", "ogre", "marchand",
				"Facteur de Þorfinnr Karlsefni, au Comptoir de l'Esja. Un ogre de haute taille au teint rougi par le "
				"vent de mer, qui a vu de ses yeux des côtes que personne n'a foulées, et n'a jamais voulu y mettre "
				"pied.", {
		"accueil": noeud(
			"Un ogre au teint rougi par le vent compte des tonneaux à mi-voix, coche une liste, recommence. « Si "
			"c'est pour acheter, c'est le hobbit. Si c'est pour vendre, aussi. Moi, je compte ce que Karlsefni "
			"envoie au monde. »",
			choix("remonte", "« J'ai vu ce que la mer rejette à Akureyri. »", "remonte", condition=_faite(Q_REMONTE)),
			choix("ouest", "« On dit que vous avez vu des terres à l'ouest. »", "ouest"),
			choix("karlsefni", "« Qui est Karlsefni ? »", "karlsefni"),
			choix("hekla", "« Le fort de l'Hekla, c'est une affaire pour vous ? »", "hekla"),
			choix("partir", PARTIR, "fin")),
		"remonte": _retour(
			"Il pose la liste. « Bárðr t'a parlé, alors. » Il regarde vers le port, où un navire décharge. « Ce "
			"que la mer rejette, on ne le vend pas. Karlsefni a essayé une fois. » Il reprend la liste. « Le "
			"tonneau est revenu. Vide. »"),
		"ouest": _retour(
			"« Des côtes, des forêts, de la glace. » Il hausse ses larges épaules. « J'avais une cargaison à "
			"livrer et un père qui m'attendait. Je n'ai pas débarqué. » Il coche un tonneau. « On s'en moque "
			"encore. Ceux qui y sont allés après moi n'en sont pas tous revenus. Moi, j'ai livré. »"),
		"karlsefni": noeud(
			"« Celui qui achète le soufre aux solfatares et la morue aux séchoirs, et qui revend les deux au "
			"monde par la tour. » Il tapote la liste. « Il ne siège nulle part. Mais quand l'Althing vote une taxe "
			"sur le port, c'est lui qu'on va voir avant, pas après. »",
			choix("taxe", "« Il y a une taxe qui se prépare ? »", "taxe"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"taxe": _retour(
			"« Il y en a toujours une. » Il compte encore deux tonneaux. « Cette année, c'est l'huile de phoque. "
			"Le gouverneur la veut pour ses greniers de l'hiver, Karlsefni pour les siens. » Un trait sur la liste. "
			"« Celui qui aura rempli ses greniers le premier votera de bon cœur. »"),
		"hekla": _retour(
			"« Le fort mange de la morue. Beaucoup. » Il sourit pour la première fois. « Une porte qu'on garde "
			"fermée, ça se ravitaille tous les jours. Une porte ouverte, ça se vendrait. Ce qu'il en sort, à ce "
			"qu'on dit. » Il revient à sa liste. « Karlsefni n'a pas encore décidé lequel des deux il préfère. Il "
			"attend de voir qui paiera. »"),
	})


def steinvor():
	return _pnj(STEINVOR, "Steinvör", "elfe", "chaman",
				"Gyðja du Hof des Sources : elle sert les sacrifices auprès du goði Þorgeirr. Une elfe âgée aux "
				"tresses blanches serrées dans un fil rouge, un bol de bronze toujours à portée de main.", {
		"accueil": noeud(
			"Une elfe aux tresses blanches nouées de rouge essuie un bol de bronze devant l'autel de pierre. Le "
			"long du mur, des poteaux sculptés regardent la porte. « Entrez. Les dieux ne mordent pas. Pas ici. »",
			choix("chant", "« Guðríðr a chanté les varðlokur pour une völva. »", "chant",
				  condition=_faite(Q_GUDRIDR)),
			choix("dieux", "« Quels dieux habitent ici ? »", "dieux"),
			choix("manteau", "« On parle d'un goði resté sous son manteau. »", "manteau"),
			choix("hekla", "« Et l'Hekla, qu'en disent les dieux ? »", "hekla"),
			choix("partir", PARTIR, "fin")),
		"chant": _retour(
			"Le bol s'immobilise dans sa main. « Je l'ai entendue d'ici. Le vent a porté le chant jusqu'au hof. » "
			"Elle repose le bol. « Personne ne l'avait plus chanté depuis ma jeunesse. Les esprits sont venus. Ils "
			"ne viennent pas pour n'importe qui. »"),
		"dieux": _retour(
			"Elle désigne les poteaux un à un, sans les nommer. « Celui du tonnerre, celui de la moisson, celle "
			"qui choisit les morts. » Elle passe devant le dernier sans le montrer. « Et ceux qu'on ne nomme pas "
			"dans un hof, parce qu'ils étaient sur l'île avant qu'on y bâtisse. »"),
		"manteau": noeud(
			"« Þorgeirr. » Elle sourit. « L'Althing était coupé en deux. Chaque moitié voulait sa loi. Il s'est "
			"couché sous son manteau, un jour et une nuit, sans boire ni parler. Quand il s'est relevé, il a dit : "
			"« Une seule loi, ou plus de paix. » Personne n'a osé le contredire. »",
			choix("sous", "« Qu'a-t-il entendu, sous son manteau ? »", "sous"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"sous": _retour(
			"« Il dit : les dieux. » Elle reprend son bol. « D'autres disent qu'il dormait. Les élus de l'Althing "
			"font parfois les mêmes rêves avant de voter. Le gouverneur en fait aussi. » Elle frotte une tache sur le "
			"bronze. « Qui d'autre les enverrait, sinon les dieux ? »"),
		"hekla": _retour(
			"« Que la montagne n'aime pas qu'on regarde dedans. » Elle repose le bol sur l'autel. « Les Templiers "
			"gardent là-bas quelque chose qu'ils ne nomment pas. Les dieux, eux, n'enferment rien sous une "
			"montagne sans raison. » Elle se tait. « Ou alors ce ne sont pas les dieux qui l'y ont mis. Je ne sais "
			"pas ce qui me fait le plus peur. »"),
	})


def arinbjorn():
	return _pnj(ARINBJORN, "Arinbjörn", "elfe", "forestier",
				"Ulfheðinn, ami d'Egill Skallagrímsson, qui reçoit à la Salle des Ulfheðnar. Un elfe aux épaules "
				"couvertes d'une peau de loup dont la tête lui sert de capuchon ; il tend et racle les peaux des "
				"bêtes que rapportent les chasseurs.", {
		"accueil": noeud(
			"Un elfe à la peau de loup sur les épaules racle une peau tendue sur un cadre de bois. Aux poutres "
			"pendent des crânes de bêtes, chacun marqué d'une entaille. « Si tu viens pour Egill, il chasse. Si tu "
			"viens pour la viande, c'est le boucher. Si tu viens pour chasser, assieds-toi. »",
			choix("malebranche", "« J'ai abattu le démon des cavités. »", "malebranche",
				  condition=_faite(Q_MALEBRANCHE)),
			choix("peau", "« Pourquoi ces peaux de loup ? »", "peau"),
			choix("egill", "« Egill compose vraiment des vers ? »", "egill"),
			choix("hekla", "« Les Ulfheðnar chassent près du volcan ? »", "hekla"),
			choix("partir", PARTIR, "fin")),
		"malebranche": _retour(
			"Il pose le racloir. « Le commandeur du fort l'a dit à Egill. Egill a été de mauvaise humeur trois "
			"jours. » Il reprend le racloir. « Il en a fait une strophe quand même. Ton nom y est. Il rime mal, "
			"c'est sa façon de dire qu'il est jaloux. »"),
		"peau": _retour(
			"« On ne devient pas loup. » Il caresse le museau du capuchon. « On en prend la peau, et la peau nous "
			"apprend à ne pas lâcher une piste. » Il désigne une peau roussie accrochée à part. « Celle-là a brûlé "
			"avec son porteur dedans. On ne la porte plus. On ne la jette pas non plus. »"),
		"egill": noeud(
			"« Sur chaque bête. » Il montre les crânes du menton. « Une entaille par strophe. Ceux qui ont ri de "
			"sa tête une fois l'ont entendu chanter la leur. » Il sourit. « Il a fait un poème pour moi, quand je "
			"l'ai tiré d'un mauvais pas à Nidaros. Je ne le lui ai jamais demandé. Il me le récite chaque hiver. »",
			choix("nidaros", "« Un mauvais pas à Nidaros ? »", "nidaros"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"nidaros": _retour(
			"Le racloir s'arrête. « Une affaire de roi et d'insulte. » Il reprend son geste, plus lentement. « Il "
			"a passé une nuit à composer, pour sauver sa tête. Au matin, le poème était prêt. » Il souffle sur la "
			"peau. « Il dit que c'est la plus longue nuit de sa vie. Moi, je l'ai passée à garder la porte. »"),
		"hekla": _retour(
			"« Les Templiers nous le défendent. » Il hausse les épaules. « Mais les démons qui s'échappent ne "
			"lisent pas les défenses des Templiers. Ils descendent dans les cavités, et ce sont nos troupeaux qu'ils "
			"trouvent. » Il passe le pouce sur le fil du racloir. « Egill voudrait qu'on descende y voir. Une bête "
			"qu'on n'a pas chantée, pour lui, c'est une bête qui gagne. »"),
	})


def glaumr():
	return _pnj(GLAUMR, "Glaumr", "hobbit", "marchand",
				"Receleur des proscrits, aux Grottes du Hraun. Un hobbit maigre et bavard, au capuchon roussi, qui "
				"fait passer ce qui doit passer entre les champs de lave et la ville. On lui reproche de dormir "
				"quand il faudrait veiller.", {
		"accueil": noeud(
			"Assis à l'entrée d'une grotte de lave, un hobbit au capuchon roussi fait rôtir un poisson au bout d'un "
			"bâton. Il bâille, vous regarde, bâille encore. « Toi, tu viens de la ville. Ça se voit à tes bottes. "
			"Elles sont sèches. »",
			choix("demon", "« Un démon du volcan m'a menti, un jour. »", "demon", condition=_faite(Q_DEMON)),
			choix("fort", "« Qui commande ici ? »", "fort"),
			choix("proscrits", "« Pourquoi vivez-vous ici ? »", "proscrits"),
			choix("cristaux", "« On dit que des cristaux jaunes passent par ici. »", "cristaux"),
			choix("partir", "« Je ne fais que passer. »", "passer")),
		"demon": _retour(
			"Il retire le poisson du feu. « Ils mentent tous, ceux-là. » Il souffle dessus. « Un proscrit en a vu "
			"un, une nuit, au bord des cavités. Il lui a demandé pourquoi l'Althing l'avait chassé. Le démon lui a "
			"dit la vraie raison. » Il mord dans le poisson. « Le proscrit s'est jeté dans la lave le lendemain. »"),
		"fort": _retour(
			"« Le Fort. » Il dit le nom à mi-voix, comme on se brûle. « Personne ici ne l'a vu de près. On dit "
			"qu'il a tenu dix-neuf hivers, qu'il a tué un mort qui revenait, qu'il ne craint qu'une chose : le "
			"noir. » Il hausse les épaules. « Ça fait trois histoires. On ne sait pas laquelle est la sienne. Peut-"
			"être aucune. »"),
		"proscrits": noeud(
			"« Parce que la ville ne veut plus de nous. » Il retourne le poisson. « L'Althing a dit : plus de toit, "
			"plus de pain. Alors on a pris les grottes, et le pain, on le trouve. » Il regarde vers la ville, où "
			"monte la fumée des sources. « Ils sont plus nombreux qu'on ne croit, ceux qui viennent ici la nuit. "
			"Des gens de la ville. Des gens bien. »",
			choix("qui", "« Qui, par exemple ? »", "qui"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"qui": _retour(
			"Il rit. « Si je te le disais, je ne vivrais pas jusqu'à l'été. Et toi non plus. » Il mange un morceau. "
			"« Demande au conseiller sans barbe, à la Halle. On dit qu'il compte les proscrits, lui. Il en a même "
			"défendu un, à ce qu'on raconte. Ou bien c'est une histoire qu'il a inventée pour qu'on le craigne. »"),
		"cristaux": _retour(
			"Il regarde à droite, à gauche, éclate de rire. « Des jaunes ? Ici ? » Il baisse la voix. « On dit que "
			"le fort en gratte plus que l'intendante n'en compte. Que certains éclats tombent des charrettes, sur "
			"la route du sud. » Il reprend son poisson. « Moi, j'en ai jamais vu un. Mais je connais trois "
			"proscrits qui jurent en avoir tenu. Pas un ne raconte la même chose. »"),
		"passer": noeud(
			"« C'est ce qu'ils disent tous. » Il bâille et retourne à son poisson.",
			choix("partir", PARTIR, "fin")),
	})


def _presence(id_, nom, description):
	return {"character": id_, "nom": nom, "portrait": PORTRAITS[id_], "probabilite": 1, "description": description}


P_HALLGERDR = _presence(HALLGERDR, "Hallgerðr", "Une grande femme aux cheveux noués deux fois, qui remue les braises du foyer long.")
P_NJALL = _presence(NJALL, "Njáll", "Un nain au menton nu qui trie des bâtonnets gravés sur une table, en petits tas.")
P_ERPR = _presence(ERPR, "Erpr", "Un hobbit en tunique blanche sur une peau de mouton, penché sur une caisse de fers à cheval.")
P_ODDI = _presence(ODDI, "Oddi", "Un homme maigre assis sous une meurtrière, qui marque au charbon l'ombre d'une colonne.")
P_BJARNI = _presence(BJARNI, "Bjarni Herjólfsson", "Un ogre au teint rougi par le vent, qui compte des tonneaux à mi-voix.")
P_STEINVOR = _presence(STEINVOR, "Steinvör", "Une elfe aux tresses blanches nouées de rouge, qui essuie un bol de bronze devant l'autel.")
P_ARINBJORN = _presence(ARINBJORN, "Arinbjörn", "Un elfe à la peau de loup sur les épaules, qui racle une peau tendue sur un cadre.")
P_GLAUMR = _presence(GLAUMR, "Glaumr", "Un hobbit au capuchon roussi, assis à l'entrée d'une grotte, qui fait rôtir un poisson.")


def _lieu(id_, label, categorie, presences, texte):
	images = IMAGES_LIEUX[id_]
	doc = {"_id": id_, "type": "lieu", "label": label, "image": images[0], "categorie": categorie,
		   "lieu_parent": REYKJAVIK, "texte": texte, "pnj": [dict(p) for p in presences]}
	if len(images) > 1:
		doc["images"] = list(images)
	return doc


def lieux_neufs():
	return [
		_lieu(HALLE, "La Halle d'Ingólfur", "hotel_de_ville", [P_HALLGERDR, P_NJALL],
			  "Une longue halle au toit de tourbe, où siège le gouverneur. Au bout du foyer long, deux piliers "
			  "sculptés encadrent le haut-siège : ceux qu'Ingólfur jeta à la mer, dit-on. L'hiver, c'est ici que "
			  "l'on prépare les procès de l'été."),
		_lieu(HOF, "Le Hof des Sources", "hof", [P_STEINVOR],
			  "Un temple de bois sombre au bord d'une source chaude. Des poteaux sculptés regardent la porte ; sur "
			  "l'autel de pierre, un anneau de fer et un bol de bronze. Avant chaque Althing, on y sacrifie aux "
			  "dieux."),
		_lieu(SALLE, "La Salle des Ulfheðnar", "salle_des_ulfhednar", [P_ARINBJORN],
			  "Une salle basse près de la porte de l'est, qui sent la fumée et le cuir. Aux poutres pendent les "
			  "crânes des bêtes abattues, chacun marqué d'une entaille ; sur les bancs, des peaux de loup attendent "
			  "leur porteur."),
		_lieu(HRAUN, "Les Grottes du Hraun", "grotte", [P_GLAUMR],
			  "Des tunnels de lave noire, à l'est des remparts, où l'eau gèle aux voûtes. Ceux que l'Althing a "
			  "proscrits y vivent, hors de toute loi. La nuit, des gens de la ville viennent y chercher ce qu'aucun "
			  "marchand ne vend."),
	]


def _lien(lieu):
	return {"_id": f"link:{lieu.split(':', 1)[1]}_to_reykjavik", "type": "connection",
			"nodes": [{"lieu": REYKJAVIK, "pos": list(POSITIONS[lieu])}, {"lieu": lieu, "pos": [0, 0]}],
			"metadata": {"type": None, "status": "ouvert"}}


def liens():
	out = []
	for lieu in (HALLE, HOF, SALLE, HRAUN):
		lien = _lien(lieu)
		lien["metadata"]["type"] = {HALLE: "hotel_de_ville", HOF: "hof", SALLE: "salle_des_ulfhednar",
									HRAUN: "grotte"}[lieu]
		out.append(lien)
	return out


def avec_presence(doc, presence):
	"""Présence ajoutée (ou remplacée) à la FIN de la liste du lieu relu : pnj[0] ne change pas."""
	doc["pnj"] = [p for p in doc.get("pnj") or [] if p.get("character") != presence["character"]] + [dict(presence)]
	return doc


def doc_personnalite(par_id, pid, siege, lieu, interm, offres):
	"""Doc PNJ relu (Hallveig, Auðr) ou neuf (présent dans aucun lieu) + son bloc `influence`."""
	existant = par_id.get(pid)
	if existant and existant.get("type") != "pnj":
		raise SystemExit(f"collision d'_id : {pid} existe déjà en base (type {existant.get('type')!r})")
	if existant:
		doc = sans_rev(existant)
	else:
		nom, race, vocation, description = IDENTITES[pid]
		doc = {"_id": pid, "type": "pnj", "nom": nom, "description": description}
		if race:
			doc["race"] = race
		if vocation:
			doc["vocation"] = vocation
		if pid in PORTRAITS:
			doc["portrait"] = PORTRAITS[pid]
	if pid == PALADINS:  # Auteur, 08/12 : Auðr devient la commandeure
		doc["description"] = ("Commandeure des Paladins de Reykjavik, à la Hallgrímskirkja : les voies terrestres de "
							  "l'Islande. Les Islandais lui prêtent le nom d'une fondatrice venue par la mer ; elle "
							  "ne dit ni oui ni non.")
	doc["influence"] = {"siege": siege, "cite": REYKJAVIK, "antichambre": lieu, "intermediaire": interm,
						"offres": offres}
	return doc


def intermediaires_neufs():
	return [hallgerdr(), njall(), erpr(), oddi(), bjarni(), steinvor(), arinbjorn(), glaumr()]


def generer(par_id):
	"""Tous les docs voulus (neufs ou relus), avant filtrage au delta. Refuse ce qui manque au dump."""
	manquants = [i for i in RELUS + RELUES + (REYKJAVIK, COMPTOIR_GUILDE, COMMANDERIE, KARLI, THORDIS, PORTE_DE_FER)
				 if i not in par_id]
	offres = IM.offres_ecrites(par_id)
	manquants += [q for q in QUETES_CITEES if q not in offres]
	if manquants:
		raise SystemExit("ERREUR : absents du dump : " + ", ".join(manquants))
	neufs = {d["_id"]: d for d in lieux_neufs() + intermediaires_neufs()}
	docs = list(neufs.values()) + liens()
	vus = dict(par_id, **neufs)
	for pid, siege, lieu, interm, replique, reponse, offres_ in PERSONNALITES:
		docs.append(doc_personnalite(par_id, pid, siege, lieu, interm, offres_))
		base = vus[interm] if interm in neufs else sans_rev(par_id[interm])
		avec = IL.pnj_avec_antichambre(base, pid, replique, reponse)
		if interm in neufs:
			neufs[interm].clear()
			neufs[interm].update(avec)
		else:
			docs.append(avec)
	docs.append(avec_presence(avec_presence(sans_rev(par_id[TOUR]), P_ERPR), P_ODDI))
	docs.append(avec_presence(sans_rev(par_id[ESJA]), P_BJARNI))
	docs += IL.personnalites_avec_portrait(par_id)
	return docs


def verifier(par_id, docs):
	"""Refuse ce qui casserait en jeu sans symptôme. `par_id` = le dump ; on contrôle le monde APRÈS import."""
	monde = dict(par_id, **{d["_id"]: d for d in docs})
	persos = [monde[p[0]] for p in PERSONNALITES]
	fautes = IL.verifier(monde, persos)
	fautes += V.controler(docs, par_id)
	for id_, nom in PORTRAITS.items():
		if not os.path.exists(os.path.join(RACINE, "templates", "resources", "pnj", nom)):
			fautes.append(f"{id_} : portrait absent ({nom})")
	for noms in IMAGES_LIEUX.values():
		for nom in noms:
			if not os.path.exists(os.path.join(RACINE, "templates", "resources", "towns", nom)):
				fautes.append(f"image de lieu absente ({nom})")
	cells = par_id[REYKJAVIK].get("cells") or []
	occupees = set()
	# Les liens de CE générateur, une fois importés, ne sont pas des portes « prises » : sans cette exclusion,
	# chaque porte heurtait la sienne dès la régénération suivante (régénération idempotente).
	propres = {d["_id"] for d in liens()}
	for d in par_id.values():
		if d.get("type") == "connection" and d["_id"] not in propres:
			occupees |= {tuple(n["pos"]) for n in d.get("nodes") or [] if n.get("lieu") == REYKJAVIK}
	for lieu, (x, y) in POSITIONS.items():
		if not (0 <= y < len(cells) and 0 <= x < len(cells[y])) or cells[y][x] != 1:
			fautes.append(f"{lieu} : case {(x, y)} hors grille ou non praticable")
		if any((x + dx, y + dy) in occupees for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
			fautes.append(f"{lieu} : une porte occupe déjà le 3×3 de {(x, y)}")
	for lieu in RELUS:
		avant = par_id[lieu].get("pnj") or []
		apres = monde[lieu].get("pnj") or []
		if avant and apres[0] != avant[0]:
			fautes.append(f"{lieu} : pnj[0] modifié")
	pnjs = [d for d in docs if d.get("type") == "pnj"]
	analyse = lint_dialogues.analyser({"docs": pnjs})
	fautes += [f"linter : {t}" for t in analyse.get("trouvailles", []) if t.get("niveau") == "erreur"]
	ids = [d["_id"] for d in docs]
	fautes += [f"doc écrit deux fois : {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
	return fautes


def delta(par_id, docs):
	return [d for d in docs if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d]


def main(argv):
	"""`--images-attendues` : le lot d'images n'est pas encore revenu ; leurs absences sont signalées, pas
	bloquantes (importer le fichier APRÈS les images, sinon portraits et lieux restent vides)."""
	sys.stdout.reconfigure(encoding="utf-8")
	attendues = "--images-attendues" in argv
	argv = [a for a in argv if a != "--images-attendues"]
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs = generer(par_id)
	fautes = verifier(par_id, docs)
	if attendues:
		manquantes = [f for f in fautes if "portrait absent" in f or "image de lieu absente" in f]
		fautes = [f for f in fautes if f not in manquantes]
		if manquantes:
			print(f"⚠️ {len(manquantes)} image(s) encore attendue(s) : dev/gen_images_influence_reykjavik.py avancer")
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
