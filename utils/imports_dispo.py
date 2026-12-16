"""Fichiers à importer disponibles (pur) — menu ⋮ de la carte d'import de /admin.

Un `jsons/*_a_importer.json` est PROPOSÉ tant que la base ne le reflète pas :
- `nouveau`   : au moins un de ses docs est absent de la base → en tête de liste ;
- `different` : tous présents, mais au moins un diffère (hors `_rev`) → en fin de liste ;
- `identique` : déjà importé tel quel → non proposé.

Lecture de la base injectée (`get_fn(doc_id) -> dict | None`), BRUTE : un doc qui suit un
modèle (`db.config.suivre_modele`) serait vu « différent » à cause des champs posés à la lecture.
"""
import glob
import json
import os

MOTIF = "*_a_importer.json"
IGNORES = ("_rev",)


def docs_du_fichier(data) -> list | None:
	"""Les deux formats d'`/admin/import-bulk` : tableau d'objets ou `{"docs": [...]}`."""
	if isinstance(data, dict) and isinstance(data.get("docs"), list):
		return data["docs"]
	return data if isinstance(data, list) else None


def _sans_rev(doc: dict) -> dict:
	return {k: v for k, v in doc.items() if k not in IGNORES}


def statut_docs(docs: list, get_fn) -> dict:
	"""Compte des docs absents / différents ; `statut` = nouveau, different ou identique."""
	absents = differents = 0
	for doc in docs:
		if not isinstance(doc, dict) or not doc.get("_id"):
			absents += 1  # un doc sans `_id` est créé à chaque import
			continue
		en_base = get_fn(doc["_id"])
		if en_base is None:
			absents += 1
		elif _sans_rev(en_base) != _sans_rev(doc):
			differents += 1
	statut = "nouveau" if absents else ("different" if differents else "identique")
	return {"statut": statut, "absents": absents, "differents": differents}


def fichiers(dossier: str) -> list[str]:
	"""Noms (sans chemin) des fichiers à importer du dossier, triés."""
	return sorted(os.path.basename(p) for p in glob.glob(os.path.join(dossier, MOTIF)))


def chemin_sur(dossier: str, nom: str) -> str | None:
	"""Chemin d'un fichier DE LA LISTE seulement — le client ne choisit jamais un chemin."""
	return os.path.join(dossier, nom) if nom in fichiers(dossier) else None


def disponibles(dossier: str, get_fn) -> list[dict]:
	"""Fichiers proposés : `nouveau` d'abord, puis `different` ; illisibles écartés."""
	sortie = []
	for nom in fichiers(dossier):
		try:
			with open(os.path.join(dossier, nom), encoding="utf-8") as f:
				docs = docs_du_fichier(json.load(f))
		except (OSError, ValueError):
			continue
		if not docs:
			continue
		etat = statut_docs(docs, get_fn)
		if etat["statut"] != "identique":
			sortie.append({"fichier": nom, "total": len(docs), **etat})
	sortie.sort(key=lambda e: (e["statut"] != "nouveau", e["fichier"]))
	return sortie
