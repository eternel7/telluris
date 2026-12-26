"""Lancement des outils de `dev/` depuis l'écran d'administration.

POURQUOI ICI ET PAS DANS UN ROUTER : le CATALOGUE est de la donnée pure (aucune DB, aucun
I/O au chargement) et `main.py` ne garde que des endpoints minces — même partage que
`utils/lint_dialogues.py`, dont la logique sert à la fois au CLI `dev/` et au bouton de
`/admin`.

⚠️ **LISTE BLANCHE, JAMAIS UN CHEMIN VENU DU CLIENT.** Le client n'envoie qu'un `id` du
catalogue ; l'argv est écrit ici, en dur. Un endpoint qui accepterait un nom de fichier —
même « juste sous dev/ » — serait une exécution de code arbitraire derrière un cookie admin.
Aucun `shell=True` non plus : `Popen` reçoit une LISTE, donc rien n'est interprété.

⚠️ **UN SEUL RUN À LA FOIS** (`_VERROU`) : deux générateurs écrivent volontiers le même
`jsons/*_a_importer.json`, et le journal est un tampon unique. Le second départ est refusé
(409) tant que le premier n'est pas terminé.
"""

import json
import os
import re
import subprocess
import sys
import threading
import time
from collections import OrderedDict

# Racine du dépôt (ce fichier est dans utils/) — cwd de tout ce qu'on lance : les scripts
# écrivent dans `jsons/` en chemin RELATIF, les lancer d'ailleurs les ferait échouer.
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Tampon de journal : au-delà, les plus VIEILLES lignes tombent (`base` mémorise combien,
# pour que les offsets du client restent absolus et qu'il sache qu'il a perdu du texte).
MAX_LIGNES = 4000


def _py(script: str, *args: str) -> list:
	"""argv d'un script Python du dépôt.

	⚠️ **`-u` n'est pas décoratif** : le stdout d'un processus fils redirigé vers un tube est
	BLOC-bufférisé, donc un `print` par doc traité n'arriverait qu'à la toute fin — un « tail »
	muet pendant deux minutes puis tout d'un coup. C'est le piège nº 1 de ce genre d'écran.
	⚠️ `sys.executable` et non « python » : c'est l'interpréteur qui fait tourner l'app.
	⚠️ Un script de `dev/retires/` ne se lance plus (dumps figés disparus, sorties qui
	écraseraient la base) : le viser lève dès le chargement du catalogue."""
	_refuser_retire(script)
	return [sys.executable, "-u", os.path.join("dev", script), *args]


# Scripts gardés pour l'historique, jamais relancés (dev/retires/README.md).
DOSSIER_RETIRES = "retires"


def _refuser_retire(script: str) -> None:
	parties = os.path.normpath(script).split(os.sep)
	if DOSSIER_RETIRES in parties or ".." in parties:
		raise ValueError(f"dev/{script} : script retiré ou hors de dev/, il ne se lance plus")


def _node(script: str, *args: str) -> list:
	_refuser_retire(script)
	return ["node", os.path.join("dev", script), *args]


def _module(mod: str, *args: str) -> list:
	"""argv d'un module Python lancé par `-m` (pytest) — même `-u` que `_py`, même raison."""
	return [sys.executable, "-u", "-m", mod, *args]


# ── Outils PARAMÉTRÉS (/admin/lieux) ─────────────────────────────────────────
# Une entrée à `params` reçoit des valeurs du client — et c'est précisément ce que la liste
# blanche interdisait jusqu'ici. Elle le reste : le client n'envoie JAMAIS un chemin ni un
# morceau d'argv. Chaque valeur est typée et VALIDÉE ici (`valider_params`), l'argv est bâti
# par `argv_fn` depuis ces valeurs, et les fichiers qu'un outil lit (dump, spec) sont écrits
# par le SERVEUR sous un nom qu'il choisit (`preparer`, injecté par main.py).
#
#   ville  → un `lieu:*` qui passe `ID_LIEU` ET figure parmi les villes connues
#   lieux  → liste non vide de `lieu:*` (≤ LIEUX_MAX), dédoublonnée, ordre gardé
#   json   → un OBJET JSON (≤ JSON_OCTETS_MAX), écrit dans un fichier par le serveur
#
# ⚠️ `dump_frais` : un générateur relit un DUMP pour n'injecter que son champ (CLAUDE.md §11) —
# relu sur un dump périmé, son import (PUT complet) écraserait les retouches faites depuis.
ID_LIEU = re.compile(r"^lieu:[a-z0-9_]{1,120}$")
LIEUX_MAX = 500
JSON_OCTETS_MAX = 256_000
_TYPES_PARAM = ("ville", "lieux", "json")


def est_ville(doc: dict) -> bool:
	"""Une cité gérable sur /admin/lieux. ⚠️ Lutèce n'a PAS de `categorie` (vide) : seule sa
	`sous_categorie` « capitale » la désigne — un filtre sur `categorie` seule l'oublierait."""
	return (doc.get("categorie") == "ville"
			or doc.get("sous_categorie") in ("ville", "capitale"))


def valider_params(outil: dict, brut, villes_connues=()) -> tuple:
	"""Valeurs typées d'un outil paramétré. Rend `(valeurs, None)` ou `(None, message)`."""
	attendus = {p["nom"]: p["type"] for p in outil.get("params") or []}
	if not attendus:
		return ({}, None) if not brut else (None, "Cet outil ne prend aucun paramètre.")
	if not isinstance(brut, dict):
		return None, "Paramètres : un objet est attendu."
	inconnus = sorted(set(brut) - set(attendus))
	if inconnus:
		return None, f"Paramètre(s) inconnu(s) : {', '.join(inconnus)}."
	villes = set(villes_connues or ())
	valeurs = {}
	for nom, typ in attendus.items():
		v = brut.get(nom)
		if typ == "ville":
			if not isinstance(v, str) or not ID_LIEU.match(v):
				return None, f"`{nom}` : identifiant de lieu invalide."
			if v not in villes:
				return None, f"`{nom}` : {v} n'est pas une ville connue."
		elif typ == "lieux":
			if not isinstance(v, list) or not v:
				return None, f"`{nom}` : une liste non vide d'identifiants est attendue."
			if len(v) > LIEUX_MAX:
				return None, f"`{nom}` : {len(v)} lieux, au plus {LIEUX_MAX}."
			if not all(isinstance(x, str) and ID_LIEU.match(x) for x in v):
				return None, f"`{nom}` : identifiant de lieu invalide dans la liste."
			v = list(dict.fromkeys(v))
		elif typ == "json":
			if not isinstance(v, dict):
				return None, f"`{nom}` : un objet JSON est attendu."
			if len(json.dumps(v, ensure_ascii=False).encode("utf-8")) > JSON_OCTETS_MAX:
				return None, f"`{nom}` : plus de {JSON_OCTETS_MAX // 1000} Ko."
		else:
			return None, f"Type de paramètre inconnu : {typ}."
		valeurs[nom] = v
	return valeurs, None


def spec_a_ecrire(outil: dict, valeurs: dict):
	"""Contenu du fichier de spec d'un outil à paramètre `json`, ou None.
	⚠️ La cité de la spec est la VILLE VALIDÉE, jamais celle que le JSON prétend : la spec
	collée à la main ne peut pas viser une autre ville que celle affichée."""
	nom = next((p["nom"] for p in outil.get("params") or [] if p["type"] == "json"), None)
	if not nom:
		return None
	spec = dict(valeurs[nom])
	if "ville" in valeurs:
		spec["cite"] = valeurs["ville"]
	return spec


# ── Catalogue ────────────────────────────────────────────────────────────────
# `ecrit` = ce que l'outil produit, affiché sous le sélecteur : un admin doit savoir AVANT
# de lancer si le geste est en lecture seule, s'il écrit un fichier, ou s'il touche la base.
# `danger` = confirmation exigée côté client (geste irréversible : base, branches GitHub).
CATALOGUE = [
	{
		"id": "lint_dialogues",
		"label": "🔍 Lint des dialogues — tous les jsons/",
		"argv": _py("lint_dialogues.py"),
		"ecrit": "Lecture seule.",
		"description": "Références mortes, nœuds inatteignables, conditions inconnues, noms "
			"de PNJ en dur. Sort en code 1 s'il reste une erreur. ⚠️ Les telluris-dump-*.json "
			"sont ignorés : ce sont des archives d'états passés.",
	},
	{
		"id": "calibrer_grille_image",
		"label": "🔍 Calibration de la grille depuis l'image (villes, forêts, souterrains)",
		"argv": _py("calibrer_grille_image.py"),
		"ecrit": "Lecture seule (dump + images).",
		"description": "Note chaque profil de utils/grille_image.PROFILS_GRILLE contre les "
			"grilles peintes à la main : F1 par valeur, murs nav retrouvés, passages creusés, "
			"zones isolées. Pour optimiser : python dev/calibrer_grille_image.py <profil> "
			"--optimiser (en console).",
	},
	{
		"id": "verifier_voies_monde",
		"label": "🛤️ Vérifier les voies du monde (trous entre les cartes de pays)",
		"argv": _py("verifier_voies_monde.py", "--min", "20"),
		"ecrit": "Lecture seule (dump + images).",
		"description": "Règle des flèches sur chaque carte de pays, connexions orientées et "
			"traversées maritimes (templates/scripts/voies_monde.js, comme l'outil 🛤️ de "
			"/admin/cartes-monde) : terres hors du réseau principal, pièges, portes hors règle. "
			"Code 1 s'il reste une porte hors règle ou un piège.",
	},
	{
		"id": "export_bestiaire",
		"label": "🐉 Export bestiaire (.xlsx)",
		"argv": _py("export_bestiaire.py"),
		"ecrit": "Écrit bestiaire.xlsx à la racine du dépôt. Lit la base.",
		"description": "Feuille d'équilibrage : attributs min/max + dérivées de combat "
			"calculées, espèces et races jouables côte à côte.",
	},
	{
		"id": "gen_marchands",
		"label": "🧑‍🌾 Générer les tenanciers génériques (pnj:marchand_*)",
		"argv": _py("gen_marchands.py"),
		"ecrit": "Écrit jsons/marchands_a_importer.json.",
		"description": "Un tenancier par catégorie de lieu marchand, avec l'arbre de dialogue "
			"de la quête de transport.",
	},
	{
		"id": "gen_guides",
		"label": "🧭 Générer le catalogue des guides locaux (rules:guides)",
		"argv": _py("gen_guides.py"),
		"ecrit": "Écrit jsons/guides_a_importer.json.",
		"description": "Métiers, localisation, tarifs et répliques des guides d'auberge. Doc "
			"présent au dump : seuls les tarifs et les répliques du paiement sont réécrits.",
	},
	{
		"id": "gen_negociant",
		"label": "⚖️ Générer le tenancier du négociant (pnj:marchand_negociant)",
		"argv": _py("gen_negociant.py"),
		"ecrit": "Écrit jsons/negociant_a_importer.json.",
		"description": "Le « marchand pur » n'a aucune recette, donc aucun tenancier généré par "
			"gen_marchands : ce doc sert de modèle au poste de négociant des propriétés. Doc "
			"neuf : refus si l'_id existe déjà dans le dump.",
	},
	{
		"id": "gen_echanges_cite",
		"label": "🏪 Générer les échanges des biens avec leur cité (rules:proprietes)",
		"argv": _py("gen_echanges_cite.py"),
		"ecrit": "Écrit jsons/echanges_cite_a_importer.json.",
		"description": "Commis, charretier, teneur de livres, crieur et leurs aménagements ; achats "
			"ouverts par les bureaux de négoce, jardins qui produisent seuls, réglages des échanges "
			"et du négociant (utils/echanges_cite.py). Relit le dump : n'ajoute que ce qui manque.",
	},
	{
		"id": "gen_colonisation",
		"label": "🏕️ Générer la voie de colonisation (rules:colonisation + lieux modèles)",
		"argv": _py("gen_colonisation.py"),
		"ecrit": "Écrit jsons/colonisation_moteur_a_importer.json.",
		"description": "Chiffres du moteur (bâtiments, fortifications, métiers, sécurité, moral, menace) "
			"et sept lieux modèles génériques, un par palier (utils/colonisation.py). Relit le dump : "
			"n'ajoute que les blocs et les modèles qui manquent.",
	},
	{
		"id": "gen_contenants",
		"label": "👜 Générer les contenants (copies d'Architectes, reliques)",
		"argv": _py("gen_contenants.py"),
		"ecrit": "Écrit jsons/contenants_a_importer.json.",
		"description": "Objets à poids fixe qui contiennent plus qu'ils ne pèsent (utils/contenants.py) : "
			"Besace profonde, Urne intérieure, Coffre de retrait, reliques et objets du lore. Docs "
			"neufs : refus si un _id existe déjà dans le dump.",
	},
	{
		"id": "gen_jetons_especes",
		"label": "🐉 Gabarits des jetons de combat (espèces)",
		"argv": _py("gen_jetons_especes.py"),
		"ecrit": "Écrit jsons/jetons_especes_a_importer.json.",
		"description": "Pose `jeton: {taille, forme}` sur les espèces qui occupent plus d'une "
			"case (dragon 3x2, cheval 1x2…). Table exhaustive : échoue si une espèce du dump n'y "
			"est pas classée. Relit le dump le plus récent et n'injecte que ce champ : "
			"régénération idempotente.",
	},
	{
		"id": "gen_insensible_furtivite",
		"label": "👻 Espèces insensibles à la furtivité",
		"argv": _py("gen_insensible_furtivite.py"),
		"ecrit": "Écrit jsons/insensible_furtivite_a_importer.json.",
		"description": "Ajoute le tag `insensible_furtivite` aux espèces listées (fantôme, spectre, chauves-souris, archanges…) : "
			"elles repèrent le joueur furtif d'office. Relit le dump le plus récent et "
			"n'ajoute que le tag : régénération idempotente.",
	},
	{
		"id": "gen_debuffs_monstres",
		"label": "🎯 Debuffs des monstres (marque, anti-soin)",
		"argv": _py("gen_debuffs_monstres.py"),
		"ecrit": "Écrit jsons/debuffs_monstres_a_importer.json.",
		"description": "Les trois compétences de monstre neuves tirées par `utils/debuffs_monstre.py` "
			"(marque du chasseur, plaie maudite, entaille infectée). Vérifie que chaque capacité "
			"des pools existe ; n'écrit que les docs absents du dump le plus récent.",
	},
	{
		"id": "gen_vocations_transitions",
		"label": "🔀 Transitions entre vocations",
		"argv": _py("gen_vocations_transitions.py"),
		"ecrit": "Écrit jsons/vocations_transitions_a_importer.json.",
		"description": "Doc `rules:vocations_transitions` ({vocation: [vocations nouvelles accessibles]}) "
			"lu par le changement de vocation et la page d'accueil. Contrôle les ids contre "
			"`rules:vocations` du dump le plus récent ; n'écrit le doc que s'il en diffère.",
	},
	{
		"id": "gen_pistage",
		"label": "🐾 Passive Lecture des traces (forestier)",
		"argv": _py("gen_pistage.py"),
		"ecrit": "Écrit jsons/competence_pistage_a_importer.json.",
		"description": "Passive « Lecture des traces » du forestier, niveau 0 : nomme l'espèce et le "
			"grade des traces relevées. Remplace l'ancien test sur la vocation. N'écrit que le doc "
			"absent du dump le plus récent ou qui en diffère : régénération idempotente.",
	},
	{
		"id": "gen_renseignement",
		"label": "🔎 Renseignement : méthodes par vocation",
		"argv": _py("gen_renseignement.py"),
		"ecrit": "Écrit jsons/renseignement_a_importer.json.",
		"description": "Doc `rules:renseignement` (méthodes 🔎 Se renseigner par vocation, informateur "
			"de taverne) et item générique `item:note_renseignement`. Chaque méthode est validée "
			"(caractéristique inconnue refusée). N'écrit que les docs absents du dump le plus récent "
			"ou qui en diffèrent : régénération idempotente.",
	},
	{
		"id": "gen_renseignement_guilde",
		"label": "🔎 Renseignement : salle commune de guilde",
		"argv": _py("gen_renseignement_guilde.py"),
		"ecrit": "Écrit jsons/renseignement_guilde_a_importer.json.",
		"description": "`rules:renseignement` à jour (recrues du tableau, réceptionniste) et service "
			"`renseignement` + choix « Que sait-on de… ? » sur chaque PNJ de comptoir de guilde (doc "
			"relu et fusionné, lint sans erreur). N'écrit que les docs qui diffèrent du dump le plus récent.",
	},
	{
		"id": "gen_murs_defis",
		"label": "🧱 Murs dressés, défis du duelliste, capacités de monstre",
		"argv": _py("gen_murs_defis.py"),
		"ecrit": "Écrit jsons/murs_defis_a_importer.json.",
		"description": "Dix sorts et deux compétences de mur (PV et PA par case, 12 à 24 rounds), neuf "
			"défis résistibles du duelliste, capacités reprises des monstres et cinq mécaniques neuves ; "
			"grimoires et recettes compris. N'écrit que les docs absents du dump le plus récent.",
	},
	{
		"id": "gen_defis_elargis",
		"label": "📢 Défis élargis (vocations, chefs humanoïdes)",
		"argv": _py("gen_defis_elargis.py"),
		"ecrit": "Écrit jsons/defis_elargis_a_importer.json.",
		"description": "Résistance et malus sur sept capacités provocantes du duelliste, du guerrier, du "
			"paladin et du templier ; « Défi du chef » aux boss et chefs humanoïdes qui se battent de "
			"front. À importer après les murs et défis. N'écrit que les docs qui diffèrent du dump.",
	},
	{
		"id": "gen_ambidextre",
		"label": "⚔️ Passive Ambidextre (combat à deux armes)",
		"argv": _py("gen_ambidextre.py"),
		"ecrit": "Écrit jsons/competences_ambidextre_a_importer.json.",
		"description": "Une passive « Ambidextre » par vocation (assassin 2, duelliste 3, voleur 6, "
			"barbare 6, guerrier 8) : pas de malus de précision à la seconde arme. N'écrit que les "
			"docs absents du dump le plus récent ou qui en diffèrent : régénération idempotente.",
	},
	{
		"id": "gen_differenciation_assassin_duelliste",
		"label": "🤺 Différencier assassin et duelliste",
		"argv": _py("gen_differenciation_assassin_duelliste.py"),
		"ecrit": "Écrit jsons/differenciation_assassin_duelliste_a_importer.json et "
			"docs/competences_vocations_1_10.md.",
		"description": "Enchaîne gen_competences_1_10 (entrées remplacées de l'assassin et du duelliste), "
			"l'exigence d'arme et l'équilibrage des hors-norme : provocations du duelliste, riposte, "
			"entraves au lieu des saignements, furtivité de l'assassin, burst Int / usure Cha. "
			"N'écrit que les docs qui diffèrent du dump le plus récent.",
	},
	{
		"id": "gen_competences_armes",
		"label": "🗡 Exigence d'arme des compétences",
		"argv": _py("gen_competences_armes.py"),
		"ecrit": "Écrit jsons/competences_armes_a_importer.json et docs/competences_armes.md.",
		"description": "Pose le champ `arme` sur les compétences (frappe cc → arme de mêlée, tir cd → "
			"arme de tir, plus une table d'exceptions : moine, cris, fioles, jet, deux armes, boucliers, "
			"lames, postures, passives), range deux boucliers en `sous_categorie: bouclier` et rend "
			"aux variantes sur mesure les tags de leur base qui leur manquent (`legere`, `armure_cuir`…). "
			"N'écrit que les docs qui changent : régénération idempotente.",
	},
	{
		"id": "gen_animations_capacites",
		"label": "🎬 Animations et sons des sorts et compétences",
		"argv": _py("gen_animations_capacites.py"),
		"ecrit": "Écrit jsons/animations_capacites_a_importer.json.",
		"description": "Propose une animation (image + son) aux sorts et compétences actives "
			"qui n'en ont pas : un doc `animation:capa_<thème>` par thème (copie d'une feuille "
			"déjà réglée + un son), puis `animation` sur chaque capacité. Table exhaustive : "
			"échoue sur une capacité non classée. Ne touche ni une capacité déjà animée ni un "
			"thème déjà en base. Relit le dump le plus récent : régénération idempotente.",
	},
	{
		"id": "gen_sons",
		"label": "🔊 Sons du combat et musiques de donjon",
		"argv": _py("gen_sons.py"),
		"ecrit": "Écrit jsons/sons_a_importer.json.",
		"description": "Un doc `animation:son_<canal>` (son seul) par canal de combat et la "
			"world-var COMBAT_ANIMATIONS_DEFAUT pour les seuls canaux vides ; un cri par "
			"famille d'espèce (gobelin, ogre, géant, spectre, dragon, bête…) posé sur les "
			"espèces sans animation ; le déclic du piège ; `musique` du puits de Chartres et "
			"des catacombes de Lutécia. Ne touche rien de déjà réglé. ⚠️ rules:world_variables "
			"part ENTIER depuis le dump.",
	},
	{
		"id": "gen_equipement_humanoides",
		"label": "⚔️ Équipement des monstres humanoïdes",
		"argv": _py("gen_equipement_humanoides.py"),
		"ecrit": "Écrit jsons/equipement_humanoides_a_importer.json.",
		"description": "Pose `items` (armes + armures tirées au combat, lâchées en butin) sur "
			"les espèces `humanoide`. Table exhaustive : échoue si un humanoïde du dump n'y est "
			"pas classé ou si une pièce dépasse les caracts minimales de l'espèce. Relit le dump "
			"le plus récent et n'injecte que ce champ : régénération idempotente.",
	},
	{
		"id": "gen_direction_marchands",
		"label": "🧭 Demander son chemin aux tenanciers",
		"argv": _py("gen_direction_marchands.py"),
		"ecrit": "Écrit jsons/direction_marchands_a_importer.json.",
		"description": "Pose sur les `pnj:marchand_*` le dialogue où le joueur SAISIT le nom "
			"d'un lieu de la ville : direction et repère si le nom est exact, trois noms proches "
			"sinon. Relit les docs depuis le dump figé et n'y injecte que ce fragment : "
			"régénération idempotente.",
	},
	{
		"id": "gen_progeniture",
		"label": "👪 Donner une famille aux tenanciers d'Auxerre",
		"argv": _py("gen_progeniture.py"),
		"ecrit": "Écrit jsons/progeniture_a_importer.json.",
		"description": "Pose le bloc `progeniture` sur l'entrée `pnj` d'une dizaine de "
			"boutiques : c'est le contenu qui allume les escortes d'enfants perdus, chez le "
			"parent comme au comptoir de la guilde.",
	},
	{
		"id": "gen_secours",
		"label": "🆘 Ouvrir les secours d'aventuriers aux comptoirs",
		"argv": _py("gen_secours.py"),
		"ecrit": "Écrit jsons/secours_a_importer.json.",
		"description": "Pose `services.escorte.secours` et ses nœuds de dialogue sur le PNJ de "
			"chaque comptoir de guilde : le comptoir confie le sauvetage d'aventuriers en péril "
			"autour de la cité ou dans un donjon proche (utils/secours.py).",
	},
	{
		"id": "gen_objets_uniques",
		"label": "🪨 Objets uniques (bonus records, pouvoirs)",
		"argv_fn": lambda v, f: _py("gen_objets_uniques.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/objets_uniques_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/objets_uniques_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Chiffres des 26 objets sans recette laissés par une créature unique ou remis par "
			"un PNJ (Bracelets de terre d'Antée, Rame du nocher, Clé de l'abîme…). Le fichier ne porte "
			"que le DIFF avec la base ; base à jour ⇒ aucun fichier écrit. Les variantes sur mesure "
			"déjà façonnées gardent leurs chiffres.",
	},
	{
		"id": "gen_critiques_armes",
		"label": "🎯 Critique des armes (chance, puissance) contre toucher",
		"argv_fn": lambda v, f: _py("gen_critiques_armes.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/critiques_armes_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/critiques_armes_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Échange du toucher contre du critique sur les armes (barème par famille et "
			"exceptions de dev/critiques_table.py), les matières concernées et les variantes sur mesure. "
			"Le fichier ne porte que le DIFF ; base à jour ⇒ aucun fichier écrit.",
	},
	{
		"id": "gen_sorties_guilde",
		"label": "🚪 Sortie directe des maisons de guilde (réception, comptoir, bureau du maître)",
		"argv_fn": lambda v, f: _py("gen_sorties_guilde.py", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/sorties_guilde_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/sorties_guilde_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Un bouton « Ressortir dans la ville » depuis la réception, le comptoir et le bureau du maître, "
			"à sens unique. À relancer après avoir déplacé la porte d'une guilde ou bâti une nouvelle maison. "
			"Le fichier ne porte que le DIFF ; base à jour ⇒ aucun fichier écrit.",
	},
	{
		"id": "gen_reliques_uniques",
		"label": "🏆 Matières des créatures uniques (bonus records, pouvoirs)",
		"argv_fn": lambda v, f: _py("gen_reliques_uniques.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/reliques_uniques_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/reliques_uniques_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Reliques des grands démons, plumes des archanges, six matières légendaires et "
			"cinq butins uniques : bonus au-delà des autres matières et pouvoirs transmis à la pièce "
			"façonnée (`competence:relique_*` compris). Le fichier ne porte que le DIFF avec la base ; "
			"base à jour ⇒ aucun fichier écrit. Les pièces déjà façonnées gardent leurs chiffres.",
	},
	{
		"id": "gen_fabrication_matieres",
		"label": "⚒️ Ce qu'une matière apporte sur mesure (bloc `fabrication`)",
		# `dump_frais` : l'import est un PUT complet, et une relance sur un dump périmé (ou figé)
		# réémettrait des matières retouchées depuis.
		"argv_fn": lambda v, f: _py("gen_fabrication_matieres.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/fabrication_matieres_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/fabrication_matieres_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Pose le bloc `fabrication` (fragment de nom + modificateurs) sur les "
			"matières premières de sa table : c'est ce qu'elles confèrent à une pièce commandée "
			"SUR MESURE chez un grand magasin. Sans ce bloc, une matière reste utilisable mais "
			"n'apporte rien — comportement d'avant, aucune migration. ⚠️ Ne touche AUCUNE "
			"recette : ajouter un intrant ouvrirait un point de vente pour lui et risquerait la "
			"fausse feuille. Le fichier ne porte que le DIFF avec la base (docs dont le bloc "
			"change, repris du dump pour garder les retouches manuelles) ; base à jour ⇒ aucun "
			"fichier écrit. Relançable à volonté ; liste les matières que personne ne travaille "
			"et les blocs posés hors de la table.",
	},
	{
		"id": "gen_carcasses_parties",
		"label": "🔪 Pré-calculer les portions des carcasses",
		# `dump_frais` : l'import est un PUT complet, et une relance sur un dump périmé (ou figé)
		# réémettrait des carcasses retouchées depuis.
		"argv_fn": lambda v, f: _py("gen_carcasses_parties.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/carcasses_parties_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/carcasses_parties_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "FACULTATIF : en jeu, toute carcasse se découpe et les portions / morceaux "
			"manquants sont créés au premier coup de lame. Pré-calcule les portions anatomiques "
			"(tête, corps, pattes, queue, ailes) de TOUTES les carcasses avec leur table de dépeçage, "
			"et pose `decoupe` sur la carcasse source — utile après un changement de DEPECAGE_TAGS. "
			"Un doc généré (`portion_de`) n'est jamais relu comme source. Le fichier ne porte que le DIFF "
			"avec la base ; base à jour ⇒ aucun fichier écrit. Liste les portions d'une ancienne "
			"génération à supprimer à la main.",
	},
	{
		"id": "gen_typologie_armes",
		"label": "⚖️ Typologie des armes : lourdes / équilibrées / légères",
		"argv": _py("gen_typologie_armes.py"),
		"ecrit": "Écrit jsons/typologie_armes_a_importer.json.",
		"description": "Pose `lourde` ou `legere` sur les armes de corps à corps et de jet "
			"(aucun tag = équilibrée), d'après la restriction F/Ag, le poids et les deux mains, "
			"plus une liste d'exceptions (daishō, hast d'adresse). Ne porte que le delta avec le "
			"dump ; le tir n'est pas concerné.",
	},
	{
		"id": "gen_armures",
		"label": "🛡️ Générer la passe « armures »",
		"argv": _py("gen_armures.py"),
		"ecrit": "Écrit jsons/armures_recettes_a_importer.json et …_bonus_pa_….",
		"description": "item:peaux (matière feuille) + recettes de fabrication, et bonus_pa "
			"renseigné sur les docs armure.",
	},
	{
		"id": "gen_epaulieres",
		"label": "🛡️ Générer les pièces d'épaules",
		"argv": _py("gen_epaulieres.py"),
		"ecrit": "Écrit jsons/epaulieres_a_importer.json.",
		"description": "L'emplacement « Epaules » de la silhouette n'avait AUCUN item à "
			"porter : 21 pièces (plates, mailles, cuir, fourrure, os, plumes) + leurs "
			"recettes, sur des matières auto-approvisionnées pour que les ateliers "
			"puissent réellement les produire.",
	},
	{
		"id": "gen_armes_armures_add2e",
		"label": "⚔️ Générer les armes et armures d'AD&D 2e",
		"argv": _py("gen_armes_armures_add2e.py"),
		"ecrit": "Écrit jsons/armes_armures_add2e_a_importer.json.",
		"description": "Armes et armures d'AD&D 2e (listes des Maraudeurs de Greyhawk) "
			"absentes du jeu, avec leurs recettes. Docs NEUFS : échoue si un _id ou un nom "
			"existe déjà dans le dump le plus récent, ou si une matière est une fausse feuille.",
	},
	{
		"id": "gen_jardinerie",
		"label": "🌱 Générer la filière végétale (jardinerie)",
		"argv": _py("gen_jardinerie.py"),
		"ecrit": "Écrit jsons/jardinerie_a_importer.json.",
		"description": "Graines → plantes cultivées → fruits/simples → remèdes et philtres "
			"(jardinier, apothicaire, alchimiste).",
	},
	{
		"id": "gen_magasins_auxerre",
		"label": "🏪 Générer les magasins manquants d'Auxerre",
		"argv": _py("gen_magasins_auxerre.py"),
		"ecrit": "Écrit jsons/magasins_auxerre_a_importer.json (+ la liste des images manquantes).",
		"description": "Porte Auxerre à deux magasins de chaque type possible. N'écrit que ce "
			"qui manque : relancer sur un dump plus récent est idempotent.",
	},
	{
		"id": "gen_specialites_france",
		"label": "🥐 Générer les spécialités de terroir (recettes portées)",
		"argv": _py("gen_specialites_france.py"),
		"ecrit": "Écrit jsons/specialites_france_a_importer.json.",
		"description": "Dix spécialités françaises de fournil et de cuisine, portées par un "
			"lieu (`recette.lieu_portee`) : elles ne se cuisent que sous ce lieu, la remontée "
			"se faisant par `lieu_parent`. ⚠️ Rattache aussi les trois cités à `lieu:france` — "
			"sans quoi la chaîne s'arrête à la ville et aucune portée « pays » n'aboutit. Le "
			"script REFUSE d'écrire une recette portée par un lieu sans atelier du métier "
			"(morte-née), et dit recette par recette ce qui arrive au rayon sans le joueur.",
	},
	{
		"id": "gen_magasins_superieurs",
		"label": "🏛️ Générer les grandes manufactures de Lutèce",
		"argv": _py("gen_magasins_superieurs.py"),
		"ecrit": "Écrit jsons/magasins_superieurs_a_importer.json (+ la liste des images manquantes).",
		"description": "Les 18 magasins de niveau supérieur : enseignes, portes, tenanciers et "
			"items exclusifs. La FUSION des métiers n'est pas écrite ici — elle vit dans la "
			"variable de monde LIEU_CATEGORIES_FUSION et se résout à la lecture. ⚠️ Le script "
			"rebranche db.config sur le dump avant d'importer utils.marche : il REFUSE d'écrire "
			"une recette dont un métier réuni ferait tout à lui seul, ou dont un intrant est "
			"hors de portée de la maison. Le rapport dit, recette par recette, ce qui arrive au "
			"rayon sans le joueur. RELANÇABLE : ce qui est déjà en base est sauté, jamais réémis "
			"(un PUT complet écraserait une retouche faite à la main) ; sans rien à créer, aucun "
			"fichier n'est écrit.",
	},
	{
		"id": "gen_matieres_generiques_bois",
		"label": "🪵 Générer les matières génériques de bois",
		"argv": _py("gen_matieres_generiques_bois.py"),
		"ecrit": "Écrit jsons/matieres_generiques_bois_a_importer.json.",
		"description": "Un doc générique par calibre (branche, petit_rondin, rondin, "
			"gros_rondin) — sans lui le prix retombe au plancher de 1 cu, sans aucune erreur.",
	},
	{
		"id": "gen_essences_bois",
		"label": "🌲 Générer les essences de bois (conifères, Méditerranée, terres sèches, tropiques)",
		"argv": _py("gen_essences_bois.py"),
		"ecrit": "Écrit jsons/essences_bois_a_importer.json.",
		"description": "28 essences avec leur chaîne de découpe (palmiers : chaîne réduite) et le "
			"petit rondin manquant de l'alisier, l'aulne, l'orme et le saule. N'émet que l'absent du dump.",
	},
	{
		"id": "gen_loot_immateriel",
		"label": "🦴 Donner un débouché aux butins immatériels",
		"argv": _py("gen_loot_immateriel.py"),
		"ecrit": "Écrit jsons/loot_immateriel_a_importer.json.",
		"description": "32 butins d'espèces (esprits, morts-vivants, constructs) ont une "
			"sous_categorie VIDE : aucune recette ne les consomme, donc aucun marchand ne "
			"les rachète. Leur pose une sous-catégorie par famille + les recettes qui les "
			"transforment.",
	},
	{
		"id": "gen_recettes_empenneur_archerie",
		"label": "🏹 Croiser les recettes empenneur ↔ archerie",
		"argv": _py("gen_recettes_empenneur_archerie.py"),
		"ecrit": "Écrit jsons/recettes_empenneur_archerie_a_importer.json.",
		"description": "Les deux métiers travaillent la même matière : ce qu'on sait faire "
			"chez l'un, on sait le faire chez l'autre.",
	},
	{
		"id": "gen_encre_scriptorium",
		"label": "🖋️ Donner au scriptorium une encre au pigment",
		"argv": _py("gen_encre_scriptorium.py"),
		"ecrit": "Écrit jsons/encre_scriptorium_a_importer.json.",
		"description": "Sans encre au-dessus de sa cible, le scriptorium ne fabrique aucun "
			"livre (sort, recette, carte). Sa seule encre venait du sang, qu'aucun appro ne "
			"livre : recette pigment ×1 → encre ×2. ⚠️ L'encre passe de 12-36 cu à 30-90 cu.",
	},
	{
		"id": "gen_ouvrages_historiques",
		"label": "📚 Récits historiques et tenanciers des bibliothèques",
		"argv": _py("gen_ouvrages_historiques.py"),
		"ecrit": "Écrit jsons/ouvrages_historiques_a_importer.json (delta contre le dump).",
		"description": "Livres de figures historiques ramenés à Telluris, écrits à leur manière, "
			"dont des paires d'auteurs aux théories opposées : lecture seule, fabriqués par les "
			"scriptoriums et bibliothèques (plafond de titres : RECITS_PLAFOND). Tenanciers "
			"génériques bibliothèque / grande bibliothèque clonés du grand scriptorium.",
	},
	{
		"id": "gen_grimoires",
		"label": "📖 Générer les grimoires des sorts qui n'en ont pas",
		# Sans paramètre, mais `dump_frais` : l'import est un PUT complet, relire le dump committé
		# réémettrait un grimoire retouché depuis — et l'écraserait.
		"argv_fn": lambda v, f: _py("gen_grimoires.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/grimoires_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/grimoires_a_importer.json. Rien en base avant 📥 Importer.",
		"description": "Un grimoire UNIQUE (`sorts: [le sort]`) et sa recette de scriptorium pour "
			"chaque sort qui n'en a pas — un sort que seul un grimoire multiple cite reçoit quand "
			"même le sien. Prix et rareté par niveau (5-15 ag au niveau 0, 10n-30n ag au niveau n), "
			"matières reprises de la recette de grimoire la plus répandue. ⚠️ Chaque recette neuve "
			"entre au tirage de TOUS les scriptoriums. Signale aussi les grimoires qu'aucune recette "
			"ne produit. Refuse tout le lot sur un `_id` déjà pris par autre chose ; sans rien à "
			"créer, n'écrit aucun fichier.",
	},
	{
		"id": "gen_sorts_caracteristiques",
		"label": "🧮 Générer les sorts à formules de caractéristiques",
		# `dump_frais` : un `_id` déjà en base et retouché depuis doit faire REFUSER le lot,
		# pas être écrasé par le PUT complet de l'import.
		"argv_fn": lambda v, f: _py("gen_sorts_caracteristiques.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/sorts_caracteristiques_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/sorts_caracteristiques_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "28 sorts des niveaux 0 à 10 dont la puissance lit le lanceur "
			"(`1D{Int/5}`, `soin 1D6+{Vol/10}`, durée, buffs, portée à formule, partage de "
			"soin), chacun avec son animation dédiée (découpe recopiée d'une animation active, "
			"son posé), son grimoire unique et sa recette de scriptorium. Refuse tout le lot "
			"sur un `_id` déjà pris par un doc différent ; déjà tout en base ⇒ aucun fichier.",
	},
	{
		"id": "gen_grimoires_sans_plume",
		"label": "🪶 Retirer la plume d'oie des recettes de grimoire",
		# Même raison que gen_grimoires : l'import est un PUT complet et ces recettes sont
		# réémises ENTIÈRES — relire le dump committé écraserait tout ajustement fait depuis.
		"argv_fn": lambda v, f: _py("gen_grimoires_sans_plume.py", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/grimoires_sans_plume_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/grimoires_sans_plume_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "`item:Plume_d_oie` n'est pas une feuille d'appro (une recette de "
			"scriptorium la produit) et sa matière `plumes` non plus : elle n'arrive que par le "
			"flux de la cité, où l'armurerie et la plumasserie puisent avant. Sans plume au "
			"rayon AU-DESSUS de la cible, aucune recette de grimoire n'est applicable — cinq "
			"grimoires produits dans le monde en six jours au dump du 20/09, pendant que "
			"l'encre et le papier s'entassaient. Les grimoires s'alignent sur les livres de "
			"contenu : papier + encre + pigment. ⚠️ Le scriptorium cesse d'acheter la plume "
			"comme matière (il la rachète toujours : il la produit).",
	},
	{
		"id": "gen_recettes_orphelins",
		"label": "⊘ Recettes des items orphelins (ni produits ni utilisés)",
		# Dump frais : un orphelin se lit d'après les recettes EN BASE — sur un dump périmé, un
		# item qui a gagné une recette depuis en recevrait une seconde.
		"argv_fn": lambda v, f: _py("gen_recettes_orphelins.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/recettes_orphelins_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/recettes_orphelins_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Écrit une recette (table du script) pour chaque orphelin du graphe des "
			"recettes, hors composants, livres de contenu (tick du scriptorium) et carte de "
			"guilde. Refuse tout le lot sur une fausse feuille, un intrant sans doc, une "
			"catégorie sans lieu, une recette de grande maison non croisée, un `_id` déjà pris "
			"ou un orphelin sans ligne. Crée aussi 4 matières brutes (lin, laine tissée, soie, "
			"pierre), vérifiées auto-approvisionnées donc achetables au tissage, à la grande "
			"manufacture textile, à l'armurerie, à la bijouterie et chez l'artisan.",
	},
	{
		"id": "gen_prix_variantes",
		"label": "⚒️ Recalculer le prix des variantes sur mesure",
		# Dump frais : l'import est un PUT complet ; sur un dump périmé, une variante retouchée
		# depuis (ou une matière dont la rareté a bougé) serait réémise telle qu'avant.
		"argv_fn": lambda v, f: _py("gen_prix_variantes.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/prix_variantes_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/prix_variantes_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Une variante ne retouche jamais sa `valeur`, figée à sa création : "
			"celles d'avant le correctif portent le devis de leur premier client (revente "
			"jusqu'à ×18 la commande, ou sous le coût de revient). Recalcule leur `valeur` par "
			"la règle des commandes neuves (coûts de revient, plafond = plancher de commande) "
			"et remonte la rareté des matières qui confèrent plus d'un palier au-dessus de la "
			"leur. UN fichier, DIFF seul (champ `valeur` ou `rarete`) ; base à jour ⇒ vide. "
			"Contrôle : audit économique §7.",
	},
	{
		"id": "gen_pieges",
		"label": "🪤 Pièges : compétences voleur/forestier, objets, recettes, animations",
		# Dump frais : l'import est un PUT complet ; sur un dump périmé, un doc retouché depuis
		# (compétence, objet, animation réglée dans /admin/animations) serait réémis tel qu'avant.
		"argv_fn": lambda v, f: _py("gen_pieges.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/pieges_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/pieges_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Niveau 1 : Détection et Désamorçage des pièges (voleur, forestier). "
			"Niveaux 2 → 8 : une compétence de POSE par niveau et par vocation, chacune "
			"consommant un objet différent ; les objets neufs et leur recette (intrants déjà "
			"consommés par l'atelier) ; 3 animations sprite + son (déclenchement, désamorçage "
			"réussi / raté). Refuse tout le lot sur un `_id` pris par un doc différent, un "
			"objet sans recette, un intrant inconnu de l'atelier ou une vocation absente ; "
			"un doc déjà en base à l'identique est sauté.",
	},
	{
		"id": "gen_capacites_monstres",
		"label": "🐉 Monstres : capacités innées, tags de magie et d'IA",
		# Dump frais : les espèces sont réémises ENTIÈRES (PUT complet) ; sur un dump périmé,
		# une espèce retouchée depuis serait réécrite telle qu'avant.
		"argv_fn": lambda v, f: _py("gen_capacites_monstres.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/capacites_monstres_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/capacites_monstres_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Compétences innées `competence:monstre_*` (souffles, venins, regards, "
			"cris…) et, sur les espèces relues, le champ `competences` + les tags `magie_*` "
			"(sorts tirés par profil) et `ia_*` (types d'IA). Delta seul, rien n'est retiré ; "
			"refuse tout le lot sur une espèce ou un profil absent, ou un `_id` pris par "
			"une autre vocation.",
	},
	{
		"id": "gen_competences_1_10",
		"label": "⚡ Compétences de vocation niveaux 1 → 10 (animation + son)",
		"argv": _py("gen_competences_1_10.py"),
		"ecrit": "Écrit jsons/competences_vocations_1_10_a_importer.json et "
			"docs/competences_vocations_1_10.md.",
		"description": "Complète chaque niveau 1 → 10, existantes comprises : 4 compétences "
			"pour une vocation à magie (actives seulement), 2 passives + 5 actives sinon. "
			"Données par vocation dans dev/competences_1_10/, valeurs tirées d'une échelle par "
			"niveau ; chaque active pointe vers un thème animation:capa_* sonore. Refuse tout "
			"le lot sur une garde violée (invariants de check_competences_doc, compte, thème, "
			"nom ou `_id` déjà pris) ; une compétence déjà en base n'est pas réémise.",
	},
	{
		"id": "gen_cout_pm",
		"label": "💧 Coût en PM de toutes les capacités actives (compétences + sorts)",
		# `dump_frais` : le doc émis est le doc RELU de la base (PUT complet).
		"argv_fn": lambda v, f: _py("gen_cout_pm.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/cout_pm_competences_sorts_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/cout_pm_competences_sorts_a_importer.json et "
			"docs/cout_pm_rapport.md. Rien en base avant 📥 Importer.",
		"description": "Recalcule le `cout_pm` de toutes les compétences actives et de tous les "
			"sorts par l'évaluateur commun utils/cout_pm.py : base du niveau × coef de forme "
			"(zone, rituel, drain, sang, cri, soin de zone) × prime de famille (sort ×1,25) × "
			"rapport des montants au standard (borné ×0,5 / ×2). Une capacité non évaluable "
			"(invocation, contrôle, maintenue) garde son coût ; tout est réémis.",
	},
	{
		"id": "gen_competences_caracteristiques",
		"label": "🧮 Compétences 1 → 10 à formules de caractéristiques",
		# `dump_frais` : le doc émis est le doc RELU de la base (PUT complet) — sur un dump
		# périmé, une retouche faite depuis en base serait écrasée.
		"argv_fn": lambda v, f: _py("gen_competences_caracteristiques.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/competences_caracteristiques_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/competences_caracteristiques_a_importer.json et "
			"docs/competences_caracteristiques.md. Rien en base avant 📥 Importer.",
		"description": "Retouche les actives du lot 1 → 10 : l'effet principal (dégâts, malus, "
			"poison, siphon, buff, soin, PM, esquive) lit une caractéristique du lanceur, "
			"choisie par vocation et par forme d'effet (`{F/8}`, `-3-{Int/10}`…). Valeur "
			"d'origine conservée à la référence 30 + 4 × niveau. Un doc déjà à formule est "
			"sauté ; tout converti ⇒ aucun fichier.",
	},
	{
		"id": "gen_villes_images",
		"label": "🏙 Créer les lieux des cartes de ville sans lieu (grille depuis l'image)",
		# Dump frais : une carte se dit « sans lieu » d'après les `image` des lieux en base — sur
		# un dump périmé, une ville créée depuis serait réémise, et son import (PUT complet)
		# effacerait la grille retouchée à la main.
		"argv_fn": lambda v, f: _py("gen_villes_images.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/villes_images_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/villes_images_a_importer.json (+ un aperçu PNG "
			"par ville). Rien en base avant 📥 Importer.",
		"description": "Pour chaque carte de templates/resources/towns/ (*_capital, *_city, "
			"*_start_city) qu'aucun lieu ne cite : un `lieu:*` minimal (ville / capitale, "
			"`lieu:france` pour les cités françaises) et la grille de gen_grille_image.py, à "
			"cases carrées de la taille de celles des villes en base. Première passe à retoucher "
			"dans l'éditeur : les zones isolées sont signalées. Refuse tout le lot sur un `_id` "
			"déjà pris ; sans carte orpheline, n'écrit aucun fichier. Requiert Pillow.",
	},
	{
		"id": "gen_cartes_pays",
		"label": "🗺 Créer les lieux des cartes de pays sans lieu (murs nav depuis l'image)",
		# Dump frais, même raison que gen_villes_images : un pays créé depuis serait réémis et
		# son import (PUT complet) effacerait les murs retouchés à la main.
		"argv_fn": lambda v, f: _py("gen_cartes_pays.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/cartes_pays_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/cartes_pays_a_importer.json (+ un aperçu PNG "
			"par carte). Rien en base avant 📥 Importer.",
		"description": "Pour chaque carte de pays de templates/resources/maps/ (liste blanche : "
			"ni globes, ni hameau, ni fortifications) qu'aucun lieu ne cite : un `lieu:*` "
			"minimal de catégorie pays et la grille du profil `pays` — `cells` toutes à 1, la "
			"côte seule murée en nav (les fleuves ne bloquent rien). Cases carrées de la taille de celles des pays en base. Première passe à "
			"retoucher dans l'éditeur : les îles sont signalées. Refuse tout le "
			"lot sur un `_id` déjà pris ; sans carte orpheline, n'écrit aucun fichier. "
			"Requiert Pillow.",
	},
	{
		"id": "gen_voisins_france",
		"label": "🧭 La France et ses voisins : plaine européenne, Bruges, Aix, Espagne, Italie, Rome, Pannonie, Roumanie, Bucarest",
		# Dump frais : `lieu:france`, `lieu:italie`, `lieu:espagne`, `lieu:roumanie`, `lieu:rome`
		# et `lieu:bucarest` sont réémis ENTIERS (PUT complet) ; sur un dump périmé, une retouche faite
		# depuis à leur grille serait effacée.
		"argv_fn": lambda v, f: _py("gen_voisins_france.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/voisins_france_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/voisins_france_a_importer.json (+ un aperçu "
			"PNG par lieu émis). Rien en base avant 📥 Importer.",
		"description": "Un seul fichier : la plaine européenne et ses cités Bruges et "
			"Aix-la-Chapelle, la Pannonie (créées avec leur grille si absentes), l'Espagne (nav "
			"repris : la côte seule), et les connexions France ↔ plaine / Espagne / Italie, "
			"Italie ↔ Rome / Pannonie, Pannonie ↔ Roumanie, Roumanie ↔ Bucarest. Le territoire "
			"du voisin que montre une carte est mis à 0 (cells) : on ne change de carte que par "
			"les connexions, posées sur la frontière et NOMMÉES (« Col de Roncevaux — Espagne »). N'émet que ce qui diffère du dump ; toute case hors de la "
			"terre de sa carte refuse le lot. Requiert Pillow.",
	},
	{
		"id": "gen_ports_manche",
		"label": "⛵ Ports de la Manche : Calais, Douvres, leurs quais et la traversée du Pas",
		# Dump frais : les cités, une fois créées, sont relues du dump (retouches de l'éditeur
		# gardées) ; seuls les docs qui diffèrent sont émis.
		"argv_fn": lambda v, f: _py("gen_ports_manche.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/ports_manche_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/ports_manche_a_importer.json (+ un aperçu PNG "
			"par cité créée). Rien en base avant 📥 Importer.",
		"description": "Un seul fichier : `lieu:calais` (France) et `lieu:douvres` "
			"(Angleterre) avec leur grille proposée et leurs portes de rempart ouvertes, leurs "
			"sorties vers la carte du pays, les quais (sous-lieux, capitaine présent), la carte "
			"`lieu:manche`, les routes `traversee:calais_douvres` / `douvres_calais`, les deux "
			"capitaines (service `traversee`) et les ponts de navire (cartes de combat en mer). "
			"N'émet que ce qui diffère du dump. Requiert Pillow.",
	},
	{
		"id": "gen_frontieres_calees",
		"label": "🧭 Frontières calées (la carte la plus détaillée fait foi), Calais en France",
		# Dump frais : enchaîne gen_voisins_france (PUT complet de `lieu:france`…), gen_ports_manche
		# et gen_villes_pays (PUT complet de `lieu:egypte`, `lieu:afrique_du_nord`).
		"argv_fn": lambda v, f: _py("gen_frontieres_calees.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/frontieres_calees_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/frontieres_calees_a_importer.json. Rien "
			"en base avant 📥 Importer.",
		"description": "Un seul fichier, les sorties de « La France et ses voisins », « Ports "
			"de la Manche » et des villes des pays fusionnées : sur chaque frontière, la carte "
			"la plus détaillée fait foi (plaine sur France, Italie sur France et Pannonie, "
			"Pannonie sur Roumanie, Afrique du Nord sur Égypte), passages face à face, Calais "
			"posée sur la carte de France. Les connexions périmées partent en `_deleted` "
			"(supprimées à l'import). N'émet que ce qui diffère du dump. Requiert Pillow."
	},
	{
		"id": "gen_aksoum",
		"label": "📍 Aksoum, posée sur la carte d'Afrique du Nord",
		# Dump frais : une fois créée, la cité est relue du dump (retouches de l'éditeur
		# gardées) ; seuls les docs qui diffèrent sont émis. `lieu:afrique_du_nord` n'est pas
		# réémis.
		"argv_fn": lambda v, f: _py("gen_aksoum.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/aksoum_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/aksoum_a_importer.json (+ un aperçu PNG si "
			"la cité est créée). Rien en base avant 📥 Importer.",
		"description": "Un seul fichier : `lieu:aksoum` (towns/aksoum_capital.webp, première "
			"passe de grille, parent Afrique du Nord) et ses trois sorties (est, sud, ouest) "
			"vers le coin sud-est de la carte d'Afrique du Nord, sur les hauts plateaux. "
			"N'émet que ce qui diffère du dump. Requiert Pillow.",
	},
	{
		"id": "gen_villes_pays",
		"label": "📍 Poser chaque cité sur la carte de son pays, frontière Égypte ↔ Afrique du Nord (+ lieux d'Abou Simbel et de son Grand Temple, d'Atlantis et de Mu)",
		# Dump frais : une cité qui reçoit son `lieu_parent` ou sa grille, `lieu:egypte` et
		# `lieu:afrique_du_nord` sont réémis ENTIERS (PUT complet) ; sur un dump périmé, une
		# retouche faite depuis à leur grille serait effacée.
		"argv_fn": lambda v, f: _py("gen_villes_pays.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/villes_pays_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/villes_pays_a_importer.json (+ un aperçu PNG "
			"par lieu créé). Rien en base avant 📥 Importer.",
		"description": "Connexions pays ↔ cité pour Lyon, Orléans (France), Londres "
			"(Angleterre), Reykjavík, Akureyri (Islande), Sydney, Melbourne (Australie), "
			"Alexandrie et Le Caire (Égypte) : la cité dessinée sur la carte du pays ↔ une "
			"sortie par route, libellée « <cité> — par l'ouest » ; `lieu_parent` posé s'il "
			"manque. Frontière Égypte ↔ Afrique du Nord comme France ↔ plaine : territoire du "
			"voisin mis à 0, 17 passages nommés (côte de Sollum → mer Rouge), une case sur deux "
			"côté Afrique du Nord ; une connexion en base tombée dans le territoire mis à 0 est "
			"signalée, à retirer à la main. Refait la grille de Lyon (sans enceinte, nav "
			"vide, ponts ouverts), une seule fois. Crée aussi `lieu:atlantis` et `lieu:mu` (grille depuis l'image), sans "
			"connexion, et `lieu:abou_simbel` (grille DESSINÉE, eau seule reprise de l'image), "
			"posé sur l'Afrique du Nord, sortie par le pont, avec l'intérieur du Grand Temple "
			"(`lieu:grand_temple_d_abou_simbel`, grille dessinée) relié à la porte du temple. N'émet que ce qui diffère du dump ; toute case hors de sa zone refuse "
			"le lot. Requiert Pillow.",
	},
	{
		"id": "gen_terrain_tags",
		"label": "🌲 Générer les terrain_tags des zones d'influence",
		"argv": _py("gen_terrain_tags.py"),
		"ecrit": "Écrit un jsons/*_a_importer.json.",
		"description": "Vocabulaire de DÉCOR lu par select_battle_map — à ne pas confondre "
			"avec les tags d'une entrée de table_evenements, qui sont des créatures.",
	},
	{
		"id": "purge_connexions_simulation",
		"label": "🧹 Connexions orphelines — SIMULATION",
		"argv": _py("purge_connexions_orphelines.py"),
		"ecrit": "Lecture seule (aperçu).",
		"description": "Liste les docs type=connection dont au moins un nœud ne mène à aucun "
			"lieu existant (même règle que la colonne node_inexistant de /admin/table).",
	},
	{
		"id": "purge_connexions_appliquer",
		"label": "🧹 Connexions orphelines — APPLIQUER (supprime en base)",
		"argv": _py("purge_connexions_orphelines.py", "--appliquer"),
		"ecrit": "⚠️ SUPPRIME des documents en base. Irréversible.",
		"danger": True,
		"description": "Supprime les connexions listées par la simulation. Fail-closed : si "
			"l'existence des lieux ne peut pas être lue, rien n'est supprimé.",
	},
	{
		"id": "purger_branches_simulation",
		"label": "🌿 Branches git de plus de 7 jours — SIMULATION",
		# `--compter` : `Popen` ne branche aucun stdin, la question du CLI n'aurait pas de réponse.
		"argv": _py("purger_branches.py", "--compter"),
		"ecrit": "Lecture seule (rafraîchit les références d'origin : git fetch --prune).",
		"description": "Compte et liste les branches dont le dernier commit a plus de 7 jours, "
			"sur origin et dans le clone du serveur. Épargnées : branche courante, main, "
			"master, branche par défaut d'origin et toute branche portant une pull request "
			"OUVERTE (API GitHub, GITHUB_TOKEN ; API muette ⇒ arrêt sans rien faire).",
	},
	{
		"id": "purger_branches_appliquer",
		"label": "🌿 Branches git de plus de 7 jours — APPLIQUER (supprime sur GitHub)",
		"argv": _py("purger_branches.py", "--oui"),
		"ecrit": "⚠️ SUPPRIME des branches sur origin (GitHub) et dans le clone du serveur. "
			"Irréversible.",
		"danger": True,
		"description": "Supprime les branches listées par la simulation (git push --delete, "
			"puis git branch -D). Mêmes branches épargnées ; si les pull requests ouvertes ne "
			"peuvent pas être lues, rien n'est supprimé.",
	},
	{
		"id": "purger_branches_inutiles_simulation",
		"label": "🍂 Branches git déjà dans main — SIMULATION",
		"argv": _py("purger_branches.py", "--inutiles", "--compter"),
		"ecrit": "Lecture seule (rafraîchit les références d'origin : git fetch --prune).",
		"description": "Liste, quel que soit leur âge, les branches dont le travail est dans main : "
			"dernier commit dans l'historique de main, ou tête exacte d'une pull request "
			"fusionnée. Un commit poussé après la fusion garde la branche, listée à part. "
			"Mêmes branches épargnées que pour la purge par âge.",
	},
	{
		"id": "purger_branches_inutiles_appliquer",
		"label": "🍂 Branches git déjà dans main — APPLIQUER (supprime sur GitHub)",
		"argv": _py("purger_branches.py", "--inutiles", "--oui"),
		"ecrit": "⚠️ SUPPRIME des branches sur origin (GitHub) et dans le clone du serveur. "
			"Irréversible.",
		"danger": True,
		"description": "Supprime les branches listées par la simulation. Une branche qui a bougé "
			"depuis le tri est refusée ; si les pull requests ne peuvent pas être lues, rien "
			"n'est supprimé.",
	},
	{
		"id": "audit_economy",
		"label": "⚖️ Audit économique — recettes, rayons, marges",
		# `--dernier` et pas un chemin figé : l'argv d'une entrée est écrit ICI, en dur, et
		# `Popen` ne branche aucun stdin — le bouton ne peut donc pas poser la question que le
		# script pose en CLI (sans dump il sortirait en code 2). Le rapport nomme en tête le
		# dump retenu : le choix est automatique, il n'est pas caché.
		"argv": _py("audit_economy.py", "--dernier"),
		"ecrit": "Lecture seule. Lit le dump le plus récent de jsons/, jamais la base.",
		"description": "Indicateurs d'équilibrage : part des items qu'aucune recette "
			"atteignable ne produit, part des recettes dont le produit n'entre jamais en rayon "
			"(flux de cité compris), marge médiane d'un objet fabriqué, et les matières RACINES "
			"que seul l'aventurier apporte (ce que chacune débloque, ce qu'on perd sans elle), "
			"les matières SANS SOURCE (ni recette, ni appro, ni dépeçage, ni butin, ni récolte), "
			"et les variantes SUR MESURE mal cotées (revente > commande, ou sous le revient). "
			"Rebranche `db.config` sur le dump avant d'importer `utils.marche` : les prix et "
			"coûts de revient sortent du moteur du jeu, pas d'une réimplémentation. ⚠️ "
			"Hypothèses de référence documentées en tête de dev/audit_economy.py (A à K) — "
			"notamment « en rayon » = sans le joueur ravitailleur.",
	},
	{
		"id": "gen_analyse_armes_armures",
		"label": "🗡️ Analyse des armes et armures — prix, rareté, restrictions",
		# `--dernier`, comme l'audit économique : lecture seule, le rapport nomme le dump lu.
		"argv": _py("gen_analyse_armes_armures.py", "--dernier"),
		"ecrit": "Lecture seule. Lit le dump le plus récent de jsons/, jamais la base.",
		"description": "Compare les armes et armures à leurs pareilles (mêlée 1/2 mains, hast, "
			"jet, tir, bouclier, une famille par zone du corps, bijou, harnachement) : "
			"puissance en équivalent dégâts, prix du jeu (moteur de marché branché sur le dump), "
			"corrélation prix↔puissance et prix↔poids, pièces trop chères ou bradées, rareté "
			"inversée, restrictions inertes ou mal ciblées, champs que le moteur lit autrement "
			"(effets inertes, portée/tags, deux mains, barème PA × poids), trous de gamme. "
			"Variantes sur mesure exclues. Pondérations et hypothèses en tête du script.",
	},
	{
		"id": "gen_corrections_armes_armures",
		"label": "🛡️ Corrections d'équilibrage des armes et armures (10/10)",
		# `dump_frais` : l'import est un PUT complet, relire un dump périmé réémettrait des
		# pièces retouchées depuis.
		"argv_fn": lambda v, f: _py("gen_corrections_armes_armures.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/corrections_armes_armures_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/corrections_armes_armures_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Armes de départ sans restriction (et communes, sauf l'Épée d'argent), "
			"malus de vitesse des armes allégé d'un cran, malus des armures lourdes selon le poids "
			"(≥ 14 kg : −1), pièces hors barème PA × poids alourdies, régénération de PM de la "
			"Baguette ouvragée et du Sceptre d'apparat, petits bonus des vêtements nus, raretés "
			"revues, Arc du Grand Atelier tagué `tir`, Chasse-mouches en insigne (Cha +5), "
			"restrictions relevées de +5 au total, réparties (plafonnées au minimum des espèces qui portent la pièce), "
			"armes de jet sans bonus de corps à corps. Tables "
			"figées : relancé sur une base déjà corrigée, il n'écrit rien. Le fichier ne porte que "
			"le DIFF ; un id absent refuse tout le lot.",
	},
	{
		"id": "gen_poids_pa_torse",
		"label": "🦺 Poids et PA des armures de torse (23/12)",
		"argv_fn": lambda v, f: _py("gen_poids_pa_torse.py", "--dump", f["dump"]),
		"dump_frais": True,
		"sortie": "jsons/poids_pa_torse_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/poids_pa_torse_a_importer.json. "
			"Rien en base avant 📥 Importer.",
		"description": "Poids et points d'armure de 21 pièces de torse, hausses de PA reportées sur "
			"leurs variantes sur mesure (ni leur poids, ni les baisses). Tables figées : relancé sur "
			"une base à jour, il n'écrit rien. DIFF seul.",
	},
	# ── /admin/lieux : outils PARAMÉTRÉS par la ville et les lignes affichées ──────────
	# Absents de /admin/dev-tools (qui ne sait pas saisir de paramètre, cf. `catalogue_payload`).
	# Tous `dump_frais` : le dump relu est écrit par le serveur à l'instant du lancement.
	{
		"id": "lieux_magasins_json",
		"portee": "lieux",
		"label": "🏪 Magasins depuis un JSON",
		"params": [{"nom": "ville", "type": "ville"}, {"nom": "spec", "type": "json"}],
		"argv_fn": lambda v, f: _py("gen_magasins.py", "--dump", f["dump"], "--spec", f["spec"]),
		"dump_frais": True,
		"sortie": "jsons/magasins_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/magasins_a_importer.json. Rien en base avant 📥 Importer.",
		"description": "Un lieu + sa connexion par entrée de la spec, même forme que le lot de lieux "
			"de l'éditeur. `cite` est forcée à la ville affichée. Refuse TOUT le lot sur un `_id` "
			"déjà pris, une case absente, hors grille, de terrain ≠ 1 ou déjà porteuse du même "
			"métier. « 📍 Compléter les positions » propose des cases de la région principale.",
	},
	{
		"id": "lieux_progeniture",
		"portee": "lieux",
		"label": "👪 Progéniture des marchands affichés",
		"params": [{"nom": "lieux", "type": "lieux"}],
		"argv_fn": lambda v, f: _py("gen_progeniture.py", "--dump", f["dump"],
									"--lieux", ",".join(v["lieux"])),
		"dump_frais": True,
		"sortie": "jsons/progeniture_lieux_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/progeniture_lieux_a_importer.json. Rien en base avant 📥 Importer.",
		"description": "Pose un bloc `progeniture` sur la 1re entrée `pnj` des boutiques affichées "
			"dont le tenancier est un `pnj:marchand_*` explicite. Prénoms et noms du répertoire du "
			"recrutement, portraits empruntés à `characters/`, tirage déterministe par lieu. Une "
			"famille déjà écrite n'est JAMAIS réécrite (le prénom fait l'id de la quête).",
	},
	{
		"id": "lieux_audit_economy",
		"portee": "lieux",
		"label": "⚖️ Audit économique de la ville",
		"params": [{"nom": "ville", "type": "ville"}],
		"argv_fn": lambda v, f: _py("audit_economy.py", f["dump"], "--ville", v["ville"]),
		"dump_frais": True,
		"ecrit": "Régénère un dump (jsons/telluris-dump-*.json) et l'audite. Rien d'autre.",
		"description": "Les trois indicateurs de l'audit économique, restreints aux ateliers de la "
			"ville, aux recettes que l'un d'eux peut cuire et aux objets qu'elles visent — plus "
			"une ligne par atelier (recettes, en rayon sans le joueur, matières manquantes).",
	},
	{
		"id": "lieux_grille_traits",
		"portee": "lieux",
		"label": "✒️ Grille de la ville relue par les traits d'encre",
		"params": [{"nom": "ville", "type": "ville"}, {"nom": "spec", "type": "json"}],
		"argv_fn": lambda v, f: _py("gen_grille_traits.py", v["ville"], "--dump", f["dump"],
									"--spec", f["spec"]),
		"dump_frais": True,
		"sortie": "jsons/grille_traits_a_importer.json",
		"ecrit": "Régénère un dump, écrit jsons/grille_traits_a_importer.json (+ un aperçu PNG). "
			"Rien en base avant 📥 Importer.",
		"description": "Pour une ville DESSINÉE À L'ENCRE : rue = pixel clair et beige entre les "
			"traits noirs (ni encre, ni pierre grise, région ≥ 300 px) ; case praticable à 10 px "
			"de rue sur 256, mur nav entre deux cases qu'un trait sépare. Spec `{}` : toute la "
			"carte. `{\"enceinte\": [[x, y], …]}` : polygone posé sur la crête du rempart — son "
			"anneau est fermé, seul l'intérieur est relu, le dehors garde sa grille. "
			"`\"passages\": [[[x, y], …]]` : cases ouvertes à la main (arche, pont-levis). Liste "
			"les zones isolées. Ne pose pas de porte de rempart (🏰 de l'éditeur). Requiert Pillow.",
	},
	{
		"id": "pytest",
		"label": "🧪 Suite de tests pure (pytest)",
		# `--color=no` : sans tty pytest se décolore déjà tout seul, mais un PY_COLORS/FORCE_COLOR
		# traînant dans l'environnement suffirait à cracher des séquences ANSI dans le notepad,
		# qui les afficherait telles quelles (il écrit en textContent).
		# `-p no:cacheprovider` : sans lui, pytest écrit un dossier .pytest_cache — l'outil ne
		# serait alors plus « lecture seule », ce que la fiche promet.
		"argv": _module("pytest", "tests/", "-q", "--color=no", "-p", "no:cacheprovider"),
		"ecrit": "Lecture seule.",
		"description": "Logique Python PURE : stats, combat, marché/recettes, consommables, "
			"sorts, quêtes, escortes… Aucune dépendance base (db/config tolère l'absence de "
			"CouchDB à l'import). `pytest` est dans requirements.txt (installé par le docker-compose) : "
			"l'entrée tourne depuis cette page.",
	},
	{
		"id": "check_js",
		"label": "🧪 Contrôle syntaxique du JS des templates (node)",
		"argv": _node("check_js.js"),
		"ecrit": "Lecture seule.",
		"description": "⚠️ Exige `node`, qui n'est PAS installé dans l'image python:3.11-slim "
			"du conteneur : depuis cette page, l'outil échouera tant que ce sera le cas. "
			"À lancer côté poste de développement.",
	},
	{
		"id": "test_slots_client",
		"label": "🧪 Tests d'exécution de la barre de slots (node)",
		"argv": _node("test_slots_client.js"),
		"ecrit": "Lecture seule.",
		"description": "⚠️ Exige `node` (cf. ci-dessus). Exécute les fonctions PURES extraites "
			"du template de combat dans un contexte vm.",
	},
	{
		"id": "test_saut_client",
		"label": "🧪 Tests d'exécution du ciblage de saut (node)",
		"argv": _node("test_saut_client.js"),
		"ecrit": "Lecture seule.",
		"description": "⚠️ Exige `node` (cf. ci-dessus). Éprouve le SEUL ciblage de la page "
			"qui porte sur une CASE et non sur un acteur : cases d'arrivée offertes (miroir "
			"de `_verifier_saut`, mur franchi compris) et parcours du mode `pendingSaut`.",
	},
	{
		"id": "test_resize_client",
		"label": "🧪 Tests d'exécution du redimensionnement de grille (node)",
		"argv": _node("test_resize_client.js"),
		"ecrit": "Lecture seule.",
		"description": "⚠️ Exige `node` (cf. ci-dessus). Exécute les fonctions PURES du "
			"redimensionnement de carte (éditeur /admin/editor) : rééchantillonnage de `cells`, "
			"remappage du dict creux `nav`, recalage des zones et des portes.",
	},
	{
		"id": "test_deplacement_client",
		"label": "🧪 Tests d'exécution des règles de marche (node)",
		"argv": _node("test_deplacement_client.js"),
		"ecrit": "Lecture seule.",
		"description": "⚠️ Exige `node` (cf. ci-dessus). Exécute `templates/scripts/deplacement.js`, "
			"partagé par play_town, le combat et le mode test de l'éditeur. C'est son SEUL test : "
			"la règle de marche (terrain, `nav`, bornes) n'existe NULLE PART côté serveur.",
	},
	{
		"id": "test_portes_client",
		"label": "🧪 Tests d'exécution des portes de rempart (node)",
		"argv": _node("test_portes_client.js"),
		"ecrit": "Lecture seule.",
		"description": "⚠️ Exige `node` (cf. ci-dessus). Exécute les fonctions PURES du flux "
			"« porte de rempart » de /admin/editor : les cinq documents d'une paire, la fusion "
			"préservant les clés inconnues, l'ordre des nœuds (permuter changerait la porte de "
			"côté), et la reconstitution d'une paire depuis l'un ou l'autre de ses deux lieux.",
	},
	{
		"id": "test_dialogues_client",
		"label": "🧪 Tests d'exécution de l'éditeur de dialogues (node)",
		"argv": _node("test_dialogues_client.js"),
		"ecrit": "Lecture seule.",
		"description": "⚠️ Exige `node` (cf. ci-dessus). Exécute les fonctions PURES de "
			"/admin/dialogues : fusion préservant les clés inconnues (doc, nœud, choix), "
			"atteignabilité des nœuds (nœuds de service compris), offres de transport et "
			"d'escorte, placement du graphe.",
	},
]

_PAR_ID = OrderedDict((o["id"], o) for o in CATALOGUE)


# Jamais publié : le client n'a aucune raison de connaître la ligne de commande, et la publier
# inviterait à la renvoyer. (`argv_fn` est une fonction : pas du JSON, de toute façon.)
_PRIVES = ("argv", "argv_fn")


def catalogue_payload(portee: str | None = None) -> list:
	"""Le catalogue tel qu'un écran l'affiche, sans `_PRIVES`.

	`portee=None` → /admin/dev-tools : les seules entrées SANS `params` (l'écran ne sait pas en
	saisir, les lancer sans valeur les ferait refuser). `portee="lieux"` → /admin/lieux."""
	if portee is None:
		choisis = [o for o in CATALOGUE if not o.get("params")]
	else:
		choisis = [o for o in CATALOGUE if o.get("portee") == portee]
	return [{k: v for k, v in o.items() if k not in _PRIVES} for o in choisis]


# ── Exécution ────────────────────────────────────────────────────────────────
_VERROU = threading.Lock()
_RUN = None   # dict de l'exécution courante (la dernière lancée, terminée ou non)


def _nouvelle_execution(outil: dict, run_id: str) -> dict:
	return {
		"run_id": run_id,
		"outil": outil["id"],
		"label": outil["label"],
		"lignes": [],
		"base": 0,          # index absolu de lignes[0] — ce qui précède est tombé du tampon
		"fini": False,
		"code": None,
		"proc": None,
		"debut": time.time(),
	}


def _emettre(run: dict, texte: str) -> None:
	run["lignes"].append(texte)
	trop = len(run["lignes"]) - MAX_LIGNES
	if trop > 0:
		del run["lignes"][:trop]
		run["base"] += trop


def _lire_sortie(run: dict) -> None:
	"""Thread de pompage : stdout+stderr fusionnés, ligne à ligne, jusqu'à la fin du fils."""
	proc = run["proc"]
	try:
		for ligne in proc.stdout:
			_emettre(run, ligne.rstrip("\n"))
	except Exception as err:      # tube cassé, décodage… : on le DIT plutôt que de finir muet
		_emettre(run, f"[erreur de lecture] {err}")
	finally:
		try:
			code = proc.wait()
		except Exception:
			code = None
		run["code"] = code
		duree = time.time() - run["debut"]
		_emettre(run, "")
		_emettre(run, f"── terminé en {duree:.1f} s — code de sortie {code} "
			+ ("✓" if code == 0 else "✗"))
		run["fini"] = True


def lancer(outil_id: str, params=None, preparer=None, villes_connues=()):
	"""Démarre un outil. Renvoie `(run, erreur)` — `erreur` = `(code HTTP, message)`.

	Outil PARAMÉTRÉ : `params` est validé AVANT le verrou (un refus ne bloque personne), puis
	`preparer(outil, valeurs)` — injecté par main.py, seul à toucher la base et le disque —
	écrit le dump et la spec, et rend leurs chemins RELATIFS à la racine, que `argv_fn` place.
	⚠️ La préparation a lieu SOUS le verrou et APRÈS le contrôle « déjà en cours » : on n'écrit
	pas un dump de plusieurs Mo pour se voir refuser le lancement."""
	global _RUN
	outil = _PAR_ID.get(outil_id)
	if not outil:
		return None, (404, f"Outil inconnu : {outil_id}")
	valeurs, refus = valider_params(outil, params, villes_connues)
	if refus:
		return None, (422, refus)
	if outil.get("argv_fn") and preparer is None:
		return None, (500, "Cet outil exige une préparation (dump, spec) que l'appelant ne fournit pas.")
	with _VERROU:
		if _RUN is not None and not _RUN["fini"]:
			return None, (409, f"« {_RUN['label']} » est encore en cours.")
		fichiers = {}
		if outil.get("argv_fn"):
			try:
				fichiers = preparer(outil, valeurs) or {}
			except Exception as err:
				return None, (500, f"Préparation impossible : {err}")
			argv = outil["argv_fn"](valeurs, fichiers)
		else:
			argv = outil["argv"]
		# ⚠️ Créé APRÈS la préparation : `debut` sert à dater le fichier produit (`sortie_fraiche`),
		# le dump qu'on vient d'écrire ne doit pas passer pour la sortie du run.
		run = _nouvelle_execution(outil, f"{outil_id}-{int(time.time() * 1000)}")
		# ⚠️ Environnement : dans une image slim la locale est POSIX, donc le stdout d'un fils
		# redirigé vers un tube s'encode en ASCII — le premier `print` accentué (tous les
		# scripts du projet parlent français) lèverait un UnicodeEncodeError et l'outil
		# semblerait planter tout seul. PYTHONIOENCODING ferme ce cas.
		env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
		for cle, chemin in fichiers.items():
			_emettre(run, f"# {cle} écrit par le serveur : {chemin}")
		_emettre(run, "$ " + " ".join(argv))
		_emettre(run, "")
		try:
			run["proc"] = subprocess.Popen(
				argv,                          # LISTE : aucun shell, rien n'est interprété
				cwd=RACINE,
				stdout=subprocess.PIPE,
				stderr=subprocess.STDOUT,      # un seul flux : l'ordre des lignes est celui du script
				text=True,
				encoding="utf-8",
				errors="replace",
				bufsize=1,
				env=env,
			)
		except FileNotFoundError:
			_emettre(run, f"[introuvable] {argv[0]} — cet exécutable n'existe pas "
				"dans le conteneur.")
			run["fini"], run["code"] = True, 127
			_RUN = run
			return run, None
		except Exception as err:
			_emettre(run, f"[échec du lancement] {err}")
			run["fini"], run["code"] = True, 1
			_RUN = run
			return run, None
		_RUN = run
	threading.Thread(target=_lire_sortie, args=(run,), daemon=True).start()
	return run, None


def journal(offset: int = 0) -> dict:
	"""Tranche du journal à partir d'`offset` (index ABSOLU depuis le début du run).

	Le client renvoie l'offset qu'on lui a donné : c'est ce qui rend le tail insensible à une
	requête perdue ou doublée. `perdu` > 0 signale un débordement du tampon — mieux vaut le
	dire que de laisser croire à une sortie continue."""
	run = _RUN
	if run is None:
		return {"actif": False, "lignes": [], "offset": 0, "fini": True, "code": None}
	debut = max(offset, run["base"])
	i = debut - run["base"]
	lignes = run["lignes"][i:] if i >= 0 else list(run["lignes"])
	return {
		"actif": True,
		"run_id": run["run_id"],
		"outil": run["outil"],
		"label": run["label"],
		"lignes": lignes,
		"offset": run["base"] + len(run["lignes"]),
		"perdu": max(0, run["base"] - offset) if offset else 0,
		"fini": run["fini"],
		"code": run["code"],
	}


def sortie_fraiche(outil_id: str, mtime_fn=os.path.getmtime):
	"""Chemin RELATIF du fichier produit par le DERNIER run de cet outil — seulement s'il a fini
	en code 0 et que le fichier est plus récent que son départ. `(chemin, None)` ou
	`(None, (code HTTP, message))`.

	⚠️ Sans ce contrôle, 📥 Importer enverrait le fichier d'un run PRÉCÉDENT : un générateur qui
	refuse le lot ou n'a rien à écrire laisse l'ancien fichier en place — et l'import est un PUT
	complet (CLAUDE.md §11)."""
	outil = _PAR_ID.get(outil_id)
	if not outil or not outil.get("sortie"):
		return None, (404, "Cet outil ne produit aucun fichier à importer.")
	run = _RUN
	if run is None or run.get("outil") != outil_id or not run.get("fini"):
		return None, (409, "Aucun run terminé de cet outil.")
	if run.get("code") != 0:
		return None, (409, f"Le dernier run a échoué (code {run.get('code')}) : rien à importer.")
	chemin = outil["sortie"]
	try:
		mtime = mtime_fn(os.path.join(RACINE, chemin))
	except OSError:
		return None, (404, f"{chemin} n'a pas été écrit.")
	if mtime < run["debut"]:
		return None, (409, f"{chemin} date d'avant ce run : le générateur n'a rien écrit.")
	return chemin, None


def arreter() -> bool:
	"""Demande l'arrêt du run courant (SIGTERM). Le thread de pompage conclura tout seul."""
	run = _RUN
	if run is None or run["fini"] or not run.get("proc"):
		return False
	try:
		run["proc"].terminate()
		return True
	except Exception:
		return False


def en_cours():
	"""Libellé de l'outil qui tourne encore, sinon None — un redémarrage de FastAPI le tuerait."""
	run = _RUN
	return run["label"] if run is not None and not run["fini"] else None
