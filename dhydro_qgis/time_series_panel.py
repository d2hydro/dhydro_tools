"""Display the CLI's SVG time series in a reusable QGIS dock."""

from qgis.PyQt.QtCore import QSize, Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtSvg import QSvgWidget
from qgis.PyQt.QtWidgets import QDockWidget, QLabel, QPushButton, QTabWidget, QVBoxLayout, QWidget


class SvgPlot(QSvgWidget):
    def sizeHint(self):
        return QSize(520, 300)


class TimeSeriesPanel(QDockWidget):
    def __init__(self, parent):
        super().__init__("D-HYDRO Tools — Time series", parent)
        self.setObjectName("dhydroTimeSeriesPanel")
        self.setFeatures(self.DockWidgetClosable | self.DockWidgetMovable | self.DockWidgetFloatable)
        content = QWidget(self)
        layout = QVBoxLayout(content)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.details = QLabel()
        self.details.setTextFormat(Qt.PlainText)
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        self.folder = QPushButton("Open plot directory")
        self.folder.clicked.connect(self.open_directory)
        layout.addWidget(self.folder, alignment=Qt.AlignLeft)
        self.setWidget(content)
        self.set_plots(None, details="Select objects in a model layer to plot their time series.")

    def set_plots(self, directory, products=(), details=""):
        self.directory = directory
        self.products = []
        while self.tabs.count():
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            widget.deleteLater()
        messages = [details] if details else []
        for product in products:
            path = directory / product["path"]
            if path.resolve().parent != directory / "plots" or path.suffix != ".svg":
                messages.append(f"Expected an SVG in the plot directory: {product['path']}")
                continue
            plot = SvgPlot(str(path))
            if not plot.renderer().isValid():
                messages.append(f"Could not open {path.name}.")
                plot.deleteLater()
                continue
            plot.renderer().setAspectRatioMode(Qt.KeepAspectRatio)
            obj = product["object"]
            label = next((str(obj[k]) for k in ("station", "structure", "face_id", "node_id", "source_index")
                          if k in obj), path.stem)
            self.tabs.addTab(plot, label)
            self.products.append(product)
        self.tabs.setVisible(self.tabs.count() > 0)
        self.details.setText("\n\n".join(messages))
        self.details.setVisible(bool(messages))
        self.folder.setEnabled(directory is not None and (directory / "plots").is_dir())

    def open_directory(self):
        if self.directory is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.directory / "plots")))
