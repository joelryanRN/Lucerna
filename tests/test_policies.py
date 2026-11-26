import random
import unittest

from lucerna.core import (
    Record,
    apply_mask,
    construct,
    contrast,
    mask_intervals,
    seconds,
    weighted,
)


class PolicyTests(unittest.TestCase):
    kids = {'P': ['A', 'B', 'C']}

    def test_hand_solved_example(self):
        rows = [Record('P', 'A', 'raion', 0, 7200), Record('P', 'B', 'hromada', 8000, 11600)]
        t = construct(rows, self.kids, 0, 12000)
        w = {x: 1 for x in 'ABC'}
        self.assertEqual(weighted(t['recorded_scope'], w, 0, 12000), 3)
        self.assertEqual(weighted(t['district_widened'], w, 0, 12000), 7)
        self.assertEqual(weighted(t['all_widened'], w, 0, 12000), 9)
        self.assertAlmostEqual(contrast(3, 7)['reduction_percent'], 400/7)

    def test_community_only_zero_corrected_difference(self):
        t = construct([Record('P', 'B', 'hromada', 0, 3600)], self.kids, 0, 3600)
        self.assertEqual(t['recorded_scope'], t['district_widened'])
        self.assertNotEqual(t['recorded_scope'], t['all_widened'])

    def test_province_only_zero_difference(self):
        t = construct([Record('P', None, 'oblast', 0, 3600)], self.kids, 0, 3600)
        self.assertEqual(t['recorded_scope'], t['district_widened'])

    def test_duplicate_and_permutation_invariance(self):
        rows = [Record('P', 'A', 'raion', 0, 8), Record('P', 'B', 'hromada', 4, 10)]
        expected = construct(rows, self.kids, 0, 10)
        for variant in [list(reversed(rows)), rows*2]:
            self.assertEqual(construct(variant, self.kids, 0, 10), expected)

    def test_widening_monotonic(self):
        rng = random.Random(17)
        for _ in range(40):
            rows = [Record('P', rng.choice('ABC'), rng.choice(['raion', 'hromada']), a, a+rng.randrange(1, 10)) for a in range(0, 60, 3)]
            t = construct(rows, self.kids, 0, 70)
            for pc in 'ABC':
                self.assertLessEqual(seconds(t['recorded_scope'].get(pc, []), 0, 70), seconds(t['district_widened'].get(pc, []), 0, 70))

    def test_area_nation_hour(self):
        self.assertEqual(weighted({'A': [(0, 7200)]}, {'A': .1}, 0, 7200), .2)

    def test_area_whole_day_ceiling(self):
        self.assertEqual(weighted({x: [(0, 86400)] for x in 'ABC'}, {'A': .2, 'B': .3, 'C': .5}, 0, 86400), 24)

    def test_mask_cannot_add_exposure(self):
        m = apply_mask({'A': [(0, 100)]}, {'P': [(10, 20)]}, {'A': {'adm1_pcode': 'P'}})
        self.assertEqual(m, {'A': [(10, 20)]})

    def test_missing_mask_is_empty(self):
        self.assertEqual(apply_mask({'A': [(0, 100)]}, {}, {'A': {'adm1_pcode': 'P'}}), {'A': []})

    def test_imputed_mask_exclusion(self):
        records = [Record('P', None, 'oblast', 0, 10, True), Record('P', None, 'oblast', 20, 30)]
        self.assertEqual(mask_intervals(records, 0, 40, True), {'P': [(20, 30)]})

    def test_zero_denominator_unknown(self):
        self.assertIsNone(contrast(0, 0)['reduction_percent'])

    def test_unknown_level_rejected(self):
        with self.assertRaises(ValueError):
            construct([Record('P', 'A', 'unknown', 0, 10)], self.kids, 0, 10)

    def test_cross_province_district_rejected(self):
        with self.assertRaises(ValueError):
            construct([Record('P', 'Z', 'raion', 0, 10)], self.kids, 0, 10)

    def test_unknown_policy_rejected(self):
        with self.assertRaises(ValueError):
            construct([], self.kids, 0, 10, policies=['invented'])

    def test_window_rejected(self):
        with self.assertRaises(ValueError):
            construct([], self.kids, 10, 0)
