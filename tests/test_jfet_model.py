import unittest

from src.jfet_model import id_current, transfer_curve, validate_jfet_params


class TestIdCurrent(unittest.TestCase):
    def test_j1_vgs_zero_equals_idss(self):
        self.assertAlmostEqual(id_current(0.0, 8.0, -4.0), 8.0, places=6)

    def test_j2_vgs_equals_vp_is_cutoff(self):
        self.assertAlmostEqual(id_current(-4.0, 8.0, -4.0), 0.0, places=6)

    def test_j3_vgs_minus_two(self):
        self.assertAlmostEqual(id_current(-2.0, 8.0, -4.0), 2.0, places=6)

    def test_below_vp_is_cutoff(self):
        self.assertEqual(id_current(-5.0, 8.0, -4.0), 0.0)

    def test_positive_vgs_raises(self):
        with self.assertRaises(ValueError):
            id_current(0.5, 8.0, -4.0)


class TestValidate(unittest.TestCase):
    def test_idss_must_be_positive(self):
        with self.assertRaises(ValueError):
            validate_jfet_params(0.0, -4.0)

    def test_vp_must_be_negative(self):
        with self.assertRaises(ValueError):
            validate_jfet_params(8.0, 4.0)


class TestTransferCurve(unittest.TestCase):
    def test_has_101_points(self):
        curve = transfer_curve(8.0, -4.0)
        self.assertEqual(len(curve), 101)

    def test_endpoints_are_vp_and_zero(self):
        curve = transfer_curve(8.0, -4.0)
        self.assertAlmostEqual(curve[0][0], -4.0, places=6)
        self.assertAlmostEqual(curve[-1][0], 0.0, places=6)

    def test_first_is_cutoff_last_is_idss(self):
        curve = transfer_curve(8.0, -4.0)
        self.assertAlmostEqual(curve[0][1], 0.0, places=6)
        self.assertAlmostEqual(curve[-1][1], 8.0, places=6)

    def test_monotonic_non_decreasing(self):
        ids = [id_ma for _, id_ma in transfer_curve(8.0, -4.0)]
        self.assertTrue(all(b >= a - 1e-9 for a, b in zip(ids, ids[1:])))


if __name__ == "__main__":
    unittest.main()
