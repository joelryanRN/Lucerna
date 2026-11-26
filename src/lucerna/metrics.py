"""Descriptive statistics and warning-episode summaries."""

import math
import statistics

from .core import clip, merge


def average_ranks(values):
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        for k in range(i, j):
            ranks[order[k]] = (i + 1 + j) / 2
        i = j
    return ranks


def spearman(x, y):
    if len(x) != len(y) or len(x) < 2:
        return None
    a, b = average_ranks(x), average_ranks(y)
    ma, mb = statistics.mean(a), statistics.mean(b)
    va, vb = math.fsum((v-ma)**2 for v in a), math.fsum((v-mb)**2 for v in b)
    return math.fsum((u-ma)*(v-mb) for u, v in zip(a, b)) / math.sqrt(va*vb) if va and vb else None


def weighted_gini(pairs):
    pairs = sorted((v, w) for v, w in pairs if w > 0)
    if any(v < 0 for v, _ in pairs):
        raise ValueError('Gini here requires nonnegative values')
    total_w = math.fsum(w for _, w in pairs)
    total_v = math.fsum(v*w for v, w in pairs)
    if not total_w or not total_v:
        return 0.0
    cumulative = area = 0.0
    for v, w in pairs:
        share = v*w/total_v
        area += w/total_w * (2*cumulative + share)
        cumulative += share
    return 1-area


def episode_summary(store, weights, lo, hi, grid=1):
    raw = entries = exits = start_active = end_active = 0
    weighted_episode = weighted_transitions = 0.0
    max_duration = 0
    for pc, w in sorted(weights.items()):
        intervals = clip(store.get(pc, []), lo, hi)
        if grid > 1:
            intervals = clip(merge([(a//grid*grid, ((b+grid-1)//grid)*grid) for a, b in intervals]), lo, hi)
        n_entries = sum(lo < a < hi for a, _ in intervals)
        n_exits = sum(lo < b < hi for _, b in intervals)
        entries += n_entries
        exits += n_exits
        start_active += bool(intervals and intervals[0][0] == lo)
        end_active += bool(intervals and intervals[-1][1] == hi)
        raw += len(intervals)
        weighted_episode += len(intervals)*w
        weighted_transitions += (n_entries+n_exits)*w
        max_duration = max(max_duration, max((b-a for a, b in intervals), default=0))
    denom = math.fsum(weights.values()) * ((hi-lo)/86400)
    return {'grid_seconds': grid, 'episodes': raw, 'within_window_entries': entries,
            'within_window_exits': exits, 'units_active_at_start': start_active,
            'units_active_at_end': end_active, 'max_clipped_episode_hours': max_duration/3600,
            'weighted_episode_rate_per_day': weighted_episode/denom if denom else None,
            'weighted_transition_cycle_rate_per_day': weighted_transitions/2/denom if denom else None,
            'interpretation': 'warning-state episodes/transitions; no measured notifications, fatigue or behavior'}
