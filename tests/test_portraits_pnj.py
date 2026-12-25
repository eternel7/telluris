# tests/test_portraits_pnj.py
# Multiportrait d'un PNJ (utils/portraits_pnj.py) : liste explicite filtrée sur le disque, tirage par passage
# gardé (refresh stable, nouveau passage = nouveau tirage), repli sur `portrait` sans liste utile.

from utils import portraits_pnj as P

DOC = {"_id": "pnj:x", "portrait": "a01.webp", "portraits": ["a01.webp", "a02.webp", "a01.webp", "absent.webp"]}
EXISTE = {"a01.webp", "a02.webp"}.__contains__


def _perso(passage=1):
	return {"passages": {"lieu:l": passage}}


def test_variantes_servables_sans_doublon_dans_l_ordre():
	assert P.variantes(DOC, EXISTE) == ["a01.webp", "a02.webp"]


def test_sans_liste_ou_une_seule_variante_portrait_du_doc_et_aucun_tirage():
	for doc in ({"_id": "pnj:x", "portrait": "a01.webp"},
				{"_id": "pnj:x", "portrait": "a01.webp", "portraits": ["a02.webp", "absent.webp"]}):
		c = _perso()
		assert P.tirer(c, doc, "lieu:l", EXISTE) is False
		assert "portraits_tires" not in c
		assert P.portrait_effectif(c, doc, "lieu:l", EXISTE) == "a01.webp"


def test_tirage_garde_pendant_le_passage():
	c = _perso()
	assert P.tirer(c, DOC, "lieu:l", EXISTE, choix_fn=lambda l: l[-1]) is True
	assert P.portrait_effectif(c, DOC, "lieu:l", EXISTE) == "a02.webp"
	# Rafraîchissement : rien ne change, rien à sauver.
	assert P.tirer(c, DOC, "lieu:l", EXISTE, choix_fn=lambda l: l[0]) is False
	assert P.portrait_effectif(c, DOC, "lieu:l", EXISTE) == "a02.webp"


def test_nouveau_passage_retire():
	c = _perso(1)
	P.tirer(c, DOC, "lieu:l", EXISTE, choix_fn=lambda l: l[-1])
	c["passages"]["lieu:l"] = 2
	assert P.portrait_effectif(c, DOC, "lieu:l", EXISTE) == "a01.webp"   # tirage périmé : repli
	assert P.tirer(c, DOC, "lieu:l", EXISTE, choix_fn=lambda l: l[0]) is True
	assert c["portraits_tires"]["pnj:x"] == {"lieu": "lieu:l", "passage": 2, "portrait": "a01.webp"}


def test_portrait_tire_disparu_du_disque_repli():
	c = _perso()
	P.tirer(c, DOC, "lieu:l", EXISTE, choix_fn=lambda l: l[-1])
	assert P.portrait_effectif(c, DOC, "lieu:l", {"a01.webp", "a03.webp"}.__contains__) == "a01.webp"


def test_portrait_de_dialogue_tirage_ou_identite_du_lieu():
	c = _perso()
	P.tirer(c, DOC, "lieu:l", EXISTE, choix_fn=lambda l: l[-1])
	assert P.portrait_dialogue(c, DOC, "lieu:l", None, EXISTE) == "a02.webp"
	assert P.portrait_dialogue(c, DOC, "lieu:l", "a01.webp", EXISTE) == "a02.webp"
	# Un portrait propre au lieu, hors de la liste, prime.
	assert P.portrait_dialogue(c, DOC, "lieu:l", "tenancier.webp", EXISTE) == "tenancier.webp"
	# Sans liste : l'entrée prime, sinon le doc.
	assert P.portrait_dialogue(c, {"_id": "pnj:y", "portrait": "b.webp"}, "lieu:l", None, EXISTE) == "b.webp"
	assert P.portrait_dialogue(c, {"_id": "pnj:y", "portrait": "b.webp"}, "lieu:l", "c.webp", EXISTE) == "c.webp"
