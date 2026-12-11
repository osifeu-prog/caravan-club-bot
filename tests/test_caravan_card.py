import bot

def _owner():
    return {"name": "TestVan", "desc": "קרוואן משפחתי ממוזג", "passengers": 4, "beds": 2, "size": "6 מטר",
            "price_mid": 800, "price_weekend": 1200, "promo": "3=2", "long_term": "שבוע 5000",
            "wallet_discount": 5, "pay": {"bit": "0500000000", "wallet": "@test", "bank": "לעדכן ב-/mypay"},
            "photos": ["a", "b"]}

def test_card_shows_specs_and_desc():
    txt = bot.format_caravan_card(_owner())
    assert "👥 נוסעים: 4" in txt
    assert "🛏️ מיטות: 2" in txt
    assert "📏 גודל: 6 מטר" in txt
    assert "קרוואן משפחתי" in txt
    assert "🎁 מבצע: 3=2" in txt
    assert "📸 תמונות: 2" in txt

def test_card_hides_placeholder_pay():
    txt = bot.format_caravan_card(_owner())
    assert "לעדכן ב-/mypay" not in txt
    assert "💳 ביט: 0500000000" not in txt
    assert "💳 ארנק" not in txt
    assert "🏦 העברה בנקאית" not in txt

def test_card_no_literal_backslash_n():
    txt = bot.format_caravan_card(_owner())
    assert "\\n" not in txt
    assert "n💰" not in txt and "n📅" not in txt
    assert "\n" in txt