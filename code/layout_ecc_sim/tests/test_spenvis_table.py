import os
import sys
import tempfile
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "space_env"))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orbit_seu.spenvis_table import (
    convert_extracted_spectrum_units, extract_row_spectrum,
    extract_vector_spectrum, parse_bool, parse_unirad, select_block)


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


ROW_SAMPLE = """'*', 9, 1, 4, 0, 3, 3, 3, 1
'Test'
'MOD_ABB', -1,'FLA'
'PLT_HDR', -1,'test protons'
'SPECIES', -1,'proton'
'FLA_MOD', -1,'CREME96 (worst week)'
'Energy','MeV', 1,'Energy'
'IFlux','m!u-2!n sr!u-1!n s!u-1!n', 1,'Integral Flux'
'DFlux','m!u-2!n sr!u-1!n s!u-1!n MeV!u-1!n', 1,'Differential Flux'
0.1, 100.0, 200.0
1.0, 50.0, 20.0
10.0, 5.0, 2.0
'End of Block'
'*', 9, 1, 4, 0, 3, 3, 3, 0
'Test'
'MOD_ABB', -1,'SEP'
'PLT_HDR', -1,'test fluence'
'SPECIES', -1,'H'
'SEP_MOD', -1,'ESP-PSYCHIC total fluence'
'Energy','MeV/n', 1,'Energy'
'IFlux','cm!u-2!n', 1,'Integral Fluence'
'DFlux','cm!u-2!n (MeV/n)!u-1!n', 1,'Differential Fluence'
0.1, 1000.0, 2000.0
1.0, 500.0, 200.0
10.0, 50.0, 20.0
'End of File'
"""


def _write_temp(text):
    fh = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
    with fh:
        fh.write(text)
    return fh.name


class TestRowWiseSpenvisSpectra(unittest.TestCase):
    def test_row_wise_blocks_are_explicitly_selected_not_concatenated(self):
        path = _write_temp(ROW_SAMPLE)
        try:
            blocks = parse_unirad(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(blocks), 2)
        sp0, meta0 = extract_row_spectrum(blocks[0])
        sp1, meta1 = extract_row_spectrum(blocks[1])
        self.assertEqual(sp0.ys[0], 200.0)
        self.assertEqual(sp1.ys[0], 2000.0)
        self.assertEqual(meta0["plot_header"], "test protons")
        self.assertEqual(meta1["energy_unit"], "MeV/n")

    def test_directional_row_flux_requires_explicit_isotropic_assumption(self):
        path = _write_temp(ROW_SAMPLE)
        try:
            block = parse_unirad(path)[0]
        finally:
            os.unlink(path)
        sp, meta = extract_row_spectrum(block)
        with self.assertRaisesRegex(ValueError, "per steradian"):
            convert_extracted_spectrum_units(sp, meta, "flux")
        out, conv = convert_extracted_spectrum_units(
            sp, meta, "flux", assume_isotropic=True)
        self.assertAlmostEqual(conv["factor"], 1e-4 * 4.0 * 3.141592653589793)
        self.assertAlmostEqual(out.ys[0], 200.0 * conv["factor"])
        self.assertIn("4*pi", conv["angular_conversion"])

    def test_row_fluence_cm_units_need_no_angular_or_area_scaling(self):
        path = _write_temp(ROW_SAMPLE)
        try:
            block = parse_unirad(path)[1]
        finally:
            os.unlink(path)
        sp, meta = extract_row_spectrum(block)
        out, conv = convert_extracted_spectrum_units(sp, meta, "fluence")
        self.assertEqual(out.ys, sp.ys)
        self.assertEqual(conv["factor"], 1.0)
        self.assertEqual(conv["output_unit"], "cm^-2 (MeV/nuc)^-1")

    def test_flux_kind_rejects_fluence_units_and_inverse(self):
        path = _write_temp(ROW_SAMPLE)
        try:
            blocks = parse_unirad(path)
        finally:
            os.unlink(path)
        flux_sp, flux_meta = extract_row_spectrum(blocks[0])
        flu_sp, flu_meta = extract_row_spectrum(blocks[1])
        with self.assertRaisesRegex(ValueError, "fluence calculation"):
            convert_extracted_spectrum_units(
                flux_sp, flux_meta, "fluence", assume_isotropic=True)
        with self.assertRaisesRegex(ValueError, "flux calculation"):
            convert_extracted_spectrum_units(flu_sp, flu_meta, "flux")

    def test_block_selection_rejects_negative_and_out_of_range_indices(self):
        path = _write_temp(ROW_SAMPLE)
        try:
            blocks = parse_unirad(path)
        finally:
            os.unlink(path)
        self.assertIs(select_block(blocks, 0), blocks[0])
        self.assertIs(select_block(blocks, 1), blocks[1])
        with self.assertRaisesRegex(ValueError, "out of range"):
            select_block(blocks, -1)
        with self.assertRaisesRegex(ValueError, "out of range"):
            select_block(blocks, 2)

    def test_parse_bool_does_not_treat_string_false_as_true(self):
        self.assertFalse(parse_bool("false"))
        self.assertFalse(parse_bool("0"))
        self.assertTrue(parse_bool("true"))
        self.assertTrue(parse_bool(True))


if __name__ == "__main__":
    unittest.main()
