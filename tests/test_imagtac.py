import unittest
from fractions import Fraction as F

from imagtac.core import (
    best_fixed,
    best_fixed_aperture,
    blind_census,
    closing_final_error,
    closing_table,
    contact_patch,
    error_grid_census,
    feasible_window,
    grasp_outcome,
    imagined_squeeze,
    imagined_window_squeeze,
    max_offset,
    oracle_rate,
    oracle_squeeze,
    penetrations,
    pressure_ratio,
    quantize,
    window_width,
)

MU, K, LOAD, PD = F(1, 2), F(10), F(4), F(1)


class TestPrimitives(unittest.TestCase):
    def test_penetrations(self):
        self.assertEqual(penetrations(F(6, 5), F(1, 4)),
                         (F(7, 20), F(17, 20)))

    def test_outcome_classes(self):
        self.assertEqual(grasp_outcome(0, 0, MU, K, LOAD, PD),
                         "no_contact")
        self.assertEqual(grasp_outcome(F(1, 2), F(1, 4), MU, K, LOAD, PD),
                         "one_sided")
        self.assertEqual(grasp_outcome(F(1, 2), 0, MU, K, LOAD, PD),
                         "slip")
        self.assertEqual(grasp_outcome(2, F(1, 4), MU, K, LOAD, PD),
                         "crush")
        self.assertEqual(grasp_outcome(F(6, 5), F(1, 4), MU, K, LOAD, PD),
                         "success")

    def test_friction_total_offset_independent(self):
        # Same squeeze, any offset with both fingers touching and no
        # crush: slip/success verdict identical (N sum = k*s).
        for e in (F(0), F(1, 10), F(1, 5), F(3, 10)):
            self.assertEqual(
                grasp_outcome(F(9, 10), e, MU, K, LOAD, PD), "success")
            self.assertEqual(
                grasp_outcome(F(7, 10), e, MU, K, LOAD, PD), "slip")

    def test_crush_checked_before_slip(self):
        # Low friction and deep penetration: crush, not slip.
        self.assertEqual(
            grasp_outcome(3, F(1, 4), F(1, 10), K, LOAD, PD), "crush")


class TestWindow(unittest.TestCase):
    def test_window_bounds(self):
        low, high, strict = feasible_window(F(1, 4), MU, K, LOAD, PD)
        self.assertEqual((low, high), (F(4, 5), F(3, 2)))
        self.assertFalse(strict)  # friction bound dominates contact

    def test_window_shrinks_with_offset(self):
        widths = [window_width(F(i, 20), MU, K, LOAD, PD)
                  for i in range(0, 11)]
        self.assertEqual(widths[0], F(6, 5))
        self.assertTrue(all(a > b for a, b in zip(widths, widths[1:])))
        self.assertIsNone(feasible_window(F(1, 2), MU, K, LOAD, PD))

    def test_max_offset(self):
        self.assertEqual(max_offset(MU, K, LOAD, PD), F(1, 2))
        self.assertEqual(max_offset(F(3, 10), K, LOAD, PD), F(1, 3))
        # mu=1/5: exactly one feasible squeeze (s=2) at e=0 only.
        self.assertEqual(max_offset(F(1, 5), K, LOAD, PD), F(0))
        self.assertEqual(oracle_squeeze(0, F(1, 5), K, LOAD, PD), F(2))

    def test_oracle_always_succeeds_when_feasible(self):
        for ei in range(-8, 9):
            e = F(ei, 16)
            s = oracle_squeeze(e, MU, K, LOAD, PD)
            if s is not None:
                self.assertEqual(grasp_outcome(s, e, MU, K, LOAD, PD),
                                 "success")


class TestPolicies(unittest.TestCase):
    def test_imagined_squeeze_width_error_one_to_one(self):
        base = imagined_squeeze(F(1, 4), 4, 4, F(1, 2))
        self.assertEqual(base, F(3, 2))
        self.assertEqual(imagined_squeeze(F(1, 4), 4, F(9, 2), F(1, 2)),
                         base + F(1, 2))

    def test_window_policy_perfect_geometry_equals_oracle(self):
        for ei in range(-8, 9):
            e = F(ei, 16)
            s = imagined_window_squeeze(e, 0, MU, K, LOAD, PD)
            if oracle_squeeze(e, MU, K, LOAD, PD) is not None:
                self.assertEqual(s, oracle_squeeze(e, MU, K, LOAD, PD))

    def test_blind_census_half_slip(self):
        s, rates, n = blind_census(
            F(1, 4), F(1, 2), [F(1, 5), F(3, 10), F(1, 2), F(4, 5)],
            [2, 5, 10, 20], [2, 4, 8], PD)
        self.assertEqual((s, n), (F(3, 2), 48))
        self.assertEqual(rates["success"], F(1, 2))
        self.assertEqual(rates["slip"], F(1, 2))

    def test_error_grid_window_beats_pstar(self):
        grid = ([F(i, 8) for i in range(-3, 4)],
                [F(i, 8) for i in range(-2, 3)],
                [F(i, 8) for i in range(-2, 3)])
        rates, n = error_grid_census(*grid, F(1, 2), MU, K, LOAD, PD)
        self.assertEqual(n, 175)
        self.assertLess(rates["success"], F(3, 5))
        cases = []
        for e in grid[0]:
            for d in grid[1]:
                for dw in grid[2]:
                    s = imagined_window_squeeze(e + d, dw, MU, K, LOAD, PD)
                    cases.append(grasp_outcome(s, e, MU, K, LOAD, PD))
        from imagtac.core import outcome_rates
        self.assertGreater(outcome_rates(cases)["success"],
                           rates["success"] + F(1, 5))

    def test_fixed_squeeze_matches_oracle_one_width(self):
        e_values = [F(i, 16) for i in range(-8, 9)]
        _, succ, _ = best_fixed(e_values, [F(i, 20) for i in range(41)],
                                MU, K, LOAD, PD)
        self.assertEqual(succ, oracle_rate(e_values, MU, K, LOAD, PD)
                         ["success"])
        self.assertEqual(succ, F(15, 17))

    def test_fixed_aperture_collapses_across_widths(self):
        e_values = [F(i, 16) for i in range(-8, 9)]
        w_values = [F(3) + F(i, 4) for i in range(9)]
        _, succ, rates = best_fixed_aperture(
            w_values, e_values, [F(i, 20) for i in range(121)],
            MU, K, LOAD, PD)
        self.assertLess(succ, F(1, 3))
        self.assertGreater(rates["crush"], F(3, 5))


class TestClosingAndQuantization(unittest.TestCase):
    def test_bias_survives_steps(self):
        self.assertEqual(closing_final_error(F(1, 4), 16), F(1, 4))
        rows = closing_table(F(1, 4), F(1, 2), [1, 2, 4, 8, 16],
                             F(1, 4), F(3, 8), MU, K, LOAD, PD)
        self.assertTrue(all(r[1] == "crush" for r in rows))
        self.assertEqual(rows[-1][2], "success")

    def test_negative_bias_slips_forever(self):
        rows = closing_table(F(-1, 4), F(1, 2), [2, 4, 8, 16],
                             F(1, 4), F(3, 8), MU, K, LOAD, PD)
        self.assertTrue(all(r[1] == "slip" for r in rows))
        self.assertTrue(all(r[2] == "success" for r in rows))

    def test_quantize(self):
        self.assertEqual(quantize(F(3, 8), F(1, 4)), F(1, 4))  # tie -> 0
        self.assertEqual(quantize(F(-3, 8), F(1, 4)), F(-1, 4))
        self.assertEqual(quantize(F(7, 16), F(1, 4)), F(1, 2))
        self.assertEqual(quantize(F(1, 3), F(1, 4)), F(1, 4))

    def test_pressure_ratio_and_patch_saturation(self):
        self.assertEqual(pressure_ratio(F(6, 5), F(2, 5)), F(5))
        self.assertIsNone(pressure_ratio(F(1, 2), F(1, 4)))
        a_lo, a_hi = contact_patch(F(6, 5), F(9, 20), 1)
        self.assertEqual(a_hi, F(1))  # saturated: deeper reads same
        self.assertEqual(a_lo, F(3, 20))


if __name__ == "__main__":
    unittest.main()
