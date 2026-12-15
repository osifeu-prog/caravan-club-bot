"""Publish a sanitized, allowlisted copy of the public caravan listings to a
public GitHub data repo so the mini app can read live data.
Inert unless GH_DATA_TOKEN is set. Never raises into the bot."""
import base64
import hashlib
import hmac
import json
import os
import pathlib
import threading
import time
from datetime import date, timedelta

PUBLIC_FIELDS = ("name", "desc", "passengers", "beds", "size", "price_mid",
                 "price_weekend", "wallet_discount", "promo", "long_term")
HORIZON_DAYS = 400
API = "https://api.github.com/repos/{repo}/contents/{path}"



import urllib.request

def _fid_to_public_url(fid, token, data_token, repo, http=None):
    """file_id (AgAC...) -> https://raw.githubusercontent.../photos/<fid>.jpg"""
    if not fid or not fid.startswith("AgAC"):
        return fid
    if not token or not data_token:
        return fid
    try:
        # getFile מטלגרם
        import json as _j
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/getFile?file_id={fid}")
        with urllib.request.urlopen(req, timeout=20) as r:
            fp = _j.loads(r.read().decode())["result"]["file_path"]
        # הורד את הקובץ
        with urllib.request.urlopen(f"https://api.telegram.org/file/bot{token}/{fp}", timeout=30) as r:
            data = r.read()
        # העלה ל-Data repo כ-photos/<fid>.jpg
        import base64 as _b64
        b64 = _b64.b64encode(data).decode()
        import hashlib
        path = "photos/%s.jpg" % hashlib.sha256(fid.encode()).hexdigest()[:16]
        # בדוק אם כבר קיים - אם כן, אל תעלה שוב
        get_req = urllib.request.Request(API.format(repo=repo, path=path), headers=_headers(data_token))
        try:
            with urllib.request.urlopen(get_req, timeout=15) as r:
                if r.status == 200:
                    return f"https://raw.githubusercontent.com/{repo}/main/{path}"
        except Exception:
            pass
        payload = _j.dumps({"message": f"photo {fid}", "content": b64, "branch": "main"}).encode()
        put_req = urllib.request.Request(API.format(repo=repo, path=path), data=payload, headers=_headers(data_token), method="PUT")
        with urllib.request.urlopen(put_req, timeout=30) as r:
            pass
        return f"https://raw.githubusercontent.com/{repo}/main/{path}"
    except Exception as e:
        print(f"photo upload failed for {fid[:10]}: {e}")
        return fid


def public_id(oid):
    """Stable opaque listing id, keyed by the bot token so it can't be reversed."""
    key = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_TOKEN") or ""
    return "c" + hmac.new(key.encode(), str(oid).encode(), hashlib.sha256).hexdigest()[:12]

def resolve_public_id(value, oids):
    """Public id -> owner id. Anything else (old links) is returned unchanged."""
    for oid in oids or ():
        if public_id(oid) == value:
            return str(oid)
    return value

def filter_blocked_dates(values, today):
    """Return unique ISO dates within the same public 400-day window."""
    if hasattr(today, "hour"):
        today = today.date()
    horizon = today + timedelta(days=HORIZON_DAYS)
    days = set()
    for value in values or []:
        try:
            dd = date.fromisoformat(str(value))
        except ValueError:
            continue
        if today <= dd <= horizon:
            days.add(dd.isoformat())
    return sorted(days)

def _public_reviews(raw):
    out = []
    for r in (raw if isinstance(raw, list) else []):
        if not isinstance(r, dict) or r.get("approved") is False:
            continue
        try:
            stars = int(r.get("stars"))
        except Exception:
            continue
        if 1 <= stars <= 5:
            out.append({"stars": stars, "text": str(r.get("text") or "")[:500]})
    return out


def _load_reviews_map():
    import json as _j
    for cand in (os.path.join(os.environ.get("DATA_DIR") or "/data", "reviews.json"), "reviews.json", "data/reviews.json"):
        try:
            d = _j.loads(pathlib.Path(cand).read_text(encoding="utf-8"))
            if isinstance(d, dict): return d
        except Exception:
            continue
    return {}

def build_public_caravans(owners, is_public, blocked_for, today):
    if hasattr(today, "hour"):
        today = today.date()
    out = []
    for oid, o in (owners or {}).items():
        if not isinstance(o, dict) or o.get("demo") or not is_public(o):
            continue
        item = {"id": public_id(oid)}
        for k in PUBLIC_FIELDS:
            item[k] = o.get(k)
        if item["wallet_discount"] is None:
            item["wallet_discount"] = 5
        # המר file_id של טלגרם לקישור jpg ציבורי (אם יש טוקנים)
        _bot_tok = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_TOKEN") or ""
        _data_tok = os.environ.get("GH_DATA_TOKEN") or ""
        _data_repo = os.environ.get("GH_DATA_REPO") or "osifeu-prog/caravan-club-data"
        # רק ספירה - לעולם לא מפרסמים file_id של טלגרם (סוד)
        item["photos"] = len(list(o.get("photos") or []))
        _urls = []
        for fid in list(o.get("photos") or [])[:6]:
            url = _fid_to_public_url(str(fid), _bot_tok, _data_tok, _data_repo)
            if url.startswith("https://"):
                _urls.append(url)
        if _urls:
            item["photo"] = _urls[0]
            item["photo_urls"] = _urls
        # Stage B enrichment
        item["owner"] = {"id": item["id"], "name": o.get("name")}
        _pay = o.get("pay") if isinstance(o.get("pay"), dict) else {}
        _methods = []
        if _pay.get("wallet"): _methods.append("crypto")
        if _pay.get("bit"): _methods.append("bit")
        if _pay.get("transfer"): _methods.append("transfer")
        if not _methods: _methods = ["manual", "crypto"]
        item["payment_methods"] = _methods
        _all_revs = _load_reviews_map()
        _revs = _public_reviews(_all_revs.get(str(oid), []) if isinstance(_all_revs, dict) else [])
        item["reviews"] = _revs
        item["reviews_count"] = len(_revs)
        item["rating_avg"] = round(sum(r["stars"] for r in _revs)/len(_revs), 1) if _revs else None
        _gp = o.get("guest_photos") if isinstance(o.get("guest_photos"), list) else []
        item["guest_photos"] = [u for u in ((str(f) if str(f).startswith("https://") else _fid_to_public_url(str(f), _bot_tok, _data_tok, _data_repo)) for f in _gp[:6]) if u.startswith("https://")]
        # Source-data errors must propagate; never publish partial dates.
        item["blocked"] = filter_blocked_dates(blocked_for(str(oid)), today)
        out.append(item)
    out.sort(key=lambda x: x["id"])
    return out


def _headers(token):
    return {"Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"}


def publish_once(items, token, repo, path="caravans.json", branch="main", http=None):
    if http is None:
        import requests as http
    body = json.dumps(items, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8")
    url = API.format(repo=repo, path=path)
    r = http.get(url, headers=_headers(token), params={"ref": branch}, timeout=15)
    sha = None
    if r.status_code == 200:
        j = r.json()
        sha = j.get("sha")
        try:
            if base64.b64decode(j.get("content", "")) == body:
                return "unchanged"
        except Exception:
            pass
    elif r.status_code != 404:
        raise RuntimeError("GET status %s" % r.status_code)
    payload = {"message": "update caravans (%d listed)" % len(items),
               "content": base64.b64encode(body).decode("ascii"),
               "branch": branch}
    if sha:
        payload["sha"] = sha
    r = http.put(url, headers=_headers(token), json=payload, timeout=20)
    if r.status_code not in (200, 201):
        raise RuntimeError("PUT status %s" % r.status_code)
    return "published"


def _safe_log(msg, log=print):
    try:
        log(msg)
    except Exception:
        try:
            print(str(msg).encode('ascii', 'replace').decode('ascii'))
        except Exception:
            pass

def start_publisher(load_owners, is_public, blocked_for, today,
                    interval=300, log=print, env=None):
    env = os.environ if env is None else env
    token = (env.get("GH_DATA_TOKEN") or "").strip()
    if not token:
        _safe_log("PUBLISH_DATA disabled: GH_DATA_TOKEN not set", log)
        return None
    repo = env.get("GH_DATA_REPO") or "osifeu-prog/caravan-club-data"

    def loop():
        empty_streak = 0
        while True:
            try:
                items = build_public_caravans(load_owners(), is_public, blocked_for, today())
                empty_streak = empty_streak + 1 if not items else 0
                if items or empty_streak >= 2:
                    if publish_once(items, token, repo) == "published":
                        _safe_log("PUBLISH_DATA ok: %d listed" % len(items), log)
            except Exception as e:
                _safe_log("PUBLISH_DATA failed: " + type(e).__name__ + " " + str(e).encode('ascii','replace').decode('ascii'), log)
            time.sleep(interval)

    t = threading.Thread(target=loop, name="publish-data", daemon=True)
    t.start()
    return t
