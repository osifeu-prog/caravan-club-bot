import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


@pytest.fixture
def botmod(tmp_path, monkeypatch):
    import bot

    monkeypatch.setattr(bot, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(bot, "is_admin", lambda uid: True)
    return bot


def _setup(tmp_path):
    path = tmp_path / "bookings.json"
    path.write_text(
        json.dumps([
            {
                "id": 1301,
                "customer_id": 42,
                "dates": ["2030-01-10", "2030-01-11"],
                "status": "PENDING_APPROVAL",
            }
        ]),
        encoding="utf-8",
    )
    return path


def _command(botmod, command, args, actor=1):
    reply = AsyncMock()
    send_message = AsyncMock()

    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=actor),
        message=SimpleNamespace(reply_text=reply),
    )
    context = SimpleNamespace(
        args=args,
        bot=SimpleNamespace(send_message=send_message),
        user_data={},
    )

    asyncio.run(command(update, context))
    return reply, send_message


def test_approve_command_updates_booking_and_notifies_customer(botmod, tmp_path):
    path = _setup(tmp_path)

    reply, send = _command(botmod, botmod.approve_cmd, ["1301"])

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "approved"
    send.assert_awaited_once()
    assert send.call_args.args[0] == 42
    reply.assert_awaited()


def test_reject_command_updates_booking_and_notifies_customer(botmod, tmp_path):
    path = _setup(tmp_path)

    reply, send = _command(botmod, botmod.reject_cmd, ["1301"])

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "rejected"
    send.assert_awaited_once()
    assert send.call_args.args[0] == 42
    reply.assert_awaited()


def test_booking_commands_deny_non_admin(botmod, tmp_path, monkeypatch):
    path = _setup(tmp_path)
    monkeypatch.setattr(botmod, "is_admin", lambda uid: False)

    for command in (botmod.approve_cmd, botmod.reject_cmd):
        reply, send = _command(botmod, command, ["1301"], actor=999)
        reply.assert_awaited_once()
        send.assert_not_awaited()

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "PENDING_APPROVAL"


@pytest.mark.parametrize("args", [[], ["abc"], ["1301", "extra"], ["0"]])
def test_approve_command_rejects_invalid_arguments(botmod, tmp_path, args):
    path = _setup(tmp_path)

    reply, send = _command(botmod, botmod.approve_cmd, args)

    reply.assert_awaited_once()
    send.assert_not_awaited()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "PENDING_APPROVAL"


def test_approve_command_persistence_failure_does_not_notify_customer(
    botmod, tmp_path, monkeypatch
):
    path = _setup(tmp_path)

    def fail_write(*args, **kwargs):
        raise OSError("simulated disk failure")

    monkeypatch.setattr(botmod, "atomic_write_json", fail_write)

    reply, send = _command(botmod, botmod.approve_cmd, ["1301"])

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "PENDING_APPROVAL"
    send.assert_not_awaited()
    reply.assert_awaited_once()