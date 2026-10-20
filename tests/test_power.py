"""Build wiring checks complement the host-executed C hold/wake tests."""
import os
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SHIELD = ROOT / "config/boards/shields/holykeebs_sweep"


class PowerSourceTests(unittest.TestCase):
    def test_one_second_hold_and_raw_wake_debounce(self):
        chord = (ROOT / "src/sweep_chord.h").read_text()
        wake = (ROOT / "src/sweep_wake.h").read_text()
        self.assertIn("#define SWEEP_CHORD_HOLD_MS 1000", chord)
        self.assertIn("#define SWEEP_WAKE_DEBOUNCE_MS 30", wake)
        self.assertIn("SWEEP_CHORD_HOLD_MS", wake)
        source = (ROOT / "src/sweep_power.c").read_text()
        self.assertIn("sweep_wake_update(&guard, pressed, CHORD_MASK, k_uptime_get())", source)
        # The runtime scanner already debounces sleep-chord events.
        config = (ROOT / "config/holykeebs_sweep.conf").read_text()
        self.assertIn("CONFIG_ZMK_KSCAN_DEBOUNCE_PRESS_MS=5", config)
        self.assertIn("CONFIG_ZMK_KSCAN_DEBOUNCE_RELEASE_MS=5", config)

    def test_local_physical_chords_and_reused_wake_pins(self):
        dts = (SHIELD / "holykeebs_sweep.dtsi").read_text()
        coords = [(int(r), int(c)) for r, c in re.findall(r"RC\((\d+),(\d+)\)", dts)]
        self.assertEqual(coords[10:14], [(1, c) for c in range(4)])  # ASDF
        self.assertEqual(coords[16:20], [(1, c) for c in (8, 7, 6, 5)])  # JKL;
        raw = "qwertyuio'asdfghjkl;zxcvbnm,./"
        self.assertEqual(raw[10:14], "asdf")
        self.assertEqual(raw[16:20], "jkl;")
        self.assertIn("gpios = <&pro_micro 5 (GPIO_ACTIVE_HIGH | GPIO_PULL_DOWN)>", dts)
        extra = re.search(r"extra-gpios\s*=\s*<(.*?)>;", dts, re.S)[1]
        self.assertEqual([int(pin) for pin in re.findall(r"&pro_micro\s+(\d+)", extra)],
                         [21, 20, 19, 18])
        self.assertEqual(extra.count("GPIO_ACTIVE_HIGH"), 4)
        self.assertIn("wakeup-sources = <&travel_waker>", dts)
        source = (ROOT / "src/sweep_power.c").read_text()
        self.assertIn("#define WAKE_ROW 1", source)
        self.assertNotIn("#define WAKE_COL ", source)
        self.assertIn("CHORD_MASK & BIT(WAKE_ROW * COL_COUNT + c)", source)
        self.assertIn("#define CHORD_MASK (BIT(5) | BIT(6) | BIT(7) | BIT(8))", source)

    def test_module_and_test_image_wiring(self):
        self.assertTrue((ROOT / "zephyr/module.yml").is_file())
        self.assertIn("if(CONFIG_SWEEP_POWER)", (ROOT / "CMakeLists.txt").read_text())
        kconfig = (ROOT / "Kconfig").read_text()
        self.assertIn("depends on ZMK_SPLIT && SETTINGS", kconfig)
        self.assertIn("select ZMK_PM_SOFT_OFF", kconfig)
        for name in ("build.sh", "build-right-usb-test.sh"):
            self.assertIn('-DZMK_EXTRA_MODULES="$root"',
                          (ROOT / "scripts" / name).read_text())
        overlay = (ROOT / "config/right_usb_test.overlay").read_text()
        self.assertIn("zmk,kscan = &kscan0", overlay)
        self.assertIn("&travel_scan", overlay)
        self.assertIn('status = "disabled"', overlay)


@unittest.skipUnless(os.environ.get("SWEEP_BUILD_DIR"), "Set SWEEP_BUILD_DIR")
class PowerCompiledTests(unittest.TestCase):
    def test_normal_images_have_guard_and_soft_off(self):
        build = Path(os.environ["SWEEP_BUILD_DIR"])
        for side in ("left", "right"):
            with self.subTest(side=side):
                config = (build / side / "zephyr/.config").read_text().splitlines()
                for setting in ("CONFIG_SWEEP_POWER=y", "CONFIG_ZMK_PM_SOFT_OFF=y",
                                "CONFIG_ZMK_GPIO_KEY_WAKEUP_TRIGGER=y",
                                "CONFIG_SETTINGS_NVS=y", "CONFIG_POWEROFF=y"):
                    self.assertIn(setting, config)
                self.assertNotIn("CONFIG_INPUT_GPIO_KEYS=y", config)
                dts = (build / side / "zephyr/zephyr.dts").read_text()
                self.assertIn("zmk,kscan = &travel_scan;", dts)
                self.assertIn('compatible = "zmk,kscan-sweep-power";', dts)
                self.assertIn("kscan = < &travel_scan >;", dts)
                self.assertIn("kscan = < &kscan0 >;", dts)
                self.assertIn("wakeup-sources = < &travel_waker >;", dts)
                extra = re.search(r"extra-gpios\s*=\s*<(.*?)>;", dts, re.S)[1]
                pins = re.findall(
                    r"&pro_micro\s+(0x[0-9a-f]+|\d+)\s+(0x[0-9a-f]+|\d+)", extra)
                self.assertEqual([(int(pin, 0), int(flags, 0)) for pin, flags in pins],
                                 [(21, 0), (20, 0), (19, 0), (18, 0)])
                link_map = (build / side / "zephyr/zmk.map").read_text()
                self.assertTrue("sweep_power.c.obj" in link_map)
                self.assertRegex(
                    link_map,
                    r"\.z_init_APPLICATION1_0_\s+0x[0-9a-f]+\s+0x8 "
                    r"app/libapp\.a\(sweep_power\.c\.obj\)",
                    "The guard must run at APPLICATION/1, before BLE/USB initialization")
                self.assertLess(link_map.index(" .z_init_APPLICATION1_0_"),
                                link_map.index(" .z_init_APPLICATION50_0_"))

    def test_reset_image_excludes_guard(self):
        build = Path(os.environ["SWEEP_BUILD_DIR"]) / "settings-reset"
        config = (build / "zephyr/.config").read_text()
        self.assertNotIn("CONFIG_SWEEP_POWER=y", config)
        self.assertNotIn("sweep_power.c.obj", (build / "zephyr/zmk.map").read_text())

    @unittest.skipUnless(os.environ.get("SWEEP_RIGHT_USB_TEST_BUILD_DIR"),
                         "Set SWEEP_RIGHT_USB_TEST_BUILD_DIR")
    def test_standalone_image_excludes_guard(self):
        build = Path(os.environ["SWEEP_RIGHT_USB_TEST_BUILD_DIR"])
        config = (build / "zephyr/.config").read_text()
        self.assertNotIn("CONFIG_SWEEP_POWER=y", config)
        self.assertNotIn("CONFIG_ZMK_PM_SOFT_OFF=y", config)
        dts = (build / "zephyr/zephyr.dts").read_text()
        self.assertIn("zmk,kscan = &kscan0;", dts)
        self.assertIn("kscan = < &kscan0 >;", dts)
        self.assertNotIn("sweep_power.c.obj", (build / "zephyr/zmk.map").read_text())
