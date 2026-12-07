from datetime import datetime
from stuck_tracker import classify_events
def _ev(uid, state, ts):
    return {"uid": uid, "state": state, "ts": ts}
def _now(ts):
    return datetime.fromisoformat(ts).timestamp()
def test_stuck_after_3_same_step():
    evs = [_ev("1", "DATES", "2026-12-07T10:00:00"), _ev("1", "DATES", "2026-12-07T10:01:00"), _ev("1", "DATES", "2026-12-07T10:02:00")]
    r = classify_events(evs, now=_now("2026-12-07T10:03:00"))
    assert r["1"]["status"] == "STUCK" and r["1"]["attempts"] == 3
def test_paused_not_stuck():
    evs = [_ev("2", "DATES", "2026-12-07T10:00:00"), _ev("2", "DATES", "2026-12-07T10:01:00")]
    r = classify_events(evs, now=_now("2026-12-07T10:05:00"))
    assert r["2"]["status"] == "PAUSED"
def test_resumed_after_pause():
    evs = [_ev("3", "DATES", "2026-12-07T10:00:00"), _ev("3", "DEPOSIT", "2026-12-07T11:00:00")]
    r = classify_events(evs, now=_now("2026-12-07T11:05:00"))
    assert r["3"]["status"] == "RESUMED"
def test_abandoned_after_24h():
    evs = [_ev("4", "PAYMENT", "2026-12-06T10:00:00")]
    r = classify_events(evs, now=_now("2026-12-07T12:00:00"))
    assert r["4"]["status"] == "ABANDONED"
