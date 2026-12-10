import asyncio, json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

@pytest.fixture
def botmod(tmp_path, monkeypatch):
    import bot
    monkeypatch.setattr(bot, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(bot, "is_admin", lambda uid: False)
    monkeypatch.setattr(bot, "log_event", lambda *a, **k: None, raising=False)
    return bot

def _bookings(tmp_path, status="PENDING_APPROVAL", customer=42, caravan=777):
    (tmp_path / "bookings.json").write_text(json.dumps(
        [{"id": 1301, "customer_id": customer, "caravan_id": caravan, "dates": ["2030-01-10"], "status": status}]), encoding="utf-8")

def _saved(tmp_path):
    return json.loads((tmp_path / "bookings.json").read_text(encoding="utf-8"))

def _call(botmod, data, actor=42):
    q = SimpleNamespace(data=data, answer=AsyncMock(), message=SimpleNamespace(reply_text=AsyncMock()))
    upd = SimpleNamespace(callback_query=q, effective_user=SimpleNamespace(id=actor))
    ctx = SimpleNamespace(bot=SimpleNamespace(send_message=AsyncMock()), user_data={})
    asyncio.run(botmod.customer_cancel_booking_cb(upd, ctx))
    return q, ctx

def test_cancel_asks_confirm_first(botmod, tmp_path):
    _bookings(tmp_path)
    q, ctx = _call(botmod, "cancel_booking_1301")
    assert "לבטל" in q.message.reply_text.call_args.args[0]
    assert _saved(tmp_path)[0]["status"] == "PENDING_APPROVAL"

def test_cancel_no_keeps_booking(botmod, tmp_path):
    _bookings(tmp_path)
    q, ctx = _call(botmod, "cancel_booking_no_1301")
    assert _saved(tmp_path)[0]["status"] == "PENDING_APPROVAL"

def test_cancel_yes_cancels_and_notifies_owner(botmod, tmp_path):
    _bookings(tmp_path)
    q, ctx = _call(botmod, "cancel_booking_yes_1301")
    assert _saved(tmp_path)[0]["status"] == "cancelled_by_customer"
    ctx.bot.send_message.assert_awaited_once()
    assert ctx.bot.send_message.call_args.kwargs["chat_id"] == 777

def test_cancel_yes_on_hebrew_pending(botmod, tmp_path):
    _bookings(tmp_path, status="ממתין")
    _call(botmod, "cancel_booking_yes_1301")
    assert _saved(tmp_path)[0]["status"] == "cancelled_by_customer"

def test_cancel_approved_blocked(botmod, tmp_path):
    _bookings(tmp_path, status="approved")
    q, ctx = _call(botmod, "cancel_booking_yes_1301")
    assert "לא ניתן לבטל" in q.message.reply_text.call_args.args[0]
    assert _saved(tmp_path)[0]["status"] == "approved"

def test_cancel_stranger_blocked(botmod, tmp_path):
    _bookings(tmp_path)
    q, ctx = _call(botmod, "cancel_booking_yes_1301", actor=999)
    assert "אין גישה" in q.message.reply_text.call_args.args[0]
    assert _saved(tmp_path)[0]["status"] == "PENDING_APPROVAL"

def test_cancel_twice_second_is_idempotent(botmod, tmp_path):
    _bookings(tmp_path)
    _call(botmod, "cancel_booking_yes_1301")
    q, ctx = _call(botmod, "cancel_booking_yes_1301")
    assert "כבר בוטלה" in q.message.reply_text.call_args.args[0]
    assert _saved(tmp_path)[0]["status"] == "cancelled_by_customer"

def test_my_bookings_shows_cancel_button(botmod, tmp_path, monkeypatch):
    import bot as botmod2
    monkeypatch.setattr(botmod2, "is_admin", lambda uid: False)
    _bookings(tmp_path)
    upd = SimpleNamespace(effective_user=SimpleNamespace(id=42), message=SimpleNamespace(reply_text=AsyncMock()))
    ctx = SimpleNamespace(user_data={})
    asyncio.run(botmod2.my_bookings_cmd(upd, ctx))
    kb = upd.message.reply_text.call_args.kwargs.get("reply_markup")
    assert kb is not None
    flat = [b.callback_data for row in kb.inline_keyboard for b in row]
    assert "cancel_booking_1301" in flat