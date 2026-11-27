import unittest

from lucerna.core import FINE_POLICIES, POLICIES, FineGeography, Record, construct


class FineGeographyTests(unittest.TestCase):
    def setUp(self):
        self.children = {"P": ["R1", "R2"]}
        self.geography = FineGeography({"R1": ["A", "B"], "R2": ["C"]}, {"A": "A"})

    def test_default_policies_follow_geography_mode(self):
        records = [Record("P", "R1", "hromada", 0, 1, hromada="A")]

        legacy = construct(records, self.children, 0, 4)
        self.assertEqual(tuple(legacy), POLICIES)
        self.assertEqual(legacy["recorded_scope"], {"R1": [(0, 1)]})

        fine = construct(records, self.children, 0, 4, fine=self.geography)
        self.assertEqual(fine, {policy: {"A": [(0, 1)]} for policy in FINE_POLICIES})

    def test_overlapping_hromada_needs_a_resolved_footprint(self):
        for hromada in (None, "unknown"):
            with self.subTest(hromada=hromada), self.assertRaisesRegex(ValueError, "resolved footprint"):
                construct([Record("P", "R1", "hromada", -1, 1, hromada=hromada)],
                          self.children, 0, 4, FINE_POLICIES, fine=self.geography)

    def test_hromada_footprint_must_match_record_parent(self):
        with self.assertRaisesRegex(ValueError, "another district"):
            construct([Record("P", "R2", "hromada", 0, 1, hromada="A")],
                      self.children, 0, 4, FINE_POLICIES, fine=self.geography)

    def test_partition_cannot_reuse_a_piece_in_two_districts(self):
        geography = FineGeography({"R1": ["A", "B"], "R2": ["B"]}, {"A": "A"})
        with self.assertRaisesRegex(ValueError, "unique nonempty piece IDs"):
            construct([], self.children, 0, 4, FINE_POLICIES, fine=geography)

    def test_boundary_touch_outside_window_contributes_no_hours(self):
        records = [Record("P", "R1", "hromada", -2, 0, hromada="A"),
                   Record("P", None, "oblast", 4, 5)]
        self.assertEqual(
            construct(records, self.children, 0, 4, FINE_POLICIES, fine=self.geography),
            {policy: {} for policy in FINE_POLICIES},
        )
