"""Embed source provenance in wheel and source distributions."""

import json
import runpy
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist


ROOT = Path(__file__).resolve().parent


def write_revision(directory):
    revision = runpy.run_path(str(ROOT / "src/dhydro_tools/_revision.py"))["build_revision"](ROOT)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "_build_revision.json").write_text(json.dumps(revision), encoding="utf-8")


class BuildPython(build_py):
    def run(self):
        super().run()
        if not getattr(self, "editable_mode", False):
            write_revision(Path(self.build_lib) / "dhydro_tools")


class SourceDistribution(sdist):
    def make_release_tree(self, base_dir, files):
        super().make_release_tree(base_dir, files)
        write_revision(Path(base_dir) / "src/dhydro_tools")


setup(cmdclass={"build_py": BuildPython, "sdist": SourceDistribution})
