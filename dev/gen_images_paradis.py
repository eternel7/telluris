#!/usr/bin/env python
# dev/gen_images_paradis.py
# Images de l'arc du Paradis (dev/gen_quetes_du_paradis.py, 22/12/2026) : UN lot Gemini (API batch, CLAUDE.md
# §22) — quatre archanges (1:1, fond uni → détourage → monsters/), six cartes de combat (16:9 → battle_maps/),
# les lieux de Rome et de la cité céleste (16:9 → towns/), les portraits (16:9 → pnj/). Règles : docs/prompts_images.md.
#
#   python dev/gen_images_paradis.py preparer   → dev/batch/paradis/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_paradis.py compter    → images restantes et coût estimé
#   python dev/gen_images_paradis.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_paradis.py refaire gabriel,trone → remet ces clés au prochain lot
#
# MÊME MOTEUR que dev/gen_images_hekla.py. Les noms viennent de `gen_quetes_du_paradis.IMAGES` (définitive) : une
# fois l'image au dépôt en .webp (convertir comme pour l'Hekla), relancer ce générateur — la provisoire en base lui
# cède. ⚠️ Une carte de combat refaite change de dessin : relever sa grille (`_PARVIS`, `_BALANCE`…) AVANT de la
# livrer, sinon on marche sur l'ancien tracé.

import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "paradis")
_monstre, _carte, _lieu, _portrait = H._monstre, H._carte, H._lieu, H._portrait

_spec = importlib.util.spec_from_file_location(
	"gen_quetes_du_paradis", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_quetes_du_paradis.py"))
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

PLATE = ", en format paysage large 16:9. "
CARTE = ", en format paysage large 16:9, vue de dessus. "
QUI = "d'un personnage de fantasy médiévale, format paysage large 16:9. "
SANS = " Aucun personnage, aucune croix, aucun symbole religieux."
OGRE = "à la peau au teint humain hâlé (ni verte, ni grise : ce n'est ni un orc ni un troll), "
CITE = "dans une cité de pierre claire posée au-dessus d'une mer de nuages, sans soleil visible"
# Traits communs d'un archange, du monstre au portrait.
TRAITS = {
	"gabriel": "un grand archange au visage jeune et égal, les cheveux châtains ras, deux longues ailes gris perle, une "
			   "armure légère d'acier clair sous un manteau de messager bleu pâle, un long rouleau de parchemin vierge",
	"raphael": "un archange au visage doux et fatigué, les cheveux gris noués, deux ailes couleur de blé, une armure de "
			   "cuir et de bronze aux manches retroussées, une aiguille et un long fil d'or",
	"uriel": "un archange mince au visage aigu, les cheveux noirs, deux ailes sombres au bord rougeoyant, une robe de "
			 "scribe par-dessus un plastron de cuivre, une flamme vive posée dans la paume gauche",
	"michel": "un archange de haute stature, le visage grave et fermé, les cheveux blonds coupés court, deux ailes blanches "
			  "immenses, une armure complète d'acier poli barrée d'une seule rayure profonde à l'épaule gauche",
}

# (clé, genre, id dans gen_quetes_du_paradis.IMAGES ou base de fichier, titre, prompt)
SOURCES = [
	("m_gabriel", "monstre", "gabriel", "Gabriel (recevoir)", _monstre(
		f"d'un être unique, isolé : {TRAITS['gabriel']}. Il tient le rouleau de la main gauche et une épée droite et fine de "
		"la droite, pointe basse, dans une posture d'annonce, sans colère.")),
	("m_raphael", "monstre", "raphael", "Raphaël (peser)", _monstre(
		f"d'un être unique, isolé : {TRAITS['raphael']}. Il porte une lourde masse de bronze sur l'épaule ; une entaille de son "
		"bras est déjà à demi recousue de fil d'or.", "vert vif")),
	("m_uriel", "monstre", "uriel", "Uriel (inscrire)", _monstre(
		f"d'un être unique, isolé : {TRAITS['uriel']}. Le feu descend le long de son épée ; il regarde le spectateur par-dessus "
		"la flamme, méfiant.", "vert vif")),
	("m_michel", "monstre", "michel", "Michel (envoyer)", _monstre(
		f"d'un être unique, isolé : {TRAITS['michel']}. Il est planté droit, une longue épée tenue à deux mains devant lui, "
		"pointe vers le sol, comme devant une porte.")),
	# ── Cartes de combat (30 × 17 cases) ──
	("c_parvis", "battlemap", P.PARVIS, "Le parvis où l'on reçoit", _carte(
		"d'un parvis céleste" + CARTE + "Des îles de dalles de pierre claire séparées par des vides de nuages blancs, reliées "
		"par des arches de pierre larges et plates : une grande esplanade en bas à gauche, une plate-forme en haut à gauche, "
		"une grande île au centre droit, une terrasse étroite en haut à droite d'où part un escalier. Lumière égale, sans "
		"ombre portée franche.")),
	("c_balance", "battlemap", P.BALANCE, "La salle où l'on pèse", _carte(
		"d'une grande salle à colonnes" + CARTE + "Au centre, un socle de pierre rond et vide ; contre les murs, des plateaux "
		"de balance en bronze empilés, dont un recousu au fil d'or. Dallage clair, piliers alignés laissant de larges allées, "
		"une porte au milieu du bord inférieur, une autre au milieu du bord supérieur.")),
	("c_registres", "battlemap", P.REGISTRES, "La galerie où l'on inscrit", _carte(
		"d'une galerie de scribes" + CARTE + "Des couloirs de rayonnages de pierre chargés de registres fermés, des alcôves aux "
		"écritoires, de l'encre fraîche renversée par endroits, un carrefour dégagé au centre. Une porte au milieu du bord "
		"inférieur, une autre au milieu du bord supérieur. Lueur de flammes basses.")),
	("c_envoi", "battlemap", P.ENVOI, "Les marches de l'envoi", _carte(
		"d'un sommet de rocher nu entouré de nuages" + CARTE + "Une ruine de guet aux murs bas, des dalles usées, un sentier qui "
		"arrive par le bas de la carte, et en haut à droite un escalier qui s'arrête net au bord du vide. Le bord du rocher est "
		"poli comme un seuil.")),
	("c_arene", "battlemap", P.ARENE, "L'arène du Colisée", _carte(
		"de l'arène du Colisée de Rome" + CARTE + "Un ovale de sable ratissé qui remplit la carte, bordé d'un haut mur de marbre, "
		"quatre trappes de bois fermées dans le sable, des herses de fer noir aux deux extrémités, une tache sombre mal "
		"ratissée dans un angle. Plein soleil.")),
	("c_contumace", "battlemap", P.SALLE_CONTUMACE, "Michel, devant la porte", _carte(
		"d'une esplanade de pierre claire au-dessus des nuages" + CARTE + "En haut, une porte monumentale fermée ; au milieu, un "
		"dallage nu ; contre un mur bas, un simple banc de bois. Des îlots de dalles brisées sur les côtés, du vide autour.")),
	# ── Rome ──
	("saint_ange", "lieu", P.SAINT_ANGE, "Le Château Saint-Ange", _lieu(
		"du Château Saint-Ange de Rome au bord du Tibre" + PLATE + "Un énorme tambour de pierre ocre, ancien tombeau devenu "
		"forteresse, un pont de pierre devant lui ; au sommet, la statue de bronze d'un ange qui rengaine une épée. Par une "
		"porte basse filtre la lumière bleutée d'une arche-portail. " + H.FOULE)),
	("audience", "lieu", P.AUDIENCE, "La salle d'audience", _lieu(
		"d'une salle ronde et haute dans une forteresse de Rome" + PLATE + "Une voûte nue, un siège de bois sombre, une table, un "
		"haut tabouret de greffier, deux grandes clés de fer pendues au mur, une fenêtre étroite sur un fleuve. " + H.SANS_CROIX
		+ SANS)),
	("pantheon", "lieu", P.PANTHEON, "Le Panthéon", _lieu(
		"de l'intérieur du Panthéon de Rome" + PLATE + "La coupole percée d'un œil, une colonne de lumière qui tombe sur le dallage "
		"et y dessine une arche-portail bleutée ; de grandes balances de chaque côté, des bagages qu'on pèse. " + H.FOULE)),
	("colisee", "lieu", P.COLISEE, "Le Colisée", _lieu(
		"du Colisée de Rome intact, vu depuis le bord du sable" + PLATE + "Quatre étages d'arcades, des gradins pleins, des loges de "
		"marbre dont une en plein soleil et d'autres sous des voiles tendus, des cages de fer noir sous les gradins. " + H.FOULE)),
	("bibliotheque", "lieu", P.BIBLIOTHEQUE, "La bibliothèque du Sénat", _lieu(
		"d'une bibliothèque romaine" + PLATE + "Des armoires de cèdre fermées par de grosses serrures, chacune ornée d'un blason sans "
		"texte ; sur une étagère ouverte, une place vide de la largeur d'un cahier ; poussière dorée dans un rai de lumière."
		+ SANS)),
	("louve", "lieu", P.GROTTE, "La grotte de la Louve", _lieu(
		"d'une grotte basse et habitée au flanc d'une butte de Rome" + PLATE + "Sur la paroi, une grande louve dessinée au charbon, "
		"repassée tant de fois qu'elle a pris du relief ; des manteaux de peau pendus à des chevilles, un sol creusé par l'usage, "
		"une petite lampe." + SANS)),
	("capitole", "lieu", P.CAPITOLE, "La porte du Capitole", _lieu(
		"d'une double porte de bronze immense, close, sous la butte du Capitole à Rome" + PLATE + "Hauts battants sans gond ni "
		"serrure, un aigle tenant la foudre gravé dessus ; un ciel d'orage léger ; une vingtaine d'oies blanches dans l'herbe "
		"devant." + SANS)),
	("antichambre", "lieu", P.ANTICHAMBRE, "L'antichambre de Marozia", _lieu(
		"de l'antichambre d'un vieux palais de Rome" + PLATE + "Des bancs de marbre le long des murs, des fresques de banquet dont les "
		"visages ont été repeints, un pupitre couvert de tablettes de cire, une tenture pourpre au fond." + SANS)),
	("cabinet", "lieu", P.CABINET, "Le cabinet de Marozia", _lieu(
		"d'un petit cabinet sans fenêtre dans un palais de Rome" + PLATE + "Une seule lampe, un seul siège, une table nue, et au mur un "
		"grand plan de ville dont tout un quartier, au bord du fleuve, est laissé en blanc." + SANS)),
	("basilique", "lieu", P.BASILIQUE, "La basilique Saint-Pierre", _lieu(
		"de l'intérieur d'une basilique romaine au dôme démesuré" + PLATE + "Une nef de garde et non de prière : des râteliers d'armes, "
		"des bancs de veille ; au centre, sous un dais de bronze torsadé, un large escalier qui descend. " + H.SANS_CROIX + SANS)),
	("necropole", "lieu", P.NECROPOLE, "La nécropole et le mur rouge", _lieu(
		"d'une rue de tombeaux antiques enterrée sous une basilique" + PLATE + "Au bout, un pan de mur enduit de rouge couvert de traces : "
		"une main soufflée à l'ocre, une louve au charbon, une petite lyre, et un arbre mort gravé profond que le rouge encadre "
		"comme un chambranle. Lueur d'une seule lampe posée au sol." + SANS)),
	("jerusalem", "lieu", P.JERUSALEM, "La commanderie du Temple, à Jérusalem", _lieu(
		"d'une salle voûtée de pierre blonde à Jérusalem" + PLATE + "Une arche-portail de lumière bleutée, de lourdes portes extérieures "
		"barrées de poutres, des lames de soleil brûlant par des fentes. " + H.SANS_CROIX + SANS)),
	("athenes", "lieu", P.ATHENES, "Le sanctuaire-portail d'Athènes", _lieu(
		"d'un sanctuaire de marbre à Athènes" + PLATE + "Des colonnes serrées comme une forêt, des chouettes peintes sur les linteaux, une "
		"arche-portail de lumière bleutée au centre, des portes de bronze closes au fond." + SANS)),
	("sainte_sophie", "lieu", P.SAINTE_SOPHIE, "Sainte-Sophie", _lieu(
		"de l'intérieur de Sainte-Sophie de Constantinople" + PLATE + "Une coupole immense qui semble posée sur la lumière ; le long des "
		"murs, une rangée d'arches-portails presque toutes éteintes, une seule allumée ; des mosaïques d'or sans figure ; de "
		"hautes portes de bronze closes." + SANS)),
	# ── La cité céleste ──
	("porte", "lieu", P.PORTE, "La porte de la cité céleste", _lieu(
		f"d'une esplanade {CITE}" + PLATE + "Un mur sans fin, une porte bien trop grande, entrouverte sur de la lumière ; devant elle, un "
		"simple banc de bois de portier." + SANS)),
	("trone", "lieu", P.TRONE, "La salle du trône", _lieu(
		"d'une salle ronde sans fenêtre, claire pourtant, dans une cité au-dessus des nuages" + PLATE + "Au centre, en haut de quelques "
		"marches, un trône de pierre nue, vide ; la poussière qui danse dans la lumière s'arrête net à son bord. Une impression "
		"d'attente très longue." + SANS)),
	("issue", "lieu", P.ISSUE, "L'issue dans la glace", _lieu(
		"d'un boyau de glace bleue qui monte droit" + PLATE + "Des parois polies, de la buée ; tout en haut, une lueur rouge de pierre "
		"chaude." + SANS)),
	# ── Portraits ──
	("p_isleifr", "portrait", P.ISLEIFR, "Ísleifr, archiviste de Reykjavik", _portrait(
		QUI + "Un vieux hobbit archiviste, rond, le crâne chauve bordé de boucles blanches, les doigts tachés d'encre, la main droite rougie enveloppée d'un linge humide au-dessus "
		"d'un bol d'eau. Il classe des registres scellés, légèrement décalé du centre, et regarde le spectateur avec prudence. Décor : "
		"les archives de pierre noire d'une commanderie d'Islande.")),
	("p_gregoire", "portrait", P.GREGOIRE, "Le pape Grégoire", _portrait(
		QUI + "Un elfe très âgé aux oreilles longues et pointues, droit et sec, un manteau blanc uni sur une armure usée de Templier, une "
		"clé de fer à la ceinture. Il est debout près d'une fenêtre étroite, légèrement décalé du centre, et dévisage le "
		"spectateur avec une attention inquiète. Décor : une salle ronde et nue. Aucune croix, aucune mitre, aucun symbole religieux.")),
	("p_hilaire", "portrait", P.HILAIRE, "Hilaire, greffier", _portrait(
		QUI + "Un vieux hobbit perché sur un très haut tabouret, les pieds dans le vide, écrivant sans regarder sa main, l'oreille tendue vers "
		"le plafond, l'air malicieux. Tenue : une robe de greffier brune. Décor : une salle voûtée.")),
	("p_othon", "portrait", P.OTHON, "Othon, sergent de Saint-Ange", _portrait(
		QUI + "Un nain sergent, barbe grise carrée, cotte de mailles, un registre sous le bras, une longue plume grise dépassant de sa manche. "
		"Il lève un œil soupçonneux vers le spectateur. Décor : la salle basse d'une forteresse, une arche-portail bleutée.")),
	("p_spiculus", "portrait", P.SPICULUS, "Spiculus, maître des jeux", _portrait(
		QUI + "Un ogre colossal vieillissant, " + OGRE + "le torse barré de cicatrices, un trousseau de clés de cage à la ceinture, la main sur un "
		"verrou. Il regarde le spectateur sans illusion. Décor : les cages de fer sous les gradins du Colisée.")),
	("p_cassia", "portrait", P.CASSIA, "Cassia, bibliothécaire du Sénat", _portrait(
		QUI + "Une elfe d'âge mûr, les cheveux cuivrés relevés, les manches épinglées, touchant du doigt la serrure d'une armoire de cèdre, le "
		"regard vif et ironique. Décor : une bibliothèque d'armoires fermées.")),
	("p_fabia", "portrait", P.FABIA, "Fabia, gardienne de la grotte", _portrait(
		QUI + "Une hobbite d'une trentaine d'années, trapue, un manteau de peau sur les épaules, les doigts noirs de charbon, devant une louve "
		"dessinée sur la roche, l'air franc. Décor : une grotte basse éclairée d'une lampe.")),
	("p_junia", "portrait", P.JUNIA, "Junia, gardienne des oies", _portrait(
		QUI + "Une femme humaine d'une cinquantaine d'années, le visage hâlé et tranquille, un tablier plein de grain, assise au milieu de ses "
		"oies blanches. Décor : de hauts battants de bronze sous une butte, un ciel d'orage léger.")),
	("p_alberic", "portrait", P.ALBERIC, "Albéric, secrétaire de Marozia", _portrait(
		QUI + "Un ogre en robe de secrétaire impeccable, " + OGRE + "le crâne lisse, alignant de minuscules tablettes de cire sur un pupitre trop "
		"petit pour lui, l'air d'une patience infinie. Décor : une antichambre de marbre.")),
	("p_marozia", "portrait", P.MAROZIA, "Marozia, senatrix", _portrait(
		QUI + "Une femme humaine de quarante-six ans, le visage fin et immobile, les cheveux noirs striés d'un fil gris, une robe sombre bordée de "
		"pourpre, un anneau lourd, un stylet à la main. Elle lève les yeux vers le spectateur comme on évalue un outil. Décor : "
		"un cabinet sans fenêtre, une seule lampe.")),
	("p_petronille", "portrait", P.PETRONILLE, "Pétronille, doyenne de la garde", _portrait(
		QUI + "Une très vieille naine sans barbe, les cheveux blancs tressés court, assise en travers d'un escalier, une hache sur les genoux et un "
		"tricot par-dessus la hache, le regard droit. Tenue : une tunique usée de Templière, sans aucune croix. Décor : un dais de "
		"bronze dans une basilique.")),
	("p_acca", "portrait", P.ACCA, "Acca, gardienne de la nécropole", _portrait(
		QUI + "Une elfe pâle en manteau de peau, une lampe tenue basse, le visage tourné vers le spectateur mais le corps placé devant un mur rouge "
		"qu'elle cache à demi. Décor : une rue de tombeaux souterraine.")),
	("p_pierre", "portrait", P.PIERRE, "Saint Pierre, le portier", _portrait(
		QUI + "Un vieil homme robuste aux mains de pêcheur, barbe blanche courte, robe de laine simple, deux grandes clés à la ceinture, l'une "
		"brillante d'usage, l'autre neuve, un grand livre ouvert sur les genoux, tourné de façon à n'en montrer que la tranche. Il est "
		"assis sur un banc de bois devant une porte immense. Aucune auréole, aucune croix.")),
	*[(f"p_{c}", "portrait", pid, f"{nom} (portrait)", _portrait(
		QUI + f"{TRAITS[c][0].upper()}{TRAITS[c][1:]}. {geste} Décor : {CITE}. Aucune auréole, aucune croix."))
	  for c, pid, nom, geste in (
		("gabriel", P.GABRIEL, "Gabriel", "Il relit son rouleau, décalé du centre, et lève les yeux, perplexe."),
		("raphael", P.RAPHAEL, "Raphaël", "À genoux, il recoud un plateau de balance et se tourne vers le spectateur."),
		("uriel", P.URIEL, "Uriel", "Il lit un registre à la lueur de sa paume, l'œil en coin vers le spectateur."),
		("michel", P.MICHEL, "Michel", "Il se tient immobile devant une porte, l'épée au fourreau."))],
	("p_metatron", "portrait", P.METATRON, "Métatron, la Voix", _portrait(
		QUI + "Une haute figure de lumière douce au visage d'homme sans âge, d'innombrables ailes étagées autour de lui, chacune parcourue de fines "
		"rainures lumineuses abstraites (de simples traits, aucune lettre). Il est tourné de trois quarts vers un trône vide au "
		"second plan ; une de ses mains est refermée, comme sur un outil absent. Décor : une salle ronde et claire. Aucune auréole, "
		"aucune croix.")),
]


def _base(source):
	"""Base de fichier : celle qu'attend le générateur de l'arc (sans `01.webp`), ou le slug d'une espèce."""
	return P.IMAGES[source][0].rsplit("01.", 1)[0] if source in P.IMAGES else source


ENTREES = [(cle, genre, _base(source), titre, prompt) for cle, genre, source, titre, prompt in SOURCES]


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	attendues = {d.rsplit("01.", 1)[0] for d, p in P.IMAGES.values() if d != p}
	manquantes = attendues - {v["base"] for v in e.values()}
	assert not manquantes, f"image attendue sans prompt : {sorted(manquantes)}"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(H.BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images de l'arc du Paradis — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_paradis.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for genre, titre in (("monstre", "Monstres (1:1, fond uni à détourer)"), ("battlemap", "Cartes de combat (16:9)"),
						 ("lieu", "Lieux (16:9)"), ("portrait", "Portraits (16:9)")):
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
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/paradis/echecs/{nom}", "motif": motif, "lot": man["batch"]})


def rediriger():
	"""Globales du moteur de l'Hekla → ce lot (dossier, entrées, échecs)."""
	H.DOSSIER = DOSSIER
	for nom, fichier in (("PROMPTS", "prompts.json"), ("PROMPTS_MD", "prompts.md"), ("MANIFESTE", "manifeste.json"),
						 ("REQUETES", "requetes.jsonl"), ("BRUTES", "brutes"), ("ECHECS", "echecs")):
		setattr(H, nom, os.path.join(DOSSIER, fichier))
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
		raise SystemExit("Usage : gen_images_paradis.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
