# tests/test_cout_pm.py
#
# Évaluateur COMMUN du coût en PM (utils/cout_pm.py) : compétences et sorts.
#   · au standard de sa forme, une capacité coûte base du niveau × coef de forme × prime ;
#   · un montant plus fort coûte plus, borné à ×0,5 / ×2 ; un coût en PV rend moins cher ;
#   · sans effet mesurable, maintenue hors posture ou avec un effet non mesuré : None ;
#   · toute compétence du générateur 1 → 10 est à son standard (rapport 1).

import copy
import importlib.util
import os
import sys

import pytest

from utils import cout_pm as C

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV = os.path.join(RACINE, "dev")


def _frappe(niveau=7, degats=None, **champs):
	doc = {"type": "competence", "mode": "active", "niveau": niveau, "cible": "ennemi",
		   "jet": "cc", "portee": 1, "effets": {"degats": degats or C.ECHELLE["des"][niveau - 1]}}
	doc.update(champs)
	return doc


def test_au_standard_le_cout_est_la_base_du_niveau():
	base = C.ECHELLE["pm"][7 - 1]
	assert C.rapport(_frappe()) == 1
	assert C.evaluer(_frappe(), "competence") == base
	assert C.evaluer(_frappe(), "sort") == round(base * C.PRIME_FAMILLE["sort"])


def test_zone_large_au_standard_paie_son_coefficient():
	# Danse des dagues : carré r2 autour du lanceur, dés de zone large.
	doc = _frappe(degats=C.ECHELLE["des_large"][7 - 1],
				  zone={"forme": "carre", "origine": "lanceur", "rayon": 2})
	assert C.forme_de(doc) == "zone"
	assert C.evaluer(doc, "competence") == round(C.ECHELLE["pm"][7 - 1] * C.COEF_PM_ZONE["large"])


def test_un_montant_plus_fort_coute_plus_dans_les_bornes():
	std = C.moyenne(C.ECHELLE["des"][7 - 1], 7)
	fort = _frappe(degats=str(round(std * 1.5)))
	assert C.rapport(fort) == pytest.approx(round(std * 1.5) / std)
	assert C.evaluer(fort, "competence") > C.evaluer(_frappe(), "competence")
	assert C.rapport(_frappe(degats="200")) == C.RAPPORT_MAX
	assert C.rapport(_frappe(degats="1")) == C.RAPPORT_MIN


def test_les_formules_se_lisent_a_la_caract_de_reference():
	# 30 + 4 × 7 = 58 ⇒ {Ag/8} = 7 : Assassinat (3D10+{Ag/8}) vaut le standard 3D10+7.
	assert C.moyenne("3D10+{Ag/8}", 7) == C.moyenne("3D10+7", 7)
	assert C.moyenne("-3-{Int/10}", 7) == -8


def test_moyenne_des_rapports_et_cout_pv_a_l_envers():
	n = 7
	entrave = {"niveau": n, "cible": "ennemi", "effets": {
		"degats": C.ECHELLE["des_entrave"][n - 1], "buffs": {"Ag": -2 * C.ECHELLE["malus"][n - 1]},
		"duree": C.ECHELLE["duree"][n - 1]}}
	assert C.forme_de(entrave) == "entrave"
	assert C.rapport(entrave) == pytest.approx((1 + 2 + 1) / 3)
	soin = {"niveau": n, "cible": "allie", "effets": {"pv": C.ECHELLE["soin"][n - 1],
													  "cout_pv": 2 * C.ECHELLE["cout_pv"][n - 1]}}
	assert C.rapport(soin) == pytest.approx((1 + 0.5) / 2)


def test_sans_mesure_complete_aucun_cout_propose():
	assert C.evaluer({"niveau": 3, "cible": "ennemi", "invocation": {"nombre": 1}}, "sort") is None
	assert C.evaluer({"niveau": 3, "cible": "ennemi", "effets": {"silence": 1, "duree": 2}}, "sort") is None
	vol = {"niveau": 6, "cible": "soi", "effets": {"vol": 1, "buffs": {"V": 2}}}
	assert C.non_mesures(vol) == ["vol"] and C.evaluer(vol, "sort") is None
	mur = _frappe(maintien=3)
	assert C.evaluer(mur, "sort") is None


def test_niveau_0_prend_le_niveau_1_reduit():
	assert C.echelle("pm", 0) == C.ECHELLE["pm"][0] * C.NIVEAU_0
	assert C.echelle("des", 0) == C.moyenne(C.ECHELLE["des"][0], 1) * C.NIVEAU_0


def test_taille_zone_couvre_les_formes():
	t = C.taille_zone
	assert t(None) is None
	assert t({"forme": "rectangle", "longueur": 1, "largeur": 3}) == "petite"
	assert [t({"forme": "cone", "longueur": n}) for n in (2, 3, 4)] == ["petite", "moyenne", "large"]
	assert [t({"forme": "carre", "rayon": r}) for r in (1, 2)] == ["moyenne", "large"]
	assert [t({"forme": "cercle", "rayon": r}) for r in (1, 2, 3)] == ["petite", "moyenne", "large"]


def _module(nom):
	if DEV not in sys.path:
		sys.path.insert(0, DEV)
	spec = importlib.util.spec_from_file_location(nom, os.path.join(DEV, nom + ".py"))
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


def test_toute_competence_du_generateur_est_a_son_standard():
	gen = _module("gen_competences_1_10")
	assert gen.ECHELLE is C.ECHELLE
	vues = 0
	for voc in sorted(gen.PROFILS):
		for e in gen.charger_entrees(voc):
			if e["mode"] != "active" or e["archetype"] == "libre":
				continue
			doc = gen.construire_doc(e, voc)
			assert C.evaluer(doc, "competence") == doc["cout_pm"], doc["_id"]
			vues += 1
	assert vues


def test_gen_cout_pm_reemet_tout_le_perimetre_cout_seul():
	gen = _module("gen_cout_pm")
	docs = [
		dict(_frappe(degats="200"), _id="competence:forte", _rev="1-a", nom="Forte", cout_pm=29),
		{"_id": "competence:monstre_x", "type": "competence", "mode": "active", "cout_pm": 5},
		{"_id": "competence:passive", "type": "competence", "mode": "passive"},
		{"_id": "sort:invoc", "_rev": "2-b", "type": "sort", "niveau": 3, "cout_pm": 20,
		 "invocation": {"nombre": 1}},
	]
	sortie, lignes = gen.construire(copy.deepcopy(docs))
	par_id = {d["_id"]: d for d in sortie}
	assert set(par_id) == {"competence:forte", "sort:invoc"}
	assert all("_rev" not in d for d in sortie)
	assert par_id["competence:forte"]["cout_pm"] == C.evaluer(docs[0], "competence") != 29
	assert {k for k in par_id["competence:forte"] if par_id["competence:forte"][k] != docs[0].get(k)} == {"cout_pm"}
	assert par_id["sort:invoc"]["cout_pm"] == 20
	assert [l["garde"] for l in lignes if l["id"] == "sort:invoc"] == ["invocation"]
