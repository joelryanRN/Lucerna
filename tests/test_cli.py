from importlib.resources import files
import json
import subprocess
import sys
import unittest


class ExampleCommandTests(unittest.TestCase):
    def test_example_matches_the_packaged_fixture(self):
        fixture_path = files("lucerna").joinpath("examples", "three_districts.json")
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        completed = subprocess.run(
            [sys.executable, "-B", "-m", "lucerna", "example"],
            capture_output=True,
            text=True,
            check=True,
        )
        result = json.loads(completed.stdout)
        self.assertEqual(result["district_hours"], fixture["expected_district_hours"])
        self.assertAlmostEqual(result["district_widened_reduction_percent"], 400 / 7)

    def test_hromada_example_matches_hand_checked_coverage(self):
        completed = subprocess.run(
            [sys.executable, "-B", "-m", "lucerna", "hromada-example"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "direct_hromada_hours": {
                    "recorded_scope": {"A": 2},
                    "district_widened": {"A": 2},
                },
                "fine_piece_hours": {
                    "recorded_scope": {"A": 4, "B": 3, "C": 1},
                    "district_widened": {"A": 4, "B": 3, "C": 3},
                },
                "fine_area_unit_hours": {"recorded_scope": 9, "district_widened": 13},
                "legacy_area_unit_hours": {"recorded_scope": 10, "district_widened": 14},
            },
        )
