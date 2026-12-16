# tests/test_quetes_de_mu.py
# Les quêtes de Mu (dev/gen_quetes_de_mu.py) : contrôles du générateur, trois états des donneurs,
# barrières des lieux d'affaire, preuves remises par les PNJ des lieux, choix définitif d'Échidna,
# Aélis absente du fare quand elle est ailleurs, calibrage des salles. Docs rebâtis sur le dump le
# PLUS RÉCENT (glob, CLAUDE.md §20) — jamais sur le fichier à importer.

import glob
import importlib.util
import json
import os
import re

import pytest

from models import character_stats
from utils import acces, lint_dialogues, marche, pnj
from tests.vue_generee import VueGeneree

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _gen():
	chemin = os.path.join(RACINE, "dev", "gen_quetes_de_mu.py")
	spec = importlib.util.spec_from_file_location("gen_quetes_de_mu", chemin)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


G = _gen()
_DUMPS = sorted(glob.glob(os.path.join(RACINE, "jsons", "telluris-dump-*.json")))
pytestmark = pytest.mark.skipif(not _DUMPS, reason="aucun dump jsons/telluris-dump-*.json")

# Rangs que mesure le moteur du bestiaire (gen_armure_naturelle.rangs_du_dump, dump du 26/11), INJECTÉS :
# la mesure réelle remplace `db.config.get_doc` dans tout le process et fausserait les autres tests.
RANGS = {"espece:naga": "D", "espece:murene_geante": "D", "espece:echidna": "B"}

if _DUMPS:
	with open(_DUMPS[-1], encoding="utf-8") as _f:
		BASE = {d["_id"]: d for d in json.load(_f)["docs"]}
	DOCS = VueGeneree(BASE, G.generer(BASE, lambda docs: RANGS))

# (donneur, quête, objet, quête prérequise) — un apport par donneur.
APPORTS = [
	(G.RANGI, G.Q_EAUX, G.NAGA, G.PARTIR),
	(G.ANA, G.Q_CONFIANCE, G.REGISTRE, G.Q_SERVICE),
	(G.HINE, G.Q_CHANT, G.FRAGMENTS_CHANT, G.PARTIR),
	(G.MERE, G.Q_MARCHAND, G.INVENTAIRE_DEPOT, G.PARTIR),
	(G.ATAAHUA, G.Q_ENFANTS, G.TABLETTE, G.PARTIR),
	(G.TAMATOA, G.Q_POISSONS, G.RELEVE_COURANTS, G.PARTIR),
	(G.KAURI, G.Q_CARTOGRAPHES, G.CARTE_INCERTAINE, G.Q_CONFIANCE),
	(G.MAHINA, G.Q_GARDIEN, G.PLAQUE_ARCHIVE, G.Q_CONFIANCE),
	(G.RAWIRI, G.Q_NOM, G.RAPPORT, G.Q_CONFIANCE),
]
# (PNJ qui remet la preuve, quête, objet, énigme, lieu de l'affaire).
REMISES = [
	(G.KORO, G.Q_CONFIANCE, G.REGISTRE, G.E_SOUFFLEUR, G.ATELIER),
	(G.RAWIRI_SANCTUAIRE, G.Q_CHANT, G.FRAGMENTS_CHANT, G.E_CHANT, G.SANCTUAIRE),
	(G.PIRIPI, G.Q_MARCHAND, G.INVENTAIRE_DEPOT, G.E_DEPOT, G.DEPOT),
	(G.MAHINA_BASSIN, G.Q_ENFANTS, G.TABLETTE, G.E_BASSIN, G.CHAMBRE_HYDRAULIQUE),
	(G.NGAIRE_STRUCTURE, G.Q_POISSONS, G.RELEVE_COURANTS, G.E_COURANTS, G.STRUCTURE),
	(G.WIREMU, G.Q_CARTOGRAPHES, G.CARTE_INCERTAINE, G.E_RELEVES, G.RELEVES),
	(G.SENTINELLE, G.Q_GARDIEN, G.PLAQUE_ARCHIVE, G.E_RITE, G.PORTE_CONDAMNEE),
	(G.HUIA, G.Q_NOM, G.RAPPORT, G.E_REGISTRES, G.RESERVE),
]


def _visibles(pnj_id, noeud="accueil", actives=(), reussies=(), flags=None, enigmes=(), passages=None):
	contexte = {"quetes_actives": set(actives), "quetes_reussies": set(reussies), "flags": flags or {},
				"enigmes_resolues": set(enigmes), "passages": passages or {}}
	contexte.update(flags or {})
	return {c["id"] for c in pnj._choix_visibles(DOCS[pnj_id], noeud, contexte)}


def _perso(actives=(), reussies=(), victoires=(), enigmes=(), inventaire=()):
	return {"quetes_actives": [{"id": q, "objectif": o} for q, o in actives],
			"quetes_terminees": [{"id": q, "echec": False} for q in reussies],
			"battle_maps_gagnees": list(victoires),
			"enigmes": {e: {"resolue": True} for e in enigmes},
			"inventaire": [{"item": i, "poids": 1} for i in inventaire]}


def _get(i):
	return DOCS.get(i) or BASE.get(i)


def _ok(perso, conditions):
	return acces.clauses_remplies(perso, conditions, _get)


def _entree(lieu_id, pnj_id):
	return next(e for e in DOCS[lieu_id]["pnj"] if e["character"] == pnj_id)


# ── Contrôles du générateur ─────────────────────────────────────────────────────

def test_le_generateur_ne_produit_aucune_faute():
	assert G.V.controler(list(DOCS.values()), BASE) == []
	assert G._portes_praticables(BASE) == []


def test_aucun_dialogue_ne_porte_d_erreur_ni_d_avertissement():
	for d in DOCS.values():
		assert not lint_dialogues.analyser_doc(d), d["_id"]


def test_toute_quete_nommee_existe():
	"""Un id de quête mal recopié masquerait un choix en silence (fail-closed)."""
	# Le lot privé de ses relus SANS PNJ, et non `not in BASE` : vide une fois le lot importé (CLAUDE.md § 14 bis).
	neufs = [d for i, d in DOCS.items() if i not in G.RELUS or i in (G.AUBERGISTE, G.MARCHANDE, G.TEMPLIER, G.AELIS_MU)]
	assert neufs
	nommees = set(re.findall(r'"(quete:[a-z0-9_]+)"', json.dumps(neufs, ensure_ascii=False)))
	assert nommees <= set(G.QUETES) | {G.PARTIR}
	offres = set()
	for d in DOCS.values():
		for serv in (d.get("services") or {}).values():
			if isinstance(serv, dict) and isinstance(serv.get("offre"), dict):
				offres.add(serv["offre"]["id"])
	assert set(G.QUETES) <= offres


def test_un_donneur_ne_tient_qu_une_offre_par_service():
	"""Plusieurs `offres` se tirent au hasard sans voir les prérequis du dialogue."""
	for d in DOCS.values():
		for nom, serv in (d.get("services") or {}).items():
			assert not (isinstance(serv, dict) and serv.get("offres")), (d["_id"], nom)


def test_regeneration_idempotente():
	"""Rejouée sur un dump où l'import est fait, la sortie ne change rien. Les espèces déjà en base ne
	sont plus réémises par le moteur du bestiaire (gen_monstres_legendes) : seules elles manquent."""
	relu = dict(BASE, **{i: dict(d, _rev="1-x") for i, d in DOCS.items()})
	regen = {d["_id"]: d for d in G.generer(relu, lambda docs: RANGS)}
	assert all(DOCS[i] == d for i, d in regen.items())
	assert set(DOCS) - set(regen) <= {i for i in DOCS if i.startswith(("espece:", "item:naga", "item:murene", "item:echidna", "competence:"))}


def test_la_porte_du_fare_est_recalee_sur_la_grille():
	x, y = next(n["pos"] for n in DOCS["link:fare_des_marees_to_mu"]["nodes"] if n["lieu"] == G.MU)
	assert BASE[G.MU]["cells"][y][x] == 1


# ── Donneurs : trois états ─────────────────────────────────────────────────────

@pytest.mark.parametrize("donneur, q, item, prerequis", APPORTS)
def test_donneur_trois_etats(donneur, q, item, prerequis):
	assert DOCS[donneur]["services"]["apport"]["offre"]["item"] == item
	avant = _visibles(donneur, reussies=[G.PARTIR, prerequis], flags={"apport_offert": True})
	sans_prerequis = _visibles(donneur, reussies=[G.PARTIR], flags={"apport_offert": True})
	pendant = _visibles(donneur, actives=[q], reussies=[G.PARTIR, prerequis],
						flags={"apport_en_cours": True, "apport_possible": False})
	remise = _visibles(donneur, actives=[q], flags={"apport_en_cours": True, "apport_possible": True})
	apres = _visibles(donneur, reussies=[G.PARTIR, prerequis, q])
	assert "offre" in avant and not {"rappel", "remettre", "souvenir"} & avant
	assert prerequis == G.PARTIR or "offre" not in sans_prerequis
	assert "rappel" in pendant and not {"offre", "souvenir", "remettre"} & pendant
	assert "remettre" in remise
	assert "souvenir" in apres and not {"offre", "rappel"} & apres


@pytest.mark.parametrize("donneur, q, item, prerequis", APPORTS)
def test_issues_parlees_a_la_remise(donneur, q, item, prerequis):
	"""Trois issues là où le lore en donne trois ; une seule fin pour le chant, les enfants et les
	cartographes, dont le récit arbitré fixe la conclusion."""
	remis = DOCS[donneur]["dialogue"]["noeuds"]["remis"]
	attendu = 1 if q in (G.Q_CHANT, G.Q_ENFANTS, G.Q_CARTOGRAPHES) else 3
	assert len(remis["choix"]) == attendu and all(c["next"].startswith("issue_") for c in remis["choix"])


# ── Lieux d'affaire et preuves ─────────────────────────────────────────────────

@pytest.mark.parametrize("remettant, q, item, enigme_id, lieu_id", REMISES)
def test_la_preuve_se_remet_enigme_resolue_et_quete_en_cours(remettant, q, item, enigme_id, lieu_id):
	assert DOCS[remettant]["services"]["don"]["item"] == item
	assert DOCS[remettant]["services"]["don"]["unique"] is True
	assert DOCS[enigme_id]["lieux"] == [lieu_id]
	assert "prendre" not in _visibles(remettant, actives=[q], flags={"don_recu": False})
	assert "regarder" in _visibles(remettant, actives=[q], flags={"don_recu": False})
	assert "prendre" in _visibles(remettant, actives=[q], enigmes=[enigme_id], flags={"don_recu": False})
	assert "prendre" not in _visibles(remettant, actives=[q], enigmes=[enigme_id], flags={"don_recu": True})
	assert "prendre" not in _visibles(remettant, reussies=[q], enigmes=[enigme_id], flags={"don_recu": False})


@pytest.mark.parametrize("remettant, q, item, enigme_id, lieu_id", REMISES)
def test_le_lieu_de_l_affaire_s_ouvre_pendant_et_apres(remettant, q, item, enigme_id, lieu_id):
	lieu = DOCS[lieu_id]
	conditions = (lieu.get("acces") or {}).get("conditions") or []
	if lieu_id in G.PORTES_MU and not conditions:
		# Lieu de ville ouvert à tous : c'est la PRÉSENCE du PNJ qui suit la quête — ou, pour l'atelier
		# du souffleur, que Koro tient tous les jours, l'énigme seule.
		conditions = _entree(lieu_id, remettant)["conditions"] or DOCS[enigme_id]["conditions"]
		if lieu_id == G.ATELIER:
			assert _ok(_perso(reussies=[q]), _entree(lieu_id, remettant)["conditions"])
			assert not _ok(_perso(reussies=[q]), conditions)
			return
	active = [(q, {"type": "collect", "cible": item})]
	assert not _ok(_perso(), conditions)
	assert _ok(_perso(actives=active), conditions)
	assert _ok(_perso(reussies=[q]), conditions)
	assert acces.conditions_invalides({"acces": {"conditions": conditions}}) == []


def test_les_enigmes_ne_s_ouvrent_que_quete_en_cours():
	for _, q, item, enigme_id, _ in REMISES:
		cond = DOCS[enigme_id]["conditions"]
		assert not _ok(_perso(actives=[("quete:autre", {"type": "collect", "cible": "item:autre"})]), cond)
		assert _ok(_perso(actives=[(q, {"type": "collect", "cible": item})]), cond)
		assert not _ok(_perso(reussies=[q]), cond)


def test_toutes_les_clauses_d_acces_et_de_presence_sont_du_vocabulaire_des_barrieres():
	"""`quete_active` n'y connaît pas `id` : un sous-filtre inconnu y est IGNORÉ, donc permissif."""
	for d in DOCS.values():
		blocs = []
		if d.get("type") == "enigme":
			blocs.append(d.get("conditions") or [])
		if d.get("acces"):
			blocs.append(d["acces"].get("conditions") or [])
		blocs += [e.get("conditions") or [] for e in d.get("pnj") or [] if isinstance(e, dict)]
		for b in blocs:
			assert acces.conditions_invalides({"acces": {"conditions": b}}) == [], d["_id"]


def test_la_copie_du_releve_ne_se_vend_pas():
	assert marche.item_invendable(DOCS[G.COPIE_RELEVE])


# ── Eaux troubles et service ──────────────────────────────────────────────────

def test_les_conduites_ne_portent_que_des_naga_tant_que_la_preuve_n_est_pas_remise():
	d = DOCS[G.D_CONDUITES]["battle_maps"][0]
	assert d["especes"] == [G.E_NAGA] and d["composition"] == {G.E_NAGA: 3}
	assert DOCS[G.NAGA]["source_espece"] == G.E_NAGA
	cond = DOCS[G.CONDUITES]["acces"]["conditions"]
	assert _ok(_perso(actives=[(G.Q_EAUX, {"type": "collect", "cible": G.NAGA, "quantite": 1})]), cond)
	assert not _ok(_perso(reussies=[G.Q_EAUX]), cond)


def test_le_sas_exige_la_faille_calme_et_la_piece_de_kahu():
	cond = DOCS[G.SAS]["acces"]["conditions"]
	escorte = [(G.Q_SERVICE, {"type": "escorte", "cible": G.AUBERGE})]
	assert not _ok(_perso(actives=escorte, inventaire=[G.PIECE_SAS]), cond)
	assert not _ok(_perso(actives=escorte, victoires=[G.LISIERE]), cond)
	assert _ok(_perso(actives=escorte, victoires=[G.LISIERE], inventaire=[G.PIECE_SAS]), cond)
	assert any(a["item"] == G.PIECE_SAS for a in DOCS[G.MARCHANDE]["services"]["vente"]["articles"])
	assert DOCS[G.AUBERGISTE]["services"]["escorte"]["offre"]["rencontre"] == {"lieu": G.SAS}


def test_moana_trois_etats():
	avant = _visibles(G.AUBERGISTE, reussies=[G.PARTIR, G.Q_EAUX], flags={"escorte_offerte": True})
	pendant = _visibles(G.AUBERGISTE, actives=[G.Q_SERVICE], reussies=[G.PARTIR, G.Q_EAUX])
	apres = _visibles(G.AUBERGISTE, reussies=[G.PARTIR, G.Q_EAUX, G.Q_SERVICE])
	assert "service_offre" in avant and not {"service_relance", "service_souvenir"} & avant
	assert "service_relance" in pendant and "service_offre" not in pendant
	assert "service_souvenir" in apres and "service_offre" not in apres
	assert "service_offre" not in _visibles(G.AUBERGISTE, reussies=[G.PARTIR], flags={"escorte_offerte": True})


# ── La descente ──────────────────────────────────────────────────────────────

def test_aelis_propose_la_descente_apres_la_confiance():
	offerte = {"escorte_offerte": True}
	assert "descente_offre" in _visibles(G.AELIS_MU, reussies=[G.PARTIR, G.Q_CONFIANCE], flags=offerte)
	assert "descente_offre" not in _visibles(G.AELIS_MU, reussies=[G.PARTIR, G.Q_SERVICE], flags=offerte)


@pytest.mark.parametrize("pid", list(G.INDICES_DESCENTE))
def test_l_indice_mene_a_aelis_entre_la_confiance_et_la_descente(pid):
	base = [G.PARTIR, G.Q_EAUX, G.Q_SERVICE]
	assert "indice_descente" not in _visibles(pid, reussies=base)
	assert "indice_descente" in _visibles(pid, reussies=base + [G.Q_CONFIANCE])
	assert "indice_descente" not in _visibles(pid, actives=[G.Q_DESCENTE], reussies=base + [G.Q_CONFIANCE])
	# Escorte lâchée avant le réseau : l'indice revient ; une fois le réseau atteint, il se tait.
	assert "indice_descente" not in _visibles(pid, reussies=base + [G.Q_CONFIANCE], passages={G.RESEAU: 1})
	assert "indice_descente" not in _visibles(pid, reussies=base + [G.Q_CONFIANCE, G.Q_DESCENTE],
											   passages={G.RESEAU: 1})
	# Rejoué sur un doc qui le porte déjà : un seul choix.
	doc = G.indice_descente(G.sans_rev(DOCS[pid]))
	assert [c["id"] for c in doc["dialogue"]["noeuds"]["accueil"]["choix"]].count("indice_descente") == 1


def test_aelis_quitte_le_fare_pendant_la_descente_et_devant_le_sceau():
	cond = _entree(G.AUBERGE, G.AELIS_MU)["conditions"]
	descente = [(G.Q_DESCENTE, {"type": "escorte", "cible": G.CHAMBRE})]
	assert _ok(_perso(reussies=[G.PARTIR]), cond)
	assert not _ok(_perso(actives=descente, reussies=[G.PARTIR]), cond)
	assert not _ok(_perso(reussies=[G.PARTIR, G.Q_DESCENTE]), cond)
	assert _ok(_perso(reussies=[G.PARTIR, G.Q_DESCENTE], enigmes=[G.E_SCELLEMENT]), cond)
	sceau = _entree(G.CHAMBRE, G.AELIS_SCEAU)["conditions"]
	assert _ok(_perso(reussies=[G.Q_DESCENTE]), sceau)
	assert not _ok(_perso(reussies=[G.Q_DESCENTE], enigmes=[G.E_SCELLEMENT]), sceau)


def test_la_chambre_s_ouvre_aux_vannes_reglees_et_l_antre_au_scellement_compris():
	descente = [(G.Q_DESCENTE, {"type": "escorte", "cible": G.CHAMBRE})]
	chambre = DOCS[G.CHAMBRE]["acces"]["conditions"]
	assert not _ok(_perso(actives=descente), chambre)
	assert _ok(_perso(actives=descente, enigmes=[G.E_VANNES]), chambre)
	antre = DOCS[G.ANTRE]["acces"]["conditions"]
	assert not _ok(_perso(reussies=[G.Q_DESCENTE]), antre)
	assert _ok(_perso(reussies=[G.Q_DESCENTE], enigmes=[G.E_SCELLEMENT]), antre)


# ── Échidna : un choix définitif ───────────────────────────────────────────────

def test_parler_ferme_le_combat_et_combattre_fait_fuir_echidna():
	salle = DOCS[G.COMBAT_ANTRE]["acces"]["conditions"]
	parole = [(G.Q_PAROLE, {"type": "transport", "cible": G.CHAMBRE})]
	assert _ok(_perso(), salle)
	assert not _ok(_perso(actives=parole), salle)
	assert not _ok(_perso(reussies=[G.Q_PAROLE]), salle)
	assert not _ok(_perso(victoires=[G.COMBAT_ANTRE]), salle)
	echidna = _entree(G.ANTRE, G.ECHIDNA)["conditions"]
	aelis = _entree(G.ANTRE, G.AELIS_ANTRE)["conditions"]
	assert _ok(_perso(), echidna) and not _ok(_perso(), aelis)
	assert not _ok(_perso(victoires=[G.COMBAT_ANTRE]), echidna) and _ok(_perso(victoires=[G.COMBAT_ANTRE]), aelis)


def test_echidna_trois_etats_et_le_releve_sur_la_voie_de_la_parole():
	avant = _visibles(G.ECHIDNA, flags={"transport_offert": True})
	pendant = _visibles(G.ECHIDNA, actives=[G.Q_PAROLE])
	apres = _visibles(G.ECHIDNA, reussies=[G.Q_PAROLE], flags={"don_recu": False})
	assert {"qui", "ecouter", "combattre"} <= avant and not {"parole_en_cours", "releve"} & avant
	assert "parole_en_cours" in pendant and not {"ecouter", "combattre"} & pendant
	assert {"parole_apres", "releve"} <= apres and "combattre" not in apres
	assert DOCS[G.ECHIDNA]["services"]["don"]["item"] == G.COPIE_RELEVE
	assert DOCS[G.AELIS_ANTRE]["services"]["don"]["item"] == G.COPIE_RELEVE
	assert DOCS[G.ECHIDNA]["services"]["transport"]["offre"]["destination"] == G.CHAMBRE


# ── La fin de la parole, devant la porte (29/11) ───────────────────────────────

PAROLE = (G.Q_PAROLE, {"type": "transport", "cible": G.CHAMBRE})
ESCORTE_ANA = (G.Q_ESCORTE_ANA, {"type": "escorte", "cible": G.CHAMBRE})


def test_l_ecaille_se_remet_devant_la_porte_et_plus_a_l_institut():
	offre = DOCS[G.ECHIDNA]["services"]["transport"]["offre"]
	# Un transport écrit sans `duree` expire en une heure réelle : bien plus long que l'énigme et le combat.
	assert offre["destination"] == G.CHAMBRE and offre["duree"] > character_stats.QUETE_TRANSPORT_DUREE_SECONDES
	assert "transport" not in DOCS[G.ANA]["services"]
	assert DOCS[G.ANA]["services"]["escorte"]["offre"]["destination"] == G.CHAMBRE
	assert DOCS[G.ANA_PORTE]["services"]["transport"]["noeuds"]["livre"] == "passage_01"
	assert DOCS[G.ANA_PORTE]["services"]["acces"]["lieu"] == G.COMBAT_PORTE


def test_ana_propose_l_escorte_pendant_la_parole_seulement():
	offerte = {"escorte_offerte": True}
	assert "ecaille_porte" in _visibles(G.ANA, actives=[G.Q_PAROLE], flags=offerte)
	assert "ecaille_porte" not in _visibles(G.ANA, flags=offerte)
	assert "ecaille_porte" not in _visibles(G.ANA, reussies=[G.Q_PAROLE], flags=offerte)
	assert DOCS[G.ANA_ESCORTE]["voix_protege"] == {"quete": G.Q_ESCORTE_ANA, "prenom": "Ana"}


def test_ana_quitte_l_institut_le_temps_de_l_escorte_et_du_passage():
	cond = _entree(G.INSTITUT, G.ANA)["conditions"]
	assert _ok(_perso(), cond)
	assert _ok(_perso(actives=[PAROLE]), cond)
	assert not _ok(_perso(actives=[PAROLE, ESCORTE_ANA]), cond)
	assert not _ok(_perso(actives=[PAROLE], reussies=[G.Q_ESCORTE_ANA]), cond)
	assert _ok(_perso(reussies=[G.Q_PAROLE, G.Q_ESCORTE_ANA]), cond)
	# La descente vise aussi la chambre : Ana reste à l'Institut (elle y parle de la descente).
	assert _ok(_perso(actives=[(G.Q_DESCENTE, {"type": "escorte", "cible": G.CHAMBRE})]), cond)


def test_devant_la_porte_pendant_la_parole_puis_chacun_chez_soi():
	ana = _entree(G.CHAMBRE, G.ANA_PORTE)["conditions"]
	assert not _ok(_perso(actives=[PAROLE]), ana)
	assert _ok(_perso(actives=[PAROLE], reussies=[G.Q_ESCORTE_ANA]), ana)
	assert not _ok(_perso(reussies=[G.Q_PAROLE, G.Q_ESCORTE_ANA]), ana)
	for pid in (G.ECHIDNA_PORTE, G.AELIS_PORTE):
		cond = _entree(G.CHAMBRE, pid)["conditions"]
		assert _ok(_perso(actives=[PAROLE]), cond) and not _ok(_perso(reussies=[G.Q_PAROLE]), cond)
	antre = _entree(G.ANTRE, G.ECHIDNA)["conditions"]
	assert not _ok(_perso(actives=[PAROLE]), antre) and _ok(_perso(reussies=[G.Q_PAROLE]), antre)
	fare = _entree(G.AUBERGE, G.AELIS_MU)["conditions"]
	sceau = {"reussies": [G.PARTIR, G.Q_DESCENTE], "enigmes": [G.E_SCELLEMENT]}
	assert _ok(_perso(**sceau), fare) and not _ok(_perso(actives=[PAROLE], **sceau), fare)


def test_ana_devant_la_porte_passage_puis_defense_puis_ecaille():
	tenir = _visibles(G.ANA_PORTE, actives=[G.Q_PAROLE])
	defendre = _visibles(G.ANA_PORTE, actives=[G.Q_PAROLE], enigmes=[G.E_PASSAGE], flags={"acces_ouvrable": True})
	poser = _visibles(G.ANA_PORTE, actives=[G.Q_PAROLE], enigmes=[G.E_PASSAGE],
					  flags={"transport_a_livrer": True, "acces_libere": True})
	apres = _visibles(G.ANA_PORTE, reussies=[G.Q_PAROLE])
	assert "consignes" in tenir and not {"defendre", "poser", "apres"} & tenir
	assert "defendre" in defendre and not {"consignes", "poser"} & defendre
	assert "poser" in poser and "defendre" not in poser
	assert "apres" in apres and not {"consignes", "defendre", "poser"} & apres


def test_echidna_devant_la_porte_puis_le_releve():
	avant = _visibles(G.ECHIDNA_PORTE, actives=[G.Q_PAROLE])
	tenu = _visibles(G.ECHIDNA_PORTE, actives=[G.Q_PAROLE], enigmes=[G.E_PASSAGE])
	apres = _visibles(G.ECHIDNA_PORTE, reussies=[G.Q_PAROLE], flags={"don_recu": False})
	assert "montee" in avant and "fonds" not in avant
	assert "fonds" in tenu and "montee" not in tenu
	assert {"retrouvailles", "releve"} <= apres
	assert DOCS[G.ECHIDNA_PORTE]["services"]["don"]["item"] == G.COPIE_RELEVE


def test_la_defense_de_la_porte_s_ouvre_passage_tenu_et_une_seule_fois():
	cond = DOCS[G.COMBAT_PORTE]["acces"]["conditions"]
	assert not _ok(_perso(actives=[PAROLE]), cond)
	assert _ok(_perso(actives=[PAROLE], enigmes=[G.E_PASSAGE]), cond)
	assert not _ok(_perso(actives=[PAROLE], enigmes=[G.E_PASSAGE], victoires=[G.COMBAT_PORTE]), cond)
	assert DOCS[G.D_PORTE]["battle_maps"][0]["composition"] == {G.E_NAGA: 2, G.E_MURENE: 1}
	assert _ok(_perso(actives=[PAROLE]), DOCS[G.E_PASSAGE]["conditions"])
	assert not _ok(_perso(reussies=[G.Q_PAROLE]), DOCS[G.E_PASSAGE]["conditions"])


def test_musiques_de_l_antre_et_de_la_chambre_sur_disque():
	for lieu_id, fichier in ((G.ANTRE, G.MUSIQUE_ANTRE), (G.CHAMBRE, G.MUSIQUE_CHAMBRE),
							 (G.D_PORTE, G.MUSIQUE_COMBAT_PORTE)):
		assert DOCS[lieu_id]["musique"] == fichier
		assert os.path.exists(os.path.join(RACINE, "templates", "resources", "sounds", fichier)), fichier


def test_la_fin_se_rejoue_sans_rien_changer():
	"""Appliquée deux fois (générateur complet puis générateur delta sur le dump importé)."""
	ids = list(G.FIN_PAROLE_RETOUCHES)
	une = {d["_id"]: d for d in G.fin_de_la_parole([DOCS[i] for i in ids])}
	deux = {d["_id"]: d for d in G.fin_de_la_parole(list(une.values()))}
	assert une == deux


def test_echidna_fuit_et_laisse_sa_mue():
	assert DOCS["item:echidna"]["nom"] == "Mue d'Échidna"
	assert DOCS[G.E_ECHIDNA].get("nom_propre") is True and DOCS[G.E_ECHIDNA]["genre"] == "f"


# ── Calibrage (potentiel mesuré sur le dump augmenté des espèces neuves) ────────

def _potentiel(espece, profil):
	from utils import potentiel
	return potentiel.potentiel_menace(espece, profil, _get)[0]


def test_trois_naga_passent_le_rang_a_et_echidna_le_rang_s():
	plancher = character_stats.QUETE_RANG_POTENTIEL_MIN
	naga = _potentiel(G.E_NAGA, "profil:veteran")
	assert naga < plancher["A"] <= 3 * naga
	assert _potentiel(G.E_ECHIDNA, "profil:heros") >= plancher["S"]


# ── Images livrées (26/11) ──────────────────────────────────────────────────────

RESSOURCES = os.path.join(RACINE, "templates", "resources")


def test_toutes_les_images_livrees_sont_presentes():
	"""Lieux, portraits, cartes de combat et monstres : sur disque sous le nom que porte la donnée."""
	# Lieux et portraits : le lot privé de ses relus, et non `not in BASE` : vide une fois le lot importé
	# (CLAUDE.md § 14 bis).
	ecrits = [d for i, d in DOCS.items() if i not in G.RELUS]
	assert any(d.get("type") == "lieu" for d in ecrits) and any(d.get("type") == "pnj" for d in ecrits)
	for d in ecrits:
		if d.get("type") == "lieu" and d.get("categorie") != "battle_map":
			assert os.path.exists(os.path.join(RESSOURCES, "towns", d["image"])), d["_id"]
		if d.get("type") == "pnj":
			assert os.path.exists(os.path.join(RESSOURCES, "pnj", d["portrait"])), d["_id"]
	for d in DOCS.values():
		if d.get("categorie") == "battle_map":
			assert os.path.exists(os.path.join(RESSOURCES, "battle_maps", d["image"])), d["_id"]
		if d.get("type") == "espece":
			assert os.path.exists(os.path.join(RESSOURCES, "monsters", d["image"])), d["_id"]


@pytest.mark.parametrize("salle_id", [G.CONDUITES, G.LISIERE, G.COMBAT_ANTRE, G.COMBAT_PORTE])
def test_la_grille_d_une_salle_est_d_un_seul_tenant(salle_id):
	salle = DOCS[salle_id]
	assert salle["dimensions"] == {"x": G.L_CARTE, "y": G.H_CARTE}
	cells = salle["cells"]
	assert len(cells) == G.H_CARTE and all(len(r) == G.L_CARTE for r in cells)
	sol = {(x, y) for y, r in enumerate(cells) for x, v in enumerate(r) if v}
	vus, pile = {min(sol)}, [min(sol)]
	while pile:
		x, y = pile.pop()
		for q in ((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
			if q in sol and q not in vus:
				vus.add(q)
				pile.append(q)
	assert vus == sol

def test_aucune_scene_coupee():
	"""Aucune action d'un dialogue de CE lot n'efface son PNJ en pleine scène, aucun choix « après la
	quête » chez un PNJ présent pendant seulement (`lint_dialogues.fautes_scenes_coupees`, cas réel de la
	porte scellée sous Mu). Lu sur le dump + la sortie du générateur, fautes du lot seules."""
	monde = list({**BASE, **dict(DOCS)}.values())
	assert lint_dialogues.fautes_scenes_coupees(monde, ids=set(dict(DOCS))) == []
