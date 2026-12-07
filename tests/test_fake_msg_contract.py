"""Contract test: every _FakeMsg.reply_text must accept the full Message.reply_text surface.

Regression for admin_panel_cb crash:
  TypeError: _FakeMsg.reply_text() got an unexpected keyword argument 'parse_mode'
Any future _FakeMsg that drops parse_mode / **kwargs fails here, not in production.
"""
import ast, pathlib

def test_all_fake_msg_reply_text_accept_parse_mode_and_kwargs():
    src = pathlib.Path("bot.py").read_text(encoding="utf-8-sig")
    tree = ast.parse(src)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "_FakeMsg":
            for item in node.body:
                if isinstance(item, ast.AsyncFunctionDef) and item.name == "reply_text":
                    found.append(item)
                    args = item.args
                    names = [a.arg for a in args.args] + [a.arg for a in args.kwonlyargs]
                    assert "parse_mode" in names, f"_FakeMsg.reply_text missing parse_mode at line {item.lineno}"
                    assert args.vararg is not None or args.kwarg is not None, f"_FakeMsg.reply_text missing *args/**kwargs at line {item.lineno}"
    assert found, "No _FakeMsg.reply_text found - contract test lost coverage"
    print(f"Checked {len(found)} _FakeMsg.reply_text defs")

def test_no_fake_msg_drops_kwargs_on_forward():
    src = pathlib.Path("bot.py").read_text(encoding="utf-8-sig")
    # כל _FakeMsg חייב להעביר parse_mode הלאה, לא לבלוע אותו
    assert src.count("parse_mode=parse_mode") >= 4, "Expected _FakeMsg forwards to keep parse_mode"
