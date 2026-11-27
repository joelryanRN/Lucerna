"""Run the fictional warning-exposure example."""
import argparse
from importlib.resources import files
import json

from .core import FINE_POLICIES, FineGeography, Record, construct, contrast, seconds, weighted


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


def run_hromada_example():
    fixture_path = files("lucerna").joinpath("examples", "hromada_partition.json")
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    children, window = fixture["children"], fixture["window"]
    fine = FineGeography(fixture["district_pieces"], fixture["hromada_pieces"])
    records = [Record(**row) for row in fixture["records"]]
    piece_weights = fixture["piece_weights"]
    district_weights = {
        district: sum(piece_weights[piece] for piece in pieces)
        for district, pieces in fine.district_pieces.items()
    }
    legacy = construct(records, children, *window, FINE_POLICIES)
    partitioned = construct(records, children, *window, FINE_POLICIES, fine=fine)
    direct = construct(
        (record for record in records if record.level == "hromada"),
        children, *window, FINE_POLICIES, fine=fine,
    )
    return {
        "direct_hromada_hours": {
            policy: {
                hromada: seconds(direct[policy].get(piece, []), *window) / 3600
                for hromada, piece in fine.hromada_pieces.items()
            }
            for policy in FINE_POLICIES
        },
        "fine_piece_hours": {
            policy: {
                piece: seconds(partitioned[policy].get(piece, []), *window) / 3600
                for piece in piece_weights
            }
            for policy in FINE_POLICIES
        },
        "fine_area_unit_hours": {
            policy: weighted(partitioned[policy], piece_weights, *window)
            for policy in FINE_POLICIES
        },
        "legacy_area_unit_hours": {
            policy: weighted(legacy[policy], district_weights, *window)
            for policy in FINE_POLICIES
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Calculate fictional warning exposure.")
    examples = {"example": run_example, "hromada-example": run_hromada_example}
    parser.add_argument("command", choices=examples)
    args = parser.parse_args(argv)
    print(json.dumps(examples[args.command](), indent=2))
    return 0
