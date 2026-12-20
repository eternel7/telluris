"""dev/gen_bois_fabrication.py — rareté `peu commun` corrigée, rondins et bois des légendes (plan_bois.md).

Passe AVANT comme APRÈS l'import du lot (CLAUDE.md § 14 bis) : on affirme l'état final et
l'idempotence, jamais un delta exact contre le dump.
"""

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))

import bois_table  # noqa: E402
import gen_bois_fabrication as gen  # noqa: E402
from utils import commande, fabrication  # noqa: E402

UNE_LEGENDE = "item:Branche_du_Fusang"

RONDIN_IF = {"_id": "item:Rondin_de_If", "_rev": "1-a", "type": "item", "nom": "Rondin d'If",
			 "rarete": "peu commun", "sous_categorie": "rondin", "tags": ["bois", "a_couper", "essence_if"]}
BRANCHE_IF = {"_id": "item:Branche_de_If", "_rev": "1-b", "type": "item", "nom": "Branche d'If",
			  "rarete": "peu commun", "sous_categorie": "branche", "tags": ["bois", "essence_if"]}
RONDIN_SANTAL = {"_id": "item:Rondin_de_Santal", "_rev": "1-c", "type": "item", "rarete": "rare",
				 "sous_categorie": "rondin", "tags": ["bois", "a_couper", "essence_santal"], "note": "à la main"}
DUMP = [RONDIN_IF, BRANCHE_IF, RONDIN_SANTAL]


def _monde(docs, sortie):
	monde = {d["_id"]: d for d in docs}
	monde.update({d["_id"]: d for d in sortie})
	return monde


def test_premier_passage_corrige_pose_et_cree():
	sortie, absents = gen.generer(DUMP)
	monde = _monde(DUMP, sortie)
	assert monde["item:Branche_de_If"]["rarete"] == "peu_commun"
	assert monde["item:Rondin_de_If"]["rarete"] == "peu_commun"
	assert fabrication.apporte(monde["item:Rondin_de_If"])
	assert monde["item:Rondin_de_Santal"]["note"] == "à la main"           # PUT complet : rien ne se perd
	assert all("_rev" not in d for d in sortie)
	assert set(bois_table.LEGENDES) <= set(monde)
	# Les rondins absents de ce faux dump sont signalés, jamais créés.
	assert set(absents) == set(bois_table.ESSENCES) - {d["_id"] for d in DUMP}


def test_relance_apres_import_rend_un_lot_vide():
	sortie, _ = gen.generer(DUMP)
	apres = list(_monde(DUMP, sortie).values())
	assert gen.generer(apres)[0] == []


def test_une_legende_deja_en_base_garde_sa_description():
	retouchee = dict(gen.doc_legende(UNE_LEGENDE), description="Retouchée dans /admin/table.",
					 fabrication={"nom": "ancien", "modificateurs": {}})
	sortie, _ = gen.generer(DUMP + [retouchee])
	doc = {d["_id"]: d for d in sortie}[UNE_LEGENDE]
	assert doc["description"] == "Retouchée dans /admin/table."
	assert doc["fabrication"] == gen.doc_legende(UNE_LEGENDE)["fabrication"]


def test_bois_des_legendes_famille_bois_sans_creature_et_bien_cibles():
	epee = {"categorie": "arme", "tags": ["cac", "tranchant"]}
	capuchon = {"categorie": "armure", "slots": ["tete"], "tags": ["armure_tissu"]}
	for item_id in bois_table.LEGENDES:
		doc = gen.doc_legende(item_id)
		assert fabrication.familles_matiere(doc) == ["bois"], item_id
		assert fabrication.rarete_minimale_matiere(doc) is None, item_id   # rareté cohérente
		assert not commande.matiere_acceptee({}, doc, epee), item_id
		assert not commande.matiere_acceptee({}, doc, capuchon), item_id
	# Aucun tag d'ouverture large, dans toute la table.
	for item_id, entree in gen.entrees().items():
		assert not {"fabrication_arme", "fabrication_armure"} & set(entree["tags"]), item_id


def test_contre_le_dump_le_plus_recent_avant_et_apres_import():
	chemins = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not chemins:
		return
	with open(chemins[-1], encoding="utf-8") as f:
		docs = json.load(f)["docs"]
	sortie, absents = gen.generer(docs)
	assert absents == []
	assert gen.controler(sortie, docs) == []
	monde = _monde(docs, sortie)
	assert not any(d.get("rarete") == "peu commun" for d in monde.values() if d.get("type") == "item")
	assert gen.generer(list(monde.values()))[0] == []
