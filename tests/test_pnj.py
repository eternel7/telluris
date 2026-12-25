# tests/test_pnj.py
# Logique pure des PNJ de lieu (utils/pnj.py) : tirage de présence persisté, navigation
# de l'arbre de dialogue (conditions, placeholders), service de soin (payant/gratuit
# selon relation). Aucun accès DB — tout est passé en dicts.

from models import character_stats
from utils import lint_dialogues, pnj


# ---------------------------------------------------------------------------
# Fixtures en mémoire
# ---------------------------------------------------------------------------

def _lieu(pnj_entries=None, _id="lieu:temple_test"):
    return {"_id": _id, "type": "lieu", "pnj": pnj_entries or []}


def _entree(character="pnj:reverend", proba=0.7, **extra):
    return {"character": character, "probabilite": proba, "portrait": "pretre.png", **extra}


def _pnj_doc():
    return {
        "_id": "pnj:reverend",
        "type": "pnj",
        "nom": "Révérend Malakor",
        "portrait": "pretre_doc.png",
        "description": "Un prêtre ogre.",
        "services": {
            "soin": {
                "cout_cuivre": 1,
                "fraction_pv": 0.5,
                "gratuit_si": {
                    "lieux": ["lieu:auxerre", "lieu:guilde"],
                    "seuil": 70,
                    "fraction_pv": 1.0,
                },
                "noeuds": {"fait": "soin_fait", "sans_fonds": "soin_sans_fonds", "inutile": "soin_inutile"},
            },
            "don": {
                "item": "item:Eau_benite",
                "quantite": 1,
                "cout_cuivre": 5,
                "gratuit_si": {"lieux": ["lieu:auxerre", "lieu:guilde"], "seuil": 70},
                "noeuds": {"fait": "don_fait", "sans_fonds": "don_sans_fonds", "trop_charge": "don_trop_charge"},
            },
        },
        "dialogue": {
            "noeud_depart": "accueil",
            "noeuds": {
                "accueil": {
                    "texte": "Bienvenue, {prenom}.",
                    "choix": [
                        {"id": "soin", "label": "Soignez-moi ({cout})", "next": "soin_propose"},
                        {"id": "secret", "label": "…", "next": "fin",
                         "condition": {"intro_raison": "secret"}},
                        {"id": "vip", "label": "Salut l'ami", "next": "fin",
                         "condition": {"relation_min": {"lieux": ["lieu:guilde"], "seuil": 70}}},
                        {"id": "fin", "label": "Au revoir"},
                    ],
                },
                "soin_propose": {
                    "texte": "Une offrande de {cout}.",
                    "texte_gratuit": "Pour toi, {prenom}, ce sera gratuit.",
                    "choix": [
                        {"id": "accepter", "label": "Accepter", "action": {"service": "soin"}},
                        {"id": "refuser", "label": "Refuser", "next": "accueil"},
                    ],
                },
                "soin_fait": {"texte": "Voilà.", "choix": [{"id": "fin", "label": "Merci"}]},
            },
        },
    }


def _character(prenom="Aldo", intro_raison=None):
    c = {"prenom": prenom, "currentPV": 10}
    if intro_raison:
        c["intro"] = {"statut": "terminee", "raison": intro_raison}
    return c


def _ctx(relations=None, intro_raison=None, prenom="Aldo"):
    return {"relations": relations or {}, "intro_raison": intro_raison, "prenom": prenom}


# ---------------------------------------------------------------------------
# Tirage de présence
# ---------------------------------------------------------------------------

def test_tirage_present_si_jet_sous_proba():
    lieu = _lieu([_entree(proba=0.7)])
    assert pnj.tirer_pnjs_presents(lieu, rand_fn=lambda: 0.69) == ["pnj:reverend"]
    assert pnj.tirer_pnjs_presents(lieu, rand_fn=lambda: 0.7) == []


def test_tirage_presences_CUMULABLES():
    """Chaque entrée tire SA probabilité : deux PNJ qui passent sont là ensemble, dans
    l'ordre du lieu — la première n'écarte plus la seconde."""
    lieu = _lieu([_entree("pnj:a", proba=1.0), _entree("pnj:b", proba=1.0)])
    assert pnj.tirer_pnjs_presents(lieu, rand_fn=lambda: 0.0) == ["pnj:a", "pnj:b"]


def test_tirage_la_probabilite_de_chacun_est_prise_en_compte():
    """Le jet de l'un ne dit rien de l'autre : seul celui dont la probabilité couvre le jet
    est présent."""
    lieu = _lieu([_entree("pnj:a", proba=0.2), _entree("pnj:b", proba=0.9)])
    assert pnj.tirer_pnjs_presents(lieu, rand_fn=lambda: 0.5) == ["pnj:b"]
    assert pnj.tirer_pnjs_presents(lieu, rand_fn=lambda: 0.95) == []


def test_tirage_deux_entrees_du_meme_pnj_ne_font_qu_un():
    """Cas RÉEL du Garde-manger des 3 fées : quatre entrées (nom, portrait) du même doc
    `pnj:marchand_cuisine`. C'est l'id qui adresse le dialogue — la première entrée tient le
    comptoir, comme sous l'ancienne règle « la première qui passe gagne »."""
    character = _character()
    lieu = _lieu([_entree("pnj:a", proba=1.0), _entree("pnj:a", proba=1.0)])
    lieu["pnj"][0]["nom"] = "Les 3 fées"
    lieu["pnj"][1]["nom"] = "Ysabeau Clairval"
    assert pnj.tirer_pnjs_presents(lieu, rand_fn=lambda: 0.0) == ["pnj:a"]
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0)
    assert [e["nom"] for e in pnj.entrees_pnj_actives(character, lieu)] == ["Les 3 fées"]


def test_tirage_lieu_sans_pnj():
    assert pnj.tirer_pnjs_presents(_lieu()) == []
    assert pnj.tirer_pnjs_presents({"_id": "lieu:x"}) == []


def test_poser_pnj_present_pose_et_persiste():
    character = _character()
    lieu = _lieu([_entree(proba=1.0)])
    assert pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0) is True
    assert character["pnj_present"] == {"lieu": "lieu:temple_test",
                                        "characters": ["pnj:reverend"]}
    # Même lieu → no-op (refresh stable), même si le jet aurait donné autre chose.
    assert pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.99) is False
    assert character["pnj_present"]["characters"] == ["pnj:reverend"]


def test_poser_pnj_present_absent_reste_stable():
    character = _character()
    lieu = _lieu([_entree(proba=0.5)])
    assert pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.9) is True
    assert character["pnj_present"] == {"lieu": "lieu:temple_test", "characters": []}
    assert pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0) is False


def test_poser_pnj_present_changement_de_lieu_retire():
    character = _character()
    pnj.poser_pnj_present(character, _lieu([_entree(proba=1.0)]), rand_fn=lambda: 0.0)
    autre = _lieu(_id="lieu:autre")
    assert pnj.poser_pnj_present(character, autre, rand_fn=lambda: 0.0) is True
    assert character["pnj_present"] == {"lieu": "lieu:autre", "characters": []}


def test_entree_pnj_active():
    character = _character()
    lieu = _lieu([_entree(proba=1.0)])
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0)
    entree = pnj.entree_pnj_active(character, lieu)
    assert entree and entree["character"] == "pnj:reverend"
    # Tirage périmé (autre lieu) → None.
    assert pnj.entree_pnj_active(character, _lieu(_id="lieu:autre")) is None
    # PNJ absent au tirage → None.
    character["pnj_present"]["characters"] = []
    assert pnj.entree_pnj_active(character, lieu) is None
    # Entrée retirée de la donnée depuis le tirage → None.
    character["pnj_present"]["characters"] = ["pnj:disparu"]
    assert pnj.entree_pnj_active(character, lieu) is None


def test_entrees_pnj_actives_rend_TOUS_les_presents_dans_l_ordre_du_lieu():
    character = _character()
    lieu = _lieu([_entree("pnj:a", proba=1.0), _entree("pnj:b", proba=1.0)])
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0)
    assert [e["character"] for e in pnj.entrees_pnj_actives(character, lieu)] \
        == ["pnj:a", "pnj:b"]


def test_reste_la_visite_survit_a_sa_condition_jusqu_au_depart():
    """Ana devant la porte scellée : poser l'écaille livre le transport qui conditionne sa
    présence. Marquée `reste_la_visite`, tirée à l'entrée, elle reste joignable pour la fin de
    la scène ; sans la marque, elle disparaît dès que sa condition cesse (relecture autoritative)."""
    etat = {"tient": True}
    cond = lambda conds: etat["tient"]  # noqa: E731
    lieu = _lieu([dict(_entree("pnj:ana", proba=1.0), conditions=[{"x": 1}], reste_la_visite=True),
                  dict(_entree("pnj:autre", proba=1.0), conditions=[{"x": 1}])])
    character = _character()
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0, condition_fn=cond)
    etat["tient"] = False
    assert [e["character"] for e in pnj.entrees_pnj_actives(character, lieu, condition_fn=cond)] == ["pnj:ana"]
    assert pnj.entree_pnj_active(character, lieu, condition_fn=cond, pnj_id="pnj:ana")
    # Départ (tirage d'un autre lieu), puis retour : le tirage repasse par la condition.
    pnj.poser_pnj_present(character, _lieu(_id="lieu:autre"), rand_fn=lambda: 0.0, condition_fn=cond)
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0, condition_fn=cond)
    assert pnj.entrees_pnj_actives(character, lieu, condition_fn=cond) == []


def test_reste_la_visite_ne_fait_pas_apparaitre_qui_n_a_pas_ete_tire():
    """La marque prolonge une présence TIRÉE, elle n'en crée aucune : condition fausse dès
    l'entrée ⇒ absente, marque ou pas (ni ajoutée à la main dans `pnj_present` par un autre lieu)."""
    lieu = _lieu([dict(_entree("pnj:ana", proba=1.0), conditions=[{"x": 1}], reste_la_visite=True)])
    character = _character()
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0, condition_fn=lambda c: False)
    assert character["pnj_present"]["characters"] == []
    assert pnj.entrees_pnj_actives(character, lieu, condition_fn=lambda c: False) == []


def test_entree_pnj_active_designe_son_interlocuteur():
    """Plusieurs PNJ présents : c'est l'id qui dit à qui l'on parle ; sans id, le premier."""
    character = _character()
    lieu = _lieu([_entree("pnj:a", proba=1.0), _entree("pnj:b", proba=1.0)])
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0)
    assert pnj.entree_pnj_active(character, lieu)["character"] == "pnj:a"
    assert pnj.entree_pnj_active(character, lieu, pnj_id="pnj:b")["character"] == "pnj:b"
    # Un PNJ qui n'est pas là ne se laisse pas adresser (requête forgée, ou parti depuis).
    assert pnj.entree_pnj_active(character, lieu, pnj_id="pnj:absent") is None


def test_pnj_poste_sur_une_case_n_est_la_que_sur_elle():
    """`cases` : tiré pour TOUT le lieu à l'entrée (le pas suivant ne re-tire pas), mais
    ligne d'action et dialogue n'existent que sur sa case — Philibert à la descente des
    catacombes, et non sur toutes les cases de Lutecia."""
    character = _character()
    character["position"] = {"x": 3, "y": 4}
    lieu = _lieu([_entree("pnj:poste", proba=1.0, cases=[[26, 27]]),
                  _entree("pnj:partout", proba=1.0)])
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0)
    assert character["pnj_present"]["characters"] == ["pnj:poste", "pnj:partout"]
    assert [e["character"] for e in pnj.entrees_pnj_actives(character, lieu)] == ["pnj:partout"]
    assert pnj.entree_pnj_active(character, lieu, pnj_id="pnj:poste") is None
    # Les offres se tirent à l'entrée sur tout le lieu : `toutes_cases`.
    assert [e["character"] for e in pnj.entrees_pnj_actives(character, lieu, toutes_cases=True)] \
        == ["pnj:poste", "pnj:partout"]
    character["position"] = {"x": 26, "y": 27}
    assert [e["character"] for e in pnj.entrees_pnj_actives(character, lieu)] \
        == ["pnj:poste", "pnj:partout"]
    assert pnj.entree_pnj_active(character, lieu, pnj_id="pnj:poste")["character"] == "pnj:poste"


def test_pnj_a_deux_postes_rend_l_entree_de_la_case():
    """Deux entrées d'un même PNJ à des cases différentes : chacune vaut sur SA case (le
    filtre de case passe AVANT le « une entrée par PNJ »)."""
    character = _character()
    lieu = _lieu([_entree("pnj:a", proba=1.0, cases=[[1, 1]], nom="Au puits"),
                  _entree("pnj:a", proba=1.0, cases=[[5, 5]], nom="Au marché")])
    pnj.poser_pnj_present(character, lieu, rand_fn=lambda: 0.0)
    character["position"] = {"x": 5, "y": 5}
    assert [e["nom"] for e in pnj.entrees_pnj_actives(character, lieu)] == ["Au marché"]
    character["position"] = {"x": 2, "y": 2}
    assert pnj.entrees_pnj_actives(character, lieu) == []


def test_sur_sa_case_fail_closed():
    assert pnj.sur_sa_case({"character": "pnj:a"}, None)
    assert pnj.sur_sa_case({"cases": []}, None)
    assert not pnj.sur_sa_case({"cases": [[1, 2]]}, None)
    assert not pnj.sur_sa_case({"cases": [[1, 2]]}, {"x": "?", "y": 2})
    assert not pnj.sur_sa_case({"cases": [[1, 2]]}, {"x": 2, "y": 1})
    assert not pnj.sur_sa_case({"cases": [[1, 2, 3], "1,2"]}, {"x": 1, "y": 2})
    assert pnj.sur_sa_case({"cases": [[0, 0], [1, 2]]}, {"x": 1, "y": 2})


def test_pnj_present_forme_d_avant_le_cumul_toujours_lue():
    """Aucune migration (Conventions §4) : un personnage sauvegardé avant le cumul porte
    `character: id` et non `characters: [...]` — il garde son PNJ jusqu'à son prochain pas."""
    character = _character()
    lieu = _lieu([_entree(proba=1.0)])
    character["pnj_present"] = {"lieu": "lieu:temple_test", "character": "pnj:reverend"}
    assert pnj.entree_pnj_active(character, lieu)["character"] == "pnj:reverend"
    character["pnj_present"] = {"lieu": "lieu:temple_test", "character": None}
    assert pnj.entrees_pnj_actives(character, lieu) == []


def test_pnj_payload_priorite_entree_puis_doc():
    entree = _entree(image="temple_avec_pnj.png", description="Sur les marches.")
    payload = pnj.pnj_payload(entree, _pnj_doc())
    assert payload["nom"] == "Révérend Malakor"
    assert payload["portrait"] == "pretre.png"          # entrée du lieu prioritaire
    assert payload["image_lieu"] == "temple_avec_pnj.png"
    assert payload["description"] == "Sur les marches."
    # Sans portrait/description d'entrée → repli sur le doc PNJ.
    payload2 = pnj.pnj_payload({"character": "pnj:reverend"}, _pnj_doc())
    assert payload2["portrait"] == "pretre_doc.png"
    assert payload2["description"] == "Un prêtre ogre."
    assert payload2["image_lieu"] is None


# ---------------------------------------------------------------------------
# Contexte & conditions
# ---------------------------------------------------------------------------

def test_contexte_dialogue_resout_les_lieux_cites():
    character = _character(intro_raison="secret")
    valeurs = {"lieu:auxerre": 80, "lieu:guilde": 40}
    ctx = pnj.contexte_dialogue(character, _pnj_doc(), lambda lid: valeurs.get(lid, 50))
    assert ctx["relations"] == {"lieu:auxerre": 80, "lieu:guilde": 40}
    assert ctx["intro_raison"] == "secret"
    assert ctx["prenom"] == "Aldo"


def test_condition_relation_min_ou_logique():
    cond = {"relation_min": {"lieux": ["lieu:a", "lieu:b"], "seuil": 70}}
    assert pnj.condition_ok(cond, _ctx({"lieu:a": 30, "lieu:b": 70})) is True
    assert pnj.condition_ok(cond, _ctx({"lieu:a": 69, "lieu:b": 69})) is False
    assert pnj.condition_ok(cond, _ctx()) is False        # aucune relation connue
    assert pnj.condition_ok(None, _ctx()) is True         # sans condition


def test_condition_intro_raison():
    cond = {"intro_raison": "secret"}
    assert pnj.condition_ok(cond, _ctx(intro_raison="secret")) is True
    assert pnj.condition_ok(cond, _ctx(intro_raison="famine")) is False
    assert pnj.condition_ok(cond, _ctx()) is False


# ---------------------------------------------------------------------------
# Navigation de l'arbre
# ---------------------------------------------------------------------------

def test_noeud_client_filtre_les_choix_et_substitue():
    doc = _pnj_doc()
    soin = {"cout_cuivre": 1, "fraction_pv": 0.5, "gratuit": False}
    noeud = pnj.noeud_client(doc, "accueil", _ctx(), soin)
    assert noeud["texte"] == "Bienvenue, Aldo."
    ids = [c["id"] for c in noeud["choix"]]
    assert ids == ["soin", "fin"]                         # secret + vip filtrés
    assert noeud["choix"][0]["label"] == "Soignez-moi (1 cuivre)"
    assert noeud["choix"][0]["action"] is False           # pas d'action sur ce choix
    # Conditions remplies → choix visibles.
    ctx = _ctx({"lieu:guilde": 90}, intro_raison="secret")
    ids2 = [c["id"] for c in pnj.noeud_client(doc, "accueil", ctx, soin)["choix"]]
    assert ids2 == ["soin", "secret", "vip", "fin"]


def test_noeud_client_texte_gratuit_et_cout():
    doc = _pnj_doc()
    gratuit = {"cout_cuivre": 0, "fraction_pv": 1.0, "gratuit": True}
    noeud = pnj.noeud_client(doc, "soin_propose", _ctx(), gratuit)
    assert noeud["texte"] == "Pour toi, Aldo, ce sera gratuit."
    payant = {"cout_cuivre": 1, "fraction_pv": 0.5, "gratuit": False}
    noeud2 = pnj.noeud_client(doc, "soin_propose", _ctx(), payant)
    assert noeud2["texte"] == "Une offrande de 1 cuivre."
    assert noeud2["choix"][0]["action"] is True


def test_noeud_client_porte_l_illustration_seulement_si_elle_est_ecrite():
	doc = {"dialogue": {"noeuds": {"a": {"texte": "x", "image": "grotte.webp", "choix": []},
								   "b": {"texte": "y", "choix": []}}}}
	assert pnj.noeud_client(doc, "a", {})["image"] == "grotte.webp"
	assert "image" not in pnj.noeud_client(doc, "b", {})


def test_noeud_client_inconnu():
    assert pnj.noeud_client(_pnj_doc(), "nexiste_pas", _ctx()) is None
    assert pnj.noeud_client({}, "accueil", _ctx()) is None


def test_noeud_client_signale_le_choix_a_saisie_libre():
    # Le client doit savoir qu'il affiche un champ texte ; les choix ordinaires restent des boutons.
    doc = {"dialogue": {"noeud_depart": "d", "noeuds": {"d": {"texte": "Quel lieu ?", "choix": [
        {"id": "chercher", "label": "Demander", "saisie": True, "action": {"service": "direction"}},
        {"id": "non", "label": "Rien", "next": "fin"},
    ]}}}}
    choix = pnj.noeud_client(doc, "d", _ctx())["choix"]
    assert [c["saisie"] for c in choix] == [True, False]


def test_choix_valide_revalide_serveur():
    doc = _pnj_doc()
    assert pnj.choix_valide(doc, "accueil", "soin", _ctx())["next"] == "soin_propose"
    assert pnj.choix_valide(doc, "accueil", "inconnu", _ctx()) is None
    assert pnj.choix_valide(doc, "nexiste_pas", "soin", _ctx()) is None
    # Choix existant mais condition non remplie → None (pas de triche client).
    assert pnj.choix_valide(doc, "accueil", "vip", _ctx()) is None
    assert pnj.choix_valide(doc, "accueil", "vip", _ctx({"lieu:guilde": 75})) is not None


# ---------------------------------------------------------------------------
# Délai de réouverture
# ---------------------------------------------------------------------------

def _doc_delai(delai=1800, attente="repos"):
    """Arbre minimal : `adieu` ferme le dialogue pour un temps, `repos` est ce que le PNJ
    répond entre-temps."""
    dialogue = {
        "noeud_depart": "accueil",
        "noeuds": {
            "accueil": {"texte": "Bonjour.", "choix": [{"id": "ok", "next": "adieu"}]},
            "adieu": {"texte": "Repassez.", "delai_min": delai,
                      "choix": [{"id": "ok", "next": "fin"}]},
            "repos": {"texte": "Pas maintenant.", "choix": [{"id": "ok", "next": "fin"}]},
        },
    }
    if attente is not None:
        dialogue["noeud_attente"] = attente
    return {"_id": "pnj:gautier", "type": "pnj", "dialogue": dialogue}


def test_delai_min_de_lit_le_noeud():
    doc = _doc_delai()
    assert pnj.delai_min_de(doc, "adieu") == 1800
    assert pnj.delai_min_de(doc, "accueil") == 0        # champ absent
    assert pnj.delai_min_de(doc, "nexiste_pas") == 0
    assert pnj.delai_min_de({}, "adieu") == 0


def test_delai_min_illisible_ne_verrouille_rien():
    # Une valeur qu'on ne sait pas lire ne doit pas verrouiller un PNJ en silence.
    for brut in (None, 0, -60, "beaucoup", [1800]):
        assert pnj.delai_min_de(_doc_delai(delai=brut), "adieu") == 0


def test_armer_delai_pose_l_entree():
    doc, character = _doc_delai(), {}
    entree = pnj.armer_delai(character, "pnj:gautier", doc, "adieu", 1000)
    assert entree == {"jusqu": 2800, "noeud": "adieu"}
    assert character["dialogues_delais"]["pnj:gautier"] == entree


def test_armer_delai_n_ecrit_rien_sans_delai():
    # ⚠️ Pas même le dictionnaire : un nœud ordinaire ne doit laisser aucune trace.
    character = {}
    assert pnj.armer_delai(character, "pnj:gautier", _doc_delai(), "accueil", 1000) is None
    assert pnj.armer_delai(character, "pnj:gautier", _doc_delai(), None, 1000) is None
    assert pnj.armer_delai(character, "pnj:gautier", _doc_delai(), "fin", 1000) is None
    assert "dialogues_delais" not in character


def test_delai_restant_est_paresseux():
    assert pnj.delai_restant({}, "pnj:gautier", 1000) == 0
    character = {"dialogues_delais": {"pnj:gautier": {"jusqu": 2800, "noeud": "adieu"}}}
    assert pnj.delai_restant(character, "pnj:gautier", 1000) == 1800
    assert pnj.delai_restant(character, "pnj:gautier", 2800) == 0     # échu pile
    assert pnj.delai_restant(character, "pnj:gautier", 9999) == 0
    assert pnj.delai_restant(character, "pnj:autre", 1000) == 0
    # ⚠️ Un getter ne purge pas : l'entrée échue reste en base, inerte.
    assert "pnj:gautier" in character["dialogues_delais"]


def test_noeud_depart_effectif_devie_pendant_le_delai():
    doc = _doc_delai()
    assert pnj.noeud_depart_effectif(doc, 1800) == "repos"
    assert pnj.noeud_depart_effectif(doc, 0) == "accueil"


def test_noeud_depart_effectif_replis():
    # Sans `noeud_attente` déclaré : le départ ordinaire (seul le flag agira).
    assert pnj.noeud_depart_effectif(_doc_delai(attente=None), 1800) == "accueil"
    # ⚠️ Nœud d'attente MORT → repli fail-open sur le départ. Le renvoyer quand même donnerait
    # un `noeud_client` à None, donc un PNJ muet dont le panneau se referme aussitôt.
    assert pnj.noeud_depart_effectif(_doc_delai(attente="disparu"), 1800) == "accueil"
    assert pnj.noeud_depart_effectif({}, 1800) == "accueil"


def test_condition_dialogue_en_attente_se_teste_dans_les_deux_sens():
    # C'est `{"flag": false}` qui verrouille un choix pendant le délai — sans lui, revenir à
    # l'accueil par une branche annexe reproposerait la mission.
    libre = _ctx()
    bloque = _ctx()
    bloque["flags"] = {"dialogue_en_attente": True}
    assert pnj.condition_ok({"dialogue_en_attente": False}, libre) is True
    assert pnj.condition_ok({"dialogue_en_attente": False}, bloque) is False
    assert pnj.condition_ok({"dialogue_en_attente": True}, bloque) is True


# ---------------------------------------------------------------------------
# Récompense de relation portée par un nœud
# ---------------------------------------------------------------------------

_DEFAUT = object()


def _doc_relation(bloc=_DEFAUT, reinit="merci"):
    """Arbre minimal : `merci` verse la réputation, `porte` rouvre ce versement."""
    bloc = {"delta": 1} if bloc is _DEFAUT else bloc
    noeuds = {
        "accueil": {"texte": "Oui ?", "choix": [{"id": "ok", "next": "merci"},
                                                {"id": "go", "next": "porte"}]},
        "merci": {"texte": "Beau travail.", "choix": [{"id": "ok", "next": "fin"}]},
        "porte": {"texte": "Descendez.", "choix": [{"id": "ok", "next": "fin"}]},
    }
    if bloc is not None:
        noeuds["merci"]["relation"] = bloc
    if reinit is not None:
        noeuds["porte"]["relation_reinit"] = reinit
    return {"_id": "pnj:armand", "type": "pnj",
            "dialogue": {"noeud_depart": "accueil", "noeuds": noeuds}}


def test_recompense_relation_normalisee():
    doc = _doc_relation()
    # `lieu` absent = le lieu courant (c'est le router qui tranche) ; la clé est DÉRIVÉE, donc
    # un auteur qui n'écrit pas `unique` obtient quand même le comportement sûr.
    assert pnj.recompense_relation_de(doc, "merci") == {
        "lieu": None, "delta": 1, "cle": "pnj:armand:merci"}
    explicite = _doc_relation({"delta": -2, "lieu": "lieu:auxerre", "unique": "partage"})
    assert pnj.recompense_relation_de(explicite, "merci") == {
        "lieu": "lieu:auxerre", "delta": -2, "cle": "partage"}


def test_recompense_relation_absente_ou_illisible():
    doc = _doc_relation()
    assert pnj.recompense_relation_de(doc, "accueil") is None       # aucun bloc
    assert pnj.recompense_relation_de(doc, "nexiste_pas") is None
    assert pnj.recompense_relation_de({}, "merci") is None
    # Un delta nul ou qu'on ne sait pas lire ne verse rien plutôt que de lever.
    for brut in ({"delta": 0}, {"delta": "beaucoup"}, {"delta": None}, "non", [1]):
        assert pnj.recompense_relation_de(_doc_relation(brut), "merci") is None
    # `unique` non textuel retombe silencieusement sur la clé dérivée (le linter le signale).
    assert pnj.recompense_relation_de(_doc_relation({"delta": 1, "unique": True}),
                                      "merci")["cle"] == "pnj:armand:merci"


def test_marqueur_de_versement_est_unique_et_ne_mute_pas_en_lecture():
    character = {}
    assert pnj.relation_deja_versee(character, "pnj:armand:merci") is False
    assert "dialogues_relations" not in character          # ⚠️ un getter n'initialise rien
    pnj.marquer_relation_versee(character, "pnj:armand:merci", 1000)
    assert character["dialogues_relations"] == {"pnj:armand:merci": 1000}
    assert pnj.relation_deja_versee(character, "pnj:armand:merci") is True
    assert pnj.relation_deja_versee(character, "pnj:armand:autre") is False


def test_relations_a_reinitialiser_resout_la_cle_du_noeud_nomme():
    # On nomme un NŒUD, jamais une clé brute : `unique` explicite et clé dérivée marchent pareil.
    assert pnj.relations_a_reinitialiser(_doc_relation(), "porte") == ["pnj:armand:merci"]
    liste = _doc_relation(reinit=["merci", "merci"])
    assert pnj.relations_a_reinitialiser(liste, "porte") == ["pnj:armand:merci"]   # dédoublonné
    nomme = _doc_relation({"delta": 1, "unique": "partage"})
    assert pnj.relations_a_reinitialiser(nomme, "porte") == ["partage"]
    # ⚠️ Fail-soft : une cible morte est ignorée en jeu (c'est le linter qui la signale).
    assert pnj.relations_a_reinitialiser(_doc_relation(reinit="disparu"), "porte") == []
    assert pnj.relations_a_reinitialiser(_doc_relation(bloc=None), "porte") == []
    assert pnj.relations_a_reinitialiser(_doc_relation(reinit=None), "porte") == []
    assert pnj.relations_a_reinitialiser(_doc_relation(reinit=42), "porte") == []


def test_cycle_verser_lever_verser():
    # C'est toute la boucle du donjon : la seconde commission doit pouvoir rapporter à nouveau.
    doc, character = _doc_relation(), {}
    cle = pnj.recompense_relation_de(doc, "merci")["cle"]
    pnj.marquer_relation_versee(character, cle, 1000)
    assert pnj.relation_deja_versee(character, cle) is True
    assert pnj.oublier_relations_versees(
        character, pnj.relations_a_reinitialiser(doc, "porte")) is True
    assert pnj.relation_deja_versee(character, cle) is False
    # Rien à retirer → rien n'a bougé : l'appelant n'a pas à sauvegarder.
    assert pnj.oublier_relations_versees(character, [cle]) is False
    assert pnj.oublier_relations_versees({}, ["pnj:armand:merci"]) is False


# ---------------------------------------------------------------------------
# Service de soin
# ---------------------------------------------------------------------------

def test_soin_effectif_payant_par_defaut():
    soin = pnj.soin_effectif(_pnj_doc(), _ctx({"lieu:auxerre": 50, "lieu:guilde": 69}))
    assert soin == {"cout_cuivre": 1, "fraction_pv": 0.5, "gratuit": False}


def test_soin_effectif_gratuit_si_une_relation_suffit():
    soin = pnj.soin_effectif(_pnj_doc(), _ctx({"lieu:auxerre": 20, "lieu:guilde": 70}))
    assert soin == {"cout_cuivre": 0, "fraction_pv": 1.0, "gratuit": True}


def test_soin_effectif_sans_service():
    assert pnj.soin_effectif({"services": {}}, _ctx()) is None
    assert pnj.soin_effectif({}, _ctx()) is None


def test_soin_effectif_seuil_defaut_world_var():
    """⚠️ Le seuil est lu SUR LE MODULE et jamais recopié en dur : c'est une variable de monde,
    réglable à chaud depuis `/admin`. Un littéral ici ferait échouer le test à la première
    retouche d'équilibrage — pour un comportement rigoureusement correct."""
    seuil = int(character_stats.PNJ_REPUTATION_SEUIL)
    doc = _pnj_doc()
    del doc["services"]["soin"]["gratuit_si"]["seuil"]    # → défaut PNJ_REPUTATION_SEUIL
    assert pnj.soin_effectif(doc, _ctx({"lieu:auxerre": seuil}))["gratuit"] is True
    assert pnj.soin_effectif(doc, _ctx({"lieu:auxerre": seuil - 1}))["gratuit"] is False


def test_appliquer_soin_fraction_et_clamp():
    character = {"currentPV": 10}
    assert pnj.appliquer_soin(character, pv_max=100, fraction=0.5) == 50
    assert character["currentPV"] == 60
    # Clamp au max : il ne restait que 40 PV à rendre.
    assert pnj.appliquer_soin(character, pv_max=100, fraction=1.0) == 40
    assert character["currentPV"] == 100
    # PV pleins → 0 rendu.
    assert pnj.appliquer_soin(character, pv_max=100, fraction=1.0) == 0


# ---------------------------------------------------------------------------
# Service de don (eau bénite)
# ---------------------------------------------------------------------------

def test_don_effectif_payant_par_defaut():
    don = pnj.don_effectif(_pnj_doc(), _ctx({"lieu:auxerre": 50, "lieu:guilde": 69}))
    assert don == {"item": "item:Eau_benite", "quantite": 1, "cout_cuivre": 5, "gratuit": False,
                   "lieu_parent": None, "rang_guilde": None, "rang_reconnu": None,
                   "unique": False, "unique_porteurs": False, "une_fois": False}


def test_don_effectif_gratuit_si_une_relation_suffit():
    don = pnj.don_effectif(_pnj_doc(), _ctx({"lieu:auxerre": 20, "lieu:guilde": 70}))
    assert don == {"item": "item:Eau_benite", "quantite": 1, "cout_cuivre": 0, "gratuit": True,
                   "lieu_parent": None, "rang_guilde": None, "rang_reconnu": None,
                   "unique": False, "unique_porteurs": False, "une_fois": False}


def test_don_effectif_sans_service_ou_sans_item():
    assert pnj.don_effectif({"services": {}}, _ctx()) is None
    assert pnj.don_effectif({}, _ctx()) is None
    # Service présent mais sans item → None (rien à donner).
    doc = _pnj_doc(); doc["services"]["don"].pop("item")
    assert pnj.don_effectif(doc, _ctx()) is None


def test_don_effectif_seuil_defaut_world_var():
    """Même règle que pour le soin : le seuil se lit sur le module, il ne se recopie pas."""
    seuil = int(character_stats.PNJ_REPUTATION_SEUIL)
    doc = _pnj_doc()
    del doc["services"]["don"]["gratuit_si"]["seuil"]     # → défaut PNJ_REPUTATION_SEUIL
    assert pnj.don_effectif(doc, _ctx({"lieu:auxerre": seuil}))["gratuit"] is True
    assert pnj.don_effectif(doc, _ctx({"lieu:auxerre": seuil - 1}))["gratuit"] is False


def test_appliquer_don_ajoute_references_inventaire():
    character = {}
    # Un exemplaire par poids TIRÉ (par le router, `characters.tirer_poids`) : chacun garde le sien.
    assert pnj.appliquer_don(character, "item:Eau_benite", [0.4, 0.55]) == 2
    assert character["inventaire"] == [
        {"item": "item:Eau_benite", "poids": 0.4},
        {"item": "item:Eau_benite", "poids": 0.55},
    ]
    # Ajout cumulatif.
    assert pnj.appliquer_don(character, "item:Bougie", [0.1]) == 1
    assert len(character["inventaire"]) == 3
    assert character["inventaire"][-1] == {"item": "item:Bougie", "poids": 0.1}


def test_don_inscription_rend_ses_trois_cles_brutes():
    doc = _pnj_doc()
    doc["services"]["don"].update({"lieu_parent": "auto", "rang_guilde": "F", "unique": True})
    don = pnj.don_effectif(doc, _ctx())
    assert (don["lieu_parent"], don["rang_guilde"], don["unique"]) == ("auto", "F", True)


def test_appliquer_don_pose_le_lieu_parent_resolu():
    character = {}
    pnj.appliquer_don(character, "item:carte_aventurier", [0.05], "lieu:lutecia")
    assert character["inventaire"] == [
        {"item": "item:carte_aventurier", "poids": 0.05, "lieu_parent": "lieu:lutecia"}]


def test_don_deja_recu_compare_l_item_ET_la_cite():
    """Une carte d'Auxerre ne vaut pas celle de Lutèce : le don de Lutèce reste ouvert."""
    from utils.characters import item_ref_id, item_ref_lieu
    character = {"inventaire": ["item:pain",
                                {"item": "item:carte_aventurier", "lieu_parent": "lieu:auxerre"}]}
    assert pnj.don_deja_recu(character, "item:carte_aventurier", "lieu:lutecia",
                             item_ref_id, item_ref_lieu) is False
    character["inventaire"].append({"item": "item:carte_aventurier", "lieu_parent": "lieu:lutecia"})
    assert pnj.don_deja_recu(character, "item:carte_aventurier", "lieu:lutecia",
                             item_ref_id, item_ref_lieu) is True
    # Sans `lieu_parent`, une référence héritée (chaîne) compte.
    assert pnj.don_deja_recu(character, "item:pain", None, item_ref_id, item_ref_lieu) is True


def test_don_une_fois_est_un_registre_par_donneur():
    """`une_fois` ne lit pas le sac : l'objet perdu ou vendu, le donneur ne redonne pas ; un autre donneur, si."""
    character = {"inventaire": []}
    assert not pnj.don_deja_fait(character, "pnj:a")
    pnj.noter_don(character, "pnj:a")
    pnj.noter_don(character, "pnj:a")
    assert character["dons_recus"] == ["pnj:a"]
    assert pnj.don_deja_fait(character, "pnj:a") and not pnj.don_deja_fait(character, "pnj:b")
    # Registre illisible ou donneur sans id : rien de reçu, rien d'inscrit.
    assert not pnj.don_deja_fait({"dons_recus": "pnj:a"}, "pnj:a")
    assert not pnj.don_deja_fait({"dons_recus": [None]}, None)
    assert pnj.don_effectif({"services": {"don": {"item": "item:x", "une_fois": True}}}, {})["une_fois"] is True
    assert pnj.don_effectif({"services": {"don": {"item": "item:x"}}}, {})["une_fois"] is False


def test_don_deja_recu_lit_les_porteurs_seulement_s_ils_sont_fournis():
    """`unique_porteurs` (la tête que Jacotte rend) : une tête portée par un compagnon ou une
    monture compte ; sans porteurs fournis, seul le sac du principal (la carte de guilde)."""
    from utils.characters import item_ref_id, item_ref_lieu
    tete = "item:loup_garou_tete"
    principal = {"inventaire": []}
    monture = {"inventaire": [{"item": tete, "poids": 12.0}]}
    assert pnj.don_deja_recu(principal, tete, None, item_ref_id, item_ref_lieu) is False
    assert pnj.don_deja_recu(principal, tete, None, item_ref_id, item_ref_lieu,
                             [{"inventaire": []}, monture]) is True
    assert pnj.don_deja_recu(principal, tete, None, item_ref_id, item_ref_lieu,
                             [{"inventaire": []}]) is False


def test_don_deja_recu_lit_contenants_et_equipement():
    """Un exemplaire rangé dans un contenant, porté, ou dans le contenant d'un porteur compte."""
    from utils.characters import item_ref_id, item_ref_lieu
    copie = "item:copie"
    dans_besace = {"inventaire": [{"item": "item:besace", "contenu": [{"item": copie}]}]}
    assert pnj.don_deja_recu(dans_besace, copie, None, item_ref_id, item_ref_lieu) is True
    porte = {"inventaire": [], "slots": {"cou": {"item": copie}, "tete": None}}
    assert pnj.don_deja_recu(porte, copie, None, item_ref_id, item_ref_lieu) is True
    assert pnj.don_deja_recu({"inventaire": []}, copie, None, item_ref_id, item_ref_lieu,
                             [dans_besace]) is True


def test_don_effectif_rend_unique_porteurs():
    doc = {"services": {"don": {"item": "item:x", "unique": True, "unique_porteurs": True}}}
    assert pnj.don_effectif(doc, {})["unique_porteurs"] is True
    doc["services"]["don"].pop("unique_porteurs")
    assert pnj.don_effectif(doc, {})["unique_porteurs"] is False


# ---------------------------------------------------------------------------
# Linter — contrôles du délai de réouverture
# ---------------------------------------------------------------------------
# Un délai est de la donnée muette : une faute ne se verrait qu'en jouant la branche.

def _messages(doc, niveau=None):
    return [t["message"] for t in lint_dialogues.analyser_doc(doc)
            if niveau is None or t["niveau"] == niveau]


def test_lint_noeud_attente_valide_est_atteignable():
    # Le nœud d'attente n'est atteint par aucun `next` : sans son ajout aux points d'entrée
    # du BFS, il serait signalé « inatteignable ».
    assert lint_dialogues.analyser_doc(_doc_delai()) == []


def test_lint_noeud_attente_mort():
    msgs = _messages(_doc_delai(attente="disparu"), "erreur")
    assert any("noeud_attente" in m and "disparu" in m for m in msgs)


def test_lint_delai_min_illisible():
    doc = _doc_delai(delai="beaucoup")
    assert any("delai_min" in m for m in _messages(doc, "erreur"))


def test_lint_delai_min_sur_le_noeud_de_depart():
    # Le PNJ se verrouillerait lui-même à chaque ouverture — et le GET n'arme jamais, donc
    # rien en jeu ne rendrait la faute visible.
    doc = _doc_delai()
    doc["dialogue"]["noeuds"]["accueil"]["delai_min"] = 600
    assert any("se verrouillerait" in m for m in _messages(doc, "erreur"))
    doc = _doc_delai()
    doc["dialogue"]["noeuds"]["repos"]["delai_min"] = 600
    assert any("se verrouillerait" in m for m in _messages(doc, "erreur"))


def test_lint_delai_invisible_est_signale():
    # Ni nœud d'attente, ni choix conditionné : le joueur ne verrait qu'un PNJ devenu muet.
    doc = _doc_delai(attente=None)
    assert any("invisible" in m for m in _messages(doc, "avertissement"))
    # Une condition `dialogue_en_attente` quelque part suffit à lever l'avertissement.
    doc["dialogue"]["noeuds"]["accueil"]["choix"][0]["condition"] = {"dialogue_en_attente": False}
    assert not any("invisible" in m for m in _messages(doc, "avertissement"))


# ---------------------------------------------------------------------------
# Linter — récompense de relation portée par un nœud
# ---------------------------------------------------------------------------

def test_lint_relation_valide_est_silencieuse():
    assert lint_dialogues.analyser_doc(_doc_relation()) == []


def test_lint_relation_bloc_fautif():
    assert any("clé inconnue" in m
               for m in _messages(_doc_relation({"delta": 1, "valeur": 3}), "erreur"))
    assert any("delta" in m for m in _messages(_doc_relation({"delta": 0}), "erreur"))
    assert any("delta" in m for m in _messages(_doc_relation({"delta": "bcp"}), "erreur"))
    assert any("lieu" in m
               for m in _messages(_doc_relation({"delta": 1, "lieu": "auxerre"}), "erreur"))
    assert any("unique" in m
               for m in _messages(_doc_relation({"delta": 1, "unique": True}), "erreur"))
    assert any("attendu un objet" in m for m in _messages(_doc_relation("oui"), "erreur"))


def test_lint_relation_reinit_qui_ne_leve_rien():
    # ⚠️ Le contrôle qui compte : une levée morte laisse la récompense fermée POUR TOUJOURS,
    # et le dialogue se déroule pourtant normalement — rien ne le montrerait en jeu.
    assert any("ne se rouvrira JAMAIS" in m
               for m in _messages(_doc_relation(reinit="disparu"), "erreur"))
    assert any("ne lève rien" in m
               for m in _messages(_doc_relation(bloc=None, reinit="merci"), "erreur"))
    assert any("attendu un id de nœud" in m
               for m in _messages(_doc_relation(reinit=42), "erreur"))


def test_lint_relation_reinit_sur_soi_meme_est_legitime():
    # Une récompense volontairement répétable à chaque lecture : pas une faute.
    doc = _doc_relation(reinit=None)
    doc["dialogue"]["noeuds"]["merci"]["relation_reinit"] = "merci"
    assert lint_dialogues.analyser_doc(doc) == []


# ---------------------------------------------------------------------------
# Présence CONDITIONNÉE (`pnj[].conditions`)
# ---------------------------------------------------------------------------
# Le vocabulaire des barrières de lieu (utils/acces.py) appliqué à la PRÉSENCE : Armand ne
# hèle le joueur au seuil de la grotte que tant que la quête des bûcherons court. L'évaluateur
# est INJECTÉ (`condition_fn`) — `utils/pnj.py` n'importe que `random` + `character_stats`.

CONDS = [{"quete_active": {"types": ["escorte"]}}]


def _lieu_conditionne():
    return _lieu([_entree("pnj:armand", proba=1.0, conditions=CONDS)])


def _vrai(_conditions):
    return True


def _faux(_conditions):
    return False


def test_entree_conditionnee_presente_si_la_condition_tient():
    lieu = _lieu_conditionne()
    assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, _vrai) == ["pnj:armand"]


def test_entree_conditionnee_absente_sinon():
    lieu = _lieu_conditionne()
    assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, _faux) == []


def test_entree_conditionnee_FAIL_CLOSED_sans_evaluateur():
    """Un appelant qui oublie `condition_fn` doit voir le PNJ DISPARAÎTRE, pas apparaître
    dans tous les états du monde : la faute silencieusement permissive est la pire des deux."""
    assert pnj.tirer_pnjs_presents(_lieu_conditionne(), lambda: 0.0) == []


def test_entree_SANS_conditions_inchangee_sans_evaluateur():
    """Aucune migration : la donnée existante ne porte pas le champ."""
    assert pnj.tirer_pnjs_presents(_lieu([_entree(proba=1.0)]), lambda: 0.0) == ["pnj:reverend"]


def test_entree_conditionnee_ecartee_A_LA_LECTURE_du_tirage_persiste():
    """⚠️ Le cas qui compte : `pnj_present` est un champ transitoire PERSISTÉ et
    `poser_pnj_present` est un no-op tant qu'on reste dans le lieu. Sans filtre à la lecture,
    le PNJ tiré quand sa condition tenait continuerait de parler après qu'elle a cessé."""
    lieu = _lieu_conditionne()
    character = _character()
    assert pnj.poser_pnj_present(character, lieu, lambda: 0.0, None, _vrai) is True
    assert pnj.entree_pnj_active(character, lieu, None, _vrai)["character"] == "pnj:armand"
    assert pnj.entree_pnj_active(character, lieu, None, _faux) is None


def test_une_entree_conditionnee_ne_retire_qu_elle_meme():
    lieu = _lieu([_entree("pnj:armand", proba=1.0, conditions=CONDS),
                  _entree("pnj:autre", proba=1.0)])
    assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, _faux) == ["pnj:autre"]
    assert pnj.tirer_pnjs_presents(lieu, lambda: 0.0, None, _vrai) == ["pnj:armand", "pnj:autre"]


def test_nom_pnj_du_lieu_ne_nomme_pas_un_pnj_conditionne():
    """Corollaire assumé du fail-closed : nommer le tenancier d'un lieu où l'on n'est PAS se
    fait sans personnage sous la main, donc sans pouvoir évaluer quoi que ce soit."""
    lieu = _lieu([_entree("pnj:armand", proba=1.0, conditions=CONDS)])
    assert pnj.nom_pnj_du_lieu(lieu, lambda _id: {"nom": "Armand"}) is None


def test_linter_signale_une_condition_pnj_fautive():
    """Fail-closed veut dire ici que le PNJ ne se montre JAMAIS — et s'il garde un lieu, ce
    lieu devient inatteignable sans le moindre symptôme."""
    lieu = _lieu([_entree("pnj:armand", conditions=[{"quete_activ": {}}])])
    res = lint_dialogues.analyser([lieu])
    assert res["erreurs"] == 1
    assert "pnj[0].conditions.quete_activ" in res["trouvailles"][0]["message"]


def test_linter_accepte_une_condition_pnj_correcte():
    assert lint_dialogues.analyser([_lieu_conditionne()])["erreurs"] == 0


# ---------------------------------------------------------------------------
# Épreuve d'APPORT (`services.rang.apport`) — contrôle du linter
# ---------------------------------------------------------------------------

def _doc_apport(apport=None, avec_noeud=True, condition=True):
    ok = [{"id": "ok", "label": "Ok", "next": "fin"}]
    remettre = {"id": "remettre", "label": "Voici.", "action": {"service": "rang", "op": "apporter"}}
    if condition:
        remettre["condition"] = {"rang_apport_possible": True}
    noeuds = {
        "accueil": {"texte": "Bonjour.", "choix": [remettre]},
        "accepte": {"texte": "Bien.", "choix": ok},
        "rapporte": {"texte": "Rang {rang}.", "choix": ok},
    }
    declares = {"accepte": "accepte", "rapporte": "rapporte"}
    if avec_noeud:
        noeuds["apporte"] = {"texte": "{objet} : rang {rang}.", "choix": ok}
        declares["apporte"] = "apporte"
    return {"_id": "pnj:eleonore", "type": "pnj",
            "dialogue": {"noeud_depart": "accueil", "noeuds": noeuds},
            "services": {"rang": {
                "apport": apport if apport is not None else {"rang_vise": "C", "items": ["item:vouivre"]},
                "noeuds": declares}}}


def test_lint_apport_valide_est_silencieux():
    assert lint_dialogues.analyser_doc(_doc_apport()) == []


def test_lint_apport_sans_noeud_apporte_avertit():
    assert any("`apporte`" in m for m in _messages(_doc_apport(avec_noeud=False), "avertissement"))


def test_lint_apport_non_conditionne():
    assert any("rang_apport_possible" in m for m in _messages(_doc_apport(condition=False), "erreur"))


def test_lint_apport_spec_illisible():
    assert any("rang_vise" in m
               for m in _messages(_doc_apport({"rang_vise": "F", "items": ["item:x"]}), "erreur"))
    assert any("items" in m for m in _messages(_doc_apport({"rang_vise": "C", "items": []}), "erreur"))
    assert any("items" in m
               for m in _messages(_doc_apport({"rang_vise": "C", "items": ["vouivre"]}), "erreur"))


# ---------------------------------------------------------------------------
# Résumé des présences — la vue inverse de l'éditeur de carte
# ---------------------------------------------------------------------------

def test_resume_presences_ordre_du_lieu_et_seules_cles_publiees():
    """Le résumé part dans `creation_options`, chargé à chaque ouverture du formulaire :
    ni progéniture, ni description, ni écurie."""
    lieu = _lieu([
        {"character": "pnj:a", "nom": "A", "probabilite": 0.3, "conditions": CONDS,
         "progeniture": {"enfants": []}, "description": "d", "montures": ["espece:ane"]},
        {"character": "pnj:b"},
    ])
    assert pnj.resume_presences(lieu) == [
        {"character": "pnj:a", "nom": "A", "probabilite": 0.3, "conditionne": True},
        {"character": "pnj:b", "probabilite": 1.0, "conditionne": False},
    ]


def test_resume_presences_lit_la_probabilite_comme_le_tirage():
    """Illisible ⇒ 1.0, exactement comme `tirer_pnjs_presents` : l'éditeur ne doit pas
    annoncer une chance que le jeu n'applique pas."""
    lieu = _lieu([{"character": "pnj:a", "probabilite": "n'importe"},
                  {"character": "pnj:b", "probabilite": None}])
    assert [r["probabilite"] for r in pnj.resume_presences(lieu)] == [1.0, 1.0]
    assert pnj.tirer_pnjs_presents(lieu, lambda: 0.99) == ["pnj:a", "pnj:b"]


def test_resume_presences_ignore_les_entrees_inexploitables():
    lieu = _lieu([None, "pnj:x", {"nom": "sans character"}, {"character": "pnj:ok"}])
    assert [r["character"] for r in pnj.resume_presences(lieu)] == ["pnj:ok"]
    assert pnj.resume_presences({}) == []
    assert pnj.resume_presences(None) == []


# ---------------------------------------------------------------------------
# Choix qui ne fait que clore (`ferme`) : le client ferme sans requête
# ---------------------------------------------------------------------------

def test_choix_ferme_seulement_sans_action_ni_hook_vers_fin():
    assert pnj.choix_ferme({"id": "a", "label": "x", "next": "fin"})
    assert pnj.choix_ferme({"id": "a", "label": "x"})
    assert not pnj.choix_ferme({"id": "a", "label": "x", "next": "suite"})
    for hook in ({"action": {"service": "escorte", "op": "accepter"}}, {"deplacer": "lieu:x"},
                 {"enigme": "enigme:x"}, {"saisie": True}):
        assert not pnj.choix_ferme(dict({"id": "a", "label": "x", "next": "fin"}, **hook)), hook


def test_noeud_client_marque_les_choix_qui_ferment():
    doc = {"dialogue": {"noeud_depart": "accueil", "noeuds": {"accueil": {"texte": "t", "choix": [
        {"id": "route", "label": "« À l'Enclos. »", "next": "fin"},
        {"id": "suite", "label": "Suite", "next": "accueil"},
        {"id": "ok", "label": "Accepter", "action": {"service": "escorte", "op": "accepter"}},
    ]}}}}
    rendu = pnj.noeud_client(doc, "accueil", {"placeholders": {}})
    assert {c["id"]: c["ferme"] for c in rendu["choix"]} == {"route": True, "suite": False, "ok": False}


# ---------------------------------------------------------------------------
# Départs conditionnels (`dialogue.departs`) — le gardien qui se souvient (Auteur, 11/12/2026)
# ---------------------------------------------------------------------------

def _doc_departs(departs):
    doc = _doc_delai(attente="repos")
    doc["dialogue"]["noeuds"]["retour"] = {"texte": "Encore vous.", "choix": [{"id": "ok", "next": "fin"}]}
    doc["dialogue"]["departs"] = departs
    return doc


def test_departs_premier_dont_la_condition_tient():
    doc = _doc_departs([{"condition": {"acces_vaincu": True}, "noeud": "retour"}])
    assert pnj.noeud_depart_effectif(doc, 0, {"flags": {"acces_vaincu": True}}) == "retour"
    assert pnj.noeud_depart_effectif(doc, 0, {"flags": {"acces_vaincu": False}}) == "accueil"


def test_departs_ignores_sans_contexte_et_cedant_au_delai():
    doc = _doc_departs([{"condition": {"acces_vaincu": True}, "noeud": "retour"}])
    assert pnj.noeud_depart_effectif(doc, 0) == "accueil"
    assert pnj.noeud_depart_effectif(doc, 1800, {"flags": {"acces_vaincu": True}}) == "repos"


def test_departs_sans_condition_ou_vers_un_noeud_mort_sont_sautes():
    ctx = {"flags": {"acces_vaincu": True}}
    assert pnj.noeud_depart_effectif(_doc_departs([{"noeud": "retour"}]), 0, ctx) == "accueil"
    assert pnj.noeud_depart_effectif(
        _doc_departs([{"condition": {"acces_vaincu": True}, "noeud": "disparu"}]), 0, ctx) == "accueil"


def test_lint_departs_valides_sont_atteignables():
    doc = _doc_departs([{"condition": {"acces_vaincu": True}, "noeud": "retour"}])
    assert lint_dialogues.analyser_doc(doc) == []


def test_lint_departs_fautifs():
    msgs = _messages(_doc_departs([{"noeud": "retour"}, {"condition": {"acces_vaincus": True}, "noeud": "retour"},
                                   {"condition": {"acces_vaincu": True}, "noeud": "disparu"}]), "erreur")
    assert any("departs[0]" in m and "condition" in m for m in msgs)
    assert any("departs[1]" in m and "acces_vaincus" in m for m in msgs)
    assert any("departs[2]" in m and "disparu" in m for m in msgs)


# ---------------------------------------------------------------------------
# Tirage d'appoint à la résolution d'une énigme sur place
# ---------------------------------------------------------------------------

_RESOLUE = {"enigme_resolue": {"id": "enigme:arches"}}


def _cave():
    return _lieu([
        _entree("pnj:aelis", 1.0),
        _entree("pnj:puca", 1.0, conditions=[_RESOLUE]),
        _entree("pnj:ou", 1.0, conditions=[{"ou": [{"quete_active": {}}, _RESOLUE]}]),
        _entree("pnj:autre", 1.0, conditions=[{"enigme_resolue": {"id": "enigme:autre"}}]),
        _entree("pnj:rare", 0.3, conditions=[_RESOLUE]),
    ], _id="lieu:cave")


def _cond(resolues):
    """Évaluateur témoin : une clause `enigme_resolue` tient si l'énigme est dans `resolues`,
    un `ou` dès qu'une sous-clause tient, toute autre clause est fausse."""
    def clause(c):
        if "ou" in c:
            return any(clause(s) for s in c["ou"])
        return "enigme_resolue" in c and c["enigme_resolue"]["id"] in resolues
    return lambda conds: all(clause(c) for c in conds)


def test_appoint_tire_les_seuls_pnj_conditionnes_par_l_enigme():
    lieu = _cave()
    perso = {"pnj_present": {"lieu": "lieu:cave", "characters": ["pnj:aelis"]}}
    tirages = iter([0.5, 0.5, 0.5])   # pnj:puca, pnj:ou, pnj:rare (0.5 ≥ 0.3 : manqué)
    ajoutes = pnj.tirage_appoint_enigme(perso, lieu, "enigme:arches", rand_fn=lambda: next(tirages),
                                        condition_fn=_cond({"enigme:arches"}))
    assert ajoutes == ["pnj:puca", "pnj:ou"]
    assert perso["pnj_present"] == {"lieu": "lieu:cave", "characters": ["pnj:aelis", "pnj:puca", "pnj:ou"]}
    assert next(tirages, None) is None   # pnj:autre (autre énigme, condition fausse) jamais tiré


def test_appoint_ne_retire_pas_un_present_ni_un_autre_lieu():
    lieu = _cave()
    perso = {"pnj_present": {"lieu": "lieu:cave", "characters": ["pnj:aelis", "pnj:puca"]}}
    pnj.tirage_appoint_enigme(perso, lieu, "enigme:arches", rand_fn=lambda: 0.0,
                              condition_fn=_cond({"enigme:arches"}))
    assert perso["pnj_present"]["characters"] == ["pnj:aelis", "pnj:puca", "pnj:ou", "pnj:rare"]
    ailleurs = {"pnj_present": {"lieu": "lieu:autre", "characters": []}}
    assert pnj.tirage_appoint_enigme(ailleurs, lieu, "enigme:arches", rand_fn=lambda: 0.0,
                                     condition_fn=_cond({"enigme:arches"})) == []
    assert ailleurs["pnj_present"] == {"lieu": "lieu:autre", "characters": []}

