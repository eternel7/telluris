"""Mise à jour du code et redémarrage de FastAPI depuis `/admin` (carte « 🖥 Serveur »).

POURQUOI ICI : même partage que `utils/dev_tools.py` — `main.py` ne garde que des endpoints
minces ; l'exécuteur (`run_fn`) et l'`exec` sont injectés, donc tout se teste sans git réel.

⚠️ **AUCUNE PERTE DE MODIFICATION LOCALE, PAR CONSTRUCTION.** La mise à jour est un
`git merge --ff-only` sur l'amont de la branche courante : jamais de commit de fusion, jamais
de `reset`, de `checkout --`, de `clean` ni de `stash pop`. Avant de fusionner :
  1. instantané de sécurité des modifs SUIVIES (`stash create` + `stash store`) — il ne touche
     PAS l'arbre de travail : c'est une copie récupérable (`git stash list`), rien de plus ;
  2. pré-contrôle : un fichier que l'amont modifie ET qui est modifié / non suivi localement
     → refus AVANT toute écriture, avec la liste. (git refuserait de toute façon d'écraser
     une modif locale ; le pré-contrôle rend le refus lisible.) Seule exception : un fichier
     local IDENTIQUE à sa version amont (poussé par « Commit + push ») est remis à HEAD
     (`checkout HEAD --` / `clean` du seul chemin) puis réécrit à l'identique par le merge.
Menu ⋮ : « Revenir à un commit » est un `reset --keep` (refus git si une modif locale porte
sur un fichier qui change), permis seulement quand HEAD est contenu dans l'amont ;
« Commit + push » ne touche ni l'arbre, ni l'index, ni la branche courante.

⚠️ **JAMAIS RIEN DU CLIENT DANS L'ARGV.** Les commandes sont écrites ici, en LISTE, sans shell.

⚠️ **PROPRIÉTAIRE DU DÉPÔT.** Le conteneur tourne en root alors que le dépôt monté appartient
à l'utilisateur de l'hôte : git y refuserait de travailler (« dubious ownership ») et, pire,
écrirait dans `.git` des objets possédés par root qui casseraient ensuite le git de l'hôte.
D'où git lancé SOUS L'IDENTITÉ du propriétaire de `.git/HEAD` (`_identite`) — pas de la racine :
sur un partage réseau (NAS), le dossier a pu être créé par un autre compte que celui qui fait
tourner git sur l'hôte, et `fetch` échouait alors sur `.git/FETCH_HEAD: Permission denied`.

⚠️ **REDÉMARRAGE = RE-EXEC DU PROCESS** (`os.execv` sur `sys.argv`) : uvicorn repart dans le
même conteneur, avec l'image déjà construite. Une NOUVELLE dépendance pip
exige donc toujours de reconstruire l'image (`docker compose up -d --build`). Suppose un uvicorn à process unique, sans
`--reload` ni `--workers` (le compose actuel).
"""

import os
import subprocess
import sys
import tempfile
import threading
import time

# Racine du dépôt (ce fichier est dans utils/) — même définition que `dev_tools.RACINE`.
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Horodatage du process : change à chaque redémarrage — le client sonde jusqu'à le voir bouger.
DEMARRE_A = time.time()

# Commits en retard listés au plus (l'état doit rester lisible sur un téléphone).
COMMITS_MAX = 30
# Fichiers modifiés par une mise à jour renvoyés au plus.
FICHIERS_MAX = 200
# Dossiers Python compilés avant un redémarrage (une erreur de syntaxe y tuerait l'app).
SOURCES_PY = ("main.py", "routers", "utils", "db", "models")

# Identité des commits d'instantané : `stash create` fabrique un commit, et le conteneur n'a
# ni `user.name` ni `user.email` configurés.
_IDENTITE_STASH = ("-c", "user.name=Telluris admin", "-c", "user.email=admin@telluris.invalid")

_VERROU = threading.Lock()

# Mise à jour LONGUE (menu ⋮) : plancher du délai accordé à CHAQUE commande git, en secondes. La
# mise à jour ordinaire coupe la fusion à 60 s — trop court pour un millier d'images sur un NAS.
DELAI_LONG_S = 1800
_ETAPES = {"fetch": "téléchargement", "merge": "écriture des fichiers"}
# État de la dernière mise à jour longue — de PROCESS : perdu au redémarrage.
_LONGUE = {"en_cours": False}
_VERROU_LONGUE = threading.Lock()


class GitAbsent(RuntimeError):
	"""L'exécutable git n'est pas installé dans le conteneur."""


def _identite(racine=None):
	"""(uid, gid) sous lesquels lancer git : quand on est root, le propriétaire de ce qu'écrit
	le git de l'hôte — `.git/HEAD`, à défaut `.git`, à défaut la racine — s'il n'est pas root ;
	sinon None (on reste soi-même)."""
	if not hasattr(os, "geteuid") or os.geteuid() != 0:
		return None
	racine = racine or RACINE
	for chemin in (os.path.join(racine, ".git", "HEAD"), os.path.join(racine, ".git"), racine):
		try:
			st = os.stat(chemin)
			break
		except OSError:
			continue
	else:
		return None
	if st.st_uid == 0:
		return None
	return st.st_uid, st.st_gid


def diagnostic_droits(racine=None) -> str:
	"""Qui lance git et à qui appartiennent les fichiers qu'un fetch écrit — affiché sous un
	fetch en échec, pour régler les droits du partage sans ouvrir de terminal."""
	racine = racine or RACINE
	euid = os.geteuid() if hasattr(os, "geteuid") else None
	ident = _identite(racine)
	morceaux = [f"process uid={euid}", f"git lancé en uid:gid={ident[0]}:{ident[1]}" if ident else "git lancé sans changer d'identité"]
	for rel in ("", ".git", ".git/HEAD", ".git/FETCH_HEAD", ".git/objects", ".git/refs/remotes"):
		chemin = os.path.join(racine, rel) if rel else racine
		try:
			st = os.stat(chemin)
			morceaux.append(f"{rel or '/'} {st.st_uid}:{st.st_gid} {oct(st.st_mode & 0o7777)}")
		except OSError as e:
			morceaux.append(f"{rel or '/'} ? ({e.strerror})")
	return " · ".join(morceaux)


def executer(argv, timeout=60, entree=None, env_extra=None):
	"""Exécuteur réel : `(code, sortie)` — stdout et stderr fusionnés, jamais d'exception
	sur un code non nul. `GitAbsent` si l'exécutable manque. `entree` : octets sur stdin ;
	`env_extra` : variables ajoutées (index temporaire, en-tête d'authentification)."""
	env = dict(os.environ)
	env.update(env_extra or {})
	env["GIT_TERMINAL_PROMPT"] = "0"                       # jamais d'attente d'un mot de passe
	env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes"        # ni d'une clé d'hôte à accepter
	kwargs = {}
	ident = _identite()
	if ident:
		kwargs["user"], kwargs["group"] = ident
		# HOME de root illisible pour cet utilisateur : git s'y casserait sur ~/.gitconfig.
		env["HOME"] = tempfile.gettempdir()
		env.pop("XDG_CONFIG_HOME", None)
	try:
		p = subprocess.run(argv, cwd=RACINE, env=env, input=entree,
						   stdin=None if entree is not None else subprocess.DEVNULL,
						   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, **kwargs)
	except FileNotFoundError as e:
		raise GitAbsent(str(e)) from e
	except subprocess.TimeoutExpired:
		return 124, f"délai dépassé ({timeout} s) : {' '.join(a for a in argv[1:] if a != '-c' and '=' not in a)[:80]}"
	return p.returncode, p.stdout.decode("utf-8", "replace")


def _git(*args):
	"""argv git : `safe.directory` en ligne de commande (configuration « protégée », seule
	que git écoute pour ce réglage) au cas où l'identité ne serait pas celle du propriétaire.
	`core.autocrlf=true` : l'arbre est partagé avec le Git for Windows de l'hôte, qui écrit en
	CRLF un dépôt stocké en LF — sans ce réglage, le git du conteneur voit TOUT fichier modifié
	(et un merge réécrirait en LF des fichiers que l'hôte attend en CRLF)."""
	return ["git", "-c", f"safe.directory={RACINE}", "-c", "core.autocrlf=true", *args]


def _ok(run_fn, *args, timeout=60, **kw):
	code, out = run_fn(_git(*args), timeout=timeout, **kw)
	return code == 0, out


def _empreinte(sortie: str) -> str:
	"""Empreinte rendue par une commande git : la DERNIÈRE ligne — stderr est fusionné et un
	avertissement (« LF will be replaced by CRLF… ») peut la précéder."""
	lignes = [l.strip() for l in sortie.splitlines() if l.strip()]
	return lignes[-1] if lignes else ""


def _z(sortie: str) -> list:
	return [x for x in sortie.split("\0") if x]


def fichiers_locaux(sortie_status_z: str) -> list:
	"""Chemins modifiés / non suivis d'après `git status --porcelain=v1 -z`. Un renommage
	porte DEUX chemins (le nouveau, puis l'ancien en entrée séparée) : les deux comptent."""
	res, morceaux, i = [], sortie_status_z.split("\0"), 0
	while i < len(morceaux):
		m = morceaux[i]
		i += 1
		if len(m) < 4:
			continue
		xy, chemin = m[:2], m[3:]
		res.append({"etat": xy.strip() or xy, "chemin": chemin})
		if "R" in xy or "C" in xy:
			if i < len(morceaux) and morceaux[i]:
				res.append({"etat": xy.strip(), "chemin": morceaux[i]})
			i += 1
	return res


def _commits(run_fn, plage):
	ok, out = _ok(run_fn, "log", "--no-color", f"--max-count={COMMITS_MAX}",
				  "--format=%h %s", plage)
	return [l for l in out.splitlines() if l.strip()] if ok else []


def _branche(run_fn):
	"""(branche, amont) — l'un ou l'autre None (HEAD détaché, pas d'amont)."""
	ok, out = _ok(run_fn, "symbolic-ref", "--quiet", "--short", "HEAD")
	branche = out.strip() if ok and out.strip() else None
	ok, out = _ok(run_fn, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
	amont = out.strip() if ok and out.strip() else None
	return branche, amont


def _head(run_fn):
	ok, out = _ok(run_fn, "log", "-1", "--no-color", "--format=%h%x00%s%x00%ci")
	if not ok:
		return None
	parts = (out.strip().split("\0") + ["", "", ""])[:3]
	return {"hash": parts[0], "titre": parts[1], "date": parts[2]}


def _fetch(run_fn):
	return _ok(run_fn, "fetch", "--quiet", "--prune", timeout=120)


def etat(run_fn=executer, fetch=True, diag_fn=diagnostic_droits) -> dict:
	"""État du dépôt pour la carte : branche, amont, HEAD, fichiers locaux, retard/avance.
	`erreur` seule si git ne peut pas lire le dépôt (droits, pas de `.git` monté…)."""
	ok, out = _ok(run_fn, "rev-parse", "--git-dir")
	if not ok:
		return {"erreur": out.strip()[-800:]}
	branche, amont = _branche(run_fn)
	res = {
		"branche": branche, "amont": amont, "head": _head(run_fn),
		"locaux": [], "retard": None, "avance": None, "commits_retard": [],
		"fetch_ok": None, "fetch_erreur": "",
	}
	# Pendant une mise à jour longue : ne pas prendre `index.lock`, la fusion échouerait dessus.
	libre = {"env_extra": {"GIT_OPTIONAL_LOCKS": "0"}} if _LONGUE["en_cours"] else {}
	ok, out = _ok(run_fn, "status", "--porcelain=v1", "-z", "--untracked-files=all", **libre)
	if ok:
		res["locaux"] = fichiers_locaux(out)
	if not amont:
		return res
	if fetch:
		ok, out = _fetch(run_fn)
		res["fetch_ok"] = ok
		if not ok:
			res["fetch_erreur"] = out.strip()[-800:] + " — droits : " + diag_fn()
	ok, out = _ok(run_fn, "rev-list", "--left-right", "--count", "HEAD...@{u}")
	if ok and len(out.split()) == 2:
		res["avance"], res["retard"] = (int(x) for x in out.split())
		res["commits_retard"] = _commits(run_fn, "HEAD..@{u}") if res["retard"] else []
	return res


def mettre_a_jour(run_fn=executer, maintenant=time.time) -> tuple:
	"""`(résultat, erreur)` — erreur = `(statut HTTP, message)`. Non destructif : cf. docstring
	du module. Un seul à la fois (409)."""
	if not _VERROU.acquire(blocking=False):
		return None, (409, "Une mise à jour est déjà en cours.")
	try:
		return _mettre_a_jour(run_fn, maintenant)
	finally:
		_VERROU.release()


def _mettre_a_jour(run_fn, maintenant):
	ok, out = _ok(run_fn, "rev-parse", "--git-dir")
	if not ok:
		return None, (500, "git ne peut pas lire le dépôt : " + out.strip()[-800:])
	branche, amont = _branche(run_fn)
	if not branche:
		return None, (409, "HEAD détaché : aucune branche à mettre à jour.")
	if not amont:
		return None, (409, f"La branche « {branche} » n'a pas d'amont (git branch -u …).")

	ok, out = _fetch(run_fn)
	if not ok:
		return None, (502, "git fetch a échoué : " + out.strip()[-800:])

	ok, out = _ok(run_fn, "rev-list", "--left-right", "--count", "HEAD...@{u}")
	if not ok or len(out.split()) != 2:
		return None, (500, "Impossible de comparer HEAD à l'amont : " + out.strip()[-400:])
	avance, retard = (int(x) for x in out.split())
	avant = _head(run_fn)
	if retard == 0:
		return {"a_jour": True, "avant": avant, "apres": avant, "commits": [], "fichiers": [],
				"instantane": None, "redemarrage_conseille": False}, None
	if avance:
		return None, (409, f"La branche a {avance} commit(s) local(aux) absent(s) de {amont} : "
						   "fusion en avance rapide impossible, rien n'a été modifié.")

	ok, out = _ok(run_fn, "status", "--porcelain=v1", "-z", "--untracked-files=all")
	if not ok:
		return None, (500, "git status a échoué : " + out.strip()[-400:])
	locaux = fichiers_locaux(out)

	ok, out = _ok(run_fn, "diff", "--name-only", "-z", "HEAD", "@{u}")
	if not ok:
		return None, (500, "git diff a échoué : " + out.strip()[-400:])
	amont_modifie = _z(out)
	conflits = sorted({f["chemin"] for f in locaux} & set(amont_modifie))
	# Fichier local IDENTIQUE à sa version amont (typiquement poussé par « Commit + push ») :
	# pas un conflit — remis à HEAD juste avant le merge, qui le réécrit à l'identique.
	identiques = [c for c in conflits if _identique_amont(run_fn, c)]
	conflits = [c for c in conflits if c not in identiques]
	if conflits:
		return None, (409, "Mise à jour refusée, rien n'a été modifié : ces fichiers ont des "
						   "changements locaux non commités ET sont modifiés par la mise à jour — "
						   + ", ".join(conflits[:20]) + (" …" if len(conflits) > 20 else ""))

	instantane = None
	if locaux:
		instantane, err = _instantane(run_fn, maintenant, "admin-maj")
		if err:
			return None, err
	for chemin in identiques:
		ok, out = _aligner_sur_head(run_fn, chemin)
		if not ok:
			return None, (500, f"Impossible de préparer « {chemin} » (identique à l'amont) : "
							   + out.strip()[-400:])

	commits = _commits(run_fn, "HEAD..@{u}")
	ok, out = _ok(run_fn, "merge", "--ff-only", "--no-edit", "@{u}")
	if not ok and out.startswith("délai dépassé"):
		return None, (504, "Fusion INTERROMPUE en cours d'écriture : une partie des fichiers est peut-être "
						   "déjà à jour. Relancer par ⋮ « Mise à jour longue » ; si git signale "
						   "« index.lock », ce verrou est resté de la fusion coupée. " + out.strip()[-400:])
	if not ok:
		return None, (409, "git merge --ff-only a refusé (arbre de travail intact) : "
						   + out.strip()[-800:])
	return {
		"a_jour": False, "avant": avant, "apres": _head(run_fn), "commits": commits,
		"fichiers": amont_modifie[:FICHIERS_MAX], "nb_fichiers": len(amont_modifie),
		"instantane": instantane, "identiques": identiques,
		# Code Python ET templates : Jinja2 garde ses templates compilés en cache.
		"redemarrage_conseille": bool(amont_modifie),
	}, None


def lancer_longue(run_fn=executer, maintenant=time.time) -> tuple:
	"""La MÊME mise à jour, en tâche de fond et sans délai court : la réponse part aussitôt, donc
	aucun proxy n'a le temps de couper (504). Le client suit par `etat_longue`."""
	with _VERROU_LONGUE:
		if _LONGUE["en_cours"] or _VERROU.locked():
			return None, (409, "Une mise à jour est déjà en cours.")
		_LONGUE.clear()
		_LONGUE.update(en_cours=True, etape="contrôles", debut=maintenant(), resultat=None, erreur=None)

	def patient(argv, timeout=60, **kw):
		_LONGUE["etape"] = next((_ETAPES[a] for a in argv if a in _ETAPES), "contrôles")
		return run_fn(argv, timeout=max(timeout, DELAI_LONG_S), **kw)

	def _go():
		res, erreur = None, None
		try:
			res, erreur = mettre_a_jour(patient, maintenant)
		except GitAbsent:
			erreur = (503, "git n'est pas installé dans le conteneur.")
		except Exception as e:
			erreur = (500, f"Mise à jour interrompue : {e}")
		_LONGUE.update(resultat=res, erreur=erreur[1] if erreur else None, fin=maintenant())
		_LONGUE["en_cours"] = False                         # en DERNIER : le client lit alors le bilan

	threading.Thread(target=_go, name="telluris-maj-longue", daemon=True).start()
	return etat_longue(maintenant), None


def etat_longue(maintenant=time.time) -> dict:
	"""Suivi, SANS appeler git : en cours, étape, durée, puis bilan ou erreur."""
	e = dict(_LONGUE)
	fin = maintenant() if e["en_cours"] else e.get("fin")
	return {"en_cours": e["en_cours"], "etape": e.get("etape"), "resultat": e.get("resultat"),
			"erreur": e.get("erreur"), "secondes": round(fin - e["debut"]) if fin and "debut" in e else None}


def _identique_amont(run_fn, chemin) -> bool:
	"""Le fichier de l'arbre de travail a-t-il exactement le contenu de `@{u}:chemin` (fins de
	ligne normalisées par `hash-object`) ? Absent des deux côtés compte aussi."""
	ok_a, amont = _ok(run_fn, "rev-parse", "--verify", "--quiet", f"@{{u}}:{chemin}")
	ok_l, local = _ok(run_fn, "hash-object", "--", chemin)
	if not ok_l:                                  # supprimé localement
		return not ok_a
	return ok_a and bool(_empreinte(local)) and _empreinte(local) == _empreinte(amont)


def _aligner_sur_head(run_fn, chemin):
	"""Remet un fichier identique à l'amont dans l'état de HEAD pour que le ff-only passe :
	suivi → `checkout HEAD --`, absent de HEAD → retiré de l'index et de l'arbre. Le contenu
	n'est jamais perdu : il est celui que le merge écrit juste après."""
	dans_head, _ = _ok(run_fn, "rev-parse", "--verify", "--quiet", f"HEAD:{chemin}")
	if dans_head:
		return _ok(run_fn, "checkout", "HEAD", "--", chemin)
	ok, out = _ok(run_fn, "rm", "--cached", "--quiet", "--ignore-unmatch", "--", chemin)
	if not ok:
		return ok, out
	return _ok(run_fn, "clean", "--force", "--quiet", "--", chemin)


def verifier_code(racine=None, sources=SOURCES_PY) -> list:
	"""Erreurs de syntaxe des sources Python — `compile()` en mémoire : rien n'est écrit, et
	un `import main` n'est pas envisageable (il ouvrirait la connexion CouchDB)."""
	racine = racine or RACINE
	erreurs = []
	for src in sources:
		chemin = os.path.join(racine, src)
		fichiers = [chemin] if os.path.isfile(chemin) else [
			os.path.join(d, f) for d, _, fs in os.walk(chemin) for f in fs if f.endswith(".py")]
		for f in sorted(fichiers):
			try:
				with open(f, "rb") as fh:
					compile(fh.read(), f, "exec")
			except SyntaxError as e:
				erreurs.append(f"{os.path.relpath(f, racine)}:{e.lineno} : {e.msg}")
			except (OSError, ValueError) as e:
				erreurs.append(f"{os.path.relpath(f, racine)} : {e}")
	return erreurs


def argv_redemarrage() -> list:
	"""Même interpréteur, mêmes arguments : `uvicorn main:app --host … --port …`."""
	return [sys.executable, *sys.argv]


def programmer_redemarrage(exec_fn=os.execv, delai=1.0, sleep=time.sleep):
	"""Re-exec du process dans `delai` secondes (la réponse HTTP part d'abord). Les sockets
	Python ne sont pas hérités par l'exec (PEP 446) : le nouvel uvicorn rebinde son port."""
	argv = argv_redemarrage()

	def _go():
		sleep(delai)
		try:
			sys.stdout.flush()
			sys.stderr.flush()
		except Exception:
			pass
		exec_fn(argv[0], argv)

	t = threading.Thread(target=_go, name="telluris-redemarrage", daemon=True)
	t.start()
	return t


# ── Publication d'un dump : nouvelle branche + PR fusionnée dans `main` ──────
# Carte « Dump → branche + PR » de /admin/exports.
#
# ⚠️ **NI L'ARBRE DE TRAVAIL NI LA BRANCHE COURANTE NE BOUGENT.** Le commit est fabriqué par
# plomberie (`hash-object` → index TEMPORAIRE `GIT_INDEX_FILE` → `write-tree` → `commit-tree`)
# sur le `main` distant fraîchement relu : ni checkout, ni fichier écrit dans `jsons/`. Un dump
# déposé non suivi dans `jsons/` ferait REFUSER la mise à jour ff-only suivante (le fichier
# arrive par l'amont une fois la PR fusionnée : cf. le pré-contrôle de `_mettre_a_jour`).
#
# `GITHUB_TOKEN` (.env) : jeton autorisé en écriture sur le contenu et les pull requests.
# Passé à git par l'ENVIRONNEMENT (`GIT_CONFIG_*`), jamais dans l'argv (visible dans `ps`).
# Sans lui : push avec les identifiants git déjà présents, et lien « compare » au lieu d'une PR.

BRANCHE_BASE = "main"
DISTANT = "origin"
_INDEX_TEMP = "telluris-admin-dump.index"
_API_GITHUB = "https://api.github.com"
# Push du dump retenté après ces pauses (s) quand l'échec est transitoire (`_push_transitoire`).
PAUSES_PUSH = (2, 4, 8)
# Fusion de la PR du dump retentée après ces pauses (s) : juste après l'ouverture, GitHub
# répond 405 tant qu'il n'a pas calculé si la PR est fusionnable (409 si `main` vient de bouger).
PAUSES_FUSION = (2, 4, 8)
_PUSH_TRANSITOIRE = ("internal server error", "bad gateway", "service unavailable",
					 "gateway time", "rpc failed", "early eof", "unexpected disconnect",
					 "connection reset", "connection timed out", "operation timed out",
					 "could not resolve host", "the remote end hung up")


def depot_github(url: str):
	"""`(propriétaire, dépôt)` d'une URL de remote GitHub (https ou ssh), sinon None."""
	import re
	m = re.match(r"^(?:https?://(?:[^@/]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)"
				 r"([^/]+)/([^/]+?)(?:\.git)?/?$", (url or "").strip())
	return (m.group(1), m.group(2)) if m else None


def nom_branche(nom_fichier: str) -> str:
	"""`telluris-dump-20260929-101500.json` → `admin/dump-20260929-101500`."""
	base = nom_fichier[:-5] if nom_fichier.endswith(".json") else nom_fichier
	return "admin/" + base.replace("telluris-", "", 1)


def _env_auth(token):
	"""En-tête HTTP d'authentification pour github.com, par variables d'environnement."""
	if not token:
		return {}
	import base64
	cred = base64.b64encode(f"x-access-token:{token}".encode()).decode()
	return {"GIT_CONFIG_COUNT": "1",
			"GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
			"GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {cred}"}


class ErreurGitHub(RuntimeError):
	"""Échec lisible d'un appel à l'API GitHub ; `code` = statut HTTP, None si injoignable."""

	def __init__(self, message, code=None):
		super().__init__(message)
		self.code = code


def _api_github(methode, chemin, corps, token, timeout):
	"""Appel JSON à l'API GitHub ; `ErreurGitHub` sinon."""
	import json
	import urllib.error
	import urllib.request
	req = urllib.request.Request(
		_API_GITHUB + chemin, data=json.dumps(corps).encode("utf-8"), method=methode,
		headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
				 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "telluris-admin",
				 "Content-Type": "application/json"})
	try:
		with urllib.request.urlopen(req, timeout=timeout) as r:
			return json.loads(r.read().decode("utf-8"))
	except urllib.error.HTTPError as e:
		detail = e.read().decode("utf-8", "replace")[:400]
		raise ErreurGitHub(f"GitHub a répondu {e.code} : {detail}", e.code) from e
	except (urllib.error.URLError, OSError, ValueError) as e:
		raise ErreurGitHub(f"GitHub injoignable : {e}") from e


def creer_pr(proprietaire, depot, tete, base, titre, corps, token, timeout=30) -> str:
	"""POST /repos/{p}/{d}/pulls — rend l'URL de la PR ; `ErreurGitHub` sinon."""
	rep = _api_github("POST", f"/repos/{proprietaire}/{depot}/pulls",
					  {"title": titre, "head": tete, "base": base, "body": corps}, token, timeout)
	try:
		return rep["html_url"]
	except (KeyError, TypeError) as e:
		raise ErreurGitHub("Réponse de GitHub sans URL de PR.") from e


def fusionner_pr(proprietaire, depot, numero, sha, token, timeout=30) -> None:
	"""PUT /repos/{p}/{d}/pulls/{n}/merge (commit de fusion) ; `ErreurGitHub` sinon.
	`sha` = tête attendue : GitHub refuse si la branche a bougé entre-temps."""
	_api_github("PUT", f"/repos/{proprietaire}/{depot}/pulls/{numero}/merge",
				{"sha": sha, "merge_method": "merge"}, token, timeout)


def _fusionner(fusion_fn, sleep, proprietaire, depot, pr_url, sha, token) -> str:
	"""Fusionne la PR, reprise comprise ; rend "" ou le message d'erreur."""
	numero = pr_url.rstrip("/").rsplit("/", 1)[-1]
	for pause in PAUSES_FUSION + (None,):
		try:
			fusion_fn(proprietaire, depot, numero, sha, token)
			return ""
		except ErreurGitHub as e:
			if pause is None or not (e.code in (405, 409) or (e.code or 0) >= 500):
				return str(e)
		sleep(pause)


def publier_dump(contenu: bytes, nom_fichier: str, doc_count: int, run_fn=executer,
				 pr_fn=creer_pr, token=None, sleep=time.sleep, fusion_fn=fusionner_pr) -> tuple:
	"""Commit `jsons/<nom_fichier>` sur une NOUVELLE branche partant du `main` distant, la
	pousse, ouvre la PR vers `main` et la FUSIONNE. Échec de la fusion ≠ échec : la PR reste
	ouverte, raison dans `fusion_erreur`. `(résultat, erreur)` — erreur = `(statut HTTP, message)`.
	Partage le verrou de la mise à jour : les deux écrivent dans `.git`."""
	if token is None:
		token = os.getenv("GITHUB_TOKEN", "").strip()
	if not _VERROU.acquire(blocking=False):
		return None, (409, "Une opération git est déjà en cours.")
	try:
		return _publier_dump(contenu, nom_fichier, doc_count, run_fn, pr_fn, token, sleep, fusion_fn)
	finally:
		_VERROU.release()


def _push_transitoire(sortie: str) -> bool:
	"""Échec de push qui vaut d'être retenté : 5xx de GitHub, coupure réseau. Un refus de
	droits ou de contenu (403, GH001, non-fast-forward) échouerait pareil : pas de reprise."""
	bas = sortie.lower()
	return any(m in bas for m in _PUSH_TRANSITOIRE)


def _publier_dump(contenu, nom_fichier, doc_count, run_fn, pr_fn, token, sleep, fusion_fn):
	ok, git_dir = _ok(run_fn, "rev-parse", "--absolute-git-dir")
	if not ok:
		return None, (500, "git ne peut pas lire le dépôt : " + git_dir.strip()[-800:])
	auth = _env_auth(token)
	chemin = "jsons/" + nom_fichier
	branche = nom_branche(nom_fichier)

	ok, out = _ok(run_fn, "rev-parse", "--verify", "--quiet", f"refs/heads/{branche}")
	if ok:
		return None, (409, f"La branche « {branche} » existe déjà.")

	ok, out = _ok(run_fn, "fetch", "--quiet", DISTANT, BRANCHE_BASE, timeout=120, env_extra=auth)
	if not ok:
		return None, (502, f"git fetch {DISTANT} {BRANCHE_BASE} a échoué : " + out.strip()[-800:]
						   + " — droits : " + diagnostic_droits())
	ok, base = _ok(run_fn, "rev-parse", "--verify", "FETCH_HEAD^{commit}")
	if not ok:
		return None, (500, "Impossible de lire le commit de base : " + base.strip()[-400:])
	base = _empreinte(base)

	ok, blob = _ok(run_fn, "hash-object", "-w", "--stdin", f"--path={chemin}", entree=contenu)
	if not ok:
		return None, (500, "git hash-object a échoué : " + blob.strip()[-400:])
	blob = _empreinte(blob)

	index = {"GIT_INDEX_FILE": os.path.join(git_dir.strip(), _INDEX_TEMP)}
	try:
		for args in (("read-tree", base),
					 ("update-index", "--add", "--cacheinfo", f"100644,{blob},{chemin}")):
			ok, out = _ok(run_fn, *args, env_extra=index)
			if not ok:
				return None, (500, f"git {args[0]} a échoué : " + out.strip()[-400:])
		ok, arbre = _ok(run_fn, "write-tree", env_extra=index)
		if not ok:
			return None, (500, "git write-tree a échoué : " + arbre.strip()[-400:])
	finally:
		try:
			os.remove(index["GIT_INDEX_FILE"])
		except OSError:
			pass

	titre = f"Dump CouchDB {nom_fichier[len('telluris-dump-'):-len('.json')]} ({doc_count} docs)"
	corps = (f"Dump de la base `telluris` généré depuis `/admin/exports` : `{chemin}`, "
			 f"{doc_count} documents, **sans `user:*`**.")
	ok, commit = _ok(run_fn, *_IDENTITE_STASH, "commit-tree", _empreinte(arbre), "-p", base,
					 "-m", titre, "-m", corps)
	if not ok:
		return None, (500, "git commit-tree a échoué : " + commit.strip()[-400:])
	commit = _empreinte(commit)
	ok, out = _ok(run_fn, "branch", branche, commit)
	if not ok:
		return None, (500, "Création de la branche impossible : " + out.strip()[-400:])

	res = {"branche": branche, "fichier": chemin, "commit": commit[:12], "base": base[:12],
		   "doc_count": doc_count, "pr_url": None, "compare_url": None, "pr_erreur": "",
		   "fusionnee": False, "fusion_erreur": ""}
	res, err = _pousser_et_pr(run_fn, pr_fn, token, sleep, auth, branche, BRANCHE_BASE, titre, corps, res)
	if err or not res["pr_url"]:
		return res, err
	_, url = _ok(run_fn, "remote", "get-url", DISTANT)
	res["fusion_erreur"] = _fusionner(fusion_fn, sleep, *depot_github(url), res["pr_url"], commit, token)
	res["fusionnee"] = not res["fusion_erreur"]
	return res, None


def _pousser_et_pr(run_fn, pr_fn, token, sleep, auth, branche, base_pr, titre, corps, res):
	"""Pousse la branche locale `branche` (reprise sur échec transitoire, branche locale
	retirée sur abandon), puis ouvre la PR vers `base_pr` — ou rend le lien « compare ».
	Remplit `pr_url` / `compare_url` / `pr_erreur` de `res`. Commun dump et modifs locales."""
	for i, pause in enumerate((0,) + PAUSES_PUSH):
		if pause:
			sleep(pause)
		ok, out = _ok(run_fn, "push", "--quiet", DISTANT, f"refs/heads/{branche}:refs/heads/{branche}",
					  timeout=180, env_extra=auth)
		if ok or not _push_transitoire(out):
			break
	if not ok:
		# Branche locale retirée : le prochain export repart propre (le commit reste en objet).
		_ok(run_fn, "branch", "-D", branche)
		return None, (502, f"git push de la branche « {branche} » a échoué après {i + 1} "
						   "tentative(s) : " + out.strip()[-800:])

	ok, url = _ok(run_fn, "remote", "get-url", DISTANT)
	gh = depot_github(url) if ok else None
	if gh:
		res["compare_url"] = f"https://github.com/{gh[0]}/{gh[1]}/compare/{base_pr}...{branche}?expand=1"
	if not gh:
		res["pr_erreur"] = f"Remote « {DISTANT} » hors GitHub : PR à ouvrir à la main."
	elif not token:
		res["pr_erreur"] = "GITHUB_TOKEN absent du .env : PR à ouvrir à la main (lien ci-dessous)."
	else:
		try:
			res["pr_url"] = pr_fn(gh[0], gh[1], branche, base_pr, titre, corps, token)
		except RuntimeError as e:
			res["pr_erreur"] = str(e)
	return res, None


# ── Menu ⋮ de la carte 🖥 Serveur ────────────────────────────────────────────
# Voir les modifs locales · Commit + push → PR · Revenir à un commit · (Vérifier le code et
# Journal : `verifier_code` ci-dessus, `utils/journal_serveur`).
#
# ⚠️ Un chemin ou un commit venu du CLIENT n'entre dans l'argv qu'après avoir été retrouvé
# dans une sortie de git relue ici (`git status`, `git log`), et toujours derrière `--`.

# Diff d'un fichier renvoyé au plus (caractères) : au-delà, tronqué.
DIFF_MAX = 300_000
# Message de commit saisi : longueur maximale.
MESSAGE_MAX = 2000
# Commits proposés par « Revenir à un commit ».
HISTORIQUE_MAX = 20


def _locaux(run_fn):
	"""`(liste, erreur)` d'après `git status`."""
	ok, out = _ok(run_fn, "status", "--porcelain=v1", "-z", "--untracked-files=all")
	if not ok:
		return None, (500, "git status a échoué : " + out.strip()[-400:])
	return fichiers_locaux(out), None


def diff_local(chemin: str, run_fn=executer) -> tuple:
	"""Diff d'UN fichier modifié localement contre HEAD (non suivi : tout en ajout).
	`(résultat, erreur)`. Lecture seule."""
	locaux, err = _locaux(run_fn)
	if err:
		return None, err
	etats = {f["chemin"]: f["etat"] for f in locaux}
	if chemin not in etats:
		return None, (404, "Ce fichier n'a pas de modification locale.")
	if etats[chemin] == "??":
		code, out = run_fn(_git("diff", "--no-color", "--no-index", "--", os.devnull, chemin))
		ok = code in (0, 1)                       # --no-index : 1 = « il y a une différence »
	else:
		ok, out = _ok(run_fn, "diff", "--no-color", "HEAD", "--", chemin)
	if not ok:
		return None, (500, "git diff a échoué : " + out.strip()[-400:])
	tronque = len(out) > DIFF_MAX
	return {"chemin": chemin, "etat": etats[chemin], "diff": out[:DIFF_MAX], "tronque": tronque}, None


def nom_branche_locaux(maintenant: float) -> str:
	return "admin/locaux-" + time.strftime("%Y%m%d-%H%M%S", time.localtime(maintenant))


def publier_locaux(chemins, message, run_fn=executer, pr_fn=creer_pr, token=None,
				   sleep=time.sleep, maintenant=time.time) -> tuple:
	"""Commit des fichiers locaux COCHÉS sur une NOUVELLE branche partant de HEAD, poussée,
	puis PR vers la branche amont (à défaut `main`). Comme le dump : ni l'arbre de travail,
	ni l'index, ni la branche courante ne bougent (index TEMPORAIRE). Les fichiers restent
	modifiés localement ; une fois la PR fusionnée, « Mettre à jour » les reconnaît IDENTIQUES
	à l'amont et passe (cf. `_mettre_a_jour`)."""
	if token is None:
		token = os.getenv("GITHUB_TOKEN", "").strip()
	if not _VERROU.acquire(blocking=False):
		return None, (409, "Une opération git est déjà en cours.")
	try:
		return _publier_locaux(chemins, message, run_fn, pr_fn, token, sleep, maintenant)
	finally:
		_VERROU.release()


def _publier_locaux(chemins, message, run_fn, pr_fn, token, sleep, maintenant):
	message = (message or "").strip().replace("\r\n", "\n")
	if not message:
		return None, (400, "Message de commit obligatoire.")
	if len(message) > MESSAGE_MAX:
		return None, (400, f"Message de commit trop long ({MESSAGE_MAX} caractères au plus).")
	if not isinstance(chemins, list) or not all(isinstance(c, str) for c in chemins):
		return None, (400, "Liste de fichiers invalide.")
	chemins = list(dict.fromkeys(chemins))
	if not chemins:
		return None, (400, "Aucun fichier coché.")

	ok, git_dir = _ok(run_fn, "rev-parse", "--absolute-git-dir")
	if not ok:
		return None, (500, "git ne peut pas lire le dépôt : " + git_dir.strip()[-800:])
	locaux, err = _locaux(run_fn)
	if err:
		return None, err
	connus = {f["chemin"] for f in locaux}
	absents = [c for c in chemins if c not in connus]
	if absents:
		return None, (409, "Plus de modification locale sur : " + ", ".join(absents[:10])
						   + " — rafraîchir la liste.")

	_, amont = _branche(run_fn)
	base_pr = amont[len(DISTANT) + 1:] if amont and amont.startswith(DISTANT + "/") else BRANCHE_BASE
	ok, head = _ok(run_fn, "rev-parse", "--verify", "HEAD^{commit}")
	if not ok:
		return None, (500, "Impossible de lire HEAD : " + head.strip()[-400:])
	head = _empreinte(head)
	branche = nom_branche_locaux(maintenant())
	ok, _ = _ok(run_fn, "rev-parse", "--verify", "--quiet", f"refs/heads/{branche}")
	if ok:
		return None, (409, f"La branche « {branche} » existe déjà : réessayer dans une seconde.")

	index = {"GIT_INDEX_FILE": os.path.join(git_dir.strip(), _INDEX_TEMP)}
	try:
		for args in (("read-tree", head), ("update-index", "--add", "--remove", "--", *chemins)):
			ok, out = _ok(run_fn, *args, env_extra=index)
			if not ok:
				return None, (500, f"git {args[0]} a échoué : " + out.strip()[-400:])
		ok, arbre = _ok(run_fn, "write-tree", env_extra=index)
		if not ok:
			return None, (500, "git write-tree a échoué : " + arbre.strip()[-400:])
	finally:
		try:
			os.remove(index["GIT_INDEX_FILE"])
		except OSError:
			pass
	arbre = _empreinte(arbre)
	ok, arbre_head = _ok(run_fn, "rev-parse", "HEAD^{tree}")
	if ok and _empreinte(arbre_head) == arbre:
		return None, (409, "Aucune différence avec HEAD une fois les fins de ligne normalisées : "
						   "rien à commiter.")

	titre, _, reste = message.partition("\n")
	corps = (reste.strip() + "\n\n" if reste.strip() else "") + (
		f"Modifications locales du serveur commitées depuis la carte 🖥 Serveur de `/admin` "
		f"(base `{head[:12]}`) : " + ", ".join(f"`{c}`" for c in chemins[:50])
		+ (" …" if len(chemins) > 50 else "") + ".")
	ok, commit = _ok(run_fn, *_IDENTITE_STASH, "commit-tree", arbre, "-p", head,
					 "-m", titre.strip(), "-m", corps)
	if not ok:
		return None, (500, "git commit-tree a échoué : " + commit.strip()[-400:])
	commit = _empreinte(commit)
	ok, out = _ok(run_fn, "branch", branche, commit)
	if not ok:
		return None, (500, "Création de la branche impossible : " + out.strip()[-400:])

	avance = 0
	if amont:
		ok, out = _ok(run_fn, "rev-list", "--count", "@{u}..HEAD")
		avance = int(out.strip()) if ok and out.strip().isdigit() else 0
	res = {"branche": branche, "commit": commit[:12], "base": head[:12], "base_pr": base_pr,
		   "fichiers": chemins, "commits_locaux_inclus": avance,
		   "pr_url": None, "compare_url": None, "pr_erreur": ""}
	return _pousser_et_pr(run_fn, pr_fn, token, sleep, _env_auth(token), branche, base_pr,
						  titre.strip(), corps, res)


def historique(run_fn=executer) -> tuple:
	"""Derniers commits de la branche courante (premier parent) pour « Revenir à un commit ».
	`revenable` : HEAD est contenu dans l'amont (rien de local ne serait perdu)."""
	ok, out = _ok(run_fn, "log", "--no-color", "--first-parent", f"--max-count={HISTORIQUE_MAX}",
				  "--format=%H%x00%h%x00%s%x00%ci", "HEAD")
	if not ok:
		return None, (500, "git log a échoué : " + out.strip()[-400:])
	commits = []
	for ligne in out.splitlines():
		p = ligne.split("\0")
		if len(p) == 4:
			commits.append({"sha": p[0], "hash": p[1], "titre": p[2], "date": p[3]})
	branche, amont = _branche(run_fn)
	return {"branche": branche, "amont": amont, "commits": commits,
			"revenable": _revenable(run_fn, branche, amont) is None}, None


def _revenable(run_fn, branche, amont):
	"""None si « revenir » ne peut rien perdre, sinon la raison."""
	if not branche:
		return "HEAD détaché : aucune branche à ramener."
	if not amont:
		return f"La branche « {branche} » n'a pas d'amont : un retour arrière y perdrait des commits."
	code, _ = run_fn(_git("merge-base", "--is-ancestor", "HEAD", "@{u}"))
	if code != 0:
		return (f"HEAD a des commits absents de {amont} : un retour arrière les retirerait "
				"de la branche. Rien n'a été modifié.")
	return None


def revenir(commit: str, run_fn=executer, maintenant=time.time) -> tuple:
	"""Ramène la branche courante sur un commit de `historique` (`reset --keep`) : refusé si
	une modif locale porte sur un fichier qui change (git), instantané stash avant. HEAD étant
	contenu dans l'amont, rien ne se perd : « Mettre à jour » ramène ensuite au dernier code."""
	if not _VERROU.acquire(blocking=False):
		return None, (409, "Une opération git est déjà en cours.")
	try:
		return _revenir(commit, run_fn, maintenant)
	finally:
		_VERROU.release()


def _instantane(run_fn, maintenant, libelle):
	"""Instantané stash des modifs suivies (sans toucher l'arbre). `(empreinte|None, erreur)`."""
	ok, h = _ok(run_fn, *_IDENTITE_STASH, "stash", "create")
	h = _empreinte(h) if ok else h.strip()
	if not ok:
		return None, (500, "Instantané de sécurité impossible, rien n'a été modifié : " + h[-400:])
	if not h:
		return None, None
	stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(maintenant()))
	ok, out = _ok(run_fn, *_IDENTITE_STASH, "stash", "store", "-m", f"{libelle} {stamp}", h)
	if not ok:
		return None, (500, "Instantané de sécurité impossible, rien n'a été modifié : "
						   + out.strip()[-400:])
	return h[:12], None


def _revenir(commit, run_fn, maintenant):
	hist, err = historique(run_fn)
	if err:
		return None, err
	cible = next((c for c in hist["commits"] if c["sha"] == commit), None)
	if not cible:
		return None, (404, "Commit inconnu de l'historique récent de la branche.")
	if cible is hist["commits"][0]:
		return None, (409, "C'est déjà le commit courant.")
	raison = _revenable(run_fn, hist["branche"], hist["amont"])
	if raison:
		return None, (409, raison)
	ok, out = _ok(run_fn, "diff", "--name-only", "-z", cible["sha"], "HEAD")
	fichiers = _z(out) if ok else []
	instantane, err = _instantane(run_fn, maintenant, "admin-retour")
	if err:
		return None, err
	avant = _head(run_fn)
	ok, out = _ok(run_fn, "reset", "--keep", cible["sha"])
	if not ok:
		return None, (409, "git reset --keep a refusé (une modification locale porte sur un "
						   "fichier qui change) — rien n'a été modifié : " + out.strip()[-800:])
	return {"avant": avant, "apres": _head(run_fn), "fichiers": fichiers[:FICHIERS_MAX],
			"nb_fichiers": len(fichiers), "instantane": instantane,
			"redemarrage_conseille": bool(fichiers)}, None
