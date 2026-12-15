# === B: PRICING LOGIC ===
# Midweek Sun-Wed, Weekend Thu-Sat, Holiday = weekend + 30% (או price_holiday של הבעלים)
# Discount: 3-4 nights 5%, 5-6 nights 10%, 7+ 15%
from datetime import date

# חגים ישראל 2026-2027 (תאריכי חג עצמם, לא ערבי חג)
HOLIDAYS = set([
    # 2026
    "2026-03-03","2026-03-04",  # פורים
    "2026-04-01","2026-04-02","2026-04-03","2026-04-04","2026-04-05","2026-04-06","2026-04-07","2026-04-08","2026-04-09",  # פסח
    "2026-04-22",  # יום העצמאות
    "2026-05-21","2026-05-22",  # שבועות
    "2026-09-11","2026-09-12","2026-09-13",  # ראש השנה
    "2026-09-20",  # יום כיפור
    "2026-09-30","2026-10-01","2026-10-02","2026-10-03","2026-10-04","2026-10-05","2026-10-06","2026-10-07",  # סוכות
    "2026-12-04","2026-12-05","2026-12-06","2026-12-07","2026-12-08","2026-12-09","2026-12-10","2026-12-11","2026-12-12",  # חנוכה
    # 2027
    "2027-03-22","2027-03-23",  # פורים
    "2027-04-21","2027-04-22","2027-04-23","2027-04-24","2027-04-25","2027-04-26","2027-04-27","2027-04-28","2027-04-29",  # פסח
    "2027-05-14",  # יום העצמאות
    "2027-06-10","2027-06-11",  # שבועות
    "2027-10-01","2027-10-02","2027-10-03",  # ראש השנה
    "2027-10-10",  # יום כיפור
    "2027-10-20","2027-10-21","2027-10-22","2027-10-23","2027-10-24","2027-10-25","2027-10-26","2027-10-27",  # סוכות
    "2027-12-24","2027-12-25","2027-12-26","2027-12-27","2027-12-28","2027-12-29","2027-12-30","2027-12-31","2028-01-01",  # חנוכה
])

def is_holiday(d: date) -> bool:
    return d.isoformat() in HOLIDAYS

def nightly_price(d: date, is_holiday=False, price_mid=800, price_weekend=1200, price_holiday=None):
    if is_holiday:
        return int(price_holiday) if price_holiday else round(price_weekend * 1.3)
    if d.weekday() in (3, 4, 5):
        return price_weekend
    return price_mid

def calc_total(dates, price_mid=800, price_weekend=1200, price_holiday=None):
    base = sum(nightly_price(d, is_holiday=is_holiday(d), price_mid=price_mid, price_weekend=price_weekend, price_holiday=price_holiday) for d in dates)
    n_holiday = sum(1 for d in dates if is_holiday(d))
    n = len(dates)
    disc = 0.15 if n >= 7 else 0.10 if n >= 5 else 0.05 if n >= 3 else 0
    total = round(base * (1 - disc))
    return {"base": base, "discount_pct": int(disc*100), "discount_amount": base - total, "total": total, "holiday_nights": n_holiday}

ADDONS = {
    "bedding": {"label": "מצעים + מגבות", "price": 150},
    "grill": {"label": "גריל + כסאות + שולחן", "price": 180},
    "full_pack": {"label": "חבילת מוכן לחופשה", "price": 290},
    "late": {"label": "איסוף / החזרה מאוחרת", "price": 150},
}
