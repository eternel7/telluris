# utils/images_relais.py
# Relais WebP (pur) — Auteur, 24/12/2026 : les PNG / JPG du dépôt sont passés en WebP sans réécrire la
# base. Un doc qui cite encore `x.png` ou `x.jpg` est servi par `x.webp`, même dossier, même nom.
#   - Le fichier demandé, s'il existe, gagne TOUJOURS (images citées par des docs de joueurs : gardées).
#   - ⚠️ Tout test d'existence ou ouverture d'une image nommée par la DONNÉE passe par `existe` / `chemin`,
#     jamais par `os.path.exists` : sinon l'image servie par le mount passerait pour absente.
#   - ⚠️ Deux noms venus l'un d'un doc de joueur, l'autre du dossier, se comparent par `identite` (ou
#     `nom_present`) : le doc garde `x.jpg`, la liste du dossier dit `x.webp`.
# Côté HTTP : `statiques.RelaisWebp`. Conversion : `dev/convertir_jpg_webp.py relais`.

import os

EXT_RELAYEES = (".png", ".jpg", ".jpeg")


def nom_webp(nom: str) -> str | None:
	"""`x.png` → `x.webp` ; None si l'extension n'est pas relayée."""
	base, ext = os.path.splitext(nom or "")
	return base + ".webp" if base and ext.lower() in EXT_RELAYEES else None


def chemin(voulu: str, existe_fn=os.path.isfile) -> str | None:
	"""Fichier réel derrière un chemin d'image : lui-même, sinon son WebP, sinon None."""
	if existe_fn(voulu):
		return voulu
	webp = nom_webp(voulu)
	return webp if webp and existe_fn(webp) else None


def existe(voulu: str) -> bool:
	return chemin(voulu) is not None


def identite(nom: str) -> str:
	"""Clé de COMPARAISON de deux noms : `x.jpg` et `x.webp` sont la même image."""
	return (nom_webp(nom) or nom or "").lower()


def nom_present(nom: str, presents) -> str:
	"""Nom à chercher dans une LISTE de fichiers : son WebP si lui seul y est, sinon le nom tel quel."""
	webp = nom_webp(nom)
	return webp if webp and nom not in presents and webp in presents else nom
