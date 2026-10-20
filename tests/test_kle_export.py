"""Focused tests for shared key legend and KLE profile helpers."""
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts import export_kle as exporter
from scripts import preview_keymap


def decode_profile(data):
    """Decode KLE's relative row positions into generic key records."""
    result, y = [], 0
    for row in data[1:]:
        if len(row) != 2 or not isinstance(row[0], dict) or not isinstance(row[1], str):
            raise ValueError("Expected one property object and one legend per row")
        props, label = row
        y += props.get("y", 0)
        parts = label.split("\n")
        result.append({
            "x": props.get("x", 0), "y": round(y, 5),
            "primary": parts[0], "secondary": parts[1] if len(parts) > 1 else "",
            "decal": props.get("d", False), "color": props.get("c"),
        })
        y += 1
    return result


class KleExportTests(unittest.TestCase):
    def test_devtree_parsing(self):
        dts = 'BASE { bindings = < &kp 0x70004 &none >; };'
        self.assertEqual(exporter.node_body(dts, "BASE"), " bindings = < &kp 0x70004 &none >; ")
        self.assertEqual(exporter.bindings(exporter.node_body(dts, "BASE")), [
            {"behavior": "kp", "params": [0x70004]},
            {"behavior": "none", "params": []},
        ])
        with self.assertRaisesRegex(ValueError, "Missing devicetree node"):
            exporter.node_body(dts, "MISSING")
        with self.assertRaisesRegex(ValueError, "Missing property"):
            exporter.bindings("no bindings here")

    def test_key_legends(self):
        self.assertEqual(exporter.key_legend(0x700E0, "colemak").primary, "Ctrl")
        self.assertEqual(exporter.key_legend(0x700E3, "colemak").primary, "Super")
        self.assertEqual(exporter.key_legend(0x70008, "colemak").primary, "F")
        self.assertEqual(exporter.key_legend(0x70008, "us").primary, "E")
        self.assertEqual(exporter.key_legend(0x70033, "colemak").primary, "O")
        self.assertEqual(exporter.key_legend(0x2070013, "colemak").primary, ":")
        self.assertEqual(exporter.key_legend(0x207004C, "colemak").primary, "Cut")
        self.assertEqual(exporter.key_legend(0x70039, "colemak").primary, "Bksp")
        with self.assertRaises(ValueError):
            exporter.key_legend(0x123456, "colemak")
        with self.assertRaises(ValueError):
            exporter.key_legend(0x70000, "colemak")

    def test_profile_decoder(self):
        profile = [{}, [{"x": 1, "y": 0.5, "c": "#fff"}, "A\nhold Ctrl"],
                   [{"x": 2, "y": 0.5, "d": True}, "Title"]]
        self.assertEqual(decode_profile(profile), [
            {"x": 1, "y": 0.5, "primary": "A", "secondary": "hold Ctrl",
             "decal": False, "color": "#fff"},
            {"x": 2, "y": 2.0, "primary": "Title", "secondary": "",
             "decal": True, "color": None},
        ])
        with self.assertRaises(ValueError):
            decode_profile([{}, ["invalid"]])

    def test_current_preview_export(self):
        source = Path(__file__).resolve().parents[1] / "layouts/preview"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for path in source.glob("[0-9][0-9]-*.json"):
                shutil.copy(path, output / path.name)
            layers = preview_keymap.export(output)
            self.assertEqual(len(layers), 6)
            self.assertTrue((output / "all-layers.json").is_file())
            self.assertTrue((output / "layout-map.json").is_file())
            self.assertTrue((output / "all-layers.svg").is_file())


if __name__ == "__main__":
    unittest.main()
