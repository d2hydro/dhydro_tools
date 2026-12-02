"""Connect the D-HYDRO GIS workflow to the QGIS toolbar."""

import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QRect, Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter
from qgis.PyQt.QtWidgets import QAction, QFileDialog, QMenu, QMessageBox, QToolButton
from qgis.core import QgsCoordinateTransform, QgsCsException, QgsProject, QgsRectangle, QgsVariantUtils
from qgis.gui import QgsCustomDropHandler, QgsProjectionSelectionDialog

from . import project as layers
from . import runtime
from .catalog import has_result_maps, plot_selection, read_catalog
from .dialogs import SettingsDialog, diagnostic_text, layout_file, show_plots
from .layer_tree import build_tree, layer_key, product_role, read_layout

TITLE = "D-HYDRO Tools"
ICON = Path(__file__).with_name("icon.svg")


class ModelDropHandler(QgsCustomDropHandler):
    def __init__(self, plugin):
        super().__init__()
        self.plugin = plugin

    def handleFileDrop(self, file):
        path = Path(file)
        if path.suffix.lower() == ".xml":
            try:
                with path.open("rb") as stream:
                    _, root = next(ElementTree.iterparse(stream, events=("start",)))
                    if root.tag not in ("dimrConfig", "{http://schemas.deltares.nl/dimr}dimrConfig"):
                        return False
            except (OSError, ElementTree.ParseError, StopIteration):
                return False
        elif path.suffix.lower() != ".mdu":
            return False
        self.plugin._guard(lambda: self.plugin.open_model(path))
        return True


class DHydroPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.project = QgsProject.instance()
        self.view = iface.layerTreeView()
        self.actions = {}
        self.running = set()
        self.dialog = None
        self.runtime_info = None
        self.runtime_text = "Checking runtime…"
        self._probe = 0
        self._project_revision = 0
        self._startup_pending = False
        self.active = False

    def initGui(self):
        self.active = True
        self.button = QToolButton()
        self.button.setObjectName("dhydroToolsButton")
        self.button.setText(TITLE)
        self.button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.button.setPopupMode(QToolButton.InstantPopup)
        self.menu = QMenu(self.button)
        self.menu.setToolTipsVisible(True)
        self.button.setMenu(self.menu)
        self.menu.aboutToShow.connect(self.update_actions)
        for label, callback in (
            ("Open D-HYDRO model", self.open_model),
            ("Open GIS export", self.open_export),
            ("Validate GIS export", self.validate),
            ("Rebuild GIS export", self.rebuild),
            ("Import results", self.import_results),
            ("Plot selected objects", self.plot),
            ("Runtime", lambda: self.settings(runtime_only=True)),
            ("Settings", self.settings),
            ("About D-HYDRO Tools", self.about),
        ):
            action = QAction(label, self.menu)
            action.triggered.connect(lambda checked=False, run=callback: self._guard(run))
            self.menu.addAction(action)
            self.actions[label] = action
        self.toolbar_action = self.iface.addToolBarWidget(self.button)
        self.drop_handler = ModelDropHandler(self)
        self.iface.registerCustomDropHandler(self.drop_handler)
        self.selection = self.view.selectionModel()
        self.selection.currentChanged.connect(self.update_actions)
        self.project.cleared.connect(self._project_changed)
        self.project.fileNameChanged.connect(self._save_manifest_paths)
        if self.iface.mainWindow().isVisible():
            self.check_runtime()
        else:
            # QGIS processes Qt events while it restores plugins. A completed
            # runtime process must not call into QGIS during that startup phase.
            self._startup_pending = True
            self._runtime_status(None, self.runtime_text, None)
            self.iface.initializationCompleted.connect(self._start_runtime)

    def _start_runtime(self):
        self.iface.initializationCompleted.disconnect(self._start_runtime)
        self._startup_pending = False
        self.check_runtime()

    def unload(self):
        self.active = False
        if self._startup_pending:
            self.iface.initializationCompleted.disconnect(self._start_runtime)
            self._startup_pending = False
        self.selection.currentChanged.disconnect(self.update_actions)
        self.project.cleared.disconnect(self._project_changed)
        self.project.fileNameChanged.disconnect(self._save_manifest_paths)
        self.iface.unregisterCustomDropHandler(self.drop_handler)
        self.iface.removeToolBarIcon(self.toolbar_action)
        self.toolbar_action.deleteLater()
        if self.dialog is not None:
            self.dialog.close()

    def _project_changed(self):
        self._project_revision += 1
        self.update_actions()

    def _save_manifest_paths(self):
        layers.save_manifest_paths(self.project)

    def _guard(self, operation):
        try:
            operation()
        except (OSError, ValueError, KeyError) as error:
            self.message(str(error), warning=True)

    def message(self, message, *, warning=False):
        if self.active:
            bar = self.iface.messageBar()
            show = bar.pushWarning if warning else bar.pushSuccess
            show(TITLE, message)

    @property
    def ready(self):
        return self.runtime_info is not None

    def check_runtime(self):
        self._probe += 1
        request = self._probe
        self._runtime_status(None, "Checking runtime…", None)

        def finish(report, code, error):
            if request != self._probe or not self.active:
                return
            if error is None and code == 0 and report.get("status") == "ready" and report.get("protocol") == 1:
                capabilities = report.get("capabilities")
                if (isinstance(capabilities, list) and all(isinstance(item, str) for item in capabilities)
                        and runtime.CAPABILITIES <= set(capabilities)
                        and isinstance(report.get("version"), str)
                        and re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", str(report.get("commit")))):
                    self._runtime_status(report, "Runtime ready", True)
                    return
            message = error or diagnostic_text(report or {}) or "Incompatible D-HYDRO Tools runtime."
            self._runtime_status(None, message, False)

        try:
            runtime.start(["runtime"], finish, timeout=15000)
        except (OSError, ValueError, RuntimeError) as error:
            finish(None, -1, str(error))

    def _runtime_status(self, info, message, state):
        self.runtime_info = info
        self.runtime_text = message
        pixmap = QIcon(str(ICON)).pixmap(24, 24)
        glyph = "✓" if state is True else "!" if state is False else "…"
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        color = "#267447" if state is True else "#a94c08" if state is False else "#606060"
        painter.setBrush(QColor(color))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(11, 11, 13, 13)
        painter.setPen(QColor("white"))
        font = painter.font()
        font.setPixelSize(10)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(QRect(11, 11, 13, 13), Qt.AlignCenter, glyph)
        painter.end()
        icon = QIcon(pixmap)
        self.button.setIcon(icon)
        self.button.setToolTip(message)
        self.actions["Runtime"].setIcon(icon)
        self.actions["Runtime"].setText("Runtime")
        self.actions["Runtime"].setStatusTip(message)
        self.actions["Runtime"].setToolTip(message)
        if self.dialog is not None:
            self.dialog.refresh()
        self.update_actions()

    def target(self):
        node = self.view.currentNode()
        if hasattr(node, "layer") and not node.customProperty(layers.LAYER):
            return None, None
        group = layers.model_group(node)
        return (group, layers.export_directory(self.project, group)) if group is not None else (None, None)

    def update_actions(self, *args):
        if not self.active:
            return
        group, directory = self.target()
        available = group is not None and directory not in self.running
        self.actions["Open D-HYDRO model"].setEnabled(self.ready)
        for name in ("Validate GIS export", "Rebuild GIS export", "Plot selected objects"):
            self.actions[name].setEnabled(self.ready and available)
        self.actions["Plot selected objects"].setEnabled(self.ready and available and self._active_node() is not None)
        self.actions["Import results"].setEnabled(available)

    def _active_node(self):
        node = self.view.currentNode()
        if node is not None and node.customProperty(layers.LAYER) and hasattr(node, "layer"):
            return node
        return None

    def settings(self, *, runtime_only=False):
        self.dialog = SettingsDialog(self, runtime_only=runtime_only)
        self.dialog.exec()
        self.dialog.deleteLater()
        self.dialog = None

    def about(self):
        QMessageBox.about(self.iface.mainWindow(), TITLE,
                          "<p>D-HYDRO Tools is developed independently by D2Hydro. "
                          "It is not an official Deltares product.</p>"
                          "<p>Credits to Deltares for D-HYDRO and Ribasim.</p>"
                          '<p><a href="https://github.com/d2hydro/dhydro_tools">Repository</a> · '
                          '<a href="https://github.com/d2hydro/dhydro_tools/issues">Issue tracker</a></p>')

    def _run(self, arguments, directory, callback, *, cleanup=None, restore_on_unload=False):
        if directory in self.running:
            raise ValueError(f"An operation is already running for {directory}.")
        revision = self._project_revision
        self.running.add(directory)
        self.update_actions()
        title = arguments[0].capitalize()
        window = self.iface.mainWindow()
        window.statusBar().showMessage(f"{TITLE} · {title}…")

        def progress(message):
            if self.active and revision == self._project_revision:
                window.statusBar().showMessage(f"{TITLE} · {message}")

        def finish(report, code, error):
            self.running.discard(directory)
            if cleanup:
                cleanup()
            if self.active and revision == self._project_revision:
                window.statusBar().clearMessage()
                self.update_actions()
            if (self.active or restore_on_unload) and revision == self._project_revision:
                self._guard(lambda: callback(report or {}, code, error))

        try:
            runtime.start(arguments, finish, progress=progress)
        except (OSError, ValueError, RuntimeError) as error:
            finish(None, -1, str(error))

    def _report(self, title, report, error=None):
        status = report.get("status", "complete").replace("_", " ").capitalize()
        box = QMessageBox(self.iface.mainWindow())
        box.setWindowTitle(f"{TITLE} — {title}")
        box.setTextFormat(Qt.PlainText)
        box.setIcon(QMessageBox.Warning if error or status == "Invalid" else QMessageBox.Information)
        box.setText(error or status)
        details = diagnostic_text(report)
        if details:
            box.setDetailedText(details)
        box.setAttribute(Qt.WA_DeleteOnClose)
        box.show()

    def _confirm(self, text):
        return QMessageBox.question(self.iface.mainWindow(), TITLE, text) == QMessageBox.Yes

    def _config(self):
        return read_layout(layout_file())

    def open_model(self, path=None, destination=None):
        if not self.ready:
            self.message("A working runtime is required to open a D-HYDRO model.", warning=True)
            return
        if path is None:
            name, _ = QFileDialog.getOpenFileName(self.iface.mainWindow(), "Open D-HYDRO model",
                                                  "", "D-HYDRO models (*.mdu *.xml)")
            if not name:
                return
            path = Path(name)
        path = Path(path).resolve()
        self._config()
        arguments = ["locate", path] + ([destination] if destination else [])

        def located(report, code, error):
            state = report.get("status")
            if error or state not in {"existing", "available", "occupied", "ambiguous"}:
                self._report("Open model", report, error)
            elif state == "existing":
                self.open_export(Path(report["manifest"]))
            elif state in {"occupied", "ambiguous"}:
                if self._confirm(diagnostic_text(report) + "\n\nChoose a different export directory?"):
                    parent = QFileDialog.getExistingDirectory(self.iface.mainWindow(), "Choose parent directory")
                    if parent:
                        from qgis.PyQt.QtWidgets import QInputDialog

                        name, ok = QInputDialog.getText(self.iface.mainWindow(), "Export directory",
                                                        "New directory name", text="gis")
                        if ok and name and Path(name).name == name and name not in {".", ".."}:
                            self.open_model(path, Path(parent) / name)
            elif self._confirm(f"Export the schematisation to {report['directory']}?"):
                self._export(path, Path(report["directory"]))

        self._run(arguments, path, located)

    def _export(self, path, directory, crs=None):
        arguments = ["export", path, directory] + (["--crs", crs] if crs else [])

        def exported(report, code, error):
            if not error and code == 0:
                self.open_export(directory / "manifest.json")
            elif not crs and "source CRS is unknown" in diagnostic_text(report):
                dialog = QgsProjectionSelectionDialog(self.iface.mainWindow())
                dialog.setMessage("Select the coordinate reference system used by the source model.")
                if dialog.exec() and dialog.crs().isValid():
                    self._export(path, directory, dialog.crs().authid() or dialog.crs().toWkt())
            else:
                self._report("Export", report, error)

        self._run(arguments, directory, exported)

    def open_export(self, path=None):
        if path is None:
            name, _ = QFileDialog.getOpenFileName(self.iface.mainWindow(), "Open GIS export", "", "Manifest (manifest.json)")
            if not name:
                return
            path = Path(name)
        directory = Path(path).resolve().parent
        config = self._config()
        group = layers.find_model(self.project, directory)
        if group is None:
            manifest = read_catalog(directory)
            tree = build_tree(config, manifest, directory)
            if not tree.children:
                raise ValueError(f"No available layers match {layout_file()}.")
            first = not self.project.mapLayers()
            group = layers.add_layers(self.project, directory, tree)
            layers.add_relations(self.project, directory, group, manifest)
            if first:
                self._zoom(group)
        self.view.setCurrentNode(group)
        return group

    def _zoom(self, group):
        canvas = self.iface.mapCanvas()
        extent = QgsRectangle()
        for node in group.findLayers():
            layer = node.layer()
            if layer.isSpatial() and layer.crs().isValid():
                transform = QgsCoordinateTransform(layer.crs(), canvas.mapSettings().destinationCrs(), self.project)
                try:
                    extent.combineExtentWith(transform.transformBoundingBox(layer.extent()))
                except QgsCsException:
                    continue
        if not extent.isEmpty():
            extent.scale(1.05)
            canvas.setExtent(extent)
            canvas.refresh()

    def validate(self):
        _, directory = self.target()
        self._run(["validate", directory], directory,
                  lambda report, code, error: self._report("Validation", report, error))

    def import_results(self):
        group, directory = self.target()
        config, manifest = self._config(), read_catalog(directory)
        if not has_result_maps(manifest):
            if not self.ready:
                self.message("A working runtime is required to build result maps.", warning=True)
                return
            self.rebuild(results=True)
            return
        tree = build_tree(config, manifest, directory, results=True)
        layers.add_layers(self.project, directory, tree, group, include=lambda item: product_role(item) == "results")
        layers.add_relations(self.project, directory, group, manifest)
        if not layers.results_loaded(group):
            self.message(f"No result layers match {layout_file()}.", warning=True)
        elif manifest.get("diagnostics"):
            self._report("Result maps", {"status": "results loaded", "diagnostics": manifest["diagnostics"]})
        else:
            self.message("Result maps loaded.")

    def rebuild(self, *, results=False):
        group, directory = self.target()
        if directory in self.running:
            raise ValueError(f"An operation is already running for {directory}.")
        config, previous = self._config(), read_catalog(directory, require_files=False)
        blocker = layers.rebuild_blocker(self.project, group, directory, previous)
        if blocker:
            raise ValueError(blocker)
        action = "Rebuild with result maps" if results else "Rebuild GIS export"
        if not self._confirm(f"{action} in {directory}?\n\n"
                             "The managed layers will close temporarily. A successful rebuild clears gis/plots."):
            return
        show_results = results or layers.results_loaded(group)
        old_keys = {layer_key(layer) for layer in previous["layers"]}
        states = layers.detach_layers(self.project, group)

        def rebuilt(report, code, error):
            if sip.isdeleted(group) or group.parent() is None:
                return
            success = not error and code == 0
            if (directory / ".dhydro-previous").exists():
                self.message("Publication was interrupted. Run dhydro-gis rebuild to recover.", warning=True)
                return
            manifest = read_catalog(directory) if success else previous
            notices = layers.restore_layers(self.project, group, directory, manifest, states)
            if success:
                tree = build_tree(config, manifest, directory, results=show_results)

                def include(record):
                    return layer_key(record) not in old_keys or results and product_role(record) == "results"

                layers.add_layers(self.project, directory, tree, group, include=include)
                layers.remove_empty_groups(group)
            layers.add_relations(self.project, directory, group, manifest)
            for notice in notices:
                self.message(notice, warning=True)
            if self.active and (error or report.get("diagnostics")):
                self._report(action, report, error)
            elif success:
                self.message("GIS export rebuilt.")

        arguments = ["rebuild", directory] + (["--results"] if results else [])
        self._run(arguments, directory, rebuilt, restore_on_unload=True)

    def plot(self):
        _, directory = self.target()
        node = self._active_node()
        manifest = read_catalog(directory)
        record = next((item for item in manifest["layers"] if item["id"] == node.customProperty(layers.LAYER)), {})
        selector = record.get("plot_selector")
        if not selector:
            raise ValueError("This layer has no plot selector. Rebuild older exports to add available selectors.")
        layer = node.layer()
        if not layer.selectedFeatureCount():
            raise ValueError("Select objects in the active layer first.")
        objects, issues = [], []
        fields = selector["id_fields"].values() if "id_fields" in selector else selector["row_fields"]
        for feature in layer.getSelectedFeatures():
            try:
                values = {key: None if QgsVariantUtils.isNull(feature[key]) else feature[key] for key in fields}
                objects.append(plot_selection(selector, values))
            except (ValueError, KeyError) as error:
                issues.append({"message": f"{layer.name()} · feature {feature.id()}\n{error}"})
        if not objects:
            self._report("Time series", {"status": "no eligible objects", "diagnostics": issues})
            return
        temp = TemporaryDirectory(prefix="dhydro-selection-")
        path = Path(temp.name) / "selection.json"
        path.write_text(json.dumps(objects), encoding="utf-8")

        def plotted(report, code, error):
            report["diagnostics"] = issues + report.get("diagnostics", [])
            if report.get("products"):
                show_plots(self.iface.mainWindow(), directory, report["products"], diagnostic_text(report))
            else:
                self._report("Time series", report, error)

        self._run(["plot", directory, "--objects", path], directory, plotted, cleanup=temp.cleanup)
