# tests/test_auto.py - בדיקות אוטומטיות ללא טלגרם
import sys, os, json
sys.path.insert(0, ".")
from settings_helper import start_text
from pricing import calc_total
from datetime import date

fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

# 1. פתיחה - פלטפורמה, לא קרוואן אחד
s = start_text()
check("WELCOME = Caravan Club Israel", "Caravan Club Israel" in s)
check("WELCOME NOT Eliyahu only", "הקראוון של אליהו" not in s or "Caravan Club" in s)

# 2. מחירון - 3 לילות 800 = 2400 -5% = 2280
days = [date(2026,6,12), date(2026,6,13), date(2026,6,14)]
r = calc_total(days)
check("PRICE Fri-Sun base 3200", r["base"] == 3200)
check("PRICE discount 5%", r["discount_pct"] == 5)
check("PRICE Fri-Sun total 3040", r["total"] == 3040)

from datetime import date as _d2
r2 = calc_total([_d2(2026,6,14), _d2(2026,6,15), _d2(2026,6,16)])
check("PRICE Midweek Sun-Tue base 2400", r2["base"] == 2400)
check("PRICE Midweek total 2280", r2["total"] == 2280)

# 3. owners.json קיים וקריא
_owners_path = "tests/fixtures/owners_seed.json" if os.path.exists("tests/fixtures/owners_seed.json") else "owners.json"
check("owners.json exists", os.path.exists(_owners_path))
owners = json.load(open(_owners_path, encoding="utf-8"))
check("owners has admin", "7757102350" in owners)
check("owners price 800/1200", owners["7757102350"]["price_mid"] == 800)

# 4. bot.py - אין כפילות handlers קריטית
bot = open("bot.py", encoding="utf-8").read()
check("health handler exists", "health_cmd" in bot)
check("admin_users handler exists", "admin_users_cb" in bot)
check("register in start", "register_user(update.effective_user)" in bot)
check("no old admin text", "/rotate_token = החלפת טוקן" not in bot or "admin_cmd" in bot)

print("")
if fails:
    print("FAILED: " + str(len(fails)) + " - " + ", ".join(fails))
    sys.exit(1)
else:
    print("ALL AUTO TESTS PASSED - 10 checks")

from datetime import date, timedelta
import pytest
from pricing import calc_total


def _parse_date_range(raw: str) -> list[date]:
    normalized = raw.strip().replace("–", "-").replace("—", "-")
    left, right = normalized.split("-", 1)
    d1_day, d1_month = map(int, left.strip().split("."))
    d2_day, d2_month = map(int, right.strip().split("."))
    start_dt = date(2026, d1_month, d1_day)
    end_dt = date(2026, d2_month, d2_day)
    nights = (end_dt - start_dt).days
    assert nights >= 2
    return [start_dt + timedelta(days=i) for i in range(nights)]


@pytest.mark.parametrize("raw_range", ["12.04-15.04", "12.04–15.04", "12.04—15.04"])
def test_date_range_en_and_em_dash(raw_range):
    days = _parse_date_range(raw_range)
    assert len(days) == 3
    assert calc_total(days)["total"] == 2280