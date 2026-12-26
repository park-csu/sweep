"""Run with python3 -m unittest discover -s tests -v (no dependencies)."""
import json
import os
from pathlib import Path
import re
import struct
import unittest
from scripts import compile_preview
from scripts import export_kle
from scripts import preview_keymap

ROOT = Path(__file__).resolve().parents[1]
SHIELD = ROOT / "config/boards/shields/holykeebs_sweep"
# Holykeebs QMK 95a85359... keyboards/holykeebs/sweeq/keyboard.json.
QMK = json.loads((ROOT / "tests/fixtures/sweeq.keyboard.json").read_text())
# RP2040 GPIO -> Pro Micro connector; independently confirmed by the PCB's
# U1/U2 pin functions and row/column nets (idank/keyboards f149b9b8...).
PRO_MICRO = {"GP4": 4, "GP5": 5, "GP6": 6, "GP7": 7,
             "GP29": 21, "GP28": 20, "GP27": 19, "GP26": 18, "GP22": 15}
EXPECTED_ROWS = [PRO_MICRO[p] for p in QMK["matrix_pins"]["rows"]]
EXPECTED_COLS = [PRO_MICRO[p] for p in QMK["matrix_pins"]["cols"]]
EXPECTED_RC = [
    (key["matrix"][0] % 4,
     key["matrix"][1] + (5 if key["matrix"][0] >= 4 else 0))
    for key in QMK["layouts"]["LAYOUT_split_3x5_2"]["layout"]
]
EXPECTED_MAP = [(r << 8) + c for r, c in EXPECTED_RC]
LAYERS = "BASE FUN SYM NAV NUM".split()
RAW_ALPHAS = "qwertyuio'asdfghjkl;zxcvbnm,./"
HID_CODES = {c: 0x70004 + ord(c) - ord("a") for c in "abcdefghijklmnopqrstuvwxyz"}
HID_CODES.update({"'": 0x70034, ";": 0x70033, ",": 0x70036, ".": 0x70037, "/": 0x70038})
EXPECTED_TAPS = [HID_CODES[c] for c in RAW_ALPHAS]
LEFT_POSITIONS = [*range(0, 5), *range(10, 15), *range(20, 25), 30, 31]
RIGHT_POSITIONS = [*range(5, 10), *range(15, 20), *range(25, 30), 32, 33]

def property_text(text, name):
    return re.search(r"\b" + re.escape(name) + r"\s*=\s*<(.*?)>;", text, re.S)[1]


def numbers(text):
    return [int(value, 0) for value in re.findall(r"0x[0-9a-fA-F]+|\b\d+\b", text)]


def node_body(text, name):
    # Used only for leaf nodes, which cannot contain nested braces.
    return re.search(r"\b" + re.escape(name) + r"\s*\{([^{}]*)\}", text, re.S)[1]


def build_path(side):
    root = Path(BUILD_ROOT)
    return root / side if os.environ.get("SWEEP_BUILD_DIR") else root


def alpha_taps(dts, layer):
    bindings = property_text(node_body(dts, layer), "bindings")
    entries = re.findall(r"&\w+(?:\s+0x[0-9a-f]+)*", bindings)
    params = [numbers(binding) for binding in entries[:30]]
    return [values[-1] if values else None for values in params]



class SourceTests(unittest.TestCase):
    def test_gpio_order_matches_qmk(self):
        text = (SHIELD / "holykeebs_sweep.dtsi").read_text()
        self.assertIn('compatible = "zmk,kscan-gpio-matrix"', text)
        self.assertNotIn("zmk,kscan-gpio-direct", text)
        self.assertNotIn("input-gpios", text)
        self.assertIn(f'diode-direction = "{QMK["diode_direction"].lower()}"', text)
        for name, expected in (("row-gpios", EXPECTED_ROWS), ("col-gpios", EXPECTED_COLS)):
            pins = [int(p) for p in re.findall(r"&pro_micro\s+(\d+)", property_text(text, name))]
            self.assertEqual(pins, expected)
        self.assertEqual(len(set(EXPECTED_ROWS + EXPECTED_COLS)), 9)
        self.assertEqual(property_text(text, "row-gpios").count(
            "GPIO_ACTIVE_HIGH | GPIO_PULL_DOWN"), 4)
        for side in ("left", "right"):
            overlay = (SHIELD / f"holykeebs_sweep_{side}.overlay").read_text()
            self.assertIn('#include "holykeebs_sweep.dtsi"', overlay)
            self.assertNotIn("gpios", overlay)

    def test_transform_and_split_offset(self):
        text = (SHIELD / "holykeebs_sweep.dtsi").read_text()
        positions = re.findall(r"RC\(\s*(\d+)\s*,\s*(\d+)\s*\)", text)
        self.assertEqual([(int(r), int(c)) for r, c in positions], EXPECTED_RC)
        self.assertEqual(len(set(EXPECTED_RC)), 34)
        self.assertEqual(numbers(property_text(text, "rows")), [4])
        self.assertEqual(numbers(property_text(text, "columns")), [10])
        self.assertEqual(EXPECTED_RC[-4:], [(3, 3), (3, 4), (3, 9), (3, 8)])
        right = (SHIELD / "holykeebs_sweep_right.overlay").read_text()
        self.assertEqual(numbers(property_text(right, "col-offset")), [5])

    def test_generated_keymap_source(self):
        keymap = (ROOT / "config/holykeebs_sweep.keymap").read_text()
        self.assertEqual(keymap, compile_preview.generate(source=ROOT / "layouts/preview"))
        self.assertIn("QWERTY-position keycodes:", keymap)
        self.assertEqual(RAW_ALPHAS, "qwertyuio'asdfghjkl;zxcvbnm,./")
        self.assertEqual(LAYERS, ["BASE", "FUN", "SYM", "NAV", "NUM"])
        self.assertEqual(keymap.count("typing_combo_"), 3)
        self.assertIn("caps_word_combo_3 {", keymap)
        self.assertIn("key-positions = <7 8>;", keymap)
        self.assertIn("bindings = <&caps_word>;", keymap)
        self.assertIn("conditional_layers {", keymap)
        self.assertIn("if-layers = <L_NAV L_SYM>;", keymap)
        self.assertIn("then-layer = <L_FUN>;", keymap)
        self.assertNotIn("mouse_toggle_combo", keymap)
        self.assertNotIn("L_MOUSE", keymap)
        language_combo = node_body(keymap, "language_switch_combo")
        self.assertEqual(numbers(property_text(language_combo, "key-positions")), [31, 32])
        self.assertIn("layers = <L_BASE>;", language_combo)
        self.assertIn("bindings = <&language_switch>;", language_combo)
        self.assertIn("bindings = <&macro_tap>, <&kp LS(SPACE)>;",
                      node_body(keymap, "language_switch"))

    def test_battery_reporting_and_central_proxy(self):
        common = (ROOT / "config/holykeebs_sweep.conf").read_text().splitlines()
        for setting in ("CONFIG_ZMK_BATTERY_REPORTING=y",
                        "CONFIG_ZMK_BATTERY_REPORT_INTERVAL=60",
                        "CONFIG_ZMK_EXT_POWER=n"):
            self.assertIn(setting, common)
        left = (SHIELD / "holykeebs_sweep_left.conf").read_text().splitlines()
        for setting in ("CONFIG_ZMK_SPLIT_BLE_CENTRAL_BATTERY_LEVEL_FETCHING=y",
                        "CONFIG_ZMK_SPLIT_BLE_CENTRAL_BATTERY_LEVEL_PROXY=y"):
            self.assertIn(setting, left)
            self.assertNotIn(setting, common)

    def test_ble_uses_1m_phy(self):
        common = (ROOT / "config/holykeebs_sweep.conf").read_text().splitlines()
        self.assertIn("CONFIG_BT_CTLR_PHY_2M=n", common)

    def test_right_usb_test_is_opt_in(self):
        normal = (ROOT / "config/holykeebs_sweep.conf").read_text()
        self.assertNotIn("CONFIG_ZMK_SPLIT=n", normal)
        self.assertNotIn("right_usb_test", (ROOT / "scripts/build.sh").read_text())
        test = (ROOT / "config/right_usb_test.conf").read_text()
        for setting in ("CONFIG_ZMK_SPLIT=n", "CONFIG_ZMK_USB=y", "CONFIG_SETTINGS=n",
                        "CONFIG_BT_SETTINGS=n", 'CONFIG_ZMK_KEYBOARD_NAME="HK Right Test"'):
            self.assertIn(setting, test)


@unittest.skipUnless(os.environ.get("SWEEP_RIGHT_USB_TEST_BUILD_DIR"),
                     "Set SWEEP_RIGHT_USB_TEST_BUILD_DIR to check the standalone test image")
class RightUsbTestCompiledTests(unittest.TestCase):
    def test_standalone_right_usb(self):
        build = Path(os.environ["SWEEP_RIGHT_USB_TEST_BUILD_DIR"])
        config = (build / "zephyr/.config").read_text()
        self.assertIn("CONFIG_ZMK_USB=y\n", config)
        self.assertIn('CONFIG_ZMK_KEYBOARD_NAME="HK Right Test"', config)
        self.assertIn("# CONFIG_ZMK_SPLIT is not set", config)
        self.assertIn("# CONFIG_SETTINGS is not set", config)
        self.assertNotIn("CONFIG_BT_SETTINGS=y", config)
        dts = (build / "zephyr/zephyr.dts").read_text()
        transform = node_body(dts, "keymap_transform")
        self.assertEqual(numbers(property_text(transform, "col-offset")), [5])
        self.assertEqual(numbers(property_text(transform, "map")), EXPECTED_MAP)
        scan = node_body(dts, "kscan")
        self.assertIn('compatible = "zmk,kscan-gpio-matrix"', scan)
        self.assertIn('diode-direction = "col2row"', scan)
        for name, expected in (("row-gpios", EXPECTED_ROWS), ("col-gpios", EXPECTED_COLS)):
            gpio = property_text(scan, name)
            pins = [int(v, 0) for v in re.findall(r"&pro_micro\s+(0x[0-9a-f]+|\d+)", gpio)]
            self.assertEqual(pins, expected)
        base = property_text(node_body(dts, "BASE"), "bindings")
        self.assertEqual(base.count("&"), 34)
        image = (build / "zephyr/zmk.uf2").read_bytes()
        self.assertGreater(len(image), 512)
        self.assertEqual(len(image) % 512, 0)
        for offset in range(0, len(image), 512):
            magic0, magic1, flags, addr, size, num, total, family = struct.unpack(
                "<8I", image[offset:offset + 32])
            self.assertEqual((magic0, magic1), (0x0A324655, 0x9E5D5157))
            self.assertEqual(family, 0xADA52840)
            self.assertEqual((num, total), (offset // 512, len(image) // 512))
            self.assertTrue(flags & 0x2000)
            self.assertEqual(size, 256)
            self.assertGreaterEqual(addr, 0x26000)
            self.assertLessEqual(addr + size, 0xEC000)
            self.assertEqual(struct.unpack("<I", image[offset + 508:offset + 512])[0], 0x0AB16F30)


BUILD_ROOT = os.environ.get("SWEEP_BUILD_DIR") or os.environ.get("SWEEP_LEFT_BUILD_DIR")
COMPILED_SIDES = ("left", "right") if os.environ.get("SWEEP_BUILD_DIR") else ("left",)


@unittest.skipUnless(BUILD_ROOT, "Set SWEEP_BUILD_DIR or SWEEP_LEFT_BUILD_DIR")
class CompiledTests(unittest.TestCase):
    def test_ble_uses_1m_phy(self):
        for side in COMPILED_SIDES:
            with self.subTest(side=side):
                config = (build_path(side) / "zephyr/.config").read_text().splitlines()
                self.assertEqual(
                    [line for line in config if line in (
                        "CONFIG_BT_CTLR_PHY_2M=y", "# CONFIG_BT_CTLR_PHY_2M is not set")],
                    ["# CONFIG_BT_CTLR_PHY_2M is not set"],
                )
                self.assertNotIn("CONFIG_BT_CTLR_PHY_CODED=y", config)

    def test_battery_sensor_and_ble_reporting(self):
        for side in COMPILED_SIDES:
            with self.subTest(side=side):
                config = (build_path(side) / "zephyr/.config").read_text().splitlines()
                for setting in ("CONFIG_ZMK_BATTERY_REPORTING=y",
                                "CONFIG_ZMK_BATTERY_REPORT_INTERVAL=60",
                                "CONFIG_ZMK_BATTERY_NRF_VDDH=y", "CONFIG_BT_BAS=y",
                                "# CONFIG_ZMK_EXT_POWER is not set"):
                    self.assertIn(setting, config)
                for option in ("FETCHING", "PROXY"):
                    setting = f"CONFIG_ZMK_SPLIT_BLE_CENTRAL_BATTERY_LEVEL_{option}=y"
                    self.assertEqual(setting in config, side == "left")
                dts = (build_path(side) / "zephyr/zephyr.dts").read_text()
                self.assertIn("zmk,battery = &vbatt;", dts)
                self.assertIn('compatible = "zmk,battery-nrf-vddh";',
                              node_body(dts, "vbatt"))

    def test_generated_devicetrees_and_kconfig(self):
        for side in COMPILED_SIDES:
            with self.subTest(side=side):
                dts = (build_path(side) / "zephyr/zephyr.dts").read_text()
                scan = node_body(dts, "kscan")
                self.assertIn('compatible = "zmk,kscan-gpio-matrix"', scan)
                self.assertIn('diode-direction = "col2row"', scan)
                self.assertNotIn("input-gpios", scan)
                for name, expected, flags in (("row-gpios", EXPECTED_ROWS, 0x20),
                                               ("col-gpios", EXPECTED_COLS, 0)):
                    gpio = property_text(scan, name)
                    groups = re.findall(r"&pro_micro\s+(0x[0-9a-f]+|\d+)\s+(0x[0-9a-f]+|\d+)", gpio)
                    self.assertEqual([(int(pin, 0), int(flag, 0)) for pin, flag in groups],
                                     [(pin, flags) for pin in expected])
                transform = node_body(dts, "keymap_transform")
                self.assertEqual(numbers(property_text(transform, "map")), EXPECTED_MAP)
                self.assertEqual(numbers(property_text(transform, "rows")), [4])
                self.assertEqual(numbers(property_text(transform, "columns")), [10])
                if side == "right":
                    self.assertEqual(numbers(property_text(transform, "col-offset")), [5])
                for layer in LAYERS:
                    body = node_body(dts, layer)
                    bindings = property_text(body, "bindings")
                    self.assertEqual(bindings.count("&"), 34, layer)
                base = property_text(node_body(dts, "BASE"), "bindings")
                self.assertEqual(base.count("&"), 34)
                self.assertEqual(alpha_taps(dts, "BASE"), EXPECTED_TAPS)
                self.assertEqual(len(re.findall(r"typing_combo_\d+\s*\{", dts)), 3)
                nav = export_kle.bindings(node_body(dts, "NAV"))
                mouse = export_kle.bindings(node_body(dts, "MOUSE"))
                self.assertEqual(nav[0], {"behavior": "none", "params": []})
                self.assertFalse(any(item["behavior"] in ("mmv", "msc", "mkp")
                                     for item in nav))
                self.assertEqual(nav[20:30], [{"behavior": "none", "params": []}] * 10)
                self.assertEqual([nav[p] for p in range(10, 14)], [
                    {"behavior": "kp", "params": [0x700E3]},
                    {"behavior": "kp", "params": [0x700E2]},
                    {"behavior": "kp", "params": [0x700E0]},
                    {"behavior": "kp", "params": [0x700E1]},
                ])
                self.assertEqual([nav[p] for p in range(15, 19)], [
                    {"behavior": "kp", "params": [0x70050]},
                    {"behavior": "kp", "params": [0x70051]},
                    {"behavior": "kp", "params": [0x70052]},
                    {"behavior": "kp", "params": [0x7004F]},
                ])
                self.assertEqual([mouse[p] for p in range(15, 19)], [
                    {"behavior": "mmv", "params": [0xFDA80000]},
                    {"behavior": "mmv", "params": [0x258]},
                    {"behavior": "mmv", "params": [0xFDA8]},
                    {"behavior": "mmv", "params": [0x2580000]},
                ])
                self.assertEqual([mouse[p] for p in range(25, 29)], [
                    {"behavior": "msc", "params": [0xFFF60000]},
                    {"behavior": "msc", "params": [0xFFF6]},
                    {"behavior": "msc", "params": [0xA]},
                    {"behavior": "msc", "params": [0xA0000]},
                ])
                self.assertEqual([mouse[p] for p in range(30, 34)], [
                    {"behavior": "mkp", "params": [1]},
                    {"behavior": "mkp", "params": [4]},
                    {"behavior": "to", "params": [0]},
                    {"behavior": "mkp", "params": [2]},
                ])
                self.assertEqual(mouse[0], {"behavior": "none", "params": []})
                self.assertFalse(any(item["behavior"] in ("p_mt", "b_mt")
                                     for item in mouse))
                self.assertEqual(nav[30], {"behavior": "kp", "params": [0x7002A]})
                for node, left in (("home_mod_left", True), ("home_mod_right", False)):
                    guard = node_body(dts, node)
                    self.assertIn('flavor = "balanced"', guard)
                    self.assertEqual(numbers(property_text(guard, "hold-trigger-key-positions")),
                                     RIGHT_POSITIONS if left else LEFT_POSITIONS)
                    self.assertIn("hold-trigger-on-release;", guard)
                    self.assertEqual(numbers(property_text(guard, "require-prior-idle-ms")), [125])
                    self.assertEqual(numbers(property_text(guard, "tapping-term-ms")), [200])
                    self.assertEqual(numbers(property_text(guard, "quick-tap-ms")), [100])
                self.assertEqual(export_kle.bindings(node_body(dts, "BASE"))[30:], [
                    {"behavior": "p_lt", "params": [4, 0x7002A]},
                    {"behavior": "p_lt", "params": [1, 0x70028]},
                    {"behavior": "p_lt", "params": [3, 0x7002B]},
                    {"behavior": "p_lt", "params": [2, 0x7002C]},
                ])
                for name, flavor, term, quick in (
                        ("base_mod_tap", "balanced", 150, 100),
                        ("punctuation_mod_tap", "tap-preferred", 200, 100),
                        ("thumb_layer_tap", "balanced", 150, 0),
                        ("combo_tap", "tap-preferred", 150, 0)):
                    body = node_body(dts, name)
                    self.assertIn(f'flavor = "{flavor}"', body)
                    self.assertEqual(numbers(property_text(body, "tapping-term-ms")), [term])
                    self.assertEqual(numbers(property_text(body, "quick-tap-ms")), [quick])
                self.assertEqual(re.findall(r"&\w+", property_text(
                    node_body(dts, "combo_tap"), "bindings")), ["&none", "&kp"])
                mouse_combo = node_body(dts, "mouse_toggle_combo")
                self.assertEqual(export_kle.bindings(mouse_combo),
                                 [{"behavior": "tog", "params": [5]}])
                self.assertEqual(numbers(property_text(mouse_combo, "key-positions")), [30, 33])
                self.assertEqual(numbers(property_text(mouse_combo, "layers")), [0, 5])
                self.assertEqual(numbers(property_text(mouse_combo, "timeout-ms")), [100])
                self.assertIn("slow-release;", mouse_combo)
                language_combo = node_body(dts, "language_switch_combo")
                self.assertEqual(export_kle.bindings(language_combo),
                                 [{"behavior": "language_switch", "params": []}])
                self.assertEqual(numbers(property_text(language_combo, "key-positions")), [31, 32])
                self.assertEqual(numbers(property_text(language_combo, "layers")), [0])
                self.assertEqual(numbers(property_text(language_combo, "timeout-ms")), [100])
                self.assertIn("slow-release;", language_combo)
                language_macro = node_body(dts, "language_switch")
                self.assertIn('compatible = "zmk,behavior-macro";', language_macro)
                self.assertEqual(numbers(property_text(language_macro, "tap-ms")), [20])
                self.assertEqual(numbers(property_text(language_macro, "wait-ms")), [0])
                self.assertEqual(export_kle.bindings(language_macro), [
                    {"behavior": "macro_tap", "params": []},
                    {"behavior": "kp", "params": [0x207002C]},
                ])
                self.assertNotIn("macro_pause_for_release", language_macro)
                for i, positions in enumerate(([1, 2], [2, 3], [1, 2, 3])):
                    body = node_body(dts, f"typing_combo_{i}")
                    self.assertEqual(numbers(property_text(body, "layers")), [0])
                    self.assertEqual(numbers(property_text(body, "key-positions")), positions)
                    self.assertEqual(numbers(property_text(body, "timeout-ms")), [25])
                    self.assertIn("slow-release;", body)
                geometry = QMK["layouts"]["LAYOUT_split_3x5_2"]["layout"]
                for layer_id, node in ((0, "BASE"), (2, "SYM"), (4, "NUM")):
                    layer = preview_keymap.read_layer(
                        ROOT / f"layouts/preview/{layer_id:02d}-{node.lower()}.json")
                    keys = {(key["x"], key["y"]): key for key in layer["keys"]}
                    expected = [keys[p["x"], p["y"]]["primary"].split(" / ")[0]
                                for p in geometry[:30]]
                    actual = [export_kle.key_legend(code, "colemak").primary
                              for code in alpha_taps(dts, node)]
                    self.assertEqual(actual, expected, node)
                fun = export_kle.bindings(node_body(dts, "FUN"))
                for position, code in ((7, 0xC00E9), (27, 0xC00EA),
                                       (8, 0xC006F), (28, 0xC0070)):
                    self.assertEqual(fun[position], {"behavior": "kp", "params": [code]})
                self.assertEqual(fun[27], {"behavior": "kp", "params": [0xC00EA]})
                self.assertEqual(fun[28], {"behavior": "kp", "params": [0xC0070]})
                config = (build_path(side) / "zephyr/.config").read_text()
                for setting in ("CONFIG_ZMK_SPLIT=y", "CONFIG_ZMK_POINTING=y", "CONFIG_ZMK_SLEEP=y"):
                    self.assertIn(setting, config)
                central = "CONFIG_ZMK_SPLIT_ROLE_CENTRAL=y"
                self.assertEqual(central in config, side == "left")

    def test_uf2_images(self):
        build = Path(BUILD_ROOT)
        targets = [side for side in COMPILED_SIDES]
        if "SWEEP_BUILD_DIR" in os.environ:
            targets.append("settings-reset")
        for target in targets:
            with self.subTest(target=target):
                path = build / target if os.environ.get("SWEEP_BUILD_DIR") else build_path(target)
                data = (path / "zephyr/zmk.uf2").read_bytes()
                self.assertEqual(len(data) % 512, 0)
                count = len(data) // 512
                self.assertGreater(count, 1)
                for index in range(count):
                    block = data[index * 512:(index + 1) * 512]
                    magic0, magic1, flags, addr, size, num, total, family = struct.unpack("<8I", block[:32])
                    self.assertEqual((magic0, magic1), (0x0A324655, 0x9E5D5157))
                    self.assertEqual(struct.unpack("<I", block[-4:])[0], 0x0AB16F30)
                    self.assertTrue(flags & 0x2000)
                    self.assertEqual(family, 0xADA52840)
                    self.assertEqual((num, total), (index, count))
                    self.assertEqual(size, 256)
                    self.assertGreaterEqual(addr, 0x26000)
                    self.assertLessEqual(addr + size, 0xEC000)


if __name__ == "__main__":
    unittest.main()
