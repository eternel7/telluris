"""Recettes EXCLUSIVES à l'Islande pour les grands ateliers de Reykjavik (Auteur, 11/12/2026).

Toutes PORTÉES (`lieu_portee: lieu:islande`) : seules les grandes maisons d'Islande les cuisent —
aujourd'hui celles de Reykjavik (dev/gen_reykjavik_magasins.py : soufrière, séchoirs ;
dev/gen_reykjavik_grands_ateliers.py : cuir, arsenal, textile, cabinet des spécimens).
Lore : docs/lore/cites/20260820_decrire_l_histoire_de_reykjavik.md — mer, mouton, sources chaudes,
lichen, soufre, eider, ivoire de morse, Ulfheðnar.

    python dev/gen_islande_grands_ateliers.py [--dump jsons/telluris-dump-*.json]

Sortie : AJOUTÉE à jsons/reykjavik_grands_ateliers_a_importer.json (un seul fichier pour la commande).
Lancer d'abord dev/gen_reykjavik_grands_ateliers.py : son fichier entre dans la vue du moteur
(`--source`, d'office) — les quatre maisons y existent avant d'être en base —, puis ce lot y est
ajouté. Rejeu sur un fichier déjà complet ou une base à jour : rien n'est réécrit.

Garde-fous : ceux de dev/gen_bourrellerie.py (`main`) — collision d'`_id`, intrant sans doc, FAUSSE
FEUILLE contrôlée par boutique de la portée, grande maison NON CROISÉE (aucun métier réuni ne
fournit seul tous les intrants). Aucune matière neuve : rien que ce que l'Islande produit déjà
(spécialités de Reykjavik) ou ce que ses métiers achètent.
"""

import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import gen_bourrellerie as socle                       # noqa: E402
from gen_bourrellerie import _piece                    # noqa: E402

# UN SEUL fichier pour toute la commande (CLAUDE.md §18) : celui de dev/gen_reykjavik_grands_ateliers.py,
# complété par ce lot (`fusionner`). Lancer ce générateur-là d'abord.
SOURCE_MAISONS = os.path.join(RACINE, "jsons", "reykjavik_grands_ateliers_a_importer.json")
SORTIE = SOURCE_MAISONS
_LOT_SEUL = os.path.join(RACINE, "jsons", "_islande_grands_ateliers.tmp.json")
ISLANDE = "lieu:islande"


def _vivre(nom, icon, rarete, poids, effets, description, sous_cat=""):
	return {"nom": nom, "icon": icon, "rarete": rarete, "categorie": "consommable",
			"sous_categorie": sous_cat, "slots": [], "poids": poids, "effets": effets,
			"description": description}


def _arme(nom, icon, rarete, poids, description, tags, **champs):
	return {"nom": nom, "icon": icon, "rarete": rarete, "categorie": "arme", "sous_categorie": "",
			"slots": ["main_droite", "main_gauche"], "poids": poids, "tags": list(tags),
			"description": description} | champs


# Niveaux calés sur l'existant : pièce de grande maison « rare » (Gants de courroyeur pa 2 + Ag 1,
# Baudrier de l'Arsenal pa 3 + Ag 2), armes communes + 1 à 2 points, panier de grande maison pv 45-50.
ITEMS = {
	# ── Grande manufacture du cuir (tannerie + bourrellerie) ──────────────────
	"Bottes_de_glacier": _piece(
		"Bottes de glacier", "🥾", "pieds", 1.4,
		"Des bottes en peau de phoque reprises par un bourrelier : sangle sur le cou-de-pied, "
		"boucle de fer à la cheville. On les serre au départ du glacier et on ne les desserre "
		"qu'au retour.", rarete="rare", tags=("armure_cuir",), bonus_pa=3, bonus={"R": 2, "Ag": 1}),
	"Manteau_de_phoquier": _piece(
		"Manteau de phoquier", "🧥", "epaules", 2.4,
		"Deux peaux graissées à l'huile de phoque, cousues poil dehors et tenues par une sangle "
		"en travers de la poitrine. Les embruns y perlent sans jamais traverser.",
		rarete="rare", tags=("armure_cuir",), bonus_pa=3, bonus={"R": 2}),

	# ── Grand arsenal (armurerie + corderie / tannerie) ───────────────────────
	"Harpon_a_ligne": _arme(
		"Harpon à ligne", "🔱", "rare", 3.0,
		"Fer barbelé au bout d'une hampe, et cent brasses de ligne de fond lovées à la ceinture. "
		"Ce qu'il touche ne s'en va plus : il reste à tirer.",
		("jet", "lourde"), portee=4, restriction={"F": 18}, bonus_degats=4,
		bonus_degats_dice=6, bonus_cd=3),
	"Hache_d_ulfhedinn": _arme(
		"Hache d'ulfheðinn", "🪓", "rare", 3.0,
		"Fer large et court, manche serré dans une sangle de cuir pour que la paume ne glisse pas "
		"dans le sang. Les Ulfheðnar ne la lancent jamais : ils viennent la reprendre.",
		("cac", "tranchant"), portee=1, restriction={"F": 18}, bonus_degats=5,
		bonus_degats_dice=6, bonus_initiative=1),

	# ── Grande manufacture textile (tissage + plumasserie) ────────────────────
	"Cape_de_vadmal_doublee_d_eider": _piece(
		"Cape de vadmal doublée d'eider", "🧥", "epaules", 1.6,
		"Le drap gris des Laveuses, doublé d'une couverture de duvet d'eider piquée en losanges. "
		"On la porte pour traverser la lande en plein hiver et l'on arrive en sueur.",
		rarete="rare", tags=("armure_tissu",), bonus_pa=2, bonus={"R": 3}),
	"Bonnet_d_eider": _piece(
		"Bonnet de laine à l'eider", "🧶", "tete", 0.2,
		"Laine foulée aux sources, rabats sur les oreilles, une poignée de duvet cousue au "
		"sommet. Les pêcheurs le gardent pour dormir.",
		rarete="peu_commun", tags=("armure_tissu",), bonus_pa=1, bonus={"R": 1, "Vol": 1}),

	# ── Cabinet des spécimens (taxidermie + plumasserie + tabletterie) ────────
	"Amulette_des_grands_volants": _piece(
		"Amulette des grands volants", "🪶", "cou", 0.1,
		"Un collier de crocs repris par une plumassière, garni de rémiges de faucon. Les chasseurs de "
		"l'Esja la portent pour que les bêtes du ciel les voient venir de loin — et les laissent.",
		rarete="rare", bonus={"Vol": 2}, bonus_pm=3, bonus_initiative=1),
	"Baton_de_seidr": {
		"nom": "Bâton de seiðr", "icon": "🪄", "rarete": "rare", "categorie": "catalyseur",
		"sous_categorie": "", "slots": ["main_gauche"], "poids": 1.2, "tags": [],
		"bonus_pm": 4, "bonus": {"Vol": 1}, "effets": {"canalisation": 1},
		"restriction": {"Vol": 25},
		"description": "Un sceptre d'os poli, une plume totem nouée au sommet par des tendons. "
					   "La völva qui le tient chante, et le monde écoute un peu."},

	# ── Grand laboratoire alchimique (labo + apothicairerie) ──────────────────
	"Onguent_des_solfatares": _vivre(
		"Onguent des solfatares", "🫙", "rare", 0.3,
		{"pv": 20, "duree": 8, "regen_pv": 3},
		"Soufre jaune broyé dans une tisane de lichen jusqu'à faire une pâte grise. Elle brûle "
		"une minute et referme la plaie avant la nuit."),

	# ── Maison des conserves (salaison + fumoir + boulangerie) ────────────────
	"Panier_du_thorrablot": _vivre(
		"Panier du Þorrablót", "🧺", "rare", 2.0,
		{"pv": 50, "duree": 12, "buffs": {"R": 4, "Vol": 3}},
		"Le banquet du mois de Þorri dans un panier d'osier : requin faisandé, agneau fumé à la "
		"tourbe, galettes de lichen. On l'ouvre au cœur de l'hiver, et l'on mange jusqu'au "
		"printemps."),
}

# slug produit → (catégorie, [(clé, quantité)], quantité produite, portée).
I = ISLANDE
RECETTES = {
	"Bottes_de_glacier":              ("grande_manufacture_du_cuir", [("item:Bottes_en_peau_de_phoque", 1), ("item:Sangle_de_cuir", 1), ("item:Boucle_de_fer", 1)], 1, I),
	"Manteau_de_phoquier":            ("grande_manufacture_du_cuir", [("peaux", 2), ("item:Huile_de_phoque", 1), ("item:Sangle_de_cuir", 1)], 1, I),
	"Harpon_a_ligne":                 ("grand_arsenal", [("hampe", 1), ("fer", 1), ("item:Ligne_de_fond", 1)], 1, I),
	"Hache_d_ulfhedinn":              ("grand_arsenal", [("fer", 2), ("manche", 1), ("item:Sangle_de_cuir", 1)], 1, I),
	"Cape_de_vadmal_doublee_d_eider": ("grande_manufacture_textile", [("item:Cape_de_vadmal", 1), ("item:Couverture_de_duvet_d_eider", 1)], 1, I),
	"Bonnet_d_eider":                 ("grande_manufacture_textile", [("laine_tissee", 1), ("plumes", 2)], 1, I),
	"Amulette_des_grands_volants":    ("cabinet_des_specimens", [("item:Collier_de_crocs", 1), ("item:parure", 1)], 1, I),
	"Baton_de_seidr":                 ("cabinet_des_specimens", [("item:Sceptre_os", 1), ("item:Plume_totem", 1), ("tendons", 1)], 1, I),
	"Onguent_des_solfatares":         ("grand_laboratoire_alchimique", [("item:Soufre", 1), ("item:Tisane_de_lichen", 1)], 2, I),
	"Panier_du_thorrablot":           ("maison_des_conserves", [("item:Requin_faisande", 1), ("item:Agneau_fume_a_la_tourbe", 1), ("item:Galette_de_lichen", 2)], 1, I),
}


def fusionner(maisons: list, islande: list) -> list:
	"""PURE. Le fichier unique : lot des maisons, puis ce lot (un `_id` commun : celui de ce lot)."""
	ids = {d["_id"] for d in islande}
	return [d for d in maisons if d["_id"] not in ids] + list(islande)


if __name__ == "__main__":
	import json
	if os.path.exists(SOURCE_MAISONS) and "--source" not in sys.argv:
		sys.argv += ["--source", SOURCE_MAISONS]
	if os.path.exists(_LOT_SEUL):
		os.remove(_LOT_SEUL)
	socle.main(ITEMS, RECETTES, _LOT_SEUL)
	if os.path.exists(_LOT_SEUL):          # rien d'écrit ⇒ base (ou fichier) déjà à jour
		with open(_LOT_SEUL, encoding="utf-8") as f:
			lot = json.load(f)
		os.remove(_LOT_SEUL)
		maisons = []
		if os.path.exists(SORTIE):
			with open(SORTIE, encoding="utf-8") as f:
				maisons = json.load(f)
		with open(SORTIE, "w", encoding="utf-8") as f:
			json.dump(fusionner(maisons, lot), f, ensure_ascii=False, indent="\t")
			f.write("\n")
		print("→ %s (fichier unique, %d docs)" % (os.path.relpath(SORTIE, RACINE), len(maisons) + len(lot)))
