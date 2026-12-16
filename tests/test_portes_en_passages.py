# tests/test_portes_en_passages.py
# dev/gen_portes_en_passages.py : portes de rempart hors de France → un lien `passage` interne à la carte.
# Valable avant comme après l'import du lot (CLAUDE.md § 14 bis) : on affirme l'état FINAL (dump + lot).

import glob
import importlib.util
import json
import os

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_portes_en_passages.py")
	spec = importlib.util.spec_from_file_location("gen_portes_en_passages", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()


def _lieu(i, cat="Porte de rempart", parent="lieu:cite", label=None):
	return {"_id": i, "type": "lieu", "categorie": cat, "lieu_parent": parent, "label": label or i}


def _lien(i, a, pa, b, pb, label_a=None):
	return {"_id": i, "type": "connection", "metadata": {"type": "poste de garde", "status": "ouvert"},
			"nodes": [{"lieu": a, "pos": pa, **({"label": label_a} if label_a else {})}, {"lieu": b, "pos": pb}]}


def _monde(pays="lieu:ailleurs"):
	docs = [
		{"_id": pays, "type": "lieu", "categorie": "pays"},
		_lieu("lieu:cite", cat="ville", parent=pays),
		_lieu("lieu:cite_porte_nord_exterieur"), _lieu("lieu:cite_porte_nord_interieur"),
		_lien("link:cite_porte_nord_carte_exterieur", "lieu:cite", [3, 9], "lieu:cite_porte_nord_exterieur", [0, 0],
			  label_a="au-delà des remparts"),
		_lien("link:cite_porte_nord_carte_interieur", "lieu:cite", [4, 7], "lieu:cite_porte_nord_interieur", [0, 0]),
		_lien("link:cite_porte_nord_passage", "lieu:cite_porte_nord_exterieur", [0, 0],
			  "lieu:cite_porte_nord_interieur", [0, 0]),
	]
	return {d["_id"]: d for d in docs}


def test_une_paire_devient_un_passage_et_tout_lancien_part():
	neufs, suppressions, erreurs = G.convertir(_monde())
	assert erreurs == []
	assert neufs == [{"_id": "link:cite_3_9_to_cite_4_7", "type": "connection", "metadata": G.METADATA, "nodes": [
		{"lieu": "lieu:cite", "pos": [4, 7], "label": G.LABEL_DEDANS},
		{"lieu": "lieu:cite", "pos": [3, 9], "label": "au-delà des remparts"}]}]
	assert {s["_id"] for s in suppressions} == {"lieu:cite_porte_nord_exterieur", "lieu:cite_porte_nord_interieur",
												"link:cite_porte_nord_carte_exterieur", "link:cite_porte_nord_carte_interieur",
												"link:cite_porte_nord_passage"}
	assert all(s["_deleted"] is True and len(s) == 2 for s in suppressions)


def test_le_libelle_du_dedans_est_garde_sil_existe():
	monde = _monde()
	monde["link:cite_porte_nord_carte_interieur"]["nodes"][0]["label"] = "Entrer dans le Palais"
	assert G.convertir(monde)[0][0]["nodes"][0]["label"] == "Entrer dans le Palais"


def test_les_portes_de_france_restent():
	assert G.convertir(_monde(pays=G.FRANCE)) == ([], [], [])


def test_paire_incomplete_refusee():
	monde = _monde()
	del monde["link:cite_porte_nord_carte_interieur"]
	assert G.convertir(monde)[2]


def _dump():
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	with open(dumps[-1], encoding="utf-8") as f:
		return {d["_id"]: d for d in json.load(f)["docs"]}


def test_contre_le_dump_letat_final_na_plus_de_porte_hors_de_france():
	"""Dump + lot : plus aucune porte hors de France, chaque passage sur deux cases praticables de sa carte, et
	le rejeu n'a plus rien à écrire — vrai avant comme après l'import."""
	base = _dump()
	neufs, suppressions, erreurs = G.convertir(base)
	assert erreurs == []
	final = dict(base)
	for s in suppressions:
		final.pop(s["_id"], None)
	final.update({d["_id"]: d for d in neufs})
	assert G.portes_hors_de_france(final) == set()
	assert G.convertir(final) == ([], [], [])
	for l in [d for d in final.values() if d.get("type") == "connection"]:
		assert all(n.get("lieu") in final for n in l["nodes"]), l["_id"]
	for l in neufs:
		cells = final[l["nodes"][0]["lieu"]]["cells"]
		assert all(cells[n["pos"][1]][n["pos"][0]] != 0 for n in l["nodes"]), l["_id"]
