import json, os
import psycopg2
from pathlib import Path
DATA = Path(os.getenv("MIGRATE_DATA_DIR", "/data"))
def load(p):
    if not p.exists(): return None
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: print(f"ERR {p}: {e}"); return None
def migrate(cur, table, filepath, id_fn):
    data = load(DATA / filepath)
    if data is None:
        print(f"SKIP {table}: no {filepath}"); return 0
    items = []
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, dict): v.setdefault("id", k)
            items.append((str(k), v))
    elif isinstance(data, list):
        for i, v in enumerate(data):
            items.append((str(id_fn(v, i)), v))
    n = 0
    for _id, v in items:
        cur.execute(f'INSERT INTO {table} (id, data) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data, updated_at=NOW()', (_id, json.dumps(v, ensure_ascii=False)))
        n += 1
    print(f"OK {table}: {n} rows from {filepath}")
    return n
conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()
migrate(cur, "users", "users.json", lambda v,i: v.get("id", i))
migrate(cur, "owners", "owners.json", lambda v,i: v.get("id", i))
migrate(cur, "bookings", "bookings.json", lambda v,i: v.get("id") or f"booking_{i}")
migrate(cur, "points", "points_ledger.json", lambda v,i: v.get("id", i))
conn.commit(); cur.close(); conn.close()
print("MIGRATION DONE")
