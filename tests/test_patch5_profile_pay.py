from pathlib import Path
import re

SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def profile_source():
    source = SOURCE.read_text(encoding="utf-8")
    match = re.search(
        r"async def my_caravan_cmd\(.*?(?=\nasync def |\Z)",
        source,
        re.S,
    )
    assert match, "my_caravan_cmd not found"
    return match.group(0)


def test_profile_renders_payment_methods_dynamically():
    body = profile_source()
    assert "_pay_lines" in body
    assert "_pay_txt" in body
    assert "PAY_LABELS.get(_k, _k)" in body
    assert "(pay or {}).items()" in body
    assert "pay.get('bit'" not in body
    assert "pay.get('wallet'" not in body
    assert "pay.get('ton'" not in body


def test_profile_has_empty_payment_fallback():
    body = profile_source()
    assert '["💳 תשלום: - לא הוגדר -"]' in body