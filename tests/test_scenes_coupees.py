"""utils/lint_dialogues.fautes_scenes_coupees — un dialogue qui mène nulle part.

Règle GÉNÉRIQUE, sur des docs fabriqués : la condition de présence d'un PNJ est repassée à chaque clic ;
une action de son dialogue qui la fait tomber, suivie d'un choix qui demande encore le serveur, répond
« Personne à qui parler ici » ; un choix « après la quête » chez un PNJ présent « pendant » seulement
n'est jamais visible. Le linter (`analyser`, bouton « Vérifier » d'/admin et dev/lint_dialogues.py) et
les tests de générateurs de quêtes (`test_aucune_scene_coupee`) appliquent la même règle à tout contenu.
"""

from utils import lint_dialogues as L

Q = "quete:q"
CHAMBRE = "lieu:l"


def _monde(reste=False, issue_continue=True, condition_apres=False, id_de_l_offre=Q):
	entree = {"character": "pnj:p", "probabilite": 1,
			  "conditions": [{"quete_active": {"types": ["transport"], "cible": CHAMBRE}}]}
	if reste:
		entree["reste_la_visite"] = True
	suite = [{"id": "regarder", "label": "Regarder.", "next": "passage_02"}] if issue_continue \
		else [{"id": "fin", "label": "(Se taire.)", "next": "fin"}]
	accueil = [{"id": "poser", "label": "Agir.", "condition": {"transport_a_livrer": True},
				"action": {"service": "transport", "op": "livrer"}}]
	if condition_apres:
		accueil.append({"id": "apres", "label": "« Et maintenant ? »", "next": "fin",
						"condition": {"quete_reussie": {"id": Q}}})
	pnj_doc = {"_id": "pnj:p", "type": "pnj",
		   "services": {"transport": {"noeuds": {"livre": "passage_01", "incomplet": "sans_ecaille"}}},
		   "dialogue": {"noeud_depart": "accueil", "noeuds": {
			   "accueil": {"texte": "…", "choix": accueil},
			   "passage_01": {"texte": "…", "choix": suite},
			   "passage_02": {"texte": "…", "choix": [{"id": "fin", "label": "…", "next": "fin"}]},
			   "sans_ecaille": {"texte": "…", "choix": [{"id": "ok", "label": "Revenir.", "next": "accueil"}]}}}}
	donneur = {"_id": "pnj:donneur", "type": "pnj",
			   "services": {"transport": {"offre": {"id": id_de_l_offre, "destination": CHAMBRE},
										  "noeuds": {"accepte": "ok"}}},
			   "dialogue": {"noeuds": {"ok": {"texte": "…", "choix": []}}}}
	return [{"_id": CHAMBRE, "type": "lieu", "pnj": [entree]}, pnj_doc, donneur]


def test_une_action_qui_efface_son_pnj_avant_la_fin_de_la_scene_est_signalee():
	fautes = L.fautes_scenes_coupees(_monde())
	assert len(fautes) == 1 and "« poser »" in fautes[0] and "passage_01" in fautes[0]


def test_reste_la_visite_ou_une_issue_qui_clot_suffisent():
	assert L.fautes_scenes_coupees(_monde(reste=True)) == []
	assert L.fautes_scenes_coupees(_monde(issue_continue=False)) == []


def test_un_choix_apres_la_quete_chez_un_pnj_present_pendant_seulement_est_signale():
	fautes = L.fautes_scenes_coupees(_monde(issue_continue=False, condition_apres=True))
	assert len(fautes) == 1 and "« apres »" in fautes[0] and "jamais visible" in fautes[0]
	assert L.fautes_scenes_coupees(_monde(reste=True, condition_apres=True)) == []


def test_une_quete_livree_ailleurs_ne_fait_rien_tomber():
	"""La quête livrée ici n'est pas celle que la présence nomme : pas de faute."""
	monde = _monde()
	monde[2]["services"]["transport"]["offre"]["destination"] = "lieu:ailleurs"
	assert L.fautes_scenes_coupees(monde) == []


def test_une_issue_d_echec_ne_compte_pas():
	"""Issue d'échec (`incomplet`, `trop_charge`…) : l'état du monde ne bouge pas, la présence tient."""
	monde = _monde()
	monde[1]["services"]["transport"]["noeuds"] = {"incomplet": "passage_01"}
	assert L.fautes_scenes_coupees(monde) == []


def test_ids_ne_garde_que_les_fautes_du_lot():
	assert L.fautes_scenes_coupees(_monde(), ids={"lieu:autre"}) == []
	assert len(L.fautes_scenes_coupees(_monde(), ids={CHAMBRE})) == 1


def test_le_linter_d_import_la_signale_comme_erreur():
	"""Bouton « Vérifier » d'/admin et dev/lint_dialogues.py : tout fichier à importer y passe."""
	r = L.analyser(_monde())
	assert any(t["niveau"] == "erreur" and t["doc_id"] == "pnj:p" and "« poser »" in t["message"]
			   for t in r["trouvailles"])
	assert not any("Personne à qui parler" in t["message"] for t in L.analyser(_monde(reste=True))["trouvailles"])


def test_un_choix_apres_la_quete_en_LISTE_de_filtres_est_signale_aussi():
	"""Liste de filtres (ET) : chaque quête exigée RÉUSSIE est contrôlée ; une négation n'exige rien."""
	monde = _monde(issue_continue=False, condition_apres=True)
	cond = monde[1]["dialogue"]["noeuds"]["accueil"]["choix"][-1]["condition"]
	cond["quete_reussie"] = [{"id": "quete:autre", "attendu": False}, {"id": Q}]
	fautes = L.fautes_scenes_coupees(monde)
	assert len(fautes) == 1 and "« apres »" in fautes[0]
	cond["quete_reussie"] = [{"id": Q, "attendu": False}]
	assert L.fautes_scenes_coupees(monde) == []
