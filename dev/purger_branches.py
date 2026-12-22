"""Purge des branches anciennes, ou inutiles : locales ET sur origin.

Compte les branches dont le DERNIER COMMIT date de plus de N jours (7 par
défaut), les liste, puis — sur validation explicite (« oui ») — les supprime :

  - sur origin (`git push origin --delete …`, par lots) ;
  - en local (`git branch -D …`), si le script tourne depuis un clone local.
    Dans une session cloud / CI (variables `CLAUDE_CODE_REMOTE` ou `CI`), ou
    avec `--origin-seul`, les branches locales ne sont pas touchées.

Avec `--inutiles`, le critère n'est plus l'âge mais le CONTENU : la branche part si
son travail est dans `main`, c'est-à-dire si

  - son dernier commit est dans l'historique de `origin/main` ; ou
  - une PR FUSIONNÉE dans `main` avait exactement ce commit pour tête (fusion
    « squash » : les commits de la branche n'entrent jamais dans `main`).

Un commit poussé après la fusion suffit donc à garder la branche ; les branches
gardées sont listées. `--jours N` s'y ajoute au besoin (0 par défaut). Une branche
d'origin qui bouge entre le tri et la suppression est refusée (`--force-with-lease`).

Jamais supprimées : la branche courante, `main`, `master`, la branche par
défaut d'origin (`origin/HEAD`) et toute branche portant une pull request
OUVERTE. Les PR sont lues par l'API GitHub (dépôt tiré de l'URL d'origin ;
jeton `GITHUB_TOKEN` de l'environnement ou du `.env`, indispensable pour un
dépôt privé). Si l'API ne répond pas, le script s'arrête sans rien supprimer.
Git seul ne le permet pas : `refs/pull/*` garde aussi les PR fermées.

Depuis /admin/dev-tools (entrées `purger_branches_*`) : `--compter` puis `--oui`, la
confirmation étant demandée par la page. Git y tourne comme la carte 🖥 Serveur
(`utils/serveur.executer` : identité du propriétaire du dépôt, `GITHUB_TOKEN` passé par
l'environnement) ; les branches « locales » sont alors celles du clone du serveur.

Usage :
    python dev/purger_branches.py              # 7 jours, local + origin
    python dev/purger_branches.py --compter    # liste seulement
    python dev/purger_branches.py --oui        # sans question
    python dev/purger_branches.py --jours 14
    python dev/purger_branches.py --inutiles --compter   # déjà dans main, tout âge
    python dev/purger_branches.py --origin-seul
    python dev/purger_branches.py --sans-fetch # ne rafraîchit pas origin avant
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from utils import serveur  # noqa: E402  (identité git du conteneur, jeton par l'environnement)

REMOTE = "origin"
PROTEGEES = {"main", "master", "HEAD"}
JOURS_DEFAUT = 7
LOT_PUSH = 50  # branches par `git push --delete` (ligne de commande bornée sous Windows)


def _auth() -> dict:
    """En-tête GitHub par l'environnement (`GITHUB_TOKEN`, posé par l'env_file du compose) ;
    sans lui, git pousse avec les identifiants déjà configurés."""
    return serveur._env_auth(os.getenv("GITHUB_TOKEN", "").strip())


def git_brut(*args: str, timeout: int = 60, auth: bool = False) -> tuple[int, str]:
    """`(code, sortie)` — même exécuteur que la carte 🖥 Serveur : lancé depuis /admin (root
    dans le conteneur), git tourne sous l'identité du PROPRIÉTAIRE du dépôt, avec
    `safe.directory`, sans jamais attendre un mot de passe. stdout et stderr fusionnés."""
    return serveur.executer(serveur._git(*args), timeout=timeout,
                            env_extra=_auth() if auth else None)


def git(*args: str, timeout: int = 60, auth: bool = False) -> str:
    code, sortie = git_brut(*args, timeout=timeout, auth=auth)
    if code != 0:
        raise RuntimeError(f"git {' '.join(args)} : {sortie.strip()}")
    return sortie


def environnement_distant() -> bool:
    """Session cloud ou CI : pas de branches locales à entretenir."""
    return bool(os.environ.get("CLAUDE_CODE_REMOTE") or os.environ.get("CI"))


def depot_github(url: str) -> str | None:
    """`propriétaire/dépôt` d'une URL d'origin GitHub (https ou ssh), sinon None."""
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url.strip())
    return m.group(1) if m else None


def jeton_github(racine: str) -> str | None:
    """GITHUB_TOKEN de l'environnement, sinon celui du `.env` du dépôt."""
    jeton = os.environ.get("GITHUB_TOKEN")
    if jeton:
        return jeton.strip()
    try:
        with open(os.path.join(racine, ".env"), encoding="utf-8") as f:
            for ligne in f:
                cle, sep, valeur = ligne.strip().partition("=")
                if sep and cle.strip() == "GITHUB_TOKEN":
                    return valeur.strip().strip("'\"") or None
    except OSError:
        pass
    return None


def lire_prs(depot: str, jeton: str | None, filtre: str) -> list[dict]:
    """PR du dépôt répondant à `filtre` (`state=open`…), têtes venues d'un fork exclues.

    Lève RuntimeError si l'API échoue : sans cette liste, aucune suppression
    ne doit avoir lieu."""
    trouvees: list[dict] = []
    page = 1
    while True:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{depot}/pulls"
            f"?{filtre}&per_page=100&page={page}",
            headers={"Accept": "application/vnd.github+json",
                     "User-Agent": "purger-branches"},
        )
        if jeton:
            req.add_header("Authorization", f"Bearer {jeton}")
        try:
            with urllib.request.urlopen(req, timeout=30) as rep:
                prs = json.load(rep)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"API GitHub {e.code} {e.reason}"
                               + ("" if jeton else " (sans GITHUB_TOKEN)"))
        except urllib.error.URLError as e:
            raise RuntimeError(f"API GitHub injoignable : {e.reason}")
        for pr in prs:
            tete = pr.get("head") or {}
            if ((tete.get("repo") or {}).get("full_name") or "").lower() == depot.lower():
                trouvees.append(pr)
        if len(prs) < 100:
            return trouvees
        page += 1


def branches_avec_pr_ouverte(depot: str, jeton: str | None) -> set[str]:
    return {pr["head"]["ref"] for pr in lire_prs(depot, jeton, "state=open")}


def tetes_fusionnees(depot: str, jeton: str | None) -> set[tuple[str, str]]:
    """(branche, commit de tête) de chaque PR fusionnée dans la branche de base."""
    prs = lire_prs(depot, jeton, f"state=closed&base={serveur.BRANCHE_BASE}")
    return {(pr["head"]["ref"], pr["head"]["sha"]) for pr in prs if pr.get("merged_at")}


def branches_par_date(prefixe: str) -> list[tuple[str, int]]:
    """(nom court, date unix du dernier commit) des refs sous `prefixe`."""
    sortie = git("for-each-ref", "--format=%(refname)|%(committerdate:unix)", prefixe)
    branches = []
    for ligne in sortie.splitlines():
        ref, _, date = ligne.rpartition("|")
        if not ref.startswith(prefixe) or not date.strip().isdigit():
            continue
        branches.append((ref[len(prefixe):], int(date)))
    return branches


def anciennes(branches: list[tuple[str, int]], limite: int,
              protegees: set[str]) -> list[tuple[str, int]]:
    return sorted(
        ((nom, d) for nom, d in branches if d < limite and nom not in protegees),
        key=lambda b: b[1],
    )


def tetes(prefixe: str, *filtre: str) -> dict[str, str]:
    """{nom court: commit de tête} des refs sous `prefixe`."""
    sortie = git("for-each-ref", *filtre, "--format=%(refname) %(objectname)", prefixe)
    couples = (ligne.split() for ligne in sortie.splitlines() if ligne.startswith(prefixe))
    return {ref[len(prefixe):]: commit for ref, commit in couples}


def inutiles(prefixe: str, fusionnees: set[tuple[str, str]]) -> dict[str, str]:
    """{nom: commit} des branches dont le travail est dans la branche de base d'origin."""
    dans_base = tetes(prefixe, f"--merged=refs/remotes/{REMOTE}/{serveur.BRANCHE_BASE}")
    return {nom: commit for nom, commit in tetes(prefixe).items()
            if nom in dans_base or (nom, commit) in fusionnees}


def afficher(titre: str, branches: list[tuple[str, int]]) -> None:
    print(f"\n{titre} : {len(branches)}")
    for nom, d in branches:
        print(f"  {time.strftime('%Y-%m-%d', time.localtime(d))}  {nom}")


def par_lots(liste: list[str], taille: int):
    for i in range(0, len(liste), taille):
        yield liste[i:i + taille]


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--jours", type=int, default=None,
                   help=f"âge minimal du dernier commit (défaut : {JOURS_DEFAUT}, "
                        "0 avec --inutiles)")
    p.add_argument("--inutiles", action="store_true",
                   help=f"seulement les branches dont le travail est dans {serveur.BRANCHE_BASE}")
    p.add_argument("--origin-seul", action="store_true",
                   help="ne pas toucher aux branches locales")
    p.add_argument("--sans-fetch", action="store_true",
                   help=f"ne pas lancer `git fetch --prune {REMOTE}` avant le compte")
    choix = p.add_mutually_exclusive_group()
    choix.add_argument("--compter", action="store_true",
                       help="lister seulement, sans poser la question ni rien supprimer")
    choix.add_argument("--oui", action="store_true",
                       help="supprimer sans poser la question (lanceur de /admin/dev-tools, "
                            "qui n'a pas d'entrée standard : la confirmation y est demandée "
                            "par la page avant le lancement)")
    args = p.parse_args()
    try:
        return purger(args)
    except serveur.GitAbsent:
        print("git n'est pas installé : rien n'a été supprimé.", file=sys.stderr)
    except RuntimeError as e:
        print(f"{e}\nRien n'a été supprimé.", file=sys.stderr)
    return 1


def purger(args) -> int:
    traiter_local = not (args.origin_seul or environnement_distant())

    if not args.sans_fetch:
        print(f"git fetch --prune {REMOTE}…")
        git("fetch", "--prune", REMOTE, timeout=180, auth=True)

    courante = git("branch", "--show-current").strip()
    code, defaut = git_brut("symbolic-ref", "--short", f"refs/remotes/{REMOTE}/HEAD")
    protegees = set(PROTEGEES) | {courante}
    defaut = defaut.strip() if code == 0 else ""
    if defaut.startswith(f"{REMOTE}/"):
        protegees.add(defaut[len(REMOTE) + 1:])
    protegees.discard("")

    depot = depot_github(git("remote", "get-url", REMOTE))
    if not depot:
        print(f"{REMOTE} n'est pas un dépôt GitHub : impossible de vérifier les "
              "pull requests, rien n'a été supprimé.", file=sys.stderr)
        return 1
    try:
        jeton = jeton_github(RACINE)
        avec_pr = branches_avec_pr_ouverte(depot, jeton)
        fusionnees = tetes_fusionnees(depot, jeton) if args.inutiles else set()
    except RuntimeError as e:
        print(f"Impossible de lister les pull requests ({e}) : "
              "rien n'a été supprimé.", file=sys.stderr)
        return 1
    print(f"{len(avec_pr)} pull request(s) ouverte(s) : leurs branches sont épargnées.")
    protegees |= avec_pr

    jours = args.jours if args.jours is not None else (0 if args.inutiles else JOURS_DEFAUT)
    # Sans âge demandé, un commit de la seconde (ou daté du futur) ne doit pas échapper au tri.
    limite = int(time.time()) - jours * 86400 if jours else sys.maxsize
    distantes = anciennes(
        branches_par_date(f"refs/remotes/{REMOTE}/"), limite, protegees)
    locales = anciennes(
        branches_par_date("refs/heads/"), limite, protegees) if traiter_local else []

    commits: dict[str, str] = {}
    if args.inutiles:
        commits = inutiles(f"refs/remotes/{REMOTE}/", fusionnees)
        gardees = [b for b in distantes if b[0] not in commits]
        distantes = [b for b in distantes if b[0] in commits]
        if traiter_local:
            en_local = inutiles("refs/heads/", fusionnees)
            gardees += [(f"{nom} (local)", d) for nom, d in locales if nom not in en_local]
            locales = [b for b in locales if b[0] in en_local]
        afficher(f"Gardées, du travail n'est pas dans {serveur.BRANCHE_BASE}", gardees)

    criteres = [f"dont le travail est dans {serveur.BRANCHE_BASE}"] if args.inutiles else []
    if jours:
        criteres.append(f"dont le dernier commit a plus de {jours} jours")
    print(f"\nBranches {' et '.join(criteres)} "
          f"(épargnées : {', '.join(sorted(protegees))})")
    afficher(f"Sur {REMOTE}", distantes)
    if traiter_local:
        afficher("En local", locales)
    else:
        print("\nBranches locales ignorées (--origin-seul ou session cloud / CI).")

    if not distantes and not locales:
        print("\nRien à supprimer.")
        return 0

    if args.compter:
        print("\nSimulation : rien n'a été supprimé.")
        return 0
    if not args.oui:
        try:
            reponse = input(f"\nSupprimer {len(distantes)} branche(s) sur {REMOTE}"
                            + (f" et {len(locales)} en local" if traiter_local else "")
                            + " ? Taper « oui » pour confirmer : ")
        except EOFError:
            reponse = ""
        if reponse.strip().lower() != "oui":
            print("Annulé, rien n'a été supprimé.")
            return 0

    echecs = 0
    for lot in par_lots([nom for nom, _ in distantes], LOT_PUSH):
        baux = [f"--force-with-lease=refs/heads/{nom}:{commits[nom]}"
                for nom in lot if nom in commits]
        code, sortie = git_brut("push", *baux, REMOTE, "--delete", *lot, timeout=180, auth=True)
        print(sortie.strip())
        echecs += code != 0
    for lot in par_lots([nom for nom, _ in locales], LOT_PUSH):
        code, sortie = git_brut("branch", "-D", *lot)
        print(sortie.strip())
        echecs += code != 0

    print("Terminé." if not echecs else f"Terminé avec {echecs} lot(s) en échec (voir ci-dessus).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
