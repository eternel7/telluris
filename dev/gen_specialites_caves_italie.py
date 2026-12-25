"""Spécialités de CAVE d'ITALIE : les boissons des caves de Rome (sans elles, aucune recette de
cave ne couvre l'Italie, donc ni Achat-Vente, ni commande, ni course dans ces six boutiques).

    python dev/gen_specialites_caves_italie.py [chemin/vers/telluris-dump-*.json]

Sortie : jsons/specialites_caves_italie_a_importer.json (carte d'import de /admin), delta seul.

Portée `lieu:italie` : toute cave posée plus tard dans une autre cité italienne en hérite.
Matières : que des feuilles existantes, livrées par l'atelier ; aucune matière neuve. ⚠️ Jamais
`item:Eau_de_vie` : ses caves sont de portée France, ce serait ici une fausse feuille.

⚠️ Rien n'est écrit si : un `_id` est pris par un doc différent (identique ⇒ sauté) ; un intrant n'a
pas de doc ou n'est pas livré à la cave ; une recette n'est pas servie à toutes les caves d'Italie, et
à elles seules.
"""

import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_specialites_france import _atteignables, brancher_moteur, charger, chemin_dump  # noqa: E402
from gen_specialites_chartres_rhemi import CAVE  # noqa: E402

SORTIE = os.path.join(RACINE, "jsons", "specialites_caves_italie_a_importer.json")
ITALIE = "lieu:italie"

# slug → (nom, icon, rareté, poids, effets, intrants [(item_id, qté)], quantité produite, description)
PRODUITS = {
	"Falerne": (
		"Falerne", "🍷", "rare", 1.0,
		{"pm": 18, "duree": 8, "buffs": {"Cha": 4}},
		[("item:Raisin", 8), ("item:Miel", 1)], 2,
		"Vin ambré des coteaux de Campanie, vieilli en amphore jusqu'à prendre la couleur du miel. "
		"À Rome, on casse le sceau devant l'invité, pour qu'il voie ce qu'il vaut."),
	"Grappa": (
		"Grappa", "🥃", "peu_commun", 0.7,
		{"pm": 16, "duree": 8, "buffs": {"Vol": 3}},
		[("item:Raisin", 5)], 2,
		"Peaux et pépins du pressoir, passés au feu de l'alambic. Une gorgée réchauffe, deux font "
		"parler fort, et à la troisième on se découvre des amis dans toute la salle."),
	"Passum": (
		"Passum", "🍇", "peu_commun", 0.8,
		{"pm": 14, "duree": 6, "buffs": {"Int": 3}},
		[("item:raisins_secs", 4), ("item:Vin_de_pays", 1)], 2,
		"Vin doux de raisins séchés sur la paille, puis gonflés dans le vin avant d'être pressés. "
		"Les gens de plume en gardent un gobelet près de l'encrier."),
	"Mulsum": (
		"Mulsum", "🍯", "peu_commun", 1.0,
		{"pv": 10, "duree": 6, "buffs": {"R": 3}},
		[("item:Vin_de_pays", 2), ("item:Miel", 1)], 2,
		"Vin où l'on a fondu du miel, servi tiède en ouverture de repas. Les vieux Romains lui "
		"doivent leur grand âge, à les entendre."),
	"Vin_des_collines_d_Albe": (
		"Vin des collines d'Albe", "🥂", "commun", 1.0,
		{"pv": 8, "duree": 6, "buffs": {"Ag": 2}},
		[("item:Raisin", 4)], 2,
		"Petit blanc des collines au sud de Rome, tiré du tonneau et bu dans l'année. On le trouve "
		"sur toutes les tables du peuple, à côté du pain et des olives."),
	"Posca": (
		"Posca", "🏺", "commun", 1.0,
		{"pv": 10, "duree": 6, "buffs": {"F": 2}},
		[("item:Vin_de_pays", 1), ("item:Eau_de_source", 2)], 3,
		"Vin tourné, noyé d'eau fraîche. C'est aigre et ça coupe la soif : les gladiateurs en "
		"vident une cruche entre deux passes d'armes."),
}


def produit_docs(slug: str) -> tuple:
	"""(item, recette) d'un produit : même forme que les autres lots de cave."""
	nom, icon, rarete, poids, effets, intrants, quantite, desc = PRODUITS[slug]
	item = {
		"_id": "item:" + slug, "type": "item", "nom": nom, "description": desc, "icon": icon,
		"rarete": rarete, "categorie": "consommable", "sous_categorie": "boisson",
		"slots": [], "tags": [], "poids": poids, "effets": effets,
	}
	recette = {
		"_id": "recette:specialite_%s" % slug.lower(), "type": "recette",
		"lieu_categorie": CAVE, "lieu_portee": ITALIE,
		"objet_final": slug, "quantite_produite": quantite,
		"matieres_premieres": [{"item": cle, "quantite": q} for (cle, q) in intrants],
	}
	return item, recette


def construire_lot() -> list:
	return [doc for slug in PRODUITS for doc in produit_docs(slug)]


def main() -> int:
	source = chemin_dump()
	docs = charger(source)
	index = {d["_id"]: d for d in docs if isinstance(d, dict) and d.get("_id")}
	_cs, marche = brancher_moteur(docs, index)

	erreurs, nouveaux = [], []
	for doc in construire_lot():
		existant = index.get(doc["_id"])
		if existant is None:
			nouveaux.append(doc)
		elif {k: v for k, v in existant.items() if k != "_rev"} != doc:
			erreurs.append("%s : _id déjà pris par un autre doc" % doc["_id"])
	for doc in nouveaux:    # la vue du moteur devient l'état d'APRÈS l'import
		index[doc["_id"]] = doc
		docs.append(doc)
	marche.reset_prix_cache()

	lieux = [d for d in docs if isinstance(d, dict) and d.get("type") == "lieu"]
	caves = [L for L in lieux if CAVE in marche.categories_incluses(L.get("categorie") or "")
			 and ITALIE in marche.portees_lieu(L)]
	if not caves:
		erreurs.append("aucune cave sous %s" % ITALIE)
	servies = {L["_id"]: {r.get("_id") for r in marche.recettes_lieu(L)} for L in lieux}
	for slug, spec in PRODUITS.items():
		rid = "recette:specialite_%s" % slug.lower()
		if {i for i, ids in servies.items() if rid in ids} != {L["_id"] for L in caves}:
			erreurs.append("%s : servie ailleurs qu'aux caves d'Italie, ou pas à toutes" % rid)
		for cle, _q in spec[5]:
			if cle not in index:
				erreurs.append("%s : intrant %s sans doc" % (slug, cle))
			elif any(cle not in _atteignables(marche, L) for L in caves):
				erreurs.append("%s : %s n'est pas livré aux caves d'Italie (fausse feuille)" % (slug, cle))

	if erreurs:
		print("ABANDON, aucun fichier écrit :")
		for e in erreurs:
			print("   ✗ %s" % e)
		return 1
	print("Dump lu : %s ; caves servies : %d" % (os.path.basename(source), len(caves)))
	if not nouveaux:
		print("base à jour : aucun fichier écrit")
		return 0
	with open(SORTIE, "w", encoding="utf-8") as f:
		json.dump(nouveaux, f, ensure_ascii=False, indent=2)
		f.write("\n")
	print("→ %s (%d docs)" % (os.path.relpath(SORTIE, RACINE), len(nouveaux)))
	return 0


if __name__ == "__main__":
	sys.exit(main())
