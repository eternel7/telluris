"""Objets d'ISLANDE hors nourriture et consommables (retenus le 05/12/2026, questionnaire).

Huit objets FABRIQUÉS par les boutiques de Reykjavik (recettes PORTÉES `lieu_portee:
lieu:reykjavik`) et quatre objets UNIQUES, sans recette ni rayon : leur moyen d'obtention (quête,
PNJ) reste à écrire — ici seulement leur doc item, `valeur` explicite.

Mythes d'appui (adapter plutôt qu'inventer) : Landvættir (Heimskringla de Snorri), atgeir de
Gunnarr (saga de Njáll), Ægishjálmur de Fáfnir (saga des Völsungar), Vegvísir (staves magiques
islandais), moufles à deux pouces des pêcheurs, valshamr de Freyja, sax du tertre de Kárr (saga
de Grettir), bâton de la petite völva (saga d'Erik le Rouge), Sæmundr le Sage et le phoque.

    python dev/gen_objets_islande.py [--dump jsons/telluris-dump-*.json]

Sortie :
    jsons/objets_islande_a_importer.json   (carte d'import de /admin)

Garde-fous : ceux de dev/gen_bourrellerie.py (`main`) — collision d'`_id`, intrant sans doc,
FAUSSE FEUILLE contrôlée par boutique de la portée. Aucune matière neuve : tous les intrants
sont des sous-catégories ou des items déjà en base.

Statistiques calées sur l'existant : Rondache (PA 5), Glaive (hast 1D6+4), Harpon (jet portée 3),
amulette / talisman (cou), Gants d'archer, Cape-ailes de Griffon (rare, Ag 4, esquive 2), bâtons
de magicien (PM 6-8), catalyseurs rares (Corne de Licorne, Œil de Gorgone serti).
"""

import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import gen_bourrellerie as socle                                  # noqa: E402
from gen_bourrellerie import _piece                               # noqa: E402
from objets_uniques_table import retoucher  # noqa: E402 — chiffres du 24/12/2026

SORTIE = os.path.join(RACINE, "jsons", "objets_islande_a_importer.json")
REYKJAVIK = "lieu:reykjavik"


def _arme(nom, icon, rarete, slots, poids, tags, description, **stats):
	doc = {"nom": nom, "icon": icon, "rarete": rarete, "categorie": "arme", "slots": list(slots),
		   "poids": poids, "tags": list(tags), "description": description}
	doc.update(stats)
	return doc


ITEMS = {
	# ── L'Enclume de la Tour (armurerie) ──────────────────────────────────────
	"Bouclier_des_landvaettir": _piece(
		"Bouclier des Landvættir", "🛡️", "main_gauche", [2, 3.5],
		"Bouclier rond de tilleul cerclé de fer, peint en quatre quartiers : un dragon, un aigle, un "
		"taureau, un géant armé d'un bâton. Les enfants du port savent nommer les quatre gardiens du "
		"pays avant de savoir compter ; les vieux touchent le bord peint avant de prendre la route.",
		rarete="peu_commun", tags=("armure_cuir",), sous_categorie="bouclier",
		restriction={"F": 15}, bonus_pa=5, bonus={"Vol": 2},
		valeur=[{"cu": 260}, {"cu": 420}]),
	"Atgeir_des_hlidarendi": _arme(
		"Atgeir des Hlíðarendi", "🔱", "peu_commun", ("main_droite", "main_gauche"), 3.2,
		("cac", "hast", "tranchant", "lourde"),
		"Longue lame à crochet montée sur une hampe de frêne, aussi bonne à trancher qu'à piquer. "
		"Les forgerons la copient sur celle du commandeur Gunnarr ; on dit que la sienne rend un son "
		"clair, la veille d'un combat. Aucune copie n'a jamais sonné.",
		portee=2, restriction={"F": 19}, bonus_degats=5, bonus_degats_dice=6, bonus_cc=1,
		deux_mains=True, valeur=[{"cu": 420}, {"cu": 640}]),
	"Mannbroddar": _piece(
		"Mannbroddar", "🥾", "pieds", 0.9,
		"Deux semelles de fer hérissées de pointes, lacées sous la botte par des sangles de cuir. "
		"Sur la glace noire des cols, ceux qui n'en portent pas avancent à quatre pattes ; ceux qui "
		"en portent les dépassent sans un regard.",
		tags=("armure_cuir",), bonus_pa=1, bonus={"Ag": 1},
		valeur=[{"cu": 90}, {"cu": 150}]),

	# ── La Flèche d'Arnarhóll (fletcher) ──────────────────────────────────────
	"Skutull": _arme(
		"Skutull", "🎣", "commun", ("main_droite", "main_gauche"), 1.8,
		("jet",),
		"Harpon court à pointe d'os de morse, qui se détache dans la plaie et reste au bout de sa "
		"ligne de tendon. Les chasseurs de phoques le lancent depuis la glace, puis tirent sans "
		"hâte.",
		portee=3, restriction={"F": 15}, bonus_degats=2, bonus_degats_dice=6, bonus_cd=2,
		valeur=[{"cu": 60}, {"cu": 110}]),

	# ── La Pierre de Soleil de l'Étang (bijouterie) ───────────────────────────
	"Aegishjalmur": _piece(
		"Talisman Ægishjálmur", "🧿", "cou", 0.1,
		"Plaque d'os gravée de huit tridents qui rayonnent d'un cercle, et passée au rouge. Le "
		"dragon Fáfnir portait ce signe entre les yeux, dit la saga, et nul n'osait le regarder en "
		"face. Les porteurs le mettent sous la chemise, contre la peau.",
		rarete="peu_commun", sous_categorie="bijou", bonus_pv=2, bonus={"Vol": 3},
		valeur=[{"cu": 180}, {"cu": 300}]),
	"Vegvisir": _piece(
		"Stave Vegvísir", "🧭", "cou", 0.1,
		"Galet plat de la grève où l'on a gravé huit branches crochues autour d'un point. Celui qui "
		"le porte, dit-on, ne se perd pas dans la tempête, même quand il ne connaît pas le chemin. "
		"Les pilotes en cousent un dans le col de leur cape.",
		rarete="peu_commun", sous_categorie="bijou", bonus_initiative=3, bonus={"Ag": 1},
		valeur=[{"cu": 160}, {"cu": 280}]),

	# ── La Laine Brute des Laveuses (tissage) ─────────────────────────────────
	"Moufles_a_deux_pouces": _piece(
		"Moufles à deux pouces", "🧤", "mains", 0.2,
		"Moufles de laine grise tricotées avec un pouce de chaque côté. Quand la paume est trempée "
		"d'avoir tiré la rame, le pêcheur les retourne et rame encore, la main au sec.",
		tags=("armure_tissu",), bonus_pa=1, bonus={"R": 1},
		valeur=[{"cu": 25}, {"cu": 50}]),

	# ── Le Trophée de Chasse de l'Esja (taxidermie) ───────────────────────────
	"Valshamr": _piece(
		"Valshamr, cape de gerfaut", "🪶", "epaules", 1.2,
		"Manteau de plumes de gerfaut cousues en écailles sur un fond de toile, le col fait d'une "
		"tête d'oiseau aux yeux de verre. On raconte que la déesse en avait un qui donnait des ailes ; "
		"celui-ci n'en donne pas, mais l'air siffle autour de qui le porte.",
		rarete="rare", tags=("armure_tissu",), bonus={"Ag": 3}, bonus_initiative=2,
		effets={"esquive": 1}, valeur=[{"cu": 380}, {"cu": 520}]),

	# ── Uniques (quête / PNJ, sans recette) ───────────────────────────────────
	"Karsnautr": _arme(
		"Kársnautr", "🗡️", "rare", ("main_droite", "main_gauche"), 1.4,
		("cac", "tranchant"),
		"Sax à lame large et dos droit, la poignée garnie d'argent noirci. Il sort d'un tertre de la "
		"lande, où son ancien maître, le vieux Kárr, l'a gardé longtemps après sa mort. La terre "
		"reste prise dans les rainures de la garde, quoi qu'on frotte.",
		portee=1, restriction={"F": 16}, bonus_degats=4, bonus_degats_dice=6, bonus_cc=3,
		bonus={"Vol": 1}, valeur=[{"cu": 1500}, {"cu": 2400}]),
	"Seidstafr": _arme(
		"Seiðstafr de la völva", "🪄", "rare", ("main_droite", "main_gauche"), 1.4,
		("cac",),
		"Bâton de bois sombre à pommeau de laiton serti de pierres, poli aux endroits où la main se "
		"pose. La völva qui le portait chantait assise sur une estrade, et les gens de la ferme se "
		"taisaient pour écouter ce que l'année leur réservait.",
		portee=1, deux_mains=True, restriction={"Vol": 25}, bonus_degats=1, bonus_degats_dice=3,
		bonus_pm=10, bonus={"Vol": 3, "Int": 2}, effets={"canalisation": 1},
		valeur=[{"cu": 1800}, {"cu": 2600}]),
	"Livre_de_saemundr": {
		"nom": "Livre de Sæmundr", "icon": "📕", "rarete": "tres_rare", "categorie": "catalyseur",
		"slots": ["main_gauche"], "poids": 1.2, "tags": [],
		"description": "Gros livre à fermoir de fer, dont un coin de la reliure est enfoncé. Sæmundr "
					   "le Sage revenait de l'École noire sur le dos d'un phoque ; en vue de la côte, il "
					   "l'a frappé à la tête avec ce livre, et le phoque a coulé. Il n'a jamais dit ce "
					   "qu'était la bête.",
		"restriction": {"Int": 25}, "bonus_pm": 5, "bonus": {"Int": 3},
		"effets": {"canalisation": 1}, "valeur": [{"cu": 2800}, {"cu": 3600}]},
	"Ecaille_de_mue_imperiale": _piece(
		"Écaille de mue impériale", "🐉", "cou", 0.3,
		"Écaille large comme une paume, d'un bronze qui vire au vert sous la lumière, percée et "
		"passée sur un lacet. La maîtresse de la Halle des Fumées la remet sans dire d'où elle vient. "
		"Elle reste tiède, même par les nuits où la mer gèle dans la baie.",
		rarete="tres_rare", bonus_pv=6, bonus={"Vol": 3, "R": 2},
		valeur=[{"cu": 4000}, {"cu": 6000}]),
}
ITEMS = {slug: retoucher(doc, "item:" + slug) for slug, doc in ITEMS.items()}

# slug produit → (catégorie, [(clé, quantité)], quantité produite, portée).
R = REYKJAVIK
RECETTES = {
	"Bouclier_des_landvaettir": ("armurerie", [("rondin", 1), ("fer", 1), ("cuir", 1)], 1, R),
	"Atgeir_des_hlidarendi":    ("armurerie", [("hampe", 1), ("fer", 2)], 1, R),
	"Mannbroddar":              ("armurerie", [("fer", 1), ("cuir", 1)], 1, R),   # Sangle_de_cuir : aucune bourrellerie à Reykjavik
	"Skutull":                  ("fletcher", [("manche", 1), ("os", 1), ("tendons", 1)], 1, R),
	"Aegishjalmur":             ("bijouterie", [("ossements", 1), ("item:pigment", 1)], 1, R),
	"Vegvisir":                 ("bijouterie", [("pierre", 1), ("item:pigment", 1)], 1, R),
	"Moufles_a_deux_pouces":    ("tissage", [("laine_tissee", 2)], 1, R),
	"Valshamr":                 ("taxidermie", [("plumes", 4), ("tendons", 1)], 1, R),
}


if __name__ == "__main__":
	socle.main(ITEMS, RECETTES, SORTIE)
