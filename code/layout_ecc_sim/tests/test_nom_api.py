import math
import os
import sys
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "space_env"))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orbit_seu.nom_api import NomApiError, extract_creme96_sep_proton, run_model


def fake_result(flux_values):
    return {
        "status": "COMPLETED",
        "results": {
            "run_id": "rid",
            "results": {"sep_proton_spectrum": {"variables": {
                "energy": {"values": [10.0, 100.0], "units": "MeV"},
                "differential_flux": {"values": flux_values,
                                      "units": "m^-2 s^-1 MeV^-1 sr^-1"},
            }}},
        },
    }


class TestNomApi(unittest.TestCase):
    def test_extract_flat_directional_proton_spectrum(self):
        spec, meta = extract_creme96_sep_proton(fake_result([1e6, 1e4]))
        self.assertEqual(spec.xs, [10.0, 100.0])
        self.assertEqual(spec.ys, [100.0, 1.0])
        self.assertIn("directional per-sr", meta["conversion"])

    def test_isotropic_conversion_is_explicit(self):
        spec, meta = extract_creme96_sep_proton(
            fake_result([[1e6, 1e4]]), assume_isotropic=True)
        self.assertAlmostEqual(spec.ys[0], 100.0 * 4.0 * math.pi)
        self.assertIn("4*pi", meta["conversion"])

    def test_missing_api_key_fails_before_network(self):
        old = os.environ.pop("NOM_API_KEY", None)
        try:
            with self.assertRaisesRegex(NomApiError, "API key"):
                run_model("creme-96-sep", {})
        finally:
            if old is not None:
                os.environ["NOM_API_KEY"] = old


if __name__ == "__main__":
    unittest.main()
