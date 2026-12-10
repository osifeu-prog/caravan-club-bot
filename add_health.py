import pathlib
p = pathlib.Path("bot.py")
t = p.read_text(encoding="utf-8")
if "health_cmd" in t:
    print("HEALTH ALREADY EXISTS")
else:
    NL = chr(10)
    Q = chr(39)
    lines = [
        "async def health_cmd(update, context):",
        "    try:",
        "        from health import status",
        "        s = status()",
        "        msg = " + Q + "HEALTH | Owners: " + Q + " + str(s[" + Q + "owners" + Q + "]) + " + Q + " | Bookings: " + Q + " + str(s[" + Q + "bookings" + Q + "]) + " + Q + " | Env: " + Q + " + str(s[" + Q + "env" + Q + "])",
        "    except Exception as e:",
        "        msg = " + Q + "HEALTH ERROR: " + Q + " + str(e)",
        "    await update.message.reply_text(msg)",
        "",
    ]
    code = NL.join(lines)
    idx = t.find("def main(")
    t = t[:idx] + code + t[idx:]
    old = 'app.add_handler(CommandHandler("admin"'
    new = 'app.add_handler(CommandHandler("health", health_cmd))' + NL + '    ' + old
    t = t.replace(old, new, 1)
    p.write_text(t, encoding="utf-8")
    print("HEALTH ADDED")
import py_compile
py_compile.compile("bot.py", doraise=True)
print("SYNTAX OK")
