"""Acceptance tests for compiling the six-layer preview into a keymap."""
from pathlib import Path
import json
import re
import shutil
import tempfile
import unittest

from scripts import compile_preview

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "layouts/preview"
OUTPUT = ROOT / "config/holykeebs_sweep.keymap"


class CompilePreviewTests(unittest.TestCase):
    def test_generation_is_reproducible_and_qwerty_for_host_colemak(self):
        generated = compile_preview.generate(source=SOURCE)
        self.assertEqual(generated, compile_preview.generate(source=SOURCE))
        self.assertEqual(OUTPUT.read_text(), generated)
        self.assertIn("&kp Q  &kp W  &kp E  &kp R  &kp T", generated)
        self.assertIn("&kp H  &hm_right LSHIFT J  &hm_right LCTRL K  "
                      "&hm_right LALT L  &hm_right LGUI SEMI", generated)
        self.assertIn("&kp P  &kp LBKT", generated)  # Logical semicolon on Symbols.
        self.assertIn("&kp LS(P)", generated)  # Logical colon, now a plain tap.
        self.assertNotIn("miryoku/mapping", generated)

    def test_host_mapping_preserves_letters_and_punctuation(self):
        for logical, raw in (("F", "E"), ("P", "R"), ("O", "SEMI"),
                             ("SEMI", "P"), ("COLON", "LS(P)"),
                             ("COMMA", "COMMA"), ("LT", "LT"),
                             ("LC(F)", "LC(E)"), ("LC(LS(P))", "LC(LS(R))"),
                             ("LC(LS(SEMI))", "LC(LS(P))"),
                             ("LA(COLON)", "LA(LS(P))")):
            self.assertEqual(compile_preview.host_code(logical, "colemak"), raw)
            self.assertEqual(compile_preview.host_code(logical, "us"), logical)
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            for path in SOURCE.glob("[0-9][0-9]-*.json"):
                shutil.copyfile(path, source / path.name)
            base = source / "00-base.json"
            data = json.loads(base.read_text())
            data[0]["preview"]["host_layout"] = "us"
            base.write_text(json.dumps(data))
            generated = compile_preview.generate(source)
            self.assertIn("&kp Q  &kp W  &kp F  &kp P  &kp G", generated)

    def test_timing_combos_and_mouse_bindings(self):
        generated = compile_preview.generate(source=SOURCE)
        self.assertIn("b_mt: base_mod_tap", generated)
        self.assertIn("p_mt: punctuation_mod_tap", generated)
        self.assertIn("tapping-term-ms = <200>", generated)
        self.assertIn("quick-tap-ms = <0>", generated)
        self.assertIn("&mmv MOVE_LEFT", generated)
        self.assertIn("&mkp LCLK", generated)
        self.assertIn("&mkp MCLK", generated)
        self.assertIn("&mkp RCLK", generated)
        self.assertEqual(generated.count("&ctap"), 3)
        self.assertIn("#define L_MOUSE 5", generated)
        self.assertIn("layers = <L_BASE L_MOUSE>;", generated)
        self.assertIn("key-positions = <30 33>;", generated)
        self.assertIn("bindings = <&tog L_MOUSE>;", generated)
        self.assertNotIn("mouse_toggle_tap", generated)
        self.assertIn("&msc SCRL_UP", generated)
        self.assertIn("&to 0", generated)
        self.assertIn("bindings = <&bt BT_SEL 1>, <&bt BT_CLR>;", generated)
        self.assertIn("bindings = <&bt BT_SEL 1>, <&bt_clear1>;", generated)

    def test_mouse_toggle_metadata_is_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            for path in SOURCE.glob("[0-9][0-9]-*.json"):
                shutil.copyfile(path, source / path.name)
            base = source / "00-base.json"
            data = json.loads(base.read_text())
            original = json.loads(base.read_text())
            for field, value in (("key_positions", [29, 33]), ("layers", ["BASE"]),
                                 ("layer", "NAV"), ("timeout_ms", 0),
                                 ("timeout_ms", True), ("tap_only", True),
                                 ("action", "unexpected"), ("keys", ["Q", "Space"]),
                                 ("thumb_chord", False)):
                with self.subTest(field=field, value=value):
                    data = json.loads(json.dumps(original))
                    data[0]["combos"][-1][field] = value
                    base.write_text(json.dumps(data))
                    with self.assertRaisesRegex(ValueError, "layer-toggle"):
                        compile_preview.generate(source)
            data = json.loads(json.dumps(original))
            data[0]["combos"].append(data[0]["combos"][-1])
            base.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Only one Mouse"):
                compile_preview.generate(source)

    def test_home_mod_guards_are_per_hand_and_base_only(self):
        generated = compile_preview.generate()
        for side, positions in (
                ("left", [5, 6, 7, 8, 9, 15, 16, 17, 18, 19, 25, 26, 27, 28, 29, 32, 33]),
                ("right", [0, 1, 2, 3, 4, 10, 11, 12, 13, 14, 20, 21, 22, 23, 24, 30, 31])):
            body = re.search(rf"\bhome_mod_{side}\s*\{{([^{{}}]*)\}}", generated)[1]
            self.assertIn('flavor = "balanced"', body)
            self.assertIn("require-prior-idle-ms = <125>", body)
            self.assertIn("tapping-term-ms = <200>", body)
            self.assertIn("hold-trigger-on-release;", body)
            self.assertIn("hold-trigger-key-positions = <"
                          + " ".join(map(str, positions)) + ">", body)
        default = re.search(r"\bbase_mod_tap\s*\{([^{}]*)\}", generated)[1]
        self.assertNotIn("require-prior-idle", default)
        self.assertIn("tapping-term-ms = <150>", default)
        for layer in compile_preview.NODES:
            body = re.search(rf"\b{layer}\s*\{{([^{{}}]*)\}}", generated)[1]
            self.assertEqual(body.count("&"), 34)
            if layer != "BASE":
                self.assertNotIn("&hm_", body)

    def test_mouse_toggle_is_direct_without_a_release_deadline(self):
        generated = compile_preview.generate()
        body = re.search(r"\bmouse_toggle_combo\s*\{([^{}]*)\}", generated)[1]
        self.assertIn("timeout-ms = <100>", body)
        self.assertEqual(re.findall(r"bindings\s*=\s*<([^>]+)>", body), ["&tog L_MOUSE"])
        self.assertNotIn("tapping-term", body)
        self.assertNotIn("toggle_tap", generated)

    def test_mouse_raw_bindings_reject_unknown_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            for path in SOURCE.glob("[0-9][0-9]-*.json"):
                shutil.copyfile(path, source / path.name)
            mouse = source / "05-mouse.json"
            original = json.loads(mouse.read_text())
            for value in ("&mmv MOVE_DIAGONAL", "&msc MOVE_UP", "&mkp INVALID", "&to 99"):
                with self.subTest(value=value):
                    data = json.loads(json.dumps(original))
                    data[1][0]["zmk"] = value
                    mouse.write_text(json.dumps(data))
                    with self.assertRaisesRegex(ValueError, "Unsupported ZMK binding"):
                        compile_preview.generate(source)

    def test_check_rejects_stale_keymap(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "keymap"
            destination.write_text("stale")
            with self.assertRaises(ValueError):
                compile_preview.export(source=SOURCE, destination=destination, check=True)
            compile_preview.export(source=SOURCE, destination=destination)
            self.assertEqual(compile_preview.export(source=SOURCE, destination=destination,
                                                   check=True), destination.read_text())


if __name__ == "__main__":
    unittest.main()
