import bot

def test_approved_public():
    assert bot._is_owner_public({"approved": True}) is True

def test_suspended_blocked_even_if_approved():
    for st in ("suspended", "banned", "blocked", "pending_approval", "rejected", "draft"):
        assert bot._is_owner_public({"approved": True, "status": st}) is False

def test_demo_never_public():
    assert bot._is_owner_public({"approved": True, "demo": True}) is False

def test_no_approved_not_public():
    assert bot._is_owner_public({}) is False
    assert bot._is_owner_public({"status": None}) is False

def test_approved_false_not_public():
    assert bot._is_owner_public({"approved": False}) is False

def test_non_dict_not_public():
    assert bot._is_owner_public(None) is False