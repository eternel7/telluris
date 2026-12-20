"""Bois de fabrication (pur, sans import) — `docs/plan_bois.md`, choix de l'Auteur du 20/12/2026.

Relu par DEUX générateurs :
  · dev/gen_fabrication_matieres.py : sa table `MATIERES` est la vérité des blocs `fabrication` ;
    les bois y entrent par `entrees_fabrication`, sinon sa relance les listerait en orphelins ;
  · dev/gen_bois_fabrication.py : crée les bois des légendes, pose les blocs, corrige `peu commun`.

Règles (Auteur, 20/12/2026) :
  · un bois des légendes est une PIÈCE UNIQUE (aucune chaîne de découpe : nul n'abat l'arbre-monde),
    tag `bois` (famille : un seul bois par pièce), sans essence ni `source_espece` ;
  · une essence ordinaire n'apporte que si elle est peu commune ou rare, et seulement par son RONDIN ;
  · familles de pièces : arc, arbalète, catalyseur, arme d'HAST (`fabrication_hast`, lu sur le tag
    `hast` de l'arme), bouclier (`fabrication_bouclier`, sous-catégorie des boucliers), et
    instrument (`fabrication_instrument`) pour les bois de luthier. Jamais `fabrication_arme` ni
    `fabrication_armure` : ni épée de cèdre, ni capuchon de cèdre.

Palier (1 à 5) = celui de `gen_fabrication_matieres.PALIERS`, aligné sur la rareté de l'item :
budget de points, facteur de `valeur` et rareté produite en découlent (`_matiere`).
"""

ARC, ARBALETE, CATALYSEUR = "fabrication_arc", "fabrication_arbalete", "fabrication_catalyseur"
HAST, BOUCLIER, INSTRUMENT = "fabrication_hast", "fabrication_bouclier", "fabrication_instrument"

PALIER_DE_RARETE = {"commun": 1, "peu_commun": 2, "rare": 3, "tres_rare": 4, "legendaire": 5}

# ── Essences ordinaires : le RONDIN apporte (rareté relue au dump) ──────────────────
# id du rondin → (nom de variante, tags, modificateurs)
ESSENCES = {
	# peu communes (palier 2)
	"item:Rondin_de_Acajou": ("en acajou", [BOUCLIER], {"bonus_pa": 2, "bonus": {"R": 1}}),
	"item:Rondin_de_Arganier": ("en arganier", [HAST], {"bonus_degats": 2, "bonus": {"F": 1}}),
	"item:Rondin_de_Aulne": ("en aulne", [BOUCLIER], {"bonus_pa": 2, "bonus": {"Vol": 1}}),
	"item:Rondin_de_Caroubier": ("en caroubier", [CATALYSEUR], {"bonus_pm": 4, "bonus": {"Vol": 1}}),
	"item:Rondin_de_Chataignier": ("en châtaignier", [HAST, BOUCLIER],
								   {"bonus_degats": 1, "bonus_pa": 1, "bonus": {"R": 1}}),
	"item:Rondin_de_Doum": ("en doum", [BOUCLIER], {"bonus_pa": 2, "bonus": {"Ag": 1}, "poids": {"facteur": 0.95}}),
	"item:Rondin_de_Ebene": ("en ébène", [CATALYSEUR, INSTRUMENT], {"bonus_pm": 4, "bonus": {"Int": 1}}),
	"item:Rondin_de_If": ("en if", [ARC, ARBALETE], {"bonus_degats": 2, "bonus_cc": 1}),
	"item:Rondin_de_Iroko": ("en iroko", [BOUCLIER, HAST], {"bonus_pa": 2, "bonus": {"R": 1}}),
	"item:Rondin_de_Merisier": ("en merisier", [ARC, INSTRUMENT],
								{"bonus_degats": 1, "bonus_initiative": 1, "bonus": {"Cha": 1}}),
	"item:Rondin_de_Orme": ("en orme", [BOUCLIER], {"bonus_pa": 2, "bonus": {"F": 1}}),
	"item:Rondin_de_Peuplier": ("en peuplier", [BOUCLIER], {"bonus_pa": 2, "bonus": {"Ag": 1}, "poids": {"facteur": 0.9}}),
	"item:Rondin_de_Pin_cembro": ("en pin cembro", [CATALYSEUR], {"bonus_pm": 4, "bonus": {"Vol": 1}}),
	"item:Rondin_de_Saule": ("en saule", [BOUCLIER], {"bonus_pa": 2, "bonus": {"Ag": 1}, "poids": {"facteur": 0.9}}),
	"item:Rondin_de_Sycomore": ("en sycomore", [CATALYSEUR], {"bonus_pv": 4, "bonus": {"Vol": 1}}),
	"item:Rondin_de_Teck": ("en teck", [BOUCLIER], {"bonus_pa": 2, "bonus": {"R": 1}}),
	"item:Rondin_de_Tremble": ("en tremble", [BOUCLIER, ARC], {"bonus_pa": 1, "bonus_initiative": 1, "bonus": {"Ag": 1}}),
	# rares (palier 3)
	"item:Rondin_de_Alisier": ("en alisier", [ARBALETE, ARC], {"bonus_degats": 3, "bonus_cc": 2, "bonus": {"Ag": 1}}),
	"item:Rondin_de_Palissandre": ("en palissandre", [INSTRUMENT, CATALYSEUR],
								   {"bonus_pm": 4, "bonus": {"Cha": 3, "Int": 1}}),
	"item:Rondin_de_Santal": ("en santal", [CATALYSEUR], {"bonus_pm": 6, "bonus": {"Vol": 3}}),
}

# ── Bois des légendes : pièces uniques, créées par dev/gen_bois_fabrication.py ─────
# id → (nom, icône, rareté, poids kg, valeur, tags, nom de variante, modificateurs, description)
LEGENDES = {
	# Nord et monde celtique
	"item:Rameau_du_Frene_d_Yggdrasil": (
		"Rameau du Frêne d'Yggdrasil", "🌳", "legendaire", 1.5, [{"or": 30}], [CATALYSEUR, HAST],
		"du Frêne-Monde", {"bonus_pm": 16, "bonus_degats": 2, "bonus": {"Vol": 3, "Int": 3}},
		"Un rameau gris, couvert d'une rosée qui ne sèche pas. Les scaldes disent que l'arbre porte "
		"les mondes et que trois fileuses l'arrosent, chaque matin, à l'eau d'un puits. Posé sur une "
		"table, il penche toujours vers le nord."),
	"item:Branche_de_chene_de_Broceliande": (
		"Branche de chêne de Brocéliande", "🌳", "tres_rare", 2, [{"or": 8}], [CATALYSEUR],
		"de Brocéliande", {"bonus_pm": 10, "bonus": {"Int": 3, "Vol": 2}},
		"Bois noueux, l'écorce mangée de mousse. Les bûcherons de la forêt bretonne ne coupent pas ces "
		"chênes-là : on raconte qu'une dame y tient un enchanteur captif, dans un cercle d'air que nul "
		"ne voit."),
	"item:Branche_du_pommier_d_Avalon": (
		"Branche du pommier d'Avalon", "🍎", "legendaire", 1.2, [{"or": 30}], [ARC, CATALYSEUR],
		"d'Avalon", {"bonus_pv": 12, "bonus_pm": 6, "bonus_degats": 2, "bonus": {"Ch": 3}},
		"Une branche souple, encore fleurie de blanc. Sur l'île des pommes, disent les conteurs de "
		"Camelot, on porta un roi blessé, et nul ne sait s'il y dort ou s'il y est mort. La sève "
		"sent la pomme mûre en plein hiver."),
	"item:Baton_de_sorbier": (
		"Bâton de sorbier", "🌿", "rare", 1.5, [{"or": 3}], [BOUCLIER, CATALYSEUR],
		"de sorbier", {"bonus_pa": 2, "bonus_pm": 2, "bonus": {"Vol": 3}},
		"Bois clair aux baies rouges séchées encore attachées. Dans les fermes des îles du Nord, on "
		"cloue une croix de sorbier au-dessus de l'étable : les bêtes y dorment sans que personne "
		"vienne les ensorceler."),
	# Méditerranée et Proche-Orient
	"item:Poutre_de_cedre_de_Humbaba": (
		"Poutre de cèdre de Humbaba", "🌲", "tres_rare", 4, [{"or": 8}], [HAST, BOUCLIER],
		"de la forêt des Cèdres", {"bonus_degats": 3, "bonus_pa": 3, "bonus": {"F": 2, "R": 2}},
		"Un bois rouge qui embaume encore la résine. Il vient de la forêt des Cèdres, que gardait "
		"Humbaba et où Gilgamesh entra avec Enkidu. Les charpentiers d'Uruk en ont fait des portes ; "
		"aucune n'a pourri."),
	"item:Rameau_de_l_olivier_ardent": (
		"Rameau de l'olivier ardent", "🔥", "legendaire", 1, [{"or": 30}], [CATALYSEUR, HAST],
		"de l'olivier ardent", {"bonus_pm": 12, "bonus_degats": 2, "bonus": {"Vol": 3, "Cha": 3}},
		"Le rameau est chaud au toucher, et une flamme pâle court sur ses feuilles sans les noircir. "
		"Au temple de Tyr, l'olivier de Melqart brûle ainsi depuis la fondation de la cité. Les "
		"prêtres disent qu'il ne donne pas ses branches : il les laisse tomber."),
	"item:Branche_du_chene_de_Dodone": (
		"Branche du chêne de Dodone", "🌳", "tres_rare", 2, [{"or": 8}], [CATALYSEUR],
		"de Dodone", {"bonus_pm": 8, "bonus": {"Int": 2, "Cha": 2, "Vol": 1}},
		"Quand le vent passe, ses feuilles froissent quelque chose qui ressemble à des mots. À Dodone, "
		"les prêtresses écoutaient le chêne pour répondre aux pèlerins ; on raconte qu'une poutre "
		"tirée de lui parlait encore à la proue d'un navire."),
	"item:Rameau_de_laurier_de_Daphne": (
		"Rameau de laurier de Daphné", "🌿", "rare", 0.8, [{"or": 3}], [ARC, CATALYSEUR],
		"de Daphné", {"bonus_cc": 2, "bonus_pm": 4, "bonus": {"Cha": 2}},
		"Les feuilles, froissées, sentent l'amande amère. Une nymphe, dit-on, fuyait un archer divin et "
		"se fit laurier pour ne pas être prise ; depuis, il couronne les vainqueurs, et les archers de "
		"Delphes n'en tirent jamais à la légère."),
	# Égypte, Afrique, Déluge
	"item:Branche_du_persea_d_Heliopolis": (
		"Branche du perséa d'Héliopolis", "📜", "legendaire", 1, [{"or": 30}], [CATALYSEUR],
		"du perséa d'Héliopolis", {"bonus_pm": 18, "bonus": {"Int": 4, "Vol": 2}},
		"Sur chaque feuille, une ligne de signes fins, comme écrite au calame. À Héliopolis, Thot "
		"inscrivait sur l'arbre Ished le nom des rois et la longueur de leur règne. Les scribes "
		"d'Alexandrie jurent que les lignes changent quand on ne les regarde pas."),
	"item:Planchette_d_acacia_de_Shittim": (
		"Planchette d'acacia de Shittim", "🪵", "rare", 2.5, [{"or": 3}], [BOUCLIER],
		"de Shittim", {"bonus_pa": 3, "bonus": {"R": 3}},
		"Un bois brun-orangé, si dur que le clou s'y tord. C'est l'acacia du désert dont on fit, dit-on, "
		"le coffre de l'Arche qui dort au donjon d'Aksoum ; il ne pourrit ni ne se fend, même sous le "
		"sable."),
	"item:Membrure_de_bois_de_gopher": (
		"Membrure de bois de gopher", "⛵", "tres_rare", 4, [{"or": 8}], [BOUCLIER, HAST],
		"de l'arche", {"bonus_pa": 3, "bonus_pv": 8, "bonus": {"R": 3}},
		"Une côte courbe, noire de poix, que nulle eau n'a jamais traversée. Chaque peuple garde son "
		"survivant du Déluge et sa barque ; le bois de celle-ci n'a pas de nom ailleurs que dans les "
		"vieux récits. Les charpentiers de Venise s'arrêtent de parler quand ils la voient."),
	"item:Branche_du_sycomore_de_Nout": (
		"Branche du sycomore de Nout", "🌳", "rare", 1.5, [{"or": 3}], [CATALYSEUR],
		"de Nout", {"bonus_pv": 8, "bonus": {"Vol": 1, "Cha": 1}},
		"Une branche laiteuse, dont la sève perle encore à la coupe. Dans les tombes d'Abou Simbel, on "
		"peint une déesse qui sort du sycomore et tend aux morts l'eau et le pain. Les embaumeurs en "
		"gardent un rameau près d'eux."),
	# Asie et Amériques
	"item:Branche_du_pecher_de_Xiwangmu": (
		"Branche du pêcher de Xiwangmu", "🍑", "legendaire", 1, [{"or": 30}], [HAST, CATALYSEUR],
		"du pêcher d'immortalité", {"bonus_pv": 14, "bonus_degats": 2, "bonus": {"R": 3, "Ch": 2}},
		"Le bois rose pâle porte encore un bourgeon qui ne s'ouvre pas. Sur le mont Kunlun, la Reine "
		"Mère de l'Ouest cultive des pêchers dont les fruits mûrissent en trois mille ans. Dans les "
		"cités de l'Orient, on suspend du bois de pêcher aux portes : les démons n'y entrent pas."),
	"item:Rameau_d_Ashvattha": (
		"Rameau d'Ashvattha", "🌿", "tres_rare", 1, [{"or": 8}], [CATALYSEUR],
		"d'Ashvattha", {"bonus_pm": 10, "bonus": {"Vol": 4}},
		"Une racine aérienne, descendue de la branche vers le sol. Les sages de Muziris parlent d'un "
		"figuier dont les racines sont en haut et les branches en bas, et dont chaque feuille est un "
		"chant. Qui le tient longtemps oublie l'heure."),
	"item:Branche_du_Fusang": (
		"Branche du Fusang", "☀️", "legendaire", 1.5, [{"or": 30}], [ARC, ARBALETE],
		"du Fusang", {"bonus_degats": 4, "portee": 1, "bonus_cc": 3, "bonus_cd": 2, "bonus_initiative": 2,
					  "bonus": {"Ag": 2}},
		"Le bois est tiède, et sa fibre brille comme du cuivre au soleil levant. Au bout de l'Orient, "
		"dix soleils dormaient dans un mûrier géant ; ils se levèrent ensemble, et l'archer Yi en "
		"abattit neuf. On dit que ses arcs venaient du même arbre."),
	"item:Branche_de_Yaxche": (
		"Branche de Yaxche", "🌳", "tres_rare", 2, [{"or": 8}], [ARC, CATALYSEUR],
		"de Yaxche", {"bonus_degats": 2, "bonus_initiative": 2, "bonus_pm": 6, "bonus": {"Ag": 2}},
		"Une branche hérissée d'épines courtes, à l'écorce verte. Au-delà de la grande mer, on dit que "
		"l'arbre-monde plonge ses racines jusqu'à Xibalba et porte le ciel sur ses branches ; les "
		"gardiens-jaguars de Teotihuacan n'en coupent qu'au Feu nouveau."),
	# Bois du folklore
	"item:Baguette_de_sureau": (
		"Baguette de sureau", "🌿", "peu_commun", 0.3, [{"ag": 20}], [CATALYSEUR],
		"de sureau", {"bonus_pm": 4, "bonus": {"Vol": 1}},
		"Un bois creux, à moelle blanche, qui craque sec. Au Danemark, on demande la permission à la "
		"Mère du sureau avant de couper : qui l'oublie voit son enfant malade, ou son lait tourner."),
	"item:Baton_d_aubepine": (
		"Bâton d'aubépine", "🌿", "rare", 1, [{"or": 3}], [HAST],
		"d'aubépine", {"bonus_degats": 3, "bonus_cc": 2, "bonus_cd": 1},
		"Un bois dur, piqué d'épines que la taille n'a pas toutes ôtées. En Irlande, personne n'abat "
		"un buisson seul au milieu d'un pré : il appartient aux gens des tertres. Dans les Carpates, "
		"on en garde un pieu près du lit."),
	"item:Branche_du_figuier_Ruminal": (
		"Branche du figuier Ruminal", "🌳", "rare", 2, [{"or": 3}], [BOUCLIER],
		"du figuier Ruminal", {"bonus_pa": 3, "bonus_pv": 6},
		"Une branche grise, au lait amer. À Rome, on montre encore l'endroit, au pied du Palatin, où le "
		"panier des jumeaux s'échoua sous un figuier et où la Louve vint les nourrir. On en taille des "
		"boucliers pour les enfants des gardes."),
	"item:Branche_du_saule_de_Huluppu": (
		"Branche du saule de Huluppu", "🌿", "rare", 1.5, [{"or": 3}], [ARC, INSTRUMENT, CATALYSEUR],
		"de Huluppu", {"bonus_cc": 2, "bonus_pm": 4, "bonus": {"Ag": 1, "Cha": 1}},
		"Une branche souple, qui siffle dans l'air. Inanna avait planté le saule au bord de l'Euphrate ; "
		"un serpent s'y lova, un oiseau y nicha, et Gilgamesh l'abattit pour en tirer un tambour et sa "
		"baguette. Le tambour tomba sous la terre, et personne ne l'a revu."),
	"item:Baguette_de_coudrier": (
		"Baguette de coudrier", "🌿", "peu_commun", 0.3, [{"ag": 20}], [CATALYSEUR],
		"de coudrier", {"bonus_pm": 4, "bonus": {"Int": 1}},
		"Une fourche de noisetier, pelée sur un côté. Les sourciers la tiennent à deux mains au-dessus "
		"des champs, et elle plonge. En Irlande, on raconte que neuf coudriers penchent sur un puits, "
		"et que le saumon qui mange leurs noisettes sait tout."),
	"item:Hampe_de_cornouiller": (
		"Hampe de cornouiller", "🪵", "commun", 1.2, [{"cu": 50}], [HAST],
		"de cornouiller", {"bonus_degats": 2},
		"Un bois si dense qu'il coule dans l'eau. À Rome, on dit que Romulus lança sa lance du haut "
		"de l'Aventin, qu'elle se planta au Palatin et qu'elle y prit racine. Les javelots des gardes "
		"en sont faits."),
	"item:Baton_de_houx": (
		"Bâton de houx", "🌿", "commun", 1, [{"cu": 50}], [HAST],
		"de houx", {"bonus_cc": 1, "bonus": {"F": 1}},
		"Un bois blanc, serré, sans veine. Dans les campagnes d'Albion, le Roi du Houx affronte chaque "
		"année le Roi du Chêne, et chacun l'emporte à son tour. Les bergers en font leurs houlettes."),
	"item:Bloc_de_buis": (
		"Bloc de buis", "🪵", "commun", 1, [{"cu": 50}], [BOUCLIER],
		"de buis", {"bonus_pa": 2},
		"Un bloc jaune pâle, lourd comme de la corne. On plante le buis près des tombes et des "
		"sanctuaires, parce qu'il reste vert l'hiver ; les tourneurs en tirent des peignes, et les "
		"fabricants de boucliers des umbos de bois."),
}


def entrees_fabrication(_matiere, rarete_de) -> dict:
	"""{item_id: entrée de gen_fabrication_matieres} pour tous les bois qui apportent.
	`rarete_de(item_id)` : rareté de l'item (relue au dump pour les essences, fixée ici pour les
	légendes) — elle choisit le palier, donc le budget, la valeur et la rareté produite."""
	entrees = {}
	for item_id, (nom, tags, mods) in ESSENCES.items():
		entrees[item_id] = _matiere(nom, PALIER_DE_RARETE[rarete_de(item_id)], mods, tags)
	for item_id, (_n, _i, rarete, _p, _v, tags, nom_var, mods, _d) in LEGENDES.items():
		entrees[item_id] = _matiere(nom_var, PALIER_DE_RARETE[rarete], mods, tags)
	return entrees


def rarete_fixee(item_id: str) -> str:
	"""Rareté que cette table connaît sans dump : celle d'une légende, sinon celle du rondin
	(peu commune, sauf les trois rares) — la base fait foi, ce repli sert aux contrôles hors dump."""
	if item_id in LEGENDES:
		return LEGENDES[item_id][2]
	return "rare" if item_id in RONDINS_RARES else "peu_commun"


RONDINS_RARES = ("item:Rondin_de_Alisier", "item:Rondin_de_Palissandre", "item:Rondin_de_Santal")
