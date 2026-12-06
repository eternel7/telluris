"""Purge des branches anciennes : locales ET sur origin.

Compte les branches dont le DERNIER COMMIT date de plus de N jours (7 par
défaut), les liste, puis — sur validation explicite (« oui ») — les supprime :

  - sur origin (`git push origin --delete …`, par lots) ;
  - en local (`git branch -D …`), si le script tourne depuis un clone local.
    Dans une session cloud / CI (variables `CLAUDE_CODE_REMOTE` ou `CI`), ou
    avec `--origin-seul`, les branches locales ne sont pas touchées.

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


def branches_avec_pr_ouverte(depot: str, jeton: str | None) -> set[str]:
    """Branches du dépôt (pas d'un fork) qui portent une PR ouverte, par l'API GitHub.

    Lève RuntimeError si l'API échoue : sans cette liste, aucune suppression
    ne doit avoir lieu."""
    branches: set[str] = set()
    page = 1
    while True:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{depot}/pulls"
            f"?state=open&per_page=100&page={page}",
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
                branches.add(tete["ref"])
        if len(prs) < 100:
            return branches
        page += 1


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
    p.add_argument("--jours", type=int, default=7,
                   help="âge minimal du dernier commit (défaut : 7)")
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
        avec_pr = branches_avec_pr_ouverte(depot, jeton_github(RACINE))
    except RuntimeError as e:
        print(f"Impossible de lister les pull requests ouvertes ({e}) : "
              "rien n'a été supprimé.", file=sys.stderr)
        return 1
    print(f"{len(avec_pr)} pull request(s) ouverte(s) : leurs branches sont épargnées.")
    protegees |= avec_pr

    limite = int(time.time()) - args.jours * 86400
    distantes = anciennes(
        branches_par_date(f"refs/remotes/{REMOTE}/"), limite, protegees)
    locales = anciennes(
        branches_par_date("refs/heads/"), limite, protegees) if traiter_local else []

    print(f"\nBranches dont le dernier commit a plus de {args.jours} jours "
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
        code, sortie = git_brut("push", REMOTE, "--delete", *lot, timeout=180, auth=True)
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
