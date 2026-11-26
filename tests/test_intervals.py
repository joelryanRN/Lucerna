import random
import unittest

from lucerna.core import clip, intersect, merge, month_seconds, seconds, stamp


class IntervalTests(unittest.TestCase):
    def test_union_overlap(self):
        self.assertEqual(merge([(0, 60), (30, 90)]), [(0, 90)])

    def test_touching(self):
        self.assertEqual(merge([(0, 10), (10, 20)]), [(0, 20)])

    def test_gap_preserved(self):
        self.assertEqual(merge([(0, 10), (11, 20)]), [(0, 10), (11, 20)])

    def test_duplicates(self):
        self.assertEqual(merge([(0, 10)]*3), [(0, 10)])

    def test_invalid_zero(self):
        with self.assertRaises(ValueError):
            merge([(5, 5)])

    def test_invalid_reverse(self):
        with self.assertRaises(ValueError):
            merge([(5, 4)])

    def test_invalid_fraction(self):
        with self.assertRaises(ValueError):
            merge([(0.5, 4)])

    def test_boolean_timestamp_rejected(self):
        with self.assertRaises(ValueError):
            merge([(False, 4)])

    def test_clip_half_open(self):
        self.assertEqual(clip([(0, 10), (20, 30)], 10, 20), [])

    def test_clip_inside(self):
        self.assertEqual(clip([(0, 10)], 3, 6), [(3, 6)])

    def test_intersection(self):
        self.assertEqual(intersect([(0, 10), (20, 30)], [(5, 25)]), [(5, 10), (20, 25)])

    def test_union_against_explicit_grid(self):
        rng = random.Random(92831)
        for _ in range(150):
            iv = [(a, rng.randrange(a+1, 41)) for a in [rng.randrange(40) for _ in range(20)]]
            expected = {s for a, b in iv for s in range(a, b)}
            self.assertEqual(seconds(merge(iv), 0, 40), len(expected))

    def test_intersection_against_grid(self):
        rng = random.Random(713)
        for _ in range(100):
            aa = [(a, rng.randrange(a+1, 31)) for a in [rng.randrange(30) for _ in range(8)]]
            bb = [(a, rng.randrange(a+1, 31)) for a in [rng.randrange(30) for _ in range(8)]]
            expected = {s for a, b in aa for s in range(a, b)} & {s for a, b in bb for s in range(a, b)}
            self.assertEqual(seconds(intersect(merge(aa), merge(bb)), 0, 30), len(expected))

    def test_month_boundary(self):
        a, b = stamp('2024-01-31')+86390, stamp('2024-02-01')+10
        self.assertEqual(dict(month_seconds([(a, b)], a, b)), {'2024-01': 10, '2024-02': 10})

    def test_leap_february(self):
        a, b = stamp('2024-02-01'), stamp('2024-03-01')
        self.assertEqual(month_seconds([(a, b)], a, b)['2024-02'], 29*86400)
