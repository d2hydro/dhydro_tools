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
            "culvert": ("0,112,113,255", [("circle", "255,255,255,255", "0,140,0,255", "0.6")]),
            "orifice": ("26,89,167,255", [("square", "255,255,255,255", "26,89,167,255", "0.7")]),
            "pump": ("135,64,156,255", [
                ("circle", "255,255,255,255", "227,26,199,255", "0.4"),
                ("cross_fill", "227,26,200,255", "227,26,192,255", "0.2"),
            ]),
            "weir": ("213,100,24,255", [("triangle", "255,255,255,255", "255,127,0,255", "0.5")]),
            "bridge": ("152,87,38,255", [("half_arc", "152,87,38,0", "152,87,38,255", "0.8")]),
            "compound": ("100,116,139,255", [
                ("square", "100,116,139,0", "0,0,0,255", "0.2"),
                ("square", "100,116,139,0", "0,0,0,255", "0.2"),
            ]),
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

        for kind, (line_rgba, markers) in palette.items():
            with self.subTest(kind=kind):
                point = ET.fromstring(embedded[f"structures_{kind}"])
                line = ET.fromstring(embedded[f"structures_{kind}_lines"])
                line_color = line.find(".//Option[@name='line_color']")
                self.assertEqual(line_color.get("value"), line_rgba)
                layers = point.findall("./renderer-v2/symbols/symbol/layer")
                self.assertEqual(len(layers), len(markers))
                for layer, (shape, fill, outline, width) in zip(layers, markers, strict=True):
                    options = {item.get("name"): item.get("value") for item in layer.findall("Option/Option")}
                    self.assertEqual(layer.get("class"), "SimpleMarker")
                    self.assertEqual(options["name"], shape)
                    self.assertEqual(",".join(options["color"].split(",")[:4]), fill)
                    self.assertEqual(",".join(options["outline_color"].split(",")[:4]), outline)
                    self.assertEqual(options["outline_width"], width)
                    self.assertEqual(options["outline_width_unit"], "MM")
