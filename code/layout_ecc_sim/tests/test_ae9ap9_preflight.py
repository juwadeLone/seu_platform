import os
import sys
import tempfile
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "space_env"))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orbit_seu.ae9ap9_preflight import preflight


class TestAe9Ap9Preflight(unittest.TestCase):
    def test_missing_executable_is_explicit(self):
        out = preflight({"environment": {"ae9ap9": {
            "exe_path": "/definitely/not/installed/irene"}}})
        self.assertFalse(out["ready_for_smoke_run"])
        self.assertIn("missing", out["status"])
        exe = next(c for c in out["checks"] if c["name"] == "executable")
        self.assertFalse(exe["ok"])

    def test_fake_executable_can_pass_executable_check(self):
        with tempfile.TemporaryDirectory() as td:
            exe = os.path.join(td, "irene")
            with open(exe, "w") as fh:
                fh.write("#!/bin/sh\nexit 0\n")
            os.chmod(exe, 0o755)
            out = preflight({"environment": {"ae9ap9": {
                "exe_path": exe, "work_dir": os.path.join(td, "runs")}}})
        exe_check = next(c for c in out["checks"] if c["name"] == "executable")
        self.assertTrue(exe_check["ok"])
        self.assertIn("AE9/AP9-IRENE", out["note"])


if __name__ == "__main__":
    unittest.main()
