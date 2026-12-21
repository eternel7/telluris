# Influence des personnalités à Mu (structure arbitrée par l'Auteur le 10/12/2026), delta seul.
#
# Conception : docs/conception_influence_mu.md. Moteur : utils/influence.py, dont trois champs lus à la lecture
# (Auteur, 10/12/2026, « petite extension ») : `opinions_depart` (accueil selon l'interlocuteur), `souvenirs`
# (mémoire de la trame : l'issue de Hemo, retenue par une récompense de relation `unique` sur les nœuds d'issue
# d'Ana — dev/gen_quetes_de_mu.RELATIONS_ISSUES) et `conditions` d'une offre (offres SENSIBLES après « Une
# confiance qui se mérite »). Arbitrages du 10/12/2026 : l'antichambre de la garde = les ouvrages de la
# périphérie (aucun lieu neuf) ; Hōne Parata reste dans le réseau ancien (gardé : Paladins joignables après la
# descente) ; Aria reçoit AUSSI au Siège d'Enmebulugga (gardé : Cristalliers joignables après la confiance), sous
# un doc propre (`pnj:aria_koputai_siege`, comme Ana ou Aélis par lieu) ; Koro Hapai, Hōhepa Tūranga et Aénor
# de Sully reçoivent les livraisons (réplique « livrer » ajoutée, rien d'autre ne change).
#
#   Siège          Personnalité (pnj:*)              Intermédiaire                     Antichambre
#   Dirigeant      le Ra-Mu (neuf, jamais vu)        Tūwhare Ihimaera (relu)           le Conseil et les Templiers
#   Templiers      Hemi Taurua (relu)                Tipene Kahurangi (neuf)           le Conseil et les Templiers
#   Paladins       Tamahae Rangiora (neuf)           Hōne Parata (neuf)                le réseau ancien
#   Architecte     Whetu Arapeta (neuf)              Rawiri Tane (relu)                l'Institut de Mu
#   Cristalliers   Rongo Matiu (relu)                Aria Kōpūtai (doc du Siège, neuf) le Siège d'Enmebulugga
#   Tangaroa       Te Rangi Huatahi (relu)           Kiri Tawhai (neuve)               le temple de Tangaroa
#   Garde          Matiu Horomona (neuf)             Rangi Waiora (relu)               les ouvrages de la périphérie
#   Passeurs       « le Courant » (neuf, jamais vu)  Pou « l'Écaille » (neuf)          le quai des pêcheurs
#
# Conflit commun : le sceau (Hemi veut sceller deux fois, l'Institut s'y oppose, le Ra-Mu arbitre, Tangaroa se
# tait) — chaque intermédiaire en a SA lecture, sans rien dire de ce que révèle la descente. Aucune offre ne
# rapporte de corail ; seule la faune de Mu (murène de bassin) sert aux battues ; aucune visite d'un lieu gardé.
# Pas encore (mécaniques absentes) : escorte, énigme, choix au rendu, affaires disputées à deux joueurs, milieux,
# Cristalliers pilotés par l'étape de Rongo, mémoire de la voie du combat d'Échidna (aucune condition de dialogue
# ne lit `combat_gagne`).
# Portraits : dev/gen_images_influence_mu.py (lot Gemini).
#
#   python dev/gen_influence_mu.py [dump] [--images-attendues]  →  jsons/influence_mu_a_importer.json

import copy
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
QM = _charger("gen_quetes_de_mu")
choix, noeud, sans_rev = V.choix, V.noeud, V.sans_rev
offre, kill, collect, visite, transport = IL.offre, IL.kill, IL.collect, IL.visite, IL.transport

SORTIE = os.path.join(RACINE, "jsons", "influence_mu_a_importer.json")
MU = "lieu:mu"
TROIS_JOURS = 3 * 24 * 3600
# Les offres d'entrée visent la murène de BASSIN, celle qu'on croise dans la cité (dev/gen_renfort_mu.py,
# Auteur 10/12) : la murène géante des donjons est passée au rang A, hors de portée d'une offre « inconnu ».
E_MURENE_BASSIN, I_MURENE_BASSIN = "espece:murene_de_bassin", "item:murene_de_bassin"
DEUX_JOURS = 2 * 24 * 3600
PARTIR = "« Je repasserai. »"

# Lieux (tous relus).
CONSEIL = "lieu:conseil_et_templiers_de_mu"
RESEAU = "lieu:reseau_ancien_de_mu"
INSTITUT = "lieu:institut_de_mu"
SIEGE = "lieu:siege_d_enmebulugga_de_mu"
TEMPLE = "lieu:temple_de_tangaroa_de_mu"
OUVRAGES = "lieu:ouvrages_de_la_peripherie"
QUAI = "lieu:quai_des_pecheurs_de_mu"
JARDINS = "lieu:jardins_de_la_paroi"
SOUFFLEUR = "lieu:atelier_du_souffleur_de_vasques"
ARTEFACTS = "lieu:atelier_d_artefacts_de_mu"
CARTES = "lieu:salle_des_cartes_de_mu"
MARCHE = "lieu:marche_du_dome"
NOTRE_DAME = "lieu:notre_dame_portail"
PESEE = "lieu:la_pesee_juste_de_la_montagne"   # négociant de Lutècia (destinataire seul)

# Personnalités.
RA_MU = "pnj:ra_mu"
HEMI = "pnj:hemi_taurua"                 # relu
TAMAHAE = "pnj:tamahae_rangiora"
WHETU = "pnj:whetu_arapeta"
RONGO = "pnj:rongo_matiu"                # relu
TE_RANGI = "pnj:te_rangi_huatahi"        # relu
MATIU = "pnj:matiu_horomona"
COURANT = "pnj:le_courant"
RELUES = (HEMI, RONGO, TE_RANGI)

# Intermédiaires.
TUWHARE = "pnj:tuwhare_ihimaera"         # relu
TIPENE = "pnj:tipene_kahurangi"
HONE = "pnj:hone_parata"
RAWIRI = "pnj:rawiri_tane"               # relu
ARIA = "pnj:aria_koputai"                # relue : son doc du marché ne change pas
ARIA_SIEGE = "pnj:aria_koputai_siege"    # neuve : Aria au Siège (un doc par lieu)
KIRI = "pnj:kiri_tawhai"
RANGI = "pnj:rangi_waiora"               # relu
POU = "pnj:pou_l_ecaille"

# Destinataires des livraisons (relus) : une réplique « livrer » ajoutée.
KORO = "pnj:koro_hapai_souffleur"
HOHEPA = "pnj:hohepa_turanga"
AENOR = "pnj:aenor_de_sully"
ANA = "pnj:ana_hereheretue"

# Matiu : les deux tirages servent (Auteur, 10/12/2026), au sort par passage (utils/portraits_pnj.py) ; le 02,
# premier tirage, porte la clé à vanne sur l'épaule.
PORTRAITS = {
	TAMAHAE: "commandeur_humain_m_paladins_de_mu01.webp",
	WHETU: "architecte_en_chef_elfe_m_institut_de_mu01.webp",
	MATIU: "maitre_des_ouvrages_nain_m_lisiere_de_mu01.webp",
	TIPENE: "sergent_du_sceau_nain_m_conseil_de_mu01.webp",
	HONE: "chancelier_hobbit_m_reseau_ancien_de_mu01.webp",
	KIRI: "acolyte_humaine_f_temple_de_tangaroa01.webp",
	POU: "passeur_hobbit_m_quai_de_mu01.webp",
}
# Champ `portraits` (multiportrait) : posé aussi sur un doc déjà en base.
PORTRAITS_VARIANTES = {
	MATIU: ["maitre_des_ouvrages_nain_m_lisiere_de_mu01.webp", "maitre_des_ouvrages_nain_m_lisiere_de_mu02.webp"],
}

# Quêtes de la trame, lues comme MÉMOIRE (une réplique qui suppose un acte passé se conditionne sur lui).
Q_CONFIANCE = "quete:confiance_qui_se_merite"
Q_DESCENTE = "quete:la_descente_de_mu"
Q_PAROLE = "quete:la_mere_des_serpents"
Q_EAUX_TROUBLES = "quete:eaux_troubles_de_mu"
Q_SANS_POISSONS = "quete:eaux_sans_poissons"
QUETES_CITEES = (Q_CONFIANCE, Q_DESCENTE, Q_PAROLE, Q_EAUX_TROUBLES, Q_SANS_POISSONS)

# Offres SENSIBLES (fiche § 1) : après la confiance d'Ana, et à l'étape « connu » au moins.
SENSIBLE = [{"quete_reussie": Q_CONFIANCE}]

# Issue de Hemo : clés `unique` des récompenses de relation des nœuds d'issue d'Ana (une seule source).
MARQUES_HEMO = {i: QM.RELATIONS_ISSUES[(Q_CONFIANCE, i)]["unique"] for i in ("institut", "templiers", "reparer")}


def _faite(quete):
	return {"quete_reussie": {"id": quete}}


def _souvenir(issue, impacts):
	return {"conditions": [{"marque_dialogue": MARQUES_HEMO[issue]}], "impacts": impacts}


def _sensible(cle, titre, description, objectif, impacts, recompenses, perdant=None):
	o = offre(cle, titre, description, "connu", objectif, impacts, recompenses, perdant=perdant)
	o["conditions"] = [dict(c) for c in SENSIBLE]
	return o


def _perd(pid, impacts):
	return {"personnalite": pid, "impacts": impacts}


def _retour(texte, *autres):
	return noeud(texte, *autres, choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin"))


# ─── Personnalités ───

# Neuves : (nom, race, vocation, description) — présentes dans AUCUN lieu (on passe par l'intermédiaire).
IDENTITES = {
	RA_MU: ("Le Ra-Mu", None, None,
			"Celui qui tient l'équilibre entre les assemblées de Mu : lignées, temples, guildes, maîtres Architectes. "
			"Les assemblées le choisissent ; la surface en a fait un empereur. Il ne reçoit pas les étrangers, et "
			"l'on ne sait pas à quoi il ressemble."),
	TAMAHAE: ("Tamahae Rangiora", "humain", "paladin",
			  "Commandeur des Paladins de Mu, qui tiennent les galeries noyées entre les quartiers. Un homme des "
			  "tunnels, qui veut des passages ouverts, donc le sceau tel qu'il est."),
	WHETU: ("Whetu Arapeta", "elfe", "lettre",
			"Architecte en chef de l'Institut de Mu, très ancien ; Ana Hereheretue fut son élève. « Un geste qui ne "
			"se défait pas n'est pas de l'art. »"),
	MATIU: ("Matiu Horomona", "nain", "guerrier",
			"Maître des ouvrages de la lisière : grilles, sas et vannes contre la paroi de la bulle. Il veut des bras "
			"et des pièces, pas des débats."),
	COURANT: ("Le Courant", None, None,
			  "Le chef des passeurs de corail, qui font sortir de Mu ce que le Conseil n'y laisse pas sortir. Personne "
			  "ne l'a vu ; on dit que les acheteurs de Hemo étaient des siens."),
}

# (personnalité, siège, antichambre, intermédiaire, réplique, réponse, offres, opinions de départ, souvenirs)
PERSONNALITES = [
	(RA_MU, "Le Ra-Mu, arbitre des assemblées", CONSEIL, TUWHARE,
	 "« Le Ra-Mu aurait-il une affaire à confier ? »",
	 "Il ne répond pas tout de suite. Un groupe de Templiers descend l'escalier derrière lui, et il attend que le "
	 "bruit de leurs pas se soit éteint. « Le Ra-Mu n'a pas d'affaires. Il a des assemblées qui ne s'accordent "
	 "pas. » Il lisse un pli de sa robe grise. « Celui qui les aide à s'accorder n'est pas oublié. Celui qui les "
	 "divise non plus. »",
	 [offre("jetons_de_nacre", "Des jetons de nacre",
			"Les assemblées votent avec des jetons de nacre, et il en manque à chaque séance : on les garde en "
			"souvenir, on les perd, on en vole. Tūwhare en voudrait six de plus avant la prochaine.",
			"inconnu", collect("item:Nacre", 6), {"dependance": "+"}, {"xp": 180, "cuivre": 700}),
	  offre("ce_que_disent_les_jardiniers", "Ce que disent les jardiniers",
			"Depuis l'affaire du sas, les jardiniers de la paroi ne viennent plus aux assemblées. Le Conseil "
			"voudrait savoir s'ils boudent, ou s'ils ont peur. Allez aux jardins, et revenez le dire.",
			"inconnu", visite(JARDINS), {"confiance": "+"}, {"xp": 160, "cuivre": 500}),
	  offre("une_commande_au_sceau_du_conseil", "Une commande au sceau du Conseil",
			"Une commande de vasques, scellée au fil d'or du Conseil, pour l'atelier du souffleur. Depuis qu'on "
			"lui en a volé, Koro Hapai ne souffle plus rien sans un sceau qu'il connaît.",
			"inconnu", transport(SOUFFLEUR, [{"item": "item:Registre_scelle", "quantite": 1}], DEUX_JOURS),
			{"confiance": "+"}, {"xp": 200, "cuivre": 600}),
	  _sensible("compter_les_vasques", "Compter les vasques",
				"Les Cristalliers fondent plus de corail mort que les quotas d'Ihaka Pounamu ne leur en laissent, "
				"dit-on au Conseil. Chaque vasque qu'ils commandent est signée chez le souffleur. Allez voir combien "
				"ils en ont pris ce mois-ci.",
				visite(SOUFFLEUR), {"confiance": "++"}, {"xp": 360, "cuivre": 1000},
				perdant=_perd(RONGO, {"interet": "-"}))],
	 None, None),
	(HEMI, "Templiers de Mu", CONSEIL, TIPENE,
	 "« Le Templier du seuil a-t-il besoin de quelqu'un ? »",
	 "Tipene referme son carnet sur un doigt pour garder la page. « Hemi ne demande rien à personne, et surtout "
	 "pas à qui arrive avec l'architecte. » Il tapote le carnet. « Moi, je demande. J'ai plus de fissures que de "
	 "frères. »",
	 [offre("les_murenes_du_bassin", "Les murènes du bassin",
			"Des murènes de bassin remontent par les conduites jusqu'au bassin de marée, sous les pieds des "
			"Templiers. Tipene en a compté deux ; il voudrait n'en plus compter aucune.",
			"inconnu", kill(E_MURENE_BASSIN, 2), {"respect": "+"}, {"xp": 260, "cuivre": 800}),
	  offre("la_cloche_de_plongee", "La cloche de plongée",
			"La cloche de bronze du quai des pêcheurs a servi trois nuits de suite, et aucun pêcheur ne dit l'avoir "
			"descendue. Allez voir le quai, et dites à Tipene qui y traîne après la dernière barque.",
			"inconnu", visite(QUAI), {"dependance": "+"}, {"xp": 170, "cuivre": 500}),
	  _sensible("un_pli_pour_notre_dame", "Un pli pour Notre-Dame",
				"Un registre scellé de Hemi pour Aénor de Sully, la commanderesse des Templiers de Notre-Dame : "
				"elle seule garde, de l'autre côté, la même porte que lui. Le Conseil n'aime pas que ce qui se dit "
				"à Mu sorte de Mu, même par le portail.",
				transport(NOTRE_DAME, [{"item": "item:Registre_scelle", "quantite": 1}], TROIS_JOURS),
				{"confiance": "++"}, {"xp": 380, "cuivre": 1100}, perdant=_perd(RA_MU, {"interet": "-"})),
	  _sensible("du_corail_pour_les_fissures", "Du corail pour les fissures",
				"Tipene bouche les fissures du seuil avec du corail de récif broyé dans la chaux, comme on faisait "
				"autrefois. L'Institut l'a interdit : ce qu'on scelle ainsi ne se défait plus. Il en veut cinq "
				"branches.",
				collect("item:Corail", 5), {"respect": "++"}, {"xp": 340, "cuivre": 900},
				perdant=_perd(WHETU, {"interet": "-"}))],
	 None,
	 [_souvenir("institut", {"interet": "-"}), _souvenir("templiers", {"confiance": "++"}),
	  _souvenir("reparer", {"confiance": "-"})]),
	(TAMAHAE, "Paladins de Mu (les galeries)", RESEAU, HONE,
	 "« Le commandeur aurait-il besoin de quelqu'un ? »",
	 "Hōne s'incline un peu plus bas qu'il ne faudrait. « Le commandeur est dans les galeries. Il y est toujours. » "
	 "Il ouvre son registre à une page déjà préparée, la plume posée dessus. « Mais il m'a laissé de quoi occuper "
	 "quelqu'un de bien. Et je n'oublie jamais qui m'a rendu service. »",
	 [offre("les_murenes_des_galeries", "Les murènes des galeries",
			"Trois murènes ont pris une galerie noyée entre deux relais, et les Paladins font le tour par "
			"les ouvrages. Le commandeur voudrait reprendre le chemin court.",
			"inconnu", kill(E_MURENE_BASSIN, 3), {"respect": "+"}, {"xp": 300, "cuivre": 900}),
	  offre("une_peau_pour_les_relais", "Une peau pour les relais",
			"La peau d'une murène, tannée, bouche les fuites des portes de relais mieux que le cuir de la "
			"surface. Hōne en voudrait une carcasse entière ; le reste ira au boucher des Failles.",
			"inconnu", collect(I_MURENE_BASSIN, 1), {"dependance": "+"}, {"xp": 220, "cuivre": 700}),
	  _sensible("la_galerie_qu_on_veut_murer", "La galerie qu'on veut murer",
				"Les Templiers voudraient condamner les galeries qui passent trop près du sceau. Le commandeur "
				"voudrait savoir si l'ordre est déjà parvenu aux ouvrages de la périphérie : allez-y, et écoutez ce "
				"que disent les techniciens.",
				visite(OUVRAGES), {"dette": "++"}, {"xp": 340, "cuivre": 900},
				perdant=_perd(HEMI, {"interet": "-"}))],
	 None, None),
	(WHETU, "Architecte en chef de l'Institut", INSTITUT, RAWIRI,
	 "« L'Architecte en chef a-t-il besoin de quelqu'un ? »",
	 "Rawiri range un registre, le dérange aussitôt, soupire. « Maître Arapeta a toujours besoin de quelqu'un. Il "
	 "ne se souvient jamais de qui. » Il remonte ses lunettes de nacre. « Moi, je m'en souviens. Je note tout. "
	 "C'est mon défaut, d'après lui. »",
	 [offre("des_perles_pour_les_statuettes", "Des perles pour les statuettes",
			"Mere Tapuni restaure des statuettes de séance retrouvées dans les réserves de l'Institut. Il leur manque les yeux : "
			"des perles, quatre, bien rondes. Le maître veut qu'elles regardent de nouveau.",
			"inconnu", collect("item:perles", 4), {"respect": "+"}, {"xp": 190, "cuivre": 700}),
	  offre("les_deux_releves", "Les deux relevés",
			"À la salle des cartes, deux relevés sûrs d'un même quartier ne concordent plus. Le maître ne croit pas "
			"que les quartiers bougent. Il voudrait qu'on aille voir les cartes, et qu'on lui dise ce qu'on a vu, "
			"pas ce qu'on en pense.",
			"inconnu", visite(CARTES), {"dependance": "+"}, {"xp": 170, "cuivre": 500}),
	  _sensible("des_cales_qui_se_retirent", "Des cales qui se retirent",
				"Le maître fait porter à l'atelier d'artefacts un gabarit de nacre : on y taillera des cales qu'on "
				"pourra ôter sans rien briser. Les Templiers parlent de sceller deux fois ; lui veut qu'on puisse "
				"toujours revenir en arrière.",
				transport(ARTEFACTS, [{"item": "item:Nacre", "quantite": 4}], DEUX_JOURS),
				{"confiance": "++"}, {"xp": 360, "cuivre": 1000}, perdant=_perd(HEMI, {"interet": "-"}))],
	 {"interet": "+"},
	 [_souvenir("institut", {"confiance": "++"}), _souvenir("templiers", {"interet": "-"}),
	  _souvenir("reparer", {"respect": "+"})]),
	(RONGO, "Guilde des Cristalliers (Enmebulugga)", SIEGE, ARIA_SIEGE,
	 "« Maître Rongo aurait-il une commande pour moi ? »",
	 "Aria fait tourner un éclat sous sa loupe, longtemps, avant de le poser sur un velours noir. « Le maître ne "
	 "commande pas. Il remarque. » Elle ôte son monocle et l'essuie au revers de son gant. « Il a remarqué que "
	 "vous reveniez. C'est déjà une couleur. »",
	 [offre("du_corail_de_recif_pour_la_taille", "Du corail de récif pour la taille",
			"Les apprentis du Siège s'exercent sur du corail de récif avant de toucher au jaune : il casse de la "
			"même façon, et ne coûte rien quand on le manque. Aria en veut cinq branches.",
			"inconnu", collect("item:Corail", 5), {"dependance": "+"}, {"xp": 180, "cuivre": 600}),
	  offre("des_vasques_payees_en_perles", "Des vasques payées en perles",
			"Le Siège paie encore ses vasques en perles, comme avant les quotas, et Koro Hapai préfère les perles "
			"aux pièces de la surface. Portez-lui le paiement de trois vasques.",
			"inconnu", transport(SOUFFLEUR, [{"item": "item:perles", "quantite": 3}], DEUX_JOURS),
			{"interet": "+"}, {"xp": 200, "cuivre": 600}),
	  _sensible("un_jaune_que_personne_ne_compte", "Un jaune que personne ne compte",
				"Un cristal de mana jaune venu de la surface : le Conseil ne compte que ce qui sort de Mu, jamais ce "
				"qui y entre. Rapporté au Siège, il n'apparaîtra dans aucun quota.",
				collect("item:cristal_de_mana_jaune", 1), {"dette": "++"}, {"xp": 380, "cuivre": 8000},
				perdant=_perd(RA_MU, {"interet": "-"}))],
	 None,
	 [_souvenir("institut", {"interet": "-"}), _souvenir("templiers", {"crainte": "+"}),
	  _souvenir("reparer", {"dette": "++"})]),
	(TE_RANGI, "Temple de Tangaroa", TEMPLE, KIRI,
	 "« L'officiant aurait-il besoin de quelqu'un ? »",
	 "Kiri essuie ses mains mouillées sur sa jupe, deux fois, comme on se prépare à porter quelque chose de lourd. "
	 "« Il jette du sel et il dit des noms. Il ne demande jamais rien. » Elle regarde le bassin des offrandes. "
	 "« Alors c'est moi qui demande, pour lui. Le dieu ne répond pas, il faut bien que quelqu'un le fasse. »",
	 [offre("le_sel_des_morts", "Le sel des morts",
			"Chaque mort rendu à la mer reçoit une poignée de sel et son nom dit trois fois. Cette saison, il y a "
			"eu plus de noms que de sel. Kiri en voudrait dix sachets.",
			"inconnu", collect("item:Sel", 10), {"confiance": "+"}, {"xp": 150, "cuivre": 400}),
	  offre("la_murene_du_bassin_des_offrandes", "La murène du bassin des offrandes",
			"Une murène entre par la conduite du temple et se sert dans le bassin des offrandes, les "
			"premières prises comprises. Les pêcheurs n'osent plus rien y déposer.",
			"inconnu", kill(E_MURENE_BASSIN, 1), {"respect": "+"}, {"xp": 200, "cuivre": 600}),
	  _sensible("une_perle_pour_ceux_qu_on_n_a_pas_retrouves", "Une perle pour ceux qu'on n'a pas retrouvés",
				"Ceux que la mer n'a pas rendus reçoivent une perle, jetée dans le bassin des morts. Les Templiers "
				"ont interdit qu'on la jette : le bassin se vide vers des conduites qui passent trop près du sceau. "
				"L'officiant la jettera quand même, s'il en a deux.",
				collect("item:perles", 2), {"dette": "++"}, {"xp": 330, "cuivre": 900},
				perdant=_perd(HEMI, {"interet": "-"}))],
	 None, None),
	(MATIU, "Maître des ouvrages de la lisière", OUVRAGES, RANGI,
	 "« Le maître des ouvrages a du travail ? »",
	 "Rangi ne lève pas le nez de son plan. « Matiu a toujours du travail. Il n'a jamais assez de bras. » Il "
	 "pointe son crayon vers vous, puis vers une pile de grilles tordues. « Vous en avez deux. C'est un début. »",
	 [offre("les_murenes_des_conduites", "Les murènes des conduites",
			"Deux murènes remontent les conduites de la lisière et arrachent les grilles neuves aussi vite "
			"qu'on les pose. Matiu veut qu'on lui laisse le temps d'en poser une.",
			"inconnu", kill(E_MURENE_BASSIN, 2), {"respect": "+"}, {"xp": 260, "cuivre": 800}),
	  offre("deux_pieces_d_avance", "Deux pièces d'avance",
			"Les techniciens refusent de prêter leurs pièces de sas ; Matiu en veut deux d'avance, rangées aux "
			"ouvrages, pour le jour où un autre sas se coincera avec une équipe derrière.",
			"inconnu", collect("item:piece_de_sas", 2), {"dependance": "+"}, {"xp": 200, "cuivre": 1200}),
	  offre("un_joint_a_refaire", "Un joint à refaire",
			"Une pièce de sas au joint fendu, à porter à l'atelier d'artefacts : seul Hōhepa Tūranga sait refaire "
			"un joint qui tienne contre la paroi. Matiu la veut de retour avant la prochaine marée.",
			"inconnu", transport(ARTEFACTS, [{"item": "item:piece_de_sas", "quantite": 1}], DEUX_JOURS),
			{"confiance": "+"}, {"xp": 190, "cuivre": 500})],
	 {"crainte": "+"}, None),
	(COURANT, "Passeurs de corail", QUAI, POU,
	 "« Le Courant aurait-il du travail ? »",
	 "Pou rit sans bruit et retourne un poisson séché sur sa claie. « Le Courant ? Personne ne lui parle. On lui "
	 "fait passer des choses, c'est tout. » Il renifle le poisson, fronce le nez. « Moi, je parle. Mais pas à "
	 "n'importe qui, et pas pour rien. »",
	 [offre("une_peau_pour_les_caches", "Une peau pour les caches",
			"Les passeurs doublent leurs caches d'une peau de murène : elle ne pourrit pas, et son odeur couvre "
			"celle de ce qu'on y range. Pou veut une carcasse entière, et ne demande pas où vous l'avez "
			"prise.",
			"inconnu", collect(I_MURENE_BASSIN, 1), {"dette": "+"}, {"xp": 220, "cuivre": 800}),
	  offre("le_lot_sous_scelle", "Le lot sous scellé",
			"Le changeur du Conseil garde sous scellé un lot de corail mort saisi au quai. Pou voudrait savoir s'il "
			"y est encore, et qui vient le regarder. Allez au marché du Dôme, et ouvrez les yeux.",
			"inconnu", visite(MARCHE), {"dependance": "+"}, {"xp": 170, "cuivre": 500}),
	  _sensible("du_poisson_qui_sent_trop_peu", "Du poisson qui sent trop peu",
				"Trois morues séchées, cousues dans une toile, pour la Pesée juste de la Montagne, à Lutècia. "
				"Quelqu'un les y attend et ne posera pas de questions. Vous non plus. Le Conseil, lui, en poserait.",
				transport(PESEE, [{"item": "item:Morue_sechee", "quantite": 3}], TROIS_JOURS),
				{"confiance": "++"}, {"xp": 380, "cuivre": 1400}, perdant=_perd(RA_MU, {"interet": "-"}))],
	 {"crainte": "+"}, None),
]


# ─── Intermédiaires neufs ───

def _pnj(id_, nom, race, vocation, description, noeuds):
	return {"_id": id_, "type": "pnj", "nom": nom, "race": race, "vocation": vocation,
			"portrait": PORTRAITS[id_], "description": description,
			"dialogue": {"noeud_depart": "accueil", "noeuds": noeuds}}


def tipene():
	return _pnj(TIPENE, "Tipene Kahurangi", "nain", "paladin",
				"Sergent du sceau, chez les Templiers de Mu : un vieux nain qui compte les fissures du seuil et de la "
				"chambre basse. Pour lui, sceller deux fois va de soi.", {
		"accueil": noeud(
			"Au pied de l'escalier, un vieux nain en gris est assis sur la dernière marche, un carnet sur les genoux. "
			"Il passe le pouce sur une ligne de la pierre, compte à voix basse, note un chiffre. « Quarante-trois. "
			"Il y en avait quarante et une au dernier rāhui. »",
			choix("descente", "« J'ai vu ce qu'il y a sous la cité. »", "descente", condition=_faite(Q_DESCENTE)),
			choix("fissures", "« Quarante-trois quoi ? »", "fissures"),
			choix("hemi", "« Hemi Taurua est votre chef ? »", "hemi"),
			choix("sceau", "« Le sceau, on en parle beaucoup. »", "sceau"),
			choix("partir", PARTIR, "fin")),
		"fissures": _retour(
			"« Fissures. » Il montre la ligne sous son pouce, fine comme un cheveu. « Celle-là n'était pas là à la "
			"dernière marée. » Il referme le carnet. « Les Architectes disent que la pierre vit. Moi, je dis que la "
			"pierre bouge. Ça ne veut pas dire la même chose, et ça finit pareil. »"),
		"hemi": noeud(
			"« Il garde le seuil, je garde le reste. » Tipene se lève en s'appuyant au mur, une main sur les reins. "
			"« Il ne vous aime pas. Il n'aime personne qui arrive par le haut. » Un temps. « Moi non plus, au "
			"début. Ensuite, j'ai compté ce que les gens du haut avaient réparé, et ce qu'ils avaient cassé. »",
			choix("compte", "« Et le compte ? »", "compte"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"compte": _retour(
			"Il rouvre le carnet à la dernière page, la regarde, le referme sans vous la montrer. « Il n'est pas "
			"fini. »"),
		"sceau": _retour(
			"« Ce qui tient, on le renforce. Ce qui fend, on le double. » Il le dit comme on dit le nom d'un outil. "
			"« L'Institut parle d'art. Le Conseil parle d'attendre. » Il tapote la marche du talon. « Moi, je parle "
			"de fissures. Les fissures ne votent pas. »"),
		"descente": _retour(
			"Il pose le carnet. Pour la première fois, il ne compte rien. « Des pièces ôtées. Ôtées, pas tombées. » "
			"Il regarde l'escalier qui monte vers la salle des assemblées. « J'ai passé ma vie à compter ce que "
			"l'eau défait. Je n'avais jamais pensé à compter ce que défont les mains. »"),
	})


def hone():
	return _pnj(HONE, "Hōne Parata", "hobbit", "paladin",
				"Chancelier du commandeur des Paladins de Mu : il tient le registre des relais des galeries noyées. "
				"Obséquieux, il n'oublie jamais un service, ni rendu ni dû.", {
		"accueil": noeud(
			"Sur une dalle sèche entre deux bassins en gradins, un hobbit en tunique blanche a dressé une petite "
			"table, un registre ouvert, trois plumes taillées d'avance. Il se lève, s'incline. « Un visiteur ! "
			"Dans le réseau ! Asseyez-vous, je vous prie. Enfin, il n'y a pas de siège. Restez debout, c'est très "
			"bien aussi. »",
			choix("naga", "« J'ai vu des Naga dans les conduites, autrefois. »", "naga", condition=_faite(Q_EAUX_TROUBLES)),
			choix("registre", "« Que tenez-vous dans ce registre ? »", "registre"),
			choix("tamahae", "« Le commandeur, comment est-il ? »", "tamahae"),
			choix("sceau", "« Et le sceau, les Paladins en disent quoi ? »", "sceau"),
			choix("partir", PARTIR, "fin")),
		"naga": _retour(
			"Il feuillette, trouve une page, pose le doigt sur une ligne. « Les grilles de la lisière, la saison du "
			"rāhui. Votre nom est là. » Il tapote la ligne, deux fois. « Rangi ne l'a pas écrit, il n'écrit rien. Moi, si. Un "
			"service se note. Sinon, à quoi servirait-il ? »"),
		"registre": _retour(
			"« Les relais. Qui passe, qui ne revient pas, qui doit quoi à qui. » Il tourne une page couverte de "
			"petites colonnes serrées. « Les Paladins se battent. Moi, je me souviens. Vous seriez surpris de voir "
			"combien de gens préfèrent la seconde chose. »"),
		"tamahae": noeud(
			"« Un homme des tunnels. » Hōne baisse la voix, bien qu'il n'y ait personne. « Il dort mieux sous trois "
			"brasses de pierre que sous le dôme. Il dit que le dôme lui fait mal aux yeux. » Il se redresse. « Un "
			"très grand commandeur. Notez que je l'ai dit. »",
			choix("galeries", "« Que veut-il ? »", "galeries"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"galeries": _retour(
			"« Des galeries ouvertes. Qu'on puisse passer d'un quartier à l'autre sans monter au dôme. » Il trempe "
			"une plume, n'écrit rien. « Une galerie qu'on mure, c'est un relais qui meurt. Et un relais qui meurt, "
			"c'est une ligne qu'on raye. Il déteste rayer. Moi aussi. »"),
		"sceau": _retour(
			"Hōne choisit ses mots comme on choisit une marche glissante. « Le commandeur pense que ce qui tient "
			"tient. Les Templiers pensent que ce qui tient peut tenir davantage. » Il écarte les mains. « Les deux "
			"ont rendu de grands services à la cité. Je l'ai noté. Je note tout le monde, c'est plus prudent. »"),
	})


def kiri():
	return _pnj(KIRI, "Kiri Tawhai", "humain", "pretre",
				"Acolyte du bassin des offrandes, au temple de Tangaroa. Veuve d'un pêcheur que la mer n'a pas rendu ; "
				"elle veut savoir pourquoi le dieu s'est tu.", {
		"accueil": noeud(
			"Une femme agenouillée au bord du second bassin repêche à la main ce qui flotte : un brin d'algue, une "
			"plume, un bracelet de corail mort. Elle range chaque chose dans un panier, sans rien jeter. « Ce qu'on "
			"donne à la mer, on ne le reprend pas. Mais la mer, ici, ne vient pas le chercher. »",
			choix("poissons", "« La mer vide, au large… Je l'ai vue. »", "poissons", condition=_faite(Q_SANS_POISSONS)),
			choix("parole", "« Sous la cité, une mère a retrouvé son fils. »", "parole", condition=_faite(Q_PAROLE)),
			choix("bassins", "« Pourquoi deux bassins ? »", "bassins"),
			choix("mari", "« Vous servez ici depuis longtemps ? »", "mari"),
			choix("sceau", "« On dit que les Templiers surveillent ce temple. »", "sceau"),
			choix("partir", PARTIR, "fin")),
		"bassins": _retour(
			"« Celui-là reçoit les morts. Celui-ci, ce qu'on doit à la mer : un nom, une première prise. » Elle "
			"touche l'eau du bout des doigts, la retire aussitôt. « Autrefois, le second se vidait seul à chaque "
			"marée. Maintenant, je le vide avec ce panier. »"),
		"mari": noeud(
			"« Depuis que la mer a gardé mon mari. » Elle dit cela sans s'arrêter de trier. « Il était sur la "
			"barque de Tamatoa, le jour où l'eau est devenue vide. Tamatoa est revenu. »",
			choix("pourquoi", "« Et vous êtes restée ici. »", "pourquoi"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"pourquoi": _retour(
			"Elle pose le panier. « L'officiant dit que Tangaroa a ses raisons. » Elle regarde le bassin des "
			"morts, longtemps. « Je voudrais qu'il me les dise. Le jour où il parlera de nouveau, je veux être "
			"la première à l'entendre. »"),
		"sceau": _retour(
			"« Le bassin des morts se vide vers des conduites qui passent près de leur porte. » Elle hausse les "
			"épaules. « Les Templiers veulent qu'on le ferme de ce côté. Ils disent que ce qu'on jette là descend "
			"trop bas. » Elle reprend son panier. « Le dieu se tait. Alors chacun décide pour lui. »"),
		"poissons": _retour(
			"Ses mains s'immobilisent sur le panier. « Vous l'avez vue, alors. L'eau sans rien dedans. » Elle se "
			"remet à trier, plus vite. « Il paraît qu'on n'y trouve pas de réponse. Seulement une forme, au fond. "
			"Une forme, ce n'est pas une voix. »"),
		"parole": _retour(
			"Elle ne lève pas les yeux. « Une mère, un fils. Et une porte qui s'est ouverte pour eux. » Elle "
			"repêche un brin d'algue. « Il y a donc des dieux qui écoutent les mères. Ce n'est pas le nôtre, "
			"voilà tout. »"),
	})


def pou():
	return _pnj(POU, "Pou « l'Écaille »", "hobbit", "voleur",
				"Sécheur de poisson sur le quai des pêcheurs, et passeur à ses heures. Son poisson séché sent trop peu "
				"le poisson ; il a connu les acheteurs de Hemo.", {
		"accueil": noeud(
			"Au bout du quai, un hobbit maigre retourne des poissons fendus sur une claie, au pied du portique de la "
			"cloche de plongée. Il vous regarde des bottes aux cheveux, sans se presser. « Vous cherchez du poisson ? "
			"Il est sec. Il est cher. Et il ne sent presque rien. C'est ce que tout le monde aime chez moi. »",
			choix("hemo", "« Les acheteurs de Hemo, vous les connaissiez ? »", "hemo", condition=_faite(Q_CONFIANCE)),
			choix("poisson", "« Pourquoi ne sent-il presque rien ? »", "poisson"),
			choix("courant", "« On parle d'un certain Courant. »", "courant"),
			choix("sceau", "« Les Templiers viennent souvent au quai ? »", "sceau"),
			choix("partir", PARTIR, "fin")),
		"poisson": _retour(
			"« Parce qu'il est mort depuis longtemps. » Il sourit de toutes ses dents. « Ou parce qu'il n'y a pas que "
			"du poisson dedans. Avec moi, il faut toujours choisir l'histoire qu'on préfère. » Il retourne un "
			"poisson. « Prenez la première. C'est la moins chère. »"),
		"courant": noeud(
			"« Le Courant, c'est ce qui emporte les choses sans qu'on voie qui pousse. » Il hausse les épaules. "
			"« Personne ne l'a vu. Moi non plus. On laisse un paquet, on revient, le paquet est parti, et l'argent "
			"est là. Il n'a jamais manqué une pièce. »",
			choix("conseil", "« Et le Conseil laisse faire ? »", "conseil"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"conseil": _retour(
			"« Le Conseil compte ce qui sort par le changeur. » Il désigne la cloche de bronze d'un coup de menton. "
			"« Il ne compte pas ce qui sort par le fond. » Un temps. « Et puis, au Conseil aussi, il y a des gens "
			"qui aiment le poisson qui ne sent rien. »"),
		"hemo": _retour(
			"Il cesse de retourner ses poissons. « Des gens de Lutècia. Polis. Ils payaient en or, sans "
			"marchander, et ils voulaient du vivant, toujours du vivant. » Il crache dans l'eau. « Le petit "
			"apprenti croyait leur vendre du corail. Ils lui achetaient Mu, morceau par morceau. Je ne travaille "
			"plus avec ce genre-là. Enfin, plus pour du vivant. »"),
		"sceau": _retour(
			"« De moins en moins. » Il se frotte les mains. « Ils comptent les fissures de leur porte, alors ils sont "
			"tous en bas. Plus il y a de Templiers à la porte, moins il y en a au quai. » Il tapote sa claie. « Que "
			"le sceau tienne longtemps, et qu'il leur donne beaucoup de travail. »"),
	})


def aria_siege(aria_dump):
	"""Aria au Siège (doc propre, sans service de vente : au Siège, elle reçoit pour le maître). Elle prend aussi les
	LIVRAISONS : le Siège a des recettes, donc il est tiré comme destination de course (`transport.tient_boutique`),
	et son tenancier générique `pnj:marchand_cristallerie_de_mu` n'existe pas — sans elle, la course est
	impossible à solder (Auteur, 21/12/2026)."""
	return avec_livraison(_aria_siege(aria_dump), *LIVRAISON_ARIA_SIEGE)


def _aria_siege(aria_dump):
	return {"_id": ARIA_SIEGE, "type": "pnj", "nom": aria_dump["nom"], "race": aria_dump.get("race"),
			"portrait": aria_dump["portrait"],
			"description": "Aria Kōpūtai, tailleuse de la Guilde des Cristalliers, au Siège d'Enmebulugga, où elle "
						   "reçoit pour Maître Rongo Matiu.",
			"dialogue": {"noeud_depart": "accueil", "noeuds": {
				"accueil": noeud(
					"Aria a quitté son stand pour une table de taille sous la coupole du Siège. Ses gants sont posés à "
					"côté d'elle, chose que vous ne lui aviez jamais vue au marché. « Ici, je n'ai rien à vendre. Ici, "
					"on travaille. »",
					choix("siege", "« Que fait-on, au Siège ? »", "siege"),
					choix("sceau", "« Et le sceau, les Cristalliers en pensent quoi ? »", "sceau"),
					choix("partir", PARTIR, "fin")),
				"siege": _retour(
					"« On fond, on taille, on accorde. » Elle montre du menton les fours ronds, Keri qui jure devant "
					"l'un d'eux, Marama qui écoute un éclat comme on écoute un coquillage. « Au marché, je vends trois "
					"couleurs. Ici, on apprend pourquoi il n'y en a pas davantage au marché. »"),
				"sceau": _retour(
					"Elle pose un éclat bleu sur le velours, un rouge à côté, et les regarde sans les toucher. « Maître "
					"Rongo dit que chaque pierre du sceau a sa voix. » Elle remet ses gants, lentement. « Si l'on brise une pierre "
					"du sceau pour le doubler, laquelle se tait ? Les Templiers ne se posent pas la question. Lui, il "
					"ne se pose que celle-là. »"),
			}}}


# ─── Retouches des PNJ relus ───

# Lecture du sceau des intermédiaires relus qui n'en ont pas (Tūwhare a déjà la sienne).
LECTURES_SCEAU = {
	RAWIRI: ("« Et le sceau, l'Institut en dit quoi ? »",
			 "Rawiri ôte ses lunettes, les essuie, les remet. « Les registres disent qu'on l'a posé une fois. Ils ne "
			 "disent nulle part comment on l'ôterait. » Il range un volume, le ressort aussitôt. « Le maître dit "
			 "qu'un geste qui ne se défait pas n'est pas de l'art. Les Templiers répondent que ce n'est pas de l'art "
			 "qu'on leur demande. Je note les deux. »"),
	RANGI: ("« Le sceau, vous en pensez quoi ? »",
			"« Deux fois, une fois… » Rangi gratte la vase séchée sur son avant-bras. « Je pose des grilles, pas des "
			"sceaux. » Il pointe un trait de son plan, qui file vers le bas de la feuille et sort du papier. « Ce qui "
			"m'inquiète, c'est l'eau. L'eau passe partout. Même là où les Templiers ont mis deux sceaux. »"),
}


def avec_lecture_sceau(doc, label, texte):
	n = doc["dialogue"]["noeuds"]
	V.ajouter_choix(doc, doc["dialogue"]["noeud_depart"], [choix("sceau_lecture", label, "sceau_lecture")])
	n["sceau_lecture"] = noeud(texte, choix("autre", "« Autre chose. »", doc["dialogue"]["noeud_depart"]),
							   choix("partir", PARTIR, "fin"))
	return doc


# Mémoire de la voie de la parole chez Te Rangi (Hemi a déjà la sienne : « porte_respire »).
SOUVENIR_TE_RANGI = (
	"« Sous la cité, une mère a retrouvé son fils. »",
	"Te Rangi jette une pincée de sel, dit un nom, puis un autre. « Kiri me demande chaque jour si c'est "
	"Tangaroa qui a ouvert. » Il regarde le sel fondre. « Je lui ai répondu ce que je vous réponds. Un dieu qui "
	"se tait peut avoir laissé faire. Ça ne veut pas dire qu'il a fait. »")

# Livraisons : (réplique, nœud livre, nœud incomplet).
LIVRAISONS = {
	KORO: ("Lui remettre ce qu'on vous a confié pour lui.",
		   "Koro pose sa canne, s'essuie les mains et prend le colis comme on prend un oiseau tombé du nid. Il "
		   "examine le sceau, le retourne, hoche la tête. « {donneur}. Bon. » Il signe une ligne de son registre. "
		   "« Ici, maintenant, tout se signe. Même ce qui arrive. »",
		   "« Il manque quelque chose. » Koro compte deux fois, du bout de son gros doigt. « Je ne signe pas pour "
		   "ce qui n'est pas là. Revenez avec le reste. »"),
	HOHEPA: ("Lui remettre ce qu'on vous a confié pour l'atelier.",
			 "Hōhepa repousse son mécanisme, déballe le colis, le soupèse et sort une clé de laiton de sa poche "
			 "pour en tapoter le contenu. « {donneur} veut ça pour quand ? Pour hier, comme toujours. » Il le "
			 "range sur un établi déjà couvert. « Ce sera fait. Dites-le-lui. »",
			 "Il fouille le colis, relève la tête. « Il en manque. On n'entretient pas la bulle avec la moitié "
			 "d'une pièce. Revenez quand tout sera là. »"),
	AENOR: ("« J'ai un pli pour vous, venu de Mu. »",
			"Aénor de Sully prend le registre scellé, reconnaît la cire et ne l'ouvre pas devant vous. « Hemi "
			"Taurua. » Elle le glisse sous son manteau, contre la poitrine. « Il n'écrit jamais pour rien. Je lui "
			"répondrai par le même chemin, s'il en reste un. »",
			"Elle tend la main, attend, la referme sur rien. « On m'avait annoncé un pli. Ce que vous me tendez "
			"n'est pas tout. Retrouvez le reste avant de repasser cette porte. »"),
}


# Aria au Siège : le nœud « livre » sert aussi aux courses à retour (aucun paiement dit, cf. routers/pnj `livrer`).
LIVRAISON_ARIA_SIEGE = (
	"« J'ai une livraison pour le Siège. »",
	"Aria enfile ses gants avant de toucher au colis. Elle l'ouvre sur le velours et en sort chaque pièce une à une, "
	"sous la loupe. « {colis}, rien de fêlé. » Elle inscrit {expediteur} dans un registre à couverture de nacre. « Le "
	"Siège reçoit pour Maître Rongo. Il saura d'où ça vient. »",
	"Elle compte deux fois sans un mot, puis repousse le colis vers vous. « Il en manque. Au Siège, on ne taille pas "
	"avec ce qu'on n'a pas. Revenez quand tout sera là. »")


# Nuit au Siège (Auteur, 21/12/2026) : le Siège tient boutique et ferme la nuit (`horaires.ferme_la_nuit`), d'où le
# flag `boutique_fermee`. Chacun ouvre alors sur SA réplique de nuit (départ conditionnel, `pnj.noeud_depart_effectif`)
# au lieu de la réplique générique « Volets clos… » (`horaires.ecrit_pour_la_nuit`) ; mêmes choix que l'accueil.
KERI, MARAMA = "pnj:keri_wharepapa", "pnj:marama_turei"
NUITS_SIEGE = {
	RONGO: "La coupole n'a gardé qu'un reste d'or pâle. Rongo est toujours là, la loupe sur les genoux, comme s'il "
		   "n'avait pas bougé depuis le jour. « La nuit, les cristaux se taisent moins. On les entend mieux. » Il lève "
		   "à peine les yeux. « Entrez, puisque vous êtes là. Et ne touchez à rien, la nuit non plus. »",
	KERI: "Les fours ronds sont couverts ; un seul rougeoie encore sous sa cendre. Keri dort assis contre lui, le "
		  "tablier sur les genoux, et se réveille sur un ronflement. « Hein ? Quoi ? » Il se frotte les yeux de ses "
		  "gros doigts. « Un four, ça refroidit pas d'un coup, alors je reste. En retard, même la nuit. Qu'est-ce que "
		  "vous voulez ? »",
	MARAMA: "Marama est seule près des vasques d'eau noire, une lampe posée à terre, un éclat contre l'oreille. Elle "
			"ne se retourne pas. « Chut. La nuit, la bulle respire plus bas : on entend tout. » Elle baisse enfin le "
			"cristal. « Vous bourdonnez toujours. Moins fort que le jour, mais toujours. »",
	ARIA_SIEGE: "Sous une seule lampe, Aria trie des éclats à la loupe, ses gants posés à côté d'elle. « Le Siège ne "
				"ferme pas, il ralentit. Les fours couvent, Keri ronfle, Marama écoute. » Elle range un éclat dans une "
				"boîte de nacre. « Moi, je taille. La nuit, la main tremble moins. »",
}


def avec_nuit(doc, texte):
	"""Nœud `nuit` (texte écrit, choix de l'accueil recopiés tels qu'ils sont À LA FIN des retouches) et départ
	conditionnel `boutique_fermee` ; idempotent (départ `nuit` remplacé)."""
	dialogue = doc["dialogue"]
	noeuds = dialogue["noeuds"]
	accueil = noeuds[dialogue.get("noeud_depart") or "accueil"]
	noeuds["nuit"] = {"texte": texte, "choix": copy.deepcopy(accueil.get("choix") or [])}
	departs = [d for d in dialogue.get("departs") or [] if d.get("noeud") != "nuit"]
	dialogue["departs"] = departs + [{"condition": {"boutique_fermee": True}, "noeud": "nuit"}]
	return doc


def avec_livraison(doc, label, livre, incomplet):
	"""Réplique « livrer » (flag `transport_a_livrer`) + nœuds livre / incomplet ; services fusionnés."""
	depart = doc["dialogue"]["noeud_depart"]
	V.ajouter_choix(doc, depart, [choix("livrer", label, condition={"transport_a_livrer": True},
										 action={"service": "transport", "op": "livrer"})])
	n = doc["dialogue"]["noeuds"]
	n["livraison_recue"] = noeud(livre, choix("fin", "(Prendre congé.)", "fin"))
	n["livraison_incomplete"] = noeud(incomplet, choix("fin", "(Prendre congé.)", "fin"))
	services = doc.setdefault("services", {})
	transport_srv = services.setdefault("transport", {})
	transport_srv.setdefault("noeuds", {}).update({"livre": "livraison_recue", "incomplet": "livraison_incomplete"})
	return doc


def avec_issues_memorisees(ana):
	"""Les trois nœuds d'issue d'Ana portent la récompense de relation `unique` qui retient l'issue de Hemo
	(même valeur que dev/gen_quetes_de_mu.RELATIONS_ISSUES)."""
	for (q, i), rel in QM.RELATIONS_ISSUES.items():
		ana["dialogue"]["noeuds"][f"issue_{i}"]["relation"] = dict(rel)
	return ana


def avec_presence(doc, presence):
	"""Présence ajoutée (ou remplacée) à la FIN de la liste du lieu relu : pnj[0] ne change pas."""
	doc["pnj"] = [p for p in doc.get("pnj") or [] if p.get("character") != presence["character"]] + [dict(presence)]
	return doc


def _presence(id_, nom, portrait, description):
	return {"character": id_, "nom": nom, "portrait": portrait, "probabilite": 1, "description": description}


PRESENCES = {
	CONSEIL: _presence(TIPENE, "Tipene Kahurangi", PORTRAITS[TIPENE],
					   "Un vieux nain en gris, assis sur la dernière marche, qui compte les fissures de la pierre."),
	RESEAU: _presence(HONE, "Hōne Parata", PORTRAITS[HONE],
					  "Un hobbit en tunique blanche, derrière une petite table et un registre ouvert, entre deux bassins."),
	TEMPLE: _presence(KIRI, "Kiri Tawhai", PORTRAITS[KIRI],
					  "Une femme agenouillée au bord du bassin des offrandes, qui repêche à la main ce qui flotte."),
	QUAI: _presence(POU, "Pou « l'Écaille »", PORTRAITS[POU],
					"Un hobbit maigre qui retourne des poissons fendus sur une claie, au pied de la cloche de plongée."),
}


def doc_personnalite(par_id, pid, siege, lieu, interm, offres, depart, souvenirs):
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
	if pid in PORTRAITS_VARIANTES:
		doc["portraits"] = list(PORTRAITS_VARIANTES[pid])
	bloc ={"siege": siege, "cite": MU, "antichambre": lieu, "intermediaire": interm, "offres": offres}
	if depart:
		bloc["opinions_depart"] = dict(depart)
	if souvenirs:
		bloc["souvenirs"] = [dict(s) for s in souvenirs]
	doc["influence"] = bloc
	return doc


def generer(par_id):
	"""Tous les docs voulus (neufs ou relus), avant filtrage au delta. Refuse ce qui manque au dump."""
	requis = (MU, CONSEIL, RESEAU, INSTITUT, SIEGE, TEMPLE, OUVRAGES, QUAI, JARDINS, SOUFFLEUR, ARTEFACTS, CARTES,
			  MARCHE, NOTRE_DAME, PESEE, TUWHARE, RAWIRI, ARIA, RANGI, KORO, HOHEPA, AENOR, ANA, KERI, MARAMA) + RELUES
	manquants = [i for i in requis if i not in par_id]
	offres_dump = IM.offres_ecrites(par_id)
	manquants += [q for q in QUETES_CITEES if q not in offres_dump]
	if manquants:
		raise SystemExit("ERREUR : absents du dump : " + ", ".join(manquants))
	for i in (TIPENE, HONE, KIRI, POU, ARIA_SIEGE) + tuple(IDENTITES):
		if i in par_id and par_id[i].get("type") != "pnj":
			raise SystemExit(f"collision d'_id : {i}")
	neufs = {d["_id"]: d for d in (tipene(), hone(), kiri(), pou(), aria_siege(par_id[ARIA]))}
	relus = {}

	def relu(i):
		if i not in relus:
			relus[i] = sans_rev(par_id[i])
		return relus[i]

	persos = []
	for pid, siege, lieu, interm, replique, reponse, offres_, depart, souvenirs in PERSONNALITES:
		doc = doc_personnalite(par_id, pid, siege, lieu, interm, offres_, depart, souvenirs)
		if pid in relus:  # personnalité déjà retouchée (Te Rangi : souvenir de la parole)
			doc = dict(relus[pid], influence=doc["influence"])
		relus[pid] = doc
		persos.append(doc)
		base = neufs[interm] if interm in neufs else relu(interm)
		avec = IL.pnj_avec_antichambre(base, pid, replique, reponse)
		if interm in neufs:
			neufs[interm] = avec
		else:
			relus[interm] = avec
	for i, (label, texte) in LECTURES_SCEAU.items():
		avec_lecture_sceau(relu(i), label, texte)
	tr = relu(TE_RANGI)
	V.ajouter_choix(tr, "accueil", [choix("parole_souvenir", SOUVENIR_TE_RANGI[0], "parole_souvenir",
										  condition=_faite(Q_PAROLE))])
	tr["dialogue"]["noeuds"]["parole_souvenir"] = noeud(SOUVENIR_TE_RANGI[1], choix("ok", "Revenir.", "accueil"))
	for i, (label, livre, incomplet) in LIVRAISONS.items():
		avec_livraison(relu(i), label, livre, incomplet)
	avec_issues_memorisees(relu(ANA))
	for lieu, presence in PRESENCES.items():
		avec_presence(relu(lieu), presence)
	avec_presence(relu(SIEGE), _presence(ARIA_SIEGE, "Aria Kōpūtai", par_id[ARIA]["portrait"],
										 "Une elfe au monocle de cristal, gants posés, penchée sur une table de taille."))
	# En dernier : le nœud de nuit recopie les choix d'accueil une fois toutes les retouches faites.
	for i, texte in NUITS_SIEGE.items():
		avec_nuit(neufs[i] if i in neufs else relu(i), texte)
	return list(neufs.values()) + list(relus.values()), persos


def _peut_recevoir(monde, lieu_id):
	"""Une livraison peut-elle se solder là ? Négociant, ou un PNJ posté qui déclare `livre` et une réplique
	`livrer` conditionnée par `transport_a_livrer`."""
	lieu = monde.get(lieu_id) or {}
	if lieu.get("categorie") in IL.CATEGORIES_DESTINATAIRES:
		return True
	for p in lieu.get("pnj") or []:
		doc = monde.get(p.get("character")) or {}
		noeuds = ((doc.get("services") or {}).get("transport") or {}).get("noeuds") or {}
		choix_ = [c for n in ((doc.get("dialogue") or {}).get("noeuds") or {}).values() for c in n.get("choix", [])]
		if noeuds.get("livre") and any((c.get("action") or {}).get("op") == "livrer"
									   and (c.get("condition") or {}).get("transport_a_livrer") for c in choix_):
			return True
	return False


def verifier(par_id, docs, persos):
	"""Refuse ce qui casserait en jeu sans symptôme. On contrôle le monde APRÈS import."""
	monde = dict(par_id, **{d["_id"]: d for d in docs})
	# La murène de bassin naît du lot de dev/gen_renfort_mu.py : elle compte comme importée.
	monde.update({d["_id"]: d for d in _charger("gen_renfort_mu").docs_neufs(par_id)})
	fautes = []
	for doc in persos:
		fautes += [f"{doc['_id']} : {f}" for f in influence.fautes_personnalite(doc)]
		b = doc["influence"]
		lieu = monde.get(b["antichambre"]) or {}
		if b["intermediaire"] not in [p.get("character") for p in lieu.get("pnj") or []]:
			fautes.append(f"{doc['_id']} : {b['intermediaire']} n'est pas posté à {b['antichambre']}")
		for tpl in b["offres"]:
			obj = tpl["objectif"]
			ids = [obj.get("cible"), obj.get("destination")] + [c["item"] for c in obj.get("cargaison") or []]
			fautes += [f"{tpl['cle']} : {i} absent du dump" for i in filter(None, ids) if i not in monde]
			if obj["type"] == "transport" and not _peut_recevoir(monde, obj["destination"]):
				fautes.append(f"{tpl['cle']} : personne ne reçoit de livraison à {obj['destination']}")
			if obj["type"] == "visite" and (monde.get(obj["cible"]) or {}).get("acces"):
				fautes.append(f"{tpl['cle']} : {obj['cible']} est gardé (bloc `acces`)")
			if obj["type"] == "collect" and obj["cible"] == "item:branche_de_corail_de_mana_vivant":
				fautes.append(f"{tpl['cle']} : aucune offre ne rapporte de corail vivant")
			for c in tpl.get("conditions") or []:
				q = c.get("quete_reussie")
				if q and q not in IM.offres_ecrites(par_id):
					fautes.append(f"{tpl['cle']} : {q} n'est l'offre de personne")
			perdant = (tpl.get("perdant") or {}).get("personnalite")
			if perdant and not influence.est_personnalite(monde.get(perdant)):
				fautes.append(f"{tpl['cle']} : le perdant {perdant} n'est pas une personnalité")
	# Le Siège tient boutique (recettes) sans tenancier générique : il peut être la destination d'une course tirée.
	if not _peut_recevoir(monde, SIEGE):
		fautes.append(f"{SIEGE} : destination de course possible, mais personne n'y reçoit de livraison")
	fautes += V.controler(docs, par_id)
	for id_, nom in list(PORTRAITS.items()) + [(i, n) for i, ns in PORTRAITS_VARIANTES.items() for n in ns]:
		if not os.path.exists(os.path.join(RACINE, "templates", "resources", "pnj", nom)):
			fautes.append(f"{id_} : portrait absent ({nom})")
	for lieu in list(PRESENCES) + [SIEGE]:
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
	bloquantes (importer le fichier APRÈS les images, sinon les portraits restent vides)."""
	sys.stdout.reconfigure(encoding="utf-8")
	attendues = "--images-attendues" in argv
	argv = [a for a in argv if a != "--images-attendues"]
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	docs, persos = generer(par_id)
	fautes = verifier(par_id, docs, persos)
	if attendues:
		manquantes = [f for f in fautes if "portrait absent" in f]
		fautes = [f for f in fautes if f not in manquantes]
		if manquantes:
			print(f"⚠️ {len(manquantes)} portrait(s) encore attendu(s) : dev/gen_images_influence_mu.py avancer")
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
