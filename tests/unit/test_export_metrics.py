"""Unit test cho scripts/export_metrics.py với CloudWatch giả (không gọi AWS)."""

from datetime import datetime, timedelta, timezone

import pytest

from scripts import export_metrics as em


def test_parse_local_is_vietnam_time():
    t = em.parse_local("2026-12-28 22:20:05")
    assert t.utcoffset() == timedelta(hours=7)
    assert t.astimezone(timezone.utc).hour == 15


def test_window_is_minus_1_plus_5_minutes_rounded():
    begin, finish, period = em.build_window(em.parse_local("2026-12-28 22:20:05"),
                                            em.parse_local("2026-12-28 22:30:12"))
    assert begin.strftime("%H:%M:%S") == "22:19:00"
    assert finish.strftime("%H:%M:%S") == "22:36:00"
    assert period == 17 * 60 and period % 60 == 0


def test_window_rejects_end_before_start():
    with pytest.raises(ValueError):
        em.build_window(em.parse_local("2026-12-28 22:30:00"), em.parse_local("2026-12-28 22:20:00"))


def test_fmt_num():
    assert em.fmt_num(None) == "—"
    assert em.fmt_num(1234.0) == "1.234"
    assert em.fmt_num(812.46) == "812,5"


def test_total_sum_and_max():
    pts = [{"Sum": 3.0}, {"Sum": 4.0}]
    assert em.total(pts, "Sum") == 7.0
    assert em.total([{"Maximum": 2.0}, {"Maximum": 9.0}], "Maximum") == 9.0
    assert em.total([], "Sum") is None


class FakeCloudWatch:
    """Trả 2 điểm 60 giây cho mọi metric; p50/p95 trả 1 điểm cho cả khung."""

    def __init__(self):
        self.calls = []

    def get_metric_statistics(self, **kw):
        self.calls.append(kw)
        assert not ("Statistics" in kw and "ExtendedStatistics" in kw)
        t0 = kw["StartTime"]
        if "ExtendedStatistics" in kw:
            stat = kw["ExtendedStatistics"][0]
            return {"Datapoints": [{"Timestamp": t0, "ExtendedStatistics": {stat: 100.0}}]}
        stat = kw["Statistics"][0]
        if kw["MetricName"] == "Throttles":
            return {"Datapoints": []}
        return {"Datapoints": [{"Timestamp": t0 + timedelta(minutes=1), stat: 5.0},
                               {"Timestamp": t0, stat: 2.0}]}


def test_collect_and_render():
    begin, finish, period = em.build_window(em.parse_local("2026-12-28 22:20:05"),
                                            em.parse_local("2026-12-28 22:30:12"))
    fake = FakeCloudWatch()
    history = {"pg-transaction-canceled-ci": [
        {"Timestamp": begin + timedelta(minutes=3), "HistorySummary": "Alarm updated from OK to ALARM"}]}
    sections = em.collect(em.Exporter(fake, begin, finish, period), lambda name: history.get(name, []))
    text = em.render({"start": "28/12/2026 22:20:05", "end": "22:30:12", "begin": "22:19",
                      "finish": "22:36", "account": "771378210330", "exported": "x"}, sections)

    assert "| pg-transfer-ci | 7 | 7 | — | 5 | 100 | 100 |" in text
    assert "| 22:19 | 2 | 2 | — |" in text and "| 22:20 | 5 | 5 | — |" in text
    assert "| **cả khung** | 7 | 5 | — |" in text
    assert "22:22:00 | Alarm updated from OK to ALARM" in text
    assert "| pg-api-5xx-ci | — | không chuyển trạng thái trong khung |" in text
    pct = [c for c in fake.calls if "ExtendedStatistics" in c]
    assert pct and all(c["Period"] == period for c in pct)
