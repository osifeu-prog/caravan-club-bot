import asyncio, sys
sys.path.insert(0, ".")
import bot as B

class FakeBot:
    def __init__(self): self.sent = []
    async def send_message(self, chat_id=None, text="", reply_markup=None, **kw):
        self.sent.append((chat_id, text, reply_markup)); return None

class FakeCtx:
    def __init__(self): self.bot = FakeBot(); self.user_data = {"pending_confirm": True, "caravan_id": "7757102350", "payment_proof_photo": None}
class FakeUser:
    id = 8789977826
class FakeUpd:
    effective_user = FakeUser()

def test_cash_sends_card_to_all_admins(monkeypatch):
    monkeypatch.setattr(B, "_owner_admin_ids", lambda: [7757102350, 224223270])
    monkeypatch.setattr(B, "load_owners", lambda: {"7757102350": {"approved": True, "demo": False}})
    monkeypatch.setattr(B, "_booking_summary_text", lambda ud: "SUMMARY #X")
    monkeypatch.setattr(B, "_exec_save", lambda *a, **k: True)
    monkeypatch.setattr(B, "DP", lambda n: __import__("pathlib").Path("nope_" + n))
    ctx = FakeCtx()
    # bookings.json לא קיים -> bookings=[]
    nid = asyncio.run(B._save_booking_and_notify_owner(FakeUpd(), ctx))
    assert nid == 1
    # בעלים + 2 אדמינים = לפחות 3 send_message
    assert len(ctx.bot.sent) >= 3, ctx.bot.sent
    admin_ids = [c for c, _, _ in ctx.bot.sent]
    assert 224223270 in admin_ids, f"admin2 missing: {admin_ids}"
    # כרטיס אדמין עם כפתורים
    assert any(m is not None for _, _, m in ctx.bot.sent), "no reply_markup"
    print(f"SMOKE OK: sent={len(ctx.bot.sent)} to={admin_ids}")
