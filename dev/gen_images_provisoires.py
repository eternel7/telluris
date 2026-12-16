#!/usr/bin/env python
# dev/gen_images_provisoires.py
# Images PROVISOIRES de docs/roadmap.md § 10, en LOT Gemini (batch, -50 %). Règles : docs/prompts_images.md.
#   - Combat devant la porte scellée (Mu) : la carte emprunte encore `antre_d_echidna.webp`
#     (`IMAGE_COMBAT_PORTE` de dev/gen_quetes_de_mu.py) → battle_maps/devant_la_porte_scellee01.webp.
#   - Sanctuaire-portail de Nidaros : portail générique `portail_de_temple_europe02.png`
#     (`IMG[NIDAROS]` de dev/gen_quetes_de_l_hekla.py) → towns/sanctuaire_portail_de_nidaros01.webp.
# Hors lot : le puits de Chartres (image propre, seule la GRILLE est provisoire) ; les types de propriété
# (images `chambre.jpg`…`domaine.jpg` + 30 régionales, plus d'emprunt d'auberge ni de chemin).
#
#   python dev/gen_images_provisoires.py preparer   → dev/batch/provisoires/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_provisoires.py compter    → images restantes et coût estimé
#   python dev/gen_images_provisoires.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_provisoires.py refaire porte_scellee  → remet ces clés au prochain lot (l'ancien fichier reste)
#   python dev/gen_images_provisoires.py appliquer  → jsons/images_provisoires_a_importer.json (lieux relus du dump)
#
# État : dev/batch/provisoires/manifeste.json. Jamais d'écrasement (nom libre suivant), image enregistrée
# en WebP (qualité 85, comme dev/gen_images_mu.py ; jpg d'origine des deux premières convertis le 16/12). Images branchées dans leur générateur (16/12) : `IMAGE_COMBAT_PORTE` + `grille_porte`
# (gen_quetes_de_mu), `IMG[NIDAROS]` (gen_quetes_de_l_hekla) ; `appliquer` vérifie l'accord manifeste ↔ générateur.
# La Hallgrímskirkja n'en a pas besoin : `portail_hallgrimskirkja01/02.webp` en base depuis le 11/12.

import base64
import io
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
DOSSIER = os.path.join(RACINE, "dev", "batch", "provisoires")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ECHECS = os.path.join(DOSSIER, "echecs")
RES = os.path.join(RACINE, "templates", "resources")
CIBLES = {"battlemap": os.path.join(RES, "battle_maps"), "lieu": os.path.join(RES, "towns")}

# ── Blocs communs (docs/prompts_images.md § 0.1, 0.5 quater), écrits EN ENTIER ──
STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
		 "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
		 "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
		 "aucun filigrane.")
BATTLEMAP = "La vue est aérienne. C'est une battlemap."


def _carte(sujet):
	"""Même cadrage que les cartes de l'Hekla (dev/gen_images_hekla._carte) : plan vertical lisible pour la grille."""
	return (f"Réalise l'image {sujet} Vue strictement verticale, prise de dessus comme un plan de table de jeu : "
			f"aucun horizon, aucun ciel, aucune paroi du fond vue en perspective ; tout le cadre est occupé par le sol "
			f"de la scène. Sol lisible, murs et obstacles nettement marqués, zones infranchissables bien distinctes du "
			f"sol praticable, sans personnage ni créature. {STYLE} {BATTLEMAP}")


# (clé, genre, base du fichier, titre, prompt)
ENTREES = [
	# Salle de combat de `donjon:devant_la_porte_scellee` (2 Naga + 1 murène géante, grade 4-5) : la chambre du
	# sceau de Mu tenue pendant que les Architectes gardent le passage de Cerbère. Même scène que le prompt du
	# lieu (docs/archives/lore/cites/20261126_prompts_quetes_de_mu.md, `chambre_du_sceau01`), vue de dessus.
	# Grille visée : 30 × 17 cases comme les autres cartes de Mu — sol de dalles (1), canaux peu profonds (5),
	# bassin profond et socle de la porte (0).
	("porte_scellee", "battlemap", "devant_la_porte_scellee", "Combat devant la porte scellée (Mu)", _carte(
		"d'une immense chambre souterraine sous une cité engloutie, où l'on se bat devant une porte colossale scellée, "
		"en format paysage large 16:9. Tout le long du bord supérieur de la carte, vu de dessus, le seuil massif "
		"d'une porte de pierre colossale, fermée, barrée d'un grand dispositif de pierre et de métal verdi où "
		"plusieurs logements ronds sont vides, comme si l'on en avait retiré des pièces avec soin. Le reste de la "
		"carte est un vaste sol de grandes dalles de pierre veinée d'or, fissurées, couvertes par endroits d'une "
		"vase séchée où s'impriment des empreintes géantes. Deux canaux d'eau peu profonde, larges et clairs, "
		"traversent la salle de part en part en serpentant, enjambés par des dalles plus hautes ; à gauche, ils se "
		"jettent dans un bassin d'eau noire et profonde aux bords nets, d'où quelque chose peut surgir. Quelques "
		"piliers carrés épais et des blocs de pierre effondrés font obstacle ; au milieu du bord inférieur, un "
		"passage dallé d'entrée. Des lanternes posées sur la pierre le long des murs, des reflets d'eau tremblants. "
		"Des symboles gravés seulement, aucune lettre.")),
	# `lieu:sanctuaire_portail_de_nidaros` (categorie portail) : relu sur sa description en base — nef de pierre
	# grise au bord d'un fjord, deux arches de lumière face à face (vapeur et soufre / hareng et cire), aucune
	# porte de bois. Aucun nom propre dans le prompt (§ 1 bis : texte peint), aucune croix (ordres sans foi).
	("nidaros", "lieu", "sanctuaire_portail_de_nidaros", "Le sanctuaire-portail de Nidaros", (
		"Réalise l'image de l'intérieur d'un sanctuaire de pierre grise au bord d'un fjord du Nord, en format "
		"paysage large 16:9. Une haute nef sobre de pierre gris-vert aux voûtes en arc brisé, aux piliers massifs, "
		"aux dalles usées et luisantes d'humidité ; de hautes fenêtres étroites aux petits carreaux sertis de plomb, "
		"ruisselantes de pluie, laissent deviner un fjord gris, des montagnes sombres couvertes de sapins et un ciel "
		"bas. Au milieu de la nef, deux grandes arches de pierre isolées se font face, chacune emplie d'un voile de "
		"lumière mouvante, comme une eau lumineuse dressée debout : dans l'arche de gauche, la lumière est blanche "
		"et tremblante, et une vapeur jaunâtre de soufre s'en échappe au ras des dalles ; dans l'arche de droite, la "
		"lumière est dorée et chaude comme celle de la cire, et à son pied attendent quelques tonneaux de harengs "
		"cerclés de fer et des caisses de marchand. Aucune porte de bois dans la nef : on n'en sort que par les "
		"arches. Lampes à huile sur des consoles de pierre, lumière grise de la pluie mêlée à l'éclat des arches. "
		"Aucun autel, aucune croix ni aucun symbole religieux. Aucun personnage. " + STYLE)),
]


def entrees():
	return {cle: {"genre": g, "base": b, "titre": t, "prompt": p} for cle, g, b, t, p in ENTREES}


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["prompt"].endswith(BATTLEMAP) for v in e.values() if v["genre"] == "battlemap")
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images provisoires de la roadmap (§ 10) — {len(e)} prompts (Gemini, lot)", "",
			  "Généré par `dev/gen_images_provisoires.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for cle, v in e.items():
		lignes += [f"**`{v['base']}` — {v['titre']}** ({v['genre']}, clé `{cle}`)", "```", v["prompt"], "```", ""]
	with open(PROMPTS_MD, "w", encoding="utf-8") as f:
		f.write("\n".join(lignes))
	print(f"{len(e)} prompts → {os.path.relpath(PROMPTS, RACINE)} (+ prompts.md)")


def _prompts():
	if not os.path.exists(PROMPTS):
		raise SystemExit("ERREUR : lancer d'abord `preparer`.")
	with open(PROMPTS, encoding="utf-8") as f:
		return json.load(f)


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


def _restantes(man, prompts):
	return {c: v for c, v in prompts.items() if c not in man["images"]}


def compter():
	rest = _restantes(_manifeste(), _prompts())
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	print(f"{len(rest)}/{len(ENTREES)} image(s) à générer ; en lot ≈ {len(rest) * unit:.2f} € ({unit:.3f} €/image)")


def _garder_echec(cle, octets, ext, motif, man):
	os.makedirs(ECHECS, exist_ok=True)
	n = sum(1 for e in man["echecs"] if e["cle"] == cle) + 1
	nom = f"{cle}_echec{n:02d}{ext}"
	with open(os.path.join(ECHECS, nom), "wb") as f:
		f.write(octets)
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/provisoires/echecs/{nom}", "motif": motif,
						  "lot": man["batch"]})


def _recuperer(man):
	prompts = _prompts()
	ecrites, erreurs = 0, []
	for cle, part, r in magasins.reponses_lot(man["batch"]):
		if cle not in prompts or cle in man["images"]:
			continue
		v = prompts[cle]
		if not part:
			motif = json.dumps(r.get("error") or r, ensure_ascii=False)[:300]
			man["echecs"].append({"cle": cle, "fichier": None, "motif": motif, "lot": man["batch"]})
			erreurs.append(f"{cle} : {motif}")
			continue
		octets = base64.b64decode(part["inlineData"]["data"])
		ext = ".jpg" if "jpeg" in part["inlineData"].get("mimeType", "") else ".png"
		rejet = magasins.image_degeneree(*magasins._mesures(octets))
		if rejet:
			_garder_echec(cle, octets, ext, f"image {rejet}", man)
			erreurs.append(f"{cle} : image {rejet} (gardée dans echecs/)")
			continue
		dossier = CIBLES[v["genre"]]
		nom = magasins.nom_libre(dossier, v["base"], ".webp")
		Image.open(io.BytesIO(octets)).convert("RGB").save(os.path.join(dossier, nom), "WEBP", quality=85, method=6)
		print(f"  ✓ {v['genre']} → {nom}")
		man["images"][cle] = nom
		ecrites += 1
	man["lots"].append(man["batch"])
	man["batch"] = None
	_manifeste(man)
	print(f"{ecrites} image(s) écrite(s), {len(erreurs)} échec(s), {len(man['images'])}/{len(prompts)} au total")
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
		return
	restantes = _restantes(man, _prompts())
	if not restantes:
		print("Terminé : toutes les images sont générées.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for cle, v in restantes.items():
			f.write(json.dumps({"key": cle, "request": magasins.requete_gemini(v["prompt"])}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-provisoires-{len(man['lots']) + 1}")
	_manifeste(man)
	print(f"Lot soumis ({len(restantes)} requête(s)) :", man["batch"])


def refaire(cles):
	man, prompts = _manifeste(), _prompts()
	inconnues = [c for c in cles if c not in prompts]
	if inconnues:
		raise SystemExit(f"ERREUR : clé(s) inconnue(s) : {', '.join(inconnues)}")
	if man.get("batch"):
		raise SystemExit("ERREUR : un lot est en cours ; le terminer d'abord (`avancer`).")
	for c in cles:
		ancien = man["images"].pop(c, None)
		if ancien:
			man.setdefault("remplacees", []).append({"cle": c, "fichier": ancien})
	_manifeste(man)
	print(f"{len(cles)} clé(s) à refaire : {', '.join(cles)}")


SORTIE = os.path.join(RACINE, "jsons", "images_provisoires_a_importer.json")


def docs_a_importer(par_id, images):
	"""PURE. Les lieux du dump `par_id` qui changent, COMPLETS (import = PUT complet, `_rev` réattaché par
	l'import) : image retenue au manifeste `images` ; la carte de combat reçoit aussi sa grille. L'image doit être
	celle que nomme le générateur du lieu (sinon son rejeu la défairait)."""
	import gen_quetes_de_l_hekla as hekla
	import gen_quetes_de_mu as mu
	cibles = {"porte_scellee": (mu.COMBAT_PORTE, mu.IMAGE_COMBAT_PORTE), "nidaros": (hekla.NIDAROS, hekla.IMG[hekla.NIDAROS])}
	sortie = []
	for cle, (id_, attendue) in cibles.items():
		if images.get(cle) != attendue:
			raise SystemExit(f"ERREUR : {cle} → {images.get(cle)} au manifeste, {attendue} dans le générateur du lieu.")
		if id_ not in par_id:
			raise SystemExit(f"ERREUR : {id_} absent du dump.")
		doc = {k: v for k, v in par_id[id_].items() if k != "_rev"}
		doc["image"] = attendue
		if id_ == mu.COMBAT_PORTE:
			doc["dimensions"] = {"x": mu.L_CARTE, "y": mu.H_CARTE}
			doc["cells"] = mu.grille_porte()
		if doc != {k: v for k, v in par_id[id_].items() if k != "_rev"}:
			sortie.append(doc)
	return sortie


def appliquer():
	dump = magasins._dump_le_plus_recent()
	par_id = {d["_id"]: d for d in magasins._docs(dump)}
	docs = docs_a_importer(par_id, _manifeste()["images"])
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
	print(f"{len(docs)} doc(s) (dump {os.path.basename(dump)}) → {os.path.relpath(SORTIE, RACINE)} :",
		  ", ".join(d["_id"] for d in docs) or "rien à changer")


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return refaire([c.strip() for c in sys.argv[2].split(",") if c.strip()])
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer, "appliquer": appliquer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_provisoires.py preparer|compter|avancer|appliquer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
