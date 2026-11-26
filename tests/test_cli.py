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
