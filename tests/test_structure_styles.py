import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from shapely.geometry import LineString, Point

from dhydro_tools._geopackage import write_geopackage


class StructureStyleTest(unittest.TestCase):
    def test_embedded_symbols_match_point_and_line_palette(self):
        palette = {
            "culvert": ("0,112,113", ("rectangle",), (255,)),
            "orifice": ("26,89,167", ("square",), (0,)),
            "pump": ("135,64,156", ("circle", "circle"), (0, 255)),
            "weir": ("213,100,24", ("triangle",), (255,)),
            "bridge": ("152,87,38", ("half_arc",), (0,)),
            "compound": ("100,116,139", ("square", "square"), (0, 0)),
        }
        structures = {
            kind: [
                {"id": f"{kind}_point", "type": kind, "geometry": Point(0, 0)},
                {"id": f"{kind}_line", "type": kind, "geometry": LineString([(0, 0), (1, 0)])},
            ]
            for kind in palette
        }
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "structures.gpkg"
            write_geopackage(path, {}, [], structures, crs="EPSG:28992")
            with closing(sqlite3.connect(path)) as database:
                embedded = dict(database.execute(
                    "SELECT f_table_name, styleQML FROM layer_styles WHERE useAsDefault = 1"
                ))

        for kind, (rgb, shapes, opacities) in palette.items():
            with self.subTest(kind=kind):
                point = ET.fromstring(embedded[f"structures_{kind}"])
                line = ET.fromstring(embedded[f"structures_{kind}_lines"])
                line_color = line.find(".//Option[@name='line_color']")
                self.assertEqual(line_color.get("value"), f"{rgb},255")
                layers = point.findall(".//symbol/layer")
                self.assertEqual(len(layers), len(shapes))
                for layer, shape, opacity in zip(layers, shapes, opacities, strict=True):
                    options = {item.get("name"): item.get("value") for item in layer.findall("Option/Option")}
                    self.assertIn(layer.get("class"), {"EllipseMarker", "SimpleMarker"})
                    self.assertEqual(options.get("symbol_name", options.get("name")), shape)
                    self.assertEqual(options["color"], f"{rgb},{opacity}")
                    if opacity == 0:
                        self.assertEqual(options["outline_color"], f"{rgb},255")
                        self.assertEqual(options["outline_width"], "0.25")
                        self.assertEqual(options["outline_width_unit"], "MM")
