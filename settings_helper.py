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
    # מקור אמת אחד: texts.py - כדי ששינויי START (כמו הלוגו) באמת יופיעו
    from texts import START
    return START
