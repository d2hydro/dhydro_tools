import io
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path

from netCDF4 import Dataset
from test_export import write_mesh2d

from dhydro_tools import gis
from dhydro_tools._gis_cli import main


class GISFaceRelationTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.mdu = self.root / "River.mdu"
        self.mdu.write_text("[Geometry]\nnetFile=network.nc\n[Output]\nOutputDir=.\n")
        self.network = self.root / "network.nc"
        self.result = self.root / "River_fou.nc"
        self.out = self.root / "gis"
        write_mesh2d(self.network)
        shutil.copyfile(self.network, self.result)
        with Dataset(self.result, "a") as data:
            data["mesh2d_face_nodes"][:] = [[10, 9, 8, -999], [2, 1, 3, -999], [6, 5, 4, 7]]
            data.renameVariable("mesh2d_face_id", "unused_names")
            data["mesh2d_face_global_id"][:] = [10, 40, 20]
            var = data.createVariable("mesh2d_fourier002_max", "f8", ("faces",))
            var.setncatts(dict(mesh="mesh2d", location="face", standard_name="sea_water_speed", units="m/s"))
            var[:] = [3., 1., 2.]

    def links(self):
        doc = gis.export(self.mdu, self.out, results=True)
        layer = next(layer for layer in doc["layers"] if layer["name"] == "fou_maximum_velocity_2d_faces")
        with closing(sqlite3.connect(self.out / layer["product"])) as db:
            links = db.execute("SELECT model_face_index FROM fou_maximum_velocity_2d_faces ORDER BY source_index")
            return [r[0] for r in links], layer, doc["diagnostics"]

    def test_exact_polygons_after_reordering_and_reversing_rings(self):
        for path in (self.network, self.result):
            with Dataset(path, "a") as data:
                data.renameVariable("mesh2d_face_global_id", "unused_numbers")
        links, layer, issues = self.links()
        self.assertEqual(links, [2, 0, 1])
        self.assertEqual(layer["face_matching"]["matched_by"]["polygon"], 3)
        self.assertEqual(layer["relations"][0]["from_fields"], ["model_face_index"])
        self.assertEqual(layer["relations"][0]["to_fields"], ["source_index"])
        self.assertNotIn("unresolved_object", [i["code"] for i in issues])

    def test_global_ids_preserve_integer_precision(self):
        huge = 2 ** 53
        for path, numbers in ((self.network, [huge, huge + 1, huge + 2]),
                              (self.result, [huge + 2, huge, huge + 1])):
            with Dataset(path, "a") as data:
                data["mesh2d_face_global_id"][:] = numbers
        links, layer, _ = self.links()
        self.assertEqual(links, [2, 0, 1])
        self.assertEqual(layer["relations"][0]["from_fields"], ["global_id"])
        self.assertEqual(layer["face_matching"]["matched_by"]["global_id"], 3)

    def test_missing_unmatched_non_unique_and_conflicting_keys(self):
        with Dataset(self.network, "a") as data:
            data["mesh2d_face_global_id"][:] = [10, 10, 20]
        with Dataset(self.result, "a") as data:
            data["mesh2d_face_global_id"][:] = [99, 10, 10]
            # Two result rows claim the exact same polygon. The other polygon
            # has a unique counterpart whose populated global ID contradicts it.
            data["mesh2d_face_nodes"][1] = data["mesh2d_face_nodes"][2]
        links, layer, issues = self.links()
        self.assertEqual(links, [None, None, None])
        stats = layer["face_matching"]
        self.assertEqual(stats["conflicting"], 1)
        self.assertEqual(stats["keys"]["element_id"]["result_missing"], 3)
        self.assertEqual(stats["keys"]["global_id"]["result_without_counterpart"], 1)
        self.assertEqual(stats["keys"]["global_id"]["model_non_unique"], 2)
        self.assertEqual(stats["keys"]["global_id"]["result_non_unique"], 2)
        self.assertEqual(stats["keys"]["polygon"]["result_non_unique"], 2)
        issue = next(i for i in issues if i["code"] == "unresolved_object")
        self.assertEqual((issue["component"], issue["source"], issue["model_source"]),
                         ("River", "River_fou.nc", "network.nc"))
        self.assertEqual(layer["relations"], [])

    def test_partial_relation_keeps_proven_pairs_and_marks_conflicting_ids(self):
        with Dataset(self.result, "a") as data:
            data.renameVariable("unused_names", "mesh2d_face_id")
            ids = data["mesh2d_face_id"]
            original = ids[:]
            ids[0] = original[2]
            ids[1] = b"x"  # Populated name contradicts the proposed global ID match.
            ids[2] = b" "
        links, layer, issues = self.links()
        self.assertEqual(links, [2, None, 1])
        self.assertEqual(layer["face_matching"]["matched_by"], {"element_id": 1, "global_id": 1, "polygon": 0})
        self.assertEqual(layer["face_matching"]["conflicting"], 1)
        self.assertEqual(layer["relations"][0]["from_fields"], ["model_face_index"])
        self.assertIn("source_conflict", [i.get("category") for i in issues])

    def test_coordinates_require_common_crs_and_exact_vertices(self):
        for changed in ("crs", "vertices"):
            with self.subTest(changed=changed):
                with Dataset(self.result, "a") as data:
                    if changed == "crs":
                        data.renameVariable("mesh2d_face_global_id", "unused_numbers")
                        data["mesh2d_crs"].epsg = 3857
                    else:
                        data["mesh2d_crs"].epsg = 28992
                        data["mesh2d_node_x"][:] += 1e-8
                links, layer, _ = self.links()
                self.assertEqual(links, [None] * 3)
                self.assertEqual(layer["face_matching"]["same_crs"], changed == "vertices")
                self.out.rename(self.root / changed)

    def test_cli_names_missing_velocity_source_component_layer_and_reason(self):
        shutil.copyfile(self.network, self.root / "River_map.nc")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(main(["export", str(self.mdu), "--results"]), 0)
        line = next(line for line in errors.getvalue().splitlines() if "no_velocity_product" in line)
        for value in ("source_limitation", "River_map.nc", "component=River", "map_maximum_velocity_2d_faces",
                      "no suitable horizontal face speed"):
            self.assertIn(value, line)
