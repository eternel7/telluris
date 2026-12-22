#!/usr/bin/env python
# dev/gen_images_yggdrasil.py
# Images de l'arc d'Yggdrasil (dev/gen_quetes_d_yggdrasil.py, 22/12/2026) : UN lot Gemini (API batch, CLAUDE.md § 22) —
# quatre gardiens (1:1, fond uni → détourage → monsters/), quatre cartes de combat (16:9 → battle_maps/), sept lieux
# (16:9 → towns/), les portraits (16:9 → pnj/). Règles : docs/prompts_images.md.
#
#   python dev/gen_images_yggdrasil.py preparer   → dev/batch/yggdrasil/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_yggdrasil.py compter    → images restantes et coût estimé
#   python dev/gen_images_yggdrasil.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_yggdrasil.py refaire thrymr,hlidskjalf → remet ces clés au prochain lot
#
# MÊME MOTEUR que dev/gen_images_paradis.py. ⚠️ Carte de combat neuve = grille à relever (`_COL`, `_RIVE`, `_BIFROST`,
# `_RACINE`) et portes à reposer (`PORTES`) AVANT de la livrer. ⚠️ Les cinq portraits du vieil homme borgne montrent
# le MÊME visage (`BORGNE`) : c'est l'image, jamais le texte, qui le dit. L'œil manque à DROITE de l'image, comme chez
# Gangleri (Uppsala) ; Gagnráðr a été retourné en miroir pour cela.

import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "yggdrasil")
_monstre, _carte, _lieu, _portrait = H._monstre, H._carte, H._lieu, H._portrait

_spec = importlib.util.spec_from_file_location(
	"gen_quetes_d_yggdrasil", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_quetes_d_yggdrasil.py"))
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

PLATE = ", en format paysage large 16:9. "
CARTE = ", en format paysage large 16:9, vue de dessus. "
QUI = "d'un personnage de fantasy médiévale, format paysage large 16:9. "
SANS = " Aucune croix, aucun symbole religieux."
VIDE = " La scène est entièrement vide de personnages."
BORGNE = ("un vieil homme humain au visage long et creusé, aux longs cheveux gris, à la barbe grise fendue, un seul œil bleu très clair, à "
		  "gauche de l'image ; à droite de l'image, la paupière close sur une orbite vide ; ")
THRYMR = ("un géant de givre colossal et trapu, à la peau bleu gris couverte de plaques de glace, à la barbe faite de glaçons, l'air "
		  "bourru et un peu vexé, vêtu de fourrures blanches")
GARM = ("un chien monstrueux, long et maigre, au poil gris cendre, aux yeux pâles, les crocs jaunes et fendus, tout le poitrail et les "
		"pattes avant teints de rouge sombre")
HEIMDALL = ("un guerrier divin au teint très clair, grand et droit, aux cheveux blonds presque blancs, aux dents d'or visibles, en armure "
			"d'écailles d'argent, un grand cor de bronze recourbé à la hanche")
NIDHOGGR = ("un immense serpent-dragon aux écailles noires mates, aux courtes ailes repliées contre le corps, à la gueule longue, des fibres "
			"de bois vert prises entre les crocs")

# Image jointe à la requête (chemin sous templates/resources) : même visage, même bête.
REFERENCES = {
	"p_garm": "monsters/garm_transparent.webp",
	"p_heimdall": "monsters/heimdall_transparent.webp",
	"p_vegtam": "pnj/grimnir_yggdrasil01.webp",
	"p_odin": "pnj/grimnir_yggdrasil01.webp",
}

SOURCES = [
	("m_thrymr", "monstre", "thrymr", "Þrymr", _monstre(f"de Þrymr (une seule créature, isolée) : {THRYMR}, une masse de glace brute à la main, prêt à frapper.")),
	("m_garm", "monstre", "garm", "Garm", _monstre(f"de Garm (une seule créature, isolée) : {GARM}, dressé, babines relevées.", fond="vert")),
	("m_heimdall", "monstre", "heimdall", "Heimdall", _monstre(f"de Heimdall (une seule créature, isolée) : {HEIMDALL}, une longue épée nue à la main.")),
	("m_nidhoggr", "monstre", "nidhoggr", "Níðhöggr", _monstre(f"de Níðhöggr (une seule créature, isolée) : {NIDHOGGR}, lové, la tête dressée.")),

	("c_col", "battlemap", P.COL, "Le col de Jötunheim", _carte(
		"d'une carte de combat : un col de montagne enneigé" + CARTE + "Grand replat de neige tassée d'un bord à l'autre, bordé en haut par la "
		"glace bleue d'un glacier ouvert d'un seul passage, amas de rochers gelés et congères isolées comme obstacles.")),
	("c_rive", "battlemap", P.RIVE, "La rive de Gjöll", _carte(
		"d'une carte de combat : la rive d'un fleuve des morts" + CARTE + "En bas, une large rive de galets noirs et de neige grise, d'un bord "
		"à l'autre, marquée de milliers de pas ; en haut, une eau noire et rapide ; au milieu, l'amorce d'un pont couvert d'or terni qui s'avance "
		"sur l'eau.")),
	("c_bifrost", "battlemap", P.BIFROST, "Le bout du pont d'Asgard", _carte(
		"d'une carte de combat : l'arrivée d'un pont céleste" + CARTE + "Plan strictement plat, comme dessiné sur une table : aucune façade, aucun flanc "
		"de plateforme visible, aucune perspective. En bas à gauche, une grande esplanade de dalles claires et de planches ; en haut à droite, une autre "
		"grande esplanade de dalles claires, fermée au bord droit par un portail de bois ferré vu de dessus ; entre les deux, un pont lumineux très large, en "
		"diagonale, à trois bandes de couleur unies, rouge, bleue et verte ; quelques caisses et braseros comme obstacles ; tout le reste est un vide de "
		"nuages gris. Aucune rune, aucun signe.")),
	("c_racine", "battlemap", P.RACINE_BASSE, "La racine rongée", _carte(
		"d'une carte de combat : une caverne sous les racines d'un arbre géant" + CARTE + "Une seule immense clairière de terre noire et de copeaux, "
		"entièrement dégagée, occupe presque toute l'image ; d'énormes racines grises rongées et creusées de sillons forment la paroi tout autour, au seul "
		"pourtour ; trois petites souches isolées comme seuls obstacles ; bois vert à vif par endroits ; une unique entrée en bas au milieu.")),

	("l_pied", "lieu", P.PIED, "Le pied de l'arbre", _lieu(
		"d'un carrefour au pied d'un arbre cosmique" + PLATE + "Des racines hautes comme des maisons, à l'écorce grise rongée ; des marches de pierre "
		"mouillées ; entre deux racines, une trouée de lumière où l'on voit de très haut des côtes, un fleuve et des forêts, sans aucune ville ni "
		"muraille." + VIDE + SANS)),
	("l_halle", "lieu", P.HALLE, "La halle de Vafþrúðnir", _lieu(
		"de l'intérieur de la halle d'un géant savant" + PLATE + "Une salle basse et blanche sans une poutre, la voûte d'os jauni d'un seul tenant "
		"parcourue de fines sutures en dents de scie, une mare sombre au milieu, un foyer de tourbe, un petit berceau de bois vide et ciré." + VIDE + SANS)),
	("l_pont", "lieu", P.PONT, "Le pont de Gjöll", _lieu(
		"d'un pont couvert menant au royaume des morts" + PLATE + "Un long pont de bois au toit d'or terni au-dessus d'un fleuve noir, neige grise, "
		"brume, lumière froide, quelques ombres transparentes qui s'éloignent." + SANS)),
	("l_tertre", "lieu", P.TERTRE, "Le tertre de la voyante", _lieu(
		"d'un tertre funéraire ouvert, au royaume des morts" + PLATE + "Un tertre herbeux sous la neige, ouvert sur le flanc ; derrière, une halle très "
		"haute aux portes grandes ouvertes, à l'intérieur un banc couvert d'anneaux d'or ; ciel sans soleil." + VIDE + SANS)),
	("l_cour", "lieu", P.COUR, "La cour des morts", _lieu(
		"de la grande cour d'Asgard" + PLATE + "Des halles au toit fait de boucliers d'or, un mur de pierre immense et sans une faille, deux grands feux, "
		"une charrette de pierres abandonnée ; au fond, des guerriers de toutes statures, ogres, nains, hobbits, elfes et humains, s'affrontent en riant "
		"ou relèvent des bancs. Aucun sang." + SANS)),
	("l_hlid", "lieu", P.HLID, "Hliðskjálf", _lieu(
		"du plus haut siège d'Asgard" + PLATE + "Au sommet d'un escalier de bois, une plateforme battue par le vent, un trône de bois nu et usé, un os "
		"rongé au sol, deux corbeaux sur le dossier ; tout autour, le ciel et le monde vu de très haut." + VIDE + SANS)),
	("l_puits", "lieu", P.PUITS, "Le puits d'Urd", _lieu(
		"d'une salle ronde sous les racines d'un arbre cosmique" + PLATE + "Un puits d'eau blanche et laiteuse au centre, des milliers de baguettes de bois "
		"entaillées rangées contre les murs jusqu'à la voûte, trois tabourets de bois au bord de l'eau, des tas de copeaux clairs. Aucun couteau, aucun "
		"outil, aucun cristal." + VIDE + SANS)),

	("p_huld", "portrait", P.HULD, "Huld", _portrait(
		QUI + "Une marchande de sorts humaine d'âge mûr, rusée et souriante, trois tabliers de couleurs différentes l'un sur l'autre, des baguettes de bois "
		"entaillées à la main, dans une foire d'hiver du Nord." + SANS)),
	("p_ratatosk", "portrait", P.RATATOSK, "Ratatosk", _portrait(
		"d'un écureuil roux gros comme un chien, format paysage large 16:9, dans un univers de fantasy médiévale. Il descend un tronc immense la tête en bas, une "
		"dent de travers, l'œil malin, la queue en panache." + SANS)),
	("p_thrymr", "portrait", P.THRYMR, "Þrymr", _portrait(QUI + f"En buste : {THRYMR}, assis dans un col enneigé." + SANS)),
	("p_garm", "portrait", P.GARM, "Garm", _portrait(f"d'une créature de fantasy médiévale, format paysage large 16:9 : la même créature que sur l'image "
		f"jointe. {GARM[0].upper() + GARM[1:]}, au museau long de chien, jamais un ours, couché sur une rive de galets noirs devant un fleuve noir et de la neige "
		"grise, la tête sur les pattes." + SANS)),
	("p_heimdall", "portrait", P.HEIMDALL, "Heimdall", _portrait(QUI + f"Le même personnage que sur l'image jointe, en buste, sans casque : {HEIMDALL}, "
		"barbe blonde tressée, de trois quarts, la tête penchée comme s'il écoutait, au bout d'un pont lumineux au-dessus des nuages." + SANS)),
	("p_nidhoggr", "portrait", P.NIDHOGGR, "Níðhöggr", _portrait(f"d'une créature de fantasy médiévale, format paysage large 16:9. {NIDHOGGR[0].upper() + NIDHOGGR[1:]}, "
		"la tête posée contre une racine géante rongée." + SANS)),
	("p_gagnradr", "portrait", P.GAGNRADR, "Gagnráðr", _portrait(QUI + "Sur le seuil de pierre d'une halle blanche, dans la neige : " + BORGNE + "un large chapeau gris "
		"rabattu, un manteau de voyage bleu sombre, deux corbeaux au-dessus de lui." + SANS)),
	("p_vegtam", "portrait", P.VEGTAM, "Vegtam", _portrait(QUI + "Le même vieil homme que sur l'image jointe, sur un pont de bois au toit d'or terni, dans la "
		"brume, au-dessus d'un fleuve noir : " + BORGNE + "tête nue, son large chapeau gris à la main, tenant par la bride un grand cheval gris. Aucun lampadaire." + SANS)),
	("p_grimnir", "portrait", P.GRIMNIR, "Grímnir", _portrait(QUI + "Assis par terre entre deux grands feux : " + BORGNE + "un manteau bleu à la fourrure roussie, les "
		"mains tendues vers les flammes." + SANS)),
	("p_odin", "portrait", P.ODIN, "Odin", _portrait(QUI + "Le même vieil homme que sur l'image jointe, assis sur un trône de bois nu et lisse, en plein ciel : "
		+ BORGNE + "les longs cheveux gris dénoués, sans chapeau sur la tête, une tunique sombre très simple, un large chapeau gris posé sur l'accoudoir, deux loups "
		"à ses pieds, deux corbeaux sur le dossier. Aucune rune, aucun signe gravé." + SANS)),
	("p_vafthrudnir", "portrait", P.VAFTHRUDNIR, "Vafþrúðnir", _portrait(QUI + "Un très vieux géant de givre, seul, au dos courbé, à la peau blanche et ridée, aux "
		"sourcils immenses, dans une halle basse aux parois d'os jauni ; devant lui, un minuscule berceau taillé dans un tronc, totalement vide, sans couverture ni "
		"enfant : on en voit le fond de bois nu. Il pose un doigt sur le bord." + SANS)),
	("p_modgud", "portrait", P.MODGUD, "Móðguðr", _portrait(QUI + "Une grande femme adulte très maigre, au teint de cire, aux longs cheveux noirs, en robe grise et cape de "
		"laine, assise à l'entrée d'un pont couvert au toit d'or terni, l'air curieux ; derrière elle, un fleuve noir, de la neige grise, de la brume, un ciel sans "
		"soleil. Aucune ville, aucune maison, aucun bateau." + SANS)),
	("p_voyante", "portrait", P.VOYANTE, "La voyante", _portrait(QUI + "Une très vieille femme morte, le visage paisible et gris, les yeux blancs comme pleins de neige, une robe "
		"ancienne couverte de givre, assise à l'entrée de son tertre." + SANS)),
	("p_baldr", "portrait", P.BALDR, "Baldr", _portrait(QUI + "Un homme jeune et lumineux, au teint très clair et aux cheveux d'or pâle, une tunique blanche fermée au col, "
		"assis sur un banc couvert d'anneaux dans une halle sombre, un sourire doux et las." + SANS)),
	("p_sinfjotli", "portrait", P.SINFJOTLI, "Sinfjötli", _portrait(QUI + "Un jeune guerrier humain hilare, au pourpoint fendu, une corne à boire levée, dans la cour d'une halle "
		"au toit couvert de boucliers ronds en or uni, sans aucun motif peint. Aucun sang, aucun blason." + SANS)),
	("p_sigmundr", "portrait", P.SIGMUNDR, "Sigmundr", _portrait(QUI + "Un vieux guerrier humain assis contre la roue d'une charrette de pierres, les mains ouvertes sur les "
		"genoux, le regard au loin, une épée plantée hors de sa portée." + SANS)),
	("p_urd", "portrait", P.URD, "Urd", _portrait(QUI + "Une vieille artisane au visage calme et ridé, en laine grise, taillant au petit couteau une baguette de bois posée entre ses "
		"genoux, assise au bord d'une nappe ronde d'eau blanche, dans une salle souterraine sous d'énormes racines, aux murs tapissés de baguettes. Aucun village, aucune "
		"maison, aucun treuil." + SANS)),
	("p_verdandi", "portrait", P.VERDANDI, "Verdandi", _portrait(QUI + "Une artisane d'âge mûr en laine blanche, les yeux baissés sur la baguette qu'elle grave sans s'arrêter, des "
		"copeaux plein la robe, dans une salle tapissée de baguettes." + SANS)),
	("p_skuld", "portrait", P.SKULD, "Skuld", _portrait(QUI + "Une jeune femme adulte en laine verte, le nez plissé, grattant une baguette de bois devenue très mince, un petit couteau "
		"à la main, devant un mur de baguettes." + SANS)),
]


def _base(source):
	"""Base de fichier : celle qu'attend le générateur de l'arc (sans `01.webp`), ou le slug d'une espèce."""
	return P.IMAGES[source][0].rsplit("01.", 1)[0] if source in P.IMAGES else source


ENTREES = [(cle, genre, _base(source), titre, prompt) for cle, genre, source, titre, prompt in SOURCES]


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	attendues = {d.rsplit("01.", 1)[0] for d, p in P.IMAGES.values() if d != p} | set(P.M.NOUVELLES)
	manquantes = attendues - {v["base"] for v in e.values()}
	assert not manquantes, f"image attendue sans prompt : {sorted(manquantes)}"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(H.BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images de l'arc d'Yggdrasil — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_yggdrasil.py preparer`. Règles : `docs/prompts_images.md`.", ""]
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
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/yggdrasil/echecs/{nom}", "motif": motif, "lot": man["batch"]})


def rediriger():
	"""Globales du moteur de l'Hekla → ce lot (dossier, entrées, échecs)."""
	H.DOSSIER = DOSSIER
	for nom, fichier in (("PROMPTS", "prompts.json"), ("PROMPTS_MD", "prompts.md"), ("MANIFESTE", "manifeste.json"),
						 ("REQUETES", "requetes.jsonl"), ("BRUTES", "brutes"), ("ECHECS", "echecs")):
		setattr(H, nom, os.path.join(DOSSIER, fichier))
	H.ENTREES = ENTREES
	H.REFERENCES = REFERENCES
	H._garder_echec = _garder_echec
	H.preparer = preparer


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	rediriger()
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return H.refaire([c.strip() for c in sys.argv[2].split(",") if c.strip()])
	actions = {"preparer": preparer, "compter": H.compter, "avancer": H.avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_yggdrasil.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
