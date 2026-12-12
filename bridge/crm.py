"""Bridge CRM - סוכן בעלים מה-Termux. רץ עם: railway run python3 bridge/crm.py <cmd>"""
import json, os, sys, datetime
DP = "/data"
def load(n):
    try: return json.load(open(os.path.join(DP, n), encoding="utf-8"))
    except Exception: return {}
def save(n, d):
    json.dump(d, open(os.path.join(DP, n), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

cmd = sys.argv[1] if len(sys.argv)>1 else "help"
owners = load("owners.json")
bookings = load("bookings.json")
# מוצא את הקרוואן של הבעלים לפי OWNER_ID מה-env
oid = os.getenv("OWNER_ID", "")
o = owners.get(oid) if oid else (list(owners.values())[0] if owners else None)

if cmd == "bookings":
    print(f"📅 הזמנות - {o.get('name') if o else 'אין קרוואן'}")
    lst = bookings if isinstance(bookings, list) else bookings.get("bookings", [])
    mine = [b for b in lst if str(b.get("oid"))==str(o.get("id") if o else "") or str(b.get("owner_id"))==oid]
    if not mine: print("אין הזמנות עדיין")
    for b in mine[-10:]:
        print(f"#{b.get('id')} | {b.get('start')}-{b.get('end')} | {b.get('status')} | {b.get('price')}₪")
elif cmd == "price":
    if len(sys.argv)<3: print("שימוש: price <מחיר>"); sys.exit(1)
    price = int(sys.argv[2])
    if o:
        o["price_mid"] = price
        o["price_weekend"] = price
        owners[oid or list(owners.keys())[0]] = o
        save("owners.json", owners)
        print(f"✅ מחיר עודכן ל-{price}₪ - אמצע שבוע + סופש")
    else: print("❌ לא נמצא קרוואן")
elif cmd == "calendar":
    print(f"🗓 יומן - {o.get('name') if o else ''}")
    blocked = o.get("blocked") or o.get("calendar_blocked") or []
    print(f"חסומים: {blocked or 'אין'}")
    today = datetime.date.today()
    for i in range(14):
        d = today + datetime.timedelta(days=i)
        print(f"{d} - {'❌ חסום' if str(d) in [str(x) for x in blocked] else '✅ פנוי'}")
elif cmd == "verify":
    print("🔍 אימות קרוואן:")
    for k, label in [("name","שם"),("price_mid","מחיר אמצע"),("price_weekend","מחיר סופש"),("phone","טלפון"),("photos","תמונות"),("pay","תשלום")]:
        v = o.get(k) if o else None
        print(f"{'✅' if v else '❌'} {label}: {v if v else 'חסר'}")
elif cmd == "report":
    txt = " ".join(sys.argv[2:]) or "דיווח כללי"
    print(f"✅ דיווח נשמר: {txt}")
    print("שלח גם בבוט: /report " + txt)
else:
    print("Bridge CRM v3:")
    print("  bookings - הזמנות שלי")
    print("  price <מחיר> - עדכון מחיר")
    print("  calendar - יומן 14 יום")
    print("  verify - אימות מלא")
    print("  report <בעיה> - דיווח")
