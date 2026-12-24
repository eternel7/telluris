"""Catalogue d'admin /admin/matieres (utils/catalogue_matieres)."""
import pytest

from utils import catalogue_matieres as cm
from utils import commande
from utils import fabrication


def _matiere(_id, mods, rarete="rare", tags=("fabrication_arme",), **kw):
	return {"_id": _id, "type": "item", "nom": _id[5:], "categorie": "composant",
			"rarete": rarete, "tags": list(tags), "fabrication": {"nom": "x", "modificateurs": mods}, **kw}


@pytest.mark.parametrize("notation, attendu", [
	("", 0), (None, 0), (6, 3.5), ("1D6", 3.5), ("1D6+1", 4.5), ("2D4-1D6", 1.5), ("-1D4", -2.5),
])
def test_moyenne_des(notation, attendu):
	assert cm.moyenne_des(notation) == pytest.approx(attendu)


def test_seules_les_matieres_qui_apportent_sont_listees():
	docs = [_matiere("item:croc", {"bonus_cc": 1}),
			{"_id": "item:fer", "type": "item", "nom": "Fer"},                 # aucun bloc
			{"_id": "item:vide", "type": "item", "fabrication": {"modificateurs": {"slots": ["tete"]}}}]
	assert [e["id"] for e in cm.catalogue(docs)["entrees"]] == ["item:croc"]


def test_chiffres_lus_comme_le_faconnage_bareme_compris():
	"""Le chiffre de dégâts écrit n'est PAS lu : la rareté donne la valeur (`BAREME_DEGATS`)."""
	doc = _matiere("item:croc", {"bonus_degats": 9, "bonus": {"F": 2}, "valeur": {"facteur": 1.5},
								 "effets": {"buffs": {"Ag": -2}, "duree": 3}}, rarete="tres_rare")
	des, fixe = fabrication.BAREME_DEGATS["tres_rare"]
	vals = cm.valeurs_matiere(doc)
	assert vals["bonus_degats"] == fixe
	assert vals["des"] == pytest.approx(cm.moyenne_des(des))
	assert vals["bonus.F"] == 2 and vals["valeur"] == 1.5
	assert vals["effets.buffs.Ag"] == -2 and vals["effets.duree"] == 3
	assert vals["rarete"] == cm.echelle_raretes().index("tres_rare") + 1


def test_colonnes_derivees_des_donnees_dans_l_ordre_des_groupes():
	docs = [_matiere("item:a", {"bonus_pv": 2, "bonus": {"Vol": 1, "F": 1}}),
			_matiere("item:b", {"effets": {"regen_pv": 1}})]
	cles = [c["cle"] for c in cm.catalogue(docs)["colonnes"]]
	# Aucune colonne que nulle matière ne porte ; caractéristiques dans l'ordre du moteur.
	assert "bonus_cc" not in cles and "bonus_pa" not in cles
	assert cles.index("bonus_pv") < cles.index("bonus.F") < cles.index("bonus.Vol") \
		< cles.index("effets.regen_pv") < cles.index("rarete")


def test_familles_des_pieces_ouvertes_par_un_tag_relues_dans_le_moteur():
	"""Un tag ouvre les pièces dont `commande.tags_fabrication` le contient ; leur famille
	vient de `fabrication.famille_piece` (anneau = bijou), les variantes ne comptent pas."""
	casque = {"_id": "item:casque", "type": "item", "categorie": "armure", "slots": ["tete"]}
	anneau = {"_id": "item:anneau", "type": "item", "categorie": "armure", "slots": ["anneau_1"]}
	variante = {**casque, "_id": "item:casque_ab12", "fabrication": {"base_item": "item:casque"}}
	docs = [_matiere("item:a", {"bonus_pv": 2}, tags=("fabrication_armure",)), casque, anneau, variante]
	assert "fabrication_armure" in commande.tags_fabrication(casque)
	(fam,) = cm.catalogue(docs)["familles"]
	assert fam["tag"] == "fabrication_armure"
	assert fam["pieces"] == 2 and fam["familles"] == ["armure", "bijou"]


def test_tag_sans_piece_reste_liste_a_zero():
	(fam,) = cm.catalogue([_matiere("item:a", {"bonus_cc": 1}, tags=("fabrication_arc",))])["familles"]
	assert fam["pieces"] == 0 and fam["familles"] == []


def test_regles_de_famille_servies_telles_que_le_moteur():
	cat = cm.catalogue([_matiere("item:a", {"bonus_cc": 1})])
	assert cat["cles_par_famille"] == {f: sorted(c) for f, c in fabrication.CLES_PAR_FAMILLE.items()}
	assert set(cat["cles_filtrees"]) == set(fabrication.CLES_FILTREES_FAMILLE)
	# Chaque colonne fixe déclare la clé de fabrication qu'elle lit : sinon le grisé mentirait.
	assert all(src in fabrication.CLES_MODIFIABLES for _c, _l, _g, src in cm.COLONNES_FIXES)


@pytest.mark.parametrize("champs, attendu", [
	({"source_espece": "espece:abaddon", "loot_defaut": True}, "butin"),
	({"source_espece": "espece:geryon", "portion_de": "item:geryon"}, "decoupe"),
	# Matière légendaire : elle garde la trace de l'espèce, mais sort d'un atelier.
	({"source_espece": "espece:tarasque", "sous_categorie": "matiere_legendaire"}, "autre"),
	({}, "autre"),
])
def test_provenance_deduite_du_doc(champs, attendu):
	cat = cm.catalogue([_matiere("item:a", {"bonus_cc": 1}, **champs)])
	assert cat["entrees"][0]["provenance"] == attendu
	assert attendu in {p["cle"] for p in cat["provenances"]}


def test_creature_unique_lue_sur_l_espece():
	"""La dépouille ne porte pas le tag : c'est l'espèce qui dit si la créature est unique."""
	docs = [_matiere("item:abaddon", {"bonus_pv": 1}, source_espece="espece:abaddon"),
			_matiere("item:lonza", {"bonus_pv": 1}, source_espece="espece:lonza"),
			_matiere("item:fer", {"bonus_pv": 1})]
	especes = [{"_id": "espece:abaddon", "tags": ["boss", "unique"]}, {"_id": "espece:lonza", "tags": ["monstre"]}]
	assert [e["id"] for e in cm.catalogue(docs, especes)["entrees"] if e["creature_unique"]] == ["item:abaddon"]
	# Espèces illisibles ⇒ aucune créature unique, la page reste servie.
	assert not any(e["creature_unique"] for e in cm.catalogue(docs, None)["entrees"])
