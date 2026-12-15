import asyncio, json
import bot as B

def _make_ctx():
    class FakeBot:
        def __init__(self): self.sent = []
        async def send_message(self, chat_id=None, text=None, **kw):
            self.sent.append((chat_id, text))
    class FakeCtx:
        def __init__(self): self.bot = FakeBot()
    return FakeCtx()

def _setup_booking(tmp_path, monkeypatch, customer_id, caravan_id):
    bookings = [{"id": 99, "customer_id": customer_id, "caravan_id": caravan_id, "status": "PENDING_APPROVAL", "dates": ["2027-06-12"], "calc": {"total": 100}}]
    (tmp_path / "bookings.json").write_text(json.dumps(bookings), encoding="utf-8")
    monkeypatch.setattr(B, "DP", lambda name: str(tmp_path / name))
    # atomic_write_json writes via DP path - keep real one, it uses DP
    monkeypatch.setattr(B, "_sync_blocked", lambda b, flag: None)
    monkeypatch.setattr(B, "_owner_admin_ids", lambda: [])
    monkeypatch.setattr(B, "is_admin", lambda uid: True)  # even admin cannot self-approve
    monkeypatch.setattr(B, "load_owners", lambda: {str(caravan_id): {"approved": True, "status": "approved"}})
    return bookings

def test_no_self_approve_blocked(tmp_path, monkeypatch):
    _setup_booking(tmp_path, monkeypatch, customer_id=111, caravan_id=222)
    msgs = []
    async def reply_fn(txt): msgs.append(txt)
    ctx = _make_ctx()
    asyncio.run(B._decide_booking(99, True, 111, ctx, reply_fn))
    assert any("עצמך" in m for m in msgs), msgs
    # status must stay PENDING - not changed
    data = json.loads((tmp_path / "bookings.json").read_text(encoding="utf-8"))
    assert data[0]["status"] == "PENDING_APPROVAL"

def test_other_admin_can_approve(tmp_path, monkeypatch):
    _setup_booking(tmp_path, monkeypatch, customer_id=111, caravan_id=222)
    msgs = []
    async def reply_fn(txt): msgs.append(txt)
    ctx = _make_ctx()
    asyncio.run(B._decide_booking(99, True, 999, ctx, reply_fn))
    assert any("אושרה" in m for m in msgs), msgs
    data = json.loads((tmp_path / "bookings.json").read_text(encoding="utf-8"))
    assert data[0]["status"] == "approved"
