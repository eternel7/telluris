"""Géoréférencement des cartes de pays (pur) : repères (lon, lat) ↔ case, calage de paires.

POURQUOI : `dev/calage_cartes.py` cale deux cartes voisines par des repères lus À LA MAIN sur
les DEUX images (même lieu vu deux fois). Les cartes d'Europe du Nord et de l'Est et d'Afrique
(02/11/2026) sont trop nombreuses (une cinquantaine de frontières) et partagent peu de repères
visibles des deux côtés. Chaque carte reçoit donc SES repères géographiques réels (`REPERES` :
nom → ((lon, lat), (x, y) en cases, lus sur l'image)), et la paire se cale en passant par la
géographie.

Les cartes dessinées DÉFORMENT la géographie (la Kola de la Laponie est démesurée, Kiev est au
nord du Pripiat…) : aucun ajustement global ne tient. Le passage (lon, lat) → case est donc
LOCAL (`vers_case`) : moindres carrés pondérés par la distance aux repères (gaussienne de
`SIGMA` degrés), lon → x et lat → y séparément. Une paire (`paire`) échantillonne la zone
commune des deux cartes (ou la bande entre elles quand elles ne se recouvrent pas), projette
chaque point sur les deux grilles, et rend des repères au format de `calage_cartes.PAIRES`
(px de la carte posée, px du fond) — `calage_cartes.ajuster` en tire la similitude, et tout
le reste (`frontieres_calees`, `superposer_cartes`) fonctionne tel quel.

Repères des cartes déjà calées (France, plaine, Italie, Pannonie, Roumanie, Égypte, Afrique du
Nord) : ceux de `calage_cartes.PAIRES` (px → case), complétés.
"""

import math

CASE_PX = 16
SIGMA = 2.5
POIDS_MIN = 0.02


def _px(x, y):
	return (x / CASE_PX, y / CASE_PX)


# lieu → {nom : ((lon, lat), (x, y) en cases)}
REPERES = {
	# ── Cartes déjà en jeu ──────────────────────────────────────────────────────────────
	"lieu:france": {
		"Lutecia": ((2.35, 48.85), _px(715, 212)),
		"embouchure de la Seine": ((0.2, 49.45), _px(560, 160)),
		"pas de Calais": ((1.5, 51.0), _px(660, 20)),
		"Ardenne": ((5.5, 50.0), _px(950, 190)),
		"Lyon": ((4.83, 45.76), (57.5, 28.5)),
		"lac Léman": ((6.5, 46.45), _px(1040, 395)),
		"lac Majeur": ((8.6, 45.95), _px(1215, 415)),
		"lac de Garde": ((10.7, 45.6), _px(1370, 455)),
		"golfe de Gênes": ((8.9, 44.4), _px(1240, 545)),
		"cap Corse": ((9.4, 43.0), _px(1285, 648)),
		"coin basque": ((-1.8, 43.35), _px(405, 628)),
		"cap de Creus": ((3.3, 42.3), _px(792, 700)),
		"Strasbourg": ((7.75, 48.58), (72, 12)),
	},
	"lieu:plaine_europeenne": {
		"embouchure de la Seine": ((0.2, 49.45), _px(148, 597)),
		"Lutecia": ((2.35, 48.85), _px(258, 705)),
		"pas de Calais": ((1.5, 51.0), _px(215, 550)),
		"Ardenne": ((5.5, 50.0), _px(500, 620)),
		"Amsterdam": ((4.9, 52.37), (27, 23)),
		"Hambourg": ((10.0, 53.55), (51, 20)),
		"Copenhague": ((12.57, 55.68), (58, 9)),
		"Berlin": ((13.4, 52.52), (63, 24)),
		"Stettin": ((14.55, 53.43), (69, 17)),
		"Skagen": ((10.6, 57.7), (47, 2)),
	},
	"lieu:espagne": {
		"coin basque": ((-1.8, 43.35), _px(845, 95)),
		"cap de Creus": ((3.3, 42.3), _px(1175, 180)),
		"golfe du Lion": ((3.0, 43.2), _px(1180, 105)),
		"Barcelone": ((2.17, 41.4), (65, 15)),
		"Tolède": ((-4.0, 39.86), (41, 26)),
		"Lisbonne": ((-9.1, 38.7), (16, 31)),
		"cap Saint-Vincent": ((-9.0, 37.0), (18, 40)),
		"cap de Gata": ((-2.2, 36.7), (49, 41)),
		"Gibraltar": ((-5.6, 36.0), (35, 45)),
		"Majorque": ((2.9, 39.6), (72, 27)),
	},
	"lieu:italie": {
		"Venise": ((12.33, 45.44), _px(735, 180)),
		"pointe de l'Istrie": ((13.85, 44.87), _px(858, 222)),
		"lac Balaton": ((17.7, 46.8), _px(1062, 112)),
		"bouches de Kotor": ((18.77, 42.42), _px(1082, 393)),
		"lac Léman": ((6.5, 46.45), _px(277, 95)),
		"lac Majeur": ((8.6, 45.95), _px(432, 180)),
		"lac de Garde": ((10.7, 45.6), _px(621, 168)),
		"golfe de Gênes": ((8.9, 44.4), _px(487, 262)),
		"cap Corse": ((9.4, 43.0), _px(527, 353)),
		"Rome": ((12.5, 41.9), (48, 26)),
		"Naples": ((14.25, 40.85), (55, 31)),
		"Otrante": ((18.5, 40.1), (75, 32)),
		"Marsala": ((12.4, 37.8), (46, 42)),
		"Sardaigne sud": ((9.0, 39.0), (30, 37)),
		"cap Bon": ((11.05, 37.1), (36, 47)),
	},
	"lieu:pannonie": {
		"Venise": ((12.33, 45.44), _px(235, 405)),
		"pointe de l'Istrie": ((13.85, 44.87), _px(358, 487)),
		"lac Balaton": ((17.7, 46.8), _px(660, 285)),
		"bouches de Kotor": ((18.77, 42.42), _px(785, 742)),
		"Portes de Fer": ((22.65, 44.63), _px(1075, 565)),
		"confluent de l'Olt": ((24.8, 43.73), _px(1190, 575)),
		"défilé de Turnu Roșu": ((24.3, 45.6), _px(1185, 415)),
		"Budapest": ((19.05, 47.5), (48, 15)),
		"Vienne": ((16.37, 48.2), (36, 11)),
	},
	"lieu:roumanie": {
		"Portes de Fer": ((22.65, 44.63), _px(410, 615)),
		"confluent de l'Olt": ((24.8, 43.73), _px(615, 700)),
		"défilé de Turnu Roșu": ((24.3, 45.6), _px(605, 430)),
		"Bucarest": ((26.1, 44.43), (51, 36)),
		"delta du Danube": ((29.5, 45.2), (80, 30)),
		"Cluj": ((23.6, 46.77), (33, 15)),
		"Suceava": ((26.25, 47.65), (62, 13)),
	},
	"lieu:egypte": {
		"Le Caire": ((31.24, 30.05), _px(800, 265)),
		"Siwa": ((25.5, 29.2), _px(205, 330)),
		"Nil à Louxor": ((32.64, 25.7), _px(988, 645)),
		"Port-Saïd": ((32.3, 31.26), _px(955, 150)),
		"tête du golfe de Suez": ((32.55, 29.95), _px(978, 268)),
	},
	"lieu:afrique_du_nord": {
		"Le Caire": ((31.24, 30.05), _px(1180, 265)),
		"Siwa": ((25.5, 29.2), _px(948, 315)),
		"Nil à Louxor": ((32.64, 25.7), _px(1225, 429)),
		"Abou Simbel": ((31.6, 22.34), (76, 32)),
		"Gibraltar": ((-5.6, 36.0), (19, 5)),
		"Hoggar": ((5.5, 23.3), (37, 28)),
		"Tibesti": ((18.5, 21.0), (53, 30)),
		"lac Tchad": ((14.0, 13.0), (49, 45)),
		"Cap-Vert": ((-17.4, 14.7), (2, 41)),
		"golfe de Syrte": ((18.5, 30.5), (52, 13)),
		"Tombouctou": ((-3.0, 16.8), (27, 42)),
	},
	# ── Europe du Nord et de l'Est ──────────────────────────────────────────────────────
	"lieu:scandinavie_meridionale": {
		"Trondheim": ((10.4, 63.4), (31, 4)),
		"Bergen": ((5.3, 60.4), (17, 19)),
		"Lindesnes": ((7.05, 58.0), (25, 29)),
		"Oslo": ((10.75, 59.9), (37, 22)),
		"Skagen": ((10.6, 57.7), (34, 33)),
		"Vänern": ((13.2, 58.9), (41, 26)),
		"Vättern": ((14.5, 58.3), (47, 30)),
		"Stockholm": ((18.07, 59.33), (57, 23)),
		"Gotland": ((18.5, 57.5), (59, 32)),
		"Åland": ((20.0, 60.2), (60, 22)),
		"Turku": ((22.3, 60.45), (66, 20)),
		"Vaasa": ((21.6, 63.1), (68, 4)),
		"Gävle": ((17.1, 60.7), (53, 15)),
		"Scanie": ((13.0, 55.4), (46, 42)),
	},
	"lieu:laponie": {
		"Lofoten": ((12.9, 67.9), (9, 20)),
		"Narvik": ((17.4, 68.4), (21, 23)),
		"Tromsø": ((18.9, 69.6), (24, 14)),
		"cap Nord": ((25.8, 71.1), (46, 10)),
		"Varanger": ((30.0, 69.7), (56, 15)),
		"Mourmansk": ((33.1, 69.0), (59, 18)),
		"Kola est": ((41.0, 67.2), (84, 22)),
		"Kandalaksha": ((32.4, 67.15), (61, 30)),
		"Belomorsk": ((34.8, 64.5), (70, 36)),
		"Tornio": ((24.2, 65.85), (34, 35)),
		"Luleå": ((22.1, 65.6), (29, 38)),
		"Oulu": ((25.5, 65.0), (37, 41)),
	},
	"lieu:germanie_du_sud": {
		"Francfort": ((8.68, 50.11), (20, 11)),
		"Strasbourg": ((7.75, 48.58), (11, 27)),
		"Bâle": ((7.59, 47.56), (10, 36)),
		"lac de Constance": ((9.4, 47.65), (25, 38)),
		"Munich": ((11.58, 48.14), (41, 32)),
		"Ratisbonne": ((12.1, 49.0), (45, 23)),
		"Passau": ((13.46, 48.57), (56, 29)),
		"Prague": ((14.42, 50.08), (64, 13)),
		"Vienne": ((16.37, 48.2), (77, 32)),
	},
	"lieu:baltique_orientale": {
		"Tallinn": ((24.75, 59.44), (40, 9)),
		"Riga": ((24.1, 56.95), (36, 23)),
		"Saaremaa": ((22.5, 58.4), (23, 12)),
		"Klaipėda": ((21.1, 55.7), (22, 31)),
		"baie de Gdańsk": ((18.8, 54.5), (10, 34)),
		"lacs de Mazurie": ((21.7, 53.8), (18, 41)),
		"Kaunas": ((23.9, 54.9), (37, 34)),
		"Vilnius": ((25.3, 54.7), (49, 37)),
		"lac Peïpous": ((27.5, 58.7), (54, 16)),
		"Novgorod": ((31.3, 58.5), (69, 20)),
		"lac Ilmen": ((31.3, 58.3), (71, 23)),
		"lac Ladoga": ((31.5, 61.0), (73, 6)),
		"fond du golfe de Finlande": ((30.3, 59.9), (60, 7)),
	},
	"lieu:pologne_ruthenie": {
		"Gdańsk": ((18.65, 54.35), (22, 7)),
		"Toruń": ((18.6, 53.0), (19, 14)),
		"lacs de Mazurie": ((21.7, 53.8), (31, 9)),
		"Varsovie": ((21.0, 52.2), (31, 19)),
		"Cracovie": ((19.94, 50.06), (25, 30)),
		"Wrocław": ((17.03, 51.1), (8, 22)),
		"Białowieża": ((23.8, 52.7), (48, 7)),
		"Pripiat": ((27.0, 52.0), (55, 25)),
		"Kiev": ((30.5, 50.45), (74, 20)),
		"Lviv": ((24.0, 49.8), (45, 42)),
		"Dniepr aval": ((32.0, 49.0), (80, 32)),
	},
	"lieu:balkans": {
		"Otrante": ((18.5, 40.1), (5, 16)),
		"Corfou": ((19.9, 39.6), (16, 21)),
		"Olympe": ((22.35, 40.1), (33, 18)),
		"golfe de Thessalonique": ((22.9, 40.6), (37, 15)),
		"Athènes": ((23.7, 38.0), (44, 27)),
		"cap Matapan": ((22.5, 36.4), (38, 36)),
		"Crète": ((24.9, 35.2), (55, 41)),
		"Dardanelles": ((26.4, 40.2), (60, 16)),
		"Constantinople": ((28.98, 41.0), (73, 10)),
		"Rhodes": ((28.0, 36.2), (77, 35)),
		"Danube": ((25.0, 43.8), (45, 5)),
	},
	"lieu:steppe_pontique": {
		"delta du Danube": ((29.6, 45.2), (14, 35)),
		"estuaire du Dniestr": ((30.3, 46.1), (20, 30)),
		"Odessa": ((30.7, 46.5), (22, 29)),
		"estuaire du Dniepr": ((32.6, 46.6), (36, 26)),
		"Perekop": ((33.7, 46.15), (40, 29)),
		"Sébastopol": ((33.5, 44.6), (40, 38)),
		"rapides du Dniepr": ((35.1, 47.9), (47, 17)),
		"détroit de Kertch": ((36.5, 45.3), (56, 35)),
		"mer d'Azov": ((36.5, 46.0), (60, 31)),
		"embouchure du Don": ((39.4, 47.2), (71, 27)),
	},
	"lieu:moscovie": {
		"Smolensk": ((32.0, 54.8), (14, 31)),
		"collines du Valdaï": ((33.0, 57.0), (19, 13)),
		"Tver": ((35.9, 56.9), (33, 20)),
		"Moscou": ((37.6, 55.75), (39, 23)),
		"Kalouga": ((36.3, 54.5), (35, 35)),
		"Vladimir": ((40.4, 56.1), (50, 33)),
		"Nijni Novgorod": ((44.0, 56.3), (78, 21)),
	},
	"lieu:grand_nord": {
		"Kola est": ((41.0, 67.2), (22, 16)),
		"mer Blanche": ((37.0, 65.5), (13, 27)),
		"Arkhangelsk": ((40.5, 64.55), (22, 30)),
		"cap Kanin": ((43.3, 68.6), (33, 14)),
		"delta de la Petchora": ((54.0, 68.2), (51, 19)),
		"Nouvelle-Zemble": ((54.0, 70.8), (57, 7)),
		"Oural polaire": ((60.0, 65.5), (70, 35)),
		"Petchora amont": ((56.5, 65.0), (54, 33)),
	},
	"lieu:volga_oural": {
		"Vyatka": ((49.7, 58.6), (19, 9)),
		"Kazan": ((49.1, 55.8), (21, 25)),
		"Perm": ((56.25, 58.0), (49, 19)),
		"Iekaterinbourg": ((60.6, 56.8), (64, 31)),
		"Samara": ((50.1, 53.2), (14, 37)),
	},
	"lieu:basse_volga": {
		"Saratov": ((46.0, 51.5), (37, 5)),
		"Volgograd": ((44.5, 48.7), (31, 14)),
		"Astrakhan": ((48.0, 46.35), (52, 30)),
		"Ouralsk": ((51.4, 51.2), (70, 7)),
		"embouchure de l'Oural": ((51.9, 47.1), (76, 28)),
		"Don": ((42.0, 49.0), (9, 19)),
	},
	"lieu:caucase": {
		"Novorossiisk": ((37.8, 44.7), (14, 9)),
		"Stavropol": ((42.0, 45.05), (34, 8)),
		"Elbrouz": ((42.45, 43.35), (42, 17)),
		"Koutaïssi": ((42.7, 42.25), (40, 26)),
		"Batoumi": ((41.6, 41.65), (31, 31)),
		"Tbilissi": ((44.8, 41.7), (50, 31)),
		"lac Sevan": ((45.0, 40.4), (54, 41)),
		"Makhatchkala": ((47.5, 43.0), (63, 22)),
		"Derbent": ((48.3, 42.05), (68, 28)),
		"Bakou": ((49.9, 40.4), (77, 35)),
	},
	# ── Afrique ─────────────────────────────────────────────────────────────────────────
	"lieu:maroc": {
		"Gibraltar": ((-5.6, 36.0), (45, 9)),
		"Teide": ((-16.6, 28.3), (19, 13)),
		"Rabat": ((-6.8, 34.0), (34, 20)),
		"Toubkal": ((-7.9, 31.06), (45, 27)),
		"Oran": ((-0.64, 35.7), (59, 15)),
		"Tarfaya": ((-12.9, 27.9), (25, 40)),
	},
	"lieu:ifriqiya": {
		"Sardaigne sud": ((9.0, 39.0), (8, 4)),
		"Marsala": ((12.4, 37.8), (49, 9)),
		"Malte": ((14.4, 35.9), (56, 14)),
		"cap Bon": ((11.05, 37.1), (45, 13)),
		"Carthage": ((10.3, 36.85), (43, 17)),
		"golfe de Gabès": ((10.1, 34.0), (40, 23)),
		"chott el-Djerid": ((8.4, 33.7), (28, 24)),
		"Tripoli": ((13.2, 32.9), (57, 27)),
		"fond du golfe de Syrte": ((18.5, 30.4), (77, 31)),
	},
	"lieu:senegambie": {
		"îles du Cap-Vert": ((-24.0, 15.5), (10, 20)),
		"Saint-Louis": ((-16.5, 16.0), (24, 15)),
		"Cap-Vert": ((-17.4, 14.7), (19, 23)),
		"embouchure de la Gambie": ((-16.6, 13.5), (21, 30)),
		"Fouta-Djalon": ((-12.0, 11.0), (35, 37)),
		"Ségou": ((-6.3, 13.45), (49, 29)),
		"Djenné": ((-4.55, 13.9), (55, 31)),
		"delta intérieur": ((-4.0, 15.0), (62, 22)),
		"Tombouctou": ((-3.0, 16.77), (66, 11)),
	},
	"lieu:cote_de_guinee": {
		"Sierra Leone": ((-13.2, 8.5), (5, 22)),
		"cap des Palmes": ((-7.7, 4.4), (24, 33)),
		"Ashanti": ((-1.6, 6.69), (44, 21)),
		"embouchure de la Volta": ((0.6, 5.8), (50, 30)),
		"Bénin": ((5.6, 6.34), (63, 20)),
		"delta du Niger": ((6.2, 4.6), (73, 32)),
	},
	"lieu:lac_tchad": {
		"lac Tchad": ((14.0, 13.0), (40, 9)),
		"N'Djamena": ((15.0, 12.1), (38, 13)),
		"Garoua": ((13.4, 9.3), (16, 25)),
		"mont Cameroun": ((9.2, 4.2), (30, 30)),
		"Douala": ((9.7, 4.05), (26, 35)),
		"Bangui": ((18.6, 4.4), (61, 34)),
	},
	"lieu:nubie": {
		"deuxième cataracte": ((31.3, 21.8), (45, 11)),
		"Méroé": ((33.75, 16.9), (58, 17)),
		"Khartoum": ((32.55, 15.6), (52, 23)),
		"Souakin": ((37.3, 19.1), (77, 22)),
		"Djebel Marra": ((24.3, 13.0), (17, 30)),
		"Sudd": ((30.5, 7.5), (45, 38)),
		"lac Tana": ((37.3, 12.0), (68, 35)),
	},
	"lieu:abyssinie": {
		"lac Tana": ((37.3, 12.0), (29, 17)),
		"Aksoum": ((38.7, 14.1), (31, 13)),
		"Adulis": ((39.6, 15.6), (44, 7)),
		"Erta Ale": ((40.7, 13.6), (57, 17)),
		"Bab-el-Mandeb": ((43.4, 12.6), (60, 12)),
		"Djibouti": ((43.1, 11.6), (63, 15)),
		"cap Guardafui": ((51.3, 11.8), (80, 15)),
		"lacs du Rift": ((38.8, 8.0), (38, 36)),
		"chutes du Nil Bleu": ((37.6, 11.5), (29, 27)),
	},
	"lieu:bassin_du_congo": {
		"Libreville": ((9.45, 0.4), (5, 12)),
		"pool Malebo": ((15.3, -4.3), (28, 32)),
		"Kisangani": ((25.2, 0.5), (59, 18)),
		"Ruwenzori": ((29.9, 0.4), (73, 25)),
		"lac Albert": ((31.0, 1.7), (78, 16)),
		"Tanganyika nord": ((29.5, -4.0), (82, 40)),
		"embouchure du Congo": ((12.3, -6.0), (16, 38)),
	},
	"lieu:grands_lacs": {
		"lac Victoria": ((33.0, -1.0), (35, 10)),
		"lac Tanganyika": ((29.5, -6.0), (19, 25)),
		"Kilimandjaro": ((37.35, -3.07), (43, 28)),
		"Lamu": ((40.9, -2.27), (72, 7)),
		"Mombasa": ((39.66, -4.05), (60, 24)),
		"Zanzibar": ((39.2, -6.1), (61, 30)),
		"Kilwa": ((39.5, -8.9), (60, 42)),
		"lac Malawi": ((34.5, -11.0), (39, 43)),
	},
	"lieu:angola": {
		"embouchure du Congo": ((12.3, -6.0), (19, 9)),
		"Luanda": ((13.2, -8.8), (20, 21)),
		"Benguela": ((13.4, -12.6), (16, 30)),
		"Namibe": ((12.15, -15.2), (15, 41)),
		"haut Zambèze": ((22.5, -14.0), (45, 42)),
		"Katanga": ((27.5, -11.6), (77, 28)),
		"lac Moero": ((28.7, -9.0), (80, 13)),
	},
	"lieu:zambeze": {
		"delta de l'Okavango": ((22.5, -19.3), (5, 20)),
		"chutes Victoria": ((25.85, -17.92), (15, 23)),
		"Grand Zimbabwe": ((30.93, -20.27), (40, 25)),
		"lac Malawi": ((34.5, -11.5), (57, 4)),
		"Tete": ((33.6, -16.15), (49, 8)),
		"delta du Zambèze": ((36.3, -18.8), (68, 20)),
		"Sofala": ((34.75, -20.15), (65, 28)),
		"Limpopo": ((31.0, -22.5), (40, 43)),
	},
	"lieu:namib_kalahari": {
		"embouchure du Cunene": ((11.8, -17.25), (16, 4)),
		"Walvis Bay": ((14.5, -22.95), (25, 21)),
		"canyon de la Fish": ((17.6, -27.6), (39, 30)),
		"embouchure de l'Orange": ((16.45, -28.6), (33, 43)),
		"delta de l'Okavango": ((22.5, -19.3), (57, 10)),
		"pan de Makgadikgadi": ((25.5, -20.7), (69, 17)),
	},
	"lieu:le_cap": {
		"embouchure de l'Orange": ((16.45, -28.6), (9, 5)),
		"montagne de la Table": ((18.4, -33.9), (19, 32)),
		"cap de Bonne-Espérance": ((18.5, -34.35), (19, 37)),
		"cap des Aiguilles": ((20.0, -34.8), (27, 37)),
		"Port Elizabeth": ((25.6, -33.96), (54, 35)),
		"Drakensberg": ((29.3, -29.5), (65, 12)),
		"Durban": ((31.0, -29.85), (76, 17)),
	},
	"lieu:madagascar": {
		"Beira": ((34.8, -19.8), (8, 26)),
		"Comores": ((43.3, -11.7), (24, 4)),
		"cap d'Ambre": ((49.3, -12.0), (52, 3)),
		"Antananarivo": ((47.5, -18.9), (44, 21)),
		"cap Sainte-Marie": ((45.15, -25.6), (40, 44)),
		"La Réunion": ((55.5, -21.1), (66, 29)),
		"Maurice": ((57.5, -20.25), (73, 29)),
	},
	# ── Reste du monde (29/11/2026, `dev/gen_cartes_monde_lieux.py`) ─────────────────────
	# Cartes déjà en jeu qui bordent les neuves (Levant, Australie, Islande) : repères lus sur
	# leur image. Les cartes neuves n'ont ni cité ni nom peint fiable : fleuves, lacs, caps,
	# golfes, sommets — la géographie de Gemini est approximative, d'où l'ajustement LOCAL.
	"lieu:levant": {
		"Péluse": ((32.5, 31.0), (6, 17)),
		"Suez": ((32.55, 29.97), (5, 24)),
		"Ras Mohammed": ((34.25, 27.73), (22, 44)),
		"Aqaba": ((35.0, 29.5), (37, 30)),
		"mer Morte nord": ((35.55, 31.75), (49, 18)),
		"mer Morte sud": ((35.4, 31.05), (36, 26)),
		"Pétra": ((35.44, 30.33), (48, 31)),
		"Jourdain": ((35.6, 32.8), (53, 4)),
	},
	"lieu:australie": {
		"cap York": ((142.5, -10.7), (51, 8)),
		"Darwin": ((130.8, -12.5), (33, 12)),
		"cap Nord-Ouest": ((113.7, -21.8), (16, 21)),
		"Perth": ((115.9, -31.95), (18, 34)),
		"golfe de Carpentarie": ((140.8, -17.5), (48, 15)),
		"Adélaïde": ((138.6, -34.9), (45, 37)),
		"Melbourne": ((145.0, -37.8), (53, 41)),
		"Sydney": ((151.2, -33.9), (63, 36)),
		"Brisbane": ((153.0, -27.5), (65, 28)),
		"Tasmanie": ((146.5, -42.0), (55, 46)),
	},
	"lieu:islande": {
		"Reykjavik": ((-21.9, 64.15), (29, 34)),
		"Snæfellsnes": ((-23.9, 64.8), (20, 28)),
		"fjords de l'Ouest": ((-24.5, 66.0), (18, 20)),
		"Langanes": ((-14.6, 66.3), (59, 16)),
		"Dalatangi": ((-13.5, 65.3), (65, 24)),
		"Vík": ((-19.0, 63.4), (45, 42)),
		"Reykjanes": ((-22.7, 63.8), (25, 38)),
		"côte du Groenland": ((-37.0, 65.6), (8, 10)),
	},
	"lieu:anatolie": {
		"Bosphore": ((29.0, 41.1), (19, 11)),
		"Smyrne": ((27.1, 38.4), (12, 26)),
		"Sinope": ((35.1, 42.0), (44, 8)),
		"Trébizonde": ((39.7, 41.0), (59, 13)),
		"lac Tuz": ((33.4, 38.8), (37, 19)),
		"lac de Van": ((42.9, 38.6), (71, 24)),
		"Ararat": ((44.3, 39.7), (76, 21)),
		"golfe d'Alexandrette": ((36.0, 36.7), (48, 33)),
		"Chypre": ((33.2, 35.1), (38, 42)),
	},
	"lieu:mesopotamie": {
		"lac d'Ourmia": ((45.5, 37.7), (44, 3)),
		"Mossoul": ((43.1, 36.3), (33, 9)),
		"Bagdad": ((44.4, 33.3), (38, 22)),
		"marais": ((47.0, 30.9), (47, 30)),
		"Chatt-el-Arab": ((48.5, 29.9), (50, 37)),
		"Koweït": ((48.0, 29.3), (44, 40)),
		"désert de Syrie": ((39.5, 33.5), (18, 23)),
	},
	"lieu:arabie": {
		"fond de la mer Rouge": ((34.0, 28.5), (13, 7)),
		"Djeddah": ((39.2, 21.5), (25, 23)),
		"Bab-el-Mandeb": ((43.4, 12.6), (34, 39)),
		"Aden": ((45.0, 12.8), (40, 37)),
		"Socotra": ((53.8, 12.5), (61, 40)),
		"Ras al-Hadd": ((59.8, 22.5), (73, 21)),
		"détroit d'Ormuz": ((56.3, 26.5), (66, 15)),
		"Qatar": ((51.2, 25.3), (53, 16)),
		"fond du Golfe": ((48.0, 29.5), (49, 7)),
	},
	"lieu:perse": {
		"lac d'Ourmia": ((45.5, 37.7), (13, 8)),
		"Gilan": ((49.5, 37.4), (24, 8)),
		"Gorgan": ((53.9, 36.9), (42, 9)),
		"Damavand": ((52.1, 35.95), (51, 6)),
		"Chatt-el-Arab": ((48.5, 30.0), (24, 30)),
		"Qatar": ((51.2, 25.4), (32, 42)),
		"Musandam": ((56.3, 26.4), (48, 39)),
		"lac Hamoun": ((61.3, 31.0), (66, 27)),
	},
	"lieu:transoxiane": {
		"Kara-Bogaz": ((53.3, 41.3), (15, 12)),
		"Caspienne sud-est": ((54.0, 37.3), (13, 31)),
		"mer d'Aral": ((59.5, 45.0), (31, 13)),
		"delta de l'Amou-Daria": ((59.5, 43.5), (30, 17)),
		"delta du Syr-Daria": ((61.0, 46.0), (35, 11)),
		"vallée de Ferghana": ((71.5, 40.8), (63, 18)),
		"Kaboul": ((69.2, 34.5), (55, 40)),
	},
	"lieu:steppe_kazakhe": {
		"embouchure de l'Oural": ((51.9, 47.1), (10, 21)),
		"Orsk": ((58.6, 51.2), (14, 8)),
		"mer d'Aral": ((60.0, 45.5), (27, 29)),
		"delta du Syr-Daria": ((61.0, 46.0), (29, 27)),
		"lac Balkhach": ((75.0, 46.5), (56, 33)),
		"Almaty": ((76.9, 43.2), (60, 40)),
		"Altaï": ((85.0, 50.0), (78, 20)),
	},
	"lieu:tibet_tarim": {
		"Kachgar": ((76.0, 39.5), (20, 13)),
		"Pamir": ((73.5, 38.5), (11, 19)),
		"col du Karakoram": ((77.8, 35.5), (17, 22)),
		"lac Pangong": ((78.7, 33.7), (24, 26)),
		"Lop Nor": ((90.3, 40.3), (49, 13)),
		"Nam Tso": ((90.6, 30.7), (37, 32)),
		"Qinghai": ((100.2, 36.9), (61, 20)),
	},
	"lieu:mongolie": {
		"Uvs Nuur": ((92.8, 50.3), (16, 10)),
		"Khövsgöl": ((100.5, 51.0), (33, 8)),
		"Baïkal sud": ((104.5, 51.7), (47, 5)),
		"lac Orog": ((100.6, 45.1), (31, 24)),
		"Gobi": ((104.0, 43.0), (37, 29)),
		"Hulun Nur": ((117.4, 49.0), (74, 13)),
		"Grand Khingan": ((120.5, 46.0), (78, 24)),
	},
	"lieu:siberie_occidentale": {
		"Yamal": ((69.0, 70.0), (46, 8)),
		"golfe de l'Ob": ((72.5, 66.5), (55, 15)),
		"golfe de l'Ienisseï": ((82.0, 70.0), (62, 12)),
		"Oural du Nord": ((59.5, 64.0), (11, 18)),
		"Oural moyen": ((60.0, 56.0), (14, 38)),
		"Ienisseï amont": ((89.0, 57.5), (74, 40)),
	},
	"lieu:baikal": {
		"Ienisseï": ((88.5, 62.0), (12, 27)),
		"Putorana": ((94.0, 68.5), (50, 11)),
		"Toungouska": ((101.9, 60.9), (37, 22)),
		"Kirensk": ((108.1, 57.8), (64, 21)),
		"Baïkal nord": ((109.4, 55.7), (64, 27)),
		"Baïkal sud": ((104.0, 51.7), (53, 38)),
		"monts Saïan": ((95.0, 52.5), (36, 42)),
	},
	"lieu:iakoutie": {
		"delta de la Léna": ((126.0, 72.0), (44, 10)),
		"Léna amont": ((117.0, 59.0), (10, 27)),
		"Iakoutsk": ((129.7, 62.0), (35, 30)),
		"Verkhoïansk": ((133.4, 67.5), (76, 15)),
		"Tcherski": ((145.0, 65.0), (76, 30)),
		"monts Stanovoï": ((127.0, 55.5), (42, 43)),
	},
	"lieu:kamtchatka": {
		"Magadan": ((150.8, 59.6), (24, 20)),
		"Sakhaline nord": ((142.7, 54.3), (15, 26)),
		"Klioutchevskoï": ((160.6, 56.1), (40, 27)),
		"Petropavlovsk": ((158.6, 53.0), (43, 31)),
		"cap Lopatka": ((156.7, 50.9), (35, 36)),
		"golfe d'Anadyr": ((177.0, 64.5), (62, 12)),
		"cap Dejnev": ((169.7, 66.1), (73, 7)),
	},
	"lieu:indus_cachemire": {
		"Hindou Kouch": ((70.0, 36.0), (31, 6)),
		"Karakoram": ((76.0, 35.8), (57, 5)),
		"lac Dal": ((74.8, 34.1), (42, 13)),
		"Lahore": ((74.3, 31.5), (44, 21)),
		"Panjnad": ((71.0, 29.4), (34, 24)),
		"delta de l'Indus": ((67.5, 24.0), (28, 34)),
		"Rann de Kutch": ((70.0, 23.8), (35, 35)),
		"golfe de Kutch": ((70.0, 22.5), (37, 40)),
		"Haridwar": ((78.2, 29.9), (70, 25)),
	},
	"lieu:gange_himalaya": {
		"Delhi": ((77.2, 28.6), (18, 19)),
		"Gangotri": ((78.9, 30.9), (31, 16)),
		"Prayagraj": ((81.85, 25.45), (32, 26)),
		"Kosi": ((87.0, 26.5), (52, 21)),
		"Guwahati": ((91.7, 26.2), (73, 19)),
		"Chota Nagpur": ((85.0, 23.5), (39, 36)),
		"bouches de l'Hooghly": ((87.5, 21.6), (55, 36)),
		"Sundarbans": ((89.0, 21.9), (64, 35)),
	},
	"lieu:deccan_lanka": {
		"Kathiawar": ((69.0, 21.0), (19, 6)),
		"Bombay": ((72.8, 19.0), (26, 10)),
		"Goa": ((73.8, 15.5), (29, 22)),
		"cap Comorin": ((77.5, 8.1), (40, 39)),
		"Jaffna": ((80.0, 9.7), (48, 34)),
		"Lanka": ((80.7, 7.8), (51, 38)),
		"Madras": ((80.3, 13.1), (47, 23)),
		"delta de la Godavari": ((82.3, 16.6), (53, 17)),
		"Puri": ((85.8, 19.8), (64, 11)),
	},
	"lieu:chine_du_nord": {
		"Lanzhou": ((103.8, 36.05), (24, 25)),
		"boucle de l'Ordos": ((110.0, 40.6), (38, 12)),
		"chutes de Hukou": ((110.4, 36.1), (42, 27)),
		"Qinling": ((108.0, 33.8), (35, 40)),
		"Pékin": ((116.4, 39.9), (59, 20)),
		"golfe de Bohai": ((119.5, 39.0), (65, 15)),
		"pointe du Shandong": ((122.4, 37.4), (69, 23)),
	},
	"lieu:chine_du_sud": {
		"Chengdu": ((104.1, 30.7), (25, 14)),
		"Kunming": ((102.7, 25.0), (25, 26)),
		"Guilin": ((110.3, 25.3), (37, 24)),
		"Shanghai": ((121.5, 31.2), (65, 12)),
		"rivière des Perles": ((113.6, 22.6), (52, 32)),
		"Leizhou": ((110.1, 20.9), (44, 35)),
		"Hainan": ((109.7, 19.2), (44, 39)),
	},
	"lieu:mandchourie_coree": {
		"lac Khanka": ((132.4, 45.0), (58, 16)),
		"Vladivostok": ((131.9, 43.1), (52, 23)),
		"Paektu": ((128.1, 42.0), (43, 24)),
		"Séoul": ((127.0, 37.5), (42, 36)),
		"Pusan": ((129.0, 35.1), (49, 39)),
		"pointe du Liaodong": ((121.6, 38.9), (29, 30)),
		"Shanhaiguan": ((119.8, 40.0), (20, 29)),
		"pointe du Shandong": ((122.4, 37.4), (24, 35)),
	},
	"lieu:japon": {
		"Pusan": ((129.0, 35.1), (13, 25)),
		"Shimonoseki": ((130.9, 33.95), (21, 30)),
		"cap Sata": ((130.7, 31.0), (20, 40)),
		"lac Biwa": ((136.1, 35.2), (38, 29)),
		"baie d'Edo": ((139.8, 35.6), (51, 31)),
		"détroit de Tsugaru": ((140.7, 41.3), (54, 14)),
		"cap Erimo": ((143.2, 41.9), (62, 13)),
		"cap Sōya": ((141.9, 45.5), (58, 4)),
	},
	"lieu:indochine": {
		"delta de l'Irrawaddy": ((95.3, 15.9), (22, 21)),
		"isthme de Kra": ((99.0, 10.0), (30, 34)),
		"Bangkok": ((100.5, 13.7), (36, 26)),
		"Tonlé Sap": ((104.0, 12.8), (42, 24)),
		"Cà Mau": ((105.0, 8.7), (49, 37)),
		"Hué": ((107.6, 16.5), (56, 22)),
		"baie d'Along": ((107.1, 20.9), (56, 13)),
	},
	"lieu:insulinde": {
		"Aceh": ((95.3, 5.5), (9, 8)),
		"lac Toba": ((98.9, 2.6), (22, 21)),
		"Singapour": ((103.8, 1.3), (28, 16)),
		"détroit de la Sonde": ((105.8, -5.9), (31, 34)),
		"Jakarta": ((106.8, -6.2), (34, 36)),
		"Pontianak": ((109.3, 0.0), (41, 20)),
		"Kinabalu": ((116.5, 6.1), (57, 8)),
		"Banjarmasin": ((114.6, -3.5), (53, 28)),
		"Bali": ((115.1, -8.4), (56, 38)),
		"Makassar": ((119.4, -5.1), (67, 32)),
	},
	"lieu:philippines_moluques": {
		"Luçon nord": ((120.6, 18.5), (29, 4)),
		"Manille": ((121.0, 14.6), (29, 12)),
		"Cebu": ((123.9, 10.3), (39, 17)),
		"Palawan sud": ((117.2, 8.3), (16, 26)),
		"Mindanao": ((125.0, 7.5), (42, 27)),
		"Halmahera": ((128.0, 1.0), (53, 24)),
		"Seram": ((129.5, -3.2), (55, 29)),
		"Ambon": ((128.2, -3.7), (60, 32)),
		"Tête d'Oiseau": ((132.5, -1.3), (65, 28)),
		"Timor": ((125.0, -9.3), (45, 39)),
	},
	"lieu:nouvelle_guinee_melanesie": {
		"Tête d'Oiseau": ((132.0, -1.2), (15, 13)),
		"Puncak Jaya": ((137.2, -4.1), (25, 17)),
		"Port Moresby": ((147.2, -9.4), (40, 26)),
		"pointe orientale": ((150.5, -10.5), (46, 27)),
		"Nouvelle-Bretagne": ((151.0, -5.5), (48, 18)),
		"cap York": ((142.5, -10.7), (31, 30)),
		"Vanuatu": ((167.5, -15.5), (67, 25)),
		"Nouvelle-Calédonie": ((165.5, -21.3), (56, 37)),
	},
	"lieu:groenland": {
		"Ellesmere": ((-80.0, 80.0), (18, 11)),
		"détroit de Smith": ((-73.0, 78.5), (25, 16)),
		"cap Morris Jesup": ((-33.0, 83.6), (45, 4)),
		"Disko": ((-53.5, 69.8), (34, 25)),
		"Nuuk": ((-51.7, 64.2), (36, 36)),
		"cap Farvel": ((-43.9, 59.8), (41, 44)),
		"Scoresby Sund": ((-24.0, 70.3), (58, 25)),
		"Islande": ((-19.0, 65.0), (77, 27)),
		"cap Dyer": ((-61.4, 66.6), (26, 36)),
	},
	"lieu:alaska_yukon": {
		"cap Dejnev": ((-169.7, 66.1), (22, 13)),
		"cap Prince-de-Galles": ((-168.0, 65.6), (25, 15)),
		"Point Barrow": ((-156.8, 71.3), (32, 6)),
		"delta du Yukon": ((-164.5, 62.8), (27, 22)),
		"Denali": ((-151.0, 63.1), (43, 21)),
		"Anchorage": ((-150.0, 61.2), (44, 26)),
		"Kodiak": ((-153.0, 57.5), (39, 31)),
		"Juneau": ((-134.4, 58.3), (68, 34)),
		"delta du Mackenzie": ((-135.0, 68.8), (75, 10)),
	},
	"lieu:arctique_canadien": {
		"delta du Mackenzie": ((-135.0, 68.7), (8, 13)),
		"île Banks": ((-121.0, 73.0), (28, 12)),
		"île Victoria": ((-110.0, 71.0), (33, 18)),
		"Bathurst": ((-108.0, 67.8), (36, 26)),
		"Grand lac de l'Ours": ((-121.0, 66.0), (26, 38)),
		"Ellesmere": ((-80.0, 79.5), (50, 8)),
		"cap Dyer": ((-61.4, 66.6), (66, 27)),
		"Iqaluit": ((-68.5, 63.7), (60, 31)),
		"Disko": ((-53.5, 69.8), (75, 20)),
	},
	"lieu:baie_d_hudson_labrador": {
		"Churchill": ((-94.2, 58.8), (24, 21)),
		"lac Winnipeg": ((-97.5, 52.5), (18, 31)),
		"baie James": ((-79.5, 51.3), (38, 30)),
		"lac Supérieur": ((-87.5, 47.7), (30, 40)),
		"détroit d'Hudson": ((-70.0, 62.0), (50, 11)),
		"cap Chidley": ((-64.4, 60.4), (54, 14)),
		"Québec": ((-71.2, 46.8), (48, 40)),
		"Anticosti": ((-62.5, 49.4), (58, 32)),
		"Terre-Neuve": ((-52.7, 47.6), (73, 32)),
	},
	"lieu:cote_nord_ouest": {
		"Haida Gwaii": ((-132.0, 53.0), (18, 10)),
		"Prince Rupert": ((-130.3, 54.3), (26, 10)),
		"Victoria": ((-123.4, 48.4), (41, 25)),
		"Puget": ((-122.3, 47.6), (43, 27)),
		"embouchure de la Columbia": ((-124.0, 46.25), (40, 34)),
		"Snake": ((-119.0, 46.2), (61, 33)),
		"Jasper": ((-118.1, 52.9), (72, 9)),
	},
	"lieu:grandes_plaines": {
		"Rocheuses du Montana": ((-111.0, 47.0), (10, 15)),
		"Yellowstone": ((-110.6, 44.5), (24, 10)),
		"Black Hills": ((-103.6, 44.0), (35, 16)),
		"Denver": ((-105.0, 39.7), (28, 28)),
		"Omaha": ((-95.9, 41.25), (56, 26)),
		"Kansas City": ((-94.6, 39.1), (60, 32)),
	},
	"lieu:grands_lacs_americains": {
		"Duluth": ((-92.1, 46.8), (18, 13)),
		"Sault-Sainte-Marie": ((-84.4, 46.5), (37, 14)),
		"Chicago": ((-87.6, 41.9), (31, 31)),
		"Port Huron": ((-82.5, 43.0), (44, 26)),
		"Toledo": ((-83.5, 41.7), (43, 32)),
		"Niagara": ((-79.07, 43.08), (50, 26)),
		"Kingston": ((-76.5, 44.2), (60, 23)),
		"Montréal": ((-73.6, 45.5), (64, 18)),
		"Pittsburgh": ((-80.0, 40.4), (52, 39)),
		"New York": ((-74.0, 40.7), (68, 34)),
		"cap Cod": ((-70.0, 41.7), (78, 27)),
	},
	"lieu:appalaches_floride": {
		"baie de Chesapeake": ((-76.3, 38.0), (64, 6)),
		"cap Hatteras": ((-75.5, 35.2), (64, 15)),
		"Savannah": ((-81.1, 32.0), (52, 22)),
		"cap Canaveral": ((-80.6, 28.4), (53, 29)),
		"pointe de la Floride": ((-80.6, 25.2), (52, 38)),
		"Tampa": ((-82.5, 27.9), (46, 32)),
		"Apalachicola": ((-85.0, 29.7), (40, 28)),
		"Mobile": ((-88.0, 30.7), (32, 28)),
		"delta du Mississippi": ((-89.3, 29.1), (25, 30)),
		"Cuba": ((-82.4, 23.1), (45, 43)),
		"Andros": ((-78.0, 24.5), (58, 40)),
	},
	"lieu:californie_grand_bassin": {
		"cap Mendocino": ((-124.4, 40.4), (17, 13)),
		"lac Tahoe": ((-120.0, 39.1), (34, 15)),
		"baie de San Francisco": ((-122.4, 37.8), (24, 24)),
		"Grand Lac Salé": ((-112.5, 41.1), (57, 11)),
		"vallée de la Mort": ((-116.9, 36.5), (46, 28)),
		"Los Angeles": ((-118.2, 34.05), (36, 35)),
		"mer de Salton": ((-115.8, 33.3), (44, 37)),
		"delta du Colorado": ((-114.8, 31.8), (50, 40)),
		"Grand Canyon": ((-112.1, 36.1), (68, 30)),
	},
	"lieu:mexique_du_nord": {
		"delta du Colorado": ((-114.8, 31.8), (14, 12)),
		"Guaymas": ((-110.9, 27.9), (28, 24)),
		"cap San Lucas": ((-109.9, 22.9), (29, 40)),
		"Mazatlán": ((-106.4, 23.2), (42, 38)),
		"El Paso": ((-106.5, 31.8), (55, 5)),
		"Big Bend": ((-103.2, 29.3), (65, 24)),
		"Monterrey": ((-100.3, 25.7), (69, 30)),
		"embouchure du Rio Grande": ((-97.2, 25.95), (79, 18)),
	},
	"lieu:anahuac": {
		"Tampico": ((-97.85, 22.2), (55, 8)),
		"cap Corrientes": ((-105.7, 20.4), (12, 15)),
		"lac Texcoco": ((-99.1, 19.4), (38, 21)),
		"Popocatépetl": ((-98.6, 19.0), (51, 19)),
		"Veracruz": ((-96.1, 19.2), (60, 20)),
		"Coatzacoalcos": ((-94.4, 18.15), (65, 26)),
		"Acapulco": ((-99.9, 16.85), (37, 37)),
		"Salina Cruz": ((-95.2, 16.2), (58, 41)),
	},
	"lieu:pays_maya": {
		"isthme de Tehuantepec": ((-95.0, 16.2), (7, 24)),
		"lagune de Términos": ((-91.6, 18.6), (31, 16)),
		"Campeche": ((-90.5, 19.85), (35, 13)),
		"cap Catoche": ((-87.0, 21.6), (56, 4)),
		"Cozumel": ((-86.9, 20.4), (58, 7)),
		"Chetumal": ((-88.3, 18.5), (51, 17)),
		"lac Atitlán": ((-91.2, 14.7), (33, 34)),
		"golfe du Honduras": ((-88.5, 15.9), (45, 30)),
		"golfe de Fonseca": ((-87.7, 13.2), (54, 41)),
		"cap Gracias a Dios": ((-83.2, 15.0), (84, 28)),
	},
	"lieu:caraibes": {
		"pointe de la Floride": ((-80.6, 25.2), (23, 9)),
		"cap Catoche": ((-87.0, 21.6), (11, 17)),
		"La Havane": ((-82.4, 23.1), (18, 13)),
		"pointe de Maisí": ((-74.1, 20.2), (37, 20)),
		"Jamaïque": ((-77.3, 18.1), (32, 24)),
		"Punta Cana": ((-68.4, 18.6), (50, 23)),
		"Porto Rico": ((-66.5, 18.2), (55, 24)),
		"Trinidad": ((-61.3, 10.5), (63, 38)),
		"Guajira": ((-71.7, 12.2), (40, 35)),
		"lac Maracaibo": ((-71.6, 10.7), (42, 40)),
		"cap Gracias a Dios": ((-83.2, 15.0), (16, 30)),
		"Colón": ((-79.9, 9.35), (28, 44)),
	},
	"lieu:nouvelle_grenade": {
		"Panama": ((-79.5, 9.0), (15, 20)),
		"golfe d'Urabá": ((-76.8, 8.2), (23, 17)),
		"Guajira": ((-71.7, 12.4), (38, 6)),
		"Paraguaná": ((-70.0, 12.0), (44, 6)),
		"lac Maracaibo": ((-71.6, 9.8), (40, 13)),
		"Guatavita": ((-73.8, 4.97), (34, 23)),
		"Auyantepui": ((-62.5, 5.9), (58, 33)),
		"delta de l'Orénoque": ((-61.0, 8.7), (66, 13)),
		"Trinidad": ((-61.3, 10.5), (69, 11)),
	},
	"lieu:amazonie": {
		"Guyanes": ((-60.0, 4.0), (40, 5)),
		"Iquitos": ((-73.2, -3.7), (7, 24)),
		"Manaus": ((-60.0, -3.1), (42, 25)),
		"Madeira": ((-58.8, -3.4), (46, 24)),
		"Santarém": ((-54.7, -2.4), (54, 22)),
		"embouchure de l'Amazone": ((-50.5, -0.5), (66, 17)),
		"Marajó": ((-49.5, -1.0), (74, 21)),
		"plateau brésilien": ((-55.0, -9.0), (32, 41)),
	},
	"lieu:perou_andes": {
		"golfe de Guayaquil": ((-80.0, -3.0), (13, 9)),
		"Punta Pariñas": ((-81.3, -4.7), (9, 13)),
		"Lima": ((-77.0, -12.05), (28, 27)),
		"Paracas": ((-76.3, -13.8), (31, 31)),
		"Arica": ((-70.3, -18.5), (42, 43)),
		"Titicaca": ((-69.4, -15.8), (52, 37)),
	},
	"lieu:bresil_atlantique": {
		"São Luís": ((-44.3, -2.5), (46, 4)),
		"Fortaleza": ((-38.5, -3.7), (55, 7)),
		"cap São Roque": ((-35.2, -5.8), (60, 13)),
		"Recife": ((-34.9, -8.05), (57, 19)),
		"embouchure du São Francisco": ((-36.4, -10.5), (55, 23)),
		"baie de Tous-les-Saints": ((-38.5, -12.9), (49, 28)),
		"Pain de Sucre": ((-43.2, -22.9), (44, 34)),
		"Santa Catarina": ((-48.5, -27.6), (44, 37)),
	},
	"lieu:atacama_calchaqui": {
		"Arica": ((-70.3, -18.5), (18, 5)),
		"Antofagasta": ((-70.4, -23.65), (17, 20)),
		"salar d'Atacama": ((-68.2, -23.5), (25, 20)),
		"Uyuni": ((-67.5, -20.2), (49, 13)),
		"vallées Calchaquí": ((-66.0, -25.5), (58, 28)),
		"Ojos del Salado": ((-68.5, -27.1), (36, 37)),
		"La Serena": ((-71.25, -29.9), (15, 38)),
	},
	"lieu:pampa_parana": {
		"Iguaçu": ((-54.4, -25.7), (60, 10)),
		"Asunción": ((-57.6, -25.3), (42, 13)),
		"Corrientes": ((-58.8, -27.5), (45, 17)),
		"Córdoba": ((-64.2, -31.4), (25, 22)),
		"lagune des Patos": ((-51.2, -30.0), (66, 26)),
		"Montevideo": ((-56.2, -34.9), (56, 35)),
		"Buenos Aires": ((-58.4, -34.6), (50, 37)),
		"Bahía Blanca": ((-62.3, -38.7), (42, 42)),
	},
	"lieu:patagonie": {
		"Bahía Blanca": ((-62.3, -38.7), (58, 5)),
		"Chiloé": ((-73.9, -42.6), (17, 14)),
		"péninsule Valdés": ((-64.0, -42.5), (53, 25)),
		"lac Viedma": ((-72.5, -49.6), (37, 24)),
		"golfe San Jorge": ((-67.0, -46.0), (48, 29)),
		"détroit de Magellan": ((-70.9, -53.5), (41, 38)),
		"Ushuaïa": ((-68.3, -54.8), (48, 40)),
		"cap Horn": ((-67.3, -55.98), (51, 41)),
	},

	# ── Fonds de /admin/cartes-monde (29/11/2026) : vues d'ensemble et océans ─────────────
	# Lus au pixel sur les images 1376 (ou 1408) × 768, à la grosse : ces cartes déforment
	# beaucoup, elles ne servent que de FOND sous les cartes de pays (`utils/superposition_monde`).
	# Les océans n'ont pas encore de lieu : clé = le futur `lieu:<slug>` (docs/prompts_cartes_monde.md).
	# Au-delà de l'antiméridien, la longitude continue (Hawaï : −155,5 → 204,5).
	"lieu:afrique": {
		"cap Vert": ((-17.5, 14.7), _px(330, 285)),
		"cap Bon": ((10.5, 37.0), _px(595, 90)),
		"Gibraltar": ((-5.6, 36.0), _px(415, 70)),
		"delta du Nil": ((30.0, 31.2), _px(800, 135)),
		"Suez": ((32.5, 30.0), _px(830, 140)),
		"Bab-el-Mandeb": ((43.4, 12.6), _px(920, 300)),
		"cap Guardafui": ((51.3, 11.8), _px(1000, 325)),
		"Douala": ((9.7, 4.0), _px(585, 385)),
		"cap de Bonne-Espérance": ((18.5, -34.4), _px(690, 722)),
		"Madagascar nord": ((49.3, -12.0), _px(985, 535)),
		"Madagascar sud": ((45.0, -25.0), _px(935, 640)),
		"cap Comorin": ((77.5, 8.0), _px(1270, 330)),
		"Natal": ((-35.0, -5.5), _px(185, 470)),
	},
	"lieu:europe": {
		"Paris": ((2.35, 48.85), _px(570, 428)),
		"cap Finisterre": ((-9.3, 43.0), _px(395, 525)),
		"Gibraltar": ((-5.6, 36.0), _px(455, 625)),
		"Barcelone": ((2.2, 41.4), _px(565, 568)),
		"Rome": ((12.5, 41.9), _px(665, 560)),
		"Venise": ((12.3, 45.4), _px(690, 513)),
		"Hambourg": ((10.0, 53.5), _px(650, 370)),
		"Stockholm": ((18.0, 59.3), _px(760, 275)),
		"Kiev": ((30.5, 50.4), _px(920, 403)),
		"Crimée": ((34.0, 45.0), _px(985, 505)),
		"Land's End": ((-5.7, 50.0), _px(480, 400)),
		"cap Nord": ((25.8, 71.0), _px(880, 120)),
	},
	"lieu:asie": {
		"Bosphore": ((29.0, 41.0), _px(150, 330)),
		"Bab-el-Mandeb": ((43.4, 12.6), _px(295, 545)),
		"Ormuz": ((56.3, 26.5), _px(405, 445)),
		"sud de la Caspienne": ((51.0, 37.0), _px(350, 362)),
		"cap Comorin": ((77.5, 8.0), _px(560, 570)),
		"Baïkal": ((108.0, 53.5), _px(790, 230)),
		"Singapour": ((103.8, 1.3), _px(765, 600)),
		"delta de la rivière des Perles": ((114.0, 22.3), _px(870, 455)),
		"Busan": ((129.0, 35.0), _px(965, 395)),
		"Tokyo": ((139.7, 35.7), _px(1040, 355)),
		"pointe du Kamtchatka": ((156.7, 51.0), _px(1165, 255)),
	},
	"lieu:oceanie": {
		"cap York": ((142.5, -10.7), _px(525, 265)),
		"cap Nord-Ouest": ((113.6, -21.8), _px(265, 365)),
		"Sydney": ((151.2, -33.9), _px(605, 490)),
		"sud de la Tasmanie": ((146.8, -43.6), _px(565, 560)),
		"cap Reinga": ((172.7, -34.4), _px(775, 470)),
		"Bluff": ((168.3, -46.6), _px(700, 650)),
		"Fidji": ((178.0, -17.8), _px(765, 320)),
		"Tonga": ((184.8, -21.2), _px(860, 440)),
		"Hawaï": ((204.5, 19.6), _px(770, 95)),
		"Rapa Nui": ((250.6, -27.1), _px(1220, 475)),
		"est de Java": ((115.0, -8.4), _px(255, 215)),
	},
	"lieu:amerique_du_nord": {
		"cap Prince-de-Galles": ((-168.0, 65.6), _px(260, 160)),
		"San Francisco": ((-122.4, 37.8), _px(465, 440)),
		"cap San Lucas": ((-109.9, 22.9), _px(565, 590)),
		"delta du Mississippi": ((-89.2, 29.2), _px(790, 525)),
		"sud du lac Michigan": ((-87.5, 41.7), _px(835, 375)),
		"pointe de la Floride": ((-80.5, 25.2), _px(885, 565)),
		"pointe du Yucatán": ((-87.0, 21.5), _px(815, 610)),
		"cap Cod": ((-70.5, 42.0), _px(985, 380)),
		"cap Race": ((-53.0, 46.6), _px(1090, 325)),
		"baie d'Hudson": ((-85.0, 60.0), _px(840, 220)),
		"cap Farewell": ((-43.9, 59.8), _px(1095, 190)),
	},
	"lieu:amerique_du_sud": {
		"Panama": ((-79.5, 9.0), _px(455, 95)),
		"delta de l'Orénoque": ((-61.0, 9.0), _px(690, 95)),
		"embouchure de l'Amazone": ((-50.0, 0.0), _px(865, 190)),
		"Natal": ((-35.0, -5.5), _px(1005, 282)),
		"Rio de Janeiro": ((-43.2, -22.9), _px(900, 425)),
		"Río de la Plata": ((-57.0, -35.0), _px(775, 525)),
		"pointe Pariñas": ((-81.3, -4.7), _px(487, 242)),
		"lac Titicaca": ((-69.4, -15.8), _px(628, 358)),
		"Arica": ((-70.3, -18.5), _px(612, 395)),
		"cap Horn": ((-67.3, -55.98), _px(690, 720)),
	},
	"lieu:world": {
		"cap Prince-de-Galles": ((-168.0, 65.6), _px(140, 130)),
		"cap San Lucas": ((-110.0, 23.0), _px(270, 320)),
		"pointe de la Floride": ((-80.5, 25.2), _px(370, 320)),
		"cap Farewell": ((-44.0, 60.0), _px(555, 158)),
		"Natal": ((-35.0, -5.5), _px(540, 455)),
		"cap Horn": ((-67.3, -56.0), _px(445, 660)),
		"Gibraltar": ((-5.6, 36.0), _px(640, 270)),
		"cap Vert": ((-17.5, 14.7), _px(607, 340)),
		"cap de Bonne-Espérance": ((18.5, -34.4), _px(725, 570)),
		"cap Guardafui": ((51.3, 11.8), _px(870, 380)),
		"cap Comorin": ((77.5, 8.0), _px(980, 385)),
		"Tokyo": ((139.7, 35.7), _px(1200, 260)),
		"cap York": ((142.5, -10.7), _px(1205, 460)),
		"sud de la Tasmanie": ((146.8, -43.6), _px(1210, 610)),
	},
	"lieu:atlantique_nord": {
		"pointe de la Floride": ((-80.5, 25.2), _px(215, 550)),
		"ouest de Cuba": ((-84.9, 21.9), _px(185, 585)),
		"Porto Rico": ((-66.0, 18.2), _px(330, 625)),
		"cap Cod": ((-70.0, 42.0), _px(330, 310)),
		"cap Race": ((-53.0, 46.6), _px(525, 270)),
		"cap Farewell": ((-44.0, 60.0), _px(640, 115)),
		"Reykjavik": ((-22.0, 64.1), _px(905, 70)),
		"sud-ouest de l'Irlande": ((-10.0, 51.5), _px(1065, 240)),
		"Land's End": ((-5.7, 50.0), _px(1130, 270)),
		"cap Finisterre": ((-9.3, 43.0), _px(1075, 395)),
		"cap Saint-Vincent": ((-9.0, 37.0), _px(1080, 470)),
		"Canaries": ((-15.5, 28.0), _px(1020, 545)),
	},
	"lieu:atlantique_sud": {
		"Natal": ((-35.0, -5.5), _px(450, 185)),
		"Rio de Janeiro": ((-43.2, -22.9), _px(300, 400)),
		"fond du golfe de Guinée": ((9.7, 4.0), _px(950, 100)),
		"Luanda": ((13.2, -8.8), _px(985, 245)),
		"cap de Bonne-Espérance": ((18.5, -34.4), _px(1130, 420)),
		"Tristan da Cunha": ((-12.3, -37.1), _px(710, 475)),
	},
	"lieu:ocean_indien": {
		"cap Guardafui": ((51.3, 11.8), _px(390, 165)),
		"Madagascar nord": ((49.3, -12.0), _px(375, 400)),
		"Madagascar sud": ((45.0, -25.0), _px(335, 535)),
		"Maldives": ((73.5, 3.0), _px(640, 240)),
		"cap Comorin": ((77.5, 8.0), _px(690, 185)),
		"sud de Sri Lanka": ((80.6, 5.9), _px(720, 215)),
		"pointe d'Aceh": ((95.3, 5.6), _px(895, 225)),
		"cap Nord-Ouest": ((113.6, -21.8), _px(1078, 495)),
	},
	"lieu:pacifique_nord": {
		"Tokyo": ((139.7, 35.7), _px(370, 340)),
		"pointe du Kamtchatka": ((156.7, 51.0), _px(470, 225)),
		"Unalaska": ((193.5, 53.9), _px(720, 185)),
		"Kodiak": ((207.0, 57.5), _px(860, 160)),
		"Hawaï": ((204.5, 19.6), _px(820, 525)),
		"île de Vancouver": ((234.5, 49.0), _px(1060, 250)),
		"San Francisco": ((237.6, 37.8), _px(1105, 375)),
	},
	"lieu:pacifique_sud": {
		"cap York": ((142.5, -10.7), _px(185, 230)),
		"Sydney": ((151.2, -33.9), _px(265, 410)),
		"sud de la Tasmanie": ((146.8, -43.6), _px(230, 520)),
		"cap Reinga": ((172.7, -34.4), _px(430, 425)),
		"Bluff": ((168.3, -46.6), _px(385, 560)),
		"Rapa Nui": ((250.6, -27.1), _px(1060, 260)),
		"Arica": ((289.7, -18.5), _px(1240, 260)),
		"Valparaíso": ((288.4, -33.0), _px(1245, 470)),
	},
	"lieu:detroit_de_bering": {
		"cap Dejnev": ((-169.7, 66.1), _px(680, 300)),
		"Diomède": ((-169.0, 65.8), _px(700, 370)),
		"cap Prince-de-Galles": ((-168.0, 65.6), _px(835, 330)),
		"Nome": ((-165.4, 64.5), _px(1000, 470)),
	},
}


def _poids(reperes, lon, lat, sigma):
	c = math.cos(math.radians(lat))
	return [max(POIDS_MIN, math.exp(-(((lo - lon) * c) ** 2 + (la - lat) ** 2) / (2 * sigma ** 2)))
		for (lo, la), _ in reperes]


def _droite(xs, ys, ws):
	"""(a, b) minimisant Σ w (a·x + b − y)²."""
	sw = sum(ws)
	mx = sum(w * x for w, x in zip(ws, xs)) / sw
	my = sum(w * y for w, y in zip(ws, ys)) / sw
	den = sum(w * (x - mx) ** 2 for w, x in zip(ws, xs))
	a = sum(w * (x - mx) * (y - my) for w, x, y in zip(ws, xs, ys)) / den
	return a, my - a * mx


def _lineaire(lieu, lon, lat, sigma):
	reperes = list(REPERES[lieu].values())
	ws = _poids(reperes, lon, lat, sigma)
	ax, bx = _droite([r[0][0] for r in reperes], [r[1][0] for r in reperes], ws)
	ay, by = _droite([r[0][1] for r in reperes], [r[1][1] for r in reperes], ws)
	return ax * lon + bx, ay * lat + by


def vers_case(lieu, lon, lat, sigma=SIGMA):
	"""(x, y) en cases (flottants) du point (lon, lat) sur la carte `lieu` : ajustement LOCAL
	(lon → x, lat → y, pondéré par la distance), puis les RÉSIDUS des repères interpolés en
	inverse du carré de la distance — la projection passe exactement par chaque repère, et suit
	les déformations du dessin entre eux (Kiev dessinée au nord du Pripiat)."""
	x, y = _lineaire(lieu, lon, lat, sigma)
	c = math.cos(math.radians(lat))
	num_x = num_y = den = 0.0
	for (lo, la), (rx, ry) in REPERES[lieu].values():
		d2 = ((lo - lon) * c) ** 2 + (la - lat) ** 2
		px, py = _lineaire(lieu, lo, la, sigma)
		if d2 < 1e-9:
			return rx, ry
		w = 1.0 / d2
		num_x += w * (rx - px)
		num_y += w * (ry - py)
		den += w
	return x + num_x / den, y + num_y / den


def emprise(lieu, cols, rows):
	"""(lon_min, lon_max, lat_min, lat_max) de la carte entière (ajustement global)."""
	reperes = list(REPERES[lieu].values())
	ws = [1.0] * len(reperes)
	ax, bx = _droite([r[0][0] for r in reperes], [r[1][0] for r in reperes], ws)
	ay, by = _droite([r[0][1] for r in reperes], [r[1][1] for r in reperes], ws)
	lons = sorted(((0 - bx) / ax, (cols - bx) / ax))
	lats = sorted(((0 - by) / ay, (rows - by) / ay))
	return lons[0], lons[1], lats[0], lats[1]


def _bande(a0, a1, b0, b1):
	"""Intervalle commun de [a0, a1] et [b0, b1] ; sans recouvrement, la bande entre les deux
	élargie d'un degré de part et d'autre."""
	lo, hi = max(a0, b0), min(a1, b1)
	if lo < hi:
		return lo, hi
	return hi - 1.0, lo + 1.0


def paire(fond, pose, dims_fond=(88, 48), dims_pose=(86, 48), n=4):
	"""Repères au format `calage_cartes.PAIRES` : nom → (px sur la carte POSÉE, px du FOND),
	`n × n` points de la zone commune des deux cartes, chacun projeté localement sur les deux."""
	ef = emprise(fond, *dims_fond)
	ep = emprise(pose, *dims_pose)
	lon0, lon1 = _bande(ef[0], ef[1], ep[0], ep[1])
	lat0, lat1 = _bande(ef[2], ef[3], ep[2], ep[3])
	reperes = {}
	for i in range(n):
		for j in range(n):
			lon = lon0 + (lon1 - lon0) * (i + 0.5) / n
			lat = lat0 + (lat1 - lat0) * (j + 0.5) / n
			xp, yp = vers_case(pose, lon, lat)
			xf, yf = vers_case(fond, lon, lat)
			reperes[f"{lon:.2f}, {lat:.2f}"] = ((xp * CASE_PX, yp * CASE_PX),
				(xf * CASE_PX, yf * CASE_PX))
	return reperes


def _centrer(reperes):
	"""Une case lue à la main (entiers) désigne la case entière : son centre est à +0,5."""
	for lieu, rs in reperes.items():
		for nom, (geo, (x, y)) in list(rs.items()):
			if isinstance(x, int) and isinstance(y, int):
				rs[nom] = (geo, (x + 0.5, y + 0.5))


_centrer(REPERES)


def enregistrer(paires, dimensions):
	"""Ajoute à `calage_cartes.PAIRES` une paire géoréférencée par (fond, pose) de `paires`
	(`dimensions[lieu]` = (colonnes, rangées)) ; une paire déjà calée à la main est gardée."""
	from dev import calage_cartes
	for fond, pose in paires:
		try:
			calage_cartes.paire_de(fond, pose)
			continue
		except KeyError:
			pass
		nom = f"{pose.split(':')[1]}_{fond.split(':')[1]}"
		calage_cartes.PAIRES[nom] = {"fond": fond, "pose": pose,
			"reperes": paire(fond, pose, dimensions[fond], dimensions[pose]), "geo": True}
