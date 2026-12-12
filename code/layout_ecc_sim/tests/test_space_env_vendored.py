"""The desktop product must not depend on a sibling tcas checkout."""
import importlib.util
import os
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
SPACE_ENV = os.path.join(ROOT, "space_env")


def _load_orbit_env():
    path = os.path.join(ROOT, "desktop", "orbit_env.py")
    spec = importlib.util.spec_from_file_location("desktop_orbit_env_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestVendoredSpaceEnv(unittest.TestCase):
    def test_vendored_tree_complete_for_frozen_meo(self):
        required = [
            "orbit_seu/mission.py",
            "orbit_seu/webapp/index.html",
            "examples/xc7vx690t_measured_meo.json",
            "env_data/spenvis_let/spenvis_H.let.txt",
            "env_data/spenvis_let/spenvis_Z29-92.let.txt",
            "env_data/oneill_lis_coefficients.csv",
            "PROVENANCE.md",
        ]
        for rel in required:
            self.assertTrue(os.path.isfile(os.path.join(SPACE_ENV, rel)), rel)

    def test_orbit_env_prefers_vendored_tree(self):
        mod = _load_orbit_env()
        lib, env, cfg = mod._roots()
        self.assertEqual(os.path.normpath(lib), os.path.normpath(SPACE_ENV))
        self.assertEqual(os.path.normpath(env), os.path.normpath(SPACE_ENV))
        self.assertTrue(os.path.isfile(cfg))


if __name__ == "__main__":
    unittest.main()
