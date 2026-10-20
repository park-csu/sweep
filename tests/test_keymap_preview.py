"""Validate Selenium-derived layers and the JSON-driven preview refresh."""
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
SOURCES = {"00-base.json", "01-fun.json", "02-sym.json", "03-nav.json", "04-num.json", "05-mouse.json"}
IMAGES = {"all-layers.png", "00-base.png", "01-fun.png", "02-sym.png", "03-nav.png", "04-num.png", "05-mouse.png"}
SELENIUM_COMMIT = "3cadeede766f31bc1e34d7c9d8ee918073cf8478"

# Base and Navigation bindings in physical key order.
EXPECTED_BINDINGS = {
    "BASE": """
        KC_Q KC_W KC_F KC_P KC_G KC_J KC_L KC_U KC_Y KC_QUOT
        LGUI_T(KC_A) LALT_T(KC_R) LCTL_T(KC_S) LSFT_T(KC_T) KC_D KC_H LSFT_T(KC_N) LCTL_T(KC_E) LALT_T(KC_I) LGUI_T(KC_O)
        KC_Z KC_X KC_C KC_V KC_B KC_K KC_M KC_COMM KC_DOT KC_SLSH
        LT(_NUM,KC_BSPC) LT(_FUN,KC_ENT) LT(_NAV,KC_TAB) LT(_SYM,KC_SPC)
    """.split(),
    "NAV": """
        KC_NO KC_NO KC_NO KC_NO KC_NO KC_HOME KC_PGDN KC_PGUP KC_END KC_DEL
        KC_LGUI KC_LALT KC_LCTL KC_LSFT KC_NO KC_LEFT KC_DOWN KC_UP KC_RGHT KC_PSCR
        KC_NO KC_NO KC_NO KC_NO KC_NO KC_NO KC_NO KC_NO KC_NO KC_NO
        KC_BSPC KC_ENT KC_NO KC_SPC
    """.split(),
}

class KeymapPreviewTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((OUT / "layout-map.json").read_text())
        self.layers = {layer["node"]: layer for layer in self.manifest["layers"]}
        fixture = json.loads((ROOT / "tests/fixtures/sweeq.keyboard.json").read_text())
        self.geometry = fixture["layouts"]["LAYOUT_split_3x5_2"]["layout"]

    def ordered(self, node):
        by_xy = {(k["x"], k["y"]): k for k in self.layers[node]["keys"]}
        return [by_xy[(p["x"], p["y"])] for p in self.geometry]

    def test_six_profiles_geometry_and_reference_metadata(self):
        self.assertEqual(list(self.layers), ["BASE", "FUN", "SYM", "NAV", "NUM", "MOUSE"])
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

    def test_base_navigation_and_thumb_holds(self):
        for node, expected in EXPECTED_BINDINGS.items():
            self.assertEqual([k["qmk"].replace(" ", "") for k in self.ordered(node)], expected)
        base = self.ordered("BASE")
        taps = [k["primary"].split(" / ")[0] for k in base]
        self.assertEqual("".join(taps[:30]), "QWFPGJLUY'ARSTDHNEIOZXCVBKM,./")
        self.assertEqual([base[i]["secondary"] for i in (10, 11, 12, 13, 16, 17, 18, 19)],
                         ["hold GUI", "hold Alt", "hold Ctrl", "hold Shift",
                          "hold Shift", "hold Ctrl", "hold Alt", "hold GUI"])
        self.assertTrue(all(not k["secondary"] for k in base[20:30]))
        self.assertEqual(base[24]["secondary"], "")  # B is tap-only.
        for position in (1, 8):
            self.assertEqual(base[position]["secondary"], "")
        self.assertEqual([k["primary"] for k in base[30:]], ["Bksp", "Enter", "Tab", "Space"])
        self.assertEqual([k["secondary"] for k in base[30:]],
                         ["hold Num", "hold Fun", "hold Nav", "hold Sym"])
        nav = self.ordered("NAV")
        self.assertEqual([k["qmk"] for k in nav[15:19]],
                         ["KC_LEFT", "KC_DOWN", "KC_UP", "KC_RGHT"])
        self.assertEqual([nav[i]["primary"] for i in (15, 16, 17, 18)],
                         ["←", "↓", "↑", "→"])
        self.assertEqual([nav[i]["primary"] for i in (14, 15)],
                         ["—", "←"])
        self.assertEqual(nav[19]["primary"], "PrtSc")
        self.assertEqual(nav[9]["primary"], "Del")
        self.assertEqual(nav[14]["qmk"], "KC_NO")
        self.assertTrue(all(key["primary"] == "—" and key["qmk"] == "KC_NO"
                            for key in nav[20:30]))
        self.assertEqual(nav[30]["primary"], "Bksp")
        self.assertEqual(nav[30]["qmk"], "KC_BSPC")
        self.assertEqual(nav[33]["primary"], "Space")
        self.assertEqual(nav[33]["qmk"], "KC_SPC")
        self.assertEqual(nav[0]["primary"], "—")
        self.assertEqual(nav[0]["secondary"], "")

    def test_navigation_has_no_mouse_actions(self):
        nav = self.ordered("NAV")
        for position in (1, 2, 3, 21, 22, 23, 24):
            self.assertEqual(nav[position]["qmk"], "KC_NO")
            self.assertEqual(nav[position]["primary"], "—")
        self.assertEqual(nav[30]["qmk"], "KC_BSPC")
        self.assertEqual(sum(key["role"] == "mouse" for key in nav), 0)

    def test_mouse_layer_bindings_miryoku_and_thumb_clicks(self):
        keys = self.ordered("MOUSE")
        self.assertEqual(keys[0]["zmk"], "&none")
        self.assertEqual(keys[0]["primary"], "—")
        self.assertEqual([keys[i]["zmk"] for i in (10, 11, 12, 13)],
                         ["&kp LGUI", "&kp LALT", "&kp LCTRL", "&kp LSHIFT"])
        self.assertEqual([keys[i]["zmk"] for i in range(5, 10)],
                         ["&kp LC(LS(Z))", "&kp LC(V)", "&kp LC(C)",
                          "&kp LC(X)", "&kp LC(Z)"])
        self.assertEqual([keys[i]["zmk"] for i in range(15, 19)],
                         ["&mmv MOVE_LEFT", "&mmv MOVE_DOWN",
                          "&mmv MOVE_UP", "&mmv MOVE_RIGHT"])
        self.assertTrue(all(keys[i]["secondary"] == "pointer" for i in range(15, 19)))
        self.assertEqual([keys[i]["zmk"] for i in range(25, 29)],
                         ["&msc SCRL_LEFT", "&msc SCRL_DOWN",
                          "&msc SCRL_UP", "&msc SCRL_RIGHT"])
        self.assertTrue(all(keys[i]["secondary"] == "wheel" for i in range(25, 29)))
        self.assertEqual([keys[i]["zmk"] for i in (30, 31, 32, 33)],
                         ["&mkp LCLK", "&mkp MCLK", "&to 0", "&mkp RCLK"])
        self.assertEqual([keys[i]["primary"] for i in (30, 31, 32, 33)],
                         ["LClick", "MClick", "Base", "RClick"])
        self.assertFalse(any("tap_hold" in key for key in keys))
        profile = json.loads((OUT / "05-mouse.json").read_text())[0]
        metadata = profile["reference"]
        self.assertEqual(metadata["binding"], "MIRYOKU_ALTERNATIVES_MOUSE_VI")
        self.assertEqual(metadata["revision"], "559aa4beae75cb3206ab411b7da2adb9665c6896")
        self.assertEqual(metadata["repository"], "https://github.com/manna-harbour/miryoku_zmk")
        self.assertEqual(metadata["file"], "miryoku/miryoku_babel/miryoku_layer_alternatives.h")
        activation = profile["activation"]
        self.assertEqual(activation["type"], "toggle")
        chord = self.manifest["thumb_chords"][0]
        for field in ("keys", "key_positions", "layers", "timeout_ms"):
            self.assertEqual(activation[field], chord[field])
        base = self.ordered("BASE")
        self.assertEqual([base[i]["primary"] for i in chord["key_positions"]],
                         chord["keys"])
        for position in range(34):
            if position not in (0, 5, 6, 7, 8, 9, 10, 11, 12, 13,
                                15, 16, 17, 18, 25, 26, 27, 28, 30, 31, 32, 33):
                self.assertIn(keys[position]["zmk"], ("&none", "&to 0"))

    def test_navigation_records_miryoku_reference_and_plain_arrows(self):
        metadata = json.loads((OUT / "03-nav.json").read_text())[0]
        reference = metadata["reference"]
        self.assertEqual(reference["revision"], "559aa4beae75cb3206ab411b7da2adb9665c6896")
        self.assertEqual(reference["repository"], "https://github.com/manna-harbour/miryoku_zmk")
        self.assertEqual(reference["file"], "miryoku/miryoku_babel/miryoku_layer_alternatives.h")
        self.assertEqual(reference["binding"], "MIRYOKU_ALTERNATIVES_NAV_VI")
        for key in self.ordered("NAV")[15:19]:
            self.assertEqual(key["secondary"], "")
            self.assertNotIn("tap_hold", key)

    def test_source_attribution(self):
        source_layers = {"FUN": "fn_media_layer", "SYM": "symbols_layer", "NUM": "num_row_layer"}
        for node, source_layer in source_layers.items():
            filename = f'{self.layers[node]["id"]:02d}-{node.lower()}.json'
            metadata = json.loads((OUT / filename).read_text())[0]
            self.assertEqual(metadata["source"]["commit"], SELENIUM_COMMIT)
            self.assertEqual(metadata["source"]["layer"], source_layer)
            self.assertEqual(metadata["license"], "MIT")
        self.assertEqual(self.manifest["source"]["selenium"]["commit"], SELENIUM_COMMIT)
        self.assertIn("Copyright (c) 2024 The ZMK Contributors",
                      (OUT / "SELENIUM-LICENSE").read_text())

    def test_all_thirty_symbols_at_numbers_aligned_positions(self):
        expected = [
            "-", "=", "{", "}", chr(96), "\\", ";", "[", "]", "'",
            "!", "@", "#", "$", "%", "^", "&", "*", "(", ")",
            "~", '"', "_", "+", "|", "?", ":", "<", ">", "/",
        ]
        keys = self.ordered("SYM")
        taps = [k["primary"] for k in keys[:30]]
        self.assertEqual(taps, expected)
        self.assertEqual(len(set(taps)), 30)
        self.assertNotIn("—", taps)
        codes = """
            MINUS EQUAL LBRC RBRC GRAVE BSLH SEMI LBKT RBKT SQT
            EXCL AT HASH DLLR PRCNT CARET AMPS STAR LPAR RPAR
            TILDE DQT UNDER PLUS PIPE QMARK COLON LT GT FSLH
        """.split()
        self.assertEqual([key["zmk"].split()[-1] for key in keys[:30]], codes)
        self.assertEqual([key["primary"] for key in keys[30:]],
                         ["Bksp", "Space", "Tab", "—"])
        self.assertTrue(all(not key["secondary"] for key in keys[30:]))

    def test_symbols_match_numbers_and_use_adjacent_pairs(self):
        symbols = self.ordered("SYM")
        numbers = self.ordered("NUM")
        self.assertEqual("".join(key["primary"] for key in numbers[10:20]), "1234567890")
        self.assertEqual("".join(key["primary"] for key in symbols[10:20]), "!@#$%^&*()")
        self.assertEqual([key["primary"] for key in symbols[10:20]],
                         [key["primary"] for key in numbers[:10]])
        for position, symbol in ((26, ":"), (29, "/")):
            self.assertEqual(symbols[position]["primary"], symbol)
            self.assertEqual(numbers[position]["primary"], symbol)
            self.assertEqual(symbols[position]["zmk"], numbers[position]["zmk"])
        for positions, pair in (((7, 8), "[]"), ((18, 19), "()"),
                                ((27, 28), "<>"), ((2, 3), "{}")):
            self.assertEqual("".join(symbols[position]["primary"] for position in positions),
                             pair)
        self.assertEqual([symbols[position]["zmk"] for position in (27, 28)],
                         ["&kp LT", "&kp GT"])
        self.assertEqual(symbols[30]["zmk"], "&kp BACKSPACE")
        self.assertEqual(symbols[31]["zmk"], "&kp SPACE")
        self.assertEqual(symbols[33]["primary"], "—")

    def test_operator_pairs_follow_us_shift_relationships(self):
        numbers = self.ordered("NUM")
        symbols = self.ordered("SYM")
        pairs = (
            (20, chr(96), "~", "&kp GRAVE", "&kp TILDE"),
            (21, "'", '"', "&kp SQT", "&kp DQT"),
            (22, "-", "_", "&kp MINUS", "&kp UNDER"),
            (23, "=", "+", "&kp EQUAL", "&kp PLUS"),
            (24, "\\", "|", "&kp BSLH", "&kp PIPE"),
            (25, "/", "?", "&kp FSLH", "&kp QMARK"),
            (27, ",", "<", "&kp COMMA", "&kp LT"),
            (28, ".", ">", "&kp DOT", "&kp GT"),
        )
        for position, raw, shifted, num_binding, sym_binding in pairs:
            with self.subTest(position=position):
                self.assertEqual(numbers[position]["primary"], raw)
                self.assertEqual(symbols[position]["primary"], shifted)
                self.assertEqual(numbers[position]["zmk"], num_binding)
                self.assertEqual(symbols[position]["zmk"], sym_binding)
        self.assertEqual([key["primary"] for key in symbols[:2]], ["-", "="])
        self.assertEqual([key["primary"] for key in symbols[5:7]], ["\\", ";"])
        for node in ("NUM", "SYM"):
            for key in self.ordered(node)[24:26]:
                self.assertNotIn(key["primary"], ("+", "-"))
                self.assertEqual(key["secondary"], "")

    def test_numbers_punctuation_matches_base_positions(self):
        base = self.ordered("BASE")
        numbers = self.ordered("NUM")
        self.assertEqual(numbers[26]["primary"], ":")
        self.assertEqual(numbers[26]["zmk"], "&kp COLON")
        for position, symbol, code in ((27, ",", "LCTRL COMMA"),
                                       (28, ".", "LALT DOT"), (29, "/", "LGUI FSLH")):
            self.assertEqual(numbers[position]["primary"], base[position]["primary"].split(" / ")[0])
            self.assertEqual(numbers[position]["primary"], symbol)
            self.assertEqual(numbers[position]["zmk"], "&kp " + code.split()[-1])

    def test_numrow_numbers_and_shifted_numbers(self):
        keys = self.ordered("NUM")
        self.assertEqual("".join(k["primary"] for k in keys[:10]), "!@#$%^&*()")
        self.assertEqual("".join(k["primary"] for k in keys[10:20]), "1234567890")
        self.assertEqual([k["primary"] for k in keys[25:30]], ["/", ":", ",", ".", "/"])
        self.assertEqual([k["primary"] for k in keys[30:]], ["—", "Enter", "Tab", "Space"])
        self.assertTrue(all(not k["secondary"] for k in keys[30:]))
        self.assertEqual(keys[24]["primary"], "\\")
        self.assertEqual(keys[24]["secondary"], "")
        self.assertEqual(keys[24]["zmk"], "&kp BSLH")
        self.assertEqual(keys[22]["primary"], "-")
        self.assertEqual(keys[22]["secondary"], "")
        self.assertEqual(keys[22]["zmk"], "&kp MINUS")
        self.assertEqual(keys[23]["primary"], "=")
        self.assertEqual(keys[23]["secondary"], "")
        self.assertEqual(keys[23]["zmk"], "&kp EQUAL")
        self.assertEqual(keys[31]["primary"], "Enter")
        self.assertEqual(keys[32]["primary"], "Tab")
        self.assertEqual(keys[33]["primary"], "Space")
        self.assertFalse(any(key["primary"] == "Bksp" for key in keys))

    def test_function_grid_media_and_editing_positions(self):
        keys = self.ordered("FUN")
        for row, numbers in enumerate((range(1, 5), range(5, 9), range(9, 13))):
            self.assertEqual([k["primary"] for k in keys[row * 10:row * 10 + 4]],
                             [f"F{number}" for number in numbers])
        function_keys = [k for k in keys if k["primary"].startswith("F")]
        self.assertEqual(len(function_keys), 12)
        self.assertTrue(all(k["x"] < 5 for k in function_keys))
        self.assertEqual(keys[9]["primary"], "Del")
        self.assertEqual(keys[30]["primary"], "Del")
        self.assertEqual(keys[30]["zmk"], "&kp DEL")
        self.assertEqual(keys[19]["primary"], "PrtSc")
        self.assertEqual(keys[14]["primary"], "ScrLk")
        self.assertEqual(keys[24]["primary"], "Pause")
        self.assertEqual([keys[i]["primary"] for i in (16, 17, 18, 19, 26, 27, 28, 29)],
                         ["Play", "Mute", "Lock", "PrtSc", "Prev", "Vol −", "Bri −", "Ins"])
        self.assertEqual([keys[i]["zmk"] for i in (16, 17, 18, 19)],
                         ["&mt LSHIFT C_PP", "&mt LCTRL C_MUTE",
                          "&mt LALT C_AL_LOCK", "&mt LGUI PSCRN"])
        self.assertEqual([keys[i]["primary"] for i in (7, 27)], ["Vol +", "Vol −"])
        self.assertEqual([keys[i]["primary"] for i in (8, 28)], ["Bri +", "Bri −"])
        self.assertEqual(keys[15]["secondary"], "Shift: clear")
        self.assertEqual(keys[31]["primary"], "—")
        self.assertEqual(keys[31]["secondary"], "")
        self.assertEqual(keys[31]["zmk"], "&none")
        self.assertEqual(keys[32]["primary"], "Tab")
        self.assertEqual(keys[32]["zmk"], "&kp TAB")
        self.assertEqual(keys[33]["primary"], "Space")
        for position, code in ((7, "C_VOL_UP"), (27, "C_VOL_DN"),
                               (8, "C_BRI_UP"), (28, "C_BRI_DN")):
            self.assertEqual(keys[position]["zmk"], "&kp " + code)
            self.assertEqual(keys[position]["secondary"], "")

    def test_consistent_home_row_modifiers_on_all_layers(self):
        positions = (10, 11, 12, 13, 16, 17, 18, 19)
        labels = ("GUI", "Alt", "Ctrl", "Shift", "Shift", "Ctrl", "Alt", "GUI")
        zmk_mods = ("LGUI", "LALT", "LCTRL", "LSHIFT", "LSHIFT", "LCTRL", "LALT", "LGUI")
        for node in ("FUN", "SYM", "NUM"):
            keys = self.ordered(node)
            for position, label, modifier in zip(positions, labels, zmk_mods):
                key = keys[position]
                self.assertEqual(key["secondary"], "hold " + label)
                self.assertTrue(key["zmk"].startswith("&mt " + modifier + " "))
            for position, key in enumerate(keys):
                if key["secondary"].startswith("hold "):
                    self.assertIn(position, positions)
            self.assertFalse(any(k["secondary"].startswith("hold ") for k in keys[20:30]))

    def test_all_layers_use_left_modifiers_without_altgr(self):
        modifier_names = {"GUI", "Alt", "Ctrl", "Shift"}

        def modifier(key):
            if key["secondary"].startswith("hold "):
                return key["secondary"].removeprefix("hold ")
            return key["primary"] if key["primary"] in modifier_names else None

        expected = [modifier(key) for key in self.ordered("BASE")[10:20]]
        self.assertEqual(expected, ["GUI", "Alt", "Ctrl", "Shift", None,
                                    None, "Shift", "Ctrl", "Alt", "GUI"])
        for node in self.layers:
            keys = self.ordered(node)
            if node not in ("NAV", "MOUSE"):
                self.assertEqual([modifier(key) for key in keys[10:20]], expected, node)
            for key in keys:
                self.assertNotRegex(key["primary"] + key["secondary"], r"RCtrl|RShift|RGUI|RAlt|AltGr")
                binding = key.get("qmk", "") + " " + key.get("zmk", "")
                self.assertNotRegex(
                    binding,
                    r"\b(?:RCTRL|RCTL|RSHIFT|RSHFT|RSFT|RGUI|RALT|RALT_T|KC_RCTL|KC_RSFT|KC_RGUI|KC_RALT)\b|\bRS\(")
            for position in (1, 8):
                self.assertEqual(keys[position]["secondary"], "", (node, position))
        self.assertEqual(self.ordered("BASE")[17]["qmk"], "LCTL_T(KC_E)")
        nav = self.ordered("NAV")
        self.assertEqual([nav[i]["qmk"] for i in (10, 11, 12, 13)],
                         ["KC_LGUI", "KC_LALT", "KC_LCTL", "KC_LSFT"])
        self.assertEqual([nav[i]["qmk"] for i in (26, 27, 28, 29)],
                         ["KC_NO", "KC_NO", "KC_NO", "KC_NO"])
        self.assertEqual([nav[i]["primary"] for i in (26, 27, 28, 29)],
                         ["—", "—", "—", "—"])
        self.assertEqual(nav[19]["qmk"], "KC_PSCR")
        self.assertEqual(self.ordered("NUM")[1]["zmk"], "&kp LS(N2)")

    def test_default_timing_and_scoped_combos(self):
        self.assertEqual(self.manifest["host_layout"], "colemak")
        self.assertEqual(self.manifest["alpha_layout"], "colemak")
        self.assertEqual(self.manifest["timing"], {
            "tapping_term_ms": 150, "quick_tap_ms": 100, "permissive_hold": True,
            "combo_term_ms": 25, "combo_only_from_layer": 0,
        })
        combos = {tuple(c["keys"]): c["action"] for c in self.manifest["combos"]}
        self.assertEqual(len(combos), 4)
        self.assertEqual({key: combos[key] for key in (
            ("W", "F"), ("F", "P"), ("W", "F", "P"))}, {
            ("W", "F"): "Esc", ("F", "P"): "!",
            ("W", "F", "P"): "Caps Lock",
        })
        mouse_toggle = next(c for c in self.manifest["combos"] if c["action"] == "Toggle Mouse")
        self.assertEqual(mouse_toggle["keys"], ["Bksp", "Space"])
        self.assertEqual(mouse_toggle["layers"], ["BASE", "MOUSE"])
        self.assertFalse(mouse_toggle["tap_only"])
        self.assertEqual(mouse_toggle["type"], "layer_toggle")
        self.assertEqual(mouse_toggle["layer"], "MOUSE")
        self.assertTrue(mouse_toggle["thumb_chord"])
        self.assertEqual(mouse_toggle["key_positions"], [30, 33])
        self.assertEqual(mouse_toggle["timeout_ms"], 100)
        for combo in self.manifest["combos"]:
            if combo["action"] != "Toggle Mouse":
                self.assertEqual(combo["layers"], ["BASE"])
                self.assertTrue(combo["tap_only"])
                self.assertNotIn("latch", combo["action"])
        self.assertEqual(self.manifest["combos"], self.layers["BASE"]["combos"])
        self.assertEqual(len(self.manifest["thumb_chords"]), 1)
        caption = preview.combo_caption(self.manifest["combos"])
        self.assertEqual(caption[0], "COMBOS")
        self.assertNotIn("Tap only", caption[1])
        self.assertIn("active layers", caption[1])
        self.assertTrue(all("[Base]" in preview.combo_label(c)
                            for c in self.manifest["combos"][:3]))
        self.assertIn("[Base / Mouse]", preview.combo_label(mouse_toggle))

    def test_per_key_tap_hold_policies_and_inactive_activation_thumbs(self):
        base_policy = {"tapping_term_ms": 200, "quick_tap_ms": 100,
                       "permissive_hold": True}
        layer_policy = {"tapping_term_ms": 200, "quick_tap_ms": 100,
                        "permissive_hold": False, "hold_on_other_key_press": False}
        for position in (10, 11, 12, 13, 16, 17, 18, 19):
            self.assertEqual(self.ordered("BASE")[position]["tap_hold"], base_policy)
        for node in ("SYM", "NUM"):
            for position in (10, 11, 12, 13, 16, 17, 18, 19):
                self.assertEqual(self.ordered(node)[position]["tap_hold"], layer_policy)
        for position in range(30, 34):
            self.assertEqual(self.ordered("BASE")[position]["tap_hold"],
                             {"tapping_term_ms": 150, "quick_tap_ms": 0,
                              "permissive_hold": True})
        for node in ("BASE", "FUN", "SYM", "NUM"):
            self.assertTrue(all("tap_hold" not in key for key in self.ordered(node)[20:30]))
        self.assertFalse(any("tap_hold" in key for key in self.ordered("NAV")))
        for node, position in (("NUM", 30), ("FUN", 31), ("NAV", 32), ("SYM", 33)):
            key = self.ordered(node)[position]
            self.assertFalse(key["secondary"])
            self.assertIn(key.get("zmk", key.get("qmk")), ("&none", "KC_NO"))

    def test_overview_and_reproducible_export(self):
        svg = ET.parse(OUT / "all-layers.svg").getroot()
        ns = {"s": "http://www.w3.org/2000/svg"}
        self.assertEqual(len(svg.findall(".//s:g/s:title", ns)), 204)
        self.assertEqual([g.get("id") for g in svg.findall("s:g", ns)],
                         ["layer-base", "layer-fun", "layer-sym", "layer-nav", "layer-num",
                          "layer-mouse", "combos"])
        width, height = float(svg.get("width")), float(svg.get("height"))
        for rect in svg.findall(".//s:rect", ns):
            x, y = float(rect.get("x", 0)), float(rect.get("y", 0))
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + float(rect.get("width")), width)
            self.assertLessEqual(y + float(rect.get("height")), height)
        keys = decode_profile(json.loads((OUT / "all-layers.json").read_text()))
        physical = [key for key in keys if not key["decal"]]
        self.assertEqual(len(physical), 204)
        for index, key in enumerate(physical):
            for other in physical[index + 1:]:
                ox = min(key["x"] + 1, other["x"] + 1) - max(key["x"], other["x"])
                oy = min(key["y"] + 1, other["y"] + 1) - max(key["y"], other["y"])
                self.assertFalse(ox > 1e-5 and oy > 1e-5)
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
        self.assertEqual(len(cards), 7)
        self.assertEqual(len({card.get("x") for card in cards}), 2)
        self.assertEqual(len({card.get("y") for card in cards}), 4)
        for index in range(0, 6, 2):
            left, right = cards[index:index + 2]
            self.assertEqual(left.get("y"), right.get("y"))
            self.assertLess(float(left.get("x")) + float(left.get("width")),
                            float(right.get("x")))
        profile = decode_profile(json.loads((OUT / "all-layers.json").read_text()))
        headings = [key for key in profile if key["decal"] and key["primary"] in
                    ("BASE", "FUNCTION", "SYMBOLS", "NAVIGATION", "NUMBERS", "MOUSE")]
        self.assertEqual(len(headings), 6)
        self.assertEqual(len({key["x"] for key in headings}), 2)
        self.assertEqual(len({key["y"] for key in headings}), 3)
        self.assertEqual(cards[-1].get("x"), cards[0].get("x"))
        self.assertGreater(float(cards[-1].get("y")), max(float(card.get("y")) for card in cards[:-1]))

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
