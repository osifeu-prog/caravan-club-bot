# health.py - מדדי בריאות לבוט, בלי לגעת ב-bot.py הראשי
# Railway יכול לקרוא את הקובץ הזה, והבוט יכול לשלוח אותו ב-start
import json, pathlib, time, os
START = time.time()

def status():
    p = pathlib.Path("owners.json")
    owners = {}
    if p.exists():
        try:
            owners = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            owners = {}
    b = pathlib.Path("bookings.json")
    bookings = []
    if b.exists():
        try:
            bookings = json.loads(b.read_text(encoding="utf-8"))
            if isinstance(bookings, dict):
                bookings = list(bookings.values())
        except Exception:
            bookings = []
    uptime_min = round((time.time() - START) / 60, 1)
    return {
        "bot": "CaravanIL_bot",
        "status": "running",
        "uptime_min": uptime_min,
        "owners": len(owners),
        "bookings": len(bookings),
        "env": "railway" if os.getenv("RAILWAY_ENVIRONMENT") else "local",
    }

if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=2))
