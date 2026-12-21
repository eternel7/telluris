# tests/test_influence_mu.py
# Influence de Mu (dev/gen_influence_mu.py) : huit sièges jouables, intermédiaires présents dans leur antichambre
# et qui l'ouvrent dès l'accueil, offres sensibles après « Une confiance qui se mérite », opinions de départ et
# mémoire de l'issue de Hemo (une fois, sans l'acte : rien), aucun corail en récompense, mémoire des répliques
# sans l'acte, linter propre, aucune scène coupée, livraisons reçues, tenancier en tête des lieux relus, portraits
# alignés sur le lot, régénération idempotente. Docs rebâtis sur le dump le PLUS RÉCENT (glob, §20).

import glob
import importlib.util
import json
import os

import pytest

from models import character_stats as cs
from utils import horaires, influence, lint_dialogues, pnj
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_influence_mu")
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	TOUS, PERSOS = G.generer(BASE)
	DOCS = VueGeneree(BASE, G.delta(BASE, TOUS))
	MONDE = dict(BASE, **{d["_id"]: d for d in TOUS})

PIDS = [p[0] for p in G.PERSONNALITES]
INTERMS = [p[3] for p in G.PERSONNALITES]
NEUFS = (G.TIPENE, G.HONE, G.KIRI, G.POU)
# Choix de l'accueil qui supposent un acte passé (quête réussie).
MEMOIRE = {G.TIPENE: "descente", G.HONE: "naga", G.KIRI: "poissons", G.POU: "hemo", G.TE_RANGI: "parole_souvenir"}


def _visibles(pnj_id, reussies=(), flags=None):
	contexte = {"quetes_actives": set(), "quetes_reussies": set(reussies), "enigmes_resolues": set(),
				"passages": {}, "flags": flags or {}, "rangs_guilde": {}}
	return {c["id"] for c in pnj._choix_visibles(MONDE[pnj_id], MONDE[pnj_id]["dialogue"]["noeud_depart"], contexte)}


def test_huit_sieges_une_personnalite_chacun():
	assert len(PIDS) == len(set(PIDS)) == 8
	assert len({p[1] for p in G.PERSONNALITES}) == 8
	assert all(MONDE[p]["influence"]["cite"] == G.MU for p in PIDS)


def test_aucune_faute_hors_portraits_attendus():
	assert [f for f in G.verifier(BASE, TOUS, PERSOS) if "portrait absent" not in f] == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for pid in set(INTERMS) | {G.KORO, G.HOHEPA, G.AENOR, G.TE_RANGI}:
		assert not lint_dialogues.analyser_doc(MONDE[pid]), pid


def test_aucune_scene_coupee():
	assert lint_dialogues.fautes_scenes_coupees(MONDE, ids=set(INTERMS) | {G.KORO, G.HOHEPA, G.AENOR}) == []


def test_l_intermediaire_ouvre_l_antichambre_de_sa_personnalite_des_l_accueil():
	for pid, interm in zip(PIDS, INTERMS):
		depart = MONDE[interm]["dialogue"]["noeud_depart"]
		choix = MONDE[interm]["dialogue"]["noeuds"][depart]["choix"]
		ouvrants = [c for c in choix if c.get("influence") == pid]
		assert len(ouvrants) == 1 and ouvrants[0]["id"] == "antichambre", pid
		assert "antichambre" in _visibles(interm), pid
		assert choix[-1]["id"] != "antichambre"


def test_chaque_intermediaire_est_present_dans_son_antichambre():
	for pid, interm in zip(PIDS, INTERMS):
		lieu = MONDE[pid]["influence"]["antichambre"]
		assert interm in [p.get("character") for p in MONDE[lieu].get("pnj") or []], (pid, lieu)


def test_aria_du_marche_n_ouvre_rien_et_garde_son_stand():
	# Arbitrage du 10/12 : Aria reçoit au Siège sous un doc propre ; celui du marché ne change pas.
	assert G.ARIA not in {d["_id"] for d in G.delta(BASE, TOUS)}
	assert not any(c.get("influence") for n in MONDE[G.ARIA]["dialogue"]["noeuds"].values() for c in n["choix"])
	assert MONDE[G.ARIA_SIEGE]["nom"] == MONDE[G.ARIA]["nom"]
	# Au Siège, rien à vendre : son seul service est la réception des livraisons.
	assert set(MONDE[G.ARIA_SIEGE]["services"]) == {"transport"}


def test_le_siege_recoit_les_livraisons():
	# Le Siège a des recettes (tiré comme destination de course) mais aucun `pnj:marchand_cristallerie_de_mu` :
	# Aria y prend la livraison, et la réplique n'apparaît qu'avec une course à livrer.
	assert G._peut_recevoir(MONDE, G.SIEGE)
	assert "livrer" in _visibles(G.ARIA_SIEGE, flags={"transport_a_livrer": True})
	assert "livrer" not in _visibles(G.ARIA_SIEGE)


def test_le_siege_a_ses_repliques_de_nuit():
	# Le Siège ferme la nuit (flag `boutique_fermee`) : chacun ouvre sur SA réplique, pas sur « Volets clos… »,
	# et garde tous les choix de l'accueil (livraison d'Aria, antichambre de Rongo comprises).
	assert set(G.NUITS_SIEGE) == {p["character"] for p in MONDE[G.SIEGE]["pnj"]}
	for pid in G.NUITS_SIEGE:
		doc = MONDE[pid]
		ctx = pnj.contexte_dialogue({}, doc, lambda _l: 0, {"boutique_fermee": True})
		assert pnj.noeud_depart_effectif(doc, 0, ctx) == "nuit", pid
		assert pnj.noeud_depart_effectif(doc, 0, pnj.contexte_dialogue({}, doc, lambda _l: 0, {})) == "accueil", pid
		noeuds = doc["dialogue"]["noeuds"]
		assert noeuds["nuit"]["choix"] == noeuds["accueil"]["choix"], pid
		assert horaires.ecrit_pour_la_nuit(doc), pid
	assert "livrer" in {c["id"] for c in MONDE[G.ARIA_SIEGE]["dialogue"]["noeuds"]["nuit"]["choix"]}


def test_offres_sensibles_apres_la_confiance_et_publiques_des_l_arrivee():
	sensibles = [t for p in PIDS for t in MONDE[p]["influence"]["offres"] if t.get("conditions")]
	assert sensibles and all(t["conditions"] == G.SENSIBLE and t["etape_min"] == "connu" for t in sensibles)
	assert all(t.get("perdant") for t in sensibles)   # sensible = elle coûte à quelqu'un (fiche § 4)
	for pid in PIDS:
		perso = MONDE[pid]
		assert {t["cle"] for t in influence.offres_eligibles(perso, {})} \
			== {t["cle"] for t in perso["influence"]["offres"] if not t.get("conditions")}, pid
		connu = {"quetes_terminees": [{"id": G.Q_CONFIANCE}],
				 "influence": {pid: {"opinions": {"respect": cs.INFLUENCE_SEUIL_CONNU}}}}
		assert {t["cle"] for t in influence.offres_eligibles(perso, connu)} \
			== {t["cle"] for t in perso["influence"]["offres"]}, pid


def test_aucune_offre_ne_rapporte_de_corail_ni_d_objet():
	for pid in PIDS:
		for t in MONDE[pid]["influence"]["offres"]:
			assert set(t["recompenses"]) <= {"xp", "cuivre"}, t["cle"]
			assert "corail_de_mana" not in json.dumps(t["objectif"]), t["cle"]


def test_ce_qui_sort_vers_lutecia_coute_au_conseil():
	for pid in PIDS:
		for t in MONDE[pid]["influence"]["offres"]:
			if t["objectif"].get("destination") in (G.NOTRE_DAME, G.PESEE):
				assert t["perdant"] == {"personnalite": G.RA_MU, "impacts": {"interet": "-"}}, t["cle"]


def test_accueil_selon_l_interlocuteur():
	# Fiche § 1 : Institut Intérêt +, garde et passeurs Crainte +, aucune étape franchie d'avance.
	depart = {pid: MONDE[pid]["influence"].get("opinions_depart") for pid in PIDS}
	assert depart[G.WHETU] == {"interet": "+"}
	assert depart[G.MATIU] == depart[G.COURANT] == {"crainte": "+"}
	assert sum(1 for v in depart.values() if v) == 3
	for pid in PIDS:
		assert influence.etape_de({}, pid, MONDE[pid]) == "inconnu", pid


def test_l_issue_de_hemo_deplace_une_fois_l_institut_hemi_et_rongo():
	marques = G.MARQUES_HEMO
	assert set(marques.values()) == {r["unique"] for r in G.QM.RELATIONS_ISSUES.values()}
	ana = MONDE[G.ANA]["dialogue"]["noeuds"]
	for issue, cle in marques.items():
		assert ana[f"issue_{issue}"]["relation"]["unique"] == cle
	porteurs = {pid for pid in PIDS if MONDE[pid]["influence"].get("souvenirs")}
	assert porteurs == {G.WHETU, G.HEMI, G.RONGO}
	for pid in porteurs:
		perso = MONDE[pid]
		sans = influence.opinions({}, pid, perso)
		vus = [influence.opinions({"dialogues_relations": {cle: 1}}, pid, perso) for cle in marques.values()]
		assert all(v != sans for v in vus) and len({json.dumps(v, sort_keys=True) for v in vus}) == 3, pid


def test_un_inconnu_ne_voit_aucune_reponse_qui_suppose_un_passe():
	for pid, choix_id in MEMOIRE.items():
		assert choix_id not in _visibles(pid), pid
		assert choix_id in _visibles(pid, reussies=set(G.QUETES_CITEES)), pid


def test_les_livraisons_se_soldent_chez_leur_destinataire():
	for pid in (G.KORO, G.HOHEPA, G.AENOR):
		assert "livrer" not in _visibles(pid), pid
		assert "livrer" in _visibles(pid, flags={"transport_a_livrer": True}), pid
	dest = {t["objectif"]["destination"] for p in PIDS for t in MONDE[p]["influence"]["offres"]
			if t["objectif"]["type"] == "transport"}
	assert dest and all(G._peut_recevoir(MONDE, d) for d in dest)


def test_le_tenancier_reste_en_tete_des_lieux_relus():
	for lieu in list(G.PRESENCES) + [G.SIEGE]:
		avant = BASE[lieu].get("pnj") or []
		if avant:
			assert MONDE[lieu]["pnj"][0] == avant[0], lieu


def test_les_docs_relus_ne_changent_que_ce_qui_est_voulu():
	hors = lambda d, cles: {k: v for k, v in d.items() if k not in cles}
	for pid in (G.HEMI, G.RONGO):
		assert hors(MONDE[pid], ("influence", "dialogue")) == hors(G.sans_rev(BASE[pid]), ("influence", "dialogue"))
	for pid in (G.KORO, G.HOHEPA, G.AENOR):
		assert hors(MONDE[pid], ("dialogue", "services")) == hors(G.sans_rev(BASE[pid]), ("dialogue", "services"))
		for service, bloc in (BASE[pid].get("services") or {}).items():
			assert MONDE[pid]["services"][service] == bloc or service == "transport", pid


def test_portrait_pour_chaque_personnalite_sauf_celles_jamais_vues():
	for pid in PIDS:
		assert bool(MONDE[pid].get("portrait")) == (pid not in (G.RA_MU, G.COURANT)), pid
	presents = {p.get("character") for L in MONDE.values() if L.get("type") == "lieu" for p in L.get("pnj") or []}
	for pid in set(PIDS) - set(BASE):
		assert pid not in presents and "dialogue" not in MONDE[pid], pid


def test_les_portraits_attendus_sont_ceux_du_lot():
	img = _charger("gen_images_influence_mu")
	assert {v.rsplit(".", 1)[0] for v in G.PORTRAITS.values()} == set(img.TOUT)
	assert len(img.TOUT) <= img.PLAFOND


def test_les_quetes_citees_sont_des_offres_du_dump():
	assert set(G.QUETES_CITEES) <= G.IM.offres_ecrites(BASE)


def test_regeneration_idempotente():
	ids = {x["_id"] for x in TOUS}
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in MONDE.items() if i in ids})
	assert G.delta(relu, G.generer(relu)[0]) == []
