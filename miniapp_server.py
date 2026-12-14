import html
import json
import os
import pathlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.getenv("DATA_DIR", "/data" if os.path.exists("/data") else BASE_DIR)

def _load_caravans_readonly():
    items = []
    for fname in ("owners.json", "caravans.json"):
        fp = os.path.join(DATA_DIR, fname) if os.path.exists(os.path.join(DATA_DIR, fname)) else os.path.join(BASE_DIR, fname)
        if not os.path.exists(fp):
            continue
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        if isinstance(data, dict):
            for cid, val in data.items():
                if isinstance(val, dict):
                    photos = val.get("photos") or []
                    first_photo = photos[0] if photos and isinstance(photos[0], str) else ""
                    items.append({
                        "id": str(cid),
                        "name": str(val.get("name") or "קרוואן"),
                        "price_mid": val.get("price_mid", "-"),
                        "price_weekend": val.get("price_weekend", "-"),
                        "photo": first_photo,
                        "promo": str(val.get("promo") or "").strip(),
                        "long_term": str(val.get("long_term") or "").strip(),
                    })
        elif isinstance(data, list):
            for idx, val in enumerate(data):
                if isinstance(val, dict):
                    photos = val.get("photos") or []
                    first_photo = photos[0] if photos and isinstance(photos[0], str) else ""
                    items.append({
                        "id": str(val.get("id") or idx + 1),
                        "name": str(val.get("name") or "קרוואן"),
                        "price_mid": val.get("price_mid", "-"),
                        "price_weekend": val.get("price_weekend", "-"),
                        "photo": first_photo,
                        "promo": str(val.get("promo") or "").strip(),
                        "long_term": str(val.get("long_term") or "").strip(),
                    })
    if not items:
        items.append({
            "id": "elijah",
            "name": "הקראוון של אליהו זהר",
            "price_mid": 800,
            "price_weekend": 1200,
            "photo": "",
        })
    return items

def _render_html(items):
    cards = []
    for it in items:
        cid = html.escape(it["id"])
        name = html.escape(it["name"])
        mid = html.escape(str(it["price_mid"]))
        _promo = str(it.get("promo") or "").strip()
        _long = str(it.get("long_term") or "").strip()
        promo_html = f'<p style="margin:0 0 8px;color:#166534;font-size:14px;">🎁 מבצע: {html.escape(_promo)}</p>' if _promo else ""
        long_html = f'<p style="margin:0 0 8px;color:#334155;font-size:14px;">📅 השכרה ארוכה: {html.escape(_long)}</p>' if _long else ""
        wknd = html.escape(str(it["price_weekend"]))
        photo = it["photo"].strip()
        if photo.startswith(("http://", "https://")):
            img_tag = f'<img src="{html.escape(photo)}" alt="{name}" style="width:100%;height:180px;object-fit:cover;border-radius:10px;" />'
        else:
            img_tag = '<div style="width:100%;height:140px;border-radius:10px;background:#e2e8f0;color:#334155;display:flex;align-items:center;justify-content:center;font-weight:600;">🚐 תצוגת קרוואן</div>'
        bot_url = f"https://t.me/CaravanIL_bot?start=book_{cid}"
        cards.append(f"""
        <div style="border:1px solid #cbd5e1;border-radius:14px;padding:14px;background:#fff;box-shadow:0 2px 6px rgba(0,0,0,.05);">
          {img_tag}
          <h2 style="margin:12px 0 6px;font-size:18px;color:#0f172a;">{name}</h2>
          <p style="margin:0 0 12px;color:#334155;font-size:14px;">אמצע שבוע: <strong>{mid} ₪</strong> | סופ"ש: <strong>{wknd} ₪</strong></p>
          {promo_html}{long_html}
          <a href="{html.escape(bot_url)}" style="display:inline-block;text-decoration:none;background:#0f766e;color:#fff;padding:10px 16px;border-radius:10px;font-weight:700;">הזמן בבוט</a>
        </div>
        """)
    return f"""<!doctype html>
<html lang="he" dir="rtl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Caravan Club Israel — Mini App</title>
</head>
<body style="margin:0;padding:16px;font-family:system-ui,-apple-system,sans-serif;background:#f8fafc;">
  <div style="max-width:520px;margin:0 auto;display:grid;gap:14px;">
    <h1 style="margin:0;font-size:22px;color:#0f172a;">🚐 קרוואנים זמינים</h1>
    {''.join(cards)}
  </div>
</body>
</html>"""

class MiniAppHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/miniapp", "/miniapp/"):
            body = _render_html(_load_caravans_readonly()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path in ("/privacy", "/privacy.html"):
            try:
                data = pathlib.Path("privacy.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except FileNotFoundError:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"privacy not found")
        elif path.startswith("/photo/"):
            import urllib.request as _ur, urllib.parse as _up
            fid = _up.unquote(path[len("/photo/"):])
            tok = os.getenv("BOT_TOKEN","") or os.getenv("TELEGRAM_TOKEN","")
            try:
                with _ur.urlopen(f"https://api.telegram.org/bot{tok}/getFile?file_id={_up.quote(fid)}", timeout=15) as r:
                    j = json.load(r)
                fpath = j["result"]["file_path"]
                with _ur.urlopen(f"https://api.telegram.org/file/bot{tok}/{fpath}", timeout=20) as r:
                    data = r.read()
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as e:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"photo not found")
        elif path == "/miniapp/health":
            body = b'{"status":"ok","readonly":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Not found")

    def log_message(self, format, *args):
        return

def main():
    port = int(os.environ.get("PORT", os.environ.get("MINIAPP_PORT", "8090")))
    srv = ThreadingHTTPServer(("0.0.0.0", port), MiniAppHandler)
    print(f"Read-only MiniApp listening on 0.0.0.0:{port}/miniapp")
    srv.serve_forever()

if __name__ == "__main__":
    main()
