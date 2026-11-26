"""Run the fictional warning-exposure example."""
import argparse
from importlib.resources import files
import json

from .core import Record, construct, contrast, weighted


def run_example():
    fixture_path = files("lucerna").joinpath("examples", "three_districts.json")
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    window = fixture["window"]
    weights = fixture["equal_district_weights"]
    records = [Record(**row) for row in fixture["records"]]
    timelines = construct(records, fixture["children"], *window)
    hours = {
        policy: weighted(timelines[policy], weights, *window)
        for policy in ("recorded_scope", "district_widened", "all_widened")
    }
    return {
        "district_hours": hours,
        "district_widened_reduction_percent": contrast(
            hours["recorded_scope"], hours["district_widened"]
        )["reduction_percent"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Calculate fictional warning exposure.")
    parser.add_argument("command", choices=["example"])
    parser.parse_args(argv)
    print(json.dumps(run_example(), indent=2))
    return 0
