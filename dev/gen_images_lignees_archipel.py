#!/usr/bin/env python
# dev/gen_images_lignees_archipel.py
# Portraits de CRÉATION DE PERSONNAGE des Félins et des Oni (Auteur, 11/12/2026) :
# characters/<vocation>_<sexe>_<felin|oni>NN.jpg — une image par vocation, par sexe et par Lignée.
# Le nommage est celui que lisent la création (`main.py`, « race » = fin du nom) et les recrues
# (`recrutement.decomposer_portrait`). Lore : docs/lore/monde/20261122_lignee_feline.md.
#
#   python dev/gen_images_lignees_archipel.py compter
#   python dev/gen_images_lignees_archipel.py avancer   → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Tout l'état vit dans dev/batch/lignees_archipel/manifeste.json. Prochain nom libre, jamais d'écrasement.
# ⚠️ Aucun nom propre dans un prompt : le modèle le peint. Fonctions d'API : gen_images_magasins.

import argparse
import json
import os
import random
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

DOSSIER = os.path.join(magasins.RACINE, "dev", "batch", "lignees_archipel")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
DOSSIER_PORTRAITS = os.path.join(magasins.RACINE, "templates", "resources", "characters")
RATIO = "2:3"          # portraits de création : verticaux, comme ceux déjà en place
LIGNEES = ["felin", "oni"]
SEXES = ["F", "M"]
VARIANTES = 3          # portraits par vocation, par sexe et par Lignée (Auteur, 11/12/2026 : 240 en tout)

# Anatomie arbitrée (Auteur, 11/12/2026). {e} = accord féminin.
PELAGES = ["noir", "roux", "gris", "brun tigré", "blanc taché de roux", "crème", "gris tigré", "fauve"]
QUEUES = ["une longue queue de chat", "une longue queue de chat", "une longue queue de chat",
		  "une queue de chat courte, en tronçon", "aucune queue (certains Félins naissent sans)"]
CORNES = ["une seule corne au milieu du front", "deux cornes au-dessus du front",
		  "deux petites cornes inégales sur le haut du front", "trois petites cornes alignées sur le haut du front",
		  "deux cornes au-dessus du front, dont l'une cassée net, en moignon"]
# Peau des Oni RÉPARTIE selon le lore (Auteur, 11/12/2026), en QUOTAS fixes sur les 120 portraits,
# pas tirée : teints de toutes les Lignées ; nuance rougeâtre la plus courante ; bleutée,
# grise parfois ; verdâtre, blanc immaculé et noir plus rares. (couleur, nombre, texte du prompt)
BASES = ["claire", "mate", "brune", "cuivrée"]
TEINTS_ONI = (
	[(f"sans nuance ({b})", 9, f"la peau {b}, d'un teint anthrope ordinaire") for b in BASES]
	+ [("rougeâtre", 42, "la peau {b} relevée d'une nette nuance rougeâtre")]
	+ [("bleutée", 12, "la peau {b} relevée d'une nuance bleutée")]
	+ [("verdâtre", 6, "la peau {b} relevée d'une nuance verdâtre")]
	+ [("grise", 12, "la peau grisée, d'un gris pâle de pierre")]
	+ [("blanc immaculé", 6, "la peau d'un blanc immaculé, sans aucune teinte")]
	+ [("noire", 6, "la peau noire, d'un gris si foncé qu'il paraît noir")]
)

TEINT_BLANC_INSISTANT = (
	"la peau d'un BLANC PUR ET IMMACULÉ, blanche comme la craie, la neige fraîche ou la porcelaine, "
	"uniformément sur le visage, le cou, les oreilles et les mains. Ce n'est PAS un teint pâle, clair ou "
	"laiteux d'humain : aucune trace de rose, de beige ni de hâle, une couleur de peau blanche comme du papier, "
	"qui ne se rencontre chez aucun humain et se remarque au premier regard, comme un masque d'oni blanc. "
	"Les lèvres, les sourcils, les yeux et les cheveux gardent leurs propres couleurs, qui tranchent sur ce blanc")


def repartir_teints(n):
	"""PURE. `n` teints dans les proportions de TEINTS_ONI (somme = n attendu), mélangés de façon
	stable ; une base claire/mate/brune/cuivrée tourne pour les nuances qui en portent une."""
	pool = []
	for couleur, nb, texte in TEINTS_ONI:
		for k in range(nb):
			pool.append((couleur, texte.format(b=BASES[k % len(BASES)])))
	assert len(pool) == n, (len(pool), n)
	random.Random(11122026).shuffle(pool)
	return pool


# ══ Lot « tenues » (Auteur, 12/12/2026) ═════════════════════════════════════════════════════════
# Le 1er lot habillait presque tout le monde de cuir brun, de vert et d'une cape : le prompt ne donnait
# que le nom de la vocation. Ici, UN portrait de plus par vocation × sexe × Lignée (80), chacun avec une
# tenue SIGNATURE, une couleur dominante et un décor de son métier. Deux variantes par vocation :
# A pour (Félin, F) et (Oni, M), B pour (Félin, M) et (Oni, F). Aucun symbole religieux (lore).
# (tenue, couleur dominante, décor)
TENUES = {
	"guerrier": [
		("une cotte de mailles sous un tabard matelassé, des épaulières d'acier, un bouclier rond peint et une épée longue au côté",
		 "rouge garance et acier", "la cour d'un corps de garde, des râteliers d'armes"),
		("une armure de plates partielle sur un gambison, un heaume sous le bras, une lance et un écu",
		 "bleu de guède et acier poli", "le haut d'un rempart, le chemin de ronde"),
	],
	"barbare": [
		("le torse en partie nu sous une peau d'ours jetée sur une épaule, des peintures de guerre sur le visage et les bras, des bracelets de fer, une grande hache à deux mains",
		 "ocre, fourrure sombre et peau nue", "une lande battue par le vent, des pierres dressées"),
		("un pagne et des jambières de cuir sous des fourrures de loup, des tresses ornées d'os et de dents, des cicatrices, une masse d'armes énorme à deux mains",
		 "gris loup et rouille", "un camp de neige, un feu qui fume"),
	],
	"forestier": [
		("une brigandine de cuir sombre, un arc long, un carquois chargé de flèches empennées de plumes de faisan, des pièges à la ceinture",
		 "roux d'automne et feuille morte", "une forêt dense, un sentier de gibier"),
		("une veste de chasse en laine teinte, un capuchon relevé, une arbalète de chasse, un cor de chasse, un faucon sur le gant",
		 "vert sapin profond et gris", "une clairière embrumée au petit jour"),
	],
	"duelliste": [
		("un pourpoint ajusté à crevés, une chemise blanche à jabot, des gants fins, une rapière à garde en coquille et une main-gauche",
		 "bordeaux et or", "une salle d'armes au parquet ciré, des fleurets au mur"),
		("un doublet court de velours, une seule épaule couverte d'une demi-pèlerine, un chapeau à plume, une rapière au clair",
		 "bleu nuit et argent", "une place pavée au crépuscule, des lanternes"),
	],
	"moine": [
		("une tunique de toile serrée à la taille, les avant-bras bandés, pieds nus, un bâton de bois ferré",
		 "safran et ocre", "la cour d'un monastère en pierre, des dalles usées"),
		("un kimono de toile grossière ceint d'une large ceinture, des protège-tibias de corde, un chapelet de perles de bois sans symbole",
		 "gris cendre et blanc écru", "une terrasse de montagne au-dessus des nuages"),
	],
	"elementaliste": [
		("une robe courte d'étoffe ignifugée aux manches roussies, des gantelets de cuir, une flamme qui danse dans une paume, des cristaux pendus au cou",
		 "orange braise et noir charbon", "une forge abandonnée, des braises au sol"),
		("une robe fluide aux reflets d'eau, des bijoux de coquillages, de l'eau et du givre qui tournoient autour d'une main",
		 "turquoise et blanc de glace", "une grève rocheuse sous un ciel d'orage"),
	],
	"mage": [
		("une ample robe de mage brodée de motifs géométriques, un haut col, un bâton surmonté d'un cristal taillé, une sacoche de parchemins",
		 "pourpre profond et or", "un cabinet d'étude encombré de livres et d'instruments"),
		("une robe à capuchon doublée de soie, une ceinture de fioles, un grimoire relié de cuivre ouvert, une lueur bleue au bout des doigts",
		 "bleu roi et cuivre", "une tour d'observation, une lunette pointée vers le ciel"),
	],
	"illusionniste": [
		("une tenue de bateleur raffinée, un masque vénitien relevé sur le front, des reflets changeants dans l'étoffe, des images fantômes qui flottent autour",
		 "violet irisé et argent", "un théâtre vide aux rideaux de velours"),
		("un manteau aux coutures de miroirs minuscules, des doubles translucides de son propre visage autour de lui ou d'elle",
		 "rose fané et gris perle", "un couloir de miroirs à la lumière des chandelles"),
	],
	"lettre": [
		("une robe d'érudit à manches larges, des lunettes de lecture, une écritoire portative, des plumes et des rouleaux sous le bras",
		 "noir d'encre et parchemin", "une bibliothèque aux rayonnages immenses"),
		("une houppelande de laine fine, un bonnet de docteur, un livre épais tenu ouvert, des taches d'encre aux doigts",
		 "bleu ardoise et brun cuir", "un scriptorium éclairé par de hautes fenêtres"),
	],
	"druide": [
		("une robe de lin écru couronnée de gui et de houx, un bâton noueux où pousse du lierre, une faucille d'or à la ceinture",
		 "blanc écru et vert tendre", "un cercle de chênes immenses, une source"),
		("des vêtements tissés d'écorce et de mousse, des bois de cerf dans la coiffure, des petits animaux autour",
		 "brun écorce et vert mousse", "un marais brumeux au soleil couchant"),
	],
	"chaman": [
		("un manteau de plumes et de peaux, un tambour à cadre décoré de spirales, des colliers de griffes, de la fumée d'herbes",
		 "noir corbeau et rouge sang", "une hutte enfumée, un feu central"),
		("une coiffe de cornes et de perles, un masque d'animal relevé, des amulettes d'os et de bois, des peintures blanches sur la peau",
		 "blanc d'os et terre de Sienne", "une steppe sous un ciel immense, des cairns"),
	],
	"pretre": [
		("une aube blanche et une étole sans aucun symbole, un encensoir d'argent qui fume, des mains qui irradient une lumière douce",
		 "blanc et or pâle", "un temple de pierre aux vitraux sans figures, des cierges"),
		("une robe de toile simple, un livre de prières sans symbole, un bâton de pèlerin, un sac de remèdes",
		 "gris perle et bleu ciel", "le parvis d'un sanctuaire au matin"),
	],
	"paladin": [
		("une armure de plates brillante, une cape courte, une épée longue tenue droite, une aura de lumière dorée, sans aucun symbole religieux",
		 "blanc, or et acier", "une route pavée entre des champs, une auberge-relais fortifiée au loin"),
		("une armure de mailles et de plates sur un surcot uni, un marteau d'armes, un grand bouclier sans emblème, une lueur au creux de la main",
		 "bleu ciel et argent", "un pont de pierre gardé, à l'aube"),
	],
	"templier": [
		("une armure lourde sous un surcot uni sans croix ni emblème, un heaume fermé tenu à la main, une épée bâtarde",
		 "noir et blanc", "le pied d'une haute muraille circulaire, une herse"),
		("un haubert sous un manteau d'ordre uni, une hallebarde, des clés de fer à la ceinture",
		 "rouge sombre et acier noirci", "une salle voûtée devant une grande porte scellée"),
	],
	"repurgateur": [
		("un long manteau de cuir noir, un chapeau à large bord, une arbalète de poing, des pieux et des fioles à la ceinture",
		 "noir et cuir rouge sombre", "une ruelle pluvieuse la nuit, une lanterne"),
		("une tenue d'inquisiteur sévère, un col haut, des gants de cuir, une épée courte et une lanterne sourde",
		 "gris fer et noir", "un cimetière brumeux, des tombes penchées"),
	],
	"necromancien": [
		("une robe noire aux bordures violines, des crânes et des os en ornement, une faux légère, une lanterne à la lueur verdâtre",
		 "noir et violet", "une crypte aux ossements empilés, des bougies"),
		("une robe en lambeaux couleur de cendre, un bâton fait d'un fémur et d'un crâne, des runes d'os gravé, une brume spectrale aux pieds",
		 "gris cendre et vert spectral", "un ossuaire souterrain, des niches de crânes"),
	],
	"assassin": [
		("une tenue de cuir ajustée, un masque d'étoffe sur le bas du visage, des lames courtes à la ceinture et aux bottes",
		 "noir de suie et gris", "les toits d'une ville la nuit, la lune"),
		("une tunique sombre à capuchon, des dagues en croix dans le dos, une sarbacane, des fioles de poison",
		 "bordeaux sombre et noir", "un couloir de palais éclairé par une seule torche"),
	],
	"voleur": [
		("un gilet de cuir rapiécé, des poches partout, des outils de crochetage, une bourse qui n'est pas la sienne, un sourire insolent",
		 "moutarde et brun", "un marché animé et flou, des étals"),
		("une tenue souple et usée, un foulard noué sur la tête, une dague et un grappin, une corde en bandoulière",
		 "bleu délavé et gris", "une ruelle étroite entre de hautes maisons à colombages"),
	],
	"menestrel": [
		("un pourpoint bariolé, un chapeau à plume, un luth en bandoulière, des rubans aux manches",
		 "vert émeraude, jaune et rouge vif", "une salle de taverne chaleureuse et floue"),
		("une tenue de troubadour élégante, une vièle à archet, une cape courte rejetée en arrière",
		 "rouge cramoisi et or", "une cour de château en fête, des guirlandes"),
	],
	"demoniste": [
		("une robe de soie noire aux coutures rouges, des chaînes fines aux poignets, un grimoire de pacte, des flammes sombres autour d'une main",
		 "noir et rouge braise", "un cercle d'invocation tracé au sol, des braises"),
		("une tenue noble et sombre, des bagues lourdes, une ombre cornue et indistincte derrière l'épaule, des yeux qui luisent",
		 "pourpre noire et or terni", "une salle aux tentures noires, des chandelles"),
	],
}
# 40 Oni du lot « tenues » : MÊMES proportions que TEINTS_ONI (120 → 40, tiers exact).
LOT_TENUES = "tenues"


def vocations():
	"""Vocations du dump le plus récent (id, libellé, présentation) — la création en dépend."""
	docs = magasins._docs(magasins._dump_le_plus_recent())
	doc = next((d for d in docs if d.get("_id") == "rules:vocations"), None) or {}
	return [(v["id"], v.get("label", v["id"]), v.get("blurb", "")) for v in doc.get("value") or [] if v.get("id")]


def entrees(vocs=None):
	"""PURE (hors lecture des vocations). Toutes les images à produire, tirages stables d'un rejeu à l'autre."""
	sortie = []
	for voc, label, blurb in (vocs if vocs is not None else vocations()):
		for race in LIGNEES:
			for sexe in SEXES:
				base = f"{voc}_{sexe.lower()}_{race}"
				for n in range(1, VARIANTES + 1):
					cle = f"{base}#{n}"
					rng = random.Random(zlib.crc32(cle.encode()))
					sortie.append({"key": cle, "voc": voc, "label": label, "blurb": blurb, "race": race,
								   "sexe": sexe, "base": base, "tirage": magasins.tirage_tenancier(rng),
								   "pelage": rng.choice(PELAGES), "queue": rng.choice(QUEUES),
								   "cornes": rng.choice(CORNES)})
	onis = [e for e in sortie if e["race"] == "oni"]
	for e, (couleur, texte) in zip(onis, repartir_teints(len(onis))):
		e["couleur"], e["teint"] = couleur, texte
	# Reprise (Auteur, 11/12/2026) : les 6 « blanc immaculé » du 1er lot sont sortis pâles ou clairs ;
	# gardés, et un portrait DE PLUS pour chacun, au blanc écrit sans ambiguïté possible.
	for e in [x for x in onis if x["couleur"] == "blanc immaculé"]:
		cle = e["base"] + "#blanc"
		rng = random.Random(zlib.crc32(cle.encode()))
		sortie.append({**e, "key": cle, "couleur": "blanc immaculé (reprise)", "teint": TEINT_BLANC_INSISTANT,
					   "tirage": magasins.tirage_tenancier(rng), "cornes": rng.choice(CORNES)})
	sortie += entrees_tenues(vocs)
	return sortie


def _sans_crane_rase(tirage, race, rng):
	"""Félin : jamais le crâne rasé (Auteur, 12/12/2026 — oreilles de chat sur un crâne nu : aucune
	référence trouvée, effet raté) ; la chevelure est retirée parmi les autres."""
	if race == "felin" and "rasé" in tirage[2]:
		tirage[2] = rng.choice([c for c in magasins.CHEVEUX if "rasé" not in c])
	return tirage


def entrees_tenues(vocs=None):
	"""PURE (hors lecture des vocations). Lot « tenues » : 1 portrait par vocation × Lignée × sexe."""
	sortie = []
	for voc, label, blurb in (vocs if vocs is not None else vocations()):
		for race in LIGNEES:
			for sexe in SEXES:
				base = f"{voc}_{sexe.lower()}_{race}"
				cle = f"{base}#{LOT_TENUES}"
				rng = random.Random(zlib.crc32(cle.encode()))
				variante = 0 if (race == "felin") == (sexe == "F") else 1
				tenue, couleur_habit, decor = (TENUES.get(voc) or [(None, None, None)] * 2)[variante]
				sortie.append({"key": cle, "voc": voc, "label": label, "blurb": blurb, "race": race,
							   "sexe": sexe, "base": base,
							   "tirage": _sans_crane_rase(magasins.tirage_tenancier(rng), race, rng),
							   "pelage": rng.choice(PELAGES), "queue": rng.choice(QUEUES),
							   "cornes": rng.choice(CORNES), "tenue": tenue, "couleur_habit": couleur_habit,
							   "decor": decor})
	onis = [e for e in sortie if e["race"] == "oni"]
	tiers = [(c, nb // 3, t) for c, nb, t in TEINTS_ONI]
	pool = []
	for couleur, nb, texte in tiers:
		for k in range(nb):
			texte_k = TEINT_BLANC_INSISTANT if couleur == "blanc immaculé" else texte.format(b=BASES[k % len(BASES)])
			pool.append((couleur, texte_k))
	assert len(pool) == len(onis), (len(pool), len(onis))
	random.Random(12122026).shuffle(pool)
	for e, (couleur, texte) in zip(onis, pool):
		e["couleur"], e["teint"] = couleur, texte
	return sortie


def _sujet(e):
	f = e["sexe"] == "F"
	if e["race"] == "felin":
		qui = "une Féline" if f else "un Félin"
		return (f"{qui}, d'une Lignée d'anthropes au corps entièrement humain — visage, mains, silhouette — à trois "
				f"détails près : des oreilles de chat posées haut sur le crâne, couvertes d'un léger duvet {e['pelage']} ; "
				f"des yeux de chat aux pupilles fendues ; {e['queue']}. Le VISAGE est entièrement HUMAIN : nez humain (pas de truffe, "
				f"pas de nez de chat rose ou triangulaire), bouche et lèvres humaines, aucune moustache de chat, peau du visage "
				f"humaine et nue, SANS pelage, rayures, taches ni marques de fourrure sur les joues, le front ou le nez. "
				f"Ce n'est pas un homme-chat ni un animal, c'est une personne")
	qui = "une Oni" if f else "un Oni"
	return (f"{qui}, d'une Lignée d'anthropes au corps entièrement humain, de carrure ordinaire, qui porte "
			f"{e['cornes']}, des cornes naturelles de couleur os ou corne brune ; {e['teint']}. "
			f"Ce n'est ni un démon ni un ogre géant : un visage humain, sans expression menaçante forcée")


def prompt_portrait(e):
	"""PURE. Prompt complet d'un portrait de création de personnage."""
	f = e["sexe"] == "F"
	il = "Elle" if f else "Il"
	age = magasins._accord(e["tirage"][0], f)
	traits = ", ".join(magasins._accord(t, f) for t in e["tirage"])
	if e.get("tenue"):
		return prompt_tenue(e, il, age, traits)
	return (f"Réalise l'image d'{_sujet(e)}. "
			f"{il} est {traits}. Vocation : {e['label'].lower()} — {e['blurb']} Sa tenue, son équipement et "
			f"sa posture le disent sans caricature, dans un monde médiéval fantastique. Format portrait vertical. "
			f"Son âge — {age} — doit se lire clairement : ne le vieillis pas. {il} est seul{'e' if f else ''} à "
			f"l'image : aucun autre personnage, ni à côté ni au loin. Cadrage de la tête à la taille ou aux genoux, "
			f"le visage bien lisible, regard vers le spectateur, sur un décor simple et flou (rue, campagne, salle). "
			f"Compose librement la lumière, la posture et les couleurs : cette personne doit avoir une allure qui "
			f"n'appartient qu'à elle. Aucun symbole religieux. Pas de texte visible. {magasins.STYLE_FR}")


def prompt_tenue(e, il, age, traits):
	"""PURE. Prompt du lot « tenues » : la tenue, la couleur et le décor du métier passent AVANT le style."""
	f = e["sexe"] == "F"
	return (f"Réalise l'image d'{_sujet(e)}. "
			f"{il} est {traits}. Vocation : {e['label'].lower()} — {e['blurb']} "
			f"TENUE, à rendre fidèlement, c'est elle qui dit le métier au premier regard : {e['tenue']}. "
			f"Couleurs dominantes de la tenue : {e['couleur_habit']} ; pas de vert ni de brun dominant si ces "
			f"couleurs ne sont pas citées, et pas de cape sauf si la tenue en mentionne une. "
			f"Décor, flou à l'arrière-plan : {e['decor']}. Format portrait vertical. "
			f"Son âge — {age} — doit se lire clairement : ne le vieillis pas. {il} est seul{'e' if f else ''} à "
			f"l'image : aucun autre personnage, ni à côté ni au loin, même flou. Cadrage de la tête à la taille "
			f"ou aux genoux, le visage bien lisible, regard vers le spectateur, posture propre à sa vocation. "
			f"Aucun symbole religieux. Pas de texte visible. {magasins.STYLE_FR} La palette chaude du style "
			f"s'applique à la lumière, jamais aux couleurs de la tenue indiquées plus haut.")


def _requete(e):
	r = magasins.requete_gemini(prompt_portrait(e))
	r["generationConfig"]["imageConfig"]["aspectRatio"] = RATIO
	return r


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": magasins.MODELE_GEMINI, "batch": None, "lots": [], "images": {}})


def compter():
	total = entrees()
	man = _manifeste()
	reste = [e for e in total if e["key"] not in man["images"]]
	print(f"{len(total)} portraits au total, {len(total) - len(reste)} déjà générés ; à générer : {len(reste)}, "
		  f"en lot ≈ {len(reste) * magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH:.2f} €")
	print("Peau des Oni :")
	print(f"dont lot « {LOT_TENUES} » : {sum(1 for e in total if e.get('tenue'))}")
	for couleur in [c for c, _nb, _t in TEINTS_ONI] + ["blanc immaculé (reprise)"]:
		par_sexe = {sx: sum(1 for e in total if e.get("couleur") == couleur and e["sexe"] == sx) for sx in SEXES}
		print(f"  {couleur:<24} {sum(par_sexe.values()):>3}  (F {par_sexe['F']}, M {par_sexe['M']})")
	os.makedirs(DOSSIER, exist_ok=True)
	with open(os.path.join(DOSSIER, "prompts.md"), "w", encoding="utf-8") as f:
		for e in total:
			f.write(f"## {e['key']}\n\n{prompt_portrait(e)}\n\n")
	print("prompts → " + os.path.relpath(os.path.join(DOSSIER, "prompts.md"), magasins.RACINE))


def _ecrire_requetes(man):
	restantes = [e for e in entrees() if e["key"] not in man["images"]]
	os.makedirs(DOSSIER, exist_ok=True)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for e in restantes:
			f.write(json.dumps({"key": e["key"], "request": _requete(e)}, ensure_ascii=False) + "\n")
	return len(restantes)


def _recuperer(man):
	par_cle = {e["key"]: e for e in entrees()}
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		e = par_cle.get(cle)
		if not e or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r)[:200]}")
			continue
		nom, motif = magasins._ecrire_image(DOSSIER_PORTRAITS, e["base"], part, set(man["images"].values()))
		if not nom:
			erreurs.append(f"{cle} : {motif}")
			continue
		man["images"][cle] = nom
		ecrites += 1
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(par_cle)} au total")
	for err in erreurs:
		print("  ✗", err)


def avancer():
	man = _manifeste()
	if man.get("batch"):
		statut = magasins.statut_lot(man["batch"])
		meta = statut.get("metadata") or statut
		etat = meta.get("state")
		print(man["batch"], "→", etat, "|", meta.get("batchStats"))
		if etat in magasins.ETATS_ECHOUES:
			print("⚠ Lot en échec : ses requêtes repartiront au prochain `avancer`.")
			man["lots"].append(man["batch"])
			man["batch"] = None
			_manifeste(man)
			return
		if etat not in magasins.ETATS_REUSSIS and not statut.get("done"):
			print("En cours : rejouer `avancer` plus tard.")
			return
		_recuperer(man)
	n = _ecrire_requetes(man)
	if not n:
		print("Terminé : tous les portraits sont générés.")
		return
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"portraits-lignees-archipel-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({n} requête(s)) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	p = argparse.ArgumentParser(description=__doc__)
	sous = p.add_subparsers(dest="commande", required=True)
	sous.add_parser("compter")
	sous.add_parser("avancer")
	a = p.parse_args()
	if a.commande == "compter":
		compter()
	else:
		avancer()


if __name__ == "__main__":
	main()
