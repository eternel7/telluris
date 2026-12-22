"""dev/gen_fabrication_enfer.py — débouchés des dépouilles de l'Enfer (Auteur, 22/12/2026).

Passe AVANT comme APRÈS l'import du lot (CLAUDE.md § 14 bis) : on affirme l'état final (dump + lot)
et l'idempotence, jamais un delta exact contre le dump.
"""

import glob
import json
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import enfer_table  # noqa: E402
import gen_fabrication_enfer as gen  # noqa: E402
import gen_fabrication_matieres as gfm  # noqa: E402
import gen_trophees  # noqa: E402
from utils import carcasse, commande, fabrication  # noqa: E402

DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not DUMPS, reason="aucun dump sous jsons/")


@pytest.fixture(scope="module")
def docs():
	with open(DUMPS[-1], encoding="utf-8") as f:
		return json.load(f)["docs"]


@pytest.fixture(scope="module")
def monde(docs):
	m = {d["_id"]: d for d in docs}
	m.update({d["_id"]: d for d in gen.generer(docs)})
	return m


def _pieces(item_id, monde):
	"""La dépouille et tout ce que le jeu en débite ; échoue si le moteur devait créer un doc."""
	def interdit(doc):
		raise AssertionError("%s serait créé en jeu, sans bloc" % doc["_id"])
	doc = carcasse.assurer_decoupe(monde[item_id], monde.get, interdit)
	yield monde[item_id]
	for e in carcasse.entrees_decoupe(doc):
		yield from _pieces(e["item"], monde)


def test_chaque_piece_de_chaque_depouille_apporte_et_entre_quelque_part(monde):
	for slug in enfer_table.ESPECES:
		for doc in _pieces("item:" + slug, monde):
			assert fabrication.apporte(doc), doc["_id"]
			assert [t for t in doc["tags"] if t.startswith(gfm.TAG_FABRICATION_PREFIXE)], doc["_id"]
			assert doc["source_espece"] == "espece:" + slug


def test_toute_espece_infernale_a_depouille_est_couverte(monde):
	"""Hors dépouilles d'élémentaire (Ifrit : débris), aucune espèce `infernal` n'est oubliée."""
	for i, d in monde.items():
		if not i.startswith("espece:") or "infernal" not in (d.get("tags") or []):
			continue
		slug = i.split(":", 1)[1]
		butin = monde.get("item:" + slug) or {}
		if butin.get("sous_categorie") in gen.SOUS_CATEGORIES_DEPOUILLE:
			assert slug in enfer_table.ESPECES, slug


def test_palier_suit_la_dangerosite(monde):
	deroges = {"furie_alecto"}      # les trois sœurs au même palier (cf. table)
	for slug, ligne in enfer_table.ESPECES.items():
		if slug not in deroges:
			assert ligne[0] == gen_trophees.palier_espece(monde["espece:" + slug]), slug


def test_une_tete_infernale_entre_dans_une_arme_famille_monstre(monde):
	epee = {"_id": "item:e", "categorie": "arme", "tags": ["cac", "tranchant"], "bonus_degats": 1}
	tete = monde["item:demon_mineur_tete"]
	assert commande.tags_fabrication(epee) & set(tete["tags"])
	assert fabrication.familles_matiere(tete) == ["monstre"]


def test_les_blocs_deja_decides_sont_gardes():
	# Cerbère : tête écrite à la main avant ce lot, jamais remplacée par la table calculée.
	assert gfm.MATIERES["item:cerbere_tete"]["nom"] == "du Gardien Infernal"


def test_relance_apres_import_rend_un_lot_vide(monde):
	assert gen.generer(list(monde.values())) == []


def test_une_depouille_retouchee_en_base_nest_pas_reconstruite(monde):
	retouche = dict(monde, **{"item:harpie_des_suicides": dict(
		monde["item:harpie_des_suicides"], description="Retouchée.", poids=[1, 2])})
	assert gen.generer(list(retouche.values())) == []


def test_une_piece_sans_ligne_refuse_tout_le_lot(monde, monkeypatch):
	table = gen.entrees()
	table.pop("item:minos_queue_morceau")
	monkeypatch.setattr(gen, "entrees", lambda _table: table)
	with pytest.raises(ValueError, match="item:minos_queue_morceau"):
		gen.generer(list(monde.values()))


def test_lange_dechu_na_ni_patte_ni_queue_meme_si_lancien_lot_est_en_base(monde):
	"""La première version du lot le découpait en bête ailée : importée ou non, même état final."""
	attendu = {e["item"] for e in monde["item:ange_dechu"]["decoupe"]}
	assert attendu == {"item:ange_dechu_" + p for p in ("tete", "corps", "aile", "bras", "jambe")}
	patte = dict(monde["item:ange_dechu_jambe"], _id="item:ange_dechu_patte", partie="patte")
	ancien = dict(monde, **{
		"item:ange_dechu": dict(monde["item:ange_dechu"], decoupe=[
			{"item": "item:ange_dechu_tete", "quantite": 1, "fraction": 0.5},
			{"item": "item:ange_dechu_patte", "quantite": 2, "fraction": 0.5}]),
		"item:ange_dechu_tete": dict(monde["item:ange_dechu_tete"], poids=[7.0, 9.0]),
		"item:ange_dechu_patte": patte})
	lot = {d["_id"]: d for d in gen.generer(list(ancien.values()))}
	for i in ("item:ange_dechu", "item:ange_dechu_tete"):
		assert lot[i] == gfm._sans_rev(monde[i])
