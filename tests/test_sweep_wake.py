import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SweepWakeTests(unittest.TestCase):
    def test_host_state_machine(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "sweep_wake_test"
            subprocess.run([
                "cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                str(ROOT / "tests/fixtures/sweep_wake_test.c"),
                "-o", str(executable),
            ], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
