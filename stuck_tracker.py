"""STUCK: PAUSED / STUCK / ABANDONED / RESUMED from events.jsonl."""
import json, os, time
from collections import defaultdict
STUCK_ATTEMPTS = 3
ABANDONED_HOURS = 24
def _parse_ts(ts):
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0
def classify_events(events, now=None):
    if now is None:
        now = time.time()
    by_user = defaultdict(list)
    for e in events:
        uid = str(e.get("uid") or e.get("user_id") or "")
        if uid:
            by_user[uid].append(e)
    out = {}
    for uid, evs in by_user.items():
        evs = sorted(evs, key=lambda x: _parse_ts(x.get("ts", "")))
        states = [str(e.get("state") or e.get("step") or e.get("data") or "") for e in evs]
        if not states:
            continue
        last = states[-1]
        last_ts = _parse_ts(evs[-1].get("ts", ""))
        attempts = 0
        for st in reversed(states):
            if st == last:
                attempts += 1
            else:
                break
        progressed = len(states) >= 2 and states[-1] != states[-2] and len(set(states)) > 1
        idle = (now - last_ts) / 3600 if last_ts else 999
        if idle >= ABANDONED_HOURS:
            status = "ABANDONED"
        elif attempts >= STUCK_ATTEMPTS:
            status = "STUCK"
        elif progressed:
            status = "RESUMED"
        else:
            status = "PAUSED"
        out[uid] = {"status": status, "step": last, "attempts": attempts, "events": len(evs), "idle_hours": round(idle, 1)}
    return out
def load_events(data_dir):
    evs = []
    for name in ("events.jsonl", "events.json"):
        fp = os.path.join(data_dir, name)
        if not os.path.exists(fp):
            continue
        try:
            if name.endswith(".jsonl"):
                with open(fp, encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            evs.append(json.loads(line))
            else:
                d = json.load(open(fp, encoding="utf-8"))
                if isinstance(d, list):
                    evs.extend(d)
        except Exception:
            pass
    return evs
