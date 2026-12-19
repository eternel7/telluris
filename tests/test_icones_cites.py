# tests/test_icones_cites.py — icônes des cités sur la carte d'un pays (utils/icones_cites.py).
from utils import icones_cites as ic

REGLES = {"regions": {"europe": {"nom": "Europe", "lieux": ["lieu:france"]},
					  "afrique_du_nord": {"nom": "Afrique du Nord", "lieux": ["lieu:egypte"]}}}
DOCS = {
	"lieu:france": {"_id": "lieu:france", "categorie": "pays"},
	"lieu:egypte": {"_id": "lieu:egypte", "categorie": "pays"},
	"lieu:lutecia": {"_id": "lieu:lutecia", "label": "Lutècia", "categorie": "ville", "sous_categorie": "capitale",
					 "lieu_parent": "lieu:france"},
	"lieu:orleans": {"_id": "lieu:orleans", "label": "Orléans", "categorie": "ville", "sous_categorie": "ville",
					 "lieu_parent": "lieu:france"},
	"lieu:sans_type": {"_id": "lieu:sans_type", "label": "X", "categorie": "ville", "lieu_parent": "lieu:france"},
	"lieu:foret": {"_id": "lieu:foret", "label": "Forêt", "categorie": "chemin", "lieu_parent": "lieu:france"},
}


def _conn(cid, autre, pos, pays="lieu:france"):
	return {"_id": cid, "nodes": [{"lieu": pays, "pos": pos}, {"lieu": autre, "pos": [1, 1]}]}


def test_ordre_des_fichiers_propre_puis_type_et_region():
	lut = DOCS["lieu:lutecia"]
	assert ic.fichier_icone(lut, "europe", ["cite_icon_lutecia.webp", "cite_capitale_icon_europe.webp"]) == "cite_icon_lutecia.webp"
	assert ic.fichier_icone(lut, "europe", ["cite_capitale_icon_europe.png"]) == "cite_capitale_icon_europe.png"
	assert ic.fichier_icone(lut, "europe", ["cite_ville_icon_europe.webp"]) is None, "le type compte"
	assert ic.fichier_icone(lut, None, ["cite_capitale_icon_europe.webp"]) is None, "sans région : rien de générique"
	assert ic.fichier_icone(lut, "europe", ["cite_icon_lutecia.jpg", "cite_icon_lutecia.webp"]) == "cite_icon_lutecia.webp"
	assert ic.type_cite(DOCS["lieu:sans_type"]) == ic.TYPE_DEFAUT


def test_barycentre_des_points_distincts():
	assert ic.barycentre([[0, 0], [4, 0], [4, 0], [2, 6]]) == (2.0, 2.0)
	assert ic.barycentre([[3, 5]]) == (3.0, 5.0)


def test_icones_au_barycentre_filtre_et_region_du_parent():
	conns = [_conn("link:a", "lieu:lutecia", [10, 10]), _conn("link:b", "lieu:lutecia", [12, 14]),
			 _conn("link:c", "lieu:orleans", [5, 5]), _conn("link:d", "lieu:foret", [7, 7]),
			 _conn("link:e", "lieu:sans_type", [1, 2]), _conn("link:f", "lieu:orleans", [9, 9])]
	fichiers = ["cite_icon_lutecia.webp", "cite_ville_icon_europe.webp"]
	ferme = lambda conn: conn["_id"] == "link:f"
	out = ic.icones_cites(conns, "lieu:france", DOCS.get, ferme, REGLES, fichiers)
	par = {i["lieu"]: i for i in out}
	assert set(par) == {"lieu:lutecia", "lieu:orleans", "lieu:sans_type"}, "chemin écarté"
	assert (par["lieu:lutecia"]["x"], par["lieu:lutecia"]["y"]) == (11.0, 12.0)
	assert par["lieu:lutecia"]["fichier"] == "cite_icon_lutecia.webp" and par["lieu:lutecia"]["type"] == "capitale"
	assert (par["lieu:orleans"]["x"], par["lieu:orleans"]["y"]) == (5.0, 5.0), "connexion cachée hors du barycentre"
	assert par["lieu:orleans"]["fichier"] == "cite_ville_icon_europe.webp", "région lue par le pays parent"
	assert par["lieu:sans_type"]["fichier"] == "cite_ville_icon_europe.webp"
	assert [i["lieu"] for i in out] == sorted(par)
	assert ic.icones_cites(conns, "lieu:france", DOCS.get, lambda c: False, REGLES, []) == [], "aucune image : rien"
