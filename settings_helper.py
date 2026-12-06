import json, os
from pathlib import Path

SETTINGS = Path("settings.json")
def load_settings():
    if not SETTINGS.exists():
        return {"bot_name": "הקראוון של אליהו זהר", "photos": []}
    return json.loads(SETTINGS.read_text(encoding="utf-8"))
def save_settings(s):
    SETTINGS.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
def get_name():
    return load_settings().get("bot_name", "הקראוון של אליהו זהר")
def start_text():
    return f"ברוכים הבאים ל-Caravan Club Israel 🌿\n\nמועדון הקרוואנים של ישראל - כל הקרוואנים במקום אחד.\nבודקים זמינות, רואים מחיר סופי, וסוגרים ב-2 דקות. בלי טלפונים, בלי לחכות."
