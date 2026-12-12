"""Product skeleton registry contract tests."""
import unittest

from layout_ecc.model_registry import PACKAGES, STATUS_ORDER, get_registry


class TestModelRegistry(unittest.TestCase):
    def test_official_package_families_present(self):
        ids = {p["id"] for p in PACKAGES}
        required = {
            "coordinate_generators",
            "magnetic_field",
            "radiation_sources",
            "shielding_transport",
            "radiation_effects",
            "spacecraft_charging",
            "atmosphere_ionosphere",
            "meteoroids_debris",
            "data_misc",
            "planetary_environment",
            "fpga_mission_effects",
        }
        self.assertTrue(required.issubset(ids))

    def test_statuses_are_controlled(self):
        for pkg in PACKAGES:
            self.assertIn("title", pkg)
            self.assertIn("spenvis_scope", pkg)
            self.assertTrue(pkg["modules"])
            for mod in pkg["modules"]:
                self.assertIn(mod["status"], STATUS_ORDER)
                self.assertIn("capability", mod)
                if mod["status"] == "planned":
                    self.assertNotIn("route", mod)

    def test_registry_stats_consistent(self):
        reg = get_registry()
        n = sum(len(p["modules"]) for p in PACKAGES)
        self.assertEqual(reg["stats"]["modules"], n)
        self.assertEqual(reg["stats"]["packages"], len(PACKAGES))
        total = sum(reg["stats"]["by_status"].values())
        self.assertEqual(total, n)

    def test_seu_core_has_implemented_chain(self):
        core = [m for p in PACKAGES for m in p["modules"] if m.get("core")]
        by_id = {m["id"]: m for m in core}
        for key in ("orbit_generator", "gcr_creme96_import", "let_spectra", "seu_long_term"):
            self.assertIn(by_id[key]["status"], ("implemented", "partial", "extension"))
            self.assertIn("route", by_id[key])


if __name__ == "__main__":
    unittest.main()
