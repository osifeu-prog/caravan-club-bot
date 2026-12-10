
import json, pathlib
def test_webapp_caravans_never_contains_test_data():
    p = pathlib.Path("webapp/caravans.json")
    if not p.exists():
        return
    data = json.loads(p.read_text(encoding="utf-8"))
    for o in data:
        assert str(o.get("id")) != "777", "TestVan 777 leaked to public caravans.json"
        assert "TestVan" not in str(o.get("name", "")), "TestVan leaked"
        assert o.get("name") != "TestVan"
