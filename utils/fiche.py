# utils/fiche.py
# Source UNIQUE du contenu de la fiche de personnage (onglets Stats / Inventaire /
# Compétences). Le même bloc sert deux consommateurs :
#   - la page /play, pour le personnage principal (contexte Jinja) ;
#   - GET /api/groupe/compagnon/{id}, pour un compagnon — un doc `aventurier:*` est un
#     miroir du character, tous ces helpers s'y appliquent tels quels.
# Sans ce module, la fiche d'un compagnon serait une copie des ~10 appels de /play,
# vouée à diverger au premier onglet ajouté.
#
# Logique pure (DB injectée), ne sauvegarde jamais.

from models import character_stats
from models.character_stats import (
	BaseStats, compute_derived_stats, compute_stat_cap, compute_character_level,
	xp_seuil_niveau,
)
from utils.characters import sync_equipment_bonus, charge_max_of, resolve_item_ref
from utils import consommables
from utils import charge_magie
from utils import sorts as sorts_util
from utils import competences as competences_util
from utils import palier_vocation
from utils import slots_actions
from utils import proprietes
from utils import combat as combat_util


CARACTS = ["V", "F", "R", "Ag", "Vol", "Int", "Cha", "Ch"]


def race_de(character: dict, get_doc_fn) -> dict:
	"""Doc de race du personnage ({} si introuvable)."""
	races = get_doc_fn("rules:races") or {}
	return next(
		(r for r in (races.get("value") or []) if r.get("id") == character.get("race")),
		None,
	) or {}


def stat_caps(character: dict, race: dict) -> dict:
	"""Plafonds par caractéristique. Calculés sur les caracts BRUTES (un buff ne doit
	jamais ouvrir de plafond — anti-exploit, cf. spend_xp)."""
	stats_cur = character.get("caracteristiques_current", {})
	return {
		code: compute_stat_cap(
			stat_key=code,
			stats_max=race.get("stats_max", {}),
			nb_max_accessibles=race.get("nb_max_accessibles", 3),
			current_stats=stats_cur,
			max_bonus=race.get("max_bonus"),
			max_bonus_used=character.get("max_bonus_used"),
		)
		for code in CARACTS
	}


def derived_de(character: dict) -> dict:
	"""Dérivées avec TOUS les buffs (équipement, passives, effets actifs), sauf la charge
	max — elle reste brute, c'est la limite réellement appliquée par la garde de surcharge
	(`charge_max_of`), donc celle qu'affichent la jauge et la ligne « Charge max »."""
	eq = sync_equipment_bonus(character)
	buffs = consommables.caracts_avec_buffs(character)
	base = BaseStats(
		v=buffs.get("V", 0), f=buffs.get("F", 0), r=buffs.get("R", 0), ag=buffs.get("Ag", 0),
		vol=buffs.get("Vol", 0), int_=buffs.get("Int", 0), cha=buffs.get("Cha", 0), ch=buffs.get("Ch", 0),
	)
	voc_niveau = character.get("vocations_niveaux", {}).get(character.get("voc", ""), 0)
	derived = compute_derived_stats(base=base, niveau=voc_niveau, equipment=eq)
	out = derived.model_dump()
	out["charge_max"] = charge_max_of(character)
	return derivees_affichees(character, out)


def derivees_affichees(character: dict, derived: dict) -> dict:
	"""Complète un `DerivedStats.model_dump()` de ce que la fiche affiche EN PLUS — SOURCE
	UNIQUE des trois sites qui renvoient `derived_stats` (`derived_de`, `spend_xp`,
	equip/unequip) : dégâts par arme (`avec_degats_par_arme`), ESQUIVE, actions par tour,
	régén du tour et aide à la canalisation.

	`defense_physique` = Ag (bufée) + bonus d'esquive — la difficulté qu'oppose le
	personnage à un jet PHYSIQUE (cc/cd), même somme que `combat._defense_physique` sur le
	snapshot. Hors combat, l'aura d'un compagnon compte (comme pour les caracts de la fiche) ;
	en combat elle devient positionnelle. `esquive_bonus` : la part hors Ag, pour l'infobulle.
	⚠️ Pas dans `DerivedStats` : le bonus vient des passives et effets actifs, que
	`compute_derived_stats` ne voit pas. Mute et rend."""
	caracts = consommables.caracts_avec_buffs(character)
	ag = max(0, int(caracts.get("Ag", 0) or 0))
	bonus = consommables.esquive_bonus(character)
	derived["esquive_bonus"] = bonus
	derived["defense_physique"] = ag + bonus
	# Actions par tour : même formule que le snapshot de combat, sur les caracts bufées.
	derived["actions_tour"] = combat_util._compute_actions_max(
		ag, max(0, int(caracts.get("V", 0) or 0)))
	derived["regen_pv_tour"], derived["regen_pm_tour"] = consommables.regen_par_tour(character)
	# Aide à la canalisation PLAFONNÉE (ce que `charge_magie.modificateur_de` applique
	# réellement) ; 0 ⇒ la fiche masque la ligne.
	derived["canalisation"] = min(int(character_stats.CANALISATION_REDUCTION_MAX),
								  max(0, consommables.canalisation_bonus(character)))
	avec_degats_par_arme(character, derived)
	derived["detail"] = derivees_detail(character, derived)
	derived.pop("degats_par_arme", None)
	return derived


# ── Origine des dérivées (bulle d'aide de la fiche) ──────────────────────────────

_NOTE_DEGATS = ("Dés de l'arme : dés de dégâts propres à l'arme — ceux de son modèle et ceux "
				"qu'ajoutent sa matière et ses qualités (mithril, démoniaque…). Bonus fixe : ce "
				"qu'elle ajoute au total du jet.")

# Champ d'`EquipmentBonus.derivees_sources` lu par chaque dérivée.
_CHAMP_OBJET = {
	"pv_max": "pv", "pm_max": "pm", "initiative": "initiative", "pa": "pa",
	"cc": "cc", "cc_lourde": "cc", "cc_equilibree": "cc", "cc_deux_armes_affiche": "cc", "cd": "cd",
	"degats_cc": "degats", "degats_cd": "degats", "defense_physique": "esquive",
	"regen_pv_tour": "regen_pv", "regen_pm_tour": "regen_pm", "canalisation": "canalisation",
}
# Champ des passives / effets à durée / auras (format `consommables`) par dérivée.
_CHAMP_EFFET = {
	"defense_physique": "esquive", "regen_pv_tour": "regen_pv",
	"regen_pm_tour": "regen_pm", "canalisation": "canalisation",
}
# Caractéristiques lues par chaque dérivée (rappel de leur part modifiée).
_CARACTS_DE = {
	"pv_max": ("R", "F"), "pm_max": ("Vol", "Int"), "initiative": ("Ag", "V"),
	"deplacement": ("V",), "cc": ("F", "Ag"), "cc_lourde": ("F", "Ag"),
	"cc_equilibree": ("F", "Ag"), "cc_deux_armes_affiche": ("F", "Ag"), "cd": ("Ag", "V"),
	"pa": ("R",), "pm_def": ("Vol", "Int"), "toucher_magique": ("Int", "Vol"),
	"degats_cc": ("F",), "degats_cd": ("Ag",), "defense_physique": ("Ag",),
	"actions_tour": ("Ag", "V"), "regen_pv_tour": ("R",), "regen_pm_tour": ("Vol",),
}


def _sources_effets(character: dict, champ: str) -> list:
	"""Passives (agrégat), effets à durée et auras qui portent `champ` (esquive, régén,
	canalisation). Entre effets à durée, seul le meilleur (et, pour la régén, le pire malus)
	compte — mêmes règles que `consommables.cumul_effets` ; les autres sont dits ignorés."""
	sources = []
	passif = consommables._as_signed_int(
		consommables.competences_bonus_resolu(character).get(champ))
	if passif:
		sources.append({"origine": "competence", "nom": "Compétences passives", "icon": "✨",
						"delta": passif, "actif": True})
	temporaires = []
	for origine, eff in consommables._sources_de_buffs_detaillees(character):
		if origine in consommables.ORIGINES_TEMPORAIRES:
			v = consommables._as_signed_int(eff.get(champ))
			if v:
				temporaires.append((origine, eff, v))
	meilleur = max([v for *_, v in temporaires if v > 0], default=None)
	pire = min([v for *_, v in temporaires if v < 0], default=None)
	vus = set()
	for origine, eff, v in temporaires:
		borne = meilleur if v > 0 else pire
		actif = v == borne and (v > 0) not in vus
		if actif:
			vus.add(v > 0)
		sources.append({"origine": origine, "nom": eff.get("nom", "?"),
						"icon": eff.get("icon", "✨"), "delta": v, "actif": actif})
	return sources


def derivees_detail(character: dict, derived: dict) -> dict:
	"""Origine de chaque dérivée affichée par la fiche : {clé: {termes, sources, caracts,
	note}} — le pendant de `consommables.caracts_detail`, servi DANS `derived_stats`.

	- `termes` = [{lib, val}] : la formule chiffrée ; pour une dérivée numérique leur somme
	  vaut la valeur affichée (verrouillé par tests/test_fiche_derivees_detail.py) ;
	- `sources` = [{origine, nom, icon, delta, actif}] : qui apporte la part hors
	  caractéristiques (objet porté, passive, effet, aura) ;
	- `caracts` = [{code, base, total}] : caractéristiques lues qui sont elles-mêmes
	  modifiées (leur détail est dans la bulle de la caractéristique) ;
	- `note` : la règle en clair quand la formule ne suffit pas.
	Fonction PURE : lit les agrégats déjà dénormalisés (`equipment_bonus`, passives)."""
	c = consommables.caracts_avec_buffs(character)
	brut = (character or {}).get("caracteristiques_current") or {}
	g = lambda k: max(0, int(c.get(k, 0) or 0))
	V, F, R, Ag, Vol, Int = g("V"), g("F"), g("R"), g("Ag"), g("Vol"), g("Int")
	eq = (character or {}).get("equipment_bonus") or {}
	e = lambda k: int(eq.get(k, 0) or 0)
	fac = character_stats.facteur_degats_armure()
	objets = lambda k: [{"lib": "Objets", "val": e(k)}] if e(k) else []
	# Deux armes : un jet par arme, chacune avec SES dés (`fiche.avec_degats_par_arme`).
	par_arme = derived.get("degats_par_arme") or []
	# Bonus de précision des armes autres que celle de la main droite : hors des lignes CàC.
	armes_secondes = [a["label"] for a in par_arme[1:]]
	cc_objets = e("cc_bonus") - (par_arme[0]["bonus_cc_autres"] if par_arme else 0)

	def precision(typo):
		wf, wag = character_stats.TYPOLOGIE_CC[typo]
		return ([{"lib": f"(F {F} × {wf} + Ag {Ag} × {wag}) ÷ 4",
				  "val": character_stats.precision_typologie(F, Ag, typo)}]
				+ ([{"lib": "Objets", "val": cc_objets}] if cc_objets else []))

	def degats(code, val, des=None, plat=None, force=True):
		"""Termes d'UN jet de dégâts : part de la caract (si elle revient à ce jet), puis les
		dés et le bonus fixe de l'arme (ou, sans `des`/`plat`, de tout l'équipement)."""
		t = []
		if force:
			t += [{"lib": f"Dé de {code} {val}", "val": f"1D{character_stats._caract_to_dice_(val)}"},
				  {"lib": f"Bonus de {code} : {code} {val} ÷ {fac}", "val": val // fac}]
		des = character_stats.grouper_des(eq.get("degats_dice", "") if des is None else des)
		plat = e("degats_bonus") if plat is None else plat
		if des:
			t.append({"lib": "Dés de l'arme", "val": des})
		if plat:
			t.append({"lib": "Bonus fixe de l'arme", "val": plat})
		return t

	groupes_cc = [{"titre": f"{a['label']} → {a['notation']}",
				   "termes": degats("F", F, a["des"], a["plat"], a["force"])
				   + ([] if a["force"] else [{"lib": "Seconde arme : sans la part de la Force"}])}
				  for a in par_arme]

	# Précision à deux armes : un calcul par arme, qui retombe sur « D x / G y » — formule de
	# SA typologie, objets portés hors armes, son propre bonus (celui de l'autre arme ne compte
	# pas), malus de seconde arme (`combat.coups_du_profil`).
	def precision_arme(a):
		t = precision(a["typologie"])[:1]
		hors_armes = e("cc_bonus") - a["bonus_cc"] - a["bonus_cc_autres"]
		if hors_armes:
			t.append({"lib": "Objets portés (hors armes)", "val": hors_armes})
		if a["bonus_cc"]:
			t.append({"lib": "Bonus de précision de l'arme", "val": a["bonus_cc"]})
		reste = a["precision"] - sum(x["val"] for x in t)
		if reste:
			t.append({"lib": "Seconde arme : malus", "val": reste})
		return t
	groupes_cc_deux = [{"titre": f"{'Main droite' if i == 0 else 'Main gauche'} — {a['label']} → "
								 f"{a['precision']}", "termes": precision_arme(a)}
					   for i, a in enumerate(par_arme)]

	esq = derived.get("esquive_bonus", 0) or 0
	regen = consommables.regen_bonus(character)
	termes = {
		"pv_max": [{"lib": f"R {R} × 3", "val": R * 3}, {"lib": f"F {F}", "val": F}] + objets("pv"),
		"pm_max": [{"lib": f"Vol {Vol} × 2", "val": Vol * 2},
				   {"lib": f"Int {Int} × 2", "val": Int * 2}] + objets("pm"),
		"initiative": [{"lib": f"(Ag {Ag} + V {V} × 20) ÷ 3", "val": (Ag + V * 20) // 3}]
					  + objets("initiative"),
		"deplacement": [{"lib": f"V {V} (1 au moins)", "val": max(1, V)}],
		"cc_lourde": precision("lourde"), "cc_equilibree": precision("equilibree"),
		"cc": precision("legere"),
		"cd": [{"lib": f"(Ag {Ag} × 3 + V {V} × 10) ÷ 4", "val": (Ag * 3 + V * 10) // 4}]
			  + objets("cd_bonus"),
		"pa": [{"lib": f"R {R} ÷ {fac}", "val": R // fac}] + objets("pa"),
		"defense_physique": [{"lib": f"Ag {Ag}", "val": Ag}]
							+ ([{"lib": "Bonus d'esquive", "val": esq}] if esq else []),
		"pm_def": [{"lib": f"Vol {Vol} ÷ 2", "val": Vol // 2}, {"lib": f"Int {Int} ÷ 4", "val": Int // 4}],
		"toucher_magique": [{"lib": f"(Int {Int} × 3 + Vol {Vol}) ÷ 4", "val": (Int * 3 + Vol) // 4}],
		"degats_cc": degats("F", F), "degats_cd": degats("Ag", Ag),
		"actions_tour": [{"lib": f"⌈Ag {Ag} ÷ 40 + V {V} ÷ 2⌉ (1 au moins)",
						  "val": combat_util._compute_actions_max(Ag, V)}],
		"regen_pv_tour": [{"lib": f"⌈R {R} ÷ 20⌉", "val": -(-R // 20)}]
						 + ([{"lib": "Bonus de régénération", "val": regen[0]}] if regen[0] else []),
		"regen_pm_tour": [{"lib": f"⌈Vol {Vol} ÷ 20⌉", "val": -(-Vol // 20)}]
						 + ([{"lib": "Bonus de régénération", "val": regen[1]}] if regen[1] else []),
		"canalisation": [{"lib": "Aides cumulées (plafonnées à "
							f"{int(character_stats.CANALISATION_REDUCTION_MAX)} %)",
						  "val": derived.get("canalisation", 0)}],
		"charge_max": [{"lib": f"F {int(brut.get('F', 0) or 0)} (sans bonus) × 5",
						"val": derived.get("charge_max", 0)}],
		"cc_deux_armes_affiche": [],
	}
	notes = {
		"deplacement": "Cases par tour de combat ; au-delà de la moitié de la charge max, divisé par deux.",
		"actions_tour": "Actions par tour de combat.",
		"defense_physique": "Difficulté à vous toucher au corps à corps et à distance. "
							"La magie se résout sur la défense magique.",
		"pm_def": "Difficulté opposée aux sorts qui vous visent.",
		"toucher_magique": "Précision de vos sorts, opposée à la défense magique de la cible.",
		"cc": "Armes légères, mains nues et attaques naturelles.",
		"canalisation": "Part retranchée à la pénalité de charge sur le lancement des sorts.",
		"charge_max": "Les bonus de Force n'augmentent jamais la charge portable.",
		"cc_deux_armes_affiche": "Précision du bras droit / du bras gauche "
								 "(malus de seconde arme, typologies).",
		"degats_cc": ("Deux armes en main : un jet par arme. " if par_arme else "") + _NOTE_DEGATS,
		"degats_cd": _NOTE_DEGATS,
		"pa": "Seule la pièce qui couvre la zone frappée protège ; l'armure naturelle et le "
			  "bouclier protègent partout.",
	}
	objets_nommes = eq.get("derivees_sources") or []
	out = {}
	for cle, t in termes.items():
		sources = []
		champ = _CHAMP_OBJET.get(cle)
		if champ:
			for s in objets_nommes:
				v = s.get(champ)
				if champ == "degats" and s.get("degats_dice"):
					v = f"+{character_stats.grouper_des(s['degats_dice'])}" + (f"{int(v):+d}" if v else "")
				if v:
					sources.append({"origine": "equipement", "nom": s.get("nom", "?"),
									"icon": s.get("icon", "⚔"), "delta": v, "actif": True})
		if cle in character_stats.CLE_PRECISION_TYPOLOGIE.values():
			# Une source par arme secondaire, la DERNIÈRE de ce nom (deux armes identiques :
			# celle de la main droite reste dite).
			for nom in armes_secondes:
				i = next((j for j in range(len(sources) - 1, -1, -1)
						  if sources[j]["nom"] == nom), None)
				if i is not None:
					sources.pop(i)
		if cle in _CHAMP_EFFET:
			sources += _sources_effets(character, _CHAMP_EFFET[cle])
		caracts = [{"code": k, "base": int(brut.get(k, 0) or 0), "total": g(k)}
				   for k in _CARACTS_DE.get(cle, ()) if g(k) != int(brut.get(k, 0) or 0)]
		out[cle] = {"termes": t, "sources": sources, "caracts": caracts, "note": notes.get(cle)}
	if groupes_cc_deux and derived.get("cc_deux_armes_affiche"):
		out["cc_deux_armes_affiche"]["groupes"] = groupes_cc_deux
		# Les armes sont dites dans leur groupe : ne restent que les autres objets.
		armes = {a["label"] for a in par_arme}
		out["cc_deux_armes_affiche"]["sources"] = [
			s for s in out["cc_deux_armes_affiche"]["sources"] if s["nom"] not in armes]
	if groupes_cc:
		out["degats_cc"]["termes"] = []
		out["degats_cc"]["groupes"] = groupes_cc
		# Les armes sont dites dans leur groupe : ne restent que les autres objets.
		armes = {a["label"] for a in par_arme}
		out["degats_cc"]["sources"] = [s for s in out["degats_cc"]["sources"] if s["nom"] not in armes]
	return out


def avec_degats_par_arme(character: dict, derived: dict) -> dict:
	"""Deux armes de mêlée en main (`combat.coups_par_arme`) : ajoute aux dérivées
	- `degats_cc_affiche` — « X / Y », un terme par arme (ambidextrie comprise) ;
	- `cc_deux_armes_affiche` — « D x / G y », la précision du bras droit et du bras gauche,
	  dès que les deux valeurs DIFFÈRENT (malus de seconde arme, typologies distinctes).
	Les `cc*` par typologie perdent le bonus de précision des armes autres que celle de la main
	droite ; `degats_cc` reste intact ; le client affiche les clés neuves si elles
	sont là (absentes ⇒ retirées). Mute et rend."""
	buffs = consommables.caracts_avec_buffs(character)
	base = BaseStats(f=max(0, int(buffs.get("F", 0) or 0)))
	coups = combat_util.coups_par_arme(character, base, derived)
	derived.pop("degats_cc_affiche", None)
	derived.pop("cc_deux_armes_affiche", None)
	derived.pop("degats_par_arme", None)
	if coups:
		derived["degats_cc_affiche"] = " / ".join(n for _, n, _ in coups)
		# Lu par `derivees_detail` (un calcul par arme), retiré par `derivees_affichees`.
		derived["degats_par_arme"] = [{**info, "notation": n, "precision": p} for p, n, info in coups]
		# Lignes CàC par typologie : seule l'arme de la main droite y apporte son bonus de
		# précision — celui de l'autre arme ne joue que sur SON coup (`combat.coups_du_profil`).
		# Retiré APRÈS `coups_par_arme`, qui part du total de tous les objets.
		autres = coups[0][2]["bonus_cc_autres"]
		if autres:
			for cle in character_stats.CLE_PRECISION_TYPOLOGIE.values():
				if cle in derived:
					derived[cle] -= autres
		droite, gauche = coups[0][0], coups[1][0]
		if droite != gauche:
			derived["cc_deux_armes_affiche"] = f"D {droite} / G {gauche}"
	return derived


def bloc_fiche(character: dict, get_doc_fn, find_docs_fn, race: dict | None = None) -> dict:
	"""Le contenu commun des onglets Stats et ⚡ (sorts + écoles + compétences), sous les
	MÊMES clés que le contexte de /play — le client les lit sans savoir de qui il s'agit."""
	race = race if race is not None else race_de(character, get_doc_fn)
	vocations = get_doc_fn("rules:vocations")
	niveau = compute_character_level(character.get("xp_total", 0))
	return {
		"stat_caps": stat_caps(character, race),
		# Bonus racial de dépassement (humain) : le montant par caract, et la caract sur
		# laquelle il a déjà été brûlé (None = encore libre). `stat_caps` en tient déjà
		# compte, mais le client a besoin des deux pour PROPOSER le geste.
		"max_bonus": dict(race.get("max_bonus") or {}),
		"max_bonus_used": character.get("max_bonus_used"),
		"xp_coeff": character_stats.XP_COEFF,
		"xp_voc_coeff": character_stats.XP_VOC_COEFF,
		"voc_niveau_max": character_stats.VOC_NIVEAU_MAX,
		# Palier de la montée (talents du niveau courant appris) : grise « Monter » côté client.
		"voc_palier": palier_vocation.etat_palier(character, find_docs_fn, vocations),
		"xp_niv_prev": xp_seuil_niveau(niveau),
		"xp_niv_next": xp_seuil_niveau(niveau + 1),
		"effets_actifs": consommables.effets_actifs_payload(character),
		"caracts_detail": consommables.caracts_detail(character),
		# CHARGE → CANALISATION : ratio, palier nommé et pénalité en cours. Publié ici, donc
		# servi à l'identique par /play et par la fiche d'un compagnon. ⚠️ Le client ne
		# recalcule JAMAIS la courbe : il affiche le palier et les coûts effectifs que les
		# payloads de sorts/compétences portent déjà, sinon deux formules divergeraient.
		"charge_magie": charge_magie.bloc_charge(
			charge_magie.charge_magique_portee(character, get_doc_fn),
			charge_max_of(character),
			consommables.canalisation_bonus(character),
		),
		"sorts": sorts_util.liste_sorts_payload(character, get_doc_fn, "exploration"),
		# Bibliothèque chez soi : les grimoires du coffre comptent (`proprietes.refs_bibliotheque`).
		"sorts_apprenables": sorts_util.sorts_apprenables(
			character, find_docs_fn, resolve_item_ref, vocations,
			proprietes.refs_bibliotheque(character, get_doc_fn),
		),
		"sorts_magies": sorts_util.apprentissage_magies_payload(character, vocations),
		"competences": competences_util.liste_competences_payload(character, get_doc_fn, "exploration"),
		"competences_apprenables": competences_util.competences_apprenables(character, find_docs_fn, vocations),
		# Barre de combat : une seule liste ordonnée remplace les deux listes d'épinglés.
		# ⚠️ Clé `barre_slots` et non `slots` : ce bloc est fusionné dans le payload d'un
		# compagnon (`routers/recrutement._recrue_view`), où `slots` désigne déjà son
		# ÉQUIPEMENT — l'écraser viderait son paperdoll.
		"barre_slots": slots_actions.slots_payload(character, get_doc_fn),
		"barre_slots_max": slots_actions.slots_max(),
		"consommables": consommables.liste_consommables_combat(character, resolve_item_ref),
	}


def fiche_resync(character: dict, get_doc_fn, find_docs_fn, race: dict | None = None) -> dict:
	"""Bloc `fiche` des réponses d'action (Convention §10) : `bloc_fiche` + ce que la carte
	d'identité de la fiche lit en plus (XP, niveau, points, profil brut, dérivées). `id` dit
	À QUI il appartient : le client ne l'applique qu'à la fiche de ce doc-là.
	Sans lui, un grimoire acheté ou une quête rendue laissaient « 📖 Apprendre », l'XP et
	les points figés jusqu'au prochain /play."""
	out = {
		"id": character.get("_id"),
		"xp_total": character.get("xp_total", 0),
		"niveau": compute_character_level(character.get("xp_total", 0)),
		"attribute_points": character.get("attribute_points", 0),
		# `voc` : la vocation peut CHANGER (`/api/changer_vocation`) — libellés et listes suivent.
		"voc": character.get("voc", ""),
		"voc_niveau": character.get("vocations_niveaux", {}).get(character.get("voc", ""), 0),
		"caracteristiques_current": dict(character.get("caracteristiques_current", {})),
		"derived_stats": derived_de(character),
	}
	out.update(bloc_fiche(character, get_doc_fn, find_docs_fn, race))
	return out
