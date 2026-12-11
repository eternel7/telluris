"""Portée des recettes à trophée (dev/gen_localisation_trophees.py, Auteur 11/12) — sans base.

Le rejeu sur le dump (portées existantes, maisons restantes) se contrôle au lancement ; ici,
la règle : région légendaire ÉVIDENTE + France, sinon mondiale ; une portée posée par un autre
générateur gardée ; les deux générateurs de trophées qui posent la même portée sur leurs pièces.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev"))

from dev import gen_localisation_trophees as gen  # noqa: E402
from dev import gen_trophees, gen_trophees_legendaires  # noqa: E402
from utils import marche  # noqa: E402


class _Marche:
	"""Prédicats purs du vrai moteur ; fusion et ancêtres réduits à la chaîne `lieu_parent`."""
	est_recette_trophee = staticmethod(marche.est_recette_trophee)
	est_sur_commande = staticmethod(marche.est_sur_commande)
	portees_recette = staticmethod(marche.portees_recette)
	cles_trophee = staticmethod(marche.cles_trophee)

	def __init__(self, docs):
		self.index = {d["_id"]: d for d in docs}

	def categories_incluses(self, cat):
		return [cat]

	def portee_recette_ok(self, recette, lieu):
		chaine, l = set(), lieu
		while l:
			chaine.add(l["_id"])
			l = self.index.get(l.get("lieu_parent"))
		portees = set(marche.portees_recette(recette))
		return not portees or bool(portees & chaine)


def _monde(*recettes):
	regions = {gen_trophees.FRANCE}.union(*gen_trophees.REGIONS_TROPHEES.values(), gen.ANCIENNE)
	lieux = [{"_id": lid} for lid in sorted(regions | {"lieu:islande"})] + [
		{"_id": "lieu:reykjavik", "lieu_parent": "lieu:islande"},
		{"_id": "lieu:lutecia", "lieu_parent": "lieu:france"},
		{"_id": "lieu:arsenal_lutecia", "categorie": "grand_arsenal", "lieu_parent": "lieu:lutecia"},
		{"_id": "lieu:arsenal_reykjavik", "categorie": "grand_arsenal", "lieu_parent": "lieu:reykjavik"}]
	trophees = [{"_id": "item:twrch_trwyth_tete_morceau", "source_espece": "espece:twrch_trwyth"},
				{"_id": "item:dragon_tete", "source_espece": "espece:dragon"}]
	return lieux + trophees + list(recettes)


def _recette(rid, trophee="item:twrch_trwyth_tete_morceau", **extra):
	return {"_id": rid, "type": "recette", "lieu_categorie": "grand_arsenal", "objet_final": "X",
			"matieres_premieres": [{"item": trophee, "quantite": 1, "trophee": True},
								   {"sous_categorie": "fer", "quantite": 2}], **extra}


def test_espece_par_le_prefixe_le_plus_long():
	assert gen_trophees.espece_du_trophee("item:dragon_rouge_tete_morceau") == "dragon_rouge"
	assert gen_trophees.espece_du_trophee("item:dragon_hydre_corps") is None   # pas l'hydre
	assert gen_trophees.espece_du_trophee("item:hydre_queue_morceau") == "hydre"


def test_region_legendaire_plus_la_france_sinon_mondiale():
	assert gen_trophees.portee_trophee("item:twrch_trwyth_corps") == ["lieu:angleterre", "lieu:france"]
	assert gen_trophees.portee_trophee("item:tarasque_tete_morceau") == ["lieu:france"]
	for mondiale in ("item:dragon_tete", "item:seraphin_aile", "item:loup_geant_corps",
					 "item:prince_demon_tete", "item:wyvern_patte"):
		assert gen_trophees.portee_trophee(mondiale) == []


def test_une_espece_regionale_quitte_reykjavik():
	docs = _monde(_recette("recette:a"))
	m = _Marche(docs)
	delta, erreurs, stats = gen.construire(docs, m)
	assert not erreurs and stats["regionales"] == 1
	(apres,) = delta
	assert apres["lieu_portee"] == ["lieu:angleterre", "lieu:france"]
	assert apres["matieres_premieres"] == docs[-1]["matieres_premieres"]   # PUT complet
	assert m.portee_recette_ok(apres, m.index["lieu:arsenal_lutecia"])
	assert not m.portee_recette_ok(apres, m.index["lieu:arsenal_reykjavik"])


def test_la_portee_du_premier_lot_est_reprise_et_une_espece_sans_terre_redevient_mondiale():
	docs = _monde(_recette("recette:a", trophee="item:dragon_tete", lieu_portee=sorted(gen.ANCIENNE)))
	delta, erreurs, stats = gen.construire(docs, _Marche(docs))
	assert not erreurs and stats["mondiales"] == 1
	assert "lieu_portee" not in delta[0]


def test_une_portee_d_ailleurs_est_laissee_et_le_rejeu_est_vide():
	docs = _monde(_recette("recette:a", lieu_portee=["lieu:europe", "lieu:islande"]),
				  _recette("recette:b", lieu_portee=["lieu:angleterre", "lieu:france"]),
				  _recette("recette:c", trophee="item:dragon_tete"))
	delta, erreurs, stats = gen.construire(docs, _Marche(docs))
	assert (delta, erreurs, stats["laissees"], stats["deja"]) == ([], [], 1, 2)


def test_ni_recette_ordinaire_ni_variante():
	ordinaire = _recette("recette:o")
	ordinaire["matieres_premieres"][0].pop("trophee")
	docs = _monde(ordinaire, _recette("recette:v", sur_commande=True))
	assert gen.construire(docs, _Marche(docs))[0] == []


def test_refus_si_l_espece_du_dump_n_est_pas_celle_de_la_table():
	docs = _monde(_recette("recette:a"))
	next(d for d in docs if d["_id"] == "item:twrch_trwyth_tete_morceau")["source_espece"] = "espece:x"
	delta, erreurs, _ = gen.construire(docs, _Marche(docs))
	assert erreurs and not delta


def test_refus_si_plus_aucune_maison_dans_la_portee():
	docs = [d for d in _monde(_recette("recette:a")) if d["_id"] != "lieu:arsenal_lutecia"]
	delta, erreurs, _ = gen.construire(docs, _Marche(docs))
	assert erreurs and not delta


def test_les_generateurs_de_trophees_posent_la_meme_portee():
	for slug, p in gen_trophees.PIECES.items():
		assert gen_trophees.recette_doc(slug).get("lieu_portee", []) == gen_trophees.portee_trophee(p["trophee"])
	r = gen_trophees_legendaires.recette_trophee("grand_arsenal", "X", "item:hydre_tete", [("fer", 1)])
	assert r["lieu_portee"] == ["lieu:balkans", "lieu:france"]
	assert "lieu_portee" not in gen_trophees_legendaires.recette_trophee("grand_arsenal", "X", "item:avatar_tete", [])


def test_une_recette_qui_ne_differe_que_par_la_portee_compte_comme_en_base():
	neuve = gen_trophees.recette_doc("Pavois_de_tarasque")
	assert neuve["lieu_portee"] == ["lieu:france"]
	en_base = {k: v for k, v in neuve.items() if k != "lieu_portee"} | {"_rev": "1-x"}
	assert gen_trophees.sans_portee(en_base) == gen_trophees.sans_portee(neuve)
