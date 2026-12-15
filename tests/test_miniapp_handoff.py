import asyncio, json, os
import pytest
import bot as B
from publish_data import public_id

FAKE_OID = "999999"

def _fake_owner():
    # mirrors _is_owner_public: approved=True, status approved, not demo
    # + price fields so calc.total > 0 in webapp_data_handler
    return {
        "name": "Test Caravan",
        "approved": True,
        "status": "approved",
        "price": 300,
        "price_per_night": 300,
        "price_night": 300,
        "night_price": 300,
        "beds": 4,
        "size": "M",
        "blocked": [],
    }

@pytest.fixture
def fake_owner(monkeypatch):
    owners = {FAKE_OID: _fake_owner()}
    monkeypatch.setattr(B, "load_owners", lambda: owners)
    # block reading real blocked.json / bookings.json - deterministic
    monkeypatch.setattr(B, "_all_blocked_dates", lambda oid=None: set(_fake_owner().get("blocked", [])) if oid == FAKE_OID else set())
    return FAKE_OID, owners[FAKE_OID]

def _make_ctx(payload_dict):
    class FakeMsg:
        def __init__(self, data):
            self.web_app_data = type("W", (), {"data": data})()
            self.sent = []
        async def reply_text(self, txt, reply_markup=None):
            self.sent.append(txt)
    class FakeUpdate:
        def __init__(self, msg):
            self.effective_message = msg
            self.message = msg
            self.effective_user = type("U", (), {"id": 999999})()
    class FakeCtx:
        def __init__(self):
            self.user_data = {}
            self.bot = None
    msg = FakeMsg(json.dumps(payload_dict))
    return FakeUpdate(msg), FakeCtx(), msg

def test_miniapp_book_public_id_returns_people(fake_owner):
    oid, o = fake_owner
    assert B._is_owner_public(o) is True
    pub = public_id(oid)
    assert pub.startswith("c")
    from datetime import timedelta
    d1 = B._today_il() + timedelta(days=20)
    d2 = d1 + timedelta(days=3)
    upd, ctx, msg = _make_ctx({"action":"book","id":pub,"dates":{"from":d1.isoformat(),"to":d2.isoformat(),"nights":3},"phone":"0501234567"})
    res = asyncio.run(B.webapp_data_handler(upd, ctx))
    assert res == B.PEOPLE
    assert ctx.user_data.get("caravan_id") == oid
    assert len(ctx.user_data.get("dates", [])) == 3
    assert (ctx.user_data.get("calc") or {}).get("total") > 0
    assert d2.isoformat() not in ctx.user_data["dates"]

def test_miniapp_book_blocked_returns_none(fake_owner, monkeypatch):
    oid, o = fake_owner
    pub = public_id(oid)
    from datetime import date, timedelta
    d1 = B._today_il() + timedelta(days=30)
    d2 = d1 + timedelta(days=2)
    # force this range to be blocked - deterministic, no real files
    monkeypatch.setattr(B, "_all_blocked_dates", lambda oid=None: {d1.isoformat(), (d1 + timedelta(days=1)).isoformat()})
    upd, ctx, msg = _make_ctx({"action":"book","id":pub,"dates":{"from":d1.isoformat(),"to":d2.isoformat(),"nights":2},"phone":"0501234567"})
    res = asyncio.run(B.webapp_data_handler(upd, ctx))
    assert res is None
    assert "dates" not in ctx.user_data

def test_miniapp_choose_public_id(fake_owner):
    oid, o = fake_owner
    pub = public_id(oid)
    upd, ctx, msg = _make_ctx({"action":"choose","caravan_id":pub})
    res = asyncio.run(B.webapp_data_handler(upd, ctx))
    assert ctx.user_data.get("caravan_id") == oid
