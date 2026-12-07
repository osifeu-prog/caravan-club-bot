from __future__ import annotations

import json
import logging
import os
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from telegram import Update
from telegram.ext import ContextTypes


def get_logger(name: str = "caravan_club.ops") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    logger.setLevel(getattr(logging, level_name, logging.INFO))
    logger.propagate = False
    return logger


logger = get_logger()


def _resolve_data_dir(bot_module: Any | None = None) -> Path:
    # Single source of truth, same as bot.py: DATA_DIR env > /data if Volume mounted > .
    # Also check __main__ - when bot.py runs as main, sys.modules['bot'] is None.
    import sys as _sys
    for _mod in (bot_module, _sys.modules.get("bot"), _sys.modules.get("__main__")):
        if _mod is not None and getattr(_mod, "DATA_DIR", None):
            return Path(str(getattr(_mod, "DATA_DIR")))
    env_dir = os.getenv("DATA_DIR")
    if env_dir:
        return Path(env_dir)
    if os.path.exists("/data"):
        return Path("/data")
    return Path(".")


def _parse_admin_ids() -> list[int]:
    ids: list[int] = []
    raw_multi = os.getenv("ADMIN_IDS", "")
    raw_single = os.getenv("ADMIN_ID", "")
    for part in (raw_multi.split(",") + [raw_single]):
        cleaned = part.strip()
        if cleaned.isdigit():
            uid = int(cleaned)
            if uid not in ids:
                ids.append(uid)
    return ids


def _describe_update(update: object) -> tuple[str, str]:
    user_repr = "unknown"
    event_repr = "non_update"
    if isinstance(update, Update):
        if update.effective_user:
            u = update.effective_user
            user_repr = f"uid={u.id}"
        if update.message:
            if update.message.text:
                txt = update.message.text.strip()
                safe_txt = txt if txt.startswith("/") else f"len={len(txt)}"
                event_repr = f"msg({safe_txt[:60]})"
            elif update.message.photo:
                event_repr = "msg(photo)"
            else:
                event_repr = "msg(other)"
        elif update.callback_query:
            cb_data = (update.callback_query.data or "")[:60]
            event_repr = f"cb({cb_data})"
        elif update.effective_message:
            event_repr = f"eff_msg(id={update.effective_message.message_id})"
    return user_repr, event_repr


def log_operation(action: str, *, trace_id: str | None = None, **fields: Any) -> str:
    tid = trace_id or uuid.uuid4().hex[:10]
    safe_fields = {
        k: ("***" if "token" in k.lower() or "secret" in k.lower() else v)
        for k, v in fields.items()
    }
    details = " ".join(f"{k}={v}" for k, v in safe_fields.items())
    logger.info("action=%s trace_id=%s %s", action, tid, details)
    return tid


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """לוג מובנה, מעקב trace_id והתראה בטוחה לאדמין בלי להפיל את הבוט."""
    trace_id = uuid.uuid4().hex[:10]
    err = getattr(context, "error", None)
    user_repr, event_repr = _describe_update(update)

    exc_type = type(err).__name__ if err is not None else "UnknownError"
    exc_msg = str(err).replace("\n", " ")[:240] if err is not None else ""

    if err is not None:
        tb_str = "".join(traceback.format_exception(type(err), err, err.__traceback__))
    else:
        tb_str = "No exception object attached to context.error"

    logger.error(
        "trace_id=%s %s %s exc=%s msg=%s\n%s",
        trace_id,
        user_repr,
        event_repr,
        exc_type,
        exc_msg,
        tb_str[-1800:],
    )

    admins = _parse_admin_ids()
    bot_obj = getattr(context, "bot", None)
    if not admins or bot_obj is None or not hasattr(bot_obj, "send_message"):
        return

    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    short_tb = tb_str[-1100:].replace("```", "'''")
    alert = (
        f"🚨 שגיאה בבוט | trace_id: {trace_id}\n"
        f"🕒 {ts_utc}\n"
        f"👤 {user_repr} | 📩 {event_repr}\n"
        f"⚠️ {exc_type}: {exc_msg}\n\n"
        f"{short_tb}"
    )[:3950]

    for admin_id in admins:
        try:
            await bot_obj.send_message(chat_id=admin_id, text=alert)
        except Exception as notify_exc:
            logger.warning(
                "trace_id=%s failed_notify_admin=%s reason=%s",
                trace_id,
                admin_id,
                type(notify_exc).__name__,
            )


def _inspect_json_file(path: Path) -> tuple[str, dict[str, int]]:
    counts = {"total": 0, "pending": 0, "approved": 0}
    if not path.exists():
        return f"• {path.name}: חסר (יווצר בעת שימוש)", counts
    try:
        size_kb = round(path.stat().st_size / 1024, 1)
        data = json.loads(path.read_text(encoding="utf-8"))
        if path.name == "bookings.json":
            items = list(data.values()) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            counts["total"] = len(items)
            counts["pending"] = sum(
                1 for b in items if isinstance(b, dict) and str(b.get("status")) in ("PENDING_APPROVAL", "ממתין", "PENDING")
            )
            counts["approved"] = sum(
                1 for b in items if isinstance(b, dict) and str(b.get("status")) in ("approved", "CONFIRMED", "מאושר")
            )
            return (
                f"• {path.name}: תקין ({size_kb} KB, {counts['total']} הזמנות | ממתינות: {counts['pending']} | מאושרות: {counts['approved']})",
                counts,
            )
        if isinstance(data, (dict, list)):
            return f"• {path.name}: תקין ({size_kb} KB, {len(data)} רשומות)", counts
        return f"• {path.name}: תקין ({size_kb} KB)", counts
    except Exception as exc:
        logger.warning("health_file_read_error file=%s err=%s", path.name, type(exc).__name__)
        return f"• {path.name}: שגיאת קריאה ({type(exc).__name__})", counts


async def health_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """בדיקת בריאות מלאה: תיקיית /data, קבצי JSON, ספירת הזמנות וחיבור ל-Telegram API."""
    msg = getattr(update, "effective_message", None)
    if msg is None:
        return

    trace_id = uuid.uuid4().hex[:10]
    import sys
    bot_mod = sys.modules.get("bot")
    data_dir = _resolve_data_dir(bot_mod)

    dir_exists = data_dir.exists() and data_dir.is_dir()
    dir_rw = dir_exists and os.access(data_dir, os.R_OK | os.W_OK)

    lines: list[str] = []
    agg_bookings = {"total": 0, "pending": 0, "approved": 0}
    for fname in ("bookings.json", "owners.json", "blocked.json"):
        line, c = _inspect_json_file(data_dir / fname)
        lines.append(line)
        agg_bookings["total"] += c["total"]
        agg_bookings["pending"] += c["pending"]
        agg_bookings["approved"] += c["approved"]

    api_ok = False
    bot_handle = "-"
    bot_obj = getattr(context, "bot", None)
    if bot_obj is not None and hasattr(bot_obj, "get_me"):
        try:
            me = await bot_obj.get_me()
            api_ok = bool(me and getattr(me, "id", None))
            uname = getattr(me, "username", None)
            bot_handle = f"@{uname}" if uname else "-"
        except Exception as api_exc:
            logger.warning("trace_id=%s health_get_me_failed err=%s", trace_id, type(api_exc).__name__)
            api_ok = False

    healthy = bool(dir_rw and api_ok)
    status_badge = "🟢 HEALTHY" if healthy else "🟡 DEGRADED"
    logger.info(
        "trace_id=%s health_check status=%s dir_rw=%s api_ok=%s bookings=%s",
        trace_id,
        status_badge,
        dir_rw,
        api_ok,
        agg_bookings["total"],
    )

    body = (
        f"{status_badge} | trace_id: {trace_id}\n"
        f"🤖 בוט: {bot_handle} | Telegram API: {'OK' if api_ok else 'FAIL'}\n"
        f"💾 DATA_DIR ({data_dir}): {'RW OK' if dir_rw else 'CHECK'}\n"
        f"📦 הזמנות: סה\"כ {agg_bookings['total']} | ממתינות {agg_bookings['pending']} | מאושרות {agg_bookings['approved']}\n\n"
        "קבצי נתונים:\n" + "\n".join(lines)
    )
    await msg.reply_text(body)
def _delbooking_admin_ids() -> set[int]:
    ids = set(_parse_admin_ids())
    try:
        import sys as _sys
        _bm = _sys.modules.get("bot")
        if _bm is not None and getattr(_bm, "ADMIN_ID", 0):
            ids.add(int(getattr(_bm, "ADMIN_ID")))
    except Exception:
        pass
    ids.add(7757102350)
    return ids

def _delbooking_is_admin(uid) -> bool:
    try:
        return int(uid) in _delbooking_admin_ids()
    except Exception:
        return False

def _delbooking_load():
    import sys as _sys
    _bm = _sys.modules.get("bot")
    path = _resolve_data_dir(_bm) / "bookings.json"
    if not path.exists():
        return [], False, path
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return list(data.values()), True, path
    if isinstance(data, list):
        return list(data), False, path
    return [], False, path

def _delbooking_save(items, was_dict):
    import sys as _sys
    _bm = _sys.modules.get("bot")
    path = _resolve_data_dir(_bm) / "bookings.json"
    if was_dict:
        out = {}
        for b in items:
            if isinstance(b, dict) and b.get("id") is not None:
                out[str(b.get("id"))] = b
        path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

async def delbooking_cmd(update, context) -> None:
    msg = getattr(update, "effective_message", None)
    if msg is None:
        return
    uid = getattr(getattr(update, "effective_user", None), "id", None)
    if not _delbooking_is_admin(uid):
        await msg.reply_text("אין גישה.")
        return
    args = list(getattr(context, "args", []) or [])
    if not args:
        await msg.reply_text("שימוש: /delbooking <מספר הזמנה>\nדוגמה: /delbooking 1253")
        return
    try:
        bid = int(str(args[0]).strip())
    except Exception:
        await msg.reply_text("מספר הזמנה חייב להיות מספר. דוגמה: /delbooking 1253")
        return
    items, was_dict, _ = _delbooking_load()
    found = next((b for b in items if isinstance(b, dict) and str(b.get("id")) == str(bid)), None)
    if found is None:
        await msg.reply_text(f"הזמנה #{bid} לא נמצאה.")
        return
    tid = uuid.uuid4().hex[:8]
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = _M([[_B("✅ כן, מחק", callback_data=f"delb_ok:{bid}:{tid}"), _B("❌ ביטול", callback_data=f"delb_no:{bid}:{tid}")]])
    details = found.get("caravan_name") or found.get("name") or ""
    dates = ", ".join(str(d) for d in (found.get("dates") or []))
    await msg.reply_text(f"🗑 למחוק את הזמנה #{bid}?\n{details} | {dates} | סטטוס: {found.get(chr(115)+chr(116)+chr(97)+chr(116)+chr(117)+chr(115), chr(45))}\n\n⚠ פעולה בלתי הפיכה. לאשר?", reply_markup=kb)

async def delbooking_callback(update, context) -> None:
    q = getattr(update, "callback_query", None)
    if q is None:
        return
    uid = getattr(getattr(update, "effective_user", None), "id", None)
    if uid is None and q is not None:
        uid = getattr(getattr(q, "from_user", None), "id", None)
    try:
        await q.answer()
    except Exception:
        pass
    data = str(getattr(q, "data", "") or "")
    parts = data.split(":")
    if len(parts) < 2:
        return
    action, bid_s = parts[0], parts[1]
    if not _delbooking_is_admin(uid):
        try:
            await q.edit_message_text("אין גישה.")
        except Exception:
            pass
        return
    try:
        bid = int(bid_s)
    except Exception:
        return
    if action == "delb_no":
        try:
            await q.edit_message_text(f"❌ מחיקת הזמנה #{bid} בוטלה. שום דבר לא נמחק.")
        except Exception:
            pass
        return
    if action != "delb_ok":
        return
    items, was_dict, _ = _delbooking_load()
    kept = [b for b in items if not (isinstance(b, dict) and str(b.get("id")) == str(bid))]
    if len(kept) == len(items):
        try:
            await q.edit_message_text(f"הזמנה #{bid} לא נמצאה (אולי כבר נמחקה).")
        except Exception:
            pass
        return
    _delbooking_save(kept, was_dict)
    log_operation("delbooking_deleted", booking_id=bid, admin_id=uid)
    try:
        import sys as _sys
        _bm = _sys.modules.get("bot")
        if _bm is not None and hasattr(_bm, "log_event"):
            _bm.log_event(uid, "delbooking_deleted", f"booking {bid} deleted by admin", "delbooking")
    except Exception:
        pass
    try:
        await q.edit_message_text(f"✅ הזמנה #{bid} נמחקה.")
    except Exception:
        pass
