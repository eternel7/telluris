"""Portée des recettes à trophée (dev/gen_localisation_trophees.py, Auteur 11/12) — sans base.

Le rejeu sur le dump (portées existantes, maisons restantes) se contrôle au lancement ; ici,
la règle : Europe hors Islande, une recette déjà portée gardée, et les deux générateurs de
trophées qui posent la même portée sur leurs pièces neuves.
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

	def __init__(self, docs):
		self.index = {d["_id"]: d for d in docs}

	def categories_incluses(self, cat):
		return [cat]

	def portee_recette_ok(self, recette, lieu):
		chaine, l = set(), lieu
		while l:
			chaine.add(l["_id"])
			l = self.index.get(l.get("lieu_parent"))
		return not marche.portees_recette(recette) or bool(set(marche.portees_recette(recette)) & chaine)


def _monde(*recettes):
	lieux = [{"_id": lid, "type": "lieu"} for lid in gen.PORTEE_TROPHEES] + [
		{"_id": "lieu:islande"}, {"_id": "lieu:reykjavik", "lieu_parent": "lieu:islande"},
		{"_id": "lieu:lutecia", "lieu_parent": "lieu:france"},
		{"_id": "lieu:arsenal_lutecia", "categorie": "grand_arsenal", "lieu_parent": "lieu:lutecia"},
		{"_id": "lieu:arsenal_reykjavik", "categorie": "grand_arsenal", "lieu_parent": "lieu:reykjavik"}]
	return lieux + list(recettes)


def _recette(rid, **extra):
	return {"_id": rid, "type": "recette", "lieu_categorie": "grand_arsenal", "objet_final": "X",
			"matieres_premieres": [{"item": "item:minotaure_tete", "quantite": 1, "trophee": True},
								   {"sous_categorie": "fer", "quantite": 2}], **extra}


def test_la_portee_est_l_europe_sans_l_islande():
	assert "lieu:islande" not in gen.PORTEE_TROPHEES
	assert {"lieu:france", "lieu:angleterre"} <= set(gen.PORTEE_TROPHEES)


def test_une_recette_mondiale_est_localisee_et_reykjavik_la_perd():
	docs = _monde(_recette("recette:a"))
	m = _Marche(docs)
	delta, erreurs, stats = gen.construire(docs, m)
	assert not erreurs and stats["localisees"] == 1
	(apres,) = delta
	assert apres["lieu_portee"] == gen.PORTEE_TROPHEES
	assert apres["matieres_premieres"] == docs[-1]["matieres_premieres"]   # PUT complet
	assert m.portee_recette_ok(apres, m.index["lieu:arsenal_lutecia"])
	assert not m.portee_recette_ok(apres, m.index["lieu:arsenal_reykjavik"])


def test_une_recette_deja_portee_est_laissee_et_le_rejeu_est_vide():
	docs = _monde(_recette("recette:a", lieu_portee=["lieu:europe", "lieu:islande"]),
				  _recette("recette:b", lieu_portee=list(gen.PORTEE_TROPHEES)))
	delta, erreurs, stats = gen.construire(docs, _Marche(docs))
	assert (delta, erreurs, stats["deja_portees"]) == ([], [], 2)


def test_ni_recette_ordinaire_ni_variante():
	ordinaire = _recette("recette:o")
	ordinaire["matieres_premieres"][0].pop("trophee")
	docs = _monde(ordinaire, _recette("recette:v", sur_commande=True))
	assert gen.construire(docs, _Marche(docs))[0] == []


def test_refus_si_plus_aucune_maison_dans_la_portee():
	docs = [d for d in _monde(_recette("recette:a")) if d["_id"] != "lieu:arsenal_lutecia"]
	delta, erreurs, _ = gen.construire(docs, _Marche(docs))
	assert erreurs and not delta


def test_les_generateurs_de_trophees_posent_la_meme_portee():
	slug = next(iter(gen_trophees.PIECES))
	assert gen_trophees.recette_doc(slug)["lieu_portee"] == gen.PORTEE_TROPHEES
	r = gen_trophees_legendaires.recette_trophee("grand_arsenal", "X", "item:t", [("fer", 1)])
	assert r["lieu_portee"] == gen.PORTEE_TROPHEES


def test_une_recette_qui_ne_differe_que_par_la_portee_compte_comme_en_base():
	slug = next(iter(gen_trophees.PIECES))
	neuve = gen_trophees.recette_doc(slug)
	en_base = {k: v for k, v in neuve.items() if k != "lieu_portee"} | {"_rev": "1-x"}
	assert gen_trophees.sans_portee(en_base) == gen_trophees.sans_portee(neuve)
