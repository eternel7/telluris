#!/usr/bin/env python
"""Sorts ÉLÉMENTAIRES : combler les niveaux vides de l'école (4, 5, 7, 9) et l'aligner sur les autres."""
# dev/gen_sorts_elementaires.py
#
# POURQUOI. Au dump du 02/12/2026 l'école Élémentaire n'avait que 21 sorts (les autres : 32 à 45),
# AUCUN aux niveaux 4, 5, 7 et 9, un seul aux niveaux 3 et 6, aucune invocation, et presque que
# des dégâts de feu. Les 21 sorts ci-dessous (Auteur, 02/12/2026) portent l'école à 42, avec au
# moins trois sorts par niveau de 1 à 10, et y font entrer la terre, l'eau, la glace et l'air,
# ainsi que du soutien, du contrôle et une invocation. Inspiration : la liste des sorts de
# l'élémentaliste de Pathfinder (écoles de l'air, de la terre, du feu et de l'eau), les mythes
# adaptés au monde (règles d'écriture de telluris-lore).
#
# CALIBRAGE. PM, dés et formules repris des autres écoles au même niveau (médiane des PM
# relue dans le dump au lancement, imprimée pour contrôle) : une frappe simple de niveau 4 vaut
# 2D8+{Int/8} pour 22 PM, une zone de niveau 5 2D8+{Int/10}… L'élémentaliste lit l'Int, comme
# les sorts élémentaires existants. Garde-fous de contenu (gen_sorts_caracteristiques) : un
# buff par formule ≤ {Car/3}, une durée ≤ 6 à 80, jamais de V par formule.
#
# MÉCANIQUES — toutes du moteur actuel :
#   · zone PERSISTANTE (offensif + `zone` + `maintien`, dérivée) : Pierres acérées, Bourbier,
#     Tourbillon de Charybde, Souffle de Pélé ;
#   · `abattre` (Bourrasque d'Éole, Ébranleur des terres, Cyclone de Fūjin) ;
#   · état `petrification` (Étreinte de la roche) : l'état n'était porté que par l'Illusoire,
#     la terre le prend aussi (Auteur, 02/12/2026) ; `famille: "envoutement"` comme tout sort
#     d'état, les espèces `sans_esprit` y échappent ;
#   · soutien de zone (Mur de vent) et buffs sur soi (Manteau de salamandre, Corps d'airain) ;
#   · une invocation MAINTENUE (Appel de l'élémentaire, `espece:elementaux`, qu'aucun sort
#     n'invoque) — calibrée par les fonctions de `gen_sorts_invocation_maintenue` (puissance,
#     entretien), jamais recopiées ; son lancement = PART_LANCEMENT × la médiane des invocations
#     À DURÉE de même niveau (l'Élémentaire n'en a aucune : relue sur les autres écoles).
#   · PAS de vol : l'Élémentaire n'a pas de sort de vol (décision de l'Auteur, gen_sorts_vol).
#
# Règle de contenu (telluris-magie) : un composant consommé ET un catalyseur, le catalyseur plus
# faible ; catalyseur placé AVANT le consommé. Composants = ceux que l'école emploie déjà.
#
# Chaque sort sort avec son GRIMOIRE UNIQUE et sa RECETTE de scriptorium (`utils/grimoires.py`).
#
# IDEMPOTENT : un doc déjà en base (ou dans un autre import) à l'identique n'est pas réémis ; un
# `_id` pris par un doc différent fait REFUSER tout le lot (l'import est un PUT complet).
#
# Usage : python dev/gen_sorts_elementaires.py [--dump chemin] [--sortie chemin]
# Sortie : jsons/sorts_elementaires_a_importer.json (📥 Importer depuis /admin)

import argparse
import glob
import json
import os
import statistics
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "dev"))
DOSSIER_JSONS = os.path.join(RACINE, "jsons")
SORTIE = os.path.join(DOSSIER_JSONS, "sorts_elementaires_a_importer.json")

import gen_sorts_invocation_maintenue as inv_maint  # noqa: E402
from utils import grimoires  # noqa: E402
from utils.sorts import FAMILLE_ENVOUTEMENT  # noqa: E402

ECOLE = "Élémentaire"

# Composants — tous déjà employés par des sorts élémentaires en base (vérifié au lancement).
CRISTAL = "item:Cristal_canalisation"
PIERRE = "item:Pierre_a_aiguiser"
BOUGIE = "item:Bougie"
SOUFRE = "item:Soufre"
POUDRE = "item:poudre_alchimique"
SEL = "item:Sel_gemme"
EAU = "item:Eau_de_source"
PLUMES = "item:plumes"
GEMMES = "item:gemmes"

# Invocation maintenue (cf. en-tête).
INVOCATION_ESPECE = "espece:elementaux"
INVOCATION_NIVEAU = 3


def _sort(slug, nom, icon, animation, niveau, cout_pm, cible, portee, effets, catalyseur, consomme,
		  description, **champs) -> dict:
	"""Doc `sort:*` de l'école. `catalyseur` / `consomme` = (item, bonus) ; catalyseur EN TÊTE."""
	doc = {
		"_id": "sort:" + slug,
		"type": "sort",
		"nom": nom,
		"icon": icon,
		"animation": animation,
		"description": description,
		"magie": ECOLE,
		"niveau": niveau,
		"cout_pm": cout_pm,
		"cible": cible,
		"portee": portee,
	}
	if cible == "ennemi":
		doc["jet"] = "magique"
	doc.update(champs)
	doc["effets"] = effets
	doc["composants"] = [
		{"item": catalyseur[0], "consomme": False, "bonus": catalyseur[1]},
		{"item": consomme[0], "consomme": True, "bonus": consomme[1]},
	]
	return doc


def _cercle(rayon):
	return {"forme": "cercle", "origine": "cible", "rayon": rayon}


def _cone(longueur):
	return {"forme": "cone", "origine": "lanceur", "orientation": "cible", "longueur": longueur,
			"decalage": 1, "angle": 90}


SORTS = [
	# ── Niveau 1 ────────────────────────────────────────────────────────────────────────
	_sort("bourrasque_d_eole", "Bourrasque d'Éole", "🌬️", "animation:capa_vent", 1, 14, "ennemi", 3,
		  {"degats": "1D6", "abattre": 1, "buffs": {"Ag": -5}, "duree": 1},
		  (CRISTAL, {"degats": "1"}), (PLUMES, {"degats": "1D4"}),
		  "Les marins disent qu'Éole garde les vents dans une outre et qu'il suffit d'en "
		  "dénouer le cordon. Le mage en lâche une bouffée devant lui : ce qui vole est plaqué "
		  "au sol, ce qui marche titube.",
		  zone=_cone(3)),
	# ── Niveau 2 ────────────────────────────────────────────────────────────────────────
	_sort("pierres_acerees", "Pierres acérées", "🪨", "animation:capa_roc", 2, 12, "ennemi", 6,
		  {"degats": "1D6", "buffs": {"V": -1}, "duree": 1},
		  (PIERRE, {"degats": "1"}), (SEL, {"degats": "1D4"}),
		  "Le sol se hérisse de pointes de roche autour de la cible. Elles restent dressées tant "
		  "que le mage les tient, et chaque pas sur elles coûte du sang.",
		  zone={"forme": "carre", "origine": "cible", "rayon": 1}, maintien=3),
	# ── Niveau 3 ────────────────────────────────────────────────────────────────────────
	_sort("souffle_de_boree", "Souffle de Borée", "❄️", "animation:capa_givre", 3, 26, "ennemi", 3,
		  {"degats": "2D6+{Int/10}", "buffs": {"Ag": -10}, "duree": 2},
		  (CRISTAL, {"degats": "1"}), (POUDRE, {"degats": "1D6"}),
		  "Le vent du nord, celui que les Grecs nommaient Borée, descend des montagnes avec le "
		  "givre dans la barbe. Le mage souffle comme lui : devant sa bouche, tout se raidit de "
		  "froid.",
		  zone=_cone(3)),
	_sort("mur_de_vent", "Mur de vent", "🌀", "animation:capa_vent", 3, 24, "allie", 5,
		  {"esquive": 15, "duree": "2+{Int/20}"},
		  (CRISTAL, {"esquive": 5}), (PLUMES, {"duree": 2}),
		  "Une muraille d'air qui tourne sur elle-même enveloppe les compagnons. Les traits s'y "
		  "perdent, les lames y dévient, et l'on y voit à peine ceux qu'elle protège.",
		  zone=_cercle(1)),
	# `sort:appel_de_l_elementaire` (niveau 3) : construit par `sort_invocation`, cf. plus bas.
	# ── Niveau 4 ────────────────────────────────────────────────────────────────────────
	_sort("foudre_de_perkunas", "Foudre de Perkūnas", "⚡", "animation:capa_foudre", 4, 22, "ennemi", 8,
		  {"degats": "2D8+{Int/8}"},
		  (CRISTAL, {"degats": "1"}), (POUDRE, {"degats": "1D6"}),
		  "Dans les campagnes de Riga, on dit que le tonnerre est la hache de Perkūnas qui "
		  "frappe les chênes et ce qui rôde dessous. Le mage tend le bras vers le ciel, et le "
		  "ciel répond.",
		  ),
	_sort("tempete_de_grele", "Tempête de grêle", "🧊", "animation:capa_givre", 4, 24, "ennemi", 7,
		  {"degats": "2D6+{Int/8}", "buffs": {"Ag": -5}, "duree": 1},
		  (CRISTAL, {"degats": "1"}), (POUDRE, {"degats": "1D6"}),
		  "Un nuage noir se forme au-dessus de la cible et crève d'un coup : une grêle grosse "
		  "comme le poing martèle tout ce qui se tient dessous.",
		  zone=_cercle(2)),
	_sort("manteau_de_salamandre", "Manteau de salamandre", "🔥", "animation:capa_manteau_feu", 4, 26, "soi", 0,
		  {"buffs": {"R": "{Int/6}"}, "esquive": 5, "duree": "2+{Int/20}"},
		  (BOUGIE, {"buffs": {"R": 5}}), (SOUFRE, {"duree": 2}),
		  "Les alchimistes prêtent à la salamandre le don de vivre dans le feu sans s'y "
		  "consumer. Le mage s'en drape : une flamme sans chaleur court sur sa peau, durcit les "
		  "coups qui la touchent et brouille son contour.",
		  ),
	# ── Niveau 5 ────────────────────────────────────────────────────────────────────────
	_sort("bourbier", "Bourbier", "🟫", "animation:capa_eau", 5, 28, "ennemi", 6,
		  {"degats": "1D6", "buffs": {"V": -2, "Ag": -10}, "duree": 1},
		  (PIERRE, {"degats": "1"}), (EAU, {"degats": "1D6"}),
		  "La roche se change en boue sous les pieds de l'ennemi. Tant que le mage tient le "
		  "sort, le sol aspire les bottes, avale les sabots et ne rend rien de ce qu'il a pris.",
		  zone=_cercle(2), incantation=2, maintien=4),
	_sort("lance_de_skadi", "Lance de Skaði", "🏹", "animation:capa_givre", 5, 28, "ennemi", 8,
		  {"degats": "3D8+{Int/12}", "buffs": {"Ag": -10}, "duree": 2},
		  (CRISTAL, {"degats": "1"}), (POUDRE, {"degats": "1D6"}),
		  "Les skaldes de Reykjavik chantent Skaði, chasseresse des montagnes, qui chausse ses "
		  "patins de neige et ne manque jamais sa proie. Un rayon de froid blanc part de la main "
		  "du mage, et la cible se fige à demi.",
		  ),
	_sort("etreinte_de_la_roche", "Étreinte de la roche", "🗿", "animation:capa_roc", 5, 36, "ennemi", 5,
		  {"petrification": 1, "duree": 2},
		  (PIERRE, {"buffs": {"Ag": -5}}), (SEL, {"duree": 1}),
		  "La pierre monte des pieds aux genoux, puis aux hanches. Ce n'est pas une illusion : "
		  "la chair durcit pour de bon, et la cible ne peut plus que frapper ce qui vient à elle "
		  "en attendant que la roche la relâche.",
		  famille=FAMILLE_ENVOUTEMENT),
	# ── Niveau 6 ────────────────────────────────────────────────────────────────────────
	_sort("vague_d_aegir", "Vague d'Ægir", "🌊", "animation:capa_eau", 6, 36, "ennemi", 5,
		  {"degats": "2D8+{Int/10}", "buffs": {"Ag": -10}, "duree": 1},
		  (CRISTAL, {"degats": "1"}), (EAU, {"degats": "1D6"}),
		  "Ægir, disent les gens d'Akureyri, brasse la mer dans un chaudron grand comme une baie. "
		  "Le mage en renverse une louche : un mur d'eau déferle devant lui et renverse tout ce "
		  "qu'il trouve.",
		  zone={"forme": "rectangle", "origine": "lanceur", "orientation": "cible", "longueur": 5,
				"largeur": 3, "decalage": 1}),
	_sort("corps_d_airain_de_talos", "Corps d'airain de Talos", "🛡️", "animation:capa_bouclier", 6, 34, "soi", 0,
		  {"buffs": {"R": "{Int/4}", "V": -1}, "duree": "2+{Int/20}"},
		  (PIERRE, {"buffs": {"R": 5}}), (SEL, {"duree": 2}),
		  "On raconte qu'un géant de bronze faisait trois fois par jour le tour de la Crète, et "
		  "que rien ne l'entamait hors une veine à sa cheville. La peau du mage prend la couleur "
		  "de l'airain : il ralentit, mais les coups sonnent creux sur lui.",
		  ),
	# ── Niveau 7 ────────────────────────────────────────────────────────────────────────
	_sort("tourbillon_de_charybde", "Tourbillon de Charybde", "🌀", "animation:capa_eau", 7, 40, "ennemi", 6,
		  {"degats": "2D6+{Int/10}", "buffs": {"V": -2}, "duree": 1},
		  (CRISTAL, {"degats": "2"}), (EAU, {"degats": "1D6"}),
		  "Plus d'un Charybde hante les côtes, et les marins savent qu'on ne sort pas d'un de "
		  "leurs remous. Le mage en ouvre un sur la terre ferme : il tourne tant qu'il le "
		  "nourrit, et broie ce qui s'y laisse prendre.",
		  zone=_cercle(2), incantation=2, maintien=5),
	_sort("haleine_de_typhon", "Haleine de Typhon", "☁️", "animation:capa_poison", 7, 38, "ennemi", 4,
		  {"degats": "2D8+{Int/10}", "regen_pv": -3, "duree": 3},
		  (CRISTAL, {"degats": "2"}), (SOUFRE, {"degats": "1D6"}),
		  "Les vieux récits grecs prêtent à Typhon cent têtes de serpent et une haleine qui "
		  "noircit l'air. Le mage exhale une nuée jaune et lourde : elle brûle la gorge et ronge "
		  "encore longtemps ceux qui l'ont respirée.",
		  zone=_cone(4)),
	_sort("sphere_de_glace", "Sphère de glace", "🔵", "animation:capa_givre", 7, 38, "ennemi", 8,
		  {"degats": "3D10+{Int/8}", "buffs": {"Ag": -10}, "duree": 2},
		  (CRISTAL, {"degats": "2"}), (POUDRE, {"degats": "1D8"}),
		  "Une bille de froid pur, pas plus grosse qu'une prune, file vers la cible et s'y "
		  "brise. Le gel prend aussitôt la chair et les jointures.",
		  ),
	# ── Niveau 8 ────────────────────────────────────────────────────────────────────────
	_sort("ebranleur_des_terres", "Ébranleur des terres", "🌋", "animation:capa_roc", 8, 55, "ennemi", 8,
		  {"degats": "2D8+{Int/10}", "abattre": 1, "buffs": {"Ag": -10}, "duree": 1},
		  (PIERRE, {"degats": "3"}), (GEMMES, {"degats": "2D6"}),
		  "À Atlantis on donne à Poséidon un nom de plus : l'Ébranleur. Trois respirations "
		  "durant le mage frappe le sol, puis la terre se soulève ; rien ne tient debout, pas "
		  "même ce qui volait au-dessus.",
		  zone=_cercle(3), incantation=3),
	# ── Niveau 9 ────────────────────────────────────────────────────────────────────────
	_sort("fimbulvetr", "Fimbulvetr", "🌨️", "animation:capa_givre", 9, 72, "ennemi", 8,
		  {"degats": "4D8+{Int/8}", "buffs": {"Ag": -15}, "duree": 3},
		  (CRISTAL, {"degats": "1D6"}), (GEMMES, {"degats": "2D6"}),
		  "Les skaldes parlent d'un hiver de trois ans sans été, qui annoncerait la fin des "
		  "dieux. Le mage en appelle une seule nuit : le ciel blanchit, et le froid tombe sur "
		  "tout ce qui se trouve là.",
		  zone=_cercle(3), incantation=3),
	_sort("vajra_d_indra", "Vajra d'Indra", "🌩️", "animation:capa_foudre", 9, 60, "ennemi", 8,
		  {"degats": "5D10+{Int/7}"},
		  (CRISTAL, {"degats": "4"}), (POUDRE, {"degats": "2D6"}),
		  "Au-delà de l'Indus, on dit qu'Indra fendit d'un coup de foudre le serpent Vritra, qui "
		  "retenait les eaux du monde. Le mage forge l'éclair trois respirations durant, puis le "
		  "lâche sur un seul ennemi.",
		  incantation=3),
	_sort("cyclone_de_fujin", "Cyclone de Fūjin", "🌪️", "animation:capa_vent", 9, 48, "ennemi", 8,
		  {"degats": "3D8+{Int/10}", "abattre": 1, "duree": 1},
		  (CRISTAL, {"degats": "3"}), (PLUMES, {"degats": "2D6"}),
		  "Fūjin, le dieu des vents des îles du Levant, porte sur ses épaules un sac d'où sortent "
		  "les tempêtes. Le mage en ouvre la gueule : une colonne d'air file en ligne droite, "
		  "traverse les murs et jette au sol tout ce qui vole.",
		  zone={"forme": "ligne", "longueur": 8, "perce": True}),
	# ── Niveau 10 ───────────────────────────────────────────────────────────────────────
	_sort("souffle_de_pele", "Souffle de Pélé", "🌋", "animation:capa_explosion_feu", 10, 90, "ennemi", 6,
		  {"degats": "4D10+{Int/6}", "regen_pv": -5, "duree": 2},
		  (CRISTAL, {"degats": "3"}), (SOUFRE, {"degats": "2D6"}),
		  "Les navigateurs du grand océan parlent de Pélé, dont la colère fait sortir le feu de "
		  "la mer. Le mage ouvre la terre trois respirations durant : la lave monte, s'étale, et "
		  "reste là tant qu'il la nourrit.",
		  zone=_cercle(2), incantation=3, maintien=8),
]

INVOCATION_TEXTE = (
	"appel_de_l_elementaire", "Appel de l'élémentaire", "🌀",
	"Le mage trace dans l'air le signe d'un élément, et l'élément répond : une forme de roche, "
	"de flamme, d'eau ou de vent se lève à ses côtés. Elle reste tant qu'il la tient de sa "
	"volonté, et pas une seconde de plus.")


def sort_invocation(base: dict) -> tuple:
	"""`(doc, ligne, erreurs)` : l'invocation maintenue, calibrée sur le dump."""
	slug, nom, icon, description = INVOCATION_TEXTE
	erreurs = []
	espece = base.get(INVOCATION_ESPECE)
	if not espece or espece.get("type") != "espece":
		return None, "", [f"sort:{slug} : {INVOCATION_ESPECE} absent du bestiaire"]
	for d in base.values():
		if (d.get("type") == "sort" and d["_id"] != "sort:" + slug
				and (d.get("invocation") or {}).get("espece") == INVOCATION_ESPECE):
			erreurs.append(f"sort:{slug} : {INVOCATION_ESPECE} est déjà invoquée par {d['_id']}")
	a_duree = [int(d.get("cout_pm") or 0) for d in base.values()
			   if d.get("type") == "sort" and d.get("invocation") and not d.get("maintien")
			   and d.get("niveau") == INVOCATION_NIVEAU]
	if not a_duree:
		return None, "", erreurs + [f"sort:{slug} : aucune invocation à durée de niveau {INVOCATION_NIVEAU}"]
	p = inv_maint.puissance(espece, None, 1)
	maintien = inv_maint.entretien(p, ECOLE)
	cout_pm = round(statistics.median(a_duree) * inv_maint.PART_LANCEMENT)
	doc = {
		"_id": "sort:" + slug,
		"type": "sort",
		"nom": nom,
		"icon": icon,
		"animation": "animation:capa_roc",
		"description": description,
		"magie": ECOLE,
		"famille": inv_maint.FAMILLE_INVOCATION,
		"niveau": INVOCATION_NIVEAU,
		"cout_pm": cout_pm,
		"maintien": maintien,
		"cible": "soi",
		"portee": 0,
		"effets": {},
		"invocation": {"espece": INVOCATION_ESPECE, "nombre": 1, "duree": inv_maint.DUREE},
		"composants": [
			{"item": CRISTAL, "consomme": False, "bonus": {"maintien_reduction": 1}},
			{"item": POUDRE, "consomme": True, "bonus": {"maintien_reduction": 2}},
		],
	}
	ligne = (f"sort:{slug:34} niv {INVOCATION_NIVEAU}  1× {espece.get('nom')} (médian)  P {p:5.0f}  "
			 f"lance {cout_pm} PM (médiane des invocations à durée {statistics.median(a_duree)})  "
			 f"entretien {maintien} PM/round")
	return doc, ligne, erreurs


def tous_les_sorts(base: dict) -> tuple:
	"""`(sorts, lignes, erreurs)` : les 20 sorts de la table + l'invocation, triés par niveau."""
	inv, ligne, erreurs = sort_invocation(base)
	sorts = list(SORTS) + ([inv] if inv else [])
	sorts.sort(key=lambda d: (d["niveau"], d["_id"]))
	lignes = [ligne] if ligne else []
	return sorts, lignes, erreurs


def dernier_dump() -> str:
	dumps = sorted(glob.glob(os.path.join(DOSSIER_JSONS, "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("Aucun telluris-dump-*.json dans jsons/ — passez --dump.")
	return dumps[-1]


def docs_des_autres_imports() -> dict:
	"""Docs des `jsons/*_a_importer.json`, par `_id` — HORS la sortie de ce script."""
	out = {}
	for chemin in sorted(glob.glob(os.path.join(DOSSIER_JSONS, "*_a_importer.json"))):
		if os.path.basename(chemin) == os.path.basename(SORTIE):
			continue
		try:
			contenu = json.load(open(chemin, encoding="utf-8"))
		except (json.JSONDecodeError, OSError):
			continue
		for doc in (contenu if isinstance(contenu, list) else [contenu]):
			if isinstance(doc, dict) and doc.get("_id"):
				out.setdefault(doc["_id"], doc)
	return out


def deja_importe(genere: dict, existant: dict) -> bool:
	"""Chaque champ produit se retrouve à l'identique (la base peut ENRICHIR un doc importé)."""
	return all((existant or {}).get(k) == v for k, v in (genere or {}).items())


def controles(base: dict, sorts: list) -> list:
	"""Gardes de contenu relues dans le dump : école pratiquée, composants déjà employés."""
	erreurs = []
	ecoles = {v.get("magie") for v in (base.get("rules:vocations") or {}).get("value") or []}
	if ECOLE not in ecoles:
		erreurs.append(f"école « {ECOLE} » pratiquée par aucune vocation")
	employes = {c.get("item") for d in base.values() if d.get("type") == "sort" and d.get("magie") == ECOLE
				for c in d.get("composants") or []}
	for s in sorts:
		for c in s["composants"]:
			if c["item"] not in base:
				erreurs.append(f"{s['_id']} : {c['item']} absent du dump")
			elif c["item"] not in employes:
				erreurs.append(f"{s['_id']} : {c['item']} n'est le composant d'aucun sort {ECOLE}")
	return erreurs


def construire(base: dict, autres: dict | None = None) -> tuple:
	"""`(docs, lignes, erreurs)` : sorts neufs puis leurs grimoires + recettes."""
	autres = autres or {}
	sorts, lignes, erreurs = tous_les_sorts(base)
	erreurs += controles(base, sorts)
	neufs = []
	for doc in sorts:
		for source, existants in (("base", base), ("import", autres)):
			existant = existants.get(doc["_id"])
			if existant is None:
				continue
			if not deja_importe(doc, existant):
				erreurs.append(f"{doc['_id']} : `_id` déjà pris ({source}) par un doc différent")
			break
		else:
			neufs.append(doc)
	grim_docs, grim_lignes, grim_erreurs = grimoires.grimoires_manquants(base, neufs)
	nos_slugs = {d["_id"][len("sort:"):] for d in sorts}
	# Seulement les grimoires de NOS sorts : `grimoires_manquants` rend aussi ceux de tout
	# autre sort orphelin de la base.
	grim_docs = [d for d in grim_docs if d["_id"].split(":", 1)[1][len("grimoire_"):] in nos_slugs]
	erreurs += [e for e in grim_erreurs if any(f"grimoire_{s}" in e for s in nos_slugs)
				or "aucune recette" in e]
	for doc in grim_docs:
		existant = autres.get(doc["_id"])
		if existant is not None and not deja_importe(doc, existant):
			erreurs.append(f"{doc['_id']} : `_id` déjà pris (import) par un doc différent")
	lignes += [l for l in grim_lignes if any(f"grimoire_{s} " in l for s in nos_slugs)]
	return neufs + grim_docs, lignes, erreurs


def repartition(base: dict, sorts: list) -> dict:
	"""Nombre de sorts de l'école par niveau, base + sorts générés (sans doublon d'`_id`)."""
	ids = {d["_id"]: d["niveau"] for d in base.values() if d.get("type") == "sort" and d.get("magie") == ECOLE}
	ids.update({d["_id"]: d["niveau"] for d in sorts})
	out = {}
	for n in ids.values():
		out[n] = out.get(n, 0) + 1
	return dict(sorted(out.items()))


def _affiche(chemin) -> str:
	try:
		return os.path.relpath(chemin, RACINE)
	except ValueError:
		return os.path.abspath(chemin)


def main(argv=None) -> int:
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	ap.add_argument("--dump", default=None)
	ap.add_argument("--sortie", default=SORTIE)
	args = ap.parse_args(argv)
	chemin = args.dump or dernier_dump()
	base = {d["_id"]: d for d in json.load(open(chemin, encoding="utf-8"))["docs"]
			if isinstance(d, dict) and d.get("_id")}
	docs, lignes, erreurs = construire(base, docs_des_autres_imports())
	print(f"Dump lu : {_affiche(chemin)}")
	for ligne in lignes:
		print("   " + ligne)
	sorts_gen = [d for d in docs if d["type"] == "sort"]
	print("Médiane des PM par niveau (toutes écoles) / sorts générés :")
	for n in range(11):
		pm = [d["cout_pm"] for d in base.values() if d.get("type") == "sort" and d.get("niveau") == n
			  and isinstance(d.get("cout_pm"), int)]
		ici = [f"{d['nom']} {d['cout_pm']}" for d in sorts_gen if d["niveau"] == n]
		print(f"   niv {n:2}  médiane {statistics.median(pm) if pm else '-':>5}  " + " · ".join(ici))
	print("Répartition de l'école après import :", repartition(base, sorts_gen))
	if erreurs:
		print(f"REFUS — {len(erreurs)} erreur(s), rien n'est écrit :")
		for e in erreurs:
			print("  · " + e)
		return 1
	with open(args.sortie, "w", encoding="utf-8", newline="\n") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print(f"{len(docs)} doc(s) écrits dans {_affiche(args.sortie)} — "
		  f"{len(sorts_gen)} sort(s), "
		  f"{sum(1 for d in docs if d['type'] == 'item')} grimoire(s), "
		  f"{sum(1 for d in docs if d['type'] == 'recette')} recette(s).")
	return 0


if __name__ == "__main__":
	sys.exit(main())
