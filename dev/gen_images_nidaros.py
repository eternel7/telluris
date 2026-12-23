#!/usr/bin/env python
# dev/gen_images_nidaros.py
# Images de Nidaros et du Comptoir d'Ivaldi (lot 2 des artisans de légende, Auteur, 22/12/2026), API batch Gemini
# (CLAUDE.md §22), accord de l'Auteur dans la limite de 1 € reprises comprises. Règles : docs/prompts_images.md.
# DEUX vagues dans le même dossier : les deux CARTES d'abord (leurs grilles décident du reste), puis les lieux et les
# portraits. Le manifeste ne renvoie que ce qui manque.
#
#   python dev/gen_images_nidaros.py preparer   → dev/batch/nidaros/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_nidaros.py compter    → images restantes et coût estimé (gratuit)
#   python dev/gen_images_nidaros.py avancer    → soumet / suit / récupère (PAYANT)
#   python dev/gen_images_nidaros.py refaire <clé,clé…>
#
# MÊME MOTEUR que dev/gen_images_hekla.py, globales redirigées vers dev/batch/nidaros/.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "nidaros")
_carte, _lieu, _portrait = H._carte, H._lieu, H._portrait
_P = "d'un personnage de fantasy médiévale, format paysage large 16:9. "
_OGRE = "la peau au teint humain hâlé (ni verte, ni grise : ce n'est ni un orc ni un troll)"

_NORD = ("dans une cité portuaire de bois du Nord, aux maisons longues de bois sombre goudronné et aux toits d'herbe, au bord "
		 "d'un fjord, dans un monde médiéval fantastique, format paysage 16:9")


def _rue(sujet):
	return _lieu(f"{sujet}, {_NORD}. Le bâtiment occupe environ 80 % de l'image, vu depuis la rue de trois-quarts ; une vraie "
				 f"maison de bois aux murs pleins, jamais une tente ni un étal de marché. Aucune enseigne, aucun écriteau. "
				 f"{H.FOULE}")


def _salle(sujet, foule=False):
	return _lieu(f"{sujet}, vue de l'intérieur, {_NORD}." + (f" {H.FOULE}" if foule else ""))


# Style des cartes de cité du Nord en jeu (Reykjavik, Akureyri) : encre et aquarelle sur parchemin.
_PLAN = (
	"Réalise l'image de la carte illustrée de Nidaros, une cité de bois du Nord au bord d'un fjord, dans un monde "
	"médiéval fantastique, format paysage 16:9. Style de vieille carte peinte : traits d'encre brune, aquarelle, "
	"parchemin ; vue de haut, légèrement oblique, comme un plan de ville. En haut, sur toute la largeur, le fjord bleu "
	"sombre. Une rivière large entre par la droite, au bas de l'image, coule vers la gauche, tourne et remonte à "
	"droite jusqu'au fjord : elle dessine une grande boucle, et la cité remplit la presqu'île qu'elle enferme, au "
	"centre de l'image. À gauche, là où la presqu'île se rattache à la terre, un mur de pierre et de rondins avec une "
	"seule porte ferme la ville. Dans la cité : des maisons longues en bois sombre, aux toits d'herbe et de bardeaux, "
	"serrées par pâtés, séparées par des rues de terre claire, larges, continues, bien visibles, qui se rejoignent sur "
	"une grande place au centre ; au bas de la presqu'île, une grande nef de pierre grise isolée sur son terrain. Au "
	"bord du fjord, en haut de la cité, le port : des quais de bois, des grèves, un grand chantier naval où la coque "
	"d'un immense navire long, à proue de dragon, repose sur sa cale. En haut à droite, à l'embouchure de la rivière, "
	"une pointe herbeuse vide, entourée de pierres dressées. À droite, au-delà de la rivière, sur une colline, un grand "
	"domaine : une longue halle entourée d'une palissade, reliée à la cité par un pont de bois. Un second pont franchit "
	"la rivière en bas de la cité et mène à une route qui monte vers le sud, entre des prés, des bois de sapins et, "
	"au bord inférieur, des montagnes enneigées. À gauche, hors du mur, des fermes, des champs et un chemin. Rues, "
	"ponts, places et chemins sont larges et entièrement dégagés. La cité et la campagne sont vides de tout "
	"personnage, cavalier et animal. Aucun portail magique, aucune croix, aucun symbole religieux. Aucun texte, aucune "
	"lettre, aucun nom écrit sur la carte, aucun cartouche, aucune rose des vents, aucune signature, aucun filigrane.")

ENTREES = [
	("plan", "lieu", "nidaros_city", "Nidaros, la carte de la cité", _PLAN),
	("cascade", "battlemap", "cascade_gelee_de_norvege", "La cascade gelée", _carte(
		"d'un fond de gorge dans de hautes montagnes du Nord, en hiver, format paysage 16:9. Tout le bord supérieur est "
		"occupé par une falaise de roche grise ; en son milieu, une immense cascade entièrement prise par la glace, "
		"bleue et blanche, aux colonnes verticales, avec une étroite fente sombre au pied de la glace, légèrement à "
		"droite du centre. Devant elle, un petit lac gelé, lisse et bleu pâle. Un sentier de neige tassée part du milieu "
		"du bord inférieur, monte et contourne le lac par la droite jusqu'à la fente. De part et d'autre, de gros blocs "
		"de roche couverts de neige, quelques sapins noirs, des rochers dressés qui ont presque la forme de trolls assis. "
		"De larges espaces de neige rase entre les obstacles.")),
	# ── La cité ──
	("auberge", "lieu", "auberge_europe_nidaros", "La Dernière Soupe de Skipakrók", _rue(
		"de la façade d'une grande auberge de marins : longue maison à toit d'herbe, porte basse encadrée de deux avirons "
		"croisés, un immense chaudron de soupe fumant sous l'auvent, des coffres de voyage et des ballots ficelés empilés "
		"contre le mur, le port et ses mâts au fond")),
	("guilde_exterieur", "lieu", "guilde_nidaros_exterieur", "La Maison des Partants, façade", _rue(
		"de la maison de la Guilde des aventuriers : une haute halle de bois à deux étages dont la charpente est la coque "
		"retournée d'un navire long, porte à deux battants ferrés grande ouverte, râteliers d'armes et boucliers peints "
		"sans emblème sous l'avancée du toit")),
	("guilde_reception", "lieu", "guilde_nidaros_reception", "La Maison des Partants, réception", _salle(
		"de la salle commune de la Guilde des aventuriers : la charpente est une coque de navire retournée, un long foyer "
		"court au milieu entre des bancs et des tables, un grand tableau de bois couvert de feuilles sans texte lisible, des "
		"skis et des lances contre les murs", foule=True)),
	("guilde_comptoir", "lieu", "guilde_nidaros_comptoir", "La Maison des Partants, comptoir", _salle(
		"du comptoir de la Guilde des aventuriers : un comptoir taillé dans le flanc d'un navire, avec ses bordages et ses "
		"clous de fer, des casiers à rouleaux derrière, une balance, des peaux et des griffes de monstres à estimer, un "
		"escalier raide qui monte au fond ; derrière le comptoir se tient une employée naine aux tresses grises, sans barbe")),
	("guilde_bureau", "lieu", "guilde_nidaros_bureau", "La Maison des Partants, bureau du maître", _salle(
		"du bureau du maître de la Guilde des aventuriers, sous le toit : une petite pièce en forme d'étrave, une fenêtre "
		"ronde ouverte sur le fjord, une table couverte de cartes marines sans texte, un siège de barreur en guise de "
		"fauteuil, une collection de couteaux dépareillés plantés dans une poutre, un par aventurier jamais revenu ; pièce "
		"vide de personnages")),
	("halle_roi", "lieu", "halle_du_roi_nidaros", "La Halle du Roi", _salle(
		"de la grande halle d'un roi du Nord : une longue nef de bois aux piliers sculptés d'entrelacs, un foyer long, un "
		"haut-siège vide au fond sur une estrade basse, une lourde hache de fer posée à plat sur ses accoudoirs, des bancs "
		"pleins d'un côté et presque vides de l'autre", foule=True)),
	("halle_jarl", "lieu", "halle_de_hladir_nidaros", "La Halle de Hlaðir", _salle(
		"de la halle d'un très riche jarl du Nord : murs tendus de tapisseries aux navires, coffres ferrés, fourrures "
		"épaisses, une table servie d'argenterie, une large ouverture sur un fjord où sont amarrés de nombreux navires "
		"longs, des serviteurs qui versent à boire", foule=True)),
	("cale", "lieu", "cale_du_long_serpent_nidaros", "La cale du Long Serpent", (
		"Réalise l'image d'un chantier naval d'une cité de bois du Nord, au bord d'un fjord, format paysage 16:9. Sur sa "
		"cale de rondins se dresse la coque presque finie du plus grand navire long jamais construit, vue de trois-quarts "
		"avant, démesurée au-dessus des ouvriers, à la haute proue en tête de dragon encore sans dorure ; le long d'un de "
		"ses flancs, les bordages portent une rangée d'entailles régulières à la hache. Copeaux, échafaudages, pots de "
		f"goudron fumants, voiles pliées. {H.FOULE} {H.STYLE}")),
	("tissage", "lieu", "tissage_europe_nidaros", "Les Voiles de Skipakrók", _rue(
		"de la façade d'un atelier de voilerie : une immense voile de laine à rayures rouges et blanches pend du pignon "
		"jusqu'au sol, grands métiers à tisser visibles par la porte, écheveaux de laine et rouleaux de toile sur l'étal")),
	("corderie", "lieu", "corderie_europe_nidaros", "Le Câble de Skipakrók", _rue(
		"de la façade d'une corderie : un long appentis où l'on tord un câble gros comme un bras, rouleaux de cordages en "
		"peau de morse et en chanvre goudronné, poulies et filets sur l'étal, le quai tout proche")),
	("armurerie", "lieu", "armurerie_europe_nidaros", "L'Enclume du Kaupang", _rue(
		"de la façade d'une armurerie : forge rougeoyante derrière une large baie, haches barbues, fers de lance, épées à "
		"pommeau lobé et cottes de mailles accrochés sous l'auvent")),
	("bijouterie", "lieu", "bijouterie_europe_nidaros", "Le Fil d'Or du Kaupang", _rue(
		"de la façade d'une petite bijouterie : volet rabattu servant d'étal, torques et bracelets d'argent tressé, broches "
		"ovales, ambre, fils d'or enroulés sur des bobines, une lampe et une loupe de cristal à la fenêtre. Le pignon est en "
		"planches nues : aucune lettre, aucun mot, aucune inscription nulle part")),
	("scriptorium", "lieu", "scriptorium_europe_nidaros", "Les Runes de la Nef", _rue(
		"de la façade d'un scriptorium : maison de bois adossée au mur d'une grande nef de pierre grise, piles de livres "
		"reliés de peau de phoque, bâtons de bois gravés d'entailles abstraites, parchemins vierges qui sèchent sur un fil")),
	("etable", "lieu", "etable_europe_nidaros", "Les Chevaux de la Nið", _rue(
		"de la façade d'une étable : chevaux du Nord trapus, à la robe isabelle et à la crinière claire coupée en brosse, "
		"selles de bois, traîneaux, harnais à grelots, foin ; la rivière et un pont de bois au fond")),
	("negociant", "lieu", "negociant_europe_nidaros", "Le Comptoir du Kaupang", _rue(
		"de la façade d'un comptoir de négoce : grande maison aux portes de grange ouvertes, fourrures, défenses de morse, "
		"stockfisch, tonneaux de miel, fer en barres, une grande balance de bois dehors")),
	("fumoir", "lieu", "fumoir_europe_nidaros", "Le Saumon de la Nið", _rue(
		"de la façade d'un fumoir à poisson : hautes claies où pendent des dizaines de saumons ouverts, fumée bleue qui sort "
		"du toit d'herbe, barriques de saumure, la rivière tout contre la maison")),
	("proues", "lieu", "atelier_d_artisan_europe_nidaros", "La Proue d'Eyrar", _rue(
		"de la façade d'un atelier de sculpteur de proues : têtes de dragons, d'oiseaux et de serpents en chêne, hautes comme "
		"un humain, alignées contre le mur, certaines voilées d'une toile, copeaux au sol, gouges et maillets sur l'étal")),
	("comptoir_ivaldi", "lieu", "le_comptoir_d_ivaldi", "Le Comptoir d'Ivaldi", (
		"Réalise l'image de l'intérieur d'un atelier d'artisans légendaires caché derrière une cascade gelée, format paysage "
		"16:9. Un mur entier est de glace bleue translucide, traversée par la lumière du jour. Dans la grotte sèche, trois "
		"longs établis impeccablement rangés : un métier où est tendue une chevelure de fils d'or, une petite forge blanche "
		"sans fumée avec un fer de lance d'une finesse extrême, et une maquette de navire à demi repliée comme un mouchoir. "
		"Chaque outil est à sa place, aucune poussière. Au centre, une table nue et trois sièges de bois tournés vers elle, "
		f"comme un tribunal. Aucun personnage. {H.STYLE}")),
	# ── Portraits ──
	("ivaldi_aine", "portrait", "ivaldi_aine_nain_m_comptoir", "L'aîné des fils d'Ivaldi", _portrait(_P +
		"C'est un nain âgé, droit et soigné, à la longue barbe blanche peignée en trois nattes égales, vêtu d'une robe de "
		"travail gris perle boutonnée jusqu'au col, les mains croisées dans le dos. Il regarde le spectateur avec une "
		"politesse froide. Derrière lui, un mur de glace bleue traversé de lumière et un établi parfaitement rangé.")),
	("ivaldi_puine", "portrait", "ivaldi_puine_nain_m_comptoir", "Le puîné des fils d'Ivaldi", _portrait(_P +
		"C'est un nain d'âge mûr, rond, à la barbe brune courte et aux yeux cernés, une aiguille d'or piquée dans la manche "
		"d'un gilet de cuir brodé, un écheveau de fils d'or autour des doigts. Il a un sourire gêné. Derrière lui, un métier "
		"à tisser et un mur de glace bleue.")),
	("ivaldi_cadet", "portrait", "ivaldi_cadet_nain_m_comptoir", "Le cadet des fils d'Ivaldi", _portrait(_P +
		"C'est un nain jeune et nerveux, mince, à la barbe blonde taillée en pointe, une joue marquée de suie blanche, qui "
		"tient à deux mains une lance au fer d'une finesse extrême. Mâchoire serrée, menton levé. Derrière lui, une petite "
		"forge blanche et un mur de glace bleue.")),
	("eric", "portrait", "roi_humain_m_nidaros", "Éric à la Hache", _portrait(_P +
		"C'est un roi humain du Nord d'une cinquantaine d'années, massif, cheveux et barbe blond-gris mal taillés, le nez "
		"cassé, un simple cercle de fer au front, un manteau rouge sombre usé ; sa main repose sur le manche d'une grande "
		"hache. Il écoute, le regard las. Derrière lui, les piliers sculptés d'une halle et un foyer.")),
	("jarl", "portrait", "jarl_elfe_m_hladir", "Sigurðr, jarl de Hlaðir", _portrait(_P +
		"C'est un jarl elfe du Nord, grand et élégant, cheveux noirs grisonnants noués, barbe fine, manteau de fourrure de "
		"martre et lourde broche d'argent, une coupe à la main. Il sourit sans montrer les dents. Derrière lui, des "
		"tapisseries aux navires et une ouverture sur un fjord plein de mâts.")),
	("thorbergr", "portrait", "charpentier_ogre_m_nidaros", "Þorbergr Skafhögg", _portrait(_P +
		f"C'est un ogre charpentier de marine, {_OGRE}, très grand, chauve, barbe rousse pleine de copeaux, une hache à "
		"équarrir minuscule dans ses énormes mains, un tablier taché de goudron. Il examine le spectateur comme une planche. "
		"Derrière lui, l'immense coque d'un navire long sur sa cale.")),
	("ragnfridr", "portrait", "trappeuse_hobbit_f_nidaros", "Ragnfríðr la trappeuse", _portrait(_P +
		"C'est une hobbite trappeuse d'âge mûr, petite et sèche, le visage tanné par la neige, deux doigts manquants à la "
		"main gauche, un bonnet de fourrure, des raquettes à neige dans le dos, attablée devant un bol de soupe. Derrière "
		"elle, la salle chaude d'une auberge de marins.")),
	("halla", "portrait", "orfevre_feline_f_nidaros", "Halla l'orfèvre", _portrait(_P +
		"C'est une femme orfèvre de la Lignée des Félins : un visage entièrement humain, au nez et à la bouche humains, à la "
		"peau lisse et claire sans pelage ni museau ; seules deux oreilles de chat grises tigrées sortent de ses cheveux gris "
		"noués, et ses yeux verts ont la pupille fendue. Une loupe de cristal remontée sur le front, elle tient un collier "
		"d'argent entre deux doigts de ses mains humaines, vers la lumière. Derrière elle, un petit établi de bijoutier.")),
	("bergljot", "portrait", "guilde_nain_f_nidaros", "Bergljót, réceptionniste de la Guilde", _portrait(_P +
		"C'est une naine d'âge mûr aux longues tresses grises, sans barbe, le port très droit, une plume derrière l'oreille et "
		"une fine broche d'argent qu'elle cache à demi sous son col de laine. Derrière elle, un comptoir taillé dans un flanc "
		"de navire et des casiers à rouleaux.")),
	("hallfredr", "portrait", "guilde_hobbit_m_nidaros", "Hallfreðr, maître de la Guilde", _portrait(_P +
		"C'est un hobbit d'une quarantaine d'années, le nez fort, les cheveux bruns en désordre, le sourire en coin ; une épée "
		"nue, sans fourreau, est posée en travers de ses genoux sur un chiffon. Derrière lui, une petite pièce en forme "
		"d'étrave et une fenêtre ronde sur un fjord.")),
	("groa", "portrait", "voiliere_humaine_f_nidaros", "Gróa la voilière", _portrait(_P +
		"C'est une vieille humaine voilière, large d'épaules, cheveux blancs sous un foulard bleu, lunettes de corne, une "
		"grosse aiguille à voile et une paumelle de cuir à la main, des plis de voile rayée rouge et blanche sur les genoux. "
		"Elle a l'œil moqueur. Derrière elle, un grand métier à tisser.")),
]


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(H.BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images de Nidaros et du Comptoir d'Ivaldi — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_nidaros.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for genre, titre in (("battlemap", "Carte (16:9)"), ("lieu", "Lieux (16:9)"), ("portrait", "Portraits (16:9)")):
		lignes += [f"## {titre}", ""]
		for cle, v in e.items():
			if v["genre"] == genre:
				lignes += [f"**`{v['base']}` — {v['titre']}** (clé `{cle}`)", "```", v["prompt"], "```", ""]
	with open(H.PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(e)} prompts → {os.path.relpath(H.PROMPTS, H.RACINE)} (+ prompts.md)")


def _garder_echec(cle, octets, ext, motif, man):
	os.makedirs(H.ECHECS, exist_ok=True)
	n = sum(1 for e in man["echecs"] if e["cle"] == cle) + 1
	nom = f"{cle}_echec{n:02d}{ext}"
	with open(os.path.join(H.ECHECS, nom), "wb") as f:
		f.write(octets)
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/nidaros/echecs/{nom}", "motif": motif,
						  "lot": man["batch"]})


def rediriger():
	"""Globales du moteur de l'Hekla → ce lot (dossier, entrées, échecs)."""
	H.DOSSIER = DOSSIER
	H.PROMPTS = os.path.join(DOSSIER, "prompts.json")
	H.PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
	H.MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
	H.REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
	H.BRUTES = os.path.join(DOSSIER, "brutes")
	H.ECHECS = os.path.join(DOSSIER, "echecs")
	H.ENTREES = ENTREES
	H.REFERENCES = {}
	H._garder_echec = _garder_echec
	H.preparer = preparer


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	rediriger()
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return H.refaire([c.strip() for c in sys.argv[2].split(",") if c.strip()])
	actions = {"preparer": preparer, "compter": H.compter, "avancer": H.avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_nidaros.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
