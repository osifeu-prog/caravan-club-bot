# test_all.py - בדיקות אוטומטיות לכל הזרימה
# רץ גם כ: python test_all.py וגם כ: python -m pytest -q
import sys
sys.path.insert(0, ".")
import ops_read

def test_ops_readonly():
    s = ops_read.ops_get_status()
    assert s["read_only"] == True
    assert "BOT_TOKEN" not in str(s)
    h = ops_read.ops_db_health()
    assert h["read_only"] == True
    b = ops_read.ops_list_recent_bookings(5)
    assert isinstance(b, list)
    u = ops_read.ops_list_recent_users(5)
    for x in u:
        assert not (x["id"] is None and x["name"] == "ללא שם"), f"FAIL None-None in {x}"
        assert "token" not in x and "BOT_TOKEN" not in str(x)

def test_details_split():
    src = open("bot.py", encoding="utf-8").read()
    assert "1/3 מה השם המלא?" in src, "FAIL - details not split"
    assert "DETAILS_PHONE" in src and "DETAILS_LICENSE" in src, "FAIL - details states missing"

def test_faq_contact():
    src = open("bot.py", encoding="utf-8").read()
    assert "async def faq_cmd" in src, "FAIL - faq missing"
    assert "contact_admin" in src, "FAIL - contact_admin missing"
    assert 'CommandHandler("faq"' in src, "FAIL - faq not registered"
    assert "help_keyboard" in src, "FAIL - help_keyboard missing"

def test_interactive_buttons():
    src = open("bot.py", encoding="utf-8").read()
    checks = [
        ("people buttons", "people_2" in src),
        ("deposit buttons", "deposit_pickup" in src or "deposit_" in src),
        ("payment buttons", "pay_bank" in src or "pay_" in src),
        ("photo alone", "_auto_finish_booking" in src or "auto_finish" in src),
    ]
    assert sum(1 for _, ok in checks if ok) >= 3, f"FAIL - interactive incomplete: {checks}"

def test_no_secrets_in_ops():
    src = open("ops_read.py", encoding="utf-8").read()
    assert "os.remove" not in src and "os.unlink" not in src
    assert "BOT_TOKEN" not in src or "pop" in src

if __name__ == "__main__":
    test_ops_readonly(); print("PASS - OPS read-only")
    test_details_split(); print("PASS - details split")
    test_faq_contact(); print("PASS - FAQ + contact")
    test_interactive_buttons(); print("PASS - interactive buttons")
    test_no_secrets_in_ops(); print("PASS - no secrets")
    print("ALL TESTS PASSED")
