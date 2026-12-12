# tests/test_carte_quete.py
# Bouton 🗺️ d'une quête dont le snapshot ne dit pas où aller (utils/carte_quete.py, demande du 12/12/2026) :
# offre écrite RELUE (apport de Þórir, « Les feux du tertre » ; offre d'une personnalité), zone DÉRIVÉE d'une
# quête d'influence kill / collect (« Une bête pour le blót »), PORTE d'une visite. Carte seule : aucune
# rencontre garantie.

from utils import apport, carte_quete, focalisation, influence, marche, quetes

CITE = "lieu:reykjavik"
PAYS = "lieu:islande"
HOF = "lieu:le_hof_des_sources"
HALLE = "lieu:la_halle_d_ingolfur"
HALTE = "lieu:la_halte_des_fumees"
LANDE = "zone:lande_arctique"
BOEUF = "espece:boeufs_musques"
PERSO = "pnj:thorgeirr_godi"


def _monde():
	"""Une cité reliée à son pays ; deux placements de lande arctique (bœuf musqué PAR DÉFAUT), l'un
	près de la porte de la cité, l'autre loin ; une ressource écrite sur le pays."""
	pays = {"_id": PAYS, "type": "lieu", "label": "Islande", "dimensions": {"x": 80, "y": 50},
			"zone_influences": [{"zone": LANDE, "x": 70, "y": 10, "w": 4, "h": 4},
								{"zone": LANDE, "x": 33, "y": 30, "w": 4, "h": 4}],
			"ressources": [{"ressource": "item:obsidienne", "zones": [LANDE]}]}
	return {
		CITE: {"_id": CITE, "type": "lieu", "label": "Reykjavík", "dimensions": {"x": 88, "y": 48}},
		PAYS: pays,
		HOF: {"_id": HOF, "type": "lieu", "label": "Le Hof des Sources", "lieu_parent": CITE},
		HALLE: {"_id": HALLE, "type": "lieu", "label": "La Halle d'Ingólfur", "lieu_parent": CITE},
		LANDE: {"_id": LANDE, "type": "zone_influence", "defauts_rencontres": [{"espece": BOEUF}]},
		"espece:boeufs_musques": {"_id": BOEUF, "nom": "Bœufs musqués"},
	}


# Forme de `focalisation.charger_graphe` : `porte` = la case du lien CÔTÉ lieu de la clé.
GRAPHE = {
	CITE: [{"link_id": "link:a", "voisin": PAYS, "porte": (40, 47)},
		   {"link_id": "link:b", "voisin": HOF, "porte": (52, 30)},
		   {"link_id": "link:c", "voisin": HALLE, "porte": (43, 26)}],
	PAYS: [{"link_id": "link:a", "voisin": CITE, "porte": (30, 32)}],
	HOF: [{"link_id": "link:b", "voisin": CITE, "porte": (5, 5)}],
	HALLE: [{"link_id": "link:c", "voisin": CITE, "porte": (6, 6)}],
}


def _perso(**offre):
	tpl = {"cle": "une_bete_pour_le_blot", "titre": "Une bête pour le blót", "etape_min": "inconnu",
		   "objectif": {"type": "kill", "cible": BOEUF, "quantite": 1}, "impacts": {"dependance": "+"},
		   "recompenses": {"xp": 140, "cuivre": 400}}
	tpl.update(offre)
	return {"_id": PERSO, "type": "pnj", "nom": "Þorgeirr",
			"influence": {"cite": CITE, "antichambre": HOF, "intermediaire": "pnj:steinvor_gydja", "offres": [tpl]}}


def _quete(perso):
	tpl = perso["influence"]["offres"][0]
	q = quetes.snapshot_quete(influence.construire_quete(perso, tpl, uid="x"))
	q["influence"] = influence.bloc_influence(perso, tpl)
	return q


# ── Zone dérivée ─────────────────────────────────────────────────────────────

def test_la_bete_se_cherche_dans_la_zone_la_plus_proche_de_la_cite():
	docs = _monde()
	loc = carte_quete.localiser(_quete(_perso()), docs.get, lambda: GRAPHE)
	assert loc == {"lieu": PAYS, "position": {"x": 33, "y": 30}, "depart": HOF}


def test_une_matiere_se_cherche_par_sa_ressource_sinon_par_son_espece_source():
	docs = _monde()
	q = _quete(_perso(objectif={"type": "collect", "cible": "item:obsidienne", "quantite": 3}))
	assert carte_quete.localiser(q, docs.get, lambda: GRAPHE)["lieu"] == PAYS
	# Carcasse : `item:boeufs_musques` → `espece:boeufs_musques` (règle du nom, espèce en base).
	q = _quete(_perso(objectif={"type": "collect", "cible": "item:boeufs_musques", "quantite": 1}))
	assert carte_quete.localiser(q, docs.get, lambda: GRAPHE)["position"] == {"x": 33, "y": 30}


def test_la_cite_passe_avant_les_lieux_relies():
	docs = _monde()
	docs[CITE]["zone_influences"] = [{"zone": LANDE, "x": 10, "y": 10, "w": 2, "h": 2}]
	assert carte_quete.localiser(_quete(_perso()), docs.get, lambda: GRAPHE)["lieu"] == CITE


def test_introuvable_ou_achete_aucune_carte():
	docs = _monde()
	q = _quete(_perso(objectif={"type": "collect", "cible": "item:cristal_de_mana_jaune", "quantite": 1}))
	assert carte_quete.localiser(q, docs.get, lambda: GRAPHE) is None
	# Une quête ordinaire (ni influence, ni visite, ni offre écrite) : rien, et le graphe n'est pas lu.
	ordinaire = {"id": "quete:x", "giver": HALTE, "objectif": {"type": "kill", "cible": BOEUF, "quantite": 1}}
	assert carte_quete.localiser(ordinaire, docs.get, lambda: 1 / 0) is None


# ── Offre écrite (et relue) ──────────────────────────────────────────────────

LOC = {"lieu": PAYS, "position": {"x": 12, "y": 40}}


def test_la_localisation_ecrite_d_une_offre_d_influence_passe_avant_la_derivee():
	docs = _monde()
	perso = _perso(localisation=LOC)
	assert influence.fautes_offre(perso["influence"]["offres"][0]) == []
	assert influence.localisation_de(perso["influence"]["offres"][0]) == LOC
	docs[PERSO] = perso
	# Snapshot d'avant (sans `localisation`) : l'offre est RELUE chez la personnalité.
	assert carte_quete.localiser(_quete(perso), docs.get, lambda: GRAPHE) == dict(LOC, depart=HOF)


def test_localisation_d_influence_fautive_refusee():
	for faute, objectif in ((dict(LOC, rencontre={"espece": BOEUF}), None), ({"lieu": PAYS}, None),
						   (LOC, {"type": "visite", "cible": HALLE})):
		tpl = _perso(localisation=faute, **({"objectif": objectif} if objectif else {}))["influence"]["offres"][0]
		assert influence.fautes_offre(tpl), faute


def test_un_apport_accepte_avant_sa_localisation_relit_l_offre_du_pnj():
	thorir = {"_id": "pnj:thorir", "services": {"apport": {"offre": {
		"id": "quete:les_feux_du_tertre", "item": "item:draugr", "quantite": 1}}}}
	docs = {HALTE: {"_id": HALTE, "pnj": [{"character": "pnj:thorir"}]}, "pnj:thorir": thorir}
	q = apport.accepter({}, thorir, HALTE)
	assert "localisation" not in q and carte_quete.localiser(q, docs.get, lambda: {}) is None
	thorir["services"]["apport"]["offre"]["localisation"] = LOC
	assert carte_quete.localiser(q, docs.get, lambda: {}) == dict(LOC, depart=None)


# ── Visite ───────────────────────────────────────────────────────────────────

def test_une_visite_se_montre_sur_la_porte_du_lieu_dans_sa_cite():
	docs = _monde()
	q = _quete(_perso(objectif={"type": "visite", "cible": HALLE}))
	assert carte_quete.localiser(q, docs.get, lambda: GRAPHE) == {
		"lieu": CITE, "position": {"x": 43, "y": 26}, "depart": HOF}


# ── quete_detail ─────────────────────────────────────────────────────────────

def test_quete_detail_pose_la_carte_et_la_retire_une_fois_l_objectif_atteint(monkeypatch):
	docs = _monde()
	monkeypatch.setattr(marche, "_lieu_image_route", lambda lieu: ("x.webp", "maps"))
	monkeypatch.setattr(focalisation, "charger_graphe", lambda fd: GRAPHE)
	q = _quete(_perso())
	detail = quetes.quete_detail({}, q, docs.get)
	assert detail["carte"]["lieu_nom"] == "Islande" and detail["carte"]["position"] == {"x": 33, "y": 30}
	# Repère : de la porte de la cité sur le pays (30, 32) vers la zone (33, 30), ancré sur la cité.
	assert detail["carte"]["direction_texte"] == "Au nord-est de Reykjavík"
	q["progress"] = 1
	assert "carte" not in quetes.quete_detail({}, q, docs.get)
	# Visite dans la même cité : ancrée sur l'antichambre.
	visite = _quete(_perso(objectif={"type": "visite", "cible": HALLE}))
	assert quetes.quete_detail({}, visite, docs.get)["carte"]["direction_texte"] == "Au nord-ouest du Hof des Sources"
