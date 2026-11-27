import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from lucerna.archive import SCHEMA, run_comparison


class DatasetComparisonTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.csv_path = self.root / "alerts.csv"
        with self.csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("oblast", "raion", "hromada", "level", "started_at", "finished_at", "source"))
            writer.writerows((
                ("North", "Raion", "A", "hromada", "2025-01-01T00:00:00Z", "2025-01-01T00:02:00Z", "example"),
                ("North", "Raion", "A", "hromada", "2025-01-01T00:00:00Z", "2025-01-01T00:02:00Z", "example"),
                ("North", "Raion", "", "raion", "2025-01-01T00:01:00Z", "2025-01-01T00:03:00Z", "example"),
            ))
        self.profile_path = self.root / "profile.json"
        self.profile = {
            "schema": SCHEMA, "display_name": "Fictional district",
            "window": ["2025-01-01T00:00:00Z", "2025-01-01T00:04:00Z"],
            "csv": {"name": self.csv_path.name, "sha256": hashlib.sha256(self.csv_path.read_bytes()).hexdigest()},
            "children": {"P": ["R", "S"]}, "province_labels": {"North": "P"},
            "raion_labels": [{"oblast": "North", "raion": "Raion", "district": "R"}],
            "hromada_labels": [{"oblast": "North", "raion": "Raion", "hromada": "A", "id": "A"}],
            "district_weights": {"R": .5, "S": .5},
            "fine": {
                "district_pieces": {"R": ["A", "B"], "S": ["C"]}, "hromada_pieces": {"A": "A"},
                "piece_weights": {"A": .25, "B": .25, "C": .5},
            },
        }
        self.save_profile()

    def save_profile(self):
        self.profile_path.write_text(json.dumps(self.profile), encoding="utf-8")

    def test_two_methods_match_an_independent_interval_grid(self):
        for method in ("hromada", "legacy"):
            with self.subTest(method=method):
                result = run_comparison(self.profile_path, method)["area_official"]
                recorded = widened = 0
                for minute in range(4):
                    # Calculate membership independently of the interval engine.
                    direct_a = minute < 2
                    district = 1 <= minute < 3
                    first = direct_a or district
                    remainder = (direct_a and method == "legacy") or district
                    local = int(first) + int(remainder)
                    recorded += local
                    widened += local + 2 * int(district)
                self.assertAlmostEqual(result["observed"], recorded / 240)
                self.assertAlmostEqual(result["reconstructed"], widened / 240)

    def test_cli_compares_a_user_dataset(self):
        completed = subprocess.run(
            [sys.executable, "-B", "-m", "lucerna", "compare", "--data", str(self.profile_path)],
            capture_output=True, text=True, check=True, timeout=15,
        )
        result = json.loads(completed.stdout)
        self.assertEqual(result["method"], "hromada")
        self.assertAlmostEqual(result["area_official"]["observed"], 5 / 240)
        self.assertAlmostEqual(result["area_official"]["reconstructed"], 9 / 240)

    def test_rejects_missing_or_mismatched_piece_weights(self):
        self.profile["fine"]["piece_weights"] = {"R": .5, "S": .5}
        self.save_profile()
        with self.assertRaisesRegex(ValueError, "weights must match"):
            run_comparison(self.profile_path)

    def test_rejects_non_finite_weights(self):
        self.profile["fine"]["piece_weights"]["A"] = float("nan")
        self.save_profile()
        with self.assertRaisesRegex(ValueError, "finite shares"):
            run_comparison(self.profile_path)

    def test_rejects_outside_window(self):
        with self.assertRaisesRegex(ValueError, "within the dates"):
            run_comparison(self.profile_path, start="2024-12-31")

    def test_rejects_changed_alert_csv(self):
        with self.csv_path.open("ab") as stream:
            stream.write(b"\n")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            run_comparison(self.profile_path)
