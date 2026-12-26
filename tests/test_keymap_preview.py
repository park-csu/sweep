"""Validate five-layer Callum + Numpad + Caps Word profiles and preview refresh."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from scripts import preview_keymap as preview
from test_kle_export import decode_profile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "layouts/preview"
GENERATED = {"all-layers.json", "all-layers.svg", "layout-map.json"}
SOURCES = {"00-base.json", "01-fun.json", "02-sym.json", "03-nav.json", "04-num.json"}
IMAGES = {"all-layers.png", "00-base.png", "01-fun.png", "02-sym.png", "03-nav.png", "04-num.png"}


class KeymapPreviewTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((OUT / "layout-map.json").read_text())
        self.layers = {layer["node"]: layer for layer in self.manifest["layers"]}
        fixture = json.loads((ROOT / "tests/fixtures/sweeq.keyboard.json").read_text())
        self.geometry = fixture["layouts"]["LAYOUT_split_3x5_2"]["layout"]

    def ordered(self, node):
        by_xy = {(k["x"], k["y"]): k for k in self.layers[node]["keys"]}
        return [by_xy[(p["x"], p["y"])] for p in self.geometry]

    def test_five_profiles_geometry_and_metadata(self):
        self.assertEqual(list(self.layers), ["BASE", "FUN", "SYM", "NAV", "NUM"])
        self.assertEqual(self.manifest["overview_order"], list(self.layers))
        self.assertEqual({p.name for p in OUT.glob("[0-9][0-9]-*.json")}, SOURCES)
        self.assertEqual({p.name for p in OUT.glob("[0-9][0-9]-*.png")}, IMAGES - {"all-layers.png"})
        for node, layer in self.layers.items():
            self.assertEqual(len(layer["keys"]), 34)
            self.assertEqual(len(self.ordered(node)), 34)
            filename = f'{layer["id"]:02d}-{node.lower()}.json'
            data = json.loads((OUT / filename).read_text())
            profile = decode_profile(data)
            self.assertEqual(len(profile), 34)
            for key, actual, row in zip(layer["keys"], profile, data[1:]):
                for field in ("x", "y", "primary", "secondary", "color"):
                    self.assertEqual(actual[field], key[field])
                for field in ("qmk", "zmk"):
                    if field in row[0]:
                        self.assertEqual(key[field], row[0][field])
                if "tap_hold" in row[0]:
                    self.assertEqual(key.get("tap_hold"), row[0]["tap_hold"])

    def test_base_has_no_hrm_and_callum_thumbs(self):
        base = self.ordered("BASE")
        taps = [k["primary"].split(" / ")[0] for k in base]
        self.assertEqual("".join(taps[:30]), "QWFPGJLUY'ARSTDHNEIOZXCVBKM,./")
        # All 30 finger keys are pure &kp with no tap-hold.
        for key in base[:30]:
            self.assertTrue(key["zmk"].startswith("&kp "))
            self.assertNotIn("tap_hold", key)
        self.assertEqual([k["primary"] for k in base[30:]], ["Bksp", "Enter", "Space", "Shift"])
        self.assertEqual([k["secondary"] for k in base[30:]],
                         ["hold Nav", "hold Num", "hold Sym", "one-shot"])
        self.assertEqual([k["zmk"] for k in base[30:]],
                         ["&lt L_NAV BSPC", "&lt L_NUM ENTER", "&lt L_SYM SPACE", "&sk LSHIFT"])
        for position in (30, 31, 32):
            self.assertEqual(base[position]["tap_hold"],
                             {"tapping_term_ms": 150, "quick_tap_ms": 0,
                              "permissive_hold": True})
        self.assertNotIn("tap_hold", base[33])

    def test_navigation_has_one_shot_mods_editing_caps_word_and_arrows(self):
        nav = self.ordered("NAV")
        self.assertEqual(nav[0]["zmk"], "&kp ESC")
        self.assertEqual(nav[1]["zmk"], "&caps_word")
        self.assertEqual([nav[i]["zmk"] for i in range(10, 14)],
                         ["&sk LGUI", "&sk LALT", "&sk LCTRL", "&sk LSHIFT"])
        self.assertEqual([nav[i]["zmk"] for i in range(20, 25)],
                         ["&kp LC(Z)", "&kp LC(X)", "&kp LC(C)", "&kp LC(V)", "&kp LC(LS(Z))"])
        self.assertEqual([nav[i]["zmk"] for i in range(5, 10)],
                         ["&kp HOME", "&kp PG_DN", "&kp PG_UP", "&kp END", "&kp DEL"])
        self.assertEqual([nav[i]["zmk"] for i in range(15, 20)],
                         ["&kp LEFT", "&kp DOWN", "&kp UP", "&kp RIGHT", "&kp PSCRN"])
        self.assertEqual([nav[i]["zmk"] for i in range(30, 34)],
                         ["&none", "&kp ENTER", "&trans", "&kp TAB"])

    def test_all_thirty_grouped_symbols_without_mod_taps(self):
        expected = [
            "!", "@", "#", "$", "%", "^", "&", "*", "{", "}",
            "`", "-", "=", "\\", "'", "/", ":", ";", "(", ")",
            "~", "_", "+", "|", '"', "?", "<", ">", "[", "]",
        ]
        keys = self.ordered("SYM")
        taps = [k["primary"] for k in keys[:30]]
        self.assertEqual(taps, expected)
        self.assertEqual(len(set(taps)), 30)
        self.assertTrue(all(k["zmk"].startswith("&kp ") for k in keys[:30]))
        self.assertFalse(any("tap_hold" in k for k in keys))
        self.assertEqual([k["zmk"] for k in keys[30:]],
                         ["&trans", "&kp TAB", "&none", "&trans"])

    def test_numpad_numbers_and_one_shot_mods(self):
        keys = self.ordered("NUM")
        self.assertEqual([keys[i]["zmk"] for i in range(10, 14)],
                         ["&sk LGUI", "&sk LALT", "&sk LCTRL", "&sk LSHIFT"])
        self.assertEqual([keys[i]["primary"] for i in range(5, 10)], ["+", "7", "8", "9", "*"])
        self.assertEqual([keys[i]["primary"] for i in range(15, 20)], ["-", "4", "5", "6", "/"])
        self.assertEqual([keys[i]["primary"] for i in range(25, 30)], ["=", "1", "2", "3", "."])
        self.assertEqual([keys[i]["zmk"] for i in range(30, 34)],
                         ["&kp BSPC", "&none", "&kp N0", "&kp SPACE"])

    def test_function_tri_layer_grid_media_and_caps(self):
        keys = self.ordered("FUN")
        for row, numbers in enumerate((range(1, 5), range(5, 9), range(9, 13))):
            self.assertEqual([k["primary"] for k in keys[row * 10:row * 10 + 4]],
                             [f"F{number}" for number in numbers])
        self.assertEqual(keys[4]["zmk"], "&kp CAPS")
        self.assertEqual(keys[9]["primary"], "Del")
        self.assertEqual(keys[14]["primary"], "ScrLk")
        self.assertEqual(keys[24]["primary"], "Pause")
        self.assertEqual([keys[i]["zmk"] for i in (7, 27, 8, 28)],
                         ["&kp C_VOL_UP", "&kp C_VOL_DN", "&kp C_BRI_UP", "&kp C_BRI_DN"])
        self.assertFalse(any("tap_hold" in k for k in keys))
        self.assertEqual([keys[i]["zmk"] for i in range(30, 34)],
                         ["&none", "&kp ENTER", "&none", "&kp SPACE"])

    def test_all_layers_use_left_modifiers_without_altgr(self):
        for node in self.layers:
            for key in self.ordered(node):
                self.assertNotRegex(key["primary"] + key["secondary"], r"RCtrl|RShift|RGUI|RAlt|AltGr")
                binding = key.get("qmk", "") + " " + key.get("zmk", "")
                self.assertNotRegex(
                    binding,
                    r"\b(?:RCTRL|RCTL|RSHIFT|RSHFT|RSFT|RGUI|RALT|RALT_T|KC_RCTL|KC_RSFT|KC_RGUI|KC_RALT)\b|\bRS\(")

    def test_combos_include_caps_word_and_language_switch(self):
        self.assertEqual(self.manifest["host_layout"], "colemak")
        self.assertEqual(self.manifest["alpha_layout"], "colemak")
        combos = {tuple(c["keys"]): c["action"] for c in self.manifest["combos"]}
        self.assertEqual(combos, {
            ("W", "F"): "Esc",
            ("F", "P"): "!",
            ("W", "F", "P"): "Caps Lock",
            ("U", "Y"): "Caps Word",
            ("Enter", "Space"): "Shift+Space",
        })
        language_switch = next(c for c in self.manifest["combos"] if c["action"] == "Shift+Space")
        self.assertEqual(language_switch, {
            "keys": ["Enter", "Space"], "action": "Shift+Space", "layers": ["BASE"],
            "tap_only": False, "type": "key_tap", "keycode": "LS(SPACE)",
            "thumb_chord": True, "key_positions": [31, 32], "timeout_ms": 100,
        })
        self.assertEqual(self.manifest["thumb_chords"], [language_switch])

    def test_overview_and_reproducible_export(self):
        svg = ET.parse(OUT / "all-layers.svg").getroot()
        ns = {"s": "http://www.w3.org/2000/svg"}
        self.assertEqual(len(svg.findall(".//s:g/s:title", ns)), 170)
        self.assertEqual([g.get("id") for g in svg.findall("s:g", ns)],
                         ["layer-base", "layer-fun", "layer-sym", "layer-nav", "layer-num", "combos"])
        width, height = float(svg.get("width")), float(svg.get("height"))
        for rect in svg.findall(".//s:rect", ns):
            x, y = float(rect.get("x", 0)), float(rect.get("y", 0))
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + float(rect.get("width")), width)
            self.assertLessEqual(y + float(rect.get("height")), height)
        keys = decode_profile(json.loads((OUT / "all-layers.json").read_text()))
        physical = [key for key in keys if not key["decal"]]
        self.assertEqual(len(physical), 170)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for name in SOURCES:
                shutil.copyfile(OUT / name, output / name)
            source_bytes = {name: (output / name).read_bytes() for name in SOURCES}
            preview.export(output)
            self.assertEqual({p.name for p in output.iterdir()}, GENERATED | SOURCES)
            for name, before in source_bytes.items():
                self.assertEqual((output / name).read_bytes(), before)
            for name in GENERATED:
                self.assertEqual((output / name).read_bytes(), (OUT / name).read_bytes())

    def test_two_column_overview_grid(self):
        ns = {"s": "http://www.w3.org/2000/svg"}
        svg = ET.parse(OUT / "all-layers.svg").getroot()
        cards = [group.find("s:rect", ns) for group in svg.findall("s:g", ns)]
        self.assertEqual(len(cards), 6)
        self.assertEqual(len({card.get("x") for card in cards}), 2)
        self.assertEqual(len({card.get("y") for card in cards}), 3)

    @unittest.skipUnless(shutil.which("inkscape"), "Inkscape is required for image rendering")
    def test_edit_json_and_refresh_images_without_backups(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for name in SOURCES:
                shutil.copyfile(OUT / name, output / name)
            preview.refresh(output)
            image_before = {name: (output / name).read_bytes() for name in IMAGES}
            profile = json.loads((output / "02-sym.json").read_text())
            profile[1][1] = "EDITED\nhold Ctrl"
            profile[1][0].update(c="#ff1234", x=14, w=1.5)
            (output / "02-sym.json").write_text(json.dumps(profile))
            source_bytes = {name: (output / name).read_bytes() for name in SOURCES}
            result = subprocess.run(
                ["python3", str(ROOT / "scripts/preview_keymap.py"), "--output", str(output)],
                check=True, capture_output=True, text=True, cwd=directory)
            self.assertIn("Refreshed", result.stdout)
            for name, before in source_bytes.items():
                self.assertEqual((output / name).read_bytes(), before)
            self.assertEqual({p.name for p in output.iterdir()}, GENERATED | SOURCES | IMAGES)
            manifest = json.loads((output / "layout-map.json").read_text())
            edited = manifest["layers"][2]["keys"][0]
            self.assertEqual((edited["primary"], edited["secondary"]), ("EDITED", "hold Ctrl"))
            self.assertEqual((edited["x"], edited["w"], edited["color"]), (14, 1.5, "#ff1234"))
            self.assertEqual(manifest["source_sha256"],
                             {name: sha256(data).hexdigest() for name, data in source_bytes.items()})
            for name, before in image_before.items():
                after = (output / name).read_bytes()
                self.assertTrue(after.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertNotEqual(before, after)

    def test_base_only_source_still_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            shutil.copyfile(OUT / "00-base.json", output / "00-base.json")
            layers = preview.export(output)
            self.assertEqual([layer["node"] for layer in layers], ["BASE"])
            self.assertEqual({p.name for p in output.iterdir()}, GENERATED | {"00-base.json"})

    def test_invalid_source_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            source = output / "00-base.json"
            source.write_text('[{}, [{"x": 0}, "Only one key"]]')
            before = source.read_bytes()
            with self.assertRaisesRegex(ValueError, "Expected 34 Base keys"):
                preview.export(output)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(list(output.iterdir()), [source])
