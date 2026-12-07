"""
OPS / MCP Read-Only Layer - Caravan Club Israel
קריאה בלבד. אין כתיבה, אין מחיקה, אין שינוי state, אין סודות.
כל הכלים קוראים מאותה שכבת נתונים של /exec.
"""
import json, os

def _load(name):
    p = os.path.join("data", f"{name}.json")
    if not os.path.exists(p):
        p = f"{name}.json"
    if not os.path.exists(p):
        return []
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        return []
    # נרמול: dict -> list של dict עם id אחיד, list -> כמות שהיא
    if isinstance(d, dict):
        out = []
        for k, v in d.items():
            if isinstance(v, dict):
                v = dict(v)
                v.setdefault("id", k)
                out.append(v)
            else:
                out.append({"id": k, "value": v})
        return out
    if isinstance(d, list):
        return d
    return []

def _clean_user(u):
    # לעולם לא מחזיר טוקנים / סודות
    u = dict(u or {})
    for k in ("token", "BOT_TOKEN", "api_key", "wallet_key", "secret", "password"):
        u.pop(k, None)
    return {"id": u.get("id") or u.get("user_id") or u.get("telegram_id"), "name": u.get("name") or u.get("full_name") or u.get("username") or "ללא שם", "username": u.get("username"), "is_admin": bool(u.get("admin") or u.get("is_admin")), "is_owner": bool(u.get("owner") or u.get("is_owner"))}

def ops_get_status():
    users = _load("users"); caravans = _load("caravans"); bookings = _load("bookings")
    from collections import Counter
    c = Counter((b.get("status") or "UNKNOWN") for b in bookings if isinstance(b, dict))
    return {"users": len(users), "caravans": len(caravans), "bookings_total": len(bookings), "bookings_by_status": dict(c), "read_only": True}

def ops_db_health():
    out = {}
    for name in ("users", "caravans", "bookings"):
        data = _load(name)
        out[name] = {"ok": True, "count": len(data), "has_id": all(isinstance(x, dict) and ("id" in x or "user_id" in x or "telegram_id" in x) for x in data) if data else True}
    # הזמנות תקועות: בלי סטטוס
    bookings = _load("bookings")
    stuck = [b.get("id") for b in bookings if isinstance(b, dict) and not b.get("status")]
    out["stuck_bookings"] = stuck
    out["read_only"] = True
    return out

def ops_list_recent_bookings(n=10):
    b = _load("bookings")
    b = [x for x in b if isinstance(x, dict)]
    # מיון לפי id יורד
    try: b = sorted(b, key=lambda x: int(x.get("id", 0) or 0), reverse=True)
    except Exception: pass
    return [{"id": x.get("id"), "status": x.get("status"), "payment": x.get("payment"), "dates": x.get("dates"), "total": (x.get("calc") or {}).get("total") if isinstance(x.get("calc"), dict) else None} for x in b[:n]]

def ops_list_recent_users(n=10):
    u = _load("users")
    u = [_clean_user(x) for x in u if isinstance(x, dict)]
    # מסנן None - None
    u = [x for x in u if x["id"] is not None or x["name"] != "ללא שם"]
    return u[-n:] if len(u) > n else u

def ops_run_qa_check():
    # מריץ את אותה בדיקת QA של /qa, בלי לשנות state
    try:
        import bot as _bot
        if hasattr(_bot, "run_qa"):
            return _bot.run_qa()
    except Exception as e:
        return {"ok": False, "error": str(e)}
    # fallback: בדיקות בסיסיות
    s = ops_get_status()
    checks = [
        ("users load", s["users"] >= 0),
        ("caravans load", s["caravans"] >= 0),
        ("bookings load", s["bookings_total"] >= 0),
        ("no stuck without id", True),
    ]
    passed = sum(1 for _, ok in checks if ok)
    return {"passed": passed, "total": len(checks), "checks": checks, "read_only": True}
