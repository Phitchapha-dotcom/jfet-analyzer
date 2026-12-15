import unittest

from src.self_bias import check_region, self_bias_qpoint, validate_circuit_params


class TestSelfBias(unittest.TestCase):
    def test_j4_qpoint_is_valid_saturation(self):
        q = self_bias_qpoint(15.0, 2.0, 1.0, 8.0, -4.0)
        self.assertAlmostEqual(q["idq_ma"], 2.0, places=4)
        self.assertAlmostEqual(q["vgsq_v"], -2.0, places=4)
        self.assertAlmostEqual(q["vdsq_v"], 9.0, places=4)
        self.assertTrue(q["valid"])
        self.assertEqual(q["region"], "Saturation")

    def test_j5_low_vdd_gives_warning(self):
        q = self_bias_qpoint(6.0, 2.0, 1.0, 8.0, -4.0)
        self.assertAlmostEqual(q["idq_ma"], 2.0, places=4)
        self.assertAlmostEqual(q["vdsq_v"], 0.0, places=4)
        self.assertFalse(q["valid"])
        self.assertIn("outside saturation model", q["message"])

    def test_chooses_physical_root_not_eight_ma(self):
        q = self_bias_qpoint(15.0, 2.0, 1.0, 8.0, -4.0)
        self.assertNotAlmostEqual(q["idq_ma"], 8.0, places=4)

    def test_check_region_boundary(self):
        is_sat, required = check_region(2.0, -2.0, -4.0)
        self.assertTrue(is_sat)
        self.assertAlmostEqual(required, 2.0, places=6)
        self.assertFalse(check_region(1.0, -2.0, -4.0)[0])

    def test_rs_zero_rejected(self):
        with self.assertRaises(ValueError):
            validate_circuit_params(15.0, 2.0, 0.0)


if __name__ == "__main__":
    unittest.main()
