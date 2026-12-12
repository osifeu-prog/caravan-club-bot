"""Minimal CRM over users.json + bookings.json. Admins only, private chat only."""
import csv
import io
import json

FIELDS = ["id", "name", "username", "phone", "role", "visits", "last_seen", "bookings", "status", "note"]


def rows(users, bookings):
    if isinstance(bookings, dict):
        bookings = list(bookings.values())
    out = []
    for uid, u in users.items():
        mine = [b for b in bookings if str(b.get("customer_id") or b.get("user_id")) == str(uid)]
        last = mine[-1] if mine else {}
        r = {k: u.get(k) or "" for k in FIELDS}
        r.update(id=str(uid), bookings=len(mine), status=last.get("status", ""),
                 phone=u.get("phone") or last.get("phone") or "")
        out.append(r)
    return sorted(out, key=lambda r: str(r["last_seen"]), reverse=True)


def card(r):
    return ("%s @%s | ID %s\n📞 %s | כניסות %s | אחרון %s\n📅 הזמנות %s %s\n📝 %s" % (
        r["name"], r["username"] or "-", r["id"], r["phone"] or "-", r["visits"],
        r["last_seen"], r["bookings"], r["status"], r["note"] or "-"))


def to_csv(data):
    buf = io.StringIO()
    w = csv.DictWriter(buf, FIELDS)
    w.writeheader()
    for r in data:
        # a leading = + - @ would run as a formula in Excel
        w.writerow({k: "\'" + str(v) if str(v)[:1] in ("=", "+", "-", "@") else v for k, v in r.items()})
    return buf.getvalue().encode("utf-8-sig")


def register(app, is_admin, load_users, save_users, bookings_path):
    from telegram.ext import CommandHandler, filters

    def data():
        try:
            with open(bookings_path, encoding="utf-8") as f:
                bookings = json.load(f)
        except FileNotFoundError:
            bookings = []
        return rows(load_users(), bookings)

    async def crm_cmd(update, context):
        if not is_admin(update.effective_user.id):
            return
        msg, arg = update.effective_message, (context.args or [""])[0]
        d = data()
        if arg == "csv":
            await msg.reply_document(document=io.BytesIO(to_csv(d)), filename="crm.csv")
        elif arg:
            found = [r for r in d if r["id"] == arg]
            await msg.reply_text(card(found[0]) if found else "לא נמצא")
        else:
            head = "📇 CRM: %d אנשים, %d עם הזמנה\n/crm <id> | /crm csv | /note <id> <טקסט>" % (
                len(d), sum(1 for r in d if r["bookings"]))
            await msg.reply_text("\n\n".join([head] + [card(r) for r in d[:10]])[:4000])

    async def note_cmd(update, context):
        if not is_admin(update.effective_user.id):
            return
        args = context.args or []
        users = load_users()
        if len(args) < 2 or args[0] not in users:
            await update.effective_message.reply_text("שימוש: /note <id> <טקסט>")
            return
        users[args[0]]["note"] = " ".join(args[1:])[:500]
        save_users(users)
        await update.effective_message.reply_text("נשמר ✅")

    app.add_handler(CommandHandler("crm", crm_cmd, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("note", note_cmd, filters=filters.ChatType.PRIVATE))
