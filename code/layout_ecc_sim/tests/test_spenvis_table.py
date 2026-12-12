import os
import sys
import tempfile
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "space_env"))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orbit_seu.spenvis_table import extract_vector_spectrum, parse_unirad


SAMPLE = """'*', 13, 2, 3, 4, 3, 8, -1, 0
'Title of this project'
'This is an example file'
'EPOCH', 1, 1995.0
'ENERGY', 6, 0.10, 0.50, 1.00, 2.00, 5.00, 10.00
'MODEL', -1,'IRI-90'
##########################
# Specific area reserved #
# for future use #
##########################
'AMJD ','day ', 1,'Modified Julian Day'
'FLUX_EL ','cm-2 s-1', 6,'Integral electron flux'
'L ','Re ', 1,'McIlwain''s shell parameter'
17888.07465 , 1.2E+06, 1.0E+06, 5.4E+05, 2.9E+05, 4.2E+04, 9.8E+03 , 2.067
'End of Block'
"""


class TestSpenvisTable(unittest.TestCase):
    def test_parse_documented_unirad_sample(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
            fh.write(SAMPLE)
            path = fh.name
        try:
            blocks = parse_unirad(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(blocks), 1)
        block = blocks[0]
        self.assertEqual(len(block["rows"]), 1)
        self.assertEqual(block["meta"]["ENERGY"]["values"][-1], 10.0)
        self.assertIn("FLUX_EL", [v["name"].strip() for v in block["variables"]])

        spec, meta = extract_vector_spectrum(block, variable="flux")
        self.assertEqual(meta["unit"], "cm-2 s-1")
        self.assertEqual(spec.xs[0], 0.1)
        self.assertEqual(spec.ys[0], 1.2e6)


if __name__ == "__main__":
    unittest.main()
