#!/usr/bin/env python
# dev/gen_genres_especes.py
# Pose l'ACCORD GRAMMATICAL des espèces du bestiaire, lu par `utils/accord_espece.py` :
#   - `genre` : "m" | "f" (posé sur TOUTES les espèces) ;
#   - `pluriel` : true pour un nom de groupe (« Fauves », « Rapaces ») ;
#   - `nom_propre` : true pour un être unique (« Apep ») — pas d'article ;
#   - `h_aspire` : true pour un « h » aspiré (« la Harpie ») — les autres « h » s'élident.
# L'élision se déduit de la première lettre du nom : pas de champ.
#
# Sans cela, tout titre généré qui cite une espèce est fautif (« traquer le Vipère »,
# « la tête du Harpie »). Un doc sans `genre` reste lu au masculin (aucune migration).
#
# ⚠️ LA TABLE EST EXHAUSTIVE (même parti que `gen_jetons_especes.py`) : le script ÉCHOUE si une
# espèce du dump manque à la table ou si la table cite une espèce absente — une espèce ajoutée
# depuis ne reçoit jamais un genre par défaut sans qu'on l'ait décidé.
#
# ⚠️ POURQUOI UN SCRIPT : `admin_import_bulk` fait un PUT COMPLET, jamais un merge. On RELIT
# chaque espèce depuis le dump le plus récent et on n'y injecte que ces champs (placés juste
# après `nom`) : régénérer est idempotent, et une retouche faite en base survit — à condition
# de relancer sur un dump FRAIS. N'écrit que les espèces dont l'accord change.
#
# Usage : python dev/gen_genres_especes.py
# Sortie (à coller dans /admin → Import en masse) :
#   jsons/genres_especes_a_importer.json

import glob
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = "jsons/genres_especes_a_importer.json"

CHAMPS = ("genre", "pluriel", "nom_propre", "h_aspire")

FEMININS = {
	"aicha_kandicha", "ammit", "araignee", "araignee_geante", "banshee", "bete_de_l_apocalypse",
	"bete_du_gevaudan", "bete_glatissante", "chauve_souris", "chauve_souris_geante", "chimere", "cockatrice",
	"corneille_noire", "dearg_due", "dryade", "fee", "gargouille", "gorgone", "goule", "harpie", "horreur",
	"hydre", "lamie", "lhamia", "liche", "licorne", "manticore", "momie", "monture_angelique",
	"mimique", "monture_demoniaque", "nuee_de_scarabees", "monture_squelette", "naiade", "nereide", "oceanide", "oreade", "penanggalan",
	"reine_lhamia", "silat", "sirene", "succube", "tarasque", "vouivre", "wyvern",
	# Faune des zones par biome (dev/gen_zones_biomes.py, 16/11), noms de groupe au pluriel.
	"antilopes", "autruches", "hyenes", "tortues_marines",
	# Bestiaire des légendes du monde (dev/gen_monstres_legendes.py, 17/11).
	"mere_gelee", "teryel", "jorogumo", "pontianak",
	# Mésopotamie et Japon (dev/gen_monstres_mesopotamie_japon.py, 19/11).
	"lamashtu",
	# Mésopotamie, second lot (dev/gen_monstres_mesopotamie_2.py, 23/11) : « les tempêtes féroces ».
	"lilitu", "umu_dabrutu",
	# Mu (dev/gen_monstres_mu.py, 26/11).
	"murene_geante", "echidna",
	# Mu, la murène de la cité (dev/gen_renfort_mu.py, 10/12).
	"murene_de_bassin",
	# L'Hekla (dev/gen_monstres_hekla.py, 28/11) : les trois Furies et les bêtes de Dante.
	"furie_alecto", "furie_megere", "furie_tisiphone", "lonza", "louve_maigre", "chienne_noire",
	# Variantes infernales des gardiens (dev/gen_durcissement_hekla.py, 09/12).
	"goule_de_la_fange", "harpie_des_suicides",
	# Passages scellés du portail d'Akureyri (dev/gen_portail_akureyri.py, 05/12).
	"salamandre_de_braise",
}

MASCULINS = {
	"abhartach", "aigle_geant", "ane", "ange_de_la_connaissance", "ange_de_la_justice", "apep",
	"archange_de_l_ordre", "archange_du_savoir", "avatar", "balaur", "basilic", "besien", "boukhnoun",
	"bunyip", "cath_palug", "centaure", "cerbere", "cerf", "cheval", "cheval_de_trait", "cheval_normand",
	"chevalier_du_sang", "comte_vampire", "coursier_elfique", "coursier_persan", "crocodile", "cu_sidhe",
	"cupidon", "cwn_annwn", "cyclope", "demon_guerrier", "demon_majeur_de_la_destinee",
	"demon_majeur_de_la_destruction", "demon_mineur", "demon_servant", "doppleganger", "dobhar_chu", "dragnard", "draugr",
	"dragon", "dragon_blanc", "dragon_de_sang", "dragon_empereur", "dragon_hydre", "dragon_rouge", "dragon_zombie",
	"ecureuil", "failinis", "familier", "fantome", "faoladh",
	"fils_de_sobek", "geant_de_ad", "geant_du_mont_saint_michel", "geant_ou_titan", "genie", "ghul_des_sables", "gnome", "gobelin", "grootslang",
	"gobelin_chamanique", "gobelin_des_marais", "golem_de_chair", "golem_de_fer",
	"golem_de_pierre", "grand_dragon", "grand_faucon", "grand_phenix", "grand_sanglier",
	"griffon", "gwyn_ap_nudd", "hippogriffe", "homme_arbre", "ifrit", "illuyanka", "incube", "jann", "kraken", "ladon", "leprechaun",
	"leviathan", "lievre", "loup", "loup_garou", "loup_geant", "lycaon", "malandhir", "mammouth", "marid",
	"minotaure", "mulet", "mushhushshu", "nahual", "nasnas", "nosferatu", "ondin", "orc", "ours", "ours_polaire", "pegase",
	"petit_dragon", "petits_animaux_divers", "phenix", "polar_kraken", "poney", "prince_demon", "qudar",
	"rat_geant", "rejeton_demoniaque", "renard", "revenant", "roi_des_tombes", "roi_du_tertre", "roi_liche",
	"sanglier", "sanglier_apprivoise", "satyre", "scorpion_geant", "seigneur_du_sang", "seraphin", "serpent",
	"serpent_de_marcel", "serpent_geant", "serpopard", "spectre", "sphinx", "squelette", "strigoi", "taureau",
	"triton",
	"troglodyte", "troll", "twrch_trwyth", "ulfhedinn", "uturuncu", "vampire", "xiuhcoatl", "yamata_no_orochi",
	"zmey_gorynych", "zombie",
	# Noms de groupe : masculins, mais au pluriel (voir PLURIELS).
	"elementaux", "fauves", "oiseaux_de_proies", "poissons_mammiferes_marins", "rapaces",
	"vers_des_sables",
	# Faune des zones par biome (dev/gen_zones_biomes.py, 16/11).
	"singes", "grands_singes", "hippopotames", "flamants", "elephants", "buffles", "rennes",
	"boeufs_musques", "bisons", "yacks", "phoques_et_morses",
	# Bestiaire des légendes du monde (dev/gen_monstres_legendes.py, 17/11).
	"kelpie", "each_uisge", "dullahan", "barghest", "nuckelavee", "slime", "lapin_cornu", "roc",
	"impundulu", "tokoloshe", "inkanyamba", "kappa", "tengu", "gashadokuro", "qilin", "baku",
	"wendigo", "oiseau_tonnerre", "mapinguari", "ahuizotl", "camazotz", "mngwa", "adze",
	"mokele_mbembe", "kongamato",
	# Mésopotamie et Japon (dev/gen_monstres_mesopotamie_japon.py, 19/11).
	"lamassu", "pazuzu", "ugallu", "homme_scorpion", "kitsune", "kyubi", "oni", "nue", "tanuki",
	# Mésopotamie, second lot (dev/gen_monstres_mesopotamie_2.py, 23/11).
	"kusarikku", "bashmu", "ushumgallu", "lahmu", "uridimmu", "kulullu", "anzu", "urmahlullu", "lilu",
	"gallu", "utukku", "etemmu", "rabisu", "alu", "sebitti", "humbaba", "taureau_celeste", "asag", "labbu",
	"mushmahhu",
	# Madagascar (dev/gen_monstres_madagascar.py, 24/11).
	"kalanoro", "fanany", "songomby", "lalomena", "tokantongotra", "trimobe",
	# Mu (dev/gen_monstres_mu.py, 26/11).
	"naga",
	# L'Hekla (dev/gen_monstres_hekla.py, 28/11) : gardiens, geôliers et le Lion.
	"charon", "minos", "ciacco", "plutus", "phlegyas", "geryon", "malacoda", "antee", "malebranche",
	"ange_dechu", "lion_des_enfers",
	# Variantes infernales des gardiens (dev/gen_durcissement_hekla.py, 09/12).
	"malebranche_de_la_poix", "serpent_de_la_fosse", "demon_guerrier_du_styx", "centaure_du_phlegethon",
	# Islande (dev/gen_monstres_islande.py, 05/12).
	"phoque_demoniaque", "hrimthurs", "fils_de_muspell",
	# Le Paradis (dev/gen_monstres_paradis.py, 22/12) : les quatre archanges.
	"gabriel", "raphael", "uriel", "michel",
	# Les grands démons de l'Enfer (dev/gen_monstres_grands_demons.py, 22/12).
	"asmodee", "belzebuth", "mammon", "astaroth", "mephistopheles", "abaddon", "belial", "samael", "paimon",
	"lucifugus",
	# Yggdrasil (dev/gen_monstres_yggdrasil.py, 22/12).
	"thrymr", "garm", "heimdall", "nidhoggr",
}

PLURIELS = {
	"elementaux", "fauves", "oiseaux_de_proies", "poissons_mammiferes_marins", "rapaces",
	"vers_des_sables",
	"singes", "grands_singes", "antilopes", "hyenes", "autruches", "hippopotames", "flamants",
	"elephants", "buffles", "rennes", "boeufs_musques", "bisons", "yacks", "phoques_et_morses",
	"tortues_marines",
	# Mésopotamie, second lot (dev/gen_monstres_mesopotamie_2.py, 23/11) : « les Sept ».
	"umu_dabrutu", "sebitti",
}

# Êtres uniques : le titre dit « Apep », pas « l'Apep ».
PROPRES = {"abhartach", "aicha_kandicha", "ammit", "apep", "cath_palug", "cupidon", "dearg_due", "failinis",
		   "gwyn_ap_nudd", "illuyanka", "ladon", "lycaon", "qudar", "twrch_trwyth", "yamata_no_orochi", "zmey_gorynych",
		   # Mésopotamie, second lot (dev/gen_monstres_mesopotamie_2.py, 23/11).
		   "humbaba", "asag", "labbu", "mushmahhu",
		   # Madagascar (dev/gen_monstres_madagascar.py, 24/11) : l'ogre des contes.
		   "trimobe",
		   # Mu (dev/gen_monstres_mu.py, 26/11) : la mère des serpents.
		   "echidna",
		   # L'Hekla (dev/gen_monstres_hekla.py, 28/11) : les gardiens des neuf cercles, chacun nommé.
		   "charon", "minos", "ciacco", "plutus", "phlegyas", "furie_alecto", "furie_megere", "furie_tisiphone",
		   "geryon", "malacoda", "antee",
		   # Le Paradis (dev/gen_monstres_paradis.py, 22/12) : les quatre archanges.
		   "gabriel", "raphael", "uriel", "michel",
		   # Les grands démons de l'Enfer (dev/gen_monstres_grands_demons.py, 22/12).
		   "asmodee", "belzebuth", "mammon", "astaroth", "mephistopheles", "abaddon", "belial", "samael", "paimon",
		   "lucifugus",
		   # Yggdrasil (dev/gen_monstres_yggdrasil.py, 22/12) : trois gardiens et le serpent des racines.
		   "thrymr", "garm", "heimdall", "nidhoggr"}

# « h » aspiré : « la Harpie » et non « l'Harpie ». Hydre, Horreur, Hippogriffe, Homme Arbre
# s'élident.
H_ASPIRES = {"harpie", "hyenes", "hrimthurs", "harpie_des_suicides"}


def _dump_le_plus_recent() -> str:
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("ERREUR : aucun jsons/telluris-dump-*.json — exporter la base d'abord.")
	return dumps[-1]


def charger(chemin: str) -> list:
	"""Docs d'un export admin ou d'un dump : tableau nu, ou {"docs": [...]}."""
	with open(chemin, encoding="utf-8") as f:
		data = json.load(f)
	return data["docs"] if isinstance(data, dict) and "docs" in data else data


def accord_de(slug: str) -> dict:
	"""Champs d'accord d'une espèce, d'après les tables ci-dessus (clés absentes = faux)."""
	accord = {"genre": "f" if slug in FEMININS else "m"}
	if slug in PLURIELS:
		accord["pluriel"] = True
	if slug in PROPRES:
		accord["nom_propre"] = True
	if slug in H_ASPIRES:
		accord["h_aspire"] = True
	return accord


def _avec_accord(doc: dict, accord: dict) -> dict:
	"""Copie du doc avec les champs d'accord juste après `nom` ; les champs d'accord que la table
	ne pose plus sont retirés — la table fait autorité."""
	out = {}
	for cle, valeur in doc.items():
		if cle in CHAMPS:
			continue
		out[cle] = valeur
		if cle == "nom":
			out.update(accord)
	if "nom" not in doc:
		out.update(accord)
	return out


def main() -> None:
	doublons = FEMININS & MASCULINS
	if doublons:
		sys.exit("ERREUR : espèce(s) à la fois féminine(s) et masculine(s) : " + ", ".join(sorted(doublons)))
	table = FEMININS | MASCULINS
	for nom_table, ensemble in (("PLURIELS", PLURIELS), ("PROPRES", PROPRES), ("H_ASPIRES", H_ASPIRES)):
		inconnues = ensemble - table
		if inconnues:
			sys.exit(f"ERREUR : {nom_table} cite des espèces hors table : " + ", ".join(sorted(inconnues)))

	source = _dump_le_plus_recent()
	especes = {d["_id"]: d for d in charger(source)
			   if isinstance(d, dict) and d.get("type") == "espece" and d.get("_id")}
	slugs_dump = {i.split(":", 1)[1] for i in especes}

	manquantes = sorted(slugs_dump - table)
	fantomes = sorted(table - slugs_dump)
	if manquantes or fantomes:
		if manquantes:
			print("Espèces du dump ABSENTES de la table (à classer) :\n   " + ", ".join(manquantes))
		if fantomes:
			print("Espèces de la table ABSENTES du dump :\n   " + ", ".join(fantomes))
		sys.exit(1)

	docs, deja = [], 0
	for slug in sorted(table):
		doc = especes[f"espece:{slug}"]
		accord = accord_de(slug)
		if all(doc.get(c) == accord.get(c) for c in CHAMPS):
			deja += 1
			continue
		docs.append(_avec_accord(doc, accord))

	chemin = os.path.join(RACINE, SORTIE)
	with open(chemin, "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print(f"relu {os.path.relpath(source, RACINE)} ({len(especes)} espèces)")
	print(f"écrit {SORTIE} : {len(docs)} doc(s) — {len(FEMININS)} féminin(s), "
		  f"{len(table) - len(FEMININS)} masculin(s), {len(PLURIELS)} pluriel(s), "
		  f"{len(PROPRES)} nom(s) propre(s), {len(H_ASPIRES)} h aspiré")
	if deja:
		print(f"   dont {deja} déjà à jour en base (non réécrites)")


if __name__ == "__main__":
	main()
