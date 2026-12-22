"""utils/dev_tools.py — la liste blanche des outils de dev/ et ses outils PARAMÉTRÉS (/admin/lieux).

Verrouille la frontière de sécurité de ces écrans : le client n'envoie qu'un id et des valeurs
TYPÉES, jamais un chemin ni un morceau d'argv ; les fichiers relus sont écrits par le serveur ;
et 📥 Importer ne peut pas envoyer le fichier d'un run précédent (import = PUT complet).
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import dev_tools as dt

VILLES = ["lieu:lutecia", "lieu:auxerre"]
OUTILS_LIEUX = ["lieux_magasins_json", "lieux_progeniture", "lieux_audit_economy",
	"lieux_grille_traits"]


def _outil(outil_id):
	return dt._PAR_ID[outil_id]


# ── Catalogue ────────────────────────────────────────────────────────────────

def test_payload_sans_argv_ni_fonction():
	for portee in (None, "lieux"):
		for o in dt.catalogue_payload(portee):
			assert "argv" not in o and "argv_fn" not in o


def test_dev_tools_ne_liste_que_les_outils_sans_parametre():
	ids = {o["id"] for o in dt.catalogue_payload()}
	assert {"audit_economy", "pytest"} <= ids
	assert not ids & set(OUTILS_LIEUX)


def test_page_lieux_liste_ses_outils():
	assert [o["id"] for o in dt.catalogue_payload("lieux")] == OUTILS_LIEUX


def test_forme_des_entrees():
	for o in dt.CATALOGUE:
		if o.get("params"):
			assert callable(o.get("argv_fn")) and o.get("dump_frais"), o["id"]
			assert all(p["type"] in dt._TYPES_PARAM for p in o["params"]), o["id"]
		elif o.get("argv_fn"):
			# Sans paramètre mais avec un dump régénéré au lancement (gen_grimoires).
			assert callable(o["argv_fn"]) and o.get("dump_frais"), o["id"]
		else:
			assert isinstance(o.get("argv"), list), o["id"]


def test_purge_des_branches_simulation_puis_application_confirmee():
	"""Le lanceur n'a pas de stdin : la simulation ne pose pas la question (`--compter`),
	l'application la saute (`--oui`) et c'est la page qui confirme (`danger`)."""
	for prefixe in ("purger_branches", "purger_branches_inutiles"):
		simu, appli = _outil(f"{prefixe}_simulation"), _outil(f"{prefixe}_appliquer")
		assert simu["argv"][-1] == "--compter" and not simu.get("danger")
		assert appli["argv"][-1] == "--oui" and appli.get("danger") is True
		assert ("--inutiles" in simu["argv"]) == ("--inutiles" in appli["argv"]) == prefixe.endswith("inutiles")


def test_chaque_route_du_lanceur_exige_un_admin_du_jeu():
	"""Toute route `/admin/dev-tools*` de main.py vérifie le compte joueur connecté et admin
	(`current_user["admin"] == 1`) — lu dans le source, importer main ouvrirait CouchDB."""
	import ast
	racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	with open(os.path.join(racine, "main.py"), encoding="utf-8") as f:
		source = f.read()
	gardes = ("_require_admin_page(", "_require_admin_api(", 'current_user["admin"] != 1')
	routes = []
	for noeud in ast.walk(ast.parse(source)):
		if not isinstance(noeud, ast.FunctionDef):
			continue
		for deco in noeud.decorator_list:
			if (isinstance(deco, ast.Call) and deco.args
					and isinstance(deco.args[0], ast.Constant)
					and str(deco.args[0].value).startswith("/admin/dev-tools")):
				routes.append(noeud.name)
				corps = ast.get_source_segment(source, noeud)
				assert "Depends(get_current_user)" in corps, noeud.name
				assert any(g in corps for g in gardes), noeud.name
	assert len(routes) >= 5, routes  # page, lancer, sortie, log, arreter


def _scripts_du_catalogue():
	"""(id, chemin relatif) de chaque script lancé par le catalogue — `argv_fn` appelée sur des
	valeurs factices (elle ne fait que bâtir une liste)."""
	from collections import defaultdict
	factice = defaultdict(lambda: "x")
	for o in dt.CATALOGUE:
		argv = o.get("argv") or o["argv_fn"](factice, factice)
		for a in argv:
			if os.path.normpath(str(a)).split(os.sep)[0] == "dev":
				yield o["id"], a


def test_chaque_script_du_catalogue_existe_hors_des_retires():
	racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	vus = list(_scripts_du_catalogue())
	assert vus
	for outil, chemin in vus:
		assert os.path.isfile(os.path.join(racine, chemin)), (outil, chemin)
		assert dt.DOSSIER_RETIRES not in os.path.normpath(chemin).split(os.sep), (outil, chemin)


@pytest.mark.parametrize("script", [
	"retires/gen_lutecia.py", os.path.join("retires", "purge_quetes_acceptees.py"), "../main.py",
])
def test_un_script_retire_ou_hors_de_dev_ne_se_lance_pas(script):
	with pytest.raises(ValueError):
		dt._py(script)
	with pytest.raises(ValueError):
		dt._node(script)


def test_le_dossier_des_retires_existe_et_documente_chaque_script():
	racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	dossier = os.path.join(racine, "dev", dt.DOSSIER_RETIRES)
	with open(os.path.join(dossier, "README.md"), encoding="utf-8") as f:
		lisez_moi = f.read()
	scripts = [n for n in os.listdir(dossier) if n.endswith((".py", ".js"))]
	assert scripts
	for nom in scripts:
		assert f"`{nom}`" in lisez_moi, nom


# ── Validation des paramètres ────────────────────────────────────────────────

@pytest.mark.parametrize("ville", [
	"../etc/passwd", "lieu:Lutecia", "lieu:lutecia;rm -rf", "lieu:", "lutecia", 42, None,
	"lieu:lutecia --dernier", ["lieu:lutecia"],
])
def test_ville_mal_formee_refusee(ville):
	valeurs, refus = dt.valider_params(_outil("lieux_audit_economy"), {"ville": ville}, VILLES)
	assert valeurs is None and refus


def test_ville_bien_formee_mais_inconnue_refusee():
	valeurs, refus = dt.valider_params(_outil("lieux_audit_economy"), {"ville": "lieu:rhemi"}, VILLES)
	assert valeurs is None and "pas une ville connue" in refus


def test_parametre_inconnu_refuse():
	valeurs, refus = dt.valider_params(_outil("lieux_audit_economy"),
									   {"ville": "lieu:lutecia", "argv": ["sh"]}, VILLES)
	assert valeurs is None and "inconnu" in refus


def test_outil_sans_parametre_refuse_des_parametres():
	assert dt.valider_params(_outil("pytest"), None) == ({}, None)
	assert dt.valider_params(_outil("pytest"), {"x": 1})[1]


def test_lieux_dedoublonnes_et_bornes():
	o = _outil("lieux_progeniture")
	assert dt.valider_params(o, {"lieux": ["lieu:a", "lieu:b", "lieu:a"]}) == ({"lieux": ["lieu:a", "lieu:b"]}, None)
	assert dt.valider_params(o, {"lieux": []})[1]
	assert dt.valider_params(o, {"lieux": ["lieu:a", "../x"]})[1]
	assert dt.valider_params(o, {"lieux": "lieu:a"})[1]
	assert dt.valider_params(o, {"lieux": [f"lieu:l{i}" for i in range(dt.LIEUX_MAX + 1)]})[1]


def test_json_doit_etre_un_objet_borne():
	o = _outil("lieux_magasins_json")
	assert dt.valider_params(o, {"ville": "lieu:lutecia", "spec": [1]}, VILLES)[1]
	gros = {"x": "a" * (dt.JSON_OCTETS_MAX + 1)}
	assert dt.valider_params(o, {"ville": "lieu:lutecia", "spec": gros}, VILLES)[1]


def test_argv_est_une_liste_des_seules_valeurs_validees():
	o = _outil("lieux_audit_economy")
	valeurs, _ = dt.valider_params(o, {"ville": "lieu:lutecia"}, VILLES)
	argv = o["argv_fn"](valeurs, {"dump": "jsons/telluris-dump-1.json"})
	assert argv[-4:] == [os.path.join("dev", "audit_economy.py"), "jsons/telluris-dump-1.json",
						 "--ville", "lieu:lutecia"]
	o = _outil("lieux_progeniture")
	valeurs, _ = dt.valider_params(o, {"lieux": ["lieu:a", "lieu:b"]})
	assert o["argv_fn"](valeurs, {"dump": "d.json"})[-4:] == ["--dump", "d.json", "--lieux", "lieu:a,lieu:b"]
	o = _outil("lieux_grille_traits")
	valeurs, _ = dt.valider_params(o, {"ville": "lieu:lutecia", "spec": {}}, VILLES)
	assert o["argv_fn"](valeurs, {"dump": "d.json", "spec": "s.json"})[-6:] == [
		os.path.join("dev", "gen_grille_traits.py"), "lieu:lutecia", "--dump", "d.json",
		"--spec", "s.json"]


def test_spec_ecrite_force_la_ville_affichee():
	o = _outil("lieux_magasins_json")
	valeurs, _ = dt.valider_params(o, {"ville": "lieu:lutecia",
									   "spec": {"cite": "lieu:auxerre", "magasins": []}}, VILLES)
	assert dt.spec_a_ecrire(o, valeurs) == {"cite": "lieu:lutecia", "magasins": []}
	assert dt.spec_a_ecrire(_outil("lieux_audit_economy"), {"ville": "lieu:lutecia"}) is None


def test_est_ville_lit_aussi_la_sous_categorie():
	assert dt.est_ville({"categorie": "", "sous_categorie": "capitale"})   # Lutèce
	assert dt.est_ville({"categorie": "ville"})
	assert not dt.est_ville({"categorie": "pays"})


# ── Lancement ────────────────────────────────────────────────────────────────

def test_lancer_refuse_avant_toute_preparation(monkeypatch):
	monkeypatch.setattr(dt, "_RUN", None)
	appels = []
	run, erreur = dt.lancer("lieux_audit_economy", {"ville": "../x"},
							preparer=lambda o, v: appels.append(1), villes_connues=VILLES)
	assert run is None and erreur[0] == 422 and appels == []
	run, erreur = dt.lancer("lieux_audit_economy", {"ville": "lieu:lutecia"}, villes_connues=VILLES)
	assert run is None and erreur[0] == 500


def test_pas_de_dump_ecrit_si_un_run_tourne(monkeypatch):
	monkeypatch.setattr(dt, "_RUN", {"fini": False, "label": "autre"})
	appels = []
	run, erreur = dt.lancer("lieux_audit_economy", {"ville": "lieu:lutecia"},
							preparer=lambda o, v: appels.append(1), villes_connues=VILLES)
	assert erreur[0] == 409 and appels == []


def test_lancer_prepare_puis_lance_l_argv_construit(monkeypatch):
	monkeypatch.setattr(dt, "_RUN", None)
	vu = {}

	def faux_popen(argv, **kw):
		vu["argv"], vu["shell"] = argv, kw.get("shell")
		raise FileNotFoundError

	monkeypatch.setattr(dt.subprocess, "Popen", faux_popen)
	run, erreur = dt.lancer("lieux_audit_economy", {"ville": "lieu:lutecia"},
							preparer=lambda o, v: {"dump": "jsons/d.json"}, villes_connues=VILLES)
	assert erreur is None and run["code"] == 127
	assert isinstance(vu["argv"], list) and not vu["shell"]
	assert vu["argv"][-3:] == ["jsons/d.json", "--ville", "lieu:lutecia"]
	assert "# dump écrit par le serveur : jsons/d.json" in run["lignes"]


def test_outil_sans_parametre_a_dump_frais(monkeypatch):
	"""gen_grimoires : listé sur /admin/dev-tools (aucun paramètre à saisir) mais relancé sur un
	dump que le serveur écrit — le dump committé réémettrait un grimoire retouché depuis."""
	assert "gen_grimoires" in {o["id"] for o in dt.catalogue_payload()}
	monkeypatch.setattr(dt, "_RUN", None)
	vu = {}

	def faux_popen(argv, **kw):
		vu["argv"] = argv
		raise FileNotFoundError

	monkeypatch.setattr(dt.subprocess, "Popen", faux_popen)
	run, erreur = dt.lancer("gen_grimoires", None, preparer=lambda o, v: {"dump": "jsons/d.json"})
	assert erreur is None and vu["argv"][-3:] == [os.path.join("dev", "gen_grimoires.py"), "--dump", "jsons/d.json"]
	monkeypatch.setattr(dt, "_RUN", None)
	assert dt.lancer("gen_grimoires", {"x": 1}, preparer=lambda o, v: {})[1][0] == 422


def test_villes_images_relancees_sur_dump_frais(monkeypatch):
	"""gen_villes_images : « sans lieu » se juge sur un dump FRAIS — un dump périmé réémettrait
	une ville créée depuis, et l'import écraserait sa grille retouchée."""
	outil = _outil("gen_villes_images")
	assert outil["dump_frais"] and outil["sortie"] == "jsons/villes_images_a_importer.json"
	monkeypatch.setattr(dt, "_RUN", None)
	vu = {}

	def faux_popen(argv, **kw):
		vu["argv"] = argv
		raise FileNotFoundError

	monkeypatch.setattr(dt.subprocess, "Popen", faux_popen)
	run, erreur = dt.lancer("gen_villes_images", None, preparer=lambda o, v: {"dump": "jsons/d.json"})
	assert erreur is None
	assert vu["argv"][-3:] == [os.path.join("dev", "gen_villes_images.py"), "--dump", "jsons/d.json"]


def test_cartes_pays_relancees_sur_dump_frais(monkeypatch):
	"""gen_cartes_pays : même raison que gen_villes_images — un pays créé depuis serait réémis."""
	outil = _outil("gen_cartes_pays")
	assert outil["dump_frais"] and outil["sortie"] == "jsons/cartes_pays_a_importer.json"
	monkeypatch.setattr(dt, "_RUN", None)
	vu = {}

	def faux_popen(argv, **kw):
		vu["argv"] = argv
		raise FileNotFoundError

	monkeypatch.setattr(dt.subprocess, "Popen", faux_popen)
	run, erreur = dt.lancer("gen_cartes_pays", None, preparer=lambda o, v: {"dump": "jsons/d.json"})
	assert erreur is None
	assert vu["argv"][-3:] == [os.path.join("dev", "gen_cartes_pays.py"), "--dump", "jsons/d.json"]


def test_carcasses_relancees_sur_dump_frais(monkeypatch):
	"""gen_carcasses_parties : plus de dump figé — relu sur celui que le serveur vient d'écrire,
	et sa sortie est offerte à 📥 Importer."""
	o = next(x for x in dt.catalogue_payload() if x["id"] == "gen_carcasses_parties")
	assert o["dump_frais"] and o["sortie"] == "jsons/carcasses_parties_a_importer.json"
	monkeypatch.setattr(dt, "_RUN", None)
	vu = {}

	def faux_popen(argv, **kw):
		vu["argv"] = argv
		raise FileNotFoundError

	monkeypatch.setattr(dt.subprocess, "Popen", faux_popen)
	run, erreur = dt.lancer("gen_carcasses_parties", None, preparer=lambda o, v: {"dump": "jsons/d.json"})
	assert erreur is None
	assert vu["argv"][-3:] == [os.path.join("dev", "gen_carcasses_parties.py"), "--dump", "jsons/d.json"]


def test_fabrication_matieres_relancees_sur_dump_frais(monkeypatch):
	"""gen_fabrication_matieres : même contrat que les carcasses — dump écrit par le serveur,
	sortie offerte à 📥 Importer."""
	o = next(x for x in dt.catalogue_payload() if x["id"] == "gen_fabrication_matieres")
	assert o["dump_frais"] and o["sortie"] == "jsons/fabrication_matieres_a_importer.json"
	monkeypatch.setattr(dt, "_RUN", None)
	vu = {}

	def faux_popen(argv, **kw):
		vu["argv"] = argv
		raise FileNotFoundError

	monkeypatch.setattr(dt.subprocess, "Popen", faux_popen)
	run, erreur = dt.lancer("gen_fabrication_matieres", None, preparer=lambda o, v: {"dump": "jsons/d.json"})
	assert erreur is None
	assert vu["argv"][-3:] == [os.path.join("dev", "gen_fabrication_matieres.py"), "--dump", "jsons/d.json"]


# ── 📥 Importer : jamais le fichier d'un autre run ───────────────────────────

def test_sortie_fraiche(monkeypatch):
	o = "lieux_magasins_json"
	monkeypatch.setattr(dt, "_RUN", None)
	assert dt.sortie_fraiche(o)[1][0] == 409
	monkeypatch.setattr(dt, "_RUN", {"outil": o, "fini": True, "code": 1, "debut": 100.0})
	assert dt.sortie_fraiche(o, mtime_fn=lambda p: 150.0)[1][0] == 409          # run en échec
	monkeypatch.setattr(dt, "_RUN", {"outil": o, "fini": True, "code": 0, "debut": 100.0})
	assert dt.sortie_fraiche(o, mtime_fn=lambda p: 50.0)[1][0] == 409           # fichier antérieur
	assert dt.sortie_fraiche(o, mtime_fn=lambda p: 150.0) == ("jsons/magasins_a_importer.json", None)
	assert dt.sortie_fraiche("lieux_audit_economy")[1][0] == 404               # aucune sortie
	monkeypatch.setattr(dt, "_RUN", {"outil": "lieux_progeniture", "fini": True, "code": 0, "debut": 100.0})
	assert dt.sortie_fraiche(o, mtime_fn=lambda p: 150.0)[1][0] == 409          # autre outil
