import pathlib, re
s = pathlib.Path(r"C:\Users\USER\caravan-club-bot\bot.py").read_text(encoding="utf-8")
m = re.search(r"async def my_caravan_cmd.*?async def edit_start", s, re.S)
assert m, "my_caravan_cmd NOT FOUND"
body = m.group(0)
assert "pay.get('bit'" not in body, "STILL HARDCODED bit"
assert "pay.get('wallet'" not in body, "STILL HARDCODED wallet"
assert "pay.get('ton'" not in body, "STILL HARDCODED ton"
assert "_pay_txt" in body and "PAY_LABELS.get" in body, "NO DYNAMIC PAY RENDER"
assert "PAY_LABELS" in body, "NO PAY_LABELS"
print("PATCH5 TEST PASS: profile renders all pay via PAY_LABELS")