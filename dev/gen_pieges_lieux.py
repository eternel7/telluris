#!/usr/bin/env python3
# dev/gen_pieges_lieux.py
# Lieux PIÉGÉS (Auteur, 23/12/2026) : zones de l'Enfer à rencontres, tombeaux et cryptes, catacombes et labyrinthe.
# N'ajoute que des TAGS (utils/pieges.py) : `pieges_<quantite>_<danger>` et `pieges_type_<cle>` (TYPES). Densité selon le lieu :
# 2-4 sauvage · 6-8 tombeau ou salle gardée · 10-12 quand le piège fait l'identité du lieu ; légers en début de jeu.
# Un lieu déjà réglé à la main garde sa quantité et son danger (Malebranche, Djinns) : seuls les types s'ajoutent.
# Un fichier par LOT (une demande = un fichier), delta seul ; rien n'est écrit pour un lot déjà en base.
#   python dev/gen_pieges_lieux.py [dump]   → jsons/<lot>_a_importer.json

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from utils import pieges  # noqa: E402

# lieu → (quantité, danger, types) ; quantité None = réglage de la base gardé
LIEUX_23_12 = {
	# Enfer : exploration ET combat (mêmes pièges)
	"lieu:chambres_du_vent": (3, 3, ("glyphe", "collet")),
	"lieu:salle_des_coffres": (10, 4, ("lame", "dard", "collet")),
	"lieu:basses_eaux_du_styx": (4, 3, ("ossements", "miasme")),
	"lieu:champ_des_tombeaux": (7, 3, ("braise", "ossements")),
	"lieu:rues_de_dite": (6, 3, ("lame", "braise", "collet")),
	"lieu:camp_des_legions": (7, 3, ("pieux", "collet")),
	"lieu:charnier_aux_mouches": (4, 3, ("miasme", "ossements")),
	"lieu:chancellerie_sans_lampes": (6, 3, ("glyphe", "dard")),
	"lieu:choeur_renverse": (4, 3, ("glyphe", "eboulis")),
	"lieu:clairiere_des_musiciens": (3, 3, ("collet", "glyphe")),
	"lieu:loge_des_destinees": (4, 3, ("glyphe", "lame")),
	"lieu:galerie_du_froid": (4, 3, ("givre",)),
	"lieu:cavite_du_malebranche": (None, None, ("poix", "collet")),
	# Tombeaux et cryptes : combat seulement
	"lieu:crypte_de_la_necropole_d_escolives": (3, 1, ("ossements", "eboulis")),
	"lieu:uppsala_tertre_petit": (6, 3, ("eboulis", "pieux")),
	"lieu:uppsala_tertre_milieu": (6, 3, ("eboulis", "pieux", "lame")),
	"lieu:uppsala_tertre_grand_galerie": (8, 4, ("givre", "lame", "ossements")),
	"lieu:uppsala_tertre_grand_siege": (6, 4, ("givre", "glyphe")),
	"lieu:petra_donjon_tresor_1": (10, 4, ("dard", "lame", "pieux")),
	"lieu:petra_donjon_tresor_2": (6, 4, ("dard", "eboulis")),
	"lieu:petra_donjon_hegra": (7, 4, ("pieux", "eboulis", "dard")),
	"lieu:petra_donjon_djinns": (None, None, ("glyphe", "braise", "lame")),
	# Catacombes et labyrinthe : de plus en plus sûrs de leur proie
	"lieu:catacombes0001": (3, 1, ("ossements", "eboulis")),
	"lieu:catacombes0002": (4, 1, ("ossements", "dard")),
	"lieu:catacombes0003": (5, 2, ("ossements", "miasme", "dard")),
	"lieu:labyrinthe_du_puits_de_chartres": (10, 2, ("pieux", "lame", "collet")),
}
# Yggdrasil : dangers NATURELS, en marchant seulement (l'arène du gardien, autre carte, reste sans piège)
LIEUX_YGGDRASIL = {
	"lieu:racine_rongee": (5, 3, ("miasme", "bois_ronge")),
	"lieu:col_de_jotunheim": (3, 2, ("congere", "givre")),
}
LOTS = {"pieges_lieux": LIEUX_23_12, "pieges_yggdrasil": LIEUX_YGGDRASIL}
LIEUX = {**LIEUX_23_12, **LIEUX_YGGDRASIL}


def tags_apres(tags, quantite, danger, types):
	"""Tags du lieu, réglages de pièges remplacés, tout le reste gardé dans l'ordre."""
	codes = [f"pieges_{quantite}_{danger}"] if quantite is not None else [t for t in tags if pieges.TAG_RE.match(t)]
	garde = [t for t in tags if not pieges.TAG_RE.match(t) and not t.startswith(pieges.PREFIXE_TYPE)]
	return garde + codes + [pieges.PREFIXE_TYPE + c for c in types]


def generer(par_id):
	"""Tous les lieux piégés, dans leur état final (idempotent)."""
	docs = []
	for lid, reglage in LIEUX.items():
		doc = par_id[lid]
		docs.append({**{k: v for k, v in doc.items() if k != "_rev"}, "tags": tags_apres(doc.get("tags") or [], *reglage)})
	return docs


def main(argv):
	dump = argv[1] if len(argv) > 1 else sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))[-1]
	with open(dump, encoding="utf-8") as f:
		par_id = {d["_id"]: d for d in json.load(f)["docs"]}
	absents = [i for i in LIEUX if i not in par_id]
	assert not absents, f"lieux absents du dump : {absents}"
	for lid, (_q, _d, types) in LIEUX.items():
		assert set(types) <= set(pieges.TYPES), f"{lid} : type de piège inconnu"
	docs = [d for d in generer(par_id) if set(d["tags"]) != set(par_id[d["_id"]].get("tags") or [])]
	for d in docs:
		assert pieges.parametres_du_tag(d["tags"]), f"{d['_id']} : aucun réglage de pièges"
	for lot, lieux in LOTS.items():
		du_lot = [d for d in docs if d["_id"] in lieux]
		if not du_lot:
			print(f"{lot} : rien à importer, le dump est à jour.")
			continue
		sortie = os.path.join(RACINE, "jsons", f"{lot}_a_importer.json")
		with open(sortie, "w", encoding="utf-8", newline="\n") as f:
			f.write(json.dumps(du_lot, ensure_ascii=False, indent=2) + "\n")
		print(f"{len(du_lot)} lieux → {os.path.relpath(sortie, RACINE)}")


if __name__ == "__main__":
	main(sys.argv)
