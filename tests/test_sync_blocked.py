import json, os
import bot as B

def test_sync_blocked_approve_blocks_all_stores(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "DATA_DIR", str(tmp_path))
    # owners
    owners = {"123": {"blocked": []}}
    (tmp_path / "owners.json").write_text(json.dumps(owners), encoding="utf-8")
    # caravans
    (tmp_path / "caravans.json").write_text(json.dumps([{"id": "123", "blocked": []}]), encoding="utf-8")
    (tmp_path / "blocked.json").write_text("[]", encoding="utf-8")
    found = {"caravan_id": "123", "dates": {"from": "2026-12-20", "to": "2026-12-23"}}
    B._sync_blocked(found, True)
    o = json.loads((tmp_path / "owners.json").read_text(encoding="utf-8"))
    c = json.loads((tmp_path / "caravans.json").read_text(encoding="utf-8"))
    g = json.loads((tmp_path / "blocked.json").read_text(encoding="utf-8"))
    assert o["123"]["blocked"] == ["2026-12-20", "2026-12-21", "2026-12-22"]  # to לא נחסם
    assert c[0]["blocked"] == ["2026-12-20", "2026-12-21", "2026-12-22"]
    assert g == ["2026-12-20", "2026-12-21", "2026-12-22"]
    # unblock
    B._sync_blocked(found, False)
    o2 = json.loads((tmp_path / "owners.json").read_text(encoding="utf-8"))
    assert o2["123"]["blocked"] == []

def test_sync_blocked_list_dates(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "DATA_DIR", str(tmp_path))
    (tmp_path / "owners.json").write_text(json.dumps({"1": {"blocked": []}}), encoding="utf-8")
    (tmp_path / "caravans.json").write_text("[]", encoding="utf-8")
    (tmp_path / "blocked.json").write_text("[]", encoding="utf-8")
    B._sync_blocked({"caravan_id": "1", "dates": ["2026-12-20", "2026-12-22"]}, True)
    g = json.loads((tmp_path / "blocked.json").read_text(encoding="utf-8"))
    assert g == ["2026-12-20", "2026-12-21"]
