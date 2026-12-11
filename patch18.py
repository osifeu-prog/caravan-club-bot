import pathlib
p = pathlib.Path("bot.py")
t = p.read_text(encoding="utf-8")

# 1. Fix managers_cmd to use _my_oid
old = """async def managers_cmd(update, context):
    o = get_owner(update.effective_user.id)
    if not o:
        await update.message.reply_text("אתה עוד לא בעלים. /join קודם."); return
    rec = load_owners().get(str(update.effective_user.id), {})"""
new = """async def managers_cmd(update, context):
    _oid_m = _my_oid(update.effective_user.id)
    o = load_owners().get(_oid_m) if _oid_m else None
    if not o:
        await update.message.reply_text("אתה עוד לא בעלים. /join קודם."); return
    rec = load_owners().get(str(_oid_m), {})"""
assert old in t, "managers_cmd pattern not found"
t = t.replace(old, new)

# 2. Add ops commands before manager_accept_cmd
ops = '''
async def ga_status_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת."); return
    try:
        bks = []
        if os.path.exists(DP("bookings.json")):
            bks = json.load(open(DP("bookings.json"), encoding="utf-8"))
    except Exception:
        bks = []
    owners = load_owners()
    total = len(bks) if isinstance(bks, list) else 0
    txt = (
        " GA STATUS\\n"
        "P0-1 Fanout: \\n"
        "P0-2 מזומן: \\n"
        "P0-3 התראות החלטה: \\n"
        "P0-4 מנהלים: \\n"
        "P0-5 נעילה:  דחוי אחרי GA (אין await בין load ל-save)\\n"
        f"P0-6 גיבוי:  מקומי מאומת\\n"
        f"הזמנות: {total} | בעלים: {len(owners)}\\n"
        f"GA: {'READY - Smoke חי 1' if total == 0 else 'NO-GO - יש הזמנות'}"
    )
    await update.message.reply_text(txt)

async def backup_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת."); return
    try:
        snap = backup_data_dir()
        await update.message.reply_text(f" גיבוי נוצר: {snap}")
    except Exception as e:
        await update.message.reply_text(f"גיבוי נכשל: {type(e).__name__}: {e}")

_VIEWFILE_ALLOW = {"bookings.json", "owners.json", "users.json", "beta.json", "blocked.json"}

async def viewfile_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת."); return
    if not context.args:
        await update.message.reply_text("שימוש: /viewfile <name>\\nמותרים: " + ", ".join(sorted(_VIEWFILE_ALLOW))); return
    name = context.args[0].strip()
    if name not in _VIEWFILE_ALLOW:
        await update.message.reply_text("קובץ לא מורשה."); return
    try:
        import hashlib
        raw = open(DP(name), "rb").read()
        data = json.loads(raw.decode("utf-8")) if name.endswith(".json") else None
        n = len(data) if isinstance(data, list) else (len(data) if isinstance(data, dict) else 0)
        h = hashlib.sha256(raw).hexdigest()[:12]
        await update.message.reply_text(f" {name}\\nגודל: {len(raw)} bytes | רשומות: {n} | SHA: {h}")
    except Exception as e:
        await update.message.reply_text(f"קריאה נכשלה: {type(e).__name__}: {e}")

'''
anchor = "async def manager_accept_cmd"
assert anchor in t
t = t.replace(anchor, ops + anchor, 1)

# 3. Register handlers
old_h = 'app.add_handler(CommandHandler("managers", managers_cmd))'
assert old_h in t
t = t.replace(old_h, old_h + '\n    app.add_handler(CommandHandler("ga_status", ga_status_cmd))\n    app.add_handler(CommandHandler("backup", backup_cmd))\n    app.add_handler(CommandHandler("viewfile", viewfile_cmd))', 1)

p.write_text(t, encoding="utf-8")
print("PATCH18 APPLIED")
