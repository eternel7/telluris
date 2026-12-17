# utils/musique.py
# Musique de la page /play (pur) : UNE seule musique par page, choisie ici et non dans le template.
#
# Ordre de priorité : intro narrative (de l'écran-seuil à la conclusion) > fête en cours (`musique`
# de l'événement, `utils/fetes.py` — même dans une taverne) > taverne (morceaux tirés au
# hasard dans `sounds/taverne`) > musique propre au lieu (`musique` / `musique_volume` du doc
# `lieu:*`, même contrat que le donjon : l'antre d'Échidna, la chambre du sceau).
#
# Le payload garde la forme lue par `demarrerMusique` (scripts/sons.js) — `fichier` OU `fichiers`,
# `volume` — et y ajoute :
#   · `fondu`        : fondu d'entrée (ms) ;
#   · `fondu_sortie` : atténuation avant le rechargement d'un déplacement (`moveTo`), 0 = aucune ;
#   · `intro`        : vrai pour la musique de l'intro — le client recoche 🎵 au premier écran et
#                      l'éteint en fondu à la conclusion (seuls gestes qu'il garde).

# Ambiances (taverne, lieu) : entrée douce, sortie COURTE — c'est autant de retard au rechargement.
FONDU_ENTREE_AMBIANCE = 1500
FONDU_SORTIE_AMBIANCE = 800


def musique_de_page(intro: dict | None, taverne: dict | None, lieu: dict | None,
					fete: dict | None = None) -> dict | None:
	"""La musique à jouer sur la page, ou None. Chaque source est déjà résolue et bornée par son
	module (`intro.musique`, `auberge.musique_taverne`, `donjon.musique_du_donjon` — pour le lieu
	comme pour la fête)."""
	if intro:
		return dict(intro, fondu=0, fondu_sortie=0, intro=True)
	ambiance = fete or taverne or lieu
	if ambiance:
		return dict(ambiance, fondu=FONDU_ENTREE_AMBIANCE, fondu_sortie=FONDU_SORTIE_AMBIANCE, intro=False)
	return None
