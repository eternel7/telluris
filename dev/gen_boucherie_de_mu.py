#!/usr/bin/env python
# dev/gen_boucherie_de_mu.py
# Mu-la-Centrale : une boucherie au marché du Dôme (demande du 28/11/2026). Le marché n'avait aucun lieu qui
# dépèce les carcasses (les bêtes des failles, les murènes de la lisière…) : on y entre depuis le marché.
#
#   lieu:boucherie_des_failles_de_mu   catégorie `boucherie` (dépeçage, rayon, flux de la cité), parent lieu:mu,
#                                      porte DANS le marché (lien (0, 0) ↔ (0, 0), comme la réserve de l'Institut)
#   pnj:tamati_kotuku                  le boucher, ogre (le marché n'avait aucun étal tenu par un ogre)
#
#   Noms contrôlés contre le dump : aucun `nom` / `prenom` / `label` / entrée `pnj` ne partage un mot avec eux.
#   Images (lot Gemini) : entrées `boucher_ogre_m_boucherie_des_failles01` et `boucherie_des_failles_de_mu01`
#   de dev/gen_images_mu.py.
#   DELTA seul (CLAUDE.md §18) : rien de déjà au dump n'est ressorti.
#
# Usage : python dev/gen_boucherie_de_mu.py [jsons/telluris-dump-….json]

import importlib.util
import json
import os
import re
import sys
import unicodedata

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


M = _charger("gen_mu_temples_marche")
V = M.V

SORTIE = os.path.join(RACINE, "jsons", "boucherie_de_mu_a_importer.json")

BOUCHERIE = "lieu:boucherie_des_failles_de_mu"
BOUCHER = "pnj:tamati_kotuku"
NOM_BOUCHER = "Tamati Kōtuku"
LABEL = "La boucherie des Failles"

M.PORTRAITS[BOUCHER] = "boucher_ogre_m_boucherie_des_failles01.webp"
M.IMAGES_LIEUX[BOUCHERIE] = "boucherie_des_failles_de_mu01.webp"


def boucher():
	return M.pnj(
		BOUCHER, NOM_BOUCHER, "ogre",
		"Boucher du marché du Dôme : il découpe ce que les chasseurs remontent des failles.",
		"Un ogre immense, au tablier de cuir raide de sel, essuie un couperet de pierre noire. Derrière lui, des "
		"quartiers de chair pâle pendent à des crochets de corail. « Ce que les chasseurs remontent des failles, je le "
		"découpe. Le reste, la mer le garde. »",
		[("manger", "« Qu'est-ce qu'on mange, à Mu ? »",
		  "« Ce qui pousse contre la paroi, ce que les pêcheurs ramènent quand ils osent, et ce que les failles laissent "
		  "sortir. » Il tapote un quartier marbré. « De la murène géante. Dure comme une corde, mais ça nourrit une rue "
		  "entière. »"),
		 ("acheter", "« Vous prenez ce qu'on vous apporte ? »",
		  "« Tout ce qui a été une bête et ne l'est plus. Posez-le sur le billot : la chair, les os, le cuir, je vous dis "
		  "ce que ça vaut. Je ne demande pas où vous l'avez tué. Seulement si c'est frais. »"),
		 ("poisson", "« Et le poisson ? »",
		  "« Le poisson, c'est Rūrū, quand il en a. » Il hausse ses épaules énormes. « Moi, je prends ce qui a des "
		  "crocs. »")])


def docs_neufs():
	lieu = M.lieu(
		BOUCHERIE, LABEL,
		"Une échoppe de pierre au fond du marché, où pendent à des crochets de corail des quartiers de chair pâle et "
		"des peaux marbrées. Un billot noir, des seaux d'eau salée, et une odeur de sel et de fer que les lanternes ne "
		"parviennent pas à couvrir.",
		categorie="boucherie",
		pnj_=[M.present(BOUCHER, NOM_BOUCHER, "Un ogre immense au tablier raide de sel, derrière un billot noir.")])
	lien = M.lien(M.MARCHE, (0, 0), "Revenir au marché du Dôme", BOUCHERIE, "Entrer à la boucherie des Failles")
	return [lieu, boucher(), lien]


def _mots(s):
	return set(re.findall(r"[a-z]+", unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()))


VIDES = {"la", "le", "les", "des", "de", "du"}


def doublons_de_nom(par_id):
	"""Mots du nom du boucher et du libellé déjà portés par un nom, un prénom, un libellé ou une entrée `pnj`."""
	pris = set()
	for d in par_id.values():
		for cle in ("nom", "prenom", "label"):
			if isinstance(d.get(cle), str):
				pris |= _mots(d[cle])
		for e in d.get("pnj") or []:
			if isinstance(e, dict) and isinstance(e.get("nom"), str):
				pris |= _mots(e["nom"])
	neufs = _mots(NOM_BOUCHER) | (_mots(LABEL) - VIDES - {"boucherie"})
	return sorted(neufs & pris)


def main(argv):
	sys.stdout.reconfigure(encoding="utf-8")
	with open(V.dernier_dump(argv), encoding="utf-8") as f:
		dump = json.load(f)
	par_id = {d["_id"]: d for d in dump["docs"]}
	if M.MARCHE not in par_id:
		sys.exit(f"ERREUR : {M.MARCHE} absent du dump")
	docs = docs_neufs()
	fautes = V.controler(docs, par_id)
	fautes += [f"_id déjà au dump : {d['_id']}" for d in docs if d["_id"] in par_id]
	fautes += [f"nom déjà pris : {m}" for m in doublons_de_nom(par_id)]
	if fautes:
		sys.exit("ERREUR :\n  " + "\n  ".join(fautes))
	with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(docs, ensure_ascii=False, indent=2) + "\n")
	print(f"{len(docs)} docs → {os.path.relpath(SORTIE, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
