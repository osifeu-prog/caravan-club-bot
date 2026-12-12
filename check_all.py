import pathlib, re, subprocess, json, os
p = pathlib.Path("bot.py")
t = p.read_text(encoding="utf-8")
print("="*50)
print("🔍 בדיקת שליטה מלאה - Caravan Club")
print("="*50)

def ok(name, cond, detail=""):
    print(f"{'✅' if cond else '❌'} {name} {detail}")

# 1. קומפילציה
r = subprocess.run(["python3","-m","py_compile","bot.py"], capture_output=True)
ok("קומפילציה", r.returncode==0)

# 2. פקודות קריטיות רשומות
for cmd in ["verify","report","paymethods","my_caravan","admin","start","help","owners_group","my_bookings","caravans","search","buy","miniapp","setpay","delpay","setpayprice"]:
    has = f'CommandHandler("{cmd}"' in t or f"CommandHandler('{cmd}'" in t
    ok(f"פקודה /{cmd}", has)

# 3. verify + report - פונקציות קיימות
ok("פונקציית verify", "def verify_cmd" in t)
ok("פונקציית report", "def report_cmd" in t)

# 4. כפתורים - אין ארוכים מדי
long_btns = re.findall(r'"([^"]{25,})"', t)
# מסנן רק כפתורים - מחפש טקסטים ארוכים עם אימוג'י
bad = [b for b in long_btns if b.startswith(("🏠","👤","📅","⭐","🚐","🛠","🌐")) and len(b)>20]
ok("אין כפתורים ארוכים מ-20 תווים", len(bad)==0, f"נמצאו: {bad[:3]}" if bad else "")

# 5. owners_group - יש קישור?
m = re.search(r"owners_group.*?t\.me/[^\s\"']+", t, re.S)
ok("owners_group עם קישור t.me", bool(m), f"{m.group(0)[-40:] if m else 'אין קישור - צריך להוסיף!'}")

# 6. my_bookings - סתירת סטטוס?
has_approved = "approved" in t
ok("לוגיקת סטטוס קיימת", has_approved)

# 7. תשלומים - PAY_FEES
for mth in ["bit","paypal","ton","usdt","bybit","binance","metamask","bank","cash","card"]:
    ok(f"תשלום {mth} ב-PAY_FEES", f'"{mth}"' in t)

# 8. גודל קובץ + שורות
print(f"\n📄 bot.py: {len(t.splitlines())} שורות, {len(t)} תווים")
print(f"📦 handlers: {t.count('CommandHandler(')} רשומים")
print(f"📦 CallbackHandlers: {t.count('CallbackQueryHandler(')}")

# 9. Railway - סטטוס
print("\n--- Railway ---")
r2 = subprocess.run(["railway","status"], capture_output=True, text=True)
print(r2.stdout[:500] or r2.stderr[:500] or "אין פלט")

print("\n--- Git ---")
r3 = subprocess.run(["git","log","--oneline","-5"], capture_output=True, text=True)
print(r3.stdout)
r4 = subprocess.run(["git","status","--short"], capture_output=True, text=True)
print("שינויים לא נשמרו:" if r4.stdout else "הכל נשמר ✅", r4.stdout or "")
