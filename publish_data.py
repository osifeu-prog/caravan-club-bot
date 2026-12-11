"""Publish a sanitized, allowlisted copy of the public caravan listings to a
public GitHub data repo so the mini app can read live data.
Inert unless GH_DATA_TOKEN is set. Never raises into the bot."""
import base64
import json
import os
import threading
import time
from datetime import date, timedelta

PUBLIC_FIELDS = ("name", "desc", "passengers", "beds", "size", "price_mid",
                 "price_weekend", "wallet_discount", "promo", "long_term")
HORIZON_DAYS = 400
API = "https://api.github.com/repos/{repo}/contents/{path}"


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

def build_public_caravans(owners, is_public, blocked_for, today):
    if hasattr(today, "hour"):
        today = today.date()
    out = []
    for oid, o in (owners or {}).items():
        if not isinstance(o, dict) or o.get("demo") or not is_public(o):
            continue
        item = {"id": str(oid)}
        for k in PUBLIC_FIELDS:
            item[k] = o.get(k)
        if item["wallet_discount"] is None:
            item["wallet_discount"] = 5
        item["photos"] = list(o.get("photos") or [])[:3]
        item["photo"] = (o.get("photos") or [""])[0] if (o.get("photos") or []) else ""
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