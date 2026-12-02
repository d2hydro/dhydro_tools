import tempfile
import unittest
from pathlib import Path

from dhydro_qgis.layer_tree import DEFAULT_TREE, build_tree, read_layout


class LayerLayoutTest(unittest.TestCase):
    def test_exact_rules_claim_layers_before_wildcards_in_each_component(self):
        manifest = {"components": [
            {"id": "DFM", "type": "fm", "input": "DFM.mdu"},
            {"id": "dfm", "type": "fm", "input": "other/DFM.mdu"},
        ], "layers": []}
        for component in ("DFM", "dfm"):
            for name in ("structures_weir", "structures_extra", "branches", "not_selected"):
                product = f"model/{component}.gpkg"
                manifest["layers"].append({"id": f"{product}/{name}", "component": component,
                                           "product": product, "name": name})
        config = read_layout(DEFAULT_TREE)
        config["groups"]["fm"]["items"].insert(0, {"layer": "structures_weir", "name": "weirs first"})
        root = build_tree(config, manifest, Path("Geleenbeek/gis"))
        self.assertEqual(root.name, "Geleenbeek")
        self.assertEqual(len({child.name.casefold() for child in root.children}), 2)
        for fm in root.children:
            self.assertEqual([item.name for item in fm.children], ["weirs first", "structures", "branches"])
            structures = fm.children[1]
            self.assertFalse(structures.visible)
            self.assertTrue(structures.expanded)
            extra, = structures.children
            self.assertEqual(extra.name, "extra")
            self.assertTrue(extra.visible)

    def test_invalid_profiles_report_the_path_and_bad_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "my layer tree.toml"
            config.write_text('[model]\nitems=[{group="a"}]\n[groups.a]\nitems=[{group="a"}]\n',
                              encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "my layer tree.toml: groups.a: .*cyclic group"):
                read_layout(config)
