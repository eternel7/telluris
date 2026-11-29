"""Les 49 cartes terrestres du reste du monde (29/11/2026) : grilles NETTOYÉES, passages, terres voisines fermées.

Même moteur que `dev/gen_europe_orientale.py` (cette configuration lui est passée, comme le fait
`dev/gen_afrique.py`) — voir sa docstring : calage par SUPERPOSITION via les repères géographiques
de `dev/georeferencement_cartes.py`, recalage de la carte qui ne fait pas foi (toute case projetée
dans la terre de la voisine passe à 0), passages une case sur deux le long de la frontière.

  · Les six océans (docs/prompts_cartes_monde.md, O1–O6) n'ont pas de lieu : un lieu `mer` ne sert
    qu'à une traversée (modèle `lieu:manche`) et se crée avec sa route.
  · Vues d'ensemble (`continent`) et îles sans voisine terrestre (Aotearoa, Antarctique) : grille
    seule, aucun passage — comme `lieu:afrique` et `lieu:madagascar`.
  · Seule la terre de l'ANCRE est une zone de marche (`ANCRES`) : sur un archipel, les autres îles
    gardent leurs cases mais ne se rejoignent qu'en mer (traversée à venir).
  · Frontière `None` = recalage seul : la terre d'une carte voisine, peinte sur celle-ci au-delà
    d'un détroit (l'Islande sur le Groenland, la Corée sur le Japon, le Yémen sur l'Abyssinie),
    est fermée sans passage à pied.
  · Les cartes de Gemini déforment la géographie : les repères sont LOCAUX ; valider chaque paire
    par superposition avant import.

Validation : python dev/superposer_cartes.py <pose>_<fond> --import jsons/cartes_monde_a_importer.json
Usage : python dev/gen_cartes_monde_lieux.py [--dump jsons/telluris-dump-….json] [--sans-apercu]
Sortie : jsons/cartes_monde_a_importer.json (+ jsons/<slug>_grille_apercu.png)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dev import gen_europe_orientale as moteur  # noqa: E402

RACINE = moteur.RACINE
SORTIE = os.path.join(RACINE, "jsons", "cartes_monde_a_importer.json")

CARTES = {
	"anatolie": ("anatolie.webp", "Anatolie"),
	"mesopotamie": ("mesopotamie.webp", "Mésopotamie"),
	"arabie": ("arabie.webp", "Arabie"),
	"perse": ("perse.webp", "Perse"),
	"transoxiane": ("transoxiane.webp", "Transoxiane"),
	"steppe_kazakhe": ("steppe_kazakhe.webp", "Steppe kazakhe"),
	"tibet_tarim": ("tibet_tarim.webp", "Tibet et Tarim"),
	"mongolie": ("mongolie.webp", "Mongolie"),
	"siberie_occidentale": ("siberie_occidentale.webp", "Sibérie occidentale"),
	"baikal": ("baikal.webp", "Baïkal"),
	"iakoutie": ("iakoutie.webp", "Iakoutie"),
	"kamtchatka": ("kamtchatka.webp", "Kamtchatka et Tchoukotka"),
	"indus_cachemire": ("indus_cachemire.webp", "Indus et Cachemire"),
	"gange_himalaya": ("gange_himalaya.webp", "Gange et Himalaya"),
	"deccan_lanka": ("deccan_lanka.webp", "Deccan et Lanka"),
	"chine_du_nord": ("chine_du_nord.webp", "Chine du Nord"),
	"chine_du_sud": ("chine_du_sud.webp", "Chine du Sud"),
	"mandchourie_coree": ("mandchourie_coree.webp", "Mandchourie et Corée"),
	"japon": ("japon.webp", "Japon"),
	"indochine": ("indochine.webp", "Indochine"),
	"insulinde": ("insulinde.webp", "Insulinde"),
	"philippines_moluques": ("philippines_moluques.webp", "Philippines et Moluques"),
	"nouvelle_guinee_melanesie": ("nouvelle_guinee_melanesie.webp", "Nouvelle-Guinée et Mélanésie"),
	"aotearoa": ("aotearoa.webp", "Aotearoa"),
	"groenland": ("groenland.webp", "Groenland"),
	"alaska_yukon": ("alaska_yukon.webp", "Alaska et Yukon"),
	"arctique_canadien": ("arctique_canadien.webp", "Arctique canadien"),
	"baie_d_hudson_labrador": ("baie_d_hudson_labrador.webp", "Baie d'Hudson et Labrador"),
	"cote_nord_ouest": ("cote_nord_ouest.webp", "Côte Nord-Ouest"),
	"grandes_plaines": ("grandes_plaines.webp", "Grandes Plaines"),
	"grands_lacs_americains": ("grands_lacs_americains.webp", "Grands Lacs d'Amérique"),
	"appalaches_floride": ("appalaches_floride.webp", "Appalaches et Floride"),
	"californie_grand_bassin": ("californie_grand_bassin.webp", "Californie et Grand Bassin"),
	"mexique_du_nord": ("mexique_du_nord.webp", "Mexique du Nord"),
	"anahuac": ("anahuac.webp", "Anáhuac"),
	"pays_maya": ("pays_maya.webp", "Pays maya"),
	"caraibes": ("caraibes.webp", "Caraïbes"),
	"nouvelle_grenade": ("nouvelle_grenade.webp", "Nouvelle-Grenade"),
	"amazonie": ("amazonie.webp", "Amazonie"),
	"perou_andes": ("perou_andes.webp", "Pérou et Andes"),
	"bresil_atlantique": ("bresil_atlantique.webp", "Brésil atlantique"),
	"atacama_calchaqui": ("atacama_calchaqui.webp", "Atacama et Calchaquí"),
	"pampa_parana": ("pampa_parana.webp", "Pampa et Paraná"),
	"patagonie": ("patagonie.webp", "Patagonie"),
	"antarctique": ("antarctique.webp", "Antarctique"),
	"asie": ("asie.webp", "Asie"),
	"amerique_du_nord": ("amerique_du_nord.webp", "Amérique du Nord"),
	"amerique_du_sud": ("amerique_du_sud.webp", "Amérique du Sud"),
	"oceanie": ("oceanie.webp", "Océanie"),
}
SOUS_CATEGORIES = {s: "continent" for s in ("asie", "amerique_du_nord", "amerique_du_sud", "oceanie")}


def _eau(*graines, tolerance=40, parchemin=False):
	"""`parchemin` : mer peinte couleur parchemin ou gris-vert, que la croissance de
	`grilles_europe_orientale` refuse (case non « bleutée ») — reconnue ici par la seule
	proximité de couleur avec ses graines (`grille_de_monde`)."""
	return {"tolerance": tolerance, "graines": graines, "parchemin": parchemin}


# Graines posées dans chaque mer et grand lac (cases), lues sur les images quadrillées.
EAUX = {
	"anatolie": _eau((40, 5), (10, 30), (40, 38), (71, 24)),
	"mesopotamie": _eau((55, 42), (65, 4)),
	"arabie": _eau((20, 20), (45, 40), (70, 35), (58, 12)),
	"perse": _eau((32, 6), (38, 38), (60, 42)),
	"transoxiane": _eau((8, 20), (30, 13), (62, 9)),
	"steppe_kazakhe": _eau((8, 28), (27, 29), (55, 32)),
	"tibet_tarim": _eau((49, 13)),
	"mongolie": _eau((33, 8), (48, 4)),
	"siberie_occidentale": _eau((50, 5), (55, 10), (60, 4)),
	"baikal": _eau((60, 33), (18, 6)),
	"iakoutie": _eau((40, 4), (60, 6)),
	"kamtchatka": _eau((25, 30), (60, 30), (50, 20), (35, 3)),
	"indus_cachemire": _eau((12, 36)),
	"gange_himalaya": _eau((60, 38)),
	"deccan_lanka": _eau((12, 25), (65, 25), (70, 40), (30, 40)),
	"chine_du_nord": _eau((70, 14), (74, 30)),
	"chine_du_sud": _eau((70, 25), (55, 38), (40, 36)),
	"mandchourie_coree": _eau((65, 30), (35, 38), (25, 32), (75, 20), (60, 40), (30, 42), tolerance=30, parchemin=True),
	"japon": _eau((30, 15), (70, 25), (30, 40), (65, 40), (45, 10), (40, 20), (60, 30), (25, 25), (55, 38), parchemin=True),
	"indochine": _eau((10, 25), (25, 35), (40, 32), (70, 30), (60, 15)),
	"insulinde": _eau((10, 35), (40, 30), (55, 5), (70, 30), (60, 40), (40, 10), (35, 5), (70, 8), (5, 25), parchemin=True),
	"philippines_moluques": _eau((50, 35), (25, 30), (55, 15), (70, 20), (60, 12)),
	"nouvelle_guinee_melanesie": _eau((20, 26), (40, 36), (60, 28), (60, 8), (30, 8), (50, 40), (70, 15), (10, 25), parchemin=True),
	"aotearoa": _eau((20, 25), (65, 30), (40, 10), (70, 10), (55, 40)),
	"groenland": _eau((25, 22), (65, 20), (65, 40), (32, 40), (80, 40)),
	"alaska_yukon": _eau((15, 30), (45, 32), (55, 4), (18, 22)),
	"arctique_canadien": _eau((60, 25), (55, 38), (68, 22), (30, 8), (45, 12)),
	"baie_d_hudson_labrador": _eau((30, 20), (70, 25), (45, 8), (60, 38)),
	"cote_nord_ouest": _eau((15, 30), (20, 15), (30, 40), (25, 25), (35, 20), (10, 10), parchemin=True),
	"grandes_plaines": _eau((75, 12)),
	"grands_lacs_americains": _eau((25, 10), (30, 25), (40, 20), (45, 30), (55, 22), (75, 30), (70, 40)),
	"appalaches_floride": _eau((25, 38), (65, 30), (70, 15), (40, 40), (70, 30), (75, 20), (15, 35), parchemin=True),
	"californie_grand_bassin": _eau((10, 20), (15, 35), (30, 40)),
	"mexique_du_nord": _eau((10, 30), (20, 25), (77, 28)),
	"anahuac": _eau((10, 30), (70, 15), (20, 40), (75, 25)),
	"pays_maya": _eau((20, 10), (10, 38), (65, 10), (70, 25)),
	"caraibes": _eau((60, 10), (30, 30), (10, 12), (60, 30), (45, 8), (75, 5), (20, 25), (50, 35), (40, 15), tolerance=60),
	"nouvelle_grenade": _eau((15, 25), (30, 8), (75, 10), (60, 7), (20, 10), (50, 5), parchemin=True),
	"amazonie": _eau((75, 8)),
	"perou_andes": _eau((10, 25), (20, 35)),
	"bresil_atlantique": _eau((65, 15), (65, 22), (65, 30), (57, 40), (70, 28), (60, 20), (55, 30), (50, 38), tolerance=50, parchemin=True),
	"atacama_calchaqui": _eau((12, 8), (12, 20), (12, 35)),
	"pampa_parana": _eau((70, 38), (75, 30)),
	"patagonie": _eau((65, 15), (60, 25), (65, 8), (60, 32), (70, 20), (75, 25), (10, 30), (12, 10), (20, 40), (15, 22), (24, 20), (22, 30), (28, 40), (18, 8), tolerance=28, parchemin=True),
	"antarctique": _eau((25, 30), (65, 25), (40, 8), (55, 40), (15, 10)),
	"asie": _eau((55, 35), (75, 30), (35, 38), (60, 5), (65, 25), (45, 40), tolerance=35, parchemin=True),
	"amerique_du_nord": _eau((15, 30), (70, 25), (48, 34), (75, 10)),
	"amerique_du_sud": _eau((20, 25), (65, 30), (40, 2), (25, 15), (30, 40), (70, 20), parchemin=True),
	"oceanie": _eau((10, 30), (60, 10), (40, 40), (70, 30), (30, 40), (55, 25), parchemin=True),
}

# Un point de TERRE par carte, hors de la terre que lui prennent ses voisines : la zone qui le
# contient est celle où l'on marche. Cartes déjà en jeu comprises.
ANCRES = {
	"anatolie": (30, 25), "mesopotamie": (30, 30), "arabie": (45, 22), "perse": (55, 20),
	"transoxiane": (40, 22), "steppe_kazakhe": (40, 15), "tibet_tarim": (40, 28),
	"mongolie": (50, 20), "siberie_occidentale": (35, 30), "baikal": (40, 30), "iakoutie": (25, 30),
	"kamtchatka": (30, 15), "indus_cachemire": (50, 30), "gange_himalaya": (40, 25),
	"deccan_lanka": (40, 15), "chine_du_nord": (50, 30), "chine_du_sud": (40, 20),
	"mandchourie_coree": (35, 15), "japon": (45, 30), "indochine": (40, 15), "insulinde": (27, 13),
	"philippines_moluques": (42, 27), "nouvelle_guinee_melanesie": (30, 20), "aotearoa": (38, 32),
	"groenland": (45, 25), "alaska_yukon": (55, 20), "arctique_canadien": (25, 35),
	"baie_d_hudson_labrador": (50, 30), "cote_nord_ouest": (55, 20), "grandes_plaines": (40, 30),
	"grands_lacs_americains": (55, 35), "appalaches_floride": (35, 20),
	"californie_grand_bassin": (50, 20), "mexique_du_nord": (50, 25), "anahuac": (40, 30),
	"pays_maya": (40, 22), "caraibes": (30, 16), "nouvelle_grenade": (45, 25), "amazonie": (40, 35),
	"perou_andes": (40, 25), "bresil_atlantique": (35, 20), "atacama_calchaqui": (45, 25),
	"pampa_parana": (30, 30), "patagonie": (42, 20), "antarctique": (48, 22), "asie": (50, 15),
	"amerique_du_nord": (45, 25), "amerique_du_sud": (45, 15), "oceanie": (25, 25),
	# Voisines déjà en jeu.
	"levant": (72, 25), "caucase": (40, 36), "balkans": (40, 10), "basse_volga": (30, 20),
	"volga_oural": (40, 30), "grand_nord": (50, 35), "abyssinie": (25, 25), "australie": (40, 25),
	"islande": (45, 30), "egypte": (40, 30), "nubie": (40, 25),
}

TERRITOIRES = {}
CADRE_MINIMUM = {}

# Cadre PRÉVU de chaque carte neuve (lon_min, lon_max, lat_min, lat_max), tableau de
# docs/prompts_cartes_monde.md ; ouest et sud négatifs. Une carte en jeu prend l'emprise que
# donnent ses repères (`georeferencement_cartes.emprise`).
CADRES = {
	"anatolie": (26, 45, 35.5, 42.5), "mesopotamie": (38, 50, 29, 38), "arabie": (34, 60, 12, 30),
	"perse": (44, 63, 25, 40), "transoxiane": (52, 75, 35, 46), "steppe_kazakhe": (50, 85, 44, 56),
	"tibet_tarim": (75, 100, 27, 42), "mongolie": (85, 125, 40, 53),
	"siberie_occidentale": (60, 90, 52, 70), "baikal": (88, 120, 50, 72),
	"iakoutie": (115, 150, 55, 72), "kamtchatka": (135, 180, 50, 70),
	"indus_cachemire": (60, 80, 22, 37), "gange_himalaya": (77, 92, 21, 31),
	"deccan_lanka": (68, 88, 6, 23), "chine_du_nord": (103, 122, 32, 42),
	"chine_du_sud": (102, 122, 21, 33), "mandchourie_coree": (118, 135, 34, 53),
	"japon": (128, 146, 30, 46), "indochine": (92, 110, 8, 28), "insulinde": (95, 120, -10, 8),
	"philippines_moluques": (117, 135, -10, 20), "nouvelle_guinee_melanesie": (130, 170, -22, 0),
	"groenland": (-73, -11, 59, 84), "alaska_yukon": (-170, -130, 54, 72),
	"arctique_canadien": (-130, -60, 60, 80), "baie_d_hudson_labrador": (-100, -55, 48, 62),
	"cote_nord_ouest": (-135, -110, 42, 60), "grandes_plaines": (-112, -92, 32, 50),
	"grands_lacs_americains": (-95, -70, 40, 50), "appalaches_floride": (-92, -74, 24, 40),
	"californie_grand_bassin": (-125, -108, 30, 44), "mexique_du_nord": (-117, -97, 22, 32),
	"anahuac": (-106, -90, 14, 24), "pays_maya": (-95, -82, 13, 22), "caraibes": (-85, -59, 10, 27),
	"nouvelle_grenade": (-84, -60, 1, 13), "amazonie": (-75, -48, -10, 5),
	"perou_andes": (-82, -68, -18, 2), "bresil_atlantique": (-50, -34, -25, -2),
	"atacama_calchaqui": (-76, -60, -35, -18), "pampa_parana": (-64, -48, -40, -22),
	"patagonie": (-76, -60, -56, -38),
}


def _cadre(lieu, cols, rows):
	from dev import georeferencement_cartes as georef
	slug = lieu.split(":", 1)[1]
	return CADRES.get(slug) or georef.emprise(lieu, cols, rows)


def _interieur(cadre, lon, lat):
	"""Profondeur du point dans le cadre, rapportée à sa taille (négative au-dehors)."""
	lon0, lon1, lat0, lat1 = cadre
	return min((lon - lon0) / (lon1 - lon0), (lon1 - lon) / (lon1 - lon0),
		(lat - lat0) / (lat1 - lat0), (lat1 - lat) / (lat1 - lat0))


def recaler_par_cadre(voisine, foi, zone_foi, *_args, **_kwargs):
	"""`frontieres_calees.recaler` BORNÉ : Gemini peint au-delà du cadre demandé, et toute la terre
	peinte de la carte qui fait foi fermerait la voisine loin de leur frontière (l'Indus ne gardait
	que 4 % de sa terre). Une case de la voisine n'est fermée que si sa projection tombe dans la
	terre de la carte qui fait foi ET si son point (lon, lat) est plus INTÉRIEUR au cadre de
	celle-ci qu'au sien : une zone commune revient à la carte qui la couvre le mieux."""
	from dev import georeferencement_cartes as georef
	from dev.calage_cartes import projection
	cells = voisine["cells"]
	rows, cols = len(cells), len(cells[0])
	cadre_v = _cadre(voisine["_id"], cols, rows)
	cadre_f = _cadre(foi["_id"], len(foi["cells"][0]), len(foi["cells"]))
	lon0, lon1, lat0, lat1 = georef.emprise(voisine["_id"], cols, rows)
	vers = projection(voisine["_id"], foi["_id"])
	fermees = set()
	for y, rang in enumerate(cells):
		lat = lat1 - (y + 0.5) / rows * (lat1 - lat0)
		for x, v in enumerate(rang):
			if v == 0 or vers((x, y)) not in zone_foi:
				continue
			lon = lon0 + (x + 0.5) / cols * (lon1 - lon0)
			if _interieur(cadre_f, lon, lat) > _interieur(cadre_v, lon, lat):
				rang[x] = 0
				fermees.add((x, y))
	return fermees, set()


def grille_de_monde(slug, chemin_image, W, H, cfg=None):
	"""`moteur.grille_de`, garde-fou « bleutée » levé pour une mer `parchemin`."""
	from dev import grilles_europe_orientale as geo
	if not EAUX[slug].get("parchemin"):
		return _grille_de(slug, chemin_image, W, H, cfg)
	bleutee = geo.bleutee
	geo.bleutee = lambda _c: True
	try:
		return _grille_de(slug, chemin_image, W, H, cfg)
	finally:
		geo.bleutee = bleutee


_grille_de = moteur.grille_de


def main():
	from dev import frontieres_calees
	frontieres_calees.recaler = recaler_par_cadre
	moteur.grille_de = grille_de_monde
	return moteur.main(sys.modules[__name__])

# (carte qui FAIT FOI, carte RECALÉE, frontière | None = recalage seul), dans l'ordre : une carte
# déjà en jeu fait toujours foi ; une carte recalée peut ensuite faire foi.
PAIRES_CALEES = (
	# ── Proche-Orient ───────────────────────────────────────────────────────────────────
	("balkans", "anatolie", "Route du Bosphore"),
	("caucase", "anatolie", "Route de Kars"),
	("levant", "anatolie", "Portes de Cilicie"),
	("anatolie", "mesopotamie", "Route d'Édesse"),
	("levant", "mesopotamie", "Route de Palmyre"),
	("levant", "arabie", "Route de Pétra"),
	("mesopotamie", "arabie", "Route du Nefoud"),
	# La rive africaine peinte sur l'Arabie : fermée par les cartes d'Afrique en jeu.
	("egypte", "arabie", None),
	("nubie", "arabie", None),
	("abyssinie", "arabie", None),
	("mesopotamie", "perse", "Route du Zagros"),
	("caucase", "perse", "Route de Tabriz"),
	("arabie", "perse", None),
	# ── Asie centrale et Sibérie ────────────────────────────────────────────────────────
	("perse", "transoxiane", "Route du Khorassan"),
	("perse", "indus_cachemire", "Route de Kandahar"),
	("basse_volga", "steppe_kazakhe", "Gué de l'Oural"),
	("volga_oural", "steppe_kazakhe", "Route d'Orsk"),
	("transoxiane", "steppe_kazakhe", "Route du Syr-Daria"),
	("transoxiane", "tibet_tarim", "Route de Kachgar"),
	("transoxiane", "indus_cachemire", "Passe de Khyber"),
	("grand_nord", "siberie_occidentale", "Route de la Iougra"),
	("volga_oural", "siberie_occidentale", "Route de Tioumen"),
	("steppe_kazakhe", "siberie_occidentale", "Route de l'Irtych"),
	("steppe_kazakhe", "mongolie", "Porte de Dzoungarie"),
	("tibet_tarim", "mongolie", "Route de Hami"),
	("siberie_occidentale", "baikal", "Route de l'Ienisseï"),
	("mongolie", "baikal", "Route de la Selenga"),
	("baikal", "iakoutie", "Route de la Léna"),
	# ── Inde ────────────────────────────────────────────────────────────────────────────
	("tibet_tarim", "indus_cachemire", "Col du Karakoram"),
	("indus_cachemire", "gange_himalaya", "Route du Pendjab"),
	("tibet_tarim", "gange_himalaya", "Cols de l'Himalaya"),
	("indus_cachemire", "deccan_lanka", "Route du Goujarat"),
	("gange_himalaya", "deccan_lanka", "Route du Vindhya"),
	# ── Extrême-Orient ──────────────────────────────────────────────────────────────────
	("tibet_tarim", "chine_du_nord", "Corridor du Gansu"),
	("mongolie", "chine_du_nord", "Route de Kalgan"),
	("tibet_tarim", "chine_du_sud", "Route du thé"),
	("chine_du_nord", "chine_du_sud", "Route de la Huai"),
	("mongolie", "mandchourie_coree", "Route du Khingan"),
	("chine_du_nord", "mandchourie_coree", "Passe de Shanhai"),
	("mandchourie_coree", "iakoutie", "Route des Stanovoï"),
	("iakoutie", "kamtchatka", "Route de la Kolyma"),
	("mandchourie_coree", "kamtchatka", "Route de l'Amour"),
	("mandchourie_coree", "japon", None),
	# ── Asie du Sud-Est et Mélanésie ────────────────────────────────────────────────────
	("gange_himalaya", "indochine", "Route du Manipur"),
	("chine_du_sud", "indochine", "Route du Tonkin"),
	("indochine", "insulinde", "Route de Malacca"),
	("nouvelle_guinee_melanesie", "philippines_moluques", None),
	("australie", "nouvelle_guinee_melanesie", None),
	# ── Amérique du Nord ────────────────────────────────────────────────────────────────
	("islande", "groenland", None),
	("groenland", "arctique_canadien", None),
	("alaska_yukon", "arctique_canadien", "Route du Mackenzie"),
	("arctique_canadien", "baie_d_hudson_labrador", "Route du Kivalliq"),
	("alaska_yukon", "cote_nord_ouest", "Route du Chilkoot"),
	("grands_lacs_americains", "baie_d_hudson_labrador", "Route du Saguenay"),
	("cote_nord_ouest", "grandes_plaines", "Col des Rocheuses"),
	("cote_nord_ouest", "californie_grand_bassin", "Route de l'Oregon"),
	("grands_lacs_americains", "grandes_plaines", "Route du Haut-Mississippi"),
	("baie_d_hudson_labrador", "grandes_plaines", "Route de la rivière Rouge"),
	("grands_lacs_americains", "appalaches_floride", "Route de l'Ohio"),
	("appalaches_floride", "grandes_plaines", "Gué du Mississippi"),
	("californie_grand_bassin", "grandes_plaines", "Route du Wasatch"),
	("californie_grand_bassin", "mexique_du_nord", "Route de Sonora"),
	("mexique_du_nord", "grandes_plaines", "Route du Rio Grande"),
	# ── Amérique centrale et Caraïbes ───────────────────────────────────────────────────
	("anahuac", "mexique_du_nord", "Route de la Sierra Madre"),
	("anahuac", "pays_maya", "Isthme de Tehuantepec"),
	("appalaches_floride", "caraibes", None),
	("pays_maya", "caraibes", None),
	# ── Amérique du Sud ─────────────────────────────────────────────────────────────────
	("nouvelle_grenade", "pays_maya", "Route de l'Isthme"),
	("nouvelle_grenade", "caraibes", None),
	("nouvelle_grenade", "amazonie", "Route du Rio Negro"),
	("nouvelle_grenade", "perou_andes", "Route de Quito"),
	("amazonie", "perou_andes", "Route de l'Ucayali"),
	("bresil_atlantique", "amazonie", "Route du Tocantins"),
	("perou_andes", "atacama_calchaqui", "Route de l'Altiplano"),
	("pampa_parana", "bresil_atlantique", "Route de l'Iguaçu"),
	("atacama_calchaqui", "pampa_parana", "Route du Salado"),
	("atacama_calchaqui", "patagonie", "Route du Biobío"),
	("pampa_parana", "patagonie", "Gué du Río Colorado"),
)


if __name__ == "__main__":
	raise SystemExit(main())
