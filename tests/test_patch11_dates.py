import bot
def test_fmt_range_same_month():
    assert bot._fmt_booking_dates(["2027-06-07","2027-06-08","2027-06-09"]) == "07.06-10.06.2027 (3 לילות)"
def test_fmt_single():
    assert bot._fmt_booking_dates(["2027-10-10"]) == "10.10-11.10.2027 (1 לילות)"
def test_fmt_cross_month():
    assert bot._fmt_booking_dates(["2027-06-30","2027-07-02"]) == "30.06.2027 - 03.07.2027 (2 לילות)"
