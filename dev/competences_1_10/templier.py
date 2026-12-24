"""Templier ⚜️ — défenseur de la cité, épée de l'institution (magie de Bataille)."""
from competences_1_10 import A, L

MAG = {"jet": "magique", "portee": 5}

ENTREES = [
	# ── Niveau 1 ──
	A(1, "Coup réglementaire", "⚔️", "frappe", "lame", "Un coup tel qu'on l'enseigne à l'ordre : propre et efficace."),
	A(1, "Ordre de halte", "✋", "entrave", "garde", "Un commandement sec qui fige l'adversaire.", malus=("Ag",)),
	A(1, "Garde de l'ordre", "🛡️", "esquive_soi", "garde", "La garde réglementaire, haute et serrée.", stats=("R",)),
	A(1, "Discipline du rang", "📏", "buff_soi", "aura_bataille", "Il rectifie sa posture et respire au rythme de l'ordre.", stats=("R", "Vol")),
	# ── Niveau 2 ──
	A(2, "Frappe du gardien", "🗡️", "frappe", "lame", "Le coup du gardien de porte : économe et sûr."),
	A(2, "Bouclier repoussant", "🛡️", "entrave", "coup_lourd", "Un coup de bouclier qui fait reculer l'ennemi.", malus=("F", "Ag")),
	A(2, "Rune de résistance", "ᚱ", "buff_allie", "enchantement", "Il trace une rune sur l'armure d'un compagnon.", stats=("R",)),
	A(2, "Pas de la patrouille", "🚶", "saut", "saut", "Il couvre la distance au pas de charge réglementaire."),
	# ── Niveau 3 ──
	A(3, "Ligne de l'ordre", "🧱", "zone_rect", "lame", "Une taille horizontale qui frappe le premier rang adverse."),
	A(3, "Annulation", "🚫", "siphon", "arcane", "Une formule de l'ordre qui dissipe la magie adverse.", **MAG),
	# signature recalibrée (~1,15 × l'archétype généré du niveau)
	L(3, "Arme de justice", "⚔️", "aura_sacree", "Il n'enchante pas sa lame : il lui rappelle pourquoi elle a été forgée.",
	  {"cible": "soi", "portee": 1, "cout_pm": 8, "maintien": 3, "effets": {"buffs": {"F": 15, "Vol": 7}}},
	  remplace="arme_de_justice"),
	# ── Niveau 4 ──
	A(4, "Lame enflammée", "🔥", "frappe", "feu", "Une formule de bataille, et l'épée s'embrase."),
	A(4, "Sceau de garde", "🔰", "posture", "bouclier", "Un sceau runique qui renforce la garde tant qu'il le tient.", stats=("R", "Vol")),
	A(4, "Chaînes de l'ordre", "⛓️", "entrave", "arcane", "Des chaînes d'énergie entravent le malfaiteur.", malus=("Ag", "F"), **MAG),
	A(4, "Ordre de bataille", "📯", "cri", "aura_bataille", "Il donne l'ordre, et la ligne se reforme.", stats=("R", "F")),
	# ── Niveau 5 ──
	A(5, "Coup de l'inquisition", "🔨", "frappe", "lame_sacree", "Un coup qui porte la sentence de l'ordre."),
	L(5, "Mur de foi", "🧱", "bouclier", "L'exemple du templier tient la ligne : ceux qui l'entourent deviennent difficiles à atteindre.",
	  {"cible": "allie", "portee": 4, "cout_pm": 21, "zone": {"forme": "cercle", "origine": "cible", "rayon": 1}, "effets": {"esquive": "2+{R/12}", "duree": 3}},
	  remplace="mur_de_l_ordre"),
	A(5, "Fer rouge", "🔥", "poison", "feu", "Une lame chauffée à blanc qui marque l'ennemi."),
	L(5, "Rune de défi", "📯", "aura_bataille", "Une rune de défi s'embrase : les ennemis proches n'ont plus d'yeux que pour lui.",
	  {"cible": "ennemi", "jet": "magique", "portee": 1, "cout_pm": 21, "zone": {"forme": "carre", "origine": "lanceur", "rayon": 1}, "effets": {"provocation": 1, "provocation_resistible": 1, "provocation_malus": 20, "provocation_carac": "R", "duree": 2}},
	  remplace="explosion_runique"),
	# ── Niveau 6 ──
	A(6, "Taille du gardien des temples", "⚔️", "frappe", "lame", "Un coup appris dans le cloître, pour défendre l'autel."),
	A(6, "Égide runique", "🛡️", "posture", "enchantement", "Des runes s'allument sur son armure et la rendent impénétrable.", stats=("R",)),
	# ── Niveau 7 ──
	A(7, "Lame de foudre", "⚡", "frappe", "foudre", "L'épée crépite d'éclairs au moment du coup."),
	A(7, "Interdit", "🚷", "entrave", "arcane", "Une parole de l'ordre interdit à l'ennemi de bouger.", malus=("Ag", "Int"), **MAG),
	A(7, "Rotation du templier", "🌀", "zone_carre", "balayage", "Il pivote, épée et bouclier, et frappe tout autour."),
	A(7, "Restauration de l'ordre", "🩹", "soin", "soin_sacre", "Une prière de l'ordre qui remet un frère sur pied."),
	# ── Niveau 8 ──
	A(8, "Jugement de l'ordre", "⚖️", "frappe", "lame_sacree", "La sentence tombe sans appel."),
	L(8, "Bûcher purificateur", "🔥", "manteau_feu", "Une ligne de flammes bénies qui brûle tout ce qui la traverse — le juste comme l'impie.",
	  {"cible": "ennemi", "jet": "magique", "portee": 3, "cout_pm": 25, "maintien": "5-{Vol/30}", "zone": {"forme": "rectangle", "origine": "lanceur", "orientation": "cible", "longueur": 3, "largeur": 1, "decalage": 1}, "effets": {"degats": "2D6+{Vol/12}"}},
	  remplace="feu_de_l_autel", zone_persistante=True),
	A(8, "Bastion", "🏯", "cri", "bouclier", "Il fait de ses compagnons un bastion.", stats=("R", "Vol"), rayon=2),
	L(8, "Défi de l'ordre", "🛡️", "bouclier", "Il plante son étendard et appelle tout ce qui l'entoure au combat : qu'on frappe le templier, pas ses frères.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 29, "zone": {"forme": "carre", "origine": "lanceur", "rayon": 2}, "effets": {"provocation": 1, "provocation_resistible": 1, "provocation_malus": 30, "provocation_carac": "R", "duree": "1+{R/30}"}},
	  remplace="dissipation"),
	# ── Niveau 9 ──
	A(9, "Épée de l'institution", "🗡️", "frappe", "lame", "Le coup qui fait respecter la loi."),
	L(9, "Sceau d'interdiction", "🚫", "marque", "Les runes de l'ordre se gravent dans le sol et brisent l'élan de ceux qui s'y tiennent.",
	  {"cible": "ennemi", "jet": "magique", "portee": 5, "cout_pm": 37, "zone": {"forme": "cercle", "origine": "cible", "rayon": 2}, "effets": {"buffs": {"F": "-6-{Vol/10}", "Int": -6}, "duree": 5}},
	  remplace="tempete_runique"),
	A(9, "Garde inflexible", "🛡️", "posture", "garde", "Il ne bouge plus d'un pouce, quoi qu'il arrive.", stats=("R", "F")),
	A(9, "Saut du gardien", "🦅", "saut", "saut", "Il bondit pour couvrir le point faible de la ligne."),
	# ── Niveau 10 ──
	A(10, "Sentence capitale", "⚔️", "frappe", "lame_sacree", "L'ordre a jugé ; l'épée exécute."),
	A(10, "Rempart de la cité", "🏰", "cri", "aura_bataille", "Tant qu'il est debout, la cité ne tombera pas.", stats=("R", "Vol"), rayon=2),
]
