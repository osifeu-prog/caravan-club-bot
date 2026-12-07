import asyncio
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




def test_reply_followup_relay(monkeypatch, tmp_path):
    import asyncio
    import bot

    sent = []
    threads_file = tmp_path / "support_threads.json"

    class _Bot:
        async def send_message(self, chat_id, text, **kwargs):
            sent.append((chat_id, text))

    class _User:
        def __init__(self, uid, name="Renter", uname="renter"):
            self.id = uid
            self.first_name = name
            self.username = uname

    class _Msg:
        def __init__(self, text):
            self.text = text
            self.replies = []
        async def reply_text(self, text, **kwargs):
            self.replies.append(text)

    class _Upd:
        def __init__(self, uid, text, name="Renter", uname="renter"):
            self.effective_user = _User(uid, name, uname)
            self.message = _Msg(text)
            self.effective_message = self.message

    class _Ctx:
        def __init__(self, args=None):
            self.bot = _Bot()
            self.args = args or []

    monkeypatch.setattr(bot, "DP", lambda name: str(tmp_path / name))
    monkeypatch.setattr(bot, "is_admin", lambda uid: uid == 999)
    monkeypatch.setattr(bot, "ADMIN_ID", 999)
    monkeypatch.setattr(bot, "log_event", lambda *a, **k: None)

    async def _run():
        admin_upd = _Upd(999, "/reply 8789977826 היי", name="Admin", uname="admin")
        await bot.reply_cmd(admin_upd, _Ctx(["8789977826", "היי"]))
        assert threads_file.exists()
        assert sent[-1][0] == 8789977826
        assert "↩️" in sent[-1][1]

        user_upd = _Upd(8789977826, "נתקעתי בהרשמה", name="O U", uname="ou_test")
        await bot._log_all_messages(user_upd, _Ctx())
        assert sent[-1][0] == 999
        assert "8789977826" in sent[-1][1]
        assert "נתקעתי בהרשמה" in sent[-1][1]
        assert "/reply 8789977826 " in sent[-1][1]

    asyncio.run(_run())
