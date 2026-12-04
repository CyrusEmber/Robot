# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Refuse a commit that creates a directory no tracked file lives in yet.

Release: ``ALLOW_NEW_DIRS=<dir1>,<dir2>``, exact paths only (no globs). Set it only after the user
has named that directory in the conversation, and record the approved directories in the commit message.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys


def _git(*args: str) -> bytes | None:
    done = subprocess.run(["git", *args], capture_output=True, check=False)
    return done.stdout if done.returncode == 0 else None


def _ancestors(path: str) -> list[str]:
    """Parent directories of ``path``, outermost first."""
    return [p.as_posix() for p in reversed(pathlib.PurePosixPath(path).parents)][1:]


def staged_added(raw: bytes) -> list[str]:
    """Paths added or renamed-to in ``git diff --cached --name-status -z`` output."""
    parts = raw.decode("utf-8").split("\0")
    paths, i = [], 0
    while i < len(parts) and parts[i]:
        step = 3 if parts[i][0] == "R" else 2
        paths.append(parts[i + step - 1])
        i += step
    return paths


def new_dirs(added: list[str], tracked: list[str]) -> list[str]:
    """Outermost directory of each added path that holds no tracked file yet."""
    known = {d for f in tracked for d in _ancestors(f)}
    found = set()
    for path in added:
        missing = next((d for d in _ancestors(path) if d not in known), None)
        if missing is not None:
            found.add(missing)
    return sorted(found)


def allowed(value: str) -> set[str]:
    """Parse ``ALLOW_NEW_DIRS``: forward slashes, no trailing slash, exact paths."""
    return {item.strip().replace("\\", "/").rstrip("/") for item in value.split(",") if item.strip()}


def main() -> int:
    if _git("rev-parse", "--verify", "HEAD") is None:
        return 0
    diff = _git("diff", "--cached", "--name-status", "-z", "--diff-filter=AR")
    tree = _git("ls-tree", "-r", "-z", "--name-only", "--full-tree", "HEAD")
    if diff is None or tree is None:
        print("check_new_dirs: git query failed", file=sys.stderr)
        return 1
    tracked = [p for p in tree.decode("utf-8").split("\0") if p]
    permitted = allowed(os.environ.get("ALLOW_NEW_DIRS", ""))
    blocked = [d for d in new_dirs(staged_added(diff), tracked) if d not in permitted]
    if blocked:
        print("check_new_dirs: commit creates new directories:", file=sys.stderr)
        for d in blocked:
            print(f"  {d}", file=sys.stderr)
        print("Ask the user to approve each one, then set ALLOW_NEW_DIRS=<dir1>,<dir2> for this commit.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
