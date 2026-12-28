import unittest
from dataclasses import replace
from check import FIRST, SECOND, THIRD, assess, replay, union_us


class ProjectionTests(unittest.TestCase):
    def test_demo(self):
        rows = list(replay())
        self.assertEqual([r["verdict"] for r in rows], ["NEW", "REUSED", "CONFLICT", "UNKNOWN"])
        self.assertEqual(rows[1]["begin_pct"], 70.8)
        self.assertEqual(rows[1]["begin_us"], 85000)
        self.assertEqual(rows[1]["cause"], "unconfirmed")
        self.assertTrue(all(r["source"] == "synthetic" for r in rows))

    def test_missing_result_link(self):
        self.assertEqual(assess(SECOND, set())["verdict"], "UNKNOWN")

    def test_repeat_new(self):
        self.assertEqual(assess(FIRST, {"R1"})["verdict"], "UNKNOWN")

    def test_conflicting_result(self):
        self.assertEqual(assess(replace(THIRD, result="R1"), {"R1"})["verdict"], "UNKNOWN")

    def test_wrong_reason(self):
        self.assertEqual(assess(replace(THIRD, reason="OTHER"), set())["verdict"], "UNKNOWN")

    def test_gap(self):
        for change in (dict(closed=False), dict(lost=True), dict(same_clock=False),
                       dict(spans=FIRST.spans[:-1]), dict(elapsed=5), dict(decision="OTHER")):
            self.assertEqual(assess(replace(FIRST, **change), set())["verdict"], "UNKNOWN")

    def test_serial_overlap(self):
        spans = (("input", 0, 2100),) + FIRST.spans[1:]
        self.assertEqual(assess(replace(FIRST, spans=spans), set())["verdict"], "UNKNOWN")

    def test_zero_length(self):
        spans = tuple((n, 0, 0) for n, _, _ in FIRST.spans)
        self.assertIsNone(assess(replace(FIRST, spans=spans, elapsed=0), set())["begin_pct"])

    def test_parallel(self):
        self.assertEqual(union_us([(40, 90), (10, 70), (11, 20)]), 80)
        self.assertEqual(union_us([]), 0)

    def test_bad_interval(self):
        for pair in [(-1, 1), (4, 3), (True, 3)]:
            with self.assertRaises(ValueError):
                union_us([pair])
