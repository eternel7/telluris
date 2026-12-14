"""Illusionniste 🎭 — manipulateur de perceptions (magie Illusoire)."""
from competences_1_10 import A, L

ENTREES = [
	# ── Niveau 1 ──
	A(1, "Mirage", "🌫️", "entrave", "illusion", "Une image trouble qui égare le regard de l'ennemi.", malus=("Ag",)),
	A(1, "Lueur aveuglante", "💡", "frappe", "eblouissant", "Un éclat qui brûle les yeux autant que la chair."),
	A(1, "Image miroir", "🪞", "esquive_soi", "double", "Un reflet de lui-même attire les coups."),
	A(1, "Pas fantôme", "👻", "saut", "spectre", "Il disparaît ici et réapparaît là-bas."),
	# ── Niveau 2 ──
	L(2, "Reflet trompeur", "🪞", "double", "Un reflet de lui-même prend les coups à sa place, et tient d'autant mieux qu'il est convaincant.",
	  {"cible": "soi", "portee": 1, "cout_pm": 12, "effets": {"esquive": "2+{Cha/8}", "duree": "1+{Int/25}"}},
	  remplace="murmure_trompeur"),
	A(2, "Couleurs dansantes", "🌈", "zone_cercle", "illusion_zone", "Un tourbillon de couleurs qui étourdit le groupe ennemi."),
	A(2, "Charme", "💕", "buff_allie", "chant", "Il donne à un compagnon une aura de séduction troublante.", stats=("Cha", "Vol")),
	A(2, "Peur fantasmée", "😱", "entrave", "spectre", "L'ennemi voit sa pire peur se dresser devant lui.", malus=("Vol", "F")),
	# ── Niveau 3 ──
	A(3, "Lame illusoire", "🗡️", "frappe", "illusion", "Une lame qui n'existe pas, mais qui blesse."),
	A(3, "Voile", "🫥", "posture", "furtif", "Il s'enveloppe d'un voile qui trouble sa silhouette.", stats=("Ag", "Int")),
	# ── Niveau 4 ──
	A(4, "Cauchemar éveillé", "😨", "poison", "spectre", "Des visions horribles qui rongent l'esprit et le corps."),
	A(4, "Confusion", "🌀", "entrave", "illusion", "L'ennemi ne sait plus où est la gauche ni la droite.", malus=("Int", "Ag")),
	A(4, "Prisme", "🔷", "frappe", "eblouissant", "La lumière se brise en mille éclats tranchants."),
	A(4, "Rêve apaisant", "😌", "regen_allie", "meditation", "Un rêve doux qui soigne les blessures d'un compagnon."),
	# ── Niveau 5 ──
	A(5, "Ombres hurlantes", "👥", "zone_cercle", "illusion_zone", "Des ombres surgissent et assaillent le groupe ennemi.", rayon=2),
	A(5, "Vol de pensée", "🧠", "siphon", "illusion", "Il dérobe les pensées de la cible, et sa magie avec."),
	A(5, "Doubles multiples", "👯", "esquive_soi", "double", "Trois, quatre, cinq de lui : lequel est le vrai ?"),
	L(5, "Permutation", "🔀", "saut", "Un compagnon disparaît dans un clin d'œil et réapparaît plus loin. Personne n'a rien vu.",
	  {"cible": "allie", "portee": 6, "cout_pm": 21, "effets": {"saut": "2+{Int/25}"}},
	  remplace="inspiration_trompeuse"),
	# ── Niveau 6 ──
	L(6, "Éventail de confusion", "🌀", "impact_etincelles/cone_folie", "Une vague d'images trompeuses : devant lui, plus personne ne sait où frapper.",
	  {"cible": "ennemi", "jet": "magique", "portee": 6, "cout_pm": 25, "zone": {"forme": "cone", "origine": "lanceur", "orientation": "cible", "decalage": 1, "longueur": 4, "angle": 90}, "effets": {"buffs": {"Int": "-5-{Cha/10}", "Vol": -5}, "duree": 4}},
	  remplace="eventail_de_folie"),
	A(6, "Pas entre les reflets", "🪞", "saut", "double", "Il passe d'un reflet à un autre."),
	# signature recalibrée (~1,15 × l'archétype généré du niveau)
	L(6, "Mirage paralysant", "🌀", "illusion", "Il montre à la cible un sol qui n'existe pas. Elle cesse d'avancer, ce qui est déjà beaucoup.",
	  {"cible": "ennemi", "jet": "magique", "portee": 8, "cout_pm": 25, "effets": {"degats": "1D8", "buffs": {"Ag": -12, "V": -1}, "duree": 4}},
	  remplace="mirage_paralysant"),
	# ── Niveau 7 ──
	L(7, "Reflets", "🪞", "double", "Trois reflets d'un compagnon dansent autour de lui ; l'ennemi frappe le mauvais.",
	  {"cible": "allie", "portee": 4, "cout_pm": 29, "effets": {"buffs": {"Ag": "4+{Cha/12}"}, "esquive": "7+{Cha/8}", "duree": 4}},
	  remplace="lame_de_cauchemar"),
	L(7, "Terreur nocturne", "😱", "spectre", "Une vision de ce que la cible redoute le plus : la volonté se brise, le mana fuit.",
	  {"cible": "ennemi", "jet": "magique", "portee": 5, "cout_pm": 29, "effets": {"buffs": {"Vol": "-3-{Cha/8}"}, "regen_pm": -3, "duree": 3}},
	  remplace="paralysie_hypnotique"),
	A(7, "Dévoreur de rêves", "🌙", "drain", "spectre", "Il se nourrit des rêves de la cible."),
	A(7, "Spectacle", "🎪", "cri", "illusion_zone", "Une illusion grandiose qui galvanise ses alliés.", stats=("Cha", "Vol")),
	# ── Niveau 8 ──
	A(8, "Démence", "🤪", "poison_pm", "illusion", "La raison de la cible se délite peu à peu."),
	A(8, "Kaléidoscope", "🔮", "zone_cercle", "eblouissant", "Un éclatement de lumière qui aveugle tout un groupe.", rayon=2),
	A(8, "Masque de terreur", "🎭", "entrave", "spectre", "Il revêt un masque qui terrifie quiconque le regarde.", malus=("Vol", "F")),
	A(8, "Mirage de refuge", "🏝️", "posture", "illusion", "Il se dissimule dans un refuge qui n'existe pas.", stats=("Ag", "R")),
	# ── Niveau 9 ──
	A(9, "Illusion mortelle", "💀", "frappe", "spectre", "La cible croit mourir — et son corps la croit."),
	A(9, "Folie collective", "🌀", "zone_cone", "impact_etincelles/cone_folie", "Le groupe ennemi perd toute raison."),
	A(9, "Rêve partagé", "💭", "pm_allie", "meditation", "Il partage un rêve qui restaure l'énergie d'un compagnon."),
	A(9, "Grand théâtre", "🎭", "rituel", "illusion_zone", "Une illusion longue à monter, terrible à vivre."),
	# ── Niveau 10 ──
	A(10, "Réalité brisée", "💔", "entrave", "illusion", "La cible ne sait plus ce qui est réel.", malus=("Int", "Vol", "Ag")),
	A(10, "Fantasmagorie", "🎆", "zone_cercle", "illusion_zone", "Le monde entier semble se retourner contre l'ennemi.", rayon=2),
	# signature recalibrée (~1,15 × l'archétype généré du niveau)
	L(10, "Théâtre des ombres", "🎭", "illusion_zone", "Il donne à voir une scène entière. Quand elle se termine, la cible ne sait plus ce qu'elle faisait.",
	  {"cible": "ennemi", "jet": "magique", "portee": 10, "cout_pm": 40, "zone": {"forme": "cercle", "origine": "cible", "rayon": 2}, "effets": {"degats": "2D6", "buffs": {"F": -7, "Ag": -7, "Int": -4}, "duree": 3}},
	  remplace="theatre_des_ombres"),
	# passive rééquilibrée entre vocations (médiane de son palier)
	L(10, "Présence effacée", "👻", None, "Il n'est pas caché : il est simplement difficile de soutenir l'idée qu'il soit là.",
	  {"effets": {"furtivite": 18, "esquive": 10, "buffs": {"Int": 5, "Ag": 5}}},
	  remplace="presence_effacee", mode="passive"),
]
