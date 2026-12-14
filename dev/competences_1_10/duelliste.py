"""Duelliste 🤺 — précision, vitesse et panache plutôt que robustesse."""
from competences_1_10 import A, P, L

ENTREES = [
	# ── Niveau 1 ──
	P(1, "Poignet souple", "🤌", "p_carac", "La lame tourne dans sa main comme une plume.", stats=("Ag",)),
	P(1, "Élégance", "🎩", "p_carac", "Même dans la boue, il garde l'allure d'un salon.", stats=("Cha",)),
	A(1, "Coup droit", "🗡️", "frappe", "lame", "La première leçon de toute salle d'armes, exécutée à la perfection."),
	A(1, "Battement", "🤺", "entrave", "lame", "Un coup sec sur la lame adverse, qui ouvre la garde.", malus=("Ag",)),
	A(1, "En garde", "⚜️", "esquive_soi", "garde", "Il prend la garde, et l'on comprend qu'il ne sera pas facile à toucher."),
	A(1, "Marche-fente", "🦶", "saut", "saut", "Un pas glissé, puis la détente : il est déjà au contact."),
	# « Coup droit » frappe plus fort ; la riposte dévie la lame adverse et l'alourdit
	L(1, "Riposte", "↩️", "lame", "Il pare et rend la politesse dans le même mouvement : le bras adverse en reste engourdi.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 10, "effets": {"degats": "1D6+{Ag/10}", "buffs": {"F": -3}, "duree": 2}},
	  remplace="riposte"),
	# ── Niveau 2 ──
	P(2, "Œil de l'escrimeur", "👁️", "p_esquive", "Il lit l'épaule avant que la lame ne parte."),
	P(2, "Port de tête", "👑", "p_carac", "Son assurance déroute ceux qui le croisent.", stats=("Vol",)),
	# même saut que « Marche-fente » (niv 1) : il arrive la pointe en avant, lancé
	L(2, "Flèche", "➡️", "saut", "Une course en extension, la pointe en avant : il arrive lancé.",
	  {"cible": "soi", "portee": 1, "cout_pm": 12, "effets": {"saut": 2, "buffs": {"Ag": 4}, "duree": 2}},
	  remplace="fleche"),
	A(2, "Coup de manchette", "✂️", "entrave", "saignee", "La lame effleure le poignet, et l'arme pèse soudain plus lourd.", malus=("F",)),
	A(2, "Taille en tierce", "⚔️", "frappe", "lame", "Un coup haut, porté avec la grâce d'une révérence."),
	A(2, "Estafilade", "🩸", "poison", "saignee", "Une entaille fine, qui saigne plus qu'on ne le croit."),
	A(2, "Défi d'honneur", "🧤", "buff_soi", "aura_bataille", "Il jette le gant, et son sang s'échauffe.", stats=("Ag", "Cha")),
	# ── Niveau 3 ──
	P(3, "Grâce naturelle", "🦢", "p_carac", "Chacun de ses gestes semble avoir été répété mille fois.", stats=("Ag",)),
	A(3, "Double attaque", "⚔️", "frappe", "lame", "Deux coups si proches qu'on n'en voit qu'un."),
	A(3, "Désarmement", "🫳", "entrave", "garde", "D'une torsion du poignet, l'arme adverse lui échappe presque.", malus=("F", "Ag")),
	A(3, "Danse des lames", "💃", "zone_rect", "balayage", "Un enchaînement léger qui touche trois adversaires."),
	L(3, "Garde élégante", "🤺", "garde", "Une garde si gracieuse qu'on oublie d'y chercher la faille — et qu'il tient aussi longtemps qu'on le regarde.",
	  {"cible": "soi", "portee": 1, "cout_pm": 15, "effets": {"esquive": "3+{Ag/10}", "duree": "1+{Cha/30}"}},
	  remplace="garde_de_soie"),
	# ── Niveau 4 ──
	P(4, "Jambes de danseur", "🩰", "p_esquive", "Il ne se trouve jamais là où tombe le coup."),
	P(4, "Coup d'œil", "🎯", "p_carac", "Il voit l'ouverture avant qu'elle n'existe.", stats=("Int",)),
	A(4, "Coup de Jarnac", "🦵", "entrave", "saignee", "Un coup bas, légal mais déloyal, au défaut du genou.", malus=("Ag",)),
	A(4, "Fente basse", "🗡️", "frappe", "lame", "Il plonge sous la garde et pique au flanc."),
	A(4, "Volte", "🌀", "zone_carre", "balayage", "Une pirouette et sa lame fait le tour de ses adversaires."),
	A(4, "Bravade", "😏", "buff_soi", "aura_bataille", "Un sourire insolent : il se sait meilleur.", stats=("Cha", "Ag")),
	A(4, "Saut de côté", "↗️", "saut", "saut", "Il s'efface d'un bond et réapparaît dans le dos de l'adversaire."),
	# ── Niveau 5 ──
	# même Ag que « Grâce naturelle » (niv 3) : l'autorité du maître en plus
	L(5, "Main du prévôt", "✋", None, "La main de celui qui enseigne : jamais crispée, jamais lâche, et la salle se tait quand elle se lève.",
	  {"effets": {"buffs": {"Ag": 5, "Cha": 1}}},
	  remplace="main_du_prevot", mode="passive"),
	L(5, "Prestance", "🎭", None, "La grâce du geste fait l'aura de l'homme : plus il est vif, plus on le regarde.",
	  {"effets": {"buffs": {"Cha": "{Ag/12}", "Ag": 1}}},
	  remplace="prestance", mode="passive"),
	A(5, "Coup de pointe", "📍", "frappe", "lame", "La pointe trouve le cœur de la cible comme une aiguille son chas."),
	A(5, "Liement", "🔗", "entrave", "garde", "Il enroule sa lame autour de l'autre et l'emporte.", malus=("Ag", "F")),
	A(5, "Saignées multiples", "🩸", "poison", "saignee", "Dix petites coupures, et aucune ne se ferme."),
	A(5, "Salut du maître", "🤺", "buff_allie", "aura_bataille", "Il salue un compagnon, et celui-ci se tient soudain mieux.", stats=("Ag", "Vol")),
	A(5, "Moulinet du bretteur", "⚔️", "zone_rect", "balayage", "Un moulinet de poignet, rapide et tranchant."),
	# ── Niveau 6 ──
	P(6, "Réflexes de chat", "🐈", "p_esquive", "Il esquive comme un chat retombe sur ses pattes."),
	A(6, "Coup de maître", "🏅", "frappe", "lame", "Un coup qu'on ne voit qu'une fois par vie."),
	L(6, "Humiliation", "😏", "lame", "Un coup du plat de la lame et un bon mot : l'adversaire perd la face, puis le courage.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 25, "effets": {"degats": "1D6", "buffs": {"Vol": "-2-{Cha/8}"}, "duree": 3}},
	  remplace="feinte_double"),
	A(6, "Éventail d'acier", "🪭", "zone_cone", "impact_eclat_dore/cone_tueur_demon", "La lame se déploie en éventail devant lui."),
	A(6, "Pas de l'ombre", "👣", "saut", "furtif", "Il glisse d'une ombre à l'autre."),
	# ── Niveau 7 ──
	# même Ag que « Poignet souple » (niv 1) : la lame pare d'elle-même
	L(7, "Lame vivante", "🗡️", None, "L'épée n'est plus un outil : elle est le prolongement de son bras, et pare d'elle-même.",
	  {"effets": {"buffs": {"Ag": 5, "Cha": 3}, "esquive": 3}},
	  remplace="lame_vivante", mode="passive"),
	P(7, "Panache", "🪶", "p_carac", "Il ne recule jamais sans un mot d'esprit.", stats=("Vol",)),
	A(7, "Botte secrète", "🤫", "frappe", "saignee", "Un coup transmis de maître à élève, jamais écrit."),
	A(7, "Coup du papillon", "🦋", "zone_carre", "balayage", "Une volte légère, et partout autour la lame a mordu."),
	A(7, "Prise de fer", "🔗", "entrave", "garde", "Sa lame cloue celle de l'autre et la paralyse.", malus=("F", "Ag")),
	A(7, "Assaut de grâce", "💫", "buff_soi", "aura_bataille", "Une série parfaite, enchaînée sans un faux pas.", stats=("Ag", "F")),
	# « Botte secrète » frappe plus fort ; le coup de pied déséquilibre
	L(7, "Coup de pied de salle", "🦶", "poing", "Un coup de botte, que les règles tolèrent à peine : l'adversaire en perd l'équilibre.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 29, "effets": {"degats": "3D8+{Ag/8}", "buffs": {"Ag": -6}, "duree": 2}},
	  remplace="coup_de_pied_de_salle"),
	# ── Niveau 8 ──
	P(8, "Instinct du duel", "⚖️", "p_esquive", "Face à un seul adversaire, il est presque intouchable."),
	P(8, "Œil de faucon", "🦅", "p_carac", "Pas un mouvement adverse ne lui échappe.", stats=("Int",)),
	A(8, "Pointe au cœur", "❤️", "frappe", "lame", "La pointe entre entre deux côtes."),
	A(8, "Tourbillon du bretteur", "🌀", "zone_carre", "balayage", "Une danse circulaire où chaque pas porte un coup.", rayon=2),
	A(8, "Saignée d'artère", "🩸", "poison", "saignee", "Une coupure précise, là où le sang court le plus vite."),
	A(8, "Inspiration du maître d'armes", "📖", "buff_allie", "chant", "Un conseil glissé à l'oreille d'un compagnon, qui change tout.", stats=("Ag", "F")),
	L(8, "Danse sur le fil", "💃", "garde", "Il danse au bord de chaque coup, tant que son esprit tient la cadence.",
	  {"cible": "soi", "portee": 1, "cout_pm": 15, "maintien": "5-{Ag/30}", "effets": {"esquive": "4+{Ag/8}"}},
	  remplace="pas_du_vent"),
	# ── Niveau 9 ──
	# la lame (exigence `cac` posée par gen_competences_armes) vs l'aura de groupe
	L(9, "Perfection du geste", "✨", None, "Pas un muscle ne se contracte en vain.",
	  {"effets": {"buffs": {"Ag": 5}, "esquive": 4}},
	  remplace="perfection_du_geste", mode="passive"),
	L(9, "Aura de champion", "🏆", None, "On sait, en le voyant entrer, qui gagnera le duel.",
	  {"zone": {"forme": "cercle", "origine": "lanceur", "rayon": 2}, "effets": {"buffs": {"Cha": 5, "Vol": 3}}},
	  remplace="aura_de_champion", mode="passive"),
	A(9, "Coup du roi", "👑", "frappe", "lame", "Le coup réservé aux adversaires dignes de lui."),
	A(9, "Main paralysée", "🫳", "entrave", "saignee", "Une entaille aux tendons : la main ne serre plus.", malus=("F", "Ag")),
	A(9, "Vent de lames", "🌪️", "zone_cone", "impact_eclat_dore/cone_tueur_demon", "Une série de coups si rapide qu'elle semble faire du vent."),
	A(9, "Garde absolue", "🛡️", "posture", "garde", "Aucune lame ne passe : il les détourne toutes.", stats=("Ag", "R")),
	A(9, "Sang du duel", "🩸", "drain", "saignee", "Chaque touche lui rend de la vigueur."),
	# ── Niveau 10 ──
	P(10, "Légende de l'escrime", "📜", "p_esquive", "Les traités d'escrime citeront son nom."),
	A(10, "Coup parfait", "💎", "frappe", "lame", "Le coup que tout bretteur cherche, et que lui seul a trouvé."),
	A(10, "Ballet mortel", "💃", "zone_carre", "balayage", "Une danse dont aucun partenaire ne se relève.", rayon=2),
	A(10, "Envol du bretteur", "🦅", "saut", "saut", "Il bondit par-dessus la mêlée et retombe la pointe en avant."),
	A(10, "Maître du terrain", "♟️", "cri", "aura_bataille", "Il dirige le combat comme une leçon, et chacun y trouve sa place.", stats=("Ag", "Vol"), rayon=2),
]
