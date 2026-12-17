# tests/test_routes.py
# Routes HTTP — lecture STATIQUE (ast) de main.py, routers/ et utils/ : rien n'est importé, aucune base.
#
#   1. Une fonction qui reçoit une dépendance FastAPI (`Depends(...)`) porte un décorateur de route,
#      sauf si elle est elle-même une dépendance (`Depends(f)` ailleurs). Bug du 17/12 : le
#      décorateur de `banc_jouer` perdu → POST /api/banc/jouer en 404.
#   2. Aucune route (verbe + chemin) déclarée deux fois : FastAPI garde la première en silence.
#   3. Toute URL `/api/…` ou `/admin/…` écrite dans le JS client (templates/*.html,
#      templates/scripts/*.js) est le début, segment par segment, d'une route déclarée (`${…}` et
#      `{param}` = un segment quelconque) : une URL concaténée au client n'est vue qu'en préfixe.
#      Le verbe HTTP n'est pas contrôlé (illisible statiquement côté client).

import ast
import pathlib
import re

RACINE = pathlib.Path(__file__).resolve().parent.parent
VERBES = {"get", "post", "put", "delete", "patch", "head", "options", "api_route", "websocket"}

# URL appelées par du code client MORT, sans route : à retirer d'ici si le code client disparaît.
URLS_SANS_ROUTE = {
	"/api/map-data/X",   # battle_map.js : `loadMapData` jamais appelé (route seulement dans dev/test.py)
}


def _source(path: pathlib.Path) -> str:
	return path.read_text(encoding="utf-8")


def _routes_et_orphelines(source: str, nom: str = "?") -> tuple[dict, list]:
	"""({routeur: [(verbe, chemin)]}, [fonctions à `Depends` sans décorateur de route])."""
	arbre = ast.parse(source)
	dependances = {n.args[0].id for n in ast.walk(arbre)
				   if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Depends"
				   and n.args and isinstance(n.args[0], ast.Name)}
	routes, orphelines = {}, []
	for f in arbre.body:
		if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
			continue
		decos = [d for d in f.decorator_list
				 if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
				 and d.func.attr in VERBES and isinstance(d.func.value, ast.Name)]
		for d in decos:
			chemin = d.args[0].value if d.args and isinstance(d.args[0], ast.Constant) else None
			routes.setdefault(d.func.value.id, []).append((d.func.attr, chemin))
		if decos or f.name in dependances:
			continue
		if any(isinstance(x, ast.Call) and getattr(x.func, "id", "") == "Depends" for x in ast.walk(f.args)):
			orphelines.append(f"{nom}:{f.lineno} {f.name}")
	return routes, orphelines


def _modules_serveur() -> list:
	return sorted((RACINE / "routers").glob("*.py")) + sorted((RACINE / "utils").glob("*.py")) + [RACINE / "main.py"]


def _table_des_routes() -> list:
	"""[(verbe, chemin complet)] : routes de `app` + routeurs inclus dans main.py avec leur préfixe."""
	arbre = ast.parse(_source(RACINE / "main.py"))
	imports = {}
	for n in arbre.body:
		if isinstance(n, ast.ImportFrom) and n.module:
			for a in n.names:
				imports[a.asname or a.name] = (n.module, a.name)
	table = list(_routes_et_orphelines(_source(RACINE / "main.py"))[0].get("app", []))
	for n in ast.walk(arbre):
		if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "include_router":
			module, nom = imports[n.args[0].id]
			prefixe = next((k.value.value for k in n.keywords if k.arg == "prefix"), "")
			fichier = RACINE / (module.replace(".", "/") + ".py")
			table += [(v, prefixe + c) for v, c in _routes_et_orphelines(_source(fichier))[0].get(nom, []) if c]
	return table


def _segments(chemin: str) -> list:
	return re.sub(r"\{[^}]*\}", "X", chemin).strip("/").split("/")


def _url_servie(url: str, chemins: list) -> bool:
	"""`url` (segments variables = X) est-elle, segment par segment, le début d'un des `chemins` ?
	Exacte, ouverte (concaténée au client) ou base (`const API = '/api/zones-admin'`) : même règle."""
	u = url.strip("/").split("/")
	for chemin in chemins:
		r = _segments(chemin)
		if len(r) >= len(u) and all(a == "X" or b == "X" or a == b for a, b in zip(u, r)):
			return True
	return False


_URL = re.compile(r"""['"`](/?(?:api|admin)/[^'"`?#\s]*)""")


def _urls_client() -> dict:
	"""{url normalisée: {fichiers}} des littéraux `/api/…` et `/admin/…` du JS client."""
	urls = {}
	fichiers = sorted((RACINE / "templates").glob("*.html")) + sorted((RACINE / "templates" / "scripts").glob("*.js"))
	for f in fichiers:
		for m in _URL.finditer(_source(f)):
			url = "/" + re.sub(r"\$\{[^}]*\}", "X", m.group(1)).lstrip("/")
			urls.setdefault(url, set()).add(f.name)
	return urls


# ── 1. Fonctions à dépendance sans route ─────────────────────────────────────────

def test_toute_fonction_a_dependance_porte_sa_route():
	orphelines = []
	for p in _modules_serveur():
		orphelines += _routes_et_orphelines(_source(p), p.relative_to(RACINE).as_posix())[1]
	assert orphelines == [], f"Décorateur de route manquant : {orphelines}"


def test_le_detecteur_voit_un_decorateur_perdu():
	"""Le contrôle n'est pas vide : la forme exacte du bug du 17/12 est repérée."""
	source = (
		"@r.post('/api/a')\n"
		"def a(u=Depends(get_current_user)): pass\n"
		"def perdue(u=Depends(get_current_user), body: dict = Body(...)): pass\n"
		"def dep(u=Depends(get_current_user)): pass\n"
		"@r.get('/api/b')\n"
		"def b(x=Depends(dep)): pass\n"
		"def helper(current_user: dict = Body(...)): pass\n"   # helper appelé en direct (utils/characters.py)
	)
	routes, orphelines = _routes_et_orphelines(source, "x.py")
	assert [o.split()[-1] for o in orphelines] == ["perdue"]
	assert routes == {"r": [("post", "/api/a"), ("get", "/api/b")]}


# ── 2. Doublons ──────────────────────────────────────────────────────────────────

def test_aucune_route_declaree_deux_fois():
	table = _table_des_routes()
	assert ("post", "/api/banc/jouer") in table          # non-régression du 17/12
	doublons = sorted({r for r in table if table.count(r) > 1})
	assert doublons == []


# ── 3. URL du client ↔ routes ────────────────────────────────────────────────────

def test_toute_url_du_client_a_sa_route():
	chemins = [c for _, c in _table_des_routes()]
	urls = _urls_client()
	assert len(urls) > len(URLS_SANS_ROUTE)              # le relevé n'est pas vide
	sans_route = {u: sorted(f) for u, f in urls.items() if not _url_servie(u, chemins)}
	assert set(sans_route) == URLS_SANS_ROUTE, f"URL sans route : {sans_route}"


def test_correspondance_des_urls():
	chemins = ["/api/banc/jouer", "/api/lieu/{lieu_id}/zones", "/admin/sorts/data", "/api/zones-admin/regions"]
	assert _url_servie("/api/banc/jouer", chemins)
	assert not _url_servie("/api/banc/jouez", chemins)
	assert _url_servie("/api/lieu/X/zones", chemins)
	assert _url_servie("/admin/X/data", chemins)
	assert _url_servie("/api/lieu/", chemins)            # ouverte : préfixe
	assert _url_servie("/api/zones-admin", chemins)      # base d'URL
	assert not _url_servie("/api/inconnu/X", chemins)
	assert not _url_servie("/api/banc/jouer/en/trop", chemins)
