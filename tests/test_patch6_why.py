from pathlib import Path
import re

SOURCE = Path(__file__).resolve().parents[1] / "bot.py"

def why_source():
    source = SOURCE.read_text(encoding="utf-8")
    m = re.search(r"async def why_cmd\(.*?(?=\nasync def |\Z)", source, re.S)
    assert m, "why_cmd not found"
    return m.group(0)

def test_why_cmd_registered():
    source = SOURCE.read_text(encoding="utf-8")
    assert 'CommandHandler("why", why_cmd)' in source

def test_why_explains_exact_edit_field():
    body = why_source()
    assert "edit_field" in body
    assert "אתה כרגע בתוך מצב עריכה: {field}." in body
    assert "/cancel" in body

def test_why_explains_pay_and_non_owner_mypay():
    body = why_source()
    assert "pay" in body
    assert "/mypay" in body
    assert "/mypay מיועדת לבעלי קרוואנים בלבד" in body