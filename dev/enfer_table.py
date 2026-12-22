"""Dépouilles des monstres de l'ENFER (pur, sans import de moteur) — Auteur, 22/12/2026.

Relu par DEUX générateurs, même vérité (comme `legendaires_table`) :
  · dev/gen_fabrication_matieres.py (`MATIERES` reprend `entrees_fabrication`) ;
  · dev/gen_fabrication_enfer.py (carcasses des variantes, pièces de découpe, lot à importer).

Périmètre : toute espèce taguée `infernal` qui laisse une carcasse ou des ossements (l'Ifrit, débris
d'élémentaire, n'en est pas). Une ligne `item:<slug>` = la dépouille ENTIÈRE, puis ses parties, puis
leurs morceaux : boss = même bloc que la partie, autre = un palier de moins (plancher 1).
Paliers = `gen_trophees.palier_espece` sur le dump du 21/12, figés.
"""

import legendaires_table as lt

HUMANOIDE = ("tete", "corps", "bras", "jambe")
HUMANOIDE_AILE = ("tete", "corps", "aile", "bras", "jambe")
QUADRUPEDE = ("tete", "corps", "patte", "queue")
AILE = ("tete", "corps", "aile", "patte", "queue")
OSSEMENTS = ()          # butin en ossements : rien à découper

# slug → (palier, thème, sorte, « du »-forme, parties, boss ?)
ESPECES = {
	# ── Gardiens des cercles ──
	"charon": (4, "eau", "os", "de Charon", OSSEMENTS, True),
	"minos": (5, "celeste", "cuir", "de Minos", QUADRUPEDE, True),
	"ciacco": (4, "terre", "os", "de Ciacco", OSSEMENTS, True),
	"plutus": (4, "bete", "cuir", "de Plutus", QUADRUPEDE, True),
	"phlegyas": (4, "feu", "os", "de Phlégyas", OSSEMENTS, True),
	# Les trois sœurs au MÊME palier (dérogation : Alecto seule passe d'un rien le seuil du 5).
	"furie_alecto": (4, "feu", "peau", "d’Alecto", HUMANOIDE_AILE, True),
	"furie_megere": (4, "celeste", "peau", "de Mégère", HUMANOIDE_AILE, True),
	"furie_tisiphone": (4, "venin", "peau", "de Tisiphone", HUMANOIDE_AILE, True),
	"geryon": (5, "venin", "ecailles", "de Géryon", QUADRUPEDE, True),
	"malacoda": (5, "fee", "cuir", "de Malacoda", AILE, True),
	"antee": (4, "terre", "os", "d’Antée", OSSEMENTS, True),
	# ── Princes et démons majeurs : parties déjà dans `legendaires_table`, complétées ici ──
	"demon_majeur_de_la_destinee": (4, "infernal", "cendre", "du Démon de la destinée", HUMANOIDE, True),
	"demon_majeur_de_la_destruction": (4, "infernal", "cendre", "du Démon de la destruction", HUMANOIDE, True),
	"prince_demon": (5, "infernal", "cendre", "du Prince Démon", HUMANOIDE, True),
	# ── Geôliers et bêtes des cercles ──
	"demon_servant": (1, "infernal", "peau", "du Démon servant", HUMANOIDE_AILE, False),
	"demon_mineur": (2, "infernal", "peau", "du Démon mineur", HUMANOIDE, False),
	"lonza": (4, "bete", "cuir", "de la Lonza", QUADRUPEDE, False),
	"goule_de_la_fange": (3, "terre", "os", "de la Fange", OSSEMENTS, False),
	"louve_maigre": (4, "bete", "cuir", "de la Louve maigre", QUADRUPEDE, False),
	"demon_guerrier": (3, "feu", "peau", "du Démon guerrier", HUMANOIDE, False),
	"demon_guerrier_du_styx": (4, "infernal", "peau", "du Styx", HUMANOIDE, False),
	"ange_dechu": (4, "celeste", "plumes", "de l’Ange déchu", HUMANOIDE_AILE, False),
	"centaure_du_phlegethon": (3, "bete", "cuir", "du Phlégéthon", HUMANOIDE, False),
	"harpie_des_suicides": (3, "bete", "plumes", "de la Harpie des suicidés", AILE, False),
	"chienne_noire": (3, "bete", "cuir", "de la Chienne noire", QUADRUPEDE, False),
	"lion_des_enfers": (4, "feu", "cuir", "du Lion des Enfers", QUADRUPEDE, False),
	"malebranche": (3, "infernal", "cuir", "du Malebranche", AILE, False),
	"malebranche_de_la_poix": (4, "feu", "cuir", "de la Poix", AILE, False),
	"serpent_de_la_fosse": (3, "venin", "ecailles", "du Serpent de la fosse", QUADRUPEDE, False),
	# ── Infernaux rencontrés hors des cercles ──
	"cerbere": (3, "infernal", "cuir", "de Cerbère", QUADRUPEDE, False),
	"incube": (3, "fee", "peau", "de l’Incube", HUMANOIDE, False),
	"succube": (3, "fee", "peau", "de la Succube", HUMANOIDE, False),
	"rejeton_demoniaque": (3, "infernal", "peau", "du Rejeton démoniaque", QUADRUPEDE, False),
	"monture_demoniaque": (3, "infernal", "cuir", "de la Monture démoniaque", QUADRUPEDE, False),
}

# Fragments propres à une anatomie que « aux Crocs », « à la Griffe »… décriraient mal.
NOMS = {
	("minos", "tete"): "au Verdict", ("minos", "queue"): "à la Sentence",
	("furie_alecto", "tete"): "aux Serpents", ("furie_megere", "tete"): "aux Serpents",
	("furie_tisiphone", "tete"): "aux Serpents",
	("geryon", "tete"): "au Visage", ("geryon", "queue"): "au Dard",
	("harpie_des_suicides", "patte"): "aux Serres",
	("ange_dechu", "tete"): "au Regard", ("centaure_du_phlegethon", "tete"): "au Crin",
	("centaure_du_phlegethon", "jambe"): "au Sabot", ("monture_demoniaque", "patte"): "au Sabot",
	("demon_guerrier", "tete"): "aux Cornes", ("demon_guerrier_du_styx", "tete"): "aux Cornes",
	("demon_mineur", "tete"): "aux Cornes", ("incube", "tete"): "aux Cornes",
	("succube", "tete"): "aux Cornes",
}

# Variantes infernales sans dépouille propre (le combat ne leur fabriquait que des « Restes ») :
# elles prennent la forme et le poids de la dépouille de l'espèce dont elles sont tirées.
VARIANTES = {
	"goule_de_la_fange": "goule", "harpie_des_suicides": "harpie",
	"malebranche_de_la_poix": "malebranche", "serpent_de_la_fosse": "serpent_geant",
	"demon_guerrier_du_styx": "demon_guerrier", "centaure_du_phlegethon": "centaure",
}
RARETE_VARIANTE = "peu_commun"      # celle des autres bêtes des cercles


def mods_modeste(partie: str, theme: str, palier: int, sorte: str) -> tuple[dict, list]:
	"""(modificateurs, tags) d'une partie de palier 1 ou 2, que `lt.mods_partie` ne couvre pas."""
	c1, _c2, debuff = lt.THEMES[theme]
	fort = palier >= 2
	carac = {"bonus": {c1: 1}}
	if partie == "tete":
		if debuff is None:
			return ({"bonus_degats": 1, "effets": {"regen_pv": -2, "duree": 2}, **(carac if fort else {})},
					[lt.TAG_ARME])
		mods = {"bonus_degats": 1, **carac}
		if fort:
			mods.update(bonus_degats=2, effets={"buffs": {debuff: -1}, "duree": 2})
		return mods, [lt.TAG_ARME, lt.TAG_ARMURE]
	if partie in ("patte", "bras"):
		return {"bonus_degats": 2 if fort else 1, "bonus_cc": 1, **(carac if fort else {})}, [lt.TAG_ARME]
	if partie == "queue":
		if debuff is None:
			return {"bonus_degats": 1, "effets": {"regen_pv": -3 if fort else -2, "duree": 2}}, [lt.TAG_ARME]
		mods = {"bonus_degats": 1, "bonus_cd": 1}
		if fort:
			mods.update(bonus_degats=2, effets={"buffs": {debuff: -1}, "duree": 2})
		return mods, [lt.TAG_ARME]
	if partie == "jambe":
		return {"bonus_pa": 2 if fort else 1, **carac, **({"bonus_initiative": 1} if fort else {})}, [lt.TAG_ARMURE]
	if partie == "aile":
		mods = {"bonus_pm": 4 if fort else 2, **carac}
		if fort:
			mods["effets"] = {"esquive": 1}
		return mods, [lt.TAG_CATA] + lt.MATERIAU_SORTE[sorte]
	mods = {"bonus_pa": 1, **carac, "effets": {"pv": 5}}
	if fort:
		mods["bonus_pv"] = 4
	return mods, lt.MATERIAU_SORTE[sorte] + [lt.TAG_CONSO]


def mods(partie: str, theme: str, palier: int, sorte: str) -> tuple[dict, list]:
	return (lt.mods_partie if palier >= 3 else mods_modeste)(partie, theme, palier, sorte)


def entrees_fabrication(_partie, _matiere) -> dict:
	return entrees_depuis(ESPECES, NOMS, _partie, _matiere)


def entrees_depuis(especes: dict, noms: dict, _partie, _matiere, deja=None) -> dict:
	"""Entrées au format de `gen_fabrication_matieres.MATIERES` (helpers injectés), pour une table
	d'espèces de cette forme (`ESPECES`, partagé avec `paradis_table`). `deja` : lignes décidées
	ailleurs — le morceau d'un BOSS reprend celle de sa partie, bloc et nom compris."""
	out = {}
	for slug, (palier, theme, sorte, du, parties, boss) in especes.items():
		# Dépouille entière : le bloc du corps (ou des os). `rarete` du doc NON touchée — la relever
		# ferait signer la carcasse au chasseur (`chasse_signee`), ce que personne n'a demandé.
		if parties:
			m, tags = mods("corps", theme, palier, sorte)
			out["item:" + slug] = _matiere("à la Dépouille " + du, palier, m, tags)
		else:
			m, tags = lt.mods_matiere("os", theme, palier)
			out["item:" + slug] = _matiere("aux Os " + du, palier, m, tags)
		for p in parties:
			fragment = noms.get((slug, p)) or (lt.NOM_SORTE[sorte] if p == "corps" else lt.NOM_PARTIE[p])
			for suffixe, niveau in (("", palier), ("_morceau", palier if boss else max(1, palier - 1))):
				m, tags = mods(p, theme, niveau, sorte)
				out["item:%s_%s%s" % (slug, p, suffixe)] = _partie("%s %s" % (fragment, du), niveau, "tete", m, tags)
			decidee = (deja or {}).get("item:%s_%s" % (slug, p))
			if boss and decidee:
				out["item:%s_%s_morceau" % (slug, p)] = decidee
	return out
