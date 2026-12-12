"""Orbit host integration contract tests."""
import unittest

from layout_ecc.orbit_host import available, orbit_page, orbit_static


class TestOrbitHost(unittest.TestCase):
    def test_vendored_orbit_ui_available(self):
        self.assertTrue(available())

    def test_orbit_page_rewrites_absolute_api_and_static_paths(self):
        html = orbit_page("index.html").decode("utf-8")
        self.assertIn("/oseu/api/run", html)
        self.assertIn("/oseu-static/", html)
        self.assertIn("软件总览", html)

    def test_orbit_static_js_rewrites_static_reference(self):
        body, mime = orbit_static("engine.js")
        self.assertEqual(mime, "application/javascript; charset=utf-8")
        self.assertIn(b"/oseu-static/", body)


if __name__ == "__main__":
    unittest.main()
