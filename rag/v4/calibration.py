import math


def choose_threshold(rows, max_false_accept=.2):
    """rows: (support_score, candidate_evidence_suffices). Development data only."""
    if not rows or not all(math.isfinite(float(s)) for s, _ in rows):
        raise ValueError('missing or invalid development scores')
    pos = sum(bool(y) for _, y in rows)
    neg = len(rows) - pos
    if not pos or not neg:
        raise ValueError('both classes required')
    feasible = []
    for t in sorted({float(s) for s, _ in rows} | {float('inf')}):
        fp = sum(s >= t and not y for s, y in rows)
        tp = sum(s >= t and bool(y) for s, y in rows)
        if fp / neg <= max_false_accept:
            feasible.append((tp / pos, -fp / neg, t))
    return max(feasible)[2]  # may be inf, meaning reject all
