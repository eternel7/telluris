"""Localisation des armes et armures (Auteur, 06/12/2026, questionnaire) + 17 armes neuves.

Deux infographies (« épées si lourdes que seuls des géants… », « longueur des sabres japonais »)
ont fait le tri : ce qui manquait est créé, ce qui a une origine marquée reçoit une PORTÉE.

Décisions :
- `lieu_portee` en LISTE (`marche.portees_recette`) : les pays n'ont pas de parent commun, et
  Tokyo / Pékin n'ont aucun `lieu_parent` — chaque région liste ses pays ET ses cités orphelines.
- Exotiques STRICTEMENT locales : aucune armurerie hors d'Europe aujourd'hui ⇒ elles sortent
  de tous les rayons (exemplaires possédés et variantes intacts — le sur-mesure garde sa
  recette `sur_commande`, non touchée).
- « Et inversement » : les armes et armures d'armurerie de facture européenne reçoivent la
  portée EUROPE (Mu, sans parent, cesse de les forger). Les génériques (arc, dague, gourdin,
  lance, cuir…) et les pièces de monstre du Grand Arsenal restent mondiaux.
- Zweihänder puis Bidenhänder : chacun un cran plus lourd (F exigée) et plus destructeur que
  le précédent, l'Épée à deux mains en bas de l'échelle.

    python dev/gen_localisation_armes.py [--dump jsons/telluris-dump-*.json]

Sortie : jsons/localisation_armes_a_importer.json — DELTA seul (items neufs, recettes neuves,
recettes existantes reprises du dump avec `lieu_portee` : PUT complet, les autres clés
survivent). Rejeu sur une base à jour ⇒ aucun fichier.
"""

import argparse
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from gen_recettes_orphelins import brancher_moteur, dernier_dump   # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "localisation_armes_a_importer.json")

# ── Régions : pays + cités sans parent ────────────────────────────────────────
EUROPE = ["lieu:europe", "lieu:france", "lieu:angleterre", "lieu:italie", "lieu:espagne",
		  "lieu:plaine_europeenne", "lieu:roumanie", "lieu:islande", "lieu:scandinavie_meridionale",
		  "lieu:laponie", "lieu:balkans", "lieu:pannonie", "lieu:pologne_ruthenie",
		  "lieu:baltique_orientale", "lieu:moscovie"]
JAPON = ["lieu:japon", "lieu:tokyo"]
CHINE = ["lieu:chine_du_nord", "lieu:chine_du_sud", "lieu:pekin"]
JAPON_COREE = JAPON + ["lieu:mandchourie_coree"]
EXTREME_ORIENT = JAPON + CHINE
INDE = ["lieu:deccan_lanka", "lieu:gange_himalaya", "lieu:indus_cachemire"]
HIMALAYA = ["lieu:gange_himalaya"]
PERSE = ["lieu:perse"]
EGYPTE = ["lieu:egypte", "lieu:nubie"]
STEPPES = ["lieu:steppe_pontique", "lieu:steppe_kazakhe", "lieu:perse", "lieu:anatolie"]
AFRIQUE = ["lieu:afrique", "lieu:senegambie", "lieu:cote_de_guinee", "lieu:lac_tchad",
		   "lieu:bassin_du_congo", "lieu:angola", "lieu:zambeze", "lieu:grands_lacs",
		   "lieu:nubie", "lieu:abyssinie"]
ABYSSINIE = ["lieu:abyssinie"]
MESOAMERIQUE = ["lieu:anahuac", "lieu:pays_maya", "lieu:teotihuacan"]
AMERIQUE_DU_NORD = ["lieu:amerique_du_nord", "lieu:grandes_plaines", "lieu:grands_lacs_americains",
					"lieu:appalaches_floride", "lieu:cote_nord_ouest", "lieu:baie_d_hudson_labrador",
					"lieu:californie_grand_bassin"]
POLYNESIE = ["lieu:oceanie", "lieu:aotearoa", "lieu:nouvelle_guinee_melanesie"]
AUSTRALIE = ["lieu:australie"]
BYZANCE = ["lieu:anatolie", "lieu:balkans"]

# ── Objets EXISTANTS → portée (slug d'item ; toutes leurs recettes non `sur_commande`) ──
EXOTIQUES = {
	# Japon
	**{s: JAPON for s in ("Katana", "Wakizashi", "No_dachi", "Naginata", "Yari", "Daikyu", "Kama",
						  "Kusarigama", "Jitte", "Sai", "Kanabo", "Tetsubo", "Kunai", "Shuriken")},
	"Fleau_asiatique": EXTREME_ORIENT,
	# Chine
	**{s: CHINE for s in ("Jian", "Da_dao", "Ji")},
	# Inde et Himalaya
	**{s: INDE for s in ("Katar", "Talwar", "Chakram", "Pata_a_hampe")},
	"Kukri": HIMALAYA,
	# Perse, vieux royaumes du Nil, steppes
	"Masse_cannelee_perse": PERSE,
	"Khopesh": EGYPTE,
	"Sagaris": STEPPES,
	# Afrique
	**{s: AFRIQUE for s in ("Couteau_de_jet_africain", "Hunga_munga", "Kpinga", "Mambele",
							"Nzappa_zap", "Rungu", "Omukuba", "Woludo", "Sheitan")},
	"Javelot_ethiopien": ABYSSINIE,
	# Amériques
	**{s: MESOAMERIQUE for s in ("Macuahuitl", "Atlatl")},
	**{s: AMERIQUE_DU_NORD for s in ("Tomahawk", "Hache_apparat_amerindienne", "Mocassins",
									 "Vetements_totémiques")},
	# Océanie
	**{s: POLYNESIE for s in ("Casse_tete_polynesien", "Javelot_polynesien")},
	"Boomerang_de_chasse": AUSTRALIE,
	# Armure byzantine
	"Clibanion": BYZANCE,
}

EUROPEENNES = (
	# Armes
	"Angon", "Arbalete", "Arbalete_de_poing", "Arbalete_legere", "Arbalete_lourde", "Arc_long",
	"Arc_du_grand_atelier", "Attrape_coquin", "Bardiche", "Bec_de_corbin", "Buzdygan", "Cabillot",
	"Cestus", "Cestus_de_jet", "Chat_a_neuf_queues", "Claymore", "Corseque", "Coutelas",
	"Dague_de_parade", "Dague_de_scene", "Doloire", "Drusus", "Epee_a_deux_mains", "Epee_argent",
	"Epee_batarde", "Epee_courte", "Epee_courte_rune", "Epee_large", "Epee_longue",
	"Epee_longue_ordre", "Epee_une_main_benie", "Esponton", "Estoc", "Falarique",
	"Fauchard_crochet", "Faucharde", "Fauchon", "Fleau_arme", "Fleau_monte", "Fourche_de_guerre",
	"Fourche_fauchard", "Francisque", "Gladius", "Glaive", "Glaive_guisarme", "Guisarme",
	"Guisarme_vouge", "Hache_a_deux_mains", "Hache_de_guerre", "Hachette_scandinave", "Hallebarde",
	"Kestros", "Lance_de_cavalerie_legere", "Lance_de_cavalerie_lourde",
	"Lance_de_cavalerie_moyenne", "Lance_de_joute", "Lance_longue", "Maillet_de_guerre",
	"Marteau_de_guerre", "Marteau_de_lucerne", "Martinet", "Masse_a_brides", "Masse_benie",
	"Masse_de_cavalier", "Masse_de_fantassin", "Morgenstern", "Partisane", "Pic_de_cavalier",
	"Pic_de_fantassin", "Pilum", "Pique", "Plumbata", "Poincon_de_jet", "Rapiere", "Sarisse",
	"Schiavona", "Vouge",
	# Armures de métal et pièces héraldiques
	"Armure_a_bandes", "Armure_annelee", "Armure_cuir_runee", "Armure_de_bataille",
	"Armure_de_plates", "Armure_de_plates_en_bronze", "Armure_plates_surcoat", "Bassinet", "Bocle",
	"Bottes_de_fer", "Bottes_de_plates", "Bouclier_cerf_volant", "Bouclier_chauffe",
	"Bouclier_de_croupon", "Bouclier_normand", "Bouclier_ordre", "Bouclier_sacre", "Brigandine",
	"Calotte_cuir_rune", "Camail_de_mailles", "Cotte_de_mailles", "Cotte_mailles_benie", "Ecu",
	"Ecu_de_joute", "Epaulieres_acier_gravees", "Epaulieres_benies", "Epaulieres_de_bronze",
	"Epaulieres_de_fer", "Epaulieres_de_plates", "Gantelets_acier", "Gantelets_de_plates",
	"Gants_runiques", "Grand_heaume", "Harnois_complet", "Harnois_du_grand_arsenal", "Casque_cornu",
	"Baudrier_de_l_arsenal", "Heaume_de_fer", "Heaume_de_plates", "Heaume_ouvert_grave",
	"Jambières_de_plates", "Mantelet_de_mailles", "Pavois", "Pelta", "Rondache",
	"Rondelles_d_epaule", "Targe", "Targe_a_enarmes",
)


# ── Armes NEUVES ──────────────────────────────────────────────────────────────
DEUX_MAINS = ("main_droite", "main_gauche")
UNE_MAIN = ("main_droite",)
AMBIDEXTRE = ("main_droite", "main_gauche")


def _arme(nom, icon, rarete, slots, poids, tags, description, **stats):
	doc = {"nom": nom, "icon": icon, "rarete": rarete, "categorie": "arme", "sous_categorie": "",
		   "slots": list(slots), "poids": poids, "tags": list(tags), "portee": 1,
		   "description": description}
	doc.update(stats)
	return doc


# slug → (doc, recette [(clé, quantité)], portée). Échelles calées sur l'existant :
# Épée à deux mains (F 22, 1D10+5, 3,5 kg), Claymore, No-dachi, Katana, Wakizashi, Dague, Stylet.
NOUVELLES = {
	# — Première planche —
	"Zweihander": (_arme(
		"Zweihänder", "🗡️", "peu_commun", DEUX_MAINS, 4.0, ("cac", "tranchant", "lourde"),
		"Grande épée des lansquenets, plus haute qu'un homme : un talon de lame gainé de cuir pour "
		"la reprendre à pleine main, deux crochets de parade au-dessus de la garde. Elle ouvre une "
		"brèche dans un mur de piques.",
		restriction={"F": 24}, bonus_degats=6, bonus_degats_dice=10, bonus_malus_depl=-1,
		deux_mains=True),
		[("acier", 4), ("fer", 1), ("manche", 1), ("cuir", 1)], EUROPE),
	"Bidenhander": (_arme(
		"Bidenhänder", "🗡️", "rare", DEUX_MAINS, 4.8, ("cac", "tranchant", "lourde"),
		"Le plus grand des espadons : lame flamboyante au talon, crochets larges comme une main, "
		"fusée longue d'un avant-bras. Ceux qui la portent marchent en tête et sont payés double ; "
		"ceux qui la soulèvent sans l'avoir apprise se blessent avant l'ennemi.",
		restriction={"F": 27}, bonus_degats=7, bonus_degats_dice=12, bonus_malus_depl=-1,
		deux_mains=True),
		[("acier", 5), ("fer", 1), ("manche", 1), ("cuir", 1)], EUROPE),
	"Montante": (_arme(
		"Montante", "🗡️", "peu_commun", DEUX_MAINS, 3.2, ("cac", "tranchant", "lourde"),
		"Longue épée des maîtres d'armes du sud de la péninsule, maniée en grands moulinets qui "
		"tiennent à distance toute une ruelle. On l'enseigne aux gardes qui escortent les cortèges, "
		"pour ouvrir la foule plutôt que la frapper.",
		restriction={"F": 20, "Ag": 15}, bonus_degats=4, bonus_degats_dice=10, bonus_initiative=1,
		bonus_cc=1, deux_mains=True),
		[("acier", 3), ("fer", 1), ("manche", 1), ("cuir", 1)], EUROPE),
	"Epee_de_bourreau": (_arme(
		"Épée de bourreau", "⚖️", "peu_commun", DEUX_MAINS, 2.8, ("cac", "tranchant", "lourde"),
		"Lame large et lourde au bout arrondi, sans pointe : elle ne sert qu'à un seul coup, porté "
		"juste. Une sentence est gravée sur le plat ; le bourreau la nettoie lui-même et ne la prête "
		"à personne.",
		restriction={"F": 20}, bonus_degats=6, bonus_degats_dice=8, bonus_cd=3, bonus_cc=-2,
		deux_mains=True),
		[("acier", 3), ("manche", 1), ("cuir", 1)], EUROPE),
	"Flamberge": (_arme(
		"Flamberge", "🔥", "rare", DEUX_MAINS, 3.0, ("cac", "tranchant", "lourde"),
		"Épée à deux mains dont la lame ondule comme une flamme. Les ondulations font vibrer le fer "
		"adverse à la parade, et les plaies qu'elle ouvre se referment mal.",
		restriction={"F": 20, "Ag": 13}, bonus_degats=5, bonus_degats_dice=10, bonus_cd=2,
		bonus_malus_depl=-1, deux_mains=True),
		[("acier", 3), ("fer", 1), ("manche", 1), ("cuir", 1)], EUROPE),
	"Epee_d_apparat": (_arme(
		"Épée d'apparat", "👑", "rare", DEUX_MAINS, 5.5, ("cac", "tranchant", "lourde"),
		"Immense épée de cortège, garde dorée et fourreau de velours, portée droite devant un "
		"souverain ou un maître de cité. Elle n'a jamais été faite pour le combat ; qui la voit "
		"passer se range pourtant.",
		restriction={"F": 22}, bonus_degats=3, bonus_degats_dice=8, bonus_malus_depl=-1,
		bonus={"Cha": 4}, deux_mains=True),
		[("acier", 4), ("argent", 1), ("manche", 1), ("cuir", 1)], EUROPE),
	"Zhanmadao": (_arme(
		"Zhanmadao", "🐎", "peu_commun", DEUX_MAINS, 3.2, ("cac", "tranchant", "lourde"),
		"« Sabre qui fauche les chevaux » : lame longue et large, fusée aussi longue que la lame. "
		"Les fantassins des empires de l'Est l'opposent aux charges, en rang, le tranchant à hauteur "
		"des jarrets.",
		restriction={"F": 22}, bonus_degats=5, bonus_degats_dice=10, bonus_cc=1,
		bonus_malus_depl=-1, deux_mains=True),
		[("acier", 3), ("fer", 1), ("manche", 1), ("cuir", 1)], CHINE),
	"Epee_a_sept_branches": (_arme(
		"Épée à sept branches", "🌳", "rare", UNE_MAIN, 1.5, ("cac", "tranchant"),
		"Lame de cérémonie hérissée de six branches alternées autour de la pointe, incrustée d'or. "
		"On l'offre entre maisons alliées, et elle se garde au temple ; on ne l'a jamais vue tirée "
		"dans un combat.",
		restriction={"Cha": 18}, bonus_degats=2, bonus_degats_dice=6, bonus={"Cha": 3}),
		[("acier", 2), ("argent", 1), ("manche", 1)], JAPON_COREE),
	# — Planche des sabres japonais (No-dachi, Katana, Wakizashi déjà en base) —
	"Nagamaki": (_arme(
		"Nagamaki", "🎌", "peu_commun", DEUX_MAINS, 2.2, ("cac", "tranchant"),
		"Sabre à la fusée aussi longue que la lame, tenue à deux mains écartées : un levier qui "
		"donne au coup la force d'une arme d'hast sans en avoir l'encombrement.",
		restriction={"F": 16, "Ag": 16}, bonus_degats=4, bonus_degats_dice=8, bonus_cc=2,
		deux_mains=True),
		[("acier", 2), ("manche", 1), ("cuir", 1)], JAPON),
	"Tachi": (_arme(
		"Tachi", "🏇", "peu_commun", UNE_MAIN, 1.3, ("cac", "tranchant"),
		"Ancêtre du katana, plus long et plus courbe, porté tranchant vers le bas et pendu à la "
		"ceinture : on le tire d'un seul geste du haut d'une selle.",
		restriction={"F": 15, "Ag": 16}, bonus_degats=3, bonus_degats_dice=8, bonus_cc=3,
		bonus_initiative=1),
		[("acier", 2), ("cuir", 1), ("manche", 1)], JAPON),
	"Chisa_katana": (_arme(
		"Chisa katana", "🌸", "peu_commun", UNE_MAIN, 0.9, ("cac", "tranchant"),
		"Petit katana pour qui n'a pas la place d'un grand : sous les plafonds bas, dans les "
		"couloirs d'une maison, il sort et frappe avant que la longue lame ait quitté le fourreau.",
		restriction={"F": 12, "Ag": 16}, bonus_degats=2, bonus_degats_dice=8, bonus_cc=4,
		bonus_initiative=2),
		[("acier", 2), ("cuir", 1), ("manche", 1)], JAPON),
	"Tanto": (_arme(
		"Tantō", "🔪", "commun", AMBIDEXTRE, 0.3, ("cac", "tranchant", "legere"),
		"Couteau droit à un tranchant, glissé dans la ceinture : il sert à tout, du repas au "
		"dernier recours.",
		bonus_degats=1, bonus_degats_dice=4, bonus_cc=6, bonus_initiative=3, bonus={"Ag": 2}),
		[("acier", 1), ("manche", 1)], JAPON),
	"Hamidashi": (_arme(
		"Hamidashi", "🔪", "commun", AMBIDEXTRE, 0.25, ("cac", "tranchant", "legere"),
		"Poignard à garde minuscule, qui ne dépasse pas la fusée : rien n'accroche quand on le tire "
		"de la manche.",
		bonus_degats=1, bonus_degats_dice=4, bonus_cc=5, bonus_initiative=4, bonus={"Ag": 2}),
		[("acier", 1), ("manche", 1)], JAPON),
	"Aikuchi": (_arme(
		"Aikuchi", "🔪", "commun", AMBIDEXTRE, 0.25, ("cac", "tranchant", "legere"),
		"Poignard sans garde, la fusée affleurant le fourreau. Il se porte au plus près du corps "
		"et ne se voit qu'une fois tiré.",
		bonus_degats=1, bonus_degats_dice=4, bonus_cc=6, bonus_initiative=3, bonus={"Ag": 2}),
		[("acier", 1), ("cuir", 1)], JAPON),
	"Yoroi_doshi": (_arme(
		"Yoroi-dōshi", "🗡️", "peu_commun", AMBIDEXTRE, 0.4, ("cac", "tranchant", "legere"),
		"« Perce-armure » : lame épaisse à la pointe renforcée, glissée entre deux plaques au corps "
		"à corps. Porté à droite, pour se tirer de la main gauche quand l'autre est prise.",
		restriction={"F": 12}, bonus_degats=2, bonus_degats_dice=4, bonus_cc=4, bonus_cd=2),
		[("acier", 1), ("fer", 1), ("manche", 1)], JAPON),
	"Kogatana": (_arme(
		"Kogatana", "🔪", "commun", AMBIDEXTRE, 0.1, ("cac", "tranchant", "legere"),
		"Petit couteau logé dans le fourreau d'un sabre. Il taille, il tranche une corde, et au "
		"besoin il se lance.",
		bonus_degats_dice=3, bonus_cc=3, bonus_initiative=2),
		[("fer", 1), ("manche", 1)], JAPON),
	"Kaiken": (_arme(
		"Kaiken", "🔪", "commun", AMBIDEXTRE, 0.15, ("cac", "tranchant", "legere"),
		"Dague de poche gardée dans un pli de vêtement ou dans une manche, pour la défense de "
		"celui qu'on croit désarmé.",
		bonus_degats=1, bonus_degats_dice=3, bonus_cc=5, bonus_initiative=4, bonus={"Ag": 1}),
		[("acier", 1), ("cuir", 1)], JAPON),
}


def item_doc(slug: str) -> dict:
	d = dict(NOUVELLES[slug][0])
	return {"_id": "item:" + slug, "type": "item", **d}


def recette_doc(slug: str) -> dict:
	_doc, matieres, portee = NOUVELLES[slug]
	return {
		"_id": "recette:armurerie_%s" % slug.lower(),
		"type": "recette",
		"lieu_categorie": "armurerie",
		"lieu_portee": list(portee),
		"objet_final": slug,
		"quantite_produite": 1,
		"matieres_premieres": [
			({"item": c} if c.startswith("item:") else {"sous_categorie": c}) | {"quantite": q}
			for c, q in matieres],
	}


def portees_voulues() -> dict:
	"""slug d'item existant → liste de portée (exotiques puis européennes)."""
	out = {s: list(p) for s, p in EXOTIQUES.items()}
	for s in EUROPEENNES:
		if s in out:
			raise SystemExit("%s classé deux fois" % s)
		out[s] = list(EUROPE)
	return out


def construire(docs: list, marche) -> tuple[list, list, dict]:
	"""(delta, erreurs, stats) — pur sur la liste de docs du dump."""
	index = {d["_id"]: d for d in docs}
	erreurs, delta = [], []
	stats = {"deja": 0, "recettes_portees": 0, "items": 0, "recettes_neuves": 0}

	tous_lieux = set(EUROPE + JAPON_COREE + CHINE + INDE + PERSE + EGYPTE + STEPPES + AFRIQUE
					 + MESOAMERIQUE + AMERIQUE_DU_NORD + POLYNESIE + AUSTRALIE + BYZANCE)
	for lid in sorted(tous_lieux):
		if lid not in index:
			erreurs.append("%s : portée qui n'est pas un lieu du dump" % lid)

	def _emettre(doc):
		existant = index.get(doc["_id"])
		if existant is not None and {k: v for k, v in existant.items() if k != "_rev"} == doc:
			stats["deja"] += 1
			return False
		delta.append(doc)
		return True

	# Items et recettes neufs
	for slug in sorted(NOUVELLES):
		item, rec = item_doc(slug), recette_doc(slug)
		for doc in (item, rec):
			existant = index.get(doc["_id"])
			if existant is not None and {k: v for k, v in existant.items() if k != "_rev"} != doc:
				erreurs.append("%s : _id déjà pris par un autre doc" % doc["_id"])
		for cle, _q in NOUVELLES[slug][1]:
			mid = marche.matiere_item_id(cle)
			if mid not in index:
				erreurs.append("%s : intrant %s sans doc (%s)" % (slug, cle, mid))
		if _emettre(item):
			stats["items"] += 1
		if _emettre(rec):
			stats["recettes_neuves"] += 1

	# Recettes existantes → portée
	recettes_par_produit = {}
	for d in docs:
		if d["_id"].startswith("recette:") and not marche.est_sur_commande(d):
			recettes_par_produit.setdefault(marche.objet_final_item_id(d.get("objet_final", "")), []).append(d)
	for slug, portee in sorted(portees_voulues().items()):
		iid = "item:" + slug
		if iid not in index:
			erreurs.append("%s : item absent du dump" % iid)
			continue
		recs = recettes_par_produit.get(iid) or []
		if not recs:
			erreurs.append("%s : aucune recette à localiser" % iid)
		for r in recs:
			deja = marche.portees_recette(r)
			if deja and set(deja) != set(portee):
				erreurs.append("%s : déjà portée %s — non retouchée" % (r["_id"], ", ".join(deja)))
				continue
			apres = {k: v for k, v in r.items() if k != "_rev"} | {"lieu_portee": list(portee)}
			if _emettre(apres):
				stats["recettes_portees"] += 1
	return delta, erreurs, stats


def boutiques_sous(docs: list, marche, portee: list, categorie: str) -> list:
	"""Les boutiques de la catégorie (fusion comprise) qui cuiraient une recette de cette portée."""
	rec = {"lieu_portee": portee}
	return sorted(l["_id"] for l in docs if l["_id"].startswith("lieu:")
				  and categorie in marche.categories_incluses(l.get("categorie") or "")
				  and marche.portee_recette_ok(rec, l))


def main():
	try:
		sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	except Exception:
		pass
	ap = argparse.ArgumentParser()
	ap.add_argument("--dump", default=None)
	args = ap.parse_args()
	chemin = args.dump or dernier_dump()
	print("source : %s" % os.path.relpath(chemin, RACINE))
	docs = [d for d in json.load(open(chemin, encoding="utf-8"))["docs"]
			if isinstance(d, dict) and d.get("_id")]
	marche = brancher_moteur(docs)
	delta, erreurs, stats = construire(docs, marche)
	if erreurs:
		print("\n%d ERREUR(S) — rien n'est écrit :" % len(erreurs))
		for e in erreurs:
			print("  ✗ " + e)
		sys.exit(1)
	print("Armureries qui forgeront :")
	for nom, portee in (("Europe", EUROPE), ("Japon", JAPON),
						("Chine", CHINE), ("Japon-Corée", JAPON_COREE)):
		print("  %-12s %s" % (nom, ", ".join(boutiques_sous(docs, marche, portee, "armurerie")) or "— aucune (hors rayon)"))
	print("%d doc(s) déjà en base ; %d à importer (%d items neufs, %d recettes neuves, "
		  "%d recettes localisées)" % (stats["deja"], len(delta), stats["items"],
									   stats["recettes_neuves"], stats["recettes_portees"]))
	if not delta:
		print("Base à jour — aucun fichier écrit.")
		return
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(delta, f, ensure_ascii=False, indent="\t")
		f.write("\n")
	print("→ %s" % os.path.relpath(SORTIE, RACINE))


if __name__ == "__main__":
	main()
