#!/usr/bin/env python
# dev/gen_images_influence_reykjavik.py
# Images de l'influence à Reykjavik (dev/gen_influence_reykjavik.py) : portraits des personnalités neuves (Auteur,
# 08/12/2026 : chaque personnalité a le sien, sauf le chef de la pègre, jamais vu), des intermédiaires neufs, et
# des quatre lieux neufs ; plus, sur la marge du lot (25 images au plus), les portraits des quatre personnalités
# neuves de Lutècia (dev/gen_influence_lutecia.IDENTITES). Lot Gemini (batch, −50 %).
# Règles : docs/prompts_images.md (« Réalise l'image de… », style en entier, aucun nom propre dans un prompt).
#
#   python dev/gen_images_influence_reykjavik.py preparer   → dev/batch/influence_reykjavik/prompts.json + prompts.md
#   python dev/gen_images_influence_reykjavik.py compter    → images restantes et coût estimé
#   python dev/gen_images_influence_reykjavik.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#
# Sortie : templates/resources/pnj/<base>.webp (portraits) et templates/resources/towns/<base>.webp (lieux).
# Une image déjà présente n'est jamais écrasée : elle part dans dev/batch/influence_reykjavik/anciennes/.

import base64
import io
import json
import os
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
DOSSIER = os.path.join(RACINE, "dev", "batch", "influence_reykjavik")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")
PLAFOND = 25  # images autorisées pour ce lot par l'Auteur (08/12/2026)

# docs/prompts_images.md § 0.1 bis (portraits) et § 0.1 (lieux), écrits en entier.
STYLE_PORTRAIT = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
				  "peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse relevée de touches "
				  "de couleurs vives, proportions crédibles ; pas une photographie. Image entièrement dépourvue "
				  "d'écriture : aucun nom, aucune lettre, aucune signature, aucun monogramme, aucun filigrane, aucune "
				  "enseigne lisible.")
STYLE_LIEU = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
			  "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
			  "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
			  "aucun filigrane.")
# § 0.2 : phrase de l'Auteur telle quelle, puis la répartition égale (consigne du 10/10/2026).
FOULE = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation. Ils sont en "
		 "proportions égales, chacun différent par l'âge, la carrure, les cheveux et la tenue ; les ogres ont un teint "
		 "de peau humain, jamais vert, ni orcs ni trolls ; les nains et les hobbits sont à hauteur d'enfant.")
CAD = "Il se tient légèrement décalé du centre et regarde droit vers le spectateur."
CAD_F = "Elle se tient légèrement décalée du centre et regarde droit vers le spectateur."
ISLE = ("dans une cité fortifiée nordique d'un monde médiéval fantastique, au bord d'une baie froide où montent les "
		"fumées de sources chaudes, sur une île volcanique aux montagnes enneigées ; maisons aux toits de tourbe")
LUTECE = "dans la capitale d'un monde médiéval fantastique, une grande cité fortifiée au bord d'un fleuve"
OGRE = "au teint de peau humain, jamais vert, ni orc ni troll"


def _portrait(sujet, decor, f=False, ville=ISLE):
	return (f"Réalise l'image du portrait illustré d'un personnage de fantasy médiévale, format paysage large 16:9, "
			f"{ville}. {sujet} {CAD_F if f else CAD} Décor : {decor} {STYLE_PORTRAIT}")


def _lieu(scene):
	return f"Réalise l'image {scene} {FOULE} {STYLE_LIEU}"


# base de fichier : (titre, prompt) — les bases sont celles de dev/gen_influence_reykjavik.PORTRAITS / IMAGES_LIEUX
# et de dev/gen_influence_lutecia.IDENTITES (verrouillé par tests/test_influence_reykjavik.py).
PORTRAITS = {
	# ── Personnalités de Reykjavik ──
	"gouverneur_nain_m_reykjavik01": ("Gouverneur de Reykjavik", _portrait(
		"Un nain d'une soixantaine d'années, à hauteur d'un enfant de dix ans, large d'épaules, la barbe rousse "
		"grisonnante tressée en une seule natte épaisse, le regard tourné un peu de côté comme s'il écoutait quelque "
		"chose au loin. Manteau de laine bleu sombre bordé de fourrure, une broche d'argent ronde à l'épaule, une "
		"lourde ceinture de cuir. Il se tient près d'un haut-siège de bois sculpté.",
		"une longue halle de bois au foyer central, deux piliers sculptés de motifs entrelacés encadrant un "
		"haut-siège ; par une porte ouverte, une baie grise où montent des colonnes de vapeur.")),
	"diseur_de_loi_hobbit_m_reykjavik01": ("Diseur de la loi (Althing)", _portrait(
		"Un hobbit d'une cinquantaine d'années, à hauteur d'un enfant de huit ans, cheveux bruns bouclés coupés "
		"court, visage rond et rasé, des yeux vifs de lettré. Tunique de laine verte, un manteau gris attaché par une "
		"fibule, les pieds nus et velus sur la roche. Il est debout sur un gros rocher plat pour qu'on le voie, une "
		"main levée comme pour réciter.",
		"une plaine de lave moussue fendue par une longue faille de roche noire, des tentes et des huttes de "
		"tourbe au loin, une rivière claire ; des silhouettes floues assises sur l'herbe écoutent.")),
	"commandeur_humain_m_hallgrimskirkja01": ("Commandeur des Templiers de la Hallgrímskirkja", _portrait(
		"Un humain d'une quarantaine d'années, grand et sec, aux oreilles rondes d'humain, cheveux blonds coupés au "
		"bol, barbe courte, une ride de calme entre les sourcils. Il porte un surcot de Templier blanc, sans "
		"emblème, sur une cotte de mailles, une hallebarde à la main, appuyée au sol. Il regarde par une meurtrière une colline "
		"verte, sans regarder derrière lui l'arche de lumière.",
		"sous de hautes voûtes de pierre grise à colonnes, une arche de lumière dorée floue à l'arrière-plan ; par "
		"une meurtrière, une colline verte sous un ciel clair.")),
	"architecte_elfe_m_reykjavik01": ("Architecte en chef de Reykjavik", _portrait(
		"Un elfe d'âge indéfinissable, mince, aux longs cheveux châtains tirés en arrière, aux oreilles pointues, au "
		"front haut de savant. Robe d'atelier gris sombre sous un manteau de laine, des tablettes de cire à la "
		"ceinture. Il tient un compas de bronze et un rouleau couvert de cotes, le regard posé sur une arche de "
		"pierre.",
		"un atelier sous une haute tour de pierre grise : une table chargée de plans d'arches, de gabarits de "
		"basalte en colonnes, d'instruments de mesure ; une lumière froide tombe d'une fenêtre étroite.")),
	"grand_marchand_hobbit_m_reykjavik01": ("Grand marchand (soufre et morue)", _portrait(
		"Un hobbit d'une quarantaine d'années, à hauteur d'un enfant de huit ans, robuste, les joues rougies par le "
		"vent de mer, les cheveux blond paille ébouriffés, un sourire de négociant. Tunique de laine teinte d'un "
		"rouge profond, un manteau doublé de peau de phoque, une bourse de cuir et une petite balance à la ceinture. "
		"Il soupèse un morceau de soufre jaune vif dans sa paume.",
		"un quai de bois sur une baie froide : tonneaux, ballots de morue séchée empilés, caisses de soufre jaune, un "
		"navire à coque claire amarré, des fumées de sources au loin.")),
	"godi_ogre_m_reykjavik01": ("Goði du Hof des Sources", _portrait(
		f"Un ogre massif d'une cinquantaine d'années, {OGRE}, deux petits crocs pointant de la lèvre inférieure, de "
		"longs cheveux gris nattés, une barbe grise. Manteau de laine épaisse brun sombre jeté sur les épaules, un "
		"anneau de fer passé au bras, un collier de dents. Il tient le pan de son manteau comme s'il allait s'en "
		"couvrir la tête, le regard grave.",
		"l'intérieur d'un temple de bois sombre : des poteaux sculptés de visages, un autel de pierre portant un "
		"anneau de fer et un bol de bronze, la vapeur d'une source chaude entrant par la porte.")),
	"chef_ulfhednar_ogre_m_reykjavik01": ("Chef des Ulfheðnar", _portrait(
		f"Un ogre colossal d'une quarantaine d'années, {OGRE}, au crâne épais et chauve, aux sourcils lourds, la "
		"barbe noire hirsute, des petits crocs pointant de la lèvre inférieure. Il porte une peau de loup entière "
		"sur les épaules, la tête du loup en capuchon rejeté en arrière, une hache de chasse à la ceinture. Il "
		"sourit à demi, comme quelqu'un qui compose un vers.",
		"une lande volcanique sous un ciel bas, de la mousse sur la lave noire, des montagnes enneigées au loin ; "
		"une carcasse de bête sauvage floue à ses pieds.")),
	# ── Intermédiaires de Reykjavik ──
	"intendante_humaine_f_halle_d_ingolfur01": ("Intendante de la Halle d'Ingólfur (gouverneur)", _portrait(
		"Une grande femme humaine d'une trentaine d'années, aux oreilles rondes d'humain, d'une beauté froide, aux "
		"cheveux blond paille très longs noués deux fois sur la nuque. Robe de laine bleu sombre, un tablier brodé, "
		"un lourd trousseau de clés à la ceinture. Elle tient un tisonnier de fer près des braises, le regard "
		"pénétrant.",
		"l'intérieur d'une longue halle au toit de tourbe, un foyer long où rougeoient des braises, deux piliers de "
		"bois sculptés encadrant un siège vide.", f=True)),
	"conseiller_de_loi_nain_m_reykjavik01": ("Conseiller de loi (Althing)", _portrait(
		"Un nain âgé, à hauteur d'un enfant de dix ans, au visage entièrement imberbe, ce qui est rare et se "
		"remarque, les cheveux blancs coupés court, le regard rusé et patient. Tunique de laine brune, un manteau "
		"gris. Il déplace d'un doigt des bâtonnets de bois gravés d'encoches, rangés en petits tas sur une table.",
		"l'intérieur d'une halle de bois sombre, une table basse couverte de bâtonnets gravés, une lampe à huile, "
		"une tapisserie sans motif lisible au mur.")),
	"chancelier_hobbit_m_hallgrimskirkja01": ("Chancelier de la commandeure des Paladins", _portrait(
		"Un hobbit trapu d'une quarantaine d'années, à hauteur d'un enfant de huit ans, cheveux noirs bouclés, "
		"visage tanné par les routes. Paladin en tunique blanche passée sur une veste de peau de mouton, un sceau "
		"de bronze au cou. Il tient une carte de l'île usée jusqu'à la trame et un fer à cheval.",
		"une salle de pierre grise sous une haute tour : une caisse de fers à cheval, des cartes de routes "
		"épinglées, des lances au râtelier, une fenêtre sur des montagnes enneigées.")),
	"greffier_humain_m_hallgrimskirkja01": ("Greffier de l'Architecte en chef (« Oddi des étoiles »)", _portrait(
		"Un humain maigre d'une cinquantaine d'années, aux oreilles rondes d'humain, au cou tanné et ridé, les "
		"cheveux gris en désordre, les yeux plissés de qui regarde souvent l'horizon. Vêtements de laine grise "
		"rapiécés, un carnet de cuir sur les genoux, un morceau de charbon entre les doigts. Il est assis sous une "
		"meurtrière où tombe un rai de soleil.",
		"le haut d'une tour de pierre grise : une meurtrière ouverte sur la mer et l'horizon, des encoches gravées "
		"sur le rebord, l'ombre d'une colonne sur le dallage.")),
	"facteur_ogre_m_comptoir_de_l_esja01": ("Facteur du grand marchand (Comptoir de l'Esja)", _portrait(
		f"Un ogre de haute taille d'une quarantaine d'années, {OGRE}, le visage rougi par le vent de mer, de petits "
		"crocs pointant de la lèvre inférieure, les cheveux roux noués, une barbe courte. Tunique de laine épaisse, "
		"un manteau de marin goudronné. Il tient une liste sur une tablette de bois et compte des tonneaux.",
		"un comptoir de négoce en bois : des tonneaux marqués de simples traits, des ballots de morue séchée, des "
		"caisses de soufre, une balance à fléau ; par la porte, une baie froide et des mâts.")),
	"gydja_elfe_f_hof_des_sources01": ("Gyðja du Hof des Sources", _portrait(
		"Une elfe âgée, mince, aux oreilles pointues, aux longues tresses blanches serrées dans un fil rouge, le "
		"visage serein et ridé. Robe de laine écrue, un collier de perles d'ambre, un manteau sombre. Elle essuie "
		"un bol de bronze avec un pan de sa manche.",
		"l'intérieur d'un temple de bois sombre : des poteaux sculptés de visages, un autel de pierre, un anneau de "
		"fer, de la vapeur qui entre par la porte.", f=True)),
	"ulfhedinn_elfe_m_reykjavik01": ("Ulfheðinn, ami du chef des chasseurs", _portrait(
		"Un elfe élancé à l'âge indéfinissable, aux oreilles pointues, aux cheveux châtains tressés, au regard "
		"calme de chasseur. Une peau de loup sur les épaules, la tête du loup en capuchon, des vêtements de cuir. Il "
		"tient un racloir de fer devant une peau tendue sur un cadre de bois.",
		"une salle basse enfumée : des crânes de bêtes pendus aux poutres, chacun marqué d'une entaille, des peaux "
		"de loup sur les bancs, un feu de tourbe.")),
	"receleur_hobbit_m_grottes_du_hraun01": ("Receleur des proscrits (Grottes du Hraun)", _portrait(
		"Un hobbit maigre d'une trentaine d'années, à hauteur d'un enfant de huit ans, l'air somnolent et bavard, "
		"des cheveux bruns emmêlés sous un capuchon de laine roussi. Vêtements de laine usés et rapiécés, une peau "
		"de phoque sur les épaules. Il fait rôtir un poisson au bout d'un bâton.",
		"l'entrée d'un tunnel de lave noire, des glaçons pendus à la voûte, un petit feu, au loin une ville aux "
		"fumées blanches dans la brume.")),
	# ── Personnalités de Lutècia (marge du lot) ──
	"prevot_humain_m_lutecia01": ("Prévôt de Lutècia", _portrait(
		"Un humain d'une cinquantaine d'années, aux oreilles rondes d'humain, au visage carré et rasé, aux cheveux "
		"gris coupés court, le regard d'un homme qui écoute plus qu'il ne parle. Robe longue d'écarlate sombre "
		"bordée de fourrure grise, une chaîne d'office en or sur la poitrine, un bonnet de velours noir. Il tient un "
		"rouleau scellé de cire.",
		"une salle du conseil voûtée, portée par des piliers trapus : une longue table de chêne entourée de cinq "
		"sièges, une fenêtre à meneaux sur une place pavée au bord d'un fleuve.", ville=LUTECE)),
	"commandeur_ogre_m_montmartre01": ("Commandeur des Paladins de Montmartre", _portrait(
		f"Un ogre massif d'une cinquantaine d'années, {OGRE}, deux petits crocs pointant de la lèvre inférieure, le "
		"crâne rasé, une barbe grise courte, des cicatrices de griffes sur une joue. Paladin en tunique ivoire sur "
		"une armure de plates, une grande lance à la main, un manteau de voyage poussiéreux.",
		"le haut d'une butte au-dessus d'une grande ville : une baliste pointée vers le ciel, des paladins flous à "
		"l'entraînement, une route qui s'enfuit vers l'horizon.", ville=LUTECE)),
	"architecte_en_chef_hobbit_f_cour_des_arches01": ("Architecte en chef de la Cour des Arches", _portrait(
		"Une hobbit d'une soixantaine d'années, à hauteur d'un enfant de huit ans, aux cheveux blancs bouclés relevés "
		"en chignon, des lunettes de corne sur le nez, le regard vif et exigeant. Robe d'atelier bleu ardoise "
		"tachée de poussière de pierre, un tablier de cuir. Elle tient une équerre de bronze et un plan d'arche.",
		"une grande cour à arcades de pierre blonde : des maquettes d'arches et de voûtes, des plans épinglés aux "
		"piliers, une lumière dorée.", f=True, ville=LUTECE)),
	"maitre_hanse_elfe_m_lutecia01": ("Maître de la Hanse de l'eau", _portrait(
		"Un elfe élancé à l'âge indéfinissable, aux oreilles pointues, aux longs cheveux argentés noués d'un ruban "
		"bleu, l'air affable et calculateur. Riche robe de drap bleu sombre, une grande broche d'argent en forme de "
		"nef sur la poitrine, des bagues aux doigts. Il tient une taille de bois entaillée.",
		"un comptoir de négoce au bord d'un fleuve : ballots, tonneaux, une balance à fléau ; par la porte ouverte, "
		"des bateaux plats amarrés à une grève de sable.", ville=LUTECE)),
}
LIEUX = {
	"halle_d_ingolfur_reykjavik01": ("La Halle d'Ingólfur (siège du gouverneur)", _lieu(
		"de l'intérieur d'une longue halle nordique, format paysage large 16:9 : murs de bois sombre, toit de tourbe "
		"porté par deux rangées de poteaux, un foyer long au milieu où rougeoient des braises, des bancs couverts "
		"de peaux. Au fond, deux grands piliers de bois sculptés de motifs entrelacés encadrent un haut-siège vide. "
		"Des boucliers ronds sans emblème aux murs, des lampes à huile, la fumée qui monte vers un trou du toit. "
		"Lumière chaude du feu, et par la porte ouverte, la lumière grise d'une baie froide.")),
	"hof_des_sources_reykjavik01": ("Le Hof des Sources (temple)", _lieu(
		"d'un temple nordique de bois sombre, format paysage large 16:9, au bord d'une source chaude qui fume dans "
		"l'air froid : murs de planches verticales, toit de tourbe herbeux, porte encadrée de poteaux sculptés de "
		"visages. Devant, un autel de pierre plat portant un anneau de fer et un bol de bronze ; des fidèles "
		"apportent des offrandes. Montagnes enneigées au loin, ciel pâle du matin.")),
	"salle_des_ulfhednar_reykjavik01": ("La Salle des Ulfheðnar (chasseurs)", _lieu(
		"de l'intérieur d'une salle basse de chasseurs nordiques, format paysage large 16:9 : poutres noircies de "
		"fumée où pendent des crânes de bêtes sauvages, chacun marqué d'une entaille ; des peaux de loup tendues sur "
		"des cadres de bois, des haches et des épieux au râtelier, un feu de tourbe. Des chasseurs portent des peaux "
		"de loup sur les épaules, la tête du loup en capuchon. Lumière orangée du feu, odeur de fumée et de cuir.")),
	"grottes_du_hraun_reykjavik01": ("Les Grottes du Hraun (le jour)", _lieu(
		"d'un champ de lave noire couvert de mousse, format paysage large 16:9, à l'écart d'une ville nordique dont "
		"on devine au loin les fumées blanches : l'entrée d'un large tunnel de lave à demi effondré, des abris de "
		"pierres sèches et de peaux bâtis dans les cavités, du linge qui sèche, une marmite sur un feu. Des "
		"proscrits en vêtements usés, méfiants. Ciel gris et bas, neige en plaques.")),
	"grottes_du_hraun_reykjavik02": ("Les Grottes du Hraun (la nuit)", _lieu(
		"de l'intérieur d'un tunnel de lave noire la nuit, format paysage large 16:9 : des glaçons pendent de la "
		"voûte, des feux éclairent des ballots et des caisses qu'on échange à voix basse, des gens de la ville en "
		"manteaux propres côtoient des proscrits en peaux, quelques éclats jaunes comme du miel brillent dans une "
		"boîte ouverte. Lumière orangée des feux, ombres longues, fumée.")),
}
TOUT = {**PORTRAITS, **LIEUX}
DOSSIER_DE = {b: (magasins.DOSSIER_TOWNS if b in LIEUX else magasins.DOSSIER_PNJ) for b in TOUT}
assert all(p.startswith("Réalise l'image") for _, p in TOUT.values())
assert len(TOUT) <= PLAFOND, f"{len(TOUT)} images > plafond {PLAFOND}"


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump({b: {"titre": t, "prompt": p} for b, (t, p) in TOUT.items()}, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Influence à Reykjavik (+ personnalités de Lutècia) — {len(TOUT)} prompts (Gemini, lot)", ""]
	for b, (t, p) in TOUT.items():
		lignes += [f"**`{b}` — {t}**", "```", p, "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(TOUT)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


def _manifeste(nouveau=None):
	os.makedirs(DOSSIER, exist_ok=True)
	if nouveau is not None:
		with open(MANIFESTE, "w", encoding="utf-8") as f:
			json.dump(nouveau, f, ensure_ascii=False, indent="\t")
		return nouveau
	if os.path.exists(MANIFESTE):
		with open(MANIFESTE, encoding="utf-8") as f:
			return json.load(f)
	return _manifeste({"modele": magasins.MODELE_GEMINI, "batch": None, "lots": [], "images": {}, "echecs": []})


def compter():
	rest = [b for b in TOUT if b not in _manifeste()["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(TOUT)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image, "
		  f"modèle {magasins.MODELE_GEMINI})")


def _recuperer(man):
	os.makedirs(ANCIENNES, exist_ok=True)
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in TOUT or cle in man["images"]:
			continue
		if not part:
			erreurs.append(f"{cle} : {json.dumps(r.get('error') or r, ensure_ascii=False)[:300]}")
			man["echecs"].append({"cle": cle, "lot": man["batch"]})
			continue
		octets = base64.b64decode(part["inlineData"]["data"])
		rejet = magasins.image_degeneree(*magasins._mesures(octets))
		if rejet:
			erreurs.append(f"{cle} : image {rejet}")
			man["echecs"].append({"cle": cle, "motif": rejet, "lot": man["batch"]})
			continue
		cible = os.path.join(DOSSIER_DE[cle], cle + ".webp")
		if os.path.exists(cible):  # jamais d'écrasement : l'ancienne version est gardée
			n = 1
			while os.path.exists(os.path.join(ANCIENNES, f"{cle}_v{n}.webp")):
				n += 1
			shutil.move(cible, os.path.join(ANCIENNES, f"{cle}_v{n}.webp"))
		Image.open(io.BytesIO(octets)).convert("RGB").save(cible, "WEBP", quality=85)
		man["images"][cle] = cle + ".webp"
		ecrites += 1
		print("  ✓", cle + ".webp")
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(TOUT)} au total")
	for e in erreurs:
		print("  ✗", e)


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
		return
	rest = [b for b in TOUT if b not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	soumises = sum(1 for e in man["echecs"]) + len(man["images"])
	if soumises + len(rest) > PLAFOND:
		raise SystemExit(f"Plafond de {PLAFOND} images atteint ({soumises} déjà payées) : demander à l'Auteur.")
	os.makedirs(DOSSIER, exist_ok=True)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for b in rest:
			f.write(json.dumps({"key": b, "request": magasins.requete_gemini(TOUT[b][1])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-influence-reykjavik-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_influence_reykjavik.py preparer|compter|avancer")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
