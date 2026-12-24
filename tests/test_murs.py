# tests/test_murs.py
#
# MURS dressés (`utils/murs.py`) et leur branchement au moteur : pose, blocage, vue, assaut,
# percée des monstres, terme. Géométrie : mêmes cas que dev/test_murs_client.js.

import os

import pytest

from utils import capacites_monstre, combat as combat_mod, murs, murs_visuels, sorts as sorts_util
from utils.combat import (_line_of_sight, _occupied_set, _run_monster_turn, get_combat_grid,
						  resolve_action)
from _fixtures_magie import combat, joueur, monstre, sort, textes


@pytest.fixture(autouse=True)
def _des_fixes(monkeypatch):
	"""d100 à 50 (touche, pas de critique), chaque autre dé à 2."""
	monkeypatch.setattr(combat_mod.random, "randint", lambda a, b: 50 if b == 100 else 2)


def _mur(pm=5, portee=5, **bloc):
	return sort(cout_pm=pm, portee=portee, nom="Mur d'essai", icon="🧱",
				mur={"forme": "barre", "cases": 3, "pv": 30, "pa": 2, "duree": 12, **bloc})


def _pose(doc, x, y, **bloc):
	res = resolve_action(doc, "sort", dx=x, dy=y, sort=_mur(**bloc))
	assert not res.get("error"), res
	return murs.segments(doc)


def _cases(doc):
	return sorted(murs.case_de(s) for s in murs.segments(doc))


def _tour(doc, m):
	doc["acteur_courant_index"] = doc["ordre_initiative"].index(m["id"])
	_run_monster_turn(doc, m, get_combat_grid(doc))


# ── Bloc et chiffres ─────────────────────────────────────────────────────────────

def test_sans_bloc_ou_sans_pv_il_ny_a_pas_de_mur():
	assert murs.normaliser_mur(None) is None and murs.normaliser_mur({"cases": 3}) is None
	assert sort()["doc"]["mur"] is None


@pytest.mark.parametrize("duree, attendu", [(1, murs.DUREE_MIN), (18, 18), (99, murs.DUREE_MAX)])
def test_la_duree_tient_entre_12_et_24_rounds(duree, attendu):
	mur = murs.normaliser_mur({"pv": 10, "duree": duree})
	assert murs.resoudre(mur, lambda v: int(v))["duree"] == attendu
	assert (murs.DUREE_MIN, murs.DUREE_MAX) == (12, 24)


def test_formules_et_renforts_de_composant():
	doc = _mur(pv="30+{Int/3}", duree="12+{Int/20}")["doc"]
	assert sorts_util.mur_effectif(doc, {"Int": 60})["pv"] == 50
	doc["mur"].update(pv_bonus=5, pv_pct=50, duree_bonus=2)
	assert {k: sorts_util.mur_effectif(doc, {"Int": 60})[k] for k in ("pv", "duree")} \
		== {"pv": 80, "duree": 17}


def test_un_mur_ne_se_lance_ni_hors_combat_ni_par_un_monstre():
	doc = _mur()["doc"]
	assert sorts_util.capacite_utilisable_combat(doc)
	assert not sorts_util.capacite_utilisable_exploration(doc)
	assert not capacites_monstre.sort_lancable_par_ia(doc)


# ── Pose ─────────────────────────────────────────────────────────────────────────

def test_barre_en_travers_de_l_axe_et_pm_debites():
	j = joueur(x=1, y=3)
	doc = combat([j], [monstre(x=9, y=3)])
	pm = j["currentPM"]
	_pose(doc, 4, 3)
	assert _cases(doc) == [(4, 2), (4, 3), (4, 4)]
	assert j["currentPM"] == pm - 5


def test_barre_reportee_quand_le_terrain_arrete_un_cote():
	cells = [[1] * 12 for _ in range(9)]
	cells[4][4] = 0
	doc = combat([joueur(x=1, y=3)], [monstre(x=9, y=3)], cells=cells)
	_pose(doc, 4, 3)
	assert _cases(doc) == [(4, 1), (4, 2), (4, 3)]


def test_case_occupee_sautee_et_refus_sans_debit():
	j = joueur(x=1, y=3)
	doc = combat([j], [monstre(x=4, y=2)])
	pm = j["currentPM"]
	for x, y in ((4, 2), (9, 3), (99, 3)):   # occupée, hors de portée, hors carte
		assert resolve_action(doc, "sort", dx=x, dy=y, sort=_mur()).get("error")
	assert resolve_action(doc, "sort", sort=_mur()).get("error")
	assert j["currentPM"] == pm and not murs.segments(doc)
	_pose(doc, 4, 3)
	assert _cases(doc) == [(4, 3), (4, 4)]


def test_anneau_autour_de_la_cible():
	doc = combat([joueur(x=1, y=3)], [monstre(x=4, y=3)])
	_pose(doc, 4, 3, forme="anneau", cases=8)
	assert len(_cases(doc)) == 8 and (4, 3) not in _cases(doc)


def test_un_seul_mur_par_lanceur_et_dissipation_gratuite():
	j = joueur(x=1, y=3)
	doc = combat([j], [monstre(x=9, y=3)])
	_pose(doc, 4, 3)
	_pose(doc, 3, 3)
	assert {x for x, _y in _cases(doc)} == {3}
	avant = j["actions_restantes"]
	assert not resolve_action(doc, "dissiper_mur").get("error")
	assert not murs.segments(doc) and j["actions_restantes"] == avant
	assert resolve_action(doc, "dissiper_mur").get("error")


def test_incantation_longue_refusee_avant_de_s_armer():
	j = joueur(x=1, y=3)
	doc = combat([j], [monstre(x=9, y=3)])
	s = _mur()
	s["doc"]["incantation"] = 3
	assert resolve_action(doc, "sort", dx=99, dy=3, sort=s).get("error")
	assert not j.get("incantation")


def test_incantation_longue_le_mur_se_dresse_a_l_aboutissement():
	j = joueur(x=1, y=3)
	doc = combat([j], [monstre(x=9, y=3)])
	s = _mur()
	s["doc"]["incantation"] = 2 * j["actions_max"]
	assert not resolve_action(doc, "sort", dx=4, dy=3, sort=s).get("error")
	assert any("incantation" in t for t in textes(doc)) and doc["tour"] > 1, "plusieurs tours"
	assert _cases(doc) == [(4, 2), (4, 3), (4, 4)] and not j.get("incantation")


# ── Marche et vue ────────────────────────────────────────────────────────────────

def test_bloque_les_deux_camps_sauf_volant_et_passe_allies():
	j, m = joueur(x=3, y=3), monstre(x=9, y=3)
	doc = combat([j], [m])
	_pose(doc, 4, 3)
	assert (4, 3) in _occupied_set(doc, exclude=m) and (4, 3) in _occupied_set(doc, exclude=j)
	assert "mur" in resolve_action(doc, "deplacer", dx=1, dy=0)["error"]
	m["volant"] = True
	assert (4, 3) not in _occupied_set(doc, exclude=m)
	m["volant"] = False
	for s in murs.segments(doc):
		s["passe_allies"] = True
	assert (4, 3) in _occupied_set(doc, exclude=m) and (4, 3) not in _occupied_set(doc, exclude=j)
	assert not resolve_action(doc, "deplacer", dx=1, dy=0).get("error")


def test_plein_coupe_la_vue_ajoure_non_et_la_grille_du_doc_reste_nue():
	doc = combat([joueur(x=1, y=3)], [monstre(x=9, y=3)])
	nue = [list(r) for r in doc["grid"]["cells"]]
	_pose(doc, 4, 3)
	cells = get_combat_grid(doc)["cells"]
	assert not _line_of_sight(cells, 1, 3, 9, 3)
	for s in murs.segments(doc):
		s["ajoure"] = True
	assert _line_of_sight(cells, 1, 3, 9, 3), "la grille suit l'état du combat"
	assert doc["grid"]["cells"] == nue and type(doc["grid"]["cells"]) is list


# ── Assaut ───────────────────────────────────────────────────────────────────────

def test_pa_retranches_feu_double_un_au_moins():
	doc = {}
	murs.dresser(doc, {"id": "joueur_0"}, {}, murs.resoudre(murs.normaliser_mur(
		{"pv": 20, "pa": 5, "duree": 12, "craint_feu": True}), int), [(1, 1)])
	seg = murs.segments(doc)[0]
	assert murs.entamer(doc, seg, 3) == 1
	assert murs.entamer(doc, seg, 8) == 3
	assert murs.entamer(doc, seg, 8, feu=True) == 11
	assert murs.entamer(doc, seg, 50) == 5 and not murs.segments(doc), "à 0 PV : brèche"
	assert murs.est_feu("animation:mur_de_feu") and not murs.est_feu("animation:capa_roc")


def test_le_joueur_abat_un_pan_au_contact_et_prend_la_riposte():
	j = joueur(x=3, y=3)
	doc = combat([j], [monstre(x=9, y=3)])
	_pose(doc, 4, 3, pv=1, pa=0, riposte="1D8", contact={"buffs": {"Ag": -5}, "duree": 2})
	seg = next(s for s in murs.segments(doc) if murs.case_de(s) == (4, 3))
	pv, actions = j["currentPV"], j["actions_restantes"]
	res = resolve_action(doc, "attaquer", cible_id=seg["id"], mode="cac")
	assert not res.get("error"), res
	assert (4, 3) not in _cases(doc)
	assert j["currentPV"] == pv - 2 and j["actions_restantes"] < actions
	assert any(e.get("buffs", {}).get("Ag") == -5 for e in j["effets_actifs"])


def test_un_pan_hors_de_portee_ne_se_frappe_pas():
	j = joueur(x=1, y=3)
	doc = combat([j], [monstre(x=9, y=3)])
	seg = _pose(doc, 4, 3)[0]
	assert resolve_action(doc, "attaquer", cible_id=seg["id"], mode="cac").get("error")


# ── Monstres ─────────────────────────────────────────────────────────────────────

def _couloir():
	"""Couloir d'une case de haut : aucun contournement."""
	return [[1 if y == 3 else 0 for _x in range(12)] for y in range(9)]


def test_mur_sans_contournement_le_monstre_l_attaque():
	j, m = joueur(x=1, y=3), monstre(x=6, y=3)
	doc = combat([j], [m], cells=_couloir())
	_pose(doc, 4, 3, pv=500, pa=0)
	for _ in range(3):
		_tour(doc, m)
	seg = murs.segments(doc)[0]
	assert seg["pv"] < seg["pv_max"] and m["pos"]["x"] == 5
	assert j["currentPV"] == j["pv_max"]


def test_breche_ouverte_le_monstre_passe():
	j, m = joueur(x=1, y=3), monstre(x=5, y=3)
	doc = combat([j], [m], cells=_couloir())
	_pose(doc, 4, 3, pv=1, pa=0)
	for _ in range(4):
		_tour(doc, m)
	assert not murs.segments(doc) and m["pos"]["x"] < 4


def test_un_chemin_existe_le_monstre_contourne_sans_frapper():
	j, m = joueur(x=1, y=3), monstre(x=6, y=3)
	doc = combat([j], [m])
	_pose(doc, 4, 3)
	for _ in range(5):
		_tour(doc, m)
	assert all(s["pv"] == s["pv_max"] for s in murs.segments(doc))
	assert m["pos"]["x"] < 4


def test_un_grand_monstre_perce_aussi():
	cells = [[1 if y in (3, 4) else 0 for _x in range(12)] for y in range(9)]
	j = joueur(x=1, y=3)
	m = monstre(x=6, y=3, jeton={"largeur": 2, "profondeur": 2, "forme": "ellipse"}, cap="gauche")
	doc = combat([j], [m], cells=cells)
	_pose(doc, 4, 3, pv=500, pa=0)
	for _ in range(4):
		_tour(doc, m)
	assert any(s["pv"] < s["pv_max"] for s in murs.segments(doc))


# ── Terme ────────────────────────────────────────────────────────────────────────

def test_le_mur_tombe_a_son_terme():
	doc = combat([joueur(x=1, y=3)], [monstre(x=9, y=3)])
	_pose(doc, 4, 3)
	doc["tour"] = 1 + murs.DUREE_MIN - 1
	doc["acteur_courant_index"] = len(doc["ordre_initiative"]) - 1
	assert murs.expirer(doc) == []
	combat_mod._avancer_tour(doc)
	assert not murs.segments(doc)
	assert sum("cède" in t for t in textes(doc)) == 1, "une ligne par mur, pas par case"


# ── Habillage (`utils/murs_visuels.py`) ──────────────────────────────────────────

def test_le_segment_porte_le_slug_de_sa_capacite():
	assert murs_visuels.slug_de({"id": "sort:mur_de_glace"}) == "mur_de_glace"
	assert murs_visuels.slug_de({"_id": "competence:barricade"}) == "barricade"
	assert murs_visuels.slug_de({}) == ""


def test_seul_un_anneau_porte_son_cadre_et_une_breche_ne_le_bouge_pas():
	doc, cases = {"tour": 1}, [(4, 3), (5, 3), (6, 3), (4, 5)]
	bloc = {"pv": 10, "duree": 12}
	dresse = lambda forme: murs.dresser(doc, {"id": "j"}, {"id": "sort:x"}, murs.resoudre(  # noqa: E731
		murs.normaliser_mur({**bloc, "forme": forme}), int), cases)
	assert all("cadre" not in s for s in dresse("barre"))
	segs = dresse("anneau")
	murs.entamer(doc, segs[3], 99)
	assert [s["cadre"] for s in murs.segments(doc)] == [[4, 3, 3, 3]] * 3


@pytest.mark.parametrize("slug", sorted(murs_visuels.VISUELS))
def test_chaque_planche_a_la_taille_de_son_catalogue(slug):
	"""Colonnes et lignes ENTIÈRES : une planche régénérée sans son catalogue glisserait."""
	image = pytest.importorskip("PIL.Image")
	racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	v = murs_visuels.VISUELS[slug]
	with image.open(os.path.join(racine, "templates", "resources", "icons", "murs", slug + ".webp")) as im:
		l, reste_l = divmod(im.width, murs_visuels.MONTEE + v["tenue"] + murs_visuels.CHUTE)
		h, reste_h = divmod(im.height, v["variantes"])
	assert reste_l == reste_h == 0
	# Frame carrée pour un anneau ; sinon une case un quart de haut (`MUR_HAUTEUR` du client).
	assert h / l == (1 if v.get("anneau") else 1.25)
