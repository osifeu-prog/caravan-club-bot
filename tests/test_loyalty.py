import json
import pytest
import loyalty as L

B = {"id": 1301, "customer_id": 42, "dates": ["2030-01-10", "2030-01-11", "2030-01-12"]}

def test_booking_awards_ten_per_night(tmp_path):
    assert L.award_booking(tmp_path, B)["delta"] == 30
    assert L.balance(tmp_path, 42) == 30

def test_award_is_idempotent(tmp_path):
    L.award_booking(tmp_path, B)
    assert L.award_booking(tmp_path, B) is None
    assert L.balance(tmp_path, 42) == 30

def test_reversal_once_and_zeroes_balance(tmp_path):
    L.award_booking(tmp_path, B)
    assert L.reverse_booking(tmp_path, B)["delta"] == -30
    assert L.reverse_booking(tmp_path, B) is None
    assert L.balance(tmp_path, 42) == 0

def test_reversal_without_award_does_nothing(tmp_path):
    assert L.reverse_booking(tmp_path, B) is None

def test_missing_customer_or_dates_no_award(tmp_path):
    assert L.award_booking(tmp_path, {"id": 5, "dates": ["2030-01-10"]}) is None
    assert L.award_booking(tmp_path, {"id": 5, "customer_id": 1, "dates": []}) is None

def test_tiers():
    assert [L.tier_for(x) for x in (0, 499, 500, 1500, 3000)] == ["new", "new", "regular", "vip", "partner"]

def test_corrupt_ledger_is_not_overwritten(tmp_path):
    (tmp_path / "points_ledger.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(L.LedgerCorrupt):
        L.award_booking(tmp_path, B)
    assert (tmp_path / "points_ledger.json").read_text(encoding="utf-8") == "{broken"

def test_referral_flow(tmp_path):
    assert L.link_referral(tmp_path, friend=7, referrer=42)
    assert not L.link_referral(tmp_path, friend=7, referrer=99)
    assert not L.link_referral(tmp_path, friend=5, referrer=5)
    assert L.award_referral_if_due(tmp_path, 7)["delta"] == 100
    assert L.award_referral_if_due(tmp_path, 7) is None
    assert L.balance(tmp_path, 42) == 100

def test_no_referral_when_not_linked(tmp_path):
    assert L.award_referral_if_due(tmp_path, 7) is None

def test_balance_per_user_isolated(tmp_path):
    L.award_booking(tmp_path, B)
    L.award(tmp_path, 43, 50, "booking", 9)
    assert L.balance(tmp_path, 42) == 30 and L.balance(tmp_path, 43) == 50