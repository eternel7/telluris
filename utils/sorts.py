# utils/sorts.py
# Sorts (magie) : un doc CouchDB `sort:*` porte une vocation, un niveau, un coût en PM
# et des `effets` au format des consommables ({pv, pm, regen_pv, regen_pm, buffs, duree})
# étendu d'une clé `degats` (notation dés, ex. "2D6"). Deux modes d'utilisation :
# sans composant (PM seuls, effet de base) ou avec composant(s) — chaque entrée de
# `composants` [{item, consomme, bonus}] ajoute son `bonus` (même schéma qu'`effets`)
# aux effets de base. Composant `consomme:true` = retiré du sac (gros bonus, PLUS un
# pourcentage du sort lui-même : cf. `renfort_effets`) ;
# `consomme:false` = catalyseur, il suffit de le porter (sac ou équipé, bonus moindre).
#
# Apprentissage : le personnage stocke `sorts_connus` (liste d'ids). Un sort de niveau n
# est achetable en points de caractéristique — coût (n+1) × SORT_COUT_COEFF — dès que
# vocations_niveaux[vocation] ≥ n ET qu'un grimoire l'enseignant (item sous_categorie
# "grimoire", champ `sorts` contenant l'id) est porté. Le grimoire n'est PAS consommé.
# Un sort d'une FAMILLE exclue par la vocation (cf. `familles_exclues`) reste inapprenable
# quel que soit le reste — c'est ce qui laisse le répurgateur pratiquer la Démonologie
# sans ses invocations.
#
# Invocations : un sort peut porter un bloc `invocation` (cf. `invocation_de`) À LA PLACE de
# ses `effets`. Il fait apparaître N créatures ALLIÉES sur la grille de combat pour quelques
# tours ; tout ce qui les anime vit dans utils/combat.py (placement, tour d'IA, dissipation),
# ce module ne fait que normaliser et borner la donnée. ⚠️ EXCLUSIF : la branche `sort` de
# `resolve_action` traite l'invocation AVANT la cible et n'applique alors AUCUN `effets` —
# écrire les deux sur un même doc laisserait les seconds silencieusement inertes.
#
# Logique pure (get_doc/find_docs/resolve_ref injectés), ne sauvegarde jamais — les
# endpoints persistent. Comme pour les consommables : pv/pm/degats = instantanés (seuls
# applicables en combat) ; buffs/regen_* + duree = effet actif empilé sur
# character["effets_actifs"] (tour monde uniquement) ; jamais de buff sur V.

import re

from models import character_stats
from utils.characters import item_ref_id
from utils.consommables import _as_int, _as_signed_int, poser_effet
from utils.zones_effet import normaliser_zone
from utils import murs

# Jet de toucher d'un effet offensif, porté par la DONNÉE. SOURCE UNIQUE, partagée avec
# les compétences (utils/competences.py l'importe) — les deux familles se résolvent par
# le même contrat, il ne doit pas exister deux listes qui divergent.
#   `magique` → seuil `_magic_hit_threshold` contre la pm_def, PA NON soustraits ;
#   `cc`/`cd` → seuil `_hit_threshold` contre l'Ag (+ esquive), PA soustraits.
# ⚠️ Le défaut DIFFÈRE entre les deux familles, et c'est voulu : une compétence est
# martiale par défaut (`cc`), un sort est magique par défaut (`magique`) — sans quoi les
# sorts déjà en base changeraient de mode de résolution du jour au lendemain.
JETS = ("cc", "cd", "magique")
JET_SORT_DEFAUT = "magique"

# Cibles possibles d'un sort ou d'une compétence. SOURCE UNIQUE, partagée elle aussi.
#   `soi`    → le lanceur ;
#   `ennemi` → un monstre, jet de toucher (cf. JETS) ;
#   `allie`  → un COMPAGNON ou une MONTURE du groupe, SANS jet (un allié ne se défend
#              pas). Combat uniquement : l'exploration ne sait pas encore désigner un
#              porteur comme cible, cf. `sort_utilisable_exploration`.
CIBLES = ("soi", "ennemi", "allie")
CIBLE_DEFAUT = "soi"

# ── Familles (types) de sorts et de compétences ──────────────────────────────────
# `famille` est une ÉTIQUETTE LIBRE portée par la DONNÉE (doc `sort:*` ou `competence:*`)
# qui classe une capacité par TYPE — et non par école : « invocation » existe en
# Démonologie comme en Nécromancie. Elle ne sert qu'à une chose : permettre à une vocation
# d'EXCLURE tout un type de son apprentissage (`familles_exclues` de son entrée dans
# rules:vocations), sans scinder une école ni énumérer les sorts un par un.
#
# ⚠️ Champ absent ⇒ famille vide ⇒ JAMAIS exclue : un doc déjà en base garde exactement le
# comportement d'avant (aucune migration), et une vocation sans `familles_exclues` non plus.
# SOURCE UNIQUE, partagée avec les compétences (utils/competences.py l'importe) : les deux
# familles se filtrent par le même contrat, il ne doit pas exister deux règles qui divergent.
FAMILLE_INVOCATION = "invocation"

# Bornes du bloc `invocation` (cf. `invocation_de`). Une durée absente vaut
# INVOCATION_DUREE_DEFAUT tours — jamais « illimitée » : une créature qui ne se dissipe
# jamais resterait sur la carte tout le combat pour le prix d'une action.
INVOCATION_DUREE_DEFAUT = 5
INVOCATION_NOMBRE_MAX = 4

# ── Les trois notions du temps magique ───────────────────────────────────────────
# Un sort porte TROIS contraintes distinctes, volontairement séparées pour qu'elles se
# combinent librement (un Météore est long à lancer mais ne s'entretient pas ; un Mur de
# feu part vite et coûte chaque round) :
#   `incantation` → PA de LANCEMENT : le temps nécessaire pour déclencher le sort ;
#   `cout_pm`     → PM de LANCEMENT : l'énergie nécessaire pour le créer ;
#   `maintien`    → PM de MAINTIEN  : l'énergie consommée chaque round pour le garder actif.
#
# ⚠️ Défauts NEUTRES (`incantation` 1, `maintien` 0) : un doc `sort:*` déjà en base se
# comporte exactement comme avant — aucune migration (CLAUDE.md §4).
# ⚠️ COMBAT SEULEMENT pour les deux champs neufs : il n'y a pas de round en exploration,
# donc rien à quoi rattacher un PA reporté ou un prélèvement par tour (cf.
# `sort_utilisable_exploration`). Même arbitrage que l'invocation, et pour la même raison.
INCANTATION_PA_DEFAUT = 1
INCANTATION_PA_MAX = 12
MAINTIEN_PM_MAX = 20

# ÉTATS MENTAUX — famille OUVERTE de clés 0/1 de `_bonus_dict`, parts à durée posées sur un
# monstre touché (combat § états mentaux). Les uns GOUVERNENT son tour (`ETATS_TOUR`, dans
# l'ordre de PRIORITÉ quand plusieurs vivent à la fois : endormi, il ne fait rien d'autre),
# les autres le MODIFIENT (silence : aucune capacité ; mirage : ses coups frappent un double ;
# oubli : il perd sa cible et marche sur le joueur le plus lointain).
# Un état neuf s'ajoute ici, puis se lit dans `combat._jouer_tour_monstre` (tour) ou à son
# site (modificateur), et son libellé dans `capacites_texte.js` / `combat_telluris.html`.
ETATS_TOUR = ("sommeil", "charme", "petrification", "envoutement", "confusion", "attirance",
			  "deroute")
ETATS_MODIFICATEURS = ("silence", "mirage", "oubli")
ETATS_MENTAUX = ETATS_TOUR + ETATS_MODIFICATEURS
# Clés entières sans règle de fusion propre : base + bonus des composants (`fusionner_effets`).
EFFETS_SIMPLES = ("provocation_resistible", "provocation_malus", "lutte", "echo",
				  "mur_pv", "mur_duree")
# Rompus au premier dégât encaissé (`combat._rompre_fascination`).
ETATS_ROMPUS_AU_DEGAT = ("sommeil", "charme")
# Famille de contenu (`famille`, cf. `apprentissage_exclu`) des sorts et compétences d'état.
FAMILLE_ENVOUTEMENT = "envoutement"
# Tag d'ESPÈCE qui immunise contre les trois (golems, vases, morts sans conscience).
TAG_SANS_ESPRIT = "sans_esprit"

# Bornes des clés d'effet neuves (cf. `_bonus_dict`). Un drain ne rend jamais plus que les
# dégâts infligés, un saut ne franchit pas la moitié d'une carte.
DRAIN_PCT_MAX = 100
LIEN_VIE_PCT_MAX = 100
SAUT_DISTANCE_MAX = 8
# Part des PV RENDUS aux autres qui revient au lanceur (`partage_soin`) — même borne que le
# drain : on ne reçoit jamais plus que ce qu'on a donné.
PARTAGE_SOIN_PCT_MAX = 100


# ── Formules à caractéristiques ──────────────────────────────────────────────────
# Un effet peut lire une caractéristique du LANCEUR : `"degats": "1D{Int/5}"`,
# `"soin": "1D6+{Vol/10}"`, `"duree": "1+{Vol/20}"`, `"buffs": {"R": "{Vol/5}"}`,
# `"portee": "3+{Int/20}"`. Jeton `{Car}` ou `{Car/n}` = division ENTIÈRE de la caract
# EFFECTIVE (buffs compris) au moment où la capacité PART.
#
# ⚠️ Un seul point de résolution, `resoudre_effets`, appelé au LANCEMENT (combat :
# `resolve_action` ; exploration : `lancer_sort`/`utiliser_competence` ; simulateur). En
# aval tout est redevenu entier/notation simple : aucun chokepoint d'application n'a
# changé. Un doc sans `{` ressort IDENTIQUE — aucune migration (CLAUDE.md §4).
# ⚠️ Les champs ENTIERS à formule vivent dans un sous-bloc `formules` de la vue normalisée
# (le champ entier n'en garde que les bonus constants des composants) : un `_as_int` sur la
# chaîne la ramènerait à 0 en silence. Les prédicats d'éligibilité les lisent par
# `_vue_indicative`.
CARACTS_FORMULE = ("V", "F", "R", "Ag", "Vol", "Int", "Cha", "Ch")
FORMULE_CLES_ENTIERES = ("pv", "pm", "duree", "esquive", "furtivite", "cout_pv",
						 "drain_pv", "drain_pm", "drain_max", "partage_soin",
						 "regen_pv", "regen_pm", "saut")
# Part du LIEN DE VIE à formule (`"lien_vie": {"part": "30+{R/3}"}`) : rangée dans
# `formules` sous cette clé, le bloc gardant sa `reduction` et une part constante à 0.
FORMULE_LIEN_VIE_PART = "lien_vie_part"
# Faces minimales d'un dé dont la taille vient d'une formule : `1D{Int/5}` à Int 4 ferait
# un D0, et `random.randint(1, 0)` lèverait.
DES_FACES_MIN = 2
_RE_JETON = re.compile(r"\{\s*([A-Za-z]+)\s*(?:/\s*(\d+)\s*)?\}")
# Caracts « indicatives » des prédicats : de quoi rendre non nul tout champ porté par une
# formule, avec le bon signe (un malus reste un malus). Jamais un vrai lancement.
_CARACTS_INDICATIVES = {c: 100 for c in CARACTS_FORMULE}


def est_formule(valeur) -> bool:
	"""La valeur est-elle une formule à caractéristiques (chaîne portant un `{`) ?"""
	return isinstance(valeur, str) and "{" in valeur


def _valeur_jeton(code: str, diviseur, caracts: dict) -> int:
	if code not in CARACTS_FORMULE:
		return 0   # jeton inconnu : neutre plutôt qu'un crash au milieu d'un combat
	try:
		val = max(0, int((caracts or {}).get(code, 0) or 0))
	except (TypeError, ValueError):
		val = 0
	return val // max(1, int(diviseur or 1))


def resoudre_notation(notation: str, caracts: dict) -> str:
	"""`"1D{Int/5}+{Vol/10}"` → `"1D8+3"` pour Int 40 / Vol 30. Un nombre placé juste après
	un `D` (la taille du dé) est planché à DES_FACES_MIN. Sans `{`, rend la notation telle
	quelle."""
	notation = str(notation or "")
	if "{" not in notation:
		return notation

	def _rempl(m):
		val = _valeur_jeton(m.group(1), m.group(2), caracts)
		if m.string[:m.start()].rstrip().upper().endswith("D"):
			val = max(DES_FACES_MIN, val)
		return str(val)

	return _RE_JETON.sub(_rempl, notation)


def evaluer_formule(texte, caracts: dict) -> int:
	"""Entier SIGNÉ d'une formule de champ entier : `"1+{Vol/20}"`, `"-{Int/10}"`. Somme
	des entiers signés une fois les jetons remplacés (même lecture que les modificateurs
	plats de `combat.roll_dice`) — aucun `eval`."""
	if isinstance(texte, (int, float)):
		return int(texte)
	resolu = resoudre_notation(str(texte or ""), caracts).replace(" ", "")
	return sum(int(n) for n in re.findall(r"[+-]?\d+", resolu))


def _fusionner_formules(a: dict, b: dict) -> dict:
	"""Deux sous-blocs `formules` réunis : même clé ⇒ formules concaténées (`+`)."""
	out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in (a or {}).items()}
	for k, v in (b or {}).items():
		if k in ("buffs", "buffs_lanceur"):
			buffs = out.setdefault(k, {})
			for c, f in (v or {}).items():
				buffs[c] = concat_degats(buffs.get(c, ""), f)
		else:
			out[k] = concat_degats(out.get(k, ""), v)
	return out


# ── Renfort des composants CONSOMMÉS ─────────────────────────────────────────────
# Dépenser un composant ajoute son `bonus` écrit ET `COMPOSANT_CONSOMME_RENFORT_PCT` % des
# effets de BASE du sort : le gain suit donc le niveau et les caracts du lanceur. Jamais le
# bonus d'un autre composant, ni ce qui changerait la nature du sort (saut, vol, lien de
# vie, drain, partage, états, nombre de créatures), ni son coût en PV.
RENFORT_CLES_ENTIERES = ("pv", "pm", "duree", "esquive", "furtivite", "regen_pv", "regen_pm")
RENFORT_NOTATIONS = ("degats", "degats_pm", "soin")
# PM d'entretien retirés en plus par round (plancher 1 PM, cf. `doc_effectif`).
RENFORT_MAINTIEN = 1


def _part_entiere(valeur: int, pct: float) -> int:
	"""`pct` % d'un entier SIGNÉ, arrondi au plus proche, au moins 1 en valeur absolue."""
	valeur = int(valeur or 0)
	if not valeur or pct <= 0:
		return 0
	part = max(1, int(abs(valeur) * pct / 100 + 0.5))
	return part if valeur > 0 else -part


def _part_notation(notation: str, pct: float) -> str:
	"""`pct` % d'une notation RÉSOLUE, en moyenne : dés entiers gardés, reste en bonus plat
	(« 5D10+8 » à 75 % → « 3D10+10 »). Au moins 1."""
	notation = str(notation or "").upper().replace(" ", "")
	if not notation or pct <= 0:
		return ""
	des, plat = [], 0.0
	for signe, n, faces in re.findall(r"([+-]?)(\d*)D(\d+)", notation):
		part = int(n or "1") * pct / 100
		entier = 0 if signe == "-" else int(part)
		if entier:
			des.append(f"{entier}D{faces}")
		plat += (part - entier) * (int(faces) + 1) / 2 * (-1 if signe == "-" else 1)
	for mod in re.findall(r"[+-]?\d+", re.sub(r"[+-]?\d*D\d+", "", notation)):
		plat += int(mod) * pct / 100
	fixe = int(max(0.0, plat) + 0.5)
	if fixe or not des:
		des.append(str(max(1, fixe)))
	return "+".join(des)


def renfort_effets(base: dict, caracts: dict, pct: float) -> dict:
	"""`pct` % des effets de BASE d'un sort (vue normalisée) pour CE lanceur — bloc d'effets
	partiel, sans aucun tirage."""
	if pct <= 0:
		return {}
	soin = resoudre_notation((base or {}).get("soin") or "", caracts)
	eff = {**resoudre_effets({**(base or {}), "soin": ""}, caracts), "soin": soin}
	out = {cle: _part_notation(eff.get(cle), pct) for cle in RENFORT_NOTATIONS}
	out.update({cle: _part_entiere(eff.get(cle), pct) for cle in RENFORT_CLES_ENTIERES})
	out["buffs"] = {c: _part_entiere(v, pct) for c, v in (eff.get("buffs") or {}).items() if v}
	return out


def _renfort_doc(sort: dict, pct: float) -> dict:
	"""Part du renfort qui porte sur le DOC (cf. `doc_effectif`) : tours d'une invocation
	non maintenue, entretien d'un sort maintenu."""
	if pct <= 0:
		return {}
	if est_maintenu(sort):
		return {"maintien_reduction": RENFORT_MAINTIEN}
	if (sort or {}).get("mur"):
		return {"mur_pv_pct": int(pct)}
	inv = (sort or {}).get("invocation")
	return {"invocation_duree": _part_entiere(inv.get("duree"), pct)} if inv else {}


def resoudre_effets(effets: dict, caracts: dict, des_fn=None) -> dict:
	"""CHOKEPOINT de résolution d'un effet au LANCEMENT — copie, jamais de mutation.

	- `degats` / `degats_pm` : jetons substitués, les dés restent à tirer (par victime) ;
	- `soin` : tiré UNE fois (`des_fn`, `combat.roll_dice` par défaut) et ajouté à `pv` —
	  une zone de soin sert tous ses bénéficiaires du même jet ;
	- `formules` : chaque champ entier reçoit sa valeur, puis le sous-bloc disparaît ;
	- `amplification` (composants consommés, cf. `effets_effectifs`) : renfort ajouté, puis
	  le sous-bloc disparaît ;
	- re-clamps : champs non signés ≥ 0, pourcentages ≤ 100.
	Un effet sans formule ni soin ressort à l'identique."""
	eff = dict(effets or {})
	formules = eff.pop("formules", None) or {}
	amplification = eff.pop("amplification", None)
	soin = str(eff.get("soin") or "").strip()
	for cle in ("degats", "degats_pm"):
		if est_formule(eff.get(cle)):
			eff[cle] = resoudre_notation(eff[cle], caracts)
	if formules:
		buffs = dict(eff.get("buffs") or {})
		buffs_lanceur = dict(eff.get("buffs_lanceur") or {})
		for cle, texte in formules.items():
			if cle == "buffs":
				for c, f in (texte or {}).items():
					buffs[c] = int(buffs.get(c, 0) or 0) + evaluer_formule(f, caracts)
			elif cle == "buffs_lanceur":
				for c, f in (texte or {}).items():
					buffs_lanceur[c] = int(buffs_lanceur.get(c, 0) or 0) + evaluer_formule(f, caracts)
			elif cle in FORMULE_CLES_ENTIERES:
				eff[cle] = int(eff.get(cle, 0) or 0) + evaluer_formule(texte, caracts)
			elif cle == FORMULE_LIEN_VIE_PART:
				lien = dict(eff.get("lien_vie") or {"part": 0, "reduction": 0})
				lien["part"] = max(0, min(LIEN_VIE_PCT_MAX,
										  _as_int(lien.get("part")) + evaluer_formule(texte, caracts)))
				# Part résolue à 0 : lien INERTE, donc absent (même règle que `_lien_vie_dict`).
				eff["lien_vie"] = lien if lien["part"] > 0 else None
		eff["buffs"] = {c: v for c, v in buffs.items() if v}
		if buffs_lanceur or "buffs_lanceur" in eff:
			eff["buffs_lanceur"] = {c: v for c, v in buffs_lanceur.items() if v}
		for cle in FORMULE_CLES_ENTIERES:
			if cle in eff and cle not in ("regen_pv", "regen_pm"):
				eff[cle] = max(0, int(eff[cle] or 0))
		for cle, plafond in (("drain_pv", DRAIN_PCT_MAX), ("drain_pm", DRAIN_PCT_MAX),
							 ("partage_soin", PARTAGE_SOIN_PCT_MAX), ("saut", SAUT_DISTANCE_MAX)):
			if cle in eff:
				eff[cle] = min(plafond, eff[cle])
	if amplification:
		renfort = renfort_effets(amplification["base"], caracts, amplification["pct"])
		for cle in ("degats", "degats_pm"):
			eff[cle] = concat_degats(eff.get(cle, ""), renfort.get(cle, ""))
		soin = concat_degats(soin, renfort.get("soin", ""))
		for cle in RENFORT_CLES_ENTIERES:
			eff[cle] = int(eff.get(cle) or 0) + renfort.get(cle, 0)
		buffs = dict(eff.get("buffs") or {})
		for c, v in (renfort.get("buffs") or {}).items():
			buffs[c] = int(buffs.get(c, 0) or 0) + v
		eff["buffs"] = {c: v for c, v in buffs.items() if v}
	if soin:
		if des_fn is None:
			# Import PARESSEUX : `utils.combat` importe ce module.
			from utils.combat import roll_dice as des_fn
		eff["pv"] = _as_int(eff.get("pv")) + max(0, int(round(des_fn(resoudre_notation(soin, caracts)))))
		eff["soin"] = ""
	return eff


def cout_pv_de(effets: dict, caracts: dict) -> int:
	"""Coût en PV d'un effet NON résolu pour ce lanceur (constante + formule), sans rien
	tirer d'autre — sert la garde de l'exploration, posée AVANT les composants."""
	eff = effets or {}
	formule = (eff.get("formules") or {}).get("cout_pv")
	return max(0, _as_int(eff.get("cout_pv")) + (evaluer_formule(formule, caracts) if formule else 0))


def apercu_effets(effets: dict, caracts: dict) -> dict:
	"""Effets tels que le CLIENT doit les afficher pour CE lanceur : formules résolues,
	`soin` laissé en notation résolue (rien n'est tiré), et `formules_texte` = les
	formules d'origine (`{"degats": "1D{Int/5}", "buffs.R": "{Vol/5}"}`) pour l'étiquette
	« 1D{Int/5} → 1D8 ». Sans formule, rend les effets inchangés (copie)."""
	eff = dict(effets or {})
	brut = {k: eff[k] for k in ("degats", "degats_pm", "soin") if est_formule(eff.get(k))}
	for k, v in (eff.get("formules") or {}).items():
		if k in ("buffs", "buffs_lanceur"):
			brut.update({f"{k}.{c}": f for c, f in (v or {}).items()})
		elif k == FORMULE_LIEN_VIE_PART:
			brut["lien_vie.part"] = v
		else:
			brut[k] = v
	soin = eff.get("soin") or ""
	out = resoudre_effets({**eff, "soin": ""}, caracts)
	out["soin"] = resoudre_notation(soin, caracts)
	if brut:
		out["formules_texte"] = brut
	return out


def _vue_indicative(effets: dict) -> dict:
	"""Effets tels que les PRÉDICATS doivent les voir : une formule ou un `soin` comptent
	comme un champ non nul. Sans formule ni soin, rend `effets` lui-même."""
	eff = effets or {}
	if not eff.get("formules") and not eff.get("soin"):
		return eff
	return resoudre_effets(eff, _CARACTS_INDICATIVES, des_fn=lambda _n: 1)


def portee_effective(capacite: dict, caracts: dict | None = None) -> int:
	"""Portée d'une capacité (vue normalisée) pour CE lanceur : sa `portee_formule` résolue
	(plancher 1) si elle en porte une, sinon sa `portee`."""
	cap = capacite or {}
	formule = cap.get("portee_formule")
	if formule:
		return max(1, evaluer_formule(formule, caracts or {}))
	return _as_int(cap.get("portee"))


def _portee_de_doc(doc: dict) -> tuple:
	"""`(portee constante, formule ou "")` du champ `portee` d'un doc sort/compétence. La
	part constante (caracts à 0) sert de repli à tout lecteur qui ignorerait la formule."""
	brut = (doc or {}).get("portee")
	if est_formule(brut):
		return max(1, evaluer_formule(brut, {})), str(brut).strip()
	return _as_int(brut), ""


def _temps_de_doc(doc: dict, cle: str, plafond: int, plancher: int) -> tuple:
	"""`(valeur constante, formule ou "")` d'un champ de TEMPS (`maintien`, `incantation`)
	d'un doc sort/compétence.

	⚠️ Une formule ne change jamais la NATURE de la capacité d'un lanceur à l'autre : la
	part constante est PLANCHÉE à 1 — une capacité à `maintien` formulé reste maintenue
	(`est_maintenu`), ce qui fixe ses éligibilités sans connaître le lanceur. La valeur
	réelle vient de `resoudre_temps`, au LANCEMENT."""
	brut = (doc or {}).get(cle)
	if est_formule(brut):
		return max(1, min(plafond, evaluer_formule(brut, {}))), str(brut).strip()
	return max(plancher, min(plafond, _as_int(brut))), ""


def resoudre_temps(capacite: dict, caracts: dict, effets: dict | None = None) -> dict:
	"""Copie de la vue normalisée où `maintien` et `incantation` FORMULÉS sont résolus pour
	ce lanceur — chokepoint unique du LANCEMENT (combat, simulateur) et des payloads.

	Bornes : entretien ∈ [1, MAINTIEN_PM_MAX] (à 0 la capacité cesserait d'être maintenue),
	incantation ∈ [1, INCANTATION_PA_MAX]. La `maintien_reduction` des composants (déjà
	appliquée à la part constante par `doc_effectif`) est REJOUÉE sur la valeur résolue,
	plancher 1. Sans formule, rend une copie identique (aucune migration)."""
	cap = dict(capacite or {})
	f_maintien = cap.pop("maintien_formule", "")
	f_incantation = cap.pop("incantation_formule", "")
	if f_maintien:
		valeur = max(1, min(MAINTIEN_PM_MAX, evaluer_formule(f_maintien, caracts)))
		cap["maintien"] = max(1, valeur - _as_int((effets or {}).get("maintien_reduction")))
	if f_incantation:
		cap["incantation"] = max(INCANTATION_PA_DEFAUT,
								 min(INCANTATION_PA_MAX, evaluer_formule(f_incantation, caracts)))
	return cap


def pv_de_la_dette(cout_pm: int, pm: int, pv: int, dette: int, cout_pv: int = 0) -> int | None:
	"""PV à payer pour les PM manquants d'un SORT — 0 si la réserve suffit, None si le sort est
	impayable. DETTE DE SANG (passive de relique) : 1 PV par PM manquant, jamais le dernier PV,
	`cout_pv` propre du sort compris. Partagé combat / exploration."""
	manque = _as_int(cout_pm) - _as_int(pm)
	if manque <= 0:
		return 0
	return manque if _as_int(dette) and _as_int(pv) > manque + _as_int(cout_pv) else None


def _morsure_dict(raw) -> dict:
	"""Affaiblissement rendu au contact, `{"buffs": {caract: Δ}, "duree": n}` ; {} si inerte."""
	brut = raw if isinstance(raw, dict) else {}
	buffs = {str(k): _as_signed_int(v) for k, v in (brut.get("buffs") or {}).items() if _as_signed_int(v)}
	duree = _as_int(brut.get("duree"))
	return {"buffs": buffs, "duree": duree} if buffs and duree else {}


def _bonus_dict(raw) -> dict:
	"""Normalise un bloc d'effets/bonus : degats str, entiers ≥ 0, buffs {caract:int},
	duree ≥ 0.

	⚠️ **V est buffable, mais à SON échelle (1-10), pas à celle des autres (×10).** Elle
	en était exclue par prudence — un auteur écrivant `{V: 10}` en pensant « +1 case »
	aurait immobilisé puis catapulté sa cible. L'exclusion a été levée quand il a fallu
	entraver les jambes d'une cible (bolas) : elle ne protégeait aucun contenu (aucun doc
	du jeu n'écrivait de buff de V) et elle rendait l'entrave **impossible à exprimer**,
	alors que toute la chaîne aval la gère déjà (`_refresh_snapshot_stats` recompose
	`deplacement_base` depuis V, l'IA monstre lit `deplacement`). Ordres de grandeur :
	**−2 = un tiers du déplacement d'un humain**, −5 l'immobilise à peu près. Deux
	planchers bornent la casse : V ne descend pas sous 0 (`_refresh_snapshot_stats`) et
	`deplacement = max(1, V)` — une cible entravée avance toujours d'une case.

	Clés de combat partagées sorts/compétences :
	- `esquive`  : malus au seuil de toucher PHYSIQUE (cc/cd) des attaques subies —
	  jamais la magie (elle se résout sur pm_def, pas sur l'Ag).
	- `furtivite`: > 0 = confère l'état furtif ; la valeur s'ajoute à l'Ag dans la
	  difficulté du jet de détection des ennemis.
	- `degats_pm`: notation de dés portée aux PM de la CIBLE (et non à ses PV). Sans
	  soustraction des PA : une armure n'arrête pas une siphonie.
	- `cout_pv`  : PV dépensés par le LANCEUR au lancement. ⚠️ Ce ne sont PAS des dégâts
	  subis — ni test de concentration, ni lien de vie, ni furtivité rompue.
	- `drain_pv` / `drain_pm` : pourcentage des dégâts RÉELLEMENT infligés reversé au
	  lanceur, plafonné par `drain_max` (0 = aucun plafond) une fois par lancement.
	- `saut`     : distance max d'une téléportation (cases). Le sort vise une CASE.
	- `lien_vie` : {part, reduction} — cf. `_lien_vie_dict`.
	- `detection_pieges` / `desamorcage` : PASSIVES de compétence — bonus aux seuils de
	  `utils/pieges.py`, et droit d'agir (> 0) : repérer à l'approche, fouiller, désamorcer.
	- `ambidextre` : PASSIVE de compétence — pas de malus de précision à la seconde arme,
	  qui retrouve toute la part de F (dé et bonus).
	- `pistage` : PASSIVE de compétence — lit l'espèce et le grade des traces (utils/traces.py).
	- `riposte` : PASSIVE de compétence — une fois par round, un coup de MÊLÉE d'un monstre
	  qui le RATE lui ouvre une contre-attaque à l'arme, jet de toucher NORMAL (combat._riposter).

	⚠️ Toutes les clés neuves sont ≥ 0 par nature : le clamp d'`_as_int` reste valide, et
	un doc déjà en base les reçoit à leur valeur neutre (aucune migration, CLAUDE.md §4)."""
	raw = raw or {}
	# FORMULES À CARACTÉRISTIQUES (cf. `resoudre_effets`) : un champ entier écrit
	# `"1+{Vol/20}"` est rangé dans `formules` — `_as_int` le ramènerait à 0 en silence.
	formules = {k: str(raw[k]).strip() for k in FORMULE_CLES_ENTIERES if est_formule(raw.get(k))}
	# LIEN DE VIE à part formulée : le bloc est GARDÉ (part 0 + réduction) — `_lien_vie_dict`
	# l'effacerait (part nulle ⇒ lien inerte), et les prédicats ne verraient plus de lien.
	lien_raw = raw.get("lien_vie")
	if isinstance(lien_raw, dict) and est_formule(lien_raw.get("part")):
		formules[FORMULE_LIEN_VIE_PART] = str(lien_raw["part"]).strip()
		lien_vie = {"part": 0, "reduction": min(LIEN_VIE_PCT_MAX, _as_int(lien_raw.get("reduction")))}
	else:
		lien_vie = _lien_vie_dict(lien_raw)
	buffs = {}
	for k, v in (raw.get("buffs") or {}).items():
		if est_formule(v):
			formules.setdefault("buffs", {})[str(k)] = str(v).strip()
			continue
		try:
			buffs[str(k)] = int(v)
		except (TypeError, ValueError):
			continue
	# BUFF DU LANCEUR : même lecture que `buffs` (entier ou formule), sous-bloc à part.
	buffs_lanceur = {}
	for k, v in (raw.get("buffs_lanceur") or {}).items():
		if est_formule(v):
			formules.setdefault("buffs_lanceur", {})[str(k)] = str(v).strip()
			continue
		try:
			buffs_lanceur[str(k)] = int(v)
		except (TypeError, ValueError):
			continue
	out = {
		"degats": str(raw.get("degats") or "").strip(),
		# SOIN en notation (dés + jetons) — tiré une seule fois au lancement et ajouté à `pv`.
		"soin": str(raw.get("soin") or "").strip(),
		# % des PV RENDUS aux AUTRES bénéficiaires qui revient au lanceur (cf. combat
		# `_partager_soin`) — calqué sur le drain.
		"partage_soin": min(PARTAGE_SOIN_PCT_MAX, _as_int(raw.get("partage_soin"))),
		"pv": _as_int(raw.get("pv")),
		"pm": _as_int(raw.get("pm")),
		# SIGNÉES : une régén négative est un POISON (cf. consommables._as_signed_int).
		"regen_pv": _as_signed_int(raw.get("regen_pv")),
		"regen_pm": _as_signed_int(raw.get("regen_pm")),
		"buffs": buffs,
		"duree": _as_int(raw.get("duree")),
		"esquive": _as_int(raw.get("esquive")),
		# Aide à la CANALISATION sous la charge : % retranché à la pénalité de charge
		# magique (utils/charge_magie). Un sort ou une compétence peut donc alléger le
		# mana d'un porteur bardé, comme le fait une robe de mage.
		"canalisation": _as_int(raw.get("canalisation")),
		"furtivite": _as_int(raw.get("furtivite")),
		"degats_pm": str(raw.get("degats_pm") or "").strip(),
		"cout_pv": _as_int(raw.get("cout_pv")),
		"drain_pv": min(DRAIN_PCT_MAX, _as_int(raw.get("drain_pv"))),
		"drain_pm": min(DRAIN_PCT_MAX, _as_int(raw.get("drain_pm"))),
		"drain_max": _as_int(raw.get("drain_max")),
		"saut": min(SAUT_DISTANCE_MAX, _as_int(raw.get("saut"))),
		"lien_vie": lien_vie,
		# PROVOCATION (> 0) : posée sur un MONSTRE touché, pour la `duree` de l'effet, elle
		# le force à viser le lanceur (cf. combat `_cible_joueur`). Part à durée à part
		# entière (`part_durative`) : une provocation pure est un debuff.
		"provocation": _as_int(raw.get("provocation")),
		# BUFF DU LANCEUR ({carac: Δ}) d'une capacité qui vise un ENNEMI : posé sur le lanceur
		# au lancement, pour la même `duree` (combat `_buff_du_lanceur`). Défi d'honneur.
		"buffs_lanceur": buffs_lanceur,
		# ÉCHANGE DE PLACE (1) : le lanceur et la cible désignée — allié, ou ENNEMI touché par
		# le jet — permutent leurs cases (cf. combat `_echanger`). Aucune limite de distance dans le moteur : la
		# PORTÉE de la capacité en décide — « Attention, messire ! » s'écrit `portee: 1`.
		"echange": min(1, _as_int(raw.get("echange"))),
		# VOL MAGIQUE (1) : part à DURÉE (`part_durative`) — le porteur lévite tant que l'entrée
		# vit : falaises en combat, eau/falaise/terrain difficile en exploration (utils/vol.py).
		"vol": min(1, _as_int(raw.get("vol"))),
		# ABATTRE (1) : part à DURÉE posée sur un MONSTRE touché — il ne vole plus tant que
		# l'entrée vit (ailes ou vol magique : `vol.abattu`, lu par combat `_can_fly`), et
		# tombe aussitôt s'il surplombe une case qu'on ne foule pas (`combat._atterrir`).
		"abattre": min(1, _as_int(raw.get("abattre"))),
		# MARQUE (1) : part à DURÉE posée sur un JOUEUR touché — il ne peut plus se fondre dans
		# l'ombre, et un furtif marqué est révélé (combat `est_marque` ; Auteur, 09/12).
		"marque": min(1, _as_int(raw.get("marque"))),
		# ANTI-SOIN (%) : part à DURÉE — ce pourcentage des soins reçus est perdu (combat
		# `_soin_recu`, plafond `ANTI_SOIN_PCT_MAX` ; Auteur, 09/12).
		"anti_soin": min(100, _as_int(raw.get("anti_soin"))),
		# ÉTATS MENTAUX (1) : parts à DURÉE posées sur un MONSTRE touché (cf. `ETATS_MENTAUX`
		# et combat § états mentaux). Une espèce taguée `sans_esprit` y échappe.
		**{cle: min(1, _as_int(raw.get(cle))) for cle in ETATS_MENTAUX},
		# Renforts d'un sort qui ne pose pas d'`effets` : ils ne valent QUE comme bonus de
		# composant, appliqués au doc par `doc_effectif` (cf. INVOCATION_* / MAINTIEN_*).
		"invocation_duree": _as_int(raw.get("invocation_duree")),
		"invocation_nombre": min(INVOCATION_NOMBRE_MAX, _as_int(raw.get("invocation_nombre"))),
		"maintien_reduction": min(MAINTIEN_PM_MAX, _as_int(raw.get("maintien_reduction"))),
		# PIÈGES (passives, cf. utils/pieges.py) : bonus au seuil de détection des pièges
		# cachés — et droit de les repérer à l'approche / de fouiller — et bonus au seuil
		# de désamorçage — et droit d'agir.
		"detection_pieges": _as_int(raw.get("detection_pieges")),
		"desamorcage": _as_int(raw.get("desamorcage")),
		# AMBIDEXTRE (1, passive) : lève le malus de précision des coups de la seconde arme
		# (`DEUX_ARMES_MALUS_SECOND`) et lui rend la part de F (cf. combat.coups_du_profil).
		"ambidextre": min(1, _as_int(raw.get("ambidextre"))),
		# PISTAGE (1, passive) : le porteur, dans le groupe, nomme l'espèce et le grade des
		# traces relevées à chaque pas (cf. utils/traces.pisteur).
		"pistage": min(1, _as_int(raw.get("pistage"))),
		# RIPOSTE (1, passive) : contre-attaque après un coup de mêlée raté (combat._riposter).
		"riposte": min(1, _as_int(raw.get("riposte"))),
		# PROVOCATION RÉSISTIBLE (1) : la cible jette sa volonté contre `provocation_carac` du
		# lanceur (Cha à défaut ; combat `seuil_resistance_provocation`) ; `provocation_malus`
		# retranche à ce jet.
		# Absents ⇒ la provocation prend sans résistance, comme avant.
		"provocation_resistible": min(1, _as_int(raw.get("provocation_resistible"))),
		"provocation_malus": _as_int(raw.get("provocation_malus")),
		"provocation_carac": str(raw.get("provocation_carac") or ""),
		# LUTTE (1) : part à DURÉE posée sur un MONSTRE touché au contact — ni lui ni le
		# lanceur ne quittent leur case tant que l'étreinte tient (combat `_etreint_par`).
		"lutte": min(1, _as_int(raw.get("lutte"))),
		# ÉCHO (1) : rejoue sur l'ennemi désigné la dernière capacité qu'un monstre a lancée
		# sur le porteur (combat `_capacite_en_echo`).
		"echo": min(1, _as_int(raw.get("echo"))),
		# PASSIVES de compétence (combat) : poison (PV/tour) laissé par chaque coup d'arme ;
		# D6 rendus à qui met un allié à terre ; buffs sous `FUREUR_SEUIL_PCT` % de PV.
		"venin_arme": _as_int(raw.get("venin_arme")),
		"vengeance": _as_int(raw.get("vengeance")),
		"fureur": {str(k): _as_int(v) for k, v in (raw.get("fureur") or {}).items() if _as_int(v)},
		# PASSIVES DE RELIQUE (Auteur, 24/12/2026 ; combat `_reaction_au_contact`, `_renaitre`,
		# `_debiter_pm`, `placer`) : dés rendus / affaiblissement posé à qui TOUCHE le porteur en
		# mêlée, % des PV rendus une fois par combat au lieu du KO, PM manquants d'un sort payés en
		# PV, formation gardée en embuscade.
		"epines": str(raw.get("epines") or "").strip(),
		"morsure": _morsure_dict(raw.get("morsure")),
		"renaissance": min(100, _as_int(raw.get("renaissance"))),
		"dette_sang": min(1, _as_int(raw.get("dette_sang"))),
		"veilleur": min(1, _as_int(raw.get("veilleur"))),
		# EFFETS D'ARME (bloc `effets` d'une arme ; combat `_poser_effets_arme`) : % des dégâts
		# infligés rendus en PV, PA ignorés. Propres au coup de CETTE arme, jamais à une durée.
		"vol_vie": min(100, _as_int(raw.get("vol_vie"))),
		"perce_armure": _as_int(raw.get("perce_armure")),
		# Renforts de COMPOSANT d'un mur (cf. `doc_effectif`, utils/murs.py).
		"mur_pv": _as_int(raw.get("mur_pv")),
		"mur_duree": _as_int(raw.get("mur_duree")),
	}
	# Champ entier à formule : il ne garde que sa part constante (0) — la formule fait foi.
	for k in formules:
		if k in FORMULE_CLES_ENTIERES:
			out[k] = 0
	if formules:
		out["formules"] = formules
	return out


def _lien_vie_dict(raw) -> dict | None:
	"""Bloc `lien_vie` d'un effet, normalisé — ou None si l'effet n'en porte pas.

	`{part, reduction}` en POURCENTS : sur les dégâts qu'encaisse le protégé, `reduction`
	est d'abord absorbée, puis `part` du reste est TRANSFÉRÉE au protecteur. ⚠️ Le lien ne
	CRÉE aucun dégât — il déplace la perte de PV d'un corps vers l'autre (l'exemple du
	livre de règles : 20 dégâts avec `part: 50` font 10 et 10).

	⚠️ `part` à 0 rendrait le lien inerte tout en le faisant payer : le bloc est alors
	considéré comme absent, plutôt que de laisser un sort s'entretenir pour rien."""
	raw = raw or {}
	part = min(LIEN_VIE_PCT_MAX, _as_int(raw.get("part")))
	if part <= 0:
		return None
	return {"part": part, "reduction": min(LIEN_VIE_PCT_MAX, _as_int(raw.get("reduction")))}


def _sensibilite_charge(doc) -> float | None:
	"""Champ `sensibilite_charge` d'un doc sort/compétence, clampé [0, 1] — ou **None** si
	le champ est absent, pour que `charge_magie.sensibilite_de` applique le défaut du monde.

	⚠️ Partagé avec `competences.normaliser_competence` : sorts et compétences ont le même
	contrat, la sensibilité ne doit pas en avoir deux lectures."""
	if not isinstance(doc, dict) or doc.get("sensibilite_charge") is None:
		return None
	try:
		return min(1.0, max(0.0, float(doc.get("sensibilite_charge"))))
	except (TypeError, ValueError):
		return None


def effets_de_sort(sort_doc) -> dict:
	"""Champ `effets` du sort, normalisé (clés toujours présentes)."""
	return _bonus_dict((sort_doc or {}).get("effets"))


def famille_de(doc) -> str:
	"""Famille (`famille`) d'un doc `sort:*`/`competence:*` OU de sa vue normalisée —
	chaîne vide si le doc n'en porte pas. Partagée avec les compétences."""
	return str((doc or {}).get("famille") or "").strip()


def invocation_de(doc) -> dict | None:
	"""Bloc `invocation` d'un sort, normalisé — ou None si le sort n'invoque rien.

	`{espece, profil, nombre, duree}` : `espece` (doc `espece:*`) est le SEUL champ requis ;
	`profil` vide = point médian de l'espèce au niveau 1 (le tirage `profil:*` est aléatoire,
	son absence rend l'invocation déterministe). `nombre` et `duree` sont bornés — cf.
	INVOCATION_NOMBRE_MAX / INVOCATION_DUREE_DEFAUT."""
	raw = (doc or {}).get("invocation") or {}
	espece = str(raw.get("espece") or "").strip()
	if not espece:
		return None
	return {
		"espece": espece,
		"profil": str(raw.get("profil") or "").strip(),
		"nombre": max(1, min(INVOCATION_NOMBRE_MAX, _as_int(raw.get("nombre")) or 1)),
		"duree": max(1, _as_int(raw.get("duree")) or INVOCATION_DUREE_DEFAUT),
	}


def est_invocation(sort: dict) -> bool:
	"""Le sort (vue normalisée) fait-il apparaître une créature ? SOURCE UNIQUE du test —
	c'est la présence du bloc `invocation` qui décide, jamais la `famille` (une étiquette
	libre, qu'un auteur peut oublier ou orthographier autrement)."""
	return bool((sort or {}).get("invocation"))


def est_maintenu(capacite: dict) -> bool:
	"""La capacité (vue normalisée) demande-t-elle un ENTRETIEN en PM chaque round ?
	SOURCE UNIQUE du test, partagée par les deux éligibilités, le moteur et le client."""
	return _as_int((capacite or {}).get("maintien")) > 0


def est_incantation_longue(capacite: dict) -> bool:
	"""L'incantation déborde-t-elle du lancement immédiat (plus d'un PA) ?

	⚠️ À `incantation == 1` tout se passe exactement comme avant : un sort part dans
	l'appel qui le lance. C'est ce prédicat, et lui seul, qui bascule sur la machinerie
	de canalisation multi-round.
	⚠️ Incantation FORMULÉE et non résolue (vue normalisée, avant `resoudre_temps`) : tenue
	pour longue — une capacité qui peut demander plusieurs PA reste combat seulement, quel
	que soit le lanceur. Au lancement, la vue résolue n'a plus la formule et tranche."""
	cap = capacite or {}
	if cap.get("incantation_formule"):
		return True
	return _as_int(cap.get("incantation")) > INCANTATION_PA_DEFAUT


def pm_par_pa(capacite: dict) -> int:
	"""Tranche de PM versée par PA d'incantation — `ceil(cout_pm / incantation)`.

	Le coût en PM est réparti sur les PA, arrondi AU SUPÉRIEUR, et la réserve baisse au
	fur et à mesure. Les derniers PA peuvent donc coûter ZÉRO si tous les PM nécessaires
	ont déjà été versés : un Météore de 15 PM en 6 PA verse 3 PM par PA, les 15 PM sont
	couverts au 5ᵉ, et le 6ᵉ — celui qui déclenche enfin le sort — est gratuit.

	⚠️ Sert aussi de PÉNALITÉ à une réussite non critique du test de concentration : un
	coup encaissé coûte une tranche, pas le sort entier.
	⚠️ `incantation` est planché à 1 par `normaliser_sort` — pas de division par zéro."""
	c = capacite or {}
	pa = max(INCANTATION_PA_DEFAUT, _as_int(c.get("incantation")))
	return -(-_as_int(c.get("cout_pm")) // pa)


def seuil_concentration(vol: int, degats_subis: int) -> int:
	"""Seuil d100 d'un test de concentration : `50 + Vol/div − dégâts subis`, clampé [5, 95].

	Même forme que les deux autres seuils du moteur (`_hit_threshold`, `_flee_threshold`) :
	la Volonté tient l'incantation, le coup encaissé l'écarte. Le clamp garde toujours une
	marge des deux côtés — aucun mage n'est incassable, aucun coup n'interrompt à coup sûr.

	Logique PURE (aucune lecture de snapshot) : la résolution du jet, elle, reste dans
	`utils/combat._resoudre_jet`, pour que la Chance pilote les fenêtres de critique."""
	div = max(1, character_stats.CONCENTRATION_VOL_DIV)
	return max(5, min(95, 50 + int(vol or 0) // div - max(0, int(degats_subis or 0))))


# Une ARME porte le même bloc `effets` qu'un sort, mais ne sait viser que deux personnes :
# celui qu'elle frappe, ou celui qui la tient. `allie` n'a pas de sens pour un coup porté
# (aucun jet de toucher n'a désigné d'allié) → il retombe sur `ennemi` plutôt que d'ouvrir
# un troisième comportement silencieux, exactement comme `normaliser_sort` clampe `cible`.
CIBLES_ARME = ("ennemi", "soi")
CIBLE_ARME_DEFAUT = "ennemi"


def effets_d_arme(item_doc) -> tuple[dict, str]:
	"""`(effets normalisés, cible)` d'un doc `item:*` — le bloc `effets` d'une arme.

	Même normalisation que les sorts et les compétences (source unique `_bonus_dict`) :
	un effet d'arme se décrit exactement comme un effet de sort, et se pose par les mêmes
	chokepoints. Seule la **part durative** est exploitée à l'impact (`part_durative`) ;
	`degats`/`pv`/`pm` d'une arme passent par ses `bonus_degats*`, pas par ce bloc."""
	doc = item_doc or {}
	cible = str(doc.get("cible") or CIBLE_ARME_DEFAUT)
	if cible not in CIBLES_ARME:
		cible = CIBLE_ARME_DEFAUT
	return _bonus_dict(doc.get("effets")), cible


def normaliser_sort(sort_doc) -> dict | None:
	"""Vue normalisée d'un doc `sort:*`, ou None si le doc n'est pas un sort valide
	(type ≠ "sort", coût PM ≤ 0).

	⚠️ Un sort n'appartient à AUCUNE vocation : il appartient à son école (`magie`). Le
	champ `vocation` des docs anciens n'est plus lu que par le repli de `magie_de_sort`."""
	doc = sort_doc or {}
	if doc.get("type") != "sort":
		return None
	cout_pm = _as_int(doc.get("cout_pm"))
	if cout_pm <= 0:
		return None
	cible = str(doc.get("cible") or CIBLE_DEFAUT)
	if cible not in CIBLES:
		cible = CIBLE_DEFAUT
	jet = str(doc.get("jet") or JET_SORT_DEFAUT)
	if jet not in JETS:
		jet = JET_SORT_DEFAUT
	composants = []
	for c in doc.get("composants") or []:
		item_id = (c or {}).get("item")
		if not item_id:
			continue
		composants.append({
			"item": str(item_id),
			"consomme": bool(c.get("consomme")),
			"bonus": _bonus_dict(c.get("bonus")),
		})
	return {
		"id": doc.get("_id", ""),
		"nom": doc.get("nom", "Sort"),
		"icon": doc.get("icon", "🔮"),
		"description": doc.get("description", ""),
		# Rétro-compat SEULE : repli d'école d'un doc sans `magie` (cf. `magie_de_sort`).
		"vocation": doc.get("vocation"),
		"magie": (str(doc.get("magie")).strip() or None) if doc.get("magie") else None,
		# Type du sort, pour l'exclusion d'apprentissage par vocation (cf. FAMILLE_*).
		"famille": famille_de(doc),
		# Créature(s) appelée(s) par le sort, ou None. EXPLICITE dans cette vue, qui est
		# une liste blanche : sans ce champ la liaison n'atteindrait jamais le moteur de
		# combat (même piège que `animation`).
		"invocation": invocation_de(doc),
		# Mur dressé par le sort (utils/murs.py), ou None — même liste blanche.
		"mur": murs.normaliser_mur(doc.get("mur")),
		"niveau": _as_int(doc.get("niveau")),
		"cout_pm": cout_pm,
		# ── Les deux notions de TEMPS, à côté du `cout_pm` d'ÉNERGIE (cf. INCANTATION_*).
		# EXPLICITES dans cette liste blanche, comme `animation`, `zone` et `invocation`
		# avant elles : sans ces deux lignes, un sort à incantation longue ou à entretien
		# se lancerait instantanément et gratuitement, sans le moindre message d'erreur.
		# `incantation` : PA de lancement, plancher 1 — 0 n'aurait aucun sens et ferait
		# diviser par zéro le calcul de la tranche de PM par PA.
		"incantation": _temps_de_doc(doc, "incantation", INCANTATION_PA_MAX, INCANTATION_PA_DEFAUT)[0],
		"incantation_formule": _temps_de_doc(doc, "incantation", INCANTATION_PA_MAX, INCANTATION_PA_DEFAUT)[1],
		# `maintien` : PM par round pour rester actif, 0 = sort non maintenu. Formulé ⇒
		# résolu au lancement par `resoudre_temps` (plancher 1).
		"maintien": _temps_de_doc(doc, "maintien", MAINTIEN_PM_MAX, 0)[0],
		"maintien_formule": _temps_de_doc(doc, "maintien", MAINTIEN_PM_MAX, 0)[1],
		# Sensibilité à la CHARGE PORTÉE (0 = le poids ne gêne pas, 1 = plein effet) —
		# EXPLICITE dans cette liste blanche comme ses voisines. `None` (champ absent) est
		# conservé tel quel : c'est ce que `charge_magie.sensibilite_de` distingue d'un 0
		# ÉCRIT, qui doit rester un 0 et non retomber sur le défaut du monde.
		"sensibilite_charge": _sensibilite_charge(doc),
		"cible": cible,
		# Jet de toucher (cible ennemie seulement) : `magique` par défaut — un sort de
		# CONTACT peut demander `cc` (« au toucher » : il faut d'abord poser la main).
		"jet": jet,
		# Portée : part constante + formule éventuelle (`"3+{Int/20}"`), résolue pour le
		# lanceur par `portee_effective` — moteur ET payload.
		"portee": _portee_de_doc(doc)[0],
		"portee_formule": _portee_de_doc(doc)[1],
		# Zone d'effet (ou None) : forme touchée autour de la cible désignée ou du
		# lanceur — cf. utils/zones_effet.py. Absente ⇒ la seule case de la cible,
		# comportement d'avant. EXPLICITE dans cette liste blanche, comme `animation`.
		"zone": normaliser_zone(doc.get("zone")),
		"effets": effets_de_sort(doc),
		"composants": composants,
		# Condition d'activation optionnelle (partagée avec les compétences) :
		# {"battle_map_tags": [...]} — évaluée en combat via condition_remplie.
		"condition": dict(doc.get("condition") or {}),
		# Animation de combat (doc `animation:*`), optionnelle : le router passe la vue
		# normalisée à resolve_action, donc sans ce champ EXPLICITE la liaison serait
		# perdue avant d'atteindre le moteur (cette vue est une liste blanche).
		"animation": str(doc.get("animation") or ""),
		# Animation de ZONE (doc `animation:*`), optionnelle : jouée UNE fois au lancement
		# d'une capacité offensive à `zone`, au centre de la forme et dans son axe, AVANT
		# les impacts de `animation` sur chaque victime (cf. `combat._vfx_de_zone`).
		"animation_zone": str(doc.get("animation_zone") or ""),
		# ENSEIGNEMENT : sort transmis de maître à élève (service PNJ `enseignement`) —
		# ni grimoire, ni liste « Apprendre », refusé par `/api/apprendre_sort`.
		"enseignement": bool(doc.get("enseignement")),
		# AMÉLIORATION : id du sort qu'il exige de connaître et qu'il REMPLACE (même rang
		# dans `sorts_connus`, même case de barre) — cf. `appliquer_apprentissage`.
		"ameliore": str(doc.get("ameliore") or "") or None,
	}


def concat_degats(a: str, b: str) -> str:
	"""Concatène deux notations de dés/bonus plats ("2D6" + "1D6" → "2D6+1D6"). Publique :
	partagée par les composants de sort (fusionner_effets) et par les compétences de corps à
	corps, qui ajoutent les dégâts d'arme du porteur aux leurs (combat._degats_competence)."""
	a, b = (a or "").strip(), (b or "").strip()
	if not a:
		return b
	if not b:
		return a
	return a + "+" + b


def fusionner_effets(base: dict, bonus_list: list) -> dict:
	"""Effets de base + bonus additifs des composants engagés : entiers additionnés,
	buffs sommés par caract, notations `degats` concaténées, durée additive.

	⚠️ `lien_vie` est ÉCRASÉ par le dernier bloc non vide, jamais fusionné : un composant
	renforce un lien existant (ou en pose un), il n'en recompose pas la géométrie — deux
	`part` additionnés dépasseraient 100 % et transféreraient plus que le coup reçu."""
	out = {
		"degats": base.get("degats", ""),
		"pv": _as_int(base.get("pv")),
		"pm": _as_int(base.get("pm")),
		"regen_pv": _as_signed_int(base.get("regen_pv")),
		"regen_pm": _as_signed_int(base.get("regen_pm")),
		"buffs": dict(base.get("buffs") or {}),
		"duree": _as_int(base.get("duree")),
		"esquive": _as_int(base.get("esquive")),
		"furtivite": _as_int(base.get("furtivite")),
		"degats_pm": base.get("degats_pm", ""),
		"cout_pv": _as_int(base.get("cout_pv")),
		"drain_pv": _as_int(base.get("drain_pv")),
		"drain_pm": _as_int(base.get("drain_pm")),
		"drain_max": _as_int(base.get("drain_max")),
		"saut": _as_int(base.get("saut")),
		"lien_vie": dict(base["lien_vie"]) if base.get("lien_vie") else None,
		"invocation_duree": _as_int(base.get("invocation_duree")),
		"invocation_nombre": _as_int(base.get("invocation_nombre")),
		"maintien_reduction": _as_int(base.get("maintien_reduction")),
		"soin": base.get("soin", ""),
		"partage_soin": _as_int(base.get("partage_soin")),
		"provocation": _as_int(base.get("provocation")),
		"echange": _as_int(base.get("echange")),
		"vol": min(1, _as_int(base.get("vol"))),
		"abattre": min(1, _as_int(base.get("abattre"))),
		"marque": min(1, _as_int(base.get("marque"))),
		"anti_soin": min(100, _as_int(base.get("anti_soin"))),
		**{cle: min(1, _as_int(base.get(cle))) for cle in ETATS_MENTAUX},
		**{cle: _as_int(base.get(cle)) for cle in EFFETS_SIMPLES},
		"provocation_carac": str(base.get("provocation_carac") or ""),
	}
	formules = _fusionner_formules(base.get("formules"), {})
	for bonus in bonus_list or []:
		bonus = bonus or {}
		out["degats"] = concat_degats(out["degats"], bonus.get("degats", ""))
		out["degats_pm"] = concat_degats(out["degats_pm"], bonus.get("degats_pm", ""))
		out["soin"] = concat_degats(out["soin"], bonus.get("soin", ""))
		formules = _fusionner_formules(formules, bonus.get("formules"))
		if bonus.get("lien_vie"):
			out["lien_vie"] = dict(bonus["lien_vie"])
			# Lien ÉCRASÉ : la part formulée du doc ne vaut plus (sinon elle s'ajouterait
			# à la part du composant, que l'écrasement doit laisser intacte).
			formules.pop(FORMULE_LIEN_VIE_PART, None)
			if (bonus.get("formules") or {}).get(FORMULE_LIEN_VIE_PART):
				formules[FORMULE_LIEN_VIE_PART] = bonus["formules"][FORMULE_LIEN_VIE_PART]
		for key in ("pv", "pm", "duree", "esquive", "furtivite",
					"cout_pv", "drain_pv", "drain_pm", "drain_max", "saut",
					"invocation_duree", "invocation_nombre", "maintien_reduction",
					"partage_soin", "provocation"):
			out[key] += _as_int(bonus.get(key))
		for key in ("regen_pv", "regen_pm"):
			out[key] += _as_signed_int(bonus.get(key))
		out["echange"] = max(out["echange"], min(1, _as_int(bonus.get("echange"))))
		out["vol"] = max(out["vol"], min(1, _as_int(bonus.get("vol"))))
		out["abattre"] = max(out["abattre"], min(1, _as_int(bonus.get("abattre"))))
		out["marque"] = max(out["marque"], min(1, _as_int(bonus.get("marque"))))
		out["anti_soin"] = min(100, out["anti_soin"] + _as_int(bonus.get("anti_soin")))
		for cle in ETATS_MENTAUX:
			out[cle] = max(out[cle], min(1, _as_int(bonus.get(cle))))
		for cle in EFFETS_SIMPLES:
			out[cle] += _as_int(bonus.get(cle))
		for k, delta in (bonus.get("buffs") or {}).items():
			if str(k) == "V":
				continue
			try:
				out["buffs"][str(k)] = int(out["buffs"].get(str(k), 0)) + int(delta)
			except (TypeError, ValueError):
				continue
	# ⚠️ Re-clampage APRÈS l'addition : `_bonus_dict` borne chaque bloc pris isolément,
	# mais deux composants à 60 % de drain feraient 120 % — un sort qui rend plus de PV
	# qu'il n'inflige de dégâts.
	out["drain_pv"] = min(DRAIN_PCT_MAX, out["drain_pv"])
	out["drain_pm"] = min(DRAIN_PCT_MAX, out["drain_pm"])
	out["saut"] = min(SAUT_DISTANCE_MAX, out["saut"])
	out["partage_soin"] = min(PARTAGE_SOIN_PCT_MAX, out["partage_soin"])
	if formules:
		out["formules"] = formules
	return out


def _ids_sac(character: dict) -> list:
	return [item_ref_id(ref) for ref in (character or {}).get("inventaire") or []]


def _ids_portes(character: dict) -> list:
	"""Ids des items portés : sac + slots équipés."""
	ids = _ids_sac(character)
	for ref in ((character or {}).get("slots") or {}).values():
		if ref:
			ids.append(item_ref_id(ref))
	return ids


def composants_etat(sort: dict, character: dict) -> list:
	"""Disponibilité de chaque composant du sort : un catalyseur (`consomme:false`)
	est disponible s'il est porté (sac OU équipé) ; un composant consommé exige au
	moins un exemplaire AU SAC (un item seulement équipé ne se consume pas)."""
	sac = _ids_sac(character)
	portes = _ids_portes(character)
	out = []
	for c in (sort or {}).get("composants") or []:
		pool = sac if c.get("consomme") else portes
		out.append({**c, "disponible": c.get("item") in pool})
	return out


def effets_effectifs(sort: dict, composants_engages: list) -> dict:
	"""Effets du sort avec les bonus des composants dont l'id figure dans
	`composants_engages` (liste d'ids item, déjà re-vérifiés par l'appelant).

	Un composant CONSOMMÉ engagé pose en plus `amplification` {pct, base} : `resoudre_effets`
	l'applique une fois les caracts du lanceur connues. Les renforts du DOC (invocation,
	entretien), sans formule, sont ajoutés ici."""
	engages = set(composants_engages or [])
	base = (sort or {}).get("effets") or {}
	choisis = [c for c in (sort or {}).get("composants") or [] if c.get("item") in engages]
	out = fusionner_effets(base, [c["bonus"] for c in choisis])
	pct = _pct_renfort(sort) * sum(1 for c in choisis if c.get("consomme"))
	if pct > 0:
		out["amplification"] = {"pct": pct, "base": base}
		for cle, v in _renfort_doc(sort, pct).items():
			out[cle] = _as_int(out.get(cle)) + v
	return out


def _pct_renfort(sort: dict) -> float:
	"""Renfort (%) apporté par CHAQUE composant consommé du sort : le total se partage entre
	eux, un sort à deux consommés n'est donc pas renforcé deux fois."""
	nb = sum(1 for c in (sort or {}).get("composants") or [] if c.get("consomme"))
	return character_stats.COMPOSANT_CONSOMME_RENFORT_PCT / nb if nb else 0


def doc_effectif(sort: dict, effets: dict) -> dict:
	"""Copie de la vue normalisée `sort` où les renforts de composant qui portent sur le
	SORT et non sur ses effets sont appliqués : durée et nombre d'une invocation, entretien.

	C'est ce qui rend les composants d'une invocation opérants : sa branche du moteur
	n'applique aucun `effets`, elle lit le bloc `invocation` et le `maintien` du doc.
	⚠️ Re-clampé APRÈS l'addition (`nombre` ≤ INVOCATION_NOMBRE_MAX), comme drain et saut.
	⚠️ L'entretien ne descend JAMAIS sous 1 PM : à 0, `est_maintenu` basculerait et le sort
	changerait de nature (un sort tenu sans `duree` n'aurait plus rien pour durer).
	Sans renfort, rend une copie identique — le doc d'origine n'est jamais muté."""
	doc = dict(sort or {})
	eff = effets or {}
	inv = doc.get("invocation")
	if inv:
		doc["invocation"] = {
			**inv,
			"duree": _as_int(inv.get("duree")) + _as_int(eff.get("invocation_duree")),
			"nombre": min(INVOCATION_NOMBRE_MAX,
						  _as_int(inv.get("nombre")) + _as_int(eff.get("invocation_nombre"))),
		}
	if doc.get("mur"):
		doc["mur"] = {**doc["mur"], "pv_bonus": _as_int(eff.get("mur_pv")),
					  "pv_pct": _as_int(eff.get("mur_pv_pct")),
					  "duree_bonus": _as_int(eff.get("mur_duree"))}
	reduction = _as_int(eff.get("maintien_reduction"))
	if reduction and est_maintenu(doc):
		doc["maintien"] = max(1, _as_int(doc.get("maintien")) - reduction)
	return doc


def mur_effectif(capacite: dict, caracts: dict) -> dict | None:
	"""Bloc `mur` d'une capacité (vue normalisée) chiffré pour ce lanceur, None sans mur.
	Partagé par le lancement (combat) et les payloads : même chiffre annoncé que dressé."""
	mur = (capacite or {}).get("mur")
	return murs.resoudre(mur, lambda f: evaluer_formule(f, caracts)) if mur else None


def part_durative(effets: dict) -> bool:
	"""Vrai si `effets` porte quelque chose à empiler sur la durée : une `duree` > 0 ET
	au moins un bénéfice prolongé (buffs de caract, régén, esquive, provocation, vol, abattre,
	marque, anti-soin, états mentaux).

	SOURCE UNIQUE de ce test — utilisée par les éligibilités combat/exploration des sorts,
	des compétences et des consommables, et par les deux `empiler_effet_*`. Un critère qui
	diverge entre « lançable » et « empilable » produirait un sort accepté puis sans effet.
	"""
	eff = _vue_indicative(effets)
	# Régén SIGNÉE : un poison pur (régén négative) est une part à durée à part entière.
	return _as_int(eff.get("duree")) > 0 and bool(
		eff.get("buffs") or _as_signed_int(eff.get("regen_pv"))
		or _as_signed_int(eff.get("regen_pm")) or _as_int(eff.get("esquive"))
		or _as_int(eff.get("provocation")) or _as_int(eff.get("vol"))
		or _as_int(eff.get("abattre")) or _as_int(eff.get("marque"))
		or _as_int(eff.get("anti_soin")) or _as_int(eff.get("lutte"))
		or any(_as_int(eff.get(cle)) for cle in ETATS_MENTAUX))


# ── Éligibilité d'une CAPACITÉ — source unique des sorts ET des compétences ──────
# Un sort et une compétence se lancent par le même contrat : mêmes `effets`, mêmes
# `cible`/`jet`, mêmes mécaniques de round. Les trois prédicats ci-dessous sont donc
# écrits UNE fois et servent les deux familles, côté module pur comme côté moteur.
#
# ⚠️ POURQUOI ce regroupement. Les mêmes expressions booléennes ont longtemps été
# recopiées à SIX endroits — `sort_utilisable_combat`, `competence_utilisable_combat`, les
# deux gardes de `resolve_action`, et les deux sous-branches `ennemi`. Une recopie a fini
# par diverger : celle des compétences omettait `degats_pm`, si bien qu'une siphonie de
# compétence était listée et épinglée par le router, puis refusée par le moteur au moment
# de frapper. Le seul remède durable n'est pas de corriger la ligne, c'est de supprimer
# les copies.


def effets_utilisables_combat(effets: dict) -> bool:
	"""Les `effets` portent-ils de quoi agir en COMBAT ?

	Part instantanée (dégâts de PV ou de PM, soin, PM rendus, furtivité — un état posé
	instantanément, saut, lien de vie) OU part à DURÉE. Ne dit rien des mécaniques portées
	par le DOC (invocation, entretien) : c'est `capacite_utilisable_combat` qui les ajoute.
	"""
	eff = _vue_indicative(effets)
	return (bool(eff.get("degats")) or _as_int(eff.get("pv")) > 0
			or _as_int(eff.get("pm")) > 0 or _as_int(eff.get("furtivite")) > 0
			or bool(eff.get("degats_pm")) or _as_int(eff.get("saut")) > 0
			or bool(eff.get("lien_vie")) or _as_int(eff.get("echange")) > 0
			or _as_int(eff.get("echo")) > 0
			or part_durative(eff))


def capacite_utilisable_combat(capacite: dict, effets: dict | None = None) -> bool:
	"""Une capacité (sort OU compétence, vue normalisée) est-elle lançable en combat ?

	⚠️ `effets` est passé À PART parce que les deux appelants n'ont pas le même bloc sous
	la main : le moteur résout un sort sur ses effets FUSIONNÉS avec le bonus des
	composants engagés, pas sur `capacite["effets"]`. Omis, on retombe sur celui du doc —
	ce qui convient aux compétences, qui n'ont pas de composants.

	Trois familles de capacités n'ont RIEN à poser sur personne et seraient refusées comme
	« sans effet » si l'on ne testait que les `effets` :
	  - une INVOCATION, dont le produit est un combattant de plus sur la grille (sorts
	    seuls : `normaliser_competence` ne lit pas le bloc) ;
	  - un MUR (bloc `mur`), dont le produit est un obstacle sur la grille ;
	  - une capacité MAINTENUE (Bouclier magique, Garde de fer : des buffs, mais aucune
	    `duree` — c'est l'entretien qui la tient).
	"""
	cap = capacite or {}
	if est_invocation(cap) or est_maintenu(cap) or cap.get("mur"):
		return True
	return effets_utilisables_combat(cap.get("effets") if effets is None else effets)


def effets_agissent_sur_cible(effets: dict) -> bool:
	"""Les `effets` ont-ils quelque chose à faire à un ENNEMI désigné ?

	Dégâts de PV, dégâts de PM, ou part à durée — une capacité offensive peut n'être qu'un
	debuff (« −10 Ag pendant 2 tours »), il lui suffit d'avoir quelque chose à faire.

	⚠️ `degats_pm` en fait partie : une siphonie PURE, sans le moindre dégât de PV, est le
	cœur de la famille anti-lanceur. C'est précisément la clé que la recopie des
	compétences avait oubliée."""
	eff = _vue_indicative(effets)
	return (bool(eff.get("degats")) or bool(eff.get("degats_pm")) or part_durative(eff)
			or _as_int(eff.get("echange")) > 0 or _as_int(eff.get("echo")) > 0)


def provocation_pure(effets: dict) -> bool:
	"""Les effets (RÉSOLUS) sont-ils une PROVOCATION — ou un ÉTAT MENTAL (charme,
	envoûtement, déroute) — sans dégâts ni aux PV ni aux PM ?

	SOURCE UNIQUE de l'exception « provoquer à distance même engagé » (combat, branche
	offensive ; miroir client `capaProvocationPure`). Restreinte aux provocations PURES : une
	frappe à distance qui porterait aussi une provocation contournerait sinon la règle de
	l'engagement. La ligne de vue reste exigée — on provoque qui vous voit."""
	eff = effets or {}
	entrave = (_as_int(eff.get("provocation")) > 0
			   or any(_as_int(eff.get(cle)) > 0 for cle in ETATS_MENTAUX))
	return entrave and not eff.get("degats") and not eff.get("degats_pm")


def capacite_utilisable_exploration(capacite: dict) -> bool:
	"""Une capacité (sort OU compétence) est-elle lançable HORS combat ?

	NON offensive (`soi` ou `allie` — il n'y a pas de monstre à viser) ET au moins un effet
	applicable hors combat : soin ou PM instantanés, ou part à durée.

	⚠️ Six mécaniques sont refusées, toutes pour la même raison — il n'y a **ni round ni
	grille** en exploration : l'INVOCATION (rien pour accueillir la créature), l'INCANTATION
	de plus d'un PA (rien à quoi rattacher un PA reporté), l'ENTRETIEN (rien à prélever,
	aucun tour ne passe), le SAUT (aucune case où atterrir), le LIEN DE VIE (aucun coup à
	rediriger) et l'ÉCHANGE DE PLACE (aucune case à permuter). ⚠️ `cout_pv`, lui, reste applicable : ce n'est qu'un coût, pas une règle de
	tour."""
	cap = capacite or {}
	if (est_invocation(cap) or est_maintenu(cap) or est_incantation_longue(cap)
			or cap.get("mur")):
		return False
	if (cap.get("cible") or CIBLE_DEFAUT) == "ennemi":
		return False
	eff = _vue_indicative(cap.get("effets"))
	if _as_int(eff.get("saut")) > 0 or eff.get("lien_vie") or _as_int(eff.get("echange")) > 0:
		return False
	return _as_int(eff.get("pv")) > 0 or _as_int(eff.get("pm")) > 0 or part_durative(eff)


def sort_utilisable_combat(sort: dict) -> bool:
	"""Éligibilité combat d'un SORT — cf. `capacite_utilisable_combat`, dont ce n'est plus
	qu'un alias nommé. ⚠️ Ce test et celui de `resolve_action` (branche `sort`) sont
	JUMEAUX : ils appellent désormais la même fonction, ils ne peuvent plus diverger."""
	return capacite_utilisable_combat(sort)


def sort_utilisable_exploration(sort: dict) -> bool:
	"""Éligibilité exploration d'un SORT — cf. `capacite_utilisable_exploration`, dont ce
	n'est plus qu'un alias nommé.

	⚠️ Seul `ennemi` est exclu côté cible : un sort `allie` est lançable sur un compagnon
	ou une monture, désigné par le `cible_id` du corps de requête (cf. `_cible_alliee`,
	routers/user.py)."""
	return capacite_utilisable_exploration(sort)


def empiler_effet_sort(character: dict, sort: dict, effets: dict) -> dict | None:
	"""Empile la part à durée (buffs/régén) des effets FUSIONNÉS sur
	character["effets_actifs"] (mute en place, NE SAUVEGARDE PAS). Même forme d'entrée
	que les consommables → tick_effets/caracts_avec_buffs/regen_bonus/chips inchangés.
	⚠️ Relancer le MÊME sort ne cumule pas : `poser_effet` remplace l'entrée précédente
	(seuls les effets du dernier lancement comptent — composants engagés compris)."""
	eff = effets or {}
	if not part_durative(eff):
		return None
	entry = {
		"sort_id": (sort or {}).get("id", ""),
		"nom": (sort or {}).get("nom", "Sort"),
		"icon": (sort or {}).get("icon", "🔮"),
		"buffs": dict(eff.get("buffs") or {}),
		"regen_pv": _as_signed_int(eff.get("regen_pv")),
		"regen_pm": _as_signed_int(eff.get("regen_pm")),
		"esquive": _as_int(eff.get("esquive")),
		"restants": _as_int(eff.get("duree")),
	}
	if _as_int(eff.get("vol")):
		entry["vol"] = 1
	return poser_effet(character, entry)


# ── Apprentissage ────────────────────────────────────────────────────────────────

def cout_apprentissage(sort: dict) -> int:
	"""Coût en points de caractéristique : (niveau du sort + 1) × SORT_COUT_COEFF
	(lecture via le module — la world-var est réassignée à chaud)."""
	return (_as_int((sort or {}).get("niveau")) + 1) * character_stats.SORT_COUT_COEFF


def verifier_apprentissage(character: dict, sort: dict, rules_vocations) -> tuple | None:
	"""Motif de refus `(code_http, message)` d'un apprentissage, ou None s'il est permis.

	Source UNIQUE des règles partagées par `/api/apprendre_sort` et le service PNJ
	`enseignement` : déjà connu, école et niveau, famille exclue, sort à améliorer connu,
	points. Le GRIMOIRE n'en fait pas partie (propre à l'endpoint : un maître enseigne
	sans livre), ni le verrou `enseignement` (propre à l'endpoint aussi)."""
	connus = (character or {}).get("sorts_connus") or []
	if sort["id"] in connus:
		return 422, "Sort déjà connu"
	ecole = magie_de_sort(sort, rules_vocations)
	niveau = niveau_ecole(character, ecole, rules_vocations)
	if niveau is None or niveau < sort["niveau"]:
		return 422, "École de magie non pratiquée ou niveau insuffisant"
	if apprentissage_exclu(sort, (character or {}).get("voc"), rules_vocations):
		return 422, "Votre vocation ne pratique pas ce type de sort"
	if sort.get("ameliore") and sort["ameliore"] not in connus:
		return 422, "Ce sort exige d'en maîtriser d'abord la forme simple"
	cout = cout_apprentissage(sort)
	points = (character or {}).get("attribute_points", 0)
	if points < cout:
		return 422, f"Points insuffisants (besoin {cout}, disponible {points})"
	return None


def etat_enseignement(character: dict, sort: dict | None, rules_vocations) -> dict:
	"""Drapeaux du service PNJ `enseignement` (conditions de dialogue) pour `sort` :
	`enseignement_connu` · `enseignement_prerequis_manquant` · `enseignement_niveau_insuffisant`
	· `enseignement_points_insuffisants` · `enseignement_possible` (aucun refus de
	`verifier_apprentissage`). Sort introuvable ⇒ tous faux."""
	flags = {k: False for k in ("enseignement_connu", "enseignement_prerequis_manquant",
								"enseignement_niveau_insuffisant",
								"enseignement_points_insuffisants", "enseignement_possible")}
	if not sort:
		return flags
	connus = (character or {}).get("sorts_connus") or []
	flags["enseignement_connu"] = sort["id"] in connus
	flags["enseignement_prerequis_manquant"] = bool(sort.get("ameliore")) and sort["ameliore"] not in connus
	niveau = niveau_ecole(character, magie_de_sort(sort, rules_vocations), rules_vocations)
	flags["enseignement_niveau_insuffisant"] = (
		niveau is None or niveau < sort["niveau"]
		or apprentissage_exclu(sort, (character or {}).get("voc"), rules_vocations))
	flags["enseignement_points_insuffisants"] = (
		(character or {}).get("attribute_points", 0) < cout_apprentissage(sort))
	flags["enseignement_possible"] = verifier_apprentissage(character, sort, rules_vocations) is None
	return flags


def appliquer_apprentissage(character: dict, sort: dict) -> None:
	"""Débite les points et inscrit le sort. MUTE, NE SAUVEGARDE PAS.

	Sort qui en AMÉLIORE un autre (`ameliore`) : il prend sa place AU MÊME RANG dans
	`sorts_connus`, dans `sorts_epingles` (si la clé existe) et dans chaque case de la
	barre d'action qui le portait — le joueur retrouve sa Lance là où était son Rayon."""
	character["attribute_points"] = character.get("attribute_points", 0) - cout_apprentissage(sort)
	connus = character.setdefault("sorts_connus", [])
	ancien = sort.get("ameliore")
	if ancien and ancien in connus:
		connus[connus.index(ancien)] = sort["id"]
		if isinstance(character.get("sorts_epingles"), list):
			character["sorts_epingles"] = [sort["id"] if s == ancien else s
										   for s in character["sorts_epingles"]]
		for entree in character.get("slots_actions") or []:
			if isinstance(entree, dict) and entree.get("type") == "sort" and entree.get("ref") == ancien:
				entree["ref"] = sort["id"]
	else:
		connus.append(sort["id"])


def est_grimoire(item_doc) -> bool:
	return bool(item_doc) and item_doc.get("sous_categorie") == "grimoire"


def grimoire_pour(character: dict, sort_id: str, resolve_ref, refs_extra=None) -> dict | None:
	"""Premier grimoire porté (sac puis équipé) qui enseigne `sort_id`
	(item `sous_categorie:"grimoire"` dont le champ `sorts` contient l'id). `refs_extra` :
	références lisibles sans être portées — le coffre d'une bibliothèque chez soi
	(`proprietes.refs_bibliotheque`), fourni par l'appelant."""
	refs = list((character or {}).get("inventaire") or [])
	refs += [ref for ref in ((character or {}).get("slots") or {}).values() if ref]
	refs += list(refs_extra or [])
	for ref in refs:
		doc = resolve_ref(ref)
		if est_grimoire(doc) and sort_id in (doc.get("sorts") or []):
			return doc
	return None


def sorts_connus_docs(character: dict, get_doc) -> list:
	"""Docs normalisés des sorts connus du personnage (ids morts ignorés), puis ceux qu'un
	objet PORTÉ accorde (`pouvoirs_objets`, marqués `accorde_par` = nom de l'objet)."""
	from utils import pouvoirs_objets
	out = []
	connus = list((character or {}).get("sorts_connus") or [])
	for sort_id in connus:
		sort = normaliser_sort(get_doc(sort_id))
		if sort:
			out.append(sort)
	for sort_id, objet in pouvoirs_objets.accordes(character, get_doc, "sort:").items():
		if sort_id in connus:
			continue
		sort = normaliser_sort(get_doc(sort_id))
		if sort:
			out.append({**sort, "accorde_par": objet})
	return out


def sorts_epingles_effectifs(character: dict) -> list:
	"""Sorts d'accès rapide (barre d'icônes en combat), ids ordonnés.

	Champ `sorts_epingles` présent → liste filtrée aux sorts encore connus (ordre
	conservé, y compris vide = choix explicite du joueur). Champ absent (perso
	d'avant la feature ou jamais touché) → **auto-épinglage du premier sort connu**,
	sans migration."""
	character = character or {}
	connus = character.get("sorts_connus") or []
	if "sorts_epingles" in character:
		epingles = character.get("sorts_epingles") or []
		return [s for s in epingles if s in connus]
	return connus[:1]


# ── Écoles de magie (accès par école, pas par vocation) ──────────────────────────
# L'accès aux sorts se fait par ÉCOLE de magie (`magie` du sort, en miroir du `magie`
# de rules:vocations), pas par la vocation. Chaque personnage « pratique » son école
# native (dérivée de sa vocation) ; seules les vocations polyvalentes (lettré) peuvent
# ACHETER la pratique d'autres écoles avec des points de caractéristique. Le niveau de
# l'école native = niveau de la vocation native (vocations_niveaux) ; les écoles achetées
# ont leur propre niveau, stocké dans character["magies_apprises"] = {ecole: niveau}, et
# n'affectent JAMAIS les stats dérivées (anti-exploit).

def _vocations_entries(rules_vocations) -> list:
	"""Entrées de vocation depuis le doc rules:vocations (doc complet OU sa `value` nue).
	Tolère None → liste vide. Source unique de cette normalisation d'entrée."""
	entries = rules_vocations
	if isinstance(rules_vocations, dict):
		entries = rules_vocations.get("value") or []
	return entries or []


def _vocation_magie_map(rules_vocations) -> dict:
	"""Map {id_vocation: ecole} depuis le doc rules:vocations (doc complet OU sa `value`).
	Tolère None (→ map vide) et les vocations sans magie (→ chaîne vide)."""
	out = {}
	for v in _vocations_entries(rules_vocations):
		vid = (v or {}).get("id")
		if vid:
			out[str(vid)] = (str((v or {}).get("magie") or "")).strip()
	return out


def familles_exclues(voc, rules_vocations) -> set:
	"""Familles (cf. FAMILLE_*) que la vocation `voc` ne peut PAS apprendre — champ
	`familles_exclues` de son entrée dans rules:vocations, vide par défaut.

	C'est ce qui permet à une vocation de pratiquer une école SANS en pratiquer tout le
	répertoire : le répurgateur partage la Démonologie du démoniste, mais pas ses
	invocations. Lu à chaque appel (aucune dénormalisation sur le personnage) : retirer
	une exclusion en base rouvre aussitôt l'apprentissage, sans migration."""
	for v in _vocations_entries(rules_vocations):
		if str((v or {}).get("id") or "") == str(voc or ""):
			return {f for f in (str(x).strip() for x in ((v or {}).get("familles_exclues") or [])) if f}
	return set()


def apprentissage_exclu(doc, voc, rules_vocations) -> bool:
	"""Ce sort / cette compétence est-il d'une famille INTERDITE à cette vocation ?

	SOURCE UNIQUE de la règle, partagée par les sorts et les compétences, par les listes
	d'apprenables et par les endpoints qui les valident. Accepte indifféremment un doc brut
	ou sa vue normalisée (les deux portent `famille`). Doc sans famille ⇒ jamais exclu."""
	famille = famille_de(doc)
	return bool(famille) and famille in familles_exclues(voc, rules_vocations)


def ecole_native(voc, rules_vocations) -> str | None:
	"""École de magie de la vocation native, ou None si la vocation n'est pas magique."""
	return _vocation_magie_map(rules_vocations).get(str(voc or ""), "") or None


def magie_de_sort(sort: dict, rules_vocations) -> str | None:
	"""École d'un sort : champ `magie` s'il est présent, sinon fallback dérivé de sa
	`vocation` via rules:vocations (rétro-compat des sorts non ré-importés)."""
	m = (sort or {}).get("magie")
	if m:
		return str(m).strip()
	return _vocation_magie_map(rules_vocations).get(str((sort or {}).get("vocation") or ""), "") or None


def ecoles_de_grimoire(item_doc: dict, get_doc, rules_vocations) -> list:
	"""Écoles de magie enseignées par un grimoire = union des écoles de ses sorts, triée.

	Un grimoire ne porte AUCUNE école en propre : elle vit sur les sorts de son champ
	`sorts`. Un id mort est ignoré, un sort dont l'école n'est pas résoluble (vocation
	non magique) ne contribue rien — un grimoire peut donc légitimement rendre []."""
	if not est_grimoire(item_doc):
		return []
	out = set()
	for sort_id in (item_doc.get("sorts") or []):
		doc = get_doc(sort_id)
		if not doc:
			continue
		if (ecole := magie_de_sort(doc, rules_vocations)):
			out.add(ecole)
	return sorted(out)


def _apprises_actives(character: dict) -> dict:
	"""Écoles ACHETÉES qui ouvrent l'apprentissage : seulement tant que la vocation COURANTE
	est polyvalente (lettré). Un ancien lettré garde ses sorts appris (aucune purge, ils se
	lancent toujours) mais n'apprend plus dans ces écoles — il lui faut revenir au lettré
	(changement de vocation, prix d'un retour). `magies_apprises` reste intact en base."""
	if not peut_apprendre_magie(character):
		return {}
	return (character or {}).get("magies_apprises") or {}


def niveau_ecole(character: dict, ecole, rules_vocations) -> int | None:
	"""Niveau d'une école OUVERTE À L'APPRENTISSAGE pour ce personnage, ou None.
	École native → niveau de la vocation COURANTE ; école achetée → magies_apprises, si la
	vocation courante est polyvalente. ⚠️ Ne gouverne que l'APPRENTISSAGE : un sort connu se
	lance quelle que soit l'école (aucune purge, changement de vocation compris)."""
	character = character or {}
	if not ecole:
		return None
	native = ecole_native(character.get("voc"), rules_vocations)
	if ecole == native:
		return _as_int((character.get("vocations_niveaux") or {}).get(character.get("voc", ""), 0))
	apprises = _apprises_actives(character)
	if ecole in apprises:
		return _as_int(apprises[ecole])
	return None


def magies_pratiquees(character: dict, rules_vocations) -> dict:
	"""{ecole: niveau} des écoles ouvertes à l'apprentissage : native + achetées (lettré)."""
	character = character or {}
	out = {}
	native = ecole_native(character.get("voc"), rules_vocations)
	if native:
		out[native] = _as_int((character.get("vocations_niveaux") or {}).get(character.get("voc", ""), 0))
	for ecole, niv in _apprises_actives(character).items():
		out[str(ecole)] = _as_int(niv)
	return out


def ecoles_du_monde(rules_vocations) -> list:
	"""Toutes les écoles de magie existantes (valeurs `magie` non vides), triées."""
	return sorted({m for m in _vocation_magie_map(rules_vocations).values() if m})


def peut_apprendre_magie(character: dict) -> bool:
	"""Vrai si la vocation du perso est polyvalente (lettré) et peut acheter des écoles."""
	return (character or {}).get("voc") in character_stats.MAGIE_POLYVALENTE_VOCATIONS


def ecoles_achetables(character: dict, rules_vocations) -> list:
	"""Écoles que le perso peut encore acheter (polyvalent uniquement, hors déjà pratiquées)."""
	if not peut_apprendre_magie(character):
		return []
	pratiquees = set(magies_pratiquees(character, rules_vocations))
	return [e for e in ecoles_du_monde(rules_vocations) if e not in pratiquees]


def cout_ecole(niveau) -> int:
	"""Coût en points pour acheter (niveau 0) ou monter une école : (niveau+1) × coeff
	(lecture via le module — world-var réassignée à chaud)."""
	return (_as_int(niveau) + 1) * character_stats.MAGIE_ECOLE_COUT_COEFF


def apprentissage_magies_payload(character: dict, rules_vocations) -> dict:
	"""État des écoles pour l'onglet ⚡ (rendu initial + resync) : écoles pratiquées
	(niveau, native/achetée, coût de montée) et écoles achetables (coût d'achat)."""
	native = ecole_native((character or {}).get("voc"), rules_vocations)
	pratiquees = magies_pratiquees(character, rules_vocations)
	return {
		"peut_apprendre": peut_apprendre_magie(character),
		"native": native,
		"pratiquees": [
			{"ecole": e, "niveau": n, "native": e == native,
			 "montable": e != native, "cout_montee": cout_ecole(n)}
			for e, n in sorted(pratiquees.items())
		],
		"achetables": [{"ecole": e, "cout": cout_ecole(0)}
					   for e in ecoles_achetables(character, rules_vocations)],
	}


def sorts_apprenables(character: dict, find_docs, resolve_ref, rules_vocations, refs_extra=None) -> list:
	"""Sorts achetables par le personnage : école pratiquée (native ou achetée), niveau
	d'école suffisant, famille non exclue par la vocation, pas déjà connu. Chaque entrée est
	enrichie de `cout_points`, `grimoire_ok` (grimoire enseignant porté) et `magie` (école
	résolue)."""
	connus = set((character or {}).get("sorts_connus") or [])
	exclues = familles_exclues((character or {}).get("voc"), rules_vocations)
	from utils.consommables import caracts_avec_buffs
	caracts = caracts_avec_buffs(character or {})
	out = []
	for doc in find_docs({"type": "sort"}) or []:
		sort = normaliser_sort(doc)
		if not sort or sort["id"] in connus:
			continue
		# Sort ENSEIGNÉ par un maître : il ne s'achète pas depuis la fiche.
		if sort["enseignement"]:
			continue
		# Famille interdite à cette vocation : le sort n'apparaît même pas dans la liste
		# (l'endpoint `apprendre_sort` refait le test — la liste n'est pas la garde).
		if sort["famille"] and sort["famille"] in exclues:
			continue
		ecole = magie_de_sort(sort, rules_vocations)
		niv = niveau_ecole(character, ecole, rules_vocations)
		if niv is None or niv < sort["niveau"]:
			continue
		sort["magie"] = ecole
		# Formules à caractéristiques RÉSOLUES pour ce personnage, comme `liste_sorts_payload` :
		# sans quoi un buff à formule (rangé dans `formules`) disparaîtrait de l'étiquette.
		sort = resoudre_temps(sort, caracts)
		sort["effets"] = apercu_effets(sort["effets"], caracts)
		sort["cout_points"] = cout_apprentissage(sort)
		sort["grimoire_ok"] = grimoire_pour(character, sort["id"], resolve_ref, refs_extra) is not None
		out.append(sort)
	out.sort(key=lambda s: (s.get("magie") or "", s["niveau"], s["nom"]))
	return out


def sorts_eligibles_espece(espece: dict, get_doc, find_docs, profil_id=None) -> list:
	"""Pool de sorts éligibles pour un monstre de cette espèce et de ce profil
	(cf. `utils.combat.roll_monster_sorts`).

	Liste nominative `espece['sorts']` PRIORITAIRE si non vide (ids résolus via
	`get_doc`, morts ignorés) ; sinon la carte d'écoles ({école: niveau max}) filtre tous
	les `sort:*` du monde (école dans la carte, niveau ≤ son plafond). Cette carte réunit
	`espece['magies']` et les tags `magie_<école>_<niveau>[_<profil>]` qui s'appliquent à
	`profil_id` (`capacites_monstre.magies_de_tags`) — plafond le plus haut par école,
	écoles comparées par slug (`Élémentaire` ↔ `elementaire`).
	Pas de `rules_vocations` : un sort porte son école en propre (`magie`, cf.
	`magie_de_sort`), le repli par vocation ne concerne que les sorts anciens sans ce
	champ — non pertinent pour un pool d'espèce."""
	# Import local : `capacites_monstre` importe `competences`, qui importe ce module.
	from utils.capacites_monstre import magies_de_tags, slug_ecole
	espece = espece or {}
	nominatifs = [str(s) for s in espece.get("sorts") or [] if s]
	if nominatifs:
		out = []
		for sid in nominatifs:
			sort = normaliser_sort(get_doc(sid))
			if sort:
				out.append(sort)
		return out
	magies: dict = {}
	for ecole, plafond in (espece.get("magies") or {}).items():
		try:
			magies[slug_ecole(ecole)] = max(magies.get(slug_ecole(ecole), 0), int(plafond))
		except (TypeError, ValueError):
			continue
	for ecole, plafond in magies_de_tags(espece.get("tags"), profil_id).items():
		magies[ecole] = max(magies.get(ecole, 0), plafond)
	if not magies:
		return []
	out = []
	for doc in find_docs({"type": "sort"}) or []:
		sort, ecole = _vue_sort_memo(doc, slug_ecole)
		if not sort or not ecole or ecole not in magies:
			continue
		if sort["niveau"] <= magies[ecole]:
			# Copie : la vue mémorisée est partagée entre tous les appelants.
			out.append(dict(sort))
	return out


# Vues normalisées des `sort:*` mémorisées par (_id, _rev), avec le slug de leur école.
# `sorts_eligibles_espece` balaie TOUS les sorts du monde à chaque appel (chaque spécimen,
# chaque potentiel d'espèce de /admin/table) : sans ce cache, `normaliser_sort` dominait
# l'endpoint des potentiels (~100 000 appels pour 200 espèces). `normaliser_sort` ne lit que
# le doc et des constantes de module ; une révision CouchDB est immuable ⇒ jamais périmé.
# Un doc sans `_rev` (test, doc construit en mémoire) n'est pas mémorisé.
_VUES_SORT: dict = {}
_VUES_SORT_MAX = 4096


def _vue_sort_memo(doc, slug_ecole) -> tuple:
	"""`(vue, slug d'école)` d'un doc sort — ⚠️ vue PARTAGÉE : la copier avant de la muter."""
	cle = ((doc or {}).get("_id"), (doc or {}).get("_rev"))
	if not cle[0] or not cle[1]:
		vue = normaliser_sort(doc)
		return vue, (slug_ecole(magie_de_sort(vue, None)) if vue else None)
	hit = _VUES_SORT.get(cle)
	if hit is None:
		vue = normaliser_sort(doc)
		hit = (vue, slug_ecole(magie_de_sort(vue, None)) if vue else None)
		if len(_VUES_SORT) >= _VUES_SORT_MAX:
			_VUES_SORT.clear()
		_VUES_SORT[cle] = hit
	return hit


def sort_de_depart_valide(sort: dict | None, voc, rules_vocations) -> bool:
	"""Ce sort (vue normalisée) peut-il être le sort de départ de la vocation `voc` ?

	SOURCE UNIQUE de la règle, partagée par la liste de la création et par sa validation
	serveur : niveau 0, de l'ÉCOLE NATIVE de la vocation, d'une famille qu'elle peut
	apprendre (un répurgateur ne démarre pas sur une invocation qu'il ne pourrait acheter).
	Deux vocations de même école (druide/chaman) partagent donc la même liste."""
	if not sort or sort["niveau"] != 0:
		return False
	native = ecole_native(voc, rules_vocations)
	return (native is not None and magie_de_sort(sort, rules_vocations) == native
			and not apprentissage_exclu(sort, voc, rules_vocations))


def sorts_depart_par_vocation(find_docs, rules_vocations) -> dict:
	"""Sorts de départ groupés par vocation — choix à la création de personnage :
	{vocation: [{id, nom, icon, description}]}, cf. `sort_de_depart_valide`."""
	sorts = [s for doc in find_docs({"type": "sort"}) or [] if (s := normaliser_sort(doc))]
	out: dict = {}
	for entree in _vocations_entries(rules_vocations):
		voc = entree.get("id")
		lst = [{"id": s["id"], "nom": s["nom"], "icon": s["icon"],
				"description": s["description"]}
			   for s in sorts if sort_de_depart_valide(s, voc, rules_vocations)]
		if lst:
			out[voc] = sorted(lst, key=lambda x: x["nom"])
	return out


# ── Payloads UI ──────────────────────────────────────────────────────────────────

def _composants_payload(sort: dict, character: dict, resolve_ref_doc, caracts: dict) -> list:
	"""Composants avec disponibilité + nom/icône résolus pour l'affichage. Le `bonus` d'un
	consommé comprend son renfort : le joueur lit ce que sa dépense apporte VRAIMENT."""
	out = []
	pct = _pct_renfort(sort)
	renfort = {**renfort_effets(sort.get("effets") or {}, caracts, pct), **_renfort_doc(sort, pct)}
	for c in composants_etat(sort, character):
		doc = resolve_ref_doc(c["item"]) or {}
		out.append({
			"item": c["item"],
			"nom": doc.get("nom", c["item"]),
			"icon": doc.get("icon", "❔"),
			"consomme": c["consomme"],
			"bonus": fusionner_effets(renfort, [c["bonus"]]) if c["consomme"] and pct > 0 else c["bonus"],
			"disponible": c["disponible"],
		})
	return out


def liste_sorts_payload(character: dict, get_doc, contexte: str,
						etat_charge: tuple | None = None, caracts: dict | None = None) -> list:
	"""Sorts connus pour l'UI (rendu initial ET resync après action) : effets de base +
	composants avec disponibilité — le client affiche les bonus et envoie les ids engagés.
	Contexte "combat" : seuls les sorts à part instantanée (sélecteur 🔮). Contexte
	"exploration" : TOUS les sorts connus (onglet ⚡ = catalogue), drapeau `lancable`
	pour les seuls lançables hors combat."""
	# Une SEULE mesure de la charge pour toute la liste : `penalite_porteur` résoudrait
	# l'inventaire à chaque sort, soit autant de lectures base que de sorts connus.
	# ⚠️ `etat_charge` : en COMBAT, la charge vraie est celle du SNAPSHOT (le butin
	# ramassé n'est pas encore dans l'inventaire du doc) — l'appelant la passe, sinon
	# l'étiquette d'une case resterait au tarif d'avant le ramassage.
	# ⚠️ Import PARESSEUX : `charge_magie` tire `consommables`, dont ce module dépend déjà —
	# le charger au niveau module ferait dépendre l'import des sorts de l'ordre.
	from utils import charge_magie
	_ratio, _canal = etat_charge or charge_magie.etat_porteur(character, get_doc)

	def _pen(capa):
		return charge_magie.penalite_finale(_ratio, capa, _canal)

	# Caracts du LANCEUR pour les formules à caractéristiques : celles du SNAPSHOT en
	# combat (l'appelant les passe — buffs de combat compris), sinon celles du doc.
	if caracts is None:
		from utils.consommables import caracts_avec_buffs
		caracts = caracts_avec_buffs(character)

	out = []
	for sort in sorts_connus_docs(character, get_doc):
		if contexte == "combat" and not sort_utilisable_combat(sort):
			continue
		# Entretien et PA d'incantation FORMULÉS, résolus pour ce lanceur (comme la portée).
		temps = resoudre_temps(sort, caracts)
		out.append({
			"lancable": True if contexte == "combat" else sort_utilisable_exploration(sort),
			"sort_id": sort["id"],
			"nom": sort["nom"],
			"icon": sort["icon"],
			"description": sort["description"],
			"niveau": sort["niveau"],
			"cout_pm": sort["cout_pm"],
			# Les deux autres notions de coût, à côté des PM de lancement : le client en
			# tire l'étiquette de la case ET le grisage (un sort maintenu n'est lançable
			# que si l'on peut payer le premier round). Sans elles, un joueur découvrirait
			# la facture APRÈS avoir cliqué.
			"incantation": temps["incantation"],
			"maintien": temps["maintien"],
			"cible": sort["cible"],
			# Portée et effets RÉSOLUS pour ce lanceur (formules à caractéristiques) : le
			# client cible et affiche sans rien calculer (CLAUDE.md §10).
			"portee": portee_effective(sort, caracts),
			# Le client en tire l'étiquette de la case ET l'APERÇU des cases touchées
			# pendant le ciblage (scripts/zones_effet.js) : sans ce champ, un sort de
			# zone se lancerait à l'aveugle.
			"zone": sort["zone"],
			"effets": apercu_effets(sort["effets"], caracts),
			# Bloc `invocation` (ou None) : le client en tire l'étiquette de la case — sans
			# lui, un sort d'invocation s'afficherait sans le moindre effet annoncé, ses
			# `effets` étant vides par construction.
			"invocation": sort["invocation"],
			# Mur chiffré pour CE lanceur (PV, rounds) : étiquette et aperçu des cases.
			"mur": mur_effectif(sort, caracts),
			# CHARGE PORTÉE : le coût et l'entretien RÉELLEMENT facturés ici et maintenant,
			# à côté de leur base. Le client affiche « 12 → 14 PM » et grise sur l'effectif :
			# sans ces clés il proposerait un sort au tarif à vide que le serveur refuserait.
			"sensibilite_charge": sort["sensibilite_charge"],
			"cout_pm_effectif": charge_magie.cout_pm_effectif(sort["cout_pm"], _pen(sort)),
			"maintien_effectif": charge_magie.maintien_effectif(temps["maintien"], _pen(sort)),
			"composants": _composants_payload(sort, character, get_doc, caracts),
			# Pouvoir d'un objet porté (🏆) : nom de l'objet, sinon None (sort appris).
			"accorde_par": sort.get("accorde_par"),
		})
	return out
