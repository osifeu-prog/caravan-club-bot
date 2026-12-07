import asyncio, json
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from telegram import Update
from telegram.ext import Application, ConversationHandler

MENU = ["🚐 קרוואנים", "🔍 חיפוש", "❤️ מועדפים", "⭐ ביקורות", "🏠 הקרוואן שלי",
        "👤 הפרופיל שלי", "🛠️ אדמין", "👥 קהילה", "🏕️ קבוצת בעלים"]
STATES = ["DATES", "PEOPLE", "ADDONS_S", "DETAILS", "DETAILS_PHONE", "DETAILS_LICENSE", "DEPOSIT", "PAYMENT"]

@pytest.fixture
def botmod(tmp_path, monkeypatch):
    import bot
    monkeypatch.setattr(bot, "DATA_DIR", str(tmp_path))
    return bot

@pytest.fixture
def app(botmod, monkeypatch):
    holder = []
    monkeypatch.setattr(Application, "run_webhook", lambda self, *a, **k: holder.append(self))
    botmod.main()
    assert holder, "main() did not reach run_webhook"
    return holder[0]

def _upd(text):
    return Update.de_json({"update_id": 1, "message": {"message_id": 1, "date": 1765100000,
        "chat": {"id": 42, "type": "private"},
        "from": {"id": 42, "is_bot": False, "first_name": "T"}, "text": text}}, None)



def _conv(app, botmod):
    return next(h for h in app.handlers[0] if isinstance(h, ConversationHandler) and botmod.DATES in h.states)

def _extract_callback(obj):
    if obj is None:
        return None
    if hasattr(obj, "callback") and callable(obj.callback):
        return obj.callback
    if isinstance(obj, (tuple, list)):
        for item in obj:
            found = _extract_callback(item)
            if found is not None:
                return found
    return None

def _winner(app, upd):
    for h in app.handlers[0]:
        res = h.check_update(upd)
        if res is None or res is False:
            continue
        if isinstance(h, ConversationHandler):
            return _extract_callback(res)
        return h.callback
    return None

@pytest.mark.parametrize("label", MENU)
@pytest.mark.parametrize("state", STATES)
def test_menu_button_not_captured_by_booking_state(app, botmod, label, state):
    _conv(app, botmod)._conversations[(42, 42)] = getattr(botmod, state)
    cb = _winner(app, _upd(label))
    assert cb is not None and cb.__name__ in ("main_menu_text_handler", "_menu_exit"), \
        f"{label!r} in {state} went to {getattr(cb, '__name__', cb)}"

def test_dates_text_still_reaches_on_dates(app, botmod):
    _conv(app, botmod)._conversations[(42, 42)] = botmod.DATES
    assert _winner(app, _upd("12.06-15.06")) is botmod.on_dates

@pytest.mark.parametrize("status", ["PENDING_APPROVAL", "ממתין", "approved", "CONFIRMED"])
def test_active_booking_blocks_dates(botmod, tmp_path, status):
    (tmp_path / "bookings.json").write_text(json.dumps(
        [{"id": 1, "status": status, "dates": ["2030-01-10", "2030-01-11"]}]), encoding="utf-8")
    assert "2030-01-10" in botmod._all_blocked_dates()

@pytest.mark.parametrize("status", ["rejected", "RELEASED"])
def test_inactive_booking_does_not_block(botmod, tmp_path, status):
    (tmp_path / "bookings.json").write_text(json.dumps(
        [{"id": 1, "status": status, "dates": ["2030-01-10"]}]), encoding="utf-8")
    assert "2030-01-10" not in botmod._all_blocked_dates()

def test_qa_works_from_button(botmod):
    reply = AsyncMock()
    upd = SimpleNamespace(message=None, effective_message=SimpleNamespace(reply_text=reply))
    asyncio.run(botmod.qa_cmd(upd, SimpleNamespace()))
    reply.assert_awaited_once()

def _run_dates(botmod, text):
    upd = SimpleNamespace(message=SimpleNamespace(text=text, reply_text=AsyncMock()))
    ctx = SimpleNamespace(user_data={})
    return asyncio.run(botmod.on_dates(upd, ctx)), ctx.user_data

def test_dates_never_in_past(botmod):
    state, ud = _run_dates(botmod, "12.04-15.04")
    assert state == botmod.PEOPLE
    assert min(ud["dates"]) >= date.today().isoformat(), ud["dates"]

def test_range_crossing_new_year(botmod):
    state, ud = _run_dates(botmod, "28.12-02.01")
    assert state == botmod.PEOPLE and len(ud["dates"]) == 5