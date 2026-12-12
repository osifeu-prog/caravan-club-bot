import crm


def test_rows_and_csv():
    users = {"1": {"name": "=x", "last_seen": "2026-01-01"}, "2": {"name": "b", "last_seen": "2026-02-01"}}
    d = crm.rows(users, [{"customer_id": 1, "status": "PENDING_APPROVAL", "phone": "050"}])
    assert [r["id"] for r in d] == ["2", "1"]
    assert d[1]["bookings"] == 1 and d[1]["phone"] == "050"
    assert "\'=x" in crm.to_csv(d).decode("utf-8-sig")
