"""Check that a checkout includes the complete firmware build inputs."""
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
INPUTS = (
    "build.yaml",
    ".github/workflows/build.yml",
    "CMakeLists.txt",
    "Kconfig",
    "zephyr/module.yml",
    "dts/bindings/kscan/zmk,kscan-sweep-power.yaml",
    "src/sweep_power.c",
    "src/sweep_chord.h",
    "src/sweep_wake.h",
    "config/west.yml",
    "config/holykeebs_sweep.conf",
    "config/holykeebs_sweep.keymap",
    "config/boards/shields/holykeebs_sweep/Kconfig.shield",
    "scripts/build.sh",
    "scripts/compile_preview.py",
    "scripts/preview_keymap.py",
    "scripts/export_kle.py",
)


class RepositoryTests(unittest.TestCase):
    def test_build_inputs_are_present(self):
        for path in INPUTS:
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).is_file())

    @unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(),
                         "Requires a Git checkout")
    def test_build_inputs_are_not_ignored(self):
        result = subprocess.run(
            ["git", "check-ignore", "--no-index", "--stdin"],
            cwd=ROOT, input="\n".join(INPUTS) + "\n",
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
