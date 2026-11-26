import unittest

from lucerna.metrics import average_ranks, episode_summary, spearman, weighted_gini


class StatisticalTests(unittest.TestCase):
    def test_tied_average_ranks(self):
        self.assertEqual(average_ranks([4, 4, 9]), [1.5, 1.5, 3])

    def test_tied_spearman(self):
        self.assertAlmostEqual(spearman([0, 0, 1], [0, 0, 1]), 1)

    def test_constant_correlation_undefined(self):
        self.assertIsNone(spearman([1, 1], [1, 2]))

    def test_gini_equal(self):
        self.assertAlmostEqual(weighted_gini([(3, 1), (3, 8)]), 0)

    def test_gini_against_pairwise_definition(self):
        pairs = [(0, 2), (1, 3), (8, 1)]
        expected = sum(w*v*abs(x-y) for x, w in pairs for y, v in pairs)/(2*sum(w for _, w in pairs)*sum(x*w for x, w in pairs))
        self.assertAlmostEqual(weighted_gini(pairs), expected)

    def test_boundary_censoring_visible(self):
        r = episode_summary({'A': [(0, 10)]}, {'A': 1}, 0, 10)
        self.assertEqual(r['episodes'], 1)
        self.assertEqual(r['within_window_entries'], 0)
        self.assertEqual(r['within_window_exits'], 0)
        self.assertEqual(r['weighted_transition_cycle_rate_per_day'], 0)
        self.assertEqual(r['units_active_at_start'], 1)
        self.assertEqual(r['units_active_at_end'], 1)

    def test_grid_merges_short_gap(self):
        r = episode_summary({'A': [(1, 59), (61, 100)]}, {'A': 1}, 0, 120, 300)
        self.assertEqual(r['episodes'], 1)
