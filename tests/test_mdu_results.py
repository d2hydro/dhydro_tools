import sqlite3
import unittest
import warnings
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from netCDF4 import Dataset
from pyogrio import write_dataframe
from test_history_results import _add_stations, _make_history, _make_station_history
from test_results import _make_fourier, _make_map, _map_node_velocities

from dhydro_tools import export_fm_results


class MduResultExportTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.mdu = self.root / "River.mdu"
        self.output = self.root / "maxima.gpkg"

    def test_includes_all_sources_in_the_default_output_directory(self):
        self.mdu.write_text("[Output]\nFouFile = velocity-settings.fou\n", encoding="utf-8")
        results = self.root / "DFM_OUTPUT_River"
        results.mkdir()
        _make_fourier(results / "River_fou.nc")
        _make_map(results / "River_map.nc")
        _make_history(results / "River_his.nc")
        with Dataset(results / "River_map.nc", "a") as data:
            data["clock"].units = "hours since 2021-07-10 01:00:00 +00:00"
            data.date_created = "2021-08-01T10:00:00Z"
            _map_node_velocities(data)
        with Dataset(results / "River_fou.nc", "a") as data:
            data.date_created = "2021-08-02T10:00:00Z"
        with Dataset(results / "River_his.nc", "a") as data:
            _add_stations(data)

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            self.assertEqual(export_fm_results(self.mdu, self.output), self.output)
        self.assertFalse(any("coverage" in str(warning.message) for warning in caught))
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(
                db.execute("SELECT DISTINCT source_type, source_file FROM result_summary ORDER BY source_type")
                .fetchall(),
                [("fou", "River_fou.nc"), ("his", "River_his.nc"), ("map", "River_map.nc")],
            )
            layers = {row[0] for row in db.execute("SELECT table_name FROM gpkg_geometry_columns")}
            self.assertEqual(layers, {
                "map_maximum_velocity_1d_edges", "map_maximum_velocity_1d_nodes", "map_maximum_velocity_2d_faces",
                "fou_maximum_velocity_1d_nodes", "fou_maximum_velocity_2d_faces", "his_maximum_velocity_structures",
                "his_maximum_velocity_structure_points", "his_maximum_velocity_observation_points",
            })
            self.assertEqual(layers, {
                row[0] for row in db.execute("SELECT layer_name FROM result_summary WHERE status = 'available'")
            })
            self.assertEqual(layers, {row[0] for row in db.execute("SELECT f_table_name FROM layer_styles")})
            dates = db.execute("SELECT DISTINCT date_created FROM result_summary WHERE date_created IS NOT NULL")
            self.assertCountEqual([row[0] for row in dates], ["2021-08-01T10:00:00Z", "2021-08-02T10:00:00Z"])
            for kind, speed in (("map", 6), ("fou", 13)):
                self.assertEqual(db.execute(
                    f"SELECT max_velocity_m_s, element_id FROM {kind}_maximum_velocity_1d_nodes WHERE source_index = 0"
                ).fetchone(), (speed, "A"))
            self.assertEqual(db.execute("SELECT count(*) FROM his_maximum_velocity_structures").fetchone(), (4,))

    def test_mdu_can_export_his_alone(self):
        self.mdu.write_text("[Output]\nOutputDir = .\n", encoding="utf-8")
        _make_station_history(self.root / "River_his.nc")
        with self.assertWarnsRegex(UserWarning, "River_map.nc: result file not found"):
            export_fm_results(self.mdu, self.output)
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(
                db.execute("SELECT table_name FROM gpkg_geometry_columns").fetchall(),
                [("his_maximum_velocity_observation_points",)],
            )
            skipped = db.execute("SELECT source_type FROM result_summary WHERE status = 'unavailable'").fetchall()
            self.assertCountEqual([row[0] for row in skipped], ["map", "fou", "his"])

    def test_mdu_domain_filter_limits_mesh_reads_and_late_errors_leave_no_output(self):
        self.mdu.write_text("[Output]\nOutputDir = .\n", encoding="utf-8")
        _make_fourier(self.root / "River_fou.nc")
        _make_map(self.root / "River_map.nc")
        _make_station_history(self.root / "River_his.nc", seconds=3600)
        with Dataset(self.root / "River_map.nc", "a") as data:
            data["clock"].units = "hours since 2021-07-10 01:00:00 +00:00"
            _map_node_velocities(data)
            # A selected face field with contradictory dimensions would fail.
            data["u"].location = "edge"

        def fail_on_history(frame, path, *, layer, **options):
            if layer.startswith("his_"):
                raise OSError("history write failed")
            return write_dataframe(frame, path, layer=layer, **options)

        with (
            patch("dhydro_tools.results.write_dataframe", side_effect=fail_on_history),
            self.assertRaisesRegex(OSError, "history write failed"),
        ):
            export_fm_results(self.mdu, self.output, domain="1d")
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob(".dhydro-*")))

    def test_disjoint_or_incomparable_windows_are_reported_without_hiding_results(self):
        self.mdu.write_text("[Output]\nOutputDir = .\n", encoding="utf-8")
        _make_fourier(self.root / "River_fou.nc")
        for calendar, expected in (("standard", "No overlap"), ("360_day", "cannot be compared")):
            with self.subTest(calendar=calendar):
                _make_station_history(self.root / "River_his.nc", calendar=calendar)
                out = self.root / f"{calendar}.gpkg"
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    export_fm_results(self.mdu, out, domain="1d", source="fou")
                self.assertEqual(len([w for w in caught if expected in str(w.message)]), 1)
                with closing(sqlite3.connect(out)) as db:
                    coverage = db.execute(
                        "SELECT source_type, start_time, end_time, coverage_warning "
                        "FROM result_summary WHERE status = 'available'"
                    ).fetchall()
                    self.assertEqual([row[0] for row in coverage], ["fou", "his"])
                    self.assertEqual(coverage[0][1], "2021-07-10T01:00:00Z")
                    self.assertEqual(coverage[1][1], coverage[1][2])
                    self.assertTrue(all(expected in row[3] for row in coverage))

    def test_falls_back_to_configured_map_and_history_names_when_fourier_has_no_speeds(self):
        self.mdu.write_text(
            "[Output]\nOutputDir = nested\\results\nMapFile = custom.nc\nHisFile = sub/custom_his.nc\n",
            encoding="utf-8",
        )
        results = self.root / "nested" / "results"
        (results / "sub").mkdir(parents=True)
        _make_map(results / "River_fou.nc", two_d=False)
        _make_map(results / "custom.nc", two_d=False)
        _make_history(results / "sub" / "custom_his.nc")

        with self.assertWarnsRegex(UserWarning, "River_fou.nc: 1d: no FOUR velocity"):
            export_fm_results(self.mdu, self.output)
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(
                db.execute("SELECT DISTINCT source_type, source_file FROM result_summary "
                           "WHERE status = 'available' ORDER BY source_type")
                .fetchall(),
                [("his", "custom_his.nc"), ("map", "custom.nc")],
            )
            self.assertEqual(db.execute("SELECT count(*) FROM map_maximum_velocity_1d_edges").fetchone(), (3,))

    def test_accepts_explicit_source_and_history_overrides_with_output_next_to_mdu(self):
        self.mdu.write_text("[Output]\nOutputDir = .\n", encoding="utf-8")
        _make_fourier(self.root / "River_fou.nc")
        _make_map(self.root / "River_map.nc", two_d=False)
        history = self.root / "override_his.nc"
        _make_history(history)

        with self.assertWarnsRegex(UserWarning, "No overlap in model-time coverage"):
            export_fm_results(self.mdu, self.output, source="map", his_path=history)
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(
                db.execute("SELECT DISTINCT source_type, source_file FROM result_summary ORDER BY source_type")
                .fetchall(),
                [("his", "override_his.nc"), ("map", "River_map.nc")],
            )

    def test_mdu_without_structure_speed_output_still_exports_the_mesh(self):
        self.mdu.write_text("[Output]\nOutputDir = .\n", encoding="utf-8")
        _make_map(self.root / "River_map.nc", two_d=False)
        with Dataset(self.root / "River_his.nc", "w"):
            pass

        with self.assertWarnsRegex(UserWarning, "River_his.nc: no structure velocity series"):
            export_fm_results(self.mdu, self.output)
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM map_maximum_velocity_1d_edges").fetchone(), (3,))

    def test_missing_result_paths_are_reported(self):
        self.mdu.write_text("[Output]\nOutputDir = .\n", encoding="utf-8")
        with self.assertRaisesRegex(FileNotFoundError, "River_map.nc, .*River_fou.nc, .*River_his.nc"):
            export_fm_results(self.mdu, self.output)
        self.assertFalse(self.output.exists())
