"""Load a versioned local alert dataset and compare its geographic policies."""
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

from .core import FINE_POLICIES, FineGeography, Record, construct, contrast, stamp, weighted

SCHEMA = "lucerna-dataset-1"
METHODS = ("hromada", "legacy")
CSV_COLUMNS = {"oblast", "raion", "hromada", "level", "started_at", "finished_at", "source"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _timestamp(value):
    require(_text(value), "A date or ISO timestamp is required.")
    return stamp(value)


def _iso(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat().replace("+00:00", "Z")


def _index(rows, columns, value, name):
    require(isinstance(rows, list), f"{name} must be a list.")
    entries = {}
    for row in rows:
        require(isinstance(row, dict)
                and all(_text(row.get(key)) for key in (*columns, value)),
                f"{name} contains an incomplete label.")
        key = tuple(row[column] for column in columns)
        require(key not in entries, f"{name} contains a duplicate label.")
        entries[key] = row[value]
    return entries


def _weights(entries, keys, name):
    require(isinstance(entries, dict) and set(entries) == set(keys),
            f"{name} weights must match all expected geographic IDs.")
    require(all(type(value) in (float, int) and math.isfinite(value) and 0 <= value <= 1
                for value in entries.values()), f"{name} weights must be finite shares from zero to one.")
    require(math.isclose(math.fsum(entries.values()), 1, rel_tol=1e-9),
            f"{name} weights must sum to one.")
    return entries


@dataclass(frozen=True)
class Dataset:
    name: str
    source_url: str
    csv_path: Path
    sha256: str
    window: tuple[int, int]
    children: dict
    province_labels: dict
    raion_labels: dict
    hromada_labels: dict
    district_weights: dict
    geography: FineGeography
    piece_weights: dict


def _partition(fine, parent_by_district, district_weights):
    require(isinstance(fine, dict), "The dataset requires a fine geography partition.")
    district_pieces = fine.get("district_pieces")
    require(isinstance(district_pieces, dict)
            and set(district_pieces) == set(district_weights),
            "Fine geography must partition every raion.")
    parent_by_piece = {}
    for district, pieces in district_pieces.items():
        require(isinstance(pieces, list) and pieces and all(_text(piece) for piece in pieces),
                "Each raion requires a list of nonempty piece IDs.")
        for piece in pieces:
            require(piece not in parent_by_piece, "A piece ID occurs more than once.")
            parent_by_piece[piece] = district

    hromada_pieces = fine.get("hromada_pieces")
    require(isinstance(hromada_pieces, dict) and all(
        _text(key) and _text(piece) and piece in parent_by_piece
        for key, piece in hromada_pieces.items()
    ), "Each hromada must point to a known piece.")
    require(len(set(hromada_pieces.values())) == len(hromada_pieces),
            "Each resolved hromada must have its own piece ID.")

    piece_weights = _weights(fine.get("piece_weights"), parent_by_piece, "Piece")
    for district in parent_by_district:
        weight = math.fsum(piece_weights[piece] for piece in district_pieces[district])
        require(math.isclose(weight, district_weights[district], rel_tol=1e-9, abs_tol=1e-15),
                "Piece weights must conserve their parent raion's weight.")
    return FineGeography(district_pieces, hromada_pieces), piece_weights, parent_by_piece


def load_dataset(profile_path):
    """Read and validate the local dataset manifest."""
    path = Path(profile_path)
    with path.open(encoding="utf-8-sig") as stream:
        profile = json.load(stream)
    require(isinstance(profile, dict) and profile.get("schema") == SCHEMA,
            "Unsupported dataset profile schema.")
    name = profile.get("display_name")
    require(_text(name), "The dataset needs a display name.")
    dates = profile.get("window")
    require(isinstance(dates, list) and len(dates) == 2, "The dataset needs two window endpoints.")
    window = tuple(map(_timestamp, dates))
    require(window[0] < window[1], "The dataset start must precede its end.")
    info = profile.get("csv")
    require(isinstance(info, dict), "The dataset needs CSV provenance.")
    filename, digest = info.get("name"), info.get("sha256")
    require(_text(filename) and not any(char in filename for char in ("/", "\\", ":"))
            and filename.lower().endswith(".csv"),
            "The alert CSV must be a filename beside its dataset profile.")
    require(_text(digest) and re.fullmatch(r"[a-fA-F0-9]{64}", digest) is not None,
            "The dataset requires a SHA-256 for its alert CSV.")
    source_url = info.get("source_url", "")
    require(isinstance(source_url, str), "The source URL must be a string.")

    children = profile.get("children")
    require(isinstance(children, dict) and children, "The dataset needs an oblast and raion hierarchy.")
    parent_by_district = {}
    for province, districts in children.items():
        require(_text(province) and isinstance(districts, list) and districts
                and all(_text(district) for district in districts),
                "Every oblast needs a list of nonempty raion IDs.")
        for district in districts:
            require(district not in parent_by_district, "A raion ID occurs more than once.")
            parent_by_district[district] = province
    district_weights = _weights(profile.get("district_weights"), parent_by_district, "Raion")
    provinces = profile.get("province_labels")
    require(isinstance(provinces, dict) and all(
        _text(label) and _text(province) and province in children
        for label, province in provinces.items()
    ), "Each oblast label must point to a known oblast.")
    raions = _index(profile.get("raion_labels"), ("oblast", "raion"), "district", "Raion labels")
    for (oblast, _), district in raions.items():
        require(oblast in provinces and parent_by_district.get(district) == provinces[oblast],
                "A raion label belongs to a different or unknown oblast.")
    geography, piece_weights, parent_by_piece = _partition(
        profile.get("fine"), parent_by_district, district_weights,
    )
    hromadas = _index(profile.get("hromada_labels"), ("oblast", "raion", "hromada"),
                      "id", "Hromada labels")
    for (oblast, raion, _), identifier in hromadas.items():
        require((oblast, raion) in raions and identifier in geography.hromada_pieces
                and parent_by_piece[geography.hromada_pieces[identifier]] == raions[oblast, raion],
                "A hromada label belongs to a different or unknown raion.")
    return Dataset(name, source_url, path.parent / filename, digest.lower(), window, children,
                   provinces, raions, hromadas, district_weights, geography, piece_weights)


def dataset_info(profile_path):
    """Return display information for a local dataset profile."""
    data = load_dataset(profile_path)
    return {"name": data.name, "window": list(map(_iso, data.window)),
            "csv_sha256": data.sha256, "provenance": data.source_url}


def _read_records(data, lo, hi, method):
    digest = hashlib.sha256()
    records = []
    with data.csv_path.open("rb") as stream:
        def decoded_lines():
            for number, raw in enumerate(stream):
                digest.update(raw)
                yield raw.decode("utf-8-sig" if number == 0 else "utf-8")

        reader = csv.DictReader(decoded_lines(), strict=True)
        require(reader.fieldnames is not None and len(reader.fieldnames) == len(CSV_COLUMNS)
                and set(reader.fieldnames) == CSV_COLUMNS, "The alert CSV header differs from the profile format.")
        for row in reader:
            require(None not in row and all(value is not None for value in row.values()),
                    "An alert CSV row has the wrong number of fields.")
            start, end = map(_timestamp, (row["started_at"], row["finished_at"]))
            require(end >= start, "An alert ends before it starts.")
            if end == start or end <= lo or start >= hi:
                continue
            level = row["level"]
            require(level in ("oblast", "raion", "hromada"), "An alert has an unknown geographic level.")
            label = row["oblast"]
            province = data.province_labels.get(label)
            require(province is not None, "An overlapping alert has an unmapped oblast.")
            district, identifier = None, None
            if level != "oblast":
                district = data.raion_labels.get((label, row["raion"]))
                require(district is not None, "An overlapping alert has an unmapped raion.")
            if level == "hromada" and method == "hromada":
                identifier = data.hromada_labels.get((label, row["raion"], row["hromada"]))
                require(identifier is not None, "An overlapping hromada alert has no validated footprint.")
            records.append(Record(province, district, level, start, end, hromada=identifier))
    require(digest.hexdigest() == data.sha256, "The alert CSV differs from the profile's SHA-256.")
    return records


def run_comparison(profile_path, method="hromada", start=None, end=None):
    """Compare official recorded and widened coverage for the selected window."""
    require(method in METHODS, "Choose hromada or legacy calculation.")
    data = load_dataset(profile_path)
    lo = data.window[0] if start is None else _timestamp(start)
    hi = data.window[1] if end is None else _timestamp(end)
    require(data.window[0] <= lo < hi <= data.window[1],
            "Choose an ordered window within the dates supported by the dataset profile.")
    records = _read_records(data, lo, hi, method)
    fine = data.geography if method == "hromada" else None
    weights = data.piece_weights if fine is not None else data.district_weights
    stores = construct(records, data.children, lo, hi, FINE_POLICIES, fine=fine)
    result = contrast(*(weighted(stores[policy], weights, lo, hi) for policy in FINE_POLICIES))
    return {
        "dataset": data.name, "method": method, "window": [_iso(lo), _iso(hi)],
        "csv_sha256": data.sha256, "units": "registry-area hours", "area_official": result,
    }
