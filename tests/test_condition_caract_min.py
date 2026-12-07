"""Condition de dialogue `caract_min` : `{stat: seuil}` sur les caractéristiques BRUTES (convention 3 —
un buff n'ouvre jamais une réplique), fail-closed, marque « [Int] » dérivée de la condition, contrôle du
linter et cases de l'aperçu de /admin/dialogues."""

from utils import apercu_dialogue, exigence_caract, lint_dialogues, pnj

COND = {"caract_min": {"Int": 45}}


def _ctx(caracts=None, flags=None):
	return {"caracts_brutes": caracts or {}, "flags": flags or {}}


def test_seuil_atteint_ou_depasse():
	assert pnj.condition_ok(COND, _ctx({"Int": 45}))
	assert pnj.condition_ok(COND, _ctx({"Int": 70}))


def test_seuil_non_atteint_ou_stat_absente():
	assert not pnj.condition_ok(COND, _ctx({"Int": 44}))
	assert not pnj.condition_ok(COND, _ctx({}))


def test_plusieurs_stats_en_et():
	cond = {"caract_min": {"Int": 40, "Cha": 35}}
	assert pnj.condition_ok(cond, _ctx({"Int": 40, "Cha": 35}))
	assert not pnj.condition_ok(cond, _ctx({"Int": 60, "Cha": 34}))


def test_filtre_illisible_fail_closed():
	for filtre in ({}, {"Intelligence": 40}, {"Int": "40"}, {"Int": 0}, {"Int": True}, {"Int": 4.5}, 45, "Int"):
		assert not pnj.condition_ok({"caract_min": filtre}, _ctx({"Int": 99})), filtre


def test_se_combine_aux_flags():
	cond = dict(COND, apport_offert=True)
	assert not pnj.condition_ok(cond, _ctx({"Int": 50}))
	assert pnj.condition_ok(cond, _ctx({"Int": 50}, {"apport_offert": True}))


def test_le_contexte_lit_la_caract_brute_jamais_le_buff():
	"""`caracteristiques_current` est la valeur BRUTE : les buffs vivent ailleurs (`effets_actifs`) et
	n'entrent pas dans le contexte."""
	perso = {"caracteristiques_current": {"Int": 38}, "effets_actifs": [{"stat": "Int", "valeur": 20}]}
	ctx = pnj.contexte_dialogue(perso, {}, lambda _l: 0)
	assert ctx["caracts_brutes"] == {"Int": 38}
	assert not pnj.condition_ok(COND, ctx)


def test_condition_structuree_des_deux_cotes():
	assert "caract_min" in pnj.CONDITIONS_STRUCTUREES
	assert "caract_min" in lint_dialogues.CONDITIONS_STRUCTUREES


def _doc(filtre, autre=None):
	choix = [{"id": "x", "label": "« Pourquoi ? »", "condition": {"caract_min": filtre}, "next": "fin"},
			 {"id": "fin", "label": "fin", "next": "fin"}]
	if autre is not None:
		choix.insert(1, {"id": "y", "label": "y", "condition": autre, "next": "fin"})
	return {"_id": "pnj:test", "type": "pnj", "dialogue": {"noeud_depart": "a", "noeuds": {
		"a": {"texte": "…", "choix": choix}}}}


def test_marque_derivee_dans_l_ordre_des_stats_sans_les_seuils():
	vue = pnj.noeud_client(_doc({"Cha": 35, "Int": 40}), "a", _ctx({"Int": 40, "Cha": 35}))
	x = next(c for c in vue["choix"] if c["id"] == "x")
	ordre = [s for s in exigence_caract.STATS if s in ("Cha", "Int")]
	assert x["caract"] == ordre
	assert "40" not in str(x["caract"]) and "35" not in str(x["caract"])
	fin = next(c for c in vue["choix"] if c["id"] == "fin")
	assert fin["caract"] == []


def test_aucune_marque_sur_une_condition_mal_formee():
	assert pnj.stats_de_condition({"caract_min": {"Int": "x"}}) == []
	assert pnj.stats_de_condition(None) == []


def test_choix_masque_sous_le_seuil():
	vue = pnj.noeud_client(_doc({"Int": 45}), "a", _ctx({"Int": 30}))
	assert [c["id"] for c in vue["choix"]] == ["fin"]
	assert pnj.choix_valide(_doc({"Int": 45}), "a", "x", _ctx({"Int": 30})) is None


def test_linter_accepte_un_filtre_bien_forme():
	rapport = lint_dialogues.analyser([_doc({"Int": 45, "Vol": 30})])
	assert rapport["erreurs"] == 0, rapport["trouvailles"]


def test_linter_signale_un_filtre_fautif():
	for filtre in ({}, {"Intelligence": 40}, {"Int": "40"}, {"Int": 0}, {"Int": False}, "Int"):
		rapport = lint_dialogues.analyser([_doc(filtre)])
		assert rapport["erreurs"] >= 1, filtre


def test_apercu_inventorie_les_stats_et_lit_les_saisies():
	doc = _doc({"Int": 45}, autre={"caract_min": {"Cha": 30}})
	inv = apercu_dialogue.inventaire_conditions(doc)
	assert inv["caract_min"] == sorted(["Int", "Cha"])
	assert "caract_min" not in inv["flags"]
	ouvert = apercu_dialogue.apercu(doc, None, {"caracts": {"Int": 45}})
	x = next(c for c in ouvert["noeud"]["choix"] if c["id"] == "x")
	assert x["visible"] and x["caract"] == ["Int"]
	ferme = apercu_dialogue.apercu(doc, None, {"caracts": {"Int": "beaucoup"}})
	assert not next(c for c in ferme["noeud"]["choix"] if c["id"] == "x")["visible"]
