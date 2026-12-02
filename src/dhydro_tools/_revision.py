"""Identify the code that generated an export."""

import json
import os
import re
import subprocess
from importlib.metadata import version
from pathlib import Path


def build_revision(root):
    embedded = root / "src/dhydro_tools/_build_revision.json"
    supplied = os.environ.get("DHYDRO_TOOLS_BUILD_COMMIT")
    if (root / ".git").exists():
        def git(*args):
            try:
                return subprocess.check_output(["git", "-C", str(root), *args], text=True,
                                               stderr=subprocess.PIPE).strip()
            except subprocess.CalledProcessError as error:
                raise ValueError(f"Cannot identify dhydro-tools checkout: {error.stderr.strip()}") from error
        commit = git("rev-parse", "HEAD")
        dirty = bool(git("status", "--porcelain", "--untracked-files=normal"))
        if supplied and (commit != supplied or dirty):
            raise ValueError("Release build needs the specified clean Git revision")
    elif embedded.is_file():
        revision = json.loads(embedded.read_text(encoding="utf-8"))
        commit, dirty = revision["commit"], revision["dirty"]
        if supplied and (commit != supplied or dirty):
            raise ValueError("Source distribution does not match the specified clean revision")
    else:
        commit, dirty = supplied, False
    if not commit or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit):
        raise ValueError("Full Git revision unavailable for dhydro-tools")
    return {"commit": commit, "dirty": dirty}


def generator():
    module = Path(__file__).resolve()
    embedded = module.with_name("_build_revision.json")
    root = module.parents[2]
    if module == root / "src/dhydro_tools/_revision.py" and (root / ".git").exists():
        revision = build_revision(root)
    elif embedded.is_file():
        revision = json.loads(embedded.read_text(encoding="utf-8"))
    else:
        raise ValueError("Installed dhydro-tools is missing its build revision")
    return {"version": version("dhydro-tools"), **revision}
