#!/usr/bin/env python
# dev/gen_rome_magasins.py
# Peuplement marchand de Rome (Auteur, 25/12/2026) : 76 boutiques + 10 auberges, contenu dans dev/gabarits_rome.py.
# UN SEUL fichier (CLAUDE.md §18), à rejouer après les images :
#
#   python dev/gen_rome_magasins.py provisoire → dev/batch/rome/lot.json (images provisoires, NE PAS importer)
#   python dev/gen_images_magasins.py preparer --cite lieu:rome --lot dev/batch/rome/lot.json   puis `avancer`
#   python dev/gen_images_nuit_rome.py preparer   puis `avancer`
#   python dev/gen_rome_magasins.py            → jsons/rome_magasins_a_importer.json (refuse s'il manque une image)
#
# Le fichier porte aussi la CITÉ (Auteur, 25/12) : grille relue par dev/grille_rome.py, lieux existants et PNJ remis
# sur une case praticable, grotte de la Louve passée SOUS Saint-Pierre (`refaire_la_cite`).
# Cases : intra-muros sur la grille relue, au plus près de l'ancre du quartier.
# Nuit (`utils/horaires.py`) : Rome ivre `ouvert_nuit`, Rome sainte `ferme_nuit` (hospices et métiers de garde
# compris), peuple sans tag. Tirages seedés : relancer sur le même dump redonne le même fichier.
# ⚠️ Déjà importé (ids au dump) : rien n'est réémis, un PUT complet effacerait les stocks.

import json
import os
import random
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gabarits_rome as rome  # noqa: E402
import grille_rome  # noqa: E402
import gen_magasins  # noqa: E402
import gen_orleans_magasins as orleans  # noqa: E402
import gen_quetes_du_paradis as paradis  # noqa: E402
import gen_spec_rhemi as spec_outils  # noqa: E402
import lignees  # noqa: E402
from gen_reykjavik_magasins import dans  # noqa: E402
from utils.horaires import TAG_FERME, TAG_OUVERT  # noqa: E402

GRAINE = 20261225
LOT = os.path.join(RACINE, "dev", "batch", "rome", "lot.json")
SORTIE = os.path.join(RACINE, "jsons", "rome_magasins_a_importer.json")
MANIFESTE_JOUR = os.path.join(RACINE, "dev", "batch", "rome", "images", "manifeste.json")
MANIFESTE_NUIT = os.path.join(RACINE, "dev", "batch", "rome", "nuit", "manifeste.json")

# Enceintes, en cases.
RIVE_GAUCHE = [(36, 9), (40.6, 7), (44, 11), (54, 8), (60, 8), (66, 10), (74, 18), (80.6, 25), (84.7, 28), (75, 32),
			   (66, 38), (77, 43), (74, 44), (56, 43.2), (44, 41), (40, 38), (43, 34), (41, 29), (36, 27.6), (30, 27), (23, 24),
			   (20.6, 20), (25, 18), (32.5, 15.6), (35, 14)]
TRASTEVERE = [(16, 23), (20, 23), (28, 29), (39, 33), (34, 38), (28, 39), (19, 38), (17, 33)]
CITE_IVRE = [(46, 14), (60, 12), (74, 18), (85, 28), (75, 32), (68, 38), (56, 39), (49, 33), (46, 28)]
ENCEINTES = {
	"sainte": ([[(5, 11), (33, 11), (33, 16), (23.5, 18.5), (21, 19.6), (5, 20)]], []),
	"ivre": ([CITE_IVRE], []),
	"peuple": ([RIVE_GAUCHE, TRASTEVERE], [CITE_IVRE]),
}
ANCRES = {
	"de Saint-Pierre": (20, 17), "du Vatican": (12, 19), "du Borgo": (23, 13), "de Saint-Ange": (30, 14),
	"de la Louve": (9, 17), "du Colisée": (67, 25), "du Panthéon": (49, 21), "du Forum": (54, 31),
	"du Palatin": (64, 34), "de Suburre": (59, 18), "du Trastevere": (24, 34), "du Tibre": (38, 28),
	"de l'Aventin": (59, 41), "du Champ de Mars": (34, 21), "de Ripa": (44, 38),
}
ECART_MIN = 2
GUILDE = "link:guilde_aventurier_exterieur01_to_rome"
# Lieux déjà en base à déplacer (case perdue sur la grille relue, guilde) ; les autres ne bougent pas.
DEPLACES = {
	"link:basilique_saint_pierre_to_rome": (17, 17),      # au pied des marches, sur la place
	"link:chateau_saint_ange_to_rome": (23, 17),          # devant le tambour
	"link:pantheon_de_rome_to_rome": (49, 24),            # sous le portique
	"link:bibliotheque_du_senat_to_rome": (55, 28),
	"link:antichambre_de_marozia_to_rome": (65, 37),
	GUILDE: (40, 19),      # rive gauche, entre le Vatican et la Rome ivre (Auteur, 25/12) ; elle était hors les murs
}
FAUSTULUS = "pnj:faustulus_de_la_porte"
GROTTE_OUVERTE = "grotte_de_la_louve01.webp"      # l'ancienne vue, bouche ouverte sur la butte
PNJ_DEPLACES = {FAUSTULUS: [[15, 22]]}      # toujours adossé au rempart
LIGNEES = tuple(r for r in lignees.POIDS if r not in lignees.MINORITAIRES)


def permise(quartier, x, y):
	"""PURE. La case est-elle dans l'enceinte de ce quartier, celle de son visage ?"""
	dedans, dehors = ENCEINTES[rome.QUARTIERS[quartier][0]]
	return any(dans(p, x, y) for p in dedans) and not any(dans(p, x, y) for p in dehors)


def placer(labels, candidats, deja):
	"""PURE. {label: case libre la plus proche de l'ancre, à `ECART_MIN` au moins des cases prises — à défaut
	(Vatican, enceinte exiguë) en diagonale d'une prise, puis à côté}. Un quartier
	après l'autre se sert tour à tour, pour qu'aucun ne déborde sur le voisin."""
	files = {}
	for l in labels:
		files.setdefault(rome.quartier(l), []).append(l)
	ordre = [f[i] for i in range(max(map(len, files.values()))) for f in files.values() if i < len(f)]
	prises, sortie = [tuple(p) for p in deja], {}
	for label in ordre:
		ax, ay = ANCRES[rome.quartier(label)]
		dedans = [c for c in candidats if permise(rome.quartier(label), *c)]
		libres = ([c for c in dedans if all(max(abs(c[0] - p[0]), abs(c[1] - p[1])) >= ECART_MIN for p in prises)]
				  or [c for c in dedans if all(abs(c[0] - p[0]) + abs(c[1] - p[1]) >= ECART_MIN for p in prises)]
				  or [c for c in dedans if c not in prises])
		if not libres:
			raise SystemExit(f"ERREUR : plus de case libre pour « {label} ».")
		sortie[label] = min(libres, key=lambda c: ((c[0] - ax) ** 2 + (c[1] - ay) ** 2, c[1], c[0]))
		prises.append(sortie[label])
	return sortie


def tags_nuit(visage):
	"""PURE. Règle de nuit du visage (Auteur, 25/12)."""
	return {"ivre": [TAG_OUVERT], "sainte": [TAG_FERME]}.get(visage, [])


def raconter_les_origines(faustulus):
	"""Mute : Frère Faustulus raconte l'origine de Rome, devant la grotte telle qu'elle s'ouvrait avant Saint-Pierre
	(Auteur, 25/12). Canon : frise fusionnée du 11/10 ; ni le père des jumeaux ni la fin de la Louve ne sont dits."""
	noeuds = faustulus["dialogue"]["noeuds"]
	choix = [c for c in noeuds["accueil"]["choix"] if c["id"] != "origines"]
	fin = next(i for i, c in enumerate(choix) if c["id"] == "fin")
	choix.insert(fin, {"id": "origines", "label": "« D'où vient Rome ? »", "next": "origines_grotte"})
	noeuds["accueil"]["choix"] = choix
	conge = {"id": "fin", "label": "(Prendre congé.)", "next": "fin"}

	def noeud(texte, suite, label, image=None):
		return {"texte": texte, "choix": [{"id": "suite", "label": label, "next": suite}, dict(conge)],
				**({"image": image} if image else {})}
	noeuds.update({
		"origines_grotte": noeud(
			"« D'une grotte. » Il montre la basilique du menton. « Avant Saint-Pierre, elle s'ouvrait sur la butte. Au fond, "
			"une porte. Personne ne sait qui l'a faite. Devant, une louve. » Il écarte les bras, et ce sont des bras d'ogre. "
			"« Plus grande que ça. »", "origines_jumeaux", "« Et les jumeaux ? »", GROTTE_OUVERTE),
		"origines_jumeaux": noeud(
			"« Le Tibre a posé leur panier à ses pieds. Elle les a nourris sur le seuil. Quand ils rampaient vers le fond, "
			"elle les ramenait par les langes. Elle ne les a jamais laissés passer. »",
			"origines_freres", "« Et une fois grands ? »", GROTTE_OUVERTE),
		"origines_freres": noeud(
			"« Romulus a tracé l'enceinte, de l'autre côté du fleuve. Rémus a enjambé le sillon et il est revenu ici, garder "
			"la porte. En ville, on raconte que son frère l'a tué. » Il hausse les épaules. « Un homme hors des murs, pour "
			"eux, c'est un mort. »", "origines_garde", "« Et la grotte, aujourd'hui ? »"),
		"origines_garde": noeud(
			"« Les frères de la Louve la veillent toujours. On a bâti Saint-Pierre par-dessus, pour qu'elle ne s'ouvre plus "
			"sur rien. On y descend par la nef, si mes frères lèvent leurs lances. »",
			"origines_louve", "« Qu'est devenue la Louve ? »"),
		"origines_louve": noeud(
			"Frère Faustulus remonte sur ses épaules son manteau de peau de loup. « On ne sait pas. » Il regarde de nouveau "
			"le rempart.", "accueil", "(Revenir à la conversation.)"),
	})


def refaire_la_cite(docs):
	"""Docs existants à réécrire : la cité (grille, PNJ), les liens déplacés, la grotte sous la basilique."""
	par_id = {d["_id"]: json.loads(json.dumps(d)) for d in docs
			  if d.get("_id") in {rome.CITE, paradis.GROTTE, paradis.FABIA, FAUSTULUS, *DEPLACES}}
	cite = grille_rome.relire(par_id[rome.CITE])
	for e in cite["pnj"]:
		if e["character"] in PNJ_DEPLACES:
			e["cases"] = PNJ_DEPLACES[e["character"]]
	for lid, case in DEPLACES.items():
		next(n for n in par_id[lid]["nodes"] if n["lieu"] == rome.CITE)["pos"] = list(case)
	grotte = dict(par_id[paradis.GROTTE], **{c: v for c, v in paradis.la_grotte().items()
											 if c in ("texte", "tags", "lieu_parent", "acces")},
				  image="grotte_de_la_louve02.webp")
	fabia = dict(par_id[paradis.FABIA], dialogue=paradis.fabia()["dialogue"])
	raconter_les_origines(par_id[FAUSTULUS])
	sortie = [cite, *(par_id[i] for i in DEPLACES), grotte, fabia, par_id[FAUSTULUS], paradis.lien_de_la_grotte()]
	for d in sortie:
		d.pop("_rev", None)
	return sortie


def construire(docs, repertoire):
	"""PURE. (docs du lot aux images PROVISOIRES, rapport)."""
	par_id = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	cite = par_id[rome.CITE]
	boutiques = [(b[0], b[1]) for b in rome.SAINTE + rome.IVRE + rome.PEUPLE]
	labels = [l for _, l in boutiques] + rome.AUBERGES
	poses = {d.get("label") for d in docs if d.get("lieu_parent") == rome.CITE} & set(labels)
	if poses:
		raise SystemExit(f"Déjà importé : {len(poses)} lieu(x) de Rome au dump, rien n'est réémis.")
	portes = orleans.portes_de(docs, par_id, rome.CITE)
	pnj = [c for e in cite.get("pnj") or [] for c in e.get("cases") or []]
	passages = {c for p in [*grille_rome.PONTS.values(), *grille_rome.PORTES.values()] for c in p}
	candidats = sorted(grille_rome.intra_muros(cite["cells"], cite["nav"]) - passages, key=lambda c: (c[1], c[0]))
	cases = placer(labels, candidats, [*portes, *pnj])

	rng = random.Random(GRAINE)
	noms_pris = {e.get("nom") for d in docs if isinstance(d.get("pnj"), list) for e in d["pnj"]
				 if isinstance(e, dict) and e.get("nom")}
	# Tous les portraits sont neufs : cinq Lignées à parts égales, mêlées ; Félins et Oni,
	# minoritaires, là où `rome.TENANCIERS_ECRITS` les écrit.
	tenanciers = [(LIGNEES[i % len(LIGNEES)], "MF"[(i // len(LIGNEES)) % 2]) for i in range(len(boutiques))]
	rng.shuffle(tenanciers)
	magasins, rapport = [], []
	for (cat, label), (race, sexe) in zip(boutiques, tenanciers):
		nom = spec_outils.tirer_nom(race, sexe, rng, repertoire, noms_pris)
		noms_pris.add(nom)
		if label in rome.TENANCIERS_ECRITS:      # graine à part : les autres tenanciers ne bougent pas
			race, sexe = rome.TENANCIERS_ECRITS[label]
			nom = spec_outils.tirer_nom(race, sexe, random.Random(f"{GRAINE}|{label}"), repertoire, noms_pris)
			noms_pris.add(nom)
		magasins.append({"categorie": cat, "label": label, "pos": list(cases[label]), "nom": nom,
						 "image": spec_outils.PREFIXE_IMAGE.get(cat, cat + "_europe") + "01.webp",
						 "portrait": f"marchand_{race}_{sexe.lower()}_{cat}01.webp",
						 "tags": tags_nuit(rome.visage(label))})
		rapport.append(f"  {rome.visage(label):7} {cat:34} {label:42} {cases[label]}  {nom} ({race} {sexe})")
	for label in rome.AUBERGES:
		magasins.append({"categorie": "auberge", "label": label, "pos": list(cases[label]),
						 "image": "auberge_europe01.webp", "tags": tags_nuit(rome.visage(label))})
		rapport.append(f"  {rome.visage(label):7} {'auberge':34} {label:42} {cases[label]}")
	res = gen_magasins.construire(docs, {"cite": rome.CITE, "magasins": magasins},
								  {m["image"] for m in magasins})
	if res["erreurs"]:
		raise SystemExit("ERREUR :\n  " + "\n  ".join(res["erreurs"]))
	return res["docs"], rapport + ["  ⚠ " + a for a in res["avertissements"]]


def poser_images(docs, jour, nuit, existe_fn):
	"""PURE (disque injecté). (docs aux images définitives, manques)."""
	sortie, manques = [], []
	for d in json.loads(json.dumps(docs)):
		if d["type"] == "lieu":
			lid = d["_id"]
			voulus = [("image", (jour.get("images") or {}).get(lid)), ("nuit", (nuit.get("images") or {}).get(lid))]
			if d.get("pnj"):
				voulus.append(("portrait", (jour.get("portraits") or {}).get(lid)))
			manques += [f"{lid} : {genre}" for genre, f in voulus if not f or not existe_fn(genre, f)]
			f = dict(voulus)
			plus = (nuit.get("supplements") or {}).get(lid, [])       # secondes versions gardées : tirées au sort
			manques += [f"{lid} : nuit {n}" for n in plus if not existe_fn("nuit", n)]
			d["image"], d["images_nuit"] = f["image"], [f["nuit"], *plus]
			if d.get("pnj"):
				d["pnj"][0]["portrait"] = f["portrait"]
		sortie.append(d)
	return sortie, manques


def _json(chemin):
	if not os.path.exists(chemin):
		return {}
	with open(chemin, encoding="utf-8") as f:
		return json.load(f)


def _ecrire(chemin, docs):
	os.makedirs(os.path.dirname(chemin), exist_ok=True)
	with open(chemin, "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print(f"{len(docs)} docs → {os.path.relpath(chemin, RACINE)}")


def main():
	from utils import images_relais
	source = spec_outils._dump_le_plus_recent()
	base = spec_outils.charger(source)
	repertoire = spec_outils.constantes_source(
		os.path.join(RACINE, "utils", "recrutement.py"),
		{"PRENOMS", "NOMS", "PRENOM_RACE_MUTUALISEE", "PRENOM_MUTUALISE_PROBA"})
	cite = refaire_la_cite(base)
	neufs = {d["_id"]: d for d in cite}
	docs, rapport = construire([neufs.get(d.get("_id"), d) for d in base], repertoire)
	print(f"relu {os.path.relpath(source, RACINE)}")
	if sys.argv[1:] == ["provisoire"]:
		print("\n".join(rapport))
		_ecrire(LOT, docs)
		return 0
	dossiers = {"portrait": orleans.DOSSIER_PNJ, "image": orleans.DOSSIER_TOWNS, "nuit": orleans.DOSSIER_TOWNS}
	docs, manques = poser_images(docs, _json(MANIFESTE_JOUR), _json(MANIFESTE_NUIT),
								 lambda genre, f: images_relais.existe(os.path.join(dossiers[genre], f)))
	if manques:
		raise SystemExit(f"ERREUR : {len(manques)} image(s) manquante(s) :\n  " + "\n  ".join(manques))
	_ecrire(SORTIE, cite + docs)
	return 0


if __name__ == "__main__":
	sys.exit(main())
