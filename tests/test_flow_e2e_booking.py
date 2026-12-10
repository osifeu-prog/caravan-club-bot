import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

@pytest.fixture
def botmod(tmp_path, monkeypatch):
    import bot
    monkeypatch.setattr(bot, "DATA_DIR", str(tmp_path))
    return bot

def _msg(text):
    return SimpleNamespace(message=SimpleNamespace(text=text, reply_text=AsyncMock()), effective_user=None)

def _cb(data):
    q = SimpleNamespace(data=data, answer=AsyncMock(), message=SimpleNamespace(reply_text=AsyncMock()))
    return SimpleNamespace(callback_query=q), q

def test_full_booking_flow_dates_people_pickup(botmod):
    ctx = SimpleNamespace(user_data={})
    # 1. תאריכים -> PEOPLE
    state = asyncio.run(botmod.on_dates(_msg("12.06-15.06"), ctx))
    assert state == botmod.PEOPLE
    # 2. טקסט 1 נדחה, נשארים ב-PEOPLE
    state = asyncio.run(botmod.on_people(_msg("1"), ctx))
    assert state == botmod.PEOPLE
    assert "people" not in ctx.user_data
    # 3. טקסט 12 נדחה, נשארים ב-PEOPLE
    state = asyncio.run(botmod.on_people(_msg("12"), ctx))
    assert state == botmod.PEOPLE
    assert "people" not in ctx.user_data
    # 4. טקסט 4 מתקבל -> PICKUP
    state = asyncio.run(botmod.on_people(_msg("4"), ctx))
    assert state == botmod.PICKUP
    assert ctx.user_data["people"] == "4"
    # 5. כפתור איסוף מחדרה -> ADDONS_S
    upd, q = _cb("pick_hadera")
    ctx2 = SimpleNamespace(user_data=dict(ctx.user_data))
    state = asyncio.run(botmod.on_pickup_btn(upd, ctx2))
    assert state == botmod.ADDONS_S
    assert ctx2.user_data.get("pickup") is not None

def test_people_button_flow_reject_then_accept(botmod):
    ctx = SimpleNamespace(user_data={})
    # כפתור לא חוקי נשאר ב-PEOPLE
    upd, q = _cb("people_1")
    state = asyncio.run(botmod.on_people_btn(upd, ctx))
    assert state == botmod.PEOPLE
    assert "people" not in ctx.user_data
    # כפתור חוקי עובר ל-PICKUP
    upd, q = _cb("people_6")
    state = asyncio.run(botmod.on_people_btn(upd, ctx))
    assert state == botmod.PICKUP
    assert ctx.user_data["people"] == "6"