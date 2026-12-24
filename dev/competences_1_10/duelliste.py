"""Duelliste 🤺 — précision, vitesse et panache plutôt que robustesse."""
from competences_1_10 import A, P, L

ENTREES = [
	# ── Niveau 1 ──
	P(1, "Poignet souple", "🤌", "p_carac", "La lame tourne dans sa main comme une plume.", stats=("Ag",)),
	P(1, "Élégance", "🎩", "p_carac", "Même dans la boue, il garde l'allure d'un salon.", stats=("Cha",)),
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(1, "Coup droit", "🗡️", "lame", "La première leçon de toute salle d'armes, exécutée à la perfection.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 10, "effets": {"degats": "1D6+{Cha/10}"}},
	  remplace="coup_droit"),
	A(1, "Battement", "🤺", "entrave", "lame", "Un coup sec sur la lame adverse, qui ouvre la garde.", malus=("Ag",)),
	A(1, "En garde", "⚜️", "esquive_soi", "garde", "Il prend la garde, et l'on comprend qu'il ne sera pas facile à toucher."),
	A(1, "Marche-fente", "🦶", "saut", "saut", "Un pas glissé, puis la détente : il est déjà au contact."),
	# « Coup droit » frappe plus fort ; la riposte dévie la lame adverse et l'alourdit
	L(1, "Riposte", "↩️", "lame", "Il pare et rend la politesse dans le même mouvement : le bras adverse en reste engourdi.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 10, "effets": {"degats": "1D6+{Ag/10}", "buffs": {"F": -3}, "duree": 2}},
	  remplace="riposte"),
	# ── Niveau 2 ──
	# RIPOSTE (Auteur, 14/12) : passive, jet de toucher normal, 1×/round après un coup de
	# mêlée raté (combat._riposter) ; arme de mêlée en main (gen_competences_armes)
	L(2, "Œil de l'escrimeur", "👁️", None, "Il lit l'épaule avant que la lame ne parte, et répond avant qu'elle ne revienne.",
	  {"effets": {"esquive": 3, "riposte": 1}},
	  remplace="il_de_l_escrimeur", mode="passive"),
	P(2, "Port de tête", "👑", "p_carac", "Son assurance déroute ceux qui le croisent.", stats=("Vol",)),
	# même saut que « Marche-fente » (niv 1) : il arrive la pointe en avant, lancé
	L(2, "Flèche", "➡️", "saut", "Une course en extension, la pointe en avant : il arrive lancé.",
	  {"cible": "soi", "portee": 1, "cout_pm": 12, "effets": {"saut": 2, "buffs": {"Ag": 4}, "duree": 2}},
	  remplace="fleche"),
	A(2, "Coup de manchette", "✂️", "entrave", "saignee", "La lame effleure le poignet, et l'arme pèse soudain plus lourd.", malus=("F",)),
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(2, "Taille en tierce", "⚔️", "lame", "Un coup haut, porté avec la grâce d'une révérence.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 12, "effets": {"degats": "2D4+{Cha/12}"}},
	  remplace="taille_en_tierce"),
	# entrave (le sang reste à l'assassin)
	L(2, "Estafilade", "🩸", "saignee", "Une entaille fine au bras armé : la garde adverse se fait lente et lourde.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 12, "effets": {"degats": "1D6", "buffs": {"Ag": "-3-{Ag/10}", "F": -2}, "duree": 3}},
	  remplace="estafilade"),
	# PROVOCATION + buff du LANCEUR (Auteur, 14/12) : il force le duel et s'y échauffe
	L(2, "Défi d'honneur", "🧤", "aura_bataille", "Il jette le gant : l'adversaire ne voit plus que lui, et son propre sang s'échauffe.",
	  {"cible": "ennemi", "jet": "cc", "portee": "2+{Cha/30}", "cout_pm": 12,
	   "effets": {"provocation": 1, "provocation_resistible": 1, "provocation_malus": 5, "provocation_carac": "Cha", "buffs_lanceur": {"Ag": "4+{Cha/7}", "Cha": 4}, "duree": 4}},
	  remplace="defi_d_honneur"),
	# ── Niveau 3 ──
	P(3, "Grâce naturelle", "🦢", "p_carac", "Chacun de ses gestes semble avoir été répété mille fois.", stats=("Ag",)),
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(3, "Double attaque", "⚔️", "lame", "Deux coups si proches qu'on n'en voit qu'un.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 15, "effets": {"degats": "2D6+{Cha/12}"}},
	  remplace="double_attaque"),
	A(3, "Désarmement", "🫳", "entrave", "garde", "D'une torsion du poignet, l'arme adverse lui échappe presque.", malus=("F", "Ag")),
	A(3, "Danse des lames", "💃", "zone_rect", "balayage", "Un enchaînement léger qui touche trois adversaires."),
	L(3, "Garde élégante", "🤺", "garde", "Une garde si gracieuse qu'on oublie d'y chercher la faille — et qu'il tient aussi longtemps qu'on le regarde.",
	  {"cible": "soi", "portee": 1, "cout_pm": 15, "effets": {"esquive": "3+{Ag/10}", "duree": "1+{Cha/30}"}},
	  remplace="garde_de_soie"),
	# ── Niveau 4 ──
	P(4, "Jambes de danseur", "🩰", "p_esquive", "Il ne se trouve jamais là où tombe le coup."),
	P(4, "Coup d'œil", "🎯", "p_carac", "Il voit l'ouverture avant qu'elle n'existe.", stats=("Int",)),
	A(4, "Coup de Jarnac", "🦵", "entrave", "saignee", "Un coup bas, légal mais déloyal, au défaut du genou.", malus=("Ag",)),
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(4, "Fente basse", "🗡️", "lame", "Il plonge sous la garde et pique au flanc.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 18, "effets": {"degats": "2D6+{Cha/8}"}},
	  remplace="fente_basse"),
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
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(5, "Coup de pointe", "📍", "lame", "La pointe trouve le cœur de la cible comme une aiguille son chas.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 21, "effets": {"degats": "3D6+{Cha/12}"}},
	  remplace="coup_de_pointe"),
	A(5, "Liement", "🔗", "entrave", "garde", "Il enroule sa lame autour de l'autre et l'emporte.", malus=("Ag", "F")),
	# entrave (le sang reste à l'assassin)
	L(5, "Piqûres répétées", "🩸", "saignee", "Dix touches légères aux bras et aux jambes, et l'adversaire ne sait plus où parer.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 21, "effets": {"degats": "1D8+2", "buffs": {"F": "-5-{Ag/10}", "Ag": -3}, "duree": 4}},
	  remplace="saignees_multiples"),
	A(5, "Salut du maître", "🤺", "buff_allie", "aura_bataille", "Il salue un compagnon, et celui-ci se tient soudain mieux.", stats=("Ag", "Vol")),
	A(5, "Moulinet du bretteur", "⚔️", "zone_rect", "balayage", "Un moulinet de poignet, rapide et tranchant."),
	# ── Niveau 6 ──
	P(6, "Réflexes de chat", "🐈", "p_esquive", "Il esquive comme un chat retombe sur ses pattes."),
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(6, "Coup de maître", "🏅", "lame", "Un coup qu'on ne voit qu'une fois par vie.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 25, "effets": {"degats": "3D6+{Cha/8}"}},
	  remplace="coup_de_maitre"),
	# PROVOCATION (Auteur, 14/12) : l'humilié ne cherche plus que son offenseur
	L(6, "Humiliation", "😏", "lame", "Un coup du plat de la lame et un bon mot : l'adversaire perd la face, puis le courage, et ne voit plus que lui.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 15, "effets": {"degats": "1D6", "buffs": {"Vol": "-2-{Cha/8}"}, "provocation": 1, "provocation_resistible": 1, "provocation_malus": 20, "provocation_carac": "Cha", "duree": 3}},
	  remplace="feinte_double"),
	A(6, "Éventail d'acier", "🪭", "zone_cone", "impact_eclat_dore/cone_tueur_demon", "La lame se déploie en éventail devant lui."),
	A(6, "Pas de l'ombre", "👣", "saut", "furtif", "Il glisse d'une ombre à l'autre."),
	# ── Niveau 7 ──
	# même Ag que « Poignet souple » (niv 1) : la lame pare d'elle-même
	L(7, "Lame vivante", "🗡️", None, "L'épée n'est plus un outil : elle est le prolongement de son bras, et pare d'elle-même.",
	  {"effets": {"buffs": {"Ag": 5, "Cha": 3}, "esquive": 3}},
	  remplace="lame_vivante", mode="passive"),
	P(7, "Panache", "🪶", "p_carac", "Il ne recule jamais sans un mot d'esprit.", stats=("Vol",)),
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(7, "Botte secrète", "🤫", "saignee", "Un coup transmis de maître à élève, jamais écrit.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 29, "effets": {"degats": "3D8+{Cha/8}"}},
	  remplace="botte_secrete"),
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
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(8, "Pointe au cœur", "❤️", "lame", "La pointe entre entre deux côtes.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 33, "effets": {"degats": "4D8+{Cha/10}"}},
	  remplace="pointe_au_cur"),
	A(8, "Tourbillon du bretteur", "🌀", "zone_carre", "balayage", "Une danse circulaire où chaque pas porte un coup.", rayon=2),
	# entrave (le sang reste à l'assassin)
	L(8, "Coup au jarret", "🩸", "saignee", "La pointe cherche l'arrière du genou : l'adversaire chancelle et frappe sans appui.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 33, "effets": {"degats": "2D8+2", "buffs": {"Ag": "-7-{Ag/8}", "F": -5}, "duree": 4}},
	  remplace="saignee_d_artere"),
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
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(9, "Coup du roi", "👑", "lame", "Le coup réservé aux adversaires dignes de lui.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 37, "effets": {"degats": "4D8+{Cha/7}"}},
	  remplace="coup_du_roi"),
	A(9, "Main paralysée", "🫳", "entrave", "saignee", "Une entaille aux tendons : la main ne serre plus.", malus=("F", "Ag")),
	A(9, "Vent de lames", "🌪️", "zone_cone", "impact_eclat_dore/cone_tueur_demon", "Une série de coups si rapide qu'elle semble faire du vent."),
	A(9, "Garde absolue", "🛡️", "posture", "garde", "Aucune lame ne passe : il les détourne toutes.", stats=("Ag", "R")),
	A(9, "Sang du duel", "🩸", "drain", "saignee", "Chaque touche lui rend de la vigueur."),
	# ── Niveau 10 ──
	P(10, "Légende de l'escrime", "📜", "p_esquive", "Les traités d'escrime citeront son nom."),
	# frappe d'USURE : un dé plus petit, le panache (Cha) pour bonus
	L(10, "Coup parfait", "💎", "lame", "Le coup que tout bretteur cherche, et que lui seul a trouvé.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 39, "effets": {"degats": "5D8+{Cha/6}"}},
	  remplace="coup_parfait"),
	# Titre de Légende « Exécuteur » : il CHOISIT la blessure — dégâts moyens, lourd malus
	# (plus le clone de l'« Exécution » de l'assassin, 5D10+20)
	L(10, "Coup de l'Exécuteur", "⚰️", "saignee", "Il choisit sa blessure avant de frapper : le coup ne tue pas, il laisse l'adversaire sans jambes, sans bras et sans courage.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 48, "effets": {"degats": "3D10+{Ag/8}", "buffs": {"Ag": "-8-{Cha/8}", "F": -8, "Vol": -8}, "duree": 3}},
	  remplace="coup_de_l_executeur"),
	A(10, "Ballet mortel", "💃", "zone_carre", "balayage", "Une danse dont aucun partenaire ne se relève.", rayon=2),
	A(10, "Envol du bretteur", "🦅", "saut", "saut", "Il bondit par-dessus la mêlée et retombe la pointe en avant."),
	A(10, "Maître du terrain", "♟️", "cri", "aura_bataille", "Il dirige le combat comme une leçon, et chacun y trouve sa place.", stats=("Ag", "Vol"), rayon=2),
]
