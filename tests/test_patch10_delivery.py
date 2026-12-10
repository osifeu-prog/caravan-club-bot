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
    return SimpleNamespace(callback_query=q, effective_user=None), q

def test_hadera_unchanged_goes_straight_to_addons(botmod):
    ctx = SimpleNamespace(user_data={})
    upd, q = _cb("pick_hadera")
    state = asyncio.run(botmod.on_pickup_btn(upd, ctx))
    assert state == botmod.ADDONS_S
    assert ctx.user_data["pickup"] == "חדרה"
    assert "delivery_address" not in ctx.user_data
    assert "delivery_step" not in ctx.user_data

def test_delivery_full_flow(botmod):
    ctx = SimpleNamespace(user_data={})
    upd, q = _cb("pick_delivery")
    state = asyncio.run(botmod.on_pickup_btn(upd, ctx))
    assert state == botmod.PICKUP
    assert ctx.user_data["pickup"] == "הובלה"
    assert ctx.user_data["delivery_step"] == "address"
    state = asyncio.run(botmod.on_delivery_text(_msg("abc"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_address" not in ctx.user_data
    state = asyncio.run(botmod.on_delivery_text(_msg("הרצל 12, תל אביב"), ctx))
    assert state == botmod.PICKUP
    assert ctx.user_data["delivery_step"] == "details"
    state = asyncio.run(botmod.on_delivery_text(_msg("ב"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_details" not in ctx.user_data
    state = asyncio.run(botmod.on_delivery_text(_msg("בניין ב, קומה 3"), ctx))
    assert state == botmod.PICKUP
    assert ctx.user_data["delivery_step"] == "time"
    state = asyncio.run(botmod.on_delivery_text(_msg("14"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_time" not in ctx.user_data
    state = asyncio.run(botmod.on_delivery_text(_msg("14:00"), ctx))
    assert state == botmod.ADDONS_S
    assert ctx.user_data["delivery_address"] == "הרצל 12, תל אביב"
    assert ctx.user_data["delivery_details"] == "בניין ב, קומה 3"
    assert ctx.user_data["delivery_time"] == "14:00"
    assert "delivery_step" not in ctx.user_data

def test_delivery_text_without_step_stays_in_pickup(botmod):
    ctx = SimpleNamespace(user_data={})
    state = asyncio.run(botmod.on_delivery_text(_msg("שלום"), ctx))
    assert state == botmod.PICKUP

def test_admin_card_shows_delivery_only_when_present(botmod):
    with_delivery = botmod.format_admin_card(1, {"pickup": "הובלה", "delivery_address": "הרצל 12", "delivery_details": "קומה 3", "delivery_time": "14:00", "calc": {"total": 1000}})
    assert "הרצל 12" in with_delivery and "14:00" in with_delivery
    without_delivery = botmod.format_admin_card(1, {"pickup": "חדרה", "calc": {"total": 1000}})
    assert "הובלה:" not in without_delivery

def test_back_from_delivery_clears_delivery_fields(botmod):
    ctx = SimpleNamespace(user_data={"pickup": "הובלה", "delivery_address": "הרצל 12", "delivery_details": "קומה 3", "delivery_time": "14:00", "delivery_step": "time"})
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_time" not in ctx.user_data
    assert ctx.user_data["delivery_details"] == "קומה 3"
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_details" not in ctx.user_data
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_address" not in ctx.user_data
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PEOPLE
    assert "pickup" not in ctx.user_data
    assert "delivery_step" not in ctx.user_data


def _complete_delivery(botmod, ctx):
    upd, q = _cb("pick_delivery")
    assert asyncio.run(botmod.on_pickup_btn(upd, ctx)) == botmod.PICKUP
    assert asyncio.run(botmod.on_delivery_text(_msg("הרצל 12, תל אביב"), ctx)) == botmod.PICKUP
    assert asyncio.run(botmod.on_delivery_text(_msg("בניין ב, קומה 3"), ctx)) == botmod.PICKUP
    assert asyncio.run(botmod.on_delivery_text(_msg("14:00"), ctx)) == botmod.ADDONS_S

def test_delivery_time_rejects_invalid_formats(botmod):
    ctx = SimpleNamespace(user_data={})
    upd, q = _cb("pick_delivery")
    asyncio.run(botmod.on_pickup_btn(upd, ctx))
    asyncio.run(botmod.on_delivery_text(_msg("הרצל 12, תל אביב"), ctx))
    asyncio.run(botmod.on_delivery_text(_msg("בניין ב, קומה 3"), ctx))
    for bad in ("14", "abc", "25:00", "14:60", "1:00", "14:0"):
        state = asyncio.run(botmod.on_delivery_text(_msg(bad), ctx))
        assert state == botmod.PICKUP
        assert "delivery_time" not in ctx.user_data
        assert ctx.user_data["delivery_step"] == "time"
    state = asyncio.run(botmod.on_delivery_text(_msg("09:30"), ctx))
    assert state == botmod.ADDONS_S
    assert ctx.user_data["delivery_time"] == "09:30"

def test_back_steps_through_delivery_one_step_at_a_time(botmod):
    ctx = SimpleNamespace(user_data={})
    _complete_delivery(botmod, ctx)
    assert ctx.user_data["addons_selected"] == []
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_time" not in ctx.user_data
    assert "addons_selected" not in ctx.user_data
    assert ctx.user_data["delivery_step"] == "time"
    assert ctx.user_data["delivery_details"] == "בניין ב, קומה 3"
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_details" not in ctx.user_data
    assert ctx.user_data["delivery_step"] == "details"
    assert ctx.user_data["delivery_address"] == "הרצל 12, תל אביב"
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PICKUP
    assert "delivery_address" not in ctx.user_data
    assert ctx.user_data["delivery_step"] == "address"
    state = asyncio.run(botmod.on_booking_back(_msg("/back"), ctx))
    assert state == botmod.PEOPLE
    assert "pickup" not in ctx.user_data