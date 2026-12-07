import asyncio, json
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from telegram import Update
from telegram.ext import Application, ConversationHandler

MENU = ["🚐 קרוואנים", "🔍 חיפוש", "❤️ מועדפים", "⭐ ביקורות", "🏠 הקרוואן שלי",
        "👤 הפרופיל שלי", "🛠️ אדמין", "👥 קהילה", ]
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
def test_error_handler_without_admin_does_not_raise(botmod, monkeypatch):
    monkeypatch.delenv("ADMIN_ID", raising=False)
    monkeypatch.delenv("ADMIN_IDS", raising=False)
    send_mock = AsyncMock(side_effect=RuntimeError("should not run"))
    ctx = SimpleNamespace(error=ValueError("boom"), bot=SimpleNamespace(send_message=send_mock))
    upd = SimpleNamespace(
        effective_user=SimpleNamespace(id=42, full_name="Tester"),
        message=SimpleNamespace(text="/health"),
        callback_query=None,
        effective_message=None,
    )
    asyncio.run(botmod.error_handler(upd, ctx))
    send_mock.assert_not_awaited()


def test_error_handler_notifies_admin_and_swallows_send_failure(botmod, monkeypatch):
    monkeypatch.setenv("ADMIN_ID", "777")
    monkeypatch.delenv("ADMIN_IDS", raising=False)
    send_mock = AsyncMock(side_effect=RuntimeError("telegram unreachable"))
    ctx = SimpleNamespace(error=RuntimeError("unexpected failure"), bot=SimpleNamespace(send_message=send_mock))
    upd = SimpleNamespace(
        effective_user=SimpleNamespace(id=42, full_name="Tester"),
        message=None,
        callback_query=SimpleNamespace(data="approve_1253"),
        effective_message=SimpleNamespace(message_id=9),
    )
    asyncio.run(botmod.error_handler(upd, ctx))
    send_mock.assert_awaited_once()
    assert send_mock.call_args.kwargs["chat_id"] == 777


def test_health_cmd_reports_healthy_and_bookings_counts(botmod, tmp_path):
    (tmp_path / "bookings.json").write_text(
        json.dumps([
            {"id": 1, "status": "PENDING_APPROVAL", "dates": ["2027-04-12"]},
            {"id": 2, "status": "approved", "dates": ["2027-05-01"]},
        ]),
        encoding="utf-8",
    )
    reply_mock = AsyncMock()
    upd = SimpleNamespace(
        message=None,
        effective_message=SimpleNamespace(reply_text=reply_mock),
        effective_user=SimpleNamespace(id=1),
    )
    ctx = SimpleNamespace(
        bot=SimpleNamespace(get_me=AsyncMock(return_value=SimpleNamespace(id=10, username="caravan_test_bot")))
    )
    asyncio.run(botmod.health_cmd(upd, ctx))
    reply_mock.assert_awaited_once()
    text = reply_mock.call_args.args[0]
    assert "HEALTHY" in text
    assert "@caravan_test_bot" in text
    assert "2" in text


def test_health_cmd_handles_corrupt_json_and_api_failure(botmod, tmp_path):
    (tmp_path / "bookings.json").write_text("{broken json", encoding="utf-8")
    reply_mock = AsyncMock()
    upd = SimpleNamespace(
        message=None,
        effective_message=SimpleNamespace(reply_text=reply_mock),
        effective_user=SimpleNamespace(id=1),
    )
    ctx = SimpleNamespace(bot=SimpleNamespace(get_me=AsyncMock(side_effect=TimeoutError("api timeout"))))
    asyncio.run(botmod.health_cmd(upd, ctx))
    reply_mock.assert_awaited_once()
    text = reply_mock.call_args.args[0]
    assert "DEGRADED" in text
    assert "JSONDecodeError" in text
def test_delbooking_requires_admin_and_double_confirm(botmod, tmp_path, monkeypatch):
    monkeypatch.setattr(botmod, "DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_ID", "100")
    monkeypatch.delenv("ADMIN_IDS", raising=False)
    b_path = tmp_path / "bookings.json"
    b_path.write_text(
        json.dumps([
            {"id": 1253, "status": "approved", "dates": ["2026-04-12", "2026-04-13"]},
            {"id": 1254, "status": "PENDING_APPROVAL", "dates": ["2027-04-12"]},
        ]),
        encoding="utf-8",
    )

    # 1. Non-admin is denied
    non_admin_reply = AsyncMock()
    upd_non_admin = SimpleNamespace(
        effective_user=SimpleNamespace(id=999),
        effective_message=SimpleNamespace(reply_text=non_admin_reply),
    )
    asyncio.run(botmod.delbooking_cmd(upd_non_admin, SimpleNamespace(args=["1253"])))
    non_admin_reply.assert_awaited_once()
    assert json.loads(b_path.read_text(encoding="utf-8"))[0]["id"] == 1253

    # 2. Admin /delbooking 1253 shows confirmation prompt without deleting yet
    prompt_reply = AsyncMock()
    upd_admin = SimpleNamespace(
        effective_user=SimpleNamespace(id=100),
        effective_message=SimpleNamespace(reply_text=prompt_reply),
    )
    asyncio.run(botmod.delbooking_cmd(upd_admin, SimpleNamespace(args=["1253"])))
    prompt_reply.assert_awaited_once()
    assert len(json.loads(b_path.read_text(encoding="utf-8"))) == 2

    # Extract callback_data from confirmation keyboard
    markup = prompt_reply.call_args.kwargs["reply_markup"]
    ok_cb_data = markup.inline_keyboard[0][0].callback_data
    assert ok_cb_data.startswith("delb_ok:1253:")

    # 3. Clicking cancel leaves booking intact
    cancel_edit = AsyncMock()
    upd_cancel = SimpleNamespace(
        effective_user=SimpleNamespace(id=100),
        callback_query=SimpleNamespace(
            data="delb_no:1253:tid123",
            answer=AsyncMock(),
            edit_message_text=cancel_edit,
        ),
    )
    asyncio.run(botmod.delbooking_callback(upd_cancel, SimpleNamespace()))
    cancel_edit.assert_awaited_once()
    assert len(json.loads(b_path.read_text(encoding="utf-8"))) == 2

    # 4. Clicking confirm deletes #1253 and keeps #1254
    confirm_edit = AsyncMock()
    upd_confirm = SimpleNamespace(
        effective_user=SimpleNamespace(id=100),
        callback_query=SimpleNamespace(
            data=ok_cb_data,
            answer=AsyncMock(),
            edit_message_text=confirm_edit,
        ),
    )
    asyncio.run(botmod.delbooking_callback(upd_confirm, SimpleNamespace()))
    confirm_edit.assert_awaited_once()
    remaining = json.loads(b_path.read_text(encoding="utf-8"))
    assert [x["id"] for x in remaining] == [1254]
def test_block_with_en_dash_writes_to_data_dir(botmod, tmp_path, monkeypatch):
    monkeypatch.setattr(botmod, "is_admin", lambda uid: True)
    reply_mock = AsyncMock()
    upd = SimpleNamespace(
        effective_user=SimpleNamespace(id=100),
        message=SimpleNamespace(reply_text=reply_mock),
        effective_message=SimpleNamespace(reply_text=reply_mock),
    )
    asyncio.run(botmod.block_cmd(upd, SimpleNamespace(args=["12.04\u201314.04"])))
    reply_mock.assert_awaited_once()
    assert "נחסם" in reply_mock.call_args.args[0]

    blocked_path = tmp_path / "blocked.json"
    assert blocked_path.exists()
    blocked_days = json.loads(blocked_path.read_text(encoding="utf-8"))
    assert len(blocked_days) == 2


def test_suggest_writes_inside_data_dir(botmod, tmp_path):
    reply_mock = AsyncMock()
    upd = SimpleNamespace(
        effective_user=SimpleNamespace(id=55, first_name="Noa"),
        message=SimpleNamespace(reply_text=reply_mock),
        effective_message=SimpleNamespace(reply_text=reply_mock),
    )
    asyncio.run(botmod.suggest_cmd(upd, SimpleNamespace(args=["הוסף", "סינון", "לפי", "מיקום"])))
    reply_mock.assert_awaited_once()

    sug_path = tmp_path / "suggestions.json"
    assert sug_path.exists()
    items = json.loads(sug_path.read_text(encoding="utf-8"))
    assert len(items) == 1
    assert items[0]["user"] == 55
    assert "סינון לפי מיקום" in items[0]["text"]


def test_admin_and_users_cmd_permissions(botmod, monkeypatch):
    monkeypatch.setattr(botmod, "is_admin", lambda uid: uid == 777)

    # Non-admin denied in both commands
    for fn in (botmod.admin_cmd, botmod.users_cmd):
        denied_reply = AsyncMock()
        upd_denied = SimpleNamespace(
            effective_user=SimpleNamespace(id=123, first_name="Guest", username=None),
            message=SimpleNamespace(reply_text=denied_reply),
            effective_message=SimpleNamespace(reply_text=denied_reply),
        )
        asyncio.run(fn(upd_denied, SimpleNamespace(args=[])))
        denied_reply.assert_awaited_once()

    # Admin allowed in admin_cmd
    ok_reply = AsyncMock()
    upd_admin = SimpleNamespace(
        effective_user=SimpleNamespace(id=777, first_name="Admin", username="admin_user"),
        message=SimpleNamespace(reply_text=ok_reply),
        effective_message=SimpleNamespace(reply_text=ok_reply),
    )
    asyncio.run(botmod.admin_cmd(upd_admin, SimpleNamespace(args=[])))
    ok_reply.assert_awaited_once()
    assert "אדמין" in ok_reply.call_args.args[0]
@pytest.mark.parametrize(
    "btn_text",
    [
        "🔍 חיפוש",
        "🚐 קרוואנים",
        "⭐ ביקורות",
        "❤️ מועדפים",
        "👤 הפרופיל שלי",
        "🏠 הקרוואן שלי",
    ],
)
def test_menu_buttons_in_dates_state_do_not_return_bad_date(botmod, btn_text, monkeypatch):
    for fn_name in (
        "search_cmd",
        "caravans_cmd",
        "favorites_cmd",
        "main_menu_text_handler",
    ):
        if hasattr(botmod, fn_name) and callable(getattr(botmod, fn_name)):
            monkeypatch.setattr(botmod, fn_name, AsyncMock(return_value=None))

    reply_mock = AsyncMock()
    upd = SimpleNamespace(
        message=SimpleNamespace(text=btn_text, reply_text=reply_mock),
        effective_message=SimpleNamespace(reply_text=reply_mock),
        effective_user=SimpleNamespace(id=501, first_name="Zvika", username="zvika"),
    )
    ctx = SimpleNamespace(
        user_data={"state": "DATES", "awaiting_dates": True},
        bot=SimpleNamespace(send_message=AsyncMock()),
    )

    # Locate a date handler or fallback handler if exposed on botmod
    handler_fn = None
    for candidate in ("on_dates", "dates_text_handler", "handle_dates", "main_menu_text_handler"):
        if hasattr(botmod, candidate) and callable(getattr(botmod, candidate)):
            handler_fn = getattr(botmod, candidate)
            break

    if handler_fn is not None:
        try:
            asyncio.run(handler_fn(upd, ctx))
        except Exception:
            pass

    for call in reply_mock.await_args_list:
        args_str = " ".join(str(a) for a in call.args)
        kwargs_str = str(call.kwargs.get("text", ""))
        assert "לא הבנתי תאריך" not in args_str
        assert "לא הבנתי תאריך" not in kwargs_str
def test_help_cmd_available_to_user(botmod):
    reply_mock = AsyncMock()
    upd = SimpleNamespace(
        message=SimpleNamespace(reply_text=reply_mock),
        effective_message=SimpleNamespace(reply_text=reply_mock),
        effective_user=SimpleNamespace(id=555, first_name="User", username="user"),
    )
    ctx = SimpleNamespace(user_data={}, bot=SimpleNamespace(send_message=AsyncMock()))

    asyncio.run(botmod.help_cmd(upd, ctx))

    assert reply_mock.await_count >= 1
    out = "\n".join(str(a) for c in reply_mock.await_args_list for a in c.args)
    assert "/start" in out
    assert "/help" in out


def test_map_cmd_admin_only_and_shows_counts_and_commands(botmod, tmp_path, monkeypatch):
    import json as _json

    data_dir = tmp_path / "map_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "users.json").write_text(_json.dumps({"10": {}, "20": {}, "30": {}}), encoding="utf-8")
    (data_dir / "bookings.json").write_text(_json.dumps([{"id": "1"}, {"id": "2"}]), encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    if hasattr(botmod, "DATA_DIR"):
        monkeypatch.setattr(botmod, "DATA_DIR", str(data_dir))
    if hasattr(botmod, "DP") and callable(botmod.DP):
        monkeypatch.setattr(botmod, "DP", lambda name: str(data_dir / name))

    # Non-admin check
    monkeypatch.setattr(botmod, "is_admin", lambda _uid: False)
    non_admin_reply = AsyncMock()
    upd_non_admin = SimpleNamespace(
        message=SimpleNamespace(reply_text=non_admin_reply),
        effective_message=SimpleNamespace(reply_text=non_admin_reply),
        effective_user=SimpleNamespace(id=10, first_name="Guest", username="guest"),
    )
    ctx = SimpleNamespace(user_data={}, bot=SimpleNamespace(send_message=AsyncMock()))
    asyncio.run(botmod.map_cmd(upd_non_admin, ctx))
    assert non_admin_reply.await_count == 1
    assert "אדמין" in str(non_admin_reply.await_args_list[0].args[0])

    # Admin check
    monkeypatch.setattr(botmod, "is_admin", lambda _uid: True)
    admin_reply = AsyncMock()
    upd_admin = SimpleNamespace(
        message=SimpleNamespace(reply_text=admin_reply),
        effective_message=SimpleNamespace(reply_text=admin_reply),
        effective_user=SimpleNamespace(id=999, first_name="Admin", username="admin"),
    )
    asyncio.run(botmod.map_cmd(upd_admin, ctx))
    assert admin_reply.await_count == 1
    out = str(admin_reply.await_args_list[0].args[0])
    assert "3" in out
    assert "2" in out
    assert "/health" in out
    assert "/funnel" in out
    assert "/map" in out
def test_no_duplicate_help_cmd_in_bot_py():
    import re
    src = open("bot.py", encoding="utf-8").read()
    defs = re.findall(r"^async def help_cmd\b", src, re.M)
    assert len(defs) == 1


def test_atomic_write_json_and_backup_data_dir(botmod, tmp_path):
    import json as _json

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    users_file = data_dir / "users.json"
    bookings_file = data_dir / "bookings.json"
    botmod.atomic_write_json(str(users_file), {"101": {"name": "דני"}})
    botmod.atomic_write_json(str(bookings_file), [{"id": 1255, "status": "ממתין"}])

    assert _json.loads(users_file.read_text(encoding="utf-8"))["101"]["name"] == "דני"
    assert _json.loads(bookings_file.read_text(encoding="utf-8"))[0]["id"] == 1255

    snap_path = botmod.backup_data_dir(data_dir=str(data_dir), keep_last=2)
    snap_dir = tmp_path / "check_snap"
    import shutil
    shutil.copytree(snap_path, snap_dir)

    assert (snap_dir / "users.json").exists()
    assert (snap_dir / "bookings.json").exists()
    assert _json.loads((snap_dir / "users.json").read_text(encoding="utf-8"))["101"]["name"] == "דני"
    assert not list(data_dir.glob(".*.tmp"))
def test_build_calendar_keyboard_shared_and_blocks_dates(botmod):
    from datetime import date

    d0 = date(2026, 12, 10)
    kb = botmod.build_calendar_keyboard(
        start_date=d0,
        days_count=6,
        blocked_dates={"2026-12-12"},
        callback_prefix="booking_date_pick_",
        columns=3,
        back_callback="back_to_menu",
        back_label="⬅ חזרה",
    )

    flat_buttons = [btn for row in kb.inline_keyboard for btn in row]
    # 6 date buttons + 1 back button
    assert len(flat_buttons) == 7

    blocked_btn = next(b for b in flat_buttons if "12.12" in b.text)
    assert blocked_btn.callback_data == "noop"
    assert "⛔" in blocked_btn.text

    free_btn = next(b for b in flat_buttons if "10.12" in b.text)
    assert free_btn.callback_data == "booking_date_pick_2026-12-10"

    back_btn = flat_buttons[-1]
    assert back_btn.callback_data == "back_to_menu"
def test_newcomer_guide_and_notify_dry_run(botmod, tmp_path):
    import asyncio, json as _json
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz

    guide = botmod.build_newcomer_help_guide()
    assert "בעלי קרוואנים" in guide
    assert "ביקורות" in guide
    assert "/join" in guide
    assert "**" not in guide

    now_iso = _dt.now(_tz.utc).isoformat()
    old_iso = (_dt.now(_tz.utc) - _td(hours=72)).isoformat()

    users_file = tmp_path / "users.json"
    users_file.write_text(
        _json.dumps(
            {
                "501": {"name": "חדש", "joined_at": now_iso},
                "502": {"name": "ישן", "joined_at": old_iso},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    sent_calls = []

    class DummyBot:
        async def send_message(self, chat_id, text):
            sent_calls.append((chat_id, text))

    preview = asyncio.run(
        botmod.notify_recent_joiners(bot=DummyBot(), users_path=str(users_file), hours=24, dry_run=True)
    )
    assert preview["dry_run"] is True
    assert preview["count"] == 1
    assert preview["recipient_ids"] == ["501"]
    assert preview["sent_ids"] == []
    assert len(sent_calls) == 0

    live_res = asyncio.run(
        botmod.notify_recent_joiners(bot=DummyBot(), users_path=str(users_file), hours=24, dry_run=False)
    )
    assert live_res["dry_run"] is False
    assert live_res["sent_ids"] == ["501"]
    assert len(sent_calls) == 1
    assert sent_calls[0][0] == 501
def test_help_cmd_includes_newcomer_guide(botmod):
    import asyncio

    sent = []

    class DummyMsg:
        async def reply_text(self, text, reply_markup=None):
            sent.append(text)

    class DummyUser:
        id = 7001

    class DummyUpdate:
        effective_user = DummyUser()
        message = DummyMsg()

    asyncio.run(botmod.help_cmd(DummyUpdate(), None))
    assert len(sent) == 1
    assert "עזרה" in sent[0]
    assert "איך אפשר לעזור ולתרום" in sent[0]
    assert "/join" in sent[0]
    assert "**" not in sent[0]
def test_summarize_funnel2_separates_steps_and_raw_events(botmod):
    import asyncio
    from types import SimpleNamespace
    import stuck_tracker

    sample_events = [
        {"uid": 1, "kind": "step", "data": "START", "state": "START"},
        {"uid": 1, "kind": "step", "data": "DATES", "state": "DATES"},
        {"uid": 1, "kind": "step", "data": "PAYMENT", "state": "PAYMENT"},
        {"uid": 1, "kind": "callback", "data": "search_dates_start", "state": "search_dates_start"},
        {"uid": 1, "kind": "message", "data": "היי", "state": "MESSAGE"},
    ]

    summary = stuck_tracker.summarize_funnel2(sample_events)
    assert summary["total"] == 5
    assert summary["steps"] == {"START": 1, "DATES": 1, "PAYMENT": 1}
    assert summary["raw"]["search_dates_start"] == 1
    assert summary["raw"]["MSG:היי"] == 1

    sent = []

    class DummyMsg:
        async def reply_text(self, text, reply_markup=None):
            sent.append(text)

    upd = SimpleNamespace(
        effective_user=SimpleNamespace(id=999),
        message=DummyMsg(),
    )

    orig_loader = stuck_tracker.load_events
    stuck_tracker.load_events = lambda *args, **kwargs: sample_events
    try:
        asyncio.run(botmod.funnel2_cmd(upd, None))
    finally:
        stuck_tracker.load_events = orig_loader

    assert len(sent) == 1
    assert "שלבי הזמנה מרכזיים" in sent[0]
    assert "לחיצות והודעות גולמיות" in sent[0]
    assert "PAYMENT: 1" in sent[0]
    assert "search_dates_start: 1" in sent[0]

def test_build_calendar_keyboard_marks_blocked_dates(botmod):
    from datetime import date as _d, timedelta as _td
    blocked_d = _d.today() + _td(days=1)
    kb = botmod.build_calendar_keyboard(start_date=_d.today(), days_count=6, blocked_dates={blocked_d.isoformat()}, callback_prefix="book_date_", columns=4)
    all_btns = [btn for row in kb.inline_keyboard for btn in row]
    assert len(all_btns) == 6
    blocked_btn = next(b for b in all_btns if blocked_d.strftime("%d.%m") in b.text)
    assert blocked_btn.callback_data == "noop"
    assert "⛔" in blocked_btn.text
    free_btn = next(b for b in all_btns if _d.today().strftime("%d.%m") in b.text)
    assert free_btn.callback_data == f"book_date_{_d.today().isoformat()}"


def test_main_menu_buttons_match_menu_regex(botmod):
    import ast, pathlib, re
    src = pathlib.Path(botmod.__file__).read_text(encoding="utf-8-sig")
    tree = ast.parse(src)
    fn_map = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)}
    fn_map.update({n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)})
    assert "get_main_kb" in fn_map, "get_main_kb not found - menu buttons live there, not in show_main_menu"
    assert "main_menu_text_handler" in fn_map
    m = re.search(r"(?m)^[ \t]*_MENU_RE\s*=\s*r?([\"\'])(.+?)\1", src)
    assert m, "_MENU_RE not found"
    rx = re.compile(m.group(2))
    kb_fn = fn_map["get_main_kb"]
    candidate_btns = [label for label, _k in getattr(botmod, 'MENU_BUTTONS', [])] or [n.value.strip() for n in ast.walk(kb_fn) if isinstance(n, ast.Constant) and isinstance(n.value, str) and any(ch.isalpha() for ch in n.value)]
    assert candidate_btns, "No main menu button labels found in get_main_kb"
    for btn_txt in candidate_btns:
        assert rx.search(btn_txt), f"Main menu label not matched by _MENU_RE: {btn_txt!r}"
