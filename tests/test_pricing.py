import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from pricing import calc_price

def test_pricing():
    r = calc_price("2026-06-12", "2026-06-15", 800, 1200)
    assert r["total"] > 0
    print("pricing OK:", r)

if __name__ == "__main__":
    test_pricing()
