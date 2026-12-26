"""Acceptance tests for compiling the five-layer preview into a keymap."""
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
        self.assertIn("&kp H  &kp J  &kp K  &kp L  &kp SEMI", generated)
        self.assertIn("&kp LS(P)  &kp P", generated)  # Logical colon & semicolon on Symbols.
        self.assertNotIn("&hm_", generated)
        self.assertNotIn("L_MOUSE", generated)
        self.assertNotIn("mouse.h", generated)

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
            self.assertIn("continue-list = <UNDERSCORE MINUS BACKSPACE DELETE>;", generated)

    def test_one_shot_mods_caps_word_and_conditional_layer(self):
        generated = compile_preview.generate(source=SOURCE)
        self.assertIn("&sk {\n    release-after-ms = <1000>;\n    quick-release;\n    ignore-modifiers;\n};", generated)
        self.assertIn("&caps_word {\n    continue-list = <UNDERSCORE MINUS BACKSPACE DELETE SEMI>;\n};", generated)
        self.assertIn("p_lt: thumb_layer_tap", generated)
        self.assertIn("quick-tap-ms = <0>", generated)
        self.assertIn("conditional_layers {", generated)
        self.assertIn("if-layers = <L_NAV L_SYM>;", generated)
        self.assertIn("then-layer = <L_FUN>;", generated)
        self.assertEqual(generated.count("&ctap"), 3)
        self.assertIn("caps_word_combo_3 {", generated)
        self.assertIn("key-positions = <7 8>;", generated)
        self.assertIn("bindings = <&caps_word>;", generated)
        self.assertIn("bindings = <&bt BT_SEL 1>, <&bt BT_CLR>;", generated)
        self.assertIn("bindings = <&bt BT_SEL 1>, <&bt_clear1>;", generated)
        for layer in compile_preview.NODES:
            body = re.search(rf"\b{layer}\s*\{{([^{{}}]*)\}}", generated)[1]
            self.assertEqual(body.count("&"), 34)

    def test_language_switch_is_a_single_tap_on_inner_thumb_press(self):
        generated = compile_preview.generate()
        combo = re.search(r"\blanguage_switch_combo\s*\{([^{}]*)\}", generated)[1]
        self.assertIn("key-positions = <31 32>;", combo)
        self.assertIn("layers = <L_BASE>;", combo)
        self.assertIn("timeout-ms = <100>;", combo)
        self.assertIn("bindings = <&language_switch>;", combo)
        self.assertNotIn("&ctap", combo)
        macro = re.search(r"\blanguage_switch:\s*language_switch\s*\{([^{}]*)\}", generated)[1]
        self.assertIn('compatible = "zmk,behavior-macro";', macro)
        self.assertIn("tap-ms = <20>;", macro)
        self.assertIn("wait-ms = <0>;", macro)
        self.assertIn("bindings = <&macro_tap>, <&kp LS(SPACE)>;", macro)
        self.assertNotIn("pause_for_release", macro)

    def test_language_switch_metadata_is_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            for path in SOURCE.glob("[0-9][0-9]-*.json"):
                shutil.copyfile(path, source / path.name)
            base = source / "00-base.json"
            original = json.loads(base.read_text())
            for field, value in (("key_positions", [30, 33]), ("layers", ["BASE", "NAV"]),
                                 ("timeout_ms", 0), ("timeout_ms", True),
                                 ("timeout_ms", "100"), ("tap_only", True),
                                 ("keycode", "SPACE"), ("action", "unexpected"),
                                 ("keys", ["Bksp", "Space"]), ("thumb_chord", False)):
                with self.subTest(field=field, value=value):
                    data = json.loads(json.dumps(original))
                    combo = next(c for c in data[0]["combos"] if c.get("type") == "key_tap")
                    combo[field] = value
                    base.write_text(json.dumps(data))
                    with self.assertRaisesRegex(ValueError, "key-tap"):
                        compile_preview.generate(source)
            data = json.loads(json.dumps(original))
            data[0]["combos"].append(next(
                c for c in data[0]["combos"] if c.get("type") == "key_tap"))
            base.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Only one language-switch"):
                compile_preview.generate(source)

    def test_sticky_modifier_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            for path in SOURCE.glob("[0-9][0-9]-*.json"):
                shutil.copyfile(path, source / path.name)
            nav = source / "03-nav.json"
            data = json.loads(nav.read_text())
            data[1][0]["zmk"] = "&sk INVALID"
            nav.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Unsupported sticky modifier"):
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
