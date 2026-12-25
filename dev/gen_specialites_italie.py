"""Spécialités d'ITALIE : mets de four, de cuisine et de saloir, condiments de cave, et objets
d'artisans (armurerie, bijouterie, cordonnerie, lutherie, maroquinerie, savonnerie, tissage).

    python dev/gen_specialites_italie.py [chemin/vers/telluris-dump-*.json]

Sortie : jsons/specialites_italie_a_importer.json (carte d'import de /admin), delta seul.

Portée `lieu:italie` : Rome aujourd'hui, toute autre cité italienne ensuite. Les boissons ont leur
lot (`gen_specialites_caves_italie.py`).

Deux matières neuves, GÉNÉRIQUES (le terroir vit dans la recette), que rien ne produit : ce sont des
feuilles, livrées aux seules boutiques d'Italie. ⚠️ Jamais `item:farine_de_froment` en cuisine : elle
sort du four du boulanger, ce serait une fausse feuille — les pâtes se font à la semoule.

⚠️ Rien n'est écrit si : un `_id` est pris par un doc différent (identique ⇒ sauté) ; un intrant n'a
pas de doc, ou n'est ni livré ni produit dans CHAQUE boutique d'Italie du métier ; une recette n'est
pas servie à toutes ces boutiques, et à elles seules.
"""

import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_specialites_france import _atteignables, brancher_moteur, charger, chemin_dump  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "specialites_italie_a_importer.json")
ITALIE = "lieu:italie"

# slug → (nom, icon, sous_categorie, poids, valeur min, valeur max, description)
MATIERES = {
	"Semoule_de_ble_dur": (
		"Semoule de blé dur", "🌾", "semoule", 0.5, 10, 26,
		"Grain dur concassé, jaune comme du sable. Il ne lève pas, mais il tient l'eau bouillante : "
		"c'est lui qui fait les pâtes."),
	"Fromage_de_brebis": (
		"Fromage de brebis", "🧀", "fromage", 0.4, 14, 36,
		"Meule dure et salée, frottée à l'huile par les bergers. On la râpe plus souvent qu'on ne la "
		"tranche."),
}

VIANDE, GRAISSE, FOIE = "viande", "graisse", "foie"    # clés de sous-catégorie, comme la boucherie les livre
FROMAGE, SEMOULE = "item:Fromage_de_brebis", "item:Semoule_de_ble_dur"

# slug → (métier, nom, icon, rareté, poids, effets, intrants [(clé, qté)], quantité produite, description)
METS = {
	# ── Four ──
	"Focaccia": (
		"boulangerie", "Focaccia", "🫓", "commun", 0.5, {"pv": 14, "duree": 6, "buffs": {"R": 2}},
		[("item:farine_de_froment", 2), ("item:Olives", 3), ("item:herbes_de_fournil", 1),
		 ("item:levain_de_chef", 1), ("item:Sel", 1)], 3,
		"Pain plat creusé du bout des doigts, pour que l'huile des olives y reste. On le vend à la "
		"coupe, encore brûlant."),
	"Pizza_blanche": (
		"boulangerie", "Pizza blanche", "🍕", "peu_commun", 0.7, {"pv": 24, "duree": 8, "buffs": {"F": 3}},
		[("item:farine_de_froment", 2), (FROMAGE, 2), ("item:Olives", 2), ("item:levain_de_chef", 1)], 2,
		"Pâte étirée à la main, fromage de brebis et olives, trois minutes au plus fort du four. Elle se "
		"plie en quatre et se mange debout."),
	"Libum": (
		"boulangerie", "Libum", "🍰", "peu_commun", 0.4, {"pv": 16, "pm": 8, "duree": 8, "buffs": {"Vol": 3}},
		[("item:farine_de_froment", 1), (FROMAGE, 2), ("item:oeufs_de_ferme", 1), ("item:miel_de_bruyere", 1)], 2,
		"Gâteau de fromage cuit sur des feuilles et noyé de miel. Les vieux Romains en laissaient un devant "
		"l'autel de la maison, et mangeaient les autres."),
	"Panettone": (
		"boulangerie", "Panettone", "🧁", "rare", 0.9, {"pv": 30, "pm": 12, "duree": 10, "buffs": {"Cha": 4}},
		[("item:farine_de_froment", 3), ("item:oeufs_de_ferme", 3), ("item:motte_de_beurre", 2),
		 ("item:raisins_secs", 3), ("item:levain_de_chef", 1)], 2,
		"Haute brioche de Milan, piquée de raisins secs. Elle lève deux nuits, puis refroidit la tête en bas "
		"pour ne pas retomber."),
	"Panforte_de_Sienne": (
		"boulangerie", "Panforte de Sienne", "🥮", "rare", 0.4, {"pv": 22, "pm": 14, "duree": 12, "buffs": {"R": 4}},
		[("item:Amandes", 3), ("item:Figues", 3), ("item:miel_de_bruyere", 2), ("item:epices_douces", 1)], 3,
		"Galette sombre d'amandes, de figues et d'épices, si dense qu'on la casse au couteau. Un pèlerin en "
		"garde un quartier jusqu'au bout de la route."),
	"Cannoli": (
		"boulangerie", "Cannoli", "🥖", "peu_commun", 0.15, {"pv": 14, "pm": 8, "duree": 6, "buffs": {"Cha": 3}},
		[("item:farine_de_froment", 1), ("item:Creme", 2), ("item:Sucre", 1), ("item:Amandes", 1)], 4,
		"Tubes de pâte frite venus de Sicile, remplis de crème au dernier moment. Garnis trop tôt, ils "
		"ramollissent, et le client le fait savoir."),
	"Cantucci": (
		"boulangerie", "Cantucci", "🍪", "commun", 0.1, {"pv": 10, "duree": 10, "regen_pv": 1},
		[("item:farine_de_froment", 2), ("item:Amandes", 2), ("item:Sucre", 1), ("item:oeufs_de_ferme", 1)], 6,
		"Biscuits toscans aux amandes, cuits deux fois. Secs à casser une dent : on les trempe dans le vin."),
	"Amaretti": (
		"boulangerie", "Amaretti", "🍥", "peu_commun", 0.05, {"pm": 12, "duree": 6, "buffs": {"Int": 3}},
		[("item:Amandes", 3), ("item:Sucre", 2), ("item:oeufs_de_ferme", 1)], 6,
		"Petits macarons d'amande, craquants dehors et tendres dedans, avec une pointe d'amertume."),

	# ── Cuisine ──
	"Tagliatelles_au_ragout": (
		"cuisine", "Tagliatelles au ragoût", "🍝", "peu_commun", 0.9, {"pv": 30, "duree": 10, "buffs": {"F": 4}},
		[(SEMOULE, 2), ("item:oeufs_de_ferme", 2), (VIANDE, 2), ("item:Vin_de_pays", 1)], 2,
		"Rubans de pâte aux œufs sous une viande hachée, mijotée au vin tout un matin. À Bologne, on se "
		"brouille pour moins que la recette de la sauce."),
	"Cacio_e_pepe": (
		"cuisine", "Cacio e pepe", "🍜", "peu_commun", 0.7, {"pv": 26, "duree": 8, "buffs": {"V": 3}},
		[(SEMOULE, 3), (FROMAGE, 2), ("item:epices_douces", 1)], 3,
		"Longues pâtes liées de fromage râpé, d'épices moulues et d'un peu d'eau de cuisson. Le plat des "
		"bergers du Latium, que Rome leur a pris."),
	"Lasagnes": (
		"cuisine", "Lasagnes", "🥘", "rare", 1.3, {"pv": 38, "duree": 10, "buffs": {"R": 5}},
		[(SEMOULE, 3), (VIANDE, 2), (FROMAGE, 2), ("item:Lait", 2), ("item:motte_de_beurre", 1)], 2,
		"Feuilles de pâte, viande, lait épaissi et fromage, couche après couche. On attend que le plat "
		"refroidisse pour le couper droit, en théorie."),
	"Ravioli": (
		"cuisine", "Ravioli", "🥟", "peu_commun", 0.6, {"pv": 24, "pm": 6, "duree": 8, "buffs": {"Ag": 3}},
		[(SEMOULE, 2), ("item:oeufs_de_ferme", 1), (FROMAGE, 1), ("item:herbes_de_fournil", 1)], 2,
		"Petits coussins de pâte fermés sur du fromage et des herbes. Un coin mal pincé, et la farce part "
		"dans le bouillon."),
	"Gnocchi_a_la_romaine": (
		"cuisine", "Gnocchi à la romaine", "🥯", "commun", 0.7, {"pv": 20, "duree": 8, "regen_pv": 1},
		[(SEMOULE, 2), ("item:Lait", 2), (FROMAGE, 1), ("item:motte_de_beurre", 1)], 3,
		"Disques de semoule cuite au lait, rangés en tuiles et gratinés. Le repas du jeudi dans la moitié "
		"des maisons de Rome."),
	"Risotto_a_la_truffe": (
		"cuisine", "Risotto à la truffe", "🍚", "rare", 0.9, {"pv": 28, "pm": 16, "duree": 10, "buffs": {"Cha": 5}},
		[("item:Riz", 4), ("item:motte_de_beurre", 1), ("item:Vin_de_pays", 1), (FROMAGE, 1), ("item:Truffe", 1)], 2,
		"Riz des plaines du Pô remué sans relâche jusqu'à devenir crème, truffe râpée au dernier tour de "
		"cuiller. Celui qui remue ne parle à personne."),
	"Saltimbocca": (
		"cuisine", "Saltimbocca", "🥩", "peu_commun", 0.5, {"pv": 26, "duree": 6, "buffs": {"V": 4}},
		[(VIANDE, 2), ("item:herbes_de_fournil", 1), ("item:motte_de_beurre", 1), ("item:Vin_de_pays", 1)], 2,
		"Tranches de veau battues fines, une feuille d'herbe piquée dessus, saisies et mouillées de vin. Le "
		"nom veut dire « saute en bouche »."),
	"Osso_buco": (
		"cuisine", "Osso buco", "🍖", "rare", 1.2, {"pv": 36, "duree": 10, "buffs": {"F": 5}},
		[(VIANDE, 3), ("item:Vin_de_pays", 2), ("item:motte_de_beurre", 1), ("item:herbes_de_fournil", 1)], 2,
		"Jarret de veau scié en rouelles, cuit au vin blanc à la mode de Milan. La moelle se garde pour la "
		"fin, et on se la dispute."),
	"Porchetta": (
		"cuisine", "Porchetta", "🐖", "rare", 1.4, {"pv": 40, "duree": 10, "buffs": {"F": 4}},
		[(VIANDE, 4), ("item:herbes_de_fournil", 2), ("item:Sel", 1)], 3,
		"Cochon désossé, bourré d'herbes et de sel, roulé puis rôti une nuit entière. On la vend au bord des "
		"routes, au poids, couenne comprise."),
	"Foie_a_la_venitienne": (
		"cuisine", "Foie à la vénitienne", "🍳", "peu_commun", 0.6, {"pv": 22, "pm": 8, "duree": 8, "buffs": {"Cha": 3}},
		[(FOIE, 2), ("item:motte_de_beurre", 1), ("item:Vin_de_pays", 1)], 2,
		"Foie émincé, passé au feu vif et déglacé au vin. Une minute de trop et il sert de semelle, disent "
		"les gondoliers."),
	"Friture_d_Ostie": (
		"cuisine", "Friture d'Ostie", "🍤", "commun", 0.5, {"pv": 18, "duree": 6, "buffs": {"Ag": 3}},
		[("item:Poisson", 3), (SEMOULE, 1), ("item:Olives", 2)], 3,
		"Petits poissons du port roulés dans la semoule et jetés dans l'huile. Servis dans un cornet, têtes "
		"comprises."),
	"Panna_cotta": (
		"cuisine", "Panna cotta", "🍮", "peu_commun", 0.3, {"pv": 12, "pm": 12, "duree": 6, "buffs": {"Vol": 3}},
		[("item:Creme", 3), ("item:Lait", 1), ("item:Sucre", 1)], 3,
		"Crème cuite du Piémont, prise au frais et démoulée d'un coup sec. Elle doit trembler sans tomber."),

	# ── Saloir ──
	"Jambon_de_Parme": (
		"salaison", "Jambon de Parme", "🍖", "rare", 1.2, {"pv": 30, "duree": 12, "buffs": {"R": 4}},
		[(VIANDE, 4), ("item:Sel", 3)], 2,
		"Cuisse salée, puis pendue une année au vent des collines. Du sel, de l'air et de la patience : on "
		"n'y met rien d'autre."),
	"Mortadelle": (
		"salaison", "Mortadelle", "🌭", "peu_commun", 0.6, {"pv": 20, "duree": 8, "buffs": {"F": 3}},
		[(VIANDE, 2), (GRAISSE, 1), ("item:epices_douces", 1), ("item:Sel", 1)], 3,
		"Grosse saucisse rose de Bologne, pilée au mortier et marquée de dés de gras. Coupée assez fin, on "
		"lirait au travers."),
	"Guanciale": (
		"salaison", "Guanciale", "🥓", "commun", 0.4, {"pv": 12, "duree": 8, "regen_pv": 1},
		[(GRAISSE, 2), (VIANDE, 1), ("item:Sel", 1), ("item:herbes_de_fournil", 1)], 3,
		"Joue de porc séchée sous le sel et les herbes. Les cuisines de Rome en mettent partout, et le disent "
		"rarement."),
	"Garum": (
		"salaison", "Garum", "🏺", "peu_commun", 0.4, {"pm": 14, "duree": 8, "buffs": {"Vol": 3}},
		[("item:Poisson", 4), ("item:Sel", 2)], 2,
		"Jus ambré de poissons laissés au sel et au soleil tout un été. L'odeur éloigne les voisins, le goût "
		"les ramène."),

	# ── Cave ──
	"Huile_d_olive_de_Sabine": (
		"cave", "Huile d'olive de Sabine", "🫒", "peu_commun", 0.6, {"pv": 10, "duree": 10, "regen_pv": 2},
		[("item:Olives", 8)], 2,
		"Première presse des oliviers de Sabine, verte et piquante. On en verse sur le pain, sur la viande et "
		"sur les brûlures."),
	"Vinaigre_balsamique_de_Modene": (
		"cave", "Vinaigre balsamique de Modène", "⚗️", "rare", 0.3, {"pm": 16, "duree": 10, "buffs": {"Int": 4}},
		[("item:Raisin", 8)], 1,
		"Moût de raisin réduit au feu, puis vieilli de tonneau en tonneau, chacun plus petit que le "
		"précédent. Il se compte en gouttes."),
}
SOUS_CATEGORIES = {"boulangerie": "boulangerie", "cuisine": "cuisine", "salaison": "salaison", "cave": "condiment"}

# slug → (métier, champs du doc item, intrants, quantité produite). Chiffres calés sur les pièces voisines du
# même métier (Dague et Gladius, Heaume de fer, talisman et amulette, Rebec et Viole d'archet, Capuche…).
OBJETS = {
	"Cinquedea": ("armurerie", {
		"nom": "Cinquedea", "icon": "🗡️", "rarete": "peu_commun", "categorie": "arme",
		"slots": ["main_droite", "main_gauche"], "poids": 0.7, "tags": ["cac", "tranchant", "legere"], "portee": 1,
		"bonus_crit": 2, "bonus_degats": 2, "bonus_degats_dice": 6, "bonus_initiative": 2, "bonus": {"Cha": 1},
		"description": "Dague de Ferrare, large de cinq doigts à la garde et finie en pointe. Les élégants la "
		"portent au creux des reins, lame gravée, pour qu'on la voie."},
		[("acier", 1), ("fer", 1), ("peaux", 1), ("manche", 1)], 1),
	"Barbute": ("armurerie", {
		"nom": "Barbute", "icon": "⛑️", "rarete": "peu_commun", "categorie": "armure",
		"slots": ["tete"], "poids": 2.2, "tags": ["armure_metal"], "bonus_pa": 4, "bonus": {"R": 1},
		"description": "Casque des compagnies d'Italie, d'une seule pièce, ouvert en T sur les yeux et la "
		"bouche. Il laisse respirer, et ne laisse guère passer que cela."},
		[("acier", 2), ("fer", 1), ("peaux", 1)], 1),
	"Cornicello": ("bijouterie", {
		"nom": "Cornicello", "icon": "🌶️", "rarete": "peu_commun", "categorie": "armure", "sous_categorie": "bijou",
		"slots": ["cou"], "poids": 0.05, "tags": [], "bonus": {"Ch": 3},
		"description": "Petite corne de corail rouge montée sur métal, contre le mauvais œil. À Naples, on "
		"l'offre : achetée pour soi, elle ne marcherait pas."},
		[("item:Corail", 1), ("metaux_precieux", 1)], 1),
	"Camee_romain": ("bijouterie", {
		"nom": "Camée romain", "icon": "🏵️", "rarete": "rare", "categorie": "armure", "sous_categorie": "bijou",
		"slots": ["cou"], "poids": 0.1, "tags": [], "bonus_pm": 2, "bonus": {"Cha": 4},
		"description": "Profil clair taillé dans la couche haute d'une pierre sombre, serti d'un filet d'or. "
		"Chaque famille jure y reconnaître un ancêtre."},
		[("gemmes", 2), ("metaux_precieux", 2)], 1),
	"Caligae": ("cordonnerie", {
		"nom": "Caligae", "icon": "🩴", "rarete": "peu_commun", "categorie": "armure",
		"slots": ["pieds"], "poids": 0.8, "tags": ["armure_cuir"], "bonus_pa": 1, "bonus": {"V": 1, "R": 1},
		"description": "Sandales lacées haut, semelle cloutée de fer, au patron des anciennes légions. On les "
		"entend venir de loin sur le pavé."},
		[("peaux", 2), ("fer", 1)], 1),
	"Violon_de_Cremone": ("lutherie", {
		"nom": "Violon de Crémone", "icon": "🎻", "rarete": "rare", "categorie": "arme",
		"sous_categorie": "instrument", "slots": ["main_droite", "main_gauche"], "poids": 0.9, "tags": ["cac"],
		"portee": 1, "deux_mains": True, "restriction": {"Cha": 40}, "bonus_degats_dice": 2,
		"bonus": {"Cha": 7, "Ag": 2},
		"description": "Caisse voûtée et vernis roux, quatre cordes, un archet. Les luthiers de Crémone taisent "
		"la composition du vernis, même à leurs apprentis."},
		[("item:Table_d_harmonie", 3), ("item:cordes_d_instrument", 4), ("item:Archet", 1), ("poix", 1)], 1),
	"Masque_de_Venise": ("maroquinerie", {
		"nom": "Masque de Venise", "icon": "🎭", "rarete": "peu_commun", "categorie": "armure",
		"slots": ["tete"], "poids": 0.2, "tags": ["armure_cuir"], "bonus": {"Cha": 4, "Ag": 1},
		"description": "Demi-visage de cuir moulé, blanchi et peint. Pendant le carnaval, nul ne demande qui le "
		"porte ; le reste de l'année, on évite de répondre."},
		[("peaux", 2), ("item:Chiffon", 1)], 1),
	"Savon_de_Venise": ("savonnerie", {
		"nom": "Savon de Venise", "icon": "🧼", "rarete": "peu_commun", "categorie": "consommable",
		"slots": [], "poids": 0.1, "tags": [], "effets": {"duree": 10, "regen_pv": 1, "buffs": {"Cha": 5}},
		"description": "Pain blanc et dur, cuit à l'huile d'olive et à la cendre marine, frappé d'un lion. Il "
		"fond lentement et ne sent presque rien : c'est le luxe."},
		[("item:Olives", 5), ("item:Cendres", 1), ("item:Sel", 1)], 3),
	"Toge": ("tissage", {
		"nom": "Toge", "icon": "🥻", "rarete": "peu_commun", "categorie": "armure",
		"slots": ["torse"], "poids": 2.0, "tags": ["armure_tissu"], "bonus_pa": 1, "bonus": {"Cha": 4, "Vol": 1, "Ag": -1},
		"description": "Grand pan de laine blanche drapé sur l'épaule gauche. Il faut un quart d'heure et un "
		"ami pour la mettre, et de la tenue pour la garder."},
		[("laine_tissee", 5)], 1),
	"Pourpoint_en_velours_de_Genes": ("tissage", {
		"nom": "Pourpoint en velours de Gênes", "icon": "👘", "rarete": "rare", "categorie": "armure",
		"slots": ["torse"], "poids": 0.9, "tags": ["armure_tissu"], "bonus_pa": 1, "bonus": {"Cha": 6},
		"description": "Velours de soie à grands ramages, coupé près du corps et doublé de lin. La couleur "
		"change selon qu'on le caresse dans un sens ou dans l'autre."},
		[("soie", 4), ("lin", 1)], 1),
}


def _recette(slug: str, metier: str, intrants: list, quantite: int) -> dict:
	return {
		"_id": "recette:specialite_%s" % slug.lower(), "type": "recette",
		"lieu_categorie": metier, "lieu_portee": ITALIE,
		"objet_final": slug, "quantite_produite": quantite,
		"matieres_premieres": [{"item" if cle.startswith("item:") else "sous_categorie": cle, "quantite": q}
							   for (cle, q) in intrants],
	}


def construire_lot() -> list:
	"""Matières neuves, puis (item, recette) de chaque spécialité."""
	lot = []
	for slug, (nom, icon, sous_cat, poids, vmin, vmax, desc) in MATIERES.items():
		lot.append({
			"_id": "item:" + slug, "type": "item", "nom": nom, "description": desc, "icon": icon,
			"rarete": "commun", "categorie": "composant", "sous_categorie": sous_cat, "slots": [], "tags": [],
			"poids": poids, "valeur": [{"cu": vmin}, {"cu": vmax}],
		})
	for slug, (metier, nom, icon, rarete, poids, effets, intrants, quantite, desc) in METS.items():
		lot.append({
			"_id": "item:" + slug, "type": "item", "nom": nom, "description": desc, "icon": icon,
			"rarete": rarete, "categorie": "consommable", "sous_categorie": SOUS_CATEGORIES[metier],
			"slots": [], "tags": [], "poids": poids, "effets": effets,
		})
		lot.append(_recette(slug, metier, intrants, quantite))
	for slug, (metier, champs, intrants, quantite) in OBJETS.items():
		lot.append({"_id": "item:" + slug, "type": "item", "sous_categorie": "", **champs})
		lot.append(_recette(slug, metier, intrants, quantite))
	return lot


def main() -> int:
	source = chemin_dump()
	docs = charger(source)
	index = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	_cs, marche = brancher_moteur(docs, index)

	lot, erreurs, nouveaux = construire_lot(), [], []
	for doc in lot:
		existant = index.get(doc["_id"])
		if existant is None:
			nouveaux.append(doc)
		elif {k: v for k, v in existant.items() if k != "_rev"} != doc:
			erreurs.append("%s : _id déjà pris par un autre doc" % doc["_id"])
	for doc in nouveaux:    # la vue du moteur devient l'état d'APRÈS l'import
		index[doc["_id"]] = doc
		docs.append(doc)
	marche.reset_prix_cache()

	lieux = [d for d in docs if isinstance(d, dict) and d.get("type") == "lieu"]
	servies = {L["_id"]: {r.get("_id") for r in marche.recettes_lieu(L)} for L in lieux}
	italiens = [L for L in lieux if ITALIE in marche.portees_lieu(L)]
	atteints = {L["_id"]: _atteignables(marche, L) for L in italiens}
	lignes = []
	for recette in (d for d in lot if d["type"] == "recette"):
		slug, metier = recette["objet_final"], recette["lieu_categorie"]
		boutiques = [L["_id"] for L in italiens if metier in marche.categories_incluses(L.get("categorie") or "")]
		if not boutiques:
			erreurs.append("%s : aucune boutique « %s » sous %s" % (slug, metier, ITALIE))
		if {i for i, ids in servies.items() if recette["_id"] in ids} != set(boutiques):
			erreurs.append("%s : servie ailleurs qu'aux boutiques d'Italie du métier, ou pas à toutes" % slug)
		for cle, _q in marche.recette_matieres(recette):
			if cle.startswith("item:") and cle not in index:
				erreurs.append("%s : intrant %s sans doc" % (slug, cle))
			for lid in boutiques:
				if cle not in atteints[lid]:
					erreurs.append("%s : %s ni livré ni produit à %s (fausse feuille)" % (slug, cle, lid))
		lignes.append((metier, slug, len(boutiques)))

	if erreurs:
		print("ABANDON, aucun fichier écrit :")
		for e in erreurs:
			print("   ✗ %s" % e)
		return 1
	print("Dump lu : %s" % os.path.basename(source))
	for metier, slug, nb in lignes:
		print("   %-13s %-32s %d boutique(s)" % (metier, slug, nb))
	if not nouveaux:
		print("base à jour : aucun fichier écrit")
		return 0
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(nouveaux, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print("→ %s (%d docs)" % (os.path.relpath(SORTIE, RACINE), len(nouveaux)))
	return 0


if __name__ == "__main__":
	sys.exit(main())
