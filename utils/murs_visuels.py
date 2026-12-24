"""Habillage des murs dressés (pur, présentation SEULE) : quelle planche joue quel mur.

Clé = slug du sort ou de la compétence (`sort:mur_de_glace` → `mur_de_glace`), posé sur chaque
segment par `murs.dresser` sous `visuel`. Aucun doc à importer ; sans planche (mur neuf, combat
commencé avant), le client garde le pan à emoji.

Planche `/icons/murs/<slug>.webp`, assemblée par `dev/gen_sprites_murs.py` : une ligne par
variante, et en colonnes MONTEE images d'apparition, `tenue` images en boucle, CHUTE images
de disparition. `anneau` : la frame couvre TOUTE la ceinture, chaque case en montre sa part.
"""
MONTEE = 10
CHUTE = 8
MONTEE_MS = 600
CHUTE_MS = 560

# `tenue` : images de la boucle ; `cadence` : ms par image ; `variantes` : lignes de la planche.
VISUELS = {
	"mur_de_lianes": {"tenue": 6, "cadence": 170, "variantes": 2},
	"haie_d_aubepine": {"tenue": 6, "cadence": 210, "variantes": 2},
	"mur_de_force": {"tenue": 8, "cadence": 110, "variantes": 1},
	"voile_du_temple": {"tenue": 8, "cadence": 150, "variantes": 1},
	"mur_de_glace": {"tenue": 8, "cadence": 160, "variantes": 3},
	"mur_de_pierre": {"tenue": 1, "cadence": 1000, "variantes": 3},
	"muraille_cyclopeenne": {"tenue": 1, "cadence": 1000, "variantes": 3},
	"mur_d_ossements": {"tenue": 1, "cadence": 1000, "variantes": 3},
	"grille_de_dite": {"tenue": 8, "cadence": 130, "variantes": 1},
	"barricade": {"tenue": 1, "cadence": 1000, "variantes": 3},
	"pavois_plante": {"tenue": 1, "cadence": 1000, "variantes": 1},
	"prison_de_viviane": {"tenue": 12, "cadence": 80, "variantes": 1, "anneau": True},
}


def slug_de(source: dict) -> str:
	"""Slug d'une capacité : la vue normalisée porte `id`, un doc brut `_id`."""
	return str(source.get("id") or source.get("_id") or "").rpartition(":")[2]


def catalogue() -> dict:
	"""Ce que la page de combat reçoit (`MURS_VISUELS`)."""
	return {"montee": MONTEE, "chute": CHUTE, "montee_ms": MONTEE_MS, "chute_ms": CHUTE_MS,
			"visuels": VISUELS}
