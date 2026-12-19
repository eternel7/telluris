# tests/test_achat_groupe.py
#
# Achat groupé (⋮ de la ligne d'achat et du bouton Commander) : `marche.quantite_lot` lit la
# requête, `marche.prix_lot_achat` donne les coûts CUMULÉS servis au client (`prix_lot`) et
# appliqués par `buy_item` — chaque exemplaire au prix du rayon restant, comme acheté seul.
# Côté commande : tests/test_commande_payload.py § Commande groupée.

import pytest

from utils import marche


def test_quantite_absente_vaut_un():
	assert marche.quantite_lot(None) == 1


@pytest.mark.parametrize("valeur", [1, 5, marche.LOT_ACHAT_MAX, "3"])
def test_quantite_dans_le_lot(valeur):
	assert marche.quantite_lot(valeur) == int(valeur)


@pytest.mark.parametrize("valeur", [0, -1, marche.LOT_ACHAT_MAX + 1, "x", True, [2]])
def test_quantite_hors_lot_refusee(valeur):
	assert marche.quantite_lot(valeur) is None


def test_cumuls_un_exemplaire_par_cran_de_stock():
	# Chaque cran = le prix de `prix_marche` au stock restant : la même source que la liste.
	qty, cible = 5, 5
	cumuls = marche.prix_lot_achat(None, "item:x", 10, 40, qty, cible)
	attendus, total = [], 0
	for k in range(qty):
		total += marche.prix_marche(None, "item:x", 10, 40, "achat", qty - k, cible)
		attendus.append(total)
	assert cumuls == attendus
	assert cumuls[0] == marche.prix_marche(None, "item:x", 10, 40, "achat", qty, cible)


def test_cumuls_bornes_par_le_rayon_et_par_le_lot():
	assert len(marche.prix_lot_achat(None, "item:x", 10, 40, 3, 5)) == 3
	assert len(marche.prix_lot_achat(None, "item:x", 10, 40, 50, 5)) == marche.LOT_ACHAT_MAX
	assert marche.prix_lot_achat(None, "item:x", 10, 40, 0, 5) == []


def test_cumuls_croissants():
	cumuls = marche.prix_lot_achat(None, "item:x", 10, 40, 8, 4)
	assert all(b > a for a, b in zip(cumuls, cumuls[1:]))
