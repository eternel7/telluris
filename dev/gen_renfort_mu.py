#!/usr/bin/env python
# dev/gen_renfort_mu.py
# Renfort des monstres de Mu (Auteur, 10/12) : Mu doit être la marche juste SOUS l'Hekla.
#
# Mesure (moteur de potentiel de /admin/simulateur, au grade réel de chaque donjon, dump du 10/12) :
# les nagas et les murènes géantes valaient 150 à 220, un rang C, et ne montaient plus avec le grade
# (bêtes sans équipement) ; Échidna 430 à 445. L'Hekla, durcie le 09/12, ouvre sur Minos (575) et
# Charon (600). Cible arbitrée : rang A bas, monstres courants vers 300-350, Échidna vers 520-550.
#
# Ce que pose le lot (valeurs ABSOLUES, calibrées au moteur de potentiel, jamais recalculées) :
#   • `espece:naga`, `espece:murene_geante`, `espece:echidna` : Ag/R/F relevés, `armure_naturelle` ;
#     ces trois espèces ne servent qu'à Mu. Compositions et grades des donjons inchangés.
#     Potentiels obtenus (grade 3 / 4 / 5 / 6) : naga 217 / 316 / 326 / 330 ; murène 253 / 291 / 298 /
#     301 ; Échidna (5-6) 529 / 550. Duel contre Zora (assassin 8, rang A) : Échidna 95 % → 76 % de
#     victoires de Zora (Minos 73 %, Charon 72 %) ; nagas et murènes ne la touchent toujours pas en
#     duel (son esquive), le renfort vaut pour un personnage moyen ;
#   • `espece:murene_de_bassin` (neuve) : la murène d'AVANT, faible, pour la rencontre de la cité
#     (`lieu:mu`, zone de danger 1) et les offres d'influence d'entrée (dev/gen_influence_mu.py), avec
#     sa carcasse `item:murene_de_bassin` ;
#   • `lieu:mu` : la rencontre de la cité passe de la murène géante à la murène de bassin ;
#   • les SIX offres d'influence qui visaient la murène géante (Hemi, Tamahae ×2, Te Rangi, Matiu, le
#     Courant) : cible et texte relus de dev/gen_influence_mu.py, SEULES ces offres sont réécrites
#     dans les docs du dump (le reste de ces personnalités ne bouge pas).
#
# Idempotent : chaque doc relu au dump le plus récent, réémis seulement s'il change. Refuse TOUT le
# lot sur une anomalie (doc absent, `_id` neuf pris par un autre type, offre introuvable).
#
# Usage : python dev/gen_renfort_mu.py [--dump chemin]
# Sortie : jsons/renfort_mu_a_importer.json

import copy
import glob
import importlib.util
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = "jsons/renfort_mu_a_importer.json"

MU = "lieu:mu"
MURENE, MURENE_BASSIN = "espece:murene_geante", "espece:murene_de_bassin"
I_MURENE, I_MURENE_BASSIN = "item:murene_geante", "item:murene_de_bassin"

# slug → Ag/R/F ABSOLUS (min, max) et armure naturelle.
RENFORT = {
	"espece:naga": {"attr": {"Ag": (52, 66), "R": (52, 72), "F": (52, 72)}, "armure_naturelle": 2},
	"espece:murene_geante": {"attr": {"Ag": (52, 66), "R": (55, 75), "F": (60, 80)}, "armure_naturelle": 2},
	"espece:echidna": {"attr": {"Ag": (45, 58), "R": (90, 120)}, "armure_naturelle": 4},
}

# La murène d'avant le renfort (dev/gen_monstres_mu.py), figée ici : relire la murène géante du dump
# donnerait ses valeurs renforcées une fois le lot importé.
_ATTR_BASSIN = {"V": (5, 6), "F": (50, 70), "R": (40, 60), "Ag": (35, 50), "Vol": (25, 40), "Int": (3, 8),
				"Cha": (0, 0), "Ch": (20, 35)}
DESCRIPTION_BASSIN = (
	"Murène des bassins et des conduites de Mu, à la peau marbrée de brun et d'or, plus courte que ses "
	"aînées des failles de la lisière. Elle remonte l'eau des ouvrages jusqu'aux bassins de la cité, se "
	"sert dans les viviers et les offrandes, et mord qui plonge la main où il ne faut pas. Les pêcheurs "
	"la chassent à la gaffe ; les jardiniers disent qu'elle deviendra grande si on la laisse descendre."
)

# Offres d'influence réécrites : clé de l'offre → personnalité qui la porte.
OFFRES = {
	"les_murenes_du_bassin": "pnj:hemi_taurua",
	"les_murenes_des_galeries": "pnj:tamahae_rangiora",
	"une_peau_pour_les_relais": "pnj:tamahae_rangiora",
	"la_murene_du_bassin_des_offrandes": "pnj:te_rangi_huatahi",
	"les_murenes_des_conduites": "pnj:matiu_horomona",
	"une_peau_pour_les_caches": "pnj:le_courant",
}


def _charger_module(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


def sans_rev(doc: dict) -> dict:
	return {k: v for k, v in doc.items() if k != "_rev"}


def _attrs(table: dict) -> dict:
	return {k: {"min": a, "max": b} for k, (a, b) in table.items()}


def docs_neufs(par_id: dict) -> list:
	"""La murène de bassin et sa carcasse, bâties sur la murène géante du dump (image, jeton, son,
	carcasse) mais aux caractéristiques FIGÉES d'avant le renfort. Lu aussi par gen_influence_mu."""
	geante, carcasse = par_id[MURENE], par_id[I_MURENE]
	espece = {
		"_id": MURENE_BASSIN, "type": "espece", "nom": "Murène de bassin", "genre": "f",
		"jeton": copy.deepcopy(geante.get("jeton")), "image": geante.get("image"),
		"description": DESCRIPTION_BASSIN, "base_attributes": _attrs(_ATTR_BASSIN),
		"tags": ["animal", "aquatique", "predateur", "ia_embuscade"], "proprietes": {},
		"competences": ["competence:monstre_etreinte"], "effectif": [1, 2],
		"animation": geante.get("animation"),
	}
	item = dict(sans_rev(carcasse), _id=I_MURENE_BASSIN, nom="Carcasse de Murène de bassin",
				poids=[25, 40], description="Dépouille de Murène de bassin récupérée à l'issue du combat.",
				source_espece=MURENE_BASSIN)
	return [espece, item]


def _offres_voulues(par_id: dict) -> dict:
	"""cle → template d'offre tel que l'écrit dev/gen_influence_mu.py."""
	gim = _charger_module("gen_influence_mu")
	_, persos = gim.generer(par_id)
	voulues = {}
	for doc in persos:
		for tpl in (doc.get("influence") or {}).get("offres") or []:
			if tpl.get("cle") in OFFRES:
				voulues[tpl["cle"]] = tpl
	return voulues


def construire(par_id: dict) -> tuple:
	"""(docs à importer, erreurs). Aucune erreur ⇒ seulement les docs qui changent."""
	erreurs = []
	requis = list(RENFORT) + [MU, MURENE, I_MURENE] + sorted(set(OFFRES.values()))
	erreurs += [f"{i} absent du dump" for i in requis if i not in par_id]
	for i, t in ((MURENE_BASSIN, "espece"), (I_MURENE_BASSIN, "item")):
		if i in par_id and par_id[i].get("type") != t:
			erreurs.append(f"collision d'_id : {i} est un doc de type {par_id[i].get('type')}")
	if erreurs:
		return [], erreurs

	voulus = []
	for eid, r in RENFORT.items():
		doc = sans_rev(copy.deepcopy(par_id[eid]))
		for k, (a, b) in r["attr"].items():
			doc["base_attributes"][k] = {"min": a, "max": b}
		doc["armure_naturelle"] = r["armure_naturelle"]
		voulus.append(doc)

	voulus += docs_neufs(par_id)

	mu = sans_rev(copy.deepcopy(par_id[MU]))
	cibles = [r for r in mu.get("rencontres") or [] if r.get("espece") in (MURENE, MURENE_BASSIN)]
	if not cibles:
		erreurs.append(f"{MU} : aucune rencontre de murène à remplacer")
	for r in cibles:
		r["espece"] = MURENE_BASSIN
	voulus.append(mu)

	voulues = _offres_voulues(par_id)
	erreurs += [f"offre {c} absente de dev/gen_influence_mu.py" for c in OFFRES if c not in voulues]
	persos = {}
	for cle, pid in OFFRES.items():
		doc = persos.setdefault(pid, sans_rev(copy.deepcopy(par_id[pid])))
		offres = (doc.get("influence") or {}).get("offres") or []
		pos = [n for n, t in enumerate(offres) if t.get("cle") == cle]
		if len(pos) != 1:
			erreurs.append(f"{pid} : offre {cle} trouvée {len(pos)} fois")
			continue
		if cle in voulues:
			offres[pos[0]] = copy.deepcopy(voulues[cle])
	voulus += list(persos.values())
	for doc in persos.values():
		for tpl in doc["influence"]["offres"]:
			if tpl.get("cle") in OFFRES and (tpl["objectif"].get("cible") or "") in (MURENE, I_MURENE):
				erreurs.append(f"{doc['_id']} : {tpl['cle']} vise encore la murène géante")
	if erreurs:
		return [], erreurs
	return [d for d in voulus if d["_id"] not in par_id or sans_rev(par_id[d["_id"]]) != d], []


def _dump_le_plus_recent() -> str:
	dumps = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
	if not dumps:
		raise SystemExit("aucun dump jsons/telluris-dump-*.json")
	return dumps[-1]


def charger(chemin: str) -> dict:
	with open(chemin, encoding="utf-8") as f:
		return {d["_id"]: d for d in json.load(f)["docs"]}


def main() -> None:
	sys.stdout.reconfigure(encoding="utf-8")
	args = sys.argv[1:]
	source = args[args.index("--dump") + 1] if "--dump" in args else _dump_le_plus_recent()
	docs, erreurs = construire(charger(source))
	if erreurs:
		print("ERREUR — rien n'est écrit :")
		for e in erreurs:
			print(f"   {e}")
		sys.exit(1)
	chemin = os.path.join(RACINE, SORTIE)
	with open(chemin, "w", encoding="utf-8") as f:
		json.dump(docs, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print(f"relu {os.path.relpath(source, RACINE)}")
	print(f"écrit {SORTIE} : {len(docs)} doc(s)")
	for d in docs:
		print(f"   {d['_id']}")


if __name__ == "__main__":
	main()
