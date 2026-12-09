"""Variantes d'équipement des monstres fabriquées à la volée (Auteur, 09/12) :
`utils/variantes_monstre`."""
import random

import pytest

from models import character_stats
from utils import variantes_monstre as vm


@pytest.fixture(autouse=True)
def _regles(monkeypatch):
	monkeypatch.setattr(character_stats, "MONSTRE_VARIANTE_PROBA", 1.0)
	monkeypatch.setattr(character_stats, "MONSTRE_VARIANTE_PALIER_NIVEAU",
						{"1": "commun", "3": "rare", "6": "legendaire"})
	monkeypatch.setattr(character_stats, "MONSTRE_VARIANTE_MATIERES",
						{"commun": 1, "rare": 2, "legendaire": 3})
	monkeypatch.setattr(character_stats, "MONSTRE_VARIANTE_POIDS_THEME", 4.0)
	monkeypatch.setattr(character_stats, "MONSTRE_VARIANTE_POIDS_REGION", 2.0)
	vm.reset_index()


def _mat(mid, rarete, *tags, mods=None, **extra):
	d = {"_id": mid, "type": "item", "rarete": rarete,
		 "tags": ["fabrication_arme", *tags],
		 "fabrication": {"nom": mid.split(":")[1], "modificateurs": mods or {"bonus_cc": 1}}}
	d.update(extra)
	return d


EPEE = {"_id": "item:Epee", "type": "item", "categorie": "arme", "tags": ["cac"],
		"slots": ["main_droite"], "valeur": [{"cu": 10}, {"cu": 20}]}
DEMON = {"_id": "espece:demon", "type": "espece", "tags": ["humanoide", "demon", "ia_meute"]}


def _profil(n):
	return {"_id": f"profil:n{n}", "niveau": n}


def test_palier_selon_le_niveau():
	assert vm.palier_de(None) is None
	assert vm.palier_de(_profil(1)) == "commun"
	assert vm.palier_de(_profil(2)) is None            # niveau absent du barème, sous le plus haut
	assert vm.palier_de(_profil(3)) == "rare"
	assert vm.palier_de(_profil(9)) == "legendaire"    # au-delà : le dernier


def test_seules_les_matieres_acceptees_entrent_sans_tag_dedie():
	tags_piece = {"fabrication_arme"}
	assert vm.matiere_eligible(_mat("item:a", "rare"), EPEE, tags_piece)
	variante = _mat("item:b", "rare")
	variante["fabrication"]["base_item"] = "item:Epee"   # une variante n'est pas une matière
	assert not vm.matiere_eligible(variante, EPEE, tags_piece)
	armure_seule = _mat("item:c", "rare")
	armure_seule["tags"] = ["fabrication_armure"]
	assert not vm.matiere_eligible(armure_seule, EPEE, tags_piece)
	vide = _mat("item:d", "rare")
	vide["fabrication"] = {"nom": "", "modificateurs": {}}
	assert not vm.matiere_eligible(vide, EPEE, tags_piece)


def test_rarete_du_palier_et_nombre_de_matieres():
	univers = [_mat("item:c1", "commun"), _mat("item:r1", "rare", "cuir"),
			   _mat("item:r2", "rare", "gemme"), _mat("item:r3", "rare", "tissu")]
	ch = vm.choisir_matieres(EPEE, DEMON, "rare", univers, None, {}.get, {"fabrication_arme"})
	assert len(ch) == 2 and all(m["rarete"] == "rare" for m, _q in ch)


def test_repli_sur_le_palier_inferieur():
	univers = [_mat("item:c1", "commun")]
	ch = vm.choisir_matieres(EPEE, DEMON, "legendaire", univers, None, {}.get, {"fabrication_arme"})
	assert [m["_id"] for m, _q in ch] == ["item:c1"]


def test_aucune_combinaison_interdite():
	# Deux métaux : jamais ensemble, quel que soit le tirage.
	univers = [_mat("item:fer", "rare", "metal"), _mat("item:acier", "rare", "metal")]
	ch = vm.choisir_matieres(EPEE, DEMON, "rare", univers, None, {}.get, {"fabrication_arme"})
	assert len(ch) == 1


def test_meme_triplet_meme_variante():
	univers = [_mat(f"item:r{i}", "rare", t) for i, t in enumerate(("cuir", "gemme", "tissu", "metal"))]
	a = vm.choisir_matieres(EPEE, DEMON, "rare", univers, None, {}.get, {"fabrication_arme"})
	b = vm.choisir_matieres(EPEE, DEMON, "rare", list(reversed(univers)), None, {}.get, {"fabrication_arme"})
	assert [m["_id"] for m, _ in a] == [m["_id"] for m, _ in b]


def test_poids_du_theme_et_de_la_region():
	theme = vm.tags_theme(DEMON)
	assert theme == {"demon"}                           # ni humanoide, ni ia_*
	neutre = _mat("item:n", "rare")
	infernal = _mat("item:i", "rare", "demon")
	corne = _mat("item:corne", "rare", source_espece="espece:diablotin")
	docs = {"espece:diablotin": {"tags": ["demon"]}}.get
	assert vm.poids_matiere(neutre, DEMON, None, theme, docs) == 1.0
	assert vm.poids_matiere(infernal, DEMON, None, theme, docs) == 5.0
	assert vm.poids_matiere(corne, DEMON, None, theme, docs) == 5.0
	region = {"ressources": {"item:n"}, "especes": set()}
	assert vm.poids_matiere(neutre, DEMON, region, theme, docs) == 3.0


def test_index_des_regions():
	lieux = [{"_id": "lieu:a", "rencontres": [{"espece": "espece:demon"}, {"espece": "espece:loup"}],
			  "ressources": [{"ressource": "item:soufre"}]},
			 {"_id": "lieu:b", "rencontres": [{"espece": "espece:loup"}], "ressources": []}]
	idx = vm.construire_index(lieux, lambda l: l)
	assert idx["espece:demon"] == {"ressources": {"item:soufre"}, "especes": {"espece:demon", "espece:loup"}}
	assert idx["espece:loup"]["ressources"] == {"item:soufre"}


def _env(univers):
	docs = {EPEE["_id"]: EPEE, **{m["_id"]: m for m in univers}}
	saves = []

	def save(doc):
		docs[doc["_id"]] = doc
		saves.append(doc["_id"])
	return docs, saves, save


def _find(docs):
	def f(sel):
		return [d for d in docs.values() if d.get("type") == sel.get("type")]
	return f


def test_variante_creee_puis_reutilisee(monkeypatch):
	from utils import commande
	monkeypatch.setattr(commande, "prix_variante", lambda b, m: {})
	univers = [_mat("item:r1", "rare", "cuir")]
	docs, saves, save = _env(univers)
	vid = vm.variante_pour("item:Epee", DEMON, _profil(3), docs.get, _find(docs), save)
	assert vid != "item:Epee" and docs[vid]["fabrication"]["base_item"] == "item:Epee"
	assert any(s.startswith("recette:") for s in saves)
	n = len(saves)
	assert vm.variante_pour("item:Epee", DEMON, _profil(3), docs.get, _find(docs), save) == vid
	assert len(saves) == n                               # aucune nouvelle écriture


def test_sans_ecriture_seule_une_variante_existante_est_portee():
	univers = [_mat("item:r1", "rare", "cuir")]
	docs, saves, _save = _env(univers)
	assert vm.variante_pour("item:Epee", DEMON, _profil(3), docs.get, _find(docs), None) == "item:Epee"
	assert saves == []


def test_sans_profil_ou_sans_chance_la_piece_de_base(monkeypatch):
	univers = [_mat("item:r1", "rare", "cuir")]
	docs, saves, save = _env(univers)
	assert vm.variante_pour("item:Epee", DEMON, None, docs.get, _find(docs), save) == "item:Epee"
	monkeypatch.setattr(character_stats, "MONSTRE_VARIANTE_PROBA", 0.0)
	assert vm.variante_pour("item:Epee", DEMON, _profil(3), docs.get, _find(docs), save) == "item:Epee"
	assert saves == []
