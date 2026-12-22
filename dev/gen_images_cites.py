#!/usr/bin/env python
# dev/gen_images_cites.py
# Icônes des CITÉS sur la carte d'un pays (lot Gemini, CLAUDE.md règle 22), 19/12/2026 — option
# « C + A » de l'Auteur : une icône PROPRE à chaque cité reliée à une carte de pays, plus une icône
# par couple type (capitale / ville) × région présent au dump, pour les cités à venir.
#   towns/cite_icon_<slug>.webp            propre à `lieu:<slug>`
#   towns/cite_<type>_icon_<region>.webp   type = `sous_categorie` du lieu, région de `rules:regions`
# Lecture : `utils/icones_cites.py`. Même chaîne que les icônes de colonie (dev/gen_images_colonies.py) :
# fond magenta uni, icône du bourg jointe en image 1 pour le style, détourage, retrait du liseré.
#
# Usage : python dev/gen_images_cites.py preparer|compter|avancer|refaire a,b

import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402
import gen_images_colonies as colonies  # noqa: E402
from detourer_image import detourer  # noqa: E402

RACINE = magasins.RACINE
TOWNS = magasins.DOSSIER_TOWNS
DOSSIER = os.path.join(RACINE, "dev", "batch", "cites")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ANCIENNES = os.path.join(DOSSIER, "anciennes")
BRUTES = os.path.join(DOSSIER, "brutes")
REF = "bourg_icon_generique.webp"

# Une ligne par cité reliée à une carte de pays (relevé du dump du 19/12) : ce qui la fait
# reconnaître d'un coup d'œil. Monuments sous leur nom réel (lore : fonction tellurienne).
CITES = {
	"abou_simbel": "Abou Simbel, sur le Nil : deux grands temples taillés dans une falaise de grès doré, quatre colosses "
				   "assis en façade, et au pied une ville de maisons de terre crue à terrasses, des palmiers, le fleuve bleu",
	"aix_la_chapelle": "Aix-la-Chapelle : une enceinte de pierre ronde, au centre la chapelle palatine octogonale à coupole "
					   "et sa grande salle de pierre, des bains fumants, des maisons à colombages serrées",
	"aksoum": "Aksoum, sur un haut plateau : de grandes stèles de granit sculptées dressées vers le ciel, un palais de pierre "
			  "à étages, des maisons de pierre et de bois, une enceinte de pierre sèche, quelques acacias",
	"akureyri": "Akureyri, au fond d'un fjord : une cité fortifiée de pierre noire volcanique, des maisons de bois aux toits "
				"de tourbe herbeuse, un petit port, des montagnes coiffées de neige derrière",
	"alexandrie": "Alexandrie, au bord de la mer : un immense phare de pierre blanche à étages sur une île reliée par une "
				  "digue, un port en croissant, une grande bibliothèque à colonnades, des murailles blanches",
	"auxerre": "Auxerre, sur une colline au bord de l'Yonne : une enceinte de pierre, au sommet une haute cathédrale "
			   "gothique fortifiée, des maisons à colombages aux toits de tuiles brunes, un pont de pierre sur la rivière",
	"bruges": "Bruges : des canaux qui traversent la cité, un beffroi de brique très élancé au-dessus des halles, des "
			  "maisons de brique à pignons à redans, des ponts de pierre, une enceinte de brique",
	"bucarest": "Bucarest, dans une plaine : une cour princière fortifiée de brique et de pierre, des maisons de bois aux "
				"toits pentus de bardeaux, une palissade et des tours de brique, une rivière lente",
	"cairo": "Le Caire, sur le Nil : une grande citadelle de pierre ocre sur une colline, des maisons ocre à terrasses "
			 "serrées, des tours élancées, et sur l'autre rive trois pyramides dorées",
	"calais": "Calais, port de la Manche : une citadelle de pierre grise, une haute tour de guet, des quais et des jetées "
			  "de bois, des maisons de pierre aux toits d'ardoise, la mer grise",
	"camelot": "Camelot : un château de pierre blanche aux hautes tours rondes coiffées de toits bleus, une grande cathédrale "
			   "gothique au cœur de la cité, une double enceinte blanche, des prés verts autour",
	"chartres": "Chartres, sur une colline au-dessus de l'Eure : une cathédrale aux deux flèches dissemblables qui domine "
				"tout, des maisons à colombages, et autour la plaine de la Beauce couverte de blé doré",
	"douvres": "Douvres : de hautes falaises de craie blanche au bord de la mer, un château fort carré sur la falaise, "
			   "un petit port à ses pieds",
	"london": "Londres, sur la Tamise : un long pont de pierre couvert de maisons, une forteresse carrée de pierre blanche "
			  "aux quatre tourelles, des maisons à colombages serrées, une enceinte de pierre",
	"lutecia": "Lutècia, capitale sur la Seine : une île au milieu du fleuve portant une grande cathédrale gothique aux deux "
			   "tours carrées, des ponts de pierre, et sur une butte au nord une grande basilique blanche à coupoles, "
			   "une large enceinte de pierre",
	"lyon": "Lyon, au confluent de deux fleuves : une colline portant une basilique blanche à quatre tours, des maisons "
			"hautes aux façades ocre et rose, des quais et des ponts de pierre, une enceinte",
	"melbourne": "Melbourne, au bord d'une large baie et d'un fleuve : une cité fortifiée de grès ocre, des maisons de bois "
				 "et de pierre, des eucalyptus, une terre rouge",
	"orleans": "Orléans, sur la Loire : un long pont de pierre aux tourelles fortifiées au milieu du fleuve, une "
			   "cathédrale gothique, des quais animés de bateaux à fond plat, une enceinte de pierre",
	"petra": "Petra : de monumentales façades à colonnes taillées dans une falaise de grès rose, une gorge étroite, des "
			 "citernes et des canaux d'eau, des maisons de pierre rose au fond de la vallée",
	"reykjavik": "Reykjavik, au bord d'une baie : une très haute église de basalte gris aux flancs en orgues, des maisons de "
				 "bois aux toits colorés, une enceinte de pierre noire, des montagnes au loin",
	"rhemi": "Rhemi : une grande cathédrale gothique aux deux tours carrées, un grand arc de triomphe antique en pierre "
			 "blanche à trois arches, des collines de vignes, des maisons de pierre crayeuse",
	"rome": "Rome, sur le Tibre : un grand amphithéâtre de pierre en ellipse, une immense coupole, des collines, des "
			"maisons ocre aux toits de tuiles, une longue muraille",
	"sydney": "Sydney, au bord d'un grand port naturel découpé : une cité fortifiée de grès doré, un temple blanc sur un "
			  "promontoire, des maisons de pierre et de bois, des eucalyptus",
	"uppsala": "Uppsala, dans une plaine froide au bord d'une rivière : un grand temple de bois sombre aux toits étagés de bardeaux et aux façades dorées, un "
			   "arbre immense au feuillage vert vif plus haut que le temple, de longues maisons de bois aux toits de tourbe semés "
			   "de neige, un rempart de terre et de pieux de chêne",
}
# Architecture régionale (icônes de repli `cite_<type>_icon_<region>`).
REGIONS = {
	"europe": "des murailles de pierre grise, des maisons à colombages et de pierre aux toits de tuiles rousses et "
			  "d'ardoise, un beffroi",
	"afrique_du_nord": "des remparts de pisé ocre, des maisons cubiques ocre et blanches à terrasses, des coupoles, "
					   "des tours carrées, des palmiers",
	"grand_nord": "une enceinte de pierre noire volcanique, de longues maisons de bois aux toits de tourbe herbeuse, "
				  "un sol sombre semé de neige",
	"afrique": "une enceinte de pierre sèche et de terre, des maisons rondes aux toits coniques de chaume, de grands "
			   "greniers, des acacias",
	"oceanie": "des murailles de grès ocre, des maisons de bois et de grès aux toits de bardeaux, des eucalyptus, "
			   "une terre rouge",
}
TYPES = {
	"capitale": "une grande capitale fortifiée : double enceinte, tours massives, un grand palais au centre, des "
				"quartiers denses",
	"ville": "une ville fortifiée de taille moyenne : une enceinte, une place centrale, des quartiers de maisons",
}
# Couples type × région présents au dump (cités reliées à une carte de pays).
COUPLES = [("capitale", "europe"), ("capitale", "afrique_du_nord"), ("capitale", "grand_nord"),
		   ("capitale", "afrique"), ("capitale", "oceanie"), ("ville", "europe"), ("ville", "grand_nord"),
		   ("ville", "oceanie")]

FORME = ("Même style que l'image 1 : vue isométrique en plongée, maquette compacte vue de trois-quarts, contours nets "
		 "et lisibles en petit, couleurs franches, la cité posée sur un socle de terre et d'herbe à sa forme, sans "
		 "décor autour. Aucun personnage, aucun animal, aucun portail lumineux. La cité occupe environ 85 % de "
		 "l'image, entière, sans rien coupé par le cadre. Fond parfaitement uni et plat, magenta vif pur, sans "
		 "dégradé, sans sol autour du socle, sans ombre portée, sans halo, sans reflet ni lumière colorée du fond "
		 "sur la cité : elle ne contient aucune touche de magenta ni de rose vif. ")


def _de(sujet):
	"""« de Rome », « d'Orléans », « du Caire »."""
	if sujet.startswith("Le "):
		return "du " + sujet[3:]
	return ("d'" if sujet[0] in "AEIOUÉÈÂ" else "de ") + sujet


def toutes():
	out = {}
	for slug, sujet in CITES.items():
		out[f"cite_icon_{slug}"] = {"titre": slug, "prompt": f"Réalise l'image d'une petite icône de carte représentant "
									f"la cité {_de(sujet)}. {FORME}{colonies.STYLE}"}
	for t, r in COUPLES:
		out[f"cite_{t}_icon_{r}"] = {"titre": f"{t} — {r}", "prompt": f"Réalise l'image d'une petite icône de carte "
									 f"représentant {TYPES[t]}, dans l'architecture de sa région : {REGIONS[r]}. "
									 f"{FORME}{colonies.STYLE}"}
	assert all(e["prompt"].startswith("Réalise l'image") for e in out.values())
	return out


def preparer():
	tout = toutes()
	os.makedirs(DOSSIER, exist_ok=True)
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump(tout, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Icônes des cités — {len(tout)} prompts (Gemini, lot ; image 1 : `{REF}`)", ""]
	for k, e in tout.items():
		lignes += [f"**`{k}`**", "```", e["prompt"], "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(tout)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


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
	tout = toutes()
	rest = [k for k in tout if k not in _manifeste()["images"]]
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(tout)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


def _ranger(cible):
	colonies.ANCIENNES, ancien = ANCIENNES, colonies.ANCIENNES
	try:
		colonies._ranger_ancienne(cible)
	finally:
		colonies.ANCIENNES = ancien


def _recuperer(man, tout):
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in tout or cle in man["images"]:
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
		os.makedirs(BRUTES, exist_ok=True)
		brute = os.path.join(BRUTES, cle + (".jpg" if "jpeg" in part["inlineData"].get("mimeType", "") else ".png"))
		_ranger(brute)
		with open(brute, "wb") as f:
			f.write(octets)
		cible = os.path.join(TOWNS, cle + ".webp")
		_ranger(cible)
		detourer(brute, cible)
		colonies.sans_magenta(cible)
		colonies.alleger_icone(cible)
		man["images"][cle] = os.path.basename(cible)
		ecrites += 1
		print("  ✓", os.path.basename(cible))
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(tout)} au total")
	for e in erreurs:
		print("  ✗", e)


def avancer():
	man = _manifeste()
	tout = toutes()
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
		_recuperer(man, tout)
		return
	rest = [k for k in tout if k not in man["images"]]
	if not rest:
		print("Terminé : toutes les images sont générées.")
		return
	ref = colonies._ref_b64(REF)
	with open(REQUETES, "w", encoding="utf-8") as f:
		for k in rest:
			r = magasins.requete_gemini(tout[k]["prompt"], ref, "image/jpeg")
			r["generationConfig"]["imageConfig"]["aspectRatio"] = "3:2"
			f.write(json.dumps({"key": k, "request": r}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-cites-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(rest)} requête(s)) :", man["batch"])


def refaire(cles):
	man = _manifeste()
	for k in cles:
		nom = man["images"].pop(k, None)
		if nom:
			_ranger(os.path.join(TOWNS, nom))
			print("  ↺", nom)
	_manifeste(man)


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return refaire(sys.argv[2].split(","))
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_cites.py preparer|compter|avancer|refaire a,b")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
