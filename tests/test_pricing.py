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
