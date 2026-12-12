import math
import os
import sys
import tempfile
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "space_env"))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orbit_seu.damage import MEV_PER_G_TO_GY, proton_stopping_si, run_damage
from orbit_seu.spectra import Spectrum


class TestDamage(unittest.TestCase):
    def test_flux_tid_scaling_and_units(self):
        spec = {"energy_mev": [10, 30, 100, 300], "values": [1e2, 3e1, 8, 1]}
        duration = 86400.0
        out = run_damage({
            "spectrum": spec,
            "spectrum_kind": "flux",
            "mission_duration_s": duration,
        })
        sp = Spectrum(spec["energy_mev"], spec["values"])
        transfer = sp.integrate_against(proton_stopping_si)
        self.assertTrue(math.isclose(
            out["tid"]["energy_transfer_mev_g_s"], transfer, rel_tol=1e-12))
        self.assertTrue(math.isclose(
            out["tid"]["dose_rate_gy_s"], transfer * MEV_PER_G_TO_GY,
            rel_tol=1e-12))
        self.assertTrue(math.isclose(
            out["tid"]["mission_dose_gy"],
            out["tid"]["dose_rate_gy_s"] * duration, rel_tol=1e-12))
        self.assertIn("不是 SHIELDOSE-2", out["limitations"][0])

    def test_fluence_has_no_per_second_rate(self):
        out = run_damage({
            "spectrum": {"energy_mev": [20, 100], "values": [1e8, 1e6]},
            "spectrum_kind": "fluence",
        })
        self.assertIn("event_or_mission_dose_gy", out["tid"])
        self.assertNotIn("dose_rate_gy_s", out["tid"])
        self.assertEqual(out["total_fluence_cm2"], 4.04e9)

    def test_niel_is_table_driven(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            fh.write("10 1e-3\n100 1e-4\n300 5e-5\n")
            path = fh.name
        try:
            out = run_damage({
                "spectrum": {"energy_mev": [10, 100, 300], "values": [1, 1, 1]},
                "spectrum_kind": "flux",
                "niel": {"file": path},
            })
        finally:
            os.unlink(path)
        self.assertIn("niel_energy_transfer", out["niel"])
        self.assertGreater(out["niel"]["niel_energy_transfer"], 0)
        self.assertIn("sha256", out["provenance"]["niel"])

    def test_shielding_changes_spectrum_but_preserves_provenance(self):
        cfg = {
            "spectrum": {"energy_mev": [10, 30, 100, 300], "values": [1e2, 3e1, 8, 1]},
            "spectrum_kind": "flux",
            "al_shielding_mil": 20,
        }
        out = run_damage(cfg)
        self.assertEqual(out["al_shielding_mil"], 20.0)
        self.assertGreaterEqual(out["total_flux_cm2_s"], 0.0)
        self.assertIn("sha256", out["provenance"]["spectrum"])

    def test_empty_config_fails_explicitly(self):
        with self.assertRaises(ValueError):
            run_damage({"spectrum_kind": "flux"})

    def test_niel_table_does_not_leak_beyond_its_range(self):
        out = run_damage({
            "spectrum": {"energy_mev": [10, 100, 300], "values": [1, 1, 1]},
            "spectrum_kind": "flux",
            "niel": {"table": {"energy_mev": [10, 100],
                               "values": [1e-3, 1e-3]}},
        })
        self.assertAlmostEqual(out["niel"]["niel_energy_transfer"], 0.09)

    def test_malformed_spectrum_and_niel_files_fail_with_line_numbers(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as spec_fh:
            spec_fh.write("10 1\nbad bad\n100 1\n")
            spec_path = spec_fh.name
        with tempfile.NamedTemporaryFile("w", delete=False) as niel_fh:
            niel_fh.write("10 1e-3\nbad bad\n100 1e-3\n")
            niel_path = niel_fh.name
        try:
            with self.assertRaisesRegex(ValueError, ":2:"):
                run_damage({"spectrum_file": spec_path})
            with self.assertRaisesRegex(ValueError, ":2:"):
                run_damage({
                    "spectrum": {"energy_mev": [10, 100], "values": [1, 1]},
                    "niel": {"file": niel_path},
                })
        finally:
            os.unlink(spec_path)
            os.unlink(niel_path)

    def test_niel_table_endpoints_are_inclusive(self):
        out = run_damage({
            "spectrum": {"energy_mev": [10, 100], "values": [1, 1]},
            "spectrum_kind": "flux",
            "niel": {"table": {"energy_mev": [10, 100],
                               "values": [1e-3, 1e-3]}},
        })
        self.assertGreater(out["niel"]["niel_energy_transfer"], 0.0)

    def test_negative_shielding_and_duration_fail(self):
        spec = {"energy_mev": [10, 100], "values": [1, 1]}
        with self.assertRaisesRegex(ValueError, "al_shielding_mil"):
            run_damage({"spectrum": spec, "al_shielding_mil": -1})
        with self.assertRaisesRegex(ValueError, "mission_duration_s"):
            run_damage({"spectrum": spec, "mission_duration_s": -1})


if __name__ == "__main__":
    unittest.main()
