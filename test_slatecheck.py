import json
from pathlib import Path
import unittest

from slatecheck import inspect


def take(errors, times=(100, 200, 500), budget=5):
    return inspect(dict(reference_hz=1000, dub_hz=1000, tolerance_ms=budget,
                        reference=list(times), markers=["head", "door", "tail"],
                        takes={"test": [x + e for x, e in zip(times, errors)]}))["test"]


class LandmarkTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parent / "examples/session.json").read_text())

    def test_cross_rate_control(self):
        self.assertEqual(inspect(self.data)["control"]["errors_ms"], ["0"] * 4)

    def test_invisible_to_endpoint_only_check(self):
        row = inspect(self.data)["hidden-splice"]
        self.assertEqual((row["decision"], row["marker"], row["residual_ms"]),
                         ("INSPECT_EDIT", "hatch-shut", "90"))
        self.assertNotIn("slope_ppm", row)

    def test_sample_rounding_survives(self):
        row = inspect(self.data)["stretch"]
        self.assertEqual((row["slope_ppm"], row["residual_ms"]), ("5000", "5/441"))

    def test_tolerance_inclusive(self):
        self.assertEqual(take([-5, 0, 5])["decision"], "KEEP")

    def test_midrange_shift_sign_and_half_ms(self):
        self.assertEqual(take([9, 13, 14])["shift_ms"], "-23/2")
        self.assertEqual(take([-15, -13, -10])["shift_ms"], "25/2")

    def test_interpolate_by_time_not_ordinal(self):
        self.assertEqual(take([0, -10, -40])["slope_ppm"], "-100000")
        self.assertEqual(take([0, -20, -40])["decision"], "INSPECT_EDIT")

    def test_residual_boundary(self):
        self.assertEqual(take([0, 15, 40])["decision"], "CHECK_CLOCK")
        self.assertEqual(take([0, 16, 40])["decision"], "INSPECT_EDIT")

    def test_no_floating_point_loss(self):
        base = 2**56
        row = take([0, 1, 0], (base, base + 100, base + 500), 0)
        self.assertEqual(row["residual_ms"], "1")

    def test_rejects_bad_inputs(self):
        for key, value in [("tolerance_ms", -1), ("tolerance_ms", True),
                           ("reference_hz", 0), ("dub_hz", 1.1), ("markers", ["a", "b"]),
                           ("markers", ["a", "b", "b", "c"]), ("reference", [1, 2, 3, 3]),
                           ("takes", {}), ("takes", {"a": [1, 2, 3]}),
                           ("takes", {"a": [0, 4, 3, 6]}), ("takes", {"a": [-1, 1, 2, 3]})]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                inspect({**self.data, key: value})

    def test_shift_is_minimax_over_half_ms_grid(self):
        from fractions import Fraction
        for start in range(6, 30):
            for spread in range(6):
                errors = [start, start + spread, start]
                shift = Fraction(take(errors)["shift_ms"])
                worst = max(abs(x + shift) for x in errors)
                self.assertEqual(worst, Fraction(spread, 2))
                for other in (shift - Fraction(1, 2), shift + Fraction(1, 2)):
                    self.assertGreater(max(abs(x + other) for x in errors), worst)


class GuidanceTests(unittest.TestCase):
    def test_retrieved_advice_matches_each_diagnosis(self):
        from proof import ROOT, QUERIES, explain
        notes = {key: (ROOT / "skills" / key / "SKILL.md").read_text() for key in QUERIES}
        report = explain(ROOT / "examples/session.json", notes)
        for name, phrase in [("control", "retain the edit"), ("late", "opposite shift"),
                             ("stretch", "clock slope"), ("hidden-splice", "hold the global retime")]:
            with self.subTest(take=name):
                self.assertIn(phrase, report[name]["guidance"])
