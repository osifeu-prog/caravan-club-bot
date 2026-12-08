import loyalty as L


def test_loyalty_tier_for_badge_display(tmp_path):
    L.award(tmp_path, 99, 600, "booking", "b-1")
    bal = L.balance(tmp_path, 99)
    assert bal == 600
    assert L.tier_for(bal) == "regular"