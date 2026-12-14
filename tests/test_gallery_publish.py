import datetime as dt
import publish_data as P
def test_photo_urls_all_photos(monkeypatch):
    monkeypatch.setattr(P, "_fid_to_public_url", lambda fid, *a: f"https://example.com/{fid}.jpg")
    owners = {"1": {"name": "X", "photos": ["a1", "b2", "c3"]}}
    out = P.build_public_caravans(owners, lambda o: True, lambda oid: [], dt.date(2026, 12, 14))
    assert out[0]["photo_urls"] == ["https://example.com/a1.jpg", "https://example.com/b2.jpg", "https://example.com/c3.jpg"]
    assert out[0]["photo"] == "https://example.com/a1.jpg"
    assert out[0]["photos"] == 3
