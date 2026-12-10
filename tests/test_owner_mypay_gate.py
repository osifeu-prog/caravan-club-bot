import asyncio, json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

@pytest.fixture
def botmod(tmp_path, monkeypatch):
    import bot
    monkeypatch.setattr(bot, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(bot, "is_admin", lambda uid: uid == 1)
    monkeypatch.setattr(bot, "_owner_admin_ids", lambda: [1])
    return bot

def _owners(tmp_path, pay):
    (tmp_path / "owners.json").write_text(json.dumps(
        {"777": {"name": "TestVan", "status": "pending_approval", "approved": False, "pay": pay, "photos": []}}), encoding="utf-8")

def _saved(tmp_path):
    return json.loads((tmp_path / "owners.json").read_text(encoding="utf-8"))["777"]

def _call(botmod, data, actor=1):
    q = SimpleNamespace(data=data, answer=AsyncMock(), from_user=SimpleNamespace(id=actor),
                        edit_message_text=AsyncMock(), message=SimpleNamespace(text="Owner card", reply_text=AsyncMock()))
    upd = SimpleNamespace(callback_query=q, effective_user=SimpleNamespace(id=actor))
    ctx = SimpleNamespace(bot=SimpleNamespace(send_message=AsyncMock()), user_data={})
    asyncio.run(botmod.owner_review_cb(upd, ctx))
    return q, ctx

def test_approve_blocked_no_pay(botmod, tmp_path):
    _owners(tmp_path, {})
    q, ctx = _call(botmod, "owner_approve_777")
    assert _saved(tmp_path)["approved"] is False
    assert _saved(tmp_path)["status"] == "pending_approval"
    assert "לא אושר" in q.edit_message_text.call_args.args[0]
    ctx.bot.send_message.assert_awaited_once()

def test_approve_blocked_placeholder_pay(botmod, tmp_path):
    _owners(tmp_path, {"bit": "לעדכן ב-/mypay"})
    q, ctx = _call(botmod, "owner_approve_777")
    assert _saved(tmp_path)["approved"] is False

def test_approve_allowed_real_pay(botmod, tmp_path):
    _owners(tmp_path, {"bit": "0500000000"})
    q, ctx = _call(botmod, "owner_approve_777")
    assert _saved(tmp_path)["approved"] is True
    assert _saved(tmp_path)["status"] == "approved"
    ctx.bot.send_message.assert_awaited_once()

def test_reject_still_works_without_pay(botmod, tmp_path):
    _owners(tmp_path, {})
    q, ctx = _call(botmod, "owner_reject_777")
    assert _saved(tmp_path)["status"] == "rejected"