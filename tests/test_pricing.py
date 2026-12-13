import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from datetime import date
from pricing import calc_total

def test_pricing():
    # Fri 12.06 + Sat 13.06 + Sun 14.06 = 1200+1200+800 = 3200 base, -5% = 3040
    dates = [date(2026, 6, 12), date(2026, 6, 13), date(2026, 6, 14)]
    r = calc_total(dates)
    assert r["base"] == 3200, r
    assert r["total"] == 3040, r
    assert r["discount_pct"] == 5, r
    print("pricing OK:", r)

if __name__ == "__main__":
    test_pricing()

from datetime import date, timedelta
import pytest
from pricing import ADDONS, calc_total, nightly_price


def test_pricing_midweek_weekend_and_holiday():
    assert nightly_price(date(2026, 4, 12)) == 800
    assert nightly_price(date(2026, 4, 16)) == 1200
    assert nightly_price(date(2026, 4, 13), is_holiday=True) == 1560  # חג = סופש + 30%
    assert nightly_price(date(2026, 4, 13), is_holiday=True, price_holiday=1500) == 1500  # מחיר חג של בעלים


@pytest.mark.parametrize(
    "nights,disc_pct,expected_base",
    [
        (2, 0, 1600),
        (3, 5, 2400),
        (5, 10, 4400),
        (7, 15, 6800),
    ],
)
def test_pricing_tiers(nights, disc_pct, expected_base):
    days = [date(2026, 4, 12) + timedelta(days=i) for i in range(nights)]
    res = calc_total(days)
    assert res["base"] == expected_base
    assert res["discount_pct"] == disc_pct
    assert res["total"] == expected_base - round(expected_base * disc_pct / 100)


def test_pricing_addons_exist():
    assert {"bedding", "grill", "full_pack", "late"}.issubset(ADDONS.keys())