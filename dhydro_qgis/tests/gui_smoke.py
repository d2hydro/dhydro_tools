"""Exercise the plugin inside the QGIS application using disposable test fixtures."""

import os
import shutil
import subprocess
import traceback
from pathlib import Path
from unittest.mock import patch

from qgis import utils
from qgis.PyQt.QtCore import QEventLoop, QTimer
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QApplication
from qgis.core import QgsApplication, QgsProject, QgsSettings, QgsVectorLayer

root = Path(os.environ["DHYDRO_QGIS_SMOKE"]).resolve()
log = root / "gui.log"


def mark(message):
    with log.open("a", encoding="utf-8") as stream:
        stream.write(message + "\n")


def wait_until(predicate):
    loop = QEventLoop()
    timer = QTimer()
    timer.timeout.connect(lambda: loop.quit() if predicate() else None)
    timer.start(30)
    QTimer.singleShot(30000, loop.quit)
    if not predicate():
        loop.exec()
    assert predicate(), "Timed out waiting for the QGIS operation"


def exercise():
    assert Path(QgsApplication.qgisSettingsDirPath()).resolve().is_relative_to(root.parent)
    QgsSettings().remove("dhydro_tools/runtime")
    QgsSettings().remove("dhydro_tools/layer_tree")
    plugin_id = "dhydro_qgis"
    if os.environ.get("DHYDRO_QGIS_EXPECT_STARTUP") == "1":
        assert plugin_id in utils.plugins, "QGIS did not restore the enabled plugin at startup"
    elif plugin_id not in utils.plugins:
        assert utils.loadPlugin(plugin_id)
        assert utils.startPlugin(plugin_id)
    from dhydro_qgis import dialogs, project as layers, runtime
    from dhydro_qgis.layer_tree import DEFAULT_TREE

    plugin = utils.plugins[plugin_id]
    project = QgsProject.instance()
    notices, reports = [], []
    plugin._confirm = lambda text: True
    plugin._report = lambda title, report, error=None: reports.append((title, report, error))
    plugin.message = lambda text, **kwargs: notices.append(text)

    def select(node):
        plugin.view.setCurrentNode(node)
        assert plugin.view.currentNode() == node

    def run(action):
        plugin.actions[action].trigger()
        wait_until(lambda: not plugin.running)

    wait_until(lambda: plugin.ready or plugin.runtime_text != "Checking runtime…")
    assert plugin.ready, plugin.runtime_text
    assert plugin.runtime_info["protocol"] == 1
    mark("Runtime, toolbar and editable plugin loaded")
    assert not plugin.drop_handler.handleFileDrop(str(root / "unrelated.xml"))
    river = root / "River Model"
    assert plugin.drop_handler.handleFileDrop(str(river / "fm/DFM.mdu"))
    wait_until(lambda: not plugin.running)
    first = layers.find_model(project, river / "fm/gis")
    assert first is not None, (reports, notices)
    fm, = first.children()
    assert fm.name() == "fm-dfm"
    assert [n.name() for n in fm.children()] == ["observation points", "1d mesh", "branches", "2d mesh"]
    mesh = fm.findGroup("2d mesh")
    assert not mesh.itemVisibilityChecked() and mesh.isExpanded()
    assert [n.name() for n in mesh.children()] == ["1d2d links", "faces"]
    assert all(n.itemVisibilityChecked() for n in mesh.children())
    assert mesh.children()[1].layer().renderer().type() == "RuleRenderer"
    mark("MDU import and configured layer tree with embedded QML")
    assert plugin.drop_handler.handleFileDrop(str(root / "Other Model/dimr_config.xml"))
    wait_until(lambda: not plugin.running)
    other = layers.find_model(project, root / "Other Model/gis")
    assert other is not None, (reports, notices)
    assert len({n.name().casefold() for n in other.children()}) == 3
    assert other.children()[-1].name() == "components and exchanges"
    unrelated = project.addMapLayer(QgsVectorLayer("Point?crs=EPSG:28992", "background", "memory"), False)
    select(project.layerTreeRoot().addLayer(unrelated))
    assert not plugin.actions["Validate GIS export"].isEnabled()
    select(first)
    run("Validate GIS export")
    assert reports[-1][1]["status"] in ("current", "unverified"), reports
    saved = river / "fm/gis"
    plot_dir = saved / "plots"
    plot_dir.mkdir()
    (plot_dir / "sentinel.png").write_bytes(b"keep")
    run("Import results")
    assert reports[-1][1]["status"] == "no_result_maps", (reports, notices)
    assert (plot_dir / "sentinel.png").is_file()
    assert not layers.results_loaded(first)
    mark("DIMR multi-component import, model selection, validation and no-result rollback")
    shutil.copyfile(root / "completed_his.nc", river / "fm/out/DFM_his.nc")
    observations, = [n for n in fm.findLayers() if n.name() == "observation points"]
    select(observations)
    observations.layer().selectAll()
    plot_calls = []
    from dhydro_qgis import plugin as implementation

    original_show = implementation.show_plots
    with patch.object(implementation, "show_plots", side_effect=lambda *args: plot_calls.append(original_show(*args))):
        run("Plot selected objects")
    assert len(list(plot_dir.glob("*.png"))) == 3 and plot_calls, (reports, notices)
    plot_calls[0].close()
    # Ensure custom order and local visibility survive provider replacement.
    branch, = [n for n in fm.findLayers() if n.name() == "branches"]
    layer = branch.layer()
    layer.renderer().symbol().setColor(QColor("#795101"))
    copy = branch.clone()
    parent = branch.parent()
    parent.removeChildNode(branch)
    parent.insertChildNode(0, copy)
    mesh.children()[1].setItemVisibilityChecked(False)
    mesh.setExpanded(False)
    select(first)
    run("Import results")
    assert layers.results_loaded(first), (reports, notices)
    assert not plot_dir.exists()
    assert fm.children()[0].name() == "results"
    assert fm.children()[1].name() == "branches", [n.name() for n in fm.children()]
    assert fm.children()[1].layer().renderer().symbol().color().name() == "#795101", notices
    assert not mesh.isExpanded() and not mesh.children()[1].itemVisibilityChecked()
    assert other == layers.find_model(project, root / "Other Model/gis")
    mark("Plot dialog, partial batch, result generation and project settings after rebuild")
    external = project.addMapLayer(QgsVectorLayer(fm.children()[1].layer().source(), "external copy", "ogr"))
    select(first)
    run("Rebuild GIS export")
    assert "external copy" in notices[-1], notices
    project.removeMapLayer(external.id())
    package = saved / "model/fm-dfm.gpkg"
    script = ("$file = [IO.File]::Open($env:DHYDRO_TEST_PACKAGE, 'Open', 'Read', 'ReadWrite'); "
              "try { [Console]::WriteLine('ready'); [void][Console]::ReadLine() } finally { $file.Dispose() }")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    with subprocess.Popen([str(shell), "-NoProfile", "-Command", script],
                          env=dict(os.environ, DHYDRO_TEST_PACKAGE=str(package)),
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                          creationflags=subprocess.CREATE_NO_WINDOW) as lock:
        try:
            assert lock.stdout.readline().strip() == "ready"
            select(first)
            run("Rebuild GIS export")
            assert "Close the open GeoPackage" in str(reports[-1]), reports
            assert layers.managed_layers(first) and layers.results_loaded(first)
        finally:
            lock.stdin.close()
            lock.wait(timeout=10)
    # Persist custom state and exercise the offline opening and profile settings.
    project.setFileName(str(root / "inspection.qgz"))
    assert project.write()
    assert project.read(str(root / "inspection.qgz"))
    first = layers.find_model(project, saved)
    assert first is not None and layers.results_loaded(first)
    relocated = root / "Saved elsewhere" / "inspection.qgz"
    relocated.parent.mkdir()
    project.setFileName(str(relocated))
    assert project.write()
    assert project.read(str(relocated))
    assert layers.find_model(project, saved) is not None
    QgsSettings().setValue(runtime.SETTING, str(root / "missing.exe"))
    plugin.check_runtime()
    wait_until(lambda: plugin.runtime_text != "Checking runtime…")
    assert not plugin.ready
    detached = root / "Detached" / "gis"
    shutil.copytree(saved, detached)
    group = plugin.open_export(detached / "manifest.json")
    assert not layers.results_loaded(group)
    run("Import results")
    assert layers.results_loaded(group)
    dialog = dialogs.SettingsDialog(plugin)
    with patch.object(dialogs.QProcess, "startDetached", return_value=True) as start:
        dialog.edit_layout()
        profile_copy = dialogs.layout_file()
        assert profile_copy != DEFAULT_TREE and profile_copy.read_bytes() == DEFAULT_TREE.read_bytes()
        start.assert_called_once_with("notepad.exe", [str(profile_copy)])
        profile_copy.write_text(DEFAULT_TREE.read_text(encoding="utf-8").replace(
            '"branches",', '{ layer = "branches", name = "custom branches" },'), encoding="utf-8")
        assert plugin.open_export(detached / "manifest.json") == group
        assert all(n.name() != "custom branches" for n in group.findLayers())
        ids = [n.layerId() for n in group.findLayers()]
        project.removeMapLayers(ids)
        group.parent().removeChildNode(group)
        changed = plugin.open_export(detached / "manifest.json")
        assert any(n.name() == "custom branches" for n in changed.findLayers())
        dialog.default_layout()
        assert dialogs.layout_file() == DEFAULT_TREE and profile_copy.is_file()
    dialog.close()
    assert utils.unloadPlugin(plugin_id)
    assert utils.loadPlugin(plugin_id) and utils.startPlugin(plugin_id)
    mark("External duplicate rejected, projects reopened, offline results loaded, configuration edited and plugin reloaded")


def main():
    try:
        def qgis_error(kind, value, tb, message, **kwargs):
            mark(message + "\n" + "".join(traceback.format_exception(kind, value, tb)))

        with patch.object(utils, "showException", qgis_error):
            exercise()
        mark("PASS")
    except Exception:
        mark(traceback.format_exc())
    finally:
        QgsProject.instance().clear()
        QgsProject.instance().setDirty(False)
        QApplication.instance().exit(0)


mark("QGIS startup script loaded")
QTimer.singleShot(0, main)
