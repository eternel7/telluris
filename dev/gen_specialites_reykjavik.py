"""Spécialités de REYKJAVIK : recettes islandaises des boutiques posées par
dev/gen_reykjavik_magasins.py (05/12/2026).

Toutes PORTÉES (`lieu_portee: lieu:reykjavik`) : seules les boutiques de la cité les cuisent.
Lore : docs/lore/cites/20260820_decrire_l_histoire_de_reykjavik.md — la cité vend le soufre des
solfatares et la morue séchée qui nourrit aussi la forteresse de l'Hekla ; on y vit de la mer, du
mouton, des sources chaudes et du lichen.

    python dev/gen_specialites_reykjavik.py [--dump jsons/telluris-dump-*.json]
                                        [--source jsons/reykjavik_magasins_a_importer.json]

Sortie :
    jsons/specialites_reykjavik_a_importer.json   (carte d'import de /admin)

⚠️ Tant que les boutiques de Reykjavik ne sont pas en base, passer leur fichier en `--source` : ses
lieux entrent dans la vue du moteur (contrôle de portée, de flux), sans être émis. Importer les
boutiques AVANT ce lot.

Garde-fous : ceux de dev/gen_bourrellerie.py (`main`) — collision d'`_id`, intrant sans doc,
FAUSSE FEUILLE contrôlée par boutique de la portée, grande maison non croisée.

Matières : on RÉUTILISE (`viande`, `Sel`, `Miel`, `Eau_de_source`, `grain_d_orge`, farine de
seigle, `Lichen` et `Huile_de_phoque` jusqu'ici orphelins, `Soufre` du laboratoire) ; les neuves
sont GÉNÉRIQUES (poisson, lait, tourbe, carvi, spath) — le terroir vit dans la recette et le nom
du produit. Feuilles livrées, donc ACHETABLES au comptoir des boutiques qui les consomment.
"""

import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import gen_bourrellerie as socle                                  # noqa: E402
from gen_bourrellerie import _composant, _piece                   # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "specialites_reykjavik_a_importer.json")
REYKJAVIK = "lieu:reykjavik"


def _matiere(nom, icon, sous_cat, poids, vmin, vmax, description, tags=()):
	"""Matière brute neuve : feuille livrée, `valeur` explicite (sans elle, valorisée à vide)."""
	return _composant(nom, icon, poids, description) | {
		"sous_categorie": sous_cat, "tags": list(tags), "valeur": [{"cu": vmin}, {"cu": vmax}]}


def _vivre(nom, icon, rarete, poids, effets, description, sous_cat=""):
	return {"nom": nom, "icon": icon, "rarete": rarete, "categorie": "consommable",
			"sous_categorie": sous_cat, "slots": [], "poids": poids, "effets": effets,
			"description": description}


def _outil(nom, icon, rarete, poids, description):
	return {"nom": nom, "icon": icon, "rarete": rarete, "categorie": "outil",
			"slots": [], "poids": poids, "description": description}


# ── Les items ─────────────────────────────────────────────────────────────────
# Effets calés sur l'existant : vivre commun pv 6-18 (Viande séchée de route, Repas cuisiné),
# plat de terroir pv 24-38 (Pâté de Chartres), panier de grande maison pv 50 ; boissons de cave
# pm 12-20 et un buff de 2 à 4.
ITEMS = {
	# ── Matières brutes neuves (feuilles) ─────────────────────────────────────
	"Poisson": _matiere(
		"Poisson de mer", "🐟", "poisson", 1.5, 3, 8,
		"Morue, aiglefin ou loup de mer, tiré du filet à l'aube et vendu sur le quai encore "
		"raide de froid. Passé un jour, il faut le saler, le sécher ou le jeter."),
	"Lait": _matiere(
		"Lait", "🥛", "lait", 1.0, 2, 6,
		"Lait de brebis tiré du matin, tiède encore dans le seau de bois. Il tourne vite : on le "
		"boit, on le caille, ou on le donne aux chiens."),
	"Tourbe": _matiere(
		"Motte de tourbe", "🟫", "tourbe", 1.0, 1, 3,
		"Brique de terre noire et de racines, découpée à la bêche dans la lande et séchée en tas. "
		"Elle brûle sans flamme, avec une fumée lourde qui imprègne tout ce qu'elle touche."),
	"Carvi": _matiere(
		"Graines de carvi", "🌱", "carvi", 0.1, 8, 20,
		"Petites graines arquées et brunes, au goût d'anis poivré. Les marins en gardent une "
		"pincée dans la joue pendant le quart de nuit."),
	"Spath": _matiere(
		"Spath translucide", "💎", "spath", 0.2, 40, 120,
		"Cristal clair comme de l'eau gelée, qui se fend en losanges parfaits. Posé sur une ligne "
		"tracée à l'encre, il la dédouble."),

	# ── Fumoir ────────────────────────────────────────────────────────────────
	"Agneau_fume_a_la_tourbe": _vivre(
		"Agneau fumé à la tourbe", "🍖", "peu_commun", 0.8,
		{"pv": 24, "duree": 8, "buffs": {"R": 3}},
		"Gigot de mouton pendu des semaines au-dessus d'un feu de tourbe qui couve sans flamme. "
		"La chair en sort brune, et la fumée se sent encore sur les doigts au réveil."),
	"Poisson_fume_a_la_tourbe": _vivre(
		"Poisson fumé à la tourbe", "🐟", "commun", 0.4,
		{"pv": 14, "duree": 6, "regen_pv": 1},
		"Filets ouverts en éventail et fumés une nuit au-dessus des mottes. La peau se détache "
		"d'un seul geste, dorée comme du vieux cuir."),

	# ── Salaison ──────────────────────────────────────────────────────────────
	"Morue_sechee": _vivre(
		"Morue séchée", "🐟", "commun", 0.3,
		{"pv": 10, "duree": 6, "buffs": {"R": 2}},
		"Poisson fendu, salé, pendu des mois aux claies du vent jusqu'à sonner comme du bois. On le "
		"bat au maillet sur une pierre avant d'y mordre, avec une noix de beurre."),
	"Requin_faisande": _vivre(
		"Requin faisandé", "🦈", "rare", 0.4,
		{"pv": 18, "duree": 10, "buffs": {"Vol": 4, "R": 2}},
		"Chair de grand requin enterrée des semaines sous le gravier, puis pendue jusqu'à ce qu'une "
		"croûte brune la couvre. L'odeur fait reculer les étrangers ; les pêcheurs en avalent un "
		"dé, et une gorgée d'eau-de-vie derrière."),

	# ── Corderie ──────────────────────────────────────────────────────────────
	"Ligne_de_fond": _outil(
		"Ligne de fond", "🎣", "commun", 0.8,
		"Cent brasses de crin tressé, garnies d'avançons tous les deux pas. On la mouille le soir "
		"au large, on la relève à l'aube, chargée ou rongée."),

	# ── Tannerie ──────────────────────────────────────────────────────────────
	"Bottes_en_peau_de_phoque": _piece(
		"Bottes en peau de phoque", "🥾", "pieds", 1.0,
		"Peau de phoque tannée à l'huile, poil en dehors, coutures doublées de tendon. On marche "
		"dans l'eau du port jusqu'aux chevilles et l'on rentre les pieds secs.",
		tags=("armure_cuir",), bonus_pa=1, bonus={"R": 1}),

	# ── Tissage ───────────────────────────────────────────────────────────────
	"Cape_de_vadmal": _piece(
		"Cape de vadmal", "🧥", "epaules", 1.1,
		"Drap de laine grise tissé serré et foulé à l'eau des sources. Les vieux s'en servaient "
		"pour payer leurs dettes, à l'aune ; on s'y roule encore pour dormir sur le pont.",
		tags=("armure_tissu",), bonus_pa=1, bonus={"R": 1}),

	# ── Plumasserie ───────────────────────────────────────────────────────────
	"Couverture_de_duvet_d_eider": _outil(
		"Couverture de duvet d'eider", "🛏️", "peu_commun", 1.0,
		"Duvet ramassé dans les nids des canards de l'étang une fois les petits partis, cousu entre "
		"deux toiles de lin. Elle ne pèse presque rien, et sous elle on n'entend plus le vent."),

	# ── Boulangerie ───────────────────────────────────────────────────────────
	"Pain_de_seigle_des_sources": _vivre(
		"Pain de seigle des sources", "🍞", "commun", 0.8,
		{"pv": 12, "duree": 6, "regen_pv": 1},
		"Pâte de seigle sucrée au miel, enfermée dans un pot de fer et enterrée un jour entier près "
		"d'une source chaude. Il en sort noir, dense et doux, et se garde une semaine.",
		sous_cat="boulangerie") | {"valeur": [{"cu": 12}, {"cu": 28}]},   # farine × 2 + miel : 55 cu sinon
	"Galette_de_lichen": _vivre(
		"Galette de lichen", "🫓", "commun", 0.3,
		{"pv": 8, "pm": 4, "duree": 6, "regen_pv": 1},
		"Lichen des pentes bouilli dans le lait jusqu'à perdre son amertume, mêlé à la farine et "
		"cuit sur une pierre chaude. Elle craque sous la dent et laisse un goût de mousse.",
		sous_cat="boulangerie"),

	# ── Savonnerie ────────────────────────────────────────────────────────────
	"Savon_de_soufre": _vivre(
		"Savon de soufre", "🧼", "commun", 0.1,
		{"duree": 8, "regen_pv": 2, "buffs": {"R": 2}},
		"Pain gris et gras qui sent l'œuf gâté et la mer. Les baigneurs des sources s'en frottent "
		"contre les dartres et la vermine, puis restent dans l'eau chaude jusqu'à ne plus le sentir."),

	# ── Jardinier (serres des sources) ────────────────────────────────────────
	"Angelique": _composant(
		"Tiges d'angélique", "🌿", 0.3,
		"Grandes tiges creuses et sucrées sous des ombelles vertes plus hautes qu'un enfant. Elles "
		"poussent seules au bord des ruisseaux, mieux encore dans la chaleur des serres."
	) | {"sous_categorie": "angelique", "tags": ["plante"]},

	# ── Apothicairerie ────────────────────────────────────────────────────────
	"Tisane_de_lichen": _vivre(
		"Tisane de lichen", "🍵", "commun", 0.1,
		{"pv": 10, "duree": 5, "regen_pv": 2},
		"Lichen gris bouilli longtemps, qui donne un breuvage amer et gluant. On le fait boire aux "
		"enfants qui toussent et aux marins revenus du large avec le froid dans la poitrine."),
	"Sirop_d_angelique": _vivre(
		"Sirop d'angélique", "🧴", "peu_commun", 0.2,
		{"pm": 12, "duree": 6, "buffs": {"Vol": 2}},
		"Tiges d'angélique confites au miel jusqu'à faire un sirop vert et épais. Une cuillerée "
		"avant de prendre la mer, disent les mères, et le mal de mer reste au port."),

	# ── Cave ──────────────────────────────────────────────────────────────────
	"Hydromel_des_longues_nuits": _vivre(
		"Hydromel des longues nuits", "🍯", "peu_commun", 1.0,
		{"pm": 14, "duree": 6, "buffs": {"Vol": 3}},
		"Miel coupé d'eau chaude des sources, mis à fermenter dans des cornes cerclées de cuivre. "
		"On le boit pendant les semaines où le soleil ne se lève pas, en se racontant les mêmes "
		"histoires.", sous_cat="boisson"),
	"Eau_de_vie_de_carvi": _vivre(
		"Eau-de-vie de carvi", "🥃", "peu_commun", 0.7,
		{"pm": 16, "duree": 8, "buffs": {"F": 2, "Vol": 2}},
		"Alcool de grain clair et brûlant, parfumé de carvi. Les pêcheurs en boivent une rasade "
		"avant de pousser la barque, et une autre s'ils reviennent.", sous_cat="boisson"),
	"Liqueur_d_angelique": _vivre(
		"Liqueur d'angélique", "🍸", "rare", 0.6,
		{"pm": 18, "duree": 8, "buffs": {"Cha": 3, "Vol": 2}},
		"Eau-de-vie de carvi où l'on a laissé macérer l'angélique tout un hiver, adoucie au miel. "
		"Verte comme une aurore, elle se sert dans de tout petits verres.", sous_cat="boisson"),
	"Biere_de_malt_fume": _vivre(
		"Bière de malt fumé", "🍺", "commun", 1.0,
		{"pv": 10, "duree": 6, "buffs": {"R": 2}},
		"Orge germée séchée au-dessus de la tourbe, brassée à l'eau des sources. Elle est brune, "
		"épaisse, et goûte le feu de l'âtre.", sous_cat="boisson"),

	# ── Cuisine ───────────────────────────────────────────────────────────────
	"Skyr": _vivre(
		"Skyr", "🥣", "commun", 0.4,
		{"pv": 12, "duree": 6, "regen_pv": 1, "buffs": {"R": 1}},
		"Lait de brebis caillé et égoutté des jours dans un linge, épais au point de tenir la "
		"cuiller debout. On le mange froid, avec du lait par-dessus.", sous_cat="cuisine"),
	"Ragout_de_poisson": _vivre(
		"Ragoût de poisson", "🍲", "commun", 0.6,
		{"pv": 18, "duree": 6, "regen_pv": 2},
		"Poisson émietté dans le lait et le beurre, épaissi jusqu'à se tenir dans l'assiette. Le "
		"plat des soirs de pêche maigre, qui fait d'un poisson le repas de quatre.",
		sous_cat="cuisine"),
	"Soupe_de_mouton": _vivre(
		"Soupe de mouton aux racines", "🍲", "peu_commun", 0.9,
		{"pv": 24, "duree": 8, "buffs": {"F": 2}},
		"Mouton coupé gros, chou et panais, une marmite qui mijote depuis le matin au coin de "
		"l'âtre. On y revient deux fois, et la troisième on emporte un bol.", sous_cat="cuisine"),
	"Boudin_de_mouton": _vivre(
		"Boudin de mouton", "🌭", "commun", 0.4,
		{"pv": 16, "duree": 6, "buffs": {"R": 2}},
		"Sang et suif de mouton liés à la farine de seigle, cousus dans une panse et bouillis. On "
		"le tranche froid, ou on le fait revenir au beurre le lendemain.", sous_cat="cuisine"),

	# ── Bijouterie ────────────────────────────────────────────────────────────
	"Pierre_de_soleil": _outil(
		"Pierre de soleil", "☀️", "peu_commun", 0.1,
		"Losange de spath taillé, tenu dans un étui de cuir. Levé vers un ciel couvert, il "
		"s'assombrit ou s'éclaire selon l'endroit où se cache le soleil : les pilotes de la baie "
		"ne prennent pas la mer sans lui, et les navires qui en ont un à bord rentrent plus souvent "
		"que les autres."
	) | {"tags": ["navigation"]},   # traversée : rencontres × TRAVERSEE_NAVIGATION_FACTEUR (05/12)

	# ── Tabletterie ───────────────────────────────────────────────────────────
	"Jeu_de_tafl": _outil(
		"Jeu de tafl en ivoire de morse", "♟️", "peu_commun", 1.0,
		"Un plateau de bois quadrillé ; un roi et ses défenseurs taillés dans des défenses de "
		"morse, contre des assaillants deux fois plus nombreux. Une partie dure une veillée, la "
		"revanche la suivante."),

	# ── Grandes maisons ───────────────────────────────────────────────────────
	"Elixir_des_solfatares": _vivre(
		"Élixir des solfatares", "⚗️", "rare", 0.2,
		{"pm": 25, "duree": 10, "regen_pm": 2, "buffs": {"Int": 3}},
		"Liquide jaune pâle où flotte une paillette de spath qui ne coule jamais. Il sent les "
		"fumées de la lande ; ceux qui l'ont bu parlent d'une chaleur qui monte des pieds et ne "
		"redescend qu'au matin."),
	"Provende_de_garnison": _vivre(
		"Provende de garnison", "🧺", "rare", 2.0,
		{"pv": 45, "duree": 12, "buffs": {"R": 4, "Vol": 2}},
		"Un ballot de toile goudronnée : morue séchée, pain noir des sources, un pot de beurre "
		"salé. Les convois qui montent vers la forteresse du volcan en chargent par dizaines."
	) | {"valeur": [{"cu": 250}, {"cu": 600}]},   # dérivée : 820 cu, deux fois le Panier de provisions
}

# ── Les recettes ──────────────────────────────────────────────────────────────
# slug produit → (catégorie, [(clé, quantité)], quantité produite, portée). Clé = sous-catégorie
# (mêmes clés que les recettes en base) ou `item:<id>`.
R = REYKJAVIK
RECETTES = {
	"Agneau_fume_a_la_tourbe":     ("fumoir", [("viande", 3), ("item:Tourbe", 2), ("item:Sel", 1)], 2, R),
	"Poisson_fume_a_la_tourbe":    ("fumoir", [("item:Poisson", 2), ("item:Tourbe", 1)], 3, R),
	"Morue_sechee":                ("salaison", [("item:Poisson", 3), ("item:Sel", 1)], 4, R),
	"Requin_faisande":             ("salaison", [("item:Poisson", 4)], 2, R),
	"Ligne_de_fond":               ("corderie", [("crins", 3)], 1, R),
	"Bottes_en_peau_de_phoque":    ("tannerie", [("peaux", 2), ("item:Huile_de_phoque", 1), ("tendons", 1)], 1, R),
	"Cape_de_vadmal":              ("tissage", [("laine_tissee", 3)], 1, R),
	"Couverture_de_duvet_d_eider": ("plumasserie", [("plumes", 4), ("lin", 1)], 1, R),
	"Pain_de_seigle_des_sources":  ("boulangerie", [("item:farine_de_seigle", 2), ("item:Miel", 1), ("item:Sel", 1)], 2, R),
	"Galette_de_lichen":           ("boulangerie", [("item:Lichen", 2), ("item:farine_de_seigle", 1), ("item:Lait", 1)], 3, R),
	"Savon_de_soufre":             ("savonnerie", [("item:Soufre", 1), ("item:Huile_de_phoque", 2), ("item:Cendres", 1)], 3, R),
	"Angelique":                   ("jardinier", [("graines", 1)], 3, R),
	"Tisane_de_lichen":            ("apothicairerie", [("item:Lichen", 2), ("item:Eau_de_source", 1)], 2, R),
	"Sirop_d_angelique":           ("apothicairerie", [("item:Angelique", 2), ("item:Miel", 1)], 2, R),
	"Hydromel_des_longues_nuits":  ("cave", [("item:Miel", 3), ("item:Eau_de_source", 1)], 2, R),
	"Eau_de_vie_de_carvi":         ("cave", [("item:grain_d_orge", 3), ("item:Carvi", 1)], 2, R),
	"Liqueur_d_angelique":         ("cave", [("item:Angelique", 2), ("item:Eau_de_vie_de_carvi", 1), ("item:Miel", 1)], 2, R),
	"Biere_de_malt_fume":          ("cave", [("item:grain_d_orge", 3), ("item:Tourbe", 1), ("item:Eau_de_source", 1)], 3, R),
	"Skyr":                        ("cuisine", [("item:Lait", 3)], 2, R),
	"Ragout_de_poisson":           ("cuisine", [("item:Poisson", 2), ("item:Lait", 1), ("item:motte_de_beurre", 1)], 2, R),
	"Soupe_de_mouton":             ("cuisine", [("viande", 2), ("item:Chou_pomme", 1), ("item:Panais_de_sillon", 1)], 2, R),
	"Boudin_de_mouton":            ("cuisine", [("sang", 2), ("graisse", 1), ("item:farine_de_seigle", 1)], 3, R),
	"Pierre_de_soleil":            ("bijouterie", [("item:Spath", 1)], 1, R),
	"Jeu_de_tafl":                 ("tabletterie", [("crocs", 3), ("petit_rondin", 1)], 1, R),
	# Grandes maisons : croisées (aucun métier réuni ne fournit seul tous les intrants).
	"Elixir_des_solfatares":       ("grand_laboratoire_alchimique", [("item:Soufre", 2), ("item:Lichen", 2), ("item:Spath", 1)], 1, R),
	"Provende_de_garnison":        ("maison_des_conserves", [("item:Morue_sechee", 3), ("item:Pain_de_seigle_des_sources", 2), ("item:motte_de_beurre", 1)], 1, R),
}


if __name__ == "__main__":
	socle.main(ITEMS, RECETTES, SORTIE)
