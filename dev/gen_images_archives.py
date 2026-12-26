#!/usr/bin/env python
# dev/gen_images_archives.py
# Cartes des Archives akashiques, en LOT Gemini (batch, -50 %) : la cime et son portail, la bibliothèque (étages 1 et 2),
# le blanc. Toutes se peignent SANS modèle joint (un plan rend la carte trop géométrique, Auteur) : les grilles, travées et
# connexions de dev/gen_archives_akashiques.py se RELÈVENT ensuite sur l'image. Du blanc, seule la moitié gauche se peint
# (rayonnages, pupitre) ; le fondu et les vingt colonnes vides sont posés ici.
#
#   python dev/gen_images_archives.py compter     → images restantes et coût estimé
#   python dev/gen_images_archives.py avancer     → soumet le lot / suit / récupère (PAYANT), jusqu'à « Terminé »
#   python dev/gen_images_archives.py refaire <clé>…

import base64
import io
import json
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dev import gen_archives_akashiques as G  # noqa: E402
from dev import gen_images_magasins as magasins  # noqa: E402

DOSSIER = os.path.join(G.RACINE, "templates", "resources", "battle_maps")
LOT = os.path.join(G.RACINE, "dev", "batch", "archives")
MANIFESTE, BRUTES = os.path.join(LOT, "manifeste.json"), os.path.join(LOT, "brutes")
C = 64  # pixels par case


def rogner(im, l, h, c):
	"""L'image aux proportions de la grille : rognée au centre, jamais étirée."""
	x, y = max(0, (im.width - im.height * l / h) / 2), max(0, (im.height - im.width * h / l) / 2)
	return im.convert("RGB").resize((l * c, h * c), Image.LANCZOS, box=(x, y, im.width - x, im.height - y))


def fondre(gauche):
	"""La carte du blanc entière : le marbre se fond, de la neuvième à la vingtième colonne, puis plus rien."""
	im = Image.new("RGB", (G.L3 * C, G.H3 * C), (255, 255, 255))
	im.paste(rogner(gauche, G.L3 // 2, G.H3, C), (0, 0))
	voile = Image.new("L", im.size, 0)
	dv = ImageDraw.Draw(voile)
	for x in range(im.width):
		dv.line([x, 0, x, im.height], fill=int(255 * min(1, max(0, (x / C - 9) / 11)) ** .8))
	im.paste((255, 255, 255), mask=voile)
	return im


# ── Le lot ──────────────────────────────────────────────────────────────────────

STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : peinture "
		 "numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. Aucun texte, aucune "
		 "lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, aucun filigrane.")
FIN = "La vue est aérienne. C'est une battlemap."
NATUREL = ("Meubles faits à la main, usés, tous différents : aucun motif répété à l'identique, aucun quadrillage de dalles, aucune "
		   "symétrie en miroir. Vue strictement à la verticale, sans perspective, jusqu'aux quatre bords de l'image. Aucun "
		   "personnage, aucun animal, aucune fenêtre, aucune lampe, aucune grille dessinée, aucune bordure, aucun cadre.")
CARTES = {
	"cime_d_yggdrasil01": ("16:9", (
		"Réalise l'image du sommet d'un frêne immense, plus haut que les nuages, vu à la verticale par un oiseau qui le survole. "
		"Des branches maîtresses larges comme des routes, noueuses, tordues, d'épaisseurs toutes différentes, montent de plusieurs "
		"côtés et s'enchevêtrent ; là où elles se croisent, elles se sont soudées avec les siècles et forment un sol d'écorce "
		"accidenté mais praticable, étalé de travers dans l'image, au contour déchiqueté, sans aucune symétrie. L'écorce gris-brun "
		"est crevassée, avec des nœuds, des cicatrices, des creux où dorment un peu de terre, de la mousse et du givre. Une branche "
		"cassée, d'autres qui plongent dans le vide. Le feuillage de frêne, dense par endroits, clairsemé ailleurs, recouvre les "
		"bords par grappes désordonnées et laisse passer la lumière ; quelques feuilles jaunies, quelques rameaux nus. Entre les "
		"branches, le vide : très loin en dessous, des bancs de nuages déchirés par le vent et, dans leurs trouées, un pays sauvage "
		"minuscule, forêts, fleuve et montagnes. Vers le haut de l'image, au bout de ce sol, deux vieux rameaux vivants se sont "
		"penchés l'un vers l'autre ; dans l'espace irrégulier qu'ils laissent se tient une lueur blanche, unie, sans cadre ni "
		"ornement, qui éclaire à peine l'écorce voisine. Formes entièrement organiques, comme poussées seules : aucun cercle, aucun "
		"ovale régulier, aucune plate-forme ronde, aucune souche coupée, aucun cerne concentrique, aucune planche ni construction. "
		"Lumière rasante du matin, ombres longues et douces. Vue strictement à la verticale, jusqu'aux quatre bords de l'image. "
		"Aucun personnage, aucun animal, aucune grille dessinée, aucune bordure, aucun cadre.")),
	"archives_akashiques01": ("3:2", (
		"Réalise l'image de l'intérieur d'une bibliothèque sans fin, silencieuse, vue à la verticale depuis très haut, comme si le "
		"plafond n'existait pas. Une grande allée droite, large et entièrement dégagée, traverse l'image en son milieu, à "
		"l'horizontale, du bord gauche au bord droit : c'est le seul tracé régulier de la salle, on y marche sans obstacle. De part "
		"et d'autre, au-dessus et au-dessous de l'allée, de hauts rayonnages de bois clair, vus par le dessus, perpendiculaires à "
		"l'allée, avec entre eux des passages de marbre assez larges pour s'y tenir. Ils ne se ressemblent pas : longueurs et "
		"épaisseurs différentes, bois patiné, veiné, certains un peu de biais, l'un interrompu, un autre qui tourne en alcôve ; "
		"leurs tablettes débordent de livres anciens de toutes tailles, reliures de cuir brun, rouge sombre, vert et bleu éteints, "
		"debout, penchés, couchés en piles inégales. Une échelle appuyée, un tabouret, quelques volumes empilés au pied d'un meuble, "
		"une table étroite où des livres sont restés ouverts. En haut et en bas, les rayonnages continuent au-delà du cadre. Le sol "
		"est de marbre blanc usé par les pas, aux veines gris pâle capricieuses, sans poussière. Au bout droit de l'allée s'ouvre un "
		"escalier en colimaçon de vieille pierre claire, à la rampe de bois polie par les mains. Au bout gauche de l'allée, une "
		"lueur blanche, unie, sans cadre. Lumière douce venue d'en haut, reflets sur le bois ciré, ombres profondes au pied des "
		"meubles. ") + NATUREL),
	"archives_akashiques_blanc01": ("3:2", (
		"Réalise l'image du bout d'une bibliothèque sans fin, là où les rayonnages s'arrêtent, vue à la verticale depuis très haut, "
		"comme si le plafond n'existait pas. Un passage droit, large et entièrement dégagé, traverse l'image en son milieu, à "
		"l'horizontale, du bord gauche au bord droit : on y marche sans obstacle. Dans le tiers gauche de l'image seulement, de part "
		"et d'autre de ce passage, quatre hauts rayonnages de bois clair, vus par le dessus, perpendiculaires au passage et bien "
		"écartés les uns des autres : les deux premiers à moitié garnis de livres anciens debout, penchés ou couchés ; les deux "
		"suivants presque vides, tablettes nues, trois ou quatre livres oubliés, une planche affaissée. Bois patiné, longueurs "
		"inégales. Un peu plus loin, vers le milieu de l'image, juste au-dessus du passage, un petit pupitre de bois, seul, où "
		"repose un livre ouvert aux pages blanches. Toute la moitié droite de l'image est vide : rien que le sol de marbre blanc usé, "
		"aux veines gris pâle capricieuses qui s'effacent peu à peu, de plus en plus blanc jusqu'au bord. Lumière blanche et douce "
		"venue d'en haut, ombres légères au pied des meubles. ") + NATUREL),
}


def prompt(cle) -> str:
	return f"{CARTES[cle][1]} {STYLE} {FIN}"


def _manifeste(nouveau=None):
	return magasins.manifeste_lot(MANIFESTE, nouveau)


def _ecrire(cle, im):
	im.save(os.path.join(DOSSIER, cle + ".webp"), "WEBP", quality=86, method=6)


def finir(cle, im):
	"""Image du modèle → carte du jeu, aux proportions exactes de la grille."""
	if cle == "archives_akashiques_blanc01":
		return fondre(im)
	l, h = (G.LC, G.HC) if cle.startswith("cime") else (G.L1, G.H1)
	return rogner(im, l, h, 80)


def compter():
	magasins.annoncer_cout(len([c for c in CARTES if c not in _manifeste()["images"]]), len(CARTES))


def avancer():
	man = _manifeste()
	if man.get("batch"):
		if not magasins.lot_a_recuperer(man, _manifeste):
			return
		os.makedirs(BRUTES, exist_ok=True)
		for cle, part, r in magasins.reponses_lot(man["batch"]):
			if not part:
				print("  ✗", cle, json.dumps(r.get("error") or r, ensure_ascii=False)[:300])
				man["echecs"].append({"cle": cle, "lot": man["batch"]})
				continue
			im = Image.open(io.BytesIO(base64.b64decode(part["inlineData"]["data"])))
			im.convert("RGB").save(os.path.join(BRUTES, f"{cle}_{len(man['lots']) + 1}.webp"), "WEBP", quality=90)
			_ecrire(cle, finir(cle, im))
			man["images"][cle] = cle + ".webp"
			print("  ✓", cle, im.size)
		magasins.solder_lot(man, _manifeste)
		return
	rest = [c for c in CARTES if c not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	magasins.annoncer_cout(len(rest), len(CARTES))
	chemin = os.path.join(LOT, "requetes.jsonl")
	with open(chemin, "w", encoding="utf-8") as f:
		for cle in rest:
			r = magasins.requete_gemini(prompt(cle))
			r["generationConfig"]["imageConfig"]["aspectRatio"] = CARTES[cle][0]
			f.write(json.dumps({"key": cle, "request": r}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(chemin, man["modele"], f"images-archives-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def main():
	actions = {"compter": compter, "avancer": avancer}
	if len(sys.argv) > 2 and sys.argv[1] == "refaire":
		return magasins.refaire_cles(_manifeste(), sys.argv[2:], CARTES, _manifeste)
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_archives.py compter | avancer | refaire <clé>…")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
