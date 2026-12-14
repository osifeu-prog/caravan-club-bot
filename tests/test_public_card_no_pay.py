import bot

def test_public_card_never_shows_pay():
    o = {"name": "T", "price_mid": 800, "price_weekend": 1200,
         "pay": {"bit": "0500000000", "wallet": "UQxxx", "bank": "ILxxx", "ton": "UQyyy"}}
    card = bot.format_caravan_card(o)
    for secret in ("0500000000", "UQxxx", "ILxxx", "UQyyy"):
        assert secret not in card
    assert "💳" not in card
    assert "🏦" not in card

def test_public_blocked_dates_window():
    from datetime import date, timedelta
    today = bot._today_il()  # Israel time, like prod - not UTC date.today()
    raw = {str(today - timedelta(days=1)), str(today), str(today + timedelta(days=400)),
           str(today + timedelta(days=401)), "bad"}
    orig = bot._all_blocked_dates
    bot._all_blocked_dates = lambda oid=None: raw
    try:
        out = bot._public_blocked_dates("1")
    finally:
        bot._all_blocked_dates = orig
    assert out == sorted([str(today), str(today + timedelta(days=400))])
