# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""The new-directory commit gate, in throwaway git repos under the system temp directory."""

from pathlib import Path
import shutil
import subprocess

import pytest

from tools.verify import check_new_dirs as gate

ROOT = Path(__file__).resolve().parents[1]


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8")


def put(repo: Path, rel: str, text: str = "x\n") -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.name", "t")
    git(root, "config", "user.email", "t@example.com")
    put(root, "a/keep.txt")
    git(root, "add", "a/keep.txt")
    assert git(root, "commit", "-q", "-m", "base").returncode == 0
    return root


@pytest.fixture
def run_gate(repo, monkeypatch, capsys):
    monkeypatch.chdir(repo)
    monkeypatch.delenv("ALLOW_NEW_DIRS", raising=False)

    def run(*stage: str, allow: str | None = None) -> tuple[int, str]:
        if allow is not None:
            monkeypatch.setenv("ALLOW_NEW_DIRS", allow)
        git(repo, "add", *stage)
        code = gate.main()
        return code, capsys.readouterr().err

    return run


def test_new_directory_is_refused_and_named(repo, run_gate):
    put(repo, "b/new.txt")
    code, err = run_gate("b/new.txt")
    assert code == 1 and "  b\n" in err


def test_allow_list_releases_exact_directory(repo, run_gate):
    put(repo, "b/new.txt")
    assert run_gate("b/new.txt", allow="b")[0] == 0


def test_existing_directory_passes(repo, run_gate):
    put(repo, "a/more.txt")
    assert run_gate("a/more.txt")[0] == 0


def test_rename_into_new_directory_is_refused(repo, run_gate):
    (repo / "c").mkdir()
    git(repo, "mv", "a/keep.txt", "c/keep.txt")
    code, err = run_gate()
    assert code == 1 and "  c\n" in err


def test_outermost_missing_directory_is_named(repo, run_gate):
    put(repo, "a/b/c/deep.txt")
    code, err = run_gate("a/b/c/deep.txt")
    assert code == 1 and "  a/b\n" in err and "a/b/c" not in err


def test_non_ascii_path_is_named_unescaped(repo, run_gate):
    put(repo, "新目录/文件.txt")
    code, err = run_gate("新目录/文件.txt")
    assert code == 1 and "  新目录\n" in err


@pytest.mark.parametrize("allow,passes", [
    ("b/", True),
    ("b\\", True),
    (" b , x ", True),
    ("b/*", False),
    ("*", False),
    ("bb", False),
])
def test_allow_list_takes_exact_paths_only(repo, run_gate, allow, passes):
    put(repo, "b/new.txt")
    assert (run_gate("b/new.txt", allow=allow)[0] == 0) is passes


def test_nested_allow_normalises_backslashes(repo, run_gate):
    put(repo, "b/c/new.txt")
    assert run_gate("b/c/new.txt", allow="b\\")[0] == 0


def test_repo_without_head_is_skipped(tmp_path, monkeypatch):
    root = tmp_path / "fresh"
    root.mkdir()
    git(root, "init", "-q")
    put(root, "n/f.txt")
    git(root, "add", "n/f.txt")
    monkeypatch.chdir(root)
    assert gate.main() == 0


def _hooked(repo: Path, hook_text: str | None = None) -> None:
    """Point the repo at a copy of the real hook and gate script, left untracked."""
    (repo / "hooks").mkdir()
    (repo / "tools" / "verify").mkdir(parents=True)
    shutil.copy(ROOT / "tools" / "verify" / "check_new_dirs.py", repo / "tools" / "verify" / "check_new_dirs.py")
    if hook_text is None:
        shutil.copy(ROOT / "hooks" / "pre-commit", repo / "hooks" / "pre-commit")
    else:
        (repo / "hooks" / "pre-commit").write_text(hook_text, encoding="utf-8", newline="\n")
    git(repo, "config", "core.hooksPath", "hooks")


def test_hook_blocks_commit_into_new_directory(repo):
    _hooked(repo)
    put(repo, "b/new.txt")
    git(repo, "add", "b/new.txt")
    done = git(repo, "commit", "-q", "-m", "x")
    assert done.returncode != 0 and "b" in done.stderr


def test_exec_hook_swallows_the_gate(repo):
    # the old one-line hook ends in `exec`, so nothing after it runs: this is why the exec was removed
    _hooked(repo, "#!/bin/sh\nexec git diff --cached --check\npython tools/verify/check_new_dirs.py || exit 1\n")
    put(repo, "b/new.txt")
    git(repo, "add", "b/new.txt")
    assert git(repo, "commit", "-q", "-m", "x").returncode == 0
