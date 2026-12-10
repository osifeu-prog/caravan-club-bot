import ast
import copy
from pathlib import Path
from types import SimpleNamespace

src = Path("bot.py").read_text(encoding="utf-8")
tree = ast.parse(src)

node = next(
    n for n in tree.body
    if isinstance(n, ast.FunctionDef) and n.name == "_wiz_save_owner"
)

code = compile(
    ast.Module(body=[node], type_ignores=[]),
    "bot.py::_wiz_save_owner",
    "exec",
)

fixture = {}
saved = []

def load_owners():
    return copy.deepcopy(fixture)

def save_owners(owners):
    saved.append(copy.deepcopy(owners))

ns = {"load_owners": load_owners, "save_owners": save_owners}
exec(code, ns)
guard = ns["_wiz_save_owner"]

def run_case(name, existing, mode, expected):
    global fixture, saved
    fixture = copy.deepcopy(existing)
    saved = []

    context = SimpleNamespace(user_data={
        "wiz_mode": mode,
        "wiz_name": "קרוואן בדיקה",
        "wiz_price": 900,
        "wiz_pay_methods": [],
    })

    before = copy.deepcopy(fixture)
    result = guard("123", context, [])

    passed = (result is not None) == expected

    if expected:
        passed = passed and len(saved) == 1
        passed = passed and saved[0]["123"]["name"] == "קרוואן בדיקה"
    else:
        passed = passed and len(saved) == 0
        passed = passed and fixture == before

    print(("PASS" if passed else "FAIL") + ": " + name)
    if not passed:
        print("  result:", repr(result))
        print("  save calls:", len(saved))
        print("  fixture unchanged:", fixture == before)

    return passed

cases = [
    ("NEW user", {}, None, True),
    ("REJECTED user", {"123": {"status": "rejected"}}, None, True),
    ("PENDING blocked", {"123": {"status": "pending_approval"}}, "REPLACE_CONFIRMED", False),
    ("APPROVED without confirmation", {"123": {"status": "approved", "name": "ישן"}}, "APPROVED_MENU", False),
    ("APPROVED REPLACE_ASK blocked", {"123": {"status": "approved", "name": "ישן"}}, "REPLACE_ASK", False),
    ("APPROVED confirmed", {"123": {"status": "approved", "name": "ישן"}}, "REPLACE_CONFIRMED", True),
    ("UNKNOWN status blocked", {"123": {"status": "mystery", "name": "ישן"}}, "REPLACE_CONFIRMED", False),
    ("CORRUPT None blocked", {"123": None}, "REPLACE_CONFIRMED", False),
    ("CORRUPT list blocked", {"123": ["bad"]}, "REPLACE_CONFIRMED", False),
    ("CORRUPT string blocked", {"123": "bad"}, "REPLACE_CONFIRMED", False),
]

results = [run_case(*case) for case in cases]

print()
print(f"RESULT: {sum(results)}/{len(results)} passed")
if not all(results):
    raise SystemExit(1)
