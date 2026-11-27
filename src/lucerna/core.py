"""Interval arithmetic and geographic warning exposure."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import math


POLICIES = ('recorded_scope', 'district_widened', 'all_widened', 'province_only', 'recorded_without_communities')
FINE_POLICIES = ('recorded_scope', 'district_widened')


def stamp(s):
    if not isinstance(s, str):
        raise ValueError('Timestamp must be an ISO string')
    d = datetime.fromisoformat(s)
    if len(s) == 10:
        d = d.replace(tzinfo=timezone.utc)
    elif d.tzinfo is None:
        raise ValueError('Datetime timestamps require an explicit UTC offset; dates mean UTC midnight')
    if d.microsecond:
        raise ValueError('Subsecond timestamps are outside this integer-second protocol')
    return int(d.astimezone(timezone.utc).timestamp())


def merge(intervals):
    out = []
    for a, b in sorted(intervals):
        if type(a) is not int or type(b) is not int or b <= a:
            raise ValueError('Intervals require integer start < end')
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def clip(intervals, lo, hi):
    return [(max(a, lo), min(b, hi)) for a, b in intervals if min(b, hi) > max(a, lo)]


def intersect(a, b):
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        s, e = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if s < e:
            out.append((s, e))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out


def seconds(intervals, lo, hi):
    return sum(b - a for a, b in clip(intervals, lo, hi))


def month_seconds(intervals, lo, hi):
    out = Counter()
    for a, b in clip(intervals, lo, hi):
        while a < b:
            d = datetime.fromtimestamp(a, timezone.utc)
            nxt = datetime(d.year + (d.month == 12), d.month % 12 + 1, 1, tzinfo=timezone.utc)
            edge = min(b, int(nxt.timestamp()))
            out[d.strftime('%Y-%m')] += edge - a
            a = edge
    return out


@dataclass(frozen=True)
class Record:
    province: str
    district: str | None
    level: str
    start: int
    end: int
    naive: bool = False
    hromada: str | None = None


@dataclass(frozen=True)
class FineGeography:
    """Disjoint pieces of each district and the piece of each resolved hromada.

    A piece can include disconnected geometry. The caller verifies the
    boundaries and supplies weights for all pieces, including any remainder.
    """

    district_pieces: Mapping[str, Sequence[str]]
    hromada_pieces: Mapping[str, str]


def _fine_targets(fine, children):
    districts = [district for kids in children.values() for district in kids]
    if len(set(districts)) != len(districts) or set(districts) != set(fine.district_pieces):
        raise ValueError('Fine geography must partition every district exactly once')

    piece_district = {}
    for district, pieces in fine.district_pieces.items():
        if isinstance(pieces, str) or not pieces:
            raise ValueError('A district partition requires a sequence of pieces')
        for piece in pieces:
            if not isinstance(piece, str) or not piece or piece in piece_district:
                raise ValueError('Fine geography requires unique nonempty piece IDs')
            piece_district[piece] = district

    hromada_pieces = tuple(fine.hromada_pieces.values())
    if len(set(hromada_pieces)) != len(hromada_pieces) or not set(hromada_pieces) <= piece_district.keys():
        raise ValueError('Each resolved hromada must have its own known piece')

    province_pieces = {
        province: tuple(piece for district in kids for piece in fine.district_pieces[district])
        for province, kids in children.items()
    }
    return province_pieces, piece_district


def construct(records, children, lo, hi, policies=None, *, fine=None):
    """Union clipped intervals using the selected geography and its default policies."""
    if policies is None:
        policies = POLICIES if fine is None else FINE_POLICIES
    if type(lo) is not int or type(hi) is not int or hi <= lo:
        raise ValueError('Study window requires integer start < end')
    if not set(policies).issubset(POLICIES):
        raise ValueError('Unknown geographic construction')
    if fine is not None:
        if not set(policies).issubset(FINE_POLICIES):
            raise ValueError('Fine geography supports recorded_scope and district_widened')
        province_pieces, piece_district = _fine_targets(fine, children)
    timelines = {p: defaultdict(list) for p in policies}
    for r in records:
        if r.level not in ('oblast', 'raion', 'hromada') or r.province not in children:
            raise ValueError('Unknown record level or province')
        if r.level != 'oblast' and r.district not in children[r.province]:
            raise ValueError('District is missing or belongs to another province')
        if type(r.start) is not int or type(r.end) is not int or r.end <= r.start:
            raise ValueError('Invalid alert interval')
        if r.end <= lo or r.start >= hi:
            continue
        interval = (max(r.start, lo), min(r.end, hi))
        kids = children[r.province]
        actual = kids if r.level == 'oblast' else [r.district]
        if fine is not None:
            kids = province_pieces[r.province]
            if r.level == 'oblast':
                actual = kids
            elif r.level == 'raion':
                actual = fine.district_pieces[r.district]
            else:
                piece = fine.hromada_pieces.get(r.hromada)
                if piece is None:
                    raise ValueError('Hromada warning requires a resolved footprint')
                if piece_district[piece] != r.district:
                    raise ValueError('Hromada footprint belongs to another district')
                actual = (piece,)
        targets = {
            'recorded_scope': actual,
            'district_widened': kids if r.level in ('oblast', 'raion') else actual,
            'all_widened': kids,
            'province_only': kids if r.level == 'oblast' else [],
            'recorded_without_communities': actual if r.level != 'hromada' else []}
        for p in policies:
            for pc in targets[p]:
                if pc is None:
                    raise ValueError('Unresolved district')
                timelines[p][pc].append(interval)
    return {p: {pc: merge(iv) for pc, iv in store.items()} for p, store in timelines.items()}


def mask_intervals(records, lo, hi, exclude_imputed=False):
    out = defaultdict(list)
    for r in records:
        if not (exclude_imputed and r.naive) and r.end > lo and r.start < hi:
            out[r.province].append((max(r.start, lo), min(r.end, hi)))
    return {a: merge(iv) for a, iv in out.items()}


def apply_mask(store, masks, units):
    return {pc: intersect(store.get(pc, []), masks.get(units[pc]['adm1_pcode'], [])) for pc in units}


def weighted(store, weights, lo, hi):
    return math.fsum(seconds(store.get(pc, []), lo, hi) / 3600.0 * w for pc, w in sorted(weights.items()))


def contrast(observed, baseline):
    if baseline < 0 or observed < 0:
        raise ValueError('Negative exposure')
    return {'observed': observed, 'reconstructed': baseline, 'absolute_difference': baseline - observed,
            'reduction_percent': (baseline - observed) / baseline * 100 if baseline else None}
