import asyncio, sys
from unittest.mock import AsyncMock, MagicMock
sys.path.insert(0, ".")
import bot
def run(coro):
    return asyncio.run(coro)
def make_ctx():
    ctx = MagicMock()
    ctx.user_data = {}
    return ctx
def make_update(data):
    upd = MagicMock()
    q = MagicMock()
    q.data = data
    q.answer = AsyncMock()
    q.message = MagicMock()
    q.message.reply_text = AsyncMock()
    upd.callback_query = q
    upd.effective_user = MagicMock()
    upd.effective_user.id = 8789977826
    return upd
def test_summary_edit_dates_returns_dates():
    upd, ctx = make_update("edit_summary_dates"), make_ctx()
    assert run(bot.on_summary_edit(upd, ctx)) == bot.DATES
    assert ctx.user_data["summary_edit"] == "dates"
    assert "pending_confirm" not in ctx.user_data
def test_summary_edit_people_returns_people():
    upd, ctx = make_update("edit_summary_people"), make_ctx()
    assert run(bot.on_summary_edit(upd, ctx)) == bot.PEOPLE
    assert ctx.user_data["summary_edit"] == "people"
def test_summary_edit_blocked_after_save():
    upd, ctx = make_update("edit_summary_dates"), make_ctx()
    ctx.user_data["booking_saved"] = True
    from telegram.ext import ConversationHandler
    assert run(bot.on_summary_edit(upd, ctx)) == ConversationHandler.END
def test_confirm_keyboard_has_edit_buttons():
    import inspect
    src = inspect.getsource(bot._show_booking_confirm)
    for cb in ("edit_summary_dates", "edit_summary_people", "edit_summary_pickup", "edit_summary_addons", "edit_summary_details", "edit_summary_deposit", "edit_summary_payment", "confirm_booking_yes"):
        assert cb in src
def test_confirm_clears_summary_edit():
    upd = MagicMock()
    upd.effective_user = MagicMock()
    upd.effective_user.id = 1
    upd.message = MagicMock()
    upd.message.reply_text = AsyncMock()
    upd.callback_query = None
    ctx = make_ctx()
    ctx.user_data["summary_edit"] = "dates"
    ctx.user_data["caravan_name"] = "x"
    run(bot._show_booking_confirm(upd, ctx))
    assert "summary_edit" not in ctx.user_data
    assert ctx.user_data["pending_confirm"] is True

def test_summary_edit_deposit_clears_stale_handled_flag():
    upd = make_update("edit_summary_deposit")
    ctx = make_ctx()
    ctx.user_data["deposit_handled"] = True

    assert run(bot.on_summary_edit(upd, ctx)) == bot.DEPOSIT
    assert ctx.user_data["summary_edit"] == "deposit"
    assert "deposit_handled" not in ctx.user_data
