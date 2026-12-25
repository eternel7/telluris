# Marchands de Rome (Auteur, 25/12/2026) : contenu authoré, cases, règle de nuit par visage, prompts.
# Le dump le plus récent peut DÉJÀ contenir le lot (CLAUDE.md §14 bis) : on construit contre le dump privé de lui.
import json
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "dev"))

import gabarits_rome as rome  # noqa: E402
import gen_images_magasins as images  # noqa: E402
import gen_images_nuit_rome as nuit_rome  # noqa: E402
import gen_quetes_du_paradis as paradis  # noqa: E402
import grille_rome  # noqa: E402
import gen_rome_magasins as lot  # noqa: E402
from utils import enseignes, horaires, images_relais, lint_dialogues  # noqa: E402

LABELS = [b[1] for b in rome.SAINTE + rome.IVRE + rome.PEUPLE] + rome.AUBERGES
IDS = {"lieu:" + rome.slug(l) for l in LABELS}


@pytest.fixture(scope="module")
def base():
	docs = lot.spec_outils.charger(lot.spec_outils._dump_le_plus_recent())
	return [d for d in docs if d["_id"] not in IDS
			and not (d.get("type") == "connection" and any(n.get("lieu") in IDS for n in d.get("nodes") or []))]


@pytest.fixture(scope="module")
def cite(base):
	"""{_id: doc} : la cité à la grille relue et les docs existants que le lot réécrit."""
	return {d["_id"]: d for d in lot.refaire_la_cite(base)}


@pytest.fixture(scope="module")
def docs(base, cite):
	repertoire = lot.spec_outils.constantes_source(
		os.path.join(RACINE, "utils", "recrutement.py"),
		{"PRENOMS", "NOMS", "PRENOM_RACE_MUTUALISEE", "PRENOM_MUTUALISE_PROBA"})
	return lot.construire([cite.get(d["_id"], d) for d in base], repertoire)[0]


def test_chaque_toponyme_a_son_visage_son_decor_et_son_ancre():
	assert set(rome.QUARTIERS) == set(enseignes.TOPONYMES_PAR_LIEU[rome.CITE]) == set(lot.ANCRES)
	assert {v for v, _ in rome.QUARTIERS.values()} == set(rome.VISAGES) == set(lot.ENCEINTES)
	assert {rome.quartier(l) for l in LABELS} == set(rome.QUARTIERS)      # aucun quartier vide
	assert len(IDS) == len(LABELS)
	for visage, boutiques in (("sainte", rome.SAINTE), ("ivre", rome.IVRE), ("peuple", rome.PEUPLE)):
		assert {rome.visage(b[1]) for b in boutiques} == {visage}


def test_chaque_lieu_est_atteignable_et_dans_son_quartier(docs, cite):
	dedans = grille_rome.intra_muros(cite[rome.CITE]["cells"], cite[rome.CITE]["nav"])
	quartiers = {d["_id"]: rome.quartier(d["label"]) for d in docs if d["type"] == "lieu"}
	assert set(quartiers) == IDS
	cases = []
	for d in docs:
		if d["type"] == "connection":
			ici, la = d["nodes"]
			x, y = ici["pos"]
			assert (x, y) in dedans and lot.permise(quartiers[la["lieu"]], x, y), la["lieu"]
			cases.append((x, y))
	assert len(set(cases)) == len(IDS)


def test_le_rempart_ne_se_franchit_que_par_ses_portes(cite):
	doc = cite[rome.CITE]
	cells, nav = doc["cells"], doc["nav"]
	assert (len(cells[0]), len(cells)) == (doc["dimensions"]["x"], doc["dimensions"]["y"])
	place = grille_rome.PLACE_SAINT_PIERRE
	tout = grille_rome.joignables(cells, nav, place)
	assert len(tout) == sum(ligne.count(1) for ligne in cells)            # aucune zone isolée
	dedans = grille_rome.intra_muros(cells, nav)
	portes = [*grille_rome.PORTES.values(), grille_rome.PONTS["pont_du_sud"]]
	for p in portes:                                                      # un bout dedans, l'autre dehors
		assert (p[0] in dedans) != (p[-1] in dedans), p
	# Le ciel, un toit, le Colisée, le dôme : jamais praticables.
	assert not any(cells[y][x] == 1 for x, y in ((40, 3), (12, 12), (61, 24), (50, 19)))


def test_les_lieux_existants_et_les_pnj_tiennent_sur_la_grille(base, cite):
	doc = cite[rome.CITE]
	tout = grille_rome.joignables(doc["cells"], doc["nav"], grille_rome.PLACE_SAINT_PIERRE)
	for d in base:
		d = cite.get(d["_id"], d)
		if d.get("type") == "connection":
			for n in d["nodes"]:
				assert n["lieu"] != rome.CITE or tuple(n["pos"]) in tout, d["_id"]
	assert all(tuple(c) in tout for e in doc["pnj"] for c in e.get("cases") or [])


def test_la_guilde_est_dans_les_murs_entre_vatican_et_rome_ivre(cite):
	x, y = next(n["pos"] for n in cite[lot.GUILDE]["nodes"] if n["lieu"] == rome.CITE)
	assert (x, y) in grille_rome.intra_muros(cite[rome.CITE]["cells"], cite[rome.CITE]["nav"])
	assert lot.ANCRES["de Saint-Pierre"][0] < x < lot.ANCRES["du Panthéon"][0]


def test_la_grotte_de_la_louve_n_a_d_acces_que_par_saint_pierre(base, cite):
	"""Auteur, 25/12 : contrôle des Templiers, aucune connexion directe avec Rome."""
	liens = [cite.get(d["_id"], d) for d in base if d.get("type") == "connection"]
	voisins = {n["lieu"] for l in liens for n in l["nodes"] if paradis.GROTTE in {m["lieu"] for m in l["nodes"]}}
	assert voisins == {paradis.GROTTE, paradis.BASILIQUE}
	grotte = cite[paradis.GROTTE]
	assert grotte["lieu_parent"] == paradis.BASILIQUE
	assert grotte["acces"]["conditions"] == [paradis.EPREUVE_FAITE] and "Templiers" in grotte["acces"]["refus"]


def test_faustulus_raconte_l_origine_devant_la_grotte_ouverte(cite):
	doc = cite[lot.FAUSTULUS]
	assert not lint_dialogues.analyser_doc(doc)
	noeuds = doc["dialogue"]["noeuds"]
	avant = json.dumps(doc)
	lot.raconter_les_origines(doc)                                        # rejouable : le choix n'est pas doublé
	assert json.dumps(doc) == avant
	assert [c["id"] for c in noeuds["accueil"]["choix"]].count("origines") == 1
	images = {n["image"] for n in noeuds.values() if n.get("image")} | {cite[paradis.GROTTE]["image"]}
	assert len(images) == 2                                               # la grotte d'autrefois, celle d'aujourd'hui
	assert all(images_relais.existe(os.path.join(lot.RACINE, "templates/resources/towns", i)) for i in images)


def test_la_nuit_la_ville_sainte_ferme_et_l_ivre_reste_ouverte(docs):
	for d in docs:
		if d["type"] == "lieu" and rome.visage(d["label"]) != "peuple":
			assert horaires.ouvert_la_nuit(d) == (rome.visage(d["label"]) == "ivre"), d["_id"]


def test_chaque_boutique_a_un_tenancier_en_base(docs, base):
	pnj = {d["_id"] for d in base if d["_id"].startswith("pnj:marchand_")}
	noms = []
	for d in docs:
		if d["type"] == "lieu" and d["categorie"] != "auberge":
			assert d["pnj"][0]["character"] in pnj
			noms.append(d["pnj"][0]["nom"])
	assert len(set(noms)) == len(noms)


def test_les_prompts_suivent_le_visage_du_quartier(docs):
	entrees, ignores = images.entrees_de_cite({d["_id"]: d for d in docs if d["type"] == "lieu"}, rome.CITE, "Rome")
	assert not ignores and {e["key"] for e in entrees} == IDS
	labels = {d["_id"]: d["label"] for d in docs if d["type"] == "lieu"}
	for e in entrees:
		v = rome.VISAGES[rome.visage(labels[e["key"]])]
		assert v["style"] in e["image"]["prompt"], e["key"]
		if "du Colisée" in labels[e["key"]]:
			assert rome.COLISEE_INTACT in e["image"]["prompt"]           # Auteur, 25/12 : jamais en ruine
		assert images.ARCHITECTURE_DEFAUT["style"] not in e["image"]["prompt"]
		assert labels[e["key"]] not in e["image"]["prompt"]              # aucun nom propre peint en enseigne
		if e["portrait"]:
			assert v.get("tenue_fr", images.TENUE_FR) in e["portrait"]["prompt"]


def test_une_autre_cite_garde_son_gabarit():
	assert images.visage_de("lieu:orleans", "du Martroi") == {}
	assert images.architecture("lieu:orleans", "du Martroi") == images.ARCHITECTURE_DEFAUT


def test_prompt_de_nuit_par_visage(docs):
	jour = {d["_id"]: "x01.jpg" for d in docs if d["type"] == "lieu"}
	entrees = nuit_rome.entrees(docs, jour)
	assert set(entrees) == IDS
	for lid, e in entrees.items():
		visage = rome.visage(e["label"])
		assert (nuit_rome.OUVERT_IVRE in e["prompt"]) == (visage == "ivre"), lid
		assert ("CLOS pour la nuit" in e["prompt"]) == (visage == "sainte"), lid


def test_aucun_import_sans_toutes_ses_images(docs):
	complets = {d["_id"]: "i.jpg" for d in docs if d["type"] == "lieu"}
	jour, nuit = {"images": complets, "portraits": complets}, {"images": complets}
	finis, manques = lot.poser_images(docs, jour, nuit, lambda genre, f: True)
	assert not manques and all(d["images_nuit"] == ["i.jpg"] for d in finis if d["type"] == "lieu")
	assert lot.poser_images(docs, jour, {}, lambda genre, f: True)[1]
	assert lot.poser_images(docs, jour, nuit, lambda genre, f: False)[1]
