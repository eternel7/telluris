# Influence des personnalités à Auxerre (structure arbitrée par l'Auteur le 10/12/2026), delta seul.
#
# Conception : docs/conception_influence_auxerre.md ; canon : fiche politique d'Auxerre
# (docs/lore/systemes/20261201_influence_politique.md § 13). Moteur : utils/influence.py (offres kill / collect /
# visite / transport, `souvenirs` et `conditions` lus à la lecture). Arbitrages du 10/12/2026 : sept sièges (le
# régime : un comte bridé par un conseil où siègent échevins, Templiers de la mine, Paladins des convois et maître
# de Guilde ; plus le temple et une pègre) ; pas d'Architecte (aucun portail transversal) ; la garde relève du
# comte ; pègre = les BONS COUSINS CHARBONNIERS (compagnonnage forestier réel, adapté) ; deux lieux neufs, le
# palais comtal (deux antichambres, comme la Halle d'Ingólfur) et la charbonnière, hors les murs ; noms tirés de
# la toponymie de l'Auxerrois.
#
#   Siège       Personnalité (pnj:*)                       Intermédiaire                       Antichambre
#   Comte       Hugues de Noyers (neuf)                    Josselin de Chablis (neuf)          le palais comtal (neuf)
#   Échevins    Mahaut de Vermenton (neuve)                Colin de Saint-Bris (neuf)          le palais comtal (neuf)
#   Templiers   Aymar de Seignelay (neuf)                  George Dourdan (relu)               le temple-portail
#   Paladins    Dame Éléonore de Rochefort (relue)         Gervais d'Appoigny (neuf)           la cathédrale (l'entrepôt)
#   Guilde      Gautier de Valcroix (relu)                 Borin Barbe-de-Jais (relu)          le comptoir du Bastion
#   Temple      Révérend Malakor (relu)                    Hersende de Courson (neuve)         les marches de Saint-Eusèbe
#   Pègre       le Maître de la vente (neuf, jamais vu)    Fanchon « la Suie » (neuve)         la charbonnière (neuve)
#
# Conflit commun : le partage du produit de la mine (taxe du comte, parts des aventuriers, rythme d'accès des
# Templiers, prix des acheteurs de Lutècia) — chaque intermédiaire en a SA lecture. Ce qui contourne le prix de
# Lutècia coûte à la Hanse de l'eau (perdant). Frère Martin et Dame Éléonore quittent la cathédrale avec le convoi
# (conditions de présence relues) : l'intermédiaire des Paladins est donc un garde-magasin neuf, toujours là.
# Pas encore (mécaniques absentes) : escorte, énigme, choix au rendu, affaires disputées, milieux.
# Images : dev/gen_images_influence_auxerre.py (lot Gemini).
#
#   python dev/gen_influence_auxerre.py [dump] [--images-attendues]  →  jsons/influence_auxerre_a_importer.json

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

SORTIE = os.path.join(RACINE, "jsons", "influence_auxerre_a_importer.json")
AUXERRE = "lieu:auxerre"
TROIS_JOURS = 3 * 24 * 3600
DEUX_JOURS = 2 * 24 * 3600
PARTIR = "« Je repasserai. »"

# Lieux neufs (portes posées sur la carte d'Auxerre : cellule de bâtiment au bord d'une rue pour le palais, près
# de la Tour de l'Horloge ; clairière de la forêt dense de l'est, hors les murs, pour la charbonnière).
PALAIS = "lieu:le_palais_comtal_d_auxerre"
CHARBONNIERE = "lieu:la_charbonniere_des_bons_cousins"
POSITIONS = {PALAIS: [42, 28], CHARBONNIERE: [83, 15]}
CATEGORIES = {PALAIS: "palais", CHARBONNIERE: "charbonniere"}

# Lieux relus.
COMPTOIR = "lieu:le_bastion_de_l_yonne_comptoir"
TEMPLE_PORTAIL = "lieu:temple_portail_de_saint_austrelin"
CATHEDRALE = "lieu:la_cathedrale_saint_etienne_d_auxerre"
SAINT_EUSEBE = "lieu:temple_de_malakor"
GROTTE = "lieu:grotte_dans_foret_humide"
PIERRES_VIVES = "lieu:la_couronne_des_pierres_vives"
ESCOLIVES = "lieu:escolives"
DUN = "lieu:dun_les_places"
GREVE = "lieu:la_maison_de_negoce_de_la_greve"       # la Hanse de l'eau, à Lutècia (destinataire seul)
PARVIS = "lieu:le_poids_du_roi_du_parvis"            # négociant de Lutècia, près de la prévôté
MONTAGNE = "lieu:la_pesee_juste_de_la_montagne"      # négociant de Lutècia, qui ne pose pas de questions

# Personnalités.
COMTE = "pnj:hugues_de_noyers"
ECHEVINE = "pnj:mahaut_de_vermenton"
COMMANDEUR = "pnj:aymar_de_seignelay"
ELEONORE = "pnj:dame_eleonore_de_rochefort"    # relue
GAUTIER = "pnj:gautier_de_valcroix"            # relu
MALAKOR = "pnj:reverend_malakor"               # relu
MAITRE_VENTE = "pnj:le_maitre_de_la_vente"
HANSE = "pnj:hanse_de_l_eau"                   # personnalité de Lutècia, perdant seulement
RELUES = (ELEONORE, GAUTIER, MALAKOR)

# Intermédiaires.
JOSSELIN = "pnj:josselin_de_chablis"
COLIN = "pnj:colin_de_saint_bris"
DOURDAN = "pnj:templier_nain_m_01"             # relu (George Dourdan)
GERVAIS = "pnj:gervais_d_appoigny"
BORIN = "pnj:borin_barbe_de_jais"              # relu
HERSENDE = "pnj:hersende_de_courson"
FANCHON = "pnj:fanchon_la_suie"

PORTRAITS = {
	COMTE: "comte_humain_m_palais_comtal_d_auxerre01.webp",
	ECHEVINE: "echevine_naine_f_palais_comtal_d_auxerre01.webp",
	COMMANDEUR: "commandeur_elfe_m_temple_portail_d_auxerre01.webp",
	JOSSELIN: "chambellan_hobbit_m_palais_comtal_d_auxerre01.webp",
	COLIN: "clerc_humain_m_palais_comtal_d_auxerre01.webp",
	GERVAIS: "garde_magasin_ogre_m_entrepot_d_auxerre01.webp",
	HERSENDE: "sacristine_elfe_f_saint_eusebe_d_auxerre01.webp",
	FANCHON: "charbonniere_hobbit_f_bons_cousins01.webp",
}
IMAGES_LIEUX = {
	PALAIS: "palais_comtal_d_auxerre01.webp",
	CHARBONNIERE: "charbonniere_des_bons_cousins01.webp",
}

# Quêtes réelles d'Auxerre, lues comme MÉMOIRE (une réplique qui suppose un acte passé se conditionne sur lui).
Q_BUCHERONS = "quete:escorte_bucherons_d_auxerre"
Q_CONVOI = "quete:escorte_convoi_de_lutecia"
Q_CAISSES = "quete:transport_borin_premiere_mission"
Q_ESCOLIVES = "quete:les_morts_d_escolives"
Q_DUN = "quete:la_bete_de_dun_les_places"
QUETES_CITEES = (Q_BUCHERONS, Q_CONVOI, Q_CAISSES, Q_ESCOLIVES, Q_DUN)


def _faite(quete):
	return {"quete_reussie": {"id": quete}}


def _perd(pid, impacts):
	return {"personnalite": pid, "impacts": impacts}


def _souvenir(quete, impacts):
	return {"conditions": [{"quete_reussie": quete}], "impacts": impacts}


def _retour(texte, *autres, depart="accueil"):
	return noeud(texte, *autres, choix("autre", "« Autre chose. »", depart), choix("partir", PARTIR, "fin"))


# ─── Personnalités ───

# Neuves : (nom, race, vocation, description) — présentes dans AUCUN lieu (on passe par l'intermédiaire).
IDENTITES = {
	COMTE: ("Hugues de Noyers, comte d'Auxerre", "humain", "guerrier",
			"Comte d'Auxerre par héritage, reconnu par le conseil comme ses pères avant lui. Il lève la taxe sur "
			"chaque caisse de cristaux qui sort de la mine, et le conseil lui rappelle à chaque séance qu'il n'est "
			"pas seul à la compter."),
	ECHEVINE: ("Mahaut de Vermenton", "nain", "marchand",
			   "Première échevine d'Auxerre, au conseil du comte : elle parle pour les vignerons d'Irancy, les "
			   "marchands du port et les métiers des faubourgs. Elle voudrait qu'Auxerre vende autre chose que des "
			   "cristaux, et à d'autres qu'à Lutècia."),
	COMMANDEUR: ("Aymar de Seignelay", "elfe", "paladin",
				 "Commandeur des Templiers du temple-portail de Saint-Austrelin. Il décide du rythme des descentes à "
				 "la mine et ne le change pour personne : un donjon qu'on vide trop vite, dit-il, se remplit plus "
				 "vite encore."),
	MAITRE_VENTE: ("Le Maître de la vente", None, None,
				   "Celui qui préside la « vente » des Bons Cousins, les charbonniers des bois d'Auxerre. Personne ne "
				   "dit l'avoir vu ; on dit qu'il n'a jamais mis les pieds dans la cité, et que ce qui sort des bois "
				   "dans un sac de charbon ne passe pas par la taxe du comte."),
}

# (personnalité, siège, antichambre, intermédiaire, réplique, réponse, offres, souvenirs)
PERSONNALITES = [
	(COMTE, "Le comte d'Auxerre", PALAIS, JOSSELIN,
	 "« Le comte aurait-il une affaire à confier ? »",
	 "Josselin repose sa plume dans l'encrier, l'essuie d'abord sur le bord. « Monseigneur n'a pas d'affaires. Il "
	 "a des comptes. » Il tapote un registre épais comme deux briques. « Et chaque fois qu'un compte tombe juste, "
	 "je note le nom de qui l'a fait tomber juste. »",
	 [offre("les_caisses_qui_passent", "Les caisses qui passent",
			"Le comte voudrait savoir combien de caisses attendent à l'entrepôt de la cathédrale avant le prochain "
			"convoi. Les Paladins en donnent un compte, les Templiers un autre. Allez voir, et revenez dire le "
			"vôtre.",
			"inconnu", visite(CATHEDRALE), {"dependance": "+"}, {"xp": 25, "cuivre": 150}),
	  offre("les_loups_des_chemins_de_la_taxe", "Les loups des chemins",
			"Les loups tiennent les chemins des bois où passent les collecteurs du comte. Deux sont rentrés sans "
			"la recette, et sans leur mule.",
			"inconnu", kill("espece:loup", 4), {"respect": "+"}, {"xp": 40, "cuivre": 250}),
	  offre("un_pli_pour_le_parvis", "Un pli pour le parvis",
			"Une lettre de créance au sceau du comte, pour le Poids du Roi du Parvis, à Lutècia : on y pèse les "
			"cristaux d'Auxerre à leur arrivée. Monseigneur veut que le poids de là-bas soit celui d'ici.",
			"inconnu", transport(PARVIS, [{"item": "item:Lettre_de_creance", "quantite": 1}], TROIS_JOURS),
			{"confiance": "+"}, {"xp": 45, "cuivre": 300}),
	  offre("des_sacs_qui_pesent_trop", "Des sacs qui pèsent trop",
			"Il sort des bois plus de sacs de charbon que les meules n'en font, disent les gardes de la porte. Le "
			"comte voudrait qu'on aille voir la charbonnière de l'est, et qu'on lui dise ce qu'on y pèse.",
			"connu", visite(CHARBONNIERE), {"dette": "++"}, {"xp": 60, "cuivre": 400},
			perdant=_perd(MAITRE_VENTE, {"confiance": "-"}))],
	 None),
	(ECHEVINE, "Les échevins d'Auxerre", PALAIS, COLIN,
	 "« La première échevine a-t-elle besoin de quelqu'un ? »",
	 "Colin jette un regard vers la porte du comte, fermée, puis baisse la voix sans que rien ne l'y oblige. « Dame "
	 "Mahaut a toujours besoin de quelqu'un. Les échevins n'ont pas de gardes, eux. » Il sourit. « Ils ont des "
	 "amis. Ça coûte moins cher, et ça se souvient mieux. »",
	 [offre("du_vin_d_irancy_pour_la_greve", "Du vin d'Irancy pour la Grève",
			"Trois bouteilles d'Irancy, à goûter chez la Hanse de l'eau, à Lutècia. Dame Mahaut voudrait que les "
			"acheteurs de cristaux apprennent qu'Auxerre a aussi des coteaux.",
			"inconnu", transport(GREVE, [{"item": "item:Vin_d_Irancy", "quantite": 3}], TROIS_JOURS),
			{"confiance": "+"}, {"xp": 40, "cuivre": 250}),
	  offre("des_herbes_pour_le_faubourg", "Des herbes pour le faubourg",
			"La toux des tanneurs est revenue avec les pluies. Les échevins paient les remèdes des faubourgs, le "
			"comte jamais. Colin voudrait cinq bottes d'herbes médicinales.",
			"inconnu", collect("item:Herbes_medicinales", 5), {"interet": "+"}, {"xp": 25, "cuivre": 150}),
	  offre("le_prix_de_lutecia", "Le prix de Lutècia",
			"Avant chaque convoi, la Hanse fait savoir le prix qu'elle paiera les cristaux, et Auxerre l'apprend "
			"en arrivant. Les échevins voudraient le connaître avant le départ. Allez à la Maison de Négoce de la "
			"Grève, et écoutez ce qu'on y dit.",
			"connu", visite(GREVE), {"dependance": "++"}, {"xp": 60, "cuivre": 400},
			perdant=_perd(HANSE, {"interet": "-"}))],
	 None),
	(COMMANDEUR, "Templiers du temple-portail de Saint-Austrelin", TEMPLE_PORTAIL, DOURDAN,
	 "« Le commandeur a-t-il besoin de quelqu'un ? »",
	 "George Dourdan ne bouge pas de sa marche. « Le commandeur ne descend pas jusqu'au parvis. » Il désigne du "
	 "menton le seuil derrière lui, où bat une lueur pâle. « Mais il sait qui monte ces marches, et pourquoi. Si "
	 "vous rendez service à l'ordre, il le saura aussi. »",
	 [offre("ceux_qui_sortent_de_la_mine", "Ceux qui sortent de la mine",
			"Des gobelins remontent des galeries par des boyaux que les Templiers ne connaissent pas, et "
			"ressortent dans la forêt dense. Le commandeur veut qu'on les arrête avant qu'ils ne trouvent les "
			"hameaux.",
			"inconnu", kill("espece:gobelin", 4), {"respect": "+"}, {"xp": 45, "cuivre": 250}),
	  offre("la_grotte_du_nord", "La grotte du nord",
			"Une grotte s'ouvre dans la forêt humide, au nord de la cité. Le commandeur voudrait savoir si un "
			"boyau de la mine y débouche. Allez voir, et dites ce que vous avez vu.",
			"inconnu", visite(GROTTE), {"dependance": "+"}, {"xp": 25, "cuivre": 150}),
	  offre("un_cristal_rendu_au_temple", "Un cristal rendu au temple",
			"Un cristal de mana jaune, rendu au temple plutôt que vendu. Chaque cristal qui revient aux Templiers "
			"leur permet d'espacer les descentes ; la Guilde, qui vit de leur nombre, n'aime pas ça.",
			"connu", collect("item:cristal_de_mana_jaune", 1), {"dependance": "++", "confiance": "+"},
			{"xp": 70, "cuivre": 0}, perdant=_perd(GAUTIER, {"interet": "-"}))],
	 None),
	(ELEONORE, "Paladins d'Auxerre (l'entrepôt et les convois)", CATHEDRALE, GERVAIS,
	 "« Dame Éléonore a-t-elle besoin de bras ? »",
	 "Gervais pose la caisse qu'il portait, sans effort, et s'essuie les mains sur son tablier. « Dame Éléonore est "
	 "sur la route, ou elle va y être. » Il tire une ardoise de sa ceinture, couverte de traits. « Mais elle me "
	 "laisse ce qui reste à faire. Il en reste toujours. »",
	 [offre("les_loups_de_la_route_de_lutecia", "Les loups de la route de Lutècia",
			"Une meute suit le convoi depuis deux voyages, à une portée de flèche, et attend qu'un mulet traîne. "
			"Dame Éléonore voudrait partir la prochaine fois sans escorte de loups.",
			"inconnu", kill("espece:loup", 3), {"respect": "+"}, {"xp": 35, "cuivre": 200}),
	  offre("des_peaux_pour_les_bats", "Des peaux pour les bâts",
			"Les bâts des mulets s'usent sur les caisses, et le cuir de sanglier tient deux fois plus longtemps. "
			"Gervais voudrait une carcasse entière ; le tanneur des remparts fera le reste.",
			"inconnu", collect("item:sanglier", 1), {"dependance": "+"}, {"xp": 30, "cuivre": 200}),
	  offre("le_manifeste_du_convoi", "Le manifeste du convoi",
			"Le registre scellé du dernier convoi, pour la Maison de Négoce de la Grève, à Lutècia : la Hanse "
			"conteste deux caisses. Dame Éléonore veut que le registre arrive avant la querelle.",
			"inconnu", transport(GREVE, [{"item": "item:Registre_scelle", "quantite": 1}], TROIS_JOURS),
			{"confiance": "+"}, {"xp": 45, "cuivre": 300}),
	  offre("de_la_cire_pour_les_sceaux", "De la cire pour les sceaux",
			"Les Templiers scellent les caisses à la sortie de la mine, et ne descendent qu'à leur rythme. Si "
			"l'entrepôt avait sa propre cire, les Paladins pourraient sceller eux-mêmes ce qui remonte, et partir "
			"plus souvent. Gervais en voudrait cinq bâtons.",
			"connu", collect("item:Cire_a_cacheter", 5), {"confiance": "++"}, {"xp": 55, "cuivre": 350},
			perdant=_perd(COMMANDEUR, {"interet": "-"}))],
	 [_souvenir(Q_CONVOI, {"respect": "+"})]),
	(GAUTIER, "Guilde des Aventuriers (le Bastion de l'Yonne)", COMPTOIR, BORIN,
	 "« Le maître a-t-il des affaires hors du tableau ? »",
	 "Borin se penche par-dessus le comptoir, regarde à droite, à gauche, et se redresse en riant. « Hors du "
	 "tableau ! Comme si Gautier avait des secrets. » Il sort pourtant un carnet de sous le comptoir. « Il en a "
	 "deux ou trois. Et il aime savoir qui les garde bien. »",
	 [offre("le_grand_sanglier_du_nord", "Le grand sanglier du nord",
			"Un grand sanglier a éventré deux chiens de chasse dans la forêt dense, et les nouveaux n'osent plus "
			"sortir par la porte nord. Le maître voudrait leur rendre leurs bois.",
			"inconnu", kill("espece:grand_sanglier", 1), {"respect": "+"}, {"xp": 50, "cuivre": 300}),
	  offre("la_preuve_par_les_gobelins", "La preuve par les gobelins",
			"Le conseil ne paie les battues que sur preuve. Le maître voudrait deux carcasses de gobelin à poser "
			"sur la table du comte, la prochaine fois qu'on lui dira que la forêt est calme.",
			"inconnu", collect("item:gobelin", 2), {"dependance": "+"}, {"xp": 35, "cuivre": 250}),
	  offre("les_parts_des_aventuriers", "Les parts des aventuriers",
			"Les Templiers tiennent le registre des descentes, et la Guilde ne le voit jamais. Le maître voudrait "
			"savoir combien d'équipes ils ont laissé descendre ce mois-ci. Montez les marches du temple-portail, "
			"et écoutez ce qu'on y dit.",
			"connu", visite(TEMPLE_PORTAIL), {"dette": "++"}, {"xp": 55, "cuivre": 350},
			perdant=_perd(COMMANDEUR, {"interet": "-"}))],
	 [_souvenir(Q_BUCHERONS, {"confiance": "+"})]),
	(MALAKOR, "Temple de Saint-Eusèbe", SAINT_EUSEBE, HERSENDE,
	 "« Le révérend aurait-il besoin de quelqu'un ? »",
	 "Hersende range la dernière chandelle dans sa boîte, à sa place, la mèche tournée du même côté que les "
	 "autres. « Le révérend ne demande jamais rien. Il attend qu'on propose. » Elle referme la boîte. « Je trouve "
	 "que c'est beaucoup demander aux gens. Alors je demande pour lui. »",
	 [offre("des_herbes_pour_les_mineurs", "Des herbes pour les mineurs",
			"Les aventuriers qui remontent de la mine toussent une poussière jaune, et c'est au temple qu'ils "
			"viennent tousser. Hersende voudrait six bottes d'herbes médicinales.",
			"inconnu", collect("item:Herbes_medicinales", 6), {"confiance": "+"}, {"xp": 30, "cuivre": 150}),
	  offre("une_veille_a_escolives", "Une veille à Escolives",
			"Le révérend envoie quelqu'un à Escolives à chaque saison, pour que le village sache qu'on ne l'a pas "
			"oublié. Personne ne veut plus y aller. Allez-y, et revenez dire comment on y dort.",
			"inconnu", visite(ESCOLIVES), {"respect": "+"}, {"xp": 30, "cuivre": 150}),
	  offre("ceux_qui_n_ont_pas_de_banc", "Ceux qui n'ont pas de banc",
			"Trois remèdes pour la charbonnière de l'est. Les charbonniers ne viennent pas au temple, et le "
			"révérend ne leur demande pas pourquoi. Le comte, lui, n'aime pas que le temple fasse crédit aux "
			"bois.",
			"connu", transport(CHARBONNIERE, [{"item": "item:remede", "quantite": 3}], DEUX_JOURS),
			{"confiance": "++"}, {"xp": 50, "cuivre": 300}, perdant=_perd(COMTE, {"interet": "-"}))],
	 None),
	(MAITRE_VENTE, "Les Bons Cousins (charbonniers des bois)", CHARBONNIERE, FANCHON,
	 "« Le Maître de la vente aurait-il du travail ? »",
	 "Fanchon crache dans ses mains noires, les frotte, et ne les blanchit pas. « Le Maître ne parle pas aux gens "
	 "de la ville. Il parle aux cousins. » Elle vous regarde de la tête aux pieds. « Toi, t'es pas cousin. Mais "
	 "t'as des bras, et les bras, ça se discute. »",
	 [offre("les_loups_des_meules", "Les loups des meules",
			"Une meule de charbon brûle dix jours, et il faut la veiller dix nuits. Cette saison, les loups viennent "
			"voir qui veille. Trois de moins, et les cousins dormiront une heure de plus.",
			"inconnu", kill("espece:loup", 3), {"dette": "+"}, {"xp": 35, "cuivre": 200}),
	  offre("qui_achete_les_eclats", "Qui achète les éclats",
			"La Couronne des Pierres Vives taille des éclats de cristal qu'aucun convoi n'a déclarés. Fanchon "
			"voudrait savoir qui les lui vend, s'il ne s'agit pas d'un cousin. Allez-y, et regardez.",
			"inconnu", visite(PIERRES_VIVES), {"dependance": "+"}, {"xp": 25, "cuivre": 150}),
	  offre("un_sac_de_charbon_pour_la_montagne", "Un sac de charbon pour la Montagne",
			"Un sac de charbon pour la Pesée Juste de la Montagne, à Lutècia. Au fond, sous la braise éteinte, "
			"un cristal jaune que le comte n'a pas taxé et que la Hanse n'a pas pesé. Quelqu'un l'attend là-bas, "
			"et ne vous posera pas de questions.",
			"connu", transport(MONTAGNE, [{"item": "item:cristal_de_mana_jaune", "quantite": 1}], TROIS_JOURS),
			{"confiance": "++"}, {"xp": 60, "cuivre": 600}, perdant=_perd(COMTE, {"interet": "-"}))],
	 [_souvenir(Q_BUCHERONS, {"confiance": "+"})]),
]


# ─── Intermédiaires neufs ───

def _pnj(id_, nom, race, vocation, description, noeuds):
	return {"_id": id_, "type": "pnj", "nom": nom, "race": race, "vocation": vocation,
			"portrait": PORTRAITS[id_], "description": description,
			"dialogue": {"noeud_depart": "accueil", "noeuds": noeuds}}


def josselin():
	return _pnj(JOSSELIN, "Josselin de Chablis", "hobbit", "lettre",
				"Chambellan du comte d'Auxerre : il tient les comptes de la taxe sur les cristaux, et la porte du "
				"comte. Méticuleux jusqu'à l'agacement ; il sait au denier près ce que chaque caisse rapporte, et à "
				"qui.", {
		"accueil": noeud(
			"Dans l'antichambre du palais, un hobbit en pourpoint gris aligne des jetons de compte sur un tapis "
			"vert, par piles de dix. Il ne lève pas les yeux. « Une seconde. Quarante-trois, quarante-quatre… » "
			"Une pile s'écroule. Il soupire, la remonte, puis seulement vous regarde. « Oui ? »",
			choix("morvan", "« J'ai rapporté la tête de la bête du Morvan. »", "morvan", condition=_faite(Q_DUN)),
			choix("jetons", "« Que comptez-vous ? »", "jetons"),
			choix("comte", "« Le comte, comment est-il ? »", "comte"),
			choix("mine", "« La mine fait vivre la ville, dit-on. »", "mine"),
			choix("partir", PARTIR, "fin")),
		"jetons": _retour(
			"« Des caisses. Une caisse, un jeton ; une taxe, un jeton rouge. » Il en montre un, rouge, qu'il fait "
			"rouler sur ses doigts. « Il en manque trois depuis le dernier convoi. Trois jetons, pas trois caisses. "
			"Enfin, j'espère. »"),
		"comte": noeud(
			"« Monseigneur est un homme juste. » Il le dit vite, comme une formule. « Il hérite d'une ville qui vit "
			"d'un trou dans la terre, et d'un conseil qui veut sa part du trou. » Il replace un jeton. « Moi, je "
			"compte. Ça évite d'avoir un avis. »",
			choix("conseil", "« Le conseil le gêne ? »", "conseil"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"conseil": _retour(
			"« Le conseil le reconnaît. C'est la coutume : le comte hérite, et le conseil reconnaît. » Il baisse "
			"la voix. « Ce qui veut dire qu'un jour, le conseil pourrait ne pas reconnaître. Personne ne le dit "
			"jamais. Tout le monde y pense à chaque séance. »"),
		"mine": _retour(
			"« La mine fait vivre la ville, et la taxe fait vivre le palais. » Il pose un jeton rouge sur une pile "
			"de dix. « Les aventuriers trouvent qu'elle est trop lourde, les Templiers qu'on descend trop souvent, "
			"et Lutècia fixe le prix de toute façon. » Il hausse les épaules. « Le comte est le seul à qui l'on "
			"reproche les trois. »"),
		"morvan": _retour(
			"Il cesse de compter. « Dun-les-Places. » Il cherche dans un registre, trouve une ligne, la souligne "
			"d'un trait d'ongle. « Les bergers du Morvan ont payé leur taxe de laine ce printemps, pour la première "
			"fois depuis trois ans. » Il referme le registre. « Je ne savais pas pourquoi. Maintenant, si. »"),
	})


def colin():
	return _pnj(COLIN, "Colin de Saint-Bris", "humain", "lettre",
				"Clerc des échevins d'Auxerre. Fils de vigneron, il a quitté les coteaux pour l'écritoire ; il "
				"connaît chaque marchand de la ville par son prénom, et chaque dette par son montant.", {
		"accueil": noeud(
			"Près de la fenêtre, un jeune homme aux doigts tachés d'encre et de vin taille une plume avec un "
			"couteau de vendangeur. Il vous fait signe d'approcher sans s'interrompre. « Vous venez pour le comte ? "
			"Il faudra attendre. Pour les échevins, c'est moi. On attend moins. »",
			choix("caisses", "« J'ai porté les caisses du Bastion, à mes débuts. »", "caisses",
				  condition=_faite(Q_CAISSES)),
			choix("echevins", "« Que font les échevins ? »", "echevins"),
			choix("mahaut", "« Dame Mahaut, qui est-ce ? »", "mahaut"),
			choix("mine", "« Et la mine, les échevins en disent quoi ? »", "mine"),
			choix("partir", PARTIR, "fin")),
		"echevins": _retour(
			"« Ils parlent pour ceux qui travaillent dans les murs : les vignerons, les tanneurs, les boulangers, "
			"les marchands du port. » Il souffle sur la pointe de sa plume. « Pas pour les bûcherons, ni pour les "
			"charbonniers. Ceux-là vivent dehors. Dehors, on ne vote pas. »"),
		"mahaut": noeud(
			"« Une naine qui a vendu du vin d'Irancy jusqu'à Rhemi, et qui a fait rire les crayeurs. » Il sourit. "
			"« Elle dit qu'une ville qui ne vend qu'une chose finit par appartenir à celui qui l'achète. »",
			choix("achete", "« Et qui l'achète ? »", "achete"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"achete": _retour(
			"« Lutècia. » Il pose la plume. « Tous les cristaux partent par le convoi, et c'est la Hanse qui dit "
			"combien ils valent, une fois arrivés. » Il reprend la plume. « Dame Mahaut voudrait qu'on le sache "
			"avant de partir. Le comte trouve que ce n'est pas l'affaire des échevins. »"),
		"mine": _retour(
			"« Les échevins ne descendent pas à la mine. Ils achètent ce qu'elle fait vivre. » Il compte sur ses "
			"doigts. « La taxe du comte paie le palais. Les parts des aventuriers paient les tavernes. Le prix de "
			"Lutècia paie… Lutècia. » Il replie la main. « Dame Mahaut voudrait que le dernier doigt revienne un "
			"peu à Auxerre. »"),
		"caisses": _retour(
			"Il rit. « La viande de Borin ! Tout Auxerre a commencé par là, ou presque. » Il tapote son écritoire. "
			"« Le boucher l'a portée au registre des échevins, figurez-vous : livrée à l'heure, rien de gâté. C'est "
			"peu de chose. Les échevins aiment les gens qui commencent par peu de chose. »"),
	})


def gervais():
	return _pnj(GERVAIS, "Gervais d'Appoigny", "ogre", "paladin",
				"Garde-magasin de l'entrepôt des Paladins, sous la cathédrale Saint-Étienne : c'est lui qui range "
				"les caisses de cristaux entre deux convois. Patient, lent, et plus attentif qu'on ne le croit.", {
		"accueil": noeud(
			"Au fond de la nef, un ogre en tablier de cuir sur une cotte de mailles empile des caisses scellées, "
			"chacune soulevée comme une miche de pain. Il en tourne une pour que le sceau regarde la porte, comme "
			"les autres. « Doucement, par là. Les caisses n'aiment pas qu'on les bouscule. »",
			choix("convoi", "« J'ai fait la route de Lutècia avec le convoi. »", "convoi",
				  condition=_faite(Q_CONVOI)),
			choix("caisses", "« Pourquoi tourner les sceaux vers la porte ? »", "caisses"),
			choix("eleonore", "« Dame Éléonore commande ici ? »", "eleonore"),
			choix("mine", "« Tout cela vient de la mine ? »", "mine"),
			choix("partir", PARTIR, "fin")),
		"caisses": _retour(
			"« Pour voir d'un coup d'œil si on en a ouvert une. » Il passe un gros doigt sur un sceau, sans "
			"appuyer. « Les Templiers scellent en bas, Frère Martin compte en haut, et moi je regarde entre les "
			"deux. C'est entre les deux que les choses disparaissent, d'habitude. »"),
		"eleonore": noeud(
			"« Elle commande les convois. Ici, elle passe. » Il pose une caisse. « Elle ne parle pas beaucoup. "
			"Quand elle dit qu'on part demain, on part demain, même s'il pleut des loups. »",
			choix("pressee", "« Elle voudrait partir plus souvent ? »", "pressee"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"pressee": _retour(
			"Il réfléchit, longtemps. « Elle voudrait que les caisses ne dorment pas ici. » Il regarde la pile. "
			"« Une caisse qui dort, c'est une caisse qu'on regarde. Les Templiers descendent à leur rythme, et nous "
			"partons quand il y a de quoi partir. Alors on attend. Elle n'aime pas attendre. »"),
		"mine": _retour(
			"« Tout. » Il soulève une caisse d'une main, la soupèse, la repose. « Le comte en prend sa part à la "
			"porte, la Guilde aux aventuriers, les Templiers comptent qui descend, et Lutècia dit le prix à "
			"l'arrivée. » Il hausse ses énormes épaules. « Les Paladins, eux, portent. On ne nous demande jamais "
			"notre avis sur ce qu'on porte. »"),
		"convoi": _retour(
			"Il s'arrête, une caisse dans les bras. « Vous étiez de celui-là. » Il la pose, plus doucement encore "
			"que les autres. « Frère Martin a écrit votre nom au registre de route, à côté de celui des mulets. » "
			"Un temps. « Chez lui, c'est un compliment. »"),
	})


def hersende():
	return _pnj(HERSENDE, "Hersende de Courson", "elfe", "pretre",
				"Sacristine du temple de Saint-Eusèbe, sous le révérend Malakor. Elle range, elle compte les "
				"chandelles, elle écoute ceux qui viennent tousser ou pleurer sur les marches ; elle n'oublie "
				"personne qui n'est pas venu.", {
		"accueil": noeud(
			"Sur les marches du temple, une elfe aux cheveux gris tirés sous un voile gratte la cire tombée d'un "
			"chandelier avec l'ongle du pouce. Elle met chaque copeau dans un pot. « On la refond. Une chandelle, "
			"c'est trois prières, si l'on ne gâche rien. »",
			choix("escolives", "« Je suis allé à Escolives, à la crypte. »", "escolives",
				  condition=_faite(Q_ESCOLIVES)),
			choix("cire", "« Vous gardez toute la cire ? »", "cire"),
			choix("malakor", "« Le révérend est là ? »", "malakor"),
			choix("mine", "« Les mineurs viennent ici ? »", "mine"),
			choix("partir", PARTIR, "fin")),
		"cire": _retour(
			"« Toute. » Elle montre le pot, presque plein. « Le temple n'a pas de taxe, lui. Il a ce qu'on lui "
			"laisse. » Elle gratte un autre copeau. « Les échevins donnent quand il pleut, le comte à la fête du "
			"saint, et les charbonniers jamais. Ils n'entrent pas. Mais ils laissent du bois au pied des marches, "
			"l'hiver. »"),
		"malakor": noeud(
			"« Il est là, ou sur les autres marches. Il change de marches comme d'autres changent d'avis. » Elle "
			"sourit à peine. « Il écoute tout le monde. Il ne prend parti pour personne. »",
			choix("parti", "« Jamais ? »", "parti"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"parti": _retour(
			"Elle repose le chandelier. « Une fois. Le comte voulait qu'on refuse le seuil aux charbonniers, à "
			"cause de ce qui sort des bois. Le révérend a répondu qu'un seuil qu'on refuse à quelqu'un n'est plus "
			"un seuil, c'est une porte. » Elle reprend son pot. « Le comte n'est plus venu à la fête du saint, "
			"cette année-là. »"),
		"mine": _retour(
			"« Ceux qui remontent, oui. Ils toussent jaune. » Elle tapote sa poitrine. « Le comte compte les "
			"caisses, la Guilde les parts, les Templiers ceux qui descendent. » Elle range le pot sous son bras. "
			"« Personne ne compte ceux qui toussent. Alors je les compte, moi. Il y en a plus qu'avant. »"),
		"escolives": _retour(
			"Ses mains s'arrêtent sur le chandelier. « Perrine Vaudin vient encore ici. Elle allume une chandelle "
			"pour Jehan, une seule, et elle reste jusqu'à ce qu'elle soit finie. » Elle regarde la cire dans le "
			"pot. « Celle-là, je ne la refonds pas. »"),
	})


def fanchon():
	return _pnj(FANCHON, "Fanchon « la Suie »", "hobbit", "forestier",
				"Charbonnière des Bons Cousins, à la charbonnière de l'est. Elle veille les meules, ouvre et ferme "
				"la « vente » aux cousins de passage, et fait sortir des bois des sacs de charbon qui ne contiennent "
				"pas que du charbon.", {
		"accueil": noeud(
			"Au bord d'une clairière enfumée, une hobbit couverte de suie jusqu'aux sourcils tasse de la terre sur "
			"le flanc d'une meule qui fume. Elle vous a vu avant que vous ne la voyiez. Elle tape trois fois de la "
			"pelle sur une souche, attend, et ne reçoit pas de réponse. « Pas cousin, donc. Qu'est-ce que tu "
			"veux ? »",
			choix("bucherons", "« J'ai ramené les bûcherons de la grotte du nord. »", "bucherons",
				  condition=_faite(Q_BUCHERONS)),
			choix("souche", "« Pourquoi trois coups ? »", "souche"),
			choix("cousins", "« Les Bons Cousins, qui sont-ils ? »", "cousins"),
			choix("mine", "« Et la mine, ça vous regarde ? »", "mine"),
			choix("partir", PARTIR, "fin")),
		"souche": _retour(
			"« Un cousin répond par deux. » Elle rit, d'un rire de gorge enroué par la fumée. « Ou par autre "
			"chose, ça change à chaque lune. Tu croyais que j'allais te le dire ? » Elle retourne à sa meule. "
			"« Un cousin, on lui donne le feu, le pain et un toit de branches, n'importe où dans les bois. Les "
			"autres, on leur donne du charbon. Contre de l'argent. »"),
		"cousins": noeud(
			"« Ceux qui vivent dehors. » Elle désigne les arbres d'un geste large. « Bûcherons, charbonniers, "
			"écorceurs. Le conseil ne nous connaît pas, alors on se connaît entre nous. » Elle crache dans la "
			"cendre. « La vente se tient où le Maître veut. Moi, je garde celle-ci. »",
			choix("maitre", "« Qui est le Maître ? »", "maitre"),
			choix("autre", "« Autre chose. »", "accueil"), choix("partir", PARTIR, "fin")),
		"maitre": _retour(
			"« Le Maître. » Elle tasse la terre, deux fois plus fort. « Il ne vient pas en ville, et la ville ne "
			"vient pas à lui. » Un temps. « Il ne commande rien à personne, si c'est ce que tu crois. Il dit où "
			"est la vente, et qui en est. C'est tout. Les cousins font le reste. »"),
		"mine": _retour(
			"« La mine ? » Elle appuie sur sa pelle. « Le comte prend sa taxe, Lutècia dit son prix, la Guilde "
			"paie ses gars, les Templiers comptent. » Elle montre la meule. « Et nous, on fait le charbon de leurs "
			"forges, et on n'a pas une place au conseil. » Elle hausse les épaules. « Alors un sac de charbon, des "
			"fois, ça pèse un peu plus que du charbon. Faut bien que quelque chose nous revienne. »"),
		"bucherons": _retour(
			"Elle pose la pelle. Pour la première fois, elle vous regarde sans calculer. « Étienne Morel, c'est le "
			"cousin de mon homme. Il boite, maintenant, mais il boite chez lui. » Elle tape deux coups sur la "
			"souche, du plat de la main. « Ça, tu ne sais pas ce que ça veut dire. Ça ne fait rien. Moi, je le "
			"sais. »"),
	})


# Livraisons reçues par les intermédiaires neufs : (doc, réplique, nœud livre, nœud incomplet).
LIVRAISONS = {
	FANCHON: ("« On m'a confié quelque chose pour la charbonnière. »",
			  "Fanchon ouvre le paquet sur ses genoux, renifle, referme. « {donneur}. » Elle le range sous une "
			  "bâche, à l'abri de la fumée. « On n'oubliera pas qui l'a porté jusqu'ici. Ça non plus, ça ne se dit "
			  "pas en ville. »",
			  "Elle compte, recompte, et vous tend le paquet de nouveau. « Il en manque. Les bois sont loin pour "
			  "faire la route à moitié. Reviens avec le reste. »"),
}


def avec_livraison(doc, label, livre, incomplet):
	"""Réplique « livrer » (flag `transport_a_livrer`) + nœuds livre / incomplet ; services fusionnés."""
	depart = doc["dialogue"]["noeud_depart"]
	V.ajouter_choix(doc, depart, [choix("livrer", label, condition={"transport_a_livrer": True},
										 action={"service": "transport", "op": "livrer"})])
	n = doc["dialogue"]["noeuds"]
	n["livraison_recue"] = noeud(livre, choix("fin", "(Prendre congé.)", "fin"))
	n["livraison_incomplete"] = noeud(incomplet, choix("fin", "(Prendre congé.)", "fin"))
	transport_srv = doc.setdefault("services", {}).setdefault("transport", {})
	transport_srv.setdefault("noeuds", {}).update({"livre": "livraison_recue", "incomplet": "livraison_incomplete"})
	return doc


# ─── Retouches des intermédiaires relus ───

def _avant_depart(choix_, nouveau):
	"""`nouveau` inséré juste avant le premier choix SANS condition qui mène à `fin` (le départ) — Borin finit
	par « renseignement », pas par son départ ; à défaut, avant le dernier choix."""
	choix_ = [c for c in choix_ if c.get("id") != nouveau["id"]]
	i = next((k for k, c in enumerate(choix_) if c.get("next") == "fin" and not c.get("condition")),
			 len(choix_) - 1)
	return choix_[:i] + [nouveau] + choix_[i:]


def avec_antichambre(base, pid, replique, reponse):
	"""IL.pnj_avec_antichambre, la réplique replacée juste avant le départ (idempotent)."""
	doc = IL.pnj_avec_antichambre(base, pid, replique, reponse)
	n = doc["dialogue"]["noeuds"][doc["dialogue"]["noeud_depart"]]
	ouvrant = next(c for c in n["choix"] if c.get("id") == "antichambre")
	n["choix"] = _avant_depart(n["choix"], ouvrant)
	return doc


# Lecture du partage de la mine par les intermédiaires relus.
LECTURES_MINE = {
	BORIN: ("« La mine, la Guilde y gagne quoi ? »",
			"Borin compte sur ses doigts boudinés. « Le comte prend sa taxe à la porte. Les Templiers décident qui "
			"descend, et quand. Lutècia dit le prix une fois les caisses arrivées. » Il lui reste deux doigts. "
			"« Et la Guilde paie ceux qui descendent, avec ce qui reste. Sans nous, la mine déborde, et ils le "
			"savent tous. » Il replie les deux doigts. « Ils l'oublient juste un peu, entre deux débordements. »"),
	DOURDAN: ("« On dit que la mine fait des jaloux. »",
			  "« La mine fait des comptes. » Il ne quitte pas l'entrée des yeux. « Le comte compte sa taxe, la "
			  "Guilde ses parts, les marchands de Lutècia leur prix. Nous, nous comptons ceux qui descendent, et "
			  "ceux qui remontent. » Sa main se resserre sur le pommeau. « C'est le seul compte où l'on ne veut "
			  "pas de profit. »"),
}


def avec_lecture_mine(doc, label, texte):
	n = doc["dialogue"]["noeuds"]
	depart = doc["dialogue"]["noeud_depart"]
	n[depart]["choix"] = _avant_depart(n[depart]["choix"], choix("mine_lecture", label, "mine_lecture"))
	n["mine_lecture"] = noeud(texte, choix("autre", "« Autre chose. »", depart), choix("partir", PARTIR, "fin"))
	return doc


def avec_presence(doc, presence):
	"""Présence ajoutée à la FIN de la liste du lieu relu : pnj[0] ne change pas. Déjà posée, elle reste telle
	quelle, à sa place : un lot plus récent a pu en poser d'autres après elle."""
	if not any(p.get("character") == presence["character"] for p in doc.get("pnj") or []):
		doc["pnj"] = [*(doc.get("pnj") or []), dict(presence)]
	return doc


def _presence(id_, nom, description):
	return {"character": id_, "nom": nom, "portrait": PORTRAITS[id_], "probabilite": 1, "description": description}


P_JOSSELIN = _presence(JOSSELIN, "Josselin de Chablis",
					   "Un hobbit en pourpoint gris qui aligne des jetons de compte sur un tapis vert.")
P_COLIN = _presence(COLIN, "Colin de Saint-Bris",
					"Un jeune homme aux doigts tachés d'encre et de vin, qui taille une plume près de la fenêtre.")
P_GERVAIS = _presence(GERVAIS, "Gervais d'Appoigny",
					  "Un ogre en tablier de cuir qui empile des caisses scellées au fond de la nef.")
P_HERSENDE = _presence(HERSENDE, "Hersende de Courson",
					   "Une elfe aux cheveux gris sous un voile, qui gratte la cire d'un chandelier sur les marches.")
P_FANCHON = _presence(FANCHON, "Fanchon « la Suie »",
					  "Une hobbit couverte de suie qui tasse de la terre sur le flanc d'une meule fumante.")
PRESENCES_RELUES = {CATHEDRALE: P_GERVAIS, SAINT_EUSEBE: P_HERSENDE}


# ─── Lieux neufs et portes ───

def lieux_neufs():
	def _lieu(id_, label, presences, texte):
		return {"_id": id_, "type": "lieu", "label": label, "image": IMAGES_LIEUX[id_], "categorie": CATEGORIES[id_],
				"lieu_parent": AUXERRE, "texte": texte, "pnj": [dict(p) for p in presences]}
	return [
		_lieu(PALAIS, "Le palais comtal", [P_JOSSELIN, P_COLIN],
			  "Une grande salle aux poutres peintes, près de la Tour de l'Horloge, où le comte tient son conseil. "
			  "D'un côté, la porte du comte, fermée ; de l'autre, la table des échevins, couverte de registres. "
			  "Entre les deux, un banc où l'on attend, et que personne n'a jamais trouvé confortable."),
		_lieu(CHARBONNIERE, "La charbonnière des Bons Cousins", [P_FANCHON],
			  "Une clairière au cœur de la forêt de l'est, hors les murs, où fument des meules de bois couvertes de "
			  "terre. Des huttes de branches, des sacs empilés sous une bâche, une souche où l'on frappe avant "
			  "d'entrer. Ici se tient la « vente » des Bons Cousins, quand le Maître la veut ici."),
	]


def liens():
	return [{"_id": f"link:{lieu.split(':', 1)[1]}_to_auxerre", "type": "connection",
			 "nodes": [{"lieu": AUXERRE, "pos": list(POSITIONS[lieu])}, {"lieu": lieu, "pos": [0, 0]}],
			 "metadata": {"type": CATEGORIES[lieu], "status": "ouvert"}} for lieu in (PALAIS, CHARBONNIERE)]


def doc_personnalite(par_id, pid, siege, lieu, interm, offres, souvenirs):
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
	bloc = {"siege": siege, "cite": AUXERRE, "antichambre": lieu, "intermediaire": interm, "offres": offres}
	if souvenirs:
		bloc["souvenirs"] = [dict(s) for s in souvenirs]
	doc["influence"] = bloc
	return doc


def generer(par_id):
	"""Tous les docs voulus (neufs ou relus), avant filtrage au delta. Refuse ce qui manque au dump."""
	requis = (AUXERRE, COMPTOIR, TEMPLE_PORTAIL, CATHEDRALE, SAINT_EUSEBE, GROTTE, PIERRES_VIVES, ESCOLIVES,
			  DUN, GREVE, PARVIS, MONTAGNE, DOURDAN, BORIN, HANSE) + RELUES
	manquants = [i for i in requis if i not in par_id]
	offres_dump = IM.offres_ecrites(par_id)
	manquants += [q for q in QUETES_CITEES if q not in offres_dump]
	if manquants:
		raise SystemExit("ERREUR : absents du dump : " + ", ".join(manquants))
	for i in (JOSSELIN, COLIN, GERVAIS, HERSENDE, FANCHON) + tuple(IDENTITES):
		if i in par_id and par_id[i].get("type") != "pnj":
			raise SystemExit(f"collision d'_id : {i}")
	for i in (PALAIS, CHARBONNIERE):
		if i in par_id and par_id[i].get("type") != "lieu":
			raise SystemExit(f"collision d'_id : {i}")
	neufs = {d["_id"]: d for d in lieux_neufs() + liens() + [josselin(), colin(), gervais(), hersende(), fanchon()]}
	for i, (label, livre, incomplet) in LIVRAISONS.items():
		avec_livraison(neufs[i], label, livre, incomplet)
	relus = {}

	def relu(i):
		if i not in relus:
			relus[i] = sans_rev(par_id[i])
		return relus[i]

	persos = []
	for pid, siege, lieu, interm, replique, reponse, offres_, souvenirs in PERSONNALITES:
		doc = doc_personnalite(par_id, pid, siege, lieu, interm, offres_, souvenirs)
		relus[pid] = doc
		persos.append(doc)
		base = neufs[interm] if interm in neufs else relu(interm)
		avec = avec_antichambre(base, pid, replique, reponse)
		if interm in neufs:
			neufs[interm] = avec
		else:
			relus[interm] = avec
	for i, (label, texte) in LECTURES_MINE.items():
		avec_lecture_mine(relu(i), label, texte)
	for lieu, presence in PRESENCES_RELUES.items():
		avec_presence(relu(lieu), presence)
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


def _cellule_libre(par_id, lieu, pos):
	"""La porte tombe-t-elle dans la carte, sur une case qu'aucune autre connexion n'occupe ?"""
	carte = par_id[AUXERRE]
	x, y = pos
	if not (0 <= x < carte["dimensions"]["x"] and 0 <= y < carte["dimensions"]["y"]):
		return False
	for d in par_id.values():
		if d.get("type") == "connection" and d["_id"] != f"link:{lieu.split(':', 1)[1]}_to_auxerre":
			if any(n.get("lieu") == AUXERRE and list(n.get("pos") or []) == list(pos) for n in d["nodes"]):
				return False
	return True


def verifier(par_id, docs, persos):
	"""Refuse ce qui casserait en jeu sans symptôme. On contrôle le monde APRÈS import."""
	monde = dict(par_id, **{d["_id"]: d for d in docs})
	fautes = []
	for doc in persos:
		fautes += [f"{doc['_id']} : {f}" for f in influence.fautes_personnalite(doc)]
		b = doc["influence"]
		lieu = monde.get(b["antichambre"]) or {}
		posts = [p for p in lieu.get("pnj") or [] if p.get("character") == b["intermediaire"]]
		if not posts:
			fautes.append(f"{doc['_id']} : {b['intermediaire']} n'est pas posté à {b['antichambre']}")
		elif any(p.get("conditions") or p.get("probabilite", 1) < 1 for p in posts):
			fautes.append(f"{doc['_id']} : {b['intermediaire']} n'est pas toujours là ({b['antichambre']})")
		for tpl in b["offres"]:
			obj = tpl["objectif"]
			ids = [obj.get("cible"), obj.get("destination")] + [c["item"] for c in obj.get("cargaison") or []]
			fautes += [f"{tpl['cle']} : {i} absent du dump" for i in filter(None, ids) if i not in monde]
			if obj["type"] == "transport" and not _peut_recevoir(monde, obj["destination"]):
				fautes.append(f"{tpl['cle']} : personne ne reçoit de livraison à {obj['destination']}")
			if obj["type"] == "visite" and (monde.get(obj["cible"]) or {}).get("acces"):
				fautes.append(f"{tpl['cle']} : {obj['cible']} est gardé (bloc `acces`)")
			perdant = (tpl.get("perdant") or {}).get("personnalite")
			if perdant and not influence.est_personnalite(monde.get(perdant)):
				fautes.append(f"{tpl['cle']} : le perdant {perdant} n'est pas une personnalité")
	for lieu, pos in POSITIONS.items():
		if not _cellule_libre(par_id, lieu, pos):
			fautes.append(f"{lieu} : porte {pos} hors carte ou déjà prise")
	fautes += V.controler(docs, par_id)
	for id_, nom in PORTRAITS.items():
		if not os.path.exists(os.path.join(RACINE, "templates", "resources", "pnj", nom)):
			fautes.append(f"{id_} : portrait absent ({nom})")
	for id_, nom in IMAGES_LIEUX.items():
		if not os.path.exists(os.path.join(RACINE, "templates", "resources", "towns", nom)):
			fautes.append(f"{id_} : portrait absent (image de lieu {nom})")
	for lieu in PRESENCES_RELUES:
		avant = par_id[lieu].get("pnj") or []
		apres = monde[lieu].get("pnj") or []
		if avant and apres[:len(avant)] != avant:
			fautes.append(f"{lieu} : présences existantes modifiées")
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
	docs, persos = generer(par_id)
	fautes = verifier(par_id, docs, persos)
	if attendues:
		manquantes = [f for f in fautes if "portrait absent" in f]
		fautes = [f for f in fautes if f not in manquantes]
		if manquantes:
			print(f"⚠️ {len(manquantes)} image(s) encore attendue(s) : dev/gen_images_influence_auxerre.py avancer")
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
