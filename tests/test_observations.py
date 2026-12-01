import sqlite3
import unittest
from contextlib import closing
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from pyogrio import read_dataframe
from test_export import write_network

from dhydro_tools import Model, export_fm_model

_HEADER = "[General]\nfileVersion = 2.00\nfileType = obsPoints\n"


class ObservationExportTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.mdu = self.root / "model.mdu"
        write_network(self.root / "network.nc", explicit_xy=True)

    def test_export_observation_points_from_ini_and_xyn(self):
        config = self.root / "inputs"
        config.mkdir()
        (config / "stations.ini").write_text(_HEADER + """
[ObservationPoint]
name = On the bend
branchId = bend
chainage = 100

[ObservationPoint]
name = On the floodplain
locationType = 2d
x = 5.25
y = 6.75
""", encoding="utf-8")
        (config / "stations.xyn").write_text("2 3 'Legacy station'\n", encoding="utf-8")
        self.write_mdu(r"inputs\stations.ini inputs/stations.xyn")

        model = Model.read(self.mdu)
        points = model.observation_points
        self.assertEqual(points.name.tolist(), ["On the bend", "On the floodplain", "Legacy station"])
        self.assertEqual(points.geometry.x.tolist(), [10.0, 5.25, 2.0])
        self.assertEqual(points.geometry.y.tolist(), [40.0, 6.75, 3.0])
        self.assertEqual(points.loc[0, ["branch_id", "chainage", "chainage_units"]].tolist(),
                         ["bend", 100.0, "m"])
        self.assertEqual(points.location_type.iloc[:2].tolist(), ["1d", "2d"])
        self.assertEqual(points.crs.to_epsg(), 28992)

        points.loc[0, "name"] = "Temporary label"
        output = model.to_geopackage(self.root / "model.gpkg")
        direct = export_fm_model(self.mdu, self.root / "direct.gpkg")
        for path in (output, direct):
            exported = read_dataframe(path, layer="observation_points")
            self.assertEqual(exported.name[0], "On the bend")
            self.assertEqual(exported.geometry.to_wkt().tolist(), points.geometry.to_wkt().tolist())
            with closing(sqlite3.connect(path)) as db:
                style, = db.execute(
                    "SELECT styleQML FROM layer_styles WHERE f_table_name = 'observation_points' AND useAsDefault = 1"
                ).fetchone()
            self.assertEqual(
                style, files("dhydro_tools").joinpath("styles/observation_points.qml").read_text(encoding="utf-8"),
            )

    def test_invalid_branch_reference_names_the_observation_point(self):
        (self.root / "invalid.ini").write_text(
            _HEADER + "\n[ObservationPoint]\nname = Broken station\nbranchId = missing\nchainage = 10\n",
            encoding="utf-8",
        )
        self.write_mdu("invalid.ini")
        with self.assertRaisesRegex(ValueError, "Broken station.*invalid.ini.*unknown branch 'missing'"):
            Model.read(self.mdu)

    def test_empty_observation_table_without_obsfile(self):
        self.write_mdu("")
        points = Model.read(self.mdu).observation_points
        self.assertTrue(points.empty)
        self.assertEqual(points.crs.to_epsg(), 28992)

    def write_mdu(self, references):
        self.mdu.write_text(
            f"[Geometry]\nnetFile = network.nc\n[Output]\nobsFile = {references}\n",
            encoding="utf-8",
        )
