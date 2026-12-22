#!/usr/bin/env python
# dev/gen_images_artisans_legende.py
# Images du lot 1 des artisans de légende (dev/gen_artisans_legende.py, 22/12/2026) : UN lot Gemini (API batch,
# CLAUDE.md §22) — la carte de Dimmuborgir (16:9 → battle_maps/), la forge (16:9 → towns/), sept portraits
# (16:9 → pnj/). Règles : docs/prompts_images.md. Le contenu en jeu porte des images provisoires d'ici là.
#
#   python dev/gen_images_artisans_legende.py preparer   → dev/batch/artisans_legende/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_artisans_legende.py compter    → images restantes et coût estimé (gratuit)
#   python dev/gen_images_artisans_legende.py avancer    → soumet / suit / récupère (PAYANT : accord de l'Auteur d'abord)
#   python dev/gen_images_artisans_legende.py refaire brokkr,forge → remet ces clés au prochain lot
#
# MÊME MOTEUR que dev/gen_images_hekla.py, globales redirigées vers dev/batch/artisans_legende/. La carte reprend
# la disposition du champ de lave (dev/gen_battlemaps_islande.py), dont Dimmuborgir emprunte la grille.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402
import gen_battlemaps_islande as SOLS  # noqa: E402

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "artisans_legende")
_carte, _lieu, _portrait = H._carte, H._lieu, H._portrait
_P = "d'un personnage de fantasy médiévale, format paysage large 16:9. "
_OGRE = "la peau au teint humain hâlé (ni verte, ni grise : ce n'est ni un orc ni un troll)"

ENTREES = [
	("dimmuborgir", "battlemap", "dimmuborgir", "Dimmuborgir, les châteaux noirs", _carte(
		SOLS.SOLS["lave"]["scene"] + " Les gros rochers et les bords de la carte sont des tours, des piliers et des "
		"arches de lave noire figée, comme les ruines d'un château sans toit ; dans la moitié droite, en haut, de "
		"grandes orgues de basalte dressées, avec une ouverture sombre à leur pied. De la mousse grise dans les "
		"creux, de la vapeur au ras du sol.")),
	("forge", "lieu", "la_forge_des_deux_freres", "La Forge des Deux Frères", _lieu(
		"d'une forge naine souterraine sous un volcan d'Islande, en format paysage large 16:9. Une salle ronde taillée "
		"dans le basalte noir, au plafond bas en orgues de pierre. Au centre, un foyer de pierre où brûle un feu blanc "
		"et or, très vif ; à côté, une grosse enclume usée et un soufflet de cuir et de bois plus haut qu'un homme. "
		"Contre le mur, une rangée de manches de marteau en bois gainés de fer, tous de la même longueur, sauf un, "
		"plus court. Des tenailles pendues, un bac d'eau fumante, quelques lingots empilés. Dans la roche, de fines "
		"veines rougeoyantes. Aucun personnage, aucun symbole religieux.")),
	("brokkr", "portrait", "brokkr_nain_m_forge_des_deux_freres", "Brokkr, celui qui tient le soufflet", _portrait(
		_P + "Un nain très large d'épaules, d'âge mûr, la barbe rousse grisonnante roussie aux pointes et nouée d'un "
		"cordon, une vieille cicatrice blanche qui lui fend une paupière. Il pompe à deux mains un soufflet de forge "
		"plus grand que lui, légèrement décalé du centre, et tourne vers le spectateur un regard tranquille et un peu "
		"triste. Tenue : un tablier de cuir brûlé, les bras nus, des bracelets de fer. Décor : une forge souterraine de "
		"basalte noir, la lueur blanche et or du foyer.")),
	("sindri", "portrait", "sindri_nain_m_forge_des_deux_freres", "Sindri, celui qui frappe", _portrait(
		_P + "Un nain sec et noueux, la barbe et les cheveux noirs de suie, le visage fermé. Il frappe au marteau une "
		"lame chauffée à blanc sur une enclume, légèrement décalé du centre, les yeux baissés sur le métal : il ne "
		"regarde pas le spectateur. Des étincelles, la sueur sur son front. Tenue : une chemise de toile noircie aux "
		"manches roulées, un tablier de cuir épais. Décor : une forge souterraine de basalte noir ; derrière lui, contre "
		"le mur, une rangée de manches de marteau.")),
	("hrafnhildr", "portrait", "soufriere_humaine_f_reykjavik", "Hrafnhildr, qui gratte le soufre", _portrait(
		_P + "Une femme humaine d'une quarantaine d'années, maigre et droite, les cheveux noirs coupés court, le visage "
		"tanné par la vapeur, les doigts teints de jaune. Elle boit debout, légèrement décalée du centre, un sac de toile "
		"taché de jaune posé entre les pieds, et regarde le spectateur avec un amusement sec. Tenue : une veste de laine "
		"brune, un foulard descendu sur le cou, de hautes bottes couvertes de boue séchée. Décor : une taverne de bois "
		"noirci où brûle un feu de tourbe ; les autres clients se tiennent à distance.")),
	("eyvindr", "portrait", "baleinier_ogre_m_reykjavik", "Eyvindr, le baleinier au harpon", _portrait(
		_P + f"Un vieil ogre colossal, {_OGRE}, le crâne serré dans un foulard, la barbe blanche jaunie par le sel, les "
		"mains couturées de cicatrices de cordes. Il est assis seul à une table de taverne, légèrement décalé du centre ; "
		"devant lui, posé sur un linge propre, un long harpon de fer sombre à la pointe parfaite. Il regarde le "
		"spectateur comme on évalue un matelot. Tenue : une vareuse de cuir huilé, un col de laine. Décor : une taverne "
		"de port au bois sombre, des filets et des lanternes aux poutres.")),
	("yrsa", "portrait", "armuriere_ogre_f_arsenal_reykjavik", "Yrsa, compagnonne de l'Arsenal", _portrait(
		_P + f"Une jeune ogresse solide, {_OGRE}, les cheveux châtains tressés en couronne, les avant-bras marqués de "
		"petites brûlures. Elle trie des fers de lance sur un établi, légèrement décalée du centre, en tient un à la "
		"lumière et lève vers le spectateur un regard franc. Tenue : une chemise de lin, un tablier de cuir, des gants "
		"passés dans la ceinture. Décor : un grand arsenal de pierre et de bois, des râteliers d'armes, une forge qui "
		"rougeoie au fond.")),
	("dolgr", "portrait", "compagnon_nain_m_armurerie_reykjavik", "Dólgr, compagnon de l'Enclume", _portrait(
		_P + "Un nain rondouillard d'une trentaine d'années, la barbe rousse en bataille, des lorgnons de forgeron "
		"remontés sur le front, l'air contrarié. Il attise un petit foyer avec un tisonnier, légèrement décalé du centre, "
		"et se retourne vers le spectateur en grommelant. Tenue : une tunique de laine tachée de suie, un tablier trop "
		"grand. Décor : une armurerie de bois et de pierre, des casques et des plastrons sur des supports, la lumière "
		"d'un feu trop faible.")),
	("salgerdr", "portrait", "corroyeuse_ogre_f_reykjavik", "Salgerðr, la corroyeuse", _portrait(
		_P + f"Une ogresse d'âge mûr, puissante, {_OGRE}, les cheveux roux attachés haut, les bras nus. Elle racle une "
		"immense peau couverte d'écailles sombres tendue sur un cadre de bois, légèrement décalée du centre, un racloir "
		"courbe à la main, et jette au spectateur un regard en coin. Tenue : une robe de travail en cuir brun, un tablier "
		"taché de tanin. Décor : une manufacture de cuir, des peaux d'écailles suspendues, des cuves fumantes, une "
		"fenêtre ouverte sur une montagne enneigée.")),
]


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(H.BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images des artisans de légende, lot 1 (Islande) — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_artisans_legende.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for genre, titre in (("battlemap", "Carte (16:9)"), ("lieu", "Lieu (16:9)"), ("portrait", "Portraits (16:9)")):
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
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/artisans_legende/echecs/{nom}", "motif": motif,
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
		raise SystemExit("Usage : gen_images_artisans_legende.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
