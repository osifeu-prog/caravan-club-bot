from bot import _parse_caravan_start_arg, _is_owner_public, _caravan_full_kb
def test_parse():
    assert _parse_caravan_start_arg("caravan_7757102350") == "7757102350"
    assert _parse_caravan_start_arg("ref_123") is None
    assert _parse_caravan_start_arg("") is None
    assert _parse_caravan_start_arg(None) is None
def test_public_gate():
    assert _is_owner_public({"approved": True}) is True
    assert _is_owner_public({"approved": True, "demo": True}) is False
    assert _is_owner_public({"approved": True, "status": "suspended"}) is False
    assert _is_owner_public({"approved": True, "status": "pending_approval"}) is False
def test_kb_has_book_this():
    kb = _caravan_full_kb("7757102350")
    flat = str(kb.to_dict())
    assert "book_this" in flat and "cal_7757102350" in flat and "back_to_list" in flat
def test_wired():
    import pathlib
    bt = pathlib.Path("bot.py").read_text(encoding="utf-8")
    assert bt.count("_BC('miniapp'") == 2
    assert "openTelegramLink" in pathlib.Path("webapp/index.html").read_text(encoding="utf-8")