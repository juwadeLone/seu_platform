import os
import sys
import tempfile
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "space_env"))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orbit_seu.mission import _sum_spectra, run
from orbit_seu.spectra import Spectrum


class TestMissionSolarParticles(unittest.TestCase):
    def test_solar_fluence_is_event_component_not_quiet_rate(self):
        with tempfile.TemporaryDirectory() as td:
            fluence = os.path.join(td, "fluence.txt")
            sigma = os.path.join(td, "sigma.txt")
            with open(fluence, "w") as fh:
                fh.write("10 1e8\n100 1e6\n")
            with open(sigma, "w") as fh:
                fh.write("1 1e-12\n500 1e-12\n")
            out = run({
                "orbit": {"altitude_km": 500, "inclination_deg": 51.6},
                "mission": {"duration_years": 0.1,
                            "sampling": {"orbits": 1, "points_per_orbit": 8}},
                "environment": {"type": "files",
                                "solar_proton_fluence_file": fluence},
                "device": {"sigma_table": sigma, "bits": 1000},
            })
        comp = out["solar_particles"]["components"]["fluence"]
        self.assertAlmostEqual(comp["expected_events_per_bit"], 0.004545)
        self.assertAlmostEqual(comp["expected_events_device"], 4.545)
        self.assertEqual(out["rates_per_s"]["total_per_bit"], 0.0)
        self.assertIn("not averaged", " ".join(out["notes"]))

    def test_domain_weibull_accepts_complete_per_domain_proton_tables(self):
        with tempfile.TemporaryDirectory() as td:
            flux = os.path.join(td, "flux.txt")
            with open(flux, "w") as fh:
                fh.write("10 1e4\n100 1e2\n")
            wb = {"let_threshold": 1, "width": 10, "shape": 1,
                  "sigma_sat_cm2_per_bit": 1e-8}
            psig = {"energy_mev": [1, 500],
                    "sigma_cm2_per_bit": [1e-12, 1e-12]}
            out = run({
                "orbit": {"altitude_km": 500, "inclination_deg": 51.6},
                "mission": {"duration_years": 0.1,
                            "sampling": {"orbits": 1, "points_per_orbit": 8}},
                "environment": {"type": "files", "proton_file": flux},
                "device": {
                    "heavy_ion_weibull_by_domain": {
                        "CRAM": dict(wb, bits=1000),
                        "BRAM": dict(wb, bits=2000),
                    },
                    "proton_sigma_by_domain": {
                        "CRAM": psig, "BRAM": psig,
                    },
                },
            })
        self.assertAlmostEqual(
            out["rates_per_s"]["total_per_device"] * 86400.0,
            4.545e-7 * 3000 * 86400.0, places=12)
        self.assertIn("proton_rate_per_day_per_bit", out["per_domain"]["CRAM"])
        self.assertIn("CRAM", out["per_domain_proton_rates_day_per_bit"])

    def test_domain_weibull_missing_proton_table_fails_explicitly(self):
        with tempfile.TemporaryDirectory() as td:
            flux = os.path.join(td, "flux.txt")
            with open(flux, "w") as fh:
                fh.write("10 1e4\n100 1e2\n")
            wb = {"let_threshold": 1, "width": 10, "shape": 1,
                  "sigma_sat_cm2_per_bit": 1e-8}
            psig = {"energy_mev": [1, 500],
                    "sigma_cm2_per_bit": [1e-12, 1e-12]}
            with self.assertRaisesRegex(ValueError, "missing per-domain proton"):
                run({
                    "orbit": {"altitude_km": 500, "inclination_deg": 51.6},
                    "mission": {"sampling": {"orbits": 1, "points_per_orbit": 8}},
                    "environment": {"type": "files", "proton_file": flux},
                    "device": {
                        "heavy_ion_weibull_by_domain": {
                            "CRAM": dict(wb, bits=1000),
                            "BRAM": dict(wb, bits=2000),
                        },
                        "proton_sigma_by_domain": {"CRAM": psig},
                    },
                })

    def test_solar_flux_reports_instantaneous_rate_and_exposure(self):
        with tempfile.TemporaryDirectory() as td:
            flux = os.path.join(td, "flux.txt")
            sigma = os.path.join(td, "sigma.txt")
            with open(flux, "w") as fh:
                fh.write("10 1e4\n100 1e2\n")
            with open(sigma, "w") as fh:
                fh.write("1 1e-12\n500 1e-12\n")
            out = run({
                "orbit": {"altitude_km": 500, "inclination_deg": 51.6},
                "mission": {"duration_years": 0.1,
                            "sampling": {"orbits": 1, "points_per_orbit": 8}},
                "environment": {"type": "files",
                                "solar_proton_flux_file": flux,
                                "solar_proton_flux_exposure_s": 300},
                "device": {"sigma_table": sigma, "bits": 1000},
            })
        comp = out["solar_particles"]["components"]["flux"]
        # Trapezoid fluence-rate integral: (1e4+1e2)/2*90*1e-12 /s/bit.
        self.assertAlmostEqual(comp["rate_per_s_per_bit"], 4.545e-7)
        self.assertAlmostEqual(
            comp["expected_events_device_during_exposure"], 4.545e-7 * 300 * 1000)
        self.assertEqual(out["rates_per_s"]["proton_total"], 0.0)

    def test_summed_proton_components_keep_endpoint_values(self):
        a = Spectrum([1.0, 10.0], [2.0, 4.0])
        b = Spectrum([1.0, 10.0], [3.0, 5.0])
        summed = _sum_spectra([a, b])
        self.assertGreater(summed.ys[0], 0.0)
        self.assertGreater(summed.ys[-1], 0.0)

    def test_negative_solar_exposure_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            flux = os.path.join(td, "flux.txt")
            sigma = os.path.join(td, "sigma.txt")
            with open(flux, "w") as fh:
                fh.write("10 1e4\n100 1e2\n")
            with open(sigma, "w") as fh:
                fh.write("1 1e-12\n500 1e-12\n")
            with self.assertRaisesRegex(ValueError, "exposure"):
                run({
                    "orbit": {"altitude_km": 500, "inclination_deg": 51.6},
                    "mission": {"sampling": {"orbits": 1, "points_per_orbit": 8}},
                    "environment": {"type": "files",
                                    "solar_proton_flux_file": flux,
                                    "solar_proton_flux_exposure_s": -300},
                    "device": {"sigma_table": sigma, "bits": 1000},
                })

    def test_mixed_heavy_and_proton_single_table_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            heavy = os.path.join(td, "heavy.txt")
            proton = os.path.join(td, "proton.txt")
            sigma = os.path.join(td, "sigma.txt")
            with open(heavy, "w") as fh:
                fh.write("0.1 1\n100 0.1\n")
            with open(proton, "w") as fh:
                fh.write("10 1e4\n100 1e2\n")
            with open(sigma, "w") as fh:
                fh.write("1 1e-12\n500 1e-12\n")
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                run({
                    "orbit": {"altitude_km": 500, "inclination_deg": 51.6},
                    "mission": {"sampling": {"orbits": 1, "points_per_orbit": 8}},
                    "environment": {"type": "files",
                                    "let_spectra_files": {"H": heavy},
                                    "proton_file": proton},
                    "device": {"sigma_table": sigma, "bits": 1000},
                })

    def test_solar_unirad_row_fluence_is_loaded_by_mission_chain(self):
        sample = """'*', 9, 1, 4, 0, 3, 3, 2, 0
'Test'
'MOD_ABB', -1,'SEP'
'PLT_HDR', -1,'test fluence'
'SPECIES', -1,'H'
'SEP_MOD', -1,'ESP-PSYCHIC total fluence'
'Energy','MeV/n', 1,'Energy'
'IFlux','cm!u-2!n', 1,'Integral Fluence'
'DFlux','cm!u-2!n (MeV/n)!u-1!n', 1,'Differential Fluence'
10.0, 1.0, 1e8
100.0, 0.1, 1e6
'End of File'
"""
        with tempfile.TemporaryDirectory() as td:
            fluence = os.path.join(td, "fluence.txt")
            sigma = os.path.join(td, "sigma.txt")
            with open(fluence, "w") as fh:
                fh.write(sample)
            with open(sigma, "w") as fh:
                fh.write("1 1e-12\n500 1e-12\n")
            out = run({
                "orbit": {"altitude_km": 500, "inclination_deg": 51.6},
                "mission": {"duration_years": 0.1,
                            "sampling": {"orbits": 1, "points_per_orbit": 8}},
                "environment": {"type": "files",
                                "solar_proton_fluence_file": fluence,
                                "solar_proton_fluence_format": "unirad_rows"},
                "device": {"sigma_table": sigma, "bits": 1000},
            })
        comp = out["solar_particles"]["components"]["fluence"]
        self.assertAlmostEqual(comp["expected_events_per_bit"], 0.004545)
        self.assertAlmostEqual(comp["expected_events_device"], 4.545)
        extracts = out["provenance"]["unirad_extracts"]
        self.assertEqual(extracts[fluence]["layout"], "rows")
        self.assertEqual(extracts[fluence]["unit_conversion"]["factor"], 1.0)


if __name__ == "__main__":
    unittest.main()
