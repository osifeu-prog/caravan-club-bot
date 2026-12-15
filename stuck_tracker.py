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


BOOKING_FUNNEL_STEPS = [
    "START",
    "SEARCH",
    "CARAVAN_PICKED",
    "DATES",
    "PEOPLE",
    "ADDONS",
    "DETAILS",
    "DEPOSIT",
    "PAYMENT",
    "ADMIN_DECISION",
    "CONFIRMED",
]


def summarize_funnel2(events):
    from collections import Counter as _Counter

    step_counts = _Counter()
    raw_counts = _Counter()
    total = 0

    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        total += 1
        kind = str(ev.get("kind") or "").strip().lower()
        state = str(ev.get("state") or "").strip()
        data = str(ev.get("data") or "").strip()

        upper_state = state.upper()
        if upper_state in BOOKING_FUNNEL_STEPS and kind != "callback":
            step_counts[upper_state] += 1
        elif upper_state in BOOKING_FUNNEL_STEPS and kind == "step":
            step_counts[upper_state] += 1
        else:
            label = data or state or kind or "UNKNOWN"
            if kind == "message" or upper_state == "MESSAGE":
                label = f"MSG:{data or state or 'text'}"
            raw_counts[label] += 1

    ordered_steps = {step: step_counts[step] for step in BOOKING_FUNNEL_STEPS if step_counts.get(step)}
    for k, v in step_counts.items():
        if k not in ordered_steps and v:
            ordered_steps[k] = v

    return {
        "total": total,
        "steps": ordered_steps,
        "raw": dict(raw_counts),
    }


for _s in ("PAYMENT_CASH", "BOOKING_SAVED"):
    if _s not in BOOKING_FUNNEL_STEPS:
        BOOKING_FUNNEL_STEPS.append(_s)


def exclude_uids(events, uids):
    ex = {str(u).strip() for u in uids if str(u).strip()}
    return [e for e in (events or []) if not (isinstance(e, dict) and str(e.get("uid") or "") in ex)]
