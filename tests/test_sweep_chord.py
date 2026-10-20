import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SweepChordTests(unittest.TestCase):
    def test_host_state_machine(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "sweep_chord_test"
            subprocess.run([
                "cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                "-I", str(ROOT / "src"),
                str(ROOT / "tests/fixtures/sweep_chord_test.c"),
                "-o", str(executable),
            ], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
