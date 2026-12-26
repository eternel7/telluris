# tests/test_archives.py — les livres des Archives akashiques (utils/archives.py) et leurs cartes (dev/gen_archives_akashiques.py).
import json

import pytest

from dev import gen_archives_akashiques as G
from dev.dumps import dernier_dump
from tests.libelles_liens import libelles_inverses
from tests.vue_generee import VueGeneree
from utils import acces, archives as a

BASE = {d["_id"]: d for d in json.load(open(dernier_dump(), encoding="utf-8"))["docs"]}
LOT = {d["_id"]: d for d in G.generer(BASE)}
DOCS = VueGeneree(BASE, list(LOT.values()))
MONDE = dict(BASE, **LOT)


def perso(quetes=(), **k):
	return {"_id": "character:x", "user_id": "u", "prenom": "Ana", "sex": "F", "inventaire": [], "lieux_visites": [],
			"quetes_terminees": [{"id": q, "titre": "Une affaire", "giver": "lieu:le_bastion_de_l_yonne_comptoir"} for q in quetes], **k}


def faits(c, persos=()):
	return a.Faits(c, lambda conds: acces.clauses_remplies(c, conds, MONDE.get), MONDE.get,
				   lambda: a.autre_personnage(c, list(persos), MONDE.get))


def livres(c, etage=2, n=40, **k):
	return {l["id"]: l for g in a.rayons(etage, n, faits(c, **k)) for l in g}


def ouvrir(c, livre_id, persos=(), etage=2):
	a.noter_lecture(c, livre_id)
	return a.ouvrir(livres(c, etage, persos=persos)[livre_id], faits(c, persos))


def texte(o):
	return " ".join(b["dit"] for b in o["blocs"])


# ── Sources ─────────────────────────────────────────────────────────────────────

def test_toute_adresse_ecrite_a_la_main_mene_quelque_part():
	assert a.fautes() == []


def test_toute_quete_nommee_existe():
	ecrites = json.dumps([d for d in BASE.values() if d.get("type") == "pnj"], ensure_ascii=False)
	for q in a._QUETES_RACONTEES:
		assert q.startswith("quete:apres_le_blanc_") or f'"{q}"' in ecrites, q


def test_le_premier_etage_lit_le_lore_sans_rien_de_l_administration():
	c = perso()
	for l in livres(c, 1).values():
		o = a.ouvrir(l, faits(c))
		corps = "".join(b["html"] for b in o["blocs"])
		assert corps and o["titre"], l["id"]
		assert "/admin" not in corps and "Sources :" not in corps and "proposition" not in corps, l["id"]
		assert "<script" not in corps and "non tranché" not in corps and "joueur" not in corps.lower(), l["id"]


def test_les_renvois_menent_a_un_autre_livre_ouvrable():
	import re
	c = perso()
	ids = set(livres(c, 1))
	vus = 0
	for l in livres(c, 1).values():
		for cible in re.findall(r'href="([^"]+)"', "".join(b["html"] for b in a.ouvrir(l, faits(c))["blocs"])):
			assert cible.startswith("#livre:") and cible[7:] in ids and cible[7:] != l["id"], (l["id"], cible)
			vus += 1
	assert vus


def test_l_encadre_de_mu_attend_echidna():
	mu = "06#mu-la-cite-sous-la-mer"
	assert "sacrifié un continent" not in texte(ouvrir(perso(), mu, etage=1))
	assert "sacrifié un continent" in texte(ouvrir(perso([a.QUETE_ECHIDNA]), mu, etage=1))


def test_un_brouillon_se_range_juste_apres_ce_qu_il_contredit():
	ordre = [l["id"] for l in a.corpus()["etage1"]]
	for titre, voisin in a.BROUILLONS.items():
		i = ordre.index("b:" + titre)
		while ordre[i].startswith("b:"):
			i -= 1
		assert ordre[i] == voisin


def test_la_remarque_d_un_brouillon_suit_ce_qui_a_ete_vecu():
	b = "b:Mu, noyée par le Déluge"
	assert ouvrir(perso(), b, etage=1)["apres"] == []
	vu = ouvrir(perso(lieux_visites=["lieu:mu"]), b, etage=1)["apres"]
	fort = ouvrir(perso([a.QUETE_ECHIDNA], lieux_visites=["lieu:mu"]), b, etage=1)["apres"]
	assert len(vu) == len(fort) == 1 and vu != fort


def test_une_page_du_monde_lue_il_reflechit_parfois():
	c = perso()
	dites = {l["titre"]: [x["dit"] for x in a.ouvrir(l, faits(c))["apres"]] for l in livres(c, 1).values()}
	seules = {t[len(a.TITRE_REFLEXION):] for t in a.corpus()["source"] if t.startswith(a.TITRE_REFLEXION)}
	assert {t for t in seules if dites[t]} == seules - set(a.REFLEXIONS_VECUES), "ce qu'il n'a pas vécu, il se tait"
	paroles = [x for d in dites.values() for x in d]
	assert len(paroles) == len(set(paroles)) and len(seules) < len(dites), "certaines pages se referment en silence"
	assert all(len(d) <= 1 for t, d in dites.items() if t in seules)


def test_une_reflexion_vecue_attend_de_l_etre():
	loups = "09#les-loups-garous-de-france"
	assert ouvrir(perso(), loups, etage=1)["apres"] == []
	assert "Jacotte" in ouvrir(perso(["quete:la_bete_de_dun_les_places"]), loups, etage=1)["apres"][0]["dit"]


def test_ses_livres_ne_se_referment_plus_en_silence():
	quetes = [a.BUCHERONS, a.CONVOI, a.LAVOIR, a.CAISSE, a.QUETE_ECHIDNA, a.SCELLEE, a.GRAVEE, a.PASQUINO["rompre"], *a.AFFAIRES]
	c = perso(quetes, passages={a.COQ: 9, a.AUBERGE_MILO: 2}, intro={"raison": "exil"}, lieux_visites=[a.traces_vecues.PUITS],
			  dialogues_vus={p: list(n) for p, n in a.traces_vecues.SCENES.items()})
	muets = [i for i, l in livres(c).items() if not l.get("sec") and i != a.AELIS and not ouvrir(c, i)["apres"]]
	assert muets == []


def test_chercher_tard_change_ce_qu_il_en_dit():
	tot, tard = perso([a.LAVOIR]), perso()
	tard["quetes_terminees"] = [{"id": a.LAVOIR, "retard": True}]
	dits = [ouvrir(c, "p:Églantine — Le trou du rempart")["apres"][0]["dit"] for c in (tot, tard)]
	assert dits[0] != dits[1] and "détour" in dits[1]


def test_les_livres_se_repartissent_tous():
	for n in (1, 7, 40):
		paquets = a.repartir(list(range(98)), n)
		assert len(paquets) == n and [x for p in paquets for x in p] == list(range(98))
		assert max(map(len, paquets)) - min(map(len, paquets)) <= 1


# ── Deuxième étage ──────────────────────────────────────────────────────────────

def test_un_personnage_neuf_n_a_que_son_depart_et_les_autres_vies():
	ids = list(livres(perso(intro={"raison": "exil"})))
	assert ids[0] == "p:Le départ" and ids[-1] == a.DERNIER and len(ids) == 5
	assert "p:Tu n'avais jamais imaginé… (la sentence)" not in ids


def test_le_depart_sans_raison_n_a_pas_de_marque():
	avec, sans = (texte(ouvrir(perso(**k), "p:Le départ")) for k in ({"intro": {"raison": "exil"}}, {}))
	assert avec != sans


FINS = {
	"p:Pasquino — La page criée": (a.PASQUINO["denoncer"], ["p:Pasquino — La page déchirée", "p:Pasquino — L'assiette"]),
	"p:L'issue — La main de Michel": (a.REFUSEE, ["p:L'issue — La marche du trône", "p:L'issue — Pas sans savoir"]),
	"p:La baguette — Une ligne": (a.GRAVEE, ["p:La baguette — Le bois lisse"]),
}


@pytest.mark.parametrize("vecue", FINS)
def test_une_seule_fin_a_l_encre(vecue):
	quete, seches = FINS[vecue]
	assert not {vecue, *seches} & set(livres(perso()))
	c = perso([quete])
	tous = livres(c)
	assert not tous[vecue].get("sec") and ouvrir(c, vecue)["blocs"]
	repliques = []
	for s in seches:
		r = a.refuser(c, tous[s])
		assert r["blocs"] == [] and a.refuser(c, tous[s]) == r, "un livre sec redit la même chose"
		repliques.append(r["apres"][0]["dit"])
	assert len(set(repliques)) == len(repliques)


def test_milo_ne_se_lit_qu_apres_le_convoi():
	assert not [i for i in livres(perso([a.BUCHERONS])) if i.startswith("p:Milo")]
	c = perso([a.BUCHERONS, a.CONVOI], passages={a.AUBERGE_MILO: 1})
	assert [i for i in livres(c) if i.startswith("p:Milo")] == [
		"p:Milo — La colline", "p:Milo — Notre carte", "p:Milo — La sacoche", "p:Milo — Le convoi"]


def test_une_scene_sans_trace_se_lit_et_il_ne_s_en_souvient_pas():
	c = perso([a.CONVOI], passages={a.AUBERGE_MILO: 1})
	assert [x["dit"] for x in ouvrir(c, "p:Milo — La colline")["apres"]] == [a.SOUVENIR_ABSENT]
	c["dialogues_vus"] = {"pnj:milo_cartographe": ["s1_01"]}
	assert "tabourets" in ouvrir(c, "p:Milo — La colline")["apres"][0]["dit"]


@pytest.mark.parametrize("n,traits", [(8, "Un, deux, trois, quatre"), (12, "Un, deux, trois, quatre")])
def test_les_traits_d_elise_plafonnent(n, traits):
	c = perso(passages={a.COQ: n})
	assert traits in texte(ouvrir(c, "p:Élise — Le plancher"))
	assert "p:Élise — Le plancher" not in livres(perso(passages={a.COQ: a.ELISE_PARTIE - 1}))


def test_aelis_deux_refus_puis_rien_puis_une_phrase_au_passage_suivant():
	c = perso([a.BUCHERONS])
	lieu = {"archives": {"etage": 2, "travees": G.travees_de_lui()}}
	i = next(i for i, g in enumerate(a.rayons(2, 40, faits(c))) if any(l["id"] == a.AELIS for l in g))
	case = dict(zip("xy", lieu["archives"]["travees"][i][0]))
	ailleurs = {"x": 1, "y": 6}
	c["position"] = case
	boutons = lambda: [l["id"] for l in a.vue_travee(lieu, case, faits(c))["livres"]]
	dites = []
	for _ in range(2):
		assert boutons() == [a.AELIS]
		dites.append(a.refuser(c, livres(c)[a.AELIS])["apres"][0]["dit"])
	assert dites == list(a.REFUS_AELIS[:2]) and boutons() == []
	assert a.trouver(2, 40, a.AELIS, faits(c), i) is None
	assert a._remarque_aelis(c, lieu, case, faits(c)) is None, "il faut repasser"
	assert a._remarque_aelis(c, lieu, ailleurs, faits(c)) == a.REFUS_AELIS[2]
	assert a._remarque_aelis(c, lieu, ailleurs, faits(c)) is None, "une seule fois"
	source = a.SOURCE.read_text(encoding="utf-8")
	assert all(r in source for r in a.REFUS_AELIS)


def test_les_contrats_se_plafonnent_et_ne_repetent_pas_une_affaire_racontee():
	c = perso([a.BUCHERONS, *(f"quete:t{i}" for i in range(30)), "quete:apres_le_blanc_garder"])
	contrats = [i for i in livres(c) if i.startswith("q:")]
	assert contrats == [f"q:quete:t{i}" for i in range(a.CONTRATS_MAX)]
	assert texte(ouvrir(c, contrats[0])) == texte(ouvrir(c, contrats[0])), "toujours la même page"


def test_un_contrat_echappe_son_titre():
	c = perso()
	c["quetes_terminees"] = [{"id": "quete:t", "titre": "<img src=x>", "giver": "lieu:le_bastion_de_l_yonne_comptoir"}]
	assert "<img" not in "".join(b["html"] for b in ouvrir(c, "q:quete:t")["blocs"])


@pytest.mark.parametrize("label,attendu", [("Le Bastion", "au Bastion"), ("Les Halles", "aux Halles"),
										   ("L'Enclos", "à l'Enclos"), ("La Halle", "à la Halle"), ("Rome", "à Rome")])
def test_a_se_contracte(label, attendu):
	assert a._a_lieu(label) == attendu


def test_l_autre_personnage_est_le_plus_longtemps_laisse_du_meme_compte():
	c = perso()
	p = lambda i, **k: {"_id": f"character:{i}", "user_id": "u", "prenom": i, "lieu": "lieu:auxerre", **k}
	persos = [c, p("recent", dernier_jeu=9), p("ancien", dernier_jeu=2), p("sans_date"), p("essai", dernier_jeu=1, test=True),
			  dict(p("autrui", dernier_jeu=0), user_id="v"), p("nulle_part", dernier_jeu=1, lieu="lieu:absent")]
	assert a.autre_personnage(c, persos, MONDE.get)["prenom"] == "ancien"
	assert a.autre_personnage(c, [c, persos[5]], MONDE.get) is None
	assert "ancien" in texte(ouvrir(c, a.AUTRE, persos=persos)) + ouvrir(c, a.AUTRE, persos=persos)["titre"]


def test_aucun_trou_ne_reste_dans_un_livre():
	quetes = [a.BUCHERONS, a.CONVOI, a.LAVOIR, a.CAISSE, a.QUETE_ECHIDNA, a.REFUSEE, a.GRAVEE, a.PASQUINO["rompre"],
			  *a.AFFAIRES, "quete:t1", "quete:t2", "quete:t3"]
	autre = {"_id": "character:z", "user_id": "u", "prenom": "Zoé", "lieu": "lieu:auxerre"}
	c = perso(quetes, passages={a.COQ: 9, a.AUBERGE_MILO: 2}, lieux_visites=[a.traces_vecues.PUITS], intro={"raison": "secret"})
	for etage in (2, 3):
		for _ in range(2):  # un livre lu peut en faire paraître un autre
			for i, l in livres(c, etage, persos=[autre]).items():
				o = a.refuser(c, l) or ouvrir(c, i, etage=etage, persos=[autre])
				corps = "".join(b["html"] for b in o["blocs"] + o["apres"])
				assert "{" not in corps and "}" not in corps and "*[" not in corps, (i, corps)


def test_un_seul_livre_sous_le_bras():
	c = perso([a.CONVOI], passages={a.AUBERGE_MILO: 1})
	l = livres(c)
	assert a.emporter(c, l["p:Milo — Le convoi"]) and a.emporter(c, l["p:Le départ"])
	assert c["archives"]["emporte"] == "p:Le départ"
	a.emporter(c, l["p:Le départ"])
	assert "emporte" not in c["archives"]
	assert not a.emporter(c, l[a.DERNIER])


# ── Les cartes ──────────────────────────────────────────────────────────────────

def test_chaque_travee_se_rejoint_a_pied_et_chaque_livre_a_sa_place():
	for lid in (G.MONDE, G.LUI, G.BLANC):
		doc = MONDE[lid]
		cells = (MONDE[doc["modele"]] if doc.get("modele") else doc)["cells"]
		vues, file = {tuple(G.ENTREE_1)}, [tuple(G.ENTREE_1)]
		while file:
			x, y = file.pop()
			for dx in (-1, 0, 1):
				for dy in (-1, 0, 1):
					c = (x + dx, y + dy)
					if c not in vues and cells[c[1]][c[0]] == 1:
						vues.add(c)
						file.append(c)
		cases = [tuple(c) for t in doc["archives"]["travees"] for c in t]
		assert len(cases) == len(set(cases)) and set(cases) <= vues, lid
		assert tuple(G.ENTREE_1) not in cases and tuple(G.ESCALIER_1) not in cases
	un = a.rayons(1, len(MONDE[G.MONDE]["archives"]["travees"]), faits(perso()))
	assert all(1 <= len(t) <= a.LIVRES_PAR_TRAVEE for t in un)


def test_les_deux_premiers_etages_sont_la_meme_carte():
	assert MONDE[G.LUI]["modele"] == G.MONDE and MONDE[G.LUI]["image"] == MONDE[G.MONDE]["image"]


def test_la_cime_demande_le_rang_le_puits_et_la_baguette():
	conds = MONDE[G.CIME]["acces"]["conditions"]
	c = perso([a.VIERGE], lieux_visites=["lieu:puits_d_urd"], rangs_guilde={"lieu:rome": "S+"})
	assert acces.clauses_remplies(c, conds, MONDE.get)
	for manque in ({"quetes_terminees": []}, {"lieux_visites": []}, {"rangs_guilde": {"lieu:rome": "S"}}):
		assert not acces.clauses_remplies({**c, **manque}, conds, MONDE.get), manque


def test_un_mur_ferme_le_blanc_apres_l_echange():
	conds = MONDE[G.BLANC]["acces"]["conditions"]
	assert acces.clauses_remplies(perso(), conds, MONDE.get)
	for fin in a.FINS:
		assert not acces.clauses_remplies(perso([a.quete_de_fin(fin)]), conds, MONDE.get)


def test_liaisons_a_l_endroit_et_jamais_des_portails():
	liens = [d for d in G.documents(BASE) if d["type"] == "connection"]
	assert libelles_inverses(liens, MONDE) == [] and {l["metadata"]["type"] for l in liens} == {"chemin"}
	assert G.controler(G.documents(BASE), BASE) == []


def test_rejouer_le_generateur_sur_son_propre_lot_ne_rend_rien():
	assert G.generer(MONDE) == []
	retouche = dict(MONDE, **{G.CIME: dict(MONDE[G.CIME], image="autre.webp", texte="Autre.")})
	assert G.generer(retouche) == [], "une retouche faite en base survit"
