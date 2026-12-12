import os
import sys
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "space_env"))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orbit_seu.solar_event import run_solar_event


class TestSolarEvent(unittest.TestCase):
    def test_fluence_integral_with_inline_tables(self):
        out = run_solar_event({
            "spectrum_kind": "fluence",
            "spectrum": {"energy_mev": [10, 100], "values": [1e8, 1e6]},
            "sigma": {"table": {"energy_mev": [1, 500],
                                "sigma_cm2_per_bit": [1e-12, 1e-12]}},
            "bits": 1000,
        })
        self.assertAlmostEqual(out["fluence"]["expected_events_per_bit"], 0.004545)
        self.assertAlmostEqual(out["fluence"]["expected_events_device"], 4.545)
        self.assertIn("sha256", out["provenance"]["sigma"])

    def test_flux_exposure_poisson_stats(self):
        out = run_solar_event({
            "spectrum_kind": "flux",
            "spectrum": {"energy_mev": [10, 100], "values": [1e4, 1e2]},
            "sigma": {"table": {"energy_mev": [1, 500],
                                "sigma_cm2_per_bit": [1e-12, 1e-12]}},
            "bits": 1000,
            "exposure_s": 300,
        })
        self.assertAlmostEqual(out["flux"]["rate_per_s_per_bit"], 4.545e-7)
        self.assertAlmostEqual(
            out["flux"]["per_device"]["expected_events"], 4.545e-7 * 300 * 1000)
        self.assertIn("不能直接解释为任务平均率", out["limitations"][2])

    def test_missing_sigma_fails(self):
        with self.assertRaises(ValueError):
            run_solar_event({
                "spectrum": {"energy_mev": [10, 100], "values": [1, 1]},
            })


if __name__ == "__main__":
    unittest.main()
