"""Rattachement d'une connexion OAuth à un compte (`routers.oauth.upsert_user`)."""
import routers.oauth as oauth


def _base(monkeypatch, docs):
	"""Base en mémoire ; `save_doc` refuse d'écraser un doc existant sans `_rev` (comme CouchDB)."""
	revoques = []

	def save(doc):
		if doc["_id"] in docs and doc.get("_rev") != docs[doc["_id"]].get("_rev"):
			return None
		docs[doc["_id"]] = {**doc, "_rev": "x"}
		return doc

	monkeypatch.setattr(oauth, "get_doc", lambda i: dict(docs[i]) if i in docs else None)
	monkeypatch.setattr(oauth, "save_doc", save)
	monkeypatch.setattr(oauth, "revoquer_sessions", revoques.append)
	return revoques


def test_courriel_non_verifie_n_ouvre_pas_le_compte_existant(monkeypatch):
	docs = {"user:v@x.fr": {"_id": "user:v@x.fr", "_rev": "1", "password": "h"}}
	_base(monkeypatch, docs)
	uid = oauth.upsert_user("google", "123", "v@x.fr", False, "Intrus")
	assert uid == "user:google_123"
	assert docs["identity:google:123"]["user_id"] == "user:google_123"
	assert docs["user:v@x.fr"]["password"] == "h"


def test_premier_rattachement_verifie_fait_tomber_le_sceau(monkeypatch):
	docs = {"user:v@x.fr": {"_id": "user:v@x.fr", "_rev": "1", "password": "h"}}
	revoques = _base(monkeypatch, docs)
	assert oauth.upsert_user("google", "123", "v@x.fr", True, "V") == "user:v@x.fr"
	assert "password" not in docs["user:v@x.fr"]
	assert revoques == ["user:v@x.fr"]


def test_rattachement_suivant_garde_le_sceau(monkeypatch):
	docs = {"user:v@x.fr": {"_id": "user:v@x.fr", "_rev": "1", "password": "h",
							"identities": [{"provider": "apple", "sub": "9"}]}}
	revoques = _base(monkeypatch, docs)
	oauth.upsert_user("google", "123", "v@x.fr", True, "V")
	assert docs["user:v@x.fr"]["password"] == "h"
	assert revoques == []
