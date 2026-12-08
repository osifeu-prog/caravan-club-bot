import asyncio, json
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from pricing import nightly_price

@pytest.fixture
def botmod(tmp_path, monkeypatch):
    import bot
    monkeypatch.setattr(bot, "DATA_DIR", str(tmp_path))
    return bot

def _run(botmod, caravan_id):
    upd = SimpleNamespace(message=SimpleNamespace(text="10.01-12.01", reply_text=AsyncMock()))
    ctx = SimpleNamespace(user_data={"caravan_id": caravan_id} if caravan_id else {})
    return asyncio.run(botmod.on_dates(upd, ctx)), ctx.user_data

def test_booking_uses_owner_prices(botmod, tmp_path):
    (tmp_path / "owners.json").write_text(json.dumps(
        {"77": {"name": "x", "price_mid": 900, "price_weekend": 1300, "approved": True}}), encoding="utf-8")
    state, ud = _run(botmod, "77")
    assert state == botmod.PEOPLE
    days = [date.fromisoformat(d) for d in ud["dates"]]
    assert ud["calc"]["base"] == sum(nightly_price(d, price_mid=900, price_weekend=1300) for d in days)

def test_booking_falls_back_to_default_prices(botmod):
    state, ud = _run(botmod, "")
    days = [date.fromisoformat(d) for d in ud["dates"]]
    assert ud["calc"]["base"] == sum(nightly_price(d) for d in days)

def test_booking_survives_bad_owner_price(botmod, tmp_path):
    (tmp_path / "owners.json").write_text(json.dumps(
        {"77": {"name": "x", "price_mid": "abc", "price_weekend": None}}), encoding="utf-8")
    state, ud = _run(botmod, "77")
    assert state == botmod.PEOPLE