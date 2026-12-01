import json
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

import numpy as np
from netCDF4 import Dataset
from pyogrio import list_layers, read_dataframe
from pyproj import CRS, Geod

from dhydro_tools import export_fm_model, export_model


_WEIR = """
[Structure]
id = upstream
name = Upstream weir
type = weir
branchId = bend
chainage = 100
crestLevel = 1.25
crestWidth = 2.5
useVelocityHeight = 0
extraSetting = Keep this case
"""

_UNKNOWN = """
[Structure]
id = second
type = NewStructure
branchId = bend
chainage = 100
customValue = 15
"""


class ModelExportTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.mdu = self.root / "model.mdu"
        self.network = self.root / "network.nc"
        self.output = self.root / "inspection.gpkg"

    def test_legacy_export_name_is_an_alias(self):
        self.assertIs(export_model, export_fm_model)

    def test_export_network_coordinates_attributes_and_styles(self):
        write_network(self.network, start_index=1, explicit_xy=True)
        self.make_model(("structures.ini", _WEIR))
        original_files = {file: file.read_bytes() for file in self.root.iterdir()}

        self.assertEqual(export_fm_model(self.mdu, self.output), self.output)
        self.assertEqual(original_files, {file: file.read_bytes() for file in original_files})

        branches = self.layer("branches").set_index("branch_id")
        self.assertEqual(list(branches.index), ["bend", "straight"])
        self.assertEqual(list(branches.loc["bend"].geometry.coords),
                         [(0, 0), (0, 40), (60, 40)])
        self.assertEqual(branches.loc["bend", "length"], 200)
        self.assertEqual(branches.loc["bend", "length_units"], "m")
        self.assertEqual(branches.loc["bend", "start_node_id"], "start")
        self.assertEqual(branches.loc["bend", "end_node_id"], "join")
        self.assertEqual(branches.loc["straight", "start_node_id"], "end")
        self.assertEqual(branches.loc["straight", "end_node_id"], "join")

        nodes = self.layer("computational_nodes").set_index("node_id")
        self.assertEqual(list(nodes.index), ["mesh_middle", "mesh_join", "mesh_end"])
        self.assertEqual(nodes.loc["mesh_middle"].geometry.coords[0], (9, 41))
        self.assertEqual(nodes.loc["mesh_join"].geometry.coords[0], (60, 40))
        self.assertEqual(nodes.loc["mesh_join", "branch_id"], "straight")
        self.assertEqual(nodes.loc["mesh_middle", "offset"], 100)
        self.assertEqual(nodes.loc["mesh_middle", "offset_units"], "m")

        structures = self.layer("structures").set_index("id")
        self.assertEqual(structures.loc["upstream"].geometry.coords[0], (10, 40))
        self.assertEqual(structures.loc["upstream", "type"], "weir")
        self.assertEqual(structures.loc["upstream", "crestLevel"], 1.25)
        self.assertEqual(structures.loc["upstream", "crestWidth"], 2.5)
        self.assertEqual(structures.loc["upstream", "branchId"], "bend")
        self.assertFalse(structures.loc["upstream", "useVelocityHeight"])
        source = json.loads(structures.loc["upstream", "source_parameters"])
        self.assertEqual(source["extraSetting"], "Keep this case")

        for layer in (branches, nodes, structures):
            self.assertEqual(layer.crs.to_epsg(), 28992)
        with closing(sqlite3.connect(self.output)) as database:
            self.assertEqual(database.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            stored = database.execute("""
                SELECT s.f_table_name, s.styleQML, s.update_time
                FROM layer_styles s
                JOIN gpkg_geometry_columns g
                  ON s.f_table_name = g.table_name AND s.f_geometry_column = g.column_name
                WHERE s.useAsDefault = 1
            """).fetchall()
            self.assertEqual(database.execute("""
                SELECT data_type FROM gpkg_contents WHERE table_name = 'layer_styles'
            """).fetchone(), ("attributes",))
        styles = {name: ET.fromstring(qml) for name, qml, _ in stored}
        self.assertEqual(set(styles), {"branches", "computational_nodes", "structures"})
        for name, qml, timestamp in stored:
            self.assertRegex(timestamp, r"^\d{4}-\d\d-\d\dT.+Z$")
            self.assertEqual(qml, files("dhydro_tools").joinpath(
                "styles", f"{name}.qml"
            ).read_text(encoding="utf-8"))
        self.assertEqual(styles["branches"].find("renderer-v2").get("type"), "singleSymbol")
        renderer = styles["structures"].find("renderer-v2")
        self.assertEqual(renderer.get("attr"), 'lower("type")')
        self.assertIsNotNone(renderer.find("categories/category[@value='weir']"))
        self.assertIsNotNone(renderer.find("categories/category[@type='NULL']"))

    def test_derived_coordinates_geodesic_and_empty_structures(self):
        write_network(self.network, geographic=True, conventional_names=True)
        self.make_model()
        export_fm_model(self.mdu, self.output)

        nodes = self.layer("computational_nodes").set_index("node_id")
        geod = Geod(ellps="WGS84")
        east = geod.inv(0, 60, 1, 60)[2]
        north = geod.inv(1, 60, 1, 61)[2]
        expected = geod.fwd(1, 60, 0, (east + north) / 2 - east)
        actual = nodes.loc["mesh_middle"].geometry
        self.assertAlmostEqual(actual.x, expected[0], places=9)
        self.assertAlmostEqual(actual.y, expected[1], places=9)
        self.assertEqual(nodes.crs.to_epsg(), 4326)
        self.assertTrue(self.layer("structures").empty)
        self.assertEqual(dict(list_layers(self.output))["structures"], "Point")

    def test_offsets_keep_their_declared_units(self):
        write_network(self.network, offset_units="km")
        self.make_model()
        export_fm_model(self.mdu, self.output)
        nodes = self.layer("computational_nodes").set_index("node_id")
        self.assertEqual(nodes.loc["mesh_middle", "offset"], 0.1)
        self.assertEqual(nodes.loc["mesh_middle", "offset_units"], "km")
        self.assertEqual(nodes.loc["mesh_middle"].geometry.coords[0], (10, 40))

    def test_lines_compounds_and_source_fallback_across_files(self):
        write_network(self.network)
        self.make_model(
            ("features/first.ini", """
            [Structure]
            id = colocated
            type = compound
            numStructures = 2
            structureIds = second; upstream

            [Structure]
            id = dispersed
            type = compound
            numStructures = 2
            structureIds = colocated; line

            [Structure]
            id = line
            type = NewLineStructure
            numCoordinates = 3
            xCoordinates = 5 6 8
            yCoordinates = 7 11 11
            """ + _WEIR),
            ("features/second.ini", _UNKNOWN + """
            [Structure]
            id = pli
            type = NewPolylineStructure
            polylinefile = curve.pli
            """),
            relative_to_parent=True,
        )
        (self.root / "features" / "curve.pli").write_text(
            "Curve\n3 2\n10 10\n10 20\n30 20\nSecond part\n2 2\n5 5\n6 6\n",
            encoding="utf-8",
        )
        export_fm_model(self.mdu, self.output)

        points = self.layer("structures").set_index("id")
        lines = self.layer("structure_lines").set_index("id")
        self.assertEqual(list(points.index), ["colocated", "dispersed", "upstream", "second"])
        self.assertEqual(points.loc["colocated"].geometry.coords[0], (10, 40))
        self.assertEqual(json.loads(points.loc["colocated", "structureIds"]),
                         ["second", "upstream"])
        self.assertIsNone(points.loc["dispersed"].geometry)
        self.assertEqual(json.loads(points.loc["dispersed", "structureIds"]),
                         ["colocated", "line"])
        self.assertEqual(points.loc["second", "type"], "NewStructure")
        self.assertEqual(json.loads(points.loc["second", "source_parameters"])["customValue"], "15")

        self.assertEqual(list(lines.loc["line"].geometry.geoms[0].coords),
                         [(5, 7), (6, 11), (8, 11)])
        self.assertEqual(list(lines.loc["pli"].geometry.geoms[0].coords),
                         [(10, 10), (10, 20), (30, 20)])
        self.assertEqual(list(lines.loc["pli"].geometry.geoms[1].coords), [(5, 5), (6, 6)])
        with closing(sqlite3.connect(self.output)) as database:
            style = database.execute("""
                SELECT styleQML FROM layer_styles
                WHERE f_table_name = 'structure_lines' AND useAsDefault = 1
            """).fetchone()[0]
        self.assertEqual(style, files("dhydro_tools").joinpath(
            "styles", "structure_lines.qml"
        ).read_text(encoding="utf-8"))

    def test_mdu_relative_polyline_and_typed_reference_without_controls(self):
        write_network(self.network)
        self.make_model(("features/one.ini", """
            [Structure]
            id = culvertline
            type = longCulvert
            polylinefile = line.pli
            """.strip() + """
            [Structure]
            id = controlled
            type = weir
            branchId = bend
            chainage = 20
            crestLevel = absent-control.tim
            crestWidth = 3
            """))
        (self.root / "line.pli").write_text("Line\n2 2\n1 1\n2 2\n", encoding="utf-8")
        export_fm_model(self.mdu, self.output)
        self.assertEqual(self.layer("structures")["crestLevel"].item(), "absent-control.tim")
        self.assertEqual(self.layer("structures")["crestWidth"].item(), 3)
        self.assertEqual(self.layer("structure_lines")["polylinefile"].item(), "line.pli")

    def test_pump_stage_capacities_and_numeric_values_share_a_field(self):
        write_network(self.network)
        self.make_model(("pumps.ini", """
            [Structure]
            id = single
            type = pump
            branchId = bend
            chainage = 10
            capacity = 0.07

            [Structure]
            id = staged
            type = pump
            branchId = bend
            chainage = 20
            orientation = positive
            controlSide = suctionSide
            numStages = 2
            capacity = 0.2 0.7
            startLevelSuctionSide = 64 65
            stopLevelSuctionSide = 63 64
            """))
        export_fm_model(self.mdu, self.output)
        pumps = self.layer("structures").set_index("id")
        self.assertEqual(float(pumps.loc["single", "capacity"]), 0.07)
        self.assertEqual(json.loads(pumps.loc["staged", "capacity"]), [0.2, 0.7])
        self.assertEqual(json.loads(pumps.loc["staged", "source_parameters"])["capacity"],
                         "0.2 0.7")

    def test_crs_required_and_conflict_rejected(self):
        self.make_model()
        write_network(self.network, source_crs="unknown")
        with self.assertRaisesRegex(ValueError, "source CRS is unknown"):
            export_fm_model(self.mdu, self.output)
        with self.assertRaisesRegex(ValueError, "source CRS is unknown"):
            write_network(self.network, source_crs="underspecified")
            export_fm_model(self.mdu, self.output)
        self.assertFalse(self.output.exists())
        export_fm_model(self.mdu, self.output, crs="EPSG:28992")
        self.assertEqual(self.layer("branches").crs.to_epsg(), 28992)
        self.output.unlink()
        write_network(self.network, source_crs="wkt")
        with self.assertRaisesRegex(ValueError, "conflicts with source CRS"):
            export_fm_model(self.mdu, self.output, crs=4326)
        self.assertFalse(self.output.exists())
        export_fm_model(self.mdu, self.output, crs=28992)

    def test_invalid_structures_report_the_object(self):
        write_network(self.network)
        cases = [
            (_WEIR.replace("branchId = bend", "branchId = missing"), "upstream.*unknown branch"),
            (_WEIR.replace("chainage = 100", "chainage = 500"), "upstream.*exceeds length"),
            (_WEIR.replace("chainage = 100", ""), "upstream.*chainage"),
            (_WEIR + _WEIR, "upstream.*duplicate ID"),
            (compound("A", "B"), "A.*unknown member.*B"),
            (compound("A", "B") + compound("B", "A"), "Cyclic compound references.*A.*B"),
        ]
        for contents, message in cases:
            with self.subTest(message=message):
                self.make_model(("structures.ini", contents))
                with self.assertRaisesRegex(ValueError, message):
                    export_fm_model(self.mdu, self.output)
                self.assertFalse(self.output.exists())

    def test_publication_preserves_existing_output_and_cleans_failed_export(self):
        write_network(self.network)
        self.make_model()

        self.output.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            export_fm_model(self.mdu, self.output)
        self.assertEqual(self.output.read_bytes(), b"existing")
        self.output.unlink()

        with patch("dhydro_tools._geopackage.write_styles", side_effect=RuntimeError("write failed")):
            with self.assertRaisesRegex(RuntimeError, "write failed"):
                export_fm_model(self.mdu, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(set(self.root.iterdir()), {self.mdu, self.network})

        def publish_competing_output(*args):
            self.output.write_bytes(b"competing writer")

        with patch("dhydro_tools._geopackage.write_styles", side_effect=publish_competing_output):
            with self.assertRaises(FileExistsError):
                export_fm_model(self.mdu, self.output)
        self.assertEqual(self.output.read_bytes(), b"competing writer")
        self.assertEqual(set(self.root.iterdir()), {self.mdu, self.network, self.output})

    def test_cli_exports_the_same_layers_and_reports_errors(self):
        write_network(self.network, source_crs="unknown")
        self.make_model(("structures.ini", _WEIR))
        command = [sys.executable, "-m", "dhydro_tools", self.mdu, self.output]
        run = subprocess.run([*command, "--crs", "EPSG:28992"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(Path(run.stdout.strip()), self.output)
        self.assertEqual(self.layer("structures")["id"].item(), "upstream")
        repeat = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(repeat.returncode, 1)
        self.assertIn("Output already exists", repeat.stderr)

    def make_model(self, *files, relative_to_parent=False):
        references = []
        for name, content in files:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            references.append(name)
        self.mdu.write_text(
            f"[General]\npathsRelativeToParent = {int(relative_to_parent)}\n"
            "[Geometry]\nnetFile = network.nc\n"
            f"structureFile = {';'.join(references)}\n",
            encoding="utf-8",
        )

    def layer(self, name):
        return read_dataframe(self.output, layer=name)


def compound(group_id, member):
    return (f"\n[Structure]\nid = {group_id}\ntype = compound\n"
            f"numStructures = 1\nstructureIds = {member}\n")


def write_network(path, *, start_index=0, explicit_xy=False, geographic=False,
                  conventional_names=False, source_crs="epsg", offset_units="m"):
    """Create two branches with a shared endpoint and unequal model/geometry length."""
    with Dataset(path, mode="w") as data:
        for name, size in (("endpoints", 3), ("branches", 2), ("two", 2),
                           ("vertices", 5), ("mesh_nodes", 3), ("width", 24)):
            data.createDimension(name, size)

        def variable(name, dtype, dimensions=(), values=None, **attributes):
            field = data.createVariable(name, dtype, dimensions)
            field.setncatts(attributes)
            if values is not None:
                field[:] = values
            return field

        def ids(name, dimension, values):
            padded = [list(value.ljust(24)) for value in values]
            variable(name, "S1", (dimension, "width"), np.asarray(padded, dtype="S1"))

        network = "network1d" if conventional_names else "channel"
        geometry = network + "_geometry"
        mesh = "mesh1d" if conventional_names else "calculation"
        prefix = network + "_" if conventional_names else "source_"
        mesh_prefix = mesh + "_" if conventional_names else "calc_"
        vertices_x = prefix + "geom_x"
        vertices_y = prefix + "geom_y"
        mesh_x = mesh_prefix + "node_x"
        mesh_y = mesh_prefix + "node_y"
        mesh_branch = mesh_prefix + "node_branch"
        mesh_offset = mesh_prefix + "node_offset"
        mesh_coordinates = f"{mesh_branch} {mesh_offset}"
        if explicit_xy:
            mesh_coordinates += f" {mesh_x} {mesh_y}"
        if not conventional_names:
            variable(network, "i4", cf_role="mesh_topology", topology_dimension=1,
                     branch_id=prefix + "branch_id", node_id=prefix + "node_id",
                     edge_geometry=geometry, edge_length=prefix + "edge_length",
                     edge_node_connectivity=prefix + "edge_nodes", edge_dimension="branches")
            variable(geometry, "i4", geometry_type="line", grid_mapping="site_crs",
                     node_count=prefix + "geom_node_count",
                     node_coordinates=f"{vertices_x} {vertices_y}")
            variable(mesh, "i4", cf_role="mesh_topology", topology_dimension=1,
                     coordinate_space=network, node_id=mesh_prefix + "node_id",
                     node_coordinates=mesh_coordinates)
        ids(prefix + "branch_id", "branches", ["bend", "straight"])
        ids(prefix + "node_id", "endpoints", ["start", "join", "end"])
        ids(mesh_prefix + "node_id", "mesh_nodes", ["mesh_middle", "mesh_join", "mesh_end"])
        connectivity = np.array([[0, 1], [2, 1]]) + start_index
        edge_dimensions = ("branches", "two") if conventional_names else ("two", "branches")
        if conventional_names:
            variable(prefix + "edge_nodes", "i4", edge_dimensions, connectivity)
        else:
            variable(prefix + "edge_nodes", "i4", edge_dimensions, connectivity.T,
                     start_index=start_index)
        variable(prefix + "edge_length", "f8", ("branches",), [200, 40], units="m")
        variable(prefix + "geom_node_count", "i4", ("branches",), [3, 2])
        xy = ([(0, 60), (1, 60), (1, 61), (2, 61), (1, 61)] if geographic else
              [(0, 0), (0, 40), (60, 40), (100, 40), (60, 40)])
        x, y = zip(*xy)
        variable(vertices_x, "f8", ("vertices",), x)
        variable(vertices_y, "f8", ("vertices",), y)
        variable(mesh_branch, "i4", ("mesh_nodes",),
                 np.array([0, 1, 1]) + start_index, start_index=start_index)
        offsets = np.array([100, 40, 0]) / (1000 if offset_units == "km" else 1)
        variable(mesh_offset, "f8", ("mesh_nodes",), offsets, units=offset_units)
        if explicit_xy:
            variable(mesh_x, "f8", ("mesh_nodes",), [9, 60, 100])
            variable(mesh_y, "f8", ("mesh_nodes",), [41, 40, 40])

        name = "geographic_coordinate_system" if conventional_names else "site_crs"
        epsg = 4326 if geographic else 28992
        if source_crs == "epsg":
            variable(name, "i4", epsg=epsg)
        elif source_crs == "wkt":
            variable(name, "i4", crs_wkt=CRS(epsg).to_wkt())
        elif source_crs == "underspecified":
            variable(name, "i4", grid_mapping_name="transverse_mercator")
        else:
            variable(name, "i4", epsg=0, grid_mapping_name="Unknown projected")


if __name__ == "__main__":
    unittest.main()
