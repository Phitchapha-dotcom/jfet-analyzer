import subprocess
import sys
import unittest


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "src.main", "--no-show", *args],
        capture_output=True,
        text=True,
    )


class TestCli(unittest.TestCase):
    def test_default_run_prints_qpoint(self):
        r = run_cli()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("IDQ", r.stdout)
        self.assertIn("Saturation", r.stdout)

    def test_low_vdd_warns(self):
        r = run_cli("--vdd", "6")
        self.assertIn("WARNING", r.stdout)

    def test_positive_vp_errors(self):
        r = run_cli("--vp", "4")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
