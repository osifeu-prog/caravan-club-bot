import asyncio, json, os
import bot as B
from publish_data import public_id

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

def _public_owner():
    owners = B.load_owners()
    for k, v in owners.items():
        if B._is_owner_public(v):
            return str(k), v
    raise AssertionError("no public owner in fixture")

def test_miniapp_book_public_id_returns_people():
    oid, o = _public_owner()
    pub = public_id(oid)
    assert pub.startswith("c")  # HMAC format, NOT caravan-
    from datetime import timedelta
    d1 = B._today_il() + timedelta(days=20)
    d2 = d1 + timedelta(days=3)
    upd, ctx, msg = _make_ctx({"action":"book","id":pub,"dates":{"from":d1.isoformat(),"to":d2.isoformat(),"nights":3},"phone":"0501234567"})
    res = asyncio.run(B.webapp_data_handler(upd, ctx))
    assert res == B.PEOPLE
    assert ctx.user_data.get("caravan_id") == oid
    assert len(ctx.user_data.get("dates", [])) == 3
    assert (ctx.user_data.get("calc") or {}).get("total") > 0
    # checkout day is NOT a blocked night - dates exclude d2
    assert d2.isoformat() not in ctx.user_data["dates"]

def test_miniapp_book_blocked_returns_none():
    oid, o = _public_owner()
    pub = public_id(oid)
    blocked = sorted(B._all_blocked_dates(oid))
    if not blocked:
        return  # no blocked dates in fixture - skip
    from datetime import date
    d1 = date.fromisoformat(blocked[0])
    d2 = d1 + __import__("datetime").timedelta(days=2)
    upd, ctx, msg = _make_ctx({"action":"book","id":pub,"dates":{"from":d1.isoformat(),"to":d2.isoformat(),"nights":2},"phone":"0501234567"})
    res = asyncio.run(B.webapp_data_handler(upd, ctx))
    assert res is None
    assert "dates" not in ctx.user_data

def test_miniapp_choose_public_id():
    oid, o = _public_owner()
    pub = public_id(oid)
    upd, ctx, msg = _make_ctx({"action":"choose","caravan_id":pub})
    res = asyncio.run(B.webapp_data_handler(upd, ctx))
    assert ctx.user_data.get("caravan_id") == oid
