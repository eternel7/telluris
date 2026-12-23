"""Carte des changements de vocation (/admin/vocations).

Pur : `rules:vocations` et `rules:vocations_transitions` sont INJECTÉS, relus à chaque
affichage. Le barème vient de `utils/vocations` (variables de monde VOC_*) : le client indexe la
liste `prix`, il ne recalcule rien.
"""

from models import character_stats
from utils import vocations

# Ordre autour de la roue : celui qui raccourcit le plus les flèches (vocations liées voisines).
# Purement visuel ; une vocation absente d'ici se place à la suite.
ORDRE_ROUE = (
	"assassin", "necromancien", "demoniste", "mage", "repurgateur", "templier", "guerrier",
	"paladin", "pretre", "elementaliste", "forestier", "barbare", "druide", "chaman", "moine",
	"lettre", "menestrel", "voleur", "illusionniste", "duelliste",
)

# « Autres vocations déjà pratiquées » proposées par la page (borne de saisie, pas une règle).
AUTRES_MAX = 6


def carte(rules_vocations, rules_transitions, portrait_fn) -> dict:
	"""Payload de la page. `portrait_fn(id)` rend l'URL du portrait, ou "" sans image."""
	entrees = {str(e["id"]): e for e in vocations._entrees(rules_vocations) if (e or {}).get("id")}
	ids = [i for i in ORDRE_ROUE if i in entrees] + [i for i in entrees if i not in ORDRE_ROUE]
	liste = [{
		"id": i,
		"nom": entrees[i].get("label") or i,
		"magie": entrees[i].get("magie") or "",
		"texte": entrees[i].get("blurb") or "",
		"img": portrait_fn(i),
		# cible inconnue de `rules:vocations` : le jeu ne la propose pas (`vocations.options`)
		"vers": [c for c in vocations.transitions_de(i, rules_transitions) if c in entrees and c != i],
	} for i in ids]
	niveau_max = int(character_stats.VOC_NIVEAU_MAX)
	# Exposant le plus haut affichable : niveau max + autres vocations + une par étape du chemin.
	dernier = niveau_max + AUTRES_MAX + len(liste)
	return {
		"vocations": liste,
		"niveau_max": niveau_max,
		"autres_max": AUTRES_MAX,
		"facteur": character_stats.VOC_CHANGEMENT_FACTEUR,
		"retour": int(character_stats.VOC_RETOUR_COUT),
		"prix": [vocations.prix_nouvelle(e) for e in range(dernier + 1)],
	}
