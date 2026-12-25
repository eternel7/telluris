# dev/gabarits_rome.py
# Les marchands de Rome, contenu AUTHORÉ (Auteur, 25/12/2026) : 86 lieux, trois VISAGES —
#   sainte (24) : Vatican et Borgo, sobre et clair, tout est clos la nuit ;
#   ivre   (34) : Panthéon, Forum, Colisée, luxe malsain, tout reste ouvert la nuit ;
#   peuple (28) : Trastevere, Tibre, Aventin, le travail ordinaire, règle de nuit habituelle.
# Lu par dev/gen_rome_magasins.py (lieux, cases, tenanciers), dev/gen_images_magasins.py (prompts du jour) et
# dev/gen_images_nuit_rome.py (prompts de nuit). Aucun import d'un autre module du projet.
#
# ⚠️ Lore (docs/lore/cites/20260820_decrire_rome_dans_telluris.md) : la piété est celle des Templiers et du pape,
# gardien d'une porte, SANS lien avec le christianisme ; personne n'explique la décadence.
# ⚠️ Le Colisée est en bon état (Auteur, 25/12) : `COLISEE_INTACT`, dans les quartiers qui le voient.
# ⚠️ Images : aucun nom propre, aucun texte, aucun symbole religieux ; tout le monde est habillé.

import re
import unicodedata

CITE = "lieu:rome"

# Auteur, 25/12 : le Colisée est en BON ÉTAT — jamais la ruine ébréchée d'aujourd'hui. ⚠️ Écrit dans les seuls quartiers
# d'où on le voit : mis dans tous les prompts, il apparaissait au bout de presque chaque rue, parfois en ruine (lot 2).
COLISEE_INTACT = ("a colossal oval arena stands there exactly as on the day it was finished: four full storeys of "
				  "smooth clean stone, a statue in every arch, coloured banners on masts all along a perfectly straight, "
				  "continuous top cornice")

# Toponyme final de l'enseigne → (visage, décor de la rue). Clés = `enseignes.TOPONYMES_PAR_LIEU[CITE]` (testé).
QUARTIERS = {
	"de Saint-Pierre": ("sainte", "on the edge of a vast bright square before an immense domed temple of pale "
								  "stone, its great dome rising behind the roofs, with no religious symbol"),
	"du Vatican": ("sainte", "in a clean quiet lane inside the high inner walls of the holy quarter, a great pale "
							 "dome above the roofs"),
	"du Borgo": ("sainte", "in the straight pilgrims' street leading to the great domed temple, seen far at its end"),
	"de Saint-Ange": ("sainte", "at the foot of a huge round fortress of pale stone standing on the river bank, a "
								"stone bridge nearby"),
	"de la Louve": ("sainte", "on a small grassy rise near the mouth of an ancient guarded grotto, a weathered stone "
							  "she-wolf beside the path"),
	"du Colisée": ("ivre", "in the shadow of the arches of the games: " + COLISEE_INTACT),
	"du Panthéon": ("ivre", "on a square dominated by a massive round domed temple with a portico of tall granite "
							"columns"),
	"du Forum": ("ivre", "among the broken marble columns and half-buried arches of an ancient forum; at the far end " + COLISEE_INTACT),
	"du Palatin": ("ivre", "on a hill of old aristocratic palaces, terraces, umbrella pines and colonnades; far below " + COLISEE_INTACT),
	"de Suburre": ("ivre", "in a deep narrow lane of tall crowded houses hung with coloured lamps and awnings"),
	"du Trastevere": ("peuple", "in a winding lane of ochre houses on the working side of the river, laundry strung "
								"overhead"),
	"du Tibre": ("peuple", "on a quay along a slow green river, flat barges moored at the bank and a stone bridge "
						   "nearby"),
	"de l'Aventin": ("peuple", "on a sloping street of a quiet popular hill, orange trees behind garden walls"),
	"du Champ de Mars": ("peuple", "in a busy straight street of the flat quarter in the bend of the river, brick "
								   "houses and workshops"),
	"de Ripa": ("peuple", "by the river port, stone steps down to the water, cranes, amphorae and bales being "
						  "unloaded"),
}

_SANS_COLOMBAGES = ("Every building is medieval and Roman, {murs}, with low-pitched roofs of terracotta tiles; no "
					"timber framing; nothing modern. The shopkeeper "
					"appears only ONCE in the image, never at both the door and the window.")

VISAGES = {
	"sainte": {
		"maison": "built of smooth pale travertine and clean white plaster, with round arches",
		"mur": "pale travertine and white plaster",
		"auberge": "a plain, tall pilgrims' hospice of pale travertine with a simple round-arched portico",
		"auberge_scene": ("an open door on a bare, spotless refectory with long scrubbed tables, pilgrims in travel "
						  "cloaks sharing bread and soup in silence, a stone fountain where they wash their hands, "
						  "folded white linen on a bench"),
		"style": _SANS_COLOMBAGES.format(murs="pale travertine and white plaster") + (
			" The quarter is austere, spotless and serene: swept paving, clear morning light, whites, pale stone and "
			"touches of deep red cloth. No cross, no statue of a saint, no religious symbol."),
		"local": ("Like every house of this holy quarter, it is built of pale travertine and white plaster, sober and "
				  "perfectly kept. "),
		"etats": [
			("neuve", "The house is recent and well kept: fresh white plaster, crisp pale stone."),
			("vieille", "The house is very old but spotless: worn steps, stone smoothed by centuries of hands."),
			("fleurie", "Two clipped laurel trees in stone pots frame the door."),
			("lierre", "A neat old vine climbs one side of the facade."),
			("travaux", "The upper floor is being replastered: a tidy scaffolding, a ladder, buckets of lime."),
			("prospère", "The house looks prosperous without show: polished door, clear leaded windows, white curtains."),
			("modeste", "The house is modest and bare, but scrupulously clean."),
		],
		"scenes": [
			("pèlerins", "One small scene in the street, and only one: a line of dusty pilgrims with staffs walking up the street."),
			("garde", "One small scene in the street, and only one: two temple knights in plain white tabards with no emblem, walking their round."),
			("balayeur", "One small scene in the street, and only one: a sweeper carefully sweeping the paving stones."),
			("eau", "One small scene in the street, and only one: a water carrier filling a pilgrim's cup."),
			("livraison", "One small scene in the street, and only one: folded white linen being carried from hand to hand."),
			("pigeons", "One small scene in the street, and only one: white pigeons around a stone fountain."),
			("copistes", "One small scene in the street, and only one: two novices carrying a stack of heavy books."),
		],
		"tenue_fr": "Tenue sobre, propre et soignée, sans aucun bijou",
		"ambiance_fr": ("Tout respire l'ordre, la retenue et la propreté : murs blancs, pierre claire, lumière douce du "
						"matin, chaque chose à sa place ; les mains sont propres et le regard droit. Aucune croix, aucun "
						"symbole religieux. "),
	},
	"ivre": {
		"maison": "built of veined marble and painted plaster in faded crimson and gold, with columns and a loggia",
		"mur": "veined marble and painted plaster",
		"auberge": ("a decadent banquet house of veined marble and faded crimson plaster, with tall columns and a wide "
					"loggia"),
		"auberge_scene": ("tall open doors and arcades revealing a sumptuous, unwholesome banquet hall: overloaded "
						  "tables, spilled wine, half-eaten peacocks, wilted garlands, dice and masks, richly robed "
						  "guests exhausted or asleep in their chairs, all fully clothed, golden lamps smoking"),
		"style": _SANS_COLOMBAGES.format(murs="veined marble, columns and faded painted plaster") + (
			" The quarter is opulent and unwholesome: tarnished gold, crimson and purple drapery, wilted flower "
			"garlands, wine stains on the marble, smoke of perfume burners, a heavy amber light with deep shadows, "
			"tired painted faces above splendid robes. Everyone is fully clothed; nothing indecent, no gore."),
		"local": ("Like every house of this decadent quarter, it is built of veined marble and faded crimson and gold "
				  "plaster, magnificent and slightly rotten. "),
		"etats": [
			("neuve", "The facade has just been repainted in crimson and gold, too bright, already dripping."),
			("vieille", "The house was a palace: cracked marble, tarnished gilding, a chipped faceless statue in a niche."),
			("fleurie", "Garlands of wilting roses hang from the loggia, petals rotting on the steps."),
			("lierre", "Dark ivy strangles the columns up to the roof."),
			("travaux", "New gilding is being laid over cracks: a scaffolding, gold leaf fluttering on the ground."),
			("prospère", "The house drips with wealth: porphyry columns, bronze doors, purple awning, gilded shutters."),
			("modeste", "The house is a narrow slice of a fallen palace, its splendour patched with painted wood."),
		],
		"scenes": [
			("litière", "One small scene in the street, and only one: a curtained litter carried by weary porters."),
			("fêtards", "One small scene in the street, and only one: two masked revellers in rich crumpled robes leaning on each other."),
			("dormeur", "One small scene in the street, and only one: a richly dressed patrician asleep against a column, wreath askew."),
			("cage", "One small scene in the street, and only one: a barred cart taking a hulking shadowy beast to the arena."),
			("gladiateurs", "One small scene in the street, and only one: two scarred armoured gladiators walking past, everyone making way."),
			("vin", "One small scene in the street, and only one: a servant mopping spilled wine off marble steps."),
			("dés", "One small scene in the street, and only one: nobles gambling with dice on an overturned crate."),
			("musiciens", "One small scene in the street, and only one: exhausted musicians still playing beside an empty cup."),
			("paon", "One small scene in the street, and only one: a molting peacock on a gilded leash led by a bored servant."),
		],
		"tenue_fr": "Tenue somptueuse et fatiguée, trop riche pour un comptoir",
		"ambiance_fr": ("Tout dit l'excès et une beauté malsaine : or terni, guirlandes de fleurs fanées, vin renversé sur "
						"le marbre, fumée de brûle-parfums, lumière ambrée et lourde, ombres profondes ; le visage est "
						"fardé, le sourire trop large, les yeux cernés de n'avoir pas dormi. Tout le monde est habillé ; "
						"rien d'indécent, aucun sang. "),
	},
	"peuple": {
		"maison": "built of ochre and red plaster over old brick, with wooden shutters",
		"mur": "ochre plaster and old Roman brick",
		"auberge": "a big old tavern of ochre plaster and Roman brick, with a vine-covered pergola",
		"style": _SANS_COLOMBAGES.format(murs="ochre and red plaster over old brick") + (
			" The quarter is popular, noisy, sunlit and hard-working: laundry lines, terracotta pots, worn steps."),
		"local": "Like every house of this popular quarter, it is built of old Roman brick and ochre plaster. ",
		"etats": [
			("neuve", "The house is recent and well kept: fresh ochre plaster, new terracotta tiles."),
			("vieille", "The house is old and weathered: flaking plaster over brick, worn steps, a slight lean."),
			("fleurie", "Terracotta pots of basil and geraniums crowd the windowsills."),
			("lierre", "An old grapevine climbs over a whole side of the facade."),
			("travaux", "The upper floor is under repair: a wooden scaffolding, a ladder, stacked bricks."),
			("prospère", "The house looks prosperous: painted shutters, a carved antique marble block set over the door."),
			("modeste", "The house is modest and patched: mended shutters, mismatched tiles, bare brick showing."),
		],
	},
}

# Métiers absents de dev/gabarits_metiers.py : (qui, boutique, bâtiment).
METIERS_NEUFS = {
	"grand_scriptorium": ("dirige un grand scriptorium", "great scriptorium and copyists' house",
						  "a long, calm scriptorium of two storeys, much bigger than the houses around, its row of "
						  "tall windows showing dozens of copyists bent over slanted desks"),
	"grande_apothicairerie": ("dirige une grande apothicairerie", "great apothecary's hall",
							  "a large vaulted apothecary's hall, much bigger than the houses around, opening by "
							  "three round arches onto walls of white jars, with a walled herb garden beside it"),
	"institut_medico_alchimique": ("dirige un institut de médecine et d'alchimie", "institute of medicine and alchemy",
								   "a large sober infirmary built around a cloister, much bigger than the houses "
								   "around, tall windows showing rows of white beds and glass vessels"),
	"grande_orfevrerie": ("dirige une grande orfèvrerie", "great goldsmiths' house",
						  "a palace of goldsmiths, much bigger than the houses around, bronze doors open onto "
						  "guarded showcases of gold, small furnaces glowing behind barred windows"),
	"manufacture_des_savons_et_parfums": ("dirige une manufacture de parfums", "great perfume and soap manufactory",
										  "a sprawling perfume house with a colonnaded court, much bigger than the "
										  "houses around, coloured vapours drifting from copper stills through its "
										  "arches"),
	"institut_de_thanaturgie": ("dirige un institut voué à l'étude des morts", "institute for the study of the dead",
								"a tall windowless mausoleum-like hall of black and grey marble, much bigger than "
								"the houses around, a bronze door ajar on pale violet lamplight"),
	"grande_maison_des_arts": ("dirige une grande maison des arts", "great house of arts and crafts",
							   "a grand gallery with a marble arcade, much bigger than the houses around, crowded "
							   "with statues, painted panels and carved furniture"),
	"manufacture_des_instruments": ("dirige une manufacture d'instruments", "manufactory of musical instruments",
									"a large hall with a columned music gallery, much bigger than the houses "
									"around, harps and lyres hanging in every arch"),
	"grande_boulangerie": ("tient une grande boulangerie", "great pastry house",
						   "a vast bakery with six round ovens glowing in a row behind marble arches, much bigger "
						   "than the houses around"),
	"grand_atelier_d_empennage": ("dirige un grand atelier d'empennage", "great fletching workshop for arrows",
								  "a long brick workshop open by a row of arches, much bigger than the houses "
								  "around, thousands of arrows drying on racks"),
}

# Enseignes : (catégorie, label, objet présenté, marchandises de la façade). Objet absent ⇒ gabarit du métier.
SAINTE = [
	("grand_scriptorium", "Le Silence des Copistes de Saint-Pierre", "un grand registre relié de cuir blanc", "stacks of white-bound registers, quills, rolls of parchment"),
	("scriptorium", "La Plume Droite du Vatican", "une plume blanche fraîchement taillée", "sheets of vellum, ink pots, bundles of white quills"),
	("grande_bibliotheque", "La Mémoire des Pontifes du Vatican", "un très vieux volume à fermoirs", "galleries of chained books and scroll cases"),
	("atelier_de_cirier", "La Cire Blanche de Saint-Pierre", "un grand cierge de cire parfaitement blanche", "rows of tall pure white candles"),
	("atelier_de_cirier", "La Veilleuse du Borgo", "une petite veilleuse de verre allumée", "hundreds of small glass votive lamps, candles in bundles"),
	("boulangerie", "Le Pain Simple du Borgo", "une miche ronde toute simple", "plain round loaves in straight rows, baskets for pilgrims"),
	("boulangerie", "La Fournée de l'Aube de Saint-Ange", "un pain blanc encore fumant", "white loaves, flat travel breads wrapped in linen"),
	("grande_apothicairerie", "Les Mille Simples du Vatican", "un bocal blanc plein de feuilles séchées", "walls of identical white jars, scales, drying herbs"),
	("apothicairerie", "Le Baume du Pèlerin du Borgo", "un petit pot d'onguent pour les pieds", "pots of balm, rolls of white bandages, herb sachets"),
	("jardinier", "Le Jardin Clos du Vatican", "un pot de sauge parfaitement taillée", "neat pots of sage, rosemary and white lilies"),
	("jardinier", "Les Lauriers de la Louve", "un jeune laurier en pot", "young laurel trees, bundles of bay leaves, seed trays"),
	("savonnerie", "Les Mains Propres du Borgo", "un pain de savon blanc", "stacks of white soap bars, copper basins, folded towels"),
	("tissage", "Le Lin Blanc de Saint-Pierre", "une pièce de lin blanc soigneusement pliée", "bolts of white linen, plain tabards, one roll of deep red cloth"),
	("lutherie", "La Note Juste du Vatican", "un petit orgue portatif", "small portable organs, plain lyres, tuning forks"),
	("bijouterie", "Le Reliquaire de Saint-Pierre", "un petit coffret d'argent très simple, vide", "sober silver caskets, plain rings, key-shaped pendants"),
	("cordonnerie", "La Sandale du Pèlerin du Borgo", "une sandale de marche ressemelée", "rows of sturdy walking sandals, leather soles, walking staffs"),
	("cave", "Le Vin Coupé d'Eau du Borgo", "une cruche de vin clair", "small clean barrels, stoneware jugs, jars of olive oil"),
	("armurerie", "L'Épée au Repos de Saint-Ange", "une épée sobre dans son fourreau blanc", "plain well-kept swords, polished helmets, white shields with no emblem"),
	("institut_medico_alchimique", "L'Infirmerie des Gardiens du Vatican", "une fiole d'eau claire et une bande de lin", "glass vessels, white linen, surgical tools on trays"),
	("negociant", "La Juste Mesure du Borgo", "une balance aux plateaux parfaitement droits", "scales, labelless sacks in straight rows, ledgers"),
	("cuisine", "La Soupe des Pèlerins de Saint-Ange", "un bol de soupe fumante", "a great cauldron of soup, stacks of clean wooden bowls"),
]
IVRE = [
	("cave", "La Coupe Renversée du Palatin", "une coupe d'or débordante", "amphorae of dark wine, gilded cups, spilled wine on marble"),
	("cave", "La Lie de Pourpre du Forum", "une carafe de vin presque noir", "purple-stained barrels, crystal decanters, bunches of overripe grapes"),
	("cave", "La Dernière Amphore du Colisée", "une amphore scellée couverte de poussière", "huge amphorae, drinking horns, wreaths of dried vine"),
	("cave", "La Soif sans Fin de Suburre", "deux coupes pleines à la fois", "tiers of bottles in coloured glass, casks with golden taps"),
	("boucherie", "Le Paon Rôti du Palatin", "un paon rôti remonté avec toutes ses plumes", "roast peacocks with their feathers, glazed boars, gilded hams"),
	("boucherie", "La Part du Lion du Colisée", "un énorme quartier de viande", "enormous joints of exotic meat, great iron hooks, cages outside"),
	("boucherie", "Le Sanglier Troyen du Forum", "un sanglier rôti farci d'oiseaux", "stuffed roast boars, strings of songbirds, silver platters"),
	("cuisine", "Le Banquet Perpétuel du Panthéon", "un plat de langoustes doré à la feuille", "towers of lobsters, gilded pastries, cascades of fruit starting to rot"),
	("cuisine", "Les Langues de Flamants de Suburre", "un minuscule plat d'argent sous cloche", "tiny silver dishes, snails in gold cups, oysters, smoking sauces"),
	("grande_orfevrerie", "Le Veau d'Or du Panthéon", "un collier d'or bien trop lourd", "golden crowns, chalices, gilded skulls of beasts"),
	("bijouterie", "La Bague de Trop du Forum", "une main couverte de dix bagues", "trays of enormous rings, ropes of pearls, tarnished diadems"),
	("manufacture_des_savons_et_parfums", "Les Bains de Lait du Palatin", "un flacon de parfum violet", "crystal perfume bottles, rose petals by the bucket, oils and incense burners"),
	("grande_manufacture_textile", "La Pourpre et la Soie du Forum", "un pan de soie pourpre", "lengths of purple and gold silk, brocades, embroidered cushions"),
	("plumasserie", "Le Masque de Plumes de Suburre", "un masque de plumes sans regard", "feathered masks on the wall, fans of peacock plumes, headdresses"),
	("grand_arsenal", "L'Armurerie des Jeux du Colisée", "un casque de gladiateur à visière grillagée", "gladiator helmets, tridents, nets, ornate shields dented by claws"),
	("taxidermie", "Le Vaincu du Colisée", "une tête de fauve empaillée", "stuffed arena beasts, horned heads, claws mounted on gilded plinths"),
	("cabinet_des_specimens", "La Ménagerie Morte du Colisée", "un œuf énorme et fêlé", "skeletons of monsters in glass cases, giant eggs, chained skulls"),
	("cabinet_des_specimens", "Le Cabinet des Merveilles du Palatin", "un cristal noir sous une cloche de verre", "two-headed creatures in jars, black crystals, shells and automata"),
	("necromancie", "Le Convive d'Os du Forum", "un crâne couronné de fleurs séchées", "skulls crowned with dried flowers, violet candles, black silk"),
	("institut_de_thanaturgie", "La Dernière Toilette du Panthéon", "un masque funéraire d'or", "gilded death masks, urns, embalming jars, black marble tables"),
	("grand_laboratoire_alchimique", "Les Philtres d'Insomnie du Forum", "une fiole rose et fumante", "rows of pink, green and gold philtres, bubbling retorts"),
	("grande_boulangerie", "Le Palais de Sucre du Palatin", "un petit palais entièrement en sucre", "sugar palaces, gilded cakes, honey pastries swarmed by wasps"),
	("grandes_halles_alimentaires", "Les Halles de l'Abondance du Panthéon", "une grenade ouverte", "mountains of fruit, spices, cheeses and game, far too much of everything"),
	("maroquinerie", "La Bourse Vide de Suburre", "une bourse brodée d'or, retournée et vide", "gold-tooled purses, gloves, jewelled belts, dice cups of leather"),
	("tabletterie", "Les Dés d'Ivoire de Suburre", "trois dés d'ivoire dans la paume", "ivory dice, chessboards, carved boxes, gaming tables"),
	("grande_maison_des_arts", "Les Statues sans Visage du Panthéon", "un buste de marbre au visage lisse", "faceless marble busts, gilded frames, mosaics, broken statues being gilded"),
	("manufacture_des_instruments", "La Lyre de l'Incendie du Palatin", "une lyre d'or aux cordes rouges", "golden lyres, double flutes, drums, harps with gilded beasts"),
	("etable", "Les Chars du Colisée", "un harnais de course à clochettes d'or", "nervous racing horses with braided manes, gilded chariots, golden bells"),
	("jardinier", "Les Roses Fanées du Palatin", "une rose noire en train de faner", "heaps of cut roses, some rotting, poisonous-looking purple flowers, wreaths"),
	("negociant", "Le Prix de Tout du Forum", "un contrat vierge et une bourse d'or", "scales piled with gold, exotic carpets, locked chests, curiosities"),
]
PEUPLE = [
	("boulangerie", "La Croûte Noire du Trastevere"),
	("boulangerie", "Le Four de Quartier de l'Aventin"),
	("boucherie", "Le Cinquième Quartier du Trastevere"),
	("boucherie", "L'Os à Moelle de Ripa"),
	("boucherie", "Le Couteau Franc du Champ de Mars"),
	("cuisine", "La Marmite de la Nonna du Trastevere"),
	("cave", "Le Petit Blanc des Collines de l'Aventin"),
	("fumoir", "La Fumée d'Olivier de Ripa"),
	("salaison", "La Jarre à Garum de Ripa"),
	("maison_des_conserves", "Le Grenier du Port de Ripa"),
	("corderie", "Le Cordage des Haleurs du Tibre"),
	("grande_corderie", "La Longue Corderie du Tibre"),
	("tannerie", "La Peau Rouge du Tibre"),
	("grande_manufacture_du_cuir", "La Maison des Cuirs du Trastevere"),
	("bourrellerie", "Le Bât du Muletier du Champ de Mars"),
	("fletcher", "L'Arc du Veilleur du Champ de Mars"),
	("atelier_de_l_empenneur", "La Plume d'Oie du Champ de Mars"),
	("grand_atelier_d_empennage", "La Volée de Flèches du Champ de Mars"),
	("boyauderie", "La Corde Tendue du Trastevere"),
	("brosserie", "Le Crin et la Main de l'Aventin"),
	("atelier_d_artisan", "L'Établi des Trois Frères du Champ de Mars"),
	("laboratoire_d_alchimie", "Le Creuset Fêlé de l'Aventin"),
	("etable", "Les Mules de l'Aventin"),
	("negociant", "Le Comptoir des Barges du Tibre"),
	("negociant", "La Bonne Affaire du Champ de Mars"),
]
AUBERGES = [
	"L'Hospice des Marcheurs du Borgo", "L'Hospice de la Clé de Saint-Ange", "Le Dortoir Blanc de Saint-Pierre",
	"La Table des Sept Péchés du Palatin", "Le Lendemain Difficile de Suburre", "Au Pouce Baissé du Colisée",
	"La Nuit sans Fin du Panthéon",
	"Au Batelier Sec du Tibre", "La Treille du Trastevere", "Les Trois Oies de l'Aventin",
]

# Tenanciers écrits à la main. Félins et Oni : 3 de chaque sur 76 (poids de dev/lignees.py), un par visage de la ville.
# La brossière : naine sur les deux portraits rendus pour un nain, gardée.
TENANCIERS_ECRITS = {
	"La Veilleuse du Borgo": ("felin", "F"), "Le Masque de Plumes de Suburre": ("felin", "M"),
	"La Fumée d'Olivier de Ripa": ("felin", "F"),
	"L'Épée au Repos de Saint-Ange": ("oni", "M"), "Les Philtres d'Insomnie du Forum": ("oni", "M"),
	"La Corde Tendue du Trastevere": ("oni", "F"),
	"Le Crin et la Main de l'Aventin": ("nain", "F"),
}

# Tenue et décor du portrait par visage (tirés par lieu) ; `peuple` garde ceux du métier.
TENUES = {
	"sainte": ["une robe de toile claire et un tablier blanc", "une tunique blanche ceinturée d'une corde",
			   "une robe grise toute simple, manches retroussées", "un habit de laine écrue, un trousseau de clés à la ceinture",
			   "une tunique de lin et un court manteau rouge sombre", "un vêtement de novice blanc et gris",
			   "un ancien tabard blanc sans emblème, soigneusement reprisé"],
	"ivre": ["une robe de soie pourpre tachée de vin", "une toge brodée d'or, une couronne de laurier de travers",
			 "un manteau de brocart cramoisi, trop de colliers", "une tunique noire et or, les doigts couverts de bagues",
			 "un habit de velours violet fané, un masque relevé sur le front", "une étole de plumes de paon déplumée sur une robe d'or terni",
			 "une robe vert sombre et un collier de perles jaunies", "une longue tunique rouge, un diadème terni"],
}
DECORS = {
	"sainte": ["murs blancs, étagères parfaitement rangées, une fenêtre claire", "voûte de pierre pâle, comptoir nu et propre, rideaux de lin blanc",
			   "petite salle lumineuse, sol balayé, une vasque de pierre", "casiers de bois clair alignés, une cour à arcades derrière"],
	"ivre": ["marbre taché de vin, brûle-parfums fumants, tentures cramoisies", "fresques écaillées, guirlandes de roses fanées, lampes dorées",
			 "colonnes de porphyre, miroirs ternis, coussins éventrés", "restes d'un banquet sur le comptoir, convives endormis au fond",
			 "statues au visage effacé, chandelles coulées, or terni", "grilles de cage dorées, plumes au sol, pénombre ambrée"],
}


def slug(label):
	"""PURE. Même règle que `gen_magasins.slug_lieu`."""
	s = "".join(c for c in unicodedata.normalize("NFD", label) if not unicodedata.combining(c)).lower()
	return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s)).strip("_")


def quartier(label):
	"""PURE. Le toponyme de `QUARTIERS` qui termine `label` (le plus long gagne)."""
	for t in sorted(QUARTIERS, key=len, reverse=True):
		if label.endswith(" " + t):
			return t
	raise ValueError(f"« {label} » ne finit par aucun toponyme de Rome.")


def visage(label):
	"""PURE. « sainte », « ivre » ou « peuple »."""
	return QUARTIERS[quartier(label)][0]


def _gabarits():
	"""{lieu: gabarit de prompt} : boutiques à objet écrit, et métiers sans gabarit commun."""
	from gabarits_metiers import FACADE, PORTRAIT
	sortie = {}
	for i, (cat, label, objet, biens) in enumerate(SAINTE + IVRE):
		v = visage(label)
		neuf = METIERS_NEUFS.get(cat)
		sortie["lieu:" + slug(label)] = {
			"qui": neuf[0] if neuf else PORTRAIT[cat][0], "objet": objet,
			"tenue": TENUES[v][i % len(TENUES[v])], "decor": DECORS[v][i % len(DECORS[v])],
			"boutique": neuf[1] if neuf else FACADE[cat][0], "marchandises": biens,
			"batiment": neuf[2] if neuf else None}
	qui, boutique, batiment = METIERS_NEUFS["grand_atelier_d_empennage"]
	sortie["lieu:" + slug("La Volée de Flèches du Champ de Mars")] = {
		"qui": qui, "objet": "une flèche empennée de plumes d'oie", "tenue": "un tablier de cuir couvert de duvet",
		"decor": "longues tables d'empenneurs, tonneaux de flèches, sacs de plumes", "boutique": boutique,
		"marchandises": "sheaves of arrows, goose feathers, bundles of ash shafts", "batiment": batiment}
	return sortie


GABARITS = _gabarits()
