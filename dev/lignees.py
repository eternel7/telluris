# dev/lignees.py
# Les SEPT Lignées d'Anthropes et leur poids au tirage d'un tenancier ou d'un client (Auteur, 25/12/2026) : cinq à
# parts égales, Félins et Oni MINORITAIRES. Rapport = `frequence` de `rules:races` (0,2), verrouillé par
# tests/test_lignees.py. Source commune des générateurs de marchands et d'images.

POIDS = {"humain": 1.0, "elfe": 1.0, "nain": 1.0, "hobbit": 1.0, "ogre": 1.0, "felin": 0.2, "oni": 0.2}
MINORITAIRES = tuple(r for r, p in POIDS.items() if p < 1)
MOTIF = "elfe|hobbit|humaine?|nain|ogre|felin|oni"      # race dans `marchand_<race>_<m|f>_<métier>NN`


def tirer(rng):
	"""PURE (rng injecté). Une Lignée, selon son poids."""
	return rng.choices(list(POIDS), list(POIDS.values()))[0]
