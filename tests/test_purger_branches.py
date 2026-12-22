# tests/test_purger_branches.py
# dev/purger_branches.py : tri et suppression sur un VRAI dépôt git temporaire ; seule l'API GitHub est simulée.
import os
import shutil
import subprocess
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RACINE, os.path.join(RACINE, "dev")]
import purger_branches as pb  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def _g(cwd, *args):
	return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", *args], cwd=cwd,
		check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def depot(tmp_path, monkeypatch):
	"""origin + clone : une branche par cas, et les PR que GitHub en dirait."""
	origin, clone = str(tmp_path / "origin.git"), str(tmp_path / "clone")
	subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
	subprocess.run(["git", "clone", "-q", origin, clone], check=True, capture_output=True)
	_g(clone, "checkout", "-q", "-B", "main")
	_g(clone, "commit", "-q", "--allow-empty", "-m", "socle")
	tetes = {}
	for nom in ("fusionnee", "squash", "squash_puis_commit", "vivante", "pr_ouverte"):
		_g(clone, "checkout", "-q", "-b", nom, "main")
		_g(clone, "commit", "-q", "--allow-empty", "-m", nom)
		tetes[nom] = _g(clone, "rev-parse", "HEAD")
	_g(clone, "checkout", "-q", "squash_puis_commit")
	_g(clone, "commit", "-q", "--allow-empty", "-m", "après la fusion")
	_g(clone, "checkout", "-q", "main")
	_g(clone, "merge", "-q", "--no-ff", "-m", "fusion", "fusionnee")
	_g(clone, "push", "-q", "origin", "--all")
	monkeypatch.setattr(pb.serveur, "RACINE", clone)
	monkeypatch.setattr(pb, "depot_github", lambda url: "a/b")
	monkeypatch.delenv("CLAUDE_CODE_REMOTE", raising=False)
	monkeypatch.delenv("CI", raising=False)

	def prs(_depot, _jeton, filtre):
		if "state=open" in filtre:
			return [{"head": {"ref": "pr_ouverte", "sha": tetes["pr_ouverte"]}}]
		return [{"head": {"ref": n, "sha": tetes[n]}, "merged_at": "2026-12-22T00:00:00Z"}
			for n in ("squash", "squash_puis_commit", "pr_ouverte")] + [
			{"head": {"ref": "vivante", "sha": tetes["vivante"]}, "merged_at": None}]   # PR refusée
	monkeypatch.setattr(pb, "lire_prs", prs)
	return origin, clone


def _lancer(monkeypatch, *args):
	monkeypatch.setattr(sys, "argv", ["purger_branches.py", *args])
	return pb.main()


def _branches(cwd):
	return set(_g(cwd, "for-each-ref", "--format=%(refname:short)", "refs/heads/").split())


TOUTES = {"main", "fusionnee", "squash", "squash_puis_commit", "vivante", "pr_ouverte"}


def test_inutiles_ne_part_que_ce_qui_est_dans_main(depot, monkeypatch, capsys):
	assert _lancer(monkeypatch, "--inutiles", "--oui") == 0
	for cwd in depot:
		assert _branches(cwd) == TOUTES - {"fusionnee", "squash"}
	gardees = capsys.readouterr().out.split("Gardées")[1].split("Branches dont")[0]
	assert "vivante" in gardees and "squash_puis_commit" in gardees


def test_simulation_ne_supprime_rien(depot, monkeypatch, capsys):
	assert _lancer(monkeypatch, "--inutiles", "--compter") == 0
	assert "Sur origin : 2" in capsys.readouterr().out
	assert all(_branches(cwd) == TOUTES for cwd in depot)


def test_l_age_seul_epargne_les_branches_recentes(depot, monkeypatch):
	assert _lancer(monkeypatch, "--oui") == 0
	assert all(_branches(cwd) == TOUTES for cwd in depot)


def test_inutiles_se_combine_avec_l_age(depot, monkeypatch):
	assert _lancer(monkeypatch, "--inutiles", "--jours", "3", "--oui") == 0
	assert all(_branches(cwd) == TOUTES for cwd in depot)


def test_api_muette_rien_n_est_supprime(depot, monkeypatch):
	def panne(*_a):
		raise RuntimeError("API GitHub injoignable")
	monkeypatch.setattr(pb, "lire_prs", panne)
	assert _lancer(monkeypatch, "--inutiles", "--oui") == 1
	assert all(_branches(cwd) == TOUTES for cwd in depot)


def test_branche_poussee_depuis_le_tri_est_refusee(depot, monkeypatch):
	"""origin a bougé, le clone ne le sait pas (`--sans-fetch`) : le bail protège la branche."""
	origin, clone = depot
	neuf = _g(clone, "commit-tree", "-p", "squash", "-m", "entre-temps", "squash^{tree}")
	_g(clone, "push", "-q", origin, f"{neuf}:refs/heads/squash")
	assert _lancer(monkeypatch, "--inutiles", "--oui", "--sans-fetch", "--origin-seul") == 1
	assert _g(origin, "rev-parse", "squash") == neuf
