"""Manage profile settings and show CLI reports in native Qt dialogs."""

import shutil
from pathlib import Path

from qgis.PyQt.QtCore import QProcess, Qt
from qgis.PyQt.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QMessageBox,
    QPushButton,
)
from qgis.core import QgsApplication, QgsSettings

from . import runtime
from .layer_tree import DEFAULT_TREE, read_layout

LAYOUT_SETTING = "dhydro_tools/layer_tree"


def layout_file():
    configured = QgsSettings().value(LAYOUT_SETTING, "", type=str)
    return Path(configured) if configured else DEFAULT_TREE


def diagnostic_text(report):
    lines = []
    for item in report.get("diagnostics", []):
        context = " · ".join(str(item[key]) for key in ("component", "source", "layer") if item.get(key))
        obj = item.get("object")
        if isinstance(obj, dict):
            context = " · ".join(str(value) for key, value in obj.items() if key != "source_sha256")
        message = item.get("message", item.get("code", ""))
        lines.append(f"{context}\n{message}" if context else message)
    return "\n\n".join(lines)


def _show_file(parent, title, initial, filter_string):
    filename, _ = QFileDialog.getOpenFileName(parent, title, str(initial), filter_string)
    return Path(filename).resolve() if filename else None


class SettingsDialog(QDialog):
    def __init__(self, plugin, *, runtime_only=False):
        super().__init__(plugin.iface.mainWindow())
        self.plugin = plugin
        self.setWindowTitle("D-HYDRO Tools — " + ("Runtime" if runtime_only else "Settings"))
        form = QFormLayout(self)
        self.runtime_path = QLabel()
        self.runtime_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.runtime_status = QLabel()
        self.runtime_status.setTextFormat(Qt.PlainText)
        self.runtime_status.setWordWrap(True)
        self.runtime_status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addRow("Runtime", self.runtime_path)
        form.addRow("Status", self.runtime_status)
        self._buttons(form, ("Choose runtime…", self.choose_runtime),
                      ("Use default", self.default_runtime), ("Check again", self.plugin.check_runtime))
        self.config_path = QLabel()
        self.config_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if not runtime_only:
            form.addRow("Layer tree", self.config_path)
            self._buttons(form, ("Choose file…", self.choose_layout), ("Edit configuration…", self.edit_layout),
                          ("Use default", self.default_layout))
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.close)
        form.addRow(close)
        self.refresh()

    @staticmethod
    def _buttons(form, *actions):
        row = QDialogButtonBox()
        for label, callback in actions:
            button = row.addButton(label, QDialogButtonBox.ActionRole)
            button.clicked.connect(callback)
        form.addRow(row)

    def refresh(self):
        self.runtime_path.setText(str(runtime.executable()))
        self.config_path.setText(str(layout_file()))
        info = self.plugin.runtime_info
        status = self.plugin.runtime_text
        if info and "version" in info:
            status += f"\nVersion {info['version']} · Git {info['commit']}"
            if info.get("dirty"):
                status += " (local changes)"
        self.runtime_status.setText(status)

    def choose_runtime(self):
        filename = _show_file(self, "Choose dhydro-gis", runtime.executable(), "Executable (*.exe)")
        if filename:
            QgsSettings().setValue(runtime.SETTING, str(filename))
            self.plugin.check_runtime()

    def default_runtime(self):
        QgsSettings().remove(runtime.SETTING)
        self.plugin.check_runtime()

    def choose_layout(self):
        filename = _show_file(self, "Choose the layer tree configuration", layout_file(), "TOML (*.toml)")
        if filename:
            # Keep the choice editable even when a file needs to be corrected.
            QgsSettings().setValue(LAYOUT_SETTING, str(filename))
            self.refresh()
            try:
                read_layout(filename)
            except ValueError as error:
                QMessageBox.warning(self, self.windowTitle(), str(error))

    def edit_layout(self):
        path = layout_file()
        try:
            if path == DEFAULT_TREE:
                path = Path(QgsApplication.qgisSettingsDirPath()) / "dhydro_tools" / "layer_tree.toml"
                path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with path.open("xb") as destination, DEFAULT_TREE.open("rb") as source:
                        shutil.copyfileobj(source, destination)
                except FileExistsError:
                    pass
                QgsSettings().setValue(LAYOUT_SETTING, str(path))
                self.refresh()
            if not QProcess.startDetached("notepad.exe", [str(path)]):
                raise OSError("Could not start Windows Notepad")
        except OSError as error:
            QMessageBox.warning(self, self.windowTitle(), str(error))

    def default_layout(self):
        QgsSettings().remove(LAYOUT_SETTING)
        self.refresh()


def show_plots(parent, directory, products, details):
    from qgis.PyQt.QtCore import QUrl
    from qgis.PyQt.QtGui import QDesktopServices, QPixmap
    from qgis.PyQt.QtWidgets import QScrollArea, QTabWidget, QVBoxLayout

    dialog = QDialog(parent)
    dialog.setWindowTitle("D-HYDRO Tools — Time series")
    layout = QVBoxLayout(dialog)
    tabs = QTabWidget()
    for product in products:
        path = directory / product["path"]
        if path.resolve().parent != directory / "plots" or path.suffix != ".png":
            continue
        image = QLabel()
        image.setPixmap(QPixmap(str(path)))
        area = QScrollArea()
        area.setWidget(image)
        obj = product["object"]
        name = next((str(obj[k]) for k in ("station", "structure", "face_id", "node_id", "source_index")
                     if k in obj), path.stem)
        tabs.addTab(area, name)
    layout.addWidget(tabs)
    if details:
        label = QLabel(details)
        label.setTextFormat(Qt.PlainText)
        label.setWordWrap(True)
        layout.addWidget(label)
    buttons = QDialogButtonBox(QDialogButtonBox.Close)
    folder = QPushButton("Open plot directory")
    buttons.addButton(folder, QDialogButtonBox.ActionRole)
    folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory / "plots"))))
    buttons.rejected.connect(dialog.close)
    layout.addWidget(buttons)
    dialog.resize(850, 620)
    dialog.setAttribute(Qt.WA_DeleteOnClose)
    dialog.show()
    return dialog
