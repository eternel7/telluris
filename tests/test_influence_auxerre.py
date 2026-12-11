# tests/test_influence_auxerre.py
# Influence d'Auxerre (dev/gen_influence_auxerre.py) : sept sièges jouables, intermédiaires toujours présents dans
# leur antichambre et qui l'ouvrent dès l'accueil (avant le départ), deux lieux neufs reliés à la carte, offres
# sensibles payées par un perdant, mémoire des répliques et souvenirs sans l'acte : rien, linter propre, aucune
# scène coupée, livraisons reçues, présences existantes intactes, portraits alignés sur le lot, régénération
# idempotente. Docs rebâtis sur le dump le PLUS RÉCENT (glob, §20).

import glob
import importlib.util
import json
import os

import pytest

from models import character_stats as cs
from utils import influence, lint_dialogues, pnj
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _charger(nom):
	spec = importlib.util.spec_from_file_location(nom, os.path.join(RACINE, "dev", nom + ".py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _charger("gen_influence_auxerre")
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
NEUFS = (G.JOSSELIN, G.COLIN, G.GERVAIS, G.HERSENDE, G.FANCHON)
# Choix de l'accueil qui supposent un acte passé (quête réussie).
MEMOIRE = {G.JOSSELIN: "morvan", G.COLIN: "caisses", G.GERVAIS: "convoi", G.HERSENDE: "escolives",
		   G.FANCHON: "bucherons"}


def _visibles(pnj_id, reussies=(), flags=None):
	contexte = {"quetes_actives": set(), "quetes_reussies": set(reussies), "enigmes_resolues": set(),
				"passages": {}, "flags": flags or {}, "rangs_guilde": {}}
	return {c["id"] for c in pnj._choix_visibles(MONDE[pnj_id], MONDE[pnj_id]["dialogue"]["noeud_depart"], contexte)}


def test_sept_sieges_une_personnalite_chacun_sans_architecte():
	assert len(PIDS) == len(set(PIDS)) == 7
	assert len({p[1] for p in G.PERSONNALITES}) == 7
	assert all(MONDE[p]["influence"]["cite"] == G.AUXERRE for p in PIDS)
	assert not any("rchitecte" in p[1] for p in G.PERSONNALITES)   # aucun portail transversal (canon)


def test_aucune_faute_hors_images_attendues():
	assert [f for f in G.verifier(BASE, TOUS, PERSOS) if "portrait absent" not in f] == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for pid in set(INTERMS):
		assert not lint_dialogues.analyser_doc(MONDE[pid]), pid


def test_aucune_scene_coupee():
	assert lint_dialogues.fautes_scenes_coupees(MONDE, ids=set(INTERMS)) == []


def test_l_intermediaire_ouvre_l_antichambre_juste_avant_le_depart():
	for pid, interm in zip(PIDS, INTERMS):
		depart = MONDE[interm]["dialogue"]["noeud_depart"]
		choix = MONDE[interm]["dialogue"]["noeuds"][depart]["choix"]
		ouvrants = [i for i, c in enumerate(choix) if c.get("influence") == pid]
		assert len(ouvrants) == 1 and choix[ouvrants[0]]["id"] == "antichambre", pid
		assert "antichambre" in _visibles(interm), pid
		depart_i = next(i for i, c in enumerate(choix) if c.get("next") == "fin" and not c.get("condition"))
		assert ouvrants[0] < depart_i, pid   # jamais après le départ (Borin finit par « renseignement »)


def test_chaque_intermediaire_est_toujours_present_dans_son_antichambre():
	# Frère Martin et Dame Éléonore partent avec le convoi : l'intermédiaire des Paladins ne doit pas les suivre.
	for pid, interm in zip(PIDS, INTERMS):
		lieu = MONDE[pid]["influence"]["antichambre"]
		posts = [p for p in MONDE[lieu].get("pnj") or [] if p.get("character") == interm]
		assert posts and all(not p.get("conditions") and p.get("probabilite", 1) == 1 for p in posts), (pid, lieu)


def test_les_lieux_neufs_ont_une_porte_sur_la_carte_d_auxerre():
	for lieu in (G.PALAIS, G.CHARBONNIERE):
		assert MONDE[lieu]["lieu_parent"] == G.AUXERRE
		liens = [d for d in MONDE.values() if d.get("type") == "connection"
				 and {n["lieu"] for n in d["nodes"]} == {G.AUXERRE, lieu}]
		assert len(liens) == 1, lieu
		pos = next(n["pos"] for n in liens[0]["nodes"] if n["lieu"] == G.AUXERRE)
		assert pos == G.POSITIONS[lieu] and G._cellule_libre(BASE, lieu, pos), lieu


def test_offres_sensibles_a_l_etape_connu_et_toujours_payees_par_un_perdant():
	for pid in PIDS:
		offres = MONDE[pid]["influence"]["offres"]
		assert any(t["etape_min"] == "inconnu" for t in offres), pid
		assert all(t.get("perdant") for t in offres if t["etape_min"] == "connu"), pid
		assert {t["cle"] for t in influence.offres_eligibles(MONDE[pid], {})} \
			== {t["cle"] for t in offres if t["etape_min"] == "inconnu"}, pid
		connu = {"influence": {pid: {"opinions": {"respect": cs.INFLUENCE_SEUIL_CONNU}}}}
		assert {t["cle"] for t in influence.offres_eligibles(MONDE[pid], connu)} == {t["cle"] for t in offres}, pid


def test_aucune_offre_ne_rapporte_d_objet():
	for pid in PIDS:
		for t in MONDE[pid]["influence"]["offres"]:
			assert set(t["recompenses"]) <= {"xp", "cuivre"}, t["cle"]


def test_le_cristal_qui_contourne_le_comte_lui_coute():
	# Fiche : la taxe du comte. Le sac de charbon des Bons Cousins sort un cristal hors taxe.
	sac = next(t for t in MONDE[G.MAITRE_VENTE]["influence"]["offres"] if t["objectif"]["type"] == "transport")
	assert any(c["item"] == "item:cristal_de_mana_jaune" for c in sac["objectif"]["cargaison"])
	assert sac["perdant"]["personnalite"] == G.COMTE


def test_jamais_vu_sans_portrait_ni_presence():
	for pid in PIDS:
		assert bool(MONDE[pid].get("portrait")) == (pid != G.MAITRE_VENTE), pid
	presents = {p.get("character") for L in MONDE.values() if L.get("type") == "lieu" for p in L.get("pnj") or []}
	for pid in set(PIDS) - set(BASE):
		assert pid not in presents and "dialogue" not in MONDE[pid], pid


def test_souvenirs_sans_l_acte_rien():
	porteurs = {pid for pid in PIDS if MONDE[pid]["influence"].get("souvenirs")}
	assert porteurs == {G.ELEONORE, G.GAUTIER, G.MAITRE_VENTE}
	for pid in porteurs:
		perso = MONDE[pid]
		assert influence.etape_de({}, pid, perso) == "inconnu", pid
		quetes = [c["quete_reussie"] for s in perso["influence"]["souvenirs"] for c in s["conditions"]]
		fait = {"quetes_terminees": [{"id": q} for q in quetes]}
		assert influence.opinions(fait, pid, perso) != influence.opinions({}, pid, perso), pid


def test_un_inconnu_ne_voit_aucune_reponse_qui_suppose_un_passe():
	for pid, choix_id in MEMOIRE.items():
		assert choix_id not in _visibles(pid), pid
		assert choix_id in _visibles(pid, reussies=set(G.QUETES_CITEES)), pid


def test_les_livraisons_se_soldent_chez_leur_destinataire():
	assert "livrer" not in _visibles(G.FANCHON)
	assert "livrer" in _visibles(G.FANCHON, flags={"transport_a_livrer": True})
	dest = {t["objectif"]["destination"] for p in PIDS for t in MONDE[p]["influence"]["offres"]
			if t["objectif"]["type"] == "transport"}
	assert dest and all(G._peut_recevoir(MONDE, d) for d in dest)


def test_les_presences_existantes_restent_intactes_et_en_tete():
	for lieu in G.PRESENCES_RELUES:
		avant = BASE[lieu].get("pnj") or []
		assert MONDE[lieu]["pnj"][:len(avant)] == avant, lieu


def test_les_docs_relus_ne_changent_que_ce_qui_est_voulu():
	hors = lambda d, cles: {k: v for k, v in d.items() if k not in cles}
	for pid in G.RELUES:
		assert hors(MONDE[pid], ("influence",)) == hors(G.sans_rev(BASE[pid]), ("influence",)), pid
	for pid in (G.BORIN, G.DOURDAN):
		assert hors(MONDE[pid], ("dialogue",)) == hors(G.sans_rev(BASE[pid]), ("dialogue",)), pid
		avant = BASE[pid]["dialogue"]["noeuds"]
		apres = MONDE[pid]["dialogue"]["noeuds"]
		# Vrai avant comme après l'import du lot (le dump le plus récent peut déjà les porter).
		voulus = {"antichambre", "mine_lecture"}
		assert voulus <= set(apres) and set(apres) - set(avant) <= voulus, pid


def test_les_images_attendues_sont_celles_du_lot():
	img = _charger("gen_images_influence_auxerre")
	assert {v.rsplit(".", 1)[0] for v in G.PORTRAITS.values()} == set(img.PORTRAITS)
	assert {v.rsplit(".", 1)[0] for v in G.IMAGES_LIEUX.values()} == set(img.LIEUX)
	assert len(img.TOUT) <= img.PLAFOND


def test_les_quetes_citees_sont_des_offres_du_dump():
	assert set(G.QUETES_CITEES) <= G.IM.offres_ecrites(BASE)


def test_regeneration_idempotente():
	ids = {x["_id"] for x in TOUS}
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in MONDE.items() if i in ids})
	assert G.delta(relu, G.generer(relu)[0]) == []
