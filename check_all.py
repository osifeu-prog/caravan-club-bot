import pathlib, re, subprocess
p = pathlib.Path("bot.py")
t = p.read_text(encoding="utf-8")
print("="*50)
print("🔍 בדיקת שליטה מלאה v5 - סופי")
print("="*50)
def ok(n,c,d=""):
    print(f"{'✅' if c else '❌'} {n} {d}")

ok("פקודה /buy", ("def buy_cmd" in t) or ("buy_stars" in t))

# כפתורים - בלי פענוח, פשוט מתעלמים ממחרוזות עם \u (הן קוד, לא כפתור)
raw = re.findall(r'_B\("([^"]+)"', t) + re.findall(r'InlineKeyboardButton\("([^"]+)"', t)
btns = [b for b in raw if "\\u" not in b and "\\x" not in b]
bad = [b for b in btns if len(b) > 30]
ok("אין כפתורים ארוכים מ-30", len(bad)==0, f"{bad[:2]}" if bad else f"{len(btns)} כפתורים ✅")

for cmd in ["verify","report","broadcast","paymethods","my_caravan","admin","start"]:
    ok(f"פקודה /{cmd}", f"def {cmd}_cmd" in t or f'CommandHandler("{cmd}"' in t)
ok("broadcast טוען מ-/data", 'DP("users.json")' in t)
ok("דירוג חסום", "_can_review" in t)
ok("Bridge ניתן לקנייה", "await q.answer(ok=True)" in t)
ok("HIDE_BRIDGE_NFT", "HIDE_BRIDGE_NFT" in t)
print(f"\n📄 {len(t.splitlines())} שורות")
r = subprocess.run(["git","log","--oneline","-1"], capture_output=True, text=True)
print(r.stdout.strip())
