"""Assassin 🗡 — l'ombre, le poison, la lame qui ne frappe qu'une fois."""
from competences_1_10 import A, P, L

OMBRE = ("sous-terrain", "catacombe", "donjon", "grotte", "couvert", "humide", "mine")

ENTREES = [
	# ── Niveau 1 ──
	P(1, "Pas feutrés", "🐾", "p_furtif", "Dans le noir, il n'est qu'un souffle de plus.", terrains=OMBRE),
	P(1, "Main froide", "🧊", "p_carac", "Une main qui ne tremble pas, même au moment de tuer.", stats=("Ag",)),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(1, "Coup de dague", "🗡️", "lame", "Rapide, discret, précis.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 10, "effets": {"degats": "1D8+{Ag/10}+{Int/12}"}},
	  remplace="coup_de_dague"),
	A(1, "Lame enduite", "🧪", "poison", "poison", "Une goutte de venin sur le fil, et la plaie brûle."),
	A(1, "Entaille au tendon", "🦵", "entrave", "saignee", "Un coup bas qui coupe la fuite.", malus=("Ag",)),
	A(1, "Glissade", "👣", "saut", "furtif", "Il glisse d'une ombre à l'autre."),
	A(1, "Sang-froid du tueur", "❄️", "buff_soi", "furtif", "Le cœur ralentit, le regard se fixe.", stats=("Ag", "Vol")),
	# ── Niveau 2 ──
	# furtivité plutôt qu'esquive : il gagne en n'étant pas vu (MAX des passives, sous Pas feutrés)
	L(2, "Silhouette effacée", "🌫️", None, "On le regarde sans le voir.",
	  {"effets": {"furtivite": 3}},
	  remplace="silhouette_effacee", mode="passive"),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(2, "Coup dans le dos", "🔪", "saignee", "La lame entre là où la victime ne regardait pas.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 12, "effets": {"degats": "2D6+{Ag/12}+{Int/12}"}},
	  remplace="coup_dans_le_dos"),
	A(2, "Fiole de belladone", "🫙", "poison_pm", "poison", "Une poudre qui embrume l'esprit et vide les forces."),
	A(2, "Garrot", "🪢", "entrave", "saignee", "Une cordelette autour de la gorge, juste le temps d'affaiblir.", malus=("F", "Vol")),
	A(2, "Double lame", "⚔️", "zone_rect", "lame", "Ses deux lames frappent en même temps, à gauche et à droite."),
	A(2, "Pas dans l'ombre", "🌑", "esquive_soi", "furtif", "Il recule dans une ombre et disparaît un instant."),
	# ── Niveau 3 ──
	P(3, "Patience de l'araignée", "🕷️", "p_carac", "Il peut attendre des heures pour un seul geste.", stats=("Vol",)),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(3, "Perce-cœur", "❤️", "lame", "La lame cherche le cœur entre deux côtes.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 15, "effets": {"degats": "2D8+{Ag/12}+{Int/12}"}},
	  remplace="perce_cur"),
	A(3, "Venin d'aspic", "🐍", "poison", "poison", "Un venin lent, qui ne pardonne pas."),
	A(3, "Saut de l'ombre", "🌑", "saut", "furtif", "Il disparaît ici pour réapparaître derrière sa cible."),
	A(3, "Poudre de pavot", "💨", "entrave", "poudre", "Un nuage de poudre qui engourdit les membres.", malus=("Ag", "Int")),
	# ── Niveau 4 ──
	P(4, "Réflexes de vipère", "🐍", "p_esquive", "Il esquive comme frappe le serpent : avant qu'on ne bouge."),
	L(4, "Coup au cœur", "🫀", "saignee", "La main trouve l'entrée, le savoir trouve l'organe.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 18, "effets": {"degats": "2D{Ag/8}+{Int/10}"}},
	  remplace="lame_de_misericorde"),
	A(4, "Toxine paralysante", "🧪", "entrave", "poison", "La victime sent ses jambes se dérober.", malus=("Ag", "F")),
	A(4, "Fleur de lames", "🌸", "zone_carre", "lame", "Il tourne, et ses deux lames ouvrent une fleur sanglante."),
	A(4, "Sang du contrat", "🩸", "sang", "saignee", "Il s'ouvre la main pour sceller la mort de la cible."),
	A(4, "Voile de fumée", "🌫️", "esquive_soi", "poudre", "Une fiole brisée au sol, et il n'est plus là."),
	# ── Niveau 5 ──
	P(5, "Œil de nuit", "🌙", "p_carac", "Il voit dans le noir comme d'autres en plein jour.", stats=("Int",)),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(5, "Égorgement", "🔪", "saignee", "Un geste, et la gorge s'ouvre.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 21, "effets": {"degats": "3D8+{Ag/12}+{Int/12}"}},
	  remplace="egorgement"),
	L(5, "Venin double", "🧪", "poison", "Deux poisons mêlés dans la même entaille : l'un ronge la chair, l'autre l'esprit.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 21, "effets": {"degats": "1D6", "regen_pv": "-2-{Int/20}", "regen_pm": "-1-{Int/30}", "duree": 3}},
	  remplace="cigue"),
	A(5, "Essence de mandragore", "🌿", "poison_pm", "poison", "Une essence qui ronge la volonté."),
	# même saut que « Saut de l'ombre » (niv 3) : il retombe sur ses pattes, insaisissable
	L(5, "Saut du chat", "🐈", "saut", "D'un toit à l'autre, d'une ombre à l'autre, et il retombe toujours sur ses pattes.",
	  {"cible": "soi", "portee": 1, "cout_pm": 21, "effets": {"saut": 3, "esquive": 6, "duree": 2}},
	  remplace="saut_du_chat"),
	A(5, "Concentration mortelle", "🎯", "posture", "marque", "Plus rien n'existe que la cible.", stats=("Ag", "F")),
	# ── Niveau 6 ──
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(6, "Lame dans les reins", "🗡️", "lame", "Un coup sous la cuirasse, là où elle ne protège pas.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 25, "effets": {"degats": "3D8+{Ag/8}+{Int/12}"}},
	  remplace="lame_dans_les_reins"),
	A(6, "Nuage toxique", "☁️", "zone_cercle", "poison", "Une fiole lancée, et le poison se répand sur le groupe."),
	A(6, "Voler le souffle", "😮‍💨", "siphon", "ombre", "Un coup au plexus, et la victime ne peut plus rien."),
	A(6, "Marque de mort", "💀", "entrave", "marque", "La cible sait qu'elle est condamnée, et ses forces la quittent.", malus=("Vol", "Ag")),
	# passive rééquilibrée entre vocations (médiane de son palier)
	L(6, "Maître des ombres", "🌑", None, "Souplesse et grâce poussées au point où le regard glisse sur lui sans accrocher.",
	  {"effets": {"buffs": {"Ag": 5, "F": 2}, "esquive": 7}},
	  remplace="maitre_des_ombres", mode="passive"),
	# ── Niveau 7 ──
	P(7, "Ombre parmi les ombres", "🌑", "p_furtif", "Dans les souterrains, il est l'obscurité même.", terrains=OMBRE),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(7, "Assassinat", "💀", "saignee", "Un seul coup, celui pour lequel on l'a payé.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 29, "effets": {"degats": "3D10+{Ag/8}+{Int/12}"}},
	  remplace="assassinat"),
	A(7, "Venin du scorpion noir", "🦂", "poison", "poison", "Le poison le plus cher du marché noir."),
	A(7, "Danse des dagues", "🗡️", "zone_carre", "lame", "Les dagues volent autour de lui comme des guêpes.", rayon=2),
	A(7, "Pas de l'assassin", "👣", "saut", "furtif", "Il franchit la salle sans un bruit."),
	A(7, "Saignée silencieuse", "🩸", "drain", "drain", "Il boit la vie de sa victime avec sa lame."),
	# ── Niveau 8 ──
	# furtivité plutôt qu'esquive (MAX des passives, sous Ombre parmi les ombres)
	L(8, "Insaisissable", "💨", None, "Un instant on le voit, l'instant d'après on le cherche.",
	  {"effets": {"furtivite": 8}},
	  remplace="insaisissable", mode="passive"),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(8, "Coup du cobra", "🐍", "lame", "Une détente fulgurante, sans prévenir.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 33, "effets": {"degats": "4D10+{Ag/10}+{Int/12}"}},
	  remplace="coup_du_cobra"),
	A(8, "Poudre de sommeil", "😴", "entrave", "poudre", "Un nuage qui alourdit les paupières et les bras.", malus=("Ag", "Vol")),
	A(8, "Venin de l'âme", "🖤", "poison_pm", "poison", "Un poison qui n'attaque pas le corps, mais l'esprit."),
	A(8, "Éventail de dagues", "🪭", "zone_cone", "impact_plaie/cone_griffe", "Une poignée de couteaux lancés en éventail."),
	A(8, "Oubli de la douleur", "💉", "sang", "rage", "Une drogue qui fait oublier ses blessures le temps d'un coup."),
	# ── Niveau 9 ──
	L(9, "Cœur de glace", "🧊", None, "Un esprit froid tient le cœur en bride : plus il calcule, moins il tremble.",
	  {"effets": {"buffs": {"Vol": "5+{Int/14}"}, "regen_pm": 2}},
	  remplace="cur_de_glace", mode="passive"),
	P(9, "Main de la mort", "☠️", "p_carac", "Chaque geste est économe, et chaque geste tue.", stats=("Ag",)),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(9, "Exécution silencieuse", "🤫", "saignee", "La victime meurt sans avoir crié.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 37, "effets": {"degats": "4D10+{Ag/7}+{Int/12}"}},
	  remplace="execution_silencieuse"),
	A(9, "Peste noire", "☠️", "poison", "poison", "Une contagion distillée dans une fiole."),
	A(9, "Ombre mortelle", "🌑", "saut", "furtif", "Il surgit de l'ombre la plus lointaine."),
	A(9, "Brume empoisonnée", "🌫️", "zone_cercle", "poison", "Une brume verte qui s'étend et ronge les poumons.", rayon=2),
	A(9, "Pacte de l'ombre", "🌑", "posture", "ombre", "Il appelle l'obscurité à lui et s'y installe.", stats=("Ag", "Vol")),
	# ── Niveau 10 ──
	P(10, "Maître de la guilde noire", "🖤", "p_esquive", "Son nom ne se prononce qu'à voix basse."),
	# frappe de BURST : l'anatomie (Int) s'ajoute à l'adresse
	L(10, "Mort certaine", "⚰️", "saignee", "Il n'a jamais raté un contrat.",
	  {"cible": "ennemi", "jet": "cc", "portee": 1, "cout_pm": 39, "effets": {"degats": "5D10+{Ag/6}+{Int/12}"}},
	  remplace="mort_certaine"),
	A(10, "Fiole du maître empoisonneur", "⚗️", "poison", "poison", "Son chef-d'œuvre : un poison sans antidote."),
	A(10, "Fléau silencieux", "🗡️", "zone_carre", "lame", "Il traverse le groupe ennemi, et derrière lui chacun saigne.", rayon=2),
	A(10, "Disparition", "💨", "esquive_soi", "furtif", "Il n'était jamais là."),
	# passive rééquilibrée entre vocations (médiane de son palier)
	L(10, "Ombre incarnée", "👤", None, "Il n'entre pas dans un combat : il y est déjà, et personne ne sait où.",
	  {"effets": {"furtivite": 20, "buffs": {"Ag": 5, "F": 5}, "esquive": 10}},
	  remplace="ombre_incarnee", mode="passive"),
]
