# tests/test_quetes_islande.py
# Les quêtes des quatre objets uniques d'Islande (dev/gen_quetes_islande.py) : contrôles du générateur, trois
# états de chaque PNJ touché, barrières du tertre, présences de Guðríðr, don du livre, mandat de Hallveig au rang C
# après le tertre, phoque démoniaque et sa tête. Docs rebâtis sur le dump le PLUS RÉCENT (glob, CLAUDE.md §20) —
# jamais sur le fichier à importer.

import glob
import importlib.util
import json
import os
import re

import pytest

from utils import acces, apport, combat_arrivee, escorte, lint_dialogues, pnj, transport
from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_quetes_islande.py")
	spec = importlib.util.spec_from_file_location("gen_quetes_islande", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Rang INJECTÉ (la mesure réelle passe par `db.config.get_doc`) : seuls l'effectif et l'armure en dépendent.
RANGS = {"espece:" + s: "B" for s in G.M.NOUVELLES}

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, G.generer(BASE, lambda docs: RANGS))


def _get(i):
	return DOCS.get(i) or BASE.get(i)


def _ok(perso, conditions):
	return acces.clauses_remplies(perso, conditions, _get)


def _perso(actives=(), reussies=()):
	return {"quetes_actives": [{"id": q, "objectif": o} for q, o in actives],
			"quetes_terminees": [{"id": q, "echec": False} for q in reussies], "inventaire": []}


def _visibles(pid, actives=(), reussies=(), flags=None, rangs=None, passages=None, noeud="accueil"):
	doc = DOCS.get(pid) or BASE[pid]
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags or {},
				"enigmes_resolues": set(), "passages": passages or {}, "rangs_guilde": rangs or {}}
	return {c["id"] for c in pnj._choix_visibles(doc, noeud, contexte)}


def _entree(lieu_id, pid):
	return next(e for e in DOCS[lieu_id]["pnj"] if e["character"] == pid)


# ── Contrôles du générateur ─────────────────────────────────────────────────────

def test_le_generateur_ne_produit_aucune_faute():
	docs = list(DOCS.values())
	assert G.V.controler(docs, BASE) == []
	assert G.controler_cases(docs, BASE) == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for d in DOCS.values():
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_toute_quete_nommee_est_une_offre():
	"""Un id de quête mal recopié masquerait un choix en silence (fail-closed)."""
	nommees = set(re.findall(r'"(quete:[a-z0-9_]+)"', json.dumps(list(DOCS.values()), ensure_ascii=False)))
	deja = set(re.findall(r'"(quete:[a-z0-9_]+)"', json.dumps([BASE[i] for i in DOCS if i in BASE],
															  ensure_ascii=False)))
	assert nommees - deja <= set(G.QUETES)   # avant comme après import : rien d'autre de neuf
	offres = {serv["offre"]["id"] for d in DOCS.values() for serv in (d.get("services") or {}).values()
			  if isinstance(serv, dict) and isinstance(serv.get("offre"), dict)}
	assert set(G.QUETES) <= offres


def test_clauses_d_acces_et_de_presence_du_vocabulaire_des_barrieres():
	for d in DOCS.values():
		blocs = [(d.get("acces") or {}).get("conditions") or []]
		blocs += [e.get("conditions") or [] for e in d.get("pnj") or [] if isinstance(e, dict)]
		for b in blocs:
			assert acces.conditions_invalides({"acces": {"conditions": b}}) == [], d["_id"]


def test_regeneration_idempotente():
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in DOCS.items()})
	regen = {d["_id"]: d for d in G.generer(relu, lambda docs: RANGS)}
	assert all(DOCS[i] == d for i, d in regen.items() if i in DOCS)
	assert set(DOCS) - set(regen) <= {i for i in DOCS if i.startswith(("espece:", "item:", "competence:"))}


def test_les_lieux_relus_gardent_leurs_autres_pnj():
	for lieu_id in (G.HALTE, G.REFUGE, G.AKUREYRI):
		avant_ = [e["character"] for e in BASE[lieu_id].get("pnj") or []]
		apres_ = [e["character"] for e in DOCS[lieu_id]["pnj"]]
		assert apres_[:len(avant_)] == avant_


def test_chaque_bouton_mene_ou_il_le_dit():
	liens = [d for d in DOCS.values() if d.get("type") == "connection"]
	assert len(liens) == 2 and libelles_inverses(liens, {**BASE, **DOCS}) == []


def test_aucune_scene_coupee():
	monde = list({**BASE, **dict(DOCS)}.values())
	assert lint_dialogues.fautes_scenes_coupees(monde, ids=set(dict(DOCS))) == []


# ── 1. Les feux du tertre ──────────────────────────────────────────────────────

COLLECTE_OS = {"type": "collect", "cible": G.OS_DRAUGR, "quantite": 1}


def test_le_tertre_s_ouvre_pendant_la_quete_seulement():
	cond = DOCS[G.TERTRE]["acces"]["conditions"]
	assert not _ok(_perso(), cond)
	assert _ok(_perso(actives=[(G.Q_TERTRE, COLLECTE_OS)]), cond)
	assert not _ok(_perso(reussies=[G.Q_TERTRE]), cond)


def test_un_draugr_garde_le_tertre_et_laisse_ses_ossements():
	spec = combat_arrivee.spec(DOCS[G.TERTRE])
	assert spec and spec["espece"] == G.DRAUGR
	assert BASE[G.OS_DRAUGR]["source_espece"] == G.DRAUGR
	assert apport.offre_spec(DOCS[G.THORIR])["item"] == G.OS_DRAUGR


def test_thorir_trois_etats_et_le_sax_en_recompense():
	q = G.Q_TERTRE
	assert "saison" in _visibles(G.THORIR, flags={"apport_offert": True})
	en_cours = _visibles(G.THORIR, actives=[q], flags={"apport_en_cours": True, "apport_possible": False})
	assert "saison" not in en_cours and "rappel" in en_cours and "brebis" not in en_cours
	assert "brebis" in _visibles(G.THORIR, reussies=[q])
	assert DOCS[G.THORIR]["services"]["apport"]["offre"]["recompenses"]["items"][0]["item"] == G.KARSNAUTR


def test_karli_doute_apres_le_tertre_seulement():
	assert "tertre_karr" not in _visibles(G.KARLI, actives=[G.Q_TERTRE])
	assert "tertre_karr" in _visibles(G.KARLI, reussies=[G.Q_TERTRE])


# ── 2. Guðríðr la chanteuse ────────────────────────────────────────────────────

VU_REFUGE = {G.REFUGE: 1}


def test_gudridr_ne_parle_de_la_volva_qu_a_qui_l_a_vue():
	offre = {"escorte_offerte": True}
	assert "volva" not in _visibles(G.GUDRIDR, flags=offre)
	assert "volva" in _visibles(G.GUDRIDR, flags=offre, passages=VU_REFUGE)
	trop_tot = _visibles(G.GUDRIDR, flags={"escorte_rang_insuffisant": True}, passages=VU_REFUGE)
	assert "volva_rang" in trop_tot and "volva" not in trop_tot


def test_gudridr_et_la_volva_trois_etats():
	q = G.Q_CHANT
	for pid, avant_, pendant_, apres_ in ((G.GUDRIDR, "chant", "route", "seance"), (G.VOLVA, "attend", "vient", "baton")):
		a = _visibles(pid, passages=VU_REFUGE)
		p = _visibles(pid, actives=[q])
		r = _visibles(pid, reussies=[q])
		assert avant_ in a and pendant_ not in a and apres_ not in a, pid
		assert pendant_ in p and avant_ not in p and apres_ not in p, pid
		assert apres_ in r and avant_ not in r and pendant_ not in r, pid


def test_gudridr_quitte_reykjavik_pour_akureyri():
	"""Trace visible : à la Halte des Fumées avant la quête, absente pendant l'escorte, au Refuge après."""
	escorte_ = (G.Q_CHANT, {"type": "escorte", "cible": G.REFUGE, "quantite": 1})
	halte = _entree(G.HALTE, G.GUDRIDR)["conditions"]
	refuge = _entree(G.REFUGE, G.GUDRIDR)["conditions"]
	assert _ok(_perso(), halte) and not _ok(_perso(), refuge)
	assert not _ok(_perso(actives=[escorte_]), halte) and not _ok(_perso(actives=[escorte_]), refuge)
	assert not _ok(_perso(reussies=[G.Q_CHANT]), halte) and _ok(_perso(reussies=[G.Q_CHANT]), refuge)


def test_l_escorte_mene_au_refuge_au_rang_c_et_donne_le_baton():
	spec = escorte.offre_spec(DOCS[G.GUDRIDR])
	assert spec["destination"] == G.REFUGE and spec["rang_min"] == G.RANG_C
	assert spec["recompenses"]["items"][0]["item"] == G.SEIDSTAFR
	assert DOCS[G.GUDRIDR]["voix_protege"] == {"quete": G.Q_CHANT, "prenom": spec["proteges"][0]["prenom"]}


# ── 3. Ce qui remonte ──────────────────────────────────────────────────────────

def test_le_phoque_est_garanti_au_recif_et_sa_tete_se_decoupe():
	loc = apport.localisation_spec(DOCS[G.BARDR]["services"]["apport"]["offre"]["localisation"])
	assert loc and loc["lieu"] == G.ISLANDE and loc["rencontre"]["espece"] == G.PHOQUE
	assert DOCS[G.TETE]["source_espece"] == G.PHOQUE
	assert min(DOCS["item:phoque_demoniaque"]["poids"]) > G.M.moteur.carcasses.seuil()


def test_bardr_trois_etats():
	q = G.Q_PHOQUE
	assert "filet" in _visibles(G.BARDR, flags={"apport_offert": True})
	en_cours = _visibles(G.BARDR, actives=[q], flags={"apport_en_cours": True, "apport_possible": False})
	assert "filet" not in en_cours and "rappel" in en_cours and "recif" not in en_cours
	assert "recif" in _visibles(G.BARDR, reussies=[q])


def test_saemundr_donne_le_livre_une_fois_apres_la_quete():
	q = G.Q_PHOQUE
	assert not {"phoque_pendant", "phoque_livre", "phoque_souvenir"} & _visibles(G.SAEMUNDR)
	assert "phoque_pendant" in _visibles(G.SAEMUNDR, actives=[q])
	assert "phoque_livre" in _visibles(G.SAEMUNDR, reussies=[q], flags={"don_recu": False})
	recu = _visibles(G.SAEMUNDR, reussies=[q], flags={"don_recu": True})
	assert "phoque_livre" not in recu and "phoque_souvenir" in recu
	don = pnj.don_effectif(DOCS[G.SAEMUNDR], {"relations": {}})
	assert don["item"] == G.LIVRE and don["unique"] and don["cout_cuivre"] == 0
	# Son épreuve de la Colère de l'Hekla reste en place.
	assert DOCS[G.SAEMUNDR]["services"]["apport"] == BASE[G.SAEMUNDR]["services"]["apport"]


# ── 4. L'offrande du cairn ─────────────────────────────────────────────────────

def test_hallveig_n_offre_le_cairn_qu_au_rang_c_apres_le_tertre():
	offre = {"transport_offert": True}
	assert "mandat" in _visibles(G.HALLVEIG, flags=offre, rangs={G.REYKJAVIK: "C"})
	assert "cairn_offre" not in _visibles(G.HALLVEIG, flags=offre, rangs={G.REYKJAVIK: "C"})
	apres_tertre = _visibles(G.HALLVEIG, reussies=[G.Q_TERTRE], flags=offre, rangs={G.REYKJAVIK: "D"})
	assert "cairn_offre" not in apres_tertre and "mandat" not in apres_tertre and "tertre" in apres_tertre
	assert "cairn_offre" in _visibles(G.HALLVEIG, reussies=[G.Q_TERTRE], flags=offre, rangs={G.REYKJAVIK: "C"})


def test_hallveig_trois_etats_et_l_ecaille_au_retour():
	q, c = G.Q_CAIRN, {G.REYKJAVIK: "C"}
	pendant_ = _visibles(G.HALLVEIG, actives=[q], reussies=[G.Q_TERTRE], flags={"transport_en_cours": True}, rangs=c)
	assert "cairn_pendant" in pendant_ and "cairn_offre" not in pendant_ and "cairn_apres" not in pendant_
	assert "cairn_rapporter" in _visibles(G.HALLVEIG, actives=[q], flags={"transport_a_rapporter": True})
	fini = _visibles(G.HALLVEIG, reussies=[G.Q_TERTRE, q], flags={"transport_accompli": True}, rangs=c)
	assert "cairn_apres" in fini and not {"cairn_offre", "cairn_plus_tard"} & fini
	spec = transport.offre_spec(DOCS[G.HALLVEIG])
	assert spec["retour"] and spec["destination"] == G.CAIRN and spec["recompenses"]["items"][0]["item"] == G.ECAILLE
	assert spec["cargaison"][0]["item"] == G.BALLOT and spec["duree"] > 3600


def test_ketill_trois_etats_et_reception_du_ballot():
	q = G.Q_CAIRN
	assert "garde" in _visibles(G.KETILL) and "remettre" not in _visibles(G.KETILL)
	assert "remettre" in _visibles(G.KETILL, actives=[q], flags={"transport_a_livrer": True})
	assert "ensuite" in _visibles(G.KETILL, reussies=[q]) and "garde" not in _visibles(G.KETILL, reussies=[q])
	assert DOCS[G.KETILL]["services"]["transport"]["noeuds"] == {"livre": "recu", "incomplet": "sans_ballot"}
	assert _entree(G.CAIRN, G.KETILL)
