"""`utils/espece_source.py` — SEUL point de passage item → espèce.

1. `source_espece` d'abord, puis la règle du nom ; la première qui EXISTE en base.
2. Sans base : la règle du nom (comportement historique).
3. Aucune copie de la règle ailleurs dans le code.
"""

import pathlib
import re

from utils.espece_source import espece_source

DOCS = {
	"item:griffon_tete": {"source_espece": "espece:griffon"},
	"espece:griffon": {"_id": "espece:griffon"},
	"item:loup": {},
	"espece:loup": {"_id": "espece:loup"},
	"item:fantome": {"source_espece": "espece:inexistante"},
}


def test_source_espece_puis_nom():
	assert espece_source("item:griffon_tete", DOCS.get) == "espece:griffon"
	assert espece_source("item:loup", DOCS.get) == "espece:loup"
	assert espece_source("item:fantome", DOCS.get) is None
	assert espece_source("item:inconnu", DOCS.get) is None


def test_sans_base_regle_du_nom():
	assert espece_source("item:griffon_tete") == "espece:griffon_tete"
	assert espece_source("espece:loup") is None
	assert espece_source(None) is None


def test_aucune_copie_de_la_regle():
	racine = pathlib.Path(__file__).resolve().parent.parent
	motif = re.compile(r'"espece:"\s*\+\s*\w+\[len\("item:"\)')
	copies = [str(f.relative_to(racine)) for d in ("utils", "routers", "dev")
			  for f in (racine / d).rglob("*.py")
			  if f.name != "espece_source.py" and motif.search(f.read_text(encoding="utf-8"))]
	assert copies == []
