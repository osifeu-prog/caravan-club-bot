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

@pytest.mark.parametrize("text", ["1", "12", "3", "5", "0", "abc", "", "4 נוסעים"])
def test_people_text_rejects_non_246(botmod, text):
    upd = _msg(text)
    ctx = SimpleNamespace(user_data={})
    state = asyncio.run(botmod.on_people(upd, ctx))
    assert state == botmod.PEOPLE
    assert "people" not in ctx.user_data
    assert upd.message.reply_text.await_count == 1

@pytest.mark.parametrize("text", ["2", "4", "6"])
def test_people_text_accepts_246(botmod, text):
    upd = _msg(text)
    ctx = SimpleNamespace(user_data={})
    state = asyncio.run(botmod.on_people(upd, ctx))
    assert state == botmod.PICKUP
    assert ctx.user_data["people"] == text

@pytest.mark.parametrize("data", ["people_1", "people_12", "people_3", "people_abc"])
def test_people_button_rejects_non_246(botmod, data):
    upd, q = _cb(data)
    ctx = SimpleNamespace(user_data={})
    state = asyncio.run(botmod.on_people_btn(upd, ctx))
    assert state == botmod.PEOPLE
    assert "people" not in ctx.user_data
    assert q.answer.await_count == 1

@pytest.mark.parametrize("data,expected", [("people_2", "2"), ("people_4", "4"), ("people_6", "6")])
def test_people_button_accepts_246(botmod, data, expected):
    upd, q = _cb(data)
    ctx = SimpleNamespace(user_data={})
    state = asyncio.run(botmod.on_people_btn(upd, ctx))
    assert state == botmod.PICKUP
    assert ctx.user_data["people"] == expected
    assert q.answer.await_count == 1