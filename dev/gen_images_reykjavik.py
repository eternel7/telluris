#!/usr/bin/env python
# dev/gen_images_reykjavik.py
# Images propres à Reykjavik (Auteur, 05/12/2026), hors boutiques : l'arrivée par le portail de la
# Hallgrímskirkja (16:9 → towns/, deux variantes, l'Auteur en garde une) et les portraits des quatre PNJ
# influents (16:9 → pnj/). Les boutiques et auberges passent par dev/gen_images_magasins.py.
# Règles : docs/prompts_images.md ; lore : docs/lore/cites/20260820_decrire_l_histoire_de_reykjavik.md.
#
#   python dev/gen_images_reykjavik.py preparer   → écrit dev/batch/reykjavik/prompts.json + prompts.md (gratuit)
#   python dev/gen_images_reykjavik.py compter    → nombre d'images restantes et coût estimé
#   python dev/gen_images_reykjavik.py avancer    → soumet le lot / suit / récupère (PAYANT), à rejouer jusqu'à « terminé »
#   python dev/gen_images_reykjavik.py refaire pnj_egill  → remet ces clés au prochain lot (l'ancien fichier reste)
#
# État : dev/batch/reykjavik/manifeste.json. Jamais d'écrasement (nom libre suivant), jamais de
# suppression : une image rejetée (uniforme, bruit) est GARDÉE dans dev/batch/reykjavik/echecs/ et sa
# clé repart au lot suivant. Même mécanique que dev/gen_images_hekla.py, sans monstres ni battlemaps.
# ⚠️ Aucun NOM propre dans un prompt (le modèle le peint en inscription) : rôle et apparence seuls.

import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_images_magasins as magasins  # noqa: E402

RACINE = magasins.RACINE
DOSSIER = os.path.join(RACINE, "dev", "batch", "reykjavik")
PROMPTS = os.path.join(DOSSIER, "prompts.json")
PROMPTS_MD = os.path.join(DOSSIER, "prompts.md")
MANIFESTE = os.path.join(DOSSIER, "manifeste.json")
REQUETES = os.path.join(DOSSIER, "requetes.jsonl")
ECHECS = os.path.join(DOSSIER, "echecs")
RES = os.path.join(RACINE, "templates", "resources")
CIBLES = {"lieu": os.path.join(RES, "towns"), "portrait": os.path.join(RES, "pnj")}
RATIO = "16:9"   # prompts_images § 0.3, lieux et portraits

# ── Blocs communs (docs/prompts_images.md § 0.1, 0.1 bis, 0.2), écrits EN ENTIER ──
STYLE = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
		 "peinture numérique détaillée, lumière naturelle, palette chaude et terreuse, proportions crédibles. "
		 "Aucun texte, aucune lettre, aucune inscription, aucun panneau lisible, aucun logo, aucune signature, "
		 "aucun filigrane.")
STYLE_PORTRAIT = ("Illustration de fantasy médiévale semi-réaliste, dans le style d'un RPG narratif 2D haut de gamme : "
				  "peinture numérique détaillée, lumière naturelle chaude, palette chaude et terreuse relevée de touches "
				  "de couleurs vives, proportions crédibles ; pas une photographie. Image entièrement dépourvue "
				  "d'écriture : aucun nom, aucune lettre, aucune signature, aucun monogramme, aucun filigrane, aucune "
				  "enseigne lisible.")
FOULE = ("Des ogres, des nains, des hobbits, des elfes et des humains vaquent à leur occupation. Ils sont en "
		 "proportions égales : les humains ne sont pas plus nombreux que les autres ; les ogres ne sont ni des orcs "
		 "ni des trolls : leur peau a un teint humain, rosé, hâlé, brun ou cuivré, jamais verte, jamais grise. "
		 "Pas de texte visible.")
# Templiers et Paladins de Telluris : ordres sans lien avec une foi (lore : aucune référence au christianisme).
SANS_CROIX = ("Les tabards et bannières des gardiens portent un emblème de tour et de flamme, sans aucune croix ; "
			  "aucun autel, aucun symbole religieux nulle part.")
# La Hallgrímskirkja : tour de basalte qui surveille le ciel (carte towns/reykjavík_capital.webp), portail vers
# Nidaros sous ses voûtes, bâtiment partagé Templiers (accès au monde) / Paladins (routes de l'île).
TOUR = ("de l'intérieur d'une très haute tour de garde de pierre grise, dans une cité portuaire du Grand Nord, terre de "
		"volcans et de dragons, en format paysage large 16:9. Une nef étroite et vertigineuse dont les voûtes montent "
		"très haut ; les piliers et les murs sont faits de colonnes de basalte hexagonales serrées les unes contre les "
		"autres, qui s'élèvent en gradins comme des orgues de pierre ; de hautes fenêtres étroites laissent tomber une "
		"lumière froide du Nord")
ARCHE = ("grande arche de pierre très ancienne, gravée de motifs géométriques qui luisent faiblement, dans laquelle "
		 "se tient une nappe de lumière blanche et dorée, verticale et mouvante comme un rideau d'eau lumineuse")


def _lieu(sujet):
	return f"Réalise l'image {sujet} {STYLE}"


def _portrait(sujet):
	return f"Réalise l'image du portrait illustré {sujet} {STYLE_PORTRAIT}"


# (clé, genre, base du fichier, titre, prompt)
ENTREES = [
	# ── L'arrivée par le portail (lieu:hallgrimskirkja) : deux cadrages du même lieu, l'Auteur en garde un ──
	("portail_nef", "lieu", "portail_hallgrimskirkja", "Hallgrímskirkja — la nef et l'arche", _lieu(
		f"{TOUR}. Au fond de la nef, une {ARCHE} : c'est un portail, d'où un voyageur vient de sortir, son manteau encore "
		"soulevé par un souffle de lumière. De part et d'autre de l'arche, deux gardes en armure de plaques et manteau "
		"gris montent la garde, lance en main. Sur un bas-côté, des chevaliers des routes en manteaux doublés de "
		"fourrure se penchent sur une grande carte d'île peinte sans aucune écriture, posée sur une table de bois "
		"sombre. Des voyageurs chargés de ballots attendent leur tour sur des bancs. "
		f"{FOULE} {SANS_CROIX}")),
	("portail_portes", "lieu", "portail_hallgrimskirkja", "Hallgrímskirkja — vue depuis l'arche vers la cité", _lieu(
		f"{TOUR}. La vue est prise depuis le seuil du portail, comme par le voyageur qui vient d'arriver : au premier "
		f"plan, de part et d'autre du cadre, le bord d'une {ARCHE}, dont la lueur éclaire les dalles. Devant, la nef "
		"descend vers de grandes portes de bois cerclées de fer, grandes ouvertes ; par elles, on voit une rue de "
		"maisons de pierre de basalte et de bois goudronné aux toits de tourbe verte, où montent les panaches blancs "
		"de sources chaudes, et au loin la baie grise et des montagnes enneigées. Dans la nef, deux gardes en armure "
		"de plaques et manteau gris contrôlent les arrivants ; un chevalier des routes en manteau doublé de fourrure "
		"montre la sortie à un voyageur. "
		f"{FOULE} {SANS_CROIX}")),

	# ── Portraits des PNJ influents (Auteur, 05/12 ; noms propres jamais écrits dans le prompt) ──
	("pnj_thorkell", "portrait", "gouverneur_nain_m_reykjavik", "Þorkell máni, gouverneur (nain)", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un nain d'âge mûr, nettement plus petit qu'un "
		"humain, tête et mains grandes pour sa taille, trapu et solide, la barbe brun-roux striée de gris tressée en "
		"deux nattes fermées par des anneaux de bronze, le regard calme et attentif de quelqu'un qui écoute avant de "
		"parler. Gouverneur élu d'une cité portuaire du Grand Nord, il se tient légèrement décalé du centre, une main "
		"posée à plat sur une grande table de bois sculptée d'entrelacs, et regarde droit vers le spectateur, sans "
		"hâte. Tenue : manteau de laine bleu-gris doublé de fourrure de phoque, fermé par une grande broche de bronze, "
		"tunique brodée, ceinture de cuir ; aucun bijou ostentatoire. Le mobilier est fait pour des humains et paraît "
		"grand à côté de lui. Décor : une salle de bois sombre aux poutres sculptées, un feu de tourbe dans un foyer de "
		"pierre ; derrière lui, une fenêtre ouverte sur une baie grise où montent les fumées blanches de sources "
		"chaudes.")),
	("pnj_snorri", "portrait", "diseur_de_loi_hobbit_m_reykjavik", "Snorri Sturluson, diseur de la loi (hobbit)", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un hobbit adulte d'une quarantaine d'années, "
		"de toute petite taille, pieds nus, aux cheveux châtains bouclés et à la courte barbe soignée, le visage vif et "
		"un peu malicieux, la bouche entrouverte comme au milieu d'une phrase qu'il connaît par cœur. Diseur de la loi "
		"d'une assemblée du Grand Nord, qui récite la loi de mémoire : il se tient debout sur une pierre plate de lave "
		"noire pour qu'on le voie, légèrement décalé du centre, une main levée pour marquer le rythme, et regarde droit "
		"vers le spectateur. Il ne tient ni livre ni rouleau : la loi n'est pas écrite. Tenue : manteau de laine verte "
		"bordé de galon tissé, tunique claire, ceinture à boucle d'argent. Décor : en plein air, une plaine d'herbe "
		"rase entre des falaises de lave, sous un ciel bas et lumineux ; au loin, floue, une assemblée assise sur "
		"l'herbe.")),
	("pnj_gunnarr", "portrait", "commandeur_humain_m_reykjavik", "Gunnarr Hámundarson, commandeur templier (humain)", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un humain d'une trentaine d'années, grand, "
		"athlétique et beau, aux cheveux blonds tombant sur les épaules, au regard clair et posé, une ride de "
		"lassitude au coin des yeux. Commandeur d'un ordre de chevaliers gardiens qui garde un portail, il se tient "
		"légèrement décalé du centre, appuyé sur une longue hallebarde à large fer (un atgeir), et regarde droit vers "
		"le spectateur avec une politesse tranquille. Tenue : armure de plaques sombre, manteau de laine grise doublé "
		"de fourrure, tabard à l'emblème de tour et de flamme, sans aucune croix ni symbole religieux. Décor : un mur "
		"de colonnes de basalte hexagonales ; par une meurtrière, une colline verte sous un ciel du Nord ; dans "
		"l'ombre derrière lui, la lueur dorée d'une arche de lumière.")),
	("pnj_egill", "portrait", "ulfhednar_ogre_m_reykjavik", "Egill Skallagrímsson, chef des Ulfheðnar (ogre)", _portrait(
		"d'un personnage de fantasy médiévale, format paysage large 16:9. Un ogre dans la force de l'âge, bien plus "
		"grand et massif qu'un humain, la peau épaisse au teint humain hâlé, jamais verte ni grise, le crâne lourd et "
		"épais, le front bas, les sourcils broussailleux, une barbe noire hirsute, de petits crocs pointant de la "
		"lèvre inférieure ; laid et impressionnant, mais l'œil vif et un sourire de poète moqueur. Chef de chasseurs "
		"qui portent la peau du loup, il se tient légèrement décalé du centre, une hache à long manche posée sur "
		"l'épaule, et regarde droit vers le spectateur. Tenue : une peau de loup entière jetée sur les épaules, la "
		"tête du loup en capuchon rabattu dans le dos, tunique de cuir et de laine, de lourds bracelets d'argent "
		"aux deux bras. Décor : un champ de lave couvert de mousse et saupoudré de neige, des fumerolles au loin, "
		"un ciel bas où passe, minuscule, la silhouette d'un grand monstre volant.")),
]


def entrees():
	return {cle: {"genre": g, "base": b, "titre": t, "prompt": p} for cle, g, b, t, p in ENTREES}


def preparer():
	os.makedirs(DOSSIER, exist_ok=True)
	e = entrees()
	assert len(e) == len(ENTREES), "clé en double"
	assert all(v["prompt"].startswith("Réalise l'image") for v in e.values())
	assert all(v["genre"] in CIBLES for v in e.values())
	with open(PROMPTS, "w", encoding="utf-8") as f:
		json.dump(e, f, ensure_ascii=False, indent="\t")
	lignes = [f"# Images de Reykjavik — {len(e)} prompts (Gemini)", "",
			  "Généré par `dev/gen_images_reykjavik.py preparer`. Règles : `docs/prompts_images.md`.", ""]
	for genre, titre in (("lieu", "Lieux (16:9)"), ("portrait", "Portraits (16:9)")):
		lignes += [f"## {titre}", ""]
		for cle, v in e.items():
			if v["genre"] == genre:
				lignes += [f"**`{v['base']}` — {v['titre']}** (clé `{cle}`)", "```", v["prompt"], "```", ""]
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


def requete(v):
	r = magasins.requete_gemini(v["prompt"])
	r["generationConfig"]["imageConfig"]["aspectRatio"] = RATIO
	return r


def _restantes(man, prompts):
	return {c: v for c, v in prompts.items() if c not in man["images"]}


def compter():
	man, prompts = _manifeste(), _prompts()
	rest = _restantes(man, prompts)
	unit = magasins.EUR_PAR_IMAGE_INTERACTIF * magasins.REMISE_BATCH
	par_genre = {}
	for v in rest.values():
		par_genre[v["genre"]] = par_genre.get(v["genre"], 0) + 1
	print(f"{len(rest)}/{len(prompts)} image(s) à générer {par_genre} ; en lot ≈ {len(rest) * unit:.2f} €"
		  f" ({unit:.3f} €/image)")


def _garder_echec(cle, octets, ext, motif, man):
	os.makedirs(ECHECS, exist_ok=True)
	n = sum(1 for e in man["echecs"] if e["cle"] == cle) + 1
	nom = f"{cle}_echec{n:02d}{ext}"
	with open(os.path.join(ECHECS, nom), "wb") as f:
		f.write(octets)
	man["echecs"].append({"cle": cle, "fichier": f"dev/batch/reykjavik/echecs/{nom}", "motif": motif,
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
		nom = magasins.nom_libre(dossier, v["base"], ext)
		with open(os.path.join(dossier, nom), "wb") as f:
			f.write(octets)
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
		return  # bilan d'abord : le lot suivant (échecs) part au prochain `avancer`
	restantes = _restantes(man, _prompts())
	if not restantes:
		print("Terminé : toutes les images sont générées.")
		return
	with open(REQUETES, "w", encoding="utf-8") as f:
		for cle, v in restantes.items():
			f.write(json.dumps({"key": cle, "request": requete(v)}, ensure_ascii=False) + "\n")
	man["batch"] = magasins.soumettre_lot(REQUETES, man["modele"], f"images-reykjavik-{len(man['lots']) + 1}")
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


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	if len(sys.argv) == 3 and sys.argv[1] == "refaire":
		return refaire([c.strip() for c in sys.argv[2].split(",") if c.strip()])
	actions = {"preparer": preparer, "compter": compter, "avancer": avancer}
	if len(sys.argv) != 2 or sys.argv[1] not in actions:
		raise SystemExit("Usage : gen_images_reykjavik.py preparer|compter|avancer|refaire <clé,clé…>")
	actions[sys.argv[1]]()


if __name__ == "__main__":
	main()
