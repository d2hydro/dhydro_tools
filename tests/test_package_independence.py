import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing, redirect_stdout
from importlib.metadata import distribution
from pathlib import Path
from tempfile import TemporaryDirectory

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

REPOSITORY = Path(__file__).resolve().parents[1]
GUI_MODULES = {"dhydro_qgis", "qgis", "qt", "qtpy", "pyqt5", "pyqt6", "pyside2", "pyside6"}


class PackageIndependenceTest(unittest.TestCase):
    def test_installed_package_and_console_scripts_work_without_qgis(self):
        from test_export import write_network
        from test_time_series import _hydraulic_history

        with TemporaryDirectory() as work:
            root = Path(work)
            installed = root / "installed"
            package = installed / "dhydro_tools"
            shutil.copytree(REPOSITORY / "src/dhydro_tools", package, ignore=shutil.ignore_patterns("__pycache__"))
            # Supply the provenance file that the non-editable build generates.
            (package / "_build_revision.json").write_text(
                json.dumps({"commit": "a" * 40, "dirty": False}), encoding="utf-8"
            )
            (root / "out").mkdir()
            write_network(root / "network.nc", explicit_xy=True)
            (root / "River.mdu").write_text(
                "[Geometry]\nnetFile=network.nc\n[Output]\nOutputDir=out\n", encoding="utf-8"
            )
            _hydraulic_history(root / "out/River_his.nc")

            run = subprocess.run(
                [sys.executable, "-IB", str(Path(__file__).resolve()), str(installed)],
                cwd=root, env={**os.environ, "MPLCONFIGDIR": str(root / "matplotlib")},
                text=True, capture_output=True, timeout=60, check=False,
            )
            self.assertEqual(run.returncode, 0, f"{run.stdout}\n{run.stderr}")


def _check_console_scripts(installed):
    class NoGuiImports:
        def find_spec(self, fullname, path=None, target=None):
            if fullname.split(".")[0].lower() in GUI_MODULES:
                raise AssertionError(f"Unexpected GUI import: {fullname}")

    sys.meta_path.insert(0, NoGuiImports())
    sys.path = [entry for entry in sys.path if Path(entry).resolve() not in {REPOSITORY, REPOSITORY / "src"}]
    sys.path.insert(0, str(installed))

    import dhydro_tools

    assert Path(dhydro_tools.__file__).resolve().parent == installed / "dhydro_tools"
    assert not (installed / "dhydro_qgis").exists()
    package = distribution("dhydro-tools")
    gui_dependencies = {canonicalize_name(name) for name in GUI_MODULES} | {"pyqgis", "qt-main", "qt6-main"}
    for requirement in package.requires or ():
        assert canonicalize_name(Requirement(requirement).name) not in gui_dependencies, requirement
    scripts = {entry.name: entry for entry in package.entry_points if entry.group == "console_scripts"}

    def invoke(command, *args):
        with redirect_stdout(io.StringIO()) as output:
            status = scripts[command].load()(list(args))
        assert status in (0, None), (command, args, status, output.getvalue())
        return output.getvalue()

    invoke("export_fm_model", "River.mdu", "model.gpkg")
    invoke("dhydro-export", "River.mdu", "legacy.gpkg")
    invoke("export_fm_results", "River.mdu", "results.gpkg")
    invoke("export_fm_plot", "River.mdu", "station.png", "--station", "OBS_001")
    for name in ("model.gpkg", "legacy.gpkg", "results.gpkg"):
        with closing(sqlite3.connect(f"file:{name}?mode=ro", uri=True)) as db:
            assert db.execute("SELECT COUNT(*) FROM layer_styles WHERE useAsDefault = 1").fetchone()[0] > 0, name
    assert Path("station.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    runtime = json.loads(invoke("dhydro-gis", "runtime", "--json"))
    assert runtime["status"] == "ready", runtime
    invoke("dhydro-gis", "export", "River.mdu", "--results", "--json")
    assert json.loads(invoke("dhydro-gis", "locate", "River.mdu", "--json"))["status"] == "existing"
    assert json.loads(invoke("dhydro-gis", "validate", "gis", "--json"))["status"] == "current"
    Path("selection.json").write_text('[{"component": "River", "station": "OBS_001"}]', encoding="utf-8")
    report = json.loads(invoke("dhydro-gis", "plot", "gis", "--objects", "selection.json", "--json"))
    plot, = report["products"]
    svg = Path("gis") / plot["path"]
    assert svg.suffix == ".svg" and b"<svg " in svg.read_bytes()
    invoke("dhydro-gis", "rebuild", "gis", "--json")


if __name__ == "__main__":
    _check_console_scripts(Path(sys.argv[1]).resolve())
