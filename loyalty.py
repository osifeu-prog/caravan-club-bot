"""Points ledger: append-only, idempotent, corruption-safe. No Telegram imports."""
import json, os, threading, uuid
from datetime import datetime, timezone

POINTS_PER_NIGHT = 10
REFERRAL_BONUS = 50  # 50 נקודות לחבר שהביא הזמנה - כמו שהובטח ב-Broadcast
TIERS = [(3000, "partner"), (1500, "vip"), (500, "regular"), (0, "new")]
_lock = threading.RLock()


class LedgerCorrupt(Exception):
    pass


def _p(data_dir, name):
    return os.path.join(str(data_dir), name)


def _load(data_dir, name, default):
    path = _p(data_dir, name)
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise LedgerCorrupt(f"{name}: {e}")
    if not isinstance(data, type(default)):
        raise LedgerCorrupt(f"{name}: unexpected structure")
    return data


def _save(data_dir, name, data):
    path = _p(data_dir, name)
    os.makedirs(str(data_dir), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tier_for(points):
    for threshold, name in TIERS:
        if points >= threshold:
            return name
    return "new"


def balance(data_dir, uid):
    with _lock:
        entries = _load(data_dir, "points_ledger.json", [])
    return sum(e["delta"] for e in entries if e.get("uid") == str(uid))


def history(data_dir, uid, limit=10):
    with _lock:
        entries = _load(data_dir, "points_ledger.json", [])
    return [e for e in entries if e.get("uid") == str(uid)][-limit:]


def award(data_dir, uid, delta, reason, ref):
    """Append one entry. Returns the entry, or None if (uid, reason, ref) already exists."""
    delta = int(delta)
    if delta == 0 or uid in (None, "", 0, "0"):
        return None
    uid, ref = str(uid), str(ref)
    with _lock:
        entries = _load(data_dir, "points_ledger.json", [])
        if any(e.get("uid") == uid and e.get("reason") == reason and e.get("ref") == ref for e in entries):
            return None
        entry = {"id": uuid.uuid4().hex[:8], "uid": uid, "delta": delta, "reason": reason, "ref": ref, "ts": _now()}
        entries.append(entry)
        _save(data_dir, "points_ledger.json", entries)
        return entry


def award_booking(data_dir, booking):
    """10 points per night, once per booking. Call only after the booking is approved."""
    uid = booking.get("customer_id")
    nights = len(booking.get("dates") or [])
    if not uid or nights <= 0 or booking.get("id") is None:
        return None
    return award(data_dir, uid, nights * POINTS_PER_NIGHT, "booking", booking["id"])


def reverse_booking(data_dir, booking):
    """Cancel the booking award, once. Returns the reversal entry or None."""
    uid, bid = str(booking.get("customer_id") or ""), str(booking.get("id"))
    with _lock:
        entries = _load(data_dir, "points_ledger.json", [])
        orig = next((e for e in entries if e["uid"] == uid and e["reason"] == "booking" and e["ref"] == bid), None)
    if not orig:
        return None
    return award(data_dir, uid, -orig["delta"], "booking_reversed", bid)


def link_referral(data_dir, friend, referrer):
    """First link wins. No self-referral. Returns True if a new link was created."""
    friend, referrer = str(friend), str(referrer)
    if not friend or not referrer or friend == referrer:
        return False
    with _lock:
        links = _load(data_dir, "referrals.json", {})
        if friend in links:
            return False
        links[friend] = referrer
        _save(data_dir, "referrals.json", links)
        return True


def get_referrer(data_dir, friend):
    """Return the referrer uid for a friend, or None."""
    if friend in (None, ""):
        return None
    with _lock:
        links = _load(data_dir, "referrals.json", {})
    return links.get(str(friend))


def award_referral_if_due(data_dir, friend):
    """50 points to the referrer, once per friend. Call when the friend's booking is approved."""
    with _lock:
        links = _load(data_dir, "referrals.json", {})
    referrer = links.get(str(friend))
    if not referrer:
        return None
    return award(data_dir, referrer, REFERRAL_BONUS, "referral", friend)

def reverse_referral_if_due(data_dir, friend):
    friend = str(friend)
    with _lock:
        entries = _load(data_dir, "points_ledger.json", [])
        orig = next((e for e in entries if e.get("reason") == "referral" and e.get("ref") == friend), None)
    if not orig:
        return None
    return award(data_dir, orig["uid"], -orig["delta"], "referral_reversed", friend)

