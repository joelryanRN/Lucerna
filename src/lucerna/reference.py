"""Independent endpoint sweep for checking interval totals."""


def sweep(events, windows):
    """Return integer exposure seconds for obs/cf × unmasked/all-mask/known-end."""
    totals = {k: [[0, 0] for _ in range(3)] for k in windows}
    state = [0, 0, 0, 0]
    times = sorted(events)
    for i, t in enumerate(times[:-1]):
        for j, delta in enumerate(events[t]):
            state[j] += delta
        if min(state) < 0:
            raise AssertionError('Unbalanced reference events')
        edge = times[i+1]
        for name, (a, b) in windows.items():
            span = max(0, min(edge, b)-max(t, a))
            if span:
                for variant, active in enumerate((True, state[2] > 0, state[3] > 0)):
                    if active:
                        totals[name][variant][0] += span*(state[0] > 0)
                        totals[name][variant][1] += span*(state[1] > 0)
    if times:
        for j, delta in enumerate(events[times[-1]]):
            state[j] += delta
    if any(state):
        raise AssertionError('Reference interval endpoints failed to balance')
    return totals
