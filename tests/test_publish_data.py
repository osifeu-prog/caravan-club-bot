import base64
import json
from datetime import date

import pytest

import bot
import publish_data as pd

TODAY = date(2026, 12, 10)
SECRETS = ["0501234567", "UQsecretwalletaddress", "bank-secret-iban",
           "0509999999", "LIC-SECRET", "fileid_secret_1"]


def _owners():
    return {
        "1": {"name": "Ok", "approved": True, "passengers": 4, "beds": 3, "size": "6",
              "desc": "d", "price_mid": 800, "price_weekend": 1200, "promo": "p",
              "photos": ["fileid_secret_1", "fileid_secret_2"],
              "pay": {"bit": "0501234567", "wallet": "UQsecretwalletaddress",
                      "bank": "bank-secret-iban"},
              "phone": "0509999999", "license": "LIC-SECRET"},
        "2": {"name": "Pending", "approved": False, "status": "pending_approval"},
        "3": {"name": "Demo", "approved": True, "demo": True},
        "4": {"name": "Susp", "approved": True, "status": "suspended"},
        "5": {"name": "NoFlag"},
    }


def _build(blocked=lambda oid: set()):
    return pd.build_public_caravans(_owners(), bot._is_owner_public, blocked, TODAY)


def test_only_public_owners():
    assert [i["id"] for i in _build()] == [pd.public_id("1")]


def test_public_id_hides_owner_and_resolves():
    pid = pd.public_id("7757102350")
    assert "7757102350" not in pid
    assert pd.resolve_public_id(pid, {"7757102350": {}}) == "7757102350"
    assert pd.resolve_public_id("7757102350", {"7757102350": {}}) == "7757102350"


def test_no_secrets_and_only_allowed_keys():
    items = _build()
    blob = json.dumps(items, ensure_ascii=False)
    for s in SECRETS:
        assert s not in blob
    assert set(items[0]) == {"id", "blocked", "photos", *pd.PUBLIC_FIELDS, "owner", "payment_methods", "reviews", "reviews_count", "guest_photos", "rating_avg"}
    assert items[0]["photos"] == 2


def test_blocked_dates_future_sorted_unique():
    raw = {"2026-12-01", "2026-12-10", "2026-12-11", "bad", "2028-05-01"}
    assert _build(lambda oid: raw)[0]["blocked"] == ["2026-12-10", "2026-12-11"]


def test_blocked_failure_is_fail_closed():
    def boom(oid):
        raise RuntimeError("x")
    with pytest.raises(RuntimeError):
        _build(boom)


class R:
    def __init__(self, code, data=None):
        self.status_code = code
        self._d = data or {}

    def json(self):
        return self._d


class FakeHttp:
    def __init__(self, get_resp):
        self.get_resp = get_resp
        self.puts = []

    def get(self, url, **kw):
        return self.get_resp

    def put(self, url, **kw):
        self.puts.append(kw["json"])
        return R(200)


ITEMS = [{"id": "1"}]
BODY = json.dumps(ITEMS, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8")


def test_publish_creates_when_missing():
    h = FakeHttp(R(404))
    assert pd.publish_once(ITEMS, "t", "o/r", http=h) == "published"
    assert "sha" not in h.puts[0]


def test_publish_skips_when_unchanged():
    h = FakeHttp(R(200, {"sha": "abc", "content": base64.b64encode(BODY).decode()}))
    assert pd.publish_once(ITEMS, "t", "o/r", http=h) == "unchanged"
    assert h.puts == []


def test_publish_updates_with_sha_when_changed():
    h = FakeHttp(R(200, {"sha": "abc", "content": base64.b64encode(b"[]").decode()}))
    assert pd.publish_once(ITEMS, "t", "o/r", http=h) == "published"
    assert h.puts[0]["sha"] == "abc"


def test_publisher_inert_without_token():
    assert pd.start_publisher(None, None, None, None, env={}, log=lambda m: None) is None

def test_reviews_are_sanitized(monkeypatch):
    monkeypatch.setattr(pd, "_load_reviews_map", lambda: {"1": [{"user_id": "5550001111", "name": "Dan", "user_name": "dan_x", "stars": 5, "text": "great trip", "photos": ["fileid_secret_9"]}]})
    it = _build()[0]
    blob = json.dumps(it, ensure_ascii=False)
    for s in ("5550001111", "Dan", "dan_x", "fileid_secret_9"):
        assert s not in blob
    assert it["reviews"] == [{"stars": 5, "text": "great trip"}]
    assert it["rating_avg"] == 5.0 and it["reviews_count"] == 1


def test_unapproved_review_not_published():
    assert pd._public_reviews([{"stars": 5, "text": "x", "approved": False}, {"stars": 4, "text": "y", "approved": True}]) == [{"stars": 4, "text": "y"}]
