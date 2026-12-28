"""Offline synthetic projections only. No input, storage, network or business actions."""
import json
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Case:
    trace: str
    decision: str
    result: str | None
    reason: str | None
    elapsed: int
    spans: tuple[tuple[str, int, int], ...]
    closed: bool = True
    lost: bool = False
    same_clock: bool = True


def union_us(intervals):
    total = stop = 0
    for a, b in sorted(intervals):
        if type(a) is not int or type(b) is not int or not 0 <= a <= b:
            raise ValueError("invalid interval")
        total += max(0, b - max(stop, a))
        stop = max(stop, b)
    return total


COMMON = ("input", "db.open", "db.begin", "lookup")
PATHS = {
    "NEW": COMMON + ("reconcile", "write", "db.exit", "response"),
    "REUSED": COMMON + ("write", "db.exit", "response"),
    "CONFLICT": COMMON + ("db.exit", "response"),
}


def assess(c, known):
    def unknown(reason):
        return dict(verdict="UNKNOWN", reason=reason)

    if c.closed is not True or c.lost is not False or c.same_clock is not True:
        return unknown("evidence_gap")
    if type(c.elapsed) is not int or c.elapsed < 0:
        return unknown("duration")
    if tuple(name for name, _, _ in c.spans) != PATHS.get(c.decision):
        return unknown("path")
    stop = 0
    for _, a, b in c.spans:
        if type(a) is not int or type(b) is not int or not stop <= a <= b <= c.elapsed:
            return unknown("clock_or_order")
        stop = b
    if c.decision == "CONFLICT":
        if c.reason != "KEY_REUSED" or c.result is not None:
            return unknown("conflict")
    elif not c.result or c.reason is not None or (c.result in known) != (c.decision == "REUSED"):
        return unknown("result_link")
    measured = union_us((a, b) for _, a, b in c.spans)
    begin = next(b - a for name, a, b in c.spans if name == "db.begin")
    return dict(verdict=c.decision, result=c.result, reason=c.reason,
                elapsed_us=c.elapsed, outside_spans_us=c.elapsed - measured,
                begin_us=begin, begin_pct=round(100 * begin / c.elapsed, 1) if c.elapsed else None,
                cause="unconfirmed")


def sample(trace, decision, result, points):
    names = PATHS[decision]
    assert len(points) == len(names) + 1
    spans = tuple((name, a * 1000, b * 1000) for name, a, b in zip(names, points, points[1:]))
    return Case(trace, decision, result, "KEY_REUSED" if decision == "CONFLICT" else None,
                points[-1] * 1000, spans)


FIRST = sample("t01", "NEW", "R1", [0, 2, 4, 7, 9, 24, 26, 29, 30])
SECOND = sample("t02", "REUSED", "R1", [0, 2, 5, 90, 100, 104, 118, 120])
THIRD = sample("t03", "CONFLICT", None, [0, 1, 2, 4, 6, 7, 8])
FOURTH = replace(SECOND, trace="t04", closed=False, spans=SECOND.spans[:-1])


def replay():
    known = set()
    for case in (FIRST, SECOND, THIRD, FOURTH):
        row = assess(case, known)
        if row["verdict"] == "NEW":
            known.add(case.result)
        yield {"source": "synthetic", "trace": case.trace, **row}


if __name__ == "__main__":
    for row in replay():
        print(json.dumps(row))
