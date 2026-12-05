#!/usr/bin/env python
# dev/gen_images_quetes_islande.py
# Images des quatre quêtes des objets d'Islande (dev/gen_quetes_islande.py, 05/12/2026) : UN lot Gemini (API
# batch, CLAUDE.md §22) — le phoque démoniaque (1:1, fond uni → détourage → monsters/), la carte du tertre de
# Kárr et quatre sols d'Islande (16:9 → battle_maps/), le cairn du glacier (16:9 → towns/), cinq portraits (16:9 → pnj/).
# Règles : docs/prompts_images.md.
#
#   python dev/gen_images_quetes_islande.py preparer   → dev/batch/quetes_islande/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_quetes_islande.py compter    → images restantes et coût estimé
#   python dev/gen_images_quetes_islande.py avancer    → soumet / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_quetes_islande.py refaire volva,tertre → remet ces clés au prochain lot
#
# MÊME MOTEUR que dev/gen_images_hekla.py (manifeste, nom libre, détourage, échecs gardés) : ses globales sont
# redirigées vers dev/batch/quetes_islande/ le temps du processus. Les docs attendent les noms de base suivis
# de `01.webp` (gen_quetes_islande.PORTRAITS / IMG) : convertir en .webp comme pour l'Hekla.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_hekla as H  # noqa: E402
import gen_battlemaps_islande as SOLS  # noqa: E402  (disposition = celle que relève la grille)
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
	"gen_portail_akureyri", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_portail_akureyri.py"))
PORTAIL = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PORTAIL)

DOSSIER = os.path.join(H.RACINE, "dev", "batch", "quetes_islande")
_monstre, _carte, _lieu, _portrait = H._monstre, H._carte, H._lieu, H._portrait


def _sol(cle):
	s = SOLS.SOLS[cle]
	return (f"sol_{cle}", "battlemap", s["image"].rsplit("01.", 1)[0], s["label"], _carte(s["scene"]))

ENTREES = [
	("phoque_demoniaque", "monstre", "phoque_demoniaque", "Phoque démoniaque (Ce qui remonte)", _monstre(
		"d'un phoque démoniaque (une seule créature, isolée) : un très grand phoque gris, long comme deux hommes, "
		"au pelage mouillé et luisant tacheté de sombre, dressé sur ses nageoires avant, la tête levée et tournée "
		"vers le spectateur. Ses yeux sont trop grands, noirs et humides, avec un regard attentif et intelligent, "
		"presque humain ; sa gueule entrouverte montre des dents trop nombreuses et trop pointues pour un phoque. "
		"De l'eau de mer froide ruisselle de son corps ; des algues noires restent prises dans ses moustaches.")),
	("tertre", "battlemap", "tertre_de_karr", "Le tertre de Kárr (Les feux du tertre)", _carte(
		"d'une lande d'Islande autour d'un tertre funéraire, en format paysage large 16:9, vue de dessus. Au centre, "
		"un tertre herbeux arrondi, à l'herbe rase et grise, d'où montent de petites flammes bleues pâles qui ne "
		"brûlent pas l'herbe ; une fente sombre dans la terre du tertre, quelques pierres retournées. Autour du "
		"tertre, un cercle de dix pierres levées penchées, espacées, avec de larges brèches entre elles. Le reste de "
		"la carte : une lande de mousse vert-gris, de bruyère basse et de lichens, quelques blocs de lave noire ; "
		"en bas à gauche, une tourbière brune et spongieuse aux flaques sombres ; en haut à droite, une petite mare "
		"d'eau grise. Des rochers noirs ferment les coins en haut à gauche et en bas à droite. Un sentier de terre "
		"arrive par le milieu du bord inférieur de la carte. Lumière froide de crépuscule.")),
	# Sols d'Islande (dev/gen_battlemaps_islande.py) : combats de zone de l'île.
	*[_sol(c) for c in SOLS.SOLS],
	("cairn", "lieu", "cairn_du_glacier", "Le cairn du glacier (L'offrande du cairn)", _lieu(
		"d'un cairn au pied d'un glacier d'Islande, en format paysage large 16:9. Un tas de pierres plates empilées "
		"plus haut qu'un homme, au premier plan, légèrement décalé du centre : les pierres du bas couvertes de "
		"lichens orange, celles du haut grises et nues, posées récemment. Juste derrière, une large langue de glace "
		"bleue et crevassée descend d'une montagne enneigée. Une lande arctique pierreuse, quelques touffes d'herbe "
		"couchées par le vent, de la neige poudreuse soulevée en rafales ; ciel bas, gris et lumineux. Aucun "
		"personnage, aucune construction, aucun symbole religieux.")),
	("thorir", "portrait", "berger_nain_m_reykjavik", "Þórir, berger de la lande", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un nain trapu d'âge mûr, berger, la barbe "
		"brune broussailleuse tressée sans soin, le visage tanné par le vent, les mains noires de suint posées sur "
		"un bâton de berger. Il est assis à une table de taverne, légèrement décalé du centre, un bol de soupe "
		"devant lui, et regarde le spectateur avec méfiance, comme quelqu'un qui pèse ce qu'il va dire. Tenue : une "
		"tunique de laine brute, une cape de laine grise mouillée aux épaules. Décor : une taverne de bois noirci "
		"où brûle un feu de tourbe, des vapeurs dans la lumière chaude.")),
	("volva", "portrait", "volva_elfe_f_akureyri", "Þorbjörg, la petite völva", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Une très vieille elfe aux oreilles longues "
		"et pointues, mince et droite, les cheveux blancs nattés, les yeux très pâles et perçants, voyante "
		"itinérante. Elle est assise près d'un feu sur un coussin bourré de plumes, légèrement décalée du centre, un "
		"bâton de bois sombre à pommeau de laiton serti de pierres posé en travers des genoux, et regarde le "
		"spectateur avec un calme qui sait déjà. Tenue : un manteau bleu sombre cousu de petites pierres jusqu'à "
		"l'ourlet, un capuchon d'agneau noir doublé de fourrure blanche, des gants de peau de chat blanc, une bourse "
		"de cuir à la ceinture. Décor : la salle commune d'une maison de guilde au bord d'un fjord, des poutres "
		"sombres, la lueur du feu. Aucun symbole religieux.")),
	("gudridr", "portrait", "chanteuse_humaine_f_reykjavik", "Guðríðr, la chanteuse", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Une jeune femme humaine d'une vingtaine "
		"d'années, les cheveux blond cendré noués simplement, les joues rougies par le froid, le regard timide et "
		"têtu à la fois. Elle est assise près d'un feu, légèrement décalée du centre, un filet de pêche sur les "
		"genoux et une aiguille de bois à la main, et lève les yeux vers le spectateur comme si on venait de la "
		"surprendre à chanter. Tenue : une robe de laine bleu-gris, un tablier, un châle de laine brune. Décor : une "
		"taverne de bois noirci, un feu de tourbe, des filets suspendus aux poutres.")),
	("bardr", "portrait", "pecheur_hobbit_m_akureyri", "Bárðr, pêcheur d'Akureyri", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un hobbit pêcheur d'âge mûr, petit et "
		"râblé, les cheveux bouclés gris de sel, le visage buriné, les mains crevassées. Il est accroupi sur une "
		"grève de galets noirs, légèrement décalé du centre, un filet déchiré étalé devant lui, une aiguille entre "
		"les dents, et jette au spectateur un regard inquiet par-dessus son épaule, vers le large. Tenue : une "
		"vareuse de laine huilée, un bonnet de laine, les pieds nus et poilus sur les galets. Décor : un fjord gris, "
		"un récif noir au loin où la mer blanchit, des barques tirées sur la grève.")),
	("ketill", "portrait", "ulfhedinn_ogre_m_cairn_du_glacier", "Ketill, l'ulfheðinn du cairn", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un jeune ogre colossal, à peine sorti de "
		"l'adolescence, la peau au teint humain hâlé (ni verte, ni grise : ce n'est ni un orc ni un troll), les "
		"cheveux noirs longs couchés par le vent, le visage calme et grave. Une pelisse de loup entière couvre ses "
		"épaules, la tête du loup rabattue sur son front comme un capuchon. Il est assis contre un cairn de pierres "
		"plates, légèrement décalé du centre, une hache posée en travers des genoux, et regarde le spectateur sans "
		"se lever. Décor : le pied d'un glacier bleu, une lande arctique balayée par la neige poudreuse.")),
	# Cristaux jaunes de l'Hekla (dev/gen_cristal_hekla.py) : l'intendante de la commanderie de Reykjavik.
	("thordis", "portrait", "intendante_naine_f_reykjavik", "Þórdís Súrsdóttir, intendante des Templiers", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Une naine templière d'une cinquantaine "
		"d'années, petite et robuste, sans barbe ni duvet, le visage carré et sévère, les cheveux roux grisonnants "
		"tressés serré autour de la tête, les manches retroussées sur des avant-bras solides. Elle est debout, "
		"légèrement décalée du centre, un registre de cuir ouvert sur l'avant-bras et une plume à la main, un pied "
		"posé sur une petite caisse ferrée entrouverte d'où dépassent de la paille et de petits éclats de cristal "
		"jaune couleur de miel, et regarde le spectateur avec l'air de quelqu'un qui fait un compte. Tenue : une "
		"tunique de laine sombre sous un surcot de templier usé, une ceinture chargée de clés. Décor : la grande "
		"salle de pierre et de bois noirci d'une commanderie, une cheminée où brûle la tourbe, des caisses empilées "
		"le long du mur, des cartes d'une île épinglées aux murs.")),
	# Portail Reykjavik ↔ Akureyri et ses passages scellés (dev/gen_portail_akureyri.py) : bêtes, forteresses,
	# Templiers, et les quatre salles des donjons (scène = celle que relève la grille).
	("hrimthurs", "monstre", "hrimthurs", "Hrímþurs, géant de givre (Niflheim)", _monstre(
		"d'un hrímþurs, géant de givre des sagas nordiques (une seule créature, isolée) : un géant massif deux fois "
		"haut comme un homme, la peau bleu-gris couverte d'une croûte de glace craquelée, de longs cheveux et une "
		"barbe raides de givre, les yeux d'un blanc pâle, torse nu et couvert de cicatrices gelées, des peaux de bête "
		"givrées nouées à la taille, les poings serrés, la bouche ouverte d'où sort un souffle de froid blanc.", "vert vif")),
	("muspell", "monstre", "fils_de_muspell", "Fils de Muspell, géant de braise (Muspell)", _monstre(
		"d'un fils de Muspell, géant de feu des sagas nordiques (une seule créature, isolée) : un géant massif deux fois "
		"haut comme un homme, au corps noir comme une coulée de lave refroidie, parcouru de profondes fissures rouge "
		"orangé qui rougeoient de l'intérieur, une chevelure de flammes courtes, les yeux comme deux braises, une "
		"lourde épée de pierre noire chauffée au rouge à la main, des braises qui tombent de ses épaules.", "bleu vif")),
	("salamandre", "monstre", "salamandre_de_braise", "Salamandre de braise (Muspell)", _monstre(
		"d'une salamandre de braise (une seule créature, isolée) : un grand lézard long comme un chien, la peau noire "
		"et luisante parcourue de veines orange vif comme des braises, de petites flammes qui courent sur son échine, "
		"la tête basse, la gueule entrouverte, les pattes griffues posées comme pour bondir.", "bleu vif")),
	("fort_akureyri", "lieu", "forteresse_portail_d_akureyri", "La forteresse-portail d'Akureyri", _lieu(
		"de la cour intérieure d'une forteresse templière au bord d'un fjord d'Islande, en format paysage large 16:9. "
		"Une tour trapue de pierre noire sans fenêtre ; dans la cour, sous un appentis au toit de tourbe, une arche de "
		"pierre où tremble un voile de lumière bleutée. Au fond, une seconde arche identique, murée de grandes dalles "
		"scellées au plomb, du givre blanc sur les joints. Des remparts de pierre sombre, un ciel gris bas, de la neige "
		"fondue au sol. Aucun personnage, aucun symbole religieux.")),
	("fort_reykjavik", "lieu", "porte_du_nord_de_reykjavik", "La porte du Nord de Reykjavik", _lieu(
		"de l'intérieur d'un fortin de basalte noir au bord d'une baie d'Islande, en format paysage large 16:9. Sous une "
		"voûte de pierre basse, une arche de pierre où tremble un voile de lumière bleutée. Juste à côté, une seconde "
		"arche identique, murée de grosses pierres noires dont les joints rougeoient faiblement, une légère fumée "
		"jaunâtre de soufre au pied du mur. Une écritoire de bois appuyée contre la maçonnerie murée, un registre "
		"ouvert. Par une meurtrière, la mer grise. Aucun personnage, aucun symbole religieux.")),
	("templier_ormr", "portrait", "templier_ogre_m_forteresse_d_akureyri", "Ormr Stórólfsson, Templier d'Akureyri", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un ogre colossal d'âge mûr, à la peau au teint "
		"humain hâlé (ni verte, ni grise : ce n'est ni un orc ni un troll), le crâne rasé, une barbe courte et rousse, "
		"le visage placide et un peu lent. Il est assis sur un banc de bois trop petit pour lui, légèrement décalé du "
		"centre, une hache d'armes posée contre le genou, et regarde le spectateur sans se lever. Tenue : un haubert de "
		"mailles sous un manteau gris de Templier. Décor : une cour de forteresse de pierre noire, derrière lui une arche "
		"murée de dalles scellées, du givre sur les joints.")),
	("templier_steinunn", "portrait", "templier_elfe_f_porte_du_nord", "Steinunn Refsdóttir, Templière de Reykjavik", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Une elfe d'âge mûr aux oreilles longues et "
		"pointues, mince, les cheveux noirs tressés serré, le regard vif et ironique. Elle est assise à une écritoire de "
		"bois, légèrement décalée du centre, une plume à la main au-dessus d'un registre ouvert, et lève les yeux vers le "
		"spectateur. Tenue : un surcot de Templier sur une cotte de mailles fine, un manteau sombre. Décor : la salle "
		"voûtée d'un fortin de basalte noir, derrière elle une arche murée de pierres noires aux joints rougeoyants.")),
	*[(f"salle_{c}", "battlemap", s["image"].rsplit("01.", 1)[0], s["label"], _carte(s["scene"]))
	  for c, s in PORTAIL.SALLES.items()],
]


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = H.entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(H.BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(H.PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images des quêtes des objets d'Islande — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_quetes_islande.py preparer`. Règles : `docs/prompts_images.md`.", ""]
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
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/quetes_islande/echecs/{nom}", "motif": motif,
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
		raise SystemExit("Usage : gen_images_quetes_islande.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
