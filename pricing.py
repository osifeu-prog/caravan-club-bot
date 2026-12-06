# === B: PRICING LOGIC ===
# Midweek Sun-Wed = 800, Weekend Thu-Sat = 1200, Holiday = 1200
# Discount: 3-4 nights 5%, 5-6 nights 10%, 7+ 15%
# Total = sum(nightly prices) - discount + addons
# Deposit = cheque_guarantee (photo or bring to pickup)
# Payment: 30% advance, 70% at pickup
# Pickup: Hadera OR delivery by distance
# Booking states: START -> DATES -> PEOPLE -> PICKUP -> ADDONS -> DETAILS -> DEPOSIT -> PAYMENT -> CONFIRMED
from datetime import date

def nightly_price(d: date, is_holiday=False):
    if is_holiday:
        return 1200
    # Python: Mon=0 ... Thu=3, Fri=4, Sat=5, Sun=6
    if d.weekday() in (3, 4, 5):
        return 1200
    return 800

def calc_total(dates):
    base = sum(nightly_price(d) for d in dates)
    n = len(dates)
    disc = 0.15 if n >= 7 else 0.10 if n >= 5 else 0.05 if n >= 3 else 0
    total = round(base * (1 - disc))
    return {"base": base, "discount_pct": int(disc*100), "discount_amount": base - total, "total": total}

ADDONS = {
    "bedding": {"label": "מצעים + מגבות", "price": 150},
    "grill": {"label": "גריל + כסאות + שולחן", "price": 180},
    "full_pack": {"label": "חבילת מוכן לחופשה", "price": 290},
    "late": {"label": "איסוף / החזרה מאוחרת", "price": 150},
}
