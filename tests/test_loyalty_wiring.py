import asyncio, json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
import loyalty as L

DATES = ["2030-01-10", "2030-01-11", "2030-01-12"]

@pytest.fixture
def botmod(tmp_path, monkeypatch):
    import bot
    monkeypatch.setattr(bot, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(bot, "is_admin", lambda uid: True)
    monkeypatch.setattr(bot, "log_event", lambda *a, **k: None, raising=False)
    return bot

def _bookings(tmp_path, status="PENDING_APPROVAL"):
    (tmp_path / "bookings.json").write_text(json.dumps(
        [{"id": 1301, "customer_id": 42, "dates": DATES, "status": status}]), encoding="utf-8")

def _decide(botmod, data):
    q = SimpleNamespace(data=data, answer=AsyncMock(), edit_message_reply_markup=AsyncMock(),
                        message=SimpleNamespace(reply_text=AsyncMock()))
    upd = SimpleNamespace(callback_query=q, effective_user=SimpleNamespace(id=1))
    ctx = SimpleNamespace(bot=SimpleNamespace(send_message=AsyncMock()), user_data={})
    asyncio.run(botmod.on_admin_decision(upd, ctx))

def test_approval_awards_once(botmod, tmp_path):
    _bookings(tmp_path)
    _decide(botmod, "approve_1301")
    assert L.balance(tmp_path, 42) == 30
    _decide(botmod, "approve_1301")
    assert L.balance(tmp_path, 42) == 30

def test_rejection_awards_nothing(botmod, tmp_path):
    _bookings(tmp_path)
    _decide(botmod, "reject_1301")
    assert L.balance(tmp_path, 42) == 0

def test_already_decided_booking_awards_nothing(botmod, tmp_path):
    _bookings(tmp_path, status="approved")
    _decide(botmod, "approve_1301")
    assert L.balance(tmp_path, 42) == 0

def test_ledger_failure_does_not_block_approval(botmod, tmp_path, monkeypatch):
    _bookings(tmp_path)
    def boom(*a, **k):
        raise RuntimeError("ledger down")
    monkeypatch.setattr(L, "award_booking", boom)
    _decide(botmod, "approve_1301")
    saved = json.loads((tmp_path / "bookings.json").read_text(encoding="utf-8"))
    assert saved[0]["status"] == "approved"

def test_referral_bonus_on_friends_first_approval(botmod, tmp_path):
    assert botmod._link_ref_from_start(42, "ref_7")
    _bookings(tmp_path)
    _decide(botmod, "approve_1301")
    assert L.balance(tmp_path, 7) == 50 and L.balance(tmp_path, 42) == 30  # referral=50, booking=3 לילות*10=30

def test_existing_customer_cannot_be_linked(botmod, tmp_path):
    _bookings(tmp_path)
    assert not botmod._link_ref_from_start(42, "ref_7")

def test_self_garbage_and_repeat_links_rejected(botmod):
    assert not botmod._link_ref_from_start(5, "ref_5")
    assert not botmod._link_ref_from_start(5, "ref_abc")
    assert not botmod._link_ref_from_start(5, "owner")
    assert botmod._link_ref_from_start(5, "ref_9")
    assert not botmod._link_ref_from_start(5, "ref_8")

def test_points_command_shows_balance_and_no_discount_claims(botmod, tmp_path):
    L.award(tmp_path, 42, 30, "booking", 1301)
    reply = AsyncMock()
    upd = SimpleNamespace(effective_user=SimpleNamespace(id=42), effective_message=SimpleNamespace(reply_text=reply))
    ctx = SimpleNamespace(bot=SimpleNamespace(get_me=AsyncMock(return_value=SimpleNamespace(username="CaravanIL_bot"))))
    asyncio.run(botmod.points_cmd(upd, ctx))
    text = reply.await_args.args[0]
    assert "30" in text and "start=ref_42" in text and "%" not in text

def test_points_command_survives_corrupt_ledger(botmod, tmp_path):
    (tmp_path / "points_ledger.json").write_text("{broken", encoding="utf-8")
    reply = AsyncMock()
    upd = SimpleNamespace(effective_user=SimpleNamespace(id=42), effective_message=SimpleNamespace(reply_text=reply))
    asyncio.run(botmod.points_cmd(upd, SimpleNamespace(bot=SimpleNamespace())))
    reply.assert_awaited_once()
    assert (tmp_path / "points_ledger.json").read_text(encoding="utf-8") == "{broken"