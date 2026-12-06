"""Coût en PM d'une capacité active — évaluateur COMMUN aux compétences et aux sorts (pur).

Décisions de l'Auteur (06/12/2026) :
  · cout_pm = base du niveau × coefficient de FORME × prime de FAMILLE × rapport au standard ;
  · rapport = MOYENNE, à poids égaux, des rapports montant / standard de CHAQUE effet mesuré
    (dégâts, soin, malus, buff, poison, durée, drain, saut…), borné à [×0,5 ; ×2] ;
    un coût payé par le lanceur (`cout_pv`) compte à l'envers ;
  · montant = moyenne des dés à la caract de référence 30 + 4 × niveau (celle de la
    conversion en formules, dev/gen_competences_caracteristiques.py) ;
  · composants d'un sort hors calcul (payés en matière) ; incantation longue sans remise ;
  · niveau 0 = standards du niveau 1 × 0,8 ;
  · sans forme reconnue, avec un effet NON mesurable (invocation, vol, contrôle,
    provocation… : `non_mesures`), ou maintenue hors posture (le coût est l'entretien) :
    AUCUN coût proposé (`evaluer` rend None) — l'appelant garde le coût actuel ;
  · un coût en PV payé par le lanceur compte à l'envers, quelle que soit la forme.

`ECHELLE` est la source des standards ET des valeurs de dev/gen_competences_1_10.py, qui
l'importe : une compétence générée est donc toujours à son standard (rapport 1),
verrouillé par tests/test_cout_pm.py.
"""

import re

from utils.sorts import CARACTS_FORMULE, resoudre_notation

# ── Échelle par niveau (index = niveau − 1) ──────────────────────────────────────────
ECHELLE = {
	"pm":           [10, 12, 15, 18, 21, 25, 29, 33, 37, 40],
	"des":          ["1D8+3", "2D6+3", "2D8+3", "2D8+5", "3D8+4", "3D8+6", "3D10+7",
					 "4D10+6", "4D10+9", "5D10+12"],
	# frappe qui se paie en PV, ou s'arme plusieurs tours : un cran au-dessus
	"des_fort":     ["2D6+4", "2D8+4", "3D6+6", "3D8+5", "3D8+8", "4D8+6", "4D10+6",
					 "4D10+10", "5D10+10", "6D10+12"],
	# décote de zone : petite −25 %, moyenne −40 %, large −50 %
	"des_petite":   ["1D6+2", "1D8+3", "2D6+3", "2D6+5", "2D8+5", "3D6+6", "3D8+5",
					 "3D8+8", "3D10+8", "4D10+8"],
	"des_moyenne":  ["1D6+1", "1D6+3", "1D8+4", "2D6+3", "2D6+5", "2D8+4", "2D8+6",
					 "3D8+4", "3D8+6", "3D10+6"],
	"des_large":    ["1D4+1", "1D6+2", "1D8+2", "1D8+4", "2D6+3", "2D6+5", "2D8+4",
					 "2D8+6", "3D8+4", "3D8+7"],
	# dés d'une frappe qui porte surtout une entrave ou un poison
	"des_entrave":  ["1D4", "1D6", "1D6+1", "1D8", "1D8+2", "2D6+2", "2D6+4", "2D8+2",
					 "2D8+4", "3D8+2"],
	"siphon":       ["1D6", "1D6+1", "1D8+1", "2D6", "2D6+1", "2D6+2", "2D8", "2D8+1",
					 "2D8+2", "3D8"],
	"buff":         [8, 9, 10, 12, 13, 14, 16, 17, 18, 20],
	"malus":        [6, 7, 8, 9, 10, 12, 13, 14, 15, 16],
	"duree":        [3, 3, 3, 3, 4, 4, 4, 4, 5, 5],
	"poison":       [3, 3, 4, 4, 5, 5, 6, 6, 7, 8],
	"poison_pm":    [2, 2, 3, 3, 3, 4, 4, 4, 5, 5],
	"soin":         [16, 18, 20, 23, 26, 30, 34, 38, 42, 45],
	"regen":        [2, 2, 2, 3, 3, 3, 4, 4, 5, 5],
	"pm_allie":     [8, 10, 12, 14, 16, 18, 20, 22, 24, 26],
	"posture_pm":   [6, 7, 8, 9, 10, 12, 13, 15, 16, 18],
	"posture_tour": [2, 2, 3, 3, 3, 4, 4, 5, 5, 6],
	"drain":        [25, 25, 30, 30, 30, 35, 35, 35, 40, 40],
	"saut":         [2, 2, 3, 3, 3, 4, 4, 4, 5, 5],
	"cout_pv":      [4, 5, 6, 7, 8, 9, 10, 12, 13, 15],
	"esquive":      [6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
	# passives neuves : petites, elles s'additionnent toutes
	"p_pts":        [2, 2, 3, 3, 3, 4, 4, 4, 5, 5],
	"p_esquive":    [3, 3, 4, 4, 5, 5, 6, 6, 7, 8],
	"p_furtivite":  [4, 5, 6, 7, 8, 9, 10, 11, 12, 14],
}

# ── Barème (Auteur, 06/12/2026) ───────────────────────────────────────────────────────
# Zone offensive selon sa TAILLE : petite (rectangle 1×3, cercle r1, cône 2) · moyenne
# (carré r1, cercle r2, cône 3) · large (carré r2, cercle r3+, cône 4). Aucune zone ne
# touche les alliés (hors `tir_ami`) : chaque cible de plus est un gain pur.
COEF_PM = {"rituel": 1.3, "drain": 1.15, "sang": 0.8, "cri": 1.3, "soin_zone": 1.3}
COEF_PM_ZONE = {"petite": 1.2, "moyenne": 1.35, "large": 1.5}
PRIME_FAMILLE = {"competence": 1.0, "sort": 1.25}   # sorts : `PM_FACTEUR` de gen_sorts_migres
RAPPORT_MIN, RAPPORT_MAX = 0.5, 2.0
NIVEAU_0 = 0.8   # niveau 0 = standards du niveau 1 × 0,8


def taille_zone(zone):
	"""`petite` / `moyenne` / `large` d'une zone — None sans zone."""
	if not zone:
		return None
	forme = zone.get("forme")
	if forme == "rectangle":
		return "petite" if zone.get("longueur", 1) * zone.get("largeur", 1) <= 3 else "moyenne"
	if forme == "cone":
		return {2: "petite", 3: "moyenne"}.get(zone.get("longueur"), "large")
	rayon = zone.get("rayon", 1)
	if forme == "carre":
		return "moyenne" if rayon <= 1 else "large"
	return {1: "petite", 2: "moyenne"}.get(rayon, "large")   # cercle


def coef_pm(forme, champs):
	"""Coefficient de forme d'une active (1.0 par défaut) ; `champs` porte `cible` et `zone`."""
	if forme in COEF_PM:
		return COEF_PM[forme]
	if champs.get("cible") == "ennemi" and champs.get("zone"):
		return COEF_PM_ZONE[taille_zone(champs["zone"])]
	return 1.0


# ── Montants ──────────────────────────────────────────────────────────────────────────

def caracts_reference(niveau):
	return {c: 30 + 4 * max(0, niveau) for c in CARACTS_FORMULE}


def moyenne(valeur, niveau):
	"""Valeur MOYENNE d'un nombre, de dés (`3D10+7`) ou d'une formule (`2D8+{Ag/12}`) à la
	caract de référence du niveau. Signée : `-3-{Int/10}` est négatif."""
	if isinstance(valeur, bool) or valeur is None:
		return 0.0
	if isinstance(valeur, (int, float)):
		return float(valeur)
	texte = resoudre_notation(str(valeur), caracts_reference(niveau)).replace(" ", "")
	total = 0.0
	for signe, terme in re.findall(r"([+-]?)([^+-]+)", texte):
		m = re.fullmatch(r"(\d*)[dD](\d+)", terme)
		try:
			v = int(m.group(1) or 1) * (int(m.group(2)) + 1) / 2 if m else float(terme)
		except ValueError:
			continue
		total += -v if signe == "-" else v
	return total


def echelle(cle, niveau):
	"""Valeur MOYENNE de l'échelle au niveau (dés moyennés) ; 0 → niveau 1 × NIVEAU_0,
	au-delà de 10 → niveau 10."""
	serie = ECHELLE[cle]
	v = moyenne(serie[min(max(niveau, 1), len(serie)) - 1], max(niveau, 1))
	return v * NIVEAU_0 if niveau <= 0 else v


def _buff_max(buffs, niveau, signe):
	"""Plus fort buff (signe +1) ou malus (−1) d'un bloc `buffs` — la 1ʳᵉ caract du générateur."""
	vals = [moyenne(v, niveau) * signe for v in (buffs or {}).values()]
	vals = [v for v in vals if v > 0]
	return max(vals) if vals else 0.0


# ── Formes et standards ───────────────────────────────────────────────────────────────

def _incantation_longue(doc):
	inc = doc.get("incantation", 1)
	return isinstance(inc, str) or (inc or 1) > 1


def forme_de(doc):
	"""Forme d'une active déduite de ses champs (même nom que l'archétype du générateur), ou
	None (invocation, contrôle pur…)."""
	if doc.get("invocation"):
		return None
	e = doc.get("effets") or {}
	cible = doc.get("cible")
	malus = any(moyenne(v, 1) < 0 for v in (e.get("buffs") or {}).values())
	if cible == "ennemi":
		if e.get("degats_pm"):
			return "siphon"
		if moyenne(e.get("regen_pv"), 1) < 0:
			return "poison"
		if moyenne(e.get("regen_pm"), 1) < 0:
			return "poison_pm"
		if malus:
			return "entrave"
		if not e.get("degats"):
			return None
		if e.get("drain_pv"):
			return "drain"
		if e.get("cout_pv"):
			return "sang"
		if _incantation_longue(doc):
			return "rituel"
		return "zone" if doc.get("zone") else "frappe"
	if cible not in ("soi", "allie"):
		return None
	if e.get("pv") or e.get("soin"):
		return "soin_zone" if doc.get("zone") else "soin"
	if moyenne(e.get("regen_pv"), 1) > 0:
		return "regen_allie"
	if e.get("pm"):
		return "pm_allie"
	if e.get("saut"):
		return "saut"
	if e.get("esquive"):
		return "esquive_soi"
	if _buff_max(e.get("buffs"), 1, 1) > 0:
		if cible == "soi" and doc.get("maintien") and not doc.get("zone"):
			return "posture"
		if cible == "soi" and doc.get("zone"):
			return "cri"
		return "buff_soi" if cible == "soi" else "buff_allie"
	return None


def _std_des(forme, doc, n):
	if forme == "zone":
		return echelle("des_" + taille_zone(doc["zone"]), n)
	cle = {"frappe": "des", "drain": "des", "sang": "des_fort", "rituel": "des_fort"}.get(forme, "des_entrave")
	return echelle(cle, n)


def mesures(doc):
	"""[(effet, montant, standard, inverse)] des effets MESURÉS d'une active, selon sa forme."""
	forme, n = forme_de(doc), doc.get("niveau") or 0
	if forme is None:
		return []
	e = doc.get("effets") or {}
	m = []

	def ajoute(cle, montant, standard, inverse=False):
		if montant and standard:
			m.append((cle, abs(montant), standard, inverse))

	duree = lambda plus=0: ajoute("duree", moyenne(e.get("duree"), n), echelle("duree", n) + plus)
	buffs = lambda std: ajoute("buffs", _buff_max(e.get("buffs"), n, 1), std)
	if forme in ("frappe", "drain", "sang", "rituel", "zone", "entrave", "poison", "poison_pm", "siphon"):
		ajoute("degats", moyenne(e.get("degats"), n), _std_des(forme, doc, n))
	if forme == "sang":
		ajoute("cout_pv", moyenne(e.get("cout_pv"), n), echelle("cout_pv", n), inverse=True)
	elif forme == "drain":
		ajoute("drain_pv", moyenne(e.get("drain_pv"), n), echelle("drain", n))
	elif forme == "entrave":
		ajoute("buffs", _buff_max(e.get("buffs"), n, -1), echelle("malus", n))
		duree()
	elif forme == "poison":
		ajoute("regen_pv", moyenne(e.get("regen_pv"), n), echelle("poison", n))
		duree()
	elif forme == "poison_pm":
		ajoute("regen_pm", moyenne(e.get("regen_pm"), n), echelle("poison_pm", n))
		duree()
	elif forme == "siphon":
		ajoute("degats_pm", moyenne(e.get("degats_pm"), n), echelle("siphon", n))
	elif forme == "buff_soi":
		buffs(echelle("buff", n))
		duree(1)
	elif forme == "buff_allie":
		buffs(echelle("buff", n))
		duree()
	elif forme == "esquive_soi":
		ajoute("esquive", moyenne(e.get("esquive"), n), echelle("esquive", n))
		buffs(echelle("buff", n) // 2)
		duree()
	elif forme == "posture":
		buffs(echelle("buff", n) + 3)
	elif forme == "cri":
		buffs(round(echelle("buff", n) * 0.7))
		duree()
	elif forme == "soin":
		ajoute("pv", moyenne(e.get("pv") or e.get("soin"), n), echelle("soin", n))
	elif forme == "soin_zone":
		ajoute("pv", moyenne(e.get("pv") or e.get("soin"), n), round(echelle("soin", n) * 0.6))
	elif forme == "regen_allie":
		ajoute("regen_pv", moyenne(e.get("regen_pv"), n), echelle("regen", n))
		duree(1)
	elif forme == "pm_allie":
		ajoute("pm", moyenne(e.get("pm"), n), echelle("pm_allie", n))
	elif forme == "saut":
		ajoute("saut", moyenne(e.get("saut"), n), echelle("saut", n))
	# Un coût payé en PV par le lanceur, quelle que soit la forme, rend la capacité moins chère.
	if e.get("cout_pv") and forme != "sang":
		ajoute("cout_pv", moyenne(e.get("cout_pv"), n), echelle("cout_pv", n), inverse=True)
	return m


# Clés lues avec un autre effet (`soin` = `pv`) ou qui ne portent pas de montant propre.
_CLES_ANNEXES = {"duree", "drain_max", "soin", "pv"}


def non_mesures(doc):
	"""Effets d'une active que le barème ne sait pas mesurer (vol, contrôle, provocation…).
	Non vide ⇒ aucun coût proposé : prix de l'effet principal inconnu."""
	cles = set(doc.get("effets") or {}) - _CLES_ANNEXES
	mesurees = {cle for cle, *_ in mesures(doc)}
	return sorted(cles - mesurees)


def rapport(doc):
	"""Moyenne des rapports montant / standard, bornée — None sans effet mesuré."""
	m = mesures(doc)
	if not m or non_mesures(doc):
		return None
	# Entretien par round (hors posture, qui a son échelle) : le vrai coût n'est pas au lancement.
	if doc.get("maintien") and forme_de(doc) != "posture":
		return None
	r = sum((s / v) if inv else (v / s) for _cle, v, s, inv in m) / len(m)
	return min(RAPPORT_MAX, max(RAPPORT_MIN, r))


def evaluer(doc, famille):
	"""Coût en PM d'une active selon le barème, ou None (aucun effet mesurable : l'appelant
	garde le coût actuel). `famille` : "competence" ou "sort"."""
	r = rapport(doc)
	if r is None:
		return None
	forme, n = forme_de(doc), doc.get("niveau") or 0
	base = echelle("posture_pm" if forme == "posture" else "pm", n)
	coef = 1.0 if forme == "posture" else coef_pm(forme, doc)
	return max(1, round(base * coef * PRIME_FAMILLE[famille] * r))
