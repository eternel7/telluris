"""Critique des armes et des matières de fabrication — barème et exceptions (Auteur, 25/12/2026).

Pur, SOURCE UNIQUE : lu par dev/gen_critiques_armes.py et dev/gen_fabrication_matieres.py.
Deux champs d'arme (`combat.CLES_CRITIQUE`) : `bonus_crit` = points de fenêtre critique (armes fines),
`bonus_crit_degats` = % ajoutés au multiplicateur ×2 (armes lourdes).

ÉCHANGE : l'arme cède du toucher (`bonus_cc`, `bonus_cd` au tir et au jet).
- FENÊTRE : ne se paie qu'avec le toucher que l'arme possède ; trop peu ⇒ échange réduit, rien ⇒ rien.
- PUISSANCE : l'arme peut descendre sous 0 (lourde, donc imprécise)."""

CLE_CHANCE, CLE_PUISSANCE = "bonus_crit", "bonus_crit_degats"
CLES = (CLE_CHANCE, CLE_PUISSANCE)

# famille → (toucher cédé, points de fenêtre, % de puissance)
BAREME = {
	"lame_courte": (5, 3, 0),      # dagues, couteaux, lames légères
	"lame": (3, 2, 0),             # épées, sabres, haches à une main
	"pointe_hast": (2, 1, 0),      # lances, tridents
	"lourde_tranchante": (2, 0, 30),
	"hast_lourde": (1, 0, 20),     # hallebardes, vouges, guisarmes…
	"masse": (1, 0, 20),           # masses, marteaux, fléaux à une main
	"masse_lourde": (3, 0, 50),
	"arc": (3, 2, 0),
	"arbalete": (2, 0, 30),
	"jet_leger": (3, 2, 0),
	"jet_lourd": (2, 0, 30),
	"neutre": (0, 0, 0),           # bâtons, fouets, instruments, sceptres, outils, frondes
}

# Famille imposée : ce que les tags ne disent pas (armes contondantes souples, bâtons, pointes fines).
FAMILLES = {slug: famille for famille, slugs in {
	"neutre": """Attrape_coquin Baguette_houx Baguette_ouvragee Baton_a_deux_bouts Baton_bois_vivant
		Baton_canalisateur Baton_cornu Baton_de_combat Baton_vertebre_de_l_hydre Bolas Boomerang_de_chasse
		Cabillot Canne_ferree Chaine_de_combat Chat_a_neuf_queues Fouet Fouet_aux_serpents_de_Tisiphone
		Fouet_d_Alecto Fouet_dard_de_manticore Fouet_de_Megere Fouet_en_queue_de_wyverne
		Fouet_tentacule_du_kraken_polaire Fronde Fustibale Jitte Jo Lance_rituelle Martinet Sanjiegun
		Sceptre_corne_du_prince_demon Sceptre_d_apparat Sceptre_du_juge_des_ames Sceptre_os Seidstafr
		Sarbacane Rungu Skutull Cestus Fleau_asiatique Lance_de_joute Hache_de_bucheron Epee_d_apparat
		Dague_de_scene Kogatana Faucille""",
	"lame_courte": "Stylet Sai Sestiere",
	"lame": "Estoc Epee_longue_a_deux_mains Miao_dao Pic_de_cavalier",
	"masse": """Buzdygan Casse_tete_polynesien Fleau_arme Fleau_griffe_de_la_bete_du_gevaudan Gourdin
		Marteau_de_guerre Masse_a_brides Masse_benie Masse_de_cavalier Hache_de_guerre Hache_d_ulfhedinn
		Hache_machoire_du_balaur""",
	"lourde_tranchante": "Pic_de_fantassin Bec_de_corbin Marteau_de_lucerne Fleau_monte",
	"pointe_hast": """Corseque Esponton Fourche_de_guerre Lance_aile_de_l_archange_de_l_ordre
		Lance_de_cavalerie_lourde Lance_de_cavalerie_moyenne Lance_longue Pique Sarisse Woludo""",
}.items() for slug in slugs.split()}

# Armes notables réglées à la main : (toucher cédé, fenêtre, puissance).
EXCEPTIONS = {
	"Stylet": (6, 4, 0),                    # fait pour les jointures
	"Yoroi_doshi": (4, 2, 15),              # « perce-armure » : la pointe et le poids
	"Dague_dent_du_grootslang": (8, 5, 0),
	"Rapiere": (4, 3, 0),
	"Katana": (4, 3, 0),
	"Arc_tendon_de_cath_palug": (5, 4, 0),
	"Arbalete_lourde": (4, 0, 50),
	"Epee_de_bourreau": (2, 0, 50),         # un seul coup, le bon
	"Shuriken": (4, 3, 0),
	"Harpon_epine_du_leviathan": (3, 0, 40),
	"Masse_poing_de_troll": (4, 0, 60),
	"Bidenhander": (3, 0, 40),
}

# Matières (échoppe) : `bonus_cc` rendu contre du critique. Une griffe (`_patte`) coupe plus souvent,
# un poing (`_bras`) frappe plus fort — morceau compris.
MATIERES_FENETRE = ("item:crocs", "item:Griffe_montee", "item:acier_plisse")
PUISSANCE_PAR_POINT = 15


# Variantes de mêlée en base au 25/12/2026 dont le `bonus_cd` a été passé en `bonus_cc` à la demande de
# l'Auteur. Liste FERMÉE : la CC ou la CD d'une matière ne se convertit pas dans l'autre.
VARIANTES_CD_EN_CC = frozenset("""
	Baton_cornu_b96d7155 Chaine_de_combat_dad4ed9a Dague_27672376 Dague_57113a0d Dague_8f32ae28
	Dague_91ce6cee Dague_de_scene_15cea185 Dague_de_scene_29e4f60d Dague_de_scene_a5b04c17
	Dague_de_scene_f5a879b8 Epee_courte_3bd432d4 Epee_courte_82d3c2b5 Epee_courte_f2ace607
	Epee_longue_cd69d608 Fleau_arme_10787739 Fleau_arme_b74a6d59 Fleau_arme_d66f4cda
	Fleau_arme_f0ab692f Fleau_asiatique_2ab22ba9 Kanabo_5f7a37c5 Lance_rituelle_26b48628
	Pique_c40f9666 Pique_d63248f9 dague_rituelle_2cf4c3c5""".split())


def slug(item_id: str) -> str:
	return str(item_id or "").split(":", 1)[-1]


def famille(doc: dict) -> str:
	imposee = FAMILLES.get(slug(doc.get("_id")))
	if imposee:
		return imposee
	tags, sous_cat = set(doc.get("tags") or []), doc.get("sous_categorie")
	if sous_cat in ("arc", "arbalete"):
		return sous_cat
	if sous_cat or doc.get("categorie") != "arme":
		return "neutre"      # instrument, outil
	if "tir" in tags:
		return "arc"
	if "jet" in tags:
		return "jet_lourd" if "lourde" in tags else "jet_leger"
	if "hast" in tags:
		return "hast_lourde" if "lourde" in tags else "pointe_hast"
	if "tranchant" in tags:
		return "lourde_tranchante" if "lourde" in tags else "lame_courte" if "legere" in tags else "lame"
	return "masse_lourde" if "lourde" in tags else "neutre"


def cle_toucher(doc: dict) -> str:
	return "bonus_cd" if {"tir", "jet"} & set(doc.get("tags") or []) else "bonus_cc"


def cd_de_melee_en_cc(doc: dict) -> dict:
	"""Une arme de MÊLÉE touche sous CC : son `bonus_cd`, inerte, passe en `bonus_cc`. `doc` lui-même
	s'il n'y a rien à passer."""
	if cle_toucher(doc) != "bonus_cc" or not doc.get("bonus_cd"):
		return doc
	doc = dict(doc)
	doc["bonus_cc"] = int(doc.get("bonus_cc") or 0) + int(doc.pop("bonus_cd"))
	if not doc["bonus_cc"]:
		doc.pop("bonus_cc")
	return doc


def convertir_variante(doc: dict) -> dict:
	"""Conversion ponctuelle : les seules variantes listées, jamais une nouvelle."""
	return cd_de_melee_en_cc(doc) if slug(doc.get("_id")) in VARIANTES_CD_EN_CC else doc


def convertir_arme(doc: dict) -> dict:
	"""Copie de l'arme de BASE `doc` après l'échange ; `doc` lui-même si rien ne change ou si l'arme
	porte déjà du critique (relance sans effet). Le `bonus_cd` d'une arme de mêlée
	passe d'abord en `bonus_cc` (Épée de bourreau, Flamberge, Yoroi-doshi)."""
	doc = cd_de_melee_en_cc(doc)
	if any(doc.get(cle) for cle in CLES):
		return doc
	cede, fenetre, puissance = EXCEPTIONS.get(slug(doc.get("_id"))) or BAREME[famille(doc)]
	cle = cle_toucher(doc)
	toucher = int(doc.get(cle) or 0)
	if not puissance and cede > toucher:
		dispo = max(0, toucher)
		fenetre = fenetre * dispo // cede
		cede = dispo if fenetre else 0
	if not (fenetre or puissance):
		return doc
	out = {k: v for k, v in doc.items()}
	reste = toucher - cede
	if reste:
		out[cle] = reste
	else:
		out.pop(cle, None)
	if fenetre:
		out[CLE_CHANCE] = fenetre
	if puissance:
		out[CLE_PUISSANCE] = puissance
	return out


def convertir_matiere(item_id: str, mods: dict) -> dict:
	"""Modificateurs d'une matière après l'échange, au même score. 1 point de toucher ⇒ 1 de fenêtre,
	le second reste du toucher ; un poing rend tout en puissance."""
	toucher = int(mods.get("bonus_cc") or 0)
	if toucher <= 0 or any(mods.get(cle) for cle in CLES):
		return mods
	partie = slug(item_id).removesuffix("_morceau")
	out = dict(mods)
	if item_id in MATIERES_FENETRE or partie.endswith("_patte"):
		out[CLE_CHANCE], reste = 1, toucher - 1
	elif partie.endswith("_bras"):
		out[CLE_PUISSANCE], reste = PUISSANCE_PAR_POINT * toucher, 0
	else:
		return mods
	if reste:
		out["bonus_cc"] = reste
	else:
		out.pop("bonus_cc")
	return out
