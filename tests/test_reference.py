from collections import defaultdict
import random
import unittest

from lucerna.reference import sweep


class ReferenceSweepTests(unittest.TestCase):
    def test_sweep_grid_oracle(self):
        rng = random.Random(829)
        for _ in range(100):
            rows = [(rng.randrange(20), rng.randrange(1, 5)) for _ in range(10)]
            events = defaultdict(lambda: [0]*4)
            grid = [[0]*4 for _ in range(25)]
            for a, length in rows:
                channel = rng.randrange(4)
                b = a+length
                events[a][channel] += 1
                events[b][channel] -= 1
                for s in range(a, b):
                    grid[s][channel] += 1
            got = sweep(events, {'test': (0, 25)})['test']
            expected = [[sum((g[c] > 0) and (variant == 0 or g[variant+1] > 0) for g in grid) for c in [0, 1]] for variant in range(3)]
            self.assertEqual(got, expected)

    def test_sweep_unbalanced_rejected(self):
        with self.assertRaises(AssertionError):
            sweep({0: [1, 0, 0, 0], 5: [0, 0, 0, 0]}, {'w': (0, 5)})
