"""Run the fictional warning-exposure example."""
import argparse
import csv
from importlib.resources import files
import json
from pathlib import Path

from . import __version__
from .archive import METHODS, run_comparison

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
    parser = argparse.ArgumentParser(description="Calculate geographic warning exposure.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    examples = {"example": run_example, "hromada-example": run_hromada_example}
    for name in examples:
        commands.add_parser(name, help="Run a packaged fictional example")

    compare = commands.add_parser("compare", help="Compare coverage for a local dataset")
    compare.add_argument("--data", type=Path, required=True, help="Path to a dataset profile")
    compare.add_argument("--method", choices=METHODS, default="hromada")
    compare.add_argument("--start", help="Inclusive UTC starting date or ISO timestamp")
    compare.add_argument("--end", help="Exclusive UTC ending date or ISO timestamp")
    gui = commands.add_parser("gui", help="Open the offline desktop app")
    gui.add_argument("--data", type=Path, help="Path to a dataset profile")
    gui.add_argument("--smoke", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    try:
        if args.command == "gui":
            from .gui import launch
            return launch(args.data, smoke=args.smoke)
        if args.command == "compare":
            result = run_comparison(args.data, args.method, args.start, args.end)
        else:
            result = examples[args.command]()
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"lucerna: {error}\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
